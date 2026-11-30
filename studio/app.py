from pathlib import Path
import struct
import subprocess
import sys

from PySide6.QtCore import QLockFile, QSettings, QSize, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from ultimate2 import config
from . import BACKEND, ROOT, VERSION
from . import device as devices, firmware as fw
from . import catalog
from .editor import Editor, output_name
from ultimate2.gui.catalog import DISPLAY
from .widgets import LivePanel, button, card, label
from .live_input import GamepadInput

SECTIONS = {
    "Overview": "input-gaming",
    "Firmware": "system-software-update",
    "Connectivity": "network-wired",
    "Profiles": "document-properties",
    "Button Mapping": "input-keyboard",
    "Joysticks and Triggers": "preferences-desktop-gaming",
    "RGB Lighting": "preferences-color",
    "Diagnostics": "utilities-system-monitor",
    "Recovery": "document-revert",
    "Settings": "configure",
}
BOOT_GUIDE = "Power off the controller. Hold LB and RB while connecting its USB-C data cable directly to the computer, then release both buttons."
EDITOR_PAGES = ("Profiles", "Button Mapping", "Joysticks and Triggers", "RGB Lighting")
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
        self.editor = Editor()
        self.endpoints = ()
        self.endpoint = None
        self.info = {}
        self.target = "switch2"
        self.versions = catalog.versions()
        self.catalog_checked = catalog.checked_at()
        self.job = None
        self.lines = []
        self.update_text = ""
        self.current = "Overview"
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
        sidebar.addWidget(label("Studio  " + VERSION, "muted"))
        shell.addWidget(rail)
        self.right = QVBoxLayout()
        self.right.setSpacing(0)
        shell.addLayout(self.right, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.right.addWidget(self.scroll)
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

    def apply_theme(self, name):
        scheme = {
            "System": Qt.ColorScheme.Unknown,
            "Light": Qt.ColorScheme.Light,
            "Dark": Qt.ColorScheme.Dark,
        }
        QApplication.styleHints().setColorScheme(scheme.get(name, Qt.ColorScheme.Unknown))
        self.settings.setValue("appearance", name)

    def change_page(self, i):
        if i < 0:
            return
        self.current = list(SECTIONS)[i]
        self.render()

    def go(self, name):
        self.nav.setCurrentRow(list(SECTIONS).index(name))

    def busy(self, title, fn, done=None, quiet=False):
        if self.job:
            if not quiet and self.job.property("background"):
                previous = self.job
                previous.finished.connect(lambda: QTimer.singleShot(0, lambda: self.busy(title, fn, done)))
            return
        worker = Job(fn, self)
        worker.setProperty("background", quiet)
        self.job = worker
        if not quiet:
            self.status.setText(title)
            self.progress.show()
            self.scroll.setEnabled(False)
            self.nav.setEnabled(False)
        worker.message.connect(self.log)

        def finish():
            self.job = None
            self.progress.hide()
            self.scroll.setEnabled(True)
            self.nav.setEnabled(True)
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
                self.console.verticalScrollBar().setValue(self.console.verticalScrollBar().maximum())
            self.status.setText(self.lines[-1])

    def poll(self, force=False):
        if self.job or QApplication.activeModalWidget():
            return
        rows = devices.enumerate_usb()
        changed = rows != self.endpoints
        if changed:
            self.stop_input()
            self.manager.discard()
            self.info = {}
            self.endpoints = rows
            self.endpoint = devices.select_endpoint(rows)
            self.editor = Editor()
            self.render()
        self.sync_input()
        if self.endpoint and (
            changed or force or not self.has_pad() or self.current in ("Overview", "Connectivity")
        ):
            endpoint = self.endpoint

            def report(info):
                altered = self.info != info
                if self.has_pad() and info.get("receiver") and not info.get("controller"):
                    self.editor = Editor()
                self.info = info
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
            return "Connected over 2.4 GHz" if self.info.get("wireless") else "Connected by USB"
        input_device = devices.input_endpoint(self.endpoints, self.endpoint)
        if input_device:
            return (
                "DInput connected · live testing available"
                if input_device.pid == 0x6012
                else "Gamepad input available · configuration unconfirmed"
            )
        if self.info.get("receiver"):
            return "Receiver connected · waiting for controller"
        return self.info.get("error", "Waiting for controller")

    def configuration_hint(self):
        if any(e.pid == 0x6012 and e.input and not e.path for e in self.endpoints):
            return (
                "Live DInput testing is available. This interface exposes gamepad and rumble reports only. "
                "Stock profile, RGB and firmware queries require the configuration channel in XInput mode "
                "or a normal USB connection."
            )
        return "Turn on the controller and read its stock configuration to edit the three onboard profiles."

    def has_pad(self):
        return bool(self.info.get("controller"))

    def has_boot(self):
        return sum(e.pid == 0x3208 for e in self.endpoints) == 1

    def render(self):
        self.console = None
        self.live_panel = None
        content = QWidget()
        l = QVBoxLayout(content)
        l.setAlignment(Qt.AlignTop)
        l.setContentsMargins(26, 24, 26, 20)
        l.setSpacing(14)
        l.addWidget(label(self.current, "title"))
        if self.current in EDITOR_PAGES:
            self.editor.draw(self, self.current, l)
        else:
            {
                "Overview": self.overview,
                "Firmware": self.firmware,
                "Connectivity": self.connectivity,
                "Diagnostics": self.diagnostics,
                "Recovery": self.recovery,
                "Settings": self.preferences,
            }[self.current](l)
        old = self.scroll.takeWidget()
        self.scroll.setWidget(content)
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

    def overview(self, l):
        self.add_live(l)
        connection = self.connection_status()
        pad = self.info.get("controller")
        slot = self.info.get("slot")
        profile = f"Profile {slot + 1}" if slot in (0, 1, 2) else "Default" if slot == 3 else "Unavailable"
        mode = self.editor.doc["gamepad_mode"] if self.editor.doc else None
        input_device = devices.input_endpoint(self.endpoints, self.endpoint)
        protocol = (
            ("DInput" if input_device.pid == 0x6012 else "XInput")
            if input_device
            else devices.MODES.get(mode, "Unavailable")
        )
        note = self.info.get("error")
        box = self.facts(
            l,
            "Device status",
            [
                ("Connection", connection),
                ("Controller firmware", devices.version(pad)),
                ("Receiver firmware", devices.version(self.info.get("receiver"))),
                ("Battery", f"{pad['battery']}%" if pad and "battery" in pad else "Unavailable"),
                ("Onboard profile", profile),
                ("Input protocol", protocol),
            ],
        )
        if note:
            box.addWidget(label(note))
        if not self.has_pad() and any(e.input for e in self.endpoints):
            box.addWidget(label(self.configuration_hint()))
        actions = QHBoxLayout()
        box.addLayout(actions)
        actions.addWidget(button("Refresh status", lambda: self.poll(True)))
        cfg = button("Read configuration", self.read_config, True)
        cfg.setEnabled(self.has_pad())
        actions.addWidget(cfg)
        box = card(l, "Controller firmware")
        box.addWidget(
            label(
                "Back up the controller and review the proposed changes before installing community firmware."
            )
        )
        box.addWidget(button("Open firmware manager", lambda: self.go("Firmware")))

    def read_config(self):
        if self.editor.raw and self.editor.doc != config.decode(self.editor.raw):
            if not self.confirm(
                "Reload configuration", "Discard the current draft and read the controller again?"
            ):
                return
        e = self.endpoint

        def loaded(data):
            first_load = self.editor.raw is None
            self.editor.load(data)
            if first_load and self.editor.doc["cur_slot"] in (0, 1, 2):
                self.editor.slot = self.editor.doc["cur_slot"]
            self.log("Read the controller’s three profile slots.")
            if self.current == "Overview":
                self.go("Profiles")
            else:
                self.render()

        self.busy("Reading onboard profiles…", lambda log: devices.read_record(e), loaded)

    def confirm(self, title, body):
        return (
            QMessageBox.question(self, title, body, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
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
        saved_slots = config.decode(self.editor.raw)["slots"]
        display = []
        for path in changes[:14]:
            parts = path.split("/")
            if len(parts) == 4 and parts[0] == "slots" and parts[2] == "mapping" and parts[3] != "flag":
                slot, key = int(parts[1]), parts[3]
                before = saved_slots[slot]["mapping"][key]
                after = self.editor.doc["slots"][slot]["mapping"][key]
                display.append(
                    f"Profile {slot + 1} · {DISPLAY.get(key, key)}    {output_name(before)} → {output_name(after)}"
                )
            else:
                display.append(path)
        if len(changes) > len(display):
            display.append(f"… and {len(changes) - len(display)} more")
        details = "\n".join(display)
        if self.confirm(
            "Write controller configuration",
            f"Save {len(changes)} changed fields to the connected controller?"
            + (f" Apply {devices.THEMES[theme].title()} lighting after saving." if theme is not None else "")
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
                        warning = f"Profile colors were saved. Applying the animation failed · {exc}"
                return result, actual_theme, warning

            def saved(result):
                record, actual_theme, warning = result
                self.editor.load((record, actual_theme))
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
            self, "Export stock configuration", "ultimate2-profile.u2cfg", "Controller record (*.u2cfg)"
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
                    raise ValueError("Expected a 1592-byte Ultimate 2 Wireless configuration record.")
                draft = config.decode(data)
                if draft["gamepad_mode"] != self.editor.doc["gamepad_mode"]:
                    raise ValueError("The imported record belongs to a different configuration mode.")
                self.editor.doc["slots"] = draft["slots"]
                self.render()
                self.status.setText("Imported three profiles into the draft. Review changes to apply.")
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Import failed", str(exc))

    def change_theme(self, theme):
        if theme and self.confirm(
            "Write lighting theme", "Apply this lighting theme to the connected controller?"
        ):

            def done(_):
                self.editor.theme = theme
                self.log("Lighting theme applied and verified.")

            self.busy("Applying theme…", lambda log: devices.set_theme(self.endpoint, theme), done)

    def connectivity(self, l):
        self.facts(
            l,
            "USB enumeration",
            [
                (
                    f"Port {e.port}",
                    f"2dc8:{e.pid:04x} · {devices.USB_NAMES[e.pid]}"
                    + (
                        " · 2.4 GHz link"
                        if e == self.endpoint and self.info.get("wireless") and self.has_pad()
                        else ""
                    ),
                )
                for e in self.endpoints
            ]
            or [("USB", "No matching endpoint")],
        )
        box = card(l, "Connection preferences")
        box.addWidget(
            label(
                "The community firmware remembers the 2.4 GHz mode and four Bluetooth pairing slots. Its current USB protocol does not expose those preferences to Studio."
            )
        )
        box.addWidget(
            label(
                "Wired USB will be the first transport for the Studio configuration protocol. Pairing slots, operating mode and onboard profile will have separate controls once firmware support is available."
            )
        )
        box.addWidget(
            button(
                "Upstream connection guide",
                lambda: self.open_url(fw.REPO_URL + "/blob/" + fw.PIN + "/README.md"),
            )
        )

    def firmware(self, l):
        last = self.settings.value("lastInstalled", "")
        if last in fw.NAMES:
            result = card(l, "Last successful installation")
            result.addWidget(label(f"{fw.NAMES[last]} · programming and full flash readback completed."))
            result.addWidget(
                label("After installation, unplug USB and power-cycle the controller to test it.")
            )
            detail = self.settings.value("lastInstallationDetails", "")
            if detail:
                result.addWidget(label(detail, "muted"))
        box = card(l, "Controller firmware")
        combo = QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(25)
        combo.setMaxVisibleItems(14)
        for version in self.versions:
            combo.addItem(version.label, version.key)
        combo.addItem("8BitDo stock v1.10 · restore from your verified backup", "stock")
        combo.addItem("Studio firmware · no build available", None)
        combo.model().item(combo.count() - 1).setEnabled(False)
        combo.setCurrentIndex(combo.findData(self.target))
        box.addWidget(combo)
        selected = next((v for v in self.versions if v.key == self.target), None)
        if selected:
            box.addWidget(label(selected.title))
            box.addWidget(
                label(
                    f"Controller · Ultimate 2 Wireless · stock base v1.10\n"
                    f"Revision {selected.commit}\nTarget SHA-256 {selected.image_hash}",
                    "muted",
                )
            )
            box.addWidget(button("View revision and changelog", lambda: self.open_url(selected.url)))
        box.addWidget(
            label(
                "Community revisions are listed newest first from the downloaded Git history. "
                "These controller patches require stock v1.10. Installation requires backup and compatibility validation."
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

        box.addWidget(
            label(
                "The community builds add persistent 2.4 GHz mode selection and four Bluetooth slots. The planned Studio firmware adds a wired configuration protocol first. Hybrid gamepad and keyboard output is a later milestone."
            )
        )

        def select(_):
            self.manager.discard()
            self.target = combo.currentData()
            self.render()

        combo.currentIndexChanged.connect(select)
        box.addWidget(label(BOOT_GUIDE))
        ready = self.has_boot()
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
        install = button("Restore stock…" if self.target == "stock" else "Install firmware…", self.install)
        install.setEnabled(bool(plan and plan.sectors and ready))
        row.addWidget(install)
        if plan:
            box.addWidget(
                label(
                    f"{fw.NAMES[plan.source]} → {fw.NAMES[plan.key]}\n{len(plan.sectors)} changed sectors · SHA-256 {fw.boot.sha256(plan.target)}"
                )
            )
        self.history(l)
        box = card(l, "Upstream revisions")
        row = QHBoxLayout()
        box.addLayout(row)
        row.addWidget(button("Refresh firmware versions", self.updates))
        row.addWidget(
            button("Browse firmware commits", lambda: self.open_url(fw.REPO_URL + "/commits/main/"))
        )
        if self.update_text:
            box.addWidget(label(self.update_text))
        if self.lines:
            self.add_console(l)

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
        if key in fw.NAMES and key != self.target:

            def choose():
                self.manager.discard()
                self.target = key
                self.render()

            box.addWidget(button("Select recorded build", choose))

    def updates(self):
        def check(log):
            stamp = catalog.fetch()
            entries = catalog.versions()
            remote = subprocess.check_output(
                ["git", "ls-remote", "--exit-code", CONFIG_URL, "refs/heads/main"], text=True, timeout=20
            ).split()[0]
            pin = subprocess.check_output(["git", "-C", BACKEND, "rev-parse", "HEAD"], text=True).strip()
            report = f"{len(entries)} controller patch revisions · Configurator " + (
                "up to date" if remote == pin else f"upstream {remote[:10]} available"
            )
            return entries, stamp, report

        def done(result):
            self.versions, self.catalog_checked, self.update_text = result
            self.log(self.update_text)
            self.render()

        self.busy("Refreshing firmware history from GitHub…", check, done)

    def prepare(self):
        key = self.target

        def done(plan):
            self.log(
                "No firmware changes required."
                if not plan.sectors
                else "Validation complete. Review installation when ready."
            )
            self.render()

        self.busy(
            "Reading controller and validating backups…", lambda log: self.manager.prepare(key, log), done
        )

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
        if self.confirm("Confirm physical firmware write", body):

            def done(key):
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
                    "Unplug USB, power-cycle the controller, then reconnect normally to test it.",
                )

            self.busy("Writing controller firmware…", lambda log: self.manager.install(p, log), done)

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
            self.go("Firmware")

        box.addWidget(button("Prepare stock restoration", restore, True))
        box = card(l, "Local backup archive")
        try:
            root = fw.vault()
            folders = sorted(
                (p.parent for p in root.glob("*/manifest.json") if not p.parent.name.startswith(".")),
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
            else:
                box.addWidget(
                    label("No backups yet. Back up and validate in Firmware to create the first archive.")
                )
        except ValueError as exc:
            box.addWidget(label(str(exc)))
        box = card(l, "Recovery limits")
        box.addWidget(
            label(
                "An application freeze may clear after a power cycle. A damaged application needs a functioning bootloader. Studio accepts recognized images. Interrupted writes can require separate recovery. Bootloader, secondary MCU, receiver and physical faults need independent diagnosis. SWire pads and electrical recovery remain unverified on this unit."
            )
        )

    def diagnostics(self, l):
        self.facts(
            l,
            "Detected interfaces",
            [
                (f"2dc8:{e.pid:04x}", f"{e.port} · {e.path or 'No stock config channel'}")
                for e in self.endpoints
            ]
            or [("Device", "Disconnected")],
        )
        self.add_live(l)
        self.add_console(l)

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
                self.live_panel.show_state(None, f"Gamepad input unavailable · {exc.strerror}")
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
            self.live_panel.show_state(None, "Controller disconnected · waiting for input…")

    def stop_input(self):
        self.live_timer.stop()
        if self.monitor is not None:
            self.monitor.close()
            self.monitor = None

    def preferences(self, l):
        box = card(l, "Appearance")
        theme = QComboBox()
        theme.addItems(["System", "Light", "Dark"])
        theme.setCurrentText(self.settings.value("appearance", "System"))
        theme.currentTextChanged.connect(self.apply_theme)
        box.addWidget(theme)
        box = card(l, "About Studio")
        box.addWidget(label(f"Ultimate 2 Studio {VERSION} · Linux / Qt 6"))
        box.addWidget(button("Configurator source and license", lambda: self.open_url(CONFIG_URL)))
        box.addWidget(button("Controller firmware source and license", lambda: self.open_url(fw.REPO_URL)))

    def open_url(self, url):
        QDesktopServices.openUrl(QUrl(url))

    def closeEvent(self, event):
        if self.job:
            self.status.setText("Wait for the active operation to finish before closing Studio.")
            event.ignore()
            return
        if self.editor.raw and self.editor.doc != config.decode(self.editor.raw):
            if not self.confirm("Discard edits", "Close Studio and discard unapplied profile changes?"):
                event.ignore()
                return
        self.stop_input()
        self.manager.discard()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Ultimate 2 Studio")
    lock = QLockFile(
        QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation) + "/ultimate2-studio.lock"
    )
    if not lock.tryLock(0):
        QMessageBox.information(None, "Ultimate 2 Studio", "Studio is already open.")
        return 1
    app.setStyleSheet((ROOT / "studio/style.qss").read_text())
    win = Window()
    win.show()
    return app.exec()
