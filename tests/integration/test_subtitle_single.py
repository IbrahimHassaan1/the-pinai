"""T013 — integration tests: single-title subtitling (US1, SC-001/002/003/007)."""
import hashlib

import pytest

from pinai.config import RunConfig
from pinai.media.frames import probe_video
from pinai.pipeline import subtitle_title
from pinai.subtitles.model import ScriptSegment


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fake_asr(wav_path, cfg):
    """Mocked ASR per analyze finding C1: deterministic segments, no model download."""
    return [
        ScriptSegment(1, 0.2, 1.0, "First spoken line"),
        ScriptSegment(2, 1.2, 2.2, "Second line which is considerably longer than the frame width"),
    ]


def test_sidecar_mode_renders_with_audio_and_original_resolution(
        talking_clip, sample_srt, tmp_path):
    out_dir = tmp_path / "out"
    before = sha256(talking_clip)
    result = subtitle_title(RunConfig(), talking_clip, out_dir, srt_path=sample_srt)
    assert result["status"] == "done"
    final = probe_video(result["video_path"])
    source = probe_video(talking_clip)
    assert (final.width, final.height) == (source.width, source.height)  # FR-014
    assert final.has_audio  # FR-002 muxed original audio
    assert out_dir not in (talking_clip.parent,)
    assert sha256(talking_clip) == before  # SC-003 source unchanged
    sidecar = result["srt_path"]
    assert sidecar.exists() and sidecar.read_text(encoding="utf-8").strip()


def test_asr_mode_writes_sidecar_from_transcript(talking_clip, tmp_path, monkeypatch):
    out_dir = tmp_path / "out2"
    result = subtitle_title(RunConfig(), talking_clip, out_dir, asr=fake_asr)
    assert result["status"] == "done"
    text = result["srt_path"].read_text(encoding="utf-8")
    assert "First spoken line" in text
    assert "-->" in text


def test_silent_clip_reports_no_dialogue_and_still_renders(tiny_clip, tmp_path):
    """tiny_clip has NO audio and no --srt: US1 scenario 4 (no dialogue found)."""
    result = subtitle_title(RunConfig(), tiny_clip, tmp_path / "out3")
    assert result["status"] == "no_dialogue"
    final = probe_video(result["video_path"])
    assert final.width == probe_video(tiny_clip).width


def test_skip_existing_and_force(talking_clip, sample_srt, tmp_path):
    out_dir = tmp_path / "out4"
    first = subtitle_title(RunConfig(), talking_clip, out_dir, srt_path=sample_srt)
    again = subtitle_title(RunConfig(), talking_clip, out_dir, srt_path=sample_srt)
    assert again["status"] == "skipped"
    forced = subtitle_title(RunConfig(), talking_clip, out_dir,
                            srt_path=sample_srt, force=True)
    assert forced["status"] == "done"


def test_corrupt_clip_raises_clear_error(tmp_path):
    bad = tmp_path / "broken.mp4"
    bad.write_bytes(b"nope" * 100)
    with pytest.raises(ValueError, match="Cannot decode"):
        subtitle_title(RunConfig(), bad, tmp_path / "out5", asr=fake_asr)
