#!/usr/bin/env bash
# Rebuild the Astra profile, without altering the running desktop or Claude.
set -euo pipefail
cd "$(dirname "$0")"/..
rice="$HOME/.local/share/kaia-desktop/rice"
dest="$rice/astra"
exec 8>"$rice/.lock"
flock 8
test -s "$dest/.local/share/kaia-desktop/intro/kaia-intro.mkv"
./install.sh build
mkdir -p "$dest/.local/share/plasma/"{plasmoids,wallpapers} "$dest/.config/kitty"
cp -a "${XDG_CACHE_HOME:-$HOME/.cache}"/kaia-desktop/build/org.kaia.* "$dest/.local/share/plasma/plasmoids/"
cp -a wallpaper/org.kaia.wallpaper "$dest/.local/share/plasma/wallpapers/"
cp -a overlay/kaia-cava.py "$dest/.local/share/kaia-desktop/"
cp -a kitty/kaia.conf "$dest/.config/kitty/"
(cd "$dest"; find . -type f -print0 | sort -z | xargs -0 sha256sum > ../astra.sha256.new)
mv "$rice/astra.sha256.new" "$rice/astra.sha256"
