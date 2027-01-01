"""The window that changes a save on a memory card.

`save_file.py` does the work. On the left are the character cards of the save,
in the middle what can be changed, and on the right the chosen card as the game
draws it (0x355BE0).
"""
import copy

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.screens.memory_card_preview import FOLDERS, OPENS, choose_path
from arika.screens.native_card_data import BALLS, FIGHTERS
from arika.screens.native_card_sheet import c_card_sheet
from arika.screens.native_cards import c_card
from arika.screens.native_options_data import PAGES
from arika.screens.native_ranking import SCORE_DIGITS
from arika.screens.native_skill_tree import train
from arika.screens.native_wishes import MOST_WISHES, NARRATORS
from arika.screens.save_data import FREED, VERSIONS, c_damaged
from arika.screens.save_file import (
    MOST_LEVEL, MOST_RANK, ONE_EACH, SKILLS, another, c_save_file, doubts,
    forget, has_room, name_fits, new_card, next_skills, skills_for, teaches,
    title)

MOST, COSTUMES = 999999999, 10
MOST_POWER = 10 ** SCORE_DIGITS - 1
SHEET = C.QRectF(0, 0, 256, 440)
WALLPAPERS, KAIS_PLANET = 0x200, 0x400      # what wishes opened (0x5E8470)
OPTIONS = 'game', 'sound', 'memory_card'
MOST_FINISHED = 5
SHARED_TIPS = {
    'wishes': 'By all cards. More of them bring new wishes',
    'finished': 'How often, up to five. Then one may wish for the planet'}


class c_card_picture(W.QWidget):
    """One card on the tall sheet of Customize."""

    def __init__(self, view, parent=None):
        super().__init__(parent)
        self.m_view, self.m_sheet, self.m_card = view, c_card_sheet(), None
        self.setMinimumSize(128, 220)

    def show_card(self, card):
        self.m_card = card
        self.update()

    def sizeHint(self):
        return C.QSize(320, 550)

    def paintEvent(self, _event):
        painter = G.QPainter(self)
        if self.m_card is None:
            return
        if not self.m_view.ready():
            painter.drawText(
                self.rect(), C.Qt.AlignmentFlag.AlignCenter |
                C.Qt.TextFlag.TextWordWrap,
                'The picture needs INFO.DAT and GAME.DAT.')
            return
        sheet, out = self.m_sheet, []
        sheet.reset()
        sheet.set(self.m_card)
        sheet.m_state, sheet.m_age = sheet.OPEN, 10
        sheet._place()
        sheet.draw(out)
        scale = min(self.width() / SHEET.width(),
                    self.height() / SHEET.height())
        painter.translate((self.width() - scale * SHEET.width()) / 2, 0)
        painter.scale(scale, scale)
        painter.setClipRect(SHEET)
        painter.translate(-sheet.m_x, -sheet.Y)
        self.m_view.paint(painter, out)


def _spin(low, high):
    box = W.QSpinBox()
    box.setRange(low, high)
    box.setGroupSeparatorShown(high > 9999)
    return box


def _scrolls(widget):
    """In a small window one scrolls instead of a large one."""
    area = W.QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(W.QFrame.Shape.NoFrame)
    area.setWidget(widget)
    return area


class c_save_editor(W.QWidget):
    """`view` draws the cards; `cards` are the slots of the game."""

    def __init__(self, view, cards=None, parent=None):
        super().__init__(parent, C.Qt.WindowType.Window)
        self.setWindowTitle('Save editor')
        self.resize(1080, 680)
        self.m_cards, self.m_file, self.m_filling = cards, None, False
        self.m_kept = None                  # the card that was copied
        outer = W.QVBoxLayout(self)
        outer.addLayout(self._top())
        self.m_split = W.QSplitter()
        outer.addWidget(self.m_split, 1)
        self.m_split.addWidget(self._left())
        self.m_tabs = W.QTabWidget()
        for name, page in (('Card', self._card_page()),
                           ('Skills', self._skill_page()),
                           ('Save', self._save_page()),
                           ('Options', self._option_page()),
                           ('Ranking', self._ranking_page())):
            self.m_tabs.addTab(page, name)
        self.m_split.addWidget(self.m_tabs)
        self.m_split.addWidget(self._right(view))
        self.m_split.setSizes([230, 520, 330])
        self.m_status = W.QLabel('')
        self.m_status.setWordWrap(True)
        outer.addWidget(self.m_status)
        self.refill()

    # -- the parts of the window --------------------------------------------

    def _button(self, text, does, tip=''):
        button = W.QPushButton(text)
        button.setToolTip(tip)
        button.clicked.connect(lambda _on=False: does())
        return button

    def _top(self):
        row = W.QHBoxLayout()
        opens = W.QToolButton()
        opens.setText('Open card')
        opens.setPopupMode(W.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.m_opens = W.QMenu(opens)
        self.m_opens.aboutToShow.connect(self._fill_opens)
        self._fill_opens()
        opens.setMenu(self.m_opens)
        row.addWidget(opens)
        self.m_saves = W.QComboBox()
        self.m_saves.setToolTip('The saves of this game on the card. Each '
                                'version of the game has its own.')
        self.m_saves.activated.connect(self._choose_save)
        row.addWidget(self.m_saves, 1)
        self.m_write = self._button(
            'Save', self.write, 'Write it to the memory card. Close PCSX2 '
            'before. The first time a copy of the card is kept beside it.')
        self.m_revert = self._button(
            'Revert', self.revert, 'As it is on the memory card')
        row.addWidget(self.m_write)
        row.addWidget(self.m_revert)
        return row

    def _left(self):
        box = W.QWidget()
        column = W.QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        self.m_list = W.QListWidget()
        self.m_list.setSpacing(2)
        self.m_list.currentRowChanged.connect(self._show_card)
        column.addWidget(self.m_list, 1)
        grid = W.QGridLayout()
        self.m_actions = {}
        for place, (name, does, tip) in enumerate((
                ('New', self.add, 'A card of Goku, as the game makes one'),
                ('Delete', self.delete, 'Take this card out of the save'),
                ('Copy', self.keep, 'Keep this card to paste it, also into '
                 'another save or card'),
                ('Paste', self.paste, 'Add the card that was copied'),
                ('Up', lambda: self.move_card(-1), 'Earlier in the list'),
                ('Down', lambda: self.move_card(1), 'Later in the list'))):
            button = self.m_actions[name] = self._button(name, does, tip)
            grid.addWidget(button, place // 2, place % 2)
        column.addLayout(grid)
        return box

    def _card_page(self):
        box = W.QWidget()
        form = W.QFormLayout(box)
        self.m_fields = {}

        def add(field, text, widget, signal, read):
            self.m_fields[field] = widget
            signal.connect(lambda *_: self._change(field, read()))
            form.addRow(text, widget)
        name = W.QLineEdit()
        name.setToolTip('Up to 16 letters, or 8 full-width ones')
        add('name', 'Name', name, name.textEdited, name.text)
        fighter = W.QComboBox()
        for number, who in FIGHTERS.items():
            fighter.addItem(who.title(), number)
        fighter.setToolTip('Another fighter begins without skills')
        add('fighter', 'Fighter', fighter, fighter.activated,
            fighter.currentData)
        for field, text, low, high, tip in (
                ('level', 'Level', 1, MOST_LEVEL, 'From 5 on the card has '
                 'its star and can inherit'),
                ('rank', 'Rank', 0, MOST_RANK, 'How many skills it can '
                 'learn now; the color of the bar'),
                ('points', 'Experience', 0, 1800, 'Towards the next rank'),
                ('wins', 'Wins', 0, MOST, ''), ('losses', 'Losses', 0, MOST,
                                                ''),
                ('taken', 'Inherited', 0, 100, 'How often'),
                ('granted', 'Wishes granted', 0, 999, 'By this card')):
            box_ = _spin(low, high)
            box_.setToolTip(tip)
            add(field, text, box_, box_.valueChanged, box_.value)
        power = W.QDoubleSpinBox()          # an int of Qt is too small
        power.setDecimals(0)
        power.setRange(0, MOST_POWER)
        power.setGroupSeparatorShown(True)
        add('power', 'Battle points', power, power.valueChanged,
            lambda: int(power.value()))
        self.m_balls = self._bits_row(
            form, 'Dragon Balls', range(1, len(BALLS) + 1), 'balls')
        self.m_colors = self._bits_row(
            form, 'Costumes', range(1, COSTUMES + 1), 'colors')
        color = W.QComboBox()
        for index in range(COSTUMES):
            color.addItem('Costume %d' % (index + 1), index)
        add('color', 'Wears', color, color.activated, color.currentData)
        record = W.QCheckBox('Show wins and losses before a match')
        add('record', '', record, record.toggled, record.isChecked)
        finish = W.QCheckBox('Dragon Finish')
        add('finish', '', finish, finish.toggled,
            lambda: int(finish.isChecked()))
        return _scrolls(box)

    def _bits_row(self, form, text, names, field):
        holder = W.QWidget()
        grid = W.QGridLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        boxes = []
        for bit, name in enumerate(names):
            one = W.QCheckBox(str(name))
            one.toggled.connect(
                lambda on, bit=bit: self._change_bit(field, bit, on))
            grid.addWidget(one, bit // 5, bit % 5)
            boxes.append(one)
        form.addRow(text, holder)
        return boxes

    def _skill_page(self):
        box = W.QWidget()
        column = W.QVBoxLayout(box)
        row = W.QHBoxLayout()
        self.m_learns = W.QToolButton()
        self.m_learns.setText('Learn the next one')
        self.m_learns.setToolTip('What the tree of the fighter offers now')
        self.m_learns.setPopupMode(
            W.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.m_learns.setMenu(W.QMenu(self.m_learns))
        row.addWidget(self.m_learns)
        self.m_forgets = self._button(
            'Forget all', self.forget, 'No skills, level 1 and the top of '
            'the tree, as after the wish to begin again')
        row.addWidget(self.m_forgets)
        row.addStretch()
        column.addLayout(row)
        self.m_skills = W.QTreeWidget()
        self.m_skills.setHeaderLabels(['Skill', 'What it does'])
        self.m_skills.setColumnWidth(0, 230)
        self.m_skills.itemChanged.connect(self._skill_changed)
        column.addWidget(self.m_skills, 1)
        return box

    def _save_page(self):
        box = W.QWidget()
        form = W.QFormLayout(box)
        self.m_shared = {}

        def add(key, text, widget, signal, does):
            self.m_shared[key] = widget
            signal.connect(lambda value: self._change_save(
                lambda wishes: does(wishes, value)))
            form.addRow(text, widget)

        def frees(fighter):
            return lambda wishes, on: (
                wishes.fighters.add if on else wishes.fighters.discard)(
                    fighter)

        def turns(bit):
            return lambda wishes, on: setattr(
                wishes, 'bits', wishes.bits | bit if on else (
                    wishes.bits & ~bit))
        for index, fighter in enumerate(FREED):
            one = W.QCheckBox(FIGHTERS[fighter].title())
            one.setToolTip('The game also frees whoever has a card')
            add(('fighter', fighter), '' if index else 'Fighters', one,
                one.toggled, frees(fighter))
        for index, (fighter, (_wish, bit)) in enumerate(NARRATORS.items()):
            one = W.QCheckBox(FIGHTERS[fighter].title())
            add(('bit', bit), '' if index else 'Narrators', one, one.toggled,
                turns(bit))
        for bit, text in ((WALLPAPERS, 'Other wallpapers'),
                          (KAIS_PLANET, "King Kai's planet")):
            one = W.QCheckBox(text)
            add(('bit', bit), '', one, one.toggled, turns(bit))
        for name, text, high in (
                ('wishes', 'Wishes granted', MOST_WISHES),
                ('finished', 'Original finished', MOST_FINISHED)):
            one = _spin(0, high)
            one.setToolTip(SHARED_TIPS[name])
            add(('count', name), text, one, one.valueChanged,
                lambda wishes, value, name=name: setattr(
                    wishes, name, value))
        return _scrolls(box)

    def _option_page(self):
        box = W.QWidget()
        form = W.QFormLayout(box)
        self.m_options = {}
        for page in OPTIONS:
            for row in PAGES[page]['rows']:
                if row['kind'] == 'choice':
                    one = W.QComboBox()
                    one.addItems(row['choices'])
                    signal = one.activated
                elif row['kind'] == 'number':
                    one = _spin(row['low'], row['high'])
                    one.setSingleStep(row['step'])
                    signal = one.valueChanged
                else:
                    continue
                key = row['key']
                self.m_options[key] = one
                signal.connect(lambda value, key=key: self._change_option(
                    key, value))
                form.addRow(row['label'], one)
        return _scrolls(box)

    def _ranking_page(self):
        self.m_ranking = W.QTableWidget(0, 3)
        self.m_ranking.setHorizontalHeaderLabels(
            ['Name', 'Fighter', 'Battle points'])
        self.m_ranking.horizontalHeader().setStretchLastSection(True)
        self.m_ranking.itemChanged.connect(self._rank_changed)
        return self.m_ranking

    def _right(self, view):
        box = W.QWidget()
        column = W.QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        self.m_picture = c_card_picture(view)
        column.addWidget(self.m_picture, 1)
        self.m_doubts = W.QLabel('')
        self.m_doubts.setWordWrap(True)
        self.m_doubts.setToolTip('The game would not make such a card '
                                 'itself. It may take it all the same.')
        column.addWidget(self.m_doubts)
        return box

    # -- opening and writing ------------------------------------------------

    def _fill_opens(self):
        menu = self.m_opens
        menu.clear()
        for slot, path in enumerate(self.m_cards.m_paths if (
                self.m_cards is not None) else ()):
            if path is not None:
                menu.addAction('Slot %d: %s' % (slot + 1, path.name)
                               ).triggered.connect(
                    lambda _on=False, path=path: self.open(path))
        for way, text in ((OPENS, 'Card file\u2026'),
                          (FOLDERS, 'Card folder\u2026')):
            menu.addAction(text).triggered.connect(
                lambda _on=False, way=way: self._ask(way))

    def _ask(self, way):
        path = choose_path(self, 'Open a memory card', way)
        if path:
            self.open(path)

    def _problem(self, text):
        W.QMessageBox.warning(self, 'Save editor', text)

    def _sure(self, text):
        buttons = W.QMessageBox.StandardButton
        return W.QMessageBox.question(
            self, 'Save editor', text, buttons.Yes | buttons.No,
            buttons.No) == buttons.Yes

    def may_go(self):
        """Ask before changes get lost."""
        return self.m_file is None or not self.m_file.changed() or (
            self._sure('This save was changed. Go on without writing it?'))

    def open(self, path):
        """Show the first save on a card; false when that is not possible."""
        if not self.may_go():
            return False
        try:
            file = c_save_file(path, getattr(self.m_cards, 'm_icon', None))
        except (OSError, ValueError) as error:
            self._problem('This card cannot be opened: %s' % error)
            return False
        self.m_file = file
        self.refill()
        self.m_tabs.setCurrentIndex(0 if self.cards() else 2)
        if file.m_save is None:
            self.m_status.setText('There is no save of this game on %s. '
                                  'Choose a version above to begin one.' % (
                                      file.m_path.name))
        return True

    def _choose_save(self, _index):
        name = self.m_saves.currentData()
        if name == self.m_file.m_name:
            return
        if self.may_go():
            try:
                if name in self.m_file.names():
                    self.m_file.take(name)
                else:
                    self.m_file.begin(name)
            except (OSError, ValueError) as error:
                self._problem('This save cannot be read: %s' % error)
        self.refill()

    def revert(self):
        file = self.m_file
        if file is None or file.m_save is None or not self.may_go():
            return
        try:
            if file.m_files is not None:
                file.take(file.m_name)
            else:
                file.begin(file.m_name)
        except (OSError, ValueError) as error:
            self._problem('This save cannot be read: %s' % error)
        self.refill()

    def write(self):
        file = self.m_file
        if file is None or file.m_save is None:
            return False
        try:
            if file.elsewhere() and not self._sure(
                    'The save on the card has changed since it was opened. '
                    'Write over it?'):
                return False
            row = self.m_list.currentRow()
            file.write()
        except (OSError, ValueError, c_damaged) as error:
            self._problem('It was not written: %s' % error)
            return False
        self.refill(row)
        self.m_status.setText('Written to %s. Load it in the game to play '
                              'with it.' % file.m_path)
        return True

    def closeEvent(self, event):
        event.accept() if self.may_go() else event.ignore()

    # -- showing what there is ----------------------------------------------

    def save(self):
        return None if self.m_file is None else self.m_file.m_save

    def cards(self):
        return self.save()['cards'] if self.save() is not None else []

    def card(self):
        row, cards = self.m_list.currentRow(), self.cards()
        return cards[row] if 0 <= row < len(cards) else None

    def refill(self, row=0):
        """Everything anew, with this card chosen."""
        self.m_filling = True
        self.m_saves.clear()
        names = []
        if self.m_file is not None:
            names = self.m_file.names()
            for name in names:
                self.m_saves.addItem(title(name), name)
            for name in VERSIONS:
                if name not in names:
                    self.m_saves.addItem('New: ' + title(name), name)
            self.m_saves.setCurrentIndex(
                self.m_saves.findData(self.m_file.m_name))
        there = self.save() is not None
        self.m_tabs.setEnabled(there)
        if there:
            self._fill_save()
        self.m_filling = False
        self._fill_list(row)
        self.m_status.setText(str(self.m_file.m_path) if self.m_file else (
            'Open a memory card of PCSX2.'))

    def _fill_list(self, row):
        self.m_filling = True
        self.m_list.clear()
        for card in self.cards():
            self.m_list.addItem(self._line(card))
        self.m_list.setCurrentRow(min(row, len(self.cards()) - 1))
        self.m_filling = False
        self._show_card()

    @staticmethod
    def _line(card):
        return '%s\n%s, level %d, %s' % (
            card.name, FIGHTERS.get(card.fighter, '?').title(), card.level,
            '{:,}'.format(card.power))

    def _fill_save(self):
        save = self.save()
        wishes, settings = save['wishes'], save['settings']
        for (kind, key), widget in self.m_shared.items():
            if kind == 'fighter':
                widget.setChecked(key in wishes.fighters)
            elif kind == 'bit':
                widget.setChecked(bool(wishes.bits & key))
            else:
                widget.setValue(getattr(wishes, key))
        for key, widget in self.m_options.items():
            (widget.setCurrentIndex if isinstance(widget, W.QComboBox) else
             widget.setValue)(settings[key])
        self.m_ranking.setRowCount(len(save['ranking']))
        for row, (name, fighter, score) in enumerate(save['ranking']):
            self.m_ranking.setItem(row, 0, W.QTableWidgetItem(name))
            who = W.QComboBox()
            for number, text in FIGHTERS.items():
                who.addItem(text.title(), number)
            who.setCurrentIndex(who.findData(fighter))
            who.activated.connect(
                lambda _index, row=row, who=who: self._change_rank(
                    row, 1, who.currentData()))
            self.m_ranking.setCellWidget(row, 1, who)
            self.m_ranking.setItem(row, 2, W.QTableWidgetItem(
                '{:,}'.format(score)))

    def _show_card(self, _row=None):
        """Fill the pages about one card."""
        if self.m_filling:
            return
        card, self.m_filling = self.card(), True
        for page in 0, 1:
            self.m_tabs.setTabEnabled(page, card is not None)
        for name in 'Delete', 'Copy', 'Up', 'Down':
            self.m_actions[name].setEnabled(card is not None)
        room = self.save() is not None and has_room(self.save())
        self.m_actions['New'].setEnabled(room)
        self.m_actions['Paste'].setEnabled(room and self.m_kept is not None)
        if card is not None:
            for field, widget in self.m_fields.items():
                value = getattr(card, field)
                if isinstance(widget, W.QLineEdit):
                    if widget.text() != value:
                        widget.setText(value)
                elif isinstance(widget, W.QComboBox):
                    widget.setCurrentIndex(widget.findData(value))
                elif isinstance(widget, W.QCheckBox):
                    widget.setChecked(bool(value))
                else:
                    widget.setValue(value)
            for boxes, value in ((self.m_balls, card.balls),
                                 (self.m_colors, card.colors)):
                for bit, box in enumerate(boxes):
                    box.setChecked(bool(value >> bit & 1))
            self._fill_skills(card)
        self.m_filling = False
        self._redraw()

    def _fill_skills(self, card):
        self.m_skills.clear()
        for field, text, _texts in SKILLS:
            group = W.QTreeWidgetItem([text])
            group.setFlags(C.Qt.ItemFlag.ItemIsEnabled)
            if field in ONE_EACH:
                group.setText(1, 'One at a time')
            self.m_skills.addTopLevelItem(group)
            texts = skills_for(card.fighter, field)
            group.setHidden(not texts and not getattr(card, field))
            for bit, (name, tells) in enumerate(texts):
                one = W.QTreeWidgetItem([name, tells])
                one.setToolTip(1, tells)
                one.setData(0, C.Qt.ItemDataRole.UserRole, (field, bit))
                one.setCheckState(0, C.Qt.CheckState.Checked if getattr(
                    card, field) >> bit & 1 else (
                        C.Qt.CheckState.Unchecked))
                group.addChild(one)
        self.m_skills.expandAll()
        menu = self.m_learns.menu()
        menu.clear()
        for choice, name in enumerate(next_skills(card)):
            menu.addAction(name).triggered.connect(
                lambda _on=False, choice=choice: self.learn(choice))
        self.m_learns.setEnabled(not menu.isEmpty())

    def _redraw(self):
        """After every change: the picture, the line, and the remarks."""
        card, row = self.card(), self.m_list.currentRow()
        self.m_picture.show_card(card)
        self.m_doubts.setText('\n'.join(doubts(card)) if card else '')
        if card is not None:
            self.m_list.item(row).setText(self._line(card))
        changed = self.m_file is not None and self.m_file.changed()
        self.m_write.setEnabled(changed)
        self.m_revert.setEnabled(changed)
        self.setWindowTitle('Save editor' + (' *' if changed else ''))

    # -- changes ------------------------------------------------------------

    def _change(self, field, value):
        card = self.card()
        if self.m_filling or card is None:
            return
        if field == 'name' and not name_fits(value):
            box = self.m_fields['name']         # as before, and go on
            place = box.cursorPosition()
            box.setText(card.name)
            box.setCursorPosition(max(0, place - 1))
            return
        if field == 'fighter' and value != card.fighter:
            forget(card)
        setattr(card, field, value)
        if field == 'fighter':
            self._show_card()
        else:
            self._redraw()

    def _change_bit(self, field, bit, on):
        card = self.card()
        if self.m_filling or card is None:
            return
        value = getattr(card, field)
        setattr(card, field, value | 1 << bit if on else value & ~(1 << bit))
        self._redraw()

    def _skill_changed(self, item, _column):
        found = item.data(0, C.Qt.ItemDataRole.UserRole)
        if self.m_filling or found is None:
            return
        on = item.checkState(0) == C.Qt.CheckState.Checked
        teaches(self.card(), *found, on)
        if found[0] in ONE_EACH and on:         # the other one goes
            self.m_filling = True
            for place in range(item.parent().childCount()):
                other = item.parent().child(place)
                if other is not item:
                    other.setCheckState(0, C.Qt.CheckState.Unchecked)
            self.m_filling = False
        self._redraw()

    def learn(self, choice=0):
        train(self.card(), choice)
        self._show_card()

    def forget(self):
        forget(self.card())
        self._show_card()

    def _change_save(self, does):
        if not self.m_filling and self.save() is not None:
            does(self.save()['wishes'])
            self._redraw()

    def _change_option(self, key, value):
        if not self.m_filling and self.save() is not None:
            self.save()['settings'][key] = value
            self._redraw()

    def _rank_changed(self, item):
        if self.m_filling:
            return
        text = item.text()
        if item.column() == 0 and name_fits(text):
            self._change_rank(item.row(), 0, text)
        elif item.column() == 2:
            digits = text.replace(',', '').replace('.', '').strip()
            if digits.isascii() and digits.isdigit() and (
                    int(digits) <= MOST_POWER):
                self._change_rank(item.row(), 2, int(digits))
        self.m_filling = True                   # what was not understood goes
        entry = self.save()['ranking'][item.row()]
        item.setText(entry[0] if item.column() == 0 else (
            '{:,}'.format(entry[2])))
        self.m_filling = False

    def _change_rank(self, row, column, value):
        if self.m_filling:
            return
        ranking = [list(entry) for entry in self.save()['ranking']]
        ranking[row][column] = value
        self.save()['ranking'] = tuple(map(tuple, ranking))
        self._redraw()

    # -- the list of cards --------------------------------------------------

    def _add(self, card):
        if has_room(self.save()):
            self.cards().append(card)
            self._fill_list(len(self.cards()) - 1)

    def add(self):
        self._add(new_card())

    def delete(self):
        row = self.m_list.currentRow()
        del self.cards()[row]
        self._fill_list(row)

    def keep(self):
        self.m_kept = copy.copy(self.card())
        self.m_status.setText('%s is copied.' % self.m_kept.name)
        self._show_card()

    def paste(self):
        if isinstance(self.m_kept, c_card):
            self._add(another(self.m_kept))

    def move_card(self, way):
        row, cards = self.m_list.currentRow(), self.cards()
        to = row + way
        if 0 <= to < len(cards):
            cards[row], cards[to] = cards[to], cards[row]
            self._fill_list(to)
