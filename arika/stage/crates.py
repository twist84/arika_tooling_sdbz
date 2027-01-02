"""The things that stand in the training room, stage 10 (0x297030).

Its file has all of them over each other: three shapes, each as strong as one
of four names tells. Only those that the pause menu asks for are there.
"""
import re

from arika import rules

NONE, CENTRAL, DOTTED = range(3)
BOX, PILLAR, STAND = range(3)
STRONG = 3                              # the strength that nothing breaks
CRATE = re.compile('[abc][tmhg]00_In[0-9]+$')


def crates(spread, shape, strength):
    """The nodes that are there; `arika_rules::crates` tells which."""
    return frozenset(rules.crates(spread, shape, strength))


def crate_of(names, parents, index):
    """Which of them a node belongs to, or None."""
    while index is not None and index >= 0:
        if CRATE.match(names[index] or ''):
            return names[index]
        index = parents.get(index)
    return None
