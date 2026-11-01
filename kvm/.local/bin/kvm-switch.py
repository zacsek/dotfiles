#!/usr/bin/env python3
"""Keyboard-only KVM switch: share this machine's keyboard and mouse with remote hosts.

Mod+Shift+Right sends all input to the remote machine, Mod+Shift+Left brings it back.
There is no screen-edge crossing. While remote, the local input devices are grabbed
(EVIOCGRAB) and their events are streamed over SSH to kvm-sink.py, which replays them
through uinput. Needs read access to /dev/input/event* (groups `input`, `openrazer`).
"""
import asyncio
import os
import subprocess
import sys

import evdev
from evdev import ecodes as e

# SSH host aliases (~/.ssh/config), tried in order: wifi 192.168.3.10, then wired 192.168.178.10
REMOTE_HOSTS = ["blade", "blade_lan"]
SINK = "~/.local/bin/kvm-sink.py"

MODS = {e.KEY_LEFTMETA, e.KEY_RIGHTMETA}
SHIFTS = {e.KEY_LEFTSHIFT, e.KEY_RIGHTSHIFT}
KEY_TO_REMOTE = e.KEY_RIGHT
KEY_TO_LOCAL = e.KEY_LEFT

RESCAN_SECONDS = 2
RECONNECT_SECONDS = 3


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def is_input_device(dev):
    caps = dev.capabilities()
    keys = set(caps.get(e.EV_KEY, []))
    rels = set(caps.get(e.EV_REL, []))
    return e.KEY_A in keys or (e.REL_X in rels and e.BTN_LEFT in keys)


class Switch:
    def __init__(self):
        self.devices = {}  # path -> InputDevice
        self.held = set()  # physically held keys/buttons (all devices)
        self.sent = set()  # keys/buttons currently pressed on the remote
        self.remote = False
        self.pending_remote = False
        self.proc = None

    # --- remote connection -------------------------------------------------

    async def connect_loop(self):
        while True:
            for host in REMOTE_HOSTS:
                # -tt + raw tty on the far side gives TCP_NODELAY (no Nagle lag on mouse motion)
                self.proc = await asyncio.create_subprocess_exec(
                    "ssh", "-tt", "-e", "none",
                    "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
                    "-o", "ServerAliveInterval=2", "-o", "ServerAliveCountMax=3",
                    host, f"stty raw -echo; exec python3 {SINK}",
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )
                # the sink prints "ready" once its uinput devices exist
                try:
                    line = await asyncio.wait_for(self.proc.stdout.readline(), 8)
                except asyncio.TimeoutError:
                    line = b""
                if b"ready" in line:
                    log(f"connected to {host}")
                    await self.proc.stdout.read()  # drain until EOF
                    log(f"lost connection to {host}")
                if self.proc.returncode is None:
                    self.proc.kill()
                await self.proc.wait()
                self.proc = None
                self.go_local()
            await asyncio.sleep(RECONNECT_SECONDS)

    def connected(self):
        return self.proc is not None and self.proc.returncode is None

    def send(self, events):
        if not self.connected():
            self.go_local()
            return
        try:
            self.proc.stdin.write("".join(f"{t} {c} {v}\n" for t, c, v in events).encode())
        except (BrokenPipeError, ConnectionResetError):
            self.go_local()

    # --- switching ---------------------------------------------------------

    def set_grab(self, dev, grab):
        try:
            dev.grab() if grab else dev.ungrab()
        except OSError:
            pass

    def go_remote(self):
        self.pending_remote = False
        if self.remote or not self.connected():
            return
        for dev in self.devices.values():
            self.set_grab(dev, True)
        self.remote = True
        log("input -> remote")

    def go_local(self):
        self.pending_remote = False
        if not self.remote:
            return
        self.remote = False
        if self.sent and self.connected():
            self.send([(e.EV_KEY, c, 0) for c in self.sent] + [(e.EV_SYN, e.SYN_REPORT, 0)])
        self.sent.clear()
        for dev in self.devices.values():
            self.set_grab(dev, False)
        log("input -> local")

    def combo(self, key):
        return key in self.held and self.held & MODS and self.held & SHIFTS

    # --- input -------------------------------------------------------------

    def handle(self, ev):
        if ev.type == e.EV_KEY:
            if ev.value == 1:
                self.held.add(ev.code)
            elif ev.value == 0:
                self.held.discard(ev.code)

            if ev.value == 1 and self.combo(KEY_TO_LOCAL):
                self.go_local()
                return
            if ev.value == 1 and self.combo(KEY_TO_REMOTE):
                # grab only after the combo is released, so niri never sees stuck keys
                self.pending_remote = not self.remote
                return
            if self.pending_remote and not self.held:
                self.go_remote()
                return

        if not self.remote:
            return
        if ev.type == e.EV_KEY:
            if ev.value == 2:
                return  # the remote compositor does its own key repeat
            if ev.value == 1:
                self.sent.add(ev.code)
            elif ev.code in self.sent:
                self.sent.discard(ev.code)
            else:
                return  # release of a key pressed before switching
        elif ev.type not in (e.EV_REL, e.EV_SYN):
            return
        self.send([(ev.type, ev.code, ev.value)])

    async def read_device(self, path, dev):
        try:
            async for ev in dev.async_read_loop():
                self.handle(ev)
        except OSError:
            pass
        log(f"removed {dev.name}")
        self.devices.pop(path, None)
        try:
            dev.close()
        except OSError:
            pass

    async def scan_loop(self):
        while True:
            for path in evdev.list_devices():
                if path in self.devices:
                    continue
                try:
                    dev = evdev.InputDevice(path)
                except OSError:
                    continue
                if not is_input_device(dev):
                    dev.close()
                    continue
                log(f"using {dev.name} ({path})")
                self.devices[path] = dev
                if self.remote:
                    self.set_grab(dev, True)
                asyncio.create_task(self.read_device(path, dev))
            await asyncio.sleep(RESCAN_SECONDS)


async def main():
    switch = Switch()
    await asyncio.gather(switch.scan_loop(), switch.connect_loop())


if __name__ == "__main__":
    os.umask(0o077)
    asyncio.run(main())
