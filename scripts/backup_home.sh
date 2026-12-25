#!/bin/bash

# ============================================================
# MOUNT POINTS
# ============================================================
#GAMES="/mnt/games"
SDB2="/mnt/backup_linux"
# ============================================================
# COLORS
# ============================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[1;36m'
YELLOW='\033[1;33m'
NC='\033[0m'

show_welcome_message() {
  clear
  if command -v lolcat &>/dev/null; then
    cat << "EOF" | lolcat
▓█████  ██ ▄█▀ ▄████▄   ▒█████
▓█   ▀  ██▄█▒ ▒██▀ ▀█  ▒██▒  ██▒
▒███   ▓███▄░ ▒▓█    ▄ ▒██░  ██▒
▒▓█  ▄ ▓██ █▄ ▒▓▓▄ ▄██▒▒██   ██░
░▒████▒▒██▒ █▄▒ ▓███▀ ░░ ████▓▒░
░░ ▒░ ░▒ ▒▒ ▓▒░ ░▒ ▒  ░░ ▒░▒░▒░
 ░ ░  ░░ ░▒ ▒░  ░  ▒     ░ ▒ ▒
   ░   ░ ░░ ░ ░        ░ ░ ░ ▒
   ░  ░░  ░   ░ ░          ░ ░
              ░
EOF
  else
    echo -e "${CYAN}Home Directory Backup Utility${NC}"
  fi
  sleep 1
}

check_mount() {
  local path="$1"
  local name="$2"
  # The automount point is always there, drive or no drive: open it, then look
  # for a real filesystem on it.
  ls "$path" &>/dev/null
  if ! findmnt -rno FSTYPE "$path" 2>/dev/null | grep -qvx autofs; then
    echo -e "${RED}[ERROR]${NC} $name is not mounted at $path. Skipping."
    return 1
  fi
  return 0
}

show_welcome_message

# ============================================================
# Home folders (Documents, Music, Pictures, Videos, ~/github …) are part of the
# system sync below; there is no separate home copy. A second drive for one was
# dropped when the Steam disk failed (September 2026).
# ============================================================

# ============================================================
# PART B — OS BACKUP → the USB drive labelled "Backup Linux"
# Full system clone kept in sync with NVMe primary
# ============================================================
echo -e "\n${CYAN}═══════════════════════════════════════${NC}"
echo -e "${CYAN}  PART B: NVMe OS → Backup Linux drive${NC}"
echo -e "${CYAN}═══════════════════════════════════════${NC}\n"

if check_mount "$SDB2" "The backup drive"; then
  echo -e "${YELLOW}Syncing OS to the backup drive...${NC}"
  sudo rsync -aAXHv --progress --delete-after \
    --exclude=/dev \
    --exclude=/proc \
    --exclude=/sys \
    --exclude=/tmp \
    --exclude=/run \
    --exclude=/mnt \
    --exclude=/lost+found \
    --exclude=/Archive \
    --exclude=/var/cache/pacman/pkg \
    --exclude="$HOME/.cache" \
    --exclude="$HOME/Games" \
    --exclude="$HOME/Offline" \
    --exclude="$HOME/kaia-copies" \
    --exclude="$HOME/venv" \
    --exclude='/home/*/github/*/venv' \
    --exclude='/home/*/github/*/.venv' \
    --exclude='node_modules' \
    --exclude='__pycache__' \
    --exclude="$HOME/github/Kaiacord/finetune/checkpoints" \
    --exclude="$HOME/github/Kaiacord/finetune/llama.cpp" \
    --exclude="$HOME/github/Kaiacord/finetune/output/kaia_merged*" \
    / "$SDB2/"
  rsync_rc=$?
  # ~/github is synced: Kaia's memory/ and knowledge_base/ are live data that
  # git does not hold. Only what rebuilds (venvs, caches, training scratch) is left out.
  # kaia-copies exists only on the backup drive: Kaia's dated copies of her memory
  # (Kaiacord's backup.dir). Without its exclude, --delete would remove them.
  # /Archive is the same: cold storage that is only on the backup drive.

  if [ "$rsync_rc" -eq 0 ] || [ "$rsync_rc" -eq 24 ]; then
    # 24 = "some source files vanished during transfer", normal on a live system.
    echo -e "${GREEN}✓ OS backup done${NC}\n"
    # Record the run LOCALLY, not on the backup drive. The drive is udisks-mounted
    # on demand, so a stamp written only over there is unreadable whenever it is
    # unmounted -- which is most of the time. backup-status.sh reads this.
    mkdir -p "$HOME/.local/state/backup-home"
    date +%s > "$HOME/.local/state/backup-home/last-run-partB"
  else
    echo -e "${RED}✗ rsync exited $rsync_rc — backup INCOMPLETE, not recording a success${NC}\n"
  fi
else
  echo -e "${RED}Backup drive not available. Skipping Part B.${NC}"
  rsync_rc=1
fi

if [ "$rsync_rc" -eq 0 ] || [ "$rsync_rc" -eq 24 ]; then
  echo -e "${GREEN}═══════════════════════════════════════${NC}"
  echo -e "${GREEN}  Backup complete.${NC}"
  echo -e "${GREEN}═══════════════════════════════════════${NC}\n"
else
  echo -e "${RED}═══════════════════════════════════════${NC}"
  echo -e "${RED}  No backup was made.${NC}"
  echo -e "${RED}═══════════════════════════════════════${NC}\n"
  exit 1
fi
