# Ultimate 2 Studio

A Linux desktop utility for the Xbox-layout **8BitDo Ultimate 2 Wireless**, using original 8BitDo firmware or [ClosetPie107’s community firmware](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware). Studio 0.3.7 configures existing controller features, tests input and vibration, and manages reviewed firmware installations. Saved settings keep working after Studio closes.

**Studio 0.3.7 / Hybrid beta.1** preserves all existing modes and reorganizes Hybrid Settings by feature first: Lighting, Buttons & keys, Sticks, Mouse, Triggers, Motion / vibration and Profiles. Mapping features then select Normal or While holding a configured button. Safe firmware cleanup saves 80 bytes; no mode was removed. Gyro routing and independent Hybrid analog/motor tuning are not implemented. The isolated gyro core does not fit the remaining audited space and is excluded per the owner's preference. See the [beta scope and installation notes](controller/hybrid/alpha/README.md). The beta candidate is offline validated and available locally; physical acceptance and GitHub publication remain pending.

**Studio 0.3.6** gives Hybrid Settings the same profile card and tabs as Customize: Reload/Import/Export at the top, Normal/Quick Layer/Lighting below, and Save at the bottom. Reconnecting USB offers **Reconnect and review** to verify the saved settings and keep your draft. Both RGB editors can fill either LED ring or both rings with one color before individual edits. **Hybrid alpha.9** fixes an early USB hot-plug boundary that could overlay Hybrid RGB on the wired profile. It is built and validated offline; physical hot-plug acceptance is pending.

Experimental **Hybrid alpha.8** adds three independent RGB configurations in **Hybrid Settings → Lighting**, fixes stale Default lighting data, and uses an Elite-compatible gamepad HID service alongside a separate keyboard/mouse service. Vibration remains supported in the prototype. Quick Layers retain their profile's lighting. The owner reports successful Hybrid operation on their setup, with the reconnect and hot-plug issues addressed above. Windows and Apple behavior remain unqualified. See the [installation and test notes](controller/hybrid/alpha/README.md).

Studio 0.3.4 explicitly selects the loaded stock profile bank before saving, preventing a BT-side USB draft from being committed to the 2.4G-side bank. Hybrid **alpha.7** unifies wired profiles using the existing USB/2.4G bank in both rear-switch positions; the owner confirms that behavior works on the development unit. Existing BT-side profiles remain stored separately. See the [alpha notes](controller/hybrid/alpha/README.md).

The focused [Hybrid firmware](controller/hybrid/alpha/README.md) replaces Bluetooth Home+Y with gamepad, keyboard and mouse input, including one held **Quick Layer** per profile. **Alpha.6 retains native 8BitDo identity**, with owner-confirmed Linux Steam battery, extra buttons, keyboard and rumble after refreshing the Hybrid pairing. Studio 0.3.3 adds direct Hybrid vibration tests and labels the loaded stock settings bank. Earlier alpha.3–.5 have a confirmed Bluetooth rumble-callback defect and are withdrawn as new targets. Alpha.6 is prepared locally; GitHub catalog publication is pending authenticated access. Windows and Apple Hybrid support remain unqualified. The full firmware rewrite and receiver Hybrid remain out of scope.

## Install on CachyOS / Arch Linux

Follow the [step-by-step CachyOS and Arch guide](docs/install-arch.md), including the system dependencies and device permissions. Then:

```sh
git clone --recurse-submodules https://github.com/Filer2021/Ultimate2Studio.git
cd Ultimate2Studio
./scripts/setup --arch
sudo ./scripts/install-device-rules
./scripts/install-launcher
./run-studio
```

Run Studio as your normal desktop user. The installer does not flash a controller. See [releases and firmware distribution](docs/releases.md) for updates and source archives. Debian/Ubuntu packaging is a later task.

## Everyday use

1. **Connect for configuration.** Plug the controller in normally by USB, or use the 2.4 GHz receiver in XInput mode. With the tested community firmware, power off, select 2.4G and start with **Home + X** to select receiver XInput.
2. **Open Customize.** Load settings, then select the onboard profile you want to edit. Selecting it in Studio does not activate it on the controller; use the physical profile button for that.
3. **Edit.** Lighting, Buttons, Sticks / triggers, Motion / vibration and Profiles / files share the same draft and profile selection. Lighting shows controls for the selected animation, including two rings of twelve independently editable LED squares in Custom mode.
4. **Save to controller.** The save button stays visible below the editor. It reviews and saves all pending profile edits and the selected lighting animation after confirmation. Choosing a color alone does not write anything. Saved lighting appears when the corresponding profile is active.

Use **Delete profile…** beside the profile selector to clear a slot in your draft, then **Save to controller…** to apply it. The three slots remain reusable; deleting the active profile returns the controller to Default after saving. Disabling a profile preserves its settings. LED swatches use a brighter screen preview; hex codes remain the exact stored values.

Reload asks before discarding an unsaved draft. Export saves the last settings read from the controller. Import loads settings into a draft for review and saving.

## Main pages

| Section | Use it for |
| --- | --- |
| **Controller** | Connection status, live button/stick/trigger diagram and short left/right/both motor tests. USB details and activity logs expand on demand. |
| **Customize** | Lighting, mappings, stick/trigger settings, vibration, gyro-to-stick settings and profile files. One shared save action. |
| **Hybrid Settings** | Three Bluetooth Hybrid profiles, Normal and Quick Layers, keyboard/mouse mappings and stick-to-mouse. Read/save over direct USB. The editor stays inside the main window. |
| **Firmware** | Community or official firmware selection, installed-image verification, guided backup/validation, installation, private backup checks and stock restoration. |
| **Controller Guide** | Offline Home shortcuts by connection, Bluetooth slot recall and protocol assignment, USB DInput entry, pairing and profile-button explanations. |
| **Settings** | Appearance and project/source information. |

The live diagram shows outputs received by Linux. An XInput A report cannot distinguish the physical A button from another button mapped to A. DInput can expose independent L4/R4/PL/PR outputs. Gamepad mappings do not create keyboard keys.

## Connection support

| Connection | Live input | Lighting/profile configuration |
| --- | --- | --- |
| Normal USB XInput | Yes | Yes |
| Receiver XInput | Yes | Yes |
| Receiver DInput | Yes; independent extras and native rumble tests | Use XInput instead |
| Community wired DInput, B during USB insertion | Yes; detected independently of an idle receiver | Configuration did not respond in the tested build; reconnect normally for USB XInput |
| Stock/native, Xbox Elite-compatible or Switch-compatible Bluetooth | Detected through the Linux input interface when the OS exposes it; host qualification varies | Unavailable in Studio with stock/community firmware |

Bluetooth Xbox mode uses Xbox-compatible BLE HID. It is distinct from USB XInput. Switch-compatible Bluetooth identities alone do not prove that a connected device is an 8BitDo controller; these connections are input-only in Studio.

The guide explicitly covers the tested community baseline **981188b704**, with separate Switch 2 and alternate Switch 1 BLE descriptions. Newer community releases can change USB behavior. Use the README for the exact installed revision when it differs. Bluetooth device slots and the three onboard configuration profiles are separate concepts.

Studio Hybrid has its own Controller Guide entry and separate mappings at **Hybrid Settings → Load Hybrid settings**, configured through normal direct USB. Hybrid output is Bluetooth-only in this alpha; existing receiver/USB input modes remain. See the alpha guide for build instructions, safeguards and hardware-test limits.

## Firmware and recovery

In Firmware, **Install / update** offers Community, Official and Studio Hybrid GitHub sources. Versions are newest first; experimental builds show their physical testing status. **Refresh Studio firmware from GitHub** downloads verified patches without installing or restarting. It also offers community controller revisions and official downloads. Builds that require unreviewed patch regions are labeled and unavailable for installation. Studio currently validates official stock v1.10; other official versions remain unavailable until reviewed.

1. Choose a compatible controller build.
2. Power off, hold **LB + RB**, connect its USB data cable directly, then release the bumpers.
3. **Back up and validate** reads the device, creates verified private backups and runs the original upstream read-only preflight.
4. **Install firmware** requests a separate confirmation before programming and full-flash readback. Keep the cable connected until completion, then unplug and power-cycle.

**Backups / restore** verifies existing archives, chooses an archived application for restoration or selects official v1.10 for stock restoration. All restoration writes use the same validation and confirmation flow. Receiver firmware programming is outside Studio’s supported scope.

Proprietary firmware images, calibration and pairing data stay outside the Git checkout in the private data directory. See [recovery](docs/recovery.md), [hardware](docs/hardware.md), [architecture](docs/architecture.md) and [testing](docs/testing.md).

Studio is MIT licensed. The source-pinned dependencies retain the original [configurator notice](backend/upstream/LICENSE) and [community firmware notice](controller/upstream/LICENSE).
