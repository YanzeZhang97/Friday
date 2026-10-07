# Amendment A: mirrored candidate-aware views, provenance hashes, driver robustness

Controller ruling after Task 5's smoke (ledger: "Task 5: Ruling (Amendment A ...)"). Edits to four existing files, then every test and a one-state smoke. Nothing is hash-pinned yet, so these edits are allowed; after this amendment the pinned files are frozen.

## 1. `pilot/cap_pilot/observe.py`

Replace the three definitions `A_SPECS`, `ORDER`, `TIER` with:

```python
A_SPECS = (ViewSpec("A-S", "S", None, 55.0, 0.35), ViewSpec("A-C", "C", None, 60.0, 0.22))
A_NAMES = ("A-S", "A-S2", "A-C", "A-C2")      # candidate-aware views: robot's side, then the mirrored side, S tier then C tier
ORDER = A_NAMES + tuple(v.name for v in FAMILY)
TIER = {**{n: ("S" if n.startswith("A-S") else "C") for n in A_NAMES}, **{v.name: v.tier for v in FAMILY}}
```

Replace `candidate_views` with (same signature; the docstring says what changed):

```python
def candidate_views(cands: list, u) -> list:
    """A-S, A-S2, A-C, A-C2 for a doubt's candidates ({"center": [x, y(, z)], ...}): with two or more, look at the midpoint of the two farthest
    apart along the horizontal directions perpendicular to their line, first from the side nearer the robot (the one opposite the agentview,
    d . u < 0: A-S, A-C) and then from the mirrored side (A-S2, A-C2); with one candidate, the S180 / S0 / C180 / C0 family views of it
    (`same_as` names them). The target height is the candidates' z when given, else 0.47 (the table's objects). The mirrored side exists
    because the two-state smoke found the robot-side view unreachable for objects near the base."""
    if not cands:
        return []
    pts = [np.asarray(c["center"], float) for c in cands]
    z = float(np.mean([p[2] for p in pts if len(p) > 2])) if any(len(p) > 2 for p in pts) else 0.47
    u = np.asarray(u, float); out = []
    fam = {v.name: v for v in FAMILY}
    if len(pts) == 1 or max(np.linalg.norm(pts[i][:2] - pts[j][:2]) for i in range(len(pts)) for j in range(i + 1, len(pts))) < 1e-6:
        c = np.array([pts[0][0], pts[0][1], z])
        for spec, robot_side, mirrored in zip(A_SPECS, ("S180", "C180"), ("S0", "C0")):
            for name, same in ((spec.name, robot_side), (spec.name + "2", mirrored)):
                pos, q = camera_pose(c, u, fam[same])
                out.append({"name": name, "cam_pos": pos, "cam_quat": q, "c1": c, "c2": None, "same_as": same})
        return out
    i, j = max(((i, j) for i in range(len(pts)) for j in range(i + 1, len(pts))), key=lambda ij: np.linalg.norm(pts[ij[0]][:2] - pts[ij[1]][:2]))
    c1, c2 = np.array([pts[i][0], pts[i][1], z]), np.array([pts[j][0], pts[j][1], z]); m = (c1 + c2) / 2.0
    line = (c2 - c1)[:2]; line = line / np.linalg.norm(line)
    perp = np.array([-line[1], line[0], 0.0])
    d_h = perp if float(np.dot(perp, u)) < 0.0 else -perp          # viewing direction pointing against u: the camera sits on the robot's side
    for spec in A_SPECS:
        for name, d in ((spec.name, d_h), (spec.name + "2", -d_h)):
            pos, q = _pose_toward(m, d, spec.elevation_deg, spec.distance)
            out.append({"name": name, "cam_pos": pos, "cam_quat": q, "c1": c1, "c2": c2, "same_as": None})
    return out
```

Everything else in `observe.py` stays byte-identical (including Task 3's appended block).

## 2. `pilot/tests/test_observe.py`

- In `test_camera_pose_family_geometry`, the last assertion becomes:
  `assert ORDER == ("A-S", "A-S2", "A-C", "A-C2", "S180", "S90", "S-90", "S0", "C180", "C0", "Ctop") and [v.name for v in FAMILY] == list(ORDER[4:])`
- In `test_candidate_views_look_at_the_midpoint_from_the_robot_side_perpendicular_to_the_line`:
  - names: `assert [v["name"] for v in views] == ["A-S", "A-S2", "A-C", "A-C2"] and all(v["same_as"] is None for v in views)`
  - keep every A-S assertion (index 0) as it is; add for the mirrored view `b = views[1]`: `assert abs(b["cam_pos"][1] - m[1]) < 1e-9 and b["cam_pos"][0] > m[0]` (the other perpendicular side, +x) and `assert abs(np.linalg.norm(b["cam_pos"][:2] - m) - 0.35 * np.cos(np.radians(55))) < 1e-9` and that it looks at m (same construction as for `a`).
  - the A-C distance check uses `views[2]`; add `abs(np.linalg.norm(views[3]["cam_pos"] - np.array([m[0], m[1], 0.47])) - 0.22) < 1e-9` and `views[3]["cam_pos"][0] > m[0]`.
  - single candidate: `assert [v["same_as"] for v in one] == ["S180", "S0", "C180", "C0"] and one[0]["cam_pos"][0] < -0.10 < one[1]["cam_pos"][0]` and, for each of the four, `np.allclose(one[k]["cam_pos"], camera_pose(c, u, fam)[0])` with `fam` the FAMILY entry named by `same_as` (import `camera_pose` and `FAMILY` in the test).
  - `candidate_views([], u) == []` stays.
- Add a TIER assertion to the family test: `from cap_pilot.observe import TIER; assert TIER["A-S"] == TIER["A-S2"] == "S" and TIER["A-C"] == TIER["A-C2"] == "C" and all(TIER[v.name] == v.tier for v in FAMILY)`.
- The slow tests of Task 3 are unaffected (they use FAMILY entries by name).

## 3. `pilot/cap_pilot/observe_measure.py`

Only docstrings: in `observe_object`, "The nine views of one doubt" -> "The eleven views of one doubt (four candidate-aware, seven of the family)"; in `measure_state_observe`'s docstring, if it says nine, say eleven. No code change (the view list comes from `candidate_views` + `FAMILY`).

## 4. `pilot/tests/test_observe_measure.py`

- In `test_measure_state_observe_rows`: the view-name assertion becomes the eleven names in `ORDER` (import `ORDER` from `cap_pilot.observe` and assert `[v["name"] for v in views] == list(ORDER)`); the availability pattern from the fake `observe_fn` (every third call unavailable) becomes `[True, True, False, True, True, False, True, True, False, True, True]`; `views[2]` is still the third view (A-C) and still hypothetical. Any count that depends on the number of views changes from 9 to 11 per observed object: "9 views" -> 11, "18 views" -> 22, the keep test's weakref count 36 -> 44, and the request budget `memo.n_calls` must be re-measured (expected `segment` and `point` 26 each for the two-object fixture; `segment_point` depends on which views' points fall outside the instances: measure it, update the assertion, and report the measured dict).
- Do not change any assertion by reasoning alone: measure the actual value first, then set the expected value, and list every changed number in your report.

## 5. `pilot/scripts/measure_observe.py`

- `PINNED = ("observe.py", "observe_measure.py", "grounding.py", "grounding_measure.py", "perception.py", "scene.py", "kinematics.py", "collision.py", "harness.py", "primitive.py", "amodal.py", "scenecfg.py")` and the `code` dict in `meta.json` gains `"scripts/measure_observe.py": _hash(os.path.abspath(__file__))`.
- `meta.json` gains `"perturbations": a.perturbations`.
- The invalid-state branch prints one line: `print(f"[{time.time()-t0:7.1f}s {i+1}/{len(jobs)}] {l.layout_id} k={k} INVALID {chk.message}", flush=True)` and counts it (`n_invalid`); the final line becomes `print("done", a.out, "observed objects", n_obs, "invalid states", n_invalid)`.
- Wrap the state loop in `try: ... finally: w.close(); scene.close()` so an exception mid-run still closes the writer and the scene (the `done` line stays inside the try, after the loop).

## 6. Verification

1. `pilot/run.sh pytest tests -q` (pure suite) — all pass; report the counts.
2. `PILOT_SLOW=1 pilot/run.sh pytest tests/test_observe.py -q` — all pass (GPU 1).
3. A one-state smoke with everything observed, into a fresh directory (servers are up; nothing else uses Molmo):
   `pilot/run.sh python scripts/measure_observe.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/observe_smoke2c --limit 1 --control-frac 1.0`
   Then check with a short Python read (scratchpad, not the repo): 3 rows; every observed object has 11 views in `ORDER`; `hypothetical == (not available)` everywhere; `meta.json` has the 13 `code` hashes and `perturbations`; print per view name the availability across the 3 objects and the adoption summary (view, with, landing).
4. Snapshot: `bash <workspace>/snap.sh amendA`.
