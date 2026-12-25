"""Burn-in subtitle drawing: wrapping + bottom-anchored stacked lines (FR-005).

Styling follows the validated prototype: white text, black backing box,
centered horizontally, anchored to the lower area, wrapped to frame width.
"""
from __future__ import annotations

from typing import Callable

import cv2
import numpy as np

FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = 0.4
THICKNESS = 1
COLOR = (255, 255, 255)
BOTTOM_MARGIN = 8
LINE_SPACING = 14
BOX_PAD = 3


def cv2_measure(text: str) -> int:
    """Pixel width of `text` with the default subtitle font."""
    return cv2.getTextSize(text, FONT, FONT_SCALE, THICKNESS)[0][0]


def wrap_text(text: str, max_width: int, measure: Callable[[str], int]) -> list[str]:
    """Greedy word-wrap; every returned line satisfies measure(line) <= max_width.

    A single word longer than max_width occupies its own line (never dropped).
    """
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join(current + [word])
        if measure(candidate) <= max_width or not current:
            if not current and measure(word) > max_width:
                lines.append(word)  # overlong word gets its own line
            else:
                current.append(word)
        else:
            lines.append(" ".join(current))
            current = [word]
    if current:
        lines.append(" ".join(current))
    return lines


def draw_subtitle(frame: np.ndarray, text: str, max_width: int,
                  measure: Callable[[str], int] = cv2_measure,
                  font_scale: float = FONT_SCALE, thickness: int = THICKNESS) -> None:
    """Draw wrapped subtitle lines onto frame (RGB uint8, in place),
    bottom-anchored and stacked upward, each with a black backing box."""
    lines = wrap_text(text, max_width, measure)
    if not lines:
        return
    height, width = frame.shape[:2]
    base_y = height - BOTTOM_MARGIN
    for line_num, line in enumerate(reversed(lines)):
        y = max(base_y - line_num * LINE_SPACING, font_scale * 20 + 4)
        text_w = cv2.getTextSize(line, FONT, font_scale, thickness)[0][0]
        text_h = cv2.getTextSize(line, FONT, font_scale, thickness)[0][1]
        x = max((width - text_w) // 2, 2)
        cv2.rectangle(
            frame,
            (x - BOX_PAD, y - text_h - BOX_PAD),
            (x + text_w + BOX_PAD, y + BOX_PAD),
            (0, 0, 0), -1,
        )
        cv2.putText(frame, line, (x, int(y)), FONT, font_scale, COLOR, thickness, cv2.LINE_AA)
