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
