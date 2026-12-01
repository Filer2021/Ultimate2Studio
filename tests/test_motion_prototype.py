"""Gyro DSP proof only: no firmware artifact and no hardware calls."""
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_relative_gyro_prototype_and_hold_release_barriers(tmp_path):
    output = tmp_path / "gyro"
    subprocess.run([
        sys.executable, str(ROOT / "scripts/probe-hybrid-motion"),
        "--host-only", "--output", str(output),
    ], check=True, capture_output=True, text=True)
    report = json.loads((output / "motion-probe.json").read_text())
    assert report["prototype_only"] and report["flashable"] is False
    assert "checks passed" in report["host_tests"]
    assert not (output / "build.json").exists()
    assert not list(output.glob("*.patch.json"))
