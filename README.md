# Dotfiles

Personal dotfiles managed with [GNU Stow](https://www.gnu.org/software/stow/) and automated installation scripts.

Compatible with [dotfiles_ansible_installer](https://github.com/zacsek/dotfiles_ansible_installer).

---

## Packages

| Package | Description |
|---|---|
| [`screenshots`](./screenshots) | Automatic screenshot file path copier for Wayland/CopyQ |
| [`kvm`](./kvm) | Keyboard-only KVM switch: share phoenix's keyboard/mouse with blade over SSH |
| [`display-switch`](./display-switch) | Monitor follows the USB switch: [display-switch](https://github.com/haimgel/display-switch) config + user service (PC on DP, work laptop on HDMI 2) |
| [`sh`](./sh) | Shell configurations (`zsh`, `bash`, aliases, completions, environment) |
| [`nvim`](./nvim) | Neovim configuration based on [NvChad](https://nvchad.com/) |
| [`vim`](./vim) | Classic Vim setup with plugins |
| [`git`](./git) | Git configuration |
| [`mise`](./mise) | [Mise-en-place](https://mise.jdx.dev/) tool manager configs |
| [`nix-home-manager`](./nix-home-manager) | Nix Home Manager configuration and flakes |
| [`claude`](./claude) | Claude Code skill (`dotfiles`) describing this repo for quick config edits |

---

## Installation

Run the discovery & stow installer script:

```bash
./install.sh
```

To install for root as well:
```bash
./install.sh --root
```

Or stow individual packages manually:
```bash
stow -t ~ screenshots
```

---

## Package Details

### KVM switch (`kvm/`)

Keyboard-only switch that shares phoenix's keyboard and mouse with the `blade` laptop over SSH (`Mod+Shift+Right` → blade, `Mod+Shift+Left` → back). See **[KVM_SWITCH.md](./KVM_SWITCH.md)** for how it works, install steps for both machines, and troubleshooting.

### Sonos audio output (not stowed)

Makes the Sonos Play:1 selectable as a **Sonos** output in the sound dropdown. AirConnect's `airupnp` bridge runs as a systemd user service and presents the speaker as an AirPlay receiver; PipeWire's `raop-discover` module (`pipewire-zeroconf`) then adds it as an output. The `yt2sonos` shell function plays a single YouTube video's audio on the speaker. The service and PipeWire config live outside this repo, so see **[SONOS.md](./SONOS.md)** for their full contents, setup steps, firewall rule, troubleshooting and removal.

### Screenshots (`screenshots/`)

A lightweight daemon that monitors `~/Pictures/Screenshots/` using Linux kernel `inotify`. When a screenshot is saved (e.g. from Niri), it:
1. Sends a desktop notification with a thumbnail preview.
2. Leaves the screenshot **image** as the active clipboard selection and slot `0` (top item) in [CopyQ](https://github.com/hluk/CopyQ).
3. Adds the full file path as slot `1` in CopyQ right below the image (not selected), deduplicating older copies. If the image never shows up in CopyQ, the path goes to slot `0` instead.

#### Files:
- `.local/bin/screenshot-path-watcher.py` — Python inotify watcher daemon.
- `.config/systemd/user/screenshot-path-watcher.service` — Systemd user unit for automatic background execution.

#### Enabling the Service:
```bash
systemctl --user daemon-reload
systemctl --user enable --now screenshot-path-watcher.service
```

#### Dependencies:
- `python3`
- `wl-clipboard` (`wl-copy`)
- `copyq` *(optional, if using CopyQ clipboard manager)*
- `libnotify` (`notify-send`)
