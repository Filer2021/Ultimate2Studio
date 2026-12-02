# Isolated Windows Hybrid experiment

**0.1.1-alpha.1** is a separate offline-validated test image. It retains the existing mapper, Quick Layers, three RGB profiles, pointer/wheel and USB configuration while replacing the older Bluetooth gamepad format with the community's Windows-tested **Series** descriptor. It queues authenticated per-pairing CCCDs into a small journal sidecar to test bonded reconnect. **The owner confirms the core Windows gamepad/keyboard/mouse/reconnect/rumble path on one laptop; Linux regression and full feature coverage remain pending.** Production beta.3 sources are unchanged.

Read the [test restrictions, installation, backup/rollback and Windows checklist](../../../docs/windows-hybrid-test.md) before installing. In particular, this image offers one BT personality in the Down host slot, no independent gamepad paddle bits, and no receiver preference commands. Physical extras remain usable for keyboard/mouse/standard gamepad remaps and Quick Layers.

## Reproduce offline

Initialize the pinned submodule and install the existing TC32 toolchain/development dependencies. Outputs must go to a new private directory outside Git checkouts. The builder never opens hardware.

```sh
python3 controller/hybrid/windows/build.py --test-only --output /tmp/hybrid-windows-tests
python3 controller/hybrid/windows/build.py \
  --base /path/to/private/verified/stock.bin \
  --reference-flash /path/to/private/verified/original-stock-flash.bin \
  --source-flash /path/to/private/verified/current-flash.bin \
  --output /tmp/hybrid-windows-build
```

`--reference-flash` and repeatable `--source-flash` are optional offline sector/rollback simulations, never programming commands. An installable `build.json` and versioned patch are emitted only after host tests, target compilation and validation pass. The unvalidated candidate stays separate on failure.

The test harness executes the real generated mapper/runtime/storage with AddressSanitizer/UndefinedBehaviorSanitizer, includes the existing suite with explicit test-personality ABI adaptations, and adds reconnect, authenticated/unauthenticated writes, independent suspend controls, flash retries, sequence wrap, corrupt sidecar, generation change, unsupported prefix and every-byte interrupted journal saves. These are simulated-IO tests, not Windows driver or physical power-loss acceptance.

`validate.py` runs the existing flash/stack/checksum/peer/stock-ABI guards and a new **strict 48-attribute GATT comparison**: only the intended PnP/Series map/16-byte body, separate desktop control and five exact CCCD callbacks may differ. It checks the emitted callback call graph for RAM-only interrupt work. The target compiler also asserts the exact **436/448-byte runtime** and GATT field offsets; existing 600-byte frame limit, IRQ stack and 1,568-byte supervisor allowance remain.

`subscriptions-storage.inc` stores six bytes at offset `0x600` of the **existing** `0x2b000`/`0x2c000` ping-pong sectors. Settings CRC/schema remain unchanged. Settings/BT saves copy the sidecar; the commit header is written last. Writes are coalesced in the main loop, duplicate subscriptions avoid flash writes, and re-pair generation invalidates old subscriptions. No new flash sectors are allocated.

The base integration is pinned to `981188b7044a1e8a1315e0fee195683ee29588ee`. `series-map.hex` is the exact 198-byte Series descriptor from [ClosetPie107 and contributors' revision 80fa983b7ac](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/tree/80fa983b7acfe44ee83dfb2a1b2adf657053edf9) (full revision is recorded in build metadata). Descriptor SHA-256: `ed6f0bdd7b7646ccd67048596b986c3a2f93262a736596052d4df4d243452a38`. Code/descriptor attribution and the [upstream MIT license](../../upstream/LICENSE) are retained. Our Series packer takes Share from the **mapped** Square button rather than bypassing Hybrid mappings with raw state.

## Earlier size probe

`probe.py` remains a non-installable **historical size experiment** for the 219-byte Elite-modern format (`045e:0b22`) while keeping the other BT personalities. It measured 12,436/12,224 main-cave bytes, before reconnect handling, and deleted its patch output. Its pinned input is the upstream revision above, `patches/u2w/elite.c` SHA-256 `275533bd74bede1c2294eb6551140f2a51f002959eb3e6172bebcf19eb1bb2ef`. This result motivated the smaller, isolated **Series** test; it is not the build command for the current candidate.
