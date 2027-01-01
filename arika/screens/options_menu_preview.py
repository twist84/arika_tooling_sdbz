"""Shows the native options menu and ranking inside the Main menu tab.

`c_options_menu_view` paints it with textures from an opened archive and
`c_options_menu_bar` runs it from the keyboard and the tab's buttons.

Everything is decoded in memory from the user's own files; nothing here ships
game artwork. Coordinates are the menu's 512x448 space.
"""
import math

from PIL import Image
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.formats import ffon as arika_ffon
from arika.screens.controller import MENU as PAD_MENU, taken
from arika.screens.memory_card_preview import (
    c_card_slots, c_dialog_host, c_save_store)
from arika.screens.native_fight_gauges import TEXTURES as GAUGE_TEXTURES
from arika.screens.native_options_data import FONT_FILE, TEXTURES
from arika.screens.native_options_menu import (
    FONT_CELL, c_native_options_screen)
from arika.screens.native_ranking import TEXTURES as RANKING_TEXTURES

# Where each anchor sits in a sprite, as fractions of its size (0x49A7C0).
ANCHORS = {0: (0.5, 0.5), 1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
           4: (0.0, 0.5), 5: (1.0, 0.5), 6: (0.0, 1.0), 7: (0.5, 1.0),
           8: (1.0, 1.0)}
SCREEN = C.QRectF(0, 0, 512, 448)


def _decode(data, index):
    from arika.formats.dat import container, tim2_rgba
    chunk = container(data)['chunks'][index]
    body = data[chunk['offset']:chunk['offset'] + chunk['size']]
    if body[32:36] != b'TIM2':
        raise ValueError('image %d is not a TIM2 picture' % index)
    width, height, rgba = tim2_rgba(body[32:])
    return G.QPixmap.fromImage(G.QImage(
        rgba, width, height, width * 4,
        G.QImage.Format.Format_RGBA8888).copy())


# Names in a save are in code page 932, which calls a few signs otherwise.
OF_SAVES = str.maketrans('\uff0d\uff5e\u2225\uffe0\uffe1\uffe2\ufffd',
                         '\u2212\u301c\u2016\xa2\xa3\xac\uff1f')


FIRST_KANJI, LEFT_OUT = 16, 9


def _glyph(font, character):
    """Glyph number of a character; the map's pages are JIS rows.

    Nothing is in the nine rows before the kanji, and the map leaves them out.
    The font of the arcade disc leaves out seven, and has narrow kana first.
    """
    if ord(character) < 0x80:
        return arika_ffon._char_to_glyph_id(font, character)
    code = character.translate(OF_SAVES).encode('euc_jp', 'ignore')
    if len(code) != 2 or code[0] < 0xA1:            # it is in no row
        return 0
    row, cell = (value - 0xA0 for value in code)
    page = row if row < FIRST_KANJI else row - LEFT_OUT
    if font.flags & arika_ffon.ARCADE_LETTERS:
        page += 1 if row < FIRST_KANJI else 3
    slot = page * font.columns_per_page + cell
    return font.char_map[slot] if slot < len(font.char_map) else 0


# The skill tree rolls behind two strips that repeat the edge of its panel. The
# original draws them first and all but transparent, so that only their depth
# counts and the edge stays as it was. Drawn from far to near, they have to
# paint that edge again.
MASK = 'custom45', 0.03
ADDED = {'ball light'}                  # light that is added to what is there


class c_options_menu_view:
    """Textures and font of these screens, and how to paint their commands."""

    def __init__(self, textures=None):
        self.m_wanted = textures if textures is not None else (
            TEXTURES | RANKING_TEXTURES | GAUGE_TEXTURES)
        self.load_archive_assets({})

    def load_archive_assets(self, virtual_files):
        """Take these screens' files from an archive; return what is missing."""
        files = {name.replace('\\', '/').lower().lstrip('/'): data
                 for name, data in virtual_files.items()
                 if name.lower().endswith(('.pix', '.fon'))}
        self.m_textures, self.m_tints, self.m_words = {}, {}, {}
        self.m_font = self.m_font_data = None
        self.m_errors = []
        for slot, (path, index) in self.m_wanted.items():
            try:
                self.m_textures[slot] = _decode(files[path], index)
            except (KeyError, IndexError, ValueError, RuntimeError):
                self.m_errors.append(path)
        try:
            self.m_font_data = files[FONT_FILE]
            self.m_font = arika_ffon.parse_ffon(self.m_font_data)
        except (KeyError, ValueError):
            self.m_errors.append(FONT_FILE)
        return tuple(dict.fromkeys(self.m_errors))

    def writes(self):
        """Has it a font? Pictures that are missing are left out."""
        return self.m_font is not None

    def ready(self):
        return not self.m_errors

    def paint(self, painter, commands, fade=0.0, smooth=True, white=False,
              above=(), picture=None):
        """Background, sprites from far to near, the fade, then text.

        Text is not covered: it fades by its own colour (0x41A2FC). `above` are
        the commands of a dialog, which lies above the fade, and `picture` lies
        below everything but the sprites at depth 0, the background.
        """
        painter.save()
        painter.setRenderHint(
            G.QPainter.RenderHint.SmoothPixmapTransform, smooth)
        background = self.m_textures.get('background')
        if background is not None:
            painter.drawPixmap(SCREEN, background, SCREEN)
        sprites = [entry for entry in commands if entry[0] == 'sprite']
        for entry in sorted(sprites, key=lambda entry: entry[4]):
            if picture is not None and entry[4] > 0:
                painter.drawImage(SCREEN, picture)
                picture = None
            self._sprite(painter, *entry[1:])
        if picture is not None:
            painter.drawImage(SCREEN, picture)
        if fade > 0.0:
            shade = float(white)
            painter.fillRect(SCREEN, G.QColor.fromRgbF(
                shade, shade, shade, min(1.0, fade)))
        for entry in commands:
            if entry[0] == 'text':
                self._text(painter, *entry[1:])
        for entry in sorted(above, key=lambda entry: (
                entry[0] == 'text', entry[4] if entry[0] == 'sprite' else 0)):
            (self._sprite if entry[0] == 'sprite' else self._text)(
                painter, *entry[1:])
        painter.restore()

    def _tinted(self, key, pixmap, color):
        """The picture multiplied by a colour, as the console does."""
        if tuple(color[:3]) == (1.0, 1.0, 1.0):
            return pixmap
        key = (key, tuple(color[:3]))
        if key not in self.m_tints:
            image = pixmap.toImage().convertToFormat(
                G.QImage.Format.Format_ARGB32_Premultiplied)
            painter = G.QPainter(image)
            painter.setCompositionMode(
                G.QPainter.CompositionMode.CompositionMode_Multiply)
            painter.fillRect(image.rect(), G.QColor.fromRgbF(*color[:3]))
            painter.setCompositionMode(
                G.QPainter.CompositionMode.CompositionMode_DestinationIn)
            painter.drawPixmap(0, 0, pixmap)
            painter.end()
            self.m_tints[key] = G.QPixmap.fromImage(image)
        return self.m_tints[key]

    def _sprite(self, painter, texture, x, y, _depth, source, color, scale,
                angle, anchor):
        pixmap = self.m_textures.get(texture)
        if pixmap is None:
            return
        left, top, right, bottom = source
        width, height = abs(right - left), abs(bottom - top)
        painter.save()
        painter.translate(x, y)
        if angle:
            painter.rotate(-math.degrees(angle))  # 0x2FD4A0 negates it
        painter.scale(*scale)
        across, down = ANCHORS[anchor]
        painter.translate(-across * width, -down * height)
        if right < left or bottom < top:
            flip_x, flip_y = right < left, bottom < top
            painter.translate(width * flip_x, height * flip_y)
            painter.scale(-1 if flip_x else 1, -1 if flip_y else 1)
        painter.setOpacity(1.0 if (texture, color[3]) == MASK else color[3])
        if texture in ADDED:
            painter.setCompositionMode(
                G.QPainter.CompositionMode.CompositionMode_Plus)
        painter.drawPixmap(
            C.QRectF(0, 0, width, height), self._tinted(texture, pixmap, color),
            C.QRectF(min(left, right), min(top, bottom), width, height))
        painter.restore()

    def word(self, text):
        return None if self.m_font is None else self._word(text)

    def _word(self, text):
        """One line in the font's own size: half cells for ASCII."""
        if text not in self.m_words:
            cell = int(FONT_CELL)
            advances = [cell // 2 if ord(letter) < 0x80 else cell
                        for letter in text]
            image = Image.new('RGBA', (max(1, sum(advances)), cell))
            x = 0
            for letter, advance in zip(text, advances):
                glyph = _glyph(self.m_font, letter)
                if glyph:
                    drawn = arika_ffon.decode_glyph(
                        self.m_font_data, self.m_font.glyph_offset(glyph - 1),
                        self.m_font.width, self.m_font.height,
                        self.m_font.row_stride)
                    image.alpha_composite(
                        drawn.crop((0, 0, advance, cell)), (x, 0))
                x += advance
            self.m_words[text] = arika_ffon.image_to_qpixmap(image)
        return self.m_words[text]

    def _text(self, painter, x, y, scale, text, color):
        if self.m_font is None:
            return
        word = self._tinted(('text', text), self._word(text), color)
        painter.setOpacity(color[3])
        painter.drawPixmap(
            C.QRectF(x, y, word.width() * scale, word.height() * scale),
            word, C.QRectF(word.rect()))
        painter.setOpacity(1.0)


KEYS = {
    C.Qt.Key.Key_Right: 'right', C.Qt.Key.Key_Left: 'left',
    C.Qt.Key.Key_Up: 'up', C.Qt.Key.Key_Down: 'down',
    C.Qt.Key.Key_Return: 'confirm', C.Qt.Key.Key_Enter: 'confirm',
    C.Qt.Key.Key_Escape: 'cancel', C.Qt.Key.Key_S: 'select',
}
PAD_HOLDS = {'square': 'upper', 'circle': 'lower'}
HOLD_KEYS = {C.Qt.Key.Key_U: 'upper', C.Qt.Key.Key_L: 'lower'}
HELP = 'Arrows, Enter, Escape. Click the picture to use the keys.'
# What each narrator says for the voice volume (0x4A4D10).
VOICE_SAMPLES = 0, 2, 5, 1, 3, 4
RANKING_HELP = ('Scores of a fresh save. Escape goes back; hold L to run at '
                'twice the speed.')


class c_options_menu_bar(c_dialog_host, W.QWidget):
    """Runs the options screen at 60 frames a second while it is open.

    Settings are kept until another archive is opened. Saving puts them on a
    made-up memory card, never into a file.
    """

    changed = C.Signal()
    closed = C.Signal()
    shakes = C.Signal(int)                  # vibration is on for this player

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.m_view = c_options_menu_view()
        self.m_screen = None
        self.m_store = store or c_save_store()
        self.m_left = False
        self.m_queue, self.m_queue_2 = [], []       # of both controllers
        self.m_pad_holds = set()
        self.m_timer = C.QTimer(self)
        self.m_timer.setInterval(1000 // 60)
        self.m_timer.timeout.connect(self.step)

        layout = W.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(W.QLabel('Options menu'))
        select = W.QPushButton('Select')
        select.setToolTip('The Select button (key S): restore the defaults on '
                          'Screen Position and Layout')
        select.clicked.connect(lambda _checked=False: self.press('select'))
        layout.addWidget(select)
        self.m_holds = {}
        for name, title, tip in (
                ('upper', 'Hold \u25a1', 'Held with up/down on Layout: move '
                 'the upper gauges (or hold key U)'),
                ('lower', 'Hold \u25cb', 'Held with up/down on Layout: move '
                 'the lower gauges. On Ranking: twice the speed (or hold '
                 'key L)')):
            button = W.QPushButton(title)
            button.setCheckable(True)
            button.setToolTip(tip)
            layout.addWidget(button)
            self.m_holds[name] = button
        self.m_second = W.QCheckBox('Controller 2')
        self.m_second.setToolTip(
            'Send input to the second player, who has a Key Config window')
        layout.addWidget(self.m_second)
        self.m_unlocked = W.QCheckBox('Extras unlocked')
        self.m_unlocked.setToolTip(
            'Offer every wallpaper and narrator, as if the save had them. '
            'Without them the game greys those rows out, but for those that '
            'Shenron has given.')
        self.m_unlocked.toggled.connect(self._apply_unlocked)
        layout.addWidget(self.m_unlocked)
        self.m_slots = c_card_slots(self.m_store)
        layout.addWidget(self.m_slots)
        self.m_status = W.QLabel('')
        self.m_status.setSizePolicy(
            W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        layout.addWidget(self.m_status, 1)
        self.setVisible(False)

    def load_archive_assets(self, virtual_files):
        """Use another archive; an open menu closes and settings start over."""
        self.stop()
        self.m_store.reset_settings()
        return self.m_view.load_archive_assets(virtual_files)

    @property
    def m_settings(self):
        return self.m_store.m_settings

    def active(self):
        return self.m_screen is not None

    def open(self):
        """Start the screen; false when its files are not loaded."""
        if not self.m_view.ready():
            return False
        self.m_screen = c_native_options_screen(self.m_settings)
        self.m_screen.m_menu.m_waits, self.m_left = True, False
        self.m_screen.m_entries = self.m_store.m_ranking
        for some in (self.m_queue, self.m_queue_2, self.m_pad_holds):
            some.clear()
        self._apply_unlocked()
        self._say(HELP)
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def stop(self):
        """Close at once, without the fade and without a `closed` signal."""
        self.m_timer.stop()
        self.m_screen = None
        self.drop_dialog()
        for some in (self.m_queue, self.m_queue_2, self.m_pad_holds):
            some.clear()
        for button in self.m_holds.values():
            button.setChecked(False)
        self.setVisible(False)

    def _say(self, text):
        self.m_status.setText(text)
        self.m_status.setToolTip(text)

    def _apply_unlocked(self, _value=None):
        if self.m_screen is not None:
            menu, everything = self.m_screen.m_menu, self.m_unlocked.isChecked()
            wished = self.m_store.m_wishes.bits     # 0x5E8470
            menu.m_wallpapers = everything or bool(wished & 0x200)
            menu.m_narrators = tuple(
                index for index in range(1, 6)
                if everything or wished >> index + 3 & 1)
            if not menu.m_wallpapers:
                self.m_settings['wallpaper'] = 0
            if self.m_settings['narration'] not in (0, *menu.m_narrators):
                self.m_settings['narration'] = 0

    def press(self, name):
        """Press a button for the next frame."""
        if self.active() and len(self.m_queue) < 8:
            self.m_queue.append(name)

    def key(self, event, down):
        """Handle a key; false when it means nothing here."""
        name = HOLD_KEYS.get(event.key())
        if name is not None:
            if not event.isAutoRepeat():
                self.m_holds[name].setChecked(down)
            return True
        name = KEYS.get(event.key())
        if name is None:
            return False
        # Holding a direction repeats; the other buttons act once.
        if down and (not event.isAutoRepeat() or
                     name in ('up', 'down', 'left', 'right')):
            self.press(name)
        return True

    def pad(self, player, button, down, again):
        """A button of a controller; two are held on the Layout page."""
        held = PAD_HOLDS.get(button)
        if held:
            (self.m_pad_holds.add if down else self.m_pad_holds.discard)(held)
            return
        name = PAD_MENU.get(button)
        if name is None or not down or name == 'start':
            return
        if player == 0:
            self.press(name)
        elif self.active() and len(self.m_queue_2) < 8:
            self.m_queue_2.append(name)

    def step(self):
        """One game frame."""
        if self.m_screen is None:
            return
        pressed = {name for name, button in self.m_holds.items()
                   if button.isChecked()} | self.m_pad_holds
        second = set(taken(self.m_queue_2))
        pressed.update(taken(self.m_queue))
        if self.step_dialog(pressed | second):
            pressed = set()
            second = set()
        state = self.m_screen.m_state
        if self.m_second.isChecked() and self.m_screen.m_menu.reads_second():
            sounds = self.m_screen.step((), pressed)
        elif self.m_screen.m_menu.reads_second():
            sounds = self.m_screen.step(pressed, second)
        else:                               # either controller will do
            sounds = self.m_screen.step(pressed | second)
        self.m_play(sounds)
        for name, value in self.m_screen.m_events:
            if name == 'vibrate':
                self.shakes.emit(value)
            if name == 'voice_sample':
                self.m_play(((8, VOICE_SAMPLES[self.m_settings['narration']]),))
            if name in ('save', 'load'):
                self.ask(getattr(self.m_store, name + '_dialog')(),
                         self._dialog_over)
        if (self.m_screen.m_state == 'fade_out' and not self.m_left and
                self.m_screen.m_menu.m_result != 'ranking'):
            self.m_left = True          # Auto-Save on the way out (0x419414)
            self.ask(self.m_store.save_all_dialog((0,)), lambda _read: None)
        if self.m_screen.m_state != state and 'ranking' in (
                state, self.m_screen.m_state):
            self._say(HELP if state == 'ranking' else RANKING_HELP)
        if self.m_screen.m_state == 'done' and self.m_dialog is None:
            self.stop()
            self.closed.emit()
        self.changed.emit()

    def _dialog_over(self, read):
        self.m_screen.m_menu.answered()
        if read:
            self.m_screen.m_entries = self.m_store.m_ranking
            self._apply_unlocked()
        self._say(HELP)

    def paint(self, painter, smooth=True):
        if self.m_screen is not None:
            self.m_view.paint(painter, self.m_screen.draw(),
                              self.m_screen.fade(), smooth,
                              above=self.dialog_commands())

    def hideEvent(self, event):
        self.m_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        if self.active():
            self.m_timer.start()
        super().showEvent(event)
