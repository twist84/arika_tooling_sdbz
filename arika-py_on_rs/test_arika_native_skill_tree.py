"""The skill tree: rules, tables and comparison with the original code."""
import os
from pathlib import Path
import unittest

import skill_tree_oracle as oracle
from arika_native_card_data import (
    OTHER_ICONS, OWN_ICONS, SECOND_ICONS, THIRD_ICONS, YOUNG_LEVEL)
from arika_native_cards import c_card
from arika_native_skill_tree import (
    NONE, OTHER, OWN, SECOND, THIRD, TITLE, c_skill_tree, c_tree_panel, learn)
from arika_native_skill_tree_data import BRANCHES, TREES

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def train(card, choose=0):
    """Learn one skill; returns it, or nothing at the end of the tree."""
    tree = c_skill_tree(card.fighter, card.path)
    tree.advance(1800, card.extra, 0)
    if not tree.m_options:
        return None
    if len(tree.m_options) > 1:
        for _ in range(choose):
            tree.choose(1)
        tree.take()
    card.path = bytes(tree.m_path)
    learn(card, tree.option())
    return tree.option()


class c_rule_tests(unittest.TestCase):
    def test_every_fighter_grows_up(self):
        for fighter in TREES:
            for choose in range(3):
                with self.subTest(fighter=fighter, choose=choose):
                    card = c_card('A', fighter, 1)
                    while card.level < YOUNG_LEVEL:
                        self.assertIsNotNone(train(card, choose))
                    self.assertEqual(card.extra, card.skills())
                    self.assertEqual(card.rank, 0)

    def test_a_skill_costs_points_or_a_rank(self):
        card = c_card('A', 1, 1, points=700, rank=0)
        train(card)
        self.assertEqual((card.points, card.level), (0, 2))
        card.points, card.rank = 300, 2
        train(card)
        self.assertEqual((card.points, card.rank), (300, 1))

    def test_too_few_points_offer_nothing(self):
        tree = c_skill_tree(1)
        self.assertEqual(tree.advance(699, 0, 0)[0], 700)
        self.assertEqual(tree.m_options, [])
        tree.advance(700, 0, 0)
        self.assertEqual(len(tree.m_options), 2)
        self.assertFalse(tree.choose(-1))
        self.assertTrue(tree.choose(1))
        self.assertIs(tree.option(), tree.m_options[1])

    def test_tables_fit_together(self):
        icons = {SECOND: SECOND_ICONS, THIRD: THIRD_ICONS, OTHER: OTHER_ICONS}
        for fighter, rows in TREES.items():
            for row in rows:
                for kind, _flags in row[:2]:
                    self.assertTrue(kind == NONE or kind in BRANCHES)
                for kind, number, level, _flags in row[2:]:
                    if kind in (0, TITLE):
                        continue
                    self.assertLess(number, len(
                        OWN_ICONS[fighter] if kind == OWN else icons[kind]))
                    self.assertIn(level, range(2, 6))

    def test_the_panel_rolls_and_closes(self):
        panel = c_tree_panel()
        panel.set(c_card('A', 1, 1))
        panel.open()
        panel.run(panel.LOOK)
        for _ in range(11):
            panel.update(())
        self.assertTrue(panel.is_open())
        top = panel.m_scroll
        panel.update(('down',))
        self.assertEqual(panel.m_scroll, top - 2.0)
        out = []
        panel.draw(out)
        self.assertGreater(len(out), 20)
        panel.update(('cancel',))
        self.assertFalse(panel.busy())
        panel.close()
        for _ in range(12):
            panel.update(())
        self.assertTrue(panel.is_closed())


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    def test_every_tree_matches(self):
        native = oracle.c_native_tree(Path(ELF).read_bytes())
        for seed in range(2 * len(TREES)):
            with self.subTest(seed=seed):
                self.assertGreater(oracle.compare_trees(native, seed), 12)


if __name__ == '__main__':
    unittest.main()
