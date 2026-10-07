### Task 4: Marked questions and language priors (`agent/marked.py`, `agent/priors.py`)

**Files:**
- Create: `pilot/cap_pilot/agent/marked.py`, `pilot/cap_pilot/agent/priors.py`
- Modify: `pilot/scripts/measure_marked_verify.py` (import `ask`, `parse_letter`, `parse_yesno`, `to_pixel`, `draw_markers`, `SCALE`, `RADIUS`, `OCCLUSION_M`, `WHICH`, `VOCAB`, `YESNO` from `cap_pilot.agent.marked`; delete the local copies; behaviour unchanged)
- Test: `pilot/tests/test_agent_marked.py`

**Interfaces:**
- Consumes: `cap_pilot.perception.project`, `cap_pilot.grounding.MolmoClient`, `cap_pilot.perception.PerceptionUnavailable`, `cap_pilot.grounding.MOLMO_MODEL`.
- Produces (`marked.py`): constants `LETTERS = "ABCD"`, `SCALE = 2`, `RADIUS = 15`, `OCCLUSION_M = 0.03`, `VOCAB`, `YESNO` (verbatim from the spike script), `WHICH`; `stable_seed(*parts) -> int` (the crc32 formula of `primitive.stable_seed`, duplicated here so the module stays import-light); `shuffled_letters(n, *seed_parts) -> list`; `to_pixel(frame, p_world) -> (uv | None, z, z_rendered | None)`; `visible(frame, p_world) -> dict(uv, visible, occluded, z)`; `draw_markers(rgb, marks, font=None) -> np.ndarray`; `ask(molmo, rgb, text, max_tokens=16) -> (text, dt)`; `parse_letter(text, used) -> str`; `parse_yesno(text) -> str`; `ask_vocab(molmo, rgb, used, prompt, vocab) -> dict(letter, raw, latency_s)`; `ask_yesno(molmo, rgb, letter, prompt) -> dict(answer, raw, latency_s)`.
- Produces (`priors.py`): `PRIOR_QUESTION` (verbatim), `SHAPE_QUESTION`, `SHAPE_CLASS_TO_BIN`, `ask_text(url, text, max_tokens=300) -> str`, `parse_pairs(text, vocab) -> list`, `parse_shapes(text, vocab) -> dict`, `LanguagePriors(url, cache_path)` with `pairs(vocab) -> set[tuple]`, `shape_classes(vocab) -> dict`, `shape_bin(name, vocab) -> str | None`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_agent_marked.py
import json, numpy as np, pytest
from cap_pilot.perception import CameraFrame, intrinsics
from cap_pilot.agent import marked, priors
from cap_pilot.agent.marked import (ask_vocab, ask_yesno, draw_markers, parse_letter, parse_yesno, shuffled_letters, stable_seed, to_pixel, visible, RADIUS, VOCAB, YESNO)
from cap_pilot.agent.priors import LanguagePriors, parse_pairs, parse_shapes, SHAPE_CLASS_TO_BIN


def _frame(W=64, H=48, depth=1.0):
    K = intrinsics(45.0, W, H)
    return CameraFrame("agentview", np.zeros((H, W, 3), np.uint8), np.full((H, W), depth, np.float32), None, K, np.eye(3), np.zeros(3))


def test_stable_seed_matches_primitive_formula():
    import zlib
    assert stable_seed("a", 1, "b") == (zlib.crc32("a|1|b".encode()) & 0x7FFFFFFF)
    assert shuffled_letters(3, "x", 0) == shuffled_letters(3, "x", 0) and sorted(shuffled_letters(4, "y")) == list("ABCD")


def test_to_pixel_outside_and_behind():
    fr = _frame()
    uv, z, zr = to_pixel(fr, [0.0, 0.0, 1.0])              # straight ahead: the image centre, depth 1.0 rendered
    assert uv == (32, 24) and z == pytest.approx(1.0) and zr == pytest.approx(1.0)
    assert to_pixel(fr, [0.0, 0.0, -1.0])[0] is None       # behind the camera
    assert to_pixel(fr, [5.0, 0.0, 1.0])[0] is None        # far outside the frame
    v = visible(fr, [0.0, 0.0, 1.5])                        # the rendered surface (1.0) is 0.5 m nearer: occluded
    assert v["visible"] is False and v["occluded"] is True and v["uv"] == (32, 24)
    assert visible(fr, [0.0, 0.0, 1.0])["visible"] is True and visible(fr, [5.0, 0.0, 1.0])["visible"] is False


def test_draw_markers_puts_a_white_disc():
    img = draw_markers(np.zeros((48, 64, 3), np.uint8), [((32, 24), "B")])
    assert img.shape == (48, 64, 3) and img[24, 32 + RADIUS - 5].tolist() == [255, 255, 255]     # inside the disc, clear of the letter and the outline
    assert img[24, 32 + RADIUS - 1].tolist() == [0, 0, 0] and img[24 - RADIUS - 3, 32].tolist() == [0, 0, 0]   # the 3 px black outline; outside the disc


def test_parsers():
    assert parse_letter("B", "ABC") == "B" and parse_letter("The tomato sauce is C.", "ABC") == "C" and parse_letter("none", "AB") == "none"
    assert parse_letter("D", "ABC") == "unparsed" and parse_letter("Neither of them.", "AB") == "none"
    assert parse_yesno("Yes.") == "yes" and parse_yesno(" no, it is ketchup") == "no" and parse_yesno("maybe") == "unparsed"


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError("bad status")


class _Molmo:
    url, model, timeout = "http://x/v1", "m", (1, 1)


def test_ask_vocab_and_yesno_use_the_verbatim_forms(monkeypatch):
    seen = []

    def fake_post(url, json=None, timeout=None):
        seen.append(json["messages"][0]["content"][0]["text"])
        return _Resp(200, {"choices": [{"message": {"content": "B"}}]})
    monkeypatch.setattr(marked.requests, "post", fake_post)
    r = ask_vocab(_Molmo(), np.zeros((8, 8, 3), np.uint8), "AB", "tomato sauce", "ketchup, tomato sauce")
    assert r["letter"] == "B" and seen[-1] == VOCAB.format(letters="A, B", prompt="tomato sauce", vocab="ketchup, tomato sauce")
    r2 = ask_yesno(_Molmo(), np.zeros((8, 8, 3), np.uint8), "A", "butter")
    assert r2["answer"] == "unparsed" and seen[-1] == YESNO.format(letter="A", prompt="butter")


def test_parse_pairs_and_shapes():
    vocab = ["alphabet soup", "cream cheese box", "ketchup", "tomato sauce"]
    assert parse_pairs("ketchup | tomato sauce | both condiments\ncream cheese | tomato sauce | x", vocab) == [("cream cheese box", "tomato sauce"), ("ketchup", "tomato sauce")]
    sh = parse_shapes("alphabet soup | can\ncream cheese box | flat box\nketchup | bottle\ntomato sauce | can or jar", vocab)
    assert sh == {"alphabet soup": "can", "cream cheese box": "flat box", "ketchup": "bottle", "tomato sauce": "can"}
    assert SHAPE_CLASS_TO_BIN["can"] == "medium" and SHAPE_CLASS_TO_BIN["bottle"] == "tall" and SHAPE_CLASS_TO_BIN["flat box"] == "flat"


def test_language_priors_cache(tmp_path, monkeypatch):
    calls = []

    def fake_ask(url, text, max_tokens=300):
        calls.append(text)
        return "ketchup | tomato sauce | condiments" if "pair" in text else "ketchup | bottle\ntomato sauce | can"
    monkeypatch.setattr(priors, "ask_text", fake_ask)
    lp = LanguagePriors("http://x/v1", str(tmp_path / "prior.json"))
    vocab = ["ketchup", "tomato sauce"]
    assert lp.pairs(vocab) == {("ketchup", "tomato sauce")} and lp.shape_bin("ketchup", vocab) == "tall" and lp.shape_bin("tomato sauce", vocab) == "medium"
    n = len(calls)
    lp2 = LanguagePriors("http://x/v1", str(tmp_path / "prior.json"))
    assert lp2.pairs(vocab) == {("ketchup", "tomato sauce")} and len(calls) == n       # served from the cache
    assert json.load(open(tmp_path / "prior.json"))["ketchup|tomato sauce"]["pairs_raw"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_marked.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `marked.py`**

```python
"""Marked questions to Molmo (spec Sections 3.4, 3.6, 3.8): candidates projected into a frame, lettered white discs, the vocab 'which' form and the yes/no
form, parsers. Moved from scripts/measure_marked_verify.py (check 3 of the identity-cues spike) so the agent and the spike share one definition."""
from __future__ import annotations
import base64, io, re, time, zlib
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFont
from cap_pilot.perception import project, PerceptionUnavailable

LETTERS = "ABCD"
SCALE = 2                     # the hybrid grounding's Molmo render: 1600 x 1024
RADIUS = 15                   # px of the marker disc on the 2x render (a can is ~120 px wide there)
OCCLUSION_M = 0.03            # a candidate whose projected pixel sees a surface more than this nearer than the candidate is occluded in that camera
WHICH = ("Some objects in this image are marked with white circles containing the letters {letters}. Which marked object is the {prompt}? "
         "Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
VOCAB = ("Some objects in this image are marked with white circles containing the letters {letters}. The objects on the table are grocery items from this list: {vocab}. "
         "Which marked object is the {prompt}? Answer with the letter only, or answer 'none' if none of the marked objects is the {prompt}.")
YESNO = "One object in this image is marked with a white circle containing the letter {letter}. Is the marked object the {prompt}? Answer yes or no."
_FONT = None


def stable_seed(*parts) -> int:
    """primitive.stable_seed's formula, repeated here so this module does not import the simulator stack."""
    return zlib.crc32("|".join(str(p) for p in parts).encode()) & 0x7FFFFFFF


def shuffled_letters(n: int, *seed_parts) -> list:
    letters = list(LETTERS[:n])
    np.random.default_rng(stable_seed(*seed_parts)).shuffle(letters)
    return letters


def _font():
    global _FONT
    if _FONT is None:
        try:
            _FONT = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
        except OSError:
            _FONT = ImageFont.load_default()
    return _FONT


def to_pixel(frame, p_world) -> tuple:
    """Pixel of a world point in the frame, its depth along the camera axis, and the rendered depth at that pixel (None outside the image or behind the camera)."""
    pc = (np.asarray(p_world, float) - np.asarray(frame.t, float)) @ np.asarray(frame.R_cv, float)
    if pc[2] <= 0.05:
        return None, float(pc[2]), None
    uv = project(pc[None, :], frame.K)[0]
    H, W = frame.depth.shape
    u, v = int(round(uv[0])), int(round(uv[1]))
    if not (0 <= u < W and 0 <= v < H):
        return None, float(pc[2]), None
    return (u, v), float(pc[2]), float(frame.depth[v, u])


def visible(frame, p_world) -> dict:
    uv, z, zr = to_pixel(frame, p_world)
    occluded = bool(uv is not None and zr is not None and z - zr > OCCLUSION_M)
    return {"uv": uv, "visible": bool(uv is not None and not occluded), "occluded": occluded, "z": z}


def draw_markers(rgb: np.ndarray, marks: list, font=None) -> np.ndarray:
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); d = ImageDraw.Draw(img); font = font or _font()
    for (u, v), letter in marks:
        d.ellipse([u - RADIUS, v - RADIUS, u + RADIUS, v + RADIUS], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        bb = d.textbbox((0, 0), letter, font=font); w, h = bb[2] - bb[0], bb[3] - bb[1]
        d.text((u - w / 2 - bb[0], v - h / 2 - bb[1]), letter, fill=(0, 0, 0), font=font)
    return np.asarray(img)


def ask(molmo, rgb: np.ndarray, text: str, max_tokens: int = 16) -> tuple:
    img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); buf = io.BytesIO(); img.save(buf, format="PNG")
    payload = {"model": molmo.model, "messages": [{"role": "user", "content": [{"type": "text", "text": text},
               {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
               "max_tokens": max_tokens, "temperature": 0.0, "stop": ["<|endoftext|>"]}
    t0 = time.time()
    try:
        r = requests.post(molmo.url + "/chat/completions", json=payload, timeout=molmo.timeout)
    except requests.RequestException as e:
        raise PerceptionUnavailable(f"Molmo at {molmo.url}: {e}") from e
    out = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or "" if r.status_code == 200 else ""
    return out, time.time() - t0


def parse_letter(text: str, used: str) -> str:
    m = re.search(r"\b([%s])\b" % used, text)
    if m:
        return m.group(1)
    return "none" if re.search(r"\bnone\b|\bneither\b|\bno marked\b", text, re.I) else "unparsed"


def parse_yesno(text: str) -> str:
    t = text.strip().lower()
    return "yes" if t.startswith("yes") else ("no" if t.startswith("no") else "unparsed")


def ask_vocab(molmo, rgb, used: str, prompt: str, vocab: str) -> dict:
    raw, dt = ask(molmo, rgb, VOCAB.format(letters=", ".join(used), prompt=prompt, vocab=vocab))
    return {"letter": parse_letter(raw, used), "raw": raw, "latency_s": dt}


def ask_yesno(molmo, rgb, letter: str, prompt: str) -> dict:
    raw, dt = ask(molmo, rgb, YESNO.format(letter=letter, prompt=prompt))
    return {"answer": parse_yesno(raw), "raw": raw, "latency_s": dt}
```

- [ ] **Step 4: Implement `priors.py`**

```python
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
    def __init__(self, url: str, cache_path: str):
        self.url, self.cache_path = url, cache_path
        self.cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}

    def _entry(self, vocab: list) -> dict:
        vocab = sorted(set(vocab)); key = "|".join(vocab)
        if key not in self.cache:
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
```

- [ ] **Step 5: Point the spike script at the module**

In `pilot/scripts/measure_marked_verify.py`, delete the local definitions of `SCALE`, `RADIUS`, `OCCLUSION_M`, `WHICH`, `VOCAB`, `YESNO`, `ask`, `parse_letter`, `parse_yesno`, `to_pixel`, `draw_markers` and add, after the other `cap_pilot` imports:

```python
from cap_pilot.agent.marked import ask, parse_letter, parse_yesno, to_pixel, draw_markers, SCALE, RADIUS, OCCLUSION_M, WHICH, VOCAB, YESNO  # noqa: E402
```

Keep `LETTERS`, `TRUTH_TOL_M`, `DOUBT_KINDS`, `verdict`, `select_rows` and `main` as they are; `main` builds its font with `ImageFont.truetype("DejaVuSans-Bold.ttf", 24)` and passes it to `draw_markers(fr.rgb, marks, font)`, which still accepts it.

Run: `pilot/run.sh python -c "import ast,sys; ast.parse(open('scripts/measure_marked_verify.py').read()); print('ok')"`
Expected: `ok`.

- [ ] **Step 6: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_marked.py -q`
Expected: 7 passed.

- [ ] **Step 7: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-4`

