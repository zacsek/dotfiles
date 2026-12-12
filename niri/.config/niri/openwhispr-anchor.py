#!/usr/bin/env python3
"""Keep OpenWhispr's overlay in the bottom-right corner of the screen.

niri grows floating windows right and down, which would push the recording panel
off-screen. When idle, the 40px button sits at the left of a transparent 208x120
window, so that window deliberately hangs over the screen edge (see cfg/rules.kdl).
Moves only when the overlay appears or changes size, so it can still be dragged.
Started by openwhispr.sh; exits once OpenWhispr has quit.
"""
import fcntl
import json
import os
import subprocess
import sys
import time

MARGIN = 16           # gap between the visible button/panel and the screen edge
PADDING = 12          # transparent border inside the window
IDLE_SIZE = (208, 120)
IDLE_BUTTON_RIGHT = 52  # right edge of the idle button, from the window's left

lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "openwhispr-anchor.lock"), "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(0)  # already running


def niri(*args):
    return json.loads(subprocess.run(["niri", "msg", "--json", *args], capture_output=True, text=True).stdout)


def app_running():
    return subprocess.run(["pgrep", "-x", "open-whispr-app"], stdout=subprocess.DEVNULL).returncode == 0


def overlay():
    """(id, size, position) of the overlay, or None while it is hidden."""
    for win in niri("windows"):
        if win["app_id"] == "open-whispr" and win["title"] == "Voice Recorder":
            layout = win["layout"]
            if layout["tile_pos_in_workspace_view"]:
                return win["id"], tuple(layout["tile_size"]), layout["tile_pos_in_workspace_view"]
    return None


# niri takes positions relative to the area left free by the bar, but reports them
# relative to the whole screen. The difference is learned from the first move.
offset = [0, 0]


def place():
    """Move the overlay into the corner; returns its (id, size)."""
    win = overlay()
    for _ in range(6):
        if not win:
            return None
        win_id, size, pos = win
        screen = niri("focused-output")["logical"]
        right = IDLE_BUTTON_RIGHT if size == IDLE_SIZE else size[0] - PADDING
        target = (screen["width"] - MARGIN - right, screen["height"] - MARGIN - size[1] + PADDING)
        if all(abs(p - t) < 1 for p, t in zip(pos, target)):
            break
        x, y = (round(t - o) for t, o in zip(target, offset))
        subprocess.run(["niri", "msg", "action", "move-floating-window", "--id", str(win_id), f"--x={x}", f"--y={y}"])
        time.sleep(0.05)
        win = overlay()
        if win and win[1] == size:
            offset[:] = (round(win[2][0] - x), round(win[2][1] - y))
    return win and win[:2]


stream = subprocess.Popen(["niri", "msg", "--json", "event-stream"], stdout=subprocess.PIPE, text=True)
placed = None  # (id, size) last put in the corner
seen = False
try:
    for line in stream.stdout:
        event = json.loads(line)
        if not event.keys() & {"WindowsChanged", "WindowOpenedOrChanged", "WindowLayoutsChanged", "WindowClosed"}:
            continue
        win = overlay()
        if not win:
            placed = None
            if seen and not app_running():
                break
        elif win[:2] != placed:
            seen = True
            placed = place()
finally:
    stream.terminate()
