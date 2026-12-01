# Bluetooth Hybrid feasibility: narrowed scope

## Current implementation

Hybrid **0.1.0-beta.3** is Linux-tested on the owner’s Manjaro setup. The initial Windows acceptance was withdrawn on 2026-12-02 after incorrect Bluetooth gamepad input and reconnect failures. iPhone gamepad input and reconnect work in a limited test; keyboard/mouse and rumble are unqualified. [Current investigation](windows-bluetooth.md).

Hybrid replaces Home+Y's Switch-compatible Bluetooth personality with an Xbox Elite-format BLE gamepad service and a separate keyboard/mouse service. Three profiles each provide Normal mappings, a held Quick Layer and RGB; matching onboard profiles share analog/motor tuning. Either stick supports pointer or vertical scrolling. Configure through direct normal USB in Studio 0.4.2 or later; 0.4.4 displays the corrected compatibility status. [Current guide](../controller/hybrid/alpha/README.md).

The analysis below records earlier feasibility/model milestones. Statements about an excluded prototype, missing binary or pending host tests describe that historical stage, not the current beta release. This is Bluetooth HID; the host input stack determines which API games receive.

## Historical review before alpha implementation

Updated 2026-11-30. This supersedes the discontinued full-firmware plan **only for a focused experiment**. The current owner decision is to **replace the community Switch Bluetooth personality with Hybrid on Home+Y**, instead of adding a fourth Home+A mode. Three independent mapping profiles come before full Bluetooth RGB/profile parity. Linux is the main gaming host, iPhone/Apple TV remain important, and Windows is occasional. No firmware or device configuration was written during this review.

## Decision

**Replacing the console Bluetooth personality is a substantially better fit for this owner's needs and the patch budget.** The new replacement size model occupies 6,504 of 12,224 main-cave bytes, leaving 5,720 bytes for implementation. It retains the real slot journal and shared stock/Elite/USB code, but substitutes seven empty BLE callbacks and retains the old table only as a size placeholder. It is not a functioning Hybrid firmware or proof of host compatibility.

The previous additive probe's 568-byte overflow is no longer the decision for the selected architecture: preserving Nintendo Bluetooth is no longer required in this custom build. Actual callback code, RAM use, mapping storage and host compatibility still need verification. Valid generic HID input alone does not establish Windows XInput recognition or Apple GameController acceptance.

The proposed Bluetooth shortcuts are Home+B for native 8BitDo HID, Home+X for unchanged Xbox-compatible BLE, and Home+Y for Hybrid. Directions still recall four host slots; direction+Y assigns Hybrid to a slot. Home alone should remember the last slot as before. The numerical console slot type can become Hybrid without introducing a fourth type, but pairing identity and old-console-slot migration must be explicit. The physical three-profile button selects Hybrid mappings, independently of those four host slots.

This change concerns Bluetooth. The 2.4 GHz receiver and its Home+Y Switch behavior are separate and are not changed by replacing controller BLE code. USB Hybrid remains a later task. On the currently installed community build, Bluetooth Home+Y still means Switch; none of these proposed controls are active yet.

## What is possible, and what remains uncertain

| Requirement | Evidence and status |
| --- | --- |
| Four extras mapped to keyboard keys / mouse buttons | Community reports already expose independent extras, and raw/processed input and IMU access exist. The isolated mapper now passes host tests. Physical pre-remap interception remains unimplemented. |
| Bluetooth gamepad plus keyboard and mouse | HOGP supports multiple reports and Windows HID supports multiple top-level collections. A candidate report map is implemented; GATT attributes, security/subscription handling and host pairing are not. |
| Xbox/XInput behavior on Windows | Community Elite-compatible BLE provides a starting gamepad report shape. Adding collections may affect driver binding. Must test the modified identity in Windows through XInput and verify simultaneous keyboard/mouse delivery; Linux success alone cannot close this gate. |
| Home+Y replacing Switch Bluetooth | Reuse existing type 0 / Y dispatch and slot selection, preserving native B and Elite X. Requires Hybrid callbacks, a distinct pairing identity and old-console-slot migration. No new mode type or Home+A shortcut is needed. |
| Three profiles selected with the physical button | The core supports three mapping profiles and a debounced button edge. A board hook and LED feedback are still needed. This does not depend on enabling the complete stock Bluetooth RGB/configuration bank. |
| Configure through normal USB XInput | Previous experimental work established a bounded management protocol and offline USB adapter. It was never installed. Integrating Hybrid data requires new commands, framing/version tests, durable storage and Studio controls. |
| Configure through receiver XInput | Possible research route, not established. Stock receiver forwarding filters do not automatically carry the experimental `U2S` namespace. Normal stock settings working over the receiver does not prove custom mapping commands are forwarded. |
| USB Hybrid later | Stock XInput already declares a separate keyboard/consumer/mouse interface. Actual key/mouse report generation and routing still require implementation and hardware tests. |
| Receiver Hybrid later | Excluded from the first milestone. BLE communicates directly with the PC and needs no receiver changes. A 2.4 GHz implementation still needs radio forwarding and receiver timeout/key-release qualification. |
| Gyro while holding PR | IMU samples exist; relative mouse reports are standard. Requires calibration, sensitivity, sample timing, gating and motion accumulation. Deliberately deferred from the first experiment. |

### Why the current Bluetooth profile button does not settle this question

The owner reports working onboard profiles over USB/2.4 GHz and no profile-button effect in Bluetooth. Static inspection of exact stock v1.10 shows a stock profile-application routine beginning at `0xdab4` checks `stock_is_non_ble` (`0xeef8`) and branches out in BLE. The community source names the same helper for its diagnostics. This is consistent with a firmware policy, rather than a BLE rule that forbids profiles. It does not establish every cause of the physical button behavior.

Blindly removing this guard would apply the existing stock configuration/peer path in an untested mode. The narrower approach is an independent three-profile keyboard/mouse mapper used only by Hybrid. Its initial profile is saved in the candidate record; runtime button presses should not trigger a flash write each time. RGB remains under existing firmware behavior until its BLE application path is understood.

### Bluetooth identity and report routing

Bluetooth “XInput” here means Xbox-compatible BLE HID, not the USB XUSB transport. The candidate keeps the community Elite-format gamepad input body and adds standard keyboard/mouse application collections with distinct report IDs. HOGP requires separate Report Reference descriptors and input notification characteristics for those reports. Sending keyboard bytes through the existing gamepad handle would not implement a composite device.

A Hybrid slot needs a separate address/identity and pairing/cache handling so an existing host does not reuse a stock/Elite/Switch report map. B/X retain their behavior; Y is intentionally replaced. Slots remain host pairings; the three Hybrid mapping profiles are a separate dimension. Host qualification must check analog triggers/sticks, rumble, keyboard modifiers, mouse buttons and disconnect cleanup with Studio and Steam closed. Windows additionally needs an XInput API check. Some games choose one input family at a time; firmware cannot force a game to consume mixed input.

In the replacement build, B and X retain their behavior while Y is deliberately repurposed. The previous requirement to preserve the Nintendo Bluetooth report/protocol implementation is withdrawn. Stock/community firmware remain separate restoration targets; mapping/journal migration must be reviewed before a custom build is exposed to the installer.

### Linux and Apple device priorities

Linux is the first host for gamepad plus keyboard/mouse, with Studio and Steam closed during qualification. The normal native and Elite-compatible personalities remain fallback gamepad options for iPhone and Apple TV. Apple documents Xbox Elite Series 2 gamepads on those devices, but that does not certify this modified composite clone. Apple also documents Bluetooth keyboards on Apple TV; it does not establish arbitrary mixed-input handling in every game or mouse behavior in this experiment. Do not treat gamepad recognition as proof that the keyboard/mouse part is supported. Test actual host/app combinations; Windows remains a later Xbox/XInput and mixed-input check.

## Measured code budget

The offline builder reproduced the installed baseline application hash `eb260208092ec74d1b4da73d1503378f75470f82dc6369c8e32de034d041e127` from the private verified stock backup before measuring the prototype.

The first five rows below describe the historical additive approach. The last row is the selected replacement size model.

| Item | Main patch cave bytes |
| --- | ---: |
| Pinned community Switch 2 baseline `981188b704` | 11,476 |
| Baseline plus unhooked mapping/codec/transmit core and candidate descriptor | 12,792 |
| Reviewed main-cave limit | 12,224 |
| Additive prototype overflow | 568 |
| Latest public Switch 2 patch `e3df328` | 12,149 |
| Console-replacement model: shared journal/hooks + Hybrid core/descriptor + table/callback placeholders | 6,504 (5,720 remaining) |

The latest public image leaves 75 bytes in this cave, eight in its Elite cave and four in its in-payload tail. It includes newer wired features, so it is not simply a smaller version of the installed baseline. No newer upstream code was integrated or installed. The Studio submodule remains pinned.

The additive probe is not a lower bound on an optimized implementation: it duplicates the gamepad map and CRC logic that integration could share. It established that simply adding those modules to the existing layout fails, not that Hybrid can never fit. The replacement model removes the console protocol at the owner's request and provides substantial implementation room without extending the reviewed flash layout. Neither model proves the size of a finished firmware. No erased-looking flash is treated as free space.

## Development completed and next gate

The [isolated source prototype](../controller/hybrid/README.md) implements mapping, profile transitions, duplicate-key handling, modifier chords, mouse clicks, failed-send retry and a validated small configuration codec. Its candidate descriptor has separate gamepad/keyboard/mouse collections. C tests pass under address/undefined-behavior sanitizers; Python independently checks descriptor sizes and configuration CRC/semantic rejection. These are local tests, not firmware, Bluetooth or Windows acceptance.

The next engineering gate is a complete minimal BLE adapter within the replacement budget, including Home+Y identity/slot behavior, followed by a one-key Hybrid proof on Linux. Then qualify iPhone/Apple TV gamepad behavior and any app-supported keyboard/mouse behavior, with Windows Xbox/XInput validation separately. Until those pass, the prototype is excluded from Studio's firmware catalog. There is no Hybrid binary to install, no receiver patch, and no claim of hardware support beyond the existing community firmware.

## Primary references

- [Pinned community implementation](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/tree/981188b7044a1e8a1315e0fee195683ee29588ee/patches/u2w): matrix scan, slot persistence, raw input and Elite report construction.
- [Latest reviewed public patch](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/commit/e3df328): newer wired behavior and measured layout. The exact full revision is retained in the private audit receipt.
- [Bluetooth SIG HOGP 1.0, sections 4.7–4.8](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HOGP_v1.0/out/en/index-en.html): report maps, references and report routing. This experiment does not require newer ISO “Hybrid Mode.”
- [Microsoft HID collections](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/hid-collections), [HID transport support](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/hid-transports) and [DirectInput/XUSB distinction](https://learn.microsoft.com/en-us/windows/win32/xinput/directinput-and-xusb-devices): Windows supports BLE HID and multiple collections; this alone does not establish Xbox-specific driver behavior.
- [Apple's Xbox controller compatibility](https://support.apple.com/en-ie/111101), [Apple TV Bluetooth accessories](https://support.apple.com/en-ca/102227) and [Game Controller APIs](https://developer.apple.com/documentation/gamecontroller): host/app qualification is separate from emitting standard reports.
