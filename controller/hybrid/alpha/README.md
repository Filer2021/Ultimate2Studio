# Hybrid 0.1.0-alpha.7 — shared wired profiles

Alpha.7 adds one **USB / 2.4 GHz onboard profile bank** for wired play in either rear-switch position, retaining alpha.6's native Hybrid reports and rumble. It is **offline validated, not yet tested on hardware**. Use Studio **0.3.4 or later** because three additional exact stock profile call sites are now validated by the installer. The bank previously used with the switch on 2.4G is the canonical wired bank. No profiles are merged, erased or migrated automatically; the old Android/BT-side record remains in flash.

The override starts after the USB host configures the device. Connecting USB during a running Bluetooth session reloads the wired bank; disconnecting returns to the physical switch's wireless bank. Power-only charging does not enable the override. Only profile loading/application/cycling use the override; BLE startup, pairing, native/Elite identities, wired B+DInput selection and the physical transport accessor remain intact. Moving the rear switch can still cause the stock reconnect/restart; this release unifies the profiles across that reconnect rather than replacing switch/power handling.

Studio explicitly selects the loaded record's commit bank before sending profile bytes, then checks RAM again and verifies the save readback. This fixes a distinct mismatch in the stock protocol: profile reads can load the Android record at 0x7b000 while the default USB commit target is Windows at 0x7a000. The old RAM-only readback could succeed after writing the wrong persistent bank. A two-bank protocol regression exercises deletion in both directions. Lighting writes now allow the asynchronous LED peer time to report the selected animation, without repeating the write.

Hardware acceptance still needed: wired boot and hot-plug in both switch positions; matching profiles after a reconnect; an explicitly approved edit/delete followed by power-cycle verification; lighting save/readback without warnings; USB DInput, USB rumble, and Bluetooth Hybrid input/rumble after unplugging. No controller was flashed or profile changed during development of this release.

## Alpha.6 baseline

Experimental compiled firmware for the **Xbox-layout Ultimate 2 Wireless, logical PID 0x6012, exact stock v1.10 base**. It replaces community Nintendo **Bluetooth Home + Y** with gamepad + keyboard/mouse. Native Home+B, Xbox-compatible Home+X, normal USB and receiver personalities remain. The receiver, bootloader and peer MCU are not replaced. Hybrid is BLE HID, not native Windows XInput.

After removing the obsolete Hybrid Bluetooth pairing and pairing again, the owner confirmed **alpha.6 gamepad/keyboard input, Steam battery reporting, independent R4 and Steam vibration on Linux**. A short direct HID left-motor pulse and explicit stop also completed without disconnecting; the owner then confirmed all three Studio motor tests work and stop automatically. Native 8BitDo identity is retained; an Xbox identity is unnecessary for these confirmed functions. Windows and Apple Hybrid behavior remain unqualified. Software checks cannot guarantee successful boot or recovery. Preserve a known-good full backup and exported mappings.

## Alpha.6 compatibility repair

Alpha.3–.5 sent an Elite-shaped packet using the native 8BitDo identity. Linux's generic HID decoder could parse its descriptor, but Steam selected the native 8BitDo decoder and interpreted different bytes as buttons/battery. Alpha.6 aligns Report 1 and its descriptor with the 33-byte native body. Report 5 accepts the native four-byte rumble payload. The keyboard has a second constant reserved byte, avoiding SDL's legacy nine-byte controller-packet path. Keyboard/mouse idle reads are independently zeroed, and battery percentage is initialized before discovery and retained in the native gamepad status.

A second fault affected the native/Elite Bluetooth callback: the old TC32 linker removed a function referenced only by a linker-script LONG expression and silently emitted pointer **0x00000001**. Alpha.6 points at a live, rooted callback and independently validates the actual linked address. ATT callbacks queue bounded motor values; the main loop applies them and a one-second watchdog stops stale rumble. Old images remain recognizable for backups but are withdrawn as new installation targets in Studio 0.3.2.

**Required when upgrading from an earlier alpha:** forget/remove only **8BitDo Hybrid** from the host's Bluetooth settings, power off, start with Home+Y, hold Pair and pair again. A simple reconnect can retain the old 202-byte map while receiving the new native reports, causing false presses and incorrect axes. The correct alpha.6 descriptor is **198 bytes** and its gamepad packet is **34 bytes including Report ID 1**. Keep native and Xbox pairings untouched. USB/receiver are unchanged.

Studio 0.3.2 tests Hybrid motors directly through the corrected Bluetooth HID descriptor even without kernel force feedback. Steam uses its own vendor HID path. A browser Gamepad API tester may expose input while offering no vibration; firmware report support alone does not establish a browser haptics path. Native Windows XInput is not claimed.

## Normal and Quick Layer

Each of the three Hybrid profiles has:

- **Normal** assignments used normally.
- One **Quick Layer**, active only while its configured physical button is held.
- A choice to mute the hold button's host output (default) or also send its Normal assignment.

Any of the 22 gameplay buttons can activate a Quick Layer, including PL, PR, L4/R4, face/D-pad/shoulder/trigger/stick-click buttons and Home/Star/plus/minus. Pair and the profile button stay system controls. Home's hardware power/startup functions remain even when its host output is remapped. Trigger hold buttons use the existing half-travel threshold. Quick Layers do not latch or nest.

Unchanged Quick controls **inherit Normal**, so editing Normal updates inherited behavior too. An explicit “Keep original” in Quick means original gamepad output, rather than the Normal remap. Buttons and both whole sticks can be overridden independently. The layer's own hold-button output is controlled by its checkbox, rather than a conflicting assignment inside Quick.

### Combine the owner's two presets

Connect normally by USB, load settings and open **Hybrid Settings → Load Hybrid settings**:

1. Select Profile 1. In **Normal**, set L4 → Keyboard → Escape, R4 → Keyboard → Insert; leave other controls as desired.
2. Enable Quick Layer, choose **Hold PL**, leave “Also send this button's normal output” off.
3. Open **While holding PL**. Set L4 → Mouse → Left click, R4 → Mouse → Right click.
4. In that layer's **Sticks & mouse**, set Left → Always a mouse pointer, choose speed/deadzone, and leave Right inherited. “Always” here means throughout the held Quick Layer.
5. Alternatively use **Use another profile for Quick Layer… → Profile 3** to copy only the differences from the existing preset. This converts its old per-stick hold behavior into mouse behavior for the whole Quick Layer. Review the draft.
6. **Save to controller…**, review, then reconnect Bluetooth with Home + Y to test. Release PL to return to Normal. The physical profile button cycles Profiles 1–3; each has its own Quick configuration.

The GUI never saves simply because you change tabs, select a control or copy another profile. An explicit save stores a private before-change JSON backup, validates current firmware/settings, writes changed banks and verifies readback. Save operations are separate per bank/trigger; an interrupted multi-part save may be partial. Reload before continuing after an error; lost commit replies are not automatically retried.

## Mapping and transport limits

Each layer can map **30 inputs**: the 22 buttons and eight stick directions. Each can keep original gamepad behavior, map to another gamepad control, send a keyboard key with modifiers, send one of five mouse buttons, or be disabled. Keyboard/mouse outputs suppress that source's gamepad contribution. Keyboard supports six ordinary keys plus modifiers, with HID rollover reporting when exceeded. Key names follow the host layout.

Original sticks/triggers stay analog. Reassigned stick directions/triggers use digital half-travel thresholds; remapping a stick direction suppresses its original axis. Whole sticks can act as gamepad or mouse at **20–5,100 relative counts/s**, with configurable deadzone. These are HID counts, not screen pixels; host pointer acceleration/settings apply. Small tilts move more slowly. Existing Normal-layer per-stick hold settings from alpha.4 remain editable for compatibility; prefer the whole Quick Layer for combined button-and-mouse behavior. Gyro-to-mouse, USB Hybrid and receiver Hybrid are excluded.

Profile selection is RAM-only; **Start with** chooses the profile on connection. Power/pairing/profile hardware functions remain. Stock long-press Turbo/Star behavior has not been reimplemented. Star's original auxiliary HID output may be ignored by some gamepad drivers; it can be remapped.

## Install and test deliberately

Use Studio **0.3.1 or newer**. Alpha.6 is currently available in **Firmware → Developer builds · local → Reload local alpha builds** on the development machine. Its reviewed patch/provenance are prepared in the repository; publication to the GitHub catalog is pending authenticated GitHub access. Enter the wired LB+RB bootloader, back up/validate, then review the separate install confirmation. No compiler/local build folder is needed. Refreshing the catalog never installs anything. Reopen once for changed app code; firmware-list updates need only Refresh.

After installation, unplug/power-cycle and test normal USB first, including settings reads and retained lighting. Then test receiver/native/Elite behavior and Hybrid Home+Y Bluetooth. Pair **8BitDo Hybrid** on Linux. Alpha.3/.4/.5 share the native 2dc8:6012 HID identity and report map, so this update does not intentionally change pairing identity. Alpha.1/.2 pairings may need forgetting/re-pairing to clear the old Linux console cache; leave unrelated slots alone. Direction slots recall their saved protocols; direction+Y+Home assigns Hybrid to that slot.

Further alpha.6 acceptance should check profile-button/lights, all 22 possible hold choices as needed, hold/release with keyboard/mouse outputs, simultaneous buttons, trigger reporting, reconnect while held, movement speed and retained pairings/settings. All-up barriers clear keyboard/mouse outputs when changing layers/profiles. Already-held controls are quarantined until released, so releasing PL while L4 is still held will not unexpectedly type Escape; release/repress L4 first. Mouse motion is cleared on transitions. Static tests cannot establish real radio timing or stack margins.

Keep [recovery instructions](../../../docs/recovery.md), the private full backup and exported mappings. Installing the older alpha.3/.4 application does not downgrade the journal: older readers cannot interpret the new schema-4 extension. They may fall back to old/default pairings/mappings. Export JSON first; returning to alpha.5 can import it. Stock/community readers accept the compatible prefix, but subsequent journal writes by old firmware can discard Hybrid data. Application restoration does not restore journal data outside the application.

## Format, memory and safeguards

Schema 4 adds three 128-byte Quick banks and three hold-selector bytes. The extension is 781 bytes; journal record is **889 bytes**, including the existing 108-byte bond prefix. Existing schema 2/3 records are read without a flash write. Quick defaults to inherited controls with no activation. Explicit changed-settings saves migrate to schema 4 while preserving bonds and MAC generations.

Only existing journal sectors **0x2b000/0x2c000** are used. The codec streams bounded chunks rather than placing the entire record on the stack. Each write is at most 128 bytes, stays within a flash page and restores stock protection. The extension/CRC is written first, the header last; the previous valid sector remains selected if the new record is incomplete. Host tests simulate every new-record write cut point, shared bond/mode saves and generation wrap. They do not prove physical power-loss recovery.

The main code region uses **12,176 / 12,224 bytes**; the Elite region uses **704 / 768**. Runtime uses **444 / 448 bytes** reserved at `0x847da0`; IRQ stack is unchanged. The reviewed supervisor-stack reservation remains 1,568 aligned bytes above stock BSS. Compilation rejects individual frames over 600 bytes. USB IRQ handlers only queue bounded requests; main-loop code handles validation/flash operations. Nested stock calls still require physical stack/timing acceptance.

Builds require the immutable community revision and exact stock image; original hook bytes, allowed sections, size limits, checksums, peer preservation, resolved symbols and queued-only USB IRQ behavior are independently checked. Studio retains its two full reads, device-bound fresh backup/preflight, header-sector-last application programming, per-sector verification and whole-flash readback. Nothing in this build disables those checks.

## Reproduce offline

```sh
./scripts/test-controller
.venv/bin/python -m pytest -q tests
TC32_BIN="$HOME/.local/opt/ultimate2-tc32/bin" \
  .venv/bin/python controller/hybrid/alpha/build.py \
  --base /absolute/path/to/private/stock.bin \
  --reference-flash /absolute/path/to/private/stock-full-flash.bin \
  --output "$HOME/.local/share/ultimate2-studio/builds/hybrid-0.1.0-alpha.6"
```

Use a new directory outside Git. The optional full reference must be an exact stock dump. `--test-only` needs neither stock bytes nor TC32. The builder never opens hardware. It runs mapper/GATT/USB/journal code under AddressSanitizer/UndefinedBehaviorSanitizer, compiles TC32, independently reconstructs the app, and optionally simulates installation plus byte-identical stock restoration. Compare independent rebuild hashes before a first trial. Derived images, ELF/disassembly and private backups stay outside Git. Published patch/provenance files contain no device data.

## Read-only Bluetooth diagnostics

`./scripts/hybrid-bt-diagnostics` samples the private diagnostic characteristic through BlueZ without administrator access. It needs `busctl` and `bluetoothctl`; it does not change pairing/settings or enable notifications. No bonds/keyboard contents are printed. The 32-byte record contains loop/capture/notification counts, physical button mask, timer, then link/encryption/connection/control/protocol/subscription/result/capture-length bytes. Notification success means queued, not host delivery. The diagnostic service is `7b7fd001-baf5-4ef1-9172-574c55325354`, characteristic `7b7fd002-baf5-4ef1-9172-574c55325354`, handle `0x2d`. Existing handles/report map are unchanged.

## Current direction and lighting request

Continue the native alpha.6 design now that Steam battery, extra controls, keyboard and rumble are confirmed. A private two-service Elite experiment is archived and is not offered for installation. RGB is a separate pending extension: each of three profiles should own Dynamic, Hotwheel, Custom-ring and Off settings; each Quick Layer should inherit Normal lighting by default or use its own explicit override, then restore Normal on release. These lighting controls are not implemented in alpha.6.
