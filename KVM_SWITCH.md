# KVM switch (phoenix → blade)

Shares phoenix's keyboard and mouse with the `blade` laptop, which sits to its right. Both machines run CachyOS + niri.

Switching is **keyboard-only**. Moving the mouse to a screen edge does nothing.

| Keys | Action |
|---|---|
| `Mod+Shift+Right` | Send all input to blade. The switch happens once you release the keys. |
| `Mod+Shift+Left` | Bring input back to phoenix. |

## How it works

```
phoenix                                          blade
┌─────────────────────────┐   ssh blade (-tt)   ┌──────────────────────────┐
│ kvm-switch.py           │ ──────────────────► │ kvm-sink.py              │
│  reads /dev/input/event*│  "type code value"  │  replays via /dev/uinput │
│  EVIOCGRAB while remote │   lines per event   │  ("kvm-switch keyboard", │
│  (system service)       │                     │   "kvm-switch mouse")    │
└─────────────────────────┘                     └──────────────────────────┘
```

- `kvm-switch.py` watches every keyboard and mouse on phoenix, re-scanning every 2s for hotplugged devices.
  - **Switching to blade:** after the combo is released, it grabs the devices exclusively. niri on phoenix stops seeing them, and their events go to blade. Waiting for the release keeps niri from ending up with stuck keys.
  - **Switching back:** it sends key-up events to blade for everything still pressed there, then ungrabs.
- It forwards key presses, mouse buttons, relative motion and scroll, including hi-res wheel events. It doesn't forward key repeat; blade's compositor generates its own.
- The SSH connection stays open permanently.
  - It tries `blade` first (Wi-Fi, 192.168.3.10), then `blade_lan` (wired, 192.168.178.10). Both are in `~/.ssh/config` and use `~/.ssh/id_ed25519_blade` with no agent needed.
  - It retries every 3s when blade is offline.
  - If the connection drops while you're on blade, input falls back to phoenix automatically.
- `-tt` plus `stty raw -echo` on the far side forces a pty, which makes ssh set `TCP_NODELAY`. Without it, Nagle's algorithm adds lag to mouse motion.
- Because everything goes over SSH, the traffic is encrypted and authenticated, and no firewall ports (ufw) need opening.
- The sink is started on demand by phoenix, so blade runs no service of its own.

## Files

| Path (in `kvm/`) | Where it runs |
|---|---|
| `.local/bin/kvm-switch.py` | phoenix daemon |
| `.local/bin/kvm-sink.py` | blade (copied, since blade has no dotfiles checkout) |
| `.config/kvm/kvm-switch.service` | phoenix, installed into `/etc/systemd/system/` |

## Install

### phoenix

```bash
stow -d ~/.dotfiles -t ~ kvm
sudo install -m644 ~/.config/kvm/kvm-switch.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kvm-switch.service
```

It's a **system** unit with `User=zacsek` and `SupplementaryGroups=input openrazer`, so it starts at boot and can read the input devices. The user account itself is not added to those groups, because that would let any user process read keystrokes. The Razer DSV2 Pro nodes belong to the `openrazer` group, not `input`.

### blade

Requires `sshd` (enabled) and `python-evdev`. `/dev/uinput` is writable by the logged-in seat user via a uaccess ACL from Steam's udev rule.

```bash
ssh blade 'mkdir -p ~/.local/bin'
scp ~/.dotfiles/kvm/.local/bin/kvm-sink.py blade:.local/bin/
ssh blade 'chmod +x ~/.local/bin/kvm-sink.py'
```

Re-run the `scp` whenever `kvm-sink.py` changes, then restart the service on phoenix.

## Configuration

At the top of `kvm-switch.py`:

- `REMOTE_HOSTS`: SSH aliases to try, in order.
- `MODS`, `SHIFTS`, `KEY_TO_REMOTE`, `KEY_TO_LOCAL`: the hotkeys.

After editing: `sudo systemctl restart kvm-switch`.

## Troubleshooting

```bash
journalctl -u kvm-switch -f          # "using <device>", "connected to blade", "input -> remote/local"
sudo systemctl stop kvm-switch       # emergency: always releases the grab
ssh blade 'pgrep -af kvm-sink'       # is the sink running on blade?
```

- **A device is missing from the log:** check its group with `ls -l /dev/input/eventN` and add the group to `SupplementaryGroups`.
- **Mouse feels laggy:** both ends are on Wi-Fi. Dock blade on ethernet; the switch then falls back to `blade_lan` after a reconnect.
- **`Mod+Shift+Left/Right` in niri:** these are F&F's `focus-monitor-left/right`. Phoenix has one monitor, so they do nothing there.
