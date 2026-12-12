#!/usr/bin/env bash
# Put the KAIA widgets and wallpaper on the leftmost monitor, and Kaia's colours
# on the desktop. Run after install.sh; run again to put the widgets back.
#
#   ./layout.sh            widgets, wallpaper and colours
#   ./layout.sh widgets    only the widgets and wallpaper
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP="${XDG_DATA_HOME:-$HOME/.local/share}/kaia-desktop/backup"

mkdir -p "$BACKUP"
for f in kdeglobals plasmarc plasma-org.kde.plasma.desktop-appletsrc kwinrulesrc kglobalshortcutsrc; do
    [[ -f "$BACKUP/$f.before" ]] || cp "$HOME/.config/$f" "$BACKUP/$f.before" 2>/dev/null || true
done

qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$(cat "$HERE/layout.js")"

if [[ "${1:-all}" == all ]]; then
    plasma-apply-colorscheme Kaia
    # Breeze follows the colour scheme, so the panel turns navy and green too.
    plasma-apply-desktoptheme default
fi
echo "Your earlier settings are in $BACKUP (*.before)."
