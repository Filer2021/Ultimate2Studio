# Install Ultimate 2 Studio on Arch-based Linux

For **CachyOS, Arch Linux and EndeavourOS**, including KDE Plasma desktops. Studio targets the Xbox-layout **8BitDo Ultimate 2 Wireless**; the Ultimate 2 Bluetooth is different hardware. Ubuntu/Debian packaging is planned separately.

## Recommended installation

1. Open [the latest release](https://github.com/Filer2021/Ultimate2Studio/releases/latest).
2. Under **Assets**, download **Install-Ultimate2Studio.sh**.
3. Open Konsole (or another terminal) and run:

   ```sh
   bash ~/Downloads/Install-Ultimate2Studio.sh
   ```

4. Enter your administrator password when asked and follow pacman's prompts. When it finishes, open **Ultimate 2 Studio** from your application menu.
5. Reconnect your controller and receiver so the newly installed access rules apply. Bluetooth pairing uses your desktop's normal Bluetooth settings.

If your browser saved the file elsewhere, use that path in step 3. Do not run the installer or Studio as root. The installer uses administrator access only for system packages and scoped device rules. The installation itself belongs to your normal user.

The installer performs a normal full Arch update and installs Python, PySide6, evdev, hidapi and the required build tools. Review pacman's prompt as you would for a normal system update; reboot if that update requires it. The app bundle contains its pinned upstream sources. **You do not need Git, a firmware compiler, a Python command, or manual device-permission setup.** An Internet connection is required to download the app and its Python HID binding.

Optional terminal download, if curl is already installed:

```sh
curl -fLO https://github.com/Filer2021/Ultimate2Studio/releases/latest/download/Install-Ultimate2Studio.sh
bash Install-Ultimate2Studio.sh
```

## Update Studio

Studio checks GitHub for app updates when it starts. Disable this in **Settings** if desired. When a version is available, use **Settings → Update and restart**. You can also choose **Check for updates** at any time.

Save or reload pending Customize/Hybrid drafts first. The update downloads a verified release archive, prepares a separate version and checks that it can load before switching. The previous version remains available through **Settings → Use previous app version**. A failure leaves the current version selected. Normal updates do not run a system upgrade; a password prompt is needed only when the new release changes the controller access rule. Missing/new system dependencies require rerunning the installer.

**App updates never install controller firmware.** For firmware versions, use the Firmware page and its separate backup, validation and installation workflow.

Users with an older source-checkout installation should run the recommended installer once to enable this flow. Their source checkout is retained; the application menu then launches the managed copy. There is no need to uninstall the old checkout or delete controller data.

## First use

- **Controller:** live buttons, sticks, triggers and supported motor tests. Detection is available across USB, receiver and supported Bluetooth modes.
- **Customize:** normal onboard profiles. Use normal USB or receiver XInput to read/save settings. Choose a profile to edit, then **Save to controller…** to review the draft.
- **Hybrid Settings:** three Bluetooth Hybrid profiles and Quick Layers, configured over normal direct USB. Matching onboard and Hybrid profiles share hardware tuning; the notice identifies which changes affect both. Mappings and RGB stay separate.
- **Controller Guide:** startup combinations and Bluetooth slots. Input mode, pairing slot and mapping profile are separate choices.

Saved settings run on the controller without Studio or a background service. Linux device rules enable Studio's configuration/motor access; they are not required on another host for ordinary Hybrid HID operation. Hybrid beta.3 works on the owner’s Manjaro setup. Windows Bluetooth Hybrid has reported input/reconnect failures. iPhone gamepad input/reconnect work in a limited test; keyboard/mouse and rumble are unqualified. Apple TV is untested. Studio itself is a Linux app.

## Optional firmware installation

Keep stock firmware if you only need normal lighting and profile configuration. Firmware offers official images, community revisions, backups and **Studio Hybrid beta.3 — Linux-tested beta**, with the Windows Bluetooth limitations shown in its compatibility note. The official source currently permits installation only of the reviewed stock v1.10 image.

To install deliberately: choose the correct Wireless-controller build, power the controller off, hold **LB + RB** while connecting a USB data cable directly to the PC, then release. Choose **Back up and validate**, retain the backup and read the report. Only then choose **Install firmware…** and confirm. Keep the cable connected until complete readback succeeds. Power-cycle and first test normal USB. The receiver is not flashed.

[Hybrid scope and usage](../controller/hybrid/alpha/README.md) · [Recovery](recovery.md)

## Troubleshooting and repair

- **After an Arch Python upgrade, missing system packages or a broken app environment:** rerun `bash ~/Downloads/Install-Ultimate2Studio.sh`. It prepares a fresh version without removing controller data. A repair needs Internet and may perform pacman's normal full system update.
- **No configuration access / vibration permission denied:** rerun the installer, then reconnect USB or Bluetooth. Use normal USB or receiver XInput for stock configuration, and normal direct USB for Hybrid configuration. Never change all `/dev/input` permissions or add yourself to the broad `input` group.
- **Update check fails/offline:** the installed app keeps working; retry later. A partial download never becomes the active app.
- **Revert an app update:** use **Settings → Use previous app version**, or run `bash ~/Downloads/Install-Ultimate2Studio.sh --rollback`. This does not revert controller firmware.
- **Qt platform-plugin error:** run from your desktop session, not a root shell. Remove a custom `QT_PLUGIN_PATH` inherited from another app and ensure your system update completed.
- **Firmware failed to boot:** use your retained backup and the [wired bootloader recovery procedure](recovery.md).

## Files and removal

App versions: `~/.local/share/ultimate2-studio/application/releases/`. `current` selects the active version and `previous` the rollback version. The launcher points at `application/launch`. `$XDG_DATA_HOME` is honored when set.

Controller backups, firmware downloads and Hybrid exports remain under the separate `~/.local/share/ultimate2-studio` data folders. Qt stores appearance/update preferences in the normal per-user configuration. Do not upload dumps, pairing data or private backups to GitHub.

To remove the app, remove `~/.local/share/applications/ultimate2-studio.desktop` and only the `application` subfolder above. Keep the other data folders for recovery. The optional system rule is `/etc/udev/rules.d/70-ultimate2-studio.rules`; removing it requires administrator privileges and reloading udev rules.

## Developer/source-checkout installation

For development or a deliberate checkout installation:

```sh
sudo pacman -Syu --needed git python python-pip pyside6 python-evdev hidapi base-devel linux-api-headers polkit
git clone --recurse-submodules https://github.com/Filer2021/Ultimate2Studio.git
cd Ultimate2Studio
./scripts/install --arch
./run-studio
```

This keeps the developer workflow; the updater never runs `git pull` over your checkout or discards local changes. Use the recommended installer for an app-managed copy.
