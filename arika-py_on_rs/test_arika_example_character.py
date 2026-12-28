"""'Add example Goku' with the model missing and present, in every editor here."""
import importlib
import importlib.util
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import arika_scene_characters as characters

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
ROOT=Path(__file__).resolve().parent.parent
EDITORS=('arika_scene_editor','arika_editor')


class ExamplePathTests(unittest.TestCase):
    def test_example_is_looked_up_in_repository_examples(self):
        self.assertEqual(characters.EXAMPLE_CHARACTER.parent,ROOT/'examples')
        self.assertTrue((characters.EXAMPLE_CHARACTER.parent/'goku_action_232_native_clock.json').is_file())

    def test_message_names_the_expected_file(self):
        self.assertIn(str(characters.EXAMPLE_CHARACTER),characters.missing_example_message(characters.EXAMPLE_CHARACTER))


@unittest.skipUnless(all(importlib.util.find_spec(n) for n in ('PySide6','rendercanvas','wgpu')),'Qt dependencies required')
class ExampleActionTests(unittest.TestCase):
    def run_action(self,name,project,path):
        editor=importlib.import_module(name);imported=[]
        window=SimpleNamespace(m_project=project,
            statusBar=lambda:SimpleNamespace(showMessage=lambda text:None),
            import_character=lambda *args,**kwargs:imported.append((args,kwargs)))
        with patch.object(characters,'EXAMPLE_CHARACTER',path),patch.object(editor.W.QMessageBox,'information') as dialog:
            editor.c_scene_editor.add_example_character(window)
        return window,imported,dialog

    def test_missing_model_explains_and_leaves_project_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'missing.gltf'
            for name in EDITORS:
                with self.subTest(editor=name):
                    project=object()
                    window,imported,dialog=self.run_action(name,project,path)
                    self.assertIs(window.m_project,project)
                    self.assertEqual(imported,[])
                    dialog.assert_called_once()
                    self.assertIn(str(path),dialog.call_args.args[2])

    def test_missing_model_does_not_create_a_blank_project(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in EDITORS:
                with self.subTest(editor=name):
                    window,_,dialog=self.run_action(name,None,Path(directory)/'missing.gltf')
                    self.assertIsNone(window.m_project)
                    dialog.assert_called_once()

    def test_present_model_is_imported(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'example.gltf';path.touch()
            for name in EDITORS:
                with self.subTest(editor=name):
                    _,imported,dialog=self.run_action(name,object(),path)
                    self.assertEqual(imported,[((path,),dict(name='Goku',choose=False))])
                    dialog.assert_not_called()


if __name__=='__main__':
    unittest.main()
