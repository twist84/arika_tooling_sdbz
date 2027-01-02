import struct
import unittest

from arika.formats import scripts as arika_scripts


def fixture():
    # One program: a string, command payload, variable, and symbol token.
    code = (struct.pack('<BI', 1, 3) + b'abc\0' +
            struct.pack('<BI', 2, (2 << 16) | 68) + b'xy' +
            struct.pack('<BI', 3, (4 << 16) | 2) +
            struct.pack('<BI', 4, ord('=')))
    program = struct.pack('<7I', 0, 5, len(code), 0, len(code), len(code), len(code)) + code
    return struct.pack('<II', 1, len(program)) + program + b'tail'


class ScriptTests(unittest.TestCase):
    def test_exact_roundtrip_variable_tokens_and_trailer(self):
        source = fixture()
        self.assertEqual(arika_scripts.rebuild(arika_scripts.parse(source)), source)

    def test_edit_same_size_string_and_command_payload(self):
        parsed = arika_scripts.parse(fixture())
        tokens = parsed['programs'][0]['tokens']
        tokens[0]['string_bytes_hex'] = b'def\0'.hex()
        tokens[1]['extra_hex'] = b'zz'.hex()
        rebuilt = arika_scripts.rebuild(parsed)
        self.assertIn(b'def\0', rebuilt)
        self.assertIn(b'zz', rebuilt)

    def test_reject_changed_token_extent(self):
        parsed = arika_scripts.parse(fixture())
        parsed['programs'][0]['tokens'][0]['string_bytes_hex'] = b'longer\0'.hex()
        with self.assertRaises(ValueError):
            arika_scripts.rebuild(parsed)

    def test_reject_bad_entrypoint(self):
        parsed = arika_scripts.parse(fixture())
        parsed['programs'][0]['entry_points'][0] = 1
        with self.assertRaises(ValueError):
            arika_scripts.rebuild(parsed)

    def test_reject_truncated_string(self):
        source = fixture()[:-8]
        with self.assertRaises(ValueError):
            arika_scripts.parse(source)


    def test_reference_registry_is_scoped_and_unknown_labels_stay_unknown(self):
        doc = arika_scripts.parse(fixture())
        evidence = arika_scripts.inspect_commands(doc)
        self.assertEqual(evidence['registry_declared_count'], 77)
        self.assertIn('script build not inferred', evidence['registry_scope'])
        command = evidence['commands'][0]
        self.assertEqual(command['command_id'], 68)
        self.assertEqual(command['label_status'], 'verified_reference_behavior')
        self.assertEqual(len(command['constructor_candidates']), 1)
        token = doc['programs'][0]['tokens'][1]
        token['command_id'] = 73
        command = arika_scripts.inspect_commands(doc)['commands'][0]
        self.assertIsNone(command['label'])
        self.assertEqual(command['label_status'], 'unknown')

    def test_reference_lookup_has_no_out_of_range_candidate(self):
        doc = arika_scripts.parse(fixture())
        doc['programs'][0]['tokens'][1]['command_id'] = 110
        self.assertEqual(arika_scripts.inspect_commands(doc)['commands'][0]['constructor_candidates'], [])

    def test_compound_symbol_spellings_and_lossless_rebuild(self):
        values = (0x213D, 0x3C3D, 0x3D3D, 0x3E3D, 0x12345678)
        code = b''.join(struct.pack('<BI', 4, value) for value in values)
        body = struct.pack('<7I', 0, 0, len(code), 0, 0, 0, 0) + code
        data = struct.pack('<II', 1, len(body)) + body
        doc = arika_scripts.parse(data)
        self.assertEqual([t['symbol'] for t in doc['programs'][0]['tokens']],
                         ['!=', '<=', '==', '>=', None])
        self.assertEqual(arika_scripts.rebuild(doc), data)
        listing = arika_scripts.disassemble(doc)['programs'][0]['instructions']
        self.assertIn("==", listing[2]['label'])
        self.assertIn("12345678", listing[4]['label'])
        self.assertIn("==", arika_scripts.structured_listing(doc)[0]['lines'][2])


if __name__ == '__main__':
    unittest.main()
