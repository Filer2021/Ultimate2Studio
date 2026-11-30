# Controller backup and recovery

Use **Firmware** for the guided workflow. Connect one bootloader at a time. On a powered-off controller, hold LB + RB while plugging the data cable directly into the computer. Release the buttons after connection. Studio requires USB 2dc8:3208, logical PID 0x6012, verified bootloader, idle metadata, an erased sector tail and a recognized application hash.

The backup transaction reads the complete flash twice through the same controller handle. Both reads must agree. Studio writes the following files into one timestamped private directory below `$XDG_DATA_HOME/ultimate2-studio/backups` (default `~/.local/share/ultimate2-studio/backups`). Each file is mode 0600. Each archive directory is mode 0700. A completed archive appears only after disk verification.

| File | Verification |
| --- | --- |
| flash.bin | 524,288 bytes, full SHA-256 in manifest |
| application.bin | 145,408 bytes, equals the application slice of flash.bin |
| stock.bin | Exact pinned stock v1.10 application. If already on a community build, Studio requires a previously saved verified stock image. |
| manifest.json | Capture time, path, logical PID, source distribution and image hashes |

Keep full backups private. They can contain Bluetooth bonds and device-specific data. **Recovery → Verify selected backup** checks the archive again. A copy of the whole directory can be kept on private external storage. An intact archive copied back under the backup root is discoverable by Studio.

**Back up and validate** applies the selected patch in memory, validates the expected result and invokes the upstream read-only dry run. **Install firmware** or **Restore stock** requires a separate confirmation identifying target, sector count and archive. The application reopens the saved files and compares the live flash on the held handle with that backup before issuing an erase. Every changed sector is read back. The end check compares the entire chip to the expected bytes. A disconnect or mismatch ends the attempt.

| Condition | Recovery boundary |
| --- | --- |
| Ordinary freeze | Power-cycle. Check whether normal USB enumeration resumes. |
| Recognized community application, working bootloader | Select stock v1.10, back up, dry-run, confirm and verify. This restores the application. Mode and pairing data outside it persist. |
| Interrupted write or unrecognized app | Preserve the original archive and activity log. Studio refuses ordinary installation. Upstream has an explicit interrupted-flash recovery override. An owner-assisted diagnosis and exact stock base are required before considering it. |
| Bootloader or flash chip failure | USB recovery depends on a functioning bootloader and readable flash. A full dump alone does not verify an electrical recovery procedure. |
| Secondary MCU, receiver or hardware failure | Diagnose the affected component separately. This controller workflow writes only the supported application sectors. |

SWire/SWS pad identification, voltage, wiring and programmer verification remain research items. There is no verified board-level recovery procedure for this physical unit.
