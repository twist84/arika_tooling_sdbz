"""Paints the sprites of `fight_screen.py` with Qt."""
from PySide6 import QtCore as C, QtGui as G

import numpy as np

from arika.fight.fight_screen import ADDED, FACES, PICTURES
from arika.boot.press_start_rendering import decode_press_start_texture
from arika.fight.scouter import PICTURES as SCOUTER

NAMES = {**{name: name for name, _y in FACES.values()}, **PICTURES, **SCOUTER}


class c_overlay:
    """The pictures of an archive; what it has none of is not painted."""

    def __init__(self, files):
        self.m_pictures, self.m_parts = {}, {}
        for name, file in NAMES.items():
            if file in files:
                image = decode_press_start_texture(files[file])
                self.m_pictures[name] = np.frombuffer(
                    image.constBits(), np.uint8).reshape(
                        image.height(), image.bytesPerLine() // 4, 4).copy()

    def _part(self, name, rect, color):
        """A piece of a picture in a color, mirrored when its width is < 0."""
        key = name, rect, color
        if key not in self.m_parts:
            x, y, width, height = rect
            left = min(x, x + width)
            pixels = self.m_pictures[name][
                y:y + height, left:left + abs(width)]
            if width < 0:
                pixels = pixels[:, ::-1]
            pixels = np.concatenate((
                pixels[..., :3] * np.clip(color, 0, 1), pixels[..., 3:]),
                -1).astype(np.uint8)
            height, width = pixels.shape[:2]
            self.m_parts[key] = G.QImage(
                pixels.tobytes(), width, height, 4 * width,
                G.QImage.Format.Format_RGBA8888).copy()
        return self.m_parts[key]

    def paint(self, painter, sprites, dark=0.0, white=False):
        """Sprites from far to near, then a veil over everything."""
        modes = G.QPainter.CompositionMode
        for one in sprites:
            if one.picture not in self.m_pictures or not (
                    one.wide and one.tall and one.color[3] > 0):
                continue
            image = self._part(one.picture, one.rect, one.color[:3])
            width, height = image.width() * one.wide, (
                image.height() * one.tall)
            painter.save()
            painter.setOpacity(min(1.0, one.color[3]))
            if one.picture in ADDED:
                painter.setCompositionMode(modes.CompositionMode_Plus)
            x, y = one.x, one.y
            if one.angle is not None:
                painter.translate(x, y)
                painter.rotate(-one.angle * 180 / np.pi)
                x, y = -width / 2, -height / 2
            painter.drawImage(C.QRectF(x, y, width, height), image)
            painter.restore()
        if dark > 0:
            painter.fillRect(C.QRectF(0, 0, 512, 448),
                             G.QColor(*[255 * white] * 3, round(
                                 255 * min(1.0, dark))))
