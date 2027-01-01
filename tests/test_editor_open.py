"""Opening a stage or a project from a file."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
from folders import TESTS

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
QT = importlib.util.find_spec('PySide6') is not None


@unittest.skipUnless(QT, 'PySide6 missing')
class c_open_tests(unittest.TestCase):
    def _open(self, kind):
        from arika.editor import editor
        window = mock.Mock()
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
                editor, 'c_scene_project') as project:
            path = Path(folder).resolve() / 'a.stg'
            path.write_bytes(b'stage')
            editor.c_scene_editor.load_scene_file(window, str(path), kind)
        window.fail.assert_not_called()
        window.populate.assert_called_once_with(True)
        window.remember_file.assert_called_once_with(str(path), kind)
        return window, project, str(path)

    def test_a_stage_is_read_once_and_tells_what_it_uses(self):
        window, project, path = self._open('stage')
        project.assert_called_once_with(path)
        window._show_stage_xrefs.assert_called_once_with(path, b'stage')
        self.assertIsNone(window.m_project_path)

    def test_a_project_is_read_once(self):
        window, project, path = self._open('project')
        project.load.assert_called_once_with(path)
        window._show_stage_xrefs.assert_not_called()
        self.assertEqual(window.m_project_path, path)

    def test_a_font_tells_about_itself(self):
        from arika.editor import editor
        window = mock.Mock()
        with mock.patch.object(editor, 'arika_ffon') as fonts:
            fonts.parse_ffon.return_value = mock.Mock(
                glyph_count=1, width=2, height=3, bits_per_pixel=4,
                page_count=5, columns_per_page=6, mapped_cells=lambda: [7])
            editor.c_scene_editor.preview_font(window, 'a.fon', b'font')
        window.fail.assert_not_called()
        window.m_preview.setPlainText.assert_called_once_with(
            fonts.font_info_text.return_value)

    def test_the_clips_of_a_character_play_and_stop(self):
        """In a process of its own, as it has a whole window."""
        code = """
            from PySide6 import QtWidgets as W
            app = W.QApplication([])
            from types import SimpleNamespace as N
            from unittest import mock
            from arika.editor import editor as e
            from arika.editor import editor_animation as a
            window = e.c_scene_editor()
            window.show()
            assert window.m_animation_dock.isHidden()
            shown = []
            for view in (window.m_view, window.m_object_view):
                view.set_project = lambda project, **more: shown.append(project)
            window.m_project = N(m_document=dict(
                animations=[dict(name='walk')]), m_changed=False)
            window.refresh_animation_list()
            assert [window.m_animation_combo.itemText(index) for index in (
                range(window.m_animation_combo.count()))][1:] == ['walk']
            preview = N(m_duration=2.0, seek=lambda at: at, m_project='posed')
            with mock.patch.object(
                    a, 'c_animation_preview', return_value=preview):
                window.m_animation_combo.setCurrentIndex(1)
            assert shown[-2:] == ['posed'] * 2
            assert window.m_view.m_animation_readonly
            assert not window.m_tree.isEnabled()
            window.m_animation_slider.setValue(500)
            assert window.m_animation_label.text() == '1.00 / 2.00 s'
            window.play_animation()
            assert window.m_animation_timer.isActive()
            window.stop_animation_preview()
            assert not window.m_animation_timer.isActive()
            assert shown[-2:] == [window.m_project] * 2
            assert window.m_tree.isEnabled()
            assert not window.m_view.m_animation_readonly
            print('checked', flush=True)
            import os
            os._exit(0)
        """
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, '-c',textwrap.dedent(code)],
                cwd=TESTS, capture_output=True, text=True,
                timeout=60, env=dict(
                    os.environ, HOME=home, USERPROFILE=home,
                    QT_QPA_PLATFORM='offscreen',
                    ARIKA_PRESENT_METHOD='bitmap'))
        self.assertIn('checked', result.stdout, result.stderr)


if __name__ == '__main__':
    unittest.main()
