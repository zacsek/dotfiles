# Sonos as a desktop audio output

Makes the Sonos Play:1 ("Living Room", `192.168.178.41`) show up as an output called **Sonos** in the
sound output dropdown (Noctalia audio menu, `pavucontrol`). Pick it, and all desktop audio, including YouTube in
the browser, plays on the speaker.

A separate shell function, `yt2sonos`, plays a single YouTube video's audio on the speaker without routing desktop
audio. See [Playing one YouTube video](#playing-one-youtube-video-yt2sonos).

> **Not stowed.** None of the files below are in this repo yet, except `yt2sonos`. This page holds their full contents
> so they can be recreated on a fresh install.

---

## How it works

The Play:1 doesn't support AirPlay, and PipeWire can't stream to Sonos/UPnP directly. A bridge connects the two:

```
app audio ─► PipeWire ─► RAOP sink "Sonos" ─AirPlay─► airupnp (localhost) ─HTTP stream─► Sonos Play:1
                 ▲                                         │
                 └──── raop-discover finds it via mDNS ◄───┘  (advertises the Sonos as an AirPlay receiver)
```

| Piece | What it does |
|---|---|
| `airupnp` ([AirConnect](https://github.com/philippe44/AirConnect)) | Finds Sonos/UPnP players on the LAN and advertises each one as an AirPlay receiver. It takes the AirPlay audio and serves it to the speaker as an HTTP stream. |
| `airupnp.service` (systemd **user** unit) | Runs the bridge under your own user, not root, and starts it at login. |
| `libpipewire-module-raop-discover` (pkg `pipewire-zeroconf`) | Adds every AirPlay receiver found over mDNS as a PipeWire output. |
| `ufw` rule | Lets the speaker reach the PC. Discovery replies, UPnP events and the speaker's HTTP pull of the audio are all incoming connections. |

Expect **about 2–3 s of delay**. That's fine for music and YouTube, but video will be out of sync.

---

## Setup

### 1. Find the speaker

Get its IP from the Sonos app (**Settings → System → About my system**) or with `soco-cli` (see step 7):

```bash
sonos-discover
```

A Sonos that's asleep or still connecting may not respond. If nothing is found, check that it plays from the Sonos
app and try again.

### 2. Firewall: trust the speaker

`ufw` denies incoming traffic by default, which drops the speaker's discovery replies and its connections back to
the PC. Allow everything from the speaker's IP:

```bash
sudo ufw allow from 192.168.178.41 comment 'Sonos Living Room (soco-cli, airupnp)'
```

### 3. Install PipeWire's AirPlay support (official repo)

```bash
sudo pacman -S --needed pipewire-zeroconf
```

### 4. Install `airupnp` from the upstream release

There's an AUR package (`airconnect-airupnp-bin`), but its systemd unit runs the bridge as **root**. Instead, take the
same official release zip and run it as a user service:

```bash
ver=1.11.3
tmp=$(mktemp -d)
curl -sSLo "$tmp/ac.zip" "https://github.com/philippe44/AirConnect/releases/download/$ver/AirConnect-$ver.zip"
sha256sum "$tmp/ac.zip"   # 1.11.3: acc95e4490ffd42b1ebc52ff3c276caec2bfe9972a86556183c23b725fc1952d
bsdtar -xf "$tmp/ac.zip" -C "$tmp" airupnp-linux-x86_64
install -Dm755 "$tmp/airupnp-linux-x86_64" ~/.local/bin/airupnp
rm -rf "$tmp"
~/.local/bin/airupnp -h | head -1   # prints the version
```

The checksum above is the one the AUR package pins for 1.11.3. For a newer version, compare with the AUR
`PKGBUILD` or the GitHub release page.

### 5. User service: `~/.config/systemd/user/airupnp.service`

```ini
[Unit]
Description=AirConnect AirPlay -> Sonos/UPnP bridge (makes Sonos appear as AirPlay/PipeWire output)
Documentation=https://github.com/philippe44/AirConnect
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
# bind to wired NIC (wlan0 is on the same subnet); fixed ports so the firewall rule is predictable
ExecStart=%h/.local/bin/airupnp -Z -k -b eno1:49400 -a 49410:20 -l 1000:2000 -N Sonos
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
```

| Flag | Meaning |
|---|---|
| `-Z` | Run without the interactive console (required under systemd). |
| `-k` | Exit immediately on SIGTERM, so `systemctl stop` is quick. |
| `-b eno1:49400` | Bind to the wired NIC with UPnP port 49400. Without it, airupnp may pick `wlan0`, which is on the same subnet. Change `eno1` on another machine (`ip -br addr`). |
| `-a 49410:20` | RTP/HTTP ports 49410–49429, so they're predictable. |
| `-l 1000:2000` | RTP/HTTP buffer latency in ms. Lower means less delay but more risk of dropouts. |
| `-N Sonos` | Name shown in the dropdown. It's a C format string where `%s` is the room name, so `-N "%s (Sonos)"` gives "Living Room (Sonos)". The default is "Living Room+". |

Enable it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now airupnp.service
```

Check that it found the speaker. The Sonos should show up as an AirPlay receiver:

```bash
avahi-browse -rpt _raop._tcp | grep '^='     # expect a line containing "Sonos"
```

### 6. PipeWire: `~/.config/pipewire/pipewire.conf.d/50-raop-discover.conf`

```
# Auto-discover AirPlay (RAOP) receivers on the LAN and expose them as audio sinks.
# The Sonos Play:1 appears via the airupnp bridge (systemd --user airupnp.service).
# Needs pacman pkg pipewire-zeroconf; nofail keeps PipeWire running if the module is missing.
context.modules = [
  { name = libpipewire-module-raop-discover
    args = { }
    flags = [ ifexists nofail ]
  }
]
```

> ⚠️ Keep `flags = [ ifexists nofail ]`. Without it, if the module is missing (e.g. `pipewire-zeroconf` isn't
> installed), **PipeWire refuses to start and all desktop audio goes down**.

Restart PipeWire. Audio drops for a second or two:

```bash
systemctl --user restart pipewire pipewire-pulse wireplumber
pactl list sinks | grep Description:      # expect "Sonos"
```

### 7. Optional: `soco-cli` and `yt2sonos`

`soco-cli` provides the `sonos` / `sonos-discover` commands, which `yt2sonos` uses. Install it in its own venv
(pipx and uv aren't installed):

```bash
python3 -m venv ~/.local/share/soco-cli
~/.local/share/soco-cli/bin/pip install soco-cli
for b in sonos sonos-discover sonos-http-api-server; do
  ln -sf ~/.local/share/soco-cli/bin/$b ~/.local/bin/$b
done
```

`yt-dlp` (managed by mise) and `ffmpeg` are also needed.

---

## Usage

### Whole desktop

Select **Sonos** in the output dropdown, or from the shell:

```bash
pactl set-default-sink "$(pactl list short sinks | awk '/raop_sink/ {print $2; exit}')"
```

The sink's internal name includes a port number that can change, so select it by the `raop_sink` prefix or by
description, not a hard-coded name.

### Playing one YouTube video (`yt2sonos`)

Defined in `sh/.config/sh/funcs/default.sh`:

```bash
yt2sonos 'https://www.youtube.com/watch?v=...'            # plays on "Living Room"
yt2sonos 'https://www.youtube.com/watch?v=...' Kitchen    # another room
```

It downloads the audio as MP3 to `~/Music/yt-sonos/` and plays it with `sonos <room> play_file`. The command
blocks while playing, and Ctrl-C stops it. The default room comes from `$SONOS_ROOM`, or "Living Room" if unset.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| No "Sonos" in the dropdown | `systemctl --user status airupnp`; `avahi-browse -rpt _raop._tcp`. If airupnp logs no `adding renderer` line, the speaker is asleep or off, or `ufw` is blocking it (step 2). Debug with `airupnp -Z -k -b eno1:49400 -d all=info` in a terminal (stop the service first). |
| No sound but the sink exists | The speaker can't fetch the stream. Check the `ufw` rule, and that `-b` uses the interface on the speaker's subnet. |
| Old or duplicate entry (e.g. "Living Room+") stays after renaming | A killed airupnp left a stale mDNS record. Run `sudo systemctl restart avahi-daemon`, then restart PipeWire (step 6). |
| PipeWire won't start after editing the config | `journalctl --user -u pipewire -n 20`. "could not load mandatory module" means `nofail` is missing or the package isn't installed. Move the `.conf` out of `pipewire.conf.d/`, then run `systemctl --user reset-failed pipewire.socket pipewire.service` and start it again. |
| Speaker's IP changed | Update the `ufw` rule. Give the speaker a DHCP reservation on the router to keep its IP fixed. |

---

## Removal

```bash
systemctl --user disable --now airupnp.service
rm ~/.config/systemd/user/airupnp.service ~/.local/bin/airupnp
rm ~/.config/pipewire/pipewire.conf.d/50-raop-discover.conf
systemctl --user restart pipewire pipewire-pulse wireplumber
sudo ufw delete allow from 192.168.178.41
# optional: sudo pacman -Rs pipewire-zeroconf; rm -rf ~/.local/share/soco-cli ~/.local/bin/sonos*
```
