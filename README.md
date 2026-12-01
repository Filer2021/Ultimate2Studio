# Ultimate 2 Studio

Configure your **8BitDo Ultimate 2 Wireless** on Linux: lighting, button mappings, stick/trigger ranges, vibration, live input tests and guided firmware backup/install/restore.

**Studio 0.4.2** adds simple Arch installation and one-button app updates. **Hybrid 0.1.0-beta.2** is the recommended beta, accepted by the owner after Linux testing. Stock and ClosetPie107 community firmware are supported too. This project targets the Xbox-layout **Ultimate 2 Wireless**, not the similarly named Ultimate 2 Bluetooth.

## Install on CachyOS, Arch or EndeavourOS

1. Open [the latest release](https://github.com/Filer2021/Ultimate2Studio/releases/latest) and download **Install-Ultimate2Studio.sh** under Assets.
2. Run it from your normal desktop account:

   ```sh
   bash ~/Downloads/Install-Ultimate2Studio.sh
   ```

3. Follow pacman's prompts, reconnect your controller/receiver, then open **Ultimate 2 Studio** from your application menu.

The installer includes system dependencies, device permissions and the launcher. It performs the normal full Arch update and asks for your administrator password where needed. Studio runs as your normal user. No Git/submodule setup or firmware compiler is required. Installation never flashes a controller.

[Detailed installation, repair and removal](docs/install-arch.md) · [Release notes](docs/releases/v0.4.2.md)

## Updates

Studio checks for new app releases at startup. In **Settings**, use **Update and restart** when offered. The update is verified and tested in a separate installation before activation; the previous version is retained for rollback. Save or reload drafts first. Older checkout installations need the new installer once to enable this workflow; their source folders and private data remain intact.

**App updates do not install firmware.** Firmware has its own version selector, refresh, backup/validation and explicit installation action.

## Find the right page

| Page | What it does |
| --- | --- |
| **Controller** | Connection state, live buttons/sticks/triggers, battery where exposed and left/right/both motor tests. |
| **Customize** | Onboard lighting, mappings, stick/trigger tuning, vibration and profiles. |
| **Hybrid Settings** | Three Bluetooth Hybrid profiles, keyboard/mouse assignments, held Quick Layers and RGB. Matching onboard/Hybrid profiles share hardware tuning, with a clear notice. |
| **Firmware** | Official, community, recommended Hybrid beta and private backups; guided install/restore. |
| **Controller Guide** | Home/button shortcuts, input modes, Bluetooth slots and profile-button behavior. |
| **Settings** | App updates, rollback, appearance and source information. |

For ordinary configuration use normal USB or receiver XInput. Hybrid settings are edited over normal direct USB and used over Bluetooth. Live input detection also works in supported DInput and Bluetooth modes, even where configuration access is unavailable.

Choose a profile to edit, make draft changes, then **Save to controller…** to review and apply them. Choosing a color alone does not save it. The physical profile button selects the active profile. Custom lighting has two rings of twelve individually editable LEDs, with fill-both/fill-left/fill-right shortcuts. Unneeded onboard profiles can be deleted from the draft and their slots reused.

An optional **Hybrid beta.3 preview** adds vertical stick scrolling. In a PL-held Quick Layer, use the left stick as the pointer and right-stick Y as the scroll wheel. It requires Studio 0.4.2 and a deliberate firmware update; beta.2 remains the tested default recommendation. [Setup instructions](docs/releases/v0.4.2.md#optional-vertical-scrolling-hybrid-beta3-preview).

## Recommended Hybrid beta

Bluetooth **Home + Y** adds an Elite-compatible gamepad plus separate keyboard and mouse HID service. Map buttons to gamepad outputs, keys or mouse buttons; use sticks as a pointer; and configure one held Quick Layer for each of three profiles. Each profile has Dynamic, Hotwheel, Custom-ring or Off lighting. Normal/Quick Layer share hardware tuning and RGB; their button/mouse assignments can differ.

Stick/trigger ranges, inversion/swap options, motor strengths and trigger vibration settings reuse the matching onboard Profile 1/2/3. They can be edited in either Customize or Hybrid Settings. Mappings/RGB remain independent from regular profiles. Saved controller features keep working without Studio or a background service.

Native/Elite Bluetooth, existing USB and receiver modes remain available. Gyro routing, receiver Hybrid and USB Hybrid output are outside this build's scope. The beta has owner-reported Linux acceptance; Windows, iPhone and Apple TV Hybrid qualification remains pending. Bluetooth Xbox-compatible HID is distinct from native USB XInput.

[Hybrid details](controller/hybrid/alpha/README.md) · [Validation record](docs/testing.md)

## Firmware and recovery

Use the firmware selector to choose the **Wireless controller** build. Power off, hold **LB + RB** while inserting a USB data cable directly into the PC, then release. **Back up and validate** must succeed before **Install firmware…** is available. Keep the backup and cable connected through complete readback; power-cycle afterwards and first test normal USB.

Stock restoration and existing backups use the same reviewed workflow. The receiver is not flashed. New official/community versions can be listed before their layouts have been reviewed for installation. Old defective alpha builds remain recognized for backup identification and are withdrawn as new install targets.

Compiled firmware is distributed as verified patch JSON, not a full proprietary stock image. Controller dumps, calibration and pairing data stay in your private data directory.

[Recovery](docs/recovery.md) · [Firmware distribution and releases](docs/releases.md)

## Development and licensing

The [source installation instructions](docs/install-arch.md#developersource-checkout-installation) retain the Git checkout workflow. The app updater never pulls over or discards developer changes. Ubuntu/Debian packaging is a later task.

Studio is MIT licensed. Pinned dependencies retain the original [configurator notice](backend/upstream/LICENSE) and [ClosetPie107 community firmware notice](controller/upstream/LICENSE). See [architecture](docs/architecture.md), [hardware](docs/hardware.md) and [testing](docs/testing.md).
