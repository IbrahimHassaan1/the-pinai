"""Release-name classification heuristics (research R6, FR-006, SC-005).

Pure, regex-driven — no hardcoded title lists. Show markers beat year
tokens; junk release tags are stripped; a misspelling map (config-extendable)
normalizes known typos.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
# Sxx / SxxEyy token: delimited on both sides, digits not part of a longer word
_SXXEYY = re.compile(r"(?:^|[\s._-])S(\d{1,2})(?:E\d{1,2})?(?=$|[\s._-])", re.IGNORECASE)
_EPISODE_ONLY = re.compile(r"(?:^|[\s._-])E\d{1,2}\b", re.IGNORECASE)
_SEASON_WORD = re.compile(r"(?<![\w.-])season[\s._-]*(\d{1,2})\b", re.IGNORECASE)
_SHOW_WORDS = re.compile(r"\b(complete\s+series|series|episodes?)\b", re.IGNORECASE)
_CHILD_EPISODE = re.compile(r"\bepisode\s*\d+|s\d{1,2}e\d{1,2}\b", re.IGNORECASE)
_CHILD_SEASON = re.compile(r"\bseason[\s._-]*(\d{1,2})\b|/s(\d{1,2})/", re.IGNORECASE)
# scene group suffix: ALLCAPS tag after a dash at the very end (x264-FTU)
_SCENE_GROUP = re.compile(r"-[A-Z]{2,}$")
_BRACKET = re.compile(r"\[[^\]]*\]")
_PAREN_YEAR = re.compile(r"\(\s*((?:19|20)\d{2})\s*\)")
_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

#: release noise tokens; matched against the whole lowercased token
_JUNK_TOKENS = {
    "720p", "1080p", "2160p", "480p", "4k",
    "x264", "x265", "h264", "h265", "hevc", "avc", "hd", "sd", "fhd",
    "bluray", "dvdrip", "dvdscreener", "webrip", "web-dl", "webdl",
    "hdrip", "dvd", "hdtv", "cam", "ts", "tc", "r5", "r6",
    "10bit", "8bit", "hdr", "hdr10", "hdr10+", "dolby", "dts", "aac", "ac3", "dd5.1", "5.1",
    "dual", "audio", "multi", "subbed", "subs", "eng", "eng-subs", "subtitulos",
    "yts", "yts.am", "rarbg", "1337p2p", "eztv", "animetosho",
    "dual-audio", "multi-audio", "complete", "series", "unrated", "repack", "proper",
    "com", "net", "org", "site", "+", "movies",
}
#: tokens matching these patterns are junk too (e.g. "950MB", "AFG[1Of]")
_JUNK_PATTERNS = [re.compile(r"^\d+\s?(mb|gb|kb)$", re.IGNORECASE),
                  re.compile(r"^xvid$|^\d+bit$", re.IGNORECASE)]
_MOVIE_SUFFIXES = [".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".flv", ".wmv", ".ts"]


@dataclass
class Classification:
    raw_name: str
    kind: str                       # movie | tv | unclassified
    clean_title: str | None
    year: int | None
    season: int | None


def _strip_extension(name: str) -> str:
    lowered = name.lower()
    for suffix in _MOVIE_SUFFIXES:
        if lowered.endswith(suffix):
            return name[: -len(suffix)]
    return name


def _is_junk(token: str) -> bool:
    lowered = token.lower()
    if lowered in _JUNK_TOKENS:
        return True
    t = lowered.strip("._-")
    if not t or t in _JUNK_TOKENS:
        return True
    return any(p.match(t) for p in _JUNK_TOKENS_PATTERNS_COMPILED)


_JUNK_TOKENS_PATTERNS_COMPILED = _JUNK_PATTERNS + [
    re.compile(r"^shaani\w*", re.IGNORECASE),        # ShAaNiG mirrors
    re.compile(r"^dual[-\s]?audio$", re.IGNORECASE),
    re.compile(r"^eng[-\s]?subs?$", re.IGNORECASE),
    re.compile(r"^yytyad$", re.IGNORECASE),
]


def slugify(name: str) -> str:
    """Filesystem-safe: illegal chars → spaces, collapse, trim."""
    return re.sub(r"\s+", " ", _ILLEGAL.sub(" ", name)).strip()


def _overlaps_marker(match, *markers) -> bool:
    """True when the year match lies inside a season/episode marker span."""
    return any(m is not None and m.start() <= match.start() < m.end() for m in markers)


def classify(raw_name: str, child_names: list[str] | None = None,
             misspellings: dict[str, str] | None = None) -> Classification:
    """Classify one download item (file or folder name).

    `child_names` are relative paths of the item's files (folders only):
    episode/season markers found there upgrade an otherwise-movie/undetermined
    item to TV. Returns kind ∈ {movie, tv, unclassified}.
    """
    misspellings = ({"arcarne": "arcane"} if misspellings is None else misspellings)
    name = _strip_extension(raw_name)
    name = _ILLEGAL.sub(" ", name)
    name = _BRACKET.sub(" ", name)          # [Judas], [BD 1080p] ...
    name = _SCENE_GROUP.sub(" ", name)      # trailing -GROUP scene tag

    # --- year (before markers are removed; lookaround rejects 720p/10bit) ---
    year_match = _YEAR.search(name)
    year = int(year_match.group(1)) if year_match else None

    # --- show markers on the item name itself -------------------------------
    season = None
    is_show = False
    m_season = _SEASON_WORD.search(name)
    m_sxx = _SXXEYY.search(name)
    if m_sxx:
        season = int(m_sxx.group(1))
        is_show = True
    elif m_season:
        season = int(m_season.group(1))
        is_show = True
    elif _SHOW_WORDS.search(name):
        is_show = True
    elif _EPISODE_ONLY.search(name):
        is_show = True

    # --- children evidence (only if name alone is inconclusive) -------------
    child_season = None
    has_child_episodes = False
    for child in child_names or []:
        if _CHILD_EPISODE.search(child):
            has_child_episodes = True
        m_child = _CHILD_SEASON.search(child)
        if m_child:
            child_season = int(next(g for g in m_child.groups() if g))
    if has_child_episodes and not is_show and not year:
        is_show = True

    # --- title extraction ----------------------------------------------------
    text = name
    if year and not _overlaps_marker(year_match, m_sxx, m_season):
        text = _PAREN_YEAR.sub(" ", text)
        text = _YEAR.sub(" ", text, count=1)
    if m_sxx:
        text = _SXXEYY.sub(" ", text, count=1)   # leading separator consumed by pattern
    if m_season and _SEASON_WORD.search(text):
        text = _SEASON_WORD.sub(" ", text, count=1)
    if _SHOW_WORDS.search(text):
        text = _SHOW_WORDS.sub(" ", text)

    title = _clean_words(text)

    # misspelling normalization (case-insensitive; replacement keeps token casing)
    if title:
        def _fix(word: str) -> str:
            rep = misspellings.get(word.lower())
            if rep is None:
                return word
            return rep.capitalize() if word[:1].isupper() else rep
        title = " ".join(_fix(w) for w in title.split())

    if not title:
        return Classification(raw_name, "unclassified", None, None, None)
    if not is_show and not year:
        return Classification(raw_name, "unclassified", None, None, None)
    kind = "tv" if is_show else "movie"
    if season is None and kind == "tv":
        season = child_season
    return Classification(raw_name, kind, title, year, season)


def _clean_words(text: str) -> str:
    """Extract the human title from a cleaned release name.

    Scene-style stretches (dot/underscore separated) are tokenized and
    junk-filtered; human-style phrases keep multi-word titles intact
    ("Hunter x Hunter") — only leading/trailing junk words are trimmed.
    """
    kept: list[str] = []
    for segment in re.split(r"[()]", text):
        segment = segment.strip()
        if not segment:
            continue
        if re.search(r"[._]", segment):
            # dot/underscore-separated scene name: tokenize, keep hyphenated
            # tags (WEB-DL) whole, drop junk tokens
            kept.extend(t for t in re.split(r"[\s._]+", segment) if t and not _is_junk(t))
            continue
        tokens = segment.split()
        if " " not in tokens[0] and segment.count("-") >= 2:
            # dashed scene stretch: Series-Name-2015-x265
            kept.extend(t for t in re.split(r"[\s._-]+", segment) if t and not _is_junk(t))
            continue
        junk_count = sum(1 for t in tokens if _is_junk(t))
        if junk_count == len(tokens):
            continue                            # pure release noise
        if junk_count == 0:
            kept.extend(tokens)                 # human phrase, kept intact
        else:
            # mixed human phrase with tag words ("Amélie 720p"): drop junk only
            kept.extend(t for t in tokens if not _is_junk(t))
    return re.sub(r"\s+", " ", " ".join(kept)).strip()
