# Phase 0 Research: PinAi Auto-Subtitling Pipeline

**Feature**: 001-auto-subtitle-pipeline | **Date**: 2026-11-02 | **Plan**: [plan.md](./plan.md)

All Technical Context unknowns from the spec/plan were resolved below; no
NEEDS CLARIFICATION items remain.

## R1 — Video I/O & burn-in rendering engine

- **Decision**: OpenCV (`cv2.VideoCapture` chunked reads + `cv2.VideoWriter` MJPG/yield temp render) for decode/draw/encode; **ffmpeg subprocess** for (a) audio extraction to 16 kHz mono WAV for ASR and (b) final mux of original audio into the rendered video.
- **Rationale**: The prototype proved OpenCV frame-level drawing works; the clarifications require keeping source resolution *and* original audio — OpenCV writers are video-only, so ffmpeg muxing is unavoidable. Streaming chunks satisfy the constitution's no-full-feature-in-RAM rule.
- **Alternatives considered**: moviepy end-to-end (rejected: buffers whole clips, slow, opaque memory); pure-ffmpeg drawtext subtitle filter (rejected: no per-line time-window control matching our mapping model, weaker wrapping); PyAV (viable but adds a heavier dependency than the ffmpeg binary already needed for muxing).

## R2 — Subtitle file format handling (SRT read/write)

- **Decision**: Hand-implemented `subtitles/srt.py`: writer (numbered entries, `HH:MM:SS,mmm --> HH:MM:SS,mmm`, UTF-8) and a tolerant parser for user-supplied sidecars (FR-013). Fully unit-tested (Constitution IV).
- **Rationale**: SRT is simple, deterministic logic — exactly the class of code the constitution demands tests for; avoids pinning an extra library. Round-trip and non-ASCII tests cover the edge case.
- **Alternatives considered**: `pysubs2` (rejected for v1: supports many formats we don't need; hand parser is ~60 LOC and testable); `chardet` heuristics (rejected: UTF-8 is our contract, BOM stripped on read).

## R3 — Speech recognition & language handling

- **Decision**: OpenAI Whisper (`openai-whisper`, `base` model default, model size a CLI option), **auto language detection per title** (Whisper's native detect on the first 30 s, transcribe in detected language). No-audio and silent-track cases short-circuit per FR-012.
- **Rationale**: Clarification Q4 fixed auto-detect; Whisper base meets prototype-quality expectations and runs on CPU (Constitution/FR-010). Same engine the prototype validated.
- **Alternatives considered**: `faster-whisper` (noted as a future speed swap — contract keeps ASR behind one function so swapping is a module-local change); Vosk (rejected: per-language model downloads, no auto-detect).

## R4 — Frame memory strategy

- **Decision**: `media/frames.py` exposes a generator-based reader yielding `(indices, frames_chunk)` windows (default 256 frames, configurable) and a writer that consumes enhanced/subtitled chunks in order. No full-feature arrays except for tiny fixtures/tests.
- **Rationale**: 1080p × 240 k frames ≈ hundreds of GB — the constitution bans the naive path; chunk streaming also lets enhancement and rendering fuse in one pass.
- **Alternatives considered**: prototype's full `.npy` dump (kept only as an optional debug cache flag); per-scene splitting (rejected: complexity without memory win for our chunk fusion design).

## R5 — Enhancement model & training

- **Decision**: Keep the prototype `FullFrameCNN` (5 conv layers, `padding='same'`, 3→3ch). Train self-supervised: Gaussian-noise augmentation (σ configurable, default 0.15) with MSE loss, Adam lr 1e-3, epochs configurable; save/restore `model.pt` checkpoints; validate with PSNR (noisy-vs-clean improvement, gate ≥ 2 dB — SC-006). Seed all randomness (Constitution V).
- **Rationale**: Closes the prototype's core gap (untrained model) with zero labeling cost; checkpoint makes FR-009's "restorable" acceptance testable.
- **Alternatives considered**: U-Net/residual (better but out of scope for v1 — plan notes it post-constitution-compliant); pretrained external denoisers (rejected: licensing/download weight, breaks offline Colab runs).

## R6 — Release-name classification & cleaning

- **Decision**: Pure regex heuristics in `organize/naming.py`: show signals = `S\d{1,2}(E\d{1,2})?`, `\bseason\b`, `\bepisode\b`; movie signal = parenthetical/dot/dash-hyphen year token `19xx|20xx`; tag blacklist strips `720p/1080p/2160p`, `BluRay|WEB-DL|x265?|HEVC|10bit|YTS.AM|ShAaNiG|[Judas]` bracket groups, `dual-audio/eng-subs`; typo repair via a tiny known-misspelling map (`arcarne→arcane`) that users can extend in config. Unmatched items → `Unclassified/` + report entry (FR-007).
- **Rationale**: FR-006 forbids hand-maintained name lists for classification; regex + blacklist generalizes and is deterministically unit-testable (SC-005 fixture).
- **Alternatives considered**: `guessit`/`titler` third-party parsers (rejected for v1: heavy deps, opaque behavior; can be adopted later behind the same pure-function contract); fuzzy title DB matching against an online API (rejected: offline requirement, privacy).

## R7 — Batch orchestration, skip logic, and reporting

- **Decision**: `pipeline.py` writes a per-run `run-report.json` and per-title manifests; titles whose manifest lists complete existing outputs are `skipped` unless `--force` (US3 scenario 3). Each title runs inside try/except recording failure reasons; the batch never aborts mid-title. Stage-boundary timings recorded for every title.
- **Rationale**: Implements FR-008/FR-011 acceptance directly and gives SC-004 its measurable isolation check.
- **Alternatives considered**: a job queue/parallelism (rejected: personal-library scale assumption; sequential keeps audio/CPU behavior predictable).

## R8 — Device selection (GPU/CPU)

- **Decision**: `config.py` resolves `torch.device` via `cuda.is_available()`, logs the chosen device, honors `--device cpu|cuda|auto`.
- **Rationale**: FR-010 requires visible fallback; one function keeps every ML path honest.
