# Public source and firmware releases

Project repository is https://github.com/Filer2021/Ultimate2Studio.

## Install Studio

On Linux with Python 3.10 or later and Git, either clone the source or extract a tagged release.

```sh
git clone --recurse-submodules https://github.com/Filer2021/Ultimate2Studio.git
cd Ultimate2Studio
./scripts/setup
./scripts/install-launcher
./run-studio
```

The setup script creates a project-local virtual environment and installs pinned Python dependencies. Source archives restore the exact upstream revisions from `upstreams.json`. Upstream MIT licenses and histories stay in the component checkouts. A working Qt desktop and access to 8BitDo hidraw nodes are needed. If Linux denies device access, install the upstream `backend/upstream/udev/70-8bitdo-u2.rules` using the instructions in that component's README, then reconnect the device. Building evdev from source can require Python development headers and a C compiler.

The release workflow tests Studio and the controller's host C tests. Pushing a `v*` tag publishes the tracked source archive and SHA-256 checksums. A source release installs through `scripts/setup`. It requires network access to retrieve the exact upstream sources and Python dependencies. No proprietary firmware is included.

## Studio controller firmware feed

Studio's Custom source reads the project's GitHub Releases. Future firmware releases attach `ultimate2-studio-firmware.json` and the referenced JSON patches. Application-only releases carry no firmware manifest and create no firmware entries.

A firmware manifest has the following structure.

```json
{
  "schema": 1,
  "target": "ultimate2-wireless-controller",
  "base_image_sha256": "43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7",
  "patches": [
    {
      "name": "Studio configuration protocol",
      "channel": "experimental",
      "asset": "studio-controller.patch.json",
      "sha256": "<SHA-256 of the JSON patch asset>",
      "image_sha256": "<SHA-256 of the resulting application>",
      "description": "<Implemented features and hardware validation>"
    }
  ]
}
```

The hashes in this example are placeholders for an actual future patch. Releases must supply the exact asset hashes. The patch must use the audited `u2w-telink-patch-v1` layout and stock v1.10 base. Studio checks hashes, device identity, code regions, stock invariants and backups before presenting its write confirmation. Stable and experimental channels describe release status. A firmware release still needs physical regression evidence before promotion.

A friend's Studio discovers new published builds through **Custom → Refresh Studio releases**. Downloading a patch and installing it are separate actions. Receiver releases need their own verified target, backup, validation and recovery implementation.

## Official firmware

The Official source queries 8BitDo's HTTPS controller catalog with device type 94. It downloads stock v1.10 directly into the owner's private data directory, checks its exact file size and pinned SHA-256, then uses the same validated restoration path as a stock backup. Other catalog versions are visible with update support pending. The stock receiver is a separate device type.

Official catalog and updater references are https://support.8bitdo.cn and https://web.8bitdo.com/. Downloaded stock files and personal backup archives remain outside the public source tree.
