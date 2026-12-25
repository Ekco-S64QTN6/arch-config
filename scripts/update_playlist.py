#!/usr/bin/env python3
"""
update_playlist.py — keep ~/Music/playlist.md and ~/Music/my_playlist.m3u8 in
step with the audio files in ~/Music's folders.

- The markdown's order is the playlist's order; a song is one line,
  "- [ ] **Artist** - Title", matching the file "Artist - Title.<ext>".
- A file with no line is added at the end; a line whose file is gone is
  dropped (and listed). Lines are matched to files by name, exactly (case,
  accents and punctuation aside), then by a close match for a line you
  retyped; never one file to two lines.
- The m3u8 is written from the markdown, one absolute path a line.

    ~/Music/update_playlist.py             update both
    ~/Music/update_playlist.py --dry-run   say what would change
"""
import argparse
import os
import re
import sys
import tempfile
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

MUSIC_DIR = Path.home() / "Music"
PLAYLIST = Path.home() / "Music" / "my_playlist.m3u8"
MARKDOWN = Path.home() / "Music" / "playlist.md"
AUDIO_EXTS = {".mp3", ".flac", ".m4a", ".ogg", ".wav", ".opus", ".aac"}
#: How alike a retyped line and a file name must be. Loose matching paired
#: deleted songs with the wrong files.
CLOSE = 0.90
ENTRY = re.compile(r"^\s*-\s*\[[ xX]\]\s*\*\*(.+?)\*\*\s*(.*)$")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def entry_key(artist: str, title: str) -> str:
    title = re.sub(r"^[-–—]\s*", "", title.strip())
    return norm(f"{artist} {title}")


def line_for(path: Path) -> str:
    stem = path.stem
    artist, title = stem.split(" - ", 1) if " - " in stem else (stem, "")
    return f"- [ ] **{artist}** - {title}".rstrip(" -")


def write_atomic(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="say what would change, write nothing")
    args = ap.parse_args()
    if not MARKDOWN.exists():
        print(f"✘ {MARKDOWN} not found", file=sys.stderr)
        return 1

    files = sorted(f for f in MUSIC_DIR.rglob("*")
                   if f.is_file() and not f.is_symlink() and f.suffix.lower() in AUDIO_EXTS)
    by_key: dict[str, list[Path]] = {}
    for f in files:
        by_key.setdefault(norm(f.stem), []).append(f)

    lines = MARKDOWN.read_text(encoding="utf-8").splitlines()
    entries = [(i, m) for i, line in enumerate(lines) if (m := ENTRY.match(line))]
    used: set[Path] = set()
    found: dict[int, Path] = {}
    for i, m in entries:                                     # exact names first
        for f in by_key.get(entry_key(m.group(1), m.group(2)), []):
            if f not in used:
                found[i] = f
                used.add(f)
                break
    for i, m in entries:                                     # a file named by its title alone
        if i in found:
            continue
        title = norm(re.sub(r"^[-–—]\s*", "", m.group(2).strip()))
        for f in by_key.get(title, []) if title else []:
            if f not in used:
                found[i] = f
                used.add(f)
                break
    for i, m in entries:                                     # then a retyped line
        if i in found:
            continue
        key = entry_key(m.group(1), m.group(2))
        best, best_s = None, 0.0
        for f in files:
            if f in used:
                continue
            s = SequenceMatcher(None, key, norm(f.stem)).ratio()
            if s > best_s:
                best, best_s = f, s
        if best is not None and best_s >= CLOSE:
            found[i] = best
            used.add(best)

    gone = [lines[i] for i, _ in entries if i not in found]
    added = [f for f in files if f not in used]
    keep = [line for i, line in enumerate(lines) if not (ENTRY.match(line) and i not in found)]
    while keep and not keep[-1].strip():
        keep.pop()
    keep += [line_for(f) for f in added]
    order = [found[i] for i, _ in entries if i in found] + added

    for line in gone:
        print(f"  − {line.strip()[6:]}  (no file)")
    for f in added:
        print(f"  + {f.relative_to(MUSIC_DIR)}")
    print(f"{len(order)} songs: {len(added)} added, {len(gone)} gone, {len(files)} files on disk")
    if args.dry_run:
        return 0
    write_atomic(MARKDOWN, "\n".join(keep) + "\n")
    write_atomic(PLAYLIST, "#EXTM3U\n" + "\n".join(str(p) for p in order) + "\n")
    print(f"✔ {MARKDOWN.name} and {PLAYLIST.name} written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
