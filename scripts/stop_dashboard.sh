#!/bin/bash
# Hide the cava overlay and close the old grid's windows if any are open.
# Kaia keeps running: stop her with `kaia-bot stop` (or the STOP button on the
# KAIA // CORE widget). terminal-2 is closed only once no bot runs under it.
for t in terminal-1 terminal-3 terminal-4; do
  pkill -f -- "--title $t" 2>/dev/null
done
k2="$(pgrep -f -- "--title terminal-2" | head -1)"
if [[ -n "$k2" ]] && ! pstree -p "$k2" | grep -q "python"; then
  kill "$k2"
fi
systemctl --user stop kaia-cava.service
