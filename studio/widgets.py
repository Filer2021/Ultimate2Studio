from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from ultimate2.gui import geometry as g
from ultimate2.gui.catalog import DISPLAY


class ComboBox(QComboBox):
    """Scroll the page instead of changing a closed dropdown's selection."""

    def wheelEvent(self, event):
        if self.view().isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()


class SpinBox(QSpinBox):
    def wheelEvent(self, event):
        event.ignore()


class DoubleSpinBox(QDoubleSpinBox):
    def wheelEvent(self, event):
        event.ignore()


def label(text, role=None):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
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
        self.pressed = set()
        self.axes = {}
        self.flashes = set()
        self.setMinimumSize(170, 145)
        if interactive:
            self.setCursor(Qt.PointingHandCursor)
            self.setAccessibleName("Select a physical button on the controller")

    def transform_painter(self, p):
        s = min((self.width() - 10) / 590, (self.height() - 10) / 330)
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
        p.setPen(QPen(QColor("#90a4ae"), 2))
        p.setBrush(QColor("#344754"))
        p.drawPath(self.poly(g.BODY))
        for x, y, r in g.RINGS:
            p.setPen(QPen(QColor("#5dd6be"), 3))
            p.drawEllipse(QPointF(x, y), r, r)
        p.setPen(QPen(QColor("#586f7c"), 1.6))
        for points in g.DETAILS:
            p.drawPolyline(QPolygonF([QPointF(*pt) for pt in points]))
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
            active = name in self.pressed
            selected = name == self.selected
            border = (
                "#ffbf61"
                if selected
                else "#53e2c1"
                if name in self.flashes
                else "#93acb7"
            )
            p.setPen(QPen(QColor(border), 4 if selected or name in self.flashes else 1))
            p.setBrush(QColor("#53e2c1" if active else "#1c2b35"))
            p.drawPath(path)
            if name in ("L3", "R3"):
                side = name[0]
                dx, dy = self.axes.get(side + "X", 0), self.axes.get(side + "Y", 0)
                center = path.boundingRect().center() + QPointF(dx * 16, dy * 16)
                p.setBrush(
                    QColor(
                        "#53e2c1"
                        if active or max(abs(dx), abs(dy)) > 0.08
                        else "#445b68"
                    )
                )
                p.drawEllipse(center, 15, 15)
            if txt:
                p.setPen(QColor("#0e2824" if active else "#edf8f7"))
                p.setFont(QFont("Inter", 9 if kind == "poly" else 12, QFont.DemiBold))
                p.drawText(path.boundingRect(), Qt.AlignCenter, txt)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#7e949f"))
        for x, y, x2, y2 in g.DECOR:
            p.drawRoundedRect(QRectF(x, y, x2 - x, y2 - y), 3, 3)
        # Small shoulders and rear buttons remain legible beside the drawing.
        for title, side, y, (x, py), name in g.CALLOUTS:
            if name not in {"LT", "RT", "LB", "RB", "P3", "P4", "P1"}:
                continue
            callouts = (
                [("PL", "l", 176, "P2"), ("PR", "r", 264, "P1")]
                if name == "P1"
                else [(title, side, x, name)]
            )
            for title, side, end_x, name in callouts:
                left = side == "l"
                edge = -18 if left else 458
                caption = QRectF(-70 if left else 461, y - 12, 48, 24)
                color = (
                    "#ffbf61"
                    if self.selected == name
                    else "#65e6c6"
                    if name in self.pressed or name in self.flashes
                    else "#8faab8"
                )
                p.setPen(QPen(QColor(color), 1))
                p.drawLine(QPointF(edge, y), QPointF(end_x, py))
                p.setFont(QFont("Inter", 12, QFont.DemiBold))
                p.drawText(caption, Qt.AlignCenter, title)
                hit = QPainterPath()
                hit.addRect(caption)
                self.shapes[name] = self.shapes[name].united(trans.map(hit))
        p.end()

    def mousePressEvent(self, e):
        if self.interactive:
            for name, shape in self.shapes.items():
                if shape.contains(e.position()):
                    self.picked.emit(name)
                    return


class LivePanel(QFrame):
    """A live output diagram; the optional amber selection belongs to the profile editor."""

    def __init__(self, interactive=False):
        super().__init__()
        self.setObjectName("livePanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(5)
        self.title = label("Live gamepad output", "liveTitle")
        layout.addWidget(self.title)
        self.drawing = ControllerDrawing(interactive)
        self.drawing.setMinimumHeight(255)
        self.drawing.setMaximumHeight(300)
        layout.addWidget(self.drawing)
        analog = QGridLayout()
        layout.addLayout(analog)
        self.sticks = {}
        self.triggers = {}
        for col, (side, trigger) in enumerate((("Left", "LT"), ("Right", "RT"))):
            value = label(side + " stick", "liveText")
            self.sticks[side[0]] = value
            analog.addWidget(value, 0, col)
            meter = QProgressBar()
            meter.setRange(0, 100)
            meter.setAccessibleName(side + " trigger")
            meter.setTextVisible(True)
            meter.setObjectName("trigger")
            self.triggers[trigger] = meter
            analog.addWidget(meter, 1, col)
            analog.setColumnStretch(col, 1)
        self.activity = label("", "liveText")
        layout.addWidget(self.activity)
        self.show_state(None)

    def show_state(self, reader, message="Waiting for a gamepad input interface…"):
        axes = dict(reader.axes) if reader else {}
        down = reader.pressed if reader else set()
        flashes = reader.flashes if reader else set()
        if (
            axes != self.drawing.axes
            or down != self.drawing.pressed
            or flashes != self.drawing.flashes
        ):
            self.drawing.flashes = flashes
            self.drawing.axes, self.drawing.pressed = axes, down
            self.drawing.update()
        for side, widget in self.sticks.items():
            x, y = axes.get(side + "X"), axes.get(side + "Y")
            name = "Left stick" if side == "L" else "Right stick"
            txt = (
                f"{name}   X {x:+.0%}   Y {y:+.0%}"
                if x is not None and y is not None
                else name + "   —"
            )
            txt = txt.replace("-0%", "0%").replace("+0%", "0%")
            if widget.text() != txt:
                widget.setText(txt)
        for key, meter in self.triggers.items():
            level = axes.get(key)
            meter.setFormat(key + "    " + ("%p%" if level is not None else "—"))
            meter.setValue(round((level or 0) * 100))
        if reader:
            message = "Held   " + (
                ", ".join(sorted(DISPLAY.get(name, name) for name in down)) or "None"
            )
            if reader.last:
                message += "     ·     Last   " + reader.last
        if message != self.activity.text():
            self.activity.setText(message)


def led_preview_color(value):
    """Preview LED channel intensity on an sRGB screen; never encode this value.

    Low PWM/channel values look much darker if used as encoded screen RGB.
    This is a visibility preview, not a calibrated model of the physical LEDs.
    The controller's 32-bit RGB fields have no display-opacity semantics.
    """
    stored = QColor("#" + value.lstrip("#")[-6:])

    def screen(channel):
        linear = channel / 255
        return round(
            255
            * (
                12.92 * linear
                if linear <= 0.0031308
                else 1.055 * linear ** (1 / 2.4) - 0.055
            )
        )

    return QColor(
        *(screen(channel) for channel in (stored.red(), stored.green(), stored.blue()))
    )


def color_icon(value):
    from PySide6.QtGui import QIcon, QPixmap

    pixmap = QPixmap(42, 26)
    pixmap.fill(led_preview_color(value))
    icon = QIcon()
    # Keep the preview color intact when the desktop style generates icon modes.
    for mode in (QIcon.Normal, QIcon.Active, QIcon.Disabled, QIcon.Selected):
        icon.addPixmap(pixmap, mode)
    return icon


class LedRing(QWidget):
    """Twelve keyboard-focusable LED squares around a joystick."""

    colorChanged = Signal(int, str)

    def __init__(self, colors, side):
        super().__init__()
        self.setMinimumSize(195, 210)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(225)
        self.colors = list(colors)
        self.buttons = []
        self.hub = QFrame(self)
        self.hub.setObjectName("joystickCenter")
        self.center = QLabel(side + "\njoystick", self.hub)
        self.center.setAlignment(Qt.AlignCenter)
        self.center.setGeometry(4, 4, 90, 90)
        self.center.setStyleSheet("background: transparent; border: none;")
        for index, value in enumerate(colors):
            w = QPushButton(self)
            w.setFixedSize(28, 28)
            w.setCursor(Qt.PointingHandCursor)
            w.setAccessibleName(f"{side} ring LED {index + 1}")
            w.clicked.connect(lambda checked=False, i=index: self.choose(i))
            self.buttons.append(w)
            self.paint_color(index, value)

    def paint_color(self, index, value):
        self.colors[index] = value
        w = self.buttons[index]
        w.setStyleSheet(
            f"QPushButton {{background-color: {led_preview_color(value).name()}; border: 2px solid #76848c; border-radius: 3px;}}"
            "QPushButton:focus {border: 3px solid palette(highlight);}"
        )
        w.setToolTip(
            f"LED {index + 1} · Saved RGB {value} · brightness-adjusted screen preview"
        )
        w.setAccessibleDescription(value)

    def choose(self, index):
        from PySide6.QtWidgets import QColorDialog

        color = QColorDialog.getColor(
            QColor(self.colors[index]), self, self.buttons[index].accessibleName()
        )
        if color.isValid():
            self.paint_color(index, color.name())
            self.colorChanged.emit(index, color.name())

    def resizeEvent(self, event):
        from math import cos, pi, sin

        cx, cy = self.width() / 2, 112
        self.hub.setGeometry(round(cx - 49), round(cy - 49), 98, 98)
        for i, w in enumerate(self.buttons):
            # On the physical controller, record index 0 is at the bottom.
            # Moving each square six positions aligns both axes with the front view.
            angle = (i + 6) * pi / 6
            w.move(round(cx + 85 * sin(angle) - 14), round(cy - 85 * cos(angle) - 14))
        super().resizeEvent(event)


class LedRings(QWidget):
    """Individual LEDs and draft-only fill actions shared by both RGB editors."""

    colorsChanged = Signal(list)

    def __init__(self, colors):
        super().__init__()
        self.colors = list(colors)
        self.rings = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        both = QPushButton("Fill both rings…")
        both.clicked.connect(lambda: self.choose_fill(0, 24, "both rings"))
        layout.addWidget(both)
        row = QHBoxLayout()
        layout.addLayout(row)
        for start, side in ((0, "Left"), (12, "Right")):
            column = QVBoxLayout()
            row.addLayout(column)
            ring = LedRing(self.colors[start : start + 12], side)
            self.rings.append(ring)
            ring.colorChanged.connect(
                lambda index, color, start=start: self.change(start + index, color)
            )
            column.addWidget(ring)
            fill = QPushButton(f"Fill {side.lower()} ring…")
            fill.clicked.connect(
                lambda checked=False, start=start, side=side:
                    self.choose_fill(start, 12, side.lower() + " ring")
            )
            column.addWidget(fill)

    def change(self, index, color):
        self.colors[index] = color
        self.colorsChanged.emit(list(self.colors))

    def choose_fill(self, start, count, title):
        from PySide6.QtWidgets import QColorDialog

        color = QColorDialog.getColor(
            QColor(self.colors[start]), self, "Fill " + title
        )
        if not color.isValid():
            return
        value = color.name()
        if all(c == value for c in self.colors[start : start + count]):
            return
        for index in range(start, start + count):
            self.colors[index] = value
            self.rings[index // 12].paint_color(index % 12, value)
        self.colorsChanged.emit(list(self.colors))
