# Ultimate 2 Studio

A Linux desktop application for the Xbox-layout **8BitDo Ultimate 2 Wireless**. Version 0.1.7 brings stock onboard profile editing, controller backups and the upstream v1.10 community patches into one Qt 6 application. It runs on demand. The controller retains its saved profiles after Studio closes.

## Open Studio

Install from [GitHub](https://github.com/Filer2021/Ultimate2Studio) using the [Linux installation instructions](docs/releases.md). Open **Ultimate 2 Studio** from the desktop application menu or run `./run-studio` in the checkout. In Overview, power on the controller and select **Read configuration**. The editor uses a local draft. **Review changes** lists the edited fields and requests confirmation before saving. The selected editor slot and the controller's active slot are independent.

## See and edit gamepad input

Overview opens the live controller diagram automatically on a supported Linux gamepad interface. Green indicates held outputs, the stick markers follow movement, and LT/RT show proportional travel. The last button event stays visible after release. This works over the USB cable and the 2.4 GHz receiver. DInput also highlights the four independent extra buttons. Stock DInput configuration availability is explained in the app.

RGB Lighting provides color swatches and two rings of twelve clickable LED squares. Each square opens the native color picker. **Apply lighting** saves the pending profile edits and applies the selected animation after confirmation. The page shows when edits are unsaved. The edited profile must be active on the controller to see its colors.

In **Button Mapping**, read the controller configuration, select an onboard profile and choose a physical button on the diagram or in the table. **Saved output** shows the profile read from the controller. **Draft output** shows the edit that **Review changes** will offer to write. For example, assigning L4 to A makes L4 send the gamepad's A input when that profile is active. An XInput report containing A cannot identify which physical button produced it. P1, P2, P3 and P4 are the stock codes corresponding to PR, PL, L4 and R4. Keyboard assignments for the proposed Hybrid Input mode require future firmware support.

## Set up another checkout

Use Linux with Python 3.10 or later, Git, a desktop session and user access to the supported hidraw interfaces. The tested environment uses Manjaro x86-64, Python 3.14.10, PySide6 6.12.0 and hidapi 0.15.0. System PySide6 can be reused by the virtual environment.

```sh
./scripts/setup
./run-studio
# Optional KDE / freedesktop menu entry for the current user
./scripts/install-launcher
```

The setup script initializes the pinned submodules, prepares private local Git forks and installs the project dependencies in `.venv`. To select a different interpreter, set `STUDIO_PYTHON`. Qt follows the desktop color scheme by default. Settings provides explicit light and dark choices.

## Firmware versions

Firmware lists the published Ultimate 2 Wireless controller patch revisions from local upstream Git history, newest first. **Refresh firmware versions** retrieves current GitHub history. Each row includes date, commit, BLE variant and a **Most recent** label for that variant. Revision details link to the original commit. All listed builds require the verified stock v1.10 base and pass backup and dry-run checks before installation. Use the source filter to choose Official 8BitDo downloads, your backups, ClosetPie107 community patches or custom Studio releases. Official v1.10 downloads are checked against the exact known file hash. Newer stock versions require version-specific update support. Custom builds appear when their firmware manifests are published in the project Releases.

[The configuration model](docs/configuration-model.md) records the independent connection, input-mode, profile and Bluetooth-slot selections, along with the goal of management access over all three transports.

## First community installation

1. Open **Firmware** and choose the upstream Switch 2 BLE build or the alternate Switch 1 BLE build. Both use your own stock v1.10 application as the patch base.
2. Enter the wired bootloader using the on-screen guide. Select **Back up and validate**.
3. Review the identified source, target, backup path, hash and number of changed sectors. You may stop here or unplug to leave the bootloader.
4. **Install firmware** opens a separate physical-write confirmation. After full readback, power-cycle the controller. Mark the build known-good only after testing it.
5. **Recovery → Prepare stock restoration** uses the same backup, validation and confirmation sequence with the pinned stock application as its target.

Stock and patched application binaries stay in your private data directory. The source repository contains the upstream patches and their Git history. See [backup and recovery](docs/recovery.md) for exact prerequisites, region boundaries and failure handling.

## Project references

| Reference | Contents |
| --- | --- |
| [Architecture and upstream maintenance](docs/architecture.md) | Module boundaries, Git remotes, reproducible patch selection and dependency updates |
| [Hardware and flash map](docs/hardware.md) | Identifiers, capability evidence and protected flash regions |
| [Compatibility and roadmap](docs/roadmap.md) | Stock, community and planned features by transport |
| [Test and acceptance plan](docs/testing.md) | Host tests and the device checks needed for first release acceptance |
| [Receiver research](receiver/README.md) | Separate Ultimate 2 Wireless receiver workstream |

Studio code is MIT licensed. The unchanged configurator and firmware histories retain the original [Miguel Sanz notice](backend/upstream/LICENSE) and [firmware contributors' notice](controller/upstream/LICENSE). The stock protocol codec, physical button geometry, boot protocol, patch validator and sector layout come from those projects.
