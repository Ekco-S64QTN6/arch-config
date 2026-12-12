#!/usr/bin/env bash
# Render the stream overlays: ./render.sh [out-dir] [background.png]
#   out-dir defaults to ./out; the background (say, a screenshot of the desktop) is used only
#   for preview.png.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$(realpath -m "${1:-$HERE/out}")"
BG=()
[[ $# -ge 2 ]] && BG=("$(realpath "$2")")
mkdir -p "$OUT"
cd "$HERE"
QT_FORCE_STDERR_LOGGING=1 QT_QPA_PLATFORM=offscreen timeout 30 /usr/lib/qt6/bin/qml Stream.qml -- "$OUT" "${BG[@]}" 2>&1 | grep -v "^$" || true
ls -la "$OUT"
