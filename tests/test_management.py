from contextlib import contextmanager
import binascii
from dataclasses import replace
import os
import socket
import threading

import pytest
from studio import management as m, device


def reply(command, token, payload=b"", status=0):
    raw = bytearray(m.packet(command, token, payload))
    raw[0] = 2
    raw[8] = status
    raw[62:] = binascii.crc_hqx(raw[:62], 0xFFFF).to_bytes(2, "little")
    return bytes(raw)


def identity_payload():
    return bytes((1, 0, 1, 0, 1, 2, 15)) + bytes.fromhex("0123456789abcdef")


@pytest.mark.parametrize("development,version", [(9, "0.1.0-alpha.9"), (129, "0.1.0-beta.1"), (0, "0.1.0")])
def test_hybrid_identity_distinguishes_beta_without_changing_protocol(development, version):
    raw = bytes((1, 0, 1, 0, development, 3, 255)) + bytes.fromhex("0123456789abcdef")
    assert m.identity(raw).version == version
    assert m.identity(raw).variant == "Hybrid BLE"


def test_framing_and_responses():
    raw = m.packet(m.SET_24G, 83, b"\0\1")
    assert raw[:11] == bytes.fromhex("8155325301035302000001")
    assert len(raw) == 64 and not any(raw[11:62])
    assert binascii.crc_hqx(b"123456789", 0xFFFF) == 0x29B1
    assert m.response(reply(m.IDENTITY, 83, identity_payload()), m.IDENTITY, 83) == identity_payload()
    assert m.response(reply(m.IDENTITY, 82), m.IDENTITY, 83) is None
    assert m.response(b"\x01gamepad", m.IDENTITY, 83) is None
    damaged = bytearray(reply(m.GET_24G, 1, b"\0"))
    damaged[9] ^= 1
    with pytest.raises(OSError, match="Damaged"):
        m.response(damaged, m.GET_24G, 1)
    for code in m.ERRORS:
        with pytest.raises(OSError, match=m.ERRORS[code].split(".")[0]):
            m.response(reply(m.SET_24G, 3, status=code), m.SET_24G, 3)
    bad = bytearray(reply(m.IDENTITY, 1))
    bad[4] = 2
    bad[62:] = binascii.crc_hqx(bad[:62], 0xFFFF).to_bytes(2, "little")
    with pytest.raises(ValueError, match="unsupported"):
        m.response(bad, m.IDENTITY, 1)


def test_hid_channel_ignores_gamepad_and_stale_response():
    host, controller = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    received = []

    def serve():
        raw = controller.recv(64)
        received.append(raw)
        controller.send(b"\x01" + bytes(33))
        controller.send(reply(raw[5], (raw[6] - 1) & 255))
        controller.send(reply(raw[5], raw[6], identity_payload()))

    worker = threading.Thread(target=serve)
    worker.start()
    try:
        channel = m.Channel(host.fileno())
        assert channel.query(m.IDENTITY) == identity_payload()
        assert received[0] == m.packet(m.IDENTITY, channel.token)
    finally:
        worker.join(timeout=1)
        host.close()
        controller.close()


def test_discovery_requires_usb_reports_and_same_physical_device(monkeypatch, tmp_path):
    root = tmp_path / "sys"
    usb = root / "bus/usb/devices/1-6"
    hid = usb / "1-6:1.0/0003:2DC8:6012"
    hid.mkdir(parents=True)
    node = root / "class/hidraw/hidraw7"
    node.mkdir(parents=True)
    (node / "device").symlink_to(hid, target_is_directory=True)
    (hid / "uevent").write_text("HID_ID=0003:00002DC8:00006012")
    descriptor = bytes.fromhex("850209027508953f8103858109037508953f9183")
    (hid / "report_descriptor").write_bytes(descriptor)
    monkeypatch.setattr(m.discovery, "SYS", str(root))
    monkeypatch.setattr(m.discovery, "DEV", str(tmp_path / "dev"))
    endpoint = device.Endpoint(0x6012, "1-6", "1", "", "/test/gamepad")
    assert m.path_for(endpoint) == str(tmp_path / "dev/hidraw7")
    assert m.path_for(replace(endpoint, port="1-7")) is None
    (hid / "uevent").write_text("HID_ID=0005:00002DC8:00006012")
    assert m.path_for(endpoint) is None
    (hid / "uevent").write_text("HID_ID=0003:00002DC8:00006012")
    (hid / "report_descriptor").write_bytes(b"\x85\x05rumble only")
    assert m.path_for(endpoint) is None


@pytest.fixture
def connected(monkeypatch):
    class Controller:
        mode = 0
        calls = []
        payload = identity_payload()
        fail_save = False

        def query(self, command, payload=b"", **kwargs):
            self.calls.append((command, payload))
            if command == m.IDENTITY:
                return self.payload
            if command == m.GET_24G:
                return bytes((self.mode,))
            if command == m.SET_24G:
                assert payload[0] == self.mode
                if self.fail_save:
                    raise OSError("No management response")
                self.mode = payload[1]
                return bytes((self.mode,))
            pytest.fail("Unexpected command")

    channel = Controller()

    @contextmanager
    def session(endpoint):
        yield channel

    monkeypatch.setattr(m, "session", session)
    return channel


def test_mode_write_requires_same_build_and_state_then_readback(connected):
    state = m.read_preferences(None)
    assert state.identity == m.Identity("0.1.0-dev.1", "Switch 2 BLE", 15, "0123456789abcdef")
    result = m.write_preference(None, state, 1)
    assert result.mode == 1
    assert connected.calls[-3:] == [(m.SET_24G, b"\0\1"), (m.IDENTITY, b""), (m.GET_24G, b"")]
    with pytest.raises(ValueError, match="changed"):
        m.write_preference(None, state, 2)
    assert sum(command == m.SET_24G for command, _ in connected.calls) == 1
    connected.payload = identity_payload()[:-1] + b"\0"
    with pytest.raises(ValueError, match="changed"):
        m.write_preference(None, result, 2)
    assert sum(command == m.SET_24G for command, _ in connected.calls) == 1


def test_save_timeout_is_never_automatically_retried(connected):
    state = m.read_preferences(None)
    connected.fail_save = True
    with pytest.raises(OSError, match="No management response"):
        m.write_preference(None, state, 1)
    assert sum(command == m.SET_24G for command, _ in connected.calls) == 1


def test_capabilities_gate_writes(connected):
    connected.payload = bytes((1, 0, 1, 0, 1, 2, m.READ_24G)) + bytes(8)
    state = m.read_preferences(None)
    with pytest.raises(ValueError, match="does not support"):
        m.write_preference(None, state, 1)
    assert all(command != m.SET_24G for command, _ in connected.calls)


def test_session_closes_gamepad_when_hid_open_fails(monkeypatch):
    endpoint = device.Endpoint(0x310B, "1-6", "1", "/fake/hidraw", "/fake/event")
    monkeypatch.setattr(device, "enumerate_usb", lambda: (endpoint,))
    monkeypatch.setattr(m, "path_for", lambda _: "/fake/hidraw")
    closed = []

    def open_node(path, flags):
        if path.endswith("event"):
            return 99
        raise PermissionError("hidraw denied")

    monkeypatch.setattr(os, "open", open_node)
    monkeypatch.setattr(os, "close", lambda fd: closed.append(fd))
    with pytest.raises(PermissionError):
        with m.session(endpoint):
            pytest.fail("Session opened")
    assert closed == [99]
