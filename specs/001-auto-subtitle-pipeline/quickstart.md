# Quickstart: Validating the PinAi Auto-Subtitling Pipeline

**Feature**: 001-auto-subtitle-pipeline | See [contracts/cli.md](./contracts/cli.md) for command semantics and [data-model.md](./data-model.md) for artifact shapes.

## Prerequisites

- Python 3.11+, Git, **ffmpeg** on PATH (audio extract + mux).
- GPU optional — everything runs on CPU (device warning is expected, not a failure).

## Setup

```powershell
cd the-pinai
python -m venv .venv ; .venv\Scripts\activate
pip install -e ".[dev]"        # installs `pinai` CLI + pytest
python -m pytest -q            # unit + integration suites must be green (Constitution IV)
```

## Demo fixture (no real media needed)

```powershell
python -m pinai.devfixture --out .\fixture          # generates:
# fixture\downloads\... messy-named clips (one corrupt, one silent, one multi-season folder)
```

## Validation scenarios

### 1. Organizer (US2, SC-005, FR-006/007)

```powershell
pinai organize .\fixture\downloads .\fixture\library --json
```

**Expect**: `Movies/Perfect Blue (1997)/…`, `TV Shows/Arcane S01/…`, typo'd
"Arcarne.S02" repaired to `Arcane S02`; one item `"unclassified": true`;
source folder file hashes unchanged.

### 2. Single title, transcribed (US1, SC-001/002/003/007)

```powershell
pinai subtitle .\fixture\library\Movies\Demo Talk\Demo Talk (2026).mp4 -o .\fixture\out
ffprobe -hide_banner ".\fixture\out\Demo Talk (2026)_subtitled.mp4"   # check: video + audio streams, source resolution
```

**Expect**: sidecar `.srt` with numbered timestamped entries; rendered video
plays original audio in sync; subtitles visible only during line windows;
widest line wrapped inside margins.

### 3. Sidecar re-render (FR-013)

Edit the produced `.srt` (change one line's text), then:

```powershell
pinai subtitle <video> -o .\fixture\out2 --srt "<edited>.srt" --force
```

**Expect**: no transcription step runs (log shows `asr: skipped (user sidecar)`); edited text is burned in.

### 4. Silent & corrupt handling (US1-4, SC-004)

```powershell
pinai subtitle .\fixture\downloads\silent_clip.mp4 -o .\fixture\out3   # "no dialogue found", exit 0
pinai subtitle .\fixture\downloads\corrupt.mp4    -o .\fixture\out4    # clear decode error message, non-crash exit
```

### 5. Batch (US3, SC-004, FR-008/011)

```powershell
pinai batch .\fixture\downloads .\fixture\batch_out
pinai batch .\fixture\downloads .\fixture\batch_out          # re-run: all titles "skipped"
```

**Expect**: `run-report.json` with mixed `done/failed/skipped/unclassified`,
reasons populated for the corrupt clip; second run skips completed titles.

### 6. Enhancement training + gated use (US4, SC-006, FR-009/010)

```powershell
pinai train .\fixture\library\Movies\Demo Talk\Demo Talk (2026).mp4 -o .\fixture\denoise.pt --epochs 5
# expect: per-epoch loss decreasing; final line "gain=Z dB" with Z ≥ 2
pinai subtitle <video> -o .\fixture\out5 --enhance .\fixture\denoise.pt --force
```

**Expect**: on a CPU-only machine both commands log
`device: cpu (cuda unavailable)` and succeed; frame dimensions unchanged
(verify with ffprobe vs source).

## Definition of done (maps to Success Criteria)

| Check | Command/evidence |
|---|---|
| Tests green | `pytest -q` exit 0 |
| Sync ±1 s | spot-check 5 lines vs audio in output (SC-001) |
| Inputs untouched | hash compare before/any run (SC-003) |
| Batch isolation | run-report contents (SC-004) |
| ≥90% classify | organizer JSON on 20-item fixture (SC-005) |
| PSNR ≥ 2 dB gain | train output line (SC-006) |
| Subtitles in-bounds | frame grab of widest line (SC-007) |
