### Task 2: Hybrid grounder

**Files:**
- Modify: `pilot/cap_pilot/perception.py` (the `CamGrounding` dataclass, lines 276-293)
- Modify: `pilot/cap_pilot/grounding.py` (append after `PointGrounder`; `GROUNDINGS`, `build_grounder`)
- Test: `pilot/tests/test_grounding.py` (append; the spec lists these tests under `test_observe.py`, they live beside the other grounders' tests)

**Interfaces:**
- Consumes: `best_result`, `choose_mask`, `point_in_mask`, `scale_point`, `CamGrounding`, `GroundedMasks` (existing).
- Produces: `CamGrounding.n_instances: int = 0`, `CamGrounding.instance_index: int | None = None`, `CamGrounding.flag: str | None = None` (also in `to_dict`); `instance_containing(results, xy) -> (rank | None, result | None)` where `rank` indexes the results sorted by score descending; `CamChoice(mask, score, gap, info: CamGrounding, text: list, point_results: list | None)`; `HybridGrounder(molmo, sam3, scale=2)` with `.name` (`"hybrid2x"` for scale 2, `"hybrid"` for 1), `.scale`, `.last`, `.ground_camera(fr, src, prompt, cam) -> CamChoice`, `.masks(frames, prompt, frames_hi=None) -> GroundedMasks`; `"hybrid2x"` in `GROUNDINGS`; `build_grounder("hybrid2x", sam3, molmo)`.

- [ ] **Step 1: Write the failing tests**

Append to `pilot/tests/test_grounding.py`:

```python
class _FakeSam3Instances:
    """Text prompt: two instances, a top-scored block at rows 10..20, columns 10..20 with score 0.6 and a second block at rows 10..20,
    columns 40..50 with score 0.4 (an empty list when `instances` is False). Point prompt: three nested blocks around the point, as _FakeSam3."""
    def __init__(self, instances=True, point_masks=True):
        self.instances, self.point_masks, self.calls = instances, point_masks, []

    def segment(self, rgb, prompt, cam=None):
        self.calls.append(("text", cam, prompt))
        if not self.instances:
            return []
        a = np.zeros(rgb.shape[:2], bool); a[10:20, 10:20] = True
        b = np.zeros(rgb.shape[:2], bool); b[10:20, 40:50] = True
        return [{"mask": b, "score": 0.4}, {"mask": a, "score": 0.6}]           # unsorted on purpose

    def segment_point(self, rgb, xy):
        self.calls.append(("point", tuple(xy)))
        if not self.point_masks:
            return []
        H, W = rgb.shape[:2]; x, y = int(xy[0]), int(xy[1]); out = []
        for half, score in ((1, 0.9), (3, 0.7), (8, 0.5)):
            m = np.zeros((H, W), bool); m[max(y - half, 0):y + half + 1, max(x - half, 0):x + half + 1] = True
            out.append({"mask": m, "score": score})
        return out


def test_instance_containing_ranks_by_score():
    from cap_pilot.grounding import instance_containing
    res = _FakeSam3Instances().segment(np.zeros((48, 64, 3), np.uint8), "x")
    rank, inst = instance_containing(res, (15, 15))
    assert rank == 0 and inst["score"] == 0.6
    rank, inst = instance_containing(res, (45, 15))
    assert rank == 1 and inst["score"] == 0.4
    assert instance_containing(res, (50, 40)) == (None, None) and instance_containing(res, None) == (None, None) and instance_containing([], (1, 1)) == (None, None)


def test_hybrid_grounder_picks_the_instance_under_the_point_and_flags_the_fallbacks():
    from cap_pilot.grounding import HybridGrounder, GROUNDINGS, build_grounder
    fr, hi = _frames(), _frames(128, 96)
    # agentview: the point (2x 90, 30 -> 1x 45, 15) is in the second instance; wrist: the point is in the top instance
    molmo = _FakeMolmoByCamera({"alphabet soup": [((90, 30), "<points ...>"), ((30, 30), "<points ...>")]})
    g = HybridGrounder(molmo, _FakeSam3Instances(), scale=2)
    assert g.name == "hybrid2x" and g.scale == 2 and "hybrid2x" in GROUNDINGS
    out = g.masks(fr, "alphabet soup", hi)
    a, w = out["agentview"], out["robot0_eye_in_hand"]
    assert int(a[0].sum()) == 100 and a[1] == 0.4 and abs(a[2] - 0.2) < 1e-9             # the second instance; gap = top minus second by score
    assert g.last["agentview"].used == "point_instance" and g.last["agentview"].instance_index == 1 and g.last["agentview"].n_instances == 2 and g.last["agentview"].flag is None
    assert g.last["agentview"].point == (45, 15) and g.last["agentview"].point_hi == (90, 30)
    assert int(w[0].sum()) == 100 and w[1] == 0.6 and g.last["robot0_eye_in_hand"].instance_index == 0
    assert out.grounding["agentview"]["instance_index"] == 1 and out.grounding["agentview"]["flag"] is None and out.grounding["agentview"]["n_instances"] == 2
    # the point in no instance: the top-scored point mask, flagged
    g2 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(), scale=2)
    out2 = g2.masks(fr, "alphabet soup", hi)
    assert int(out2["agentview"][0].sum()) == 9 and out2["agentview"][1] == 0.9
    assert g2.last["agentview"].used == "point" and g2.last["agentview"].flag == "point_outside_text" and g2.last["agentview"].instance_index is None and g2.last["agentview"].n_masks == 3
    # no point: the top-scored text instance, flagged
    g3 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(), scale=2)
    out3 = g3.masks(fr, "alphabet soup", hi)
    assert int(out3["agentview"][0].sum()) == 100 and out3["agentview"][1] == 0.6 and g3.last["agentview"].used == "text" and g3.last["agentview"].flag == "no_point" and g3.last["agentview"].instance_index == 0
    # the point in no instance and no point mask either: the top text instance, still flagged
    g4 = HybridGrounder(_FakeMolmo({"alphabet soup": ((100, 80), "<points ...>")}), _FakeSam3Instances(point_masks=False), scale=2)
    out4 = g4.masks(fr, "alphabet soup", hi)
    assert int(out4["agentview"][0].sum()) == 100 and g4.last["agentview"].used == "text_fallback" and g4.last["agentview"].flag == "point_outside_text"
    # nothing at all: no mask, no exception
    g5 = HybridGrounder(_FakeMolmo({"alphabet soup": (None, "There are none.")}), _FakeSam3Instances(instances=False), scale=2)
    out5 = g5.masks(fr, "alphabet soup", hi)
    assert out5["agentview"][0] is None and out5["agentview"][1] == 0.0 and g5.last["agentview"].flag == "no_point" and g5.last["agentview"].n_instances == 0
    with pytest.raises(ValueError):
        g.masks(fr, "alphabet soup", None)                                                     # a 2x grounder needs frames_hi
    assert build_grounder("hybrid2x", _FakeSam3Instances(), molmo).name == "hybrid2x"
    with pytest.raises(ValueError):
        build_grounder("hybrid2x", _FakeSam3Instances())


def test_hybrid_ground_camera_matches_masks():
    from cap_pilot.grounding import HybridGrounder
    fr, hi = _frames(), _frames(128, 96)
    g = HybridGrounder(_FakeMolmo({"alphabet soup": ((90, 30), "<points ...>")}), _FakeSam3Instances(), scale=2)
    ch = g.ground_camera(fr["agentview"], hi["agentview"], "alphabet soup", "agentview")
    out = g.masks(fr, "alphabet soup", hi)
    assert np.array_equal(ch.mask, out["agentview"][0]) and ch.score == out["agentview"][1] and ch.info.to_dict()["instance_index"] == 1
    assert [r["score"] for r in ch.text] == [0.6, 0.4] and ch.point_results is None     # text sorted by score; no point call was needed


def test_cam_grounding_new_fields_default_and_serialise():
    from cap_pilot.perception import CamGrounding
    d = CamGrounding("text").to_dict()
    assert d["n_instances"] == 0 and d["instance_index"] is None and d["flag"] is None
    assert CamGrounding("point", n_instances=2, instance_index=1, flag="point_outside_text").to_dict()["flag"] == "point_outside_text"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_grounding.py -q -k "instance_containing or hybrid or new_fields"`
Expected: FAIL with `ImportError: cannot import name 'instance_containing'` (and `TypeError` on the unexpected `n_instances` keyword)

- [ ] **Step 3: Extend `CamGrounding`**

In `pilot/cap_pilot/perception.py`, change the dataclass to:

```python
@dataclass
class CamGrounding:
    """How one camera's mask was obtained. used: text | point | text_fallback (no point or no point mask) | none (strict: no cloud) |
    point_instance (hybrid: the text instance under Molmo's point). flag (hybrid): None | point_outside_text | no_point."""
    used: str
    point: tuple | None = None       # pixel in the 1x frame handed to SAM3
    point_hi: tuple | None = None    # pixel in the Molmo frame when that frame was larger
    raw: str = ""                    # Molmo's answer text
    latency_s: float = 0.0
    rule: str | None = None
    n_masks: int = 0
    mask_scores: list = field(default_factory=list)
    mask_px: list = field(default_factory=list)
    n_instances: int = 0             # hybrid: text instances returned for the prompt
    instance_index: int | None = None   # hybrid: rank (by score, 0 = top) of the instance used; None when the mask is not a text instance
    flag: str | None = None          # hybrid: why the instance under the point was not used

    def to_dict(self) -> dict:
        return {"used": self.used, "point": None if self.point is None else [int(self.point[0]), int(self.point[1])],
                "point_hi": None if self.point_hi is None else [int(self.point_hi[0]), int(self.point_hi[1])], "raw": self.raw,
                "latency_s": float(self.latency_s), "rule": self.rule, "n_masks": int(self.n_masks),
                "mask_scores": [float(s) for s in self.mask_scores], "mask_px": [int(p) for p in self.mask_px],
                "n_instances": int(self.n_instances), "instance_index": (None if self.instance_index is None else int(self.instance_index)), "flag": self.flag}
```

- [ ] **Step 4: Add the hybrid grounder**

Append to `pilot/cap_pilot/grounding.py` after `PointGrounder` (before `GROUNDINGS`):

```python
def instance_containing(results: list, xy):
    """(rank, result) of the highest-scored SAM3 text instance whose mask holds the pixel, rank into the results sorted by score descending;
    (None, None) when no instance holds it, there are none, or there is no point."""
    if xy is None or not results:
        return None, None
    order = sorted(results, key=lambda r: float(r["score"]), reverse=True)
    for rank, r in enumerate(order):
        if point_in_mask(np.asarray(r["mask"], bool), xy):
            return rank, r
    return None, None


@dataclass
class CamChoice:
    mask: np.ndarray | None
    score: float
    gap: float
    info: CamGrounding
    text: list                       # the text instances, sorted by score descending
    point_results: list | None       # SAM3's point-prompt masks when they were asked for, else None


class HybridGrounder:
    """Design D (observe subtask): Molmo's identity on SAM3's whole text masks. Per camera, the text prompt's instances and Molmo's point on a
    `scale`x render; the mask is the highest-scored instance holding the point. No instance holds it: the top-scored point-prompt mask at the
    point (flag point_outside_text; the top text instance if SAM3 returns no point mask). No point: the top-scored text instance (flag no_point)."""

    def __init__(self, molmo, sam3, scale: int = 2):
        if int(scale) < 1:
            raise ValueError(f"scale {scale!r}")
        self.molmo, self.sam3, self.scale = molmo, sam3, int(scale)
        self.last = {}

    @property
    def name(self) -> str:
        return "hybrid" + ("" if self.scale == 1 else f"{self.scale}x")

    def ground_camera(self, fr, src, prompt: str, cam: str) -> CamChoice:
        """One camera: fr is the 1x frame (SAM3, depth), src the frame Molmo sees (fr itself at scale 1)."""
        t0 = time.time()
        text = sorted(self.sam3.segment(fr.rgb, prompt, cam=cam), key=lambda r: float(r["score"]), reverse=True)
        top_mask, top_score, top_gap = best_result(text)
        ans = self.molmo.point(src.rgb, prompt)
        factor = src.rgb.shape[1] / fr.rgb.shape[1]
        xy = ans.xy if self.scale == 1 else scale_point(ans.xy, factor)
        if xy is not None:
            xy = (min(xy[0], fr.rgb.shape[1] - 1), min(xy[1], fr.rgb.shape[0] - 1))
        info = CamGrounding("text", point=xy, point_hi=(ans.xy if self.scale > 1 else None), raw=ans.raw, rule="instance", n_instances=len(text))
        point_results = None
        if xy is None:
            mask, score, gap = top_mask, top_score, top_gap
            info.flag, info.instance_index = "no_point", (0 if text else None)
        else:
            rank, inst = instance_containing(text, xy)
            if inst is not None:
                mask, score, gap = np.asarray(inst["mask"], bool), float(inst["score"]), top_gap
                info.used, info.instance_index = "point_instance", rank
            else:
                point_results = self.sam3.segment_point(fr.rgb, xy)
                info.flag = "point_outside_text"
                if point_results:
                    mask, score, gap = choose_mask(point_results, "max_score")
                    info.used, info.n_masks = "point", len(point_results)
                    info.mask_scores = [float(r["score"]) for r in point_results]
                    info.mask_px = [int(np.asarray(r["mask"], bool).sum()) for r in point_results]
                else:
                    mask, score, gap = top_mask, top_score, top_gap
                    info.used = "text_fallback"
        info.latency_s = time.time() - t0
        return CamChoice(mask, float(score), float(gap), info, text, point_results)

    def masks(self, frames: dict, prompt: str, frames_hi: dict | None = None) -> GroundedMasks:
        if self.scale > 1:
            for cam, fr in frames.items():
                want = (self.scale * fr.rgb.shape[0], self.scale * fr.rgb.shape[1])
                if not frames_hi or cam not in frames_hi or frames_hi[cam].rgb.shape[:2] != want:
                    raise ValueError(f"{self.name} needs frames_hi rendered at {self.scale}x ({want[1]}x{want[0]} for {cam!r})")
        out, self.last = {}, {}
        for cam, fr in frames.items():
            ch = self.ground_camera(fr, frames_hi[cam] if self.scale > 1 else fr, prompt, cam)
            out[cam] = (ch.mask, ch.score, ch.gap, ch.info.latency_s)
            self.last[cam] = ch.info
        return GroundedMasks(out, {cam: g.to_dict() for cam, g in self.last.items()})
```

Then change the tail of the module:

```python
GROUNDINGS = ("text", "point", "point_whole", "point2x", "point2x_whole", "point_whole_strict", "point2x_whole_strict", "hybrid2x")
_POINT_SPECS = {"point": ("max_score", "text", 1), "point_whole": ("largest", "text", 1), "point2x": ("max_score", "text", 2),
                "point2x_whole": ("largest", "text", 2), "point_whole_strict": ("largest", "none", 1), "point2x_whole_strict": ("largest", "none", 2)}


def build_grounder(name: str, sam3, molmo=None):
    """A grounder by its run name (`--grounding`)."""
    if name == "text":
        return TextGrounder(sam3)
    if name not in _POINT_SPECS and name != "hybrid2x":
        raise ValueError(f"unknown grounding {name!r}; one of {GROUNDINGS}")
    if molmo is None:
        raise ValueError(f"grounding {name!r} needs a Molmo client")
    if name == "hybrid2x":
        return HybridGrounder(molmo, sam3, scale=2)
    rule, fallback, scale = _POINT_SPECS[name]
    return PointGrounder(molmo, sam3, rule=rule, fallback=fallback, scale=scale)
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `pilot/run.sh pytest tests/test_grounding.py tests/test_perception.py tests/test_harness.py tests/test_grounding_measure.py -q`
Expected: all pass (the new four included; the harness's invalid-name test still passes because `"hybrid2x"` is a member of `GROUNDINGS`)

- [ ] **Step 6: Snapshot**

Run `snap.sh` with the message `observe: hybrid grounder`.

---

