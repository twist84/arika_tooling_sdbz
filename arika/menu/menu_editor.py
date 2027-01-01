"""Native 2D preview/editor for the recovered Super Dragon Ball Z menu."""
import json
import re
from pathlib import Path

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.screens.controller import MENU as PAD_MENU, c_pad_hub
from arika.screens.memory_card_preview import (
    WAYS, c_save_store, choose_card)
from arika.screens.save_data import ICON, VERSIONS
from arika.screens.save_editor import c_save_editor
from arika.screens.wish_stage import FIGHTER_BANK
from arika.menu.menu_sound import (
    MENU_VOICES, OPTION_VOICES, WISH_BANKS, c_menu_sound)
from arika.menu.menu_navigation import c_menu_navigation, MENU_ITEM_NAMES, DIRECTION_NAMES, DIRECTION_MASKS
from arika.menu.menu_selection_effect import EMPHASIS_DURATION, emphasis_geometry, emphasis_sample
from arika.menu.menu_arrow_preview import arrow_parts, bobbed_arrow_geometry
from arika.menu.menu_navigation import read_menu_report
from arika.menu.menu_runtime import c_menu_runtime
from arika.menu.menu_compositor import software_painter_order
from arika.menu.menu_help_geometry import (
    HELP_PANEL_RECT, HELP_TEXT_CLIP, HELP_TEXT_MAX_WIDTH,
    help_text_row_rect,
)
from arika.menu.menu_help_native import (
    HELP_FRAME_SOURCE_BOUNDS, native_help_layout,
)
from arika.menu.menu_ffon_native import render_native_help_line
from arika.menu.menu_pcsx2_comparison import s_pcsx2_comparison_settings
from arika.menu.menu_pcsx2_dialog import c_pcsx2_comparison_dialog
from arika.formats import ffon as arika_ffon
from arika.boot.boot_preview import c_boot_bar, find_movie
from arika.formats import arcade, builds
from arika.screens.card_screens_preview import (
    SCREENS, SELECT_APP_ID, WISH_APP_ID, c_card_screens_bar, example_cards)
from arika.screens.native_cards import c_fade
from arika.screens.options_menu_preview import c_options_menu_bar
from arika.fight.fight_preview import JOIN, LOGOS, SELECT, TITLE, c_fight_bar
from arika.fight.game import LEVELS
from arika.fight.rounds import c_tally
from arika.fight.fight_sound import c_fight_sound
from arika.boot.native_loading import VERSUS
from arika.screens.native_select_data import STAGE_TITLES
from arika.screens.native_stage_select import PLACE_OF
from arika.menu.menu_frame_match import normalize_reference, rank_samples
from PIL import Image


TITLE_APP_ID, OPTIONS_APP_ID = 3, 46
SUBMENU_NAMES = {OPTIONS_APP_ID: 'Options'} | {
    app_id: title for app_id, (title, _screen) in SCREENS.items()}


def lerp_values(a, b, t):
    if isinstance(a, bool) or isinstance(b, bool):
        return a
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a + (b - a) * t
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        if a and isinstance(a[0], (int, float)) and not isinstance(a[0], bool):
            return [a[i] + (b[i] - a[i]) * t for i in range(len(a))]
        return [lerp_values(a[i], b[i], t) for i in range(len(a))]
    if isinstance(a, dict) and isinstance(b, dict):
        out = {}
        for key in a:
            if key in b:
                if key in ('texture_entry', 'depth', 'uv_endpoints', 'tick', 'entry'):
                    out[key] = a[key]
                else:
                    out[key] = lerp_values(a[key], b[key], t)
            else:
                out[key] = a[key]
        return out
    return a


def interpolate_frames(f0, f1, frac):
    if frac <= 0:
        return f0
    if frac >= 1:
        return f1
    return lerp_values(f0, f1, frac)

PAD_WAYS = 'right', 'left', 'up', 'down'        # as `navigate` counts them


class c_menu_canvas(W.QWidget):
    def __init__(self, editor):
        super().__init__()
        self.m_editor = editor
        self.setFocusPolicy(C.Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(0, 0)
        self.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Expanding)

    def paintEvent(self, event):
        painter = G.QPainter(self)
        self.m_editor.render_canvas(painter, self.rect())
        painter.end()

    def _mouse(self, event):
        """A match has a camera that the mouse moves."""
        fight = self.m_editor.m_fight
        return fight.active() and fight.mouse(event, self.height())

    def mousePressEvent(self, event):
        self.setFocus(C.Qt.FocusReason.MouseFocusReason)
        if not self._mouse(event):
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._mouse(event):
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if not self._mouse(event):
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if self._mouse(event):
            event.accept()
        else:
            super().wheelEvent(event)

    def focusOutEvent(self, event):
        self.m_editor.m_fight.release()
        super().focusOutEvent(event)

    def keyReleaseEvent(self, event):
        submenu = self.m_editor.submenu()
        if submenu is None or not submenu.key(event, False):
            super().keyReleaseEvent(event)

    def keyPressEvent(self, event):
        submenu = self.m_editor.submenu()
        if submenu is not None:
            if not submenu.key(event, True):
                super().keyPressEvent(event)
            return
        # Key mapping is a preview convenience, not a controller trace.
        directions = {
            C.Qt.Key.Key_Right: 0, C.Qt.Key.Key_Left: 1,
            C.Qt.Key.Key_Up: 2, C.Qt.Key.Key_Down: 3,
        }
        direction = directions.get(event.key())
        if self.m_editor.m_native_mode and event.isAutoRepeat():
            # Native menu reads pad press edges, not Qt key-repeat events.
            event.accept()
            return
        if direction is not None:
            self.m_editor.navigate(direction)
        elif event.key() in (C.Qt.Key.Key_Return, C.Qt.Key.Key_Enter):
            self.m_editor.inspect_route(False)
        elif event.key() == C.Qt.Key.Key_Escape:
            self.m_editor.inspect_route(True)
        else:
            super().keyPressEvent(event)
            return
        event.accept()


FORCED = [stage for stage in PLACE_OF if stage]     # stages to choose from

NO_MENUS = ('The arcade disc has no menus that could be shown. Press Fight to '
            'play with its fighters and stages.')


class c_menu_editor(W.QWidget):
    """The main menu, run by the recovered menu code.

    `native=False` starts with the deprecated diagnostic timeline instead: 140
    authored samples, which only the screenshot comparison still needs.
    """

    # The route of a menu that has faded out: another app than a submenu.
    route_completed = C.Signal(dict)

    def __init__(self, parent=None, native=True):
        super().__init__(parent)
        self.m_data = None
        self.m_textures = {}
        self.m_help_panel_uv = None
        self.m_presentation = 'tv_4_3'
        self.m_scan_mode = 'interlaced'
        self.m_time = 70.0
        self.m_diagnostic_time = self.m_time
        self.m_item = 0
        self.m_navigation = c_menu_navigation()
        self.m_diagnostic_item = self.m_item
        self.m_diagnostic_previous = self.m_navigation.m_previous
        self.m_diagnostic_selection_age = None
        self.m_menu_report = read_menu_report()
        self.m_native_mode = False
        # The native-particle preview uses an explicit diagnostic RNG seed.
        # It is NOT a captured game-wide context seed.
        self.m_native_runtime = c_menu_runtime(
            self.m_menu_report, particle_seed=1)
        self.m_native_input_queue = []
        self.m_fade = c_fade(False)
        self.m_goal = None              # the item to walk to
        self.m_stopped = False          # the user has paused the menu
        self.m_help_font = None
        self.m_help_font_data = None
        self.m_help_lines_pixmaps = {}
        self.m_reference_matches = []
        self.m_reference_match_index = 0
        self.m_selection_age = None
        self.m_selection_effect = True
        self.m_playing = False
        self.m_timer = C.QTimer(self)
        self.m_timer.timeout.connect(self.advance)
        self.m_timer.setInterval(1000 // 60)

        self.m_background = True
        self.m_motion = True
        self.m_tint = True
        self.m_first = True
        self.m_middle = True
        self.m_overlay = True
        self.m_idle = True
        self.m_character_motion = True
        self.m_label_motion = True
        self.m_arrows = True
        self.m_arrow_bob = True
        self.m_help_panel = True
        self.m_bounds = False
        self.m_smooth = True
        # Opt-in: preserve original diagnostic/renderer output by default.
        self.m_pcsx2_settings = s_pcsx2_comparison_settings()
        self.m_pcsx2_enabled = False

        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self.m_controls = W.QWidget()
        controls = W.QHBoxLayout(self.m_controls)
        controls.setContentsMargins(0, 0, 0, 0)
        self.m_boot_button = W.QPushButton('Boot game')
        self.m_boot_button.setToolTip(
            'Play the game from the video mode to this menu')
        self.m_boot_button.clicked.connect(lambda _checked=False: self.boot())
        controls.addWidget(self.m_boot_button)
        self.m_fight_button = W.QPushButton('Fight')
        self.m_fight_button.setToolTip(
            'Go straight into a match, without choosing it in the menus')
        self.m_fight_button.clicked.connect(
            lambda _checked=False: self.fight())
        controls.addWidget(self.m_fight_button)
        self.m_item_combo = W.QComboBox()
        for i, name in enumerate(MENU_ITEM_NAMES):
            self.m_item_combo.addItem('%d %s' % (i, name))
        self.m_item_combo.currentIndexChanged.connect(self.set_item)
        controls.addWidget(W.QLabel('Item'))
        controls.addWidget(self.m_item_combo)

        self.m_play_button = W.QPushButton('Play')
        self.m_play_button.clicked.connect(self.press_play)
        controls.addWidget(self.m_play_button)

        self.m_rate_combo = W.QComboBox()
        for rate in ('0.01', '0.05', '0.10', '0.15', '0.25', '0.5', '1', '2'):
            self.m_rate_combo.addItem(rate + 'x', float(rate))
        self.m_rate_combo.setCurrentIndex(2)
        self.m_rate_combo.currentIndexChanged.connect(self.update_timer)
        self.m_rate_label = W.QLabel('Rate')
        controls.addWidget(self.m_rate_label)
        controls.addWidget(self.m_rate_combo)

        # PCSX2-style display choices are presentation only. The active GS
        # video mode has not yet been observed in a running main menu.
        self.m_presentation_combo = W.QComboBox()
        for title, mode in (
            ('Fit to Window / Fullscreen', 'fit'),
            ('Auto Standard (4:3 Interlaced / 3:2 Progressive)', 'auto'),
            ('Standard (4:3)', 'tv_4_3'),
            ('Widescreen (16:9)', 'wide_16_9'),
            ('Native/Full (10:7)', 'native_10_7'),
            ('Square capture (debug)', 'square'),
            ('Raw 512×448 (debug)', 'raw'),
        ):
            self.m_presentation_combo.addItem(title, mode)
        self.m_presentation_combo.setCurrentIndex(
            self.m_presentation_combo.findData(self.m_presentation))
        self.m_presentation_combo.currentIndexChanged.connect(
            self.set_presentation)
        self.m_scan_combo = W.QComboBox()
        self.m_scan_combo.addItem('Interlaced (4:3)', 'interlaced')
        self.m_scan_combo.addItem('Progressive (3:2)', 'progressive')
        self.m_scan_combo.setToolTip(
            'Manual scan-mode assumption for Auto Standard; '
            'the game\'s active GS scan mode is not yet detected.')
        self.m_scan_combo.currentIndexChanged.connect(self.set_scan_mode)
        self.m_scan_combo.setVisible(False)
        controls.addWidget(W.QLabel('Display'))
        controls.addWidget(self.m_presentation_combo)
        controls.addWidget(self.m_scan_combo)
        self.m_sound = c_menu_sound()
        for text, tip, action in (
                ('Sound', 'Play the sounds and voices of these screens',
                 self.m_sound.enable),
                ('Music', 'Play the music too', self.m_sound.enable_music)):
            box = W.QCheckBox(text)
            box.setToolTip(tip)
            box.setChecked(True)
            box.toggled.connect(action)
            controls.addWidget(box)

        self.m_stage_combo = W.QComboBox()
        self.m_stage_combo.addItem('Any stage', None)
        for stage in FORCED:
            self.m_stage_combo.addItem(STAGE_TITLES[stage], stage)
        self.m_stage_combo.setToolTip(
            'Every match from the menus is on this stage, beginning with the '
            'next one. Training keeps its room.')
        for box in (self.m_stage_combo, self.m_presentation_combo):
            box.setMinimumWidth(80)     # so that the window can be small
        self.m_stage_combo.setFocusPolicy(C.Qt.FocusPolicy.ClickFocus)
        self.m_stage_combo.activated.connect(
            lambda _index: self.m_canvas.setFocus())
        controls.addWidget(self.m_stage_combo)
        self.m_card_button = W.QToolButton()
        self.m_card_button.setText('Memory cards')
        self.m_card_button.setToolTip(
            'Put a memory card of PCSX2 into a slot. Load and save with '
            'it in the game: Options, or Select where cards are chosen')
        self.m_card_button.setPopupMode(
            W.QToolButton.ToolButtonPopupMode.InstantPopup)
        controls.addWidget(self.m_card_button)

        self.m_layers = W.QToolButton()
        self.m_layers.setText('Layers')
        self.m_layers.setToolTip('Hide or show parts of the main menu')
        self.m_layers.setPopupMode(
            W.QToolButton.ToolButtonPopupMode.InstantPopup)
        controls.addWidget(self.m_layers)
        self.m_match_button = W.QPushButton('Match pose...')
        self.m_match_button.setToolTip(
            'Compare the character region against a cropped 4:3 game screenshot. '
            'This finds the nearest preview sample, not the native animation time.')
        self.m_match_button.clicked.connect(self.match_reference_pose)
        controls.addWidget(self.m_match_button)
        self.m_next_match_button = W.QPushButton('Next match')
        self.m_next_match_button.setToolTip(
            'Inspect the next-best diagnostic animation sample')
        self.m_next_match_button.clicked.connect(self.next_reference_match)
        controls.addWidget(self.m_next_match_button)
        self.m_match_status = W.QLabel('')
        self.m_match_status.setToolTip(
            'Lower score means a closer visual match; the screenshot may have '
            'different filtering, blending, or runtime animation phases.')
        controls.addWidget(self.m_match_status)

        self.m_time_slider = W.QSlider(C.Qt.Orientation.Horizontal)
        self.m_time_slider.setMinimum(0)
        self.m_time_slider.setMaximum(139)
        self.m_time_slider.valueChanged.connect(self.set_time)
        controls.addWidget(self.m_time_slider, 1)
        self.m_status = W.QLabel('Sample 0')
        controls.addWidget(self.m_status)
        controls.addStretch()
        self.m_details = W.QCheckBox('Details')
        self.m_details.setToolTip(
            'Show the tools for looking inside: the state of the menu, single '
            'steps, the comparison with PCSX2 and the deprecated timeline')
        self.m_details.toggled.connect(self.update_details)
        controls.addWidget(self.m_details)
        layout.addWidget(self.m_controls)

        self.m_lifecycle_row = W.QWidget()
        native_row = W.QHBoxLayout(self.m_lifecycle_row)
        native_row.setContentsMargins(0, 0, 0, 0)
        native_row.addWidget(W.QLabel('Lifecycle'))
        self.m_lifecycle_combo = W.QComboBox()
        self.m_lifecycle_combo.addItem('Native logical state', True)
        self.m_lifecycle_combo.addItem('Diagnostic timeline (deprecated)',
                                       False)
        self.m_lifecycle_combo.setToolTip(
            'The native state follows the menu code of the EU beta. The '
            'timeline is deprecated: 140 authored samples, kept only because '
            'matching a screenshot needs them.')
        self.m_lifecycle_combo.currentIndexChanged.connect(
            self.set_lifecycle_mode)
        native_row.addWidget(self.m_lifecycle_combo)
        self.m_native_step_button = W.QPushButton('Step update')
        self.m_native_step_button.clicked.connect(self.step_native)
        self.m_native_step_button.setEnabled(False)
        native_row.addWidget(self.m_native_step_button)
        self.m_native_reset_button = W.QPushButton('Reset native')
        self.m_native_reset_button.clicked.connect(self.reset_native)
        self.m_native_reset_button.setEnabled(False)
        native_row.addWidget(self.m_native_reset_button)
        self.m_native_status = W.QLabel('Diagnostic 140-sample timeline')
        self.m_native_status.setSizePolicy(
            W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        self.m_native_status.setMinimumWidth(100)
        self.m_native_status.setToolTip(
            'Actual native item ages and parent/exit states. The source '
            'layout at sample 70 is a static diagnostic pose, not a '
            'claimed recovered native timestamp.')
        native_row.addWidget(self.m_native_status, 1)
        layout.addWidget(self.m_lifecycle_row)

        self.m_comparison_row = W.QWidget()
        comparison = W.QHBoxLayout(self.m_comparison_row)
        comparison.setContentsMargins(0, 0, 0, 0)
        self.m_pcsx2_button = W.QPushButton('PCSX2 graphics...')
        self.m_pcsx2_button.clicked.connect(self.configure_pcsx2_comparison)
        comparison.addWidget(self.m_pcsx2_button)
        self.m_pcsx2_capture_button = W.QPushButton('Capture comparison PNG...')
        self.m_pcsx2_capture_button.clicked.connect(self.capture_pcsx2_comparison)
        self.m_pcsx2_capture_button.setEnabled(False)
        comparison.addWidget(self.m_pcsx2_capture_button)
        self.m_pcsx2_status = W.QLabel(
            'Qt renderer (PCSX2 comparison disabled)')
        self.m_pcsx2_status.setToolTip(
            'PCSX2 settings can be recorded here, but this Qt preview is '
            'not a GS hardware renderer.')
        comparison.addWidget(self.m_pcsx2_status, 1)
        layout.addWidget(self.m_comparison_row)

        self.m_navigation_row = W.QWidget()
        navigation = W.QHBoxLayout(self.m_navigation_row)
        navigation.setContentsMargins(0, 0, 0, 0)
        navigation.addWidget(W.QLabel('Native graph'))
        for label, direction in (('←', 1), ('↑', 2), ('↓', 3), ('→', 0)):
            button = W.QPushButton(label)
            button.setFixedWidth(32)
            button.setToolTip('%s: ELF direction %d, input mask 0x%X' %
                              (DIRECTION_NAMES[direction], direction, DIRECTION_MASKS[direction]))
            button.clicked.connect(lambda _checked=False, d=direction: self.navigate(d))
            navigation.addWidget(button)
        confirm = W.QPushButton('Confirm route')
        confirm.setToolTip(
            'Show the original destination. Each mode opens its own screens '
            'here when an archive is loaded.')
        confirm.clicked.connect(lambda _checked=False: self.inspect_route(False))
        navigation.addWidget(confirm)
        cancel = W.QPushButton('Cancel route')
        cancel.setToolTip('Inspect the native cancel destination (app 3)')
        cancel.clicked.connect(lambda _checked=False: self.inspect_route(True))
        navigation.addWidget(cancel)
        self.m_navigation_status = W.QLabel('')
        self.m_navigation_status.setMinimumWidth(160)
        navigation.addWidget(self.m_navigation_status, 1)
        layout.addWidget(self.m_navigation_row)

        self.m_boot = c_boot_bar()
        self.m_boot.closed.connect(self.close_boot)
        self.m_boot.idles.connect(self.show_demo)
        layout.addWidget(self.m_boot)
        self.route_completed.connect(self.follow_route)
        store = c_save_store(example_cards())
        self.m_options = c_options_menu_bar(store=store)
        self.m_options.closed.connect(self.close_options)
        layout.addWidget(self.m_options)
        self.m_card_screens = c_card_screens_bar(store=store)
        self.m_card_screens.closed.connect(self.close_card_screen)
        self.m_card_screens.m_forces = self.m_stage_combo.currentData
        layout.addWidget(self.m_card_screens)
        self.m_fight = c_fight_bar()
        self.m_fight.m_sound = c_fight_sound(self.m_sound)
        self.m_fight.closed.connect(self.close_fight)
        self.m_fight.leads.connect(self.follow_fight)
        layout.addWidget(self.m_fight)
        self.m_store = store
        self.m_fight.m_saver = store.save_changed
        self.m_fight.m_saved = store.finish
        self.m_save_editor = None           # made when it is asked for
        self._fill_card_menu()
        self.m_boot.m_play = lambda sounds: self.play_sounds(sounds, None)
        self.m_boot.m_movie_volume = lambda: (
            store.m_settings['bgm_volume'] / 10.0 *
            self.m_sound.m_enabled)
        self.m_options.m_play = lambda sounds: self.play_sounds(
            sounds, 'menu', OPTION_VOICES)
        self.m_card_screens.m_play = self._card_sounds
        self.m_pad_label = W.QLabel('')     # who plays with which controller
        self.m_pad_label.setVisible(False)
        layout.addWidget(self.m_pad_label)
        self.m_pads = c_pad_hub(self)
        self.m_pads.button.connect(self.pad)
        self.m_pads.plugged.connect(self.show_pads)
        self.m_options.shakes.connect(self.m_pads.shake)

        layers = W.QMenu(self.m_layers)
        for name, attr in (('Background', 'm_background'), ('Motion', 'm_motion'), ('Tint', 'm_tint'),
                           ('Scenery', 'm_first'), ('Characters', 'm_middle'), ('Label', 'm_overlay'),
                           ('Idle', 'm_idle'), ('Char motion', 'm_character_motion'),
                           ('Label motion', 'm_label_motion'), ('Arrows', 'm_arrows'), ('Bounds', 'm_bounds'),
                           ('Smooth', 'm_smooth'), ('Selection pulse (preview)', 'm_selection_effect'),
                           ('Arrow motion (native curve)', 'm_arrow_bob'), ('Help panel', 'm_help_panel')):
            box = layers.addAction(name)
            box.setCheckable(True)
            box.setChecked(getattr(self, attr))
            box.toggled.connect(lambda value, a=attr: setattr(self, a, value))
            box.toggled.connect(lambda _value: self.m_canvas.update())
        self.m_layers.setMenu(layers)

        self.m_canvas = c_menu_canvas(self)
        self.m_boot.changed.connect(self.m_canvas.update)
        self.m_options.changed.connect(self.m_canvas.update)
        self.m_card_screens.changed.connect(self.m_canvas.update)
        self.m_fight.changed.connect(self.m_canvas.update)
        layout.addWidget(self.m_canvas, 1)
        self.m_texture_status = W.QLabel('Menu textures: open INFO.DAT + GAME.DAT')
        self.m_texture_status.setToolTip('Textures are decoded from your own dis/main_menu.pix; no game artwork is bundled')
        layout.addWidget(self.m_texture_status)
        self.m_help_text = W.QLabel('')
        self.m_help_text.setWordWrap(True)
        self.m_help_text.setMaximumHeight(42)
        self.m_help_text.setToolTip('Original ELF text description for the selected item')
        layout.addWidget(self.m_help_text)

        self.load_data()
        self.update_navigation_status()
        self.set_native(native)
        self.update_details()

    def configure_pcsx2_comparison(self):
        """Offer screenshot-grounded PCSX2 settings without faking GS support."""
        dialog = c_pcsx2_comparison_dialog(
            self.m_pcsx2_settings, self.m_pcsx2_enabled, self)
        if dialog.exec() == W.QDialog.DialogCode.Accepted:
            self.apply_pcsx2_comparison(
                dialog.selected_settings(), dialog.m_enabled.isChecked())

    def apply_pcsx2_comparison(self, settings, enabled=True):
        """Apply only supported Qt preview approximations; retain all metadata."""
        self.m_pcsx2_settings = settings.validate()
        self.m_pcsx2_enabled = bool(enabled)
        self.m_pcsx2_capture_button.setEnabled(self.m_pcsx2_enabled)
        if self.m_pcsx2_enabled:
            w, h = settings.internal_canvas_size(self.presentation_height())
            self.m_pcsx2_status.setText(
                'PCSX2 reference: %dx | Qt raster %dx%d | %s (approx.)'
                % (settings.internal_resolution, w, h,
                   'linear' if settings.approximate_linear_filter()
                   else 'nearest'))
            self.m_pcsx2_status.setToolTip(
                'Only raster supersampling and nearest/linear texture '
                'sampling affect this Qt preview. Dithering, GS blending, '
                'trilinear/anisotropic, AA1, mipmapping, alpha tests and '
                'hardware fixes are recorded, not emulated.')
        else:
            self.m_pcsx2_status.setText(
                'Qt renderer (PCSX2 comparison disabled)')
        self.m_canvas.update()

    def render_comparison_image(self):
        """Render one frame at the selected logical supersampling factor.

        A Qt QImage is *not* a PCSX2 Direct3D 12 render target: 4x
        operates on the 512-wide source layout, while PCSX2's internal
        resolution depends on its emulated GS framebuffer dimensions.
        No native state or animation age is advanced by this call.
        """
        width, height = self.m_pcsx2_settings.internal_canvas_size(
            self.presentation_height())
        image = G.QImage(
            width, height, G.QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(G.QColor('#10151c'))
        painter = G.QPainter(image)
        try:
            self.render(painter, C.QRect(0, 0, width, height))
        finally:
            painter.end()
        return image

    def render_canvas(self, painter, rect):
        """Preserve the original direct Qt renderer unless comparison is on."""
        if not self.m_pcsx2_enabled:
            self.render(painter, rect)
            return
        frame = self.render_comparison_image()
        painter.fillRect(rect, G.QColor('#10151c'))
        if self.m_presentation == 'fit':
            target = C.QRectF(rect)
        else:
            aspect_height = self.presentation_height()
            scale = min(rect.width() / 512.0,
                        rect.height() / aspect_height)
            target = C.QRectF(
                rect.x() + (rect.width() - 512.0 * scale) / 2.0,
                rect.y() + (rect.height() - aspect_height * scale) / 2.0,
                512.0 * scale, aspect_height * scale)
        painter.save()
        try:
            painter.setRenderHint(
                G.QPainter.RenderHint.SmoothPixmapTransform,
                self.m_pcsx2_settings.approximate_linear_filter())
            painter.drawImage(target, frame)
        finally:
            painter.restore()

    def capture_pcsx2_comparison(self):
        """Export a lossless Qt frame plus the PCSX2 reference settings.

        Do not modify the PCSX2 INI or pretend this is an emulator capture.
        """
        if not self.m_pcsx2_enabled:
            return
        filename, _ = W.QFileDialog.getSaveFileName(
            self, 'Save Qt comparison capture', 'menu_comparison.png',
            'PNG images (*.png)')
        if not filename:
            return
        destination = Path(filename)
        if destination.suffix.lower() != '.png':
            destination = destination.with_suffix('.png')
        try:
            image = self.render_comparison_image()
            if not image.save(str(destination), 'PNG'):
                raise OSError('Qt could not write PNG')
            metadata = self.m_pcsx2_settings.to_metadata()
            metadata['source'] = 'Qt native menu preview (NOT a PCSX2/GS capture)'
            metadata['image_size'] = [image.width(), image.height()]
            metadata['presentation'] = self.m_presentation
            metadata['native_lifecycle'] = self.m_native_mode
            metadata['selection'] = self.m_item
            metadata['native_tick'] = (
                self.m_native_runtime.m_updates
                if self.m_native_mode else None)
            destination.with_suffix('.pcsx2-settings.json').write_text(
                json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
        except (OSError, ValueError, RuntimeError) as error:
            W.QMessageBox.warning(
                self, 'PCSX2 comparison capture', str(error))

    def load_data(self):
        """Load recovered animation and geometry, not copyrighted texture data."""
        root = Path(__file__).resolve().parents[2] / 'previews'
        manifest = root / 'menu_layout.json'
        if not manifest.is_file():
            self.m_texture_status.setText('Menu layout data missing: ' + str(manifest))
            return
        data = json.loads(manifest.read_text(encoding='utf-8'))
        if data.get('format') != 'arika-menu-layout' or data.get('version') != 1:
            raise ValueError('unsupported menu layout manifest')
        frames = []
        for name in data.pop('frame_files'):
            # The fixed-name manifest is checked into the repo; refuse paths
            # outside the layout directory if a local copy is edited.
            if not re.fullmatch(r'menu_frames_[0-9]{3}\.json', name):
                raise ValueError('invalid menu frame filename: ' + name)
            frames.extend(json.loads((root / name).read_text(encoding='utf-8')))
        if len(frames) != data['frame_count']:
            raise ValueError('menu layout frame-count mismatch')
        data['frames'] = frames
        self.m_data = data
        self.m_time_slider.setMaximum(len(frames) - 1)
        self.m_time = min(self.m_time, len(frames) - 1)
        self.m_time_slider.setValue(int(self.m_time))
        self.m_canvas.update()

    def load_help_font(self, font_data=None):
        """Use the same native FFON decoder as the existing Fonts panel."""
        self.m_help_font = None
        self.m_help_font_data = None
        self.m_help_lines_pixmaps.clear()
        if font_data:
            self.m_help_font = arika_ffon.parse_ffon(font_data)
            self.m_help_font_data = font_data
        self.m_canvas.update()
        return self.m_help_font is not None

    def help_line_pixmap(self, text):
        if self.m_help_font is None or self.m_help_font_data is None:
            return None
        if any(ord(letter) > 0x7e for letter in text):  # wide letters
            return self.m_options.m_view.word(text)
        # Separate cached bitmaps: native uses the ELF's fixed 12-unit
        # ASCII cell advance, diagnostic retains its older bbox-trim
        # plus 3px authored spacing for screenshot comparison.
        mode = 'native' if self.m_native_mode else 'diagnostic'
        key = (mode, text)
        if key not in self.m_help_lines_pixmaps:
            font = self.m_help_font
            if self.m_native_mode and font.width == 24 and font.height == 24:
                image = render_native_help_line(font, self.m_help_font_data, text)
            else:
                # Non-game-size synthetic fonts remain usable in the Qt
                # test harness; actual 5-24-2.fon always takes native path.
                image = arika_ffon.render_text(font, self.m_help_font_data,
                                              text, spacing=3)
            self.m_help_lines_pixmaps[key] = arika_ffon.image_to_qpixmap(image)
        return self.m_help_lines_pixmaps[key]

    def load_textures(self, pix_data=None):
        """Decode dis/main_menu.pix from an opened game archive, entirely in memory.

        Clears old textures first to avoid displaying copyrighted assets from
        a previously opened archive when the new one has no menu PIX.
        """
        self.m_textures.clear()
        self.m_help_panel_uv = None
        # Discard dimensions from a previously opened game archive.
        # Unknown texture dimensions must never silently become 512x512.
        self.m_native_runtime.set_particle_texture_dimensions(None)
        if not pix_data:
            self.m_texture_status.setText('To see the menu, open INFO.DAT or GAME.DAT')
            self.m_texture_status.show()
            self.m_canvas.update()
            return False
        try:
            from arika.formats.dat import container, tim2_rgba
            metadata = container(pix_data)
            if metadata['magic'] != 'FPIX':
                raise ValueError('menu asset is not FPIX')
            chunks = metadata['chunks']
            expected = self.m_data['expected_texture_count']
            if len(chunks) != expected:
                raise ValueError('expected %d menu atlases, got %d' % (expected, len(chunks)))
            decoded = {}
            help_panel_uv = None
            for chunk in chunks:
                start = chunk['offset']
                body = pix_data[start:start + chunk['size']]
                if chunk['magic'] != 'XPIX' or body[32:36] != b'TIM2':
                    raise ValueError('invalid XPIX/TIM2 chunk %d' % chunk['index'])
                width, height, rgba = tim2_rgba(body[32:])
                if len(rgba) != width * height * 4:
                    raise ValueError('invalid RGBA buffer size')
                image = G.QImage(rgba, width, height, width * 4,
                                 G.QImage.Format.Format_RGBA8888).copy()
                if image.isNull():
                    raise ValueError('unable to create texture image')
                decoded[chunk['index']] = G.QPixmap.fromImage(image)
                if chunk['index'] == 4:
                    # Atlas 4 contains the actual help frame with transparent
                    # padding. Its nonempty rectangle is much smaller than
                    # the 512x512 atlas, so drawing the whole atlas crushes
                    # the frame vertically.
                    from PIL import Image
                    bounds = Image.frombytes('RGBA', (width, height), rgba).getchannel('A').getbbox()
                    if bounds is not None:
                        left, top, right, bottom = bounds
                        help_panel_uv = C.QRectF(left, top, right - left, bottom - top)
            self.m_textures = decoded
            self.m_help_panel_uv = help_panel_uv
            # 0x2FCE20 normalizes UVs against the resource handle's
            # actual texture width/height. Use decoded TIM2 dimensions,
            # not the 512x448 presentation or an inferred atlas size.
            particle_entry = self.m_menu_report['first_components'][
                'particles']['texture_entry']
            particle_texture = decoded.get(particle_entry)
            if particle_texture is not None:
                self.m_native_runtime.set_particle_texture_dimensions(
                    (particle_texture.width(), particle_texture.height()))
            self.m_texture_status.setText('Menu textures: %d atlases from opened GAME.DAT' % len(decoded))
            if self.m_native_mode:
                self.reset_native()
                self.resume()
            self.update_details()
            self.m_canvas.update()
            return True
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            self.update_details()
            self.m_texture_status.setText('Menu texture decoding failed: %s' % error)
            self.m_canvas.update()
            return False

    def update_navigation_status(self, action=None):
        selected = self.m_navigation.m_selected
        previous = self.m_navigation.m_previous
        route = self.m_navigation.route()
        title = '%d %s' % (selected, MENU_ITEM_NAMES[selected])
        source = 'from %d' % previous if previous >= 0 else 'initial'
        if action:
            text = '%s | %s' % (action, title)
        else:
            text = '%s (%s) | app %d, mode %d' % (
                title, source, route['next_app_id'], route['mode_selector'])
        self.m_navigation_status.setText(text)
        lines = self.m_navigation.help_lines()
        self.m_help_text.setText('ELF help: ' + ' '.join(lines))
        self.m_help_text.setToolTip('\n'.join(lines))
        directions = self.m_navigation.available_directions()
        self.m_navigation_status.setToolTip(
            '%s\nELF help ID %d:\n%s\n\nNeighbours: %s\n'
            'Confirm: app %d, mode %d; cancel: app 3' %
            (title, self.m_navigation.text_lookup_id(), '\n'.join(lines),
             ', '.join('%s=%d' % item for item in directions.items()),
             route['next_app_id'], route['mode_selector']))

    def trigger_selection_effect(self):
        # Event timing is authored; displacement samples come from the ELF curves.
        if self.m_data is not None:
            self.m_selection_age = 0.0
            if not self.m_timer.isActive():
                self.m_timer.start()

    def set_item(self, index):
        if self.m_native_mode:
            # Walk there with the presses that the menu itself understands.
            if 0 <= index < len(MENU_ITEM_NAMES):
                self.m_goal = index
            return
        if not self.m_navigation.select(index):
            return
        self.m_item = self.m_navigation.m_selected
        self.trigger_selection_effect()
        self.update_navigation_status()
        self.m_canvas.update()

    def _fill_card_menu(self):
        """What can be put into each slot, whenever the menu opens."""
        menu, cards = W.QMenu(self.m_card_button), self.m_store.m_cards

        def fill():
            menu.clear()
            menu.addAction('Save editor\u2026').triggered.connect(
                lambda _on=False: self.edit_saves())
            for slot, path in enumerate(cards.m_paths):
                menu.addSection('Slot %d: %s' % (
                    slot + 1, path.name if path else 'made-up card'))
                for way, text in WAYS:
                    menu.addAction(text).triggered.connect(
                        lambda _on=False, slot=slot, way=way: choose_card(
                            self, cards, slot, way))
                names, used = cards.saves(slot)
                for name in names if len(names) > 1 else ():
                    one = menu.addAction('Use the save of %s' % (
                        VERSIONS.get(name, name)))
                    one.setCheckable(True)
                    one.setChecked(name == used)
                    one.triggered.connect(
                        lambda _on=False, slot=slot, name=name: (
                            cards.choose(slot, name)))
                if path is not None:
                    menu.addAction('Take it out').triggered.connect(
                        lambda _on=False, slot=slot: cards.put(slot, None))
        menu.aboutToShow.connect(fill)
        fill()
        self.m_card_button.setMenu(menu)

    def edit_saves(self):
        """The window that changes the save on a memory card."""
        if self.m_save_editor is None:
            self.m_save_editor = c_save_editor(
                self.m_card_screens.m_view, self.m_store.m_cards, self)
        editor = self.m_save_editor
        path = next((one for one in self.m_store.m_cards.m_paths
                     if one is not None), None)
        if editor.m_file is None and path is not None:
            editor.open(path)
        editor.show()
        editor.raise_()
        editor.activateWindow()

    def load_submenu_assets(self, virtual_files):
        """Decode the submenus' pictures and font from an opened archive."""
        self.m_store.m_cards.m_icon = next((
            data for name, data in virtual_files.items()
            if name.replace('\\', '/').lower().lstrip('/') == ICON), None)
        builds.use(virtual_files)
        if builds.current() == builds.ARCADE:
            virtual_files = arcade.as_later(virtual_files)
        self.m_sound.load(virtual_files)
        self.m_boot.load_archive_assets(virtual_files)
        self.m_fight.load_archive_assets(virtual_files)
        missing = (self.m_options.load_archive_assets(virtual_files) +
                   self.m_card_screens.load_archive_assets(virtual_files))
        if builds.current() == builds.ARCADE:
            self.m_texture_status.setText(NO_MENUS)
            self.m_texture_status.show()
        self.m_canvas.update()
        return tuple(dict.fromkeys(missing))

    def load_movie(self, info_path):
        """Look for the opening movie beside INFO.DAT."""
        self.m_boot.m_movie_path = find_movie(info_path)

    def submenu(self):
        """The submenu that runs in place of the main menu, if any."""
        return next((bar for bar in (
            self.m_boot, self.m_options, self.m_card_screens, self.m_fight)
                     if bar.active()), None)

    def _submenu_bar(self, app_id):
        """The bar that can show an app, or None."""
        if app_id == OPTIONS_APP_ID:
            return self.m_options
        return self.m_card_screens if app_id in SCREENS else None

    def open_submenu(self, app_id, mode=None, **more):
        """Show the options menu or a card screen in the main menu's place."""
        if 'run' not in more:           # 0x3F71E0: new to the select screen
            self.m_fight.m_tally = c_tally()
        if self.m_playing:
            self.toggle_play()
        self.m_timer.stop()
        self.m_selection_age = None
        bar = self._submenu_bar(app_id)
        if not (bar.open() if bar is self.m_options else bar.open(app_id, mode, **more)):
            missing = bar.m_view.m_errors
            self.update_navigation_status(
                '%s needs an opened archive' % SUBMENU_NAMES[app_id])
            self.m_navigation_status.setToolTip(
                'Not found: ' + ', '.join(dict.fromkeys(missing)))
            return False
        self.m_canvas.setFocus()
        return True

    def boot(self, first='video', by_itself=None):
        """Play the screens before this menu; false without their files."""
        self.set_native(True)               # also ends an open submenu
        if self.m_playing:
            self.toggle_play()
        if not self.m_boot.open(first, by_itself):
            self.update_navigation_status('Booting needs an opened archive')
            self.m_navigation_status.setToolTip(
                'Not found: ' + ', '.join(
                    dict.fromkeys(self.m_boot.m_view.m_errors)))
            self.resume()
            return False
        self.m_canvas.setFocus()
        return True

    def wait_to_boot(self):
        """The first screen of the game, which begins when one likes."""
        self.set_native(True)
        return self.m_boot.wait()

    def close_boot(self):
        """The title is over: the main menu fades in."""
        self.m_stopped = False
        self.reset_native()
        self.resume()
        self.update_navigation_status()
        self.m_canvas.setFocus()

    def follow_route(self, route):
        """Cancelling goes back to the title, app 3 (0x3FE21C)."""
        if route['next_app_id'] == TITLE_APP_ID:
            self.boot('title', by_itself=False)

    def close_options(self):
        """Back from app 46 to the main menu, app 42."""
        if self.m_native_mode:
            self.reset_native()
            self.resume()
        self.update_navigation_status('Options → app 42')
        self.m_canvas.update()

    def close_card_screen(self):
        """Back from a card screen to the main menu, app 42."""
        bar = self.m_card_screens
        if bar.m_match is not None:
            match = bar.m_match
            if self.fight(match['stage'], match['fighters'], [
                    chr(ord('a') + costume) for costume in match['costumes']],
                    bar.m_mode, match.get('run'), match.get('skills'),
                    counts_on=True, cards=match.get('cards') if (
                        bar.m_mode == VERSUS or 'duel' in match) else (
                            None, None), duel=match.get('duel')):
                return
            bar.m_ending = self.m_fight.m_failed
        if self.m_native_mode:
            self.reset_native()
            self.resume()
        self.update_navigation_status(
            bar.m_ending or '%s → app 42' % bar.m_title.text())
        self.m_canvas.update()

    def follow_fight(self, where):
        """The original game goes on, or its last screen is over."""
        if where in (TITLE, LOGOS):
            if not self.boot(where, by_itself=False):
                self.close_fight()
            return
        run, self.m_fight.m_run = self.m_fight.m_run, None
        if not self.open_submenu(SELECT_APP_ID, self.m_fight.m_mode, run=run,
                                 choose=where in (SELECT, JOIN),
                                 joined=where == JOIN):
            self.close_fight()

    def _clear_for_a_match(self):
        self.set_native(True)               # also ends an open submenu
        if self.m_playing:
            self.toggle_play()
        self.m_timer.stop()
        for bar in (self.m_boot, self.m_options, self.m_card_screens):
            bar.stop()
        self.m_fight.m_known = self.m_store.fighters()
        self.m_fight.m_settings = self.m_store.m_settings

    def fight(self, stage=None, fighters=None, colors='ab', mode=VERSUS,
              run=None, skills=None, counts_on=False, cards=(None, None),
              duel=None):
        """Play a match in the menu's place; false when it cannot be shown."""
        self._clear_for_a_match()
        if not self.m_fight.open(
                stage, fighters, colors, mode, run, skills, counts_on, cards,
                duel=duel):
            self.update_navigation_status(self.m_fight.m_failed)
            self.resume()
            return False
        self.play_sounds((), None)
        self.m_canvas.setFocus()
        return True

    def show_demo(self):
        """Nobody pressed Start at the title, which comes again after it."""
        self._clear_for_a_match()
        if self.m_fight.demo(LEVELS[self.m_store.m_settings['difficulty']]):
            self.m_canvas.setFocus()
            return
        failed = self.m_fight.m_failed
        self.boot('title', by_itself=False)
        self.update_navigation_status(failed)

    def close_fight(self):
        """Back from a match to the main menu."""
        if self.m_native_mode:
            self.reset_native()
            self.resume()
        self.update_navigation_status(self.m_fight.m_failed or
                                      'Match → app 42')
        self.m_canvas.setFocus()
        self.m_canvas.update()

    def navigate(self, direction):
        submenu = self.submenu()
        if submenu is not None:
            submenu.press({0: 'right', 1: 'left', 2: 'up', 3: 'down'}[
                direction])
            self.m_canvas.setFocus()
            return True
        if self.m_native_mode:
            if direction not in range(4):
                return False
            self.m_native_input_queue.append(
                {'input_mask': DIRECTION_MASKS[direction]})
            self.update_native_status('Queued %s (edge)' % DIRECTION_NAMES[direction])
            self.m_canvas.setFocus()
            return True
        old = self.m_navigation.m_selected
        if not self.m_navigation.move(direction):
            action = '%s: no neighbour' % DIRECTION_NAMES[direction] if 0 <= direction < 4 else 'Invalid direction'
            self.update_navigation_status(action)
            self.m_canvas.setFocus()
            return False
        self.m_item = self.m_navigation.m_selected
        blocked = self.m_item_combo.blockSignals(True)
        try:
            self.m_item_combo.setCurrentIndex(self.m_item)
        finally:
            self.m_item_combo.blockSignals(blocked)
        self.trigger_selection_effect()
        self.update_navigation_status('%s: %d → %d' %
                                      (DIRECTION_NAMES[direction], old, self.m_item))
        self.m_canvas.setFocus()
        self.m_canvas.update()
        return True

    def inspect_route(self, cancelled=False):
        submenu = self.submenu()
        if submenu is not None:
            submenu.press('cancel' if cancelled else 'confirm')
            self.m_canvas.setFocus()
            return None
        if self.m_native_mode:
            # 0x379C80 calls cancel when no controller passes its native
            # +0x80 gate. This is a diagnostic injection, not an asserted
            # physical 'Cancel' button mapping.
            self.m_native_input_queue.append(
                {'controller_qualified': False} if cancelled else
                {'confirm_mask': 0x40})
            self.update_native_status(
                'Queued %s' % ('cancel gate' if cancelled else 'confirm edge'))
            self.m_canvas.setFocus()
            return None
        route = self.m_navigation.route(cancelled)
        if cancelled:
            action = 'Cancel → app %d (selector unchanged)' % route['next_app_id']
        else:
            action = 'Confirm → app %d, mode %d' % (
                route['next_app_id'], route['mode_selector'])
        self.update_navigation_status(action)
        self.m_canvas.setFocus()
        if (self._submenu_bar(route['next_app_id']) is not None and
                self.m_textures):
            self.open_submenu(route['next_app_id'], route['mode_selector'])
        return route

    def set_time(self, value):
        if self.m_native_mode:
            return
        self.m_time = float(value)
        self.m_status.setText('Sample %s' % (int(self.m_time) if self.m_time == int(self.m_time) else round(self.m_time, 2)))
        self.m_canvas.update()

    def set_native(self, native):
        """Run the native state, or the deprecated timeline."""
        index = self.m_lifecycle_combo.findData(bool(native))
        if index != self.m_lifecycle_combo.currentIndex():
            self.m_lifecycle_combo.setCurrentIndex(index)
        else:
            self.set_lifecycle_mode(index)

    def only_picture(self, only):
        """For the full screen: no controls. Hidden ones would stop."""
        self.m_controls.setVisible(not only)
        way = W.QSizePolicy.Policy.Ignored if only else (
            W.QSizePolicy.Policy.Preferred)
        for bar in (self.m_boot, self.m_options, self.m_card_screens,
                    self.m_fight):
            bar.setMaximumHeight(0 if only else 0xFFFFFF)
            bar.setSizePolicy(way, W.QSizePolicy.Policy.Preferred)
        margin = 0 if only else 4
        self.layout().setContentsMargins(margin, margin, margin, margin)
        self.layout().setSpacing(0 if only else 6)
        if only:
            self.m_details.setChecked(False)
            self.m_canvas.setFocus()

    def update_details(self, _checked=None):
        """Hide what only helps to look inside."""
        details = self.m_details.isChecked()
        self.m_lifecycle_row.setVisible(details or not self.m_native_mode)
        for widget in (self.m_comparison_row, self.m_navigation_row,
                       self.m_help_text):
            widget.setVisible(details)
        self.m_texture_status.setVisible(details or not self.m_textures)
        for widget in (self.m_rate_label, self.m_rate_combo,
                       self.m_match_button, self.m_next_match_button,
                       self.m_match_status, self.m_time_slider, self.m_status):
            widget.setVisible(not self.m_native_mode)

    def set_lifecycle_mode(self, index):
        native = bool(self.m_lifecycle_combo.itemData(index))
        for bar in (self.m_boot, self.m_options, self.m_card_screens,
                    self.m_fight):
            bar.stop()
        if self.m_playing:
            self.m_playing = False
            self.m_play_button.setText('Play')
        self.m_timer.stop()
        if native:
            self.m_diagnostic_time = self.m_time
            self.m_diagnostic_item = self.m_item
            self.m_diagnostic_previous = self.m_navigation.m_previous
            self.m_diagnostic_selection_age = self.m_selection_age
        self.m_selection_age = None
        self.m_native_mode = native
        self.m_time_slider.setEnabled(not native)
        self.m_rate_combo.setEnabled(not native)
        self.m_native_step_button.setEnabled(native)
        self.m_native_reset_button.setEnabled(native)
        # Screenshot matching uses the authored 140-frame diagnostic clock
        # and must never mix it with the stateful native component poses.
        self.m_match_button.setEnabled(not native)
        self.m_next_match_button.setEnabled(not native)
        if native:
            self.reset_native()
            # The neutral pose is diagnostic geometry only, not a native
            # clock or a frame from which native timing is inferred.
            self.m_time = 70.0
            self.m_status.setText('Native state: static diagnostic pose 70')
        else:
            self.m_native_input_queue.clear()
            self.m_native_status.setText('Diagnostic 140-sample timeline')
            self.m_item = self.m_diagnostic_item
            self.m_navigation.m_selected = self.m_diagnostic_item
            self.m_navigation.m_previous = self.m_diagnostic_previous
            blocked = self.m_item_combo.blockSignals(True)
            try:
                self.m_item_combo.setCurrentIndex(self.m_item)
            finally:
                self.m_item_combo.blockSignals(blocked)
            self.m_selection_age = self.m_diagnostic_selection_age
            self.set_time(self.m_diagnostic_time)
            self.update_navigation_status()
            if self.m_selection_age is not None:
                self.m_timer.start()
        self.update_details()
        self.resume()
        self.m_canvas.update()

    def reset_native(self):
        """The menu app starts over, black at first (0x3FDFE0)."""
        self.m_native_runtime.reset()
        self.m_native_input_queue.clear()
        self.m_goal = None
        self.m_fade.start(False, 15, 1.0)
        self.update_native_status('Reset')
        self.m_canvas.update()

    def update_native_status(self, action=None):
        if not self.m_native_mode:
            return
        state = self.m_native_runtime.snapshot()
        gate = 'accepting' if state['outer_phase'] == 2 else 'blocked'
        selected = state['selected']
        age = state['item_ages'][selected] if selected >= 0 else 0.0
        label = (
            'tick=%d parent=%d exit=%d shared=%d.%d '
            'item=%d previous=%d pending=%d input=%s '
            'arrow_age=%.0f queue=%d'
            % (state['update'], state['outer_phase'], state['exit_phase'],
               state['shared_phase'], state['shared_subphase'],
               selected, state['previous'], state['pending'], gate,
               age, len(self.m_native_input_queue)))
        self.m_native_status.setText(label)
        self.m_native_status.setToolTip(
            label +
            '\\nPer-item phases: %s\\nPer-item arrow ages: %s'
            '\\nFirst phases: %s\\nCharacter phases: %s'
            '\\nCharacter ages: %s'
            '\\nLabel phases: %s\\nLabel ages: %s'
            % (state['item_phases'], state['item_ages'],
               state['first_phases'], state['character_phases'],
               state['character_ages'],
               state['label_phases'], state['label_ages']))
        if action:
            self.m_navigation_status.setText('Native: ' + action)

    def play_sounds(self, sounds, music, voices=None):
        """The sounds of one frame of the screen on show, and its music."""
        if self.m_sound.start():
            self.m_sound.settings(self.m_store.m_settings)
            self.m_sound.music(music)
            self.m_sound.play(sounds, voices)

    def _card_sounds(self, sounds):
        bar = self.m_card_screens
        if bar.m_app_id == WISH_APP_ID:
            fighter = bar.m_screen.m_book.m_card.fighter
            banks = WISH_BANKS | {
                FIGHTER_BANK: 'ply/p%02d/p%02dsrn' % (fighter, fighter)}
            if bar.m_screen.m_hums:         # an end comes before a start
                self.m_sound.hum(bar.m_screen.m_hums, banks)
            self.play_sounds(sounds, bar.m_screen.m_music, banks)
        else:
            self.play_sounds(sounds, 'select' if bar.m_app_id == SELECT_APP_ID
                             else 'menu')

    def _native_sounds(self, events):
        """The sounds of the main menu's own events (0x379C80)."""
        sounds = []
        for event in events:
            name = event['event']
            if name == 'entry_sound':           # "Main menu" (0x37A120)
                sounds.append((8, 0))
            elif name == 'start_new_item' and event['previous'] >= 0:
                sounds.append((7, 14))          # 0x37A100
            elif name == 'selection_sound_ready':
                sounds.append((8, (event['index'] + 1) % 8))    # 0x4A9FC0
            elif name == 'begin_exit':          # 0x333E40, 0x333E60
                sounds.append((0, 2 if event['confirmed'] else 3))
            if name in ('selection_sound', 'begin_exit'):
                self.m_sound.hush()             # 0x37A1C0
        return sounds

    def step_native(self):
        if not self.m_native_mode or self.submenu() is not None:
            return None
        inputs = self._next_input()
        self.m_fade.update()
        state = self.m_native_runtime.step(
            fade_busy=self.m_fade.busy(),
            sound_busy=self.m_sound.speaking(), **inputs)
        self.play_sounds(
            self._native_sounds(self.m_native_runtime.m_last_calls),
            'menu', MENU_VOICES)
        for event in self.m_native_runtime.m_last_calls:
            if event['event'] == 'fade_start':
                self.m_fade.start(event['mode'] == 2, event['duration'],
                                  event['x'])
        if state['selected'] >= 0:
            # Synchronize help text/atlas selection from native state; never
            # call c_menu_navigation.select, which would mutate history.
            self.m_navigation.m_selected = state['selected']
            self.m_navigation.m_previous = state['previous']
            self.m_item = state['selected']
            blocked = self.m_item_combo.blockSignals(True)
            try:
                self.m_item_combo.setCurrentIndex(self.m_item)
            finally:
                self.m_item_combo.blockSignals(blocked)
            if state['outer_phase'] == 4:
                self.update_navigation_status('Native route: %s' %
                                              state['completion'])
            else:
                self.update_navigation_status()
        self.update_native_status()
        self.m_canvas.update()
        if state['outer_phase'] == 4:       # the menu has faded out
            route = dict(state['completion'])
            self.reset_native()
            submenu = self._submenu_bar(route['next_app_id'])
            if submenu is not None and submenu.m_view.ready():
                self.open_submenu(route['next_app_id'],
                                  route['mode_selector'])
            else:
                self.route_completed.emit(route)
        return state

    def _next_input(self):
        """A press of the way to the goal, or else what was pressed."""
        runtime = self.m_native_runtime
        if self.m_goal is not None:
            if runtime.m_outer_phase != 2 or runtime.m_pending >= 0:
                return {}
            direction = runtime.m_navigation.way_to(self.m_goal)
            if direction is not None:
                return {'input_mask': DIRECTION_MASKS[direction]}
            self.m_goal = None
        queued = {}     # all since the last frame, or during the walk; once
        for entry in self.m_native_input_queue:
            queued = {**queued, **entry, 'input_mask': queued.get(
                'input_mask', 0) | entry.get('input_mask', 0)}
        self.m_native_input_queue.clear()
        return queued

    def press_play(self):
        """The Play button: a paused menu stays paused when shown again."""
        if self.m_boot.m_waits:
            self.m_boot.open()
            return
        self.toggle_play()
        self.m_stopped = not self.m_playing
        if self.m_stopped:
            self.m_sound.stop()

    def resume(self):
        """Let the native menu run while it can be seen."""
        if (self.m_native_mode and self.m_textures and self.isVisible() and
                not self.m_stopped and not self.m_playing and
                self.submenu() is None):
            self.toggle_play()

    def pad(self, player, button, down, again):
        """A button of a controller, for whatever the canvas shows."""
        submenu = self.submenu()
        if submenu is not None:
            submenu.pad(player, button, down, again)
            return
        name = PAD_MENU.get(button)
        if not down or name is None or self.m_native_mode and again:
            return                          # the menu wants each press alone
        if name in PAD_WAYS:
            self.navigate(PAD_WAYS.index(name))
        elif name in ('confirm', 'cancel'):
            self.inspect_route(name == 'cancel')

    def show_pads(self, names):
        """Tell for a moment who has which controller."""
        self.m_pad_label.setText('   '.join(
            'Player %d: %s' % (player + 1, name or 'keyboard')
            for player, name in enumerate(names)))
        self.m_pad_label.setVisible(True)
        C.QTimer.singleShot(5000, self.m_pad_label.hide)

    def showEvent(self, event):
        super().showEvent(event)
        self.m_pads.start()
        self.resume()

    def hideEvent(self, event):
        if self.m_native_mode and self.m_playing:
            self.toggle_play()
        self.m_sound.stop()
        super().hideEvent(event)

    def toggle_play(self):
        self.m_playing = not self.m_playing
        self.m_play_button.setText('Pause' if self.m_playing else 'Play')
        if self.m_playing:
            self.update_timer()
            self.m_timer.start()
        elif self.m_selection_age is None:
            self.m_timer.stop()

    def update_timer(self):
        self.m_timer.setInterval(1000 // 60)

    def advance(self):
        if not self.m_data:
            self.m_timer.stop()
            return
        if self.m_native_mode:
            if self.m_playing:
                self.step_native()
            return
        rate = self.m_rate_combo.currentData() or 1.0
        if self.m_playing:
            n = len(self.m_data['frames'])
            self.m_time = (self.m_time + rate) % n
            self.m_time_slider.blockSignals(True)
            self.m_time_slider.setValue(min(n - 1, int(round(self.m_time))))
            self.m_time_slider.blockSignals(False)
            self.m_status.setText('Sample %s' % (int(self.m_time) if self.m_time == int(self.m_time) else round(self.m_time, 2)))
        if self.m_selection_age is not None:
            self.m_selection_age += rate
            if self.m_selection_age >= EMPHASIS_DURATION:
                self.m_selection_age = None
                if not self.m_playing:
                    self.m_timer.stop()
        self.m_canvas.update()

    def match_reference_pose(self):
        """Seek to the best visual match, without modifying recovered frames."""
        if self.m_native_mode:
            return
        filename, _filter = W.QFileDialog.getOpenFileName(
            self, 'Choose cropped 4:3 menu screenshot', '',
            'Images (*.png *.jpg *.jpeg *.bmp)')
        if not filename:
            return
        try:
            with Image.open(filename) as image:
                reference = normalize_reference(image)
            self.match_reference_image(reference)
        except (OSError, ValueError, TypeError) as error:
            W.QMessageBox.warning(self, 'Menu frame match', str(error))

    def match_reference_image(self, reference):
        """Compare settled samples 23..119 in the 4:3 presentation only."""
        if self.m_native_mode:
            raise ValueError(
                'Switch to the deprecated diagnostic timeline for screenshot '
                'matching')
        if not self.m_data or not self.m_textures:
            raise ValueError('load the main-menu PIX textures first')
        if reference.size != (256, 192):
            raise ValueError('normalize the screenshot before matching')

        old_time = self.m_time
        old_presentation = self.m_presentation
        old_selection_age = self.m_selection_age
        self.m_reference_matches = []
        W.QApplication.setOverrideCursor(C.Qt.CursorShape.WaitCursor)
        try:
            self.m_presentation = 'tv_4_3'
            self.m_selection_age = None

            def frames():
                # The baked timeline has authored entry/exit periods.
                # Compare only the settled middle period, not the startup
                # or exit, against an unknown screenshot timestamp.
                for tick in range(23, min(120, len(self.m_data['frames']))):
                    self.m_time = float(tick)
                    canvas = G.QImage(
                        512, 384, G.QImage.Format.Format_RGBA8888)
                    canvas.fill(G.QColor('#10151c'))
                    painter = G.QPainter(canvas)
                    try:
                        self.render(painter, C.QRect(0, 0, 512, 384))
                    finally:
                        painter.end()
                    pixels = Image.frombytes(
                        'RGBA', (512, 384), bytes(canvas.constBits()))
                    yield tick, normalize_reference(pixels)

            matches = rank_samples(reference, frames(), top_n=5)
        finally:
            self.m_time = old_time
            self.m_presentation = old_presentation
            self.m_selection_age = old_selection_age
            W.QApplication.restoreOverrideCursor()
        if not matches:
            raise ValueError('no settled animation samples available')
        self.m_reference_matches = matches
        self.m_reference_match_index = 0
        self.show_reference_match()

    def show_reference_match(self):
        if not self.m_reference_matches:
            return
        score, tick = self.m_reference_matches[self.m_reference_match_index]
        if self.m_playing:
            self.toggle_play()
        self.m_time_slider.setValue(tick)
        self.m_time = float(tick)
        self.m_match_status.setText(
            'Match %d/%d: %d (%.2f)' %
            (self.m_reference_match_index + 1,
             len(self.m_reference_matches), tick, score))
        self.m_canvas.update()

    def next_reference_match(self):
        if not self.m_reference_matches:
            return
        self.m_reference_match_index = (
            self.m_reference_match_index + 1) % len(self.m_reference_matches)
        self.show_reference_match()

    def set_presentation(self, index):
        mode = self.m_presentation_combo.itemData(index)
        if mode in ('fit', 'auto', 'tv_4_3', 'wide_16_9',
                    'native_10_7', 'square', 'raw'):
            self.m_presentation = mode
            self.m_scan_combo.setVisible(mode == 'auto')
            if self.m_pcsx2_enabled:
                self.apply_pcsx2_comparison(self.m_pcsx2_settings, True)
            self.m_canvas.update()

    def set_scan_mode(self, index):
        mode = self.m_scan_combo.itemData(index)
        if mode in ('interlaced', 'progressive'):
            self.m_scan_mode = mode
            if self.m_pcsx2_enabled:
                self.apply_pcsx2_comparison(self.m_pcsx2_settings, True)
            self.m_canvas.update()

    def presentation_height(self):
        # Virtual display units at width 512. Source geometry remains 512x448.
        if self.m_presentation == 'auto':
            return 384.0 if self.m_scan_mode == 'interlaced' else 512.0 * 2.0 / 3.0
        return {
            'square': 512.0, 'raw': 448.0,
            'tv_4_3': 384.0, 'wide_16_9': 288.0,
            'native_10_7': 512.0 * 7.0 / 10.0,
        }.get(self.m_presentation, 448.0)

    def render(self, painter, rect):
        self._render_screen(painter, rect)
        if (self.m_native_mode and self.m_textures and
                self.submenu() is None and self.m_fade.m_value > 0.0):
            painter.save()
            self.place_screen(painter, rect)
            painter.fillRect(C.QRectF(0, 0, 512, 448), G.QColor.fromRgbF(
                0.0, 0.0, 0.0, self.m_fade.m_value))
            painter.restore()

    def _render_screen(self, painter, rect):
        painter.fillRect(rect, G.QColor('#10151c'))
        submenu = self.submenu()
        if submenu is not None:
            painter.save()
            self.place_screen(painter, rect)
            submenu.paint(
                painter, self.m_pcsx2_settings.approximate_linear_filter()
                if self.m_pcsx2_enabled else self.m_smooth)
            painter.restore()
            return
        if not self.m_data or not self.m_textures:
            painter.setPen(G.QColor('#e8edf3'))
            text = 'Recovered menu layout not found' if not self.m_data else (
                'Open INFO.DAT and GAME.DAT to display original menu textures')
            painter.drawText(rect, C.Qt.AlignmentFlag.AlignCenter, text)
            return
        # 0x333AE0 omits the menu draw callback once parent phase == 4.
        if self.m_native_mode and self.m_native_runtime.m_outer_phase == 4:
            return
        native_item_active = (
            not self.m_native_mode or
            (self.m_native_runtime.m_selected >= 0 and
             self.m_native_runtime.m_item_phases[
                 self.m_native_runtime.m_selected] != 0))
        n = len(self.m_data['frames'])
        t = self.m_time % n
        i0 = int(t)
        i1 = min(i0 + 1, n - 1)
        frac = t - i0
        frame = interpolate_frames(self.m_data['frames'][i0], self.m_data['frames'][i1], frac)
        item = self.m_data['items'][self.m_item]

        draw_queue = []

        def enqueue(entry, geometry, depth, alpha=1.0):
            if geometry and alpha > 0:
                draw_queue.append({'entry': entry, 'geometry': geometry, 'depth': geometry.get('depth', depth), 'alpha': alpha})

        if self.m_background:
            enqueue(1, self.m_data['background'], 0)
        if self.m_motion:
            if self.m_native_mode:
                # 0x378170: shared draw ordering is banner -> two
                # tile quads -> ten companions -> seven small sprites.
                # These all read recovered child clocks, not sample t.
                banner = self.m_native_runtime.shared_banner_geometry()
                if banner is not None:
                    enqueue(banner['texture_entry'], banner, 99)
                for part in self.m_native_runtime.shared_tile_geometry():
                    enqueue(part['texture_entry'], part['geometry'], 85)
                for part in self.m_native_runtime.companion_geometry():
                    enqueue(part['texture_entry'], part['geometry'], 86)
                for sprite in self.m_native_runtime.shared_small_geometry():
                    enqueue(sprite['texture_entry'], sprite, 5)
            else:
                enqueue(2, frame['banner'], 99)
                for tile in frame['tiles']:
                    enqueue(2, tile, 85)
                for sprite in frame['small']:
                    enqueue(3, sprite, 5)
        # The overlay's visibility/opacity are owned by shared +0xE0
        # and +0xAC, not the diagnostic timeline on native mode.
        shared = self.m_native_runtime.m_shared if self.m_native_mode else None
        tint_visible = (not shared['overlay_hidden']
                        if shared is not None else not frame['hidden'])
        tint_alpha = (shared['overlay_alpha']
                      if shared is not None else frame['alpha'])
        if self.m_tint and tint_visible:
            enqueue(8, self.m_data['tint'], 10, tint_alpha)

        if self.m_native_mode:
            # 0x379E60 draws the pending old item before the current item.
            # First layer, character and label have independent exit ages.
            pending = self.m_native_runtime.m_pending
            if pending >= 0:
                if self.m_first:
                    for part_index, part in enumerate(self.m_data['items'][pending]['first']):
                        geometry = self.m_native_runtime.first_geometry(
                            pending, part['geometry'], component_index=part_index)
                        enqueue(part['texture_entry'], geometry, 47)
                    for part in self.m_native_runtime.first_strip_geometry(pending):
                        enqueue(part['texture_entry'], part['geometry'], 45)
                    # This pool belongs to DRAGON SUMMONING, not the new
                    # selected item. Retain it through pending exit.
                    if pending == 3 and self.m_native_runtime.m_selected != 3:
                        for part in self.m_native_runtime.particle_geometry(pending):
                            enqueue(part['texture_entry'], part['geometry'], 45)
                if self.m_middle and self.m_character_motion:
                    for part in (self.m_native_runtime.character_geometry(
                            pending, include_idle=self.m_idle) or []):
                        enqueue(part['texture_entry'], part['geometry'], 60)
                if self.m_overlay and self.m_label_motion:
                    geometry = self.m_native_runtime.label_geometry(pending)
                    for part in self.m_data['items'][pending]['overlay']:
                        enqueue(part['texture_entry'], geometry, 70)

        active_characters = frame['idle_characters' if self.m_idle else 'characters'][self.m_item]
        if self.m_native_mode and self.m_character_motion:
            native_characters = self.m_native_runtime.character_geometry(
                self.m_item, include_idle=self.m_idle)
            if native_characters is not None:
                active_characters = native_characters
        active_labels = frame['labels']
        # Diagnostic emphasis samples are not the native selection clock.
        selection_sample = (emphasis_sample(self.m_data['frames'], self.m_selection_age)
                            if self.m_selection_effect and not self.m_native_mode else None)

        for group in (('first', 'middle', 'overlay') if native_item_active else ()):
            checked = {'first': self.m_first, 'middle': self.m_middle, 'overlay': self.m_overlay, 'arrows': self.m_arrows}[group]
            if not checked:
                continue
            if group == 'middle' and self.m_character_motion:
                parts = active_characters
            elif group == 'middle':
                parts = item['middle']
            else:
                parts = item[group]
            for part_index, p in enumerate(parts):
                geometry = p['geometry']
                if group == 'first' and self.m_native_mode:
                    geometry = self.m_native_runtime.first_geometry(
                        self.m_item, geometry, component_index=part_index)
                if group == 'overlay' and self.m_label_motion:
                    if self.m_native_mode:
                        geometry = self.m_native_runtime.label_geometry(
                            self.m_item)
                    else:
                        geometry = active_labels[self.m_item]
                if selection_sample and group == 'middle' and self.m_character_motion:
                    sample_group = 'idle_characters' if self.m_idle else 'characters'
                    pulse_group = 'emphasis_idle_characters' if self.m_idle else 'emphasis_characters'
                    baseline = selection_sample[sample_group][self.m_item]
                    emphasized = selection_sample[pulse_group][self.m_item]
                    if emphasized is not None and part_index < len(baseline) and part_index < len(emphasized):
                        geometry = emphasis_geometry(geometry, baseline[part_index]['geometry'],
                                                    emphasized[part_index]['geometry'])
                elif selection_sample and group == 'overlay' and self.m_label_motion:
                    pulse_label = selection_sample['emphasis_labels']
                    if pulse_label is not None:
                        geometry = emphasis_geometry(geometry, selection_sample['labels'][self.m_item],
                                                    pulse_label[self.m_item])
                enqueue(p['texture_entry'], geometry, 47 if group == 'first' else 60 if group == 'middle' else 70)

            if group == 'first' and self.m_first:
                strips = (self.m_native_runtime.first_strip_geometry(self.m_item)
                          if self.m_native_mode else frame['strips'][self.m_item])
                for p in strips:
                    enqueue(p['texture_entry'], p['geometry'], 45)
                if self.m_native_mode:
                    # 0x37A910: literal+decoration sprites precede
                    # the 0x37AEE0 Dragon particle pass.
                    for p in self.m_native_runtime.particle_geometry(self.m_item):
                        enqueue(p['texture_entry'], p['geometry'], 45)

        if self.m_arrows and native_item_active:
            for part in arrow_parts(self.m_menu_report, self.m_item, self.m_navigation.m_previous):
                geometry = part['geometry']
                if self.m_arrow_bob:
                    arrow_age = self.m_time
                    if self.m_native_mode:
                        arrow_age = self.m_native_runtime.m_item_ages[self.m_item]
                    geometry = bobbed_arrow_geometry(geometry, arrow_age)
                enqueue(0, geometry, 95)

        # Preserve the recovered EE submission order in draw_queue:
        # 0x379E60 issues shared, pending, current, then arrows.
        # QPainter has no PS2 GS depth buffer, so painting those calls
        # directly would allow the later small sprite #2 (depth 5)
        # to erase the earlier MAIN MENU banner (depth 99). The PCSX2
        # reference proves that this must NOT happen.
        # Until GS TEST/ZBUF/ALPHA are fully recovered, use a stable
        # back-to-front software approximation while leaving source
        # submission order intact. Equal depths retain native order.
        painter_queue = software_painter_order(draw_queue)

        painter.save()
        smooth = (self.m_pcsx2_settings.approximate_linear_filter()
                  if self.m_pcsx2_enabled else self.m_smooth)
        painter.setRenderHint(G.QPainter.RenderHint.SmoothPixmapTransform, smooth)
        self.place_screen(painter, rect)

        for q in painter_queue:
            self.draw_sprite(painter, q['entry'], q['geometry'], q['alpha'])

        # 0x37BF60 renders the help component in phases 1, 2, 3.
        # It is not tied to whether the selected item is already active.
        # Diagnostic mode intentionally retains its older help overlay.
        if self.m_help_panel and (not self.m_native_mode or
                self.m_native_runtime.m_help_state['phase'] != 0):
            self.draw_help_panel(painter)

        painter.restore()

    def place_screen(self, painter, rect):
        """Map the 512x448 screen onto the widget and clip to it."""
        # 512x448 recovered coordinates never change. Fit deliberately fills
        # the complete widget; the remaining choices preserve their aspect ratio.
        display_height = self.presentation_height()
        if self.m_presentation == 'fit':
            scale_x = rect.width() / 512.0
            scale_y = rect.height() / 448.0
            offset_x, offset_y = rect.x(), rect.y()
        else:
            scale = min(rect.width() / 512.0, rect.height() / display_height)
            scale_x = scale
            scale_y = scale * display_height / 448.0
            offset_x = rect.x() + (rect.width() - 512.0 * scale) / 2.0
            offset_y = rect.y() + (rect.height() - display_height * scale) / 2.0
        painter.translate(offset_x, offset_y)
        painter.scale(scale_x, scale_y)
        painter.setClipRect(C.QRectF(0, 0, 512, 448))

    def draw_help_panel(self, painter):
        """Draw the game's archive-backed help artwork and FFON glyphs.

        Native mode uses the component's own ELF-derived position, sprite
        UV bounds, and fixed FFON scale. The diagnostic viewer deliberately
        retains its earlier screenshot-calibrated placement for comparison.
        """
        painter.save()
        smooth = (self.m_pcsx2_settings.approximate_linear_filter()
                  if self.m_pcsx2_enabled else False)
        painter.setRenderHint(G.QPainter.RenderHint.SmoothPixmapTransform, smooth)

        native_layout = None
        if self.m_native_mode:
            help_state = self.m_native_runtime.m_help_state
            native_layout = native_help_layout(
                self.m_item, help_state['x'], help_state['y'])

        # Atlas 4 contains the original panel sprite; no substitute border.
        panel = self.m_textures.get(4)
        if panel is not None and not panel.isNull():
            if native_layout is not None:
                # 0x37BEB0 sets (0,0)-(464,176) on the *whole*
                # texture. Transparent source margins are meaningful:
                # alpha-bounds cropping would shift the visible frame.
                painter.drawPixmap(
                    C.QRectF(*native_layout['panel_rect']), panel,
                    C.QRectF(*HELP_FRAME_SOURCE_BOUNDS))
            elif self.m_help_panel_uv is not None:
                painter.drawPixmap(
                    C.QRectF(*HELP_PANEL_RECT), panel, self.m_help_panel_uv)

        if self.m_help_font is None or (native_layout is not None and
                self.m_native_runtime.m_help_state['phase'] != 2):
            # 0x36980 / +0x20: text is drawn only after entry has
            # completed, not during the sprite's entry/exit curves.
            painter.restore()
            return

        if native_layout is None:
            # Provisional screenshot-calibrated diagnostic text clipping.
            # The ELF's FFON call does not supply this specific rectangle.
            painter.setClipRect(
                C.QRectF(*HELP_TEXT_CLIP),
                C.Qt.ClipOperation.IntersectClip)

        pixmaps = [self.help_line_pixmap(line)
                   for line in self.m_navigation.help_lines()[:4]]
        if native_layout is not None:
            # 0x37C1C0 passes one 0.75f scale to 0x2CDCA0 and moves
            # Y by 25.0f for every line. Never fit each line to width.
            scale = native_layout['font_scale']
            for origin, pixmap in zip(native_layout['line_origins'], pixmaps):
                if pixmap is None or pixmap.isNull():
                    continue
                painter.drawPixmap(
                    C.QRectF(origin[0], origin[1],
                             pixmap.width() * scale, pixmap.height() * scale),
                    pixmap, C.QRectF(0, 0, pixmap.width(), pixmap.height()))
        else:
            # Preserve pre-existing 140-frame diagnostic display.
            widths = [pixmap.width() for pixmap in pixmaps
                      if pixmap is not None and not pixmap.isNull()]
            if widths:
                scale = min(1.0, HELP_TEXT_MAX_WIDTH / max(widths))
                for index, pixmap in enumerate(pixmaps):
                    if pixmap is None or pixmap.isNull():
                        continue
                    painter.drawPixmap(
                        C.QRectF(*help_text_row_rect(
                            index, pixmap.width(), pixmap.height(), scale)),
                        pixmap, C.QRectF(0, 0, pixmap.width(), pixmap.height()))
        painter.restore()

    def draw_sprite(self, painter, entry, geometry, alpha):
        pixmap = self.m_textures.get(entry)
        if pixmap is None or pixmap.isNull():
            return
        uv = geometry['uv_endpoints']
        verts = geometry['vertices']
        du = uv[2] - uv[0]
        dv = uv[3] - uv[1]
        if not du or not dv:
            return
        p0 = verts[0]
        p1 = verts[1]
        p2 = verts[2]
        a = (p1[0] - p0[0]) / du
        b = (p1[1] - p0[1]) / du
        c = (p2[0] - p0[0]) / dv
        d = (p2[1] - p0[1]) / dv
        tx = p0[0] - uv[0] * a - uv[1] * c
        ty = p0[1] - uv[0] * b - uv[1] * d

        path = G.QPainterPath()
        path.moveTo(p0[0], p0[1])
        path.lineTo(p1[0], p1[1])
        path.lineTo(verts[3][0], verts[3][1])
        path.lineTo(p2[0], p2[1])
        path.closeSubpath()

        painter.save()
        smooth = (self.m_pcsx2_settings.approximate_linear_filter()
                  if self.m_pcsx2_enabled else
                  self.m_smooth or
                  ((abs(du) == 1 and abs(dv) > 4) or
                   (abs(dv) == 1 and abs(du) > 4)))
        painter.setRenderHint(G.QPainter.RenderHint.SmoothPixmapTransform, smooth)
        painter.setOpacity(alpha)
        painter.setClipPath(path, C.Qt.ClipOperation.IntersectClip)
        transform = G.QTransform(a, b, c, d, tx, ty)
        painter.setTransform(transform, True)
        painter.drawPixmap(0, 0, pixmap)
        painter.restore()

        if self.m_bounds:
            painter.save()
            painter.setPen(G.QPen(G.QColor('#ffb347'), 0.7))
            painter.drawPath(path)
            painter.restore()