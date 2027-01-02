import math
import os
import random
import struct
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from arika.fight import native_fight_data as data
from arika.formats.audio import HEADER
from arika.formats.audio_import import encode_adpcm
from arika.fight.fight_screen import (
    LOST, WINNER, WON, YOU_LOSE, YOU_WIN, c_words)
from arika.fight.native_speech_data import LINES
from arika.fight.rounds import CHEER, FADE, c_rounds
from arika.fight.scene_script import (
    BEGIN, ELSE, END, END_IF, FLOAT, FUNCTION, IF, NUMBER, ONCE, RETURN, SIGN,
    STRING, UPDATE, VARIABLE, c_machine, c_program, scripts)
from arika.fight.scenes import (
    LASTS, LOSER, SAME, c_after_a_match, c_before_a_match, c_curve,
    c_glide, c_scene, c_scene_camera, c_veil, entrance_script, film_script,
    stage_script, title_script, winner_script)
from arika.fight.speech import BEGINS

ELF, DATA = (os.environ.get(name) for name in (
    'SDBZ_EU_BETA_ELF', 'SDBZ_EU_BETA_DATA'))
NUMBERS = tuple(LINES)
CAMERA = (60.0, 30.0, 5.0), (0.0, 10.0, 0.0), 3.0, 30.0
PEOPLE = (((-15.0, 6.0, 2.0), 1.3, (-14.5, 16.0, 2.2)),
          ((15.0, 8.0, -3.0), -1.9, (15.0, 17.0, -3.4)))
SECTIONS = (ONCE, BEGIN, UPDATE, END)


def f(number, *values):
    """A call as tokens."""
    out = [(FUNCTION, number), (SIGN, '(')]
    for index, value in enumerate(values):
        out += [(SIGN, ',')] * bool(index) + (
            value if isinstance(value, list) else [
                (STRING if isinstance(value, str) else NUMBER, value)])
    return out + [(SIGN, ')')]


def compiled(update=(), begin=(), end=(), once=(), variables=1):
    """A file with one script, written like those of the game."""
    listed = []
    for number in range(variables):
        listed += [(FUNCTION, FLOAT), (VARIABLE, number)]
    for section, body in zip(SECTIONS, (once, begin, update, end)):
        listed += [(FUNCTION, section), (SIGN, ':'), *body]
    out = b''
    for kind, value in listed:
        if kind == NUMBER:
            out += struct.pack('<Bf', kind, value)
        elif kind == STRING:
            out += struct.pack('<BI', kind, len(value)) + (
                value.encode() + b'\0')
        elif kind == FUNCTION and value in (IF, ELSE):
            out += struct.pack('<BI8x', kind, 8 << 16 | value)
        elif kind == SIGN:
            out += struct.pack('<BI', kind, int.from_bytes(
                value[::-1].encode() if len(value) == 1 or value == '==' else (
                    value.encode()), 'little'))
        else:
            out += struct.pack('<BI', kind, value)
    out = struct.pack('<7I', 0, variables, len(out), 0, 0, 0, 0) + out
    return struct.pack('<2I', 1, len(out)) + out


V = [(VARIABLE, 0)]
COUNT = V + [(SIGN, '=')] + V + [(SIGN, '+'), (NUMBER, 1.0)]


def lasting(frames):
    """Goes on until its variable is over a number of frames."""
    return COUNT + [(FUNCTION, IF), (SIGN, '(')] + V + [
        (SIGN, '<'), (NUMBER, float(frames)), (SIGN, ')'), (SIGN, '{'),
        (FUNCTION, RETURN), (SIGN, '}'), (FUNCTION, END_IF)]


def voice(frames):
    """A file of one line that takes so many frames."""
    count = int(48000 * frames / 60)
    body = bytes(encode_adpcm([index % 50 for index in range(count)], 4, 3))
    return struct.pack('<5I', 100, 1, len(body), 4096, 0).ljust(
        HEADER, b'\0') + body


class c_somebody:
    def __init__(self, number, place=(0.0, 0.0, 0.0), angle=0.0, head=None):
        self.m_moves = SimpleNamespace(m_number=number)
        self.m_position, self.m_angle = list(place), angle
        self.m_head, self.m_hidden = head or place, False
        self.m_action = SimpleNamespace(m_finished=False)
        self.m_played = []

    def play(self, slot, index=0, blend=0.0):
        self.m_played.append(slot)

    def halt(self):
        pass

    advance = drift = settle = halt


class c_script_tests(unittest.TestCase):
    def run_script(self, *body, calls=None, frames=1, **more):
        machine = c_machine(c_program(scripts(compiled(*body, **more))[0]),
                            calls or (lambda *_: 0.0))
        return machine, [machine.step() for _frame in range(frames)]

    def test_it_goes_on_while_it_returns(self):
        said = []
        machine, over = self.run_script(
            lasting(3), calls=lambda *what: said.append(what), frames=4,
            end=f(0x4B, 7))
        self.assertEqual(over, [False, False, True, True])
        self.assertEqual(said, [(0x4B, [7.0])])
        self.assertEqual(machine.m_values[0], 3)

    def test_sums(self):
        body = V + [(SIGN, '='), (NUMBER, 2.0), (SIGN, '+'), (NUMBER, 3.0),
                    (SIGN, '*'), (SIGN, '-'), (NUMBER, 4.0), (SIGN, '-'),
                    (SIGN, '('), (NUMBER, 1.0), (SIGN, '-'), (NUMBER, 5.0),
                    (SIGN, ')')]
        machine, _over = self.run_script(body)
        self.assertEqual(machine.m_values[0], -6)

    def test_else(self):
        for value in (0.0, 1.0):
            body = V + [(SIGN, '='), (NUMBER, value), (FUNCTION, IF),
                        (SIGN, '('), *V, (SIGN, '=='), (NUMBER, 0.0),
                        (SIGN, ')'), (SIGN, '{'), *V, (SIGN, '='),
                        (NUMBER, 5.0), (SIGN, '}'), (FUNCTION, ELSE),
                        (SIGN, '{'), *V, (SIGN, '='), (NUMBER, 6.0),
                        (SIGN, '}'), (FUNCTION, END_IF)]
            machine, _over = self.run_script(body)
            self.assertEqual(machine.m_values[0], 5 + value)

    def test_strings_and_nonsense(self):
        said = []
        self.run_script(f(0x47, 'M', 1.0), calls=lambda *a: said.append(a))
        self.assertEqual(said, [(0x47, ['M', 1.0])])
        for wrong in (b'\0' * 8, struct.pack('<2I', 1, 99) + b'ab'):
            with self.assertRaises(ValueError):
                scripts(wrong)
        with self.assertRaises(ValueError):
            c_program(b'\0' * 28 + b'\x09\0\0\0\0')


class c_camera_tests(unittest.TestCase):
    def test_a_way_in_equal_steps(self):
        for waits in (False, True):
            glide, seen = c_glide([0.0], waits), []
            glide.go([4.0], 4)
            for _frame in range(6):
                glide.step()
                seen.append(glide.m_values[0])
            self.assertEqual(seen, [0, 1, 2, 3, 4, 4] if waits else [
                1, 2, 3, 4, 4, 4])

    def test_a_curve_goes_through_its_points(self):
        points = [(0.0, 0.0), (4.0, 2.0), (8.0, -2.0), (9.0, 0.0)]
        curve = c_curve(points, (0, 10, 30, 40))
        for time, point in zip((-5, 10, 30, 99), points):
            for one, two in zip(curve.at(time), point):
                self.assertAlmostEqual(one, two)
        with self.assertRaises(ValueError):
            c_curve(points[:2], (0, 1))

    def test_beside_a_fighter(self):
        one = c_somebody(1, (10.0, 5.0, 0.0), math.pi / 2)
        script = scripts(compiled(
            [(FUNCTION, RETURN)], f(0x1B, '1PF', 1.0, 2.0, 3.0, 0.0)))[0]
        scene = c_scene(script, c_scene_camera(CAMERA), c_veil(), [one])
        scene.step()
        for value, wanted in zip(scene.m_camera.camera()[0], (13, 7, -1)):
            self.assertAlmostEqual(value, wanted)

    def test_beside_the_camera(self):
        """Along its own axes, which its roll tilts; more is further back."""
        for roll in (0.0, 90.0):
            camera = c_scene_camera(((0, 0, 40), (0, 0, 0), roll, 30.0))
            scene = c_scene(scripts(compiled(lasting(3)))[0], camera, c_veil())
            beside = scene._place('C')
            np.testing.assert_allclose(
                camera.place(beside, (0, 0, 10)), (0, 0, 50))
            np.testing.assert_allclose(camera.place(beside, (5, 0, 0)), (
                (0, 5, 40) if roll else (5, 0, 40)), atol=1e-9)

    def test_the_veil(self):
        veil = c_veil()
        veil.start(False, 4)
        seen = []
        while veil.busy():
            veil.step()
            seen.append(veil.m_value)
        self.assertEqual(seen, [0.75, 0.5, 0.25, 0.0])


class c_match_tests(unittest.TestCase):
    FILES = {stage_script(1): compiled(lasting(900)),
             entrance_script(1): compiled(lasting(50), f(0x3B, 'B', 'I', 5)),
             entrance_script(2): compiled(lasting(60), f(0x3B, 'B', 'I', 5))}

    def before(self, files=None):
        self.m_two = [c_somebody(1), c_somebody(2)]
        return c_before_a_match(
            self.FILES if files is None else files, 1, self.m_two, CAMERA)

    def test_all_in_their_order(self):
        before, seen = self.before(), Counter()
        for _frame in range(2000):
            seen[before.m_who] += 1
            self.assertEqual([one.m_hidden for one in self.m_two][:1],
                             [before.m_who is None])
            if before.step():
                break
        self.assertEqual([one.m_played for one in self.m_two],
                         [[101, 55, 101], [101, 101, 55]])
        self.assertEqual(seen[None], LASTS[1] + 1)
        self.assertLess(seen[0], seen[1])
        self.assertFalse(any(one.m_hidden for one in self.m_two))

    def test_a_button_leaves_one(self):
        before = self.before()
        for who, frames in ((None, 15), (0, 5), (1, 5)):
            for _frame in range(20):
                before.step()
            self.assertEqual(before.m_who, who)
            self.assertEqual(bool(before.letters()), who is None)
            before.step(True)
            self.assertFalse(before.letters())
            for _frame in range(frames):
                self.assertFalse(before.m_over)
                before.step()
        self.assertTrue(before.m_over)

    def test_without_files(self):
        self.assertTrue(self.before({}).m_over)

    def test_an_entrance_waits_until_all_is_said(self):
        """0x4A tells it; leaving early ends the voice too."""
        line, seen = 'ply/p01/voi/110', []
        files = {entrance_script(1): compiled(lasting(10) + [
            (FUNCTION, IF), (SIGN, '('), *f(0x4A, 'M'), (SIGN, '=='),
            (NUMBER, 0.0), (SIGN, ')'), (SIGN, '{'), (FUNCTION, RETURN),
            (SIGN, '}'), (FUNCTION, END_IF)]), line + '.ase': voice(100)}
        for says in ((None, None), (line, None)):
            two = [c_somebody(1), c_somebody(2)]
            before = c_before_a_match(files, 1, two, CAMERA, says=says)
            speech, begins = before.m_speech, []
            for frame in range(200):
                if before.step():
                    break
                if speech and speech.m_begins:
                    begins.append((frame, speech.m_begins))
            self.assertTrue(before.m_over)
            self.assertIsNone(before.m_speech)
            seen.append(frame)
        self.assertEqual(begins, [(BEGINS - 1, line)])
        self.assertLess(seen[0], 20)
        self.assertAlmostEqual(seen[1], BEGINS + 100, delta=2)
        self.assertFalse(speech.speaks())
        before = c_before_a_match(
            files, 1, [c_somebody(1), c_somebody(2)], CAMERA, says=says)
        speech = before.m_speech
        for frame in range(20):
            before.step(frame == 8)
        self.assertTrue(before.m_over)
        self.assertFalse(speech.speaks())

    def test_after_it(self):
        eye = f(0x1B, 'W', f(0x14, 0.0), f(0x14, 1.0), 0.0, 0.0)
        files = {name: compiled([(FUNCTION, RETURN)], eye) for name in (
            winner_script(1), winner_script(2), LOSER)}
        for shown, won, way, slot, flags in (
                (0, True, 0, 232, (0, 1)), (0, True, 1, 233, (1, 0)),
                (1, True, 1, 233, (1, 0)), (0, False, 0, 235, (0, 0))):
            two = [c_somebody(1), c_somebody(3)]
            files[winner_script(3)] = files[winner_script(1)]
            two[1].m_moves.m_number = 3
            after = c_after_a_match(files, two, shown, won, CAMERA, way=way)
            after.step()
            self.assertEqual(two[shown].m_played, [slot])
            self.assertEqual([one.m_hidden for one in two],
                             [shown == 1, shown == 0])
            self.assertEqual(after.camera()[0][:2], flags)

    def test_carried_away(self):
        one = c_somebody(3, (1.0, 2.0, 3.0), head=(1.0, 8.0, 3.0))
        script = scripts(compiled([(FUNCTION, RETURN)], f(
            0x27, '1P', '1P', 0.0, 54.0, 0.0, 60.0)))[0]
        scene = c_scene(script, c_scene_camera(CAMERA), c_veil(), [one],
                        head=lambda who: who.m_head)
        for _frame in range(80):
            scene.step()
        self.assertEqual(one.m_position, [1, 63, 3])

    def test_who_is_shown(self):
        for versus, winner, shown, words in (
                (True, 1, 1, 0), (False, 0, 0, WON), (False, 1, 0, LOST)):
            rounds = c_rounds(wins=1, scene=True, versus=versus)
            rounds.m_wins = [int(side == winner) for side in range(2)]
            rounds.go(FADE)
            rounds.m_fighters, rounds.m_words = (), c_words(WINNER)
            for _frame in range(15):
                self.assertEqual(rounds.m_phase, FADE)
                rounds.step(False)
            self.assertEqual((rounds.m_phase, rounds.shown()), (CHEER, shown))
            self.assertEqual((rounds.m_words.m_what, rounds.m_words.m_value),
                             (WINNER, words))
            self.assertEqual(rounds.dark(), 1)

    def test_words(self):
        for value, count in ((0, 6), (WON, 6), (LOST, 7)):
            self.assertEqual(len(c_words(WINNER, value).sprites()), count)

    def test_tables(self):
        self.assertEqual(NUMBERS, tuple(sorted(data.OWN_ACTIONS)))
        self.assertEqual(set(data.CHEERS), set(data.STARTS))
        self.assertEqual(len(LASTS), 13)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from arika.motion.actions import c_elf_reader
        cls.m_elf = Path(ELF).read_bytes()
        cls.m_reader = c_elf_reader(cls.m_elf)

    def test_tables(self):
        def read(address, form):
            return struct.unpack(form, self.m_reader.read(
                address, struct.calcsize(form)))
        self.assertEqual(read(0x4B2540, '<13h'), LASTS)
        for stage in data.STARTS:
            name = self.m_reader.read(
                read(0x4B2500 + 4 * stage, '<I')[0], 19)
            self.assertEqual(name.decode(), stage_script(stage))
            name = self.m_reader.read(
                read(0x4B2600 + 4 * stage, '<I')[0], 19)
            self.assertEqual(name.decode(), title_script(stage))
            place, = read(0x485EF0 + 8 * stage, '<I')
            wanted = [part for pair in data.CHEERS[stage] for part in pair]
            for one, two in zip(read(0x485DF0 + 16 * place, '<4f'), wanted):
                self.assertAlmostEqual(one, two, 4)
        for address, letters in ((0x4916F0, YOU_WIN), (0x491790, YOU_LOSE)):
            for index, corner in enumerate(letters):
                if corner:
                    self.assertEqual(read(address + 8 * index, '<4h'), (
                        *corner, 46, 46))

    def test_motions(self):
        """Everybody's, as some fighters have their own."""
        from fighter_oracle import ACTION_TABLE, read_own
        for number in NUMBERS:
            own = read_own(self.m_reader, number)
            ours = {**data.ACTIONS, **data.OWN_ACTIONS[number]}
            for slot in (51, 55, 57, 232, 233, 235, 736, 737):
                place = own.get(0x800 + 4 * slot) or struct.unpack(
                    '<I', self.m_reader.read(ACTION_TABLE + 4 * slot, 4))[0]
                for index, one in enumerate(ours[slot]):
                    motion, part, speed, start, end, flags = struct.unpack(
                        '<HHfffI', self.m_reader.read(place + 20 * index, 20))
                    # Fighter 4 has a flag more; what it does is not known.
                    self.assertEqual(
                        (motion, part, start, end, flags & ~0x400000, speed),
                        (*one[:5], 1.0), (number, slot, index))


@unittest.skipUnless(ELF and DATA, 'needs the game files')
class c_original_scene_tests(unittest.TestCase):
    """The game's own scripts, with its interpreter and camera beside us."""

    @classmethod
    def setUpClass(cls):
        from arika.formats.dat import Archive
        cls.m_elf, folder = Path(ELF).read_bytes(), Path(DATA)
        cls.m_archive = Archive(
            str(folder / 'INFO.DAT'), str(folder / 'GAME.DAT'))
        cls.m_entries = {one.name: one for one in cls.m_archive.entries}

    def read(self, name):
        entry = self.m_entries[name]
        with open(Path(DATA) / 'GAME.DAT', 'rb') as file:
            file.seek(entry.offset)
            return file.read(entry.size)

    def compare(self, name, mine=0, flags=(), frames=600, which=0):
        from scenes_oracle import c_native_scene
        script, age, veil = scripts(self.read(name))[which], [0], c_veil()
        two = [c_somebody(1, *one) for one in PEOPLE]
        ours = c_scene(script, c_scene_camera(CAMERA), veil, two, mine,
                       lambda fighter: fighter.m_head, flags)
        theirs = c_native_scene(
            self.m_elf, script, PEOPLE, mine, CAMERA,
            lambda _who: age[0] > 90, veil.busy, flags)
        hidden = [False, False]
        # What the fighters do is not theirs to know: they stay in place.
        ours._carried, luck = lambda: None, random.randrange
        random.randrange = lambda _count: 0
        self.addCleanup(setattr, random, 'randrange', luck)
        for age[0] in range(frames):
            for one in two:
                one.m_action.m_finished = age[0] > 90
            over = theirs.step()
            start = []
            veil.start, begin = lambda covers, count: (
                start.append((1 + covers, int(count))),
                begin(covers, count)), type(veil).start.__get__(veil)
            self.assertEqual(ours.step(), over, (name, age[0]))
            del veil.start
            veil.step()
            self.assertEqual(start, [
                what[1:] for what in theirs.m_log if what[0] == 'fade'])
            for what in theirs.m_log:
                if what[0] == 'hide':
                    hidden[what[1]] = bool(what[3])
            self.assertEqual([one.m_hidden for one in two], hidden)
            eye, target, roll, view = ours.m_camera.steady()
            for one, two_ in zip(theirs.camera(), (
                    *eye, *target, roll, view)):
                self.assertAlmostEqual(one, two_, delta=0.02, msg=(
                    name, age[0]))
            if over:
                break
        return age[0]

    def test_behind_the_ranking_in_some(self):
        """As long as the ranking is there."""
        for stage in (1, 3, 5, 7):
            self.compare(title_script(stage), frames=1000)

    def test_behind_the_ranking_in_the_others(self):
        for stage in (2, 4, 6, 12):
            self.compare(title_script(stage), frames=1000)

    def test_stages_1(self):
        for stage in (1, 4, 7):
            self.assertEqual(self.compare(stage_script(stage)), LASTS[stage])

    def test_stages_2(self):
        for stage in (2, 5, 10):
            self.assertEqual(self.compare(stage_script(stage)), LASTS[stage])

    def test_stages_3(self):
        for stage in (3, 6, 12):
            self.assertEqual(self.compare(stage_script(stage)), LASTS[stage])

    def test_entrances(self):
        for index, number in enumerate(NUMBERS):
            self.assertGreater(
                self.compare(entrance_script(number), index % 2), 90)

    def winners(self, numbers):
        for number in numbers:
            for flags in ((0,), (1,)):
                self.compare(
                    winner_script(number), number % 2, flags, 280)

    def test_winners_1(self):
        self.winners(NUMBERS[::3])

    def test_winners_2(self):
        self.winners(NUMBERS[1::3])

    def test_winners_3(self):
        self.winners(NUMBERS[2::3])

    def test_losers(self):
        self.compare(LOSER, 0, (), 280)
        self.compare(winner_script(28), 0, (2,), 280)

    def films(self, numbers):
        """Those of a super, for either side of the picture."""
        for number in numbers:
            for which in (0, 1):
                with self.subTest(number=number, which=which):
                    self.assertLess(self.compare(
                        film_script(number), which, which=which), 50)

    def test_the_match_takes_the_camera_back(self):
        from fighter_oracle import compare_hand_over
        from test_fighter import c_lengths
        for apart in (24, 90):
            for side in (1, -1):
                compare_hand_over(self.m_elf, c_lengths(), apart, (
                    (26.4 * side - apart / 2, 9.4, 29.8 * side),
                    (4.9 - apart / 2, 11.9, -0.3 * side), 0.0, 30.0))

    def throws(self, numbers):
        """Both throws, from both sides; the giant has seven more."""
        for number in numbers:
            for which in range(2, 13 if number in (3, 30) else 6):
                with self.subTest(number=number, which=which):
                    self.assertGreater(self.compare(
                        film_script(number), which % 2, which=which), 60)

    def test_throws_1(self):
        self.throws(NUMBERS[::3])

    def test_throws_2(self):
        self.throws(NUMBERS[1::3])

    def test_throws_3(self):
        self.throws(NUMBERS[2::3])

    def test_supers_1(self):
        self.films(NUMBERS[::2])

    def test_supers_2(self):
        self.films(NUMBERS[1::2])

    def test_same_scripts(self):
        self.assertEqual(set(SAME) & {1, 2, 3, 4, 5, 6, 7, 10, 12}, set())
