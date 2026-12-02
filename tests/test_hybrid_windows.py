"""The isolated Windows descriptor must advertise its actual wire lengths."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_windows_series_descriptor_has_exact_gamepad_and_rumble_lengths():
    data = bytes.fromhex(
        (ROOT / "controller/hybrid/windows/series-map.hex").read_text()
    )
    report = size = count = depth = 0
    page = usage = 0
    applications = []
    totals = {}
    cursor = 0
    while cursor < len(data):
        prefix = data[cursor]
        n = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(data[cursor + 1 : cursor + 1 + n], "little")
        cursor += 1 + n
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
                applications.append((page, usage))
            depth += 1
        elif tag == 0xC0:
            depth -= 1
        elif tag in (0x80, 0x90):
            key = (report, tag)
            totals[key] = totals.get(key, 0) + size * count
        assert depth >= 0
    assert len(data) == 198 and not depth
    assert applications == [(1, 5)]
    assert totals == {(1, 0x80): 16 * 8, (3, 0x90): 8 * 8}
