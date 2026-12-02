# Ultimate 2 Studio

**A Linux desktop app for managing the 8BitDo Ultimate 2 Wireless, with optional Bluetooth Hybrid firmware.**

Configure your controller, see live input, edit RGB lighting and profiles, test vibration, and back up, install or restore firmware from one graphical interface.

**Current app: Studio 0.4.7 · Recommended stable beta firmware: 0.1.1-beta.3, owner-tested on Linux and Windows.** Studio runs on Linux, with an installer for Arch-based desktops. The controller's saved Hybrid mappings work on supported hosts without Studio installed.

> **Compatibility:** Full Bluetooth Hybrid functionality is owner-tested on Manjaro Linux and Windows 11. On the tested iPhone and iPad, Hybrid works as an Xbox-compatible gamepad; keyboard/mouse are not recognized. Gamepad use is the focus on Apple mobile devices; Apple TV is not yet tested. The Windows failures of the older **0.1.0-beta.3** build are historical and do not describe the recommended **0.1.1-beta.3**. [Testing details](docs/testing.md).

[Install Studio](#install-on-linux) · [How Hybrid works](#what-is-hybrid-mode) · [Profiles and Quick Layers](#profiles-and-quick-layers) · [Recovery guide](docs/recovery.md)

> **Built on open-source community work.** Studio Hybrid is a downstream modification of [ClosetPie107’s 8BitDo Ultimate 2 Wireless custom-firmware project](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware). Studio’s configuration backend builds on [Miguel Sanz’s Linux configurator](https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux). Their work is credited below and their original license notices are retained.

![Studio’s Controller page, showing live stick and button input plus motor tests with demonstration data](docs/images/studio-controller.png)

*Studio screenshot with demonstration settings; no private controller data is shown.*

**Recommended stable Beta 3:** [0.1.1-beta.3](docs/hybrid-full.md), requiring **Studio 0.4.6**, provides four Bluetooth host slots, standalone Home + X/B, three Normal/Quick pairs, pointer/scrolling, RGB and shared tuning. The owner confirms all features working on Linux and Windows and the lighting bug resolved. [Review and validation](docs/firmware-review-0.1.1-beta.3.md). [Lighting follows stock behavior](docs/hybrid-full.md#saved-lighting-for-each-hybrid-profile): one persistent effect across profiles, separate profile colors. Refresh the firmware catalog to see the tested recommendation; promotion changes no app or firmware bytes. [Earlier Windows experiments](docs/windows-hybrid-test.md) are retained as development history.

**New profile-bank correction:** native Bluetooth Home + X/B in beta.3 still uses a separate legacy regular profile bank, so USB edits do not update its colors/mappings and an older palette can appear during handoff. [0.1.1-beta.4](docs/native-profile-bank-fix.md) unifies regular profiles across USB, receiver and native Bluetooth while keeping Hybrid separate. It is a hardware-validation candidate, available by refreshing the firmware list in Studio 0.4.6; no app update is needed.

**Studio 0.4.7** improves asynchronous lighting confirmation and avoids rewriting an already selected effect after color edits. It also clarifies partial-save warnings. This app fix requires no firmware reflash. [Release notes](docs/releases/v0.4.7.md).

## What does Studio do?

| Page | What you can do |
| --- | --- |
| **Controller** | See connection status, live buttons, sticks and triggers, battery where exposed, and test vibration motors. |
| **Customize** | Edit regular onboard profiles: button mappings, lighting, stick/trigger ranges, options and motor strength. |
| **Hybrid Settings** | Configure Bluetooth Hybrid profiles, keyboard/mouse assignments, stick pointer/scroll behavior and held Quick Layers. |
| **Firmware** | Browse official, community or Studio Hybrid builds; back up and validate before installing; restore stock or a private backup. |
| **Controller Guide** | Look up Home/button combinations, Bluetooth slots and profile controls. |
| **Settings** | Update the Studio app, return to a previous app version and change appearance. |

You can use Studio with supported stock or community firmware for normal controller configuration. Installing Hybrid is optional.

## Three firmware choices

| Firmware | Source and purpose |
| --- | --- |
| **Official 8BitDo** | Original vendor firmware, including reviewed official downloads and stock restoration. Currently, only the exact reviewed **v1.10** image can be installed. |
| **ClosetPie107 community firmware** | The upstream open-source patches, including their Nintendo-compatible Bluetooth support, connection/mode work and persistent mode memory. Choose this to use the upstream firmware unchanged. |
| **Studio Hybrid** | Our modified build of that community project. It replaces the **Switch-compatible Bluetooth personality on Home + Y** with gamepad + keyboard + mouse output, and adds configurable Hybrid profiles and Quick Layers. |

The target is the **Xbox-layout 8BitDo Ultimate 2 Wireless**. The similarly named **Ultimate 2 Bluetooth** is different hardware. Studio does not flash the receiver.

## What is Hybrid mode?

![Hybrid connects the controller by Bluetooth and provides Xbox Series-compatible gamepad controls, keyboard keys and mouse pointer, clicks and wheel on supported hosts](docs/images/hybrid-inputs.svg)

With Studio Hybrid installed, set the rear switch to **BT**, power the controller off, then hold **Y** while pressing **Home**. Pair it through your host’s Bluetooth settings if needed.

Hybrid lets the same controller provide:

- **Gamepad controls** using an Xbox Series-compatible Bluetooth report format.
- **Keyboard keys and shortcuts** assigned to controller buttons.
- **Mouse input:** stick-driven pointer movement, mouse-button clicks and vertical wheel scrolling.

For example, keep ordinary gamepad controls while making **L4 = Escape** and **R4 = Insert**. Or hold a configured button to temporarily turn the controller into desktop controls. A keyboard/mouse assignment replaces that control’s gamepad output by default; you choose the mappings.

Over Bluetooth, the gamepad uses **Xbox Series-compatible BLE HID**. XInput is a Windows input API, so the API exposed to an individual game depends on the host’s driver/input stack. Existing **USB and receiver XInput modes** remain available. Hybrid keyboard/mouse output is **Bluetooth-only**, owner-tested on Linux and Windows; the tested iPhone and iPad recognize the gamepad component only.

### What changes from the upstream firmware?

| Bluetooth shortcut | ClosetPie107 baseline | Studio Hybrid build |
| --- | --- | --- |
| **Home + B** | Native 8BitDo Bluetooth personality | Retained |
| **Home + X** | Xbox Elite-compatible Bluetooth personality | Retained |
| **Home + Y** | Switch-compatible Bluetooth personality | Replaced by **Hybrid** |

The upstream Bluetooth-slot system is retained. Hybrid’s mapping layers apply **only in Hybrid mode**; they do not add keyboard/mouse layers to the other Bluetooth personalities. Choose the original community or official firmware if you need the replaced Switch-compatible personality.

## Profiles and Quick Layers

![The profile button cycles profiles 1, 2 and 3. Each has a Normal mapping and a Quick Layer active only while its chosen button is held](docs/images/hybrid-layers.svg)

Hybrid has **three saved profiles**, cycled with the controller’s physical profile button. Each profile contains:

1. **Normal:** your everyday mappings.
2. **Quick Layer:** alternate mappings active while you hold a button you choose. Release it to return immediately to Normal.

Each profile gets one Quick Layer and its own hold button. You can choose whether that button also sends its normal output. Controls left unchanged in the Quick Layer inherit Normal. The diagram’s PL, PR and L4 choices are examples, not mandatory assignments.

### Example: play normally, hold PL for desktop controls

| Control | Normal | While holding PL |
| --- | --- | --- |
| Left stick | Gamepad left stick | Mouse pointer |
| Right stick | Gamepad right stick | Vertical scroll wheel — **Y only** |
| L4 | Escape | Left mouse click |
| R4 | Insert | Right mouse click |

Set this up in **Hybrid Settings → select a profile → Mouse → While holding PL**. Keep the left stick as a pointer, choose **Vertical scroll wheel (Y axis)** for the right stick, and start around **10–12 steps/s**. Configure the clicks in **Buttons & keys**. Review and save the draft.

![Hybrid Settings with a PL-held Quick Layer: left stick moves the pointer and right-stick Y scrolls at 12 steps per second](docs/images/studio-hybrid.png)

*Example configuration rendered in Studio. Existing settings are not replaced with this example automatically.*

### Lighting and hardware tuning

Each Hybrid profile remembers **Dynamic, Hotwheel, Custom LED rings or Off** lighting. Custom mode edits twelve LEDs around each stick, with fill-left, fill-right and fill-both shortcuts. **Normal and Quick Layer share their profile’s RGB**; separate Quick Layer lighting is not implemented.

Hybrid Profile 1/2/3 also reuses the hardware tuning of the matching regular onboard Profile 1/2/3: stick/trigger ranges, inversion/swap options, motor strength and trigger-vibration settings. Edit these in **Customize or Hybrid Settings**; the shared-settings notice explains that saving affects both matching profiles. Hybrid button mappings and RGB remain separate from the regular profile mappings/RGB. The regular onboard profiles themselves are existing controller features.

<details>
<summary>See the per-LED lighting editor</summary>

![Customize’s lighting editor with two rings of twelve individually editable colored LEDs](docs/images/studio-lighting.png)

*Demonstration colors, not a read from someone’s controller.*

</details>

## Install on Linux

For **CachyOS, Arch Linux and EndeavourOS**, including KDE Plasma desktops:

1. Open [the latest release](https://github.com/Filer2021/Ultimate2Studio/releases/latest).
2. Download **Install-Ultimate2Studio.sh** under **Assets**.
3. Run it as your normal desktop user:

   ```sh
   bash ~/Downloads/Install-Ultimate2Studio.sh
   ```

4. Follow pacman’s prompts, reconnect your controller/receiver, then open **Ultimate 2 Studio** from your application menu.

The installer handles dependencies, device permissions and the launcher. It performs the normal full Arch system update and requests administrator access where needed. Studio runs as your normal user. No manual Git checkout, submodule setup or firmware compiler is required. Installing or updating the app does not flash the controller.

[Full installation, update, repair and removal instructions](docs/install-arch.md)

## Connect, configure and save

| Task | Connection to use |
| --- | --- |
| Regular lighting, mappings and tuning | Normal **USB**, or the **2.4 GHz receiver in XInput** |
| Read/save Hybrid profiles and Quick Layers | Normal **direct USB** |
| Use Hybrid gamepad, keyboard and mouse | **Bluetooth, Home + Y** |
| Live input tests | Supported USB, receiver and Bluetooth modes exposed by Linux |

Settings are **drafts** until you choose **Save to controller…** and confirm the review. Selecting a profile in the editor chooses what you edit; the physical profile button chooses what is active. Once saved, controller mappings and lighting work without Studio or a background service on the host.

## Install firmware and keep a recovery path

**Hybrid 0.1.1-beta.3 is the recommended stable beta**, owner-tested on Manjaro Linux and Windows 11. iPhone/iPad gamepad operation is tested, with no Hybrid keyboard/mouse support observed there. Test scope is recorded separately from automated checks.

1. Select the correct **Wireless-controller** firmware build.
2. Power off. Hold **LB + RB** while plugging a USB data cable directly into the PC, then release.
3. Choose **Back up and validate** and keep the verified full backup.
4. Review the result, choose **Install firmware…** and confirm deliberately. Leave the cable connected through complete readback.
5. Power-cycle afterwards and first check normal USB operation.

Stock restoration and private backups use the same reviewed workflow. Firmware is distributed as verified **patch JSON**, not a full proprietary 8BitDo image. Stock images, calibration and pairing data stay in your private data directory.

Already using **0.1.1-beta.3**? This stable promotion changes status only; **the firmware bytes are unchanged and no reflash is needed**. Users of the older **0.1.0-beta.3** need the newer firmware for the Windows fixes.

[Recovery guide](docs/recovery.md) · [Firmware details and limitations](docs/hybrid-full.md)

## Updates and current support

Studio checks for app releases at startup and offers **Settings → Update and restart**. Downloads are verified, a separate installation is tested before activation, and the previous app is retained for rollback. Firmware has a separate refresh/install workflow. **An app update never installs firmware automatically.**

**New firmware or revised firmware information does not normally require updating Studio.** In **Firmware → Studio Hybrid**, choose **Refresh Studio firmware from GitHub**. Studio downloads the current [firmware catalog](firmware/catalog-v2.json), verifies its patch files and updates the list in the open window. Version/status information and compatibility notes come from that catalog. Refreshing does not reflash anything. A Studio update is needed when a firmware feature introduces a new configuration protocol/editor or device identity that the app must support, or when fixing an app bug. [Catalog and publishing details](docs/firmware-catalog.md).

| Component | Current status |
| --- | --- |
| Studio desktop application | Linux; Arch-based installer available |
| Hybrid 0.1.1-beta.3 on Linux | All features owner-tested on Manjaro; recommended stable beta |
| Hybrid 0.1.1-beta.3 on Windows Bluetooth | All features owner-tested on Windows 11; recommended stable beta |
| Windows USB gamepad use | Owner reports working |
| iPhone / iPad Hybrid use | Xbox-compatible gamepad works; keyboard/mouse not recognized; Apple rumble not separately qualified |
| Apple TV use | Not tested; gamepad use is the intended focus |
| Hybrid output over USB / 2.4 GHz | Not implemented; existing gamepad modes remain |
| Gyro-to-mouse / gyro routing in Hybrid | Not included |
| Debian / Ubuntu packaging | Planned |

A successful owner test is not a promise that every game, browser or driver handles all HID features identically. See the [validation record](docs/testing.md) for automated and physical evidence.

## Credits, source and licenses

- **[ClosetPie107 and the upstream firmware contributors](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware):** the community firmware-patch foundation, Bluetooth personalities/slots, Nintendo support and persistent mode work. Studio Hybrid is built from a [pinned upstream baseline](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/commit/981188b7044a1e8a1315e0fee195683ee29588ee) with our changes applied. We do not claim those upstream features as our invention. [Original MIT license](controller/upstream/LICENSE).
- **[Miguel Sanz / MiguelSanzBr](https://github.com/MiguelSanzBr/8bitdo-ultimate2-linux):** the Linux configurator and protocol/backend foundation reused by Studio. [Original MIT license](backend/upstream/LICENSE).
- **Ultimate 2 Studio contributors:** the Studio interface, reviewed firmware-management workflow and downstream Hybrid mapping, Quick Layer, RGB and pointer/scroll additions. [Studio MIT license](LICENSE).
- **8BitDo:** the original hardware and proprietary stock firmware. This is an independent, unofficial project.

Pinned upstream sources and license notices ship with the app. The screenshot/diagram rendering scripts are in `scripts/render-readme-images` and `scripts/render-readme-diagrams`; screenshots use demonstration settings, and the diagrams are original project illustrations.

[Developer installation](docs/install-arch.md#developersource-checkout-installation) · [Architecture](docs/architecture.md) · [Firmware distribution](docs/releases.md) · [Testing](docs/testing.md)
