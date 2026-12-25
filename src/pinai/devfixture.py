"""Demo fixture generator (quickstart.md §Demo fixture, task T008).

Builds a messy 'downloads' tree with small synthetic clips — including a
silent clip, a corrupt file, a multi-season folder and typos — so every
validation scenario can run without real media.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np

FPS = 24.0
SIZE = 128
FRAMES = 72  # 3-second clips keep fixture runs fast


def _pattern_frames(n: int, size: int = SIZE) -> np.ndarray:
    """Colorful moving-pattern frames (prototype style), RGB uint8 [n,H,W,3]."""
    out = []
    for i in range(n):
        gy, gx = np.mgrid[0:size, 0:size]
        r = ((gx / size) * 255 * (0.5 + 0.5 * np.sin(i / 10))).astype(np.uint8)
        g = ((gy / size) * 255 * (0.5 + 0.5 * np.cos(i / 15))).astype(np.uint8)
        b = np.full((size, size), int(128 + 100 * np.sin(i / 5)), dtype=np.uint8)
        frame = np.stack([b, g, r], axis=-1)
        cv2.circle(frame, (size // 2 + int(size * 0.3 * np.sin(i / 8)),
                          size // 2 + int(size * 0.3 * np.cos(i / 8))),
                   size // 8, (255, 255, 255), -1)
        out.append(frame)
    return np.stack(out)


def make_clip(path: Path, with_audio: bool = False, frames: int = FRAMES,
              size: int = SIZE, fps: float = FPS) -> Path:
    """Write a synthetic mp4 clip; optionally add a sine tone audio track."""
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (size, size))
    for frame in _pattern_frames(frames, size):
        writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    writer.release()
    if with_audio:
        duration = frames / fps
        muxed = path.with_suffix(".tone.mp4")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(path),
             "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration:.3f}",
             "-c:v", "copy", "-c:a", "aac", "-shortest", str(muxed)],
            check=True, capture_output=True, text=True,
        )
        muxed.replace(path)
    return path


def make_corrupt(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"this is definitely not a video file" * 32)
    return path


MESSY_LAYOUT = {
    # folder items (shows)
    "Arcane S01": ["Episode 1.mp4", "Episode 2.mp4"],
    "Arcarne.S02": ["Episode 1.mp4"],
    # folder items (movies / series trees)
    "Perfect Blue (1997) [BluRay] [720p] [YTS.AM]": ["Perfect.Blue.1997.720p.mp4"],
    "[Judas] Hunter x Hunter (2011) (Complete Series + Movies) [BD 1080p][HEVC x265 10bit][Dual-Audio][Eng-Subs]":
        ["Season 1/Episode 1.mp4"],
    # flat-file items
    "Spirited.Away.2001.720p.BluRay.950MB.ShAaNiG.com.mp4": None,
    "Demo.Talk.2026.mp4": None,
    "silent_clip.mp4": None,
    "corrupt.mp4": None,
    "random download without markers.mp4": None,
}


def build_fixture(out_dir: Path) -> Path:
    """Create <out_dir>/downloads with the messy tree; returns downloads dir."""
    downloads = Path(out_dir) / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    for name, children in MESSY_LAYOUT.items():
        if children is None:
            target = downloads / name
            if name.startswith("corrupt"):
                make_corrupt(target)
            elif name.startswith("silent"):
                make_clip(target, with_audio=False)
            elif name.startswith("Demo.Talk"):
                make_clip(target, with_audio=True)
            else:
                make_clip(target, with_audio=False)
        else:
            folder = downloads / name
            for child in children:
                make_clip(folder / child, with_audio=(child == "Episode 1.mp4"))
    return downloads


def main() -> None:
    parser = argparse.ArgumentParser(prog="pinai.devfixture")
    parser.add_argument("--out", required=True, help="fixture output directory")
    args = parser.parse_args()
    downloads = build_fixture(Path(args.out))
    count = sum(1 for _ in downloads.rglob("*") if _.is_file())
    print(f"Fixture created at {downloads} ({count} files)")


if __name__ == "__main__":
    main()
