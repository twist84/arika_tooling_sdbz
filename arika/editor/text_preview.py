"""Edit text resources without silently changing their encoding."""
from pathlib import Path
from PySide6 import QtWidgets as W


def decode_text(data):
    for encoding in ('utf-8', 'shift_jis', 'cp932'):
        try:
            text = data.decode(encoding)
            if text.encode(encoding) == data:
                return text, encoding
        except UnicodeError:
            continue
    raise ValueError('Text cannot be decoded losslessly')


def encode_text(original, edited, encoding, data):
    normalized = original.replace('\r\n', '\n').replace('\r', '\n')
    if edited == normalized:
        return data
    endings = set()
    if '\r\n' in original:
        endings.add('\r\n')
    rest = original.replace('\r\n', '')
    if '\r' in rest:
        endings.add('\r')
    if '\n' in rest:
        endings.add('\n')
    if len(endings) > 1:
        raise ValueError('Mixed line endings: edited export would not preserve them')
    newline = next(iter(endings), '\n')
    return edited.replace('\n', newline).encode(encoding, errors='strict')


def show_text(parent, path, data):
    original, encoding = decode_text(data)
    dialog = W.QDialog(parent)
    dialog.setWindowTitle(str(path))
    layout = W.QVBoxLayout(dialog)
    layout.addWidget(W.QLabel('%s | %d bytes | %s' %
                              (encoding, len(data), 'CRLF' if '\r\n' in original else 'Text')))
    editor = W.QPlainTextEdit(dialog)
    editor.setPlainText(original.replace('\r\n', '\n').replace('\r', '\n'))
    layout.addWidget(editor)
    status = W.QLabel('Edits are exported to a separate file; archive remains unchanged.')
    layout.addWidget(status)
    buttons = W.QDialogButtonBox(dialog)
    save = buttons.addButton('Save as...', W.QDialogButtonBox.ButtonRole.ActionRole)
    reset = buttons.addButton('Reset', W.QDialogButtonBox.ButtonRole.ResetRole)
    buttons.addButton(W.QDialogButtonBox.StandardButton.Close)
    layout.addWidget(buttons)
    def export():
        try:
            output = encode_text(original, editor.toPlainText(), encoding, data)
            name, _ = W.QFileDialog.getSaveFileName(dialog, 'Export text', Path(path).name,
                                                   'Text (*.txt);;All files (*)')
            if name:
                Path(name).write_bytes(output)
                status.setText('Exported %d bytes' % len(output))
        except (ValueError, UnicodeError, OSError) as error:
            W.QMessageBox.warning(dialog, 'Export failed', str(error))
    save.clicked.connect(export)
    reset.clicked.connect(lambda: editor.setPlainText(original.replace('\r\n', '\n').replace('\r', '\n')))
    def close():
        if editor.toPlainText() != original.replace('\r\n', '\n').replace('\r', '\n'):
            if W.QMessageBox.question(dialog, 'Close editor', 'Close and discard the editing buffer?') != W.QMessageBox.StandardButton.Yes:
                return
        dialog.accept()
    buttons.rejected.connect(close)
    dialog.resize(800, 600)
    dialog.exec()
