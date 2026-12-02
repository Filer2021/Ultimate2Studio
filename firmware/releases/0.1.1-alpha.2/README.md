# Full Series Hybrid — 0.1.1-alpha.2

**Experimental full candidate, hardware acceptance pending. Requires Studio 0.4.5.** [Features, limits, installation and per-host test plan](../../../docs/hybrid-full.md).

Restores four slots, Home + X/B, remembered mode/slot and receiver preference controls around the alpha.1 Series Hybrid implementation. Profiles, Quick Layers, RGB, pointer/wheel and shared tuning remain. The Series report carries standard Xbox controls; raw extras/motion remain in native DInput. Pre-v6 pairing prefixes are preserved read-only, as in alpha.1.

Two independent target builds produced identical patch/application hashes. **2,411,625 simulated-IO checks** pass with ASan/UBSan; Studio has **228 passing Python tests**, and existing controller suites pass. Runtime **424/448** bytes; main cave **12,216/12,224**, secondary **768/768**, tail descriptor data **332/336**. Original image extent, IRQ stack and 1,568-byte supervisor allowance remain. Strict Hybrid/native GATT, tail/peer, callback, USB and stock-ABI checks pass. Offline installation/rollback simulations recover exact stock, community Series and beta.3 source images while preserving protected bytes. These are offline checks, not physical Windows/Linux qualification of alpha.2.

Alpha.1 core input/reconnect/rumble success on the owner's Windows laptop and core input/rumble/Minus/Plus on Manjaro support this candidate's protocol baseline; restored modes/slots still require physical testing. Native Series needs a fresh pairing. Configuration schemas remain unchanged, and alpha.1 Down-slot subscriptions migrate. Nothing flashes automatically.

Credit: ClosetPie107 and contributors, MIT. Build provenance records both immutable upstream revisions. Public files contain code/descriptor patches and validation metadata, not stock firmware, private configurations or pairing keys.
