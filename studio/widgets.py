from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget
from ultimate2.gui import geometry as g


def label(text, role=None):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    if role:
        w.setObjectName(role)
    return w


def button(text, fn, primary=False):
    w = QPushButton(text)
    w.setCursor(Qt.PointingHandCursor)
    w.setObjectName("primary" if primary else "action")
    w.clicked.connect(lambda: fn())
    return w


def card(layout, title=None):
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(18, 15, 18, 15)
    box.setSpacing(10)
    layout.addWidget(frame)
    if title:
        box.addWidget(label(title, "section"))
    return box


class ControllerDrawing(QWidget):
    picked = Signal(str)

    def __init__(self, interactive=False):
        super().__init__()
        self.interactive = interactive
        self.selected = ""
        self.shapes = {}
        self.setMinimumSize(170, 145)
        if interactive:
            self.setCursor(Qt.PointingHandCursor)
            self.setAccessibleName("Select a physical button on the controller")

    def transform_painter(self, p):
        s = min((self.width() - 10) / 440, (self.height() - 10) / 330)
        p.translate((self.width() - 440 * s) / 2, (self.height() - 330 * s) / 2)
        p.scale(s, s)
        return p.transform()

    @staticmethod
    def poly(points):
        path = QPainterPath()
        path.addPolygon(QPolygonF([QPointF(*xy) for xy in points]))
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        trans = self.transform_painter(p)
        p.setPen(QPen(QColor("#71828e"), 2))
        p.setBrush(QColor("#344754"))
        p.drawPath(self.poly(g.BODY))
        for x, y, r in g.RINGS:
            p.setPen(QPen(QColor("#5dd6be"), 3))
            p.drawEllipse(QPointF(x, y), r, r)
        self.shapes.clear()
        for name, (kind, coords, txt) in g.PARTS.items():
            path = QPainterPath()
            if kind == "circle":
                x, y, r = coords
                path.addEllipse(QPointF(x, y), r, r)
            elif kind == "poly":
                path = self.poly(coords[0])
            else:
                x, y, xx, yy = coords
                path.addRoundedRect(QRectF(x, y, xx - x, yy - y), 5, 5)
            self.shapes[name] = trans.map(path)
            p.setPen(QPen(QColor("#899da7"), 1))
            p.setBrush(QColor("#167565" if name == self.selected else "#1c2b35"))
            p.drawPath(path)
            if txt:
                p.setPen(QColor("#edfaf8"))
                p.setFont(QFont("Inter", 8 if kind == "poly" else 10, QFont.DemiBold))
                p.drawText(path.boundingRect(), Qt.AlignCenter, txt)
        p.end()

    def mousePressEvent(self, e):
        if self.interactive:
            for name, shape in self.shapes.items():
                if shape.contains(e.position()):
                    self.picked.emit(name)
                    return
