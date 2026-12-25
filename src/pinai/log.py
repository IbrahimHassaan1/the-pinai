"""Stage-boundary logging and timing (FR-011, Constitution V).

Line format: ``[stage] title: outcome (elapsed)`` — one line per stage.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager

_LOGGER_NAME = "pinai"


def get_logger(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    if not logger.handlers:
        # StreamHandler defaults to stderr: --json mode keeps stdout clean (FR-011)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


def configure(level: str = "INFO", quiet: bool = False) -> logging.Logger:
    """Set verbosity from the CLI; `quiet` suppresses all but errors."""
    logger = get_logger()
    logger.setLevel(logging.DEBUG if level == "DEBUG" else
                    (logging.ERROR if quiet else logging.INFO))
    return logger


@contextmanager
def stage_timer(timings: dict, stage: str, title: str):
    """Record wall-clock seconds of a stage into `timings` and log its boundary.

    Usage:
        with stage_timer(report.timings, "asr", title) as t:
            ...
            t outcome-result string here -> use stage_timer.return_outcome
    The yielded object accepts an outcome string on exit via `.outcome`.
    """
    class _Handle:
        outcome = "ok"

    h = _Handle()
    log = get_logger()
    start = time.perf_counter()
    try:
        yield h
    except Exception as exc:
        elapsed = time.perf_counter() - start
        timings[stage] = round(elapsed, 3)
        log.error(f"[{stage}] {title}: failed ({elapsed:.2f}s) — {exc}")
        raise
    elapsed = time.perf_counter() - start
    timings[stage] = round(elapsed, 3)
    log.info(f"[{stage}] {title}: {h.outcome} ({elapsed:.2f}s)")
