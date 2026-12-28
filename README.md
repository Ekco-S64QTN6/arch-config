<div align="center">

```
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
```

# arch-config

**Dotfiles, scripts and system configuration for a KDE Plasma / Wayland Arch Linux desktop.**

![Arch](https://img.shields.io/badge/Arch_Linux-1793D1?style=flat&logo=arch-linux&logoColor=white)
![Bash](https://img.shields.io/badge/Bash-4EAA25?style=flat&logo=gnubash&logoColor=white)
![KDE](https://img.shields.io/badge/KDE_Plasma-1D99F3?style=flat&logo=kde&logoColor=white)
![ShellCheck](https://img.shields.io/badge/shellcheck-clean-brightgreen?style=flat)

</div>

---

## What this is

A restore point. If this machine dies, this repo plus a fresh Arch install gets
the environment back: the shell, the terminal, the maintenance scripts, the
system tuning, and the exact package set.

It is deliberately **not** a full backup — no personal data, no credentials, no
machine-specific identifiers. See [What is deliberately absent](#what-is-deliberately-absent).

## Layout

```
scripts/          maintenance and utility scripts (live in ~)
dotfiles/         shell, terminal and GTK config (live in ~ and ~/.config)
systemd-user/     user-level systemd units and drop-ins
system/           /etc configuration — review before applying, machine-specific
kaia-desktop/     the KAIA desktop: Plasma widgets and wallpaper, the cava overlay,
                  the drop-down terminal, Kaia's user service and its helpers
docs/             package manifests and the restore procedure
```

## This machine

Recorded December 2026; the restore works on other hardware, but `system/` is tuned for this.

| | |
|---|---|
| CPU | AMD Ryzen 5 9600X (6 cores, 12 threads) on an ASUS ROG Strix B650-A Gaming WiFi |
| GPU | NVIDIA GeForce RTX 3060 12 GB (`nvidia-open-dkms` 620.85), drives both monitors; the Ryzen's Radeon 610M is idle |
| Memory | 32 GB, plus 4 GB zram swap (zstd) |
| Storage | Samsung 990 PRO 1 TB NVMe: `/`, a 100 GB games partition, and the ESP at `/boot` (GRUB) |
| Displays | Two 1920×1080: HDMI-A-1 at 100 Hz (left, main), DP-2 at 60 Hz (right) |
| Software | Arch Linux, `linux-lts` 6.18 (booted) and `linux` 7.3, KDE Plasma 6.8 on Wayland, PipeWire 1.6, kitty 0.51, Ollama (CUDA) for Kaia |

The backup drive is not in this list: the last one went back under warranty in December 2026.
`backup_home.sh` and `backup-status.sh` look for a drive labelled `Backup Linux`, mounted at `/mnt/backup_linux`.

## Scripts

| Script | What it does |
|---|---|
| `aur-guard.sh` | Audits installed AUR packages against the [aur-malware-check](https://github.com/lenucksi/aur-malware-check) IOC feed, the AUR RPC, and local PKGBUILDs. Runs weekly via timer. |
| `drive-health.sh` | Reads the SMART attributes that actually predict failure. `smartctl -H` alone reports PASSED on drives with pending sectors. |
| `backup-status.sh` (installed as `~/xbackup-status.sh`) | How stale is the backup? Reads a local stamp, so it works whether or not the backup drive is mounted. |
| `backup_home.sh` | rsync the whole system, home and `~/github` included, to the backup drive; leaves out only what rebuilds (caches, venvs, games, training scratch). Kaia's dated copies on the same drive (`kaia-copies`) are left alone. Says plainly when no backup was made. |
| `update-snapshot.sh` (installed as `~/xupdate-snapshot.sh`) | Records exact package versions before an upgrade; can generate the `pacman -U` rollback command afterwards. |
| `update-manifest.sh` | Regenerates `docs/pkglist-*.txt` and `docs/PACKAGES.md` from the live system. Run after installing or removing packages. |
| `update-system.sh` | System upgrade. Takes a snapshot first, trims the package cache with `paccache -rk2` rather than wiping it. |
| `clean_system.sh` | Scoped cleanup — prunes caches and old files, with confirmation, never a blind recursive delete. Keeps the previous version of each package for rollback (paru cleans only its AUR cache). |
| `generate_audit.sh` | Generates a full system diagnostics report as Markdown; SMART covers whichever disks are attached. |
| `epub-to-md.sh` | EPUB/PDF/TXT/HTML → Markdown. |
| `mp4-to-gif.sh` | Video → GIF, auto-scaling to stay under a size limit. |
| `download_music.sh` | Downloads a YouTube playlist to tagged MP3s with embedded cover art (yt-dlp, archive file so reruns only fetch new tracks). |
| `fetch_album_art.sh` | Embeds cover art into MP3s that have none, from the top YouTube search result for the filename. |
| `enhance_metadata.py` | DJ library tagger: AcoustID fingerprint, MusicBrainz genre tags (no key, one request a second), Essentia BPM and Camelot key, written to ID3 and a JSON catalogue. Needs `ACOUSTID_API_KEY` in the environment. Reads `~/Music` with one folder per genre (`Trance/`, `House/`, `Rap/`; new downloads in `New/`) and takes a genre from the folder; `--new-only` after adding songs; runs on the user venv's Python (`~/.venvs/user-site`). |
| `update_playlist.py` (installed as `~/Music/update_playlist.py`) | Keeps `~/Music/playlist.md` and `my_playlist.m3u8` in step with the songs in `~/Music`'s genre folders: new files added at the end, deleted ones dropped, your order kept; `--dry-run` shows the changes. |
| `find-file.sh`, `music.sh`, `bpytop.sh`, `fastfetch-lolcat.sh` | Small conveniences. |
| `start_dashboard.sh` / `stop_dashboard.sh` | Bring up the KAIA desktop's services (OPS, cava, IRC) and Kaia through `kaia-bot`; the stop script hides the overlay and leaves Kaia running. |
| `run_kaia.sh` | Starts Kaia through `kaia-bot` (which refuses a second bot on the same token) and follows her log. |
| `restart_speech_dispatcher.sh` | Restarts speech-dispatcher, socket included. |
| `drive-backup` (installed in `~/.local/bin`) | A second backup on Google Drive through `rclone`: Kaia's library mirrored, the private things packed, Pictures and Documents added to. What stays off Drive is listed in `~/.config/drive-backup/documents.exclude`. Runs every Monday at 06:30 (`systemd-user/drive-backup.timer`), waits while a stream or a game is on, and says on the desktop when it failed; log in `~/.local/state/drive-backup.log` |
| `kwin-wait-for-nvidia`, `mpv-single` (installed in `~/.local/bin`) | KWin waits for the NVIDIA render node before starting (`systemd-user/plasma-kwin_wayland.service.d/`); mpv reuses one window for every file opened. |
| `kaia-panic-unlock.sh` | Undoes a Kaia security lockdown that cut the network: restores the real firewall, then NetworkManager. Run with sudo. |
| `play-eq.sh` | One-click Project 1999: starts EverQuest through Lutris plus the [Ekco Parse](https://github.com/Ekco-S64QTN6/EkcoParse) click-through HUD, skipping either if already running. Placement comes from KWin window rules. |

All scripts pass `shellcheck` clean.

## Restore

See **[docs/INSTALL.md](docs/INSTALL.md)** for the full procedure. The short version:

```bash
git clone https://github.com/Ekco-S64QTN6/arch-config.git
cd arch-config

# packages
sudo pacman -S --needed - < docs/pkglist-repo-explicit.txt
paru      -S --needed - < docs/pkglist-aur-explicit.txt
cut -f1 docs/pkglist-flatpak.txt | xargs flatpak install -y flathub

# dotfiles
cp -a dotfiles/.[!.]* ~/
cp -a dotfiles/config/. ~/.config/

# scripts
cp -a scripts/*.sh ~/ && chmod 755 ~/*.sh

# user timers and drop-ins
cp -a systemd-user/* ~/.config/systemd/user/
install -Dm755 scripts/kwin-wait-for-nvidia scripts/mpv-single scripts/drive-backup -t ~/.local/bin/
systemctl --user daemon-reload && systemctl --user enable --now aur-guard.timer
drive-backup login && systemctl --user enable --now drive-backup.timer   # once the restored files are back

# the KAIA desktop (widgets, wallpaper, overlay, Kaia's units): see kaia-desktop/README.md
kaia-desktop/install.sh
```

`system/` is **not** copied by that. Review each file and apply by hand —
those are tuned for specific hardware.

## What is deliberately absent

This repo is public. The following are excluded on purpose:

- **Credentials.** Database and API secrets live in `~/.config/kaia/env` (mode
  `0600`), which `.bashrc` sources only if present. A fresh checkout works
  without it. Nothing here contains a password.
- **SSH and GPG keys**, `~/.ssh`, `~/.gnupg`. The SSH key's passphrase lives in
  KDE Wallet (`ksshaskpass` folder); `dotfiles/config/environment.d/ssh-agent.conf`
  wires the systemd `ssh-agent.socket` + ksshaskpass so it unlocks at login.
- **Disk UUIDs and serials.** No `fstab`, no disk-specific udev rules. Scripts
  discover drives by filesystem *label* so they survive a disk replacement.
- **MAC addresses.** No `systemd/network/*.link` files.
- **`machine-id`, git email, Wi-Fi SSIDs.**
- **Personal data** — documents, media, browser profiles, game saves.

## Notes

- Shell is bash with [starship](https://starship.rs/); terminal is
  [kitty](https://sw.kovidgoyal.net/kitty/) with
  [Maple Mono NF](https://github.com/subframe7536/maple-font).
  The `kitty.conf` here uses the **NF** (Nerd Font, AutoHint) build —
  hinted is the right choice at ≤1080p; unhinted is for HiDPI.
- `system/sysctl.d/60-oom-hardening.conf` sets `vm.panic_on_oom = 0`
  deliberately. `0` is the kernel default; an earlier version of this file set
  it to `1`, which turns a recoverable OOM into a kernel panic and reboot.
- The icon theme is candy-icons with Sweet cursors. Sweet-Rainbow (the previous
  theme) is still in `~/.local/share/icons`; several AUR icon packages in the
  manifest are its inheritance fallbacks, needed only if switching back.

---

<div align="center"><sub>Arch Linux · KDE Plasma · Wayland</sub></div>
