"""Stage 5 is ruined once enough of it broke, and its ground breaks up.

One layout has both looks. Pieces with `an` in their names are of the first,
those with `bn` and the obstacles `HitBncy` of the second (0x26E520, 0x26ED00).
What breaks counts (0x2708F0), and the next round begins in the ruins from ten
on (0x26E470). There five groups of pieces rise one after the other, but only
while a round is fought, and the earth trembles (0x26F830).
"""
import random
import re

import numpy as np

from arika.rules import (  # noqa: F401
    ALWAYS, COUNTS, NOW_AND_THEN, RISEN, RISES, c_ruin_rules)
from arika.stage.planet import shift

STAGE = 5
FIRST, SECOND = re.compile('_[12](UV)?an'), re.compile(
    '_[12](UV)?bn|HitBncy')
MOVES = re.compile('Figm')              # on the ground at first
# How the water flows: `_1UV?nsgmk19` with a number, frames that each picture
# of it stays, and how many there are (0x488210, 0x488280).
FLOWS = re.compile('_1UV([ab])nsgmk19([0-9]+)$')


def _layout(scene, gone, moves):
    nodes = [dict(node) for node in scene['nodes']]
    for node in nodes:
        node['children'] = [child for child in node['children'] if (
            not gone.match(nodes[child]['name'] or ''))]
        if moves and MOVES.match(node['name'] or ''):
            node['translation'] = [0.0, 0.0, 0.0]
    return {**scene, 'nodes': nodes}


def layouts(scene):
    """The stage before and after; the second one tells what rises.

    Its `parts` have the last of the pieces that rise above each node.
    """
    after = _layout(scene, FIRST, False)
    names = {'Figm%02d' % number for *_times, numbers in RISES
             for number in numbers}
    parts, waiting = {}, [(scene['stage_root'], None)]
    while waiting:
        index, part = waiting.pop()
        node = after['nodes'][index]
        part = node['name'] if node['name'] in names else part
        if part:
            parts[index] = part
        waiting += [(child, part) for child in node['children']]
    return _layout(scene, SECOND, True), {**after, 'parts': parts}


def flows(scene):
    """The names of the water."""
    return {node['name'] for node in scene['nodes'] if FLOWS.match(
        node['name'] or '')}


def flow(name, frame):
    """0x26F490, 0x26F830: how far the picture of some water is moved."""
    match = FLOWS.match(name) if isinstance(name, str) else None
    if match is None:
        return 0, 0
    number = int(match[2])
    if match[1] == 'b':
        first, lasts, count = 0, 10, 1 if number == 4 else 8
    elif 4 <= number < 8:
        first, lasts, count = number - 4, 10, 4
    else:
        first, lasts, count = 0, 20, 8
    place = (first + frame // lasts) % count
    return place % 4 / 4, place // 4 / 2


class c_ruin(c_ruin_rules):
    """The rules are in `arika_rules::ruin`; here are the pieces of the file."""

    def __init__(self, scene, chooser=random):
        """`scene` is the second of `layouts`."""
        nodes = scene['nodes']
        parents = {child: index for index, node in enumerate(nodes)
                   for child in node['children']}
        self.rules([(node['name'], node['translation'][1], scene[
            'parts'].get(parents.get(index)))
            for index, node in enumerate(nodes)
            if MOVES.match(node['name'] or '')], chooser)

    def parts(self):
        """By their names, how those are moved that are not up yet."""
        return {name: np.array(shift(0.0, low, 0.0))
                for name, low in self.lows()}
