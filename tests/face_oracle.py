"""The faces that a fighter makes in a fight, beside the original ELF.

`0x1E6130`, `0x1E61B0` and `0x1E6230` make one, `0x1E60D0` ends it, `0x1E62B0`
changes to the face of a Super Saiyan and `0x1E6550` is one frame.
"""
import random
import struct

from arika.formats.face_player import c_face_player
from stage_break_oracle import c_break_oracle

SIZE, RANDOM, SHOW = 0x800, 0x190450, 0x1D5A50
BEGIN, FRAME, FORM, REST = 0x1E6480, 0x1E6550, 0x1E62B0, 0x1E60D0
MAKES = {2: 0x1E6130, 4: 0x1E61B0, 16: 0x1E6230}
TIMES = ((0.0, -1.0, 0.0), (0.0, 0.7, 0.25), (0.5, 2.5, 1.0),
         (0.5, -1.0, 0.0))


def compare(elf, seed, frames=900):
    """Returns which faces were seen, as (pair, super)."""
    ee, chooser = c_break_oracle(elf), random.Random(seed)
    dice, model = c_face_player(seed=seed), c_face_player(seed=seed)
    dice.m_seed = seed
    this, shown, seen = ee.allocate(SIZE), [], set()

    def show(_model, pair, golden, *_):
        blend = struct.unpack('<f', struct.pack('<I', ee.m_floats[12]))[0]
        shown.append((pair, blend, bool(golden)))
        return 0
    ee.m_stubs = {RANDOM: lambda *_: dice.random(), SHOW: show}
    ee.call(BEGIN, this)
    native = 0, 0.0, False
    for frame in range(frames):
        does = chooser.choice((1, 2, 4, 16, 'form')) if (
            chooser.random() < 0.03) else None
        times = chooser.choice(TIMES)
        if does == 'form':
            ee.call(FORM, this, int(not model.m_super))
            model.change_form(not model.m_super)
        elif does == 1:
            ee.call(REST, this, floats=times[:1])
            model.return_to_neutral(times[0])
        elif does is not None:
            ee.call(MAKES[does], this, floats=times)
            model.express(does, *times)
        ee.call(FRAME, this, floats=(1.0,))
        shows = model.tick()
        native = shown[-1] if shown else native
        shown.clear()
        mine = shows['pair_index'], shows['blend'], shows['super_form']
        if native[::2] != mine[::2] or abs(native[1] - mine[1]) > 1e-5:
            raise AssertionError('ELF divergence, frame %d of %d after %s: '
                                 '%r != %r' % (frame, seed, does, native,
                                               mine))
        if mine[1]:
            seen.add(mine[::2])
    return seen
