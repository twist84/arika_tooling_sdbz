"""More than two on a stage at once: not in the original game.

Those who enter wait in a row. Some of them fight at a time, each against
whoever is near or hit it last. Who has no health left makes room for the
next, and the last one who stands wins. All that one of them does is that of a
normal match (`fighter.py`).
"""
from itertools import combinations
import math
import random

import numpy as np

from arika.fight.blasts import c_blasts
from arika.fight.computer import c_computer
from arika.fight.fight import c_fight
from arika.fight.fight_camera import c_fight_camera
from arika.fight.fight_screen import (
    COMBO, DRAW, FIRST, KNOCKOUT, NAME_LETTERS, REVERSAL, WAKES, WHITE,
    c_words, clock, name_letters)
from arika.fight.fighter import (
    ATTACK, FALL, GRABBING, GRABS, HOMES_IN, SPECIAL, exchange, push_apart)
from arika.fight.fighter_reactions import GUARDED, HIT
from arika.fight.fighter_specials import TAKEN
from arika.fight.fighter_throws import HELD, THROWS
from arika.fight.native_fight_data import STARTS
from arika.fight.rounds import FIGHT, NOBODY, OVER, SLOW, c_rounds
from arika.screens.native_card_data import FIGHTERS

LIES_FOR, COMES_AFTER = 150, 50         # frames: who is beaten, and the next
FROM_ABOVE, ENTERS_NEAR, ROOM = 45.0, 60.0, 15.0
LOOKS_AGAIN, CLOSER = 90, 0.6           # when another one is a better target
MIXES = 300                             # the computer looks for somebody else
FRAIL = 2.5                             # while others wait, all is over sooner
CAUGHT = HELD, TAKEN
BUSY = {ATTACK, GRABS, SPECIAL, THROWS, HIT, GUARDED, *CAUGHT, *HOMES_IN}
FARTHEST = 110.0                        # from the opponent; 100 in a match
LEFT_AT = 88.0                          # the line that counts them
WIDEST = 200.0                          # how far the camera goes away
EDGE = 0.8                              # of the picture, for all to be in
OUT_FOR = 120                           # frames that tell who is out
BODY = 25.0                             # no part of one is further from it


def drawn(first, count, chooser=random, among=FIGHTERS):
    """`count` fighters: those that were chosen, and others by chance.

    Nobody comes twice before all of them have been there.
    """
    out = list(first)[:count]
    while len(out) < count:
        left = [one for one in among if one not in out] or list(among)
        chooser.shuffle(left)
        out += left[:count - len(out)]
    return out


def near(start, end, fighter, radius):
    """Can what is between these places touch it at all? Quickly told."""
    x, y, z = fighter.m_position
    ax, ay, az = float(start[0]), float(start[1]), float(start[2])
    bx, by, bz = end[0] - ax, end[1] - ay, end[2] - az
    px, py, pz = x - ax, y - ay, z - az
    long = bx * bx + by * by + bz * bz
    part = max(0.0, min(1.0, (
        px * bx + py * by + pz * bz) / long)) if long else 0.0
    px, py, pz = px - bx * part, py - by * part, pz - bz * part
    return px * px + py * py + pz * pz < (
        radius + BODY * fighter.m_grown) ** 2


class c_rumble_blasts(c_blasts):
    """Shots also meet others than the one they were meant for."""

    def __init__(self, *args, foes):
        super().__init__(*args)
        self.m_foes = foes

    def meet(self):
        for blast in self.flying():
            blast.m_target = self._target(blast, lambda one: near(
                blast.m_from, blast.m_place, one,
                blast.m_radius) and self._touches(blast, self.m_body(one)))
        super().meet()

    def _target(self, shot, meets):
        """Whom it meets; not its target when that is held by another."""
        foes = self.m_foes(shot.m_owner)
        return next((one for one in foes if not one.m_safe and meets(one)),
                    shot.m_target if shot.m_target in foes or not foes
                    else foes[0])

    def _beam_meets(self, beam):
        meant = beam.m_target
        pieces = self._wide(beam, beam.m_data.m_radius)
        beam.m_target = self._target(beam, lambda one: any(
            near(start, end, one, radius)
            for (start, end), radius in pieces) and self._crosses(
                beam, self.m_body(one), beam.m_data.m_radius) is not None)
        super()._beam_meets(beam)
        beam.m_target = meant


class c_rumble_camera(c_fight_camera):
    """Turns with two of them, and goes back until all are seen."""

    def __init__(self, pair, everybody):
        self.m_everybody = everybody
        super().__init__(pair)

    def watch(self, pair):
        self.m_fighters = tuple(pair)
        if {id(self.m_left), id(self.m_right)} != {id(one) for one in pair}:
            self._find_sides()

    def _aim(self):
        super()._aim()
        places = np.array([one.m_position for one in self.m_everybody()])
        if len(places) < 3:
            return
        middle = (places.min(axis=0) + places.max(axis=0)) / 2
        both = np.array([one.m_position for one in self.m_fighters])
        goal = np.array((middle[0], self.m_goal[1], middle[2]))
        needed = self._needs(goal, places)
        if needed > WIDEST:                     # then at least those two
            goal = self.m_goal
            needed = max(self._needs(goal, both), min(
                WIDEST, self._needs(goal, places)))
        self.m_goal = goal
        self.m_goal_distance = max(self.m_goal_distance, needed)

    def _needs(self, goal, places):
        """How far away the camera has to be for all of them to be seen."""
        pitch, yaw, _roll = self.m_goal_turn
        back = np.array((math.cos(pitch) * math.sin(yaw), -math.sin(pitch),
                         math.cos(pitch) * math.cos(yaw)))
        right = np.array((math.cos(yaw), 0.0, -math.sin(yaw)))
        up = np.cross(back, right)
        high = EDGE * math.tan(math.radians(self.m_goal_view) / 2)
        gaps = places - goal
        return float(max(np.max(gaps @ back + np.abs(gaps @ right) / (
            high * 4 / 3)), np.max(gaps @ back + np.abs(gaps @ up) / high)))


class c_rumble_rounds(c_rounds):
    """One round without a clock; `finish` tells who is left."""

    def __init__(self, fight):
        super().__init__(None, 1)
        self.m_fight, self.m_last = fight, None

    def begin(self, fighters):
        self.m_last = None
        super().begin(fighters)

    def _is_final(self):
        return False

    def finish(self, index):
        self.m_last = index

    def won(self):
        return self.m_winner

    def _fight(self):
        if self.m_last is None:
            return
        self.m_winner, self.m_slow, self.m_every = self.m_last, SLOW, 2
        for index, fighter in enumerate(self.m_fighters):
            fighter.m_counts, fighter.m_held = False, index != self.m_last
        self.m_words = c_words(DRAW) if self.m_last == NOBODY else c_words(
            KNOCKOUT, 1)
        self._go(OVER)

    def _over(self):
        self.m_wins = [0, 0]
        super()._over()

    def _shown_gauges(self):
        """Of the one that is watched, and of its opponent."""
        out = []
        for side, fighter in enumerate(self.m_fight.pair()):
            gauges = self.m_gauges[self.m_fighters.index(fighter)]
            gauges.m_side = side
            out.append(gauges)
        return out

    def _show(self, moved=False):
        for fighter, gauges in zip(self.m_fighters, self.m_gauges):
            news = fighter.m_news if moved and not fighter.m_absent else ()
            for what, *rest in news:
                other = self.m_gauges[self.m_fighters.index(fighter.m_other)]
                if what == 'hits':
                    other.count(rest[0])
                elif what == 'combo':
                    other.say(COMBO, rest[0])
                elif what in (FIRST, 'first'):
                    gauges.say(FIRST, rest[0])
                elif what in (REVERSAL, WAKES):
                    gauges.say(what, rest[0])
            gauges.step(fighter.m_health, fighter.m_ki / fighter.m_most_ki,
                        fighter.m_super, news)

    def sprites(self):
        out = clock(None) + self.m_words.sprites()
        for gauges in self._shown_gauges():
            out += gauges.sprites(0)
        return sorted(out, key=lambda one: one.z)


class c_rumble(c_fight):
    """`at_once` of those in `numbers` fight; the rest waits for its turn.

    `computers` is as in a match: who has None is played by somebody, which
    only the first two may be.
    """

    def __init__(self, files, stage, numbers, start=0, at_once=4,
                 computers=(None,), rank=4, chooser=random):
        self.m_at_once, self.m_chooser = max(2, at_once), chooser
        numbers = list(numbers)
        computers = (list(computers) + [rank] * len(numbers))[:len(numbers)]
        super().__init__(files, stage, numbers, start, computers=computers,
                         versus=True)

    # -- who is there -------------------------------------------------------

    def inside(self):
        """All that are on the stage, also who was just beaten."""
        return [one for one in self.m_fighters if not one.m_absent]

    def standing(self):
        return [one for one in self.inside() if not one.beaten()]

    def waiting(self):
        return len(self.m_queue)

    def foes(self, fighter):
        """Who may be hit by it: nobody who holds somebody, or is held."""
        return [one for one in self.standing() if one is not fighter and (
            not self._bound(one) or self._together(one, fighter))]

    @staticmethod
    def _together(one, two):
        """Does one of them hold the other?"""
        return one.m_state in CAUGHT and one.m_other is two or (
            two.m_state in CAUGHT and two.m_other is one)

    def _bound(self, fighter):
        return fighter.m_state in (THROWS, *CAUGHT) or any(
            one.m_state in CAUGHT and one.m_other is fighter
            for one in self.inside())

    def pair(self):
        """Who is watched, and its opponent."""
        return self.m_watched, self.m_watched.m_other

    def _face_off(self):
        self.m_queue = list(range(self.m_at_once, len(self.m_fighters)))
        self.m_downs, self.m_wait, self.m_looks = {}, 0, {}
        for index, one in enumerate(self.m_fighters):
            one.m_absent = index >= self.m_at_once
            one.m_first = True                  # no first attack of many
            one.m_frail = FRAIL if self.m_queue else 1.0
        for one in self.m_fighters:
            one.m_other = self._nearest(one)
        self.m_watched = self.m_fighters[0]
        self.m_told, self.m_known = None, {}        # who is out, and bodies

    def _nearest(self, fighter, but=None):
        """The best target: near, and not everybody's already."""
        around = [one for one in self.standing() if one not in (fighter, but)]
        aimed = [one.m_other for one in self.standing() if one is not fighter]
        return min(around, default=None, key=lambda one: math.dist(
            one.m_position, fighter.m_position) * (
                1 + 0.5 * sum(one is other for other in aimed)))

    def turn_to_next(self, index=0):
        """A player wants another opponent: the next one around it."""
        fighter, others = self.m_fighters[index], self.standing()
        if fighter not in others or fighter.m_state in BUSY or (
                len(others) < 3):
            return
        others.remove(fighter)
        place = others.index(fighter.m_other) if (
            fighter.m_other in others) else -1
        fighter.m_other = others[(place + 1) % len(others)]
        self.m_looks[index] = -4 * LOOKS_AGAIN      # and keeps it a while

    # -- what differs from a match ------------------------------------------

    def _make_rounds(self):
        return c_rumble_rounds(self)

    def _make_camera(self):
        return c_rumble_camera(self.pair(), self.inside)

    def _choose_lines(self):
        """Nobody speaks."""

    def _cards(self):
        return None, None

    def _sends_away(self, _two, _hit, _one):
        """All stay in this area."""
        return False

    def _leave_area(self):
        for one in self.m_fighters:
            one.m_sent = False

    def _places(self, line):
        """Round the middle of where a match begins."""
        x, z = (line[0] + line[2]) / 2, (line[1] + line[3]) / 2
        first = math.atan2(line[2] - line[0], line[3] - line[1])
        count = min(self.m_at_once, len(self.m_numbers))
        far = max(ROOM, ROOM * count / 4)
        return [self._ground(
            x - far * math.sin(first + math.tau * index / count),
            z - far * math.cos(first + math.tau * index / count))
            for index in range(len(self.m_numbers))]

    def _begin_blasts(self):
        self.m_blasts = c_rumble_blasts(
            self.m_fighters, self._hand, self._body, self._blow,
            self.m_walls.strike, self._hurt, foes=self.foes)
        self.m_houses = []

    def _computers(self):
        for fighter, rank in zip(self.m_fighters, self.m_computers):
            if rank is not None:
                fighter.m_computer = c_computer(fighter, rank, None)
                fighter.m_sees = lambda me=fighter: (
                    None, self.m_blasts.of(me.m_other))

    def _body(self, fighter):
        """The same for a whole frame, as many ask for it."""
        if id(fighter) not in self.m_known:
            self.m_known[id(fighter)] = super()._body(fighter)
        return self.m_known[id(fighter)]

    def _posed(self):
        return [(skeleton, one) for skeleton, one in zip(
            self.m_skeletons, self.m_fighters) if not one.m_absent]

    def _pose(self):
        posed = self._posed()
        for skeleton, fighter in posed:
            skeleton.step(fighter)
        where = {id(one): self._face_at(one) for _skeleton, one in posed}
        for skeleton, fighter in posed:
            if id(fighter.m_other) in where:
                skeleton.look(fighter, where[id(fighter.m_other)])
        for _skeleton, fighter in posed:
            fighter.carry_sword()
            fighter.color()

    def film(self, index, which):
        """Only of who is watched, or it would never end."""
        pair = self.pair()
        if self.m_fighters[index] in pair and not self._crowded():
            super().film(index, which)

    def _crowded(self):
        return len(self.inside()) > 2

    def _stands_still(self, index):
        """A super stops all, but not that of somebody in the crowd."""
        return self.m_fighters[index] in self.pair()

    # -- a frame ------------------------------------------------------------

    def _match(self, buttons):
        """As `step_match`, with each of them against each."""
        inside = self.inside()
        for fighter in inside:
            fighter.clear_news()
        for fighter in inside:
            index = self.m_fighters.index(fighter)
            fighter.step(buttons[index] if index < len(buttons) else 0)
        for one, two in combinations(inside, 2):
            # Who is held stays where the hand is.
            if not (self._bound(one) or self._bound(two)) or (
                    self._together(one, two)):
                push_apart(one, two)
        for fighter in inside:
            fighter.settle()
        self.m_blasts.step()
        self._pose()
        self.m_blasts.settle()
        self.m_known.clear()
        self._blows(inside)
        self._targets()
        self.m_camera.watch(self.pair())
        self.m_camera.step()
        self._mirror()
        for fighter in inside:
            fighter.look()
        self._row()

    def _blows(self, inside):
        met = set()
        for pair in combinations(inside, 2):
            exchange(pair, self._may_meet)
            met.update(id(one) for one in pair if one.m_met)
        for fighter in inside:
            fighter.m_met = id(fighter) in met
            hit = fighter.strikes(True)
            if hit is not None:
                self._smash(fighter, hit)
        self.m_blasts.meet()

    def _may_meet(self, one, two, hit):
        if two not in self.foes(one) or one.beaten() or (
                hit.m_flags & GRABBING and two is not one.m_other):
            return False
        point = self._meets(one, two, hit)
        if point:                               # now it is between them
            if one.m_state == ATTACK:
                one.m_other = two
            if not self._bound(two):
                two.m_other = one
        return point

    def _targets(self):
        """Who goes for whom from now on."""
        standing = self.standing()
        for index, fighter in enumerate(self.m_fighters):
            if fighter not in standing:
                continue
            self.m_looks[index] = age = self.m_looks.get(index, 0) + 1
            other = fighter.m_other
            if fighter.m_state in BUSY or self._bound(fighter):
                continue
            gone = other not in standing
            if self._strays(fighter):           # all stay in one picture
                fighter.m_other, self.m_looks[index] = self.m_watched, 0
                continue
            if not gone and age < LOOKS_AGAIN:
                continue
            mixes = fighter.m_computer is not None and age >= MIXES
            best = self._nearest(fighter, other if mixes else None)
            if best is None or best is other:
                continue
            if mixes:                           # or two pairs would remain
                fighter.m_other, self.m_looks[index] = best, 0
                continue
            if gone or math.dist(
                    best.m_position, fighter.m_position) < CLOSER * math.dist(
                        other.m_position, fighter.m_position):
                fighter.m_other, self.m_looks[index] = best, 0
        for fighter in standing:                # never pulled, only held back
            x, _y, z = np.subtract(
                fighter.m_position, fighter.m_other.m_position)
            fighter.m_tether = max(FARTHEST, math.hypot(x, z))
        if self.m_watched not in standing and standing:
            own = [one for one in standing if one.m_computer is None]
            self.m_watched = (own or standing)[0]

    def _strays(self, fighter):
        """Is it too far from the one whom the camera follows?"""
        x, _y, z = np.subtract(fighter.m_position, self.m_watched.m_position)
        return fighter.m_computer is not None and (
            self.m_watched in self.foes(fighter)) and (
                math.hypot(x, z) > FARTHEST)

    def _mirror(self):
        """Ahead is where its opponent is in the picture."""
        way = self.m_camera.m_way
        for fighter in self.inside():
            if fighter in self.pair() or fighter.m_other is None:
                continue
            fighter.m_mirrored = float(np.dot(way, np.subtract(
                fighter.m_position, fighter.m_other.m_position))) > 0

    def _row(self):
        """Who is beaten goes, and the next one comes from above."""
        if self.m_told is not None:
            name, age = self.m_told
            self.m_told = (name, age + 1) if age < OUT_FOR else None
        if self.m_rounds.m_phase != FIGHT:
            return
        for index, fighter in enumerate(self.m_fighters):
            if fighter.m_absent or not fighter.beaten():
                continue
            self.m_downs[index] = self.m_downs.get(index, 0) + 1
            fighter.m_counts, fighter.m_held = False, True
            if self.m_downs[index] >= LIES_FOR and (
                    not self._bound(fighter) and (self.m_queue or len(
                        self.standing()) > 1)):
                self._leave(fighter)
        standing = self.standing()
        if len(standing) < self.m_at_once and self.m_queue:
            self.m_wait += 1
            if self.m_wait >= COMES_AFTER:
                self.m_wait = 0
                self._enters(self.m_fighters[self.m_queue.pop(0)])
        elif len(standing) < 2:
            self.m_rounds.finish(self.m_fighters.index(standing[0]) if (
                standing) else NOBODY)

    def _leave(self, fighter):
        self.m_told = FIGHTERS[fighter.m_moves.m_number], 0
        fighter.m_absent = True
        fighter.clear_news()
        for other in self.standing():
            if other.m_other is fighter:
                other.m_other = self._nearest(other) or fighter

    def _enters(self, fighter):
        fighter.m_absent = False
        x, y, z = self._free_place()
        fighter.m_position = [x, y + FROM_ABOVE, z]
        fighter.m_last = list(fighter.m_position)
        fighter.m_standing = y
        fighter.m_held, fighter.m_counts = False, True
        fighter.m_other = self._nearest(fighter) or self.m_watched
        fighter.face()
        fighter.m_last_angle = fighter.m_angle
        fighter.enter(FALL)
        self.m_skeletons[self.m_fighters.index(fighter)].restart()

    def _free_place(self):
        """Near the fight, with room around it, and not behind a wall."""
        others = [one.m_position for one in self.inside()]
        middle = self.m_watched.m_position
        spots = []
        for index in range(12):
            way = math.tau * (index + self.m_chooser.random()) / 12
            far = ENTERS_NEAR * (0.4 + 0.6 * self.m_chooser.random())
            spot = self._ground(middle[0] + far * math.sin(way),
                                middle[2] + far * math.cos(way))
            if not self.m_walls.wall(middle, spot, 2.0):
                spots.append(spot)
        line = STARTS[self.m_stage][0]
        spots = spots or [self._ground(line[0], line[1])]
        return max(spots, key=lambda spot: min((
            math.dist(spot, other) for other in others), default=0))

    # -- on the screen ------------------------------------------------------

    def names(self):
        if not self._gauges_shown():
            return []
        out = []
        for side, fighter in enumerate(self.pair()):
            out += name_letters(side, FIGHTERS[fighter.m_moves.m_number])
        return out + self._count()

    def left(self):
        """How many may still win."""
        return len(self.standing()) + self.waiting()

    def _count(self):
        """Below the clock: how many are left, and who just went."""
        out, (wide, _y, scale) = [], NAME_LETTERS[1]
        lines = ['%d LEFT' % self.left()] + (
            ['%s IS OUT' % self.m_told[0]] if self.m_told is not None else [])
        for row, text in enumerate(lines):
            x = 256 - wide * len(text) / 2
            out += [('text', x + wide * place, LEFT_AT + 18 * row, scale,
                     letter, WHITE) for place, letter in enumerate(text)]
        return out

    def letters(self):
        return []

    def eyes(self, who):
        """Of a player, or of who is watched once it is out."""
        return self.m_fighters.index(self.pair()[who] if (
            self.m_fighters[who].m_absent) else self.m_fighters[who])
