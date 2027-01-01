"""The two scenes that only the last match has: Cell arrives, and the end.

They are written out in the game (0x2924E0, 0x294EC0) and not in a script. Both
go from one camera film to the next; what happens hangs on the frame of a film.
`fight_view.py` also draws their meshes, `m_meshes`.
"""
import math
import random

from arika.fight.game import c_credits
from arika.fight.native_hit_data import PUSHES
from arika.fight.native_last_data import FILMS, SPEEDS, TARGETS, WAYS
from arika.fight.native_sound_data import LANDS, SPARK, TANK_BREAKS
from arika.fight.nimbus import HOVERING, mount, ride
from arika.fight.scenes import c_veil
from arika.fight.speech import lasts
from arika.fight.tremble import c_trembles
from arika.screens.wish_paths import c_path

CELL, RING = 22, 7
VIEW = 30.0                         # of films that do not tell
ENTER, ENDING = 'ply/p22/voi/enter', 'ply/p22/voi/ending'
MODELS = ('stg/se07/se07p01',), ('stg/se07/se07p02',)
CLEAR, LIGHT = 'clear', 'light'     # how a mesh is mixed in: +0x1CC
BACKWARD = 0.0, 1.0, 0.0, 0.0
HIGH = 0.0, 289.498, 0.0            # above the ring
STANDS, FACES = (0.0, 25.0, 0.0), (0.0, 25.0, 30.0)
ROLL_FILM = 0x4B3740                # behind the credits
PIECES = '_1kawara', 'bar00_Inst6'  # of the stage, which come and go
WAITS, CLEARS, HURRIES = 60, 60, 15
WIDE, LIVES = 10.0, 140              # of a blast: 0x4AD8C0


class c_film:
    """0x1C61D0: a camera that follows its keys."""

    def __init__(self, place, view=VIEW):
        self.m_lasts, *keys = FILMS[place]
        self.m_eye, self.m_target, self.m_roll, self.m_view = (
            c_path.of(one) if one else None for one in keys)
        self.m_same = view              # the angle of the film before

    def at(self, frame):
        roll = 0.0
        if self.m_roll is not None:
            # The game keeps the first part of a quaternion as an angle.
            roll = math.degrees(math.sin(math.radians(
                self.m_roll.at(frame)[0]) / 2))
        view = self.m_same if self.m_view is None else (
            self.m_view.at(frame)[0])
        return (self.m_eye.bend(frame), self.m_target.bend(frame), roll,
                view)


def turned_by(degrees):
    """Three angles as a quaternion: x, then y, then z."""
    (a, b, c), (d, e, f) = zip(*(
        (math.sin(math.radians(one) / 2), math.cos(math.radians(one) / 2))
        for one in degrees))
    return (a * e * f - d * b * c, d * b * f + a * e * c,
            d * e * c - a * b * f, d * e * f + a * b * c)


class c_mesh:
    """One mesh of a scene; `m_on` hangs it to the chest of a fighter."""

    def __init__(self, name, place=(0.0, 0.0, 0.0), turn=(0.0, 0.0, 0.0, 1.0),
                 size=(0.0, 0.0, 0.0), how=CLEAR, on=None):
        self.m_name, self.m_place, self.m_turn = name, place, turn
        self.m_size, self.m_how, self.m_on = size, how, on
        self.m_shown = False


class c_said:
    """A line in a file with several, like `c_speech`."""

    def __init__(self, files, name):
        self.m_files, self.m_name = files, name
        self.m_begins, self.m_line, self.m_left = None, 0, 0

    def say(self, line):
        self.m_begins, self.m_line = self.m_name, line
        self.m_left = lasts(self.m_files, self.m_name, line)

    def step(self):
        self.m_begins = None
        self.m_left = max(0, self.m_left - 1)

    def speaks(self):
        return self.m_left > 0

    def stop(self):
        self.m_begins, self.m_left = None, 0


class _c_last_scene:
    """Films one after the other; `step` is true once all is over.

    `m_sounds` are those of a frame (bank, number), `m_lips` the program that
    Cell's lips begin with.
    """

    SPEAKS, FILM = '', ()
    m_who = None                        # there is no script for anybody

    def __init__(self, files, fighters, pose=None, view=VIEW):
        self.m_fighters, self.m_pose = fighters, pose
        self.m_one, self.m_cell = fighters
        self.m_speech = c_said(files, self.SPEAKS)
        self.m_veil, self.m_white = c_veil(), False
        self.m_meshes, self.m_blasts, self.m_sounds = [], [], []
        self.m_lips, self.m_over = None, False
        self.m_part, self.m_frame, self.m_view = 0, -1, view
        self.m_film = c_film(self.FILM[0], view)
        self.m_gone = set()             # pieces of the stage
        self.m_ways, self.m_trembles = {}, c_trembles()
        self.m_struck = []              # (what breaks, where, which way)
        self.m_landed = []              # sounds: which, how far, where

    def step(self, pressed=False):
        if pressed:
            self.m_speech.stop()
            self.m_over = True
            return True
        self.m_sounds, self.m_lips, self.m_struck = [], None, []
        self.m_landed = []
        for fighter in self.m_fighters:
            fighter.m_sparks, fighter.m_heard = [], []
        self.m_speech.step()
        self.m_veil.step()
        for fighter in self.m_fighters:
            fighter.advance()
        self.m_frame += 1
        getattr(self, self.PARTS[self.m_part])(self.m_frame + 1)
        self._fly()
        self.m_trembles.step()
        if self.m_frame >= self.m_film.m_lasts and not self._stays():
            self._next()
        if self.m_pose:
            self.m_pose()
        ride(self.m_one)
        return self.m_over

    def _fly(self):
        """What was thrown goes on, whatever is shown."""

    def _stays(self):
        """Does the last picture of a film wait for the veil?"""
        return False

    def _next(self):
        self.m_part += 1
        if self.m_part == len(self.PARTS):
            self.m_over = True
            self.m_part -= 1
            return
        self.m_view = self.m_film.at(self.m_film.m_lasts)[3]
        self.m_film, self.m_frame = c_film(
            self.FILM[self.m_part], self.m_view), -1

    def camera(self):
        return self.m_trembles.shaken(self.m_film.at(
            min(max(0, self.m_frame), self.m_film.m_lasts)))

    def dark(self):
        return self.m_veil.m_value

    def white(self):
        return self.m_white

    def letters(self):
        return []

    def _fade(self, way, frames, white=False):
        """0x2C08A0: 1 clears the picture, 2 covers it."""
        self.m_white = white
        self.m_veil.start(way == 2, frames)

    def _put(self, fighter, place, turn=None):
        fighter.m_position, fighter.m_turn = list(place), turn
        fighter.m_angle = 0.0

    def _say(self, line, lips):
        self.m_speech.say(line)
        self.m_lips = lips

    def _way(self, place, frame, which=0):
        """Where a way leads now; `which` tells those on the same one apart."""
        way = self.m_ways.setdefault((place, which), None) or c_way(place)
        self.m_ways[place, which] = way
        return way.at(frame)

    def _grow(self, frame):
        for mesh, place, part in self.m_grows:
            mesh.m_size = tuple(part * one for one in self._way(
                place, frame))


class c_way:
    """0x291730: straight from key to key, but only one key on in a frame."""

    def __init__(self, place):
        self.m_keys, self.m_next = WAYS[place], 0
        self.m_last = self.m_keys[0][1:]

    def at(self, frame):
        if frame >= self.m_keys[self.m_next][0]:
            if self.m_next == len(self.m_keys) - 1:
                return self.m_last              # nothing moves any more
            self.m_next += 1
        if self.m_next:
            (start, *one), (end, *two) = self.m_keys[
                self.m_next - 1:self.m_next + 1]
            part = (frame - start) / (end - start)
            self.m_last = tuple(a + part * (b - a) for a, b in zip(one, two))
        return self.m_last


class c_blast_down:
    """One of the ten blasts with which Cell clears the ground."""

    def __init__(self, place, index):
        way = [b - a for a, b in zip(place, TARGETS[index])]
        far = math.hypot(*way)
        self.m_place, self.m_left = tuple(place), LIVES
        self.m_step = [SPEEDS[index] * one / far for one in way]

    def step(self):
        """Returns where it was."""
        self.m_left, place = self.m_left - 1, self.m_place
        self.m_place = tuple(a + b for a, b in zip(place, self.m_step))
        return place


class c_cell_arrives(_c_last_scene):
    """0x2924E0: he clears a place for the ring, comes down and waits."""

    SPEAKS = ENTER
    FILM = 0x48BB10, 0x48BD30, 0x48BE40, 0x48BFC0, 0x48C210
    PARTS = '_floats', '_shoots', '_bursts', '_lands', '_faces'
    BURSTS = ((-76.72, 81.307, 289.181), (-99.039, 81.307, 261.241),
              (-121.357, 81.307, 233.302), (-143.676, 81.307, 205.362),
              (-165.995, 81.307, 177.422), (-188.313, 81.307, 149.483),
              (-210.51, 81.307, 122.263), (-232.706, 81.307, 95.043),
              (-256.009, 81.307, 65.871))
    AFTER = 0, 10, 20, 30, 40, 50, 60, 80, 90       # 0x48CC60
    SPARKS = 23                         # of the hit that motion 57, 2 has

    def __init__(self, files, fighters, pose=None, view=VIEW, bone=None,
                 strike=None):
        """`bone` tells where a place on a bone of a fighter is, `strike` what
        a ball meets on its way."""
        super().__init__(files, fighters, pose, view)
        self.m_strike, self.m_broken = strike or (lambda *_: ()), set()
        self.m_bone = bone or (lambda fighter, *_: fighter.m_position)
        self.m_one.m_hidden, self.m_cell.m_hidden = True, False
        rings = [c_mesh('KkAA', (20.514, 307.089, -10.332),
                        (0.0301, 0.9115, 0.2362, 0.3353)),
                 c_mesh('KkAB', (2.645, 300.191, -11.194),
                        (0.0291, 0.9088, 0.2722, 0.3148))]
        self.m_grows = list(zip(rings, (0x48C530, 0x48C6F0), (0.1, 0.1)))
        self.m_bursts = [c_mesh('KkBA', place, (0.0, 0.8820, 0.0, 0.4713))
                         for place in self.BURSTS]
        self.m_meshes = rings + self.m_bursts
        self.m_shots = 0
        self.m_gone = {'_1kawara'}
        self._put(self.m_cell, HIGH)
        self.m_veil.m_value, self.m_white = 1.0, True

    def _floats(self, frame):
        if self.m_frame == 0:
            self._fade(1, 30, True)
            self.m_cell.play(57, 2)
            return
        self._put(self.m_cell, self._way(0x48C230, frame))

    def _shoots(self, frame):
        for mesh, _way, _part in self.m_grows:
            mesh.m_shown = True
        self._grow(frame)
        self._put(self.m_cell, HIGH, turned_by(self._way(0x48C310, frame)))
        if self.m_shots < len(SPEEDS):
            if self.m_shots or self.m_cell.m_action.m_state[
                    'sample_time'] * 60 >= 81:
                if not self.m_shots:
                    self.m_sounds.append((2, 0x2E))
                self.m_blasts.append(c_blast_down(self.m_bone(
                    self.m_cell, 'LForearm', (4.0, 0.0, 0.0)), self.m_shots))
                self.m_shots += 1
        if frame == 50:
            self._fade(2, 10)

    def _fly(self):
        """0x2AE540, 0x2AF1C0: seven of the ten break a tank."""
        flying = []
        for blast in self.m_blasts:
            met = [(one, spot) for one, spot in self.m_strike(
                blast.step(), blast.m_place, WIDE)
                if one.m_control not in self.m_broken or (
                    one.m_control is None)]
            for one, spot in met:
                self.m_cell.m_sparks.append((
                    SPARK, self.SPARKS, 0, spot, 1.0, 0.0))
                if one.m_control is not None:
                    self.m_landed.append((*TANK_BREAKS, spot))
                    self.m_broken.add(one.m_control)
                    self.m_struck.append((
                        one.m_control, spot, tuple(blast.m_step),
                        PUSHES[0][0]))
                self.m_landed.append((*LANDS, spot))
            if not met and blast.m_left > 0:
                flying.append(blast)
        self.m_blasts = flying

    def _stays(self):
        return self.m_part == 1 and (
            self.m_frame == self.m_film.m_lasts or self.m_veil.busy())

    def _next(self):
        if self.m_part == 1:
            self._fade(1, 10)
            self.m_shots = len(SPEEDS)
            for mesh, _way, _part in self.m_grows:
                mesh.m_shown = False
            self.m_gone.add('bar00_Inst6')
        elif self.m_part == 2:
            for mesh in self.m_bursts:
                mesh.m_shown = False
            self.m_gone.discard('bar00_Inst6')
        super()._next()

    def _bursts(self, frame):
        for index, (mesh, after) in enumerate(zip(self.m_bursts, self.AFTER)):
            mesh.m_shown = True
            if frame >= after:
                mesh.m_size = tuple(0.1 * one for one in self._way(
                    0x48C850, frame - after, index))

    def _lands(self, frame):
        if self.m_frame == 0:
            self.m_cell.play(57, 3)
            self._say(0, 4)
        self._put(self.m_cell, self._way(0x48C8D0, frame), BACKWARD)
        if frame == 60:
            self.m_cell.play(57, 4)
            self.m_sounds.append((2, 0x0C))

    def _faces(self, frame):
        if self.m_frame == 0:
            self._put(self.m_cell, STANDS)
            self.m_one.m_hidden = False
            self.m_one.play(736, 2)
        self._put(self.m_one, self._way(0x48CA30, frame))
        if frame == 70:
            self.m_cell.play(57, 6)
        elif frame == 100:
            self.m_one.play(57, 0)
            self.m_sounds.append((2, 0x0C))
        elif frame == 140:
            self._fade(2, 30)


class c_ending(_c_last_scene):
    """0x294EC0: Cell has lost, and takes the whole place with him."""

    SPEAKS = ENDING
    FILM = 0x48CE90, 0x48D0D0, 0x48D2C0, 0x48D480, 0x48D680
    PARTS = '_kneels', '_stands_there', '_goes_on', '_swells', '_bursts'
    LATER = 10, 55, 88, 100, 111, 115               # 0x48DD70
    BLOWS = 80, 79, 79, 80, 79, 79, 80              # 0x48D9C6
    CHICHI = 10

    def __init__(self, files, fighters, pose=None, view=VIEW,
                 chooser=random):
        super().__init__(files, fighters, pose, view)
        self.m_one.m_hidden, self.m_cell.m_hidden = True, False
        lean = (-0.1132, 0.0, 0.0, 0.9936)
        burst = [c_mesh('BlAA', (0.0, 31.0, 0.0), lean, how=LIGHT),
                 c_mesh('BlBA', (0.0, 31.0, 0.0), lean, how=LIGHT),
                 c_mesh('KkCA', (0.064, 333.881, 1261.972), lean)]
        self.m_burst = burst
        self.m_grows = list(zip(burst, (0x48D950, 0x48DA70, 0x48DB60),
                                (0.1, 0.1, 1.0)))
        # The game draws two of the angles wider than the third (0x293FB0).
        self.m_beams = [c_mesh('e00092', turn=turned_by([
            chooser.uniform(-180, 180) for _axis in range(3)]),
            size=(7.5, 50.0, 1.0), how=LIGHT, on=1) for _each in range(10)]
        self.m_meshes = self.m_beams + burst
        self.m_blows = None
        self._put(self.m_cell, STANDS)
        self.m_veil.m_value = 1.0

    def _kneels(self, frame):
        if self.m_frame == 0:
            self._fade(1, 30)
            self.m_cell.play(51, 3)
        if frame == 60:
            self._say(0, 0)

    def _stands_there(self, frame):
        if self.m_frame == 0:
            self.m_one.m_hidden = False
            self.m_one.play(51, 1)
            self._put(self.m_one, FACES, BACKWARD)
        if frame == 63:
            self._say(2, 2)

    def _goes_on(self, frame):
        if self.m_frame == 0:
            self.m_cell.play(51, 4)
        if frame == 2:
            self._say(3, 3)

    def _swells(self, frame):
        if self.m_frame == 0:
            self.m_cell.play(51, 6)
        self._put(self.m_one, self._way(0x48D760, frame), BACKWARD)
        if frame == 51:
            self._say(1, 1)
        elif frame == 60:
            self.m_one.play(737, 0)
            self.m_sounds.append((2, 0x0A))
        self._shine(0, (7, 65, 80, 110), frame)

    def _shine(self, first, frames, now):
        for beam, frame in zip(self.m_beams[first:], frames):
            beam.m_shown = beam.m_shown or now >= frame

    def _bursts(self, frame):
        one, number = self.m_one, self.m_one.m_moves.m_number
        if self.m_frame == 0:
            one.m_stance = HOVERING
            mount(one)
            one.play(*((401, 0) if number == self.CHICHI else (121, 4)))
            for mesh in self.m_burst:
                mesh.m_shown = True
        if not one.m_hidden:
            self._put(one, self._way(0x48D830, frame))
        self._grow(frame)
        self._shine(4, self.LATER, frame)
        if frame == 85 and number != self.CHICHI:
            one.play(121, 3, 0.17)
        elif frame == 120:
            self.m_veil.m_value = 1.0
            self._fade(1, 10, True)
        elif frame == 160 and number == self.CHICHI:
            self.m_sounds.append((2, 0x08))
        elif frame == 180 and number == self.CHICHI:
            one.m_hidden, one.m_position[1] = True, 0.0
            self.m_trembles.start(6, 2.0)
        elif frame == 292:
            self._fade(2, 30, True)
        if frame >= 214 and not (frame - 214) % 4 and (
                (frame - 214) // 4 < len(self.BLOWS)):
            self.m_sounds.append((2, self.BLOWS[(frame - 214) // 4]))


class c_finale:
    """App 17: the ending, then the credits while the camera looks around."""

    m_who = None

    def __init__(self, files, fighters, pose=None, known=()):
        self.m_scene, self.m_known = c_ending(files, fighters, pose), known
        self.m_credits, self.m_film = None, None
        self.m_wait = self.m_left = self.m_age = 0
        self.m_veil, self.m_white = c_veil(), True
        self.m_hurries = False

    def step(self, pressed=False):
        """True once all is over; a button ends it early."""
        if pressed and not self.m_hurries:
            self.m_hurries, self.m_white = True, False
            self.m_veil.m_value = 0.0
            self.m_veil.start(True, HURRIES)
        if self.m_hurries:
            self.m_veil.step()
            if not self.m_veil.busy():
                self.m_scene.m_speech.stop()
                return True
        if self.m_credits is not None:
            self.m_age += 1
            if not self.m_hurries:
                self.m_veil.step()
            self.m_credits.step()
            return self.m_credits.m_over
        if not self.m_scene.m_over:
            self.m_scene.step()
        else:
            self.m_wait += 1
            if self.m_wait >= WAITS:
                self.m_credits = c_credits(self.m_known)
                self.m_film = c_film(ROLL_FILM, self.m_scene.m_view)
                self.m_veil.m_value = 1.0
                self.m_veil.start(False, CLEARS)
                for fighter in self.m_scene.m_fighters:
                    fighter.m_hidden = True
        return False

    @property
    def m_speech(self):
        return self.m_scene.m_speech

    @property
    def m_lips(self):
        return self.m_scene.m_lips

    @property
    def m_sounds(self):
        return self.m_scene.m_sounds if self.m_credits is None else []

    @property
    def m_meshes(self):
        return self.m_scene.m_meshes if self.m_credits is None else []

    m_blasts, m_struck, m_landed, m_gone = (), (), (), frozenset()

    def camera(self):
        return self.m_scene.camera() if self.m_film is None else (
            self.m_film.at(min(self.m_age, self.m_film.m_lasts)))

    def white(self):
        return not self.m_hurries and (
            self.m_scene.m_white if self.m_credits is None else (
                self.m_credits.m_left is None))

    def dark(self):
        if self.m_hurries:
            return self.m_veil.m_value
        return self.m_scene.dark() if self.m_credits is None else max(
            self.m_veil.m_value, self.m_credits.shade())

    def letters(self):
        return [] if self.m_credits is None else self.m_credits.letters()
