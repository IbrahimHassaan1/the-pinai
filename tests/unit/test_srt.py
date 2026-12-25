"""T010 — unit tests for SRT formatting/round-trip (data-model E2/E3)."""
import pytest

from pinai.subtitles.model import ScriptSegment
from pinai.subtitles import srt


def test_format_time_whole_and_millis():
    assert srt.format_time(0) == "00:00:00,000"
    assert srt.format_time(3661.5) == "01:01:01,500"
    assert srt.format_time(59.1234) == "00:00:59,123"


def test_parse_time_inverse():
    assert srt.parse_time("01:01:01,500") == pytest.approx(3661.5)
    assert srt.parse_time("00:00:59,123") == pytest.approx(59.123)


def test_round_trip_identity_including_non_ascii():
    segments = [
        ScriptSegment(1, 0.0, 1.2, "Hello there"),
        ScriptSegment(2, 1.5, 3.25, "これは日本語の台詞です"),
        ScriptSegment(3, 4.0, 6.5, "ملاحظة بالعربية"),
        ScriptSegment(4, 7.0, 9.0, "Accents: éàü ñ"),
    ]
    text = srt.write_doc(segments)
    parsed = srt.parse(text)
    assert len(parsed) == len(segments)
    for orig, got in zip(segments, parsed):
        assert got.text == orig.text
        assert got.start == pytest.approx(orig.start)
        assert got.end == pytest.approx(orig.end)
        assert got.index == orig.index


def test_write_doc_standard_structure():
    text = srt.write_doc([ScriptSegment(1, 1.0, 2.0, "Line one")])
    block = text.strip().splitlines()
    assert block[0] == "1"
    assert block[1] == "00:00:01,000 --> 00:00:02,000"
    assert block[2] == "Line one"


def test_parse_tolerant_of_hand_edits():
    hand = (
        "1\r\n00:00:00,500 --> 00:00:01,000\r\nFirst line\r\n\r\n\r\n"
        "2\n00:00:02,000 --> 00:00:03,000\nSecond line\n\n"
        "garbage block without arrow\n"
    )
    parsed = srt.parse(hand)
    assert [p.text for p in parsed] == ["First line", "Second line"]


def test_parse_drops_invalid_segments():
    bad = (
        "1\n00:00:05,000 --> 00:00:01,000\nbackwards time\n\n"
        "2\n00:00:01,000 --> 00:00:02,000\nok line\n\n"
        "3\nnot,a timestamp --> also bad\nbad times\n\n"
    )
    parsed = srt.parse(bad)
    assert [p.text for p in parsed] == ["ok line"]
    assert parsed[0].index == 1  # re-numbered after drop


def test_parse_empty_lines_text_dropped():
    src = "1\n00:00:00,000 --> 00:00:01,000\n\n"
    assert srt.parse(src) == []
