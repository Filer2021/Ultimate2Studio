"""Run production mapper/USB/native mode checks against the full integration."""

import subprocess

from prepare import ALPHA, HERE, replace


def tests(source, output):
    text = (ALPHA / "test_alpha.c").read_text()
    text = text.replace("flash[2][HA_RECORD_SIZE]", "flash[2][4096]").replace(
        "base + HA_RECORD_SIZE", "base + 4096"
    )
    text = replace(
        text,
        "memset(record(a, HA_RECORD_SIZE), 255, HA_RECORD_SIZE);",
        "memset(record(a, 4096), 255, 4096);",
    )
    text = (
        text.replace("cut <= (int)HA_RECORD_SIZE", "cut <= (int)HA_RECORD_SIZE + 12")
        .replace("cut <= HA_RECORD_SIZE", "cut <= HA_RECORD_SIZE + 12")
        .replace("cut == HA_RECORD_SIZE", "cut == HA_RECORD_SIZE + 12")
    )
    text = replace(
        text,
        "CHECK(n == 38);\n    memcpy(pad_body, p, 38);",
        "CHECK(n == 16);\n    memcpy(pad_body, p, 16);",
    )
    text = replace(text, "pnp[3] == 5", "pnp[3] == 0x13")
    text = replace(text, "  HA->control = 0;", "  HA->control = HA->aux_control = 0;")
    text = replace(text, "  HA->control = 1;", "  HA->control = HA->aux_control = 1;")
    text = replace(
        text,
        "int main(void) {",
        (HERE / "test_full.c").read_text() + "\nint main(void) {",
    )
    text = replace(text, "  wheel_tests();", "  wheel_tests();\n  full_tests();")
    text = replace(text, "static int fail_report;", "static int fail_report;\nstatic int inject_rumble;")
    text = replace(text, "  motor_calls++;", """  motor_calls++;
  if (inject_rumble) {
    inject_rumble = 0;
    uint8_t next[17] = {0}; next[2]=11; next[11]=75; next[16]=1;
    ha_rumble(next);
  }""")
    # Keep schema migration and interrupted RGB writes from the released suite;
    # replace only its obsolete per-profile effect-replay expectations.
    start = text.index("  lighting_theme = 2;\n", text.index("static void lighting_tests("))
    end = text.index("  memcpy(flash, saved_flash, sizeof(flash));", start)
    text = text[:start] + (HERE / "test_lighting.inc").read_text() + text[end:]
    text = replace(text, "HA->light_applied == 255 && HA->light_current == 255", "HA->light_applied == 255 && !HA->upload_owned")
    host = output / "test-integrated.c"
    host.write_text(text)
    p = source / "patches/u2w"
    binary = output / "test-full"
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
        str(p),
    ]
    command += [
        str(p / name)
        for name in (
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
    r = subprocess.run([str(binary)], check=False, capture_output=True, text=True)
    (output / "tests.txt").write_text(r.stdout + r.stderr)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    print(r.stdout.strip())
