# Studio utility scope and priorities

The working application remains a straightforward Linux configuration utility for stock/community firmware. The focused Bluetooth Hybrid experiment replaces the community Nintendo Bluetooth mode on **Home+Y**, with 30 configurable button/stick-direction inputs, stick mouse and three mapping profiles. Linux is primary; retain native/Elite gamepad options for iPhone and Apple TV, and qualify Windows separately. The full feature-set firmware plan, receiver changes and replacement applications remain discontinued. See [the current feasibility decision](bluetooth-hybrid.md).

## Current scope

- Configure the existing stock-compatible profiles, RGB rings, buttons, stick/trigger ranges, vibration and gyro-to-stick options.
- Test live gamepad inputs over supported USB, receiver and Bluetooth personalities without claiming that input detection implies configuration access.
- Provide an offline, version-scoped controller shortcut guide, including Bluetooth slots and their saved protocols.
- Manage reviewed stock and community controller firmware, verified backups and restoration with explicit write confirmation.
- Keep the pinned upstream code, licensing and original project identity.

## Current navigation

Controller combines connection status and diagnostics. Customize combines the former profile, mapping, analog and lighting pages as tabs with shared profile selection and a persistent save action. Firmware includes backups and recovery. Controller Guide replaces the former connectivity notes with instructions. Settings holds appearance and source links.

## Next acceptance work

1. Owner accepted the simplified Studio interface and reports working onboard profiles over USB and 2.4 GHz in XInput/DInput. They report no profile-button effect in Bluetooth; do not infer full Bluetooth profile support from input discovery.
2. Verify Bluetooth native HID, Xbox Elite-compatible and Switch-compatible personalities on the owner’s Linux host. Distinguish a connected HID identity from a working Linux gamepad event stream. Do not issue configuration commands over Bluetooth.
3. Retain the confirmed wired/receiver XInput configuration and receiver DInput button/rumble behavior. Wired DInput should remain visible beside the idle receiver.
4. Review newer community firmware layouts before enabling their installation. Guide content must match the relevant revision, especially changes to wired mode memory and Switch USB support.
5. Publish tested utility releases and improve packaging and accessibility without adding unsupported firmware controls.

## Focused Hybrid firmware

Native Hybrid alpha.6/.7 are the owner-tested Steam baseline. Alpha.7's unified USB profiles work in both rear-switch positions. The owner subsequently requested better Xbox-style compatibility for other games, so alpha.8 develops an Elite-compatible gamepad service plus separate keyboard/mouse service, retaining rumble and migrating existing mappings into schema 5. The owner reports successful alpha.8 Hybrid operation on their setup; Windows and Apple qualification remains pending. Alpha.9 repairs a remaining Hybrid-to-USB hot-plug RGB boundary; its physical acceptance is pending. Native alpha.7 remains a recovery baseline with a complete pre-upgrade backup.

Studio 0.3.2 moves the editor into **Hybrid Settings**, directly below Customize. Drafts survive navigation/disconnection, hardware saves require the same loaded USB connection, and a changed connection requires an explicit reload. Save review/backups/readback remain intact.

Studio 0.3.5 adds separate lighting per Hybrid profile with Dynamic, Hotwheel, Custom LED rings and Off. The owner accepted keeping Quick Layers on their profile's lighting, because the existing LED processor's animation command persists settings to flash. Quick Layer RGB overrides are deferred rather than issuing animation writes on every press/release. Windows/Apple Hybrid qualification and Debian/Ubuntu packaging remain separate future work.

Studio 0.3.6 aligns Hybrid Settings with Customize, retains drafts across a verified USB reconnection, and adds fill-color actions to both RGB ring editors. These app changes work with alpha.8; only the USB handoff firmware correction requires alpha.9.

Studio 0.3.7 uses feature-first Hybrid navigation with Normal/held as the second row. Beta.1 retains all modes and reclaims 80 code bytes through duplicate-code/data sharing. Per the owner's decision, gyro is excluded rather than sacrificing existing modes; its isolated 366-byte core exceeds the 94-byte remaining main region before storage/integration. Independent Hybrid analog/motor tuning remains future firmware work.
