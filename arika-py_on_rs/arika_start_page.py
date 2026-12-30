"""What the editor shows while nothing is open: what one can do first."""
from pathlib import Path

from PySide6 import QtCore as C, QtWidgets as W

KINDS = {'archive': 'Game files', 'stage': 'Stage', 'project': 'Project',
         'model': 'Model', 'texture': 'Texture', 'sound': 'Sound',
         'motion': 'Motion'}
MOST = 6


class c_start_page(W.QWidget):
    """`recent` tells a path and its kind."""

    recent = C.Signal(str, str)

    def __init__(self, actions, parent=None):
        """`actions`: text, what it is for, what to call; the main one first."""
        super().__init__(parent)
        outer = W.QHBoxLayout(self)
        outer.addStretch(1)
        column = W.QWidget()
        column.setMaximumWidth(620)
        outer.addWidget(column, 6)
        outer.addStretch(1)
        layout = W.QVBoxLayout(column)
        layout.setSpacing(10)
        layout.addStretch(1)
        title = W.QLabel('Arika Editor')
        title.setObjectName('title')
        layout.addWidget(title)
        hint = W.QLabel(
            'Open INFO.DAT or GAME.DAT from your own disc to play the menus '
            'and fights and to look at every file. You can also drop a file '
            'or a folder on this window.')
        hint.setObjectName('hint')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addSpacing(6)
        for index, (text, what, action) in enumerate(actions):
            row = W.QHBoxLayout()
            button = W.QPushButton(text)
            button.setMinimumWidth(170)
            if not index:
                button.setObjectName('main')
            button.clicked.connect(lambda _checked=False, go=action: go())
            row.addWidget(button)
            label = W.QLabel(what)
            label.setObjectName('hint')
            label.setWordWrap(True)
            row.addWidget(label, 1)
            layout.addLayout(row)
        layout.addSpacing(12)
        self.m_heading = W.QLabel('Recent')
        self.m_heading.setObjectName('section')
        layout.addWidget(self.m_heading)
        self.m_list = W.QListWidget()
        self.m_list.setHorizontalScrollBarPolicy(
            C.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.m_list.itemActivated.connect(self._open)
        self.m_list.itemClicked.connect(self._open)
        layout.addWidget(self.m_list)
        layout.addStretch(2)
        self.show_recent([])

    def show_recent(self, entries):
        self.m_list.clear()
        for entry in [one for one in entries
                      if Path(one['path']).exists()][:MOST]:
            path = Path(entry['path'])
            item = W.QListWidgetItem('%s   %s   (%s)' % (
                KINDS.get(entry['type'], entry['type']), path.name,
                path.parent))
            item.setToolTip(str(path))
            item.setData(C.Qt.ItemDataRole.UserRole, (
                str(path), entry['type']))
            self.m_list.addItem(item)
        count = self.m_list.count()
        self.m_heading.setVisible(bool(count))
        self.m_list.setVisible(bool(count))
        self.m_list.setFixedHeight(8 + 28 * max(1, count))

    def _open(self, item):
        self.recent.emit(*item.data(C.Qt.ItemDataRole.UserRole))
