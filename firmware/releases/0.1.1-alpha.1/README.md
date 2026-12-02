# Windows Hybrid test 2 — 0.1.1-alpha.1

**Experimental, hardware untested.** [Installation, restrictions, acceptance tests and rollback](../../../docs/windows-hybrid-test.md). Does not replace the Linux-tested beta.3 recommendation.

Built twice from the same sources: byte-identical patch and reconstructed application. **568,284** simulated-IO checks pass under AddressSanitizer/UndefinedBehaviorSanitizer; the complete existing controller suites and **222** Python tests also pass. Main cave **12,214/12,224 bytes**, secondary cave **764/768**, runtime **436/448**. Strict Series/GATT/callback/stock ABI, stack, checksums and peer guards pass. Offline sector simulations preserve all protected bytes and restore stock, the tested community Series source, and beta.3 exactly. These checks do not prove Windows driver binding, reconnect, motor behavior or physical recovery.

Only one Bluetooth personality/Down test slot. Series gamepad has no independent paddle bits; extra controls still map to keyboard/mouse/standard buttons or activate Quick Layers. Studio 0.4.4 USB configuration is retained; Bluetooth live diagnostics for this Series identity require a later app change. Native/Elite/Switch BT personalities and receiver preference UI commands are omitted in this experiment.

Credit: ClosetPie107 and contributors, MIT; immutable upstream revisions and descriptor hash are in build.json and the source documentation. Original beta.3 sources/artifacts remain unchanged. No stock image, device flash dump, mappings, diagnostics or bonding keys are included here.
