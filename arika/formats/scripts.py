#!/usr/bin/env python3
"""Decode Super Dragon Ball Z SPT program bundles without inventing event timing."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path
import struct
import sys
import zipfile
from arika.formats.models import require
from arika.formats.importing import write_output
from arika.motion.actions import c_elf_reader, REFERENCE_SHA256


def symbol_spelling(value):
    """Display observed ASCII spellings without assigning operator semantics."""
    if 32 <= value < 127:
        return chr(value)
    return {0x213D: '!=', 0x3C3D: '<=', 0x3D3D: '==', 0x3E3D: '>='}.get(value)


def parse(data):
    require(len(data)>=4,'truncated SPT bundle')
    count,=struct.unpack_from('<I',data)
    require(0<count<=1024 and 4+count*4<=len(data),'invalid SPT program directory')
    sizes=struct.unpack_from('<'+'I'*count,data,4)
    at=4+count*4;programs=[]
    for index,size in enumerate(sizes):
        require(size>=28 and at+size<=len(data),'invalid SPT program extent')
        reserved,variables,length,*entries=struct.unpack_from('<7I',data,at)
        require(size==28+length,'SPT bytecode size mismatch')
        start=at+28;end=at+size;cursor=start;tokens=[]
        while cursor<end:
            require(cursor+5<=end,'truncated SPT token')
            offset=cursor-start;kind,value=struct.unpack_from('<BI',data,cursor);cursor+=5
            require(kind<6,'unsupported SPT token type')
            token=dict(offset=offset,type=kind,payload=value)
            if kind==0:
                token['float_bits_hex']='%08x'%value
            elif kind==1:
                require(cursor+value+1<=end,'truncated SPT string')
                raw=data[cursor:cursor+value+1];cursor+=value+1
                require(raw[-1]==0,'unterminated SPT string')
                token['string_bytes_hex']=raw.hex()
                token['text']=raw[:-1].decode('cp932',errors='replace')
            elif kind==2:
                length_extra=value>>16
                require(cursor+length_extra<=end,'truncated SPT command data')
                token.update(command_id=value&65535,extra_hex=data[cursor:cursor+length_extra].hex())
                cursor+=length_extra
            elif kind==3:
                token.update(variable_index=value&65535,variable_type=value>>16)
            elif kind==4:
                token['symbol']=symbol_spelling(value)
            token['byte_length']=cursor-start-offset
            tokens.append(token)
        boundaries={t['offset'] for t in tokens}|{size-28}
        require(all(e in boundaries for e in entries),'SPT entry point is not a token boundary')
        programs.append(dict(index=index,file_offset=at,size=size,reserved=reserved,variable_count=variables,
                             bytecode_size=size-28,entry_points=entries,tokens=tokens))
        at=end
    return dict(format='ARIKA_SPT',source_sha256=hashlib.sha256(data).hexdigest(),programs=programs,
                trailing_hex=data[at:].hex())


# Variable tag spellings are supported by declaration-token pairs in the
# supplied scripts. Tag 2 still has no verified source-level type.
_VARIABLE_PREFIXES = {0: 'real', 1: 'string', 2: 'type2'}
PSEUDO_VARIABLE_PATTERN = r'\b(?:m_)?(?:real_\d+|string_\d+|type2_\d+|var_\d+_\d+)\b'
_PSEUDO_VARIABLE_LEXER = re.compile(
    r'"(?:\\.|[^"\\])*"|//.*|/\*.*?\*/|(?P<variable>\bvar_(?P<tag>\d+)_(?P<index>\d+)\b)')


def _display_variable_names(line, members):
    """Rename generated identifiers, never literal/comment contents."""
    def rename(match):
        name = match.group('variable')
        if name is None:
            return match.group()
        prefix = _VARIABLE_PREFIXES.get(int(match.group('tag')))
        spelling = prefix + '_' + match.group('index') if prefix else name
        return ('m_' if name in members else '') + spelling

    return _PSEUDO_VARIABLE_LEXER.sub(rename, line)


def decompile(data, command_names=None, *, diagnostics=False):
    """Decompile an SPT bundle into human-readable pseudocode.

    Returns a dict with 'programs' (list of dicts with 'index' and 'lines')
    and 'format' fields.
    """
    doc = parse(data)
    result = {'format': 'ARIKA_SPT_PSEUDO', 'programs': []}

    # Only explicit caller-supplied names are used in this heuristic view.
    # The reference ELF registry is not proof of a script's originating build.
    CMD_NAMES = dict(command_names or {})

    def sym_char(v):
        return symbol_spelling(v) or '0x%08X' % v

    def float_str(bits):
        f = struct.unpack('<f', struct.pack('<I', bits & 0xFFFFFFFF))[0]
        if math.isnan(f) or math.isinf(f):
            return '0x%08X' % bits
        # Nine significant digits suffice for float32 round-trip.
        spelling = format(f, '.9g')
        for precision in range(1, 10):
            candidate = format(f, '.%dg' % precision)
            if struct.pack('<f', float(candidate)) == struct.pack('<I', bits):
                spelling = candidate
                break
        if f.is_integer() and abs(f) < 1e9:
            spelling = format(f, '.1f')
        mantissa, sep, exponent = spelling.partition('e')
        if '.' not in mantissa:
            mantissa += '.0'
        return mantissa + (sep + exponent if sep else '') + 'f'

    def var_str(idx, vtype):
        return 'var_%d_%d' % (vtype, idx)

    def cmd_name(cid):
        return CMD_NAMES.get(cid, 'command_%d' % cid)

    def render_token(token):
        kind, value = token['type'], token['payload']
        if kind == 0:
            return float_str(value)
        if kind == 1:
            return json.dumps(token['text'], ensure_ascii=False)
        if kind == 2:
            name = cmd_name(token['command_id'])
            extra = token['extra_hex']
            return name + (' /* extra: ' + extra + ' */' if extra else '')
        if kind == 3:
            return var_str(token['variable_index'], token['variable_type'])
        if kind == 4:
            return sym_char(value)
        return 'unknown5(0x%08X)' % value

    for prog in doc['programs']:
        lines, pending, annotations = [], [], []
        line_offsets = {}
        pending_offsets = []
        indent = 4
        lines.extend(['void program_%d()' % prog['index'], '{'])

        def flush(before_block=False):
            if pending:
                # An explicit semicolon is a terminator, not part of the
                # operand. Keep it and its original bytecode mapping.
                expression = pending[:-1] if pending[-1] == ';' else pending[:]
                terminator = pending[len(expression):]
                if (len(expression) >= 5 and expression[0].startswith('var_')
                        and expression[1] == '=' and expression[0] == expression[2]
                        and expression[3] in ('+', '-', '*', '/', '%', '&', '|', '^')):
                    operand = expression[4:]
                    complete = False
                    if len(operand) == 1:
                        complete = (
                            re.fullmatch(r'var_\d+_\d+', operand[0]) is not None or
                            re.fullmatch(r'-?\d+(?:\.\d+)(?:e[+-]?\d+)?f', operand[0]) is not None or
                            (expression[3] in ('+', '-', '*', '/') and
                             operand[0].endswith('()') and operand[0][:-2].isidentifier()))
                    elif (expression[3] in ('+', '-', '*', '/') and
                          operand[0].isidentifier() and operand[1] == '('):
                        call_depth = 0
                        for i in range(1, len(operand)):
                            if operand[i] == '(':
                                call_depth += 1
                            elif operand[i] == ')':
                                call_depth -= 1
                                if call_depth == 0:
                                    complete = i == len(operand) - 1
                                    break
                    # Never fold a trailing binary expression, which might
                    # change operator precedence.
                    if complete:
                        pending[:] = [expression[0], expression[3] + '='] + operand + terminator
                if diagnostics:
                    for annotation in annotations:
                        lines.append(' ' * indent + '// ' + annotation)
                annotations.clear()
                # Join punctuation without altering quoted literal contents.
                rendered = ''
                previous = None
                unary = False
                for part in pending:
                    if rendered and not unary and part not in (')', ']', ',', ';') and previous not in ('(', '[') and not (
                            part == '(' and previous and previous.isidentifier() and previous not in ('if', 'while', 'switch', 'for')):
                        rendered += ' '
                    rendered += part
                    unary = part in ('-', '+', '!', '~') and (
                        previous is None or previous in (
                            '(', '[', ',', '=', '+=', '-=', '*=', '/=', '%=', '+', '-', '*', '/', '%',
                            '<', '>', '<=', '>=', '==', '!=', '&', '|', '^'))
                    previous = part
                if not before_block and not rendered.endswith(';'):
                    rendered += ';'
                line_offsets[len(lines)] = list(pending_offsets)
                lines.append(' ' * indent + rendered)
                pending.clear()
                pending_offsets.clear()

        depth = 0
        entry_labels = {}
        for entry, offset in enumerate(prog['entry_points']):
            entry_labels.setdefault(offset, []).append(entry)
        tokens = prog['tokens']
        # Branch payloads are opaque unless their targets agree with the
        # observed forward command-boundary pattern.
        branch_tokens = {t['offset']: t for t in tokens if t['type'] == 2}
        control_flow_warnings = []
        for t in branch_tokens.values():
            cid = t['command_id']
            if cid not in (12, 13, 14):
                continue
            raw = bytes.fromhex(t['extra_hex'])
            valid = len(raw) == 8
            if valid:
                first, last = struct.unpack('<II', raw)
                valid = (t['offset'] < first <= last and
                         branch_tokens.get(first, {}).get('command_id') in
                         ((15,) if cid == 13 else (13, 14, 15)) and
                         branch_tokens.get(last, {}).get('command_id') == 15)
            if not valid:
                control_flow_warnings.append({
                    'offset': t['offset'], 'command_id': cid,
                    'message': 'Branch payload does not match observed forward-target pattern',
                })
        # Check interval nesting independently of the rendered braces.
        # Else/else-if markers must belong to the innermost open chain.
        active_chains = []
        for t in branch_tokens.values():
            cid = t['command_id']
            offset = t['offset']
            while active_chains and offset > active_chains[-1]:
                active_chains.pop()
            raw = bytes.fromhex(t['extra_hex'])
            if cid in (12, 13, 14) and len(raw) == 8:
                first, last = struct.unpack('<II', raw)
                if last <= offset or branch_tokens.get(last, {}).get('command_id') != 15:
                    continue
                if cid == 12:
                    valid = not active_chains or last < active_chains[-1]
                    active_chains.append(last)
                else:
                    valid = bool(active_chains) and last == active_chains[-1]
                if not valid:
                    control_flow_warnings.append({
                        'offset': offset, 'command_id': cid,
                        'message': 'Conditional chain crosses or lacks an enclosing termination',
                    })
            elif cid == 15 and active_chains and offset == active_chains[-1]:
                active_chains.pop()
        def starts_assignment(position):
            return (position + 1 < len(tokens) and
                    tokens[position]['type'] == 3 and
                    tokens[position + 1]['type'] == 4 and
                    tokens[position + 1]['payload'] == 61)

        for position, token in enumerate(tokens):
            if token['offset'] in entry_labels:
                flush()
                if lines and lines[-1] not in ('{', '') and not lines[-1].strip().startswith('// Entry points:'):
                    lines.append('')
                line_offsets[len(lines)] = [token['offset']]
                lines.append(' ' * indent + '// Entry points: ' +
                             ', '.join(str(v) for v in entry_labels[token['offset']]))
            kind, value = token['type'], token['payload']
            if not diagnostics and kind == 2 and depth == 0:
                cid = token['command_id']
                if cid == 15 and position and tokens[position - 1]['type'] == 4 and tokens[position - 1]['payload'] == 125:
                    flush()
                    if lines and lines[-1].strip() == '}':
                        line_offsets.setdefault(len(lines)-1, []).append(token['offset'])
                    continue
                if cid in (6, 7, 8, 9) and token['offset'] in entry_labels and position + 1 < len(tokens) and tokens[position + 1]['type'] == 4 and tokens[position + 1]['payload'] == 58:
                    line_offsets.setdefault(len(lines)-1, []).append(tokens[position + 1]['offset'])
                    continue
            if not diagnostics and kind == 4 and value == 58 and position and tokens[position - 1]['type'] == 2 and tokens[position - 1]['command_id'] in (6, 7, 8, 9) and tokens[position - 1]['offset'] in entry_labels:
                continue
            if kind == 4 and value in (123, 125) and depth == 0:
                flush(before_block=value == 123)
                if value == 125:
                    indent = max(4, indent - 4)
                line_offsets[len(lines)] = [token['offset']]
                lines.append(' ' * indent + chr(value))
                if value == 123:
                    indent += 4
                continue
            if depth == 0 and pending and starts_assignment(position):
                if pending[-1] not in (
                        '=', '+', '-', '*', '/', '<', '>', '<=', '>=',
                        '==', '!=', '&', '|', '!', ':', ','):
                    flush()
            if kind == 2 and depth == 0:
                # A command can be an expression operand, not a statement.
                if not pending or pending[-1] not in (
                        '=', '+', '-', '*', '/', '<', '>', '<=', '>=',
                        '==', '!=', '&', '|', '!', ':', ','):
                    flush()
            pending_offsets.append(token['offset'])
            if kind == 2 and depth == 0 and token['command_id'] in (0, 2, 4):
                # Retain the numeric command identity in the display.
                annotations.append(render_token(token))
                pending.append({0: 'real', 2: 'string', 4: 'type2'}[token['command_id']])
            elif kind == 2 and depth == 0 and token['command_id'] in (12, 13, 14, 15):
                # Structural hints only: preserve opaque branch payloads.
                keyword = {12: 'if', 13: 'else', 14: 'else if', 15: 'end_if'}[
                    token['command_id']]
                annotations.append(render_token(token).replace(' /* extra: ', ' extra: ').replace(' */', ''))
                pending.append(keyword)
            elif kind == 2:
                following = tokens[position + 1] if position + 1 < len(tokens) else None
                # Only infer an empty call at a known statement boundary.
                boundary = following is None or following['type'] == 2 or (
                    depth == 0 and starts_assignment(position + 1)) or (
                    following['type'] == 4 and following['payload'] in (41, 44, 59, 125, 43, 45, 42, 47, 38, 124, 60, 62, 0x213D, 0x3C3D, 0x3D3D, 0x3E3D))
                if boundary:
                    extra = token['extra_hex']
                    pending.append(cmd_name(token['command_id']) + '()' +
                                   (' /* extra: ' + extra + ' */' if extra else ''))
                else:
                    pending.append(render_token(token))
            else:
                pending.append(render_token(token))
            if kind == 4:
                if value == 40:
                    depth += 1
                elif value == 41:
                    depth = max(0, depth - 1)
                elif value == 59 and depth == 0:
                    flush()
        flush()
        if prog['bytecode_size'] in entry_labels:
            lines.append(' ' * indent + '// End entry points: ' +
                         ', '.join(str(v) for v in entry_labels[prog['bytecode_size']]))
        # Merge declarations only with an unconditional first assignment
        # in the same displayed scope, before any earlier use.
        declarations = {}
        removed = set()
        merged_declaration_offsets = {}
        for line_index, line in enumerate(lines):
            if not line.startswith('    ') or line.startswith('        '):
                continue
            parts = line.strip().rstrip(';').split()
            if len(parts) == 2 and parts[0] in ('real', 'string', 'type2') and parts[1].startswith('var_'):
                declarations[parts[1]] = (line_index, parts[0])
                continue
            if line.strip().startswith('//'):
                if line.strip().startswith('// Entry points:'):
                    declarations.clear()
                continue
            for name, (decl_index, typename) in list(declarations.items()):
                # Match complete identifiers, not prefixes of other variables.
                if not re.search(r'\b' + re.escape(name) + r'\b', line):
                    continue
                if line.startswith('    ' + name + ' = ') and not re.search(
                        r'\b' + re.escape(name) + r'\b', line.split(' = ', 1)[1]):
                    lines[line_index] = '    ' + typename + ' ' + line.strip()
                    merged_declaration_offsets[line_index] = (line_offsets.get(decl_index, []), line_offsets.get(line_index, []))
                    line_offsets[line_index] = line_offsets.get(decl_index, []) + line_offsets.get(line_index, [])
                    removed.add(decl_index)
                    if decl_index and lines[decl_index - 1].strip() in ('// command_0', '// command_2', '// command_4'):
                        removed.add(decl_index - 1)
                del declarations[name]
            # Do not move declarations across a nested block or entry label.
            if line.strip() == '{' or ' : ' in line:
                declarations.clear()
        kept = [n for n in range(len(lines)) if n not in removed]
        # Separate completed blocks from subsequent statements, but keep else attached.
        for n in reversed(range(1, len(kept))):
            previous, current = lines[kept[n-1]].strip(), lines[kept[n]].strip()
            if previous == '}' and current and current != '}' and not current.startswith('else'):
                lines.append('')
                kept.insert(n, len(lines)-1)
        offsets = [line_offsets.get(n, []) for n in kept] + [[]]
        split_offsets = {i: merged_declaration_offsets[n] for i, n in enumerate(kept)
                         if n in merged_declaration_offsets}
        lines = [lines[n] for n in kept]
        lines.append('}')
        # Render lifecycle sections only for the canonical four distinct
        # entry markers. Keep the flat view for unusual or diagnostic data.
        markers = {t['offset']: t for t in tokens}
        canonical = (len(entry_labels) == 4 and
                     list(prog['entry_points']) == sorted(prog['entry_points']) and
                     all(markers.get(o, {}).get('command_id') == 6+i
                         for i, o in enumerate(prog['entry_points'])))
        # A lifecycle boundary must not split a parenthesized expression
        # or a nested block. Require the actual marker/colon token pair.
        if canonical:
            nesting = []
            for n, token in enumerate(tokens):
                if token['offset'] in entry_labels:
                    if (nesting or n + 1 >= len(tokens) or
                            tokens[n + 1]['type'] != 4 or
                            tokens[n + 1]['payload'] != 58):
                        canonical = False
                        break
                if token['type'] == 4:
                    symbol = token['payload']
                    if symbol in (40, 123):
                        nesting.append(symbol)
                    elif symbol in (41, 125):
                        if not nesting or nesting.pop() != {41: 40, 125: 123}[symbol]:
                            canonical = False
                            break
            canonical = canonical and not nesting
        # The observed pre-entry region consists of declaration command /
        # variable pairs, with no executable statements or initializers.
        # Validate the raw tokens before promoting any of them to fields.
        preamble = [t for t in tokens if t['offset'] < prog['entry_points'][0]]
        preamble_valid = len(preamble) % 2 == 0 and all(
            command['type'] == 2 and command['command_id'] in (0, 2, 4)
            and not command['extra_hex'] and variable['type'] == 3
            and variable['variable_type'] == command['command_id'] // 2
            for command, variable in zip(preamble[::2], preamble[1::2]))
        member_names = set()
        if canonical and preamble_valid and not diagnostics and not control_flow_warnings:
            sections = [[], [], [], []]
            fields = []
            declared_names = set()
            section = None
            safe = True
            for line_index, (line, mapping) in enumerate(zip(lines[2:-1], offsets[2:-1]), 2):
                match = re.fullmatch(r'    // Entry points: ([0-3])', line)
                if match:
                    section = int(match.group(1))
                    sections[section].append((None, mapping))
                    continue
                declaration = re.fullmatch(r'    (real|string|type2) (var_\d+_\d+)(?: = (.*))?;', line)
                if declaration:
                    typename, name, initializer = declaration.groups()
                    # Do not imply persistent storage for later or repeated declarations.
                    if section not in (None, 0) or name in declared_names:
                        safe = False
                        break
                    declared_names.add(name)
                    declaration_mapping, assignment_mapping = split_offsets.get(
                        line_index, (mapping if initializer is None else [], mapping))
                    fields.append(('    %s %s;' % (typename, name), declaration_mapping))
                    if initializer is not None:
                        if section is None:
                            safe = False
                            break
                        sections[section].append(('    %s = %s;' % (name, initializer), assignment_mapping))
                elif section is not None:
                    if re.match(r'\s+(real|string|type2) var_', line):
                        safe = False
                        break
                    sections[section].append((line, mapping))
                elif line.strip():
                    safe = False
                    break
            if safe and all(s and s[0][0] is None for s in sections):
                structured = [('struct program_%d' % prog['index'], []), ('{', [])]
                structured.extend(fields)
                for name, section_lines in zip(('setup', 'initialize', 'update', 'dispose'), sections):
                    if structured[-1][0] != '{':
                        structured.append(('', []))
                    structured.extend([('    void %s()' % name, section_lines[0][1]), ('    {', [])])
                    body = section_lines[1:]
                    while body and not body[0][0].strip():
                        body.pop(0)
                    while body and not body[-1][0].strip():
                        body.pop()
                    structured.extend(('    '+line if line.strip() else '', mapping) for line, mapping in body)
                    structured.append(('    }', []))
                structured.append(('};', []))
                lines = [line for line, mapping in structured]
                member_names = declared_names
                offsets = [mapping for line, mapping in structured]
        lines = [_display_variable_names(line, member_names) for line in lines]
        result['programs'].append({
            'index': prog['index'],
            'size': prog['size'],
            'variable_count': prog['variable_count'],
            'entry_points': prog['entry_points'],
            'lines': lines,
            'line_offsets': offsets,
            'source_layout': 'lifecycle_struct' if lines[0].startswith('struct ') else 'flat',
            'control_flow_warnings': control_flow_warnings,
        })

    return result


def _readable_source_token(t):
    kind, value = t['type'], t['payload']
    if kind == 0:
        number = struct.unpack('<f', struct.pack('<I', value))[0]
        if math.isfinite(number):
            return 'float ' + repr(number)
    elif kind == 1:
        raw = bytes.fromhex(t['string_bytes_hex'])
        try:
            decoded = raw[:-1].decode('cp932')
            if chr(0) not in decoded and decoded.encode('cp932') + bytes([0]) == raw:
                return 'string ' + json.dumps(decoded, ensure_ascii=True)
        except UnicodeError:
            pass
    elif kind == 2 and not t['extra_hex']:
        return 'command %d' % t['command_id']
    elif kind == 3:
        return 'variable %d %d' % (t['variable_index'], t['variable_type'])
    elif kind == 4:
        spelling = symbol_spelling(value)
        if spelling is not None:
            return 'symbol ' + json.dumps(spelling)
    return None


def export_source(data, *, symbolic_entries=False, symbolic_branches=False, readable=False):
    """Export lossless token assembly; branch labels are experimental."""
    doc = parse(data)
    lines = ['SPT1']
    for p in doc['programs']:
        offsets = set(p['entry_points']) if symbolic_entries else set()
        branches = {}
        if symbolic_branches:
            commands = {t['offset'] for t in p['tokens'] if t['type'] == 2}
            for t in p['tokens']:
                if t['type'] != 2 or t['command_id'] not in (12, 13, 14):
                    continue
                raw = bytes.fromhex(t['extra_hex'])
                if len(raw) != 8:
                    continue
                targets = struct.unpack('<2I', raw)
                if all(v > t['offset'] and v in commands for v in targets):
                    branches[t['offset']] = targets
                    offsets.update(targets)
        labels = {offset: 'L%08x' % offset for offset in offsets}
        entries = ['@' + labels[v] if symbolic_entries else str(v) for v in p['entry_points']]
        lines.append('program ' + ' '.join(
            [str(p['reserved']), str(p['variable_count']), *entries]))
        for t in p['tokens']:
            if t['offset'] in labels:
                lines.append('label ' + labels[t['offset']])
            if t['offset'] in branches:
                lines.append('branch %d %s' % (t['command_id'], ' '.join(
                    '@' + labels[v] for v in branches[t['offset']])))
            else:
                instruction = _readable_source_token(t) if readable else None
                raw = t.get('string_bytes_hex', t.get('extra_hex', ''))
                lines.append(instruction or
                             'token %d %08x %s' % (t['type'], t['payload'], raw or '-'))
        if p['bytecode_size'] in labels:
            lines.append('label ' + labels[p['bytecode_size']])
        lines.append('end')
    lines.append('trailer ' + (doc['trailing_hex'] or '-'))
    return '\n'.join(lines) + '\n'


def compile_source(source, *, allow_forward_references=False):
    """Compile explicit token assembly; entry labels and opt-in forward branch labels are supported."""
    lines = []
    for line_number, line in enumerate(source.splitlines(), 1):
        if not line.strip():
            continue
        try:
            fields = line.split(None, 1)
            op = fields[0]
            if op in ('float', 'string', 'variable', 'symbol', 'command'):
                require(len(fields) == 2, 'missing instruction operand')
                operand = fields[1]
                raw = b''
                if op == 'float':
                    number = float(operand)
                    require(math.isfinite(number), 'float must be finite')
                    kind, value = 0, struct.unpack('<I', struct.pack('<f', number))[0]
                elif op == 'string':
                    value_text = json.loads(operand)
                    require(isinstance(value_text, str) and chr(0) not in value_text,
                            'expected string without NUL')
                    raw = value_text.encode('cp932') + bytes([0])
                    kind, value = 1, len(raw) - 1
                elif op == 'variable':
                    parts = operand.split()
                    require(len(parts) == 2, 'expected variable index and type')
                    index, vtype = map(int, parts)
                    require(0 <= index <= 65535 and 0 <= vtype <= 65535,
                            'variable operand out of range')
                    kind, value = 3, index | (vtype << 16)
                elif op == 'symbol':
                    spelling = json.loads(operand)
                    require(isinstance(spelling, str), 'expected symbol string')
                    known = {symbol_spelling(v): v for v in
                             list(range(32, 127)) + [0x213d, 0x3c3d, 0x3d3d, 0x3e3d]}
                    require(spelling in known, 'unknown symbol spelling')
                    kind, value = 4, known[spelling]
                else:
                    value = int(operand)
                    require(0 <= value <= 65535, 'command ID out of range')
                    kind = 2
                lines.append((line_number, ['token', str(kind), '%08x' % value, raw.hex() or '-']))
            else:
                lines.append((line_number, line.split()))
        except (ValueError, OverflowError, struct.error) as error:
            raise ValueError('line %d: %s' % (line_number, error)) from error
    require(bool(lines) and lines[0][1] == ['SPT1'], 'expected SPT1 header')
    bodies, header, code, trailer = [], None, None, None
    for line_number, fields in lines[1:]:
        try:
            op = fields[0]
            require(trailer is None, 'content after trailer')
            if op == 'program':
                require(header is None and len(fields) == 7, 'invalid program header')
                header = [int(v, 10) for v in fields[1:3]] + fields[3:]
                require(all(0 <= v <= 0xffffffff for v in header[:2]), 'header out of range')
                code = bytearray()
                labels, fixups, commands = {}, [], set()
            elif op == 'label':
                require(header is not None and len(fields) == 2, 'invalid label')
                name = fields[1]
                require(name.isidentifier() and name not in labels, 'invalid or duplicate label')
                labels[name] = len(code)
            elif op == 'branch':
                require(allow_forward_references, 'symbolic branches require explicit opt-in')
                require(header is not None and len(fields) == 4, 'invalid branch line')
                cid = int(fields[1])
                require(cid in (12, 13, 14), 'unsupported symbolic branch command')
                require(all(v.startswith('@') for v in fields[2:]), 'expected branch labels')
                commands.add(len(code))
                fixups.append((len(code), fields[2:]))
                code.extend(struct.pack('<BIII', 2, (8 << 16) | cid, 0, 0))
            elif op == 'token':
                require(header is not None and len(fields) == 4, 'invalid token line')
                kind, value = int(fields[1]), int(fields[2], 16)
                require(0 <= kind < 6 and 0 <= value <= 0xffffffff, 'invalid token value')
                raw = b'' if fields[3] == '-' else bytes.fromhex(fields[3])
                expected = value + 1 if kind == 1 else value >> 16 if kind == 2 else 0
                require(len(raw) == expected, 'token payload length mismatch')
                require(kind != 1 or raw[-1] == 0, 'unterminated string')
                if kind == 2:
                    commands.add(len(code))
                code.extend(struct.pack('<BI', kind, value) + raw)
            elif op == 'end':
                require(header is not None and len(fields) == 1, 'unexpected end')
                for offset, refs in fixups:
                    require(all(v[1:] in labels for v in refs), 'undefined branch label')
                    targets = [labels[v[1:]] for v in refs]
                    require(all(v > offset and v in commands for v in targets),
                            'branch target must be a forward command boundary')
                    struct.pack_into('<2I', code, offset + 5, *targets)
                entries = []
                for value in header[2:]:
                    if value.startswith('@'):
                        require(value[1:] in labels, 'undefined entry label: ' + value)
                        entries.append(labels[value[1:]])
                    else:
                        entries.append(int(value, 10))
                require(all(0 <= v <= len(code) for v in entries), 'entry out of range')
                bodies.append(struct.pack('<7I', *header[:2], len(code), *entries) + code)
                header = None
            elif op == 'trailer':
                require(header is None and len(fields) == 2, 'invalid trailer')
                trailer = b'' if fields[1] == '-' else bytes.fromhex(fields[1])
            else:
                raise ValueError('unknown source directive: ' + op)
        except (ValueError, OverflowError, struct.error) as error:
            raise ValueError('line %d: %s' % (line_number, error)) from error
    require(header is None and trailer is not None and 0 < len(bodies) <= 1024,
            'incomplete SPT source')
    result = struct.pack('<I', len(bodies)) + b''.join(
        struct.pack('<I', len(body)) for body in bodies) + b''.join(bodies) + trailer
    parse(result)
    return result


def compile_source_edit(original, source, *, allow_forward_references=False):
    """Compile against an original bundle, conservatively guarding opaque offsets."""
    # Reuse the existing guarded string relocation implementation rather
    # than trusting arbitrary changes to embedded branch offsets.
    result = compile_source(source, allow_forward_references=allow_forward_references)
    before, after = parse(original), parse(result)
    require(before['trailing_hex'] == after['trailing_hex'], 'trailer changed')
    require(len(before['programs']) == len(after['programs']), 'program count changed')
    for old, new in zip(before['programs'], after['programs']):
        require(old['reserved'] == new['reserved'] and
                old['variable_count'] == new['variable_count'], 'program metadata changed')
        def layout(p):
            return [(t['offset'], t['byte_length'], t['type'],
                     t['payload'] if t['type'] == 2 else None) for t in p['tokens']]
        # Preserve pre-existing unusual literals, but reject newly introduced
        # invalid values even when supplied through raw token directives.
        from collections import Counter
        unchanged = Counter((t['type'], t['payload'], t.get('string_bytes_hex'))
                            for t in old['tokens'] if t['type'] in (0, 1))
        for t in new['tokens']:
            if t['type'] not in (0, 1):
                continue
            key = (t['type'], t['payload'], t.get('string_bytes_hex'))
            if unchanged[key]:
                unchanged[key] -= 1
                continue
            if t['type'] == 0:
                number = struct.unpack('<f', struct.pack('<I', t['payload']))[0]
                require(math.isfinite(number), 'edited float must be finite')
            else:
                raw = bytes.fromhex(t['string_bytes_hex'])
                decoded = raw[:-1].decode('cp932', errors='strict')
                require(chr(0) not in decoded and decoded.encode('cp932') + bytes([0]) == raw,
                        'edited string must be canonical CP932 without embedded NUL')
        if layout(old) != layout(new):
            if allow_forward_references and any(
                    t['type'] == 2 and t['extra_hex'] for t in old['tokens']):
                require(len(old['tokens']) == len(new['tokens']),
                        'opaque program instruction count changed')
                edits = {}
                for x, y in zip(old['tokens'], new['tokens']):
                    require(x['type'] == y['type'], 'opaque program token type changed')
                    if x['type'] == 1 and x['string_bytes_hex'] != y['string_bytes_hex']:
                        raw = bytes.fromhex(y['string_bytes_hex'])
                        text = raw[:-1].decode('cp932', errors='strict')
                        require(text.encode('cp932') + bytes([0]) == raw,
                                'noncanonical edited string')
                        edits[(old['index'], x['offset'])] = text
                expected = parse(apply_relocated_string_edits(
                    original, edits, allow_forward_references=True))
                require(expected['programs'][old['index']]['tokens'] == new['tokens']
                        and expected['programs'][old['index']]['entry_points'] == new['entry_points'],
                        'opaque program differs from guarded string relocation')
                continue
            # Until all embedded offsets are understood, structural editing
            # is restricted to programs without opaque token payloads.
            for p in (old, new):
                require(not any(t['type'] == 5 or
                            (t['type'] == 2 and t['extra_hex'])
                            for t in p['tokens']),
                        'structural edit blocked by opaque token or command payload')
        else:
            if any(t['type'] == 5 or (t['type'] == 2 and t['extra_hex'])
                   for t in old['tokens']):
                require(old['entry_points'] == new['entry_points'],
                        'entry point change blocked by opaque payload')
            for x, y in zip(old['tokens'], new['tokens']):
                if x['type'] == 5:
                    require(x['payload'] == y['payload'], 'opaque token changed')
                if x['type'] == 2:
                    require(x['extra_hex'] == y['extra_hex'], 'command payload changed')
    return result


def rebuild(document):
    require(document.get('format')=='ARIKA_SPT','expected ARIKA_SPT document')
    bodies=[]
    for program in document['programs']:
        code=bytearray()
        for token in program['tokens']:
            require(token['offset']==len(code),'token offsets changed; control-flow relocation is unsupported')
            kind=token['type'];value=token['payload']
            code.extend(struct.pack('<BI',kind,value))
            if kind==1:
                raw=bytes.fromhex(token['string_bytes_hex'])
                require(len(raw)==value+1 and raw[-1]==0,'string length must match its token payload')
                code.extend(raw)
            elif kind==2:
                raw=bytes.fromhex(token['extra_hex'])
                require(len(raw)==value>>16,'command extra length mismatch')
                code.extend(raw)
            require(len(code)-token['offset']==token['byte_length'],'token size changed')
        require(len(code)==program['bytecode_size'],'program length changed')
        body=struct.pack('<7I',program['reserved'],program['variable_count'],len(code),*program['entry_points'])+code
        require(len(body)==program['size'],'program size changed')
        bodies.append(body)
    result=struct.pack('<I',len(bodies))+struct.pack('<'+'I'*len(bodies),*[len(b) for b in bodies])+b''.join(bodies)+bytes.fromhex(document['trailing_hex'])
    parse(result)
    return result


def validate_edited_script(original, edited, *, allow_structural=False):
    """Rebuild an edited document without relocating tokens or program entries.

    Default imports permit only same-extent literal changes. The advanced flag
    permits other token payloads, but never layout or trailer modifications.
    Display-only fields are not serialized.
    """
    before = parse(original)
    require(edited.get('source_sha256') == before['source_sha256'],
            'edited script belongs to another source')
    require(len(before['programs']) == len(edited['programs']), 'program count changed')
    fields = ('index', 'file_offset', 'size', 'reserved', 'variable_count',
              'bytecode_size', 'entry_points')
    require(bytes.fromhex(edited['trailing_hex']) == bytes.fromhex(before['trailing_hex']),
            'trailing bytes changed')
    for a, b in zip(before['programs'], edited['programs']):
        for field in fields:
            require(a[field] == b[field], 'program layout changed: ' + field)
        require(len(a['tokens']) == len(b['tokens']), 'token count changed')
        for x, y in zip(a['tokens'], b['tokens']):
            for field in ('offset', 'byte_length'):
                require(x[field] == y[field], 'token layout changed: ' + field)
            if not allow_structural:
                require(x['type'] == y['type'], 'token type changed')
                if x['type'] == 0 and x['payload'] != y['payload']:
                    value = struct.unpack('<f', struct.pack('<I', y['payload']))[0]
                    require(math.isfinite(value), 'new float must be finite')
                elif x['type'] == 1:
                    raw = bytes.fromhex(y['string_bytes_hex'])
                    require(x['payload'] == y['payload'], 'string payload length changed')
                    if raw != bytes.fromhex(x['string_bytes_hex']):
                        require(raw.endswith(b'\0') and b'\0' not in raw[:-1],
                                'edited string contains an embedded NUL')
                        raw[:-1].decode('cp932', errors='strict')
                elif x['type'] not in (0, 1):
                    require(x['payload'] == y['payload'], 'non-literal payload changed')
                    if x['type'] == 2:
                        require(bytes.fromhex(x['extra_hex']) == bytes.fromhex(y['extra_hex']),
                                'command extra bytes changed')
    result = rebuild(edited)
    after = parse(result)
    for a, b in zip(before['programs'], after['programs']):
        require([(t['offset'], t['byte_length']) for t in a['tokens']] ==
                [(t['offset'], t['byte_length']) for t in b['tokens']],
                'rebuilt token boundaries changed')
    return result


def literal_entries(document, program_index):
    """Describe editable literals and their innermost syntactic argument span."""
    p = document['programs'][program_index]
    syntax = command_arguments(document)
    spans = []
    for t in p['tokens']:
        if t['type'] != 2:
            continue
        for i, arg in enumerate(syntax[(p['index'], t['offset'])]['arguments']):
            if arg['start_offset'] is not None:
                spans.append((arg['start_offset'], arg['end_offset'], t['command_id'], i + 1))
    rows = []
    for t in p['tokens']:
        if t['type'] not in (0, 1):
            continue
        if t['type'] == 0:
            value = struct.unpack('<f', struct.pack('<I', t['payload']))[0]
            display = repr(value) if math.isfinite(value) else '0x%08X' % t['payload']
            length = 4
        else:
            display = t['text']
            length = t['payload']
        matches = [s for s in spans if s[0] <= t['offset'] < s[1]]
        context = min(matches, key=lambda s: s[1] - s[0]) if matches else None
        rows.append({'offset': t['offset'], 'kind': 'float32' if t['type'] == 0 else 'CP932',
                     'value': display, 'payload_bytes': length,
                     'argument': {'command_id': context[2], 'position': context[3]} if context else None})
    return rows


def apply_literal_edits(original, edits):
    """Apply a mapping of (program index, token offset) to literal text."""
    doc = parse(original)
    index = {(p['index'], t['offset']): t for p in doc['programs'] for t in p['tokens']}
    for key, value in edits.items():
        require(key in index, 'unknown literal location')
        t = index[key]
        require(t['type'] in (0, 1), 'selected token is not a literal')
        require(isinstance(value, str), 'literal edit must be text')
        if t['type'] == 0:
            if value.lower().startswith('0x'):
                require(len(value) == 10 and all(c in '0123456789abcdefABCDEF' for c in value[2:]),
                        'float bit pattern must have eight hexadecimal digits')
                bits = int(value, 16)
            else:
                try:
                    bits = struct.unpack('<I', struct.pack('<f', float(value)))[0]
                except (OverflowError, ValueError) as error:
                    raise ValueError('invalid float32 literal') from error
            t['payload'] = bits
        else:
            require('\0' not in value, 'edited string contains NUL')
            raw = value.encode('cp932', errors='strict')
            require(len(raw) == t['payload'], 'CP932 byte length must remain %d' % t['payload'])
            t['string_bytes_hex'] = (raw + b'\0').hex()
    return validate_edited_script(original, doc)


def apply_relocated_string_edits(original, edits, *, allow_forward_references=False):
    """Experimental CP932 resizing for programs without opaque offset fields.

    Keys use original (program index, token offset). Until native reference
    encodings are independently verified, reject resizing any program with
    command extra data or unknown type-5 tokens by default. The explicit
    forward-reference option supports only validated command 12-14 layouts.
    """
    doc = parse(original)
    index = {(p['index'], t['offset']): t for p in doc['programs']
             for t in p['tokens']}
    replacements = {}
    for key, value in edits.items():
        require(key in index and index[key]['type'] == 1,
                'expected original string token location')
        require(isinstance(value, str) and '\0' not in value,
                'expected string without NUL')
        replacements[key] = value.encode('cp932', errors='strict')
    bodies = []
    for p in doc['programs']:
        changes = {offset: raw for (i, offset), raw in replacements.items()
                   if i == p['index']}
        resizing = any(len(raw) != index[(p['index'], offset)]['payload']
                       for offset, raw in changes.items())
        references = []
        if resizing:
            for t in p['tokens']:
                require(t['type'] != 5, 'unresolved type-5 token')
                if t['type'] != 2 or not t['payload'] >> 16:
                    continue
                require(t['command_id'] in (12, 13, 14) and
                        t['payload'] >> 16 == 8,
                        'relocation blocked by unresolved command extra data')
                require(allow_forward_references,
                        'experimental forward-reference relocation not enabled')
                targets = struct.unpack('<2I', bytes.fromhex(t['extra_hex']))
                boundaries = {x['offset'] for x in p['tokens']
                              if x['type'] == 2}
                require(all(target > t['offset'] and target in boundaries
                            for target in targets),
                        'unsupported forward-reference layout')
                references.append((t['offset'], targets))
        code = bytearray()
        offsets = {}
        for t in p['tokens']:
            offset = t['offset']
            offsets[offset] = len(code)
            kind, value = t['type'], t['payload']
            if offset in changes:
                raw = changes[offset]
                code.extend(struct.pack('<BI', 1, len(raw)))
                code.extend(raw + b'\0')
            else:
                start = p['file_offset'] + 28 + offset
                code.extend(original[start:start + t['byte_length']])
        offsets[p['bytecode_size']] = len(code)
        for source, targets in references:
            struct.pack_into('<2I', code, offsets[source] + 5,
                             *(offsets[target] for target in targets))
        entries = [offsets[e] for e in p['entry_points']]
        bodies.append(struct.pack('<7I', p['reserved'], p['variable_count'],
                                  len(code), *entries) + code)
    result = (struct.pack('<I', len(bodies)) +
              struct.pack('<' + 'I' * len(bodies), *map(len, bodies)) +
              b''.join(bodies) + bytes.fromhex(doc['trailing_hex']))
    parse(result)
    return result


def validate_relocated_json(original, edited, *, allow_forward_references=False):
    """Import literal changes using original JSON offsets, never edited layout."""
    before = parse(original)
    require(edited.get('source_sha256') == before['source_sha256'],
            'edited script belongs to another source')
    require(len(edited['programs']) == len(before['programs']), 'program count changed')
    require(edited['trailing_hex'] == before['trailing_hex'], 'trailing bytes changed')
    floats, strings = {}, {}
    for a, b in zip(before['programs'], edited['programs']):
        for field in ('index', 'file_offset', 'size', 'reserved', 'variable_count',
                      'bytecode_size', 'entry_points'):
            require(a[field] == b[field], 'original program layout required: ' + field)
        require(len(a['tokens']) == len(b['tokens']), 'token count changed')
        for x, y in zip(a['tokens'], b['tokens']):
            for field in ('offset', 'byte_length', 'type'):
                require(x[field] == y[field], 'original token layout required: ' + field)
            key = (a['index'], x['offset'])
            if x['type'] == 1:
                raw = bytes.fromhex(y['string_bytes_hex'])
                require(y['payload'] in (x['payload'], len(raw)-1), 'invalid string payload length')
                if raw != bytes.fromhex(x['string_bytes_hex']):
                    require(raw.endswith(b'\0') and b'\0' not in raw[:-1],
                            'invalid string terminator')
                    strings[key] = raw[:-1].decode('cp932', errors='strict')
                    require(strings[key].encode('cp932') == raw[:-1],
                            'noncanonical CP932 replacement')
            elif x['type'] == 0:
                if x['payload'] != y['payload']:
                    require(isinstance(y['payload'], int) and 0 <= y['payload'] <= 0xffffffff,
                            'invalid float bits')
                    floats[key] = '0x%08X' % y['payload']
            else:
                require(x['payload'] == y['payload'], 'nonliteral payload changed')
                if x['type'] == 2:
                    require(x['extra_hex'] == y['extra_hex'], 'command extra changed')
    base = apply_literal_edits(original, floats)
    return apply_relocated_string_edits(base, strings,
                                       allow_forward_references=allow_forward_references)


# Hash-gated registration ranges. Addresses are virtual, not file offsets.
# The four PS2 ranges have identical non-JAL words and registration order.
ARCADE_ELF_SHA256 = '71056eb85d55cf522c1ad4a6da69433ba0065aef35a55e3556b20149e5b75648'
_ARCADE_ROM_SHA256 = 'fdf0030653ae1cb1eacf6d050498a59e1225afe966c73be2d5801ad9d0eb5e6a'
_ARCADE_ROM_MEMBER = 'db1verb.ic002'
_ARCADE_ELF_OFFSET = 273408
_ARCADE_ELF_LENGTH = 3686320

REGISTRY_BUILDS = {
    ARCADE_ELF_SHA256: ('Arcade DB1 Ver. B', 0x2BC638, 0x2BD1E0, 0x2B6BD0),
    REFERENCE_SHA256: ('EU beta', 0x2F9DB8, 0x2FAD48, 0x2F41D0),
    '9fd07e1678978ae283471cb4d0ad6a9bf31e14f3bc69be6786498ae6a4c96d50':
        ('EU retail', 0x2FB1C8, 0x2FC158, 0x2F55E0),
    '5673b96b70c848fe697621bf6801dfa8ff42c887ac09903f9ab722d6aab76423':
        ('Japan retail', 0x2FB9A8, 0x2FC938, 0x2F5DC0),
    '1b213a85a2c305dc0f893c007a502c93e0851d1bb7db6164f9e0b72adb074a16':
        ('US retail', 0x2FAD78, 0x2FBD08, 0x2F5190),
}


def _registry_count(digest):
    return 75 if digest == ARCADE_ELF_SHA256 else 77


def _arcade_rom_elf(data):
    """Read the verified embedded ELF from an authorized local ROM image."""
    require(hashlib.sha256(data).hexdigest() == _ARCADE_ROM_SHA256,
            'unsupported arcade ROM image')
    elf = data[_ARCADE_ELF_OFFSET:_ARCADE_ELF_OFFSET + _ARCADE_ELF_LENGTH]
    require(hashlib.sha256(elf).hexdigest() == ARCADE_ELF_SHA256,
            'embedded ELF hash mismatch')
    return elf


def read_registry_source(path):
    """Read a supported standalone ELF, raw ROM or local ROM ZIP.

    No archive members are written to disk.
    """
    path = Path(path)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist()
                       if info.filename == _ARCADE_ROM_MEMBER]
            require(len(members) == 1 and members[0].file_size == 8*1024*1024,
                    'unsupported arcade ROM ZIP')
            try:
                data = archive.read(members[0])
            except (RuntimeError, zipfile.BadZipFile, NotImplementedError) as error:
                raise ValueError('unable to read arcade ROM member') from error
        return _arcade_rom_elf(data)
    require(path.stat().st_size <= 16*1024*1024, 'unsupported executable source size')
    data = path.read_bytes()
    if data.startswith(b'\x7fELF'):
        return data
    return _arcade_rom_elf(data)


def _registration_commands(reader, start, end, allocator, expected_count=77):
    commands = []
    for pc in range(start, end, 4):
        word, = struct.unpack('<I', reader.read(pc, 4))
        if word >> 26 != 3:
            continue
        target = ((pc + 4) & 0xf0000000) | ((word & 0x3ffffff) * 4)
        if target == allocator:
            continue
        # Check the target is backed by the executable.
        reader.read(target, 4)
        commands.append(dict(command_id=len(commands), constructor=target, registration_call=pc))
    require(len(commands) == expected_count and len({c['constructor'] for c in commands}) == expected_count,
            'unexpected command registration count or duplicate constructor')
    return commands


def registry(data):
    digest = hashlib.sha256(data).hexdigest()
    require(digest in REGISTRY_BUILDS, 'command registry requires a supported ELF')
    _, start, end, allocator = REGISTRY_BUILDS[digest]
    commands = _registration_commands(c_elf_reader(data), start, end, allocator, _registry_count(digest))
    if digest == REFERENCE_SHA256:
        # Verified reference behaviors only. Do not transfer to retail by ID.
        commands[68].update(behavior='set_face_and_hair_form',handler=0x2F6980,native=0x2E19F0)
        commands[69].update(behavior='start_character_facial_program',handler=0x2F6AA0,native=0x2E1BF0)
    return dict(format='ARIKA_SPT_COMMANDS', elf_sha256=digest, commands=commands)


# PS2 cross-build address-map anchors and independently matched Arcade helper.
_SYMBOL_CHECK_BUILD = {
    ARCADE_ELF_SHA256: 0x2A5D20,
    REFERENCE_SHA256: 0x2E3CA0,
    '9fd07e1678978ae283471cb4d0ad6a9bf31e14f3bc69be6786498ae6a4c96d50': 0x2E5020,
    '5673b96b70c848fe697621bf6801dfa8ff42c887ac09903f9ab722d6aab76423': 0x2E58A0,
    '1b213a85a2c305dc0f893c007a502c93e0851d1bb7db6164f9e0b72adb074a16': 0x2E4C60,
}


# CrossBuild address-map anchors. All five helpers retain their relative
# distance from the symbol-check anchor in all five supported ELFs.
# Arcade helper windows were independently compared against beta with only
# direct jump/call targets masked.
# Labels describe observed output paths, not C++ types or command semantics.
_OPERAND_HELPERS = {
    -0xC20: ('float_expression_output', 'float operations and float-word output'),
    -0xB50: ('alternate_float_output', 'float-word output path; acceptance rules unresolved'),
    -0x4A0: ('byte_comparison_output', 'comparison expression and byte output'),
    0x110: ('command_or_variable_reference', 'token kinds 2/3 and reference-word output'),
    0x220: ('string_or_reference_output', 'token kind 1 or kinds 2/3 and word output'),
}


def _operand_helper_catalog(digest):
    anchor = _SYMBOL_CHECK_BUILD.get(digest)
    if anchor is None:
        return {}
    return {anchor + offset: {'kind': kind, 'evidence': evidence}
            for offset, (kind, evidence) in _OPERAND_HELPERS.items()}


def _constructor_method_table(reader, address):
    """Recover only the validated LUI/ADDIU/store pointer pattern."""
    words = struct.unpack('<9I', reader.read(address, 36))
    require(words[5] >> 16 == 0x3C03 and words[7] >> 16 == 0x2463
            and words[8] == 0xAE030000, 'unexpected constructor pointer pattern')
    low, = struct.unpack('<h', struct.pack('<H', words[7] & 0xffff))
    table = ((words[5] & 0xffff) << 16) + low
    require(table > 0 and table % 4 == 0, 'unaligned method table')
    slots = struct.unpack('<8I', reader.read(table, 32))
    require(slots[:2] == (0, 0) and slots[6:] == (0, 0), 'unexpected method table layout')
    for target in slots[2:6]:
        require(target > 0 and target % 4 == 0, 'invalid method pointer')
        reader.read(target, 4)
    return {'table_address': table,
            'methods': [{'slot_offset': 4*i, 'address': slots[i]} for i in range(2, 6)],
            'handler_candidate': slots[4],
            'handler_status': 'method slot evidence; execution semantics unverified'}


def _entry_transfers(reader, address, max_words=64):
    """Yield direct transfers in a bounded initial linear region only."""
    i = 0
    while i < max_words:
        pc = address + i*4
        word, = struct.unpack('<I', reader.read(pc, 4))
        op = word >> 26
        if op in (2, 3):
            target = ((pc + 4) & 0xf0000000) | ((word & 0x3ffffff) * 4)
            delay, = struct.unpack('<I', reader.read(pc+4, 4))
            yield pc, target, delay, 'call' if op == 3 else 'tail_jump'
            if op == 2:
                break
            i += 2  # delay slot must not be interpreted as another transfer
        elif (op in (1, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17)
              or (op == 0 and word & 63 in (8, 9))
              or (op in (0x10, 0x11, 0x12) and (word >> 21) & 31 == 8)):
            break
        else:
            i += 1


def _reachable_transfers(reader, address, max_words=256):
    """Bounded intraprocedural MIPS traversal; never follow call targets.

    Results are possible static transfers, not a runtime trace. Indirect
    transfers and jumps outside the forward analysis window terminate paths.
    """
    pending = [address]
    visited = set()
    transfers = {}
    end = address + max_words * 4
    while pending:
        pc = pending.pop()
        if pc in visited or not address <= pc < end or pc % 4:
            continue
        visited.add(pc)
        word, = struct.unpack('<I', reader.read(pc, 4))
        op = word >> 26
        if op in (2, 3):
            target = ((pc + 4) & 0xf0000000) | ((word & 0x3ffffff) * 4)
            delay, = struct.unpack('<I', reader.read(pc + 4, 4))
            transfers[pc] = (pc, target, delay, 'call' if op == 3 else 'jump')
            pending.append(pc + 8 if op == 3 else target)
        elif op == 0 and word & 63 in (8, 9):
            continue
        elif (op in (4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17)
              or (op == 1 and (word >> 16) & 31 in (0, 1, 2, 3))
              or (op in (0x10, 0x11, 0x12) and (word >> 21) & 31 == 8)):
            displacement = struct.unpack('<h', struct.pack('<H', word & 0xffff))[0]
            pending.extend((pc + 8, pc + 4 + displacement * 4))
        elif op == 1 and (word >> 16) & 31 in (16, 17, 18, 19):
            # Branch-and-link is not an ordinary intraprocedural branch.
            continue
        else:
            pending.append(pc + 4)
    return [transfers[pc] for pc in sorted(transfers)]


def _entry_symbol_checks(reader, address, helper, max_words=64):
    """Record literal symbol checks; do not infer the full grammar."""
    checks = []
    for pc, target, delay, transfer in _entry_transfers(reader, address, max_words):
        if target == helper and delay >> 16 == 0x2405:
            value, = struct.unpack('<h', struct.pack('<H', delay & 0xffff))
            checks.append({'call_address': pc, 'symbol_value': value,
                           'symbol': symbol_spelling(value), 'transfer': transfer})
    return checks


def _entry_operand_calls(reader, address, catalog, max_words=64):
    """Report only direct calls to previously anchored operand helpers."""
    return [{'call_address': pc, 'helper_address': target, 'transfer': transfer,
             **catalog[target]}
            for pc, target, _, transfer in _entry_transfers(reader, address, max_words)
            if target in catalog]


def _method_operand_evidence(reader, address, helper, operand_catalog):
    """Collect bounded evidence for one method without naming its role."""
    return {
        'entry_symbol_checks': None if helper is None else
            _entry_symbol_checks(reader, address, helper),
        'symbol_check_helper': helper,
        'entry_operand_calls': None if helper is None else
            _entry_operand_calls(reader, address, operand_catalog),
        'operand_scope': ('no verified helper anchors for this executable' if helper is None
                          else 'initial linear region only; not a native parameter signature'),
        'reachable_direct_calls': [
            {'call_address': pc, 'target': target, 'transfer': transfer,
             'delay_word_hex': '%08x' % delay,
             'operand_helper': operand_catalog.get(target),
             'symbol_check': target == helper}
            for pc, target, delay, transfer in _reachable_transfers(reader, address)],
        'reachable_scope': 'bounded 256-word static traversal; not a function extent or runtime trace',
    }


def handler_registry(data):
    """Hash-gated native method evidence; does not execute the game."""
    result = registry(data)
    reader = c_elf_reader(data)
    helper = _SYMBOL_CHECK_BUILD.get(result['elf_sha256'])
    operand_catalog = _operand_helper_catalog(result['elf_sha256'])
    for operand_address in operand_catalog:
        reader.read(operand_address, 4)
    method_cache = {}
    for command in result['commands']:
        evidence = _constructor_method_table(reader, command['constructor'])
        if 'handler' in command:
            require(evidence['handler_candidate'] == command['handler'],
                    'method slot disagrees with confirmed reference handler')
            evidence['handler_status'] = 'verified reference handler'
        method_evidence = []
        for method in evidence['methods']:
            address = method['address']
            if address not in method_cache:
                method_cache[address] = _method_operand_evidence(
                    reader, address, helper, operand_catalog)
            method_evidence.append({**method, **method_cache[address]})
        # Keep the original slot-0x10 fields for existing consumers.
        evidence.update(method_cache[evidence['handler_candidate']])
        evidence['method_evidence'] = method_evidence
        command['native_evidence'] = evidence
    require(len({c['native_evidence']['table_address'] for c in result['commands']})
            == _registry_count(result['elf_sha256']),
            'unexpected duplicate method tables')
    return result


def _entry_evidence_signature(command, slot_offset=16):
    """Compare only observed direct helper transfers, in address order."""
    evidence = command.get('native_evidence')
    if evidence and slot_offset != 16:
        evidence = next((method for method in evidence.get('method_evidence', [])
                         if method['slot_offset'] == slot_offset), None)
    if not evidence or evidence.get('entry_symbol_checks') is None or evidence.get('entry_operand_calls') is None:
        return None
    rows = [(row['call_address'], 'symbol', row['symbol_value'], row['transfer'])
            for row in evidence['entry_symbol_checks']]
    rows += [(row['call_address'], 'operand', row['kind'], row['transfer'])
             for row in evidence['entry_operand_calls']]
    return [{'kind': kind, 'value': value, 'transfer': transfer}
            for _, kind, value, transfer in sorted(rows)]


def compare_handler_evidence(left, right, *, slot_offset=16):
    """Compare matching numeric IDs without inferring functional equivalence."""
    from collections import Counter
    require(slot_offset in (8, 12, 16, 20), 'unsupported method slot')
    left_commands = {row['command_id']: row for row in left['commands']}
    right_commands = {row['command_id']: row for row in right['commands']}
    results = []
    for cid in sorted(left_commands.keys() | right_commands.keys()):
        a, b = left_commands.get(cid), right_commands.get(cid)
        sa = _entry_evidence_signature(a, slot_offset) if a is not None else None
        sb = _entry_evidence_signature(b, slot_offset) if b is not None else None
        if a is None:
            status = 'right_only'
        elif b is None:
            status = 'left_only'
        elif sa is None or sb is None:
            status = 'unavailable'
        elif not sa and not sb:
            status = 'no_entry_evidence'
        elif sa == sb:
            status = 'matching_observed_sequence'
        else:
            status = 'different_observed_sequence'
        results.append({'command_id': cid, 'status': status,
                        'left_sequence': sa, 'right_sequence': sb})
    return {'left_elf_sha256': left['elf_sha256'], 'right_elf_sha256': right['elf_sha256'],
            'slot_offset': slot_offset,
            'scope': 'numeric ID and bounded direct helper evidence only; not functional equivalence',
            'counts': dict(sorted(Counter(row['status'] for row in results).items())),
            'commands': results}


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    q=s.add_parser('json');q.add_argument('input');q.add_argument('output')
    q=s.add_parser('import-json');q.add_argument('original');q.add_argument('edited');q.add_argument('output');q.add_argument('--allow-structural-edits', action='store_true');q.add_argument('--relocate-strings', action='store_true');q.add_argument('--allow-forward-references', action='store_true')
    q=s.add_parser('registry');q.add_argument('elf');q.add_argument('output')
    q=s.add_parser('handlers');q.add_argument('elf');q.add_argument('output')
    q=s.add_parser('compare-handlers');q.add_argument('left');q.add_argument('right');q.add_argument('output');q.add_argument('--slot-offset', type=lambda v: int(v, 0), choices=(8, 12, 16, 20), default=16)
    q=s.add_parser('profile-commands');q.add_argument('output');q.add_argument('inputs', nargs='+');q.add_argument('--elf')
    q=s.add_parser('export-source');q.add_argument('input');q.add_argument('output')
    q.add_argument('--readable', action='store_true')
    q.add_argument('--symbolic-entries', action='store_true')
    q.add_argument('--symbolic-branches', action='store_true')
    q=s.add_parser('compile-source');q.add_argument('input');q.add_argument('output')
    q.add_argument('--allow-forward-references', action='store_true')
    q=s.add_parser('import-source');q.add_argument('original');q.add_argument('edited');q.add_argument('output')
    q.add_argument('--allow-forward-references', action='store_true')
    args=p.parse_args()
    try:
        if args.command == 'export-source':
            body = export_source(Path(args.input).read_bytes(), readable=args.readable,
                                 symbolic_entries=args.symbolic_entries,
                                 symbolic_branches=args.symbolic_branches).encode('utf-8')
            inputs = [args.input]
        elif args.command == 'compile-source':
            body = compile_source(Path(args.input).read_text(encoding='utf-8'),
                                  allow_forward_references=args.allow_forward_references)
            inputs = [args.input]
        elif args.command == 'import-source':
            body = compile_source_edit(Path(args.original).read_bytes(),
                                       Path(args.edited).read_text(encoding='utf-8'),
                                       allow_forward_references=args.allow_forward_references)
            inputs = [args.original, args.edited]
        elif args.command=='json':
            data=parse(Path(args.input).read_bytes());body=json.dumps(data,indent=2,ensure_ascii=False).encode();inputs=[args.input]
        elif args.command in ('registry', 'handlers'):
            scan = handler_registry if args.command == 'handlers' else registry
            body=json.dumps(scan(read_registry_source(args.elf)),indent=2).encode();inputs=[args.elf]
        elif args.command == 'profile-commands':
            paths = sorted({p.resolve() for name in args.inputs
                            for p in (Path(name).rglob('*') if Path(name).is_dir() else [Path(name)])
                            if p.is_file() and p.suffix.lower() == '.spt'})
            require(bool(paths), 'no SPT files found')
            reference = handler_registry(read_registry_source(args.elf)) if args.elf else None
            profile = command_usage_profile((parse(p.read_bytes()) for p in paths), reference)
            profile['script_count'] = len(paths)
            body = json.dumps(profile, indent=2).encode()
            inputs = [str(p) for p in paths] + ([args.elf] if args.elf else [])
        elif args.command == 'compare-handlers':
            left = handler_registry(read_registry_source(args.left))
            right = handler_registry(read_registry_source(args.right))
            body = json.dumps(compare_handler_evidence(left, right, slot_offset=args.slot_offset), indent=2).encode()
            inputs = [args.left, args.right]
        else:
            original=Path(args.original).read_bytes();edited=json.loads(Path(args.edited).read_text(encoding='utf-8'))
            require(not (args.relocate_strings and args.allow_structural_edits), 'incompatible import modes')
            require(not args.allow_forward_references or args.relocate_strings, 'forward references require relocation mode')
            if args.relocate_strings:
                body=validate_relocated_json(original, edited, allow_forward_references=args.allow_forward_references)
            else:
                body=validate_edited_script(original, edited, allow_structural=args.allow_structural_edits)
            inputs=[args.original,args.edited]
        write_output(args.output,body,inputs);print('Wrote '+args.output)
    except (ValueError,OSError,KeyError,TypeError,OverflowError,struct.error,zipfile.BadZipFile) as error:
        print('error: '+str(error),file=sys.stderr);return 1
    return 0



def inspect_commands(document, registry_doc=None):
    """Inventory observed commands; labels are hints, not execution semantics."""
    registry_path = Path(__file__).with_name('spt_command_names.json')
    reference_doc = json.loads(registry_path.read_text(encoding='utf-8'))
    if registry_doc is None:
        registry_doc = reference_doc
    reference_names = {r['command_id']: r for r in reference_doc['commands']}
    registry_build = REGISTRY_BUILDS.get(registry_doc.get('elf_sha256'))
    require(registry_build is not None, 'unsupported registry ELF')
    syntax = command_arguments(document)
    references = {r['command_id']: r for r in registry_doc['commands']}
    observed = {}
    for program in document['programs']:
        for token in program['tokens']:
            if token['type'] != 2:
                continue
            cid = token['command_id']
            ref = references.get(cid, {})
            hint = reference_names.get(cid, {}) if ref else {}
            provisional = ref.get('provisional_label') or hint.get('provisional_label')
            provisional_evidence = ref.get('provisional_evidence') or hint.get('provisional_evidence')
            if not provisional and not ref.get('behavior') and hint.get('behavior'):
                provisional = hint['behavior']
                provisional_evidence = 'Reference behavior only; numeric ID correspondence is not functional equivalence.'
            entry = observed.setdefault(cid, {
                'command_id': cid, 'label': ref.get('behavior'),
                'label_status': 'verified_reference_behavior' if ref.get('behavior')
                                else 'unknown',
                'provisional_label': provisional,
                'provisional_evidence': provisional_evidence,
                'semantic_hypothesis': ref.get('semantic_hypothesis') or hint.get('semantic_hypothesis'),
                'semantic_confidence': ref.get('semantic_confidence') or hint.get('semantic_confidence'),
                'semantic_script_evidence': ref.get('semantic_script_evidence') or hint.get('semantic_script_evidence'),
                'semantic_scope': ref.get('semantic_scope') or hint.get('semantic_scope'),
                'provisional_scope': ('reference registry hint; not verified for selected ELF'
                                      if provisional else None),
                'constructor_candidates': ['0x%08X' % ref['constructor']] if ref else [],
                'reference_registration_call': ref.get('registration_call'),
                'native_evidence': ref.get('native_evidence'),
                'occurrences': [], 'extra_lengths': []})
            length = len(bytes.fromhex(token['extra_hex']))
            if length not in entry['extra_lengths']:
                entry['extra_lengths'].append(length)
            entry['occurrences'].append({
                'program': program['index'], 'offset': token['offset'],
                'extra_hex': token['extra_hex'],
                'syntax': syntax[(program['index'], token['offset'])]})
    return {'source_sha256': document['source_sha256'],
            'registry_elf_sha256': registry_doc.get('elf_sha256'),
            'registry_declared_count': len(references),
            'registry_build': registry_build[0],
            'registry_scope': 'reference ELF only; script build not inferred',
            'commands': [observed[cid] for cid in sorted(observed)]}


def command_usage_profile(documents, registry_doc=None):
    """Aggregate local script evidence without exporting literal contents."""
    from collections import Counter
    profiles = {}
    for document in documents:
        for command in inspect_commands(document, registry_doc)['commands']:
            cid = command['command_id']
            row = profiles.setdefault(cid, {
                'command_id': cid, 'label': command['label'],
                'provisional_label': command['provisional_label'],
                'script_count': 0, 'occurrence_count': 0,
                'syntax_counts': Counter(), 'argument_shapes': Counter(),
                'observed_arities': Counter(), 'operand_positions': {},
                'extra_lengths': Counter(),
                'native_evidence': command['native_evidence']})
            row['script_count'] += 1
            for occurrence in command['occurrences']:
                row['occurrence_count'] += 1
                syntax = occurrence['syntax']
                args = syntax['arguments']
                row['syntax_counts'][syntax['status']] += 1
                signature = ','.join(arg['shape'] for arg in args)
                row['argument_shapes'][signature] += 1
                if syntax['status'] in ('bare', 'parenthesized'):
                    row['observed_arities'][str(len(args))] += 1
                    for position, arg in enumerate(args, 1):
                        operand = row['operand_positions'].setdefault(str(position), {
                            'shape_counts': Counter(), 'token_kind_sequences': Counter()})
                        operand['shape_counts'][arg['shape']] += 1
                        operand['token_kind_sequences'][','.join(map(str, arg['token_kinds']))] += 1
                row['extra_lengths'][str(len(bytes.fromhex(occurrence['extra_hex'])))] += 1
    for row in profiles.values():
        evidence = row['native_evidence'] or {}
        calls = evidence.get('entry_operand_calls')
        reachable = evidence.get('reachable_direct_calls')
        row['signature_evidence'] = {
            'observed_arities': sorted(int(n) for n in row['observed_arities']),
            'linear_reader_sequence': None if calls is None else [
                call['kind'] for call in sorted(calls, key=lambda call: call['call_address'])],
            'reachable_reader_counts': None if reachable is None else dict(Counter(
                call['operand_helper']['kind'] for call in reachable
                if call.get('operand_helper'))),
            'method_reader_evidence': [
                {'slot_offset': method['slot_offset'],
                 'linear_reader_sequence': None if method['entry_operand_calls'] is None else [
                     call['kind'] for call in sorted(method['entry_operand_calls'],
                                                    key=lambda call: call['call_address'])],
                 'reachable_reader_counts': None if method['entry_operand_calls'] is None else dict(Counter(
                     call['operand_helper']['kind'] for call in method['reachable_direct_calls']
                     if call.get('operand_helper')))}
                for method in evidence.get('method_evidence', [])],
            'status': 'candidate evidence only',
            'scope': 'static reader sites are not positional parameters or runtime call counts',
        }
    return {'scope': 'observed syntax and native evidence; not verified behavior',
            'commands': [profiles[cid] for cid in sorted(profiles)]}


def disassemble(document):
    """Lossless token listing and structural evidence, not an executable CFG."""
    result = []
    for p in document['programs']:
        lines, pairs, issues, refs = [], [], [], []
        stack = []
        entries = p['entry_points']
        for t in p['tokens']:
            offset, kind, value = t['offset'], t['type'], t['payload']
            raw = struct.pack('<BI', kind, value)
            if kind == 1:
                raw += bytes.fromhex(t['string_bytes_hex'])
                refs.append({'offset': offset, 'text': t['text'],
                             'status': 'literal_only'})
            elif kind == 2:
                raw += bytes.fromhex(t['extra_hex'])
            if kind == 4:
                if value in (40, 123):
                    stack.append((value, offset))
                elif value in (41, 125):
                    expected = {41: 40, 125: 123}[value]
                    if stack and stack[-1][0] == expected:
                        _, opening = stack.pop()
                        pairs.append({'open': opening, 'close': offset,
                                      'kind': 'parentheses' if expected == 40 else 'block'})
                    else:
                        issues.append({'offset': offset, 'issue': 'unmatched closing symbol'})
            label = {0: 'FLOAT_BITS', 1: 'STRING', 2: 'COMMAND',
                     3: 'VARIABLE', 4: 'SYMBOL', 5: 'UNKNOWN_5'}[kind]
            if kind == 2:
                label += ' %d' % t['command_id']
            elif kind == 1:
                label += ' ' + repr(t['text'])
            elif kind == 4:
                label += ' ' + repr(symbol_spelling(value)) if symbol_spelling(value) is not None else '0x%08X' % value
            lines.append({'offset': offset, 'file_offset': p['file_offset']+28+offset,
                          'bytes_hex': raw.hex(), 'label': label,
                          'entry_indices': [i for i, e in enumerate(entries) if e == offset]})
        for _, offset in stack:
            issues.append({'offset': offset, 'issue': 'unmatched opening symbol'})
        result.append({'program': p['index'], 'instructions': lines,
                       'delimiter_pairs': pairs, 'diagnostics': issues,
                       'string_literals': refs, 'entry_points': entries,
                       'control_flow_status': 'branch semantics unresolved'})
    return {'source_sha256': document['source_sha256'], 'programs': result}


def resource_candidates(analysis, paths):
    """Exact literal path or basename matches only; never infer numeric IDs."""
    from pathlib import PurePosixPath
    def normalize(value):
        return value.replace(chr(92), '/').casefold()
    index = {}
    for path in paths:
        key = normalize(str(path))
        for alias in {key, PurePosixPath(key).name}:
            index.setdefault(alias, []).append(str(path))
    matches = []
    for p in analysis['programs']:
        for literal in p['string_literals']:
            key = normalize(literal['text'])
            candidates = sorted(set(index.get(key, [])))
            if candidates:
                matches.append({'program': p['program'], 'offset': literal['offset'],
                                'literal': literal['text'], 'candidates': candidates,
                                'status': 'literal_match_not_verified_reference'})
    return matches


def structured_listing(document):
    """Token-preserving expression listing; no assumed operator precedence."""
    programs = []
    for p in document['programs']:
        lines = []
        depth = 0
        for t in p['tokens']:
            k, v = t['type'], t['payload']
            if k == 0:
                label = 'float(%r; bits=0x%08X)' % (struct.unpack('<f', struct.pack('<I', v))[0], v)
            elif k == 1:
                label = 'string(%s; raw=%s)' % (json.dumps(t['text'], ensure_ascii=False), t['string_bytes_hex'])
            elif k == 2:
                label = 'cmd[%d](extra=%s)' % (t['command_id'], t['extra_hex'])
            elif k == 3:
                label = 'var[%d,type=%d]' % (t['variable_index'], t['variable_type'])
            elif k == 4:
                label = repr(symbol_spelling(v)) if symbol_spelling(v) is not None else 'symbol[0x%08X]' % v
            else:
                label = 'unknown[%d,0x%08X]' % (k, v)
            if k == 4 and v in (41, 125):
                depth = max(0, depth-1)
            lines.append('%08X  %s%s' % (t['offset'], '  '*depth, label))
            if k == 4 and v in (40, 123):
                depth += 1
        programs.append({'index': p['index'], 'lines': lines})
    return programs


def command_arguments(document):
    """Report syntactic argument spans and token kinds, not native types."""
    result = {}
    def symbol(token, value):
        return token['type'] == 4 and token['payload'] == value

    def describe(tokens):
        kinds = []
        for token in tokens:
            kind = token['type']
            label = {0: 'float_literal', 1: 'string_literal', 2: 'command',
                     3: 'variable', 4: 'symbol', 5: 'unknown_5'}[kind]
            if kind == 3:
                label += '_type_%d' % token['variable_type']
            if label not in kinds:
                kinds.append(label)
        return {'start_offset': tokens[0]['offset'] if tokens else None,
                'end_offset': tokens[-1]['offset'] + tokens[-1]['byte_length'] if tokens else None,
                'token_kinds': kinds,
                'shape': kinds[0] if len(tokens) == 1 else 'expression' if tokens else 'empty'}

    for p in document['programs']:
        tokens = p['tokens']
        for i, token in enumerate(tokens):
            if token['type'] != 2:
                continue
            key = (p['index'], token['offset'])
            if i + 1 == len(tokens) or not symbol(tokens[i + 1], 40):
                result[key] = {'status': 'bare', 'arguments': []}
                continue
            stack = [41]
            args = []
            start = i + 2
            for j in range(start, len(tokens)):
                arg = tokens[j]
                if arg['type'] != 4:
                    continue
                value = arg['payload']
                if value in (40, 123):
                    stack.append({40: 41, 123: 125}[value])
                elif value in (41, 125):
                    if stack[-1] != value:
                        result[key] = {'status': 'mismatched', 'arguments': []}
                        break
                    stack.pop()
                    if not stack:
                        if j != start or args:
                            args.append(describe(tokens[start:j]))
                        result[key] = {'status': 'parenthesized', 'arguments': args}
                        break
                elif value == 44 and len(stack) == 1:
                    args.append(describe(tokens[start:j]))
                    start = j + 1
            else:
                result[key] = {'status': 'unclosed', 'arguments': []}
    return result


def argument_signatures(document):
    """Count syntactic arguments, preserving nested groups and bare commands."""
    from collections import Counter
    syntax = command_arguments(document)
    counts = {}
    for p in document['programs']:
        for token in p['tokens']:
            if token['type'] != 2:
                continue
            entry = syntax[(p['index'], token['offset'])]
            label = str(len(entry['arguments'])) if entry['status'] == 'parenthesized' else entry['status']
            counts.setdefault(token['command_id'], Counter())[label] += 1
    return {str(k): dict(v) for k, v in sorted(counts.items())}


if __name__=='__main__':sys.exit(main())
