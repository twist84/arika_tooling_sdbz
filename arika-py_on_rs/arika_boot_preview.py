"""Boots the game inside the Main menu tab.

`c_boot_bar` plays the screens from the video mode to the title in the main
menu's place. When they are over the main menu starts. The pictures and the
font come from the opened archive; nothing here ships game artwork.
"""
from PySide6 import QtCore as C, QtWidgets as W

from arika_native_boot import TEXTURES, c_native_boot
from arika_options_menu_preview import KEYS, SCREEN, c_options_menu_view

BOOT_KEYS = KEYS | {C.Qt.Key.Key_Space: 'start'}
WORDS = {
    'video': 'Video mode: up and down, Enter to choose',
    'health': 'Health warning',
    'logos': 'Logos: Enter or Space for the next one',
    'title': 'Title: Enter or Space to start',
}
BY_ITSELF = ' (goes on by itself)'
MOVIE = 'The opening movie before the title is not reproduced. '
DEMO = 'The demo fight is not reproduced; back at the title. '


class c_boot_bar(W.QWidget):
    """Runs the boot screens at 60 frames a second."""

    changed = C.Signal()
    closed = C.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m_view = c_options_menu_view(TEXTURES)
        self.m_screen, self.m_queue, self.m_said = None, [], None
        self.m_came_from_logos = False
        self.m_play = lambda _sounds: None  # called with each frame's sounds
        self.m_timer = C.QTimer(self)
        self.m_timer.setTimerType(C.Qt.TimerType.PreciseTimer)
        self.m_timer.setInterval(1000 // 60)
        self.m_timer.timeout.connect(self.step)

        layout = W.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for text, tip, action in (
                ('Skip', 'Go on to the next screen', self.skip),
                ('Restart', 'Boot from the video mode again', self.restart),
                ('Main menu', 'Go straight to the main menu', self.finish)):
            button = W.QPushButton(text)
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, a=action: a())
            layout.addWidget(button)
        self.m_by_itself = W.QCheckBox('By itself')
        self.m_by_itself.setChecked(True)
        self.m_by_itself.setToolTip(
            'Choose "To Game" and press Start without waiting for you. A key '
            'hands that screen over to you.')
        self.m_by_itself.toggled.connect(self._set_by_itself)
        layout.addWidget(self.m_by_itself)
        self.m_status = W.QLabel('')
        self.m_status.setSizePolicy(
            W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        layout.addWidget(self.m_status, 1)
        self.setVisible(False)

    def load_archive_assets(self, virtual_files):
        """Use another archive; a running boot ends."""
        self.stop()
        return self.m_view.load_archive_assets(virtual_files)

    def active(self):
        return self.m_screen is not None

    def open(self, first='video', by_itself=None):
        """Start at a screen; false when its files are not loaded."""
        if not self.m_view.ready():
            return False
        self.m_screen = c_native_boot(
            first, self.m_by_itself.isChecked() if by_itself is None
            else by_itself)
        self.m_came_from_logos, self.m_said = False, None
        self.m_queue.clear()
        self._say()
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def stop(self):
        """Close at once, without a `closed` signal."""
        self.m_timer.stop()
        self.m_screen = None
        self.m_queue.clear()
        self.setVisible(False)

    def skip(self):
        if self.active():
            self.m_screen.skip()
            self._after()

    def restart(self):
        self.open()

    def finish(self):
        """The main menu takes over."""
        if self.active():
            self.stop()
            self.closed.emit()

    def _set_by_itself(self, value):
        if self.active():
            self.m_screen.m_by_itself = value
            self.m_said = None
            self._say()

    def _say(self):
        """Name the screen, and what is missing before it."""
        screen = self.m_screen
        waits = bool(screen.m_script) and screen.m_by_itself
        said = screen.m_name, waits, screen.m_idle
        if said == self.m_said:
            return
        if self.m_said and self.m_said[0] == 'logos':
            self.m_came_from_logos = screen.m_name == 'title'
        self.m_said = said
        text = WORDS[screen.m_name] + (BY_ITSELF if waits else '')
        if screen.m_name == 'title':
            text = (DEMO if screen.m_idle else
                    MOVIE if self.m_came_from_logos else '') + text
        self.m_status.setText(text)
        self.m_status.setToolTip(text)

    def press(self, name):
        """Queue one button press; Enter is Start where only Start counts."""
        if self.active() and len(self.m_queue) < 8:
            if name == 'confirm' and self.m_screen.m_name != 'video':
                name = 'start'
            self.m_queue.append(name)

    def key(self, event, down):
        """Handle a key; false when it means nothing here."""
        name = BOOT_KEYS.get(event.key())
        if name is None:
            return False
        if down and not event.isAutoRepeat():
            self.press(name)
        return True

    def step(self):
        """One game frame."""
        if self.m_screen is None:
            return
        self.m_play(self.m_screen.step(
            (self.m_queue.pop(0),) if self.m_queue else ()))
        self._after()

    def _after(self):
        if self.m_screen.m_result:
            self.finish()
        else:
            self._say()
        self.changed.emit()

    def paint(self, painter, smooth=True):
        if self.m_screen is not None:
            painter.fillRect(SCREEN, C.Qt.GlobalColor.black)
            self.m_view.paint(painter, self.m_screen.draw(),
                              self.m_screen.fade(), smooth,
                              self.m_screen.white())

    def hideEvent(self, event):
        self.m_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        if self.active():
            self.m_timer.start()
        super().showEvent(event)
