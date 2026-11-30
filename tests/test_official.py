import json
import pytest
from studio import official, firmware as fw


def test_official_catalog_filters_receiver_and_beta():
    def item(version="1.10", **changes):
        return dict(
            firmware_type=94,
            beta=0,
            exists=True,
            file_version=version,
            created_at="2026-05-13",
            fileURL="https://support.8bitdo.cn/test.dat",
            fileSize=145436,
            readme_en="Controller update",
            **changes,
        )

    a = item()
    receiver = dict(a, firmware_type=95)
    beta = dict(a, beta=1)
    wrong_url = dict(a, fileURL="https://example.org/receiver.dat")
    entries = official.parse_catalog(
        json.dumps(dict(code=200, data=[receiver, beta, wrong_url, item("1.09"), a]))
    )
    assert [e.version for e in entries] == ["1.10", "1.09"]
    assert entries[0].supported and not entries[1].supported


def test_official_download_checks_pinned_hash_before_saving(monkeypatch, tmp_path):
    monkeypatch.setattr(fw, "vault", lambda: tmp_path / "backups")

    class Response:
        url = "https://support.8bitdo.cn/test.dat"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, n):
            return b"invalid stock firmware"

    monkeypatch.setattr(official, "urlopen", lambda *a, **kw: Response())
    entry = official.OfficialVersion("1.10", "2026-05-13", "Update", Response.url, 145436)
    with pytest.raises(ValueError, match="SHA-256"):
        official.download(entry)
    assert not official.stock_path().exists()
