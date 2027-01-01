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

from arika.stage.planet import shift

STAGE, RUINED = 5, 10
FIRST, SECOND = re.compile('_[12](UV)?an'), re.compile(
    '_[12](UV)?bn|HitBncy')
MOVES = re.compile('Figm')              # on the ground at first
# What breaks counts, by its handler: trees, rocks and houses.
COUNTS = {**dict.fromkeys(range(1, 4), 1), **dict.fromkeys(range(5, 13), 5),
          **dict.fromkeys(range(13, 19), 3)}
# Seconds until a group rises, and for how long: 0x4881D0, 0x4881B0.
RISES = ((13, 7, (0, 21, 22)), (4, 3, (1, 24, 25, 26)), (2, 5, (2, 29, 30)),
         (5, 8, (3,)), (8, 5, (5, 15, 17)))
FRAME = np.float32(1 / 60)              # as exact as the game counts
ALWAYS, NOW_AND_THEN, RISEN = (3, 0.2), (4, 0.65), (5, 2.15)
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


class c_ruin:
    def __init__(self, scene, chooser=random):
        """`scene` is the second of `layouts`."""
        nodes, self.m_chooser = scene['nodes'], chooser
        parents = {child: index for index, node in enumerate(nodes)
                   for child in node['children']}
        self.m_high, self.m_above = {}, {}
        for index, node in enumerate(nodes):
            if MOVES.match(node['name'] or ''):
                self.m_high[node['name']] = node['translation'][1]
                self.m_above[node['name']] = scene['parts'].get(
                    parents.get(index))
        self.restart()

    def restart(self):
        self.m_count = self.m_group = self.m_wait = 0
        self.m_time, self.m_up = np.float32(0), 0.0

    def broke(self, handler):
        self.m_count += COUNTS.get(handler, 0)

    def ruined(self):
        return self.m_count >= RUINED

    def step(self, fights):
        """One frame in the ruins; returns how the earth trembles."""
        quakes = []
        if fights and self.m_group < len(RISES):
            starts, lasts, _numbers = RISES[self.m_group]
            self.m_time = np.float32(self.m_time + FRAME)
            if self.m_time >= starts:
                self.m_up = min(1.0, float(np.float32(
                    self.m_time - starts) / np.float32(lasts)))
                if self.m_up == 1:
                    self.m_group += 1
                    self.m_time, self.m_up = np.float32(0), 0.0
                    quakes.append(RISEN)
        self.m_wait -= 1
        if self.m_wait < 0:
            self.m_wait = 120 + self.m_chooser.randrange(60)
            quakes.append(NOW_AND_THEN)
        return quakes

    def _low(self, name):
        """How far below its place a piece still is, without those above."""
        for group, (_starts, _lasts, numbers) in enumerate(RISES):
            if int(name[4:]) in numbers and group >= self.m_group:
                part = self.m_up if group == self.m_group else 0.0
                return (part - 1) * self.m_high[name]
        return 0.0

    def parts(self):
        """By their names, how those are moved that are not up yet."""
        out = {}
        for name in self.m_high:
            low, above = 0.0, name
            while above is not None:
                low += self._low(above)
                above = self.m_above.get(above)
            if low:
                out[name] = np.array(shift(0.0, low, 0.0))
        return out
