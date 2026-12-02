"""Versioned Studio firmware patches from the project's public GitHub repository.

Only JSON is downloaded. No downloaded code is executed and nothing is flashed.
"""

import json
import re
from dataclasses import dataclass
from urllib.request import Request, urlopen

from . import ROOT, VERSION
from . import firmware as fw
from .catalog import compatible_layout
from .patch_layout import broken_bluetooth_callback

REPOSITORY = "Filer2021/Ultimate2Studio"
RAW = f"https://raw.githubusercontent.com/{REPOSITORY}/"
CATALOG_URL = RAW + "main/firmware/catalog-v2.json"
MAX_PATCH = 1024 * 1024


@dataclass(frozen=True)
class PublishedBuild:
    key: str
    version: str
    build_id: str
    image_sha256: str
    tested: bool
    compatible: bool
    minimum_studio: str
    issue: str = ""
    tested_platforms: tuple[str, ...] = ()
    compatibility_note: str = ""

    @property
    def label(self):
        status = self.issue or (
            (
                "Recommended beta · "
                + " + ".join(self.tested_platforms or ("Linux",))
                + " tested"
                if "-beta." in self.version
                else "Owner-tested on Linux"
            )
            if self.tested
            else "Hardware test pending"
        )
        return (
            f"{self.version} · Hybrid BLE · {status}"
            + (" · Compatibility limits" if self.compatibility_note else "")
            + (
                ""
                if self.compatible or self.issue
                else f" · Needs Studio {self.minimum_studio}"
            )
        )


def _version(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError("Invalid minimum Studio version.")
    return tuple(int(v) for v in value.split("."))


def _read(url, maximum):
    if not url.startswith(RAW):
        raise ValueError("Firmware downloads must come from the Studio repository.")
    with urlopen(
        Request(url, headers={"User-Agent": "Ultimate2Studio/" + VERSION}), timeout=20
    ) as response:
        if not response.url.startswith(RAW):
            raise ValueError("Unexpected firmware redirect.")
        payload = response.read(maximum + 1)
    if len(payload) > maximum:
        raise ValueError("Firmware download exceeds its size limit.")
    return payload


def _catalog(raw):
    doc = json.loads(raw)
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != 1
        or doc.get("repository") != REPOSITORY
    ):
        raise ValueError("Unsupported Studio firmware catalog.")
    releases = doc.get("releases")
    if not isinstance(releases, list) or len(releases) > 40:
        raise ValueError("Invalid Studio release list.")
    seen = set()
    for entry in releases:
        fields = (
            "version",
            "artifact_revision",
            "patch",
            "patch_sha256",
            "image_sha256",
            "source_sha256",
            "build_id",
            "minimum_studio",
        )
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(k), str) for k in fields
        ):
            raise ValueError("Invalid Studio firmware entry types.")
        if (
            not isinstance(entry, dict)
            or entry.get("target") != "ultimate2-wireless-controller"
            or entry.get("community_revision") != fw.PIN
            or entry.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
            or entry.get("build_id") != entry.get("source_sha256", "")[:16]
            or not re.fullmatch(
                r"\d+\.\d+\.\d+-(?:alpha|beta)\.\d+", entry.get("version", "")
            )
            or not re.fullmatch(r"[0-9a-f]{40}", entry.get("artifact_revision", ""))
            or not re.fullmatch(
                r"firmware/releases/[a-z0-9.-]+/[a-z0-9.-]+\.patch\.json",
                entry.get("patch", ""),
            )
            or type(entry.get("owner_tested_linux")) is not bool
            or type(entry.get("owner_tested_windows", False)) is not bool
            or type(entry.get("status_revision", 0)) is not int
            or not 0 <= entry.get("status_revision", 0) <= 1000000
            or not isinstance(entry.get("compatibility_note", ""), str)
            or len(entry.get("compatibility_note", "")) > 1024
        ):
            raise ValueError("Invalid Studio firmware entry.")
        for field in ("patch_sha256", "image_sha256", "source_sha256"):
            if not re.fullmatch(r"[0-9a-f]{64}", entry.get(field, "")):
                raise ValueError("Invalid Studio firmware hash.")
        _version(entry.get("minimum_studio"))
        validation = entry.get("validation")
        if not isinstance(validation, dict) or not all(
            validation.get(k) is True
            for k in (
                "app_reconstructed",
                "checksums_verified",
                "peer_preserved",
                "no_undefined_symbols",
                "stack_reserved",
                "irq_queues_only",
            )
        ):
            raise ValueError(
                "Studio firmware is missing its offline validation record."
            )
        if entry["patch_sha256"] in seen:
            raise ValueError("Duplicate Studio firmware image.")
        seen.add(entry["patch_sha256"])
    return releases


def _check(entry, raw):
    if len(raw) > MAX_PATCH or fw.boot.sha256(raw) != entry["patch_sha256"]:
        raise ValueError("Studio patch SHA-256 verification failed.")
    doc = json.loads(raw)
    if (
        not isinstance(doc, dict)
        or doc.get("format") != "u2w-telink-patch-v1"
        or doc.get("base_image_sha256") != fw.boot.STOCK_IMAGE_SHA256
        or doc.get("patched_image_sha256") != entry["image_sha256"]
        or not compatible_layout(doc)
    ):
        raise ValueError("Studio patch is outside the reviewed target/layout.")


def _folder():
    return fw.vault().parent / "studio-firmware"


def refresh(log=print):
    raw = _read(CATALOG_URL, 128 * 1024)
    entries = _catalog(raw)
    folder = _folder()
    for entry in entries:
        path = folder / (entry["patch_sha256"] + ".patch.json")
        payload = path.read_bytes() if path.is_file() else b""
        if fw.boot.sha256(payload) != entry["patch_sha256"]:
            payload = _read(
                RAW + entry["artifact_revision"] + "/" + entry["patch"], MAX_PATCH
            )
        _check(entry, payload)
        fw.boot.atomic_write_bytes(path, payload)
        log("Verified Studio firmware · " + entry["version"])
    fw.boot.atomic_write_bytes(folder / "catalog-v2.json", raw)
    return builds()


def builds():
    folder = _folder()
    manifest = folder / "catalog-v2.json"
    if not manifest.is_file():
        manifest = ROOT / "firmware/catalog-v2.json"
    if not manifest.is_file():
        return []
    entries = _catalog(manifest.read_bytes())
    # Status can be corrected or revoked as well as promoted. A newer status
    # revision wins in either direction, independent of firmware version/hash.
    # Unversioned historical catalogs retain the old promotion-only fallback.
    bundled_catalog = ROOT / "firmware/catalog-v2.json"
    if manifest != bundled_catalog and bundled_catalog.is_file():
        by_hash = {entry["patch_sha256"]: entry for entry in entries}
        for entry in _catalog(bundled_catalog.read_bytes()):
            previous = by_hash.get(entry["patch_sha256"])
            versioned = previous is not None and (
                entry.get("status_revision", 0) or previous.get("status_revision", 0)
            )
            if (
                previous is None
                or versioned
                and entry.get("status_revision", 0) > previous.get("status_revision", 0)
                or not versioned
                and (
                    entry["owner_tested_linux"]
                    and not previous["owner_tested_linux"]
                    or entry.get("owner_tested_windows", False)
                    and not previous.get("owner_tested_windows", False)
                )
            ):
                by_hash[entry["patch_sha256"]] = entry
        entries = list(by_hash.values())
    result = []
    for entry in entries:
        path = folder / (entry["patch_sha256"] + ".patch.json")
        if not path.is_file():
            bundled = ROOT / entry["patch"]
            if not bundled.is_file():
                continue
            payload = bundled.read_bytes()
            _check(entry, payload)
            fw.boot.atomic_write_bytes(path, payload)
        payload = path.read_bytes()
        _check(entry, payload)
        issue = (
            "Withdrawn: Bluetooth rumble reset"
            if broken_bluetooth_callback(json.loads(payload))
            else ""
        )
        # Keep older device-bound backup manifests and locally built identities usable.
        key = "studio-local-" + entry["patch_sha256"]
        fw.PATCHES[key] = path
        fw.PATCH_HASHES[key] = entry["patch_sha256"]
        fw.NAMES[key] = "Studio · " + entry["version"] + " · Hybrid BLE"
        result.append(
            PublishedBuild(
                key,
                entry["version"],
                entry["build_id"],
                entry["image_sha256"],
                entry["owner_tested_linux"],
                not issue and _version(VERSION) >= _version(entry["minimum_studio"]),
                entry["minimum_studio"],
                issue,
                tuple(
                    name
                    for name, field in (
                        ("Linux", "owner_tested_linux"),
                        ("Windows", "owner_tested_windows"),
                    )
                    if entry.get(field, False)
                ),
                entry.get("compatibility_note", ""),
            )
        )
    return sorted(
        result,
        key=lambda b: (
            *tuple(int(v) for v in re.findall(r"\d+", b.version))[:3],
            1 if "-beta." in b.version else 0,
            int(re.findall(r"\d+", b.version)[-1]),
        ),
        reverse=True,
    )
