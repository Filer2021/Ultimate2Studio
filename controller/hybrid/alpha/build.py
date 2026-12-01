#!/usr/bin/env python3
"""Build Hybrid firmware offline from exact stock v1.10. Never opens hardware."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

from prepare import integrate
from validate import simulate, validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UPSTREAM = ROOT / "controller/upstream"
PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"
VERSION = "0.1.0-beta.3"


def prepare(output):
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or any((p / ".git").exists() for p in (output, *output.parents))
    ):
        raise ValueError("Use a new private output directory outside Git checkouts.")
    source_hash = hashlib.sha256(PIN.encode())
    for path in sorted(HERE.glob("*")):
        if path.is_file() and path.suffix in (".c", ".h", ".py"):
            source_hash.update(path.name.encode() + b"\0" + path.read_bytes())
    for path in (
        HERE.parent / "hid.c",
        ROOT / "controller/studio/management.c",
        ROOT / "controller/studio/management.h",
    ):
        source_hash.update(
            str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes()
        )
    digest = source_hash.hexdigest()
    output.mkdir(mode=0o700, parents=True)
    archive = subprocess.check_output(["git", "archive", PIN], cwd=UPSTREAM)
    source = output / "source"
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(source, filter="data")
    integrate(source, digest[:16])
    return source, digest


def tests(source, output):
    patches = source / "patches/u2w"
    target = output / "test-alpha"
    args = [
        "cc",
        "-std=gnu99",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-DHOST_TEST",
        "-DSW1_MODE",
        "-fsanitize=address,undefined",
        "-fno-omit-frame-pointer",
        "-I",
        str(patches),
    ]
    args += [
        str(patches / name)
        for name in (
            "mapper.c",
            "runtime.c",
            "sw1_gatt.c",
            "elite.c",
            "management.c",
            "studio_management.c",
            "usb.c",
            "alpha_hid.c",
            "math.c",
            "lighting.c",
        )
    ]
    args += [str(HERE / "test_alpha.c"), "-o", str(target)]
    subprocess.run(args, check=True)
    result = subprocess.run([str(target)], check=True, capture_output=True, text=True)
    (output / "tests.txt").write_text(result.stdout)
    print(result.stdout.strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--test-only", action="store_true")
    parser.add_argument(
        "--reference-flash",
        type=Path,
        help="Optional verified private stock full dump for offline install/restore simulation",
    )
    args = parser.parse_args()
    if not args.test_only and not args.base:
        parser.error("--base must be verified stock v1.10")
    output = args.output.expanduser().resolve()
    source, digest = prepare(output)
    tests(source, output)
    if args.test_only:
        return
    compiler = Path(
        os.environ.get("TC32_BIN", Path.home() / ".local/opt/ultimate2-tc32/bin")
    )
    env = dict(os.environ, TC32_BIN=str(compiler.resolve()))
    patch = output / f"hybrid-{VERSION}.patch.json"
    result = subprocess.run(
        [
            sys.executable,
            str(source / "patches/u2w/build.py"),
            "--base",
            str(args.base.resolve()),
            "--variant",
            "switch1",
            "--export-patch",
            str(patch),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    (output / "build.txt").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    doc = json.loads(patch.read_bytes())
    _, validation = validate(
        ROOT, source, args.base.resolve(), patch, compiler.resolve()
    )
    if args.reference_flash:
        validation["sector_simulation"] = simulate(
            ROOT, args.reference_flash, args.base.resolve(), patch
        )
    (output / "offline-validation.json").write_text(
        json.dumps(validation, indent=2) + "\n"
    )
    metadata = {
        "schema": 1,
        "version": VERSION,
        "channel": "experimental",
        "variant": "hybrid",
        "target": "ultimate2-wireless-controller",
        "community_revision": PIN,
        "source_sha256": digest,
        "build_id": digest[:16],
        "protocol": 1,
        "minimum_studio": "0.4.2",
        "patch": patch.name,
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "image_sha256": doc["patched_image_sha256"],
        "base_image_sha256": doc["base_image_sha256"],
        "hardware_tested": False,
        "validation_status": "offline-passed",
        "validation": validation,
        "stage": "beta",
        "compiler": subprocess.check_output(
            [str(compiler / "tc32-elf-gcc"), "--version"], text=True
        ).splitlines()[0],
        "sections": [
            {
                "name": s["name"],
                "address": s["flash_addr"],
                "size": len(bytes.fromhex(s["data_hex"])),
            }
            for s in doc["sections"]
        ],
        "ram": {
            "address": "0x847da0",
            "reserved": 448,
            "bss_end": "0x84777d",
            "svc_stack_available": 1568,
        },
        "capabilities": [
            "Bluetooth Home+Y Hybrid",
            "30 button/direction mappings",
            "three profiles with one held Quick Layer each",
            "stick mouse",
            "vertical stick scroll wheel, including held Quick Layers",
            "hold-button stick mouse",
            "20-5100 mouse counts per second",
            "wired configuration",
            "three RGB profiles: Dynamic, Hotwheel, Custom rings, Off",
            "Elite-compatible gamepad plus separate keyboard/mouse HID service",
            "one Windows profile bank for configured USB in either rear-switch position",
            "shared onboard / Hybrid stick, trigger and motor tuning per matching profile",
        ],
        "exclusions": [
            "receiver Hybrid",
            "USB Hybrid",
            "gyro mouse",
            "certified Windows/Apple compatibility",
            "Quick Layer lighting overrides",
        ],
    }
    (output / "build.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(
        json.dumps(
            {
                "version": VERSION,
                "image_sha256": metadata["image_sha256"],
                "sections": metadata["sections"],
            },
            indent=2,
        )
    )
    print("Offline-tested beta, hardware untested. No device was opened or flashed.")


if __name__ == "__main__":
    main()
