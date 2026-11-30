# Architecture and upstream maintenance

Studio uses PySide6 because the upstream Python backend exposes the hidraw device, stock record codec and model independently of its Tk interface. Qt widgets integrate with KDE, provide native dialogs and palette changes, and let long-running HID operations run off the GUI thread. The installed u2ctl and u2gui remain available separately.

| Component | Responsibility |
| --- | --- |
| `backend/upstream` | Full Linux configurator history. Studio imports discovery, device session, field encoder/decoder, defaults, mapping catalog and drawing geometry. Stock firmware keeps the existing protocol. |
| `studio/device.py` | Enumerate Linux endpoints, prefer a cable when the receiver is also connected, check report PID, read status and configuration, reject stale writes and verify changed bytes. |
| `studio/editor.py` | Local profile drafts, physical-to-gamepad mapping, lighting, gyro, motors, stick and trigger controls. Encoding starts from the bytes read from the unit. |
| `studio/app.py`, `widgets.py` | Qt navigation, status, explicit confirmation, diagnostics, threaded jobs and install-session lifecycle. |
| `controller/upstream` | Full MIT community firmware history. Only the Ultimate 2 Wireless controller tools and two controller patch manifests are used. |
| `studio/firmware.py` | Target allowlist, private archives, backup integrity, preflight and installation. Holds one bootloader handle across backup, human review and programming. |
| `studio/upstream_cli.py` | Calls upstream flash.py in a separate read-only process with the Linux hidraw implementation of HIDAPI. |
| `receiver/` | Research notes for the separate receiver target. |

The original flasher checks the bootloader, update metadata, erased tail, patch base and image invariants. Its CLI opens a new device on each invocation. Studio reuses its read-only CLI preflight, BootPad commands, patch application, image and sector validators. Studio owns the final sector loop so the write uses the handle associated with the user's approved backup, rechecks the entire source, programs the header last and verifies the complete 512 KiB afterwards. A reconnect, selection change, failure or completion invalidates the in-memory plan. The GUI serializes jobs and takes a per-user application lock.

The stock configuration editor is separate from firmware programming. The Linux backend retains bytes outside the requested stock record change. An import loads the supported profile fields into the draft. Export saves the exact last-read configuration record. A raw record contains configuration, whereas a bootloader backup includes the entire flash.

## Reproduce this baseline

| Component | Pinned upstream commit |
| --- | --- |
| [Controller firmware](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware) | `981188b7044a1e8a1315e0fee195683ee29588ee` |
| [Linux configurator](https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux) | `03957a0c165b214a501337279149144e36764af3` |

`git submodule status` records the exact revisions. `scripts/configure-forks` creates an independent local bare origin for each upstream under the parent Git directory, retains the original URL as the upstream remote and creates stable, development and experimental branch references. These are local forks. A hosted origin can be set when the owner provides a destination. No project publication is needed to reproduce the pinned sources.

The shipped patch manifests include the compiled TC32 code and expected output image hash. No cross-compiler is required to install these manifests. Use a local verified stock application as the build input if changing firmware. The controller's [source build instructions](../controller/upstream/README.md#building-from-source-developers) describe TC32 discovery and variants. A TC32 compiler revision and reproducible binary rebuild remain tasks for the first Studio firmware change.

To review an update, use Studio's **Check for updates** or fetch from the component's upstream remote. Compare commits and licenses, review target IDs, regions, patches, input codecs and protocol changes, then run the host suites. Update the gitlink and the reviewed firmware hashes together. Test a hardware dry run and obtain explicit approval for a hardware installation before promoting a new baseline.
