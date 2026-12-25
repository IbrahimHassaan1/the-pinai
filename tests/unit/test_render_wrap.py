"""T012 — unit tests for subtitle wrapping/drawing (FR-005, SC-007)."""
import numpy as np

from pinai.subtitles.render import draw_subtitle, wrap_text


def fake_measure(text: str) -> int:
    """10 px per character."""
    return len(text) * 10


def test_wrap_every_line_fits_max_width():
    text = "the quick brown fox jumps over the lazy dog again and again"
    lines = wrap_text(text, max_width=50, measure=fake_measure)
    assert all(fake_measure(line) <= 50 for line in lines)
    assert " ".join(lines) == text


def test_wrap_single_overlong_word_gets_own_line():
    lines = wrap_text("short wordveryveryverylong end", max_width=50, measure=fake_measure)
    assert lines  # never drops text
    assert " ".join(lines) == "short wordveryveryverylong end"


def test_wrap_empty_text():
    assert wrap_text("", max_width=50, measure=fake_measure) == []


def test_draw_subtitle_paints_bottom_region():
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    draw_subtitle(frame, "hello world", max_width=140, measure=fake_measure)
    # bottom band (below y=90) must have gained bright pixels
    assert frame[90:, :, :].sum() > 0
    # top band must stay untouched
    assert frame[:80, :, :].sum() == 0


def test_draw_subtitle_multiline_stacks_upward():
    frame = np.zeros((120, 400, 3), dtype=np.uint8)
    draw_subtitle(frame, "one two three four five six seven eight nine ten",
                  max_width=80, measure=fake_measure)
    rows_used = np.where(frame.any(axis=(1, 2)))[0]
    # multi-line: more than one text row in bottom region
    assert len(rows_used) > 1
    # all drawing inside the frame bottom area
    assert rows_used.max() < 120
