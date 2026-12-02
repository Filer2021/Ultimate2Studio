# Full Series Hybrid integration

Current generator: **0.1.1-beta.4 candidate**. It extends the profile-only bank selector to native Bluetooth Home + X/B and updates the handoff worker, so USB/receiver/native Bluetooth use one regular record. Hybrid mappings/RGB remain separate. Studio 0.4.6 is sufficient; no new management protocol, device rule or app release. [Cause, validation and hardware checklist](../../../docs/native-profile-bank-fix.md). The beta.3 artifact/source pin remains unchanged and available for rollback.

**0.1.1-beta.3** is the recommended stable beta, owner-tested on Linux and Windows with all features reported working and the lighting bug resolved. It keeps the Bluetooth selector, four host slots, remembered startup modes, standalone native DInput/Series gamepad and Studio receiver preferences. It fixes Hybrid lighting ownership and two reproduced queue/transport edge cases. [Features and setup](../../../docs/hybrid-full.md), [review and validation](../../../docs/firmware-review-0.1.1-beta.3.md). iPhone/iPad gamepad-only behavior is documented; Apple keyboard/mouse work is outside the current scope. The firmware binary and original offline manifests are unchanged by promotion.

`prepare.py` generates a separate tree from the two immutable downstream source generators; released 0.1.0-beta.3 and alpha.1 sources remain unchanged. Alpha.2 source remains pinned at its published artifact commit. Three Normal/Quick pairs, RGB, wheel and shared tuning remain. Current v6 pairing prefixes are writable; older prefixes are preserved read-only, matching the tested alpha.1 policy. Mapping wire schemas remain unchanged.

`lighting.c` loads per-profile palettes without querying or replaying a cached lighting effect. The unchanged stock LED peer owns the global effect and its persistence, matching USB/receiver controls. Studio 0.4.6 explicitly applies a requested global effect through the verified stock command. The old cached-mode byte is reused as USB-upload ownership, fencing the shared bitmap/CCCD queue until detach clears it. Rumble state is consumed before blocking motor calls so a newer callback remains queued.

The old compiler now sees one translation unit with explicit externally visible assembly/linker callback roots. The settings and Bluetooth preference saves share one journal normalizer. USB upload bookkeeping and the authenticated Bluetooth subscription queue share RAM, with a native/USB gate before queue interpretation. The runtime is **424/448 bytes**, with explicit host/target alignment and GATT/overlay offsets checked at compile time. Native Report Maps use the inactive Hybrid profile/staging area; native reload/disconnect cannot overwrite it. No stack reservation or firmware image extent is relaxed.

Four slots share a 12-byte CRC-protected subscription table at offset `0x600` in the existing ping-pong journal sectors. Each has its own MAC generation and mask. The six-byte alpha.1 Down record migrates; a mode/pairing generation change invalidates that slot's old mask. Every settings save copies the table before the commit header. IRQ callbacks only queue state; main-loop code coalesces flash saves.

The 198-byte Series map and 98-byte desktop map remain byte-identical to alpha.1. They and Xbox advertising data occupy the exact stock-zero `[0x286b0,0x28800)` tail immediately following the complete protected peer. The native SDK table changes only the same name/PnP/rumble/map pointers plus its exact Report Map length word. Native DInput's 113-byte map is padded with global-only items to 198 bytes; its report semantics remain. Standalone Series converts the stock body to the same 16-byte format used by Hybrid. The raw Elite paddle/gyro vendor report is not part of Series; native DInput retains raw extras/motion.

Build offline, outside Git checkouts:

```sh
python3 controller/hybrid/full/build.py --test-only --output /tmp/hybrid-full-tests
python3 controller/hybrid/full/build.py \
  --base /path/to/private/verified/stock.bin \
  --reference-flash /path/to/private/original-stock-flash.bin \
  --source-flash /path/to/private/current-flash.bin \
  --output /tmp/hybrid-full-build
```

Validation retains the production stock ABI, checksum, peer, stack, callback, USB gate and flash-region checks, verifies the actual 48-row Hybrid and original native GATT tables, restricts tail symbols to readonly descriptor/advertising data, and checks emitted IRQ/main-loop separation. Host tests run real generated storage/mapper/management/runtime code under ASan/UBSan, including all four slot masks, alpha.1 migration, native map ownership, receiver preferences, retries, each interrupted commit byte, and exhaustive binding validation. Simulated IO does not establish physical Windows/Linux mode switching, timing or power-loss recovery.

Credit: ClosetPie107 and contributors, MIT. Base `981188b7044a1e8a1315e0fee195683ee29588ee`; Series descriptor and rumble conversion `80fa983b7acfe44ee83dfb2a1b2adf657053edf9`. Source/patch/image hashes and immutable artifact revision accompany publication. No private backups, bindings or stock firmware are distributed.
