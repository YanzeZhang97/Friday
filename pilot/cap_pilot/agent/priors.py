"""Language priors over the task vocabulary (spec Section 3.3), from Molmo text-only: confusable pairs (drive the proactive clarification) and the expected
container shape per name (logged only in v1). Cached per vocabulary in a JSON file so runs are reproducible."""
from __future__ import annotations
import json, os, time
import requests
from cap_pilot.grounding import MOLMO_MODEL

PRIOR_QUESTION = ("Here is a list of grocery product names: {names}. List every pair of names that denote similar kinds of product (same food category or use), "
                  "so that a shopper or a vision model might confuse one for the other. Answer as lines of the form: name1 | name2 | one-phrase reason. Then list no other text.")
SHAPE_QUESTION = ("Here is a list of grocery product names: {names}. For each name give the typical container shape of that product as sold, one of: can, jar, bottle, "
                  "carton, box, flat box, bag. Answer as lines of the form: name | shape. Then list no other text.")
SHAPE_CLASS_TO_BIN = {"can": "medium", "jar": "medium", "box": "medium", "bottle": "tall", "carton": "tall", "flat box": "flat", "bag": "flat"}


def ask_text(url: str, text: str, max_tokens: int = 300) -> str:
    payload = {"model": MOLMO_MODEL, "messages": [{"role": "user", "content": [{"type": "text", "text": text}]}], "max_tokens": max_tokens, "temperature": 0.0}
    r = requests.post(url.rstrip("/") + "/chat/completions", json=payload, timeout=(5.0, 120.0)); r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _match(s: str, vocab: list):
    s = s.strip().lower().rstrip(".")
    hits = [v for v in vocab if s == v or s in v or v in s]
    return min(hits, key=len) if hits else None


def parse_pairs(text: str, vocab: list) -> list:
    pairs = set()
    for line in text.splitlines():
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 2:
            a, b = _match(parts[0], vocab), _match(parts[1], vocab)
            if a and b and a != b:
                pairs.add(tuple(sorted((a, b))))
    return sorted(pairs)


def parse_shapes(text: str, vocab: list) -> dict:
    out = {}
    for line in text.splitlines():
        parts = [p.strip().lower() for p in line.split("|")]
        if len(parts) >= 2:
            name = _match(parts[0], vocab)
            cls = next((c for c in sorted(SHAPE_CLASS_TO_BIN, key=len, reverse=True) if c in parts[1]), None)
            if name and cls:
                out[name] = cls
    return out


class LanguagePriors:
    def __init__(self, url: str, cache_path: str, offline: bool = False):
        self.url, self.cache_path, self.offline = url, cache_path, bool(offline)     # offline: a vocabulary not in the file cache raises instead of asking the server (--cache-mode replay)
        self.cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}

    def _entry(self, vocab: list) -> dict:
        vocab = sorted(set(vocab)); key = "|".join(vocab)
        if key not in self.cache:
            if self.offline:
                raise RuntimeError(f"language prior for vocabulary {key!r} is not cached in {self.cache_path} and the run is offline (--cache-mode replay)")
            names = ", ".join(vocab)
            pairs_raw = ask_text(self.url, PRIOR_QUESTION.format(names=names)); shapes_raw = ask_text(self.url, SHAPE_QUESTION.format(names=names))
            self.cache[key] = {"vocab": vocab, "pairs_raw": pairs_raw, "pairs": parse_pairs(pairs_raw, vocab), "shapes_raw": shapes_raw,
                               "shapes": parse_shapes(shapes_raw, vocab), "asked": time.strftime("%Y-%m-%d %H:%M:%S"), "model": MOLMO_MODEL}
            os.makedirs(os.path.dirname(os.path.abspath(self.cache_path)), exist_ok=True)
            json.dump(self.cache, open(self.cache_path, "w"), indent=1)
        return self.cache[key]

    def pairs(self, vocab: list) -> set:
        return {tuple(p) for p in self._entry(vocab)["pairs"]}

    def shape_classes(self, vocab: list) -> dict:
        return dict(self._entry(vocab)["shapes"])

    def shape_bin(self, name: str, vocab: list) -> str | None:
        return SHAPE_CLASS_TO_BIN.get(self.shape_classes(vocab).get(name))
