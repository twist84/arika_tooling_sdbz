"""Debris motion for vehicles, street furniture, towers and other single objects.

Together with arika_native_stage_debris_motion this covers every break family
of the EU beta. The conventions, the shared placement code and the float32
rounding are those of that module. Addresses of the original create and update
routines are in arika_native_stage_break_effects.FAMILIES, and
tests/stage_break_oracle.py runs the original code beside these models.
"""
import math

from arika.stage.native_stage_break_runtime import (
    _nonzero, _rotate, _single, _unrotate, quaternion_matrix,
    quaternion_product, turn_piece)
from arika.stage.native_stage_debris_motion import (
    QUARTER_TURN, REST_SPEED, _aimed, _c_native_debris, _flat_direction)

TILT_ANGLE = 1.400796  # how far bins and the capsule building tip over
SLERP_LIMIT = 0.001


def _about(axis, angle):
    """Quaternion for a turn about one coordinate axis."""
    result = [0.0, 0.0, 0.0, math.cos(angle / 2)]
    result[axis] = math.sin(angle / 2)
    return result


def _direction(vector):
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else [0.0] * 3


def _blend(rotation, target, amount):
    """0x1B2C80: slerp, or an unnormalised lerp when nearly there."""
    cosine = sum(a * b for a, b in zip(rotation, target))
    if cosine < 0:
        cosine, target = -cosine, [-value for value in target]
    first, second = 1 - amount, amount
    if 1 - cosine > SLERP_LIMIT:
        angle = math.acos(cosine)
        first, second = (
            math.sin(angle * part) / math.sin(angle) for part in (first, second))
    return [a * first + b * second for a, b in zip(rotation, target)]


class _c_object_debris(_c_native_debris):
    """Steps that many of the objects below share."""

    LIFE = 120.0

    def _begin(self):
        self.m_life = self.LIFE
        self.m_effect = next(iter(self.m_info['particles']), None)

    def _finish(self):
        pass

    def _launch(self, piece, direction, speed, lift, turn=0.0, tilt=0.0):
        """Throw along a world direction, turned aside, with its own height."""
        velocity = [value * speed for value in _aimed(direction, tilt, turn)]
        if lift is not None:
            velocity[1] = lift
        piece['velocity'] = _unrotate(self.m_rotation, velocity)

    def _fall(self, piece, step, timed=True, stops=True):
        """Gravity, drag and one move; returns where the piece would be."""
        if _nonzero(piece['gravity']):
            self._accelerate(piece, 'gravity', step)
        if stops:
            self._slow(piece, step)
        elif _nonzero(piece['drag']):
            self._accelerate(piece, 'drag', step)
        scale = step if timed else 1.0
        return [_single(a + _single(b * scale)) for a, b in zip(
            piece['translation'], piece['velocity'])]

    @staticmethod
    def _bounce(piece, upward, sideways, spin):
        piece['velocity'] = [
            _single(value * _single(factor)) for value, factor in zip(
                piece['velocity'], (sideways, upward, sideways))]
        piece['spin'] = _single(piece['spin'] * _single(spin))

    @staticmethod
    def _rest(piece):
        piece['spin'] = 0.0
        for key in ('velocity', 'gravity', 'drag'):
            piece[key] = [0.0] * 3

    @staticmethod
    def _settle(piece, amount):
        """Turn towards the resting pose."""
        piece['blend'] = min(1.0, _single(piece['blend'] + amount))
        piece['rotation'] = _blend(
            piece['rotation'], piece['target'], piece['blend'])

    def _advance(self, step):
        for piece in self.m_pieces:
            self._move(piece, step)
        self._fade_out(step)

    def _fade_out(self, step):
        if self.m_life <= 20:
            self._fade(0.05, step)

    def _fade_with_life(self):
        self.m_alpha = _single(self.m_life / 20)
        for piece in self.m_pieces:
            piece['alpha'] = self.m_alpha


class c_native_vehicle_debris(_c_object_debris):
    """Cars, sky cars and tanks: parts thrown along the attack.

    Parts bounce at the height of their own bounding sphere; slot 0, the body,
    at the height it started from. Tank parts fall through the floor.
    """

    LIFE = 90.0
    WALL = (222.0, 232.0)  # world X; one bounce off the edge of stage 02

    def _begin(self):
        super()._begin()
        self.m_wall_bounces = 0
        self.m_body_alpha = 1.0
        # 0x245DF0: the taxi is not broken into parts, only hidden.
        self.m_hidden = self.m_info['class'] == 'CStg02TaxiFunc'
        if self.m_hidden:
            self.m_life = 0.0
        elif self.m_family == 'car_12':
            self.m_life = 150.0

    def _start(self, piece, slot):
        random, family = self.m_random, self.m_family
        if self.m_hidden:
            piece.update(velocity=[0.0] * 3, gravity=[0.0] * 3, drag=[0.0] * 3,
                         axis=[0.0] * 3, spin=0.0, ground=0.0, alpha=0.0)
            return
        if family != 'car_12' and slot >= self.m_info['values'][1]:
            self._jitter(piece)
        turn = 0.3141593 * random.spread()
        speed = self.m_power * self.m_numbers['speed'][0][slot]
        lift = 1.5
        if family == 'tank_07':
            speed *= 2
        elif slot == 0:
            speed *= 0.5
        elif slot == 1 and family == 'car_12':
            speed, lift = speed * _single(0.3), 2.0
        self._launch(piece, self.m_direction, speed,
                     lift + 0.5 * random.fraction(), turn)
        gravity = self.m_numbers['gravity'][0][slot]
        if family == 'tank_07':
            gravity *= 1.5 if slot else 2
        piece['gravity'] = [0.0, gravity, 0.0]
        piece['drag'] = [0.0] * 3
        body = slot == 0 and family != 'tank_07'
        piece['ground'] = _single(piece['translation'][1] if body
                                  else piece['radius'])
        if body or slot == 1 and family == 'car_12':
            piece['axis'] = [0.0, random.spread(), 0.0]
        else:
            piece['axis'] = self._random_axis()
        piece['spin'] = self.m_numbers['spin'][0][slot]

    def _finish(self):
        x, y, z = self.m_translation
        if self.m_hidden:
            self._particle(self.m_effect, (x, y, z))
        y += 12 if self.m_family == 'tank_07' else 10
        self._particle(self.m_effect, (x, y, z))

    def _move(self, piece, step):
        before = self._world(piece['translation'])[0]
        position = self._fall(piece, step)
        if (self.m_family == 'car' and piece['slot'] == 0 and
                not self.m_wall_bounces and
                self.WALL[0] < before < self.WALL[1]):
            position[0] = _single(
                position[0] - 0.5 * _single(piece['velocity'][0] * step))
            piece['velocity'][0] *= -0.5
            piece['drag'][0] *= -0.5
            self.m_wall_bounces += 1
        if (self.m_family != 'tank_07' and piece['velocity'][1] < 0 and
                position[1] < piece['ground']):
            position[1] = piece['ground']
            self._bounce(piece, -0.5, 0.6, 0.4)
        piece['translation'] = position
        turn_piece(piece, step)

    def _fade_out(self, step):
        if self.m_family != 'car_12':
            return super()._fade_out(step)
        # The body, slot 1, stays until the end; the rest fade early.
        if self.m_life <= 20:
            self.m_body_alpha = max(0.0, _single(
                self.m_body_alpha - _single(0.05) * step))
        if self.m_life <= 80:
            self._fade(0.05, step)
            self.m_pieces[1]['alpha'] = self.m_body_alpha


class c_native_settling_debris(_c_object_debris):
    """Aircraft, tank and car parts that come to rest in a chosen pose."""

    SETTINGS = {
        # life, spin factor, slots tilted about X instead of Z
        'airplane': (120.0, 0.05, (3, 4)),
        'tank_07_h': (120.0, 0.1, (0,)),
        'tank_07_f': (120.0, 0.1, (2, 3)),
        'yellow_car': (110.0, 0.1, (3, 4, 7)),
        'tent': (120.0, 0.1, ()),
    }

    def _begin(self):
        super()._begin()
        self.m_life, self.m_twist, self.m_tilted = self.SETTINGS[self.m_family]
        self.m_tent = self.m_family == 'tent'
        self.m_fallen = False

    def _start(self, piece, slot):
        random = self.m_random
        self._jitter(piece)
        away = _flat_direction([
            a - b for a, b in zip(piece['world'], self.m_hit)])
        turn = 0.5 * QUARTER_TURN * random.spread()
        speed = self.m_power * self.m_numbers['speed'][0][slot]
        if slot == 0 and self.m_family not in ('yellow_car', 'tent'):
            speed *= 0.5
        self._launch(piece, away, speed, 2 + 1.5 * random.fraction(), turn)
        piece['gravity'] = [0.0, -0.125 if self.m_tent else -0.15, 0.0]
        piece['drag'] = [value * -0.001 for value in piece['velocity']]
        if self.m_tent:
            piece['axis'] = self._random_axis()
        else:
            if slot % 4 == 1:
                x, y, z = piece['world']
                self._particle(self.m_effect, (x, y + 8, z), 1.5)
            piece['axis'] = [0.0, random.spread(), 0.0]
        piece['spin'] = 0.05 + self.m_numbers['spin'][0][slot] * (
            self.m_twist * (random.choose(10) + 1))
        piece['landed'], piece['blend'] = False, 0.0
        if not self.m_tent:
            # The two tanks' angle tables are never filled in.
            angles = self.m_numbers.get('angle')
            piece['target'] = _about(0 if slot in self.m_tilted else 2,
                                     angles[0][slot] if angles else 0.0)

    def _finish(self):
        if self.m_tent:
            self._particle(self.m_effect, self.m_translation)

    def _move(self, piece, step):
        position = self._fall(piece, step, timed=False, stops=False)
        ground = 8.0 if self.m_tent and piece['slot'] == 0 else 0.0
        if piece['velocity'][1] < 0 and position[1] < ground:
            if not piece['landed'] and not self.m_tent:
                piece['target'] = quaternion_product(
                    piece['rotation'], piece['target'])
            piece['landed'] = True
            position[1] = ground
            self._bounce(piece, -0.35 if self.m_tent else -0.25, 0.3, 0.4)
            piece['drag'] = [0.0, piece['drag'][1], 0.0]
            if piece['velocity'][1] < _single(0.1 if self.m_tent else 0.3):
                self._rest(piece)
            if self.m_tent and piece['slot'] == 0 and not self.m_fallen:
                # The tent itself has come down: end soon.
                self.m_fallen, self.m_life = True, 10.0
        piece['translation'] = position
        if piece['landed'] and not self.m_tent:
            self._settle(piece, _single(0.07 if piece['slot'] else 0.15) * step)
        else:
            turn_piece(piece, step)

    def _fade_out(self, step):
        if self.m_tent:
            self.m_fallen = self.m_fallen or self.m_life <= 10
            if self.m_fallen:
                self._fade_with_life()
        elif self.m_life <= 20:
            self._fade_with_life()


class c_native_street_debris(_c_object_debris):
    """Dust boxes, telephone boxes and post boxes: the shell topples over."""

    def _begin(self):
        super()._begin()
        self.m_variant = self.m_random.choose(2)
        self.m_landed, self.m_landing_life = False, 0.0

    def _start(self, piece, slot):
        random, family = self.m_random, self.m_family
        dust, phone = family == 'dust_box', family == 'telephone_box'
        # Slots of the shell; the others are loose contents.
        shell = slot < (2 if phone else 1)
        if family != 'post' and slot >= self.m_info['values'][1]:
            self._jitter(piece)
        if family == 'post':
            speed = _single(0.1) if self.m_variant else 1.5
        else:
            speed = self.m_numbers['speed'][self.m_variant][slot]
        speed *= self.m_power
        if self.m_variant:
            piece['velocity'] = [value * speed for value in _flat_direction(
                piece['translation'])]
            if phone:
                least, extra = (2.6, 1) if shell else (1.5, 1.5)
            else:
                least, extra = (3, 0.6 if dust else 0.3) if shell else (2, 2)
            piece['velocity'][1] = least + extra * random.fraction()
        else:
            if dust:
                random.spread()  # a turn that the next one replaces
            turn = 0.5 * QUARTER_TURN * random.spread()
            if phone:
                speed *= 0.75
            else:
                turn += math.pi
            least, extra = 3.5, 0.3
            if shell:
                least, extra = (2.6, 1) if phone else (3, 0.3)
                speed *= 0.25
            self._launch(piece, self._away_from_hit(), speed,
                         least + extra * random.fraction(), turn)
        piece['gravity'] = [0.0, -0.2 if self.m_variant else -0.15, 0.0]
        piece['drag'] = [value * -0.001 for value in piece['velocity']]
        piece['axis'] = ([0.0, random.spread(), 0.0] if shell
                         else self._random_axis())
        spin = (0.2 if family == 'post'
                else self.m_numbers['spin'][self.m_variant][slot])
        piece['spin'] = spin * random.spread()
        if phone:
            angle = QUARTER_TURN if piece['velocity'][2] > 0 else -QUARTER_TURN
        else:
            angle = TILT_ANGLE if dust else QUARTER_TURN
            if not random.choose(2):
                angle = -angle
        piece['target'] = _about(0, angle)
        piece['landed'], piece['blend'] = False, 0.0
        if phone and slot == 0:
            self._particle(self.m_effect, piece['world'])

    def _finish(self):
        if self.m_family == 'post':
            self._particle(self.m_effect, self.m_pieces[0]['world'], 0.666)
        else:
            self._particle(self.m_effect, self.m_hit)
        if self.m_family == 'dust_box':
            self.m_creature = 'CStg02MouseFunc'  # always, 0x246C80

    def _move(self, piece, step):
        family, slot = self.m_family, piece['slot']
        position = self._fall(piece, step, timed=False)
        falling = piece['velocity'][1] < 0
        ground = 1.0
        if family == 'telephone_box':
            if slot == 0 and falling:
                ground = 7.0
        elif piece['landed']:
            ground = _single(2.1) if family == 'dust_box' else 3.0
        if position[1] < ground and (falling or family != 'post'):
            if not piece['landed'] and family != 'telephone_box':
                piece['target'] = quaternion_product(
                    piece['rotation'], piece['target'])
            piece['landed'] = True
            position[1] = ground
            piece['velocity'][1] *= -0.5
            if piece['velocity'][1] < _single(0.1 if family == 'post' else 0.3):
                self._rest(piece)
            if not self.m_landed:
                self.m_landed, self.m_landing_life = True, self.m_life
        piece['translation'] = position
        if family == 'telephone_box' and slot < 2:
            self._settle(piece, _single(0.08 if piece['landed'] else 0.0045) * step)
        elif family != 'telephone_box' and slot == 0 and piece['landed']:
            self._settle(piece, _single(0.04) * step)
        else:
            turn_piece(piece, step)

    def _advance(self, step):
        if self.m_life <= 10:
            self.m_landed = True
        super()._advance(step)

    def _fade_out(self, step):
        if not self.m_landed:
            return
        if self.m_life <= 10:
            self._fade(0.05, step)
        elif _single(self.m_landing_life - self.m_life) > 20:
            self._fade(0.02, step)


class c_native_tower_debris(_c_object_debris):
    """The towers of stages 03 and 07: sections drop straight off a base.

    A section stops for good where it lands. The original also has a second way
    to fall, but always selects this one.
    """

    LIFE = 90.0
    LANDING = 6.0
    # Slots that raise dust as they land.
    DUST = {'tower_03': (3, 4, 5), 'tower_07': (2, 5, 6)}

    def _start(self, piece, slot):
        random = self.m_random
        velocity = _flat_direction(piece['translation'])
        if self.m_family == 'tower_07':
            away = _unrotate(self.m_rotation, self._away_from_hit())
            turned = _aimed(away, 0, 0.5 * QUARTER_TURN * random.spread())
            velocity = [a + 2 * b for a, b in zip(velocity, turned)]
        speed = self.m_numbers['speed'][0][slot]
        piece['velocity'] = [value * speed for value in velocity]
        piece['gravity'] = [0.0, self.m_numbers['gravity'][0][slot], 0.0]
        piece['drag'] = [value * -0.0001 for value in piece['velocity']]
        z, x = random.spread(), random.spread()
        piece['axis'] = [x, 0.0, z]
        piece['spin'] = self.m_numbers['spin'][0][slot]
        piece['landed'] = False

    def _finish(self):
        x, _, z = self.m_translation
        self._particle(self.m_effect, (x, 60.0, z))

    def _move(self, piece, step):
        if piece['landed']:
            return
        slot = piece['slot']
        position = self._fall(piece, step)
        if slot and position[1] < self.LANDING:
            piece['landed'] = True
            position[1] = self.LANDING
            gravity = piece['gravity']
            self._rest(piece)
            piece['gravity'] = gravity
            if slot in self.DUST[self.m_family]:
                # The original adds the group's position without its turn.
                self._particle(self.m_effect, (
                    self.m_translation[0] + position[0], self.LANDING,
                    self.m_translation[2] + position[2]))
        piece['translation'] = position
        turn_piece(piece, step)


class c_native_karin_tower_debris(_c_object_debris):
    """The lower half of stage 04's tower."""

    HEAVY = 5  # these sections lean and slide; later slots fly off

    def _begin(self):
        super()._begin()
        # Handler flag 2 is set by 0x240860 when an earlier hit is passed on.
        self.m_variant = (2 if self.m_flags & 2 else
                          0 if self.m_power >= 5 else 1)

    def _start(self, piece, slot):
        random, numbers = self.m_random, self.m_numbers
        row = self.m_variant
        speed = numbers['speed'][row][slot]
        piece['drag'] = [0.0] * 3
        piece['gravity'] = [0.0, numbers['gravity'][row][slot], 0.0]
        piece['leaning'] = row > 0 and slot < self.HEAVY
        piece['smoked'] = False
        spin = numbers['spin'][row][slot]
        if row == 0:
            turn = math.pi / 4 * random.spread()
            self._launch(piece, self.m_direction, speed,
                         1 + 0.5 * random.fraction(), turn)
            piece['axis'] = self._random_axis()
            piece['spin'] = spin * (0.5 + random.fraction())
            return
        velocity = [value * speed for value in _flat_direction(
            piece['translation'])]
        if piece['leaning']:
            tilts = []
            for _ in range(2):
                tilt = 0.5 * random.spread()
                tilts.append(tilt - 0.5 if tilt < 0 else tilt + 0.5)
            piece['axis'] = [tilts[0], random.spread(), tilts[1]]
        else:
            velocity = _aimed(velocity, 0, math.pi * random.spread())
            velocity[1] = 2 + 0.5 * random.spread()
            piece['axis'] = self._random_axis()
        piece['velocity'] = velocity
        piece['spin'] = spin * (1 + 0.5 * random.fraction())

    def _finish(self):
        count = self.HEAVY if self.m_variant else len(self.m_pieces)
        for piece in self.m_pieces[:count]:
            # Again the group's position without its turn.
            self._particle(1, [a + b for a, b in zip(
                self.m_translation, piece['translation'])])
        self._particle(1, self.m_hit)

    def _move(self, piece, step):
        before, slot = self._world(piece['translation']), piece['slot']
        numbers = self.m_numbers
        if _nonzero(piece['gravity']):
            self._accelerate(piece, 'gravity', step)
            if self.m_variant and slot < self.HEAVY:
                piece['gravity'][1] = max(_single(-0.1), _single(
                    piece['gravity'][1] + numbers['pull'][0][1] * step))
        self._slow(piece, step)
        position = [_single(a + _single(b * step)) for a, b in zip(
            piece['translation'], piece['velocity'])]
        row = self.m_variant - 1
        if piece['leaning'] and position[1] < numbers['height'][row][slot]:
            self._topple(piece, slot, row)
        if slot < self.HEAVY and not piece['smoked'] and position[1] <= 0:
            piece['smoked'] = True
            self._particle(1, before, 1.2)
        piece['translation'] = position
        turn_piece(piece, step)

    def _topple(self, piece, slot, row):
        """0x2591F0: a section has slid far enough down to tip off."""
        piece['leaning'] = False
        numbers = self.m_numbers
        push = numbers['push'][row][slot]
        velocity = piece['velocity']
        if slot == 4:
            x, _, z = _direction(_aimed(piece['axis'], 0, QUARTER_TURN))
            velocity[0], velocity[2] = _single(x * push), _single(z * push)
            piece['gravity'] = [
                _single(value * numbers['pull'][0][0]) for value in piece['gravity']]
        else:
            velocity[0], velocity[2] = (
                _single(velocity[axis] * push) for axis in (0, 2))
        piece['spin'] = _single(piece['spin'] * numbers['twist'][row][slot])
        velocity[1] = _single(velocity[1] * numbers['lift'][0][row])
        piece['drag'] = [
            _single(value * numbers['drag'][0][row]) for value in velocity]


class c_native_karin_top_debris(_c_object_debris):
    """The upper half of stage 04's tower: three sections slide, then fall."""

    SLIDING = 3

    def _start(self, piece, slot):
        random, numbers = self.m_random, self.m_numbers
        outward = _flat_direction(piece['translation'])
        speed = numbers['speed'][0][slot]
        velocity = [value * speed for value in outward]
        piece['loose'] = slot >= self.SLIDING
        piece['smoked'] = False
        piece['outward'] = outward
        if piece['loose']:
            velocity = _aimed(velocity, 0, math.pi * random.spread())
            velocity[1] = 2.5 + 0.5 * random.fraction()
            piece['drag'] = [0.0] * 3
            piece['axis'] = self._random_axis()
        else:
            piece['drag'] = [value * numbers['slide'][0][2] for value in velocity]
            piece['axis'] = _aimed(outward, 0, -QUARTER_TURN)
        piece['velocity'] = velocity
        piece['gravity'] = [0.0, numbers['gravity'][0][slot], 0.0]
        piece['spin'] = numbers['spin'][0][slot] * (1 + 0.5 * random.fraction())
        if slot < self.SLIDING:
            x, _, z = piece['translation']
            self._particle(1, [a + b for a, b in zip(
                (2 * x, 0, 2 * z), self.m_translation)])

    def _finish(self):
        self._particle(1, self.m_hit)

    def _move(self, piece, step):
        if piece['loose'] and _nonzero(piece['gravity']):
            self._accelerate(piece, 'gravity', step)
        if _nonzero(piece['drag']):
            self._accelerate(piece, 'drag', step)
            span, push, _ = self.m_numbers['slide'][0]
            velocity, drag = piece['velocity'], piece['drag']
            for axis in range(3):
                ahead = _single(drag[axis] * span)
                if _single(ahead + velocity[axis]) * ahead > 0:
                    # It has slid to the edge.
                    piece['loose'] = True
                    velocity[:] = [
                        _single(value * push) for value in piece['outward']]
                    drag[:] = [0.0] * 3
        if (piece['slot'] < self.SLIDING and not piece['smoked'] and
                self.m_life <= 80):
            piece['smoked'] = True
            x, _, z = (12 * value for value in _flat_direction(
                piece['translation']))
            offset = _rotate(quaternion_matrix(piece['rotation']), (x, 0, z))
            x, y, z = self._world([
                a + b for a, b in zip(piece['translation'], offset)])
            self._particle(1, (x, y - 8, z), 1.5)
        piece['translation'] = [_single(a + _single(b * step)) for a, b in zip(
            piece['translation'], piece['velocity'])]
        if piece['loose']:
            turn_piece(piece, step)


class c_native_toppling_debris(_c_object_debris):
    """Palms, parasols and street lights: slot 0, the trunk or pole, tips over."""

    LIFE = 150.0
    # Remaining life when a trunk hits the ground and when it has settled, spin
    # limit, share of the spin kept at those two moments, change of spin. The
    # palm has these in a table, the parasol the same ones in its code.
    TOPPLE = (45.0, 15.0, -0.13, -0.06, -0.3, -0.0003)

    def _begin(self):
        super()._begin()
        self.m_state = 0
        self.m_pole_alpha = 1.0

    def _start(self, piece, slot):
        for key in ('velocity', 'gravity', 'drag', 'axis'):
            piece[key] = [0.0] * 3
        piece['spin'], piece['rate'], piece['landed'] = 0.0, 0.0, False
        if slot == 0:
            local = _unrotate(self.m_rotation, self._away_from_hit())
            piece['axis'] = _aimed(local, 0, QUARTER_TURN)
            if self.m_family == 'street_light':
                piece['gravity'] = [0.0015 * local[0], -0.00075, 0.0015 * local[2]]
        elif self.m_family == 'palm_03':
            self._scatter(piece, slot)
        elif self.m_family == 'street_light':
            self._throw(piece, slot)

    def _scatter(self, piece, slot):
        """A piece of the palm's crown."""
        random = self.m_random
        lift, fall, slow = self.m_numbers['crown'][0]
        # Odd slots start higher and never bounce.
        piece['landed'] = bool(slot & 1)
        x, _, z = piece['translation']
        y = 2.0 if slot & 1 else lift
        speed = self.m_numbers['speed'][0][slot] / math.hypot(x, y, z)
        piece['velocity'] = _aimed(
            (x * speed, 0, z * speed), 0, math.pi * random.spread())
        piece['velocity'][1] = y * speed
        piece['gravity'] = [0.0, fall, 0.0]
        piece['drag'] = [value * slow for value in piece['velocity']]
        piece['axis'] = self._random_axis()
        piece['spin'] = 1 + self.m_numbers['spin'][0][slot] * random.spread()

    def _throw(self, piece, slot):
        """A lamp or sign from the pole."""
        random = self.m_random
        away = self._away_from_hit()
        tilt = -0.5 * QUARTER_TURN * random.fraction() - math.pi / 4
        turn = 0.75 * QUARTER_TURN * random.spread()
        self._launch(
            piece, away, self.m_power * self.m_numbers['speed'][0][slot], None,
            turn, -tilt if away[2] > 0 else tilt)
        piece['drag'] = [value * -0.01 for value in piece['velocity']]
        piece['gravity'] = [0.0, -0.015, 0.0]
        piece['axis'] = self._random_axis()
        piece['spin'] = 0.05 + (
            self.m_numbers['spin'][0][slot] * random.spread() / 10)

    def _finish(self):
        if self.m_family == 'parasol':
            self._particle(self.m_effect, self.m_pieces[0]['world'], 0.5)
        else:
            self._particle(self.m_effect, self.m_translation,
                           0.5 if self.m_family == 'street_light' else 1.0)

    def _move(self, piece, step):
        position = self._fall(piece, step)
        if self.m_family == 'street_light':
            if position[1] < 1:
                position[1] = 1.0
                piece['velocity'][1] = _single(piece['velocity'][1] * _single(-0.4))
                if piece['velocity'][1] < REST_SPEED:
                    self._rest(piece)
            if piece['slot'] == 0:
                change = self.m_numbers['topple'][0][0]
                piece['spin'] = max(_single(-0.02), _single(
                    piece['spin'] + change * step))
        elif piece['slot'] == 0:
            self._tip(piece, step)
        elif self.m_family == 'palm_03' and not piece['landed'] and position[1] < 1:
            # Only its speed changes; the piece is not put back at 1.
            piece['landed'] = True
            piece['velocity'][1] = _single(piece['velocity'][1] * -0.5)
        piece['translation'] = position
        turn_piece(piece, step)

    def _tip(self, piece, step):
        """Fall ever faster, rebound a little, then fall back."""
        impact, settled, limit, rebound, second, change = (
            _single(value) for value in self.TOPPLE)
        if self.m_state == 0 and self.m_life <= impact:
            self.m_state = 2
            piece['spin'] = _single(piece['spin'] * rebound)
            piece['rate'] = _single(piece['spin'] / -(impact - settled))
        elif self.m_state == 2:
            if self.m_life <= settled:
                self.m_state = 1
                piece['spin'] = _single(piece['spin'] * second)
            else:
                piece['spin'] = _single(piece['spin'] + piece['rate'] * step)
        else:
            piece['spin'] = max(limit, _single(piece['spin'] + change * step))

    def _fade_out(self, step):
        if self.m_family == 'parasol':
            if self.m_life <= 20:
                self._fade_with_life()
        elif self.m_family == 'palm_03':
            super()._fade_out(step)
        elif self.m_life <= 100:
            self._fade(0.05, step)
            self.m_pole_alpha = max(0.0, _single(
                self.m_pole_alpha - _single(0.01) * step))
            self.m_pieces[0]['alpha'] = self.m_pole_alpha


class c_native_coconut_debris(_c_object_debris):
    """Two coconuts drop after a moment while the leaves burst away."""

    COCONUTS = 2

    def _start(self, piece, slot):
        random = self.m_random
        speed = self.m_power * self.m_numbers['speed'][0][slot]
        if slot >= self.COCONUTS:
            self._jitter(piece)
            away = _direction([
                b - a for a, b in zip(self.m_hit, self.m_translation)])
            self._launch(piece, away, speed, None,
                         0.5 * QUARTER_TURN * random.spread())
            piece['drag'] = [0.0, -0.1 * piece['velocity'][1], 0.0]
            piece['gravity'] = [0.0, -0.005, 0.0]
            piece['delay'] = 0.0
        else:
            # Towards the hit, in world terms although stored in the group.
            piece['velocity'] = [value * speed for value in _direction([
                a - b for a, b in zip(self.m_hit, self.m_translation)])]
            piece['velocity'][1] = 1.0
            piece['drag'] = [value * -0.001 for value in piece['velocity']]
            piece['gravity'] = [0.0, -0.2, 0.0]
            piece['delay'] = float(random.choose(20) + 2)
        piece['axis'] = self._random_axis()
        piece['spin'] = self.m_numbers['spin'][0][slot] * random.spread()

    def _move(self, piece, step):
        if piece['delay'] > 0:
            piece['delay'] = _single(piece['delay'] - step)
            return
        position = self._fall(piece, step, timed=False)
        if position[1] < 0:
            position[1] = 0.0
            x, z = (2 * self.m_random.spread() for _ in range(2))
            # The first coconut always rolls one way, everything else the other.
            x = -abs(x) if piece['slot'] == 0 else abs(x)
            piece['velocity'] = [
                x, _single(piece['velocity'][1] * _single(-0.3)), z]
            self._bounce(piece, 1.0, 0.3, 0.4)
            if piece['velocity'][1] < REST_SPEED:
                self._rest(piece)
        piece['translation'] = position
        turn_piece(piece, step)

    def _fade_out(self, step):
        if self.m_life <= 20:
            self._fade_with_life()


class c_native_large_rock_debris(_c_object_debris):
    """Stage 01's large rocks: the upper part is thrown, then the rest slides."""

    def _begin(self):
        super()._begin()
        self.m_random.next()  # drawn, never used
        self.m_upper = {'CStg01Lrock01Func': 4, 'CStg01Lrock07Func': 4,
                        'CStg01Lrock08Func': 4}.get(self.m_info['class'], 3)

    def _start(self, piece, slot):
        random, upper = self.m_random, slot < self.m_upper
        x, y, z = piece['world']
        if upper:
            direction = _direction((x - self.m_hit[0], 6.0, z - self.m_hit[2]))
            speed = 2 + random.fraction()
            velocity = _unrotate(self.m_rotation, direction)
        else:
            velocity = _flat_direction(piece['translation'])
            speed = 1 + 0.5 * random.fraction()
        velocity = [value * speed for value in velocity]
        piece['gravity'] = [0.0, -0.05 if upper else -0.1, 0.0]
        piece['drag'] = [
            value * factor for value, factor in zip(velocity, (-0.05, 0.2, -0.05))]
        piece['throw'] = 5.0 if upper else 2.0
        if upper:
            piece['delay'] = float(random.choose(3))
        else:
            piece['delay'] = float(random.choose(5) + 5)
            velocity = [value * 0.5 for value in velocity]
        piece['velocity'] = velocity
        if slot in (0, self.m_upper):
            # The original takes the group's position without its turn or size.
            local_x, local_y, local_z = piece['translation']
            self._particle(self.m_effect, (
                x - local_x, y if slot else y - local_y, z - local_z))
        second, first = random.spread(), random.spread()
        piece['axis'] = [first, second, 0.0]
        piece['spin'] = 0.05 + self.m_numbers['spin'][0][slot] * (
            0.1 * (random.choose(10) + 1))

    def _finish(self):
        self.m_creature = ('CStg01LizardFunc' if self.m_random.choose(4) == 1
                           else None)

    def _move(self, piece, step):
        piece['throw'] = _single(piece['throw'] - step)
        if piece['throw'] < 0:
            if piece['delay'] > 0:
                piece['delay'] = _single(piece['delay'] - step)
                if piece['slot'] < self.m_upper:
                    # It hangs in the air for a moment before it drops.
                    piece['velocity'] = [0.0] * 3
                    piece['gravity'] = [0.0, _single(-0.02), 0.0]
                return
            if piece['slot'] < self.m_upper:
                piece['gravity'][1] = _single(piece['gravity'][1] - _single(0.002))
        position = self._fall(piece, step, timed=False)
        if position[1] < 0:
            position[1] = 0.0
            self._bounce(piece, -0.25, 0.3, 0.4)
            piece['drag'] = [0.0, piece['drag'][1], 0.0]
            if piece['velocity'][1] < REST_SPEED:
                self._rest(piece)
        piece['translation'] = position
        turn_piece(piece, step)

    def _fade_out(self, step):
        if self.m_life <= 20:
            self._fade_with_life()


class c_native_capsule_debris(_c_object_debris):
    """Single objects that fly off whole: a space pod and a capsule house."""

    # The space pod standing here (world X, then Z) leaves a trail.
    TRAIL = (-409.0, -407.0), (64.0, 65.0)

    def _begin(self):
        super()._begin()
        self.m_pod = self.m_family == 'spaceship'
        self.m_life = 60.0 if self.m_pod else 120.0
        self.m_trail = self.m_pod and all(
            low <= self.m_translation[axis] <= high
            for axis, (low, high) in zip((0, 2), self.TRAIL))
        self.m_trail_wait = 10.0
        self.m_wall_bounces = 0

    def _start(self, piece, slot):
        random = self.m_random
        away = self._away_from_hit()
        tilt = -(0.3141593 + 0.5 * QUARTER_TURN * random.fraction())
        if away[2] > 0:
            tilt = -tilt
        turn = 0.2 * QUARTER_TURN * random.spread()
        if self.m_pod:
            away[1] = 1.0
        self._launch(piece, away, self.m_power * (1.55 if self.m_pod else 0.25),
                     None, turn, tilt)
        if self.m_pod:
            piece['drag'] = [value * -0.01 for value in piece['velocity']]
            piece['gravity'] = [0.0, -0.05, 0.0]
            piece['axis'] = self._random_axis()
            piece['spin'] = 0.05 + 0.045 * random.spread() / 10
            return
        piece['velocity'][1] = 5.75 + 0.75 * random.fraction()
        piece['drag'] = [value * -0.001 for value in piece['velocity']]
        piece['gravity'] = [0.0, -0.5, 0.0]
        piece['axis'] = [0.0, 1.0, 0.0]
        # The original mixes the hit's world X with the group's own X.
        piece['spin'] = 0.02 * (self.m_hit[0] - self.m_local[0])
        piece['target'] = _about(0, TILT_ANGLE)
        piece['landed'], piece['blend'] = False, 0.0

    def _finish(self):
        x, y, z = self.m_translation
        self._particle(self.m_effect, (x, y if self.m_pod else y + 10, z))

    def _move(self, piece, step):
        before = self._world(piece['translation'])
        position = self._fall(piece, step)
        if self.m_pod:
            if position[1] < 1:
                # Only its speed changes, as with the palm.
                piece['velocity'][1] = _single(piece['velocity'][1] * -0.5)
                if piece['velocity'][1] < REST_SPEED:
                    self._rest(piece)
            piece['translation'] = position
            turn_piece(piece, 4 * step)
            self._trail(before, step)
            return
        self._hit_walls(piece, position, before, step)
        if position[1] < 1:
            if not piece['landed']:
                piece['target'] = quaternion_product(
                    piece['rotation'], piece['target'])
            piece['landed'] = True
            position[1] = 1.0
            piece['velocity'][1] = _single(piece['velocity'][1] * -0.75)
            if piece['velocity'][1] < REST_SPEED:
                self._rest(piece)
        piece['translation'] = position
        if piece['landed']:
            self._settle(piece, _single(0.02) * step)
        else:
            turn_piece(piece, step)

    def _hit_walls(self, piece, position, before, step):
        """Rebound from the near wall of its niche, then from the far one."""
        offset = [a - b for a, b in zip(before, self.m_translation)]
        velocity, drag = piece['velocity'], piece['drag']
        if self.m_wall_bounces == 0 and offset[2] < -20:
            position[2] = _single(position[2] - 0.5 * _single(velocity[2] * step))
        elif self.m_wall_bounces == 1 and offset[2] > 12.5:
            piece['target'] = _about(0, -TILT_ANGLE)
            position[2] = _single(position[2] - velocity[2] * step)
            if offset[0] * offset[0] <= 53.29:
                self.m_wall_bounces += 1
                return
        else:
            return
        velocity[2] *= -0.5
        drag[2] *= -0.5
        self.m_wall_bounces += 1

    def _trail(self, position, step):
        if not self.m_trail or self.m_life < 35:
            return
        self.m_trail_wait = _single(self.m_trail_wait - step)
        if self.m_trail_wait <= 0:
            self._particle(self.m_effect, position, 0.5)
            self.m_trail_wait = 10.0

    def _fade_out(self, step):
        if not self.m_pod:
            if self.m_life <= 20:
                self._fade_with_life()
        elif self.m_life <= 50:
            self._fade(0.05, step)


class c_native_still_debris(_c_object_debris):
    """Fire hydrants stay put beside a spout of water; rocket parts are hidden."""

    WATER_FRAMES = 4

    def _begin(self):
        super()._begin()
        self.m_rocket = self.m_family == 'rocket'
        # The rocket's effect ends at once and leaves the group hidden.
        self.m_life = 0.0 if self.m_rocket else 240.0
        self.m_water_wait, self.m_water_frame, self.m_water_loops = 1, 0, False
        self.m_hidden = self.m_rocket

    def _start(self, piece, slot):
        for key in ('velocity', 'gravity', 'drag', 'axis'):
            piece[key] = [0.0] * 3
        piece['spin'] = 0.0
        piece['alpha'] = self.m_alpha

    def _finish(self):
        x, y, z = self.m_translation
        if self.m_rocket:
            self._particle(0x15, (x, y - 0.5, z), 1.7)
            self._particle(self.m_effect, (x, y - 0.5, z), 1.333)
        else:
            self._particle(self.m_effect, (x, y, z), 0.5)

    def _advance(self, step):
        self.m_water_wait -= 1
        if self.m_water_wait < 0:
            self.m_water_wait = 4
            if self.m_water_loops:
                self.m_water_frame = 2 + (self.m_water_frame + 1) % 2
            else:
                self.m_water_frame += 1
                self.m_water_loops = self.m_water_frame >= 2
            # Texture U offset of the water: a quarter for each frame.
            self.m_pieces[1]['texture_shift'] = (
                self.m_water_frame / self.WATER_FRAMES)
        if self.m_life <= 50:
            self._fade(0.05, step)


class c_native_creature(_c_object_debris):
    """The lizard and the mouse, which run off when their hiding place breaks.

    Each has two running poses shown in turn. The lizard has a third for
    jumping, and is sometimes twice as big.
    """

    RUNNING, LANDING, JUMPING = 2, 1, 0

    def _begin(self):
        super()._begin()
        random = self.m_random
        self.m_lizard = self.m_family == 'lizard'
        self.m_life = 120.0 if self.m_lizard else 60.0
        self.m_size, self.m_state = 1.0, self.RUNNING
        if self.m_lizard:
            self.m_size = 1.5 if random.choose(8) else 3.0
            if random.choose(4):
                self.m_state = self.JUMPING
            if self.m_size > 2:
                self.m_state = self.LANDING
        else:
            self.m_turn_wait = _single(1 + random.fraction())
        self.m_pause, self.m_turns = 0.0, 7
        self.m_pose, self.m_pose_time = 1, 0.0
        self.m_heading = [0.0, 0.0, 0.0, 1.0]
        self.m_speed = 0.5 * self.m_size if self.m_lizard else 1.0

    def _start(self, piece, slot):
        for key in ('velocity', 'gravity', 'drag', 'axis'):
            piece[key] = [0.0] * 3
        piece['spin'] = 0.0
        piece['size'] = self.m_size if self.m_lizard else None

    def _finish(self):
        random = self.m_random
        # Towards the hit, give or take.
        toward = [-value for value in self._away_from_hit()]
        velocity = [value * self.m_speed for value in _aimed(
            toward, 0, 0.3 * QUARTER_TURN * random.spread())]
        self.m_velocity = [
            _single(value) for value in _unrotate(self.m_rotation, velocity)]
        x, _, z = self.m_velocity
        self.m_heading = _about(1, math.atan2(x, z))
        self.m_start = list(self.m_velocity), list(self.m_heading)
        if self.m_lizard:
            self.m_turn_wait = _single(2 + random.fraction())
        if self.m_state == self.JUMPING:
            self.m_velocity[1] = _single(self.m_velocity[1] + self.m_size)
            self._show(2)
        else:
            self._next_pose()

    def _show(self, pose):
        for piece in self.m_pieces:
            piece['visible'] = piece['slot'] == pose

    def _next_pose(self):
        self.m_pose_time = 0.0
        self.m_pose ^= 1
        self._show(self.m_pose)

    def _advance(self, step):
        if self.m_lizard:
            self.m_pause = _single(self.m_pause - step)
            if self.m_pause > 0 or not self._decide(step):
                return
        else:
            self.m_turn_wait = _single(self.m_turn_wait - step)
            if self.m_turn_wait <= 0:
                self._turn(1.0)
        for piece in self.m_pieces:
            piece['translation'] = [_single(a + b) for a, b in zip(
                piece['translation'], self.m_velocity)]
            piece['rotation'] = list(self.m_heading)
        self._fade_out(step)
        self.m_pose_time = _single(self.m_pose_time + step)
        if self.m_pose_time >= 1:
            self._next_pose()

    def _turn(self, least):
        random = self.m_random
        self.m_turn_wait = _single(least + 2 * random.fraction())
        self.m_heading = quaternion_product(
            self.m_heading, _about(1, 0.2 * math.pi * random.spread()))
        self.m_velocity = _rotate(
            quaternion_matrix(self.m_heading), (0.0, 0.0, self.m_speed))

    def _decide(self, step):
        """The lizard's next action; False while it stands still."""
        if self.m_state == self.RUNNING:
            self.m_turn_wait = _single(self.m_turn_wait - step)
            if self.m_turn_wait <= 0:
                self.m_turns -= 1
                if self.m_turns <= 0:
                    self.m_turns = 7
                    self.m_pause = _single(8 + 4 * self.m_random.fraction())
                    return False
                self._turn(2.0)
        elif self.m_state == self.LANDING:
            self.m_state = self.RUNNING
            self.m_pause = 40.0 if self.m_size > 2 else 10.0
            self.m_velocity, self.m_heading = map(list, self.m_start)
            self.m_pose = 1
            self._next_pose()
        else:
            self.m_pose_time = -20.0
            self.m_heading = quaternion_product(self.m_heading, _about(0, 0.5))
            velocity = self.m_velocity
            velocity[1] = _single(velocity[1] - _single(0.05) * self.m_size)
            height = _single(self.m_pieces[-1]['translation'][1] + velocity[1])
            if height <= 0:
                velocity[1] = _single(-height)
                self.m_state = self.LANDING
        return True


MODELS = {
    **dict.fromkeys(('car', 'car_12', 'sky_car_03', 'tank_07'),
                    c_native_vehicle_debris),
    **dict.fromkeys(c_native_settling_debris.SETTINGS, c_native_settling_debris),
    **dict.fromkeys(('dust_box', 'telephone_box', 'post'),
                    c_native_street_debris),
    **dict.fromkeys(c_native_tower_debris.DUST, c_native_tower_debris),
    'tower_04': c_native_karin_tower_debris,
    'tower_04_top': c_native_karin_top_debris,
    **dict.fromkeys(('palm_03', 'parasol', 'street_light'),
                    c_native_toppling_debris),
    'coconut': c_native_coconut_debris,
    'large_rock_01': c_native_large_rock_debris,
    **dict.fromkeys(('spaceship', 'bu_06'), c_native_capsule_debris),
    **dict.fromkeys(('fire_hydrant', 'rocket'), c_native_still_debris),
    **dict.fromkeys(('lizard', 'mouse'), c_native_creature),
}
