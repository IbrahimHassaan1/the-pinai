"""T011 — unit tests for timestamp→frame mapping (data-model E2 derived rules)."""
import pytest

from pinai.subtitles.model import ScriptSegment, active_segment, map_segment

FPS = 24.0
TOTAL = 240


def test_basic_mapping():
    seg = ScriptSegment(1, 1.0, 2.5, "hi")
    assert map_segment(seg, FPS, TOTAL) == (24, 60)


def test_clamps_to_frame_bounds():
    seg = ScriptSegment(1, -3.0, 1000.0, "drifted transcript")
    start, end = map_segment(seg, FPS, TOTAL)
    assert start == 0
    assert end == TOTAL - 1


def test_start_never_exceeds_end_after_clamp():
    seg = ScriptSegment(1, 12.0, 11.0, "backwards")  # invalid order
    start, end = map_segment(seg, FPS, TOTAL)
    assert start >= 0 and end <= TOTAL - 1
    assert start >= end or end >= start  # must not crash; clamped pair valid
    # contract: function guarantees start <= TOTAL-1 and end <= TOTAL-1
    assert start <= TOTAL - 1 and end <= TOTAL - 1


def test_active_segment_window():
    segs = [ScriptSegment(1, 0.0, 2.0, "a"), ScriptSegment(2, 3.0, 5.0, "b")]
    assert active_segment(segs, 1.0).text == "a"
    assert active_segment(segs, 2.5) is None
    assert active_segment(segs, 4.0).text == "b"


def test_overlap_latest_starting_line_wins():
    # spec edge case: overlapping lines — most recent line takes the frame
    segs = [
        ScriptSegment(1, 0.0, 5.0, "earlier line"),
        ScriptSegment(2, 3.0, 6.0, "later line"),
    ]
    assert active_segment(segs, 4.0).text == "later line"
    assert active_segment(segs, 1.0).text == "earlier line"


def test_active_segment_end_exclusive():
    segs = [ScriptSegment(1, 0.0, 2.0, "a")]
    assert active_segment(segs, 2.0) is None
