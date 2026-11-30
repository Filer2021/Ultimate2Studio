# Project and firmware distribution

The public project is [Filer2021/Ultimate2Studio](https://github.com/Filer2021/Ultimate2Studio). Start with the [CachyOS / Arch installation guide](install-arch.md). Studio 0.3.0 adds a public firmware catalog and a Normal/Quick Layer editor for Hybrid alpha.5.

## Three firmware sources

**Community** reads ClosetPie107's Git history, newest first. It does not change the pinned development checkout. New regions/layouts require review before installation. **Official** queries 8BitDo's controller catalog, downloads directly from 8BitDo and checks the exact reviewed stock v1.10 hash. Other official versions remain listed but unavailable until reviewed. **Studio Hybrid · GitHub** uses `firmware/catalog-v1.json` from this repository. Backups remain a separate recovery choice.

The Studio catalog lists alpha.5 (Quick Layers, hardware trial pending), alpha.4 (conditional stick mouse, owner-reported Linux operation), and alpha.3 (earlier working Linux keyboard/mouse baseline). All remain experimental. The list is sorted newest first; newer does not imply more physical testing. Alpha.1/.2 are withdrawn from installation but their local identities remain recognizable for backup handling.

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
