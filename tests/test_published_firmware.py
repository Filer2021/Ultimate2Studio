"""Only pinned, bounded project patches can enter the public firmware selector."""

import copy
import json

import pytest

from studio import firmware as fw
from studio import published_firmware as feed


@pytest.fixture
def release(monkeypatch, tmp_path):
    for name in ("PATCHES", "PATCH_HASHES", "NAMES"):
        monkeypatch.setattr(fw, name, dict(getattr(fw, name)))
    monkeypatch.setattr(fw, "vault", lambda: tmp_path / "backups")
    monkeypatch.setattr(feed, "ROOT", tmp_path / "checkout")
    name, (address, _) = next(iter(fw.boot.PATCH_SECTION_MAP.items()))
    patch = json.dumps(
        {
            "format": "u2w-telink-patch-v1",
            "base_image_sha256": fw.boot.STOCK_IMAGE_SHA256,
            "patched_image_sha256": "a" * 64,
            "sections": [{"name": name, "flash_addr": address, "data_hex": "00"}],
        }
    ).encode()
    entry = {
        "target": "ultimate2-wireless-controller",
        "community_revision": fw.PIN,
        "base_image_sha256": fw.boot.STOCK_IMAGE_SHA256,
        "version": "0.1.0-alpha.5",
        "artifact_revision": "b" * 40,
        "patch": "firmware/releases/0.1.0-alpha.5/hybrid.patch.json",
        "patch_sha256": fw.boot.sha256(patch),
        "image_sha256": "a" * 64,
        "source_sha256": "c" * 64,
        "build_id": "c" * 16,
        "minimum_studio": "0.3.0",
        "owner_tested_linux": False,
        "validation": {
            k: True
            for k in (
                "app_reconstructed",
                "checksums_verified",
                "peer_preserved",
                "no_undefined_symbols",
                "stack_reserved",
                "irq_queues_only",
            )
        },
    }
    catalog = {"schema": 1, "repository": feed.REPOSITORY, "releases": [entry]}
    return catalog, patch


def test_catalog_accepts_beta_version(release):
    catalog, _ = release
    catalog["releases"][0]["version"] = "0.1.0-beta.1"
    assert feed._catalog(json.dumps(catalog))[0]["version"] == "0.1.0-beta.1"


def test_refresh_pins_hashes_and_offline_cache(release, monkeypatch):
    catalog, patch = release
    requested = []

    def read(url, maximum):
        requested.append(url)
        return json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch

    monkeypatch.setattr(feed, "_read", read)
    builds = feed.refresh(lambda _: None)
    assert len(builds) == 1 and builds[0].compatible
    assert not builds[0].tested and "pending" in builds[0].label
    assert requested[1] == feed.RAW + "b" * 40 + "/" + catalog["releases"][0]["patch"]
    assert fw.verified_patch(builds[0].key).read_bytes() == patch
    monkeypatch.setattr(
        feed, "_read", lambda *_: pytest.fail("offline cache fetched network")
    )
    assert feed.builds() == builds
    fw.PATCHES[builds[0].key].write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        feed.builds()


@pytest.mark.parametrize(
    "field,value",
    [
        ("patch", "../../secret.patch.json"),
        ("artifact_revision", "main"),
        ("target", "ultimate2-bluetooth"),
        ("image_sha256", "bad"),
        ("owner_tested_linux", "yes"),
        ("minimum_studio", "0.3"),
        ("validation", {}),
        ("build_id", "d" * 16),
    ],
)
def test_invalid_catalog_rejected(release, field, value):
    catalog, _ = release
    catalog["releases"][0][field] = value
    with pytest.raises(ValueError):
        feed._catalog(json.dumps(catalog))


def test_failed_refresh_keeps_previous_catalog(release, monkeypatch):
    catalog, patch = release
    monkeypatch.setattr(
        feed,
        "_read",
        lambda url, _: (
            json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch
        ),
    )
    before = feed.refresh(lambda _: None)
    old_manifest = (feed._folder() / "catalog-v2.json").read_bytes()
    broken = copy.deepcopy(catalog)
    broken["releases"][0]["patch_sha256"] = "f" * 64
    monkeypatch.setattr(
        feed,
        "_read",
        lambda url, _: (
            json.dumps(broken).encode() if url == feed.CATALOG_URL else b"corrupt"
        ),
    )
    with pytest.raises(ValueError):
        feed.refresh(lambda _: None)
    assert (feed._folder() / "catalog-v2.json").read_bytes() == old_manifest
    assert feed.builds() == before


def test_newer_studio_requirement_disables_selection(release, monkeypatch):
    catalog, patch = release
    catalog["releases"][0]["minimum_studio"] = "9.0.0"
    monkeypatch.setattr(
        feed,
        "_read",
        lambda url, _: (
            json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch
        ),
    )
    assert not feed.refresh(lambda _: None)[0].compatible


def test_download_bounds_and_origin(monkeypatch):
    class Response:
        url = feed.CATALOG_URL

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self, count):
            return b"x" * count

    monkeypatch.setattr(feed, "urlopen", lambda *a, **k: Response())
    with pytest.raises(ValueError, match="size limit"):
        feed._read(feed.CATALOG_URL, 10)
    with pytest.raises(ValueError, match="repository"):
        feed._read("https://example.com/patch.json", 10)
    Response.url = "https://example.com/patch.json"
    with pytest.raises(ValueError, match="redirect"):
        feed._read(feed.CATALOG_URL, 10)


def test_broken_older_alpha_registered_for_backups_but_not_installation(
    release, monkeypatch
):
    catalog, raw = release
    patch = json.loads(raw)
    patch["sections"].append(
        dict(name=".elite_rumble_ptr", flash_addr=0x1B8F0, data_hex="01000000")
    )
    raw = json.dumps(patch).encode()
    catalog["releases"][0]["patch_sha256"] = fw.boot.sha256(raw)
    monkeypatch.setattr(
        feed,
        "_read",
        lambda url, _: json.dumps(catalog).encode() if url == feed.CATALOG_URL else raw,
    )
    row = feed.refresh(lambda _: None)[0]
    assert not row.compatible and "Withdrawn" in row.label
    assert "Needs Studio" not in row.label and row.key in fw.PATCHES
    assert fw.verified_patch(row.key).read_bytes() == raw


def test_recommended_beta_sorts_above_earlier_alpha_with_larger_suffix(release, monkeypatch):
    catalog, alpha = release
    catalog['releases'][0]['version'] = '0.1.0-alpha.99'
    beta = copy.deepcopy(catalog['releases'][0])
    beta.update(version='0.1.0-beta.2', owner_tested_linux=True,
                patch='firmware/releases/0.1.0-beta.2/hybrid.patch.json',
                patch_sha256=fw.boot.sha256(alpha + b'\n'))
    catalog['releases'].append(beta)
    monkeypatch.setattr(feed, '_read', lambda url, _: json.dumps(catalog).encode() if url == feed.CATALOG_URL else alpha + (b'\n' if '-beta.' in url else b''))
    result = feed.refresh(lambda _: None)
    assert [b.version for b in result] == ['0.1.0-beta.2', '0.1.0-alpha.99']
    assert 'Recommended beta' in result[0].label


def test_old_cached_catalog_cannot_hide_bundled_tested_recommendation(release,monkeypatch):
    catalog,patch=release
    catalog['releases'][0]['version']='0.1.0-beta.2'
    monkeypatch.setattr(feed,'_read',lambda url,_:json.dumps(catalog).encode() if url==feed.CATALOG_URL else patch)
    assert not feed.refresh(lambda _:None)[0].tested
    bundled=copy.deepcopy(catalog);bundled['releases'][0]['owner_tested_linux']=True
    path=feed.ROOT/'firmware/catalog-v2.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(bundled))
    result=feed.builds()
    assert result[0].tested and result[0].version=='0.1.0-beta.2'


def test_platform_acceptance_label_and_cached_windows_promotion(release,monkeypatch):
    catalog,patch=release
    entry=catalog['releases'][0]
    entry.update(version='0.1.0-beta.3',owner_tested_linux=True,owner_tested_windows=False)
    monkeypatch.setattr(feed,'_read',lambda url,_:json.dumps(catalog).encode() if url==feed.CATALOG_URL else patch)
    assert feed.refresh(lambda _:None)[0].tested_platforms==('Linux',)
    bundled=copy.deepcopy(catalog);bundled['releases'][0]['owner_tested_windows']=True
    path=feed.ROOT/'firmware/catalog-v2.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(bundled))
    result=feed.builds()[0]
    assert result.tested_platforms==('Linux','Windows')
    assert 'Recommended beta' in result.label and 'Linux + Windows tested' in result.label


@pytest.mark.parametrize("bundle_revision,cache_revision", [(2, 0), (2, 1), (1, 2), (2, 2)])
def test_newer_status_can_revoke_cached_or_bundled_windows_acceptance(release, monkeypatch, bundle_revision, cache_revision):
    catalog, patch = release
    entry = catalog['releases'][0]
    entry.update(version='0.1.0-beta.3', owner_tested_linux=True, owner_tested_windows=True)
    bundled = copy.deepcopy(catalog)
    bundled['releases'][0]['status_revision'] = bundle_revision
    catalog['releases'][0]['status_revision'] = cache_revision
    newer = bundled if bundle_revision > cache_revision else catalog
    corrected = newer['releases'][0]
    corrected.update(owner_tested_windows=False, compatibility_note='Windows Bluetooth input/reconnect failures reported.')
    path = feed.ROOT / 'firmware/catalog-v2.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(bundled))
    monkeypatch.setattr(feed, '_read', lambda url, _: json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch)
    result = feed.refresh(lambda _: None)[0]
    assert result.tested_platforms == ('Linux',)
    assert 'Windows' not in result.label and 'stable' not in result.label
    assert result.compatibility_note == corrected['compatibility_note']
    assert 'Compatibility limits' in result.label
    assert result.compatible and result.tested
    assert feed.builds()[0] == result


def test_newer_status_can_revoke_all_hardware_acceptance(release, monkeypatch):
    catalog, patch = release
    entry = catalog['releases'][0]
    entry.update(owner_tested_linux=True, status_revision=1)
    bundled = copy.deepcopy(catalog)
    path = feed.ROOT / 'firmware/catalog-v2.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(bundled))
    entry.update(owner_tested_linux=False, status_revision=2)
    monkeypatch.setattr(feed, '_read', lambda url, _: json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch)
    result = feed.refresh(lambda _: None)[0]
    assert not result.tested and result.tested_platforms == ()
    assert 'Hardware test pending' in result.label


@pytest.mark.parametrize('field,value', [('status_revision', -1), ('status_revision', True), ('status_revision', '2'), ('compatibility_note', []), ('compatibility_note', 'x' * 1025)])
def test_invalid_compatibility_status_is_rejected(release, field, value):
    catalog, _ = release
    catalog['releases'][0][field] = value
    with pytest.raises(ValueError, match='entry'):
        feed._catalog(json.dumps(catalog))


def test_metadata_only_refresh_updates_info_without_app_or_patch_update(release, monkeypatch):
    catalog, patch = release
    entry = catalog['releases'][0]
    entry.update(owner_tested_linux=True, status_revision=2, compatibility_note='Initial report')
    requests = []
    def read(url, maximum):
        requests.append(url)
        return json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch
    monkeypatch.setattr(feed, '_read', read)
    first = feed.refresh(lambda _: None)[0]
    version = feed.VERSION
    requests.clear()
    entry.update(status_revision=3, compatibility_note='Windows: generic HID, no XInput; reconnect reports stop.')
    second = feed.refresh(lambda _: None)[0]
    assert requests == [feed.CATALOG_URL]
    assert second.key == first.key and second.image_sha256 == first.image_sha256
    assert second.compatibility_note == entry['compatibility_note']
    assert first.compatibility_note != second.compatibility_note and feed.VERSION == version


def test_v2_refresh_keeps_older_clients_catalog_cache(release, monkeypatch):
    catalog, patch = release
    older = feed._folder() / 'catalog-v1.json'
    older.parent.mkdir(parents=True)
    older.write_bytes(json.dumps(catalog).encode())
    before = older.read_bytes()
    monkeypatch.setattr(feed, '_read', lambda url, _: json.dumps(catalog).encode() if url == feed.CATALOG_URL else patch)
    assert feed.CATALOG_URL.endswith('/catalog-v2.json')
    assert feed.refresh(lambda _: None)
    assert older.read_bytes() == before
    assert (feed._folder() / 'catalog-v2.json').is_file()
