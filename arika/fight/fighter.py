"""How a fighter stands, walks and jumps in a match, one frame at a time.

Every fighter is always in one of 76 numbered states. In a frame the state
first chooses the next one from the buttons, then moves the fighter, whose
speed, gravity and floor are applied last. See
`research/NATIVE_FIGHT_MOVEMENT.md`.
"""
from bisect import bisect_right
import math
import random

import numpy as np

from arika.motion.action_clock import c_action_clock, startup_control
from arika.fight.computer import CAREFUL_FOR
from arika.fight.fighter_attacks import begin_attack
from arika.fight.fighter_homing import (
    BREAKS_OFF, HOMES, HOMES_HARD, HOMING, KI as HOMING_KI, LEAPS_ON,
    NOT_FROM, THROWN_OFF, script as home)
from arika.fight.fighter_reactions import (
    CATCHES, DAZES, EATS, ENDS, ESCAPES, FLINCHES, GUARDED, HIT, KEEPS,
    LAUNCHED, LAUNCHED_HIGH, BLOWN, LIE, LIE_FACE, RISES, react)
from arika.fight.fighter_throws import (
    GRABBED, GRABS, HELD, HELPLESS, MAY_GRAB, THROWS, grab, throw)
from arika.fight.fighter_specials import SPECIAL, actions, c_specials, special
from arika.formats.hits import (
    FOR_THROWS, GRABBING, HOLDS_NOTHING, NO_BLOW, PARRIES)
from arika.fight.gaze import AT_ONCE, CARELESS, FINDS, LETS_GO, WATCHES
from arika.fight.native_computer_data import DAMAGES, DEFENCES
from arika.fight.native_fight_data import (
    ACTIONS, AGAIN, ATTACK_ENDS, BACK_DASH_SPEED, BARS, BRISK, BRISK_SPEED,
    DASH_KI, DASH_SPEED, FALL_PULL, FALL_SPEED, FIGHTERS, HEIGHT,
    HOVER_FASTER, HOVER_KI, KI_PER_FRAME, KI_WAIT, OWN_ACTIONS, OWN_STAND,
    SAME_SWING, SHORT_JUMP, WIDE, JUMPS as JUMP_TABLE)
from arika.fight.native_hit_data import (
    DAMAGE, DEFENCE, FIRST_ATTACK, HEALTH, HIT_SHAKES, HIT_SHAKING, MOST_SUPER,
    STOPS, WEIGHT)
from arika.formats.face_player import f32
from arika.fight.native_sound_data import (
    BEATEN, BLOW_VOICES, COMMON, CRY, CUES, EFFECT, HIT_SOUNDS, OWN,
    OWN_HIT_SOUNDS, SILENT, SPARK, STILL, VOICE, WHISTLE, WHISTLE_BEFORE)
from arika.stage.native_stage_break_runtime import quaternion_product
from arika.fight.nimbus import mount
from arika.fight.speech import ANGRY, HURTS, RESTS
from arika.fight.tint import BLACK, c_tint
from arika.motion.pose import rounded, sample_rounded
from arika.fight.skills import (
    ALL_HITS, GUARD_CANCEL, LEAST_DEFENCE, MOST_ATTACK, SHOTS_ONLY, c_skills)
from arika.stage.stage_walls import LIFTS, SOFT, side_of
from arika.fight.sword import (
    GRIP, HAND, HEAVIER, SHEATHED, SLOWER, SWORDS, c_sword)

LEVEL = 0.0, 0.0, 0.0, 1.0                          # not turned at all
UP, DOWN, BACK, AHEAD = 1, 2, 4, 8                  # while facing right
HEAVY, GUARD, LIGHT, JUMP = 0x40, 0x80, 0x100, 0x200
STAND, RECOVER, FALL, TURN = 0, 55, 35, 52
DESCEND, BLOCK, HOVER, ATTACK = 34, 43, 32, 53
GROUND, AIR, HOVERING, LYING = 0, 1, 2, 3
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
LEAPS = {68, 71, 74}                    # the high ones raise dust
LANDINGS = {jump[1]: jump[2] for jump in JUMPS.values()}
# Dashes: which way, the action, how the speed ends.
DASHES = {18: (1, 110, 5.0), 19: (-1, 111, 0.1), 20: (-1, 112, 10.0),
          21: (1, 113, 10.0)}
DASH_WAYS = {UP: 20, DOWN: 21, AHEAD: 18, BACK: 19}
DASH_FRAMES, CIRCLE_FRAMES = 18, 15
TAP_FRAMES, TAPPED_FRAMES = 14, 3       # to press a direction again
HANG_FRAMES = 6                         # in the air before one may hover
STILL_HOVERING = {*range(9), 43, 45, 52, 55}    # 0x4A0C70
REACTIONS = {*range(HIT, 43), GUARDED, EATS, *ESCAPES, CATCHES, KEEPS, ENDS,
             HELD,
             LIE_FACE}
HOMES_IN = {HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF}
# In so many frames a swing may still become a homing attack; those after the
# first one, and one out of a dash at any time, only when they hit.
HOMES_LATE = 10
MOST_DAMAGE_LESS = 0.8
JUMP_SAFE = 12                          # frames in which nobody grabs one
# From which one may bat blasts back (0x4A0C50); blows need a cancel.
MAY_CATCH = {*range(18), 39, 43, 45, 52, 55, *range(67, 79)}
CATCH_WAIT, CATCH_HOLDS = 10, 3
STEERED = 74                    # straight up: may still be moved sideways
CROUCH_FRAMES, LANDING_FRAMES = 3, 4
WALK_FASTER = 1.15
MORE_POWER, MORE_SPEED = 0.3, 0.5       # 0x4F9918: powered up
QUICK = 3.0                             # 0x4F9614
NEAR, FAR, CEILING = 4.0, 100.0, 250.0
BEHIND, TURN_NEAR, TURN_STEP = 1.745329, 5.0, 0.1221731    # 100 and 7 degrees
CATCH, CATCH_FALL = 3.5, 0.1    # how close to the floor one comes down to it
BALL, LOWEST = 1.5, -10.0       # a ball looks for the floor; below is nothing


# The line around one with armour, against shots or blows or both (0x47C4E0);
# how it lights up when that takes one (0x47C500); a Super Saiyan (0x494950).
BLUE_LINE, RED_LINE = (0.0, 0.0, 0.6, 1.0), (0.6, 0.0, 0.0, 1.0)
BLUE, RED = (0.1, 0.1, 1.0, 1.0), (1.0, 0.3, 0.3, 1.0)
GILDED = 1.0, 1.0, 0.6, 1.0


class c_moves:
    """The numbers of one fighter and the lengths of its motions."""

    def __init__(self, number, lengths, trails=None, hits=None, turns=None):
        """`lengths` has the frames of each (motion, variant)."""
        (self.m_size, self.m_thick, self.m_tall,
         *self.m_speeds) = FIGHTERS[number]
        self.m_number, self.m_lengths = number, lengths
        self.m_trails = {} if trails is None else trails
        self.m_turns = {} if turns is None else turns
        self.m_ends = ATTACK_ENDS[number]
        self.m_hits = {} if hits is None else hits  # by motion and variant
        self.m_wide, self.m_height = WIDE, HEIGHT
        self.m_jumps = [
            (up, SHORT_JUMP.get(number, along) if place in (1, 2) else along,
             pull) for place, (up, along, pull) in enumerate(JUMP_TABLE)]
        self.m_fall, self.m_bars = FALL_PULL, BARS.get(number, 4)
        self.m_actions = {
            slot: [self._record(slot, *record) for record in records]
            for slot, records in {
                **ACTIONS, **actions(number),
                **OWN_ACTIONS.get(number, {})}.items()}
        if number in OWN_STAND:
            for slot in (101, 401):
                self.m_actions[slot][0]['variant'] = 0

    def _record(self, slot, motion, variant, start, end, flags, speed=1.0):
        if self.m_number in BRISK and 102 <= slot <= 105:
            speed = BRISK_SPEED
        return dict(motion_id=motion, variant=variant, start_frame=start,
                    end_frame=end, flags=flags & ~AGAIN, speed=speed,
                    again=bool(flags & AGAIN))

    def action(self, slot, index=0, blend=0.0, before=None):
        records = self.m_actions[slot]
        if not any((one['motion_id'], one['variant']) in self.m_lengths
                   for one in records):
            records, index = self.m_actions[101], 0     # stands there instead
        return c_fight_action(records, index, blend,
                              self.m_lengths, self.m_trails, before,
                              self.m_turns)


class c_fight_action(c_action_clock):
    """An action that may begin with any of its records."""

    m_changed = False

    def __init__(self, records, index, blend, lengths, trails=None,
                 before=None, turns=None):
        self.m_first, self.m_records = index, records
        self.m_lengths = lengths
        self.m_trails = {} if trails is None else trails
        self.m_turns = {} if turns is None else turns
        self.m_rounded = {}                         # of them, by its id
        self.m_trail, self.m_moved = (0.0,) * 3, (0.0,) * 3
        self.m_faced = self.m_turned = LEVEL
        if before is not None:
            self.m_moved, self.m_turned = before.m_moved, before.m_turned
            if before.m_records is records and not before.m_finished and (
                    before.m_index != index) and self._goes_on(
                        before.m_index, index):
                self.m_trail, self.m_faced = before.m_trail, before.m_faced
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
        if index not in self.m_segments:        # the arcade disc has fewer
            index = max((one for one in self.m_segments if one < index),
                        default=min(self.m_segments))
        super().start(index, blend, reason, carry)

    def _goes_on(self, old, new):
        """0x1D6FE0, 0x1D7120: the same motion, only another part of it."""
        old, new = self.m_records[old], self.m_records[new]
        return not new['again'] and all(
            old[key] == new[key] for key in ('motion_id', 'variant'))

    def step(self, seconds):
        """Also take the way of the bone `Trans`, which moves the fighter.

        When an action is over, its last bit is repeated (0x1D7870 returns).
        """
        if self.m_finished:
            return super().step(seconds)
        old = self.m_index
        out = super().step(seconds)
        new = old if self.m_finished else self.m_index
        self.m_changed = new != old                 # +0xA9: goes on
        if new != old and not self._goes_on(old, new):
            self.m_trail, self.m_faced = (0.0,) * 3, LEVEL
        record = self.m_records[new]
        place = self._way(self.m_trails.get(
            (record['motion_id'], record['variant'])))
        self.m_moved = tuple(a - b for a, b in zip(place, self.m_trail)) if (
            any(abs(value) > 1e-5 for value in place)) else (0.0,) * 3
        self.m_trail = place
        faced = self._facing(self.m_turns.get(
            (record['motion_id'], record['variant'])))
        self.m_turned = quaternion_product(
            (*(-part for part in self.m_faced[:3]), self.m_faced[3]), faced)
        self.m_faced = faced
        return out

    def _facing(self, track):
        if track is None:
            return LEVEL
        if id(track) not in self.m_rounded:         # held, so its id stays
            self.m_rounded[id(track)] = track, rounded(
                dict(zip(('times', 'values'), track)))
        return tuple(sample_rounded(
            *self.m_rounded[id(track)][1], f32(self.m_state['sample_time']),
            'rotation'))

    def _way(self, track):
        if track is None:
            return (0.0,) * 3
        times, values = track
        time = self.m_state['sample_time']
        after = bisect_right(times, time + 1e-6)
        if not after or after == len(times):
            return tuple(values[max(0, after - 1)])
        part = (time - times[after - 1]) / (times[after] - times[after - 1])
        return tuple(a + (b - a) * max(0.0, part) for a, b in zip(
            values[after - 1], values[after]))

    @property
    def length(self):
        """All frames of the motion, whatever part of it is played."""
        record = self.m_records[max(0, min(
            self.m_index, len(self.m_records) - 1))]
        return self.m_lengths[record['motion_id'], record['variant']]

    @property
    def frame(self):
        """Counted in the motion that plays now (0x1D7870)."""
        return int(self.m_state['sample_time'] * 60 + 1e-3)


def wrap(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


# How fast one must hit a wall or the floor, and how straight (0x4F9794).
SLAMS = (1.3, math.cos(math.radians(60))), (4.5, math.cos(math.radians(30)))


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
    if one.m_unpushed or two.m_unpushed:
        return
    gap = [b - a for a, b in zip(one.m_position, two.m_position)]
    if abs(gap[1]) > one.m_moves.m_tall + two.m_moves.m_tall:
        return
    apart = math.hypot(gap[0], gap[2])
    lying = [fighter.m_stance == LYING for fighter in (one, two)]
    overlap = sum(fighter.m_moves.m_thick * (1.5 if lies else 1.0)
                  for fighter, lies in zip((one, two), lying)) - apart
    if overlap <= 0 or not apart:
        return
    one.m_touched = two.m_touched = True            # 0x2AD224
    if any(lying):                                  # 0x2AC650
        slack, part = 0.6 * one.m_moves.m_thick, 0.75 * 1.05 ** sum(
            fighter.m_stance == AIR for fighter in (one, two))
        overlap = overlap * part if overlap * (1 - part) < slack else (
            overlap - slack)
    for fighter, way in ((one, -0.5), (two, 0.5)):
        fighter.m_position[0] += gap[0] / apart * overlap * way
        fighter.m_position[2] += gap[2] / apart * overlap * way


def exchange(fighters, meets, blasts=None, smash=None):
    """0x2ADAF0, 0x1CC220: whose blows meet the other, and what they do."""
    met, points = [], {}
    for one, two in (fighters, fighters[::-1]):
        hit = one.waits_for()
        point = hit is not None and two.swings() and meets(one, two, hit)
        if point:
            # 0x2AE1A0: also what met it in this frame is gone.
            one.m_parried = one.m_struck = two.m_struck = True
            one.m_connected = two.m_connected = True
            met = [entry for entry in met if entry[0] is not one]
            met.append((two, hit, one, one.m_angle))
            points[id(two)] = None if point is True else point
            one.keep_safe()
        hit = one.strikes()
        point = hit is not None and not two.m_safe and not (
            hit.m_flags & GRABBING and two.m_ungrabbed) and (
                meets(one, two, hit))
        if point:
            one.m_struck = one.m_connected = True
            met.append((two, hit, one, one.m_angle))
            points[id(two)] = None if point is True else point
        if smash is not None:
            hit = one.strikes(True)
            if hit is not None:                 # 0x2AE200
                smash(one, hit)
    for fighter in fighters:
        fighter.m_met = any(entry[0] is fighter for entry in met)
    for two, hit, one, angle in sorted(
            met, key=lambda entry: entry[0] is not fighters[0]):
        if hit.m_flags & GRABBING:              # 0x30D180
            one.grabs(two, hit, any(who is one and not (
                blow.m_flags & FOR_THROWS) for who, blow, *_rest in met))
        else:
            two.take(hit, one, angle, point=points[id(two)])
            if one.m_touch is not None:
                one.m_touch()
    if blasts is not None:
        blasts.meet()
    if any(fighter.m_first for fighter in fighters):    # 0x2AD860
        for fighter in fighters:
            fighter.m_first = True
    return met


def step_match(fighters, buttons, camera=None, meets=None, pose=None,
               blasts=None, smash=None):
    """One frame of two fighters, and of the camera that tells left.

    `meets(one, two, hit)` tells whether, or where, a hit of the first reaches
    the second;
    `pose` is called before that, when all have moved. `blasts` are the
    `c_blasts` of a match, and `smash(one, hit)` lets a blow meet the stage.
    """
    for fighter in fighters:                    # one may tell for the other
        fighter.clear_news()
    for fighter, held in zip(fighters, buttons):
        fighter.step(held)
    push_apart(*fighters)
    for fighter in fighters:
        fighter.settle()
    if blasts is not None:
        blasts.step()                       # from where the hands were
    if pose:
        pose()
        if blasts is not None:
            blasts.settle()
    met = exchange(fighters, meets, blasts, smash) if meets else []
    if camera is not None:
        camera.step()
    for fighter in fighters:
        fighter.look()
    return met


class c_presses:
    """0x2D3730: how many buttons of a list were pressed, in their order.

    Directions count as `HELD` tells: seen from near or from far.
    """

    def __init__(self, *buttons, far=False):
        self.m_buttons, self.m_far = buttons, far
        self.m_count = 0

    def step(self, seen):
        if self.m_count < len(self.m_buttons) and (
                seen[0][self.m_far] & ~seen[1][self.m_far] & (
                    self.m_buttons[self.m_count])):
            self.m_count += 1


class c_double_tap:
    """0x1D8380: a direction, nothing, and the same direction again."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.m_phase = self.m_age = self.m_wanted = self.m_way = 0

    def step(self, held, pressed):
        if self.m_phase == 0:
            if pressed in DASH_WAYS:
                self.m_phase, self.m_age, self.m_wanted = 1, 0, pressed
            return
        self.m_age += 1
        if self.m_age > (TAPPED_FRAMES if self.m_phase == 3 else TAP_FRAMES):
            self.reset()
        elif self.m_phase == 1:
            if not held:
                self.m_phase = 2
            elif held != self.m_wanted:
                self.reset()
        elif self.m_phase == 2 and pressed:
            self.m_age = 0
            if pressed == self.m_wanted:
                self.m_phase, self.m_way = 3, pressed
            else:
                self.m_phase, self.m_wanted = 1, pressed


class c_catch_input:
    """0x1D8F40: back, then ahead, with guard held by then."""

    def __init__(self):
        self.m_phase = self.m_age = 0

    def step(self, now, before):
        way = now & 0xF
        if self.m_phase == 0:
            if now & ~before & BACK:
                self.m_phase, self.m_age = 1, 0
        elif self.m_phase == 1 and way in (0, BACK):
            self.m_age += 1
            if self.m_age >= CATCH_WAIT:
                self.m_phase = 0
        elif self.m_phase == 1:
            self.m_phase = 2 if way == AHEAD and (
                now & before & GUARD) else 0
            self.m_age = 0
        else:
            self.m_age += 1
            if self.m_age >= CATCH_HOLDS:
                self.m_phase = 0

    def given(self):
        return self.m_phase == 2


class c_fighter:
    """One fighter; `m_other` is the opponent it looks at.

    `floor` and `wall` tell where a ball stops between two points, or None.
    """

    def __init__(self, moves, position=(0.0, 0.0, 0.0), floor=flat_floor,
                 wall=None, skills=None):
        self.m_moves, self.m_other = moves, None
        self.m_skills = skills or c_skills()        # of its card
        self.m_skills.reset()
        self.m_bars = moves.m_bars + self.m_skills.bars()
        self.m_floor, self.m_wall = floor, wall
        self.m_position = [float(value) for value in position]
        self.m_position[1] += moves.m_height        # the middle of the body
        self.m_last = list(self.m_position)
        self.m_standing = self.m_position[1]        # not while in the air
        self.m_angle = self.m_last_angle = 0.0
        self.halt()
        self.m_state, self.m_stance, self.m_timer = STAND, GROUND, 0
        self.m_grounded, self.m_rising = True, False
        self.m_careful = False                      # flag 8
        self.m_unwalled = False                     # flag 0x10: no walls
        self.m_mirrored = False                     # the camera is behind
        self.m_away = False                         # its back to the opponent
        self.m_seen = [(0, 0)] * 3                  # newest first
        self.m_turned = self.m_buttons = 0
        self.m_tap, self.m_catch = c_double_tap(), c_catch_input()
        self.m_caught = False                       # a blast, just now
        self.m_presses = []                         # what a blow waits for
        self.m_forward = 0                          # frames of only ahead
        self.m_health, self.m_combo = HEALTH, 0
        # For how many frames nobody hits it, grabs it, or pushes it away.
        self.m_safe = self.m_ungrabbed = self.m_unpushed = 0
        self.m_backward = False                     # which throw
        self.m_borrowed = None                      # whose motions it plays
        self.m_shown = 0                            # its frame before
        self.m_fresh = False                        # the first frame of a blow
        self.m_since = 0                            # frames of the swing
        self.m_locked = False                       # until it hits
        self.m_dashed = self.m_jumped = False       # begun in a dash, a jump
        self.m_landed = False                       # it hit, unguarded
        self.m_hidden = False                       # by a scene
        self.m_absent = False                       # not there: `rumble.py`
        self.m_tether = FAR                         # from the opponent
        self.m_frail = 1.0                          # more of what hurts it
        self.m_reach = None                         # tells where a bone is
        self.m_heard, self.m_sparks = [], []        # sounds, flashes
        self.m_shakes = []                  # the picture: a row, how much
        self.m_far = []                     # those of what it threw
        self.m_arm = None                   # a bone, and how far it is raised
        self.m_stretch = 1.0                # how long the right arm is
        self.m_tail = None                  # of Cell, while it reaches out
        self.m_staff = None                 # of Chi-Chi: how long it is
        self.m_fan = False                  # of Chi-Chi, in her hand
        self.m_waves, self.m_eye = False, None      # her winds see it
        self.m_clouds = []                  # under her feet
        self.m_worn = None                  # a light that it dashes in
        self.m_house = None                 # what it put up around the other
        self.m_ball = None                  # one that it may call back
        self.m_grown = 1.0                  # how much larger it is now
        self.m_unseen = False               # flag 0x100, in a move
        self.m_keeps_view = False           # 0x3C8: the camera stays there
        self.m_unbeaten = False             # in training
        self.m_endless_ki = self.m_endless_super = False
        self.m_power = self.m_tougher = 0.0     # won in Z Survivor
        self.m_clutch = None                # what its hand does in a move
        self.m_reaches = frozenset()        # whom else that takes
        self.m_reaction, self.m_once = None, False  # done in this round
        self.m_met = False                  # a blow, in this frame
        self.m_hung = ()                    # the hits of its motion
        self.m_glides = self.m_parried = False      # of Frieza, Vegeta
        self.m_boosts = [0, 0]              # frames of more power, and speed
        self.m_quick = self.m_bears = 0     # frames of two moves of 23
        self.m_no_way_out = False           # flag 0x40 of a reaction
        self.m_touch = None                 # what a move does when it hits
        self.m_out = []                     # shots it has to wait for
        self.m_cues, self.m_whistles = [], []       # those of its motion
        self.m_whistling = self.m_played = False
        self.m_sword = c_sword(moves.m_number) if (
            moves.m_number in SWORDS) else None
        self.m_tumble = 0.0                         # turned head over heels
        self.m_drivers = 0                          # what the next of 16 does
        self.m_trails = False                       # light while it homes in
        self.m_super, self.m_first = 0, False       # is the first hit over?
        self.m_counts = True                        # while a round goes on
        self.m_held = False                         # its buttons do nothing
        self.m_news = []                            # of a frame, for gauges
        self.m_thrown = []                          # blasts of this frame
        self.m_next = None                          # what follows a reaction
        self.m_after = 0                            # and how long none grabs
        self.m_blown = False                        # up twice in a row
        self.m_dazed = False                        # not again until later
        # 0x1F5440: may a wall, the floor throw it back, and did one?
        self.m_slams, self.m_slammed, self.m_mashed = [False, False], False, 0
        self.m_side = self.m_ground = None          # what stopped it last
        self.m_walled = False
        self.m_carried = False              # flag 0x20: to the other area
        self.m_asks, self.m_sent = None, False      # does a hit do that?
        self.m_stop, self.m_stops = 0, []           # still after a hit
        self.m_later = None                         # what follows that
        self.m_level = self.m_hit = 0               # which of a blow's hits
        self.m_struck = False                       # and whether it did
        self.m_smashed = []                 # and things of the stage it met
        self.m_attack = None                        # a step of it each frame
        self.m_still = False                        # flag 4: without `Trans`
        self.m_free = False                         # to break off a blow
        self.m_forgets = False                      # to move by motions again
        self.m_heading = 0.0                        # where `Trans` is ahead
        self.m_ki = self.m_most_ki = 20.0 * self.m_bars
        self.m_wait = 0                             # until the ki grows
        self.m_target, self.m_left, self.m_way = 0.0, 0.0, 1
        self.m_middle, self.m_step = (0.0, 0.0), 0.0
        self.m_phase, self.m_bob = 0, 0.0           # up and down in the air
        self.m_specials = c_specials(
            moves.m_number, None, self.m_skills.m_shared, self.m_skills.m_own)
        self.m_computer = None                      # who plays it, if so
        self.m_rating = None                        # of who plays it
        self.m_turn = None                          # any way, in some scenes
        self.m_sees = lambda: (None, ())    # seconds left, shots of the other
        self.m_connected = False                    # its blow met something
        self.m_touched = self.m_farthest = False    # no way ahead, or back
        self.m_reversal = False                     # up again, just now
        self.m_super_form = False
        self.m_open = False                         # any special may follow
        self.m_flares = []                          # effects of special moves
        self.m_lean = 0.0                           # of a beam that hit it
        self.m_glow = None                          # of which special move
        self.m_tint, self.m_line = c_tint(), c_tint(BLACK)
        self.m_lined, self.m_gilded = 0, False      # for what the line is
        self.m_flesh = False                        # of 26, in the hand
        self.m_hands_off = set()                    # of 23, as they fly
        self.m_makes = []                           # new faces of this frame
        self.m_gazes = []               # how its head turns from now on
        self.m_slot, self.m_action = None, None
        self.play(101)

    def visible(self):
        return not (self.m_hidden or self.m_unseen or self.m_absent)

    def clear_news(self):
        """What it told in the frame before."""
        self.m_news, self.m_heard, self.m_sparks = [], [], []
        self.m_far, self.m_shakes, self.m_flares = [], [], []
        self.m_arm, self.m_stretch = None, 1.0

    def begin(self):
        """Stand and look at the opponent, before the first frame."""
        self.enter(STAND)

    # -- a frame ------------------------------------------------------------

    def step(self, buttons):
        """0x1CEED0: read the buttons, choose, move."""
        moves, self.m_played, self.m_thrown = True, False, []
        if self.m_stop > 0:                         # after a hit
            self.m_stop -= 1
            moves = self.m_stop <= 0
            if moves and self.m_stops:
                self.m_stop = self.m_stops.pop(0)
        later = self.m_later is not None
        if later and self.m_stop <= 0:              # 0x1CEF54
            self.enter(*self.m_later)
        fell, computer = False, self.m_computer
        if computer is None:
            self._read(0 if self.m_held else buttons)
            place = self.m_specials.step(self)
        else:
            computer.rest()
            if moves:                               # 0x1CF004
                self._read(computer.step(*self.m_sees()))
            order, computer.m_order = computer.m_order, None
            place = order and self.m_specials.ordered(self, order)
        if moves and self.m_skills.m_escapes:       # 0x1F1450
            self.m_skills.m_escapes -= 1
        self.m_touched = self.m_farthest = False
        begins = place is not None and not later and self.m_later is None
        if begins:
            self.enter_later(SPECIAL, place)
        self.m_reversal = False
        catches = not begins and self.m_catch.given() and (
            self.m_state in MAY_CATCH or self.m_state == GUARDED and (
                self.m_skills.knows('switch guard'))) and (
                    self.m_stance != AIR)
        if catches:
            self.enter(CATCHES)
        if self.m_stance == HOVERING:
            self.pay(HOVER_KI)
            fell = self.m_state in STILL_HOVERING and self.m_ki <= 0
        if fell:
            self.enter(FALL)
        elif not (catches or later or begins):
            self._choose()
        if moves:
            self.m_boosts = [max(0, left - 1) for left in self.m_boosts]
            self.m_quick = max(0, self.m_quick - 1)     # 0x2F1340
            if self.m_bears:
                self.m_bears -= 1
                if not self.m_bears:
                    self.m_skills.armour(0)
            self._update()
        if self.m_wait > 0:                         # 0x1D2950
            self.m_wait -= 1
        elif self.m_counts:
            self.m_ki = min(self.m_most_ki, self.m_ki + KI_PER_FRAME * (
                1 + float(self.m_skills.part('recovery'))))
        if self.m_stance != AIR:
            self.m_standing = self.m_position[1]

    def look(self):
        """0x1CEBB0, when everybody has moved: is the opponent ahead?"""
        if self.m_next is not None and not callable(self.m_next):
            wanted, self.m_next = self.m_next, None
            after, self.m_after = self.m_after, 0
            self.enter(*wanted if isinstance(wanted, tuple) else (wanted,))
            self.m_ungrabbed = after or self.m_ungrabbed
        if self.m_stop <= 0:                        # 0x1D2DB0
            self.m_safe = max(0, self.m_safe - 1)
            self.m_ungrabbed = max(0, self.m_ungrabbed - 1)
            self.m_unpushed = max(0, self.m_unpushed - 1)
        self.m_last, self.m_last_angle = list(self.m_position), self.m_angle
        ahead = sum(a * b for a, b in zip(self.ahead(), self._distance()))
        self.m_away = (ahead < 0) != self.m_mirrored

    def pay(self, ki, wait=KI_WAIT):
        """0x1D0490, 0x1D2680"""
        if self.m_counts and not self.m_endless_ki:
            self.m_ki, self.m_wait = max(0.0, self.m_ki - ki), wait

    @staticmethod
    def _view(buttons, flipped, vertical=False):
        """0x1D86A0: the directions as the fighter sees them."""
        if flipped:
            if buttons & (AHEAD | BACK):
                buttons ^= AHEAD | BACK
            if vertical and buttons & (UP | DOWN):
                buttons ^= UP | DOWN
        return buttons

    def _read(self, buttons):
        """Keep what the camera makes of the buttons, for near and far."""
        mirrored, away = (self.m_computer is None and way for way in (
            self.m_mirrored, self.m_away))          # 0x1D8728
        self.m_seen = [(self._view(buttons, mirrored), self._view(
            buttons, mirrored, True)), *self.m_seen[:2]]
        self.m_turned = self._view(buttons, away, True)
        self.m_buttons = self._view(buttons, away)
        (near, held), (near_before, before) = self.m_seen[:2]
        self.m_tap.step(held & 0xF, held & ~before & 0xF)
        self.m_catch.step(near, near_before)
        self.m_specials.m_pad.step(
            buttons, near, self.m_buttons, held, self.m_turned)
        self.m_forward = self.m_forward + 1 if near & 0xF == AHEAD else 0
        for presses in self.m_presses:
            presses.step(self.m_seen)
        new = held & ~before                        # 0x2D3860
        self.m_mashed += bool(new & 0x3C0) + (
            2 - bool(before & 0xF) if new & 0xF else 0)

    def _pressed(self, buttons):
        """Newly pressed of these, as far as left and right go."""
        return self.m_seen[0][0] & ~self.m_seen[1][0] & buttons

    def _together(self, buttons):
        """0x1D8310: both pressed, at most a frame apart."""
        now, before, older = (near & buttons for near, _far in self.m_seen)
        late = before & ~older
        return late != now and (now & (late | now & ~before)) == buttons

    def _choose(self):
        """Each state asks for others in turn; the first answer wins."""
        state = self.m_state
        if state in (STAND, RECOVER, TURN) or state in WALKS:
            wanted = self._first(
                self._grab, self.homing, self._attack, self._dash,
                self._jump, self._descend, self._block, self._walk)
            if wanted is None and state in (STAND, RECOVER) and (
                    self._is_behind()):
                wanted = TURN
            if wanted == state:
                self._stride()
            elif wanted is not None:
                self.enter(wanted)
            elif state in WALKS and not self.m_seen[0][1] & 0xF:
                self.enter(STAND)
            elif state == RECOVER and self.m_action.m_finished:
                self.enter(STAND)
            return
        wanted = None
        if state == BLOCK:                          # 0x1DFA30
            if self.m_timer < 2:
                wanted = self._first(self.homing, self._dash)
            if wanted is None and not self._block():
                wanted = self._first(
                    self._grab, self._attack, self._dash, self._jump,
                    self._descend, self._walk)
                if wanted is None:
                    wanted = TURN if self._is_behind() else STAND
        elif state in JUMPS:
            wanted = self._dash()
        elif state in FLIGHTS or state in (FALL, DESCEND):
            wanted = self._first(                   # 0x1E21C0
                self.homing, self._attack, self._dash)
            if wanted is None and self.m_timer <= 0 and self.m_ki > 0 and (
                    self._pressed(GUARD | JUMP)):
                wanted = HOVER
        elif state in DASHES:
            wanted = self._first(self.homing, self._attack)
        elif state in REACTIONS or state in HOMES_IN or state == SPECIAL:
            if callable(self.m_next):
                wanted = self.m_next()
        elif state == ATTACK and self.m_fresh:      # 0x1DA8A0
            self.m_fresh = False
            wanted = self._first(self._grab, self._home_late)
        elif state == ATTACK and self.homes_late() and self.homing():
            wanted = self.homing()
        elif state == ATTACK and self.m_free:       # 0x35CEE0
            wanted = self._first(self.homing, self._attack, self._dash)
            if wanted is None and self.m_ki > 0 and (
                    self._pressed(GUARD | JUMP)):
                wanted = HOVER
        if wanted in HOMING:
            self.enter_later(wanted)
        elif wanted is not None:
            self.enter(*wanted if isinstance(wanted, tuple) else (wanted,))

    def _grab(self):
        """0x1DB2F0"""
        return GRABS if self.m_state in MAY_GRAB and (
            self.m_stance != AIR and self._together(LIGHT | HEAVY)) else None

    def homing(self, kinds=tuple(HOMING)):
        """0x1E0B10: guard and a blow together."""
        if self.m_state in NOT_FROM or self.m_ki < HOMING_KI:
            return None
        return next((state for state in kinds
                     if self._together(GUARD | HOMING[state])), None)

    def homes_late(self):
        """0x1DA8A0, 0x1CCDF0: may the blow become a homing attack?"""
        return self.m_state == ATTACK and not (
            self.m_jumped or self.m_locked) and self.m_since <= HOMES_LATE

    def _home_late(self):
        return self.homing() if self.homes_late() else None

    def swing_again(self):
        """0x312680: the next one of a string has to hit first."""
        self.m_locked, self.m_landed, self.m_since = True, False, 0

    def presses(self, button):
        """Newly pressed, whatever the direction."""
        return bool(self._pressed(button))

    def _attack(self):
        """0x1DA870"""
        return ATTACK if self._pressed(LIGHT | HEAVY) else None

    @staticmethod
    def _first(*questions):
        return next((answer for answer in (question() for question in (
            questions)) if answer is not None), None)

    def _dash(self):
        """0x1DC530: a direction twice, or jump and guard."""
        held, before = self.m_seen[0][1], self.m_seen[1][1]
        if self.m_ki < DASH_KI:
            return None
        if self.m_tap.m_way in DASH_WAYS:           # 0x1D8D10: no corners
            return None if held & GUARD else DASH_WAYS[self.m_tap.m_way]
        if self._together(GUARD | JUMP) or (
                held & JUMP and held & ~before & GUARD):
            return next((state for way, state in DASH_WAYS.items()
                         if held & way), 18)
        return None

    def _descend(self):
        """0x1DAE60"""
        return DESCEND if self.m_stance == HOVERING and (
            self._pressed(JUMP)) else None

    def _block(self):
        """0x1DF9D0"""
        return BLOCK if self.m_buttons & GUARD and (
            self.m_skills.guards()) else None

    def _jump(self):
        """0x1E2810"""
        if not self.m_grounded or self.m_stance or not self._pressed(JUMP):
            return None
        view = self.m_seen[0][0]
        jumps = (67, 70, 73) if view & UP else (9, 12, 15)
        return jumps[0 if view & AHEAD else 1 if view & BACK else 2]

    def _walk(self):
        """0x1E3D00"""
        far = math.hypot(*self._distance()[::2]) > NEAR
        view = self.m_seen[0][far] & 0xF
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

    def above(self):
        """0x302750: how steep it was up to the opponent, down is more."""
        x, y, z = (b - a for a, b in zip(self.m_last, self.m_other.m_last))
        return -math.atan2(y, math.hypot(x, z))

    def enter_later(self, state, argument=None):
        """0x1CC120: once it does not stand still any more after a hit."""
        if self.m_stop > 0:
            self.m_later = state, argument
        else:
            self.enter(state, argument)

    def _combo_over(self):
        if self.m_combo > 1:
            self.m_news.append(('combo', self.m_combo))
            self.m_other.rate(1)                    # 0x1C9A70
        if self.m_combo and self.m_health > 0 and self.m_computer:
            self.m_computer.m_careful = CAREFUL_FOR         # 0x1CBEEC
        self.m_combo = 0

    def makes(self, face, rise=0.0, hold=-1.0, fall=0.0):
        """Another face, which comes, stays and goes in so many seconds;
        with less than nought it stays until the next one.

        One is hurt from a hit until one stands (0x1CD3B0, 0x1DD360) or as
        long as one is held, and angry in special moves (0x1E29B0).
        """
        self.m_makes.append((face, rise, hold, fall))

    def enter(self, state, argument=None):
        """0x1CBD10"""
        self.m_later = None
        if self.m_state in FLIGHTS or self.m_state in (FALL, DESCEND):
            self._rise(False)                       # 0x1E20C0
        elif self.m_state == STAND:
            self.m_still = False
        elif self.m_state == TURN:
            self.m_angle = self.m_target            # 0x1E3740
        elif self.m_state in HOMES_IN:              # 0x1E0A30
            self.m_trails = False
            self.m_careful = self.m_landed = self.m_locked = False
        elif self.m_state == ATTACK:
            self.m_careful = self.m_free = self.m_landed = False
            self.m_locked = False
            # The game forgets this one after some blows (0x31F720).
            self.m_still = self.m_still and self.m_forgets
            self.m_forgets = False
            self.m_presses = []
        elif self.m_state == SPECIAL:               # 0x1E2D70
            self.m_careful = self.m_landed = False
            self.m_presses, self.m_glow, self.m_next = [], None, None
            self.m_worn, self.m_grown, self.m_flesh = None, 1.0, False
            self.m_tint.end(4)
            self.m_unseen = self.m_keeps_view = False
            if self.m_ball is not None:             # 0x2133C0
                self.m_ball.m_steered = False
            self.m_open = False
        elif self.m_state == THROWS:
            self.m_news.append(('cut',))            # its camera
            if self.m_other.m_state == HELD and state != RECOVER:
                self.m_other.enter(FALL)            # as nobody holds it now
        # 0x1DE190, 0x1DE560, 0x1DF6C0, 0x1F4720
        self.m_reversal = self.m_reversal or self.m_state in (
            40, *ESCAPES) or self.m_state in (HIT, 39, GUARDED) and (
                state in (STAND, HOVER, FALL, RECOVER))
        self.sword(SHEATHED)                        # 0x2EA380, 0x2EBAD0
        if self.m_state in (STAND, TURN) or self.m_state in WALKS:
            self.m_gazes.append(('rests', LETS_GO))  # 0x1DD9F0, 0x1E3740
        before, self.m_state, self.m_timer = self.m_state, state, 0
        if state == SPECIAL:                        # 0x1E29B0
            self.m_gazes.append(('rests', AT_ONCE))
        elif state == TURN:                         # 0x1E3370
            self.m_gazes.append(('looks', FINDS))
        elif state in CARELESS.get(self.m_moves.m_number, ()):
            self.m_gazes.append(('rests', LETS_GO))  # 0x373920, 0x35BF18
        elif state == STAND or state in WALKS:      # 0x1DD710, 0x1E3A50
            self.m_gazes.append(('looks', WATCHES))
        self.m_hands_off = set()                    # 0x20A6B8, 0x2F1DD8
        self.makes(HURTS if state in (HIT, LIE, LIE_FACE, HELD) else (
            ANGRY if state == SPECIAL else RESTS))
        self.m_phase, self.m_bob = 0, 0.0
        self._skills(state, before)
        if state == RECOVER and before not in REACTIONS:
            self._combo_over()                      # of one who bore it
            return
        if state == HOVER:                          # 0x1DAAD0
            self.halt()
            if self.m_stance != HOVERING:
                self.hover_flash()
            self.m_stance = HOVERING
            self.enter(STAND)
            mount(self)                             # 0x327630
            return
        if before in (LIE, LIE_FACE):
            self.m_stance = GROUND
        elif before == HIT:
            self.m_careful = self.m_still = False
            self.m_worn = None                      # 0x3156C0
            self.m_tint.end(4)
        elif before in REACTIONS:
            self.m_careful = self.m_still = False
            if before in (CATCHES, KEEPS):
                self.m_caught = False
        if state not in (HIT, HELD):                # 0x47B940
            self._combo_over()
        if state not in (HIT, GUARDED, HELD):       # 0x47B950
            self.m_news.append(('free',))
        self.m_stop, self.m_stops, self.m_tumble = 0, [], 0.0
        self.m_clutch = self.m_touch = self.m_tail = self.m_staff = None
        self.m_reaches = frozenset()
        self.m_fan = self.m_waves = False
        self.m_parried = False
        if state in (RECOVER, LIE, *ESCAPES):
            self.m_blown = self.m_slammed = self.m_dazed = False
            self.m_carried = False
        if before == HIT:                           # 0x1CD410
            self.m_slams, self.m_glow = [False, False], None
        if state == SPECIAL:
            self.m_attack = special(self, argument, before == GUARDED)
            return
        if state in (GRABS, THROWS):
            self.m_attack = grab(self) if state == GRABS else throw(self)
            next(self.m_attack)
            return
        if state in REACTIONS:
            self.m_next, self.m_after = None, 0
            self.m_attack = react(self, state, argument)
            next(self.m_attack)
            return
        if state == ATTACK:                         # 0x1DA710
            # The other button a frame later still makes a grab of it.
            self.m_fresh = before not in DASHES and self.m_stance != AIR
            self.m_dashed = before in DASHES
            self.m_jumped = self.m_stance == AIR and not self.m_dashed
            self.m_attack = None                    # plays the first motion
            self.m_whistling = False
            blow = begin_attack(self, before)
            next(blow)
            self.m_attack = blow
            self.m_locked, self.m_since = self.m_dashed, 0
            return
        if state in HOMES_IN:
            self.m_next = None
            self.m_attack = home(self, state, argument)
            next(self.m_attack)
            return
        low = self.m_stance == GROUND
        high = 0 if low else 300                    # what the actions add
        if state in WALKS:
            self.play(WALK_ACTIONS[state] + high, blend=0.17)
            self.face()
            self._stride()
            return
        if state != FALL:                           # which keeps its speed
            self.halt()
        if state == STAND:
            self.play(101 + high, blend=0.17 if low else 1.0)
            self.face()
        elif state == TURN:
            self.m_target = self._bearing()
            turn = wrap(self.m_target - self.m_angle)
            if turn > math.pi - 0.01:
                turn = -math.pi
            self.m_left, self.m_way = abs(turn), math.copysign(1, turn)
            self.play(108 + high, blend=0.17)
        elif state == BLOCK:
            self.play(141 + high, blend=1 / 12)
            self.face()
        elif state in DASHES:
            way, slot, _ends = DASHES[state]
            self.m_tap.reset()
            self.face()
            if state in (18, 19):
                x, _y, z = self.ahead()
                speed = way * (DASH_SPEED if way > 0 else BACK_DASH_SPEED)
                self.m_speed = [speed * x, 0.0, speed * z]
                self.m_timer = DASH_FRAMES
            else:
                self._begin_circle(way)
            self.play(slot + high, blend=0.02)
            self.pay(DASH_KI)
            self.sound(7)
            if self.m_grounded:
                self.effect(26, size=self.m_moves.m_size, turn={
                    18: 0.0, 19: math.pi}.get(state, way * math.pi / 2))
        elif state in JUMPS:
            self.face()
            self.play(JUMPS[state][2], blend=0.02)
        elif state in FLIGHTS:
            _land, slot, place, way = FLIGHTS[state]
            up, along, self.m_pull[1] = self.m_moves.m_jumps[place]
            x, _y, z = self.ahead()
            self.m_speed = [way * along * x, up, way * along * z]
            self.play(slot, 1, 0.02)
            self.sound(10)
            if state in LEAPS:                      # 0x1E1DE4
                self.effect(28, size=self.m_moves.m_size)
            self.m_stance, self.m_timer = AIR, HANG_FRAMES
            self.m_ungrabbed = JUMP_SAFE
            self._rise(True)
        elif state in LANDINGS:
            self.m_stance = GROUND
            self.play(LANDINGS[state], 3)
        elif state in (FALL, DESCEND):
            self.play(431, blend=0.17)
            self.m_pull = [0.0, self.m_moves.m_fall, 0.0]
            self.m_stance = AIR
            self.face()
            if state == FALL:
                self.m_careful = True
            else:
                self.m_speed[1] = FALL_SPEED

    def _skills(self, state, before):
        """0x1E0550, 0x312780, 0x1F0580: those that depend on the state."""
        skills = self.m_skills
        card = SHOTS_ONLY if state in HOMES_IN and skills.knows(
            'shield sprint') else ALL_HITS if (
                state == ATTACK and before in DASHES and skills.knows(
                    'armor strike')) else 0
        skills.armour(*((ALL_HITS, 0) if self.m_bears else (card, 1)))
        if state != SPECIAL:
            skills.m_opens, skills.m_cancelled = False, 0
        skills.m_escapes = GUARD_CANCEL if state == GUARDED else 0
        if state in (STAND, FALL, DESCEND, RECOVER) and skills.wakes(
                self.m_health / HEALTH):
            self.effect(19, size=self.m_moves.m_size)
            self.sound(0x4C)
            if skills.tells() is not None:
                self.m_news.append(('wakes', skills.tells()))

    def _update(self):
        state = self.m_state
        if state in WALKS and math.hypot(*self._distance()[::2]) > NEAR:
            self.face()
        if state in (19, 20, 21) or state in JUMPS:
            self.m_ungrabbed = 1
        if state in (20, 21):
            self._circle()
            return
        if state in (ATTACK, GRABS, THROWS, SPECIAL) or (
                state in REACTIONS or state in HOMES_IN):
            if state == ATTACK and self.m_dashed:
                self.m_since = 0
            next(self.m_attack)
            if self.m_stop <= 0 and state in (ATTACK, SPECIAL):
                # 0x1CCEA0; out of a dash there is always time (0x312A40).
                self.m_since += 1
            return
        self.advance(SLOWER if state in WALKS and self._heavier() else 1.0)
        if state == STEERED:
            self._steer()
        self.drift()
        if state == STAND or state in WALKS:
            if self.m_grounded:
                if state in WALKS and self.m_stance == HOVERING:
                    self.m_stance = GROUND
            elif self.m_stance != HOVERING:
                self.enter(FALL)
            if self.m_state == STAND and self.m_stance == HOVERING:
                self.m_bob = 0.709638 * math.cos(math.tau * self.m_phase / 100)
                self.m_phase = (self.m_phase + 1) % 100
        elif state == TURN:
            if self.m_left <= TURN_STEP or self.m_action.m_finished:
                self.enter(STAND)
            else:
                self.m_angle = wrap(self.m_angle + TURN_STEP * self.m_way)
                self.m_left -= TURN_STEP
        elif state == BLOCK:
            if self.m_stance == GROUND and not self.m_grounded:
                self.m_stance = HOVERING
                self.hover_flash()                  # 0x1DF890
            self.m_timer += 1
        elif state in DASHES:
            self._touch_down()
            self.m_timer -= 1
            if self.m_timer <= 0:
                self._end_dash()
        elif state in JUMPS:
            self.m_timer += 1
            if self.m_timer > CROUCH_FRAMES:
                self.enter(JUMPS[state][0])
        elif state in FLIGHTS or state in (FALL, DESCEND):
            if self.m_speed[1] <= 0:
                self._rise(False)
            if self.m_grounded:
                self.halt()
                self.enter(FLIGHTS[state][0] if state in FLIGHTS else 17)
            elif self.m_timer > 0:
                self.m_timer -= 1
        elif state in LANDINGS:
            if not self.m_timer:                    # 0x1E1900
                self.sound(12)
            self.m_timer = 1
            if self.m_action.frame >= LANDING_FRAMES:
                self.enter(RECOVER)
        elif state == RECOVER:
            if self.m_action.m_finished:
                self.enter(STAND)

    # -- dashes -------------------------------------------------------------

    def _begin_circle(self, way):
        """0x1DCD30: around where the opponent is now."""
        x, _y, z = self._distance()
        self.m_middle = self.m_position[0] + x, self.m_position[2] + z
        far = (max(10.0, min(100.0, math.hypot(x, z))) - 10) / 90
        self.m_step = way * math.radians(75 - 56.25 * far) / CIRCLE_FRAMES
        self.m_timer = CIRCLE_FRAMES

    def _circle(self):
        """0x1DC8E0"""
        if self.m_other is not None:
            turn, most = wrap(self._bearing() - self.m_angle), 0.1396263
            self.m_angle = wrap(self.m_angle + max(-most, min(most, turn)))
        self.advance()
        x, z = (self.m_position[axis] - middle for axis, middle in zip(
            (0, 2), self.m_middle))
        c, s = math.cos(self.m_step), math.sin(self.m_step)
        self.m_speed = [x * c + z * s - x, 0.0, z * c - x * s - z]
        self.m_timer -= 1
        done = self.m_timer <= 0
        if done:
            self._brake()
        self.drift()
        self._touch_down()
        if done:
            self.come_to_rest()

    def _touch_down(self):
        if self.m_grounded and self.m_stance:
            self.m_stance = GROUND

    def _brake(self):
        ends = DASHES[self.m_state][2]
        self.m_drag = [-speed / ends for speed in self.m_speed]

    def _end_dash(self):
        self._brake()
        self.come_to_rest()

    def come_to_rest(self, state=RECOVER):
        """0x1CC030"""
        if self.m_grounded or self.m_stance == HOVERING:
            self._touch_down()
            self.enter(state)
        else:
            self.enter(HOVER if self.m_ki > 0 else FALL)

    # -- hits ---------------------------------------------------------------

    def weight(self):
        """0x30DFC0"""
        other = self.m_other
        return max(0, min(4, WEIGHT.get(self.m_moves.m_number, 1) + (
            self.m_skills.raises('weight')) - (
                other is not None and other.m_skills.raises('impact'))))

    def how_to_rise(self):
        if self.m_computer is not None:
            return self.m_computer.rises()
        held = self.m_seen[0][1]
        return next((state for button, state in RISES if held & button), 38)

    def how_to_escape(self):
        """0x1F4760: with any of these held one does not stay down."""
        near, far = self.m_seen[0]
        if self.m_health and self.m_computer is not None:
            return self.m_computer.escapes()
        if not self.m_health or not near & 0x28F:
            return None
        return next((state for way, state in (
            (AHEAD, 79), (BACK, 80), (UP, 81), (DOWN, 82)) if far & way), 80)

    def leaves_catching(self, jumps=False):
        """What one may go on with: a dash, a jump, or down."""
        return (None if jumps else self.homing()) or self._dash() or (
            self._jump() if jumps else None) or (
            self._descend())

    def hits(self):
        """0x1D74A0: of the motion it plays, since that went on once."""
        return self.m_hung

    def motion_hits(self):
        """Those that the motion has, also before it went on."""
        record = self.m_action.m_records[self.m_action.m_index]
        return self.m_moves.m_hits.get(
            (record['motion_id'], record['variant']), ())

    def strikes(self, again=False):
        """0x1CFBC0, 0x2ADCE0: the hit of the blow that counts now.

        A blow meets the opponent only once, but `again` and again blasts.
        """
        if self.m_action.m_finished or self.m_state not in (
                ATTACK, GRABS, SPECIAL, *HOMING) and not (
                    again and self.m_state in (CATCHES, KEEPS, ENDS)):
            return None
        hits = self.hits()
        old, self.m_hit = self.m_hit, max(self.m_hit, self.m_level)
        frame = self.m_action.frame
        while self.m_hit < len(hits) and hits[self.m_hit].m_last < frame:
            self.m_hit += 1
        if self.m_hit != old:
            self.m_struck, self.m_smashed = False, []
        if (self.m_struck and not again) or self.m_hit >= len(hits):
            return None
        hit = hits[self.m_hit]
        if self.m_state == GRABS or self.m_clutch is not None:
            return None if frame < hit.m_first or again or (
                hit.m_flags & NO_BLOW and not hit.m_flags & GRABBING) else hit
        return None if frame < hit.m_first or not hit.m_spheres or (
            not again and hit.m_flags & (FOR_THROWS | HOLDS_NOTHING)) else hit

    def _now(self):
        """The hit that counts now, whomever it met."""
        frame = self.m_action.frame
        hit = next((hit for hit in self.hits()[max(
            self.m_hit, self.m_level):] if hit.m_last >= frame), None)
        return hit if hit is not None and hit.m_first <= frame else None

    def waits_for(self):
        """0x2AE060: a hit that meets blows and nobody's body."""
        hit = self._now() if self.m_state == SPECIAL else None
        return hit if hit is not None and hit.m_flags & PARRIES and (
            not self.m_struck) else None

    def swings(self):
        """0x1CFBC0: its blow of now, which is what a parry looks for."""
        hit = self._now()
        return None if hit is None or hit.m_flags & NO_BLOW or (
            not hit.m_spheres) else hit

    def grabs(self, two, hit, struck=False):
        """0x1DB290: what the hand touched, unless a blow came first."""
        free = not struck and (two.m_state in GRABBED or (  # 0x30D180
            two.m_state == HIT and two.m_reaction in (
                HELPLESS | self.m_reaches)))
        if self.m_clutch is not None:               # 0x1FCA10
            if free:
                self.rate(2)                        # 0x1C9B00
                self._lands_first()
                self.m_clutch(two)
        elif self.m_state == GRABS and free:
            self.enter(THROWS)
            self._lands_first()
        self.gain(hit.m_reward)
        two.gain(hit.m_reward * 0.25)

    def rate(self, points):
        """0x1C9AE0 to 0x1C9B20: it plays well."""
        if self.m_rating is not None:
            self.m_rating.add(points)

    def _lands_first(self):
        """0x30DEE0"""
        if not self.m_first:
            self.m_first = True
            self.rate(3)                            # 0x1C9B20
            self.m_news.append(('first', FIRST_ATTACK))
            self.gain(FIRST_ATTACK)

    def sound(self, number, channel=COMMON):
        """0x1E57F0, 0x1E5500, 0x1E5780"""
        if number >= 0:
            self.m_heard.append((channel, number))

    def sound_far(self, number, own=False):
        """A sound of something it threw."""
        channel = OWN if own else COMMON
        self.m_far.append((channel, number))
        self.sound(number, channel)

    def struck(self, number, guarded=False):
        """0x1E5860: the sound of a hit."""
        if number != SILENT:
            self.sound(OWN_HIT_SOUNDS.get(self.m_moves.m_number, {}).get(
                number, HIT_SOUNDS[number])[guarded])

    def shake(self, kind, strength):
        """0x2B0380: the picture trembles."""
        self.m_shakes.append((kind, strength))

    def shaken_by(self, hit):
        """0x30E7D0"""
        found = HIT_SHAKES.get(hit.m_flags & HIT_SHAKING)
        if found:
            self.shake(*found)

    def spark(self, kind, place, size=1.0):
        """0x2B8A80"""
        self.m_sparks.append((SPARK, kind, 0, tuple(place), size, 0.0))

    def effect(self, kind, bone='Ground', size=1.0, group=0, turn=0.0):
        """0x389B10: on a bone, turned like the fighter and by some more."""
        self.m_sparks.append((
            EFFECT, kind, group, tuple(self.reach(self, bone, (0, 0, 0))),
            size, wrap(self.m_angle + turn)))

    def hover_flash(self):
        self.sound(13)
        self.effect(18, 'HipBone')

    def shout(self, blow):
        """0x1E56F0"""
        self.sound(BLOW_VOICES[self.m_moves.m_number][blow], VOICE)

    def cry(self, kind):
        """0x314D50: who is beaten is silent."""
        if self.m_health:
            self.sound(kind, CRY)

    def _cue(self):
        """The sounds that a motion has at some frames."""
        frame = self.m_action.frame
        while self.m_cues and frame >= self.m_cues[0][0]:
            _frame, channel, number = self.m_cues.pop(0)
            self.sound(number, channel)
        if self.m_whistles and not self.m_played and (
                frame >= self.m_whistles[0]):
            self.m_whistles.pop(0)
            self.sound(WHISTLE)

    def stop(self, number):
        """0x1D0180: stand still for some frames, or in between move."""
        self.m_stop, *self.m_stops = STOPS.get(number, (0,))

    def take(self, hit, one, angle, flew=False, point=None,
             pitch=0.0):
        """0x1CC220: `one` hits this fighter while turned by `angle`.

        Who only threw what `flew` does not stand still for it.
        """
        if self.m_safe:
            return
        if hit.m_flags & PARRIES:                   # 0x1CC464
            self.stop(hit.m_stop)
            one.stop(hit.m_stop)
            one.sound(22)
            place = self.m_position if point is None else point
            one.m_sparks.append((EFFECT, 13, 0, tuple(place), 3.0, 0.0))
            one.gain_by(hit.m_reward)
            self.gain_by(hit.m_reward, True)
            return
        guarded = hit.m_breaks != 3 and self.m_skills.guards() and (
            self.m_state == GUARDED or (
            self.m_state == BLOCK and abs(wrap(
                self._bearing() - self.m_angle)) <= math.radians(120)) or (
            self.m_state != BLOCK and self.m_computer is not None and (
                self.m_computer.guards())))
        if hit.m_flags & 0x1E and not hit.m_flags & 0xD00:      # 0x2AD4B8
            one.m_skills.m_opens = one.m_skills.knows('super cancel')
        damage = self._damage(hit, guarded, one.m_super_form and not flew,
                              one.more_power(), one)
        self.m_lean = pitch
        if damage and self.m_counts:
            self.m_news.append(('hurt', self.m_health, hit.m_flags))
            self._suffer(damage)
            guarded = guarded and self.m_health > 0
        if guarded:
            self.enter(GUARDED, (hit, angle))
            one.gain_by(hit.m_reward * 0.5)
        else:
            self.m_combo += 1
            if self.m_combo > 1:
                self.m_news.append(('hits', self.m_combo))
            kind = hit.m_kind
            if kind in FLINCHES and (
                    self.m_stance == AIR or not self.m_health):
                kind = LAUNCHED
            elif kind in DAZES:                     # 0x47B910
                if self.m_dazed or not self.m_health:
                    kind = LAUNCHED
            elif kind == LAUNCHED_HIGH:
                if self.m_blown:
                    kind = BLOWN
            stands = self.m_health and self.m_state != HIT and (
                self.m_skills.stands(hit.m_kind, bool(hit.m_flags & 0x80)))
            if stands:                              # 0x1CD598
                self.stop(hit.m_stop)
                self.bears()
                self.m_skills.absorbs()
            else:
                self.m_sent = not flew and self.m_asks is not None and (
                    self.m_asks(hit, one))          # 0x1CC954
                self.enter(HIT, (kind, hit, angle))
                if kind == LAUNCHED_HIGH:
                    self.m_blown = True
                self.m_dazed = self.m_dazed or kind in DAZES
                if not hit.m_flags & 0x10000000 and (
                        hit.m_flags & 0x80000 or one.m_skills.knows(
                            'wall smash')):
                    self.m_slams = [True, True]
            self.gain_by(hit.m_reward, True)
            self.shaken_by(hit)
            one._lands_first()
            one.gain_by(hit.m_reward)
        self.struck(hit.m_sound, guarded)
        self.spark(hit.m_spark + 50 * guarded,
                   self.m_position if point is None else point,
                   1.0 + 0.5 * random.random())
        if not flew:
            one.m_landed = not guarded
            if one.m_state == HOMES and not guarded and (
                    one.m_moves.m_number in LEAPS_ON):
                one.expect((LIGHT,))                # 0x32AEA0
            one.m_locked = one.m_locked and guarded and (   # 0x312630
                one.m_state != ATTACK)
        if not flew and one.m_state not in (HIT, LIE):  # 0x47B960
            one.stop(hit.m_stop)
            if guarded and one.m_state in HOMING:       # 0x1E0490
                one.enter_later(THROWN_OFF, int(
                    one.m_state == HOMES_HARD))

    def keep_safe(self, frames=1):
        """0x1D2C50: from blows, blasts and hands."""
        self.m_safe = self.m_ungrabbed = frames

    def slams(self, side, on):
        """0x30D8C0, 0x30DAF0: hits a wall (0) or the floor (1) that hard."""
        way, reach = side_of(on), SLAMS[side]
        speed = math.hypot(*self.m_speed)
        if way is None or not self.m_slams[side] or self.m_slammed or (
                not self.m_health or way[1] & SOFT or speed < reach[0]):
            return False
        return -sum(a * b for a, b in zip(
            self.m_speed, way[0])) >= reach[1] * speed

    def _as_a_player(self):
        """0x30DD40: also one that stands there in training."""
        return self.m_computer is None or self.m_computer.m_skill is None

    def lose(self, damage, flags=0):
        """0x1D0260: health, whatever the reason."""
        if self.m_counts and damage > 0:
            self.m_news.append(('hurt', self.m_health, flags))
            self._suffer(damage)

    def _suffer(self, damage):
        alive = self.m_health
        self.m_health = max(int(self.m_unbeaten), alive - round(
            damage * self.m_frail))
        if alive and not self.m_health:
            self.sound(BEATEN, CRY)

    def revives(self):
        """0x1F0480: beaten, but with a senzu bean."""
        return self.m_health <= 0 and self.m_skills.revives()

    def beaten(self):
        """0x1D0750: without health, and not about to eat such a bean."""
        return self.m_health <= 0 and self.m_state != EATS and (
            not self.m_skills.revives())

    def goes_on(self):
        """0x1F3CE0: what one may do instead of healing any further."""
        return self._first(self._grab, self.homing, self._attack, self._dash,
                           self._jump, self._descend, self._block, self._walk)

    def more_power(self):
        """0x323A30: after the power-up of Gohan."""
        return MORE_POWER if self.m_boosts[0] else 0.0

    def hurts(self, hit):
        """0x30DD40: how much a hit of it takes away."""
        return DAMAGE[hit.m_damage] if self._as_a_player() else (
            DAMAGES[hit.m_damage][self.m_computer.m_skill])

    def _tough(self):
        """0x30DE50"""
        number = self.m_moves.m_number
        return DEFENCE.get(number, 0.15) if self._as_a_player() else (
            DEFENCES[number][self.m_computer.m_skill])

    def thrown_damage(self, hit):
        """0x30E120: here a tough one gets as much as any other."""
        other = self.m_other
        return self._less(other.hurts(hit) * (
            1 + other.more_power() + float(other.m_skills.part(
                'attack'))) * other.m_skills.hurts(), self._combo_less())

    def gain_by(self, reward, hurt=False):
        """0x1CC220: more super gauge by a hit, also for whom it hurts."""
        part = float(self.m_skills.part(
            'super by being hit' if hurt else 'super by attacks'))
        self.gain(reward * ((0.25 if hurt else 1.0) + part))

    def _combo_less(self):
        """0x30E0A0: of the damage, after three hits in a row."""
        if self.m_combo > 50:
            return min(MOST_DAMAGE_LESS, 0.65 + 0.01 * (self.m_combo - 50))
        return min(0.65, 0.05 * max(0, self.m_combo - 2))

    @staticmethod
    def _less(damage, *parts):
        """So much less, as exact as the original's numbers are."""
        less, damage = np.float32(0), np.float32(damage)
        for part in parts:
            less = np.float32(part) + less
        return int(damage - damage * max(
            np.float32(LEAST_DEFENCE), min(np.float32(1), less)))

    def shoot(self, kind):
        """A blast that belongs to a throw."""
        self.m_thrown.append((kind, self.hits()))

    def reach(self, other, bone, offset):
        """Where a bone of another one is; else about where it stands."""
        if self.m_reach:
            return self.m_reach(other, bone, offset)
        (x, y, z), s, c = offset, math.sin(other.m_last_angle), math.cos(
            other.m_last_angle)
        return [a + b for a, b in zip(other.m_last, (
            x * c + z * s, y, z * c - x * s))]

    def gain(self, amount):
        """0x1D0600: fill the super gauge."""
        if amount > 0 and self.m_counts:
            self.m_super = min(MOST_SUPER, self.m_super + max(1, int(amount)))

    def spend(self, amount):
        """0x1D0550"""
        if self.m_counts and not self.m_endless_super:
            self.m_super = max(0, self.m_super - amount)

    def stop_time(self, bone):
        """0x2D4C30: all stand still for a super."""
        self.m_news.append(('still',))
        self.rate(3)                                # 0x1C9AF0
        self.m_specials.reset()
        # 0x4C98F8: redder for each super that it came out of.
        self.effect(3, bone, group=max(0, min(
            2, self.m_skills.m_cancelled - 1)))
        self.sound(6)

    def _damage(self, hit, guarded=False, stronger=False, more=0.0,
                one=None):
        """0x1CCAD0: less for a tough one, and after three hits in a row.

        Special moves also hurt a little through a guard.
        """
        if guarded and not (hit.m_flags & 1 and hit.m_flags & 0x1E):
            return 0
        one = one or self.m_other
        if guarded and one.m_skills.m_cancelled:    # 0x1CCC48
            return 0
        damage = one.hurts(hit) * min(MOST_ATTACK, 1 + more + (
            0.05 if stronger else 0) + one.m_power + float(
                one.m_skills.part('attack'))) * one.m_skills.hurts()
        return max(1, self._less(
            damage, self._tough() + self.m_tougher + float(
                self.m_skills.part('defence')),
            (0.7 if hit.m_flags & 0xA else 0.75) if guarded else 0.0,
            self._combo_less()))

    # -- movement -----------------------------------------------------------

    def _distance(self):
        if self.m_other is None:
            return [0.0, 0.0, 0.0]
        return [b - a for a, b in zip(self.m_position,
                                      self.m_other.m_position)]

    def ahead(self):
        return math.sin(self.m_angle), 0.0, math.cos(self.m_angle)

    def face(self):
        """0x301CC0: turn to the opponent at once."""
        if self.m_other is not None:
            x, _y, z = self._distance()
            self.m_angle = math.atan2(x, z)

    def holds(self, button):
        return bool(self.m_seen[0][0] & button)

    def follow_motion(self, part, angle):
        """Move by what the bone `Trans` did, turned like the fighter."""
        size = (self.m_borrowed or self.m_moves).m_size
        x, y, z = (value * part * size
                   for value in self.m_action.m_moved)
        c, s = math.cos(angle), math.sin(angle)
        self.m_position[0] += x * c + z * s
        self.m_position[1] += y
        self.m_position[2] += z * c - x * s

    def sword(self, what, frame=0):
        """Draw it, throw it up and so on, once the motion is that far."""
        if self.m_sword is not None:
            self.m_sword.ask(what, self._hand_place(),
                             self.m_action.frame >= frame if frame else True)

    def color(self):
        """0x1F1B70: once a frame, when it does not stand still."""
        armour = self.m_skills.m_armour
        if armour != self.m_lined:                  # 0x1F0B70
            self.m_lined = armour
            for slot in (2, 3):
                self.m_line.end(slot)
            if armour:
                self.m_line.begin(*(2, RED_LINE) if armour == 3 else (
                    3, BLUE_LINE))
        if self.m_super_form != self.m_gilded:      # 0x2DE7D0
            self.m_gilded = self.m_super_form
            for tint in (self.m_tint, self.m_line):
                tint.end(6)
                if self.m_gilded:
                    tint.begin(6, GILDED)
        if self.m_stop <= 0:
            self.m_tint.step()
            self.m_line.step()

    def bears(self):
        """0x1F0D80: a blow that does not move it is seen all over it."""
        kinds = self.m_skills.m_armour
        slot, color = {1: (3, BLUE), 3: (2, RED)}.get(kinds, (0, BLUE))
        self.m_tint.begin(slot, color, 3.0, 7.0, 3.0)
        self.shake(2, 0.5)

    def carry_sword(self):
        if self.m_sword is not None and self.m_stop <= 0:
            self.m_sword.step(self._hand_place())
            self.m_sword.trail(
                [self._hand_place(part) for part in (
                    GRIP, self.m_sword.m_tip)],
                self.m_angle, self.m_moves.m_size)

    def _hand_place(self, offset=(0.0, 0.0, 0.0)):
        return self.m_position if self.m_reach is None else self.m_reach(
            self, HAND, offset)

    def spin(self):
        """0x1D1370: turn as the bone `Trans` did; some throws ask for it."""
        x, y, z, w = self.m_action.m_turned
        self.m_angle = wrap(self.m_angle + math.asin(max(-1.0, min(
            1.0, 2 * (w * y - x * z)))))

    def toward_opponent(self, widest=None):
        """0x302670: to where it was a frame ago.

        With a widest angle (0x2EA480) an opponent further aside, above or
        below gets a blow straight ahead, up or down by that angle.
        """
        way = [b - a for a, b in zip(self.m_last, self.m_other.m_last)]
        length = math.hypot(*way) or 1.0
        if widest is not None:
            x, y, z = self._distance()
            c, s = math.cos(self.m_last_angle), math.sin(self.m_last_angle)
            ahead = x * s + z * c
            if max(abs(math.atan2(y, ahead)),
                   abs(math.atan2(x * c - z * s, ahead))) > widest:
                rise = math.copysign(widest, y) if y else 0.0
                return [s * math.cos(rise), math.sin(rise),
                        c * math.cos(rise)]
        return [part / length for part in way]

    def jump_ahead(self, far):
        """From where the last frame left it."""
        x, y, z = self.m_last
        angle = self.m_last_angle
        self.m_position = [x + far * math.sin(angle), y,
                           z + far * math.cos(angle)]
        self.settle()

    def aside(self):
        """How far the opponent is from ahead, by the last frame."""
        x, _y, z = (b - a for a, b in zip(
            self.m_last, self.m_other.m_position))
        return wrap(math.atan2(x, z) - self.m_last_angle)

    def turn_by(self, angle):
        self.m_angle = wrap(self.m_angle + angle)

    def expect(self, *lists, far=()):
        """Count these buttons in their order from the next frame on."""
        self.m_presses = [c_presses(*buttons, far=index in far)
                          for index, buttons in enumerate(lists)]
        return self.m_presses

    def goes_on_with(self, kind):
        """0x1EBB70: into a special move; does it have that one?"""
        specials = self.m_specials
        for place, (own, commands) in enumerate(specials.m_moves):
            if own == kind:
                specials.m_used, specials.m_place = commands[0], place
                self.enter(SPECIAL, place)
                return True
        return False

    def turn_round(self):
        self.m_angle = wrap(self.m_angle + math.pi)

    def lands(self, hovered):
        """0x31A780: on the floor, or back at the height where one hovered."""
        if hovered and not self.m_grounded and (
                self.m_position[1] <= self.m_standing):
            self.m_position[1] = self.m_standing
            self.m_stance = HOVERING
        elif not self.m_grounded:
            return False
        self.m_careful = self.m_still = False
        self.halt()
        self.play(736, 3, 0.0)
        self.sound(12)
        self.advance()
        return True

    def turn(self, most):
        """0x1D14B0: toward the opponent, unless it is at one's back."""
        if self.m_other is not None:
            turn = wrap(self._bearing() - self.m_angle)
            if abs(turn) < math.pi / 2:
                self.m_angle = wrap(
                    self.m_angle + max(-most, min(most, turn)))
            self.m_heading = self.m_angle

    def _stride(self):
        """0x1E4020: the speed of a walk."""
        _directions, turn, which = WALKS[self.m_state]
        angle = self.m_angle + turn
        speed = self.m_moves.m_speeds[which] * (
            HOVER_FASTER if self.m_stance == HOVERING else WALK_FASTER)
        speed *= 1 + (QUICK if self.m_quick else MORE_SPEED if (
            self.m_boosts[1]) else self.m_skills.faster(
                self.m_stance == HOVERING))
        if self._heavier():
            speed *= 1 + HEAVIER
        self.halt()
        self.m_speed = [speed * math.sin(angle), 0.0, speed * math.cos(angle)]

    def _heavier(self):
        return self.m_sword is not None and self.m_sword.m_other

    def halt(self):
        self.m_speed, self.m_pull, self.m_drag = (
            [0.0] * 3, [0.0] * 3, [0.0] * 3)

    def _steer(self):
        """0x1E22A0: once, on the way down of a jump straight up."""
        view = self.m_turned & 0xF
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

    def drift(self, floor=True):
        """0x1CB6E0: move, pull, stay near the opponent, find the floor."""
        for axis in range(3):
            self.m_position[axis] += self.m_speed[axis]
            self.m_speed[axis] += self.m_drag[axis]
            if self.m_speed[axis] * self.m_drag[axis] > 0:
                self.m_speed[axis] = self.m_drag[axis] = 0.0
            self.m_speed[axis] += self.m_pull[axis]
        if not self.m_still:                        # 0x1D0FA0
            self.follow_motion(1.0, self.m_heading)
        self.m_position[1] = min(self.m_position[1], CEILING)
        x, _y, z = self._distance()
        far = math.hypot(x, z)
        if far > self.m_tether:
            self.m_farthest = True
            self.m_position[0] += x / far * (far - self.m_tether)
            self.m_position[2] += z / far * (far - self.m_tether)
        if floor:
            self._land()

    def settle(self):
        """0x1D0E60, after all have moved: the walls, and the floor again.

        True when a wall was there.
        """
        x, y, z = self.m_position
        stop = self.m_wall and not self.m_unwalled and self.m_wall(
            self.m_last, self.m_position, self.m_moves.m_wide)
        self.m_side = stop or None
        if max(abs(a - b) for a, b in zip(
                self.m_position, self.m_last)) > 1e-5:
            self.m_walled = bool(stop)              # 0x2FFBB0
        if stop:
            fell = y - self.m_last[1]
            if abs(fell) > 1e-5 or side_of(stop)[1] & LIFTS:
                y = stop[1] + math.copysign(min(
                    abs(y - stop[1]), self.m_moves.m_wide / 2), fell)
            self.m_position = [stop[0], y, stop[2]]
        self._land()
        return bool(stop)

    def _land(self):
        if self.m_rising:
            self.m_grounded = False
            return
        reach = CATCH_FALL if self.m_careful or (
            self.m_stance == HOVERING) else CATCH
        spot = self._find_floor(reach)
        self.m_grounded = spot is not None
        if spot is not None:
            self.m_position = spot

    def floor_below(self, place, far=60.0):
        """0x3002D0: how high the floor is there, if any."""
        x, y, z = place
        stop = self.m_floor([x, y + 0.5, z], [x, y - far, z])
        return None if stop is None else stop[1]

    def _find_floor(self, reach):
        """0x2FFE90: a ball goes from where one was to below one's feet."""
        height = self.m_moves.m_height
        x, y, z = self.m_position
        tall = max(height, reach)
        further = 1 + reach / (2 * tall)
        start = [self.m_last[0], self.m_last[1] + tall - 0.5, self.m_last[2]]
        end = [start[0] + (x - start[0]) * further, y - tall - reach,
               start[2] + (z - start[2]) * further]
        stop = self.m_floor(start, end)
        if stop is None:
            return [x, LOWEST, z] if y < LOWEST else None
        stop[1] += height - BALL
        if y - stop[1] > reach:
            return None
        self.m_ground = stop
        return stop

    # -- actions ------------------------------------------------------------

    def play(self, slot, index=0, blend=0.0):
        self._begin(self.m_moves, slot, index, blend)
        self.m_borrowed, self.m_still = None, False
        if self.m_state == ATTACK:
            if (self.m_moves.m_number, slot % 300, index) not in SAME_SWING:
                self.swing_again()
            self.m_cues = list(CUES.get(self.m_moves.m_number, {}).get(
                (slot - 300 if slot >= 500 and slot < 600 else slot, index),
                ()))
            self.m_whistles = [hit.m_first - WHISTLE_BEFORE for hit in (
                self.motion_hits() if self.m_whistling and (
                    self.m_moves.m_number, slot % 300, index) not in STILL
                else ())]
            self.m_played = self.m_attack is not None
            self._cue()

    def follow(self, other, slot, index=0, blend=0.0):
        """0x1CD8F0: play a motion that belongs to another fighter."""
        self._begin(other.m_moves, slot, index, blend)
        self.m_borrowed, self.m_still = other.m_moves, False

    def _begin(self, moves, slot, index, blend):
        self.m_slot = slot
        self.m_action = moves.action(slot, index, blend, self.m_action)
        self.m_level = self.m_hit = 0
        self.m_struck = self.m_connected = False
        self.m_smashed = []
        self.m_heading = self.m_angle

    def advance(self, speed=1.0):
        self.m_action.step(speed / 60)
        self.m_hung = self.motion_hits()
        if self.m_state == ATTACK:
            self._cue()
