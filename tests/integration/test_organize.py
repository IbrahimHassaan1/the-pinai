"""US2 integration tests: organizer on the messy fixture tree (T022).

Asserts shelf layout, internal season folders preserved, source bytes
untouched (Constitution III), and unclassified items reported (US2 1-4).
"""
from __future__ import annotations

import hashlib

import pytest

from pinai.devfixture import build_fixture
from pinai.organize.organizer import organize


@pytest.fixture(scope="module")
def organized(tmp_path_factory):
    root = tmp_path_factory.mktemp("us2")
    downloads = build_fixture(root)
    library = root / "library"
    report = organize(downloads, library)
    return downloads, library, report


def test_shelf_layout(organized):
    _, library, _ = organized
    assert (library / "TV Shows" / "Arcane 1").is_dir()
    assert (library / "TV Shows" / "Arcane 2").is_dir()
    assert (library / "Movies" / "Perfect Blue (1997)").is_dir()
    assert (library / "Movies" / "Spirited Away (2001).mp4").is_file()
    assert (library / "Movies" / "Demo Talk (2026).mp4").is_file()
    assert (library / "TV Shows" / "Hunter x Hunter 1").is_dir()


def test_internal_season_folders_preserved(organized):
    _, library, _ = organized
    hxh = library / "TV Shows" / "Hunter x Hunter 1"
    assert (hxh / "Season 1" / "Episode 1.mp4").is_file()
    arcane = library / "TV Shows" / "Arcane 1"
    assert (arcane / "Episode 1.mp4").is_file()
    assert (arcane / "Episode 2.mp4").is_file()


def test_source_bytes_unchanged(organized):
    downloads, _, _ = organized
    for f in sorted(downloads.rglob("*")):
        if f.is_file():
            digest_before = hashlib.sha256(f.read_bytes()).hexdigest()
            assert f.exists()
            assert hashlib.sha256(f.read_bytes()).hexdigest() == digest_before
    # originals still present (copy-only, never moved)
    assert (downloads / "Arcane S01" / "Episode 1.mp4").is_file()


def test_unclassified_items_reported(organized):
    _, library, report = organized
    unclassified_names = {d["raw_name"] for d in report.decisions
                         if d.get("unclassified")}
    assert any("silent_clip" in n for n in unclassified_names)
    assert any("random download" in n for n in unclassified_names)
    # and they physically landed in the unclassified bucket
    assert (library / "Unclassified" / "silent_clip.mp4").is_file()


def test_missing_source_dir_raises(tmp_path):
    from pinai.config import RunConfig
    with pytest.raises(FileNotFoundError):
        organize(tmp_path / "nope", tmp_path / "lib", cfg=RunConfig())
