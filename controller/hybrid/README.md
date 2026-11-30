# Bluetooth Hybrid firmware development

The current implementation is [Hybrid 0.1.0-alpha.1](alpha/README.md): a real offline-tested, hardware-untested build replacing community Switch Bluetooth on **Home+Y**. It supports 30 button/stick-direction assignments, three profiles, stick-to-mouse, USB configuration and guarded installation through Studio. Native/Xbox-compatible Bluetooth and existing USB/receiver personalities remain. Linux is primary; Apple/Windows qualification is pending. The earlier full feature-set rewrite remains discontinued.

Read the [alpha build, safety and first-trial guide](alpha/README.md) for current instructions. Studio offers only independently validated local alpha builds. No physical firmware write occurred during development.

## Historical prototypes and size audits

Everything below describes the earlier four-button prototype and size models, retained as reproducible research. The current generalized implementation is under `alpha/`.

## Implemented here

- `hybrid.c`: allocation-free mapping, three profiles, keyboard modifier chords, five mouse buttons, gamepad pass-through and disabled assignments. Four physical extras fit a standard six-key keyboard report. Equal assignments deduplicate, so releasing one of two buttons mapped to Escape keeps Escape held until both release.
- Profile/mode changes produce an all-up barrier, quarantine currently held buttons until release, and retry reports when the transport is busy. Reconnect must reset both state and transmitter. A changed configuration also requires resetting state; configuration must remain validated and immutable while used.
- A 58-byte, versioned CRC-protected configuration record contains the initial profile and twelve four-byte bindings. This is only a codec, **not** a flash storage implementation. Decode rejects malformed input without changing the caller's last good configuration.
- A debounced profile-button edge detector, including timer wrap and held-button startup behavior. It expects a real physical button sample from a future board adapter; it does not currently read that button or drive the three profile lights.
- `hid.c`: a candidate three-collection HID report map with community Elite-format gamepad input 1 / rumble output 3, keyboard input 6 and mouse input 7. The gamepad payload shape stays 38 bytes. Keyboard is eight bytes and mouse four bytes, excluding Report IDs. Mouse movement remains zero; gyro-to-mouse is deferred.

The binding values are HID keyboard usages, not text characters or Linux evdev codes. Examples: Escape `0x29`, A `0x04`; modifiers use the standard eight-bit keyboard modifier mask. Mouse values 1–5 mean left, right, middle, back and forward. A keyboard/mouse assignment consumes that extra's gamepad contribution by default. `HY_GAMEPAD` explicitly keeps the original gamepad output; `HY_DISABLED` consumes it without generating another output.

The core uses its own four-bit physical index order L4/R4/PL/PR. Its `consumed` mask must be applied **before stock remapping**. Clearing an A bit in the completed gamepad report would also erase a simultaneously pressed physical A and is not a correct adapter. This hook is not implemented.

The notification callback returns zero only when a report has been queued, and receives a report ID plus a body separately. A BLE adapter must translate IDs to three distinct input value handles and check encryption, CCCD subscription and connection state. It must not send all three report bodies through the existing gamepad characteristic. USB would prepend the relevant Report ID on the separate keyboard/mouse interface. The sender deliberately avoids motion deltas in this milestone, so absolute-state retry logic is appropriate; gyro would need accumulation/timing and different retry handling.

## Run offline checks

```sh
./scripts/test-hybrid
.venv/bin/python -m pytest -q tests/test_hybrid.py
```

The C tests run with AddressSanitizer/UndefinedBehaviorSanitizer. Python checks independently verify the record CRC and field rejection, and inspect the descriptor's top-level collections and report lengths. These checks neither pair a Bluetooth device nor prove Linux/Windows driver behavior.

## Reproduce the code-size experiment

Use the existing TC32 toolchain, Python 3.12+ and a verified private Wireless stock v1.10 application image:

```sh
TC32_BIN="$HOME/.local/opt/ultimate2-tc32/bin" \
  .venv/bin/python controller/hybrid/audit.py \
  --base /absolute/path/to/private/stock.bin \
  --output "$HOME/.local/share/ultimate2-studio/research/hybrid-audit"
```

The output path must be new and outside a Git checkout. The script exports immutable community revision `981188b7044a1e8a1315e0fee195683ee29588ee`, reproduces its exact Switch 2 application hash, cross-compiles the prototype, and links an **unhooked size probe** beside the community code. It writes an audit receipt, not a Hybrid installation patch. The probe can overlap stock code when too large; it must never be flashed. No new flash region is authorized by this script.

The original additive experiment measured baseline 11,476 bytes, probe 12,792 bytes, limit 12,224 bytes: an overflow of 568 bytes. This is retained as historical evidence for adding a fourth personality. That preservation requirement is now revoked for the Switch Bluetooth personality.

### Replacement size model

Add `--replace-switch` to the audit command, using a new output directory. This reproduces the pinned alternate baseline, retains its exact shared v6 journal and stock/Elite/USB hooks, removes the console protocol body, and links the Hybrid core and descriptor. **Seven BLE callbacks are explicit empty placeholders.** The original Switch 1 GATT table remains only as a table-size placeholder; it has not been wired to the Hybrid map. Generated source is marked `NOT FIRMWARE` and no installation patch is exported.

Measured on 2026-11-30: replacement model **6,504/12,224 bytes**, leaving **5,720 bytes** for implementation work. This makes replacement substantially more promising than adding a fourth mode; it does not establish that the complete runtime fits or works. The audited receipt enumerates all omissions. The latest public community Switch 2 patch at `e3df328` uses 12,149 main-cave bytes; it is not the selected base for this replacement model.

## Still required before any Hybrid firmware candidate

1. Implement and measure the real BLE callbacks and board adapter within the replacement model's available budget. Preserve the bootloader, peer image, staging, calibration and bonds.
2. A separate Hybrid GATT personality and pairing identity, first qualified on Linux. Retain native/Elite Bluetooth for Apple devices; test the composite personality per host rather than assuming keyboard/mouse support from gamepad compatibility. Windows Xbox/XInput behavior remains a separate qualification.
3. Reuse Bluetooth Home+Y and direction+Y slot assignment for Hybrid, with a distinct pairing identity and safe old-console-slot migration. Physical pre-remap input interception and profile-button/LED integration remain required. Home+A and a fourth mode are no longer part of this target.
4. A durable mapping journal with migration and torn-write tests, preserving existing pairing records; configuration over normal USB XInput first, with the receiver route reviewed separately.
5. End-to-end prototype tests, followed by a separate owner-supervised installation decision. Full Bluetooth stock profile/lighting behavior and gyro-to-mouse remain deferred.

No controller, receiver, running Studio process or saved settings are changed by these experiments.

The Home+Y replacement applies only to Bluetooth in this milestone. Receiver Home+Y remains the existing receiver Switch behavior; USB retains its current modes. The installed community firmware still uses Home+Y for Switch Bluetooth until an actual replacement is implemented and explicitly installed.
