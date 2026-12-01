# Firmware updates without Studio updates

## For users

In **Firmware → Studio Hybrid**, click **Refresh Studio firmware from GitHub**. The open Studio window loads the version list, testing information and compatibility notes from this repository’s `firmware/catalog-v1.json`. No app reinstallation or restart is needed for an ordinary catalog update. Refreshing never installs firmware. Installing a chosen firmware still requires a fresh wired backup/validation and a separate confirmation.

The catalog points to versioned patch JSON files in `firmware/releases/<version>/`, pinned to immutable Git commits and SHA-256 hashes. Files ship publicly on GitHub; no local compiler/build folder is required. The offline copy bundled with Studio is a fallback, not the only source. Verified downloaded files are cached for later offline use. A failed refresh retains the previous verified catalog.

Studio 0.4.4 fixed a specific cache bug: an older bundled Windows-tested flag could otherwise restore a claim withdrawn by a newer online catalog. Monotonic `status_revision` values now support both promotions and corrections. That fix required an app update; subsequent supported metadata changes use refresh.

## What needs which update?

| Change | Required action |
| --- | --- |
| Correct a testing claim, compatibility note or supported catalog description | Maintainer updates catalog; users refresh firmware list |
| Publish another patch using the already supported target, layout and configuration API | Maintainer publishes artifacts/catalog; users refresh and deliberately install if desired |
| Add a firmware feature that needs a new editor/configuration API, support a new device identity, or fix Studio itself | Publish an app update as well; catalog declares the minimum Studio version |
| Install different firmware | Separate controller firmware installation; never part of an app update or list refresh |

## Maintainer workflow

1. Build and validate a patch offline against the exact reviewed stock base. Preserve upstream notices. Never publish full proprietary firmware, device dumps, private calibration, bonds or profile data.
2. Commit the patch and sanitized provenance under `firmware/releases/<version>/`. Record that immutable artifact commit.
3. Add the catalog entry with the Wireless target, community/base pins, immutable artifact revision, patch/image/source hashes, build ID, offline-validation flags and minimum supported Studio version. Hardware testing is separate from offline evidence.
4. For a correction to an existing entry, retain its binary hashes and increment `status_revision`. Use `owner_tested_linux`, `owner_tested_windows`, `owner_acceptance` and `compatibility_note` to state the actual evidence and limitations. Do not relabel untested firmware as tested.
5. Run `python scripts/validate-firmware-catalog` and relevant feed/UI tests, then publish the catalog on `main`. **Do not bump Studio’s VERSION or publish an app release for a catalog-only change.**
6. Verify the public catalog and refresh it in an unchanged Studio installation. Update user-facing documentation if the compatibility claim changed.

The current feed schema accepts alpha/beta versioned Wireless-controller patches within the reviewed memory layout. A genuinely new distribution format or firmware layout needs client support first; arbitrary executable downloads are not a supported catalog extension.
