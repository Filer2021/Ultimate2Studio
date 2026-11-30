"""Stock configuration transport and Linux enumeration."""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from ultimate2 import config, discovery
from ultimate2.device import Device
from ultimate2.protocol import THEMES


USB_NAMES = {
    0x310B: "XInput USB endpoint",
    0x6012: "DInput endpoint",
    0x6013: "2.4 GHz receiver",
    0x3208: "USB bootloader candidate",
    0x3107: "Idle receiver",
}
MODES = {0: "Switch", 1: "Android / DInput", 3: "Windows / XInput"}


@dataclass(frozen=True)
class Endpoint:
    pid: int
    port: str
    number: str
    path: str
    input: str


def enumerate_usb():
    channels = {
        Path(d).resolve(): (path, discovery.find_input_node(d) or "")
        for path, pid, d in discovery.find_devices()
        if pid in USB_NAMES
    }
    result = []
    for d in sorted(Path("/sys/bus/usb/devices").glob("*")):
        try:
            if (d / "idVendor").read_text().strip() != "2dc8":
                continue
            pid = int((d / "idProduct").read_text(), 16)
            if pid in USB_NAMES:
                path, node = channels.get(d.resolve(), ("", ""))
                result.append(Endpoint(pid, d.name, (d / "devnum").read_text().strip(), path, node))
        except (OSError, ValueError):
            continue
    return tuple(result)


def select_endpoint(endpoints):
    # A wired controller is preferred when its idle receiver is still plugged in.
    wired = [e for e in endpoints if e.path and e.pid in (0x310B, 0x6012)]
    choices = wired or [e for e in endpoints if e.path and e.pid == 0x6013]
    return choices[0] if len(choices) == 1 else None


@contextmanager
def session(endpoint, *, status_only=False):
    rows = enumerate_usb()
    if endpoint is None or endpoint not in rows or (not status_only and select_endpoint(rows) != endpoint):
        raise ValueError("The selected connection changed. Refresh the overview.")
    dev = Device(endpoint.path)
    try:
        if dev.pid != endpoint.pid:
            raise IOError("The config interface changed while opening.")
        yield dev
    finally:
        dev.close()


def receiver_info(endpoint):
    if endpoint.pid != 0x6013:
        raise ValueError("Expected a receiver status endpoint.")
    with session(endpoint, status_only=True) as dev:
        info = dev.info()
        return info if info and info["device_pid"] == 0x6013 else None


def inspect(endpoint):
    with session(endpoint) as dev:
        info = dev.info()
        receiver = endpoint.pid == 0x6013
        if not info or info["device_pid"] != (0x6013 if receiver else 0x6012):
            raise IOError("The configuration interface did not confirm the expected product ID.")
        pad = dev.pad_status() if receiver else info
        slot = dev.current_slot() if pad else None
        return dict(controller=pad, receiver=info if receiver else None, slot=slot)


def check_peer(dev, endpoint):
    info = dev.info()
    expected = 0x6013 if endpoint.pid == 0x6013 else 0x6012
    if not info or info["device_pid"] != expected or (endpoint.pid == 0x6013 and not dev.pad_status()):
        raise IOError("The controller did not answer. Power it on or connect it by USB.")


def read_record(endpoint):
    with session(endpoint) as dev:
        check_peer(dev, endpoint)
        return dev.read_config(), dev.get_theme()


def write_record(endpoint, original, wanted):
    if len(wanted) != config.CFG_SIZE or len(original) != config.CFG_SIZE:
        raise ValueError("Incorrect stock record length.")
    with session(endpoint) as dev:
        check_peer(dev, endpoint)
        if dev.read_config() != original:
            raise ValueError("The on-device profile changed. Reload it before applying edits.")
        span = config.changed_span(original, wanted)
        if span:
            try:
                dev.write_config(wanted, *span)
            except BaseException:
                try:
                    dev.report(True)
                except OSError:
                    pass
                raise
        result = dev.read_config()
        expected = bytearray(original)
        if span:
            start, end = span
            expected[start:end] = wanted[start:end]
        if not config.same(expected, result):
            raise IOError("Profile readback differs. Reload the controller configuration.")
        return result


def set_theme(endpoint, theme):
    if theme not in THEMES:
        raise ValueError("Unknown stock LED theme")
    with session(endpoint) as dev:
        check_peer(dev, endpoint)
        dev.set_theme(theme)
        if dev.get_theme() != theme:
            raise IOError("The controller did not confirm the selected lighting theme.")


def version(info):
    if not info:
        return "Unavailable"
    beta = info.get("beta", 0)
    return f"v{info['firmware'] / 100:.2f}" + (f" beta {beta}" if beta else "")
