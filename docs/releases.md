# Releases and distribution

## Current recommendation

**Studio 0.4.4** corrects the current firmware compatibility status. **Hybrid 0.1.0-beta.3** works on the owner’s Manjaro setup, but **Windows Bluetooth Hybrid has reported gamepad-input and reconnect failures**. The previous Windows stable-beta acceptance is withdrawn. iPhone gamepad input and reconnect worked in a limited test; keyboard/mouse and rumble are unqualified. Studio remains a Linux app.

Application SHA-256 remains `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a`. No firmware was changed and no reflash is needed for this status correction. It is not a Windows firmware fix.

[Install Studio](install-arch.md) · [0.4.4 release notes](releases/v0.4.4.md) · [Windows investigation](windows-bluetooth.md) · [Recovery](recovery.md)

## App releases and updates

An application tag `v<Studio VERSION>` runs `.github/workflows/release.yml`: initialize pinned submodules, run the application/controller host tests, build a complete source/runtime bundle, and publish a GitHub release only after validation. The `v0.4.0` release is an application release, even though its included firmware remains a beta.

Assets:

- `Install-Ultimate2Studio.sh`: simple Arch/CachyOS/EndeavourOS installer; prepares packages and calls the stdlib installer.
- `studio-installer.py`: the same verified-release installer/update backend used by the app.
- `Ultimate2Studio-linux.tar.gz`: complete app sources and pinned upstreams; no `.git`, virtual environment or controller dumps.
- `studio-update.json`: schema, application version, source commit, target, archive size and SHA-256.
- `SHA256SUMS`: checksums of the published assets.

The update backend obtains the latest published app release from this repository's GitHub API. It rejects draft/prerelease app entries, foreign asset URLs, invalid manifest/size/hash, unsafe archive paths/links and oversized extraction. A per-user lock prevents concurrent installers. Each installation gets its own version directory and virtual environment. Setup/import checks run before `current` is switched atomically; `previous` retains the prior installation. No running checkout, controller firmware or private backup is overwritten. Errors before activation leave the current app selected. A separate restart helper waits for the old app and single-instance lock to exit.

Normal in-app updates reuse installed Arch packages. Updated device rules can request a polkit administrator prompt. New/missing system dependencies or an Arch Python ABI change require rerunning the same installer; the installer performs the normal full Arch update rather than a partial upgrade. App updates never flash firmware. GitHub source ZIPs do not include submodules and are not the recommended installer.

For maintainers:

```sh
# After tests and committing a matching VERSION + release notes:
python3 scripts/build-app-release --output /tmp/studio-release
# Push the reviewed commit to main, then the matching annotated version tag.
# GitHub Actions builds and publishes the release assets.
```

The release packer reads committed Git trees, verifies each gitlink against `upstreams.json`, includes both upstream licenses and emits deterministic archive contents. It does not open hardware or access user data.

## Firmware sources

**Community** reads ClosetPie107's revision history, newest first. **Official** uses 8BitDo's controller catalog and direct downloads; only the exact reviewed stock v1.10 image is currently installable. **Studio Hybrid** uses the repository's `firmware/catalog-v1.json`. Private backups remain a separate recovery source. New patches and supported metadata corrections use **Refresh Studio firmware from GitHub**, independently of app releases. [Catalog workflow](firmware-catalog.md).

Each Studio firmware entry pins the Wireless-controller target, immutable artifact commit, patch SHA-256, reconstructed application SHA-256, source hash, minimum Studio version and offline validation flags. The catalog separately records owner testing, compatibility limitations and the recommendation; original offline provenance remains unchanged. Monotonic status revisions allow a newer cached or bundled correction to revoke an older testing claim as well as promote one. Failed refreshes retain the last verified catalog. Refreshing never installs firmware.

Compiled patch JSON contains replacement sections; Studio privately validates the exact stock base before applying them. No compiler or local build directory is required for published builds. Calibration, bonds, private mappings and full device images are never published. Old alpha.3/.4 source snapshots remain under `firmware/source-archives` for provenance, and withdrawn versions stay recognizable for backups.
