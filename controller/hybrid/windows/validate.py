"""Validate the emitted Windows ABI, alongside the unchanged flash/stack guards."""

import hashlib
import re
import struct

from prepare import ALPHA, HERE, module

SERIES_MAP_SHA256 = "ed6f0bdd7b7646ccd67048596b986c3a2f93262a736596052d4df4d243452a38"


def validate_windows_gatt(root, stock, target, symbols):
    from studio import firmware as fw

    old = fw.boot.apply_patch_file(
        stock, root / "firmware/releases/0.1.0-alpha.9/hybrid-0.1.0-alpha.9.patch.json"
    )
    series = bytes.fromhex((HERE / "series-map.hex").read_text())
    if len(series) != 198 or hashlib.sha256(series).hexdigest() != SERIES_MAP_SHA256:
        raise ValueError("Pinned upstream Series report descriptor changed.")

    def table(image, address):
        def value(pointer, length):
            if 0x5000 <= pointer < 0x1CA68:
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
    expected[39][5] = 0x847DA0 + 435  # Target compile-time sizeof/offsetof guard.
    for index in (9, 18, 28, 42, 46):
        expected[index][6] = True
    actual, callbacks = table(target, int(current[1], 16))
    if actual != expected:
        changed = [i for i in range(48) if actual[i] != expected[i]]
        raise ValueError(f"Unexpected Windows GATT ABI changes at rows {changed}.")
    for index in (9, 18, 28, 42, 46):
        if callbacks[index] != int(callback[1], 16) + 1:
            raise ValueError("CCCD callback missing its resolved Thumb bit.")


def validate(root, source, stock_path, patch_path, compiler):
    # A separate module instance retains all existing stack, stock ABI, checksum,
    # peer, callback and USB guards. Only GATT parity is replaced with the exact
    # newly intended protocol above; the production validator stays untouched.
    base = module("windows_baseline_validation", ALPHA / "validate.py")
    base.validate_gatt_parity = validate_windows_gatt
    target, report = base.validate(root, source, stock_path, patch_path, compiler)
    report.pop("alpha9_gatt_values_preserved")
    dis = (source / "patches/u2w/build/switch1/patch.dis").read_text()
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
        "ha_clock",
        "ha_link_ready",
        "enqueue",
        "mask",
    }
    pending = ["ha_subscription_write"]
    checked = set()
    while pending:
        name = pending.pop()
        if name in checked:
            continue
        if name not in allowed or name not in functions:
            raise ValueError(
                "Unexpected call reachable from the CCCD interrupt: " + name
            )
        checked.add(name)
        pending += re.findall(r"\btjl\s+[0-9a-f]+ <([^>]+)>", functions[name])
    if "<ha_subscription_poll>" not in functions.get("ha_loop", ""):
        raise ValueError("Missing main-loop subscription worker.")
    mac = functions.get("s2_bt_mac_init_hook", "")
    if "0x00845f77" not in mac or "#64" not in mac:
        raise ValueError("Windows personality latch / distinct MAC hook missing.")
    report.update(
        windows_gatt_values_verified=True,
        subscription_irq_queues_only=True,
        subscriptions_saved_in_main_loop=True,
        runtime_bytes=436,
        series_report_body_bytes=16,
        series_descriptor_sha256=SERIES_MAP_SHA256,
        windows_hardware_tested=False,
    )
    return target, report


def simulate(root, flash, stock, patch):
    return module("windows_baseline_simulation", ALPHA / "validate.py").simulate(
        root, flash, stock, patch
    )


def simulate_source(flash_path, stock_path, patch_path):
    """Install and restore an arbitrary verified source image, entirely in RAM."""
    from studio import firmware as fw

    raw = flash_path.read_bytes()
    fw.check_dump(raw)
    stock = fw.boot.load_stock_image(stock_path)
    target = fw.boot.apply_patch_file(stock, patch_path)
    current = bytearray(raw)
    plan = fw.sector_plan(current, target)
    for address in plan:
        current[address : address + 4096] = fw.boot.expected_sector_bytes(
            target, address
        )
    if (
        current[fw.APP] != target
        or current[: fw.boot.APP_START] != raw[: fw.boot.APP_START]
        or current[fw.boot.APP_END :] != raw[fw.boot.APP_END :]
    ):
        raise ValueError("Source installation simulation changed protected bytes.")
    for address in fw.sector_plan(current, raw[fw.APP]):
        current[address : address + 4096] = fw.boot.expected_sector_bytes(
            raw[fw.APP], address
        )
    if bytes(current) != raw:
        raise ValueError("Exact source rollback simulation failed.")
    return {
        "sector_count": len(plan),
        "header_last": not plan or plan[-1] == fw.boot.APP_START,
        "protected_bytes_identical": True,
        "source_round_trip_identical": True,
        "source_application_sha256": fw.boot.sha256(raw[fw.APP]),
        "hardware_tested": False,
    }
