"""Debris motion for rocks, boxes, boards, houses, bushes and trees.

Two models cover 21 break families of the EU beta; those of single objects are
in arika_native_stage_debris_objects. Solid pieces are thrown
and drop to the ground. Leaves drift down with random sideways gusts while the
tree's trunk topples and fades. The original has a separate create and update
routine per family; the differences are the settings below. Addresses are in
arika_native_stage_break_effects.FAMILIES and tests/stage_break_oracle.py runs the
original code beside this model.

Conventions are those of arika_native_stage_break_runtime: pieces live in the
space of their group, and motion is rounded to float32.
"""
import math

from arika.stage.native_stage_break_effects import native_break_class
from arika.stage.native_stage_break_runtime import (
    _nonzero, _rotate, _single, _unrotate, c_native_random,
    c_native_stage_debris, quaternion_matrix, turn_piece)
from arika.stage.native_stage_debris_tables import (
    GUSTS, NUMBERS, OBJECT_NUMBERS, number_family)

QUARTER_TURN = math.pi / 2
JITTER = 2.0
REST_SPEED = 0.30000001192092896
SOLID_LIFE = 120.0
OBJECT_EFFECT = 14

# Settings of the thrown families.
#   variant: a fixed number, 'random' (one of two), or 'value' (class value 1)
#   aim: 'away' throws a piece away from the hit, 'out' from the group's centre
#   lift: (least, range) upward speed for each aim; gravity likewise
#   steady: class value that counts the slots left exactly in place, or None
#   ground, bounce: None for bounce means the piece sticks where it lands
#   timed: whether movement is scaled by the frame time
_BOX = dict(
    variant=1, aim=('away', 'away'), lift={'away': (2, 1.5)}, turn=0.5,
    gravity={'away': -0.15}, steady=1, ground=1.0, bounce=-0.25, timed=True,
    grounded_variants=(1,), spin=1.0, speed=1.0)
_BOARD = dict(
    variant='random', aim=('away', 'out'),
    lift={'away': (3.5, 0.3), 'out': (2, 2)}, turn=0.5,
    gravity={'away': -0.15, 'out': -0.2}, steady=1, ground=1.0, bounce=-0.5,
    timed=False, grounded_variants=(0, 1), spin=1.0, speed=1.0)
_HOUSE = dict(
    _BOARD, variant=1, lift={'away': (1.5, 2), 'out': (1, 1)}, turn=0.25,
    gravity={'away': -0.15, 'out': -0.15}, bounce=-0.25, spin=0.2, speed=0.5)
_ITIF = dict(
    _BOX, variant='random', aim=('away', 'out'),
    lift={'away': (2, 1.5), 'out': (2, 2)},
    gravity={'away': -0.15, 'out': -0.2}, steady=None, ground=0.0, bounce=None)
SOLID = {
    'large_box': _BOX, 'small_box': _BOX,
    'rock_05': dict(_BOX, variant='value', steady=None),
    'itif_1': _ITIF, 'itif_2': _ITIF,
    'board': _BOARD, 'barrel': dict(_BOARD, variant=1),
    'highway': dict(_HOUSE, variant='random', speed=1.0,
                    lift={'away': (1.5, 2), 'out': (1, 2)}),
    'house_05': _HOUSE, 'house_12': _HOUSE,
    'large_rock_05': dict(
        _BOX, aim=('away', 'out'), lift={'away': (2, 1.5), 'out': (2, 2)},
        gravity={'away': -0.15, 'out': -0.2}, bounce=-0.25, steady=None,
        grounded_variants=(0, 1), spin=0.5, speed=0.5),
}

# Settings of the leaves.
#   lift: least height added to a leaf; up to 1 more is random
#   level: the group is placed at height zero, keeping its own turn and size
#   gusts: slots that drift; None means every leaf (fewer in tree_03)
_TREE = dict(lift=5.0, level=False, gusts=None, timed_topple=True, flip=True,
             linear_fade=False)
_BUSH = dict(life=240.0, fade_life=10.0, fade=0.1)
LEAVES = {
    'bush': _BUSH, 'agessa_bush': _BUSH, 'bush_02': _BUSH,
    'bush_06': dict(_BUSH, fade_life=20.0, fade=None),
    'tree': dict(_TREE, lift=25.0, gusts=(1, 2, 3, 6)),
    'tree_12': dict(_TREE, lift=12.0),
    'agessa': dict(_TREE, lift=0.0),
    'tree_02': dict(_TREE, lift=10.0, level=True, timed_topple=False),
    'tree_03': dict(_TREE, lift=25.0, level=True, timed_topple=False),
    'tree_06': dict(_TREE, lift=10.0, level=True, timed_topple=False,
                    flip=False, linear_fade=True),
}
TREE_LIFE, TREE_FADE_LIFE, TRUNK_FADE_LIFE = 300.0, 20.0, 250.0
LEAF_FALL_LIMIT = -0.25
TOPPLE_STEP, TOPPLE_LIMIT = -0.000135, -0.01
TRUNK_DAMPING = 0.8999999761581421
# 0x28A7B0 shrinks the whole group once its pieces have been set in motion.
GROUP_SHRINK = {'itif_1': 0.7}


def group_is_level(family):
    """Whether the original puts this family's debris group at height zero."""
    return (family in ('tower_03', 'tower_07') or
            bool(LEAVES.get(family, {}).get('level')))


def debris_piece_names(info, children):
    """The pieces of a class by slot, given the group's children in order."""
    return (*tuple(children)[:info['ordered_pieces']], *info['pieces'])


def group_shrink(family):
    """How much smaller the group is drawn than the object it replaces."""
    return GROUP_SHRINK.get(family, 1.0)


def create_native_stage_debris(class_name, *arguments, **options):
    """Debris of any class whose motion is recovered."""
    family = native_break_class(class_name)['family']
    if family in SOLID:
        return c_native_solid_debris(class_name, *arguments, **options)
    if family in LEAVES:
        return c_native_leaf_debris(class_name, *arguments, **options)
    if native_break_class(class_name)['motion_recovered']:
        # Imported here because that module builds on this one.
        from arika.stage.native_stage_debris_objects import MODELS
        if family in MODELS:
            return MODELS[family](class_name, *arguments, **options)
    for option in ('direction', 'flags'):
        options.pop(option, None)
    return c_native_stage_debris(class_name, *arguments, **options)


def _flat_direction(vector):
    length = math.hypot(vector[0], vector[2])
    return [vector[0] / length, 0.0, vector[2] / length] if length else [0.0] * 3


def _aimed(direction, tilt, turn):
    """0x106AC0 with negated angles: turn about Y, then tilt about X."""
    x, y, z = direction
    x, z = (math.cos(turn) * x - math.sin(turn) * z,
            math.cos(turn) * z + math.sin(turn) * x)
    return [x, math.cos(tilt) * y + math.sin(tilt) * z,
            math.cos(tilt) * z - math.sin(tilt) * y]


class _c_native_debris:
    """Pieces, placement and the update shared by both models."""

    def __init__(self, class_name, pieces, placement, hit, random=None,
                 power=1.0, direction=None, flags=0):
        info = native_break_class(class_name)
        self.m_info = info
        self.m_family = info['family']
        self.m_random = random or c_native_random()
        self.m_translation = [float(v) for v in placement['translation']]
        self.m_scale = [float(v) for v in placement['scale']]
        self.m_rotation = quaternion_matrix(placement['rotation'])
        self.m_hit = [float(v) for v in hit]
        self.m_power = power
        self.m_flags = flags
        # Translation inside the parent node; only bu_06 needs it.
        self.m_local = placement.get('local', placement['translation'])
        self.m_alpha = 1.0
        self.m_running = True
        self.m_particles = []
        self.m_pieces = []
        self.m_hidden = False  # the whole group is never drawn
        self.m_creature = None  # class of an animal the break lets loose
        # Without an attack, assume it travels from the hit to the object.
        self.m_direction = _flat_direction(direction if direction else [
            b - a for a, b in zip(hit, self.m_translation)])
        numbers = NUMBERS.get(number_family(self.m_family))
        if numbers:
            self.m_speeds, self.m_spins = numbers[1], numbers[3]
        self.m_numbers = {
            key: tuple(row for _, row in rows)
            for key, rows in OBJECT_NUMBERS.get(self.m_family, {}).items()}
        self._begin()
        originals = {}
        for slot, name in enumerate(debris_piece_names(info, pieces)):
            piece = originals.get(name)
            if piece is None or slot < info['piece_count']:
                piece = originals[name] = {
                    'translation': [float(v) for v in pieces[name]['translation']],
                    'rotation': [float(v) for v in pieces[name]['rotation']],
                    # Never refreshed while creating, so later shifts are absent.
                    'world': self._world(pieces[name]['translation']),
                    'radius': pieces[name].get('radius', 0.0)}
            if slot >= info['piece_count']:
                piece = dict(piece, **{
                    key: list(piece[key])
                    for key in ('translation', 'rotation', 'world')})
            piece.update(name=name, slot=slot, copy=slot >= info['piece_count'],
                         alpha=1.0)
            self._start(piece, slot)
            for key in ('translation', 'velocity', 'gravity', 'drag', 'axis'):
                piece[key] = [_single(value) for value in piece[key]]
            piece['spin'] = _single(piece['spin'])
            self.m_pieces.append(piece)
        self._finish()

    def _world(self, translation):
        scaled = [a * b for a, b in zip(translation, self.m_scale)]
        return [a + b for a, b in zip(
            _rotate(self.m_rotation, scaled), self.m_translation)]

    def _particle(self, effect, position, scale=1.0):
        self.m_particles.append({
            'effect': effect, 'position': list(position), 'scale': scale})

    def _away_from_hit(self):
        return _flat_direction(
            [b - a for a, b in zip(self.m_hit, self.m_translation)])

    def _jitter(self, piece):
        for axis in (2, 1, 0):
            piece['translation'][axis] += JITTER * self.m_random.spread()

    def _random_axis(self):
        return [self.m_random.spread() for _ in range(3)][::-1]

    @staticmethod
    def _accelerate(piece, force, step):
        piece['velocity'] = [
            _single(a + _single(b * step))
            for a, b in zip(piece['velocity'], piece[force])]

    def _slow(self, piece, step):
        """Apply drag; an axis stops once drag no longer opposes it."""
        if not _nonzero(piece['drag']):
            return False
        self._accelerate(piece, 'drag', step)
        for axis in range(3):
            if piece['velocity'][axis] * piece['drag'][axis] > 0:
                piece['velocity'][axis] = piece['drag'][axis] = 0.0
        return True

    def update(self, frame_seconds=1 / 60):
        """Run one update; False once the effect has ended."""
        if not self.m_running:
            return False
        step = _single(60 * _single(frame_seconds))
        self.m_life = _single(self.m_life - step)
        if self.m_life <= 0:
            self.m_running = False
            return False
        self._advance(step)
        return True

    def _fade(self, rate, step):
        if self.m_alpha > 0:
            self.m_alpha = max(0.0, _single(self.m_alpha - _single(rate) * step))
        for piece in self.m_pieces:
            piece['alpha'] = self.m_alpha


class c_native_solid_debris(_c_native_debris):
    """Rocks, boxes, boards, barrels, walls of houses and road sections."""

    def _begin(self):
        self.m_life = SOLID_LIFE
        self.m_landed = False
        self.m_landing_life = 0.0
        self.m_settings = settings = SOLID[self.m_family]
        values = self.m_info['values']
        self.m_steady = (len(self.m_info['pieces']) if settings['steady'] is None
                         else values[settings['steady']])
        if self.m_family == 'large_rock_05':
            self.m_steady = values[0] - 1
        variant = settings['variant']
        if variant == 'random':
            variant = self.m_random.choose(2)
        elif variant == 'value':
            variant = values[1]
        elif self.m_family == 'barrel':
            self.m_random.next()  # drawn, then overwritten with 1
        self.m_variant = variant

    def _start(self, piece, slot):
        random, settings = self.m_random, self.m_settings
        if slot >= self.m_steady:
            self._jitter(piece)
        aim = settings['aim'][self.m_variant]
        row = self.m_variant
        if self.m_family in ('highway', 'house_05', 'house_12'):
            # Loose pieces always fly away from the hit, at the first row's speeds.
            if slot >= self.m_steady:
                aim = 'away'
            if aim == 'away':
                row = 0
        speed = self.m_speeds[row][slot]
        if aim == 'away':
            self._throw(piece, slot, speed)
        else:
            speed *= settings['speed']
            if self.m_family not in ('itif_1', 'itif_2', 'large_rock_05'):
                speed *= self.m_power
            piece['velocity'] = [
                value * speed for value in _flat_direction(piece['translation'])]
            least, extra = settings['lift']['out']
            piece['velocity'][1] = least + extra * random.fraction()
        piece['gravity'] = [0.0, settings['gravity'][aim], 0.0]
        piece['drag'] = [value * -0.001 for value in piece['velocity']]
        if self.m_family in ('highway', 'house_05', 'house_12'):
            second, first = random.spread(), random.spread()
            piece['axis'] = [0.5 * first, 0.5 * second, 0.0]
        elif self.m_family == 'board' and slot == 0:
            piece['axis'] = [0.0, random.spread(), 0.0]
        else:
            piece['axis'] = self._random_axis()
        piece['spin'] = settings['spin'] * (
            self.m_spins[self.m_variant][slot] * random.spread())
        self._piece_particle(piece, slot)

    def _throw(self, piece, slot, speed):
        random = self.m_random
        turn = self.m_settings['turn'] * QUARTER_TURN * random.spread()
        speed *= self.m_power
        velocity = [value * speed for value in _aimed(self._away_from_hit(), 0, turn)]
        least, extra = self.m_settings['lift']['away']
        if slot == 0 and self.m_family in ('board', 'barrel'):
            least = 1.5
        velocity[1] = least + extra * random.fraction()
        piece['velocity'] = _unrotate(self.m_rotation, velocity)

    def _piece_particle(self, piece, slot):
        family, (x, y, z) = self.m_family, piece['world']
        if family == 'highway' and slot % 4 == 1:
            self._particle(12, (x, y - 1, z + 1), 2.5)
        elif family in ('house_05', 'house_12') and slot < 3:
            self._particle(self.m_info['particles'][0], (x, y, z),
                           1.2 + 0.3 * self.m_random.fraction())
        elif family == 'large_rock_05' and slot < self.m_steady and slot % 2:
            self._particle(0, (x, y, z))

    def _finish(self):
        family, particles = self.m_family, self.m_info['particles']
        if family in ('house_05', 'house_12'):
            self._particle(OBJECT_EFFECT, self.m_hit, 4.0)
        elif family in ('board', 'barrel'):
            self._particle(particles[0], self.m_hit)
        elif family != 'highway':
            self._particle(particles[0], self.m_translation,
                           0.5 if family == 'itif_1' else 1.0)
        if family in ('itif_1', 'itif_2'):
            # One break in four also lets a small lizard loose (0x28B050).
            if self.m_random.choose(4) == 1:
                self.m_creature = 'CStg01LizardFunc'

    def _advance(self, step):
        if self.m_life <= 10:
            self.m_landed = True
        for piece in self.m_pieces:
            self._move(piece, step)
        if not self.m_landed:
            return
        rate = 0.0
        if _single(self.m_landing_life - self.m_life) > 20:
            rate = 0.02
        if self.m_life <= 10:
            rate = 0.05
        if rate:
            self._fade(rate, step)

    def _move(self, piece, step):
        settings = self.m_settings
        if _nonzero(piece['gravity']):
            self._accelerate(piece, 'gravity', step)
        self._slow(piece, step)
        scale = step if settings['timed'] else 1.0
        position = [_single(a + _single(b * scale)) for a, b in zip(
            piece['translation'], piece['velocity'])]
        if (self.m_variant in settings['grounded_variants'] and
                position[1] < settings['ground']):
            position[1] = settings['ground']
            if settings['bounce'] is None:
                piece['velocity'] = [0.0] * 3
                piece['drag'] = [0.0] * 3
                # 0x28B5D4: the first four stop dead, the rest keep rolling.
                piece['spin'] = (0.0 if piece['slot'] < 4 else
                                 _single(piece['spin'] * _single(0.8)))
            else:
                speed = _single(piece['velocity'][1] * settings['bounce'])
                piece['velocity'][1] = speed
                if speed < REST_SPEED:
                    piece['spin'] = 0.0
                    for key in ('velocity', 'gravity', 'drag'):
                        piece[key] = [0.0] * 3
            if not self.m_landed:
                self.m_landed, self.m_landing_life = True, self.m_life
        piece['translation'] = position
        turn_piece(piece, step)


class c_native_leaf_debris(_c_native_debris):
    """Bushes, and trees with a trunk in slot 0."""

    def _begin(self):
        self.m_settings = LEAVES[self.m_family]
        self.m_gusts = GUSTS[self.m_family][1]
        self.m_tree = 'life' not in self.m_settings
        if self.m_tree:
            self.m_life = TREE_LIFE
            self.m_trunk_alpha = 1.0
            slots = self.m_settings['gusts'] or range(1, len(self.m_info['pieces']))
            if self.m_family == 'tree_03':
                slots = range(1, 6 if self.m_info['values'][0] else 5)
            self.m_drifting = set(slots)
            self.m_variant = 0
        else:
            self.m_life = self.m_settings['life']
            self.m_drifting = set(range(len(self.m_info['pieces'])))
            self.m_variant = self.m_random.choose(2)

    def _start(self, piece, slot):
        if self.m_tree and slot == 0:
            self._topple(piece)
            return
        random, settings = self.m_random, self.m_settings
        if self.m_tree:
            piece['translation'][1] += settings['lift'] + random.fraction()
            direction = (self.m_direction if settings['level']
                         else self._away_from_hit())
            tilt = -0.5 * QUARTER_TURN * random.fraction()
            turn = 0.75 * QUARTER_TURN * random.spread()
            if settings['flip']:
                turn -= math.pi
                reverse = direction[2] < 0
            else:
                tilt -= math.pi / 4
                reverse = direction[2] > 0
            row = 0
            if self.m_family == 'tree_03':
                row = 2 * self.m_info['values'][0]
        else:
            piece['translation'][0] += 3 * random.spread()
            piece['translation'][2] += 3 * random.spread()
            direction = self._away_from_hit()
            tilt = -0.5 * QUARTER_TURN * random.fraction()
            turn = 0.75 * QUARTER_TURN * random.spread()
            reverse = direction[2] > 0
            row = self.m_variant
        speed = self.m_speeds[row][slot]
        velocity = [value * speed for value in _aimed(
            direction, -tilt if reverse else tilt, turn)]
        if not self.m_tree and self.m_variant == 0:
            velocity[1] += 0.4 + random.fraction() / 2
        piece['velocity'] = _unrotate(self.m_rotation, velocity)
        piece['drag'] = [value * -0.01 for value in piece['velocity']]
        piece['gravity'] = [0.0, -0.005 if self.m_tree else -0.0075, 0.0]
        piece['fall_limit'] = LEAF_FALL_LIMIT if self.m_tree else _single(
            -0.2 - random.fraction() / 20)
        piece['axis'] = self._random_axis()
        spin = self.m_spins[0][slot] * random.spread()
        piece['spin'] = 0.05 + spin / 10 if self.m_tree else spin

    def _topple(self, piece):
        """The trunk falls away from the hit, slowly at first."""
        away = self._away_from_hit()
        local = _unrotate(self.m_rotation, away)
        push = 0.0 if self.m_family == 'agessa' else 0.075
        piece['velocity'] = [value * push for value in local]
        piece['gravity'] = [0.00075 * local[0], -0.00075, 0.00075 * local[2]]
        piece['drag'] = [0.0] * 3
        piece['axis'] = [-local[2], local[1], local[0]]
        piece['spin'] = 0.0

    def _finish(self):
        if not self.m_tree:
            return
        effect, position = self.m_info['particles'][0], list(self.m_translation)
        if self.m_family == 'tree_03':
            position[1] = 7.0
        elif self.m_family == 'tree_06':
            position = self.m_pieces[0]['world']
        self._particle(effect, position,
                       0.5 if self.m_family == 'agessa' else 1.0)

    def _advance(self, step):
        for piece in self.m_pieces:
            self._move(piece, step)
        settings = self.m_settings
        if not self.m_tree:
            if self.m_life < settings['fade_life']:
                if settings['fade'] is None:
                    self._fade_linearly(settings['fade_life'])
                else:
                    self._fade(settings['fade'], step)
            return
        if self.m_life <= TREE_FADE_LIFE:
            if settings['linear_fade']:
                self._fade_linearly(TREE_FADE_LIFE)
            else:
                self._fade(0.05, step)
        if self.m_life <= TRUNK_FADE_LIFE:
            self.m_trunk_alpha = max(0.0, _single(
                self.m_trunk_alpha - _single(0.01) * step))
        self.m_pieces[0]['alpha'] = self.m_trunk_alpha

    def _fade_linearly(self, fade_life):
        self.m_alpha = max(0.0, self.m_life / fade_life)
        for piece in self.m_pieces:
            piece['alpha'] = self.m_alpha

    def _move(self, piece, step):
        trunk = self.m_tree and piece['slot'] == 0
        drifting = piece['slot'] in self.m_drifting
        if _nonzero(piece['gravity']):
            self._accelerate(piece, 'gravity', step)
            if drifting:
                piece['velocity'][1] = max(
                    piece['velocity'][1], piece['fall_limit'])
        if trunk and self.m_family != 'agessa':
            piece['velocity'] = [
                _single(value * TRUNK_DAMPING) for value in piece['velocity']]
        if not self._slow(piece, step) and drifting:
            for axis in (0, 2):
                gust = _single(self.m_gusts[self.m_random.choose(4)])
                piece['velocity'][axis] = gust
                piece['drag'][axis] = _single(-0.01 * gust)
        piece['translation'] = [_single(a + _single(b * step)) for a, b in zip(
            piece['translation'], piece['velocity'])]
        if trunk:
            change = TOPPLE_STEP * (step if self.m_settings['timed_topple'] else 1)
            piece['spin'] = max(_single(TOPPLE_LIMIT),
                                _single(piece['spin'] + change))
        turn_piece(piece, step)
