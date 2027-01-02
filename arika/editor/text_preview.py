"""Edit text resources without silently changing their encoding."""
from pathlib import Path
from PySide6 import QtWidgets as W, QtGui as G, QtCore as C
from arika.formats import ffon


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
    add_game_font_preview(parent, dialog, layout, editor)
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

def add_game_font_preview(parent, dialog, layout, editor):
    controls = W.QHBoxLayout()
    fonts = W.QComboBox(dialog)
    fonts.addItem('System font', None)
    for name, data in (getattr(parent, 'm_virtual_files', None) or {}).items():
        if data and data[:4] == b'FFON':
            fonts.addItem(str(name), data)
    controls.addWidget(fonts)
    browse = W.QPushButton('Load game font...')
    controls.addWidget(browse)
    scale = W.QSpinBox()
    scale.setRange(1, 3)
    scale.setPrefix('Scale ')
    controls.addWidget(scale)
    layout.addLayout(controls)
    preview = W.QListView(dialog)
    preview.setUniformItemSizes(True)
    preview.setModel(C.QStringListModel(preview))
    preview.hide()
    layout.addWidget(preview)

    class GlyphDelegate(W.QStyledItemDelegate):
        def __init__(self, font, data):
            super().__init__(preview)
            self.font, self.data, self.cache = font, data, {}

        def sizeHint(self, option, index):
            return C.QSize(100, self.font.height * scale.value() + 4)

        def paint(self, painter, option, index):
            painter.save()
            try:
                painter.setClipRect(option.rect)
                x, y = option.rect.x()+2, option.rect.y()+2
                w, h = self.font.width*scale.value(), self.font.height*scale.value()
                for ch in index.data():
                    if x >= option.rect.right():
                        break
                    gid = ffon._char_to_glyph_id(self.font, ch)
                    if gid:
                        if gid not in self.cache:
                            img = ffon.decode_glyph(self.data, self.font.glyph_offset(gid-1),
                                                   self.font.width, self.font.height, self.font.row_stride)
                            self.cache[gid] = ffon.image_to_qpixmap(img)
                        painter.drawPixmap(C.QRect(x,y,w,h), self.cache[gid])
                    elif not ch.isspace():
                        painter.setPen(G.QColor('#e6b65c'))
                        painter.drawText(C.QRect(x,y,w,h), C.Qt.AlignmentFlag.AlignCenter, ch)
                    x += w
            finally:
                painter.restore()

    def refresh():
        preview.model().setStringList(editor.toPlainText().split('\n'))
    def choose():
        data = fonts.currentData()
        if data is None:
            preview.hide()
            return
        try:
            font = ffon.parse_ffon(data)
            preview.setItemDelegate(GlyphDelegate(font, data))
            refresh()
            preview.show()
        except Exception as error:
            preview.hide()
            W.QMessageBox.warning(dialog, 'Game font', str(error))
    def load():
        name, _ = W.QFileDialog.getOpenFileName(dialog, 'Load game font', '', 'FFON (*.fon);;All files (*)')
        if name:
            try:
                data = Path(name).read_bytes()
                ffon.parse_ffon(data)
                fonts.addItem(Path(name).name, data)
                fonts.setCurrentIndex(fonts.count()-1)
            except (OSError, ValueError) as error:
                W.QMessageBox.warning(dialog, 'Game font', str(error))
    browse.clicked.connect(load)
    fonts.currentIndexChanged.connect(choose)
    scale.valueChanged.connect(lambda: (preview.doItemsLayout(), preview.viewport().update()))
    editor.textChanged.connect(refresh)
    if fonts.count() > 1:
        fonts.setCurrentIndex(1)
