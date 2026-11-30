"""Vendor catalog and owner-private downloads for the exact Ultimate 2 Wireless controller."""

import json
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from . import firmware as fw

ENDPOINT = "https://support.8bitdo.cn/restapi/link/v1/client/firmware/select?firmware_type=94&beta=0"
WEB_UPDATER = "https://web.8bitdo.com/"
MAX_FILE_SIZE = 1024 * 1024


@dataclass(frozen=True)
class OfficialVersion:
    version: str
    date: str
    description: str
    url: str
    size: int

    @property
    def supported(self):
        return self.version == "1.10" and self.size == fw.boot.IMAGE_SIZE + fw.boot.WRAPPER_SIZE

    @property
    def label(self):
        return f"8BitDo stock v{self.version} · {self.date}" + (
            "" if self.supported else " · update support pending"
        )


def parse_catalog(raw):
    doc = json.loads(raw)
    if doc.get("code") != 200 or not isinstance(doc.get("data"), list):
        raise ValueError("The official firmware service did not return its controller catalog.")
    entries = []
    for item in doc["data"]:
        if item.get("firmware_type") != 94 or item.get("beta") != 0 or not item.get("exists"):
            continue
        url = str(item["fileURL"])
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in ("support.8bitdo.cn", "download.8bitdo.com"):
            continue
        entries.append(
            OfficialVersion(
                str(item["file_version"]),
                str(item["created_at"]),
                str(item.get("readme_en") or ""),
                url,
                int(item["fileSize"]),
            )
        )
    return sorted(entries, key=lambda v: tuple(int(x) for x in v.version.split(".")), reverse=True)


def cached_versions():
    path = fw.vault().parent / "official" / "catalog.json"
    try:
        return parse_catalog(path.read_bytes())
    except (OSError, ValueError, KeyError, TypeError):
        return []


def refresh():
    request = Request(
        ENDPOINT,
        data=b"",
        headers={"Content-Type": "application/json", "User-Agent": "Ultimate2Studio"},
        method="POST",
    )
    with urlopen(request, timeout=25) as response:
        raw = response.read(MAX_FILE_SIZE + 1)
    if len(raw) > MAX_FILE_SIZE:
        raise ValueError("The official catalog exceeds its expected size.")
    entries = parse_catalog(raw)
    fw.boot.atomic_write_bytes(fw.vault().parent / "official" / "catalog.json", raw)
    return entries


def stock_path():
    return fw.vault().parent / "official" / "stock-v1.10.dat"


def download(entry):
    if not entry.supported:
        raise ValueError("Studio currently validates official installation only for stock v1.10.")
    request = Request(entry.url, headers={"User-Agent": "Ultimate2Studio"})
    with urlopen(request, timeout=30) as response:
        parsed = urlparse(response.url)
        if parsed.scheme != "https" or parsed.hostname not in ("support.8bitdo.cn", "download.8bitdo.com"):
            raise ValueError("The official download redirected outside the vendor's HTTPS servers.")
        raw = response.read(MAX_FILE_SIZE + 1)
    if len(raw) != entry.size or fw.boot.sha256(raw) != fw.boot.STOCK_DAT_SHA256:
        raise ValueError("Official firmware size or pinned v1.10 SHA-256 mismatch.")
    path = stock_path()
    fw.boot.atomic_write_bytes(path, raw)
    fw.boot.load_stock_image(path)
    return path
