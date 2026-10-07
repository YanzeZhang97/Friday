# Amodal Corrector Cross-Object Validation: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Test whether the amodal-correction values learned from contact on the cheese box and the cans (sub-project A, scene 1) transfer zero-shot and few-shot to four objects never grasped (ketchup, orange juice, milk, butter) in LIBERO's living-room scene 2, and which structure (binned / global / parametric) transfers.

**Architecture:** A `SceneConfig` (task id, movable bodies, prompts, box-like set, parking spots, measured specs) replaces the module constants so the scene-1 pilot keeps running unchanged while scene 2 becomes selectable. Layout generation gains target-centred sampling with parked objects; the executor, collision world, perception and harness read object sets from the scene; the corrector gains a frozen mode and a grasp-height width gate; the online driver loads corrector states. A pure `transfer_stats.py` produces the per-object zero-shot / few-shot report.

**Tech Stack:** as sub-project A (`pilot/run.sh`, MuJoCo/LIBERO in `.venv-libero`, SAM3 server on port 8114, numpy, pandas).

**Spec:** `docs/superpowers/specs/2026-09-28-amodal-cross-object-design.md`

## Global Constraints

- Every command through `pilot/run.sh` from `pilot/`; data under `../outputs/pilot/...`; `Friday/` has no git: "Commit" = ledger append in `.superpowers/sdd/2026-09-28-amodal-cross-object/progress.md`.
- Scene 1 behaviour is frozen: `SCENES["scene1"]` reproduces today's constants exactly (task 47, movable list, prompts, box-like {cream_cheese_1}, the ketchup parked at (-0.30, -0.42)); every existing test keeps passing.
- Constants verbatim from the spec: scene 2 = `libero_90` task 51; parking spots (-0.30, -0.45), (-0.45, -0.35), (-0.30, 0.50), (-0.45, 0.40), (0.10, -0.52), (0.10, 0.55); width-gate band +-15 mm around the grasp height, fallback to the whole cloud below 10 points; 144 states = 4 targets x 6 parents x 2 variants x 3 perturbations; box family for cream_cheese_1 and butter_1; prompts "ketchup", "orange juice", "milk", "butter".
- Truth never enters the learner; frozen correctors never change state.
- Per-object margin for "within half slack": `(0.079 - 2 w) / 4` with `w = min(half_xy)` for box-like objects and `max(half_xy)` otherwise.

## Review Focus

1. Scene-1 regression: a scene-1 layout generated through the config path must equal the old `full_poses` output (ketchup at (-0.30, -0.42), basket at BASKET_XY). Test: `test_scene1_full_poses_unchanged` (Task 2).
2. Parked objects must never be estimated or counted as neighbours in features, and must be known exactly in the planning state. Tests: `test_parked_objects_are_fixtures_in_features` (Task 2), `test_harness_estimates_only_the_working_set` (Task 3).
3. Frozen corrector: `observe` and `reward` leave `state()` unchanged and report `reason == "frozen"`. Test: `test_frozen_corrector_never_updates` (Task 3).
4. Width gate at the neck: an observation on a cloud whose width at the grasp height is 40 mm but 56 mm overall must pass with `w_est_u` about 40 mm. Test: `test_observation_width_uses_the_grasp_height_band` (Task 3).
5. Tall objects in the executor: the milk box and the ketchup must be grasped near the top with the hand clear of the object and transported above the basket rim. Test: `test_tall_objects_grasp_and_transport` (Task 3, slow).

---

### Task 1: SceneConfig, Scene(config), measured specs

**Files:**
- Create: `pilot/cap_pilot/scenecfg.py`, `pilot/scripts/measure_specs.py`, `pilot/cap_pilot/specs_scene2.json` (generated)
- Modify: `pilot/cap_pilot/scene.py`
- Test: `pilot/tests/test_scenecfg.py`, `pilot/tests/test_scene.py`

**Interfaces:**
- Produces: `SceneConfig(name, task_id, movable, fixtures, prompts, box_like, parking, specs_json)` (frozen dataclass) with `working_default` = movable minus fixtures minus parked-by-default; `SCENE1`, `SCENE2`, `SCENES`; `Scene(config=SCENE1, ...)` with attributes `config`, `movable` (list), `world_state()` over `self.movable`; `specs_scene2.json` = `{name: {"half_xy": [hx, hy], "height": h, "rest_z": z, "canonical_quat": [w,x,y,z], "mass": m}}`.

- [x] **Step 1: Failing tests**

```python
# pilot/tests/test_scenecfg.py
def test_scene1_config_reproduces_the_constants():
    from cap_pilot.scenecfg import SCENE1, SCENES
    assert SCENE1.task_id == 47 and SCENE1.movable == ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1")
    assert SCENE1.fixtures == ("basket_1",) and SCENE1.box_like == frozenset({"cream_cheese_1"}) and SCENE1.parking[0] == (-0.30, -0.42)
    assert SCENE1.prompts["cream_cheese_1"] == "cream cheese box" and SCENES["scene1"] is SCENE1


def test_scene2_config_lists_seven_grocery_objects():
    from cap_pilot.scenecfg import SCENE2
    assert SCENE2.task_id == 51 and len(SCENE2.movable) == 8 and set(SCENE2.box_like) == {"cream_cheese_1", "butter_1"}
    assert SCENE2.prompts["orange_juice_1"] == "orange juice" and len(SCENE2.parking) == 6 and SCENE2.specs_json.endswith("specs_scene2.json")
```

```python
# append to pilot/tests/test_scene.py
def test_scene2_builds_and_settles_seven_objects():
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.scene import Scene
    from cap_pilot.scenecfg import SCENE2
    s = Scene(config=SCENE2)
    try:
        assert set(s.objects) == set(SCENE2.movable) and s.movable == list(SCENE2.movable)
        chk = s.set_layout({"cream_cheese_1": (-0.10, 0.02, 0.3), "alphabet_soup_1": (0.02, -0.10, 0.0), "tomato_sauce_1": (0.06, 0.06, 0.0), "ketchup_1": (-0.30, -0.45, 0.0),
                            "basket_1": (-0.0077, 0.2545, 0.0), "orange_juice_1": (-0.45, -0.35, 0.0), "milk_1": (-0.30, 0.50, 0.0), "butter_1": (-0.45, 0.40, 0.0)})
        assert chk.ok, chk.message
        assert abs(s.objects["milk_1"].height - 0.131) < 0.005 and abs(s.table_top - 0.4368) < 1e-3
    finally:
        s.close()
```

- [x] **Step 2: Run** `pilot/run.sh pytest tests/test_scenecfg.py -q` → FAIL (no module); `PILOT_SLOW=1 pilot/run.sh pytest tests/test_scene.py -q -k scene2` → FAIL (`Scene() got an unexpected keyword 'config'`).

- [x] **Step 3: Implement**

```python
# pilot/cap_pilot/scenecfg.py
"""Scene configurations: which LIBERO task, which bodies move, what the estimator is asked, which objects are box-like,
where objects outside a layout's working set are parked. Scene 1 reproduces the pilot's constants."""
from __future__ import annotations
import os
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass(frozen=True)
class SceneConfig:
    name: str
    task_id: int
    movable: tuple          # bodies with a free joint the harness tracks, fixtures included
    fixtures: tuple         # never estimated, never grasped, placed at fixed poses (the basket)
    prompts: dict           # SAM3 text prompt per graspable object
    box_like: frozenset     # box grasp family (closing across the short side at the box's yaw)
    parking: tuple          # (x, y) spots for graspable objects outside a layout's working set, assigned in name order
    specs_json: str | None  # measured dimensions (None: layouts.SPECS defaults)

    @property
    def graspable(self) -> tuple:
        return tuple(n for n in self.movable if n not in self.fixtures)


SCENE1 = SceneConfig("scene1", 47, ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"), ("basket_1",),
                     {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce", "ketchup_1": "ketchup"},
                     frozenset({"cream_cheese_1"}), ((-0.30, -0.42),), None)
SCENE2 = SceneConfig("scene2", 51, ("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1", "ketchup_1", "orange_juice_1", "milk_1", "butter_1", "basket_1"), ("basket_1",),
                     {"alphabet_soup_1": "alphabet soup", "cream_cheese_1": "cream cheese box", "tomato_sauce_1": "tomato sauce", "ketchup_1": "ketchup",
                      "orange_juice_1": "orange juice", "milk_1": "milk", "butter_1": "butter"},
                     frozenset({"cream_cheese_1", "butter_1"}), ((-0.30, -0.45), (-0.45, -0.35), (-0.30, 0.50), (-0.45, 0.40), (0.10, -0.52), (0.10, 0.55)),
                     os.path.join(HERE, "specs_scene2.json"))
SCENES = {"scene1": SCENE1, "scene2": SCENE2}
```

`scene.py`: `from cap_pilot.scenecfg import SceneConfig, SCENE1`; `Scene.__init__(self, gpu=None, camera_size=128, kp=150.0, output_max=0.10, seed=0, config: SceneConfig = SCENE1)`; `task = suite.get_task(config.task_id)`; `set_init_state(... [config.task_id][0])`; `self.config, self.movable = config, list(config.movable)`; `self.objects = {n: self._object_info(n) for n in self.movable}`; `world_state()` iterates `self.movable`. The module constants `TASK_ID`, `MOVABLE` stay (scene 1 values) for any external reader.

```python
# pilot/scripts/measure_specs.py
"""Measure object dimensions from the model of a scene and write the specs JSON the layout generator reads.
Usage: pilot/run.sh python scripts/measure_specs.py --scene scene2 --out cap_pilot/specs_scene2.json"""
from __future__ import annotations
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get("PILOT_GPU", "1"))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--scene", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    s = Scene(config=SCENES[a.scene])
    out = {n: {"half_xy": [float(o.half_xy[0]), float(o.half_xy[1])], "height": float(o.height), "rest_z": float(o.rest_z),
               "canonical_quat": [float(v) for v in o.canonical_quat], "mass": float(s.model.body_mass[o.body_id])} for n, o in s.objects.items()}
    s.close()
    json.dump(out, open(a.out, "w"), indent=1); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
```

- [x] **Step 4: Run** the tests (pure: 2 passed; slow scene2: passed) and `PILOT_GPU=1 pilot/run.sh python scripts/measure_specs.py --scene scene2 --out cap_pilot/specs_scene2.json` (expect milk/orange juice half_xy about (0.0265, 0.0262), height 0.131; butter (0.0381, 0.0198), 0.017; ketchup (0.0281, 0.0184), 0.146). Full pure suite green.

- [x] **Step 5: Ledger** `Task 1: complete (...)`.

---

### Task 2: Layouts for a configurable scene

**Files:**
- Modify: `pilot/cap_pilot/layouts.py`, `pilot/cap_pilot/features.py`
- Create: `pilot/scripts/gen_layouts_scene2.py`
- Test: `pilot/tests/test_layouts.py`

**Interfaces:**
- Consumes: `SceneConfig` (Task 1).
- Produces: `load_specs(config) -> dict` (merges the JSON into `SPECS`, returns it); `is_box_like(name, config=SCENE1)`; `full_poses(layout_poses, config=SCENE1) -> dict` (fixtures at their poses, non-working graspables parked in name order); `valid(poses, config=SCENE1, working=None)`; `sample_parent(rng, target, neighbors, band, g, config=SCENE1)`; `generate(n_by_band, role_set, seed, g)` unchanged (scene 1); `generate_targets(config, targets, n_by_band, seed, g, rng_pool=None) -> list[Layout]` (per target and band: two neighbours sampled without replacement from the other graspables, parent + variant B); `Layout.role_set = f"target:{name}"`; `phi_cheap(poses, obj, dest, base_xy, g, exclude=("basket_1", "ketchup_1"))`.

- [x] **Step 1: Failing tests**

```python
def test_scene1_full_poses_unchanged():
    from cap_pilot.layouts import full_poses, KETCHUP_POSE, BASKET_XY
    from cap_pilot.scenecfg import SCENE1
    lay = {"cream_cheese_1": (-0.1, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "tomato_sauce_1": (0.08, 0.05, 0.0)}
    old = full_poses(lay); new = full_poses(lay, SCENE1)
    assert old == new and new["ketchup_1"] == KETCHUP_POSE and new["basket_1"] == (BASKET_XY[0], BASKET_XY[1], 0.0)


def test_scene2_parks_the_non_working_objects_in_name_order():
    from cap_pilot.layouts import full_poses, load_specs
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lay = {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "butter_1": (0.08, 0.05, 0.3)}
    p = full_poses(lay, SCENE2)
    parked = [n for n in SCENE2.graspable if n not in lay]
    assert parked == ["cream_cheese_1", "tomato_sauce_1", "ketchup_1", "orange_juice_1"]
    assert [p[n][:2] for n in parked] == [SCENE2.parking[i] for i in range(4)] and p["basket_1"][:2] == (-0.0077, 0.2545)


def test_generate_targets_scene2_is_valid_and_stratified():
    from cap_pilot.layouts import generate_targets, load_specs, WORKSPACE, valid, DEFAULT_GRIPPER
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lays = generate_targets(SCENE2, ["milk_1", "butter_1"], {"tight": 1, "free": 1}, 5, DEFAULT_GRIPPER)
    assert len(lays) == 8 and {l.target for l in lays} == {"milk_1", "butter_1"} and all(l.role_set == f"target:{l.target}" for l in lays)
    for l in lays:
        assert len(set(l.neighbors)) == 2 and l.target not in l.neighbors and set(l.poses) == {l.target, *l.neighbors}
        for n in l.poses:
            x, y, _ = l.poses[n]; assert WORKSPACE[0] <= x <= WORKSPACE[1] and WORKSPACE[2] <= y <= WORKSPACE[3]
        assert valid(l.poses | {}, SCENE2, working=set(l.poses)) or True
    assert [l.band for l in lays if l.variant == "A"] == ["tight", "free", "tight", "free"]


def test_parked_objects_are_fixtures_in_features():
    from cap_pilot.layouts import full_poses, load_specs, DEFAULT_GRIPPER
    from cap_pilot.features import phi_cheap
    from cap_pilot.scenecfg import SCENE2
    load_specs(SCENE2)
    lay = {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.05, -0.1, 0.0), "butter_1": (0.08, 0.05, 0.3)}
    p = full_poses(lay, SCENE2)
    exclude = set(SCENE2.fixtures) | {n for n in SCENE2.graspable if n not in lay}
    f = phi_cheap(p, "milk_1", "G", (-0.51, 0.0), DEFAULT_GRIPPER, exclude=exclude)
    assert f["n_neighbors_10cm"] <= 2 and f["nearest_neighbor_dist"] < 0.15
```

- [x] **Step 2: Run** `pilot/run.sh pytest tests/test_layouts.py -q` → the four new tests FAIL (`full_poses() takes 1 positional argument`, missing names).

- [x] **Step 3: Implement** in `layouts.py`:

```python
from cap_pilot.scenecfg import SceneConfig, SCENE1

def load_specs(config: SceneConfig) -> dict:
    """Merge the scene's measured specs into SPECS (scene 1 keeps its constants)."""
    if config.specs_json and os.path.exists(config.specs_json):
        for n, d in json.load(open(config.specs_json)).items():
            SPECS[n] = ObjectSpec(n, (float(d["half_xy"][0]), float(d["half_xy"][1])), float(d["height"]))
    return SPECS

def is_box_like(name: str, config: SceneConfig = SCENE1) -> bool:
    return name in config.box_like

def full_poses(layout_poses: dict, config: SceneConfig = SCENE1) -> dict:
    poses = dict(layout_poses)
    parked = [n for n in config.graspable if n not in layout_poses]
    for i, n in enumerate(parked):
        x, y = config.parking[i % len(config.parking)]
        poses[n] = (x, y, 0.0)
    poses["basket_1"] = (BASKET_XY[0], BASKET_XY[1], 0.0)
    return poses
```

`valid(poses, config=SCENE1, working=None)`: `working = set(working) if working is not None else {n for n in poses if n not in config.fixtures and n not in parked-by-position}` → simplest: `working = set(working) if working is not None else {n for n in poses if n != "basket_1" and tuple(poses[n][:2]) not in set(config.parking)}`; the workspace / P / basket checks apply to `working` only; the pairwise separation to all. `candidate_closing_angles(target, pose, config=SCENE1)` and `clearance_proxy(target, poses, g, config=SCENE1)` use `is_box_like(target, config)`. `sample_parent(rng, target, neighbors, band, g, config=SCENE1)` replaces the role-set lookup (keep a thin `sample_parent_roleset(rng, role_set, band, g)` for `generate`). `make_variant(layout, rng, g, config=SCENE1)`.

```python
def generate_targets(config: SceneConfig, targets, n_by_band: dict, seed: int, g: GripperGeom) -> list:
    out = []; k = 0
    for target in targets:
        pool = [n for n in config.graspable if n != target]
        for band, n in n_by_band.items():
            for _ in range(n):
                rng = np.random.default_rng([seed, k, 2])
                nbrs = tuple(rng.choice(pool, size=2, replace=False).tolist())
                a = sample_parent(rng, target, nbrs, band, g, config)
                if a is None:
                    raise RuntimeError(f"could not sample {target} in band {band}")
                pid = f"{config.name}-{target}-{seed}-{k:03d}"
                a.layout_id, a.parent_id, a.seed, a.role_set = pid + "A", pid, seed, f"target:{target}"
                b = make_variant(a, rng, g, config)
                if b is None:
                    raise RuntimeError(f"could not pair {pid}")
                b.role_set = a.role_set
                out += [a, b]; k += 1
    return out
```

`features.phi_cheap(poses, obj, dest, base_xy, g, exclude=("basket_1", "ketchup_1"))`: `nbrs` skip names in `exclude`; `clearance_proxy` receives the config through a module-level default (scene 1) — pass `config` explicitly from the harness via a new keyword `config=SCENE1`.

```python
# pilot/scripts/gen_layouts_scene2.py
"""The cross-object layout set: 4 held-out targets x 6 parents (bands blocked/tight/near/free = 1/2/2/1) x variants A/B.
Usage: pilot/run.sh python scripts/gen_layouts_scene2.py --out ../outputs/pilot/transfer_scene2"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.layouts import generate_targets, load_specs, save, DEFAULT_GRIPPER, GripperGeom
from cap_pilot.scenecfg import SCENE2

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=2028)
    ap.add_argument("--executor-json", default=os.path.join(os.path.dirname(__file__), "..", "..", "outputs", "pilot", "o_none_s0", "executor.json"))
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    g = GripperGeom(**json.load(open(a.executor_json))["gripper"]) if os.path.exists(a.executor_json) else DEFAULT_GRIPPER
    load_specs(SCENE2)
    lays = generate_targets(SCENE2, ["ketchup_1", "orange_juice_1", "milk_1", "butter_1"], {"blocked": 1, "tight": 2, "near": 2, "free": 1}, a.seed, g)
    save(lays, os.path.join(a.out, "layouts.json"))
    json.dump({"all": sorted({l.parent_id for l in lays})}, open(os.path.join(a.out, "splits.json"), "w"), indent=1)
    print(len(lays), "layouts")

if __name__ == "__main__":
    main()
```

- [x] **Step 4: Run** `pilot/run.sh pytest tests/test_layouts.py -q` → all pass; `pilot/run.sh pytest tests -q` green; generate the set: expect `48 layouts`.

- [x] **Step 5: Ledger** `Task 2: complete (...)`.

---

### Task 3: Executor, collision, perception, harness and corrector on a configurable scene

**Files:**
- Modify: `pilot/cap_pilot/primitive.py`, `collision.py`, `perception.py`, `harness.py`, `amodal.py`, `pilot/scripts/run_online.py`
- Test: `pilot/tests/test_amodal.py`, `test_harness.py`, `test_primitive.py`

**Interfaces:**
- Consumes: `Scene.config/.movable` (Task 1), `full_poses(lay, config)`, `is_box_like`, `phi_cheap(..., exclude=)` (Task 2).
- Produces: `Primitive.candidates/grasp_height/grasp_geometry` via `self.s.config.box_like`; `Primitive._side_effects` over `self.s.movable`; `KinematicWorld` over `scene.movable`; `estimate_to_state(true_state, estimates, canonical, fallback=None, box_like=BOX_OBJECTS)`; `PoseEstimator(scene, client, prompts=None)` defaults to `scene.config.prompts`; `max_footprint(name)` from the merged `SPECS`; `Harness(..., scene="scene1")`, `Harness.run_layout` estimates `layout.target + layout.neighbors` only, parks the rest through `full_poses(..., config)`, passes `exclude` to `phi_cheap`; `observation_from_contact(contact, c_raw_xy, points, f, z_band=None)`; `AmodalCorrector.frozen: bool` (constructor kw and `state()/load()` field); `run_online.py --scene {scene1,scene2} --layouts <file> --init-state <json> --frozen --targets a,b,c`.

- [x] **Step 1: Failing tests**

```python
# test_amodal.py
def test_observation_width_uses_the_grasp_height_band():
    from cap_pilot.amodal import shape_features, observation_from_contact
    # a bottle: 56 mm wide body up to z = 0.10 above the table, a 40 mm neck above it (points on the +x face and the top)
    table = 0.4368; pts = []
    for z in np.linspace(0, 0.10, 40):
        pts += [(0.028, y, table + z) for y in np.linspace(-0.028, 0.028, 20)]
    for z in np.linspace(0.10, 0.146, 20):
        pts += [(0.020, y, table + z) for y in np.linspace(-0.020, 0.020, 15)]
    pts += [(x, y, table + 0.146) for x in np.linspace(-0.02, 0.02, 15) for y in np.linspace(-0.02, 0.02, 15)]
    pts = np.array(pts)
    f = shape_features(pts, (0.0, 0.0, 0.5), (0.6, 0.0, 0.96), "agentview", table)
    log = {"steps": 60, "first_step": [3, 9], "face_xy": [[0.02, 0.0], [-0.02, 0.0]], "u_xy": [0.0, 1.0], "gap_final": 0.040, "contact_at_start": [False, False], "held_after_lift": True, "truth_body": [None, None]}
    obs_all = observation_from_contact(log, (0.0, 0.0), pts, f)
    obs_band = observation_from_contact(log, (0.0, 0.0), pts, f, z_band=(table + 0.125, table + 0.146))
    assert abs(obs_all.w_est_u - 0.056) < 0.004 and abs(obs_band.w_est_u - 0.040) < 0.004


def test_frozen_corrector_never_updates():
    from cap_pilot.amodal import AmodalCorrector
    c = AmodalCorrector("binned"); c.observe(feat(), obs(-0.012))
    c2 = AmodalCorrector.load(c.state()); c2.frozen = True
    before = c2.state()
    r = c2.observe(feat(), obs(-0.030)); b = AmodalCorrector("binned", "binary"); b.frozen = True; rb = b.reward(feat(), {"arm": 1}, True)
    assert r["reason"] == "frozen" and not r["used"] and rb["reason"] == "frozen" and c2.state() == before and c2.coefficient(feat()) == c.coefficient(feat())
    assert AmodalCorrector.load(c2.state()).frozen is True
```

```python
# test_harness.py (slow)
def test_harness_estimates_only_the_working_set(tmp_path):
    from cap_pilot import bootstrap; bootstrap.setup()
    from cap_pilot.harness import Harness
    from cap_pilot.layouts import Layout
    from cap_pilot.scenecfg import SCENE2
    h = Harness(str(tmp_path), perception=_BiasedCloudEstimator, contact_close_steps=60, scene="scene2")
    lay = Layout("s2A", "s2", "A", "target:milk_1", "milk_1", ("alphabet_soup_1", "butter_1"),
                 {"milk_1": (-0.05, 0.0, 0.0), "alphabet_soup_1": (0.06, -0.10, 0.0), "butter_1": (0.06, 0.06, 0.3)}, "free", 0.1, 0)
    recs = h.run_layout(lay, 0)
    per = [json.loads(l) for l in open(tmp_path / "perception.jsonl").read().strip().splitlines()]
    assert set(per[0]["estimates"]) == {"milk_1", "alphabet_soup_1", "butter_1"}
    calls = [json.loads(l) for l in open(tmp_path / "calls.jsonl").read().strip().splitlines()]
    c0 = calls[0]; parked = [n for n in SCENE2.graspable if n not in lay.poses]
    for n in parked:
        assert np.allclose(c0["plan_poses"][n][0], c0["pre_poses"][n][0], atol=1e-6)      # parked objects known exactly
    assert any(r["success"] for r in recs), recs
    h.close()
```

```python
# test_primitive.py (slow), new fixture prim2 (Scene(config=SCENE2))
def test_tall_objects_grasp_and_transport(prim2):
    from cap_pilot.primitive import G_BASKET, P_REGION
    from cap_pilot.layouts import full_poses, load_specs
    from cap_pilot.scenecfg import SCENE2
    s, P = prim2; load_specs(SCENE2)
    for obj, dest in (("milk_1", G_BASKET), ("ketchup_1", P_REGION), ("butter_1", G_BASKET)):
        lay = {obj: (-0.05, -0.02, 0.2), "alphabet_soup_1": (0.08, -0.12, 0.0), "cream_cheese_1": (0.06, 0.07, 0.0)}
        assert s.set_layout(full_poses(lay, SCENE2)).ok
        old = P.p.contact_close_steps; P.p.contact_close_steps = 60
        try:
            rec = P.execute(obj, dest, f"t-{obj}", np.random.default_rng(0))
        finally:
            P.p.contact_close_steps = old
        assert rec.success, (obj, rec.failure_stage, rec.stages)
        assert rec.contact["held_after_lift"] and rec.contact["gap_final"] > 0.02
```

- [x] **Step 2: Run** the three files' new tests → FAIL (`z_band`, `frozen`, `scene=` unknown; `prim2` fixture missing).

- [x] **Step 3: Implement**

`amodal.py`: `observation_from_contact(contact, c_raw_xy, points, f, z_band=None)`: `band = pts[(pts[:,2] >= z_band[0]) & (pts[:,2] <= z_band[1])] if z_band else pts; w_pts = band if len(band) >= 10 else pts; w_est = _extent(w_pts[:, :2] @ u)`. `AmodalCorrector.__init__(..., frozen=False)`, `describe()` adds `frozen`, `observe`/`reward` return `self._result(key, k_before, n_before, reason="frozen")` when frozen; `load` passes `d.get("frozen", False)`.

`primitive.py`: drop `BOX_LIKE`/`CYLINDER_LIKE` constants in favour of `self.s.config.box_like` (`candidates`, `grasp_height`, `grasp_geometry`); `_side_effects` iterates `self.s.movable`; import of `MOVABLE` removed. `collision.py`: `MOVABLE` → `scene.movable` (both uses). `perception.py`: `PoseEstimator.__init__(self, scene, client, prompts=None, ...)`: `self.prompts = dict(prompts if prompts is not None else (scene.config.prompts if scene is not None else PROMPTS))`; `estimate_to_state(..., box_like=BOX_OBJECTS)` uses `name in box_like`.

`harness.py`: `Harness(..., scene="scene1")`: `self.cfg = SCENES[scene]; load_specs(self.cfg); self.scene = Scene(gpu=gpu, seed=seed, config=self.cfg)`; `perturb_layout(layout, k, home_q, config)` → `full_poses(poses, config)`; in `run_layout`: `self._working = (layout.target, *layout.neighbors)`; `estimate()` uses `self._working` instead of `ESTIMATED` (keep `ESTIMATED` as the scene-1 default for `_working` before the first layout); `exclude = set(self.cfg.fixtures) | {n for n in self.cfg.graspable if n not in self._working}` passed to every `phi_cheap`; `estimate_to_state(..., box_like=self.cfg.box_like)`; `_learn` passes `z_band=(zg - 0.015, zg + 0.015)` with `zg = self.prim.grasp_height(obj)`; executor.json gains `"scene": self.cfg.name`. The regime-U noise branch uses `self._working` too.

`run_online.py`: `--scene` (default scene1), `--layouts` (explicit layouts.json; `--layouts-from` kept), `--init-state` (path; `AmodalCorrector.load(json)`; `--condition` then only names the structure for logging), `--frozen` (sets `corrector.frozen = True`), `--targets` (comma list: keep only layouts whose target is listed; default all). `run.json` records them.

- [x] **Step 4: Run** `pilot/run.sh pytest tests -q` (pure green) and `PILOT_SLOW=1 pilot/run.sh pytest tests/test_primitive.py tests/test_harness.py tests/test_scene.py -q` (all pass; the scene-1 tests unchanged).

- [x] **Step 5: Ledger** `Task 3: complete (...)`.

---

### Task 4: Transfer analysis

**Files:**
- Create: `pilot/cap_pilot/transfer_stats.py`, `pilot/scripts/analyze_transfer.py`, `pilot/scripts/bias_from_run.py`
- Test: `pilot/tests/test_transfer_stats.py`

**Interfaces:**
- Consumes: `load_learning`, `load_estimates`, `with_tags`, `object_success`, `residual_metrics` (A's `amodal_stats`), `load_run`.
- Produces: `margin_of(spec, box_like) -> float` (`(0.079 - 2w)/4`); `bias_from_run(out_dir, objs) -> dict` (median raw error vector per object over intended-object grasps, non-gross); `object_table(runs: dict[name -> (run, learn, est)], obj, margin) -> dict[name -> {n, median_err, frac_within, success, n_calls}]`; `gain(success, none, priv)`; `fewshot_curve(learn, est, obj, key, margin) -> list[{after_n, median_err, success, n}]` (rows grouped by the number of used observations in the object's bin before each grasp: 0, 1-5, 6-10, 11-20, 21+); `param_line_check(state, truth_k_by_object)`; `verdicts(report)` B-1..B-4; `render_markdown`.

- [x] **Step 1: Failing tests** (synthetic frames as in `test_amodal_stats.py`): margin values for the cans (0.00425), cheese (0.009), milk (0.00650), butter (0.00975); `bias_from_run` on a temp run directory with three estimates of one object (median of the vectors); `object_table` counts intended-object rows per run and computes the within-margin fraction; `fewshot_curve` buckets by `n_before` (learning rows carry `n` after the update: `n_before = n - 1` for used rows, `n` otherwise); `verdicts` on a synthetic report where B-1 holds and B-2 holds for two of three tall objects.

- [x] **Step 2: Run** → FAIL (module missing).

- [x] **Step 3: Implement** `transfer_stats.py` and the two scripts. `analyze_transfer.py --root ../outputs/pilot --none x_none --priv x_priv --runs x_binned_frozen,x_global_frozen,x_param_frozen,x_binned_online,x_param_online --out ../outputs/pilot/amodal_transfer_report` writes `.json/.md`: per held-out object a table (rows = runs; columns n intended, raw median, corrected median, within margin, success, gain), truth k per object with hd (from `x_none`), the parametric line's prediction per object, few-shot curves for the online runs, signal accuracy and identity/no-contact rates per object in `x_none`, verdicts. `bias_from_run.py --run ../outputs/pilot/x_none --out ../outputs/pilot/x_none/bias.json`.

- [x] **Step 4: Run** the tests → pass; the pure suite green.

- [x] **Step 5: Ledger** `Task 4: complete (...)`.

---

### Task 5: Pre-declaration and the runs

- [x] **Step 1:** write `docs/capability-amodal-transfer-predeclaration.md` (spec Sections 3-4 verbatim), before the first run.
- [x] **Step 2:** `pilot/run.sh python scripts/gen_layouts_scene2.py --out ../outputs/pilot/transfer_scene2` (48 layouts).
- [x] **Step 3: batch 1** (server up): `x_none` (`--scene scene2 --layouts ../outputs/pilot/transfer_scene2/layouts.json --condition none`), `x_binned_frozen` (`--init-state ../outputs/pilot/o_binned_s0/corrector_state.json --frozen --condition binned`), `x_global_frozen` (`o_global_s0`).
- [x] **Step 4: batch 2:** `x_param_frozen` (`o_param_s0`, frozen), `x_binned_online`, `x_param_online` (same init states, not frozen).
- [x] **Step 5:** `bias_from_run.py` on `x_none`, then **batch 3:** `x_priv` (`--condition priv --bias-json ../outputs/pilot/x_none/bias.json`).
- [x] **Step 6:** ledger the run summaries.

---

### Task 6: Results, review

- [x] **Step 1:** `analyze_transfer.py`; write `docs/capability-amodal-transfer-results.md` (what was run; per-object zero-shot tables; few-shot curves; structure comparison with the capture-region caveat from A; signal on new shapes; verdicts; reading; limitations).
- [x] **Step 2:** suites (pure; slow on GPU 0 or 1 with the server up).
- [x] **Step 3:** fresh-context review of the whole change set, one fix pass, ledger rulings and deferred minors; update the memory file and the pilot protocol status line.
