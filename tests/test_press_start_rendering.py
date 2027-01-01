"""Offscreen rendering and existing-tab regression tests for Press Start M1."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import shiboken6
import unittest

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.boot.press_start_preview import c_press_start_preview
from arika.boot.press_start_rendering import (
    decode_press_start_texture, load_press_start_archive_images,
    render_press_start_image, press_start_comparison_image,
    press_start_comparison_metrics,
    raster_press_start_copyright, raster_press_start_copyright_glyph_quads,
    load_press_start_archive_font, tint_press_start_ffon,
    native_press_start_ffon_rect, verify_press_start_font_draw_elf,
    PRESS_START_FONT_DRAW_QUANTIZATION, FONT_COVERAGE_MODELS,
    FONT_4BIT_ALPHA_FACTOR, press_start_font_model,
)
from arika.boot.press_start_resources import PRESS_START_RESOURCE_KEYS
from test_logo_preview import synthetic_tim2_rgba32, synthetic_fpix


class PressStartRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.m_views = []

    def tearDown(self):
        for view in self.m_views:
            if shiboken6.isValid(view):
                view.close()
                shiboken6.delete(view)
        self.m_app.processEvents()

    @staticmethod
    def texture(color, width=512, height=512):
        image = G.QImage(width, height, G.QImage.Format.Format_RGBA8888)
        image.fill(G.QColor(*color))
        return image

    def test_decode_only_unambiguous_original_tim2(self):
        tim2 = synthetic_tim2_rgba32()
        image = decode_press_start_texture(tim2)
        self.assertEqual((image.width(), image.height()), (512, 512))
        self.assertEqual(image.pixelColor(0, 0).red(), 111)
        self.assertEqual(decode_press_start_texture(synthetic_fpix(tim2))
                         .pixelColor(2, 3).blue(), 191)
        with self.assertRaisesRegex(ValueError, 'unambiguous'):
            decode_press_start_texture(synthetic_fpix(tim2, tim2))
        with self.assertRaisesRegex(ValueError, 'unsupported'):
            decode_press_start_texture(b'PNG')
        with self.assertRaises(TypeError):
            decode_press_start_texture('not bytes')

    def test_exact_resource_matching_rejects_ambiguous_and_short(self):
        pix = synthetic_tim2_rgba32()
        images, errors = load_press_start_archive_images({
            'DIS\\D03\\D03T0101.PIX': pix,
            '/dis/d03/d03t0103': synthetic_fpix(pix),
            'DIS/D05/D05T0101.PIX': pix,
            'dis/main_menu.pix': b'ignored',
        })
        self.assertTrue(all(image is not None for image in images))
        self.assertEqual(errors, [None, None, None])
        images, errors = load_press_start_archive_images({
            'dis/d03/d03t0101': pix,
            'dis/d03/d03t0101.pix': pix,
            'dis/d03/d03t0103': synthetic_tim2_rgba32(16, 16),
        })
        self.assertIsNone(images[0])
        self.assertIn('ambiguous', errors[0])
        self.assertIsNone(images[1])
        self.assertIn('smaller', errors[1])
        self.assertIsNone(images[2])
        self.assertIn('not found', errors[2])
        with self.assertRaises(TypeError):
            load_press_start_archive_images([])

    def test_source_atlas_extents_are_required_for_all_original_draws(self):
        images, errors = load_press_start_archive_images({
            'dis/d03/d03t0101.pix': synthetic_tim2_rgba32(257, 306),
            'dis/d03/d03t0103.pix': synthetic_tim2_rgba32(512, 448),
            'dis/d05/d05t0101.pix': synthetic_tim2_rgba32(32, 110),
        })
        self.assertIsNone(images[0])
        self.assertIn('smaller than native sprite source', errors[0])
        self.assertIsNotNone(images[1])
        self.assertIsNone(images[2])
        self.assertIn('smaller than native sprite source', errors[2])

    def test_background_then_foreground_native_geometry(self):
        foreground = self.texture((0, 250, 0, 255), 300, 320)
        background = self.texture((200, 0, 0, 255))
        third = self.texture((0, 0, 250, 255))
        image = render_press_start_image((foreground, background, third))
        self.assertEqual((image.width(), image.height()), (512, 448))
        outer = image.pixelColor(0, 0)
        self.assertGreaterEqual(outer.red(), 118)
        self.assertLessEqual(outer.red(), 122)
        self.assertEqual(outer.green(), 0)
        self.assertEqual(image.pixelColor(128, 28).green(), 250)
        self.assertEqual(image.pixelColor(384, 333).green(), 250)
        self.assertGreaterEqual(image.pixelColor(385, 333).red(), 118)
        # The unverified dynamic third sprite must NOT be drawn arbitrarily.
        self.assertEqual(image.pixelColor(450, 400).blue(), 0)
        self.assertIsNone(render_press_start_image((None, None, third)))
        with self.assertRaises(ValueError):
            render_press_start_image((foreground, background))

    def test_compare_keeps_reference_separate_from_reconstruction(self):
        reconstruction = self.texture((6, 30, 80, 255), 512, 448)
        reference = self.texture((90, 20, 8, 255), 640, 480)
        combined = press_start_comparison_image(reconstruction, reference)
        self.assertEqual((combined.width(), combined.height()), (1280, 480))
        self.assertEqual(combined.pixelColor(10, 10).blue(), 80)
        self.assertEqual(combined.pixelColor(900, 10).red(), 90)
        self.assertEqual(reconstruction.pixelColor(10, 10).red(), 6)
        with self.assertRaises(ValueError):
            press_start_comparison_image(None, reference)

    def test_existing_tab_uses_real_resources_and_resets_on_archive(self):
        viewer = c_press_start_preview()
        self.m_views.append(viewer)
        pix = synthetic_tim2_rgba32()
        mapping = {key + '.pix': pix for key in PRESS_START_RESOURCE_KEYS}
        self.assertEqual(viewer.load_archive_assets(mapping), 3)
        self.assertIsNotNone(viewer.current_reconstruction())
        self.assertIn('decoded resources 3/3', viewer.m_status.text())
        self.assertEqual(viewer.m_view_mode.currentIndex(), 0)
        visible = self.texture((4, 90, 170, 255), 640, 480)
        hidden = self.texture((7, 40, 20, 255), 640, 480)
        viewer.load_reference_capture(visible, True)
        viewer.load_reference_capture(hidden, False)
        viewer.m_view_mode.setCurrentIndex(1)
        self.assertEqual(viewer.m_canvas.pixmap().isNull(), False)
        original = viewer.current_reconstruction().pixelColor(0, 0)
        viewer.m_prompt_visible.setChecked(False)
        self.assertEqual(viewer.current_reconstruction().pixelColor(0, 0),
                         original)
        viewer.m_play.click()
        self.assertTrue(viewer.m_timer.isActive())
        self.assertEqual(viewer.load_archive_assets({}), 0)
        self.assertFalse(viewer.m_timer.isActive())
        self.assertIsNone(viewer.current_reconstruction())
        self.assertIsNone(viewer.m_reference_visible)
        self.assertEqual(viewer.m_runtime.snapshot()['updates'], 0)
        self.assertEqual(viewer.m_view_mode.currentIndex(), 0)
        self.assertIn('decoded resources 0/3', viewer.m_status.text())


    def test_native_copyright_symbols_use_third_original_texture(self):
        background = self.texture((100, 10, 20, 255))
        symbols = self.texture((0, 0, 0, 0))
        painter = G.QPainter(symbols)
        painter.fillRect(C.QRect(15, 97, 17, 17),
                         G.QColor(20, 255, 80, 255))
        painter.end()
        native = render_press_start_image((None, background, symbols))
        self.assertEqual(native.pixelColor(68, 382).green(), 255)
        self.assertEqual(native.pixelColor(68, 399).green(), 255)
        self.assertEqual(native.pixelColor(68, 381).green(), 6)
        self.assertEqual(native.pixelColor(450, 420).green(), 6)

    def test_atlas_prompt_visibility_uses_three_elf_case_one_rectangles(self):
        foreground = self.texture((0, 0, 0, 0))
        painter = G.QPainter(foreground)
        painter.fillRect(C.QRect(0, 357, 99, 30),
                         G.QColor(0, 255, 0, 255))
        painter.fillRect(C.QRect(204, 357, 74, 30),
                         G.QColor(0, 0, 255, 255))
        painter.fillRect(C.QRect(99, 357, 105, 30),
                         G.QColor(255, 255, 0, 255))
        painter.end()
        background = self.texture((100, 20, 0, 255))
        hidden = render_press_start_image(
            (foreground, background, None), prompt_visible=False)
        visible = render_press_start_image(
            (foreground, background, None), prompt_visible=True)
        self.assertEqual(hidden.pixelColor(118, 345).green(), 12)
        self.assertEqual(visible.pixelColor(118, 345).green(), 255)
        self.assertEqual(visible.pixelColor(219, 345).blue(), 255)
        self.assertEqual(visible.pixelColor(295, 345).red(), 255)
        self.assertEqual(hidden.pixelColor(399, 345).red(), 60)
        with self.assertRaises(ValueError):
            render_press_start_image(
                (foreground, background, None), prompt_visible=1)

    def test_ffon_tint_preserves_glyph_coverage_and_changes_rgb(self):
        glyph = G.QImage(8, 8, G.QImage.Format.Format_RGBA8888)
        glyph.fill(C.Qt.GlobalColor.transparent)
        glyph.setPixelColor(1, 1, G.QColor(255, 255, 255, 255))
        glyph.setPixelColor(2, 2, G.QColor(255, 255, 255, 128))
        shadow = tint_press_start_ffon(glyph, .25)
        foreground = tint_press_start_ffon(glyph, 1.0)
        self.assertEqual(shadow.pixelColor(1, 1),
                         G.QColor(64, 64, 64, 255))
        self.assertEqual(foreground.pixelColor(1, 1),
                         G.QColor(255, 255, 255, 255))
        self.assertEqual(shadow.pixelColor(0, 0).alpha(), 0)
        # 4bpp font coverage must not turn into 25%-opaque white.
        self.assertEqual(shadow.pixelColor(2, 2).alpha(), 128)
        self.assertAlmostEqual(shadow.pixelColor(2, 2).red(),
                               64, delta=2)
        for value in (-.1, 1.01, None, True, float('nan')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                tint_press_start_ffon(glyph, value)

    def test_shadow_is_dark_tint_and_fade_remains_separate(self):
        glyph = self.texture((255, 255, 255, 255), 20, 20)
        background = self.texture((200, 200, 200, 255))
        images = (None, background, None)
        full = render_press_start_image(
            images, copyright_images=(glyph, glyph), fade_alpha=1.0)
        half = render_press_start_image(
            images, copyright_images=(glyph, glyph), fade_alpha=.5)
        # 20-pixel source at native scale ~.67 occupies ~13.4 pixels.
        # (100,395) is inside the shadow (88,383), but outside
        # the white foreground glyph (86,381).
        shadow = full.pixelColor(100, 395)
        white = full.pixelColor(87, 382)
        base = full.pixelColor(110, 390)
        faded = half.pixelColor(100, 395)
        self.assertLess(shadow.red(), base.red())
        self.assertGreater(white.red(), base.red())
        self.assertGreater(faded.red(), shadow.red())
        self.assertLess(faded.red(), base.red())

    def test_original_ffon_uses_shared_native_raster(self):
        from test_menu_ffon_native import synthetic_font
        font, data = synthetic_font()
        images = raster_press_start_copyright(font, data)
        self.assertEqual(len(images), 2)
        self.assertEqual(images[0].height(), 24)
        self.assertEqual(images[0].width(),
                         12 * len('1989 BIRD STUDIO/SHUEISHA, TOEI ANIMATION'))
        self.assertTrue(any(images[0].pixelColor(x, 0).alpha() != 0
                            for x in range(images[0].width())))
        blank, data, error = load_press_start_archive_font({})
        self.assertIsNone(blank)
        self.assertIsNone(data)
        self.assertIn('not found', error)

    def test_copyright_uses_native_half_width_ffon_source_cells(self):
        from test_menu_ffon_native import synthetic_font
        from arika.boot.press_start_copyright import COPYRIGHT_LINES
        font, raw = synthetic_font()
        raw = bytearray(raw)
        # Nonblank x=13 of the 24-wide A bitmap is outside the
        # native ASCII width=12. It must not bleed onto following text.
        raw[6] = 0xf0
        text = raster_press_start_copyright(font, bytes(raw))[0]
        index = COPYRIGHT_LINES[0].index('A')
        self.assertEqual(text.pixelColor(index * 12, 0).alpha(), 255)
        self.assertEqual(text.pixelColor(index * 12 + 13, 0).alpha(), 0)
        self.assertEqual(text.width(), 12 * len(COPYRIGHT_LINES[0]))

    def test_original_glyph_destinations_round_to_native_integer_quads(self):
        from arika.boot.press_start_copyright import (
            native_copyright_draws, COPYRIGHT_FONT_SCALE,
        )
        from arika.menu.menu_ffon_native import native_help_glyph_origins

        image = self.texture((255, 255, 255, 255), 12, 24)
        operations = native_copyright_draws()
        foreground = operations[2]
        shadow = operations[0]
        origins, _ = native_help_glyph_origins(
            'A' * 18, COPYRIGHT_FONT_SCALE)

        self.assertEqual(
            native_press_start_ffon_rect(foreground, origins[0], image),
            C.QRect(86, 381, 8, 16))
        self.assertEqual(
            native_press_start_ffon_rect(shadow, origins[0], image),
            C.QRect(88, 383, 8, 16))
        self.assertEqual(
            native_press_start_ffon_rect(foreground, origins[12], image),
            C.QRect(182, 381, 8, 16))
        self.assertEqual(
            native_press_start_ffon_rect(foreground, origins[13], image),
            C.QRect(191, 381, 8, 16))
        # Cumulative float32 positions yield a 9px step occasionally,
        # rather than subpixel blending over neighbouring glyphs.
        self.assertEqual(
            native_press_start_ffon_rect(foreground, origins[13], image).x() -
            native_press_start_ffon_rect(foreground, origins[12], image).x(),
            9)
        self.assertEqual(
            native_press_start_ffon_rect(foreground, origins[13], image).width(),
            8)
        for value in (None, float('nan'), float('inf'), '0'):
            with self.subTest(origin=value):
                with self.assertRaises(ValueError):
                    native_press_start_ffon_rect(foreground, value, image)

    def test_native_font_draw_quantization_has_elf_opcode_oracle(self):
        import os
        from pathlib import Path
        self.assertEqual(len(PRESS_START_FONT_DRAW_QUANTIZATION), 7)
        with self.assertRaisesRegex(ValueError, 'EU-beta ELF'):
            verify_press_start_font_draw_elf(b'not the original ELF')
        elf_path = os.environ.get('SDBZ_EU_BETA_ELF')
        if not elf_path:
            self.skipTest('Original EU-beta ELF omitted from CI')
        result = verify_press_start_font_draw_elf(
            Path(elf_path).read_bytes())
        self.assertTrue(result['quantized_positions_and_dimensions'])
        self.assertEqual(result['glyph_draw'], '0x199ee0')

    def test_ffon_source_luminance_and_4bit_alpha_are_diagnostic_only(self):
        glyph = G.QImage(2, 1, G.QImage.Format.Format_RGBA8888)
        glyph.fill(C.Qt.GlobalColor.transparent)
        glyph.setPixelColor(0, 0, G.QColor(170, 170, 170, 170))
        glyph.setPixelColor(1, 0, G.QColor(255, 255, 255, 255))
        current = tint_press_start_ffon(glyph, 1.0)
        source = tint_press_start_ffon(
            glyph, 1.0, preserve_luminance=True)
        self.assertEqual(current.pixelColor(0, 0),
                         G.QColor(255, 255, 255, 170))
        self.assertEqual(source.pixelColor(0, 0),
                         G.QColor(170, 170, 170, 170))
        self.assertEqual(current.pixelColor(1, 0),
                         source.pixelColor(1, 0))
        dark = tint_press_start_ffon(
            glyph, .25, preserve_luminance=True)
        self.assertAlmostEqual(
            dark.pixelColor(0, 0).red(), 42, delta=1)
        self.assertEqual(dark.pixelColor(0, 0).alpha(), 170)
        for mode, expect in (
                ('coverage_alpha', (False, 1.0)),
                ('coverage_alpha_4bit',
                 (False, FONT_4BIT_ALPHA_FACTOR)),
                ('coverage_luminance', (True, 1.0)),
                ('coverage_luminance_4bit',
                 (True, FONT_4BIT_ALPHA_FACTOR))):
            self.assertEqual(press_start_font_model(mode), expect)
        for value in (None, True, 0, 'random', 'coverage_gamma'):
            with self.subTest(mode=value), self.assertRaises(ValueError):
                press_start_font_model(value)
        with self.assertRaisesRegex(ValueError, 'selector'):
            tint_press_start_ffon(glyph, 1.0, preserve_luminance=1)
        self.assertEqual(len(FONT_COVERAGE_MODELS), 4)

    def test_comparison_scores_font_hypotheses_without_replacing_reference(self):
        from test_menu_ffon_native import synthetic_font
        font, raw = synthetic_font()
        raw = bytearray(raw)
        # Native FFON 4-bit intensity=10 out of 15 creates a partial glyph.
        raw[0] = 0x0a
        quads = raster_press_start_copyright_glyph_quads(
            font, bytes(raw))
        luminance = raster_press_start_copyright_glyph_quads(
            font, bytes(raw), preserve_luminance=True)
        background = self.texture((100, 30, 20, 255))
        images = (None, background, None)
        reference = render_press_start_image(
            images, copyright_quads=quads)
        result = press_start_comparison_metrics(
            images, None, reference, copyright_quads=quads,
            copyright_quads_luminance=luminance)
        visible = result['reference_states']['visible']
        scores = visible['copyright_coverage_models']
        self.assertEqual(set(scores), set(FONT_COVERAGE_MODELS))
        self.assertEqual(scores['coverage_alpha'], 0.0)
        self.assertEqual(visible['best_diagnostic_model'],
                         'coverage_alpha')
        self.assertGreater(scores['coverage_alpha_4bit'], 0.0)
        self.assertGreater(scores['coverage_luminance'], 0.0)
        self.assertIsNone(result['reference_states'].get('hidden'))
        self.assertEqual(reference.pixelColor(86, 381).alpha(), 255)

    def test_editor_explicit_font_hypotheses_keep_default_rendering(self):
        viewer = c_press_start_preview()
        self.m_views.append(viewer)
        self.assertEqual(viewer.m_ffon_model.currentData(),
                         'coverage_alpha')
        self.assertIn('Unverified', viewer.m_ffon_model.toolTip())
        viewer.m_ffon_model.setCurrentIndex(3)
        self.assertEqual(viewer.m_ffon_model.currentData(),
                         'coverage_luminance_4bit')
        pix = synthetic_tim2_rgba32()
        viewer.load_archive_assets({
            key + '.pix': pix for key in PRESS_START_RESOURCE_KEYS
        })
        self.assertEqual(viewer.m_ffon_model.currentData(),
                         'coverage_alpha')
        self.assertIsNotNone(viewer.current_reconstruction())

    def test_copyright_uses_individual_float32_native_glyph_quads(self):
        from test_menu_ffon_native import synthetic_font
        from arika.menu.menu_ffon_native import native_help_glyph_origins
        from arika.boot.press_start_copyright import (
            COPYRIGHT_LINES, COPYRIGHT_FONT_SCALE,
        )
        font, raw = synthetic_font()
        quads = raster_press_start_copyright_glyph_quads(font, raw)
        self.assertEqual(len(quads), 2)
        first = COPYRIGHT_LINES[0]
        origins, total_width = native_help_glyph_origins(
            first, COPYRIGHT_FONT_SCALE)
        self.assertAlmostEqual(
            total_width, len(first) * 12 * COPYRIGHT_FONT_SCALE, delta=.001)
        supported = [(ch, offset) for ch, offset in zip(first, origins)
                     if ch in 'AB']
        self.assertEqual(len(quads[0]), len(supported))
        for (character, expected_x), (actual_x, shadow, face) in zip(
                supported, quads[0]):
            self.assertEqual(actual_x, expected_x)
            self.assertEqual((shadow.width(), shadow.height()), (12, 24))
            self.assertEqual((face.width(), face.height()), (12, 24))
            self.assertEqual(shadow.pixelColor(0, 0),
                             G.QColor(64, 64, 64, 255))
            self.assertEqual(face.pixelColor(0, 0),
                             G.QColor(255, 255, 255, 255))
        self.assertTrue(any(
            abs(origin - round(origin)) > .01
            for origin, _, _ in quads[0]))

        background = self.texture((120, 80, 40, 255))
        image = render_press_start_image(
            (None, background, None), copyright_quads=quads)
        self.assertEqual((image.width(), image.height()), (512, 448))
        self.assertTrue(any(
            image.pixelColor(x, y).red() > 80
            for x in range(120, 155)
            for y in range(380, 400)))
        for invalid in ((), ((),), ((None,), ())):
            with self.subTest(quads=repr(invalid)):
                with self.assertRaises(ValueError):
                    render_press_start_image(
                        (None, background, None), copyright_quads=invalid)

    def test_quads_can_be_compared_against_both_original_prompt_states(self):
        from test_menu_ffon_native import synthetic_font
        font, raw = synthetic_font()
        quads = raster_press_start_copyright_glyph_quads(font, raw)
        background = self.texture((120, 80, 40, 255))
        images = (None, background, None)
        candidate = render_press_start_image(
            images, copyright_quads=quads)
        stats = press_start_comparison_metrics(
            images, candidate, candidate,
            copyright_quads=quads)
        self.assertEqual(
            stats['reference_states']['hidden']
            ['copyright_region']['all_pixels']['mean_absolute_error'], 0.0)
        self.assertEqual(
            stats['reference_states']['visible']
            ['copyright_region']['all_pixels']['mean_absolute_error'], 0.0)

    def test_native_prompt_clock_steps_without_replacing_reference_toggle(self):
        viewer = c_press_start_preview()
        self.m_views.append(viewer)
        pix = synthetic_tim2_rgba32()
        mapping = {key + '.pix': pix for key in PRESS_START_RESOURCE_KEYS}
        viewer.load_archive_assets(mapping)
        self.assertFalse(viewer.m_prompt_clock.visible)
        viewer.m_delta.setValue(1.25)
        viewer.m_step.click()
        self.assertTrue(viewer.m_prompt_clock.visible)
        self.assertIn('native prompt 1.2500 s (visible)',
                      viewer.m_status.text())
        viewer.m_clock_enabled.setChecked(False)
        viewer.m_delta.setValue(1.0)
        viewer.m_step.click()
        self.assertEqual(viewer.m_prompt_clock.phase, 1.25)
        viewer.m_prompt_visible.setChecked(False)
        self.assertTrue(viewer.m_prompt_clock.visible)
        viewer.m_clock_enabled.setChecked(True)
        viewer.m_delta.setValue(2.0)
        viewer.m_step.click()
        self.assertFalse(viewer.m_prompt_clock.visible)
        self.assertEqual(viewer.m_prompt_clock.phase, 0.0)
        viewer.reset()
        self.assertEqual(viewer.m_prompt_clock.phase, 0.0)
        viewer.load_archive_assets({})
        self.assertIsNone(viewer.m_copyright_images)


    def test_all_prompt_cases_render_from_original_atlas(self):
        foreground = self.texture((0, 0, 0, 0))
        painter = G.QPainter(foreground)
        try:
            painter.fillRect(C.QRect(278, 357, 92, 30),
                             G.QColor(255, 40, 80, 255))
            painter.fillRect(C.QRect(0, 357, 99, 30),
                             G.QColor(20, 255, 50, 255))
        finally:
            painter.end()
        background = self.texture((100, 0, 0, 255))
        for case, initial_x in ((0, 154), (1, 116), (2, 88),
                                (3, 86), (4, 118)):
            with self.subTest(case=case):
                rendered = render_press_start_image(
                    (foreground, background, None),
                    prompt_visible=True, prompt_case=case)
                pixel = rendered.pixelColor(initial_x, 344)
                if case < 2:
                    self.assertGreater(pixel.green(), 240)
                else:
                    self.assertEqual(pixel.red(), 255)
                self.assertEqual(pixel.alpha(), 255)
        with self.assertRaisesRegex(ValueError, 'unsupported native prompt'):
            render_press_start_image(
                (foreground, background, None),
                prompt_visible=True, prompt_case=5)

    def test_native_prompt_case_selector_is_diagnostic(self):
        viewer = c_press_start_preview()
        self.m_views.append(viewer)
        pix = synthetic_tim2_rgba32()
        viewer.load_archive_assets({
            key + '.pix': pix for key in PRESS_START_RESOURCE_KEYS
        })
        self.assertEqual(viewer.m_prompt_case.currentData(), 1)
        self.assertIn('diagnostic', viewer.m_prompt_case.toolTip().lower())
        viewer.m_prompt_case.setCurrentIndex(3)
        self.assertEqual(viewer.m_prompt_case.currentData(), 3)
        self.assertIn('prompt case 3', viewer.m_status.text())
        viewer.m_delta.setValue(1.25)
        viewer.m_step.click()
        self.assertTrue(viewer.m_prompt_clock.visible)
        self.assertEqual(viewer.m_prompt_case.currentData(), 3)
        viewer.reset()
        self.assertEqual(viewer.m_prompt_case.currentData(), 3)
        self.assertEqual(viewer.load_archive_assets({}), 0)
        self.assertEqual(viewer.m_prompt_case.currentData(), 1)



    def test_both_pcsx2_states_have_explicit_pixel_error_metrics(self):
        foreground = self.texture((0, 0, 0, 0))
        background = self.texture((100, 40, 20, 255))
        hidden = render_press_start_image((foreground, background, None),
                                          prompt_visible=False)
        visible = render_press_start_image((foreground, background, None),
                                           prompt_visible=True)
        result = press_start_comparison_metrics(
            (foreground, background, None), hidden, visible)
        self.assertEqual(result['prompt_case'], 1)
        for state in ('hidden', 'visible'):
            data = result['reference_states'][state]
            self.assertEqual(data['all_pixels']['mean_absolute_error'], 0)
            self.assertEqual(data['all_pixels']['root_mean_square_error'], 0)
            self.assertEqual(data['registration'], 'none')
            copyright_region = data['copyright_region']
            self.assertEqual(copyright_region['native_rect'],
                             [60, 375, 480, 416])
            self.assertEqual(
                copyright_region['all_pixels']['mean_absolute_error'], 0)
        shifted = self.texture((0, 0, 0, 255), 512, 448)
        errors = press_start_comparison_metrics(
            (foreground, background, None), hidden, shifted)
        self.assertEqual(
            errors['reference_states']['hidden']['all_pixels']
            ['mean_absolute_error'], 0)
        self.assertGreater(
            errors['reference_states']['visible']['all_pixels']
            ['mean_absolute_error'], 0)
        hidden_only = press_start_comparison_metrics(
            (foreground, background, None), hidden, None)
        self.assertEqual(set(hidden_only['reference_states']), {'hidden'})
        self.assertEqual(hidden_only['missing_states'], ['visible'])
        self.assertEqual(
            hidden_only['reference_states']['hidden']['all_pixels']
            ['mean_absolute_error'], 0.0)
        visible_only = press_start_comparison_metrics(
            (foreground, background, None), None, visible)
        self.assertEqual(set(visible_only['reference_states']), {'visible'})
        self.assertEqual(visible_only['missing_states'], ['hidden'])
        with self.assertRaisesRegex(ValueError, 'at least one original'):
            press_start_comparison_metrics(
                (foreground, background, None), None, None)

    def test_editor_measurement_is_explicit_and_invalidated_by_case_change(self):
        viewer = c_press_start_preview()
        self.m_views.append(viewer)
        pix = synthetic_tim2_rgba32()
        viewer.load_archive_assets({
            key + '.pix': pix for key in PRESS_START_RESOURCE_KEYS
        })
        self.assertFalse(viewer.m_measure.isEnabled())
        reconstruction = viewer.current_reconstruction()
        # A 512x448 logical PS2 frame is NOT a valid 4:3 screenshot crop.
        reference = reconstruction.scaled(
            640, 480, C.Qt.AspectRatioMode.IgnoreAspectRatio,
            C.Qt.TransformationMode.SmoothTransformation)
        viewer.load_reference_capture(reference, False)
        self.assertTrue(viewer.m_measure.isEnabled())
        viewer.m_measure.click()
        self.assertIn('hidden MAE', viewer.m_comparison_stats.text())
        self.assertIn('visible: no reference loaded',
                      viewer.m_comparison_stats.text())
        viewer.load_reference_capture(reference, True)
        self.assertTrue(viewer.m_measure.isEnabled())
        viewer.m_measure.click()
        self.assertIn('hidden MAE', viewer.m_comparison_stats.text())
        self.assertIn('visible MAE', viewer.m_comparison_stats.text())
        self.assertIn('copyright-only MAE',
                      viewer.m_comparison_stats.text())
        self.assertNotIn('no reference loaded',
                         viewer.m_comparison_stats.text())
        self.assertIn('NOT GS parity', viewer.m_comparison_stats.text())
        viewer.m_prompt_case.setCurrentIndex(4)
        self.assertIn('not measured', viewer.m_comparison_stats.text())
        viewer.load_archive_assets({})
        self.assertFalse(viewer.m_measure.isEnabled())



if __name__ == '__main__':
    unittest.main()
