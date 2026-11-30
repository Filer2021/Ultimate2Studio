# Architecture and upstream maintenance

Studio uses PySide6 because the upstream Python backend exposes the hidraw device, stock record codec and model independently of its Tk interface. Qt widgets integrate with KDE, provide native dialogs and palette changes, and let long-running HID operations run off the GUI thread. The installed u2ctl and u2gui remain available separately.

| Component | Responsibility |
| --- | --- |
| `backend/upstream` | Full Linux configurator history. Studio imports discovery, device session, field encoder/decoder, defaults, mapping catalog and drawing geometry. Stock firmware keeps the existing protocol. |
| `studio/device.py` | Enumerate Linux endpoints, prefer a cable when the receiver is also connected, check report PID, read status and configuration, reject stale writes and verify changed bytes. |
| `studio/editor.py` | Local profile drafts, physical-to-gamepad mapping, lighting, gyro, motors, stick and trigger controls. Encoding starts from the bytes read from the unit. |
| `studio/app.py`, `widgets.py` | Qt navigation, status, explicit confirmation, diagnostics, threaded jobs and install-session lifecycle. |
| `controller/upstream` | Full MIT community firmware history. Only the Ultimate 2 Wireless controller tools and two controller patch manifests are used. |
| `controller/studio` | Historical discontinued custom-firmware experiment; excluded from the normal utility workflow. |
| `studio/guide.py` | Offline shortcut guide, scoped by firmware and connection, distinguishing Bluetooth slots from onboard profiles. |
| Earlier `management.py`, `local_firmware.py` and project firmware-feed helpers | Historical experiment, not exposed by the current UI. |
| `studio/firmware.py` | Target allowlist, private archives, backup integrity, preflight and installation. Holds one bootloader handle across backup, human review and programming. |
| `studio/upstream_cli.py` | Calls upstream flash.py in a separate read-only process with the Linux hidraw implementation of HIDAPI. |
| `receiver/` | Research notes for the separate receiver target. |
| `controller/hybrid/alpha/` | Real alpha builder, general mapper, BLE table/runtime, USB staging and existing-journal extension; independent offline image validation. |
| `studio/hybrid_controls.py` | Physical-control selection, searchable assignment list, focused key/modifier editor and conditional stick mouse controls. |
| `controller/hybrid/` | Earlier prototype and nonfunctional code-size audits, retained separately from alpha. |
| `studio/hybrid.py`, `studio/hybrid_dialog.py` | Bounded alpha USB protocol, private mapping backups and local-draft 30-input editor. |

The original flasher checks the bootloader, update metadata, erased tail, patch base and image invariants. Its CLI opens a new device on each invocation. Studio reuses its read-only CLI preflight, BootPad commands, patch application, image and sector validators. Studio owns the final sector loop so the write uses the handle associated with the user's approved backup, rechecks the entire source, programs the header last and verifies the complete 512 KiB afterwards. A reconnect, selection change, failure or completion invalidates the in-memory plan. The GUI serializes jobs and takes a per-user application lock.

The stock configuration editor is separate from firmware programming. The Linux backend retains bytes outside the requested stock record change. An import loads the supported profile fields into the draft. Export saves the exact last-read configuration record. A raw record contains configuration, whereas a bootloader backup includes the entire flash.

## Reproduce this baseline

| Component | Pinned upstream commit |
| --- | --- |
| [Controller firmware](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware) | `981188b7044a1e8a1315e0fee195683ee29588ee` |
| [Linux configurator](https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux) | `03957a0c165b214a501337279149144e36764af3` |

`git submodule status` records the exact revisions. `scripts/configure-forks` creates an independent local bare origin for each upstream under the parent Git directory, retains the original URL as the upstream remote and creates stable, development and experimental branch references. These are local forks. A hosted origin can be set when the owner provides a destination. No project publication is needed to reproduce the pinned sources.

The shipped patch manifests include the compiled TC32 code and expected output image hash. No cross-compiler is required to install these manifests. Use a local verified stock application as the build input if changing firmware. The controller's [source build instructions](../controller/upstream/README.md#building-from-source-developers) describe TC32 discovery and variants. Both variants were rebuilt on 2026-11-29 with the toolchain below. Their complete application hashes match the pinned upstream manifests exactly.

| Toolchain | Value |
| --- | --- |
| Repository | https://github.com/flyskywhy/tc32 |
| Pinned commit | `8ec375bb95ef63b6d0a4b18008913c03e7928710` |
| Compiler identity | Telink TC32 version 2.0 build, GCC 4.5.1.tc32-elf-1.5 |
| Local compiler | `~/.local/opt/ultimate2-tc32/bin/tc32-elf-gcc` |

Set `TC32_BIN=$HOME/.local/opt/ultimate2-tc32/bin` when running the upstream build script. Switch 2 output SHA-256 is `eb260208092ec74d1b4da73d1503378f75470f82dc6369c8e32de034d041e127`. Switch 1 output SHA-256 is `6a9f91a0948183789aa460f468ab767a9fffb01cc746d047e6f736aa20788096`. This establishes a reproducible baseline before Studio firmware modifications.

The Switch 2 main code cave occupies 11,476 of 12,224 allowed bytes, leaving 748 bytes. The alternate Switch 1 variant occupies 7,888 bytes. Both use 760 of 768 bytes in the Elite region. New firmware code needs size checks and potentially code-space optimization before adding protocol or keyboard support.

The first Studio overlay adds 544 bytes to each main cave. Switch 2 uses 12,020 bytes, leaving 204; Switch 1 uses 8,432 bytes, leaving 3,792. The Elite region remains at 760 bytes. See [Studio firmware](../controller/studio/README.md) for the protocol and integration. More substantial Hybrid work needs code-space research before extending the flash layout.

To review an update, use Studio's **Check for updates** or fetch from the component's upstream remote. Compare commits and licenses, review target IDs, regions, patches, input codecs and protocol changes, then run the host suites. Update the gitlink and the reviewed firmware hashes together. Test a hardware dry run and obtain explicit approval for a hardware installation before promoting a new baseline.


## Firmware revision catalog

`studio/catalog.py` reads controller-specific manifests from immutable Git commits on the upstream main history. Refresh fetches into `refs/remotes/upstream/main` without changing the pinned checkout or executing downloaded tools. The list deduplicates identical images, identifies each revision by date, commit and BLE variant, and marks the most recent revision per variant. The local catalog works without a network connection after fetching.

Only the two Ultimate 2 Wireless controller manifest paths and the pinned stock base hash are accepted by the catalog. Receiver and other-controller patches are excluded. Patches are cached privately and checked against their Git-derived SHA-256. The existing firmware manager applies the chosen patch to the verified owner-supplied stock image, checks bounds and image invariants, runs the pinned read-only upstream flasher, then requests explicit installation confirmation. The selected hash stays bound to the backup and open bootloader session. Stock restoration uses the owner's own verified v1.10 backup. The current application exposes stock and reviewed community firmware; the custom Studio firmware option has been retired.
