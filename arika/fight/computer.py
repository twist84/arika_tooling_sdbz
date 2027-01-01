"""How the computer plays a fighter, after 0x1CA080 of the EU-beta ELF.

It holds buttons like a player, but orders special moves by their number. What
it does is written in scripts of numbers, `native_computer_data.py`.
There are five kinds: what to do, how to go on, how to get up, what to do about
a blow or shot of the opponent, and those that others call.
See `research/NATIVE_FIGHT_COMPUTER.md`.
"""
import math
import random

from arika.formats import builds
from arika.fight.native_computer_data import (
    CALLED, CHOICES, ESCAPES, FOLLOWS, FOLLOW_CHANCES, FOLLOW_CHOICES,
    GUARD_CHANCES, HEALTH_LEFT, RISES, RISE_CHANCES, RISE_CHOICES, RISING,
    SCRIPTS, SECONDS_LEFT, SEEN, SEEN_CHANCES, SEEN_CHOICES, SKILLS, SOONER,
    STATES, WAITS, WAYS)

AHEAD, BACK, GUARD = 8, 4, 0x80
SPECIAL_ORDER = 237             # what a script adds to the number of a move
# The five kinds.
PLAIN, GOES_ON, GETS_UP, SEES, CALLS = range(5)
# What a state allows (`STATES`).
NOTICES, WAITING, ACTS, GUARDS = 1, 2, 4, 8
PRESSES, ORDERS, ASKS, IN_A_BLOW, WALKS = 0x10, 0x20, 0x80, 0x100, 0x200
AT_ONCE, UNSEEING, AFTER_PRESS, AFTER_ORDER = 1, 2, 0x10, 0x20
FORGOTTEN = 0x17A
# Steps that are looked for; others are named where they are done.
RETRY, ORDER, NOW_AND_THEN, LATER = 4, 7, 16, 24
END_PRESS, END_ORDER, ELSE, END_IF = 19, 21, 22, 23
LENGTHS = {1: 3, 6: 2, 7: 5, 8: 2, 9: 2, 10: 9, 11: 5, 15: 2, 16: 2, 17: 2,
           24: 2}
MOST_STEPS = 31                 # of one frame
GUARDED, HELD, HIT, GRABS = 44, 51, 36, 49
BLOW, SPECIAL, UP_AGAIN = 53, 54, 38
CAREFUL_FOR = 30                # after it was hit more than once
UNSEEN = 0x9000D00              # flags of hits it does not look at
SWINGS = {26, 27, GRABS, BLOW, SPECIAL}     # states with a blow to look at


class c_plan:
    """A script of one kind, and how far it is."""

    def __init__(self):
        self.m_script, self.m_at = None, 0


def can_guard(fighter):
    """0x1CA618 of the final versions: who has no guard does not try it."""
    return builds.current() == builds.BETA or fighter.m_skills.guards()


class c_computer:
    """`step` gives the buttons of a frame, `m_order` a special move.

    `rank` is which of the ten opponents of Z Survivor it is, the last ones
    being the best; `length` how many seconds a round has, or None. With the
    `rating` of who fights it, `rank` is only its place, and that its skill.
    """

    def __init__(self, fighter, rank=0, length=60.0, chance=None,
                 rating=None):
        self.m_fighter, self.m_rank = fighter, rank
        self.m_rating = rating
        self.m_chance = chance or (lambda: random.randrange(1 << 15))
        self.m_limits = next((row for row in SECONDS_LEFT if (
            length is not None and length <= row[0])), SECONDS_LEFT[-1])
        self.m_plans = [c_plan() for _kind in range(5)]
        self.m_kind, self.m_phase, self.m_step = PLAIN, 0, 0
        self.m_flags = self.m_danger = 0
        self.m_careful = 0                          # frames
        self.m_order, self.m_buttons = None, 0
        self.m_before = self.m_seen = None          # its state, their hit
        self.m_called, self.m_caller = 0, PLAIN
        self.m_count = self.m_held = 0              # of a step
        self.m_waits = False
        self.m_way, self.m_far, self.m_gone = 0, 0.0, 0.0
        self.m_place, self.m_true = (0.0, 0.0), False

    @property
    def m_skill(self):
        """0 to 29"""
        return SKILLS[self.m_rank] if self.m_rating is None else (
            self.m_rating.m_skill)

    # -- a frame ------------------------------------------------------------

    def rest(self):
        """Each frame, also those in which it stands still after a hit."""
        self.m_careful = max(0, self.m_careful - 1)

    def step(self, seconds=None, shots=()):
        """0x1CA080: the buttons it holds now."""
        self.m_order, self.m_buttons = None, 0
        if self.m_fighter.m_state in (GUARDED, HELD, HIT):
            self._turn_to(PLAIN)
            return 0
        if self.m_fighter.m_held:
            return 0
        self.m_seconds = math.inf if seconds is None else seconds
        for _count in range(MOST_STEPS):
            self.m_flags &= ~AT_ONCE
            if self._gets_up():
                self._turn_to(GETS_UP)
            elif self._sees(shots):
                self._turn_to(SEES)
            self._run()
            self.m_before = self.m_fighter.m_state
            if not self.m_flags & AT_ONCE:
                break
        return self.m_buttons

    def _dice(self, sides):
        return self.m_chance() >> 5 & sides - 1

    def _allows(self, what):
        return STATES[self.m_fighter.m_state] & what

    @property
    def m_number(self):
        return self.m_fighter.m_moves.m_number

    # -- which script -------------------------------------------------------

    def _turn_to(self, kind):
        """0x1CA4E0: begin one of this kind."""
        self.m_kind, self.m_phase = kind, 0

    def _back_to(self, kind):
        """0x1CA470: go on with the one of this kind."""
        self.m_kind, self.m_phase = kind, 1
        self.m_flags &= ~FORGOTTEN
        if self.m_plans[kind].m_script is None:
            self._turn_to(kind)

    def _look(self):
        """0x1CA230: is the danger another one now?"""
        old, danger = self.m_danger, 3
        while danger and self.m_limits[danger] < int(self.m_seconds if (
                self.m_seconds != math.inf) else 99) and (
                    HEALTH_LEFT[danger] < self.m_fighter.m_health):
            danger -= 1
        self.m_danger = danger
        return danger != old

    def _gets_up(self):
        """0x1C8CE0: something else than to stand, after it got up."""
        return self._allows(NOTICES) and not self.m_flags & UNSEEING and (
            self.m_fighter.m_stop <= 0) and self.m_before == UP_AGAIN and (
                self.m_fighter.m_state != UP_AGAIN) and (
                    self._dice(32) < RISE_CHANCES[self.m_number][
                        self.m_danger])

    def _sees(self, shots):
        """0x1C8F50: a new blow of the opponent, or a shot that is near."""
        other, near = self.m_fighter.m_other, False
        hits = other.hits() if other.m_state in SWINGS else ()
        which = max(other.m_hit, other.m_level)
        hit = hits[which] if which < min(16, len(hits)) else None
        if hit is not None and hit.m_flags & UNSEEN:
            hit = None
        for shot, place in shots:
            if shot is not None and math.dist(
                    place, self.m_fighter.m_position) <= shot.m_near:
                hit, near = shot, True
                break
        if hit is self.m_seen:
            return False
        self.m_seen = hit
        if hit is None:
            return False
        if self.m_kind == SEES:
            return True
        chance = SEEN_CHANCES[self.m_number][self.m_danger]
        if near:
            chance = min(31, 2 * chance)
        return self._dice(32) < chance

    def _choose(self):
        """The script of a kind to begin with."""
        kind, number, danger = self.m_kind, self.m_number, self.m_danger
        self.m_flags &= ~FORGOTTEN
        if kind == CALLS:
            which = self.m_called
        else:
            row = {PLAIN: CHOICES, GOES_ON: FOLLOW_CHOICES,
                   GETS_UP: RISE_CHOICES, SEES: SEEN_CHOICES}[kind][number]
            if kind == PLAIN:
                row = row[danger]
            elif kind == GOES_ON:
                row = row[self.m_rank][danger]
            elif kind == SEES:
                row = row[min(self.m_seen.m_height, len(row) - 1)]
            which = row[self._dice(16)]
        scripts = (SCRIPTS, FOLLOWS, RISING, SEEN, CALLED)[kind][number]
        plan = self.m_plans[kind]
        plan.m_script = scripts[which if which < len(scripts) else 0]
        plan.m_at = 0
        if kind == GETS_UP:
            self.m_fighter.enter(0)

    # -- its steps ----------------------------------------------------------

    def _run(self):
        """0x1C94C0, 0x1C8AC0"""
        if self.m_kind == PLAIN and self.m_phase < 2 and self._look():
            self.m_phase = 0
        if self.m_phase == 0:
            self._choose()
        plan = self.m_plans[self.m_kind]
        if self.m_phase != 2:
            self.m_phase = 2
            self.m_step = plan.m_script[plan.m_at]
            self._begin(plan)
        if not self._goes(plan):
            self.m_phase = 1
            self._next(plan)

    @staticmethod
    def _given(plan, which=0):
        return plan.m_script[plan.m_at + 1 + which]

    @staticmethod
    def _on(plan, step=None):
        """0x1C9350: to the step behind it."""
        plan.m_at += LENGTHS.get(
            plan.m_script[plan.m_at] if step is None else step, 1)
        return plan.m_script[plan.m_at] if (
            plan.m_at < len(plan.m_script)) else None

    def _begin(self, plan):
        step = self.m_step
        if step == 1:                               # walk
            self.m_waits, self.m_way = True, WAYS[self._given(plan)]
            self.m_far = self._given(plan, 1) / 10
        elif step == ORDER:
            self.m_waits = True
            self.m_which, self.m_ends = plan.m_script[
                plan.m_at + 2:plan.m_at + 4]
        elif step in (15, NOW_AND_THEN):            # wait
            self.m_waits, self.m_count = True, self._given(plan)
            if step == NOW_AND_THEN:                # 0x1C806C
                which = self.m_count
                self.m_count = WAITS[which][self.m_skill] - SOONER[which][
                    self._dice(16)]
        elif step == 17:                            # guard
            self.m_waits, self.m_count = True, self._given(plan)

    def _goes(self, plan):
        """Is the step still going on?"""
        step = self.m_step
        if step == 1:
            return self._walks()
        if step in (2, 3, RETRY, 5, 9, 10, 11, 12, 13, 14):
            return not self._allows(ACTS)
        if step == 6:                               # press
            if not self._may(PRESSES):
                return True
            self.m_buttons |= self._given(plan)
        elif step == 8:                             # at any time
            self.m_buttons |= self._given(plan)
        elif step == ORDER:                         # 0x1C6D20
            if self.m_waits:
                if not self._may(ORDERS):
                    return True
                self.m_waits = False
                self.m_order = (self._given(plan) - SPECIAL_ORDER,
                                self.m_which, self.m_ends)
            return self.m_fighter.m_stop > 0
        elif step in (15, NOW_AND_THEN):            # 0x1C80E0, 0x1CA770
            if self.m_waits:
                if self.m_fighter.m_stop > 0 or not self._allows(
                        IN_A_BLOW if self.m_flags & (
                            AFTER_PRESS | AFTER_ORDER) else WAITING):
                    return True
                self.m_waits = False
            if self.m_count > 0:
                self.m_count -= 1
                return True
        elif step == 17:                            # 0x1C7670
            if self.m_waits:
                if not self._allows(GUARDS):
                    return True
                self.m_waits = False
            if self.m_count > 0:
                self.m_buttons, self.m_count = GUARD, self.m_count - 1
                return True
        elif step >= LATER:                         # is it skilled enough?
            if not self._allows(ASKS):
                return True
            self.m_true = self.m_skill >= self._given(plan)
        return False

    def _may(self, what):
        """0x1CA640: press or order something now.

        What should follow a blow does so only when that has met something;
        else all of it is left out.
        """
        fighter, state = self.m_fighter, self.m_fighter.m_state
        if not self.m_flags & (AFTER_PRESS | AFTER_ORDER):
            return self._allows(what)
        if not self._allows(IN_A_BLOW):
            return False
        if self.m_flags & AFTER_ORDER:
            if state in (BLOW, SPECIAL):
                return fighter.m_connected
            self._skip(END_ORDER)
            return False
        if state in (BLOW, SPECIAL):
            return True
        self._skip(END_PRESS)
        return False

    def _skip(self, wanted):
        """0x1CA7D0"""
        plan = self.m_plans[self.m_kind]
        while self.m_step != wanted:
            if self.m_step == END_PRESS:
                self.m_flags &= ~AFTER_PRESS
            elif self.m_step == END_ORDER:
                self.m_flags &= ~AFTER_ORDER
            self.m_step = self._on(plan, self.m_step)
        self._next(plan)
        self.m_step = plan.m_script[plan.m_at]

    def _walks(self):
        """0x1C8290: until it is far enough, or something is in the way."""
        fighter = self.m_fighter
        x, _y, z = fighter.m_position
        if self.m_waits:
            if not self._allows(WALKS):
                return True
            self.m_waits, self.m_place, self.m_gone = False, (x, z), 0.0
        self.m_buttons = self.m_way
        self.m_gone += math.hypot(x - self.m_place[0], z - self.m_place[1])
        self.m_place = x, z
        stopped = fighter.m_side is not None or (
            fighter.m_touched and self.m_way & AHEAD) or (
                fighter.m_farthest and self.m_way & BACK)
        if not stopped and self.m_gone < self.m_far or (
                not self._allows(WALKS)):
            return True
        fighter.enter(0)
        self.m_flags |= AT_ONCE
        return False

    def _next(self, plan):
        """What a step does at its end."""
        step = self.m_step
        more = step not in (0, 1, 6, ORDER, 8)
        if step in (9, 10, 11):                     # call another one
            if step == 9:
                self._call(self._given(plan))
            elif step == 11:
                which = self._given(plan, self._dice(4))
                self._call(which)
            else:                                   # by the distance
                x, _y, z = (a - b for a, b in zip(
                    self.m_fighter.m_position,
                    self.m_fighter.m_other.m_position))
                far = math.hypot(x, z)
                for which in range(4):
                    if far <= self._given(plan, which):
                        self._call(self._given(plan, 4 + which))
                        break
            self._on(plan)
        elif step == ELSE:                          # 0x1C7130
            self._pass(plan)
        else:
            self._on(plan)
            if step == 2:                           # from the beginning
                self._turn_to(PLAIN)
            elif step in (3, RETRY):                # 0x1C7EF0
                more = step == 3 or self._dice(32) < (
                    FOLLOW_CHANCES[self.m_number][self.m_skill])
                if more:
                    self._turn_to(GOES_ON)
            elif step == 5:                         # 0x1C7480
                if self.m_kind == SEES:             # 0x1C9340
                    self.m_seen = None
                self._back_to(PLAIN)
            elif step == 12:                        # 0x1C7390
                self._back_to(self.m_caller)
            elif step == 13:
                self.m_flags |= UNSEEING
            elif step == 14:
                self.m_flags &= ~UNSEEING
            elif step == 18:
                self.m_flags |= AFTER_PRESS
            elif step == END_PRESS:
                self.m_flags &= ~AFTER_PRESS
            elif step == 20:
                self.m_flags |= AFTER_ORDER
            elif step == END_ORDER:
                self.m_flags &= ~AFTER_ORDER
            elif step >= LATER and not self.m_true:
                self._pass(plan)
                self._on(plan)
        if more:
            self.m_flags |= AT_ONCE

    def _call(self, which):
        """0x1C8890"""
        self.m_called, self.m_caller = which, self.m_kind
        self._turn_to(CALLS)

    def _pass(self, plan):
        """0x1CA980: to the `ELSE` or `END_IF` that belongs to this one."""
        deep, step = 1, plan.m_script[plan.m_at]
        while deep:
            step = self._on(plan, step)
            if step == END_IF or step == ELSE and deep == 1:
                deep -= 1
            elif step >= LATER:
                deep += 1

    # -- what it decides without a script -----------------------------------

    def guards(self):
        """0x1CA310: is it lucky, when something meets it?"""
        return can_guard(self.m_fighter) and bool(self._allows(GUARDS)) and (
            self.m_careful > 0 or self._lucky())

    def _lucky(self):
        """0x1CA400"""
        return self._dice(32) < GUARD_CHANCES[self.m_number][self.m_skill]

    def rises(self):
        """0x1DD254: the state in which it gets up."""
        return RISES[(self.m_chance() >> 5) % 10] if self._lucky() else 38

    def escapes(self):
        """0x1F485C: the state in which it is on its feet at once."""
        return ESCAPES[(self.m_chance() >> 5) % 10] if self._lucky() else 80
