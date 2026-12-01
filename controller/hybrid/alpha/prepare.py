"""Strict source transforms for the immutable community baseline. No hardware IO."""

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Pinned integration boundary changed: {old[:75]!r}")
    return text.replace(old, new)


def function(text, start, end, new):
    begin = text.index(start)
    finish = text.index(end, begin)
    return text[:begin] + new + "\n\n" + text[finish:]


def persistence(upstream):
    marker = "#define S2_BOND_SECTOR        0x0002b000u"
    if upstream.count(marker) != 1:
        raise ValueError("Shared journal boundary changed")
    text = upstream[upstream.index(marker) :]
    text = replace(text,
        "rec[0] != 'S' || rec[1] != '2' || rec[2] != 'B' || rec[3] != 'D'",
        'ha_compare(rec, "S2BD", 4)')
    text = replace(text,
        "for (unsigned i = 0u; i < 22u; i++) rec[off + i] = cur[off + i];",
        "ha_copy(rec + off, cur + off, 22);")
    text = replace(text,
        "for (unsigned i = 0; i < sizeof(rec); i++) rec[i] = 0u;",
        "ha_zero(rec, sizeof(rec));")
    text = function(
        text,
        "static uint32_t s2_bond_latest(",
        "static void s2_rec_decode",
        """
static uint32_t s2_bond_latest(uint8_t *rec) {
    uint8_t backup[108];
    int primary_ok=ha_flash_valid(S2_BOND_SECTOR,rec);
    int backup_ok=ha_flash_valid(S2_BOND_BACKUP_SECTOR,backup);
    if(backup_ok&&(!primary_ok||(uint8_t)(s2_bond_generation(backup)-s2_bond_generation(rec))==1)){
        ha_copy(rec,backup,108);return S2_BOND_BACKUP_SECTOR;
    }
    return primary_ok?S2_BOND_SECTOR:0;
}""",
    )
    text = function(
        text,
        "static int s2_flash_commit_record(",
        "static void s2_copy_bonds_from_cur",
        """
static int s2_flash_commit_record(uint32_t latest,uint8_t rec[108]) {
    return ha_shared_commit(latest,rec);
}""",
    )
    text = function(
        text, "static uint16_t s2_crc16_byte(", "static uint16_t s2_bond_crc", ""
    )
    text = function(
        text,
        "static uint16_t s2_bond_crc(",
        "static int s2_bond_valid",
        """
static uint16_t s2_bond_crc(const uint8_t *rec) {
    uint16_t crc=ha_crc(rec,28);
    if(rec[26]>=3)crc=ha_crc_step(crc,rec+30,1);
    return ha_crc_step(crc,rec+32,s2_rec_crc_extra_len(rec[26]));
}""",
    )
    prefix = """#include "alpha.h"
#include "s2_state.h"
#ifdef HOST_TEST
extern void host_flash_read(uint32_t,uint32_t,uint8_t *);
extern void host_flash_write(uint32_t,uint32_t,const uint8_t *);
extern void host_flash_erase(uint32_t);
#else
extern void stock_flash_erase_sector(uint32_t);
extern void stock_flash_enable_writes(void);
extern void stock_flash_protect(void);
#endif
static int ha_flash_valid(uint32_t,uint8_t [108]);
static int ha_shared_commit(uint32_t,uint8_t [108]);
"""
    return prefix + text + "\n" + (HERE / "storage.c").read_text()


def integrate(source, build_id):
    p = source / "patches/u2w"
    header = (p / "s2_state.h").read_text()
    latch = "#define S2_STOCK_BT (*(volatile uint8_t *)0x00845f77u)"
    header = replace(
        header,
        latch,
        "#ifdef HOST_TEST\nextern uint8_t ha_host_latch;\n#define S2_STOCK_BT ha_host_latch\n#else\n"
        + latch
        + "\n#endif",
    )
    (p / "s2_state.h").write_text(header)
    original = (p / "sw1_proto.c").read_text()
    (p / "sw1_proto.c").write_text(persistence(original))
    for name in (
        "alpha.h",
        "mapper.c",
        "runtime.c",
        "management.c",
        "usb.c",
        "math.c",
        "lighting.c",
    ):
        shutil.copyfile(HERE / name, p / name)
    shutil.copyfile(HERE / "gatt.c", p / "sw1_gatt.c")
    shutil.copyfile(HERE / "hid.c", p / "alpha_hid.c")
    studio = HERE.parents[1] / "studio"
    shutil.copyfile(studio / "management.h", p / "management.h")
    management = (studio / "management.c").read_text()
    management = replace(
        management,
        '#include "management.h"',
        '#include "management.h"\n#include "alpha.h"\nextern int ha_command(uint8_t,const uint8_t *,unsigned,uint8_t *,uint8_t *);',
    )
    management = function(
        management, "uint16_t studio_crc(", "int studio_management(",
        "uint16_t studio_crc(const uint8_t *p, unsigned n) { return ha_crc(p,n); }",
    )
    management = replace(
        management,
        "#ifdef SW1_MODE\n                    1u,\n#else\n                    2u,\n#endif",
        "                    3u,",
    )
    management = replace(
        management,
        "0x0fu, /* USB XInput, USB DInput, read 24G preference, write preference */",
        "0xffu, /* Wired management + profiles + conditional mouse + Quick Layers. */",
    )
    management = replace(
        management,
        "1u, 0u, 1u, 0u, 1u, /* Wireless model, 0.1.0 development build 1 */",
        "1u, 0u, 1u, 0u, 130u, /* Wireless model, 0.1.0 beta build 2 (high bit) */",
    )
    management = replace(
        management,
        "} else status = (cmd >= 1u && cmd <= 3u) ? STUDIO_BAD_LENGTH : STUDIO_BAD_COMMAND;",
        "} else if (cmd >= 4u && cmd <= 12u) status = ha_command(cmd,q+9,q[7],r+9,r+7);\n            else status = (cmd >= 1u && cmd <= 3u) ? STUDIO_BAD_LENGTH : STUDIO_BAD_COMMAND;",
    )
    (p / "studio_management.c").write_text(management)
    (p / "studio_build.h").write_text(
        "#define STUDIO_BUILD_ID "
        + ", ".join("0x" + build_id[i : i + 2] for i in range(0, 16, 2))
        + "\n"
    )
    c = (p / "csa2.c").read_text()
    c = replace(c, '#include "s2_state.h"', '#include "s2_state.h"\n#include "alpha.h"')
    c = function(
        c,
        '__attribute__((section(".cave.init")))\nvoid ble_init_hook',
        "/* Hooked at 0xd59a",
        '__attribute__((section(".cave.init")))\nvoid ble_init_hook(void) { stock_ll_init_slave(); ha_init(); }',
    )
    c = replace(c, "mac[1] ^= 0x08u;", "mac[1] ^= 0x10u;")
    c = replace(
        c,
        "if (!S2_STOCK_BT && S2_STATE->q_count > 0u) {\n        sw1_flush_pending_replies();\n    }",
        "ha_loop();",
    )
    c = replace(c, "    stock_24g_init();", "    stock_24g_init();\n    ha_init();")
    c = replace(
        c,
        "void s2_usb_poll_hook(void) {",
        "void s2_usb_poll_hook(void) {\n    ha_usb_service();",
    )
    c = replace(
        c,
        "int s2_usb_vbus_hook(int update) {\n    s2_usb_check_vbus();",
        "int s2_usb_vbus_hook(int update) {\n    s2_usb_check_vbus();\n    ha_usb_detached();",
    )
    c = replace(
        c,
        "    return elite_notify_hook(conn, handle, value, len);",
        "    if (!S2_STOCK_BT) return ha_capture(value, len);\n    return elite_notify_hook(conn, handle, value, len);",
    )
    c = replace(
        c,
        "    stock_usb_out(buf, len);",
        "    extern int studio_usb_out(const uint8_t *, uint32_t);\n    if (studio_usb_out(buf, len)) return;\n    stock_usb_out(buf, len);",
    )
    (p / "csa2.c").write_text(c)
    elite = (p / "elite.c").read_text()
    elite = replace(elite, '#include <stdint.h>',
        '#include <stdint.h>\nextern void ha_copy(void *, const void *, unsigned);\nextern void ha_zero(void *, unsigned);')
    elite = replace(elite,
        'for (unsigned i = 15u; i < ELITE_REPORT_SIZE; ++i) out[i] = 0u;',
        'ha_zero(out + 15, ELITE_REPORT_SIZE - 15);')
    elite = replace(elite,
        'for (unsigned i = 0; i < 12u; ++i) out[22u + i] = stock[14u + i];',
        'ha_copy(out + 22, stock + 14, 12);')
    for name in ("map", "pnp", "name"):
        elite = replace(elite,
            f"for (unsigned i = 0; i < sizeof(elite_{name}_ram); ++i) elite_{name}_ram[i] = {name}[i];",
            f"ha_copy(elite_{name}_ram, {name}, sizeof(elite_{name}_ram));")
    elite = replace(
        elite,
        "static const uint8_t elite_hid_map[113]",
        "const uint8_t ha_report_map[113]",
    )
    (p / "elite.c").write_text(elite.replace("elite_hid_map", "ha_report_map"))
    hooks = (p / "hooks.s").read_text()
    hooks = replace(
        hooks,
        '#ifdef S2_BOND_DIAGNOSTICS\n    .section .hook_profile_leds, "ax"\n    .global _hook_profile_leds\n_hook_profile_leds:\n    tjl     s2_profile_led_slot_hook\n#endif',
        '    .section .hook_profile_leds, "ax"\n    tjl ha_profile_led\n    .section .hook_hybrid_profile, "ax"\n    tjl ha_profile_cycle\n    .section .hook_studio_config_out, "ax"\n    tjl studio_usb_config_out',
    )
    hooks = function(
        hooks,
        '    .section .cave.interval, "ax"',
        '    .section .hook_start_pairing, "ax"',
        """    .section .cave.interval, "ax"
    .global s2_conn_interval
s2_conn_interval:
    tsub r2,r1,#6
    tshftl r2,r2,#16
    tjex lr
""",
    )
    hooks = function(
        hooks,
        '    .section .cave.phy_update, "ax"',
        ".Lll_features:",
        """    .section .cave.phy_update, "ax"
s2_phy_update_dispatch:
    tloadr r0,.Lll_features
    tloadr r0,[r0,#0]
    tjex lr
    .align 2
""",
    )
    (p / "hooks.s").write_text(hooks)
    # Exact v1.10 calls to the transport accessor within profile operations.
    # Do not alter the accessor globally: BLE initialization must follow the
    # physical switch, including when a USB cable is later detached.
    with (p / "hooks.s").open("a") as out:
        out.write(
            '\n    .section .hook_profile_packet, "ax"\n    tjl ha_profile_packet\n'
        )
        for name in ("bank", "apply", "save"):
            out.write(
                f'\n    .section .hook_usb_profile_{name}, "ax"\n    tjl ha_profile_transport\n'
            )
    ld = (p / "link.ld").read_text()
    ld = replace(
        ld,
        "    /* Reserve 160 bytes",
        "    .hook_profile_packet 0x0000dbe0 : { *(.hook_profile_packet) }\n    /* Reserve 160 bytes",
    )
    ld = replace(
        ld,
        "        *elite.o(.text .text.*)",
        "        *(.cave_elite.usb)\n        *(.cave_elite.shared_data)\n        *elite.o(.text .text.*)",
    )
    profile_hooks = (("bank", 0xDA3E), ("apply", 0xDABE), ("save", 0xDCEE))
    ld = replace(
        ld,
        "    /* Reserve 160 bytes",
        "".join(
            f"    .hook_usb_profile_{name} 0x{address:08x} : {{ *(.hook_usb_profile_{name}) }}\n"
            for name, address in profile_hooks
        )
        + "    /* Reserve 160 bytes",
    )
    ld = replace(
        ld,
        ".elite_stack_top 0x000000d4 : { LONG(elite_map_ram) }",
        ".elite_stack_top 0x000000d4 : { LONG(elite_map_ram - 448) }",
    )
    ld = replace(
        ld,
        "    .hook_usb_out 0x00013b0e : { *(.hook_usb_out) }",
        "    .hook_usb_out 0x00013b0e : { *(.hook_usb_out) }\n    .hook_studio_config_out 0x00013b52 : { *(.hook_studio_config_out) }\n    .hook_hybrid_profile 0x000006e8 : { *(.hook_hybrid_profile) }",
    )
    # LONG expressions do not keep functions alive under this old linker GC.
    # ha_rumble is also rooted by the live Hybrid GATT table relocation.
    ld = replace(ld, "LONG(elite_rumble_hook + 1)", "LONG(ha_rumble + 1)")
    # Every patch section is a root; dead original console-only helpers can be collected.
    import re

    ld = re.sub(
        r"(?<!KEEP\()\*\((\.hook_[^)]+|\.elite_[^)]+|\.wired_dinput_desc)\)",
        r"KEEP(*(\1))",
        ld,
    )
    (p / "link.ld").write_text(ld)
    b = (p / "build.py").read_text()
    b = replace(
        b,
        '".elite_stack_top": 0x00D4',
        '".elite_stack_top": 0x00D4, ".hook_hybrid_profile": 0x06E8',
    )
    b = replace(
        b,
        '    "stock_is_non_ble": 0x0EEF8,',
        '    "stock_is_non_ble": 0x0EEF8,\n    "stock_profile_load": 0x0DA3C,',
    )
    b = replace(
        b,
        '    "stock_profile_load": 0x0DA3C,',
        '    "stock_profile_load": 0x0DA3C,\n    "stock_profile_apply": 0x0DAB4,\n    "stock_windows_read": 0x0E838,\n    "stock_uart_command": 0x1045C,',
    )
    b = replace(
        b,
        '    "stock_profile_apply": 0x0DAB4,',
        '    "stock_profile_apply": 0x0DAB4,\n    "ha_copy": 0x135F0,\n    "ha_compare": 0x13578,\n    "stock_memset": 0x135DC,',
    )
    b = replace(
        b,
        "ELITE_HOOK_STOCK = {",
        "ELITE_HOOK_STOCK = {\n"
        '    ".hook_profile_packet": "02 90 3c 9c",\n'
        '    ".hook_usb_profile_bank": "01 90 5b 9a",\n'
        '    ".hook_usb_profile_apply": "01 90 1b 9a",\n'
        '    ".hook_usb_profile_save": "01 90 03 99",',
    )
    b = replace(
        b,
        '    ".hook_usb_out": "fd 97 c7 99",',
        '    ".hook_usb_out": "fd 97 c7 99",\n    ".hook_studio_config_out": "fd 97 57 98",\n    ".hook_hybrid_profile": "0d 90 ee 9a",\n    ".hook_profile_leds": "0d 90 4e 99",',
    )
    b = replace(
        b,
        '    "stock_usb_ep4_send": 0x10EF8,',
        '    "stock_usb_ep4_send": 0x10EF8,\n    "stock_usb_config_send": 0x10F68,\n    "stock_usb_aux_out": 0x10C04,\n    "stock_profile_cycle": 0x0DCC8,',
    )
    b = replace(
        b,
        'else [s for s in PATCH_SECTIONS if s[0] != ".hook_profile_leds"]',
        "else list(PATCH_SECTIONS)",
    )
    b = replace(
        b,
        "    objs: list[str] = []",
        '    sources = ("elite.c", "alpha_all.c")\n    objs: list[str] = []',
    )
    b = replace(
        b,
        '"-fno-jump-tables", "-ffunction-sections"',
        '"-fno-jump-tables", "-fno-tree-pre", "-Wframe-larger-than=600", "-ffunction-sections"',
    )
    b = replace(b, '"--no-check-sections"]', '"--no-check-sections", "--gc-sections"]')
    b = replace(
        b,
        'ld_cmd += objs + ["-o", str(elf)]',
        'ld_cmd += objs + [run([gcc, "-print-libgcc-file-name"]).strip(), "-o", str(elf)]',
    )
    (p / "build.py").write_text(b)
    (p / "alpha_all.c").write_text(
        "".join(
            f'#include "{name}.c"\n'
            for name in (
                "csa2",
                "sw1_gatt",
                "sw1_proto",
                "mapper",
                "runtime",
                "management",
                "studio_management",
                "usb",
                "alpha_hid",
                "math",
                "lighting",
            )
        )
    )
    boot = source / "tools/u2w_boot.py"
    text = boot.read_text()
    text = replace(
        text,
        '    (".hook_usb_out", 0x13B0E, 4),',
        '    (".hook_usb_out", 0x13B0E, 4),\n    (".hook_studio_config_out", 0x13B52, 4),\n    (".hook_hybrid_profile", 0x056E8, 4),',
    )
    text = replace(
        text,
        "PATCH_SECTIONS: list[tuple[str, int, int]] = [",
        "PATCH_SECTIONS: list[tuple[str, int, int]] = [\n"
        '    (".hook_profile_packet", 0x0DBE0, 4),\n'
        + "".join(
            f'    (".hook_usb_profile_{name}", 0x{address:05X}, 4),\n'
            for name, address in profile_hooks
        ),
    )
    boot.write_text(text)
