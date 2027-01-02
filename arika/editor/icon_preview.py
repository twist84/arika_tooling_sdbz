"""Independent memory card icon preview, without changing the active scene."""
import math
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from arika.formats.ps2_icon import parse_icon, pose, texture_rgba


class IconCanvas(W.QWidget):
    def __init__(self, icon, parent=None):
        super().__init__(parent)
        self.icon = icon
        self.image = G.QImage(texture_rgba(icon), 128, 128, 512,
                              G.QImage.Format.Format_RGBA8888).copy()
        self.angle = 0.5
        self.pitch = -0.3
        self.zoom = 1.0
        self.frame = 0.0
        self.last = None
        self.setMinimumSize(420, 320)

    def paintEvent(self, event):
        painter = G.QPainter(self)
        try:
            painter.fillRect(self.rect(), G.QColor('#20242b'))
            points = pose(self.icon, self.frame)
            if not points:
                return
            center = [(min(p[i] for p in points) + max(p[i] for p in points))/2
                      for i in range(3)]
            radius = max(1e-6, max(math.dist(p, center) for p in points))
            scale = min(self.width(), self.height()) * .43 * self.zoom / radius
            c, s = math.cos(self.angle), math.sin(self.angle)
            d, e = math.cos(self.pitch), math.sin(self.pitch)
            projected = []
            for x, y, z in points:
                x, y, z = x-center[0], y-center[1], z-center[2]
                x, z = x*c+z*s, -x*s+z*c
                y, z = y*d-z*e, y*e+z*d
                projected.append((self.width()/2+x*scale,
                                  self.height()/2+y*scale, z))
            triangles = sorted(range(0, len(points), 3),
                               key=lambda i: sum(p[2] for p in projected[i:i+3]))
            painter.setPen(C.Qt.PenStyle.NoPen)
            for i in triangles:
                dst = [C.QPointF(x,y) for x,y,z in projected[i:i+3]]
                src = [C.QPointF(u*128,v*128) for u,v in self.icon.uv[i:i+3]]
                # Map the texture triangle to the projected triangle.
                src.append(src[1]+src[2]-src[0])
                dst.append(dst[1]+dst[2]-dst[0])
                source = G.QPolygonF([src[0],src[1],src[3],src[2]])
                target = G.QPolygonF([dst[0],dst[1],dst[3],dst[2]])
                transform = G.QTransform()
                # Draw a solid base even when UV mapping is degenerate.
                painter.setBrush(G.QColor('#888888'))
                painter.drawPolygon(G.QPolygonF(dst[:3]))
                if G.QTransform.quadToQuad(source,target,transform):
                    clip = G.QPainterPath()
                    clip.addPolygon(G.QPolygonF(dst[:3]))
                    clip.closeSubpath()
                    painter.save()
                    painter.setClipPath(clip)
                    painter.setTransform(transform)
                    painter.drawImage(0,0,self.image)
                    painter.restore()
                else:
                    painter.setBrush(G.QColor('#888888'))
                    painter.drawPolygon(G.QPolygonF(dst[:3]))
        finally:
            painter.end()

    def mousePressEvent(self, event):
        self.last = event.position()

    def mouseReleaseEvent(self, event):
        self.last = None

    def mouseMoveEvent(self, event):
        if self.last is not None:
            delta = event.position()-self.last
            self.last = event.position()
            self.angle += delta.x()*.01
            self.pitch += delta.y()*.01
            self.update()

    def wheelEvent(self, event):
        self.zoom = max(.2,min(5.,self.zoom*1.15**(event.angleDelta().y()/120)))
        self.update()


def show_icon(parent, path, data):
    icon = parse_icon(data)
    dialog = W.QDialog(parent)
    dialog.setWindowTitle(str(path))
    layout = W.QVBoxLayout(dialog)
    canvas = IconCanvas(icon, dialog)
    layout.addWidget(canvas)
    layout.addWidget(W.QLabel('%d triangles | %d shapes | %d frames' %
                              (len(icon.vertices)//3, icon.shapes, icon.length)))
    slider = W.QSlider(C.Qt.Orientation.Horizontal)
    slider.setRange(0,max(0,icon.length))
    layout.addWidget(slider)
    def seek(value):
        canvas.frame = value
        canvas.update()
    slider.valueChanged.connect(seek)
    timer = C.QTimer(dialog)
    timer.setInterval(33)
    timer.timeout.connect(lambda: slider.setValue((slider.value()+1) %
                                                  max(1,icon.length+1)))
    play = W.QCheckBox('Play animation')
    play.toggled.connect(lambda on: timer.start() if on else timer.stop())
    layout.addWidget(play)
    export = W.QPushButton('Export texture PNG')
    def save():
        name,_ = W.QFileDialog.getSaveFileName(dialog,'Export texture','','PNG (*.png)')
        if name and not canvas.image.save(name):
            W.QMessageBox.warning(dialog,'Export','Could not save texture.')
    export.clicked.connect(save)
    layout.addWidget(export)
    dialog.resize(640,520)
    dialog.exec()
