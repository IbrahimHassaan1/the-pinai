"""ScriptSegment / SubtitleDocument core types and time→frame mapping (E2)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ScriptSegment:
    """One line of dialogue: ordinal, [start, end) window in seconds, text."""

    index: int
    start: float
    end: float
    text: str


def map_segment(seg: ScriptSegment, fps: float, total_frames: int) -> tuple[int, int]:
    """Convert a segment's time window to clamped frame indices (E2 derived rule).

    Implements the 'transcript drift' edge case: results are always within
    [0, total_frames-1] and start <= end after clamping.
    """
    hi = max(total_frames - 1, 0)
    start_frame = min(max(int(seg.start * fps), 0), hi)
    end_frame = min(max(int(seg.end * fps), 0), hi)
    if end_frame < start_frame:
        end_frame = start_frame
    return start_frame, end_frame


def active_segment(segments: list[ScriptSegment], t: float) -> ScriptSegment | None:
    """Return the line displayed at time `t` (end-exclusive).

    Edge case rule: on overlap, the latest-starting line wins — never stack
    two different lines.
    """
    candidates = [s for s in segments if s.start <= t < s.end]
    if not candidates:
        return None
    return max(candidates, key=lambda s: s.start)
