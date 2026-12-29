"""The scenes before a match: the stage, then how both fighters arrive.

Their scripts (`arika_scene_script.py`) move a camera of their own, fade the
picture and hide fighters. The times are those of the apps 19 and 18 of the
EU beta (0x3F8D00, 0x3E42D0).
"""
import math

from arika_scene_script import c_machine, c_program, scripts

LEAVES, ARRIVES = 15, 15                # frames to cover and uncover a stage
SKIPPED = 5                             # to cover an entrance that is skipped
# Frames of each stage's scene (0x4B2540), and whose script it has (0x4B2500).
LASTS = (477, 477, 479, 472, 487, 488, 474, 482, 477, 479, 465, 477, 482)
SAME = {0: 1, 8: 1, 9: 2, 11: 1}
ARRIVING = 55                           # the action of an entrance
STANDING = 101
VOICE, BLACK, WHITE, IN, SHOTS = 'M', 'B', 'W', 'I', ('T', 'L')
HEAD = 'Head'


def stage_script(stage):
    return 'spt/stg/stg%02d00.spt' % SAME.get(stage, stage)


def entrance_script(number):
    return 'spt/fgt/def%02d.spt' % number


class c_veil:
    """0x2C08A0 with any number of frames, in black or white."""

    def __init__(self):
        self.m_value = self.m_goal = 1.0
        self.m_step, self.m_white = 0.0, False

    def start(self, covers, frames, white=False):
        self.m_goal, self.m_white = float(covers), white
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
        self.m_curves = {}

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
        return (tuple(self.m_eye.m_values), tuple(self.m_target.m_values),
                math.degrees(self.m_roll.m_values[0]),
                self.m_view.m_values[0])


class c_scene:
    """One script, with a camera, a veil and the fighters it talks about.

    `mine` is the fighter of an entrance. `head(fighter)` tells where its head
    is, and `lot(count)` draws a number.
    """

    def __init__(self, script, camera, veil, fighters=(), mine=0, head=None,
                 lot=None):
        self.m_camera, self.m_veil = camera, veil
        self.m_fighters, self.m_mine = fighters, mine
        self.m_head = head or (lambda fighter: fighter.m_position)
        self.m_lot = lot or (lambda _count: 0)
        self.m_points = {}
        self.m_machine = c_machine(c_program(script), self._call)
        self.m_does = {
            0x17: lambda _on: None, 0x19: lambda _on: None,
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
            0x37: lambda count: float(self.m_lot(int(count))),
            0x39: lambda: 1.0, 0x3B: self._fade,
            0x3C: lambda: float(not self.m_veil.busy()),
            0x4A: lambda _sound: 1.0,               # no voice to wait for
            0x4B: lambda _kind, _strength: None}    # the ground trembles

    def _call(self, function, values):
        if function not in self.m_does:
            raise ValueError('scenes do not know function %#x' % function)
        return self.m_does[function](*values)

    def _who(self, mine):
        return self.m_mine if mine else 1 - self.m_mine

    def _fighter(self, name):
        return self.m_fighters[int(name[0]) - 1]

    def _place(self, name):
        """0x2E0BD0: what turns a point beside somebody into the world."""
        if name == 'W':
            return list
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

    def _play(self, who, slot, index):
        """Only somebody without a will of its own does (0x1D98A0)."""

    def _played(self, who):
        return float(self._fighter(who).m_action.m_finished)

    def _show(self, who, shown):
        self._fighter(who).m_hidden = not shown

    def _fade(self, color, way, frames):
        self.m_veil.start(way != IN, frames, color == WHITE)

    def step(self):
        over = self.m_machine.step()
        self.m_camera.step()
        return over


class c_before_a_match:
    """The scenes in their order; a button leaves the one that plays."""

    def __init__(self, files, stage, fighters, camera, pose=None, head=None,
                 lot=None):
        self.m_fighters, self.m_first = fighters, camera
        self.m_pose, self.m_head, self.m_lot = pose, head, lot
        self.m_veil, self.m_stage = c_veil(), stage
        self.m_scene = self.m_leaves = None
        self.m_age, self.m_over = 0, False
        self.m_coming = [(name, index) for name, index in (
            (stage_script(stage), None),
            *((entrance_script(fighter.m_moves.m_number), index)
              for index, fighter in enumerate(fighters))) if name in files]
        self.m_files = files
        self._next()

    def _next(self):
        if not self.m_coming:
            self.m_over, self.m_scene = True, None
            for fighter in self.m_fighters:
                fighter.m_hidden = False
            return
        name, self.m_who = self.m_coming.pop(0)
        self.m_scene = c_scene(
            scripts(self.m_files[name])[0], c_scene_camera(self.m_first),
            self.m_veil, self.m_fighters, self.m_who or 0, self.m_head,
            self.m_lot)
        self.m_age, self.m_leaves = 0, False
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
        for fighter in self.m_fighters:
            fighter.m_last = list(fighter.m_position)
            fighter.advance()
            fighter.drift()
            fighter.settle()
        if self.m_pose:
            self.m_pose()
        over = self.m_scene.step()
        self.m_age += 1
        self.m_veil.step()
        if self.m_leaves:
            if not self.m_veil.busy():
                self.m_scene.m_machine.stop()
                self._next()
        elif self.m_who is None:
            if pressed or over or self.m_age > LASTS[self.m_stage] - LEAVES:
                self._leave(LEAVES)
        elif pressed or over:
            self._leave(0 if over else SKIPPED)
        return self.m_over

    def _leave(self, frames):
        self.m_leaves = True
        self.m_veil.start(True, frames)

    def camera(self):
        return self.m_scene.m_camera.camera() if self.m_scene else self.m_first

    def dark(self):
        return self.m_veil.m_value
