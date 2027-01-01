"""The way to the other area of a stage: when, how, and where one arrives."""
import math
import os
import random
import struct
from pathlib import Path
from types import SimpleNamespace
import unittest

from arika.stage import stage_areas as areas
from arika.fight.fight_camera import c_fight_camera

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')
GROUND, AIR = 0, 1


class c_body:
    """As much of a fighter as the scene asks for."""

    def __init__(self, place, lasts=40):
        self.m_position, self.m_last = list(place), list(place)
        self.m_speed, self.m_pull = [0.0] * 3, [0.0] * 3
        self.m_angle = self.m_last_angle = self.m_tumble = 0.0
        self.m_stance, self.m_state, self.m_attack = AIR, areas.ATTACK, None
        self.m_lasts, self.m_log, self.m_sparks = lasts, [], []
        self.m_carried = self.m_slammed = self.m_mirrored = False
        self.m_turn, self.m_clouds, self.m_combo = None, [], 1
        self.m_standing, self.m_moves = 0.0, SimpleNamespace(
            m_height=6.0, m_number=1)
        self.m_action = SimpleNamespace(frame=0, m_finished=False)

    def halt(self):
        self.m_speed, self.m_pull = [0.0] * 3, [0.0] * 3

    def advance(self):
        self.m_action.frame += 1
        self.m_action.m_finished = self.m_action.frame >= self.m_lasts

    def drift(self, _floor=True):
        for axis in range(3):
            self.m_position[axis] += self.m_speed[axis]
            self.m_speed[axis] += self.m_pull[axis]

    def step(self, _buttons):
        self.drift()

    def play(self, slot, index=0, blend=0.0):
        self.m_action = SimpleNamespace(frame=0, m_finished=False)
        self.m_log.append(('play', slot, index))

    def enter(self, state, _argument=None):
        self.m_state = state
        self.m_log.append(('state', state))

    def shout(self, blow):
        self.m_log.append(('shouts', blow))

    def sound(self, number):
        self.m_log.append(('own', number))

    def keep_safe(self, _frames):
        pass

    def face(self):
        x, _y, z = (b - a for a, b in zip(
            self.m_position, self.m_other.m_position))
        self.m_angle = math.atan2(x, z)


def pair(one=(-8.0, 60.0, 0.0), two=(8.0, 60.0, 0.0), lasts=40):
    out = c_body(one, lasts), c_body(two, lasts)
    out[0].m_other, out[1].m_other = out[::-1]
    return out


def hit(kind=6, rise=-60, turn=0):
    return SimpleNamespace(m_kind=kind, m_rise=rise, m_turn=turn)


class c_rule_tests(unittest.TestCase):
    def _asks(self, area, blow, stage=4, floors=(8, 8), **more):
        one, two = pair()
        for name, value in more.items():
            setattr(two, name, value)
        return areas.sends_away(stage, area, blow, one, two, lambda who: (
            floors[who is two]))

    def test_down_through_the_open_ground(self):
        self.assertTrue(self._asks(0, hit()))
        self.assertTrue(self._asks(0, hit(7, -45)))
        self.assertFalse(self._asks(0, hit(6, -44)))
        self.assertFalse(self._asks(0, hit(12)))
        self.assertFalse(self._asks(0, hit(), floors=(8, 0)))   # over a roof
        self.assertFalse(self._asks(0, hit(), floors=(0, 8)))

    def test_and_up_again(self):
        self.assertTrue(self._asks(1, hit(12, 45), floors=(0, 0)))
        self.assertFalse(self._asks(1, hit(6, 44)))
        self.assertFalse(self._asks(1, hit()))

    def test_only_a_first_hit_and_once(self):
        self.assertTrue(self._asks(0, hit(), m_stance=GROUND))
        self.assertFalse(self._asks(0, hit(), m_combo=2))
        self.assertFalse(self._asks(0, hit(), m_carried=True))
        self.assertFalse(self._asks(0, hit(), m_slammed=True))
        self.assertFalse(self._asks(0, hit(), stage=1))

    def test_over_the_edge(self):
        def asks(x, z, angle, kind=6, area=0, turn=0):
            one, two = pair(two=(x, 40.0, z))
            one.m_angle = angle
            return areas.sends_away(3, area, hit(kind, 0, turn), one, two,
                                    lambda _who: 0)
        self.assertTrue(asks(310.0, 0.0, math.pi / 2))
        self.assertFalse(asks(310.0, 0.0, -math.pi / 2))    # back inside
        self.assertFalse(asks(299.0, 0.0, math.pi / 2))
        self.assertTrue(asks(0.0, -310.0, 0.0, turn=180))
        self.assertFalse(asks(310.0, 0.0, math.pi / 2, kind=12))
        self.assertFalse(asks(310.0, 0.0, math.pi / 2, area=1))

    def test_which_blows(self):
        def follows(armour=0, revives=False, beaten=(False, False), **one):
            one = {'m_state': areas.ATTACK, 'm_dashed': True, **one}
            return areas.may_follow(
                SimpleNamespace(beaten=lambda: beaten[0], **one),
                SimpleNamespace(
                    beaten=lambda: beaten[1], revives=lambda: revives,
                    m_skills=SimpleNamespace(m_armour=armour)))
        self.assertTrue(follows())
        self.assertFalse(follows(m_dashed=False))
        self.assertTrue(follows(m_state=areas.HOMES_HARD))
        self.assertFalse(follows(m_state=26))
        self.assertFalse(follows(armour=2))
        self.assertFalse(follows(revives=True))
        self.assertFalse(follows(beaten=(False, True)))


class c_way_tests(unittest.TestCase):
    def _run(self, area, **more):
        one, two = pair(**more)
        way = areas.c_area_change(one, two, area, c_fight_camera((one, two)))
        for frame in range(600):
            if way.step():
                return one, two, way, frame
        self.fail('it never ends')

    def test_both_land_side_by_side(self):
        for area in (0, 1):
            one, two, way, _frame = self._run(area)
            self.assertEqual(way.m_area, 1 - area)
            self.assertAlmostEqual(math.dist(
                one.m_position[::2], two.m_position[::2]), 16.0, 4)
            self.assertEqual(two.m_state, areas.HIT)
            self.assertTrue(two.m_carried)

    def test_the_quarter_tells_where(self):
        for x, z, line in ((-5, -5, 0), (5, -5, 1), (-5, 5, 2), (5, 5, 3)):
            one, _two, _way, _frame = self._run(
                0, one=(x - 2.0, 60.0, z), two=(x, 60.0, z))
            ax, _az, bx, _bz = areas.LINES[1][line]
            self.assertLess(abs(one.m_position[0] - (ax + bx) / 2), 8.001)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_code_tests(unittest.TestCase):
    def test_every_frame_of_the_way(self):
        from area_oracle import c_native_way
        elf = Path(ELF).read_bytes()
        chooser = random.Random(4)
        for area in (0, 1) * 10:
            places = [(chooser.uniform(-300, 300), chooser.uniform(20, 90),
                       chooser.uniform(-300, 300)) for _each in range(2)]
            lasts = chooser.randrange(5, 60)
            with self.subTest(area=area, places=places, lasts=lasts):
                self._compare(c_native_way(elf, area, places, lasts),
                              area, places, lasts)

    def test_the_questions(self):
        from area_oracle import c_native_way
        elf, chooser = Path(ELF).read_bytes(), random.Random(5)
        seen = {}
        for stage, area in ((4, 0), (4, 1), (3, 0), (3, 1)):
            native = c_native_way(elf, area, ((0.0,) * 3,) * 2, 9, stage)
            for _time in range(300):
                far, way = chooser.uniform(280, 345), chooser.uniform(-3, 3)
                place = far * math.sin(way), 40.0, far * math.cos(way)
                one, two = pair(two=place)
                native.m_moves[native.m_people[1]][0] = list(place)
                one.m_angle = max(-math.pi, min(
                    math.pi, way + chooser.gauss(0, 1)))
                blow = hit(chooser.choice((5, 6, 6, 7, 12)),
                           chooser.choice((-70, -45, -44, 0, 44, 45, 70)),
                           chooser.choice((0, 0, 90, 180, -45)))
                two.m_combo = chooser.choice((1, 1, 1, 2, 5))
                flags = chooser.choice((0, 0, 0, 0, 4, 0x20, 0x18))
                two.m_slammed = bool(flags & 4)
                two.m_carried = bool(flags & 0x20)
                floors = [chooser.choice((8, 8, 0x58, 0x50))
                          for _each in range(2)]
                data = bytearray(64)
                data[0], data[11] = blow.m_kind, blow.m_rise & 0xFF
                data[24:26] = struct.pack('<h', blow.m_turn)
                ours = areas.sends_away(
                    stage, area, blow, one, two,
                    lambda who, floors=floors, two=two: floors[who is two])
                self.assertEqual(ours, bool(native.asks(
                    stage, bytes(data), one.m_angle, two.m_combo, flags,
                    floors)), (stage, area, vars(blow), place, one.m_angle,
                               two.m_combo, flags, floors))
                seen.setdefault((stage, area), set()).add(ours)
        self.assertEqual(seen, {(4, 0): {False, True}, (4, 1): {False, True},
                                (3, 0): {False, True}, (3, 1): {False}})

    def test_the_film(self):
        """Stage 3: what both do, the camera, and the models of the film."""
        from area_oracle import c_native_way
        elf, chooser = Path(ELF).read_bytes(), random.Random(3)
        for number in range(6):
            way = chooser.uniform(-math.pi, math.pi)
            places = [(far * math.sin(way), 40.0, far * math.cos(way))
                      for far in (295.0, 310.0)]
            behind = bool(number % 2)
            with self.subTest(places=places, behind=behind):
                native = c_native_way(elf, 0, places, 40, 3, behind)
                one, two = pair(*places)
                one.m_mirrored = behind
                camera, given = c_fight_camera((one, two)), []
                takes = camera.take_over
                camera.take_over = lambda view, takes=takes, given=given: (
                    given.append(view), takes(view))
                native.begin()
                self._film(native, areas.c_area_film(
                    one, two, 0, camera), one, two, given)

    def _film(self, native, film, one, two, given):
        one.m_log, two.m_log = [], []
        for frame in range(300):
            log, over = native.step(), film.step()
            for who, fighter in enumerate((one, two)):
                self.assertEqual(
                    [entry for entry in fighter.m_log if (
                        entry[0] in ('play', 'state'))],
                    [(entry[0], *entry[2:4]) for entry in log if entry[0] in (
                        'play', 'state') and entry[1] == who], frame)
            self.assertEqual(
                [entry for entry in one.m_log if entry[0] in (
                    'own', 'shouts')],
                [entry for entry in log if entry[0] in ('own', 'shouts')])
            self.assertEqual([entry[2] for entry in log if (
                entry[0] == 'thud')], [cue for _bank, cue in film.m_sounds])
            one.m_log, two.m_log = [], []
            if frame >= 241 and not over:
                # At its last keys the game takes what lies on the stack.
                self.assertGreater(film.dark(), 0.89)       # all is white
                continue
            for mine, wanted in zip((one, two), native.places()):
                for a, b in zip(mine.m_position, wanted):
                    self.assertAlmostEqual(a, b, delta=0.02, msg=str(frame))
            if over:
                self.assertEqual(frame, 243)
                for ours, theirs in zip(given[0], native.view()):
                    for a, b in zip(ours, theirs):
                        self.assertAlmostEqual(a, b, delta=0.02)
                return
            if film.m_phase != 'falls' or frame < 3:
                continue
            for who, fighter in enumerate((one, two)):
                for a, b in zip(fighter.m_turn, native.bone(who)):
                    self.assertAlmostEqual(a, b, 2, (frame, who))
            nodes = native.nodes()
            self.assertFalse(nodes['_1ksea'][0])
            for mesh in film.m_meshes:
                _shown, place, _turn, size = nodes[mesh.m_name]
                for ours, theirs in ((mesh.m_place, place),
                                     (mesh.m_size, size)):
                    if mesh.m_name == 'WiAA' and ours is mesh.m_size:
                        continue                # that of its model
                    for a, b in zip(ours, theirs):
                        self.assertAlmostEqual(a, b, delta=0.02, msg=(
                            frame, mesh.m_name))
        self.fail('it never ends')

    def _compare(self, native, area, places, lasts):
        one, two = pair(*places, lasts)
        camera = c_fight_camera((one, two))
        native.begin()
        way = areas.c_area_change(one, two, area, camera)
        one.m_log, two.m_log = [], []
        for frame in range(400):
            log = native.step()
            over = way.step()
            asked = [[entry for entry in log if entry[0] in (
                'play', 'state') and entry[1] == who] for who in (0, 1)]
            mine = [[(kind, who, *rest) for kind, *rest in fighter.m_log if (
                kind != 'own')] for who, fighter in enumerate((one, two))]
            self.assertEqual(mine, asked, frame)
            self.assertEqual(
                [entry[2] for entry in log if entry[0] == 'thud'],
                [number for _bank, number in way.m_sounds], frame)
            one.m_log, two.m_log = [], []
            if over:
                return
            for mine, wanted in zip((one, two), native.places()):
                if mine.m_state == areas.HIT:   # it goes on by itself
                    continue
                for a, b in zip(mine.m_position, wanted):
                    self.assertAlmostEqual(a, b, delta=0.02, msg=str(frame))
        self.fail('it never ends')


@unittest.skipUnless(DATA, 'needs SDBZ_EU_BETA_DATA')
class c_match_tests(unittest.TestCase):
    def _match(self, stage):
        from arika.formats.dat import Archive
        from arika.fight.fight import c_fight, needed
        folder, files = Path(DATA), {}
        wanted = set(needed(stage, (1, 2)))
        self.assertIn('stg/s%02d/s%02db.stg' % (stage, stage), wanted)
        archive = Archive(str(folder / 'INFO.DAT'), str(folder / 'GAME.DAT'))
        with open(folder / 'GAME.DAT', 'rb') as data:
            for entry in archive.entries:
                if entry.name in wanted:
                    data.seek(entry.offset)
                    files[entry.name] = data.read(entry.size)
        match = c_fight(files, stage, (1, 2))
        self._fights(match)
        return match

    @staticmethod
    def _fights(match):
        while match.m_rounds.m_phase != 'fight' or (
                match.m_fighters[0].m_held):
            match.step()

    def _plays(self, match, places, buttons):
        """Both stand there; who presses what gets which area?"""
        for fighter, (x, z) in zip(match.m_fighters, places):
            fighter.m_position = [x, fighter.m_position[1], z]
            fighter.m_last = list(fighter.m_position)
        for frame in range(400):
            match.step((buttons[frame] if frame < len(buttons) else 0, 0))
            if frame > 60 and match.m_leaves is None:
                break
        return match.m_area

    def test_with_the_buttons_of_a_player(self):
        """Who is thrown out stands on the ground before."""
        from arika.fight.fighter import GUARD, HEAVY, LIGHT
        match = self._match(3)
        homes = [0] * 4 + [GUARD | HEAVY] * 3
        for far, area in ((280.0, 0), (320.0, 1)):
            match.restart()
            self._fights(match)
            self.assertEqual(self._plays(
                match, ((0.0, far - 45), (0.0, far)), homes), area)
        match = self._match(4)
        for button, first, area in ((HEAVY, 0, 1), (LIGHT, 0, 0),
                                    (LIGHT, 1, 0), (HEAVY, 1, 1)):
            match.restart()
            match.m_area = first
            match.m_walls, match.m_things = match.m_grounds[first]
            match._begin()
            self._fights(match)
            way = 4 if match.m_fighters[0].m_mirrored else 8
            dash = [0] * 3 + [way] * 3 + [0] * 3 + [way] * 6 + [
                way | button] * 3
            self.assertEqual(self._plays(
                match, ((80.0, 60.0), (120.0, 60.0)), dash), area)

    def test_over_the_edge_of_a_match(self):
        from arika.fight.fighter import HEAVY
        match = self._match(3)
        one, two = match.m_fighters
        blow = next(hit for hits in match.m_hits[1].m_hits.values()
                    for hit in hits if hit.m_kind == 6 and not hit.m_turn)
        for fighter, x in ((one, 302.0), (two, 316.0)):
            fighter.m_position = [x, 40.0, 60.0]
            fighter.m_last, fighter.m_stance = [x, 40.0, 60.0], AIR
        one.m_angle = math.pi / 2
        one.m_state, one.m_seen = 20, [(HEAVY, 0), (0, 0), (0, 0)]
        one.enter(areas.ATTACK)
        two.take(blow, one, one.m_angle)
        match._leave_area()
        self.assertTrue(match.white())
        for _frame in range(600):
            match.step()
            if match.m_leaves is None and not one.m_state and (
                    not two.m_state):
                break
        self.assertEqual(match.m_area, 1)
        for fighter in (one, two):
            self.assertTrue(fighter.m_grounded)
            self.assertIsNone(fighter.m_turn)
        self.assertFalse(match.white())

    def test_a_match_goes_there_and_back(self):
        from arika.fight.fighter import HEAVY
        match = self._match(4)
        one, two = match.m_fighters
        blow = next(hit for hits in match.m_hits[1].m_hits.values()
                    for hit in hits if hit.m_kind == 6)
        first = match.m_walls
        for area, rise in ((1, -60), (0, 60)):
            for fighter, x in ((one, 22.0), (two, 38.0)):
                fighter.m_position = [x, 60.0, 20.0]
                fighter.m_last, fighter.m_stance = [x, 60.0, 20.0], AIR
            one.m_state, one.m_seen = 20, [(HEAVY, 0), (0, 0), (0, 0)]
            one.enter(areas.ATTACK)             # out of a dash
            blow.m_rise = rise
            two.take(blow, one, one.m_angle)
            self.assertTrue(two.m_sent)
            match._leave_area()
            self.assertFalse(match.pauses())
            for _frame in range(600):
                match.step()
                if match.m_leaves is None and not one.m_state and (
                        not two.m_state):
                    break
            else:
                self.fail('they never stand again')
            self.assertEqual(match.m_area, area)
            self.assertEqual(match.m_walls is first, not area)
            for fighter in (one, two):
                self.assertTrue(fighter.m_grounded)
                self.assertAlmostEqual(fighter.m_position[1], 15.7, 1)
                self.assertFalse(fighter.m_carried)
            match._begin()                      # another round stays there
            self.assertEqual(match.m_area, area)
            one, two = match.m_fighters
            while match.m_rounds.m_phase != 'fight' or one.m_held:
                match.step()
        match.m_area = 1
        match.restart()
        self.assertEqual(match.m_area, 0)
        self.assertIs(match.m_walls, first)


if __name__ == '__main__':
    unittest.main()
