"""Native controls edit a local copy. The device adapter owns every read and commit."""

import copy

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
)
from ultimate2 import config
from ultimate2.gui.catalog import DISPLAY, GYRO_KEYS, KEY_NAMES
from ultimate2.protocol import THEMES

from .widgets import ComboBox as QComboBox
from .widgets import DoubleSpinBox as QDoubleSpinBox
from .widgets import LedRing, button, card, color_icon, label
from .widgets import SpinBox as QSpinBox


def output_name(code):
    if code is None or code == "None":
        return "Unassigned"
    if code in DISPLAY:
        return f"{code} (extra button {DISPLAY[code]})"
    return code.replace("_", " ")


def describe_change(path, saved, wanted):
    parts = path.split("/")
    if len(parts) < 3 or parts[0] != "slots":
        return path.replace("_", " ")
    index = int(parts[1])
    before, after = saved[index], wanted[index]
    for part in parts[2:]:
        before = before[int(part)] if isinstance(before, list) else before[part]
        after = after[int(part)] if isinstance(after, list) else after[part]
    group = parts[2]
    titles = {
        "name": "Name",
        "flag": "Profile enabled",
        "mapping": "Button mapping",
        "sticks": "Joystick range",
        "triggers": "Trigger range",
        "rumble": "Motor strength",
        "sixaxis": "Gyro to stick",
        "special": "Stick / trigger options",
        "xinput_rumble": "Trigger vibration",
        "led_dynamic": "Dynamic colors",
        "led_hotwheel": "Hotwheel colors",
        "led_single": "Custom ring colors",
    }
    title = titles.get(group, group.replace("_", " ").title())
    if group == "mapping" and len(parts) == 4 and parts[3] != "flag":
        title = DISPLAY.get(parts[3], parts[3])
        before, after = output_name(before), output_name(after)
    elif len(parts) == 5 and parts[3] == "colors":
        led = int(parts[4])
        title = f"{'Left' if led < 12 else 'Right'} ring LED {led % 12 + 1}"
    elif len(parts) >= 4:
        fields = {
            "flag": "custom settings",
            "color": "foreground",
            "bg_color": "background",
            "left_start": "left start",
            "left_end": "left end",
            "right_start": "right start",
            "right_end": "right end",
        }
        title += " · " + fields.get(parts[3], parts[3].replace("_", " "))
    if group == "rumble" and parts[-1] in ("left", "right"):
        before, after = (
            f"{value * 100:g}%" if value is not None else "Unset"
            for value in (before, after)
        )
    if group == "sixaxis" and parts[-1] == "type":
        before, after = output_name(before), output_name(after)
    return f"Profile {index + 1} · {title}: {before} → {after}"


class Editor:
    def __init__(self):
        self.raw = None
        self.doc = None
        self.slot = 0
        self.selected = "P3"
        self.theme = None
        self.pending_feedback = None
        self.draft_feedback = None
        self.wanted_theme = None
        self.deleted_slots = set()

    def load(self, data):
        self.raw, self.theme = data
        self.wanted_theme = self.theme
        self.doc = config.decode(self.raw)
        self.deleted_slots = set()

    def has_draft(self):
        return bool(
            self.raw
            and (self.doc != config.decode(self.raw) or self.wanted_theme != self.theme)
        )

    def controls(self, ui, layout):
        self.pending_feedback = None
        self.draft_feedback = None
        if self.raw is None:
            return
        bank = self.doc.get("gamepad_mode")
        bank_name = {
            0: "Switch",
            1: "BT-side USB profiles (older firmware)",
            3: "USB / 2.4 GHz profiles",
        }.get(bank, str(bank))
        note = label(
            f"Loaded settings: {bank_name}. "
            + (
                "Older firmware selects different USB profiles with the rear switch. Alpha.7 unifies wired profiles. "
                if bank == 1
                else "These onboard profiles are shared with 2.4 GHz. "
            )
            + "Bluetooth Hybrid mappings use their own three profiles."
        )
        layout.addWidget(note)
        box = card(layout, "Edit an onboard profile")
        toolbar = QHBoxLayout()
        box.addLayout(toolbar)
        slots = QComboBox()
        slots.setObjectName("editingProfile")
        for i, slot in enumerate(self.doc["slots"]):
            name = (
                (slot["name"] or "Untitled")
                if slot["flag"] in ("enabled", "disabled")
                else "Empty"
            )
            if slot["flag"] == "disabled":
                name += " · Disabled"
            slots.addItem(f"Profile {i + 1} · {name}", i)
        slots.setCurrentIndex(self.slot)
        slots.currentIndexChanged.connect(
            lambda i: (setattr(self, "slot", i), ui.render())
        )
        toolbar.addWidget(slots, 1)
        toolbar.addWidget(button("Reload settings", ui.read_config))
        remove = button("Delete profile…", lambda: self.delete(ui))
        remove.setObjectName("deleteProfile")
        remove.setEnabled(self.slot_data["flag"] in ("enabled", "disabled"))
        toolbar.addWidget(remove)

        def pending():
            ui.update_draft()

        self.draft_feedback = pending
        pending()
        box.addWidget(
            label(
                "Selecting a profile here only chooses what you edit. Use the profile button on the controller to activate it.",
                "muted",
            )
        )

    @property
    def slot_data(self):
        return self.doc["slots"][self.slot]

    def defaults(self):
        return config.default_slot(
            copy.deepcopy(self.doc), self.slot, f"Profile {self.slot + 1}"
        )["slots"][self.slot]

    def encoded(self):
        # Upstream truncates names by code point. Check UTF-16 storage before packing.
        previous = config.decode(self.raw)
        for index, slot in enumerate(self.doc["slots"]):
            for group, maximum in (
                ("sticks", 128),
                ("triggers", 255),
                ("xinput_rumble", 100),
            ):
                section = slot[group]
                if (
                    section == previous["slots"][index][group]
                    or section["flag"] != "enabled"
                ):
                    continue
                for side in ("left", "right"):
                    if (
                        not 0
                        <= section[side + "_start"]
                        <= section[side + "_end"]
                        <= maximum
                    ):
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
            box = card(layout, "Load your controller settings")
            box.addWidget(label(ui.configuration_hint()))
            b = button("Load settings", ui.read_config, True)
            b.setEnabled(ui.has_pad())
            box.addWidget(b)
            return
        if section == "Profiles":
            box = card(layout, "Profile settings")
            form = QFormLayout()
            box.addLayout(form)
            enabled = QCheckBox("Use this onboard profile")
            enabled.setChecked(self.slot_data["flag"] == "enabled")

            def enable(on):
                if on:
                    if self.slot_data["flag"] not in ("enabled", "disabled"):
                        self.reset(ui)
                        return
                    self.slot_data["flag"] = "enabled"
                else:
                    self.slot_data["flag"] = "disabled"
                ui.render()

            enabled.toggled.connect(enable)
            form.addRow("Profile state", enabled)
            if enabled.isChecked():
                name = QLineEdit(self.slot_data["name"])
                name.setMaxLength(16)

                def rename(value):
                    self.slot_data.update(name=value)
                    self.draft_feedback()

                name.textEdited.connect(rename)
                form.addRow("Name", name)
                box.addWidget(
                    button("Reset draft to stock defaults", lambda: self.reset(ui))
                )
            files = card(layout, "Configuration backup")
            files.addWidget(
                label(
                    "Export saves the last settings read from the controller. Import loads three profiles into your draft; save them to apply."
                )
            )
            row = QHBoxLayout()
            files.addLayout(row)
            row.addWidget(button("Export saved settings…", ui.export_config))
            row.addWidget(button("Import settings…", ui.import_config))
            return
        if self.slot_data["flag"] != "enabled":
            disabled = self.slot_data["flag"] == "disabled"
            box = card(layout, "Disabled profile" if disabled else "Empty profile")
            box.addWidget(
                label(
                    "This profile is disabled. Enable it to keep editing its saved settings."
                    if disabled
                    else "This slot is empty. Create a profile in your draft, choose its settings, then save to the controller."
                )
            )

            def enable_profile():
                if disabled:
                    self.slot_data["flag"] = "enabled"
                    ui.render()
                else:
                    self.reset(ui)

            box.addWidget(
                button(
                    "Enable this profile in draft"
                    if disabled
                    else "Create profile in draft",
                    enable_profile,
                    True,
                )
            )
            return
        if section == "Button Mapping":
            drawing = ui.add_live(layout, True)
            box = card(layout, "Button assignment")
            box.addWidget(
                label(
                    "Click a button on the diagram or select a row below. Amber marks the button you’re editing. Green shows the gamepad output Linux receives from the active onboard profile."
                )
            )
            form = QFormLayout()
            box.addLayout(form)
            keys = QComboBox()
            for k in config.BUTTONS:
                keys.addItem(DISPLAY.get(k, k), k)
            targets = QComboBox()
            targets.setObjectName("mappingOutput")
            for target in KEY_NAMES:
                targets.addItem(output_name(target), target)
            form.addRow("Physical button", keys)
            form.addRow("Send as", targets)
            explanation = label("")
            box.addWidget(explanation)
            saved = config.decode(self.raw)["slots"][self.slot]
            table = QTableWidget(len(config.BUTTONS), 3)
            table.setHorizontalHeaderLabels(
                ["Controller button", "Saved output", "Draft output"]
            )
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            table.verticalHeader().hide()
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            table.setSelectionMode(QAbstractItemView.SingleSelection)
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setMinimumHeight(160)
            table.setMaximumHeight(250)
            table.setAccessibleName("Profile button assignments")
            box.addWidget(table)
            mapping = self.section("mapping")
            for row, k in enumerate(config.BUTTONS):
                stored = (
                    "Empty slot"
                    if saved["flag"] != "enabled"
                    else "Profile default"
                    if saved["mapping"]["flag"] != "enabled"
                    else output_name(saved["mapping"][k])
                )
                for col, value in enumerate(
                    (DISPLAY.get(k, k), stored, output_name(mapping[k]))
                ):
                    table.setItem(row, col, QTableWidgetItem(value))

            def describe():
                name = DISPLAY.get(self.selected, self.selected)
                target = targets.currentData()
                if target == "None":
                    text = f"{name} has no assigned gamepad output."
                elif target in DISPLAY:
                    text = f"{name} uses stock extra-button code {target}. XInput has no separate gamepad button for {DISPLAY[target]}."
                else:
                    text = f"With profile {self.slot + 1} active, pressing {name} sends {output_name(target)}."
                explanation.setText(
                    text + "  Save to controller applies this assignment."
                )

            def select(k):
                self.selected = k
                drawing.selected = k
                drawing.update()
                row = config.BUTTONS.index(k)
                table.blockSignals(True)
                table.selectRow(row)
                table.blockSignals(False)
                keys.blockSignals(True)
                keys.setCurrentIndex(keys.findData(k))
                keys.blockSignals(False)
                targets.blockSignals(True)
                value = self.section("mapping")[k]
                if targets.findData(value) < 0:
                    targets.addItem(output_name(value), value)
                targets.setCurrentIndex(targets.findData(value))
                targets.blockSignals(False)
                describe()

            def assign(_):
                value = targets.currentData()
                self.set_value("mapping", self.selected, value)
                table.item(config.BUTTONS.index(self.selected), 2).setText(
                    output_name(value)
                )
                describe()

            select(self.selected)
            keys.currentIndexChanged.connect(lambda _: select(keys.currentData()))
            drawing.picked.connect(select)
            table.currentCellChanged.connect(
                lambda row, *_: select(config.BUTTONS[row]) if row >= 0 else None
            )
            targets.currentIndexChanged.connect(assign)
            return
        if section == "RGB Lighting":
            box = card(layout, "Ring animation")
            line = QHBoxLayout()
            box.addLayout(line)
            themes = QComboBox()
            for code, name in THEMES.items():
                themes.addItem(name.title(), code)
            themes.setObjectName("lightingTheme")
            themes.setCurrentIndex(themes.findData(self.wanted_theme))
            line.addWidget(themes)
            feedback = label("")
            feedback.setObjectName("lightingSaveStatus")
            box.addWidget(feedback)
            box.addWidget(
                label(
                    f"Editing profile {self.slot + 1}. Colors appear on the controller when this profile is active."
                )
            )

            def pending():
                _, changes = self.encoded()
                feedback.setText(
                    "Unsaved lighting · Save to controller to apply your colors and animation."
                    if changes or self.wanted_theme != self.theme
                    else "Colors match the loaded profile. Choose colors or an animation, then save to apply."
                )

            box.addWidget(
                label(
                    "Swatches show a brighter LED preview; saved RGB codes and controller colors are unchanged."
                )
            )
            self.pending_feedback = pending

            def choose_theme(_):
                self.wanted_theme = themes.currentData()
                pending()
                self.draft_feedback()
                ui.render()

            themes.currentIndexChanged.connect(choose_theme)
            pending()
            for group, title in (
                ("led_dynamic", "Dynamic"),
                ("led_hotwheel", "Hotwheel"),
                ("led_single", "Custom ring LEDs"),
            ):
                if group != {2: "led_dynamic", 3: "led_hotwheel", 4: "led_single"}.get(
                    self.wanted_theme
                ):
                    continue
                box = card(layout, title)
                if group == "led_single":
                    box.addWidget(
                        label(
                            "Click a square to set that LED’s color. The rings show the controller from the front."
                        )
                    )
                    rings = QHBoxLayout()
                    box.addLayout(rings)
                    for start, side in ((0, "Left"), (12, "Right")):
                        ring = LedRing(
                            self.section(group)["colors"][start : start + 12], side
                        )

                        def change(index, color, offset=start):
                            colors = list(self.section("led_single")["colors"])
                            colors[offset + index] = color
                            self.set_value("led_single", "colors", colors)

                        ring.colorChanged.connect(change)
                        rings.addWidget(ring)
                else:
                    form = QFormLayout()
                    box.addLayout(form)
                    self.color(form, group, "color", "Foreground")
                    self.color(form, group, "bg_color", "Background")
                    if group == "led_hotwheel":
                        self.number(form, group, "speed", "Speed", 1, 15)
            if self.wanted_theme == 5:
                box.addWidget(
                    label(
                        "The rings will be off after saving. Your saved colors are kept for the other lighting modes."
                    )
                )
            return
        if section == "Joysticks and Triggers":
            for group, title, limit in (
                ("sticks", "Joystick input range", 128),
                ("triggers", "Trigger input range", 255),
            ):
                box = card(layout, title)
                box.addWidget(
                    label(
                        "Start is the inner dead zone; end is the full-output threshold. Keep start at or below end. Values use the controller’s native scale.",
                        "muted",
                    )
                )
                form = QFormLayout()
                box.addLayout(form)
                for side in ("left", "right"):
                    for end in ("start", "end"):
                        w = self.number(
                            form,
                            group,
                            f"{side}_{end}",
                            f"{side.title()} {'inner dead zone' if end == 'start' else 'outer limit'}",
                            0,
                            limit,
                        )
                        w.setSuffix(f" / {limit}")
            self.features(layout)
            return
        form = QFormLayout()
        card(layout, "Motor strength").addLayout(form)
        for side in ("left", "right"):
            self.number(form, "rumble", side, side.title(), 0, 1, True)
        form = QFormLayout()
        card(layout, "Trigger vibration range").addLayout(form)
        for side in ("left", "right"):
            for end in ("start", "end"):
                self.number(
                    form,
                    "xinput_rumble",
                    f"{side}_{end}",
                    f"{side.title()} {end}",
                    0,
                    100,
                )
        self.gyro(layout)

    def section(self, group):
        section = self.slot_data[group]
        return section if section["flag"] == "enabled" else self.defaults()[group]

    def set_value(self, group, key, value):
        if self.slot_data[group]["flag"] != "enabled":
            self.slot_data[group] = copy.deepcopy(self.section(group))
            if group == "sixaxis":
                self.slot_data[group].update(
                    keys_map="0x00008000", trigger_mode=1, mapping_type=1
                )
            self.slot_data[group]["flag"] = "enabled"
        self.slot_data[group][key] = value
        if self.pending_feedback:
            self.pending_feedback()
        if self.draft_feedback:
            self.draft_feedback()

    def reset(self, ui):
        if self.slot in self.deleted_slots:
            saved = config.decode(self.raw)
            if saved["cur_slot"] == self.slot and self.doc["cur_slot"] == 3:
                self.doc["cur_slot"] = self.slot
            self.deleted_slots.discard(self.slot)
        self.doc["slots"][self.slot] = self.defaults()
        ui.render()

    def delete(self, ui):
        index = self.slot
        if self.slot_data["flag"] not in ("enabled", "disabled"):
            return
        if not ui.confirm(
            "Delete profile from draft",
            f"Clear Profile {index + 1} ({self.slot_data['name'] or 'Untitled'})? "
            "Its slot will become empty and reusable. This is a draft change until you review and save to the controller.",
        ):
            return
        saved = config.decode(self.raw)
        if saved["slots"][index]["flag"] not in ("enabled", "disabled"):
            # Creating and deleting an unsaved profile cancels that draft.
            self.doc["slots"][index] = copy.deepcopy(saved["slots"][index])
        else:
            empty = config.decode(bytes([0xFF]) * len(self.raw))["slots"][index]
            empty.update(flag="off", name="")  # Firmware's documented deleted marker.
            self.doc["slots"][index] = empty
            self.deleted_slots.add(index)
            if self.doc["cur_slot"] == index:
                self.doc["cur_slot"] = (
                    3  # Default after saving removal of the active profile.
                )
        ui.render()

    def review_changes(self, changes):
        saved = config.decode(self.raw)["slots"]
        removed = {
            i for i in self.deleted_slots if self.doc["slots"][i]["flag"] == "off"
        }
        lines = [
            f"Delete Profile {i + 1} · {saved[i]['name'] or 'Untitled'}; leave an empty reusable slot"
            for i in sorted(removed)
        ]
        other = []
        for path in changes:
            parts = path.split("/")
            if len(parts) > 1 and parts[0] == "slots" and int(parts[1]) in removed:
                continue
            if path == "cur_slot" and config.decode(self.raw)["cur_slot"] in removed:
                lines.append("Return the controller to its Default profile")
            else:
                other.append(describe_change(path, saved, self.doc["slots"]))
        all_lines = lines + other
        return "\n".join(
            all_lines[:14]
            + ([f"… and {len(all_lines) - 14} more"] if len(all_lines) > 14 else [])
        )

    def features(self, layout):
        box = card(layout, "Stick and trigger options")
        for name in config.FEATURES.values():
            cb = QCheckBox(
                name.replace("_", " ")
                .replace("LS", "left stick")
                .replace("RS", "right stick")
                .capitalize()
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
            w.setRange(low * 100, high * 100)
            w.setSingleStep(5)
            w.setSuffix(" %")
        w.setValue((self.section(group)[key] or 0) * (100 if floating else 1))
        w.valueChanged.connect(
            lambda value: self.set_value(group, key, value / 100 if floating else value)
        )
        form.addRow(title, w)
        return w

    def color(self, form, group, key, title, i=None):
        value = self.section(group)[key]
        value = value if i is None else value[i]
        w = QPushButton(value)
        w.setIcon(color_icon(value))
        w.setIconSize(QSize(42, 26))
        w.setToolTip("Saved RGB " + value + " · brightness-adjusted LED preview")

        def choose():
            c = QColorDialog.getColor(QColor(w.text()), w, title)
            if c.isValid():
                v = c.name()
                w.setText(v)
                w.setIcon(color_icon(v))
                w.setToolTip("Saved RGB " + v + " · brightness-adjusted LED preview")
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
        box = card(layout, "Gyroscope to stick")
        box.addWidget(
            label(
                "Convert controller motion into stick movement for this profile. Native gyro input in compatible games is separate from this mapping.",
                "muted",
            )
        )
        box.addLayout(form)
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

        choice(
            "Mapping",
            [("Off", 0), ("Right stick", 1), ("Left stick", 2)],
            mode,
            set_mode,
        )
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
        fields.append(
            self.number(
                form, "sixaxis", "dead_compensate", "Dead-zone compensation", 0, 100
            )
        )
        for widget in fields:
            widget.setEnabled(bool(mode))
