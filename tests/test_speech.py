"""What fighters say to each other, and when it is heard."""
import os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import unittest

from arika.fight import fight_sound as sound
from arika.fight.native_speech_data import LINES
from arika.fight.speech import (
    ANGRY, ARRIVES, BEGINS, HAS_LOST, HAS_WON, HURTS, RESTS, c_face, c_speech,
    face_programs, lasts, line_file, pick)
from test_scenes import voice

ELF, DATA = (os.environ.get(name) for name in (
    'SDBZ_EU_BETA_ELF', 'SDBZ_EU_BETA_DATA'))
NUMBERS = tuple(LINES)


class c_line_tests(unittest.TestCase):
    def test_everybody_has_something_to_say_to_everybody(self):
        for number, groups in LINES.items():
            others = [other for group in groups for other in group[0]]
            self.assertEqual(sorted(others), sorted(NUMBERS), number)
            for _others, *lines in groups:
                self.assertEqual(len(lines), 3)
                self.assertTrue(all(lines))

    def test_luck_picks_each_of_them(self):
        found = Counter()
        for luck in range(100):
            lines, way = pick(1, 2, lambda luck=luck: luck / 100)
            found[lines[ARRIVES], lines[HAS_WON], way, lines[HAS_LOST]] += 1
        self.assertEqual({key[0] for key in found}, {
            ('110', 0), ('112', 2)})
        self.assertEqual({key[1:3] for key in found}, {
            (('116', 1), 0), (('118', 3), 0), (('119', 4), 1)})
        self.assertEqual(pick(28, 27)[1], 2)        # a cheer of its own
        self.assertEqual(pick(1, 22, lambda: 1.0)[0][HAS_WON], ('115', 0))

    def test_a_speech_begins_and_ends(self):
        files = {'a.ase': voice(30)}
        self.assertAlmostEqual(lasts(files, 'a'), 30, delta=1)
        speech, said, speaks = c_speech(files, 'a'), [], []
        for frame in range(1, 60):
            speech.step()
            if speech.m_begins:
                said.append((frame, speech.m_begins))
            if speech.speaks():
                speaks.append(frame)
        self.assertEqual(said, [(BEGINS, 'a')])
        self.assertEqual((speaks[0], len(speaks)), (BEGINS, speech.m_lasts))
        nothing = c_speech({}, 'a')
        for _frame in range(9):
            nothing.step()
            self.assertIsNone(nothing.m_begins)
            self.assertFalse(nothing.speaks())

    def test_lips_move_with_a_line_and_rest_after_it(self):
        records = [dict(time=0.3 * index, expression=index % 5, behavior=4,
                        flags=0x1000 * (index == 4)) for index in range(5)]
        face, still = c_face([[], [records]], 3), c_face(None, 3)
        for one in (face, still):
            one.m_player.m_blink = False
            one.talk(ARRIVES, 0)                    # no such program
            one.step()
            self.assertEqual(one.m_shows['blend'], 0.0)
            one.talk(HAS_WON, 0)
        moves = []
        for _frame in range(120):
            face.step()
            still.step()
            moves.append(face.m_shows['blend'])
            self.assertEqual(still.m_shows['blend'], 0.0)
        self.assertGreater(max(moves), 0.5)
        self.assertGreater(len(set(moves)), 10)
        self.assertEqual(set(moves[90:]), {0.0})

    def test_one_is_hurt_or_angry_until_one_rests(self):
        face = c_face(None, 3)
        face.m_player.m_blink = False
        for made, pair, blend in (
                ((HURTS, 0.0, -1.0, 0.0), 3, 1.0),
                ((ANGRY, 0.0, -1.0, 0.0), 2, 1.0),
                ((RESTS, 0.0, -1.0, 0.0), 0, 0.0)):
            face.make([made])
            for _frame in range(5):
                face.step()
            self.assertEqual((face.m_shows['pair_index'],
                              face.m_shows['blend']), (pair, blend))
        face.make([], super_form=True)
        face.step()
        self.assertTrue(face.m_shows['super_form'])

    def test_the_mixer_hears_it_and_its_end(self):
        heard = []
        out = SimpleNamespace(
            start=lambda: True, say=lambda name: heard.append(name),
            hush=lambda: heard.append('hush'), music=lambda _name: None,
            play=lambda _sounds: None)
        player, speech = sound.c_fight_sound(out), c_speech(
            {'a.ase': voice(30)}, 'a')
        words = SimpleNamespace(m_what=None, m_age=0, m_value=0)
        fight = SimpleNamespace(
            m_fighters=(), m_before=True, m_after=None, m_run=None,
            m_asks=None, m_clicks=[],
            m_rounds=SimpleNamespace(m_words=words),
            landed=lambda: (), speech=lambda: speech)
        for _frame in range(10):
            speech.step()
            player.step(fight, None)
        fight.speech = lambda: None
        for _frame in range(3):
            player.step(fight, None)
        self.assertEqual(heard, ['a', 'hush'])


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_line_tests(unittest.TestCase):
    def _compare(self, numbers):
        """0x1F5870 for every opponent and each draw it makes."""
        from stage_break_oracle import c_break_oracle
        ee, draws, asked = c_break_oracle(Path(ELF).read_bytes()), [], []

        def draw(*_):
            asked.append(1)
            return (draws.pop(0) if draws else 0) << 5
        ee.m_stubs[0x190450] = draw
        place = ee.allocate(64)

        def run(number, other, *luck):
            ee.write(place, bytes(64))
            ee.write_int(place, number, 4)
            ee.write_int(place + 8, other, 4)
            draws[:], asked[:] = luck, []
            ee.call(0x1F5870, place)
            names = [ee.read(ee.word(place + at), 5).split(b'\0')[0].decode()
                     for at in (0x14, 0x1C, 0x24)]
            lips = [ee.word(place + at) for at in (0x18, 0x20, 0x28)]
            return (names[0], lips[0]), (
                names[1], lips[1], ee.word(place + 0x10)), (names[2], lips[2])

        for number in numbers:
            for others, *lines in LINES[number]:
                for other in others:
                    run(number, other)
                    counts = [Counter() for _kind in range(3)]
                    turns = len(asked)
                    for turn in range(max(1, turns)):
                        each = [Counter() for _kind in range(3)]
                        for luck in range(60):
                            for kind, what in enumerate(run(
                                    number, other, *[0] * turn, luck)):
                                each[kind][what] += 1
                        for kind in range(3):
                            if len(each[kind]) >= len(counts[kind]):
                                counts[kind] = each[kind]
                    for kind, ours in enumerate(lines):
                        self.assertEqual(counts[kind], Counter({
                            what: count * 60 // len(ours) for what, count in (
                                Counter(ours).items())}), (number, other))

    def test_the_first_nine(self):
        self._compare(NUMBERS[:9])

    def test_the_last_nine(self):
        self._compare(NUMBERS[9:])

    @unittest.skipUnless(DATA, 'needs SDBZ_EU_BETA_DATA')
    def test_every_line_has_its_lips(self):
        from test_fight import read_files
        files = {number: 'ply/p%02d/p%02d.ani' % (number, number)
                 for number in NUMBERS}
        data = read_files(files.values())
        for number, groups in LINES.items():
            programs = face_programs(data[files[number]])
            for _others, *kinds in groups:
                for kind, lines in enumerate(kinds):
                    for _line, lips, *_way in lines:
                        self.assertTrue(programs[kind][lips])

    @unittest.skipUnless(DATA, 'needs SDBZ_EU_BETA_DATA')
    def test_every_line_is_in_the_archive(self):
        from arika.formats.dat import Archive
        names = {one.name for one in Archive(*(
            str(Path(DATA) / name) for name in (
                'INFO.DAT', 'GAME.DAT'))).entries}
        for number, groups in LINES.items():
            for _others, arrives, wins, loses in groups:
                for line, *_lips in (*arrives, *wins, *loses):
                    self.assertIn(line_file(number, line) + '.ase', names)


if __name__ == '__main__':
    unittest.main()
