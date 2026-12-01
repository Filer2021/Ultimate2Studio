"""Independent checks using Studio's installation validator. Offline only."""

import re
import hashlib
import struct
import subprocess
import sys
from pathlib import Path


def validate_gatt_parity(root, stock, target, symbols):
    """Compare actual flash/RAM values exposed to hosts, ignoring code placement."""
    from studio import firmware as fw
    baseline = root / "firmware/releases/0.1.0-alpha.9/hybrid-0.1.0-alpha.9.patch.json"
    old = fw.boot.apply_patch_file(stock, baseline)

    def table(image, address):
        def data(pointer, length):
            if 0x5000 <= pointer < 0x1ca68:
                start = pointer - 0x5000
                if start + length > len(image):
                    raise ValueError("GATT value exceeds the application.")
                return bytes(image[start:start + length])
            return pointer  # Runtime fields must retain their exact address.

        result = []
        for index in range(48):
            offset = address - 0x5000 + index * 24
            group, permission, uuid_len, length, uuid, value, write, read = (
                struct.unpack_from("<HBBIIIII", image, offset)
            )
            result.append((group, permission, uuid_len, length,
                           data(uuid, uuid_len), data(value, length), bool(write), bool(read)))
        return result

    # The distinctive zero-initialized root and first service are unique.
    prefix = bytes.fromhex("2f00") + bytes(22) + bytes.fromhex("0500010202000000")
    positions = [m.start() + 0x5000 for m in re.finditer(re.escape(prefix), old)]
    current = re.search(r"^([0-9a-f]+) [RrTt] sw1_gatt_table$", symbols, re.MULTILINE)
    if (
        len(positions) != 1
        or not current
        or table(old, positions[0]) != table(target, int(current[1], 16))
    ):
        raise ValueError("Hybrid GATT values or runtime pointers changed from alpha.9.")


def validate_rumble_pointer(target, symbols):
    """Check the emitted pointer: a LONG-only GC reference can silently become 1."""
    callback = re.search(r"^([0-9a-f]+) [Tt] ha_rumble$", symbols, re.MULTILINE)
    pointer = int.from_bytes(target[0x1B8F0 - 0x5000 : 0x1B8F4 - 0x5000], "little")
    if not callback or pointer != int(callback[1], 16) + 1:
        raise ValueError(
            "Native/Elite Bluetooth rumble callback was discarded or mislinked."
        )
    if not 0xA040 <= pointer - 1 < 0xD000:
        raise ValueError("Rumble callback is outside the reviewed executable cave.")


def validate_usb_profile_gates(stock, target, disassembly):
    # The physical transport accessor and BLE startup must remain stock/community
    # controlled. Only these three profile calls may use the wired override.
    for name, address in (("bank", 0xDA3E), ("apply", 0xDABE), ("save", 0xDCEE)):
        section = re.search(
            rf"Disassembly of section \.hook_usb_profile_{name}:\n(.*?)(?=\nDisassembly|\Z)",
            disassembly,
            re.DOTALL,
        )
        if not section or not re.search(
            rf"\b{address:x}:.*tjl\s+[0-9a-f]+ <ha_profile_transport>", section[1]
        ):
            raise ValueError("USB profile gate is missing or mislinked.")
    start, end = 0xEEF8 - 0x5000, 0xEF14 - 0x5000
    if stock[start:end] != target[start:end]:
        raise ValueError("The physical BLE/2.4G transport accessor was modified.")
    # The packet adapter deliberately specializes this sole call's arguments.
    if target[0xDBDA - 0x5000 : 0xDBE0 - 0x5000] != bytes.fromhex("10 a0 a4 a2 2d 0b"):
        raise ValueError("Stock lighting packet is not command 16 / 164 bytes.")
    if not re.search(r"\bdbe0:.*tjl\s+[0-9a-f]+ <ha_profile_packet>", disassembly):
        raise ValueError("Default/Hybrid lighting packet adapter is mislinked.")
    lighting = re.search(
        r"<ha_lighting_loop>:\n(.*?)(?=\n[0-9a-f]+ <|\Z)", disassembly, re.DOTALL
    )
    if not lighting or ".word\t0x0000fce1" not in lighting[1]:
        raise ValueError(
            "Lighting acknowledgment callback lacks the required Thumb bit."
        )
    if target[0xFCE0 - 0x5000 : 0xFCE2 - 0x5000] != bytes.fromhex("70 07"):
        raise ValueError(
            "Stock lighting no-op callback does not match the reviewed body."
        )


def validate(root, source, stock_path, patch_path, compiler):
    sys.path.insert(0, str(root))
    from studio import firmware as fw

    stock = fw.boot.load_stock_image(stock_path)
    # Independently pin each reused routine, rather than trusting an imported
    # symbol's name: Windows read -> 0x7a000, byte memcmp, SDK motor gain lookup.
    for start, end, digest in (
        (0xE838, 0xE858, "980b821a36c02817f44ad9e935e1100735e876c192998209ef71637acb7acfa3"),
        (0x13578, 0x135A8, "ba8ca28f4b2ff04afc430508ff0355b23360a02bc5bb0bf515d48183b42e4299"),
        (0x14488, 0x144B0, "a068e0df8b2cb1cc71a57fd1835a8bd84de6b8bf19bd146bf8a2f401bac89c7a"),
    ):
        if hashlib.sha256(stock[start - 0x5000:end - 0x5000]).hexdigest() != digest:
            raise ValueError("Shared-tuning stock ABI does not match the reviewed body.")
    # The real stock link-state accessor, not the unrelated flags byte used
    # in alpha.1. Bind the direct read to this exact baseline implementation.
    if stock[0x15744 - 0x5000 : 0x1574A - 0x5000] != bytes.fromhex(
        "01 0b 58 4b 70 07"
    ) or stock[0x1574C - 0x5000 : 0x15750 - 0x5000] != bytes.fromhex("54 49 84 00"):
        raise ValueError(
            "Stock link-state accessor does not match the reviewed address."
        )
    target = fw.boot.apply_patch_file(stock, patch_path)
    fw.boot.validate_and_fix_image(bytearray(target), stock, fix_sums=False)
    if int.from_bytes(target[0xD4:0xD8], "little") != 0x847DA0:
        raise ValueError("Hybrid runtime RAM is not reserved by the supervisor stack.")
    if target[0xD0:0xD4] != stock[0xD0:0xD4]:
        raise ValueError("IRQ stack pointer changed.")
    bss_end = int.from_bytes(stock[0xDC:0xE0], "little")
    if bss_end != 0x84777D or 0x847DA0 - ((bss_end + 7) & ~7) < 1536:
        raise ValueError("Unexpected stock BSS or insufficient supervisor stack room.")
    elf = source / "patches/u2w/build/switch1/patch.elf"
    undefined = subprocess.check_output(
        [str(compiler / "tc32-elf-nm"), "-u", str(elf)], text=True
    )
    if undefined.strip():
        raise ValueError("Unresolved symbols in alpha ELF.")
    symbols = subprocess.check_output(
        [str(compiler / "tc32-elf-nm"), "--defined-only", str(elf)], text=True
    )
    validate_rumble_pointer(target, symbols)
    validate_gatt_parity(root, stock, target, symbols)
    disassembly = (elf.parent / "patch.dis").read_text()
    validate_usb_profile_gates(stock, target, disassembly)
    match = re.search(
        r"^[0-9a-f]+ <studio_usb_out>:\n(.*?)(?=\n[0-9a-f]+ <|\Z)",
        disassembly,
        re.MULTILINE | re.DOTALL,
    )
    if not match or re.search(
        r"<(?:studio_management|ha_command|ha_save|s2_cfg_save)", match[1]
    ):
        raise ValueError("USB IRQ must queue requests, not process the journal.")
    report = {
        "schema": 1,
        "app_reconstructed": True,
        "checksums_verified": True,
        "peer_preserved": True,
        "no_undefined_symbols": True,
        "stack_reserved": True,
        "irq_queues_only": True,
        "rumble_callback_resolved": True,
        "alpha9_gatt_values_preserved": True,
        "usb_profile_gates_resolved": True,
        "physical_transport_accessor_preserved": True,
        "lighting_packet_gate_resolved": True,
        "shared_tuning_stock_abi_verified": True,
        "supervisor_stack_bytes": 1568,
        "single_frame_limit": 600,
        "hardware_tested": False,
        "application_sha256": fw.boot.sha256(target),
    }
    return target, report


def simulate(root, flash_path, stock_path, patch_path):
    sys.path.insert(0, str(root))
    from studio import firmware as fw

    raw = Path(flash_path).read_bytes()
    fw.check_dump(raw)
    stock = fw.boot.load_stock_image(stock_path)
    target = fw.boot.apply_patch_file(stock, patch_path)
    simulated = bytearray(raw)
    plan = fw.sector_plan(raw, target)
    for address in plan:
        simulated[address : address + 4096] = fw.boot.expected_sector_bytes(
            target, address
        )
    if (
        simulated[fw.APP] != target
        or bytes(simulated[: fw.boot.APP_START]) != raw[: fw.boot.APP_START]
        or bytes(simulated[fw.boot.APP_END :]) != raw[fw.boot.APP_END :]
    ):
        raise ValueError("Offline sector simulation changed protected bytes.")
    for address in fw.sector_plan(simulated, stock):
        simulated[address : address + 4096] = fw.boot.expected_sector_bytes(
            stock, address
        )
    if bytes(simulated) != raw:
        raise ValueError(
            "Offline stock restoration did not recover the reference flash."
        )
    return {
        "sector_count": len(plan),
        "header_last": not plan or plan[-1] == fw.boot.APP_START,
        "protected_bytes_identical": True,
        "stock_round_trip_identical": True,
        "reference_flash_sha256": fw.boot.sha256(raw),
        "hardware_tested": False,
    }
