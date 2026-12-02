"""Draft-only RGB controls for each Hybrid profile; Quick Layers keep its lighting."""

import struct

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QColorDialog,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QColor

from . import hybrid
from .widgets import ComboBox, SpinBox, LedRings, color_icon

THEMES = {2: "Dynamic", 3: "Hotwheel", 4: "Custom LED rings", 5: "Off"}


class LightingEditor(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.raw = bytearray(hybrid.default_lighting())
        self.global_mode = None
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.theme = ComboBox()
        self.theme.setObjectName("normalLightingTheme")
        for mode, name in THEMES.items():
            self.theme.addItem(name, mode)
        form.addRow("Lighting", self.theme)
        self.body = QWidget()
        layout.addWidget(self.body)
        self.theme.currentIndexChanged.connect(self.choose_theme)

    def load(self, raw, global_mode=None):
        hybrid.validate_lighting(raw)
        self.raw = raw
        self.global_mode = global_mode
        self.theme.blockSignals(True)
        self.theme.setCurrentIndex(self.theme.findData(global_mode or raw[25] or 2))
        self.theme.blockSignals(False)
        self.draw()

    def choose_theme(self):
        mode = self.theme.currentData()
        if mode is None:
            return
        if mode and not any(self.raw[:4]):
            self.raw[:] = hybrid.factory_lighting()
        self.raw[25] = mode
        if self.global_mode is not None:
            self.global_mode = mode
        self.draw()
        self.changed.emit()

    def rgb(self, offset):
        raw = self.raw if self.raw[25] else hybrid.factory_lighting()
        return f"#{struct.unpack_from('<I', raw, offset)[0]:06x}"

    def set_rgb(self, offset, color):
        if not self.raw[25]:
            self.raw[:] = hybrid.factory_lighting()
            self.raw[25] = self.theme.currentData()
        struct.pack_into("<I", self.raw, offset, int(color.lstrip("#"), 16))
        self.changed.emit()

    def draw(self):
        old = self.body.layout()
        if old:
            while old.count():
                widget = old.takeAt(0).widget()
                if widget:
                    widget.deleteLater()
            # Keep a single layout as colors and theme change.
            layout = old
        else:
            layout = QVBoxLayout(self.body)
            layout.setContentsMargins(0, 0, 0, 0)
        mode = self.global_mode or self.raw[25] or 2
        if mode == 5:
            layout.addWidget(
                QLabel("LED rings are off. Colors for the other modes are kept.")
            )
        elif mode == 4:
            note = QLabel(
                "Click a square to choose its color. Both rings are shown from the front."
            )
            note.setWordWrap(True)
            layout.addWidget(note)
            rings = LedRings([self.rgb(32 + 4 * i) for i in range(24)])
            layout.addWidget(rings)
            rings.colorsChanged.connect(self.set_ring_colors)
        else:
            fields = QWidget()
            form = QFormLayout(fields)
            layout.addWidget(fields)
            for title, offset in (
                ("Foreground", 4 if mode == 2 else 16),
                ("Background", 8 if mode == 2 else 20),
            ):
                button = QPushButton(self.rgb(offset))
                button.setIcon(color_icon(self.rgb(offset)))

                def choose(checked=False, offset=offset, button=button):
                    color = QColorDialog.getColor(
                        QColor(self.rgb(offset)), self, "LED color"
                    )
                    if color.isValid():
                        self.set_rgb(offset, color.name())
                        button.setText(self.rgb(offset))
                        button.setIcon(color_icon(self.rgb(offset)))

                button.clicked.connect(choose)
                form.addRow(title, button)
            if mode == 3:
                speed = SpinBox()
                speed.setRange(1, 15)
                speed.setValue(self.raw[24])
                speed.valueChanged.connect(self.speed_changed)
                form.addRow("Animation speed", speed)

    def speed_changed(self, value):
        self.raw[24] = value
        self.changed.emit()

    def set_ring_colors(self, colors):
        for index, color in enumerate(colors):
            struct.pack_into("<I", self.raw, 32 + index * 4, int(color[1:], 16))
        self.changed.emit()
