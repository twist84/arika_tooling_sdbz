"""What the skills of a card change in a fight, and the original's numbers."""
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest


from arika.fight.fighter import DASHES, c_fighter, c_moves
from arika.fight.fighter_reactions import EATS, HIT, LIE
from arika.fight.fighter_specials import SPECIAL
from arika.fight.game import c_run
from arika.screens.native_cards import c_card
from arika.fight.native_hit_data import HEALTH
from arika.fight.native_preset_data import CARDS, DRAWN, PLACES
from arika.rules import card_turns
from arika.fight.skills import (
    ALL_HITS, SHOTS_ONLY, STATS, SYSTEM, c_skills)
from arika.fight.survivor import c_survivor
from test_fighter import c_lengths

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
GUARDED, LITTLE_HEALTH = 44, 0.35
PARTS = 'attack', 'defence', 'recovery', 'super by attacks', (
    'super by being hit')
# What these add to those with little health.
WAKES = {'assault style': (0.25, -0.2, 0.0, 0.0, 0.0),
         'omega charge': (0.4, 0.3, 0.5, 0.0, 0.0),
         'infinite rage': (0.0, 0.0, 0.0, 0.5, 0.5),
         'enhanced force': (0.1, 0.1, 0.1, 0.0, 0.0)}


def a_pair(*skills, numbers=(1, 2)):
    pair = [c_fighter(c_moves(number, c_lengths()), (x, 0.0, 0.0),
                      skills=skill)
            for number, x, skill in zip(numbers, (-3, 3), (
                *skills, c_skills(), c_skills()))]
    pair[0].m_other, pair[1].m_other = pair[1], pair[0]
    for fighter in pair:
        fighter.begin()
    return pair


def a_hit(**values):
    return SimpleNamespace(**{**dict(
        m_flags=0, m_breaks=0, m_damage=5, m_reward=8, m_kind=0, m_push=0,
        m_block=0, m_stun=0, m_stop=4, m_sound=0, m_spark=0, m_shake=0,
        m_shakes=0), **values})


class c_skill_tests(unittest.TestCase):
    def test_all_skills_have_a_place(self):
        self.assertEqual((len(STATS), len(SYSTEM)), (11, 17))
        card = c_card(second_skills=1 << STATS['weight'], third_skills=1 << 3,
                      fourth_skills=1 << SYSTEM['dragon soul'])
        skills = c_skills.of(card)
        self.assertTrue(skills.raises('weight'))
        self.assertTrue(skills.knows('senzu bean'))
        self.assertTrue(skills.knows('dragon soul'))
        self.assertFalse(skills.raises('attack') or skills.knows(
            'dragon rage'))

    def test_the_gauges(self):
        skills = c_skills(('action gauge', 'super gauge'), (
            'dragon vitality', 'dragon soul'))
        one, two = a_pair(skills)
        self.assertEqual((one.m_most_ki, two.m_most_ki), (120.0, 80.0))
        self.assertEqual(skills.begins(), 160)
        one.m_skills = c_skills(('recovery',), ('dragon heart',))
        one.m_ki = two.m_ki = 10.0
        for fighter in (one, two):
            fighter.step(0)
        self.assertAlmostEqual((one.m_ki - 10) / (two.m_ki - 10), 1.2, 5)

    def test_the_super_gauge_by_hits(self):
        one, two = a_pair(c_skills(('super by attacks',)), c_skills(
            ('super by being hit',), ('dragon rage',)))
        one.gain_by(40)
        two.gain_by(40, True)
        self.assertEqual((one.m_super, two.m_super), (50, 42))

    def test_attack_and_defence(self):
        plain = a_pair()
        strong = a_pair(c_skills(('attack',)))
        tough = a_pair(c_skills(), c_skills(('defence',)))
        hit = a_hit(m_damage=8)
        damages = [two._damage(hit, one=one)
                   for one, two in (plain, strong, tough)]
        self.assertGreater(damages[1], damages[0])
        self.assertLess(damages[2], damages[0])

    def test_weight(self):
        one, two = a_pair(c_skills(('weight',)))
        self.assertEqual(one.weight(), two.weight() + 1)
        two.m_skills = c_skills(('impact',))
        self.assertEqual(one.weight(), two.weight())

    def test_with_little_health(self):
        for name, parts in WAKES.items():
            skills = c_skills(system=(name,))
            one, _two = a_pair(skills)
            one.enter(0)
            self.assertFalse(skills.m_awake)
            one.m_health = int(LITTLE_HEALTH * HEALTH) - 1
            one.enter(0)
            self.assertTrue(skills.m_awake)
            for part, amount in zip(PARTS, parts):
                self.assertAlmostEqual(float(skills.part(part)), amount, 6)
            self.assertEqual(skills.guards(), name != 'omega charge')
            told = [news[1] for news in one.m_news if news[0] == 'wakes']
            self.assertEqual(told, [] if name == 'infinite rage' else [(
                round(100 * parts[0]), round(100 * parts[1]),
                name != 'omega charge')])

    def test_a_move_at_the_last_moment_is_told(self):
        for last in (False, True):
            one, _two = a_pair()
            one.m_news, one.m_reversal = [], last
            one.m_specials.m_used = one.m_specials.m_moves[0][1][0]
            one.enter(SPECIAL, 0)
            self.assertEqual(('reversal', 10) in one.m_news, last)

    def test_armour(self):
        skills = c_skills(system=('armor strike', 'shield sprint'))
        for before, state, armour in ((18, 53, ALL_HITS), (0, 53, 0),
                                      (0, 26, SHOTS_ONLY), (0, 0, 0)):
            one, _two = a_pair(skills)
            card_turns(one, state, before)
            self.assertEqual(skills.m_armour, armour)
        self.assertIn(18, DASHES)
        for shot in (False, True):
            one, two = a_pair(skills)
            skills.m_armour = SHOTS_ONLY
            before = one.m_health
            one.take(a_hit(m_flags=0x80 * shot), two, 0.0)
            self.assertLess(one.m_health, before)
            self.assertEqual(one.m_state == HIT, not shot)
            self.assertFalse(skills.stands(0, True))        # only once

    def test_a_senzu_bean(self):
        skills = c_skills(system=('senzu bean',))
        one, _two = a_pair(skills)
        one.m_super, one.m_health = 60, 0
        self.assertFalse(one.beaten())
        one.enter(LIE)
        for _frame in range(40):
            one.step(0)
            one.look()
            if one.m_state == EATS:
                break
        self.assertEqual(one.m_state, EATS)
        for _frame in range(290):
            one.step(0)
            one.look()
            self.assertFalse(one.beaten())
        self.assertEqual(one.m_super, 0)
        self.assertEqual(one.m_health, 2 * 60 + 30)
        self.assertEqual(one.m_state, 0)
        one.m_health = 0
        self.assertTrue(one.beaten())               # there was only one

    def test_out_of_a_super_and_out_of_a_guard(self):
        skills = c_skills(system=('super cancel', 'guard cancel'))
        one, two = a_pair(skills)
        specials, one.m_super = one.m_specials, 240
        place = next(place for place, (kind, _rows) in enumerate(
            specials.m_moves) if kind == 104)
        one.m_state, one.m_kind = SPECIAL, 6
        self.assertFalse(specials._ready(one, 104))
        two.take(a_hit(m_flags=2), one, 0.0)
        self.assertTrue(specials._ready(one, 104))
        self.assertFalse(specials._ready(one, 4))
        one.m_kind = 104
        self.assertFalse(specials._ready(one, 104))
        one.m_kind = 6
        specials.m_used = specials.m_moves[place][1][0]
        one.enter(SPECIAL, place)
        self.assertEqual(skills.hurts(), 0.95)
        self.assertFalse(skills.m_opens)
        one.m_state, skills.m_escapes = GUARDED, 5
        self.assertTrue(specials._ready(one, 104))
        one.m_super = 159
        self.assertFalse(specials._ready(one, 104))
        one.m_super, skills.m_escapes = 240, 0
        self.assertFalse(specials._ready(one, 104))

    def test_the_cards_of_opponents(self):
        run = c_run(1, chooser=random.Random(4))
        for place in range(len(run.m_opponents)):
            run.m_place = place
            mine, other = run.skills()
            self.assertEqual((mine.m_stats, mine.m_system), (0, 0))
            self.assertIs(run.skills()[1], other)
        run = c_survivor(1, chooser=random.Random(4), skills=c_skills(
            ('super gauge',)))
        self.assertEqual(run.m_super, 80)
        self.assertEqual(run.skills()[0].begins(), 80)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from stage_break_oracle import c_break_oracle
        cls.m_ee = c_break_oracle(Path(ELF).read_bytes())

    def _at(self, place, form):
        return struct.unpack(form, self.m_ee.read(
            place, struct.calcsize(form)))

    def test_the_cards_of_opponents(self):
        def upto(values):
            return values[:next((place for place, value in enumerate(
                values) if value < 0), len(values))]
        for number, cards in CARDS.items():
            table = self.m_ee.word(0x475450 + 4 * number)
            self.assertEqual(len(cards), 13)
            for place, (stats, system, moves, own) in enumerate(
                    cards):
                card = self.m_ee.word(table + 4 * place)
                self.assertEqual(upto(self._at(card + 0x1A, '<4b')), stats)
                self.assertEqual(upto(self._at(card + 0x1E, '<2b')), system)
                self.assertEqual(upto(self._at(card + 0x20, '<2b')), moves)
                self.assertEqual(upto(self._at(card + 0xE, '<6h')), own)
        for row, places in zip((0, 2), PLACES):
            self.assertEqual(self._at(
                0x4B2470 + 10 * row, '<%db' % len(places)), places)
        self.assertEqual(self._at(0x4FC7C4, '<4b'), DRAWN)

    def test_the_tables(self):
        drinks = c_skills(system=('energy drain',))
        self.assertEqual(self._at(0x4C13B0, '<20i'), tuple(
            map(drinks.drains, range(20))))
        rows = {number: self._at(0x4C1810 + 20 * place, '<5f')
                for place, number in enumerate(self._at(0x4C1800, '<4i'))}
        masks, kinds = self._at(0x4C17A0, '<10I'), self._at(0x4C17D0, '<10i')
        told = {}
        for mask, kind in zip(masks, kinds):        # what a skill reads
            tells = c_skills(system=mask).tells()
            self.assertEqual(kind < 0, tells is None)
            self.assertEqual(told.setdefault(tells, kind), kind)
        self.assertEqual(sorted(told.values()), [-1, 3, 4, 5, 6, 7, 8])
        for name, parts in WAKES.items():
            for one, two in zip(rows[SYSTEM[name]], parts):
                self.assertAlmostEqual(one, two, 6)
        self.assertAlmostEqual(self._at(0x4F8144, '<f')[0], LITTLE_HEALTH, 6)
        for count, hurts in enumerate(self._at(0x4C1860, '<4f')):
            skills = c_skills()
            skills.m_cancelled = count
            self.assertAlmostEqual(hurts, skills.hurts(), 6)
        armoured = c_skills()
        armoured.armour(ALL_HITS)
        mask = self._at(0x47C4D0, '<4I')
        self.assertEqual({kind for kind in range(128) if (
            mask[kind // 32] >> kind % 32 & 1)}, {
                kind for kind in range(128) if armoured.stands(kind, True)})

    def test_the_stats(self):
        """0x1CE38C: how much each of them raises."""
        for place, name in zip((0x1CE3A0, 0x1CE3D8, 0x1CE410, 0x1CE448,
                                0x1CE47C), PARTS):
            high, low = (self.m_ee.word(place + 4 * k) for k in range(2))
            low = low & 0xFFFF if low >> 26 == 0xD else 0
            value = struct.unpack('<f', struct.pack(
                '<I', (high & 0xFFFF) << 16 | low))[0]
            self.assertEqual(c_skills(stats=(name,)).part(name), value)

    def test_a_cancelled_super(self):
        """0x1F1160"""
        ee = self.m_ee
        place = ee.allocate(0x20)
        ee.write_int(place + 4, 1, 4)
        for count in range(7):
            ee.write_int(place + 12, count, 4)
            ee.call(0x1F1160, place)
            skills = c_skills(system=('super cancel',))
            skills.m_cancelled = count
            self.assertAlmostEqual(struct.unpack('<f', struct.pack(
                '<I', ee.m_floats[0]))[0], skills.hurts(), 6)


if __name__ == '__main__':
    unittest.main()
