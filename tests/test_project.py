import json
import pytest
from studio import project, firmware as fw


def test_release_manifest_rejects_wrong_target_and_missing_assets():
    release = dict(
        tag_name="v0.2.0",
        published_at="2026-11-30",
        assets=[
            dict(
                name="controller.patch.json",
                browser_download_url="https://github.com/Filer2021/Ultimate2Studio/releases/download/v0.2.0/controller.patch.json",
            )
        ],
    )
    patch = dict(
        name="Preferences",
        channel="experimental",
        asset="controller.patch.json",
        sha256="1" * 64,
        image_sha256="2" * 64,
    )
    doc = dict(
        schema=1,
        target="ultimate2-wireless-controller",
        base_image_sha256=fw.boot.STOCK_IMAGE_SHA256,
        patches=[patch],
    )
    entry = project.parse_manifest(json.dumps(doc), release)[0]
    assert entry.channel == "experimental" and entry.key == "studio-" + "1" * 64
    doc["target"] = "ultimate2-bluetooth-receiver"
    with pytest.raises(ValueError, match="unsupported"):
        project.parse_manifest(json.dumps(doc), release)
    doc["target"] = "ultimate2-wireless-controller"
    release["assets"] = []
    with pytest.raises(ValueError, match="missing"):
        project.parse_manifest(json.dumps(doc), release)


def test_downloaded_studio_patch_requires_release_hash(monkeypatch, tmp_path):
    monkeypatch.setattr(fw, "vault", lambda: tmp_path / "backups")
    entry = project.StudioVersion(
        "studio-" + "1" * 64,
        "Test",
        "v0.2",
        "2026",
        "experimental",
        "",
        "https://github.com/Filer2021/Ultimate2Studio/asset",
        "1" * 64,
        "2" * 64,
    )
    monkeypatch.setattr(project, "get", lambda url: b"not the expected patch")
    with pytest.raises(ValueError, match="SHA-256"):
        project.download(entry)
    assert not project.cache().exists()
