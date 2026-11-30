"""Synthetic flash images only. Test the upstream preflight and guarded transaction together."""

import json
import struct
import sys
from types import SimpleNamespace
import pytest
from studio import firmware as fw
import flash

b = fw.boot


class MemoryPad:
    def __init__(self, raw):
        self.raw = bytearray(raw)
        self.pid = b.LOGICAL_PID
        self.writes = []
        self.erases = []
        self.closed = False

    def identify(self):
        return self.pid

    def read_range(self, start, length, **kwargs):
        return bytes(self.raw[start : start + length])

    def erase_sector(self, addr):
        assert b.APP_START <= addr < b.ERASE_END and addr % b.SECTOR_SIZE == 0
        self.erases.append(addr)
        self.raw[addr : addr + b.SECTOR_SIZE] = b.ERASED_SECTOR

    def write_chunk(self, addr, data):
        assert b.APP_START <= addr < addr + len(data) <= b.APP_END
        self.writes.append(addr)
        self.raw[addr : addr + len(data)] = data

    def close(self):
        self.closed = True


@pytest.fixture
def kit(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "private"))
    base = bytearray(b.IMAGE_SIZE)
    base[8:12] = b"KNLT"
    struct.pack_into("<H", base, 2, 110)
    struct.pack_into("<I", base, 0x18, 0x18000)
    struct.pack_into("<H", base, 0x1C, b.LOGICAL_PID)
    stock = b.validate_and_fix_image(base, base, fix_sums=True)
    patch = bytearray(stock)
    section = ".hook_ble_init"
    addr, length = b.PATCH_SECTION_MAP[section]
    patch[addr - b.APP_START : addr - b.APP_START + length] = bytes(range(length))
    target = b.validate_and_fix_image(patch, stock, fix_sums=True)
    file = tmp_path / "patch.json"
    file.write_text(
        json.dumps(
            dict(
                format="u2w-telink-patch-v1",
                base_image_sha256=b.sha256(stock),
                patched_image_sha256=b.sha256(target),
                sections=[dict(name=section, flash_addr=addr, data_hex=bytes(range(length)).hex())],
            )
        )
    )
    for mod in [b, flash]:
        monkeypatch.setattr(mod, "STOCK_IMAGE_SHA256", b.sha256(stock))
        monkeypatch.setattr(mod, "BOOTLOADER_SHA256", b.sha256(bytes(b.APP_START)))
    monkeypatch.setattr(fw, "PATCHES", {"switch2": file})
    monkeypatch.setattr(fw, "PATCH_HASHES", {"switch2": b.sha256(file.read_bytes())})
    raw = bytearray([255]) * fw.FLASH_SIZE
    raw[: b.APP_START] = bytes(b.APP_START)
    raw[fw.APP] = stock
    pad = MemoryPad(raw)
    dev = {"path": b"/dev/synthetic"}
    for mod in [b, flash]:
        monkeypatch.setattr(mod, "find_boot_device", lambda path: dev)
        monkeypatch.setattr(mod, "BootPad", lambda info: pad)
    calls = []

    def run(args, **kwargs):
        cli = list(map(str, args[args.index("--path") :]))
        assert "--execute" not in cli and "--recover-unknown" not in cli
        calls.append(cli)
        with monkeypatch.context() as m:
            m.setattr(sys, "argv", ["flash.py", *cli])
            code = flash.main()
        return SimpleNamespace(returncode=code, stdout="Preflight passed", stderr="")

    monkeypatch.setattr(fw.subprocess, "run", run)
    return SimpleNamespace(
        pad=pad, stock=stock, target=target, raw=bytes(raw), manager=fw.Manager(), calls=calls
    )


def test_install_and_restore(kit):
    m = kit.manager
    plan = m.prepare("switch2")
    assert len(kit.calls) == 1 and not kit.pad.writes and not kit.pad.erases
    assert fw.verify_backup(plan.folder) == kit.raw
    assert plan.folder.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in plan.folder.iterdir())
    assert m.install(plan) == "switch2"
    assert kit.pad.raw[fw.APP] == kit.target
    assert kit.pad.raw[: b.APP_START] == kit.raw[: b.APP_START]
    assert kit.pad.raw[b.APP_END :] == kit.raw[b.APP_END :]
    with pytest.raises(ValueError):
        m.install(plan)
    restore = m.prepare("stock")
    assert restore.source == "switch2" and restore.key == "stock"
    m.install(restore)
    assert kit.pad.raw == kit.raw


def test_studio_usb_hook_uses_only_the_audited_four_byte_call_site(kit, tmp_path):
    assert b.PATCH_SECTION_MAP[".hook_studio_config_out"] == (0x13B52, 4)
    image = bytearray(kit.stock)
    address = 0x13B52
    data = bytes((1, 2, 3, 4))
    image[address - b.APP_START : address - b.APP_START + 4] = data
    target = b.validate_and_fix_image(image, kit.stock, fix_sums=True)
    doc = dict(
        format="u2w-telink-patch-v1",
        base_image_sha256=b.sha256(kit.stock),
        patched_image_sha256=b.sha256(target),
        sections=[dict(name=".hook_studio_config_out", flash_addr=address, data_hex=data.hex())],
    )
    path = tmp_path / "studio.patch.json"
    path.write_text(json.dumps(doc))
    assert b.apply_patch_file(kit.stock, path) == target
    doc["sections"][0]["data_hex"] += "00"
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="outside"):
        b.apply_patch_file(kit.stock, path)
    doc["sections"][0]["data_hex"] = data.hex()
    doc["sections"][0]["flash_addr"] += 4
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="expected"):
        b.apply_patch_file(kit.stock, path)


@pytest.mark.parametrize("corruption", ["logical", "boot", "app", "tail", "metadata", "patch"])
def test_bad_preflight_never_arms(kit, corruption):
    if corruption == "logical":
        kit.pad.pid = 0x6011
    elif corruption == "patch":
        fw.PATCHES["switch2"].write_text("{}")
    else:
        offset = {"boot": 0, "app": b.APP_START, "tail": b.APP_END, "metadata": b.METADATA_START}[corruption]
        kit.pad.raw[offset] ^= 1
    with pytest.raises(ValueError):
        kit.manager.prepare("switch2")
    assert kit.pad.closed and kit.manager.plan is None and not kit.pad.erases


@pytest.mark.parametrize(
    "change", ["flash.bin", "stock.bin", "application.bin", "manifest.json", "live", "replaced"]
)
def test_rechecks_backups_and_session(kit, change):
    m = kit.manager
    p = m.prepare("switch2")
    if change == "live":
        kit.pad.raw[-1] ^= 1
    elif change == "replaced":
        m.discard()
    elif change == "manifest.json":
        (p.folder / change).write_bytes(b"{}")
    else:
        (p.folder / change).write_bytes(b"")
    with pytest.raises((ValueError, KeyError)):
        m.install(p)
    assert not kit.pad.erases and m.plan is None


def test_dry_run_failure_retains_archive_without_authorization(kit, monkeypatch):
    monkeypatch.setattr(
        fw.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stdout="", stderr="refused")
    )
    with pytest.raises(ValueError, match="refused"):
        kit.manager.prepare("switch2")
    assert len(list(fw.vault().glob("*/manifest.json"))) == 1
    assert kit.manager.plan is None and not kit.pad.erases


def test_git_backup_destination_refused(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    with pytest.raises(ValueError):
        fw.vault()


def test_pinned_distribution_files():
    for key, path in fw.PATCHES.items():
        assert fw.verified_patch(key) == path
        assert json.loads(path.read_text())["base_image_sha256"] == b.STOCK_IMAGE_SHA256


def test_second_session_cannot_use_reviewed_device(kit):
    first = kit.manager.prepare("switch2")
    with pytest.raises(ValueError, match="Another Studio"):
        fw.Manager().prepare("switch2")
    kit.manager.discard()
    assert not kit.pad.erases
    assert first.folder.is_dir()
