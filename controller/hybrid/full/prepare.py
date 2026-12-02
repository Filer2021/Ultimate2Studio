"""Restore mode/slot selection around the owner-tested Series Hybrid engine."""

import hashlib
import importlib.util
import io
import re
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WINDOWS = HERE.parent / "windows"
ALPHA = HERE.parent / "alpha"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


base_prepare = module("full_windows_prepare_api", WINDOWS / "prepare.py")
replace = base_prepare.replace
PIN = base_prepare.PIN
WINDOWS_PIN = base_prepare.WINDOWS_PIN
VERSION = "0.1.1-beta.3"


def prepare(output):
    h = hashlib.sha256((PIN + WINDOWS_PIN + VERSION).encode())
    for folder in (ALPHA, WINDOWS, HERE):
        for f in sorted(folder.iterdir()):
            if f.suffix in (".py", ".c", ".h", ".inc", ".hex"):
                h.update(str(f.relative_to(ROOT)).encode() + b"\0" + f.read_bytes())
    for f in (
        ROOT / "controller/hybrid/hid.c",
        ROOT / "controller/studio/management.c",
        ROOT / "controller/studio/management.h",
    ):
        h.update(str(f.relative_to(ROOT)).encode() + b"\0" + f.read_bytes())
    digest = h.hexdigest()
    baseline = module("full_windows_base_prepare", WINDOWS / "prepare.py")
    source, _ = baseline.prepare(output)
    # Keep the published experiment and beta sources unchanged. Generate a
    # separate baseline tree to restore their proven scanner/resolver paths.
    with tarfile.open(
        fileobj=io.BytesIO(
            subprocess.check_output(
                ["git", "archive", PIN], cwd=ROOT / "controller/upstream"
            )
        )
    ) as tar:
        tar.extractall(output / "baseline", filter="data")
    module("full_alpha_base_prepare", ALPHA / "prepare.py").integrate(
        output / "baseline", digest[:16]
    )
    p = source / "patches/u2w"
    old = output / "baseline/patches/u2w"
    (p / "studio_build.h").write_bytes((old / "studio_build.h").read_bytes())
    (p / "s2_state.h").write_bytes((old / "s2_state.h").read_bytes())
    head = (p / "alpha.h").read_text()
    head = head.replace("} ha_tx;", "} __attribute__((aligned(4))) ha_tx;").replace(
        "} ha_profile;", "} __attribute__((aligned(4))) ha_profile;"
    )
    head = replace(
        head,
        "  uint8_t legacy_motion_space[4]; /* Plus ABI padding: preserve GATT addresses. */",
        "  uint8_t aux_control; volatile uint8_t sub_seen; uint8_t sub_slot, sub_gen; /* Same four-byte ABI gap. */",
    )
    head = replace(
        head,
        "  uint8_t uploaded[16]; /* One bit for each staged profile byte. */",
        "  union { uint8_t uploaded[16]; volatile ha_sub_pending sub; }; /* USB upload / BLE queue, mutually exclusive. */",
    )
    head = replace(
        head,
        "  volatile ha_sub_pending sub;\n  uint8_t sub_slot, sub_gen;\n  volatile uint8_t sub_seen;\n  uint8_t aux_control;",
        "",
    )
    head = replace(
        head,
        "sizeof(ha_runtime)==436 && offsetof(ha_runtime,aux_control)==435",
        "sizeof(ha_runtime)==424 && offsetof(ha_runtime,aux_control)==28 && offsetof(ha_runtime,sub)==64 && offsetof(ha_runtime,profile)==156",
    )
    head = replace(head, "light_theme, light_current;", "light_theme, upload_owned;")
    head = replace(head, "  uint8_t rumbling, link_ready;", "  volatile uint8_t rumbling; uint8_t link_ready;")
    head = replace(head, "  uint8_t rumble_left, rumble_right;", "  volatile uint8_t rumble_left, rumble_right;")
    (p / "alpha.h").write_text(head)
    (p / "subscriptions.c").write_text((HERE / "subscriptions.c").read_text())

    c = (old / "csa2.c").read_text()
    c = replace(c, "mac[1] ^= 0x10u;", "mac[1] ^= 0x40u;")
    c = replace(
        c,
        "    S2_STOCK_BT = boot.mode == S2_SLOT_MODE_ELITE",
        "    if (boot.mode == S2_SLOT_MODE_ELITE) mac[1] ^= 0x80u; /* New Series identity, never reuse old Elite cache. */\n    S2_STOCK_BT = boot.mode == S2_SLOT_MODE_ELITE",
    )
    # Always stop motors on disconnect; native maps reside in unused mapper RAM
    # and must survive disconnect. ha_reload is guarded below in native modes.
    c = replace(
        c,
        "    if (!S2_STOCK_BT) {\n#ifdef SW1_MODE\n        sw1_on_ble_disconnect();",
        "    {\n#ifdef SW1_MODE\n        sw1_on_ble_disconnect();",
    )
    (p / "csa2.c").write_text(c)
    s = (old / "studio_management.c").read_text()
    s = replace(
        s,
        "1u, 0u, 1u, 0u, 131u, /* Wireless model, 0.1.0 beta build 3 (high bit) */",
        "1u, 0u, 1u, 1u, 131u, /* Wireless model, Series Hybrid 0.1.1-beta.3 */",
    )
    (p / "studio_management.c").write_text(s)
    r = (p / "runtime.c").read_text()
    r = replace(r, "  HA->light_current = 255;\n", "")
    r = replace(
        r,
        "    stock_set_rumble(HA->rumble_left, HA->rumble_right, 0);\n    HA->rumbling = 1;\n    HA->rumble_tick = TICK;",
        "    HA->rumbling = 1;\n    HA->rumble_tick = TICK;\n    stock_set_rumble(HA->rumble_left, HA->rumble_right, 0); /* A newer IRQ retains state 2. */",
    )
    r = replace(
        r,
        "  if (HA->rumbling && (uint32_t)(TICK - HA->rumble_tick) > 16000000u) {\n    stock_set_rumble(0, 0, 0);\n    HA->rumbling = 0;",
        "  if (HA->rumbling == 1 && (uint32_t)(TICK - HA->rumble_tick) > 16000000u) {\n    HA->rumbling = 0;\n    stock_set_rumble(0, 0, 0);",
    )
    r = replace(
        r,
        "void ha_reload(void) {",
        "void ha_reload(void) {\n  if (S2_STOCK_BT) return; /* Native report-map overlay is live. */",
    )
    r = replace(
        r,
        "#define READY ha_link_ready(LL_STATE, ENCRYPTION)",
        "#define READY ha_encrypted()",
    )
    r = replace(
        r,
        '__attribute__((section(".cave_elite.sub"))) int ha_encrypted(void) { return READY; }',
        '__attribute__((noinline,section(".cave_elite.sub"))) int ha_encrypted(void) { return ha_link_ready(LL_STATE, ENCRYPTION); }',
    )
    (p / "runtime.c").write_text(r)
    (p / "lighting.c").write_bytes((HERE / "lighting.c").read_bytes())
    management = (p / "management.c").read_text()
    management = replace(management, "    ha_zero(HA->uploaded, 16);", "    ha_zero(HA->uploaded, 16);\n    HA->upload_owned = 1;")
    (p / "management.c").write_text(management)
    usb = (p / "usb.c").read_text()
    usb = replace(usb, "HA->light_applied = HA->light_current = 255;", "HA->light_applied = 255;")
    usb = replace(
        usb,
        "  if (!CONNECTED && HA->magic == HA_INIT_MAGIC) {",
        "  if (!CONNECTED && HA->magic == HA_INIT_MAGIC) {\n    if (HA->upload_owned) {\n      ha_zero((void *)&HA->sub, sizeof(HA->sub));\n      HA->upload_owned = 0;\n    }",
    )
    (p / "usb.c").write_text(usb)
    elite = (p / "elite.c").read_text()
    elite += "\n" + (HERE / "native.c").read_text()
    (p / "elite.c").write_text(elite)
    sub = (p / "sw1_proto.c").read_text()
    # Current beta.2/beta.3/alpha.1 pairing prefix is v6; older prefixes remain
    # read-only exactly as in the working Windows experiment.
    begin = sub.index("/* SPDX-License-Identifier: MIT. Sidecar")
    sub = sub[:begin] + (HERE / "subscriptions-storage.inc").read_text()
    begin = sub.index("static unsigned s2_slot_bond_off(")
    end = sub.index("static uint8_t s2_bond_checksum(", begin)
    sub = sub[:begin] + sub[end:]
    sub = replace(
        sub, "HA_TRIGGER_EDIT, HA_SUB_EDIT", "HA_TRIGGER_EDIT, HA_SUB_EDIT, HA_BT_EDIT"
    )
    begin = sub.index("static int s2_flash_commit_record(")
    end = sub.index("void s2_cfg_save_flags(", begin)
    sub = sub[:begin] + (HERE / "save-bt.c").read_text() + "\n" + sub[end:]
    sub = replace(sub, "static int ha_shared_commit(uint32_t,uint8_t [108]);\n", "")
    begin = sub.index("static int ha_shared_commit(")
    end = sub.index("static uint16_t ha_load(", begin)
    sub = sub[:begin] + sub[end:]
    sub = (
        replace(
            sub,
            "  if (edit->kind == HA_PROFILE_EDIT) {",
            "  if(source.address && header[26]!=6)return 0;\n  if (edit->kind == HA_PROFILE_EDIT) {",
        )
        if "if (source.address && header[26]!=6) return 0;" not in sub
        else sub
    )
    sub = replace(
        sub,
        """  if (header[26] < 6)
    ha_zero(header + 42, 66);
  for (unsigned i = 0; i < 6; i++)
    header[32 + i] = source.address ? s2_rec_mac_gen(header, (uint8_t)i) : 0;""",
        "  /* v6 counters retained; a fresh header is already zeroed. */",
    )
    sub = replace(
        sub,
        "s2_rec_decode(header, source.address != 0, &b);",
        "s2_rec_decode(header, source.address != 0, &b);\n  if(edit->kind==HA_BT_EDIT)b=*(const s2_bt_boot_t *)edit->profile;",
    )
    sub = replace(
        sub,
        "  header[26] = 6;",
        "  if(edit->kind==HA_BT_EDIT && edit->index && b.slot<6)header[32+b.slot]=b.mac_gen;\n  header[26] = 6;",
    )
    sub += "\nstatic int ha_bt_update(const s2_bt_boot_t *b,unsigned bump){\n  const ha_edit edit={(const ha_profile *)b,HA_BT_EDIT,bump,0};\n  return ha_update(ha_current_crc(),&edit)==1;\n}\n"
    for name in ("ha_length", "ha_banks"):
        sub = replace(
            sub,
            "static unsigned " + name + "(",
            "__attribute__((noinline)) static unsigned " + name + "(",
        )
    sub = replace(
        sub,
        "  uint8_t cur[108];uint32_t latest=s2_bond_latest(cur);",
        "  uint8_t cur[108];uint32_t latest=s2_bond_latest(cur);\n  if(latest && cur[26]!=6)return 0;",
    )
    begin = sub.index("static uint8_t s2_rec_mode_flags(")
    end = sub.index("static uint8_t s2_rec_mac_gen(", begin)
    sub = (
        sub[:begin]
        + "static uint8_t s2_rec_mode_flags(const uint8_t *rec){return rec[30]&S2_CFG_MODE_MASK;}\n\n"
        + sub[end:]
    )
    begin = sub.index("static uint8_t s2_rec_mac_gen(")
    end = sub.index("static uint32_t s2_bond_latest(", begin)
    sub = (
        sub[:begin]
        + "static uint8_t s2_rec_mac_gen(const uint8_t *rec,uint8_t slot){return rec[26]==6 && slot<6 ? rec[32+slot]:0;}\n\n"
        + sub[end:]
    )
    sub = replace(
        sub,
        "static int ha_commit(",
        "__attribute__((noinline,noclone)) static int ha_commit(",
    )
    (p / "sw1_proto.c").write_text(sub)
    mapper = (p / "mapper.c").read_text()
    begin = mapper.index("static int ha_validate(")
    end = mapper.index("int ha_profile_valid(", begin)
    (p / "mapper.c").write_text(
        mapper[:begin] + (HERE / "validate-profile.c").read_text() + mapper[end:]
    )

    # Descriptor bytes only in the stock-zero tail immediately after the peer.
    hid = (
        (p / "alpha_hid.c")
        .read_text()
        .replace(".cave_elite.sub_data", ".cave_tail.data")
    )
    hid = replace(
        hid,
        "const uint8_t ha_aux_map[]",
        'const uint8_t ha_aux_map[] __attribute__((section(".cave_tail.data")))',
    )
    (p / "alpha_hid.c").write_text(hid)
    ld = (p / "link.ld").read_text()
    ld = replace(
        ld,
        "    .elite_map_ptr 0x0001b934 : { LONG(elite_map_ram) }",
        "    .elite_map_len 0x0001b92c : { LONG(198) }\n    .elite_map_ptr 0x0001b934 : { LONG(0x00847da0 + 156) }\n    .cave_tail 0x000286b0 : { *(.cave_tail*) }",
    )
    ld = replace(
        ld,
        "        *(.cave_elite.sub*)",
        "        *(.cave_elite.sub*)\n        *(.cave_elite.restore*)",
    )
    (p / "link.ld").write_text(ld)
    boot = source / "tools/u2w_boot.py"
    text = boot.read_text()
    text = replace(
        text,
        '    (".elite_map_ptr", 0x1B934, 4),',
        '    (".elite_map_ptr", 0x1B934, 4),\n    (".elite_map_len", 0x1B92C, 4),\n    (".cave_tail", 0x286B0, 0x150),',
    )
    text = text.replace(
        '(".cave", ".cave_elite")', '(".cave", ".cave_elite", ".cave_tail")'
    )
    boot.write_text(text)
    b = (p / "build.py").read_text()
    b = replace(
        b,
        "ELITE_HOOK_STOCK = {",
        'ELITE_HOOK_STOCK = {\n    ".elite_map_len": "71 00 00 00",',
    )
    b = b.replace('(".cave", ".cave_elite")', '(".cave", ".cave_elite", ".cave_tail")')
    b = replace(b, 'sources = ("elite.c", "alpha_all.c")', 'sources = ("alpha_all.c",)')
    b = replace(b, '"-fno-tree-sra",', '"-fno-tree-sra", "-fwhole-program",')
    (p / "alpha_all.c").write_text(
        (p / "alpha_all.c").read_text() + '#include "elite.c"\n'
    )
    # Assembly entry points and linker-only callback roots must stay public.
    roots = (
        "ble_init_hook",
        "ha_profile_cycle",
        "ha_profile_led",
        "ha_profile_packet",
        "ha_profile_transport",
        "s2_24g_init_hook",
        "s2_adv_data_hook",
        "s2_batt_notify_hook",
        "s2_ble_app_loop_hook",
        "s2_bond_count_hook",
        "s2_bt_mac_init_hook",
        "s2_conn_param_hook",
        "s2_connect_mtu_hook",
        "s2_dinput_notify_hook",
        "s2_disconnect_hook",
        "s2_gatt_init_hook",
        "s2_input_report_hook",
        "s2_scan_rsp_hook",
        "s2_smp_init_hook",
        "s2_start_pairing_hook",
        "s2_usb_init_hook",
        "s2_usb_out_hook",
        "s2_usb_poll_hook",
        "s2_usb_vbus_hook",
        "studio_usb_config_out",
        "ha_rumble",
        "__divsi3",
        "__udivsi3",
        "__umodsi3",
        "__modsi3",
        "ha_subscription_write",
        "ha_capture",
        "sw1_gatt_table",
    )
    relocate = (
        "ha_validate",
        "sub_read",
        "ha_source_at",
        "s2_rec_decode",
        "ha_crc_step",
        "ha_length",
        "crc_reply",
    )
    for f in p.glob("*.c"):
        text = f.read_text()
        for name in relocate:
            text = re.sub(
                r"(?m)^((?:static )?(?:unsigned|int|uint\d+_t|void) )(" + name + r"\()",
                r'__attribute__((section(".cave_elite.restore"))) \1\2',
                text,
            )
        text = text.replace(
            "__attribute__((noinline)) static unsigned ha_length(",
            '__attribute__((noinline,section(".cave_elite.restore"))) static unsigned ha_length(',
        )
        text = text.replace(
            "__attribute__((noinline)) void crc_reply(",
            '__attribute__((noinline,section(".cave_elite.restore"))) void crc_reply(',
        )
        text = text.replace(
            "const uint8_t elite_adv_data[30]=",
            'const uint8_t elite_adv_data[30] __attribute__((section(".cave_tail.data")))=',
        )

        for name in roots:
            text = re.sub(
                r"(?m)^((?:const )?(?:unsigned|int|int\d+_t|uint\d+_t|void|telink_attr_t) )("
                + name
                + r"\b)",
                r"__attribute__((externally_visible)) \1\2",
                text,
            )
        f.write_text(text)
    (p / "build.py").write_text(b)
    return source, digest
