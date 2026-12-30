"""The things that stand in the training room, stage 10 (0x297030).

Its file has all of them over each other: three shapes, each as strong as one
of four names tells. Only those that the pause menu asks for are there.
"""
import re

NONE, CENTRAL, DOTTED = range(3)
BOX, PILLAR, STAND = range(3)
STRONG = 3                              # the strength that nothing breaks
SHAPES, STRENGTHS = 'abc', 'tmhg'       # as in the names of the nodes
# The places of each shape when there are several of it: the first, and the
# one after the last. The first place of all is the middle of the room.
PLACES = (0, 9), (0, 5), (1, 4)
CRATE = re.compile('[abc][tmhg]00_In[0-9]+$')


def crates(spread, shape, strength):
    """The nodes that are there."""
    if spread == NONE:
        return frozenset()
    first, end = (0, 1) if spread == CENTRAL else PLACES[shape]
    return frozenset('%s%s00_In%d' % (
        SHAPES[shape], STRENGTHS[strength], index + 1)
        for index in range(first, end))


def crate_of(names, parents, index):
    """Which of them a node belongs to, or None."""
    while index is not None and index >= 0:
        if CRATE.match(names[index] or ''):
            return names[index]
        index = parents.get(index)
    return None
