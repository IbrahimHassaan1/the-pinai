"""Shared pytest fixtures (task T003)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make src/ importable without installation (editable install also works)
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pinai.devfixture import make_clip  # noqa: E402


@pytest.fixture()
def tiny_clip(tmp_path: Path) -> Path:
    """12-frame silent synthetic clip — fast base for render tests."""
    return make_clip(tmp_path / "clip.mp4", with_audio=False, frames=12)


@pytest.fixture()
def talking_clip(tmp_path: Path) -> Path:
    """12-frame clip WITH a tone audio track — verifies audio mux path."""
    return make_clip(tmp_path / "talk.mp4", with_audio=True, frames=12)


@pytest.fixture()
def sample_srt(tmp_path: Path) -> Path:
    """Hand-written sidecar with two segments (one long, one non-ASCII)."""
    content = (
        "1\n00:00:00,500 --> 00:00:01,500\nA short line\n\n"
        "2\n00:00:01,800 --> 00:00:02,500\n"
        "これは日本語の台詞です with a very long trailing english "
        "segment that must wrap across several lines to fit inside the tiny frame width\n\n"
    )
    path = tmp_path / "sidecar.srt"
    path.write_text(content, encoding="utf-8")
    return path
