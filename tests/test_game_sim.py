"""End-to-end: real Engine + real Typer against a fake game box.

The fake box behaves like the real game as described: the prompt letters can't be
erased, a refused word stays in the box, and Enter on a valid word moves the game
on. We check that the box holds EXACTLY the intended word each time Enter is hit,
so a leftover or doubled letter (the bug) can never pass.
"""
import numpy as np
import pytest

from finish_the_word.config import Config
from finish_the_word.dictionary import WordDB
from finish_the_word.engine import Engine
from finish_the_word.ocr import OCRResult
from finish_the_word.typer import Typer

PROMPT = "st"


class Game:
    def __init__(self, refused, drop_first_backspace=False):
        self.text = PROMPT
        self.refused = set(refused)
        self.drop_first_backspace = drop_first_backspace
        self.enters, self.accepted, self.refusals = [], None, 0
        self.prompt = PROMPT
        self.bs_calls = 0

    # keyboard interface used by Typer
    def click(self, *a): pass
    def press_char(self, ch): self.text += ch
    def press_key(self, name): pass

    def press_backspace(self):
        self.bs_calls += 1
        if self.drop_first_backspace and self.bs_calls == 1:
            return                                    # Roblox swallowed this press
        if len(self.text) > len(self.prompt):         # the prompt itself can't be erased
            self.text = self.text[:-1]

    def press_enter(self):
        self.enters.append(self.text)
        if self.text in self.refused:
            self.refusals += 1                        # refused: the word stays in the box
        else:
            self.accepted = self.text
            self.prompt = "th"                        # game moves on, box resets
            self.text = self.prompt


class OCR:
    def __init__(self): self.text = ""

    def read(self, frame):
        return OCRResult(text=self.text, raw=self.text, confidence=90.0, processed=frame[:, :, 0])


def _first_candidates(db, cfg, n):
    out, ex = [], set()
    for _ in range(n):
        w = db.solve(PROMPT, cfg, exclude=ex).word
        out.append(w)
        ex.add(w)
    return out


@pytest.mark.parametrize("flicker", [False, True])
@pytest.mark.parametrize("drop", [False, True])
def test_bot_clears_refused_words_and_answers_cleanly(monkeypatch, flicker, drop):
    monkeypatch.setattr("time.sleep", lambda s: None)
    db = WordDB()
    cfg = Config()
    cfg.persist_used_words = False
    cfg.debug_log = False
    cfg.selection = "reliable"
    db.used.clear()
    cands = _first_candidates(db, cfg, 4)
    game = Game(refused=cands[:3], drop_first_backspace=drop)   # three opponent-used words
    typer = Typer(cfg)
    typer._kb = game
    ocr = OCR()
    eng = Engine(cfg, capture=object(), ocr=ocr, db=db, typer=typer)

    flicker_left = 0
    refusals_seen = 0
    for step in range(400):
        if game.accepted:
            break
        if flicker and game.refusals > refusals_seen:
            refusals_seen = game.refusals
            flicker_left = 4                              # prompt vanishes after a refusal
        ocr.text = "" if flicker_left else game.prompt
        flicker_left = max(0, flicker_left - 1)
        frame = np.full((40, 120, 3), 10 if step % 2 else 240, np.uint8)
        eng.step(frame, now=step * 0.15)

    assert game.accepted == cands[3], (game.enters, cands)
    # every Enter had exactly the intended word in the box: nothing left over, nothing doubled
    assert game.enters == cands[:4], game.enters
