"""How Cell arrives and how the game ends, beside the original code."""
import math
import os
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

from arika_last_fight import (
    BACKWARD, CELL, ENDING, ENTER, c_cell_arrives, c_ending, c_film, c_finale,
    turned_by)
from arika_native_last_data import FILMS, SPEEDS, TARGETS, WAYS
from test_arika_scenes import voice

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
FILES = {ENTER + '.ase': voice(100), ENDING + '.ase': voice(100)}


class c_actor:
    """Remembers what it is told to play."""

    def __init__(self, number):
        self.m_moves = SimpleNamespace(m_number=number)
        self.m_position, self.m_angle = [0.0, 0.0, 0.0], 0.0
        self.m_turn, self.m_hidden, self.m_plays = None, False, []
        self.m_action = SimpleNamespace(m_state={'sample_time': 0.0})

    def play(self, slot, index=0, blend=0.0):
        self.m_plays.append((slot, index, blend))

    def advance(self):
        self.m_action.m_state['sample_time'] += 1 / 60


def scene(kind, number=1):
    fighters = c_actor(number), c_actor(CELL)
    return kind(FILES, fighters), fighters


class c_scene_tests(unittest.TestCase):
    def test_the_arrival(self):
        arrives, (one, cell) = scene(c_cell_arrives)
        shots, frames, spoke = set(), 0, 0
        while not arrives.step():
            frames += 1
            shots.update(map(id, arrives.m_blasts))
            spoke += arrives.m_speech.speaks()
            self.assertEqual(len(arrives.camera()), 4)
        self.assertGreaterEqual(len(shots), len(SPEEDS) - 1)
        self.assertAlmostEqual(spoke, 100, delta=2)
        self.assertFalse(one.m_hidden or cell.m_hidden)
        self.assertEqual(cell.m_position, [0.0, 25.0, 0.0])
        self.assertEqual(one.m_position, [0.0, 25.0, -50.0])
        self.assertAlmostEqual(frames, 60 + 60 + 120 + 90 + 150, delta=12)

    def test_a_button_ends_the_arrival(self):
        arrives, _fighters = scene(c_cell_arrives)
        for _frame in range(20):
            self.assertFalse(arrives.step())
        self.assertTrue(arrives.step(True))
        self.assertFalse(arrives.m_speech.speaks())

    def test_the_ending_and_the_credits(self):
        fighters = c_actor(1), c_actor(CELL)
        finale, whites = c_finale(FILES, fighters), set()
        for frame in range(20000):
            if finale.step():
                break
            if finale.m_credits is None and finale.dark() == 1.0:
                whites.add(finale.white())
            finale.camera()
        self.assertGreater(frame, 7000)
        self.assertEqual(whites, {False, True})
        self.assertTrue(all(one.m_hidden for one in fighters))
        self.assertEqual(finale.dark(), 1.0)
        self.assertFalse(finale.white())

    def test_a_button_ends_the_finale_anywhere(self):
        for start in (100, 1700):
            finale = c_finale(FILES, (c_actor(1), c_actor(CELL)))
            for frame in range(start + 100):
                if finale.step(frame == start):
                    break
            self.assertAlmostEqual(frame, start + 15, delta=1)
            self.assertEqual(finale.dark(), 1.0)

    def test_chi_chi_has_a_motion_of_her_own(self):
        for number, slots in ((1, [51, 737, 121, 121]), (10, [51, 737, 401])):
            ending, (one, _cell) = scene(c_ending, number)
            while not ending.step():
                pass
            self.assertEqual([play[0] for play in one.m_plays], slots)

    def test_a_turn(self):
        for wanted, ours in zip(BACKWARD, turned_by((0.0, 180.0, 0.0))):
            self.assertAlmostEqual(wanted, ours)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_last_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _ee(self):
        from scenes_oracle import bits, number
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(self.m_elf)

        def give(function):
            def stub(*_):
                ee.m_floats[0] = bits(function(number(ee.m_floats[12])))
                return 0
            return stub
        ee.m_stubs[0x185C78] = give(math.sin)
        ee.m_stubs[0x1859D8] = give(math.cos)
        return ee

    def test_the_data(self):
        ee = self._ee()

        def keys(at, count):
            out = []
            while True:
                row = struct.unpack('<i%df' % count, ee.read(
                    at, 4 + 4 * count))
                if row[0] == -100:
                    return out
                out.append(row)
                at += len(row) * 4

        def same(ours, at, count):
            theirs = keys(at, count) if at else []
            self.assertEqual(len(ours), len(theirs))
            for one, two in zip(ours, theirs):
                for a, b in zip(one, two):
                    self.assertAlmostEqual(a, b, 3)
        for place, (length, *tracks) in FILMS.items():
            self.assertEqual(ee.word(place), length)
            for index, track in enumerate(tracks):
                same(track, ee.word(place + 4 + 4 * index), (3, 3, 1, 1)[
                    index])
        for place, way in WAYS.items():
            same(way, place, 3)
        for index, (target, speed) in enumerate(zip(TARGETS, SPEEDS)):
            theirs = struct.unpack('<3f', ee.read(0x48CB70 + 16 * index, 12))
            for one, two in zip((*target, speed), (*theirs, *struct.unpack(
                    '<f', ee.read(0x48CC10 + 4 * index, 4)))):
                self.assertAlmostEqual(one, two, 2)

    def test_the_films(self):
        """0x1C6210, a frame here and there and in its order."""
        ee = self._ee()
        films = {ee.word(ee.word(at + 4)): at for at in (
            *range(0x4F8B70, 0x4F8C10, 16), 0x4FC818)}
        self.assertEqual(set(films), set(FILMS))
        for place, at in films.items():
            camera, out = ee.allocate(0x500), ee.allocate(0x400)
            ee.call(0x1C61D0, camera, at)
            ee.call(0x1C6180, camera)
            film = c_film(place, 34.5)
            for frame in range(0, film.m_lasts, max(1, film.m_lasts // 40)):
                ee.write_int(camera + 0x410, frame, 4)
                ee.call(0x1C6210, camera, out)
                eye, target, roll, view = film.at(frame)
                theirs = struct.unpack('<8f', ee.read(out + 0x150, 32))
                for one, two in zip((*eye, 0, *target), theirs[:7]):
                    self.assertAlmostEqual(one, two, delta=0.02, msg=(
                        hex(place), frame))
                lean, = struct.unpack('<f', ee.read(out + 0x1A4, 4))
                self.assertAlmostEqual(math.radians(roll), lean, 3)
                if film.m_view is not None:
                    wide, = struct.unpack('<f', ee.read(out + 0x1C8, 4))
                    self.assertAlmostEqual(math.radians(view), wide, 4)

    def _beside(self, kind, functions, number=1):
        """Both side by side: all that a frame of the scene does."""
        from last_fight_oracle import c_native_last
        ours, fighters = scene(kind, number)
        before = []                     # was it busy when a fade began?
        native = c_native_last(self.m_elf, functions, number, busy=lambda: (
            before[0] if before else ours.m_veil.busy()))
        native.begin()
        for frame in range(3000):
            for fighter in fighters:
                fighter.m_plays.clear()
            before.clear()
            veil, fades = ours.m_veil, []
            start = veil.start
            veil.start = lambda covers, frames: (
                before.append(veil.busy()),
                fades.append((2 if covers else 1, frames)),
                start(covers, frames))
            over = ours.step()
            del veil.start
            # The game looks at how long the motion runs already.
            ee = native.m_ee
            ee.write_int(ee.word(native.m_people[1] + 0x7B8) + 152, int(
                fighters[1].m_action.m_state['sample_time'] * 60), 4)
            log = native.step()
            theirs = {what: [rest for name, *rest in log if name == what]
                      for what in ('play', 'sound', 'says', 'lips', 'fade')}
            if over:
                break
            self.assertEqual(theirs['play'], [
                [who, slot, index, blend] for who in (1, 0)
                for slot, index, blend in fighters[who].m_plays], frame)
            self.assertEqual(theirs['sound'], [
                list(sound) for sound in ours.m_sounds], frame)
            said = [ours.m_speech.m_line] if ours.m_speech.m_begins else []
            self.assertEqual([one for one, in theirs['says']], said, frame)
            self.assertEqual([lips for _who, lips in theirs['lips']], [
                ours.m_lips] if ours.m_lips is not None else [], frame)
            if [2, 0] not in theirs['fade']:
                self.assertEqual(theirs['fade'], [
                    list(fade) for fade in fades], frame)
            nodes = native.nodes()
            for mesh in ours.m_meshes:
                if mesh.m_name not in ('KkBA', 'e00092'):
                    shown, place, _turn, size = nodes[mesh.m_name]
                    self.assertEqual(shown, mesh.m_shown, (
                        frame, mesh.m_name))
                    if shown:
                        self._near((*place, *size), (
                            *mesh.m_place, *mesh.m_size), (
                                frame, mesh.m_name))
            for name in ('KkBA', 'e00092'):
                shown = [one.m_shown for one in ours.m_meshes
                         if one.m_name == name]
                self.assertEqual(sum(shown), sum(
                    now for other, (now, *_rest) in nodes.items()
                    if other.split('.')[0] == name), (frame, name))
            for what, who, *place in log:
                if what == 'place':
                    self._near(place, fighters[who].m_position, (frame, who))
        return ours, frame

    def _near(self, theirs, ours, where):
        for one, two in zip(theirs, ours):
            self.assertAlmostEqual(one, two, delta=0.02, msg=where)

    def test_the_arrival_beside_the_original(self):
        from last_fight_oracle import ARRIVES
        self.assertGreater(self._beside(c_cell_arrives, ARRIVES)[1], 480)

    def test_the_ending_beside_the_original(self):
        from last_fight_oracle import ENDS
        self.assertGreater(self._beside(c_ending, ENDS)[1], 1400)


if __name__ == '__main__':
    unittest.main()
