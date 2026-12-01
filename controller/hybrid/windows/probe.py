#!/usr/bin/env python3
"""Offline Windows Hybrid size probe. No device access or installable artifact."""

# SPDX-License-Identifier: MIT
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
ALPHA = ROOT / "controller/hybrid/alpha"
UPSTREAM_REVISION = "80fa983b7acfe44ee83dfb2a1b2adf657053edf9"
UPSTREAM_ELITE_SHA256 = (
    "275533bd74bede1c2294eb6551140f2a51f002959eb3e6172bebcf19eb1bb2ef"
)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Pinned probe boundary changed: " + old)
    return text.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        type=Path,
        required=True,
        help="Private verified stock v1.10 application",
    )
    parser.add_argument(
        "--upstream-elite",
        type=Path,
        required=True,
        help="elite.c from the pinned upstream revision",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New private directory outside any checkout",
    )
    args = parser.parse_args()
    upstream = args.upstream_elite.read_bytes()
    if hashlib.sha256(upstream).hexdigest() != UPSTREAM_ELITE_SHA256:
        raise ValueError(
            "Upstream source does not match the reviewed immutable revision."
        )
    body = re.search(r"\.map\s*=\s*\{(.*?)\n\s*\}", upstream.decode(), re.S)
    values = (
        bytes(int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", body[1]))
        if body
        else b""
    )
    if len(values) != 219:
        raise ValueError("Expected the exact 219-byte upstream modern descriptor.")
    sys.path.insert(0, str(ALPHA))
    spec = importlib.util.spec_from_file_location(
        "hybrid_size_probe_build", ALPHA / "build.py"
    )
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    output = args.output.expanduser().resolve()
    source, _ = builder.prepare(output)
    patches = source / "patches/u2w"
    # The old Home+X map/converter remain intact. Only the isolated Hybrid
    # service changes identity, descriptor and gamepad payload for this probe.
    with (patches / "alpha_hid.c").open("a") as f:
        f.write(
            "\nconst uint8_t ha_windows_report_map[219] = {"
            + ",".join(hex(v) for v in values)
            + "};\n"
        )
    path = patches / "sw1_gatt.c"
    text = path.read_text()
    for old, new in (
        (
            '#include "alpha.h"',
            '#include "alpha.h"\nextern const uint8_t ha_windows_report_map[219];',
        ),
        (
            "HA_REPORT_MAP_SIZE, map_uuid, ha_report_map",
            "219, map_uuid, ha_windows_report_map",
        ),
        ("A(0, 1, 38, report_uuid, neutral", "A(0, 1, 19, report_uuid, neutral"),
        (
            "{2, 0x5e, 0x04, 0x05, 0x0b, 3, 0}",
            "{2, 0x5e, 0x04, 0x22, 0x0b, 0x13, 0x05}",
        ),
    ):
        text = replace_once(text, old, new)
    path.write_text(text)
    path = patches / "runtime.c"
    text = replace_once(
        path.read_text(),
        "elite_pack_report(report, native);",
        "elite_pack_report(report, native);\n    report[18] = report[16]; report[16] = 0;",
    )
    path.write_text(
        replace_once(
            text, "send(HA_PAD_HANDLE, report, 38)", "send(HA_PAD_HANDLE, report, 19)"
        )
    )
    patch = output / "DO-NOT-INSTALL-size-probe.patch.json"
    env = dict(
        os.environ,
        TC32_BIN=str(
            Path(
                os.environ.get(
                    "TC32_BIN", Path.home() / ".local/opt/ultimate2-tc32/bin"
                )
            ).resolve()
        ),
    )
    try:
        result = subprocess.run(
            [
                sys.executable,
                str(patches / "build.py"),
                "--base",
                str(args.base.expanduser().resolve()),
                "--variant",
                "switch1",
                "--export-patch",
                str(patch),
            ],
            env=env,
            text=True,
            capture_output=True,
        )
    finally:
        patch.unlink(missing_ok=True)
    log = result.stdout + result.stderr
    (output / "build.txt").write_text(log)
    match = re.search(r"section \.cave size (\d+) > max (\d+)", log)
    report = dict(
        schema=1,
        flashable=False,
        upstream_revision=UPSTREAM_REVISION,
        upstream_source_sha256=UPSTREAM_ELITE_SHA256,
        compiler_exit_code=result.returncode,
        hybrid_body_bytes=19,
        hybrid_descriptor_bytes=len(values),
        reconnect_fix_included=False,
    )
    if match:
        size, budget = map(int, match.groups())
        report.update(
            main_cave_bytes=size, main_cave_budget=budget, overflow_bytes=size - budget
        )
    (output / "probe.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print(
        "No installable patch retained. This is a size experiment, not host qualification."
    )
    if result.returncode and not match:
        print(log, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
