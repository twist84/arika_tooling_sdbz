"""How light falls on a fighter: two flat tones with a hard edge.

The original draws each fighter twice (its microcode at 0x42DFC0 and 0x42FFE0).
The second time a corner looks up how much light it gets in `dis/toon.pix`,
which is black and more or less clear. See `research/NATIVE_SHADING.md`.
"""
import math

# Of the 32 columns of that picture the first is for no light at all, and those
# before the 13th for little; how much of the colour each leaves.
COLUMNS, LIT = 32, 13
NONE, LITTLE, FULL = 1 - 43 / 128, 1 - 20 / 128, 1.0
AHEAD = 0.0, 0.0, -1.0                  # where light goes at first (0x2F3780)
ASIDE = math.sqrt(0.5)                  # sine and cosine of 45 degrees
WHITE = (1.0, 1.0, 1.0, 1.0)
# What a fighter's own colours are multiplied with, by stage and area
# (0x23AC50); white for all others.
COLORS = {(5, 1): (0.84314, 0.88235, 0.88235, 1.0),
          (8, 0): (0.54902, 0.66667, 0.58824, 1.0),
          (9, 0): (1.0, 0.78431, 0.70588, 1.0)}


def follow(light, eye, target):
    """0x3E6EF0, 0x2F3020: the light of a match for the next frame.

    It comes from the left of the camera, and goes half of the way there.
    """
    x, y, z = (b - a for a, b in zip(eye, target))
    size = math.hypot(x, y, z) or 1.0
    wanted = ASIDE * (x - z) / size, y / size, ASIDE * (x + z) / size
    both = [a + b for a, b in zip(light, wanted)]
    size = math.hypot(*both)
    return tuple(one / size for one in both) if size > 1e-6 else wanted


def color_of(stage, area=0):
    return COLORS.get((stage, area), WHITE)


def tone(light):
    """How much of a colour stays, by the cosine to the light."""
    column = int(max(0.0, light) * COLUMNS)
    return NONE if column < 1 else LITTLE if column < LIT else FULL
