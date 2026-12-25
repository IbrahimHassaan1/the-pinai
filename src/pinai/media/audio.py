"""Audio extraction and final mux via ffmpeg subprocess (research R1)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _ffmpeg_bin() -> str:
    found = shutil.which("ffmpeg")
    if not found:
        raise EnvironmentError("ffmpeg not found on PATH — install ffmpeg (see quickstart.md Prerequisites)")
    return found


def extract_audio16k(video: Path | str, out_wav: Path | str) -> Path | None:
    """Extract mono 16 kHz WAV for ASR. Returns None when the title has no audio."""
    from pinai.media.frames import detect_audio_stream

    video, out_wav = Path(video), Path(out_wav)
    if not detect_audio_stream(video):
        return None
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [_ffmpeg_bin(), "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(out_wav)],
        capture_output=True, text=True, check=True,
    )
    return out_wav


def mux_audio(interim_video: Path | str, audio_source: Path | str, out_video: Path | str,
              crf: int = 23) -> Path:
    """Encode the interim burn-in stream to H.264 MP4 at source resolution,
    carrying the ORIGINAL audio from `audio_source` (FR-002 clarification)."""
    interim_video, audio_source, out_video = Path(interim_video), Path(audio_source), Path(out_video)
    out_video.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [_ffmpeg_bin(), "-y", "-i", str(interim_video), "-i", str(audio_source),
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-crf", str(crf),
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out_video)],
        capture_output=True, text=True, check=True,
    )
    return out_video


def encode_video_only(interim_video: Path | str, out_video: Path | str, crf: int = 23) -> Path:
    """Silent-source fallback: encode video with no audio track (US1 scenario 4)."""
    interim_video, out_video = Path(interim_video), Path(out_video)
    out_video.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [_ffmpeg_bin(), "-y", "-i", str(interim_video),
         "-map", "0:v:0", "-an", "-c:v", "libx264", "-crf", str(crf),
         "-pix_fmt", "yuv420p", str(out_video)],
        capture_output=True, text=True, check=True,
    )
    return out_video
