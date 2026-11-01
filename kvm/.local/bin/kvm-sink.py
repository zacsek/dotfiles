#!/usr/bin/env python3
"""Remote end of kvm-switch.py: replays "type code value" lines from stdin through uinput.

Started over SSH by kvm-switch.py; exits (releasing every key) when the connection drops.
"""
import sys
import termios
import tty

from evdev import UInput
from evdev import ecodes as e

BUTTONS = range(e.BTN_MISC, e.BTN_GEAR_UP + 1)
# skip the button and BTN_TRIGGER_HAPPY ranges so udev doesn't tag the keyboard as a joystick
KEYS = [*range(1, e.BTN_MISC), *range(e.KEY_OK, e.BTN_TRIGGER_HAPPY)]


def is_button(code):
    return code in BUTTONS


def main():
    if sys.stdin.isatty():
        tty.setraw(sys.stdin.fileno(), termios.TCSANOW)  # binary-safe, no echo

    kbd = UInput({e.EV_KEY: KEYS}, name="kvm-switch keyboard")
    mouse = UInput(
        {
            e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE, e.BTN_SIDE, e.BTN_EXTRA,
                       e.BTN_FORWARD, e.BTN_BACK, e.BTN_TASK],
            e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL,
                       e.REL_WHEEL_HI_RES, e.REL_HWHEEL_HI_RES],
        },
        name="kvm-switch mouse",
    )
    print("ready", flush=True)

    pressed = set()
    dirty = set()
    try:
        for line in sys.stdin.buffer:
            try:
                t, c, v = map(int, line.split())
            except ValueError:
                continue
            if t == e.EV_SYN:
                for dev in dirty:
                    dev.syn()
                dirty.clear()
                continue
            dev = mouse if t == e.EV_REL or is_button(c) else kbd
            if t == e.EV_KEY:
                (pressed.add if v else pressed.discard)((dev, c))
            dev.write(t, c, v)
            dirty.add(dev)
    finally:
        for dev, c in pressed:
            dev.write(e.EV_KEY, c, 0)
            dev.syn()
        kbd.close()
        mouse.close()


if __name__ == "__main__":
    main()
