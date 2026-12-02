# Regular Bluetooth profile bank fix — 0.1.1-beta.4

**Fully working, recommended stable beta, accepted by the owner on 3 December 2026. Studio 0.4.6 supports the firmware; current Studio 0.4.7 improves lighting confirmation.** Refresh the firmware list to update the recommendation. Existing Beta 4 users need no reflash or app reinstall. Target: Ultimate 2 Wireless controller, not the Bluetooth model or receiver. No firmware is installed automatically.

## Why the old ornament remained

Beta.3 unified wired USB in both rear-switch positions with the 2.4 GHz regular profile bank. **Native Bluetooth Home + X and Home + B still selected the separate stock Android/Bluetooth bank.** Saving Customize over USB changed the shared USB/receiver record; it did not replace that separate bank's colors or mappings.

During USB/Bluetooth handoff, the original profile loader can apply that older regular record before Hybrid reapplies its own RGB palette. This accounts for the reported old ornament in native Bluetooth and provides the code-level explanation for the brief old-pattern flash. The legacy bank's current colors were not directly read during this investigation; the owner's observations and the inspected routing establish the mismatch. The regular and Hybrid records read twice over USB matched and were backed up privately without changing any settings.

## What beta.4 changes

| Mode | Through 0.1.1-beta.3 | 0.1.1-beta.4 |
| --- | --- | --- |
| USB, rear switch in either position | Shared regular bank | Shared regular bank |
| Receiver / 2.4 GHz | Shared regular bank | Shared regular bank |
| Native Bluetooth XInput / DInput | Separate legacy Bluetooth bank | **Same shared regular bank** |
| Bluetooth Hybrid mappings / RGB | Three separate Hybrid profiles | Unchanged, separate Hybrid profiles |
| Hybrid stick/trigger/motor tuning | Matching shared regular profile | Unchanged |

Only the three existing audited profile load/apply/save call sites use the shared-bank selector. The real physical transport accessor remains unchanged, so forcing a profile bank does not force Bluetooth to become USB or alter the rear-switch behavior. The native-mode handoff worker now expects bank 3 too. Switching from Hybrid's temporary tuning selection to normal USB/native mode still reloads the saved regular profile even when the bank number is already 3.

No RGB or mapping data is copied or erased to perform this unification. Existing USB/receiver settings become the regular Bluetooth settings. The old Bluetooth record remains unused and is retained for recovery/rollback; it is not extra executable memory that this patch can reclaim. Hybrid colors/mappings, bonds, host slots, subscriptions, global lighting mode, input descriptors and rumble paths are unchanged. The global lighting effect continues to follow the physical button and Studio's verified stock command, as in beta.3.

## Full profile sharing

Beta.4 shares the **complete regular profile record**, not only RGB: all three profile slots, saved regular button mappings/macros, left/right stick ranges and dead zones, axis inversion/swap options, trigger ranges/options, native motion/gyro-to-stick settings, motor strength and trigger-vibration settings, plus each profile's RGB palettes. Configure them through USB Customize; native Bluetooth X/D and receiver modes load that same record. Output capabilities still depend on the active protocol and host.

Hybrid keeps its own Normal/Quick mappings and RGB palettes. Its matching stick/trigger/motor tuning reuses the regular profile, as before. Native motion/gyro routing is not added to Hybrid. The effect selector remains global and is separate from the saved per-profile palettes.

**3 December observation:** the owner reports the palette correction appears to work. They also reported a successful profile save accompanied by an animation-confirmation warning after native Bluetooth XInput → USB. A read-only check caught a missing mode reply while Custom remained selected. [Studio 0.4.7](releases/v0.4.7.md) avoids redundant mode writes, paces the asynchronous confirmation and reports genuinely unconfirmed modes accurately. Beta.4 needs no reflash for this app fix. The subsequent owner report accepts the latest setup as fully working and recommended. iPhone/iPad gamepad operation is the intended mobile scope; keyboard/mouse there is not a release warning.

## Validation and remaining check

The generated-C suite passes **2,419,005 simulated checks** under ASan/UBSan, with **239 Studio tests** and the retained controller suites passing. The new simulated ROM fixture distinguishes old/current records and checks all 24 custom LEDs, the other RGB blocks and mapping bytes for both native personalities across all four slot latches. It exercises stale-bank repair, charging/enumeration states, USB attach/detach, no reload loop, Hybrid/regular palette separation and zero incidental settings writes. Restoring beta.3's old selector makes the regression suite fail.

The emitted selector must be the exact four-byte constant-return routine. All other bytes in the stock profile implementation are required to remain identical except the four previously reviewed call sites. Existing physical-transport, GATT, callback, peer, flash, stack and rollback guards remain. These original offline checks remain separate from the subsequent owner acceptance; the build manifests retain their original offline provenance.

Main cave **12,038/12,224**, secondary **768/768**, descriptor tail **332/336**, runtime **424/448**; no image or RAM expansion. Independent target builds and protected install/rollback simulations are recorded in the release manifests. A synthetic beta.3 application over a verified stock reference is an offline source simulation, not a fresh full-flash read.

Regression checklist for future changes and new hosts:

1. Keep profile exports and use Studio's normal **Back up and validate → Install firmware** process for **0.1.1-beta.4**. Settings format and Bluetooth identities are unchanged; no factory reset or routine re-pairing is needed.
2. In USB Customize, use a recognizable regular custom-ring pattern and a distinctive button assignment. Save and confirm it remains correct over 2.4 GHz, native Bluetooth Home + X and Home + B, including their profile button.
3. Start Hybrid Home + Y with its different pattern. Plug USB in and unplug repeatedly, then reboot. Check the correct regular/Hybrid palette appears without the old legacy ornament returning. Also check native inputs and short rumble after reconnect.

Beta.4 is now the recommended stable beta. The owner accepts the latest fixes; original firmware bytes, hashes and settings remain unchanged by this status promotion. Earlier beta.3 remains available with its legacy-bank limitation documented.
