"""Ultimate 2 Studio and its two source-pinned adapters."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = ROOT / "controller" / "upstream"
BACKEND = ROOT / "backend" / "upstream"
for source in (FIRMWARE / "tools", BACKEND / "src"):
    if not source.is_dir():
        raise RuntimeError(
            "Initialize the source dependencies with git submodule update --init"
        )
    sys.path.insert(0, str(source))
VERSION = "0.3.4"
