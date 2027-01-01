"""How the editor looks: its colours, and what Qt draws with them.

The colours are in the palette, so that parts without a rule of their own look
right as well. `STYLE` only has what a palette cannot say.
"""
from pathlib import Path

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

ICONS = (Path(__file__).resolve().parent / 'icons').as_posix()
COLORS = {
    'window': '#23262d', 'panel': '#2a2e36', 'field': '#1b1e24',
    'raised': '#373c47', 'hover': '#444b59', 'line': '#3b414d',
    'edge': '#596173', 'text': '#e4e7ec', 'soft': '#a3abba',
    'off': '#6f7787', 'accent': '#ff8a1f', 'deep': '#c4610a',
    'chosen': '#3d6fa8', 'icons': ICONS}

STYLE = '''
* { font-size:13px; }
QMainWindow, QMenuBar, QStatusBar { background:%(window)s; }
QMenuBar::item { padding:6px 10px; background:transparent; }
QMenuBar::item:selected { background:%(raised)s; border-radius:4px; }
QMenu { background:%(panel)s; border:1px solid %(line)s; padding:4px; }
QMenu::item { padding:6px 26px 6px 24px; border-radius:4px; }
QMenu::item:selected { background:%(chosen)s; }
QMenu::item:disabled { color:%(off)s; }
QMenu::separator { height:1px; background:%(line)s; margin:4px 8px; }
QToolBar { background:%(window)s; border:0; spacing:4px; padding:4px 6px; }
QToolButton#qt_toolbar_ext_button { image:url(%(icons)s/right.svg);
    padding:2px; }
QToolBar::separator { background:%(line)s; width:1px; margin:4px 4px; }
QToolTip { background:%(panel)s; color:%(text)s; border:1px solid %(edge)s;
    padding:5px; }

QPushButton, QToolButton { background:%(raised)s; border:1px solid %(line)s;
    border-radius:5px; padding:5px 11px; }
QPushButton:hover, QToolButton:hover { background:%(hover)s; }
QPushButton:pressed, QToolButton:pressed { background:%(field)s; }
QPushButton:focus, QToolButton:focus { border-color:%(accent)s; }
QPushButton:disabled, QToolButton:disabled { color:%(off)s;
    background:%(panel)s; }
QPushButton:checked, QToolButton:checked { background:%(chosen)s;
    border-color:%(chosen)s; }
QPushButton#main { background:%(deep)s; border-color:%(deep)s;
    font-weight:600; }
QPushButton#main:hover { background:%(accent)s; }
QPushButton::menu-indicator, QToolButton::menu-indicator {
    image:url(%(icons)s/down.svg); width:12px; subcontrol-origin:padding;
    subcontrol-position:center right; right:5px; }
QToolButton[popupMode="2"], QPushButton[menu="true"] { padding-right:22px; }

QLineEdit, QAbstractSpinBox, QComboBox { background:%(field)s;
    border:1px solid %(line)s; border-radius:5px; padding:4px 7px;
    selection-background-color:%(chosen)s; }
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox:focus {
    border-color:%(accent)s; }
QComboBox:disabled, QLineEdit:disabled, QAbstractSpinBox:disabled {
    color:%(off)s; }
QComboBox { padding-right:22px; }
QComboBox::drop-down { border:0; width:20px; }
QComboBox::down-arrow { image:url(%(icons)s/down.svg); }
QComboBox QAbstractItemView { background:%(panel)s; outline:0;
    border:1px solid %(edge)s; selection-background-color:%(chosen)s; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { width:16px;
    border:0; background:transparent; }
QAbstractSpinBox::up-arrow { image:url(%(icons)s/up.svg); }
QAbstractSpinBox::down-arrow { image:url(%(icons)s/down.svg); }

QCheckBox { spacing:7px; }
QCheckBox::indicator, QMenu::indicator:non-exclusive,
QTreeView::indicator { width:14px; height:14px; border-radius:4px;
    border:1px solid %(edge)s; background:%(field)s; }
QMenu::indicator { left:5px; }
QCheckBox::indicator:hover { border-color:%(accent)s; }
QCheckBox::indicator:checked, QMenu::indicator:non-exclusive:checked,
QTreeView::indicator:checked { background:%(chosen)s;
    border-color:%(chosen)s; image:url(%(icons)s/check.svg); }
QCheckBox:disabled { color:%(off)s; }

QTreeView, QListView, QTextEdit { background:%(field)s; border:0; outline:0;
    alternate-background-color:#20242b; }
QTreeView::item, QListView::item { padding:4px 3px; border:0; }
QTreeView::item:hover, QListView::item:hover { background:%(panel)s; }
QTreeView::item:selected, QListView::item:selected { background:%(chosen)s;
    color:white; }
QTreeView::branch:has-children:closed {
    image:url(%(icons)s/right.svg); }
QTreeView::branch:has-children:open { image:url(%(icons)s/down.svg); }
QHeaderView::section { background:%(panel)s; color:%(soft)s; border:0;
    border-right:1px solid %(line)s; padding:5px 7px; text-align:left; }

QDockWidget { titlebar-close-icon:url(%(icons)s/close.svg);
    titlebar-normal-icon:url(%(icons)s/float.svg); font-weight:600; }
QDockWidget::close-button, QDockWidget::float-button { border:0;
    border-radius:4px; background:transparent; padding:0; icon-size:14px; }
QDockWidget::close-button:hover, QDockWidget::float-button:hover {
    background:%(hover)s; }
QDockWidget::title { background:%(panel)s; padding:7px 10px; }
QMainWindow::separator { background:%(window)s; width:5px; height:5px; }
QMainWindow::separator:hover { background:%(accent)s; }
QTabWidget::pane { border:0; }
QTabBar { qproperty-drawBase:0; }
QTabBar::tab { background:transparent; color:%(soft)s; padding:7px 13px;
    border:0; border-bottom:2px solid transparent; }
QTabBar::tab:hover { color:%(text)s; background:%(panel)s; }
QTabBar::tab:selected { color:%(text)s; background:%(panel)s;
    border-bottom:2px solid %(accent)s; }
QScrollArea { border:0; }
QScrollBar { background:transparent; margin:0; }
QScrollBar:vertical { width:11px; }
QScrollBar:horizontal { height:11px; }
QScrollBar::handle { background:%(raised)s; border-radius:4px; margin:2px; }
QScrollBar::handle:hover { background:%(edge)s; }
QScrollBar::handle:vertical { min-height:28px; }
QScrollBar::handle:horizontal { min-width:28px; }
QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; }
QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }
QSlider::groove:horizontal { height:4px; border-radius:2px;
    background:%(field)s; }
QSlider::sub-page:horizontal { background:%(chosen)s; border-radius:2px; }
QSlider::handle:horizontal { width:14px; margin:-5px 0; border-radius:7px;
    background:%(text)s; }
QSlider::handle:horizontal:disabled { background:%(edge)s; }
QGroupBox { border:1px solid %(line)s; border-radius:6px; margin-top:10px;
    padding-top:6px; }
QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 4px;
    color:%(soft)s; }
QStatusBar, QStatusBar QLabel { font-size:12px; color:%(soft)s; }
QStatusBar::item { border:0; }
QLabel#editor_heading { color:%(soft)s; padding:4px; }
QLabel#title { font-size:26px; font-weight:700; }
QLabel#section { color:%(soft)s; font-weight:600; }
QLabel#hint { color:%(soft)s; }
QLabel#brand { color:%(accent)s; font-weight:800; letter-spacing:2px;
    padding:4px 12px 4px 6px; }
''' % COLORS


class c_list(W.QListWidget):
    """A list that says what would be in it."""

    def __init__(self, empty, parent=None):
        super().__init__(parent)
        self.m_empty = empty

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.count():
            painter = G.QPainter(self.viewport())
            painter.setPen(G.QColor(COLORS['off']))
            painter.drawText(
                self.viewport().rect().adjusted(12, 8, -12, -8),
                C.Qt.AlignmentFlag.AlignCenter |
                C.Qt.TextFlag.TextWordWrap, self.m_empty)


def palette():
    out, role = G.QPalette(), G.QPalette.ColorRole
    off = G.QPalette.ColorGroup.Disabled
    for one, name in (
            (role.Window, 'window'), (role.WindowText, 'text'),
            (role.Base, 'field'), (role.AlternateBase, 'panel'),
            (role.Text, 'text'), (role.Button, 'raised'),
            (role.ButtonText, 'text'), (role.ToolTipBase, 'panel'),
            (role.ToolTipText, 'text'), (role.PlaceholderText, 'off'),
            (role.Highlight, 'chosen'), (role.HighlightedText, 'text'),
            (role.Link, 'accent'), (role.Mid, 'line'), (role.Dark, 'field'),
            (role.Light, 'hover'), (role.Shadow, 'field')):
        out.setColor(one, G.QColor(COLORS[name]))
    for one in (role.WindowText, role.Text, role.ButtonText):
        out.setColor(off, one, G.QColor(COLORS['off']))
    return out


def apply(window):
    """For a window and all that it opens."""
    W.QApplication.setPalette(palette())
    window.setPalette(palette())
    window.setStyleSheet(STYLE)
