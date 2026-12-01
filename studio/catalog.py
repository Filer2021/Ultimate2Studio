"""Controller patch revisions from Git objects. Fetching never changes the pinned source checkout."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import subprocess
from urllib.request import Request, urlopen
from urllib.parse import urlencode

from . import FIRMWARE, ROOT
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
    return subprocess.check_output(
        ["git", "-C", str(FIRMWARE), *args], timeout=60, stderr=subprocess.PIPE
    )


def checked_at():
    try:
        return (fw.vault().parent / "patches" / "last-refresh.txt").read_text().strip()
    except OSError:
        return ""


def fetch():
    if (ROOT / ".studio-release.json").is_file():
        return portable_fetch()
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

    stamp = (
        datetime.now(timezone.utc)
        .astimezone(ZoneInfo("Europe/Kyiv"))
        .strftime("%Y-%m-%d %H:%M %Z")
    )
    fw.boot.atomic_write_bytes(
        fw.vault().parent / "patches" / "last-refresh.txt", stamp.encode()
    )
    return stamp


def versions():
    if (ROOT / ".studio-release.json").is_file():
        return portable_versions()
    try:
        return git_versions()
    except (OSError, subprocess.CalledProcessError):
        return portable_versions()


def portable_versions():
    """Audited bundled revisions also work without Git or a network."""
    for source in (
        fw.vault().parent / "patches/community-catalog.json",
        ROOT / "firmware/community-catalog.json",
    ):
        if source.is_file():
            try:
                entries = portable_entries(json.loads(source.read_bytes()))
                if entries:
                    return entries
            except (OSError, ValueError, KeyError, TypeError):
                continue
    entries = []
    for variant in ("switch2", "switch1"):
        path = fw.verified_patch(variant)
        doc = json.loads(path.read_bytes())
        entries.append(
            Version(
                variant,
                variant,
                fw.PIN,
                "Bundled",
                "Pinned community build",
                f"dist/u2w-v1.10-{variant}.patch.json",
                doc["patched_image_sha256"],
                True,
                compatible_layout(doc),
            )
        )
    return entries


def portable_entries(document):
    if (
        not isinstance(document, dict)
        or document.get("schema") != 1
        or not isinstance(document.get("entries"), list)
        or len(document["entries"]) > 400
    ):
        raise ValueError("Invalid portable community catalog.")
    entries, seen = [], {"switch1": set(), "switch2": set()}
    for item in document["entries"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid community catalog entry.")
        variant, sha, payload = item["variant"], item["commit"], item["payload"]
        if (
            variant not in seen
            or not re.fullmatch(r"[0-9a-f]{40}", sha)
            or not isinstance(payload, str)
            or len(payload) > 1024 * 1024
        ):
            raise ValueError("Invalid community revision.")
        payload = payload.encode()
        if fw.boot.sha256(payload) != item["sha256"]:
            raise ValueError("Community patch checksum differs.")
        doc = json.loads(payload)
        if not isinstance(doc, dict):
            raise ValueError("Invalid community patch document.")
        if (
            doc.get("format") != "u2w-telink-patch-v1"
            or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
        ):
            continue
        digest = doc.get("patched_image_sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid community image hash.")
        if digest in seen[variant]:
            continue
        seen[variant].add(digest)
        key = variant
        if fw.boot.sha256(payload) != fw.PATCH_HASHES[variant]:
            key = f"community-{sha}-{variant}"
            path = fw.vault().parent / "patches" / f"{sha}-{variant}.patch.json"
            fw.boot.atomic_write_bytes(path, payload)
            fw.PATCHES[key], fw.PATCH_HASHES[key] = path, fw.boot.sha256(payload)
            fw.NAMES[key] = f"Community · {item['date']} · {sha[:10]} · {variant}"
        entries.append(
            Version(
                key,
                variant,
                sha,
                item["date"],
                item["title"],
                f"dist/u2w-v1.10-{variant}.patch.json",
                digest,
                len(seen[variant]) == 1,
                compatible_layout(doc),
            )
        )
    return entries


def community_read(url, maximum):
    prefixes = (
        "https://api.github.com/repos/ClosetPie107/8bitdo-u2w-custom-firmware/",
        "https://raw.githubusercontent.com/ClosetPie107/8bitdo-u2w-custom-firmware/",
    )
    if not url.startswith(prefixes):
        raise ValueError("Unexpected community firmware source.")
    with urlopen(
        Request(url, headers={"User-Agent": "Ultimate2Studio"}), timeout=25
    ) as response:
        if not response.url.startswith(prefixes):
            raise ValueError("Unexpected community download redirect.")
        payload = response.read(maximum + 1)
    if len(payload) > maximum:
        raise ValueError("Community catalog download exceeds its limit.")
    return payload


def portable_fetch():
    items = []
    for variant in ("switch2", "switch1"):
        path = f"dist/u2w-v1.10-{variant}.patch.json"
        for page in (1, 2):
            url = (
                "https://api.github.com/repos/ClosetPie107/8bitdo-u2w-custom-firmware/commits?"
                + urlencode(dict(path=path, sha="main", per_page=100, page=page))
            )
            commits = json.loads(community_read(url, 2 * 1024 * 1024))
            if not isinstance(commits, list) or len(commits) > 100:
                raise ValueError("Invalid community history response.")
            for entry in commits:
                sha = entry["sha"]
                if not re.fullmatch(r"[0-9a-f]{40}", sha):
                    raise ValueError("Invalid community commit.")
                payload = community_read(
                    f"https://raw.githubusercontent.com/ClosetPie107/8bitdo-u2w-custom-firmware/{sha}/{path}",
                    1024 * 1024,
                )
                items.append(
                    dict(
                        variant=variant,
                        commit=sha,
                        date=entry["commit"]["committer"]["date"][:10],
                        title=entry["commit"]["message"].splitlines()[0],
                        payload=payload.decode(),
                        sha256=fw.boot.sha256(payload),
                    )
                )
            if len(commits) < 100:
                break
    items.sort(key=lambda item: item["date"], reverse=True)
    document = dict(schema=1, entries=items)
    if not portable_entries(document):
        raise ValueError(
            "No compatible controller history was returned; previous catalog retained."
        )
    body = (json.dumps(document) + "\n").encode()
    if len(body) > 16 * 1024 * 1024:
        raise ValueError("Community catalog exceeds its cache limit.")
    directory = fw.vault().parent / "patches"
    fw.boot.atomic_write_bytes(directory / "community-catalog.json", body)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    fw.boot.atomic_write_bytes(directory / "last-refresh.txt", stamp.encode())
    return stamp


def git_versions():
    try:
        git("rev-parse", "--verify", "refs/remotes/upstream/main")
        ref = "refs/remotes/upstream/main"
    except subprocess.CalledProcessError:
        ref = fw.PIN
    entries = []
    directory = fw.vault().parent / "patches"
    for variant in ("switch2", "switch1"):
        path = f"dist/u2w-v1.10-{variant}.patch.json"
        history = (
            git("log", "--format=%H%x09%cs%x09%s", ref, "--", path)
            .decode()
            .splitlines()
        )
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
            if (
                not isinstance(digest, str)
                or not re.fullmatch("[0-9a-f]{64}", digest)
                or digest in seen
            ):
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
            entries.append(
                Version(
                    key,
                    variant,
                    sha,
                    date,
                    title,
                    path,
                    digest,
                    len(seen) == 1,
                    compatible,
                )
            )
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
            if (
                section["flash_addr"] != address
                or not 0 < len(bytes.fromhex(section["data_hex"])) <= maximum
            ):
                return False
    except (KeyError, TypeError, ValueError):
        return False
    return True
