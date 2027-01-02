"""Inspect SPT programs without treating heuristic pseudocode as source."""
import json
from pathlib import Path
from PySide6 import QtWidgets as W
from arika.formats import scripts


def show_script(parent, path, data):
    doc = scripts.parse(data)
    pseudo = scripts.decompile(data)
    analysis = scripts.disassemble(doc)
    structured = scripts.structured_listing(doc)
    commands = scripts.inspect_commands(doc)
    references = scripts.resource_candidates(analysis, (getattr(parent, 'm_virtual_files', None) or {}).keys())
    dialog = W.QDialog(parent)
    dialog.setWindowTitle(str(path))
    layout = W.QVBoxLayout(dialog)
    layout.addWidget(W.QLabel('%d programs | %d bytes | %d trailing bytes' %
                              (len(doc['programs']), len(data), len(doc['trailing_hex'])//2)))
    programs = W.QComboBox(dialog)
    for p in doc['programs']:
        programs.addItem('Program %d | %d tokens | %d variables' %
                         (p['index'], len(p['tokens']), p['variable_count']))
    layout.addWidget(programs)
    tabs = W.QTabWidget(dialog)
    raw = W.QPlainTextEdit()
    code = W.QPlainTextEdit()
    disassembly = W.QPlainTextEdit()
    evidence = W.QPlainTextEdit()
    expressions = W.QPlainTextEdit()
    for widget in (raw, code, disassembly, evidence, expressions):
        widget.setReadOnly(True)
        widget.setLineWrapMode(W.QPlainTextEdit.LineWrapMode.NoWrap)
    tabs.addTab(raw, 'Complete tokens / metadata')
    tabs.addTab(code, 'Heuristic pseudocode')
    tabs.addTab(disassembly, 'Disassembly')
    tabs.addTab(expressions, 'Structured expressions')
    tabs.addTab(evidence, 'Command / resource evidence')
    layout.addWidget(tabs)
    def select(index):
        if index < 0:
            return
        expressions.setPlainText('\n'.join(structured[index]['lines']))
        p = analysis['programs'][index]
        disassembly.setPlainText('\n'.join(
            '%08X  +%04X  %s  %s%s' % (t['file_offset'], t['offset'], t['bytes_hex'],
            t['label'], ' ENTRY '+str(t['entry_indices']) if t['entry_indices'] else '')
            for t in p['instructions']))
        evidence.setPlainText(json.dumps({
            'structure': {k:v for k,v in p.items() if k != 'instructions'},
            'registry': {k:v for k,v in commands.items() if k != 'commands'},
            'commands': [c for c in commands['commands'] if any(o['program']==index for o in c['occurrences'])],
            'resource_candidates': [r for r in references if r['program']==index]
        }, indent=2, ensure_ascii=False))
        raw.setPlainText(json.dumps(doc['programs'][index], indent=2, ensure_ascii=False))
        code.setPlainText('/* Interpretation only; not compilable source. */\n' +
                          '\n'.join(pseudo['programs'][index]['lines']))
    programs.currentIndexChanged.connect(select)
    select(0)
    registry_status = W.QLabel('Registry: EU beta reference (script build not inferred)')
    layout.addWidget(registry_status)
    choose_elf = W.QPushButton('Load matching ELF or arcade ROM ZIP...')
    layout.addWidget(choose_elf)
    def load_elf_registry():
        nonlocal commands
        name, _ = W.QFileDialog.getOpenFileName(dialog, 'Choose supported ELF or arcade ROM ZIP')
        if not name:
            return
        try:
            candidate = scripts.handler_registry(scripts.read_registry_source(name))
            commands = scripts.inspect_commands(doc, candidate)
        except (OSError, ValueError) as error:
            W.QMessageBox.warning(dialog, 'Registry unavailable', str(error))
            return
        registry_status.setText('Registry: %s (script build not inferred)' %
                                commands['registry_build'])
        select(programs.currentIndex())
    choose_elf.clicked.connect(load_elf_registry)
    search = W.QLineEdit()
    search.setPlaceholderText('Find in current tab')
    layout.addWidget(search)
    def find():
        widget = tabs.currentWidget()
        if search.text() and not widget.find(search.text()):
            cursor = widget.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            widget.setTextCursor(cursor)
            widget.find(search.text())
    search.returnPressed.connect(find)
    buttons = W.QHBoxLayout()
    layout.addLayout(buttons)
    def button(label, callback):
        b = W.QPushButton(label)
        buttons.addWidget(b)
        b.clicked.connect(callback)
    def save(body, suffix):
        name, _ = W.QFileDialog.getSaveFileName(dialog, 'Export script',
                                               Path(path).stem + suffix)
        if name:
            Path(name).write_bytes(body)
    def guarded(fn):
        try:
            fn()
        except Exception as error:
            W.QMessageBox.warning(dialog, 'Script operation failed', str(error))
    button('Export JSON', lambda: guarded(lambda: save(
        json.dumps(doc, indent=2, ensure_ascii=False).encode('utf-8'), '.json')))
    button('Export pseudocode', lambda: guarded(lambda: save(
        '\n\n'.join('/* Program %d */\n%s' % (p['index'], '\n'.join(p['lines']))
                    for p in pseudo['programs']).encode('utf-8'), '.txt')))
    def verify():
        if scripts.rebuild(doc) != data:
            raise ValueError('Round-trip differs from original')
        W.QMessageBox.information(dialog, 'Round-trip', 'Byte-identical rebuild verified.')
    button('Export analysis', lambda: guarded(lambda: save(json.dumps({'disassembly': analysis, 'structured_expressions': structured, 'commands': commands, 'resource_candidates': references}, indent=2, ensure_ascii=False).encode('utf-8'), '.analysis.json')))
    button('Verify round-trip', lambda: guarded(verify))
    def import_json():
        name, _ = W.QFileDialog.getOpenFileName(dialog, 'Import edited JSON', '', 'JSON (*.json)')
        if not name:
            return
        edited = json.loads(Path(name).read_text(encoding='utf-8'))
        if edited.get('source_sha256') != doc['source_sha256']:
            raise ValueError('JSON belongs to another source')
        if len(edited['programs']) != len(doc['programs']):
            raise ValueError('Program count changed')
        for a, b in zip(doc['programs'], edited['programs']):
            for field in ('size', 'entry_points', 'variable_count', 'bytecode_size'):
                if a[field] != b[field]:
                    raise ValueError('Program layout changed: ' + field)
        save(scripts.rebuild(edited), '.spt')
    button('Import JSON / export SPT', lambda: guarded(import_json))
    button('Close', dialog.accept)
    dialog.resize(1000, 700)
    dialog.exec()
