"""Native controls edit a local copy. The device adapter owns every read and commit."""

import copy
from functools import partial
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
)
from ultimate2 import config
from ultimate2.gui.catalog import DISPLAY, KEY_NAMES, GYRO_KEYS
from ultimate2.protocol import THEMES
from .widgets import button, card, label, ControllerDrawing


class Editor:
    def __init__(self):
        self.raw = None
        self.doc = None
        self.slot = 0
        self.selected = "P3"
        self.theme = None

    def load(self, data):
        self.raw, self.theme = data
        self.doc = config.decode(self.raw)

    @property
    def slot_data(self):
        return self.doc["slots"][self.slot]

    def defaults(self):
        return config.default_slot(copy.deepcopy(self.doc), self.slot, f"Profile {self.slot + 1}")["slots"][
            self.slot
        ]

    def encoded(self):
        # Upstream truncates names by code point. Check UTF-16 storage before packing.
        previous = config.decode(self.raw)
        for index, slot in enumerate(self.doc["slots"]):
            for group, maximum in (("sticks", 128), ("triggers", 255), ("xinput_rumble", 100)):
                section = slot[group]
                if section == previous["slots"][index][group] or section["flag"] != "enabled":
                    continue
                for side in ("left", "right"):
                    if not 0 <= section[side + "_start"] <= section[side + "_end"] <= maximum:
                        raise ValueError(
                            f"Profile {index + 1} {side} {group} needs an ordered range between 0 and {maximum}."
                        )
            if len(slot["name"].encode("utf-16-be")) > 32:
                raise ValueError("A profile name must fit in 16 UTF-16 code units.")
        data, changes = config.encode(self.doc, self.raw)
        if len(data) != config.CFG_SIZE:
            raise ValueError("Invalid configuration record size.")
        return data, changes

    def draw(self, ui, section, layout):
        if self.raw is None:
            box = card(layout, "Onboard profiles")
            box.addWidget(
                label(
                    "Turn on the controller and read its stock configuration to edit the three onboard profiles."
                )
            )
            b = button("Read configuration", ui.read_config, True)
            b.setEnabled(ui.has_pad())
            box.addWidget(b)
            return
        toolbar = QHBoxLayout()
        layout.addLayout(toolbar)
        slots = QComboBox()
        for i, s in enumerate(self.doc["slots"]):
            slots.addItem(f"{i + 1}   {s['name'] or 'Empty profile'}")
        slots.setCurrentIndex(self.slot)
        slots.currentIndexChanged.connect(lambda i: (setattr(self, "slot", i), ui.render()))
        toolbar.addWidget(slots)
        toolbar.addStretch()
        toolbar.addWidget(button("Reload", ui.read_config))
        toolbar.addWidget(button("Review changes…", ui.review, True))
        if section == "Profiles":
            box = card(layout, "Profile settings")
            form = QFormLayout()
            box.addLayout(form)
            enabled = QCheckBox("Use this onboard profile")
            enabled.setChecked(self.slot_data["flag"] == "enabled")

            def enable(on):
                if on and self.slot_data["flag"] != "enabled":
                    self.doc["slots"][self.slot] = self.defaults()
                else:
                    self.slot_data["flag"] = "off"
                ui.render()

            enabled.toggled.connect(enable)
            form.addRow("Profile state", enabled)
            if enabled.isChecked():
                name = QLineEdit(self.slot_data["name"])
                name.setMaxLength(16)
                name.textEdited.connect(lambda v: self.slot_data.update(name=v))
                form.addRow("Name", name)
                box.addWidget(button("Reset draft to stock defaults", lambda: self.reset(ui)))
                self.features(layout)
            files = card(layout, "Configuration backup")
            files.addWidget(
                label("Save the full stock configuration record or load a saved record for review.")
            )
            row = QHBoxLayout()
            files.addLayout(row)
            row.addWidget(button("Export on-device record…", ui.export_config))
            row.addWidget(button("Import record…", ui.import_config))
            return
        if self.slot_data["flag"] != "enabled":
            box = card(layout, "Empty profile")
            box.addWidget(label("Enable this slot in Profiles to edit its assignments."))
            box.addWidget(button("Open Profiles", lambda: ui.go("Profiles")))
            return
        if section == "Button Mapping":
            box = card(layout, "Physical button assignment")
            drawing = ControllerDrawing(True)
            drawing.setMinimumHeight(225)
            drawing.selected = self.selected
            box.addWidget(drawing)
            form = QFormLayout()
            box.addLayout(form)
            keys = QComboBox()
            for k in config.BUTTONS:
                keys.addItem(DISPLAY.get(k, k), k)
            keys.setCurrentIndex(keys.findData(self.selected))
            targets = QComboBox()
            form.addRow("Physical button", keys)
            form.addRow("Gamepad output", targets)

            def select(k):
                self.selected = k
                drawing.selected = k
                drawing.update()
                targets.blockSignals(True)
                targets.clear()
                targets.addItems(KEY_NAMES)
                value = self.section("mapping").get(k, "None")
                if targets.findText(value) < 0:
                    targets.addItem(value)
                targets.setCurrentText(value)
                targets.blockSignals(False)

            select(self.selected)
            keys.currentIndexChanged.connect(lambda _: select(keys.currentData()))
            drawing.picked.connect(lambda k: keys.setCurrentIndex(keys.findData(k)))
            targets.currentTextChanged.connect(lambda v: self.set_value("mapping", self.selected, v))
            return
        if section == "RGB Lighting":
            box = card(layout, "Ring animation")
            line = QHBoxLayout()
            box.addLayout(line)
            themes = QComboBox()
            for code, name in THEMES.items():
                themes.addItem(name.title(), code)
            themes.setCurrentIndex(themes.findData(self.theme))
            line.addWidget(themes)
            line.addWidget(button("Apply theme…", lambda: ui.change_theme(themes.currentData())))
            for group, title in (
                ("led_dynamic", "Dynamic"),
                ("led_hotwheel", "Hotwheel"),
                ("led_single", "Custom ring LEDs"),
            ):
                form = QFormLayout()
                card(layout, title).addLayout(form)
                if group == "led_single":
                    for i in range(24):
                        self.color(
                            form, group, "colors", f"{'Left' if i < 12 else 'Right'} LED {i % 12 + 1}", i
                        )
                else:
                    self.color(form, group, "color", "Foreground")
                    self.color(form, group, "bg_color", "Background")
                    if group == "led_hotwheel":
                        self.number(form, group, "speed", "Speed", 1, 15)
            return
        for group, title, limit in (
            ("sticks", "Joystick range", 128),
            ("triggers", "Trigger range", 255),
            ("xinput_rumble", "Trigger vibration range", 100),
        ):
            form = QFormLayout()
            card(layout, title).addLayout(form)
            for side in ("left", "right"):
                for end in ("start", "end"):
                    self.number(form, group, f"{side}_{end}", f"{side.title()} {end}", 0, limit)
        form = QFormLayout()
        card(layout, "Motor strength").addLayout(form)
        for side in ("left", "right"):
            self.number(form, "rumble", side, side.title(), 0, 1, True)
        self.gyro(layout)

    def section(self, group):
        section = self.slot_data[group]
        return section if section["flag"] == "enabled" else self.defaults()[group]

    def set_value(self, group, key, value):
        if self.slot_data[group]["flag"] != "enabled":
            self.slot_data[group] = copy.deepcopy(self.section(group))
            if group == "sixaxis":
                self.slot_data[group].update(keys_map="0x00008000", trigger_mode=1, mapping_type=1)
            self.slot_data[group]["flag"] = "enabled"
        self.slot_data[group][key] = value

    def reset(self, ui):
        self.doc["slots"][self.slot] = self.defaults()
        ui.render()

    def features(self, layout):
        box = card(layout, "Stick and trigger options")
        for name in config.FEATURES.values():
            cb = QCheckBox(
                name.replace("_", " ").replace("LS", "left stick").replace("RS", "right stick").capitalize()
            )
            values = self.section("special")["features"]
            cb.setChecked(isinstance(values, list) and name in values)

            def change(checked, key=name):
                current = self.section("special")["features"]
                bits = list(current) if isinstance(current, list) else []
                if checked and key not in bits:
                    bits.append(key)
                elif not checked and key in bits:
                    bits.remove(key)
                self.set_value("special", "features", bits)

            cb.toggled.connect(change)
            box.addWidget(cb)

    def number(self, form, group, key, title, low, high, floating=False):
        w = QDoubleSpinBox() if floating else QSpinBox()
        w.setRange(low, high)
        if floating:
            w.setSingleStep(0.05)
        w.setValue(self.section(group)[key] or 0)
        w.valueChanged.connect(partial(self.set_value, group, key))
        form.addRow(title, w)
        return w

    def color(self, form, group, key, title, i=None):
        value = self.section(group)[key]
        value = value if i is None else value[i]
        w = QPushButton(value)

        def choose():
            c = QColorDialog.getColor(QColor(w.text()), w, title)
            if c.isValid():
                v = c.name()
                w.setText(v)
                if i is None:
                    self.set_value(group, key, v)
                else:
                    colors = list(self.section(group)[key])
                    colors[i] = v
                    self.set_value(group, key, colors)

        w.clicked.connect(choose)
        form.addRow(title, w)

    def gyro(self, layout):
        form = QFormLayout()
        card(layout, "Gyroscope").addLayout(form)
        gyro = self.slot_data["sixaxis"]

        def choice(title, values, value, fn):
            w = QComboBox()
            for name, code in values:
                w.addItem(name, code)
            w.setCurrentIndex(w.findData(value))
            w.currentIndexChanged.connect(lambda _: fn(w.currentData()))
            form.addRow(title, w)
            return w

        mode = gyro["mapping_type"] if gyro["flag"] == "enabled" else 0
        fields = []

        def set_mode(v):
            if v:
                self.set_value("sixaxis", "mapping_type", v)
            else:
                gyro = self.slot_data["sixaxis"]
                gyro["flag"] = "disabled"
            for widget in fields:
                widget.setEnabled(bool(v))

        choice("Mapping", [("Off", 0), ("Right stick", 1), ("Left stick", 2)], mode, set_mode)
        active = self.section("sixaxis")
        key_code = int(active["keys_map"], 16)
        fields.append(
            choice(
                "Activation key",
                GYRO_KEYS.items(),
                key_code if key_code in GYRO_KEYS.values() else GYRO_KEYS["RT"],
                lambda v: self.set_value("sixaxis", "keys_map", f"0x{v:08x}"),
            )
        )
        fields.append(
            choice(
                "Activation mode",
                [("Hold button", 1), ("Press to toggle", 2)],
                2 if active["trigger_mode"] == 2 else 1,
                lambda v: self.set_value("sixaxis", "trigger_mode", v),
            )
        )
        fields.append(self.number(form, "sixaxis", "sensitivity", "Sensitivity", 1, 10))
        fields.append(self.number(form, "sixaxis", "dead_compensate", "Dead-zone compensation", 0, 100))
        for widget in fields:
            widget.setEnabled(bool(mode))
