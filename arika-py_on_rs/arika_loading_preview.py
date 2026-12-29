"""Loads something in another thread behind the game's loading screen."""
import gc
import threading

from arika_native_loading import DONE, c_native_loading, textures
from arika_options_menu_preview import SCREEN, c_options_menu_view
from PySide6 import QtCore as C


class c_unswept:
    """No garbage collection while something loads.

    It would look through everything that was just read again and again, which
    takes longer than reading, and stops the picture meanwhile.
    """

    s_lock, s_count, s_was_on = threading.Lock(), 0, False

    def __enter__(self):
        kind = type(self)
        with kind.s_lock:
            if not kind.s_count:
                kind.s_was_on = gc.isenabled()
                gc.disable()
            kind.s_count += 1

    def __exit__(self, *_error):
        kind = type(self)
        with kind.s_lock:
            kind.s_count -= 1
            if not kind.s_count and kind.s_was_on:
                gc.enable()


class c_loading:
    """The screen and `work`, whose answer is `m_result` in the end.

    What goes wrong is kept in `m_error`. Whoever loses interest just forgets
    the object; its thread ends with the work.
    """

    def __init__(self, view, work, next_stage=True):
        self.m_view, self.m_work = view, work
        self.m_screen = c_native_loading(next_stage)
        self.m_result = self.m_error = None
        self.m_pressed = False
        self.m_thread = threading.Thread(target=self._run, daemon=True)
        self.m_thread.start()

    @classmethod
    def of(cls, files, stage, who, work, next_stage=True):
        """None when the archive or the game has no such screen."""
        wanted = textures(stage, who)
        if wanted is None:
            return None
        view = c_options_menu_view(wanted)
        view.load_archive_assets(files)
        return cls(view, work, next_stage) if view.ready() else None

    def _run(self):
        try:
            with c_unswept():
                self.m_result = self.m_work()
        except Exception as error:      # told by whoever asked for it
            self.m_error = error

    def press(self):
        self.m_pressed = True

    def step(self):
        """One frame; true when the screen is over."""
        self.m_screen.step(not self.m_thread.is_alive(), self.m_pressed)
        return self.m_screen.m_state == DONE

    def paint(self, painter, smooth=True):
        painter.fillRect(SCREEN, C.Qt.GlobalColor.black)
        self.m_view.paint(painter, self.m_screen.draw(),
                          self.m_screen.fade(), smooth)
