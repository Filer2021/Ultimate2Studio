"""Two stock records, one RAM buffer and a separately selected commit destination.

This reproduces the v1.10 load/save mismatch; RAM readback alone cannot detect it.
"""

import struct
import sys

import pytest

from studio import BACKEND, device
from studio.editor import Editor
from ultimate2 import config, protocol

sys.path.insert(0, str(BACKEND / "tests"))
from fake_device import FakeController


class BankedController(FakeController):
    def __init__(self, initial):
        raw = (BACKEND / "tests/fixtures/blank_config.bin").read_bytes()
        self.banks = {}
        self.destination = 3  # Stock's initial USB commit destination.
        for bank in (1, 3):
            doc = config.default_slot(config.decode(raw), 0, f"Bank {bank}")
            doc["gamepad_mode"] = bank
            self.banks[bank] = config.encode(doc, raw)[0]
        super().__init__(self.banks[initial])

    def _serve(self):
        while True:
            try:
                pkt = self._dev.recv(64)
            except OSError:
                return
            if not pkt:
                return
            if pkt[:2] != b"\x81\x04":
                continue
            cmd, sub, length, _, total, off = struct.unpack_from("<HHHHII", pkt, 2)
            self.log.append((cmd, sub, length, off))
            if cmd == 0x100:
                self._reply(cmd, struct.pack("<HBxHxx", 110, 0, 0x6012))
            elif cmd == 0x14:
                assert sub in self.banks
                self.destination = sub
                self._reply(cmd)
            elif cmd == protocol.CMD_READ:
                self._reply(
                    cmd, bytes(self.cfg[off : off + length]), total=total, offset=off
                )
            elif cmd == protocol.CMD_WRITE:
                self.pending[off : off + length] = pkt[18 : 18 + length]
                self._reply(cmd, length=length, total=total, offset=off)
            elif cmd == protocol.CMD_COMMIT:
                assert sub == protocol.COMMIT_KEY
                self.cfg[:] = self.pending
                self.banks[self.destination] = bytes(self.cfg)
                self._reply(cmd)
            elif cmd == protocol.CMD_REPORT:
                self._reply(cmd)
            elif cmd == protocol.CMD_GET_THEME:
                self._reply(cmd, bytes([2]))


@pytest.mark.parametrize("bank", [1, 3])
def test_deletion_survives_reload_only_in_selected_bank(monkeypatch, bank):
    fake = BankedController(bank).install(monkeypatch)
    endpoint = device.Endpoint(0x310B, "test", "1", fake.path, fake.js_path)
    monkeypatch.setattr(device, "enumerate_usb", lambda: (endpoint,))
    other = 3 if bank == 1 else 1
    original_other = fake.banks[other]

    class UI:
        def confirm(self, *args):
            return True

        def render(self):
            pass

    try:
        editor = Editor()
        editor.load(device.read_record(endpoint))
        editor.delete(UI())
        target, changes = editor.encoded()
        assert changes
        device.write_record(endpoint, editor.raw, target)
        assert fake.banks[other] == original_other
        # Simulate a restart/reload from flash rather than the current RAM buffer.
        assert config.decode(fake.banks[bank])["slots"][0]["flag"] == "off"
        assert config.decode(fake.banks[other])["slots"][0]["flag"] == "enabled"
        assert any(cmd == 0x14 and sub == bank for cmd, sub, *_ in fake.log)
    finally:
        fake.close()
