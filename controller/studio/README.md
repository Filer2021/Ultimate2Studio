# Studio controller firmware

> Historical research. The owner has discontinued custom Studio firmware development and chosen stock/community firmware with Studio as a configuration utility. These proposals are not current application features.

The first experimental milestone adds management protocol v1 and a saved 2.4 GHz startup-mode preference to the Ultimate 2 Wireless community firmware. It supports direct USB XInput and the community wired DInput interface. Both BLE variants build, with the Switch 2 variant intended for the development unit's first trial. Hardware acceptance is pending.

Hybrid Input, extra profile banks, Bluetooth management, receiver management and live mode switching remain later milestones. The Wireless receiver is unchanged. The normal reported stock base version remains v1.10; the new identity separately reports Studio 0.1.0-dev.1, the BLE variant, source build ID and capabilities.

## Source and build

`../upstream` stays at community revision `981188b7044a1e8a1315e0fee195683ee29588ee`. `upstream.patch` contains the integration changes. Original Studio C sources live beside it. The builder exports that exact upstream Git revision into a new private directory, applies the overlay without fuzzy matching and compiles there. Public submodule URLs continue to resolve to the original full upstream history.

Use Python 3.12 or newer, Git, patch, a host C compiler with AddressSanitizer/UndefinedBehaviorSanitizer, and the [pinned TC32 toolchain](../../docs/architecture.md#reproduce-this-baseline). It needs your verified Wireless stock v1.10 application backup or official .dat. It does not access hardware.

```sh
TC32_BIN="$HOME/.local/opt/ultimate2-tc32/bin" \
  .venv/bin/python controller/studio/build.py \
  --base /absolute/path/to/private/stock.bin \
  --output "$HOME/.local/share/ultimate2-studio/builds/studio-0.1.0-dev.1-switch2"
```

Use `--variant switch1` and a different new output directory for the alternate BLE build. Output directories must be outside Git checkouts and must not already exist. `--test-only` runs C tests without stock bytes or the TC32 toolchain. `scripts/test-controller` includes those tests for both variants.

Output includes `build.json`, the original-code-only JSON patch, test executable, ELF/disassembly and a locally derived application image. Keep the directory so Studio can identify this build on later installations. Studio reads `builds/*/build.json` under its private data directory. **Firmware → Custom → Reload local development builds** discovers them. Local builds are separate from published releases and use the same backup, dry-run and physical-write confirmation. This builder does not publish a release.

The eight-byte build ID is the first eight bytes of SHA-256 over the pinned revision, BLE variant and named Studio build inputs. It identifies the source configuration. `build.json` records the full source hash, compiler identity, patch hash and complete application hash. A live identity response is distinct from the app's independent whole-application hash check.

## Protocol v1

Reports have exactly 64 bytes including the report ID. Requests use report 0x81, replies report 0x02. Multi-byte integers are little-endian. The namespace does not overlap stock 0x04/0x05 commands.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 1 | HID report ID, 0x81 request / 0x02 reply |
| 1 | 3 | ASCII `U2S` |
| 4 | 1 | Protocol version, 1 |
| 5 | 1 | Command |
| 6 | 1 | Transaction token echoed in the reply |
| 7 | 1 | Payload length, 0–53 |
| 8 | 1 | Request reserved zero / reply status |
| 9 | 53 | Payload followed by zero padding |
| 62 | 2 | CRC-16/CCITT-FALSE over bytes 0–61, init 0xffff, polynomial 0x1021 |

CRC detects damaged packets; it does not authenticate the host. Packets outside the namespace pass to the original handlers. Short namespaced packets are consumed without a reply or write. Other packets require exact size, CRC, supported version, zero reserved fields/padding and exact command lengths before any save.

| Command | Request | Successful reply |
| --- | --- | --- |
| 1, identity | Empty | Model byte 1 (Wireless), major/minor/patch/development bytes, BLE variant 1 or 2, capability byte, eight-byte build ID; 15 bytes total |
| 2, get saved 2.4 GHz mode | Empty | One mode byte |
| 3, set saved 2.4 GHz mode | Expected old mode, new mode | One byte containing the read-back saved mode |

Modes are 0 XInput, 1 DInput and 2 Switch. Hybrid is not advertised. Capability bits are 0x01 wired XInput management, 0x02 wired DInput management, 0x04 get preference and 0x08 set preference. No receiver or Bluetooth management capability is claimed.

Statuses are 0 success, 1 unsupported version, 2 invalid length/reserved data, 3 unsupported command, 4 invalid mode, 5 stale expected mode, 6 failed save/readback and 7 invalid CRC. Failed set replies can include the readable mode. The host treats nonzero status as failure and requires another read. It never automatically retries a durable write.

## Dispatch and persistence

The pinned XInput configuration has 64-byte IN endpoint 0x83 and OUT 0x06. The vendor IRQ route at 0x13b52 calls `stock_usb_aux_out` (0x10c04), followed by the stock config dispatcher (0x11fd8). The overlay hooks the first call with its intact buffer and length, consumes Studio packets and preserves the stock fallback. Replies use the stock config sender at 0x10f68.

Wired DInput has 64-byte IN endpoint 0x84 and OUT 0x05. Its descriptor already includes the vendor report IDs. The community `s2_usb_out_hook` at 0x13b0e now checks Studio packets before stock processing and rumble. Replies use the existing endpoint-4 sender, which can be busy with gamepad reports; unanswered reads can be repeated. Physical timing needs testing.

The sole new allowed flash section is `.hook_studio_config_out` at 0x13b52, four bytes. Its original instruction is checked during the build. Studio's layout adapter allows only that extra call site. Existing section bounds, stock fingerprints, checksums and peer-image checks remain enforced. The main cave remains within 0xa040–0xd000. No BSS or persistent RAM allocation is added.

The set command uses `s2_cfg_load_bt` and `s2_cfg_save_bt`, changing only `S2_CFG_24G_MASK`. It retains Bluetooth mode/slot fields, all four bonds, per-slot MAC generations and last-slot preferences. An unchanged mode avoids a save. The existing alternating v6 journal and verify-before-select behavior remain in use. The command does not change the active USB mode or force reconnection. The existing 2.4 GHz startup hook reads the preference on the next start.

## First hardware acceptance

1. Select the local experimental Switch 2 build in Studio. Enter the bootloader and run **Back up and validate**. Review the fresh backup, source/target hashes and changed sectors. This step only reads hardware.
2. Install after the owner explicitly approves the physical-write confirmation. Wait for full verification, then power-cycle and reconnect normally by USB.
3. In Connectivity, choose **Read Studio firmware preferences**. Confirm version, variant, build ID and the existing mode. Recheck profile reads, RGB, inputs and rumble.
4. Confirm saving a different next 2.4 GHz mode. Check readback, unplug USB, select 2.4 GHz and power-cycle with Home alone. Verify the requested mode and buttons. Reconnect USB, read it again and restore the preferred mode.
5. Repeat read-only checks with wired DInput (B during USB insertion), including with the idle receiver plugged in. Check existing stock commands, Bluetooth slots/bonds and normal receiver behavior.

Host tests simulate a torn journal write. Deliberate hardware interruption during flash or preference saves is outside this trial. Record observed results before publishing firmware as tested. Hybrid development next needs a code-space/storage plan, descriptors and key-release behavior before broader wireless work.
