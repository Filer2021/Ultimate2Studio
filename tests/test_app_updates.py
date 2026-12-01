"""Updates must never replace the working app before verification and setup pass."""

import hashlib
import io
import json
import tarfile
from dataclasses import replace

import pytest

from studio import app_updates as u


def metadata():
    url = u.RELEASES + "download/v0.4.0/"
    return (
        dict(
            tag_name="v0.4.0",
            draft=False,
            prerelease=False,
            assets=[
                dict(name=u.ARCHIVE, browser_download_url=url + u.ARCHIVE, size=123)
            ],
        ),
        dict(
            schema=1,
            version="0.4.0",
            target="arch-linux",
            revision="a" * 40,
            archive=u.ARCHIVE,
            size=123,
            sha256="b" * 64,
        ),
    )


def test_release_identity_and_version_order():
    document, manifest = metadata()
    release = u.parse_release(document, manifest)
    assert release.version == "0.4.0"
    assert u.version("0.10.0") > u.version("0.9.9")
    assert release.url == u.RELEASES + "tag/v0.4.0"


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema", 2),
        ("target", "windows"),
        ("version", "0.4.1"),
        ("sha256", "invalid"),
        ("revision", "main"),
        ("size", True),
        ("size", u.MAX_ARCHIVE + 1),
        ("archive", "../bad"),
    ],
)
def test_invalid_manifest_is_refused(field, value):
    document, manifest = metadata()
    manifest[field] = value
    with pytest.raises(ValueError):
        u.parse_release(document, manifest)


@pytest.mark.parametrize(
    "field,value", [("draft", True), ("prerelease", True), ("tag_name", "nightly")]
)
def test_nonrelease_channel_is_refused(field, value):
    document, manifest = metadata()
    document[field] = value
    with pytest.raises(ValueError):
        u.parse_release(document, manifest)


def test_release_asset_cannot_switch_to_another_origin():
    document, manifest = metadata()
    document["assets"][0]["browser_download_url"] = "https://example.com/app.tar.gz"
    with pytest.raises(ValueError):
        u.parse_release(document, manifest)


def archive_bytes(entries):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name, body, kind in entries:
            member = tarfile.TarInfo(name)
            member.type = kind
            if kind == tarfile.REGTYPE:
                member.size = len(body)
                member.mode = 0o755 if name.endswith("/setup") else 0o644
                archive.addfile(member, io.BytesIO(body))
            else:
                member.linkname = "/tmp/other"
                archive.addfile(member)
    return data.getvalue()


@pytest.mark.parametrize(
    "name,kind",
    [
        ("../outside", tarfile.REGTYPE),
        ("/Ultimate2Studio/evil", tarfile.REGTYPE),
        ("Ultimate2Studio/../../outside", tarfile.REGTYPE),
        ("Ultimate2Studio/symlink", tarfile.SYMTYPE),
        ("Ultimate2Studio/hardlink", tarfile.LNKTYPE),
        ("Ultimate2Studio/fifo", tarfile.FIFOTYPE),
        ("Ultimate2Studio/.git/config", tarfile.REGTYPE),
        ("Ultimate2Studio/.venv/bin/python", tarfile.REGTYPE),
    ],
)
def test_unsafe_archive_members_cannot_escape_staging(tmp_path, name, kind):
    archive = tmp_path / "app.tar.gz"
    archive.write_bytes(archive_bytes([(name, b"bad", kind)]))
    with pytest.raises(ValueError):
        u.extract(archive, tmp_path / "stage")
    assert not (tmp_path / "outside").exists()


def test_archive_rejects_duplicate_paths_and_bounded_expansion(tmp_path, monkeypatch):
    archive = tmp_path / "app.tar.gz"
    archive.write_bytes(
        archive_bytes([("Ultimate2Studio/a", b"abc", tarfile.REGTYPE)] * 2)
    )
    with pytest.raises(ValueError):
        u.extract(archive, tmp_path / "duplicate")
    monkeypatch.setattr(u, "MAX_EXPANDED", 2)
    archive.write_bytes(archive_bytes([("Ultimate2Studio/a", b"abc", tarfile.REGTYPE)]))
    with pytest.raises(ValueError):
        u.extract(archive, tmp_path / "oversize")


@pytest.fixture
def install_env(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "user data"))
    monkeypatch.setattr(u.os, "geteuid", lambda: 1000)
    folder = u.home()
    old = folder / "releases/old"
    old.mkdir(parents=True)
    (old / "sentinel").write_text("working version")
    (folder / "current").symlink_to(old)
    backup = folder.parent / "backups/private.bin"
    backup.parent.mkdir()
    backup.write_bytes(b"private controller backup")
    marker = json.dumps(dict(schema=1, version="0.4.0", revision="a" * 40)).encode()
    payload = archive_bytes(
        [
            ("Ultimate2Studio/.studio-release.json", marker, tarfile.REGTYPE),
            ("Ultimate2Studio/scripts/setup", b"#!/bin/sh\n", tarfile.REGTYPE),
        ]
    )
    release = u.Release(
        "0.4.0",
        "a" * 40,
        u.RELEASES + "tag/v0.4.0",
        u.RELEASES + "download/v0.4.0/" + u.ARCHIVE,
        hashlib.sha256(payload).hexdigest(),
        len(payload),
    )
    monkeypatch.setattr(u, "_download", lambda *a, **k: payload)
    calls = []
    monkeypatch.setattr(u, "_run", lambda command, **k: calls.append(command))
    monkeypatch.setattr(u, "system_ready", lambda *a: calls.append(["permissions"]))
    return release, folder, old, backup, calls


def test_successful_install_switches_only_after_smoke_and_preserves_previous(
    install_env,
):
    release, folder, old, backup, calls = install_env
    new = u.install(release, log=lambda _: None)
    assert (folder / "current").resolve() == new
    assert (folder / "previous").resolve() == old
    assert (
        calls[0][-1] == "--arch" and calls[1][1] == "-c" and calls[2] == ["permissions"]
    )
    assert (old / "sentinel").read_text() == "working version"
    assert backup.read_bytes() == b"private controller backup"
    assert (
        "application/launch"
        in (folder.parents[1] / "applications/ultimate2-studio.desktop").read_text()
    )
    assert u.rollback(log=lambda _: None) == old
    assert (folder / "current").resolve() == old and (
        folder / "previous"
    ).resolve() == new


@pytest.mark.parametrize(
    "failure", ["hash", "identity", "setup", "smoke", "permissions"]
)
def test_failed_install_never_replaces_current(install_env, monkeypatch, failure):
    release, folder, old, backup, calls = install_env
    if failure == "hash":
        release = replace(release, sha256="0" * 64)
    elif failure == "identity":
        release = replace(release, revision="c" * 40)
    elif failure in ("setup", "smoke"):

        def run(command, **kwargs):
            if failure == "setup" or "-c" in command:
                raise OSError("preparation failed")

        monkeypatch.setattr(u, "_run", run)
    else:
        monkeypatch.setattr(
            u,
            "system_ready",
            lambda *a: (_ for _ in ()).throw(OSError("authentication cancelled")),
        )
    with pytest.raises((ValueError, OSError)):
        u.install(release, log=lambda _: None)
    assert (folder / "current").resolve() == old
    assert list((folder / "releases").iterdir()) == [old]
    assert backup.read_bytes() == b"private controller backup"


def test_two_installers_cannot_activate_concurrently(install_env):
    release, folder, old, *_ = install_env
    with u.install_lock():
        with pytest.raises(ValueError, match="already running"):
            u.install(release, log=lambda _: None)
    assert (folder / "current").resolve() == old


def test_check_requires_exact_manifest_asset(monkeypatch):
    document, manifest = metadata()
    document["assets"].append(
        dict(
            name=u.MANIFEST,
            browser_download_url=u.RELEASES + "download/v0.4.0/" + u.MANIFEST,
        )
    )
    requested = []

    def download(url, *a, **k):
        requested.append(url)
        return json.dumps(document if url == u.API else manifest).encode()

    monkeypatch.setattr(u, "_download", download)
    assert u.check().version == "0.4.0" and len(requested) == 2
    document["assets"][-1]["browser_download_url"] = "https://example.com/manifest"
    with pytest.raises(ValueError, match="installer"):
        u.check()


def test_activation_failure_restores_menu_entry_and_previous_pointer(
    install_env, monkeypatch
):
    release, folder, old, *_ = install_env
    older = folder / "releases/older"
    older.mkdir()
    (folder / "previous").symlink_to(older)
    desktop = folder.parents[1] / "applications/ultimate2-studio.desktop"
    desktop.parent.mkdir(parents=True)
    desktop.write_text("developer checkout launcher")
    real_link = u._link

    def link(path, target):
        if path.name == "current":
            raise OSError("activation failed")
        real_link(path, target)

    monkeypatch.setattr(u, "_link", link)
    with pytest.raises(OSError, match="activation"):
        u.install(release, log=lambda _: None)
    assert desktop.read_text() == "developer checkout launcher"
    assert (folder / "current").resolve() == old and (
        folder / "previous"
    ).resolve() == older


@pytest.mark.parametrize("payload", [[], {}, dict(tag_name="v0.4.0", assets=[None])])
def test_malformed_api_response_is_reported_as_update_error(monkeypatch, payload):
    monkeypatch.setattr(u, "_download", lambda *a, **k: json.dumps(payload).encode())
    with pytest.raises(ValueError):
        u.check()
