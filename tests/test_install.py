"""The end-user installer must deploy device access on installs and updates."""

import os
import subprocess

import pytest

from studio import ROOT


def test_installer_includes_device_rules_and_stops_on_setup_failure(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("Installer deliberately refuses root desktop installs")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    installer = scripts / "install"
    installer.write_bytes((ROOT / "scripts/install").read_bytes())
    installer.chmod(0o755)
    log = tmp_path / "calls"
    for name in ("setup", "install-device-rules", "install-launcher"):
        target = scripts / name
        target.write_text(
            f'#!/bin/sh\necho {name} "$@" >> "$TEST_INSTALL_LOG"\n'
            + ('exit "${TEST_SETUP_EXIT:-0}"\n' if name == "setup" else "")
        )
        target.chmod(0o755)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    sudo = fake_bin / "sudo"
    sudo.write_text('#!/bin/sh\nexec "$@"\n')
    sudo.chmod(0o755)
    env = dict(
        os.environ,
        PATH=str(fake_bin) + ":" + os.environ["PATH"],
        TEST_INSTALL_LOG=str(log),
    )
    subprocess.run([str(installer), "--arch"], env=env, check=True, capture_output=True)
    assert log.read_text().splitlines() == [
        "setup --arch",
        "install-device-rules",
        "install-launcher",
    ]
    log.unlink()
    result = subprocess.run(
        [str(installer), "--arch"],
        check=False,
        env=dict(env, TEST_SETUP_EXIT="1"),
        capture_output=True,
    )
    assert result.returncode and log.read_text().splitlines() == ["setup --arch"]


def test_bluetooth_hybrid_rule_targets_the_bluetooth_hid_identity():
    rules = (ROOT / "packaging/70-ultimate2-studio.rules").read_text()
    assert 'SUBSYSTEM=="hidraw", KERNELS=="0005:045E:0B05.*", TAG+="uaccess"' in rules
    assert 'SUBSYSTEM=="hidraw", KERNELS=="0005:045E:0B13.*", TAG+="uaccess"' in rules
    assert 'MODE="0666"' not in rules
