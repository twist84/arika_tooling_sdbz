"""Inspect SPT programs without treating heuristic pseudocode as source."""
import json
import re
from pathlib import Path
from PySide6 import QtWidgets as W, QtGui as G, QtCore as C
from arika.formats import scripts


class SourceGutter(W.QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event):
        editor = self.editor
        painter = G.QPainter(self)
        painter.fillRect(event.rect(), editor.palette().alternateBase())
        painter.setPen(editor.palette().text().color())
        block = editor.firstVisibleBlock()
        top = editor.blockBoundingGeometry(block).translated(editor.contentOffset()).top()
        while block.isValid() and top <= event.rect().bottom():
            height = editor.blockBoundingRect(block).height()
            if block.isVisible() and top + height >= event.rect().top():
                painter.drawText(0, int(top), self.width()-5, editor.fontMetrics().height(),
                                 C.Qt.AlignmentFlag.AlignRight, str(block.blockNumber()+1))
            block = block.next()
            top += height


class SourceEdit(W.QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.research_tooltips = {}
        self.gutter = SourceGutter(self)
        self.blockCountChanged.connect(self.update_gutter_width)
        self.updateRequest.connect(self.update_gutter)
        self.update_gutter_width()

    def viewportEvent(self, event):
        if event.type() == C.QEvent.Type.ToolTip and self.research_tooltips:
            cursor = self.cursorForPosition(event.pos())
            line = cursor.block().text()
            column = cursor.positionInBlock()
            for match in re.finditer(r'\b[a-z_][a-z0-9_]*\b(?=\s*\()', line):
                if match.start() <= column < match.end():
                    tip = self.research_tooltips.get(match.group())
                    if tip:
                        W.QToolTip.showText(event.globalPos(), tip, self.viewport())
                        return True
            W.QToolTip.hideText()
            event.ignore()
            return True
        return super().viewportEvent(event)

    def gutter_width(self):
        return 10 + self.fontMetrics().horizontalAdvance('9') * len(str(max(1, self.blockCount())))

    def update_gutter_width(self):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)
        self.position_gutter()

    def position_gutter(self):
        rect = self.contentsRect()
        self.gutter.setGeometry(rect.left(), rect.top(), self.gutter_width(), rect.height())

    def update_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_gutter_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'gutter'):
            self.position_gutter()


class SourceHighlighter(G.QSyntaxHighlighter):
    """Highlight SPT1 directives without interpreting command semantics."""
    def __init__(self, document, palette):
        super().__init__(document)
        self.directive = G.QTextCharFormat()
        self.directive.setForeground(palette.highlight().color())
        self.directive.setFontWeight(G.QFont.Weight.Bold)
        self.operand = G.QTextCharFormat()
        self.operand.setFontItalic(True)
        self.raw = G.QTextCharFormat()
        self.raw.setForeground(palette.placeholderText().color())

    def highlightBlock(self, text):
        match = re.match(r'\s*(SPT1|program|end|trailer|label|branch|float|string|variable|symbol|command|token)\b', text)
        if not match:
            return
        self.setFormat(match.start(1), len(match.group(1)), self.directive)
        op = match.group(1)
        if op == 'token':
            self.setFormat(match.end(), len(text)-match.end(), self.raw)
        elif op in ('string', 'symbol', 'label', 'branch', 'program'):
            self.setFormat(match.end(), len(text)-match.end(), self.operand)


class DecompiledHighlighter(G.QSyntaxHighlighter):
    """Highlight reconstructed C++-style source without asserting native types."""
    def __init__(self, document, palette):
        super().__init__(document)
        self.rules = []
        # A single lexical pass prevents comment and keyword patterns from
        # recoloring quoted script literals (including paths containing //).
        dark = palette.base().color().lightness() < 128
        colors = {
            'comment': ('#8A9BA8', '#52616B'),
            'string': ('#CE9178', '#A31515'),
            'keyword': ('#82AAFF', '#174EA6'),
            'program': ('#4EC9B0', '#087F70'),
            'lifecycle': ('#DCDCAA', '#795E26'),
            'variable': ('#9CDCFE', '#005A9C'),
            'number': ('#B5CEA8', '#397300'),
            'call': ('#DCDCAA', '#795E26'),
        }
        patterns = (
            ('comment', r'//.*|/\*.*?\*/', palette.placeholderText().color(), False),
            ('string', r'"(?:\\.|[^"\\])*"', palette.link().color(), False),
            ('keyword', r'\b(?:struct|void|float|string|type2|if|else|return)\b', palette.highlight().color(), True),
            ('program', r'\bprogram_\d+\b', palette.highlight().color(), True),
            ('lifecycle', r'\b(?:initialize|begin|update|end)_proc\b(?=\s*\()', palette.highlight().color(), True),
            ('variable', scripts.PSEUDO_VARIABLE_PATTERN, palette.text().color(), True),
            ('number', r'\b(?:\d+(?:\.\d*)?(?:[eE][+-]?\d+)?f|0x[0-9a-fA-F]+)\b', palette.link().color(), False),
            ('call', r'\b[a-z_][a-z0-9_]*\b(?=\s*\()', palette.link().color(), False),
        )
        self.formats = {}
        for name, pattern, color, bold in patterns:
            fmt = G.QTextCharFormat()
            fmt.setForeground(G.QColor(colors[name][0 if dark else 1]))
            if bold:
                fmt.setFontWeight(G.QFont.Weight.Bold)
            self.formats[name] = fmt
        self.lexical_pattern = re.compile('|'.join(
            '(?P<%s>%s)' % (name, pattern) for name, pattern, _, _ in patterns))

    def highlightBlock(self, text):
        for match in self.lexical_pattern.finditer(text):
            # Qt positions are UTF-16 code units, not Python code points.
            start = len(text[:match.start()].encode('utf-16-le', errors='surrogatepass')) // 2
            length = len(match.group().encode('utf-16-le', errors='surrogatepass')) // 2
            self.setFormat(start, length, self.formats[match.lastgroup])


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
    operands = W.QPlainTextEdit()
    for widget in (raw, code, disassembly, evidence, expressions, operands):
        widget.setReadOnly(True)
        widget.setLineWrapMode(W.QPlainTextEdit.LineWrapMode.NoWrap)
    comparison = W.QSplitter(C.Qt.Orientation.Horizontal)
    compare_code = SourceEdit()
    compare_raw = SourceEdit()
    for widget in (compare_code, compare_raw):
        widget.setReadOnly(True)
        widget.setLineWrapMode(W.QPlainTextEdit.LineWrapMode.NoWrap)
        widget.setFont(G.QFontDatabase.systemFont(G.QFontDatabase.SystemFont.FixedFont))
    highlighters = [DecompiledHighlighter(widget.document(), widget.palette())
                    for widget in (code, compare_code)]
    # Highlight numeric command IDs in both panes. This is an ID match,
    # not an assertion that repeated occurrences share a bytecode offset.
    def highlight_command(origin, target, pattern, target_pattern):
        match = re.search(pattern, origin.textCursor().block().text())
        selections = []
        if match:
            cid = match.group(1)
            block = target.document().firstBlock()
            while block.isValid():
                if re.search(target_pattern % re.escape(cid), block.text()):
                    selection = W.QTextEdit.ExtraSelection()
                    selection.cursor = G.QTextCursor(block)
                    selection.format.setBackground(target.palette().highlight())
                    selection.format.setForeground(target.palette().highlightedText())
                    selection.format.setProperty(G.QTextFormat.Property.FullWidthSelection, True)
                    selections.append(selection)
                block = block.next()
        target.setExtraSelections(selections)

    compare_code.cursorPositionChanged.connect(lambda: highlight_command(
        compare_code, compare_raw, r'\bcommand_(\d+)\b', r'\bCOMMAND %s\b'))
    compare_raw.cursorPositionChanged.connect(lambda: highlight_command(
        compare_raw, compare_code, r'\bCOMMAND (\d+)\b', r'\bcommand_%s\b'))
    comparison.setToolTip('Matching command IDs are highlighted; repeated occurrences may all match.')
    comparison.addWidget(compare_code)
    comparison.addWidget(compare_raw)
    comparison.setSizes([600, 600])
    tabs.addTab(raw, 'Complete tokens / metadata')
    tabs.addTab(code, 'Heuristic pseudocode')
    tabs.addTab(disassembly, 'Disassembly')
    tabs.addTab(comparison, 'Source / disassembly')
    tabs.addTab(expressions, 'Structured expressions')
    tabs.addTab(operands, 'Command operands')
    tabs.addTab(evidence, 'Command / resource evidence')
    layout.addWidget(tabs)
    def command_name(cid):
        entry = next((c for c in commands['commands'] if c['command_id'] == cid), {})
        if entry.get('label'):
            return entry['label']
        if entry.get('provisional_label'):
            return entry['provisional_label'] + ' [provisional]'
        return 'unknown'

    def instruction_label(instruction):
        label = instruction['label']
        if label.startswith('COMMAND '):
            cid = int(label.split()[1])
            return label + ' | ' + command_name(cid)
        return label

    def select(index):
        if index < 0:
            return
        expressions.setPlainText('\n'.join(structured[index]['lines']))
        p = analysis['programs'][index]
        disassembly.setPlainText('\n'.join(
            '%08X  +%04X  %s  %s%s' % (t['file_offset'], t['offset'], t['bytes_hex'],
            instruction_label(t), ' ENTRY '+str(t['entry_indices']) if t['entry_indices'] else '')
            for t in p['instructions']))
        operand_lines = ['Observed argument syntax only; not native parameter types.', '']
        for command in commands['commands']:
            cid = command['command_id']
            for occurrence in command['occurrences']:
                if occurrence['program'] != index:
                    continue
                syntax = occurrence['syntax']
                operand_lines.append('+%04X | COMMAND %d | %s | %s' %
                                     (occurrence['offset'], cid, command_name(cid), syntax['status']))
                for position, arg in enumerate(syntax['arguments'], 1):
                    span = ('+%04X..+%04X' % (arg['start_offset'], arg['end_offset'])
                            if arg['start_offset'] is not None else 'empty')
                    operand_lines.append('    %d: %s | %s | %s' %
                                         (position, arg['shape'], span, ', '.join(arg['token_kinds'])))
        operands.setPlainText('\n'.join(operand_lines))
        evidence.setPlainText(json.dumps({
            'structure': {k:v for k,v in p.items() if k != 'instructions'},
            'registry': {k:v for k,v in commands.items() if k != 'commands'},
            'commands': [c for c in commands['commands'] if any(o['program']==index for o in c['occurrences'])],
            'resource_candidates': [r for r in references if r['program']==index]
        }, indent=2, ensure_ascii=False))
        raw.setPlainText(json.dumps(doc['programs'][index], indent=2, ensure_ascii=False))
        code.setPlainText('/* Interpretation only; not compilable source. */\n' +
                          '\n'.join(pseudo['programs'][index]['lines']))
        compare_code.setPlainText('\n'.join(pseudo['programs'][index]['lines']))
        compare_raw.setPlainText(disassembly.toPlainText())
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
        if widget is comparison:
            widget = compare_raw if compare_raw.hasFocus() else compare_code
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
            if Path(name).resolve() == Path(path).resolve():
                raise ValueError('Choose an output distinct from the source')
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
        save(scripts.validate_edited_script(data, edited), '.edited.spt')
    button('Import JSON / export SPT', lambda: guarded(import_json))
    def import_relocated_json():
        options = W.QDialog(dialog)
        options.setWindowTitle('Experimental relocated JSON import')
        form = W.QVBoxLayout(options)
        form.addWidget(W.QLabel(
            'Import literal changes using the original JSON layout and source hash.\n'
            'CP932 strings may resize; unsupported payloads block relocation.'))
        forward = W.QCheckBox('Allow experimental command 12-14 forward-reference relocation')
        form.addWidget(forward)
        controls = W.QDialogButtonBox(
            W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(options.accept)
        controls.rejected.connect(options.reject)
        form.addWidget(controls)
        if not options.exec():
            return
        name, _ = W.QFileDialog.getOpenFileName(dialog, 'Import edited JSON', '', 'JSON (*.json)')
        if not name:
            return
        edited = json.loads(Path(name).read_text(encoding='utf-8'))
        candidate = scripts.validate_relocated_json(
            data, edited, allow_forward_references=forward.isChecked())
        answer = W.QMessageBox.question(
            dialog, 'Validated relocated script',
            'Size change: %+d bytes. Export to a separate file?' % (len(candidate) - len(data)))
        if answer == W.QMessageBox.StandardButton.Yes:
            save(candidate, '.relocated.spt')
    button('Import relocated JSON...', lambda: guarded(import_relocated_json))
    def edit_literals(command_offset=None):
        index = programs.currentIndex()
        rows = scripts.literal_entries(doc, index)
        if command_offset is not None:
            syntax = scripts.command_arguments(doc)[(index, command_offset)]
            spans = [(a['start_offset'], a['end_offset']) for a in syntax['arguments']
                     if a['start_offset'] is not None]
            rows = [row for row in rows if any(start <= row['offset'] < end
                                               for start, end in spans)]
        if not rows:
            W.QMessageBox.information(dialog, 'Edit literals', 'No literals in this program.')
            return
        editor = W.QDialog(dialog)
        editor.setWindowTitle('Edit literals: program %d' % index)
        form = W.QVBoxLayout(editor)
        form.addWidget(W.QLabel('Fixed-size by default. Argument context is syntactic, not a runtime type check.'))
        resize_strings = W.QCheckBox('Experimental: allow CP932 string resizing')
        forward_refs = W.QCheckBox('Experimental: relocate command 12-14 forward references')
        forward_refs.setEnabled(False)
        resize_strings.toggled.connect(forward_refs.setEnabled)
        form.addWidget(resize_strings)
        form.addWidget(forward_refs)
        form.addWidget(W.QLabel('Unsupported command payloads and unknown tokens block resizing.'))
        choices = W.QComboBox(editor)
        for row in rows:
            context = row['argument']
            label = '+%04X | %s | %d bytes' % (row['offset'], row['kind'], row['payload_bytes'])
            if context:
                label += ' | command %d (%s), argument %d' % (context['command_id'], command_name(context['command_id']), context['position'])
            choices.addItem(label)
        form.addWidget(choices)
        value = W.QLineEdit(editor)
        form.addWidget(value)
        status = W.QLabel('No staged edits.')
        form.addWidget(status)
        staged = {}
        def build(proposal):
            if not resize_strings.isChecked():
                return scripts.apply_literal_edits(data, proposal)
            # Apply fixed-width floats first; original string offsets remain valid.
            kinds = {(index, row['offset']): row['kind'] for row in rows}
            floats = {key: val for key, val in proposal.items() if kinds[key] == 'float32'}
            strings = {key: val for key, val in proposal.items() if kinds[key] == 'CP932'}
            base = scripts.apply_literal_edits(data, floats)
            return scripts.apply_relocated_string_edits(
                base, strings, allow_forward_references=forward_refs.isChecked())
        def refresh(i):
            row = rows[i]
            value.setText(staged.get((index, row['offset']), row['value']))
        choices.currentIndexChanged.connect(refresh)
        refresh(0)
        def stage():
            row = rows[choices.currentIndex()]
            key = (index, row['offset'])
            proposal = dict(staged)
            if value.text() == row['value']:
                proposal.pop(key, None)
            else:
                proposal[key] = value.text()
            candidate = build(proposal)
            staged.clear()
            staged.update(proposal)
            status.setText('%d staged edits | size change %+d bytes. Export revalidates.' %
                           (len(staged), len(candidate) - len(data)))
        def run(fn):
            try:
                fn()
            except Exception as error:
                W.QMessageBox.warning(editor, 'Literal edit rejected', str(error))
        controls = W.QHBoxLayout()
        form.addLayout(controls)
        for title, fn in (
                ('Stage value', stage),
                ('Export staged SPT', lambda: save(build(staged), '.edited.spt')),
                ('Close', editor.accept)):
            control = W.QPushButton(title)
            controls.addWidget(control)
            control.clicked.connect(lambda checked=False, fn=fn: run(fn))
        editor.resize(710, 300)
        editor.exec()
    def edit_command_arguments():
        index = programs.currentIndex()
        entries = sorted((o['offset'], c['command_id'])
                         for c in commands['commands'] for o in c['occurrences']
                         if o['program'] == index and o['syntax']['arguments'])
        if not entries:
            W.QMessageBox.information(dialog, 'Edit arguments', 'No parsed command arguments.')
            return
        labels = ['+%04X | COMMAND %d | %s' % (offset, cid, command_name(cid))
                  for offset, cid in entries]
        selected, ok = W.QInputDialog.getItem(
            dialog, 'Edit command arguments', 'Select command occurrence', labels, 0, False)
        if ok:
            edit_literals(entries[labels.index(selected)][0])
    button('Edit command arguments...', lambda: guarded(edit_command_arguments))
    button('Edit literals...', lambda: guarded(edit_literals))
    def edit_source():
        editor = W.QDialog(dialog)
        editor.setWindowTitle('SPT source editor (whole bundle)')
        form = W.QVBoxLayout(editor)
        form.addWidget(W.QLabel('Editable SPT1 assembly. Guarded compilation; original remains unchanged.'))
        forward = W.QCheckBox('Allow experimental forward branch relocation')
        form.addWidget(forward)
        source = SourceEdit()
        source.setLineWrapMode(W.QPlainTextEdit.LineWrapMode.NoWrap)
        highlighter = SourceHighlighter(source.document(), source.palette())
        source.setPlainText(scripts.export_source(data, readable=True, symbolic_entries=True))
        form.addWidget(source)
        assistance = W.QLabel()
        assistance.setWordWrap(True)
        form.addWidget(assistance)
        registry = {entry['command_id']: entry for entry in commands['commands']}
        def describe_command():
            line = source.textCursor().block().text().strip()
            match = re.match(r'(?:command|branch)\s+(\d+)\b', line)
            if not match:
                assistance.setText('Select a command or branch line for observed operand evidence.')
                return
            cid = int(match.group(1))
            entry = registry.get(cid, {})
            shapes = sorted({', '.join(arg['shape'] for arg in occurrence['syntax']['arguments'])
                             or '(none)' for occurrence in entry.get('occurrences', [])
                             if occurrence['syntax']['status'] in ('bare', 'parenthesized')})
            assistance.setText('Command %d | %s | Observed operands: %s' %
                               (cid, command_name(cid), '; '.join(shapes) or 'unavailable'))
        source.cursorPositionChanged.connect(describe_command)
        source.textChanged.connect(describe_command)
        describe_command()
        status = W.QLabel('Not validated.')
        form.addWidget(status)
        def invalidate():
            source.setExtraSelections([])
            status.setText('Not validated. Export revalidates current source.')
        source.textChanged.connect(invalidate)
        forward.toggled.connect(invalidate)
        def build():
            return scripts.compile_source_edit(
                data, source.toPlainText(), allow_forward_references=forward.isChecked())
        def validate():
            candidate = build()
            status.setText('Validated | %d bytes | change %+d | %s' %
                           (len(candidate), len(candidate)-len(data),
                            'byte-identical' if candidate == data else 'modified'))
        def insert_command():
            choices = sorted(registry)
            if not choices:
                W.QMessageBox.information(editor, 'Insert command', 'No observed commands in this script.')
                return
            picker = W.QDialog(editor)
            picker.setWindowTitle('Insert observed command')
            layout = W.QVBoxLayout(picker)
            search = W.QLineEdit()
            search.setPlaceholderText('Search command ID or name')
            layout.addWidget(search)
            results = W.QListWidget()
            layout.addWidget(results)
            def refresh():
                results.clear()
                query = search.text().casefold()
                for cid in choices:
                    label = '%d | %s' % (cid, command_name(cid))
                    if query in label.casefold():
                        item = W.QListWidgetItem(label)
                        results.addItem(item)
                if results.count():
                    results.setCurrentRow(0)
            search.textChanged.connect(refresh)
            refresh()
            controls = W.QDialogButtonBox(
                W.QDialogButtonBox.StandardButton.Ok | W.QDialogButtonBox.StandardButton.Cancel)
            controls.accepted.connect(picker.accept)
            controls.rejected.connect(picker.reject)
            results.itemDoubleClicked.connect(lambda item: picker.accept())
            layout.addWidget(controls)
            if picker.exec() and results.currentItem():
                cid = int(results.currentItem().text().split('|', 1)[0])
                cursor = source.textCursor()
                cursor.clearSelection()
                cursor.movePosition(G.QTextCursor.MoveOperation.EndOfBlock)
                cursor.insertText('\ncommand %d' % cid)
                source.setTextCursor(cursor)
                source.setFocus()
        def load():
            name, _ = W.QFileDialog.getOpenFileName(editor, 'Import SPT source', '', 'Text (*.txt *.spt1);;All files (*)')
            if name:
                source.setPlainText(Path(name).read_text(encoding='utf-8'))
        def reset():
            if W.QMessageBox.question(editor, 'Reset source', 'Discard current source edits?') == W.QMessageBox.StandardButton.Yes:
                source.setPlainText(scripts.export_source(
                    data, readable=True, symbolic_entries=True,
                    symbolic_branches=forward.isChecked()))
        def run(fn):
            try:
                fn()
            except Exception as error:
                status.setText('Operation failed: ' + str(error))
                source.setExtraSelections([])
                match = re.match(r'line (\d+):', str(error))
                if match:
                    block = source.document().findBlockByNumber(int(match.group(1)) - 1)
                    if block.isValid():
                        cursor = G.QTextCursor(block)
                        source.setTextCursor(cursor)
                        source.centerCursor()
                        selection = W.QTextEdit.ExtraSelection()
                        selection.cursor = cursor
                        selection.format.setBackground(source.palette().highlight())
                        selection.format.setForeground(source.palette().highlightedText())
                        selection.format.setProperty(G.QTextFormat.Property.FullWidthSelection, True)
                        source.setExtraSelections([selection])
                W.QMessageBox.warning(editor, 'Source operation failed', str(error))
                source.setFocus()
        controls = W.QHBoxLayout()
        form.addLayout(controls)
        for title, fn in (
                ('Insert command...', insert_command),
                ('Import source', load),
                ('Reset / regenerate', reset),
                ('Export source', lambda: save(source.toPlainText().encode('utf-8'), '.spt1')),
                ('Validate', validate),
                ('Export SPT', lambda: save(build(), '.source-edited.spt')),
                ('Close', editor.accept)):
            control = W.QPushButton(title)
            controls.addWidget(control)
            control.clicked.connect(lambda checked=False, fn=fn: run(fn))
        editor.resize(1000, 700)
        editor.exec()
    button('Edit source...', lambda: guarded(edit_source))
    button('Close', dialog.accept)
    dialog.resize(1000, 700)
    dialog.exec()
