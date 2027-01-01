"""The moves that a card teaches everybody, beside the original code."""
import math
import os
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

from arika.fight.fighter import (
    AHEAD, BACK, BLUE_LINE, DOWN, GILDED, HEAVY, JUMP, LIGHT, RED, RED_LINE,
    UP, c_fighter, c_moves, flat_floor)
from arika.fight.fighter_specials import (
    SHOUTS, SPECIAL, c_specials)
from arika.fight.native_fight_data import FIGHTERS
from arika.fight.native_shot_data import RECORDS
from arika.screens.native_skill_data import OWN_SKILLS
from arika.fight.native_special_data import (
    CARD_MOVES, RANKS, SHARED, SPECIALS)
from arika.fight.shots import (
    GONE, c_bent, c_big_bang, c_big_burst, c_called, c_charged, c_column,
    c_eye, c_fire, c_guided, c_gust, c_house, c_kiai, c_lance, c_outburst,
    c_ring, c_shell, c_shot, c_sphere, c_spirit, c_splinter, c_splits,
    c_stalks, c_strewn, c_tall_burst, c_twister, c_whip, flares, models)
from arika.fight.skills import c_skills
from arika.fight.tint import BLACK, PLAIN
from arika.rules import has_special
from stage_break_oracle import c_break_oracle
from test_fighter import c_lengths
from test_hits import a_hit
from test_specials import (
    c_grip_hits, c_long, c_parry_hits, c_shot_hits, enter, near, shots)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
# The own moves of cards that are not here yet.
NOT_YET = set()
BOTH = 0x240                            # light and heavy together
BOTH_TOGETHER = LIGHT | HEAVY


class c_longer(c_long):
    FRAMES = {**c_long.FRAMES, 326: 60, 626: 60, 374: 90, 674: 90}


class c_flare_hits(c_shot_hits):
    """What dazzles is of one kind, and nothing else hits."""

    def __init__(self, kind):
        super().__init__()
        self.m_kind = kind

    def __missing__(self, key):
        self[key] = [a_hit(
            first=14, last=26, kind=self.m_kind, damage=3,
            flags=0x24010011)] if key[0] % 300 == 78 else []
        return self[key]


class c_swoop_hits(c_shot_hits):
    """He waits for a blow in two motions, and then drops on somebody."""

    def __missing__(self, key):
        slot, part = key[0] % 300, key[1]
        if slot != 15:
            return super().__missing__(key)
        first, last = (2, 10) if part == 0 else (0, 39)
        self[key] = [] if part == 2 else [a_hit(
            first=first, last=last, damage=0, flags=0x408)] if part < 2 else [
                a_hit(first=3, last=5, kind=6, damage=15, launch=12,
                      flags=0x40000009)]
        return self[key]


def bits(kind):
    return 1 << next(place for place, row in enumerate(SHARED) if (
        row[0] == kind))


def script_of(kind, which=0, leaps=False):
    """The command of a move, and then some buttons."""
    rows = next(row[2] for row in SHARED if row[0] == kind)
    ways = [way & ~0x20 for way in rows[which % len(rows)][2:-1]]
    return ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
        ways, BOTH, after=0) + [BOTH] * 20 + [BOTH, 0, 0, 0] * 10 + [0] * 140


class c_look_tests(unittest.TestCase):
    """What moves of cards look like; nothing of the original is needed."""

    def _fighter(self, number):
        one, two = (c_fighter(c_moves(which, c_lengths()), [x, 0.0, 0.0],
                              flat_floor) for which, x in (
                                  (number, -20.0), (1, 20.0)))
        one.m_other, two.m_other = two, one
        return one

    def test_the_line_around_one_with_armour(self):
        one = self._fighter(23)
        for kinds, color in ((3, RED_LINE), (1, BLUE_LINE), (0, BLACK)):
            one.m_skills.armour(kinds)
            one.color()
            self.assertEqual(one.m_line.m_now, color)

    def test_armour_lights_up(self):
        one = self._fighter(23)
        one.m_skills.armour(3)
        one.bears()
        for _frame in range(4):
            one.color()
        self.assertEqual(one.m_tint.m_now, RED)
        for _frame in range(12):
            one.color()
        self.assertEqual(one.m_tint.m_now, PLAIN)

    def test_a_super_saiyan_is_gilded(self):
        one = self._fighter(1)
        one.m_super_form = True
        one.color()
        self.assertEqual((one.m_tint.m_now, one.m_line.m_now), (
            GILDED, GILDED))


class c_taught_tests(unittest.TestCase):
    def test_ranks(self):
        for number, rows in SPECIALS.items():
            self.assertEqual(len(rows), len(RANKS[number]))
            self.assertEqual(sorted(RANKS[number], reverse=True),
                             list(RANKS[number]))
        kinds = [kind for kind, _rows in c_specials(1, shared=0xFFFFF).m_moves]
        self.assertEqual(kinds[:3], [104, 134, 31])     # the supers go first
        self.assertEqual(kinds[-4:], [6, 4, 3, 5])
        self.assertEqual(len(c_specials(1).m_moves), len(SPECIALS[1]))

    def test_all_are_there(self):
        for kind, *_rest in SHARED:
            self.assertTrue(has_special(kind), kind)
            self.assertEqual(set(SHOUTS.get(kind, FIGHTERS)), set(FIGHTERS))

    def test_own_moves_of_cards(self):
        kinds = {row[0] for rows in CARD_MOVES.values() for row in rows}
        self.assertEqual(
            {kind for kind in kinds if not has_special(kind)}, NOT_YET)
        for number, rows in CARD_MOVES.items():
            self.assertEqual(len(rows), len(OWN_SKILLS[number]))
        for number, wanted in (1, 80), (5, 240):
            fighter = c_fighter(c_moves(number, c_longer()), skills=c_skills(
                own=1))
            fighter.m_super = wanted - 1
            for more in (False, True):
                fighter.m_super += more
                self.assertEqual(
                    fighter.m_specials._ready(fighter, 104), more)

    def test_only_who_was_taught_can_do_it(self):
        for shared in (0, bits(89)):
            fighter = c_fighter(c_moves(1, c_longer()), skills=c_skills(
                shared=shared))
            other = c_fighter(c_moves(2, c_longer()), (15.0, 0.0, 0.0))
            fighter.m_other, other.m_other = other, fighter
            fighter.begin()
            began = False
            for buttons in script_of(89):
                fighter.step(buttons)
                began = began or fighter.m_state == SPECIAL and (
                    fighter.m_kind == 89)
            self.assertEqual(began, bool(shared))

    def test_fire_burns_at_three_heights(self):
        owner = c_fighter(c_moves(1, c_longer()))
        owner.m_other = c_fighter(c_moves(2, c_longer()), (15.0, 0.0, 0.0))
        fire = c_fire(owner, RECORDS[0x4B1F60], (), 0, scale=0.7, far=50.0)
        fire.start(None)
        x, y, z = owner.m_position
        self.assertAlmostEqual(math.dist(fire.m_place[::2], (x, z)), 50.0)
        heights = set()
        for _frame in range(fire.SMALLER):
            fire.step()
            heights.add(round(float(fire.pieces()[0][0][1] - fire.m_place[1])))
            for name in ('BdAA', 'BdAB', 'BdBA', 'BdBB'):
                for _ahead, _turn, size, clear in fire.seen(name):
                    self.assertGreater(min(size), 0)
                    self.assertTrue(0 <= clear <= 1)
        self.assertEqual(heights, {15, 22, 29})
        while fire.m_state != GONE:
            fire.step()
        self.assertGreater(fire.m_age, fire.OVER)
        self.assertFalse(fire.m_solid)

    def test_their_files(self):
        self.assertEqual(models(1), set())
        self.assertEqual(models(1, bits(31)), {'e04268'})
        self.assertEqual(flares(1, bits(89)), {'eff/e00/e00326'})

    def test_dazed_only_once(self):
        """And not at all without health left."""
        from test_fighter import pair
        blow = a_hit(kind=10, damage=3)
        one, two = pair()
        two.take(blow, one, 0.0)
        self.assertEqual((two.m_reaction, two.m_glow[0]), (
            10, 'eff/e00/e00018'))
        two.take(blow, one, 0.0)
        self.assertEqual((two.m_reaction, two.m_glow), (6, None))
        one, two = pair()
        two.m_health = 1
        two.take(blow, one, 0.0)
        self.assertEqual(two.m_reaction, 6)

    def test_the_flash_stays_at_the_hand(self):
        from types import SimpleNamespace
        owner = SimpleNamespace(
            m_other=None, m_moves=SimpleNamespace(m_number=3), m_angle=0.0)
        ball = c_called(owner, RECORDS[0x4AF340], [None] * 9, 15)
        parts = ['BlAA', 'BlAB', 'FiAA', 'FiAB', *(
            'BlB' + letter for letter in 'ABCDEFG')]
        seen = set()
        for ball.m_age in range(60):
            shown = [name for name in parts if ball.shows(name)]
            self.assertLessEqual(len(shown), 3)
            seen.update(shown)
        self.assertEqual(seen, set(parts) - {'FiAA', 'FiAB'})


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _at(self, place, form):
        return struct.unpack_from(form, self.m_elf, place - 0xFFF80)

    def _compare(self, kind, number, script, lengths=None, hits=None,
                 other=lambda _frame: 0, **more):
        from fighter_oracle import compare
        hits = hits or {210: c_parry_hits, 44: c_grip_hits}.get(
            kind, c_shot_hits)
        shared = 0 if kind is None else bits(kind)
        seen = compare(
            self.m_elf, (number, 1), frames=len(script),
            lengths=lengths or c_long(),
            positions=((-12, 0, 0), (12, 0, 0)), hits=hits(), meets=near,
            script=(lambda index, frame: other(frame) if index else (
                script[frame])),
            blasts=shots, gauge=240, shared=shared, **more)
        self.assertIn(SPECIAL, seen)
        return seen

    def test_the_tables(self):
        for place, (kind, rank, commands) in enumerate(SHARED):
            row = self._at(0x49F720 + 44 * place, '<11I')
            self.assertEqual((row[0] - 137, row[2]), (kind % 200, rank))
            for command, at in zip(commands, row[3:]):
                way, flags, count = self._at(at, '<3H')
                self.assertEqual((way, flags, *self._at(
                    at + 6, '<%dH' % (count + 1))), command)
            words = self._at(0x47CBC0 + 0x7C * place, '<124b')
            for number, said in SHOUTS.get(kind, {}).items():
                self.assertEqual(words[4 * number:4 * number + 2], said)

    def test_the_table_of_own_moves(self):
        from fighter_oracle import CARD_ROWS, c_native_match
        moves = [c_moves(number, c_lengths()) for number in (1, 2)]
        ee = c_native_match(self.m_elf, moves, ((0, 0, 0), (9, 0, 0)),
                            flat_floor, None).m_ee
        for number, rows in CARD_MOVES.items():
            for place, (kind, rank, commands) in enumerate(rows):
                row = CARD_ROWS[number] + 44 * place
                self.assertEqual((ee.word(row) - 137, ee.word(row + 8)),
                                 (kind, rank))
                for index, command in enumerate(commands):
                    self.assertEqual(struct.unpack(
                        '<%dH' % (len(command) + 1), ee.read(ee.word(
                            row + 12 + 4 * index), 2 * len(command) + 2)),
                        (*command[:2], len(command) - 3, *command[2:]))

    def _own(self, number, kind, taps=False, **more):
        """Low and light, and heavy in the air; held, and let go."""
        place, commands = next(
            (place, row[2]) for place, row in enumerate(CARD_MOVES[number])
            if row[0] == kind)
        for heavy, leaps in ((0, False), (1, True)):
            row = commands[heavy % len(commands)]
            button = HEAVY if heavy else LIGHT
            if row[1] & 1 or row[-1] == 0x200:
                button = row[-1]
            script = ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
                [way & ~0x20 for way in row[2:-1]], button, after=0) + [
                    button | DOWN] * 30 + [button | UP] * 30 + [0] * 240
            if taps:
                script[-300:-180] = [button, 0, 0, 0] * 30
            with self.subTest(number=number, kind=kind, heavy=heavy):
                self._compare(None, number, script, own=1 << place, **more)

    def test_own_moves_that_others_have_too(self):
        for number, kind in (24, 84), (30, 17), (5, 104):
            self._own(number, kind)

    def test_more_own_moves_that_others_have_too(self):
        for number, kind in (22, 14), (28, 10):
            self._own(number, kind, hits=c_parry_hits if kind == 10 else None)

    def test_the_flurry_of_goku(self):
        self._own(1, 147)

    def test_the_ball_that_is_called_back(self):
        """The same move again calls it, but not while it still turns."""
        for number, heavy in (3, False), (3, True), (30, False), (30, True):
            place, row = next(
                (place, row[2][0]) for place, row in enumerate(
                    CARD_MOVES[number]) if row[0] == 69)
            move = enter([way & ~0x20 for way in row[2:-1]],
                         HEAVY if heavy else LIGHT, after=0)
            script = ([JUMP] * 3 + [0] * 14 if heavy else []) + move + (
                [0] * 60 + move + [0] * 8 + move + [0] * 120)
            with self.subTest(number=number, heavy=heavy):
                self._compare(None, number, script, own=1 << place)

    def test_the_solar_flare(self):
        self._own(4, 141)
        self._own(22, 141)

    def _flare(self, kind, taps, hovers=False):
        """Who is dazed comes to sooner by pressing buttons."""
        from fighter_oracle import compare
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[4]) if row[0] == 141)
        script = ([JUMP] * 3 + [0] * 14 if hovers else []) + enter(
            [way & ~0x20 for way in row[2:-1]], LIGHT, after=0) + [0] * 230

        def other(frame):
            if hovers:
                return JUMP * (frame < 3 or 17 <= frame < 19)
            return LIGHT * bool(taps and frame % taps == 0)
        self.assertIn(36, compare(
            self.m_elf, (4, 1), frames=len(script), lengths=c_long(),
            positions=((-6, 0, 0), (6, 0, 0)), hits=c_flare_hits(kind),
            script=lambda index, frame: other(frame) if index else (
                script[frame]), meets=near, blasts=shots, gauge=240,
            own=1 << place))

    def test_who_is_dazed(self):
        self._flare(10, 0)
        self._flare(10, 5)
        self._flare(11, 6)

    def test_who_is_dazed_in_the_air_or_flinches(self):
        self._flare(10, 0, True)
        self._flare(14, 0)
        self._flare(14, 0, True)

    def test_who_hits_him_finds_him_gone(self):
        """Low or in the air; blows soon, late, or none."""
        from fighter_oracle import compare
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[4]) if row[0] == 78)
        for leaps, waits in (
                (False, 0), (False, 18), (False, 30), (True, None)):
            before = ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
                [way & ~0x20 for way in row[2:-1]], row[-1], after=0)
            blows = [0] * 900 if waits is None else [0] * (
                len(before) + waits) + ([LIGHT] * 2 + [0] * 40) * 20
            script = before + [0] * 220
            with self.subTest(leaps=leaps, waits=waits):
                self.assertIn(SPECIAL, compare(
                    self.m_elf, (4, 1), frames=len(script), lengths=c_long(),
                    positions=((-4, 0, 0), (4, 0, 0)), hits=c_swoop_hits(),
                    script=lambda index, frame: (
                        blows if index else script)[frame],
                    meets=near, blasts=shots, gauge=240, own=1 << place))

    def _giant(self, number, taps, leaps=False, guards=False):
        """How often the button is pressed makes him larger."""
        from fighter_oracle import compare
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[number]) if row[0] == 137)
        script = ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
            [way & ~0x20 for way in row[2:-1]], row[-1], after=0) + (
                taps * 1000)[:520]
        return compare(
            self.m_elf, (number, 1), frames=len(script), lengths=c_longer(),
            positions=((-12, 0, 0), (12, 0, 0)), hits=c_grip_hits(),
            script=lambda index, frame: script[frame] if not index else (
                0x80 if guards else 0),
            meets=near, blasts=shots, gauge=240, own=1 << place)

    def test_the_giant_throws(self):
        self.assertIn(51, self._giant(3, [0]))

    def test_the_giant_breathes(self):
        self.assertIn(51, self._giant(3, [LIGHT, *[0] * 9]))

    def test_the_giant_breathes_three_times(self):
        self.assertIn(51, self._giant(30, [LIGHT, 0, HEAVY, 0], True))

    def test_nobody_grabs_who_blocks(self):
        self.assertNotIn(51, self._giant(3, [0], guards=True))

    def _caught(self, number, kind, leaps=False, then=()):
        """One that takes the opponent; both are as high. What was heard."""
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[number]) if row[0] == kind)
        ways = [way & ~0x20 for way in row[2:-1]]
        if row[0] == 3:                             # all the way round
            ways = [(1, 8, 2, 4)[step % 4] for step in range(len(ways))]
        up = [JUMP] * 3 + [0] * 14 if leaps else []
        script = up + enter(ways, row[-1] if row[1] & 1 else LIGHT) + [
            0] * 8 + list(then) + [0] * 270
        seen = self._compare(
            None, number, script, hits=c_grip_hits, own=1 << place,
            other=lambda frame: JUMP if leaps and frame < 3 else 0)
        self.assertIn(51, seen, (number, kind))

    def test_the_ball_that_catches(self):           # and is turned
        self._caught(9, 68, then=[0] * 24 + [DOWN] * 40 + [UP] * 30)
        self._caught(9, 68, True)

    def test_a_juggle_ends_harder(self):
        self._caught(22, 83)
        self._caught(22, 83, True, [
            0, 0, UP, UP, DOWN, DOWN, *[DOWN | LIGHT | HEAVY] * 2, 0, 0,
            0, 0] * 3)

    def test_a_blast_from_below(self):
        self._caught(12, 143)
        self._caught(12, 143, True)

    def test_who_is_missed_by_those(self):
        self._own(9, 68)
        self._own(22, 83)

    def test_the_winds_of_chi_chi(self):
        self._own(10, 73)
        self._own(10, 74)

    def test_a_wind_sees_the_fan_and_another(self):
        from blasts_oracle import compare_shot, waved
        burst = RECORDS[0x4AFF70]
        for eye in (None, (20.0, 12.0, -30.0)):
            for heavy, record in enumerate((0x4AE4E0, 0x4AE528)):
                for seed in range(2):
                    with self.subTest(eye=eye, heavy=heavy, seed=seed):
                        self.assertIn(GONE, compare_shot(
                            self.m_elf, c_lengths(), 0x3BC2F0, record, seed,
                            shot=c_gust, level=2, heavy=bool(heavy),
                            burst=burst, turn_at=waved(eye)))

    def test_the_shells_of_11(self):
        self._own(11, 79)
        self._own(11, 80)

    def test_a_shell_splits_at_a_word(self):
        from blasts_oracle import compare_shot, told
        for seed in range(2):
            self.assertTrue(compare_shot(
                self.m_elf, c_lengths(), 0x3D43B0, 0x4B10E0, 2 * seed,
                shot=c_splits, burst=RECORDS[0x4B1128],
                turn_at=told(0x3D53E0)) - {GONE})

    def test_three_more_supers(self):
        self._own(11, 142)
        self._own(28, 146)
        self._own(29, 152)

    def test_a_mine_lies_and_goes_off(self):
        from blasts_oracle import compare_shot
        for index in range(5):
            self.assertIn('ends', compare_shot(
                self.m_elf, c_lengths(), 0x3D46D0, 0x4B14B0, index,
                shot=c_strewn, index=index, burst=RECORDS[0x4B14F8],
                frames=400, alone=True))

    def _changed(self, kind, then, other=lambda _frame: 0):
        """23 is quick, or bears blows; what follows."""
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[23]) if row[0] == kind)
        begins = enter([way & ~0x20 for way in row[2:-1]], LIGHT) + [0] * 70
        return self._compare(None, 23, begins + (then or begins), other=other,
                             own=1 << place)

    def test_a_kick_that_bears_a_blow(self):
        from fighter_oracle import compare
        row = next(row for kind, rows in SPECIALS[30] for row in rows
                   if kind == 56)
        for start in (2, 6):
            script = enter([way & ~0x20 for way in row[2:-1]], LIGHT) + (
                [0] * 90)
            self.assertIn(SPECIAL, compare(
                self.m_elf, (30, 1), frames=len(script), lengths=c_long(),
                positions=((-5, 0, 0), (5, 0, 0)), hits=c_shot_hits(),
                meets=near, blasts=shots, script=lambda index, frame: (
                    LIGHT * (0 <= frame - start < 2) if index else (
                        script[frame]))))

    def test_23_is_quick(self):
        self._changed(148, [AHEAD] * 40 + [BACK] * 40 + [UP] * 30)
        self._changed(148, None)                    # not twice

    def test_23_bears_blows(self):
        def strikes(frame):
            return LIGHT if frame > 80 and frame % 24 < 2 else (
                BACK if frame > 60 else 0)
        self.assertNotIn(36, self._changed(149, [0] * 200, strikes))
        self.assertIn(36, self._changed(148, [0] * 200, strikes))
        self._changed(149, None)

    def test_two_moves_of_buu(self):
        self._own(26, 87)
        self._own(26, 88)

    def test_who_is_shut_in(self):
        self._flare(13, 0)
        self._flare(13, 3)
        self._flare(13, 0, True)

    def test_breaking_out_of_a_blow(self):
        from fighter_oracle import compare
        place = next(place for place, row in enumerate(CARD_MOVES[22]) if (
            row[0] == 144))
        turns = [way for way in (UP, AHEAD, DOWN, BACK) * 12 for _ in '12']
        script = [0] * 8 + [way | BOTH_TOGETHER * (frame % 8 < 2)
                            for frame, way in enumerate(turns)] + [0] * 150
        for gauge, begins in ((240, True), (230, False)):
            seen = compare(
                self.m_elf, (22, 1), frames=len(script), lengths=c_long(),
                positions=((-5, 0, 0), (5, 0, 0)), hits=c_shot_hits(),
                meets=near, blasts=shots, gauge=gauge, own=1 << place,
                script=lambda index, frame: (
                    LIGHT * (frame in (2, 3, 32, 33)) if index else (
                        script[frame])))
            self.assertEqual(SPECIAL in seen, begins)

    def test_a_pile_driver(self):
        self._caught(23, 150)
        self._caught(23, 150, True)

    def test_a_whirl(self):
        """Led by a direction, and with none."""
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[27]) if row[0] == 153)
        ways = [way & ~0x20 for way in row[2:-1]]
        for then in ([AHEAD] * 60 + [UP] * 60, [BACK | DOWN] * 60, []):
            seen = self._compare(None, 27, enter(ways, LIGHT) + (
                [0] * 30 + then + [0] * 260)[:300], own=1 << place)
            self.assertIn(SPECIAL, seen)

    def test_a_wheel(self):
        """Many presses let her rise, some keep it up, and none ends it."""
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[10]) if row[0] == 139)
        ways = [way & ~0x20 for way in row[2:-1]]
        for then in ([LIGHT, 0, HEAVY, 0] * 45, [
                LIGHT, 0, 0, 0, 0, 0, 0] * 25 + [0] * 5, [0] * 180):
            script = enter(ways, LIGHT) + [0] * 30 + [
                one | AHEAD for one in then] + [0] * 260
            seen = self._compare(None, 10, script[:400], own=1 << place)
            self.assertIn(SPECIAL, seen)

    def test_a_whip(self):
        self._own(9, 136)

    def test_how_a_whip_swings(self):
        """0x3CF100: how wide it is, how it bends and when it hurts."""
        ee, whip = c_break_oracle(self.m_elf), c_whip(
            *self._thrower(), RECORDS[0x4B0AB0], [None] * 16, 4, level=2)
        at, owner, cell, model = (ee.allocate(size) for size in (
            0x700, 0x2000, 16, 0x400))
        solid, nodes = [False], [ee.allocate(0x100) for _each in range(7)]
        for place, value in ((0x4F8, owner), (0x594, model), (0x5DC, cell)):
            ee.write_int(at + place, value, 4)
        for index, node in enumerate(nodes):
            ee.write_int(at + 0x5C0 + 4 * index, node, 4)
        ee.write_int(at, 0xF80000, 4)               # a class of nothing
        ee.m_stubs.update({0xF80100 + offset: lambda *_: 0
                           for offset in (0x40, 0x54)})
        for offset in (0x40, 0x54):
            ee.write_int(0xF80000 + offset, 0xF80100 + offset, 4)
        ee.write_float(at + 0x5F4, whip.BENDS)
        ee.write_float(at + 0x5F8, whip.BENDS)
        gone = []

        def turns(value):
            solid[0] = value
            return 0
        ee.m_stubs.update({
            0x1D07E0: lambda *_: self._one(ee), 0x3CF460: lambda *_: 0,
            0x3D0FD0: lambda *_: turns(True),
            0x3D1020: lambda *_: turns(False),
            0x3CF980: lambda *_: gone.append(True) or 0})
        ee.write_int(cell + 4, 1, 4)
        for frame in range(60):
            if frame == 7:
                whip.let_go(0.5)
                ee.write_float(cell, 0.5)
                ee.write_int(cell + 4, 0, 4)
            whip.step()
            ee.call(0x3CF100, at, at)
            self.assertEqual(bool(gone), whip.m_state == 'gone')
            if gone:
                break
            self.assertEqual(solid[0], whip.m_solid)
            for offset, mine in ((0x5E8, whip.m_wide), (0x5F8, whip.m_bend)):
                if whip.m_most is not None:
                    self.assertAlmostEqual(
                        ee.read_float(at + offset), mine, 4)
        self.assertEqual(frame, 7 + 8 + 15 + 14)

    def test_a_house(self):
        self._own(26, 151)

    def test_how_a_house_stands(self):
        """0x3D9220: how large and clear it is, and until when."""
        thrower, = self._thrower()
        thrower.m_flares, thrower.m_position = [], (0.0, 0.0, 0.0)
        thrower.reach = lambda *_: (0.0, 0.0, 0.0)
        thrower.sound_far = lambda *_: None
        ee, one = c_break_oracle(self.m_elf), c_house(
            thrower, RECORDS[0x4B0010], [None] * 16, 0, level=0)
        one.start((0.0, 0.0, 0.0))
        at, owner, model = (ee.allocate(size) for size in (
            0x700, 0x2000, 0x400))
        ee.write_int(at + 0x4F8, owner, 4)
        ee.write_int(at + 0x5D4, model, 4)
        ee.write_float(at + 0x534, one.LASTS)
        built, gone = [], []
        ee.m_stubs.update({
            0x1D07E0: lambda *_: self._one(ee), 0x20FA00: lambda *_: 0,
            0x19D620: lambda *_: 0, 0x1BE200: lambda *_: 0,
            0x3D94D0: lambda *_: built.append(1) or 0,
            0x3CF980: lambda *_: gone.append(1) or 0})
        for frame in range(1, 700):
            ee.call(0x3D9220, at, at)
            ee.write_float(at + 0x534, ee.read_float(at + 0x534) - 1)
            one.step()
            self.assertEqual(bool(gone), one.m_state == 'fades', frame)
            if gone:
                break
            self.assertEqual(bool(built), one.m_stands, frame)
            self.assertAlmostEqual(
                ee.read_float(at + 0x5EC), one.m_grown, 4)
            self.assertAlmostEqual(
                ee.read_float(at + 0x5F4), one.m_shown, 4)
        self.assertEqual(frame, one.LASTS + 1)

    @staticmethod
    def _one(ee):
        ee.m_floats[0] = 0x3F800000
        return 0

    @staticmethod
    def _thrower():
        one = SimpleNamespace(m_angle=0.0, m_state=54, m_moves=(
            SimpleNamespace(m_number=9)))
        one.m_other = one
        return (one,)

    def test_a_leap_and_a_dive(self):
        """From the floor and the air, with each button and with none."""
        for number, button, leap in (
                (12, LIGHT, 0), (12, HEAVY, 1), (12, 0, 1),
                (27, LIGHT, 1), (27, HEAVY, 0)):
            place, row = next((place, row[2][0]) for place, row in enumerate(
                CARD_MOVES[number]) if row[0] == 38)
            ways = [way & ~0x20 for way in row[2:-1]]
            script = ([JUMP] * 3 + [0] * 14) * leap + enter(
                ways, HEAVY if leap else LIGHT, after=0) + [0] * 4 + [
                    button, 0, 0, 0] * 12 + [0] * 200
            seen = self._compare(None, number, script[:260], own=1 << place)
            self.assertIn(SPECIAL, seen)

    def test_a_loaded_shot(self):
        self._own(12, 81)

    def test_a_lunge_and_a_feint(self):
        """Into a jump and a dash, but only at first."""
        self._own(24, 85)
        place, row = next((place, row[2][0]) for place, row in enumerate(
            CARD_MOVES[24]) if row[0] == 85)
        ways = [way & ~0x20 for way in row[2:-1]]
        for then, state in (([JUMP] * 4, 15), (
                [AHEAD] * 3 + [0] * 4 + [AHEAD] * 4, 18)):
            seen = self._compare(None, 24, enter(ways, LIGHT) + (
                [0] * 40 + then + [0] * 90), own=1 << place)
            self.assertIn(state, seen)

    def test_the_moves_of_gohan(self):
        self._own(5, 19)
        self._own(27, 19)
        self._own(5, 72)

    def test_he_sets_the_ball_off(self):
        self._own(5, 19, taps=True)

    def test_the_spiral(self):
        self._own(3, 70)

    def test_the_spirit_bomb(self):
        self._own(1, 133)

    def test_the_kiai_and_the_guided_wave(self):
        self._own(1, 63)
        self._own(1, 64)

    def test_the_big_bang_and_the_stalking_energy(self):
        self._own(2, 65)
        self._own(2, 66)
        self._own(4, 66)

    def test_the_last_flash(self):
        self._own(2, 145)
        self._own(2, 145, taps=True)

    def test_three_dashes(self):
        for number in (2, 22, 29):
            self._own(number, 135)

    def test_three_dashes_and_more_blows(self):
        for number in (2, 29):
            self._own(number, 135, taps=True)

    def test_how_those_fly(self):
        from blasts_oracle import compare_shot

        class c_here(c_fire):
            start = c_shot.start                # not ahead of anybody
        for control, record, kind in (
                (0x3C03D0, 0x4AECC0, dict(shot=c_guided, button=LIGHT)),
                (0x3C03D0, 0x4AED08, dict(
                    shot=c_guided, button=LIGHT, level=2)),
                (0x3C0A00, 0x4AED50, dict(
                    shot=c_big_bang, burst=RECORDS[0x4AED98])),
                (0x3A9140, 0x4AED98, dict(
                    shot=c_big_burst, level=2, pitch=0.0)),
                (0x3C0D60, 0x4AEF90, dict(shot=c_stalks)),
                (0x3C0D60, 0x4AF068, dict(
                    shot=c_stalks, heavy=True, level=2)),
                (0x3C2F80, 0x4AF698, dict(shot=c_shot)),
                (0x3AF6E0, 0x4AD320, dict(shot=c_outburst, lasts=48)),
                (0x3DB4B0, 0x4B1E80, dict(shot=c_ring)),
                (0x3DB4B0, 0x4B1EC8, dict(shot=c_ring, heavy=True)),
                (0x3A97F0, 0x4AC3C0, dict(
                    shot=c_sphere, power=0, pitch=0.0)),
                (0x3DD840, 0x4B21C0, dict(shot=c_lance)),
                (0x3D7000, 0x4B14F8, dict(
                    shot=c_tall_burst, level=2, pitch=0.0)),
                (0x3D43B0, 0x4B1050, dict(
                    shot=c_splits, burst=RECORDS[0x4B1098])),
                (0x3D4160, 0x4B1390, dict(
                    shot=c_shell, burst=RECORDS[0x4B13D8])),
                *((0x3D6BE0, 0x4B1098, dict(
                    shot=c_splinter, level=2, index=index,
                    course=(0.2, 1.1))) for index in range(4)),
                (0x3C4370, 0x4AFCE0, dict(shot=c_eye, level=2)),
                (0x3C67B0, 0x4AFF70, dict(
                    shot=c_twister, level=3, pitch=0.0)),
                (0x3AEA60, 0x4ACEF0, dict(shot=c_column)),
                (0x3AEA60, 0x4ACFC8, dict(shot=c_column, level=3)),
                (0x3BB0B0, 0x4AE2E8, dict(
                    shot=c_charged, power=110, burst=RECORDS[0x4ABEF0])),
                (0x3C3CF0, 0x4AF6F0, dict(
                    shot=c_bent, bend=0.0698, goal=(20.0, 14.0, -30.0))),
                (0x3A8520, 0x4AC2A0, dict(shot=c_kiai)),
                (0x3A8520, 0x4AC2E8, dict(shot=c_kiai, heavy=True)),
                (0x3DF4A0, 0x4B1F60, dict(shot=c_here, scale=0.7))):
            for seed in range(4):
                self.assertIn('flies', compare_shot(
                    self.m_elf, c_lengths(), control, record, seed, **kind))

    def test_how_a_called_ball_flies(self):
        from blasts_oracle import compare_shot

        def call(ee, place):
            ee.write_int(place + 4, ee.word(place + 4) | 1, 4)
        for record, eager in (0x4AF340, False), (0x4AF418, True):
            for turn in None, (12, (call,), ('call',)), (
                    70, (call,), ('call',)):
                for seed in range(4):
                    with self.subTest(record=record, turn=turn, seed=seed):
                        self.assertIn('flies', compare_shot(
                            self.m_elf, c_lengths(), 0x3C16B0, record, seed,
                            shot=c_called, eager=eager, heavy=eager,
                            turn_at=turn))

    def test_the_ball_of_the_spirit_bomb(self):
        """Held, thrown, and left alone when who holds it is hit."""
        from blasts_oracle import compare_shot

        class c_ball(c_spirit):
            def __init__(self, *arguments, **more):
                super().__init__(*arguments, records=(
                    RECORDS[0x4B05A8], RECORDS[0x4B05F0]), **more)
        for turn, frames in (
                (None, 220),
                ((60, (0x3CC2E0, 0x3CC3A0), ('aim', 'throw')), 220),
                ((60, (0x3CC470,), ('_leave',)), 400)):
            for seed in range(4):
                with self.subTest(turn=turn, seed=seed):
                    self.assertIn('flies', compare_shot(
                        self.m_elf, c_lengths(), 0x3CBCC0, 0x4B0560, seed,
                        shot=c_ball, level=2, index=1, turn_at=turn,
                        frames=frames))

    def test_the_balls_of_the_kiai(self):
        for row, (far, wide) in enumerate(c_kiai.BALLS):
            for place, numbers in (0x4AC1F0, far), (0x4AC230, wide):
                for one, two in zip(self._at(
                        place + 16 * row, '<4f'), numbers):
                    self.assertAlmostEqual(one, two, 5)
        for row, rings in enumerate(c_kiai.RINGS):
            for index, (ahead, size) in enumerate(rings):
                at = 96 * row + 12 * index
                self.assertAlmostEqual(self._at(
                    0x4AC130 + at, '<3f')[2], ahead, 4)
                for one, two in zip(self._at(0x4AC070 + at, '<3f'), size):
                    self.assertAlmostEqual(one, two, 4)

    def test_teleports(self):
        self._own(1, 86)
        self._own(22, 86)

    def _some(self, *kinds):
        """Each by somebody whose own move it is not."""
        numbers = sorted(FIGHTERS)
        for kind in kinds:
            number = numbers[kind * 7 % len(numbers)]
            with self.subTest(kind=kind, number=number):
                self._compare(kind, number, script_of(
                    kind, kind, kind % 2 == 0))

    def test_beams_and_blades(self):
        self._some(3, 8, 17, 31, 71)

    def test_flying_things(self):
        self._some(67, 22, 35, 82, 40)

    def test_blows(self):
        self._some(46, 49, 44, 53)

    def test_kicks_and_the_parry(self):
        self._some(57, 50, 210, 56)

    def test_fire_near_or_far(self):
        for number, which in ((9, 0), (2, 1)):
            with self.subTest(number=number, which=which):
                self._compare(90, number, script_of(90, which, which == 1))

    def test_the_fang_fist_in_time_or_not(self):
        for number, late in ((2, 0), (9, 2), (1, -6)):
            script = script_of(89)[:-200] + [0] * 220
            at = len(script) - 220
            for button, wait in ((LIGHT, 17), (LIGHT, 20), (LIGHT, 20),
                                 (HEAVY, 20)):
                script[at + wait + late:at + wait + late + 2] = [button] * 2
                at += 22 if button == LIGHT else 25
            with self.subTest(number=number, late=late):
                self._compare(89, number, script, c_longer())


if __name__ == '__main__':
    unittest.main()
