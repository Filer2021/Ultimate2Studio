"""Private developer builds, kept separate from published GitHub releases."""

from dataclasses import dataclass
import json
import re
from pathlib import Path

from . import firmware as fw
from .patch_layout import broken_bluetooth_callback


@dataclass(frozen=True)
class LocalBuild:
    key: str
    version: str
    variant: str
    build_id: str
    image_sha256: str

    @property
    def label(self):
        variant = (
            "Hybrid BLE · Home + Y"
            if self.variant == "hybrid"
            else "Switch 2 BLE"
            if self.variant == "switch2"
            else "Switch 1 BLE"
        )
        return f"Local · {self.version} · {variant} · {self.build_id} · experimental"


def builds():
    entries = []
    for manifest in sorted(
        (fw.vault().parent / "builds").glob("*/build.json"), reverse=True
    ):
        try:
            doc = json.loads(manifest.read_bytes())
            validation = doc.get("validation", {}) if isinstance(doc, dict) else {}
            if not isinstance(validation, dict):
                continue
            if (
                doc["schema"] != 1
                or doc["target"] != "ultimate2-wireless-controller"
                or doc["community_revision"] != fw.PIN
                or doc["base_image_sha256"] != fw.boot.STOCK_IMAGE_SHA256
                or doc["variant"] not in ("switch1", "switch2", "hybrid")
                or doc["channel"] != "experimental"
                or doc["protocol"] != 1
                or not re.fullmatch(r"[0-9a-f]{64}", doc["source_sha256"])
                or doc["build_id"] != doc["source_sha256"][:16]
                or Path(doc["patch"]).name != doc["patch"]
            ):
                continue
            if doc["variant"] == "hybrid" and (
                doc.get("stage") not in ("alpha", "beta")
                or doc.get("validation_status") != "offline-passed"
                or not all(
                    validation.get(key) is True
                    for key in (
                        "app_reconstructed",
                        "checksums_verified",
                        "peer_preserved",
                        "no_undefined_symbols",
                        "stack_reserved",
                        "irq_queues_only",
                    )
                )
                or validation.get("application_sha256") != doc["image_sha256"]
            ):
                continue
            path = manifest.parent / doc["patch"]
            raw = path.read_bytes()
            patch = json.loads(raw)
            if (
                fw.boot.sha256(raw) != doc["patch_sha256"]
                or patch["format"] != "u2w-telink-patch-v1"
                or patch["base_image_sha256"] != fw.boot.STOCK_IMAGE_SHA256
                or patch["patched_image_sha256"] != doc["image_sha256"]
                or not re.fullmatch(r"[0-9a-f]{64}", doc["image_sha256"])
            ):
                continue
            key = "studio-local-" + doc["patch_sha256"]
            entry = LocalBuild(
                key,
                doc["version"],
                doc["variant"],
                doc["build_id"],
                doc["image_sha256"],
            )
            fw.PATCHES[key] = path
            fw.PATCH_HASHES[key] = doc["patch_sha256"]
            fw.NAMES[key] = "Studio · " + entry.label
            # Retain identity/backup recognition for a withdrawn build, but
            # do not offer it as a new installation target.
            if (
                not doc.get("withdrawn")
                and not broken_bluetooth_callback(patch)
                and key not in {e.key for e in entries}
            ):
                entries.append(entry)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return entries
