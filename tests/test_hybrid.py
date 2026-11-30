"""Offline checks for the isolated prototype; no controller is opened."""

import binascii
import ctypes
import runpy
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "controller/hybrid"


def test_replacement_size_model_removes_console_protocol_and_preserves_journal():
    model = runpy.run_path(str(SOURCE / "replacement.py"))["journal_model"]
    upstream = (ROOT / "controller/upstream/patches/u2w/sw1_proto.c").read_text()
    marker = "#define S2_BOND_SECTOR        0x0002b000u"
    generated = model(upstream)
    assert generated.endswith(upstream[upstream.index(marker) :])
    assert "NOT FIRMWARE" in generated
    assert "sw1_fill_common_state" not in generated
    assert "sw1_decode_rumble" not in generated
    assert "int sw1_send_input_report(void) { return 0; }" in generated
    assert "int s2_cfg_save_bt" in generated
    assert "s2_resolve_bt_boot" in generated
    with pytest.raises(ValueError, match="boundary"):
        model(upstream.replace(marker, "unknown journal boundary"))


class Binding(ctypes.Structure):
    _fields_ = [
        (key, ctypes.c_uint8) for key in ("kind", "value", "modifiers", "reserved")
    ]


class Config(ctypes.Structure):
    _fields_ = [("initial_profile", ctypes.c_uint8), ("bindings", (Binding * 4) * 3)]


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    path = tmp_path_factory.mktemp("hybrid") / "hybrid.so"
    subprocess.run(
        [
            "cc",
            "-std=gnu99",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-shared",
            "-fPIC",
            str(SOURCE / "hybrid.c"),
            str(SOURCE / "hid.c"),
            "-o",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    lib = ctypes.CDLL(str(path))
    lib.hy_encode.argtypes = (ctypes.POINTER(Config), ctypes.POINTER(ctypes.c_uint8))
    lib.hy_decode.argtypes = (
        ctypes.POINTER(Config),
        ctypes.POINTER(ctypes.c_uint8),
        ctypes.c_uint,
    )
    return lib


def test_hybrid_core_under_sanitizers():
    result = subprocess.run(
        [str(ROOT / "scripts/test-hybrid")], check=True, capture_output=True, text=True
    )
    assert "1015 checks passed" in result.stdout


def test_config_record_matches_host_crc_and_rejects_semantic_errors(library):
    c = Config()
    c.initial_profile = 2
    c.bindings[0][0] = Binding(1, 0x29, 0, 0)
    c.bindings[0][1] = Binding(2, 2, 0, 0)
    record = (ctypes.c_uint8 * 58)()
    assert library.hy_encode(ctypes.byref(c), record) == 1
    raw = bytes(record)
    assert raw[:8] == b"U2HY\1\2\x30\0"
    assert raw[8:16] == b"\1\x29\0\0\2\2\0\0"
    assert int.from_bytes(raw[-2:], "little") == binascii.crc_hqx(raw[:-2], 0xFFFF)
    restored = Config()
    assert library.hy_decode(ctypes.byref(restored), record, len(record)) == 1
    assert bytes(restored) == bytes(c)
    for offset, value in ((4, 2), (5, 3), (6, 0), (7, 1), (8, 255), (9, 1), (11, 1)):
        invalid = bytearray(raw)
        invalid[offset] = value
        invalid[-2:] = binascii.crc_hqx(invalid[:-2], 0xFFFF).to_bytes(2, "little")
        candidate = (ctypes.c_uint8 * 58).from_buffer_copy(invalid)
        assert library.hy_decode(ctypes.byref(restored), candidate, 58) == 0
        assert bytes(restored) == bytes(c)


def test_candidate_map_has_separate_collections_and_matching_report_lengths(library):
    size = ctypes.c_uint.in_dll(library, "hy_report_map_size").value
    descriptor = bytes((ctypes.c_uint8 * size).in_dll(library, "hy_report_map"))
    # HID short-item walk: measure declared input/output bit counts, while
    # checking collection boundaries. This does not emulate any host driver.
    page = usage = report = report_size = report_count = depth = 0
    collections, bits = [], {}
    offset = 0
    while offset < len(descriptor):
        prefix = descriptor[offset]
        assert prefix != 0xFE  # This candidate needs no long items.
        count = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(descriptor[offset + 1 : offset + 1 + count], "little")
        offset += count + 1
        assert offset <= len(descriptor)
        tag = prefix & 0xFC
        if tag == 0x04:
            page = value
        elif tag == 0x08:
            usage = value
        elif tag == 0x84:
            report = value
        elif tag == 0x74:
            report_size = value
        elif tag == 0x94:
            report_count = value
        elif tag == 0xA0:
            if depth == 0:
                assert value == 1  # Application collection.
                collections.append((page, usage))
            depth += 1
        elif tag == 0xC0:
            depth -= 1
            assert depth >= 0
        elif tag in (0x80, 0x90):
            key = (report, "in" if tag == 0x80 else "out")
            bits[key] = bits.get(key, 0) + report_size * report_count
    assert depth == 0
    assert collections == [(1, 5), (1, 6), (1, 2)]
    assert bits == {
        (1, "in"): 38 * 8,
        (3, "out"): 8 * 8,
        (6, "in"): 8 * 8,
        (7, "in"): 4 * 8,
    }
