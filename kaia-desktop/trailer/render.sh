#!/usr/bin/env bash
# Local scored cut. Keep captures and the recording outside git.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$HOME/Videos/Kaia-Desktop-Trailer.mp4}"
if [[ -e "$out" ]]; then
    echo "A movie exists at $out. Give the new cut another filename." >&2
    exit 1
fi
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
python3 "$here/plates.py" "$work"
python3 "$here/scenes.py" "$work"
"$here/../../../KaiaStrudel/venv/bin/python" "$here/capture.py" "$work/ui"
python3 "$here/edit.py" "$work" "$work/trailer.mp4"
mkdir -p "$(dirname "$out")"
mv -n "$work/trailer.mp4" "$out"
echo "Movie saved to $out"
