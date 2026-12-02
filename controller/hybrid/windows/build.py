#!/usr/bin/env python3
"""Offline-only build of the isolated Windows Hybrid experiment. Never opens hardware."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from host_tests import tests
from prepare import PIN, ROOT, VERSION, WINDOWS_PIN, prepare
from validate import simulate, simulate_source, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-flash", type=Path)
    parser.add_argument("--source-flash", type=Path, action="append", default=[])
    parser.add_argument("--test-only", action="store_true")
    args = parser.parse_args()
    if not args.test_only and not args.base:
        parser.error("--base requires a private exact verified stock v1.10 application")
    output = args.output.expanduser().resolve()
    source, digest = prepare(output)
    tests(source, output)
    if args.test_only:
        return
    compiler = Path(
        os.environ.get("TC32_BIN", Path.home() / ".local/opt/ultimate2-tc32/bin")
    ).resolve()
    # Never expose a candidate patch before validation has succeeded.
    candidate = output / "UNVALIDATED.patch.json"
    run = subprocess.run(
        [
            sys.executable,
            str(source / "patches/u2w/build.py"),
            "--base",
            str(args.base.resolve()),
            "--variant",
            "switch1",
            "--export-patch",
            str(candidate),
        ],
        env=dict(os.environ, TC32_BIN=str(compiler)),
        check=False,
        capture_output=True,
        text=True,
    )
    (output / "build.txt").write_text(run.stdout + run.stderr)
    if run.returncode:
        raise RuntimeError(run.stdout + run.stderr)
    _, validation = validate(ROOT, source, args.base.resolve(), candidate, compiler)
    if args.reference_flash:
        validation["sector_simulation"] = simulate(
            ROOT, args.reference_flash, args.base.resolve(), candidate
        )
    if args.source_flash:
        validation["source_round_trips"] = [
            simulate_source(path, args.base.resolve(), candidate)
            for path in args.source_flash
        ]
    patch = output / f"hybrid-{VERSION}.patch.json"
    candidate.rename(patch)
    doc = json.loads(patch.read_bytes())
    metadata = {
        "schema": 1,
        "version": VERSION,
        "channel": "experimental",
        "stage": "alpha",
        "variant": "hybrid",
        "target": "ultimate2-wireless-controller",
        "community_revision": PIN,
        "series_protocol_revision": WINDOWS_PIN,
        "source_sha256": digest,
        "build_id": digest[:16],
        "protocol": 1,
        "minimum_studio": "0.4.4",
        "patch": patch.name,
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "image_sha256": doc["patched_image_sha256"],
        "base_image_sha256": doc["base_image_sha256"],
        "hardware_tested": False,
        "validation_status": "offline-passed",
        "validation": validation,
        "compiler": subprocess.check_output(
            [str(compiler / "tc32-elf-gcc"), "--version"], text=True
        ).splitlines()[0],
        "ram": {
            "address": "0x847da0",
            "used": 436,
            "reserved": 448,
            "svc_stack_available": 1568,
        },
        "sections": [
            {
                "name": s["name"],
                "address": s["flash_addr"],
                "size": len(bytes.fromhex(s["data_hex"])),
            }
            for s in doc["sections"]
        ],
        "capabilities": [
            "Series-format gamepad with rumble plus separate keyboard/mouse BLE service",
            "three Normal profiles, three held Quick Layers, three RGB profiles",
            "all existing button mappings, stick pointer and vertical wheel",
            "shared stick/trigger/motor tuning; USB Studio configuration",
            "authenticated per-bond subscription persistence",
        ],
        "exclusions": [
            "other Bluetooth protocols and host slots (fixed Down test slot)",
            "independent gamepad paddle bits (keyboard/mouse mapping still supported)",
            "24G mode-preference Studio commands (physical shortcuts still work)",
            "Studio 0.4.4 live Bluetooth diagnostics for the new Series identity",
            "Windows/Linux/Apple hardware qualification of this test image",
        ],
    }
    (output / "offline-validation.json").write_text(
        json.dumps(validation, indent=2) + "\n"
    )
    (output / "build.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(
        json.dumps(
            {
                "version": VERSION,
                "build_id": digest[:16],
                "image_sha256": metadata["image_sha256"],
                "hardware_tested": False,
            },
            indent=2,
        )
    )
    print("Validated offline only. No controller was opened or flashed.")


if __name__ == "__main__":
    main()
