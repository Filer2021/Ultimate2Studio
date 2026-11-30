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
