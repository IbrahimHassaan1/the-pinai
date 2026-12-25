"""Library organizer: copy messy downloads into Movies / TV Shows shelves.

Copy-only semantics (Constitution III): the source tree is never modified.
Each top-level item is classified via naming heuristics and copied to its
shelf; anything unclassifiable goes to `Unclassified/` and is reported.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from pinai.config import RunConfig
from pinai.log import get_logger, stage_timer
from pinai.organize.naming import classify


@dataclass
class OrganizeReport:
    decisions: list[dict] = field(default_factory=list)  # per-item dicts (CLI --json)
    timings: dict = field(default_factory=dict)

    @property
    def unclassified(self) -> list[dict]:
        return [d for d in self.decisions if d.get("unclassified")]


def _destination_for(cls, library: Path, is_dir: bool, suffix: str) -> Path:
    """Shelf path for a classification.

    Folder items become directories; a single movie file keeps its media
    extension so downstream probing (and the batch title scan) recognizes it.
    """
    if cls.kind == "movie":
        base = f"{cls.clean_title} ({cls.year})" if cls.year else cls.clean_title
        name = base if is_dir else f"{base}{suffix}"
        return library / "Movies" / name
    if cls.kind == "tv":
        base = f"{cls.clean_title} {cls.season}" if cls.season else cls.clean_title
        return library / "TV Shows" / base
    return library / "Unclassified" / cls.raw_name


def _unique(dest: Path) -> Path:
    """No-op merge point kept for API clarity.

    Copies are idempotent across runs (rerun must not create " (2)" shadows,
    so batch skip-detection still sees the previous manifest); a repeated
    classification simply merges into / overwrites the existing shelf path.
    """
    return dest


def organize(source_dir: Path | str, library_dir: Path | str,
             cfg: RunConfig | None = None,
             timings: dict | None = None) -> OrganizeReport:
    """Classify + copy every top-level item of `source_dir` into `library_dir`.

    Raises FileNotFoundError when source is missing (CLI maps it to exit 2).
    """
    cfg = cfg or RunConfig()
    log = get_logger()
    source = Path(source_dir)
    library = Path(library_dir)
    if not source.is_dir():
        raise FileNotFoundError(f"source directory does not exist: {source}")
    library.mkdir(parents=True, exist_ok=True)

    report = OrganizeReport()
    record = report.timings if timings is None else timings

    with stage_timer(record, "organize", source.name) as h:
        for item in sorted(source.iterdir()):
            if item.is_file() and item.suffix.lower() not in (
                    ".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".flv", ".wmv", ".ts"):
                continue  # ignore non-media strays (subtitles/nfo/etc.)
            child_names = None
            if item.is_dir():
                child_names = [str(p.relative_to(item)).replace("\\", "/")
                               for p in sorted(item.rglob("*")) if p.is_file()]
            cls = classify(item.name, child_names=child_names,
                           misspellings=cfg.misspellings)
            dest = _unique(_destination_for(cls, library, item.is_dir(), item.suffix))
            dest.parent.mkdir(parents=True, exist_ok=True)
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dest)
            decision = {
                "raw_name": item.name,
                "kind": cls.kind,
                "clean_title": cls.clean_title,
                "year": cls.year,
                "season": cls.season,
                "dest_path": str(dest),
            }
            if cls.kind == "unclassified":
                decision["unclassified"] = True
            report.decisions.append(decision)
            log.info(f"[organize] {item.name} -> {cls.kind}: {dest}")
        h.outcome = (f"{len(report.decisions)} items, "
                     f"{len(report.unclassified)} unclassified")
    return report
