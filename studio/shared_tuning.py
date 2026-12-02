"""Shared onboard tuning; Hybrid bindings and RGB remain independent."""

import copy
import math
import re
import secrets
from dataclasses import replace
from datetime import datetime, timezone

from ultimate2 import config

from . import device, firmware, hybrid, management
from .editor import Editor

NOTICE = (
    "Shared hardware tuning: Profile 1, 2 and 3 use the same stick / trigger ranges, "
    "stick / trigger options and motor settings in Customize and Bluetooth Hybrid "
    "(beta.2 or later). Saving here affects the matching profile in both modes. "
    "Normal and Quick Layer share this tuning. Button mappings and lighting stay separate."
)
GROUPS = ("sticks", "triggers", "special", "rumble", "xinput_rumble")


def supported(identity):
    match = re.fullmatch(
        r"(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta)\.(\d+))?", identity.version
    )
    if not match:
        return False
    major = tuple(map(int, match.group(1, 2, 3)))
    return major > (0, 1, 0) or (
        major == (0, 1, 0)
        and (match[4] is None or match[4] == "beta" and int(match[5]) >= 2)
    )


def global_lighting(identity):
    """The beta.3 lighting fix gives the stock LED peer sole effect ownership."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta)\.(\d+))?", identity.version)
    if not match:
        return False
    version = tuple(map(int, match.group(1, 2, 3)))
    return version > (0, 1, 1) or (
        version == (0, 1, 1)
        and (match[4] is None or match[4] == "beta" and int(match[5]) >= 3)
    )


def read(endpoint):
    with management.session(endpoint) as channel:
        snapshot = hybrid.read(channel)
    if supported(snapshot.identity):
        raw, theme = device.read_record(endpoint)
        if len(raw) != config.CFG_SIZE or config.decode(raw)["gamepad_mode"] != 3:
            raise ValueError(
                "Shared tuning requires the unified USB / receiver profile bank. Nothing was written."
            )
        snapshot = replace(snapshot, onboard=raw, onboard_theme=theme)
    return snapshot


def same_onboard(a, b):
    return a.onboard == b.onboard


def save(endpoint, saved, profiles, initial, quick, activation, lighting, wanted=None,
         *, lighting_theme=None):
    if lighting_theme is not None and (
        not global_lighting(saved.identity)
        or type(lighting_theme) is not int or lighting_theme not in (2, 3, 4, 5)
    ):
        raise ValueError("Global Hybrid lighting requires 0.1.1-beta.3 or later and a valid mode.")
    # Check both baselines before writing either independent persistent record.
    with management.session(endpoint) as channel:
        current = hybrid.read(channel)
    if not hybrid.same_settings(current, saved):
        raise ValueError(
            "Hybrid firmware or settings changed. Reload before saving. Nothing was written."
        )
    native_changed = wanted is not None and wanted != saved.onboard
    raw, theme = saved.onboard, saved.onboard_theme
    if native_changed:
        if not supported(saved.identity) or raw is None:
            raise ValueError("Shared tuning requires Hybrid beta.2 or later.")
        fresh, _ = device.read_record(endpoint)
        if fresh != raw:
            raise ValueError(
                "Customize / shared tuning changed on the controller. Reload before saving. Nothing was written."
            )
        folder = firmware.vault().parent / "hybrid-backups"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        name = (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: UP017 - Python 3.10 support
            + "-" + secrets.token_hex(3)
        )
        firmware.boot.atomic_write_bytes(folder / (name + "-onboard.bin"), raw)
        raw = device.write_record(endpoint, raw, wanted)
    try:
        with management.session(endpoint) as channel:
            result = hybrid.write(
                channel, saved, profiles, initial, quick, activation, lighting
            )
    except (OSError, ValueError, SystemExit) as exc:
        if native_changed:
            raise OSError(
                "Shared onboard tuning was saved and verified, but the separate Hybrid save failed. "
                "Reload before retrying; the previous onboard record is backed up locally. "
                + str(exc)
            ) from exc
        raise
    if lighting_theme is not None:
        try:
            device.set_theme(endpoint, lighting_theme)
        except (OSError, ValueError, SystemExit) as exc:
            raise OSError(
                "Hybrid settings were saved and verified, but the global lighting mode could not be confirmed. "
                "Reload before retrying; the controller's current mode may differ. " + str(exc)
            ) from exc
        theme = lighting_theme
    return replace(result, onboard=raw, onboard_theme=theme)


class SharedEditor(Editor):
    def gyro(self, layout):
        pass  # Do not expose or change native gyro routing from Hybrid Settings.

    def export_tuning(self):
        if self.raw is None:
            return None
        return [
            {
                g: copy.deepcopy(s[g]) if s[g]["flag"] == "enabled" else {"flag": "off"}
                for g in GROUPS
            }
            if s["flag"] == "enabled"
            else None
            for s in self.doc["slots"]
        ]

    def import_tuning(self, values):
        if self.raw is None or not isinstance(values, list) or len(values) != 3:
            raise ValueError(
                "Shared tuning requires beta.2 or later and three profile entries."
            )
        draft = copy.deepcopy(self.doc)
        for i, value in enumerate(values):
            if value is None:
                continue
            if not isinstance(value, dict) or set(value) != set(GROUPS):
                raise ValueError("Invalid shared tuning groups.")
            if draft["slots"][i]["flag"] != "enabled":
                raise ValueError(
                    f"Create / enable onboard Profile {i + 1} before importing its shared tuning."
                )
            for group, data in value.items():
                if data == {"flag": "off"}:
                    draft["slots"][i][group]["flag"] = "off"
                    continue
                template = self.defaults()[group]
                if (
                    not isinstance(data, dict)
                    or set(data) != set(template)
                    or data.get("flag") != "enabled"
                ):
                    raise ValueError("Invalid shared tuning fields.")
                if group == "special":
                    if not isinstance(data["features"], list) or any(
                        f not in config.FEATURES.values() for f in data["features"]
                    ):
                        raise ValueError("Unknown stick / trigger option.")
                else:
                    maximum = {
                        "sticks": 128,
                        "triggers": 255,
                        "xinput_rumble": 100,
                        "rumble": 1,
                    }[group]
                    for key, number in data.items():
                        if key == "flag":
                            continue
                        if (
                            type(number) not in (int, float)
                            or not math.isfinite(number)
                            or not 0 <= number <= maximum
                            or (group != "rumble" and type(number) != int)
                        ):
                            raise ValueError("Invalid shared tuning number.")
                    if group != "rumble" and any(
                        data[s + "_start"] > data[s + "_end"] for s in ("left", "right")
                    ):
                        raise ValueError("Shared tuning needs ordered ranges.")
                draft["slots"][i][group] = copy.deepcopy(data)
        self.doc = draft
