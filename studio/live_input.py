"""Decode the gamepad's Linux event stream without grabbing it from games."""

from time import monotonic

from evdev import InputDevice, ecodes as ev
from ultimate2.gui.live_input import BTN_NAMES
from ultimate2.gui.catalog import DISPLAY

BUTTONS = {
    **BTN_NAMES,
    ev.BTN_DPAD_UP: "Up",
    ev.BTN_DPAD_DOWN: "Down",
    ev.BTN_DPAD_LEFT: "Left",
    ev.BTN_DPAD_RIGHT: "Right",
    ev.BTN_TL2: "LT",
    ev.BTN_TR2: "RT",
}


# Physically verified on the Ultimate 2 Wireless receiver in DInput.
DINPUT_BUTTONS = {ev.BTN_TRIGGER_HAPPY1: "P3", ev.BTN_TRIGGER_HAPPY2: "P4", ev.BTN_Z: "P2", ev.BTN_C: "P1"}


class GamepadInput:
    def __init__(self, node):
        self.device = InputDevice(node)
        try:
            self.axes = {}
            self.keys = set()
            self.dropped = False
            self.last_press = {}
            self.last = ""
            self.reset()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.device.close()

    def reset(self):
        self.ranges = dict(self.device.capabilities().get(ev.EV_ABS, []))
        self.names = {
            ev.ABS_X: "LX",
            ev.ABS_Y: "LY",
            ev.ABS_RX: "RX",
            ev.ABS_RY: "RY",
            ev.ABS_Z: "LT",
            ev.ABS_RZ: "RT",
            ev.ABS_HAT0X: "Hat X",
            ev.ABS_HAT0Y: "Hat Y",
        }
        if ev.ABS_RX not in self.ranges and ev.ABS_RY not in self.ranges:
            self.names.update({ev.ABS_Z: "RX", ev.ABS_RZ: "RY", ev.ABS_BRAKE: "LT", ev.ABS_GAS: "RT"})
        self.buttons = dict(BUTTONS)
        if getattr(getattr(self.device, "info", None), "product", None) == 0x6012:
            self.buttons.update(DINPUT_BUTTONS)
        self.last_press.clear()
        self.keys = {self.button_name(code) for code in self.device.active_keys() if code >= ev.BTN_MISC}
        self.axes.clear()
        for code, info in self.ranges.items():
            self.axis(code, info.value)

    def button_name(self, code):
        name = ev.BTN.get(code, f"Button {code}")
        return self.buttons.get(code, name[0] if isinstance(name, tuple) else name)

    def axis(self, code, value):
        name = self.names.get(code)
        info = self.ranges.get(code)
        if name is None or info is None or info.max <= info.min:
            return
        unit = max(0, min(1, (value - info.min) / (info.max - info.min)))
        self.axes[name] = unit if name in ("LT", "RT") else 2 * unit - 1

    @property
    def pressed(self):
        down = self.keys.copy()
        for axis, neg, pos in (("Hat X", "Left", "Right"), ("Hat Y", "Up", "Down")):
            v = self.axes.get(axis, 0)
            if abs(v) > 0.5:
                down.add(pos if v > 0 else neg)
        for trigger in ("LT", "RT"):
            if self.axes.get(trigger, 0) > 0.04:
                down.add(trigger)
        return down

    @property
    def flashes(self):
        cutoff = monotonic() - 0.15
        return {name for name, stamp in self.last_press.items() if stamp >= cutoff}

    def consume(self, event):
        if event.type == ev.EV_SYN and event.code == ev.SYN_DROPPED:
            self.dropped = True
        elif self.dropped:
            if event.type == ev.EV_SYN and event.code == ev.SYN_REPORT:
                self.reset()
                self.dropped = False
        elif event.type == ev.EV_KEY and event.code >= ev.BTN_MISC:
            name = self.button_name(event.code)
            if event.value:
                self.keys.add(name)
                self.last_press[name] = monotonic()
            else:
                self.keys.discard(name)

            self.last = DISPLAY.get(name, name) + (" pressed" if event.value else " released")
        elif event.type == ev.EV_ABS:
            self.axis(event.code, event.value)

    def poll(self):
        try:
            for event in self.device.read():
                self.consume(event)
        except BlockingIOError:
            pass
