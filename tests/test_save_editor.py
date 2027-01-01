"""Changing a save by hand: what can be done to a card, and the window."""
import importlib.util
import os
from pathlib import Path
import random
import tempfile
import unittest

from arika.formats.memory_card import c_card_image, open_card
from arika.screens.native_cards import CARDS_PER_SAVE
from arika.screens.native_skill_tree import train
from arika.screens.save_data import FOLDER, VERSIONS, files_of, save_of
from arika.screens.save_file import (
    SKILLS, another, c_save_file, doubts, forget, name_fits, new_card,
    next_skills, skills_for, teaches)
from test_save_data import a_save

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HAS_QT = importlib.util.find_spec('PySide6') is not None
USA = 'BASLUS-21442SDBZ'


class c_card_tests(unittest.TestCase):
    def test_a_new_card_is_one_of_the_game(self):
        card = new_card(2, random.Random(1))
        self.assertEqual((card.name, card.level, card.power), (
            'VEGETA', 1, 0))
        self.assertEqual(doubts(card), [])
        self.assertLess(max(card.serial), 10)
        self.assertNotEqual(another(card).serial, card.serial)

    def test_learning_as_in_the_game(self):
        for fighter in (1, 12, 22, 29):
            card, seen = new_card(fighter), 0
            while next_skills(card) and seen < 20:
                known = card.skills()
                train(card, 0)
                seen += 1
                self.assertGreaterEqual(card.skills(), known)
            self.assertGreaterEqual(card.skills(), 3, fighter)
            self.assertEqual(doubts(card), [], fighter)
            forget(card)
            self.assertEqual((card.skills(), card.level), (0, 1))
            self.assertTrue(next_skills(card))

    def test_skills_by_hand(self):
        card = new_card(1)
        for field, _title, _texts in SKILLS:
            for bit, (name, _tells) in enumerate(skills_for(1, field)):
                self.assertTrue(name)
                teaches(card, field, bit, True)
        self.assertEqual(bin(card.first_skills).count('1'), 1)
        self.assertEqual(card.own_skills, 31)
        self.assertEqual(card.other_skill, 0)           # of Trunks
        self.assertEqual(len(skills_for(12, 'other_skill')), 3)
        self.assertIn('shows only 8', doubts(card)[0])
        teaches(card, 'own_skills', 0, False)
        self.assertEqual(card.own_skills, 30)

    def test_what_the_game_would_not_make(self):
        card = new_card(1)
        card.name, card.color, card.own_skills = ' ', 9, 0x80
        self.assertEqual(len(doubts(card)), 3)

    def test_names(self):
        for name, fits in (('A' * 16, True), ('A' * 17, False),
                           ('\uff21' * 8, True), ('\uff21' * 9, False),
                           ('\U0001f600', False)):
            self.assertEqual(name_fits(name), fits, name)


class c_file_case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.m_path = Path(folder.name) / 'Mcd001.ps2'
        card = c_card_image.new()
        card.write(FOLDER, files_of(a_save(), b'icon'))
        card.write('OTHER', {'OTHER': b'1'})
        self.m_path.write_bytes(card.m_raw)


class c_file_tests(c_file_case):
    def test_changing_and_writing(self):
        file = c_save_file(self.m_path)
        self.assertEqual((file.m_name, file.changed()), (FOLDER, False))
        file.m_save['cards'][0].wins = 7
        self.assertTrue(file.changed())
        file.write()
        self.assertFalse(file.changed())
        files = open_card(self.m_path).read(FOLDER)
        self.assertEqual(save_of(files)['cards'][0].wins, 7)
        self.assertEqual(files['view.ico'], b'icon')
        self.assertEqual(open_card(self.m_path).read('OTHER'),
                         {'OTHER': b'1'})

    def test_somebody_else_writes(self):
        one, two = c_save_file(self.m_path), c_save_file(self.m_path)
        self.assertFalse(two.elsewhere())
        one.m_save['cards'].pop()
        one.write()
        self.assertTrue(two.elsewhere())

    def test_a_save_of_another_version(self):
        file = c_save_file(self.m_path)
        cards = file.m_save['cards']
        file.begin(USA)
        file.m_save['cards'] += cards
        with self.assertRaises(ValueError):             # no icon
            file.write()
        file.m_icon = b'icon'
        file.write()
        self.assertEqual(file.names(), [FOLDER, USA])
        self.assertEqual(save_of(open_card(self.m_path).read(USA), USA)[
            'cards'], cards)
        with self.assertRaises(ValueError):
            file.begin(USA)

    def test_locking_a_fighter_again(self):
        file = c_save_file(self.m_path)
        file.m_save['cards'].clear()
        file.m_save['wishes'].fighters -= {11, 29}
        file.write()
        self.assertFalse({11, 29} & file.m_save['wishes'].fighters)


@unittest.skipUnless(HAS_QT, 'needs PySide6')
class c_window_tests(c_file_case):
    def setUp(self):
        super().setUp()
        from PySide6 import QtWidgets as W
        from arika.screens.options_menu_preview import c_options_menu_view
        from arika.screens.save_editor import c_save_editor
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = c_save_editor(c_options_menu_view({}))
        self.addCleanup(self.m_editor.deleteLater)
        self.m_asked, self.m_answer, self.m_told = [], True, []
        self.m_editor._sure = lambda text: (
            self.m_asked.append(text), self.m_answer)[1]
        self.m_editor._problem = self.m_told.append
        self.assertTrue(self.m_editor.open(self.m_path))

    def test_looking_changes_nothing(self):
        editor = self.m_editor
        for row in range(editor.m_list.count()):
            editor.m_list.setCurrentRow(row)
            for page in range(editor.m_tabs.count()):
                editor.m_tabs.setCurrentIndex(page)
        self.assertFalse(editor.m_file.changed())
        self.assertFalse(editor.m_write.isEnabled())
        editor.grab()

    def test_changing_a_card(self):
        editor, card = self.m_editor, self.m_editor.card()
        name = editor.m_fields['name']
        name.setText('TWIST')
        name.textEdited.emit('TWIST')
        editor.m_fields['power'].setValue(999999999999)
        editor.m_balls[6].setChecked(True)
        editor.m_balls[0].setChecked(False)
        self.assertEqual((card.name, card.power, card.balls & 0x41),
                         ('TWIST', 999999999999, 0x40))
        self.assertIn('TWIST', editor.m_list.item(0).text())
        name.setText('X' * 17)
        name.textEdited.emit('X' * 17)
        self.assertEqual((card.name, name.text()), ('TWIST', 'TWIST'))
        self.assertTrue(editor.windowTitle().endswith('*'))
        self.assertTrue(editor.write())
        self.assertEqual(save_of(open_card(self.m_path).read(FOLDER))[
            'cards'][0].name, 'TWIST')
        self.assertFalse(editor.m_write.isEnabled())

    def test_skills(self):
        from PySide6 import QtCore as C
        editor, card = self.m_editor, self.m_editor.card()
        editor.forget()
        self.assertEqual(card.skills(), 0)
        editor.learn(0)
        self.assertEqual(card.skills(), 1)
        moves = editor.m_skills.topLevelItem(2)
        for place in (3, 5):
            moves.child(place).setCheckState(0, C.Qt.CheckState.Checked)
        self.assertEqual(card.first_skills, 1 << 5)
        self.assertEqual(moves.child(3).checkState(0),
                         C.Qt.CheckState.Unchecked)
        who = editor.m_fields['fighter']
        who.setCurrentIndex(who.findData(4))
        who.activated.emit(who.currentIndex())
        self.assertEqual((card.fighter, card.skills()), (4, 0))

    def test_the_list(self):
        editor = self.m_editor
        first, count = editor.card(), len(editor.cards())
        editor.move_card(1)
        self.assertIs(editor.cards()[1], first)
        editor.keep()
        editor.paste()
        self.assertEqual(editor.cards()[-1].power, first.power)
        editor.delete()
        self.assertEqual(len(editor.cards()), count)
        while len(editor.cards()) < CARDS_PER_SAVE:
            editor.add()
        self.assertFalse(editor.m_actions['New'].isEnabled())
        editor.add()
        self.assertEqual(len(editor.cards()), CARDS_PER_SAVE)

    def test_the_save_its_options_and_its_ranking(self):
        editor = self.m_editor
        save = editor.save()
        editor.m_shared['fighter', 27].setChecked(True)
        editor.m_shared['bit', 0x400].setChecked(True)
        editor.m_shared['count', 'finished'].setValue(5)
        editor.m_options['bgm_volume'].setValue(3)
        editor.m_ranking.item(0, 2).setText('1,234')
        editor.m_ranking.item(1, 2).setText('many')
        self.assertIn(27, save['wishes'].fighters)
        self.assertTrue(save['wishes'].bits & 0x400)
        self.assertEqual(save['wishes'].finished, 5)
        self.assertEqual(save['settings']['bgm_volume'], 3)
        self.assertEqual(save['ranking'][0][2], 1234)
        self.assertEqual(editor.m_ranking.item(1, 2).text(),
                         '{:,}'.format(save['ranking'][1][2]))

    def test_nothing_gets_lost_unasked(self):
        editor = self.m_editor
        editor.revert()
        self.assertEqual(self.m_asked, [])
        editor.m_fields['wins'].setValue(5)
        self.m_answer = False
        editor.revert()
        self.assertFalse(editor.open(self.m_path))
        self.assertEqual((editor.card().wins, len(self.m_asked)), (5, 2))
        self.m_answer = True
        editor.revert()
        self.assertFalse(editor.m_file.changed())
        other = c_save_file(self.m_path)
        other.m_save['cards'].pop()
        other.write()
        self.m_answer = False
        editor.m_fields['wins'].setValue(6)
        self.assertFalse(editor.write())
        self.assertIn('has changed', self.m_asked[-1])

    def test_a_copy_into_another_version(self):
        editor = self.m_editor
        editor.keep()
        card = editor.m_kept
        editor.m_file.m_icon = b'icon'
        editor.m_saves.setCurrentIndex(editor.m_saves.findData(USA))
        editor._choose_save(0)
        self.assertEqual((editor.m_file.m_name, editor.cards()), (USA, []))
        editor.paste()
        self.assertTrue(editor.write())
        self.assertEqual(editor.m_file.names(), [FOLDER, USA])
        self.assertEqual(editor.cards()[0].power, card.power)
        self.assertEqual(editor.m_saves.count(), len(VERSIONS))

    def test_what_cannot_be_opened(self):
        self.assertFalse(self.m_editor.open(self.m_path.with_name('none')))
        self.assertEqual(len(self.m_told), 1)
        empty = self.m_path.with_name('Mcd002.ps2')
        empty.write_bytes(c_card_image.new().m_raw)
        self.assertTrue(self.m_editor.open(empty))
        self.assertIsNone(self.m_editor.save())
        self.assertIn('no save of this game', self.m_editor.m_status.text())

    def test_it_can_be_small(self):
        self.assertLess(self.m_editor.minimumSizeHint().width(), 700)
        self.assertLess(self.m_editor.minimumSizeHint().height(), 450)


if __name__ == '__main__':
    unittest.main()
