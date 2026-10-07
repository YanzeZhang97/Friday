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

