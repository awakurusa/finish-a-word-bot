"""Opponent word history: reading a log/list region and feeding it into the
'used words' set so the bot never suggests something someone else already
played, even on a round it never watched happen."""
import numpy as np

from finish_the_word.config import Config
from finish_the_word.dictionary import WordDB
from finish_the_word.engine import Engine
from finish_the_word.history import HistoryTracker
from finish_the_word.ocr import OCRResult


def frame(v=10):
    return np.full((20, 80, 3), v, np.uint8)


class FakeOCR:
    def __init__(self, raw=""):
        self.raw = raw

    def read_text(self, img):
        return OCRResult(raw=self.raw)


def test_disabled_without_a_region():
    cfg = Config()
    ht = HistoryTracker(cfg, capture=None, ocr=FakeOCR("stand still"))
    assert not ht.enabled
    assert ht.poll(frame()) == []


def test_reports_only_new_words_each_poll():
    cfg = Config(history_region=[0, 0, 10, 10])
    ocr = FakeOCR("stand, still -> stick")
    ht = HistoryTracker(cfg, capture=None, ocr=ocr)
    assert ht.poll(frame()) == ["stand", "stick", "still"]   # sorted, not reading order
    assert ht.poll(frame()) == []                 # nothing new yet
    ocr.raw = "stand still stick stone"
    assert ht.poll(frame()) == ["stone"]           # only the new one


def test_ignores_short_noise_below_history_min_len():
    cfg = Config(history_region=[0, 0, 10, 10], history_min_len=4)
    ht = HistoryTracker(cfg, capture=None, ocr=FakeOCR("a an and stand"))
    assert ht.poll(frame()) == ["stand"]


def test_reset_forgets_previously_seen_words():
    cfg = Config(history_region=[0, 0, 10, 10])
    ht = HistoryTracker(cfg, capture=None, ocr=FakeOCR("still"))
    assert ht.poll(frame()) == ["still"]
    ht.reset()
    assert ht.poll(frame()) == ["still"]


def test_capture_failure_is_swallowed(monkeypatch):
    from finish_the_word.capture import CaptureError, ScreenCapture

    cfg = Config(history_region=[0, 0, 10, 10])
    cap = ScreenCapture(cfg)
    monkeypatch.setattr(cap, "grab", lambda region=None: (_ for _ in ()).throw(CaptureError("nope")))
    ht = HistoryTracker(cfg, cap, FakeOCR("still"))
    assert ht.poll() == []                         # no frame given -> tries to grab -> fails quietly


def test_engine_marks_opponent_words_used_and_unattempted():
    cfg = Config(history_region=[0, 0, 10, 10], persist_used_words=False)
    db = WordDB()
    db.used.clear()

    class StubHistory:
        def __init__(self):
            self.calls = 0

        def poll(self):
            self.calls += 1
            return ["still"] if self.calls == 1 else []

    eng = Engine(cfg, capture=object(), ocr=FakeOCR(""), db=db, typer=None, history=StubHistory())
    new = eng.poll_history()
    assert new == ["still"]
    assert "still" in db.used
    assert "still" in eng._attempted
    assert eng.state.opponent_words_seen == 1
    assert eng.poll_history() == []                # second call: stub reports nothing new
    assert eng.state.opponent_words_seen == 1       # total unchanged
