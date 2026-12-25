"""US3 integration test: whole-library batch run (T027, SC-004).

3-title tree (1 corrupt, 1 silent) with mocked ASR (analyze C1): statuses,
failure isolation, exit-0-despite-failures, skip-on-second-run, --force redo.
"""
from __future__ import annotations

import hashlib

import pytest

from pinai.config import RunConfig
from pinai.devfixture import make_clip, make_corrupt
from pinai.pipeline import run_batch
from pinai.subtitles.model import ScriptSegment


def fake_asr(wav_path, cfg):
    return [ScriptSegment(1, 0.1, 1.0, "Batch line one"),
            ScriptSegment(2, 1.2, 2.0, "Batch line two")]


@pytest.fixture()
def batch_dirs(tmp_path):
    downloads = tmp_path / "downloads"
    make_clip(downloads / "Talking.Show.2020.mp4", with_audio=True)
    make_clip(downloads / "Quiet.Movie.2019.mp4", with_audio=False)
    make_corrupt(downloads / "Broken.2021.mp4")            # year -> movie shelf, fails at render
    make_clip(downloads / "stray download no markers.mp4", with_audio=False)  # unclassified
    return downloads, tmp_path / "out"


def test_batch_statuses_and_report(batch_dirs):
    downloads, out = batch_dirs
    report = run_batch(RunConfig(), downloads, out, asr=fake_asr)

    statuses = {e["title"]: e["status"] for e in report["results"]}
    # corrupt (classified as movie by its year) fails at render with a reason
    failed_titles = [t for t, s in statuses.items() if s == "failed"]
    assert any("Broken" in t for t in failed_titles)
    assert any(v == "failed" for v in statuses.values())
    assert any(e["status"] == "done" for e in report["results"])
    counts = report["counts"]
    assert counts["failed"] >= 1
    assert counts["unclassified"] == 1        # "stray download no markers"
    assert counts["done"] >= 1
    # report structure (E5): seed, device, timings, organize decisions
    assert report["seed"] == 42
    assert "device" in report and "timings" in report
    assert report["organize_decisions"]
    # run-report.json written
    assert (out / "run-report.json").is_file()
    # library shelf exists (stage 1 = organize, FR-008 clarification)
    assert (out / "library" / "Movies").is_dir()


def test_batch_second_run_skips_and_force_redoes(batch_dirs):
    downloads, out = batch_dirs
    first = run_batch(RunConfig(), downloads, out, asr=fake_asr)
    assert first["counts"]["skipped"] == 0

    second = run_batch(RunConfig(), downloads, out, asr=fake_asr)
    assert second["counts"]["skipped"] >= 1
    assert second["counts"]["done"] == 0

    forced = run_batch(RunConfig(), downloads, out, asr=fake_asr, force=True)
    assert forced["counts"]["skipped"] == 0
    assert forced["counts"]["done"] >= 1


def test_batch_source_bytes_unchanged(batch_dirs):
    downloads, out = batch_dirs
    digests = {f: hashlib.sha256(f.read_bytes()).hexdigest()
               for f in downloads.rglob("*.mp4")}
    run_batch(RunConfig(), downloads, out, asr=fake_asr)
    for f, digest in digests.items():
        assert f.read_bytes() and hashlib.sha256(f.read_bytes()).hexdigest() == digest


def test_batch_missing_downloads_raises(tmp_path):
    from pinai.config import RunConfig as RC
    with pytest.raises(FileNotFoundError):
        run_batch(RC(), tmp_path / "nope", tmp_path / "out")
