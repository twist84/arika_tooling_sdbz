"""The scenes around a match: the stage, both arrivals, and the winner.

Their scripts (`scene_script.py`) move a camera of their own, fade the
picture and hide fighters. The times are those of the apps 19 and 18 of the
EU beta (0x3F8D00, 0x3E42D0), and of the one after a match (0x3E5160).
"""
import math
import random

import numpy as np

from arika.boot.native_loading import SKIP, c_letters
from arika.fight.scene_script import c_machine, c_program, scripts
from arika.fight.speech import c_speech
from arika.fight.tremble import c_trembles

LEAVES, ARRIVES = 15, 15                # frames to cover and uncover a stage
SKIPPED = 5                             # to cover an entrance that is skipped
LOSER = 'spt/fgt/lse00.spt'
# Frames of each stage's scene (0x4B2540), and whose script it has (0x4B2500).
LASTS = (477, 477, 479, 472, 487, 488, 474, 482, 477, 479, 465, 477, 482)
SAME = {0: 1, 8: 1, 9: 2, 11: 1}
ARRIVING = 55                           # the action of an entrance
STANDING = 101
IN = 'I'
CHEERING, OTHERWISE, BEATEN = 232, 233, 235         # 0x1EBFB0, 0x1EC460

def stage_script(stage):
    return 'spt/stg/stg%02d00.spt' % SAME.get(stage, stage)


def title_script(stage):
    """0x4B2600: behind the ranking at the title."""
    return 'spt/stg/tit%02d00.spt' % {0: 1, 8: 1, 9: 2, 10: 2, 11: 2}.get(
        stage, stage)


def entrance_script(number):
    return 'spt/fgt/def%02d.spt' % number


def film_script(number):
    """The camera of its throws and special moves."""
    return 'spt/ply/pl%02d.spt' % number


def winner_script(number):
    return 'spt/fgt/win%02d.spt' % number


class c_veil:
    """0x2C08A0 with any number of frames; scenes only use black."""

    def __init__(self):
        self.m_value = self.m_goal = 1.0
        self.m_step = 0.0

    def start(self, covers, frames):
        self.m_goal = float(covers)
        gap = self.m_goal - self.m_value
        if frames <= 0 or abs(gap) < 1e-5:
            self.m_value, self.m_step = self.m_goal, 0.0
        else:
            self.m_step = gap / int(frames)

    def busy(self):
        return self.m_step != 0

    def step(self):
        self.m_value += self.m_step
        if (self.m_value - self.m_goal) * self.m_step >= -1e-9:
            self.m_value, self.m_step = self.m_goal, 0.0


class c_glide:
    """A value that goes to another one in equal steps (0x2B0EC0)."""

    def __init__(self, values, waits=False):
        self.m_values, self.m_steps = list(values), None
        self.m_goal, self.m_left, self.m_waits = None, 0, waits

    def go(self, goal, frames):
        frames = int(frames)
        if frames <= 0:
            self.m_values, self.m_goal, self.m_steps = list(goal), None, None
        else:
            self.m_goal, self.m_left, self.m_steps = list(goal), frames, None

    def step(self):
        if self.m_goal is not None:
            self.m_steps = [(goal - value) / self.m_left for goal, value in (
                zip(self.m_goal, self.m_values))]
            self.m_goal = None
            if self.m_waits:            # roll and angle begin a frame later
                return
        if self.m_steps is not None:
            self.m_left -= 1
            if self.m_left < 0:
                self.m_steps = None
            else:
                self.m_values = [value + step for value, step in zip(
                    self.m_values, self.m_steps)]


class c_curve:
    """0x30B3D0, 0x30B790: Bezier pieces through points at some times."""

    def __init__(self, points, times):
        """At least three points; their neighbours make the handles."""
        if len(points) < 3:
            raise ValueError('a curve needs three points')
        self.m_pieces, self.m_times = [], [float(time) for time in times]
        count = len(points)
        for index in range(count - 1):
            one, two = points[index], points[index + 1]
            if index == 0:
                first = [(7 * a + 6 * b - c) / 12 for a, b, c in zip(
                    *points[:3])]
                second = [2 * a - b for a, b in zip(first, one)]
            else:
                first = [2 * a - b for a, b in zip(one, self.m_pieces[-1][2])]
                second = [(6 * b - a + 7 * c) / 12 for a, b, c in zip(
                    points[index - 1], one, two)]
            self.m_pieces.append((one, first, second, two))

    def at(self, time):
        times = [int(one) for one in self.m_times]
        if time <= times[0]:
            return list(self.m_pieces[0][0])
        if time >= times[-1]:
            return list(self.m_pieces[-1][3])
        index = max(place for place in range(len(self.m_pieces))
                    if times[place] <= time)
        start, end = times[index:index + 2]
        t = (time - start) / (end - start)
        s = 1 - t
        return [s * s * s * a + 3 * s * s * t * b + 3 * s * t * t * c + (
            t * t * t * d) for a, b, c, d in zip(*self.m_pieces[index])]


class c_scene_camera:
    """0x2B0E20: eye, target, roll and angle, each on its own way."""

    def __init__(self, camera):
        eye, target, roll, view = camera
        self.m_eye, self.m_target = c_glide(eye), c_glide(target)
        self.m_roll = c_glide([math.radians(roll)], True)
        self.m_view = c_glide([view], True)
        # Curves by what they move: the curve, its age and a way to the world.
        self.m_curves, self.m_trembles = {}, c_trembles()

    def go(self, what, goal, frames):
        """A new goal; one that is reached at once also ends a curve."""
        if what == 'view':
            goal = [max(1.0, min(180.0, goal[0]))]
        glide = self._glide(what)
        glide.go(goal, frames)
        if what in ('eye', 'target'):
            self.m_curves.pop(what, None)

    def _glide(self, what):
        return {'eye': self.m_eye, 'target': self.m_target,
                'roll': self.m_roll, 'view': self.m_view}[what]

    def follow(self, what, points, times, place=None):
        """`what` is eye, target or lens: roll and angle."""
        self.m_curves[what] = [c_curve(points, times), 0, place]

    def step(self):
        for what in ('eye', 'target'):
            if not self._along(what):
                self._glide(what).step()
        self.m_roll.step()
        self.m_view.step()
        self._along('lens')
        self.m_trembles.step()

    def _along(self, what):
        if what not in self.m_curves:
            return False
        entry = self.m_curves[what]
        curve, _age, place = entry
        entry[1] += 1
        if curve.m_times[-1] <= entry[1]:
            del self.m_curves[what]
            return True
        point = curve.at(entry[1])
        if what == 'lens':
            self.m_roll.m_values = [point[0]]
            self.m_view.m_values = [max(1.0, min(180.0, point[1]))]
        else:
            self._glide(what).m_values = place(point) if place else point
        return True

    def camera(self):
        return self.m_trembles.shaken(self.steady())

    def steady(self):
        """Without the trembling."""
        return (tuple(self.m_eye.m_values), tuple(self.m_target.m_values),
                math.degrees(self.m_roll.m_values[0]),
                self.m_view.m_values[0])


class c_scene:
    """One script, with a camera, a veil and the fighters it talks about.

    `mine` is the fighter of an entrance. `head(fighter)` tells where its head
    is, `flags` are what the script may ask for, and `speech` is a `c_speech`
    that it waits for.
    """

    def __init__(self, script, camera, veil, fighters=(), mine=0, head=None,
                 flags=(), speech=None):
        self.m_camera, self.m_veil = camera, veil
        self.m_speech = speech
        self.m_fighters, self.m_mine = fighters, mine
        self.m_head = head or (lambda fighter: fighter.m_position)
        self.m_flags, self.m_carried = flags, []
        self.m_points = {}
        self.m_machine = c_machine(c_program(script), self._call)
        self.m_does = {
            0x14: lambda flag: float(flag in self.m_flags),
            0x17: lambda _on: None, 0x19: lambda _on: None,
            0x18: self._holds, 0x1A: lambda _what: 1.0,
            0x27: self._carry,
            0x1B: self._eye, 0x1E: self._target,
            0x1C: lambda view, frames: self.m_camera.go(
                'view', [view], frames),
            0x3D: lambda roll, frames: self.m_camera.go(
                'roll', [roll], frames),
            0x3E: lambda _sway, _frames: None,      # always 0
            0x1F: lambda who, _count: self._curve('eye', who),
            0x20: lambda *point: self._point('eye', point),
            0x21: lambda _on: self._along('eye'),
            0x22: lambda who, _count: self._curve('target', who),
            0x23: lambda *point: self._point('target', point),
            0x24: lambda _on: self._along('target'),
            0x3F: lambda _count: self._curve('lens', None),
            0x40: lambda *point: self._point('lens', point),
            0x41: lambda: self._along('lens'),
            0x25: self._play, 0x26: self._played, 0x47: self._show,
            0x46: lambda mine: '%dP' % (self._who(mine) + 1),
            0x48: lambda mine: '%dPF' % (self._who(mine) + 1),
            0x37: lambda count: float(
                random.randrange(int(count))),
            0x39: lambda: 1.0, 0x3B: self._fade,
            0x3C: lambda: float(not self.m_veil.busy()),
            0x4A: lambda _sound: float(             # 0x2E22E0
                self.m_speech is None or not self.m_speech.speaks()),
            0x4B: self.m_camera.m_trembles.start,
            0x4C: self.m_camera.m_trembles.stop}

    def _call(self, function, values):
        if function not in self.m_does:
            raise ValueError('scenes do not know function %#x' % function)
        return self.m_does[function](*values)

    def _who(self, mine):
        return self.m_mine if mine else 1 - self.m_mine

    def _fighter(self, name):
        """0x2E1F50: me, the enemy, or by the number."""
        return self.m_fighters[{
            'M': self.m_mine, 'E': 1 - self.m_mine}.get(name[0]) if (
                name[0] in 'ME') else int(name[0]) - 1]

    def _place(self, name):
        """0x2E0BD0: what turns a point beside somebody into the world."""
        if name == 'W':
            return list
        if name == 'C':                             # in its own axes
            eye, target = (np.array(glide.m_values, float) for glide in (
                self.m_camera.m_eye, self.m_camera.m_target))
            back = (eye - target) / np.linalg.norm(eye - target)
            right = np.cross((0.0, 1.0, 0.0), back)
            right /= np.linalg.norm(right)
            up, roll = np.cross(back, right), self.m_camera.m_roll.m_values[0]
            c, s = math.cos(roll), math.sin(roll)
            axes = np.array([c * right + s * up, c * up - s * right, back])
            return lambda point: list(eye + np.array(point) @ axes)
        fighter = self._fighter(name)
        x, y, z = (fighter.m_position if name.endswith('F')
                   else self.m_head(fighter))
        c, s = math.cos(fighter.m_angle), math.sin(fighter.m_angle)
        return lambda point: [
            x + point[0] * c + point[2] * s, y + point[1],
            z + point[2] * c - point[0] * s]

    def _eye(self, who, x, y, z, frames):
        self.m_camera.go('eye', self._place(who)((x, y, z)), frames)

    def _target(self, who, x, y, z, frames):
        self.m_camera.go('target', self._place(who)((x, y, z)), frames)

    def _curve(self, what, who):
        self.m_points[what] = [], who and self._place(who)

    def _point(self, what, point):
        self.m_points[what][0].append(point)

    def _along(self, what):
        points, place = self.m_points.pop(what)
        self.m_camera.follow(what, [point[:3] for point in points],
                             [point[3] for point in points], place)

    def _carry(self, who, beside, x, y, z, frames):
        """0x2E1240: fighter 3 flies away after its victory."""
        fighter, goal = self._fighter(who), self._place(beside)((x, y, z))
        count = int(frames)
        self.m_carried.append([fighter, count, [
            (to - at) / (count or 1) for to, at in zip(
                goal, fighter.m_position)]])

    def _carried(self):
        """0x2E03D0: one frame more than was asked for."""
        for entry in self.m_carried:
            fighter, _left, way = entry
            fighter.m_position[:] = [
                at + step for at, step in zip(fighter.m_position, way)]
            entry[1] -= 1
        self.m_carried = [one for one in self.m_carried if one[1] >= 0]

    def _play(self, who, slot, index):
        """Only somebody without a will of its own does (0x1D98A0)."""

    def _played(self, who):
        return float(self._fighter(who).m_action.m_finished)

    def _holds(self, _who, _button):
        """Fighter 29 may be looked at from closer; no key does it here."""
        return 0.0

    def _show(self, who, shown):
        self._fighter(who).m_hidden = not shown

    def _fade(self, _color, way, frames):
        self.m_veil.start(way != IN, frames)

    def step(self):
        if self.m_speech is not None:
            self.m_speech.step()
        over = self.m_machine.step()
        self._carried()
        self.m_camera.step()
        return over


class c_film:
    """0x1D9730: one script of a fighter shows a part of the match."""

    def __init__(self, script, camera, fighters, mine, head=None):
        self.m_mine, self.m_camera = mine, c_scene_camera(camera)
        self.m_scene = c_scene(script, self.m_camera, c_veil(), fighters,
                               mine, head)

    def step(self):
        """True once it is over."""
        return self.m_scene.step()

    def camera(self):
        return self.m_camera.camera()

    def stop(self):
        """0x1D9800"""
        self.m_scene.m_machine.stop()


def move(fighters, pose):
    """One frame of motions, without any buttons."""
    for fighter in fighters:
        fighter.m_last = list(fighter.m_position)
        fighter.advance()
        fighter.drift()
        fighter.settle()
    if pose:
        pose()


class c_before_a_match:
    """The scenes in their order; a button leaves the one that plays."""

    def __init__(self, files, stage, fighters, camera, pose=None, head=None,
                 says=(None, None)):
        """`says` has the file of what each one says, without its ending."""
        self.m_fighters, self.m_first = fighters, camera
        self.m_says, self.m_speech = says, None
        self.m_pose, self.m_head = pose, head
        self.m_veil, self.m_stage = c_veil(), stage
        self.m_letters, self.m_cut = c_letters(SKIP), False
        self.m_scene = self.m_leaves = None
        self.m_age, self.m_over = 0, False
        self.m_coming = [(name, index) for name, index in (
            (stage_script(stage), None),
            *((entrance_script(fighter.m_moves.m_number), index)
              for index, fighter in enumerate(fighters))) if name in files]
        self.m_files = files
        self._next()

    def _next(self):
        if self.m_speech is not None:
            self.m_speech.stop()
        self.m_speech = None
        if not self.m_coming:
            self.m_over, self.m_scene = True, None
            for fighter in self.m_fighters:
                fighter.m_hidden = False
            return
        name, self.m_who = self.m_coming.pop(0)
        if self.m_who is not None and self.m_says[self.m_who]:
            self.m_speech = c_speech(self.m_files, self.m_says[self.m_who])
        self.m_scene = c_scene(
            scripts(self.m_files[name])[0], c_scene_camera(self.m_first),
            self.m_veil, self.m_fighters, self.m_who or 0, self.m_head,
            speech=self.m_speech)
        self.m_age, self.m_leaves, self.m_cut = 0, False, False
        for index, fighter in enumerate(self.m_fighters):
            fighter.m_hidden = self.m_who is None
            fighter.halt()
            fighter.play(ARRIVING if index == self.m_who else STANDING,
                         blend=0.02)
        if self.m_who is None:
            self.m_veil.start(False, ARRIVES)

    def step(self, pressed=False):
        """One frame; true once the match may begin."""
        if self.m_over:
            return True
        move(self.m_fighters, self.m_pose)
        over = self.m_scene.step()
        self.m_letters.step()
        self.m_age += 1
        self.m_veil.step()
        if self.m_leaves:
            if not self.m_veil.busy():
                self.m_scene.m_machine.stop()
                self._next()
        elif self.m_who is None:
            self.m_cut = pressed
            if pressed or over or self.m_age > LASTS[self.m_stage] - LEAVES:
                self._leave(LEAVES)
        elif pressed or over:
            self._leave(0 if over else SKIPPED)
        return self.m_over

    def _leave(self, frames):
        self.m_leaves = True
        self.m_veil.start(True, frames)

    def letters(self):
        """SKIP, over the stage until somebody does (0x3F8F04)."""
        out = []
        if self.m_who is None and self.m_scene and not self.m_cut:
            self.m_letters.draw(out)
        return out

    def camera(self):
        return self.m_scene.m_camera.camera() if self.m_scene else self.m_first

    def dark(self):
        return self.m_veil.m_value


class c_behind_the_ranking:
    """0x3E22F0: the camera flies over the stage, and nobody is there."""

    m_who = m_speech = None

    def __init__(self, files, stage, fighters, camera, pose=None):
        self.m_fighters, self.m_pose = fighters, pose
        self.m_camera, name = c_scene_camera(camera), title_script(stage)
        self.m_scene = c_scene(
            scripts(files[name])[0], self.m_camera, c_veil(), fighters) if (
                name in files) else None
        for fighter in fighters:
            fighter.m_hidden = True
            fighter.halt()
            fighter.play(STANDING, blend=0.02)

    def step(self, _pressed=False):
        """It stays until the ranking is over."""
        move(self.m_fighters, self.m_pose)
        if self.m_scene is not None and self.m_scene.step():
            self.m_scene = None                 # the camera stays there
        return False

    def camera(self):
        return self.m_camera.camera()

    def letters(self):
        return []

    def dark(self):
        return 0.0


class c_after_a_match:
    """Who won, or who lost against the machine; it goes on until told."""

    def __init__(self, files, fighters, shown, won, camera, pose=None,
                 head=None, way=0, says=None):
        """`shown` is 0 or 1, and `won` whether that one has.

        `way` is how a winner cheers, and `says` the file of what is said.
        """
        self.m_fighters, self.m_pose = fighters, pose
        one, other = fighters[shown], fighters[1 - shown]
        number = one.m_moves.m_number
        self.m_way = way if won else None
        self.m_speech = c_speech(files, says) if says else None
        one.play(BEATEN if not won else OTHERWISE if self.m_way else CHEERING)
        one.m_hidden, other.m_hidden = False, True
        # A loser is called the other one, as if the winner told of it.
        self.m_scene = c_scene(
            scripts(files[winner_script(number) if won else LOSER])[0],
            c_scene_camera(camera), c_veil(), fighters,
            shown if won else 1 - shown, head,
            {None: (), 0: (1,), 1: (0,), 2: (2,)}[self.m_way], self.m_speech)

    def step(self):
        move(self.m_fighters, self.m_pose)
        self.m_scene.step()

    def camera(self):
        return self.m_scene.m_camera.camera()
