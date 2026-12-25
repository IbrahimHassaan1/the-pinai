"""US2 unit tests: naming classification (SC-005 20-item table, T021).

Rules under test (research R6, FR-006):
- show markers (Sxx/Exx/"Season N"/"Complete Series") beat year tokens
- year regex (?<!\\d)(19|20)\\d{2}(?!\\d) — dotted/dashed separators included
- junk release tags stripped (resolution/codec/group/etc.), never in title
- misspelling map applied case-insensitively ("Arcarne" -> "Arcane")
- no marker and no year -> unclassified
"""
from __future__ import annotations

import pytest

from pinai.organize.naming import classify

MISSPELLINGS = {"arcarne": "arcane"}

# (raw_name, child_names, expected kind, expected title, expected year, expected season)
TABLE = [
    ("Arcane S01", ["Episode 1.mp4", "Episode 2.mp4"], "tv", "Arcane", None, 1),
    ("Arcarne.S02", ["Episode 1.mp4"], "tv", "Arcane", None, 2),
    ("Perfect Blue (1997) [BluRay] [720p] [YTS.AM]",
     ["Perfect.Blue.1997.720p.mp4"], "movie", "Perfect Blue", 1997, None),
    ("[Judas] Hunter x Hunter (2011) (Complete Series + Movies) [BD 1080p][HEVC x265 10bit][Dual-Audio][Eng-Subs]",
     ["Season 1/Episode 1.mp4"], "tv", "Hunter x Hunter", 2011, 1),
    ("Spirited.Away.2001.720p.BluRay.950MB.ShAaNiG.com.mp4",
     None, "movie", "Spirited Away", 2001, None),
    ("Demo.Talk.2026.mp4", None, "movie", "Demo Talk", 2026, None),
    ("silent_clip.mp4", None, "unclassified", None, None, None),
    ("corrupt.mp4", None, "unclassified", None, None, None),
    ("random download without markers.mp4", None, "unclassified", None, None, None),
    ("Some Movie (1997).mp4", None, "movie", "Some Movie", 1997, None),
    ("Documentary-Name-2015-1080p-x265", None, "movie", "Documentary Name", 2015, None),
    ("Arcane S01E03", None, "tv", "Arcane", None, 1),
    ("Fringe S01E03 1080p x265", None, "tv", "Fringe", None, 1),
    ("The.Witcher.S02E01.720p.WEB-DL.10bit", None, "tv", "The Witcher", None, 2),
    ("Show Name Season 3", None, "tv", "Show Name", None, 3),
    ("Movie.Title.1999.1080p.BluRay.x264-FTU", None, "movie", "Movie Title", 1999, None),
    ("Arcane (2021) S01", None, "tv", "Arcane", 2021, 1),
    ("Some.Show.S02E05.1080p.WEB-DL.10bit", None, "tv", "Some Show", None, 2),
    ("Amélie (2001) 720p", None, "movie", "Amélie", 2001, None),
    ('Bad<>:"Name (2005).mp4', None, "movie", "Bad Name", 2005, None),
]


@pytest.mark.parametrize("raw,children,kind,title,year,season", TABLE)
def test_classification_table(raw, children, kind, title, year, season):
    result = classify(raw, child_names=children, misspellings=MISSPELLINGS)
    assert result.kind == kind, f"{raw}: kind {result.kind} != {kind}"
    assert result.clean_title == title, f"{raw}: title {result.clean_title!r} != {title!r}"
    assert result.year == year, f"{raw}: year {result.year} != {year}"
    assert result.season == season, f"{raw}: season {result.season} != {season}"


def test_junk_tokens_never_in_title():
    result = classify("Spirited.Away.2001.720p.BluRay.950MB.ShAaNiG.com.mp4")
    lowered = result.clean_title.lower()
    for junk in ("720p", "bluray", "950mb", "shaani", "x265", "1080p", "web-dl"):
        assert junk not in lowered, f"{junk} leaked into title {result.clean_title!r}"


def test_unclassified_never_has_title():
    for name in ("whatever.mp4", "new file 123.mkv"):
        assert classify(name).kind == "unclassified"
        assert classify(name).clean_title is None
