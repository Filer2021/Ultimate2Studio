# Windows Hybrid investigation: offline size probe

This directory contains **no flashable release**. Current Hybrid beta.3 remains unchanged. The probe does not open hardware, alter a checkout/submodule, install firmware or retain a patch JSON.

The [new upstream Elite-modern format](https://github.com/ClosetPie107/8bitdo-u2w-custom-firmware/tree/80fa983b7acfe44ee83dfb2a1b2adf657053edf9) provides a concrete Windows XInput route. Credit to **ClosetPie107 and contributors**, under the [upstream MIT license](../../upstream/LICENSE). The probe verifies the full SHA-256 of that revision’s `patches/u2w/elite.c`, parses only its 219-byte descriptor as data, and uses it in a temporary copy of the existing Hybrid sources. No downloaded code is executed.

The probe retains native Home+B and the old Apple-format Home+X. Only Hybrid’s identity/report map changes to modern `045e:0b22`. Its 19-byte body is assembled from the existing Elite conversion, moving the paddle bitmap to byte 18 and clearing the profile byte. This is a **size experiment**, without the reconnect repair or Windows/Linux/Apple qualification. It does not change the maintained firmware sources or bypass their size limits.

## Reproduce locally

Requires the existing TC32 toolchain, initialized pinned submodules and a private exact stock v1.10 application image. Keep the output outside Git checkouts. Download the immutable, MIT-licensed upstream C file separately:

```sh
curl -fLo /tmp/upstream-elite-windows.c \
  https://raw.githubusercontent.com/ClosetPie107/8bitdo-u2w-custom-firmware/80fa983b7acfe44ee83dfb2a1b2adf657053edf9/patches/u2w/elite.c
python3 controller/hybrid/windows/probe.py \
  --upstream-elite /tmp/upstream-elite-windows.c \
  --base /path/to/private/verified/stock.bin \
  --output /tmp/studio-windows-size-probe
```

On 2026-12-02 the target compiler measured **12,436 / 12,224 bytes** in the main cave: **212 bytes over**, before durable subscription handling. The size guard rejects the image. `probe.json` and `build.txt` record the result; any generated patch JSON is deleted. Even a future fitting result is not installable/qualified through this tool.

This establishes the cost of the straightforward port, not a hardware impossibility. Further work must recover enough code space without dropping existing features, implement encrypted per-bond notification restoration, validate protected flash/stack/RAM/callbacks and restoration, then separately qualify the modified Hybrid implementation on real Windows hardware. Keep the working beta.3 Linux/iPhone path available. [Windows report and remaining checks](../../../docs/windows-bluetooth.md).
