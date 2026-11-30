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
