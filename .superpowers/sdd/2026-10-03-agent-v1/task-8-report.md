# Task 8 report: routines over the pilot modules (`agent/routines.py`)

Status: DONE_WITH_CONCERNS (all tests pass, slow test passed on its single run, code byte-identical to the brief; the concerns are observations on the brief's code, none blocks Task 9).
Snapshot: `task-8` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-8`).

## What I implemented

Transcribed the brief's three code blocks verbatim (extracted by line range from task-8-brief.md and checked with `diff`: byte-identical):

- `pilot/tests/_agent_fakes.py` (53 lines; sha1 2c2d2b92acef): `FakeScene(plannable=False)` (`table_top` 0.4368, `base_pos` (-0.51, 0, 0.42), `world_state()` fails unless plannable), `visible_everywhere(fh, center)`, `table()`, `fake_ctx(molmo, truth=None, tag="s0", pairs=None, scene=None) -> routines.Context`. Not collected by pytest (no `test_` prefix).
- `pilot/tests/test_agent_routines.py` (173 lines; sha1 a4a8e4415147): 8 fast tests and 1 slow simulator test, as in the brief.
- `pilot/cap_pilot/agent/routines.py` (426 lines; sha1 d2735ebd99ac): `HYPOTHESES_CAP = 8`, `SEARCH_AHEAD_M = 0.5`, `Context`, `shape_and_correction`, `CorrectedOBB`, `_image_id`, `_estimate`, `ground_home`, `_marks_for`, `_recheck_duplicates`, `verify_marked`, `view_plan`, `observe_view`, `_best_camera`, `_marks_dict`, `ask_user`, `clarify_pair`, `yes_no_check`, `plan_state`, `hypotheses`, `act`, `learn_from_contact`, `physical_evidence`.

TDD order followed: fakes and tests first (RED), then routines.py (GREEN), then the slow test once, then the fast suite once, then the snapshot.

## Tests run (commands from the repository root)

RED, before routines.py existed:
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q
E   ImportError: cannot import name 'routines' from 'cap_pilot.agent' (.../pilot/cap_pilot/agent/__init__.py)
ERROR tests/test_agent_routines.py
1 error in 0.16s
```
(The brief expected `ModuleNotFoundError`. The cause is the same missing module; the `from cap_pilot.agent import routines` form reports it as `ImportError`. Task 4 saw the same.)

GREEN, fast tests:
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q
........s                                                                [100%]
8 passed, 1 skipped, 5 warnings in 3.45s
```
The 5 warnings are the pre-existing DeprecationWarnings (robosuite x3, pyroki `Cost.create_factory`, typing_extensions).

Slow test, run once (servers already up; nothing else running; GPU 1 via run.sh):
```
$ PILOT_SLOW=1 pilot/run.sh pytest tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state -q -rA
.                                                                        [100%]
PASSED tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state
1 passed, 7 warnings in 26.20s
real 0m28.205s
```
Wall time 28.2 s (pytest 26.2 s; the brief estimated about one minute). The 7 warnings are the 5 pre-existing ones plus 2 UserWarnings raised during scene construction in third-party or pinned code: LIBERO's `torch.load` weights_only notice (benchmark/__init__.py:273) and scipy's "Gimbal lock detected" attributed to the test line `scene = Scene(config=cfg)`. Neither comes from routines.py. The test's assertions accept either act branch (blocked by a hypothesis, or an executed M-v4 call whose geometry is None or fitted); the run did not log which branch ran, whether the Ctop view was available, or the call's outcome. I did not re-run it to find out (one run only, as instructed).

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
291 passed, 52 skipped, 5 warnings in 42.13s
```
= 283 + 8 passed, 51 + 1 skipped, as expected.

## Files changed

Created: `pilot/cap_pilot/agent/routines.py`, `pilot/tests/_agent_fakes.py`, `pilot/tests/test_agent_routines.py`. Nothing else edited; no pinned module touched. `diff -rq snapshots/task-7 snapshots/task-8` also lists `docs/superpowers/specs/2026-10-03-agent-v1-design.md`: that is the controller's two-line edit (lines 155 and 164, the fixed-order policy ending in ActRaised, ruling R-20), timestamped 21:08:17, before my first write at 21:10:09. It is not mine.

## Deviations from the brief

None. Every pilot interface the brief assumes exists as written, so no wrapper was needed. Checked against the pinned source:
- `observe.reachability(kin, world, cam_pos, cam_quat, ctx_est, ctx_true)` returns all of `ik_ok, available, roll_deg, q, pairs_est, free_true, pairs_true, n_ik`.
- `observe.PosedWristCapture(scene).capture(q, scale, W, H)` returns a mutable `CameraFrame` dataclass, so `f1.name = view["name"]` works.
- `collision.KinematicWorld.check(q7, CheckContext) -> CollisionResult(free, pairs)`, where pairs are `(n1, n2, dist)` tuples.
- `observe_measure.single_view_estimate` hands any non-agentview frame to the estimator as the wrist key. `PoseEstimator.estimate_from_masks` never reads `prompts[name]`, so the fake estimator's two-name prompt dict is fine for `cream_cheese_1`.
- `perception.fit_obb` always returns `OBB.points`, and `yaw_from_obb` exists. `estimate_to_state(true_state, estimates, canonical, fallback, box_like)` reads `poses[name]` for every belief name, and every belief name is a movable.
- `amodal.shape_features`, `AmodalCorrector.correct(center_xy, f)`, `observation_from_contact(contact, c_raw_xy, points, f, z_band)` and `AmodalCorrector.observe(f, obs)` exist. `state()`/`load()` are not used here.
- `Primitive.rollout(state, obj, dest, seed) -> RolloutRecord.grasp_ok`, `Primitive.execute(obj, dest, call_id, rng, plan_state=)` and `Primitive.grasp_height(obj)` exist. `Primitive` has no `__slots__`, so `prim.last_record` can be set.
- `CallRecord.contact["gap_final"]` and `["held_after_lift"]` exist when `contact_close_steps > 0` (Read-first item 2). `Kin.fk_*` is not needed.

## Self-review

- Produces block checked with `inspect` against the imported module. All names exist with the brief's signatures: `HYPOTHESES_CAP` 8, `SEARCH_AHEAD_M` 0.5, the `Context` fields in order (`scene … clouds, save_image, shape_prior`), `shape_and_correction`, `CorrectedOBB(corrector, table_top).estimate(clouds, cam_xyz, cam_name, rng)`, `ground_home`, `verify_marked(…, belief=None)`, `view_plan(…, fallback_xy=None)`, `hypotheses(…, cap=8)`, `observe_view(…, grasp_target=True, hypotheses_capped=False, belief=None)`, `ask_user(…, kind="which", belief=None)`, `clarify_pair`, `yes_no_check`, `plan_state(…, hypothesis=None)`, `act(…, hypotheses_cap=8, refit=True)`, `learn_from_contact`, `physical_evidence`. Task 9 also uses `R.TIER`, `R.visible` and `R.stable_seed`; all three are module-level imports in routines.py. The fakes match the Produces list.
- Truth guard: I ran `persist.guard_record` (recursive) over the records the fakes produce: ground_home, verify_marked, ask_user ("which" and "on_table"), clarify_pair, the physical evidence payload, and `SceneBelief.to_dict()`. All pass and serialise to JSON. The simulator-only records (observe_view's agent record, act's info) contain no forbidden token by inspection. `free_true` and `pairs_true` sit only in observe_view's eval record.
- Truth touch points in routines.py, all as declared:
  - the oracle (`ctx.oracle`);
  - `reachability`'s true-state check, written to the eval record;
  - `plan_state`'s use of the true z, tilt and can yaw through `estimate_to_state` (spec Section 11, docstring);
  - the executor (physics and CallRecord, which the driver writes to eval).
- Test output is clean in the fast runs: only the 5 pre-existing DeprecationWarnings. No extra files: only the three named files are new; the scratch scripts live in my session scratchpad, outside the repository.

## Concerns (observations on the brief's code; none blocks, none changed)

1. A stale `ob.pose` can survive a leader change.
   - `plan_state` prefers `ob.pose` over the leader's centre, and nothing clears `ob.pose` when the leader changes.
   - `act(refit=True)` refits on every call, so the executor sees a stale pose only if that refit returns None. That needs a leader with no points and no voting clouds, or `fit_obb` rejecting the union; neither should happen with candidates built by `_estimate`.
   - The plan states Task 9 builds for view availability can also see the target's previous fitted pose after a re-perception, until the next act refits.
   - A one-line fix would be to store the leader id with the pose and ignore the pose when it differs (not applied: it changes behaviour).
2. The geometry estimate and the corrector mix camera regimes.
   - `act` fits the union of every image that votes for the leader. A target confirmed by ObserveView therefore includes the posed view's cloud (e.g. Ctop, which sees the top).
   - The shape features, the corrector's direction and the contact-learning key all come from the leader's home camera, or the agentview for a view-born leader.
   - Task 10 runs a live `AmodalCorrector("binned", "contact")`. Its k bins can therefore receive observations from clouds whose amodal bias differs from the home-camera clouds the pilot learned on. This follows spec 3.1 as written ("OBB of the union of the supporting clouds"); worth a ruling, or at least a logged count of posed-view clouds in `geometry`.
3. `verify_marked` on an object with no live candidate raises `IndexError` (`letters[0]`). Neither `choose_next` (absent routes to ObserveView, AskUser or Infeasible) nor Task 9's blocked-neighbour path (a blocked neighbour has 2 or more live candidates) reaches it.
4. `physical_evidence` detects closing on nothing only from `contact["gap_final"]`. With `contact_close_steps = 0` it never fires, because the `opening=` text is not parsed. Task 10's `--contact-close` defaults to 60, so v1 is unaffected.
5. Some return paths give fewer keys than the Produces block lists:
   - `ask_user`'s `on_table` path lacks `camera`, `n_visible`, `letters` and `bound`, and its no-visible path lacks `bound`;
   - `observe_view` lacks `candidate` and `flags` when a view is taken but grounds no mask.
   Task 9 reads only keys every path provides (`kind`, `answer`, `resolves`, `view`, `tier`, `available`).
6. The slow test passing does not show which act branch ran (see above).

## Fix round 1 (rulings R-21, R-22, R-23)

Status: DONE. Snapshot `task-8-fix1`; `task-8` is kept. `diff -rq task-8 task-8-fix1` lists only `pilot/cap_pilot/agent/routines.py` and `pilot/tests/test_agent_routines.py`.

### What changed

`pilot/cap_pilot/agent/routines.py` is the amended brief's Step 3 block, copied by line range (273-710) and checked byte-identical with `diff`. It has 438 lines (sha1 0588ff511ac5); the diff against task-8 is 30 changed lines.
- R-21, stale pose:
  - `act` stores `ob.pose = {"center", "yaw", "candidate": lead.id}`.
  - `plan_state` uses `ob.pose` only when `ob.pose.get("candidate") == cand.id`; otherwise it uses the candidate's centre and yaw.
  - `act` refits when the pose belongs to another candidate: `fitted = bool(refit or ob.pose is None or ob.pose.get("candidate") != lead.id)`.
- R-22, mixed views:
  - `act` collects the supporting cloud keys first and computes `home_only = all(image id's camera part in HOME_CAMS)`.
  - It calls `ctx.geometry.estimate(..., correct=home_only)` and sets `geo["home_only"]`. The not-fitted branch carries `"home_only": True`, and `geo_rec` adds `home_only`.
  - `CorrectedOBB.estimate(..., correct: bool = True)` passes no corrector when `correct` is False and adds `skipped: "mixed views"` to the info.
  - `learn_from_contact` returns None when `geometry.get("home_only") is False`.
- R-23, no live candidate: `verify_marked` returns a skipped record right after `_marks_for` when `cands` is empty: `skipped: "no live candidate"`, `resolves` False, `answers` [] and `images` [], with the status unchanged.

`pilot/tests/test_agent_routines.py` (242 lines, sha1 aadc7c0c0244) gains three fast tests and one assertion in the slow test:
- The three functions sit between `test_physical_evidence_from_a_call_record` and `SERVERS = ...`.
- Their imports are local to each function, so the module header is unchanged and the functions can be copied into the plan as they are.
- `tests/_agent_fakes.py` is unchanged. `FakeScene(plannable=True)`'s `SimpleNamespace` state cannot go through the real `estimate_to_state` (it has empty poses, and `type(state)(poses, robot_q)` fails), so the two plan-state tests give the FakeScene instance a real `WorldState` inline.

Covering tests:
- `test_verify_marked_without_live_candidates_is_skipped` (R-23): the only candidate is refuted. The record is skipped with `resolves` False, `answers` [] and status `absent`. The patched `ask_vocab`/`ask_yesno` recorders stay empty and the fake Molmo's `seen` stays empty, so Molmo is asked nothing.
- `test_plan_state_ignores_a_pose_of_another_candidate` (R-21, plan_state half): two candidates, the leader by id.
  - A pose tagged with the other candidate is ignored: the planning state places the object at the leader's centre (0, 0, 0.45).
  - Re-tagged with the leader's id, the pose (0.5, -0.4, 0.45) is used.
  - The check goes through the returned state's pose, built by the real `estimate_to_state`.
- `test_act_tags_the_pose_and_corrects_home_clouds_only` (R-21 act half and R-22): the controller said "extend the existing act test or add one assertion where cheap". The only existing act test is the slow one, whose view may or may not vote for the leader, so I added this separate fast test with a fake executor and a global corrector holding k = 0.5.
  - First act, with `refit=False` and a pose of another candidate: it is fitted, `home_only` is True, `ob.pose["candidate"]` is the leader's id, `corr_info.k` is 0.5, the centre is corrected away from `center_raw`, and the executor is planned on that corrected centre.
  - Then a posed-view cloud and vote (`s0:Ctop`) are added on the leader, and act runs again: `home_only` is False, `corr_info.skipped` is "mixed views", the centre equals `center_raw`, and `learn_from_contact` returns None before it reads the contact log. The fake `grasp_height` raises if it is reached.
- The slow test gains one assertion, after act: `info["geometry"] is None or (ob.pose["candidate"] == lead.id and info["geometry"]["home_only"] is (rec.get("candidate") != lead.id))`. Here `rec` is the observe_view record. The leader's supporting clouds include the posed view exactly when the Ctop image voted for the leader, so the assertion holds in every branch.

### Commands and output

RED: the new tests run against the unamended routines.py.
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q
FAILED tests/test_agent_routines.py::test_verify_marked_without_live_candidates_is_skipped     (IndexError: list index out of range, routines.py:161, letters[0])
FAILED tests/test_agent_routines.py::test_plan_state_ignores_a_pose_of_another_candidate      (assert False, line 149: the stale pose was used)
FAILED tests/test_agent_routines.py::test_act_tags_the_pose_and_corrects_home_clouds_only     (assert (False is True), line 182: fitted False, no refit)
3 failed, 8 passed, 1 skipped, 5 warnings in 3.46s
```
GREEN, after copying the amended block:
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q
11 passed, 1 skipped, 5 warnings in 3.40s
```
Only the five pre-existing DeprecationWarnings appear.

Mutation check of the new tests (nine single-edit mutants of the R-21/R-22/R-23 lines, run in a scratch copy of the package with run.sh's environment; the repository was not touched). Every mutant is caught, each by the intended test:
- M1: plan_state ignores the candidate tag. Caught by the plan_state test.
- M2: act does not refit a pose of another candidate. Caught by the act test.
- M3: act's pose carries no candidate. Caught by the act test.
- M4: act always corrects. Caught by the act test.
- M5: home_only is always True. Caught by the act test.
- M6: geo lacks home_only. Caught by the act test.
- M7: learn_from_contact ignores home_only. Caught by the act test.
- M8: CorrectedOBB ignores `correct`. Caught by the act test.
- M9: verify_marked without the skip. Caught by the verify test.

The unmutated copy gave 11 passed, 1 skipped. One line is not covered: the not-fitted branch's `"home_only": True`, the one-shot pose. A mutant setting it to False would survive: the one-shot arms would silently stop contact learning.

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
294 passed, 52 skipped, 5 warnings in 42.95s
```
This is 291 + 3 passed and 52 skipped, as expected.

Slow test, once more, because the act changes and the new assertion touch its path. Servers up, nothing else running:
```
$ PILOT_SLOW=1 pilot/run.sh pytest tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state -q -rA
PASSED tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state
1 passed, 7 warnings in 25.62s
real 0m27.620s
```
The 7 warnings are the 5 pre-existing ones plus the same two scene-construction UserWarnings as before. The gimbal-lock one is now attributed to line 215, the `Scene(config=cfg)` line, which moved down by the inserted tests. As before, the run does not log which act branch ran, or whether `home_only` was True or False; the new assertion holds either way.

### Notes for the controller

- A skipped VerifyMarked record carries `n_cands = n_cands_bin(0) = "1"` and `all_visible` False. If Task 9's main path ever booked `VerifyMarked.resolves` from a skipped record, the failure would land in that cell.
  - This is not reachable today: `choose_next` never offers VerifyMarked for an absent object, and the blocked-neighbour path books nothing.
  - A guard `if res.get("skipped")` before Task 9's `upd` would make it explicit.
- With R-21, a pose without `"candidate"` is refitted even with `refit=False`. Task 9's `oneshot_estimate` must set `"candidate"`, as you said, or the one-shot arms will act on a fit instead of the one-shot estimate.
- Status of the earlier concerns: 1, 2 and 3 are resolved by R-21, R-22 and R-23. Concerns 4 (closing on nothing needs the contact log), 5 (fewer keys on some paths; the skipped VerifyMarked record now adds a `skipped` key) and 6 (the slow test does not show its branch) are unchanged.

### Full text of the new test functions (as in pilot/tests/test_agent_routines.py)

```python
def test_verify_marked_without_live_candidates_is_skipped(monkeypatch):
    molmo = _FakeMolmo({}); ctx = fake_ctx(molmo)
    ob = ObjectBelief("tomato_sauce_1", "tomato sauce")
    c = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview"); ob.refuted.append(c.id); ob.update_status()
    assert ob.status == "absent" and ob.cands_for_marking() == []
    asked = []
    monkeypatch.setattr(R, "ask_vocab", lambda *a, **k: asked.append(("vocab", a)))
    monkeypatch.setattr(R, "ask_yesno", lambda *a, **k: asked.append(("yesno", a)))
    out = R.verify_marked(ctx, ob)
    assert out["skipped"] == "no live candidate" and out["resolves"] is False and out["answers"] == [] and out["status_after"] == "absent"
    assert asked == [] and molmo.seen == []                                          # no marked question, no pointing: Molmo is asked nothing


def test_plan_state_ignores_a_pose_of_another_candidate():
    from cap_pilot.scene import WorldState
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True))
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))   # z and tilt come from here
    sb = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects[ob.name] = ob
    lead = ob.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview")
    other = ob.add_candidate([0.2, 0.0, 0.45], None, None, 1.3, "agentview"); ob.update_status()
    assert ob.leader()[0] is lead                                                   # no votes: the tie goes by id
    ob.pose = {"center": [0.5, -0.4, 0.45], "yaw": 0.3, "candidate": other.id}      # fitted for the other candidate: stale for this leader
    st, _ = R.plan_state(ctx, sb)
    assert np.allclose(st.poses["tomato_sauce_1"][0], [0.0, 0.0, 0.45])           # the leader's own centre
    ob.pose["candidate"] = lead.id
    st, _ = R.plan_state(ctx, sb)
    assert np.allclose(st.poses["tomato_sauce_1"][0], [0.5, -0.4, 0.45])           # a pose fitted for the leader is used


def test_act_tags_the_pose_and_corrects_home_clouds_only():
    """R-21 and R-22 without the simulator: the fitted pose names its candidate, a pose of another candidate is refitted even with refit=False, and a
    posed view's cloud among the leader's supporting clouds leaves the centre uncorrected and skips contact learning."""
    from types import SimpleNamespace
    from cap_pilot.amodal import AmodalCorrector
    from cap_pilot.agent.belief import Witness
    from cap_pilot.scene import WorldState

    class Prim:                                                                      # the executor's interface act uses (no neighbour: no rollout)
        planned = []

        def execute(self, obj, dest, call_id, rng, plan_state=None):
            self.planned.append(plan_state)
            return SimpleNamespace(contact={"gap_final": 0.02})

        def grasp_height(self, obj):
            raise AssertionError("contact learning must stop before the contact log is read")

    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")
    ob = belief.objects["tomato_sauce_1"]; lead = ob.leader()[0]
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))
    ctx.prim = Prim(); ctx.corrector = AmodalCorrector("global", "contact"); ctx.corrector.obs[("all",)] = [(0.5, 1.0)]     # k = 0.5 for every shape
    ctx.geometry = R.CorrectedOBB(ctx.corrector, FakeScene.table_top)
    ob.pose = {"center": [0.5, -0.4, 0.45], "yaw": 0.0, "candidate": "tomato_sauce_1#9"}    # a pose of another candidate
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0), refit=False)
    g = info["geometry"]
    assert g["fitted"] is True and g["home_only"] is True and ob.pose["candidate"] == lead.id and g["corr_info"]["k"] == 0.5
    assert not np.allclose(g["center"][:2], g["center_raw"][:2]) and np.allclose(Prim.planned[-1].poses["tomato_sauce_1"][0][:2], g["center"][:2])
    ctx.clouds[("tomato_sauce_1", lead.id, "s0:Ctop")] = ctx.clouds[("tomato_sauce_1", lead.id, "s0:agentview")].copy()    # a posed view supports the leader too
    ob.vote("s0:Ctop", lead.id, Witness("s0:Ctop", "ObserveView", "Ctop"))
    rec, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    g = info["geometry"]
    assert g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views" and np.allclose(g["center"][:2], g["center_raw"][:2])
    assert R.learn_from_contact(ctx, rec, ctx._last_geometry, "tomato_sauce_1") is None
```

The slow test's added lines (after `assert (call is None and info["blocked"]) or ...`):
```python
        lead = ob.leader()[0]                                    # R-21, R-22: the fitted pose names the leader; mixed views iff the view voted for the leader
        assert info["geometry"] is None or (ob.pose["candidate"] == lead.id and info["geometry"]["home_only"] is (rec.get("candidate") != lead.id))
```

## Fix round 2 (rulings R-24, R-26, R-27)

Status: DONE. Snapshot `task-8-fix2`; `task-8` and `task-8-fix1` are kept.
`diff -rq task-8-fix1 task-8-fix2` lists:
- `pilot/cap_pilot/agent/routines.py` and `pilot/tests/test_agent_routines.py` (mine);
- `docs/superpowers/specs/2026-10-03-agent-v1-design.md`. That is the controller's spec alignment (R-24, R-26 and a knowledge-exclusion sentence), timestamped 21:56:36 together with the brief amendment. It is not mine.

### What changed

`pilot/cap_pilot/agent/routines.py` is the amended brief's Step 3 block, copied by line range (342-791) and checked byte-identical with `diff`. It has 450 lines (sha1 cfd9c49d5017).
- R-24, planning state:
  - A new constant `PARK_BEHIND_M = 2.0`.
  - `plan_state` gives every working object without a leader an estimate at `[base_x - 2.0, base_y, table_top]`, yaw 0.0, `failed` False, and lists it in `info["unperceived"]`. It returns `st, {**info, "unperceived": [...]}`.
  - The module docstring now names every place truth is read.
- R-26, the leaders' grasp:
  - `act` runs `r0 = ctx.prim.rollout(st, target, dest, stable_seed(call_id, "hyp", "leaders"))` on every call.
  - A hypothesis blocks when `not r.grasp_ok or (r0.grasp_ok and r.candidate_idx != r0.candidate_idx)`.
  - `out` gains `grasp_candidate` and `grasp_ok_leaders`.
- R-27, corrector camera: `keys` and `cams` (the image camera of each supporting cloud) are computed first.
  - With keys, `cam` is `robot0_eye_in_hand` if every cloud is a wrist cloud, else `agentview`, and `home_only = cams <= set(HOME_CAMS)`.
  - Without keys, `cam` and `home_only` come from `lead.camera`. A leader born in a posed view with no cloud is therefore no longer home-only.

`pilot/tests/test_agent_routines.py` has 325 lines (sha1 210c776796b0). `tests/_agent_fakes.py` is unchanged.
- Three new fast tests sit between `test_act_tags_the_pose_and_corrects_home_clouds_only` and `SERVERS = ...`. Their imports are local, so the module header is unchanged.
- In the fix-1 act test, the fake executor gains a `rollout` method returning `grasp_ok=True, candidate_idx=0`, and the class comment no longer says "no rollout".
  - R-26 rolls out the leaders' state on every `act`, so without this method that test raises `AttributeError`. No assertion changed.
- The slow test prints the act branch right after `act` and before its assertions, so a failure shows it too.

Covering tests:
- `test_plan_state_parks_an_unperceived_object_far_behind_the_base` (R-24): tomato sauce has a candidate; ketchup's only candidate is refuted, so it has no leader and is `absent`.
  - `info["unperceived"] == ["ketchup_1"]`.
  - Tomato sauce sits at its candidate's centre.
  - Ketchup sits at `(base_x - 2.0, base_y)`, not at its true (0.1, 0.2), checked through the state the real `estimate_to_state` returns.
- `test_act_blocks_when_a_hypothesis_chooses_another_grasp` (R-26): the target is grounded via the fakes. Ketchup is contested with two candidates, so there is one hypothesis: its other candidate. The fake `rollout` returns grasp candidate 0 under the leaders, and `alt` when ketchup sits at x = 0.3.
  - With `alt = 1`, `act` returns `(None, out)` with `blocked == ["ketchup_1"]`, `grasp_candidate == 0` and `grasp_ok_leaders` True, and executes nothing.
  - With `alt = 0`, it executes (`executed == ["c-1"]`, nothing blocked).
- `test_act_takes_the_corrector_camera_from_the_clouds` (R-27): `_FakeMolmoByCamera` points at the second text block in the agentview and the first in the wrist frame. So the candidate the agentview's text-top estimate created has no cloud of its own, and only the wrist image's cloud supports it. The test asserts this premise, then makes that candidate the task giver's pick.
  - `geometry.shape.cam` is `robot0_eye_in_hand` and `home_only` is True. Both home cameras share one pose in the fakes, so `cam` is the field that discriminates.
  - Second part, which goes beyond the request and covers R-27's no-cloud branch: a candidate born in a posed view (`Ctop`) with no supporting cloud becomes the pick. `shape.cam` is `agentview`, `home_only` is False, and `corr_info.skipped` is "mixed views".

### Commands and output

RED: the new tests run against the fix-1 routines.py.
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q --tb=line
E   KeyError: 'unperceived'                                               (line 208, the parks test)
E   assert (namespace(contact=None) is None)                              (line 241, the blocks test: act executed)
E   AssertionError: assert ('agentview' == 'robot0_eye_in_hand'           (line 263, the camera test)
3 failed, 11 passed, 1 skipped, 5 warnings in 3.46s
```
GREEN, after copying the block:
```
$ pilot/run.sh pytest tests/test_agent_routines.py -q
14 passed, 1 skipped, 5 warnings in 3.45s     (only the five pre-existing DeprecationWarnings; 3.51 s after the R-27 test's extension)
```
Mutation check: ten single-edit mutants of the fix-2 lines, run in a scratch copy of the package with run.sh's environment; the repository was not touched. The unmutated copy gave 14 passed, 1 skipped.
- N1: unperceived objects are not parked. Caught by the parks test.
- N2: objects are parked in front of the base. Caught by the parks test.
- N3: unperceived objects are not listed. Caught by the parks test.
- N4: a hypothesis blocks only on a failed rollout. Caught by the blocks test.
- N5: `grasp_candidate` is not reported. Caught by the blocks test.
- N6: `grasp_ok_leaders` is not reported. Caught by the blocks test.
- N7: the camera comes from the candidate, the old logic. Caught by the camera test.
- N8: the camera is always the agentview. Caught by the camera test.
- N9: `home_only` with keys is always True. Caught by the fix-1 act test.
- N10: `home_only` without keys is always True. Caught by the camera test. It first survived; I added the no-cloud part to the camera test, and N10 is caught since.

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
297 passed, 52 skipped, 5 warnings in 42.88s
```
This is 294 + 3 passed and 52 skipped, as expected.

Slow test, once (servers up, nothing else running):
```
$ PILOT_SLOW=1 pilot/run.sh pytest tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state -q -rA
act branch: {'view_available': True, 'view_candidate': 'ketchup_1#2', 'blocked': [], 'grasp_ok_leaders': False, 'grasp_candidate': None, 'hypotheses': 0,
             'hypotheses_capped': False, 'unperceived': [], 'home_only': True, 'executed': True, 'success': False, 'failure_stage': 'grasp_plan'}
PASSED tests/test_agent_routines.py::test_observe_view_and_act_on_a_scene2_state
1 passed, 7 warnings in 25.87s
real 0m27.909s
```
The 7 warnings are the 5 pre-existing ones plus the same two scene-construction UserWarnings; the gimbal-lock one is now at line 293, `Scene(config=cfg)`.

What the branch line says, for the first scene-2 layout (`scene2-ketchup_1-2028-000A`, band "blocked"):
- The Ctop view was available. Its estimate added a new target candidate (`ketchup_1#2`) that is not the leader, so the leader's supporting clouds are home-only and `home_only` is True.
- No neighbour was contested with two live candidates, so there were 0 hypotheses and nothing was blocked.
- Every working object had a leader, so nothing was parked.
- The leaders' rollout found no grasp (`grasp_ok_leaders` False). `act` executed anyway, as the brief's logic does when no hypothesis blocks, and the call failed at `grasp_plan`.

This is the "executed" branch of the test's first assertion. The seeds are fixed, so the earlier two runs very probably took the same branch, but they did not print it.

### Notes for the controller

- **The park's z is not used:** `estimate_to_state` keeps the true z for every estimate (spec 11), so a parked object sits at (base_x - 2, base_y, its true z) with its true orientation if it is a can. A box-like parked object takes `Rz(0) * canonical[name]`, so `ctx.canonical` must hold the name. The driver's canonical has every scene object; the fake ctx has `canonical={}`, so a fake test parking `cream_cheese_1` would raise `KeyError`.
- **`r0` approximates the executor's grasp:**
  - `execute` plans its own grasp, seeded `stable_seed(call_id, "g")`, on the same poses. The candidate order and the IK and Cartesian checks are deterministic.
  - The approach planner's RRT is seeded, and `plan_grasp` has a 4 s wall-clock budget, so under load the executor can still take another candidate than `r0`. `r0` also adds one planning rollout to every `act` call.
- **When `r0` fails** (no grasp under the leaders, as in this slow run):
  - A hypothesis whose rollout also fails blocks, naming its neighbours although the leaders' state fails too.
  - A hypothesis whose rollout succeeds does not block, and the executor runs on the leaders' state and fails at `grasp_plan`.
  - Both follow the brief's condition. A guard that skips execution when `r0` fails would save the executor's planning time, but the executor's failure record is also the physical evidence the verdict books, so I left it.

### Full text of the new test functions (as in pilot/tests/test_agent_routines.py)

```python
def test_plan_state_parks_an_unperceived_object_far_behind_the_base():
    from cap_pilot.scene import WorldState
    ctx = fake_ctx(_FakeMolmo({}), scene=FakeScene(plannable=True))
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.1, 0.2, 0.45]), q)}, np.zeros(7))
    sb = SceneBelief("scene1", "s0")
    seen = ObjectBelief("tomato_sauce_1", "tomato sauce"); sb.objects[seen.name] = seen; seen.add_candidate([0.0, 0.0, 0.45], None, None, 1.3, "agentview")
    gone = ObjectBelief("ketchup_1", "ketchup"); sb.objects[gone.name] = gone
    c = gone.add_candidate([0.1, 0.2, 0.45], None, None, 1.3, "agentview"); gone.refuted.append(c.id)       # its only candidate refuted: no leader
    seen.update_status(); gone.update_status()
    assert gone.leader()[0] is None and gone.status == "absent"
    st, info = R.plan_state(ctx, sb)
    assert info["unperceived"] == ["ketchup_1"] and np.allclose(st.poses["tomato_sauce_1"][0][:2], [0.0, 0.0])
    assert np.allclose(st.poses["ketchup_1"][0][:2], [FakeScene.base_pos[0] - 2.0, FakeScene.base_pos[1]])    # 2 m behind the base, not its true (0.1, 0.2)


def test_act_blocks_when_a_hypothesis_chooses_another_grasp():
    """R-26: the executor takes the first feasible grasp under the leaders; an alternative neighbour candidate under which the rollout takes another grasp
    blocks the act although that rollout succeeds."""
    from types import SimpleNamespace
    from cap_pilot.scene import WorldState

    class Prim:                                                                      # grasp candidate 0, or `alt` when the ketchup sits on its other candidate
        def __init__(self):
            self.alt, self.executed = 1, []

        def rollout(self, st, obj, dest, seed):
            on_other = bool(np.isclose(st.poses["ketchup_1"][0][0], 0.3))
            return SimpleNamespace(grasp_ok=True, candidate_idx=(self.alt if on_other else 0))

        def execute(self, obj, dest, call_id, rng, plan_state=None):
            self.executed.append(call_id)
            return SimpleNamespace(contact=None)

    molmo = _FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")
    k = ObjectBelief("ketchup_1", "ketchup"); belief.objects[k.name] = k
    k.add_candidate([0.2, 0.0, 0.45], None, None, 3.0, "agentview"); k.add_candidate([0.3, 0.0, 0.45], None, None, 3.0, "agentview"); k.update_status()
    hyps, capped = R.hypotheses(belief, "tomato_sauce_1")
    assert k.status == "contested" and capped is False and len(hyps) == 1 and hyps[0]["ketchup_1"] is k.candidates[1]
    q = np.array([1.0, 0.0, 0.0, 0.0])
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), q), "ketchup_1": (np.array([0.9, -0.9, 0.45]), q)}, np.zeros(7))
    ctx.prim = Prim(); ctx.geometry = R.CorrectedOBB(None, FakeScene.table_top)
    call, out = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0))
    assert call is None and out["blocked"] == ["ketchup_1"] and out["grasp_candidate"] == 0 and out["grasp_ok_leaders"] is True and ctx.prim.executed == []
    ctx.prim.alt = 0                                                                 # the alternative allows the same grasp: nothing blocks
    call, out = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    assert call is not None and out["blocked"] == [] and out["grasp_candidate"] == 0 and ctx.prim.executed == ["c-1"]


def test_act_takes_the_corrector_camera_from_the_clouds():
    """R-27: the leader was created by the agentview's text-top estimate (no cloud of its own) and only the wrist image's cloud supports it, so the shape
    features and the corrector's camera are the wrist camera's. A leader without any supporting cloud takes them from its own camera: born in a posed
    view, it is not home-only and its centre is not corrected."""
    from types import SimpleNamespace
    from cap_pilot.scene import WorldState
    from tests.test_grounding import _FakeMolmoByCamera
    molmo = _FakeMolmoByCamera({"tomato sauce": [((90, 30), "agentview: the second block"), ((30, 30), "wrist: the first block")]})
    ctx = fake_ctx(molmo, scene=FakeScene(plannable=True)); belief = SceneBelief("scene1", "s0")
    cams = R.ground_home(ctx, belief, ["tomato_sauce_1"], "tomato_sauce_1")["tomato_sauce_1"]["cameras"]
    ob = belief.objects["tomato_sauce_1"]; top = next(c for c in ob.candidates if c.id == cams["agentview"]["top"])
    assert top.camera == "agentview" and cams["robot0_eye_in_hand"]["chosen"] == top.id and [key[2] for key in ctx.clouds if key[1] == top.id] == ["s0:robot0_eye_in_hand"]
    ob.human = top.id; ob.update_status()                                            # the task giver's pick leads
    ctx.scene.world_state = lambda: WorldState({"tomato_sauce_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))
    ctx.prim = SimpleNamespace(rollout=lambda *a: SimpleNamespace(grasp_ok=True, candidate_idx=0), execute=lambda *a, **kw: SimpleNamespace(contact=None))
    ctx.geometry = R.CorrectedOBB(None, FakeScene.table_top)
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-0", np.random.default_rng(0))
    assert info["geometry"]["shape"]["cam"] == "robot0_eye_in_hand" and info["geometry"]["home_only"] is True
    born = ob.add_candidate([0.0, 0.3, 0.45], None, None, 1.3, "Ctop", points=top.points.copy()); ob.human = born.id      # no supporting cloud, born in a posed view
    _, info = R.act(ctx, belief, "tomato_sauce_1", None, "c-1", np.random.default_rng(0))
    g = info["geometry"]
    assert g["shape"]["cam"] == "agentview" and g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views"
```

The fix-1 act test's fake executor, as changed (the `rollout` method is new and the class comment is shortened):
```python
    class Prim:                                                                      # the executor's interface act uses
        planned = []

        def rollout(self, st, obj, dest, seed):                                      # the leaders' grasp (R-26); no neighbour, no hypothesis
            return SimpleNamespace(grasp_ok=True, candidate_idx=0)
```

The slow test's added print (right after `call, info = R.act(...)`):
```python
        print("act branch:", {"view_available": rec["available"], "view_candidate": rec.get("candidate"), "blocked": info["blocked"],
                              "grasp_ok_leaders": info["grasp_ok_leaders"], "grasp_candidate": info["grasp_candidate"], "hypotheses": info["hypotheses"],
                              "hypotheses_capped": info["hypotheses_capped"], "unperceived": info["plan_state_info"]["unperceived"],
                              "home_only": (None if info["geometry"] is None else info["geometry"]["home_only"]), "executed": call is not None,
                              "success": (None if call is None else call.success), "failure_stage": (None if call is None else call.failure_stage)})
```
