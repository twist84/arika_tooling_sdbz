"""Offscreen smoke tests for the editable SPT source widgets."""
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6 import QtWidgets as W
except ImportError:
    W = None


@unittest.skipIf(W is None, 'PySide6 unavailable')
class SourceEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        from arika.editor.script_preview import SourceEdit, SourceHighlighter
        self.editor = SourceEdit()
        self.highlighter = SourceHighlighter(self.editor.document(), self.editor.palette())
        self.editor.resize(600, 300)
        self.editor.show()
        self.app.processEvents()

    def tearDown(self):
        self.editor.close()
        self.editor.deleteLater()
        self.app.processEvents()

    def test_gutter_tracks_line_count_without_changing_source(self):
        self.editor.setPlainText('SPT1')
        initial = self.editor.gutter_width()
        source = '\n'.join(['command 39'] * 120)
        self.editor.setPlainText(source)
        self.app.processEvents()
        self.assertEqual(self.editor.blockCount(), 120)
        self.assertGreater(self.editor.gutter_width(), initial)
        self.assertEqual(self.editor.gutter.width(), self.editor.gutter_width())
        self.editor.verticalScrollBar().setValue(self.editor.verticalScrollBar().maximum())
        self.app.processEvents()
        self.assertEqual(self.editor.toPlainText(), source)

    def test_highlighter_formats_directives_and_raw_payload(self):
        source = 'command 39\ntoken 5 deadbeef -'
        self.editor.setPlainText(source)
        self.highlighter.rehighlight()
        first = self.editor.document().firstBlock()
        self.assertTrue(any(f.start == 0 and f.length == 7 for f in first.layout().formats()))
        second = first.next()
        self.assertTrue(any(f.start == 5 for f in second.layout().formats()))
        self.assertEqual(self.editor.toPlainText(), source)
