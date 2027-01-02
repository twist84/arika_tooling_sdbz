"""A match from real files: its places, its cameras and its picture."""
import importlib.util
import math
import os
from pathlib import Path
import random
from types import SimpleNamespace
import unittest

import numpy as np

from arika import rules
from arika.fight import fight
from arika.fight.ball_ring import STONE
from arika.fight.fight_camera import c_fight_camera
from arika.fight.fight_screen import BALLS, PANEL, STRONG_NAME, WHITE
from arika.fight.fighter import DOWN, JUMP, LIGHT
from arika.fight.fighter_throws import GRABS
from arika.fight.game import c_run
from arika.screens.native_cards import c_card
from arika.fight.last_fight import CELL, ENDING, ENTER, RING, c_cell_arrives
from arika.fight.native_fight_data import STARTS
from arika.screens.native_select_flow import c_native_select_flow
from arika.fight.native_shot_data import RECORDS
from arika.fight.native_special_data import CARD_MOVES
from arika.fight.rounds import FIGHT, LEAVE
from arika.fight.scenes import (
    LOSER, entrance_script, film_script, stage_script, winner_script)
from arika.fight.shots import c_house
from arika.fight.skills import c_skills

ARCHIVE = os.environ.get('SDBZ_EU_BETA_DATA')       # folder of INFO.DAT
HAS_WGPU = importlib.util.find_spec('wgpu') is not None


def read_files(names):
    from arika.formats.dat import Archive
    folder, files, names = Path(ARCHIVE), {}, set(names)
    with open(folder / 'GAME.DAT', 'rb') as game:
        for entry in Archive(str(folder / 'INFO.DAT'),
                             str(folder / 'GAME.DAT')).entries:
            if entry.name in names:
                game.seek(entry.offset)
                files[entry.name] = game.read(entry.size)
    return files


class c_camera_tests(unittest.TestCase):
    GAME = (30.0, 20.0, 40.0), (0.0, 10.0, 0.0), 0.0, 30.0

    def same(self, one, two):
        self.assertTrue(np.allclose(one, two, atol=1e-6), (one, two))

    def test_the_free_camera_takes_over(self):
        camera = fight.c_free_camera()
        camera.take(self.GAME)
        eye, target, roll, view = camera.camera()
        self.same(eye, self.GAME[0])
        self.same(target, self.GAME[1])
        self.assertEqual((roll, view), (0, 30))

    def test_turning_keeps_the_middle_and_moving_does_not(self):
        camera = fight.c_free_camera()
        camera.take(self.GAME)
        camera.orbit(100, 20)
        eye, target, _roll, _view = camera.camera()
        self.same(target, self.GAME[1])
        self.assertAlmostEqual(math.dist(eye, target), math.dist(
            *self.GAME[:2]))
        camera.zoom(-1)
        self.assertLess(math.dist(camera.camera()[0], target), 20)
        camera.pan(50, 0, 448)
        self.assertGreater(math.dist(camera.camera()[1], target), 1)

    def test_flying_ahead_goes_where_one_looks(self):
        camera = fight.c_free_camera()
        camera.take(self.GAME)
        way = np.subtract(self.GAME[1], self.GAME[0])
        camera.fly(0, 0, 5)
        self.same(np.subtract(camera.camera()[0], self.GAME[0]),
                  5 * way / np.linalg.norm(way))

    def test_a_head_that_nods_takes_the_view_along(self):
        class c_somebody:
            m_position, m_angle, m_other = [0.0, 6.0, 0.0], 0.0, None
        head = np.eye(4)
        head[:3, 3] = 0, 12, 0
        eye, target, roll, _view = fight.c_eyes(False).camera(
            c_somebody, head)
        self.same(np.subtract(target, eye), (0, 0, 1))
        self.assertAlmostEqual(roll, 0)
        c, s = math.cos(0.3), math.sin(0.3)
        head[:3, :3] = (c, -s, 0), (s, c, 0), (0, 0, 1)
        self.assertAlmostEqual(abs(fight.c_eyes(False).camera(
            c_somebody, head)[2]), math.degrees(0.3))
        steady = fight.c_eyes().camera(c_somebody, head)
        self.assertEqual(steady[2], 0)
        self.same(np.subtract(steady[1], steady[0]), (0, 0, 1))


class c_hand_over_tests(unittest.TestCase):
    def test_the_match_goes_on_from_another_camera(self):
        """0x2B3130"""
        from types import SimpleNamespace
        two = [SimpleNamespace(
            m_position=[side * 20.0, 6.0, 0.0], m_standing=6.0,
            m_mirrored=False) for side in (-1, 1)]
        camera = c_fight_camera(two)
        steady = camera.camera()
        other = (-12.0, 14.0, 33.0), (1.0, 9.0, 5.0), 4.0, 25.0
        camera.take_over(other)
        for one, two_ in zip(camera.camera(), (*other[:3], steady[3])):
            np.testing.assert_allclose(one, two_, atol=1e-6)
        for _frame in range(200):
            camera.step()
        np.testing.assert_allclose(camera.camera()[0], steady[0], atol=0.1)


class c_choice_tests(unittest.TestCase):
    def test_the_menu_tells_who_fights_and_where(self):
        for mode in (1, 2, 3, 4):
            chooser = random.Random(mode)
            flow = c_native_select_flow((), mode, chooser)
            for _ in range(6000):
                pad = ('confirm',) if chooser.random() < 0.1 else ()
                flow.step(pad, pad)
                if flow.m_state == 'done':
                    break
            if flow.m_result != 'match':    # Z Survivor asks for a card
                self.assertEqual(mode, 2)
                continue
            match = flow.match()
            self.assertEqual(len(match['fighters']), 2)
            self.assertEqual(len(match['costumes']), 2)
            self.assertIn(match['stage'], STARTS)
            self.assertTrue(all(match['fighters']))


@unittest.skipUnless(ARCHIVE, 'needs SDBZ_EU_BETA_DATA')
class c_match_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_files = read_files(
            fight.needed(12, (1, 30)) + fight.needed(3, (5, 23)))

    def test_they_begin_on_the_ground_thirty_apart(self):
        for stage, numbers in ((12, (1, 30)), (3, (5, 23))):
            match = fight.c_fight(self.m_files, stage, numbers)
            one, two = match.m_fighters
            self.assertAlmostEqual(math.hypot(
                *one.distance()[::2]), 30, 3)
            for _ in range(30):
                match.step()
            for fighter, place in zip(match.m_fighters, match.m_places):
                self.assertTrue(fighter.m_grounded)
                self.assertAlmostEqual(
                    fighter.m_position[1], place[1] + 6, delta=0.5)

    def test_the_picture_trembles(self):
        match = fight.c_fight(self.m_files, 12, (1, 30))
        for _ in range(130):
            match.step()
        steady = match.m_camera.camera
        self.assertEqual(match.camera(), steady())
        match.m_trembles.start(6, 2.0)
        match.step()
        self.assertGreater(math.dist(match.camera()[0], steady()[0]), 1)
        match.m_still = 2                           # time stands still
        match.step()
        self.assertEqual(match.camera(), steady())
        self.assertTrue(match.m_trembles.m_running)

    def test_a_house_holds_the_other_one(self):
        """The walls of Buu's move 151: he goes through them himself."""
        own = [[row[0] for row in CARD_MOVES[26]].index(151)]
        skills = [c_skills(own=1 << own[0]), c_skills()]
        files = {**self.m_files, **read_files(
            fight.needed(3, (26, 23), skills))}
        match = fight.c_fight(files, 3, (26, 23), skills=skills)
        while match.m_rounds.m_phase != FIGHT:
            match.step()
        one, two = match.m_fighters
        built = c_house(one, RECORDS[0x4B0010], [None] * 16, 0, level=0,
                        look='e26388')
        match.m_blasts.m_beams.append(built)
        built.start(None)
        for _frame in range(99):                # until it stands
            match.step()
            if built.m_stands:
                break
        self.assertTrue(built.m_stands)
        match.step()
        self.assertEqual(len(match.m_walls.m_houses), 1)
        x, y, z = two.m_position
        for angle in (0.3, 2.0, 4.0):
            ways = 50 * math.sin(angle), 50 * math.cos(angle)
            goal = x + ways[0], y, z + ways[1]
            self.assertIsNotNone(two.m_wall((x, y, z), goal, 3.5))
            far = two.m_wall((x, y, z), goal, 3.5)
            self.assertLess(math.hypot(far[0] - x, far[2] - z), 36)
            stop = one.m_wall((x, y, z), goal, 3.5)
            free = match.m_walls.wall((x, y, z), goal, 3.5, side=0)
            self.assertEqual(stop, free)
            self.assertTrue(stop is None or math.hypot(
                stop[0] - x, stop[2] - z) > 36)
        built.m_life = 0
        match.step()
        match.step()
        self.assertEqual(match.m_walls.m_houses, [])

    def test_a_super_has_its_own_camera(self):
        """From where it is to beside the fighter, and back again."""
        name = film_script(5)
        files = {**self.m_files, **read_files([name])}
        match = fight.c_fight(files, 3, (5, 23))
        while match.m_rounds.m_phase != FIGHT:
            match.step()
        one, before = match.m_fighters[0], match.camera()
        step, news = one.step, [('still',)]

        def stops(held):
            step(held)
            one.m_news += news
            news.clear()
        one.step = stops
        match.step()
        seen, dark = [], 0
        for _frame in range(90):
            match.step()
            dark += match.light() == fight.DARK
            seen.append(match.camera())
        self.assertEqual((dark, match.light()), (rules.STILL - 1, 1.0))
        self.assertIsNone(match.m_film)
        self.assertLess(math.dist(seen[30][0], one.m_position), 60)
        self.assertGreater(math.dist(before[0], seen[30][0]), 10)
        self.assertEqual(seen[30], seen[20])
        for old, new in zip(seen, seen[1:]):            # it never jumps
            self.assertLess(math.dist(old[0], new[0]), 12)

    def test_a_throw_has_its_own_camera(self):
        """0x31AB30: one for each throw, from both sides; it ends with it."""
        name = film_script(23)
        files = {**self.m_files, **read_files([name])}
        for back in (False, True):
            match = fight.c_fight(files, 3, (5, 23))
            while match.m_rounds.m_phase != FIGHT:
                match.step()
            one, two = match.m_fighters
            two.m_position[:] = [place + far for place, far in zip(
                one.m_position, (6.0, 0.0, 0.0))]
            asked, film = [], match.film
            match.film = lambda index, which: (
                asked.append((index, which)), film(index, which))
            match.step()
            two.enter(GRABS)
            two.m_backward = back
            on = 0
            for _frame in range(200):
                match.step()
                on += match.m_film is not None
            self.assertEqual(asked, [(1, 2 + 2 * two.m_mirrored + back)])
            self.assertGreater(on, 80)
            self.assertIsNone(match.m_film)

    def test_a_throw_that_breaks_off_gives_the_camera_back(self):
        files = {**self.m_files, **read_files([film_script(5)])}
        match = fight.c_fight(files, 3, (5, 23))
        while match.m_rounds.m_phase != FIGHT:
            match.step()
        match.film(0, 2)
        match.step()
        match._cut(1)                               # not his to end
        self.assertIsNotNone(match.m_film)
        match._cut(0)
        self.assertIsNone(match.m_film)

    def test_a_knockout_shakes_most(self):
        match = fight.c_fight(self.m_files, 12, (1, 30))
        while match.m_rounds.m_phase != FIGHT:
            match.step()
        two = match.m_fighters[1]
        two.m_health = 0
        two.step = lambda _held: two.m_news.append(('hurt', 1, 0))
        match.step()
        self.assertTrue(match.m_rounds.m_slow)
        self.assertEqual(max(map(abs, match.m_trembles.m_far)), 3)

    def test_whose_start_leaves_a_scene(self):
        skips = fight.c_fight._skips
        seen = lambda who, run=None, computers=(None, None): [
            skips(SimpleNamespace(
                m_run=run, m_computers=computers,
                m_before=SimpleNamespace(m_who=who)), pressed)
            for pressed in ((fight.START, 0), (0, fight.START), (LIGHT, 0))]
        self.assertEqual(seen(None), [True, True, False])
        self.assertEqual(seen(0), [True, False, False])     # one's own
        self.assertEqual(seen(1), [False, True, False])
        self.assertEqual(seen(1, computers=(None, 3))[0], True)
        self.assertEqual(seen(1, run=object())[0], True)

    def _pictures(self, match):
        return [one.picture for one in match.sprites()]

    def test_balls_of_stone_without_a_game(self):
        match = fight.c_fight(self.m_files, 3, (5, 23))
        self.assertEqual([one.rect for one in match.sprites() if (
            one.picture == BALLS)], [STONE] * 7)
        self.assertEqual(''.join(one[4] for one in match.names()),
                         'GOHANANDROID16')

    def test_somebody_joins(self):
        run = c_run(5, chooser=random.Random(1))
        run.m_opponents, run.m_stages = (23,) * 7, (3,) * 7
        match = fight.c_fight(self.m_files, 3, (5, 23), run=run)
        for _frame in range(30):
            match.step((fight.START, 0))            # only one's own
        self.assertIsNone(match.m_joins)
        frames = 0
        while match.m_result is None:
            match.step((0, fight.START * (not frames)))
            frames += 1
        self.assertEqual((match.m_result, frames), (fight.JOINED, 131))
        match = fight.c_fight(self.m_files, 3, (5, 23))
        match.step((0, fight.START))                # Versus
        self.assertIsNone(match.m_joins)

    def test_a_strong_opponent_has_a_red_name(self):
        run = c_run(5, chooser=random.Random(1))
        run.m_opponents, run.m_stages = (23,) * 7, (3,) * 7
        run.become(5, card=c_card(name='Twist.', fighter=5, level=1))
        match = fight.c_fight(self.m_files, 3, (5, 23), run=run)
        for strong, color in ((False, WHITE), (True, STRONG_NAME)):
            run.stronger = lambda strong=strong: strong
            names = match.names()
            self.assertEqual(''.join(one[4] for one in names),
                             'Twist.ANDROID16')
            self.assertEqual({one[5] for one in names[6:]}, {color})

    def _run(self, losers, presses=(), card=None):
        """A match of the original game; `losers` fall in their rounds."""
        run = c_run(5, chooser=random.Random(1))
        run.m_opponents, run.m_stages = (23,) * 7, (3,) * 7
        run.become(5, card=card)
        balls = bin(card.balls).count('1') if card else 0
        match, rounds, seen = fight.c_fight(
            self.m_files, 3, (5, 23), run=run), 0, []
        self.assertIs(match.m_fighters[1].m_computer.m_rating,
                      run.m_rating)
        for frame in range(6000):
            if match.m_rounds.m_phase == FIGHT and (
                    match.m_rounds.m_before == rounds):
                self.assertIs(match.m_fighters[0].m_rating, run.m_rating)
                match.m_fighters[losers[rounds]].m_health = 0
                rounds += 1
            asks = match.m_asks
            if asks is not None and len(seen) < 200:
                seen.append(match.dark())
                self.assertNotIn(PANEL, self._pictures(match))
                self.assertEqual(match.names(), [])
            held = 0
            if asks is not None and presses and asks.m_age % 12 == 11:
                held, *presses = presses
            match.step((held, 0))
            if match.m_gains is not None:
                self.assertIsNotNone(card)
                self.assertIsNone(match.m_asks)
                self.assertEqual(match.dark(), 0.0)
                match.step()
                self.assertIsNone(match.m_result)       # it waits
                seen_now = self._pictures(match)        # behind it all
                self.assertEqual(seen_now.count(BALLS), balls)
                self.assertIn(PANEL, seen_now)
                match.gains_seen()
            if match.m_result is not None:
                return match, run, rounds, frame
        self.fail('it never ends')

    def test_a_match_of_a_game_is_won(self):
        match, run, rounds, _frame = self._run((1, 0, 1))
        self.assertEqual((match.m_result, rounds), (fight.NEXT, 3))
        self.assertEqual((run.m_place, run.m_times), (1, 0))
        self.assertFalse(match.step())              # nothing begins again
        self.assertEqual(match.m_result, fight.NEXT)

    def test_a_card_learns_from_a_match(self):
        card = c_card(fighter=5, level=1, balls=0b101)
        match, run, _rounds, _frame = self._run((1, 1), card=card)
        self.assertEqual((match.m_result, run.m_place), (fight.NEXT, 1))
        self.assertEqual((card.wins, run.m_record.row), (1, 1))
        self.assertEqual(run.m_record.perfect, 2)
        points = card.points
        self.assertGreater(points, 0)
        match = self._run((0, 0), (LIGHT,), card)[0]
        self.assertEqual((match.m_result, card.losses), (fight.SAME, 1))
        self.assertGreater(card.points, points)

    def test_a_match_of_a_game_is_lost(self):
        for presses, result, times in (
                ((LIGHT,), fight.SAME, 1), ((DOWN, LIGHT), fight.CHANGE, 1),
                ((DOWN, DOWN, JUMP), fight.GIVE_UP, 0)):
            match, run, rounds, _frame = self._run((0, 0), presses)
            self.assertEqual((match.m_result, rounds), (result, 2))
            self.assertEqual((run.m_place, run.m_times), (0, times))
            self.assertEqual(match.dark(), 1.0)
            self.assertFalse(match.white())

    def test_the_last_match_has_its_own_scenes(self):
        numbers, stage = (5, CELL), RING
        run = c_run(5, chooser=random.Random(1))
        run.m_place = 6
        files = read_files(fight.needed(stage, numbers, run.skills()) + [
            stage_script(stage), LOSER, ENTER + '.ase', ENDING + '.ase', *(
                script(number) for number in numbers
                for script in (entrance_script, winner_script))])
        match = fight.c_fight(files, stage, numbers, scenes=True, run=run)
        self.assertIsInstance(match.last_scene(), c_cell_arrives)
        self.assertFalse(match.pauses())
        spoken = 0
        for _frame in range(600):
            match.step()
            spoken += match.speech() is not None and (
                match.speech().speaks())
            if match.m_before is None:
                break
        self.assertGreater(spoken, 100)
        self.assertIsNone(match.last_scene())
        self.assertTrue(match.pauses())
        match.m_rounds.go(LEAVE)
        match.m_rounds.m_ended = 0
        match.m_rounds.m_next = True
        match._leaves()
        self.assertIsNotNone(match.m_finale)
        self.assertTrue(run.over())
        self.assertIsNone(match.m_result)
        for frame in range(100):
            match.step((fight.START if frame == 60 else 0, 0))
        self.assertEqual(match.m_result, fight.NEXT)

    def test_missing_files_are_named(self):
        with self.assertRaisesRegex(ValueError, 's01a.stg'):
            fight.c_fight(self.m_files, 1, (1, 30))

    @unittest.skipUnless(HAS_WGPU, 'needs wgpu')
    def test_the_picture_from_all_cameras(self):
        from arika.fight.fight_view import c_fight_view
        match = fight.c_fight(self.m_files, 3, (5, 23))
        try:
            view = c_fight_view(self.m_files, match)
        except RuntimeError as error:
            self.skipTest('no graphics: %s' % error)
        before = [list(one.m_position) for one in match.m_fighters]
        free = fight.c_free_camera()
        free.take(match.m_camera.camera())
        game = view.picture()
        self.assertEqual(len(game), 512 * 448 * 4)
        pictures = np.frombuffer(game, 'u1').astype(int), np.frombuffer(
            view.picture(camera=free.camera()), 'u1').astype(int)
        self.assertLess(np.abs(pictures[0] - pictures[1]).mean(), 0.5)
        self.assertNotEqual(view.picture(eyes=0), view.picture(eyes=1))
        self.assertEqual(
            before, [one.m_position for one in match.m_fighters])
        view.m_renderer.set_scale(2)
        self.assertEqual(len(view.picture()), 4 * 512 * 448 * 4)


if __name__ == '__main__':
    unittest.main()
