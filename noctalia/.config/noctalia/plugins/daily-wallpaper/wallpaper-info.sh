#!/usr/bin/env bash
# Show title/description of the current wallpaper from its <image>.json sidecar
# (written by snapshot-info.sh when the daily wallpaper is downloaded).

output="$(niri msg -j focused-output | jq -r '.name')"
wallpaper="$(qs -c noctalia-shell ipc call wallpaper get "$output")"
name="$(basename "$wallpaper")"
meta="$wallpaper.json"

# F&F presets are applied as copies named FEATHER-TEMP-BACKGROUND-<original>; find the original's sidecar.
if [[ ! -f $meta && $name == FEATHER-TEMP-BACKGROUND-* ]]; then
	source "$HOME/.local/share/feathers-and-flame/vars.sh"
	meta="$(find "$FEATHERWP" -type f -name "${name#FEATHER-TEMP-BACKGROUND-}.json" -print -quit 2>/dev/null)"
fi

if [[ ! -f $meta ]]; then
	notify-send -a "Wallpaper" "No description available" "$name"
	exit 0
fi

title="$(jq -r '.title' "$meta")"
copyright="$(jq -r '.copyright' "$meta")"
link="$(jq -r '.link' "$meta")"

action="$(notify-send -a "Wallpaper" --action=open="Learn more" "$title" "$copyright")"
[[ $action == open && -n $link ]] && xdg-open "$link"
