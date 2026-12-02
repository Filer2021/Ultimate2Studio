"""Shared stock/Hybrid edits must preserve separate mappings and detect stale saves."""

import copy
import struct
from contextlib import nullcontext
from dataclasses import replace

import pytest
from ultimate2 import config

from studio import BACKEND, device, firmware, hybrid, management
from studio import shared_tuning as shared


def record():
    raw = bytearray((BACKEND / "tests/fixtures/blank_config.bin").read_bytes())
    struct.pack_into("<H", raw, 16, 3)
    doc = config.decode(raw)
    for i in range(3):
        doc = config.default_slot(doc, i, f"Profile {i + 1}")
    return config.encode(doc, raw)[0]


def snapshot():
    p = bytearray(128)
    p[120:128] = bytes((0, 20, 15, 0)) * 2
    return hybrid.Snapshot(
        management.Identity("0.1.0-beta.2", "Hybrid BLE", 255, "a" * 16),
        123,
        0,
        0,
        (bytes(p),) * 3,
        5,
        (hybrid.inherited_profile(),) * 3,
        (0,) * 3,
        (bytes(128),) * 3,
        record(),
        2,
    )


@pytest.mark.parametrize(
    "version,expected",
    [
        ("0.1.0-alpha.9", False),
        ("0.1.0-beta.1", False),
        ("0.1.0-beta.2", True),
        ("0.1.0", True),
    ],
)
def test_shared_tuning_version_gate(version, expected):
    assert shared.supported(replace(snapshot().identity, version=version)) is expected


def test_shared_tuning_codec_preserves_bindings_lighting_gyro_and_reserved_bytes():
    saved = snapshot()
    ed = shared.SharedEditor()
    ed.load((saved.onboard, 2))
    ed.slot = 2
    ed.set_value("sticks", "left_start", 12)
    ed.set_value("rumble", "right", 0.4)
    wanted, changed = ed.encoded()
    assert changed and all("/sticks/" in p or "/rumble/" in p for p in changed)
    original, after = config.decode(saved.onboard), config.decode(wanted)
    for i in range(3):
        for group, value in original["slots"][i].items():
            if i != 2 or group not in ("sticks", "rumble"):
                assert after["slots"][i][group] == value
    # Export/import only the allowlisted groups; no native button, gyro or RGB data.
    exported = ed.export_tuning()
    assert set(exported[0]) == set(shared.GROUPS)
    other = shared.SharedEditor()
    other.load((saved.onboard, 2))
    other.import_tuning(exported)
    assert other.encoded()[0] == wanted
    before = copy.deepcopy(other.doc)
    exported[0]["rumble"]["left"] = float("nan")
    with pytest.raises(ValueError, match="number"):
        other.import_tuning(exported)
    assert other.doc == before


def setup_save(monkeypatch, tmp_path):
    saved = snapshot()
    state = {"native": saved.onboard, "hybrid": saved, "writes": []}
    monkeypatch.setattr(firmware, "vault", lambda: tmp_path / "backups")
    monkeypatch.setattr(management, "session", lambda _: nullcontext(object()))
    monkeypatch.setattr(hybrid, "read", lambda _: state["hybrid"])
    monkeypatch.setattr(device, "read_record", lambda _: (state["native"], 2))

    def native_write(ep, before, wanted):
        assert before == state["native"]
        state["writes"].append("onboard")
        state["native"] = wanted
        return wanted

    def hybrid_write(channel, baseline, profiles, initial, quick, activation, lighting):
        state["writes"].append("hybrid")
        return replace(
            baseline,
            profiles=profiles,
            initial=initial,
            onboard=None,
            onboard_theme=None,
        )

    monkeypatch.setattr(device, "write_record", native_write)
    monkeypatch.setattr(hybrid, "write", hybrid_write)
    editor = shared.SharedEditor()
    editor.load((saved.onboard, 2))
    editor.set_value("sticks", "left_start", 9)
    wanted = editor.encoded()[0]
    args = (
        None,
        saved,
        saved.profiles,
        saved.initial,
        saved.quick_profiles,
        saved.quick_activation,
        saved.lighting,
        wanted,
    )
    return saved, state, args


@pytest.mark.parametrize("which", ["native", "hybrid"])
def test_shared_save_preflights_both_records_before_any_write(
    monkeypatch, tmp_path, which
):
    saved, state, args = setup_save(monkeypatch, tmp_path)
    if which == "native":
        state["native"] = saved.onboard[:-1] + bytes([saved.onboard[-1] ^ 1])
    else:
        state["hybrid"] = replace(saved, initial=2)
    with pytest.raises(ValueError, match="Nothing was written"):
        shared.save(*args)
    assert not state["writes"] and not list(tmp_path.rglob("*.bin"))


def test_shared_save_backs_up_native_record_and_returns_both_baselines(
    monkeypatch, tmp_path
):
    saved, state, args = setup_save(monkeypatch, tmp_path)
    result = shared.save(*args)
    assert state["writes"] == ["onboard", "hybrid"]
    assert result.onboard == args[-1]
    assert [p.read_bytes() for p in tmp_path.rglob("*.bin")] == [saved.onboard]


def test_shared_save_reports_partial_commit_instead_of_retrying(monkeypatch, tmp_path):
    _saved, state, args = setup_save(monkeypatch, tmp_path)
    monkeypatch.setattr(
        hybrid, "write", lambda *a: (_ for _ in ()).throw(OSError("link lost"))
    )
    with pytest.raises(OSError, match="onboard tuning was saved and verified"):
        shared.save(*args)
    assert state["writes"] == ["onboard"]


def test_hybrid_only_save_does_not_touch_native_bank(monkeypatch, tmp_path):
    _saved, state, args = setup_save(monkeypatch, tmp_path)
    shared.save(*args[:-1], None)
    assert state["writes"] == ["hybrid"]
    assert not list(tmp_path.rglob("*.bin"))


@pytest.mark.parametrize('version,expected', [
    ('0.1.0-beta.3', False), ('0.1.1-alpha.2', False),
    ('0.1.1-beta.2', False), ('0.1.1-beta.3', True),
    ('0.1.1', True), ('0.1.2-alpha.1', True), ('bad', False),
])
def test_global_lighting_firmware_gate(version, expected):
    assert shared.global_lighting(replace(snapshot().identity, version=version)) is expected


@pytest.mark.parametrize('failure', [False, True])
def test_global_lighting_uses_verified_stock_command_after_settings_save(monkeypatch, tmp_path, failure):
    saved, state, args = setup_save(monkeypatch, tmp_path)
    saved = replace(saved, identity=replace(saved.identity, version='0.1.1-beta.3'))
    state['hybrid'] = saved
    args = (args[0], saved, *args[2:-1], None)

    def apply_theme(endpoint, mode):
        assert state['writes'] == ['hybrid'] and mode == 4
        state['writes'].append('theme')
        if failure:
            raise OSError('peer did not confirm')

    monkeypatch.setattr(device, 'set_theme', apply_theme)
    if failure:
        with pytest.raises(OSError, match='settings were saved and verified.*global lighting mode could not be confirmed'):
            shared.save(*args, lighting_theme=4)
    else:
        result = shared.save(*args, lighting_theme=4)
        assert result.onboard_theme == 4 and state['writes'] == ['hybrid', 'theme']


def test_global_lighting_invalid_request_never_writes(monkeypatch, tmp_path):
    _saved, state, args = setup_save(monkeypatch, tmp_path)
    with pytest.raises(ValueError, match='Global Hybrid lighting'):
        shared.save(*args, lighting_theme=4)
    assert not state['writes']
