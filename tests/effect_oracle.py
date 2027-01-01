"""Run the life of an effect's particle (0x38EEA0) beside ours.

The particle's memory is set up as 0x38CC30 leaves it; then the original update
of the EU-beta ELF and the model step together until the particle ends. Place,
turn, size and tint have to agree in every frame.
"""
import argparse
from pathlib import Path
import random
import struct

import numpy as np

import folders  # noqa: F401, finds the tools
from arika.fight.effects import c_effect, c_particle
from stage_break_oracle import c_break_oracle

UPDATE, CURVES = 0x38EEA0, 0x70
# Where a particle keeps the next key of each curve, and whether it has any.
KEYS = ((0x58, 0x5C), (0x88, 0x8C), (0xB8, 0xBC), (0xE8, 0xEC),
        (0x120, 0x124), (0x13C, 0x140), (0x164, 0x168))
SHAPES_AT, CHANCE = 0x4CCB90, 0x4FDC90
ONES = 0x9C, 0xCC, 0xF0, 0xF4, 0xF8, 0xFC, 0x144, 0x148, 0x14C, 0x150
FIELDS = (('place', 0x30, 3), ('turn', 0x90, 4), ('size', 0xF0, 3),
          ('tint', 0x144, 4), ('shift', 0x60, 3), ('swung', 0xC0, 4))


def compare_particle(elf, data, emitter):
    """Returns how many frames of one particle agreed."""
    ee = c_break_oracle(elf)
    file = ee.allocate(len(data) + 64)
    ee.write(file, data)
    source = file + emitter.m_offset
    owner, native = ee.allocate(0x100), ee.allocate(0x200)
    for offset, value in ((0x170, owner), (0x178, source), (0x16C, -1)):
        ee.write_int(native + offset, value, 4)
    for index, (key, none) in enumerate(KEYS):
        at = source + CURVES + 4 * index
        curve = ee.word(at) + source
        ee.write_int(at, curve, 4)
        ee.write_int(native + key, curve, 4)
        ee.write_int(native + none, ee.word(curve) >> 31, 1)
    for offset in ONES:
        ee.write_float(native + offset, 1.0)
    model, frames = c_particle(emitter, random.Random(1)), 0
    while True:
        over, alive = ee.call(UPDATE, native) & 0xFF, model.step()
        if bool(over) == alive:
            raise AssertionError('%s ends in frame %d on one side only' % (
                emitter.m_name, frames))
        if over:
            return frames
        mine = (model.m_place, model.m_turn, model.m_size, model.m_tint,
                model.m_shift, model.m_swung)
        if emitter.m_frames and ee.word(native + 0x130) != model.m_frame:
            raise AssertionError('picture of %s, frame %d: %d, model %d' % (
                emitter.m_name, frames, ee.word(native + 0x130),
                model.m_frame))
        for (name, offset, count), value in zip(FIELDS, mine):
            wanted = struct.unpack('<%df' % count, ee.read(
                native + offset, 4 * count))
            if not np.allclose(wanted, value, atol=2e-3):
                raise AssertionError('%s of %s, frame %d: %r, model %r' % (
                    name, emitter.m_name, frames, wanted, tuple(value)))
        frames += 1


class c_chance:
    """The numbers of 0x4FDC90."""

    def __init__(self, seed):
        self.m_seed = seed

    def random(self):
        self.m_seed = (self.m_seed * 214013 + 2531011) & 0xFFFFFFFF
        return (self.m_seed >> 16 & 0x7FFF) / 0x8000


def shape_of(ee, shape, spread, seed=1):
    """The turn that the original gives a new copy (0x38CEC4)."""
    case = ee.word(SHAPES_AT + 4 * shape)   # loads the address of a routine
    lower = next(word for word in (ee.word(case + at) for at in (4, 8))
                 if word >> 16 == 0x26F7) & 0xFFFF
    routine = ((ee.word(case) & 0xFFFF) << 16) + (lower ^ 0x8000) - 0x8000
    out, lots = ee.allocate(16), ee.allocate(24)
    for index, value in enumerate(spread):
        ee.write_float(lots + 4 * index, value)
    ee.write_int(CHANCE, seed, 4)
    ee.call(routine, out, lots)
    return struct.unpack('<4f', ee.read(out, 16))


def compare_effect(elf, data, mask=0xFFFFFFFF):
    return [(emitter.m_name, compare_particle(elf, data, emitter))
            for _start, _place, emitter in c_effect(data, mask).m_tracks]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf')
    parser.add_argument('effect', nargs='+', help='.ebz files')
    arguments = parser.parse_args()
    elf = Path(arguments.elf).read_bytes()
    for path in arguments.effect:
        for name, frames in compare_effect(elf, Path(path).read_bytes()):
            print('%s, %s: %d frames agree' % (path, name, frames))


if __name__ == '__main__':
    main()
