# Hardware identification and flash layout

The development unit is the Xbox-layout 8BitDo Ultimate 2 Wireless. It has L4, R4, PL and PR, three profile LEDs, a USB-C port and a Bluetooth/2.4 GHz selector. The upstream controller patch targets the Telink TLSR8258. Upstream identifies a RISC-V peer image in the application and reports evidence for a WCH CH32X035. The package marking and programming pads on this specific unit have yet to be verified.

| Identifier | Interpretation |
| --- | --- |
| USB 2dc8:310b | Shared XInput endpoint. The directly wired controller replied as logical 0x6012. The active 2.4 GHz receiver on this unit also enumerated as USB 2dc8:310b, replied as logical 0x6013, and supplied downstream controller status in the pad query. |
| USB 2dc8:6013 | Receiver configuration and status endpoint. It can remain present with its controller off. The controller-behind-receiver query supplies separate pad firmware and battery values when answered. |
| USB 2dc8:6012 | DInput identity can occur across transports. Confirm a compatible config descriptor before offering stock configuration. |
| USB 2dc8:3208 | Bootloader candidate. Studio requires identify response 0x6012 and the pinned bootloader hash. |
| Logical PID 0x6011 | Different Ultimate 2 Bluetooth target. Its receiver tools are excluded from Studio. |

A normal version query can return v1.10 for stock or patched firmware. The boot-mode application SHA-256 identifies the installed distribution. The independent runtime dimensions are physical link, input protocol, active profile and Bluetooth slot. An XInput configuration record identifies the Windows/XInput configuration bank. It does not identify a BLE pairing slot.

## Telink flash research

Addresses use half-open intervals. Sources are the pinned [bootloader helpers](../controller/upstream/tools/u2w_boot.py), [controller flasher](../controller/upstream/tools/flash.py) and [upstream controller notes](../controller/upstream/README.md).

| Region | Size or use | Studio behavior |
| --- | --- | --- |
| 0x00000–0x05000 | Bootloader, 20 KiB | Check SHA-256 against the upstream constant and preserve |
| 0x05000–0x28800 | Stock application, 0x23800 bytes (145,408) | Exact v1.10 hash is required as the base. Validate Telink checksums, patch section boundaries and embedded peer image. |
| 0x28800–0x29000 | Tail of the final 4 KiB erase sector | Require 0xff throughout before erasure and after programming |
| 0x2b000 and 0x2c000 sectors | Community bond and mode persistence | Preserve |
| 0x31000–0x31034 | Update metadata | Validate idle status and CRC through upstream helper |
| Other flash through 0x80000 | Includes device-specific and unmapped data | Capture in full backup and preserve |

The stock application SHA-256 is `43d8cd222586f8a118d867cb60b0711dee504aed1354d548958d0e985dac30e7`. Bootloader SHA-256 is `faab5fff75e88556749d15980f84926592fc04329da2866e9af36919af529fa5`. For patching, upstream specifies both hook addresses and code caves. Free space suitable for expanded configuration storage has not been established. Calibration, factory records and pairing material require further mapping before extending persistence.
