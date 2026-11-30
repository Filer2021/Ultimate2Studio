import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from types import SimpleNamespace
import pytest
from PySide6.QtWidgets import QApplication, QPushButton
from studio import BACKEND
from studio.app import Window, SECTIONS
from studio import device
from ultimate2 import config


@pytest.fixture
def win(monkeypatch, tmp_path):
    monkeypatch.setattr(device, "enumerate_usb", lambda: ())
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    widget = Window()
    widget.timer.stop()
    widget.show()
    app.processEvents()
    yield widget
    widget.manager.plan = None
    widget.editor.raw = None
    widget.close()
    app.processEvents()


def test_unplugged_navigation_and_boot_gate(win):
    for section in SECTIONS:
        win.go(section)
        assert win.current == section
    win.go("Firmware")
    buttons = {b.text(): b for b in win.scroll.widget().findChildren(QPushButton)}
    assert not buttons["Back up and validate"].isEnabled()
    assert not buttons["Install firmware…"].isEnabled()


def test_confirmation_rejection_never_starts_writer(win, monkeypatch):
    win.manager.plan = SimpleNamespace(
        source="stock", key="switch2", target=b"demo", sectors=(0x5000,), folder="/test"
    )
    monkeypatch.setattr(win, "confirm", lambda *a: False)
    monkeypatch.setattr(win, "busy", lambda *a, **k: pytest.fail("write job started"))
    win.install()
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    win.editor.load((raw, 2))
    config.default_slot(win.editor.doc, 0, "Review")
    win.review()
    win.change_theme(4)


def test_native_editors_render_without_implicit_changes(win):
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Review")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 2))
    for section in ("Profiles", "Button Mapping", "Joysticks and Triggers", "RGB Lighting"):
        win.go(section)
        assert win.editor.encoded()[1] == []
