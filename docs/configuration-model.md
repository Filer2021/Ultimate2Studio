# Controller configuration model

> Historical research. The broad multi-transport firmware plan was discontinued. A focused Bluetooth Hybrid fork is now implemented separately; see the [current alpha guide](../controller/hybrid/alpha/README.md). The 36-profile proposal below is not an application capability.

The owner confirmed these requirements on 2026-11-29 after accepting the stock Studio editor.

## Independent selections

| Selection | Meaning | Example |
| --- | --- | --- |
| Physical connection | How the controller reaches the host | USB, 2.4 GHz receiver, Bluetooth |
| Input mode | What input devices and reports the host receives | Xbox-compatible, native HID/DInput, Switch-compatible, Hybrid |
| Active profile | One of three configuration records for that connection and input mode | Profile 2 with racing mappings and blue rings |
| Bluetooth pairing slot | Which host identity and pairing bond the controller recalls | PC, TV or phone |

The intended profile address is **connection → input mode → profile 1/2/3**. Each supported connection/mode pair remembers its active profile independently. The physical profile button cycles the three records for the current pair. Preserve the original default profile state as supported. Bluetooth pairing slots retain their host bonds and preferred modes separately.

Three connections, four logical mode families and three profiles give a theoretical ceiling of 36 profiles. The capability report must describe which combinations are actually implemented. USB and receiver XInput use Xbox USB reports. The Bluetooth equivalent uses Xbox-compatible BLE HID. Upstream Switch 2 support is BLE-specific. These transport differences determine descriptor and host compatibility work.

## Confirmed owner priorities

- Daily use centers on 2.4 GHz and Bluetooth. USB primarily supplies charging and configuration where necessary.
- Hybrid sends the normal analog gamepad alongside keyboard input from configurable buttons. A keyboard assignment sends keyboard input only by default.
- Studio provides mode selection. Home/heart plus X, B, Y and A also selects the intended Xbox-compatible, native HID, Switch-compatible and Hybrid modes, after auditing existing shortcut conflicts.
- Power cycling restores the last mode independently for the active connection. The physical profile button retains profile selection duties.
- Switch compatibility is lower priority than Xbox-compatible, native HID and Hybrid behavior.
- Normal gamepad and keyboard operation must work after Studio closes.

## Management access across connections and input modes

The owner additionally requests Studio configuration over **USB, 2.4 GHz and Bluetooth**, across Xbox-compatible, DInput/native HID and Hybrid modes. Add Switch configuration where feasible.

Use a versioned management protocol independent of the host-facing gamepad protocol. Keep transport adapters separate from the configuration model and GUI. Firmware capabilities must distinguish readable state, editable preferences, supported input combinations and persistent profile storage.

| Transport | Current Studio evidence | Custom management work |
| --- | --- | --- |
| USB | Stock wired XInput configuration works | Preserve a vendor management interface across implemented USB modes. Audit endpoint routing and available descriptors. |
| 2.4 GHz | Stock XInput configuration works. Stock receiver DInput exposes gamepad and rumble only on this unit. | Identify and back up the exact Wireless receiver, establish recovery, then implement or reuse management forwarding through the radio link and receiver USB interface in each supported mode. |
| Bluetooth | Studio currently has no Bluetooth configuration transport | Investigate a dedicated GATT service or suitable HID vendor channel. Implement a Linux transport, pairing/permission handling and capability discovery. Retain management access when the gamepad HID identity changes. |

The first firmware milestone still uses a wired transport to establish identification, bounded messages and preference readback. The final requirement includes all three transports. Forwarding management and producing Hybrid input through the receiver are distinct capabilities. A controller-only wired protocol does not establish either receiver capability.

## Development order

1. Reproduce the community controller builds, preserve exact source/toolchain references and check patch-space budgets.
2. Implement versioned wired identity and capability discovery, then reading/writing an existing community preference with readback and power-cycle checks.
3. Extend the management transport to Bluetooth while preserving upstream input modes and slot behavior.
4. Map safe persistent storage and add independent profile banks. Prototype Hybrid key presses/releases over wired USB, then BLE.
5. Research and implement Wireless receiver management and Hybrid output after receiver identification, backup and recovery. Keep this work at equal product priority with Bluetooth while respecting its hardware dependencies.

The controller and receiver are separate firmware targets. Studio must identify the exact target, record compatible stock versions and backup state, and require explicit confirmation for each physical installation.
