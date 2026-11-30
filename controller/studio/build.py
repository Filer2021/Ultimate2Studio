#!/usr/bin/env python3
"""Reproduce the Studio firmware overlay against an immutable community revision.

Only reads a local stock image. Never opens or writes a hardware device.
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = ROOT / "controller/upstream"
PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"
VERSION = "0.1.0-dev.1"
SOURCES = ("build.py", "upstream.patch", "management.h", "management.c", "usb.c")


def prepare(destination, variant):
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=UPSTREAM, text=True).strip() != PIN:
        raise ValueError("Restore the pinned community submodule before building Studio firmware.")
    if destination.exists():
        raise ValueError(f"Use an empty output directory: {destination}")
    destination.mkdir(parents=True, mode=0o700)
    source_digest = hashlib.sha256((PIN + "\n" + variant + "\n").encode())
    for name in SOURCES:
        source_digest.update(name.encode() + b"\0" + (HERE / name).read_bytes())
    digest = source_digest.hexdigest()
    archive = subprocess.check_output(["git", "archive", PIN], cwd=UPSTREAM)
    source = destination / "source"
    with tarfile.open(fileobj=io.BytesIO(archive)) as files:
        files.extractall(source, filter="data")
    subprocess.run(
        ["patch", "--batch", "--fuzz=0", "-p1", "-i", str(HERE / "upstream.patch")],
        cwd=source,
        check=True,
    )
    patches = source / "patches/u2w"
    for name in ("management.h", "management.c", "usb.c"):
        shutil.copyfile(HERE / name, patches / name)
    (patches / "studio_build.h").write_text(
        "/* Generated from pinned upstream and all Studio build inputs. */\n#define STUDIO_BUILD_ID "
        + ", ".join("0x" + digest[i : i + 2] for i in range(0, 16, 2))
        + "\n"
    )
    return source, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, help="Verified stock Wireless v1.10 .dat or application backup")
    parser.add_argument(
        "--output", type=Path, required=True, help="New private directory outside the checkout"
    )
    parser.add_argument("--variant", choices=("switch2", "switch1"), default="switch2")
    parser.add_argument(
        "--test-only", action="store_true", help="Prepare sources and run C host tests without firmware"
    )
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if output.is_relative_to(ROOT) or any((p / ".git").exists() for p in (output, *output.parents)):
        parser.error("Keep locally derived firmware outside Git checkouts.")
    if not args.test_only and not args.base:
        parser.error("--base is required to build a firmware patch")
    compiler = None
    if not args.test_only:
        folder = os.environ.get("TC32_BIN")
        compiler = str(Path(folder) / "tc32-elf-gcc") if folder else shutil.which("tc32-elf-gcc")
        if not compiler:
            compiler = str(Path.home() / ".local/opt/ultimate2-tc32/bin/tc32-elf-gcc")
        if not Path(compiler).is_file():
            parser.error("Install the pinned TC32 toolchain and set TC32_BIN to its bin directory.")
        os.environ["TC32_BIN"] = str(Path(compiler).resolve().parent)
    source, digest = prepare(output, args.variant)
    patches = source / "patches/u2w"
    defines = ["-DSW1_MODE"] if args.variant == "switch1" else []
    proto = "sw1_proto.c" if defines else "s2_proto.c"
    gatt = "sw1_gatt.c" if defines else "s2_gatt.c"
    test = output / "test-management"
    subprocess.run(
        [
            "cc",
            "-std=gnu99",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-DHOST_TEST",
            *defines,
            "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer",
            "-I",
            str(patches),
            str(patches / "csa2.c"),
            str(patches / gatt),
            str(patches / proto),
            str(patches / "management.c"),
            str(patches / "usb.c"),
            str(HERE / "tests/test_management.c"),
            "-o",
            str(test),
        ],
        check=True,
    )
    subprocess.run([str(test)], check=True)
    if args.test_only:
        return 0
    patch = output / f"studio-{VERSION}-{args.variant}.patch.json"
    subprocess.run(
        [
            sys.executable,
            str(patches / "build.py"),
            "--base",
            str(args.base.resolve()),
            "--variant",
            args.variant,
            "--export-patch",
            str(patch),
        ],
        check=True,
    )
    doc = json.loads(patch.read_bytes())
    metadata = {
        "schema": 1,
        "version": VERSION,
        "channel": "experimental",
        "variant": args.variant,
        "target": "ultimate2-wireless-controller",
        "community_revision": PIN,
        "source_sha256": digest,
        "build_id": digest[:16],
        "protocol": 1,
        "patch": patch.name,
        "patch_sha256": hashlib.sha256(patch.read_bytes()).hexdigest(),
        "image_sha256": doc["patched_image_sha256"],
        "base_image_sha256": doc["base_image_sha256"],
        "compiler": subprocess.check_output(
            [
                compiler,
                "--version",
            ],
            text=True,
        ).splitlines()[0],
        "hardware_tested": False,
        "sections": [
            {"name": s["name"], "address": s["flash_addr"], "size": len(bytes.fromhex(s["data_hex"]))}
            for s in doc["sections"]
        ],
    }
    (output / "build.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Studio {VERSION} / {args.variant} / build {digest[:16]} (experimental, hardware untested)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
