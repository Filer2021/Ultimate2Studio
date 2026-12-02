# Full Series Hybrid — 0.1.1-beta.3

The **recommended stable beta** retains **four Bluetooth host slots, standalone Home + X/B, remembered startup modes and Studio receiver-mode preferences**, with a Series gamepad + separate keyboard/mouse implementation. It fixes Hybrid lighting ownership and two reproduced queue/transport edge cases. It targets **Ultimate 2 Wireless controller**, not Ultimate 2 Bluetooth or the receiver. **Studio 0.4.6 or later is required.** [Full review and validation](firmware-review-0.1.1-beta.3.md).

**Owner acceptance, 2 December 2026:** the owner tested **0.1.1-beta.3**, reports all features working on Linux and Windows, and confirms the intermittent lighting bug is gone. On iPhone and iPad, Hybrid works as an Xbox-compatible gamepad only; keyboard/mouse are not recognized. Apple desktop-input work is outside the current scope; gamepad use is the focus on those devices. Apple TV has not been tested. This is owner-reported acceptance on their devices, not exhaustive qualification of every host/game/driver. The reviewed firmware bytes and hashes are unchanged by promotion; existing beta.3 users need only refresh Studio's firmware list.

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
| **Lighting button** | Change the global effect using the original stock controls; it stays selected across profiles and reboot |

Existing slot assignments are retained; this is not a factory reset. Changing a slot's protocol clears **that slot's** old bond and requires pairing it again. Each of the four slots holds one host/protocol pairing. Home + Y chooses the **last-used Hybrid slot**, so use Home + direction when selecting a particular computer.

All three Normal/Quick mapping pairs, hold-button settings, pointer and Y-only wheel, three RGB palettes, startup profile and matching onboard stick/trigger/motor tuning remain. The effect is global, matching stock controls; profile changes replace colors without overriding that effect. USB uses the unified Windows settings bank in either rear-switch position. Normal USB, wired DInput (hold B while plugging in), receiver XInput/DInput/Switch and receiver preference read/write remain available. The receiver firmware is unchanged. Hybrid keyboard/mouse output remains Bluetooth-only.

**Known beta.3 limitation:** native Bluetooth Home + X/B still loads the separate legacy Android/Bluetooth profile bank. USB/receiver Customize edits do not reach that bank. The [beta.4 candidate](native-profile-bank-fix.md) corrects this by sharing the regular record across all those connections, while preserving separate Hybrid colors/mappings. It needs physical validation and does not require a Studio update.

## Protocol differences and limits

- **Series gamepad input contains standard Xbox controls, not independent Elite paddle/gyro vendor fields.** In Hybrid, all physical buttons remain mappable to keyboard/mouse or standard gamepad controls and Quick Layer activation. Native DInput retains raw extra-button/motion input; use that mode when an app needs independent L4/R4/PL/PR gamepad controls. This is a protocol boundary, not a new keyboard/mouse restriction.
- Standalone Home + X now uses Series identity `045e:0b13`, not the older Apple-oriented Elite `045e:0b05`. It needs a **fresh standalone-X pairing**. Hybrid gamepad input is owner-tested on iPhone and iPad; keyboard/mouse are not recognized there. Apple rumble has not been separately qualified.
- The Hybrid Down-slot identity/report layout is retained from alpha.1, and its saved notification subscriptions are migrated. Other slots have separate subscription records. If the fixed-slot test was paired to Linux after Windows, that one slot's bond may have been replaced: pair each host into its own slot for the new test.
- Current beta.2/beta.3/alpha.1 use the supported **v6 pairing-record prefix**. Pre-v6 community prefixes remain read-only, as in alpha.1; the firmware refuses writes rather than discarding them. Stock with no journal is supported. Hybrid mapping file/journal schemas are unchanged and older mapping exports still import.
- Gyro mouse, Quick Layer lighting overrides and Hybrid over USB/receiver remain outside this release.

## Saved lighting for each Hybrid profile

In **normal USB**, open **Hybrid Settings**, select the profile at the top, then **Lighting**. Choose **Dynamic**, **Hotwheel**, **Custom LED rings** or **Off**, edit the profile's colors, and click **Save to controller**. The selected effect is global across all profiles and connections, just like the physical lighting button. Each Hybrid profile retains separate colors and speed, shared by Normal and its Quick Layer. Customize edits the separate regular USB/receiver palettes; both tabs use the same stock global effect.

The physical button changes the persistent effect in the original LED peer. Switching Hybrid profiles or rebooting must not replay an old Studio mode over it. Earlier builds attempted per-profile effects against an out-of-date mode cache, producing intermittent behavior; the earlier explanation that button changes were intentionally temporary was incomplete. Beta.3 removes that replay. Existing RGB records and exports are preserved; their old mode-hint byte no longer overrides the live global mode. Old exports without a global mode field import colors without changing the selected global effect.

## Why Studio needs an update

Studio 0.4.5 recognizes the `045e:0b13` Bluetooth gamepad and its exact Series rumble descriptor, adds the matching device permission rule, and validates two additional exact patch regions: the native Report Map length field and **336 stock-zero bytes immediately after the complete protected peer firmware**, within the original application extent. Only descriptor/advertising data occupy that tail; application size, bootloader, peer and calibration/pairing sectors are not expanded or overwritten by installation.

This is an actual installer/device-support change, so older Studio cannot learn it by refreshing names alone. Firmware publication afterwards remains separate from app publication. The new firmware feed is `firmware/catalog-v2.json`, with a separate local catalog cache. The v1 feed/cache remains available to Studio 0.4.4 and earlier so their refresh/startup and app rollback remain usable. Firmware artifacts still use immutable commit URLs and SHA-256 verification.

Studio **0.4.6** adds the global-mode editor/readback required by beta.3, preserving older firmware behavior. Update through **Settings → Check for updates → Update**, or the normal Arch/CachyOS installer. Save editor drafts before updating. The installer/updater installs changed device rules when necessary and may ask for administrator authentication. Run Studio as the normal desktop user. Updating the app does **not** flash the controller.

## Install and keep settings

1. Export regular `.u2cfg` and Hybrid JSON settings. Keep a verified full-flash backup privately; do not publish pairing keys. The development machine retains the original pre-Windows backup and the verified configuration-restore snapshots.
2. In Studio 0.4.6, **Firmware → Studio → Refresh Studio firmware from GitHub**, select **0.1.1-beta.3**, the recommended Linux + Windows tested beta. Already running this exact build? No reflash is needed for this status promotion.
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
