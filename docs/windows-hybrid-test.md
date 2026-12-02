# Windows Hybrid test 2 — 0.1.1-alpha.1

This is an **experimental controller firmware**, not a Studio update or a stable-beta replacement. It targets **Ultimate 2 Wireless**, not Ultimate 2 Bluetooth or its receiver. The goal is to test the working community Xbox Series Bluetooth format together with Studio's keyboard/mouse mappings, then compare first pairing and bonded reconnect. The owner has confirmed the **core Windows Hybrid path** on one laptop; Linux regression and complete feature coverage remain pending.

Credit: this experiment modifies [ClosetPie107 and contributors' community firmware](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware). The existing patch/bootloader integration is pinned to `981188b7044a1e8a1315e0fee195683ee29588ee`; the Series descriptor and rumble strength calculation come from revision `80fa983b7acfe44ee83dfb2a1b2adf657053edf9`. Both are MIT licensed. This is an independent Studio modification, not an upstream release.

## Initial owner result — 2026-12-02

After installing this image and starting Bluetooth with Home + Y, the owner reports that the Windows laptop and browser gamepad tester detect the controller and **all axes respond correctly**. This is the first-pairing browser result. Keyboard/mouse/Quick Layers, power-cycle reconnect without re-pairing, vibration without link loss, a native XInput capture and Linux regression checks remain pending for this image. It remains an experimental alpha; the older community baseline acceptance is separate.

## Follow-up owner result — 2026-12-02

After restoring the saved regular/Hybrid configuration over USB, the owner confirms **keyboard, mouse and XInput/gamepad work on Windows and work again after disconnect/reconnect**. They separately confirm a short **Steam vibration ping works, stops and keeps the link connected**. These are owner observations on the same Windows 11 laptop, not a new diagnostic capture or qualification of every Windows adapter/host. Full three-profile/Quick Layer/wheel/RGB coverage and a Linux regression pass on this image remain to be established.

The owner also tried Home + B/X and the arrow-based host selection: these do not change Bluetooth mode/slot in this image, **by design**. They were removed to fit the isolated test; their absence does not indicate a new Windows fault. Recovering space and restoring those modes/slots is follow-up firmware work, not part of this image's acceptance. Firmware bytes are unchanged by recording these results.

## What changes

| Area | Test behavior |
| --- | --- |
| Bluetooth gamepad | Xbox Series format `045e:0b13`, firmware identity `0x0509`, 16-byte input body; the format that worked in the community Windows baseline |
| Keyboard / mouse | Separate Bluetooth HID service, same mappings and report lengths as beta.3 |
| Profiles | Three Normal profiles, one held Quick Layer for each, three RGB configurations; mouse pointer, vertical wheel, button remaps and shared onboard stick/trigger/motor adjustments retained |
| Rumble | Series output report, existing strength conversion; motor operations queued outside ATT callbacks, automatic stop and disconnect stop retained |
| Reconnect | Authenticated notification subscriptions saved per pairing generation and restored on the next encrypted connection; separate gamepad/desktop suspend controls |
| USB / receiver | Existing input modes and USB Studio configuration retained; Bluetooth Hybrid keyboard/mouse remain Bluetooth-only |

### Deliberate test restrictions

- **One Bluetooth personality and one host slot:** the existing **Down slot** is used for this experiment. Home + Y starts it; Home + B/X and direction shortcuts do not select other Bluetooth personalities/slots in this image. Other three slots are retained in storage, but unavailable until rollback. Use the Windows PC for this slot. Do not test switching among your phone/PC slots with this image.
- The test has a distinct Bluetooth identity. **Pair once afresh**, even if the displayed name is still “8BitDo Hybrid”. Returning to another firmware may require pairing again too.
- Series gamepad reports have **no separate paddle bits**. L4/R4/PL/PR still work as keyboard/mouse bindings and Quick Layer activators, and can map to standard gamepad buttons. Their original independent gamepad outputs are unavailable in this test. Full Linux feature parity is not yet claimed.
- Studio's software control for the receiver's remembered 2.4 GHz input mode is omitted to fit. Physical receiver-mode shortcuts remain. No receiver firmware change is needed.
- Studio **0.4.4** can install this build and configure it over USB. Its Bluetooth live diagram and motor diagnostics do not yet recognize the new Series identity. Test Bluetooth gamepad input through Windows XInput/Steam and test keyboard/mouse directly. An app identity-support change is a separate follow-up if this experiment succeeds.
- Only the current **v6 community pairing-record prefix** is writable; older prefixes are preserved read-only. Both the tested current community build and beta.3 use v6. Mapping extension migration from schemas 2–5 is retained.
- Gyro output, Quick Layer lighting overrides and Apple qualification are outside this test.

## Installation through Studio

1. Keep a verified **full flash backup**, regular onboard `.u2cfg` export and Hybrid JSON export outside GitHub. A full flash backup can contain Bluetooth bonding keys; do not upload it. Existing private backups are retained on the development machine.
2. Open **Firmware → Studio → Refresh Studio firmware from GitHub**. Select **0.1.1-alpha.1**, hardware test pending. Alternatively, a developer-staged copy appears after **Reload local builds**. No Studio reinstall or restart is required for a catalog refresh.
3. Power off, then hold **LB + RB while plugging in USB**. Run **Back up and validate**, inspect the selected target/version, then **Install firmware…** and confirm. Keep USB connected through complete flash readback. If validation refuses the current image, stop and retain the log; do not use a force/recovery override.
4. Unplug, power-cycle, reconnect normally over USB. Confirm Firmware identifies `0.1.1-alpha.1`; confirm regular controls/configuration still read. If Hybrid settings reverted during the earlier community test, import the saved Hybrid JSON through **Hybrid Settings**, review and save to controller. Restore onboard `.u2cfg` first if needed. Do not replace your saved exports with defaults.
5. Unplug USB, put the rear switch on **BT**, power on with **Home + Y**, then hold **Pair**. On Windows remove only an obsolete **8BitDo Hybrid** entry if necessary and pair the new test identity. Leave unrelated phone/community pairings intact.

Installation writes only reviewed application sectors and verifies them; it is not a full-chip restore. Runtime settings/subscription saves use the existing two journal sectors with their commit header written last. These precautions and offline interruption tests reduce risk; hardware power-loss recovery has not been physically tested for this image.

## Windows acceptance sequence

Close Steam and other remapping/controller tools for the first pass; disconnect other gamepads. Keep a normal keyboard/mouse available. Test in an empty text editor rather than a game/menu that could react to configured key shortcuts.

1. **First pairing:** in `joy.cpl` and a browser tester, leave the controller neutral, then press A/B/X/Y, Minus/Plus, D-pad, each bumper and stick click separately; move one stick at a time and each trigger. Look for stable neutral values, correct independent controls and a standard gamepad mapping. Physical extras should produce their configured keyboard/mouse/standard-button mappings, not separate Series paddles.
2. **Desktop mappings:** check your Normal keys, hold the configured Quick Layer button, move the pointer stick and the wheel stick, and test left/right click. Release the activator: sticks and buttons must return to Normal, with no stuck key, click or scrolling. Cycle all three profiles and verify RGB.
3. Run the standalone [read-only Windows collector](../scripts/windows-controller-check.ps1):

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\windows-controller-check.ps1 -CaptureLabel hybrid2-first
   ```

   A connected XInput slot must report error **0** and change when controls move. This script does **not** capture keyboard/mouse traffic or send rumble. The output filename is unique; keep it.
4. **Bonded reconnect:** power off and on with Home, without removing/re-pairing. Repeat gamepad, keyboard, mouse, wheel and Quick Layer tests. Capture again with `-CaptureLabel hybrid2-reconnect`. Repeat the power cycle twice and try a PC Bluetooth off/on cycle. Pairing success without input is a failure.
5. **Rumble:** after the independent input checks, open Steam and send one short controller-test ping. Confirm both motors, automatic stop, and **no Bluetooth disconnect/reconnect**. Then verify gamepad and desktop mappings again. A browser without Bluetooth rumble support is not by itself proof that firmware rumble failed.
6. Return to Linux and repeat gamepad, keyboard/mouse, wheel, profile, reconnect and rumble checks, using host tools rather than Studio 0.4.4's Bluetooth diagram. The production beta.3 Linux acceptance does not qualify this new image.

Please report first pairing and reconnect separately, and whether rumble caused any link drop. Return the two small diagnostic JSON files, not flash backups or pairing keys. Success on this laptop remains distinct from broader Windows/Linux support.

## Rollback

Keep **0.1.0-beta.3** available for the known Linux Hybrid behavior, and the unmodified tested community Series build for the Windows baseline. Returning to beta.3 is an application install through Studio, with the same backup/validation/readback steps. Returning to the newer community layout still requires the pinned upstream procedure until Studio supports that layout; do not bypass Studio's target/layout guard.

Application-only rollback does not restore settings that another firmware has changed. Import the saved onboard `.u2cfg`, then the saved Hybrid JSON when needed, and save through Studio. A full-flash dump remains a private recovery reference; do not blindly write it over the whole chip. Removing the test sidecar is unnecessary: beta.3 ignores it, and a normal beta.3 settings commit replaces the journal sector normally.
