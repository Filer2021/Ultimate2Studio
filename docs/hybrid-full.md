# Full Series Hybrid candidate — 0.1.1-alpha.2

This candidate restores **four Bluetooth host slots, standalone Home + X/B, remembered startup modes and Studio receiver-mode preferences**, while retaining the Series gamepad + separate keyboard/mouse implementation tested in alpha.1. It targets **Ultimate 2 Wireless controller**, not Ultimate 2 Bluetooth or the receiver. **Studio 0.4.5 or later is required.**

**Owner test update, 2 December 2026:** alpha.2 Hybrid tests are reported successful on Windows and Linux; standalone Bluetooth XInput and DInput also work. On iPhone, Hybrid continues to provide working gamepad input only. iPad testing is planned. These are owner observations; exhaustive four-slot switching/reconnect coverage has not been separately reported, and this release remains an alpha candidate. Alpha.1's earlier keyboard, mouse, gamepad, reconnect and rumble results remain separate historical evidence.

Credit: [ClosetPie107 and contributors](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware), MIT. Base integration is pinned to `981188b7044a1e8a1315e0fee195683ee29588ee`; Series descriptor/rumble conversion follow `80fa983b7acfe44ee83dfb2a1b2adf657053edf9`. Studio is an independent downstream modification.

## Restored controls

Start with the controller **powered off**, rear switch **BT**. Hold the direction/letter, then press Home.

| Shortcut | Behavior |
| --- | --- |
| **Home + Y** | Hybrid: Series-format gamepad, keyboard and mouse; recalls the last Hybrid slot |
| **Home + X** | Standalone Series-format Bluetooth gamepad; recalls the last Xbox slot |
| **Home + B** | Native Bluetooth HID / DInput; recalls the last native slot |
| **Home + Up / Down / Left / Right** | Recall that slot and its assigned protocol |
| **Direction + Y + Home** | Assign Hybrid to that slot |
| **Direction + X + Home** | Assign standalone Series to that slot |
| **Direction + B + Home** | Assign native DInput to that slot |
| **Home alone** | Recall the last-used slot and protocol |
| **Hold Pair** | Pair the selected slot to its host |
| **Profile button in Hybrid** | Cycle the three Hybrid mapping/RGB profiles |

Existing slot assignments are retained; this is not a factory reset. Changing a slot's protocol clears **that slot's** old bond and requires pairing it again. Each of the four slots holds one host/protocol pairing. Home + Y chooses the **last-used Hybrid slot**, so use Home + direction when selecting a particular computer.

All three Normal/Quick mapping pairs, hold-button settings, pointer and Y-only wheel, three RGB records, startup profile and matching onboard stick/trigger/motor tuning remain. USB uses the unified Windows settings bank in either rear-switch position. Normal USB, wired DInput (hold B while plugging in), receiver XInput/DInput/Switch and receiver preference read/write remain available. The receiver firmware is unchanged. Hybrid keyboard/mouse output remains Bluetooth-only.

## Protocol differences and limits

- **Series gamepad input contains standard Xbox controls, not independent Elite paddle/gyro vendor fields.** In Hybrid, all physical buttons remain mappable to keyboard/mouse or standard gamepad controls and Quick Layer activation. Native DInput retains raw extra-button/motion input; use that mode when an app needs independent L4/R4/PL/PR gamepad controls. This is a protocol boundary, not a new keyboard/mouse restriction.
- Standalone Home + X now uses Series identity `045e:0b13`, not the older Apple-oriented Elite `045e:0b05`. It needs a **fresh standalone-X pairing**. Hybrid gamepad input is owner-tested on iPhone; keyboard/mouse there and iPad operation are not established.
- The Hybrid Down-slot identity/report layout is retained from alpha.1, and its saved notification subscriptions are migrated. Other slots have separate subscription records. If the fixed-slot test was paired to Linux after Windows, that one slot's bond may have been replaced: pair each host into its own slot for the new test.
- Current beta.2/beta.3/alpha.1 use the supported **v6 pairing-record prefix**. Pre-v6 community prefixes remain read-only, as in alpha.1; the firmware refuses writes rather than discarding them. Stock with no journal is supported. Hybrid mapping file/journal schemas are unchanged and older mapping exports still import.
- Gyro mouse, Quick Layer lighting overrides and Hybrid over USB/receiver remain outside this release.

## Saved lighting for each Hybrid profile

Each of the three Hybrid profiles remembers its own lighting mode and colors. In **normal USB**, open **Hybrid Settings**, select the profile at the top, then **Lighting**. Choose **Dynamic**, **Hotwheel**, **Custom LED rings** or **Off**, edit its colors, and click **Save to controller**. Repeat for the other profiles as needed. Customize lighting belongs to the regular USB/receiver profiles; it does not set Hybrid lighting. Normal and its held Quick Layer share the same RGB configuration.

The controller's lighting button changes the current effect temporarily in Hybrid. It does not rewrite that profile's saved RGB record. Switching away and back reapplies the mode saved through Studio. Thus a profile saved as Custom returns to Custom, while a profile saved as Dynamic returns to Dynamic. An untouched Hybrid lighting record uses factory Dynamic teal/pink. If a mode saved and confirmed through Hybrid Settings does not return correctly, that is a separate issue to investigate.

## Why Studio needs one update

Studio 0.4.5 recognizes the `045e:0b13` Bluetooth gamepad and its exact Series rumble descriptor, adds the matching device permission rule, and validates two additional exact patch regions: the native Report Map length field and **336 stock-zero bytes immediately after the complete protected peer firmware**, within the original application extent. Only descriptor/advertising data occupy that tail; application size, bootloader, peer and calibration/pairing sectors are not expanded or overwritten by installation.

This is an actual installer/device-support change, so older Studio cannot learn it by refreshing names alone. Firmware publication afterwards remains separate from app publication. The new firmware feed is `firmware/catalog-v2.json`, with a separate local catalog cache. The v1 feed/cache remains available to Studio 0.4.4 and earlier so their refresh/startup and app rollback remain usable. Firmware artifacts still use immutable commit URLs and SHA-256 verification.

Update Studio through **Settings → Check for updates → Update**, or the normal Arch/CachyOS installer. Save editor drafts before updating. The installer/updater installs changed device rules as part of setup and may ask for administrator authentication. Run Studio as the normal desktop user. Updating the app does **not** flash the controller.

## Install and keep settings

1. Export regular `.u2cfg` and Hybrid JSON settings. Keep a verified full-flash backup privately; do not publish pairing keys. The development machine retains the original pre-Windows backup and the verified configuration-restore snapshots.
2. In Studio 0.4.5, **Firmware → Studio → Refresh Studio firmware from GitHub**, select **0.1.1-alpha.2** (hardware test pending).
3. Power off, hold **LB + RB while plugging in USB**, then **Back up and validate**. Review the exact target, install and keep USB connected through final readback.
4. Unplug/power-cycle, reconnect normally by USB. Read Customize and Hybrid Settings. Confirm the stored mappings, hold button, pointer/wheel and RGB still match. The on-flash profile format is unchanged; no factory reset is needed. If restoring an export is necessary, import the saved onboard `.u2cfg` first, then Hybrid JSON, review/save and read back. Existing drafts should be reloaded after firmware changes.

No new firmware is installed automatically. A rollback to alpha.1 or beta.3 uses the same application-only backup/validation/install workflow. Normal firmware installation preserves all non-application sectors; runtime slot selection changes only the relevant saved slot/mode and existing journal/SMP areas. Keep exports because application rollback cannot undo settings changed while testing another firmware.

## Suggested two-computer test

For example, keep **Down = Windows Hybrid**, **Right = Linux Hybrid**:

1. Off → **Down + Y + Home**, then Pair on Windows. Remove only an obsolete Hybrid pairing on that host if necessary.
2. Off → **Right + Y + Home**, then Pair on Linux. Avoid accidentally selecting the old fixed-slot Hybrid entry with the same display name.
3. Off → **Home + Down**: Windows must reconnect without pairing. Test gamepad, keyboard/mouse, PL-held pointer/wheel/clicks, and a short Steam vibration ping with automatic stop and no link drop.
4. Off → **Home + Right**: repeat on Linux, including Minus/Plus in the browser tester. Repeat switches twice and test Home-alone after a power cycle.
5. For standalone Xbox, assign an available slot with **Direction + X + Home** and pair it afresh. Check XInput/gamepad, reconnect and vibration on Windows, then Linux if desired. For native DInput use **Direction + B + Home** and check raw extras/D-pad/rumble. Changing an occupied slot's protocol requires pairing that slot again.
6. Check normal USB in both rear-switch positions, B + USB DInput and receiver XInput/DInput. Verify profiles and tuning, all three Hybrid profiles, Quick Layer release behavior, RGB and scrolling.

The [read-only Windows collector](../scripts/windows-controller-check.ps1) can capture native XInput evidence with separate `-CaptureLabel full-hybrid-first`, `full-hybrid-reconnect` and `full-xbox` runs. It does not capture keyboard/mouse input or send rumble. Browser naming alone is not native XInput API evidence.
