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

