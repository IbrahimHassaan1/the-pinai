"""Streaming video frame I/O via OpenCV (research R1/R4).

Never loads a full feature into RAM: `iter_chunks` yields fixed-size windows.
Inputs are opened read-only and never mutated (Constitution III).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

VIDEO_EXTENSIONS = {".mkv", ".mp4", ".avi", ".mov", ".webm", ".mpg", ".mpeg"}


@dataclass
class VideoInfo:
    path: Path
    width: int
    height: int
    fps: float
    total_frames: int
    has_audio: bool


def _ffprobe_bin() -> str:
    found = shutil.which("ffprobe")
    if not found:
        raise EnvironmentError("ffprobe not found on PATH — install ffmpeg (see quickstart.md Prerequisites)")
    return found


def detect_audio_stream(path: Path | str) -> bool:
    """True when the container has at least one audio stream (FR-012)."""
    try:
        out = subprocess.run(
            [_ffprobe_bin(), "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "json", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout
        return bool(json.loads(out).get("streams"))
    except (EnvironmentError, subprocess.CalledProcessError, json.JSONDecodeError):
        return False


def probe_video(path: Path | str, fps_override: float | None = None) -> VideoInfo:
    """Read container metadata only (no frame decode)."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise ValueError(f"Cannot decode video (corrupt or unsupported): {path.name}")
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid frame dimensions probed on {path.name}: {width}x{height}")
    if fps_override:
        fps = float(fps_override)
    if fps <= 0:
        raise ValueError(
            f"Undetectable frame rate for {path.name} — supply an explicit rate with --fps (spec edge case)")
    return VideoInfo(path=path, width=width, height=height, fps=fps,
                     total_frames=total, has_audio=detect_audio_stream(path))


def iter_chunks(path: Path | str, size: int):
    """Yield ``(start_index, frames)`` windows of RGB uint8 arrays [n,H,W,3]."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Cannot decode video (corrupt or unsupported): {Path(path).name}")
    try:
        buffer, start = [], 0
        while True:
            ret, frame_bgr = cap.read()
            if not ret:
                break
            buffer.append(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
            if len(buffer) >= size:
                yield start, np.stack(buffer)
                start += len(buffer)
                buffer = []
        if buffer:
            yield start, np.stack(buffer)
    finally:
        cap.release()


class TempFrameWriter:
    """Interim MJPG .avi writer for the burned-in stream (final encode via ffmpeg)."""

    def __init__(self, path: Path | str, width: int, height: int, fps: float):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._writer = cv2.VideoWriter(
            str(self.path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height))
        if not self._writer.isOpened():
            raise ValueError(f"Could not open interim writer for {self.path}")

    def write_chunk(self, frames_rgb: np.ndarray) -> None:
        for frame in frames_rgb:
            self._writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))

    def release(self) -> None:
        self._writer.release()
