# Series Hybrid — 0.1.1-beta.3

Retained earlier release. **0.1.1-beta.4 is the current fully working recommended beta.** [Current details](../../../docs/native-profile-bank-fix.md).

**Subsequent known limitation:** native Bluetooth Home + X/B still uses the old Android/Bluetooth profile bank. USB/receiver profile edits do not update that bank, and its palette may appear briefly during handoff. The [beta.4 candidate](../../../docs/native-profile-bank-fix.md) addresses this without changing the beta.3 binary or its recorded test history.

**Recommended stable Beta 3. Requires Studio 0.4.6.** Owner-tested on Linux and Windows on 2 December 2026: all features reported working and the lighting bug resolved. iPhone/iPad recognize the gamepad component only; Apple keyboard/mouse support is outside the current scope and Apple TV is untested. [Setup and retained features](../../../docs/hybrid-full.md), [full code review and test evidence](../../../docs/firmware-review-0.1.1-beta.3.md). Promotion changes testing metadata only: existing users of this exact build do not need to reflash. Original offline manifests remain unchanged.

Keeps alpha.2's owner-tested Windows/Linux Series Hybrid, native XInput/DInput, four Bluetooth slots, Normal/Quick mappings, pointer/wheel, per-profile RGB palettes and shared tuning. The stock LED peer now owns the global lighting effect, matching stock USB/receiver controls, rather than Hybrid replaying a cached per-profile mode. Fences USB-upload bitmap ownership at Bluetooth detach and preserves newer rumble callbacks during stock motor calls.

Two independent target builds produced byte-identical patches and manifests. **2,417,688 simulated checks** pass under ASan/UBSan; **239 Studio tests** and retained controller regression suites pass. Main cave **12,094/12,224**, secondary **768/768**, descriptor data **332/336**, runtime **424/448**. Stack reservations, descriptor bytes, protected peer, app extent and configuration schemas remain. Offline install/rollback simulations cover original stock, the saved beta.3 source and a **synthetic alpha.2 application** over the stock reference; this last source is not a current controller read.

Public files contain downstream code/descriptor patches and build evidence. No stock firmware, full-flash backups, user mappings or pairing keys are published. Credit: ClosetPie107 and contributors, MIT, with both upstream revision pins in the manifest. Nothing is flashed automatically.
