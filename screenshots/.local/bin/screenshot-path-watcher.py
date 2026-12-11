#!/usr/bin/env python3
import ctypes
import os
import struct
import subprocess
import sys
import threading
import time

SCREENSHOT_DIR = os.path.expanduser("~/Pictures/Screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# Inotify constants - only listen to CLOSE_WRITE to avoid duplicate triggers
IN_CLOSE_WRITE = 0x00000008
EVENT_FMT = "iIII"
EVENT_SIZE = struct.calcsize(EVENT_FMT)

# Debounce tracking: filepath -> timestamp
last_processed = {}
lock = threading.Lock()

def copyq_eval(script):
    r = subprocess.run(["copyq", "eval", script], capture_output=True, text=True, check=False)
    return r.stdout.strip()

def process_screenshot(filepath):
    try:
        # 1. Send desktop notification once
        subprocess.run([
            "notify-send",
            "-a", "Screenshot",
            "-i", filepath,
            "Screenshot Copied",
            f"Image + path in the clipboard; path in primary (middle-click)\n{filepath}"
        ], check=False)

        # 2. Wait (up to ~2s) for Niri's copy of THIS screenshot to land in CopyQ as the top item.
        #    The image stays at row 0 and remains the active clipboard selection.
        #    Niri encodes the clipboard PNG separately from the file, so the bytes differ slightly;
        #    match on size (observed within ~1%) so an older image on top isn't mistaken for it.
        file_size = os.path.getsize(filepath)
        image_on_top = False
        for _ in range(20):
            top_size = copyq_eval(
                'print(str(read("?", 0)).indexOf("image/png") >= 0 ? read("image/png", 0).length : -1)'
            )
            if top_size.lstrip("-").isdigit() and int(top_size) > 0 \
                    and abs(int(top_size) - file_size) <= 0.05 * file_size:
                image_on_top = True
                break
            time.sleep(0.1)

        # 3. Make ONE clipboard entry carrying both formats:
        #      image/png  -> apps that take images (browser, GIMP, Claude Code's Ctrl+V)
        #      text/plain -> text pastes (terminal Shift+Insert); Claude Code turns the path into an image
        #    Old path-only items are removed first so history doesn't fill with duplicates.
        #    If no image showed up, fall back to a path-only item on top.
        escaped_path = filepath.replace("\\", "\\\\").replace('"', '\\"')
        attach = f'change(0, "text/plain", "{escaped_path}");' if image_on_top \
            else f'insert(0, "{escaped_path}");'
        copyq_eval(f"""
        for (var i = 10; i >= 0; --i) {{
            if (str(read("?", i)).indexOf("image/png") < 0
                    && str(read("text/plain", i)) === "{escaped_path}") {{
                remove(i);
            }}
        }}
        {attach}
        select(0);
        """)

        # 4. Primary selection gets the path too, so middle-click pastes it.
        #    wl-copy forks and keeps serving it until something else is selected.
        subprocess.run(["wl-copy", "--primary", filepath], check=False)

    except Exception as e:
        print(f"Error processing screenshot: {e}", file=sys.stderr)

def on_screenshot_event(filepath):
    now = time.time()
    with lock:
        stale = [k for k, v in last_processed.items() if now - v > 10.0]
        for k in stale:
            del last_processed[k]

        if filepath in last_processed and (now - last_processed[filepath]) < 3.0:
            return
        last_processed[filepath] = now

    threading.Thread(target=process_screenshot, args=(filepath,), daemon=True).start()

def watch_inotify():
    libc = ctypes.CDLL("libc.so.6")
    fd = libc.inotify_init()
    if fd < 0:
        raise OSError("Failed to initialize inotify")

    wd = libc.inotify_add_watch(fd, SCREENSHOT_DIR.encode("utf-8"), IN_CLOSE_WRITE)
    if wd < 0:
        os.close(fd)
        raise OSError(f"Failed to watch directory: {SCREENSHOT_DIR}")

    try:
        while True:
            data = os.read(fd, 4096)
            if not data:
                break

            offset = 0
            while offset + EVENT_SIZE <= len(data):
                wd_ev, mask_ev, cookie, name_len = struct.unpack_from(EVENT_FMT, data, offset)
                name_bytes = data[offset + EVENT_SIZE : offset + EVENT_SIZE + name_len]
                filename = name_bytes.split(b"\x00", 1)[0].decode("utf-8", errors="ignore")
                offset += EVENT_SIZE + name_len

                if filename.endswith(".png"):
                    full_path = os.path.join(SCREENSHOT_DIR, filename)
                    on_screenshot_event(full_path)
    finally:
        os.close(fd)

def watch_fallback():
    last_file = None
    while True:
        try:
            files = [
                os.path.join(SCREENSHOT_DIR, f)
                for f in os.listdir(SCREENSHOT_DIR)
                if f.endswith(".png")
            ]
            if files:
                newest = max(files, key=os.path.getctime)
                if last_file is not None and newest != last_file:
                    on_screenshot_event(newest)
                last_file = newest
        except Exception:
            pass
        time.sleep(1)

def main():
    try:
        watch_inotify()
    except Exception as e:
        print(f"Inotify failed ({e}), falling back to polling.", file=sys.stderr)
        watch_fallback()

if __name__ == "__main__":
    main()
