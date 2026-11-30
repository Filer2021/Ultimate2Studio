"""Controller-only backup, upstream preflight, and a device-bound installation session."""

from contextlib import ExitStack, suppress
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import FIRMWARE, ROOT
import hidraw
import u2w_boot as boot
from . import patch_layout

boot.hid = hidraw
patch_layout.enable(boot)

FLASH_SIZE = 512 * 1024
APP = slice(boot.APP_START, boot.APP_END)
PATCHES = {name: FIRMWARE / "dist" / f"u2w-v1.10-{name}.patch.json" for name in ("switch2", "switch1")}
NAMES = {
    "stock": "8BitDo stock v1.10",
    "switch2": "Community · Switch 2 BLE",
    "switch1": "Community · Switch 1 BLE",
}
REPO_URL = "https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware"
PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"
PATCH_HASHES = {
    "switch2": "99478f3a4d2ae89def6e93c6b46b9a6fb1e55ccd34b828b89c3e45bdcf9a8d81",
    "switch1": "4b2c1a000be8d48e3f077b003048d0770673c77b5b1eef0c7bac28b731847614",
}


def vault():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    path = (data / "ultimate2-studio" / "backups").resolve()
    if (
        not data.is_absolute()
        or any(
            (p / ".git").exists() or (p / "HEAD").is_file() and (p / "objects").is_dir()
            for p in (path, *path.parents)
        )
        or path.is_relative_to(ROOT)
    ):
        raise ValueError("Set XDG_DATA_HOME to an absolute directory outside a Git checkout.")
    return path


def verified_patch(key):
    path = PATCHES[key]
    if boot.sha256(path.read_bytes()) != PATCH_HASHES[key]:
        raise ValueError("The pinned community patch has changed. Restore the audited checkout.")
    return path


def identify_image(image):
    digest = boot.sha256(image)
    if digest == boot.STOCK_IMAGE_SHA256:
        return "stock"
    for key in PATCHES:
        if json.loads(verified_patch(key).read_bytes())["patched_image_sha256"] == digest:
            return key
    raise ValueError("Unrecognized application hash. Installation is locked.")


def read_flash(pad, phase, log):
    block = 64 * 1024
    result = bytearray()
    for addr in range(0, FLASH_SIZE, block):
        data = pad.read_range(addr, block)
        if len(data) != block:
            raise IOError("Incomplete flash read.")
        result.extend(data)
        log(f"{phase} · {len(result) // 1024} / 512 KiB")
    return bytes(result)


def check_dump(raw):
    if len(raw) != FLASH_SIZE:
        raise ValueError("Incomplete 512 KiB read.")
    if boot.sha256(raw[: boot.APP_START]) != boot.BOOTLOADER_SHA256:
        raise ValueError("Bootloader fingerprint differs from the supported Ultimate 2 Wireless.")
    boot.validate_update_metadata(raw[boot.METADATA_START : boot.METADATA_START + boot.METADATA_LEN])
    tail = raw[boot.APP_END : boot.ERASE_END]
    if tail != b"\xff" * len(tail):
        raise ValueError("The final application sector contains protected data beyond the application.")


def verify_backup(folder):
    folder = Path(folder)
    m = json.loads((folder / "manifest.json").read_text())
    raw = (folder / "flash.bin").read_bytes()
    app = (folder / "application.bin").read_bytes()
    stock = boot.load_stock_image(folder / "stock.bin")
    check_dump(raw)
    if (
        m["format"] != 1
        or m["logical_pid"] != boot.LOGICAL_PID
        or m["source"] != identify_image(app)
        or m["flash_sha256"] != boot.sha256(raw)
        or m["application_sha256"] != boot.sha256(app)
        or app != raw[APP]
        or len(stock) != boot.IMAGE_SIZE
    ):
        raise ValueError("The backup files differ from the manifest or flash contents.")
    return raw


def save_backup(raw, stock, source, path):
    root = vault()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix=".reading-", dir=root))
    try:
        for name, data in (("flash.bin", raw), ("application.bin", raw[APP]), ("stock.bin", stock)):
            boot.atomic_write_bytes(folder / name, data)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        m = dict(
            format=1,
            logical_pid=boot.LOGICAL_PID,
            source=source,
            path=path,
            utc=stamp,
            flash_sha256=boot.sha256(raw),
            application_sha256=boot.sha256(raw[APP]),
        )
        boot.atomic_write_bytes(folder / "manifest.json", json.dumps(m, indent=2).encode())
        verify_backup(folder)
        destination = root / f"{stamp}-{folder.name[9:]}"
        folder.rename(destination)
        return destination
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def stock_for(raw, source):
    if source == "stock":
        return raw[APP]
    for candidate in sorted(vault().glob("*/stock.bin"), reverse=True):
        with suppress(OSError, ValueError):
            return boot.load_stock_image(candidate)
    from . import official

    if official.stock_path().is_file():
        return boot.load_stock_image(official.stock_path())
    raise ValueError(
        "A verified stock application backup or official v1.10 download is required for restoration."
    )


def sector_plan(raw, target):
    order = [*range(boot.APP_START + boot.SECTOR_SIZE, boot.ERASE_END, boot.SECTOR_SIZE), boot.APP_START]
    return tuple(a for a in order if raw[a : a + boot.SECTOR_SIZE] != boot.expected_sector_bytes(target, a))


def upstream_dry_run(path, folder, target_key, log):
    args = (
        ["--restore", folder / "stock.bin"]
        if target_key == "stock"
        else ["--base", folder / "stock.bin", "--patch", verified_patch(target_key)]
    )
    result = subprocess.run(
        [sys.executable, "-u", "-m", "studio.upstream_cli", "--path", path, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    diagnostic = result.stderr.strip().splitlines()[-1:] if result.returncode else []
    report = "\n".join(
        [f"Controller upstream {PIN}", f"Exit status {result.returncode}", result.stdout.strip(), *diagnostic]
    )
    boot.atomic_write_bytes(folder / f"preflight-{target_key}.txt", (report + "\n").encode())
    log(result.stdout.strip())
    if result.returncode:
        raise ValueError(
            result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "Upstream dry run failed"
        )


@dataclass(frozen=True)
class Plan:
    session: ExitStack
    pad: object
    folder: Path
    source: str
    key: str
    target: bytes
    digest: str
    sectors: tuple


class Manager:
    def __init__(self):
        self.plan = None

    def discard(self):
        if self.plan:
            self.plan.session.close()
            self.plan = None

    def prepare(self, key, log=print):
        self.discard()
        if key not in NAMES:
            raise ValueError("Unknown controller distribution")
        with ExitStack() as session:
            root = vault().parent
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            lock = session.enter_context((root / ".firmware-session.lock").open("a"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("Another Studio session is using the bootloader.") from exc
            info = boot.find_boot_device(None)
            path = os.fsdecode(info["path"])
            pad = boot.BootPad(info)
            session.callback(pad.close)
            if pad.identify() != boot.LOGICAL_PID:
                raise ValueError(
                    "Logical PID mismatch. Only the Ultimate 2 Wireless controller is supported."
                )
            log("Reading 512 KiB from the controller…")
            raw = read_flash(pad, "Backup", log)
            check_dump(raw)
            source = identify_image(raw[APP])
            stock = stock_for(raw, source)
            target = stock if key == "stock" else boot.apply_patch_file(stock, verified_patch(key))
            if identify_image(target) != key:
                raise ValueError("Prepared image differs from the selected distribution.")
            log("Verifying a second independent flash read…")
            if read_flash(pad, "Verify source", log) != raw:
                raise ValueError("The two flash reads differ. Reconnect and try again.")
            folder = save_backup(raw, stock, source, path)
            log(f"Verified backup · {folder}")
            upstream_dry_run(path, folder, key, log)
            sectors = sector_plan(raw, target)
            log(f"{NAMES[source]} → {NAMES[key]} · {len(sectors)} changed sectors")
            self.plan = Plan(session.pop_all(), pad, folder, source, key, target, boot.sha256(raw), sectors)
            return self.plan

    def install(self, approved, log=print):
        # The GUI passes the exact in-memory plan shown in its confirmation dialog.
        if approved is None or approved is not self.plan:
            raise ValueError("A fresh validated plan and confirmation are required.")
        plan = self.plan
        self.plan = None
        pad = plan.pad
        try:
            raw = verify_backup(plan.folder)
            if boot.sha256(raw) != plan.digest or pad.identify() != boot.LOGICAL_PID:
                raise ValueError("Device or backup changed. Repeat validation.")
            if read_flash(pad, "Verify source", log) != raw:
                raise ValueError("The controller no longer matches the verified backup.")
            for index, addr in enumerate(plan.sectors, 1):
                expected = boot.expected_sector_bytes(plan.target, addr)
                log(f"Sector {index}/{len(plan.sectors)} · 0x{addr:05x} · programming")
                pad.erase_sector(addr)
                end = min(addr + boot.SECTOR_SIZE, boot.APP_END)
                for pos in range(addr, end, boot.WRITE_CHUNK):
                    offset = pos - boot.APP_START
                    pad.write_chunk(pos, plan.target[offset : offset + min(boot.WRITE_CHUNK, end - pos)])
                if pad.read_range(addr, boot.SECTOR_SIZE) != expected:
                    raise IOError(f"Sector readback mismatch at 0x{addr:05x}")
            expected_flash = bytearray(raw)
            expected_flash[APP] = plan.target
            if read_flash(pad, "Final readback", log) != expected_flash:
                raise IOError("Final flash readback failed.")
            log("Full readback verified. Disconnect USB and power-cycle the controller.")
            return plan.key
        finally:
            plan.session.close()
