import sys
import pytest
from studio import BACKEND
from studio import device as d
from studio.editor import Editor
from ultimate2 import config

sys.path.insert(0, str(BACKEND / "tests"))
from fake_device import FakeController


@pytest.fixture
def connection(monkeypatch):
    raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
    fake = FakeController(raw).install(monkeypatch)
    endpoint = d.Endpoint(0x310B, "test", "1", fake.path, fake.js_path)
    monkeypatch.setattr(d, "enumerate_usb", lambda: (endpoint,))
    yield fake, endpoint
    fake.close()


def test_stock_round_trip(connection):
    fake, e = connection
    editor = Editor()
    editor.load(d.read_record(e))
    editor.doc = config.default_slot(editor.doc, 0, "Racing")
    editor.set_value("mapping", "P3", "A")
    target, changed = editor.encoded()
    assert changed
    received = d.write_record(e, editor.raw, target)
    assert config.decode(received)["slots"][0]["mapping"]["P3"] == "A"
    d.set_theme(e, 4)
    assert fake.theme == 4
    assert d.inspect(e)["controller"]["firmware"] == 110


def test_changed_config_refused(connection):
    fake, e = connection
    raw, _ = d.read_record(e)
    fake.cfg[-1] ^= 1
    with pytest.raises(ValueError, match="changed"):
        d.write_record(e, raw, raw)
    assert all(cmd != 6 for cmd, *rest in fake.log)


def test_wrong_logical_pid_and_ambiguous_device(connection):
    fake, e = connection
    fake.report_pid = 0x6011
    with pytest.raises(OSError):
        d.read_record(e)
    assert d.select_endpoint([e, e]) is None


def test_unicode_length(connection):
    _, e = connection
    ed = Editor()
    ed.load(d.read_record(e))
    ed.slot_data["name"] = "😀" * 10
    with pytest.raises(ValueError, match="UTF-16"):
        ed.encoded()
