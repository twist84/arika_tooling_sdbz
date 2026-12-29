"""Reset layout puts every window back, and the centre gives way to them."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

CODE = '''
    import importlib, sys
    from PySide6 import QtCore as C, QtWidgets as W
    app = W.QApplication([])
    window = importlib.import_module(sys.argv[1]).c_scene_editor()
    window.resize(1920, 1000)
    window.show()
    docks = window.findChildren(W.QDockWidget)
    header = window.findChild(W.QToolBar, 'workspace_header')
    area = C.Qt.DockWidgetArea

    menu = next(action.menu() for action in window.menuBar().actions()
                if action.text() == 'Window')
    listed = [action.text() for action in menu.actions() if action.text()]
    assert listed == [dock.windowTitle() for dock in docks] + [
        'Reset layout'], listed

    def places():
        for _ in range(3):
            app.processEvents()
        return {dock.objectName(): (
            window.dockWidgetArea(dock), dock.geometry().getRect(),
            dock.isVisible(), dock.isFloating()) for dock in docks}

    def reset():
        menu = next(action.menu() for action in window.menuBar().actions()
                    if action.text() == 'Window')
        next(action for action in menu.actions()
             if action.text() == 'Reset layout').trigger()

    fresh = places()
    assert len(docks) >= 5 and all(place[2] for place in fresh.values())
    reset()
    assert places() == fresh, 'a new layout moved'

    for dock in docks:
        dock.close()
    header.hide()
    reset()
    assert places() == fresh, 'closed windows'
    assert header.isVisible()

    for dock in docks:
        dock.setFloating(True)
        dock.resize(500, 400)
    reset()
    assert places() == fresh, 'floating windows'

    for dock in docks:
        window.addDockWidget(area.LeftDockWidgetArea, dock)
    for dock in docks[1:]:
        window.tabifyDockWidget(docks[0], dock)
    assert places() != fresh
    reset()
    assert places() == fresh, 'moved and tabbed windows'

    # The windows may take the room of the viewport, whatever page it shows.
    way = C.Qt.Orientation
    pages = window.m_view_mode.count()
    for page in range(pages):
        window.m_view_mode.setCurrentIndex(page)
        window.resizeDocks([window.m_properties_dock], [1900], way.Horizontal)
        window.resizeDocks([window.m_audio_dock], [900], way.Vertical)
        places()
        centre = window.centralWidget()
        assert centre.width() <= 480 and centre.height() <= 320, (
            'page %d keeps %s' % (page, centre.size().toTuple()))
        assert window.size() == C.QSize(1920, 1000), 'the window grew'
        reset()
        window.m_view_mode.setCurrentIndex(0)
        assert places() == fresh, 'resized windows, page %d' % page

    # A page too large for the room it gets scrolls.
    menu = window.m_menu_view
    window.m_view_mode.setCurrentIndex(4)
    window.resizeDocks([window.m_properties_dock], [1900], way.Horizontal)
    places()
    assert menu.width() >= menu.minimumSizeHint().width(), 'menu is cut off'
    print('checked')
    sys.stdout.flush()
    import os
    os._exit(0)
'''


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 required')
class c_window_layout_tests(unittest.TestCase):
    def _check(self, editor):
        # An empty home keeps the user's saved layout out of the test.
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, '-c', textwrap.dedent(CODE), editor],
                cwd=Path(__file__).parent, capture_output=True, text=True,
                timeout=60, env=dict(
                    os.environ, HOME=home, USERPROFILE=home,
                    QT_QPA_PLATFORM='offscreen',
                    ARIKA_PRESENT_METHOD='bitmap'))
        self.assertIn('checked', result.stdout, result.stderr)

    def test_editor(self):
        self._check('arika_editor')

    def test_scene_editor(self):
        self._check('arika_scene_editor')


if __name__ == '__main__':
    unittest.main()
