"""The editor's start page, its workspaces and the files of an archive."""
import importlib.util
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import wave
from folders import TESTS

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
QT = importlib.util.find_spec('PySide6') is not None
if QT:
    from PySide6 import QtWidgets as W

    from arika.editor.archive_panel import c_archive_panel, called, size
    from arika.editor.start_page import c_start_page

FILES = {name: (bytes(count), kind) for name, count, kind in (
    ('ply/p01/p01a.mdl', 2048, 'model'), ('ply/p01/p01a.pix', 9, 'texture'),
    ('ply/p02/p02a.mdl', 5, 'model'), ('stg/s01/s01a.stg', 3 << 20, 'stage'),
    ('stg/s01/s01a.pix', 7, 'texture'), ('font/5-24-2.fon', 5, 'font'))}

EDITOR = '''
    import sys
    from PySide6 import QtCore as C, QtWidgets as W
    app = W.QApplication([])
    from arika.editor import editor as e
    window = e.c_scene_editor()
    window.resize(1600, 900)
    window.show()
    docks = window.findChildren(W.QDockWidget)

    def go():
        for _ in range(3):
            app.processEvents()

    def places():
        go()
        return {dock.objectName(): (
            window.dockWidgetArea(dock), dock.geometry().getRect(),
            dock.isFloating()) for dock in docks if dock.isVisible()}

    # Nothing is open: only the first steps, and no empty panels.
    assert not places() and window.m_start.isVisible()
    assert window.m_workspaces.count() == window.m_view_mode.count() == (
        window.m_views.count()) == len(e.WORKSPACES)

    # A new workspace has its own panels, and gets them back.
    way = C.Qt.Orientation
    for index, (name, _what, panels) in enumerate(e.WORKSPACES):
        window.go_to(index)
        fresh = places()
        assert set(fresh) == set(panels), (name, set(fresh))
        assert window.m_views.isVisible() and not window.m_start.isVisible()
        assert window.m_views.currentIndex() == index
        assert window.m_workspaces.currentIndex() == index
        assert window.m_viewport_header.isVisible() == (index in (0, 1, 3))
        for change in (lambda dock: dock.close(),
                       lambda dock: dock.setFloating(True),
                       lambda dock: window.addDockWidget(
                           C.Qt.DockWidgetArea.LeftDockWidgetArea, dock),
                       lambda dock: dock.show()):
            for dock in docks:
                change(dock)
            go()
            window.reset_layout()
            assert places() == fresh, (name, places(), fresh)
        # The panels may take the room of the page.
        shown = [dock for dock in docks if dock.isVisible()]
        side = [dock for dock in shown if window.dockWidgetArea(dock) in (
            C.Qt.DockWidgetArea.LeftDockWidgetArea,)]
        if side:
            window.resizeDocks(side, [1500], way.Horizontal)
            go()
            assert window.centralWidget().width() <= 480, name
            assert window.size() == C.QSize(1600, 900), 'the window grew'
        window.m_preview_dock.show()
        window.resizeDocks([window.m_preview_dock], [900], way.Vertical)
        go()
        assert window.centralWidget().height() <= 320, name
        assert window.size() == C.QSize(1600, 900), 'the window grew'
        window.reset_layout()

    # How one leaves a workspace is how one finds it again.
    window.go_to(0)
    window.m_properties_dock.close()
    window.go_to(4)
    assert not places()
    window.go_to(0)
    assert 'scene_properties' not in places()
    assert 'scene_outliner' in places()
    window.keep_layout()
    window.m_settings.set_layouts(window.m_layouts)
    window.m_settings.save()
    again = e.c_scene_editor()
    assert not again.restoreState(C.QByteArray())
    again.show()
    again.go_to(0)
    go()
    assert again.m_properties_dock.isHidden()
    assert again.m_outliner_dock.isVisible()
    again.reset_layout()
    assert again.m_properties_dock.isVisible()

    # Reset layout is there to be found, and so is every panel.
    menu = next(action.menu() for action in window.menuBar().actions()
                if action.text() == 'Window')
    texts = [action.text() for action in menu.actions() if action.text()]
    assert texts[:len(docks)] == [dock.windowTitle() for dock in docks]
    assert 'Reset layout' in texts and 'Full screen game' in texts

    # The full screen needs a game; without one all stays as it is.
    window.full_screen()
    go()
    assert not window.isFullScreen() and window.menuBar().isVisible()
    window.m_virtual_files = {'a': b''}
    window.full_screen()
    go()
    assert window.isFullScreen() and not window.menuBar().isVisible()
    assert window.m_views.currentIndex() == 4
    window.full_screen()
    go()
    assert not window.isFullScreen() and window.menuBar().isVisible()
    print('checked')
    sys.stdout.flush()
    import os
    os._exit(0)
'''


@unittest.skipUnless(QT, 'PySide6 required')
class c_panel_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.m_panel = c_archive_panel()
        self.m_panel.show_files(FILES)
        self.addCleanup(self.m_panel.deleteLater)

    def _shown(self):
        return [text.split(' ')[0] for item, _kind, text in (
            self.m_panel.m_items) if not item.isHidden()]

    def _search(self, text):
        self.m_panel.m_search.setText(text)
        self.m_panel.filter()
        return self._shown()

    def test_folders_say_what_is_in_them(self):
        self.assertEqual(called(('ply',)), 'Fighters')
        self.assertEqual(called(('ply', 'p01')), 'Goku')
        self.assertEqual(called(('stg', 's00')), 'Test ground')
        self.assertEqual(called(('stg', 's03')), "Kami's Lookout")
        self.assertEqual(called(('stg', 's01')), 'Wasteland')
        self.assertEqual(called(('stg', 's08')), 'Wasteland at night')
        self.assertEqual(called(('stg', 's12')), "King Kai's Planet")
        self.assertEqual(called(('stg', 's99')), 'Stage 99')
        self.assertEqual(called(('dis', 'd01')), '')
        tops = [self.m_panel.m_tree.topLevelItem(index).text(0) for index in (
            range(self.m_panel.m_tree.topLevelItemCount()))]
        self.assertEqual(tops, [
            'Fonts  (font)', 'Fighters  (ply)', 'Stages  (stg)'])

    def test_sizes_are_short(self):
        self.assertEqual([size(count) for count in (
            9, 2048, 3 << 20)], ['9 B', '2 KB', '3.0 MB'])

    def test_a_search_knows_names_and_folders(self):
        self.assertEqual(len(self._search('')), len(FILES))
        self.assertEqual(self._search('goku .mdl'), ['ply/p01/p01a.mdl'])
        self.assertEqual(self._search('Stage 1'), [
            'stg/s01/s01a.pix', 'stg/s01/s01a.stg'])
        self.assertEqual(self._search('nothing at all'), [])
        self.assertIn('Nothing found', self.m_panel.m_count.text())

    def test_folders_count_what_is_shown(self):
        self._search('p01')
        fighters = self.m_panel.m_tree.topLevelItem(1)
        self.assertEqual(fighters.text(1), '2')
        self.assertTrue(fighters.isExpanded())
        self.assertTrue(self.m_panel.m_tree.topLevelItem(0).isHidden())
        self._search('')
        self.assertEqual(fighters.text(1), '3')
        self.assertFalse(fighters.isExpanded())

    def test_a_workspace_may_ask_for_a_type(self):
        self.m_panel.prefer('texture')
        self.assertEqual(len(self._shown()), 2)
        self.m_panel.prefer(None)
        self.assertEqual(len(self._shown()), len(FILES))
        self.m_panel.m_kind.setCurrentIndex(self.m_panel.m_kind.findData(
            'model'))
        self.m_panel.prefer('texture')              # somebody chose already
        self.assertEqual(len(self._shown()), 2)
        self.assertEqual(self.m_panel.m_kind.currentData(), 'model')

    def test_only_files_open(self):
        opened = []
        self.m_panel.opened.connect(opened.append)
        folder = self.m_panel.m_tree.topLevelItem(0)
        self.m_panel._activate(folder)
        self.m_panel._activate(folder.child(0))
        self.assertEqual(opened, ['font/5-24-2.fon'])

    def test_the_start_page_leads_on(self):
        done, recent = [], []
        page = c_start_page((('Open', 'it', lambda: done.append(1)),))
        self.addCleanup(page.deleteLater)
        page.findChild(W.QPushButton).click()
        self.assertEqual(done, [1])
        page.recent.connect(lambda *what: recent.append(what))
        page.show_recent([
            {'type': 'archive', 'path': __file__},
            {'type': 'stage', 'path': '/not/there.stg'}])
        self.assertEqual(page.m_list.count(), 1)
        page._open(page.m_list.item(0))
        self.assertEqual(recent, [(str(Path(__file__)), 'archive')])


class c_opening_tests(unittest.TestCase):
    """What one double-clicks in the archive."""

    def test_a_bank_is_listed_and_decoded_like_before(self):
        from arika.formats.audio import HEADER, decode_adpcm
        from arika.formats.audio_import import encode_adpcm
        from arika.formats.sound_bank import sounds
        one = encode_adpcm([(index * 37) % 900 for index in range(560)], 4, 3)
        body = bytes(one) * 2
        bank = struct.pack('<IIIIIII', 100, 2, len(body), 1024, 0, 2048,
                           len(one)).ljust(HEADER, b'\0') + body
        both = sounds(bank, 'snd/a.ase')
        self.assertEqual([sound.m_name for sound in both],
                         ['Sound 0', 'Sound 1'])
        self.assertEqual(both[1].m_rate, 2 * both[0].m_rate)
        self.assertAlmostEqual(both[0].m_seconds, (
            len(one) // 16 * 28) / both[0].m_rate)
        with wave.open(io.BytesIO(both[0].wave())) as heard:
            self.assertEqual(heard.getframerate(), both[0].m_rate)
            self.assertEqual(heard.readframes(9999), decode_adpcm(
                bytes(one))[0].tobytes())

    def test_a_container_becomes_its_textures(self):
        from arika.editor.scene_project import c_scene_project
        from test_menu_editor_navigation import synthetic_menu_pix
        project = c_scene_project.__new__(c_scene_project)
        project.m_document, project.m_changed = {'textures': [{}]}, False
        project.m_history, project.m_future = [], []
        project.m_stage = None
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'some.pix'
            path.write_bytes(synthetic_menu_pix(3))
            self.assertEqual(project.import_texture(path), 1)   # the first
        self.assertEqual(len(project.m_document['textures']), 4)
        self.assertEqual(len(project.m_document['images']), 3)

    @unittest.skipUnless(QT and importlib.util.find_spec('wgpu'), 'wgpu')
    def test_a_fighter_stands_there_with_two_hands(self):
        from arika.editor.editor import other_variants
        names = ['MeshBody', 'MeshHair', 'MeshHairS', 'MeshLHandA',
                 'MeshLHandB', 'MeshRHandA', 'MeshRHandC', 'HeadTexAB',
                 'HeadTexBA']
        for ending in ('', '_geometry'):
            hidden = other_variants([name + ending for name in names], 1)
            self.assertEqual([names[index] for index in sorted(hidden)], [
                'MeshHairS', 'MeshLHandB', 'MeshRHandC', 'HeadTexBA'])
        self.assertEqual(other_variants(['Rock', 'HeadTexBA']), set())

    def test_parts_of_a_moving_character_can_be_hidden(self):
        from arika.editor.scene_characters import (
            load_skinned_character, merge_character)
        from arika.editor.scene_state import hidden_nodes
        from test_scene_characters import CharacterPreviewTests
        with tempfile.TemporaryDirectory() as folder:
            character = load_skinned_character(CharacterPreviewTests(
                ).character(Path(folder) / 'one.gltf'))
        empty = {'nodes': [], 'scenes': [{'nodes': []}], 'scene': 0}
        for hidden, count in (((), 0), ((0,), 1)):
            document, _actor = merge_character(
                empty, character, 'one', hidden_indices=hidden, skinned=True)
            self.assertEqual(len(hidden_nodes(document)), count)


@unittest.skipUnless(QT and all(importlib.util.find_spec(name) for name in (
    'rendercanvas', 'wgpu')), 'Qt dependencies required')
class c_editor_tests(unittest.TestCase):
    def test_workspaces(self):
        # An empty home keeps the user's saved layout out of the test.
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, '-c',textwrap.dedent(EDITOR)],
                cwd=TESTS, capture_output=True, text=True,
                timeout=100, env=dict(
                    os.environ, HOME=home, USERPROFILE=home,
                    QT_QPA_PLATFORM='offscreen',
                    ARIKA_PRESENT_METHOD='bitmap'))
        self.assertIn('checked', result.stdout, result.stderr)


if __name__ == '__main__':
    unittest.main()
