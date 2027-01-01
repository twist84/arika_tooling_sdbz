"""What differs in the final versions of the game."""
import re
from types import SimpleNamespace
import unittest

from arika.fight.computer import GUARDS, STATES, c_computer
from arika.fight.skills import c_skills
from arika.formats import builds
from arika.formats.final_texts import NUMBERED, ROWS, SAME
from arika.menu import menu_sound
from arika.screens.native_cards import c_message_window
from arika.screens.native_memory_card_data import MESSAGES
from arika.screens.native_options_menu import _c_window
from arika.screens.native_skill_data import SKILL_TEXTS
from arika.screens.native_stage_select import PLACES, c_stage_map
from arika.screens.save_data import VERSIONS, icon_sys, own_folder

FILES = {
    builds.BETA: {},
    builds.JAPAN: {builds.GOKU_SPEAKS: bytes(362448)},
    builds.EUROPE: {builds.DISPLAY_MODE: b''},
    builds.ARCADE: {builds.ARCADE_EFFECT: b''},
    builds.USA: {builds.DISPLAY_MODE: b'', builds.GOKU_SPEAKS: bytes(
        builds.ENGLISH_SIZE)}}


class c_builds_tests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(builds.use, {})

    def test_the_last_archive_tells_which(self):
        for build, files in FILES.items():
            builds.use(files)
            self.assertEqual(builds.current(), build)

    def test_who_has_no_guard_does_not_try(self):
        skills = c_skills(system=('omega charge',))
        state = next(state for state, allowed in STATES.items()
                     if allowed & GUARDS) if isinstance(STATES, dict) else (
                         next(state for state, allowed in enumerate(STATES)
                              if allowed & GUARDS))
        computer = c_computer(SimpleNamespace(
            m_skills=skills, m_state=state))
        computer.m_careful = 1
        for build, files in FILES.items():
            builds.use(files)
            for awake in False, True:
                skills.m_awake = awake
                self.assertEqual(computer.guards(), not awake or (
                    build == builds.BETA))

    def test_the_other_tune(self):
        asked = []
        mixer = menu_sound.c_menu_mixer()
        mixer.m_files = SimpleNamespace(get=asked.append)
        for build, files in FILES.items():
            builds.use(files)
            mixer.music(18)
            mixer.music(None)
            western = build in (builds.EUROPE, builds.USA)
            self.assertEqual(asked, ['sqm/ren_lp.ams' if western else (
                'sqm/ren_in.ams'), 'sqm/ren_lp.ams'])
            asked.clear()

    def test_where_the_names_of_the_stages_are(self):
        for build, left in ((builds.BETA, 388), (builds.USA, 388),
                            (builds.EUROPE, 378), (builds.JAPAN, 420)):
            builds.use(FILES[build])
            places = c_stage_map(True, True).m_places
            self.assertEqual(places[4][2], left)
            self.assertEqual([place and place[4] for place in places],
                             [place and place[4] for place in PLACES])

    def test_every_message_fits(self):
        def args(lines):
            return re.findall('%[sd]', ' '.join(lines))
        for old, *others in (*ROWS, *NUMBERED.values()):
            for new in others:
                if new is not None and new != SAME:
                    self.assertEqual(args(new), args(old), old)
                    self.assertNotEqual(new, old)
        self.assertEqual(len({row[0] for row in ROWS}), len(ROWS))

    def test_the_words_of_each_version(self):
        for build, name, line, other in (
                (builds.BETA, 'Super Gauge Increase', 'Key Config',
                 'Save Successful'),
                (builds.USA, 'Ultimate Gauge Upgrade', 'Controls',
                 'Save Successful.'),
                (builds.EUROPE, 'Ultimate Gauge Upgrade', 'Controls',
                 'Save Successful.')):
            builds.use(FILES[build])
            self.assertEqual(builds.message(SKILL_TEXTS[18], 18)[0], name)
            self.assertEqual(builds.line('Key Config'), line)
            self.assertEqual(builds.message(MESSAGES[222]), (other,))
        builds.use(FILES[builds.JAPAN])
        self.assertNotEqual(builds.line('Key Config'), 'Key Config')
        self.assertEqual(builds.line('GOHAN'), 'GOHAN')     # a player's name

    def test_where_the_kanji_are(self):
        from arika.screens.options_menu_preview import _glyph
        font = SimpleNamespace(
            columns_per_page=96, char_map=range(42 * 96), flags=1)
        # Row 4, and rows 16 and 32 behind the nine that are left out.
        for letter, page, cell in ('\u3042', 4, 2), ('\u4e9c', 7, 1), (
                '\u8aac', 23, 66):
            self.assertEqual(_glyph(font, letter), page * 96 + cell)
        font.flags |= 0x200                     # that of the arcade disc
        for letter, page, cell in ('\u3042', 5, 2), ('\u4e9c', 10, 1):
            self.assertEqual(_glyph(font, letter), page * 96 + cell)

    def test_what_is_chosen_moves_with_the_lines(self):
        for build, files in FILES.items():
            builds.use(files)
            for number, choices in (212, (3, 4)), (221, (2, 3)), (
                    223, (1, 2)), (228, (3, 4)):
                window = c_message_window()
                window.show(MESSAGES[number], window.CHOICE, choices)
                self.assertEqual(window.m_choices[-1],
                                 len(window.m_lines) - 1, (build, number))

    def test_a_window_of_the_options(self):
        builds.use(FILES[builds.USA])
        out = []
        _c_window(20, 3).text(out, 'On', 0)
        self.assertEqual(out[0][4], 'ON')

    def test_the_folder_and_title_of_a_save(self):
        for (build, files), folder in zip((
                (builds.BETA, FILES[builds.BETA]),
                (builds.EUROPE, FILES[builds.EUROPE]),
                (builds.USA, FILES[builds.USA]),
                (builds.JAPAN, FILES[builds.JAPAN])), VERSIONS):
            builds.use(files)
            self.assertEqual(own_folder(), folder)
            self.assertEqual(len(icon_sys(folder)), 964)
        self.assertIn('ＳＡＶＥ'.encode('cp932'), icon_sys('BASLUS-21442SDBZ'))


if __name__ == '__main__':
    unittest.main()
