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
    def test_decompiled_variable_prefixes_and_members(self):
        def command(cid):
            return struct.pack('<BI', 2, cid)

        def var(tag, index):
            return struct.pack('<BI', 3, (tag << 16) | index)

        def symbol(value):
            return struct.pack('<BI', 4, ord(value))

        def literal(text):
            raw = text.encode('ascii')
            return struct.pack('<BI', 1, len(raw)) + raw + b'\0'

        def entry(cid, body=b''):
            return command(cid) + symbol(':') + body

        sections = [
            entry(6, command(0) + var(0, 1) + symbol(';') +
                  command(2) + var(1, 1) + symbol(';') +
                  command(4) + var(2, 1) + symbol(';')),
            entry(7, var(1, 1) + symbol('=') + literal('var_0_1') + symbol(';')),
            entry(8, var(0, 1) + symbol('=') + var(0, 1) + symbol('+') +
                  var(0, 11) + symbol(';') + var(8, 1) + symbol(';')),
            entry(9),
        ]
        code = b''.join(sections)
        offsets = [sum(map(len, sections[:i])) for i in range(4)]
        program = struct.pack('<7I', 0, 12, len(code), *offsets) + code
        source = struct.pack('<II', 1, len(program)) + program
        pseudo = arika_scripts.decompile(source)['programs'][0]
        self.assertEqual(pseudo['source_layout'], 'lifecycle_struct')
        rendered = '\n'.join(pseudo['lines'])
        for expected in ('real m_real_1;', 'string m_string_1;', 'type2 m_type2_1;',
                         'm_string_1 = "var_0_1";', 'm_real_1 += real_11;', 'var_8_1;'):
            self.assertIn(expected, rendered)
        diagnostic = '\n'.join(arika_scripts.decompile(
            source, diagnostics=True)['programs'][0]['lines'])
        self.assertIn('real real_1;', diagnostic)
        self.assertNotIn('m_real_1', diagnostic)
        self.assertEqual(arika_scripts.rebuild(arika_scripts.parse(source)), source)

    def test_decompiled_pre_entry_declarations(self):
        def token(kind, value):
            return struct.pack('<BI', kind, value)

        declarations = (token(2, 0) + token(3, 1) +
                        token(2, 2) + token(3, 0x10002) +
                        token(2, 4) + token(3, 0x20003))
        setup = token(3, 1) + token(4, 61) + token(0, 0x3f800000)
        update = token(3, 1) + token(4, 61) + token(3, 1) + token(4, 43) + token(0, 0x3f800000)
        sections = [token(2, cid) + token(4, 58) + body
                    for cid, body in zip(range(6, 10), (setup, b'', update, b''))]

        def bundle(preamble):
            code = preamble + b''.join(sections)
            offsets = [len(preamble) + sum(map(len, sections[:i])) for i in range(4)]
            program = struct.pack('<7I', 0, 3, len(code), *offsets) + code
            return struct.pack('<II', 1, len(program)) + program

        source = bundle(declarations)
        pseudo = arika_scripts.decompile(source)['programs'][0]
        self.assertEqual(pseudo['source_layout'], 'lifecycle_struct')
        lines = pseudo['lines']
        self.assertEqual(lines[2:5], ['    real m_real_1;', '    string m_string_2;',
                                      '    type2 m_type2_3;'])
        self.assertEqual(pseudo['line_offsets'][2:5], [[0, 5], [10, 15], [20, 25]])
        setup_line = lines.index('        m_real_1 = 1.0f;')
        self.assertEqual(pseudo['line_offsets'][setup_line], [40, 45, 50])
        self.assertIn('        m_real_1 += 1.0f;', lines)
        tokens = arika_scripts.parse(source)['programs'][0]['tokens']
        self.assertEqual(sorted(o for offsets in pseudo['line_offsets'] for o in offsets),
                         [t['offset'] for t in tokens])
        self.assertEqual(arika_scripts.rebuild(arika_scripts.parse(source)), source)
        for invalid in (declarations + setup, token(2, 0) + token(3, 0x10001),
                        declarations + token(2, 0) + token(3, 1),
                        declarations + token(2, 42)):
            with self.subTest(preamble=invalid.hex()):
                self.assertEqual(arika_scripts.decompile(bundle(invalid))['programs'][0]['source_layout'],
                                 'flat')

    def test_decompiled_command_boundaries_and_compound_terminators(self):
        def token(kind, value):
            return struct.pack('<BI', kind, value)

        v = token(3, 0)
        eq, plus, times, semi, left, right = (token(4, ord(c)) for c in '=+*;()')
        one = token(0, 0x3f800000)
        call = token(2, 40)
        bare = token(2, 10)
        body = (bare + v + eq + one + semi +
                v + eq + v + plus + one + semi +
                v + eq + v + plus + call + left + call + right + semi +
                v + eq + v + plus + call + left + right + times + one + semi)
        sections = [token(2, cid) + token(4, 58) + (body if cid == 8 else b'')
                    for cid in range(6, 10)]
        code = b''.join(sections)
        offsets = [sum(map(len, sections[:i])) for i in range(4)]
        program = struct.pack('<7I', 0, 1, len(code), *offsets) + code
        source = struct.pack('<II', 1, len(program)) + program
        pseudo = arika_scripts.decompile(source)['programs'][0]
        self.assertEqual(pseudo['source_layout'], 'lifecycle_struct')
        lines = pseudo['lines']
        self.assertIn('        command_10();', lines)
        self.assertIn('        real_0 = 1.0f;', lines)
        self.assertIn('        real_0 += 1.0f;', lines)
        self.assertIn('        real_0 += command_40(command_40());', lines)
        self.assertIn('        real_0 = real_0 + command_40() * 1.0f;', lines)
        tokens = arika_scripts.parse(source)['programs'][0]['tokens']
        self.assertEqual(sorted(o for offsets in pseudo['line_offsets'] for o in offsets),
                         [t['offset'] for t in tokens])
        self.assertEqual(arika_scripts.rebuild(arika_scripts.parse(source)), source)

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


    def test_literal_edit_safe_import_and_advanced_mode(self):
        source = fixture()
        doc = arika_scripts.parse(source)
        self.assertEqual(arika_scripts.validate_edited_script(source, doc), source)
        self.assertEqual(arika_scripts.apply_literal_edits(source, {(0, 0): 'xyz'}),
                         source.replace(b'abc\0', b'xyz\0'))
        doc['programs'][0]['tokens'][1]['extra_hex'] = '7a7a'
        with self.assertRaises(ValueError):
            arika_scripts.validate_edited_script(source, doc)
        self.assertIn(b'zz', arika_scripts.validate_edited_script(source, doc, allow_structural=True))

    def test_literal_edit_rejects_bad_strings_and_locations(self):
        source = fixture()
        for val in ('long', 'a\0b', '😀', 'ああ'):
            with self.subTest(val=val), self.assertRaises(ValueError):
                arika_scripts.apply_literal_edits(source, {(0, 0): val})
        for key in ((0, 9), (1, 0), (0, 1)):
            with self.assertRaises(ValueError):
                arika_scripts.apply_literal_edits(source, {key: 'xyz'})
        result = arika_scripts.apply_literal_edits(source, {(0, 0): 'あb'})
        self.assertIn('あb'.encode('cp932') + b'\0', result)

    def test_safe_import_disallows_header_trailer_and_type_changes(self):
        source = fixture()
        for field, value in (('reserved', 1), ('index', 2), ('file_offset', 9),
                             ('entry_points', [9, 0, 0, 0])):
            doc = arika_scripts.parse(source)
            doc['programs'][0][field] = value
            with self.assertRaises(ValueError):
                arika_scripts.validate_edited_script(source, doc, allow_structural=True)
        doc = arika_scripts.parse(source)
        doc['trailing_hex'] = '00'
        with self.assertRaises(ValueError):
            arika_scripts.validate_edited_script(source, doc, allow_structural=True)
        doc = arika_scripts.parse(source)
        doc['programs'][0]['tokens'][2]['type'] = 5
        with self.assertRaises(ValueError):
            arika_scripts.validate_edited_script(source, doc)
        arika_scripts.validate_edited_script(source, doc, allow_structural=True)

    def test_float_literal_bits_and_syntactic_context(self):
        code = b''.join(struct.pack('<BI', kind, value) for kind, value in
                        ((2, 12), (4, 40), (0, 0x3f800000), (4, 41)))
        body = struct.pack('<7I', 0, 0, len(code), 0, 0, 0, 0) + code
        source = struct.pack('<II', 1, len(body)) + body
        row, = arika_scripts.literal_entries(arika_scripts.parse(source), 0)
        self.assertEqual(row['argument'], {'command_id': 12, 'position': 1})
        self.assertEqual(row['offset'], 10)
        for value, bits in (('-0.0', 0x80000000), ('0x3F000000', 0x3f000000)):
            edited = arika_scripts.apply_literal_edits(source, {(0, 10): value})
            self.assertEqual(arika_scripts.parse(edited)['programs'][0]['tokens'][2]['payload'], bits)
        for value in ('inf', 'nan', '1e100', '0x7f800000', '0x12'):
            with self.assertRaises(ValueError):
                arika_scripts.apply_literal_edits(source, {(0, 10): value})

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

    def test_cross_build_reference_hint_is_not_verified_behavior(self):
        doc = arika_scripts.parse(fixture())
        digest = next(d for d in arika_scripts.REGISTRY_BUILDS
                      if d != arika_scripts.REFERENCE_SHA256)
        registry = {'elf_sha256': digest, 'commands': [
            {'command_id': 68, 'constructor': 0x1234}]}
        command = arika_scripts.inspect_commands(doc, registry)['commands'][0]
        self.assertIsNone(command['label'])
        self.assertEqual(command['label_status'], 'unknown')
        self.assertEqual(command['provisional_label'], 'set_face_and_hair_form')
        self.assertEqual(command['constructor_candidates'], ['0x00001234'])
        self.assertIn('not verified', command['provisional_scope'])
        registry['commands'].clear()
        command = arika_scripts.inspect_commands(doc, registry)['commands'][0]
        self.assertIsNone(command['provisional_label'])
        self.assertEqual(command['constructor_candidates'], [])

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


    def test_syntactic_argument_spans_and_nested_calls(self):
        def token(kind, value):
            return struct.pack('<BI', kind, value)
        def sym(value):
            return token(4, ord(value))
        code = (token(2, 43) + sym('(') + token(0, 0) + sym(',') +
                token(2, 25) + sym('(') + token(3, 1 << 16) + sym(')') + sym(')'))
        body = struct.pack('<7I', 0, 1, len(code), 0, 0, 0, 0) + code
        doc = arika_scripts.parse(struct.pack('<II', 1, len(body)) + body)
        syntax = arika_scripts.command_arguments(doc)
        outer = syntax[(0, 0)]
        self.assertEqual(outer['status'], 'parenthesized')
        self.assertEqual(len(outer['arguments']), 2)
        self.assertEqual(outer['arguments'][0]['shape'], 'float_literal')
        self.assertEqual(outer['arguments'][1]['shape'], 'expression')
        self.assertEqual(outer['arguments'][1]['start_offset'], 20)
        self.assertEqual(syntax[(0, 20)]['arguments'][0]['shape'], 'variable_type_1')
        self.assertEqual(arika_scripts.argument_signatures(doc), {'25': {'1': 1}, '43': {'2': 1}})

    def test_unclosed_and_mismatched_arguments(self):
        for close, expected in [(None, 'unclosed'), (125, 'mismatched')]:
            code = struct.pack('<BI', 2, 43) + struct.pack('<BI', 4, 40)
            if close is not None:
                code += struct.pack('<BI', 4, close)
            body = struct.pack('<7I', 0, 0, len(code), 0, 0, 0, 0) + code
            doc = arika_scripts.parse(struct.pack('<II', 1, len(body)) + body)
            self.assertEqual(arika_scripts.command_arguments(doc)[(0, 0)]['status'], expected)

    def test_registry_rejects_unknown_executable(self):
        with self.assertRaises(ValueError):
            arika_scripts.registry(b'not an executable')

    def test_registry_scans_constructor_calls_in_virtual_address_order(self):
        base = 0x100000
        allocator = 0x200000
        targets = [0x200100 + 4*i for i in range(77)]
        words = {}
        for i, target in enumerate(targets):
            words[base + i*8] = (3 << 26) | (allocator >> 2)
            words[base + i*8 + 4] = (3 << 26) | (target >> 2)
            words[target] = 0
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[address])
        result = arika_scripts._registration_commands(Reader(), base, base+77*8, allocator)
        self.assertEqual([c['constructor'] for c in result], targets)
        self.assertEqual(result[-1]['command_id'], 76)
        with self.assertRaises(ValueError):
            arika_scripts._registration_commands(Reader(), base, base+76*8, allocator)


    def test_method_table_signed_low_and_slot_validation(self):
        # Synthetic table: LUI + signed ADDIU yields a lower address.
        address, table = 0x100000, 0x208000
        constructor = [0] * 9
        constructor[5] = 0x3c030021
        constructor[7] = 0x24638000
        constructor[8] = 0xae030000
        targets = [0x101000 + i*4 for i in range(4)]
        chunks = {address: struct.pack('<9I', *constructor),
                  table: struct.pack('<8I', 0, 0, *targets, 0, 0)}
        chunks.update({target: bytes(4) for target in targets})
        class Reader:
            def read(self, address, size):
                return chunks[address][:size]
        evidence = arika_scripts._constructor_method_table(Reader(), address)
        self.assertEqual(evidence['table_address'], table)
        self.assertEqual(evidence['handler_candidate'], targets[2])
        self.assertEqual([m['slot_offset'] for m in evidence['methods']], [8, 12, 16, 20])
        chunks[table] = struct.pack('<8I', 1, 0, *targets, 0, 0)
        with self.assertRaises(ValueError):
            arika_scripts._constructor_method_table(Reader(), address)

    def test_symbol_check_scan_stops_at_branch(self):
        base, helper = 0x100000, 0x200000
        jal = (3 << 26) | (helper >> 2)
        words = [jal, 0x24050028, 0x10000001, 0, jal, 0x24050029]
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[(address-base)//4])
        checks = arika_scripts._entry_symbol_checks(Reader(), base, helper)
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]['symbol'], '(')
        self.assertEqual(checks[0]['transfer'], 'call')

    def test_symbol_check_scan_tail_jump_and_nonliteral_delay(self):
        base, helper = 0x100000, 0x200000
        jal = (3 << 26) | (helper >> 2)
        jump = (2 << 26) | (helper >> 2)
        words = [jal, 0, jump, 0x2405003a]
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[(address-base)//4])
        checks = arika_scripts._entry_symbol_checks(Reader(), base, helper)
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]['symbol'], ':')
        self.assertEqual(checks[0]['transfer'], 'tail_jump')

    def test_handler_registry_rejects_unknown_executable(self):
        with self.assertRaises(ValueError):
            arika_scripts.handler_registry(b'unknown ELF')


    def test_entry_operand_calls_preserve_order_and_stop_at_branch(self):
        base, first, second, unrelated = 0x100000, 0x200000, 0x200100, 0x200200
        def jal(target):
            return (3 << 26) | (target >> 2)
        words = [jal(first), 0, jal(unrelated), 0, jal(second), 0,
                 0x10000001, 0, jal(first), 0]
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[(address-base)//4])
        catalog = {first: {'kind': 'float_output'}, second: {'kind': 'reference_output'}}
        calls = arika_scripts._entry_operand_calls(Reader(), base, catalog)
        self.assertEqual([c['kind'] for c in calls], ['float_output', 'reference_output'])
        self.assertEqual([c['call_address'] for c in calls], [base, base+16])

    def test_method_operand_evidence_and_slot_comparison(self):
        base, helper = 0x100000, 0x200000
        jal = (3 << 26) | (helper >> 2)
        words = [jal, 0, 0x03e00008, 0]
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[(address-base)//4])
        catalog = {helper: {'kind': 'float_output'}}
        evidence = arika_scripts._method_operand_evidence(Reader(), base, 0x300000, catalog)
        self.assertEqual([c['kind'] for c in evidence['entry_operand_calls']], ['float_output'])
        self.assertEqual(len(evidence['reachable_direct_calls']), 1)
        self.assertIsNone(arika_scripts._method_operand_evidence(
            Reader(), base, None, {})['entry_operand_calls'])
        primary = {'entry_symbol_checks': [], 'entry_operand_calls': []}
        command = {'command_id': 0, 'native_evidence': {
            **primary, 'method_evidence': [{'slot_offset': 12, 'address': base, **evidence}]}}
        left = {'elf_sha256': 'left', 'commands': [command]}
        right = {'elf_sha256': 'right', 'commands': [command]}
        report = arika_scripts.compare_handler_evidence(left, right, slot_offset=12)
        self.assertEqual(report['slot_offset'], 12)
        self.assertEqual(report['counts'], {'matching_observed_sequence': 1})
        self.assertEqual(arika_scripts.compare_handler_evidence(left, right)['counts'],
                         {'no_entry_evidence': 1})
        self.assertEqual(arika_scripts.compare_handler_evidence(left, right, slot_offset=8)['counts'],
                         {'unavailable': 1})
        with self.assertRaises(ValueError):
            arika_scripts.compare_handler_evidence(left, right, slot_offset=4)

        fixture_registry = {'elf_sha256': arika_scripts.REFERENCE_SHA256,
                            'commands': [{**command, 'command_id': 68, 'constructor': base}]}
        profile = arika_scripts.command_usage_profile(
            [arika_scripts.parse(fixture())], fixture_registry)['commands'][0]
        self.assertEqual(profile['signature_evidence']['method_reader_evidence'], [
            {'slot_offset': 12, 'linear_reader_sequence': ['float_output'],
             'reachable_reader_counts': {'float_output': 1}}])

    def test_entry_transfers_skip_call_delay_slot(self):
        base, helper = 0x100000, 0x200000
        jal = (3 << 26) | (helper >> 2)
        # A transfer encoding in the synthetic delay word must not be scanned.
        words = [jal, jal, 0x03e00008, 0]
        class Reader:
            def read(self, address, size):
                return struct.pack('<I', words[(address-base)//4])
        calls = list(arika_scripts._entry_transfers(Reader(), base))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], base)

    def test_operand_catalog_has_five_distinct_anchored_helpers(self):
        for digest in arika_scripts.REGISTRY_BUILDS:
            catalog = arika_scripts._operand_helper_catalog(digest)
            self.assertEqual(len(catalog), 5)
            self.assertEqual(len({v['kind'] for v in catalog.values()}), 5)
            self.assertTrue(all(addr % 4 == 0 for addr in catalog))


    def test_arcade_rom_zip_reader_validates_member_and_digest(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import zipfile
        elf = b'\x7fELF' + bytes(32)
        offset = 128
        rom = bytes(offset) + elf + bytes(8*1024*1024-offset-len(elf))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'test.zip'
            with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(arika_scripts._ARCADE_ROM_MEMBER, rom)
            with patch.object(arika_scripts, '_ARCADE_ROM_SHA256', hashlib.sha256(rom).hexdigest()), \
                 patch.object(arika_scripts, 'ARCADE_ELF_SHA256', hashlib.sha256(elf).hexdigest()), \
                 patch.object(arika_scripts, '_ARCADE_ELF_OFFSET', offset), \
                 patch.object(arika_scripts, '_ARCADE_ELF_LENGTH', len(elf)):
                self.assertEqual(arika_scripts.read_registry_source(path), elf)
            with self.assertRaises(ValueError):
                arika_scripts.read_registry_source(path)

    def test_arcade_registry_count_and_helper_evidence(self):
        self.assertEqual(arika_scripts._registry_count(arika_scripts.ARCADE_ELF_SHA256), 75)
        self.assertEqual(len(arika_scripts._operand_helper_catalog(arika_scripts.ARCADE_ELF_SHA256)), 5)
        self.assertIn(arika_scripts.ARCADE_ELF_SHA256, arika_scripts._SYMBOL_CHECK_BUILD)

    def test_registry_source_rejects_unrelated_zip(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import zipfile
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'test.zip'
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('unrelated.bin', bytes(64))
            with self.assertRaises(ValueError):
                arika_scripts.read_registry_source(path)


    def test_compare_handler_evidence_distinguishes_no_evidence_and_mismatch(self):
        def command(cid, sequence=None, unavailable=False, base=0):
            if unavailable:
                return {'command_id': cid, 'native_evidence': None}
            symbols = []
            operands = []
            for index, (kind, value, transfer) in enumerate(sequence or []):
                target = symbols if kind == 'symbol' else operands
                target.append({'call_address': base + 4*index,
                               'symbol_value' if kind == 'symbol' else 'kind': value,
                               'transfer': transfer})
            return {'command_id': cid, 'native_evidence': {
                'entry_symbol_checks': symbols, 'entry_operand_calls': operands}}
        sequence = [('symbol', 40, 'call'), ('operand', 'float_output', 'call')]
        left = {'elf_sha256': 'left', 'commands': [
            command(0, sequence), command(1), command(2, sequence),
            command(3, unavailable=True), command(4)]}
        right = {'elf_sha256': 'right', 'commands': [
            command(0, sequence, base=100), command(1), command(2, list(reversed(sequence))),
            command(3), command(5)]}
        report = arika_scripts.compare_handler_evidence(left, right)
        self.assertEqual(report['counts'], {
            'matching_observed_sequence': 1, 'no_entry_evidence': 1,
            'different_observed_sequence': 1, 'unavailable': 1,
            'left_only': 1, 'right_only': 1})
        self.assertEqual(report['commands'][0]['left_sequence'],
                         report['commands'][0]['right_sequence'])



class RelocationTests(unittest.TestCase):
    @staticmethod
    def source(cid=12, targets=(22, 27), unknown=False):
        code = (struct.pack('<BI2I', 2, (8 << 16) | cid, *targets) +
                struct.pack('<BI', 1, 3) + b'abc\0' +
                struct.pack('<BI', 2, 1) + struct.pack('<BI', 2, 2))
        if unknown:
            code += struct.pack('<BI', 5, 0)
        body = struct.pack('<7I', 0, 0, len(code), 0, 13, 22, len(code)) + code
        return struct.pack('<III', 2, len(body), len(body)) + body + body + b'tail'

    def test_forward_reference_expansion_and_contraction(self):
        for cid in (12, 13, 14):
            for value in ('', 'abcdef', '日本語'):
                with self.subTest(cid=cid, value=value):
                    source = self.source(cid)
                    result = arika_scripts.apply_relocated_string_edits(
                        source, {(0, 13): value}, allow_forward_references=True)
                    before, after = map(arika_scripts.parse, (source, result))
                    p, q = after['programs']
                    delta = len(value.encode('cp932')) - 3
                    self.assertEqual(p['entry_points'], [0, 13, 22+delta, 32+delta])
                    self.assertEqual(struct.unpack('<2I', bytes.fromhex(p['tokens'][0]['extra_hex'])),
                                     (22+delta, 27+delta))
                    self.assertEqual(p['tokens'][1]['text'], value)
                    self.assertEqual(q['file_offset'], before['programs'][1]['file_offset']+delta)
                    self.assertEqual(q['tokens'], before['programs'][1]['tokens'])
                    self.assertEqual(after['trailing_hex'], b'tail'.hex())
                    self.assertEqual(arika_scripts.rebuild(after), result)

    def test_relocated_json_matches_literal_api(self):
        source = self.source()
        edited = arika_scripts.parse(source)
        token = edited['programs'][0]['tokens'][1]
        token['string_bytes_hex'] = ('日本語'.encode('cp932') + bytes(1)).hex()
        expected = arika_scripts.apply_relocated_string_edits(
            source, {(0, 13): '日本語'}, allow_forward_references=True)
        self.assertEqual(arika_scripts.validate_relocated_json(
            source, edited, allow_forward_references=True), expected)
        with self.assertRaises(ValueError):
            arika_scripts.validate_relocated_json(source, edited)

    def test_relocated_json_rejects_metadata_and_command_changes(self):
        source = self.source()
        for field, value in (('source_sha256', 'wrong'), ('trailing_hex', '00')):
            edited = arika_scripts.parse(source)
            edited[field] = value
            with self.assertRaises(ValueError):
                arika_scripts.validate_relocated_json(source, edited)
        for field, value in (('offset', 1), ('extra_hex', '00'), ('payload', 0)):
            edited = arika_scripts.parse(source)
            edited['programs'][0]['tokens'][0][field] = value
            with self.assertRaises(ValueError):
                arika_scripts.validate_relocated_json(source, edited,
                                                     allow_forward_references=True)

    def test_relocation_rejects_unverified_layouts(self):
        for source in (self.source(15), self.source(targets=(0, 27)),
                       self.source(targets=(23, 27)), self.source(unknown=True)):
            with self.assertRaises(ValueError):
                arika_scripts.apply_relocated_string_edits(
                    source, {(0, 13): 'longer'}, allow_forward_references=True)
        with self.assertRaises(ValueError):
            arika_scripts.apply_relocated_string_edits(self.source(), {(0, 13): ''})

    def test_noop_and_same_extent_preserve_opaque_data(self):
        source = self.source(15)
        self.assertEqual(arika_scripts.apply_relocated_string_edits(source, {}), source)
        self.assertEqual(arika_scripts.apply_relocated_string_edits(source, {(0, 13): 'xyz'}),
                         source.replace(b'abc\0', b'xyz\0', 1))


class ReachableTransferTests(unittest.TestCase):
    class Reader:
        def __init__(self, words):
            self.data = struct.pack('<' + 'I' * len(words), *words)

        def read(self, address, size):
            offset = address - 0x1000
            if offset < 0 or offset + size > len(self.data):
                raise ValueError('outside fixture')
            return self.data[offset:offset + size]

    def test_conditional_paths_and_delay_slots(self):
        # Branch to +24 or fall through to +8; both paths return.
        reader = self.Reader([0x10800005, 0x0c000999,
                              0x0c000800, 0x24050028,
                              0x03e00008, 0,
                              0x0c000900, 0x24050029,
                              0x03e00008, 0])
        self.assertEqual(arika_scripts._reachable_transfers(reader, 0x1000, 10),
                         [(0x1008, 0x2000, 0x24050028, 'call'),
                          (0x1018, 0x2400, 0x24050029, 'call')])

    def test_backward_branch_terminates_and_deduplicates(self):
        reader = self.Reader([0x0c000800, 0, 0x1480fffd, 0,
                              0x03e00008, 0])
        self.assertEqual(arika_scripts._reachable_transfers(reader, 0x1000, 6),
                         [(0x1000, 0x2000, 0, 'call')])

    def test_external_jump_and_indirect_return_stop(self):
        reader = self.Reader([0x08000800, 0, 0x0c000900, 0])
        self.assertEqual(arika_scripts._reachable_transfers(reader, 0x1000, 4),
                         [(0x1000, 0x2000, 0, 'jump')])
        reader = self.Reader([0x03e00008, 0, 0x0c000900, 0])
        self.assertEqual(arika_scripts._reachable_transfers(reader, 0x1000, 4), [])


class SourceCompilerTests(unittest.TestCase):
    def test_guarded_source_rejects_invalid_raw_literals_and_opaque_entries(self):
        original = fixture()
        source = arika_scripts.export_source(original)
        for replacement in ('token 1 00000003 61628100',
                            'token 1 00000003 61006200'):
            edited = source.replace('token 1 00000003 61626300', replacement)
            self.assertNotEqual(edited, source)
            with self.assertRaises(ValueError):
                arika_scripts.compile_source_edit(original, edited)
        lines = source.splitlines()
        header = lines[1].split()
        header[3] = '9'
        lines[1] = ' '.join(header)
        with self.assertRaisesRegex(ValueError, 'entry point change'):
            arika_scripts.compile_source_edit(original, '\n'.join(lines))

    def test_guarded_source_preserves_existing_nonfinite_float(self):
        code = struct.pack('<BI', 0, 0x7fc01234)
        body = struct.pack('<7I', 0, 0, len(code), 0, 0, 0, 0) + code
        original = struct.pack('<II', 1, len(body)) + body
        source = arika_scripts.export_source(original, readable=True)
        self.assertEqual(arika_scripts.compile_source_edit(original, source), original)
        with self.assertRaisesRegex(ValueError, 'edited float must be finite'):
            arika_scripts.compile_source_edit(original, source.replace('7fc01234', '7f800000'))

    def test_guarded_source_forward_string_relocation(self):
        code = (struct.pack('<BIII', 2, (8 << 16) | 12, 20, 20) +
                struct.pack('<BI', 1, 1) + b'a\0' +
                struct.pack('<BI', 2, 10))
        body = struct.pack('<7I', 0, 0, len(code), 0, 20, 20, len(code)) + code
        original = struct.pack('<II', 1, len(body)) + body
        source = arika_scripts.export_source(original, readable=True,
                                             symbolic_entries=True, symbolic_branches=True)
        edited = source.replace('string "a"', 'string "long"')
        self.assertNotEqual(source, edited)
        expected = arika_scripts.apply_relocated_string_edits(
            original, {(0, 13): 'long'}, allow_forward_references=True)
        self.assertEqual(arika_scripts.compile_source_edit(
            original, edited, allow_forward_references=True), expected)
        with self.assertRaises(ValueError):
            arika_scripts.compile_source_edit(original, edited)

    def test_source_diagnostic_line_numbers(self):
        cases = [
            ('\nvariable 65536 0', 4, 'variable operand out of range'),
            ('float nan', 3, 'float must be finite'),
            ('float 1e100', 3, ''),
            ('token 2 0008000c ff', 3, 'token payload length mismatch'),
            ('label target\n\nlabel target', 5, 'duplicate label'),
            ('branch 15 @target @target', 3, 'unsupported symbolic branch'),
            ('branch 12 @missing @missing', 4, 'undefined branch label'),
            ('label target\ncommand 10\nbranch 12 @target @target', 6,
             'forward command boundary'),
            ('unknown', 3, 'unknown source directive'),
        ]
        for instructions, line, message in cases:
            source = 'SPT1\nprogram 0 0 0 0 0 0\n' + instructions + '\nend\ntrailer -\n'
            with self.subTest(instructions=instructions):
                with self.assertRaises(ValueError) as caught:
                    arika_scripts.compile_source(source, allow_forward_references=True)
                self.assertTrue(str(caught.exception).startswith('line %d:' % line))
                self.assertIn(message, str(caught.exception))

    def test_source_cli_roundtrip_and_guarded_import(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, source, compiled, edited = [
                root / name for name in ('input.spt', 'source.txt', 'compiled.spt', 'edited.spt')]
            original.write_bytes(fixture())

            def run(*args):
                with patch('sys.argv', ['scripts', *map(str, args)]):
                    return arika_scripts.main()

            self.assertEqual(run('export-source', original, source,
                                 '--readable', '--symbolic-entries'), 0)
            self.assertEqual(run('compile-source', source, compiled), 0)
            self.assertEqual(compiled.read_bytes(), fixture())
            source.write_text(source.read_text(encoding='utf-8').replace(
                'string "abc"', 'string "xyz"'), encoding='utf-8')
            self.assertEqual(run('import-source', original, source, edited), 0)
            self.assertEqual(edited.read_bytes(), fixture().replace(b'abc\0', b'xyz\0'))
            self.assertEqual(run('import-source', original, source, original), 1)
            self.assertEqual(original.read_bytes(), fixture())

    def test_readable_source_exact_roundtrip(self):
        code = b''.join(struct.pack('<BI', 0, bits) for bits in
                        (0x80000000, 1, 0x7f7fffff, 0x7fc01234, 0x7f800000))
        code += (struct.pack('<BI', 1, 2) + 'あ'.encode('cp932') + b'\0' +
                 struct.pack('<BI', 1, 1) + b'\x81\0' +
                 struct.pack('<BI', 3, 0x10002) +
                 struct.pack('<BI', 4, 0x3d3d) +
                 struct.pack('<BI', 4, 0xdeadbeef) +
                 struct.pack('<BI', 2, 39) +
                 struct.pack('<BI', 5, 0xdeadbeef))
        body = struct.pack('<7I', 0, 0, len(code), 0, 0, 0, len(code)) + code
        original = struct.pack('<II', 1, len(body)) + body
        source = arika_scripts.export_source(original, readable=True, symbolic_entries=True)
        for line in ('float -0.0', 'string "\\u3042"', 'token 0 7fc01234 -',
                     'token 1 00000001 8100', 'variable 2 1', 'symbol "=="',
                     'command 39', 'token 5 deadbeef -'):
            self.assertIn(line, source)
        self.assertEqual(arika_scripts.compile_source(source), original)

    def test_readable_invalid_operands(self):
        for instruction in ('float nan', 'string 123', 'string "\\u0000"',
                            'variable 65536 0', 'variable 0 -1',
                            'symbol "unknown"', 'command 65536'):
            source = 'SPT1\nprogram 0 0 0 0 0 0\n' + instruction + '\nend\ntrailer -\n'
            with self.subTest(instruction=instruction), self.assertRaises(ValueError):
                arika_scripts.compile_source(source)

    def test_guarded_source_literal_edit(self):
        original = fixture()
        source = arika_scripts.export_source(original)
        self.assertEqual(arika_scripts.compile_source_edit(original, source), original)
        self.assertEqual(arika_scripts.compile_source_edit(
            original, source.replace('61626300', '78797a00')),
            original.replace(b'abc\0', b'xyz\0'))

    def test_guarded_source_rejects_opaque_changes(self):
        original = fixture()
        source = arika_scripts.export_source(original, symbolic_entries=True)
        for edited in (
            source.replace('7879', '7a7a'),
            source.replace('token 1 00000003 61626300',
                           'token 1 00000004 6162636400'),
            source.replace('program 0 5 ', 'program 1 5 '),
            source.replace('trailer 7461696c', 'trailer -'),
        ):
            self.assertNotEqual(edited, source)
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                arika_scripts.compile_source_edit(original, edited)

    def test_guarded_source_allows_nonopaque_insertion(self):
        source = ('SPT1\nprogram 0 0 @start @finish @finish @finish\n'
                  'label start\ntoken 2 00000006 -\n'
                  'label finish\nend\ntrailer -\n')
        original = arika_scripts.compile_source(source)
        edited = source.replace('label finish', 'token 0 3f800000 -\nlabel finish')
        result = arika_scripts.compile_source_edit(original, edited)
        p, = arika_scripts.parse(result)['programs']
        self.assertEqual(p['entry_points'], [0, 10, 10, 10])
        self.assertEqual(len(p['tokens']), 2)

    def test_symbolic_branch_roundtrip_and_relocation(self):
        code = (struct.pack('<BIII', 2, 0x8000c, 18, 18) +
                struct.pack('<BI', 0, 0x3f800000) +
                struct.pack('<BI', 2, 10))
        body = struct.pack('<7I', 0, 0, len(code), 0, 18, 18, 18) + code
        original = struct.pack('<II', 1, len(body)) + body
        source = arika_scripts.export_source(
            original, symbolic_entries=True, symbolic_branches=True)
        self.assertIn('branch 12 @L00000012 @L00000012', source)
        with self.assertRaises(ValueError):
            arika_scripts.compile_source(source)
        self.assertEqual(arika_scripts.compile_source(
            source, allow_forward_references=True), original)
        edited = source.replace('label L00000012',
                                'token 0 00000000 -\nlabel L00000012')
        p, = arika_scripts.parse(arika_scripts.compile_source(
            edited, allow_forward_references=True))['programs']
        self.assertEqual(p['entry_points'], [0, 23, 23, 23])
        self.assertEqual(bytes.fromhex(p['tokens'][0]['extra_hex']),
                         struct.pack('<2I', 23, 23))

    def test_invalid_branch_labels(self):
        source = ('SPT1\nprogram 0 0 @start @start @start @start\n'
                  'label start\nbranch 12 @target @target\n'
                  'label target\ntoken 2 0000000a -\nend\ntrailer -\n')
        for edited in (source.replace('@target', '@missing'),
                       source.replace('@target', '@start'),
                       source.replace('token 2 0000000a', 'token 0 0000000a'),
                       source.replace('branch 12', 'branch 15')):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                arika_scripts.compile_source(edited, allow_forward_references=True)

    def test_symbolic_entry_roundtrip(self):
        original = fixture()
        source = arika_scripts.export_source(original, symbolic_entries=True)
        self.assertIn('label L00000000', source)
        self.assertEqual(arika_scripts.compile_source(source), original)

    def test_symbolic_entry_relocation(self):
        source = arika_scripts.export_source(fixture(), symbolic_entries=True)
        source = source.replace('token 1 00000003 61626300',
                                'token 1 00000004 6162636400')
        program, = arika_scripts.parse(arika_scripts.compile_source(source))['programs']
        self.assertEqual(program['entry_points'], [0] + [program['bytecode_size']] * 3)
        self.assertEqual(program['tokens'][0]['text'], 'abcd')

    def test_invalid_symbolic_labels(self):
        source = arika_scripts.export_source(fixture(), symbolic_entries=True)
        for edited in (source.replace('@L00000000', '@missing'),
                       source.replace('label L00000000', 'label L00000000\nlabel L00000000')):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                arika_scripts.compile_source(edited)

    def test_fixture_roundtrip(self):
        original = fixture()
        self.assertEqual(arika_scripts.compile_source(
            arika_scripts.export_source(original)), original)

    def test_all_token_types_multiple_programs(self):
        code = (struct.pack('<BI', 0, 0x7fc01234) +
                struct.pack('<BI', 0, 0x80000000) +
                struct.pack('<BI', 1, 2) + 'あ'.encode('cp932') + b'\0' +
                struct.pack('<BI', 2, (8 << 16) | 12) + bytes(range(8)) +
                struct.pack('<BI', 3, 0x10002) +
                struct.pack('<BI', 4, 0x3d3d) +
                struct.pack('<BI', 5, 0xdeadbeef))
        body = struct.pack('<7I', 7, 3, len(code), 0, 5, 10, len(code)) + code
        original = struct.pack('<III', 2, len(body), len(body)) + body * 2 + b'\xff'
        self.assertEqual(arika_scripts.compile_source(
            arika_scripts.export_source(original)), original)

    def test_same_extent_edit(self):
        source = arika_scripts.export_source(fixture())
        edited = source.replace('61626300', '78797a00')
        self.assertEqual(arika_scripts.compile_source(edited),
                         fixture().replace(b'abc\0', b'xyz\0'))

    def test_invalid_source(self):
        source = arika_scripts.export_source(fixture())
        for edited in (
            source.replace('SPT1', 'SPT2'),
            source.replace('61626300', '616263'),
            source.replace('61626300', '616263ff'),
            source.replace('token 3 ', 'token 6 '),
            source.replace('end\n', ''),
            source + 'end\n',
            source.replace('program 0 5 0 ', 'program 0 5 1 '),
            source.replace('token 4 ', 'unknown 4 '),
        ):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                arika_scripts.compile_source(edited)


if __name__ == '__main__':
    unittest.main()
