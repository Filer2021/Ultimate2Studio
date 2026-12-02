# Firmware review — 0.1.1-beta.3

Reviewed 2 December 2026. Target: **Ultimate 2 Wireless controller**, stock v1.10 base. This is a downstream modification of [ClosetPie107 and contributors' MIT-licensed project](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware). It is not firmware for the Ultimate 2 Bluetooth model or the receiver.

## Result and release status

**Owner acceptance, 2 December 2026:** after installing **0.1.1-beta.3**, the owner reports all features working on Linux and Windows and confirms the lighting bug has disappeared. It is now the **recommended stable beta**, using the identical reviewed binary. On iPhone and iPad, the owner reports working Xbox-compatible gamepad input only; keyboard/mouse are not recognized. Apple TV is untested and Apple desktop-input work is outside the current scope. These physical owner observations are separate from the original offline build evidence, which remains unchanged below and in the immutable manifests. This is not exhaustive qualification across every host/game/driver.

## Findings fixed

| Finding | Cause and change | Regression evidence |
| --- | --- | --- |
| Hardware lighting selection sometimes survives profile cycling, sometimes returns to a Studio preset | Hybrid replayed a per-profile effect against a cached peer mode which did not track the physical button. The cached equality test sometimes skipped the command. Removed effect replay and its private query/callback path. The stock LED peer owns the persistent global effect; profile cycling updates palettes only. | All four effects, different stored mode hints, repeated profile cycles, busy UART, simulated reboot, USB attach/detach and default palette. No Hybrid theme command or journal write during cycling. |
| Partial/cancelled USB upload can be interpreted as Bluetooth notification metadata at the detach boundary | The upload bitmap and CCCD queue share RAM. The existing transport gate ends when USB disconnects, before BLE reinitializes that RAM. Track upload ownership in a retired lighting-cache byte; fence the subscription worker until detach clears the queue. | A real staged byte-48 upload plus generation bits, cancel, detach-before-BLE-connect. Reverting the ownership gate makes the test fail due to an unexpected journal write. |
| New rumble callback can be lost during a stock motor command | Main code marked a queued update consumed after calling the motor routine, overwriting a newer pending state. Consume it first, make callback-shared bytes volatile, and clear timeout state before the stop command. | Inject a second ATT rumble packet inside both motor application and automatic stop. The newer packet remains queued; subsequent application, timeout and disconnect stop work. Reverting consume order makes the test fail. |

Studio 0.4.6 shows the real global effect in all three Hybrid profile editors while retaining independent profile palettes. Explicit effect changes use the existing stock command with readback confirmation. A failed mode application is reported as a partial save rather than falsely reporting success. Global effect export/import is supported; older profile exports remain usable. Older firmware retains its existing editor behavior.

## Scope inspected

- Generated production mapper, Normal/Quick inheritance, held-button blocking, keyboard rollover/releases, pointer/wheel accumulators and backpressure, native-to-Series packing, HID descriptor lengths and handles, per-service suspension and notification subscription persistence.
- Four-slot boot resolution, mode-dependent MAC identities and bonds, pairing generation invalidation, remembered mode/slot, native report-map RAM ownership, reconnect/disconnect, battery and rumble paths.
- Journal CRC/validation, compare-and-swap writes, header-last ping-pong commits, bounded buffers, per-byte interrupted saves, schema migration, subscription sidecar preservation and read-only protection for old pairing prefixes.
- USB enumeration/detach, unified wired profile-bank gates, settings staging and IRQ/main-loop separation, shared onboard stick/trigger/motor tuning and RGB packet overlays.
- Emitted target ELF/disassembly, stock routine/field ABI, callbacks, exact patch regions, complete protected peer boundary, application extent, runtime/stack reservation, undefined symbols, installer protection and rollback simulation.

## Validation

- Full integration: **2,417,688 simulated checks** under AddressSanitizer and UndefinedBehaviorSanitizer, compiling real generated C. This count includes instrumented fixture checks, not millions of independent hardware scenarios.
- Studio suite: **239 tests**. Includes global lighting version gates, verified command ordering, partial failure handling, editor draft separation and existing flashing/updater protections.
- Retained upstream controller/management and released Hybrid regression suites. Tests for old firmware remain because their public install/rollback paths remain supported. No regression tests were removed to make this release pass.
- Independent target builds and installer/readback/rollback simulations are recorded in the build manifest and release evidence. Simulated flash writes never open a controller.

Main executable cave: **12,094 / 12,224 bytes**, down from alpha.2's 12,216. Secondary cave: **768 / 768**. Descriptor tail: **332 / 336**, data only, immediately after the complete protected peer. Runtime: **424 / 448 bytes**, same offsets and no extra reserved RAM. Supervisor stack: **1,568 bytes**; IRQ stack unchanged; individual compiler frames limited to 600 bytes. These bounds do not constitute a proof of all possible real-time stack/timing behavior.

## Retained limits and regression checklist

Series gamepad reports expose standard Xbox controls; independent paddle/gyro vendor reports remain available in native DInput. Extra physical buttons remain usable for keyboard/mouse, standard gamepad assignments and Quick activation. Gyro mouse, Quick RGB overrides and Hybrid output over USB/receiver remain excluded. Pre-v6 pairing prefixes remain read-only. No receiver firmware change is included.

The following checklist was prepared for final hardware validation. The owner's subsequent successful beta.3 report supports promotion; retain it for future regressions and new hosts. For a new installation, use Studio 0.4.6 with fresh backup/validation, then:

1. In Hybrid, change the lighting mode with the physical button. Cycle all three profiles several times; repeat with each of the four effects, then power-cycle and repeat. Do this without a Studio save between reboots.
2. Through wired Hybrid Settings, save a different global mode and distinct profile colors. Unplug USB, cycle profiles and reboot. The mode remains global; colors follow the selected profile. Repeat using the physical lighting button afterward.
3. Check Windows/Linux gamepad, keyboard, mouse, PL-held pointer/scroll/clicks, reconnect and short rumble with automatic stop and no link loss. Check native X/B, host-slot switching and normal USB/receiver operation.

No review, sanitizer, checksum or simulated power-loss result guarantees that a controller cannot fail. Bootloader, calibration, peer and application-only flash safeguards remain unchanged. Keep private full-flash and profile backups; application rollback does not undo settings changed while testing.
