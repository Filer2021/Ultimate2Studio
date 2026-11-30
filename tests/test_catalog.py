"""The catalog exposes only this controller's Git manifests, newest first, with immutable identities."""

import json

from studio import catalog, firmware as fw


def test_catalog_filters_targets_and_keeps_commit_revisions(monkeypatch, tmp_path):
    monkeypatch.setattr(fw, "PATCHES", dict(fw.PATCHES))
    monkeypatch.setattr(fw, "PATCH_HASHES", dict(fw.PATCH_HASHES))
    monkeypatch.setattr(fw, "NAMES", dict(fw.NAMES))
    monkeypatch.setattr(fw, "vault", lambda: tmp_path / "backups")
    new, old, wrong = "a" * 40, "b" * 40, "c" * 40
    path = "dist/u2w-v1.10-switch2.patch.json"
    doc = dict(
        format="u2w-telink-patch-v1",
        base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,
        patched_image_sha256="d" * 64,
        sections=[],
    )
    payload = json.dumps(doc).encode()
    wrong_doc = dict(doc, base_image_sha256="0" * 64)

    def git(*args):
        if args[0] == "rev-parse":
            return new.encode()
        if args[0] == "rev-list":
            return chr(10).join([new, old, wrong]).encode()
        if args[0] == "log":
            if args[-1].endswith("switch1.patch.json"):
                return b""
            rows = [
                (new, "2026-11-29", "Controller change"),
                (old, "2026-11-28", "Same image"),
                (wrong, "2026-11-27", "Other target"),
            ]
            return chr(10).join(chr(9).join(row) for row in rows).encode()
        if args == ("show", f"{wrong}:{path}"):
            return json.dumps(wrong_doc).encode()
        assert args in [("show", f"{new}:{path}"), ("show", f"{old}:{path}")]
        return payload

    monkeypatch.setattr(catalog, "git", git)
    entries = catalog.versions()
    assert len(entries) == 1
    entry = entries[0]
    assert entry.commit == new and entry.newest and "Most recent" in entry.label
    assert fw.verified_patch(entry.key).read_bytes() == payload
    fw.PATCHES[entry.key].write_bytes(b"tampered")
    import pytest

    with pytest.raises(ValueError):
        fw.verified_patch(entry.key)


def test_new_patch_regions_need_compatibility_review():
    name, (address, limit) = next(iter(fw.boot.PATCH_SECTION_MAP.items()))
    section = dict(name=name, flash_addr=address, data_hex="00")
    assert catalog.compatible_layout(dict(sections=[section]))
    assert not catalog.compatible_layout(dict(sections=[section, section]))
    assert not catalog.compatible_layout(dict(sections=[dict(section, name=".unreviewed_usb_mode")]))
    assert not catalog.compatible_layout(dict(sections=[dict(section, flash_addr=address + 4)]))
    assert not catalog.compatible_layout(dict(sections=[dict(section, data_hex="00" * (limit + 1))]))
