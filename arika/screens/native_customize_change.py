"""Changing a character card (EU beta, 0x416040)."""
import copy

from arika.formats import builds
from arika.screens.native_card_data import MESSAGES, RANK_POINTS, YOUNG_LEVEL
from arika.screens.native_card_frame import (
    c_card_frame, c_skill_strip, c_spoken_message, skill_text)
from arika.screens.native_card_inherit import KINDS, c_offer_panel, inherit
from arika.screens.native_card_sheet import c_card_sheet, c_name_entry
from arika.screens.native_cards import c_card_row, c_heading, c_message_window
from arika.screens.native_customize_data import HEADINGS
from arika.screens.native_card_data import FIGHTERS
from arika.screens.native_skill_tree import c_tree_panel, learn


class c_change_screen:
    """Pick a card, then what to do with it."""

    CHOOSE, NO_CARD, MENU, FROM = 250, 251, 252, 256
    NAME, SOME, ONE, LEARNED, COLORS, OFFER, SURE, TREE = (
        2, 5, 6, 13, 253, 254, 255, 257)
    (CLOSING, START, CARD, LOAD, CONTENTS, LOOK, TRAIN, INHERIT, SKILLS,
     COLOR, RENAME, PUT_AWAY, SAVING, DONE) = range(14)
    TRAIN_LINE, INHERIT_LINE = 2, 3
    LEAVE = 100                         # the last part of a longer stage

    def __init__(self, saves, player=0, remembered=None, _fighters=()):
        self.m_saves = saves
        self.m_heading = c_heading(HEADINGS, 1)
        self.m_frame = c_card_frame(0, 1.0, True)
        self.m_strip = self.m_frame.m_skills
        self.m_message = self.m_frame.m_message
        self.m_entry = c_name_entry()
        self.m_frame.add(c_card_frame.NAME, self.m_entry)
        self.m_sheet, self.m_tree = c_card_sheet(player), c_tree_panel(player)
        self.m_offer = c_offer_panel(player)
        self.m_window = c_message_window(player)
        self.m_row = c_card_row(())
        self.m_row.m_allow_load = False
        self.m_row.m_remembered = remembered
        self.m_stage, self.m_part = self.START, 0
        self.m_card, self.m_place = None, (0, 0)
        self.m_other, self.m_line, self.m_kind = None, 0, 0
        self.m_changed, self.m_answered = 0, False
        self.m_newest = False
        self.m_events, self.m_sounds = [], []

    def remembered(self):
        return self.m_row.m_remembered

    def done(self):
        return self.m_stage == self.DONE

    def saved(self):
        """The memory card dialog is over."""
        self.m_answered = True

    def loaded(self, changed=False):
        """The same after loading; `changed` when a save was read."""
        self.m_answered, self.m_newest = True, changed

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_events, self.m_row.m_sounds = [], []
        (self._closing, self._start, self._choose_card, self._load,
         self._contents, self._look, self._train, self._inherit, self._skills,
         self._color, self._rename, self._put_away, self._save)[self.m_stage]()
        sounds = self.m_row.m_sounds
        if self.m_stage == self.DONE:
            return sounds
        self.m_heading.update()
        sounds = sounds + self.m_frame.update(pressed)
        sounds += self.m_sheet.update(pressed)
        sounds += self.m_window.update(pressed)
        sounds += self.m_row.update(pressed)
        sounds += self.m_tree.update(pressed)
        self.m_offer.update()
        return sounds

    def _go(self, stage, part=0):
        self.m_stage, self.m_part = stage, part

    def _say(self, message, choices=(), choice=0, marks=(), flags=0,
             values=()):
        values, said = iter(values), MESSAGES[message]
        lines = [line % next(values) if '%s' in line else line
                 for line in builds.message(said)]
        choices = builds.moved(said, choices)
        marks = dict(zip(builds.moved(said, dict(marks)),
                         dict(marks).values()))
        self.m_message.show(lines, choices, choice, -1, marks, flags)
        self.m_frame.show(c_card_frame.MESSAGE)

    def _store(self):
        """Write the card back into its save."""
        number, save = self.m_place
        self.m_saves[save][number - 1] = copy.copy(self.m_card)
        self.m_changed |= 1 << save

    def _refresh(self):
        self._store()
        self.m_row.reset(*self.m_saves)
        self.m_sheet.set(self.m_card)

    # -- choosing a card ----------------------------------------------------

    def _start(self):
        if self.m_part == 0:
            self.m_heading.open()
            self.m_frame.reset()
            self.m_sheet.reset()
            self.m_part = 1
        elif self.m_heading.is_open():
            self._go(self.CARD)

    def _closing(self):
        """The 3D fighter goes in two frames when it was never loaded."""
        if self.m_part:
            self._go(self.DONE)
        self.m_part += 1

    def _choose_card(self):
        """0x416C40."""
        row, window = self.m_row, self.m_window
        cancelled = row.m_result == c_card_row.LEFT
        if self.m_part == 0:
            if (self.m_sheet.is_closed() and self.m_tree.is_closed() and
                    self.m_frame.is_closed()):
                row.reset(*self.m_saves)
                row.open()
                window.show(self.CHOOSE if row.m_count else self.NO_CARD,
                            c_message_window.STILL)
                window.open()
                self.m_part = 1
        elif self.m_part == 1:
            if window.is_open() and row.is_open():
                self.m_part = 2
        elif self.m_part == 2:
            if not row.busy() or not window.busy():
                row.close()
                window.close()
                if row.m_result == c_card_row.LEFT:
                    self.m_heading.close()
                self.m_part = 3
            row.m_allow_load = window.m_hint = True
            self._take_card()
        elif (window.is_closed() and row.is_closed() and
              (not cancelled or self.m_heading.is_closed())):
            row.m_allow_load = window.m_hint = False
            self._go(self.LOAD if row.m_result == c_card_row.LOADING else
                     self.CONTENTS if row.m_result == c_card_row.CARD_ALLOWED
                     else self.CLOSING)

    def _take_card(self):
        """Work on a copy of the card in the middle."""
        if self.m_row.card().valid:
            self.m_card = copy.copy(self.m_row.card())
            self.m_place = self.m_row.place()

    def _load(self):
        if self.m_part == 0:
            self.m_events.append(('load', None))
            self.m_answered, self.m_part = False, 1
        elif self.m_answered:
            self.m_row.reset(*self.m_saves, newest=self.m_newest)
            self._go(self.CARD)

    # -- the menu of one card -----------------------------------------------

    def _contents(self):
        """0x417000."""
        card = self.m_card
        if self.m_part == 0:
            self.m_sheet.set(card)
            self.m_sheet.open()
            full = card.points >= card.needed()
            dim = c_spoken_message.DIM
            marks = {}
            if card.level >= YOUNG_LEVEL or not (card.rank > 0 or full):
                marks[self.TRAIN_LINE] = dim
            if card.level < YOUNG_LEVEL or not (
                    card.rank > 0 or card.points >= RANK_POINTS):
                marks[self.INHERIT_LINE] = dim
            self._say(self.MENU, range(1, 7), self.m_line, marks)
            self.m_frame.open()
            self.m_tree.set(card, 0, card.rank)
            self.m_tree.run(c_tree_panel.LOOK)
            self.m_sheet.run(c_card_sheet.REST)
            self.m_tree.close()
            self.m_part = 1
        elif self.m_part == 1:
            if (self.m_sheet.is_open() and self.m_frame.is_open() and
                    self.m_tree.is_closed()):
                self.m_part = 2
        elif not self.m_message.shown():
            self.m_line = self.m_message.m_choice
            if self.m_line >= 0:
                self._go(self.LOOK + self.m_line)
                return
            self.m_line = 0
            self.m_sheet.close()
            self.m_tree.close()
            self.m_frame.close()
            self._go(self.PUT_AWAY)

    def _look(self):
        """Roll through the skill tree (0x417400)."""
        tree = self.m_tree
        if self.m_part == 0:
            self.m_sheet.close()
            tree.open()
            tree.set(self.m_card)
            tree.run(c_tree_panel.LOOK)
            self._say(self.TREE, flags=c_spoken_message.KEEP)
            self.m_part = 1
        elif not tree.busy():
            tree.close()
            self._go(self.CONTENTS)

    def _train(self):
        """Learn the next skill of the tree (0x417550)."""
        card, sheet, tree = self.m_card, self.m_sheet, self.m_tree
        some = tree.m_result & c_tree_panel.SOME
        if self.m_part == 0:
            tree.set(card, card.points, card.rank)
            tree.run(c_tree_panel.LOOK)
            sheet.open()
            tree.close()
            some = tree.m_result & c_tree_panel.SOME
            self.m_part = 2 if tree.m_result & c_tree_panel.ONE else self.LEAVE
        if self.m_part == 2:
            if (sheet.is_open() and tree.is_closed() and
                    not self.m_message.shown()):
                sheet.run(c_card_sheet.ARROW)
                self._say(self.SOME if some else self.ONE,
                          flags=c_spoken_message.BUTTON)
                self.m_part = 3
        elif self.m_part == 3:
            if not sheet.busy() and not self.m_message.shown():
                sheet.close()
                tree.open()
                self.m_frame.show(c_card_frame.SKILLS)
                self.m_part = 4
        elif self.m_part == 4:
            if sheet.is_closed() and tree.is_open():
                tree.run(c_tree_panel.CHOOSE if some else c_tree_panel.GET)
                self.m_strip.m_mode = (c_skill_strip.PICK if some
                                       else c_skill_strip.LEARN)
                self.m_part = 5
        elif self.m_part == 5:
            option = tree.m_tree.option()
            if option:
                self._explain(option, card.fighter)
            if not tree.busy():
                if tree.m_skill:
                    self.m_part = 6
                else:
                    tree.close()
                    sheet.open()
                    self.m_part = self.LEAVE
        elif self.m_part == 6:
            tree.close()
            sheet.open()
            sheet.run(c_card_sheet.DRAIN)
            self.m_frame.show(c_card_frame.SKILLS)
            self.m_strip.m_mode = c_skill_strip.LEARN
            self._explain(tree.m_skill, card.fighter)
            self.m_part = 7
        elif self.m_part == 7:
            if not sheet.busy() and tree.is_closed():
                self.m_part = 8
        elif self.m_part == 8:
            card.path = bytes(tree.m_tree.m_path)
            learn(card, tree.m_skill)
            if card.level >= YOUNG_LEVEL:
                card.points = 0
            tree.close()
            sheet.open()
            self._refresh()
            sheet.show_new(*tree.m_skill[:2])
            sheet.run(c_card_sheet.RING)
            self.m_part = 9
        elif self.m_part == 9:
            if not sheet.busy():
                self.m_part = self.LEAVE
        elif tree.is_closed() and sheet.is_open():
            self._go(self.CONTENTS)

    def _explain(self, skill, fighter):
        self.m_strip.m_skill = skill_text(*skill[:2], fighter)

    def _inherit(self):
        """Take a skill over from another card (0x417C60)."""
        card, row, window = self.m_card, self.m_row, self.m_window
        sheet, panel, message = self.m_sheet, self.m_offer, self.m_message
        if self.m_part == 0:
            self.m_tree.close()
            sheet.close()
            self.m_frame.close()
            self.m_part = 1
        elif self.m_part == 1:
            if (self.m_tree.is_closed() and sheet.is_closed() and
                    self.m_frame.is_closed()):
                self.m_part = 2
        elif self.m_part == 2:
            row.open()
            row.m_not_like = card.fighter
            window.show(self.FROM, c_message_window.STILL)
            window.open()
            self.m_part = 3
        elif self.m_part == 3:
            if window.is_open() and row.is_open():
                self.m_part = 4
        elif self.m_part == 4:
            if not row.busy():
                self.m_part = (self.LEAVE if row.m_result == c_card_row.LEFT
                               else 5)
                row.close()
                window.close()
        elif self.m_part == 5:
            if row.is_closed() and window.is_closed():
                self.m_other = row.card()
                panel.set(card, self.m_other)
                panel.open()
                self._say(self.OFFER, (5, 6), marks={
                    5 + kind: c_spoken_message.DIM for kind in range(2)
                    if not panel.m_offer.m_can[kind]},
                    values=(FIGHTERS[self.m_other.fighter],
                            FIGHTERS[card.fighter]))
                self.m_frame.open()
                self.m_part = 6
        elif self.m_part == 6:
            if panel.is_open() and self.m_frame.is_open():
                self.m_part = 7
        elif self.m_part == 7:
            panel.choose(message.m_choice)
            if not message.shown():
                sheet.open()
                panel.close()
                self.m_kind = message.m_choice
                self.m_part = 8
                if self.m_kind >= 0:
                    self._confirm(panel.m_offer)
        elif self.m_part == 8:
            if not message.shown():
                self.m_part = self.LEAVE if message.m_choice else 9
        elif self.m_part < 13:
            self._take_over(card, panel)
        elif (panel.is_closed() and row.is_closed() and window.is_closed() and
              self.m_tree.is_closed()):
            row.m_not_like = None
            self._go(self.CONTENTS)

    def _confirm(self, offer):
        """The new skill replaces the one inherited before."""
        old = offer.m_old[self.m_kind]
        if old > 0:                     # number 0 goes without a word
            self._say(self.SURE, (6, 7), values=(
                FIGHTERS[self.m_card.fighter],
                ('Attacks', 'System')[self.m_kind],
                offer.name(self.m_kind, old)))
        else:
            self.m_part = 9

    def _take_over(self, card, panel):
        sheet, kind = self.m_sheet, self.m_kind
        new, old = panel.m_offer.m_new[kind], panel.m_offer.m_old[kind]
        if self.m_part == 9:
            sheet.run(c_card_sheet.DRAIN)
            self.m_frame.show(c_card_frame.SKILLS)
            self.m_strip.m_mode = c_skill_strip.LEARN
            self._explain((KINDS[kind], new), self.m_other.fighter)
            self.m_part = 10
        elif self.m_part == 10:
            if panel.is_closed() and not sheet.busy():
                inherit(card, kind, new, old)
                self._refresh()
                sheet.show_new(KINDS[kind], new)
                sheet.run(c_card_sheet.RING)
                self.m_part = 11
        elif self.m_part == 11:
            if not sheet.busy():
                self._say(self.LEARNED, flags=c_spoken_message.BUTTON,
                          values=(panel.m_offer.name(kind, new),))
                self.m_part = 12
        elif not self.m_message.shown():
            self.m_part = self.LEAVE

    def _skills(self):
        """Read about the card's skills (0x418580)."""
        self.m_strip.m_skill = self.m_sheet.skill()
        if self.m_part == 0:
            self.m_frame.show(c_card_frame.SKILLS)
            self.m_strip.m_mode = c_skill_strip.LOOK
            self.m_sheet.run(c_card_sheet.SKILLS)
            self.m_part = 1
        elif not self.m_sheet.busy():
            self._go(self.CONTENTS)

    def _color(self):
        """The costume the card is used in (0x418690)."""
        if self.m_part == 0:
            self._say(self.COLORS, flags=c_spoken_message.KEEP)
            self.m_sheet.m_color = self.m_card.color
            self.m_sheet.run(c_card_sheet.COLOR)
            self.m_part = 1
        elif not self.m_sheet.busy():
            self.m_card.color = self.m_sheet.m_color
            self._store()
            self._go(self.CONTENTS)

    def _rename(self):
        """0x418810."""
        if self.m_part == 0:
            self.m_tree.close()
            self.m_sheet.open()
            self._say(self.NAME, flags=c_spoken_message.BUTTON)
            self.m_frame.open()
            self.m_part = 1
        elif self.m_part == 1:
            if (self.m_tree.is_closed() and self.m_sheet.is_open() and
                    not self.m_message.shown()):
                self.m_sheet.run(c_card_sheet.CARET)
                self.m_frame.show(c_card_frame.NAME)
                self.m_entry.set(self.m_card.name, self.m_card.fighter)
                self.m_part = 2
        else:
            self.m_card.name = self.m_entry.m_text
            if self.m_entry.leaving():
                self._store()
                self._go(self.CONTENTS)

    # -- leaving ------------------------------------------------------------

    def _put_away(self):
        """0x418A10."""
        if self.m_part == 0:
            self.m_frame.close()
            self.m_sheet.close()
            self.m_window.close()
            self.m_row.close()
            self.m_part = 1
        elif (self.m_frame.is_closed() and self.m_sheet.is_closed() and
              self.m_window.is_closed() and self.m_row.is_closed()):
            self._go(self.SAVING)

    def _save(self):
        """Offer to save what changed (0x418B20)."""
        if self.m_part == 0:
            self.m_events.append(('save all', self.m_changed))
            self.m_answered, self.m_part = False, 1
        elif self.m_answered:
            self.m_changed = 0
            self._go(self.START)

    def draw(self, out):
        for part in (self.m_heading, self.m_frame, self.m_sheet,
                     self.m_window, self.m_row, self.m_tree, self.m_offer):
            part.draw(out)
