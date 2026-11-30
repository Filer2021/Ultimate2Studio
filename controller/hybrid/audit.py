#!/usr/bin/env python3
"""Compile a Hybrid size probe beside the pinned baseline; never produce installable Hybrid firmware.

Reads an owner's stock image offline. Never enumerates or opens a hardware device.
The extra objects are linked WITHOUT hooks only to measure their placement.
"""

import argparse
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

from replacement import journal_model

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = ROOT / "controller/upstream"
PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"


def run(*args, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True, stderr=subprocess.STDOUT)


def sizes(readelf, elf):
    result = {}
    for line in run(str(readelf), "-SW", str(elf)).splitlines():
        match = re.match(
            r"^\s*\[\s*\d+\]\s+(\.\S+)\s+\S+\s+([\da-f]+)\s+[\da-f]+\s+"
            r"([\da-f]+)\s+[\da-f]+\s+(\S+)",
            line,
        )
        if match and "A" in match[4] and int(match[3], 16):
            result[match[1]] = {"address": int(match[2], 16), "size": int(match[3], 16)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument(
        "--replace-switch",
        action="store_true",
        help="Size model retaining the shared journal but removing the console protocol; NOT firmware",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New private directory outside Git"
    )
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or any((p / ".git").exists() for p in (output, *output.parents))
    ):
        parser.error("Use a new private output directory outside Git checkouts.")
    toolchain = Path(
        os.environ.get("TC32_BIN", Path.home() / ".local/opt/ultimate2-tc32/bin")
    )
    gcc, ld, readelf = (
        toolchain / f"tc32-elf-{tool}" for tool in ("gcc", "ld", "readelf")
    )
    if not all(tool.is_file() for tool in (gcc, ld, readelf)):
        parser.error("Set TC32_BIN to the TC32 compiler directory.")
    output.mkdir(mode=0o700, parents=True)
    source = output / "source"
    archive = subprocess.check_output(["git", "archive", PIN], cwd=UPSTREAM)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(source, filter="data")
    patches = source / "patches/u2w"
    env = dict(os.environ, TC32_BIN=str(toolchain.resolve()))
    variant = "switch1" if args.replace_switch else "switch2"
    baseline = subprocess.run(
        [
            sys.executable,
            str(patches / "build.py"),
            "--base",
            str(args.base.resolve()),
            "--variant",
            variant,
            "--export-patch",
            str(output / "baseline.patch.json"),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    (output / "baseline-build.txt").write_text(baseline.stdout + baseline.stderr)
    # Execute only the archived builder's definitions, not its main().
    spec = importlib.util.spec_from_file_location(
        "hybrid_pinned_builder", patches / "build.py"
    )
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    baseline_doc = json.loads((output / "baseline.patch.json").read_text())
    pinned_doc = json.loads(
        run("git", "show", f"{PIN}:dist/u2w-v1.10-{variant}.patch.json", cwd=UPSTREAM)
    )
    if baseline_doc["patched_image_sha256"] != pinned_doc["patched_image_sha256"]:
        raise ValueError(
            "The rebuilt baseline does not reproduce the pinned community image."
        )
    objects = []
    for name in ("hybrid.c", "hid.c"):
        obj = output / (Path(name).stem + ".o")
        run(
            str(gcc),
            "-std=gnu99",
            "-Os",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-jump-tables",
            "-ffunction-sections",
            "-fdata-sections",
            "-c",
            str(HERE / name),
            "-o",
            str(obj),
        )
        objects.append(obj)
    build = patches / "build" / ("switch1" if args.replace_switch else "")
    source_names = [
        "csa2",
        f"{'sw1' if args.replace_switch else 's2'}_gatt",
        f"{'sw1' if args.replace_switch else 's2'}_proto",
        "elite",
        "hooks",
    ]
    if args.replace_switch:
        model = patches / "replacement_model.c"
        model.write_text(journal_model((patches / "sw1_proto.c").read_text()))
        model_obj = output / "replacement_model.o"
        run(
            str(gcc),
            "-std=gnu99",
            "-Os",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-jump-tables",
            "-ffunction-sections",
            "-fdata-sections",
            "-DSW1_MODE",
            "-c",
            str(model),
            "-o",
            str(model_obj),
        )
        source_names.remove("sw1_proto")
        objects.append(model_obj)
    baseline_elf = build / "patch.elf"
    probe_elf = output / "NOT-FIRMWARE-size-probe.elf"
    command = [str(ld), "-N", "-T", str(patches / "link.ld"), "--no-check-sections"]
    for name, address in builder.STOCK_SYMS.items():
        command += ["--defsym", f"{name}={address:#x}"]
    command += [str(build / f"{name}.o") for name in source_names]
    command += [str(obj) for obj in objects] + ["-o", str(probe_elf)]
    run(*command)
    before, after = sizes(readelf, baseline_elf), sizes(readelf, probe_elf)
    limit = 0xD000 - 0xA040
    required = after[".cave"]["size"]
    latest = run("git", "rev-parse", "refs/remotes/upstream/main", cwd=UPSTREAM).strip()
    latest_doc = json.loads(
        run("git", "show", f"{latest}:dist/u2w-v1.10-switch2.patch.json", cwd=UPSTREAM)
    )
    report = {
        "schema": 1,
        "status": "research-only; no Hybrid patch or firmware image exported",
        "community_revision": PIN,
        "strategy": "replace-console-model"
        if args.replace_switch
        else "add-fourth-mode",
        "baseline_variant": variant,
        "baseline_reproduced": baseline_doc["patched_image_sha256"],
        "compiler": run(str(gcc), "--version").splitlines()[0],
        "sources": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                HERE / "audit.py",
                HERE / "hybrid.h",
                HERE / "hybrid.c",
                HERE / "hid.c",
                HERE / "replacement.py",
            )
        },
        "baseline_main_cave_bytes": before[".cave"]["size"],
        "probe_main_cave_bytes": required,
        "main_cave_limit": limit,
        "added_code_and_constants": required - before[".cave"]["size"],
        "fits_existing_cave": required <= limit,
        "overflow_bytes": max(0, required - limit),
        "remaining_main_cave_bytes": max(0, limit - required),
        "replacement_model_limits": [
            "Seven BLE session/report callback placeholders, not runtime implementations",
            "Original Switch 1 GATT table retained only as a table-size placeholder",
            "Candidate Hybrid descriptor included additionally; no BLE table or identity replacement",
            "No new mapping storage, USB management, physical profile or LED adapter",
            "No Hybrid firmware image or installation patch exported",
        ]
        if args.replace_switch
        else [],
        "latest_reviewed_revision": latest,
        "latest_public_caves": {
            s["name"]: len(bytes.fromhex(s["data_hex"]))
            for s in latest_doc["sections"]
            if "cave" in s["name"]
        },
        "not_in_probe": [
            "Home+Y Hybrid dispatch and pairing identity"
            if args.replace_switch
            else "Home+A boot/slot hooks",
            "BLE GATT table and attribute callbacks",
            "physical pre-remap input suppression",
            "profile button and LED adapter",
            "durable flash journal migration",
            "wired management and Studio UI",
            "USB Hybrid output adapter",
            "gyro-to-mouse",
        ],
        "linux_hardware_tested": False,
        "windows_hardware_tested": False,
    }
    (output / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "baseline_main_cave_bytes",
                    "probe_main_cave_bytes",
                    "main_cave_limit",
                    "added_code_and_constants",
                    "fits_existing_cave",
                    "overflow_bytes",
                    "remaining_main_cave_bytes",
                )
            },
            indent=2,
        )
    )
    print("Size probe only. Do not flash its ELF. No Hybrid patch was created.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(exc.output or exc.stderr or "Build command failed", file=sys.stderr)
        raise SystemExit(1) from None
