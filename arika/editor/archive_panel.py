"""The files of an opened archive as folders, with a search."""
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.screens.native_card_data import FIGHTERS
from arika.screens.native_select_data import STAGE_TITLES

NAME = C.Qt.ItemDataRole.UserRole       # the whole name, None for a folder
FOLDERS = {
    'dis': 'Screens', 'eff': 'Effects', 'font': 'Fonts',
    'icon': 'Memory card icons', 'msg': 'Texts', 'ply': 'Fighters',
    'shd': 'Shadows', 'snd': 'Sounds', 'spt': 'Scripts', 'sqm': 'Music',
    'stg': 'Stages', 'trc': 'Hit effects'}
OF_FIGHTERS = {'ply': 'p', 'eff': 'e'}  # whose folders carry their numbers
COMMON = {'p00': 'All fighters', 'e00': 'All fighters', 'e01': 'Goku, common'}
ALL = 'All types'


def size(count):
    """As short as it still says something."""
    if count < 1024:
        return '%d B' % count
    value = count / 1024
    return '%.0f KB' % value if value < 1024 else '%.1f MB' % (value / 1024)


def called(parts):
    """What is in a folder, or nothing when its name is all there is."""
    if len(parts) == 1:
        return FOLDERS.get(parts[0], '')
    folder = parts[1]
    if len(parts) == 2 and folder[:1] == OF_FIGHTERS.get(parts[0]):
        if folder in COMMON:
            return COMMON[folder]
        if folder[1:].isdigit():
            return FIGHTERS.get(int(folder[1:]), '').title()
    if len(parts) == 2 and parts[0] == 'stg' and folder[1:].isdigit():
        number = int(folder[1:])
        return STAGE_TITLES.get(number, 'Stage %d' % number)
    return ''


class c_archive_panel(W.QWidget):
    """`opened` tells the name of a file that was double-clicked."""

    opened = C.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        self.m_search = W.QLineEdit()
        self.m_search.setPlaceholderText('Search files')
        self.m_search.setClearButtonEnabled(True)
        self.m_search.setToolTip(
            'Part of a name, or of a folder: goku, wasteland, .mdl')
        self.m_kind = W.QComboBox()
        self.m_kind.setToolTip('Show only one type of file')
        row = W.QHBoxLayout()
        row.addWidget(self.m_search, 1)
        row.addWidget(self.m_kind)
        layout.addLayout(row)
        self.m_tree = W.QTreeWidget()
        self.m_tree.setHeaderLabels(['Name', 'Size'])
        self.m_tree.setUniformRowHeights(True)
        self.m_tree.setIndentation(16)
        self.m_tree.header().setStretchLastSection(False)
        self.m_tree.header().setSectionResizeMode(
            0, W.QHeaderView.ResizeMode.Stretch)
        self.m_tree.header().setSectionResizeMode(
            1, W.QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.m_tree, 1)
        self.m_count = W.QLabel('No archive open')
        self.m_count.setObjectName('hint')
        self.m_count.setWordWrap(True)
        layout.addWidget(self.m_count)
        self.m_items, self.m_total = [], 0
        self.m_preferred = None             # the type a workspace asked for
        self.m_timer = C.QTimer(self)           # not at each key
        self.m_timer.setSingleShot(True)
        self.m_timer.setInterval(120)
        self.m_timer.timeout.connect(self.filter)
        self.m_search.textChanged.connect(lambda _text: self.m_timer.start())
        self.m_kind.currentIndexChanged.connect(lambda _index: self.filter())
        self.m_tree.itemActivated.connect(self._activate)
        self.m_tree.setContextMenuPolicy(
            C.Qt.ContextMenuPolicy.CustomContextMenu)
        self.m_tree.customContextMenuRequested.connect(self._menu)
        self.show_files({})

    def show_files(self, files):
        """`files`: name to (bytes, type)."""
        self.m_tree.clear()
        self.m_items, folders = [], {}
        kinds = sorted({kind for _data, kind in files.values()})
        blocked = self.m_kind.blockSignals(True)
        self.m_kind.clear()
        self.m_kind.addItem(ALL, None)
        for kind in kinds:
            self.m_kind.addItem(kind.capitalize(), kind)
        self.m_kind.blockSignals(blocked)
        for name in sorted(files, key=str.lower):
            data, kind = files[name]
            parts = name.replace('\\', '/').split('/')
            parent = None
            for depth in range(1, len(parts)):
                path = tuple(parts[:depth])
                if path not in folders:
                    says = called(path)
                    item = W.QTreeWidgetItem([
                        '%s  (%s)' % (says, path[-1]) if says else path[-1]])
                    item.setToolTip(0, '/'.join(path))
                    self._add(parent, item)
                    folders[path] = item
                parent = folders[path]
            item = W.QTreeWidgetItem([parts[-1], size(len(data))])
            item.setTextAlignment(1, C.Qt.AlignmentFlag.AlignRight |
                                  C.Qt.AlignmentFlag.AlignVCenter)
            item.setData(0, NAME, name)
            item.setToolTip(0, '%s\n%s, %d bytes' % (
                name, kind.capitalize(), len(data)))
            self._add(parent, item)
            above = []
            while parent is not None:
                above.append(parent.text(0))
                parent = parent.parent()
            self.m_items.append((item, kind, ' '.join(
                [name, *above]).lower()))
        for item in folders.values():
            item.setTextAlignment(1, C.Qt.AlignmentFlag.AlignRight |
                                  C.Qt.AlignmentFlag.AlignVCenter)
            item.setForeground(1, self.palette().placeholderText())
        self.m_total = len(self.m_items)
        self.filter()

    def prefer(self, kind):
        """Show this type first, unless somebody chose another one."""
        if self.m_kind.currentData() == self.m_preferred:
            self.m_kind.setCurrentIndex(max(0, self.m_kind.findData(kind)))
        self.m_preferred = self.m_kind.currentData()

    def _add(self, parent, item):
        if parent is None:
            self.m_tree.addTopLevelItem(item)
        else:
            parent.addChild(item)

    def filter(self):
        """Hide what does not have all the words, or another type."""
        self.m_timer.stop()
        words = self.m_search.text().lower().split()
        kind, shown = self.m_kind.currentData(), 0
        looks = bool(words or kind)
        self.m_tree.setUpdatesEnabled(False)
        for item, own, text in self.m_items:
            fits = (kind is None or own == kind) and all(
                word in text for word in words)
            item.setHidden(not fits)
            shown += fits
        self._folders(self.m_tree.invisibleRootItem(), looks, shown <= 200)
        self.m_tree.setUpdatesEnabled(True)
        if not self.m_total:
            self.m_count.setText('No archive open')
        elif not looks:
            self.m_count.setText('%d files' % self.m_total)
        else:
            self.m_count.setText('%d of %d files' % (
                shown, self.m_total) if shown else 'Nothing found. Try less '
                'of the name, or all types.')

    def _folders(self, item, looks, opens):
        """How many of its files are shown? Few results open their folders."""
        if item.data(0, NAME) is not None:
            return int(not item.isHidden())
        shown = sum(self._folders(item.child(index), looks, opens)
                    for index in range(item.childCount()))
        if item is not self.m_tree.invisibleRootItem():
            item.setHidden(not shown)
            item.setText(1, str(shown))
            item.setExpanded(looks and opens)
        return shown

    def _activate(self, item, _column=0):
        name = item.data(0, NAME)
        if name is not None:
            self.opened.emit(name)

    def _menu(self, place):
        item = self.m_tree.itemAt(place)
        name = item.data(0, NAME) if item is not None else None
        if name is None:
            return
        menu = W.QMenu(self)
        menu.addAction('Open').triggered.connect(
            lambda: self.opened.emit(name))
        menu.addAction('Copy name').triggered.connect(
            lambda: G.QGuiApplication.clipboard().setText(name))
        menu.exec(self.m_tree.viewport().mapToGlobal(place))
