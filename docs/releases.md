# Project and firmware distribution

## Local Studio 0.3.7 / Hybrid beta.1

The first beta candidate retains the alpha.9 feature set and every input/connection mode. Shared CRC code and identical GATT name/idle data recover 80 bytes. The journal remains schema 5, Bluetooth values/report maps remain equivalent to alpha.9 and pairing identity is retained. The existing development byte uses its high bit for beta stage; Studio 0.3.7 and both local/GitHub catalog readers recognize beta versions. The public patch/provenance are prepared locally; publication remains pending authenticated access.

Hybrid Settings is now feature-first with a Normal/held second row for mapping categories. Profiles holds startup and Quick-copy options. No third row of nested mapping tabs remains. Gyro and stock tuning parity are explicitly unavailable; a tested gyro core is kept separately as unintegrated research. It requires 366 bytes before integration, versus 94 bytes free. The owner chose retaining working modes over gyro. No firmware/settings were installed or changed by the agent.

## Local Studio 0.3.6 / Hybrid alpha.9

Hybrid Settings now uses Customize's profile-card/tab arrangement, with Reload/Import/Export at the top and draft status/Save at the bottom. Reconnect and review reads and compares the saved baseline before offering to save a retained draft. Both RGB editors support filling either or both rings, followed by individual LED edits. These application changes also work with alpha.8.

Alpha.9 fixes the USB handoff eligibility check so Hybrid RGB cannot overwrite a wired profile while enumeration is complete but the stock active flag is still catching up. Bluetooth maps/identity, rumble and schema 5 remain intact; upgrading from alpha.8 does not intentionally invalidate pairing. The compiled patch and sanitized provenance are prepared locally after matching independent builds. Physical USB handoff acceptance and authenticated GitHub publication remain pending.

## Local Studio 0.3.5 / Hybrid alpha.8

This experimental release adds per-profile Hybrid lighting and replaces Home+Y's native gamepad identity with a two-service Elite-compatible Hybrid. Keyboard/mouse and the gamepad use separate report maps; Report 3 provides the Elite rumble payload and Studio sends an explicit stop. Native Home+B, community Home+X, receiver operation and alpha.7's unified USB bank are retained. The Default profile packet now initializes previously stale gyro/RGB fields and sends explicit factory teal/pink Dynamic colors, bypassing the LED peer's saved palette fallback. The old Android settings bank is preserved because it remains data used by Bluetooth.

Quick Layers keep their profile's lighting; the existing LED processor persists animation commands, so an animation change on every hold/release is not offered. Schema 5 migrates existing mappings/bonds on changed saves and stores three RGB records. Use a complete pre-install backup for an old-alpha settings restore. The private developer tracing service is removed to recover space; regular Controller diagnostics remain. This is prepared locally with offline validation and requires fresh Hybrid discovery/pairing and physical qualification. GitHub publication remains pending authenticated access.

## Local Studio 0.3.4 / Hybrid alpha.7

Studio now selects the loaded settings bank explicitly before stock profile commits and refuses an unacknowledged selection. The stock protocol's separate read-bank and commit-bank choices could otherwise save a BT-side draft into the Windows bank while RAM readback appeared correct. A two-bank simulated device checks that deleting a profile preserves the other bank. Lighting confirmation polls the LED peer briefly without resending writes; deleting an unchanged-theme profile no longer reapplies its animation unnecessarily.

Alpha.7 uses the existing USB/2.4G (Windows) record for configured USB in either rear-switch position, including hot-plug. It restores the physical wireless bank after unplugging and does not change power-only charging, BLE identity or the rumble format. Old BT-side profiles remain stored, with no automatic merge or deletion. Moving the switch may still cause the stock reconnect. Three exact profile call sites require Studio 0.3.4's installer allowlist. Source, compiled patch and sanitized provenance are prepared locally; publishing remains pending authenticated GitHub access. Hardware validation is pending, and no installation or settings write was performed by the agent.

The public project is [Filer2021/Ultimate2Studio](https://github.com/Filer2021/Ultimate2Studio). Start with the [CachyOS / Arch installation guide](install-arch.md). Studio 0.3.3 keeps Hybrid editing inside a dedicated sidebar page below Customize. Drafts survive navigation, and Reload/Import/Export/Save share one fixed bottom bar. Read/save still requires normal direct USB.

## Three firmware sources

**Community** reads ClosetPie107's Git history, newest first. It does not change the pinned development checkout. New regions/layouts require review before installation. **Official** queries 8BitDo's controller catalog, downloads directly from 8BitDo and checks the exact reviewed stock v1.10 hash. Other official versions remain listed but unavailable until reviewed. **Studio Hybrid · GitHub** uses `firmware/catalog-v1.json` from this repository. Backups remain a separate recovery choice.

The currently published catalog contains alpha.3/.4/.5. A confirmed discarded Bluetooth rumble callback and mismatched Steam report format make them withdrawn as new targets in the updated app; their patches remain registered for image/backup recognition. Alpha.6 fixes the native report format, battery and rumble and is owner-tested on Linux after refreshing the Hybrid pairing. Its compiled patch/provenance are prepared in the checkout and its build is selectable locally. GitHub catalog publication of alpha.6 and the app update remains pending authenticated publishing access. Alpha.1/.2 stay withdrawn too.

Each entry names the controller target, immutable artifact commit, patch SHA-256, reconstructed application SHA-256, source hash, minimum Studio version and offline validation flags. Downloads are bounded, JSON only, restricted to this project and verified before registration. Incompatible Studio versions disable selection. Refreshing never flashes; the existing fresh device-bound backup/preflight and separate install confirmation still apply. The prior verified catalog survives a failed refresh.

The repo distributes compiled **patch JSON** containing replacement sections, rather than proprietary full 8BitDo images. Studio obtains/validates the exact stock base privately and applies those sections during preparation. No toolchain or local build folder is required for published builds. Local developer builds remain a separate optional source. No controller dumps, calibration, bonds, private mappings or derived full images are published.

## Publishing another build

1. Freeze the source, run the host tests and build offline against the exact private stock base. Independently rebuild in another directory and compare patch/application hashes. Retain validation results; do not label hardware testing complete based on software tests.
2. Add the compiled `.patch.json` under `firmware/releases/<version>/`, a sanitized validation/provenance record and reproducible source reference. Keep withdrawn artifacts available for recognition, but do not list them as new targets.
3. Commit the immutable artifact files first. In a later commit, update `firmware/catalog-v1.json` to name that artifact commit and exact hashes. Set `minimum_studio` whenever a management/schema change requires a new client.
4. Run the catalog tests/validator and verify a clean installation can fetch and register the patches. Mark each build's physical testing accurately. Users refresh the firmware list; installing remains their separate action.

Old alpha.3/.4 source snapshots are included under `firmware/source-archives` because their original local development commits were not previously public. Their provenance records give the snapshot hash and original commit. Alpha.5 is reproducible from this release's source. All upstream sources/licenses remain pinned in `upstreams.json` and the submodules.

## Application releases

The GitHub workflow validates the utility and host controller tests. A `v*` tag publishes a tracked source archive and SHA-256 checksums. Archives omit submodule contents; `scripts/setup` restores the exact upstream revisions. Use `./scripts/setup --arch` on CachyOS/Arch; the generic setup retains pinned pip dependencies for developers. Initial setup requires Internet access. See [testing](testing.md) for the distinction between automated and physical acceptance.


Studio 0.3.3 adds **Delete profile…** to Customize. It clears the selected slot in a draft using the documented deleted marker, preserves the other two profiles and requires the existing save review. The active slot falls back to Default on a saved deletion. Disable/re-enable is separate and preserves settings. Tests exercise deletion/recreation against the simulated stock protocol, including cancellation and reserved-byte preservation; no owner profile was removed during development.

LED previews apply screen brightness correction and keep the exact stored RGB code beside the swatch. Qt's disabled-icon generation no longer dims the preview, and unused high bytes are not interpreted as screen opacity. This is an appearance preview, not measured physical brightness; reading/rendering it does not change controller colors, and the picker still edits the stored RGB code.
