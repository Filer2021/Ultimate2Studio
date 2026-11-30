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


@pytest.mark.parametrize("fail", [False, True])
def test_rumble_releases_motor_and_effect(connection, monkeypatch, fail):
    from evdev import ecodes as ev
    import evdev, time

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
    import u2w_read_flash as reader, hidraw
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
            return (b"a" if changed and len(calls) > ((size + 45) // 46) else b"b") * length

        def close(self):
            closed.append(True)

    monkeypatch.setattr(reader, "Pad", Pad)
    monkeypatch.setattr(
        hidraw, "enumerate", lambda vid: [dict(path=endpoint.path.encode(), serial_number="test")]
    )
    monkeypatch.setattr(fw, "identify_image", lambda image: "switch2")
    if changed:
        with pytest.raises(OSError, match="differ"):
            d.application_identity(endpoint, lambda _: None)
    else:
        result = d.application_identity(endpoint, lambda _: None)
        assert result["key"] == "switch2" and result["sha256"] == fw.boot.sha256(b"b" * size)
    assert closed == [True]
