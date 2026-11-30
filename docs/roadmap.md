# Compatibility and development order

| Function | Stock USB / receiver | Pinned community firmware | Studio v0.1.1 |
| --- | --- | --- | --- |
| Three onboard stock profiles, gamepad mapping, triggers, sticks, vibration, gyro and ring colors | Config record on compatible HID interface | Uses stock-compatible behavior where the interface is present | Native draft editing, readback and explicit saves. Config-mode support is determined from the responding device. |
| Receiver and controller status | Independent firmware queries. Receiver needs a responding pad to report its battery. | Same distinction | Passive USB enumeration and read-only status. Unknown values stay unavailable. |
| Firmware installation | Controller enters wired USB bootloader | Two upstream BLE variants with pinned hashes | Backup, original upstream dry run, explicit write, full readback and stock restore |
| 2.4 GHz mode memory and four BLE slots | Stock behavior | Upstream implements physical shortcuts and persistence | Capability notes. No firmware command for these preferences yet. |
| Wired DInput | Availability depends on firmware | Upstream provides B on cable insertion | Existing HID reporting. Physical regression tests pending. |
| BLE gamepad protocols | Original 8BitDo BLE | Stock, experimental Elite BLE, Switch 2 BLE or alternate Switch 1 BLE build | Firmware selection. Host compatibility requires physical testing. Switch 1 Bluetooth Classic is outside this radio's capabilities. |
| Hybrid gamepad and keyboard | Unavailable | Unavailable | Future firmware work |
| Expanded profile banks, mouse, receiver modification | Unavailable | Unavailable on the requested target | Research |

1. **Studio first.** Establish stock inspection, profile editing, complete private backups, first-install preflight and stock restoration. Test a real installation only after approval.
2. **Known-good community baseline.** Record the exact installed hash, check cold boots, mode memory, all four extra buttons, analog input, gyro, vibration, BLE slots, receiver and stock configuration. Test a stock restoration with separate approval.
3. **Versioned wired configuration extension.** Audit the existing USB OUT hook and available report IDs against stock traffic. Define identity, build and capability reads first. Specify independent link, mode, profile and pairing-slot fields, bounded payloads, schema version, error codes, readback and explicit durable writes. Add one preference at a time. Verify power-cycle persistence, malformed packets and stock compatibility before enabling its Studio control.
4. **Profiles and wired Hybrid Input.** Map safe storage, evaluate sparse records and wear. Check descriptor and endpoint budgets, then test one keyboard key alongside analog gamepad reports. Verify releases on every state transition before expanding assignments.
5. **Bluetooth and receiver research.** Test BLE keyboard/gamepad support and descriptor caching per host. Investigate the Wireless receiver only after identifying the hardware and recovery path. Windows, macOS, mobile devices and Apple TV need separate acceptance.

Startup shortcut conflicts are already visible in upstream. Bluetooth Home+B/X/Y recalls modes, D-pad combinations manage slots, and Home+B/X/Y also selects a 2.4 GHz mode. Preserve those meanings until the firmware configuration interface and mode-selection design are tested.

## Mapping diagnostics for the Studio firmware

The 0.1.1 diagram displays gamepad outputs received by Linux. If L4 and the physical A button both send A, XInput supplies the same event for both. A future capability in the wired Studio protocol could report physical button state before applying the onboard mapping. That would let Studio show the physical source and resulting gamepad or keyboard output side by side. This capability needs a firmware implementation and hardware tests before it can appear as a live control.

## Next controller firmware milestone

The Studio-first amendment makes the versioned wired configuration extension the next firmware development task. Begin with build identity and capability discovery. Add a bounded command for the existing persistent 2.4 GHz mode preference, with readback and power-cycle tests, before Bluetooth slot editing. Keep slot number, input protocol, connection type and active profile as separate fields.

At the pinned upstream revision, `patches/u2w/csa2.c` contains `s2_usb_out_hook`, which calls the stock output handler and adds DInput rumble handling. Its wired DInput descriptor includes vendor reports 0x02/0x81, while the stock Wireless receiver's DInput descriptor observed on the development unit exposes gamepad and rumble reports only. A controller-side wired extension therefore needs descriptor, endpoint, command-dispatch and code-space validation. It does not establish a configuration channel through the stock receiver in DInput.

Prepare the TC32 toolchain and reproduce the upstream build from the private stock image. Check hook boundaries and remaining cave space. Add host tests for version negotiation, length limits, unsupported commands and persistent preference validation. Build and dry-run the resulting controller patch, then request approval for its first physical installation. Hybrid Input and receiver changes follow their later stages.


## Owner clarification and management transports

Follow [the configuration model](configuration-model.md) for the confirmed product requirements. 2.4 GHz and Bluetooth are the primary usage targets. Keyboard assignments send keyboard input only by default. Studio controls and Home/heart + X/B/Y/A shortcuts both select modes, with per-connection last-mode persistence. Configuration access must eventually work across connections and input modes, with Switch support at lower priority. The initial wired protocol is the first implementation of that management channel.
