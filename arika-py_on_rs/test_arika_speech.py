"""What fighters say to each other, and when it is heard."""
import os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import unittest

import arika_fight_sound as sound
from arika_native_speech_data import LINES
from arika_speech import (
    ARRIVES, BEGINS, HAS_LOST, HAS_WON, c_speech, lasts, line_file, pick)
from test_arika_scenes import voice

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
        self.assertEqual({key[0] for key in found}, {'110', '112'})
        self.assertEqual({key[1:3] for key in found}, {
            ('116', 0), ('118', 0), ('119', 1)})
        self.assertEqual(pick(28, 27)[1], 2)        # a cheer of its own
        self.assertEqual(pick(1, 22, lambda: 1.0)[0][HAS_WON], '115')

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
            m_rounds=SimpleNamespace(m_words=words), speech=lambda: speech)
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
            return names[0], (names[1], ee.word(place + 0x10)), names[2]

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
    def test_every_line_is_in_the_archive(self):
        from arika_dat import Archive
        names = {one.name for one in Archive(*(
            str(Path(DATA) / name) for name in (
                'INFO.DAT', 'GAME.DAT'))).entries}
        for number, groups in LINES.items():
            for _others, arrives, wins, loses in groups:
                for line in (*arrives, *(line for line, _way in wins), *loses):
                    self.assertIn(line_file(number, line) + '.ase', names)


if __name__ == '__main__':
    unittest.main()
