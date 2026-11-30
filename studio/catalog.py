"""Controller patch revisions from Git objects. Fetching never changes the pinned source checkout."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import subprocess

from . import FIRMWARE
from . import firmware as fw


@dataclass(frozen=True)
class Version:
    key: str
    variant: str
    commit: str
    date: str
    title: str
    path: str
    image_hash: str
    newest: bool = False
    compatible: bool = True

    @property
    def label(self):
        variant = "Switch 2 BLE" if self.variant == "switch2" else "Switch 1 BLE"
        return (
            f"{self.date} · {self.commit[:10]} · {variant}"
            + (" · Most recent" if self.newest else "")
            + (" · Compatibility review needed" if not self.compatible else "")
        )

    @property
    def url(self):
        return fw.REPO_URL + "/commit/" + self.commit


def git(*args):
    return subprocess.check_output(["git", "-C", str(FIRMWARE), *args], timeout=60, stderr=subprocess.PIPE)


def checked_at():
    try:
        return (fw.vault().parent / "patches" / "last-refresh.txt").read_text().strip()
    except OSError:
        return ""


def fetch():
    subprocess.run(
        [
            "git",
            "-C",
            str(FIRMWARE),
            "fetch",
            "--no-tags",
            fw.REPO_URL,
            "+refs/heads/main:refs/remotes/upstream/main",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=90,
    )
    from zoneinfo import ZoneInfo

    stamp = datetime.now(timezone.utc).astimezone(ZoneInfo("Europe/Kyiv")).strftime("%Y-%m-%d %H:%M %Z")
    fw.boot.atomic_write_bytes(fw.vault().parent / "patches" / "last-refresh.txt", stamp.encode())
    return stamp


def versions():
    try:
        git("rev-parse", "--verify", "refs/remotes/upstream/main")
        ref = "refs/remotes/upstream/main"
    except subprocess.CalledProcessError:
        ref = fw.PIN
    entries = []
    directory = fw.vault().parent / "patches"
    for variant in ("switch2", "switch1"):
        path = f"dist/u2w-v1.10-{variant}.patch.json"
        history = git("log", "--format=%H%x09%cs%x09%s", ref, "--", path).decode().splitlines()
        seen = set()
        for line in history:
            sha, date, title = line.split("\t", 2)
            payload = git("show", f"{sha}:{path}")
            doc = json.loads(payload)
            if (
                doc.get("format") != "u2w-telink-patch-v1"
                or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
            ):
                continue
            digest = doc.get("patched_image_sha256")
            if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest) or digest in seen:
                continue
            seen.add(digest)
            key = f"community-{sha}-{variant}"
            # Keep the existing keys and known-good settings usable for the bundled patches.
            if fw.boot.sha256(payload) == fw.PATCH_HASHES[variant]:
                key = variant
            else:
                directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                cached = directory / f"{sha}-{variant}.patch.json"
                if not cached.exists() or cached.read_bytes() != payload:
                    fw.boot.atomic_write_bytes(cached, payload)
                fw.PATCHES[key] = cached
                fw.PATCH_HASHES[key] = fw.boot.sha256(payload)
                fw.NAMES[key] = f"Community · {date} · {sha[:10]} · {variant}"
            compatible = compatible_layout(doc)
            entries.append(Version(key, variant, sha, date, title, path, digest, len(seen) == 1, compatible))
    # Ancestry order disambiguates commits authored on the same date.
    ancestry = git("rev-list", ref).decode().splitlines()
    order = {sha: i for i, sha in enumerate(ancestry)}
    return sorted(entries, key=lambda item: (order[item.commit], item.variant))


def compatible_layout(doc):
    """A new base-compatible revision can still need new, unreviewed patch regions."""
    sections = doc.get("sections")
    if not isinstance(sections, list) or not sections:
        return False
    try:
        names = set()
        for section in sections:
            name = section["name"]
            if name in names or name not in fw.boot.PATCH_SECTION_MAP:
                return False
            names.add(name)
            address, maximum = fw.boot.PATCH_SECTION_MAP[name]
            if section["flash_addr"] != address or not 0 < len(bytes.fromhex(section["data_hex"])) <= maximum:
                return False
    except (KeyError, TypeError, ValueError):
        return False
    return True
