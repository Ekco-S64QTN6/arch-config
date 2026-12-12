#!/usr/bin/env bash
# One-click P99: EverQuest (Lutris) + Ekco Parse overlay.
# Window placement/borders/always-on-top come from KWin rules (~/.config/kwinrulesrc):
#   EverQuest  -> 0,0 1920x1080 on the left monitor, borderless (forced)
#   Ekco HUD   -> 1365,0, click-through (clicks reach the game), always on top,
#                 auto-hides when EverQuest is not running
# Either half is skipped if it is already running.

# Lutris is a Flatpak, and a Flatpak reaches the NVIDIA card only through an
# add-on built for the exact driver that is loaded. After a driver update the
# add-on lags behind and EverQuest opens black and closes, so the matching
# one (64- and 32-bit) is installed first; Flatpak asks for the password.
nvidia_addon() {
    local v ext missing=()
    v="$(cat /sys/module/nvidia/version 2>/dev/null)"
    [ -n "$v" ] || return 0                      # no NVIDIA driver loaded: nothing to match
    for ext in "org.freedesktop.Platform.GL.nvidia-${v//./-}" "org.freedesktop.Platform.GL32.nvidia-${v//./-}"; do
        flatpak info "$ext" >/dev/null 2>&1 || missing+=("$ext")
    done
    [ ${#missing[@]} -eq 0 ] && return 0
    notify-send -a EverQuest -i dialog-warning "Updating Flatpak's NVIDIA add-on" \
        "The driver is now $v. Installing its add-on so EverQuest can use the card (asks for your password)."
    if flatpak install --system -y --noninteractive flathub "${missing[@]}"; then
        notify-send -a EverQuest -i dialog-information "NVIDIA add-on installed" "Starting EverQuest."
        return 0
    fi
    notify-send -a EverQuest -u critical -i dialog-error "EverQuest can't use the graphics card" \
        "Flatpak's NVIDIA add-on doesn't match driver $v. Run: sudo flatpak install flathub ${missing[*]}"
    return 1
}

pgrep -f "ekco_parse.main --hud" >/dev/null || setsid -f "$HOME/github/EkcoParse/run.sh" --hud >/dev/null 2>&1
if ! pgrep -f 'eqgame.exe' >/dev/null; then
    nvidia_addon || exit 1
    exec flatpak run net.lutris.Lutris lutris:rungameid/1
fi
