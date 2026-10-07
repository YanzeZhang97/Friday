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

