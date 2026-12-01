"""Exercise the Python client against the actual alpha C handlers, with simulated IO."""

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from studio import hybrid, management

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
ALPHA = ROOT / "controller/hybrid/alpha"


class Channel:
    def __init__(self, lib):
        self.lib = lib
        self.token = 0
        self.commands = []
        self.drop_commit = False

    def query(self, command, payload=b"", **kwargs):
        self.commands.append(command)
        self.token = (self.token + 1) & 255
        request = (ctypes.c_uint8 * 64).from_buffer_copy(
            management.packet(command, self.token, payload)
        )
        reply = (ctypes.c_uint8 * 64)()
        assert self.lib.studio_management(request, 64, reply) == 64
        response = management.response(bytes(reply), command, self.token)
        if command == 7 and self.drop_commit:
            self.drop_commit = False
            raise OSError("Simulated lost commit reply")
        return response


@pytest.fixture(scope="module")
def firmware(tmp_path_factory):
    folder = tmp_path_factory.mktemp("hybrid-alpha")
    prepared = folder / "prepared"
    test = subprocess.run(
        [
            sys.executable,
            str(ALPHA / "build.py"),
            "--test-only",
            "--output",
            str(prepared),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "checks passed" in test.stdout and "/448" in test.stdout
    p = prepared / "source/patches/u2w"
    library = folder / "alpha.so"
    subprocess.run(
        [
            "cc",
            "-std=gnu99",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-shared",
            "-fPIC",
            "-DHOST_TEST",
            "-DSW1_MODE",
            "-I",
            str(p),
            *[
                str(p / name)
                for name in (
                    "mapper.c",
                    "runtime.c",
                    "sw1_gatt.c",
                    "elite.c",
                    "management.c",
                    "studio_management.c",
                    "usb.c",
                    "alpha_hid.c",
                    "math.c",
                    "lighting.c",
                )
            ],
            str(ALPHA / "test_alpha.c"),
            "-o",
            str(library),
        ],
        check=True,
        capture_output=True,
    )
    lib = ctypes.CDLL(str(library))
    lib.studio_management.argtypes = (
        ctypes.POINTER(ctypes.c_uint8),
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint8),
    )
    return lib


@pytest.fixture
def channel(firmware, monkeypatch, tmp_path):
    assert firmware.main() == 0
    firmware.ha_init()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    return Channel(firmware)


def test_all_buttons_profiles_and_stick_mouse_save_through_real_c(channel, tmp_path):
    saved = hybrid.read(channel)
    assert (
        saved.identity.variant == "Hybrid BLE"
        and saved.identity.version == "0.1.0-beta.3"
        and saved.schema == 6
    )
    profiles = [bytearray(p) for p in saved.profiles]
    profiles[0][:4] = bytes((2, 0x28, 0, 0))
    profiles[0][11 * 4 : 12 * 4] = bytes((3, 2, 0, 0))
    profiles[0][22 * 4 : 23 * 4] = bytes((2, 0x1A, 0, 0))
    profiles[1][124:128] = bytes((1, 20, 15, 0))
    result = hybrid.write(channel, saved, profiles, 1)
    assert result.profiles == tuple(bytes(p) for p in profiles) and result.initial == 1
    assert channel.commands.count(7) == 2 and channel.commands.count(9) == 1
    backups = list((tmp_path / "data/ultimate2-studio/hybrid-backups").glob("*.json"))
    assert len(backups) == 1 and backups[0].stat().st_mode & 0o777 == 0o600
    old, initial = hybrid.imported(json.loads(backups[0].read_text()))
    assert old == saved.profiles and initial == saved.initial


def test_stale_state_refuses_write_before_begin(channel):
    saved = hybrid.read(channel)
    channel.query(
        9, saved.crc.to_bytes(2, "little") + bytes(((saved.initial + 1) % 3,))
    )
    before = len(channel.commands)
    with pytest.raises(ValueError, match="changed"):
        hybrid.write(channel, saved, saved.profiles, saved.initial)
    assert 5 not in channel.commands[before:]


def test_lost_commit_reply_is_not_retried(channel):
    saved = hybrid.read(channel)
    profiles = list(saved.profiles)
    p = bytearray(profiles[0])
    p[4:8] = bytes((2, 0x2B, 0, 0))
    profiles[0] = bytes(p)
    channel.drop_commit = True
    with pytest.raises(OSError, match="lost commit"):
        hybrid.write(channel, saved, profiles, saved.initial)
    assert channel.commands.count(7) == 1 and channel.commands[-1] == 8
    assert hybrid.read(channel).profiles[0] == profiles[0]


def test_invalid_assignment_rejected_without_device_commands(channel):
    saved = hybrid.read(channel)
    profiles = list(saved.profiles)
    p = bytearray(profiles[0])
    p[0:4] = bytes((2, 1, 0, 0))
    profiles[0] = bytes(p)
    channel.commands.clear()
    with pytest.raises(ValueError, match="assignment"):
        hybrid.write(channel, saved, profiles, saved.initial)
    assert not channel.commands


def test_page_edits_any_button_and_stick_without_writing(channel, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from studio.hybrid_page import HybridPage

    app = QApplication.instance() or QApplication([])
    saved = hybrid.read(channel)
    channel.commands.clear()
    dialog = HybridPage(None, None, saved)
    dialog.show()
    app.processEvents()
    dialog.editor.controls.setCurrentRow(1)
    dialog.editor.kind.setCurrentIndex(2)
    assert dialog.profiles[0][4:8] == bytes((2, 0x29, 0, 0))
    dialog.editor.target.setEditText("Space")
    dialog.editor.finish_target()
    assert dialog.profiles[0][5] == 0x2C
    dialog.editor.target.setEditText("not a listed assignment")
    dialog.editor.finish_target()
    assert dialog.editor.target.currentText() == "Space"
    dialog.editor.modifier_checks[1].setChecked(True)
    assert dialog.profiles[0][6] == 2
    dialog.selector.setCurrentIndex(1)
    app.processEvents()
    fields = dialog.editor.stick_fields[1]
    fields["mode"].setCurrentIndex(2)
    fields["hold"].setCurrentIndex(19)  # PL
    fields["speed"].setValue(3000)
    assert dialog.profiles[1][124:128] == bytes((2, 150, 15, 20))
    fields["passthrough"].setChecked(True)
    assert dialog.profiles[1][127] == 0x94
    fields["speed"].setValue(3013)
    assert fields["speed"].value() == 3020 and dialog.profiles[1][125] == 151
    reviews = []
    monkeypatch.setattr(
        dialog, "ask", lambda title, text: reviews.append(text) or False
    )
    dialog.apply()
    assert "PL" in reviews[0] and "Right stick" in reviews[0]
    assert not channel.commands
    monkeypatch.setattr(dialog, "ask", lambda *a: True)
    dialog.close()
    app.processEvents()


def test_hold_mouse_round_trip_and_legacy_firmware_guard(channel):
    from dataclasses import replace

    saved = hybrid.read(channel)
    profiles = list(saved.profiles)
    p = bytearray(profiles[0])
    p[120:124] = bytes((2, 255, 12, 21))  # Hold L4, 5,100 counts/s.
    profiles[0] = bytes(p)
    channel.commands.clear()
    with pytest.raises(ValueError, match="alpha.4"):
        hybrid.write(channel, replace(saved, schema=2), profiles, saved.initial)
    assert not channel.commands
    result = hybrid.write(channel, saved, profiles, saved.initial)
    assert result.profiles[0][120:124] == bytes((2, 255, 12, 21))
    exported = hybrid.export(result)
    assert exported["schema"] == 6
    assert hybrid.imported(exported) == (result.profiles, result.initial)
    bad = bytearray(profiles[0])
    for activation in (0, 23, 127, 128, 255):
        bad[123] = activation
        with pytest.raises(ValueError, match="stick"):
            hybrid.validate_profile(bad)


def test_three_lighting_profiles_save_without_changing_mappings(channel):
    import struct

    saved = hybrid.read(channel)
    assert saved.schema == 6 and saved.lighting == (bytes(128),) * 3
    lights = [bytearray(hybrid.factory_lighting()) for _ in range(3)]
    struct.pack_into("<I", lights[0], 4, 0x123456)
    lights[1][25] = 4
    for i in range(24):
        struct.pack_into("<I", lights[1], 32 + 4 * i, 0x102030 + i)
    lights[2][25] = 5
    result = hybrid.write(
        channel, saved, saved.profiles, saved.initial, lighting=lights
    )
    assert result.lighting == tuple(bytes(p) for p in lights)
    assert (
        result.profiles == saved.profiles
        and result.quick_profiles == saved.quick_profiles
    )
    assert result.quick_activation == saved.quick_activation
    document = hybrid.export(result)
    assert hybrid.imported_lighting(document) == result.lighting
    with pytest.raises(ValueError, match="changed"):
        hybrid.write(channel, saved, saved.profiles, saved.initial, lighting=lights)


def test_lighting_codec_matches_real_c_validator(firmware):
    import random

    source = bytearray(hybrid.factory_lighting())
    rng = random.Random(1045)
    for _ in range(300):
        candidate = bytearray(source)
        candidate[rng.randrange(128)] = rng.randrange(256)
        raw = (ctypes.c_uint8 * 128).from_buffer_copy(candidate)
        c_valid = bool(firmware.ha_light_valid(raw))
        try:
            hybrid.validate_lighting(candidate)
            py_valid = True
        except ValueError:
            py_valid = False
        assert c_valid == py_valid
    with pytest.raises(ValueError, match="three"):
        hybrid.imported_lighting({"schema": 5, "lighting": [bytes(128).hex()]})


def test_schema_two_read_import_and_editor_compatibility(channel, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from studio.hybrid_page import HybridPage

    class Legacy:
        def query(self, command, payload=b""):
            answer = bytearray(channel.query(command, payload))
            if command == 1:
                answer[4] = 3
                answer[6] &= ~0x40
            if command == 10:
                answer[4] = 2
            return bytes(answer)

    saved = hybrid.read(Legacy())
    assert saved.schema == 2 and saved.identity.version == "0.1.0-alpha.3"
    assert hybrid.imported(hybrid.export(saved)) == (saved.profiles, saved.initial)
    app = QApplication.instance() or QApplication([])
    dialog = HybridPage(None, None, saved)
    dialog.show()
    app.processEvents()
    fields = dialog.editor.stick_fields[0]
    assert fields["speed"].maximum() == 1200
    assert not fields["mode"].model().item(2).isEnabled()
    monkeypatch.setattr(dialog, "ask", lambda *a: True)
    dialog.close()


def test_quick_layers_save_inherit_and_prepare_from_existing_profile(
    channel, monkeypatch
):
    from PySide6.QtWidgets import QApplication

    from studio.hybrid_page import HybridPage

    saved = hybrid.read(channel)
    normal = bytearray(saved.profiles[0])
    normal[80:84] = bytes((2, 0x29, 0, 0))
    normal[84:88] = bytes((2, 0x49, 0, 0))
    mouse = bytearray(normal)
    mouse[80:84] = bytes((3, 1, 0, 0))
    mouse[84:88] = bytes((3, 2, 0, 0))
    mouse[120:124] = bytes((2, 50, 5, 20))
    quick = list(saved.quick_profiles)
    quick[0] = hybrid.quick_from_profile(normal, mouse)
    assert quick[0][80:88] == bytes((3, 1, 0, 0, 3, 2, 0, 0))
    assert quick[0][120:124] == bytes((1, 50, 5, 0)) and quick[0][0] == 5
    profiles = list(saved.profiles)
    profiles[0] = bytes(normal)
    result = hybrid.write(channel, saved, profiles, saved.initial, quick, (20, 0, 0))
    assert result.quick_profiles == tuple(quick) and result.quick_activation == (
        20,
        0,
        0,
    )
    doc = hybrid.export(result)
    assert hybrid.imported_layers(doc) == (
        result.profiles,
        result.initial,
        result.quick_profiles,
        result.quick_activation,
    )
    app = QApplication.instance() or QApplication([])
    dialog = HybridPage(None, None, result)
    dialog.show()
    app.processEvents()
    assert not dialog.dirty()
    dialog.views.setCurrentIndex(1)
    dialog.quick_editor.controls.setCurrentRow(20)
    assert dialog.quick_editor.kind.currentData() == 3
    dialog.quick_hold.setCurrentIndex(18)  # PR instead of PL.
    dialog.quick_report.setChecked(True)
    assert dialog.quick_activation[0] == 0x93 and dialog.dirty()
    monkeypatch.setattr(dialog, "ask", lambda *a: True)
    dialog.close()


def test_native_report_layout_matches_sdl_and_preserves_battery_gyro(channel):
    class Output(ctypes.Structure):
        _fields_ = (
            [("keyboard", ctypes.c_uint8 * 8)]
            + [
                (name, ctypes.c_uint8)
                for name in (
                    "buttons",
                    "release",
                    "axes_off",
                    "trigger_force",
                    "mouse_mask",
                    "motion_reset",
                    "triggers_off",
                )
            ]
            + [("pad", ctypes.c_uint32)]
        )

    stock = (ctypes.c_uint8 * 33)(8, 128, 128, 128, 128, 100, 200)
    stock[13] = 88
    for i in range(14, 26):
        stock[i] = i
    profile = (ctypes.c_uint8 * 128)()
    profile[120:128] = (0, 20, 15, 0, 0, 20, 15, 0)
    out = Output()
    report = (ctypes.c_uint8 * 33)()
    native_bit = {
        12: 15,
        0: 0,
        1: 1,
        2: 3,
        3: 4,
        4: 6,
        5: 7,
        8: 13,
        9: 14,
        10: 10,
        11: 11,
        13: 12,
        18: 2,
        19: 5,
        20: 16,
        21: 17,
    }
    for source, bit in native_bit.items():
        out.pad = 1 << source
        channel.lib.ha_pack(report, ctypes.byref(out), stock, profile)
        assert int.from_bytes(bytes(report)[7:10], "little") == 1 << bit
        assert bytes(report)[1:7] == bytes(stock)[1:7]
        assert bytes(report)[13:26] == bytes(stock)[13:26]
    for source, hat in ((14, 0), (15, 4), (16, 6), (17, 2)):
        out.pad = 1 << source
        channel.lib.ha_pack(report, ctypes.byref(out), stock, profile)
        assert report[0] == hat and bytes(report)[7:10] == bytes(3)
    out.pad = 0
    channel.lib.ha_pack(report, ctypes.byref(out), stock, profile)
    assert report[0] == 8


def test_pointer_and_vertical_wheel_share_one_quick_layer_through_real_firmware(channel):
    saved = hybrid.read(channel)
    assert saved.schema == 6
    quick = [bytearray(p) for p in saved.quick_profiles]
    quick[0][120:128] = bytes((1, 20, 15, 0, 4, 12, 15, 0))
    result = hybrid.write(channel, saved, saved.profiles, saved.initial,
                          quick, (20, 0, 0), saved.lighting)
    assert result.quick_profiles[0][120:128] == quick[0][120:128]
    assert result.profiles == saved.profiles and result.lighting == saved.lighting
    exported = hybrid.export(result)
    assert exported['schema'] == 6
    assert hybrid.imported_layers(exported)[2] == result.quick_profiles
    with pytest.raises(ValueError):
        hybrid.validate_profile(result.quick_profiles[0], 5, quick=True)
