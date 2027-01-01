"""Memory cards for the Main menu tab, and the row that shows them.

`c_save_store` holds what the game would keep: the settings, the character
cards of both saves and two memory cards. They are made up and stay in memory
until somebody puts a card file of PCSX2 into a slot.
"""
import copy

from PySide6 import QtWidgets as W

from arika.screens.card_files import c_card_files
from arika.screens.native_memory_card import (
    CONDITIONS, c_load_dialog, c_save_all_dialog, c_save_dialog)
from arika.screens.native_options_menu import default_settings
from arika.screens.native_wishes import c_wish_save

LABELS = {'save': 'Has a save', 'empty': 'No save yet', 'full': 'Full',
          'unformatted': 'Not formatted', 'damaged': 'Damaged save',
          'none': 'No card'}
ASKING = 'Memory cards'
FILE, OPENS, FOLDERS, MAKES = 'file', 'opens', 'folders', 'makes'
# What one can put into a slot besides the made-up cards.
WAYS = ((OPENS, 'Card file\u2026'), (FOLDERS, 'Card folder\u2026'),
        (MAKES, 'New card file\u2026'))
CARD_FILES = 'PS2 memory cards (*.ps2 *.bin *.mc2);;All files (*)'


def choose_path(parent, title, way, name=''):
    """Ask for a card file, a card folder or a new file; empty when not."""
    if way == FOLDERS:
        return W.QFileDialog.getExistingDirectory(parent, title)
    ask, name = (W.QFileDialog.getSaveFileName, name) if way == MAKES else (
        W.QFileDialog.getOpenFileName, '')
    return ask(parent, title, name, CARD_FILES)[0]


def choose_card(parent, cards, slot, way=OPENS):
    """Ask for a card and put it into a slot; true when that worked."""
    path = choose_path(parent, 'Memory card for slot %d' % (slot + 1), way,
                       'Mcd%03d.ps2' % (slot + 1))
    if not path:
        return False
    try:
        (cards.make if way == MAKES else cards.put)(slot, path)
    except FileExistsError:
        problem = 'That file is there already. Open it instead.'
    except (OSError, ValueError) as error:
        problem = 'This card cannot be used: %s' % error
    else:
        return True
    W.QMessageBox.warning(parent, 'Memory card', problem)
    return False


class c_save_store:
    """The game's memory, shared by the options and the card screens."""

    def __init__(self, examples=()):
        # The two saves, with and without example cards.
        self.m_saves = {True: [list(examples), []], False: [[], []]}
        self.m_examples = True
        self.m_settings = default_settings()
        self.m_cards = c_card_files()
        self.m_wishes = c_wish_save()   # what Shenron has freed so far
        self.m_ranking = None           # the entries, if not the first ones
        self.m_kept = None              # all settings as they were read

    def fighters(self):
        return frozenset(self.m_wishes.fighters)

    def saves(self):
        return self.m_saves[self.m_examples]

    def reset_settings(self):
        self.m_settings = default_settings()

    def _packed(self):
        """What saving writes to each slot."""
        return [copy.deepcopy({'cards': held, 'settings': self.m_settings,
                               'wishes': self.m_wishes,
                               'ranking': self.m_ranking,
                               'kept': self.m_kept})
                for held in self.saves()]

    def _dialog(self, dialog):
        self.m_cards.m_auto_save = self.m_settings['auto_save'] == 0
        return dialog

    def load_dialog(self, closed=()):
        return self._dialog(c_load_dialog(self.m_cards, closed=closed))

    def save_dialog(self, slot=None):
        return self._dialog(c_save_dialog(
            self.m_cards, self._packed(), slot=slot))

    def save_all_dialog(self, changed, quiet=False):
        return self._dialog(c_save_all_dialog(
            self.m_cards, self._packed(), changed=changed, quiet=quiet))

    def save_changed(self, cards):
        """After a match, with Auto-Save: the saves of these cards, or None."""
        slots = [slot for slot, held in enumerate(self.saves()) if any(
            card is one for one in held for card in cards)]
        return self.save_all_dialog(slots, True) if slots and (
            self.m_settings['auto_save'] == 0) else None

    def finish(self, dialog):
        """Take over what a dialog did; true when a save was read.

        Each slot belongs to one save. The settings and what the wishes have
        freed come from the first slot only (0x405498).
        """
        self.m_settings['auto_save'] = 0 if self.m_cards.m_auto_save else 1
        if not getattr(dialog, 'm_loaded', False):
            return False
        saved = self.m_cards.m_saves[dialog.m_slot]
        if saved is not None:
            saved = copy.deepcopy(saved)
            self.saves()[dialog.m_slot] = saved['cards']
            if dialog.m_slot == 0:
                self.m_settings.clear()
                self.m_settings.update(saved['settings'])
                self.m_wishes = saved['wishes']
                self.m_ranking = saved['ranking']
                self.m_kept = saved['kept']
        return True


class c_card_slots(W.QWidget):
    """What is in the two slots. Changing it swaps the card at once."""

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.m_cards = store.m_cards
        layout = W.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.m_slots = []
        for slot in range(2):
            layout.addWidget(W.QLabel('Slot %d' % (slot + 1)))
            choice = W.QComboBox()
            choice.setToolTip(
                'What is in slot %d. A made-up card shows what the game '
                'says; nothing is written. A card file or folder is one of '
                'PCSX2 (Mcd001.ps2): saving writes to it, and the first time '
                'keeps a copy beside it. Close PCSX2 before.' % (slot + 1))
            for condition in CONDITIONS:
                choice.addItem(LABELS[condition], condition)
            choice.insertSeparator(choice.count())
            for way, text in WAYS:
                choice.addItem(text, way)
            choice.activated.connect(
                lambda _index, slot=slot: self._swap(slot))
            layout.addWidget(choice)
            self.m_slots.append(choice)
        self.setVisible(False)

    def _swap(self, slot):
        what = self.m_slots[slot].currentData()
        if what in dict(WAYS):
            choose_card(self, self.m_cards, slot, what)
        elif what != FILE:
            if self.m_cards.m_paths[slot] is not None:
                self.m_cards.put(slot, None)
            self.m_cards.m_conditions[slot] = what
        self.refresh()

    def refresh(self):
        for choice, condition, path in zip(
                self.m_slots, self.m_cards.m_conditions,
                self.m_cards.m_paths):
            shown = choice.findData(FILE)
            if path is None and shown >= 0:
                choice.removeItem(shown)
            elif path is not None:
                if shown < 0:
                    choice.insertItem(0, '', FILE)
                text = '%s: %s' % (path.name, LABELS[condition].lower())
                if choice.itemText(0) != text:
                    choice.setItemText(0, text)
            index = choice.findData(FILE if path is not None else condition)
            if index != choice.currentIndex():
                choice.setCurrentIndex(index)


class c_dialog_host:
    """Lets a bar run one dialog on top of its screen."""

    m_dialog = m_answered = None
    m_play = staticmethod(lambda _sounds: None)     # gets each frame's sounds

    def ask(self, dialog, answered):
        """Run a dialog, then call `answered(whether a save was read)`."""
        self.m_dialog, self.m_answered = dialog, answered

    def step_dialog(self, pressed):
        """One frame; true while the dialog takes the buttons."""
        if self.m_dialog is None:
            return False
        self.m_play(self.m_dialog.step(pressed))
        self.m_slots.refresh()
        if self.m_slots.isHidden() and not self.m_dialog.m_window.is_closed():
            self.m_slots.setVisible(True)
            self._say(ASKING)
        if self.m_dialog.done():
            dialog, answered = self.m_dialog, self.m_answered
            self.drop_dialog()
            answered(self.m_store.finish(dialog))
        return True

    def drop_dialog(self):
        self.m_dialog = self.m_answered = None
        self.m_slots.setVisible(False)

    def dialog_commands(self):
        """The dialog's picture; it lies above the fade (0x4F8D98)."""
        out = []
        if self.m_dialog is not None:
            self.m_dialog.draw(out)
        return out
