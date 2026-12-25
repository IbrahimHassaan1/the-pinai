# Tasks: PinAi Media Organizer & Auto-Subtitling Pipeline

**Input**: Design documents from `specs/001-auto-subtitle-pipeline/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: INCLUDED — Constitution Principle IV makes test-first NON-NEGOTIABLE for deterministic logic; test tasks MUST be written first and observed failing before their implementation tasks.

**Organization**: Tasks grouped by user story; each story independently implementable and testable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: parallelizable (different files, no dependency)
- **[Story]**: US1…US4 traceability

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Package skeleton per plan.md

- [X] T001 Create package skeleton `src/pinai/` with subpackages `organize/ media/ transcribe/ subtitles/ enhance/` and empty `__init__.py` files, per plan.md §Source Code
- [X] T002 Create `pyproject.toml` (project `the-pinai`, entry point `pinai = pinai.cli:main`, deps: opencv-python, numpy, torch, openai-whisper; optional dev: pytest) and pinned `requirements.txt` (Constitution V) at repo root
- [X] T003 [P] Create `tests/` layout: `tests/unit/`, `tests/integration/`, `tests/conftest.py` with tmp-path fixtures

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Cross-story infrastructure — logging/config, media I/O, fixture generation

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 Implement `src/pinai/config.py`: RunConfig dataclass (paths, seed default 42, device auto|cpu|cuda, chunk_frames 256, whisper model size, noise std), device resolution with logged CPU fallback (research R8, FR-010)
- [X] T005 Implement `src/pinai/log.py`: stage-boundary logger with `[stage] title: outcome (elapsed)` line format + `stage_timer` context manager recording timings into RunReport structures (FR-011, Constitution V)
- [X] T006 Implement `src/pinai/media/frames.py`: `probe_video(path) -> (w,h,fps,total_frames,has_audio)`, `iter_chunks(path, size)` generator yielding RGB uint8 `(start_idx, ndarray)` windows without full-file load, `FrameWriter` wrapper for burn-in output (research R1/R4; contract rows in contracts/cli.md)
- [X] T007 Implement `src/pinai/media/audio.py`: ffmpeg subprocess wrappers — `extract_audio16k(video) -> wav` (returns None when no audio stream, FR-012) and `mux_audio(video_noaudio, wav_or_source, out)` (research R1)
- [X] T008 Implement `src/pinai/devfixture.py` (`python -m pinai.devfixture --out DIR`): generates messy-named demo downloads incl. talking clip with tone-synced audio, silent clip, corrupt file, multi-season folder tree (quickstart §Demo fixture)
- [X] T009 Verify foundation: run devfixture generation + probe/round-chunk smoke check via `python -c` in repo root; all fixture files created, iter_chunks memory bounded

**Checkpoint**: Foundation ready — user stories can begin (parallel or P1→P4)

---

## Phase 3: User Story 1 - Auto-Subtitled Video From a Single Title (Priority: P1) 🎯 MVP

**Goal**: One command on one video → watchable subtitled video (original resolution + audio) + `.srt` sidecar; sidecar re-render mode.

**Independent Test**: quickstart.md §2–§4 scenarios on the fixture clip.

### Tests for User Story 1 (write FIRST, confirm FAILING) ⚠️

- [X] T010 [P] [US1] Unit tests `tests/unit/test_srt.py`: timestamp formatting, write→parse round-trip identity incl. non-ASCII (ملاحظة/日本語), tolerant parse of hand-edited file, invalid segment drop rule (data-model E2/E3 rules)
- [X] T011 [P] [US1] Unit tests `tests/unit/test_mapping.py`: `map_segment` clamping at 0/total bounds, start ≤ end, overlap rule "latest-starting line wins" (data-model E2 derived rules; spec edge cases)
- [X] T012 [P] [US1] Unit tests `tests/unit/test_render_wrap.py`: every wrapped line ≤ max_width_px, multi-line stacking order/anchor from bottom (FR-005, SC-007)
- [X] T013 [P] [US1] Integration test `tests/integration/test_subtitle_single.py`: devfixture talking clip → asserts sidecar exists with ≥1 segment, output video probed resolution == source, audio stream present (muxed), source file hash unchanged; and silent-clip case exits 0 with "no dialogue found" (US1 scenarios 1, 4; SC-002/003)

### Implementation for User Story 1

- [X] T014 [US1] Implement `src/pinai/subtitles/model.py`: ScriptSegment + SubtitleDocument dataclasses, `map_segment(seg, fps, total)`, `active_segment_at(t, segments)` with overlap rule — makes T011 pass
- [X] T015 [US1] Implement `src/pinai/subtitles/srt.py`: `format_time/parse_time/write_doc/parse` — makes T010 pass (research R2)
- [X] T016 [US1] Implement `src/pinai/subtitles/render.py`: `wrap_text` (measure-based), `draw_subtitles(frame_rgb, segment, font params)` with black backing box, bottom-anchored stacking, margins — makes T012 pass (FR-005, prototype styling preserved)
- [X] T017 [US1] Implement `src/pinai/transcribe/asr.py`: `transcribe(wav, model_size, seed) -> SubtitleDocument` via Whisper with per-file auto language detection; raises NoAudioError path handled upstream (research R3, FR-003 clarification)
- [X] T018 [US1] Implement `src/pinai/pipeline.py` (single-title function `subtitle_title(cfg, video, srt_override=None)`): chunked read → active-segment draw → write → `mux_audio`; fps-override and undetectable-fps error guidance (spec edge case); writes RenderedOutput manifest (data-model E4)
- [X] T019 [US1] Implement `src/pinai/cli.py`: argparse root + `subtitle` subcommand per contracts/cli.md (incl. `--srt` mode skipping ASR entirely — FR-013, US1 scenario 5); run `main()` wired to pyproject entry point
- [X] T020 [US1] Run `pytest tests/unit/test_srt.py tests/unit/test_mapping.py tests/unit/test_render_wrap.py tests/integration/test_subtitle_single.py` — ALL GREEN; manual quickstart §2/§3/§4 check

**Checkpoint**: US1 fully functional and independently testable (MVP)

---

## Phase 4: User Story 2 - Clean Library From a Messy Downloads Folder (Priority: P2)

**Goal**: Regex-driven classify/clean/copy into Movies/TV Shows shelves; unclassified reporting; originals untouched.

**Independent Test**: quickstart.md §1 on fixture downloads tree.

### Tests for User Story 2 (write FIRST, confirm FAILING) ⚠️

- [X] T021 [P] [US2] Unit tests `tests/unit/test_naming.py`: 20-item SC-005 classification fixture table (season/episode markers, year tokens incl. dotted/dashed, typo "Arcarne.S02", tag blacklist stripping, bracket-group removal, illegal filename chars, no-match → unclassified)
- [X] T022 [P] [US2] Integration test `tests/integration/test_organize.py`: fixture tree → shelf layout assertions, internal season folders preserved, source hashes unchanged, unclassified item reported (US2 scenarios 1–4)

### Implementation for User Story 2

- [X] T023 [US2] Implement `src/pinai/organize/naming.py`: `classify(raw_name) -> (kind, clean_title, year, season)`, `slugify` for filesystem-safe names, misspelling map extendable via config — makes T021 pass (research R6, FR-006)
- [X] T024 [US2] Implement `src/pinai/organize/organizer.py`: `organize(source_dir, library_dir, cfg)` — copy-tree semantics (no moves/deletes), per-item MediaItem state transitions + decision log lines, unclassified bucket — makes T022 pass (FR-007, Constitution III)
- [X] T025 [US2] Add `organize` subcommand to `src/pinai/cli.py` per contract (exit codes, `--json` decision list)
- [X] T026 [US2] Run organizer unit + integration tests — ALL GREEN; quickstart §1 check

**Checkpoint**: US1 and US2 both independently functional

---

## Phase 5: User Story 3 - Whole-Library Batch Run (Priority: P3)

**Goal**: One command: organize → subtitle every title; failure isolation; skip-completed; run report.

**Independent Test**: quickstart.md §5 (batch twice; corrupt-clip handling).

### Tests for User Story 3 (write FIRST, confirm FAILING) ⚠️

- [X] T027 [P] [US3] Integration test `tests/integration/test_batch.py`: 3-title fixture (1 corrupt, 1 silent) → report statuses `{done, failed(reason set), unclassified/skipped}`, process exit 0 despite failures, second run marks completed titles `skipped`, `--force` re-runs (US3 scenarios 1–3; SC-004)

### Implementation for User Story 3

- [X] T028 [US3] Implement batch orchestration in `src/pinai/pipeline.py`: `run_batch(cfg)` chaining organizer → per-title `subtitle_title` inside try/except; manifest-based skip logic; disk-space precheck stop (edge case) — makes T027 pass (FR-008 clarification: organize-first)
- [X] T029 [US3] Implement RunReport entity + `run-report.json` serialization (data-model E5: statuses, reasons, stage timings, seed, device) with logging integration (FR-011)
- [X] T030 [US3] Add `batch` subcommand to `src/pinai/cli.py` per contract (`--library-dir`, subtitle option pass-through, `--force`)
- [X] T031 [US3] Run `pytest tests/integration/test_batch.py` — GREEN; quickstart §5 double-run check

**Checkpoint**: US1–US3 independently functional

---

## Phase 6: User Story 4 - Smoother-Looking Picture via Trained Enhancement (Priority: P4)

**Goal**: Self-supervised denoiser training with checkpoint + PSNR gate; enhancement fused into renders.

**Independent Test**: quickstart.md §6 on CPU.

### Tests for User Story 4 (write FIRST, confirm FAILING) ⚠️

- [X] T032 [P] [US4] Unit tests `tests/unit/test_enhance_model.py`: FullFrameCNN output shape == input shape for multiple H/W, values clamped [0,1], checkpoint save/load equality, PSNR util correctness on synthetic images
- [X] T033 [P] [US4] Integration test `tests/integration/test_train_gate.py`: train on tiny fixture → loss decreases across epochs, checkpoint written with train_meta, PSNR gain recorded; `--enhance` refuses checkpoint with `psnr_gate_passed: false` (US4 scenarios 1–2, exit-code contract)

### Implementation for User Story 4

- [X] T034 [US4] Implement `src/pinai/enhance/model.py`: FullFrameCNN (5 conv layers padding='same', constructor channel args) + `psnr()` util (research R5)
- [X] T035 [US4] Implement `src/pinai/enhance/train.py`: seeded Gaussian-noise self-supervised loop (MSE, Adam, epochs/batch config), validation PSNR measurement, checkpoint format incl. `train_meta` + gate flag (US4-1, Constitution V seeding) — makes T033 pass
- [X] T036 [US4] Implement `src/pinai/enhance/inference.py`: `load_model(checkpoint, cfg)` refusing ungated checkpoints; `enhance_chunk(chunk, model)` shape/range contract on device from config (FR-009/010)
- [X] T037 [US4] Wire `--enhance` into `subtitle_title` streaming path in `src/pinai/pipeline.py` (fused per-chunk before drawing subtitles) and add `train` subcommand to `src/pinai/cli.py` per contract (exit 4 semantics)
- [X] T038 [US4] Run `pytest tests/unit/test_enhance_model.py tests/integration/test_train_gate.py` — GREEN; quickstart §6 check incl. CPU-fallback log line

**Checkpoint**: All four stories independently delivered

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T039 [P] Full `pytest -q` suite green + end-to-end quickstart.md §1–§6 walkthrough on fresh fixture; fix fallout
- [ ] T040 [P] Write `README.md`: install, CLI usage for all four commands, Colab notes, constitution-compliance pointers (artifact: docs)
- [ ] T041 Code cleanup pass: remove prototype leftovers, confirm no module reads notebook-style globals, docstrings on public functions (Constitution II audit)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (T001–T003)**: none
- **Foundational (T004–T009)**: Setup; BLOCKS everything
- **US1 (T010–T020)**: Foundational. MVP target.
- **US2 (T021–T026)**: Foundational; independent of US1 (only shares `pipeline`/`cli` files — sequence cli edits if parallelizing)
- **US3 (T027–T031)**: Foundational + calls US1 subtitle function and US2 organizer (integration point; run after US1 & US2 for real data, but tests can be stubbed earlier)
- **US4 (T032–T038)**: Foundational; optional to US1/US2/US3 except T037 wiring touches pipeline/cli
- **Polish (T039–T041)**: all delivered stories

### Within Each User Story

Test-first order enforced: tests (FAIL) → model → services → CLI → green run. [P] marks different-file, no-dependency tasks.

### Order actually used by implement phase

T001→…→T041 sequential-within-phase, phases in priority order P1→P4 (single-agent execution).

## Implementation Strategy

1. Setup + Foundational → checkpoint T009 smoke verification.
2. US1 → STOP and validate quickstart §2–§4 (this is the MVP).
3. US2 → validate §1. 4. US3 → validate §5. 5. US4 → validate §6.
6. Polish: full quickstart + README.

## Notes

- Every test task MUST show a failing run before its implementation task completes (Constitution IV).
- Commit after each checkpoint: `feat(001): US<n> — <summary>`.
- No task may modify files under `specs/` or the constitution (scope guard).
