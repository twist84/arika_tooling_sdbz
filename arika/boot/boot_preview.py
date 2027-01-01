"""Boots the game inside the Main menu tab.

`c_boot_bar` plays the screens from the video mode to the title in the main
menu's place. When they are over the main menu starts. The pictures and the
font come from the opened archive; nothing here ships game artwork.
"""
from pathlib import Path

from PySide6 import QtCore as C, QtWidgets as W

from arika.boot.native_boot import (
    DISPLAY_TEXTURES, TEXTURES, c_native_boot)
from arika.formats.builds import BETA, EUROPE, build_of
from arika.screens.controller import MENU as PAD_MENU, taken
from arika.screens.options_menu_preview import (
    KEYS, SCREEN, c_options_menu_view)

BOOT_KEYS = KEYS | {C.Qt.Key.Key_Space: 'start'}
WORDS = {
    'video': 'Video mode: up and down, Enter to choose',
    'health': 'Health warning',
    'logos': 'Logos: Enter or Space for the next one',
    'movie': 'Opening movie: Enter or Space to end it',
    'title': 'Title: Enter or Space to start',
}
WAITS = 'Press Boot game or Enter to begin'
SETTLED = 60                    # frames until the first screen is in sight
BY_ITSELF = ' (goes on by itself)'
MOVIE = ('The opening movie was left out: it is MOVIE/OP_USA.SFD on the disc, and '
         'belongs in a MOVIE folder beside INFO.DAT. ')


def find_movie(info_path):
    """`movie/op_usa.sfd` beside INFO.DAT, as on the disc, or None."""
    def child(folder, wanted):
        return next((path for path in sorted(folder.iterdir())
                     if path.name.lower().split(';')[0] == wanted), None)
    try:
        folder = child(Path(info_path).parent, 'movie')
        return folder and child(folder, 'op_usa.sfd')
    except OSError:
        return None


class c_movie_player:
    """Lets Qt decode the movie and keeps its last picture.

    Where Qt cannot play anything, the movie is over at once.
    """

    VOLUME = 0.65                       # 0x3E1D70

    def __init__(self, path, volume):
        self.m_picture, self.m_over = None, False
        self.m_player = None
        try:
            from PySide6 import QtMultimedia as M
        except ImportError:             # a system without its libraries
            self.m_over = True
            return
        self.m_player, self.m_frames = M.QMediaPlayer(), M.QVideoSink()
        self.m_speaker = M.QAudioOutput()
        self.m_speaker.setVolume(self.VOLUME * volume)
        self.m_player.setAudioOutput(self.m_speaker)
        self.m_player.setVideoSink(self.m_frames)
        self.m_frames.videoFrameChanged.connect(self._keep)
        self.m_player.mediaStatusChanged.connect(self._follow)
        self.m_player.errorOccurred.connect(self._fail)
        self.m_player.setSource(C.QUrl.fromLocalFile(str(path)))
        self.m_player.play()

    def _keep(self, frame):
        if frame.isValid():
            self.m_picture = frame

    def _follow(self, status):
        self.m_over |= status == type(status).EndOfMedia

    def _fail(self, *_error):
        self.m_over = True

    def pause(self, paused):
        if self.m_player is not None:
            (self.m_player.pause if paused else self.m_player.play)()

    def stop(self):
        if self.m_player is not None:
            self.m_player.stop()

    def paint(self, painter):
        painter.fillRect(SCREEN, C.Qt.GlobalColor.black)
        if self.m_picture is not None:
            painter.drawImage(SCREEN, self.m_picture.toImage())


class c_boot_bar(W.QWidget):
    """Runs the boot screens at 60 frames a second."""

    changed = C.Signal()
    closed = C.Signal()
    idles = C.Signal()                  # nobody pressed Start at the title

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m_view, self.m_build = c_options_menu_view(TEXTURES), BETA
        self.m_screen, self.m_queue, self.m_said = None, [], None
        self.m_came_from_logos = False
        self.m_waits = False                # only the first picture, still
        self.m_play = lambda _sounds: None  # called with each frame's sounds
        self.m_movie_path = self.m_movie = None
        self.m_movie_volume = lambda: 1.0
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
        self.m_build = build_of(virtual_files)
        self.m_view.m_wanted = TEXTURES | (
            DISPLAY_TEXTURES if self.m_build == EUROPE else {})
        return self.m_view.load_archive_assets(virtual_files)

    def active(self):
        return self.m_screen is not None

    def open(self, first='video', by_itself=None):
        """Start at a screen; false when its files are not loaded."""
        if not self.m_view.ready():
            return False
        self.m_screen = c_native_boot(
            first, self.m_by_itself.isChecked() if by_itself is None
            else by_itself, movie=self.m_movie_path is not None,
            build=self.m_build)
        self._stop_movie()
        self.m_waits = False
        self.m_came_from_logos, self.m_said = False, None
        self.m_queue.clear()
        self._say()
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def wait(self):
        """Show the first screen, still, until somebody boots the game."""
        if not self.open(by_itself=False):
            return False
        self.m_timer.stop()
        for _frame in range(SETTLED):
            self.m_screen.step(())
        self.m_waits = True
        self.m_status.setText(WAITS)
        self.m_status.setToolTip(WAITS)
        self.changed.emit()
        return True

    def stop(self):
        """Close at once, without a `closed` signal."""
        self.m_timer.stop()
        self._stop_movie()
        self.m_screen, self.m_waits = None, False
        self.m_queue.clear()
        self.setVisible(False)

    def skip(self):
        if self.m_waits:
            self.open()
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
        if self.active() and not self.m_waits:
            self.m_screen.m_by_itself = value
            self.m_said = None
            self._say()

    def _say(self):
        """Name the screen, and what is missing before it."""
        screen = self.m_screen
        waits = bool(screen.m_script) and screen.m_by_itself
        said = screen.m_name, waits
        if said == self.m_said:
            return
        if self.m_said and self.m_said[0] == 'logos':
            self.m_came_from_logos = screen.m_name == 'title'
        self._follow_movie()
        self.m_said = said
        text = WORDS[screen.m_name] + (BY_ITSELF if waits else '')
        if screen.m_name == 'title':
            text = (MOVIE if self.m_came_from_logos else '') + text
        self.m_status.setText(text)
        self.m_status.setToolTip(text)

    def press(self, name):
        """Press for the next frame; Enter is Start where only that counts."""
        if self.m_waits:
            if name in ('confirm', 'start'):
                self.open()
        elif self.active() and len(self.m_queue) < 8:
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

    def pad(self, _player, button, down, again):
        """A button of a controller."""
        name = PAD_MENU.get(button)
        if not name or not down or again:
            return
        if name != 'confirm' or self.m_waits or (
                self.m_screen is not None and self.m_screen.m_name == 'video'):
            self.press(name)                # only Start counts elsewhere

    def step(self):
        """One game frame."""
        if self.m_screen is None or self.m_waits:
            return
        if self.m_movie is not None and self.m_movie.m_over:
            self.m_screen.m_app.m_ended = True
        self.m_play(self.m_screen.step(
            taken(self.m_queue)))
        self._after()

    def _after(self):
        if self.m_screen.m_result == 'demo':
            self.stop()
            self.idles.emit()
        elif self.m_screen.m_result:
            self.finish()
        else:
            self._say()
        self.changed.emit()

    def _follow_movie(self):
        """Start the movie with its screen and stop it with it."""
        if self.m_screen.m_name != 'movie':
            self._stop_movie()
        elif self.m_movie is None:
            self.m_movie = c_movie_player(
                self.m_movie_path, self.m_movie_volume())

    def _stop_movie(self):
        if self.m_movie is not None:
            self.m_movie.stop()
            self.m_movie = None

    def paint(self, painter, smooth=True):
        if self.m_screen is not None:
            painter.fillRect(SCREEN, C.Qt.GlobalColor.black)
            if self.m_movie is not None:
                self.m_movie.paint(painter)
            self.m_view.paint(painter, self.m_screen.draw(),
                              self.m_screen.fade(), smooth,
                              self.m_screen.white())

    def hideEvent(self, event):
        self.m_timer.stop()
        if self.m_movie is not None:
            self.m_movie.pause(True)
        super().hideEvent(event)

    def showEvent(self, event):
        if self.active() and not self.m_waits:
            self.m_timer.start()
            if self.m_movie is not None:
                self.m_movie.pause(False)
        super().showEvent(event)
