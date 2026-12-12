#!/bin/bash
# Kaia runs as the kaiacord user service. Start her through kaia-bot, which
# refuses while a bot already runs (two bots on one token answer everything
# twice), then follow her log. Ctrl+C stops the log, not her.
"$HOME/.local/bin/kaia-bot" start
exec "$HOME/.local/bin/kaia-bot" log
