"""Memory cards for the Main menu tab, and the row that shows them.

`c_save_store` holds what the game would keep: the settings, the character
cards of both saves and two memory cards. Everything stays in memory until the
editor closes; no save file is read or written.
"""
import copy

from PySide6 import QtWidgets as W

from arika.screens.native_memory_card import (
    CONDITIONS, c_load_dialog, c_memory_cards, c_save_all_dialog,
    c_save_dialog)
from arika.screens.native_options_menu import default_settings
from arika.screens.native_wishes import c_wish_save

LABELS = {'save': 'Has a save', 'empty': 'No save yet', 'full': 'Full',
          'unformatted': 'Not formatted', 'damaged': 'Damaged save',
          'none': 'No card'}
ASKING = 'Made-up cards'


class c_save_store:
    """The game's memory, shared by the options and the card screens."""

    def __init__(self, examples=()):
        # The two saves, with and without example cards.
        self.m_saves = {True: [list(examples), []], False: [[], []]}
        self.m_examples = True
        self.m_settings = default_settings()
        self.m_cards = c_memory_cards()
        self.m_wishes = c_wish_save()   # what Shenron has freed so far

    def fighters(self):
        return frozenset(self.m_wishes.fighters)

    def saves(self):
        return self.m_saves[self.m_examples]

    def reset_settings(self):
        self.m_settings = default_settings()

    def _packed(self):
        """What saving writes to each slot."""
        return [copy.deepcopy({'cards': held, 'settings': self.m_settings,
                               'wishes': self.m_wishes})
                for held in self.saves()]

    def _dialog(self, dialog):
        self.m_cards.m_auto_save = self.m_settings['auto_save'] == 0
        return dialog

    def load_dialog(self, closed=()):
        return self._dialog(c_load_dialog(self.m_cards, closed=closed))

    def save_dialog(self, slot=None):
        return self._dialog(c_save_dialog(
            self.m_cards, self._packed(), slot=slot))

    def save_all_dialog(self, changed):
        return self._dialog(c_save_all_dialog(
            self.m_cards, self._packed(), changed=changed))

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
                'The made-up memory card in slot %d. Change it to see what '
                'the game says. No file is read or written.' % (slot + 1))
            for condition in CONDITIONS:
                choice.addItem(LABELS[condition], condition)
            choice.activated.connect(
                lambda _index, slot=slot: self._swap(slot))
            layout.addWidget(choice)
            self.m_slots.append(choice)
        self.setVisible(False)

    def _swap(self, slot):
        self.m_cards.m_conditions[slot] = self.m_slots[slot].currentData()

    def refresh(self):
        for choice, condition in zip(self.m_slots, self.m_cards.m_conditions):
            index = choice.findData(condition)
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
