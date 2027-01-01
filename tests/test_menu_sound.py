"""The menu's sounds: mixing, and which one belongs to what."""
import importlib.util
import os
import struct
import unittest

import numpy as np

from arika.menu import menu_sound as sound
from arika.formats.audio_import import encode_adpcm
from arika.screens.native_options_menu import default_settings

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HAS_QT = importlib.util.find_spec('PySide6') is not None
PITCH = 0x1000                              # 48 kHz


def ase(levels, frames=40):
    """A sound bank with one steady tone for each level."""
    parts = [encode_adpcm([level] * (28 * frames), 4, 3) for level in levels]
    head, at = struct.pack('<III', 100, len(parts), sum(map(len, parts))), 0
    for part in parts:
        head += struct.pack('<II', PITCH, at)
        at += len(part)
    return head.ljust(0x800, b'\0') + b''.join(parts)


def files():
    return {'snd/stdeff.ase': ase((1000, 2000, 3000, 4000)),
            'SND\\etceff.ase': ase([5000] * 20),
            'snd/etcvoi.ase': ase([6000] * 14),
            'snd/etcvoi_gk.ase': ase([7000] * 14),
            'snd/mmuvoi.ase': ase([8000] * 8, 10)}


def level(mixer, frames=400):
    data = np.frombuffer(mixer.mix(frames), '<i2').reshape(-1, 2)
    return int(round(float(data[200].mean()), -2))


class c_mixer_tests(unittest.TestCase):
    def setUp(self):
        self.m_mixer = sound.c_menu_mixer()
        self.m_mixer.load(files())

    def test_sounds_add_up_and_end(self):
        self.m_mixer.play(((0, 1), (0, 3)))
        self.assertAlmostEqual(level(self.m_mixer), 3000, delta=100)
        self.m_mixer.mix(2000)
        self.assertEqual(level(self.m_mixer), 0)

    def test_a_voice_ends_the_one_before(self):
        self.m_mixer.play(((8, 0),))
        self.m_mixer.play(((8, 1),))
        self.assertTrue(self.m_mixer.speaking())
        self.assertAlmostEqual(level(self.m_mixer), 3000, delta=100)
        self.m_mixer.hush()
        self.assertFalse(self.m_mixer.speaking())

    def test_settings_choose_volume_and_narrator(self):
        settings = default_settings()
        settings.update(voice_volume=5, narration=3)
        self.m_mixer.settings(settings)
        self.m_mixer.play(((8, 0),))
        self.assertAlmostEqual(level(self.m_mixer), 1750, delta=100)

    def test_the_main_menu_has_its_own_voices(self):
        self.m_mixer.play(((8, 0),), sound.MENU_VOICES)
        self.assertAlmostEqual(level(self.m_mixer, 250), 4000, delta=100)

    def test_unknown_sounds_are_silent(self):
        self.m_mixer.play(((0, 99), (4, 0), (77, 1)))
        self.assertEqual(level(self.m_mixer), 0)

    def test_a_hum_repeats_until_it_has_faded(self):
        mixer = self.m_mixer
        mixer.hum([(5, 0, 1, 0.5)])
        mixer.mix(28 * 40 * 7)                  # seven times its length
        self.assertAlmostEqual(level(mixer), 500, delta=100)
        mixer.hum([(5, 0.1)])
        mixer.mix(sound.RATE // 20)
        self.assertAlmostEqual(level(mixer), 200, delta=100)
        mixer.mix(sound.RATE // 20)
        self.assertEqual((level(mixer), mixer.m_hums), (0, {}))

    def test_hums_stop_at_once_when_told(self):
        mixer = self.m_mixer
        mixer.hum([(5, 0, 1, 1.0), (6, 0, 2, 1.0)])
        mixer.hum([(5, 0.0), (9, 1.0)])
        self.assertEqual(set(mixer.m_hums), {6})
        mixer.play(((0, 1),))
        mixer.hum([(None, 0.0)])
        self.assertEqual(level(mixer), 0)

    def test_only_four_effects_at_once(self):
        for _ in range(7):
            self.m_mixer.play(((0, 0),))
        self.assertEqual(len(self.m_mixer.m_effects), 4)

    def test_music_repeats_its_loop(self):
        self.m_mixer.m_music = music = sound.c_music.__new__(sound.c_music)
        tone = lambda value: (sound.RATE, encode_adpcm(
            [value] * (28 * 300), 0, 0), encode_adpcm([value] * (28 * 300)))
        music.m_parts = [tone(1000), tone(2000)]
        music.m_volume, music.m_part, music.m_at = 1.0, 0, 0
        music.m_history, music.m_loop = [(0, 0), (0, 0)], []
        music.m_round, music.m_ready = 0, np.zeros((0, 2), np.float32)
        self.assertAlmostEqual(level(self.m_mixer), 1000, delta=100)
        self.m_mixer.mix(28 * 300)
        for _ in range(8):
            self.assertAlmostEqual(level(self.m_mixer), 2000, delta=100)
            self.m_mixer.mix(4100)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = editor = c_menu_editor()
        self.addCleanup(editor.close)
        editor.load_textures(synthetic_menu_pix())
        editor.load_submenu_assets(synthetic_archive())
        self.m_heard, self.m_music = [], set()
        device = editor.m_sound
        device.start = lambda: True
        device.play = lambda sounds, voices=None: self.m_heard.extend(
            (sound_, voices) for sound_ in sounds)
        device.music = self.m_music.add

    def _run(self, frames):
        for _ in range(frames):
            bar = self.m_editor.submenu()
            (bar.step if bar else self.m_editor.step_native)()

    def test_the_main_menu_speaks_and_clicks(self):
        self._run(200)
        self.assertEqual(self.m_heard, [
            ((8, 0), sound.MENU_VOICES), ((8, 1), sound.MENU_VOICES)])
        self.m_heard.clear()
        self.m_editor.navigate(3)
        self._run(120)
        self.assertEqual([entry[0] for entry in self.m_heard][0], (7, 14))
        self.assertEqual(self.m_heard[-1][0],
                         (8, self.m_editor.m_item + 1))
        self.m_heard.clear()
        self.m_editor.inspect_route()
        self._run(2)
        self.assertEqual(self.m_heard, [((0, 2), sound.MENU_VOICES)])
        self.assertEqual(self.m_music, {'menu'})

    def test_every_screen_is_heard(self):
        for name, app_id, mode, music in (
                ('options', 46, None, 'menu'), ('select', 10, 1, 'select')):
            self.m_heard.clear(), self.m_music.clear()
            self.m_editor.open_submenu(app_id, mode)
            bar = self.m_editor.submenu()
            self._run(60)
            bar.press('down')
            self._run(30)
            self.assertTrue(self.m_heard, name)
            self.assertEqual(self.m_music, {music})
            bar.stop()

    def test_qt_can_read_the_mixer(self):
        from PySide6 import QtCore as C
        mixer = sound.c_menu_mixer()
        mixer.load(files())
        mixer.play(((0, 1),))
        source = sound.mixer_source(mixer)
        source.open(C.QIODevice.OpenModeFlag.ReadOnly |
                    C.QIODevice.OpenModeFlag.Unbuffered)
        data = np.frombuffer(source.read(1600).data(), '<i2')
        self.assertEqual(len(data), 800)
        self.assertAlmostEqual(int(data[400]), 1000, delta=100)

    def test_without_speakers_nothing_happens(self):
        device = sound.c_menu_sound()
        device.load(files())
        device.enable(False)
        self.assertFalse(device.start())
        device.play(((0, 0),))
        self.assertEqual(device.m_mixer.m_effects, [])
        self.assertFalse(device.speaking())


if __name__ == '__main__':
    unittest.main()
