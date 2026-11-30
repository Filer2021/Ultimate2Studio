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


def test_wireless_buttons_axes_and_release_in_live_panel(win, monkeypatch):
    from evdev import AbsInfo, InputEvent, ecodes as ev
    from studio import live_input as live

    pending = []

    class FakeInput:
        def __init__(self, path):
            assert path == "/test/gamepad"

        def capabilities(self):
            def axis(code, lo, hi):
                return code, AbsInfo(0, lo, hi, 0, 0, 0)

            return {
                ev.EV_ABS: [
                    axis(ev.ABS_X, -100, 100),
                    axis(ev.ABS_Y, -100, 100),
                    axis(ev.ABS_RX, -100, 100),
                    axis(ev.ABS_Z, 0, 255),
                    axis(ev.ABS_HAT0X, -1, 1),
                ]
            }

        def active_keys(self):
            return []

        def read(self):
            batch = pending.copy()
            pending.clear()
            return batch

        def close(self):
            pass

    monkeypatch.setattr(live, "InputDevice", FakeInput)
    win.endpoint = device.Endpoint(0x310B, "here", "5", "/test/config", "/test/gamepad")
    win.endpoints = (win.endpoint,)
    win.info = {"wireless": True, "controller": {"firmware": 110}, "receiver": {"firmware": 106}, "slot": 0}
    win.render()
    pending.extend(
        InputEvent(0, 0, t, k, v)
        for t, k, v in (
            (ev.EV_KEY, ev.BTN_SOUTH, 1),
            (ev.EV_ABS, ev.ABS_X, 100),
            (ev.EV_ABS, ev.ABS_Z, 128),
            (ev.EV_ABS, ev.ABS_HAT0X, -1),
        )
    )
    win.poll_input()
    assert win.live_panel.drawing.pressed == {"A", "LT", "Left"}
    assert win.live_panel.drawing.axes["LX"] == 1
    assert win.live_panel.triggers["LT"].value() == 50
    win.go("Button Mapping")
    assert "A" in win.live_panel.drawing.pressed
    pending.append(InputEvent(0, 0, ev.EV_KEY, ev.BTN_SOUTH, 0))
    win.poll_input()
    assert "A" not in win.live_panel.drawing.pressed
    assert "A released" in win.live_panel.activity.text()
    win.endpoint = None
    win.endpoints = ()
    win.render()
    assert win.monitor is None and not win.live_panel.drawing.pressed


def test_mapping_table_edits_draft_and_shows_saved_output(win):
    from PySide6.QtWidgets import QComboBox, QTableWidget

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Motion")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 2))
    win.go("Button Mapping")
    page = win.scroll.widget()
    grid = page.findChild(QTableWidget)
    row = config.BUTTONS.index("P3")
    grid.setCurrentCell(row, 0)
    target = page.findChild(QComboBox, "mappingOutput")
    target.setCurrentIndex(target.findData("A"))
    assert grid.item(row, 0).text() == "L4"
    assert grid.item(row, 1).text() == "Unassigned" and grid.item(row, 2).text() == "A"
    assert win.editor.encoded()[1] == ["slots/0/mapping/P3"]
    assert win.editor.raw == record
