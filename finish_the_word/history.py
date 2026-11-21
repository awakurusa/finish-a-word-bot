"""Tracks words already played by ANYONE (not just words this bot typed), read
from an optional on-screen history/log region. Knows nothing about turns,
typing or the dictionary beyond handing back newly-seen words; the engine
decides what to do with them (mark them used, in practice)."""
from __future__ import annotations

import re

import numpy as np

from .capture import CaptureError, ScreenCapture
from .config import Config
from .ocr import OCR

_WORD_RE = re.compile(r"[a-z]+")


class HistoryTracker:
    """Reads `cfg.history_region` (a list/log of words already played) and
    reports words it hasn't reported before. Safe to poll every loop
    iteration: it does nothing when `history_region` isn't set."""

    def __init__(self, cfg: Config, capture: ScreenCapture, ocr: OCR):
        self.cfg, self.capture, self.ocr = cfg, capture, ocr
        self.seen: set[str] = set()

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.history_region)

    def poll(self, frame: np.ndarray | None = None) -> list[str]:
        """Return newly-seen words since the tracker started (or was reset).
        Never raises: a capture or OCR failure here shouldn't stop the main
        loop, it just means this poll found nothing new."""
        if not self.enabled:
            return []
        if frame is None:
            try:
                frame = self.capture.grab(self.cfg.history_region)
            except CaptureError:
                return []
        try:
            raw = self.ocr.read_text(frame).raw.lower()
        except Exception:
            return []
        words = {w for w in _WORD_RE.findall(raw) if len(w) >= self.cfg.history_min_len}
        new = sorted(words - self.seen)
        self.seen |= words
        return new

    def reset(self) -> None:
        """Forget everything seen so far (e.g. a new game/round started)."""
        self.seen.clear()
