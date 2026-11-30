# Test plan and validation record

## Host tests

From the Studio checkout, run the following. The upstream GUI tests require a display. Studio's GUI regression tests use Qt's offscreen platform.

```sh
.venv/bin/python -m pip install pytest==9.0.2
.venv/bin/python -m pytest -q tests
.venv/bin/python -m pytest -q backend/upstream/tests
./scripts/test-controller
```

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
