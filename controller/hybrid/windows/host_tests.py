"""Run the existing mapper suite against the separate Windows integration.

Only the deliberately removed native BLE paths, changed report ABI and extra
six committed sidecar bytes differ. Production tests remain untouched.
"""

import subprocess
from pathlib import Path

from prepare import ALPHA, HERE, replace


def tests(source: Path, output: Path):
    text = (ALPHA / "test_alpha.c").read_text()
    text = text.replace("flash[2][HA_RECORD_SIZE]", "flash[2][4096]")
    text = text.replace("base + HA_RECORD_SIZE", "base + 4096")
    text = replace(
        text,
        "memset(record(a, HA_RECORD_SIZE), 255, HA_RECORD_SIZE);",
        "memset(record(a, 4096), 255, 4096);",
    )
    text = text.replace("cut <= (int)HA_RECORD_SIZE", "cut <= (int)HA_RECORD_SIZE + 6")
    text = text.replace("cut <= HA_RECORD_SIZE", "cut <= HA_RECORD_SIZE + 6")
    text = text.replace("cut == HA_RECORD_SIZE", "cut == HA_RECORD_SIZE + 6")
    text = replace(
        text,
        "CHECK(n == 38);\n    memcpy(pad_body, p, 38);",
        "CHECK(n == 16);\n    memcpy(pad_body, p, 16);",
    )
    text = replace(text, "pnp[3] == 5", "pnp[3] == 0x13")
    start = text.index("  ha_host_latch = 1;\n  rumble[2] = 7;")
    end = text.index("  ha_host_latch = 0;", start)
    text = (
        text[:start]
        + "  rumble[2] = 7;\n  ha_rumble(rumble);\n  CHECK(HA->rumbling == 1); /* Native body rejected in Series-only test. */\n"
        + text[end:]
    )
    text = replace(text, "  HA->control = 0;", "  HA->control = HA->aux_control = 0;")
    text = replace(text, "  HA->control = 1;", "  HA->control = HA->aux_control = 1;")
    start = text.index(
        "  /* Original native/Elite Bluetooth keep the Android profile bank. */"
    )
    end = text.index("  model_tuning = 0;", start)
    text = text[:start] + text[end:]
    start = text.index(
        "  ha_host_latch = 1; /* Native Bluetooth retains its independent Android bank. */"
    )
    end = text.index("  /* During hot-plug", start)
    text = text[:start] + text[end:]
    text = replace(
        text,
        "int main(void) {",
        (HERE / "test_windows.c").read_text() + "\nint main(void) {",
    )
    text = replace(text, "  wheel_tests();", "  wheel_tests();\n  windows_tests();")
    host = output / "test-integrated.c"
    host.write_text(text)
    patches = source / "patches/u2w"
    binary = output / "test-windows"
    command = [
        "cc",
        "-std=gnu99",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-DHOST_TEST",
        "-DSW1_MODE",
        "-fsanitize=address,undefined",
        "-fno-omit-frame-pointer",
        "-I",
        str(patches),
    ]
    command += [
        str(patches / f)
        for f in (
            "mapper.c",
            "runtime.c",
            "sw1_gatt.c",
            "elite.c",
            "management.c",
            "studio_management.c",
            "usb.c",
            "alpha_hid.c",
            "math.c",
            "lighting.c",
            "subscriptions.c",
        )
    ]
    command += [str(host), "-o", str(binary)]
    subprocess.run(command, check=True)
    result = subprocess.run([str(binary)], check=False, capture_output=True, text=True)
    (output / "tests.txt").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    print(result.stdout.strip())
