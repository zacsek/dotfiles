# Manual Software Installations

This document tracks specific manual installation instructions or workarounds needed for this dotfiles environment (e.g. CachyOS / Wayland / Niri).

---

## Maestral (Dropbox Client)

The official Dropbox Linux client uses outdated X11 tray protocols which do not work on modern Wayland compositors (like Niri) without bloated proxies. **Maestral** is an open-source, lightweight Python client for Dropbox that has native Wayland support and a working tray icon.

### Installation on CachyOS / Arch Linux
Because this environment uses `mise` to manage Python versions, building Maestral from the AUR can fail with `No module named build` (because `paru` will attempt to use the `mise` python instead of the system python). Additionally, Maestral's test suite currently fails on some machines.

Use this command to temporarily bypass `mise` and skip the broken unit tests:

```bash
env PATH="/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/bin/site_perl:/usr/bin/vendor_perl:/usr/bin/core_perl" paru -S --mflags="--nocheck" maestral maestral-qt
```

### Post-Installation
After it successfully installs, start the GUI and follow the browser prompts to link your Dropbox account:

```bash
maestral gui
```

*(Note: Maestral is already configured to autostart silently in `niri/cfg/autostart.kdl`)*

---

## OpenWhispr (voice dictation)

`mise` installs the app itself (see `mise/.config/mise/config.toml`). It also needs **ydotool**, otherwise it shows a "Wayland Paste Setup" popup on every start:

```bash
sudo pacman -S ydotool
systemctl --user enable --now ydotool.service
```

The popup also suggests joining the `input` group. That isn't needed, and it would let every program you run read all keystrokes.

*(Note: OpenWhispr is not autostarted. `Mod+Alt+Space` starts it hidden on first use, see `niri/openwhispr.sh`)*

---

## display-switch (monitor follows the USB switch)

The `display-switch` package holds only the config and the user service. Build the binary into `~/.local/bin`, then enable the service:

```bash
cargo install --locked --root ~/.local --git https://github.com/haimgel/display-switch
stow -d ~/.dotfiles -t ~ display-switch
systemctl --user enable --now display-switch.service
```

Needs read/write access to `/dev/i2c-*` (works out of the box here) and DDC/CI turned on in the monitor menu.
