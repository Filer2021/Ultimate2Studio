"""Direct-USB Hybrid alpha customization, separate from stock profile banks."""

import json
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QTabBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import hybrid, management, shared_tuning
from .hybrid_controls import ProfileEditor, assignment, stick_description
from .hybrid_lighting import LightingEditor, THEMES
from .widgets import ComboBox as QComboBox
from .widgets import button, card, label


class FeatureStack(QStackedWidget):
    """Hidden mapping forms must not force wider hardware-tuning pages."""

    def __init__(self):
        super().__init__()
        self.currentChanged.connect(lambda _: self.updateGeometry())

    def minimumSizeHint(self):
        current = self.currentWidget()
        return current.minimumSizeHint() if current else super().minimumSizeHint()

    def sizeHint(self):
        current = self.currentWidget()
        return current.sizeHint() if current else super().sizeHint()


class Work(QThread):
    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.fn()
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - report worker errors to the page
            self.error = str(exc) or type(exc).__name__


class HybridPage(QWidget):
    changed = Signal()

    def __init__(self, parent, endpoint, snapshot):
        super().__init__(parent)
        self.host = parent if hasattr(parent, "busy") else None
        self.setObjectName("hybridSettingsEditor")
        self.setMinimumHeight(535)
        self.endpoint = endpoint
        self.worker = None
        self.slot = 0
        self.snapshot = snapshot
        self.lighting_theme = snapshot.onboard_theme
        self.tuning = shared_tuning.SharedEditor()
        if snapshot.onboard is not None:
            self.tuning.load((snapshot.onboard, snapshot.onboard_theme))
        self.tuning.draft_feedback = self.draft_changed
        self.profiles = [bytearray(p) for p in snapshot.profiles]
        self.initial = snapshot.initial
        self.quick_profiles = [
            bytearray(p)
            for p in (
                snapshot.quick_profiles
                or tuple(hybrid.inherited_profile() for _ in range(3))
            )
        ]
        self.quick_activation = list(snapshot.quick_activation)
        self.lighting = [
            bytearray(p) for p in (snapshot.lighting or self.default_lighting())
        ]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        profile_box = card(layout, "Edit a Hybrid profile")
        self.profile_card = profile_box.parentWidget()
        toolbar = QHBoxLayout()
        profile_box.addLayout(toolbar)
        self.selector = QComboBox()
        self.selector.setObjectName("hybridEditingProfile")
        self.selector.addItems([f"Profile {i + 1}" for i in range(3)])
        toolbar.addWidget(self.selector, 1)
        self.file_actions = {}
        for title, method in (
            ("Reload settings", self.reload),
            ("Import…", self.import_file),
            ("Export…", self.export_file),
        ):
            action = button(title, method)
            self.file_actions[title] = action
            toolbar.addWidget(action)
        self.file_actions["Reload settings"].setToolTip(
            "Read all three saved Hybrid profiles. Unsaved drafts require confirmation before discarding."
        )
        self.file_actions["Import…"].setToolTip(
            "Load three profiles from a JSON file into the draft; review and save to apply them."
        )
        self.file_actions["Export…"].setToolTip(
            "Save all three Hybrid profiles, including draft edits, to a JSON file."
        )
        profile_box.addWidget(
            label(
                "Selecting a profile here only chooses what you edit. Use the profile button on the controller to activate it.",
                "muted",
            )
        )
        self.features = QTabBar()
        self.features.setObjectName("hybridFeatures")
        self.features.setExpanding(False)
        for title in (
            "Lighting",
            "Buttons && keys",
            "Sticks / triggers",
            "Mouse",
            "Motion / vibration",
            "Profiles",
        ):
            self.features.addTab(title)
        layout.addWidget(self.features)
        self.layers = QTabBar()
        self.layers.setObjectName("hybridLayers")
        self.layers.setExpanding(False)
        self.layers.addTab("Normal")
        self.layers.addTab("While holding…")
        layout.addWidget(self.layers)
        self.bodies = FeatureStack()
        layout.addWidget(self.bodies, 1)

        lighting_body = QWidget()
        lighting_layout = QVBoxLayout(lighting_body)
        lighting_layout.setContentsMargins(0, 0, 0, 0)
        lighting_box = card(lighting_layout, "Profile lighting")
        self.normal_lighting = LightingEditor()
        lighting_box.addWidget(self.normal_lighting)
        lighting_box.addWidget(
            label(
                "Colors belong to this profile; Normal and the held layer share them. "
                "The lighting mode applies across all profiles and connections, like the controller's lighting button. "
                "Both the button and a saved Studio mode remain in effect after reboot."
                if shared_tuning.global_lighting(snapshot.identity) else
                "Lighting is shared by Normal and the held layer.", "muted"
            )
        )
        lighting_layout.addStretch()
        self.bodies.addWidget(lighting_body)
        self.normal_lighting.changed.connect(self.lighting_changed)
        if snapshot.schema < 5:
            self.normal_lighting.setEnabled(False)
            lighting_box.insertWidget(
                0,
                label(
                    "Hybrid lighting requires alpha.8 or later. Install it, then reload Hybrid Settings."
                ),
            )

        mapping_body = QWidget()
        mapping_layout = QVBoxLayout(mapping_body)
        mapping_layout.setContentsMargins(0, 0, 0, 0)
        quick_box = card(mapping_layout)
        self.quick_panel = quick_box.parentWidget()
        self.quick_enabled = QCheckBox("Enable Quick Layer")
        quick_bar = QHBoxLayout()
        quick_box.addLayout(quick_bar)
        self.quick_hold = QComboBox()
        self.quick_hold.addItems(hybrid.BUTTONS[:22])
        self.quick_report = QCheckBox("Also send this button’s normal output")
        quick_bar.addWidget(self.quick_enabled)
        quick_bar.addWidget(QLabel("Hold"))
        quick_bar.addWidget(self.quick_hold)
        quick_bar.addStretch()
        quick_box.addWidget(self.quick_report)
        self.layer_note = QLabel(
            "Release to return to Normal. Unchanged controls inherit Normal."
        )
        self.layer_note.setWordWrap(True)
        quick_box.addWidget(self.layer_note)
        copy = button("Use another profile for Quick Layer…", self.copy_quick)
        mapping_box = card(mapping_layout)
        self.mapping_title = label("", "section")
        self.mapping_note = label("", "muted")
        mapping_box.addWidget(self.mapping_title)
        mapping_box.addWidget(self.mapping_note)
        self.views = QStackedWidget()
        self.editor = ProfileEditor(snapshot.schema)
        self.quick_editor = ProfileEditor(snapshot.schema, quick=True)
        self.views.addWidget(self.editor)
        self.views.addWidget(self.quick_editor)
        mapping_box.addWidget(self.views)
        self.bodies.addWidget(mapping_body)
        self.editor.changed.connect(self.normal_changed)
        self.quick_editor.changed.connect(self.draft_changed)
        self.quick_enabled.toggled.connect(self.quick_changed)
        self.quick_hold.currentIndexChanged.connect(self.quick_changed)
        self.quick_report.toggled.connect(self.quick_changed)
        self.copy_quick_button = copy
        if snapshot.schema < 4:
            self.layers.setTabEnabled(1, False)
            for widget in (
                self.quick_enabled,
                self.quick_hold,
                self.quick_report,
                copy,
            ):
                widget.setEnabled(False)
            self.layer_note.setText(
                "Quick Layers require Hybrid alpha.5 or later. Normal assignments remain editable."
            )
        motion_body = QWidget()
        motion_layout = QVBoxLayout(motion_body)
        motion_layout.setContentsMargins(0, 0, 0, 0)
        motion_box = card(motion_layout, "Hybrid motion and vibration")
        motion_box.addWidget(
            label(
                "Game vibration works in Hybrid. Use Controller to test the left motor, right motor or both."
            )
        )
        if self.host:
            motion_box.addWidget(
                button(
                    "Open Controller motor tests", lambda: self.host.go("Controller")
                )
            )
        self.motion_tuning = QVBoxLayout()
        motion_layout.addLayout(self.motion_tuning)
        motion_layout.addStretch()
        self.bodies.addWidget(motion_body)
        tuning_body = QWidget()
        tuning_layout = QVBoxLayout(tuning_body)
        tuning_layout.setContentsMargins(0, 0, 0, 0)
        self.stick_tuning = QVBoxLayout()
        tuning_layout.addLayout(self.stick_tuning)
        tuning_layout.addWidget(
            button("Edit stick direction key assignments…", self.stick_assignments)
        )
        tuning_layout.addStretch()
        self.bodies.addWidget(tuning_body)
        profiles_body = QWidget()
        profiles_layout = QVBoxLayout(profiles_body)
        profiles_layout.setContentsMargins(0, 0, 0, 0)
        profiles_box = card(profiles_layout, "Hybrid profile options")
        startup = QHBoxLayout()
        profiles_box.addLayout(startup)
        startup.addWidget(QLabel("Start Hybrid with"))
        self.start = QComboBox()
        self.start.addItems([f"Profile {i + 1}" for i in range(3)])
        self.start.setCurrentIndex(self.initial)
        startup.addWidget(self.start)
        startup.addStretch()
        self.start.setToolTip(
            "Initial Hybrid profile after connecting or restarting Bluetooth; does not change the active profile immediately."
        )
        self.start.currentIndexChanged.connect(self.initial_changed)
        profiles_box.addWidget(
            label(
                "Used next time Bluetooth Hybrid connects. Cycle profiles with the controller's profile button.",
                "muted",
            )
        )
        profiles_box.addWidget(
            label(
                "Each profile has Normal assignments and one held Quick Layer. Import and Export at the top include all three profiles and draft edits.",
                "muted",
            )
        )
        profiles_box.addWidget(copy)
        profiles_layout.addStretch()
        self.bodies.addWidget(profiles_body)
        self.feedback = QLabel(
            "Direct USB configuration · changes are drafts until saved."
        )
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.selector.currentIndexChanged.connect(self.select)
        self.features.currentChanged.connect(self.feature_changed)
        self.layers.currentChanged.connect(self.views.setCurrentIndex)
        self.views.currentChanged.connect(self.layer_changed)
        self.draw()
        self.feature_changed(0)

    def feature_changed(self, index):
        sections = {1: "buttons", 3: "mouse"}
        mapping = index in sections
        self.layers.setVisible(mapping)
        self.bodies.setCurrentIndex(1 if mapping else {0: 0, 2: 3, 4: 2, 5: 4}[index])
        if mapping:
            self.editor.set_section(sections[index])
            self.quick_editor.set_section(sections[index])
            self.mapping_title.setText(
                ("Held layer · " if self.views.currentIndex() else "Normal · ")
                + self.features.tabText(index).replace("&&", "&")
            )
            self.mapping_note.setText(
                {
                    1: "Choose a button, then assign a gamepad output, keyboard key or mouse button.",
                    3: "Choose gamepad or mouse behavior, pointer speed and mouse deadzone for each stick.",
                }[index]
            )
        self.quick_panel.setVisible(mapping and self.views.currentIndex() == 1)

    def stick_assignments(self):
        self.layers.show()
        self.bodies.setCurrentIndex(1)
        for editor in (self.editor, self.quick_editor):
            editor.set_section("sticks")
        self.mapping_title.setText("Stick direction assignments")
        self.mapping_note.setText(
            "Optional digital outputs for stick directions. Hardware ranges are shared; these assignments belong only to Hybrid."
        )
        self.quick_panel.setVisible(self.views.currentIndex() == 1)

    def render(self):
        """Editor adapter: rebuild tuning cards after creating/enabling a slot."""
        self.draw_tuning()
        self.draft_changed()

    def draw_tuning(self):
        self.tuning.slot = self.slot
        for layout, section in (
            (self.stick_tuning, "Joysticks and Triggers"),
            (self.motion_tuning, "Motion and Vibration"),
        ):
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
                elif item.layout():
                    self.clear_layout(item.layout())
            layout.addWidget(label(shared_tuning.NOTICE, "muted"))
            if self.tuning.raw is None:
                layout.addWidget(
                    label(
                        "Shared tuning requires Hybrid beta.2 or later. Install it and reload settings to edit here. Gyro routing is not included."
                    )
                )
            else:
                self.tuning.draw(self, section, layout)

    @staticmethod
    def clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                HybridPage.clear_layout(item.layout())

    def layer_changed(self, index):
        self.layers.setCurrentIndex(index)
        if self.features.currentIndex() == 2 and self.bodies.currentIndex() == 1:
            self.stick_assignments()
        else:
            self.feature_changed(self.features.currentIndex())

    def dirty(self):
        return (
            self.tuning.has_draft()
            or self.lighting_theme != self.snapshot.onboard_theme
            or tuple(bytes(p) for p in self.profiles) != self.snapshot.profiles
            or self.initial != self.snapshot.initial
            or tuple(bytes(p) for p in self.quick_profiles)
            != (
                self.snapshot.quick_profiles
                or tuple(hybrid.inherited_profile() for _ in range(3))
            )
            or tuple(self.quick_activation) != self.snapshot.quick_activation
            or tuple(bytes(p) for p in self.lighting)
            != (self.snapshot.lighting or self.default_lighting())
        )

    @staticmethod
    def default_lighting():
        return tuple(hybrid.default_lighting() for i in range(3))

    def lighting_changed(self):
        if shared_tuning.global_lighting(self.snapshot.identity):
            self.lighting_theme = self.normal_lighting.theme.currentData()
        self.draft_changed()

    def adopt_live_theme(self, theme):
        # A connection/Customize change may update the global mode while a
        # mapping/color draft is retained. Preserve only an explicit mode draft.
        if self.lighting_theme == self.snapshot.onboard_theme:
            self.lighting_theme = theme
            if shared_tuning.global_lighting(self.snapshot.identity):
                self.normal_lighting.load(self.lighting[self.slot], theme)

    def select(self, index):
        self.slot = index
        self.draw()

    def draw(self):
        self.draw_tuning()
        self.normal_lighting.load(
            self.lighting[self.slot],
            self.lighting_theme if shared_tuning.global_lighting(self.snapshot.identity) else None,
        )
        self.editor.load(self.profiles[self.slot])
        self.quick_editor.load(
            self.quick_profiles[self.slot],
            self.profiles[self.slot],
            self.quick_activation[self.slot],
        )
        value = self.quick_activation[self.slot]
        self.layers.setTabText(
            1,
            "While holding " + hybrid.BUTTONS[(value & 0x7F) - 1]
            if value
            else "While holding…",
        )
        for widget in (self.quick_enabled, self.quick_hold, self.quick_report):
            widget.blockSignals(True)
        self.quick_enabled.setChecked(bool(value))
        self.quick_hold.setCurrentIndex((value & 0x7F) - 1 if value else 19)
        self.quick_report.setChecked(bool(value & 0x80))
        for widget in (self.quick_enabled, self.quick_hold, self.quick_report):
            widget.blockSignals(False)

    def normal_changed(self):
        self.quick_editor.load(
            self.quick_profiles[self.slot],
            self.profiles[self.slot],
            self.quick_activation[self.slot],
        )
        self.draft_changed()

    def quick_changed(self, *_):
        if self.snapshot.schema < 4:
            return
        value = (self.quick_hold.currentIndex() + 1) | (
            0x80 if self.quick_report.isChecked() else 0
        )
        self.quick_activation[self.slot] = (
            value if self.quick_enabled.isChecked() else 0
        )
        self.quick_editor.load(
            self.quick_profiles[self.slot],
            self.profiles[self.slot],
            self.quick_activation[self.slot],
        )
        self.layers.setTabText(
            1,
            "While holding " + hybrid.BUTTONS[(value & 0x7F) - 1]
            if self.quick_enabled.isChecked()
            else "While holding…",
        )
        self.draft_changed()

    def copy_quick(self):
        choices = [f"Profile {i + 1}" for i in range(3)]
        choice, ok = QInputDialog.getItem(
            self,
            "Quick Layer starting point",
            "Copy differences from",
            choices,
            2,
            False,
        )
        if ok:
            source = choices.index(choice)
            self.quick_profiles[self.slot] = bytearray(
                hybrid.quick_from_profile(
                    self.profiles[self.slot],
                    self.profiles[source],
                    schema=self.snapshot.schema,
                )
            )
            self.quick_enabled.setChecked(True)
            self.draw()
            self.features.setCurrentIndex(1)
            self.layers.setCurrentIndex(1)
            self.draft_changed()

    def initial_changed(self, index):
        self.initial = index
        self.draft_changed()

    def draft_changed(self):
        self.feedback.setText(
            "Unsaved Hybrid changes · review and save when ready."
            if self.dirty()
            else "No pending Hybrid changes."
        )
        self.changed.emit()

    def ask(self, title, text):
        return (
            QMessageBox.question(
                self,
                title,
                text,
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            == QMessageBox.Yes
        )

    def work(self, fn, done, *, read_only=False):
        if self.worker:
            return
        if self.host:
            self.worker = True
            self.changed.emit()

            def run(log):
                try:
                    return fn(), None
                except (Exception, SystemExit) as exc:  # noqa: BLE001 - worker boundary reports failures to the page
                    return None, str(exc) or type(exc).__name__

            def finish(result):
                value, error = result
                self.worker = None
                if error:
                    self.feedback.setText(
                        "Connection check failed. Your draft is retained; no settings were written."
                        if read_only
                        else "Operation failed. Reload before another save; an interrupted save may be partial."
                    )
                    QMessageBox.warning(self, "Hybrid settings", error)
                else:
                    done(value)
                self.changed.emit()

            self.host.busy("Reading or saving Hybrid settings…", run, finish)
            return
        self.setEnabled(False)
        worker = Work(fn, self)
        self.worker = worker

        def finish():
            self.worker = None
            self.setEnabled(True)
            if worker.error:
                self.feedback.setText(
                    "Connection check failed. Your draft is retained; no settings were written."
                    if read_only
                    else "Operation failed. Reload before another save; an interrupted multi-profile save may be partial."
                )
                QMessageBox.warning(self, "Hybrid settings", worker.error)
            else:
                done(worker.result)
            worker.deleteLater()

        worker.finished.connect(finish)
        worker.start()

    def loaded(self, snapshot):
        self.snapshot = snapshot
        self.lighting_theme = snapshot.onboard_theme
        self.tuning = shared_tuning.SharedEditor()
        self.tuning.draft_feedback = self.draft_changed
        if snapshot.onboard is not None:
            self.tuning.load((snapshot.onboard, snapshot.onboard_theme))
        self.profiles = [bytearray(p) for p in snapshot.profiles]
        self.initial = snapshot.initial
        self.quick_profiles = [
            bytearray(p)
            for p in (
                snapshot.quick_profiles
                or tuple(hybrid.inherited_profile() for _ in range(3))
            )
        ]
        self.quick_activation = list(snapshot.quick_activation)
        self.lighting = [
            bytearray(p) for p in (snapshot.lighting or self.default_lighting())
        ]
        self.start.setCurrentIndex(self.initial)
        self.draw()
        self.feedback.setText("Hybrid settings read and verified.")
        self.changed.emit()

    def reload(self):
        if self.host:
            self.host.open_hybrid()
            return
        if self.dirty() and not self.ask(
            "Reload Hybrid settings",
            "Discard the current Hybrid draft and read the controller again?",
        ):
            return

        def read():
            return shared_tuning.read(self.endpoint)

        self.work(read, self.loaded)

    def apply(self):
        if self.host and not self.host.hybrid_connected():
            endpoint = self.host.hybrid_target()
            if endpoint is None:
                self.feedback.setText(
                    "Connect by normal USB, then use Reconnect and review. Your draft is retained."
                )
                return

            def check_connection():
                current = shared_tuning.read(endpoint)
                if not hybrid.same_settings(
                    current, self.snapshot
                ) or not shared_tuning.same_onboard(current, self.snapshot):
                    raise ValueError(
                        "The controller's firmware or saved settings changed. Your draft is kept. "
                        "Export it before reloading to reconcile the changes. Nothing was written."
                    )
                return current

            def reconnected(current):
                self.endpoint = endpoint
                self.adopt_live_theme(current.onboard_theme)
                self.snapshot = current
                self.changed.emit()
                self.apply()

            self.work(check_connection, reconnected, read_only=True)
            return
        if not self.dirty():
            self.feedback.setText("No pending changes.")
            return
        try:
            wanted, tuning_changes = (
                self.tuning.encoded() if self.tuning.raw else (None, [])
            )
            if not tuning_changes:
                wanted = None
            profiles = tuple(
                hybrid.validate_profile(p, self.snapshot.schema) for p in self.profiles
            )
            quick = tuple(
                hybrid.validate_profile(p, max(4, self.snapshot.schema), quick=True)
                for p in self.quick_profiles
            )
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            QMessageBox.warning(self, "Invalid Hybrid profile", str(exc))
            return
        changed = [
            str(i + 1)
            for i in range(3)
            if profiles[i] != self.snapshot.profiles[i]
            or bytes(self.quick_profiles[i])
            != (
                self.snapshot.quick_profiles[i]
                if self.snapshot.quick_profiles
                else hybrid.inherited_profile()
            )
            or self.quick_activation[i] != self.snapshot.quick_activation[i]
            or (
                self.snapshot.schema >= 5
                and bytes(self.lighting[i]) != self.snapshot.lighting[i]
            )
        ]
        details = []
        if self.lighting_theme != self.snapshot.onboard_theme:
            details.append(f"Global lighting mode: {THEMES[self.lighting_theme]} · all profiles and connections")
        if tuning_changes:
            details.append(
                "SHARED TUNING: affects matching onboard / Hybrid profiles, Normal and Quick Layer."
            )
            details.extend(self.tuning.review_changes(tuning_changes).splitlines())
        if self.snapshot.schema >= 5:
            for index, raw in enumerate(self.lighting):
                if bytes(raw) != self.snapshot.lighting[index]:
                    details.append(
                        f"Profile {index + 1} lighting: colors / speed saved with this profile"
                        if shared_tuning.global_lighting(self.snapshot.identity) else
                        f"Profile {index + 1} lighting: {THEMES.get(raw[25], 'Factory teal / pink')} · colors / speed saved with this profile"
                    )
        for index in range(3):
            before, after = self.snapshot.profiles[index], profiles[index]
            for row, name in enumerate(hybrid.BUTTONS):
                if before[row * 4 : row * 4 + 4] != after[row * 4 : row * 4 + 4]:
                    details.append(
                        f"Profile {index + 1} · {name} → {assignment(after, row)}"
                    )
            for side, name in enumerate(("Left stick", "Right stick")):
                off = 120 + side * 4
                if before[off : off + 4] != after[off : off + 4]:
                    details.append(
                        f"Profile {index + 1} · {name}: {stick_description(after, side)}"
                    )
        for index in range(3):
            old = (
                self.snapshot.quick_profiles[index]
                if self.snapshot.quick_profiles
                else hybrid.inherited_profile()
            )
            if (
                bytes(self.quick_profiles[index]) != old
                or self.quick_activation[index] != self.snapshot.quick_activation[index]
            ):
                value = self.quick_activation[index]
                title = (
                    "Disabled"
                    if not value
                    else "Hold " + hybrid.BUTTONS[(value & 0x7F) - 1]
                )
                details.append(f"Profile {index + 1} Quick Layer: {title}")
                for row, name in enumerate(hybrid.BUTTONS):
                    if self.quick_profiles[index][row * 4] != 5:
                        details.append(
                            f"  {name} → {assignment(self.quick_profiles[index], row)}"
                        )
                for side, name in enumerate(("Left stick", "Right stick")):
                    if self.quick_profiles[index][120 + side * 4] != 3:
                        details.append(
                            f"  {name}: {stick_description(self.quick_profiles[index], side)}"
                        )
        review = "\n".join(details[:12])
        if len(details) > 12:
            review += f"\n…and {len(details) - 12} more changes shown in the editor."
        if not self.ask(
            "Save Hybrid settings",
            f"Save profiles {', '.join(changed) or '(unchanged)'}; start with profile {self.initial + 1}?\n\n"
            + review
            + "\n\nThe previous Hybrid settings will be backed up on this computer.",
        ):
            return

        def save():
            return shared_tuning.save(
                self.endpoint,
                self.snapshot,
                profiles,
                self.initial,
                quick,
                self.quick_activation,
                self.lighting if self.snapshot.schema >= 5 else None,
                wanted,
                lighting_theme=(self.lighting_theme
                                if self.lighting_theme != self.snapshot.onboard_theme else None),
            )

        def saved(result):
            if self.host and result.onboard is not None:
                native = self.host.editor
                if native.raw == self.snapshot.onboard and not native.has_draft():
                    native.load((result.onboard, result.onboard_theme))
            self.loaded(result)
            self.feedback.setText(
                "Hybrid settings saved and read back. Shared tuning also applies to the matching onboard profiles. Reconnect with Bluetooth Home + Y to test."
            )

        self.work(
            save,
            saved,
        )

    def export_file(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Hybrid draft", "hybrid-mappings.json", "JSON (*.json)"
        )
        if path:
            try:
                document = hybrid.export(
                    self.snapshot,
                    self.profiles,
                    self.initial,
                    self.quick_profiles,
                    self.quick_activation,
                    self.lighting if self.snapshot.schema >= 5 else None,
                )
                if self.tuning.raw is not None:
                    document["shared_onboard_tuning"] = self.tuning.export_tuning()
                if shared_tuning.global_lighting(self.snapshot.identity):
                    document["global_lighting_mode"] = self.lighting_theme
                Path(path).write_text(
                    json.dumps(
                        document,
                        indent=2,
                    )
                    + "\n"
                )
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Export failed", str(exc))

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Hybrid mappings", "", "JSON (*.json)"
        )
        if path:
            try:
                document = json.loads(Path(path).read_text())
                profiles, initial, quick, activation = hybrid.imported_layers(document)
                lights = hybrid.imported_lighting(document)
                mode = document.get("global_lighting_mode", self.lighting_theme)
                if "global_lighting_mode" in document and (
                    not shared_tuning.global_lighting(self.snapshot.identity)
                    or type(mode) is not int or mode not in (2, 3, 4, 5)
                ):
                    raise ValueError("Global lighting mode requires 0.1.1-beta.3 or later and a valid mode.")
                if lights and self.snapshot.schema < 5:
                    raise ValueError("Hybrid lighting requires alpha.8 or later.")
                for profile in profiles:
                    hybrid.validate_profile(profile, self.snapshot.schema)
                if self.snapshot.schema < 4 and (
                    any(activation)
                    or any(p != hybrid.inherited_profile() for p in quick)
                ):
                    raise ValueError("Quick Layers require Hybrid alpha.5 or later.")
                if "shared_onboard_tuning" in document:
                    self.tuning.import_tuning(document["shared_onboard_tuning"])
                self.profiles = [bytearray(p) for p in profiles]
                self.quick_profiles = [bytearray(p) for p in quick]
                self.quick_activation = list(activation)
                if lights:
                    self.lighting = [bytearray(p) for p in lights]
                self.initial = initial
                self.lighting_theme = mode
                self.start.setCurrentIndex(initial)
                self.draw()
                self.feedback.setText(
                    "Imported as a draft. Save to controller to apply."
                )
                self.changed.emit()
            except (OSError, ValueError, TypeError) as exc:
                QMessageBox.warning(self, "Import failed", str(exc))
