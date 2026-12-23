#!/usr/bin/env bash
# Switch the two installed Plasma desktops without replacing KDE configuration.
set -euo pipefail
rice="$HOME/.local/share/kaia-desktop/rice"
current=claude
if [[ -r "$rice/selected" ]]; then read -r current < "$rice/selected"; fi
choice=${1:-}
if [[ -z $choice ]]; then
    printf '\n    KAIA    /    Desktop profiles       Selected  %s\n\n' "$current"
    printf '    1   Astra     ·  city, iris, dark intro\n    2   Claude    ·  original widgets and intro\n\n    3   Preview Astra intro\n    4   Preview Claude intro\n    q   Leave unchanged\n\n'
    read -rp '    Select [1–4, q]  ' choice || exit 0
fi
case "${choice,,}" in
    1|astra) profile=astra ;;
    2|claude) profile=claude ;;
    3|4|preview)
        preview=${2:-$current}
        if [[ $choice == 3 ]]; then preview=astra; elif [[ $choice == 4 ]]; then preview=claude; fi
        [[ $preview == astra || $preview == claude ]] || exit 2
        exec mpv --no-config --load-scripts=no --autofit=90%x85% --volume="${KAIA_INTRO_VOLUME:-70}" \
            "$rice/$preview/.local/share/kaia-desktop/intro/kaia-intro.mkv" ;;
    status|--status) printf 'Selected desktop and login movie — %s\n' "$current"; exit ;;
    q|quit|'') exit ;;
    *) echo "Usage: ~/rice.sh [astra|claude|preview [astra|claude]|status]" >&2; exit 2 ;;
esac
exec 8>"$rice/.lock"
flock 8
python3 - "$profile" <<'PY'
import hashlib, os, shutil, sys, tempfile
from pathlib import Path
home = Path.home()
root = home / '.local/share/kaia-desktop/rice'
name = sys.argv[1]

def manifest(profile):
    paths = {}
    for line in (root / (profile + '.sha256')).read_text().splitlines():
        digest, path = line.split('  ', 1)
        p = Path(path)
        if p.is_absolute() or '..' in p.parts:
            raise SystemExit('Unexpected profile path')
        paths[p] = digest
    return paths

def checksum(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

profiles = {n: manifest(n) for n in ('astra','claude')}
target = profiles[name]
if not target or profiles['astra'].keys() != profiles['claude'].keys():
    raise SystemExit('Profile file lists differ. No changes made.')
changes = []
unknown = []
for path, expected in target.items():
    source, live = root / name / path, home / path
    if checksum(source) != expected or live.is_symlink():
        raise SystemExit(f'Check {path} before switching. No changes made.')
    actual = checksum(live) if live.exists() else None
    if actual != expected:
        changes.append(path)
        if actual and actual not in [m[path] for m in profiles.values()]:
            unknown.append(path)
if unknown:
    dest = Path(tempfile.mkdtemp(prefix='local-edits-', dir=root))
    for path in unknown:
        (dest / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(home/path, dest/path)
    print('Saved local changes in', dest)
# Stage all files on their destination filesystems before changing any. Keep
# hard links to the previous inodes until the last rename succeeds.
pending = []
done = []
try:
    for path in [*changes, None]:
        live = home / path if path else root / 'selected'
        live.parent.mkdir(parents=True, exist_ok=True)
        temp = Path(tempfile.mkdtemp(prefix='.rice-',dir=live.parent))
        pending.append((temp, live))
        if live.exists():
            os.link(live, temp/'previous')
        if path:
            shutil.copy2(root/name/path, temp/'next')
            os.utime(temp/'next')
        else:
            (temp/'next').write_text(name+'\n')
    for temp, live in pending:
        os.replace(temp/'next', live)
        done.append((temp, live))
except BaseException:
    for temp, live in reversed(done):
        if (temp/'previous').exists():
            os.replace(temp/'previous', live)
        else:
            live.unlink()
    raise
finally:
    for temp, live in pending:
        shutil.rmtree(temp)
print(f'{name.title()} selected. Updated {len(changes)} files.')
PY
# Do not interrupt irssi, the bot, a playing movie or the KWin session.
if systemctl --user is-active --quiet plasma-plasmashell.service 2>/dev/null; then
    systemctl --user try-restart kaia-cava.service || echo 'Cava will reload on login.'
    systemctl --user restart plasma-plasmashell.service || echo 'Plasma will reload on login.'
    echo 'Existing terminals keep their colors until reopened. The movie plays at login.'
else
    echo 'Profile saved for the next Plasma login.'
fi
