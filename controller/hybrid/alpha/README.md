# Studio Hybrid 0.1.0-beta.3 — Linux-tested beta

**Current status (2026-12-02): Windows Bluetooth acceptance withdrawn.** Beta.3 works on the owner’s Manjaro setup. Windows Bluetooth Hybrid has wrong/overlapping gamepad input and keyboard/mouse reconnect failures. Windows USB worked. iPhone gamepad input and reconnect worked in the tested game/browser; keyboard/mouse and rumble remain unqualified. [Investigation and test scope](../../../docs/windows-bluetooth.md).

The application SHA-256 remains `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a`. Studio 0.4.4 corrects the platform labels and compatibility warnings without changing firmware. Historical acceptance claims below describe their original reports and are superseded by this correction. An existing successful Linux installation needs no reflash for this status update.

This is a downstream modification of [ClosetPie107's MIT-licensed community firmware](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware), preserving its notices and attribution. See the [visual introduction and current installation guide](../../../README.md).

## Beta.3: vertical scroll wheel

Requires Studio **0.4.2 or later**. Either stick can use mode 4, vertical wheel output. In a PL-held Quick Layer, set left stick to pointer and right stick to vertical scroll. Up scrolls up, down scrolls down, and X is ignored. Rate is 1–255 wheel steps/s at full tilt (start at 10–12); deadzone remains configurable. Normal restores gamepad sticks when PL is released. Mouse buttons remain available while scrolling.

The existing four-byte mouse report already declared Wheel; its last byte now carries queued vertical motion. GATT descriptors, exposed RAM addresses and identities remain byte-identical to alpha.9/beta.2. No re-pairing is required solely for beta.3. API/export format 6 advertises the new behavior, while journal layout 5 and 128-byte mappings remain unchanged. Existing configurations load without an automatic migration write. Older firmware rejects a saved wheel behavior; keep the full pre-beta.3 backup for downgrade/recovery.

Runtime is 424/448 bytes, confirmed with both host and TC32 layouts. Static offset guards and independent GATT parity checks preserve host-visible fields despite the additional wheel state. Main cave use is 12,204/12,224 bytes and secondary use 768/768. A bounded profile-cycle expression avoids pulling in an unused modulo helper; compact defaults are checked against every original byte. All connection/input modes, Quick Layers, RGB and vibration paths remain.

Tests exercise pointer + wheel together, Y-only behavior, deadzone, both directions, 1/128/255 steps/s, fractional accumulation, simultaneous clicks, bounded reports, failed-notify retry, new subscriptions, release and profile reset. Two independently built images match SHA-256 `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a` (build `e8115fd1de6d8b68`). Protected-region checks and byte-identical stock restoration simulation pass. The C suite passes 261,351 checks with ASan/UBSan. These are offline checks, separate from the owner’s subsequent test reports and Windows failure correction. The catalog records that acceptance without rewriting the original build provenance.


## Historical beta.2: shared hardware tuning

Studio **0.3.8 or later** and firmware **0.1.0-beta.2** reuse the existing USB / receiver onboard tuning for the matching Hybrid Profile 1, 2 or 3. There is no extra tuning record in the Hybrid journal. **Customize and Hybrid Settings both edit these same saved values**:

- left/right stick inner dead zones and outer limits;
- left/right trigger ranges;
- axis inversions, stick/trigger swaps, left-stick/D-pad swap and trigger-rumble option;
- left/right motor strength and trigger vibration ranges.

The matching onboard slot must be enabled; an empty/disabled slot uses stock defaults until you explicitly create/enable and save it. Normal and the held Quick Layer share hardware tuning. Hybrid button/key/mouse assignments and RGB remain independent from regular mappings/RGB. Gyro routing is excluded and native gyro-to-stick settings are not inherited into Hybrid. LT/RT assignments are back under Buttons & keys; Sticks / triggers contains hardware tuning, with optional digital direction assignments accessible there.

Configure over normal direct USB. Load Hybrid settings, select a profile, edit Sticks / triggers or Motion / vibration, review the shared-settings notice and save. The same saved tuning then applies to the matching USB/2.4 GHz profile. Saving in Customize refreshes an unchanged Hybrid tuning draft, and vice versa; a separate unsaved draft is retained. If either saved baseline changed, saving refuses to overwrite it and asks for reload/reconciliation. Hybrid exports include an optional allowlisted shared-tuning section; older mapping-only exports remain accepted. Importing tuning requires the matching onboard profiles to exist first.

A combined save uses two persistent records. Studio checks both baselines before either write, makes a private onboard backup and retains the existing Hybrid backup/readback checks. A disconnect between commits can leave a partial save; Studio reports that explicitly and requires reloading before retrying.

Firmware selects the matching Windows profile **in RAM**, applies the stock tuning routine, disables native button-map/macro flags in the live runtime, and overlays only Hybrid RGB. The saved regular profile selection/maps/macros stay unchanged. Entering configured USB restores the complete saved wired profile even when both paths use bank 3; unplugging reapplies the Hybrid profile. The old Android record remains intact for native/Elite Bluetooth. No receiver, peer, bootloader, calibration or settings region becomes executable code.

The final build uses **12,218 / 12,224** main-cave bytes, **768 / 768** secondary-cave bytes, and **412 / 448** runtime bytes. Space comes from reusing audited stock compare/copy/fill routines, compact equivalent gates and placing constants inside the existing secondary cave. All modes remain. Two independent application images match SHA-256 `c8087f3d87d447ddb916d44b8cd12855b606113cac601a53f9bdde643f70f714` (build `9b79a235a7780193`). Actual GATT descriptors and exposed runtime pointers remain identical to alpha.9. No pairing reset is required solely for beta.2.

**Recommended beta: owner accepted on Linux on 2026-12-01.** The owner reports the tested functions working; the same compiled image is retained. Windows and Apple host qualification remains pending. Host C tests exercise profile selection, exact tuning copies, separate RGB, native mapping/macro suppression, USB restoration and no automatic tuning flash writes. The independently audited stock ABI is pinned by hashes. This does not prove every physical stick/trigger option or motor response. When checking a different controller or setup, test one conspicuous dead zone and reduced motor strength in both modes, all three matching profiles, Quick Layers, USB hot-plug, and the existing native/Elite Bluetooth modes. Keep the full pre-update backup. Do not treat the build as qualified for Windows or Apple hosts yet.


## Historical beta.1: preserved modes and cleanup

**First beta candidate; offline validated, physical acceptance pending at that release.** The owner requested retaining all current modes and dropping gyro routing if it requires sacrificing working features. This build keeps native Home+B, Xbox-compatible Home+X, Hybrid Home+Y, Bluetooth slots, USB/receiver modes, rumble, schema-5 Normal/Quick mappings, RGB profiles and the alpha.9 USB handoff fix. Its Bluetooth attribute values, runtime pointers and report maps are independently compared with alpha.9. No new pairing is required when upgrading from alpha.9; Bluetooth identity/map and journal schema are unchanged.

Safe cleanup shares Studio's existing CCITT CRC implementation with the journal and reuses identical name/zero bytes in the GATT data. This saves **80 bytes**, reducing the main cave to **12,130 / 12,224 bytes**, with **764 / 768** in the secondary cave and **412 / 448** runtime RAM. Bootloader, LED-peer firmware, calibration and native profile sectors remain protected. No flash area or mode was sacrificed. The beta identity uses the high bit of the existing development byte (129 = beta.1); Studio **0.3.7** recognizes it while retaining alpha compatibility.

Studio **0.3.7** presents **Lighting → Buttons & keys → Sticks → Mouse → Triggers → Motion / vibration → Profiles**. Mapping features have a second **Normal / While holding [button]** row. Hold-button setup is next to those held assignments. Lighting remains shared by both layers as previously agreed. Startup profile and the Quick-copy helper are in Profiles. Reload/Import/Export remain beside the editing-profile selector; draft status and Save stay at the bottom. Reconnect review and ring-fill controls remain available. The UI also works with alpha.8/.9 without reflashing.

The tabs do not imply full stock-settings parity. **Independent Hybrid analog stick/trigger limits, motor-strength/trigger-vibration adjustments and gyro routing are not implemented.** Sticks/Triggers currently edit their digital mappings; Mouse edits the existing stick-pointer behavior. Motion / vibration explains the boundary and links to the working motor tests. Customize continues editing the separate stock USB/receiver profile bank.

## Gyro decision and prototype

The isolated [motion prototype](../motion/README.md) implements relative gyro mouse and gyro-to-either-stick math, with clean hold/release/reconnect barriers. It is **not linked into this firmware** and produces no flashable artifact. The core alone measures **366 TC32 bytes** without configuration storage/integration, against **94 main-cave bytes free** after cleanup. The owner chose to keep all modes rather than fit gyro by removing features. Gyro is excluded from beta.1; no claim is made that the controller hardware cannot support it. Bench calibration, physical axes and end-to-end firmware integration remain unqualified.

## Historical beta.1 install and qualification procedure

1. Save/export drafts and reopen Studio to load **0.3.7**. In Firmware use **Reload local builds** and select **0.1.0-beta.1**. The binary changes are cleanup/versioning; updating Studio alone provides the new editor layout.
2. Follow the normal wired-bootloader backup/validation and separate install confirmation. The agent does not flash automatically. Keep a complete backup and exported Hybrid settings.
3. After installation, power-cycle and reconnect. From alpha.9, keep the existing Hybrid pairing. Check gamepad, keyboard/mouse, profile/Quick transitions, battery, independent motor tests/stop, RGB and USB hot-plug/unplug. Check native/Home+X and USB/receiver paths as well. The beta label does not substitute for physical qualification.

Build sources retain the historical `controller/hybrid/alpha` directory for compatibility. The compiled public patch and sanitized provenance are prepared locally; GitHub catalog publication still needs authenticated access. See [validation evidence](../../../docs/testing.md) and [recovery](../../../docs/recovery.md).

## Alpha.9 — USB handoff repair

**Experimental; offline validated, physical hot-plug test pending.** The owner reports that alpha.8's gamepad, keyboard/mouse, rumble and profile lighting work on their setup. They identified a remaining Bluetooth-to-USB handoff issue: the wired bank can reload after USB enumeration but before the stock USB-active flag is set, allowing Hybrid lighting to overwrite the new wired packet. Alpha.9 gates Hybrid using the existing host-configured USB transport check as well as the active flag. It preserves the two-service Elite descriptor, Bluetooth identities/pairings, schema-5 mappings, lighting and Quick Layers. No new hook or flash region is added. It uses the same 12,210 / 12,224-byte main cave, 764 / 768-byte Elite cave and 412 / 448-byte runtime.

Studio **0.3.6** aligns Hybrid Settings with Customize: a full-width editing-profile selector and Reload/Import/Export actions in the top card, followed by Normal, Quick Layer and Lighting tabs. Quick activation/copy controls live inside Quick Layer; startup profile remains clearly labeled separately. The bottom bar contains draft status and Save. Reconnecting normal USB offers **Reconnect and review**: Studio reads firmware and all saved settings, compares them to the draft's baseline, keeps the draft if unchanged, and then opens the normal save review. Changed firmware/settings stop before writing and retain the draft for export/reconciliation. Selecting another active profile alone is allowed. Explicit Reload still asks before discarding edits.

Both Customize and Hybrid lighting offer **Fill both rings**, **Fill left ring**, and **Fill right ring**. Individual LED edits remain available afterward. Fills change the draft only; cancellation leaves it intact and saving still requires review.

To test, save/export drafts and reopen Studio once to load 0.3.6. Use **Firmware → Reload local alpha builds → alpha.9**, then the existing backup/validation and separate installation confirmation. Upgrading from alpha.8 does not require a new Bluetooth pairing because its address and report maps are unchanged. Check Bluetooth Hybrid → hot-plug normal USB without toggling profiles → unplug back to Hybrid, with distinct RGB and button assignments. Test neutral inputs and all three motor tests too. No firmware or saved configuration was written during development.

## Browser View / minus button

The firmware's full raw-input → Hybrid report test verifies Minus/View as HID Button 11 (zero-based 10), Plus/Menu as Button 12 (zero-based 11), and clean releases. Studio and Steam recognize them on the owner's setup. Chromium's Linux `MapperXboxElite2Bluetooth` instead takes View from `input.buttons[16]`; its source also documents media-key differences on some systems. This can explain a missing View button in a browser tester despite correct raw input. The exact tester/browser has not been identified, so this is a compatibility explanation, not a confirmed diagnosis of that website. Alpha.9 preserves the working descriptor and gamepad reports. See [Chromium's mapping source](https://github.com/chromium/chromium/blob/main/device/gamepad/gamepad_standard_mappings_linux.cc#L148).

## Alpha.8 — Elite Hybrid and profile lighting

**Experimental, offline validated; hardware acceptance is pending.** This build changes Bluetooth Home+Y to an Elite-compatible gamepad, retaining native Home+B and community Home+X. Keyboard/mouse use a separate HID service. The first service's descriptor is byte-identical to community Home+X (113 bytes, gamepad Report 1 with a 38-byte body and rumble Report 3 with an eight-byte body); the second service declares only keyboard and mouse (98 bytes). This avoids mixing desktop inputs into the gamepad's report map. The actual Linux/Steam, Windows and Apple driver behavior still needs testing. Bluetooth Xbox HID is not a guarantee that every application will expose the Windows XInput API.

Studio **0.3.5** adds **Hybrid Settings → Lighting**. Each of the three profiles has Dynamic, Hotwheel, Custom LED rings and Off, with its own saved colors and speed. Quick Layers keep that profile's lighting. The LED peer's animation command persists settings to its own flash; no animation commands are issued on Quick Layer press/release. The current animation is read first, and unchanged animations are not written again. Normal profile changes that select a different animation use the existing stock persistent command. Separate Quick Layer colors/animations are intentionally deferred.

## Installing and returning to Bluetooth

1. Save editor drafts and reopen Studio to load 0.3.5. In Firmware, use **Reload local alpha builds**, then select **0.1.0-alpha.8**. This build requires the additional reviewed lighting packet hook.
2. Follow Studio's bootloader backup/validation and separate installation confirmation. Keep the complete pre-install backup and exported Hybrid mappings. No development tool installs this automatically.
3. After successful complete readback, unplug and power-cycle. Remove only the old **8BitDo Hybrid** pairing, start BT with **Home+Y**, hold Pair and pair again. Alpha.8 deliberately uses a distinct Hybrid Bluetooth address; native and Home+X identities remain intact. Hosts must discover the new two-service map rather than reuse the native map.
4. Check neutral inputs, both sticks/triggers, standard buttons, keyboard/mouse assignments, battery reporting, and all three Studio motor tests with automatic stop. Check Steam and games independently. Then configure and save three distinct lighting profiles over normal direct USB; unplug and check physical profile cycling and Quick Layers. USB and receiver behavior should remain intact.

The new schema-5 journal adds three 128-byte lighting records to the existing six mapping records, using the same two journal sectors. Records occupy 1,273 bytes including the 108-byte bond prefix. Old schemas 2/3/4 are read without writing; the first changed save migrates mappings, triggers and bonds into schema 5. Partial multi-profile saves remain possible if disconnected between commits. Older alpha firmware does not understand schema 5; use the complete pre-alpha.8 backup when restoring old settings, rather than assuming an application-only downgrade can read the new journal.

## Default lighting fix and memory use

Static inspection of exact stock v1.10 found that its Default profile path initializes only the first 24 bytes of a 164-byte peripheral settings packet. The remaining gyro and RGB fields can contain stale stack data. Alpha.8 clears these fields whenever the stock profile accessor reports Default (including a disabled/empty slot), preserving the initialized ranges. It then supplies explicit factory teal/pink Dynamic colors: the LED peer's fallback otherwise reuses its saved user palette, which may itself be blue/pink. Factory Hybrid lighting uses the same explicit colors. Saved custom profile colors are retained. Hardware confirmation of the intermittent blue/pink symptom is still pending.

Alpha.8 uses **12,210 / 12,224 bytes** of the main cave, **764 / 768** of the Elite cave, and **412 / 448** reserved runtime bytes. Both independently compiled images match.

The old Android/BT-side record at 0x7b000 remains in place: it is data storage, not executable cave space, and native Bluetooth still loads that bank. Erasing it would not enlarge the audited code region. Space was recovered by compiling the Hybrid sources together, reusing exact stock copy/fill routines and the existing Elite report descriptor, packing byte constants, and removing the private developer Bluetooth tracing service. Studio's normal input and vibration diagnostics remain available. No peer firmware, bootloader, calibration or settings sector is repurposed as code. The image retains the existing 448-byte runtime reservation and stack guards.

## Alpha.7 shared wired profiles

Alpha.7 adds one **USB / 2.4 GHz onboard profile bank** for wired play in either rear-switch position, retaining alpha.6's native Hybrid reports and rumble. The owner confirms unified USB profiles work in both positions; intermittent Default lighting prompted alpha.8's packet fix. Use Studio **0.3.4 or later** because three additional exact stock profile call sites are now validated by the installer. The bank previously used with the switch on 2.4G is the canonical wired bank. No profiles are merged, erased or migrated automatically; the old Android/BT-side record remains in flash.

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

## Legacy developer Bluetooth tracing (alpha.2-.7)

`./scripts/hybrid-bt-diagnostics` samples the private tracing characteristic in older builds only. Alpha.8 removes this developer service to recover code space. Studio's Controller page still provides live input and vibration tests. The legacy script never changes pairings/settings or enables notifications; its counters do not prove host delivery.

## Current direction and lighting request

Alpha.6/.7 remain the native HID baseline with owner-confirmed Steam functionality. The owner subsequently requested the Xbox-compatible direction for other games, so alpha.8 develops the two-service Elite prototype alongside three RGB profiles. Quick Layer RGB overrides were explicitly dropped from this release. Windows XInput availability depends on the host driver/protocol mapping, beyond a product name or VID/PID; see [Microsoft's device interface description](https://learn.microsoft.com/en-us/gaming/gdk/docs/features/common/input/hardware/input-hardware-interfaces?view=gdk-2510). Hardware compatibility remains to be qualified.
