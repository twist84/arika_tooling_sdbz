"""Stages with two areas, and the blow that sends both to the other one.

A blow out of a dash, or the heavy homing attack, asks the stage (0x1CC954,
0x2AD780) whether it throws the opponent out of the area. If so, both leave
the match for a scene (state 59, 0x1E5EE0) and go on in the other area. Stage 4
goes down through the open ground and up again (0x252BC0, 0x256D80). At the
edge of stage 3 both fall past the sea to another place (0x279850, 0x27E0F0).
"""
import math

from arika.fight.fight_camera import wrap
from arika.fight.fighter_reactions import OFF_FLOOR
from arika.fight.fighter_throws import HELD, THROWN
from arika.fight.native_sound_data import EFFECT
from arika.fight.last_fight import c_film, c_mesh, c_way, turned_by
from arika.fight.nimbus import ride
from arika.fight.scenes import c_scene_camera, c_veil

# The letters of their files; stage 5 has two looks (`ruin.py`).
AREAS = {3: 'ab', 4: 'ab', 5: 'aa'}
AIR, FALL, JUMP, HIT = 1, 34, 15, 36
ATTACK, HOMES_HARD = 53, 27
KNOCKED = 6, 7                          # kinds of hits that throw one far
LAUNCHED_HIGH = 12
OPEN = 0x8                              # a floor that one falls through
STEEP = 45                              # degrees
FAR_OUT, REACH, OUTSIDE = 300.0, 60.0, 345.0    # of stage 3
UPSIDE = 458                            # the motion of who is thrown
DIVES, APART = 735, 8.0
FADES, WAITS = 10, 5
DUST, DUSTS = 15, 3
GOLDEN = 0.9921569, 0.9333333, 0.08627451, 1.0      # like the clouds
LANDS_ON = 9.7                          # the ground; both ask below 10
# 0x486CF0, 0x486D70: a line for each quarter of the stage, by the area that
# one comes to; both stand to the sides of its middle.
LINES = {
    1: ((-237.9, -87.2, -207.5, -87.2), (199.9, -196.6, 229.9, -196.3),
        (-169.0, 298.8, -139.9, 298.8), (84.9, 128.0, 114.9, 128.0)),
    0: ((-225.6, -67.0, -195.7, -67.0), (118.4, -102.4, 148.6, -102.4),
        (-65.8, 243.0, -35.7, 243.8), (230.6, 84.1, 260.9, 84.7))}


def sends_away(stage, area, hit, one, two, floor):
    """0x252BC0: does the stage let `one` throw `two` out with this hit?

    `floor(fighter)` has the flags of the ground below somebody. The hit counts
    for the combo already.
    """
    if stage not in SCENES or two.m_carried or two.m_slammed or (
            two.m_combo != 1):                      # only a first hit
        return False
    if stage == 3:                              # 0x279850
        return area == 0 and hit.m_kind in KNOCKED and over_the_edge(
            two.m_position, one.m_angle - math.radians(hit.m_turn))
    if area == 0:
        return hit.m_kind in KNOCKED and hit.m_rise < 1 - STEEP and all(
            floor(fighter) & OPEN for fighter in (two, one))
    return hit.m_kind in (*KNOCKED, LAUNCHED_HIGH) and hit.m_rise >= STEEP


def over_the_edge(place, angle):
    x, _y, z = place
    return math.hypot(x, z) > FAR_OUT and math.hypot(
        x + REACH * math.sin(angle), z + REACH * math.cos(angle)) > OUTSIDE


def may_follow(one, two):
    """0x2AD780: only after a blow out of a dash, or the heavy homing one."""
    if one.beaten() or two.beaten() or two.m_skills.m_armour & 3 or (
            two.revives()):
        return False
    return one.m_state == HOMES_HARD or (
        one.m_state == ATTACK and one.m_dashed)


def look_at(fighter, share):
    """0x301B20: turns to the opponent by a share of the way."""
    x, y, z = (b - a for a, b in zip(
        fighter.m_position, fighter.m_other.m_position))
    pitch, yaw = math.atan2(-y, math.hypot(x, z)), math.atan2(x, z)
    fighter.m_tumble += share * (pitch - fighter.m_tumble)
    fighter.m_angle = wrap(
        fighter.m_angle + share * wrap(yaw - fighter.m_angle))


class c_area_change:
    """0x255D40, 0x256550: down, or up, and how both arrive.

    `step` is true once the match goes on. `m_area` is the area shown, which
    whoever plays this has to follow.
    """

    m_meshes, m_gone = (), ()           # what the scene has of its own
    m_blasts = ()
    SOUNDS = 'stg/s04/s04'

    def __init__(self, one, two, area, camera, pose=None):
        self.m_one, self.m_two, self.m_area = one, two, area
        self.m_down, self.m_match = area == 0, camera
        self.m_pose, self.m_camera = pose, None
        self.m_veil = c_veil()
        self.m_veil.m_value = self.m_veil.m_goal = 0.0
        self.m_place = tuple(two.m_position)
        self.m_left = two.m_position[0] <= one.m_position[0]
        self.m_phase, self.m_frames = 'strikes', 0
        self.m_sounds = []
        for fighter in (one, two):
            fighter.m_unwalled = fighter.m_rising = True
            fighter.keep_safe(200)
            fighter.m_stop, fighter.m_stops, fighter.m_later = 0, [], None
        two.enter(HELD)
        two.m_attack = None
        two.play(UPSIDE, blend=0.02)

    def step(self):
        self.m_sounds = []
        for fighter in (self.m_one, self.m_two):
            fighter.m_last = list(fighter.m_position)
            fighter.m_last_angle = fighter.m_angle
            fighter.m_sparks, fighter.m_heard, fighter.m_news = [], [], []
        over = getattr(self, '_' + self.m_phase)()
        self.m_veil.step()
        (self.m_camera or self.m_match).step()
        if self.m_pose:
            self.m_pose()
        return bool(over)

    # -- out of the area ----------------------------------------------------

    def _strikes(self):
        """The blow goes on until the other one is through."""
        self._move(self.m_one)
        two, way = self.m_two, -1 if self.m_down else 1
        two.halt()
        two.m_speed[1], two.m_stance = 3.5 * way, AIR
        self._move(two)
        height = two.m_position[1]
        if height < LANDS_ON if self.m_down else height > 100.0:
            if self.m_down:
                self._breaks_through(two)
            self.m_phase = 'watches'
            self.m_camera = c_scene_camera(self.m_match.camera())

    def _watches(self):
        if self.m_frames == 0:
            self._films()
        self.m_frames += 1
        one = self.m_one
        self._move(one)
        self._move(self.m_two)
        if one.m_action.m_finished:
            one.play(DIVES, blend=0.02 if self.m_down else 0.17)
            self.m_phase = 'gathers'
            self._gathers(False)                # still in this frame

    def _films(self):
        """The camera goes above the hole, or looks up."""
        eye, target, _roll, _view = self.m_camera.camera()
        x, y, z = self.m_two.m_position
        if self.m_down:
            self.m_camera.go('eye', self._behind(eye, target), 120)
            self.m_camera.go('target', (x, y, z), 120)
            self.m_camera.go('view', [45.0], 120)
        else:
            self.m_camera.go('target', (x, y + 20.0, z), 0)
            self.m_camera.go('target', (x, y + 100.0, z), 100)
            self.m_camera.go('view', [20.0], 120)

    def _behind(self, eye, target):
        """55 up and 50 back, as the camera looks at first."""
        way = [a - b for a, b in zip(eye, target)]
        flat = math.hypot(way[0], way[2]) or 1e-6
        far = math.hypot(flat, way[1])
        sine, cosine = way[1] / far, flat / far
        along = (50 * cosine - 55 * sine) / flat
        return (eye[0] + along * way[0], eye[1] + 50 * sine + 55 * cosine,
                eye[2] + along * way[2])

    def _gathers(self, both=True):
        one = self.m_one
        self._move(one)
        if both:
            self._move(self.m_two)
        if self.m_down:
            look_at(one, 0.1)
        if one.m_action.frame < 5:
            return
        one.halt()
        one.m_speed[1] = -2.5 if self.m_down else 2.5
        one.m_stance = AIR
        one.play(421 if self.m_down else 420, 1, 0.17)
        one.sound(8)
        self.m_phase = 'follows'
        self._follows(False)

    def _follows(self, both=True):
        one = self.m_one
        self._chase(both)
        if self.m_down and one.m_position[1] < LANDS_ON:
            self._breaks_through(one)
            self.m_phase, self.m_frames = 'waits', 0
        elif not self.m_down and one.m_position[1] > 150.0:
            self._leaves()

    def _waits(self):
        self._chase()
        self.m_frames += 1
        if self.m_frames >= WAITS:
            self._leaves()

    def _leaves(self):
        self.m_veil.start(True, FADES)
        self.m_phase, self.m_frames = 'darkens', 0

    def _darkens(self):
        self._chase()
        self.m_frames += 1
        if self.m_frames >= FADES:
            self.m_phase = 'arrives'
            self.m_veil.start(False, FADES)

    def _chase(self, both=True):
        self._move(self.m_one)
        look_at(self.m_one, 0.1)
        if both:
            self._move(self.m_two)

    # -- into the other -----------------------------------------------------

    def _arrives(self):
        """0x256040, 0x256864: where, by the quarter that one came from."""
        one, two = self.m_one, self.m_two
        self.m_area = 1 - self.m_area
        x, _y, z = self.m_place
        ax, az, bx, bz = LINES[self.m_area][(x > 0) + 2 * (z > 0)]
        # Whoever was further to the left stays there.
        way = -1 if self.m_left else 1
        length = math.hypot(bx - ax, bz - az)
        dx, dz = (bx - ax) / length * way, (bz - az) / length * way
        middle = (ax + bx) / 2, (az + bz) / 2
        for fighter, side, height in (
                (one, -APART, 200.0 if self.m_down else -35.0),
                (two, APART, 100.0 if self.m_down else -5.0)):
            fighter.m_position = [middle[0] + side * dx, height,
                                  middle[1] + side * dz]
            fighter.m_last = list(fighter.m_position)
            fighter.m_tumble = 0.0
        self._faces()
        self.m_match.take_over((
            (middle[0], 16.2, middle[1] + 100.0), (middle[0], 16.2, middle[1]),
            0.0, 0.0))
        self.m_camera = None
        self.m_phase = 'lands' if self.m_down else 'rises'
        return self._lands() if self.m_down else self._rises()

    def _lands(self):
        self._ends(-2.5, FALL)
        self._let_go(self.m_two, -2.5, -0.125)
        return True

    def _rises(self):
        """Both come up through the ground, the other one first."""
        one, two = self.m_one, self.m_two
        ready = one.m_position[1] >= LANDS_ON
        if two.m_state != HELD:
            two.step(0)
        elif two.m_position[1] >= LANDS_ON:
            self._let_go(two, 3.5, -0.15)
        else:
            self._move(two)
            if two.m_position[1] >= LANDS_ON:
                self._breaks_through(two, 2)
        if not ready:
            self._move(one)
            if one.m_position[1] >= LANDS_ON:
                self._breaks_through(one, 2)
            return False
        self._ends(2.5, JUMP)
        return True

    def _let_go(self, two, speed, pull):
        two.enter(HIT, (THROWN, OFF_FLOOR, 0))
        self._flies(two, speed, pull)

    @staticmethod
    def _flies(fighter, speed, pull):
        fighter.halt()
        fighter.m_speed[1], fighter.m_pull[1] = speed, pull
        fighter.m_stance = AIR

    def _ends(self, speed, state):
        """0x256F30"""
        one, two = self.m_one, self.m_two
        for fighter in (one, two):
            fighter.m_unwalled = fighter.m_rising = False
        one.enter(state)
        self._flies(one, speed, -0.125)
        two.m_carried = two.m_slammed = True

    # -- helpers ------------------------------------------------------------

    def _faces(self):
        for fighter in (self.m_one, self.m_two):
            fighter.face()
            fighter.m_safe = fighter.m_ungrabbed = fighter.m_unpushed = 0

    @staticmethod
    def _move(fighter):
        fighter.advance()
        fighter.drift(False)

    def _breaks_through(self, fighter, thud=1):
        for _each in range(DUSTS):
            fighter.m_sparks.append((
                EFFECT, DUST, 0, tuple(fighter.m_position), 1.0, 0.0, GOLDEN))
        self.m_sounds.append((self.SOUNDS, thud))

    def camera(self):
        return (self.m_camera or self.m_match).camera()

    def dark(self):
        return self.m_veil.m_value


FILM = 0x489760
FALLS = {0: (0x489780, 0x4899D0), 1: (0x489B90, 0x489C70)}  # place, turn
MODEL = 'stg/se03/se0301'
FADES_AT, FADES_WHITE = 210, 30
# 0x48A4F0: as LINES, but they arrive beyond the first end of a line.
FAR_LINES = ((-280.3, -52.6, -312.9, -60.9), (193.7, -228.3, 209.9, -269.2),
             (-195.0, 176.8, -230.3, 199.2), (248.1, 112.2, 276.9, 126.4))


class c_area_film(c_area_change):
    """0x27E0F0, 0x27E820: over the edge, and down past the sea."""

    SOUNDS = 'stg/s03/s03'
    SLOW = 3                            # frames until the film begins
    # What the first one does once the film is that far: 0x27DA80.
    DOES = ((52, '_shouts'), (146, '_strikes_again'), (182, '_hits'))

    def __init__(self, one, two, area, camera, pose=None):
        super().__init__(one, two, area, camera, pose)
        self.m_film, self.m_frame, self.m_behind = None, 0, one.m_mirrored
        x, _y, z = two.m_position
        far = math.hypot(x, z) or 1.0
        two.halt()
        two.m_speed, two.m_stance = [2 * x / far, 0.0, 2 * z / far], AIR
        self.m_ways = [[c_way(place) for place in FALLS[who]]
                       for who in (0, 1)]
        self.m_meshes = [
            c_mesh('TubA', size=(1.15777, 1.0, 1.15777)),       # +0x1BC
            c_mesh('TubB', (378.466, -2006.742, 14.85)),
            c_mesh('WiAA', size=(1.0, 1.0, 1.0)),
            c_mesh('Sonic', (384.0459, -697.9169, 1.42882)),
            c_mesh('KkAA', turn=(0.0, -0.17575, 0.0, 0.98444))]
        named = {mesh.m_name: mesh for mesh in self.m_meshes}
        self.m_moves = [
            (named[name], what, c_way(place)) for name, what, place in (
                ('KkAA', 'm_place', 0x489D80), ('KkAA', 'm_size', 0x489EE0),
                ('Sonic', 'm_size', 0x489FA0), ('TubA', 'm_place', 0x48A050),
                ('TubB', 'm_size', 0x48A120), ('WiAA', 'm_place', 0x48A210))]

    def _strikes(self):
        self._move(self.m_one)
        self._move(self.m_two)
        self.m_frames += 1
        if self.m_frames < self.SLOW:
            return
        self.m_film, self.m_frame = c_film(FILM), 1
        self.m_gone = ('_1ksea',)
        self.m_phase = 'falls'

    def _falls(self):
        """0x27EA08"""
        one, two, frame = self.m_one, self.m_two, self.m_frame + 1
        if frame == 2:
            one.halt()
            two.halt()
            one.m_stance = two.m_stance = AIR
            one.play(421, 0, 0.02)
        elif frame == 23:
            one.sound(8)
        for at, name in self.DOES:
            if frame == at - 1:
                getattr(self, name)(one)
        for fighter, (place, turn) in zip((one, two), self.m_ways):
            self._move(fighter)
            fighter.m_position = list(place.at(frame))
            fighter.m_turn, fighter.m_angle = turned_by(turn.at(frame)), 0.0
        for mesh, what, way in self.m_moves:
            setattr(mesh, what, way.at(frame))
            mesh.m_shown = True
        if frame == FADES_AT + 1:
            self.m_veil.start(True, FADES_WHITE)
        if self.m_frame >= self.m_film.m_lasts:         # 0x1C6150
            self.m_phase = 'arrives'
            self.m_veil.start(False, FADES)
        else:
            self.m_frame += 1

    def _shouts(self, one):
        one.shout(0)

    def _strikes_again(self, one):
        one.play(121, 3, 0.17)

    def _hits(self, one):
        one.shout(0)
        self.m_sounds.append((self.SOUNDS, 0))

    def _arrives(self):
        """0x27EF90"""
        one, two = self.m_one, self.m_two
        self.m_area, self.m_film = 1, None
        self.m_gone, self.m_meshes = (), ()
        x, _y, z = self.m_place
        ax, az, bx, bz = FAR_LINES[(x > 0) + 2 * (z > 0)]
        length = math.hypot(ax - bx, az - bz)
        dx, dz = (ax - bx) / length, (az - bz) / length
        start = ax + (ax - bx) / 2, az + (az - bz) / 2
        for fighter, side, height in ((one, APART, 200.0),
                                      (two, -APART, 100.0)):
            fighter.m_position = [start[0] + side * dx, height,
                                  start[1] + side * dz]
            fighter.m_last = list(fighter.m_position)
            fighter.m_turn = None
        self._faces()
        # What it looks at lies as far beyond the first one again.
        x, z = start[0] + 2 * APART * dx, start[1] + 2 * APART * dz
        side = -100.0 if self.m_behind else 100.0
        self.m_match.take_over(((x + side * dz, 16.2, z - side * dx),
                                (x, 16.2, z), 0.0, 0.0))
        self._ends(-2.5, FALL)
        self._let_go(two, -2.5, 0.0)
        return True

    def step(self):
        over = super().step()
        for fighter in (self.m_one, self.m_two):
            ride(fighter)
        return over

    def camera(self):
        if self.m_film is None:
            return self.m_match.camera()
        return self.m_film.at(min(self.m_frame, self.m_film.m_lasts))


SCENES = {3: c_area_film, 4: c_area_change}
