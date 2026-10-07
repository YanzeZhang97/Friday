# Grounding Comparison (bias 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add ASPIRE's Molmo-pointing + SAM3-point-prompt grounding to the pilot's perception, measure offline on the 480 pilot states how much of the identity error (bias 2) it removes under seven conditions, and, if the pre-declared bar is met, measure it in the closed loop against a text-grounding baseline under the same executor.

**Architecture:** A `Grounder` object produces the per-camera `(mask, score, gap, dt)` tuples that `PoseEstimator.estimate_from_masks` already consumes; `TextGrounder` is today's path and `PointGrounder` is ASPIRE's (Molmo point, SAM3 `/segment_point`, a mask rule, a fallback rule, an optional 2x Molmo frame). A measurement module runs all conditions on shared, memoised server calls and logs one row per state and object; a pure statistics module turns the rows into rates, paired differences, confusion tables, a detector AUC, truth k per condition, a closed-loop projection and verdicts. Stage 2 wires the grounder into the harness through `run_online.py --grounding`.

**Tech Stack:** Python 3.12 (ASPIRE's `.venv-libero`, run through `pilot/run.sh`), numpy / pandas / scipy, requests, MuJoCo via LIBERO-PRO, SAM3 server (`pilot/serve_sam3.sh`, port 8114), Molmo2-8B on vLLM (`pilot/serve_molmo.sh`, port 8122), pytest (`pilot/run.sh pytest tests -q`; `PILOT_SLOW=1` for simulator tests).

**Spec:** `docs/superpowers/specs/2026-09-30-grounding-comparison-design.md`

## Global Constraints

- No git in `Friday/`: there are no commits; "commit" steps are replaced by ticking the box in `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md` (create it in Task 1) and running the pure suite.
- Everything runs through `pilot/run.sh python ...` / `pilot/run.sh pytest ...` from any directory; the script's cwd is `pilot/`, so output paths are `../outputs/pilot/...`. GPU for the simulator: `PILOT_GPU` (default 1). Molmo is on GPU 0, SAM3 on GPU 1; do not touch the uid-61000 SAM3/GraspNet processes on GPU 0.
- Truth (poses, `truth_xy`) is evaluation-only: nothing the grounders or the estimator read comes from it. The learner's name guard (`amodal._guard_names`) must keep rejecting fields containing "true"/"truth"/"err".
- Molmo prompt is exactly `"Point at {prompt}"` with `SceneConfig.prompts`; first returned point; parsing by ASPIRE's `aspire.sim.cap.integrations.vision.molmo._parse_points`. Decoding parameters as ASPIRE: `max_tokens 1024, temperature 0.0, stop ["<|endoftext|>"]`.
- Conditions and names (spec Section 2): `T`, `P` (max_score, text fallback, 1x), `P_whole` (largest, text, 1x), `P2x`, `P2x_whole` (2x Molmo frame), `P_strict`, `P2x_strict` (largest, no fallback). Grounder names for `--grounding`: `text, point, point_whole, point2x, point2x_whole, point_whole_strict, point2x_whole_strict`. Primary condition: `P_whole`.
- Landing rule: a centre within 30 mm of its own body lands on it; else the nearest other body within 30 mm; else `<nowhere>`. Gross: error above 30 mm (`GROSS_ERR_M`). Confusable prompts: scene 1 `alphabet_soup_1, tomato_sauce_1`; scene 2 those plus `butter_1`. Clean prompts: `cream_cheese_1` (both scenes), `ketchup_1, orange_juice_1, milk_1` (scene 2).
- Criteria (spec Section 4): C-1 on `P_whole`: wrong-body rate at most half of T's on every confusable prompt and at most 10% over all estimates of a scene. C-2: clean prompts at most T + 2 points; non-gross median error within 1 mm of T; bias along the camera within 2 mm of T per object. C-3 (reported): detector AUC at least 0.8. C-4 (stage 2): paired success difference point minus text with CI above 0 in each scene and the wrong-body failure share at most half of the text run's.
- Pre-declaration (`docs/capability-grounding-predeclaration.md`) is frozen before the first measurement run; deviations go into the results document, not into the pre-declaration.
- Masks are never stored in the rows; per-camera summaries (score, px, landing) are.

## Review Focus

Inputs the spec implies but no happy path exercises; each has a test in the owning task:

1. Molmo returns "There are none." or any text without a point: `parse_point` returns None; `PointGrounder` falls back to the text mask (`used="text_fallback"`) or yields no cloud (`used="none"`, strict), never raises. (Task 1, Task 2)
2. Molmo returns a point outside the image (Molmo2 coordinates up to 1000 map to x = W): the point is clipped to the frame so SAM3's point prompt gets a valid pixel, and `point_in_mask` returns False rather than indexing out of range. (Task 1)
3. SAM3's point prompt returns no masks (empty `masks_base64`, shape `(0, 0, 0)`): `segment_point` returns `[]` and the grounder falls back; a 500 from the server also returns `[]`. (Task 1, Task 2)
4. A 2x grounder used without 2x frames (a wiring mistake in the harness or the script): `PointGrounder.masks` raises `ValueError` instead of silently pointing on the 1x frame and reporting itself as 2x. (Task 2)
5. A condition with every estimate failed or a prompt never confusable (zero wrong-body in T): rates are 0 with a defined CI, `paired_diff` returns `point None` for an empty pairing, `detector` returns `auc None` when labels are all one class, and the C-1 "half of T" test treats T = 0 as satisfied only when the condition is also 0. (Task 4)

---

### Task 1: Pure grounding helpers, Molmo client, SAM3 point prompt

**Files:**
- Create: `pilot/cap_pilot/grounding.py`
- Modify: `pilot/cap_pilot/perception.py` (add `Sam3Client.segment_point` after `segment`, line ~252)
- Create: `pilot/tests/test_grounding.py`
- Create: `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`

**Interfaces:**
- Consumes: `cap_pilot.perception.best_result`, `PerceptionUnavailable`, `CameraFrame.points_world()`, `CameraFrame.depth`.
- Produces: `parse_point(text, W, H) -> tuple[int, int] | None`; `scale_point(xy, factor) -> tuple | None`; `choose_mask(results, rule) -> (mask | None, score, gap)`; `point_in_mask(mask, xy) -> bool | None`; `pixel_world(frame, xy) -> np.ndarray(3)`; `landing(xy, truth_xy, own, tol=0.03) -> str`; `PointAnswer(xy, raw, latency_s)`; `MolmoClient(url, model, timeout).alive() / .point(rgb, prompt) -> PointAnswer`; `Sam3Client.segment_point(rgb, xy) -> list[{"mask", "score"}]`; constants `MOLMO_URL`, `MOLMO_MODEL`, `RULES`, `FALLBACKS`.

- [ ] **Step 1: Create the progress ledger**

```markdown
# Grounding comparison: progress ledger

Spec: docs/superpowers/specs/2026-09-30-grounding-comparison-design.md. Plan: docs/superpowers/plans/2026-09-30-grounding-comparison.md.

## Tasks
- [ ] 1 pure helpers, Molmo client, segment_point
- [ ] 2 grounders in the estimator
- [ ] 3 measurement module and script, pre-declaration
- [ ] 4 statistics and report
- [ ] 5 stage 1 runs and results sections 1-4
- [ ] 6 closed-loop wiring
- [ ] 7 stage 2 runs, loop report, results, memory

## Rulings and deviations
(none yet)
```

- [ ] **Step 2: Write the failing tests**

`pilot/tests/test_grounding.py`:

```python
import base64
import numpy as np
import pytest


def test_parse_point_molmo2_molmo1_and_none():
    from cap_pilot.grounding import parse_point
    assert parse_point('<points coords="1 1 546 532">cream cheese box</points>', 800, 512) == (436, 272)
    assert parse_point('<point x="50.0" y="25.0">x</point>', 800, 512) == (400, 128)
    assert parse_point("There are none.", 800, 512) is None
    assert parse_point("", 800, 512) is None


def test_parse_point_clips_to_the_frame():
    from cap_pilot.grounding import parse_point
    assert parse_point('<points coords="1 1 1000 1000">x</points>', 800, 512) == (799, 511)


def test_scale_point_maps_a_2x_point_to_the_base_frame():
    from cap_pilot.grounding import scale_point
    assert scale_point((873, 1001), 2.0) == (436, 500)
    assert scale_point(None, 2.0) is None


def _results():
    big = np.zeros((8, 8), bool); big[1:7, 1:7] = True
    mid = np.zeros((8, 8), bool); mid[2:5, 2:5] = True
    tiny = np.zeros((8, 8), bool); tiny[3, 3] = True
    return [{"mask": tiny, "score": 0.9}, {"mask": big, "score": 0.6}, {"mask": mid, "score": 0.7}]


def test_choose_mask_rules_and_gap():
    from cap_pilot.grounding import choose_mask
    m, s, gap = choose_mask(_results(), "max_score")
    assert s == 0.9 and int(m.sum()) == 1 and abs(gap - 0.2) < 1e-9
    m, s, gap = choose_mask(_results(), "largest")
    assert s == 0.6 and int(m.sum()) == 36 and abs(gap - 0.2) < 1e-9       # gap is by score whatever the rule
    assert choose_mask([], "largest") == (None, 0.0, 0.0)
    with pytest.raises(ValueError):
        choose_mask(_results(), "biggest")


def test_point_in_mask_handles_edges_and_missing():
    from cap_pilot.grounding import point_in_mask
    m = np.zeros((4, 6), bool); m[2, 3] = True
    assert point_in_mask(m, (3, 2)) is True and point_in_mask(m, (0, 0)) is False
    assert point_in_mask(m, (6, 2)) is False and point_in_mask(m, (3, -1)) is False
    assert point_in_mask(None, (3, 2)) is None and point_in_mask(m, None) is None


def test_pixel_world_and_landing():
    from cap_pilot.perception import CameraFrame, intrinsics
    from cap_pilot.grounding import pixel_world, landing
    K = intrinsics(45.0, 64, 48); t = np.array([0.6, 0.0, 0.96])
    fr = CameraFrame("agentview", np.zeros((48, 64, 3), np.uint8), np.full((48, 64), 0.5, np.float32), None, K, np.eye(3), t)
    w = pixel_world(fr, (32, 24))                                           # the principal point: straight ahead
    assert np.allclose(w, t + np.array([0.0, 0.0, 0.5]), atol=1e-6)
    assert np.allclose(pixel_world(fr, (999, -5)), pixel_world(fr, (63, 0)))  # clipped
    truth = {"a": (0.0, 0.0), "b": (0.10, 0.0), "basket_1": (0.5, 0.5)}
    assert landing((0.01, 0.0), truth, "a") == "a"
    assert landing((0.09, 0.01), truth, "a") == "b"
    assert landing((0.3, 0.3), truth, "a") == "<nowhere>"
    assert landing(None, truth, "a") == "<none>"
    assert landing((0.02, 0.0), truth, "b", tol=0.03) == "a"              # own body first only when within tol


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def test_molmo_client_posts_aspire_payload_and_parses(monkeypatch):
    import cap_pilot.grounding as g
    seen = {}

    def post(url, json=None, timeout=None):
        seen["url"], seen["json"] = url, json
        return _Resp(200, {"choices": [{"message": {"content": '<points coords="1 1 500 500">alphabet soup</points>'}}]})
    monkeypatch.setattr(g.requests, "post", post)
    c = g.MolmoClient("http://127.0.0.1:8122/v1/")
    ans = c.point(np.zeros((512, 800, 3), np.uint8), "alphabet soup")
    assert seen["url"] == "http://127.0.0.1:8122/v1/chat/completions"
    msg = seen["json"]["messages"][0]["content"]
    assert msg[0] == {"type": "text", "text": "Point at alphabet soup"} and msg[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert seen["json"]["model"] == "allenai/Molmo2-8B" and seen["json"]["temperature"] == 0.0 and seen["json"]["max_tokens"] == 1024
    assert ans.xy == (400, 256) and "alphabet soup" in ans.raw and ans.latency_s >= 0.0


def test_molmo_client_none_answer_and_errors(monkeypatch):
    import cap_pilot.grounding as g
    from cap_pilot.perception import PerceptionUnavailable
    monkeypatch.setattr(g.requests, "post", lambda *a, **k: _Resp(200, {"choices": [{"message": {"content": "There are none."}}]}))
    ans = g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup")
    assert ans.xy is None and ans.raw == "There are none."
    monkeypatch.setattr(g.requests, "post", lambda *a, **k: _Resp(500, {}))
    assert g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup").xy is None

    def boom(*a, **k):
        raise g.requests.ConnectionError("down")
    monkeypatch.setattr(g.requests, "post", boom)
    with pytest.raises(PerceptionUnavailable):
        g.MolmoClient().point(np.zeros((8, 8, 3), np.uint8), "ketchup")


def test_sam3_segment_point_decodes_three_masks_and_empty(monkeypatch):
    import cap_pilot.perception as p
    masks = np.zeros((3, 4, 5), np.uint8); masks[0, 1, 1] = 1; masks[1, :2, :2] = 1; masks[2] = 1
    body = {"scores": [0.9, 0.7, 0.5], "masks_base64": base64.b64encode(masks.tobytes()).decode(), "masks_shape": [3, 4, 5], "masks_dtype": "uint8"}
    seen = {}

    def post(url, json=None, timeout=None):
        seen["url"], seen["json"] = url, json
        return _Resp(200, body)
    monkeypatch.setattr(p.requests, "post", post)
    out = p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1))
    assert seen["url"].endswith("/segment_point") and seen["json"]["point_coords"] == [2.0, 1.0]
    assert [r["score"] for r in out] == [0.9, 0.7, 0.5] and [int(r["mask"].sum()) for r in out] == [1, 4, 20] and out[0]["mask"].dtype == bool
    monkeypatch.setattr(p.requests, "post", lambda *a, **k: _Resp(200, {"scores": [], "masks_base64": "", "masks_shape": [0, 0, 0], "masks_dtype": "float32"}))
    assert p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1)) == []
    monkeypatch.setattr(p.requests, "post", lambda *a, **k: _Resp(500, {}))
    assert p.Sam3Client().segment_point(np.zeros((4, 5, 3), np.uint8), (2, 1)) == []
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding.py -q`
Expected: FAIL / ERROR with `ModuleNotFoundError: No module named 'cap_pilot.grounding'` and `AttributeError: 'Sam3Client' object has no attribute 'segment_point'`.

- [ ] **Step 4: Add `segment_point` to `Sam3Client`**

In `pilot/cap_pilot/perception.py`, directly after the `segment` method:

```python
    def segment_point(self, rgb: np.ndarray, xy) -> list:
        """SAM3's point prompt (ASPIRE's /segment_point): the three multimask outputs as [{"mask", "score"}], best score first; [] when none."""
        buf = io.BytesIO()
        Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB").save(buf, format="PNG")
        payload = {"image_base64": base64.b64encode(buf.getvalue()).decode("utf-8"), "point_coords": [float(xy[0]), float(xy[1])]}
        try:
            r = requests.post(self.url + "/segment_point", json=payload, timeout=self.timeout)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"SAM3 at {self.url}: {e}") from e
        if r.status_code != 200:
            return []
        d = r.json()
        shape = tuple(int(v) for v in (d.get("masks_shape") or (0, 0, 0)))
        if not d.get("masks_base64") or len(shape) != 3 or shape[0] == 0:
            return []
        masks = np.frombuffer(base64.b64decode(d["masks_base64"]), dtype=np.dtype(d.get("masks_dtype", "uint8"))).reshape(shape)
        return [{"mask": np.asarray(m).astype(bool), "score": float(s)} for m, s in zip(masks, d["scores"])]
```

- [ ] **Step 5: Write `grounding.py` (helpers and the Molmo client)**

```python
"""ASPIRE's VLM-pointing grounding beside the pilot's text-prompt grounding: Molmo points at the named object, SAM3 segments
at that pixel (get_object_3d_points_and_masks_from_language). Pure helpers first; the Molmo client and the grounders follow."""
from __future__ import annotations
import base64, io, time
from dataclasses import dataclass, field
import numpy as np
import requests
from PIL import Image
from cap_pilot.perception import PerceptionUnavailable, best_result

MOLMO_URL = "http://127.0.0.1:8122/v1"
MOLMO_MODEL = "allenai/Molmo2-8B"
RULES = ("max_score", "largest")
FALLBACKS = ("text", "none")


def parse_point(text: str, W: int, H: int):
    """ASPIRE's parsing (Molmo2 <points coords>, Molmo1 <point x y>, legacy, plain pairs), first point, as a pixel of a W x H image,
    clipped to the frame; None when the answer holds no point (e.g. "There are none.")."""
    from aspire.sim.cap.integrations.vision.molmo import _parse_points
    pts, norm = _parse_points(text or "")
    if not pts:
        return None
    x, y = pts[0]
    return (min(max(int(x / norm * W), 0), W - 1), min(max(int(y / norm * H), 0), H - 1))


def scale_point(xy, factor: float):
    """A point found in an image `factor` times larger than the base frame, mapped to the base frame."""
    return None if xy is None else (int(round(xy[0] / factor)), int(round(xy[1] / factor)))


def choose_mask(results: list, rule: str) -> tuple:
    """(mask, score, gap) from SAM3's point-prompt outputs. max_score: ASPIRE's choice; largest: the mask with most pixels, the
    whole object rather than a part. gap = best minus second score, by score, as for text masks."""
    if rule not in RULES:
        raise ValueError(f"unknown mask rule {rule!r}; one of {RULES}")
    if not results:
        return None, 0.0, 0.0
    by_score = sorted(results, key=lambda r: float(r["score"]), reverse=True)
    gap = float(by_score[0]["score"]) - (float(by_score[1]["score"]) if len(by_score) > 1 else 0.0)
    pick = by_score[0] if rule == "max_score" else max(results, key=lambda r: int(np.asarray(r["mask"], bool).sum()))
    return np.asarray(pick["mask"], dtype=bool), float(pick["score"]), gap


def point_in_mask(mask, xy):
    if mask is None or xy is None:
        return None
    x, y = int(xy[0]), int(xy[1]); H, W = mask.shape
    return bool(0 <= x < W and 0 <= y < H and mask[y, x])


def pixel_world(frame, xy) -> np.ndarray:
    """The world point under a pixel of a captured frame, through its depth image (clipped to the frame)."""
    H, W = frame.depth.shape
    x = min(max(int(xy[0]), 0), W - 1); y = min(max(int(xy[1]), 0), H - 1)
    return frame.points_world().reshape(H, W, 3)[y, x]


def landing(xy, truth_xy: dict, own: str, tol: float = 0.03) -> str:
    """Which body a planar point lies on: `own` when within tol of it, else the nearest other body within tol, else '<nowhere>'."""
    if xy is None:
        return "<none>"
    p = np.asarray(xy, float)[:2]
    d = {n: float(np.linalg.norm(p - np.asarray(t, float)[:2])) for n, t in truth_xy.items()}
    if own in d and d[own] < tol:
        return own
    n = min(d, key=d.get)
    return n if d[n] < tol else "<nowhere>"


@dataclass
class PointAnswer:
    xy: tuple | None
    raw: str
    latency_s: float


class MolmoClient:
    """ASPIRE's Molmo pointing call on the vLLM OpenAI endpoint: "Point at {prompt}", greedy, first point."""

    def __init__(self, url: str = MOLMO_URL, model: str = MOLMO_MODEL, timeout=(5.0, 120.0)):
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout

    def alive(self) -> bool:
        try:
            return requests.get(self.url + "/models", timeout=3.0).status_code == 200
        except requests.RequestException:
            return False

    def point(self, rgb, prompt: str) -> PointAnswer:
        img = Image.fromarray(np.asarray(rgb, dtype=np.uint8)).convert("RGB"); W, H = img.size
        buf = io.BytesIO(); img.save(buf, format="PNG")
        payload = {"model": self.model,
                   "messages": [{"role": "user", "content": [{"type": "text", "text": f"Point at {prompt}"},
                                                             {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")}}]}],
                   "max_tokens": 1024, "temperature": 0.0, "stop": ["<|endoftext|>"]}
        t0 = time.time()
        try:
            r = requests.post(self.url + "/chat/completions", json=payload, timeout=self.timeout)
        except requests.RequestException as e:
            raise PerceptionUnavailable(f"Molmo at {self.url}: {e}") from e
        text = ""
        if r.status_code == 200:
            text = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return PointAnswer(parse_point(text, W, H), text, time.time() - t0)
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding.py -q`
Expected: 9 passed.

- [ ] **Step 7: Run the whole pure suite and tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass (102 before this task plus 9). Tick task 1 in `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`.

---

### Task 2: Grounders in the estimator

**Files:**
- Modify: `pilot/cap_pilot/perception.py` (`ObjectEstimate` fields and `to_dict`; `PoseEstimator.__init__`, `masks`, `capture_views`, `estimate`, `estimate_with_fallback`; new `TextGrounder` class placed just before `PoseEstimator`)
- Modify: `pilot/cap_pilot/grounding.py` (append `CamGrounding`, `PointGrounder`, `GROUNDINGS`, `build_grounder`)
- Test: `pilot/tests/test_grounding.py` (append), `pilot/tests/test_perception.py` (append one test)

**Interfaces:**
- Consumes: Task 1 helpers; `PoseEstimator.estimate_from_masks(frames, name, masks, view)` where `masks = {cam: (mask | None, score, gap, dt)}`.
- Produces: `TextGrounder(sam3)` with `.name = "text"`, `.scale = 1`, `.masks(frames, prompt, frames_hi=None) -> {cam: (mask, score, gap, dt)}`, `.last: {cam: CamGrounding}`; `PointGrounder(molmo, sam3, rule="largest", fallback="text", scale=1)` with the same interface and `.name` in `GROUNDINGS`; `CamGrounding(used, point, point_hi, raw, latency_s, rule, n_masks, mask_scores, mask_px).to_dict()`; `GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict")`; `build_grounder(name, sam3, molmo=None)`; `PoseEstimator(scene, client, prompts=None, W=800, H=512, seed=0, grounder=None)` with `.grounder`, `capture_views(cams=CAMS, seg=False, scale=1)`, `estimate(names, view, frames=None, frames_hi=None)`, `estimate_with_fallback(names, view, frames=None, frames_hi=None)`; `ObjectEstimate.grounding: dict` (cam -> CamGrounding dict) serialised by `to_dict`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_grounding.py`:

```python
def _frames(W=64, H=48):
    from cap_pilot.perception import CameraFrame, intrinsics
    K = intrinsics(45.0, W, H); out = {}
    for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78]))):
        out[cam] = CameraFrame(cam, np.zeros((H, W, 3), np.uint8), np.full((H, W), 0.05, np.float32), None, K, np.eye(3), t)
    return out


class _FakeSam3:
    """Text masks: a 10x10 block at (10..20, 10..20) with score 0.3. Point masks: three nested blocks around the point."""
    def __init__(self, point_masks=True):
        self.point_masks, self.calls = point_masks, []

    def segment(self, rgb, prompt, cam=None):
        self.calls.append(("text", cam, prompt))
        m = np.zeros(rgb.shape[:2], bool); m[10:20, 10:20] = True
        return [{"mask": m, "score": 0.3, "box": [10, 10, 20, 20], "label": prompt}]

    def segment_point(self, rgb, xy):
        self.calls.append(("point", tuple(xy)))
        if not self.point_masks:
            return []
        H, W = rgb.shape[:2]; x, y = int(xy[0]), int(xy[1]); out = []
        for half, score in ((1, 0.9), (3, 0.7), (8, 0.5)):
            m = np.zeros((H, W), bool); m[max(y - half, 0):y + half + 1, max(x - half, 0):x + half + 1] = True
            out.append({"mask": m, "score": score})
        return out


class _FakeMolmo:
    def __init__(self, answers):
        self.answers, self.seen = dict(answers), []       # prompt -> (xy or None, raw)

    def point(self, rgb, prompt):
        from cap_pilot.grounding import PointAnswer
        self.seen.append((rgb.shape, prompt)); xy, raw = self.answers[prompt]
        return PointAnswer(xy, raw, 0.01)


def test_text_grounder_matches_best_result_and_records():
    from cap_pilot.perception import TextGrounder
    sam = _FakeSam3(); g = TextGrounder(sam); fr = _frames()
    out = g.masks(fr, "alphabet soup")
    assert set(out) == set(fr) and out["agentview"][1] == 0.3 and int(out["agentview"][0].sum()) == 100
    assert g.name == "text" and g.scale == 1 and g.last["agentview"].used == "text"
    assert [c[0] for c in sam.calls] == ["text", "text"]


def test_point_grounder_rules_fallbacks_and_names():
    from cap_pilot.grounding import PointGrounder
    fr = _frames()
    molmo = _FakeMolmo({"alphabet soup": ((30, 24), '<points coords="1 1 469 500">alphabet soup</points>'), "ketchup": (None, "There are none.")})
    g = PointGrounder(molmo, _FakeSam3(), rule="max_score", fallback="text")
    out = g.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 9 and out["agentview"][1] == 0.9 and g.last["agentview"].used == "point"
    assert g.last["agentview"].point == (30, 24) and g.last["agentview"].point_hi is None and g.last["agentview"].mask_px == [9, 49, 289]
    g = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text")
    out = g.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 289 and out["agentview"][1] == 0.5 and g.name == "point_whole"
    # no point: text fallback (ASPIRE) or no cloud (strict)
    out = g.masks(fr, "ketchup")
    assert int(out["agentview"][0].sum()) == 100 and g.last["agentview"].used == "text_fallback" and g.last["agentview"].raw == "There are none."
    gs = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="none")
    out = gs.masks(fr, "ketchup")
    assert out["agentview"][0] is None and out["agentview"][1] == 0.0 and gs.last["agentview"].used == "none" and gs.name == "point_whole_strict"
    # a point but no point mask: same fallbacks
    g2 = PointGrounder(molmo, _FakeSam3(point_masks=False), rule="largest", fallback="text")
    out = g2.masks(fr, "alphabet soup")
    assert int(out["agentview"][0].sum()) == 100 and g2.last["agentview"].used == "text_fallback" and g2.last["agentview"].n_masks == 0
    d = g2.last["agentview"].to_dict()
    assert d["used"] == "text_fallback" and d["point"] == [30, 24] and d["rule"] == "largest"


def test_point_grounder_2x_scales_the_point_and_needs_hi_frames():
    from cap_pilot.grounding import PointGrounder
    fr, hi = _frames(), _frames(128, 96)
    molmo = _FakeMolmo({"alphabet soup": ((61, 49), "<points ...>")})
    g = PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text", scale=2)
    assert g.name == "point2x_whole"
    out = g.masks(fr, "alphabet soup", frames_hi=hi)
    assert molmo.seen[0][0] == (96, 128, 3)                                # Molmo saw the 2x frame
    assert g.last["agentview"].point_hi == (61, 49) and g.last["agentview"].point == (30, 24)
    assert out["agentview"][0].shape == (48, 64)                            # SAM3 worked on the 1x frame
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup")


def test_build_grounder_names():
    from cap_pilot.grounding import build_grounder, GROUNDINGS, PointGrounder
    from cap_pilot.perception import TextGrounder
    sam, molmo = _FakeSam3(), _FakeMolmo({})
    assert isinstance(build_grounder("text", sam), TextGrounder)
    for name in GROUNDINGS:
        g = build_grounder(name, sam, molmo)
        assert g.name == name
    g = build_grounder("point2x_whole_strict", sam, molmo)
    assert isinstance(g, PointGrounder) and (g.rule, g.fallback, g.scale) == ("largest", "none", 2)
    with pytest.raises(ValueError):
        build_grounder("point", sam, None)                                  # a point grounder needs a Molmo client
    with pytest.raises(ValueError):
        build_grounder("laser", sam, molmo)


def test_estimator_uses_its_grounder_and_serialises_grounding():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding import PointGrounder
    fr = _frames()
    molmo = _FakeMolmo({"alphabet soup": ((30, 24), "<points ...>")})
    est = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48,
                        grounder=PointGrounder(molmo, _FakeSam3(), rule="largest", fallback="text"))
    e = est.estimate(["alphabet_soup_1"], "multiview", frames=fr)["alphabet_soup_1"]
    assert not e.failed and e.grounding["agentview"]["used"] == "point" and e.grounding["agentview"]["point"] == [30, 24]
    assert e.to_dict()["grounding"]["robot0_eye_in_hand"]["rule"] == "largest"
    est2 = PoseEstimator(scene=None, client=_FakeSam3(), prompts={"alphabet_soup_1": "alphabet soup"}, W=64, H=48)
    e2 = est2.estimate(["alphabet_soup_1"], "multiview", frames=fr)["alphabet_soup_1"]
    assert est2.grounder.name == "text" and e2.grounding["agentview"]["used"] == "text"
```

Append to `pilot/tests/test_perception.py`:

```python
def test_estimate_from_masks_without_grounder_call_has_empty_grounding():
    from cap_pilot.perception import PoseEstimator, CameraFrame, intrinsics
    K = intrinsics(45.0, 64, 48)
    frames = {cam: CameraFrame(cam, np.zeros((48, 64, 3), np.uint8), np.full((48, 64), 0.05, np.float32), None, K, np.eye(3), t)
              for cam, t in (("agentview", np.array([0.6, 0.0, 0.96])), ("robot0_eye_in_hand", np.array([0.05, 0.0, 0.78])))}
    masks = {cam: (np.ones((48, 64), bool), 0.5, 0.1, 0.0) for cam in frames}
    est = PoseEstimator(scene=None, client=None).estimate_from_masks(frames, "alphabet_soup_1", masks, "multiview")
    assert est.grounding == {} and est.to_dict()["grounding"] == {}
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q`
Expected: the new tests FAIL with `ImportError: cannot import name 'TextGrounder'` / `cannot import name 'PointGrounder'`; the old perception tests still pass.

- [ ] **Step 3: Change `ObjectEstimate` and add `TextGrounder` in `perception.py`**

In the `ObjectEstimate` dataclass add, after `corr_info`:

```python
    grounding: dict = field(default_factory=dict)   # per camera: how the mask was obtained (grounding.CamGrounding.to_dict())
```

and in `to_dict` add `"grounding": self.grounding` to the returned dict (after `"corr_info": self.corr_info`).

Insert before `class PoseEstimator:`:

```python
@dataclass
class CamGrounding:
    """How one camera's mask was obtained. used: text | point | text_fallback (no point or no point mask) | none (strict: no cloud)."""
    used: str
    point: tuple | None = None       # pixel in the 1x frame handed to SAM3
    point_hi: tuple | None = None    # pixel in the Molmo frame when that frame was larger
    raw: str = ""                    # Molmo's answer text
    latency_s: float = 0.0
    rule: str | None = None
    n_masks: int = 0
    mask_scores: list = field(default_factory=list)
    mask_px: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"used": self.used, "point": None if self.point is None else [int(self.point[0]), int(self.point[1])],
                "point_hi": None if self.point_hi is None else [int(self.point_hi[0]), int(self.point_hi[1])], "raw": self.raw,
                "latency_s": float(self.latency_s), "rule": self.rule, "n_masks": int(self.n_masks),
                "mask_scores": [float(s) for s in self.mask_scores], "mask_px": [int(p) for p in self.mask_px]}


class TextGrounder:
    """Today's grounding: SAM3 text prompt, maximum-score result (ASPIRE's fallback path)."""
    name, scale = "text", 1

    def __init__(self, sam3):
        self.sam3, self.last = sam3, {}

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
        out, self.last = {}, {}
        for cam, fr in frames.items():
            t0 = time.time()
            mask, score, gap = best_result(self.sam3.segment(fr.rgb, prompt, cam=cam))
            dt = time.time() - t0
            out[cam] = (mask, score, gap, dt)
            self.last[cam] = CamGrounding("text", latency_s=dt)
        return out
```

Change `PoseEstimator`:

```python
    def __init__(self, scene, client, prompts: dict | None = None, W: int = 800, H: int = 512, seed: int = 0, grounder=None):
        if prompts is None:
            prompts = getattr(getattr(scene, "config", None), "prompts", PROMPTS)
        self.scene, self.client, self.prompts, self.W, self.H = scene, client, dict(prompts), W, H
        self.rng = np.random.default_rng(seed)
        self.grounder = grounder if grounder is not None else TextGrounder(client)

    def capture_views(self, cams=CAMS, seg: bool = False, scale: int = 1) -> dict:
        return {c: capture(self.scene, c, self.W * scale, self.H * scale, seg) for c in cams}

    def masks(self, frames: dict, name: str, frames_hi: dict | None = None) -> dict:
        return self.grounder.masks(frames, self.prompts[name], frames_hi)
```

In `estimate_from_masks`, right after `est.cam_xyz = {...}`, add:

```python
        est.grounding = {cam: g.to_dict() for cam, g in getattr(self.grounder, "last", {}).items()}
```

Replace `estimate` and `estimate_with_fallback`:

```python
    def _frames_hi(self, frames_hi):
        scale = int(getattr(self.grounder, "scale", 1))
        return frames_hi if (frames_hi is not None or scale <= 1) else self.capture_views(seg=False, scale=scale)

    def estimate(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
        frames = frames or self.capture_views(seg=False)
        frames_hi = self._frames_hi(frames_hi)
        return {n: self.estimate_from_masks(frames, n, self.masks(frames, n, frames_hi), view) for n in names}

    def estimate_with_fallback(self, names, view: str = "multiview", frames: dict | None = None, frames_hi: dict | None = None) -> dict:
        """Per object: the configured view, then the other views in VIEWS order, until one succeeds."""
        frames = frames or self.capture_views(seg=False)
        frames_hi = self._frames_hi(frames_hi)
        order = [view] + [v for v in VIEWS if v != view]
        out = {}
        for n in names:
            masks = self.masks(frames, n, frames_hi)
            e = None
            for v in order:
                e = self.estimate_from_masks(frames, n, masks, v)
                if not e.failed:
                    break
            out[n] = e
        return out
```

Note `estimate_from_masks` is called repeatedly with the same `masks` in the fallback loop; `self.grounder.last` is unchanged between those calls, so `grounding` stays consistent.

- [ ] **Step 4: Append `PointGrounder`, `GROUNDINGS` and `build_grounder` to `grounding.py`**

Change the import line at the top of `grounding.py` to `from cap_pilot.perception import PerceptionUnavailable, best_result, CamGrounding, TextGrounder` and append:

```python
class PointGrounder:
    """ASPIRE's grounding: Molmo points at the object in each camera, SAM3 segments at the point. `rule` picks among SAM3's three
    masks; `fallback` is ASPIRE's (`text`: that camera's text mask when there is no point or no point mask) or `none` (strict:
    that camera contributes no cloud); `scale` > 1 hands Molmo a larger render of the same view and maps the point back."""

    def __init__(self, molmo, sam3, rule: str = "largest", fallback: str = "text", scale: int = 1):
        if rule not in RULES or fallback not in FALLBACKS or int(scale) < 1:
            raise ValueError(f"rule {rule!r}, fallback {fallback!r}, scale {scale!r}")
        self.molmo, self.sam3, self.rule, self.fallback, self.scale = molmo, sam3, rule, fallback, int(scale)
        self.last = {}

    @property
    def name(self) -> str:
        return "point" + ("" if self.scale == 1 else f"{self.scale}x") + ("_whole" if self.rule == "largest" else "") + ("_strict" if self.fallback == "none" else "")

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> dict:
        if self.scale > 1 and not frames_hi:
            raise ValueError(f"{self.name} needs frames_hi rendered at {self.scale}x")
        out, self.last = {}, {}
        for cam, fr in frames.items():
            t0 = time.time()
            src = frames_hi[cam] if self.scale > 1 else fr
            ans = self.molmo.point(src.rgb, prompt)
            factor = src.rgb.shape[1] / fr.rgb.shape[1]
            xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)
            info = CamGrounding("none", point=xy, point_hi=(ans.xy if self.scale > 1 else None), raw=ans.raw, rule=self.rule)
            results = self.sam3.segment_point(fr.rgb, xy) if xy is not None else []
            if results:
                mask, score, gap = choose_mask(results, self.rule)
                info.used, info.n_masks = "point", len(results)
                info.mask_scores = [float(r["score"]) for r in results]
                info.mask_px = [int(np.asarray(r["mask"], bool).sum()) for r in results]
            elif self.fallback == "text":
                mask, score, gap = best_result(self.sam3.segment(fr.rgb, prompt, cam=cam))
                info.used = "text_fallback"
            else:
                mask, score, gap = None, 0.0, 0.0
            info.latency_s = time.time() - t0
            out[cam] = (mask, score, gap, info.latency_s)
            self.last[cam] = info
        return out


GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict")
_POINT_SPECS = {"point": ("max_score", "text", 1), "point_whole": ("largest", "text", 1), "point2x": ("max_score", "text", 2),
                "point2x_whole": ("largest", "text", 2), "point_whole_strict": ("largest", "none", 1), "point2x_whole_strict": ("largest", "none", 2)}


def build_grounder(name: str, sam3, molmo=None):
    """A grounder by its run name (`--grounding`)."""
    if name == "text":
        return TextGrounder(sam3)
    if name not in _POINT_SPECS:
        raise ValueError(f"unknown grounding {name!r}; one of {GROUNDINGS}")
    if molmo is None:
        raise ValueError(f"grounding {name!r} needs a Molmo client")
    rule, fallback, scale = _POINT_SPECS[name]
    return PointGrounder(molmo, sam3, rule=rule, fallback=fallback, scale=scale)
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py -q`
Expected: all pass (9 + 5 new in test_grounding, 1 new in test_perception).

- [ ] **Step 6: Run the whole pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 2.

---

### Task 3: Measurement module, script, pre-declaration

**Files:**
- Create: `pilot/cap_pilot/grounding_measure.py`
- Create: `pilot/scripts/measure_grounding.py`
- Create: `docs/capability-grounding-predeclaration.md`
- Test: `pilot/tests/test_grounding_measure.py`

**Interfaces:**
- Consumes: Task 2 grounders and `PoseEstimator(... grounder=...)`, `estimate_from_masks`; `cap_pilot.harness.perturb_layout(layout, k, home_q, config)`; `cap_pilot.layouts.load`, `load_specs`; `cap_pilot.amodal.shape_features`; `cap_pilot.perception.principal_camera`, `capture`; `SceneConfig.ordered`, `.prompts`, `.movable`.
- Produces: `CONDITIONS: dict[str, tuple]`; `Memo(sam3, molmo)` with `.segment`, `.segment_point`, `.point`, `.clear()`, `.n_calls`; `grounders_for(memo, with_2x=True) -> dict[str, grounder]`; `mask_landing(frame, mask, truth_xy, own) -> str`; `condition_summary(e, obj, truth_xy, table_top) -> dict`; `measure_state(est, grounders, frames, frames_hi, working, prompts, truth_xy, table_top, meta) -> list[dict]` (one row per object); rows in `grounding.jsonl` with keys `layout_id, parent_id, k, scene, target, obj, prompt, truth_xy, cams, conditions`.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_grounding_measure.py`:

```python
import numpy as np
from tests.test_grounding import _frames, _FakeSam3, _FakeMolmo


def test_memo_shares_calls_between_conditions():
    from cap_pilot.grounding_measure import Memo
    sam, molmo = _FakeSam3(), _FakeMolmo({"alphabet soup": ((30, 24), "<points ...>")})
    memo = Memo(sam, molmo); rgb = np.zeros((48, 64, 3), np.uint8)
    a = memo.segment(rgb, "alphabet soup", cam="agentview"); b = memo.segment(rgb, "alphabet soup", cam="agentview")
    assert a is b and len(sam.calls) == 1
    p1 = memo.point(rgb, "alphabet soup"); p2 = memo.point(rgb, "alphabet soup")
    assert p1 is p2 and len(molmo.seen) == 1
    memo.segment_point(rgb, (30, 24)); memo.segment_point(rgb, (30, 24)); memo.segment_point(rgb, (31, 24))
    assert len([c for c in sam.calls if c[0] == "point"]) == 2 and memo.n_calls == {"segment": 1, "point": 1, "segment_point": 2}
    memo.clear(); memo.segment(rgb, "alphabet soup", cam="agentview")
    assert len([c for c in sam.calls if c[0] == "text"]) == 2


def test_grounders_for_builds_the_declared_conditions():
    from cap_pilot.grounding_measure import grounders_for, CONDITIONS, Memo
    gs = grounders_for(Memo(_FakeSam3(), _FakeMolmo({})))
    assert set(gs) == set(CONDITIONS) == {"T", "P", "P_whole", "P2x", "P2x_whole", "P_strict", "P2x_strict"}
    assert gs["T"].name == "text" and gs["P_whole"].name == "point_whole" and gs["P2x_strict"].name == "point2x_whole_strict" and gs["P"].name == "point"
    assert set(grounders_for(Memo(_FakeSam3(), _FakeMolmo({})), with_2x=False)) == {"T", "P", "P_whole", "P_strict"}


def test_measure_state_rows_cover_conditions_cams_and_truth():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import Memo, grounders_for, measure_state
    fr, hi = _frames(), _frames(128, 96)
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45), "tomato_sauce_1": (0.1, 0.0, 0.45), "basket_1": (0.5, 0.5, 0.45)}
    molmo = _FakeMolmo({"alphabet soup": ((32, 24), "<points ...>"), "tomato sauce": (None, "There are none.")})
    memo = Memo(_FakeSam3(), molmo); est = PoseEstimator(scene=None, client=memo, prompts={"alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce"}, W=64, H=48)
    rows = measure_state(est, grounders_for(memo), fr, hi, ["alphabet_soup_1", "tomato_sauce_1"], est.prompts, truth, table_top=0.4,
                         meta={"layout_id": "L-000A", "parent_id": "L-000", "k": 0, "scene": "scene1", "target": "alphabet_soup_1"})
    assert [r["obj"] for r in rows] == ["alphabet_soup_1", "tomato_sauce_1"] and rows[0]["layout_id"] == "L-000A" and rows[0]["prompt"] == "alphabet soup"
    assert set(rows[0]["conditions"]) == {"T", "P", "P_whole", "P2x", "P2x_whole", "P_strict", "P2x_strict"}
    c = rows[0]["conditions"]["P_whole"]
    assert set(c) >= {"failed", "reason", "center", "extent", "n_points", "merge_mode", "err_xy", "err_norm", "landing", "bias_d", "k_true", "shape", "grounding"}
    assert c["failed"] is False and c["landing"] in ("alphabet_soup_1", "tomato_sauce_1", "<nowhere>") and c["grounding"]["agentview"]["used"] == "point"
    assert rows[0]["truth_xy"]["basket_1"] == [0.5, 0.5]
    cam = rows[0]["cams"]["agentview"]
    assert set(cam) >= {"text", "molmo_1x", "molmo_2x", "point_masks_1x", "point_masks_2x", "point_in_text_mask_1x"}
    assert cam["text"]["score"] == 0.3 and cam["text"]["px"] == 100 and cam["molmo_1x"]["point"] == [32, 24] and cam["point_masks_1x"]["px"] == [9, 49, 289]
    assert cam["point_in_text_mask_1x"] is False                               # (32, 24) is outside the 10..20 block
    # the object Molmo cannot find: strict conditions fail, ASPIRE fallback conditions carry the text mask
    t = rows[1]["conditions"]
    assert t["P_strict"]["failed"] is True and t["P_strict"]["reason"] == "no_mask" and t["P_strict"]["landing"] == "<none>"
    assert t["P"]["failed"] is False and t["P"]["grounding"]["agentview"]["used"] == "text_fallback"
    assert rows[1]["cams"]["agentview"]["molmo_1x"]["point"] is None and rows[1]["cams"]["agentview"]["point_masks_1x"] is None
    # shared calls: one text mask per camera and prompt, one 1x and one 2x point per camera and prompt
    assert memo.n_calls["segment"] == 4 and memo.n_calls["point"] == 8


def test_condition_summary_reports_error_landing_and_bias():
    from cap_pilot.perception import PoseEstimator
    from cap_pilot.grounding_measure import condition_summary
    fr = _frames()
    masks = {cam: (np.ones((48, 64), bool), 0.5, 0.1, 0.0) for cam in fr}
    e = PoseEstimator(scene=None, client=None).estimate_from_masks(fr, "alphabet_soup_1", masks, "multiview")
    truth = {"alphabet_soup_1": (e.center[0] + 0.01, e.center[1], 0.45), "tomato_sauce_1": (e.center[0] + 0.5, e.center[1], 0.45)}
    d = condition_summary(e, "alphabet_soup_1", truth, table_top=0.4)
    assert abs(d["err_norm"] - 0.01) < 1e-6 and d["landing"] == "alphabet_soup_1" and d["shape"]["D"] > 0 and d["k_true"] is not None
    assert abs(abs(d["bias_d"]) - abs(np.dot(np.array(d["err_xy"]), np.array(d["shape"]["d_xy"])))) < 1e-9
    e.failed, e.reason = True, "no_mask"
    f = condition_summary(e, "alphabet_soup_1", truth, table_top=0.4)
    assert f["failed"] is True and f["landing"] == "<none>" and f["err_norm"] is None and f["shape"] is None
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding_measure.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.grounding_measure'`.

- [ ] **Step 3: Write `grounding_measure.py`**

```python
"""Offline grounding comparison (design Section 2): every condition on the same frames through shared, memoised server calls."""
from __future__ import annotations
import numpy as np
from cap_pilot.perception import TextGrounder, principal_camera
from cap_pilot.grounding import PointGrounder, pixel_world, landing
from cap_pilot.amodal import shape_features

CONDITIONS = {"T": ("text",), "P": ("max_score", "text", 1), "P_whole": ("largest", "text", 1), "P2x": ("max_score", "text", 2),
              "P2x_whole": ("largest", "text", 2), "P_strict": ("largest", "none", 1), "P2x_strict": ("largest", "none", 2)}


class Memo:
    """Per-state memo in front of the SAM3 and Molmo clients: one text mask per (image, prompt), one point per (image, prompt),
    one point-prompt call per (image, pixel). Keys use the identity of the frame's rgb array, so clear() per state."""

    def __init__(self, sam3, molmo):
        self.sam3, self.molmo = sam3, molmo
        self.clear()

    def clear(self):
        self._seg, self._pt, self._segp = {}, {}, {}
        self.n_calls = {"segment": 0, "point": 0, "segment_point": 0}

    def segment(self, rgb, prompt, cam=None):
        key = (id(rgb), prompt)
        if key not in self._seg:
            self._seg[key] = self.sam3.segment(rgb, prompt, cam=cam); self.n_calls["segment"] += 1
        return self._seg[key]

    def point(self, rgb, prompt):
        key = (id(rgb), prompt)
        if key not in self._pt:
            self._pt[key] = self.molmo.point(rgb, prompt); self.n_calls["point"] += 1
        return self._pt[key]

    def segment_point(self, rgb, xy):
        key = (id(rgb), int(xy[0]), int(xy[1]))
        if key not in self._segp:
            self._segp[key] = self.sam3.segment_point(rgb, xy); self.n_calls["segment_point"] += 1
        return self._segp[key]


def grounders_for(memo: Memo, with_2x: bool = True) -> dict:
    out = {}
    for name, spec in CONDITIONS.items():
        if spec[0] == "text":
            out[name] = TextGrounder(memo)
        elif with_2x or spec[2] == 1:
            out[name] = PointGrounder(memo, memo, rule=spec[0], fallback=spec[1], scale=spec[2])
    return out


def mask_landing(frame, mask, truth_xy: dict, own: str) -> str:
    """The body under a mask: the median world point of its pixels, landed."""
    if mask is None or not np.any(mask):
        return "<none>"
    pts = frame.points_world()[np.asarray(mask, bool).ravel()]
    return landing(np.median(pts[:, :2], axis=0), truth_xy, own)


def condition_summary(e, obj: str, truth_xy: dict, table_top: float) -> dict:
    d = {"failed": bool(e.failed), "reason": e.reason, "center": None, "extent": None, "n_points": int(e.n_points), "merge_mode": e.merge_mode,
         "scores": {k: float(v) for k, v in e.scores.items()}, "mask_px": {k: int(v) for k, v in e.mask_px.items()}, "grounding": dict(e.grounding),
         "err_xy": None, "err_norm": None, "landing": "<none>", "bias_d": None, "k_true": None, "shape": None}
    if e.failed or e.center is None:
        return d
    c = np.asarray(e.center, float); true = np.asarray(truth_xy[obj], float)
    err = c[:2] - true[:2]
    d.update({"center": [float(v) for v in c], "extent": None if e.extent is None else [float(v) for v in e.extent],
              "err_xy": [float(err[0]), float(err[1])], "err_norm": float(np.hypot(*err)), "landing": landing(c[:2], truth_xy, obj)})
    if e.points is not None and len(e.points) and e.cam_xyz:
        cam = principal_camera(e)
        sh = shape_features(e.points, c, e.cam_xyz[cam], cam, table_top)
        d["shape"] = sh.to_dict()
        d["bias_d"] = float(err @ np.asarray(sh.d_xy, float))
        d["k_true"] = float(d["bias_d"] / sh.D) if sh.D > 1e-9 else None
    return d


def _cam_details(frames, frames_hi, memo: Memo, cam: str, prompt: str, obj: str, truth_xy: dict) -> dict:
    """Agent-visible per-camera outcomes of the shared calls, plus their truth landings (evaluation only)."""
    fr = frames[cam]
    text = memo.segment(fr.rgb, prompt, cam=cam)
    best = max(text, key=lambda r: r["score"]) if text else None
    out = {"text": {"score": (float(best["score"]) if best else 0.0), "px": (int(np.asarray(best["mask"], bool).sum()) if best else 0),
                    "landing": mask_landing(fr, (np.asarray(best["mask"], bool) if best else None), truth_xy, obj)}}
    for tag, src in (("1x", fr), ("2x", frames_hi[cam] if frames_hi else None)):
        if src is None:
            out[f"molmo_{tag}"] = None; out[f"point_masks_{tag}"] = None; continue
        ans = memo.point(src.rgb, prompt)
        factor = src.rgb.shape[1] / fr.rgb.shape[1]
        xy = ans.xy if factor == 1 else (None if ans.xy is None else (int(round(ans.xy[0] / factor)), int(round(ans.xy[1] / factor))))
        out[f"molmo_{tag}"] = {"point": (None if xy is None else [int(xy[0]), int(xy[1])]), "point_src": (None if ans.xy is None else [int(ans.xy[0]), int(ans.xy[1])]),
                               "raw": ans.raw, "latency_s": float(ans.latency_s),
                               "landing": ("<none>" if xy is None else landing(pixel_world(fr, xy)[:2], truth_xy, obj))}
        res = memo.segment_point(fr.rgb, xy) if xy is not None else None
        out[f"point_masks_{tag}"] = None if res is None else {"scores": [float(r["score"]) for r in res], "px": [int(np.asarray(r["mask"], bool).sum()) for r in res],
                                                               "landing": [mask_landing(fr, r["mask"], truth_xy, obj) for r in res]}
    xy1 = (out["molmo_1x"] or {}).get("point")
    out["point_in_text_mask_1x"] = None if (best is None or xy1 is None) else bool(np.asarray(best["mask"], bool)[xy1[1], xy1[0]])
    return out


def measure_state(est, grounders: dict, frames: dict, frames_hi: dict | None, working, prompts: dict, truth_xy: dict, table_top: float, meta: dict) -> list:
    """One row per working object: per-camera shared outcomes and every condition's estimate against the truth."""
    memo = est.client
    rows = []
    for obj in working:
        prompt = prompts[obj]
        row = {**meta, "obj": obj, "prompt": prompt, "truth_xy": {n: [float(t[0]), float(t[1])] for n, t in truth_xy.items()}, "cams": {}, "conditions": {}}
        for name, g in grounders.items():
            if getattr(g, "scale", 1) > 1 and frames_hi is None:
                continue
            masks = g.masks(frames, prompt, frames_hi)
            est.grounder = g                                     # so the estimate records this condition's grounding, not the default grounder's
            e = est.estimate_from_masks(frames, obj, masks, "multiview")
            row["conditions"][name] = condition_summary(e, obj, truth_xy, table_top)
        for cam in frames:
            row["cams"][cam] = _cam_details(frames, frames_hi, memo, cam, prompt, obj, truth_xy)
        rows.append(row)
    return rows
```

`measure_state` takes the memo from `est.client`, so the script constructs `PoseEstimator(scene, memo)`; the `estimate_from_masks` path never calls the client itself.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding_measure.py -q`
Expected: 4 passed. (If `point_in_text_mask_1x` disagrees, check the fake's text block: rows 10..20 / cols 10..20, point (32, 24) is outside.)

- [ ] **Step 5: Write the script**

`pilot/scripts/measure_grounding.py`:

```python
"""Offline grounding comparison on the pilot states (design Section 2).
Usage: pilot/run.sh python scripts/measure_grounding.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/grounding_scene1
       pilot/run.sh python scripts/measure_grounding.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/grounding_scene2"""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import Writer, perturb_layout  # noqa: E402
from cap_pilot.perception import PoseEstimator, Sam3Client, PerceptionUnavailable  # noqa: E402
from cap_pilot.grounding import MolmoClient, MOLMO_URL  # noqa: E402
from cap_pilot.grounding_measure import Memo, grounders_for, measure_state, CONDITIONS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _hash(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="scene1", choices=sorted(SCENES)); ap.add_argument("--layouts-from", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--perturbations", type=int, default=3); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--no-2x", action="store_true")
    ap.add_argument("--sam3-url", default="http://127.0.0.1:8114"); ap.add_argument("--molmo-url", default=MOLMO_URL)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    sam3, molmo = Sam3Client(a.sam3_url), MolmoClient(a.molmo_url)
    if not sam3.alive():
        raise PerceptionUnavailable(f"SAM3 not reachable at {a.sam3_url}; pilot/serve_sam3.sh start")
    if not molmo.alive():
        raise PerceptionUnavailable(f"Molmo not reachable at {a.molmo_url}; pilot/serve_molmo.sh start")
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg)
    memo = Memo(sam3, molmo); est = PoseEstimator(scene, memo); grounders = grounders_for(memo, with_2x=not a.no_2x)
    lays = load(os.path.join(a.layouts_from, "layouts.json"))
    jobs = [(l, k) for l in lays for k in range(a.perturbations)][: (a.limit or None)]
    json.dump({"scene": a.scene, "layouts_from": os.path.abspath(a.layouts_from), "n_states": len(jobs), "prompts": cfg.prompts, "W": est.W, "H": est.H,
               "with_2x": not a.no_2x, "conditions": {k: list(v) for k, v in CONDITIONS.items() if k in grounders}, "sam3": a.sam3_url, "molmo": a.molmo_url,
               "molmo_model": molmo.model, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
               "code": {f: _hash(os.path.join(HERE, "..", "cap_pilot", f)) for f in ("perception.py", "grounding.py", "grounding_measure.py", "harness.py", "scene.py")}},
              open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    w = Writer(os.path.join(a.out, "grounding.jsonl")); t0 = time.time()
    for i, (l, k) in enumerate(jobs):
        poses, robot_q, _ = perturb_layout(l, k, scene.home_q, cfg)
        chk = scene.set_layout(poses, robot_q=robot_q)
        if not chk.ok:
            w.write({"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "invalid": True, "message": chk.message}); continue
        truth = {n: p[0] for n, p in scene.world_state().poses.items() if n in cfg.movable}
        memo.clear()
        frames = est.capture_views(seg=False); frames_hi = None if a.no_2x else est.capture_views(seg=False, scale=2)
        working = list(cfg.ordered((l.target, *l.neighbors)))
        rows = measure_state(est, grounders, frames, frames_hi, working, cfg.prompts, truth, scene.table_top,
                             {"layout_id": l.layout_id, "parent_id": l.parent_id, "k": k, "scene": a.scene, "target": l.target})
        for r in rows:
            w.write(r)
        summ = ", ".join(f"{r['obj'][:6]}:" + "/".join(("ok" if r["conditions"][c]["landing"] == r["obj"] else r["conditions"][c]["landing"][:5]) for c in ("T", "P_whole")) for r in rows)
        print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} calls={memo.n_calls} {summ}", flush=True)
    w.close(); scene.close(); print("done", a.out)


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Smoke the script on two states per scene (servers up)**

Run: `pilot/serve_sam3.sh status && pilot/serve_molmo.sh status` (both up), then
`pilot/run.sh python scripts/measure_grounding.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/g_smoke1 --limit 2` and the same with `--scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out .../g_smoke2 --limit 2`.
Expected: two progress lines each, `calls={'segment': 6, 'point': 12, 'segment_point': <= 12}`, `grounding.jsonl` with 6 rows per scene, every row with 7 conditions. Then `python3 -c "import json; r=[json.loads(l) for l in open('.../g_smoke1/grounding.jsonl')]; print({c: r[0]['conditions'][c]['landing'] for c in r[0]['conditions']})"` prints a body name or `<nowhere>` per condition.

- [ ] **Step 7: Write the pre-declaration**

`docs/capability-grounding-predeclaration.md`:

```markdown
# Grounding comparison (bias 2): pre-declaration

Frozen 2026-09-30 before the first measurement run. Design: [2026-09-30-grounding-comparison-design.md](superpowers/specs/2026-09-30-grounding-comparison-design.md). Question: how much of the identity error of ASPIRE's text-prompted SAM3 grounding (bias 2) does ASPIRE's own Molmo-pointing path remove, offline on the pilot states and then in the closed loop.

## States, frames, calls

Scene 1: the 336 states of `outputs/pilot/transfer_v2` (112 layouts x 3 perturbations, `perturb_layout`); scene 2: the 144 states of `outputs/pilot/transfer_scene2` (48 x 3). Robot at home. Frames: agentview and wrist at 800 x 512 (SAM3, depth) and at 1600 x 1024 (Molmo only, 2x conditions). Prompts: the task's own words (`SceneConfig.prompts`); Molmo prompt "Point at {prompt}", first point. Working objects per state: target and its two neighbours, in scene order. Servers: SAM3 on 8114 (GPU 1), Molmo2-8B on vLLM 0.15.0 at 8122 (GPU 0; `pilot/serve_molmo.sh`, context 8192, one image per request, video disabled).

## Conditions

| condition | Molmo image | mask rule | fallback |
| --- | --- | --- | --- |
| T | - | text prompt, max score (the pilot so far) | - |
| P | 800 x 512 | point, max score (ASPIRE) | text |
| P_whole (primary) | 800 x 512 | point, largest of the three masks | text |
| P2x | 1600 x 1024 | point, max score | text |
| P2x_whole | 1600 x 1024 | point, largest | text |
| P_strict, P2x_strict | as above | largest | none (a camera without a point gives no cloud; none in both cameras is a failed estimate) |
| A (reported) | does Molmo's 1x point fall inside T's mask | | |

## Metrics

Per scene, prompt and condition: wrong-body rate (centre within 30 mm of another body), no-body rate, gross rate (> 30 mm from the own body), failed rate, non-gross median error, bias along the camera direction and truth k per object, duplicate-claim rate (two prompts on one body in a state). Parent-level bootstrap CIs; paired differences by estimate. A's AUC for T's wrong-body estimates. Projection: each condition's wrong-body rates substituted into the 2026-09-30 failure attribution of `x_priv` and `o_binned_s0`.

Confusable prompts: scene 1 alphabet soup, tomato sauce; scene 2 alphabet soup, tomato sauce, butter. Clean prompts: cream cheese box (both), ketchup, orange juice, milk (scene 2).

## Criteria

- **C-1 (identity, P_whole)**: on every confusable prompt the wrong-body rate is at most half of T's, and over all estimates of a scene at most 10%. Reported for P, P2x, P2x_whole and the strict variants as exploratory.
- **C-2 (no harm, P_whole vs T)**: clean prompts at most T + 2 points; non-gross median error within 1 mm of T's per scene; bias along the camera direction within 2 mm of T's per object.
- **C-3 (detector, reported)**: A's AUC at least 0.8.
- **C-4 (closed loop, stage 2, gated on C-1 for P_whole or one exploratory variant)**: paired success difference point minus text by call has its CI above 0 in each scene, and the share of failures with a target or neighbour on the wrong body is at most half of the text run's. Runs: `x_text_binned_frozen` vs `x_point_binned_frozen` (scene 2, `o_binned_s0` table frozen), `o_text_binned_s0` vs `o_point_binned_s0` (scene 1, binned learning online), executor M-v4, order seed 0.

Report: `outputs/pilot/grounding_report.{md,json}`; stage 2: `outputs/pilot/grounding_loop_report.{md,json}`.
```

- [ ] **Step 8: Run the pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 3; note in the ledger the smoke outputs' call counts.

---

### Task 4: Statistics and report

**Files:**
- Create: `pilot/cap_pilot/grounding_stats.py`
- Create: `pilot/scripts/analyze_grounding.py`
- Test: `pilot/tests/test_grounding_stats.py`

**Interfaces:**
- Consumes: rows of `grounding.jsonl` (Task 3 schema); `cap_pilot.perception_stats.cluster_bootstrap_mean(values, groups, n_boot, seed) -> (mean, lo, hi)` and `auc(scores, labels)`; `cap_pilot.amodal_stats._rows(path)`; run directories with `perception.jsonl` and `calls.jsonl` for `attribute_calls`.
- Produces: `load_rows(path) -> list[dict]`; `to_frame(rows) -> pd.DataFrame` (one row per state, object, condition; columns `scene, layout_id, parent_id, k, obj, prompt, target, cond, failed, err_norm, landing, wrong_body, nowhere, gross, bias_d, k_true, n_points, merge_mode`); `rate(df, col, n_boot=500, seed=0) -> {"point", "ci", "n"}`; `rates_table(df) -> {scene: {obj: {cond: {...}}}}`; `paired_diff(df, cond_a, cond_b, col, scene=None, obj=None) -> {"point", "ci", "n"}`; `confusion(df, scene, cond) -> {obj: {landing: int}}`; `duplicate_claims(df, scene, cond) -> {"rate", "n_states"}`; `detector(rows, cam="agentview") -> {"auc_outside", "n", "n_wrong"}`; `truth_k_by_object(df, cond) -> {obj: {"k_median", "n"}}`; `attribute_calls(run_dir) -> dict`; `projection(att, r_text, r_cond) -> float`; `report(rows_by_scene, attributions) -> dict`; `verdicts(rep) -> dict`; `render_markdown(rep) -> str`; constants `CONFUSABLE`, `CLEAN`, `PRIMARY = "P_whole"`.

- [ ] **Step 1: Write the failing tests**

`pilot/tests/test_grounding_stats.py`:

```python
import json
import numpy as np
import pytest


def _row(scene, lay, k, obj, target, conds, truth=None, cams=None):
    return {"scene": scene, "layout_id": f"{lay}A", "parent_id": lay, "k": k, "target": target, "obj": obj, "prompt": obj.replace("_1", "").replace("_", " "),
            "truth_xy": truth or {}, "cams": cams or {}, "conditions": conds}


def _cond(landing, err=0.005, failed=False, bias_d=None, k_true=None):
    return {"failed": failed, "reason": "no_mask" if failed else "", "center": None if failed else [0.0, 0.0, 0.45], "extent": None, "n_points": 0 if failed else 500,
            "merge_mode": "union", "scores": {}, "mask_px": {}, "grounding": {}, "err_xy": None if failed else [err, 0.0], "err_norm": None if failed else err,
            "landing": landing, "bias_d": bias_d, "k_true": k_true, "shape": None if k_true is None else {"D": 0.06}}


def _rows():
    rows = []
    for i in range(6):                                                   # scene 1: 6 states, cheese right everywhere; soup wrong in T for 4 states, in P_whole for 1
        rows.append(_row("scene1", f"L{i:03d}", 0, "cream_cheese_1", "cream_cheese_1", {"T": _cond("cream_cheese_1", 0.001), "P_whole": _cond("cream_cheese_1", 0.0012)}))
        t_land = "tomato_sauce_1" if i < 4 else "alphabet_soup_1"; p_land = "tomato_sauce_1" if i < 1 else "alphabet_soup_1"
        rows.append(_row("scene1", f"L{i:03d}", 0, "alphabet_soup_1", "cream_cheese_1",
                         {"T": _cond(t_land, 0.013, bias_d=0.012, k_true=0.2), "P_whole": _cond(p_land, 0.012, bias_d=0.011, k_true=0.18)},
                         cams={"agentview": {"point_in_text_mask_1x": (t_land == "alphabet_soup_1")}}))
        rows.append(_row("scene1", f"L{i:03d}", 0, "tomato_sauce_1", "cream_cheese_1",
                         {"T": _cond("tomato_sauce_1", 0.013), "P_whole": _cond("<nowhere>", 0.05) if i == 5 else _cond("tomato_sauce_1", 0.012)}))
    rows[-1]["conditions"]["P_strict"] = _cond("<none>", failed=True)
    return rows


def test_to_frame_and_rates():
    from cap_pilot.grounding_stats import to_frame, rate, rates_table
    df = to_frame(_rows())
    assert set(df["cond"]) == {"T", "P_whole", "P_strict"} and len(df[df["cond"] == "T"]) == 18
    soup_T = df[(df["obj"] == "alphabet_soup_1") & (df["cond"] == "T")]
    assert soup_T["wrong_body"].sum() == 4 and soup_T["gross"].sum() == 0
    r = rate(soup_T, "wrong_body")
    assert abs(r["point"] - 4 / 6) < 1e-9 and r["n"] == 6 and r["ci"][0] <= r["point"] <= r["ci"][1]
    tab = rates_table(df)
    assert abs(tab["scene1"]["alphabet_soup_1"]["P_whole"]["wrong_body"]["point"] - 1 / 6) < 1e-9
    assert abs(tab["scene1"]["tomato_sauce_1"]["P_whole"]["nowhere"]["point"] - 1 / 6) < 1e-9 and tab["scene1"]["tomato_sauce_1"]["P_whole"]["gross"]["point"] > 0
    assert tab["scene1"]["tomato_sauce_1"]["P_strict"]["failed"]["point"] == 1.0 and tab["scene1"]["tomato_sauce_1"]["P_strict"]["n"] == 1
    assert tab["scene1"]["cream_cheese_1"]["T"]["median_err"] == pytest.approx(0.001) and tab["scene1"]["alphabet_soup_1"]["T"]["bias_d_median"] == pytest.approx(0.012)
    # a never-wrong prompt: rate 0 with a defined CI
    cheese = df[(df["obj"] == "cream_cheese_1") & (df["cond"] == "T")]
    r0 = rate(cheese, "wrong_body"); assert r0["point"] == 0.0 and r0["ci"] == [0.0, 0.0]


def test_paired_diff_confusion_duplicates():
    from cap_pilot.grounding_stats import to_frame, paired_diff, confusion, duplicate_claims
    df = to_frame(_rows())
    d = paired_diff(df, "T", "P_whole", "wrong_body", scene="scene1", obj="alphabet_soup_1")
    assert abs(d["point"] - (-3 / 6)) < 1e-9 and d["n"] == 6
    assert paired_diff(df, "T", "P_strict", "wrong_body", scene="scene1", obj="alphabet_soup_1")["point"] is None
    c = confusion(df, "scene1", "T")
    assert c["alphabet_soup_1"] == {"tomato_sauce_1": 4, "alphabet_soup_1": 2} and c["cream_cheese_1"] == {"cream_cheese_1": 6}
    dup = duplicate_claims(df, "scene1", "T")
    assert dup["n_states"] == 6 and abs(dup["rate"] - 4 / 6) < 1e-9             # soup on the tomato can while tomato sauce is on it too
    assert abs(duplicate_claims(df, "scene1", "P_whole")["rate"] - 1 / 6) < 1e-9


def test_detector_and_truth_k():
    from cap_pilot.grounding_stats import to_frame, detector, truth_k_by_object
    rows = _rows()
    det = detector(rows)
    assert det["n"] == 6 and det["n_wrong"] == 4 and det["auc_outside"] == 1.0    # outside the mask exactly when T was wrong
    for r in rows:
        if r["obj"] == "alphabet_soup_1":
            r["cams"]["agentview"]["point_in_text_mask_1x"] = True
    assert detector(rows)["auc_outside"] == 0.5
    for r in rows:
        if r["obj"] == "alphabet_soup_1":
            r["conditions"]["T"]["landing"] = "alphabet_soup_1"
    assert detector(rows)["auc_outside"] is None                                     # one class only
    tk = truth_k_by_object(to_frame(_rows()), "T")
    assert tk["alphabet_soup_1"]["k_median"] == pytest.approx(0.2) and tk["alphabet_soup_1"]["n"] == 6 and "cream_cheese_1" not in tk


def test_attribute_calls_and_projection(tmp_path):
    from cap_pilot.grounding_stats import attribute_calls, projection
    per = [{"tag": "L-0-est0", "layout_id": "L", "k": 0, "estimates": {"a": {"center": [0.0, 0.0, 0.4]}, "b": {"center": [0.2, 0.0, 0.4]}}},
           {"tag": "L-0-prep_o1-1", "layout_id": "L", "k": 0, "estimates": {"a": {"center": [0.0, 0.0, 0.4]}, "b": {"center": [0.0, 0.0, 0.4]}}}]
    calls = [{"call_id": "L-0-direct-0", "layout_id": "L", "k": 0, "plan": "direct", "call_index": 0, "obj": "a", "success": True, "failure_stage": None,
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}},
             {"call_id": "L-0-prep_o1-0", "layout_id": "L", "k": 0, "plan": "prep_o1", "call_index": 0, "obj": "b", "success": False, "failure_stage": "lift",
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}},
             {"call_id": "L-0-prep_o1-1", "layout_id": "L", "k": 0, "plan": "prep_o1", "call_index": 1, "obj": "a", "success": False, "failure_stage": "grasp_plan",
              "pre_poses": {"a": [[0.0, 0.0, 0.4], [1, 0, 0, 0]], "b": [[0.2, 0.0, 0.4], [1, 0, 0, 0]]}}]
    (tmp_path / "perception.jsonl").write_text("\n".join(json.dumps(p) for p in per) + "\n")
    (tmp_path / "calls.jsonl").write_text("\n".join(json.dumps(c) for c in calls) + "\n")
    att = attribute_calls(str(tmp_path))
    # all three targets were estimated on their own body (c3 plans on the re-estimate tagged with its call id, where b sits on a: a neighbour error)
    assert att == {"n_calls": 3, "n_fail": 2, "fail_target_wrong": 0, "fail_nb_wrong": 1, "fail_all_right": 1, "success": pytest.approx(1 / 3), "success_target_ok": pytest.approx(1 / 3)}
    att2 = {"n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}
    assert projection(att2, r_text=0.5, r_cond=0.25) == pytest.approx(0.6 + 0.30 * 0.5 * 0.9)
    assert projection(att2, r_text=0.0, r_cond=0.0) == pytest.approx(0.6)


def test_report_verdicts_and_markdown():
    from cap_pilot.grounding_stats import report, verdicts, render_markdown
    rows = _rows()
    rep = report({"scene1": rows}, attributions={"o_binned_s0": {"scene": "scene1", "n_calls": 100, "n_fail": 40, "fail_target_wrong": 30, "fail_nb_wrong": 5, "fail_all_right": 5, "success": 0.6, "success_target_ok": 0.9}})
    v = verdicts(rep)
    # C-1 on P_whole: alphabet soup 1/6 <= half of 4/6 (yes); tomato sauce T 0 and P_whole 0 wrong-body (yes); overall 1/18 <= 10% (yes)
    assert v["C-1"]["holds"] is True
    # C-2: cheese 0 <= 0 + 0.02; median err |0.0012 - 0.001| within 1 mm (per scene medians over non-gross); bias within 2 mm
    assert v["C-2"]["holds"] is True and v["C-3"]["auc"] == 1.0 and v["C-3"]["holds"] is True
    rows[0]["conditions"]["P_whole"]["landing"] = "alphabet_soup_1"                # the cheese estimate now lands on the can in P_whole
    v2 = verdicts(report({"scene1": rows}, attributions={}))
    assert v2["C-2"]["holds"] is False
    md = render_markdown(rep)
    assert "P_whole" in md and "alphabet_soup_1" in md and "C-1" in md and "projection" in md.lower()
    # the zero-T-wrong case: a condition with wrong-body > 0 where T has 0 fails the half-of-T test
    rows3 = _rows()
    for r in rows3:
        if r["obj"] == "tomato_sauce_1":
            r["conditions"]["P_whole"]["landing"] = "alphabet_soup_1"
    assert verdicts(report({"scene1": rows3}, attributions={}))["C-1"]["holds"] is False
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'cap_pilot.grounding_stats'`.

- [ ] **Step 3: Write `grounding_stats.py`**

```python
"""Pure statistics for the grounding comparison (design Section 4): rates with parent-cluster CIs, paired differences, confusion
tables, duplicate claims, the agreement detector, truth k per condition, the closed-loop projection, verdicts and markdown."""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from cap_pilot.perception_stats import cluster_bootstrap_mean, auc
from cap_pilot.amodal_stats import _rows

GROSS_M = 0.03
PRIMARY = "P_whole"
CONFUSABLE = {"scene1": ("alphabet_soup_1", "tomato_sauce_1"), "scene2": ("alphabet_soup_1", "tomato_sauce_1", "butter_1")}
CLEAN = {"scene1": ("cream_cheese_1",), "scene2": ("cream_cheese_1", "ketchup_1", "orange_juice_1", "milk_1")}
RATE_COLS = ("wrong_body", "nowhere", "gross", "failed")


def load_rows(path: str) -> list:
    return [r for r in _rows(path) if not r.get("invalid")]


def to_frame(rows: list) -> pd.DataFrame:
    out = []
    for r in rows:
        for cond, c in r["conditions"].items():
            failed = bool(c["failed"]); land = c["landing"]
            out.append({"scene": r["scene"], "layout_id": r["layout_id"], "parent_id": r["parent_id"], "k": r["k"], "obj": r["obj"], "prompt": r["prompt"],
                        "target": r.get("target") == r["obj"], "cond": cond, "failed": failed, "err_norm": c["err_norm"], "landing": land,
                        "wrong_body": (not failed) and land not in (r["obj"], "<nowhere>", "<none>"), "nowhere": (not failed) and land == "<nowhere>",
                        "gross": failed or (c["err_norm"] is not None and c["err_norm"] > GROSS_M), "bias_d": c.get("bias_d"), "k_true": c.get("k_true"),
                        "n_points": c.get("n_points"), "merge_mode": c.get("merge_mode")})
    return pd.DataFrame(out)


def rate(df: pd.DataFrame, col: str, n_boot: int = 500, seed: int = 0) -> dict:
    if df.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    mean, lo, hi = cluster_bootstrap_mean(df[col].astype(float).values, df["parent_id"].values, n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(df))}


def rates_table(df: pd.DataFrame) -> dict:
    tab = {}
    for (scene, obj, cond), g in df.groupby(["scene", "obj", "cond"]):
        ok = g[~g["gross"]]
        entry = {c: rate(g, c) for c in RATE_COLS}
        entry.update({"n": int(len(g)), "median_err": (float(ok["err_norm"].median()) if len(ok) else None),
                      "bias_d_median": (float(ok["bias_d"].dropna().median()) if ok["bias_d"].notna().any() else None)})
        tab.setdefault(scene, {}).setdefault(obj, {})[cond] = entry
    return tab


def paired_diff(df: pd.DataFrame, cond_a: str, cond_b: str, col: str, scene: str | None = None, obj: str | None = None, n_boot: int = 500, seed: int = 0) -> dict:
    sel = df if scene is None else df[df["scene"] == scene]
    sel = sel if obj is None else sel[sel["obj"] == obj]
    key = ["layout_id", "k", "obj"]
    a = sel[sel["cond"] == cond_a][key + ["parent_id", col]]; b = sel[sel["cond"] == cond_b][key + [col]]
    m = a.merge(b, on=key, suffixes=("_a", "_b"))
    if m.empty:
        return {"point": None, "ci": [None, None], "n": 0}
    d = m[f"{col}_b"].astype(float) - m[f"{col}_a"].astype(float)
    mean, lo, hi = cluster_bootstrap_mean(d.values, m["parent_id"].values, n_boot, seed)
    return {"point": mean, "ci": [lo, hi], "n": int(len(d))}


def confusion(df: pd.DataFrame, scene: str, cond: str) -> dict:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond)]
    return {obj: {str(k): int(v) for k, v in g["landing"].value_counts().items()} for obj, g in sel.groupby("obj")}


def duplicate_claims(df: pd.DataFrame, scene: str, cond: str) -> dict:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond) & (~df["failed"]) & (~df["landing"].str.startswith("<"))]
    states = df[(df["scene"] == scene) & (df["cond"] == cond)].groupby(["layout_id", "k"]).ngroups
    dup = sum(1 for _, g in sel.groupby(["layout_id", "k"]) if g["landing"].duplicated().any())
    return {"rate": (dup / states if states else None), "n_states": int(states)}


def detector(rows: list, cam: str = "agentview") -> dict:
    """A: does Molmo's 1x point fall outside T's mask, as a score for 'T landed on the wrong body'."""
    scores, labels = [], []
    for r in rows:
        t = r["conditions"].get("T"); inside = (r.get("cams", {}).get(cam) or {}).get("point_in_text_mask_1x")
        if t is None or t["failed"] or inside is None:
            continue
        scores.append(0.0 if inside else 1.0); labels.append(t["landing"] not in (r["obj"], "<nowhere>", "<none>"))
    return {"auc_outside": auc(scores, labels), "n": len(labels), "n_wrong": int(sum(labels))}


def truth_k_by_object(df: pd.DataFrame, cond: str) -> dict:
    sel = df[(df["cond"] == cond) & (~df["gross"]) & df["k_true"].notna()]
    return {obj: {"k_median": float(g["k_true"].median()), "n": int(len(g))} for obj, g in sel.groupby("obj")}


def _landing_of(center, name, truth, tol=GROSS_M):
    c = np.asarray(center, float)[:2]; d = {b: float(np.linalg.norm(c - np.asarray(p[0], float)[:2])) for b, p in truth.items()}
    if d.get(name, 9.0) < tol:
        return "ok"
    near = min(d, key=d.get)
    return "other" if d[near] < tol else "nowhere"


def attribute_calls(run_dir: str) -> dict:
    """Per call of a closed-loop run: was the target's estimate on its body, were the neighbours' (est0 for first calls, the re-estimate
    tagged with the call id otherwise); outcome shares. The 2026-09-30 analysis, formalised."""
    per = {p["tag"]: p for p in _rows(os.path.join(run_dir, "perception.jsonl"))}
    calls = _rows(os.path.join(run_dir, "calls.jsonl"))
    n = n_fail = f_tw = f_nb = f_ok = 0; ok_calls = ok_succ = 0
    for c in calls:
        p = per.get(f"{c['layout_id']}-{c['k']}-est0") if c["call_index"] == 0 else per.get(c["call_id"])
        if p is None:
            continue
        n += 1; truth = c["pre_poses"]; est = p["estimates"]; tgt = c["obj"]
        e = est.get(tgt)
        tcat = "failed" if (e is None or e.get("center") is None) else _landing_of(e["center"], tgt, truth)
        nb_bad = any((e2 is None or e2.get("center") is None or _landing_of(e2["center"], nm, truth) != "ok") for nm, e2 in est.items() if nm != tgt)
        if tcat == "ok":
            ok_calls += 1; ok_succ += bool(c["success"])
        if c["success"]:
            continue
        n_fail += 1
        if tcat != "ok":
            f_tw += 1
        elif nb_bad:
            f_nb += 1
        else:
            f_ok += 1
    return {"n_calls": n, "n_fail": n_fail, "fail_target_wrong": f_tw, "fail_nb_wrong": f_nb, "fail_all_right": f_ok,
            "success": (1.0 - n_fail / n) if n else None, "success_target_ok": (ok_succ / ok_calls) if ok_calls else None}


def projection(att: dict, r_text: float, r_cond: float) -> float:
    """Closed-loop success if the target-wrong failures fell in proportion to the wrong-body rate and recovered at the target-right success rate."""
    removed = 0.0 if r_text <= 0 else max(0.0, 1.0 - r_cond / r_text)
    return float(att["success"] + att["fail_target_wrong"] / att["n_calls"] * removed * att["success_target_ok"])


def _scene_wrong_rate(df: pd.DataFrame, scene: str, cond: str) -> float | None:
    sel = df[(df["scene"] == scene) & (df["cond"] == cond)]
    return float(sel["wrong_body"].mean()) if len(sel) else None


def report(rows_by_scene: dict, attributions: dict) -> dict:
    rows = [r for rs in rows_by_scene.values() for r in rs]
    df = to_frame(rows)
    conds = sorted(df["cond"].unique())
    rep = {"n_rows": int(len(rows)), "conditions": conds, "rates": rates_table(df), "scene_wrong_rate": {}, "pairs": {}, "confusion": {}, "duplicates": {}, "detector": {}, "truth_k": {}, "projection": {}}
    for scene, rs in rows_by_scene.items():
        rep["scene_wrong_rate"][scene] = {c: _scene_wrong_rate(df, scene, c) for c in conds}
        rep["pairs"][scene] = {obj: {c: paired_diff(df, "T", c, "wrong_body", scene, obj) for c in conds if c != "T"} for obj in sorted(df[df["scene"] == scene]["obj"].unique())}
        rep["confusion"][scene] = {c: confusion(df, scene, c) for c in conds}
        rep["duplicates"][scene] = {c: duplicate_claims(df, scene, c) for c in conds}
        rep["detector"][scene] = detector(rs)
        rep["truth_k"][scene] = {c: truth_k_by_object(df[df["scene"] == scene], c) for c in conds}
    for run, att in attributions.items():
        scene = att["scene"]
        rep["projection"][run] = {"now": att["success"], **{c: projection(att, rep["scene_wrong_rate"][scene]["T"], rep["scene_wrong_rate"][scene][c]) for c in conds if c != "T" and rep["scene_wrong_rate"][scene].get("T") is not None}}
    return rep


def verdicts(rep: dict) -> dict:
    df_rates = rep["rates"]
    c1 = {"holds": True, "detail": {}}
    for scene, objs in CONFUSABLE.items():
        if scene not in df_rates:
            continue
        for obj in objs:
            t = df_rates[scene].get(obj, {}).get("T", {}).get("wrong_body", {}).get("point"); p = df_rates[scene].get(obj, {}).get(PRIMARY, {}).get("wrong_body", {}).get("point")
            ok = (t is not None and p is not None) and (p <= 0.5 * t if t > 0 else p == 0.0)
            c1["detail"][f"{scene}/{obj}"] = {"T": t, PRIMARY: p, "ok": ok}; c1["holds"] &= ok
        overall = rep["scene_wrong_rate"][scene].get(PRIMARY)
        c1["detail"][f"{scene}/all"] = {"wrong_body": overall, "ok": overall is not None and overall <= 0.10}; c1["holds"] &= bool(c1["detail"][f"{scene}/all"]["ok"])
    c2 = {"holds": True, "detail": {}}
    for scene, objs in CLEAN.items():
        if scene not in df_rates:
            continue
        for obj in objs:
            t = df_rates[scene].get(obj, {}).get("T", {}).get("wrong_body", {}).get("point"); p = df_rates[scene].get(obj, {}).get(PRIMARY, {}).get("wrong_body", {}).get("point")
            ok = t is not None and p is not None and p <= t + 0.02
            c2["detail"][f"{scene}/{obj}/wrong_body"] = {"T": t, PRIMARY: p, "ok": ok}; c2["holds"] &= ok
        for obj, conds in df_rates[scene].items():
            mt, mp = conds.get("T", {}).get("median_err"), conds.get(PRIMARY, {}).get("median_err")
            bt, bp = conds.get("T", {}).get("bias_d_median"), conds.get(PRIMARY, {}).get("bias_d_median")
            ok_err = mt is None or mp is None or abs(mp - mt) <= 0.001
            ok_bias = bt is None or bp is None or abs(bp - bt) <= 0.002
            c2["detail"][f"{scene}/{obj}/geometry"] = {"median_err_T": mt, "median_err_P": mp, "bias_T": bt, "bias_P": bp, "ok": ok_err and ok_bias}; c2["holds"] &= (ok_err and ok_bias)
    aucs = [d["auc_outside"] for d in rep["detector"].values() if d.get("auc_outside") is not None]
    a = min(aucs) if aucs else None
    return {"C-1": c1, "C-2": c2, "C-3": {"auc": a, "holds": (a is not None and a >= 0.8)}}


def _f(v, nd=3):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{nd}f}"


def render_markdown(rep: dict) -> str:
    v = verdicts(rep); L = ["# Grounding comparison report", "", f"Rows: {rep['n_rows']}. Conditions: {', '.join(rep['conditions'])}. Primary: {PRIMARY}.", ""]
    for scene, objs in rep["rates"].items():
        L += [f"## {scene}: wrong-body rate per prompt and condition (median error of non-gross estimates in mm)", "", "| prompt | " + " | ".join(rep["conditions"]) + " |", "|---|" + "---|" * len(rep["conditions"])]
        for obj, conds in objs.items():
            L.append(f"| {obj} | " + " | ".join((f"{_f(conds[c]['wrong_body']['point'], 2)} ({_f(1000 * conds[c]['median_err'] if conds[c]['median_err'] is not None else None, 1)})" if c in conds else "-") for c in rep["conditions"]) + " |")
        L += ["", f"Scene-wide wrong-body rate: {json.dumps({c: (None if r is None else round(r, 3)) for c, r in rep['scene_wrong_rate'][scene].items()})}",
              f"Duplicate claims: {json.dumps({c: (None if d['rate'] is None else round(d['rate'], 3)) for c, d in rep['duplicates'][scene].items()})}",
              f"Detector A (point outside T's mask): {json.dumps(rep['detector'][scene])}", ""]
        L += ["Confusion (T):", "```", json.dumps(rep["confusion"][scene]["T"], indent=1), "```", f"Confusion ({PRIMARY}):", "```", json.dumps(rep["confusion"][scene].get(PRIMARY, {}), indent=1), "```", ""]
        L += [f"Truth k per object: {json.dumps({c: rep['truth_k'][scene][c] for c in ('T', PRIMARY) if c in rep['truth_k'][scene]})}", ""]
    L += ["## Projection of closed-loop success (not a measurement)", "", "```", json.dumps(rep["projection"], indent=1), "```", "", "## Verdicts", ""]
    for k, d in v.items():
        L.append(f"- {k}: {d.get('holds')}" + ("" if k == "C-3" else f" {json.dumps(d['detail'])}") + (f" auc={_f(d.get('auc'))}" if k == "C-3" else ""))
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: 5 passed. If `duplicate_claims` for P_whole differs, check: in state 0 soup lands on the tomato can while tomato sauce lands on it too (1 duplicate of 6 states).

- [ ] **Step 5: Write the analysis script**

`pilot/scripts/analyze_grounding.py`:

```python
"""Grounding comparison report (design Section 4).
Usage: pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.grounding_stats import load_rows, report, verdicts, render_markdown, attribute_calls  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene1", default=None); ap.add_argument("--scene2", default=None); ap.add_argument("--out", required=True)
    ap.add_argument("--attribution-runs", default="o_binned_s0:scene1,x_priv:scene2", help="run:scene pairs whose failure attribution feeds the projection")
    a = ap.parse_args()
    rows = {s: load_rows(os.path.join(p, "grounding.jsonl")) for s, p in (("scene1", a.scene1), ("scene2", a.scene2)) if p}
    att = {}
    for item in filter(None, a.attribution_runs.split(",")):
        run, scene = item.split(":")
        if scene in rows and os.path.exists(os.path.join(ROOT, run, "calls.jsonl")):
            att[run] = {"scene": scene, **attribute_calls(os.path.join(ROOT, run))}
    rep = report(rows, att); rep["verdicts"] = verdicts(rep)
    json.dump(rep, open(a.out + ".json", "w"), indent=1, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    open(a.out + ".md", "w").write(render_markdown(rep))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Run the analysis on the Task 3 smoke outputs**

Run: `pilot/run.sh python scripts/analyze_grounding.py --scene1 /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/g_smoke1 --scene2 .../g_smoke2 --out .../g_smoke_report`
Expected: a markdown report with two per-scene tables of 3 and up to 7 prompts, the projection block and three verdict lines (values meaningless on 2 states, no exceptions).

- [ ] **Step 7: Run the pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 4.

---

### Task 5: Stage 1 runs and results sections 1 to 4

**Files:**
- Create: `outputs/pilot/grounding_scene1/`, `outputs/pilot/grounding_scene2/`, `outputs/pilot/grounding_report.{md,json}`
- Create: `docs/capability-grounding-results.md` (sections 1 to 4; sections 5 to 6 in Task 7)
- Modify: `.superpowers/sdd/2026-09-30-grounding-comparison/progress.md`

**Interfaces:**
- Consumes: Task 3 script, Task 4 analysis; servers `pilot/serve_sam3.sh` (8114, GPU 1) and `pilot/serve_molmo.sh` (8122, GPU 0).
- Produces: the measured report; the gate decision for stage 2 (C-1 on `P_whole` or an exploratory variant) recorded in the ledger.

- [ ] **Step 1: Check the servers and the GPU budget**

Run: `pilot/serve_sam3.sh status; pilot/serve_molmo.sh status; nvidia-smi --query-gpu=index,memory.used --format=csv,noheader`
Expected: both `up`; GPU 1 has at least 6 GB free for two simulators (each a few hundred MB plus EGL).

- [ ] **Step 2: Launch both scenes in the background (parallel)**

```bash
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
PILOT_GPU=1 nohup pilot/run.sh python scripts/measure_grounding.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/grounding_scene1 > outputs/pilot/grounding_scene1.log 2>&1 &
PILOT_GPU=1 nohup pilot/run.sh python scripts/measure_grounding.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/grounding_scene2 > outputs/pilot/grounding_scene2.log 2>&1 &
```

Expected: progress lines every 20 to 30 s in each log; about 2 h for scene 1 and 1 h for scene 2 (the SAM3 server is shared, so each is slower than alone). Watch with `tail -2 outputs/pilot/grounding_scene*.log`; use Monitor with an until-loop on `grep -c "^done" outputs/pilot/grounding_scene1.log outputs/pilot/grounding_scene2.log`.

- [ ] **Step 3: Verify completeness**

Run: `python3 -c "import json; [print(p, sum(1 for l in open(p)), sum(1 for l in open(p) if json.loads(l).get('invalid'))) for p in ('outputs/pilot/grounding_scene1/grounding.jsonl', 'outputs/pilot/grounding_scene2/grounding.jsonl')]"`
Expected: scene 1 about 1008 rows (336 states x 3 objects), scene 2 432, zero or a handful of invalid states (record their ids in the ledger).

- [ ] **Step 4: Analyse**

Run: `pilot/run.sh python scripts/analyze_grounding.py --scene1 ../outputs/pilot/grounding_scene1 --scene2 ../outputs/pilot/grounding_scene2 --out ../outputs/pilot/grounding_report`
Expected: `outputs/pilot/grounding_report.md` and `.json`; the verdict lines for C-1, C-2, C-3.

- [ ] **Step 5: Write results sections 1 to 4**

`docs/capability-grounding-results.md` with: `# Grounding comparison (bias 2): results`; a header paragraph (executed date, pre-declaration link, question, code and report paths); `## 1. What was run` (states, frames, calls, wall time, server flags, invalid states); `## 2. Identity per condition` (the per-scene tables from the report, the confusion tables of T and P_whole, duplicate claims, where the remaining P_whole errors land: same confusions as T or new ones; the 2x comparison answering "pixels or language"); `## 3. Geometry and the amodal tables` (non-gross median error and bias along the camera per condition, truth k per object under T and P_whole, so the reader knows whether the learned k still applies); `## 4. Detector and projection` (A's AUC with n, the projected closed-loop success per run and condition, labelled a projection); a verdict table for C-1, C-2, C-3 with the numbers beside each clause; the gate decision for stage 2 and, if an exploratory variant is the one passing, which and why that is a disclosed deviation from the primary. Every number copied from `grounding_report.json`; no number typed from memory.

- [ ] **Step 6: Tick the ledger with the gate decision**

In `progress.md` under "Rulings and deviations": the C-1 outcome per condition and the stage-2 grounding chosen (or "stage 2 not run: C-1 failed for every condition"). Tick task 5.

---

### Task 6: Closed-loop wiring

**Files:**
- Modify: `pilot/cap_pilot/harness.py` (`Harness.__init__` signature and the `perception == "sam3"` branch, lines 67-98; executor.json perception section, lines ~105-110)
- Modify: `pilot/scripts/run_online.py` (arguments, Harness call, run.json)
- Test: `pilot/tests/test_harness.py` (append), `pilot/tests/test_grounding.py` (append slow tests)

**Interfaces:**
- Consumes: `build_grounder(name, sam3, molmo)`, `MolmoClient`, `GROUNDINGS`, `PoseEstimator(..., grounder=...)`.
- Produces: `Harness(..., grounding: str = "text", molmo_url: str = MOLMO_URL)`; `executor.json["perception"]["grounding"]` and `["molmo"]`; `run_online.py --grounding {GROUNDINGS} --molmo-url URL`; `run.json["grounding"]`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_harness.py`:

```python
def test_harness_builds_the_requested_grounder(tmp_path, monkeypatch):
    """With perception='sam3' the harness builds PoseEstimator(grounder=build_grounder(name, sam3, molmo)) and records it in executor.json."""
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    built = {}
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: True)

    def fake_build(name, sam3, molmo=None):
        built["args"] = (name, type(sam3).__name__, None if molmo is None else molmo.url)
        from cap_pilot.perception import TextGrounder
        g = TextGrounder(sam3); g.name = name
        return g
    monkeypatch.setattr(hz, "build_grounder", fake_build)
    h = hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole", molmo_url="http://127.0.0.1:8122/v1")
    try:
        assert built["args"] == ("point_whole", "Sam3Client", "http://127.0.0.1:8122/v1") and h.perception.grounder.name == "point_whole"
        ex = json.load(open(tmp_path / "executor.json"))
        assert ex["perception"]["grounding"] == "point_whole" and ex["perception"]["molmo"] == "http://127.0.0.1:8122/v1"
    finally:
        h.close()


def test_harness_text_grounding_needs_no_molmo(tmp_path, monkeypatch):
    import json
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: (_ for _ in ()).throw(AssertionError("Molmo must not be contacted for text grounding")))
    h = hz.Harness(str(tmp_path), perception="sam3")
    try:
        ex = json.load(open(tmp_path / "executor.json"))
        assert h.perception.grounder.name == "text" and ex["perception"]["grounding"] == "text" and ex["perception"]["molmo"] is None
    finally:
        h.close()


def test_harness_point_grounding_fails_fast_when_molmo_down(tmp_path, monkeypatch):
    from cap_pilot import bootstrap; bootstrap.setup()
    import cap_pilot.harness as hz
    from cap_pilot.perception import PerceptionUnavailable
    monkeypatch.setattr(hz.Sam3Client, "alive", lambda self: True)
    monkeypatch.setattr(hz.MolmoClient, "alive", lambda self: False)
    with pytest.raises(PerceptionUnavailable):
        hz.Harness(str(tmp_path), perception="sam3", grounding="point_whole")
```

(`test_harness.py` already imports `pytest`; these tests build a Scene, so they take about a minute each; they are not marked slow because they contact no server.)

Append to `pilot/tests/test_grounding.py`:

```python
import os


def _molmo_up():
    from cap_pilot.grounding import MolmoClient
    return MolmoClient().alive()


def _sam3_up():
    from cap_pilot.perception import Sam3Client
    return Sam3Client().alive()


@pytest.mark.slow
@pytest.mark.skipif(not (os.environ.get("PILOT_SLOW") == "1" and _molmo_up() and _sam3_up()), reason="Molmo on 8122 and SAM3 on 8114 required")
def test_point_grounding_estimates_scene1_native_state():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.perception import PoseEstimator, Sam3Client
    from cap_pilot.grounding import MolmoClient, build_grounder
    s = Scene()
    try:
        sam3, molmo = Sam3Client(), MolmoClient()
        for name in ("point_whole", "point2x_whole"):
            est = PoseEstimator(s, sam3, grounder=build_grounder(name, sam3, molmo))
            out = est.estimate_with_fallback(["cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1"])
            e = out["cream_cheese_1"]
            assert not e.failed and e.grounding["agentview"]["used"] in ("point", "text_fallback")
            true = s.world_state().poses["cream_cheese_1"][0]
            assert float(np.hypot(e.center[0] - true[0], e.center[1] - true[1])) < 0.03       # the cheese is never confused in the smoke test
            if name == "point2x_whole":
                assert e.grounding["agentview"]["point_hi"] is not None
    finally:
        s.close()
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_harness.py -q -k grounding`
Expected: FAIL with `TypeError: Harness.__init__() got an unexpected keyword argument 'grounding'` and `AttributeError: module 'cap_pilot.harness' has no attribute 'MolmoClient'`.

- [ ] **Step 3: Wire the harness**

In `pilot/cap_pilot/harness.py` add to the imports:

```python
from cap_pilot.grounding import MolmoClient, build_grounder, MOLMO_URL
```

Change the constructor signature's last line to:

```python
                 sam3_url: str = "http://127.0.0.1:8114", corrector=None, contact_close_steps: int = 0, scene: str = "scene1",
                 grounding: str = "text", molmo_url: str = MOLMO_URL):
```

Replace the `if perception == "sam3":` branch with:

```python
        self.grounding, self.molmo_url = grounding, (molmo_url if grounding != "text" else None)
        if perception == "sam3":
            client = Sam3Client(sam3_url)
            if not client.alive():
                self.scene.close()
                raise PerceptionUnavailable(f"SAM3 server not reachable at {sam3_url}; start it with pilot/serve_sam3.sh start")
            molmo = None
            if grounding != "text":
                molmo = MolmoClient(molmo_url)
                if not molmo.alive():
                    self.scene.close()
                    raise PerceptionUnavailable(f"Molmo server not reachable at {molmo_url}; start it with pilot/serve_molmo.sh start")
            self.perception = PoseEstimator(self.scene, client, grounder=build_grounder(grounding, client, molmo))
```

In the executor.json `"perception"` dict add two keys after `"server"`:

```python
                                      "grounding": self.grounding, "molmo": self.molmo_url},
```

- [ ] **Step 4: Wire `run_online.py`**

Add imports `from cap_pilot.grounding import GROUNDINGS, MOLMO_URL  # noqa: E402`; add arguments:

```python
    ap.add_argument("--grounding", default="text", choices=GROUNDINGS, help="text (SAM3 text prompt) or a Molmo point-prompt variant"); ap.add_argument("--molmo-url", default=MOLMO_URL)
```

Pass them to the Harness: `h = Harness(out, ..., scene=a.scene, grounding=a.grounding, molmo_url=a.molmo_url)`; add `"grounding": a.grounding, "molmo_url": (a.molmo_url if a.grounding != "text" else None)` to `run.json`; and include the grounding in the progress line prefix: `f"[{a.condition} s{a.order_seed} {a.grounding} ..."`.

- [ ] **Step 5: Run the harness tests**

Run: `pilot/run.sh pytest tests/test_harness.py -q -k grounding`
Expected: 3 passed (each builds a Scene; about 1 min each).

- [ ] **Step 6: Run the slow grounding test and a one-state online run**

Run: `PILOT_SLOW=1 pilot/run.sh pytest tests/test_grounding.py -q -k native_state` → 1 passed.
Run: `pilot/run.sh python scripts/run_online.py --layouts-from ../outputs/pilot/transfer_scene2 --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/x_point_smoke --scene scene2 --condition binned --init-state ../outputs/pilot/o_binned_s0/corrector_state.json --frozen --grounding point_whole --limit 1`
Expected: one state's three plans complete; `perception.jsonl` rows carry `estimates[*].grounding` with `used` values; `executor.json["perception"]["grounding"] == "point_whole"`.

- [ ] **Step 7: Full pure suite, tick the ledger**

Run: `pilot/run.sh pytest tests -q`
Expected: all pass. Tick task 6.

---

### Task 7: Stage 2 runs, loop report, results, memory

**Files:**
- Create: `pilot/scripts/analyze_grounding_loop.py`
- Modify: `pilot/cap_pilot/grounding_stats.py` (append `loop_report`, `loop_verdict`, `render_loop_markdown`)
- Test: `pilot/tests/test_grounding_stats.py` (append)
- Create: `outputs/pilot/x_text_binned_frozen/`, `x_point_binned_frozen/`, `o_text_binned_s0/`, `o_point_binned_s0/`, `outputs/pilot/grounding_loop_report.{md,json}`
- Modify: `docs/capability-grounding-results.md` (sections 5 to 7), `docs/capability-transfer-pilot.md` (status line), memory `capability-pilot-harness.md` and `bias2-identity-errors.md`

**Interfaces:**
- Consumes: `attribute_calls(run_dir)`, `cap_pilot.methods.load_run(dir).calls` (columns `call_id, obj, parent_id, success, failure_stage, plan, call_index`), `cap_pilot.amodal_stats.load_learning`, `identity_rate`, `no_contact_rate`, `load_estimates`, `truth_k_by_object` (amodal_stats; per object from `perception.jsonl`), `perception_stats.cluster_bootstrap_mean`.
- Produces: `loop_report(text_dir, point_dir, scene) -> dict` with `paired_success` (overall and per object: point minus text, CI, n), `attribution` (both runs), `identity` (both), `wrong_body_failure_share` (both), `k_truth` (both); `loop_verdict(rep) -> {"holds", "ci_above_zero", "share_halved"}`; `render_loop_markdown(reps: dict) -> str`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_grounding_stats.py`:

```python
def test_loop_verdict_rules():
    from cap_pilot.grounding_stats import loop_verdict
    rep = {"paired_success": {"all": {"point": 0.12, "ci": [0.04, 0.20], "n": 400}},
           "attribution": {"text": {"n_fail": 100, "fail_target_wrong": 60, "fail_nb_wrong": 20}, "point": {"n_fail": 60, "fail_target_wrong": 15, "fail_nb_wrong": 9}}}
    v = loop_verdict(rep)
    assert v["ci_above_zero"] is True and v["share_text"] == pytest.approx(0.8) and v["share_point"] == pytest.approx(0.4) and v["share_halved"] is True and v["holds"] is True
    rep["paired_success"]["all"]["ci"] = [-0.01, 0.2]
    assert loop_verdict(rep)["holds"] is False
    rep["paired_success"]["all"]["ci"] = [0.01, 0.2]; rep["attribution"]["point"]["fail_target_wrong"] = 30
    assert loop_verdict(rep)["share_halved"] is False and loop_verdict(rep)["holds"] is False


def test_paired_success_all_calls():
    import pandas as pd
    from cap_pilot.grounding_stats import paired_success_all
    a = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "parent_id": ["p", "p", "q", "q"], "success": [False, False, True, False], "obj": ["a", "b", "a", "b"]})
    b = pd.DataFrame({"call_id": ["c1", "c2", "c3", "c4"], "success": [True, False, True, True]})
    d = paired_success_all(a, b)
    assert d["point"] == pytest.approx(0.5) and d["n"] == 4 and d["success_a"] == 0.25 and d["success_b"] == 0.75
    per = paired_success_all(a, b, by_obj=True)
    assert per["a"]["point"] == pytest.approx(0.5) and per["b"]["point"] == pytest.approx(0.5)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q -k "loop or paired_success_all"`
Expected: FAIL with `ImportError: cannot import name 'loop_verdict'`.

- [ ] **Step 3: Append the loop statistics to `grounding_stats.py`**

```python
def paired_success_all(calls_a: pd.DataFrame, calls_b: pd.DataFrame, by_obj: bool = False, n_boot: int = 500, seed: int = 0):
    """Success of b minus a on the same calls (paired by call_id), parent-cluster bootstrap; overall or per grasped object."""
    m = calls_a[["call_id", "parent_id", "success", "obj"]].merge(calls_b[["call_id", "success"]], on="call_id", suffixes=("_a", "_b"))

    def one(g):
        if g.empty:
            return {"point": None, "ci": [None, None], "n": 0}
        d = g["success_b"].astype(float) - g["success_a"].astype(float)
        mean, lo, hi = cluster_bootstrap_mean(d.values, g["parent_id"].values, n_boot, seed)
        return {"point": mean, "ci": [lo, hi], "n": int(len(d)), "success_a": float(g["success_a"].mean()), "success_b": float(g["success_b"].mean())}
    return {obj: one(g) for obj, g in m.groupby("obj")} if by_obj else one(m)


def loop_report(text_dir: str, point_dir: str, scene: str) -> dict:
    from cap_pilot.methods import load_run
    from cap_pilot.amodal_stats import load_learning, load_estimates, identity_rate, no_contact_rate, truth_k_by_object as tk_runs
    ra, rb = load_run(text_dir), load_run(point_dir)
    rep = {"scene": scene, "text": text_dir, "point": point_dir, "n_calls": int(len(ra.calls)),
           "paired_success": {"all": paired_success_all(ra.calls, rb.calls), "by_obj": paired_success_all(ra.calls, rb.calls, by_obj=True)},
           "attribution": {"text": attribute_calls(text_dir), "point": attribute_calls(point_dir)},
           "identity": {n: {"identity_rate": identity_rate(load_learning(d)), "no_contact_rate": no_contact_rate(load_learning(d))} for n, d in (("text", text_dir), ("point", point_dir))},
           "k_truth": {n: tk_runs(load_estimates(d)) for n, d in (("text", text_dir), ("point", point_dir))}}
    return rep


def loop_verdict(rep: dict) -> dict:
    ps = rep["paired_success"]["all"]; at, ap_ = rep["attribution"]["text"], rep["attribution"]["point"]
    share = lambda a: ((a["fail_target_wrong"] + a["fail_nb_wrong"]) / a["n_fail"]) if a["n_fail"] else 0.0
    ci_pos = ps["ci"][0] is not None and ps["ci"][0] > 0
    st, sp = share(at), share(ap_)
    return {"ci_above_zero": bool(ci_pos), "share_text": st, "share_point": sp, "share_halved": bool(sp <= 0.5 * st), "holds": bool(ci_pos and sp <= 0.5 * st)}


def render_loop_markdown(reps: dict) -> str:
    L = ["# Grounding in the closed loop", ""]
    for scene, rep in reps.items():
        v = loop_verdict(rep); ps = rep["paired_success"]["all"]
        L += [f"## {scene}: {os.path.basename(rep['text'])} vs {os.path.basename(rep['point'])} ({rep['n_calls']} calls)", "",
              f"Paired success point minus text: {_f(ps['point'])} [{_f(ps['ci'][0])}, {_f(ps['ci'][1])}] (text {_f(ps.get('success_a'))}, point {_f(ps.get('success_b'))})",
              "", "| object | point minus text | CI | n |", "|---|---|---|---|"]
        for obj, d in rep["paired_success"]["by_obj"].items():
            L.append(f"| {obj} | {_f(d['point'])} | [{_f(d['ci'][0])}, {_f(d['ci'][1])}] | {d['n']} |")
        L += ["", f"Failure attribution: text {json.dumps(rep['attribution']['text'])}", f"Failure attribution: point {json.dumps(rep['attribution']['point'])}",
              f"Identity among contacts: {json.dumps(rep['identity'])}", f"Truth k per object: {json.dumps(rep['k_truth'])}",
              f"C-4: {v}", ""]
    return "\n".join(L) + "\n"
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding_stats.py -q`
Expected: 7 passed.

- [ ] **Step 5: Write the loop analysis script**

`pilot/scripts/analyze_grounding_loop.py`:

```python
"""Stage 2 report: text vs point grounding in the closed loop, paired by call (design Section 5).
Usage: pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_text_binned_frozen:x_point_binned_frozen,scene1:o_text_binned_s0:o_point_binned_s0 --out ../outputs/pilot/grounding_loop_report"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import load_specs  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.grounding_stats import loop_report, loop_verdict, render_loop_markdown  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "outputs", "pilot")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="scene:text_run:point_run, comma separated"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    reps = {}
    for item in a.pairs.split(","):
        scene, text, point = item.split(":")
        load_specs(SCENES[scene])
        reps[scene] = loop_report(os.path.join(ROOT, text), os.path.join(ROOT, point), scene)
        reps[scene]["verdict"] = loop_verdict(reps[scene])
    json.dump(reps, open(a.out + ".json", "w"), indent=1, default=lambda o: (o.item() if hasattr(o, "item") else str(o)))
    open(a.out + ".md", "w").write(render_loop_markdown(reps))
    print(open(a.out + ".md").read())


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Launch the four runs (only if the gate in Task 5 passed; otherwise skip to Step 9)**

`<G>` is the gated grounding name from the ledger (`point_whole` unless an exploratory variant was the one passing).

```bash
cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
R=pilot/run.sh; O=../outputs/pilot; S0=../outputs/pilot/o_binned_s0/corrector_state.json
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_scene2 --out $O/x_text_binned_frozen  --scene scene2 --condition binned --init-state $S0 --frozen --grounding text > outputs/pilot/x_text_binned_frozen.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_scene2 --out $O/x_point_binned_frozen --scene scene2 --condition binned --init-state $S0 --frozen --grounding <G>  > outputs/pilot/x_point_binned_frozen.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_v2 --out $O/o_text_binned_s0  --condition binned --order-seed 0 --grounding text > outputs/pilot/o_text_binned_s0.log 2>&1 &
PILOT_GPU=1 nohup $R python scripts/run_online.py --layouts-from $O/transfer_v2 --out $O/o_point_binned_s0 --condition binned --order-seed 0 --grounding <G>  > outputs/pilot/o_point_binned_s0.log 2>&1 &
```

Expected: four progress streams; the scene-2 pair finishes in about an hour, the scene-1 pair in about two (four simulators share GPU 1 and one SAM3 server). Confirm with `nvidia-smi` that GPU 1 stays under 32 GB; if the four do not fit, run the pairs one scene at a time.

- [ ] **Step 7: Analyse stage 2**

Run: `pilot/run.sh python scripts/analyze_grounding_loop.py --pairs scene2:x_text_binned_frozen:x_point_binned_frozen,scene1:o_text_binned_s0:o_point_binned_s0 --out ../outputs/pilot/grounding_loop_report`
Expected: `grounding_loop_report.{md,json}` with the paired differences, attribution, identity rates, truth k and the C-4 line per scene.

- [ ] **Step 8: Results sections 5 and 6**

Append to `docs/capability-grounding-results.md`: `## 5. Closed loop` (the four runs, wall time, executor version M-v4; paired success overall and per object with CIs; failure attribution before and after; identity and no-contact rates among contacts; the corrector's k under point grounding against the truth k; C-4 verdict with its two clauses); `## 6. Reading` (numbered points: what the point path removed, what remained and why, what it did to geometry, what this means for the capability table's perception-conditioned entries); then `## 7. Limitations and deviations` (server flags vs ASPIRE, the primary-condition choice, any gate deviation, invalid states, the 2026-09-30 attribution method's known gaps: table-only contacts, fixtures). If stage 2 was not run, section 5 says so and gives the gate numbers.

- [ ] **Step 9: Status line, memory, ledger**

- `docs/capability-transfer-pilot.md` line 3: append to the follow-ups sentence: `; and the grounding comparison for bias 2, ASPIRE's Molmo-pointing path against the text prompt, offline and in the loop ([results](capability-grounding-results.md), 2026-10-01)` (use the actual completion date).
- Memory `capability-pilot-harness.md`: add a "Grounding comparison (regime G)" section: run names, report paths, `--grounding` flag, the measurement script, the gate outcome in one line.
- Memory `bias2-identity-errors.md`: add one bullet with the measured effect of the point path (wrong-body rates T vs P_whole per scene, C-1..C-4 outcomes) so the next session does not re-derive it.
- Tick task 7 in the ledger; list deferred minors found during execution.

- [ ] **Step 10: Full suites**

Run: `pilot/run.sh pytest tests -q` and `PILOT_SLOW=1 PILOT_GPU=1 pilot/run.sh pytest tests -q -k "grounding or harness"`
Expected: all pass (slow tests that need a server skip themselves when it is down; record the counts in the ledger).
