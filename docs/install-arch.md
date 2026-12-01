# Install on CachyOS and Arch Linux

Ultimate 2 Studio is a Linux desktop app for the **Xbox-layout 8BitDo Ultimate 2 Wireless**. The similarly named Ultimate 2 Bluetooth is different hardware and is not a firmware target. CachyOS with KDE Plasma is the primary installation path here. Other Arch desktops can use the same commands; Ubuntu/Debian packaging is planned separately.

## 1. Install dependencies

Open Konsole or another terminal in your normal desktop session:

```sh
sudo pacman -Syu --needed git python python-pip pyside6 python-evdev hidapi base-devel linux-api-headers
```

This performs a normal full Arch system update and installs the build/runtime dependencies. Restart first if your system update requires it. Use pacman's Qt/PySide6 and evdev on Arch; the setup script installs only the pinned Python hidapi binding in the app's virtual environment. Arch's `python-hidapi` package exposes `hid`, whereas this app needs `hidraw` (see the [official package file list](https://archlinux.org/packages/extra/x86_64/python-hidapi/files/)). Do not run pip or Studio with sudo.

## 2. Download and set up Studio

```sh
mkdir -p ~/Applications
cd ~/Applications
git clone --recurse-submodules https://github.com/Filer2021/Ultimate2Studio.git
cd Ultimate2Studio
./scripts/install --arch
```

The clone includes the exact upstream controller/configurator dependencies. The installer creates `.venv`, installs the current device rules using sudo, and adds the application launcher. It does not flash or reconfigure your controller. An Internet connection is needed for initial setup. You do not need a firmware compiler to use published builds.

## 3. Reconnect and launch

```sh
./run-studio
```

The installer’s only privileged step installs scoped udev rules for this controller/receiver and the Hybrid Bluetooth gamepad identity, then reloads the rules. Re-running the installer during an app update also updates these rules; there is no separate permission setup step for new installations. **Unplug and reconnect both the controller and receiver afterwards.** Run Studio as your normal logged-in desktop user. Do not add yourself to the broad `input` group, change all `/dev/input` permissions, or run the app as root.

The app appears as **Ultimate 2 Studio** in KDE's application menu. The launcher points to this directory, so keep it in place or rerun the launcher script after moving it. The generic gamepad icon is intentional. Bluetooth input also depends on the desktop's normal Bluetooth pairing setup.

## 4. First use

1. Connect normally by USB, or use the receiver in XInput mode. **Controller** shows live input and motor tests when the Linux interface supports them.
2. Open **Customize**, load settings, choose an onboard profile and edit lighting/mappings. **Save to controller…** reviews pending changes before writing. The physical profile button chooses the active profile.
3. Stock/community Bluetooth and DInput detection do not imply settings access. Use USB or receiver XInput for stock settings. Hybrid mappings use **normal direct USB**, not the receiver or Bluetooth.
4. **Controller Guide** contains the startup and Bluetooth-slot shortcuts for the selected firmware family. Pairing slots, input modes and the three mapping profiles are separate settings.

## 5. Optional firmware installation

Leave the firmware alone if you only want to configure stock lighting/profiles. In **Firmware → Install / update**, choose a source:

- **Community · ClosetPie107**: upstream community controller revisions.
- **Official · 8BitDo**: direct official downloads; only reviewed stock v1.10 is currently installable.
- **Studio Hybrid · GitHub**: our experimental Bluetooth gamepad/keyboard/mouse patches, newest first. Each row states whether it has owner-reported Linux testing or still needs its first physical trial.

Select **Refresh Studio firmware from GitHub** to get new versions without restarting Studio. Refreshing downloads verified patches only; it never installs them. A new Studio application version may require closing and reopening the app.

For a deliberate firmware install: select the build, power the controller off, hold **LB + RB** while connecting its USB data cable directly to the PC, then release. Use **Back up and validate**. Keep the backup, read the report, then use **Install firmware…** and confirm only when ready. Keep the cable connected until installation and full readback finish. Unplug, power-cycle and first test normal USB. The receiver is not flashed.

Hybrid replaces **Bluetooth Home + Y** with gamepad plus keyboard/mouse. It is BLE HID, not native Windows XInput. Normal USB and 2.4 GHz modes remain; Hybrid output over those transports and gyro-to-mouse are not included. Windows, iPhone and Apple TV Hybrid compatibility has not been qualified. Keep the native/Elite community Bluetooth modes for those uses. See [Hybrid usage and Quick Layers](../controller/hybrid/alpha/README.md) and [recovery](recovery.md).

## Updates and private data

Close Studio, then:

```sh
cd ~/Applications/Ultimate2Studio
git pull --ff-only
./scripts/install --arch
./run-studio
```

New firmware versions use the GitHub refresh button; they do not require an app update unless their row says a newer Studio is required. The app also ships catalogued patches for offline use; a successful refresh is cached. An unavailable network leaves the previous verified catalog usable.

Data defaults to `~/.local/share/ultimate2-studio` (or `$XDG_DATA_HOME/ultimate2-studio`): private full-flash backups, Hybrid JSON backups, downloaded official files and firmware caches. Appearance is stored in the normal Qt user configuration. Never post controller dumps, pairing data or private backups on GitHub. Deleting/updating the checkout does not delete these private files.

Hybrid keyboard, mouse, gamepad mappings, saved tuning and lighting run on the controller. They do not require Studio, a background service or these Linux permissions on the host. Host HID support and game / browser mappings still determine compatibility; Windows and Apple qualification is pending. The device rule enables Studio’s raw-device configuration and motor tests on Linux. It does not change the firmware or install a gamepad driver.

## Troubleshooting

- **No settings access:** use normal USB or receiver XInput, install the rules and reconnect the hardware. Close another configurator if it holds the device. USB DInput and Bluetooth may provide live inputs without stock settings access.
- **No Hybrid gamepad input:** start Bluetooth with Home + Y, check pairing, then inspect the Controller page. Old alpha.1/.2 pairings may need to be forgotten and paired again; current alpha.3/.4/.5 share the fixed identity. Do not erase unrelated Bluetooth slots.
- **Vibration reports permission denied:** update the checkout and rerun `./scripts/install --arch`, then disconnect/reconnect Bluetooth (or unplug/replug USB). This installs the rule for the Elite-compatible Hybrid identity as well. An existing checkout can also use `sudo ./scripts/install-device-rules` directly. Studio falls back to Linux force feedback when it is available and raw access is denied before any motor output.
- **Qt cannot load a platform plugin:** run from the desktop session, not a root shell; check that the full system update finished. Avoid setting custom `QT_PLUGIN_PATH` from another app. The terminal error helps identify a missing system dependency.
- **After an Arch Python version upgrade:** recreate the environment, not your controller data:

  ```sh
  mv .venv .venv.before-python-update
  ./scripts/install --arch
  ```

  Confirm the app works, then remove the old environment if desired. User backups live elsewhere.
- **Interrupted or failed firmware boot:** retain your backup and use the wired bootloader recovery procedure in [recovery.md](recovery.md). Do not flash a receiver or another controller model to troubleshoot.

To remove the launcher/rules later, remove `~/.local/share/applications/ultimate2-studio.desktop` and, with administrator privileges, `/etc/udev/rules.d/70-ultimate2-studio.rules`, reload udev rules and reconnect. Keep private backups unless you deliberately choose to remove them.
