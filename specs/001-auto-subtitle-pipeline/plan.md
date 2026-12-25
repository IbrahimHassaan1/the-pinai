# Implementation Plan: PinAi Media Organizer & Auto-Subtitling Pipeline

**Branch**: `001-auto-subtitle-pipeline` | **Date**: 2026-11-02 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-auto-subtitle-pipeline/spec.md`

## Summary

Convert the validated notebook prototype into a modular, test-first Python package with a CLI that (1) organizes release-named media into `Movies/` + `TV Shows/` shelves via regex heuristics, and (2) produces watchable subtitled titles: chunked-streaming frame decode → Whisper transcription (auto language detection, or a user-supplied sidecar) → timestamp→frame mapping → burned-in subtitle render that preserves source resolution **and audio** (ffmpeg mux) → optional trained `FullFrameCNN` denoise pass (self-supervised, PSNR-validated). Batch mode chains organize → subtitle with per-title failure isolation and a run report.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: OpenCV (`opencv-python`), NumPy, PyTorch, OpenAI Whisper (`openai-whisper`), ffmpeg (system binary, invoked via `subprocess` for audio extract/mux), `pytest` (dev). Stdlib `argparse` for the CLI; SRT read/write is hand-implemented (no subtitle library).

**Storage**: Filesystem artifacts only — organized library, `.srt` sidecars, `.npy` frame-cache (temporary, per-chunk), rendered `.mp4`/`.avi` outputs, `model.pt` checkpoint, `run-report.json` manifest. No database.

**Testing**: pytest — unit (deterministic logic: naming, SRT, wrapping, time mapping) written test-first per Constitution IV; integration on a generated demo fixture clip; ML validated by PSNR metric thresholds.

**Target Platform**: Local Windows (CLI) and Google Colab (same package, notebook-callable). CPU-only fallback mandatory (Constitution / FR-010).

**Project Type**: Single installable Python package + CLI (`pip install -e .`, entry point `pinai`).

**Performance Goals**: Streamed processing of 1080p titles without holding full-decode frames in RAM (chunk window default 256 frames); subtitle sync within ±1.0 s (SC-001); enhancement improves PSNR ≥ 2 dB on the noisy demo fixture (SC-006).

**Constraints**: Never mutate inputs (Constitution III); deterministic behavior under `--seed` (Constitution V); per-title sequential batch (personal-library scale); rendered output keeps source resolution (FR-014).

**Scale/Scope**: Personal library — tens of titles, hundreds of files; one feature spec, ~10 modules, CLI with 4 commands.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Gate status | Plan compliance |
|---|---|---|
| I. Spec-Driven Workflow | ✅ PASS | This plan derives from the validated spec; tasks will follow. |
| II. Pipeline Modularity | ✅ PASS | One module per stage with explicit contracts (see `contracts/`); no notebook globals; `pipeline.py` composes stages only. |
| III. Data Non-Destructiveness | ✅ PASS | Organize = copy; renders write new files; inputs opened read-only. No destructive flags in v1. |
| IV. Test-First | ✅ PASS (design), enforced in tasks | Deterministic units (naming, SRT, wrap, mapping) get failing tests authored before implementation; ML uses PSNR/metric gates. |
| V. Reproducibility & Observability | ✅ PASS | Stage-boundary logging, per-item decisions, timings, `--seed`, pinned `requirements.txt`, JSON run reports. |

**Post-design re-check (after Phase 1 artifacts)**: still passing — no principle violations; no Complexity Tracking entries needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-auto-subtitle-pipeline/
├── plan.md              # This file
├── research.md          # Phase 0 output — decisions & alternatives
├── data-model.md        # Phase 1 output — entities, fields, transitions
├── quickstart.md        # Phase 1 output — validation/run guide
├── contracts/
│   └── cli.md           # Phase 1 output — CLI command/surface contract
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
src/pinai/
├── __init__.py
├── cli.py                 # argparse entry point (pinai organize|subtitle|batch|train)
├── config.py              # run settings, paths, seed, device selection
├── log.py                 # stage-boundary logging + timing helpers
├── organize/
│   ├── naming.py          # pure: classify/clean release names (regex heuristics)
│   └── organizer.py       # copy into shelves, preserve tree, unclassified report
├── media/
│   ├── frames.py          # OpenCV streaming chunked frame reader/writer
│   └── audio.py           # ffmpeg extract-to-16k-mono; final audio mux
├── transcribe/
│   └── asr.py             # Whisper wrapper, per-title language auto-detection
├── subtitles/
│   ├── model.py           # ScriptSegment, timestamp→frame-index mapping
│   ├── srt.py             # SRT read/write (UTF-8, numbered, HH:MM:SS,mmm)
│   └── render.py          # text wrapping + burned-in drawing (backing box)
├── enhance/
│   ├── model.py           # FullFrameCNN (dimension-preserving 5-layer)
│   ├── train.py           # self-supervised denoise training + checkpoint save
│   └── inference.py       # batched/chunked enhancement of frame streams
└── pipeline.py            # per-title & batch orchestration, RunReport, skip logic

tests/
├── unit/                  # naming, srt round-trip, wrap_text, time mapping, config
├── integration/           # fixture generation + end-to-end single/batch runs
└── conftest.py            # shared fixtures (generated noisy clip w/ synced audio)
```

**Structure Decision**: Single Python package (`src/pinai/`) with one module directory per pipeline stage — this directly satisfies Constitution II (each stage independently importable/testable) and keeps the CLI a thin layer over `pipeline.py`. No web/mobile split exists for this project type.

## Complexity Tracking

> No constitution violations — section intentionally empty.
