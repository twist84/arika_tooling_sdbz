"""How a fighter stands, walks and jumps in a match, one frame at a time.

Every fighter is always in one of 76 numbered states. In a frame the state
first chooses the next one from the buttons, then moves the fighter, whose
speed, gravity and floor are applied last. See
`research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math

from arika_action_clock import c_action_clock, startup_control
from arika_native_fight_data import (
    ACTIONS, BRISK, BRISK_SPEED, FALL_PULL, FIGHTERS, HEIGHT, OWN_STAND,
    SHORT_JUMP, WIDE, JUMPS as JUMP_TABLE)

UP, DOWN, BACK, AHEAD = 1, 2, 4, 8                  # while facing right
JUMP = 0x200
STAND, RECOVER, FALL, TURN = 0, 55, 35, 52
GROUND, AIR = 0, 1
# 0x4C12E0: what is walked to, the turn from the opponent, which speed.
WALKS = {1: (AHEAD, 0.0, 0), 2: (BACK, math.pi, 1),
         3: (UP, math.pi / 2, 2), 4: (DOWN, -math.pi / 2, 2),
         5: (AHEAD | UP, math.pi / 4, 3), 6: (AHEAD | DOWN, -math.pi / 4, 3),
         7: (BACK | UP, 3 * math.pi / 4, 4),
         8: (BACK | DOWN, -3 * math.pi / 4, 4)}
WALK_ACTIONS = {1: 102, 2: 103, 3: 104, 4: 105, 5: 102, 6: 102, 7: 103, 8: 103}
WALKING = {directions: state for state, (directions, _turn, _speed)
           in WALKS.items()}
# The state on the ground before a jump: then in the air, landing, its
# action, which of `m_jumps` it is, and which way it goes.
JUMPS = {9: (10, 11, 735, 1, 1), 12: (13, 14, 737, 2, -1),
         15: (16, 17, 736, 0, 1), 67: (68, 69, 735, 4, 1),
         70: (71, 72, 737, 5, -1), 73: (74, 75, 736, 3, 1)}
FLIGHTS = {jump[0]: (jump[1], *jump[2:]) for jump in JUMPS.values()}
LANDINGS = {jump[1]: jump[2] for jump in JUMPS.values()}
STEERED = 74                    # straight up: may still be moved sideways
CROUCH_FRAMES, LANDING_FRAMES = 3, 4
WALK_FASTER = 1.15
NEAR, FAR, CEILING = 4.0, 100.0, 250.0
BEHIND, TURN_NEAR, TURN_STEP = 1.745329, 5.0, 0.1221731    # 100 and 7 degrees
CATCH, CATCH_FALL = 3.5, 0.1    # how close to the floor one comes down to it
BALL, LOWEST = 1.5, -10.0       # a ball looks for the floor; below is nothing


class c_moves:
    """The numbers of one fighter and the lengths of its motions."""

    def __init__(self, number, lengths):
        """`lengths` has the frames of each (motion, variant)."""
        (self.m_size, self.m_thick, self.m_tall,
         *self.m_speeds) = FIGHTERS[number]
        self.m_number, self.m_lengths = number, lengths
        self.m_wide, self.m_height = WIDE, HEIGHT
        self.m_jumps = [
            (up, SHORT_JUMP.get(number, along) if place in (1, 2) else along,
             pull) for place, (up, along, pull) in enumerate(JUMP_TABLE)]
        self.m_fall = FALL_PULL
        self.m_actions = {slot: [dict(
            motion_id=motion, variant=variant, start_frame=start,
            end_frame=end, flags=flags, speed=BRISK_SPEED if (
                number in BRISK and 102 <= slot <= 105) else 1.0)
            for motion, variant, start, end, flags in records]
            for slot, records in ACTIONS.items()}
        if number in OWN_STAND:
            self.m_actions[101][0]['variant'] = 0

    def action(self, slot, index=0, blend=0.0):
        return c_fight_action(self.m_actions[slot], index, blend,
                              self.m_lengths)


class c_fight_action(c_action_clock):
    """An action that may begin with any of its records."""

    def __init__(self, records, index, blend, lengths):
        self.m_first = index
        super().__init__({
            place: dict(record=record, control=startup_control(records, place),
                        motion=dict(
                            fps=60.0, channel_counts=[1, 1, 0], frame_count=
                            lengths[record['motion_id'], record['variant']]))
            for place, record in enumerate(records)
            if (record['motion_id'], record['variant']) in lengths}, blend)

    def start(self, index, blend, reason, carry):
        if reason == 'initial':
            index = self.m_first
        super().start(index, blend, reason, carry)

    @property
    def frame(self):
        """Counted in the motion that plays now (0x1D7870)."""
        return int(self.m_state['sample_time'] * 60 + 1e-3)


def wrap(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


def flat_floor(start, end):
    """Where the middle of a ball rests on a level floor at 0.

    `c_stage_walls.floor` does the same with a real stage.
    """
    if start[1] < 0 or end[1] > BALL:
        return None
    if end[1] >= 0:
        return [end[0], BALL, end[2]]
    part = start[1] / (start[1] - end[1])
    return [start[0] + (end[0] - start[0]) * part, BALL,
            start[2] + (end[2] - start[2]) * part]


def push_apart(one, two):
    """0x2AC440: fighters who overlap go half of it each."""
    gap = [b - a for a, b in zip(one.m_position, two.m_position)]
    if abs(gap[1]) > one.m_moves.m_tall + two.m_moves.m_tall:
        return
    apart = math.hypot(gap[0], gap[2])
    overlap = one.m_moves.m_thick + two.m_moves.m_thick - apart
    if overlap <= 0 or not apart:
        return
    for fighter, way in ((one, -0.5), (two, 0.5)):
        fighter.m_position[0] += gap[0] / apart * overlap * way
        fighter.m_position[2] += gap[2] / apart * overlap * way


def step_match(fighters, buttons, camera=None):
    """One frame of two fighters, and of the camera that tells left."""
    for fighter, held in zip(fighters, buttons):
        fighter.step(held)
    push_apart(*fighters)
    for fighter in fighters:
        fighter.settle()
    if camera is not None:
        camera.step()
    for fighter in fighters:
        fighter.look()


class c_fighter:
    """One fighter; `m_other` is the opponent it looks at.

    `floor` and `wall` tell where a ball stops between two points, or None.
    """

    def __init__(self, moves, position=(0.0, 0.0, 0.0), floor=flat_floor,
                 wall=None):
        self.m_moves, self.m_other = moves, None
        self.m_floor, self.m_wall = floor, wall
        self.m_position = [float(value) for value in position]
        self.m_position[1] += moves.m_height        # the middle of the body
        self.m_last = list(self.m_position)
        self.m_standing = self.m_position[1]        # not while in the air
        self.m_angle = 0.0
        self.m_speed, self.m_pull = [0.0] * 3, [0.0] * 3
        self.m_state, self.m_stance, self.m_timer = STAND, GROUND, 0
        self.m_grounded, self.m_rising = True, False
        self.m_careful = False                      # flag 8
        self.m_mirrored = False                     # the camera is behind
        self.m_away = False                         # its back to the opponent
        self.m_buttons = self.m_before = 0
        self.m_target, self.m_left, self.m_way = 0.0, 0.0, 1
        self.m_slot, self.m_action = None, None
        self._play(101)

    def begin(self):
        """Stand and look at the opponent, before the first frame."""
        self._enter(STAND)

    # -- a frame ------------------------------------------------------------

    def step(self, buttons):
        """0x1CEED0: read the buttons, choose, move."""
        self.m_before, self.m_buttons = self.m_buttons, buttons
        self._choose()
        self._update()
        if self.m_stance != AIR:
            self.m_standing = self.m_position[1]

    def look(self):
        """0x1D07F0, when everybody has moved: is the opponent ahead?"""
        self.m_last = list(self.m_position)
        ahead = sum(a * b for a, b in zip(self._ahead(), self._distance()))
        self.m_away = (ahead < 0) != self.m_mirrored

    def _view(self, buttons, vertical=False, flipped=None):
        """0x1D86A0: the directions as the fighter sees them."""
        if self.m_mirrored if flipped is None else flipped:
            if buttons & (AHEAD | BACK):
                buttons ^= AHEAD | BACK
            if vertical and buttons & (UP | DOWN):
                buttons ^= UP | DOWN
        return buttons

    def _choose(self):
        state = self.m_state
        if state in (STAND, RECOVER, TURN) or state in WALKS:
            wanted = self._jump()
            if wanted is None:
                wanted = self._walk()
            if wanted is None and state in (STAND, RECOVER) and (
                    self._is_behind()):
                wanted = TURN
            if wanted is not None:
                if wanted == state:
                    self._stride()
                else:
                    self._enter(wanted)
            elif state in WALKS:
                if not self._view(self.m_buttons, True) & 0xF:
                    self._enter(STAND)
            elif state == RECOVER and self.m_action.m_finished:
                self._enter(STAND)

    def _jump(self):
        """0x1E2810"""
        new = self._view(self.m_buttons) & ~self._view(self.m_before)
        if not self.m_grounded or self.m_stance or not new & JUMP:
            return None
        view = self._view(self.m_buttons)
        jumps = (67, 70, 73) if view & UP else (9, 12, 15)
        return jumps[0 if view & AHEAD else 1 if view & BACK else 2]

    def _walk(self):
        """0x1E3D00"""
        far = math.hypot(*self._distance()[::2]) > NEAR
        view = self._view(self.m_buttons, far) & 0xF
        if view & AHEAD:                            # opposites: one wins
            view &= ~BACK
        if view & UP:
            view &= ~DOWN
        return WALKING.get(view)

    def _is_behind(self):
        """0x1E37B0"""
        x, _y, z = self._distance()
        return self.m_other is not None and math.hypot(x, z) >= TURN_NEAR and (
            abs(wrap(self._bearing() - self.m_angle)) >= BEHIND)

    def _bearing(self):
        """0x302750: where the opponent was a frame ago."""
        x, _y, z = (b - a for a, b in zip(self.m_last, self.m_other.m_last))
        return math.atan2(x, z)

    def _enter(self, state):
        """0x1CBD10"""
        if self.m_state in FLIGHTS or self.m_state == FALL:
            self._rise(False)                       # 0x1E20C0
        elif self.m_state == TURN:
            self.m_angle = self.m_target            # 0x1E3740
        self.m_state, self.m_timer = state, 0
        if state == RECOVER:
            return
        if state in WALKS:
            self._play(WALK_ACTIONS[state], blend=0.17)
            self._face()
            self._stride()
            return
        if state != FALL:                           # which keeps its speed
            self.m_speed, self.m_pull = [0.0] * 3, [0.0] * 3
        if state == STAND:
            self._play(101, blend=0.17 if self.m_stance == GROUND else 1.0)
            self._face()
        elif state == TURN:
            self.m_target = self._bearing()
            turn = wrap(self.m_target - self.m_angle)
            if turn > math.pi - 0.01:
                turn = -math.pi
            self.m_left, self.m_way = abs(turn), math.copysign(1, turn)
            self._play(108, blend=0.17)
        elif state in JUMPS:
            self._face()
            self._play(JUMPS[state][2], blend=0.02)
        elif state in FLIGHTS:
            _land, slot, place, way = FLIGHTS[state]
            up, along, self.m_pull[1] = self.m_moves.m_jumps[place]
            x, _y, z = self._ahead()
            self.m_speed = [way * along * x, up, way * along * z]
            self._play(slot, 1, 0.02)
            self.m_stance = AIR
            self._rise(True)
        elif state in LANDINGS:
            self.m_stance = GROUND
            self._play(LANDINGS[state], 3)
        elif state == FALL:
            self._play(431, blend=0.17)
            self.m_pull[1] = self.m_moves.m_fall
            self.m_stance = AIR
            self._face()
            self.m_careful = True

    def _update(self):
        state = self.m_state
        if state == STAND:
            self._advance()
            self._drift()
            if not self.m_grounded:
                self._enter(FALL)
        elif state in WALKS:
            if math.hypot(*self._distance()[::2]) > NEAR:
                self._face()
            self._advance()
            self._drift()
            if not self.m_grounded:
                self._enter(FALL)
        elif state == TURN:
            self._advance()
            self._drift()
            if self.m_left <= TURN_STEP or self.m_action.m_finished:
                self._enter(STAND)
            else:
                self.m_angle = wrap(self.m_angle + TURN_STEP * self.m_way)
                self.m_left -= TURN_STEP
        elif state in JUMPS:
            self._advance()
            self._drift()
            self.m_timer += 1
            if self.m_timer > CROUCH_FRAMES:
                self._enter(JUMPS[state][0])
        elif state in FLIGHTS or state == FALL:
            self._advance()
            if state == STEERED:
                self._steer()
            self._drift()
            if self.m_speed[1] <= 0:
                self._rise(False)
            if self.m_grounded:
                self.m_speed, self.m_pull = [0.0] * 3, [0.0] * 3
                self._enter(FLIGHTS[state][0] if state in FLIGHTS else 17)
        elif state in LANDINGS:
            self._advance()
            self._drift()
            if self.m_action.frame >= LANDING_FRAMES:
                self._enter(RECOVER)
        elif state == RECOVER:
            self._advance()
            self._drift()
            if self.m_action.m_finished:
                self._enter(STAND)

    # -- movement -----------------------------------------------------------

    def _distance(self):
        if self.m_other is None:
            return [0.0, 0.0, 0.0]
        return [b - a for a, b in zip(self.m_position,
                                      self.m_other.m_position)]

    def _ahead(self):
        return math.sin(self.m_angle), 0.0, math.cos(self.m_angle)

    def _face(self):
        """0x301CC0: turn to the opponent at once."""
        if self.m_other is not None:
            x, _y, z = self._distance()
            self.m_angle = math.atan2(x, z)

    def _stride(self):
        """0x1E4020: the speed of a walk."""
        _directions, turn, which = WALKS[self.m_state]
        angle = self.m_angle + turn
        speed = self.m_moves.m_speeds[which] * WALK_FASTER
        self.m_speed = [speed * math.sin(angle), 0.0, speed * math.cos(angle)]
        self.m_pull = [0.0] * 3

    def _steer(self):
        """0x1E22A0: once, on the way down of a jump straight up."""
        view = self._view(self.m_buttons, True, self.m_away) & 0xF
        if self.m_speed[1] >= 0 or not view or self.m_speed[0] or (
                self.m_speed[2]):
            return
        turn = (math.pi if view & BACK else 0.0) if view & (AHEAD | BACK) \
            else math.pi / 2 if view & UP else -math.pi / 2
        angle = self.m_angle + turn
        self.m_speed[0] = 0.5 * math.sin(angle)
        self.m_speed[2] = 0.5 * math.cos(angle)

    def _rise(self, rising):
        self.m_rising = self.m_careful = rising     # flags 0x28

    def _drift(self):
        """0x1CB6E0: move, pull, stay near the opponent, find the floor."""
        for axis in range(3):
            self.m_position[axis] += self.m_speed[axis]
            self.m_speed[axis] += self.m_pull[axis]
        self.m_position[1] = min(self.m_position[1], CEILING)
        x, _y, z = self._distance()
        far = math.hypot(x, z)
        if far > FAR:
            self.m_position[0] += x / far * (far - FAR)
            self.m_position[2] += z / far * (far - FAR)
        self._land()

    def settle(self):
        """0x1D0E60, after all have moved: the walls, and the floor again."""
        x, y, z = self.m_position
        stop = self.m_wall and self.m_wall(
            self.m_last, self.m_position, self.m_moves.m_wide)
        if stop:
            fell = y - self.m_last[1]
            if abs(fell) > 1e-5:
                y = stop[1] + math.copysign(min(
                    abs(y - stop[1]), self.m_moves.m_wide / 2), fell)
            self.m_position = [stop[0], y, stop[2]]
        self._land()

    def _land(self):
        if self.m_rising:
            self.m_grounded = False
            return
        reach = CATCH_FALL if self.m_careful else CATCH
        spot = self._find_floor(reach)
        self.m_grounded = spot is not None
        if spot is not None:
            self.m_position = spot

    def _find_floor(self, reach):
        """0x2FFE90: a ball goes from where one was to below one's feet."""
        height = self.m_moves.m_height
        x, y, z = self.m_position
        tall, further = max(height, reach), 1 + reach / (2 * max(height, reach))
        start = [self.m_last[0], self.m_last[1] + tall - 0.5, self.m_last[2]]
        end = [start[0] + (x - start[0]) * further, y - tall - reach,
               start[2] + (z - start[2]) * further]
        stop = self.m_floor(start, end)
        if stop is None:
            return [x, LOWEST, z] if y < LOWEST else None
        stop[1] += height - BALL
        return stop if y - stop[1] <= reach else None

    # -- actions ------------------------------------------------------------

    def _play(self, slot, index=0, blend=0.0):
        self.m_slot = slot
        self.m_action = self.m_moves.action(slot, index, blend)

    def _advance(self):
        self.m_action.step(1 / 60)
