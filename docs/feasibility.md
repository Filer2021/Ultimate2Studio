# Full firmware feasibility review

> Historical research. The owner has discontinued custom Studio firmware development and chosen stock/community firmware with Studio as a configuration utility. These proposals are not current application features.

The later [focused Bluetooth Hybrid review](bluetooth-hybrid.md) reopens only four keyboard/mouse assignments and three mapping profiles. The full feature set assessed below remains outside active scope.

Reviewed 2026-11-30 against both project briefs and the owner's later clarifications. This review performed source inspection, standards research and offline analysis of the existing private backup and official receiver image. It did not send device commands, change modes, flash either device, or update the pinned firmware source.

## Decision

The central design is technically credible: proportional gamepad input plus independently mapped keyboard keys, saved on the device and usable with Studio closed. There is no identified missing sensor, button signal or basic USB/BLE hardware feature that rules it out.

The complete requested product is **not yet demonstrated feasible on this exact controller/receiver pair while preserving every existing feature**. In particular, 2.4 GHz Hybrid, management in every receiver personality, executable code space, safe profile storage and the secondary MCU interface remain engineering gates. Because 2.4 GHz and Bluetooth are the owner's main use cases, USB success alone is insufficient to approve the full architecture. Keep experimental installation on hold while these gates are addressed.

The implementation presently extends proprietary stock firmware using original open-source patches. We do not have the manufacturer's complete application source, radio protocol source or secondary MCU source. A fully rewritten firmware preserving all stock functions would be a substantially larger undertaking than maintaining modular patches.

## Evidence and findings

### Controller resources and input access

The community target is Telink TLSR8258; Telink documents a 32-bit MCU, up to 48 MHz, 64 KiB SRAM and a 512 KiB variant matching this unit's complete backup size. Chip capacity is not the same as available RAM or safe free flash in the existing application. Stack usage, radio deadlines and power behavior need measurement. The cost of a small key mapper is modest in principle, but this review does not establish latency or battery-life parity.

All four extra buttons already arrive independently through the receiver's DInput mode on the owner's unit. Upstream also accesses raw and processed button words, separate analog sticks/triggers and IMU data. That supports a path to keyboard-only assignments without converting analog axes to digital keys. The mapper must use physical state before stock remapping and suppress the assigned button's gamepad contribution at the appropriate stage; a post-mapping gamepad report cannot distinguish two physical buttons assigned to the same output.

The application contains a separate RISC-V peer image, with upstream evidence pointing to WCH CH32X035. Its exact package marking on this unit remains unverified. Full independent settings banks may require understanding which configuration and peripheral operations the Telink delegates to that peer. Preserve its firmware during initial work; do not assume that controlling USB/BLE means every peripheral behavior is freely replaceable.

### USB Hybrid is strongly supported by the existing design

Offline parsing of the owner's exact stock v1.10 image confirms that its XInput USB personality already has three interfaces:

| Interface | Function | Endpoints |
| --- | --- | --- |
| 0 | XInput, vendor class ff/5d/01 | 0x84 IN, 0x05 OUT |
| 1 | HID keyboard, consumer controls and mouse | 0x82 IN, 16-byte maximum packet |
| 2 | Vendor configuration | 0x83 IN, 0x06 OUT, 64-byte packets |

The 166-byte secondary HID report descriptor at controller flash 0x1bb14 declares keyboard report ID 1 with 64 input bits, consumer report ID 2 with 16 input bits, and mouse report ID 3 with 56 input bits. The keyboard includes modifiers and six ordinary key slots. Four extra buttons each assigned one key fit this report structure. Later mapping of many buttons simultaneously may require a larger rollover format and host cache handling.

This is positive evidence that a new USB endpoint is not inherently required for the initial Hybrid design. We still need to implement and test report production, releases, input suppression, rumble coexistence and Windows binding. A declared keyboard interface does not prove it currently produces usable keyboard input. Ordinary XInput must continue to emit no custom keyboard input, preserving the existing fallback behavior.

### Bluetooth Hybrid and management are architecturally supported

Bluetooth SIG HOGP supports multiple report types and composite HID arrangements, plus other GATT services on the same peripheral. Telink's official BLE sample includes a keyboard report map, modifier/key reports and report characteristics. The community firmware already replaces GATT tables and provides an Xbox-like BLE report path.

These facts support implementing a separate Hybrid BLE personality with gamepad and keyboard reports, and an independent configuration GATT service. They do not prove that Windows' Xbox-specific driver, Apple GameController, Android and every game will accept the same modified report map. Generic BLE HID gamepad support is not equivalent to native XInput recognition. Preserve the existing Xbox Elite and stock BLE modes, use appropriate identities/service-change handling and qualify hosts separately. Studio Bluetooth access would initially mean a controller connected to that Studio host; access to a controller actively connected to another phone or console is a separate topology question.

Bluetooth on this controller is BLE. Bluetooth Classic/BR-EDR support, including native original Switch console Bluetooth behavior, cannot be added through software to this radio. Existing Switch 2 BLE work is a separate protocol and can remain an optional mode. This project's Hybrid means gamepad plus keyboard; it does not require the newer HOGP specification's unrelated ISO transport feature also called Hybrid Operation.

### 2.4 GHz is promising, but remains the main unresolved product requirement

The exact official Wireless receiver v1.06 DAT was downloaded privately and checked against SHA-256 `1018a299f3662098fcd7d2a71789d1290bb7603dd1998fe03759c5643cd05401`. Its 40,448-byte application is a readable Telink image. This is independent evidence about the Wireless receiver, not the upstream Ultimate 2 Bluetooth/JieLi receiver patch.

Its XInput configuration at receiver flash 0xded8 already contains the same three interface roles and endpoints as the controller. Its 166-byte keyboard/consumer/mouse descriptor at 0xe214 is byte-identical to the controller's descriptor. Therefore the receiver's USB side is already structurally capable of presenting a keyboard alongside XInput. The actual receiver's chip marking, complete installed image, bootloader and board recovery are still unverified on the owner's device.

The unresolved part is the radio-to-USB pipeline:

- Determine whether an existing radio message already carries keyboard input and can be reused with a controller-only patch.
- Otherwise determine whether the receiver can translate existing raw button/gamepad packets, or needs an explicit new keyboard-state message and coordinated firmware changes.
- Keep gamepad axes/triggers proportional and retain rumble in both directions.
- Establish how each side knows the current mapping/profile, including reconnect synchronization.
- Ensure the receiver emits an all-keys-up report after radio timeout, because it remains USB-connected when the controller powers off. Controller-side release code alone cannot cover a sudden loss of radio or power.

Existing DInput delivery of all extras and IMU data proves that useful state crosses the link, not that XInput uses the same packet layout or that arbitrary keyboard messages can be forwarded today.

Management forwarding is a separate task. Published reverse engineering identifies a receiver filter for stock frames beginning `81 04`; our new wired `81 U2S` namespace is not automatically forwarded by that path. A future radio adapter might encapsulate bounded management commands in a reviewed existing route, or require receiver changes. DInput on the receiver currently lacks the configuration reports, so its USB descriptor/dispatch must also be addressed. Exposing a keyboard does not by itself solve configuration in every mode.

Newer public work documents bootloader fingerprints, absolute reads, staged-update geometry and unchanged-image boot round trips on other Wireless receivers. It makes the research path more concrete. That work explicitly leaves first firmware writes, pending-copy recovery and power-loss recovery unqualified. It does not establish safe custom firmware installation or hardware recovery on this owner's receiver.

### Memory is a real constraint, but the 204-byte figure is not total chip capacity

| Build | Main cave used / limit | Main cave remaining |
| --- | ---: | ---: |
| Pinned community Switch 2 | 11,476 / 12,224 | 748 bytes |
| Studio 0.1.0-dev.1 Switch 2 | 12,020 / 12,224 | 204 bytes |
| Studio 0.1.0-dev.1 alternate Switch 1 BLE | 8,432 / 12,224 | 3,792 bytes |
| Latest upstream Switch 2 public patch, 3deb4349 | 10,848 / 12,224 | 1,376 bytes |

Both current Studio variants also use 760/768 bytes in the separate Elite cave. The latest upstream has reclaimed 628 main-cave bytes relative to our pinned baseline through changes including UUID and reply-path deduplication. That latest image was inspected remotely, not integrated, rebuilt or tested here; its remaining space cannot be quoted as the budget of our combined future build.

We cannot keep appending a full profile engine, BLE management, keyboard logic and larger tables into the current Switch 2 cave. A safe plan needs optimization, a verified additional code region, or a more substantial firmware restructuring. Choosing a build that removes a requested existing mode is a product tradeoff, not proof that the original preserve-everything requirement has been met.

The private historical flash dump has erased-looking regions, including 0x56000–0x6e000. This is **not** a free-space declaration. Published update research identifies 0x32000–0x56000 as controller update staging, and the historical dump contains data there. Upstream also reserves Bluetooth sectors starting at 0x6e000, 0x70000, 0x72000 and 0x74000. Any new code or storage region must be checked against all readers/writers, boot copying, stock upgrades, calibration and peer loading. Our current flasher deliberately rejects unreviewed region changes.

### Expanded profiles are plausible, with storage and peripheral work still needed

Twelve connection/mode banks of the existing three-profile, 1,592-byte record total 19,104 bytes before keyboard data, metadata and redundant storage. This is a sizing example, not a proposed safe allocation or a requirement to duplicate whole records. Sparse overrides/shared settings can reduce it. Load only the active bank into RAM; the firmware need not keep all 36 profiles resident.

The physical button and three LEDs already exist. Selecting a bank by connection/mode and remembering its active slot has no apparent hardware obstacle. We still need to establish how to apply every setting to the original input/peripheral pipeline without committing the old stock record on every profile switch. The format needs a version, CRC, interruption-safe commit, migration, default/no-custom state and wear control. Calibration and bonds stay separate. Mouse-button output is a small HID extension in principle, with the same transport and host qualification requirements.

### Host and recovery limits apply independently of firmware correctness

Firmware can emit valid gamepad and keyboard reports without a background daemon. It cannot force a game to handle both simultaneously or make an unsupported console/platform accept a new identity. Bluetooth Xbox-compatible input is not literally the USB XInput protocol. Standard key codes also do not guarantee identical text across keyboard layouts. Scope releases by verified host/mode combinations.

Key releases on planned transitions can be sent before changing profiles/modes or sleeping. No device can transmit after its power has already disappeared; disconnect cleanup and, for 2.4 GHz, receiver-side timeout behavior must handle that case. Absolute prevention of stuck keys in every host/game failure is not a firmware-only guarantee.

The controller's known USB bootloader provides a useful application recovery route. It does not prove recovery after bootloader corruption, damaged metadata, a secondary-MCU failure or receiver corruption. Physical SWS programming pads and electrical recovery on these boards are not established.

## Gates before committing to the full implementation

1. **Code/RAM/storage plan.** Review newer upstream optimizations; identify an executable expansion route and safe persistent regions; account for boot/checksum/flasher/restore changes and stack use. Preserve peer, calibration, bonds and stock recovery.
2. **Receiver path.** Trace keyboard output and radio dispatch in the exact Wireless image. Decide whether the stock keyboard route is reusable or coordinated patches are necessary. Obtain exact device identity/backup/recovery evidence before any receiver write.
3. **BLE host proof.** Prepare a minimal gamepad-plus-one-key prototype and configuration characteristic. Later, with explicit approval, test analog input, rumble, press/release, pairing/cache behavior and Studio access on target hosts. Protocol support alone cannot close this gate.
4. **End-to-end wireless proof.** Later test one 2.4 GHz key with Studio closed, analog input and rumble active, then controller power-off, radio loss and reconnect. This is the decisive proof for the owner's primary transport.
5. **Profile/peripheral proof.** Test one independent bank change and persistence, including RGB, sticks/triggers, profile LEDs and bond retention, before scaling to 36 supported profiles.

The small USB management build remains an experimental foundation artifact. Its successful build/tests do not close these full-product gates, and installing it is not required for the next static receiver/memory research.

## Replacement application alternative

The owner raised a replacement firmware design after this review. It is a credible direction to investigate; it has not been selected for implementation or approved for hardware installation.

The 204-byte limit belongs to the current main patch cave. A replacement application would own its linked code, data and runtime layout instead of inserting additions into that cave. This can provide a substantially larger usable budget. It does not turn the complete 512 KiB into application space: bootloader constraints, the peer image, radio libraries, retained RAM, calibration, settings and any update staging still need a deliberate layout and measured budget.

Replacing the application does not require erasing the existing bootloader. Initially preserve the known bootloader, factory/calibration material and secondary MCU firmware, then produce an application that follows the existing boot handoff and image-validation rules. Modified applications have already booted on this unit, but a new SDK application's startup format and handoff have not been demonstrated. Our present installer deliberately accepts only reviewed images and regions; it must not be used to force an unreviewed native image onto the board.

We would not need to implement every protocol layer from zero. Telink publishes startup code, peripheral/USB drivers, BLE examples and generic proprietary-radio examples. Its SDK also includes precompiled radio/stack archives, so an original application built with that SDK is not automatically an entirely source-available radio stack. Existing MIT community report encoders and protocol research can inform compatible gamepad personalities. The exact chip family, SRAM configuration, SDK/toolchain version and component licenses need verification before selecting a native target.

The board-level difficulty remains separate from the memory improvement:

| Hardware/function | Replacement firmware investigation |
| --- | --- |
| Buttons and mode/profile switches | Map matrix/GPIO wiring, debounce, wake signals and any mechanically implemented behavior. Existing Telink matrix calls provide a starting point. |
| Sticks, triggers and motion | Identify sensor parts, signal paths, ADC/I2C/SPI ownership, filtering and calibration. Receiving processed values today is not a complete native driver. |
| RGB, profile/status LEDs and rumble | Determine which MCU or driver drives each output. Reimplement its driver or use a verified peer command interface. |
| Battery, charging and dock | Identify charger/protection circuitry, status/enable signals, dock detection and ownership of dock LEDs. A resistor-set charging current or a power-only dock is not made programmable by replacing the main MCU firmware. |
| Secondary MCU | Upstream points to WCH CH32X035, with a public SDK and a separate debug interface. Confirm this unit's marking, UART protocol, firmware loading and recovery before considering its replacement. A Telink flash backup is not proof of complete backup/recovery for every chip on the board. |
| 2.4 GHz receiver | A separate firmware target. Retain compatibility by understanding the stock radio protocol, or design a new protocol with matching applications on both ends. |

A staged replacement is possible in principle: first own the Telink application while keeping a verified interface to the existing peer; then consider replacing peer firmware if that interface cannot expose the required hardware control. Full ownership of both programmable controllers would require additional wiring, driver and recovery work. Which functions can be reached through the existing peer protocol remains unproven.

If we replace both controller and receiver applications, we can design our own 2.4 GHz packets rather than reproduce every detail of the vendor's radio protocol. That would require a reliable pairing, delivery, loss/reconnect, security, power and key-release design, and it would not automatically interoperate with an unmodified stock receiver. BLE and host USB protocols would still follow their respective standards. Charging circuitry, mechanical stops and physically unavailable signals remain hardware constraints regardless of firmware architecture.

The first native-firmware milestone should therefore be a verified hardware ownership map and independent recovery paths, followed by a minimal USB application controlling a known LED and reading raw inputs. Keep original firmware recoverable while bringing up the peer, power management, BLE and receiver in separate steps. No bootloader replacement or peer/receiver write is needed for the next source and board-mapping investigation.

Additional references: [Telink startup and chip-specific memory configuration](https://doc.telink-semi.cn/doc/en/software/res/sdk/ble/tc_ble_en/tc_ble_single_connection_en/), [official generic 2.4 GHz TX/RX example](https://github.com/telink-semi/tc_ble_single_sdk/blob/78f5e28b85dc6dcdc37f1904364a1203c97b7dfc/tc_ble_single_sdk/vendor/ble_slave_2_4g/2_4g_test/app_gen_fsk_stx2rx.c), [SDK source and binary archives](https://github.com/telink-semi/tc_ble_single_sdk/tree/78f5e28b85dc6dcdc37f1904364a1203c97b7dfc/tc_ble_single_sdk/proj_lib), [WCH CH32X035 hardware resources](https://www.wch-ic.com/products/CH32X035.html), and [the model-specific 8BitDo manual](https://manual.8bitdo.com/Manuals/ultimate-2-wireless-controller/file/Ultimate-2-Wireless-Controller-EN.pdf). These establish available building blocks and product functions, not the wiring of the owner's board.

## Sources inspected

- [Telink TLSR825x product specifications](https://www.telink-semi.com/products/bluetooth-le/tlsr825x) and [TLSR8258 USB API guide](https://wiki.telink-semi.cn/tools_and_sdk/Driver/doc/kite/html/md__project_1__table_of__content_18__t_s_i__u_s_b__features.html).
- [Official Telink BLE keyboard sample](https://github.com/telink-semi/tc_ble_single_sdk/blob/78f5e28b85dc6dcdc37f1904364a1203c97b7dfc/tc_ble_single_sdk/vendor/ble_sample/app_att.c).
- [Bluetooth SIG HOGP v1.0](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HOGP_v1.0/out/en/index-en.html), sections 2.2, 2.5 and 4.8.
- [Community controller sources](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/tree/981188b7044a1e8a1315e0fee195683ee29588ee/patches/u2w) and [latest inspected Switch 2 patch](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/blob/3deb4349a7db174f86aff6aedbcde5066bd82832/dist/u2w-v1.10-switch2.patch.json).
- [Ultimate 2 protocol reverse engineering](https://github.com/ascendedent/8bitdo-Linux-Software/blob/ca71e01ad7316c61d2162fc92a63e8cb6f7d01ff/docs/firmware.md), distinguishing the Ultimate 2 section from earlier Ultimate 2C findings.
- [Wireless receiver recovery research](https://github.com/trevor-scheer/8bitdo-deck/blob/1c67127a5ac28abc142e30ebcef3af35a60d522a/docs/receiver-recovery.md) and [controller/radio update layout](https://github.com/trevor-scheer/8bitdo-deck/blob/1c67127a5ac28abc142e30ebcef3af35a60d522a/docs/devices/ultimate2-wireless.md).
- [Microsoft XUSB interface description](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-xusbi/08338996-1827-4cf7-becd-359eb71e5926), [Linux HID report documentation](https://docs.kernel.org/hid/hidintro.html), and [Apple keyboard input API](https://developer.apple.com/documentation/gamecontroller/gckeyboard).

Local evidence: exact stock backup, Studio build manifests and private downloaded receiver artifact. Only structural findings and public hashes appear here; no stock firmware bytes, pairing secrets or unique device identifiers are published.
