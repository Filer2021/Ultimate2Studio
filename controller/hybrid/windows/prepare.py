"""Generate a separate single-personality Windows experiment from pinned sources."""

import hashlib
import importlib.util
import io
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ALPHA = HERE.parent / "alpha"
PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"
WINDOWS_PIN = "80fa983b7acfe44ee83dfb2a1b2adf657053edf9"
VERSION = "0.1.1-alpha.1"


def replace(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Windows integration boundary changed: " + a[:100])
    return s.replace(a, b)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def prepare(output):
    if (
        output.exists()
        or output.is_relative_to(ROOT)
        or any((p / ".git").exists() for p in (output, *output.parents))
    ):
        raise ValueError("Use a new private output directory outside Git checkouts.")
    h = hashlib.sha256((PIN + WINDOWS_PIN + VERSION).encode())
    for folder in (ALPHA, HERE):
        for p in sorted(folder.iterdir()):
            if p.suffix in (".py", ".c", ".h", ".inc", ".hex"):
                h.update(str(p.relative_to(ROOT)).encode() + b"\0" + p.read_bytes())
    for p in (
        ROOT / "controller/hybrid/hid.c",
        ROOT / "controller/studio/management.c",
        ROOT / "controller/studio/management.h",
    ):
        h.update(str(p.relative_to(ROOT)).encode() + b"\0" + p.read_bytes())
    digest = h.hexdigest()
    output.mkdir(parents=True, mode=0o700)
    with tarfile.open(
        fileobj=io.BytesIO(
            subprocess.check_output(
                ["git", "archive", PIN], cwd=ROOT / "controller/upstream"
            )
        )
    ) as t:
        t.extractall(output / "source", filter="data")
    source = output / "source"
    base = module("windows_baseline_prepare", ALPHA / "prepare.py")
    base.integrate(source, digest[:16])
    p = source / "patches/u2w"
    header = (p / "s2_state.h").read_text()
    header = replace(
        header,
        "#define S2_BT_ELITE_LATCH",
        "#undef S2_STOCK_BT\n#define S2_STOCK_BT 0u /* Windows experiment: one BLE personality. */\n#define S2_BT_ELITE_LATCH",
    )
    (p / "s2_state.h").write_text(header)
    c = (p / "csa2.c").read_text()
    begin = c.index("void s2_bt_mac_init_hook(")
    # Includes the original BLE-init hook between these markers; keep it.
    ble = c.index('__attribute__((section(".cave.init")))', begin)
    c = (
        c[:begin]
        + "void s2_bt_mac_init_hook(uint8_t mac[6], uint8_t len) {\n    (void)len;\n    s2_bt_boot_t b;\n    s2_cfg_load_bt(&b);\n    uint8_t changed=s2_slot_mode_get(b.slot_modes,1)!=S2_SLOT_MODE_S2;\n    b.slot=1; b.mode=S2_SLOT_MODE_S2;\n    b.slot_modes=s2_slot_mode_set(b.slot_modes,1,S2_SLOT_MODE_S2);\n    b.last_mode_slots=s2_slot_mode_set(b.last_mode_slots,S2_SLOT_MODE_S2,1);\n    b.cfg=(b.cfg & ~(S2_CFG_BT_STOCK|S2_CFG_BT_ELITE|S2_CFG_BT_SLOT_MASK)) | (1u<<S2_CFG_BT_SLOT_SHIFT);\n    if (s2_cfg_save_bt(&b, REG_PAIR_MODE==1 || changed) && changed)\n        s2_erase_smp_slot(kSmpSlotAddr[1]);\n    s2_derive_slot_mac(mac,1,b.mac_gen);\n    mac[1]^=0x40u;\n    *(volatile uint8_t *)0x00845f77u=0;\n}\n\n"
        + c[ble:]
    )
    start = c.index("int s2_smp_init_hook(")
    end = c.index("/* Hooked at 0xd5b2", start)
    c = (
        c[:start]
        + "int s2_smp_init_hook(void) {\n    REG_SMP_FLASH_ADDR = kSmpSlotAddr[1];\n    int r=stock_smp_init();\n    *(volatile uint32_t *)0x00844a30u=(uint32_t)&s2_l2cap_rx_tap;\n    return r;\n}\n\n"
        + c[end:]
    )
    (p / "csa2.c").write_text(c)
    head = (p / "alpha.h").read_text()
    head = replace(
        head, "#define HA_REPORT_MAP_SIZE 113u", "#define HA_REPORT_MAP_SIZE 198u"
    )
    pending = "typedef struct { uint32_t due; uint8_t mask, gen, seq, committed; } ha_sub_pending;\n"
    head = replace(
        head,
        "typedef struct {\n  ha_state mapper;",
        pending + "typedef struct {\n  ha_state mapper;",
    )
    head = replace(
        head,
        "  int32_t motion[3]; /* Pointer X/Y and fractional vertical wheel motion. */",
        "  int32_t motion[3]; /* Pointer X/Y and fractional vertical wheel motion. */\n  volatile ha_sub_pending sub;\n  uint8_t sub_slot, sub_gen;\n  volatile uint8_t sub_seen;\n  uint8_t aux_control;",
    )
    head += "\nvoid ha_subscription_restore(void);\nvoid ha_subscription_connect(void);\nvoid ha_subscription_disconnect(void);\nvoid ha_subscription_poll(void);\nint ha_subscription_write(void *);\n"
    head = replace(
        head,
        "typedef char ha_ram_fits",
        "typedef char windows_layout_check[(sizeof(ha_runtime)==436 && offsetof(ha_runtime,aux_control)==435) ? 1 : -1];\ntypedef char ha_ram_fits",
    )
    (p / "alpha.h").write_text(head)
    g = (p / "sw1_gatt.c").read_text()
    g = replace(
        g,
        "{2, 0x5e, 0x04, 0x05, 0x0b, 3, 0}",
        "{2, 0x5e, 0x04, 0x13, 0x0b, 0x09, 0x05}",
    )
    g = replace(
        g, "A(0, 1, 38, report_uuid, neutral", "A(0, 1, 16, report_uuid, neutral"
    )
    # Each HID service has independent suspend/exit-suspend state.
    g = replace(
        g,
        "A(0, 2, 1, control_uuid, RP(control), 0),\n    DECL(d_key)",
        "A(0, 2, 1, control_uuid, RP(aux_control), 0),\n    DECL(d_key)",
    )
    for field in ("service", "bat", "pad", "key", "mouse"):
        g = replace(
            g, f"RP(cccd_{field}), 0)", f"RP(cccd_{field}), ha_subscription_write)"
        )
    (p / "sw1_gatt.c").write_text(g)
    hid = (ALPHA / "hid.c").read_text()
    aux = hid[hid.index("const uint8_t ha_aux_map") :]
    values = bytes.fromhex((HERE / "series-map.hex").read_text())
    assert len(values) == 198
    (p / "alpha_hid.c").write_text(
        "/* SPDX-License-Identifier: MIT. Series map from ClosetPie107 "
        + WINDOWS_PIN
        + '; see upstream license. */\n#include "alpha.h"\nconst uint8_t ha_report_map[198] __attribute__((section(".cave_elite.sub_data"))) ={'
        + ",".join(hex(b) for b in values)
        + "};\n"
        + aux
    )
    elite = (p / "elite.c").read_text().split("#ifndef HOST_TEST")[0]
    start = elite.index("    ha_zero(out + 15, ELITE_REPORT_SIZE - 15);")
    end = elite.index("\n}\n", start)
    elite = (
        elite[:start]
        + "    out[15] = (stock[8] >> 7) & 1u; /* Mapped Square -> Share. */"
        + elite[end:]
    )
    elite = elite.replace("ELITE_REPORT_SIZE 38u", "ELITE_REPORT_SIZE 16u").replace(
        "out[38]", "out[16]"
    )
    scale_start = elite.index("static uint8_t elite_motor_scale(")
    scale_end = elite.index("int elite_decode_rumble(", scale_start)
    elite = (
        elite[:scale_start]
        + "/* Equivalent upstream strength conversion, avoiding narrow integer temporaries. */\nstatic unsigned elite_motor_scale(unsigned strength, unsigned loop_count) {\n    if (strength >= 100u) return 255u;\n    if (loop_count) return (strength * 164u) >> 6;\n    unsigned scaled_square = strength * 2601u, root = 0u;\n    for (unsigned bit = 128u; bit; bit >>= 1) {\n        unsigned candidate = root + bit, midpoint = 2u*candidate-1u;\n        if (midpoint*midpoint <= scaled_square) root=candidate;\n    }\n    return root;\n}\n\n"
        + elite[scale_end:]
    )
    (p / "elite.c").write_text(elite)
    r = (p / "runtime.c").read_text()
    r = replace(
        r,
        "#define READY ha_link_ready(LL_STATE, ENCRYPTION)",
        '#define READY ha_link_ready(LL_STATE, ENCRYPTION)\nuint32_t ha_clock(void) { return TICK; }\n__attribute__((section(".cave_elite.sub"))) int ha_encrypted(void) { return READY; }',
    )
    r = replace(
        r,
        "  HA->last_battery = 255;",
        "  HA->last_battery = 255;\n  ha_subscription_restore();",
    )
    r = replace(
        r,
        "uint8_t ready = READY && HA->control == 1;",
        "uint8_t desktop_ready = READY && HA->aux_control == 1;\n  uint8_t ready = READY && (HA->control == 1 || desktop_ready);",
    )
    r = replace(
        r,
        "if (ready && !out.release && !out.motion_reset)",
        "if (desktop_ready && !out.release && !out.motion_reset)",
    )
    r = replace(
        r,
        "  if (HA->cccd_pad[0] & 1) {",
        "  if (HA->control == 1 && (HA->cccd_pad[0] & 1)) {",
    )
    r = (
        r.replace("report[38]", "report[16]")
        .replace("uint8_t[38]", "uint8_t[16]")
        .replace("send(HA_PAD_HANDLE, report, 38)", "send(HA_PAD_HANDLE, report, 16)")
    )
    r = replace(
        r,
        "  ha_transmit(&HA->tx, &out, available, notify, 0);",
        "  ha_transmit(&HA->tx, &out, desktop_ready ? available : 0, notify, 0);",
    )
    r = replace(
        r,
        "void sw1_on_ble_connect(void) { ha_init(); }",
        "void sw1_on_ble_connect(void) { ha_subscription_connect(); }",
    )
    r = replace(
        r,
        "  stock_set_rumble(0, 0, 0);\n  ha_init();",
        "  stock_set_rumble(0, 0, 0);\n  ha_subscription_disconnect();",
    )
    r = replace(
        r, "void ha_loop(void) {", "void ha_loop(void) {\n  ha_subscription_poll();"
    )
    (p / "runtime.c").write_text(r)
    light = p / "lighting.c"
    light.write_text(
        replace(
            light.read_text(),
            ' __attribute__((section(".cave_elite.shared_data")))',
            "",
        )
    )
    (p / "subscriptions.c").write_text((HERE / "subscriptions.c").read_text())
    ld = (p / "link.ld").read_text()
    ld = replace(
        ld,
        "        *(.cave_elite.usb)",
        "        *(.cave_elite.sub*)\n        *(.cave_elite.usb)",
    )
    (p / "link.ld").write_text(ld)
    build = (p / "build.py").read_text()
    build = replace(build, '"-fno-tree-pre",', '"-fno-tree-pre", "-fno-tree-sra",')
    (p / "build.py").write_text(build)
    allfile = (p / "alpha_all.c").read_text()
    (p / "alpha_all.c").write_text(allfile + '#include "subscriptions.c"\n')
    storage = p / "sw1_proto.c"
    s = storage.read_text()
    s = replace(
        s,
        "HA_INITIAL_EDIT, HA_TRIGGER_EDIT",
        "HA_INITIAL_EDIT, HA_TRIGGER_EDIT, HA_SUB_EDIT",
    )
    s = replace(
        s,
        "static int ha_commit(uint32_t latest",
        "static int sub_copy(uint32_t,uint32_t,const ha_edit *);\nstatic int ha_commit(uint32_t latest",
    )
    s = replace(
        s,
        "edit->kind == HA_COPY && source.schema",
        "(edit->kind == HA_COPY || edit->kind == HA_SUB_EDIT) && source.schema",
    )
    s = replace(
        s,
        "!s2_flash_program(dest, 108, header, 0)",
        "!sub_copy(latest,dest,edit) ||\n      !s2_flash_program(dest, 108, header, 0)",
    )
    start = s.index("static void s2_rec_decode(")
    end = s.index("void s2_cfg_load_bt(", start)
    s = (
        s[:start]
        + "/* Test images accept v6 prefix or factory defaults; older prefixes are read-only. */\nstatic void s2_rec_decode(const uint8_t *rec,int valid,s2_bt_boot_t *b) {\n    valid=valid && rec[26]==6;\n    b->cfg=valid ? rec[30]&S2_CFG_MODE_MASK : 0;\n    b->slot_modes=valid ? rec[38] : S2_DEFAULT_SLOT_MODES;\n    b->s2_bond_mask=valid ? rec[39]&15 : 0;\n    b->last_mode_slots=valid ? rec[40] : S2_DEFAULT_LAST_MODE_SLOTS;\n    b->slot=(b->cfg&S2_CFG_BT_SLOT_MASK)>>S2_CFG_BT_SLOT_SHIFT;\n    b->mode=s2_slot_mode_get(b->slot_modes,b->slot);\n    b->mac_gen=valid ? rec[32+b->slot] : 0;\n}\n\n"
        + s[end:]
    )
    s = replace(
        s,
        "    uint8_t gen = latest ? s2_rec_mac_gen(cur, b->slot) : 0u;",
        "    if (latest && cur[26]!=6) return 0; /* Preserve unsupported old prefix. */\n    uint8_t gen = latest ? s2_rec_mac_gen(cur, b->slot) : 0u;",
    )
    s = replace(
        s,
        "  if (edit->kind == HA_PROFILE_EDIT) {",
        "  if (source.address && header[26]!=6) return 0;\n  if (edit->kind == HA_PROFILE_EDIT) {",
    )
    begin = s.index("static uint8_t s2_rec_has_bond(")
    end = s.index("static uint8_t s2_rec_mode_flags(", begin)
    s = s[:begin] + s[end:]
    s += "\n" + (HERE / "subscriptions-storage.inc").read_text()
    storage.write_text(s)
    management = p / "studio_management.c"
    s = management.read_text()
    s = replace(
        s,
        "1u, 0u, 1u, 0u, 131u, /* Wireless model, 0.1.0 beta build 3 (high bit) */",
        "1u, 0u, 1u, 1u, 1u, /* Wireless model, isolated Windows 0.1.1-alpha.1 */",
    )
    begin = s.index("} else if ((cmd == STUDIO_GET_24G")
    end = s.index("} else if (cmd >= 4u", begin)
    s = s[:begin] + s[end:]
    s = replace(
        s,
        "0xffu, /* Wired management + profiles + conditional mouse + Quick Layers. */",
        "0xf3u, /* Test: USB + Hybrid; 24G preference UI omitted, hardware shortcuts retained. */",
    )
    management.write_text(s)
    return source, digest
