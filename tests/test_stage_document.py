import tempfile
from pathlib import Path
import unittest
from arika.editor.stage_document import c_stage_document
from test_stages import stg_fixture

class StageDocumentTests(unittest.TestCase):
    def test_document_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'scene.stg';source.write_bytes(stg_fixture());doc=c_stage_document(source)
            before=doc.m_data;offset=doc.m_scene['nodes'][2]['offset']
            doc.set_transform(2,[20,30,40,0,.5,0,1,2,1])
            self.assertEqual(doc.m_data[:offset+8],before[:offset+8])
            self.assertEqual(doc.m_data[offset+44:],before[offset+44:])
            target=Path(tmp)/'edited.stg';doc.save_as(target)
            self.assertEqual(source.read_bytes(),before)
            self.assertEqual(c_stage_document(target).m_scene['nodes'][2]['translation'],[20,30,40])
            doc.undo();self.assertEqual(doc.m_data,before)
            doc.redo();self.assertEqual(doc.m_data,target.read_bytes())
            with self.assertRaises(ValueError):doc.save_as(source)
            with self.assertRaises(ValueError):doc.set_transform(2,[float('nan')]*9)


if __name__ == '__main__':
    unittest.main()
