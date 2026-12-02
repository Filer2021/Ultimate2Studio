"""Offline, version-scoped controller shortcuts, separate from configuration profiles."""

from PySide6.QtWidgets import QFrame, QHBoxLayout
from .widgets import card, label

PIN = "981188b7044a1e8a1315e0fee195683ee29588ee"
COMMUNITY_URL = (
    f"https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/blob/{PIN}/README.md"
)
MANUAL_URL = "https://manual.8bitdo.com/Manuals/ultimate-2-wireless-controller/file/Ultimate-2-Wireless-Controller-EN.pdf"
EDITIONS = {
    "hybrid-alpha": "Studio Hybrid · Home + Y",
    "community-switch2": "Community · Switch 2 BLE build",
    "community-switch1": "Community · Switch 1 BLE build",
    "stock": "Original 8BitDo firmware",
}
CONNECTIONS = ("2.4 GHz", "Bluetooth", "USB", "Everyday controls")


def shortcuts(layout, title, rows):
    box = card(layout, title)
    for keys, action in rows:
        row = QFrame()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 5, 0, 5)
        key = label(keys, "keycap")
        key.setFixedWidth(170)
        line.addWidget(key)
        line.addWidget(label(action), 1)
        box.addWidget(row)
    return box


def draw(layout, edition, connection):
    if edition == "hybrid-alpha":
        box = card(layout, "Studio Hybrid · controls and transport limits")
        box.addWidget(
            label(
                "This guide applies only after installing Studio Hybrid firmware. The original community firmware still uses Bluetooth Home + Y for Switch."
            )
        )
        if connection == "Bluetooth":
            box.addWidget(
                label(
                    "Set the rear switch to BT and start powered off. Hold the direction or letter first, then press Home. Hold Pair for 3 seconds to pair a new host. Hybrid uses a new Bluetooth identity named 8BitDo Hybrid."
                )
            )
            shortcuts(
                layout,
                "Choose a Bluetooth personality",
                [
                    ("Home + B", "Native 8BitDo HID · recalls the last native slot."),
                    (
                        "Home + X",
                        "Xbox-compatible BLE · recalls the last Xbox slot. Beta.3 uses legacy Elite; 0.1.1-alpha.2 uses the Windows-compatible Series format.",
                    ),
                    (
                        "Home + Y",
                        "Hybrid gamepad + separate keyboard/mouse. Beta.3 uses Elite; 0.1.1-alpha.1/.2 use Series. Replaces Nintendo Bluetooth.",
                    ),
                    (
                        "Home + direction",
                        "Recall that saved host slot and its protocol. Defaults: Up/Down native, Left Xbox, Right Hybrid; prior assignments are retained. Slot selection is disabled in 0.1.1-alpha.1 and restored in alpha.2.",
                    ),
                    (
                        "Direction + Y + Home",
                        "Assign Hybrid to that host slot. Changing protocol clears that slot’s old bond and requires pairing again.",
                    ),
                    ("Direction + B/X + Home", "Assign native DInput / Xbox-compatible mode to that slot; pair again after a protocol change."),
                    ("Home", "Reconnect to the last-used Bluetooth slot."),
                    (
                        "Profile button",
                        "In Hybrid, cycle the three separate Hybrid mapping profiles. Hold mapped keys/buttons released while changing profiles; held inputs wait for a release before using the new mapping.",
                    ),
                ],
            )
            box = card(layout, "Hybrid compatibility")
            box.addWidget(
                label(
                    "Beta.3 uses legacy Elite: owner-tested on Manjaro, with Windows input/reconnect failures. The isolated 0.1.1-alpha.1 Series experiment has owner-confirmed core gamepad/keyboard/mouse, Windows reconnect and rumble; Linux core input/rumble and browser Minus/Plus also work on the owner's setup. It deliberately provides one BT slot/personality. Alpha.2 restores four slots, Home + X/B and receiver preferences, but that new integration still needs hardware acceptance. Studio 0.4.5 supports the Series identity. Apple compatibility and complete regression coverage remain build-specific."
                )
            )
            box = card(layout, "Edit Hybrid mappings")
            box.addWidget(
                label(
                    "Connect by normal USB and load Hybrid Settings. Choose a profile at the top, then Lighting, Buttons & keys, Sticks / triggers, Mouse, Motion / vibration or Profiles. For mappings, use the second row to choose Normal or While holding. Enable Quick Layer and choose its hold button there; unchanged controls inherit Normal. Mouse speed reaches 5,100 counts/s. Lighting is shared by both layers. With 0.1.1-beta.3 or later, the effect is global across profiles and connections, matching the physical lighting button; colors remain per profile. Reload, Import and Export are at the top; Save is at the bottom. Reconnect and review keeps a draft if the saved baseline still matches. Stick / trigger ranges and motor settings reuse the matching onboard profile; edits in Customize and Hybrid Settings affect both. Normal and Quick Layer share this tuning and RGB. Beta.3 adds Y-only stick scrolling: for example, hold PL to use the left stick as a pointer and right stick as the wheel. Gyro routing is not included. Pairing refresh is needed when moving from the native alpha.6/.7 report map to alpha.8 or later; alpha.9 to beta.1 keeps the same Bluetooth map and identities. Hardware power, pairing and startup shortcuts remain available."
                )
            )
            return
        draw(layout, "community-switch2", connection)
        if connection == "2.4 GHz":
            card(layout, "Receiver behavior").addWidget(
                label(
                    "The receiver firmware is unchanged. Receiver Home + Y remains Switch mode; it does not activate Hybrid."
                )
            )
        elif connection == "USB":
            card(layout, "USB configuration").addWidget(
                label(
                    "Normal USB configures Hybrid mapping profiles. USB gamepad input remains XInput or wired DInput; Hybrid keyboard/mouse output is Bluetooth-only in this alpha."
                )
            )
        return
    community = edition != "stock"
    switch = (
        "Switch 1 Pro BLE" if edition == "community-switch1" else "Switch 2 Pro BLE"
    )
    if connection == "Everyday controls":
        shortcuts(
            layout,
            "Power, pairing and profiles",
            [
                ("Home", "Turn on the controller."),
                (
                    "Hold Home · 3 seconds",
                    "Turn the controller off before using a startup shortcut.",
                ),
                (
                    "Hold Pair · 3 seconds",
                    "Start pairing with the selected Bluetooth host or 2.4 GHz receiver.",
                ),
                (
                    "Profile button",
                    "Cycle the onboard profiles. The three profile LEDs indicate the active profile; this does not choose a Bluetooth device.",
                ),
            ],
        )
        return
    if not community:
        if connection == "2.4 GHz":
            box = card(layout, "Receiver mode shortcuts")
            box.addWidget(
                label(
                    "Set the rear switch to 2.4G and start powered off. Hold the letter first, then press Home."
                )
            )
            shortcuts(
                layout,
                "Choose an input mode",
                [
                    ("Home + X", "XInput · Xbox-style gamepad input."),
                    ("Home + B", "DInput · native HID gamepad input."),
                    ("Home + Y", "Switch input through the receiver."),
                ],
            )
        box = card(layout, "Original firmware")
        box.addWidget(
            label(
                "The community Bluetooth slot system is not part of the original firmware. Choose a community build above to see its Home shortcuts. Use the official manual for the stock connection procedure."
            )
        )
        if connection == "USB":
            shortcuts(
                layout,
                "Firmware update mode",
                [
                    (
                        "LB + RB, then USB",
                        "Unplug and power off. Hold both bumpers while connecting the USB data cable, then release. This enters the bootloader; it does not install firmware.",
                    )
                ],
            )
        return
    if connection == "2.4 GHz":
        box = card(layout, "Choose a receiver input mode")
        box.addWidget(
            label(
                "Set the rear switch to 2.4G. Start with the controller off. Hold the letter button first, press Home, then release after startup."
            )
        )
        shortcuts(
            layout,
            "Startup shortcuts",
            [
                (
                    "Home + X",
                    "XInput · normal Xbox-style gamepad. Use this mode to edit settings through the receiver in Studio.",
                ),
                (
                    "Home + B",
                    "DInput · independent L4, R4, PL and PR, plus motion data for compatible apps. Studio can test input and vibration; use XInput or USB XInput to edit settings.",
                ),
                (
                    "Home + Y",
                    "Switch input mode through the receiver. This is separate from the Bluetooth Switch mode.",
                ),
                (
                    "Home",
                    "Restore the last-used 2.4 GHz mode. Bluetooth slot changes do not replace this preference.",
                ),
            ],
        )
    elif connection == "Bluetooth":
        box = card(layout, "Recall a paired device")
        box.addWidget(
            label(
                "Set the rear switch to BT and start with the controller off. Hold the direction or letter first, then press Home. After choosing a slot, hold Pair for 3 seconds if you need to pair a new host."
            )
        )
        shortcuts(
            layout,
            "Four independent slots",
            [
                (
                    "Home + ↑",
                    "Recall the Up slot. Factory default: stock 8BitDo native HID / DInput-style Bluetooth.",
                ),
                (
                    "Home + ↓",
                    "Recall the Down slot. Factory default: stock 8BitDo native HID / DInput-style Bluetooth.",
                ),
                (
                    "Home + ←",
                    "Recall the Left slot. Factory default: Xbox Elite-compatible BLE (experimental).",
                ),
                ("Home + →", f"Recall the Right slot. Factory default: {switch}."),
                (
                    "Home",
                    "Reconnect to the last-used Bluetooth slot, using the protocol saved for that slot.",
                ),
            ],
        )
        shortcuts(
            layout,
            "Assign a protocol to a slot",
            [
                (
                    "Direction + B + Home",
                    "Assign stock 8BitDo native HID to the chosen direction/slot.",
                ),
                (
                    "Direction + X + Home",
                    "Assign Xbox Elite-compatible BLE to the chosen direction/slot.",
                ),
                (
                    "Direction + Y + Home",
                    f"Assign {switch} to the chosen direction/slot.",
                ),
            ],
        )
        box = card(layout, "Changing a slot can require pairing again")
        box.addWidget(
            label(
                "Changing the saved protocol gives that slot a new Bluetooth identity and clears its previous bond. Pair it again with the host. Simply recalling a slot with Home + a direction keeps its saved protocol."
            )
        )
        shortcuts(
            layout,
            "Recall by protocol instead of direction",
            [
                ("Home + B", "Recall the last-used stock 8BitDo slot."),
                ("Home + X", "Recall the last-used Xbox Elite-compatible slot."),
                ("Home + Y", f"Recall the last-used {switch} slot."),
            ],
        )
        box.addWidget(
            label(
                "If no slot uses the requested protocol, the firmware can reassign the active slot. Prefer Home + a direction when you want to recall a device without changing its protocol."
            )
        )
        box = card(layout, "Bluetooth slot ≠ onboard profile")
        box.addWidget(
            label(
                "A Bluetooth slot chooses a paired host and its protocol. An onboard profile chooses mappings, lighting and other settings. Studio can show Bluetooth input, but this firmware does not expose Bluetooth configuration to Studio."
            )
        )
        if edition == "community-switch1":
            box.addWidget(
                label(
                    "The Switch 1 BLE variant targets BLE-capable computers. It cannot pair with an original Switch console over Bluetooth Classic."
                )
            )
    else:
        shortcuts(
            layout,
            "Wired USB · tested community baseline",
            [
                (
                    "Plug in normally",
                    "Use wired XInput for lighting, profile editing and live input in Studio.",
                ),
                (
                    "Hold B, then plug in",
                    "Use wired DInput for live gamepad input, extra buttons, motion and rumble. Begin powered off. In the tested build, Studio configuration is available through XInput.",
                ),
                (
                    "LB + RB, then plug in",
                    "Enter firmware update mode while powered off. Use Firmware → Install / update for backup and validation. No firmware is installed by the shortcut alone.",
                ),
            ],
        )
        box = card(layout, "Wired behavior depends on the build")
        box.addWidget(
            label(
                "This guide covers the tested community revision 981188b704. In this baseline, unplugging clears the wired DInput selection. Newer community builds add wired mode memory and Switch USB modes; follow the README for the exact revision you install."
            )
        )
