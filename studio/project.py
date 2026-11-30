"""Discover Studio controller patches published as GitHub Release assets."""

from dataclasses import dataclass, asdict
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json, re
from . import firmware as fw

REPOSITORY = "Filer2021/Ultimate2Studio"
REPO_URL = "https://github.com/" + REPOSITORY
MANIFEST = "ultimate2-studio-firmware.json"
LIMIT = 1024 * 1024


@dataclass(frozen=True)
class StudioVersion:
    key: str
    name: str
    tag: str
    date: str
    channel: str
    description: str
    url: str
    sha256: str
    image_sha256: str


def get(url):
    with urlopen(
        Request(url, headers={"User-Agent": "Ultimate2Studio", "Accept": "application/vnd.github+json"}),
        timeout=25,
    ) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("The Studio release asset exceeds the expected size.")
    return raw


def cache():
    return fw.vault().parent / "studio-releases"


def parse_manifest(raw, release):
    doc = json.loads(raw)
    if (
        doc.get("schema") != 1
        or doc.get("target") != "ultimate2-wireless-controller"
        or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
    ):
        raise ValueError("The Studio release manifest targets an unsupported controller or stock base.")
    assets = {a["name"]: a["browser_download_url"] for a in release["assets"]}
    entries = []
    for patch in doc["patches"]:
        sha = patch["sha256"]
        image = patch["image_sha256"]
        if not re.fullmatch("[0-9a-f]{64}", sha) or not re.fullmatch("[0-9a-f]{64}", image):
            raise ValueError("The Studio release contains an invalid hash.")
        asset = patch["asset"]
        if asset not in assets:
            raise ValueError("A Studio patch asset is missing from the release.")
        channel = patch["channel"]
        if channel not in ("stable", "experimental"):
            raise ValueError("Unknown Studio firmware channel.")
        entries.append(
            StudioVersion(
                "studio-" + sha,
                patch["name"],
                release["tag_name"],
                release["published_at"],
                channel,
                patch.get("description", ""),
                assets[asset],
                sha,
                image,
            )
        )
    return entries


def register(entry):
    path = cache() / (entry.key + ".patch.json")
    if not path.is_file():
        return False
    raw = path.read_bytes()
    if fw.boot.sha256(raw) != entry.sha256:
        return False
    doc = json.loads(raw)
    if (
        doc.get("format") != "u2w-telink-patch-v1"
        or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
        or doc.get("patched_image_sha256") != entry.image_sha256
    ):
        raise ValueError("The Studio patch differs from its release manifest.")
    fw.PATCHES[entry.key] = path
    fw.PATCH_HASHES[entry.key] = entry.sha256
    fw.NAMES[entry.key] = f"Studio · {entry.name} · {entry.tag} · {entry.channel}"
    return True


def cached_versions():
    try:
        records = json.loads((cache() / "catalog.json").read_bytes())
        entries = [StudioVersion(**item) for item in records]
        for entry in entries:
            register(entry)
        return entries
    except (OSError, ValueError, TypeError):
        return []


def refresh():
    try:
        releases = json.loads(get(f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=100"))
    except HTTPError as exc:
        if exc.code == 404:
            return []
        raise
    entries = []
    for release in releases:
        if release["draft"]:
            continue
        asset = next((a for a in release["assets"] if a["name"] == MANIFEST), None)
        if asset:
            entries.extend(parse_manifest(get(asset["browser_download_url"]), release))
    entries.sort(key=lambda e: e.date, reverse=True)
    fw.boot.atomic_write_bytes(
        cache() / "catalog.json", json.dumps([asdict(e) for e in entries], indent=2).encode()
    )
    for entry in entries:
        register(entry)
    return entries


def download(entry):
    raw = get(entry.url)
    if fw.boot.sha256(raw) != entry.sha256:
        raise ValueError("The Studio patch SHA-256 does not match the release manifest.")
    doc = json.loads(raw)
    if (
        doc.get("format") != "u2w-telink-patch-v1"
        or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
        or doc.get("patched_image_sha256") != entry.image_sha256
    ):
        raise ValueError("The Studio patch has an incompatible format, stock base or output image.")
    path = cache() / (entry.key + ".patch.json")
    fw.boot.atomic_write_bytes(path, raw)
    register(entry)
    return path
