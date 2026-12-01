"""Bounded Hybrid alpha profile codec and direct-USB transactions. No automatic writes."""

import json
import secrets
import struct
from dataclasses import dataclass
from datetime import datetime, timezone

from . import firmware as fw
from . import management as m

BUTTONS = (
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
    "LT",
    "RT",
    "L3",
    "R3",
    "Minus / Select",
    "Plus / Start",
    "Star",
    "Home",
    "D-pad up",
    "D-pad down",
    "D-pad left",
    "D-pad right",
    "PR",
    "PL",
    "L4",
    "R4",
    "Left stick up",
    "Left stick down",
    "Left stick left",
    "Left stick right",
    "Right stick up",
    "Right stick down",
    "Right stick left",
    "Right stick right",
)
KINDS = ("Keep original", "Gamepad button", "Keyboard key", "Mouse button", "Disabled")
MOUSE = ("Left click", "Right click", "Middle click", "Back", "Forward")
KEYS = {
    0: "Modifier only",
    0x28: "Enter",
    0x29: "Escape",
    0x2A: "Backspace",
    0x2B: "Tab",
    0x2C: "Space",
    0x4F: "Right arrow",
    0x50: "Left arrow",
    0x51: "Down arrow",
    0x52: "Up arrow",
    0x49: "Insert",
    0x4A: "Home",
    0x4B: "Page up",
    0x4C: "Delete",
    0x4D: "End",
    0x4E: "Page down",
    0x39: "Caps Lock",
}
KEYS.update({4 + i: chr(65 + i) for i in range(26)})
KEYS.update({0x1E + i: str((i + 1) % 10) for i in range(10)})
KEYS.update({0x3A + i: f"F{i + 1}" for i in range(12)})
KEYS.update(
    {
        0xE0 + i: name
        for i, name in enumerate(
            (
                "Left Ctrl",
                "Left Shift",
                "Left Alt",
                "Left Super",
                "Right Ctrl",
                "Right Shift",
                "Right Alt",
                "Right Super",
            )
        )
    }
)
KEYS.update(
    {
        0x2D: "-",
        0x2E: "=",
        0x2F: "[",
        0x30: "]",
        0x31: "\\",
        0x33: ";",
        0x34: "'",
        0x35: "`",
        0x36: ",",
        0x37: ".",
        0x38: "/",
    }
)
MODIFIERS = {
    0: "None",
    1: "Ctrl",
    2: "Shift",
    4: "Alt",
    8: "Super",
    3: "Ctrl + Shift",
    5: "Ctrl + Alt",
    6: "Alt + Shift",
    7: "Ctrl + Alt + Shift",
}


@dataclass(frozen=True)
class Snapshot:
    identity: m.Identity
    crc: int
    initial: int
    active: int
    profiles: tuple[bytes, ...]
    schema: int = 2
    quick_profiles: tuple[bytes, ...] = ()
    quick_activation: tuple[int, ...] = (0, 0, 0)
    lighting: tuple[bytes, ...] = ()
    onboard: bytes | None = None
    onboard_theme: int | None = None


def default_lighting():
    return bytes(128)


def factory_lighting():
    flag = 0x20200911
    raw = bytearray(
        struct.pack("<III", flag, 0x260032, 0x084E50)
        + struct.pack("<IIIB3x", flag, 0xCC6200, 0xCC0000, 7)
        + struct.pack("<I24I", flag, *([0x7E3200] * 24))
    )
    raw[25] = 2
    return bytes(raw)


def validate_lighting(raw):
    raw = bytes(raw)
    if len(raw) == 128 and raw[25] == 0:
        return raw
    if (
        len(raw) != 128
        or raw[25] not in (0, 2, 3, 4, 5)
        or not 1 <= raw[24] <= 15
        or raw[26:28] != bytes(2)
        or any(
            struct.unpack_from("<I", raw, off)[0] != 0x20200911 for off in (0, 12, 28)
        )
        or any(raw[i * 4 + 3] for i in range(32) if i not in (0, 3, 6, 7))
    ):
        raise ValueError("Invalid Hybrid lighting settings.")
    return raw


def validate_profile(raw, schema=4, *, quick=False):
    if schema not in (2, 3, 4, 5, 6):
        raise ValueError("Unsupported Hybrid mapping format.")
    if len(raw) != 128:
        raise ValueError("A Hybrid profile must be exactly 128 bytes.")
    for i in range(30):
        kind, value, mod, reserved = raw[i * 4 : i * 4 + 4]
        valid = not reserved and kind < (6 if quick and schema >= 4 else 5)
        if kind == 1:
            valid &= value < 30 and mod == 0
        elif kind == 2:
            valid &= (
                (value == 0 and mod != 0) or 4 <= value <= 0xA4 or 0xE0 <= value <= 0xE7
            )
        elif kind == 3:
            valid &= 1 <= value <= 5 and mod == 0
        else:
            valid &= value == 0 and mod == 0
        if not valid:
            raise ValueError(f"Invalid Hybrid assignment for {BUTTONS[i]}.")
    for side in range(2):
        mode, speed, dead, activation = raw[120 + side * 4 : 124 + side * 4]
        if quick and mode == 3:
            if speed or dead or activation:
                raise ValueError(
                    "Inherited Quick Layer sticks cannot have extra settings."
                )
            continue
        if quick and mode == 2:
            raise ValueError("Choose the hold button once for the whole Quick Layer.")
        source = activation & 0x7F
        valid = (
            (mode <= 2 or mode == 4 and schema >= 6)
            and 1 <= speed <= 255
            and dead <= 90
        )
        valid &= 1 <= source <= 22 if mode == 2 else activation == 0
        if not valid:
            raise ValueError("Invalid stick-to-mouse settings.")
        if schema == 2 and (mode > 1 or speed > 60 or activation):
            raise ValueError(
                "Hold-to-mouse and speeds above 1,200 require Hybrid alpha.4 or later."
            )
    return bytes(raw)


def _state(channel):
    raw = channel.query(10)
    if len(raw) != 5 or raw[2] >= 3 or raw[3] >= 3 or raw[4] not in (2, 3, 4, 5, 6):
        raise ValueError(
            "This Hybrid firmware needs a newer Studio profile format. Update Studio first."
        )
    return int.from_bytes(raw[:2], "little"), raw[2], raw[3], raw[4]


def _profile(channel, index, crc, schema=4):
    data = bytearray()
    for off in range(0, 128, 48):
        count = min(48, 128 - off)
        reply = channel.query(4, bytes((index, off, count)))
        if len(reply) != count + 2 or int.from_bytes(reply[:2], "little") != crc:
            raise ValueError("Hybrid settings changed during the read. Reload them.")
        data.extend(reply[2:])
    return (
        validate_lighting(data)
        if index >= 6
        else validate_profile(data, schema, quick=index >= 3)
    )


def read(channel):
    payload = channel.query(m.IDENTITY)
    identity = m.identity(payload)
    if identity.variant != "Hybrid BLE" or identity.capabilities & 0x30 != 0x30:
        raise ValueError(
            "Hybrid alpha is not installed. Original/community firmware was left unchanged."
        )
    crc, initial, active, schema = _state(channel)
    if schema >= 3 and not identity.capabilities & 0x40:
        raise ValueError("Firmware does not advertise conditional stick mappings.")
    profiles = tuple(_profile(channel, i, crc, schema) for i in range(3))
    quick_profiles = tuple(inherited_profile() for _ in range(3))
    activations = (0, 0, 0)
    if schema >= 4:
        if not identity.capabilities & 0x80:
            raise ValueError("Firmware does not advertise Quick Layers.")
        quick_profiles = tuple(_profile(channel, i + 3, crc, schema) for i in range(3))
        answer = channel.query(11)
        if len(answer) != 5 or int.from_bytes(answer[:2], "little") != crc:
            raise ValueError("Quick Layer settings changed during the read. Reload.")
        activations = tuple(validate_activation(v) for v in answer[2:])
    lighting = (
        tuple(_profile(channel, i + 6, crc, schema) for i in range(3))
        if schema >= 5
        else ()
    )
    state = _state(channel)
    if state[:2] != (crc, initial) or state[3] != schema:
        raise ValueError("Hybrid settings changed. Reload them.")
    return Snapshot(
        identity,
        crc,
        initial,
        active,
        profiles,
        schema,
        quick_profiles,
        activations,
        lighting,
    )


def export(
    snapshot,
    profiles=None,
    initial=None,
    quick_profiles=None,
    quick_activation=None,
    lighting=None,
):
    document = {
        "format": "ultimate2-hybrid",
        "schema": snapshot.schema,
        "initial": snapshot.initial if initial is None else initial,
        "profiles": [
            validate_profile(p, snapshot.schema).hex()
            for p in (snapshot.profiles if profiles is None else profiles)
        ],
    }
    if snapshot.schema >= 4:
        document["quick_profiles"] = [
            validate_profile(p, snapshot.schema, quick=True).hex()
            for p in (
                quick_profiles
                if quick_profiles is not None
                else snapshot.quick_profiles
            )
        ]
        document["quick_activation"] = [
            validate_activation(v)
            for v in (
                quick_activation
                if quick_activation is not None
                else snapshot.quick_activation
            )
        ]
    if snapshot.schema >= 5:
        values = snapshot.lighting if lighting is None else lighting
        if len(values) != 3:
            raise ValueError("Each Hybrid layer needs lighting settings.")
        document["lighting"] = [validate_lighting(v).hex() for v in values]
    return document


def imported(document):
    if (
        not isinstance(document, dict)
        or document.get("format") != "ultimate2-hybrid"
        or document.get("schema") not in (2, 3, 4, 5, 6)
        or type(document.get("initial")) is not int
        or not 0 <= document["initial"] < 3
        or len(document.get("profiles", ())) != 3
    ):
        raise ValueError("Unsupported Hybrid profile file.")
    return tuple(
        validate_profile(bytes.fromhex(p), document["schema"])
        for p in document["profiles"]
    ), document["initial"]


def imported_lighting(document):
    if document.get("schema", 0) < 5:
        return ()
    values = document.get("lighting")
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError("Expected lighting for each of the three Hybrid profiles.")
    return tuple(validate_lighting(bytes.fromhex(v)) for v in values)


def same_settings(current, saved):
    """Compare the saved baseline; the live selected profile may change freely."""
    return all(
        getattr(current, field) == getattr(saved, field)
        for field in (
            "identity",
            "crc",
            "profiles",
            "initial",
            "schema",
            "quick_profiles",
            "quick_activation",
            "lighting",
        )
    )


def write(
    channel,
    saved,
    profiles,
    initial,
    quick_profiles=None,
    quick_activation=None,
    lighting=None,
):
    if len(profiles) != 3 or not 0 <= initial < 3:
        raise ValueError("Invalid Hybrid profiles.")
    profiles = tuple(validate_profile(p, saved.schema) for p in profiles)
    quick_profiles = tuple(
        quick_profiles if quick_profiles is not None else saved.quick_profiles
    )
    quick_activation = tuple(
        quick_activation if quick_activation is not None else saved.quick_activation
    )
    lighting = tuple(saved.lighting if lighting is None else lighting)
    if saved.schema < 5 and lighting != saved.lighting:
        raise ValueError("Hybrid lighting requires alpha.8 or later.")
    if saved.schema >= 5:
        if len(lighting) != 3:
            raise ValueError("Each Hybrid layer needs lighting settings.")
        lighting = tuple(validate_lighting(v) for v in lighting)
    if saved.schema < 4:
        if (
            quick_profiles != saved.quick_profiles
            or quick_activation != saved.quick_activation
        ):
            raise ValueError("Quick Layers require Hybrid alpha.5 or later.")
    else:
        if len(quick_profiles) != 3 or len(quick_activation) != 3:
            raise ValueError("Each profile needs one Quick Layer.")
        quick_profiles = tuple(
            validate_profile(p, saved.schema, quick=True) for p in quick_profiles
        )
        quick_activation = tuple(validate_activation(v) for v in quick_activation)
    current = read(channel)
    if not same_settings(current, saved):
        raise ValueError("Hybrid firmware or settings changed. Reload before saving.")
    wanted = profiles + (quick_profiles if saved.schema >= 4 else ()) + lighting
    before = (
        saved.profiles
        + (saved.quick_profiles if saved.schema >= 4 else ())
        + saved.lighting
    )
    changed = [i for i in range(len(wanted)) if wanted[i] != before[i]]
    if (
        not changed
        and initial == saved.initial
        and quick_activation == saved.quick_activation
    ):
        return saved
    folder = fw.vault().parent / "hybrid-backups"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: UP017 - app supports Python 3.10
        + "-"
        + secrets.token_hex(3)
        + ".json"
    )
    fw.boot.atomic_write_bytes(
        folder / name, (json.dumps(export(saved), indent=2) + "\n").encode()
    )
    crc = current.crc
    for index in changed:
        header = crc.to_bytes(2, "little") + bytes((index,))
        channel.query(5, header)
        try:
            for off in range(0, 128, 48):
                channel.query(6, bytes((off,)) + wanted[index][off : off + 48])
            reply = channel.query(7, header)
        except BaseException:
            try:
                channel.query(8)
            except (OSError, ValueError):
                pass
            raise
        if len(reply) != 2:
            raise OSError("Invalid Hybrid save response. Reload settings.")
        crc = int.from_bytes(reply, "little")
        if _profile(channel, index, crc, saved.schema) != wanted[index]:
            raise OSError("Hybrid profile readback failed. Reload settings.")
    for index in range(3):
        if quick_activation[index] != saved.quick_activation[index]:
            reply = channel.query(
                12, crc.to_bytes(2, "little") + bytes((index, quick_activation[index]))
            )
            if len(reply) != 2:
                raise OSError("Invalid Quick Layer save response. Reload settings.")
            crc = int.from_bytes(reply, "little")
    if initial != saved.initial:
        reply = channel.query(9, crc.to_bytes(2, "little") + bytes((initial,)))
        if len(reply) != 2:
            raise OSError("Invalid initial-profile response.")
    result = read(channel)
    if (
        result.profiles != profiles
        or result.initial != initial
        or result.quick_profiles != quick_profiles
        or result.quick_activation != quick_activation
        or result.lighting != lighting
    ):
        raise OSError("Hybrid settings readback differs. Reload settings.")
    return result


def inherited_profile():
    raw = bytearray(128)
    for i in range(30):
        raw[i * 4] = 5
    raw[120] = raw[124] = 3
    return bytes(raw)


def validate_activation(value):
    if (
        type(value) is not int
        or not 0 <= value <= 255
        or (value & 0x7F) > 22
        or value == 128
    ):
        raise ValueError("Invalid Quick Layer hold button.")
    return value


def imported_layers(document):
    profiles, initial = imported(document)
    if document["schema"] >= 4:
        quick = document.get("quick_profiles", ())
        triggers = document.get("quick_activation", ())
        if len(quick) != 3 or len(triggers) != 3:
            raise ValueError("Each profile needs one Quick Layer.")
        return (
            profiles,
            initial,
            tuple(
                validate_profile(bytes.fromhex(p), document["schema"], quick=True)
                for p in quick
            ),
            tuple(validate_activation(v) for v in triggers),
        )
    return profiles, initial, tuple(inherited_profile() for _ in range(3)), (0, 0, 0)


def quick_from_profile(base, other, schema=4):
    raw = bytearray(inherited_profile())
    for i in range(30):
        part = slice(i * 4, i * 4 + 4)
        if base[part] != other[part]:
            raw[part] = other[part]
    for side in range(2):
        part = slice(120 + side * 4, 124 + side * 4)
        if base[part] != other[part]:
            raw[part] = other[part]
            if raw[120 + side * 4] == 2:
                raw[120 + side * 4] = 1
                raw[123 + side * 4] = 0
    return validate_profile(raw, schema, quick=True)
