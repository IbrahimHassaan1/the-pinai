# Contract: `pinai` CLI

**Feature**: 001-auto-subtitle-pipeline | Format: argparse, one tool, four subcommands.
All commands share global options: `--seed INT (default 42)`, `--device auto|cpu|cuda`,
`--log-level INFO|DEBUG`, `--json` (machine-readable result on stdout).

## `pinai organize SOURCE_DIR LIBRARY_DIR`

Copies (never moves) each top-level item of SOURCE_DIR into
`LIBRARY_DIR/Movies/…` or `LIBRARY_DIR/TV Shows/…` using naming heuristics.

- **Exit 0** on success; report lists per-item decision:
  `{"raw_name", "kind", "clean_title", "dest_path" | "unclassified": true}`.
- **Exit 2** on unusable source dir (missing/unreadable) with message on stderr.
- Guarantees: SOURCE_DIR byte-unchanged (Constitution III).

## `pinai subtitle VIDEO [-o OUT_DIR] [--srt SIDECAR] [--enhance CHECKPOINT] [--fps FLOAT] [--whisper-model base] [--chunk-frames 256] [--force]`

Single-title end-to-end run (US1).

- Without `--srt`: transcribe audio (auto language detection) → write
  `<title>.srt` → burn-in render → mux original audio.
- With `--srt SIDECAR`: skip audio stage & transcription entirely (FR-013);
  render from sidecar text/timings.
- With `--enhance CHECKPOINT`: CNN denoise pass fused into the render stream
  (only checkpoints meeting the PSNR gate load; otherwise exit 3 + reason).
- No audio track in VIDEO and no `--srt`: **exit 0** with explicit
  "no dialogue found" outcome, sidecar empty/absent, still produces video copy
  path per US1 scenario 4.
- **Outputs** in OUT_DIR: `<title>_subtitled.<ext>`, `<title>.srt`,
  `<title>.manifest.json` (RenderedOutput). Existing complete manifest ⇒
  `skipped` unless `--force`.

## `pinai batch DOWNLOADS_DIR OUT_DIR [--library-dir LIB] [--enhance CHECKPOINT] [same subtitle options] [--force]`

Whole-library run (US3): stage 1 = organize (into LIB, default
`OUT_DIR/library`), stage 2 = subtitle every organized title sequentially with
per-title failure isolation.

- **Always exits 0** if the loop completed (failures are data, not crashes);
  writes `OUT_DIR/run-report.json` (RunReport) with per-item
  `status ∈ {done, failed, skipped, unclassified}`, reason, timings.
- **Exit 2** only for setup errors (missing DOWNLOADS_DIR, disk-space precheck
  failure — edge case).

## `pinai train VIDEO_OR_DIR -o CHECKPOINT [--epochs 5] [--noise-std 0.15] [--lr 1e-3] [--batch-size 32]`

Self-supervised denoiser training (US4). Saves `model.pt`
(state_dict + arch + train_meta incl. PSNR numbers); prints per-epoch
average loss, final PSNR improvement line:
`psnr_noisy=X dB psnr_denoised=Y dB gain=Z dB`.

- Exit 4 if gain < 2 dB on validation split (checkpoint still saved, marked
  `"psnr_gate_passed": false` — subtitle `--enhance` will then refuse it).

## Stdout/JSON contract

Human mode: one line per stage boundary `[stage] title: outcome (elapsed)` —
mirrors Constitution V logging. `--json` mode: single RunReport/RenderedOutput
object on stdout; logs go to stderr.

## Internal module contracts (for tests)

| Function | Contract |
|---|---|
| `naming.classify(name) -> (kind, clean_title, year, season)` | pure; unclassified ⇒ kind="unclassified" |
| `srt.write_doc(doc) -> str` / `srt.parse(text) -> SubtitleDocument` | round-trip identity on our own output (UTF-8) |
| `model.map_segment(seg, fps, total) -> (start_frame, end_frame)` | clamped, start ≤ end |
| `render.wrap_text(text, max_width_px, measure) -> list[str]` | every line ≤ max_width_px |
| `frames.iter_chunks(path, size) -> Iterator[(start_idx, ndarray)]` | RGB uint8 `[n,H,W,3]`, never full-file load |
| `inference.enhance_chunk(chunk, model) -> ndarray` | same shape; values clamped [0,1] |
