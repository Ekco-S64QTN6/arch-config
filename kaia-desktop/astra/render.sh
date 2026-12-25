#!/usr/bin/env bash
# Local render only. Soundtrack is an excerpt of the user's own recording.
set -euo pipefail
cd "$(dirname "$0")"/..
out="$HOME/.local/share/kaia-desktop/rice/astra"
track="${1:-$HOME/Music/Downtempo & Trip-Hop/Massive Attack - Angel.mp3}"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
flags=$(pkg-config --cflags --libs cairo libwebp)
read -ra args <<< "$flags"
g++ -std=c++17 -O3 -fopenmp astra/signal.cpp "${args[@]}" -o "$work/signal"
ln -s "$PWD/portrait" "$work/portrait"
mkdir -p "$out/Pictures/KAIA Wallpapers" "$out/.local/share/kaia-desktop/intro"
(cd "$work"; ./signal png -1)
mv "$work/left.png" "$out/Pictures/KAIA Wallpapers/sigil-left.png"
mv "$work/right.png" "$out/Pictures/KAIA Wallpapers/iris-right.png"
# First percussion transient at 9.62 lands on the cut from the lens to the city.
"$work/signal" 540 30 | ffmpeg -y -v warning -stats -f rawvideo -pix_fmt bgr0 -s 3840x1080 -r 30 -i - \
  -ss 6.50 -i "$track" -map 0:v -map 1:a:0 -t 18 \
  -af "volume=-3dB,afade=t=in:d=1.1,afade=t=out:st=15.6:d=2.4" -ar 48000 -c:a aac -b:a 256k \
  -c:v libx264 -threads 6 -preset veryfast -crf 16 -pix_fmt yuv420p \
  -metadata title="KAIA" -metadata comment="Local soundtrack excerpt — Massive Attack, Angel" "$work/kaia-intro.mkv"
mv "$work/kaia-intro.mkv" "$out/.local/share/kaia-desktop/intro/"
