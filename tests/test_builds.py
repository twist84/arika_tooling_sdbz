"""What differs in the final versions of the game."""
from types import SimpleNamespace
import unittest

from arika.fight.computer import GUARDS, STATES, c_computer
from arika.fight.skills import c_skills
from arika.formats import builds
from arika.menu import menu_sound
from arika.screens.native_stage_select import PLACES, c_stage_map

FILES = {
    builds.BETA: {},
    builds.JAPAN: {builds.GOKU_SPEAKS: bytes(362448)},
    builds.EUROPE: {builds.DISPLAY_MODE: b''},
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


if __name__ == '__main__':
    unittest.main()
