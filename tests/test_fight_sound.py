"""Sounds and flashes of a match: who makes them, how loud, and when."""
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest

import numpy as np

from arika.fight import fight_flashes as flash
from arika.fight import fight_sound as sound
from arika.fight import native_sound_data as data
from arika.fight.effects import ADDS
from arika.fight.fight_screen import (
    DRAW, FINAL, KNOCKOUT, LOST, PERFECT, ROUND, TIME_UP, WINNER, WON,
    c_words)
from arika.fight.fighter import GUARD, HEAVY, LIGHT
from arika.menu.menu_sound import c_menu_mixer
from test_effects import effect, emitter
from test_homing import pair, play
from test_menu_sound import ase
from test_throws import pair as thrower, play as throw

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
CAMERA = (0.0, 0.0, 200.0), (0.0, 0.0, 0.0), 0.0, 40.0


class c_heard:
    """Stands for the sound of the menus."""

    def __init__(self):
        self.m_all, self.m_said, self.m_music, self.m_quiet = [], [], [], 0

    def start(self):
        return True

    def play_at(self, *what):
        self.m_all.append(what)

    def play(self, sounds):
        self.m_said.extend(sounds)

    def music(self, name):
        self.m_music.append(name)

    def silence(self):
        self.m_quiet += 1


def a_fight(fighters, words=None, stage=3):
    return SimpleNamespace(
        m_fighters=fighters, m_stage=stage, m_before=None, m_after=None,
        speech=lambda: None, landed=lambda: (), m_run=None, m_asks=None,
        m_finale=None, m_clicks=[],
        m_rounds=SimpleNamespace(m_words=words or c_words(ROUND)))


class c_sound_tests(unittest.TestCase):
    def test_what_lands_is_heard_from_near(self):
        from arika.fight.fight_sound import beside, loudness
        camera = (0.0, 10.0, 100.0), (0.0, 10.0, 0.0), 0.0, 30.0
        for far, volume in ((0, 1), (50, 1), (75, 0.5), (100, 0), (200, 0)):
            self.assertAlmostEqual(
                loudness(camera, (float(far), 10.0, 0.0), 100.0), volume)
        self.assertEqual(beside(camera, (50.0, 10.0, 0.0)), 0)
        self.assertAlmostEqual(beside(camera, (105.0, 10.0, 0.0)), 0.5)
        self.assertAlmostEqual(beside(camera, (-200.0, 10.0, 0.0)), -1)

    def _hear(self, fighters, buttons, others=()):
        out = []
        for frame, held in enumerate(buttons):
            play(fighters, [held], others[frame:frame + 1])
            out.append([list(fighter.m_heard) for fighter in fighters])
        return out

    def test_a_blow_whistles_then_hits_and_hurts(self):
        fighters = pair((2, 1), 14.0)
        heard = self._hear(fighters, [LIGHT] + [0] * 20)
        whistle = next(frame for frame, (one, _two) in enumerate(heard)
                       if (data.COMMON, 14) in one)
        hits = [frame for frame, (_one, two) in enumerate(heard) if two]
        self.assertEqual(hits[0] - whistle, data.WHISTLE_BEFORE)
        self.assertEqual(sorted(heard[hits[0]][1]), [
            (data.COMMON, 15), (data.CRY, data.HURT)])

    def test_a_guard_sounds_and_flashes_otherwise(self):
        fighters = pair((2, 1), 14.0)
        for frame in range(20):
            play(fighters, [LIGHT if frame == 6 else 0], [GUARD])
            if fighters[1].m_heard:
                break
        self.assertEqual(fighters[1].m_heard, [(data.COMMON, 20)])
        (what, kind, _group, _place, size, _turn), = fighters[1].m_sparks
        self.assertEqual((what, kind), (data.SPARK, flash.GUARDED))
        self.assertTrue(1.0 <= size <= 1.5)

    def test_what_one_does_to_the_other_is_not_forgotten(self):
        """The first of the two moves first, also when it throws."""
        fighters = thrower((22, 1))
        seen = []
        for held in [LIGHT | HEAVY] * 2 + [0] * 200:
            throw(fighters, [held])
            seen += fighters[1].m_heard
            if (data.COMMON, 33) in seen:
                self.assertIn('hurt', [
                    what for what, *_rest in fighters[1].m_news])
                break
        self.assertIn((data.COMMON, 33), seen)

    def test_who_is_beaten_shouts_once(self):
        fighters = pair((2, 1), 14.0)
        fighters[1].m_health = 1
        heard = self._hear(fighters, [LIGHT] + [0] * 60)
        cries = [what for _one, two in heard for channel, what in two
                 if channel == data.CRY]
        self.assertEqual(cries, [data.BEATEN])

    def test_the_mixer_gets_files_and_sides(self):
        fighters, out = pair((2, 11), 100.0), c_heard()
        fighters[0].m_heard = [(data.VOICE, 12), (data.OWN, 0)]
        fighters[1].m_heard = [(data.COMMON, 7), (data.CRY, data.BEATEN)]
        match = sound.c_fight_sound(out, random.Random(1))
        match.step(a_fight(fighters), CAMERA)
        (channel, places, name, number, volume, side, voice), *more = out.m_all
        self.assertEqual((channel, places, name, number, volume, voice), (
            (0, data.VOICE), 1, 'ply/p02/p02', 12, 1.0, True))
        self.assertLess(side, -0.2)
        self.assertEqual([one[2] for one in more], [
            'ply/p02/p02', 'snd/comeff', 'ply/p11/p11'])
        self.assertAlmostEqual(more[1][5], -side)
        self.assertIn(more[2][3], data.CRIES[11][data.BEATEN])
        match.step(a_fight(fighters), CAMERA, False)
        self.assertEqual(len(out.m_all), 4)

    def test_close_to_the_camera_all_is_in_the_middle(self):
        near = (0.0, 0.0, 59.0), *CAMERA[1:]
        self.assertEqual(sound.side(near, (30.0, 0.0, 0.0)), 0.0)
        self.assertEqual(sound.side(CAMERA, (0.0, 0.0, 0.0)), 0.0)
        self.assertEqual(sound.side(CAMERA, (900.0, 0.0, 0.0)), 1.0)

    def test_the_referee(self):
        def lines(words):
            out = {}
            while not words.done():
                words.step()
                if sound.said(words) is not None:
                    out[words.m_age] = sound.said(words)
            return out
        self.assertEqual(lines(c_words(ROUND, 1)), {10: 0, 40: 3, 90: 6})
        self.assertEqual(lines(c_words(ROUND, FINAL)), {10: 1, 90: 6})
        self.assertEqual(lines(c_words(WINNER)), {})
        out, words = c_heard(), c_words(KNOCKOUT)
        match = sound.c_fight_sound(out)
        for _frame in range(30):
            words.step()
            for _twice in range(2):             # the picture may stand still
                match.step(a_fight(pair(), words), CAMERA)
        self.assertEqual(out.m_said, [(sound.REFEREE, 7)])

    def test_the_music(self):
        out = c_heard()
        match = sound.c_fight_sound(out)
        match.stop()
        self.assertEqual(out.m_music, [])           # it was never heard
        match.step(a_fight(pair((1, 3))), CAMERA)
        match.step(a_fight(pair((2, 1))), CAMERA)
        match.step(a_fight(pair(), c_words(WINNER)), CAMERA)
        match.stop()
        self.assertEqual(out.m_music, [4, 18, sound.VICTORY, None])
        self.assertEqual(out.m_quiet, 1)

    def test_the_music_of_a_game_for_one(self):
        out, place = c_heard(), [0]
        fight, match = a_fight(pair(), stage=3), sound.c_fight_sound(out)
        fight.m_run = SimpleNamespace(
            m_rated=True,
            last=lambda: place[0] == 6, stronger=lambda: place[0] in (2, 5))

        def hears():
            match.step(fight, CAMERA, False)
            return out.m_music[-1]
        for place[0], wanted in (0, 4), (2, 20), (5, 18), (6, 4):
            fight.m_run.m_place, fight.m_before = place[0], True
            self.assertEqual(hears(), (
                sound.BOSS if place[0] == 6 else sound.ENTRANCES))
            fight.m_before = None
            self.assertEqual(hears(), wanted)
        for value, wanted in (WON, sound.VICTORY), (LOST, None):
            fight.m_rounds.m_words = c_words(WINNER, value)
            self.assertEqual(hears(), wanted)
        fight.m_asks, fight.m_clicks = True, [(0, 1)]
        self.assertEqual(hears(), sound.ASKING)
        self.assertEqual(out.m_said, [(0, 1)])

    def test_the_demo_fight_has_the_music_of_its_stage(self):
        rivals = [SimpleNamespace(m_moves=SimpleNamespace(m_number=number))
                  for number in (1, 2)]
        fight = SimpleNamespace(
            m_demo=True, m_run=None, m_stage=3, m_fighters=rivals)
        self.assertEqual(sound.c_fight_sound(None)._music(fight),
                         sound.STAGES[3])

    def test_the_music_of_z_survivor(self):
        """Every opponent has music, and the mixer knows all of it."""
        from arika.menu.menu_sound import MUSIC
        fight = a_fight(pair())
        heard = []
        for place in range(12):
            fight.m_run = SimpleNamespace(
                m_place=place, m_rated=False, last=lambda: False,
                stronger=lambda: False)
            heard.append(sound.c_fight_sound(None)._music(fight))
        self.assertEqual(heard, [
            17, 17, 20, 17, 17, 18, 17, 17, 20, 19, 17, 17])
        self.assertLessEqual({*heard, *sound.STAGES.values(), *(
            sound.RIVALS.values()), *sound.STRONGER.values()}, set(MUSIC))

    def test_places_and_sides_in_the_mixer(self):
        mixer = c_menu_mixer()
        mixer.load({'snd/comeff.ase': ase((1000, 2000, 4000))})

        def level():
            out = np.frombuffer(mixer.mix(400), '<i2').reshape(-1, 2)
            return [round(float(value), -2) for value in out[200]]
        for number in (0, 1, 2):
            mixer.play_at('one', 2, 'snd/comeff', number, 1.0, 0.0, False)
        self.assertEqual(level(), [3000, 3000])     # the first one made room
        mixer.silence()
        mixer.play_at('one', 2, 'snd/comeff', 2, 0.5, 1.0, False)
        mixer.play_at('two', 1, 'snd/comeff', 9, 1.0, 0.0, False)
        self.assertEqual(level(), [0, 2000])


class c_flash_tests(unittest.TestCase):
    def _files(self, *kinds):
        return {flash.FILE % data.EFFECTS[kind]: effect(
            emitter(life=5), masks=[0xFFFF]) for kind in kinds}

    def test_what_the_table_names(self):
        self.assertEqual(flash.flashes(3), [(4, 3, 2.0)])
        self.assertEqual(flash.flashes(17), [(4, 12, 2.0), (5, 0, 2.0)])
        self.assertEqual(flash.flashes(23), [(21, 0, 3.0)])
        self.assertEqual(flash.flashes(66), [(6, 0, 2.0), (5, 0, 2.0)])
        self.assertEqual(flash.flashes(201), [(11, 0, 2.0)])

    def test_they_begin_run_and_end(self):
        fighters = pair()
        running = flash.c_flashes(self._files(4, 24), random.Random(1))
        fighters[0].spark(0, (1.0, 2.0, 3.0), 1.5)
        fighters[1].effect(24)
        fighters[1].effect(26)                      # not in the archive
        running.step(fighters)
        (one, copy, _), (two, *_more) = running.copies()
        np.testing.assert_allclose(one[:3, 3], (1, 2, 3))
        np.testing.assert_allclose(np.linalg.norm(one[:3, 0]), 3.0)
        np.testing.assert_allclose(np.linalg.norm(two[:3, 0]), 1.0)
        self.assertEqual(copy.mode, ADDS)
        for fighter in fighters:
            fighter.m_sparks = []
        for _frame in range(10):
            running.step(fighters)
        self.assertEqual(list(running.copies()), [])

    def test_light_goes_along_with_a_homing_attack(self):
        fighters = pair(apart=90.0)
        running = flash.c_flashes(self._files(flash.TRAIL))
        places = []
        for held in [GUARD | LIGHT] * 2 + [0] * 8:
            play(fighters, [held])
            running.step(fighters)
            places += [place[0, 3] for place, *_copy in running.copies()]
        self.assertGreater(len(places), 4)
        self.assertEqual(places, sorted(places))
        play(fighters, [0] * 40)
        running.step(fighters)
        self.assertEqual(list(running.copies()), [])


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    """The tables; `fighter_oracle.py` compares when they are used."""

    @classmethod
    def setUpClass(cls):
        from arika.motion.actions import c_elf_reader
        cls.m_elf = Path(ELF).read_bytes()
        cls.m_read = staticmethod(c_elf_reader(cls.m_elf).read)

    def _words(self, at, count, kind='i'):
        size = struct.calcsize(kind)
        return struct.unpack('<%d%s' % (count, kind), self.m_read(
            at, size * count))

    def test_the_lists(self):
        from fighter_oracle import VOICE_LISTS
        for number, voices in data.BLOW_VOICES.items():
            self.assertEqual(voices, self._words(
                0x47CB20 + 5 * number, 4, 'b'))
            at, = self._words(0x47CAA0 + 4 * number, 1)
            pairs = [self._words(at + 2 * kind, 2, 'b') for kind in range(10)]
            self.assertEqual([set(cries) for cries in data.CRIES[number]], [
                {one for one in both if one >= 0} for both in pairs], number)
            at, = self._words(0x47C150 + 4 * number, 1)
            own = data.OWN_HIT_SOUNDS.get(number, {})
            for kind, sounds in enumerate(data.HIT_SOUNDS):
                self.assertEqual(own.get(kind, sounds), self._words(
                    at + 8 * kind, 2), (number, kind))
        for number, at in VOICE_LISTS.items():
            self.assertEqual(data.VOICES[number], self._words(
                at, len(data.VOICES[number]), 'b'))

    def test_effects_and_flashes(self):
        for index, number in enumerate(data.EFFECTS):
            at, = self._words(0x48F360 + 8 * index, 1)
            self.assertEqual(self.m_read(at, 15), b'eff/e00/e%05d\0' % number)
        for first, last, at in ((0, 24, 0x4C85B0), (50, 74, 0x4C8730),
                                (200, 202, 0x4C88B0)):
            for kind in range(first, last):
                row = at + 16 * (kind - first)
                one, _x, two, _y = self._words(row, 4)
                _x, size, _y, other = self._words(row, 4, 'f')
                wanted = [(4, one, size) if first == 0 else (one, 0, size)
                          ] if one >= 0 else []
                wanted += [(two, 0, other)] if two >= 0 else []
                self.assertEqual(flash.flashes(kind), wanted, kind)

    def test_the_music(self):
        from arika.menu.menu_sound import MUSIC
        for number in {*sound.STAGES.values(), *sound.RIVALS.values(),
                       sound.VICTORY, sound.ENTRANCES, sound.BOSS,
                       sound.ENDING, sound.CREDITS, sound.GAME_OVER,
                       sound.ASKING, sound.CONGRATULATES, *sound.STRONGER.values(),
                       sound.SURVIVING, *sound.SURVIVES.values()}:
            at, = self._words(0x49A660 + 4 * number, 1)
            self.assertAlmostEqual(
                self._words(at + 8, 1, 'f')[0], MUSIC[number][2], 5)
            entry = self.m_read(at, 384)
            for name in filter(None, MUSIC[number][:2]):
                self.assertIn(name.encode() + b'.ams\0', entry)

    def test_the_referee(self):
        from rounds_oracle import c_native_screen
        for what, values in ((ROUND, (0, 1, 2, 3, FINAL)), (KNOCKOUT, (0,)),
                             (DRAW, (0,)), (PERFECT, (0,)), (TIME_UP, (0,))):
            for value in values:
                screen, heard, age = c_native_screen(self.m_elf), {}, [0]
                call = screen.m_ee.call

                def count(address, *rest, **more):
                    if address == 0x2CFCB0:
                        age[0] += 1
                    return call(address, *rest, **more)
                screen.m_ee.call = count
                screen.m_ee.m_stubs[0x2FC840] = lambda bank, number, *_: (
                    heard.__setitem__(max(0, age[0] - 1), (bank, number)) or 0)
                screen.words(what, value)
                words, ours = c_words(what, value), {}
                while not words.done():
                    words.step()
                    if sound.said(words) is not None:
                        ours[words.m_age] = sound.REFEREE, sound.said(words)
                self.assertEqual(ours, heard, (what, value))


if __name__ == '__main__':
    unittest.main()
