#!/usr/bin/env bash
# Noctalia wallpaperChange hook: freeze the daily wallpaper's description next to the image.
#
# The plugin rewrites downloads/<prefix>-<date>.json on every check, so after Bing rotates
# (08:00 UTC) that file describes the *new* image while the cached jpg is still the old one.
# Right after a download, though, the .json matches the jpg. Snapshot it then, as
# <image>.json (e.g. bing-2026-11-14.jpg.json), so it travels with the image when copied.

wallpaper="$1"
[[ $wallpaper == */daily-wallpaper/downloads/*.jpg && -f $wallpaper ]] || exit 0

snapshot="$wallpaper.json"
live="${wallpaper%.*}.json"
[[ -f $snapshot || ! -f $live ]] && exit 0

# Only trust the live info if the image was just downloaded; otherwise (e.g. shell restart
# later in the day) it may already describe a newer image.
age=$(($(date +%s) - $(stat -c %Y "$wallpaper")))
((age < 300)) || exit 0

cp "$live" "$snapshot"
