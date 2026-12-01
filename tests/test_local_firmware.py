import json

from studio import local_firmware as local, firmware as fw


def test_local_development_build_registration_and_corruption(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for name in ("PATCHES", "PATCH_HASHES", "NAMES"):
        monkeypatch.setattr(fw, name, dict(getattr(fw, name)))
    folder = fw.vault().parent / "builds/test"
    folder.mkdir(parents=True)
    raw = fw.PATCHES["switch2"].read_bytes()
    (folder / "test.patch.json").write_bytes(raw)
    doc = dict(
        schema=1,
        target="ultimate2-wireless-controller",
        community_revision=fw.PIN,
        base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,
        variant="switch2",
        channel="experimental",
        protocol=1,
        version="0.1.0-dev.1",
        source_sha256="a" * 64,
        build_id="a" * 16,
        patch="test.patch.json",
        patch_sha256=fw.boot.sha256(raw),
        image_sha256=json.loads(raw)["patched_image_sha256"],
    )
    manifest = folder / "build.json"
    manifest.write_text(json.dumps(doc))
    entries = local.builds()
    assert len(entries) == 1 and entries[0].label.startswith("Local · 0.1.0-dev.1")
    assert fw.verified_patch(entries[0].key).read_bytes() == raw
    (folder / "test.patch.json").write_bytes(raw + b" ")
    assert not local.builds()
    (folder / "test.patch.json").write_bytes(raw)
    doc["patch"] = "../test.patch.json"
    manifest.write_text(json.dumps(doc))
    assert not local.builds()


def test_alpha_requires_independent_offline_validation(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for name in ("PATCHES", "PATCH_HASHES", "NAMES"):
        monkeypatch.setattr(fw, name, dict(getattr(fw, name)))
    folder = fw.vault().parent / "builds/alpha"
    folder.mkdir(parents=True)
    raw = fw.PATCHES["switch2"].read_bytes()
    (folder / "alpha.patch.json").write_bytes(raw)
    digest = json.loads(raw)["patched_image_sha256"]
    doc = dict(
        schema=1,
        target="ultimate2-wireless-controller",
        community_revision=fw.PIN,
        base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,
        variant="hybrid",
        channel="experimental",
        protocol=1,
        version="0.1.0-alpha.1",
        source_sha256="b" * 64,
        build_id="b" * 16,
        patch="alpha.patch.json",
        patch_sha256=fw.boot.sha256(raw),
        image_sha256=digest,
        stage="alpha",
        validation_status="offline-passed",
    )
    manifest = folder / "build.json"
    for validation in (None, [], {}, {"peer_preserved": True}):
        doc["validation"] = validation
        manifest.write_text(json.dumps(doc))
        assert not local.builds()
    doc["validation"] = {
        key: True
        for key in (
            "app_reconstructed",
            "checksums_verified",
            "peer_preserved",
            "no_undefined_symbols",
            "stack_reserved",
            "irq_queues_only",
        )
    }
    doc["validation"]["application_sha256"] = digest
    manifest.write_text(json.dumps(doc))
    entry = local.builds()[0]
    assert entry.variant == "hybrid"
    doc.update(stage="beta", version="0.1.0-beta.1")
    manifest.write_text(json.dumps(doc))
    assert local.builds()[0].version == "0.1.0-beta.1"
    doc["stage"] = "unknown"
    manifest.write_text(json.dumps(doc))
    assert not local.builds()
    doc["stage"] = "beta"
    doc["withdrawn"] = True
    manifest.write_text(json.dumps(doc))
    assert not local.builds()
    assert fw.verified_patch(entry.key).read_bytes() == raw
    assert entry.key in fw.NAMES  # Installed alpha remains identifiable.
    doc.pop("withdrawn")
    doc["validation"]["application_sha256"] = "0" * 64
    manifest.write_text(json.dumps(doc))
    assert not local.builds()
