# PinAi — Media Library Organizer & Auto-Subtitling Pipeline

PinAi turns a messy downloads folder into a clean, structured library and
automatically burns **synced, wrapped subtitles** into each title using speech
recognition — then can optionally denoise the picture with a self-supervised
CNN. It is the production evolution of a Google-Colab prototype
(`Copy_of_Untitled18.ipynb`), rebuilt as a test-driven Python package via
[GitHub Spec Kit](https://github.com/github/spec-kit).

```
pinai subtitle talk.mp4 -o out/        # transcribe -> .srt -> burn-in -> mux audio
pinai organize ~/Downloads ~/Library   # regex name-cleaning into Movies / TV Shows
pinai batch ~/Downloads out/           # organize + subtitle the whole library
pinai train clip.mp4 -o denoise.pt     # train the CNN frame-denoiser
```

## Features

- **Auto-subtitle one title** — Whisper transcription (per-title language
  auto-detect), a portable `.srt` sidecar, and burned-in, word-wrapped
  subtitles rendered at **source resolution** with the **original audio muxed
  back** in sync.
- **Sidecar re-render** (`--srt`) — edit the `.srt` and re-burn without any
  re-transcription.
- **Library organizer** — pure regex heuristics classify release names
  (`Arcarne.S02` → `Arcane`, season/year parsing, release-tag stripping,
  typo repair); originals are **only ever copied**, never moved or mutated.
- **Whole-library batch** — organize → subtitle every title with per-title
  failure isolation, skip-if-done, and a machine-readable `run-report.json`.
- **CNN enhancement** (`--enhance`) — a 5-layer full-frame denoiser
  (dimensions preserved) trained self-supervised with Gaussian-noise
  augmentation; checkpoints are gated on a **≥ 2 dB PSNR improvement** and
  refused by renders if the gate did not pass.

## Installation

Requires **Python 3.11+** and **ffmpeg** on `PATH` (audio extraction + mux).
A GPU is optional — everything runs on CPU (a `device: cpu (cuda unavailable)`
line is expected, not an error).

```powershell
cd the-pinai
python -m venv .venv ; .venv\Scripts\activate
pip install -e ".[dev]"          # installs the `pinai` CLI + pytest
```

Dependencies: OpenCV, NumPy, PyTorch, openai-whisper (see `requirements.txt`
for the pinned set — Constitution V, Reproducibility).

## Quickstart

Generate a self-contained demo fixture (no real media needed):

```powershell
python -m pinai.devfixture --out .\fixture
```

Then walk the six validation scenarios in
[`specs/001-auto-subtitle-pipeline/quickstart.md`](specs/001-auto-subtitle-pipeline/quickstart.md):
organize, subtitle, sidecar re-render, silent/corrupt handling, batch, and
enhancement training.

## CLI reference

Global options (all commands): `--seed INT` (default 42),
`--device auto|cpu|cuda`, `--log-level INFO|DEBUG`, `--json`
(machine-readable result on stdout; stage logs go to stderr).

| Command | Purpose | Exit codes |
|---|---|---|
| `pinai organize SOURCE_DIR LIBRARY_DIR` | Copy messy items into shelves | `0` ok · `2` unusable source |
| `pinai subtitle VIDEO [-o DIR] [--srt S] [--enhance CKPT] [--fps F] [--force]` | Subtitle one title | `0` ok (incl. no-dialogue) · `2` setup · `3` gated-checkpoint |
| `pinai batch DOWNLOADS_DIR OUT_DIR [--library-dir LIB] [--force]` | Organize + subtitle all | `0` loop completed · `2` setup |
| `pinai train VIDEO_OR_DIR -o CKPT [--epochs N] [--noise-std S]` | Train the denoiser | `0` gate passed · `4` gate failed (ckpt still saved) |

Each stage prints one line, e.g. `[asr] title: 12 segments (3.40s)`.

### Outputs

`subtitle` writes `<title>_subtitled.mp4`, `<title>.srt`, and
`<title>.manifest.json` into the output dir; `batch` additionally writes
`run-report.json` at its root. A complete existing manifest makes a title
`skipped` on re-run unless `--force`.

## Project layout

```
src/pinai/
  cli.py            argparse front-end (four subcommands)
  config.py         RunConfig (seed, device resolution, pipeline knobs)
  log.py            stage-boundary logging + stage_timer (timings)
  pipeline.py       subtitle_title() and run_batch() orchestration
  media/            frames.py (chunked decode/encode), audio.py (ffmpeg)
  subtitles/        model.py (mapping), srt.py (write/parse), render.py (burn-in)
  transcribe/asr.py Whisper wrapper (lazy import)
  organize/         naming.py (classify), organizer.py (copy shelves)
  enhance/          model.py (FullFrameCNN+PSNR), train.py, inference.py
  devfixture.py     synthetic messy-library generator for demos/tests
tests/              unit/ + integration/ (pytest), conftest.py fixtures
specs/001-auto-subtitle-pipeline/   spec-kit artifacts (spec, plan, tasks, …)
```

## Google Colab notes

The original notebook lives at `../Copy_of_Untitled18.ipynb`. This package
re-implements the same pipeline without notebook-style globals: frame `.npy`
dumps are replaced by streaming chunked I/O (no full-feature RAM), the
previously **untrained** `FullFrameCNN` now has a real self-supervised training
loop with a PSNR acceptance gate, and subtitle previews became a full
burn-in renderer with audio muxing. `--device cuda` is honored when a GPU is
present; `pinai train`/`subtitle --enhance` are the Colab-friendly ML entry
points.

## Development & testing

```powershell
python -m pytest -q
```

The suite is **test-first and deterministic** (Constitution IV): ASR is
injected/mocked and sidecar mode is used for render tests, so no model
downloads are required to run it. See
`.specify/memory/constitution.md` for the five governing principles and the
`specs/001-auto-subtitle-pipeline/` folder for the full spec → plan → tasks
traceability that drove this implementation.
