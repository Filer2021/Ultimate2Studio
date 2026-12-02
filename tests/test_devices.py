import sys
import pytest
from studio import BACKEND
from studio import device as d
from studio.editor import Editor
from ultimate2 import config

sys.path.insert(0, str(BACKEND / "tests"))
from fake_device import FakeController


@pytest.fixture
def connection(monkeypatch):
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    fake = FakeController(raw).install(monkeypatch)
    # The upstream emulator predates Ultimate 2's commit-bank selection command.
    # Keep its real packet transport for every other operation.
    receive = d.ConfigDevice.recv
    monkeypatch.setattr(
        d.ConfigDevice,
        "recv",
        lambda self, cmd, *a, **kw: (
            (0, b"")
            if cmd == 0x14 and cmd not in fake.silent
            else receive(self, cmd, *a, **kw)
        ),
    )
    endpoint = d.Endpoint(0x310B, "test", "1", fake.path, fake.js_path)
    monkeypatch.setattr(d, "enumerate_usb", lambda: (endpoint,))
    yield fake, endpoint
    fake.close()


def test_stock_round_trip(connection):
    fake, e = connection
    editor = Editor()
    editor.load(d.read_record(e))
    editor.doc = config.default_slot(editor.doc, 0, "Racing")
    editor.set_value("mapping", "P3", "A")
    target, changed = editor.encoded()
    assert changed
    received = d.write_record(e, editor.raw, target)
    assert config.decode(received)["slots"][0]["mapping"]["P3"] == "A"
    d.set_theme(e, 4)
    assert fake.theme == 4
    assert d.inspect(e)["controller"]["firmware"] == 110


def test_changed_config_refused(connection):
    fake, e = connection
    raw, _ = d.read_record(e)
    fake.cfg[-1] ^= 1
    with pytest.raises(ValueError, match="changed"):
        d.write_record(e, raw, raw)
    assert all(cmd != 6 for cmd, *rest in fake.log)


@pytest.mark.parametrize("bank", [1, 3])
def test_save_selects_loaded_bank_before_first_write(connection, bank):
    fake, endpoint = connection
    import struct

    struct.pack_into("<H", fake.cfg, 16, bank)
    fake.pending[:] = fake.cfg
    raw, _ = d.read_record(endpoint)
    ed = Editor()
    ed.load((raw, 2))
    ed.doc = config.default_slot(ed.doc, 0, "Bank test")
    target, _ = ed.encoded()
    d.write_record(endpoint, raw, target)
    commands = [cmd for cmd, *_ in fake.log]
    assert commands.index(0x14) < commands.index(1) < commands.index(6)
    assert [sub for cmd, sub, *_ in fake.log if cmd == 0x14] == [bank]


def test_missing_bank_ack_blocks_all_profile_writes(connection):
    fake, endpoint = connection
    raw, theme = d.read_record(endpoint)
    ed = Editor()
    ed.load((raw, theme))
    ed.doc = config.default_slot(ed.doc, 0, "Stop")
    target, _ = ed.encoded()
    fake.silent.add(0x14)
    with pytest.raises(OSError, match="save bank"):
        d.write_record(endpoint, raw, target)
    assert not any(cmd in (1, 6) for cmd, *_ in fake.log)


def test_import_cannot_redirect_commit_to_another_bank(connection):
    fake, endpoint = connection
    raw, _ = d.read_record(endpoint)
    target = bytearray(raw)
    target[16:18] = (1).to_bytes(2, "little")
    with pytest.raises(ValueError, match="loaded settings bank"):
        d.write_record(endpoint, raw, target)
    assert not any(cmd in (0x14, 1, 6) for cmd, *_ in fake.log)


def test_theme_waits_for_peer_without_repeating_write(connection, monkeypatch):
    fake, endpoint = connection
    themes = iter([2, None, 4])
    monkeypatch.setattr(d.ConfigDevice, "get_theme", lambda self: next(themes))
    monkeypatch.setattr(d.time, "sleep", lambda _: None)
    d.set_theme(endpoint, 4)
    assert sum(cmd == 0x40 for cmd, *_ in fake.log) == 1


def test_unconfirmed_theme_still_reports_failure(connection, monkeypatch):
    fake, endpoint = connection
    monkeypatch.setattr(d.ConfigDevice, "get_theme", lambda self: 2)
    ticks = [0.0]
    monkeypatch.setattr(d.time, "monotonic", lambda: ticks[0])
    monkeypatch.setattr(d.time, "sleep", lambda seconds: ticks.__setitem__(0, ticks[0]+seconds))
    with pytest.raises(OSError, match="selected lighting theme"):
        d.set_theme(endpoint, 4)
    assert sum(cmd == 0x40 for cmd, *_ in fake.log) == 1


def test_already_selected_theme_skips_write_after_a_missing_read(connection, monkeypatch):
    fake, endpoint = connection
    themes = iter([None, 4])
    monkeypatch.setattr(d.ConfigDevice, "get_theme", lambda _: next(themes))
    waits = []
    monkeypatch.setattr(d.time, "sleep", waits.append)
    d.set_theme(endpoint, 4)
    assert not any(cmd in (0x40, 1, 6) for cmd, *_ in fake.log)
    assert waits == [0.15, 0.15]


def test_theme_verification_waits_for_slow_peer_without_repeating_write(connection, monkeypatch):
    fake, endpoint = connection
    ticks = [0.0]
    events = []
    monkeypatch.setattr(d.time, "monotonic", lambda: ticks[0])
    monkeypatch.setattr(d.time, "sleep", lambda seconds: ticks.__setitem__(0, ticks[0]+seconds))
    original = d.ConfigDevice.set_theme
    written = [None]

    def write(dev, mode):
        written[0] = ticks[0]
        events.append(('write', ticks[0]))
        original(dev, mode)

    def read(dev):
        events.append(('read', ticks[0]))
        if written[0] is None:
            return 2
        return 4 if ticks[0]-written[0] >= 1.2 else None

    monkeypatch.setattr(d.ConfigDevice, 'set_theme', write)
    monkeypatch.setattr(d.ConfigDevice, 'get_theme', read)
    d.set_theme(endpoint, 4)
    assert sum(cmd == 0x40 for cmd, *_ in fake.log) == 1
    after = [t for kind, t in events if kind == 'read' and t > written[0]]
    assert after[0]-written[0] >= 0.15 and after[-1]-written[0] >= 1.2
    assert all(b-a >= 0.149 for a,b in zip(after, after[1:]))
    assert not any(cmd in (1, 6) for cmd, *_ in fake.log)


def test_missing_theme_ack_is_recovered_only_by_actual_state_readback(connection, monkeypatch):
    fake, endpoint = connection
    values = iter([2, 4])
    monkeypatch.setattr(d.ConfigDevice, 'get_theme', lambda _: next(values))
    calls = []

    def lost_ack(dev, mode):
        calls.append(mode)
        raise IOError('controller did not confirm the LED theme')

    monkeypatch.setattr(d.ConfigDevice, 'set_theme', lost_ack)
    monkeypatch.setattr(d.time, 'sleep', lambda _: None)
    d.set_theme(endpoint, 4)
    assert calls == [4] and not any(cmd in (1, 6) for cmd, *_ in fake.log)


def test_theme_transport_failure_is_not_hidden_by_retry(connection, monkeypatch):
    import errno
    _fake, endpoint = connection
    reads = []
    monkeypatch.setattr(d.ConfigDevice, 'get_theme', lambda _: reads.append(2) or 2)
    monkeypatch.setattr(d.ConfigDevice, 'set_theme', lambda *a: (_ for _ in ()).throw(OSError(errno.ENODEV,'disconnected')))
    monkeypatch.setattr(d.time, 'sleep', lambda _: None)
    with pytest.raises(OSError) as exc:
        d.set_theme(endpoint, 4)
    assert exc.value.errno == errno.ENODEV and reads == [2]


def test_wrong_logical_pid_and_ambiguous_device(connection):
    fake, e = connection
    fake.report_pid = 0x6011
    with pytest.raises(OSError):
        d.read_record(e)
    assert d.select_endpoint([e, e]) is None


def test_unicode_length(connection):
    _, e = connection
    ed = Editor()
    ed.load(d.read_record(e))
    ed.slot_data["name"] = "😀" * 10
    with pytest.raises(ValueError, match="UTF-16"):
        ed.encoded()


def test_wireless_xinput_uses_logical_receiver_identity(connection):
    fake, endpoint = connection
    fake.report_pid = 0x6013
    fake.firmware = 106
    fake.pad = {"battery": 83, "firmware": 110, "edition": 1}
    info = d.inspect(endpoint)
    assert info["wireless"] and info["receiver"]["firmware"] == 106
    assert info["controller"] == fake.pad
    assert len(d.read_record(endpoint)[0]) == config.CFG_SIZE
    fake.pad = None
    assert d.inspect(endpoint)["controller"] is None
    with pytest.raises(OSError, match="waiting"):
        d.read_record(endpoint)
    assert all(cmd != 6 for cmd, *_ in fake.log)


def test_gamepad_input_without_config_endpoint():
    pad = d.Endpoint(0x6012, "1-3", "12", "", "/dev/input/event12")
    assert d.select_endpoint([pad]) is None
    assert d.input_endpoint([pad], None) == pad
    assert d.input_endpoint([pad, pad], None) is None
    idle = d.Endpoint(0x6013, "1-2", "1", "/test/receiver", "")
    assert d.input_endpoint([idle, pad], idle) == pad
    hybrid = d.Endpoint(
        0x0B05, "bt", "bt", "", "/test/input", "bluetooth", "8BitDo Hybrid", 0x045E
    )
    assert d.input_mode(hybrid) == "Hybrid gamepad + keyboard/mouse"


@pytest.mark.parametrize(
    "vid,pid,name,expected",
    [
        (0x2DC8, 0x6012, "8BitDo Ultimate 2", "Native HID / DInput"),
        (0x2DC8, 0x6012, "8BitDo Hybrid", "Hybrid gamepad + keyboard/mouse"),
        (0x045E, 0x0B05, "8BitDo Ultimate 2 Xbox", "Xbox Elite-compatible BLE"),
        (0x045E, 0x0B13, "8BitDo Ultimate 2 Xbox", "Xbox Series-compatible BLE"),
        (0x045E, 0x0B13, "8BitDo Hybrid", "Hybrid gamepad + keyboard/mouse"),
        (0x057E, 0x2069, "Pro Controller 2", "Switch-compatible BLE"),
        (0x057E, 0x2009, "Pro Controller", "Switch-compatible BLE"),
    ],
)
def test_bluetooth_personalities_are_input_only(
    monkeypatch, tmp_path, vid, pid, name, expected
):
    from ultimate2 import discovery
    from evdev import ecodes as ev

    root = tmp_path / "sys"
    hid = root / f"devices/virtual/misc/uhid/0005:{vid:04X}:{pid:04X}.0001"
    hid.mkdir(parents=True)
    bus = root / "bus/hid/devices"
    bus.mkdir(parents=True)
    (bus / hid.name).symlink_to(hid, target_is_directory=True)
    (hid / "uevent").write_text(f"HID_ID=0005:{vid:08X}:{pid:08X}\nHID_NAME={name}\n")
    source = hid / "input/input7"
    (source / "capabilities").mkdir(parents=True)
    (source / "capabilities/key").write_text(f"{1 << ev.BTN_GAMEPAD:x}")
    node = root / "class/input/event7"
    node.mkdir(parents=True)
    (node / "device").symlink_to(source, target_is_directory=True)
    # hid-generic creates one node per application collection. Pick the pad
    # even if the mouse/keyboard appear earlier in the directory listing.
    for number, code in ((5, ev.KEY_A), (6, ev.BTN_MOUSE)):
        other = hid / f"input/input{number}"
        (other / "capabilities").mkdir(parents=True)
        (other / "capabilities/key").write_text(f"{1 << code:x}")
        sibling = root / f"class/input/event{number}"
        sibling.mkdir(parents=True)
        (sibling / "device").symlink_to(other, target_is_directory=True)
    monkeypatch.setattr(discovery, "SYS", str(root))
    monkeypatch.setattr(discovery, "DEV", str(tmp_path / "dev"))
    endpoints = d.enumerate_usb()
    assert len(endpoints) == 1
    endpoint = endpoints[0]
    assert endpoint.transport == "bluetooth" and endpoint.input.endswith("/event7")
    assert not endpoint.path and d.select_endpoint(endpoints) is None
    assert d.input_mode(endpoint) == expected
    if vid == 0x045E:
        (hid / "uevent").write_text(
            f"HID_ID=0005:{vid:08X}:{pid:08X}\nHID_NAME=Xbox Wireless Controller\n"
        )
        assert not d.enumerate_usb()


def test_config_drain_does_not_wait_for_a_continuous_stream(monkeypatch):
    import os
    import select

    dev = d.ConfigDevice.__new__(d.ConfigDevice)
    dev.fd = 99
    reads = []
    monkeypatch.setattr(select, "select", lambda *args: ([99], [], []))
    monkeypatch.setattr(os, "read", lambda *args: reads.append(True) or bytes(34))
    dev._drain()
    assert len(reads) == 64


@pytest.mark.parametrize("fail", [False, True])
def test_rumble_releases_motor_and_effect(connection, monkeypatch, fail):
    from evdev import ecodes as ev
    import evdev
    import time

    _, endpoint = connection
    events = []

    class Pad:
        def __init__(self, path):
            assert path == endpoint.input

        def capabilities(self):
            return {ev.EV_FF: [ev.FF_RUMBLE]}

        def upload_effect(self, effect):
            assert effect.u.ff_rumble_effect.strong_magnitude > 0
            assert effect.u.ff_rumble_effect.weak_magnitude == 0
            return 7

        def write(self, *args):
            events.append(args)
            if fail and args[-1] == 1:
                raise OSError("output failed")

        def erase_effect(self, eid):
            events.append(("erase", eid))

        def close(self):
            events.append(("close",))

    monkeypatch.setattr(evdev, "InputDevice", Pad)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    if fail:
        with pytest.raises(OSError):
            d.test_rumble(endpoint, "left")
    else:
        d.test_rumble(endpoint, "left")
    assert events[-3:] == [(ev.EV_FF, 7, 0), ("erase", 7), ("close",)]


@pytest.mark.parametrize("changed", [False, True])
def test_application_hash_requires_two_matching_reads(connection, monkeypatch, changed):
    import u2w_read_flash as reader
    import hidraw
    from studio import firmware as fw

    _, endpoint = connection
    size = fw.boot.IMAGE_SIZE
    calls = []
    closed = []

    class Pad:
        def __init__(self, info, boot, timeout_ms):
            assert not boot

        def identify(self):
            return 0x6012

        def read(self, address, length):
            calls.append((address, length))
            offset = address - fw.boot.APP_START
            assert 0 <= offset < offset + length <= size
            return (
                b"a" if changed and len(calls) > ((size + 45) // 46) else b"b"
            ) * length

        def close(self):
            closed.append(True)

    monkeypatch.setattr(reader, "Pad", Pad)
    monkeypatch.setattr(
        hidraw,
        "enumerate",
        lambda vid: [dict(path=endpoint.path.encode(), serial_number="test")],
    )
    monkeypatch.setattr(fw, "identify_image", lambda image: "switch2")
    if changed:
        with pytest.raises(OSError, match="differ"):
            d.application_identity(endpoint, lambda _: None)
    else:
        result = d.application_identity(endpoint, lambda _: None)
        assert result["key"] == "switch2" and result["sha256"] == fw.boot.sha256(
            b"b" * size
        )
    assert closed == [True]


def test_dinput_rumble_matches_only_the_same_device_descriptor(monkeypatch, tmp_path):
    from ultimate2 import discovery

    root = tmp_path / "sys"
    usb = root / "bus/usb/devices/1-6"
    hid = usb / "1-6:1.0/0003:2DC8:6012"
    hid.mkdir(parents=True)
    node = root / "class/hidraw/hidraw7"
    node.mkdir(parents=True)
    (node / "device").symlink_to(hid, target_is_directory=True)
    (hid / "uevent").write_text("HID_ID=0003:00002DC8:00006012")
    (hid / "report_descriptor").write_bytes(
        bytes.fromhex("050f0970850515002564750895049102c0")
    )
    monkeypatch.setattr(discovery, "SYS", str(root))
    monkeypatch.setattr(discovery, "DEV", str(tmp_path / "dev"))
    endpoint = d.Endpoint(0x6012, "1-6", "1", "", "/test/gamepad")
    assert d.dinput_rumble_path(endpoint) == str(tmp_path / "dev/hidraw7")
    assert d.rumble_supported(endpoint)
    assert (
        d.dinput_rumble_path(d.Endpoint(0x6012, "1-7", "1", "", "/test/gamepad"))
        is None
    )
    (hid / "report_descriptor").write_bytes(b"no rumble output report")
    assert d.dinput_rumble_path(endpoint) is None


@pytest.mark.parametrize(
    "motor,left,right", [("left", 45, 0), ("right", 0, 45), ("both", 45, 45)]
)
@pytest.mark.parametrize("short_write", [False, True])
def test_dinput_rumble_sends_stop_even_after_short_write(
    monkeypatch, motor, left, right, short_write
):
    import os
    import time

    endpoint = d.Endpoint(0x6012, "1-6", "1", "", "/test/gamepad")
    monkeypatch.setattr(d, "enumerate_usb", lambda: (endpoint,))
    monkeypatch.setattr(d, "dinput_rumble_path", lambda ep: "/test/hidraw")
    monkeypatch.setattr(time, "sleep", lambda _: None)
    events = []

    def open_node(path, flags):
        assert path == "/test/hidraw"
        return 777

    def write(fd, data):
        assert fd == 777
        events.append(data)
        return 1 if short_write and len(events) == 1 else len(data)

    monkeypatch.setattr(os, "open", open_node)
    monkeypatch.setattr(os, "write", write)
    monkeypatch.setattr(os, "close", lambda fd: events.append(("closed", fd)))
    if short_write:
        with pytest.raises(OSError, match="completely"):
            d.test_rumble(endpoint, motor)
    else:
        d.test_rumble(endpoint, motor)
    assert events == [
        bytes((5, left, right, 0, 0)),
        bytes((5, 0, 0, 0, 0)),
        ("closed", 777),
    ]


@pytest.mark.parametrize("motor", ["left", "right", "both"])
@pytest.mark.parametrize("short_write", [False, True])
def test_elite_hybrid_rumble_uses_report_three_and_always_stops(
    monkeypatch, motor, short_write
):
    import os

    endpoint = d.Endpoint(
        0x0B05, "bt", "bt", "", "", "bluetooth", "8BitDo Hybrid", 0x045E
    )
    monkeypatch.setattr(d, "enumerate_usb", lambda: (endpoint,))
    monkeypatch.setattr(d, "dinput_rumble_path", lambda e: None)
    monkeypatch.setattr(d, "hybrid_rumble_path", lambda e: "/test/hidraw")
    monkeypatch.setattr(d.time, "sleep", lambda _: None)
    monkeypatch.setattr(os, "open", lambda *args: 777)
    monkeypatch.setattr(os, "close", lambda fd: None)
    packets = []

    def write(fd, data):
        assert fd == 777
        packets.append(data)
        return 1 if short_write and len(packets) == 1 else len(data)

    monkeypatch.setattr(os, "write", write)
    if short_write:
        with pytest.raises(OSError, match="completely"):
            d.test_rumble(endpoint, motor)
    else:
        d.test_rumble(endpoint, motor)
    assert packets == [
        bytes(
            (
                3,
                15,
                0,
                0,
                45 if motor in ("left", "both") else 0,
                45 if motor in ("right", "both") else 0,
                255,
                0,
                1,
            )
        ),
        bytes((3, 15, 0, 0, 0, 0, 0, 0, 1)),
    ]


def test_elite_hybrid_rumble_rejects_the_keyboard_mouse_service(monkeypatch, tmp_path):
    from pathlib import Path
    import re
    from ultimate2 import discovery

    root = tmp_path / "sys"
    hid = root / "devices/virtual/misc/uhid/0005:045E:0B05.1234"
    hid.mkdir(parents=True)
    raw = root / "class/hidraw/hidraw9"
    raw.mkdir(parents=True)
    (raw / "device").symlink_to(hid, target_is_directory=True)
    source = (
        Path(__file__).resolve().parents[1] / "controller/hybrid/alpha/hid.c"
    ).read_text()

    def descriptor(name):
        text = source.split(f"const uint8_t {name}[] = {{", 1)[1].split("};", 1)[0]
        return bytes(int(v, 16) for v in re.findall(r"0x[0-9a-f]+", text))

    monkeypatch.setattr(discovery, "SYS", str(root))
    monkeypatch.setattr(discovery, "DEV", str(tmp_path / "dev"))
    endpoint = d.Endpoint(
        0x0B05, hid.name, hid.name, "", "", "bluetooth", "8BitDo Hybrid", 0x045E
    )
    (hid / "report_descriptor").write_bytes(descriptor("ha_report_map"))
    assert d.hybrid_rumble_path(endpoint) == str(tmp_path / "dev/hidraw9")
    (hid / "report_descriptor").write_bytes(descriptor("ha_aux_map"))
    assert d.hybrid_rumble_path(endpoint) is None


def test_hybrid_bluetooth_rumble_requires_new_exact_descriptor(monkeypatch, tmp_path):
    from pathlib import Path
    import re
    from ultimate2 import discovery

    root = tmp_path / "sys"
    hid = root / "devices/virtual/misc/uhid/0005:2DC8:6012.1234"
    hid.mkdir(parents=True)
    raw = root / "class/hidraw/hidraw9"
    raw.mkdir(parents=True)
    (raw / "device").symlink_to(hid, target_is_directory=True)
    descriptor = bytes.fromhex(
        (Path(__file__).parent / "fixtures/hybrid-native-report-map.hex").read_text()
    )
    (hid / "report_descriptor").write_bytes(descriptor)
    monkeypatch.setattr(discovery, "SYS", str(root))
    monkeypatch.setattr(discovery, "DEV", str(tmp_path / "dev"))
    endpoint = d.Endpoint(
        0x6012, hid.name, hid.name, "", "/test/input", "bluetooth", "8BitDo Hybrid"
    )
    assert d.hybrid_rumble_path(endpoint) == str(tmp_path / "dev/hidraw9")
    (hid / "report_descriptor").write_bytes(descriptor + b"\x00")
    assert d.hybrid_rumble_path(endpoint) is None
    (hid / "report_descriptor").write_bytes(
        bytes(113)
    )  # Original native is not enough.
    assert d.hybrid_rumble_path(endpoint) is None


@pytest.mark.parametrize("active", [False, True])
def test_delete_profile_draft_then_save_and_reuse(connection, active):
    from types import SimpleNamespace

    fake, endpoint = connection
    doc = config.decode(bytes(fake.cfg))
    for i in range(3):
        doc = config.default_slot(doc, i, f"Saved {i + 1}")
    doc["cur_slot"] = 1 if active else 0
    raw, _ = config.encode(doc, bytes(fake.cfg))
    raw = bytearray(raw)
    raw[762] = 0xA5  # Unmodelled padding inside this slot must be preserved.
    raw = bytes(raw)
    fake.cfg[:] = raw
    fake.pending[:] = raw
    editor = Editor()
    editor.load((raw, 2))
    editor.slot = 1
    editor.delete(SimpleNamespace(confirm=lambda *_: False, render=lambda: None))
    assert editor.encoded()[1] == [] and bytes(fake.cfg) == raw
    editor.delete(SimpleNamespace(confirm=lambda *_: True, render=lambda: None))
    wanted, changes = editor.encoded()
    assert bytes(fake.cfg) == raw  # No write simply by deleting in the draft.
    assert "Delete Profile 2" in editor.review_changes(changes)
    assert len(editor.review_changes(changes).splitlines()) == (2 if active else 1)
    result = d.write_record(endpoint, raw, wanted)
    after = config.decode(result)
    assert after["slots"][1]["flag"] == "off" and after["slots"][1]["name"] == ""
    assert after["slots"][0] == config.decode(raw)["slots"][0]
    assert after["slots"][2] == config.decode(raw)["slots"][2]
    assert after["cur_slot"] == (3 if active else 0) and result[762] == 0xA5
    editor.load((result, 2))
    editor.reset(SimpleNamespace(render=lambda: None))
    recreated, _ = editor.encoded()
    assert config.decode(recreated)["slots"][1]["flag"] == "enabled"
    assert config.decode(recreated)["slots"][1]["led_dynamic"]["color"] == "#260032"


def test_deleting_unsaved_new_profile_cancels_creation(connection):
    from types import SimpleNamespace

    _, endpoint = connection
    editor = Editor()
    editor.load(d.read_record(endpoint))
    editor.slot = 2
    ui = SimpleNamespace(confirm=lambda *_: True, render=lambda: None)
    editor.reset(ui)
    assert editor.has_draft()
    editor.delete(ui)
    assert not editor.has_draft() and editor.encoded()[1] == []


@pytest.mark.parametrize('available', [False, True])
def test_denied_raw_motor_access_uses_ff_only_before_any_report(monkeypatch, available):
    import os
    endpoint = d.Endpoint(0x0B05, 'bt', 'bt', '', '/test/gamepad', 'bluetooth', '8BitDo Hybrid', 0x045E)
    monkeypatch.setattr(d, 'enumerate_usb', lambda: (endpoint,))
    monkeypatch.setattr(d, 'dinput_rumble_path', lambda _: None)
    monkeypatch.setattr(d, 'hybrid_rumble_path', lambda _: '/test/hidraw')
    monkeypatch.setattr(os, 'open', lambda *a: (_ for _ in ()).throw(PermissionError('denied')))
    monkeypatch.setattr(os, 'write', lambda *a: pytest.fail('raw output sent'))
    monkeypatch.setattr(d, '_force_feedback_supported', lambda _: available)
    called = []
    monkeypatch.setattr(d, '_test_force_feedback', lambda *a: called.append(a))
    if available:
        d.test_rumble(endpoint, 'both')
        assert called == [(endpoint, 'both')]
    else:
        with pytest.raises(d.RumbleAccessDenied, match='install-device-rules'):
            d.test_rumble(endpoint, 'both')
        assert not called


def test_partial_raw_motor_write_never_starts_another_backend(monkeypatch):
    import os
    endpoint = d.Endpoint(0x0B05, 'bt', 'bt', '', '/test/gamepad', 'bluetooth', '8BitDo Hybrid', 0x045E)
    monkeypatch.setattr(d, 'enumerate_usb', lambda: (endpoint,))
    monkeypatch.setattr(d, 'dinput_rumble_path', lambda _: None)
    monkeypatch.setattr(d, 'hybrid_rumble_path', lambda _: '/test/hidraw')
    monkeypatch.setattr(os, 'open', lambda *a: 777)
    monkeypatch.setattr(os, 'close', lambda *a: None)
    monkeypatch.setattr(d, '_force_feedback_supported', lambda _: pytest.fail('FF attempted after raw output'))
    packets = []
    def write(fd, data):
        packets.append(data)
        if len(packets) == 1:
            raise PermissionError('write denied after opening')
        return len(data)
    monkeypatch.setattr(os, 'write', write)
    with pytest.raises(PermissionError):
        d.test_rumble(endpoint, 'both')
    assert len(packets) == 2 and packets[-1][4:6] == bytes(2)


@pytest.mark.parametrize("name", ["8BitDo Hybrid", "8BitDo Ultimate 2 Xbox"])
def test_series_gamepad_rumble_uses_exact_descriptor_and_report3(monkeypatch, tmp_path, name):
    from pathlib import Path
    from ultimate2 import discovery
    root = tmp_path / "sys"
    hid = root / "devices/virtual/misc/uhid/0005:045E:0B13.1234"
    hid.mkdir(parents=True)
    raw = root / "class/hidraw/hidraw9"
    raw.mkdir(parents=True)
    (raw / "device").symlink_to(hid, target_is_directory=True)
    descriptor = bytes.fromhex((Path(__file__).resolve().parents[1] / "controller/hybrid/windows/series-map.hex").read_text())
    (hid / "report_descriptor").write_bytes(descriptor)
    monkeypatch.setattr(discovery, "SYS", str(root))
    monkeypatch.setattr(discovery, "DEV", str(tmp_path / "dev"))
    endpoint = d.Endpoint(0x0B13, hid.name, hid.name, "", "", "bluetooth", name, 0x045E)
    assert d.hybrid_rumble_path(endpoint) == str(tmp_path / "dev/hidraw9")
    monkeypatch.setattr(d, "enumerate_usb", lambda: (endpoint,))
    sent = []
    monkeypatch.setattr(d, "test_dinput_rumble", lambda path, motor, **kw: sent.append((motor, kw)))
    d.test_rumble(endpoint, "both")
    assert sent == [("both", {"elite": True})]
    (hid / "report_descriptor").write_bytes(descriptor[:-1] + b"\x00")
    assert d.hybrid_rumble_path(endpoint) is None
