"""Opening a stage or a project from a file."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
QT = importlib.util.find_spec('PySide6') is not None


@unittest.skipUnless(QT, 'PySide6 missing')
class c_open_tests(unittest.TestCase):
    def _open(self, kind):
        import arika_editor as editor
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
        import arika_editor as editor
        window = mock.Mock()
        with mock.patch.object(editor, 'arika_ffon') as fonts:
            fonts.parse_ffon.return_value = mock.Mock(
                glyph_count=1, width=2, height=3, bits_per_pixel=4,
                page_count=5, columns_per_page=6, mapped_cells=lambda: [7])
            editor.c_scene_editor.preview_font(window, 'a.fon', b'font')
        window.fail.assert_not_called()
        window.m_preview.setPlainText.assert_called_once_with(
            fonts.font_info_text.return_value)


if __name__ == '__main__':
    unittest.main()
