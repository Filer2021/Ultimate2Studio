"""Version 1 wired management channel for Studio controller firmware."""

from contextlib import contextmanager
from dataclasses import dataclass
import binascii
import os
from pathlib import Path
import select
import time

from ultimate2 import discovery
from . import device

MAGIC = b"U2S"
PROTOCOL = 1
IDENTITY, GET_24G, SET_24G = 1, 2, 3
USB_XINPUT, USB_DINPUT, READ_24G, WRITE_24G = 1, 2, 4, 8
MODES = {0: "XInput", 1: "DInput", 2: "Switch"}
ERRORS = {
    1: "Firmware uses a different management protocol version.",
    2: "Firmware rejected the command length or reserved fields.",
    3: "Firmware does not implement this command.",
    4: "Firmware rejected the requested mode.",
    5: "The saved mode changed. Read preferences again before saving.",
    6: "The preference could not be saved. Read it again before retrying.",
    7: "Firmware rejected a damaged command packet.",
}


@dataclass(frozen=True)
class Identity:
    version: str
    variant: str
    capabilities: int
    build_id: str


@dataclass(frozen=True)
class Preferences:
    identity: Identity
    mode: int | None


def packet(command, token, payload=b""):
    if not 0 <= command <= 255 or not 0 <= token <= 255 or len(payload) > 53:
        raise ValueError("Invalid Studio management request.")
    report = bytearray(64)
    report[:9] = (
        bytes((0x81,)) + MAGIC + bytes((PROTOCOL, command, token, len(payload), 0))
    )
    report[9 : 9 + len(payload)] = payload
    report[62:] = binascii.crc_hqx(report[:62], 0xFFFF).to_bytes(2, "little")
    return bytes(report)


def response(report, command, token):
    if (
        len(report) != 64
        or report[:4] != b"\x02" + MAGIC
        or report[5:7] != bytes((command, token))
    ):
        return None
    if binascii.crc_hqx(report[:62], 0xFFFF) != int.from_bytes(report[62:], "little"):
        raise IOError("Damaged Studio management response.")
    if report[4] != PROTOCOL:
        raise ValueError("The firmware's management protocol is unsupported.")
    length = report[7]
    if length > 53 or any(report[9 + length : 62]):
        raise IOError("Malformed Studio management response.")
    if report[8]:
        raise IOError(ERRORS.get(report[8], "Unknown Studio management error."))
    return report[9 : 9 + length]


def identity(payload):
    if len(payload) != 15 or payload[0] != 1 or payload[5] not in (1, 2, 3):
        raise ValueError("Unsupported Studio controller model or identity record.")
    major, minor, patch, development = payload[1:5]
    version = f"{major}.{minor}.{patch}" + (
        f"-dev.{development}" if development else ""
    )
    if payload[5] == 3:
        stage = "beta" if development & 0x80 else "alpha"
        number = development & 0x7F
        version = f"{major}.{minor}.{patch}" + (
            f"-{stage}.{number}" if development else ""
        )
    return Identity(
        version,
        "Hybrid BLE" if payload[5] == 3 else f"Switch {payload[5]} BLE",
        payload[6],
        payload[7:15].hex(),
    )


def path_for(endpoint):
    """Recognize only vendor configuration reports on this particular USB device."""
    if endpoint is None or endpoint.pid not in (0x310B, 0x6012):
        return None
    usb = (Path(discovery.SYS) / "bus/usb/devices" / endpoint.port).resolve()
    candidates = []
    for node in (Path(discovery.SYS) / "class/hidraw").glob("hidraw*"):
        hid = (node / "device").resolve()
        if not hid.is_relative_to(usb):
            continue
        try:
            expected = f"HID_ID=0003:00002DC8:0000{endpoint.pid:04X}"
            if expected not in (hid / "uevent").read_text().upper():
                continue
            desc = (hid / "report_descriptor").read_bytes()
            # Controller wired DInput descriptor has both vendor report IDs.
            # The stock Wireless receiver DInput descriptor has neither.
            vendor = desc[:3] in discovery.CONFIG_DESCRIPTORS
            wired_d = (
                b"\x85\x02\x09\x02\x75\x08\x95\x3f\x81\x03" in desc
                and b"\x85\x81\x09\x03\x75\x08\x95\x3f\x91\x83" in desc
            )
            if (endpoint.pid == 0x310B and vendor) or (
                endpoint.pid == 0x6012 and wired_d
            ):
                candidates.append(str(Path(discovery.DEV) / node.name))
        except OSError:
            continue
    return candidates[0] if len(candidates) == 1 else None


class Channel:
    def __init__(self, fd):
        self.fd = fd
        self.token = int.from_bytes(os.urandom(1), "little")

    def query(self, command, payload=b"", *, optional=False):
        self.token = (self.token + 1) & 255
        token = self.token
        # Bounded draining is necessary on DInput with continuous input reports.
        for _ in range(64):
            if not select.select([self.fd], [], [], 0)[0]:
                break
            if not os.read(self.fd, 64):
                raise IOError("The controller disconnected.")
        raw = packet(command, token, payload)
        if os.write(self.fd, raw) != len(raw):
            raise IOError("The management command was not completely sent.")
        end = time.monotonic() + (1.5 if command in (SET_24G, 7, 9, 12) else 0.4)
        while (left := end - time.monotonic()) > 0:
            if not select.select([self.fd], [], [], left)[0]:
                break
            report = os.read(self.fd, 64)
            if not report:
                raise IOError("The controller disconnected.")
            answer = response(report, command, token)
            if answer is not None:
                return answer
        if optional:
            return None
        raise IOError(
            "No management response. Reconnect USB and read preferences before retrying."
        )


@contextmanager
def session(endpoint):
    if endpoint not in device.enumerate_usb():
        raise ValueError("The USB connection changed. Refresh the controller.")
    path = path_for(endpoint)
    if not path:
        raise ValueError(
            "Connect the controller directly by USB to use Studio firmware preferences."
        )
    input_fd = None
    fd = None
    try:
        if endpoint.input:
            input_fd = os.open(endpoint.input, os.O_RDONLY | os.O_NONBLOCK)
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        yield Channel(fd)
    finally:
        if fd is not None:
            os.close(fd)
        if input_fd is not None:
            os.close(input_fd)


def read(channel, *, optional=False):
    raw = channel.query(IDENTITY, optional=optional)
    if raw is None:
        return None
    info = identity(raw)
    mode = None
    if info.capabilities & READ_24G:
        answer = channel.query(GET_24G)
        if len(answer) != 1 or answer[0] not in MODES:
            raise IOError("Invalid saved 2.4 GHz mode received from firmware.")
        mode = answer[0]
    return Preferences(info, mode)


def read_preferences(endpoint):
    with session(endpoint) as channel:
        return read(channel, optional=True)


def write_preference(endpoint, expected, wanted):
    if type(wanted) is not int or wanted not in MODES or expected.mode not in MODES:
        raise ValueError("Unsupported 2.4 GHz preference.")
    with session(endpoint) as channel:
        current = read(channel)
        if current != expected:
            raise ValueError(
                "The controller build or saved mode changed. Read preferences again."
            )
        if not current.identity.capabilities & WRITE_24G:
            raise ValueError("This firmware does not support changing the saved mode.")
        if wanted != current.mode:
            answer = channel.query(SET_24G, bytes((current.mode, wanted)))
            if answer != bytes((wanted,)):
                raise IOError("The firmware did not confirm the requested mode.")
        verified = read(channel)
        if verified.identity != expected.identity or verified.mode != wanted:
            raise IOError("Preference readback differs. Read preferences again.")
        return verified
