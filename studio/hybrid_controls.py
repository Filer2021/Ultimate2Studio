"""Select a physical control, then edit its assignment in a focused form."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QCompleter,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import hybrid
from .widgets import ComboBox, ControllerDrawing, label
from .widgets import SpinBox as QSpinBox

DRAWING_NAMES = (
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
    "LT",
    "RT",
    "L3",
    "R3",
    "Select",
    "Start",
    "Star",
    "Home",
    "Up",
    "Down",
    "Left",
    "Right",
    "P1",
    "P2",
    "P3",
    "P4",
    "L3",
    "L3",
    "L3",
    "L3",
    "R3",
    "R3",
    "R3",
    "R3",
)
MODIFIER_NAMES = (
    "Ctrl",
    "Shift",
    "Alt",
    "Super",
    "Right Ctrl",
    "Right Shift",
    "Right Alt",
    "Right Super",
)


def assignment(profile, row):
    kind, value, modifiers, _ = profile[row * 4 : row * 4 + 4]
    if kind == 5:
        return "Use normal assignment"
    if kind == 0:
        return "Original gamepad output"
    if kind == 1:
        return "Gamepad · " + hybrid.BUTTONS[value]
    if kind == 2:
        names = [name for i, name in enumerate(MODIFIER_NAMES) if modifiers & (1 << i)]
        if value:
            names.append(hybrid.KEYS.get(value, f"HID key 0x{value:02X}"))
        return "Keyboard · " + " + ".join(names)
    if kind == 3:
        return "Mouse · " + hybrid.MOUSE[value - 1]
    return "Disabled"


def stick_description(profile, side):
    mode, speed, dead, activation = profile[120 + side * 4 : 124 + side * 4]
    if mode == 3:
        return "Use normal stick behavior"
    if mode == 0:
        return "Normal gamepad stick"
    if mode == 4:
        return f"Vertical scroll wheel · {speed} steps/s · {dead}% deadzone · X ignored"
    use = "Always a mouse pointer"
    if mode == 2:
        use = "Mouse while holding " + hybrid.BUTTONS[(activation & 0x7F) - 1]
    return f"{use} · {speed * 20:,} counts/s · {dead}% deadzone"


def control_description(profile, row):
    text = assignment(profile, row)
    for side, name in enumerate(("left", "right")):
        mode, _, _, activation = profile[120 + side * 4 : 124 + side * 4]
        if mode == 2 and (activation & 0x7F) == row + 1:
            output = (
                "also sends this assignment"
                if activation & 0x80
                else "mutes this assignment"
            )
            text += f"\nHold for {name} stick mouse; {output}."
    return text


class ProfileEditor(QWidget):
    changed = Signal()

    def __init__(self, schema, parent=None, *, quick=False):
        super().__init__(parent)
        self.schema = schema
        self.is_quick = quick
        self.base = None
        self.activation = 0
        self.profile = None
        self.loading = False
        self.section = "all"
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        buttons = QWidget()
        self.tabs.addTab(buttons, "Buttons && keys")
        columns = QHBoxLayout(buttons)
        left = QVBoxLayout()
        columns.addLayout(left, 1)
        self.drawing = ControllerDrawing(interactive=True)
        self.drawing.setMinimumHeight(180)
        self.drawing.setMaximumHeight(205)
        graphic = QFrame()
        graphic.setObjectName("livePanel")
        graphic_layout = QVBoxLayout(graphic)
        graphic_layout.setContentsMargins(4, 4, 4, 4)
        graphic_layout.addWidget(self.drawing)
        left.addWidget(graphic)
        self.drawing.picked.connect(self.pick)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a control or assignment…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        left.addWidget(self.search)
        self.controls = QListWidget()
        self.controls.setObjectName("hybridControlList")
        self.controls.setMinimumWidth(295)
        for name in hybrid.BUTTONS:
            self.controls.addItem(QListWidgetItem(name))
        self.controls.currentRowChanged.connect(self.show_binding)
        left.addWidget(self.controls, 1)
        right = QVBoxLayout()
        columns.addLayout(right, 1)
        right.addWidget(label("Click the diagram or select a control to edit it."))
        self.heading = label("A", "section")
        right.addWidget(self.heading)
        self.summary = label("")
        right.addWidget(self.summary)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        right.addLayout(form)
        self.kind = ComboBox()
        self.kind.setObjectName("hybridOutputType")
        if quick:
            self.kind.addItem("Use normal assignment", 5)
        for i, title in enumerate(hybrid.KINDS):
            self.kind.addItem(title, i)
        form.addRow("Send as", self.kind)
        self.target = ComboBox()
        self.target.setObjectName("hybridAssignment")
        self.target.setEditable(True)
        self.target.setInsertPolicy(ComboBox.NoInsert)
        self.target.setMinimumContentsLength(16)
        self.target.setSizeAdjustPolicy(ComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.target.completer().setCaseSensitivity(Qt.CaseInsensitive)
        self.target.completer().setFilterMode(Qt.MatchContains)
        self.target.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.target.lineEdit().editingFinished.connect(self.finish_target)
        self.target_label = QLabel("Assignment")
        form.addRow(self.target_label, self.target)
        self.modifiers = QGroupBox("Hold these modifiers with the key")
        grid = QGridLayout(self.modifiers)
        self.modifier_checks = []
        for i, name in enumerate(MODIFIER_NAMES):
            check = QCheckBox(name)
            check.toggled.connect(self.modifiers_changed)
            grid.addWidget(check, i // 4, i % 4)
            self.modifier_checks.append(check)
        right.addWidget(self.modifiers)
        self.restore = QPushButton(
            "Use normal assignment"
            if quick
            else "Restore this control’s original output"
        )
        self.restore.clicked.connect(lambda: self.set_kind(5 if self.is_quick else 0))
        right.addWidget(self.restore)
        right.addWidget(
            label(
                "A keyboard or mouse assignment replaces this control’s gamepad output. "
                "Power and startup shortcuts still work. For a stick that becomes a mouse "
                "only while a button is held, use Mouse or the held layer."
            )
        )
        right.addStretch()
        self.kind.currentIndexChanged.connect(
            lambda _: self.set_kind(self.kind.currentData())
        )
        self.target.currentIndexChanged.connect(self.target_changed)
        self.stick_fields = []
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        self.tabs.addTab(scroll, "Sticks && mouse")
        sticks = QWidget()
        scroll.setWidget(sticks)
        layout = QVBoxLayout(sticks)
        layout.addWidget(
            label(
                "Keep each stick as a gamepad, use it as a mouse all the time, or hold "
                "a button to switch temporarily. Releasing the button restores the stick."
            )
        )
        if schema < 3:
            layout.addWidget(
                label(
                    "Your current firmware supports always-on mouse control up to 1,200 counts/s. "
                    "Hold-to-mouse and higher speeds require Hybrid alpha.4 or later."
                )
            )
        if schema < 6:
            layout.addWidget(
                label(
                    "Vertical scroll-wheel mapping requires Hybrid beta.3 or later. Existing pointer settings remain available.",
                    "muted",
                )
            )
        for side, name in enumerate(("Left stick", "Right stick")):
            box = QGroupBox(name)
            layout.addWidget(box)
            form = QFormLayout(box)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            mode = ComboBox()
            mode.addItems(
                (
                    "Normal gamepad stick",
                    "Mouse pointer — always",
                    "Mouse while holding a button",
                )
            )
            for index in range(3):
                mode.setItemData(index, index)
            if quick:
                mode.addItem("Use normal stick behavior", 3)
                mode.model().item(2).setEnabled(False)
            if schema >= 6:
                mode.addItem("Vertical scroll wheel (Y axis)", 4)
            mode.setObjectName(f"hybridStick{side}Mode")
            if schema < 3:
                mode.model().item(2).setEnabled(False)
            form.addRow("Behavior", mode)
            hold = ComboBox()
            hold.addItems(hybrid.BUTTONS[:22])
            hold.setObjectName(f"hybridStick{side}Hold")
            hold_label = QLabel("Hold button")
            form.addRow(hold_label, hold)
            passthrough = QCheckBox("Also send the hold button’s assigned output")
            passthrough.setToolTip(
                "Off: the hold button only activates the mouse. On: it also sends its "
                "normal gamepad, keyboard or mouse assignment. If both sticks use the "
                "same button, enabling this on either stick keeps that output."
            )
            form.addRow(passthrough)
            speed = QSpinBox()
            speed.setObjectName(f"hybridStick{side}Speed")
            speed.setRange(20, 5100 if schema >= 3 else 1200)
            speed.setSingleStep(20)
            speed.setKeyboardTracking(False)
            speed.setSuffix(" counts/s")
            speed_label = QLabel("Pointer speed at full tilt")
            form.addRow(speed_label, speed)
            dead = QSpinBox()
            dead.setRange(0, 90)
            dead.setKeyboardTracking(False)
            dead.setSuffix("%")
            dead.setToolTip(
                "How far the stick must move from center before the mouse starts moving."
            )
            form.addRow("Mouse deadzone", dead)
            summary = label("")
            form.addRow(summary)
            fields = {
                "mode": mode,
                "hold": hold,
                "hold_label": hold_label,
                "passthrough": passthrough,
                "speed": speed,
                "speed_label": speed_label,
                "dead": dead,
                "summary": summary,
            }
            self.stick_fields.append(fields)
            for widget in (mode, hold):
                widget.currentIndexChanged.connect(
                    lambda _, s=side: self.stick_changed(s)
                )
            for widget in (speed, dead):
                widget.valueChanged.connect(lambda _, s=side: self.stick_changed(s))
            passthrough.toggled.connect(lambda _, s=side: self.stick_changed(s))
        layout.addWidget(
            label(
                "Speed is relative mouse counts per second at full tilt, not guaranteed screen pixels. "
                "Your desktop pointer speed and acceleration also affect movement. A smaller tilt moves "
                "more slowly. This deadzone applies to pointer and scroll behavior. Stick-direction key assignments are "
                "paused while their stick is driving the mouse. Vertical scroll uses only Y: "
                "up scrolls up, down scrolls down; X is ignored. Use Normal gamepad sticks in Normal "
                "and pointer/scroll behaviors in While holding PL (or another Quick Layer button) "
                "to switch both sticks together."
            )
        )
        layout.addStretch()

    def set_section(self, section):
        """The page owns feature/layer navigation; this editor has no third row."""
        if self.section != section:
            self.search.clear()
        self.section = section
        self.tabs.tabBar().hide()
        self.tabs.setCurrentIndex(1 if section == "mouse" else 0)
        self.filter(self.search.text())
        row = self.controls.currentRow()
        if row < 0 or not self.includes(row):
            self.controls.setCurrentRow(next(i for i in range(30) if self.includes(i)))

    def includes(self, row):
        if self.section == "buttons":
            return row < 22
        if self.section == "sticks":
            return row >= 22
        if self.section == "triggers":
            return row in (6, 7)
        return True

    def load(self, profile, base=None, activation=0):
        self.profile = profile
        self.base = base
        self.activation = activation
        self.loading = True
        for row in range(30):
            self.update_item(row)
        for side, fields in enumerate(self.stick_fields):
            mode, speed, dead, activation = profile[120 + side * 4 : 124 + side * 4]
            fields["mode"].setCurrentIndex(fields["mode"].findData(mode))
            fields["hold"].setCurrentIndex((activation & 0x7F) - 1 if mode == 2 else 20)
            fields["passthrough"].setChecked(bool(activation & 0x80))
            effective_mode = (
                self.base[120 + side * 4]
                if mode == 3 and self.base is not None
                else mode
            )
            self.speed_units(fields, effective_mode)
            fields["speed"].setValue(
                (
                    self.base[121 + side * 4]
                    if mode == 3 and self.base is not None
                    else speed
                )
                * (1 if effective_mode == 4 else 20)
            )
            fields["dead"].setValue(
                self.base[122 + side * 4]
                if mode == 3 and self.base is not None
                else dead
            )
            self.stick_visibility(side)
        self.loading = False
        if self.controls.currentRow() < 0:
            self.controls.setCurrentRow(0)
        else:
            self.show_binding(self.controls.currentRow())
        self.filter(self.search.text())

    def update_item(self, row):
        item = self.controls.item(row)
        item.setText(hybrid.BUTTONS[row] + "\n" + self.description(row))
        item.setToolTip(item.text())

    def filter(self, query):
        for row in range(30):
            item = self.controls.item(row)
            item.setHidden(
                not self.includes(row) or query.casefold() not in item.text().casefold()
            )

    def pick(self, name):
        if self.section == "sticks" and name in ("L3", "R3"):
            self.search.clear()
            self.controls.setCurrentRow(22 if name == "L3" else 26)
            return
        if name in DRAWING_NAMES:
            if not self.includes(DRAWING_NAMES.index(name)):
                return
            self.search.clear()
            self.controls.setCurrentRow(DRAWING_NAMES.index(name))

    def show_binding(self, row):
        if row < 0 or self.profile is None:
            return
        self.loading = True
        kind, value, modifiers, _ = self.profile[row * 4 : row * 4 + 4]
        self.heading.setText(hybrid.BUTTONS[row])
        self.summary.setText(self.description(row))
        self.drawing.selected = DRAWING_NAMES[row]
        self.drawing.update()
        self.kind.setCurrentIndex(self.kind.findData(kind))
        self.target.clear()
        if kind == 1:
            options = list(enumerate(hybrid.BUTTONS))
        elif kind == 2:
            options = sorted(hybrid.KEYS.items(), key=lambda pair: pair[1].casefold())
        elif kind == 3:
            options = list(enumerate(hybrid.MOUSE, 1))
        else:
            options = []
        for target, title in options:
            self.target.addItem(title, target)
        if options and self.target.findData(value) < 0:
            self.target.addItem(f"HID key 0x{value:02X}", value)
        if options:
            self.target.setCurrentIndex(self.target.findData(value))
        self.target.setVisible(bool(options))
        self.target_label.setVisible(bool(options))
        self.modifiers.setVisible(kind == 2)
        for i, check in enumerate(self.modifier_checks):
            check.setChecked(bool(modifiers & (1 << i)))
        activator = self.is_quick and (self.activation & 0x7F) == row + 1
        self.kind.setEnabled(not activator)
        self.target.setEnabled(not activator)
        self.modifiers.setEnabled(not activator)
        self.restore.setEnabled(not activator)
        self.loading = False

    def description(self, row):
        if self.is_quick and (self.activation & 0x7F) == row + 1:
            return (
                "Quick Layer activation button · its normal output is controlled above."
            )
        text = control_description(self.profile, row)
        if self.is_quick and self.profile[row * 4] == 5 and self.base is not None:
            text += " · " + assignment(self.base, row)
        return text

    def binding_changed(self):
        row = self.controls.currentRow()
        self.update_item(row)
        self.summary.setText(self.description(row))
        self.changed.emit()

    def set_kind(self, kind):
        if self.loading or self.profile is None:
            return
        row = self.controls.currentRow()
        if row < 0:
            return
        self.profile[row * 4 : row * 4 + 4] = bytes(
            (
                kind,
                row if kind == 1 else 0x29 if kind == 2 else 1 if kind == 3 else 0,
                0,
                0,
            )
        )
        self.show_binding(row)
        self.binding_changed()

    def target_changed(self, _):
        if self.loading or self.profile is None or self.target.currentData() is None:
            return
        self.profile[self.controls.currentRow() * 4 + 1] = self.target.currentData()
        self.binding_changed()

    def finish_target(self):
        if self.loading or self.profile is None:
            return
        text = self.target.currentText().casefold()
        for index in range(self.target.count()):
            if self.target.itemText(index).casefold() == text:
                self.target.setCurrentIndex(index)
                return
        self.target.setEditText(self.target.itemText(self.target.currentIndex()))

    def modifiers_changed(self):
        if self.loading or self.profile is None:
            return
        self.profile[self.controls.currentRow() * 4 + 2] = sum(
            1 << i for i, check in enumerate(self.modifier_checks) if check.isChecked()
        )
        self.binding_changed()

    def stick_visibility(self, side):
        fields = self.stick_fields[side]
        mode = fields["mode"].currentData()
        fields["hold"].setVisible(mode == 2)
        fields["hold_label"].setVisible(mode == 2)
        fields["passthrough"].setVisible(mode == 2)
        fields["speed"].setEnabled(mode in (1, 2, 4))
        fields["dead"].setEnabled(mode in (1, 2, 4))
        fields["summary"].setText(stick_description(self.profile, side))

    def speed_units(self, fields, mode):
        wheel = mode == 4
        fields["speed"].setRange(
            1 if wheel else 20, 255 if wheel else 5100 if self.schema >= 3 else 1200
        )
        fields["speed"].setSingleStep(1 if wheel else 20)
        fields["speed"].setSuffix(" steps/s" if wheel else " counts/s")
        fields["speed_label"].setText(
            "Scroll rate at full tilt" if wheel else "Pointer speed at full tilt"
        )

    def stick_changed(self, side):
        if self.loading or self.profile is None:
            return
        fields = self.stick_fields[side]
        mode = fields["mode"].currentData()
        before = self.profile[120 + side * 4]
        speed = (
            (10 if mode == 4 else 20)
            if before != mode and (mode == 4 or before == 4)
            else max(
                1,
                min(
                    255,
                    (fields["speed"].value() + (0 if mode == 4 else 10))
                    // (1 if mode == 4 else 20),
                ),
            )
        )
        self.loading = True
        self.speed_units(fields, mode)
        fields["speed"].setValue(speed * (1 if mode == 4 else 20))
        self.loading = False
        activation = (
            (fields["hold"].currentIndex() + 1)
            | (0x80 if fields["passthrough"].isChecked() else 0)
            if mode == 2
            else 0
        )
        if mode == 3:
            speed = 0
        self.profile[120 + side * 4 : 124 + side * 4] = bytes(
            (
                mode,
                speed,
                fields["dead"].value() if mode != 3 else 0,
                activation,
            )
        )
        self.stick_visibility(side)
        for row in range(30):
            self.update_item(row)
        row = self.controls.currentRow()
        if row >= 0:
            self.summary.setText(self.description(row))
        self.changed.emit()
