#!/bin/bash
# The Kaia desktop, in place of the old four-terminal grid: the widgets live on
# the desktop (kaia-desktop/), so this only makes sure what feeds them runs.
#   kaia-ops   KAIA // OPS, which the widgets read
#   kaia-cava  the cava bars along the bottom of the main monitor
#   kaia-irc   irssi, set into the right monitor's desktop (started, never restarted)
#   kaiacord   Kaia herself (kaia-bot refuses to start a second bot)
# The drop-down terminal is Meta+Return.

# Close the old grid's windows, if any are still open. Match the launch flag,
# never the bare word (that matched editors and this script's own shell).
for t in terminal-1 terminal-3 terminal-4; do
  pkill -f -- "--title $t" 2>/dev/null
done

systemctl --user start kaia-ops.service kaia-cava.service kaia-irc.service
"$HOME/.local/bin/kaia-bot" start
