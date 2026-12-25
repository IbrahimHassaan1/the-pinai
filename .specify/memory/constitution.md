<!--
Sync Impact Report
==================
Version change: template-uninitialized → v1.0.0 (initial ratification)
Added sections: All (Core Principles I–V, Additional Constraints & Tech Stack,
  Development Workflow & Quality Gates, Governance)
Modified principles: N/A (first ratification)
Removed sections: Template placeholder comments replaced throughout
Follow-up TODOs: None — all placeholders resolved
-->
# The PinAi Constitution

## Core Principles

### I. Spec-Driven Workflow (NON-NEGOTIABLE)
Every feature MUST originate from a written specification in `specs/<feature>/`
before implementation begins. Code written without an accompanying spec, plan,
and task list is considered invalid and MUST be reworked through the
spec-kit sequence (specify → plan → tasks → implement).
Rationale: the notebook prototype proved that ad-hoc iteration produces
untrained models and preview-only outputs; written specs close that gap by
making required behavior explicit and verifiable before code exists.

### II. Pipeline Modularity
Each processing stage (media organization, frame extraction, transcription,
timestamp mapping, subtitle rendering, CNN enhancement) MUST be a standalone,
independently importable and testable module with explicit input/output
contracts (file paths, `.npy` arrays, transcript dicts). No module may depend
on notebook cell execution order or hidden global state.
Rationale: stages were demoed as coupled notebook cells; contracts allow
re-running, replacing, or upgrading any single stage (e.g., Whisper model
size) without touching the others.

### III. Data Non-Destructiveness
Original media files MUST never be modified, moved out of place, or deleted
by pipeline code. All derived artifacts (organized copies, `.npy` frame
arrays, `.wav` audio, `.srt` subtitles, rendered videos) MUST be written to
a dedicated output directory that mirrors the source tree. Destructive
operations exist only behind an explicit, opt-in flag.
Rationale: the library holds irreplaceable rips (complete series, BluRay
movies); an accidental overwrite is unrecoverable.

### IV. Test-First for Deterministic Logic
Units with deterministic behavior — name classification/cleaning, timestamp
↔ frame-index conversion, SRT formatting, text wrapping — MUST have failing
tests written and approved before implementation (Red-Green-Refactor).
Heuristic ML components (CNN denoising, transcription quality) are validated
with measurable metrics (PSNR/SSIM, edit distance) instead of golden-output
unit tests.
Rationale: mapping and formatting bugs silently desynchronize subtitles;
they are cheap to catch with unit tests and expensive to catch in renders.

### V. Reproducibility & Observability
Every pipeline run MUST log stage boundaries, per-item decisions (e.g.,
"Arcarne.S02 → TV Shows/Arcane S02"), artifact paths, and timing. Random
operations (noise generation, DataLoader shuffling) MUST accept a seed and
default deterministically. Dependencies MUST be pinned in `requirements.txt`.
Rationale: renders take minutes per title; without logs and seeds, failures
cannot be located or reproduced.

## Additional Constraints & Technology Stack
- Language: Python 3.11+. Core libraries: OpenCV (video I/O, drawing),
  PyTorch (FullFrameCNN), OpenAI Whisper (transcription), NumPy (frame
  arrays). moviepy may be replaced by ffmpeg invocations if audio muxing is
  required.
- Target environments: local Windows and Google Colab. Code MUST NOT assume
  a GPU is present; it MUST detect and fall back to CPU with a logged warning.
- Long videos MUST be processed in a streaming/batched fashion (batched
  DataLoader or chunked frame reads); loading a full feature at native
  resolution into RAM is NOT acceptable as the default path.
- Subtitle rendering MUST preserve readability constraints from the
  prototype: wrapped lines within frame width minus margins, centered, black
  background box, bottom-anchored multi-line stacking.

## Development Workflow & Quality Gates
- Changes are reviewed against this constitution: reviewers MUST verify
  modularity, non-destructiveness, and logging compliance before merge.
- Every task in `tasks.md` is executed in listed dependency order; a task
  touching a stage's contract requires updating that stage's spec first.
- Quality gates before merge: all deterministic-logic tests pass; the
  end-to-end pipeline completes on the standard demo fixture; PSNR of the
  denoiser meets the threshold recorded in the feature plan.
- Prototypes promoted from notebooks MUST be rewritten into modules —
  notebook code MUST NOT be pasted verbatim into the package.

## Governance
This constitution supersedes all ad-hoc development practices for The PinAi.
Amendments MUST: (1) be proposed as a diff to this file with a Sync Impact
Report, (2) follow semantic versioning — MAJOR for removed/redefined
principles, MINOR for added principles or materially expanded guidance,
PATCH for clarifications, (3) record the amendment date and rationale in the
version line, and (4) update affected templates under `.specify/templates/`
in the same change. Compliance is reviewed at every stage boundary of the
spec-kit workflow; unjustified complexity or skipped gates are blocking
issues. When principles conflict, earlier-numbered principles take
precedence.

**Version**: 1.0.0 | **Ratified**: 2026-11-02 | **Last Amended**: 2026-11-02
