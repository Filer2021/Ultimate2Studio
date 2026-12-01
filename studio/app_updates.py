"""Verified GitHub app releases and per-user installs. Also a standalone installer.

No Qt, controller access, Git credentials or running-source mutation is involved.
"""

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
from urllib.request import Request, urlopen

REPOSITORY = "Filer2021/Ultimate2Studio"
API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
RELEASES = f"https://github.com/{REPOSITORY}/releases/"
ARCHIVE = "Ultimate2Studio-linux.tar.gz"
MANIFEST = "studio-update.json"
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_FILES = 10000


@dataclass(frozen=True)
class Release:
    version: str
    revision: str
    url: str
    archive_url: str
    sha256: str
    size: int


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError("Invalid Studio release version.")
    return tuple(map(int, value.split(".")))


def home():
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "ultimate2-studio/application"


def managed(root):
    root = Path(root).resolve()
    try:
        return (root / ".studio-release.json").is_file() and root.parent == (
            home() / "releases"
        ).resolve()
    except OSError:
        return False


def _download(url, limit, *, asset=False):
    expected = RELEASES if asset else f"https://api.github.com/repos/{REPOSITORY}/"
    if not url.startswith(expected):
        raise ValueError(
            "Studio updates must come from this project's GitHub releases."
        )
    request = Request(
        url,
        headers={
            "User-Agent": "Ultimate2Studio-updater",
            "Accept": "application/vnd.github+json"
            if not asset
            else "application/octet-stream",
        },
    )
    with urlopen(request, timeout=25) as response:
        final = urlparse(response.url)
        allowed = (
            {
                "github.com",
                "release-assets.githubusercontent.com",
                "objects.githubusercontent.com",
            }
            if asset
            else {"api.github.com"}
        )
        if final.scheme != "https" or final.hostname not in allowed:
            raise ValueError("Unexpected update download redirect.")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Studio update exceeds the download limit.")
    return data


def parse_release(document, manifest):
    if (
        not isinstance(document, dict)
        or document.get("draft") is not False
        or document.get("prerelease") is not False
    ):
        raise ValueError("Only published Studio application releases can be installed.")
    tag = document.get("tag_name", "")
    release_version = tag[1:] if tag.startswith("v") else ""
    version(release_version)
    expected = RELEASES + "download/" + tag + "/"
    assets = document.get("assets", [])
    if not isinstance(assets, list) or not all(isinstance(a, dict) for a in assets):
        raise ValueError("Invalid GitHub release assets.")
    matches = [
        a
        for a in assets
        if a.get("name") == ARCHIVE
        and a.get("browser_download_url") == expected + ARCHIVE
    ]
    if len(matches) != 1 or not isinstance(manifest, dict):
        raise ValueError("The release is missing its Studio install bundle.")
    if (
        manifest.get("schema") != 1
        or manifest.get("version") != release_version
        or manifest.get("target") != "arch-linux"
        or manifest.get("archive") != ARCHIVE
        or not isinstance(manifest.get("revision"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", manifest["revision"])
        or not isinstance(manifest.get("sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", manifest["sha256"])
        or type(manifest.get("size")) is not int
        or not 0 < manifest["size"] <= MAX_ARCHIVE
        or matches[0].get("size") != manifest["size"]
    ):
        raise ValueError("Invalid Studio update manifest.")
    return Release(
        release_version,
        manifest["revision"],
        RELEASES + "tag/" + tag,
        expected + ARCHIVE,
        manifest["sha256"],
        manifest["size"],
    )


def check():
    document = json.loads(_download(API, 1024 * 1024))
    if not isinstance(document, dict):
        raise ValueError("Invalid GitHub release response.")  # noqa: TRY004 - one validation error type for callers
    tag = document.get("tag_name", "")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError("The latest release has no supported application version.")
    expected = RELEASES + "download/" + tag + "/" + MANIFEST
    if not isinstance(document.get("assets"), list) or not all(
        isinstance(a, dict) for a in document["assets"]
    ):
        raise ValueError("Invalid GitHub release assets.")
    assets = [
        a
        for a in document.get("assets", [])
        if a.get("name") == MANIFEST and a.get("browser_download_url") == expected
    ]
    if len(assets) != 1:
        raise ValueError("This GitHub release has no automatic installer yet.")
    return parse_release(
        document, json.loads(_download(expected, 64 * 1024, asset=True))
    )


def extract(archive, destination):
    """Accept regular files/directories only, inside one bounded bundle root."""
    destination = Path(destination)
    seen, total = set(), 0
    with tarfile.open(archive, "r:gz") as tar:
        for number, member in enumerate(tar):
            parts = PurePosixPath(member.name).parts
            if (
                number >= MAX_FILES
                or not parts
                or parts[0] != "Ultimate2Studio"
                or any(p in ("..", ".git", ".venv") for p in parts)
                or member.name.startswith("/")
                or "\\" in member.name
                or member.name in seen
                or not 0 <= member.size <= MAX_EXPANDED
                or not (member.isfile() or member.isdir())
            ):
                raise ValueError("Unsafe or unsupported file in Studio update archive.")
            seen.add(member.name)
            total += member.size
            if total > MAX_EXPANDED:
                raise ValueError("Studio update expands beyond its size limit.")
            target = destination.joinpath(*parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    return destination / "Ultimate2Studio"


def _atomic_text(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + secrets.token_hex(6))
    try:
        temp.write_text(text)
        temp.chmod(mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _link(path, target):
    temp = path.with_name(path.name + "." + secrets.token_hex(6))
    try:
        temp.symlink_to(target)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@contextmanager
def install_lock():
    folder = home()
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (folder / "install.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                "Another Studio install or update is already running."
            ) from exc
        yield


def _run(command, cwd=None, log=print):
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, check=False
    )
    if result.stdout:
        log(result.stdout.strip())
    if result.returncode:
        raise OSError(
            (result.stderr or result.stdout or "Installer command failed.")[-4000:]
        )


def system_ready(root, interactive, log):
    if not shutil.which("pacman"):
        raise ValueError(
            "This installer currently supports Arch-based Linux, including CachyOS and EndeavourOS."
        )
    # Initial installation prepares system packages in the visible installer
    # terminal. Normal in-app updates reuse them, without a system upgrade.
    dependencies = (root / "packaging/arch-dependencies.txt").read_text().split()
    if not dependencies or any(
        not re.fullmatch(r"[a-z0-9][a-z0-9+_.-]*", p) for p in dependencies
    ):
        raise ValueError("Invalid Arch package list.")
    missing = [
        p
        for p in dependencies
        if subprocess.run(
            ["pacman", "-Q", p],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
    ]
    if missing:
        raise ValueError(
            "Required Arch packages are missing: "
            + ", ".join(missing)
            + ". Run the downloaded Install-Ultimate2Studio.sh again to install or repair system dependencies."
        )
    installed = Path("/etc/udev/rules.d/70-ultimate2-studio.rules")
    wanted = (root / "packaging/70-ultimate2-studio.rules").read_bytes()
    if not installed.is_file() or installed.read_bytes() != wanted:
        log(
            "Installing updated controller permissions; administrator authentication may appear."
        )
        if interactive:
            # Inherit the terminal for sudo's password prompt.
            subprocess.run(
                ["sudo", str(root / "scripts/install-device-rules")], check=True
            )
        else:
            _run(
                ["pkexec", "/usr/bin/bash", str(root / "scripts/install-device-rules")],
                log=log,
            )


def smoke(root, log=print):
    _run(
        [
            str(root / ".venv/bin/python"),
            "-c",
            "import os, tempfile; "
            "data=tempfile.TemporaryDirectory(prefix='studio-smoke-'); "
            "os.environ.update(QT_QPA_PLATFORM='offscreen',XDG_DATA_HOME=data.name,XDG_CONFIG_HOME=data.name); "
            "from PySide6.QtWidgets import QApplication; import hidraw, evdev; "
            "from studio import app; app.devices.enumerate_usb=lambda:(); "
            "q=QApplication([]); w=app.Window(); w.timer.stop(); w.app_update_timer.stop(); "
            "[(w.go(page),q.processEvents()) for page in app.SECTIONS]; "
            "assert w.versions; w.close(); q.processEvents(); data.cleanup()",
        ],
        cwd=root,
        log=log,
    )


def launcher():
    folder = home()
    path = folder / "launch"
    _atomic_text(
        path,
        "#!/bin/sh\nexec "
        + shlex.quote(str(folder / "current/run-studio"))
        + ' "$@"\n',
        0o755,
    )
    apps = (
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "applications"
    )
    value = (
        str(path)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
        .replace("%", "%%")
    )
    _atomic_text(
        apps / "ultimate2-studio.desktop",
        "\n".join(
            [
                "[Desktop Entry]",
                "Type=Application",
                "Name=Ultimate 2 Studio",
                "Comment=Configure your 8BitDo Ultimate 2 Wireless controller",
                f'Exec="{value}"',
                "Icon=input-gaming",
                "Terminal=false",
                "Categories=Settings;HardwareSettings;",
                "StartupNotify=true",
                "",
            ]
        ),
    )
    return path


def install(release, *, interactive=False, log=print):
    if os.geteuid() == 0:
        raise ValueError(
            "Install Studio as your normal desktop user. Only device permissions require administrator access."
        )
    with install_lock():
        folder = home()
        releases = folder / "releases"
        releases.mkdir(exist_ok=True)
        log("Downloading Studio " + release.version + "…")
        payload = _download(release.archive_url, MAX_ARCHIVE, asset=True)
        if (
            len(payload) != release.size
            or hashlib.sha256(payload).hexdigest() != release.sha256
        ):
            raise ValueError(
                "Studio archive SHA-256 / size check failed. The working version was not changed."
            )
        destination = releases / (
            release.version + "-" + release.sha256[:12] + "-" + secrets.token_hex(3)
        )
        activated = False
        try:
            with tempfile.TemporaryDirectory(prefix=".stage-", dir=folder) as stage:
                archive = Path(stage) / "release.tar.gz"
                archive.write_bytes(payload)
                unpacked = extract(archive, Path(stage) / "unpacked")
                marker = json.loads((unpacked / ".studio-release.json").read_text())
                if (
                    marker.get("version") != release.version
                    or marker.get("revision") != release.revision
                ):
                    raise ValueError(
                        "The update bundle does not match its release identity."
                    )
                unpacked.rename(destination)
            log("Preparing the new app separately from the running version…")
            _run(
                [str(destination / "scripts/setup"), "--arch"], cwd=destination, log=log
            )
            smoke(destination, log)
            system_ready(destination, interactive, log)
            old = (
                (folder / "current").resolve()
                if (folder / "current").is_symlink()
                else None
            )
            if (folder / "current").exists() and not (folder / "current").is_symlink():
                raise ValueError(
                    "The managed app's current entry is not a version link."
                )
            previous = folder / "previous"
            old_previous = os.readlink(previous) if previous.is_symlink() else None
            # Retain the old menu entry too: a failed first activation must not
            # replace a developer-checkout launcher with a broken managed one.
            desktop = folder.parents[1] / "applications/ultimate2-studio.desktop"
            before = [
                (
                    p,
                    p.read_text() if p.is_file() else None,
                    p.stat().st_mode & 0o777 if p.is_file() else 0o644,
                )
                for p in (folder / "launch", desktop)
            ]
            try:
                launcher()
                if old and old.is_dir():
                    _link(folder / "previous", old)
                _link(folder / "current", destination)
            except OSError:
                for path, content, mode in before:
                    if content is None:
                        path.unlink(missing_ok=True)
                    else:
                        _atomic_text(path, content, mode)
                if old_previous is None:
                    previous.unlink(missing_ok=True)
                else:
                    _link(previous, old_previous)
                raise
            activated = True
            log(
                "Studio "
                + release.version
                + " is ready. Controller settings and backups are preserved."
            )
            return destination
        finally:
            if not activated and destination.is_dir():
                shutil.rmtree(destination)


def rollback(log=print):
    with install_lock():
        folder = home()
        previous = (folder / "previous").resolve(strict=True)
        current = (folder / "current").resolve(strict=True)
        if (
            previous.parent != (folder / "releases").resolve()
            or current.parent != previous.parent
            or previous == current
        ):
            raise ValueError("No previous managed Studio installation is available.")
        smoke(previous, log)
        _link(folder / "current", previous)
        _link(folder / "previous", current)
        log("Previous Studio version restored. Controller firmware was not changed.")
        return previous


def restart(root, pid):
    # A separate stdlib process waits for the old GUI and its single-instance
    # lock to exit, rather than racing it or killing a running operation.
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--restart",
        str(pid),
        "--root",
        str(root),
    ]
    subprocess.Popen(
        command,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--restart", type=int)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    try:
        if args.restart:
            if args.root is None:
                parser.error("--restart requires --root")
            for _ in range(300):
                try:
                    os.kill(args.restart, 0)
                except ProcessLookupError:
                    subprocess.Popen(
                        [str(args.root / "run-studio")],
                        cwd=args.root,
                        start_new_session=True,
                    )
                    return
                time.sleep(0.1)
            raise OSError("Studio did not close; open the app again from your menu.")
        if args.rollback:
            rollback()
        else:
            install(check(), interactive=True)
        print("Open Ultimate 2 Studio from your application menu.")
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        tarfile.TarError,
    ) as exc:
        print("Studio installation did not complete: " + str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
