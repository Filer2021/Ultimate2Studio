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
    widget.app_update_timer.stop()
    widget.show()
    app.processEvents()
    yield widget
    widget.manager.plan = None
    widget.editor.raw = None
    monkeypatch.setattr(widget, "confirm", lambda *_: True)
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


@pytest.mark.parametrize("focused", [True, False])
def test_scrolling_does_not_edit_controls_but_keyboard_does(win, focused):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    from studio.widgets import ComboBox, DoubleSpinBox, SpinBox

    for cls in (ComboBox, SpinBox, DoubleSpinBox):
        field = cls(win)
        if cls is ComboBox:
            field.addItems(["One", "Two", "Three"])
            field.setCurrentIndex(1)
            value = field.currentIndex
        else:
            field.setValue(10)
            value = field.value
        field.show()
        field.setFocus() if focused else field.clearFocus()
        before = value()
        event = QWheelEvent(
            QPointF(5, 5),
            QPointF(field.mapToGlobal(QPoint(5, 5))),
            QPoint(),
            QPoint(0, -120),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(field, event)
        assert value() == before
        QTest.keyClick(field, Qt.Key_Down)
        assert value() != before
        field.close()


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


def test_sidebar_has_one_place_for_each_task(win):
    assert list(SECTIONS) == [
        "Controller",
        "Customize",
        "Hybrid Settings",
        "Firmware",
        "Controller Guide",
        "Settings",
    ]
    win.go("Firmware")
    from PySide6.QtWidgets import QComboBox

    assert any(
        c.findData("studio") >= 0 for c in win.scroll.widget().findChildren(QComboBox)
    )


def test_wired_dinput_is_visible_beside_idle_receiver(win):
    receiver = device.Endpoint(0x6013, "1-2", "2", "/test/receiver", "")
    wired = device.Endpoint(
        0x6012, "1-6", "3", "", "/test/gamepad", name="Wired DInput"
    )
    win.endpoint = receiver
    win.endpoints = (receiver, wired)
    win.info = {"receiver": {"firmware": 106}, "wireless": True}
    assert device.input_endpoint(win.endpoints, receiver) == wired
    assert "Wired USB" in win.connection_status()


def test_alpha_selection_still_requires_bootloader_and_confirmation(win, monkeypatch):
    from studio.local_firmware import LocalBuild
    from studio import firmware as fw

    build = LocalBuild("alpha-test", "0.1.0-alpha.1", "hybrid", "a" * 16, "b" * 64)
    monkeypatch.setattr(fw, "NAMES", {**fw.NAMES, build.key: "Hybrid alpha test"})
    win.alpha_builds = [build]
    win.firmware_source = "alpha"
    win.firmware_choice = build.key
    win.go("Firmware")
    buttons = {b.text(): b for b in win.scroll.widget().findChildren(QPushButton)}
    assert (
        not buttons["Back up and validate"].isEnabled()
        and not buttons["Install firmware…"].isEnabled()
    )
    win.manager.plan = SimpleNamespace(
        key=build.key,
        source="switch2",
        sectors=(0x5000,),
        target=b"target",
        folder="/private/backup",
    )
    messages = []
    monkeypatch.setattr(
        win, "confirm", lambda title, body: messages.append(body) or False
    )
    monkeypatch.setattr(
        win, "busy", lambda *a, **k: pytest.fail("write started without confirmation")
    )
    win.install()
    assert "experimental Hybrid firmware" in messages[0] and "Backup" in messages[0]


def test_native_editors_render_without_implicit_changes(win):
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Review")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 2))
    for section in (
        "Profiles",
        "Button Mapping",
        "Joysticks and Triggers",
        "RGB Lighting",
    ):
        win.go(section)
        assert win.editor.encoded()[1] == []


def test_lighting_animation_draft_survives_tabs_and_cancel(win, monkeypatch):
    from PySide6.QtWidgets import QComboBox

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Draft")
    raw, _ = config.encode(doc, raw)
    win.editor.load((raw, 2))
    win.info = {"controller": {"firmware": 110}}
    win.go("RGB Lighting")
    win.scroll.widget().findChild(QComboBox, "lightingTheme").setCurrentIndex(
        2
    )  # Custom
    assert win.editor.wanted_theme == 4 and win.editor.theme == 2
    assert win.editor.has_draft()
    win.go("Profiles")
    win.go("RGB Lighting")
    assert win.scroll.widget().findChild(QComboBox, "lightingTheme").currentData() == 4
    assert "Unsaved" in win.draft_hint.text()
    assert win.save_bar.isVisible()
    monkeypatch.setattr(win, "confirm", lambda *args: False)
    monkeypatch.setattr(
        win, "busy", lambda *args, **kwargs: pytest.fail("Cancelled save wrote data")
    )
    win.save_configuration.click()
    assert win.editor.wanted_theme == 4 and win.editor.theme == 2
    win.go("Controller")
    assert not win.save_bar.isVisible()


def test_guide_separates_slot_recall_assignment_and_wired_version(win):
    from PySide6.QtWidgets import QLabel

    win.guide_connection = "Bluetooth"
    win.go("Controller Guide")
    text = "\n".join(w.text() for w in win.scroll.widget().findChildren(QLabel))
    assert "Home + ↑" in text and "Direction + X + Home" in text
    assert "clears its previous bond" in text
    assert "Bluetooth slot ≠ onboard profile" in text
    win.guide_connection = "USB"
    win.render()
    text = "\n".join(w.text() for w in win.scroll.widget().findChildren(QLabel))
    assert "Hold B, then plug in" in text and "981188b704" in text
    win.guide_firmware = "community-switch1"
    win.guide_connection = "Bluetooth"
    win.render()
    text = "\n".join(w.text() for w in win.scroll.widget().findChildren(QLabel))
    assert "Switch 1 Pro BLE" in text and "Bluetooth Classic" in text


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
    win.info = {
        "wireless": True,
        "controller": {"firmware": 110},
        "receiver": {"firmware": 106},
        "slot": 0,
    }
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
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Live")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 2))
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


def test_stock_led_fill_is_a_draft_and_preserves_other_settings(win, monkeypatch):
    from copy import deepcopy
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    from studio.widgets import LedRings

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Fill")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 4))
    win.info = {"controller": {"firmware": 110}}
    win.go("RGB Lighting")
    original = deepcopy(win.editor.doc)
    assert not win.save_configuration.isEnabled()
    rings = win.scroll.widget().findChild(LedRings)
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#25abff"))
    rings.choose_fill(0, 24, "both rings")
    assert win.editor.section("led_single")["colors"] == ["#25abff"] * 24
    assert win.save_configuration.isEnabled() and win.editor.raw == record
    after = deepcopy(win.editor.doc)
    after["slots"][0]["led_single"] = original["slots"][0]["led_single"]
    assert after == original


def test_dinput_extra_buttons_light_the_physical_parts(win, monkeypatch):
    from evdev import InputEvent, ecodes as ev
    from studio.live_input import GamepadInput
    from studio.widgets import LivePanel
    from unittest.mock import Mock

    source = Mock()
    source.info.product = 0x6012
    source.capabilities.return_value = {}
    source.active_keys.return_value = []
    monkeypatch.setattr("studio.live_input.InputDevice", lambda _: source)
    reader = GamepadInput("synthetic")
    panel = LivePanel()
    for code, part, printed in (
        (704, "P3", "L4"),
        (705, "P4", "R4"),
        (309, "P2", "PL"),
        (306, "P1", "PR"),
    ):
        reader.consume(InputEvent(0, 0, ev.EV_KEY, code, 1))
        panel.show_state(reader)
        assert part in panel.drawing.pressed and printed in panel.activity.text()
        reader.consume(InputEvent(0, 0, ev.EV_KEY, code, 0))
        panel.show_state(reader)
        assert (
            part not in panel.drawing.pressed
            and printed + " released" in panel.activity.text()
        )
    source.info.product = 0x310B
    reader.reset()
    assert reader.button_name(306) == "BTN_C"
    reader.close()


def test_color_picker_updates_only_the_chosen_ring_led(win, monkeypatch):
    from studio.widgets import LedRing, led_preview_color
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Color")
    record, _ = config.encode(doc, raw)
    win.editor.load((record, 2))
    win.editor.wanted_theme = 4
    win.go("RGB Lighting")
    rings = win.scroll.widget().findChildren(LedRing)
    assert len(rings) == 2 and all(len(r.buttons) == 12 for r in rings)
    assert win.editor.encoded()[1] == []
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#35c6ef"))
    QTest.mouseClick(rings[1].buttons[4], Qt.LeftButton)
    assert rings[1].colors[4] == "#35c6ef"
    assert led_preview_color("#35c6ef").name() in rings[1].buttons[4].styleSheet()
    assert win.editor.encoded()[1] == ["slots/0/led_single/colors/16"]
    assert win.editor.raw == record


@pytest.mark.parametrize(
    "theme,group,key,value",
    [
        (2, "led_dynamic", "color", "#10dbbc"),
        (3, "led_hotwheel", "bg_color", "#102030"),
        (4, "led_single", "colors", ["#f0b020"] * 24),
    ],
)
def test_apply_lighting_saves_colors_and_applies_animation(
    win, monkeypatch, theme, group, key, value
):
    from PySide6.QtWidgets import QComboBox, QLabel

    record = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(record), 0, "Lighting")
    record, _ = config.encode(doc, record)
    win.editor.load((record, 2))
    win.info = {"controller": {"firmware": 110}}
    win.go("RGB Lighting")
    win.editor.set_value(group, key, value)
    feedback = win.scroll.widget().findChild(QLabel, "lightingSaveStatus")
    assert "Unsaved" in feedback.text()
    commands = []

    def write(endpoint, original, wanted):
        assert original == record
        assert config.decode(wanted)["slots"][0][group][key] == value
        commands.append("colors")
        return wanted

    def apply(endpoint, selected):
        assert selected == theme
        commands.append("animation")

    monkeypatch.setattr(device, "write_record", write)
    monkeypatch.setattr(device, "set_theme", apply)
    monkeypatch.setattr(win, "confirm", lambda *args: True)
    monkeypatch.setattr(win, "busy", lambda title, fn, done: done(fn(lambda _: None)))
    combo = win.scroll.widget().findChild(QComboBox, "lightingTheme")
    combo.setCurrentIndex(combo.findData(theme))
    button = win.findChild(QPushButton, "saveConfiguration")
    assert commands == []
    button.click()
    assert commands == ["colors", "animation"]
    assert win.editor.theme == theme and win.editor.encoded()[1] == []
    assert "match" in win.scroll.widget().findChild(QLabel, "lightingSaveStatus").text()


def test_unconfirmed_lighting_preserves_saved_profile_and_reports_partial_result(win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    raw, _ = config.encode(config.default_slot(config.decode(raw), 0, "Lighting"), raw)
    win.editor.load((raw, 2))
    win.editor.set_value("led_single", "colors", ["#f02030"]*24)
    writes, warnings = [], []

    def save(endpoint, original, wanted):
        assert original == raw
        writes.append(wanted)
        return wanted

    monkeypatch.setattr(device, 'write_record', save)
    monkeypatch.setattr(device, 'set_theme', lambda *a: (_ for _ in ()).throw(IOError('no mode readback')))
    monkeypatch.setattr(win, 'confirm', lambda *a: True)
    monkeypatch.setattr(win, 'busy', lambda title, fn, done: done(fn(lambda _: None)))
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a: warnings.append(a[-1]))
    win.review(theme=4)
    assert len(writes) == 1 and win.editor.raw == writes[0]
    assert win.editor.encoded()[1] == []
    assert len(warnings) == 1 and 'saved and verified' in warnings[0]
    assert 'could not be confirmed' in warnings[0] and 'Applying the animation failed' not in warnings[0]


def test_installation_result_survives_status_polling(win):
    from PySide6.QtWidgets import QLabel

    win.settings.setValue("lastInstalled", "switch2")
    win.settings.setValue("lastInstallationDetails", "Verified target test hash")
    win.go("Firmware")
    win.poll(force=True)
    QApplication.processEvents()
    texts = [label.text() for label in win.scroll.widget().findChildren(QLabel)]
    assert "Last successful installation" in texts
    assert any(
        "programming and full flash readback completed" in text for text in texts
    )
    assert "Verified target test hash" in texts


def test_official_filter_and_connected_build_are_distinct(win):
    from studio.official import OfficialVersion
    from PySide6.QtWidgets import QLabel

    win.official_versions = [
        OfficialVersion(
            "1.10",
            "2026-05-13",
            "Official controller fix",
            "https://support.8bitdo.cn/test.dat",
            145436,
        )
    ]
    win.firmware_source = "official"
    win.firmware_choice = ""
    win.firmware_identity = dict(
        name="Community · Switch 2 BLE", sha256="a" * 64, verified_at="2026-11-30"
    )
    win.go("Firmware")
    assert win.target == "stock"
    labels = [w.text() for w in win.scroll.widget().findChildren(QLabel)]
    assert any("Last USB hash-verified build · Community" in t for t in labels)
    assert "Official controller fix" in labels
    buttons = {w.text(): w for w in win.scroll.widget().findChildren(QPushButton)}
    assert "Download and verify official v1.10" in buttons
    assert "Verify installed build over USB" in buttons


def test_change_review_names_leds_and_percentages():
    import copy
    from studio.editor import describe_change

    saved = [{"led_single": {"colors": ["#000000"] * 24}, "rumble": {"left": 1.0}}]
    wanted = copy.deepcopy(saved)
    wanted[0]["led_single"]["colors"][13] = "#ffffff"
    wanted[0]["rumble"]["left"] = 0.5
    assert "Right ring LED 2" in describe_change(
        "slots/0/led_single/colors/13", saved, wanted
    )
    assert "100% → 50%" in describe_change("slots/0/rumble/left", saved, wanted)


def test_diagnostics_buttons_use_selected_gamepad(win, monkeypatch):
    monkeypatch.setattr(device, "rumble_supported", lambda endpoint: True)
    win.go("Diagnostics")
    calls = []
    monkeypatch.setattr(win, "test_motor", lambda motor: calls.append(motor))
    buttons = {w.text(): w for w in win.scroll.widget().findChildren(QPushButton)}
    for title in ("Left motor", "Right motor", "Both motors"):
        buttons[title].click()
    assert calls == ["left", "right", "both"]


def test_public_firmware_disables_newer_client_requirement(win):
    from studio.published_firmware import PublishedBuild

    win.studio_builds = [
        PublishedBuild(
            "future", "0.1.0-alpha.99", "a" * 16, "b" * 64, False, False, "9.0.0"
        )
    ]
    win.firmware_source = "studio"
    win.firmware_choice = "future"
    win.go("Firmware")
    from PySide6.QtWidgets import QComboBox

    versions = next(
        c
        for c in win.scroll.widget().findChildren(QComboBox)
        if c.findData("future") >= 0
    )
    assert not versions.model().item(0).isEnabled() and not win.target
    buttons = {b.text(): b for b in win.scroll.widget().findChildren(QPushButton)}
    assert not buttons["Back up and validate"].isEnabled()
    assert not buttons["Install firmware…"].isEnabled()


def test_hybrid_settings_has_its_own_sidebar_page_without_duplicate_editor(win):
    win.go("Hybrid Settings")
    assert any(
        b.text() == "Load Hybrid settings"
        for b in win.scroll.widget().findChildren(QPushButton)
    )
    win.go("Customize")
    assert not any(
        b.text() == "Edit Hybrid mappings…"
        for b in win.scroll.widget().findChildren(QPushButton)
    )


def test_hybrid_motor_controls_use_bluetooth_input_beside_idle_receiver(
    win, monkeypatch
):
    receiver = device.Endpoint(0x6013, "1-2", "1", "/test/receiver", "")
    hybrid = device.Endpoint(
        0x6012, "bt", "bt", "", "/test/gamepad", "bluetooth", "8BitDo Hybrid"
    )
    win.endpoint = receiver
    win.endpoints = (receiver, hybrid)
    called = []
    monkeypatch.setattr(
        device,
        "rumble_supported",
        lambda endpoint: called.append(endpoint) or endpoint == hybrid,
    )
    win.go("Controller")
    buttons = {b.text(): b for b in win.scroll.widget().findChildren(QPushButton)}
    assert called[-1] == hybrid
    assert all(
        buttons[t].isEnabled() for t in ("Left motor", "Right motor", "Both motors")
    )


def hybrid_snapshot():
    from studio import hybrid, management

    p = bytearray(128)
    p[120:128] = bytes((0, 20, 15, 0, 0, 20, 15, 0))
    return hybrid.Snapshot(
        management.Identity("0.1.0-alpha.6", "Hybrid BLE", 255, "a" * 16),
        123,
        0,
        0,
        (bytes(p),) * 3,
        4,
        (hybrid.inherited_profile(),) * 3,
        (0, 0, 0),
    )


def test_hybrid_profile_lighting_has_four_modes_and_keeps_drafts(win, monkeypatch):
    from dataclasses import replace
    from studio import hybrid
    from studio.hybrid_page import HybridPage
    from studio.widgets import LedRing

    snapshot = replace(hybrid_snapshot(), schema=5, lighting=(bytes(128),) * 3)
    page = HybridPage(win, None, snapshot)
    assert not page.dirty()  # Rendering factory colors never edits the saved bytes.
    assert page.normal_lighting.theme.count() == 4
    assert not page.findChildren(type(page.normal_lighting.theme), "quickLightingTheme")
    page.normal_lighting.theme.setCurrentIndex(page.normal_lighting.theme.findData(4))
    QApplication.processEvents()
    assert page.lighting[0][25] == 4 and page.dirty()
    rings = page.normal_lighting.body.findChildren(LedRing)
    assert len(rings) == 2
    rings[0].colorChanged.emit(3, "#12abcd")
    assert page.normal_lighting.rgb(32 + 4 * 3) == "#12abcd"
    edited = bytes(page.lighting[0])
    page.selector.setCurrentIndex(1)
    assert page.lighting[1] == bytes(128)
    page.normal_lighting.theme.setCurrentIndex(page.normal_lighting.theme.findData(5))
    page.selector.setCurrentIndex(0)
    assert bytes(page.lighting[0]) == edited and page.lighting[1][25] == 5
    assert (
        hybrid.export(snapshot, lighting=page.lighting)["lighting"][0] == edited.hex()
    )
    page.deleteLater()


def test_fixed_hybrid_lighting_mode_is_global_but_palettes_stay_separate(win):
    from dataclasses import replace
    from studio import hybrid
    from studio.hybrid_page import HybridPage

    saved = replace(hybrid_snapshot(), schema=6, lighting=(bytes(128),)*3,
                    identity=replace(hybrid_snapshot().identity, version='0.1.1-beta.3'),
                    onboard_theme=4)
    page = HybridPage(win, None, saved)
    assert not page.dirty() and page.normal_lighting.theme.currentData() == 4
    # Editing a palette must not turn a live Custom mode back into Dynamic.
    page.normal_lighting.set_rgb(32, '#ff0000')
    assert page.lighting_theme == 4
    first = bytes(page.lighting[0])
    page.select(1)
    assert page.normal_lighting.theme.currentData() == 4 and page.lighting[1] == bytes(128)
    page.normal_lighting.theme.setCurrentIndex(page.normal_lighting.theme.findData(3))
    page.select(0)
    assert page.lighting_theme == 3 and page.normal_lighting.theme.currentData() == 3
    assert bytes(page.lighting[0]) == first  # No cross-profile color overwrite.
    page.loaded(saved)
    assert not page.dirty() and page.lighting_theme == 4
    page.adopt_live_theme(3)
    page.snapshot = replace(page.snapshot, onboard_theme=3)
    assert not page.dirty() and page.normal_lighting.theme.currentData() == 3
    page.normal_lighting.theme.setCurrentIndex(page.normal_lighting.theme.findData(5))
    page.adopt_live_theme(2)
    page.snapshot = replace(page.snapshot, onboard_theme=2)
    assert page.dirty() and page.lighting_theme == 5  # Keep the explicit mode draft.
    page.deleteLater()


def test_hybrid_feature_first_tabs_keep_normal_and_held_edits(win, monkeypatch):
    from dataclasses import replace
    from PySide6.QtWidgets import QLabel
    from studio.hybrid_page import HybridPage

    saved = replace(hybrid_snapshot(), schema=5, lighting=(bytes(128),) * 3)
    page = HybridPage(None, None, saved)
    page.show()
    QApplication.processEvents()
    assert [page.features.tabText(i).replace("&&", "&") for i in range(6)] == [
        "Lighting", "Buttons & keys", "Sticks / triggers", "Mouse", "Motion / vibration", "Profiles"
    ]
    assert not page.layers.isVisible() and not page.dirty()
    page.features.setCurrentIndex(1)
    assert page.layers.isVisible() and not page.editor.tabs.tabBar().isVisible()
    assert not page.editor.controls.item(6).isHidden()
    page.editor.controls.setCurrentRow(20)
    page.editor.set_kind(2)
    normal = bytes(page.profiles[0])
    page.layers.setCurrentIndex(1)
    page.quick_enabled.setChecked(True)
    page.quick_hold.setCurrentIndex(19)
    assert page.layers.tabText(1) == "While holding PL"
    page.quick_editor.controls.setCurrentRow(20)
    page.quick_editor.set_kind(3)
    assert page.quick_profiles[0][80:84] == bytes((3, 1, 0, 0))
    assert bytes(page.profiles[0]) == normal
    page.features.setCurrentIndex(3)
    page.quick_editor.stick_fields[0]["mode"].setCurrentIndex(1)
    assert page.quick_profiles[0][120] == 1 and page.profiles[0][120] == 0
    page.features.setCurrentIndex(1)
    assert not page.quick_editor.controls.item(6).isHidden()
    assert not page.quick_editor.controls.item(20).isHidden()
    page.layers.setCurrentIndex(0)
    page.editor.controls.setCurrentRow(6)
    page.editor.set_kind(2)
    assert page.profiles[0][24] == 2
    page.features.setCurrentIndex(2)
    page.stick_assignments()
    assert page.editor.controls.currentRow() >= 22
    page.layers.setCurrentIndex(1)
    assert page.quick_editor.section == "sticks"
    page.features.setCurrentIndex(4)
    assert not page.layers.isVisible()
    assert "beta.2 or later" in " ".join(
        w.text() for w in page.bodies.currentWidget().findChildren(QLabel)
    )
    page.features.setCurrentIndex(0)
    assert not page.layers.isVisible()
    page.selector.setCurrentIndex(1)
    page.selector.setCurrentIndex(0)
    assert page.profiles[0][80] == 2 and page.quick_profiles[0][80] == 3
    page.features.setCurrentIndex(5)
    assert page.start.isVisible()
    page.deleteLater()


def test_hybrid_page_is_embedded_and_navigation_retains_draft(win, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from PySide6.QtGui import QCloseEvent

    endpoint = device.Endpoint(0x310B, "usb", "3", "/test/config", "/test/input")
    target = {"endpoint": endpoint}
    monkeypatch.setattr(win, "hybrid_target", lambda: target["endpoint"])
    monkeypatch.setattr(
        win, "busy", lambda title, fn, done, **kw: done(hybrid_snapshot())
    )
    win.go("Hybrid Settings")
    assert win.hybrid_editor is None  # Navigation alone performs no controller query.
    win.open_hybrid()
    page = win.hybrid_editor
    assert (
        not page.isWindow() and page.window() == win and not isinstance(page, QDialog)
    )
    assert page.profile_card.isAncestorOf(page.selector)
    assert set(page.file_actions) == {"Reload settings", "Import…", "Export…"}
    assert all(page.profile_card.isAncestorOf(b) for b in page.file_actions.values())
    assert win.save_bar.findChildren(QPushButton) == [win.save_configuration]
    assert not page.quick_enabled.isVisible()
    page.features.setCurrentIndex(1)
    page.views.setCurrentIndex(1)
    assert page.quick_enabled.isVisible()
    assert not page.copy_quick_button.isVisible()
    page.features.setCurrentIndex(5)
    assert page.copy_quick_button.isVisible()
    page.features.setCurrentIndex(1)
    page.views.setCurrentIndex(0)
    assert not page.dirty() and not win.save_configuration.isEnabled()
    page.start.setCurrentIndex(2)
    assert page.dirty() and win.save_configuration.isEnabled()
    win.go("Controller")
    win.go("Firmware")
    win.go("Hybrid Settings")
    assert win.hybrid_editor is page and page.initial == 2 and not page.isWindow()
    assert win.save_configuration.isEnabled()
    event = QCloseEvent()
    monkeypatch.setattr(win, "confirm", lambda *_: False)
    win.closeEvent(event)
    assert not event.isAccepted() and page.dirty()
    target["endpoint"] = None
    win.render()
    assert (
        win.hybrid_editor is page
        and page.dirty()
        and not win.save_configuration.isEnabled()
    )
    target["endpoint"] = device.Endpoint(
        0x310B, "usb", "4", "/test/config", "/test/input"
    )
    win.render()
    assert win.save_configuration.isEnabled()
    assert win.save_configuration.text() == "Reconnect and review…"
    called = []
    monkeypatch.setattr(page, "work", lambda *args, **kw: called.append(kw))
    page.apply()
    assert called == [{"read_only": True}]  # Verify the baseline before review/write.


def test_hybrid_reconnect_verifies_baseline_and_keeps_button_and_rgb_draft(win, monkeypatch):
    from contextlib import nullcontext
    from dataclasses import replace
    from studio import hybrid, management

    old = device.Endpoint(0x310B, "usb", "3", "/test/old", "/test/input")
    new = replace(old, number="4", path="/test/new")
    target = {"endpoint": old}
    snapshot = replace(hybrid_snapshot(), schema=5, lighting=(bytes(128),) * 3)
    monkeypatch.setattr(win, "hybrid_target", lambda: target["endpoint"])
    monkeypatch.setattr(win, "busy", lambda title, fn, done, **kw: done(snapshot))
    win.open_hybrid()
    page = win.hybrid_editor
    page.editor.controls.setCurrentRow(20)
    page.editor.set_kind(2)
    page.normal_lighting.set_rgb(4, "#ff0088")
    wanted = bytes(page.profiles[0]), bytes(page.lighting[0])
    target["endpoint"] = new
    win.update_draft()
    assert win.save_configuration.isEnabled()
    monkeypatch.setattr(management, "session", lambda endpoint: nullcontext(None))
    monkeypatch.setattr(hybrid, "read", lambda _: replace(snapshot, active=2))
    monkeypatch.setattr(page, "work", lambda fn, done, **kw: done(fn()))
    reviews = []
    monkeypatch.setattr(page, "ask", lambda *args: reviews.append(args) or False)
    page.apply()
    assert page.endpoint == new and page.snapshot.active == 2 and page.dirty()
    assert wanted == (bytes(page.profiles[0]), bytes(page.lighting[0]))
    assert len(reviews) == 1 and "lighting" in reviews[0][1]
    # Another connection with changed saved settings must never reach review/write.
    target["endpoint"] = replace(new, number="5")
    monkeypatch.setattr(hybrid, "read", lambda _: replace(snapshot, initial=1))
    with pytest.raises(ValueError, match="saved settings changed"):
        page.apply()
    assert len(reviews) == 1 and page.endpoint == new and page.dirty()


def test_led_fill_keeps_other_ring_and_individual_edits_and_cancel(win, monkeypatch):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog
    from studio.widgets import LedRings
    from studio.hybrid_lighting import LightingEditor
    from studio import hybrid

    editor = LightingEditor()
    raw = bytearray(hybrid.factory_lighting())
    raw[25] = 4
    editor.load(raw)
    rings = editor.findChild(LedRings)
    changed = []
    editor.changed.connect(lambda: changed.append(bytes(raw)))
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#123456"))
    rings.choose_fill(0, 24, "both rings")
    assert len(changed) == 1
    assert all(editor.rgb(32 + 4 * i) == "#123456" for i in range(24))
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#ff0000"))
    rings.choose_fill(12, 12, "right ring")
    assert editor.rgb(32) == "#123456" and editor.rgb(80) == "#ff0000"
    rings.rings[0].colorChanged.emit(2, "#abcdef")
    assert editor.rgb(40) == "#abcdef" and editor.rgb(44) == "#123456"
    before = bytes(raw)
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor())
    rings.choose_fill(0, 24, "both rings")
    assert bytes(raw) == before and len(changed) == 3
    editor.deleteLater()


def test_hybrid_reload_confirmation_and_persistent_save_dispatch(win, monkeypatch):
    endpoint = device.Endpoint(0x310B, "usb", "3", "/test/config", "/test/input")
    monkeypatch.setattr(win, "hybrid_target", lambda: endpoint)
    reads = []
    monkeypatch.setattr(
        win,
        "busy",
        lambda title, fn, done, **kw: reads.append(title) or done(hybrid_snapshot()),
    )
    win.open_hybrid()
    page = win.hybrid_editor
    page.start.setCurrentIndex(1)
    monkeypatch.setattr(win, "confirm", lambda *_: False)
    page.file_actions["Reload settings"].click()
    assert len(reads) == 1 and win.hybrid_editor is page and page.dirty()
    saved = []
    monkeypatch.setattr(page, "apply", lambda: saved.append(True))
    win.save_configuration.click()
    assert saved == [True]
    monkeypatch.setattr(win, "confirm", lambda *_: True)
    page.reload()
    assert (
        len(reads) == 2
        and win.hybrid_editor is not page
        and not win.hybrid_editor.dirty()
    )


def test_led_previews_are_visible_opaque_and_preserve_saved_colors(win):
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon
    from studio.widgets import led_preview_color, color_icon, LedRing

    assert led_preview_color("#000000").name() == "#000000"
    assert led_preview_color("#ffffff").name() == "#ffffff"
    assert led_preview_color("#ff00ff").name() == "#ff00ff"
    assert (
        led_preview_color("#260032").red() > 38
        and led_preview_color("#260032").blue() > 50
    )
    assert led_preview_color("#10260032").alpha() == 255
    for mode in (QIcon.Normal, QIcon.Active, QIcon.Disabled, QIcon.Selected):
        c = (
            color_icon("#260032")
            .pixmap(QSize(42, 26), mode)
            .toImage()
            .pixelColor(10, 10)
        )
        assert c == led_preview_color("#260032")
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "Preview")
    saved, _ = config.encode(doc, raw)
    win.editor.load((saved, 4))
    win.go("RGB Lighting")
    rings = win.scroll.widget().findChildren(LedRing)
    assert rings[0].colors[0] == "#7e3200"
    assert led_preview_color("#7e3200").name() in rings[0].buttons[0].styleSheet()
    assert "#7e3200" in rings[0].buttons[0].toolTip()
    assert win.editor.raw == saved and not win.editor.has_draft()
    assert win.editor.encoded()[1] == []


def test_delete_control_and_disabled_profile_have_distinct_behaviour(win, monkeypatch):
    from PySide6.QtWidgets import QCheckBox, QComboBox

    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    doc = config.default_slot(config.decode(raw), 0, "To delete")
    doc["slots"][0]["led_dynamic"]["color"] = "#10dbbc"
    saved, _ = config.encode(doc, raw)
    win.editor.load((saved, 2))
    win.go("Profiles")
    enabled = next(
        w
        for w in win.scroll.widget().findChildren(QCheckBox)
        if w.text() == "Use this onboard profile"
    )
    enabled.setChecked(False)
    assert win.editor.slot_data["flag"] == "disabled"
    assert win.editor.slot_data["led_dynamic"]["color"] == "#10dbbc"
    enabled = next(
        w
        for w in win.scroll.widget().findChildren(QCheckBox)
        if w.text() == "Use this onboard profile"
    )
    enabled.setChecked(True)
    assert win.editor.slot_data["led_dynamic"]["color"] == "#10dbbc"
    monkeypatch.setattr(win, "confirm", lambda *_: True)
    win.go("RGB Lighting")
    win.scroll.widget().findChild(QPushButton, "deleteProfile").click()
    assert win.editor.slot_data["flag"] == "off" and win.editor.raw == saved
    combo = win.scroll.widget().findChild(QComboBox, "editingProfile")
    assert combo.itemText(0) == "Profile 1 · Empty"
    assert not win.scroll.widget().findChild(QPushButton, "deleteProfile").isEnabled()
    assert any(
        b.text() == "Create profile in draft"
        for b in win.scroll.widget().findChildren(QPushButton)
    )


def test_shared_hardware_tuning_is_editable_and_disclosed_in_both_tabs(win):
    from dataclasses import replace
    from PySide6.QtWidgets import QLabel, QSpinBox, QDoubleSpinBox
    from studio import shared_tuning
    from studio.hybrid_page import HybridPage
    from test_shared_tuning import snapshot

    saved = snapshot()
    page = HybridPage(win, None, saved)
    page.show()
    QApplication.processEvents()
    assert not page.dirty()
    page.features.setCurrentIndex(2)
    assert not page.layers.isVisible()
    text = ' '.join(w.text() for w in page.bodies.currentWidget().findChildren(QLabel))
    assert 'affects the matching profile in both modes' in text
    ranges = page.bodies.currentWidget().findChildren(QSpinBox)
    assert len(ranges) == 8
    ranges[0].setValue(10)
    assert page.dirty() and page.tuning.doc['slots'][0]['sticks']['left_start'] == 10
    page.features.setCurrentIndex(4)
    motors = page.bodies.currentWidget().findChildren(QDoubleSpinBox)
    assert len(motors) == 2
    motors[0].setValue(40)
    assert page.tuning.doc['slots'][0]['rumble']['left'] == .4
    text = ' '.join(w.text() for w in page.bodies.currentWidget().findChildren(QLabel))
    assert 'Gyroscope to stick' not in text
    page.selector.setCurrentIndex(2)
    assert page.tuning.slot == 2 and page.tuning.doc['slots'][0]['rumble']['left'] == .4
    assert page.profiles == list(saved.profiles) and page.lighting == list(saved.lighting)
    win.editor.load((saved.onboard, 2))
    win.go('Customize')
    assert any(w.text() == shared_tuning.NOTICE for w in win.scroll.widget().findChildren(QLabel))
    page.deleteLater()


def test_app_update_check_offers_one_button_and_does_not_install(win, monkeypatch):
    from studio import app_updates as updates
    release = updates.Release('9.0.0', 'a'*40, updates.RELEASES+'tag/v9.0.0', updates.RELEASES+'download/v9.0.0/'+updates.ARCHIVE, 'b'*64, 123)
    monkeypatch.setattr(updates, 'check', lambda: release)
    monkeypatch.setattr(updates, 'install', lambda *a, **k: pytest.fail('check installed the app'))
    monkeypatch.setattr(win, 'busy', lambda title, fn, done, **kw: done(fn(lambda _: None)))
    win.go('Settings')
    win.check_app_updates()
    assert win.app_release == release and win.app_update_badge.isVisible()
    assert any(b.text() == 'Update and restart' for b in win.scroll.widget().findChildren(QPushButton))
    assert '9.0.0 is available' in win.app_update_status


def test_app_update_blocks_unsaved_drafts_before_download(win, monkeypatch):
    from studio import app_updates as updates
    from PySide6.QtWidgets import QMessageBox
    win.app_release = updates.Release('9.0.0','a'*40,'','','b'*64,123)
    monkeypatch.setattr(win.editor,'has_draft',lambda:True)
    messages=[]
    monkeypatch.setattr(QMessageBox,'information',lambda *a:messages.append(a[2]))
    monkeypatch.setattr(win,'busy',lambda *a,**k:pytest.fail('update began with a draft'))
    win.install_app_update()
    assert messages and 'Save or reload' in messages[0]


def test_app_update_passes_verified_release_then_restarts_only_after_success(win,monkeypatch):
    from studio import app_updates as updates
    release=updates.Release('9.0.0','a'*40,'','','b'*64,123)
    win.app_release=release
    calls=[]
    monkeypatch.setattr(updates,'install',lambda offered,**kw:calls.append(offered) or '/test/new-version')
    monkeypatch.setattr(win,'restart_updated_app',lambda path:calls.append(path))
    monkeypatch.setattr(win,'busy',lambda title,fn,done,**kw:done(fn(lambda _:None)))
    win.install_app_update()
    assert calls==[release,'/test/new-version']


def test_default_recommendation_uses_tested_hybrid_not_newest_preview(win,monkeypatch):
    from studio.published_firmware import PublishedBuild
    from PySide6.QtWidgets import QLabel
    preview=PublishedBuild('preview','0.1.0-beta.3','a'*16,'b'*64,False,True,'0.4.2')
    recommended=PublishedBuild('recommended','0.1.0-beta.2','c'*16,'d'*64,True,True,'0.3.8')
    win.studio_builds=[preview,recommended]
    assert win.recommended_hybrid()==recommended
    win.firmware_source='studio';win.firmware_choice=recommended.key
    win.go('Firmware')
    assert win.target==recommended.key
    assert any('Recommended: Studio Hybrid 0.1.0-beta.2' in w.text() for w in win.scroll.widget().findChildren(QLabel))
    assert not win.manager.plan
    win.firmware_source='official';win.firmware_choice='';win.go('Firmware')
    assert win.firmware_source=='official'


def test_vertical_scroll_units_quick_layer_and_older_firmware_gate(win):
    from dataclasses import replace
    from studio.hybrid_page import HybridPage
    from studio import hybrid
    saved=replace(hybrid_snapshot(),schema=6,lighting=(bytes(128),)*3)
    page=HybridPage(None,None,saved)
    page.features.setCurrentIndex(3);page.layers.setCurrentIndex(1)
    page.quick_enabled.setChecked(True);page.quick_hold.setCurrentIndex(19)
    left,right=page.quick_editor.stick_fields
    left['mode'].setCurrentIndex(left['mode'].findData(1))
    right['mode'].setCurrentIndex(right['mode'].findData(4))
    assert right['speed'].suffix()==' steps/s' and right['speed'].value()==10
    right['speed'].setValue(12)
    assert page.quick_profiles[0][124:128]==bytes((4,12,15,0))
    assert page.quick_profiles[0][120]==1 and page.quick_activation[0]==20
    assert page.profiles==list(saved.profiles) and page.dirty()
    page.selector.setCurrentIndex(1);page.selector.setCurrentIndex(0)
    assert right['mode'].currentData()==4 and right['speed'].value()==12
    before=bytes(page.quick_profiles[0]);page.draw()
    assert bytes(page.quick_profiles[0])==before
    older=HybridPage(None,None,replace(saved,schema=5))
    assert older.editor.stick_fields[1]['mode'].findData(4)==-1
    page.deleteLater();older.deleteLater()


def test_startup_defaults_to_compatible_tested_hybrid(win):
    recommended=win.recommended_hybrid()
    assert recommended and recommended.tested and recommended.compatible
    assert win.firmware_source=='studio' and win.firmware_choice==recommended.key
    win.go('Firmware')
    assert win.target==recommended.key and not win.manager.plan


def test_firmware_compatibility_warning_is_visible_without_blocking_linux_build(win):
    from studio.published_firmware import PublishedBuild
    from PySide6.QtWidgets import QLabel
    warning = 'Windows Bluetooth input/reconnect failures reported; tested on one Manjaro setup.'
    build = PublishedBuild('linux-beta', '0.1.0-beta.3', 'c'*16, 'd'*64, True, True, '0.4.2', tested_platforms=('Linux',), compatibility_note=warning)
    win.studio_builds = [build]
    win.firmware_source = 'studio'
    win.firmware_choice = build.key
    win.go('Firmware')
    texts = [w.text() for w in win.scroll.widget().findChildren(QLabel)]
    assert warning in texts
    assert any('tested on Linux.' in text for text in texts)
    assert not any('tested on Linux and Windows' in text for text in texts)
    assert win.target == build.key and not win.manager.plan


def test_catalog_refresh_replaces_notes_in_open_window_without_app_update(win, monkeypatch):
    from dataclasses import replace
    from studio import published_firmware
    from studio.published_firmware import PublishedBuild
    from PySide6.QtWidgets import QLabel
    before = PublishedBuild('same-patch', '0.1.0-beta.3', 'c'*16, 'd'*64, True, True, '0.4.2', tested_platforms=('Linux',), compatibility_note='Initial note')
    after = replace(before, compatibility_note='New online note: Windows generic HID and reconnect failures.')
    win.studio_builds = [before]
    win.firmware_source = 'studio'
    win.firmware_choice = before.key
    win.go('Firmware')
    monkeypatch.setattr(published_firmware, 'refresh', lambda _: [after])
    monkeypatch.setattr(win, 'busy', lambda title, fn, done: done(fn(lambda _: None)))
    monkeypatch.setattr(win, 'install_app_update', lambda: pytest.fail('Catalog refresh must not update the app'))
    monkeypatch.setattr(win, 'install', lambda: pytest.fail('Catalog refresh must not install firmware'))
    win.refresh_studio()
    texts = [w.text() for w in win.scroll.widget().findChildren(QLabel)]
    assert after.compatibility_note in texts and before.compatibility_note not in texts
    assert win.current == 'Firmware' and win.target == before.key and not win.manager.plan
