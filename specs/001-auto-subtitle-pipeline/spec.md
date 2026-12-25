# Feature Specification: PinAi Media Organizer & Auto-Subtitling Pipeline

**Feature Branch**: `001-auto-subtitle-pipeline`

**Created**: 2026-11-02

**Status**: Draft

**Input**: User description: "Build The PinAi project from the analyzed notebook prototype: an end-to-end pipeline that organizes a messy media library (movies/TV releases) into a clean structure, then transcribes each title's dialogue and produces real deliverables — a portable subtitle file and a video with permanently burned-in, time-synced subtitles — plus a trained frame-enhancement (denoising) model and a single end-to-end run over an entire library."

## Clarifications

### Session 2026-11-02

- Q: Should the subtitled output video keep the original audio track of the source? → A: Yes — outputs MUST carry the original audio, in sync with the picture; outputs are directly watchable.
- Q: Should users be able to supply their own corrected subtitle file to re-render a title? → A: Yes — a subtitle-file input mode renders from an existing (hand-edited) sidecar, skipping transcription.
- Q: Should a whole-library batch run organize first or assume an organized library? → A: Batch runs the organizer stage automatically first, then subtitles each discovered title — one command from messy downloads to finished library.
- Q: How should transcription choose its language for non-English titles? → A: Auto-detect the spoken language per title and transcribe in that language.
- Q: What picture-quality target should subtitled outputs meet? → A: Keep the source resolution with a visually-similar re-encode (user-tunable); faster low-resolution modes are out of scope for v1.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Auto-Subtitled Video From a Single Title (Priority: P1)

A user points the tool at one video file. The dialogue is heard, written out as a timestamped script, saved as a portable subtitle file, and permanently rendered into a new video with readable, bottom-centered subtitles that appear and disappear exactly when each line is spoken. The original file is untouched.

**Why this priority**: This is the core promise of the product. The notebook prototype stopped at on-screen previews; a user cannot watch or share a plot. Delivering a real subtitled video (plus its sidecar subtitle file) is independently valuable.

**Independent Test**: Run the tool on a sample clip containing known spoken lines; verify the output video displays each line only during its time window, the sidecar file opens in any standard subtitle viewer with correct timestamps, and the source file's contents are byte-for-byte unchanged.

**Acceptance Scenarios**:

1. **Given** a video with an audible dialogue track, **When** the user runs the tool on it, **Then** a new video file and a subtitle sidecar file are produced in the output area without modifying the source, and the new video plays the original audio in sync with the picture.
2. **Given** the produced subtitled video, **When** the user plays it, **Then** each dialogue line is visible only between its start and end moments and is centered near the bottom with a legible contrast backing.
3. **Given** a dialogue line longer than the frame width, **When** it is rendered, **Then** it wraps onto additional stacked lines that all remain inside the frame margins.
4. **Given** a video with no audio track, **When** the user runs the tool, **Then** the tool reports "no dialogue found" and still produces an unmodified-look copy rather than crashing.
5. **Given** a previously produced subtitle sidecar that the user has corrected by hand, **When** the user re-runs the tool supplying that sidecar, **Then** the subtitled video is re-rendered from the sidecar text and timings with no transcription performed.

---

### User Story 2 - Clean Library From a Messy Downloads Folder (Priority: P2)

A user points the tool at a folder of release-named downloads (e.g., "Arcarne.S02", "Spirited.Away.2001.720p.BluRay...mkv"). The tool recognizes which items are movies and which are TV shows, repairs display names (fixing obvious typos, extracting series/season and year), and copies everything into a tidy two-shelf structure ("Movies/<Title> (<Year)>", "TV Shows/<Title> S<NN>"), leaving the originals in place.

**Why this priority**: Organization feeds every downstream run (batch subtitle jobs read from the tidy library) and matches the prototype's first stage, but a single-title subtitling run delivers value on its own.

**Independent Test**: Run the organizer on a folder of deliberately messy names; verify each item lands in the right shelf with the cleaned name, season subfolders are preserved, and nothing in the source folder was altered or removed.

**Acceptance Scenarios**:

1. **Given** a folder mix of show and movie items, **When** the user runs the organizer, **Then** every item is classified as movie or show using general naming patterns (season markers, embedded years), not a hand-maintained list.
2. **Given** an item whose name contains a recognizable title and year, **When** it is organized, **Then** the destination folder name is "Title (Year)" with release junk (resolution, source, group tags) removed.
3. **Given** a deeply nested multi-season download, **When** it is organized, **Then** the internal season/episode structure is preserved inside the show's shelf.
4. **Given** an item that matches no pattern, **When** organizing, **Then** it is reported as "unclassified" and surfaced for the user rather than silently dropped.

---

### User Story 3 - Whole-Library Batch Run (Priority: P3)

A user runs one command over an entire folder of messy downloads. The tool first organizes the library (User Story 2), then subtitles every discovered title end to end — frames sampled, audio transcribed, sidecar written, video rendered — with a per-item summary of successes and failures at the end, and one title's failure never stopping the others.

**Why this priority**: Convenience at scale. It multiplies P1's value across the library but depends on P1 (single-title flow) and benefits from P2 (tidy inputs).

**Independent Test**: Run a batch over a small library fixture of 3 clips where one clip is deliberately corrupted; verify 2 subtitled outputs + summaries exist, the corrupt item is reported with a clear reason, and the run exits without a crash.

**Acceptance Scenarios**:

1. **Given** a library folder of titles, **When** the user requests a batch run, **Then** each title produces its own outputs grouped under a per-title result folder.
2. **Given** one title fails (unreadable video, empty transcript), **When** the batch continues, **Then** remaining titles still process and the final report lists each failure with its cause.
3. **Given** a batch is interrupted, **When** it is re-run, **Then** titles whose outputs already exist are skipped unless the user forces a redo.

---

### User Story 4 - Smoother-Looking Picture via Trained Enhancement (Priority: P4)

A user opts into visual enhancement: the tool has learned to clean up noisy frames from the library itself (self-taught, no labeled data needed) and applies it while producing subtitled outputs, with before/after spot checks available.

**Why this priority**: The prototype defined but never trained its network — the gap this closes is real, but picture quality is secondary to getting correct subtitles rendered at all.

**Independent Test**: Train on a short clip, render its noisy and enhanced outputs; verify objectively measurable noise reduction (quality metric improves vs the noisy input) and that dimensions/output format are unchanged.

**Acceptance Scenarios**:

1. **Given** a clip to learn from, **When** the user runs training, **Then** the learning loss decreases across passes and a restorable learned-model file is saved.
2. **Given** a learned model and a noisy frame, **When** enhancement is applied, **Then** the result is measurably closer to the clean frame than the noisy input was.
3. **Given** enhancement is requested on a machine without a graphics accelerator, **When** the run starts, **Then** it proceeds on the main processor with a warning rather than failing.

### Edge Cases

- Dialogue timestamps that fall outside the clip duration (transcript drift) — clamp to the real frame range and warn.
- Two dialogue lines overlapping in time — render the most recent active line only, never stacked collisions from different lines.
- Non-ASCII dialogue (e.g., translated anime scripts) — subtitle files must round-trip the characters correctly.
- Videos with variable or undetectable frame rate — fall back to an explicit user-supplied rate or fail with guidance.
- Filenames with illegal/pathseparator characters when building cleaned titles.
- Very long batches on limited disk space — check free space before rendering and stop cleanly with a report.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept a single media file or a folder of media files as input, plus an output location, and MUST never modify or delete any input file.
- **FR-002**: System MUST produce, for each subtitled title, (a) a standard sidecar subtitle file with numbered entries and start→end timestamps, and (b) a new video file with the dialogue permanently displayed during each line's time window that retains the source's original audio track in sync with the picture.
- **FR-003**: System MUST transcribe spoken dialogue into timestamped script segments automatically, without requiring the user to supply a script, detecting each title's spoken language automatically and transcribing in that language.
- **FR-004**: System MUST align each script segment to the corresponding moments of the video and keep all alignments within the actual duration of the clip.
- **FR-005**: Subtitle rendering MUST keep text inside frame margins: centered horizontally, anchored to the lower area, wrapped onto stacked lines when too wide, with a contrast backing for readability.
- **FR-006**: System MUST classify library items as movie or TV show from general naming patterns (season markers, parenthetical/dotted years) and clean display names by removing release metadata (resolution, codec, group tags).
- **FR-007**: System MUST organize items by copying into "Movies/…" and "TV Shows/…" shelves, preserving each item's internal folder structure, and MUST report items it cannot classify.
- **FR-008**: System MUST support processing an entire library in one run that first performs the organization stage (FR-006/FR-007) and then subtitles each discovered title, isolating per-title failures and producing a final run report of successes, failures with reasons, and skipped (already-done) items.
- **FR-009**: System MUST be able to learn a frame-noise-cleanup model from unlabelled library frames and apply it to video frames while preserving each frame's exact dimensions and color format.
- **FR-010**: System MUST run on machines with or without a graphics accelerator, automatically falling back with a visible warning.
- **FR-011**: System MUST log each stage boundary, per-item classification decisions, artifact locations, and timings for every run (resumable and auditable).
- **FR-012**: System MUST skip video titles that carry no audio track, informing the user instead of producing empty subtitles.
- **FR-013**: Users MUST be able to supply an existing (e.g., hand-corrected) subtitle sidecar file for a title; the system MUST then render from that file's text and timings and MUST NOT perform transcription.
- **FR-014**: Subtitled outputs MUST preserve the source video's frame resolution with a visually-similar re-encode quality (user-tunable); deliberately downscaling for speed is out of scope for v1.

### Key Entities

- **MediaItem**: one title in the library — original filename, detected kind (movie/show), cleaned display title, optional year/season, list of contained video files.
- **ScriptSegment**: one line of dialogue — start moment, end moment, text.
- **SubtitleDocument**: the ordered collection of ScriptSegments for one title, exported as the portable sidecar.
- **RenderedOutput**: the subtitled (and optionally enhanced) video plus its manifest of produced artifacts.
- **RunReport**: per-run record of items processed, skipped, or failed with reasons.
- **EnhancementModel**: the learned frame-cleanup capability, restorable between runs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a clip with clear dialogue, ≥95% of spoken lines appear in the rendered video with start times within ±1.0s of when they are actually said.
- **SC-002**: A user can go from "one messy video file" to "playable subtitled video + sidecar file" with a single command and zero manual script editing.
- **SC-003**: 100% of source media files are byte-for-byte unchanged after any run; all outputs live in the designated output area.
- **SC-004**: A batch of 10 titles completes with per-title isolation: simulated corruption of 1 title still yields 9 correct outputs and 1 clearly explained failure.
- **SC-005**: The organizer correctly classifies and cleanly names ≥90% of a 20-item fixture drawn from real-world release naming (seeded with typos like "Arcarne.S02").
- **SC-006**: Trained enhancement measurably improves picture quality on noisy frames — average improvement ≥2 dB peak-signal-to-noise ratio versus the noisy input on the demo fixture.
- **SC-007**: Every rendered subtitle line stays fully inside frame bounds with backing-box contrast, verified on the widest dialogue line of the demo fixture.

## Assumptions

- Spoken audio is the subtitle source for v1 (plus user-supplied sidecar re-renders per FR-013); extracting subtitle tracks embedded *inside* video containers is out of scope.
- "Burned-in" rendering (subtitles painted into the picture) is the required delivery form for v1, since it survives any player; selectable-text subtitle tracks are out of scope.
- The dialogue of a title is in one predominant language, auto-detected per title (FR-003); mixed-language dialogue within one title may transcribe imperfectly. Translation of subtitles is out of scope.
- Titles are personal-library scale (tens of items), so per-title sequential batch processing is acceptable; distributed processing is out of scope.
- Automatic transcription quality matches the established cloud-grade speech recognition used by the prototype; imperfect transcription is corrected via the user-supplied corrected sidecar re-render workflow (FR-013).
- Enhancement training reuses the library's own frames (self-supervised); no external labeled datasets are available or required.
- The tool runs locally (Windows) and in notebook/cloud environments alike, following the project constitution's environment rules.
