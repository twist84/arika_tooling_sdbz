"""Loads something in another thread behind the game's loading screen."""
import threading

from arika.editor.background import c_unswept
from arika.boot.native_loading import DONE, WHO, c_native_loading, textures
from arika.screens.options_menu_preview import SCREEN, c_options_menu_view
from PySide6 import QtCore as C, QtGui as G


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
    def of(cls, files, stage, who, work, next_stage=True, fallback=False):
        """None when the archive or the game has no such screen."""
        wanted = textures(stage, who)
        if wanted is None and not fallback:
            return None
        if wanted is None:
            wanted = {'who': ('dis/d03/%s.pix' % WHO[who], 0)} if (
                who in WHO) else {}
        view = c_options_menu_view(wanted)
        view.load_archive_assets(files)
        if view.ready():
            return cls(view, work, next_stage)
        if fallback:
            return cls(view if view.writes() else None, work, next_stage)
        return None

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
        if self.m_view is None:
            painter.save()
            painter.setPen(G.QColor('white'))
            painter.drawText(SCREEN, C.Qt.AlignmentFlag.AlignCenter, 'Loading...')
            painter.restore()
            return
        self.m_view.paint(painter, self.m_screen.draw(),
                          self.m_screen.fade(), smooth)
