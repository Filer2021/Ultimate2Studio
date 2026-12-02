import json
import os
from pathlib import Path
import struct
import sys

from PySide6.QtCore import (
    QLockFile,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QFrame,
    QCheckBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from ultimate2 import config
from . import ROOT, VERSION
from . import device as devices, firmware as fw
from . import (
    catalog,
    official,
    guide,
    local_firmware,
    management,
    published_firmware,
    app_updates,
)
from .editor import Editor
from .widgets import LivePanel, button, card, label
from .widgets import ComboBox as QComboBox
from .live_input import GamepadInput

SECTIONS = {
    "Controller": "input-gaming",
    "Customize": "preferences-desktop-gaming",
    "Hybrid Settings": "input-keyboard",
    "Firmware": "system-software-update",
    "Controller Guide": "help-contents",
    "Settings": "configure",
}
CUSTOMIZE_TABS = {
    "Lighting": "RGB Lighting",
    "Buttons": "Button Mapping",
    "Sticks / triggers": "Joysticks and Triggers",
    "Motion / vibration": "Motion and Vibration",
    "Profiles / files": "Profiles",
}
BOOT_GUIDE = "Power off the controller. Hold LB and RB while connecting its USB-C data cable directly to the computer, then release both buttons."
CONFIG_URL = "https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux"


class Job(QThread):
    message = Signal(str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.fn(self.message.emit)
        except (Exception, SystemExit) as exc:
            self.error = str(exc) or type(exc).__name__


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ultimate 2 Studio")
        self.setWindowIcon(QIcon.fromTheme("input-gaming"))
        self.resize(980, 720)
        self.settings = QSettings("Ultimate2Studio", "Studio")
        self.apply_theme(self.settings.value("appearance", "System"))
        self.manager = fw.Manager()
        self.alpha_builds = [
            b for b in local_firmware.builds() if b.variant == "hybrid"
        ]
        try:
            self.studio_builds = published_firmware.builds()
        except (OSError, ValueError, TypeError):
            self.studio_builds = []
        self.editor = Editor()
        self.hybrid_editor = None
        self.endpoints = ()
        self.endpoint = None
        self.info = {}
        recommended = self.recommended_hybrid()
        self.target = recommended.key if recommended else "switch2"
        self.firmware_source = "studio" if recommended else "community"
        self.firmware_choice = self.target
        self.official_versions = official.cached_versions()
        self.editor_section = "RGB Lighting"
        self.firmware_panel = "Install / update"
        self.guide_firmware = (
            "community-switch1"
            if self.settings.value("lastInstalled", "") == "switch1"
            else "community-switch2"
        )
        if any(
            b.key == self.settings.value("lastInstalled", "") for b in (*self.alpha_builds, *self.studio_builds)
        ):
            self.guide_firmware = "hybrid-alpha"
        self.guide_connection = "2.4 GHz"
        self.firmware_identity = None
        self.versions = catalog.versions()
        self.catalog_checked = catalog.checked_at()
        self.job = None
        self.lines = []
        self.update_text = ""
        self.app_release = None
        self.app_update_status = "Checking for updates has not run yet."
        self.current = "Controller"
        self.monitor = None
        self.live_panel = None
        self.live_timer = QTimer(self)
        self.live_timer.setInterval(16)
        self.live_timer.timeout.connect(self.poll_input)
        host = QWidget()
        self.setCentralWidget(host)
        shell = QHBoxLayout(host)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(222)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(13, 24, 13, 12)
        sidebar.setSpacing(12)
        sidebar.addWidget(label("Ultimate 2 Studio", "brand"))
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        for title, icon in SECTIONS.items():
            item = QListWidgetItem(QIcon.fromTheme(icon), title)
            item.setSizeHint(QSize(175, 40))
            self.nav.addItem(item)
        sidebar.addWidget(self.nav)
        self.app_update_badge = button("Studio update available", lambda: self.go("Settings"))
        self.app_update_badge.hide()
        sidebar.addWidget(self.app_update_badge)
        sidebar.addWidget(label("Studio  " + VERSION, "muted"))
        shell.addWidget(rail)
        self.right = QVBoxLayout()
        self.right.setSpacing(0)
        shell.addLayout(self.right, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.right.addWidget(self.scroll)
        self.save_bar = QFrame()
        self.save_bar.setObjectName("saveBar")
        save_layout = QHBoxLayout(self.save_bar)
        save_layout.setContentsMargins(22, 9, 22, 9)
        self.draft_hint = label("")
        save_layout.addWidget(self.draft_hint, 1)
        save = button("Save to controller…", self.save_customization, True)
        save.setObjectName("saveConfiguration")
        self.save_configuration = save
        save_layout.addWidget(save)
        self.right.addWidget(self.save_bar)
        self.save_bar.hide()
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(4)
        self.progress.hide()
        self.right.addWidget(self.progress)
        self.status = label("Scanning USB…", "status")
        self.right.addWidget(self.status)
        self.nav.currentRowChanged.connect(self.change_page)
        self.nav.setCurrentRow(0)
        self.timer = QTimer(self)
        self.timer.setInterval(2500)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        QTimer.singleShot(0, lambda: self.poll(True))
        self.app_update_timer = QTimer(self)
        self.app_update_timer.setSingleShot(True)
        self.app_update_timer.timeout.connect(self.automatic_app_update_check)
        self.app_update_timer.start(1800)

    def apply_theme(self, name):
        scheme = {
            "System": Qt.ColorScheme.Unknown,
            "Light": Qt.ColorScheme.Light,
            "Dark": Qt.ColorScheme.Dark,
        }
        QApplication.styleHints().setColorScheme(
            scheme.get(name, Qt.ColorScheme.Unknown)
        )
        self.settings.setValue("appearance", name)

    def change_page(self, i):
        if i < 0:
            return
        self.current = list(SECTIONS)[i]
        self.render()

    def go(self, name):
        # Keep internal/deep links usable while the sidebar has one editing workspace.
        if name in CUSTOMIZE_TABS.values():
            self.editor_section = name
            name = "Customize"
        name = {
            "Overview": "Controller",
            "Diagnostics": "Controller",
            "Recovery": "Firmware",
        }.get(name, name)
        if name == self.current:
            self.render()
            return
        self.nav.setCurrentRow(list(SECTIONS).index(name))

    def busy(self, title, fn, done=None, quiet=False):
        if self.job:
            if not quiet and self.job.property("background"):
                previous = self.job
                previous.finished.connect(
                    lambda: QTimer.singleShot(0, lambda: self.busy(title, fn, done))
                )
            return
        worker = Job(fn, self)
        worker.setProperty("background", quiet)
        self.job = worker
        if not quiet:
            self.status.setText(title)
            self.progress.show()
            self.scroll.setEnabled(False)
            self.nav.setEnabled(False)
            self.save_bar.setEnabled(False)
        worker.message.connect(self.log)

        def finish():
            self.job = None
            self.progress.hide()
            self.scroll.setEnabled(True)
            self.nav.setEnabled(True)
            self.save_bar.setEnabled(True)
            if worker.error:
                self.log(worker.error)
                self.status.setText(worker.error)
                if not quiet:
                    self.render()
                    QMessageBox.warning(self, title, worker.error)
            else:
                if done:
                    done(worker.result)
                if not quiet:
                    self.status.setText(self.lines[-1] if self.lines else "Ready")
            worker.deleteLater()

        worker.finished.connect(finish)
        worker.start()

    def log(self, text):
        if text:
            self.lines.extend(text.splitlines())
            self.lines = self.lines[-300:]
            if getattr(self, "console", None):
                self.console.setPlainText("\n".join(self.lines))
                self.console.verticalScrollBar().setValue(
                    self.console.verticalScrollBar().maximum()
                )
            self.status.setText(self.lines[-1])

    def poll(self, force=False):
        if (
            self.job
            or (self.hybrid_editor and self.hybrid_editor.worker)
            or QApplication.activeModalWidget()
        ):
            return
        rows = devices.enumerate_usb()
        changed = rows != self.endpoints
        if changed:
            self.stop_input()
            self.manager.discard()
            self.info = {}
            self.firmware_identity = None
            self.endpoints = rows
            self.endpoint = devices.select_endpoint(rows)
            self.editor = Editor()
            self.render()
        self.sync_input()
        if self.endpoint and (
            changed or force or not self.has_pad() or self.current == "Controller"
        ):
            endpoint = self.endpoint

            def report(info):
                altered = self.info != info
                if (
                    self.has_pad()
                    and info.get("receiver")
                    and not info.get("controller")
                ):
                    self.editor = Editor()
                self.info = info
                if (
                    not self.firmware_identity
                    and info.get("controller")
                    and not info.get("wireless")
                ):
                    try:
                        identity = json.loads(
                            (fw.vault().parent / "last-usb-identity.json").read_text()
                        )
                        serial = (
                            (Path("/sys/bus/usb/devices") / endpoint.port / "serial")
                            .read_text()
                            .strip()
                        )
                        if serial and identity.get("serial") == serial:
                            self.firmware_identity = identity
                            altered = True
                    except (OSError, ValueError):
                        pass
                self.status.setText(self.connection_status())
                if altered or force:
                    self.render()

            def inspect(log):
                try:
                    info = devices.inspect(endpoint)
                    receivers = [e for e in rows if e.pid == 0x6013 and e.path]
                    if not info["wireless"] and len(receivers) == 1:
                        try:
                            info["receiver"] = devices.receiver_info(receivers[0])
                        except (OSError, ValueError, SystemExit):
                            pass
                    return info
                except (OSError, ValueError, SystemExit) as exc:
                    return {"error": str(exc)}

            self.busy("Reading device status", inspect, report, quiet=True)
        elif changed or force:
            self.status.setText(self.connection_status())

    def connection_status(self):
        if self.has_boot():
            return "Wired USB bootloader detected"
        if self.has_pad():
            return (
                "Connected over 2.4 GHz"
                if self.info.get("wireless")
                else "Connected by USB"
            )
        input_device = devices.input_endpoint(self.endpoints, self.endpoint)
        if input_device:
            if input_device.transport == "bluetooth":
                return "Bluetooth · " + devices.input_mode(input_device)
            if input_device.name == "Wired DInput":
                return "Wired USB · DInput · live input available"
            return (
                "DInput connected · live testing available"
                if input_device.pid == 0x6012
                else "Gamepad input available · configuration unconfirmed"
            )
        if any(e.transport == "bluetooth" for e in self.endpoints):
            return "Bluetooth connected · waiting for Linux gamepad input"
        if self.info.get("receiver"):
            return "Receiver connected · waiting for controller"
        return self.info.get("error", "Waiting for controller")

    def configuration_hint(self):
        input_device = devices.input_endpoint(self.endpoints, self.endpoint)
        if input_device and input_device.name == "Wired DInput":
            return "Wired DInput is ready for input and vibration tests. Configuration did not respond in the tested community build. Reconnect USB without holding B to edit lighting and profiles."
        if input_device and input_device.transport == "bluetooth":
            return "Bluetooth input testing is available. To edit lighting and profiles, connect normally by USB or use the 2.4 GHz receiver in XInput mode. Bluetooth slots and protocols are explained in Controller Guide."
        if any(e.pid == 0x6012 and e.input and not e.path for e in self.endpoints):
            return (
                "Live DInput testing is available. This interface exposes gamepad and rumble reports only. "
                "Stock profile, RGB and firmware queries require the configuration channel in XInput mode "
                "or a normal USB XInput connection."
            )
        return "Connect by USB, or use the 2.4 GHz receiver in XInput mode, then load settings to edit lighting and profiles. Bluetooth configuration is unavailable with this firmware."

    def has_pad(self):
        return bool(self.info.get("controller"))

    def has_boot(self):
        return sum(e.pid == 0x3208 for e in self.endpoints) == 1

    def render(self):
        self.console = None
        self.live_panel = None
        if self.hybrid_editor:
            # Keep this draft alive when the surrounding page is rebuilt.
            self.hybrid_editor.setParent(self)
            self.hybrid_editor.hide()
        content = QWidget()
        l = QVBoxLayout(content)
        l.setAlignment(Qt.AlignTop)
        l.setContentsMargins(26, 24, 26, 20)
        l.setSpacing(14)
        l.addWidget(label(self.current, "title"))
        {
            "Controller": self.overview,
            "Customize": self.customize,
            "Hybrid Settings": self.hybrid_settings,
            "Firmware": self.firmware,
            "Controller Guide": self.controller_guide,
            "Settings": self.preferences,
        }[self.current](l)
        old = self.scroll.takeWidget()
        self.scroll.setWidget(content)
        self.update_draft()
        self.sync_input()
        if old:
            old.deleteLater()

    def facts(self, l, title, items):
        box = card(l, title)
        form = QGridLayout()
        form.setColumnStretch(1, 1)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(8)
        box.addLayout(form)
        for row, (k, v) in enumerate(items):
            key = label(k, "muted")
            key.setWordWrap(False)
            form.addWidget(key, row, 0, Qt.AlignTop)
            form.addWidget(label(str(v)), row, 1)
        return box

    def recommended_hybrid(self):
        return next((b for b in self.studio_builds if b.tested and b.compatible and not b.issue), None)

    def overview(self, l):
        connection = self.connection_status()
        pad = self.info.get("controller")
        slot = self.info.get("slot")
        profile = (
            f"Profile {slot + 1}"
            if slot in (0, 1, 2)
            else "Default"
            if slot == 3
            else "Unavailable"
        )
        mode = self.editor.doc["gamepad_mode"] if self.editor.doc else None
        input_device = devices.input_endpoint(self.endpoints, self.endpoint)
        protocol = (
            devices.input_mode(input_device)
            if input_device
            else devices.MODES.get(mode, "Unavailable")
        )
        note = self.info.get("error")
        box = self.facts(
            l,
            "Device status",
            [
                ("Connection", connection),
                (
                    "Controller firmware",
                    devices.version(pad)
                    if pad
                    else "Not reported in this mode"
                    if input_device
                    else "Unavailable",
                ),
                ("Receiver firmware", devices.version(self.info.get("receiver"))),
                (
                    "Battery",
                    f"{pad['battery']}%" if pad and "battery" in pad else "Unavailable",
                ),
                ("Onboard profile", profile),
                ("Input protocol", protocol),
            ],
        )
        if note:
            box.addWidget(label(note))
        actions = QHBoxLayout()
        box.addLayout(actions)
        actions.addWidget(button("Refresh status", lambda: self.poll(True)))
        cfg = button(
            "Customize lighting & profiles",
            lambda: self.go("Customize") if self.editor.raw else self.read_config(),
            True,
        )
        cfg.setEnabled(self.has_pad())
        actions.addWidget(cfg)
        if not self.has_pad():
            box.addWidget(label(self.configuration_hint()))
        self.add_live(l)
        self.motor_controls(l)
        details = card(l, "Connection details")
        toggle = QToolButton()
        toggle.setText("Show USB interfaces and activity log")
        toggle.setCheckable(True)
        toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        toggle.setArrowType(Qt.RightArrow)
        details.addWidget(toggle)
        extra = QWidget()
        extra_layout = QVBoxLayout(extra)
        extra_layout.setContentsMargins(0, 0, 0, 0)
        self.facts(
            extra_layout,
            "Detected connections",
            [
                (
                    "Bluetooth" if e.transport == "bluetooth" else f"USB {e.port}",
                    f"{e.vid:04x}:{e.pid:04x} · {e.name or devices.USB_NAMES.get(e.pid, 'Gamepad')}",
                )
                for e in self.endpoints
            ]
            or [("USB / Bluetooth", "No controller detected")],
        )
        self.add_console(extra_layout)
        details.addWidget(extra)
        extra.hide()
        toggle.toggled.connect(
            lambda on: (
                extra.setVisible(on),
                toggle.setArrowType(Qt.DownArrow if on else Qt.RightArrow),
            )
        )

    def customize(self, l):
        from .shared_tuning import NOTICE
        l.addWidget(label(NOTICE, "muted"))
        self.editor.controls(self, l)
        tabs = QTabBar()
        tabs.setObjectName("customizeTabs")
        tabs.setExpanding(False)
        for title in CUSTOMIZE_TABS:
            tabs.addTab(title)
        tabs.setCurrentIndex(list(CUSTOMIZE_TABS.values()).index(self.editor_section))
        tabs.currentChanged.connect(self.change_editor_tab)
        l.addWidget(tabs)
        self.editor.draw(self, self.editor_section, l)

    def hybrid_target(self):
        endpoint = self.endpoint
        if (
            endpoint
            and not self.info.get("wireless")
            and endpoint.pid in (0x310B, 0x6012)
            and management.path_for(endpoint)
        ):
            return endpoint
        return None

    def hybrid_connected(self):
        return bool(
            self.hybrid_editor and self.hybrid_target() == self.hybrid_editor.endpoint
        )

    def hybrid_settings(self, layout):
        target = self.hybrid_target()
        state = (
            "Loaded settings: Bluetooth Hybrid · three profiles for Home + Y. Configure over USB; use them over Bluetooth."
            if self.hybrid_editor and target
            else "Normal USB is ready for Hybrid settings."
            if target
            else "Connect normally by USB to read or save Hybrid settings. Bluetooth and the receiver provide input testing; they do not provide Hybrid configuration."
        )
        if self.hybrid_editor and not self.hybrid_connected():
            state += " Your draft is retained. Reconnect and review checks the saved settings before offering to save your draft."
        layout.addWidget(label(state))
        if self.hybrid_editor:
            layout.addWidget(self.hybrid_editor, 1)
            self.hybrid_editor.show()
        else:
            box = card(layout, "Bluetooth Hybrid profiles")
            load = button("Load Hybrid settings", self.open_hybrid, True)
            load.setEnabled(target is not None)
            box.addWidget(load)
            box.addWidget(
                label(
                    "Requires Studio Hybrid firmware. Loading only reads the controller and never changes firmware or mappings."
                )
            )

    def open_hybrid(self):
        if self.hybrid_editor and self.hybrid_editor.worker:
            return
        endpoint = self.hybrid_target()
        if endpoint is None:
            self.log("Connect normally by direct USB to load Hybrid settings.")
            return
        if (
            self.hybrid_editor
            and self.hybrid_editor.dirty()
            and not self.confirm(
                "Reload Hybrid settings",
                "Discard the current Hybrid draft and read the controller again?",
            )
        ):
            return

        def read(log):
            from .shared_tuning import read
            return read(endpoint)

        def loaded(snapshot):
            from .hybrid_page import HybridPage

            previous = self.hybrid_editor
            self.hybrid_editor = HybridPage(self, endpoint, snapshot)
            self.hybrid_editor.changed.connect(self.update_draft)
            self.go("Hybrid Settings")
            if previous:
                previous.deleteLater()

        self.busy("Reading Hybrid mappings…", read, loaded)

    def change_editor_tab(self, index):
        self.editor_section = list(CUSTOMIZE_TABS.values())[index]
        self.render()
        self.scroll.widget().findChild(QTabBar, "customizeTabs").setFocus()

    def save_customization(self):
        if self.current == "Hybrid Settings":
            if self.hybrid_editor:
                self.hybrid_editor.apply()
            return
        theme = (
            self.editor.wanted_theme
            if (self.editor_section == "RGB Lighting" and not self.editor.deleted_slots)
            or self.editor.wanted_theme != self.editor.theme
            else None
        )
        self.review(theme=theme)

    def update_draft(self):
        if self.current == "Hybrid Settings":
            page = self.hybrid_editor
            connected = self.hybrid_connected()
            target = self.hybrid_target()
            self.save_bar.setVisible(page is not None)
            self.save_configuration.setText(
                "Save to controller…" if connected else "Reconnect and review…"
            )
            self.save_configuration.setEnabled(
                bool(
                    page
                    and not page.worker
                    and target is not None
                    and page.dirty()
                )
            )
            self.draft_hint.setText(
                (
                    "Unsaved Hybrid changes" if connected
                    else "Draft kept · reconnect USB to review and save" if target is None
                    else "Draft kept · verify the new USB connection before saving"
                )
                if page and page.dirty()
                else "No pending Hybrid changes"
            )
            return
        self.save_configuration.setText("Save to controller…")
        visible = self.current == "Customize" and self.editor.raw is not None
        self.save_bar.setVisible(visible)
        self.save_configuration.setEnabled(self.has_pad() and self.editor.has_draft())
        self.draft_hint.setText(
            "Unsaved changes" if self.editor.has_draft() else "No pending changes"
        )

    def read_config(self):
        if self.editor.has_draft():
            if not self.confirm(
                "Reload configuration",
                "Discard the current draft and read the controller again?",
            ):
                return
        e = self.endpoint

        def loaded(data):
            first_load = self.editor.raw is None
            self.editor.load(data)
            if first_load and self.editor.doc["cur_slot"] in (0, 1, 2):
                self.editor.slot = self.editor.doc["cur_slot"]
            self.log("Read the controller’s three profile slots.")
            if self.current == "Controller":
                self.go("Customize")
            else:
                self.render()

        self.busy(
            "Reading onboard profiles…", lambda log: devices.read_record(e), loaded
        )

    def confirm(self, title, body):
        return (
            QMessageBox.question(
                self,
                title,
                body,
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            == QMessageBox.Yes
        )

    def review(self, theme=None):
        try:
            wanted, changes = self.editor.encoded()
        except (ValueError, TypeError, KeyError, OverflowError, struct.error) as exc:
            QMessageBox.warning(self, "Invalid profile", str(exc))
            return
        if not changes:
            if theme is not None:
                self.change_theme(theme)
            else:
                self.status.setText("No pending profile changes.")
            return
        details = self.editor.review_changes(changes)
        if self.confirm(
            "Save controller settings",
            "Save all pending profile changes to the connected controller?"
            + (
                f" Apply {devices.THEMES[theme].title()} lighting after saving."
                if theme is not None
                else ""
            )
            + f"\n\n{details}",
        ):
            e, raw = self.endpoint, self.editor.raw

            previous_theme = self.editor.theme

            def save(log):
                result = devices.write_record(e, raw, wanted)
                actual_theme = previous_theme
                warning = ""
                if theme is not None:
                    try:
                        devices.set_theme(e, theme)
                        actual_theme = theme
                    except (OSError, ValueError, SystemExit) as exc:
                        warning = f"Profile changes were saved and verified. The lighting mode could not be confirmed · {exc}"
                return result, actual_theme, warning

            def saved(result):
                record, actual_theme, warning = result
                self.editor.load((record, actual_theme))
                page = self.hybrid_editor
                if page and page.snapshot.onboard == raw and not page.tuning.has_draft():
                    from dataclasses import replace
                    page.adopt_live_theme(actual_theme)
                    page.snapshot = replace(page.snapshot, onboard=record, onboard_theme=actual_theme)
                    page.tuning.load((record, actual_theme))
                    page.draw_tuning()
                self.log(
                    warning
                    or (
                        "Lighting colors saved and animation applied."
                        if theme is not None
                        else "Profile changes saved and verified."
                    )
                )
                self.render()
                if warning:
                    QMessageBox.warning(self, "Lighting animation", warning)

            self.busy("Saving controller settings…", save, saved)

    def export_config(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export stock configuration",
            "ultimate2-profile.u2cfg",
            "Controller record (*.u2cfg)",
        )
        if path:
            try:
                fw.boot.atomic_write_bytes(Path(path), self.editor.raw)
                self.status.setText(f"Exported configuration to {path}")
            except OSError as exc:
                QMessageBox.warning(self, "Export failed", str(exc))

    def import_config(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import stock configuration", "", "Controller record (*.u2cfg)"
        )
        if path:
            try:
                data = Path(path).read_bytes()
                if len(data) != config.CFG_SIZE:
                    raise ValueError(
                        "Expected a 1592-byte Ultimate 2 Wireless configuration record."
                    )
                draft = config.decode(data)
                if draft["gamepad_mode"] != self.editor.doc["gamepad_mode"]:
                    raise ValueError(
                        "The imported record belongs to a different configuration mode."
                    )
                self.editor.doc["slots"] = draft["slots"]
                self.render()
                self.status.setText(
                    "Imported three profiles into the draft. Review changes to apply."
                )
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Import failed", str(exc))

    def change_theme(self, theme):
        if theme and self.confirm(
            "Write lighting theme",
            "Apply this lighting theme to the connected controller?",
        ):

            def done(_):
                self.editor.theme = theme
                self.editor.wanted_theme = theme
                self.log("Lighting theme applied and verified.")
                self.render()

            self.busy(
                "Applying theme…",
                lambda log: devices.set_theme(self.endpoint, theme),
                done,
            )

    def controller_guide(self, l):
        box = card(l, "Choose the firmware guide")
        choice = QComboBox()
        choice.setObjectName("guideFirmware")
        for key, name in guide.EDITIONS.items():
            choice.addItem(name, key)
        choice.setCurrentIndex(choice.findData(self.guide_firmware))
        box.addWidget(choice)
        box.addWidget(
            label(
                "Use this guide for Studio Hybrid builds. Compatibility and testing status are specific to each build."
                if self.guide_firmware == "hybrid-alpha"
                else "Community shortcuts are documented for the tested revision 981188b704. A reported version of v1.10 alone cannot identify the installed build.",
                "muted",
            )
        )

        def edition(_):
            self.guide_firmware = choice.currentData()
            self.render()

        choice.currentIndexChanged.connect(edition)
        tabs = QTabBar()
        tabs.setObjectName("guideConnection")
        for title in guide.CONNECTIONS:
            tabs.addTab(title)
        tabs.setCurrentIndex(guide.CONNECTIONS.index(self.guide_connection))

        def connection(index):
            self.guide_connection = guide.CONNECTIONS[index]
            self.render()

        tabs.currentChanged.connect(connection)
        l.addWidget(tabs)
        guide.draw(l, self.guide_firmware, self.guide_connection)
        box = card(l, "Original documentation")
        box.addWidget(
            button(
                "Open community README for this guide",
                lambda: self.open_url(guide.COMMUNITY_URL),
            )
        )
        box.addWidget(
            button(
                "Open official controller manual",
                lambda: self.open_url(guide.MANUAL_URL),
            )
        )

    def firmware(self, l):
        box = card(l)
        box.addWidget(
            label(
                "Change firmware only when you want an update or need to restore a backup. Lighting and button settings are in Customize."
            )
        )
        tabs = QTabBar()
        tabs.setObjectName("firmwareTabs")
        tabs.addTab("Install / update")
        tabs.addTab("Backups / restore")
        tabs.setCurrentIndex(0 if self.firmware_panel == "Install / update" else 1)

        def switch(index):
            self.manager.discard()
            self.firmware_panel = (
                "Install / update" if index == 0 else "Backups & restore"
            )
            self.render()

        tabs.currentChanged.connect(switch)
        l.addWidget(tabs)
        if self.firmware_panel == "Install / update":
            self.firmware_install(l)
        else:
            self.recovery(l)

    def firmware_install(self, l):
        last = self.settings.value("lastInstalled", "")
        if last in fw.NAMES:
            result = card(l, "Last successful installation")
            result.addWidget(
                label(
                    f"{fw.NAMES[last]} · programming and full flash readback completed."
                )
            )
            result.addWidget(
                label(
                    "After installation, unplug USB and power-cycle the controller to test it."
                )
            )
            detail = self.settings.value("lastInstallationDetails", "")
            if detail:
                result.addWidget(label(detail, "muted"))
        box = card(l, "Connected controller")
        box.addWidget(
            label("Reported firmware · " + devices.version(self.info.get("controller")))
        )
        if self.firmware_identity:
            identified = self.firmware_identity
            revision = next(
                (v for v in self.versions if v.key == identified.get("key")), None
            )
            name = (
                f"Community · ClosetPie107 · {revision.label}"
                if revision
                else identified["name"]
            )
            from datetime import datetime
            from zoneinfo import ZoneInfo

            stamp = (
                datetime.fromisoformat(identified["verified_at"])
                .astimezone(ZoneInfo("Europe/Kyiv"))
                .strftime("%Y-%m-%d %H:%M %Z")
            )
            box.addWidget(label("Last USB hash-verified build · " + name))
            box.addWidget(
                label(
                    f"Verified {stamp}\nApplication SHA-256 {identified['sha256']}",
                    "muted",
                )
            )

        else:
            box.addWidget(
                label(
                    "Verify the installed application over USB to identify stock or community firmware. The reported version alone can be shared by both."
                )
            )
        verify = button("Verify installed build over USB", self.verify_installed)
        verify.setEnabled(self.has_pad() and not self.info.get("wireless"))
        box.addWidget(verify)

        box = card(l, "1 · Choose controller firmware")
        recommended = self.recommended_hybrid()
        if recommended:
            platforms = " and ".join(recommended.tested_platforms or ("Linux",))
            box.addWidget(label(f"Recommended: Studio Hybrid {recommended.version} · tested on {platforms}.", "section"))
            if recommended.compatibility_note:
                box.addWidget(label(recommended.compatibility_note))
            box.addWidget(label("Adds Bluetooth gamepad + keyboard/mouse, Quick Layers and per-profile RGB while keeping the existing USB and receiver modes. Choose another source below if you prefer stock or community firmware.", "muted"))
        sources = QComboBox()
        for name, key in (
            ("Community · ClosetPie107", "community"),
            ("Official · 8BitDo", "official"),
            ("Studio Hybrid · GitHub", "studio"),
            *(((("Developer builds · local", "alpha"),)) if self.alpha_builds else ()),
            *(
                ((("Selected backup", "backups"),))
                if self.firmware_source == "backups"
                else ()
            ),
        ):
            sources.addItem(name, key)
        sources.setCurrentIndex(sources.findData(self.firmware_source))
        box.addWidget(sources)

        def source_changed(_):
            self.manager.discard()
            self.firmware_source = sources.currentData()
            self.firmware_choice = ""
            self.render()
            if self.firmware_source == "studio":
                QTimer.singleShot(0, self.refresh_studio)

        sources.currentIndexChanged.connect(source_changed)
        combo = QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(25)
        combo.setMaxVisibleItems(14)
        box.addWidget(combo)
        choices = {}
        selected = None
        if self.firmware_source == "community":
            for version in self.versions:
                combo.addItem(version.label, version.key)
                if version.compatible:
                    choices[version.key] = version.key
                else:
                    combo.model().item(combo.count() - 1).setEnabled(False)
            selected = next(
                (v for v in self.versions if v.key == self.firmware_choice), None
            )
        elif self.firmware_source == "official":
            for version in self.official_versions:
                choice = "official-" + version.version
                combo.addItem(version.label, choice)
                if version.supported:
                    choices[choice] = "stock"
                else:
                    combo.model().item(combo.count() - 1).setEnabled(False)
            box.addWidget(
                label(
                    "Official controller downloads come directly from 8BitDo. Studio currently validates installation of v1.10. Other versions need their own memory-layout and recovery checks."
                )
            )
            box.addWidget(button("Refresh official versions", self.refresh_official))
            box.addWidget(
                button(
                    "Open 8BitDo web updater",
                    lambda: self.open_url(official.WEB_UPDATER),
                )
            )
        elif self.firmware_source == "studio":
            for index, build in enumerate(self.studio_builds):
                combo.addItem(
                    build.label + (" · Most recent" if index == 0 else ""), build.key
                )
                if build.compatible:
                    choices[build.key] = build.key
                else:
                    combo.model().item(combo.count() - 1).setEnabled(False)
            box.addWidget(
                label(
                    "Studio Hybrid adds Bluetooth gamepad + keyboard/mouse. The tested beta is the default recommendation; newer previews remain optional and show their testing status. Configure Hybrid mappings over direct USB. Refreshing checks GitHub without installing firmware."
                )
            )
            box.addWidget(
                button("Refresh Studio firmware from GitHub", self.refresh_studio)
            )
        elif self.firmware_source == "alpha":
            for build in self.alpha_builds:
                combo.addItem(build.label, build.key)
                choices[build.key] = build.key
            box.addWidget(
                label(
                    "Studio Hybrid preview builds: Bluetooth Home + Y provides gamepad + keyboard/mouse. Native and Xbox-compatible Bluetooth, normal USB and receiver modes are retained. Configure Hybrid settings over direct USB. Check each build's validation notes before installation."
                )
            )
            box.addWidget(
                label(
                    "Offline tests passed; this build has not yet been tested on hardware. Installation still requires a fresh verified full backup, read-only preflight and a separate confirmation. USB/receiver Hybrid and gyro-to-mouse are not included."
                )
            )
            box.addWidget(button("Reload local builds", self.reload_alpha))
        elif self.firmware_source == "backups":
            for folder in sorted(fw.vault().glob("*/manifest.json"), reverse=True):
                try:
                    manifest = json.loads(folder.read_text())
                    key = manifest["source"]
                    combo.addItem(
                        f"{fw.NAMES.get(key, 'Unknown build')} · {folder.parent.name}",
                        str(folder.parent),
                    )
                    if key in fw.NAMES:
                        choices[str(folder.parent)] = key
                    else:
                        combo.model().item(combo.count() - 1).setEnabled(False)
                except (OSError, ValueError, KeyError):
                    continue
            box.addWidget(
                label(
                    "Restore the application saved in a private archive. Backup integrity and exact target identity are checked before programming."
                )
            )
        if combo.count():
            if self.firmware_choice not in choices:
                self.firmware_choice = next(iter(choices), "")
            self.target = choices.get(self.firmware_choice, "")
            combo.setCurrentIndex(combo.findData(self.firmware_choice))
        else:
            self.target = ""
        combo.setVisible(bool(combo.count()))
        if self.firmware_source == "studio":
            candidate = next((b for b in self.studio_builds if b.key == self.firmware_choice), None)
            if candidate and candidate != recommended and candidate.compatibility_note:
                box.addWidget(label(candidate.compatibility_note))
        if self.firmware_source == "official":
            candidate = next(
                (
                    v
                    for v in self.official_versions
                    if "official-" + v.version == self.firmware_choice
                ),
                None,
            )
            if candidate:
                box.addWidget(label(candidate.description))
                if candidate.supported:
                    box.addWidget(
                        button(
                            "Download and verify official v1.10",
                            lambda: self.download_official(candidate),
                        )
                    )
        if self.firmware_source == "community":
            selected = next(
                (v for v in self.versions if v.key == self.firmware_choice), None
            )
            if selected:
                box.addWidget(label(selected.title))
                box.addWidget(
                    label(
                        f"Ultimate 2 Wireless controller · requires stock base v1.10\n"
                        f"Revision {selected.commit}\nTarget SHA-256 {selected.image_hash}",
                        "muted",
                    )
                )
                box.addWidget(
                    button(
                        "View revision and changelog",
                        lambda: self.open_url(selected.url),
                    )
                )
            box.addWidget(
                label(
                    "Community controller patches are listed newest first. Installation requires backup and compatibility validation."
                )
            )

            box.addWidget(
                label(
                    "History refreshed · " + self.catalog_checked
                    if self.catalog_checked
                    else "Using local Git history. Refresh to check GitHub for new controller patches.",
                    "muted",
                )
            )

        def select(_):
            self.manager.discard()
            self.firmware_choice = combo.currentData()
            self.target = choices.get(self.firmware_choice, "")
            self.render()

        combo.currentIndexChanged.connect(select)
        box = card(l, "2 · Connect the controller in update mode")
        box.addWidget(label(BOOT_GUIDE))
        ready = self.has_boot() and self.target in fw.NAMES
        box.addWidget(
            label(
                "Bootloader detected · identification required"
                if ready
                else "Waiting for one wired USB bootloader (2dc8:3208).",
                "muted",
            )
        )
        row = QHBoxLayout()
        box.addLayout(row)
        prepare = button("Back up and validate", self.prepare, True)
        prepare.setEnabled(ready)
        row.addWidget(prepare)
        plan = self.manager.plan
        install = button(
            "Restore stock…" if self.target == "stock" else "Install firmware…",
            self.install,
        )
        install.setEnabled(bool(plan and plan.sectors and ready))
        row.addWidget(install)
        if plan:
            box.addWidget(
                label(
                    f"{fw.NAMES[plan.source]} → {fw.NAMES[plan.key]}\n{len(plan.sectors)} changed sectors · SHA-256 {fw.boot.sha256(plan.target)}"
                )
            )
        box.addWidget(
            label(
                "Back up and validate only reads the controller. Installation starts after a separate confirmation. Keep USB connected until verification completes."
            )
        )
        self.history(l)
        box = card(l, "Community updates")
        row = QHBoxLayout()
        box.addLayout(row)
        row.addWidget(button("Refresh firmware versions", self.updates))
        row.addWidget(
            button(
                "Browse firmware commits",
                lambda: self.open_url(fw.REPO_URL + "/commits/main/"),
            )
        )
        if self.update_text:
            box.addWidget(label(self.update_text))
        if self.lines:
            self.add_console(l)

    def refresh_studio(self):
        def done(entries):
            self.studio_builds = entries
            self.manager.discard()
            self.render()
            self.log(f"Studio GitHub catalog verified · {len(entries)} versions")

        self.busy(
            "Checking Studio firmware on GitHub…", published_firmware.refresh, done
        )

    def reload_alpha(self):
        self.alpha_builds = [
            b for b in local_firmware.builds() if b.variant == "hybrid"
        ]
        self.manager.discard()
        self.render()

    def history(self, l):
        box = card(l, "Known-good firmware")
        key = self.settings.value("knownGood", "")
        box.addWidget(
            label(
                f"Recorded build · {fw.NAMES[key]}"
                if key in fw.NAMES
                else "Record a build here after it passes your controller tests."
            )
        )
        last = self.settings.value("lastInstalled", "")
        if last in fw.NAMES and self.has_pad():

            def mark():
                if self.confirm(
                    "Record tested firmware",
                    f"Have you tested {fw.NAMES[last]} on the controller and confirmed it works?",
                ):
                    self.settings.setValue("knownGood", last)
                    self.render()

            box.addWidget(button(f"Mark {fw.NAMES[last]} as tested…", mark))
        if key in fw.NAMES and key != self.target and not key.startswith("studio-"):

            def choose():
                self.manager.discard()
                self.target = key
                self.firmware_source = "official" if key == "stock" else "community"
                self.firmware_choice = "official-1.10" if key == "stock" else key
                self.render()

            box.addWidget(button("Select recorded build", choose))

    def updates(self):
        def check(log):
            stamp = catalog.fetch()
            entries = catalog.versions()
            report = f"{len(entries)} community revisions checked · {sum(v.compatible for v in entries)} compatible with Studio’s reviewed installation layout"
            return entries, stamp, report

        def done(result):
            self.versions, self.catalog_checked, self.update_text = result
            self.log(self.update_text)
            self.render()

        self.busy("Refreshing firmware history from GitHub…", check, done)

    def verify_installed(self):
        endpoint = self.endpoint

        def done(result):
            self.firmware_identity = result
            fw.boot.atomic_write_bytes(
                fw.vault().parent / "last-usb-identity.json",
                json.dumps(result, indent=2).encode(),
            )
            self.log("Installed build verified · " + result["name"])
            self.render()

        self.busy(
            "Reading installed application…",
            lambda log: devices.application_identity(endpoint, log),
            done,
        )

    def refresh_official(self):
        def done(entries):
            self.official_versions = entries
            self.render()
            self.log(f"Official catalog refreshed · {len(entries)} controller versions")

        self.busy(
            "Checking 8BitDo controller firmware…", lambda log: official.refresh(), done
        )

    def download_official(self, entry):
        def done(path):
            self.log("Official v1.10 SHA-256 verified · " + str(path))

        self.busy(
            "Downloading official controller firmware…",
            lambda log: official.download(entry),
            done,
        )

    def prepare(self):
        key = self.target

        def done(plan):
            self.log(
                "No firmware changes required."
                if not plan.sectors
                else "Validation complete. Review installation when ready."
            )
            self.render()

        source_archive = (
            Path(self.firmware_choice) if self.firmware_source == "backups" else None
        )

        def prepare(log):
            if source_archive:
                fw.verify_backup(source_archive)
                log("Selected backup verified · " + str(source_archive))
            return self.manager.prepare(key, log)

        self.busy("Reading controller and validating backups…", prepare, done)

    def install(self):
        p = self.manager.plan
        if not p or not p.sectors:
            return
        body = (
            f"Program the wired Ultimate 2 Wireless controller with {fw.NAMES[p.key]}?\n\n"
            f"Current build · {fw.NAMES[p.source]}\nChanged sectors · {len(p.sectors)}\n"
            f"Target SHA-256 · {fw.boot.sha256(p.target)}\nBackup · {p.folder}\n\n"
            "Keep the USB cable connected until full readback finishes."
        )
        if any(
            build.key == p.key for build in (*self.alpha_builds, *self.studio_builds)
        ):
            body += "\n\nThis is experimental Hybrid firmware. Check the selected build's testing status. Offline tests do not guarantee a successful boot or recovery. It replaces Switch Bluetooth on Home + Y. Retain the verified backup and test normal USB before pairing Hybrid."
        if self.confirm("Confirm physical firmware write", body):

            def done(key):
                self.firmware_identity = None
                try:
                    (fw.vault().parent / "last-usb-identity.json").unlink(
                        missing_ok=True
                    )
                except OSError:
                    pass
                self.settings.setValue("lastInstalled", key)
                self.settings.setValue(
                    "lastInstallationDetails",
                    f"Verified SHA-256 {fw.boot.sha256(p.target)}\nBackup {p.folder}",
                )
                self.settings.sync()
                self.render()
                QMessageBox.information(
                    self,
                    "Firmware installation complete",
                    f"{fw.NAMES[key]} was installed and the complete flash readback passed.\n\n"
                    "Unplug USB, power-cycle the controller, then reconnect normally to test it."
                    + (
                        "\n\nWhen upgrading to Hybrid alpha.6 from an earlier alpha: remove only the old 8BitDo Hybrid pairing from this PC, then pair it again with Home + Y. The report layout changed; reconnecting alone can retain the old layout and show false button presses. Leave native and Xbox pairings untouched."
                        if any(
                            b.key == key and b.version == "0.1.0-alpha.6"
                            for b in (*self.alpha_builds, *self.studio_builds)
                        )
                        else ""
                    ),
                )

            self.busy(
                "Writing controller firmware…",
                lambda log: self.manager.install(p, log),
                done,
            )

    def recovery(self, l):
        box = card(l, "Restore stock firmware")
        box.addWidget(
            label(
                "Studio restores the verified v1.10 application through the wired bootloader. It preserves pairing records and factory regions. A full dump is kept for investigation."
            )
        )
        box.addWidget(label(BOOT_GUIDE))

        def restore():
            self.manager.discard()
            self.target = "stock"
            self.firmware_source = "official"
            self.firmware_choice = "official-1.10"
            self.firmware_panel = "Install / update"
            self.go("Firmware")

        box.addWidget(button("Prepare stock restoration", restore, True))
        box = card(l, "Local backup archive")
        try:
            root = fw.vault()
            folders = sorted(
                (
                    p.parent
                    for p in root.glob("*/manifest.json")
                    if not p.parent.name.startswith(".")
                ),
                reverse=True,
            )
            box.addWidget(label(str(root), "muted"))
            if folders:
                choices = QComboBox()
                for p in folders:
                    choices.addItem(p.name, p)
                box.addWidget(choices)

                def verify():
                    path = choices.currentData()
                    self.busy(
                        "Verifying backup…",
                        lambda log: fw.verify_backup(path),
                        lambda _: self.log(
                            f"Verified full flash, application and stock restoration image · {path.name}"
                        ),
                    )

                box.addWidget(button("Verify selected backup", verify))

                def restore_backup():
                    path = choices.currentData()
                    manifest = json.loads((path / "manifest.json").read_text())
                    if manifest.get("source") not in fw.NAMES:
                        QMessageBox.warning(
                            self,
                            "Unknown backup firmware",
                            "This archive uses an unrecognized firmware build. Its installation is unavailable.",
                        )
                        return
                    self.manager.discard()
                    self.firmware_source = "backups"
                    self.firmware_choice = str(path)
                    self.firmware_panel = "Install / update"
                    self.go("Firmware")

                box.addWidget(
                    button("Choose this backup for restoration", restore_backup)
                )
            else:
                box.addWidget(
                    label(
                        "No backups yet. Back up and validate in Firmware to create the first archive."
                    )
                )
        except ValueError as exc:
            box.addWidget(label(str(exc)))
        box = card(l, "Recovery limits")
        box.addWidget(
            label(
                "An application freeze may clear after a power cycle. A damaged application needs a functioning bootloader. Studio accepts recognized images. Interrupted writes can require separate recovery. Bootloader, secondary MCU, receiver and physical faults need independent diagnosis. SWire pads and electrical recovery remain unverified on this unit."
            )
        )

    def motor_controls(self, l):
        box = card(l, "Vibration motors")
        endpoint = devices.input_endpoint(self.endpoints, self.endpoint)
        supported = devices.rumble_supported(endpoint)
        box.addWidget(
            label(
                "Each test runs a short pulse and stops automatically."
                if supported
                else "Vibration testing is unavailable through the current Linux gamepad interface."
            )
        )
        row = QHBoxLayout()
        box.addLayout(row)
        for title, motor in (
            ("Left motor", "left"),
            ("Right motor", "right"),
            ("Both motors", "both"),
        ):
            test = button(title, lambda m=motor: self.test_motor(m))
            test.setEnabled(supported)
            row.addWidget(test)

    def test_motor(self, motor):
        endpoint = devices.input_endpoint(self.endpoints, self.endpoint)

        def done(_):
            self.log(
                motor.title() + " motor test completed. Confirm the physical vibration."
            )

        self.busy(
            "Testing vibration…", lambda log: devices.test_rumble(endpoint, motor), done
        )

    def add_console(self, l):
        box = card(l, "Activity log")
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setPlaceholderText("Device and firmware operations appear here.")
        self.console.setMaximumHeight(150)
        self.console.setPlainText("\n".join(self.lines))
        box.addWidget(self.console)

    def add_live(self, layout, interactive=False):
        self.live_panel = LivePanel(interactive)
        layout.addWidget(self.live_panel)
        return self.live_panel.drawing

    def sync_input(self):
        endpoint = devices.input_endpoint(self.endpoints, self.endpoint)
        if self.live_panel is None or endpoint is None:
            self.stop_input()
            if self.live_panel is not None:
                self.live_panel.show_state(None)
            return
        if self.monitor is None:
            try:
                self.monitor = GamepadInput(endpoint.input)
            except OSError as exc:
                self.live_panel.show_state(
                    None, f"Gamepad input unavailable · {exc.strerror}"
                )
                return
            self.live_timer.start()
        self.live_panel.show_state(self.monitor)

    def poll_input(self):
        if self.monitor is None or self.live_panel is None:
            return
        try:
            self.monitor.poll()
            self.live_panel.show_state(self.monitor)
        except OSError:
            self.stop_input()
            self.live_panel.show_state(
                None, "Controller disconnected · waiting for input…"
            )

    def stop_input(self):
        self.live_timer.stop()
        if self.monitor is not None:
            self.monitor.close()
            self.monitor = None

    def preferences(self, l):
        box = card(l, "Studio updates")
        box.addWidget(label(f"Installed app: {VERSION}. Controller firmware is updated separately in Firmware.", "muted"))
        box.addWidget(label(self.app_update_status))
        automatic = QCheckBox("Check for app updates when Studio starts")
        automatic.setChecked(self.settings.value("automaticAppUpdates", True, type=bool))
        automatic.toggled.connect(lambda value: self.settings.setValue("automaticAppUpdates", value))
        box.addWidget(automatic)
        row = QHBoxLayout()
        box.addLayout(row)
        row.addWidget(button("Check for updates", self.check_app_updates))
        newer = self.app_release and app_updates.version(self.app_release.version) > app_updates.version(VERSION)
        if newer or not app_updates.managed(ROOT):
            update = button("Update and restart" if newer else "Enable one-button updates", self.install_app_update, True)
            update.setEnabled(self.app_release is not None)
            row.addWidget(update)
        if (app_updates.home() / "previous").is_symlink():
            row.addWidget(button("Use previous app version", self.rollback_app))
        box.addWidget(label(
            "App updates are downloaded from this project's GitHub releases and verified before switching versions. "
            "Your controller backups, mappings and settings are preserved. "
            + ("The previous app version is retained for rollback." if app_updates.managed(ROOT)
               else "Enable updates installs a managed app copy; this source checkout is retained."), "muted"))
        box = card(l, "Appearance")
        theme = QComboBox()
        theme.addItems(["System", "Light", "Dark"])
        theme.setCurrentText(self.settings.value("appearance", "System"))
        theme.currentTextChanged.connect(self.apply_theme)
        box.addWidget(theme)
        box = card(l, "About Studio")
        box.addWidget(label(f"Ultimate 2 Studio {VERSION} · Linux / Qt 6"))
        box.addWidget(
            label(
                "Configure your Ultimate 2 Wireless with stock or ClosetPie107 community firmware. Studio runs only when you open it; the controller keeps its saved settings."
            )
        )
        box.addWidget(
            button("Configurator source and license", lambda: self.open_url(CONFIG_URL))
        )
        box.addWidget(
            button(
                "Controller firmware source and license",
                lambda: self.open_url(fw.REPO_URL),
            )
        )

    def open_url(self, url):
        QDesktopServices.openUrl(QUrl(url))

    def automatic_app_update_check(self):
        if self.settings.value("automaticAppUpdates", True, type=bool):
            if self.job or (self.hybrid_editor and self.hybrid_editor.worker):
                self.app_update_timer.start(5000)
            else:
                self.check_app_updates(quiet=True)

    def check_app_updates(self, quiet=False):
        def check(log):
            try:
                return app_updates.check(), None
            except (OSError, ValueError, KeyError) as exc:
                return None, str(exc)

        def checked(result):
            release, error = result
            if error:
                self.app_update_status = "Could not check for updates. Your installed app is unchanged. " + error
            else:
                self.app_release = release
                newer = app_updates.version(release.version) > app_updates.version(VERSION)
                self.app_update_status = ("Studio " + release.version + " is available." if newer else "You have the latest Studio release.")
                self.app_update_badge.setVisible(newer)
            if self.current == "Settings":
                self.render()
        self.busy("Checking Studio updates…", check, checked, quiet=quiet)

    def app_can_restart(self):
        if self.job or (self.hybrid_editor and self.hybrid_editor.worker):
            return False
        if self.editor.has_draft() or (self.hybrid_editor and self.hybrid_editor.dirty()):
            QMessageBox.information(self, "Save your edits first", "Save or reload your Customize and Hybrid drafts before updating or switching the app version.")
            return False
        return True

    def restart_updated_app(self, root):
        app_updates.restart(root, os.getpid())
        self.close()

    def install_app_update(self):
        if self.app_release is None or not self.app_can_restart():
            return
        if app_updates.version(self.app_release.version) < app_updates.version(VERSION):
            QMessageBox.information(self, "Newer development version", "This checkout is newer than the published app. Publish the new release first, then enable updates.")
            return
        self.busy("Updating Studio…", lambda log: app_updates.install(self.app_release, log=log), self.restart_updated_app)

    def rollback_app(self):
        if self.app_can_restart():
            self.busy("Restoring previous Studio…", lambda log: app_updates.rollback(log), self.restart_updated_app)

    def closeEvent(self, event):
        if self.job or (self.hybrid_editor and self.hybrid_editor.worker):
            self.status.setText(
                "Wait for the active operation to finish before closing Studio."
            )
            event.ignore()
            return
        if self.editor.has_draft() or (
            self.hybrid_editor and self.hybrid_editor.dirty()
        ):
            if not self.confirm(
                "Discard edits",
                "Close Studio and discard unsaved Customize or Hybrid changes?",
            ):
                event.ignore()
                return
        self.stop_input()
        self.app_update_timer.stop()
        self.manager.discard()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Ultimate 2 Studio")
    lock = QLockFile(
        QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation)
        + "/ultimate2-studio.lock"
    )
    if not lock.tryLock(0):
        QMessageBox.information(None, "Ultimate 2 Studio", "Studio is already open.")
        return 1
    app.setStyleSheet((ROOT / "studio/style.qss").read_text())
    win = Window()
    win.show()
    return app.exec()
