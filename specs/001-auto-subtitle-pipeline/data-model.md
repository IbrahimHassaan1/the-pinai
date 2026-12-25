# Phase 1 Data Model: PinAi Auto-Subtitling Pipeline

**Feature**: 001-auto-subtitle-pipeline | **Date**: 2026-11-02 | **Spec**: [spec.md](./spec.md) §Key Entities

Conventions: all paths are absolute `pathlib.Path` at runtime; all timestamps
in float seconds unless stated; every entity serializes to/from JSON for
manifests (Constitution V).

## E1 — MediaItem (`organize/`)

One discoverable title (file or folder) in an input tree.

| Field | Type | Rules |
|---|---|---|
| `source_path` | Path | MUST exist; never mutated (Constitution III) |
| `raw_name` | str | basename of `source_path` |
| `kind` | enum `movie \| show \| unclassified` | from `naming.classify(raw_name)` |
| `clean_title` | str \| None | release tags stripped, typos repaired; None ⇒ unclassified |
| `year` | int \| None | 4-digit token 1900–2099 when present |
| `season` | str \| None | `"S\d{2}"` marker when present (shows) |
| `video_files` | list[Path] | video-extension files at/under `source_path` |
| `dest_path` | Path \| None | set after organize: `library/Movies/<Title> (<Year>)` or `library/TV Shows/<Title> <Season>`; internal tree preserved |

**States**: `DISCOVERED → CLASSIFIED → ORGANIZED`, with `CLASSIFIED(kind=unclassified) → REPORTED`.
**Identity**: `source_path` is unique within a run.

## E2 — ScriptSegment (`subtitles/model.py`)

One dialogue line.

| Field | Type | Rules |
|---|---|---|
| `index` | int ≥ 1 | ordinal within the document |
| `start`, `end` | float (s) | `0 ≤ start < end` (invalid parsed segments dropped + warned) |
| `text` | str | non-empty after strip; UTF-8 preserved (edge case: non-ASCII) |

Derived: `start_frame = clamp(int(start × fps), 0, total−1)`,
`end_frame = clamp(int(end × fps), start_frame, total−1)` — clamping implements the "transcript drift" edge case. Overlapping segments: the **latest-starting** active segment wins at any frame (edge case: no stacked collisions).

## E3 — SubtitleDocument (`subtitles/srt.py`)

Ordered `ScriptSegment`s for one title.

| Field | Type | Rules |
|---|---|---|
| `title_id` | str | slug of clean title + year |
| `segments` | list[ScriptSegment] | sorted by `start` |
| `source` | enum `asr \| user_sidecar` | FR-013 mode marker |

**Export**: SRT text (`N ⏎ HH:MM:SS,mmm --> HH:MM:SS,mmm ⏎ text ⏎ ⏎`). **Import**: tolerant parser must round-trip our own export exactly (unit test) and accept hand-edited files.

## E4 — RenderedOutput (`pipeline.py`)

Per-title deliverables + manifest.

| Field | Type | Rules |
|---|---|---|
| `video_path` | Path | output subtitled video; source resolution preserved (FR-014); audio muxed from source unless source had none (FR-012 → field None + report note) |
| `srt_path` | Path | sidecar (written even in user-sidecar mode — normalized copy) |
| `width`, `height`, `fps` | int, int, float | copied from source probe; fps overridable per edge case |
| `audio_included` | bool | True iff mux succeeded |
| `enhanced` | bool | whether CNN pass ran |
| `manifest_path` | Path | JSON of this entity; presence + existing outputs ⇒ `skipped` on rerun (US3-3) |

## E5 — RunReport (`pipeline.py`)

| Field | Type | Rules |
|---|---|---|
| `mode` | enum `organize \| subtitle \| batch` | |
| `items` | list[{title_id, status: `done \| failed \| skipped \| unclassified`, reason, artifacts, stage_timings_s}] | failures isolated (FR-008) |
| `started_at`, `duration_s`, `seed`, `device` | … | reproducibility record (Constitution V) |

Serialized to `run-report.json` at the output root.

## E6 — EnhancementModel (`enhance/`)

| Field | Type | Rules |
|---|---|---|
| `checkpoint_path` | Path | `model.pt`: state_dict + arch params (channel counts) + training metadata |
| `train_meta` | dict | epochs, noise σ, lr, seed, final avg loss, PSNR (clean vs denoised vs noisy) |

Behavior contract: input frame tensor `[N,3,H,W]` in `[0,1]` → output same
shape and range (`torch.clamp` after inference); dimension-preservation is
unit-tested. SC-006 gate: checkpoint is only accepted for `--enhance` if
recorded PSNR improvement ≥ 2 dB on its validation frames.

## Relationships

```
MediaItem 1 ── 0..* video files → each processed as a subtitle job
SubtitleDocument 1 ── * ScriptSegment
SubtitleDocument ── rendered-into ──> RenderedOutput
RunReport 1 ── * item-records (one per MediaItem/title in scope)
EnhancementModel ── optionally applied during ──> RenderedOutput
```

No persistence beyond filesystem JSON artifacts; documents are re-derived, never cached across runs except via the skip-existing check (E4.manifest).
