"""Validate the emitted Windows ABI, alongside the unchanged flash/stack guards."""

import hashlib
import re
import struct

from prepare import ALPHA, WINDOWS, module

SERIES_MAP_SHA256 = "ed6f0bdd7b7646ccd67048596b986c3a2f93262a736596052d4df4d243452a38"


def validate_windows_gatt(root, stock, target, symbols):
    from studio import firmware as fw

    old = fw.boot.apply_patch_file(
        stock, root / "firmware/releases/0.1.0-alpha.9/hybrid-0.1.0-alpha.9.patch.json"
    )
    series = bytes.fromhex((WINDOWS / "series-map.hex").read_text())
    if len(series) != 198 or hashlib.sha256(series).hexdigest() != SERIES_MAP_SHA256:
        raise ValueError("Pinned upstream Series report descriptor changed.")

    def table(image, address):
        def value(pointer, length):
            if 0x5000 <= pointer < 0x28800:
                offset = pointer - 0x5000
                if offset + length > len(image):
                    raise ValueError("GATT data exceeds the application.")
                return bytes(image[offset : offset + length])
            return pointer

        result = []
        callbacks = []
        for index in range(48):
            group, permission, uuid_len, length, uuid, data, write, read = (
                struct.unpack_from("<HBBIIIII", image, address - 0x5000 + index * 24)
            )
            result.append(
                [
                    group,
                    permission,
                    uuid_len,
                    length,
                    value(uuid, uuid_len),
                    value(data, length),
                    bool(write),
                    bool(read),
                ]
            )
            callbacks.append(write)
        return result, callbacks

    prefix = bytes.fromhex("2f00") + bytes(22) + bytes.fromhex("0500010202000000")
    positions = [m.start() + 0x5000 for m in re.finditer(re.escape(prefix), old)]
    current = re.search(r"^([0-9a-f]+) [RrTt] sw1_gatt_table$", symbols, re.MULTILINE)
    callback = re.search(
        r"^([0-9a-f]+) [Tt] ha_subscription_write$", symbols, re.MULTILINE
    )
    if len(positions) != 1 or not current or not callback:
        raise ValueError("Missing or ambiguous GATT table/subscription callback.")
    expected, _ = table(old, positions[0])
    expected[14][5] = bytes.fromhex("025e04130b0905")
    expected[23][3] = 198
    expected[23][5] = series
    expected[27][3] = 16
    expected[27][5] = expected[27][5][:16]
    expected[39][5] = 0x847DA0 + 28  # Target compile-time sizeof/offsetof guard.
    for index in (9, 18, 28, 42, 46):
        expected[index][6] = True
    actual, callbacks = table(target, int(current[1], 16))
    if actual != expected:
        changed = [i for i in range(48) if actual[i] != expected[i]]
        raise ValueError(f"Unexpected Windows GATT ABI changes at rows {changed}.")
    for index in (9, 18, 28, 42, 46):
        if callbacks[index] != int(callback[1], 16) + 1:
            raise ValueError("CCCD callback missing its resolved Thumb bit.")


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
    # Theme read/write uses the original USB handlers and LED peer, not a
    # private cached command replay in Hybrid's profile loop.
    if target[0x11C5C - 0x5000 : 0x11CE0 - 0x5000] != stock[0x11C5C - 0x5000 : 0x11CE0 - 0x5000]:
        raise ValueError("Stock lighting mode handlers changed.")
    # Only the four already reviewed call sites change inside the original
    # profile implementation. Layouts, selected-slot logic and RGB copies stay
    # stock; the profile-only selector always takes the shared Windows bank.
    start, end = 0xDA3C - 0x5000, 0xDD64 - 0x5000
    expected = bytearray(stock[start:end])
    for address in (0xDA3E, 0xDABE, 0xDBE0, 0xDCEE):
        expected[address-0xDA3C:address-0xDA3C+4] = target[address-0x5000:address-0x5000+4]
    if bytes(expected) != target[start:end]:
        raise ValueError("Unreviewed stock profile implementation change.")
    selector = re.search(r"^([0-9a-f]+) <ha_profile_transport>:", disassembly, re.MULTILINE)
    if not selector or target[int(selector[1],16)-0x5000:int(selector[1],16)-0x5000+4] != bytes.fromhex("01 a0 70 07"):
        raise ValueError("Profile bank selector is not the audited constant bank-3 branch.")


def validate(root, source, stock_path, patch_path, compiler):
    import subprocess
    import sys

    sys.path.insert(0, str(root))
    from studio import firmware as fw

    base = module("full_alpha_validation", ALPHA / "validate.py")
    base.validate_gatt_parity = validate_windows_gatt
    base.validate_usb_profile_gates = validate_usb_profile_gates
    target, report = base.validate(root, source, stock_path, patch_path, compiler)
    report.pop("alpha9_gatt_values_preserved")
    stock = fw.boot.load_stock_image(stock_path)
    n = struct.unpack_from("<I", stock, 0x18)[0]
    m = struct.unpack_from("<I", stock, n + 0x18)[0]
    if 0x5000 + n + 4 + m + 4 != 0x286B0 or stock[0x286B0 - 0x5000 :] != bytes(336):
        raise ValueError(
            "Tail data region is not immediately after the exact complete stock peer."
        )
    # All other original native HOGP attributes must be byte-identical to stock.
    native = bytearray(stock[0x1B5C8 - 0x5000 : 0x1BA90 - 0x5000])
    for address, value in (
        (0x1B61C, 0x847FDC),
        (0x1B724, 0x847FD4),
        (0x1B92C, 198),
        (0x1B934, 0x847DA0 + 156),
    ):
        struct.pack_into("<I", native, address - 0x1B5C8, value)
    rumble = int.from_bytes(target[0x1B8F0 - 0x5000 : 0x1B8F4 - 0x5000], "little")
    struct.pack_into("<I", native, 0x1B8F0 - 0x1B5C8, rumble)
    if bytes(native) != target[0x1B5C8 - 0x5000 : 0x1BA90 - 0x5000]:
        raise ValueError("Unreviewed native GATT attribute change.")
    elf = source / "patches/u2w/build/switch1/patch.elf"
    symbols = subprocess.check_output(
        [str(compiler / "tc32-elf-nm"), "-S", "--defined-only", str(elf)], text=True
    )
    tail = []
    for address, length, kind, name in re.findall(
        r"^([0-9a-f]+) ([0-9a-f]+) (\w) (\S+)$", symbols, re.MULTILINE
    ):
        address, length = int(address, 16), int(length, 16)
        if 0x286B0 <= address < 0x28800:
            if (
                kind not in "Rr"
                or name not in ("ha_report_map", "ha_aux_map", "elite_adv_data")
                or address + length > 0x28800
            ):
                raise ValueError(
                    "Only reviewed descriptor/advertising data may occupy the tail."
                )
            tail.append(name)
    if set(tail) != {"ha_report_map", "ha_aux_map", "elite_adv_data"}:
        raise ValueError("Missing tail descriptor symbols.")
    dis = (elf.parent / "patch.dis").read_text()
    functions = dict(
        re.findall(
            r"^[0-9a-f]+ <([^>]+)>:\n(.*?)(?=\n[0-9a-f]+ <|\Z)",
            dis,
            re.MULTILINE | re.DOTALL,
        )
    )
    allowed = {
        "ha_subscription_write",
        "ha_encrypted",
        "ha_link_ready",
        "ha_clock",
        "enqueue",
        "mask",
    }
    pending = ["ha_subscription_write"]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        if name.split(".")[0] not in allowed or name not in functions:
            raise ValueError("Unreviewed CCCD IRQ call: " + name)
        seen.add(name)
        pending += re.findall(r"\btjl\s+[0-9a-f]+ <([^>]+)>", functions[name])
    worker = functions.get("s2_ble_app_loop_hook", "")
    gate = functions.get("ha_active", "")
    if (
        "<ha_update>" not in worker
        or "<ha_active>" not in worker
        or "0x00845f77" not in gate
        or "<ha_native_transport>" not in gate
    ):
        raise ValueError(
            "Main-loop subscription worker lacks its mode/USB gate or journal call."
        )
    if "<stock_set_rumble>" in functions.get("ha_rumble", ""):
        raise ValueError("Rumble IRQ must only queue motor work.")
    # New slot selector is the existing immutable community resolver/scanner,
    # with new mode identities and the original GPIO USB exclusion intact.
    mac = functions.get("s2_bt_mac_init_hook", "")
    if "0x00845f77" not in mac or "#64" not in mac or "#128" not in mac:
        raise ValueError("Restored selector lacks distinct Hybrid/Series identities.")
    report.update(
        full_hybrid_gatt_verified=True,
        native_gatt_only_reviewed_fields=True,
        tail_after_complete_peer=True,
        tail_data_only=True,
        subscription_irq_queues_only=True,
        subscription_main_gate_verified=True,
        runtime_bytes=424,
        native_map_overlay_address=0x847DA0 + 156,
        sidecar_bytes=12,
        unified_regular_profile_bank=True,
        hardware_tested=False,
    )
    return target, report


def simulate(root, flash, stock, patch):
    return module("full_alpha_simulation", ALPHA / "validate.py").simulate(
        root, flash, stock, patch
    )


def simulate_source(flash, stock, patch):
    return module("full_windows_simulation", WINDOWS / "validate.py").simulate_source(
        flash, stock, patch
    )
