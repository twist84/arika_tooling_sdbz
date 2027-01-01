"""Run the original cutscene code of the wish scene beside ours.

The summoning (0x401260), "Very well" (0x4153F0) and the farewell (0x4023D0) of
the EU-beta ELF run over the paths of `stg/s11/shen.pas`, with the original
camera player (0x1C5A70). Compared in every frame are the camera, the dragon,
the balls, the rings and the fighter: place, turn, size, whether it is shown,
what it does; the light, the night and the sounds. The ELF and the file are
supplied locally. Replaced are the engine's drawing, sound and particles, and
the clock, which counts frames.
"""
import argparse
import math
from pathlib import Path
import struct

import folders  # noqa: F401, finds the tools
from arika.screens.wish_paths import c_paths
from arika.screens.wish_stage import (
    DRAGON_MOTIONS, FIGHTER_BANK, NODES, OOLONG_BANK, PLACE, c_wish_stage,
    quaternion)
from stage_break_oracle import c_break_oracle

ENGINE, PADS, TICK = 0x4FE500, 0x4FE4D8, 0x4FCAC0
START, SUMMON, ANSWER, LEAVE = 0x4010D0, 0x401260, 0x4153F0, 0x4023D0
MEET, ALONE_START, ALONE = 0x414760, 0x415180, 0x4152A0
CAMERA_STEP = 0x1C5A70
HIDDEN = 0xF00
FACES = 0x7000000                       # where no memory is
# 0x48E0B0: what 0x29B230 asks the dragon to do.
ORDERS = {0: 0, 10: 0, 20: 1, 30: 2, 40: 3, 50: 4}


class c_native_wish_stage:
    def __init__(self, elf, paths, fighter, height):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_sounds, self.m_hums = [], []
        self.m_night, self.m_light, self.m_flash = 0.0, 1.0, False
        self.m_shade, self.m_pose = 1.0, None
        allocate = ee.allocate
        engine, stage = allocate(0x400), allocate(0x100)
        self.m_player = allocate(0x800) + 672
        ee.write_int(ENGINE, engine, 4)
        ee.write_int(engine + 144, self.m_player - 672, 4)
        groups, holder = allocate(0x40), allocate(0x80)
        ee.write_int(engine + 104, holder, 4)
        ee.write_int(holder + 104, stage, 4)
        ee.write_int(stage + 0x18, groups, 4)
        self.m_dragon, effect = self._object(), self._object()
        self.m_sky = allocate(0x10)
        for index, value in enumerate((self.m_dragon, effect, self.m_sky)):
            ee.write_int(groups + 4 * index, value, 4)
        self.m_dragon_node = allocate(0x200)
        ee.write_int(self.m_dragon + 0x1B8, self.m_dragon_node, 4)
        table = ee.word(effect + 0x1B0)
        self.m_nodes = []
        for index in range(len(NODES)):
            node = allocate(0x200)
            ee.write_int(node + 0x28, HIDDEN, 4)
            ee.write_int(table + 4 + 4 * index, node, 4)
            self.m_nodes.append(node)
        for node in (*self.m_nodes, self.m_dragon_node):
            ee.write(node + 0x40, struct.pack('<4f', 0, 0, 0, 1))
        self.m_fighter = allocate(0x1900)
        vtable, method = allocate(0x100), 0xF20000
        ee.write_int(self.m_fighter, vtable, 4)
        for offset in range(0, 0x100, 4):
            ee.write_int(vtable + offset, method + offset, 4)
            ee.m_stubs[method + offset] = lambda *_: 0
        ee.m_stubs[method + 0x40] = self._fighter_at
        body = allocate(0x20)
        ee.write_int(self.m_fighter + 0x187C, body, 4)
        ee.write_float(body + 0x1C, height)
        ee.write_int(self.m_fighter + 1320, fighter, 4)
        pad = allocate(0x40)
        ee.write_int(PADS, pad, 4)
        ee.write_float(TICK, 0.016667)
        self.m_camera = allocate(0x200)
        self.m_view = allocate(0x200)
        ee.write_int(self.m_camera + 0x1B0, self.m_view, 4)
        self.m_place = PLACE
        self.m_scene = scene = allocate(0x900)
        ee.write_int(scene + 0x5C, self._load(paths), 4)
        ee.write_int(scene + 0xE4, self._lips(), 4)
        nothing = lambda *_: 0
        ee.m_stubs.update({address: nothing for address in (
            0x300E10, 0x301130, 0x300FA0, 0x1CB5E0, 0x1CC1A0, 0x1CD980,
 0x28FC10, 0x3899D0, 0x38A120, 0x38A0B0,
            0x38A0A0, 0x38A0C0, 0x36FF40, 0x370490, 0x370500, 0x3EACC0,
            0x1BE6E0, 0x1C4B80, 0x2C0C90, 0x2FCBA0)})
        ee.m_stubs.update({
            0x1D3D70: lambda *_: self.m_fighter,
            0x185C78: lambda *_: self._trigonometry(math.sin),
            0x1859D8: lambda *_: self._trigonometry(math.cos),
            0x1E5500: lambda _voice, number, *_: self._sound(
                FIGHTER_BANK, number),
            0x2FC680: self._sound, 0x2C08A0: self._cover,
            0x1CD860: self._motion, 0x23A6C0: self._lamp,
            0x1BE200: self._visit})
        self.m_part = allocate(0x20)
        self.m_run = None
        # Oolong (0x414680): his node, the underpants and where he is on paths.
        self.m_oolong = self._object()
        self.m_oolong_node, self.m_prize = allocate(0x200), allocate(0x200)
        data = ee.word(self.m_oolong + 0x1B0)
        ee.write_int(data + 8, self.m_oolong_node, 4)
        ee.write_int(data + 4, self.m_prize, 4)
        self.m_steps = allocate(0x100)
        ee.write_int(self.m_steps, self.m_oolong, 4)
        self.m_turn = None
        world = allocate(0x10)
        ee.write_int(0x4FE4F8, world, 4)
        ee.write_int(world, vtable, 4)
        ee.m_stubs[method + 0x70] = self._fighter_turn
        ee.m_stubs.update({0x1A4B80: nothing, 0x2C9120: nothing,
                           0x2FC840: self._sound,
                           0x2FC320: self._loop, 0x1E60A0: self._talk,
                           0x2FCB30: self._fade})

    def _loop(self, bank, channel, number, *_):
        if self.m_ee.m_registers[8] & 0xFF:         # the fifth argument
            self.m_hums.append((channel, bank, number, self._float()))
        else:
            self.m_sounds.append((bank, number))

    def _fade(self, channel, *_):
        self.m_hums.append((channel, self._float()))

    def _fighter_turn(self, _fighter, angles, *_):
        self.m_turn = self._floats(angles, 3)

    def _object(self):
        address, data = self.m_ee.allocate(0x200), self.m_ee.allocate(0x100)
        self.m_ee.write_int(address + 0x1B0, data, 4)
        return address

    def _load(self, data):
        """The file with its offsets turned into addresses."""
        ee = self.m_ee
        file = ee.allocate(len(data) + 0x40)
        ee.write(file, data)
        for index in range(struct.unpack_from('<I', data)[0]):
            for field in (1, 2, 4, 5, 6, 7):
                at = file + 16 + 32 * index + 4 * field
                if ee.word(at):
                    ee.write_int(at, ee.word(at) + file, 4)
        return self._holder(file)

    def _holder(self, file):
        outer, inner = self.m_ee.allocate(0x10), self.m_ee.allocate(0x10)
        self.m_ee.write_int(outer + 8, inner, 4)
        self.m_ee.write_int(inner + 4, file, 4)
        return outer

    def _lips(self):
        """Lists of face programs; each address tells its track and line."""
        ee = self.m_ee
        file = ee.allocate(0x80)
        for track in range(3):
            lines = ee.allocate(0x100)
            ee.write_int(file + 20 + 8 * track, lines, 4)
            for line in range(40):
                ee.write_int(lines + 4 * line,
                             FACES + 0x1000 * track + 8 * line, 4)
        return self._holder(file)

    def _talk(self, _fighter, program, *_):
        self.m_spoken = (program - FACES >> 12, (program & 0xFFF) >> 3)

    def _float(self, index=12):
        return struct.unpack('<f', struct.pack(
            '<I', self.m_ee.m_floats[index] & 0xFFFFFFFF))[0]

    def _trigonometry(self, function):
        self.m_ee.m_floats[0], = struct.unpack(
            '<I', struct.pack('<f', function(self._float())))
        return 0

    def _sound(self, bank, number, *_):
        if bank != 8:           # `arika/screens/native_wish_scene.py` says his words
            self.m_sounds.append((bank, number))

    def _cover(self, *_):
        self.m_flash = True

    def _motion(self, _fighter, number, *_):
        self.m_pose = number

    def _lamp(self, *_):
        self.m_light = self._float()

    def _visit(self, node, visitor, value, *_):
        if visitor == 0x19D620 and node == self.m_sky:
            self.m_night = self.m_ee.read_float(value)
        elif visitor == 0x19D690:
            self.m_shade = self.m_ee.read_float(value)

    def _floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(
            address, 4 * count))

    def _fighter_at(self, _fighter, position, *_):
        self.m_place = self._floats(position, 3)

    def play(self, scene):
        ee = self.m_ee
        ee.write_int(self.m_part, self.m_scene, 4)
        ee.write_int(self.m_part + 8, self.m_scene, 4)
        if not ee.word(self.m_scene + 0xD4):    # nobody there yet
            ee.call(START, self.m_part, self.m_scene)
        ee.write_int(self.m_scene + 4, 1, 2)
        ee.write_int(self.m_scene + 0x7C, 0, 4)
        if scene == 'popular':
            ee.write_int(self.m_scene + 0xA4, self.m_steps, 4)
        elif scene == 'alone':
            ee.write_int(self.m_part + 4, self.m_scene, 4)
            ee.call(ALONE_START, self.m_part, self.m_scene)
        self.m_run = {'summon': SUMMON, 'answer': ANSWER, 'leave': LEAVE,
                      'popular': MEET, 'alone': ALONE}[scene]
        # 0x4153F0 answers 1 while it runs, the others once they are over.
        self.m_over = 0 if scene == 'answer' else 1

    def step(self):
        """One frame; true when the scene is over."""
        self.m_sounds, self.m_hums, self.m_flash = [], [], False
        self.m_spoken = None
        over = self.m_ee.call(self.m_run, self.m_part) & 0xFF
        if over == self.m_over:
            return True
        self.m_ee.call(CAMERA_STEP, self.m_player, self.m_camera)
        return False

    def place(self, node):
        return (self._floats(node + 0x30, 3), self._floats(node + 0x40, 4),
                self._floats(node + 0x60, 3))

    def view(self):
        view = self.m_view
        return (self._floats(view + 0x150, 3), self._floats(view + 0x160, 3),
                self.m_ee.read_float(view + 0x1A8),
                math.degrees(self.m_ee.read_float(view + 0x1C8)))


class c_echo:
    """Draws the same lots as the original has just drawn."""

    def __init__(self, native):
        self.m_native = native

    def choice(self, numbers):
        said = [number for bank, number in self.m_native.m_sounds
                if bank == OOLONG_BANK]
        if len(numbers) > 1 and said[0] not in numbers:
            raise AssertionError('%r is not among %r' % (said, numbers))
        return said[0]          # for a single one see `OUTRAGED`


SCENES = 'summon', 'answer', 'leave'
POPULAR = 'summon', 'popular', 'leave', 'alone'


def compare_stage(elf, data, fighter, height, scenes=SCENES, seed=0):
    """Play the scenes on both sides; returns the number of frames."""
    native = c_native_wish_stage(elf, data, fighter, height)
    native.m_ee.write_int(native.m_scene + 0xA0, seed, 4)
    model = c_wish_stage(
        c_paths(data), fighter, height, c_echo(native))
    total = 0

    def same(what, one, two, limit=2e-3):
        one, two = ((value,) if isinstance(value, (int, float)) else value
                    for value in (one, two))
        if len(one) != len(two) or any(
                abs(a - b) > limit for a, b in zip(one, two)):
            raise AssertionError('%s, frame %d of %s: original %r, model %r' % (
                what, frame, scene, one, two))

    for scene in scenes:
        native.play(scene)
        model.play(scene)
        for frame in range(5000):
            over = native.step()
            sounds = model.step()
            if over or model.done():
                if not over or not model.done():
                    raise AssertionError('%s ends in frame %d of the %s' % (
                        scene, frame, 'original' if over else 'model'))
                break
            total += 1
            same('sounds', [n for s in native.m_sounds for n in s],
                 [n for s in sounds for n in s])
            same('hums', [n for hum in native.m_hums for n in hum],
                 [n for hum in model.m_hums for n in hum])
            same('spoken', native.m_spoken or (), model.m_spoken or ())
            eye, target, _roll, angle = native.view()
            same('eye', eye, model.m_view[0])
            same('target', target, model.m_view[1])
            same('view', angle, model.m_view[3])
            same('light', native.m_light, model.light())
            same('night', native.m_night, model.m_night)
            if native.m_pose is not None:       # not during the arrival
                same('fighter', native.m_place, model.m_fighter.m_position)
                same('pose', native.m_pose, model.m_pose)
            if native.m_turn is not None:
                same('fighter turn', quaternion(map(
                    math.degrees, native.m_turn)),
                    model.m_fighter.m_rotation or (0, 0, 0, 1))
            same('flash', int(native.m_flash and scene == 'leave'),
                 int(model.m_flash == 15))
            flags = native.m_ee.word(native.m_dragon_node + 0x28)
            same('dragon shown', int(bool(flags & 2)),
                 int(model.m_dragon.m_shown))
            order = native.m_ee.word(
                native.m_ee.word(native.m_dragon + 0x1B0) + 16)
            if DRAGON_MOTIONS[ORDERS[order]] != DRAGON_MOTIONS[model.m_motion]:
                raise AssertionError('motion %d, frame %d of %s: %d' % (
                    order, frame, scene, model.m_motion))
            if model.m_dragon.m_shown:
                same('shade', native.m_shade, model.m_shade)
            things = [('dragon', native.m_dragon_node, model.m_dragon)] + [
                (name, node, place) for name, node, place in zip(
                    NODES, native.m_nodes, model.m_nodes)]
            if model.m_oolong.m_shown:
                order = native.m_ee.word(
                    native.m_ee.word(native.m_oolong + 0x1B0) + 24)
                same('oolong does', ORDERS[order], model.m_oolong_motion)
                same('prize shown', int(bool(native.m_ee.word(
                    native.m_prize + 0x28) & 2)), int(model.m_prize.m_shown))
                things += [('oolong', native.m_oolong_node, model.m_oolong),
                           ('prize', native.m_prize, model.m_prize)]
            for name, node, place in things:
                if node in native.m_nodes:
                    same(name + ' shown', int(not native.m_ee.word(
                        node + 0x28) & HIDDEN), int(place.m_shown))
                if not place.m_shown:
                    continue
                position, turn, size = native.place(node)
                same(name, position, place.m_position)
                if place.m_rotation is not None:
                    same(name + ' turn', turn, place.m_rotation, 1e-4)
                if place.m_scale is not None:
                    same(name + ' size', size, place.m_scale)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf')
    parser.add_argument('paths', help='stg/s11/shen.pas')
    arguments = parser.parse_args()
    elf = Path(arguments.elf).read_bytes()
    data = Path(arguments.paths).read_bytes()
    for fighter, height, scenes in (
            (28, 6.0, SCENES), (4, 6.55, POPULAR), (1, 7.5, SCENES)):
        print('fighter %d: %d frames agree' % (
            fighter, compare_stage(elf, data, fighter, height, scenes)))


if __name__ == '__main__':
    main()
