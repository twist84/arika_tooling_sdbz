"""Compare the skill tree's rules with the EU-beta ELF.

Runs 0x2C5E50, 0x2C5F80 and 0x2C6A10 for random fighters that learn one skill
after another. Compares the lit branches and skills, the path, the skills on
offer, what they cost and how far down they are.
"""
import argparse
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.screens.native_card_data import RANK_POINTS
from arika.screens.native_skill_tree import PATH_BYTES, c_skill_tree
from arika.screens.native_skill_tree_data import TREES
from menu_strip_oracle import real
from native_app_oracle import c_native_app

FOLLOW, ADVANCE, DEPTH = 0x2C5E50, 0x2C5F80, 0x2C6A10
FIRST_ROW, ROW, STATE, COUNT = 15, 16, 28, 0x17


class c_native_tree(c_native_app):
    def __init__(self, elf):
        super().__init__(elf)
        self.m_state, self.m_points, self.m_level, self.m_path = (
            self.allocate(64) for _ in range(4))

    def advance(self, fighter, path, points, extra, rank):
        ee = self.m_ee
        ee.write(self.m_path, bytes(path))
        ee.write(self.m_points, struct.pack('<h', points))
        ee.write(self.m_level, b'\0')
        ee.write(self.m_state, bytes(STATE))
        tree = ee.call(FOLLOW, fighter, self.m_path) & 0xFFFFFFFF
        cost = ee.call(ADVANCE, self.m_state, fighter, self.m_points,
                       self.m_level, extra, rank, tree, self.m_path) & 0xFFFF
        first = tree + FIRST_ROW
        rows = [struct.unpack('16b', ee.read(first + ROW * row, ROW))
                for row in range(ee.read(tree + 14, 1)[0])]
        state = ee.read(self.m_state, STATE)
        count = state[COUNT]
        options = [ee.word(self.m_state + 4 + 4 * index) - first
                   for index in range(count)]
        ee.call(DEPTH, tree, self.m_path)
        return (rows, list(ee.read(self.m_path, PATH_BYTES)), options,
                list(state[0x14:0x14 + count]), cost,
                ee.read(self.m_level, 1)[0], real(ee.m_floats[0]))


def model(fighter, path, points, extra, rank):
    tree = c_skill_tree(fighter, path)
    cost, level = tree.advance(points, extra, rank)
    rows = [tuple(value for cell in branches + skills for value in cell)
            for branches, skills in tree.m_rows]
    options = [next(ROW * row + 4 + 4 * column
                    for row, (_branches, skills) in enumerate(tree.m_rows)
                    for column, skill in enumerate(skills) if skill is option)
               for option in tree.m_options]
    return (rows, tree.m_path, options, tree.m_flags, cost, level,
            tree.depth())


def compare_trees(native, seed):
    """Let one fighter learn everything; returns the number of checks."""
    chooser, checks = random.Random(seed), 0
    fighter = tuple(TREES)[seed % len(TREES)]
    path = [0] * PATH_BYTES
    for extra in range(9):
        for points, rank in ((0, 0), (RANK_POINTS, 0),
                             (chooser.randrange(RANK_POINTS),
                              chooser.randrange(4))):
            given = fighter, path, points, extra, rank
            sides = native.advance(*given), model(*given)
            if sides[0] != sides[1]:
                raise AssertionError('ELF divergence in the tree of %r: '
                                     '%r != %r' % ((given,) + sides))
            checks += 1
        tree = c_skill_tree(fighter, path)
        tree.advance(RANK_POINTS, extra, 0)
        if not tree.m_options:
            break
        if len(tree.m_options) > 1:
            tree.choose(chooser.randrange(3))
            tree.take()
        path = tree.m_path
    return checks


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--runs', type=int, default=90)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        native = c_native_tree(stream.read())
    print(sum(compare_trees(native, seed) for seed in range(arguments.runs)),
          'states of', len(TREES), 'trees agree')


if __name__ == '__main__':
    main()
