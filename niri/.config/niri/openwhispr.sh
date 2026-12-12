#!/bin/bash
# OpenWhispr dictation via D-Bus, starting the app hidden in the tray on first use.
# Usage: openwhispr.sh toggle|cancel

app="$HOME/.local/share/mise/shims/open-whispr"
dest=com.openwhispr.App

call() { busctl --user --auto-start=no --timeout=2 call "$dest" /com/openwhispr/App "$dest" "$1" 2>/dev/null; }

# Ignore presses while a previous one is still starting the app
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/openwhispr-hotkey.lock"
flock -n 9 || exit 0

# Keeps the overlay in its corner when it resizes (does nothing if already running)
[ "$1" = toggle ] && setsid -f "$(dirname "$(readlink -f "$0")")/openwhispr-anchor.py" >/dev/null 2>&1 9>&-

if call GetStatus >/dev/null; then
    case "$1" in
        toggle) call Toggle ;;
        cancel) call CancelDictation ;;
    esac
    exit
fi

[ "$1" = toggle ] || exit 0

setsid -f "$app" --hidden >/dev/null 2>&1 9>&-

# D-Bus is up before the app can record, so repeat StartDictation until it takes.
# (Toggle would be wrong here: a second one stops the recording.)
for _ in {1..60}; do
    sleep 0.5
    status=$(call GetStatus) || continue
    [ "$status" = 's "idle"' ] || exit 0
    call StartDictation >/dev/null
done
notify-send -a OpenWhispr "OpenWhispr" "Started, but dictation did not begin"
