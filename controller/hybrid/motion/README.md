# Gyro-routing research prototype — not part of beta.1

This isolated integer-only core models gyro → relative mouse, left stick or right stick. A caller selects the Normal/held profile and link-ready state. Entering/leaving a layer, changing the target or reconnecting returns a reset barrier; integration must clear queued mouse deltas on that signal. Released/off mode emits no motion. Fractional counts are retained, elapsed time is bounded to 25 ms, pointer deltas are bounded and stick contributions saturate while preserving the other stick. Gain, noise threshold, bias, yaw/roll choice and inversion are modeled. Physical units/frame/calibration follow the community interpretation and still require bench verification.

The ASan/UBSan host test passes **38,543 checks**, including time-step equivalence, hold/release, reconnect, bias/noise, both stick targets and signed extrema. The current TC32 core is **366 bytes**, with no extra helper symbols. Beta.1 has only **94 bytes** free in the main audited region, before adding any gyro storage/management/UI integration. The owner explicitly prefers retaining all existing modes; gyro is not included in this beta.

Reproduce outside Git:

```sh
.venv/bin/python scripts/probe-hybrid-motion \
  --output "$HOME/.local/share/ultimate2-studio/research/gyro-probe-new"
```

Add `--host-only` without a TC32 toolchain. The script never opens hardware, changes settings or emits `build.json`/patch files. Its JSON always marks `flashable: false`. It must not appear in Studio's firmware selector. Nothing here proves on-device gyro sensitivity, drift, radio timing or end-to-end release behavior.
