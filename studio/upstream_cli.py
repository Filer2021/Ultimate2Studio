"""Run the pinned upstream flasher's read-only preflight through Linux hidraw."""

import argparse
import sys
import hidraw
import u2w_boot
import flash
from . import patch_layout


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--path", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--base")
    source.add_argument("--restore")
    parser.add_argument("--patch")
    args = parser.parse_args()
    if bool(args.base) != bool(args.patch):
        parser.error("Use a stock base with a controller patch, or select stock restore.")
    u2w_boot.hid = hidraw
    patch_layout.enable(u2w_boot)
    params = ["--restore", args.restore] if args.restore else ["--base", args.base, "--patch", args.patch]
    sys.argv = [sys.argv[0], "--path", args.path, *params]
    return flash.main()


if __name__ == "__main__":
    sys.exit(main())
