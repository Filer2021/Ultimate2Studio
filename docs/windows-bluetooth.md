# Windows Bluetooth Hybrid investigation

**Resolved; current recommendation is 0.1.1-beta.4:** on 2 December 2026, the owner reports all features working on Windows and Linux and the lighting fix accepted. iPhone/iPad provide gamepad input only. [Current firmware and compatibility](hybrid-full.md). This page retains the older **0.1.0-beta.3** failures and development evidence; they do not describe the current recommended build.

## Reported behavior — 2026-12-02

The initial Linux + Windows stable-beta claim for Hybrid beta.3 was premature and is withdrawn. Firmware image SHA-256 remains `61f42109d0cb55487162d64aa2dbc46efe723afb97d292968ad56bbd90fa534a`. No firmware fix is implied by correcting the catalog.

| Host / transport | Owner observation |
| --- | --- |
| Manjaro, Bluetooth Hybrid | Gamepad, keyboard/mouse and reconnect work on the owner’s setup. Other Linux installations are not yet qualified. |
| Windows, Bluetooth Hybrid | First pairing: keyboard/mouse worked, gamepad did not. Tester reported `045e-0b05-Unknown Gamepad`, six axes, sixteen buttons and a hat; controls overlap or are wrongly assigned. After a power cycle, keyboard/mouse also stopped. |
| Windows, other Bluetooth modes | Home + X did not work in that session. Native Home + B appeared as an unknown gamepad, with most controls working but some incorrect/overlapping. Clean per-personality pairing/driver state remains to be checked. |
| Windows, USB | Gamepad worked. |
| iPhone, Bluetooth Hybrid | Gamepad input and reconnect worked in JellyCar Worlds and the browser tester. No game vibration was observed; the browser said Bluetooth rumble could not be sent. Keyboard/mouse support was not established. |

A browser product name or successful Bluetooth pairing is not proof that Windows selected an XInput-compatible driver. Browser mappings, OS input APIs and raw HID reports are separate checks. No controller hardware fault has been established.

## Investigation boundaries

The current gamepad descriptor and packet conversion are inherited from the pinned community Home + X personality. Its source describes an Apple-oriented Elite-format report. Hybrid adds a separate HID service for keyboard/mouse and has its own Bluetooth identity. Linux success does not establish Windows driver compatibility. The following need independent checks:

- Which Windows driver and gamepad capabilities are selected, and whether `joy.cpl` reproduces the browser result.
- Whether gamepad packet bytes match their advertised descriptor, independently of Linux vendor mappings.
- Whether notification subscriptions and encryption survive a bonded reconnect. A host need not repeat every subscription write after reconnecting.
- Whether clean pairings of the retained Home + X and Home + B personalities fail independently of Hybrid.

Do not delete unrelated Bluetooth pairings, calibration or saved mappings. Use USB on the tested Windows laptop while Bluetooth is unresolved. A later firmware candidate must preserve the working Linux/iPhone paths and still needs physical Windows input, reconnect and rumble acceptance.

## Read-only Windows check

First check **Win + R → `joy.cpl` → controller Properties → Test**. Note whether wrong input occurs there as well as in the browser, especially when leaving the controller untouched and moving only one stick. Record the Windows version/build and Bluetooth adapter model.

For a small diagnostic report, download [windows-controller-check.ps1](../scripts/windows-controller-check.ps1) to the affected PC. Close other controller tools and disconnect other gamepads, leave Hybrid connected, then run this from a normal Windows PowerShell terminal in that download folder:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\windows-controller-check.ps1
```

The execution-policy option applies to this process only. The script reads controller HID capabilities, relevant driver names, Windows/Bluetooth-adapter details and fifteen seconds of **XInput gamepad state changes**. It saves a uniquely timestamped `Ultimate2Studio-Windows-<label>-<UTC>.json` in the current folder, so repeated runs retain earlier captures. Use `-CaptureLabel series-first` or `-CaptureLabel series-reconnect` to identify stages, or keep using an explicit `-OutputPath`. It does not record keyboard/mouse events, device addresses, instance paths or keys; it does not change pairing, drivers, firmware or controller settings and sends no rumble/output commands. No administrator access or Studio installation is required.

A connected XInput slot has error **0**; **1167** means no XInput device in that slot. If all four slots remain 1167 while the generic HID gamepad exists, Windows has not exposed that device through this XInput API. This alone does not identify the firmware fix. The expected current HID input lengths, including report IDs, are gamepad **39**, keyboard **10** and mouse **5** bytes; caps may be unavailable for a driver-exclusive collection.

If needed, repeat with `-OutputPath .\hybrid-after-reconnect.json` after powering off/on. Compare with a separately paired **Home + X** startup: fully power off first, hold X while pressing Home, then pair that personality. Do not erase unrelated controller slots or other devices. Home + X uses upstream's retained Elite-format personality; it is a comparison, not a promised Windows fix.

The script’s PowerShell syntax and C# interop definitions have been compiled on Linux. The original collector has now executed successfully on the owner’s Windows 11 PC. Newer ID-filter changes are syntax/interop-compiled and their managed identity classification is tested on Linux; their Windows enumeration behavior remains to be checked.

## Source audit so far

The generic six-axis/sixteen-button/hat description matches the **shape advertised by the current gamepad descriptor**. By itself, that name does not prove malformed packets or stale pairing. The descriptor/packet converter are byte-for-byte inherited from the upstream Elite path; browser standard mapping and Windows XInput recognition require separate checks.

Hybrid currently clears its in-RAM CCCD subscription values during initialization and both connect/disconnect callbacks. Their persistence across a bonded power cycle is not implemented in the Hybrid journal. This is a concrete implementation gap, but a capture is still needed to establish whether it causes the reported Windows reconnect failure. Simply sending notifications without a subscription or guessing that every host enabled every report is not a valid fix. The [Bluetooth HID profile](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HOGP_v1.0/out/en/index-en.html) specifies report routing and subscriptions; the [Bluetooth GAP specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-60/out/en/host/generic-access-profile.html) describes persistent bonded notification configuration and encryption checks on reconnect.


## Supplied Windows report — 2026-12-02

The supplied JSON records Windows 11 Home build 26300 and a Realtek Bluetooth 5 Adapter. Both Bluetooth HID services are enumerated, with Microsoft game-controller, keyboard and mouse drivers present. The gamepad is Generic Desktop/Game Pad (`045e:0b05`) with a 39-byte input report, 9-byte output report, one button capability and eight value capabilities. Every XInput slot returns **1167** throughout the recorded check. The collector itself reports no errors.

This establishes generic HID enumeration without an XInput device in that capture. It does **not** contain raw HID packets or Bluetooth subscription/encryption traffic, so it cannot establish the exact byte-level mapping failure or prove why notifications stop. The owner confirms that `joy.cpl` and the browser both show wrong input after initial pairing, and all gamepad/keyboard/mouse input stops after a second connection while the gamepad remains listed. That rules out a browser-only problem. Two runs used the same output filename, so the attached file contains the last run only; no first-pairing trace can be reconstructed from it. The private JSON is not committed.

### New upstream Windows-capable personality

The upstream tree now explicitly describes legacy `045e:0b05` as Apple/Linux-oriented and generic HID on Windows, with no native XInput. It adds `--xbox elite-modern`, `045e:0b22`, with a 19-byte gamepad body and a 219-byte descriptor, retaining independent paddle fields for raw-HID hosts. Upstream reports Windows button/stick/trigger/rumble testing and Linux Steam paddle/rumble testing; Apple acceptance for this modern personality remains unqualified. See the [pinned upstream documentation](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/blob/80fa983b7a/README.md) and [axis/button-table fix](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/commit/b37ef3fab2).

This provides a concrete upstream route for a Windows-oriented Hybrid candidate. It is **not yet integrated** into Studio Hybrid. The downstream work must use the matching identity, report descriptor and packet layout together, retain keyboard/mouse separation and rumble, fit the reviewed flash/RAM limits, and update pairing/cache guidance. Merely changing the VID/PID is insufficient. Existing beta.3 remains the tested Linux/iPhone gamepad path; upstream Windows acceptance does not certify a modified two-service Hybrid build.

The reconnect issue remains separate: Hybrid clears its CCCDs and has no durable per-bond subscription restoration. A proper repair must preserve subscriptions per pairing, honor explicit unsubscribe, reject stale values after re-pairing, wait for encryption, and commit outside ATT callbacks. Blindly enabling every notification on every connection is not an acceptable substitute. This metadata/documentation update contains no controller firmware changes.


### Size measurement before a Windows candidate

The [isolated size probe](../controller/hybrid/windows/README.md) copies the maintained sources to a private temporary directory and substitutes the pinned upstream modern descriptor, matching identity and 19-byte Hybrid body. It retains the existing Home+B/Home+X paths. Two local runs measured **12,436 main-cave bytes against a 12,224-byte limit**, an overflow of **212 bytes**, before adding the subscription repair. The target guard rejected it; no installable patch was retained. This is a measured straightforward-port cost, not a conclusion that the hardware cannot support Windows Hybrid. Optimization and complete firmware validation are required before offering a candidate.


## Community baseline accepted on Windows 11 — 2026-12-02

For this comparison the controller was installed with the unmodified upstream **Switch 2 build**, revision `80fa983b7acfe44ee83dfb2a1b2adf657053edf9`, Xbox choice **series** (`045e:0b13`), application SHA-256 `ac513105e8a1fb4ece8ffc807674572cbfda757a0ca07d1c7ef41dcd838c71f5`. Studio 0.4.4 intentionally blocks this newer patch layout, so the comparison used the pinned upstream flasher with Studio’s existing Linux hidraw transport adapter and all upstream checks intact; no recovery/force override was used. This does not expand Studio’s installer allowlist. Before installation, three Normal/Quick mapping pairs, hold buttons, three RGB records, startup profile and full onboard configuration/shared tuning were exported privately and checked. A complete 512 KiB flash backup was read twice and verified on disk. The upstream dry run and 12 sector readbacks passed; a final full-chip comparison showed every byte outside the application unchanged. A subsequent normal USB check detected `2dc8:310b` and read the 1,592-byte configuration. Its original BT-switch Android bank (mode 1) is expected in this unmodified community build. Original Hybrid exports, full flash and rollback patch remain private; no backups or diagnostic attachments are published.

The owner then supplied two diagnostic reports from Windows 11 Home build 26300 / Realtek Bluetooth 5:

| Capture | Evidence |
| --- | --- |
| File (2), community Xbox Series | XInput slot **0** is connected (error **0**) throughout 50 recorded state changes. Both triggers span 0–255; both sticks change across their signed ranges and return near neutral. The owner reports correct browser-tester input and confirms successful power-off/on reconnect without re-pairing **and vibration**. |
| File (3), community native DInput | Native `2dc8:6012` HID gamepad, **34-byte input / 5-byte output**, no collector errors and no connected XInput slot, as expected. The owner reports most controls working, with D-pad directions shown on one channel. This file contains no native HID input samples. Native reconnect/rumble acceptance is not inferred from the Xbox-mode confirmation. |

The original collector filters HID/PnP identities for `045e:0b05` and 8BitDo only. It therefore omits the newer Series identity from its HID-node/driver inventory in file (2); the empty HID list does **not** establish a missing interface or driver. The XInput state capture is independent of this filter and is valid. The updated standalone collector covers `0b05`, `0b13` and `0b22` and uses timestamped, labeled output by default. This does not require a Studio update.

A single D-pad channel is a normal **POV/hat** representation if each direction produces its own value and release returns to neutral. [Microsoft’s DirectInput description](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ee416627(v=vs.85)) represents a hat by one angular value, not four mandatory button fields. If every direction produces the identical value, that would need investigation. These reports do not distinguish those cases; no D-pad firmware fix is claimed.

The owner also reports the same three lighting profiles cycling across USB, receiver and both Bluetooth personalities in this community build, matching their regular USB/receiver colors. This establishes the reported **lighting/profile selection**, not full button-mapping, analog-tuning or gyro parity. They report that regular Native/Elite Bluetooth in the older Studio Hybrid build lacks this behavior. That difference is a separate follow-up, with exact cause not yet established.

### What this closes, and what remains

The tested controller, Windows laptop and Bluetooth adapter can provide native XInput, input, rumble and reconnect using the newer community Series personality. There is no evidence here of a fundamental hardware barrier to Windows Bluetooth XInput. This does **not** qualify the older Hybrid beta.3, a two-service Hybrid port, or the separate Elite-modern personality on this laptop. The Hybrid Windows warning remains in place.

The next isolated Hybrid experiment should begin with the exact working **Series** identity/descriptor/packet layout, add keyboard/mouse through the separate HID service, and initially omit other Bluetooth personalities as authorized for the test build. Independent paddle forwarding is not part of the Series gamepad report; keyboard/mouse mappings for the physical extras are a separate feature that can be retained. Reconnect must restore the actual per-bond notification subscriptions after encryption. The working community baseline should remain available for comparison; original Hybrid maps are backed up. No further firmware installation or settings change occurred while reviewing these two reports.

## Second Hybrid experiment

The separate **0.1.1-alpha.1** candidate now implements the Series gamepad format plus the separate keyboard/mouse service and authenticated subscription persistence. See the [limits, offline evidence and hardware checklist](windows-hybrid-test.md). It has not been qualified on Windows or Linux hardware; beta.3 status remains unchanged.

### Initial test-2 result — 2026-12-02

The owner installed `0.1.1-alpha.1` and connected to the Windows laptop through Bluetooth Home + Y. They report successful detection and correct axes in the browser gamepad tester. This closes the reported first-pairing browser-axis failure for this test on that laptop. It does not yet establish the native XInput slot or keyboard/mouse, Quick Layer, bonded reconnect, rumble and Linux regression acceptance. The alpha remains experimental and beta.3 retains its existing compatibility warning. Firmware bytes and Studio version are unchanged by this status update.

### Core test-2 path accepted on the owner's Windows laptop — 2026-12-02

After the saved configuration was restored, the owner confirms keyboard, mouse, XInput/gamepad and disconnect/reconnect work in `0.1.1-alpha.1` Bluetooth Hybrid. In a separate explicit check they confirm Steam vibration works, stops and keeps the Bluetooth link up. These are physical owner observations on the same laptop; no new raw XInput capture was supplied. Full feature/profile coverage and Linux regression for this image remain pending. The catalog now records Windows core acceptance while keeping the image experimental and beta.3 as the existing Linux-tested recommendation.

Home + B/X and arrow-slot selection are deliberately disabled in this isolated single-personality/Down-slot image. Their reported absence is expected. Restoring full Bluetooth modes/slots requires a later implementation and code-space/behavior validation. This evidence/status update changes neither firmware bytes nor Studio version.

### Linux alpha.1 confirmation and full candidate

The owner also reports keyboard, mouse, gamepad, rumble and browser Minus/Plus working on Manjaro after pairing the Series-format alpha.1 through Home + Y. Linux power-cycle reconnect was not separately reported. This supports retaining its descriptor/conversion in the [full alpha.2 candidate](hybrid-full.md), which restores host slots and native modes; acceptance does not transfer automatically to that new integration.
