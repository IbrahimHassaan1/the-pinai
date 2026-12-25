"""Hand-rolled SRT writer/tolerant parser (research R2, FR-002/013).

Round-trips our own output exactly (UTF-8, non-ASCII preserved); accepts
hand-edited files by dropping invalid blocks with renumbered indices.
"""
from __future__ import annotations

import re
from pathlib import Path

from pinai.subtitles.model import ScriptSegment

_TIME_RE = re.compile(r"^(\d{2,}):(\d{2}):(\d{2})[,:](\d{3})$")


def format_time(seconds: float) -> str:
    """Seconds → 'HH:MM:SS,mmm' (rounded to milliseconds)."""
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def parse_time(value: str) -> float | None:
    """'HH:MM:SS,mmm' → seconds; None when malformed (tolerant parse)."""
    match = _TIME_RE.match(value.strip())
    if not match:
        return None
    h, m, s, ms = (int(g) for g in match.groups())
    return h * 3600 + m * 60 + s + ms / 1000.0


def write_doc(segments: list[ScriptSegment]) -> str:
    """Serialize segments to standard SRT text."""
    blocks = []
    for n, seg in enumerate(segments, start=1):
        blocks.append(f"{n}\n{format_time(seg.start)} --> {format_time(seg.end)}\n{seg.text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def parse(text: str) -> list[ScriptSegment]:
    """Parse SRT text tolerantly (FR-013 hand-edited sidecars, edge cases).

    Drops blocks without an arrow line, unparseable timestamps, backwards
    windows, or empty text; re-numbers surviving segments from 1.
    """
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    segments: list[ScriptSegment] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if len(lines) < 2:
            continue
        arrow_idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if arrow_idx is None:
            continue
        times = lines[arrow_idx].split("-->")
        if len(times) != 2:
            continue
        start = parse_time(times[0])
        end = parse_time(times[1])
        body = " ".join(ln for ln in lines[arrow_idx + 1:]).strip()
        if start is None or end is None or end <= start or not body:
            continue
        segments.append(ScriptSegment(len(segments) + 1, start, end, body))
    return segments


def read_file(path: Path | str) -> list[ScriptSegment]:
    return parse(Path(path).read_text(encoding="utf-8", errors="replace"))


def write_file(path: Path | str, segments: list[ScriptSegment]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(write_doc(segments), encoding="utf-8")
    return path
