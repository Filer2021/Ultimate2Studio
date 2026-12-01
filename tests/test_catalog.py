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


def test_release_without_git_history_starts_with_verified_bundled_patches(monkeypatch,tmp_path):
    (tmp_path/'.studio-release.json').write_text('{}')
    monkeypatch.setattr(catalog,'ROOT',tmp_path)
    monkeypatch.setattr(fw,'vault',lambda:tmp_path/'private/backups')
    monkeypatch.setattr(catalog,'git',lambda *a:(_ for _ in ()).throw(AssertionError('packaged app invoked Git')))
    versions=catalog.versions()
    assert {v.key for v in versions}=={'switch1','switch2'}
    assert all(v.commit==fw.PIN and v.compatible for v in versions)


def test_portable_snapshot_validates_hash_and_registers_history(monkeypatch,tmp_path):
    import pytest
    monkeypatch.setattr(fw,'vault',lambda:tmp_path/'backups')
    for name in ('PATCHES','PATCH_HASHES','NAMES'):monkeypatch.setattr(fw,name,dict(getattr(fw,name)))
    document=dict(format='u2w-telink-patch-v1',base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,patched_image_sha256='d'*64,sections=[])
    payload=json.dumps(document)
    item=dict(variant='switch2',commit='a'*40,date='2026-12-01',title='Updated build',payload=payload,sha256=fw.boot.sha256(payload.encode()))
    manifest=dict(schema=1,entries=[item])
    entries=catalog.portable_entries(manifest)
    assert len(entries)==1 and entries[0].newest and entries[0].commit=='a'*40
    assert fw.verified_patch(entries[0].key).read_bytes()==payload.encode()
    item['sha256']='0'*64
    with pytest.raises(ValueError,match='checksum'):catalog.portable_entries(manifest)


def test_portable_refresh_uses_public_api_and_keeps_previous_cache_on_failure(monkeypatch,tmp_path):
    import pytest
    monkeypatch.setattr(fw,'vault',lambda:tmp_path/'backups')
    for name in ('PATCHES','PATCH_HASHES','NAMES'):monkeypatch.setattr(fw,name,dict(getattr(fw,name)))
    doc=dict(format='u2w-telink-patch-v1',base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,patched_image_sha256='d'*64,sections=[])
    commit=dict(sha='a'*40,commit=dict(committer=dict(date='2026-12-01T12:00:00Z'),message='Latest controller build'))
    def read(url,limit):return json.dumps([commit] if '/commits?' in url else doc).encode()
    monkeypatch.setattr(catalog,'community_read',read)
    assert catalog.portable_fetch()
    path=tmp_path/'patches/community-catalog.json';saved=path.read_bytes()
    monkeypatch.setattr(catalog,'community_read',lambda *a:(_ for _ in ()).throw(OSError('offline')))
    with pytest.raises(OSError):catalog.portable_fetch()
    assert path.read_bytes()==saved
