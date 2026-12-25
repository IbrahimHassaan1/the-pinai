"""Whisper transcription wrapper (research R3, FR-003).

Language is auto-detected per title (Whisper native behavior). Imported
lazily so deterministic tests never load the model (analyze finding C1).
"""
from __future__ import annotations

from pathlib import Path

from pinai.subtitles.model import ScriptSegment


def transcribe(wav_path: Path | str, cfg) -> list[ScriptSegment]:
    """Transcribe a 16 kHz WAV into timestamped segments, in the detected language."""
    import whisper  # lazy heavy import

    from pinai.log import get_logger

    log = get_logger()
    model = whisper.load_model(cfg.whisper_model)
    result = model.transcribe(str(wav_path))
    detected = result.get("language", "unknown")
    log.info(f"[asr] detected language: {detected}")
    segments = []
    for seg in result.get("segments", []):
        text = seg.get("text", "").strip()
        if not text:
            continue
        segments.append(ScriptSegment(len(segments) + 1, float(seg["start"]),
                                      float(seg["end"]), text))
    return segments
