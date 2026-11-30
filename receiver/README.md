# Ultimate 2 Wireless receiver research

The owner's receiver exposes USB 2dc8:6013 and reported firmware v1.06. Studio reads status and can use the stock controller configuration transport through a responding receiver. Firmware backup, erase, flash and restore in Studio are controller-only operations.

The upstream `patches/u2bt_dongle` and `tools/u2bt_*` target a different Ultimate 2 Bluetooth receiver. Work on the Wireless receiver starts with hardware identification, processor, bootloader, flash layout, recovery and read-only packet observations. Whether its stock radio packets can support Hybrid Input requires measurement.
