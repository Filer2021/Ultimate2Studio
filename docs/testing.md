# Test plan and validation record

## Current: 0.1.1-beta.4 fully working, recommended beta — 2026-12-03

The owner confirms everything seems to be working perfectly with the latest setup and explicitly requests promotion of Beta 4 to fully working and recommended. This follows the earlier Linux/Windows Hybrid feature acceptance, the Beta 4 regular-profile bank fix, and Studio 0.4.7 lighting-confirmation work. No new separate per-host diagnostic captures were supplied at promotion. [Release/profile details](native-profile-bank-fix.md).

The identical firmware image `6cccaed3c3d1f4c0b768c19a8d163f0c8a90188a4c83e0145bb9664a2cc2bb51`, build `719c59bc249ad729`, is promoted through metadata only. Original offline manifests remain unchanged. The iPhone/iPad gamepad component matches the intended mobile scope; keyboard/mouse there is a platform note, not a release warning. Apple TV is not separately tested. The current catalog has no compatibility-warning note for Beta 4, so existing Studio versions remove the broad warning badge on refresh, with no app replacement or firmware reflash.

## Studio 0.4.7 lighting confirmation — 2026-12-03

The owner's connected controller reports **0.1.1-beta.4**, build `719c59bc249ad729`. They report the palette correction appears to work, then an intermittent animation-confirmation warning despite successful saves after Bluetooth XInput → USB. A read-only series of twelve theme queries returned Custom eleven times and one timeout, without changing the mode. The stock UART routine has one shared retry/callback descriptor; immediate subsequent commands replace it. This supports pacing confirmation rather than treating the USB ACK as completed LED application.

The revised app skips a mode write when a read confirms it is already selected, allows an asynchronous settling interval, and uses paced read-only confirmation for three seconds. It never repeats profile commits or mode writes automatically. Tests cover delayed reads beyond the old deadline, lost ACK with confirmed actual state, real transport errors, persistent failures and a successful profile save with an unconfirmed effect. **244 application tests pass.**

On the real connected controller, checking the existing Custom mode sent zero SET_THEME commands. A bounded Hotwheel → Custom round trip sent exactly two mode writes, confirmed the requested states and restored Custom. Regular and Hybrid records matched before/after; private snapshots and timing evidence remain local. Firmware was not changed. This test does not establish every freshly reconnected Bluetooth-to-USB timing case.

## Historical: 0.1.1-beta.3 stable-beta promotion — 2026-12-02

After testing the exact reviewed beta.3 image, the owner reports all features working on Linux (Manjaro) and Windows 11 and confirms the lighting bug is resolved. iPhone and iPad recognize Hybrid as an Xbox-compatible gamepad only, without keyboard/mouse. Apple TV is untested; Apple desktop-input work is outside the current scope. [Review, limits and regression checklist](firmware-review-0.1.1-beta.3.md).

The catalog promotes the identical image `106622b3bd30fb7dbb9255609dcd1cbec243bdf8b8e4c1ba6ec2f7b62d00814d`, build `711765b48d66f9b4`. Physical owner acceptance is separate from the unchanged offline manifests: 239 Studio tests, 2,417,688 simulated checks, independent identical builds and successful release CI. Refreshing the catalog updates the recommendation without replacing the app or reflashing existing beta.3 controllers. Older reports below concern their named historical builds, especially **0.1.0-beta.3**, and do not revoke this newer acceptance.

## Community Windows baseline accepted — 2026-12-02

The owner’s two new reports separate the supported community Xbox Series personality from native DInput. Series has a connected XInput slot 0 and 50 recorded state changes; trigger ranges reach 0–255 and sticks move and return near center. The owner confirms correct input, reconnect after a power cycle without re-pairing, and vibration. Native `2dc8:6012` exposes 34-byte input / 5-byte output with no XInput, as expected; the owner describes a single D-pad channel, consistent with a POV hat if its direction values differ. The collector does not capture native input, so D-pad values and native reconnect/rumble are not established by these files.

The installed comparison is unmodified community revision `80fa983b7acfe44ee83dfb2a1b2adf657053edf9`, Switch 2 build / Xbox `series`, image `ac513105e8a1fb4ece8ffc807674572cbfda757a0ca07d1c7ef41dcd838c71f5`. Repeated-read full backup and configuration exports preceded the authorized installation. All 12 programmed sectors and final full-chip readback passed, with every byte outside the application unchanged. Normal USB configuration reads passed afterwards. Private captures, mappings, flash dumps and pairing data remain outside Git.

The standalone Windows collector now includes Series/modern Xbox IDs in its inventory and produces unique labeled/timestamped default filenames. Its parser, C# compilation and pure managed identity filtering are checked on Linux, without invoking Windows DLLs. The originally supplied Windows captures validate the earlier collector’s Windows calls; the updated enumeration branch itself still needs Windows execution. This change does not update Studio or qualify Hybrid beta.3 for Windows. [Detailed evidence and remaining work](windows-bluetooth.md).

## Online metadata and Windows investigation — 2026-12-02

The supplied private Windows diagnostic JSON was parsed with its UTF-8 BOM handled. It shows Windows 11 build 26300 / Realtek Bluetooth 5, generic HID with 39-byte input and 9-byte output, all four XInput slots returning 1167, and no collector errors. The owner independently confirms bad input in `joy.cpl` as well as the browser and no reports after reconnect. The private JSON is not published. This report does not capture raw HID or Bluetooth subscription traffic.

**221 application tests pass.** Catalog status revision 3 adds that information without changing Studio VERSION, firmware artifacts or offline provenance. Regression checks cover a metadata-only refresh reusing the exact cached patch (only the catalog fetched), and replacing compatibility notes in an already open Firmware page without app/firmware installation.

The new pinned upstream Elite-modern Windows path was reviewed as a potential downstream port. The [isolated probe](../controller/hybrid/windows/README.md) was compiled twice: main cave 12,436/12,224 bytes, rejected by the original guard, no install artifact retained. No controller was opened or flashed. The probe does not implement subscription persistence or prove Windows input/rumble behavior. Maintained firmware sources, masks, descriptors and existing build remain unchanged.

## Studio 0.4.4 compatibility correction

**219 application tests pass.** Status revisions allow newer cached or bundled metadata to withdraw an older acceptance claim. Tests cover both directions, equal revisions preferring refreshed metadata, full hardware-acceptance revocation, legacy promotion fallback, invalid status fields and visible in-app limitations without starting a firmware install. The Windows diagnostic script parses with the official PowerShell parser and its C# definitions compile on Linux; Windows API calls were not executed here. The script neither captures desktop input nor sends controller output. Firmware source, patch and image bytes are unchanged.

## Compatibility correction — 2026-12-02

Subsequent owner testing withdraws the previous Windows acceptance. Hybrid beta.3 works on their Manjaro setup. On Windows Bluetooth it exposes wrong/overlapping gamepad controls and keyboard/mouse stop after a power cycle; Windows USB worked. iPhone gamepad input and reconnect worked in the tested game/browser; no JellyCar Worlds vibration was observed and keyboard/mouse were not established. See [the investigation record](windows-bluetooth.md). Earlier entries below are historical evidence, superseded by this report for current compatibility. Firmware bytes/provenance are unchanged.

## Studio 0.4.3 / Hybrid beta.3 stable-beta promotion

On **2026-12-01**, the owner reported that their testing on **Linux and Windows** showed everything working as intended. Beta.3 is therefore promoted to the recommended stable beta. This is owner-reported physical acceptance, separate from the automated checks below; no exhaustive per-host/game or Apple qualification is implied. The compiled image, patch and source hashes are unchanged. Application SHA-256 remains `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a`. Original offline provenance is retained; the catalog records acceptance separately.

The complete application suite passes **208 tests**. Catalog/hash/layout validation passes for every published patch; README local links and SVG XML are checked. Firmware artifacts match the previous release byte for byte. The existing C core checks exercised by the application tests still pass **261,351 checks** with runtime RAM at 424/448 bytes.

Studio 0.4.3 shows both tested platforms and retains this promotion when a cached catalog has older testing metadata. Documentation screenshots render the actual application with isolated demonstration data and hardware/network polling disabled. Diagrams are original SVGs. Their settings are illustrations, not reads from a private controller. No firmware, saved profile or Bluetooth pairing was changed while producing this release.

## Historical Studio 0.4.2 / Hybrid beta.3 preview

**207 application tests** pass. New checks cover a tested Hybrid default selection that does not prefer a newer untested preview, retained stock selection, stale cached metadata, independent pointer/scroll speed units, Quick Layer round-tripping, old-firmware gating, and saving/exporting/importing wheel mappings through the real C protocol. The startup regression is covered by opening every page from a complete release bundle without Git history or hardware access.

The C suite passes **261,351 checks** under ASan/UBSan. Wheel tests cover simultaneous pointer/scroll, X ignored, deadzone, both signs and fractional rates, clicks, retry without motion loss, cancellation at layer/profile boundaries and cleared stale motion when subscribing. Every compacted default byte is compared with the original expression. Actual TC32 RAM is 424/448 and host-visible GATT offsets are compile-time guarded. Independent images match `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a`; main cave is 12,204/12,224, secondary 768/768. Existing descriptor parity, stack, protected flash and stock-restore simulation checks pass.

Beta.3 is unflashed and hardware untested. Beta.2 stays recommended based on the owner's Linux acceptance. The app default selects that tested build; firmware programming still needs backup, validation and explicit confirmation. The user's 0.4.0 startup failure was restored with a reversible catalog hotfix; the corrected public 0.4.1 bundle was subsequently installed without closing their running window or writing the controller.


## Studio 0.4.0 release and app updates

Hybrid beta.2 is promoted to recommended beta following the owner's successful Linux report on 2026-12-01. Its compiled image/hash remains unchanged; the owner acceptance is recorded separately from the original offline provenance. No Windows/Apple qualification is implied.

The application suite passes **199 tests**, including update metadata/origin/size/hash checks, unsafe archive rejection, setup/smoke/authentication/activation failures, retained current/previous pointers and launcher, concurrency lock, private-data preservation, rollback, UI update availability and unsaved-draft blocking. Firmware sorting now places beta.2 above earlier alphas even when their alpha suffix is larger. The complete controller host test script also passes; Hybrid remains at 260,017 sanitizer checks.

Two independent complete release bundles have identical SHA-256. An isolated per-user installation test used the real archive, setup script, virtual environments, imports and system-package/rule read-only checks: first install, second installation/activation and rollback all succeeded, while a private backup sentinel stayed unchanged. No system package, udev rule, real launcher or controller setting was changed by that isolated test. A 980x720 offscreen Settings render was inspected. Actual mouse-click desktop restart behavior and other Arch-derived installations remain separate acceptance checks.


## Studio 0.3.8 / Hybrid beta.2

The application suite passes **161 tests**. New coverage verifies allowlisted tuning exports/imports, preserved native bindings/RGB/gyro and unrelated fields, both stale baselines rejected before either write, a private onboard backup, explicit partial-commit reporting, Hybrid-only saves without native writes, feature-first hardware cards and shared notices in both tabs. Installer tests verify setup -> current system device rule -> user launcher, with no privileged step after failed setup. Motor tests verify denied raw-open fallback and that an output failure never starts a second backend.

The actual firmware host suite passes **260,017 checks** under ASan/UBSan. Shared-tuning tests model the audited stock ABI and exercise the real adapter and UART hook for all three profiles, exact range/option/gain bytes, native map/macro suppression in RAM, excluded gyro, unchanged persistent records and matching-bank USB handoff. Tests do not simulate the physical LED/analog peer or prove physical tuning responses.

Two independent builds match application SHA-256 `c8087f3d87d447ddb916d44b8cd12855b606113cac601a53f9bdde643f70f714`; main cave is 12,218/12,224 bytes, secondary 768/768, runtime 412/448. Validation pins the stock Windows-read, byte-compare and motor-gain ABI bodies; retains GATT parity, callback linkage, IRQ queuing, stack limits and protected-region checks; and simulates a byte-identical restoration to stock. Offscreen 980x720 screenshots of the shared tuning cards were inspected, with no horizontal scrolling on those pages. Physical desktop appearance and firmware acceptance remain pending.

The owner installed the updated udev rule and reconnected Hybrid. Read-only inspection confirmed the resulting gamepad hidraw node was writable by the normal user. No motor pulse, firmware flash or saved-profile change was performed by the agent for this release. The rule now covers the Bluetooth 045e:0b05 identity; the new Arch/CachyOS installer deploys it automatically on installation/update. Ordinary Hybrid HID operation remains firmware-side and does not require Studio.


## Studio 0.3.7 / Hybrid beta.1

The owner reports alpha.9 working as expected and requests feature-first navigation plus optional gyro with no sacrificed modes. UI tests cover feature order, scoped button/stick/trigger lists, retained Normal/held drafts, dynamic hold labels, shared lighting, global profile startup and old schema compatibility. Default-window screenshots are inspected offscreen; owner visual acceptance is still needed.

The firmware keeps schema 5 and all modes. Shared CRC/name/idle optimizations reduce the main cave by 80 bytes (12,130 / 12,224); secondary use remains 764 / 768 and runtime 412 / 448. Actual GATT values, runtime addresses and descriptors are compared against reconstructed alpha.9, independently of placement changes. A tampered exposed value must fail that comparison. Existing checks retain exact stock reconstruction, protected peer/calibration areas, callback/USB gates, journal interruptions and stock restoration. The application suite passes **145 tests** and the C suite **259,358 checks** under ASan/UBSan. Two independent beta.1 images match SHA-256 `a8d44bac3b82824b85119cc682f514e9551dd9143a9a6b05f5f5edac6cc8ee51`; firmware hardware testing is pending.

The isolated gyro prototype passes **38,543 checks** and compiles to 366 TC32 bytes without helper dependencies. It is excluded from the offered firmware. Tests verify its runner emits no firmware manifest/patch and marks the result non-flashable. No gyro behavior is claimed on hardware. Motion/range/motor configuration parity remains unimplemented and the UI says so.

## Studio 0.3.6 / Hybrid alpha.9

Owner evidence: alpha.8 operates successfully on their setup, including Steam/Studio plus and minus, with a browser tester missing minus. They reported disabled Save after connection-mode changes and a stale wired profile after Hybrid-to-USB hot-plug. These are the triggers for the changes below; alpha.9 physical acceptance remains pending.

GUI tests verify reconnect with unchanged settings retains simultaneous mapping/RGB drafts, ignores a changed live profile, reaches normal review, and rejects a changed saved baseline before review/write. File actions are in the profile card, the footer contains only Save, and Quick controls stay inside Quick Layer. LED fills cover both rings, either ring, subsequent individual edits, cancellation, exact raw RGB bytes, preserved unrelated stock settings, and draft/save availability. The app's default 980x720 layout was rendered and inspected offscreen; owner desktop appearance remains to be checked.

C tests exercise the configured-USB / not-yet-active boundary and verify no Hybrid RGB overlay reaches the wired packet, while unplugging restores Hybrid eligibility. Raw minus/plus presses and releases are checked through the actual mapper and Elite packer. Existing native/Elite rumble, watchdog, journal interruption and protected-region checks remain. The final application suite passes **139 tests**, and the firmware passes **259,356 C checks** under ASan/UBSan; independent images match SHA-256 `c1c3f9fedcc4ebafc61c474ccf7ba006f639f2aec1d4e5d29756ad19cbe68659`. No hardware flash, pairing reset, profile write or motor actuation was performed by the agent.

## Studio 0.3.5 / Hybrid alpha.8

The owner confirms alpha.7's unified USB profiles work with either rear-switch position. They report intermittent stale blue/pink colors on Default. Alpha.8 has not been installed by the agent; its physical input, RGB, Steam, Windows and Apple behavior remain pending.

The actual Hybrid C tests cover every interruption byte during the first schema-4 lighting migration, retain all six mapping records and triggers, check unchanged source-sector bytes, verify Default's initialized 24-byte prefix, cleared gyro/unused fields and explicit factory Dynamic palette (also for untouched Hybrid lighting), and ensure Quick Layer presses issue no animation writes. They also exercise ordered RGB/theme delivery while the stock UART retry descriptor is busy. Elite and native motor decoding, queued application and watchdog stop remain exercised. Native alpha.6/.7 direct-rumble support stays covered with its saved 198-byte descriptor fixture.

Python tests save/read/export/import three lighting records through the real C management handlers; compare the Python and C RGB validators; preserve unrelated mappings; reject stale snapshots; and verify Elite Report 3 plus explicit stop for left, right and both motors, including short-write failures. GUI tests verify four lighting modes, two LED rings, separate per-profile drafts, and no artificial dirty state when viewing factory colors. These are software checks, not hardware acceptance.

Independent image validation binds the new adapter to the exact stock command-16/164-byte call, checks the lighting acknowledgment callback's Thumb bit, retains rumble-pointer and protected-peer validation, and simulates a full stock restoration. The two independent final builds produced application SHA-256 `e1e33b1150cc9e23642b9b524fd7dd423a604f24764bf4bd1886fe2acf511228`. The host C suite passed **259,063 checks** with ASan/UBSan; the Python suite passed **136 tests**. The RGB UI was also rendered offscreen; actual desktop scaling and the controller's colors still need owner confirmation.

## Studio 0.3.4 / Hybrid alpha.7 USB profiles

The simulated two-bank stock device has independent Android and Windows records and one shared RAM buffer. Its default commit destination is Windows even when Android was read. Tests delete a profile from either bank through the real Studio packet client, then check both persistent records, including the untouched other bank. Separate checks reject a missing bank acknowledgment and imported mode changes before any profile bytes or commit are sent. Lighting confirmation tests cover delayed peer responses with one write only.

The actual Hybrid C transport tests cover wireless, charging-only, host-configured USB, repeated polls and unplugging for both switch positions. The firmware normalizes only the profile load/apply/cycle gates, not the physical transport accessor. Independent ELF validation checks all three emitted gate targets, keeps the original accessor byte-identical, and retains the rumble callback check. Sector simulation must preserve all non-application flash and reproduce the private stock dump after restoration. These are offline checks, not physical acceptance.

Pending on hardware: save-bank command acknowledgment; matching wired profiles with either switch position after power cycling; an owner-approved profile edit/delete and persistent reload; lighting confirmation; wired DInput and rumble; return to Bluetooth Hybrid input/keyboard/rumble after USB unplug. Switching the rear selector can still reconnect/restart the stock device. No profile or firmware writes were performed during development of this release.

## Host tests

From the Studio checkout, run the following. The upstream GUI tests require a display. Studio's GUI regression tests use Qt's offscreen platform.

```sh
.venv/bin/python -m pip install pytest==9.0.2
.venv/bin/python -m pytest -q tests
.venv/bin/python -m pytest -q backend/upstream/tests
./scripts/test-controller
./scripts/test-hybrid
```

The Studio overlay tests require Python 3.12 or later and a host compiler with AddressSanitizer/UndefinedBehaviorSanitizer. They run the real community persistence journal for both BLE variants and exercise USB reply routing, strict lengths, CRC errors, stale modes, unchanged writes, nonzero bond/MAC data retention and interrupted saves. Protocol tests also cover the Python HID channel, capability gates, firmware changes and failed-write handling. These checks do not establish physical USB timing or power-cycle persistence.

The Studio tests use synthetic firmware bytes and an emulated stock configuration channel. They cover real upstream preflight logic, both directions of a simulated flash, disk verification, rejection of stale and unapproved plans, target and identity checks, stock profile read/edit/save, and Qt confirmation cancellation. The upstream tests cover the existing stock codec, backend and original graphical editor. Firmware host tests exercise Switch 1, Switch 2, Elite BLE and CSA #2 against the pinned C sources. These tests do not establish successful installation or recovery on hardware.

## Physical checks on the development unit

On 2026-11-29, the normal wired controller enumerated as 2dc8:310b and reported logical PID 0x6012 and firmware v1.10. Its separate 2dc8:6013 receiver reported v1.06. Studio preferred the wired controller with both connected. Two reads returned identical 1,592-byte profile records. The controller reported Windows/XInput configuration mode, profile 1 and dynamic lighting. Opening and rendering the native profile editor produced zero pending changes. The Linux joystick monitor received initialization events for 19 button/axis channels. Actual motion, individual extra buttons and vibration require hands-on testing.

## Bench acceptance

| Check | Evidence required |
| --- | --- |
| First backup | Identify the bootloader on USB, verify logical PID, bootloader and stock app hashes, match two hardware reads, verify archived files and permissions. |
| First installation preflight | Select the pinned community variant, run upstream dry run on the actual controller and review target hash, changed sectors and stock recovery image. |
| First installation | Obtain explicit approval. Complete sector checks and full-chip readback. Power-cycle, enumerate normally and test inputs. |
| Profile writes | With owner approval, change a reversible stock setting, verify readback and on-device effect, power-cycle and restore the original setting. |
| Recovery | With separate approval, preflight and restore stock, compare hashes and repeat normal input tests. |
| Compatibility | Exercise wired and receiver XInput/DInput, all four extra buttons, motion, rumble, BLE slots and target host pairing. Record firmware, connection and input mode for each observation. |

Interruption and corrupt-backup cases use test doubles. A deliberate power interruption on the owner's controller is outside this acceptance plan.

### Wired bootloader session on 2026-11-29

The owner entered boot mode with LB + RB and USB. The unit enumerated as 2dc8:3208 and identified as logical 0x6012. Two complete physical reads matched. Studio verified the bootloader fingerprint, idle update metadata, erased tail, stock application hash, 524,288-byte flash backup and 145,408-byte application backup. The disk archive verified again after both preflights.

The original upstream Switch 2 BLE dry run proposed 12 sectors, with the header sector last. Its target SHA-256 was `eb260208092ec74d1b4da73d1503378f75470f82dc6369c8e32de034d041e127`. The stock restoration dry run proposed zero changes because the controller already contained exact stock v1.10. Both community variants also reconstructed their pinned hashes in memory from this unit's stock backup. No physical flash or configuration writes were performed. A private validation receipt is stored with the full backup.

### Wireless XInput and Studio 0.1.1

With the controller cable removed, the 2.4 GHz receiver changed from USB 2dc8:6013 to 2dc8:310b. The configuration query returned receiver v1.06 and logical 0x6013. The downstream query returned controller v1.10 and battery status. Studio opened profile 1 and read the 1,592-byte configuration over the receiver. On the associated gamepad event node, a physical LB press and release, left trigger travel and left-stick movement were observed. Qt tests exercise those event types, reconnect cleanup and local-only mapping edits. Individual paddle and DInput behavior still need separate physical checks.

### DInput buttons and LED editor in Studio 0.1.2

The owner pressed L4, R4, PL and PR in that order over the Wireless receiver in DInput. The observed press and release pairs were Linux key codes 704 (Trigger Happy 1), 705 (Trigger Happy 2), 309 (Z) and 306 (C). Studio maps those codes to the physical button shapes only for the Ultimate 2 Wireless DInput identity. The receiver exposed USB 2dc8:6012 with gamepad and rumble reports and no stock vendor configuration reports. Configuration unavailability is explained in the UI.

The custom LED editor renders two rings of twelve focusable squares. A native color-picker regression check changes one LED in the draft and verifies the other fields and original record stay intact. Dynamic and Hotwheel colors include visible swatches. Physical LED output still requires an approved save and on-device inspection.

### First physical community installation through Studio

On 2026-11-29, the owner completed Studio's graphical backup, validation, confirmation and installation workflow for the unmodified Switch 2 BLE community build at revision `981188b7044a1e8a1315e0fee195683ee29588ee`.

A fresh archive `20261129T195710Z-jxf2uqc5` contains matching independent pre-install flash reads, exact stock v1.10 restoration input and the passing 12-sector upstream dry run. Studio completed programming and its whole-flash verification. A separate subsequent 512 KiB read matched the expected community application plus every protected byte from the backup. The installed application SHA-256 is `eb260208092ec74d1b4da73d1503378f75470f82dc6369c8e32de034d041e127`. The private archive includes an installation verification receipt.

| Post-install check | Result |
| --- | --- |
| Wireless XInput | Studio detected the controller and receiver, and read the full configuration twice identically |
| Standard input | Owner confirmed the diagram. Capture included ten button press/release pairs, full stick travel and all D-pad directions |
| Analog triggers | Both reached 0–255 and returned to zero |
| Vibration | Linux accepted separate strong/weak motor tests. Owner felt both pulses |
| Wireless DInput | Owner confirmed all four extra buttons and mode persistence after Home-only power-on. All four independent press/release codes were captured |
| Existing configuration | Saved colors were retained. An accidental PL → L4 assignment was identified, then corrected by the owner through Studio in XInput |
| Wired XInput | Logical PID 0x6012 and v1.10 detected. Owner confirmed profile reads and saved lighting |
| Bluetooth | Owner confirmed iPhone input in a controller-testing website, a second Bluetooth slot connected to the PC, and returning to 2.4 GHz preserved the previous input mode |
| Stock restoration | Read-only restoration preflight passed before installation. A physical restoration write remains untested |
| Other platforms and modes | Switch 2 hardware, remaining BLE slot combinations, Apple TV, long-duration operation and wired DInput/motion remain unverified |

Studio originally replaced its successful-installation status line with bootloader detection text on the next poll. Version 0.1.6 adds a persistent last-successful-installation card and a dedicated completion dialog. The bootloader remains enumerated until the controller is unplugged and power-cycled.


### Firmware sources and diagnostics in Studio 0.1.7

Two independent application reads through the normal wired USB configuration interface identified the installed community Switch 2 BLE image with SHA-256 `eb260208092ec74d1b4da73d1503378f75470f82dc6369c8e32de034d041e127`. This works with the controller running its application. The receiver's reported v1.10 value alone cannot distinguish patched and stock applications.

The vendor's live controller catalog returned stable v1.10 and v1.09. The official v1.10 file was downloaded over HTTPS and its size, stock header, full-file SHA-256 and embedded application match the existing pinned stock baseline. This validates download preparation and the shared stock-restoration target. It does not establish a new physical official-update test or support for v1.09.


### DInput rumble transport in Studio 0.1.8

The Wireless receiver in DInput exposes a five-byte output report (report ID 0x05 and four payload bytes) while Linux exposes no EV_FF capability for its gamepad node. Studio now identifies that output on the same physical USB device and sends brief rumble and zero-strength stop reports directly through hidraw. Ordinary XInput tests continue to use Linux force feedback. The report framing follows the upstream community descriptor and SDL's 8BitDo HID driver. Tests cover interface matching, each motor, partial writes and stop/close cleanup. The owner then confirmed that Left motor, Right motor and Both motors all vibrated correctly in 2.4 GHz DInput and stopped automatically.

### Historical Studio firmware development build, 2026-11-30

Studio 0.1.9 passes 63 Qt/backend/firmware-manager tests. `scripts/test-controller` passes the original community tests and the new management/persistence/USB-adapter tests for both BLE variants, with sanitizers on the overlay tests. Styled Firmware and Connectivity views were rendered and inspected offscreen. These checks did not operate hardware.

The pinned stock descriptors confirm 64-byte XInput vendor endpoints 0x83/0x06 and wired DInput endpoints 0x84/0x05. Disassembly identifies the distinct vendor IRQ call at 0x13b52 and the existing gamepad OUT call at 0x13b0e. The builder verifies the original new call-site instruction and all section limits. Switch 2 uses 12,020/12,224 cave bytes and Switch 1 uses 8,432/12,224; both retain 760/768 bytes in the Elite cave.

| Experimental firmware | Source build ID | Application SHA-256 |
| --- | --- | --- |
| 0.1.0-dev.1, Switch 2 BLE | `cad4bf1096ccab22` | `41a2407c24bb8d17d512e0cdd9a6cd70a751fd8d949ffdc79b98cb2ed217d8fd` |
| 0.1.0-dev.1, Switch 1 BLE | `e5ccad4121702090` | `e0bb90267037c3325b745f17f43a0b144e4af73667e8b66c2398daac60102b50` |

Each variant was rebuilt in an independent temporary directory with identical source, patch and application hashes. Studio's installation patch validator reconstructs both exact images from the private stock base. Offline sector planning from the pinned community Switch 2 image proposes five changed application sectors for the Studio Switch 2 build. A simulated full image preserves every byte outside the application. This is an offline check, not a current-device bootloader preflight. Local receipts and derived images remain private. No experimental firmware was flashed or published. These experimental hardware trials were not performed and are no longer planned after the owner discontinued the custom firmware fork. The historical plan remains in [the firmware guide](../controller/studio/README.md#first-hardware-acceptance).

### Studio 0.2.0 utility scope and input discovery, 2026-11-30

The owner discontinued Studio firmware development. The active utility now has five sections, a shared customization draft and persistent save bar, combined input/motor diagnostics, firmware installation and recovery tabs, and an offline revision-scoped shortcut guide. Experimental firmware controls are removed from the normal application workflow; no firmware was installed during this work.

With the community controller connected by USB while holding B, Linux exposed wired DInput at `2dc8:6012` and `/dev/input/event31`. An idle receiver at `2dc8:6013` previously prevented Studio from choosing that gamepad. The corrected selector chose the wired event device alongside the idle receiver; Studio opened its eight gamepad axes read-only. This confirms discovery and opening, not a new physical button-by-button or vibration acceptance check. A stock configuration status query timed out on wired DInput, so the UI continues to direct configuration to USB or receiver XInput.

Synthetic sysfs tests cover native 8BitDo, Xbox Elite-compatible, Switch 2 and alternate Switch 1 Bluetooth identities, excluding an unrelated Xbox controller. Bluetooth endpoints remain input-only; hardware pairing, button/axis mapping and vibration checks for these protocols are pending. The previous owner-confirmed Bluetooth connections remain recorded above.

The 72 application/backend tests cover draft saving and cancellation, animation-only drafts across tabs, diagram button mapping, guide wording, input selection, firmware compatibility checks and existing backup/install safeguards. Focused Python error checks and `git diff --check` pass. Offscreen light/dark views were visually inspected, including both custom LED rings and their labels, the guide, button page and firmware selection. These renders do not replace an owner check in the actual desktop session.

### Narrow Bluetooth Hybrid prototype, 2026-11-30

The owner accepted Studio's operation and confirmed profiles over USB and 2.4 GHz in both XInput/DInput. They report that the profile button has no effect in Bluetooth. They requested feasibility and development of a smaller Hybrid feature, with Linux and Windows equally important, and accepted three separate Hybrid mapping profiles before full Bluetooth lighting/profile parity.

`scripts/test-hybrid` passes 1,015 assertions under AddressSanitizer/UndefinedBehaviorSanitizer. It checks four independent assignments, chords, duplicate keys, press/release, mode/profile transitions, held-button quarantine, invalid profiles, record corruption/length/binding rejection, send backpressure, all-up barriers, reconnect reset and profile-button debounce/timer wrap. Three additional Python tests run the C checks and independently check configuration CRC/semantic validation and HID top-level collections/report lengths. The complete application suite now passes 75 tests.

The TC32 audit rebuilt the exact pinned community Switch 2 baseline from the verified private stock backup. Adding the unhooked Hybrid core/codec/transmitter and candidate descriptor grew the main cave from 11,476 to 12,792 bytes against a 12,224-byte limit: an additive overflow of 568 bytes. Private audit receipts retain source hashes, compiler, baseline hash, section sizes and explicit missing adapters. This is not an optimized lower bound, nor a successful firmware build. No Hybrid patch/image was exported. Latest public `e3df328` was fetched for source/layout inspection only; the pinned checkout remains unchanged.

No device IO, profile/configuration writes, Bluetooth pairing, firmware installation or running-app restart occurred in this experiment. Linux/Windows driver qualification, physical pre-remap suppression, profile-button/LED integration, BLE attributes, durable storage, management and USB output remain untested or unimplemented as documented in [the narrowed review](bluetooth-hybrid.md).

### Authorized Switch Bluetooth replacement model, 2026-11-30

The owner approved replacing Nintendo Bluetooth with Hybrid on Home+Y, keeping native/Elite Bluetooth and treating Linux as the main host, iPhone/Apple TV as important gamepad hosts, and Windows as occasional. Home+A/fourth-mode preservation is no longer required. The receiver's Switch mode remains separate.

`controller/hybrid/audit.py --replace-switch` reproduced the pinned Switch 1 baseline, retained its exact v6 shared journal and common native/Elite/USB hooks, removed the console protocol implementation, and linked the existing Hybrid core/descriptor. The original GATT table is retained only as a size placeholder; seven BLE callbacks are explicitly empty. The model measures 6,504/12,224 main-cave bytes, leaving 5,720 for missing code. This is implementation headroom, not a complete firmware build or a guarantee that every requested feature will fit. Generated source and ELF are marked non-firmware, and no Hybrid patch was exported.

The test suite now passes 76 tests. The additional check verifies that the model generator retains the exact shared journal boundary/body, removes console report construction and rejects a changed extraction boundary. Host tests do not validate the placeholder callbacks. No device command, installed firmware, running Studio process or saved settings were changed.

### Ready-to-flash local Hybrid alpha, 2026-11-30

Studio 0.2.1 now loads the real `0.1.0-alpha.1` build, replacing Nintendo Bluetooth on Home+Y. Unlike the historical size model, it contains the actual GATT table, mapper, Bluetooth transmitter, profile-button/light hooks, journal extension and queued USB management adapter. Thirty gameplay inputs and both sticks can be assigned independently in three Hybrid profiles. Pair/profile and hardware power/startup actions remain system controls. USB and receiver Hybrid output, gyro mouse, and platform qualification are outside this alpha.

The pinned community source remains `981188b7044a1e8a1315e0fee195683ee29588ee`; the installer backend remains `03957a0c165b214a501337279149144e36764af3`. Two independent output directories produced identical source, patch and application hashes. Build ID: `dce4084953445c16`. Application SHA-256: `d41119ee820f8c946cdb1c60f976fd6495b183193bf37ffd06adc61dd8a6aade`. Private build receipts and derived binaries are outside Git under the Studio data directory.

The compiled main cave uses 10,408/12,224 bytes, the Elite cave uses 704/768 bytes, and runtime state uses 404/448 reserved bytes. The unchanged IRQ stack and exact stock BSS boundary are checked. The supervisor stack has 1,568 aligned bytes; target compilation rejects individual frames over 600 bytes. Disassembly and optimized journal buffers bound the new call chains, but hardware stack-watermark and timing measurements remain pending.

All 83 application/backend tests pass. The controller script passes the original community tests, both historical management-overlay variants and 28,621 real-alpha checks under AddressSanitizer/UndefinedBehaviorSanitizer. These include actual compiled C handlers exercised by the Python management client, all journal write cut points, generation wrap, mapping transitions, report subscriptions, stale saves, uncertain commit replies and GUI draft/confirmation gates. Focused Ruff checks and `git diff --check` pass. Offscreen mappings, stick controls and the local-alpha firmware page were rendered and visually inspected.

Studio's independent installer validator reconstructed the exact target and verified checksums, unchanged peer image, resolved symbols, stack reservation and queued-only USB IRQ handling. Offline programming against a historical full stock dump planned 12 changed sectors with the application header last, preserved every protected byte and restored stock byte-for-byte. This simulation is not a fresh device-bound bootloader preflight or evidence of physical recovery.

The local selector accepts this validated alpha and rejects incomplete, false or malformed validation metadata. Fresh physical backups, exact target checks, review confirmation, sector verification and full-flash readback remain required for an installation. No alpha firmware was flashed or published, and build/testing did not open a controller. First boot, USB configuration, Bluetooth pairing/input, physical profiles/lights, recovery, long-duration operation and Linux/Windows/Apple host behavior remain unverified. See [the alpha trial guide](../controller/hybrid/alpha/README.md).

### Alpha.1 first hardware trial and alpha.2 reporting correction, 2026-11-30

The owner completed Studio's fresh backup/preflight and explicitly confirmed installation of alpha.1. Studio reported complete flash readback success. The owner then confirmed normal USB input; a direct read-only management check returned `0.1.0-alpha.1`, build `dce4084953445c16`, all three valid mapping profiles and initial/active profile 1. This establishes application boot and management, not every USB configuration write or recovery path.

Linux paired/bonded Hybrid and created the combined HID gamepad/keyboard/mouse with the Microsoft driver. The owner reported no input. BlueZ read-only queries confirmed all three input CCCDs at `0100` and report protocol 1. A 30-second BlueZ notification capture with the owner pressing controls received zero reports. Raw hidraw/event capture and Bluetooth monitoring were unavailable to the agent due Linux permissions; the readable joystick node also showed zero changed events during its earlier capture window. No root permission or broad input-device permission change was made.

Disassembly of the exact stock image shows its link-state accessor at `0x15744` loading byte `0x844954 + 13`, or `0x844961`. Alpha.1 instead checked `0x84495f & 2`. Alpha.2 uses the actual state byte and connected bit 3, still requiring encryption phase 5. The validator verifies the exact stock accessor instructions/literal. Tests now exercise all 16 state-bit combinations against 10 encryption phases, rather than replacing readiness with a single boolean. The [Telink connection-state API documentation](https://doc.telink-semi.cn/doc/en/software/res/sdk/ble/tc_ble_en/tc_ble_single_connection_en/) also defines connected as bit 3. This correction has not yet been physically verified as sufficient to restore reports.

Alpha.2 adds a read-only diagnostic GATT service containing main-loop/capture/notification counters, input mask and gate status, with no bond or keyboard contents. Existing HID handles and persistent mapping schema are unchanged. Runtime now uses 436/448 bytes; main cave uses 10,756/12,224 bytes and Elite cave remains 704/768. No additional flash region or write operation is introduced. The historical alpha.1 manifest is withdrawn from new target selection while retained for installed-image identification and backup validation.

All 83 Studio tests passed after the firmware change; the affected client/catalog tests also passed after adding withdrawal behavior. The complete controller test script passes, including 28,786 alpha checks with ASan/UBSan. Two independent target builds have identical source/patch/application hashes. Alpha.2 build ID: `fd534120d8e1d15d`; application SHA-256: `c699bc587b9dc227fa1c229450bba7acfb3af2473aee4ea7385affaf6e3b9ef9`. Independent installer reconstruction, checksum/peer/stack/IRQ checks and protected-byte/stock round-trip simulations pass. Alpha.2 has not been flashed by this work. Its physical input, diagnostics, profiles, motors, host-driver compatibility and recovery remain pending.

### Alpha.2 reports arrive; alpha.3 separates Linux input collections, 2026-11-30

The owner installed alpha.2 and paired it on Linux. They reported the left stick moving the desktop pointer strangely and no live gamepad display in Studio. Direct read-only Bluetooth diagnostics show link state 8, encryption 5, stock application connected, report protocol 1, all three subscriptions and successful notification queueing at roughly 115 captures/second. This physically validates the previous readiness correction and the diagnostic service.

A Hybrid-only BlueZ capture received 2,858 gamepad notifications and two keyboard notifications while the owner moved sticks and pressed A/L4. It received zero mouse notifications. The gamepad axes at rest were 32,639. The sample output was capped and includes neutral axes; this capture does not establish calibrated stick travel or each physical button's correctness. L4-related keyboard traffic confirms transmission, not full host/app acceptance. No firmware/settings or pairing writes were performed during this capture.

Linux bound `microsoft` to 045e:0b05 and created one event node containing gamepad, keyboard and mouse capabilities. Udev tagged it as mouse/keyboard, not joystick; its event node lacked user access. Together with the owner's observed pointer movement and absent actual mouse reports, this identifies the merged host input device as the failure surface. Upstream [hid-microsoft.c](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-microsoft.c) does not enable per-application input splitting for this Xbox ID, whereas [hid-generic.c](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-generic.c) sets `HID_QUIRK_INPUT_PER_APP`. No broad udev rule, kernel-driver override or root permission change was made.

Alpha.3 changes only Hybrid's PnP identity to native **2dc8:6012**, plus the version/build identity. The gamepad/keyboard/mouse report descriptor, handles, mappings, journal schema, readiness logic, flash/stack regions and native/Elite personalities remain unchanged. It is intended to select `hid-generic` and create three separate Linux nodes. Tests verify the exact native PnP bytes and Studio's selection of the gamepad among keyboard/mouse sibling nodes. Linux must forget/re-pair only the old Hybrid identity to avoid its cached Xbox PnP information. True Windows XInput and Linux Xbox-driver force feedback are not claimed for Hybrid; Home+X retains its separate community Xbox personality.

All 84 application tests and the complete controller script pass, including 28,787 alpha checks under ASan/UBSan. Two independent builds match source, patch and application hashes. Build ID: `acdfa7468d1a2884`; application SHA-256: `7aa84ccbffd9967ad66f72ee72beb5e3ec3e61bb85609334be5122281eae6d83`. Main cave remains 10,756/12,224 bytes, Elite 704/768, runtime 436/448. Independent reconstruction, checksum/peer/stack/IRQ validation and offline protected-byte/stock round-trip checks pass. Alpha.2 is withdrawn as a new target but remains identifiable for backups. Alpha.3 has not been flashed by this work; actual driver/node separation, user access, gamepad/keyboard/mouse behavior, profiles, rumble and other host platforms remain pending.

### Owner-confirmed alpha.3; conditional mouse and editor refinement

The owner subsequently installed alpha.3 and confirmed working mouse-pointer and keyboard-button assignments on Linux. They requested faster full-tilt mouse motion, clearer mapping controls, protection against scroll-wheel edits and temporary stick mouse while holding a chosen button. This confirms those reported alpha.3 functions; it is not a complete per-button, profile/light, motor, Windows/Apple or recovery qualification.

Studio 0.2.2 replaces the 30-row dropdown table with diagram/list selection, searchable assignments, modifier checkboxes and a separate Sticks & mouse tab. Speed and deadzone have explicit labels and readable summaries. Closed dropdowns and number fields ignore wheel edits while keyboard navigation and open-popup scrolling remain available. Draft/import/export/save-confirmation behavior is retained. Older firmware keeps its 1,200-count/s maximum and cannot select hold mode. The new client accepts schema 2/3, rejects advanced writes against older firmware before device commands, and imports existing JSON profiles.

Alpha.4 adds mode 2 (mouse while a physical button is held), a one-based hold-source field and optional keep-output flag in the existing four-byte stick setting. The speed byte now supports 1–255 at 20 counts/s each. The ordinary stick and direction-key assignments resume on release, and consumed trigger activators do not leak analog trigger output. Held inputs during reconnect/profile changes remain quarantined. Unsent relative movement/fractions are cleared on mouse-mode transitions; fractional millisecond timing is retained. New records use mapping schema 3; old schema-2 records are read unchanged and upgrade only during an explicit changed-settings save. No new flash region, record size, runtime reservation, Bluetooth identity or HID report layout is introduced.

The complete Studio suite passes **88 tests**. The controller script and real-alpha ASan/UBSan checks pass **25,864 checks**, including every cut point of a schema-2 → schema-3 save, retained bonds/MAC generations, all 22 hold sources on either stick, pass-through and shared-button policy, reconnect/profile quarantine, restored analog output on release, pending-motion cleanup, deadzone/full-tilt speed and timer wrap/fraction retention. The check count changes with journal-read validation branches and is not a count of unique test scenarios. UI tests cover wheel/keyboard behavior, focused control/shortcut edits, hold/speed drafts, save review and schema-2 limitations without IO. Offscreen button/stick views at 1000×760 and a smaller 840×640 layout were visually inspected.

Independent final builds reproduce source/patch/application hashes. Build ID: `699f1e856b4fa5b9`; application SHA-256: `c2395decf04b9773417bc44e8171b6d0c6efec7b2ca6e5e358cd470e90981808`. Main cave: **11,060/12,224 bytes**; Elite: **704/768**; runtime: **436/448**. Independent installer/checksum/peer/stack/IRQ checks and protected-byte/stock round-trip simulations pass. Alpha.3 remains selectable. No alpha.4 installation, controller setting write or Bluetooth pairing change was performed during this work. Its hold/release, higher-speed, physical migration/profile and host behavior remain unverified. Downgrading after schema-3 saves may require pairing/profile restoration; see the alpha guide.

### Studio 0.3.0 and Quick Layers, 2026-12-01

The owner subsequently reported alpha.4 working, including conditional stick mouse, and requested one whole held Quick Layer per normal profile. Alpha.5 implements this with independent overrides and inheritance, 22 gameplay hold choices, optional Normal hold output and unchanged system Pair/Profile controls. The editor can copy differences from another normal profile into a Quick Layer as a draft.

Independent target builds reproduce source/patch/application hashes. Alpha.5 build ID is `688486705a2981fe`, application SHA-256 `9a49bcf6ff9325d67e78fd1659ad5740cf2149cac2b0ad6ed4a2945ae6a16198`. Main cave is 12,144/12,224 bytes, Elite 704/768, runtime 440/448. Installer reconstruction, checksums, peer preservation, symbol/IRQ/stack checks and simulated protected-byte/stock restoration checks pass. The streamed journal retains the same sectors, reads schema 2/3 and writes schema 4 only on an explicit settings change. Tests exercise every 889-byte record interruption, shared bond saves, generation wrap, actual USB handlers, layer transitions and held-input quarantine. The bounded integer division helpers are checked against host arithmetic.

The Hybrid C harness passes **118,662 checks under ASan/UBSan**. The complete application tests, upstream/overlay host test script, focused lint and whitespace checks pass. Offscreen Quick Layer views were rendered and visually inspected at 1,000×850 and 840×700. Public-feed tests cover target/path/hash/validation rejection, immutable URLs, failed-refresh cache retention, download bounds and client-version gating. The Arch setup mode was exercised on the existing Manjaro host; a fresh CachyOS or Arch OS installation has not been run here.

No controller was flashed, no hardware settings were written and no Bluetooth pairing was changed during this work. Alpha.5's physical migration, layer behavior, stack/timing margins, LEDs and host compatibility remain untested. Catalog labels distinguish owner-reported older Linux checks from the new hardware-pending alpha. Ubuntu CI exercises software tests, not a supported Debian desktop installer or controller hardware.

Public distribution verification: a fresh recursive clone of the public repository completed `scripts/setup --arch` on the current Arch-based host. With a separate empty data directory and no local developer builds, Studio downloaded and verified all three patches from their immutable GitHub commit, registered them in descending version order and reused the verified cache offline. The public-source firmware page rendered without device access. The published GitHub software workflow also passed. These checks do not replace a fresh CachyOS OS install or alpha.5 hardware testing.

### Native Hybrid alpha.6 repair and physical acceptance, 2026-12-01

Steam logs selected its native 8BitDo HID decoder for the old Hybrid identity, while the firmware sent an Elite report. Alpha.6 uses the native 33-byte body/34-byte numbered packet, a matching 198-byte descriptor, native Report 5 rumble, battery initialization and zeroed keyboard/mouse idle reads. Its keyboard report totals ten bytes to avoid SDL's legacy nine-byte controller path.

The native/Elite rumble callback in old alpha.3/.4/.5 compiled as pointer `0x00000001`: old TC32 linker garbage collection discarded the function referenced only by a linker-script LONG expression. Checking for undefined symbols did not catch this. A native low-strength rumble write on installed alpha.5 reproduced a Bluetooth drop at about 0.107 seconds and reconnect at about 0.248 seconds. Alpha.6 links the callback to a function rooted by the live GATT table, validates the actual emitted pointer and queues motor application to the main loop, retaining the stop watchdog. New regression checks explicitly reject address 1.

After installing alpha.6 but before refreshing its pairing, Linux still exposed the old 202-byte/38-byte-body descriptor while receiving 34-byte native packets. Its evdev output therefore showed false buttons and axes. A fresh Hybrid pairing loaded the correct 198-byte map: idle keys became empty, sticks read 127/255 and triggers zero. The user then reported working Steam gamepad/keyboard input, 100% battery, Steam vibration and independent R4. A direct short left-motor pulse and stop succeeded without input-node loss or read error, with 228 input packets observed during the check. Browser vibration is not established by these results.

The source is pinned to alpha.6 build ID `fd68a79f54554ef0`, application SHA-256 `c33481cce6ff9a901340525b3f3a88367e84accdcbc171ec0a8714402b255508`, patch SHA-256 `ab901e401110943a0f90329eb1b3b1e9fccd727c5924024e0958d5ed0e042149`. Independent builds match; protected bytes/stock restoration simulation, checksums, peer, symbols and stack/IRQ checks pass. Main cave 12,176/12,224, Elite 704/768, runtime 444/448. No further firmware flash was performed by the agent. Mapping schema 4 is unchanged.

Studio's Bluetooth rumble path matches only the corrected descriptor and physical HID device, then sends a bounded pulse and explicit zero stop. Old/native identities alone do not enable it. The user’s existing Studio process predated this app change, explaining disabled buttons until reopening. Tests cover direct-path selection, motor stop/cleanup and the Bluetooth input beside an idle receiver. A separate two-HID-service Elite prototype was compiled in private research but set aside once the owner confirmed native alpha.6 meets the intended Steam use. Its source was archived privately, and the active tree was byte-checked against alpha.6's source hash.

Read-only USB snapshots also confirmed rear BT → settings-bank mode 1, Default stock profile, versus rear 2.4G → mode 3, stock Profile 1, with different saved colors. This is settings-bank selection even over wired USB, not evidence that the cable transport changed. Snapshots remain private. Studio now displays the loaded bank. The requested per-profile RGB plus optional Quick Layer RGB override remains a future extension, not an alpha.6 capability.


### Studio 0.3.2 inline Hybrid page

The owner confirmed all three Hybrid motor tests (left/right/both) worked and stopped automatically, then requested a main-window editor instead of a second editor window. **Hybrid Settings** now appears directly below Customize. The editor is a QWidget embedded in the existing content area, with no modal-editor launch or duplicate Customize entry. Reload/Import/Export and the sole save action use the fixed bottom bar.

The same editor object retains its Normal/Quick drafts, selected profile and tab during navigation and page rebuilds. A USB disconnect leaves drafts exportable and disables saving; even a new connection at the same port requires an explicit reload before writing. Reload and app exit confirm draft loss; a save still uses the existing review, backup, CAS and readback path. Inline work joins the app's serialized hardware-job coordinator, preventing concurrent background USB status queries and guarding app close during an operation.

Tests verify embedding/no QDialog editor, navigation and disconnect/reconnect draft retention, reload/exit rejection, pinned-save dispatch and the separate Hybrid sidebar. Offscreen layouts were inspected at the default and larger window sizes. The controller firmware/source remains exactly alpha.6 build fd68a79f54554ef0; no firmware flash or mapping save was performed for this UI change.


### Studio 0.3.3 LED previews and profile deletion

A read-only configuration check found saved values such as #260032 and #084e50. Studio displayed literal encoded screen colors, which can appear darker than emitting LEDs; the owner reported that newly picked bright colors stay bright. Swatches and LED-ring squares now use a brightness-adjusted screen preview, preserving exact hex values and raw configuration bytes. The native picker still edits the exact stored RGB value. This is a visual approximation, not calibrated LED brightness. Icons preserve their preview in Qt Normal/Active/Disabled/Selected modes; RGB high bytes do not become display transparency. Tests verify black/white/full colors, opacity, all icon modes and an unchanged configuration after rendering.

Delete profile clears only the selected profile's modeled fields to the empty/deleted state (slot flag 0, blank name); unknown padding is preserved. Other slots remain byte-equivalent under decode. A saved deletion of the active profile selects Default (index 3). Confirmation rejection performs no draft change, deletion itself performs no hardware operation, and the existing reviewed save path verifies the result. Deleting an unsaved newly created slot cancels its creation; a saved deleted slot can be recreated. The separate disable action preserves mappings/colors and re-enabling retains them.

The deletion flow was tested with the stock protocol simulator, including active/inactive removal, readback, reserved bytes, recreation and cancellation. No real controller profile was deleted or rewritten for this task. The visual previews were inspected offscreen; physical deletion remains an owner-triggered save operation.
