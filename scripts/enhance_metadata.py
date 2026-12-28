#!/usr/bin/env python3
"""
Enhance MP3 metadata for a DJ music library.

Pipeline:
    1. Read existing ID3 metadata as fallback/baseline.
    2. Fingerprint audio via fpcalc + AcoustID API (cached, including no-match).
    3. Resolve genre via artist rules, folder and filename keywords, and MusicBrainz tags
       (free, no key; one request a second, as MusicBrainz asks).
    4. Compute BPM, Camelot Key, and key confidence via Essentia unconditionally.
    5. Write tag updates to MP3 files (ID3v2.3).
    6. Write JSON catalog atomically, retaining both active tags and
       Essentia analysis telemetry (analyzed_bpm / analyzed_key / strength).

The library is one folder per genre under ~/Music (Trance/, House/, Rap/ ...),
read with everything below them; new downloads land in New/. After adding music:

    ~/enhance_metadata.py --new-only

Files over MIX_MINUTES are finished mixes, not records, and are left out unless
the catalog holds them already. The catalog is saved as it goes: stopped halfway,
run it again with --new-only.

Caching model
-------------
* Fingerprint cache key   : file signature (abs path + size + mtime_ns)
* Fingerprint sentinel    : presence of "acoustid_match" in the cached dict.
                            A track that was fingerprinted but yielded no
                            AcoustID match is NOT re-fingerprinted.
* Genre cache key         : genre::<artist>::<title>::<filename>
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

try:
    import essentia
    essentia.log.infoActive = False
    import essentia.standard as es
except ImportError:
    essentia = None  # type: ignore[assignment]
    es = None  # type: ignore[assignment]

try:
    from mutagen.id3 import ID3, ID3NoHeaderError, TBPM, TCON, TKEY, TIT2, TPE1
except ImportError:
    ID3 = None  # type: ignore[assignment,misc]
    ID3NoHeaderError = Exception  # type: ignore[misc,assignment]
    TBPM = TCON = TKEY = TIT2 = TPE1 = None  # type: ignore[assignment,misc]


# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------

DEFAULT_MUSIC_DIR = Path.home() / "Music"
DEFAULT_CATALOG_NAME = "dj_catalog.json"
DEFAULT_CACHE_NAME = ".metadata_cache.json"
MIX_MINUTES = 20

# What a song in one of the library's folders is, where nothing better says.
FOLDER_GENRES = {
    "breaks & big beat": "Breakbeat", "disco": "Nu-Disco", "downtempo & trip-hop": "Downtempo",
    "drum & bass": "Drum & Bass", "dubstep": "Dubstep", "electro": "Electro", "folk": "Folk", "house": "House", "metal": "Metal",
    "phonk": "Phonk", "pop & dance": "Pop", "rap": "Hip-Hop", "rock": "Rock", "synthpop & new wave": "Synthpop",
    "synthwave": "Synthwave", "techno": "Techno", "trance": "Trance", "trance classics": "Trance",
    "uk garage": "UK Garage",
}
# YouTube's upload categories, which yt-dlp writes as the genre: they say nothing.
NOT_GENRES = {"music", "entertainment", "people & blogs", "film & animation", "travel & events", "gaming", "comedy",
              "education", "howto & style", "news & politics", "science & technology", "sports", "other", "unknown"}
SAVE_EVERY = 25

# Keys come from the environment (~/.config/kaia/env, sourced by .bashrc).
# They used to be inline; this script is published in the public arch-config repo.
ACOUSTID_API_KEY = ""

ACOUSTID_API_URL = "https://api.acoustid.org/v2/lookup"
# Genres come from MusicBrainz's community tags: no key, at most one request a
# second, and a User-Agent naming the client. (Last.fm keys now need a paid
# account.)
MUSICBRAINZ_API_URL = "https://musicbrainz.org/ws/2"
MUSICBRAINZ_USER_AGENT = "enhance-metadata/2.0"
MUSICBRAINZ_GAP_S = 1.1

HTTP_TIMEOUT = (4, 10)
FPCALC_TIMEOUT = 20

CAMELOT_MAP = {
    ("C", "major"): "8B",  ("A", "minor"): "8A",
    ("G", "major"): "9B",  ("E", "minor"): "9A",
    ("D", "major"): "10B", ("B", "minor"): "10A",
    ("A", "major"): "11B", ("F#", "minor"): "11A", ("Gb", "minor"): "11A",
    ("E", "major"): "12B", ("C#", "minor"): "12A", ("Db", "minor"): "12A",
    ("B", "major"): "1B",  ("G#", "minor"): "1A",  ("Ab", "minor"): "1A",
    ("F#", "major"): "2B", ("Gb", "major"): "2B",  ("D#", "minor"): "2A", ("Eb", "minor"): "2A",
    ("Db", "major"): "3B", ("C#", "major"): "3B",  ("Bb", "minor"): "3A", ("A#", "minor"): "3A",
    ("Ab", "major"): "4B", ("G#", "major"): "4B",  ("F", "minor"): "4A",
    ("Eb", "major"): "5B", ("D#", "major"): "5B",  ("C", "minor"): "5A",
    ("Bb", "major"): "6B", ("A#", "major"): "6B",  ("G", "minor"): "6A",
    ("F", "major"): "7B",  ("D", "minor"): "7A",
}

ARTIST_GENRES = {
    "taylor swift": "Pop",
    "the church": "Post-Punk / New Wave",
    "dj icey": "Breakbeat",
    "jondi & spesh": "Progressive House / Trance",
    "cleveland lounge": "Drum & Bass",
    "yeah yeah yeahs": "Indie Rock",
    "boy harsher": "Darkwave / EBM",
    "purple disco machine": "Nu-Disco / House",
    "goldie": "Drum & Bass / Jungle",
    "rüfüs du sol": "Melodic House",
    "rufus du sol": "Melodic House",
    "tool": "Progressive Metal",
    "depeche mode": "Synthpop / Darkwave",
    "duran duran": "Synthpop / New Wave",
    "justice": "Electro House / French Touch",
    "the chemical brothers": "Big Beat / Electronic",
    "chemical brothers": "Big Beat / Electronic",
    "inzo": "Electronic / Dubstep",
    "bicep": "Electronic / Breaks",
    "dvrst": "Phonk",
    "crystal castles": "Electropop / Synthpunk",
    "monrroe": "Liquid DnB",
    "ghost in the shell ost": "Soundtrack / Drum & Bass",
    "infected mushroom": "Psytrance",
    "mitch murder": "Synthwave",
    "lazerhawk": "Synthwave",
    "french 79": "Synthwave / Electropop",
    "elderbrook": "Deep House / Electronic",
    "die antwoord": "Electro Hip-Hop",
    "aesop rock": "Hip-Hop",
    "swedish house mafia": "Progressive House",
    "ferry corsten": "Trance",
    "paul van dyk": "Trance",
    "energy 52": "Trance",
    "system f": "Trance",
    "gouryella": "Trance",
    "the orb": "Ambient Techno",
    "bonobo": "Downtempo / Electronic",
    "röyksopp": "Electropop / Downtempo",
    "royksopp": "Electropop / Downtempo",
    "dirty vegas": "House / Electropop",
    "stardust": "French House",
    "empire of the sun": "Synthpop / Electro",
    "kosheen": "Drum & Bass / Trip-Hop",
    "trevor something": "Synthwave",
}

GENRE_KEYWORDS = [
    (r"\b(dnb|drum\s*(?:and|&)\s*bass)\b", "Drum & Bass"),
    (r"\bjungle\b", "Jungle"),
    (r"\bphonk\b", "Phonk"),
    (r"\bdeep\s+house\b", "Deep House"),
    (r"\btech\s+house\b", "Tech House"),
    (r"\bprogressive\s+house\b", "Progressive House"),
    (r"\btechno\b", "Techno"),
    (r"\bhouse\b", "House"),
    (r"\btrance\b", "Trance"),
    (r"\b(synthwave|retrowave|dreamwave)\b", "Synthwave"),
    (r"\b(breakbeat|breaks)\b", "Breakbeat"),
    (r"\bdubstep\b", "Dubstep"),
    (r"\b(nu[- ]disco|disco)\b", "Disco"),
    (r"\bhip\s*-?\s*hop\b|\brap\b", "Hip-Hop"),
    (r"\b(synthpop|pop)\b", "Pop"),
    (r"\b(rock|post-punk|indie)\b", "Rock"),
    (r"\b(ebm|industrial|darkwave)\b", "Industrial / Darkwave"),
    (r"\b(chillstep|downtempo|ambient)\b", "Chillout / Ambient"),
]

TAG_NORMALIZE = {
    "synth-pop": "Synthpop", "synthpop": "Synthpop", "post-punk": "Post-Punk",
    "new wave": "New Wave", "indie rock": "Indie Rock", "indie": "Indie",
    "drum and bass": "Drum & Bass", "dnb": "Drum & Bass", "jungle": "Jungle",
    "phonk": "Phonk", "breakbeat": "Breakbeat", "breaks": "Breakbeat",
    "nu disco": "Nu-Disco", "nu-disco": "Nu-Disco", "disco": "Disco",
    "tech house": "Tech House", "deep house": "Deep House", "house": "House",
    "trance": "Trance", "techno": "Techno", "progressive house": "Progressive House",
    "dubstep": "Dubstep", "synthwave": "Synthwave", "pop": "Pop",
    "electronic": "Electronic", "ambient": "Ambient", "industrial": "Industrial",
    "ebm": "EBM", "darkwave": "Darkwave", "trip-hop": "Trip-Hop", "downtempo": "Downtempo",
    # MusicBrainz's tags, which are not Last.fm's: the families the set builder
    # files records under (Kaiacord's setlist.FAMILIES) need their words here.
    "hip hop": "Hip-Hop", "hip-hop": "Hip-Hop", "rap": "Hip-Hop", "trap": "Hip-Hop",
    "dirty south": "Hip-Hop", "gangsta": "Hip-Hop", "grime": "Hip-Hop", "drill": "Hip-Hop",
    "drum & bass": "Drum & Bass", "drum'n'bass": "Drum & Bass", "liquid funk": "Drum & Bass",
    "neurofunk": "Drum & Bass", "big beat": "Big Beat", "trip hop": "Trip-Hop",
    "chillout": "Downtempo", "chill-out": "Downtempo", "lo-fi": "Downtempo", "idm": "IDM",
    "psytrance": "Psytrance", "psychedelic trance": "Psytrance", "hardstyle": "Hardstyle",
    "uk garage": "UK Garage", "french house": "French House", "french touch": "French House",
    "electro house": "Electro House", "melodic house": "Melodic House", "electropop": "Electropop",
    "electro-pop": "Electropop", "retrowave": "Synthwave", "outrun": "Synthwave", "italo": "Italo Disco",
    "post-rock": "Post-Rock", "shoegaze": "Shoegaze", "grunge": "Grunge", "metal": "Metal",
    "punk": "Punk Rock", "alternative rock": "Alternative Rock", "alternative": "Alternative Rock",
    "rock": "Rock", "funk": "Funk", "soul": "Soul / R&B", "r&b": "Soul / R&B", "rnb": "Soul / R&B",
    "reggae": "Reggae", "dub": "Reggae", "jazz": "Jazz",
}

IGNORE_TAGS = {
    "seen live", "favourites", "favorites", "awesome", "cool", "american",
    "check out", "female vocalists", "spotify",
}

BPM_RANGES = {
    "Drum & Bass": (150, 180),
    "Jungle": (150, 175),
    "Breakbeat": (115, 145),
    "House": (110, 132),
    "Deep House": (110, 125),
    "Tech House": (120, 132),
    "Progressive House": (120, 132),
    "Trance": (128, 142),
    "Techno": (125, 145),
    "Synthwave": (80, 120),
    "Phonk": (80, 150),
    "Dubstep": (130, 150),
}


@dataclass
class TrackResult:
    """One row in dj_catalog.json.

    ``bpm`` / ``key``          — active tags (what is written to ID3v2.3).
    ``analyzed_bpm`` / ``analyzed_key`` / ``analyzed_key_strength``
                               — raw Essentia telemetry, recorded regardless
                                 of whether the active value came from ID3
                                 or from the analyzer.
    """
    filename: str
    filepath: str
    bpm: int | None
    key: str | None
    analyzed_bpm: int | None
    analyzed_key: str | None
    analyzed_key_strength: float | None
    genre: str
    artist: str
    title: str
    acoustid_match: bool
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Utility Helpers
# ---------------------------------------------------------------------------

def normalize_text(value: str | None) -> str:
    value = (value or "").strip().lower()
    return re.sub(r"\s+", " ", value)


def first_tag(tags: ID3, frame_id: str) -> str | None:
    frame = tags.get(frame_id)
    if frame is None:
        return None
    text = getattr(frame, "text", None)
    if not text:
        return None
    return str(text[0]).strip() or None


def real_genre(value: str | None) -> str | None:
    return None if normalize_text(value) in NOT_GENRES else value


def read_existing_metadata(file_path: Path) -> dict[str, str | None]:
    if ID3 is None:
        raise RuntimeError("mutagen is not installed")
    try:
        tags = ID3(file_path)
    except ID3NoHeaderError:
        return {"artist": None, "title": None, "genre": None, "bpm": None, "key": None}
    except Exception as exc:
        logging.warning("Could not read ID3 tags from %s: %s", file_path.name, exc)
        return {"artist": None, "title": None, "genre": None, "bpm": None, "key": None}

    return {
        "artist": first_tag(tags, "TPE1"),
        "title": first_tag(tags, "TIT2"),
        "genre": real_genre(first_tag(tags, "TCON")),
        "bpm": first_tag(tags, "TBPM"),
        "key": first_tag(tags, "TKEY"),
    }


def parse_bpm(value: str | None) -> int | None:
    if not value:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", value)
    if not match:
        return None
    try:
        bpm = round(float(match.group(1)))
    except ValueError:
        return None
    return bpm if 40 <= bpm <= 240 else None


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        logging.warning("Could not read %s: %s", path, exc)
        return default


def atomic_json_dump(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def parse_filename(filename: str) -> tuple[str | None, str | None]:
    base = Path(filename).stem
    base = base.replace("＂", "").replace("’", "'").replace("`", "'")
    base = re.sub(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212]", " - ", base)
    base = re.sub(r"[\u29f8\u29f9]", "/", base)

    clutter = [
        r"\((?:official|audio|lyric|lyrics|visualizer|4k|hd|video|remaster).*?\)",
        r"\[(?:official|audio|lyric|lyrics|visualizer|4k|hd|video|remaster).*?\]",
        r"[\[(]\d+\s*kbps[\])]",
    ]
    for pattern in clutter:
        base = re.sub(pattern, "", base, flags=re.IGNORECASE)

    base = re.sub(r"\s+", " ", base).strip(" -")
    if " - " in base:
        artist, title = base.split(" - ", 1)
        return artist.strip() or None, title.strip() or None

    return None, base or None


def genre_from_artist(artist: str | None) -> str | None:
    clean = normalize_text(artist)
    if not clean:
        return None
    if clean in ARTIST_GENRES:
        return ARTIST_GENRES[clean]

    for key in sorted(ARTIST_GENRES, key=len, reverse=True):
        if key in clean:
            return ARTIST_GENRES[key]
    return None


def genre_from_filename(filename: str) -> str | None:
    clean = filename.lower()
    for pattern, genre in GENRE_KEYWORDS:
        if re.search(pattern, clean, flags=re.IGNORECASE):
            return genre
    return None


def normalize_tag(tag: str) -> str | None:
    tag_raw = normalize_text(tag)
    if not tag_raw or tag_raw in IGNORE_TAGS:
        return None

    exact = TAG_NORMALIZE.get(tag_raw)
    if exact:
        return exact

    for key in sorted(TAG_NORMALIZE, key=len, reverse=True):
        if key in tag_raw:
            return TAG_NORMALIZE[key]
    return None


def file_path_signature(path: Path) -> str:
    stat = path.stat()
    return f"{path.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"


def sanitize_http_error(exc: "requests.RequestException") -> str:
    if exc.response is not None:
        return f"{exc.response.status_code} Client Error: {exc.response.reason}"
    return "Network connection failed"


# ---------------------------------------------------------------------------
# External Metadata Services
# ---------------------------------------------------------------------------

def get_acoustid_fingerprint(file_path: Path) -> tuple[int | None, str | None, str | None]:
    if not shutil.which("fpcalc"):
        return None, None, "fpcalc not found in PATH"
    try:
        result = subprocess.run(
            ["fpcalc", "-json", str(file_path)],
            capture_output=True,
            text=True,
            timeout=FPCALC_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, None, "fpcalc timed out"
    except OSError as exc:
        return None, None, f"fpcalc failed: {exc}"

    if result.returncode != 0:
        return None, None, f"fpcalc exited with code {result.returncode}"

    try:
        data = json.loads(result.stdout)
        duration = int(round(float(data["duration"]))) if data.get("duration") else None
        fingerprint = data.get("fingerprint")
        if duration and fingerprint:
            return duration, fingerprint, None
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        return None, None, f"invalid fpcalc JSON output: {exc}"

    return None, None, "fpcalc returned no fingerprint"


def lookup_acoustid(
    session: "requests.Session",
    api_key: str,
    duration: int | None,
    fingerprint: str | None,
) -> tuple[str | None, str | None, str | None]:
    if requests is None:
        return None, None, "python-requests missing"
    if not api_key:
        return None, None, "ACOUSTID_API_KEY unconfigured"
    if not duration or not fingerprint:
        return None, None, "no fingerprint"

    # NOTE: pass "recordings compress" with a space, so requests encodes it as
    # the delimiter AcoustID expects. Passing a literal '+' would be re-encoded
    # to %2B and rejected with HTTP 400.
    params = {
        "client": api_key,
        "meta": "recordings compress",
        "duration": duration,
        "fingerprint": fingerprint,
    }

    try:
        response = session.get(ACOUSTID_API_URL, params=params, timeout=HTTP_TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        return None, None, f"AcoustID request failed: {sanitize_http_error(exc)}"
    except ValueError as exc:
        return None, None, f"AcoustID invalid JSON: {exc}"

    if data.get("status") != "ok":
        return None, None, f"AcoustID status: {data.get('status', 'unknown')}"

    results = sorted(
        data.get("results", []),
        key=lambda item: float(item.get("score", 0) or 0),
        reverse=True,
    )

    for result in results:
        recordings = result.get("recordings", []) or []
        for recording in recordings:
            artists = recording.get("artists", []) or []
            artist = artists[0].get("name") if artists else None
            title = recording.get("title")
            if artist and title:
                return artist.strip(), title.strip(), None

    return None, None, "no matching recording found"


_last_musicbrainz = [0.0]
_musicbrainz_turn = threading.Lock()


def _lucene(text: str) -> str:
    """A phrase for MusicBrainz's search, its quotes and backslashes escaped."""
    return '"' + re.sub(r'(["\\])', r"\\\1", text.strip()) + '"'


def musicbrainz_tags(
    session: "requests.Session",
    artist: str,
    title: str | None = None,
) -> tuple[list[str], str | None]:
    """The tags MusicBrainz's users gave the recording (with `title`) or the
    artist, most voted first, or ([], why not)."""
    if requests is None:
        return [], "python-requests missing"
    import time
    kind = "recording" if title else "artist"
    query = f"artist:{_lucene(artist)}" + (f" AND recording:{_lucene(title)}" if title else "")
    _musicbrainz_turn.acquire()             # one request at a time, however many files are at work
    try:
        for attempt in range(4):
            wait = MUSICBRAINZ_GAP_S * (2 ** attempt) - (time.monotonic() - _last_musicbrainz[0])
            if wait > 0:
                time.sleep(wait)
            response = session.get(
                f"{MUSICBRAINZ_API_URL}/{kind}",
                params={"query": query, "fmt": "json", "limit": 3},
                headers={"User-Agent": MUSICBRAINZ_USER_AGENT, "Accept": "application/json"},
                timeout=HTTP_TIMEOUT,
            )
            _last_musicbrainz[0] = time.monotonic()
            # 503 is MusicBrainz asking for a slower pace: wait longer, ask again.
            if response.status_code != 503:
                break
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        _last_musicbrainz[0] = time.monotonic()
        return [], f"MusicBrainz request failed: {sanitize_http_error(exc)}"
    except ValueError as exc:
        return [], f"MusicBrainz invalid JSON: {exc}"
    finally:
        _musicbrainz_turn.release()

    rows = data.get(f"{kind}s") or []
    # The best match only, and only a confident one: a near name is someone else.
    rows = [r for r in rows if int(r.get("score") or 0) >= 90][:1]
    tags: list[tuple[int, str]] = []
    for row in rows:
        for tag in row.get("tags") or []:
            tags.append((int(tag.get("count") or 0), str(tag.get("name", ""))))
    tags.sort(key=lambda t: -t[0])
    return [name for count, name in tags if count > 0], None


def lookup_genre(
    session: "requests.Session",
    artist: str | None,
    title: str | None,
    filename: str,
    folder: str = "",
) -> tuple[str, str | None]:
    """(genre, error): the artist rules, then the folder and the file name, then
    MusicBrainz's tags for the recording and for the artist; "Electronic" when
    nothing says (the error then says why, and the answer is not cached)."""
    local = genre_from_artist(artist)
    if local:
        return local, None

    # A folder the song was sorted into ("Rap/") says more than its file name.
    local = (FOLDER_GENRES.get(normalize_text(folder)) or genre_from_filename(folder)) if folder else None
    if local:
        return local, None

    local = genre_from_filename(filename)
    if local:
        return local, None

    if not artist or normalize_text(artist) == "unknown":
        return "Electronic", None

    clean_title = re.sub(r"\(.*?\)|\[.*?\]", "", title or "").strip()
    err = None
    if clean_title:
        tags, err = musicbrainz_tags(session, artist, clean_title)
        for tag in tags:
            normalized = normalize_tag(tag)
            if normalized:
                return normalized, None

    tags, artist_err = musicbrainz_tags(session, artist)
    for tag in tags:
        normalized = normalize_tag(tag)
        if normalized:
            return normalized, None

    return "Electronic", artist_err or err or "MusicBrainz has no genre tag for it"


# ---------------------------------------------------------------------------
# Audio Analysis
# ---------------------------------------------------------------------------

def get_target_bpm_range(genre: str, filename: str) -> tuple[int, int] | None:
    text = f"{genre} {filename}".lower()

    if any(k in text for k in ["dnb", "drum & bass", "drum and bass", "jungle", "liquid dnb"]):
        return (150, 180)
    if "phonk" in text:
        return (80, 150)
    if any(k in text for k in ["tech house", "deep house", "progressive house", "melodic house", "house", "french touch"]):
        return (110, 132)
    if "trance" in text or "psytrance" in text:
        return (128, 142)
    if "techno" in text:
        return (125, 145)
    if "breakbeat" in text or "breaks" in text or "big beat" in text:
        return (115, 145)
    if "dubstep" in text:
        return (130, 150)
    if "synthwave" in text or "retrowave" in text:
        return (80, 120)

    for g_key, r in BPM_RANGES.items():
        if g_key.lower() in text:
            return r

    return None


def choose_bpm_candidate(bpm: float, genre: str, filename: str = "") -> int:
    candidates = {round(bpm), round(bpm / 2), round(bpm * 2)}
    candidates = {value for value in candidates if 40 <= value <= 240}

    target_range = get_target_bpm_range(genre, filename)
    if not target_range:
        return min(candidates, key=lambda value: abs(value - bpm))

    low, high = target_range
    center = (low + high) / 2

    def distance(value: int) -> tuple[float, float]:
        if low <= value <= high:
            return (0.0, abs(value - center))
        return (min(abs(value - low), abs(value - high)), abs(value - center))

    return min(candidates, key=distance)


def kick_tempo(audio, rate: int = 44100) -> float | None:
    """The tempo of the kick drum's own spacing between 110 and 180, the median of six places in the record."""
    import numpy as np
    window, hop, step = 512, 128, 4
    found = []
    for start in (60, 90, 120, 180, 240, 270):
        part = np.asarray(audio[start * rate:(start + 60) * rate:step])
        if len(part) < 30 * rate // step:
            continue
        frames = np.lib.stride_tricks.sliding_window_view(part, window)[::hop] * np.hanning(window)
        low = np.log1p(50 * np.abs(np.fft.rfft(frames))[:, 1:8]).sum(1)
        rise = np.maximum(0, np.diff(low))
        rise -= rise.mean()
        size = 2 ** 19
        strength = np.abs(np.fft.rfft(rise * np.hanning(len(rise)), size))
        at = np.fft.rfftfreq(size, step * hop / rate) * 60
        tempos = np.arange(110, 180, 0.05)
        found.append(float(tempos[sum(np.interp(tempos * k, at, strength) for k in (1, 2, 4)).argmax()]))
    return float(np.median(found)) if found else None


def heard_in_threes(bpm: float, chosen: int, genre: str, filename: str, audio) -> int:
    """The tempo, where the tracker heard two thirds of it (93 for 140, or that doubled): `chosen` fits the
    genre at no octave, and the kick drum plays near the genre's tempo, at three halves or three quarters
    of what was heard. A slower record with a kick in triplets keeps its own."""
    target_range = get_target_bpm_range(genre, filename)
    if not target_range or target_range[0] <= chosen <= target_range[1]:
        return chosen
    kick = kick_tempo(audio)
    for real in (bpm * 1.5, bpm * 0.75):
        if kick and abs(real / kick - 1) < 0.01 and target_range[0] - 12 <= real <= target_range[1] + 12:
            return round(real)
    return chosen


def analyze_audio_essentia(
    file_path: Path,
    genre: str,
    filename: str,
) -> tuple[int | None, str | None, float | None, str | None]:
    if es is None:
        return None, None, None, "Essentia is not installed"
    try:
        audio = es.MonoLoader(filename=str(file_path))()

        rhythm_extractor = es.RhythmExtractor2013(method="multifeature")
        bpm_val, _, confidence, _, _ = rhythm_extractor(audio)
        bpm = choose_bpm_candidate(float(bpm_val), genre, filename)
        bpm = heard_in_threes(float(bpm_val), bpm, genre, filename, audio)

        key_extractor = es.KeyExtractor(profileType="edma")
        key, scale, strength = key_extractor(audio)
        camelot = CAMELOT_MAP.get((key, scale), f"{key} {scale}")

        return bpm, camelot, float(strength), None
    except Exception as exc:
        return None, None, None, f"Essentia analysis failed: {exc}"


# ---------------------------------------------------------------------------
# ID3 Tag Operations
# ---------------------------------------------------------------------------

def embed_id3_tags(
    file_path: Path,
    bpm: int | None,
    key: str | None,
    genre: str | None,
    artist: str | None,
    title: str | None,
    *,
    preserve_existing: bool = True,
) -> tuple[bool, str | None]:
    if ID3 is None:
        return False, "mutagen missing"
    try:
        try:
            tags = ID3(file_path)
        except ID3NoHeaderError:
            tags = ID3()

        changed = False

        def set_text(frame_id: str, frame: Any, value: str | None) -> None:
            nonlocal changed
            if not value:
                return
            existing = first_tag(tags, frame_id)
            if preserve_existing and (real_genre(existing) if frame_id == "TCON" else existing):
                return
            if existing != value:
                tags[frame_id] = frame(encoding=3, text=value)
                changed = True

        set_text("TBPM", TBPM, str(bpm) if bpm else None)
        set_text("TKEY", TKEY, key)
        set_text("TCON", TCON, genre if genre and genre != "Unknown" else None)
        set_text("TPE1", TPE1, artist if artist and artist != "Unknown" else None)
        set_text("TIT2", TIT2, title if title and title != "Unknown" else None)

        if changed:
            tags.save(file_path, v2_version=3)
        return changed, None
    except Exception as exc:
        return False, f"ID3 write failed: {exc}"


# ---------------------------------------------------------------------------
# Track Execution Pipeline
# ---------------------------------------------------------------------------

def file_minutes(path: Path) -> float | None:
    """How long an MP3 is, or None where its header does not say."""
    from mutagen.mp3 import MP3
    try:
        return MP3(path).info.length / 60
    except Exception as exc:
        logging.warning("Could not read the length of %s: %s", path.name, exc)
        return None


def process_track(
    file_path: Path,
    session: "requests.Session",
    acoustid_key: str,
    *,
    dry_run: bool,
    preserve_existing: bool,
    cache: dict[str, Any],
    analyse: Any = None,
) -> TrackResult:
    """`analyse`: what listens to the file (default: here and now)."""
    errors: list[str] = []
    filename = file_path.name
    existing = read_existing_metadata(file_path)

    parsed_artist, parsed_title = parse_filename(filename)

    if preserve_existing and existing["artist"]:
        artist = existing["artist"]
    else:
        artist = parsed_artist or "Unknown"

    if preserve_existing and existing["title"]:
        title = existing["title"]
    else:
        title = parsed_title or "Unknown"

    cache_key = file_path_signature(file_path)
    cached = cache.get(cache_key, {})

    acoustid_match = False

    # -----------------------------------------------------------------
    # Fix D: sentinel is presence of "acoustid_match", NOT truthiness.
    # A cached no-match entry suppresses redundant fpcalc on later runs.
    # -----------------------------------------------------------------
    if preserve_existing and existing["artist"] and existing["title"]:
        pass                                # nothing it could tell that would be used
    elif "acoustid_match" in cached:
        if cached.get("artist") and (not existing["artist"] or not preserve_existing):
            artist = cached["artist"]
        if cached.get("title") and (not existing["title"] or not preserve_existing):
            title = cached["title"]
        acoustid_match = bool(cached.get("acoustid_match"))
    else:
        duration, fingerprint, fp_error = get_acoustid_fingerprint(file_path)
        if fp_error:
            errors.append(fp_error)
        fp_artist, fp_title, acoustid_error = lookup_acoustid(
            session, acoustid_key, duration, fingerprint
        )
        if acoustid_error and acoustid_error != "no matching recording found":
            errors.append(acoustid_error)
        if fp_artist and (not existing["artist"] or not preserve_existing):
            artist = fp_artist
        if fp_title and (not existing["title"] or not preserve_existing):
            title = fp_title
        acoustid_match = bool(fp_artist and fp_title)

        cache[cache_key] = {
            "artist": fp_artist,
            "title": fp_title,
            "acoustid_match": acoustid_match,
        }

    if preserve_existing and existing["genre"]:
        genre = existing["genre"]
    else:
        genre_cache_key = (
            f"genre::{normalize_text(artist)}::{normalize_text(title)}::{normalize_text(filename)}"
        )
        cached_genre = cache.get(genre_cache_key)
        # "Electronic" was cached by runs whose lookups failed: asked again.
        if isinstance(cached_genre, str) and cached_genre and cached_genre != "Electronic":
            genre = cached_genre
        else:
            resolved_genre, genre_error = lookup_genre(
                session, artist, title, filename, folder=file_path.parent.name,
            )
            genre = resolved_genre
            if genre_error and genre == "Electronic":
                errors.append(genre_error)
            else:
                cache[genre_cache_key] = genre

    # -----------------------------------------------------------------
    # Essentia runs unconditionally: analysis is verification telemetry,
    # decoupled from the --overwrite policy.
    # -----------------------------------------------------------------
    analyzed_bpm, analyzed_key, analyzed_key_strength, analysis_error = (
        analyse or analyze_audio_essentia)(file_path, genre, filename)
    if analysis_error:
        errors.append(analysis_error)

    # Active tag assignment: existing ID3 wins under preserve_existing
    # only when it parses / is non-empty; otherwise fall back to analysis.
    existing_bpm = parse_bpm(existing["bpm"]) if preserve_existing else None
    bpm = existing_bpm if existing_bpm is not None else analyzed_bpm

    if preserve_existing and existing["key"]:
        key = existing["key"]
    else:
        key = analyzed_key

    if not dry_run:
        changed, write_error = embed_id3_tags(
            file_path, bpm, key, genre, artist, title,
            preserve_existing=preserve_existing,
        )
        if write_error:
            errors.append(write_error)

        # Re-key fingerprint cache entry if the write mutated the file.
        if cache_key in cache:
            cache[file_path_signature(file_path)] = cache.pop(cache_key)

    return TrackResult(
        filename=filename,
        filepath=str(file_path),
        bpm=bpm,
        key=key,
        analyzed_bpm=analyzed_bpm,
        analyzed_key=analyzed_key,
        analyzed_key_strength=analyzed_key_strength,
        genre=genre,
        artist=artist,
        title=title,
        acoustid_match=acoustid_match,
        errors=errors,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Enhance MP3 metadata for a DJ library.")
    parser.add_argument("music_dir", nargs="?", type=Path, default=DEFAULT_MUSIC_DIR)
    parser.add_argument("--catalog", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--top-only", action="store_true", help="only the files in the folder itself")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 3),
                        help="files listened to at once (default: a third of the cores)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--new-only", action="store_true",
                        help="analyse only files the catalog does not hold yet; keep its rows for the rest")
    parser.add_argument("--verbose", action="store_true")
    return parser


def _print_result(index: int, total: int, r: TrackResult) -> None:
    status = "OK" if not r.errors else "WARN"
    print(f"[{index}/{total}] {status} {r.filename}")
    print(f"    ├─ Artist: {r.artist}")
    print(f"    ├─ Title:  {r.title}")
    print(f"    ├─ Genre:  {r.genre}")
    print(f"    ├─ Key:    {r.key or 'Failed'}")
    print(f"    ├─ BPM:    {r.bpm or 'Failed'}")

    # Telemetry: only surface when it diverges from the active tag, so
    # the common case stays concise.
    key_differs = r.analyzed_key and r.analyzed_key != r.key
    bpm_differs = r.analyzed_bpm and r.analyzed_bpm != r.bpm

    if key_differs or bpm_differs:
        strength = (
            f" (strength {r.analyzed_key_strength:.3f})"
            if r.analyzed_key_strength is not None else ""
        )
        analyzed_key_str = r.analyzed_key or "Failed"
        analyzed_bpm_str = r.analyzed_bpm if r.analyzed_bpm is not None else "Failed"
        print(f"    ├─ Analyzed key: {analyzed_key_str}{strength}")
        print(f"    ├─ Analyzed BPM: {analyzed_bpm_str}")
    elif r.analyzed_key_strength is not None and not key_differs:
        print(f"    ├─ Key strength: {r.analyzed_key_strength:.3f}")

    print(f"    └─ AcoustID: {'matched' if r.acoustid_match else 'no match'}")
    for error in r.errors:
        print(f"       ! {error}")
    print()


def main() -> int:
    args = build_parser().parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    if requests is None:
        logging.error("python-requests is not installed")
        return 1
    if ID3 is None:
        logging.error("python-mutagen is not installed")
        return 1

    music_dir: Path = args.music_dir.expanduser().resolve()
    catalog_path = (args.catalog or music_dir / DEFAULT_CATALOG_NAME).expanduser()
    cache_path = (args.cache or music_dir / DEFAULT_CACHE_NAME).expanduser()

    if not music_dir.is_dir():
        logging.error("Directory does not exist: %s", music_dir)
        return 1

    # Links are passed over: a song linked into a second folder is one song.
    mp3_files = sorted(p for p in music_dir.glob("*.mp3" if args.top_only else "**/*.mp3")
                       if p.is_file() and not p.is_symlink()
                       and not any(part.startswith(".") for part in p.relative_to(music_dir).parts))
    if not mp3_files:
        logging.warning("No MP3 files found in %s", music_dir)
        return 0

    acoustid_key = os.getenv("ACOUSTID_API_KEY", ACOUSTID_API_KEY).strip()

    cache = {} if args.no_cache else load_json(cache_path, {})
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})

    print(f"[*] {len(mp3_files)} MP3 files; Essentia + AcoustID/MusicBrainz, {args.jobs} at a time...\n")

    before = {row["filepath"]: row for row in load_json(catalog_path, [])
              if isinstance(row, dict) and row.get("filepath")}
    held = {p: row for p, row in before.items() if row.get("bpm") and row.get("key")} if args.new_only else {}
    if args.new_only:
        print(f"[*] {sum(str(p) in held for p in mp3_files)} already in the catalog; keeping those rows.\n")

    todo = []
    for path in mp3_files:
        if str(path) in held:
            continue
        minutes = file_minutes(path) if str(path) not in before else None
        if minutes and minutes > MIX_MINUTES:
            print(f"    {path.name}: {minutes:.0f} min, a mix: left out")
            continue
        todo.append(path)

    # The rows of the files there are, each replaced as its file is done, so a
    # save at any moment is the whole library.
    rows: dict[str, dict] = {str(p): before[str(p)] for p in mp3_files if str(p) in before}

    def save() -> None:
        if args.dry_run:
            return
        atomic_json_dump(catalog_path, [rows[str(p)] for p in mp3_files if str(p) in rows])
        if not args.no_cache:
            atomic_json_dump(cache_path, dict(cache))

    results: list[TrackResult] = []
    # Essentia listens in processes of its own; tags, lookups and the cache stay
    # here, each waiting for its own file's answer.
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
    with ProcessPoolExecutor(max(1, args.jobs)) as ears, ThreadPoolExecutor(max(1, args.jobs)) as hands:
        def one(path: Path) -> TrackResult:
            return process_track(
                path, session, acoustid_key,
                dry_run=args.dry_run, preserve_existing=not args.overwrite, cache=cache,
                analyse=lambda *what: ears.submit(analyze_audio_essentia, *what).result(),
            )
        waiting = {hands.submit(one, path): path for path in todo}
        try:
            for index, future in enumerate(as_completed(waiting), start=1):
                try:
                    result = future.result()
                except Exception as exc:                # one bad file is not the end of the run
                    logging.error("%s: %s: %s", waiting[future].name, type(exc).__name__, exc)
                    continue
                results.append(result)
                rows[result.filepath] = asdict(result)
                _print_result(index, len(todo), result)
                if index % SAVE_EVERY == 0:
                    save()
        except BaseException:
            for future in waiting:
                future.cancel()
            save()
            raise
    save()
    failed = len(todo) - len(results)

    success_count = sum(not r.errors for r in results)
    warning_count = len(results) - success_count
    print("[✓] Analysis complete.")
    print(f"    Analysed: {len(results)} | Clean: {success_count} | Warnings: {warning_count} | Failed: {failed} | "
          f"In the catalog: {len(rows)}")
    if not args.dry_run:
        print(f"    Catalog: {catalog_path}")
        if not args.no_cache:
            print(f"    Cache:   {cache_path}")

    return 0 if warning_count == 0 and not failed else 2


# Essentia, mutagen and requests live in the user venv, not the system Python.
USER_VENV_PYTHON = Path.home() / ".venvs" / "user-site" / "bin" / "python3"

if __name__ == "__main__":
    if essentia is None and USER_VENV_PYTHON.is_file() and not os.environ.get("ENHANCE_METADATA_REEXEC"):
        os.environ["ENHANCE_METADATA_REEXEC"] = "1"
        os.execv(str(USER_VENV_PYTHON), [str(USER_VENV_PYTHON), *sys.argv])
    raise SystemExit(main())
