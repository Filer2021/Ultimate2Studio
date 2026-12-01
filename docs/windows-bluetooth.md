# Windows Bluetooth Hybrid investigation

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

The execution-policy option applies to this process only. The script reads controller HID capabilities, relevant driver names, Windows/Bluetooth-adapter details and fifteen seconds of **XInput gamepad state changes**. It saves `Ultimate2Studio-Windows-diagnostics.json` in the current folder. It does not record keyboard/mouse events, device addresses, instance paths or keys; it does not change pairing, drivers, firmware or controller settings and sends no rumble/output commands. No administrator access or Studio installation is required.

A connected XInput slot has error **0**; **1167** means no XInput device in that slot. If all four slots remain 1167 while the generic HID gamepad exists, Windows has not exposed that device through this XInput API. This alone does not identify the firmware fix. The expected current HID input lengths, including report IDs, are gamepad **39**, keyboard **10** and mouse **5** bytes; caps may be unavailable for a driver-exclusive collection.

If needed, repeat with `-OutputPath .\hybrid-after-reconnect.json` after powering off/on. Compare with a separately paired **Home + X** startup: fully power off first, hold X while pressing Home, then pair that personality. Do not erase unrelated controller slots or other devices. Home + X uses upstream's retained Elite-format personality; it is a comparison, not a promised Windows fix.

The script’s PowerShell syntax and C# interop definitions have been compiled on Linux. Actual Windows DLL calls and report collection still require Windows testing.

## Source audit so far

The generic six-axis/sixteen-button/hat description matches the **shape advertised by the current gamepad descriptor**. By itself, that name does not prove malformed packets or stale pairing. The descriptor/packet converter are byte-for-byte inherited from the upstream Elite path; browser standard mapping and Windows XInput recognition require separate checks.

Hybrid currently clears its in-RAM CCCD subscription values during initialization and both connect/disconnect callbacks. Their persistence across a bonded power cycle is not implemented in the Hybrid journal. This is a concrete implementation gap, but a capture is still needed to establish whether it causes the reported Windows reconnect failure. Simply sending notifications without a subscription or guessing that every host enabled every report is not a valid fix. The [Bluetooth HID profile](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/HOGP_v1.0/out/en/index-en.html) specifies report routing and subscriptions; the [Bluetooth GAP specification](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-60/out/en/host/generic-access-profile.html) describes persistent bonded notification configuration and encryption checks on reconnect.
