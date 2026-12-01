#!/usr/bin/env bash
# Run as your normal desktop user. This installs a managed, updatable copy.
set -eu
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  echo 'Usage: bash Install-Ultimate2Studio.sh [--rollback]'
  exit 0
fi
if [[ ${1:-} != '' && ${1:-} != --rollback ]] || [[ $# -gt 1 ]]; then
  echo 'Unknown option. Use --help.' >&2; exit 2
fi
if [[ $EUID -eq 0 ]]; then echo 'Run this installer as your normal desktop user.' >&2; exit 1; fi
if ! command -v pacman >/dev/null; then echo 'This installer supports Arch-based Linux (including CachyOS, Arch and EndeavourOS).' >&2; exit 1; fi
if [[ ${1:-} != --rollback ]]; then
  echo 'Ultimate 2 Studio — Arch / CachyOS installer'
  echo 'Pacman will install the required packages and perform the normal Arch system update.'
  sudo pacman -Syu --needed python python-pip pyside6 python-evdev hidapi base-devel linux-api-headers polkit curl
fi
task_dir=$(mktemp -d)
trap 'rm -rf "$task_dir"' EXIT
curl --fail --location --show-error --proto '=https' --proto-redir '=https' \
  'https://github.com/Filer2021/Ultimate2Studio/releases/latest/download/studio-installer.py' \
  --output "$task_dir/studio-installer.py"
python3 "$task_dir/studio-installer.py" "$@"
