"""Stock configuration transport and Linux enumeration."""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import select
import struct
import time

from ultimate2 import config, discovery
from ultimate2.device import Device
from ultimate2.protocol import THEMES


USB_NAMES = {
    0x310B: "XInput gamepad interface",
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
    transport: str = "usb"
    name: str = ""
    vid: int = 0x2DC8


def gamepad_input(usb_dir):
    """A joystick input under this USB device, excluding keyboard and mouse interfaces."""
    for node in sorted((Path(discovery.SYS) / "class/input").glob("event*")):
        parent = (node / "device").resolve()
        if not parent.is_relative_to(usb_dir):
            continue
        try:
            bits = (parent / "capabilities/key").read_text().split()
            mask = int("".join([bits[0], *(word.zfill(16) for word in bits[1:])]), 16)
        except (OSError, ValueError, IndexError):
            continue
        # BTN_JOYSTICK and BTN_GAMEPAD ranges in the Linux input ABI.
        if (mask >> 0x120) & 0xFFFFFFFF:
            return str(Path(discovery.DEV) / "input" / node.name)
    return ""


def wired_dinput_config_path(usb_dir):
    candidates = []
    for node in (Path(discovery.SYS) / "class/hidraw").glob("hidraw*"):
        hid = (node / "device").resolve()
        if not hid.is_relative_to(usb_dir):
            continue
        try:
            if (
                "HID_ID=0003:00002DC8:00006012"
                not in (hid / "uevent").read_text().upper()
            ):
                continue
            desc = (hid / "report_descriptor").read_bytes()
            if (
                b"\x85\x02\x09\x02\x75\x08\x95\x3f\x81\x03" in desc
                and b"\x85\x81\x09\x03\x75\x08\x95\x3f\x91\x83" in desc
            ):
                candidates.append(str(Path(discovery.DEV) / node.name))
        except OSError:
            continue
    return candidates[0] if len(candidates) == 1 else ""


def bluetooth_inputs():
    result = []
    for hid in sorted((Path(discovery.SYS) / "bus/hid/devices").glob("0005:*")):
        try:
            info = dict(
                line.split("=", 1)
                for line in (hid / "uevent").read_text().splitlines()
                if "=" in line
            )
            bus, vid, pid = (int(v, 16) for v in info["HID_ID"].split(":"))
            name = info.get("HID_NAME", "Bluetooth gamepad")
            known = (
                (vid, pid) == (0x2DC8, 0x6012)
                or (vid == 0x045E and pid in (0x0B05, 0x0B13) and "8bitdo" in name.lower())
                or (vid, pid) in ((0x057E, 0x2069), (0x057E, 0x2009))
            )
            node = gamepad_input(hid.resolve()) if known and bus == 5 else ""
            if known and bus == 5:
                result.append(
                    Endpoint(pid, hid.name, hid.name, "", node, "bluetooth", name, vid)
                )
        except (OSError, ValueError, KeyError):
            continue
    return result


def enumerate_usb():
    """USB configuration channels and input-only Bluetooth gamepads."""
    channels = {
        Path(d).resolve(): path
        for path, pid, d in discovery.find_devices()
        if pid in USB_NAMES
    }
    result = []
    for d in sorted((Path(discovery.SYS) / "bus/usb/devices").glob("*")):
        try:
            if (d / "idVendor").read_text().strip() != "2dc8":
                continue
            pid = int((d / "idProduct").read_text(), 16)
            if pid in USB_NAMES:
                usb_dir = d.resolve()
                path = channels.get(usb_dir, "")
                wired_d = pid == 0x6012 and bool(wired_dinput_config_path(usb_dir))
                node = gamepad_input(usb_dir) if pid in (0x310B, 0x6012, 0x6013) else ""
                result.append(
                    Endpoint(
                        pid,
                        d.name,
                        (d / "devnum").read_text().strip(),
                        path,
                        node,
                        name="Wired DInput" if wired_d else "",
                    )
                )
        except (OSError, ValueError):
            continue
    return tuple([*result, *bluetooth_inputs()])


class ConfigDevice(Device):
    """Bound upstream input draining even on an interface with continuous reports."""

    def _drain(self):
        # DInput streams gamepad reports on the same pipe; never wait for it to go idle.
        for _ in range(64):
            if not select.select([self.fd], [], [], 0)[0]:
                return
            if not os.read(self.fd, 64):
                raise IOError("The controller disconnected.")

    def select_stock_bank(self, mode):
        # Stock v1.10 0x11c10: this selects the destination of CMD_COMMIT;
        # it does not reload RAM or change the physical input/connection mode.
        if mode not in (1, 3):
            raise ValueError("This settings bank cannot be saved safely.")
        self.send(0x14, sub=mode)
        if self.recv(0x14) is None:
            raise IOError("The controller did not confirm the profile save bank.")


def select_endpoint(endpoints):
    # Gamepad endpoints take priority over an idle receiver. Either transport can expose 310b.
    gamepads = [e for e in endpoints if e.path and e.pid in (0x310B, 0x6012)]
    choices = gamepads or [e for e in endpoints if e.path and e.pid == 0x6013]
    return choices[0] if len(choices) == 1 else None


@contextmanager
def session(endpoint, *, status_only=False):
    rows = enumerate_usb()
    if (
        endpoint is None
        or endpoint not in rows
        or (not status_only and select_endpoint(rows) != endpoint)
    ):
        raise ValueError("The selected connection changed. Refresh the overview.")
    dev = ConfigDevice(endpoint.path)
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


def peer_status(dev, endpoint):
    info = dev.info()
    if not info:
        raise IOError("No reply from the configuration interface.")
    logical = info["device_pid"]
    if logical == 0x6013:
        return dev.pad_status(), info
    if logical == 0x6012 and endpoint.pid in (0x310B, 0x6012):
        return info, None
    raise IOError(
        f"Unexpected logical product ID 0x{logical:04x} on the configuration interface."
    )


def inspect(endpoint):
    with session(endpoint) as dev:
        pad, receiver = peer_status(dev, endpoint)
        slot = dev.current_slot() if pad else None
        return dict(
            controller=pad, receiver=receiver, wireless=receiver is not None, slot=slot
        )


def check_peer(dev, endpoint):
    pad, _ = peer_status(dev, endpoint)
    if not pad:
        raise IOError(
            "The receiver is waiting for the controller. Wake it or connect its USB cable."
        )


def input_endpoint(endpoints, selected):
    if selected and selected.input:
        return selected
    candidates = [e for e in endpoints if e.input]
    return candidates[0] if len(candidates) == 1 else None


def input_mode(endpoint):
    if endpoint is None:
        return "Unavailable"
    if endpoint.transport == "bluetooth" and "8bitdo hybrid" in endpoint.name.lower():
        return "Hybrid gamepad + keyboard/mouse"
    if endpoint.vid == 0x045E:
        return "Xbox Series-compatible BLE" if endpoint.pid == 0x0B13 else "Xbox Elite-compatible BLE"
    if endpoint.vid == 0x057E:
        return "Switch-compatible BLE"
    return "Native HID / DInput" if endpoint.pid == 0x6012 else "XInput"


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
            raise ValueError(
                "The on-device profile changed. Reload it before applying edits."
            )
        span = config.changed_span(original, wanted)
        if span:
            mode = struct.unpack_from("<H", original, 16)[0]
            if struct.unpack_from("<H", wanted, 16)[0] != mode:
                raise ValueError(
                    "Import profiles into the loaded settings bank; do not change its mode."
                )
            dev.select_stock_bank(mode)
            if dev.read_config() != original:
                raise ValueError(
                    "The on-device profile changed while selecting its save bank. Reload it."
                )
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
            raise IOError(
                "Profile readback differs. Reload the controller configuration."
            )
        return result


def set_theme(endpoint, theme):
    if theme not in THEMES:
        raise ValueError("Unknown stock LED theme")
    with session(endpoint) as dev:
        check_peer(dev, endpoint)
        # Profile application and the LED peer share one asynchronous UART
        # retry/callback slot. Allow the preceding save to settle, then avoid
        # rewriting an already selected effect (common for color-only saves).
        time.sleep(0.15)
        current = dev.get_theme()
        if current is None:
            time.sleep(0.15)
            current = dev.get_theme()
        if current == theme:
            return
        write_error = None
        try:
            dev.set_theme(theme)
        except OSError as exc:
            if exc.errno is not None:
                raise  # A real transport failure is not a missing protocol ACK.
            write_error = exc
        # The USB ACK is sent before the LED peer finishes. An immediate read
        # can replace the write's retry descriptor. Pace read-only confirmation
        # and tolerate a lost ACK if the requested state is actually read back.
        # Never repeat SET_THEME or commit profile data during verification.
        deadline = time.monotonic() + 3.0
        time.sleep(0.15)
        while True:
            if dev.get_theme() == theme:
                return
            if time.monotonic() >= deadline:
                raise IOError(
                    "The controller did not confirm the selected lighting theme. "
                    "The effect may already be applied; reload to check it."
                ) from write_error
            time.sleep(0.15)


def version(info):
    if not info:
        return "Unavailable"
    beta = info.get("beta", 0)
    return f"v{info['firmware'] / 100:.2f}" + (f" beta {beta}" if beta else "")


def dinput_rumble_path(endpoint):
    """Find report 0x05 on this Wireless controller's own DInput USB interface."""
    if endpoint is None or endpoint.pid != 0x6012:
        return None
    usb = (Path(discovery.SYS) / "bus/usb/devices" / endpoint.port).resolve()
    expected = b"\x05\x0f\x09\x70\x85\x05\x15\x00\x25\x64\x75\x08\x95\x04\x91\x02"
    candidates = []
    for node in (Path(discovery.SYS) / "class/hidraw").glob("hidraw*"):
        hid = (node / "device").resolve()
        if not hid.is_relative_to(usb):
            continue
        try:
            if "HID_ID=0003:00002DC8:00006012" not in (hid / "uevent").read_text():
                continue
            if expected in (hid / "report_descriptor").read_bytes():
                candidates.append(str(Path(discovery.DEV) / node.name))
        except OSError:
            continue
    return candidates[0] if len(candidates) == 1 else None


def hybrid_rumble_path(endpoint):
    """Only corrected Hybrid's exact descriptor permits this Bluetooth test.

    Old/native 2dc8:6012 alone is insufficient: alpha.3-.5 have a bad callback.
    """
    if (
        endpoint is None
        or endpoint.transport != "bluetooth"
        or (endpoint.vid, endpoint.pid) not in ((0x2DC8, 0x6012), (0x045E, 0x0B05), (0x045E, 0x0B13))
    ):
        return None
    marker = bytes.fromhex("750895028103190029a4150026a400750895068100")
    candidates = []
    for node in (Path(discovery.SYS) / "class/hidraw").glob("hidraw*"):
        hid = (node / "device").resolve()
        if hid.name != endpoint.port:
            continue
        try:
            desc = (hid / "report_descriptor").read_bytes()
            if (
                (endpoint.vid, endpoint.pid) == (0x2DC8, 0x6012)
                and len(desc) == 198
                and marker in desc
                and bytes.fromhex("8505150026ff00750895049102") in desc
            ):
                candidates.append(str(Path(discovery.DEV) / node.name))
            elif (
                (endpoint.vid, endpoint.pid) == (0x045E, 0x0B05)
                and "8bitdo hybrid" in endpoint.name.lower()
                and len(desc) == 113
                and bytes.fromhex("85030970750895089102") in desc
                and b"\x09\x06\xa1\x01" not in desc
                and b"\x09\x02\xa1\x01" not in desc
            ):
                # Only the separate, gamepad-only Elite HID service. The
                # keyboard/mouse service has a different 98-byte descriptor.
                candidates.append(str(Path(discovery.DEV) / node.name))
            elif (
                (endpoint.vid, endpoint.pid) == (0x045E, 0x0B13)
                and "8bitdo" in endpoint.name.lower()
                and hashlib.sha256(desc).hexdigest()
                == "ed6f0bdd7b7646ccd67048596b986c3a2f93262a736596052d4df4d243452a38"
            ):
                # Exact owner-tested Series gamepad service. The separate
                # keyboard/mouse descriptor is never a rumble output target.
                candidates.append(str(Path(discovery.DEV) / node.name))
        except OSError:
            continue
    return candidates[0] if len(candidates) == 1 else None


class RumbleAccessDenied(PermissionError):
    """Only opening the raw node failed; no motor report has been sent."""


def test_dinput_rumble(path, motor, *, elite=False):
    import os
    import time

    left = 45 if motor in ("left", "both") else 0
    right = 45 if motor in ("right", "both") else 0
    report = (
        bytes((3, 15, 0, 0, left, right, 255, 0, 1))
        if elite
        else bytes((5, left, right, 0, 0))
    )
    try:
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    except PermissionError as exc:
        raise RumbleAccessDenied(
            f"Studio cannot open {path} for vibration. Install the updated device rules "
            "with sudo ./scripts/install-device-rules, then reconnect the controller. "
            "Run Studio as your normal user."
        ) from exc
    try:
        if os.write(fd, report) != len(report):
            raise IOError("The DInput vibration report was not completely sent.")
        time.sleep(0.35)
    finally:
        try:
            stop = (
                bytes((3, 15, 0, 0, 0, 0, 0, 0, 1)) if elite else bytes((5, 0, 0, 0, 0))
            )
            if os.write(fd, stop) != len(stop):
                raise IOError(
                    "The DInput stop-vibration report was not completely sent."
                )
        finally:
            os.close(fd)


def rumble_supported(endpoint):
    from evdev import InputDevice, ecodes as ev

    if dinput_rumble_path(endpoint) or hybrid_rumble_path(endpoint):
        return True
    if endpoint is None or not endpoint.input:
        return False
    try:
        pad = InputDevice(endpoint.input)
        try:
            return ev.FF_RUMBLE in pad.capabilities().get(ev.EV_FF, [])
        finally:
            pad.close()
    except OSError:
        return False


def test_rumble(endpoint, motor):
    if motor not in ("left", "right", "both"):
        raise ValueError("Unknown vibration motor")
    if endpoint not in enumerate_usb():
        raise ValueError("The gamepad connection changed. Refresh and try again.")
    hid_path = dinput_rumble_path(endpoint) or hybrid_rumble_path(endpoint)
    if hid_path:
        try:
            test_dinput_rumble(
                hid_path, motor, elite=endpoint.vid == 0x045E and endpoint.pid in (0x0B05, 0x0B13)
            )
            return
        except RumbleAccessDenied:
            if not endpoint.input or not _force_feedback_supported(endpoint):
                raise
            # A denied raw-node open sent no output. The kernel gamepad's
            # existing FF path can still be accessible, as it is to Steam.
    _test_force_feedback(endpoint, motor)


def _force_feedback_supported(endpoint):
    from evdev import InputDevice, ecodes as ev

    try:
        pad = InputDevice(endpoint.input)
        try:
            return ev.FF_RUMBLE in pad.capabilities().get(ev.EV_FF, [])
        finally:
            pad.close()
    except OSError:
        return False


def _test_force_feedback(endpoint, motor):
    from evdev import InputDevice, ecodes as ev, ff
    import time

    pad = InputDevice(endpoint.input)
    effect_id = None
    try:
        if ev.FF_RUMBLE not in pad.capabilities().get(ev.EV_FF, []):
            raise ValueError(
                "The current input mode has no Linux vibration test interface."
            )
        strong = 30000 if motor in ("left", "both") else 0
        weak = 30000 if motor in ("right", "both") else 0
        effect = ff.Effect(
            ev.FF_RUMBLE,
            -1,
            0,
            ff.Trigger(0, 0),
            ff.Replay(350, 0),
            ff.EffectType(ff_rumble_effect=ff.Rumble(strong, weak)),
        )
        effect_id = pad.upload_effect(effect)
        pad.write(ev.EV_FF, effect_id, 1)
        time.sleep(0.45)
    finally:
        try:
            if effect_id is not None:
                try:
                    pad.write(ev.EV_FF, effect_id, 0)
                finally:
                    pad.erase_effect(effect_id)
        finally:
            pad.close()


def application_identity(endpoint, log=print):
    """Read the controller's application twice through the audited upstream read-only protocol."""
    import hidraw
    import u2w_read_flash as reader
    from . import firmware as fw

    with session(endpoint) as dev:
        controller, receiver = peer_status(dev, endpoint)
        if receiver or not controller:
            raise ValueError(
                "Connect the controller directly by USB to verify its installed image."
            )
        reader.hid = hidraw
        candidates = [
            item
            for item in hidraw.enumerate(0x2DC8)
            if item["path"] == endpoint.path.encode()
        ]
        if len(candidates) != 1:
            raise ValueError("The wired configuration interface changed.")
        pad = reader.Pad(candidates[0], boot=False, timeout_ms=2000)
        try:
            if pad.identify() != 0x6012:
                raise ValueError(
                    "The read protocol did not confirm the Wireless controller identity."
                )
            images = []
            for phase in ("Reading installed firmware", "Verifying installed firmware"):
                image = bytearray()
                for offset in range(0, fw.boot.IMAGE_SIZE, reader.MAX_CHUNK):
                    size = min(reader.MAX_CHUNK, fw.boot.IMAGE_SIZE - offset)
                    image.extend(pad.read(fw.boot.APP_START + offset, size))
                    if (
                        offset % (reader.MAX_CHUNK * 256) == 0
                        or len(image) == fw.boot.IMAGE_SIZE
                    ):
                        log(f"{phase} · {len(image)} / {fw.boot.IMAGE_SIZE} bytes")
                images.append(bytes(image))
            if images[0] != images[1]:
                raise IOError("The two firmware reads differ. Reconnect and try again.")
            digest = fw.boot.sha256(images[0])
            try:
                key = fw.identify_image(images[0])
                name = fw.NAMES[key]
            except ValueError:
                key = ""
                name = "Unrecognized application image"
            from datetime import datetime, timezone

            return dict(
                key=key,
                name=name,
                sha256=digest,
                verified_at=datetime.now(timezone.utc).isoformat(),
                serial=candidates[0].get("serial_number") or "",
                method="Two matching application reads over wired USB",
            )
        finally:
            pad.close()
