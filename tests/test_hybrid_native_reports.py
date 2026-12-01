"""Regression checks for native report decoding and old-linker callback GC."""

import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ALPHA = ROOT / "controller/hybrid/alpha"


def descriptor(name):
    source = (
        (ALPHA / "hid.c")
        .read_text()
        .split(f"const uint8_t {name}[] = {{", 1)[1]
        .split("};", 1)[0]
    )
    return bytes(int(v, 16) for v in re.findall(r"0x[0-9a-f]+", source))


def test_native_descriptor_report_lengths_and_steam_legacy_packet_avoidance():
    data = descriptor("ha_report_map")
    report = size = count = depth = 0
    totals = {}
    page = usage = 0
    collections = []
    for_prefix = 0
    while for_prefix < len(data):
        prefix = data[for_prefix]
        n = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(data[for_prefix + 1 : for_prefix + 1 + n], "little")
        for_prefix += 1 + n
        tag = prefix & 0xFC
        if tag == 4:
            page = value
        elif tag == 8:
            usage = value
        elif tag == 0x84:
            report = value
        elif tag == 0x74:
            size = value
        elif tag == 0x94:
            count = value
        elif tag == 0xA0:
            if not depth:
                collections.append((page, usage))
            depth += 1
        elif tag == 0xC0:
            depth -= 1
        elif tag in (0x80, 0x90):
            key = (report, tag)
            totals[key] = totals.get(key, 0) + size * count
        assert depth >= 0
    assert not depth and collections == [(1, 5), (1, 6), (1, 2)]
    assert totals == {
        (1, 0x80): 33 * 8,
        (5, 0x90): 4 * 8,
        (6, 0x80): 9 * 8,
        (7, 0x80): 4 * 8,
    }
    assert all(
        bits // 8 + 1 != 9
        for (report, direction), bits in totals.items()
        if direction == 0x80
    )
    assert len(data) == 198


def test_linker_discarded_callback_is_rejected_even_without_undefined_symbols():
    validate = runpy.run_path(str(ALPHA / "validate.py"))["validate_rumble_pointer"]
    image = bytearray(0x23800)
    offset = 0x1B8F0 - 0x5000
    image[offset : offset + 4] = (1).to_bytes(4, "little")
    with pytest.raises(ValueError, match="discarded"):
        validate(image, "0000c000 T ha_rumble\n")
    image[offset : offset + 4] = (0xC001).to_bytes(4, "little")
    validate(image, "0000c000 T ha_rumble\n")
    with pytest.raises(ValueError, match="discarded"):
        validate(image, "")
    image[offset : offset + 4] = (0x1001).to_bytes(4, "little")
    with pytest.raises(ValueError, match="outside"):
        validate(image, "00001000 T ha_rumble\n")
