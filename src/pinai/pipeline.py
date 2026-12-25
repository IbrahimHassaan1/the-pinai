"""Pipeline orchestration: single title and batch runs (E4/E5, FR-002/008/011).

Composes stage modules only (Constitution II); inputs are read-only and all
artifacts land in the output directory (Constitution III).
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

_VIDEO_EXT = {".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".flv", ".wmv", ".ts"}

from pinai.config import RunConfig
from pinai.log import get_logger, stage_timer
from pinai.media import audio, frames
from pinai.subtitles import render, srt
from pinai.subtitles.model import ScriptSegment, active_segment

_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize(stem: str) -> str:
    """Filesystem-safe artifact name for any platform (incl. illegal chars)."""
    cleaned = _ILLEGAL.sub(" ", stem).strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "untitled"


def _load_enhancer(checkpoint_path, cfg):
    from pinai.enhance.inference import load_model  # lazy: torch heavy import

    return load_model(Path(checkpoint_path), cfg)


def subtitle_title(cfg: RunConfig, video: Path | str, out_dir: Path | str,
                   srt_path: Path | str | None = None,
                   asr=None, enhance_ckpt: Path | str | None = None,
                   fps: float | None = None, force: bool = False) -> dict:
    """End-to-end subtitling of ONE video file (US1, FR-002/012/013/014).

    `asr` is an injectable transcribe(wav, cfg) -> segments callable
    (defaults to the Whisper wrapper) so rendering can be tested without
    model downloads.
    """
    log = get_logger()
    video, out_dir = Path(video), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = sanitize(video.stem)
    final = out_dir / f"{stem}_subtitled.mp4"
    sidecar = out_dir / f"{stem}.srt"
    manifest = out_dir / f"{stem}.manifest.json"

    timings: dict[str, float] = {}

    # Skip logic (US3 scenario 3): complete previous output unless --force
    if manifest.exists() and final.exists() and not force:
        log.info(f"[skip] {stem}: outputs already exist (use --force to redo)")
        return {"status": "skipped", "title_id": stem, "video_path": final,
                "srt_path": sidecar, "manifest_path": manifest}

    with stage_timer(timings, "probe", stem):
        info = frames.probe_video(video, fps_override=fps)

    # --- obtain segments ----------------------------------------------------
    if srt_path is not None:
        source_mode = "user_sidecar"
        with stage_timer(timings, "srt-read", stem) as h:
            segments = srt.read_file(srt_path)
            h.outcome = f"{len(segments)} segments (no ASR — FR-013)"
        status = "done"
    elif not info.has_audio:
        # FR-012 / US1 scenario 4: no dialogue found; still render unmodified-look copy
        source_mode = "no_audio"
        segments = []
        status = "no_dialogue"
        log.warning(f"[asr] {stem}: no dialogue found (video has no audio track)")
    else:
        source_mode = "asr"
        asr_fn = asr
        if asr_fn is None:
            from pinai.transcribe.asr import transcribe as asr_fn  # lazy
        with stage_timer(timings, "audio", stem):
            wav = audio.extract_audio16k(video, out_dir / f"{stem}_audio.wav")
        with stage_timer(timings, "asr", stem) as h:
            segments = asr_fn(wav, cfg)
            h.outcome = f"{len(segments)} segments"
        status = "done"

    segments = [ScriptSegment(i + 1, s.start, s.end, s.text)
                for i, s in enumerate(segments)]

    # --- sidecar (written for both modes; normalized copy) -------------------
    srt_out = None
    if segments:
        srt.write_file(sidecar, segments)
        srt_out = sidecar

    # --- burn-in render (streamed chunks; Constitution: no full-feature RAM) --
    enhancer = _load_enhancer(enhance_ckpt, cfg) if enhance_ckpt else None
    interim = out_dir / f"{stem}_interim.avi"
    with stage_timer(timings, "render", stem) as h:
        writer = frames.TempFrameWriter(interim, info.width, info.height, info.fps)
        drawn = 0
        for start_idx, chunk in frames.iter_chunks(video, cfg.chunk_frames):
            if enhancer is not None:
                from pinai.enhance.inference import enhance_chunk
                chunk = enhance_chunk(chunk, enhancer, cfg)
            for offset in range(len(chunk)):
                t = (start_idx + offset) / info.fps
                seg = active_segment(segments, t)
                if seg is not None:
                    render.draw_subtitle(chunk[offset], seg.text,
                                         max_width=info.width - 18)
                    drawn += 1
            writer.write_chunk(chunk)
        writer.release()
        h.outcome = f"{drawn} subtitled frames"

    # --- final encode + original audio mux (FR-002 clarification) ------------
    with stage_timer(timings, "mux", stem) as h:
        if info.has_audio:
            audio.mux_audio(interim, video, final, crf=cfg.crf)
            h.outcome = "audio muxed"
        else:
            audio.encode_video_only(interim, final, crf=cfg.crf)
            h.outcome = "silent source (no audio)"
    interim.unlink(missing_ok=True)

    # --- manifest (E4) --------------------------------------------------------
    result = {
        "status": status,
        "title_id": stem,
        "video_path": final,
        "srt_path": srt_out,
        "manifest_path": manifest,
        "width": info.width,
        "height": info.height,
        "fps": info.fps,
        "audio_included": info.has_audio,
        "enhanced": enhancer is not None,
        "segment_count": len(segments),
        "source_mode": source_mode,
        "stage_timings_s": timings,
    }
    manifest.write_text(
        json.dumps({k: (str(v) if isinstance(v, Path) else v) for k, v in result.items()},
                   indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return result


def _disk_precheck(paths: list[Path], dest_root: Path) -> None:
    """Stop (raise) if free space on dest volume is clearly insufficient.

    Conservative: requires 2x total source size headroom (encoded output +
    interim). Small fixtures always pass; a full disk raises OSError → exit 2.
    """
    needed = sum(p.stat().st_size for p in paths if p.is_file())
    free = shutil.disk_usage(dest_root).free
    if free < needed * 2:
        raise OSError(f"insufficient disk space: need ~{needed * 2} bytes, {free} free")


def run_batch(cfg: RunConfig, downloads_dir: Path | str, out_dir: Path | str,
              library_dir: Path | str | None = None, asr=None,
              enhance_ckpt: Path | str | None = None, fps: float | None = None,
              force: bool = False) -> dict:
    """Whole-library run (US3, FR-008): stage 1 organize, stage 2 subtitle.

    Per-title failure is isolated and recorded; the loop always completes and
    returns a RunReport dict (statuses ∈ {done, failed, skipped, unclassified}).
    Raises only for setup errors (missing downloads, disk precheck) → CLI exit 2.
    """
    from pinai.organize.organizer import organize

    log = get_logger()
    downloads, out_dir = Path(downloads_dir), Path(out_dir)
    library = Path(library_dir) if library_dir else out_dir / "library"
    out_dir.mkdir(parents=True, exist_ok=True)
    timings: dict[str, float] = {}

    # --- stage 1: organize (organize() logs its own stage boundary) ---------
    org_report = organize(downloads, library, cfg=cfg, timings=timings)
    unclassified = [d for d in org_report.decisions if d.get("unclassified")]

    # --- collect classified titles from the shelves (exclude Unclassified) ---
    titles = [p for shelf in (library / "Movies", library / "TV Shows")
              if shelf.is_dir() for p in shelf.rglob("*")
              if p.is_file() and p.suffix.lower() in _VIDEO_EXT]
    _disk_precheck(titles, out_dir)

    # rendered outputs live in a separate tree so *_subtitled.mp4 artifacts are
    # never re-discovered as new source titles on a subsequent scan.
    render_root = out_dir / "subtitled"
    results: list[dict] = []
    for video in sorted(titles):
        title_id = sanitize(video.stem)
        dest_dir = render_root / video.relative_to(library).parent
        try:
            res = subtitle_title(cfg, video, dest_dir, asr=asr,
                                 enhance_ckpt=enhance_ckpt, fps=fps, force=force)
            status = "skipped" if res["status"] == "skipped" else "done"
            results.append({"title": title_id, "status": status,
                            "source": res.get("source_mode"),
                            "timings": res.get("stage_timings_s", {})})
        except Exception as exc:  # failure isolation (SC-004)
            log.error(f"[batch] {title_id}: failed — {exc}")
            results.append({"title": title_id, "status": "failed", "reason": str(exc)})

    counts = {
        "done": sum(1 for r in results if r["status"] == "done"),
        "failed": sum(1 for r in results if r["status"] == "failed"),
        "skipped": sum(1 for r in results if r["status"] == "skipped"),
        "unclassified": len(unclassified),
    }
    report = {
        "seed": cfg.seed,
        "device": str(cfg.resolve_device().type),
        "timings": timings,
        "counts": counts,
        "results": results,
        "organize_decisions": org_report.decisions,
    }
    (out_dir / "run-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"[batch] done: {counts}")
    return report
