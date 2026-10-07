# Task 9 report: the step loop (`agent/loop.py`)

Status: DONE_WITH_CONCERNS. Snapshot: `task-9` (base `task-3-fix2`).

## What I implemented

I transcribed the brief's Step 1 test block and Step 3 code block, each copied by line range from `task-9-brief.md` and checked byte-identical with `diff`:
- tests: brief lines 20-183, now `pilot/tests/test_agent_loop.py` (164 lines, sha1 793d31c308bf);
- code: brief lines 194-489, now `pilot/cap_pilot/agent/loop.py` (296 lines, sha1 512d5d0d89dd).

The module holds:
- `ARMS`, `MAX_ACTIONS = 16`, `VIEW_CHECK_S = 0.5` and `DESTS`;
- `StepConfig` and `step_config`;
- the `TextAsHybrid` adapter and `oneshot_estimate`;
- `AgentStep` with `prepare_state` and `run`, plus the helpers `_fallback_xy`, `_view_plan`, `_options`, `_reperceive`, `_observe` and `_landing`.

Every line the brief's code runs worked against the real modules on the first run, so no fix was needed and no wrapper was added.

## Commands and output

RED (tests written, no `loop.py`):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
E   ImportError: cannot import name 'loop' from 'cap_pilot.agent' (/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/__init__.py)
1 error in 0.15s
```
The brief expected `ModuleNotFoundError`. `from cap_pilot.agent import loop` raises its parent class `ImportError` with this message, so the difference is cosmetic; Task 4 saw the same.

GREEN (brief Step 4):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
.......                                                                  [100%]
7 passed, 5 warnings in 3.36s
```
The 5 warnings are the pre-existing DeprecationWarnings: robosuite `warn` three times, pyroki `Cost.create_factory`, and typing_extensions.

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
304 passed, 52 skipped, 5 warnings in 43.57s
```
That is 297 + 7 passed and 52 skipped, as expected.

Snapshot:
```
$ bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-9
/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-9
```
`diff -rq snapshots/task-3-fix2 snapshots/task-9` lists the two new files and `docs/superpowers/specs/2026-10-03-agent-v1-design.md`. The spec difference is one added blank line at line 302, timestamped 22:16:47, before my first write at 22:25:10. It is the controller's edit, not mine.

## Files changed

Created:
- `pilot/cap_pilot/agent/loop.py`
- `pilot/tests/test_agent_loop.py`

Nothing else in the repository was created or edited. `diff -rq` against the base snapshot over every snapshot path shows only these two files under `pilot/`. My probe scripts live in the session scratchpad (`scratchpad/t9/`), outside the repository.

## Deviations from the brief

None: both files are byte-identical to the brief's blocks. Four behaviour problems are listed under Concerns with a proposed one-line fix each. I did not apply them, because each one changes behaviour and the dispatch asks to be asked first.

## Self-review

- **Produces block** (checked with `inspect` on the imported module):
  - `ARMS` holds the nine arms in the brief's order; `step_config("B3", ...)` raises `ValueError`.
  - `step_config(arm: str, ask_cost: float) -> StepConfig`.
  - `StepConfig` fields, in order: arm, oneshot, grounding, policy, ask_allowed, observe_allowed, verify_allowed, proactive, learn, abstain_without_ask, ask_cost, budget.
  - Per-arm flags, as the brief states:
    - B0 and B1 are one-shot (text and hybrid grounding).
    - B2-fixed uses the fixed policy, B2-frozen has learn False, B2-noask has ask_allowed False and abstain_without_ask True.
    - proactive is False for B0, B1, B2-noask and B2-noproactive.
    - Every arm has `Budget(2, 1, 1)`.
  - `TextAsHybrid(sam3)`: `.ground_camera(fr, src, prompt, cam) -> CamChoice`, `.masks(frames, prompt, frames_hi=None)`, `.molmo = None`.
  - `oneshot_estimate(ctx, grounder, belief, names) -> dict`.
  - `AgentStep(ctx, cfg, writer_agent, writer_eval, truth_xy, base, store=None, eval_base=None)`, `.prepare_state(belief, working, target) -> dict`, `.run(belief, target, dest, call_id, plan, call_index, rng) -> dict`.
  - Two parameter names differ from the Produces text: `cfg` (Produces `cfg_step`) and `src` (Produces `fh`). Task 10's driver passes both positionally (`AgentStep(ctx, scfg, wa, we, truth, base, store=store, eval_base=eval_base)`), and `from cap_pilot.agent.loop import AgentStep, ARMS, step_config` resolves.
- **Truth guard on the agent record:**
  - The brief's tests run `guard_record` on the confirmed-target record.
  - In probes I also guarded and wrote, through `harness.Writer`, the records of the paths the tests leave out: the real `verify_marked` (vocab form), `ask_user` "which", the `B2-noask` abstention, the blocked re-act, B0 and the proactive clarification.
  - All pass. No agent-record key contains "true", "truth" or "err".
  - The case row written through a real `Store` passes `append_case`'s guard.
- **Eval record:** it holds the truth fields: home_leader_landing, target_right_before_act, acted_on_wrong, candidate_landings, resolution_landings, free_true_views, oracle_log, call_success, native_success, failure_stage, call. The layout's labels (`band`, `clearance`) come in through `eval_base` and never reach the agent record; the test asserts that.
- **Paths beyond the brief's tests** (scratch probes, fake executor, every assertion printed):
  - B0 asks Molmo nothing (0 calls). Its `ground_camera` returns `used="text"` with the top instance (score 0.6, 100 px). The step acts with `refit=False`.
  - The proactive clarification grounds both names of the pair. It records `scene1:ketchup~tomato sauce` with tag `s0`, appends the pair key to `clarified`, and asks nothing in the next `prepare_state`. The id reaches the agent record's `proactive`.
  - A contested target with an unresolving VerifyMarked (1.2 s), an available unresolving view (3.5 s) and an AskUser (30 s) acts at a total `time_s` of 46.7 s (12 s simulated). It updates VerifyMarked.resolves, ObserveView.available, ObserveView.resolves and Act.success. The three resolution landings are recorded.
  - A blocked act runs VerifyMarked on the blocked neighbour, then re-acts with `call_id + "-r"` and `hypotheses_cap=0` (13.2 s).
  - `B2-noask` with every view unavailable takes VerifyMarked, the 11 views (0.5 s each) and ActRaised, then abstains (6.7 s, 13 actions).
  - The fixed order takes the 11 views in `ORDER`, then AskUser, then Act (13 actions, within `MAX_ACTIONS = 16`).
  - `_fallback_xy` returns the mean of the other objects' live candidate centres ([0.2, 0.0] from (0.1, 0.2) and (0.3, -0.2), the refuted candidate left out), and `view_plan`'s Ctop sits over it.
- **Test output:** pristine apart from the 5 pre-existing DeprecationWarnings.

## Concerns (observations on the brief's code; none applied)

1. **The closed-on-nothing retry is unreachable (an R-15 artifact).**
   - The retry branch reads `phys = evidence[-1].payload`. Since R-15, the loop appends `Evidence("agreement", ...)` after the physical item, so `evidence[-1]` is the agreement item and `phys.get("closed_on_nothing")` is always None.
   - Probe A (confirmed target, the executor fails at `grasp_exec` with gap 0.001):
     - evidence = [physical, agreement]; the physical payload has `closed_on_nothing: True`; the verdict is `failure` with reason `closed_on_nothing`;
     - yet `retry` is None, `refuted` = [], the actions are just ['Act'], and `grasp_attempts` = 1 although no retry ran.
   - The leader is never refuted, and the pending identity claims are booked as failures (correct) without the retry the spec plans.
   - Proposed fix: `phys = next(e.payload for e in reversed(evidence) if e.kind == "physical")`. Also consider incrementing `grasp_attempts` only when a retry branch is taken.
   - No brief test covers either retry branch.
2. **B2-noverify gets VerifyMarked back after a re-perception.**
   - The arm sets `counters.verified = True` only when the counters are created. The lift/transport retry then sets `counters.verified = False` (R-20).
   - Probe B (B2-noverify, failure at `lift`, re-grounding leaves the target contested) gives actions `['Act', 'VerifyMarked', 'ObserveView' x7, 'AskUser', 'Act']`, with one `verify_marked` call in the arm that must never run it.
   - Proposed fix: `counters.verified = not cfg.verify_allowed`.
3. **Stale pre-drop votes after `_reperceive` (needs a ruling).**
   - `_reperceive` adds the new images' votes, but the old images' votes stay on the target. If the dropped object moved more than AGREE_M, the old candidate keeps 2 votes and the new one gets 2.
   - Probe C, with the real `_reperceive` over fake captures and the soup moved to the other block about 5 cm away:
     - status before: confirmed, {#0: 2};
     - after: contested, votes {s0:agentview: #0, s0:wrist: #0, s0+r:agentview: #1, s0+r:wrist: #1}, and the leader is #0, the pre-drop position (ties go by id);
     - a VerifyMarked whose answer picks #1 on both new images leaves everything unchanged (contested, leader #0), because it can only re-cast the new image ids.
   - So after such a drop only a question (or a third vote from a posed view, which still leaves the target contested) moves the leader, and the no-ask arm acts raised or abstains on a stale belief.
   - Options: remove the target's votes and witnesses from earlier tags in `_reperceive` (the world changed, so those images no longer describe it), or start the target's ObjectBelief afresh (keeping `refuted`).
4. **Memo id reuse after `_reperceive`.**
   - `Memo` keys on `(id(rgb), prompt)`. `_reperceive` releases the previous frames by reassigning `ctx.frames` and `ctx.frames_hi`; it does not clear the Memo.
   - In a later call of a plan (`ci > 0`), the driver holds no other reference to those frames. A later capture in the same step (a posed ObserveView, which grounds the same target prompt) can then receive a released array's id and be served the old frame's text masks or point.
   - Probe D: in 24 of 50 trials of exactly this allocation pattern (release the 1x and 2x frames, then two new captures), a new rgb array reused a released id.
   - At `ci == 0` the driver's `frames0` keep the old frames alive, so the first call is safe.
   - Proposed fix: `ctx.keep.extend([*ctx.frames.values(), *ctx.frames_hi.values()])` before the reassignment. This is the documented purpose of `Context.keep` and changes nothing in a run without the collision.
5. **Truth is stale within a step after an executed act (cross-task with Task 10).**
   - Task 10's driver refreshes `truth` after `step.run` returns.
   - After a failed lift or transport that moved the object, everything later in the same step reads the pre-call truth: the re-perception, any AskUser (the oracle reads the same dict), and the eval landings of the retried act (`target_right_before_act`, `acted_on_wrong`).
   - Possible fix: an optional `refresh_truth` callable on `AgentStep`, called after every executed act; the driver passes its `refresh_truth`.
6. **The grasp retry reuses `call_id`.**
   - The second execution runs under the same id (probe B: `['l-0-direct-0', 'l-0-direct-0']`). `prim.last_record` is overwritten, so `calls.eval.jsonl` keeps only the retry's CallRecord and the eval record's `call` describes only the last attempt; `time_s` does sum both.
   - The blocked re-act already uses `call_id + "-r"`. A distinct suffix (for example `-g`) and keeping the first record would preserve both.
7. **Minor record observations:**
   - `n_cands_home` is computed when the record is built, after ObserveView may have added candidates; `status_home` is taken at the start.
   - `"proactive": self.proactive_log` is the live list. The written line is unaffected, but the returned record changes when a later `prepare_state` of the state extends the log.
   - The VerifyMarked runs on blocked neighbours are charged 1.2 s each, but their answers and statuses leave no trace beyond the `blocked` list.
   - The proactive questions asked in `prepare_state` land in the `oracle_log` of the state's first step eval record (plan `direct`, call 0), not in later branches. The E-3 count should use the agent record's `proactive` ids, as the brief intends.
   - B0 and B1 have `learn=True`, so they update Act.success, the knowledge extents and the corrector in their own store (the spec's "frozen" ablation freezes only the capability table, which matches).

## Fix round (pre-review): rulings R-28 to R-33

Status: DONE_WITH_CONCERNS. Snapshot `task-9-fix1` (`task-9` kept). `diff -rq task-9 task-9-fix1` lists exactly three files: `pilot/cap_pilot/agent/loop.py`, `pilot/tests/test_agent_loop.py` and `pilot/tests/_agent_fakes.py`.

### What changed

- **`pilot/cap_pilot/agent/loop.py`:** the amended brief's Step 3 block (lines 194-503), copied by line range and checked byte-identical with `diff` (310 lines, sha1 393f66973890). It contains:
  - R-28: the retry branch reads the physical item.
  - R-29: `counters.verified = not cfg.verify_allowed` after the re-perception.
  - R-30 and R-31: `_reperceive` keeps the old frame dicts in `ctx.keep`, then clears the target's votes and witnesses before grounding again.
  - R-32: `_refresh_truth()` runs after every executed act.
  - R-33: `self.call_records` collects every executed attempt; `attempt_id` is `call_id`, then `{call_id}-a2`, and the blocked re-act uses `attempt_id + "-r"`.
- **`pilot/tests/test_agent_loop.py`:** the brief's seven tests are unchanged (the first 164 lines are identical to the brief's Step 1 block). Three tests are appended (lines 165-281). Their imports are local to each function, so the module header is unchanged and the functions copy into the plan as they are. 281 lines, sha1 74a0a956bf6c.
- **`pilot/tests/_agent_fakes.py`:** the smallest helper, as the dispatch allowed (57 lines, sha1 5c2d9ef34047).
  - Why it was needed: R-32 calls `ctx.scene.world_state()` after every executed act, and the default `FakeScene()` raised "this fake test never plans". Against the amended `loop.py` with the old fakes, 4 of the 7 brief tests failed (the four that act; log below).
  - The helper: `FakeScene` gains `positions` (its `world_state()` reports those objects at those positions, read at each call), and `fake_ctx`'s default scene is `FakeScene(positions=t)`, the test's own truth dict. With it the seven brief tests pass unchanged.
  - No test relied on the default scene raising (`grep "never plans\|raises(AssertionError"` over `pilot/tests` finds only unrelated `test_harness` lines). The routines tests are unchanged: 14 passed, 1 skipped.
  - `FakeScene(plannable=True)` still reports no poses.

```diff
--- task-9/pilot/tests/_agent_fakes.py	2026-10-03 22:31:26.938662520 -0500
+++ task-9-fix1/pilot/tests/_agent_fakes.py	2026-10-03 22:48:33.034176003 -0500
@@ -20,14 +20,18 @@
 
 
 class FakeScene:
-    """The scene attributes the routines read without the simulator. `world_state` fails the test unless `plannable` (then: no poses)."""
+    """The scene attributes the routines read without the simulator. `world_state` fails the test unless `positions` is given (then: those objects at
+    those positions, read at each call, identity quaternion; the loop's truth refresh reads them) or `plannable` (then: no poses)."""
     table_top = 0.4368
     base_pos = np.array([-0.51, 0.0, 0.42])
 
-    def __init__(self, plannable: bool = False):
-        self.plannable = plannable
+    def __init__(self, plannable: bool = False, positions: dict | None = None):
+        self.plannable, self.positions = plannable, positions
 
     def world_state(self):
+        if self.positions is not None:
+            q = np.array([1.0, 0.0, 0.0, 0.0])
+            return SimpleNamespace(poses={n: (np.asarray(p, float), q) for n, p in self.positions.items()}, robot_q=np.zeros(7))
         if not self.plannable:
             raise AssertionError("this fake test never plans")
         return SimpleNamespace(poses={}, robot_q=np.zeros(7))
@@ -44,10 +48,10 @@
 
 def fake_ctx(molmo, truth: dict | None = None, tag: str = "s0", pairs: set | None = None, scene=None) -> R.Context:
     """A Context for scene 1's names over the synthetic frames (1x: tests.test_observe_measure._fr, 2x: tests.test_grounding._frames). The oracle reads
-    `truth` itself (the same dict object), so a test can change it in place."""
+    `truth` itself (the same dict object), so a test can change it in place; the default scene's world state reports the same dict's positions."""
     memo, est, hybrid = _setup(molmo)
     t = {} if truth is None else truth
-    return R.Context(scene=(scene if scene is not None else FakeScene()), est=est, hybrid=hybrid, molmo=molmo, kin=None, world=None, prim=None,
+    return R.Context(scene=(scene if scene is not None else FakeScene(positions=t)), est=est, hybrid=hybrid, molmo=molmo, kin=None, world=None, prim=None,
                      cfg=SCENES["scene1"], canonical={}, table=table(), knowledge=Knowledge("scene1"), oracle=OracleTaskGiver(lambda: t), geometry=None,
                      corrector=None, pairs=(PAIRS if pairs is None else pairs), vocab=VOCAB, frames=_fr(), frames_hi=_frames(128, 96), tag=tag, keep=[],
                      clouds={}, save_image=None)
```

### What the new tests cover

| ruling | test that fails when the amended line is reverted alone (mutation check below) |
|---|---|
| R-28 physical item | `test_closed_on_nothing_refutes_the_leader_and_retries` |
| R-29 `verified = not verify_allowed` | `test_reperceive_drops_stale_votes_and_keeps_frames` (B2-noverify; with the old line, VerifyMarked scores 0.2 and would run) |
| R-30 votes cleared / witnesses cleared | `test_reperceive_drops_stale_votes_and_keeps_frames` (both clears separately) |
| R-31 `ctx.keep` | `test_reperceive_drops_stale_votes_and_keeps_frames` |
| R-32 refresh / movable filter | `test_truth_refreshes_after_an_executed_call`; the refresh also via `test_reperceive_...`, where the task giver must answer from the moved position |
| R-33 attempt ids / `call_records` | `test_closed_on_nothing_...` and `test_reperceive_...` (ids); all three new tests (`call_records`) |

### Commands and output

Amended `loop.py` with the old fakes:
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
E           AssertionError: this fake test never plans        (x4)
FAILED tests/test_agent_loop.py::test_loop_confirmed_target_acts_and_updates
FAILED tests/test_agent_loop.py::test_loop_contested_target_verifies_then_acts_and_pending_updates_follow_the_verdict
FAILED tests/test_agent_loop.py::test_ambiguous_verdict_updates_nothing - Ass...
FAILED tests/test_agent_loop.py::test_oneshot_arm_acts_on_its_pose_without_refit
4 failed, 3 passed, 5 warnings in 3.54s
```
After the fakes helper:
```
$ pilot/run.sh pytest tests/test_agent_loop.py tests/test_agent_routines.py -q
21 passed, 1 skipped, 5 warnings in 3.40s
```
RED: the ten tests against the pre-amendment `loop.py` (snapshot `task-9`, sha1 512d5d0d89dd). I ran this in a scratch copy of the pilot tree (`cap_pilot`, `tests`, `run.sh`, `pytest.ini`), so the repository was untouched.
```
$ ./run.sh pytest tests/test_agent_loop.py -q        (scratch tree)
E       AssertionError: assert (['Act'] == ['Act', 'VerifyMarked', 'Act']          (no retry: R-28)
E       AssertionError: assert (Candidate(id='alphabet_soup_1#0', ...) is not Candidate(id='alphabet_soup_1#0', ...))   (the stale candidate still leads: R-30)
E       AttributeError: 'AgentStep' object has no attribute 'call_records'           (R-33)
FAILED tests/test_agent_loop.py::test_closed_on_nothing_refutes_the_leader_and_retries
FAILED tests/test_agent_loop.py::test_reperceive_drops_stale_votes_and_keeps_frames
FAILED tests/test_agent_loop.py::test_truth_refreshes_after_an_executed_call
3 failed, 7 passed, 5 warnings in 3.74s
```
GREEN (the dispatch's command):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
10 passed, 5 warnings in 3.38s
```
The 5 warnings are the pre-existing DeprecationWarnings (robosuite x3, pyroki, typing_extensions), listed and checked.

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
307 passed, 52 skipped, 5 warnings in 42.66s
```
That is 304 + 3 passed and 52 skipped, as expected.

**Mutation check.** In a scratch copy, each amended line was reverted on its own and the ten tests were run:

| mutant | result |
|---|---|
| M1 R-28: `phys = evidence[-1].payload` | caught: closed_on_nothing test |
| M2 R-29: `counters.verified = False` | caught: reperceive test |
| M3 R-30: votes not cleared | caught: reperceive test |
| M4 R-30: witnesses not cleared | caught: reperceive test |
| M5 R-31: no `ctx.keep.extend` | caught: reperceive test |
| M6 R-32: no `_refresh_truth()` | caught: reperceive test and truth test |
| M7 R-32: movable filter dropped | caught: truth test |
| M8 R-33: `attempt_id = call_id` | caught: closed_on_nothing and reperceive tests |
| M9 R-33: no `call_records.append` | caught: all three new tests |
| M10 R-33: blocked re-act id `call_id + "-r"` | survives (no test has a blocked act on a retry attempt) |

The brief's seven tests never failed under any mutant. The unmutated copy gives 10 passed.

### Full text of the new test functions (as in the file)

```python


def test_closed_on_nothing_refutes_the_leader_and_retries(tmp_path, monkeypatch):
    """R-28 and R-33: the fingers close on nothing, so the leader is refuted; the one live candidate left is verified and acted on as attempt -a2."""
    truth = {"alphabet_soup_1": (0.3, 0.3, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
    step, wa, we = _step(ctx, "B2-noobserve", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    first = ob.leader()[0]
    second = ob.add_candidate([0.3, 0.3, 0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview", points=np.zeros((30, 3)))     # live, no image votes for it
    for c in ob.candidates:
        c.flags = {}
    ob.update_status(); assert ob.status == "confirmed" and ob.leader()[0] is first

    def fake_verify(ctx_, ob_, **kw):                                      # both home images answer 'yes' for the one live candidate
        before = ob_.status
        for img in ("s0:agentview", "s0:robot0_eye_in_hand"):
            ob_.vote(img, second.id, ob_.witnesses[img])
        after = ob_.update_status()
        return {"n_cands": "1", "all_visible": True, "answers": [], "status_before": before, "status_after": after, "resolves": after == "confirmed", "images": []}
    calls = []

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        calls.append((cid, b.objects[t].leader()[0].id))
        if len(calls) == 1:                                                # gap below 4 mm at grasp_exec: closed on nothing
            r = _Rec(False); r.failure_stage, r.contact = "grasp_exec", {"gap_final": 0.001, "held_after_lift": False}
            return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "verify_marked", fake_verify)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert [a["routine"] for a in rec["actions"]] == ["Act", "VerifyMarked", "Act"] and rec["actions"][0]["result"]["retry"] == "leader refuted"
    assert ob.refuted == [first.id] and rec["grasp_attempts"] == 1 and calls == [("l-0-direct-0", first.id), ("l-0-direct-0-a2", second.id)]
    assert [r.success for r in step.call_records] == [False, True] and rec["outcome_agent"] == "success"
    ev = _eval(tmp_path)
    assert ev["target_right_before_act"] is True and ev["call"]["sim_seconds"] == 12.0


def test_reperceive_drops_stale_votes_and_keeps_frames(tmp_path, monkeypatch):
    """R-29, R-30, R-31 (and R-32 for the task giver): the soup slips at lift and lands next to the sauce. The re-perception keeps the old frames alive,
    drops the old images' votes, so the new grounding alone decides the leader; D contests it, and the no-VerifyMarked arm asks instead of verifying."""
    from tests.test_grounding import _frames
    from tests.test_observe_measure import _fr, _truth
    blocks = _truth(_fr())                                                 # centres of the two fake text blocks
    a, b = blocks["alphabet_soup_1"], blocks["tomato_sauce_1"]
    world = {"alphabet_soup_1": a, "tomato_sauce_1": b}                    # what the simulator would report
    truth = dict(world)
    molmo = _FakeMolmo(SOUP)
    ctx = fake_ctx(molmo, truth, pairs=set(), scene=FakeScene(positions=world))
    ctx.est.capture_views = lambda seg=False, scale=1: _fr() if scale == 1 else _frames(128, 96)     # new captures: new arrays
    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]; old = ob.leader()[0]
    assert ob.status == "confirmed" and np.linalg.norm(old.xy - np.asarray(a)[:2]) < 0.03
    sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
    sauce.add_candidate(b, [0.07, 0.07, 0.1], None, 3.0, "agentview"); sauce.update_status()
    old_frames, old_hi = ctx.frames, ctx.frames_hi
    after = {}
    reperceive = step._reperceive

    def spy(belief_, target):
        reperceive(belief_, target); o = belief_.objects[target]
        after.update(votes=dict(o.votes), witnesses=set(o.witnesses), leader=o.leader()[0], status=o.status)
    calls, verified = [], []

    def fake_act(ctx_, bel, t, d, cid, rng, **kw):
        calls.append(cid)
        if len(calls) == 1:                                                # failure at lift; the soup now lies on the other block
            world["alphabet_soup_1"] = b; molmo.answers["alphabet soup"] = ((90, 30), "<points coords=\"1 1 90 30\">alphabet soup</points>")
        return _Rec(len(calls) > 1), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(step, "_reperceive", spy)
    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: verified.append(ob_.name) or {"skipped": "recorded by the test"})
    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])        # no posed view offered: the question is the other resolution left
    monkeypatch.setattr(R, "visible", visible_everywhere)
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    new = after["leader"]
    assert new is not old and np.linalg.norm(new.xy - np.asarray(b)[:2]) < 0.03                        # the new grounding's votes decide the leader
    assert set(after["votes"]) == after["witnesses"] == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"} and set(after["votes"].values()) == {new.id}   # old votes gone
    assert after["status"] == "contested" and any(k is old_frames for k in ctx.keep) and any(k is old_hi for k in ctx.keep)
    assert rec["actions"][0]["result"]["retry"] == "re-perceived" and [x["routine"] for x in rec["actions"]] == ["Act", "AskUser", "Act"] and verified == []
    assert ob.human == new.id and calls == ["l-0-direct-0", "l-0-direct-0-a2"] and len(step.call_records) == 2 and rec["outcome_agent"] == "success"
    assert _eval(tmp_path)["target_right_before_act"] is True


def test_truth_refreshes_after_an_executed_call(tmp_path, monkeypatch):
    """R-32: after an executed call the step's truth dict (the task giver's too) holds the simulator's new positions of the scene's movables."""
    world = {"alphabet_soup_1": (0.0, 0.0, 0.45), "milk_1": (0.9, 0.9, 0.45)}          # milk_1 is not a scene-1 movable: never copied
    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set(), scene=FakeScene(positions=world))
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()

    def fake_act(ctx_, b, t, d, cid, rng, **kw):                          # the executor pushes the soup 10 cm and fails before grasping: no retry
        world["alphabet_soup_1"] = (0.1, 0.0, 0.45)
        r = _Rec(False); r.failure_stage = "grasp_plan"
        return r, {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    assert step._landing(ob.candidates[0]) == "alphabet_soup_1"
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    assert rec["acted"] is True and rec["outcome_agent"] == "failure" and len(step.call_records) == 1
    assert set(truth) == {"alphabet_soup_1"} and np.allclose(truth["alphabet_soup_1"], [0.1, 0.0, 0.45])      # refreshed in place
    assert step._landing(ob.candidates[0]) == "<nowhere>" and step._landing(SimpleNamespace(center=[0.1, 0.0, 0.45])) == "alphabet_soup_1"
    marks = {"A": {"center": [0.0, 0.0, 0.45], "visible": True}, "B": {"center": [0.1, 0.0, 0.45], "visible": True}}
    assert ctx.oracle.answer({"kind": "which", "object": "alphabet_soup_1", "prompt": "alphabet soup", "marks": marks})["answer"] == "B"
```

### New concern raised by the amendment (needs a ruling): R-32 makes the eval record judge every executed act against the post-act truth

The eval record's landings (`home_leader_landing`, `target_right_before_act`, `acted_on_wrong`, `candidate_landings`) are computed when the record is built at the end of `run`. Since R-32, `self.truth` has by then been refreshed after the last executed act.

After any successful act, the target's truth is the basket. So a correct act is scored as acting on a wrong body, and gate E-2 (`target_right_before_act` at least 0.90, `acted_on_wrong` fewer than under B1; Task 10 `agent_stats.identity_metrics`) would fail by construction.

Scratch probe against the amended code (confirmed soup at (0, 0); the fake executor places it in the basket and succeeds):
```
R-32: outcome success | leader centre [0.0, 0.0, 0.45] | truth before the act (0, 0) | after [0.5 0.5 0.5]
R-32: eval home_leader_landing <nowhere> | target_right_before_act False | acted_on_wrong True | candidate_landings {'alphabet_soup_1#0': '<nowhere>'}
```

**Proposed fix (not applied; it changes the brief's code).** Take the home landing at the start of `run`, and the act's landings just before each act, against the truth of that moment. R-32 has already refreshed that truth after any earlier executed act in the step, so the retried act after a drop is still judged on the moved positions, which was the point of R-32.
- `resolution_landings` are already computed inline and do not change.
- With the fix, the `lead = ob.leader()[0]` line before `eval_rec` is no longer used.
- With the fix applied in a scratch copy, the ten tests above still pass and the probe reads `home_leader_landing alphabet_soup_1 | target_right_before_act True | acted_on_wrong False | candidate_landings {'alphabet_soup_1#0': 'alphabet_soup_1'}`.

```diff
--- loop.py (as amended, task-9-fix1)	2026-10-03 22:45:26.677374941 -0500
+++ loop.py (proposed)	2026-10-03 22:46:42.180699994 -0500
@@ -185,6 +185,7 @@
         resolution_landings = []
         home_leader = ob.leader()[0]
         status_home = ob.status
+        home_landing, pre_act = self._landing(home_leader), None             # eval only: landings are taken before an executed call moves the scene
         policy = choose_next if cfg.policy == "ev" else fixed_order_policy
 
         def upd(routine, cond, success, weight):
@@ -241,6 +242,7 @@
                 evidence.append(pre); time_s += table.cost("YesNoCheck")
             status_before_act = ob.status
             cbin = belief.clearance_bin(target)                       # the Act key from the belief (spec 2, amended at pre-flight)
+            pre_act = {"leader": self._landing(ob.leader()[0]), "candidates": {c.id: self._landing(c) for c in ob.candidates}}   # eval only: the scene this act meets
             attempt_id = call_id if counters.grasp_attempts == 0 else f"{call_id}-a{counters.grasp_attempts + 1}"   # a grasp retry is its own executor call (R-33)
             rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id, rng, refit=not cfg.oneshot)
             if rec_call is None and info.get("blocked"):
@@ -299,8 +301,8 @@
             self.store.append_case({"call_id": call_id, "target": target, "arm": cfg.arm, "outcome": outcome, "belief": ob.to_dict(), "actions": actions, "verdict": (None if verdict is None else verdict.to_dict())})
         lead = ob.leader()[0]
         eval_rec = {**self.base, **self.eval_base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "arm": cfg.arm,
-                    "home_leader_landing": self._landing(home_leader), "target_right_before_act": (self._landing(lead) == target) if acted else None,
-                    "acted_on_wrong": bool(acted and self._landing(lead) != target), "candidate_landings": {c.id: self._landing(c) for c in ob.candidates},
+                    "home_leader_landing": home_landing, "target_right_before_act": (pre_act["leader"] == target) if acted else None,
+                    "acted_on_wrong": bool(acted and pre_act["leader"] != target), "candidate_landings": (pre_act["candidates"] if acted else {c.id: self._landing(c) for c in ob.candidates}),
                     "resolution_landings": resolution_landings, "free_true_views": self._eval_views, "oracle_log": list(ctx.oracle.log),
                     "call_success": (None if rec_call is None else bool(rec_call.success)), "native_success": (None if rec_call is None else rec_call.native_success),
                     "failure_stage": (None if rec_call is None else rec_call.failure_stage), "outcome_agent": outcome,
```
A test to add with the fix. It fails against the amended code (`AssertionError: assert ('<nowhere>' == 'alphabet_soup_1'`, 1 failed, 10 passed) and passes with it (11 passed):
```python
def test_eval_landings_are_taken_before_the_act_moves_the_scene(tmp_path, monkeypatch):
    """The executed call places the soup in the basket and R-32 refreshes the truth; the eval record still describes the scene the act met."""
    world = {"alphabet_soup_1": (0.0, 0.0, 0.45), "basket_1": (0.5, 0.5, 0.45)}
    truth = dict(world)
    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set(), scene=FakeScene(positions=world))
    step, wa, we = _step(ctx, "B2", tmp_path, truth)
    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
    ob = belief.objects["alphabet_soup_1"]
    for c in ob.candidates:
        c.center = [0.0, 0.0, 0.45]; c.flags = {}
    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()

    def fake_act(ctx_, b, t, d, cid, rng, **kw):
        world["alphabet_soup_1"] = (0.5, 0.5, 0.50)                       # placed in the basket
        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
    monkeypatch.setattr(R, "act", fake_act)
    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
    wa.close(); we.close()
    ev = _eval(tmp_path)
    assert rec["outcome_agent"] == "success" and np.allclose(truth["alphabet_soup_1"], [0.5, 0.5, 0.5])
    assert ev["home_leader_landing"] == "alphabet_soup_1" and ev["target_right_before_act"] is True and ev["acted_on_wrong"] is False
    assert ev["candidate_landings"] == {ob.candidates[0].id: "alphabet_soup_1"}
```

### Other observations (not applied)

1. **R-30 leaves `ob.human` in place.**
   - A task giver's pick made before the drop still leads after the re-perception. `leader()` puts the pick first and `update_status()` calls the object confirmed, even when both new images vote for another candidate.
   - Scratch probe (pick on the soup's pre-drop candidate, then the soup moves to the other block and `_reperceive` runs):
     ```
     human: True | leader is the pre-drop pick: True | status confirmed | votes {'s0+r:agentview': 'alphabet_soup_1#1', 's0+r:robot0_eye_in_hand': 'alphabet_soup_1#1'}
     ```
   - Both an in-step AskUser and the proactive `clarify_pair` set `ob.human`, so a confusable target hits this. The retry would then act on the pre-drop position.
   - Proposed: `ob.human = None` beside the votes clear. The name's binding (its shape bin) is knowledge about the name, not the position, and stays.
2. **The blocked re-act id on a retry attempt (`-a2-r`) is not pinned by a test** (mutant M10).
3. **`grasp_attempts` still counts a retry that did not run.** The counter is incremented before the branch checks, so a failure with no retry branch (for example `grasp_plan`, as in `test_truth_refreshes_after_an_executed_call`) records 1 retry. R-28 changed the evidence read only; this is a record-semantics point, left as the brief has it.
4. **R-32 reads the simulator's true poses inside `AgentStep`.** They only enter `self.truth`, which feeds the oracle and the eval landings. No agent decision reads `self.truth`, and every agent record still passes the guard: `run` guards each record before writing, and all ten tests pass through it.

## Fix round 2 (pre-review): rulings R-34 and R-35

Status: DONE. Snapshot `task-9-fix2` (`task-9` and `task-9-fix1` kept). `diff -rq task-9-fix1 task-9-fix2` lists `pilot/cap_pilot/agent/loop.py` and `pilot/tests/test_agent_loop.py`; `_agent_fakes.py` is unchanged. Per the dispatch I edited `loop.py` directly: 312 lines, sha1 292acd972aa7. The test file is 309 lines, sha1 134f4eb7721c. Concern 3 is deferred by ruling and left unchanged.

### Code changes (`loop.py`, `task-9-fix1` -> `task-9-fix2`)

- **R-34:**
  - `home_leader_landing` is taken at the start of `run`, against the truth the driver refreshed before the step.
  - Right before each act (after `cbin`, before `R.act`, so never after `_refresh_truth`), `pre_act` stores the leader's landing and every candidate's landing against the truth of that moment. `target_right_before_act`, `acted_on_wrong` and, for an acted step, `candidate_landings` read it. A step that never executed an act keeps the end-of-step candidate landings; no refresh ran in that case.
  - The `lead = ob.leader()[0]` line before `eval_rec` was no longer used and is removed.
  - `resolution_landings` are unchanged. Each entry is still taken inline right after its routine (VerifyMarked, ObserveView, AskUser), before the act that follows. After an executed act they read the refreshed truth, which is the scene the routine looked at.
  - The agent record does not change.
- **R-35:** `_reperceive` sets `ob.human = None` before clearing the votes, with the one-line comment the ruling asked for. The `_reperceive` docstring is unchanged; the comment carries the reason.

```diff
--- task-9-fix1/pilot/cap_pilot/agent/loop.py	2026-10-03 22:48:33.021175948 -0500
+++ task-9-fix2/pilot/cap_pilot/agent/loop.py	2026-10-03 22:56:20.686560766 -0500
@@ -145,6 +145,7 @@
         ctx.frames, ctx.frames_hi = ctx.est.capture_views(seg=False), ctx.est.capture_views(seg=False, scale=2)
         ctx.tag = ctx.tag + "+r"
         ob = belief.objects[target]
+        ob.human = None                                              # a pick names a position that no longer holds; the identity knowledge survives in the binding (R-35)
         ob.votes.clear(); ob.witnesses.clear(); ob.update_status()
         R.ground_home(ctx, belief, [target], target)
 
@@ -185,6 +186,7 @@
         resolution_landings = []
         home_leader = ob.leader()[0]
         status_home = ob.status
+        home_landing, pre_act = self._landing(home_leader), None            # eval only: landings are taken before an executed call moves the scene (R-34)
         policy = choose_next if cfg.policy == "ev" else fixed_order_policy
 
         def upd(routine, cond, success, weight):
@@ -241,6 +243,7 @@
                 evidence.append(pre); time_s += table.cost("YesNoCheck")
             status_before_act = ob.status
             cbin = belief.clearance_bin(target)                       # the Act key from the belief (spec 2, amended at pre-flight)
+            pre_act = {"leader": self._landing(ob.leader()[0]), "candidates": {c.id: self._landing(c) for c in ob.candidates}}   # eval only: the scene this act meets (R-34)
             attempt_id = call_id if counters.grasp_attempts == 0 else f"{call_id}-a{counters.grasp_attempts + 1}"   # a grasp retry is its own executor call (R-33)
             rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id, rng, refit=not cfg.oneshot)
             if rec_call is None and info.get("blocked"):
@@ -297,10 +300,9 @@
         self.wa.write(agent_rec)
         if outcome != "success" and self.store is not None:
             self.store.append_case({"call_id": call_id, "target": target, "arm": cfg.arm, "outcome": outcome, "belief": ob.to_dict(), "actions": actions, "verdict": (None if verdict is None else verdict.to_dict())})
-        lead = ob.leader()[0]
         eval_rec = {**self.base, **self.eval_base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "arm": cfg.arm,
-                    "home_leader_landing": self._landing(home_leader), "target_right_before_act": (self._landing(lead) == target) if acted else None,
-                    "acted_on_wrong": bool(acted and self._landing(lead) != target), "candidate_landings": {c.id: self._landing(c) for c in ob.candidates},
+                    "home_leader_landing": home_landing, "target_right_before_act": (pre_act["leader"] == target) if acted else None,
+                    "acted_on_wrong": bool(acted and pre_act["leader"] != target), "candidate_landings": (pre_act["candidates"] if acted else {c.id: self._landing(c) for c in ob.candidates}),
                     "resolution_landings": resolution_landings, "free_true_views": self._eval_views, "oracle_log": list(ctx.oracle.log),
                     "call_success": (None if rec_call is None else bool(rec_call.success)), "native_success": (None if rec_call is None else rec_call.native_success),
                     "failure_stage": (None if rec_call is None else rec_call.failure_stage), "outcome_agent": outcome,
```

One slip to report, fixed before any official run. My R-34 edit of the `cbin` region dropped the space in the next line, leaving `attempt_id =call_id` (the editor tool stripped the trailing space of my replacement string). Python accepted it and the tests passed, but it no longer matched the brief's line. My mutation script caught it, because its M8 patch text no longer matched. I restored the space and checked the line is identical to `task-9-fix1`. The diff above shows no other change on that line. The GREEN, fast-suite and snapshot runs below were taken after the fix.

### Test changes (`test_agent_loop.py`)

- **`test_reperceive_drops_stale_votes_and_keeps_frames`, extended for R-35:**
  - The task giver's pick is set on the soup's pre-drop candidate (`ob.human = old.id`) before the step.
  - The spy records `ob.human` right after `_reperceive`, and the test asserts it is None and that the leader is the new candidate.
  - Its last assertion now also checks `home_leader_landing == "alphabet_soup_1"`: R-34's home landing describes the scene before the drop, while the soup has moved by the end of the step.
  - Docstring updated.
- **New `test_eval_landings_are_taken_before_the_act_moves_the_scene` (R-34 pinning test):**
  - A confirmed soup at (0, 0); `FakeScene(positions=world)` reports the world, and the fake executor moves the soup into the basket (0.5, 0.5) and succeeds.
  - After the step the truth holds the basket position (R-32), and the eval record gives `home_leader_landing` = soup, `target_right_before_act` True, `acted_on_wrong` False and `candidate_landings` = {leader: soup}.
- The brief's seven tests are still unchanged (the first 164 lines are identical to the brief's Step 1 block).

```diff
--- task-9-fix1/pilot/tests/test_agent_loop.py	2026-10-03 22:48:33.034176003 -0500
+++ task-9-fix2/pilot/tests/test_agent_loop.py	2026-10-03 22:56:20.700560924 -0500
@@ -205,8 +205,9 @@
 
 
 def test_reperceive_drops_stale_votes_and_keeps_frames(tmp_path, monkeypatch):
-    """R-29, R-30, R-31 (and R-32 for the task giver): the soup slips at lift and lands next to the sauce. The re-perception keeps the old frames alive,
-    drops the old images' votes, so the new grounding alone decides the leader; D contests it, and the no-VerifyMarked arm asks instead of verifying."""
+    """R-29, R-30, R-31, R-35 (and R-32, R-34 for the task giver and the landings): the soup slips at lift and lands next to the sauce. The re-perception
+    keeps the old frames alive, drops the old images' votes and the task giver's pre-drop pick, so the new grounding alone decides the leader; D contests
+    it, and the no-VerifyMarked arm asks instead of verifying."""
     from tests.test_grounding import _frames
     from tests.test_observe_measure import _fr, _truth
     blocks = _truth(_fr())                                                 # centres of the two fake text blocks
@@ -219,6 +220,7 @@
     step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
     belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
     ob = belief.objects["alphabet_soup_1"]; old = ob.leader()[0]
+    ob.human = old.id; ob.update_status()                                  # the task giver picked it before the drop
     assert ob.status == "confirmed" and np.linalg.norm(old.xy - np.asarray(a)[:2]) < 0.03
     sauce = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[sauce.name] = sauce
     sauce.add_candidate(b, [0.07, 0.07, 0.1], None, 3.0, "agentview"); sauce.update_status()
@@ -228,7 +230,7 @@
 
     def spy(belief_, target):
         reperceive(belief_, target); o = belief_.objects[target]
-        after.update(votes=dict(o.votes), witnesses=set(o.witnesses), leader=o.leader()[0], status=o.status)
+        after.update(votes=dict(o.votes), witnesses=set(o.witnesses), human=o.human, leader=o.leader()[0], status=o.status)
     calls, verified = [], []
 
     def fake_act(ctx_, bel, t, d, cid, rng, **kw):
@@ -245,12 +247,13 @@
     rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
     wa.close(); we.close()
     new = after["leader"]
-    assert new is not old and np.linalg.norm(new.xy - np.asarray(b)[:2]) < 0.03                        # the new grounding's votes decide the leader
+    assert after["human"] is None and new is not old and np.linalg.norm(new.xy - np.asarray(b)[:2]) < 0.03    # no pre-drop pick: the new votes decide
     assert set(after["votes"]) == after["witnesses"] == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"} and set(after["votes"].values()) == {new.id}   # old votes gone
     assert after["status"] == "contested" and any(k is old_frames for k in ctx.keep) and any(k is old_hi for k in ctx.keep)
     assert rec["actions"][0]["result"]["retry"] == "re-perceived" and [x["routine"] for x in rec["actions"]] == ["Act", "AskUser", "Act"] and verified == []
     assert ob.human == new.id and calls == ["l-0-direct-0", "l-0-direct-0-a2"] and len(step.call_records) == 2 and rec["outcome_agent"] == "success"
-    assert _eval(tmp_path)["target_right_before_act"] is True
+    ev = _eval(tmp_path)
+    assert ev["target_right_before_act"] is True and ev["home_leader_landing"] == "alphabet_soup_1"     # the home landing describes the scene before the drop
 
 
 def test_truth_refreshes_after_an_executed_call(tmp_path, monkeypatch):
@@ -279,3 +282,28 @@
     assert step._landing(ob.candidates[0]) == "<nowhere>" and step._landing(SimpleNamespace(center=[0.1, 0.0, 0.45])) == "alphabet_soup_1"
     marks = {"A": {"center": [0.0, 0.0, 0.45], "visible": True}, "B": {"center": [0.1, 0.0, 0.45], "visible": True}}
     assert ctx.oracle.answer({"kind": "which", "object": "alphabet_soup_1", "prompt": "alphabet soup", "marks": marks})["answer"] == "B"
+
+
+def test_eval_landings_are_taken_before_the_act_moves_the_scene(tmp_path, monkeypatch):
+    """R-34: the executed call places the soup in the basket and R-32 refreshes the truth; the eval record still describes the scene the act met."""
+    world = {"alphabet_soup_1": (0.0, 0.0, 0.45), "basket_1": (0.5, 0.5, 0.45)}
+    truth = dict(world)
+    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set(), scene=FakeScene(positions=world))
+    step, wa, we = _step(ctx, "B2", tmp_path, truth)
+    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
+    ob = belief.objects["alphabet_soup_1"]
+    for c in ob.candidates:
+        c.center = [0.0, 0.0, 0.45]; c.flags = {}
+    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": ob.candidates[0].id}; ob.update_status()
+
+    def fake_act(ctx_, b, t, d, cid, rng, **kw):
+        world["alphabet_soup_1"] = (0.5, 0.5, 0.50)                       # placed in the basket
+        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
+    monkeypatch.setattr(R, "act", fake_act)
+    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
+    rec = step.run(belief, "alphabet_soup_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
+    wa.close(); we.close()
+    ev = _eval(tmp_path)
+    assert rec["outcome_agent"] == "success" and np.allclose(truth["alphabet_soup_1"], [0.5, 0.5, 0.5])
+    assert ev["home_leader_landing"] == "alphabet_soup_1" and ev["target_right_before_act"] is True and ev["acted_on_wrong"] is False
+    assert ev["candidate_landings"] == {ob.candidates[0].id: "alphabet_soup_1"}
```

### Commands and output

RED (tests changed, `loop.py` still at `task-9-fix1`, sha1 393f66973890):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
E       AssertionError: assert ('alphabet_soup_1#0' is None)          (the pre-drop pick survives the re-perception: R-35)
E       AssertionError: assert ('<nowhere>' == 'alphabet_soup_1'      (home landing taken after the basket move: R-34)
FAILED tests/test_agent_loop.py::test_reperceive_drops_stale_votes_and_keeps_frames
FAILED tests/test_agent_loop.py::test_eval_landings_are_taken_before_the_act_moves_the_scene
2 failed, 9 passed, 5 warnings in 3.44s
```
GREEN (the dispatch's command, after the code changes and the whitespace fix):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
11 passed, 5 warnings in 3.35s
```
The 5 warnings are the pre-existing DeprecationWarnings (robosuite x3, pyroki, typing_extensions), listed.

Fast suite, once:
```
$ pilot/run.sh pytest tests -q
308 passed, 52 skipped, 5 warnings in 42.57s
```

**Mutation check.** In a scratch copy, each changed line was reverted alone and the eleven tests were run; the earlier rounds' mutants were re-checked on the new code:

| mutant | result |
|---|---|
| M11 R-35: pick kept (`ob.human = None` removed) | caught: reperceive test |
| M12 R-34: `home_leader_landing` taken at the end | caught: reperceive test and pinning test |
| M13 R-34: `target_right_before_act` from the end-of-step leader | caught: pinning test |
| M14 R-34: `acted_on_wrong` from the end-of-step leader | caught: pinning test |
| M15 R-34: `candidate_landings` taken at the end | caught: pinning test |
| M16 R-34: `pre_act` retaken after `_refresh_truth()` | caught: pinning test |
| M1 to M9 (R-28 to R-33) | each still caught (M6 now by three tests) |
| M10 (blocked re-act id `-a2-r`) | survives: concern 3, deferred by ruling |

The unmutated copy gives 11 passed. The brief's seven tests never failed under any mutant.

### Self-review

- **The R-34 landings never read a truth refreshed after the act they describe.** `pre_act` is assigned before every `R.act` call, and `acted` can only become True after such a call. So `pre_act` is set whenever the eval record reads it.
- **The blocked path keeps the right `pre_act`.** It re-acts without recomputing `pre_act`. The neighbours' VerifyMarked between the two `R.act` calls changes their votes and the D flags, never the target's leader, so the snapshot still describes the act that executed.
- **After a retry, the eval record describes the second act.** `target_right_before_act` and `acted_on_wrong` then come from the second act's pre-act landing, which uses the truth refreshed after the first act (the moved soup in the reperceive test, True there).
- **The agent record is unchanged and still guarded before every write.**

## Fix round 1 (post-review): rulings R-36 to R-42

Status: DONE_WITH_CONCERNS (one observation on R-42 needs a ruling). Snapshot `task-9-fix3` (`task-9`, `-fix1`, `-fix2` kept).

Files changed (`diff -rq task-9-fix2 task-9-fix3`):
- `pilot/cap_pilot/agent/loop.py`: 333 lines, sha1 914940ec4095.
- `pilot/cap_pilot/agent/routines.py`: 451 lines, sha1 a9ebddeb1459.
- `pilot/tests/test_agent_loop.py`: 404 lines, sha1 7ddde6decb8f.
- The diff also lists `docs/superpowers/specs/2026-10-03-agent-v1-design.md`. That is the controller's ablation-row edit for R-39 (timestamp 23:20:08), made before my first action in this round (23:25:00). It is not mine.

`_agent_fakes.py` is unchanged. Concern 3 is deferred by ruling and left unchanged.

### The changes, per ruling (full diffs below)

- **R-36: every executed attempt counts** (`loop.py`).
  - Just before each act, from the pre-act truth, the loop builds `attempt = {attempt_id, leader_landing, candidate_landings}`.
  - It is appended to `attempts` when that act executes, next to `self.call_records`, so `attempts[i]` describes `call_records[i]`. A blocked act's executed re-act records its `-r` id.
  - The eval record gains `attempts`:
    - `acted_on_wrong = any(attempt wrong)`;
    - `target_right_before_act = all(attempts right)`, None when nothing executed;
    - `candidate_landings` = the last attempt's (or the end-of-step landings when nothing executed).
  - The `pre_act` variable of R-34 is gone; `attempt` replaces it.
- **R-37: the charged cost on every action** (`loop.py`).
  - A local `charge(rec, seconds)` is now the only place `time_s` grows. It adds the same seconds to the action record's `cost_s`, so every action's `cost_s` is exactly what it added.
  - Every action record starts with `cost_s` 0.0 and `resolution` False. This overwrites `Action.to_dict()`'s predicted `cost_s`; `score`, `p_now` and `p_r` stay.
  - `resolution` is set True only next to `counters.resolutions += 1` (VerifyMarked when not skipped, an available ObserveView).
  - The Act / ActRaised record gets `pre_checks` (the wrist yes/no `{"routine": "YesNoCheck", "cost_s": 0.3}` and each blocked neighbour's `{"routine": "VerifyMarked", "target": n, "cost_s": 1.2}`). Its `cost_s` is those plus the executor's seconds.
  - The one-shot record gets the executor's seconds, `resolution` False and empty `pre_checks`.
- **R-38: a re-perceived wrist image is not a home image** (`routines.py` and `loop.py`).
  - `routines.Context` gains `nonhome_images: set = field(default_factory=set)`.
  - In `act`, `home_only = cams <= set(HOME_CAMS) and not any(k[2] in ctx.nonhome_images for k in keys)`.
  - `_reperceive` adds `f"{ctx.tag}:robot0_eye_in_hand"` after the tag change, and its docstring says why. The agentview stays a home image.
  - I left the corrector-camera line unchanged ("stays as ruled"); see the observations below.
- **R-39** (`step_config`): B2-noask is removed from the proactive exclusion, so it keeps `proactive=True`.
- **R-40** (`_reperceive`): `self._views = None`.
- **R-41** (`run`): `on_table_yes` records a yes to "on the table?". An `Infeasible` from the policy after that yes ends the step `abstained`, with `a_rec["result"] = {"reason": "on the table but not found"}`. `infeasible` stays for a "no" answer, or when no such question was answered.
- **R-42** (`run`): a skipped AskUser (`res.get("skipped")`) records its result and continues, with no `counters.questions` increment and no time.

```diff
--- task-9-fix2/pilot/cap_pilot/agent/routines.py	2026-10-03 22:57:24.198253897 -0500
+++ task-9-fix3/pilot/cap_pilot/agent/routines.py	2026-10-03 23:31:36.065720668 -0500
@@ -32,6 +32,7 @@
     clouds: dict = field(default_factory=dict)     # (object, candidate id, image id) -> cloud of that image's voting mask (spec 3.1)
     save_image: object = None                      # callable(name, rgb) -> path, or None
     shape_prior: dict = field(default_factory=dict)  # prompt -> expected shape bin from the language prior (logged only in v1, spec 3.3)
+    nonhome_images: set = field(default_factory=set)  # image ids of a camera away from its home pose (a re-perception's wrist image): never home-only (R-38)
 
 
 def shape_and_correction(corrector, points, center, cam_xyz, cam_name: str, table_top: float) -> tuple:
@@ -390,7 +391,7 @@
     cams = {k[2].rsplit(":", 1)[-1] for k in keys}
     if keys:                                                                             # the corrector's camera is the one the fitted clouds come from (R-27, as the pilot's principal_camera)
         cam = "robot0_eye_in_hand" if cams <= {"robot0_eye_in_hand"} else "agentview"
-        home_only = cams <= set(HOME_CAMS)                                               # a posed view's cloud changes the viewing direction the corrector was learned for (R-22)
+        home_only = cams <= set(HOME_CAMS) and not any(k[2] in ctx.nonhome_images for k in keys)   # a posed view's cloud changes the viewing direction the corrector was learned for (R-22, R-38)
     else:
         cam = lead.camera if lead.camera in HOME_CAMS else "agentview"
         home_only = lead.camera in HOME_CAMS
--- task-9-fix2/pilot/cap_pilot/agent/loop.py	2026-10-03 22:57:24.198253897 -0500
+++ task-9-fix3/pilot/cap_pilot/agent/loop.py	2026-10-03 23:31:36.066720673 -0500
@@ -42,7 +42,7 @@
     if arm not in ARMS:
         raise ValueError(f"unknown arm {arm}; one of {ARMS}")
     c = StepConfig(arm, oneshot=arm in ("B0", "B1"), grounding=("text" if arm == "B0" else "hybrid"), policy=("fixed" if arm == "B2-fixed" else "ev"),
-                   ask_allowed=arm != "B2-noask", observe_allowed=arm != "B2-noobserve", verify_allowed=arm != "B2-noverify", proactive=arm not in ("B0", "B1", "B2-noproactive", "B2-noask"),
+                   ask_allowed=arm != "B2-noask", observe_allowed=arm != "B2-noobserve", verify_allowed=arm != "B2-noverify", proactive=arm not in ("B0", "B1", "B2-noproactive"),
                    learn=arm != "B2-frozen", abstain_without_ask=arm == "B2-noask", ask_cost=ask_cost, budget=Budget())
     return c
 
@@ -139,15 +139,19 @@
     def _reperceive(self, belief: SceneBelief, target: str) -> None:
         """After a dropped object: fresh home frames and one more grounding of the target. The old images no longer describe the scene, so their votes and
         witnesses for the target are dropped (its candidates stay, unsupported) and the new image ids vote afresh (R-30); the old frames are kept alive in
-        ctx.keep because the perception cache keys on the frame array's identity (R-31)."""
+        ctx.keep because the perception cache keys on the frame array's identity (R-31). The wrist camera is captured where the failed call left the arm,
+        not at its home pose, so its image is filed in ctx.nonhome_images: act neither applies the home-learned corrector to its cloud nor feeds contact
+        learning from it; the agentview is a fixed camera and stays a home image (R-38). The views are planned again around the new leader (R-40)."""
         ctx = self.ctx
         ctx.keep.extend([ctx.frames, ctx.frames_hi])
         ctx.frames, ctx.frames_hi = ctx.est.capture_views(seg=False), ctx.est.capture_views(seg=False, scale=2)
         ctx.tag = ctx.tag + "+r"
+        ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")
         ob = belief.objects[target]
         ob.human = None                                              # a pick names a position that no longer holds; the identity knowledge survives in the binding (R-35)
         ob.votes.clear(); ob.witnesses.clear(); ob.update_status()
         R.ground_home(ctx, belief, [target], target)
+        self._views = None
 
     def _observe(self, belief: SceneBelief, ob: ObjectBelief, params: dict) -> dict:
         """One view (spec 3.5): available only if the IK solution is free with the leaders and under every alternative of the contested neighbours."""
@@ -186,26 +190,34 @@
         resolution_landings = []
         home_leader = ob.leader()[0]
         status_home = ob.status
-        home_landing, pre_act = self._landing(home_leader), None            # eval only: landings are taken before an executed call moves the scene (R-34)
+        home_landing, attempts = self._landing(home_leader), []             # eval only: landings are taken before an executed call moves the scene (R-34, R-36)
+        on_table_yes = False                                               # the task giver said the absent target is on the table (R-41)
         policy = choose_next if cfg.policy == "ev" else fixed_order_policy
 
         def upd(routine, cond, success, weight):
             if cfg.learn and weight > 0 and not table.read_only:                 # a table from another module version predicts but is never updated (spec 5)
                 u = table.update(routine, cond, bool(success), float(weight)); u["routine"] = routine; u["success"] = bool(success); updates.append(u)
 
+        def charge(rec_, seconds):                                          # an action's cost_s is exactly what it added to time_s (R-37)
+            nonlocal time_s
+            time_s += seconds; rec_["cost_s"] += seconds
+
         for _ in range(MAX_ACTIONS):                                   # the budgets stop the ev policy long before this; the fixed order may take every view
             if cfg.oneshot:
                 action = type("A", (), {"routine": "Act" if ob.leader()[0] is not None else "Infeasible", "to_dict": lambda s: {"routine": s.routine, "target": target}})()
             else:
                 action = policy(ob, table, counters, self._options(belief, ob, counters), cfg.budget, cfg.ask_cost, confusable)
             a_rec = action.to_dict(); actions.append(a_rec)
+            a_rec["cost_s"], a_rec["resolution"] = 0.0, False                # charged seconds and whether a resolution action was spent, set below (R-37)
             if action.routine == "Infeasible" or (action.routine == "ActRaised" and cfg.abstain_without_ask):
-                infeasible = action.routine == "Infeasible"; abstained = not infeasible; a_rec["result"] = "stop"; break
+                missing = action.routine == "Infeasible" and on_table_yes          # the task giver says it is on the table; the agent cannot find it (R-41)
+                infeasible = action.routine == "Infeasible" and not missing; abstained = not infeasible
+                a_rec["result"] = {"reason": "on the table but not found"} if missing else "stop"; break
             if action.routine == "VerifyMarked":
                 res = R.verify_marked(ctx, ob, belief=belief); counters.verified = True
                 if res.get("skipped"):                                                   # nothing to mark: no cost, no resolution action, no update
                     a_rec["result"] = res; continue
-                counters.resolutions += 1; time_s += table.cost("VerifyMarked")
+                counters.resolutions += 1; a_rec["resolution"] = True; charge(a_rec, table.cost("VerifyMarked"))
                 cond = {"n_cands": res["n_cands"], "all_visible": res["all_visible"]}
                 upd("VerifyMarked.resolves", cond, res["resolves"], 1.0)
                 if res["resolves"]:
@@ -218,44 +230,52 @@
                     counters.searched = True
                 if res.get("view"):
                     counters.views_taken.append(res["view"])
-                time_s += table.cost("ObserveView") if res.get("available") else VIEW_CHECK_S   # an unavailable view: the IK check only, no move, no resolution action
+                charge(a_rec, table.cost("ObserveView") if res.get("available") else VIEW_CHECK_S)   # an unavailable view: the IK check only, no move, no resolution action
                 if res.get("tier"):
                     upd("ObserveView.available", {"tier": res["tier"]}, res["available"], 1.0)
                 if res.get("available"):
-                    counters.resolutions += 1
+                    counters.resolutions += 1; a_rec["resolution"] = True
                     upd("ObserveView.resolves", {"tier": res["tier"]}, res["resolves"], 1.0)
                     if res["resolves"]:
                         pending.append(("ObserveView.right", {"tier": res["tier"]}))
                     resolution_landings.append({"routine": f"ObserveView:{res['view']}", "landing_after": self._landing(ob.leader()[0])})
                 a_rec["result"] = res; continue
             if action.routine == "AskUser":
-                res = R.ask_user(ctx, ob, action.params.get("kind", "which"), belief=belief); counters.questions += 1; time_s += cfg.ask_cost
+                res = R.ask_user(ctx, ob, action.params.get("kind", "which"), belief=belief)
                 a_rec["result"] = res
+                if res.get("skipped"):                                                   # nothing visible to mark: no question asked, no time, no question spent (R-42)
+                    continue
+                counters.questions += 1; charge(a_rec, cfg.ask_cost)
                 if res["kind"] == "on_table" and res["answer"] != "yes":
                     infeasible = True; break
+                on_table_yes = on_table_yes or res["kind"] == "on_table"                 # a yes: the target exists (R-41)
                 if res["resolves"]:
                     resolution_landings.append({"routine": "AskUser", "landing_after": self._landing(ob.leader()[0])})
                 continue
             # Act or ActRaised
             raised = action.routine == "ActRaised"
+            a_rec["pre_checks"] = []                                                    # the wrist yes/no and the blocked neighbours' VerifyMarked runs (R-37)
             pre = None if cfg.oneshot else R.yes_no_check(ctx, ob, "robot0_eye_in_hand")
             if pre is not None:
-                evidence.append(pre); time_s += table.cost("YesNoCheck")
+                evidence.append(pre); charge(a_rec, table.cost("YesNoCheck")); a_rec["pre_checks"].append({"routine": "YesNoCheck", "cost_s": table.cost("YesNoCheck")})
             status_before_act = ob.status
             cbin = belief.clearance_bin(target)                       # the Act key from the belief (spec 2, amended at pre-flight)
-            pre_act = {"leader": self._landing(ob.leader()[0]), "candidates": {c.id: self._landing(c) for c in ob.candidates}}   # eval only: the scene this act meets (R-34)
             attempt_id = call_id if counters.grasp_attempts == 0 else f"{call_id}-a{counters.grasp_attempts + 1}"   # a grasp retry is its own executor call (R-33)
+            attempt = {"attempt_id": attempt_id, "leader_landing": self._landing(ob.leader()[0]),          # eval only: the scene this act meets (R-34, R-36)
+                       "candidate_landings": {c.id: self._landing(c) for c in ob.candidates}}
             rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id, rng, refit=not cfg.oneshot)
             if rec_call is None and info.get("blocked"):
                 blocked_log.append(info["blocked"])
                 for n in info["blocked"]:
                     if cfg.verify_allowed:
-                        R.verify_marked(ctx, belief.objects[n], belief=belief); time_s += table.cost("VerifyMarked")
+                        R.verify_marked(ctx, belief.objects[n], belief=belief); charge(a_rec, table.cost("VerifyMarked"))
+                        a_rec["pre_checks"].append({"routine": "VerifyMarked", "target": n, "cost_s": table.cost("VerifyMarked")})
+                attempt["attempt_id"] = attempt_id + "-r"
                 rec_call, info = R.act(ctx, belief, target, DESTS[dest], attempt_id + "-r", rng, hypotheses_cap=0, refit=not cfg.oneshot)
             acted = rec_call is not None
             if acted:
-                self.call_records.append(rec_call); self._refresh_truth()
-                time_s += float(rec_call.sim_seconds)
+                attempts.append(attempt); self.call_records.append(rec_call); self._refresh_truth()     # attempts[i] describes call_records[i]
+                charge(a_rec, float(rec_call.sim_seconds))
                 evidence.append(R.physical_evidence(rec_call))
                 evidence.append(Evidence("agreement", {"status": status_before_act}))      # the status rule's state before acting is the identity witness (spec 3.8)
                 verdict = verdict_from(evidence, "placed")
@@ -301,8 +321,9 @@
         if outcome != "success" and self.store is not None:
             self.store.append_case({"call_id": call_id, "target": target, "arm": cfg.arm, "outcome": outcome, "belief": ob.to_dict(), "actions": actions, "verdict": (None if verdict is None else verdict.to_dict())})
         eval_rec = {**self.base, **self.eval_base, "plan": plan, "call_index": call_index, "call_id": call_id, "target": target, "arm": cfg.arm,
-                    "home_leader_landing": home_landing, "target_right_before_act": (pre_act["leader"] == target) if acted else None,
-                    "acted_on_wrong": bool(acted and pre_act["leader"] != target), "candidate_landings": (pre_act["candidates"] if acted else {c.id: self._landing(c) for c in ob.candidates}),
+                    "home_leader_landing": home_landing, "target_right_before_act": (all(x["leader_landing"] == target for x in attempts) if attempts else None),
+                    "acted_on_wrong": any(x["leader_landing"] != target for x in attempts), "attempts": attempts,      # every executed attempt counts (R-36)
+                    "candidate_landings": (attempts[-1]["candidate_landings"] if attempts else {c.id: self._landing(c) for c in ob.candidates}),
                     "resolution_landings": resolution_landings, "free_true_views": self._eval_views, "oracle_log": list(ctx.oracle.log),
                     "call_success": (None if rec_call is None else bool(rec_call.success)), "native_success": (None if rec_call is None else rec_call.native_success),
                     "failure_stage": (None if rec_call is None else rec_call.failure_stage), "outcome_agent": outcome,
```

### Covering tests

| ruling | test (file `tests/test_agent_loop.py`) |
|---|---|
| R-36 | `test_closed_on_nothing_refutes_the_leader_and_retries`, changed as ruled. Its attempts are `[("l-0-direct-0", "<nowhere>"), ("l-0-direct-0-a2", "alphabet_soup_1")]`, `acted_on_wrong` True, `target_right_before_act` False. `test_action_costs_add_up_to_the_step_time` pins the blocked attempt's `-r` id in `attempts`. |
| R-37 | new `test_action_costs_add_up_to_the_step_time`. Its actions are VerifyMarked (1.2 s, resolution), an unavailable view (0.5 s), a skipped question (0 s), an answered question (30 s), and the Act (wrist yes/no 0.3 + blocked neighbour's VerifyMarked 1.2 + executor 12 s). It checks `resolution` [True, False, False, False, False], the `pre_checks` list, `questions == 1`, and `sum(cost_s) == time_s` within 1e-9. |
| R-38 | new `test_reperceive_marks_the_wrist_image_non_home`, which runs the real `act`. On home images the leader's pose is corrected (`home_only` True, k = 0.5). After `_reperceive`, `nonhome_images == {"s0+r:robot0_eye_in_hand"}`, both new images vote, and `act` reports `home_only` False, `corr_info["skipped"] == "mixed views"` and the centre equal to `center_raw`. |
| R-39 | `test_step_config_arms`: one added line. B2-noask has `proactive` True and `abstain_without_ask` True. |
| R-40 | `test_reperceive_drops_stale_votes_and_keeps_frames`: the patched `view_plan` records the leader it plans for, `planned == [old.id, new.id]`. |
| R-41 | new `test_absent_target_the_task_giver_says_is_there_abstains`. The oracle's truth holds the milk, so "on the table?" is answered yes; the step ends `abstained` with the reason. |
| R-42 | `test_action_costs_add_up_to_the_step_time` (skipped question: 0 s, not counted). |

The brief's seven tests are unchanged except the one R-39 line the ruling asked for in `test_step_config_arms`.

```diff
--- task-9-fix2/pilot/tests/test_agent_loop.py	2026-10-03 22:57:24.209254013 -0500
+++ task-9-fix3/pilot/tests/test_agent_loop.py	2026-10-03 23:31:36.077720731 -0500
@@ -38,6 +38,7 @@
     c = L.step_config("B0", 30.0); assert c.oneshot and c.grounding == "text"
     c = L.step_config("B2-fixed", 30.0); assert c.policy == "fixed" and not c.oneshot and c.grounding == "hybrid"
     assert L.step_config("B2-frozen", 30.0).learn is False and L.step_config("B2-noask", 30.0).ask_allowed is False and L.step_config("B2-noproactive", 30.0).proactive is False
+    c = L.step_config("B2-noask", 30.0); assert c.proactive is True and c.abstain_without_ask is True     # R-39: no in-loop question and no proactive clarification are separate ablations
 
 
 def test_loop_confirmed_target_acts_and_updates(tmp_path, monkeypatch):
@@ -201,7 +202,8 @@
     assert ob.refuted == [first.id] and rec["grasp_attempts"] == 1 and calls == [("l-0-direct-0", first.id), ("l-0-direct-0-a2", second.id)]
     assert [r.success for r in step.call_records] == [False, True] and rec["outcome_agent"] == "success"
     ev = _eval(tmp_path)
-    assert ev["target_right_before_act"] is True and ev["call"]["sim_seconds"] == 12.0
+    assert [(x["attempt_id"], x["leader_landing"]) for x in ev["attempts"]] == [("l-0-direct-0", "<nowhere>"), ("l-0-direct-0-a2", "alphabet_soup_1")]
+    assert ev["acted_on_wrong"] is True and ev["target_right_before_act"] is False and ev["call"]["sim_seconds"] == 12.0     # R-36: the wrong first attempt counts
 
 
 def test_reperceive_drops_stale_votes_and_keeps_frames(tmp_path, monkeypatch):
@@ -231,7 +233,7 @@
     def spy(belief_, target):
         reperceive(belief_, target); o = belief_.objects[target]
         after.update(votes=dict(o.votes), witnesses=set(o.witnesses), human=o.human, leader=o.leader()[0], status=o.status)
-    calls, verified = [], []
+    calls, verified, planned = [], [], []
 
     def fake_act(ctx_, bel, t, d, cid, rng, **kw):
         calls.append(cid)
@@ -240,7 +242,7 @@
         return _Rec(len(calls) > 1), {"blocked": [], "plan_state_info": {}, "geometry": None}
     monkeypatch.setattr(step, "_reperceive", spy)
     monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: verified.append(ob_.name) or {"skipped": "recorded by the test"})
-    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])        # no posed view offered: the question is the other resolution left
+    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: planned.append(ob_.leader()[0].id) or [])   # no posed view: the question is left
     monkeypatch.setattr(R, "visible", visible_everywhere)
     monkeypatch.setattr(R, "act", fake_act)
     monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
@@ -248,6 +250,7 @@
     wa.close(); we.close()
     new = after["leader"]
     assert after["human"] is None and new is not old and np.linalg.norm(new.xy - np.asarray(b)[:2]) < 0.03    # no pre-drop pick: the new votes decide
+    assert planned == [old.id, new.id]                                                                  # R-40: the views are planned again around the new leader
     assert set(after["votes"]) == after["witnesses"] == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"} and set(after["votes"].values()) == {new.id}   # old votes gone
     assert after["status"] == "contested" and any(k is old_frames for k in ctx.keep) and any(k is old_hi for k in ctx.keep)
     assert rec["actions"][0]["result"]["retry"] == "re-perceived" and [x["routine"] for x in rec["actions"]] == ["Act", "AskUser", "Act"] and verified == []
@@ -307,3 +310,95 @@
     assert rec["outcome_agent"] == "success" and np.allclose(truth["alphabet_soup_1"], [0.5, 0.5, 0.5])
     assert ev["home_leader_landing"] == "alphabet_soup_1" and ev["target_right_before_act"] is True and ev["acted_on_wrong"] is False
     assert ev["candidate_landings"] == {ob.candidates[0].id: "alphabet_soup_1"}
+
+
+def test_action_costs_add_up_to_the_step_time(tmp_path, monkeypatch):
+    """R-37, R-42: every action records exactly the seconds it added to time_s and whether it spent a resolution action. An unavailable view costs the check
+    only, a skipped question costs nothing and is not counted, and the act carries its pre-checks (the wrist yes/no, a blocked neighbour's VerifyMarked)."""
+    truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
+    ctx = fake_ctx(_FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")}), truth)
+    step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
+    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["tomato_sauce_1"], "tomato_sauce_1")
+    ob = belief.objects["tomato_sauce_1"]
+    ob.candidates[0].center = [0.3, 0.3, 0.45]                                             # the hybrid sits on the ketchup
+    right = ob.add_candidate([0.0, 0.0, 0.45], [0.1, 0.06, 0.06], None, 1.3, "robot0_eye_in_hand", points=np.zeros((30, 3)))
+    ob.votes = {"s0:agentview": ob.candidates[0].id, "s0:robot0_eye_in_hand": right.id}
+    for c in ob.candidates:
+        c.flags = {}
+    ob.update_status(); assert ob.status == "contested"
+    k = ObjectBelief("ketchup_1", "ketchup"); belief.objects[k.name] = k                    # a contested neighbour that blocks the first act
+    k.add_candidate([0.3, 0.6, 0.45], None, None, 3.0, "agentview"); k.add_candidate([0.6, 0.3, 0.45], None, None, 3.0, "agentview"); k.update_status()
+    verified, asked, acts = [], [], []
+    real_ask = R.ask_user
+
+    def ask_user(ctx_, ob_, kind="which", belief=None):                                 # the first question finds nothing it could mark
+        asked.append(kind)
+        if len(asked) == 1:
+            return {"kind": kind, "camera": "agentview", "n_visible": 0, "letters": [], "answer": "no_visible_candidate", "skipped": True,
+                    "status_after": ob_.status, "resolves": False, "image": None}
+        return real_ask(ctx_, ob_, kind, belief=belief)
+
+    def fake_act(ctx_, b, t, d, cid, rng, **kw):
+        acts.append(cid)
+        if len(acts) == 1:
+            return None, {"blocked": ["ketchup_1"], "plan_state_info": {}, "geometry": None}
+        return _Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}
+    monkeypatch.setattr(R, "visible", visible_everywhere)
+    monkeypatch.setattr(R, "verify_marked", lambda ctx_, ob_, **kw: verified.append(ob_.name) or {"n_cands": "2", "all_visible": True, "answers": [],
+                                                                                               "status_before": ob_.status, "status_after": ob_.status, "resolves": False, "images": []})
+    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [{"name": "S180"}])
+    monkeypatch.setattr(R, "plan_state", lambda ctx_, b, hypothesis=None: (SimpleNamespace(poses={}), {}))
+    monkeypatch.setattr(R, "observe_view", lambda ctx_, ob_, view, pc, tc, **kw: ({"view": view["name"], "tier": R.TIER[view["name"]], "available": False,
+                                                                                    "resolves": False, "status_after": ob_.status}, {"view": view["name"], "free_true": None, "pairs_true": []}))
+    monkeypatch.setattr(R, "ask_user", ask_user)
+    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: Evidence("vlm_yesno_wrist", {"answer": "yes"}))
+    monkeypatch.setattr(R, "act", fake_act)
+    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
+    wa.close(); we.close()
+    a = rec["actions"]
+    assert [x["routine"] for x in a] == ["VerifyMarked", "ObserveView", "AskUser", "AskUser", "Act"] and [x["resolution"] for x in a] == [True, False, False, False, False]
+    assert [x["cost_s"] for x in a[:4]] == [TABLE.cost("VerifyMarked"), L.VIEW_CHECK_S, 0.0, 30.0] and rec["questions"] == 1 and asked == ["which", "which"]
+    assert a[-1]["pre_checks"] == [{"routine": "YesNoCheck", "cost_s": TABLE.cost("YesNoCheck")}, {"routine": "VerifyMarked", "target": "ketchup_1", "cost_s": TABLE.cost("VerifyMarked")}]
+    assert abs(a[-1]["cost_s"] - (TABLE.cost("YesNoCheck") + TABLE.cost("VerifyMarked") + 12.0)) < 1e-9 and verified == ["tomato_sauce_1", "ketchup_1"]
+    assert abs(sum(x["cost_s"] for x in a) - rec["time_s"]) < 1e-9 and acts == ["l-0-direct-0", "l-0-direct-0-r"] and rec["outcome_agent"] == "success"
+    assert [x["attempt_id"] for x in _eval(tmp_path)["attempts"]] == ["l-0-direct-0-r"]
+
+
+def test_reperceive_marks_the_wrist_image_non_home(tmp_path):
+    """R-38: after a re-perception the wrist camera sits where the failed call left the arm, so its image is not a home image: act fits the pose without
+    the home-learned corrector (and contact learning skips it). The fixed agentview stays a home image."""
+    from cap_pilot.amodal import AmodalCorrector
+    from cap_pilot.scene import WorldState
+    from tests.test_grounding import _frames
+    from tests.test_observe_measure import _fr
+    truth = {"alphabet_soup_1": (0.0, 0.0, 0.45)}
+    ctx = fake_ctx(_FakeMolmo(SOUP), truth, pairs=set())
+    ctx.est.capture_views = lambda seg=False, scale=1: _fr() if scale == 1 else _frames(128, 96)
+    ctx.scene.world_state = lambda: WorldState({"alphabet_soup_1": (np.array([0.9, 0.9, 0.45]), np.array([1.0, 0.0, 0.0, 0.0]))}, np.zeros(7))   # z, tilt
+    ctx.prim = SimpleNamespace(rollout=lambda *a: SimpleNamespace(grasp_ok=True, candidate_idx=0), execute=lambda *a, **kw: SimpleNamespace(contact=None))
+    ctx.corrector = AmodalCorrector("global", "contact"); ctx.corrector.obs[("all",)] = [(0.5, 1.0)]                         # k = 0.5 for every shape
+    ctx.geometry = R.CorrectedOBB(ctx.corrector, FakeScene.table_top)
+    step, wa, we = _step(ctx, "B2", tmp_path, truth)
+    belief = SceneBelief("scene1", "s0"); step.prepare_state(belief, ["alphabet_soup_1"], "alphabet_soup_1")
+    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-0", np.random.default_rng(0))
+    assert info["geometry"]["home_only"] is True and info["geometry"]["corr_info"]["k"] == 0.5                    # home images: corrected
+    step._reperceive(belief, "alphabet_soup_1")
+    ob = belief.objects["alphabet_soup_1"]
+    assert ctx.nonhome_images == {"s0+r:robot0_eye_in_hand"} and set(ob.votes) == {"s0+r:agentview", "s0+r:robot0_eye_in_hand"}
+    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-1", np.random.default_rng(0))
+    g = info["geometry"]
+    assert g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views" and np.allclose(g["center"][:2], g["center_raw"][:2])
+    wa.close(); we.close()
+
+
+def test_absent_target_the_task_giver_says_is_there_abstains(tmp_path):
+    """R-41: the task giver says the object is on the table, but nothing is found: the step abstains (the target exists); it is not infeasible."""
+    truth = {"milk_1": (0.5, 0.5, 0.45)}
+    ctx = fake_ctx(_FakeMolmo({}), truth)
+    step, wa, we = _step(ctx, "B2-noobserve", tmp_path, truth)
+    belief = SceneBelief("scene2", "s0")
+    belief.objects["milk_1"] = ObjectBelief("milk_1", "milk"); belief.objects["milk_1"].update_status()
+    rec = step.run(belief, "milk_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
+    wa.close(); we.close()
+    assert [a["routine"] for a in rec["actions"]] == ["AskUser", "Infeasible"] and rec["actions"][0]["result"]["answer"] == "yes"
+    assert rec["outcome_agent"] == "abstained" and rec["abstained"] is True and rec["actions"][-1]["result"] == {"reason": "on the table but not found"}
```

### Commands and output

RED (tests changed, code at `task-9-fix2`: `loop.py` sha1 292acd972aa7, `routines.py` cfd9c49d5017):
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
E       AssertionError: assert (False is True)                                   (R-39)
E       KeyError: 'attempts'                                                     (R-36)
E       AssertionError: assert ['alphabet_soup_1#0'] == ['alphabet_so...bet_soup_1#1']   (R-40)
E       AssertionError: assert (['VerifyMarke..., 'ActRaised'] == ['VerifyMarke...kUser', 'Act']   (R-42: the skipped question was counted, so ActRaised)
E       AttributeError: 'Context' object has no attribute 'nonhome_images'        (R-38)
E       AssertionError: assert ('infeasible' == 'abstained'                     (R-41)
6 failed, 8 passed, 5 warnings in 3.37s
```
GREEN:
```
$ pilot/run.sh pytest tests/test_agent_loop.py -q
14 passed, 5 warnings in 3.45s
$ pilot/run.sh pytest tests/test_agent_routines.py -q
14 passed, 1 skipped, 5 warnings in 3.41s
$ pilot/run.sh pytest tests -q
311 passed, 52 skipped, 5 warnings in 42.57s
```
The fast suite is 308 + 3 new tests. The 5 warnings are the pre-existing DeprecationWarnings.

**Mutation check.** In a scratch copy, each change was reverted alone and the loop and routines tests were run:

| mutant | result |
|---|---|
| R-36a `acted_on_wrong` from the last attempt only | caught: closed_on_nothing test |
| R-36b `target_right_before_act` from the last attempt only | caught: closed_on_nothing test |
| R-36c blocked re-act's `-r` id not kept in the attempt | caught: costs test |
| R-37a predicted `cost_s` kept | caught: costs test |
| R-37b `resolution` True for an unavailable view | caught: costs test |
| R-37c no VerifyMarked pre-check entry | caught: costs test |
| R-37d yes/no charged outside `cost_s` | caught: costs test |
| R-38a `act` ignores `nonhome_images` | caught: non-home test |
| R-38b `_reperceive` files no id | caught: non-home test |
| R-39 B2-noask not proactive | caught: arms test |
| R-40 views kept | caught: reperceive test |
| R-41 always infeasible | caught: abstain test |
| R-42 skipped question counted | caught: costs test |
| R-34 home landing at the end (recheck) | caught: reperceive test and pinning test |
| R-35 pick kept (recheck) | caught: reperceive test |

Unmutated: 28 passed, 1 skipped.

### Observations (not applied)

1. **R-42 can loop on a question that is always skipped (needs a ruling).**
   - A skipped question spends nothing and changes nothing, so the policy chooses the same AskUser again.
   - Scratch probe (B2-noproactive, contested target, a fake `ask_user` that always skips):
     ```
     R-42 probe: 16 actions: ['VerifyMarked', 'AskUser', 'AskUser'] ... ['AskUser', 'AskUser'] | outcome failure | acted False | time_s 1.2 | questions 0
     ```
     Before R-42 the skipped question counted, and the step went on to ActRaised.
   - In the real loop a skip can follow the policy's own `ask_visible` check only when the target has more than 4 live candidates: `ask_user` marks the best-supported 4, `_options` checks every live candidate, and both use `visible()` on the same frames. So it is rare, but then the step ends as a failure without acting.
   - A minimal guard: after a skipped question, offer no further question in this step, by setting `Options.ask_visible = False` for the rest of the step in `run`. The question budget stays unspent, as R-42 wants.
   - The costs test shows the re-ask pattern: its fake skips only the first question, so the second is answered.
2. **R-38 corrector camera.** The ruling says the camera rule "stays as ruled (wrist only if every cloud is a home wrist cloud, else agentview)". I left `cam = "robot0_eye_in_hand" if cams <= {"robot0_eye_in_hand"} else "agentview"` unchanged.
   - When every supporting cloud is a re-perceived wrist cloud, the shape features use that wrist frame's actual position, which the cloud was seen from. The corrector is not applied (`home_only` False), and contact learning skips it.
   - If "home wrist cloud" was meant literally (a non-home wrist cloud gives `agentview`), the change is one condition: `... <= {"robot0_eye_in_hand"} and home_only ...`.
3. **R-38 edge.** A leader without any voting cloud goes through `act`'s else branch, `home_only = lead.camera in HOME_CAMS`. An example is a task giver's pick of a candidate born as the re-perception's wrist text-top estimate. Candidates do not record their image id, so such a leader still counts as home-only. This is rare; left as is.
4. **R-37 drops the predicted cost.** The policy's predicted `cost_s` is no longer in the action record. It can be recomputed from the table (`score`, `p_now` and `p_r` remain).

### Interface changes for the plan sync

- **Agent records:**
  - every action record now has `cost_s` (charged seconds) and `resolution` (bool);
  - Act and ActRaised records also have `pre_checks`.
- **Eval record:** gains `attempts` (`[{attempt_id, leader_landing, candidate_landings}]`). `target_right_before_act` and `acted_on_wrong` are computed over the attempts.
- **`routines.Context`:** gains `nonhome_images`, with a default, so no caller changes.
- **`step_config("B2-noask")`:** `.proactive` is now True.

## Fix round 2 (post-review): rulings R-43 and R-44

Status: DONE. Snapshot `task-9-fix4` (`task-9`, `-fix1`, `-fix2` and `-fix3` kept). `diff -rq task-9-fix3 task-9-fix4` lists exactly the five files changed in this round: `belief.py`, `routines.py`, `loop.py`, `tests/test_agent_belief.py` and `tests/test_agent_loop.py`.

Concern 2 of fix round 1 (the R-38 camera wording) needs no change, as ruled. With `home_only` False no correction is applied, so the camera only labels the record. The line `cam = "robot0_eye_in_hand" if cams <= {"robot0_eye_in_hand"} else "agentview"` is left as it is.

### The changes, per ruling

- **R-43: a skipped question is not offered again in the step** (`loop.py`).
  - `run` keeps a local `ask_blocked = False`; the AskUser branch sets it to True when the result has `skipped` (R-42 stands: no time, no question counted).
  - `_options(belief, ob, counters, ask_blocked=False)` builds `Options(ask_allowed = cfg.ask_allowed and not ask_blocked, ...)`, and `run` passes the flag.
  - With the question off, `choose_next` and `fixed_order_policy` fall back to ActRaised (or Infeasible for an absent target), and B2-noask abstains as before.
- **R-44: a candidate remembers the image that created it** (`belief.py`, `routines.py`).
  - `Candidate` gains a trailing field `image_id: str | None = None` after `points`, so every positional construction stays valid. `Candidate.to_dict` reports it.
  - `ObjectBelief.add_candidate(..., points=None, image_id=None)` stores it on a new candidate only; a deduplicated hit keeps the id of the image that created it.
  - `routines._estimate` passes `image_id=_image_id(ctx, cam)`.
  - In `act`'s no-cloud fallback, `home_only = lead.camera in HOME_CAMS and lead.image_id not in ctx.nonhome_images`.
  - Candidates made without an image id keep None, which counts as a home image as before: `clarify_pair`'s copy for a name, the one-shot estimate (home frames), and the tests' direct constructions.

```diff
--- task-9-fix3/pilot/cap_pilot/agent/belief.py	2026-10-03 23:31:36.065720668 -0500
+++ task-9-fix4/pilot/cap_pilot/agent/belief.py	2026-10-03 23:39:56.380364777 -0500
@@ -55,6 +55,7 @@
     camera: str
     flags: dict = field(default_factory=dict)
     points: object = None                      # the cloud behind the candidate, kept in memory for the extent checks and the pose; never serialised
+    image_id: str | None = None                # the image whose estimate created the candidate (None when not known); act reads it for home-only (R-44)
 
     @property
     def xy(self) -> np.ndarray:
@@ -63,7 +64,7 @@
     def to_dict(self) -> dict:
         return {"id": self.id, "center": [float(v) for v in self.center], "extent": (None if self.extent is None else [float(v) for v in self.extent]),
                 "yaw": (None if self.yaw is None else float(self.yaw)), "hd": (None if self.hd is None else float(self.hd)), "shape_bin": self.shape_bin,
-                "camera": self.camera, "flags": dict(self.flags)}
+                "camera": self.camera, "flags": dict(self.flags), "image_id": self.image_id}
 
 
 @dataclass
@@ -81,8 +82,9 @@
     name_class: str = "plain"                         # plain | confusable_unbound | bound (knowledge.name_class)
     pose: dict | None = None                          # {"center": [x, y, z], "yaw": float | None} for the executor (routines.act)
 
-    def add_candidate(self, center, extent, yaw, hd, camera: str, points=None) -> Candidate:
-        """A new candidate, or the existing one whose centre lies within AGREE_M (deduplication). `extent` is [hx, hy, hz] (`ordered_extent`)."""
+    def add_candidate(self, center, extent, yaw, hd, camera: str, points=None, image_id: str | None = None) -> Candidate:
+        """A new candidate, or the existing one whose centre lies within AGREE_M (deduplication). `extent` is [hx, hy, hz] (`ordered_extent`).
+        `image_id` is stored on a new candidate only: a deduplicated hit keeps the id of the image that created it (R-44)."""
         c = np.asarray(center, float)
         for cand in self.candidates:
             if np.linalg.norm(cand.xy - c[:2]) < AGREE_M:
@@ -91,7 +93,7 @@
                 return cand
         cand = Candidate(id=f"{self.name}#{len(self.candidates)}", center=[float(v) for v in c[:3]], extent=(None if extent is None else ordered_extent(extent)),
                          yaw=(None if yaw is None else float(yaw)), hd=(None if hd is None else float(hd)), shape_bin=(None if hd is None else shape_bin(float(hd))),
-                         camera=camera, points=points)
+                         camera=camera, points=points, image_id=image_id)
         self.candidates.append(cand)
         return cand
 
--- task-9-fix3/pilot/cap_pilot/agent/routines.py	2026-10-03 23:31:36.065720668 -0500
+++ task-9-fix4/pilot/cap_pilot/agent/routines.py	2026-10-03 23:39:56.380364777 -0500
@@ -81,7 +81,7 @@
     key = "agentview" if frame.name == "agentview" else "robot0_eye_in_hand"
     f, _, _ = shape_and_correction(None, e.points, e.center, frame.t, key, ctx.scene.table_top)
     ext = None if e.extent is None else ordered_extent(e.extent, e.R)
-    cand = ob.add_candidate(e.center, ext, e.yaw, f.hd, cam, points=e.points)
+    cand = ob.add_candidate(e.center, ext, e.yaw, f.hd, cam, points=e.points, image_id=_image_id(ctx, cam))
     if vote:
         iid = _image_id(ctx, cam)
         ob.vote(iid, cand.id, Witness(iid, routine, cam, float(f.elev_deg)))
@@ -394,7 +394,7 @@
         home_only = cams <= set(HOME_CAMS) and not any(k[2] in ctx.nonhome_images for k in keys)   # a posed view's cloud changes the viewing direction the corrector was learned for (R-22, R-38)
     else:
         cam = lead.camera if lead.camera in HOME_CAMS else "agentview"
-        home_only = lead.camera in HOME_CAMS
+        home_only = lead.camera in HOME_CAMS and lead.image_id not in ctx.nonhome_images     # a leader born in a non-home capture (R-44)
     cam_xyz = ctx.frames[cam].t
     fitted = bool(refit or ob.pose is None or ob.pose.get("candidate") != lead.id)
     if fitted:
--- task-9-fix3/pilot/cap_pilot/agent/loop.py	2026-10-03 23:31:36.066720673 -0500
+++ task-9-fix4/pilot/cap_pilot/agent/loop.py	2026-10-03 23:39:56.380364777 -0500
@@ -129,12 +129,12 @@
             self._views = R.view_plan(self.ctx, ob, fallback_xy=self._fallback_xy(belief, ob))
         return self._views
 
-    def _options(self, belief: SceneBelief, ob: ObjectBelief, counters: Counters) -> Options:
+    def _options(self, belief: SceneBelief, ob: ObjectBelief, counters: Counters, ask_blocked: bool = False) -> Options:
         views = []
         if self.cfg.observe_allowed:
             views = [(v["name"], R.TIER[v["name"]], v["name"] not in counters.views_taken) for v in self._view_plan(belief, ob)]   # offered = not yet taken; availability is found at the view's IK check (spec 4.4 as amended)
         vis = [R.visible(self.ctx.frames_hi[c], cand.center)["visible"] for c in HOME_CAMS for cand in ob.cands_for_marking()]
-        return Options(views=views, all_visible=bool(vis) and all(vis), ask_allowed=self.cfg.ask_allowed, ask_visible=any(vis))
+        return Options(views=views, all_visible=bool(vis) and all(vis), ask_allowed=self.cfg.ask_allowed and not ask_blocked, ask_visible=any(vis))   # R-43
 
     def _reperceive(self, belief: SceneBelief, target: str) -> None:
         """After a dropped object: fresh home frames and one more grounding of the target. The old images no longer describe the scene, so their votes and
@@ -192,6 +192,7 @@
         status_home = ob.status
         home_landing, attempts = self._landing(home_leader), []             # eval only: landings are taken before an executed call moves the scene (R-34, R-36)
         on_table_yes = False                                               # the task giver said the absent target is on the table (R-41)
+        ask_blocked = False                                                # a question was skipped: no further question in this step (R-43)
         policy = choose_next if cfg.policy == "ev" else fixed_order_policy
 
         def upd(routine, cond, success, weight):
@@ -206,7 +207,7 @@
             if cfg.oneshot:
                 action = type("A", (), {"routine": "Act" if ob.leader()[0] is not None else "Infeasible", "to_dict": lambda s: {"routine": s.routine, "target": target}})()
             else:
-                action = policy(ob, table, counters, self._options(belief, ob, counters), cfg.budget, cfg.ask_cost, confusable)
+                action = policy(ob, table, counters, self._options(belief, ob, counters, ask_blocked), cfg.budget, cfg.ask_cost, confusable)
             a_rec = action.to_dict(); actions.append(a_rec)
             a_rec["cost_s"], a_rec["resolution"] = 0.0, False                # charged seconds and whether a resolution action was spent, set below (R-37)
             if action.routine == "Infeasible" or (action.routine == "ActRaised" and cfg.abstain_without_ask):
@@ -244,7 +245,7 @@
                 res = R.ask_user(ctx, ob, action.params.get("kind", "which"), belief=belief)
                 a_rec["result"] = res
                 if res.get("skipped"):                                                   # nothing visible to mark: no question asked, no time, no question spent (R-42)
-                    continue
+                    ask_blocked = True; continue                                         # and none offered again in this step (R-43)
                 counters.questions += 1; charge(a_rec, cfg.ask_cost)
                 if res["kind"] == "on_table" and res["answer"] != "yes":
                     infeasible = True; break
```

### Covering tests

- **R-43:**
  - New `test_a_skipped_question_is_not_offered_again`, using the real `ask_user` and arm B2-noverify.
  - The target has five live candidates. The four a question would mark, the best supported first, are hidden in both home images; only the fifth, unmarked, is visible. So `_options` offers the question, and `ask_user` skips it.
  - The record shows `["AskUser", "ActRaised"]`: one skipped question (0 s, `questions == 0`, the oracle asked nothing), then ActRaised (outcome `ambiguous`, raised threshold). That is 2 actions, well under `MAX_ACTIONS`.
  - Without R-43 it took 16 AskUser actions (RED below).
- **R-43, consequence for an earlier test:** `test_action_costs_add_up_to_the_step_time` (from fix round 1) had a fake that skipped the first question and answered the second. R-43 removes the second question, so the assertions had to change:
  - the sequence is now `VerifyMarked, ObserveView (unavailable), AskUser (skipped), ActRaised`;
  - `resolution` is [True, False, False, False] and `questions` 0, with the fake called once;
  - the act's `pre_checks` and `cost_s` are unchanged, and `sum(cost_s) == time_s` still holds;
  - the outcome is `ambiguous` (raised threshold: the wrist yes gives identity weight 0.5, below 0.9).
  
  The fake now always skips. The scenario still has the unavailable view, the skipped question and the act that R-37 asked for.
- **R-44:**
  - New `test_add_candidate_keeps_the_image_id_of_its_first_image` in `test_agent_belief.py`: `add_candidate` stores the id; a dedup hit from another image keeps the first id; `to_dict` reports it; the guard passes on the candidate's keys.
  - `test_reperceive_marks_the_wrist_image_non_home` is extended. After the re-perception, `routines._estimate` on the re-perception's wrist frame creates a non-voting candidate on the other block (`image_id == "s0+r:robot0_eye_in_hand"`, no cloud). The task giver's pick makes it the leader, and the real `act` reports `home_only` False with `corr_info["skipped"] == "mixed views"`.

```diff
--- task-9-fix3/pilot/tests/test_agent_belief.py	2026-10-03 23:31:36.074720715 -0500
+++ task-9-fix4/pilot/tests/test_agent_belief.py	2026-10-03 23:39:56.389364825 -0500
@@ -166,3 +166,9 @@
     d = ob.to_dict()
     _guard_names(d.keys(), "belief"); _guard_names(d["candidates"][0].keys(), "candidate")
     assert "points" not in d["candidates"][0] and d["status"] in STATUSES
+
+
+def test_add_candidate_keeps_the_image_id_of_its_first_image():
+    ob = _ob(); a = ob.add_candidate([0, 0, 0.5], None, None, 1.3, "agentview", image_id="s0:agentview")
+    b = ob.add_candidate([0.01, 0, 0.5], None, None, 1.3, "robot0_eye_in_hand", image_id="s0+r:robot0_eye_in_hand")    # the same body: the hit keeps its id (R-44)
+    assert a is b and a.image_id == "s0:agentview" and a.to_dict()["image_id"] == "s0:agentview"; _guard_names(a.to_dict().keys(), "candidate")
--- task-9-fix3/pilot/tests/test_agent_loop.py	2026-10-03 23:31:36.077720731 -0500
+++ task-9-fix4/pilot/tests/test_agent_loop.py	2026-10-03 23:39:56.392364841 -0500
@@ -313,8 +313,9 @@
 
 
 def test_action_costs_add_up_to_the_step_time(tmp_path, monkeypatch):
-    """R-37, R-42: every action records exactly the seconds it added to time_s and whether it spent a resolution action. An unavailable view costs the check
-    only, a skipped question costs nothing and is not counted, and the act carries its pre-checks (the wrist yes/no, a blocked neighbour's VerifyMarked)."""
+    """R-37, R-42, R-43: every action records exactly the seconds it added to time_s and whether it spent a resolution action. An unavailable view costs the
+    check only, a skipped question costs nothing, is not counted and is not offered again, and the act carries its pre-checks (the wrist yes/no, a blocked
+    neighbour's VerifyMarked)."""
     truth = {"tomato_sauce_1": (0.0, 0.0, 0.45), "ketchup_1": (0.3, 0.3, 0.45)}
     ctx = fake_ctx(_FakeMolmo({"tomato sauce": ((30, 30), "<points coords=\"1 1 30 30\">tomato sauce</points>")}), truth)
     step, wa, we = _step(ctx, "B2-noproactive", tmp_path, truth)
@@ -329,14 +330,11 @@
     k = ObjectBelief("ketchup_1", "ketchup"); belief.objects[k.name] = k                    # a contested neighbour that blocks the first act
     k.add_candidate([0.3, 0.6, 0.45], None, None, 3.0, "agentview"); k.add_candidate([0.6, 0.3, 0.45], None, None, 3.0, "agentview"); k.update_status()
     verified, asked, acts = [], [], []
-    real_ask = R.ask_user
 
-    def ask_user(ctx_, ob_, kind="which", belief=None):                                 # the first question finds nothing it could mark
+    def ask_user(ctx_, ob_, kind="which", belief=None):                                 # every question finds nothing it could mark
         asked.append(kind)
-        if len(asked) == 1:
-            return {"kind": kind, "camera": "agentview", "n_visible": 0, "letters": [], "answer": "no_visible_candidate", "skipped": True,
-                    "status_after": ob_.status, "resolves": False, "image": None}
-        return real_ask(ctx_, ob_, kind, belief=belief)
+        return {"kind": kind, "camera": "agentview", "n_visible": 0, "letters": [], "answer": "no_visible_candidate", "skipped": True,
+                "status_after": ob_.status, "resolves": False, "image": None}
 
     def fake_act(ctx_, b, t, d, cid, rng, **kw):
         acts.append(cid)
@@ -356,17 +354,18 @@
     rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
     wa.close(); we.close()
     a = rec["actions"]
-    assert [x["routine"] for x in a] == ["VerifyMarked", "ObserveView", "AskUser", "AskUser", "Act"] and [x["resolution"] for x in a] == [True, False, False, False, False]
-    assert [x["cost_s"] for x in a[:4]] == [TABLE.cost("VerifyMarked"), L.VIEW_CHECK_S, 0.0, 30.0] and rec["questions"] == 1 and asked == ["which", "which"]
+    assert [x["routine"] for x in a] == ["VerifyMarked", "ObserveView", "AskUser", "ActRaised"] and [x["resolution"] for x in a] == [True, False, False, False]
+    assert [x["cost_s"] for x in a[:3]] == [TABLE.cost("VerifyMarked"), L.VIEW_CHECK_S, 0.0] and rec["questions"] == 0 and asked == ["which"]
     assert a[-1]["pre_checks"] == [{"routine": "YesNoCheck", "cost_s": TABLE.cost("YesNoCheck")}, {"routine": "VerifyMarked", "target": "ketchup_1", "cost_s": TABLE.cost("VerifyMarked")}]
     assert abs(a[-1]["cost_s"] - (TABLE.cost("YesNoCheck") + TABLE.cost("VerifyMarked") + 12.0)) < 1e-9 and verified == ["tomato_sauce_1", "ketchup_1"]
-    assert abs(sum(x["cost_s"] for x in a) - rec["time_s"]) < 1e-9 and acts == ["l-0-direct-0", "l-0-direct-0-r"] and rec["outcome_agent"] == "success"
+    assert abs(sum(x["cost_s"] for x in a) - rec["time_s"]) < 1e-9 and acts == ["l-0-direct-0", "l-0-direct-0-r"] and rec["outcome_agent"] == "ambiguous"   # raised: the wrist yes is 0.5 < 0.9
     assert [x["attempt_id"] for x in _eval(tmp_path)["attempts"]] == ["l-0-direct-0-r"]
 
 
 def test_reperceive_marks_the_wrist_image_non_home(tmp_path):
     """R-38: after a re-perception the wrist camera sits where the failed call left the arm, so its image is not a home image: act fits the pose without
-    the home-learned corrector (and contact learning skips it). The fixed agentview stays a home image."""
+    the home-learned corrector (and contact learning skips it). The fixed agentview stays a home image. R-44: a leader without a voting cloud that was
+    born in that wrist capture is not home-only either."""
     from cap_pilot.amodal import AmodalCorrector
     from cap_pilot.scene import WorldState
     from tests.test_grounding import _frames
@@ -388,6 +387,12 @@
     _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-1", np.random.default_rng(0))
     g = info["geometry"]
     assert g["home_only"] is False and g["corr_info"]["skipped"] == "mixed views" and np.allclose(g["center"][:2], g["center_raw"][:2])
+    mask = np.zeros((48, 64), bool); mask[10:20, 40:50] = True                              # the other text block, seen by the re-perception's wrist frame
+    born, _ = R._estimate(ctx, ob, ctx.frames["robot0_eye_in_hand"], "robot0_eye_in_hand", mask, 0.4, 0.2, 7, False, "GroundHome")   # no vote: no cloud
+    assert born.image_id == "s0+r:robot0_eye_in_hand" and not any(k[1] == born.id for k in ctx.clouds)
+    ob.human = born.id; ob.update_status()                                                  # the task giver picks it: a leader without a voting cloud
+    _, info = R.act(ctx, belief, "alphabet_soup_1", None, "c-2", np.random.default_rng(0))
+    assert info["geometry"]["home_only"] is False and info["geometry"]["corr_info"]["skipped"] == "mixed views"
     wa.close(); we.close()
 
 
@@ -402,3 +407,25 @@
     wa.close(); we.close()
     assert [a["routine"] for a in rec["actions"]] == ["AskUser", "Infeasible"] and rec["actions"][0]["result"]["answer"] == "yes"
     assert rec["outcome_agent"] == "abstained" and rec["abstained"] is True and rec["actions"][-1]["result"] == {"reason": "on the table but not found"}
+
+
+def test_a_skipped_question_is_not_offered_again(tmp_path, monkeypatch):
+    """R-43: five live candidates, and the four a question would mark are hidden in both home images, so every question is skipped. After the first
+    skip no question is offered again in this step: the policy falls back to ActRaised instead of asking until the action cap."""
+    from cap_pilot.agent.belief import Witness
+    truth = {"tomato_sauce_1": (0.9, 0.9, 0.45)}
+    ctx = fake_ctx(_FakeMolmo({}), truth, pairs=set())
+    step, wa, we = _step(ctx, "B2-noverify", tmp_path, truth)
+    belief = SceneBelief("scene1", "s0"); ob = ObjectBelief("tomato_sauce_1", "tomato sauce"); belief.objects[ob.name] = ob
+    cands = [ob.add_candidate(xy + [0.45], [0.07, 0.07, 0.1], None, 1.3, "agentview") for xy in ([0.0, 0.0], [0.1, 0.0], [0.2, 0.0], [0.3, 0.0], [0.9, 0.9])]
+    for img, c in (("s0:agentview", cands[0]), ("s0:robot0_eye_in_hand", cands[1])):
+        ob.vote(img, c.id, Witness(img, "GroundHome", img.split(":")[1]))
+    ob.update_status(); assert ob.status == "contested" and len(ob.cands_for_marking()) == 5
+    monkeypatch.setattr(R, "visible", lambda fh, c: {"uv": (10, 10), "visible": bool(np.allclose(np.asarray(c, float)[:2], [0.9, 0.9])), "occluded": False, "z": 1.0})
+    monkeypatch.setattr(R, "view_plan", lambda ctx_, ob_, fallback_xy=None: [])
+    monkeypatch.setattr(R, "yes_no_check", lambda ctx_, ob_, cam: None)
+    monkeypatch.setattr(R, "act", lambda ctx_, b, t, d, cid, rng, **kw: (_Rec(True), {"blocked": [], "plan_state_info": {}, "geometry": None}))
+    rec = step.run(belief, "tomato_sauce_1", "G", "l-0-direct-0", "direct", 0, np.random.default_rng(0))
+    wa.close(); we.close()
+    assert [a["routine"] for a in rec["actions"]] == ["AskUser", "ActRaised"] and rec["actions"][0]["result"]["skipped"] is True and len(rec["actions"]) < L.MAX_ACTIONS
+    assert rec["questions"] == 0 and rec["actions"][0]["cost_s"] == 0.0 and rec["outcome_agent"] == "ambiguous" and ctx.oracle.questions == 0
```

### Commands and output

RED (tests written, code at `task-9-fix3`: `belief.py` 8f3fc622da5f, `routines.py` a9ebddeb1459, `loop.py` 914940ec4095):
```
$ pilot/run.sh pytest tests/test_agent_belief.py tests/test_agent_routines.py tests/test_agent_loop.py -q
E       TypeError: ObjectBelief.add_candidate() got an unexpected keyword argument 'image_id'                       (R-44)
E       AttributeError: 'Candidate' object has no attribute 'image_id'                                               (R-44)
E       AssertionError: assert (['AskUser', '...AskUser', ...] == ['AskUser', 'ActRaised']  ... Left contains 14 more items   (R-43: 16 questions)
FAILED tests/test_agent_belief.py::test_add_candidate_keeps_the_image_id_of_its_first_image
FAILED tests/test_agent_loop.py::test_reperceive_marks_the_wrist_image_non_home
FAILED tests/test_agent_loop.py::test_a_skipped_question_is_not_offered_again
3 failed, 42 passed, 1 skipped, 5 warnings in 3.79s
```
After the code changes, `test_action_costs_add_up_to_the_step_time` failed as R-43 implies: `['VerifyMarke..., 'ActRaised'] == ['VerifyMarke...kUser', 'Act']`, 1 failed, 44 passed. Its assertions were updated as described above.

GREEN (the dispatch's command, then per file):
```
$ pilot/run.sh pytest tests/test_agent_belief.py tests/test_agent_routines.py tests/test_agent_loop.py -q
45 passed, 1 skipped, 5 warnings in 3.57s
tests/test_agent_belief.py: 16 passed
tests/test_agent_routines.py: 14 passed, 1 skipped
tests/test_agent_loop.py: 15 passed
$ pilot/run.sh pytest tests -q
313 passed, 52 skipped, 5 warnings in 43.13s
```
The fast suite is 311 + the 2 new tests. The 5 warnings are the pre-existing DeprecationWarnings.

**Mutation check.** In a scratch copy, each change was reverted alone and the three files were run:

| mutant | result |
|---|---|
| R-43a a skip does not set the block | caught: skipped-question test and costs test |
| R-43b `_options` ignores the block | caught: skipped-question test and costs test |
| R-44a `add_candidate` does not store the id | caught: belief test and non-home test |
| R-44b a dedup hit takes the new id | caught: belief test |
| R-44c `to_dict` without the id | caught: belief test |
| R-44d `_estimate` passes no id | caught: non-home test |
| R-44e `act`'s fallback ignores the id | caught: non-home test |
| R-42 a skipped question counted (recheck; R-43 touched that branch) | caught: both question tests |

Unmutated: 45 passed, 1 skipped.

### Every file that differs from snapshot `task-3-fix2` (for the plan sync)

`diff -rq snapshots/task-3-fix2 snapshots/task-9-fix4`:

| file | state | sha1, lines | what |
|---|---|---|---|
| `pilot/cap_pilot/agent/loop.py` | new | 0a4de135d3dd, 334 | Task 9 module with R-28 to R-43 |
| `pilot/tests/test_agent_loop.py` | new | 5f1566062bdc, 431 | the brief's seven tests (one R-39 line added in `test_step_config_arms`) and eight added tests (listed below) |
| `pilot/cap_pilot/agent/routines.py` | changed | d4af5f114f02, 451 | R-38 (`Context.nonhome_images`; `act`'s home-only reads it), R-44 (`_estimate` passes `image_id`; `act`'s no-cloud fallback reads it) |
| `pilot/cap_pilot/agent/belief.py` | changed | dae6caf172ee, 228 | R-44 (`Candidate.image_id`, `add_candidate(..., image_id=None)`, `to_dict`) |
| `pilot/tests/_agent_fakes.py` | changed | 5c2d9ef34047, 57 | `FakeScene(positions=...)`, and `fake_ctx`'s default scene reports the test's truth dict (pre-review fix round 1, needed by R-32) |
| `pilot/tests/test_agent_belief.py` | changed | 35586b37f209, 174 | `test_add_candidate_keeps_the_image_id_of_its_first_image` (R-44) |
| `docs/superpowers/specs/2026-10-03-agent-v1-design.md` | changed | (controller) | the controller's edits (the ablation row for R-39, and a blank line at 302). None of them is mine. |

The eight tests added to `test_agent_loop.py`:
1. `test_closed_on_nothing_refutes_the_leader_and_retries`
2. `test_reperceive_drops_stale_votes_and_keeps_frames`
3. `test_truth_refreshes_after_an_executed_call`
4. `test_eval_landings_are_taken_before_the_act_moves_the_scene`
5. `test_action_costs_add_up_to_the_step_time`
6. `test_reperceive_marks_the_wrist_image_non_home`
7. `test_absent_target_the_task_giver_says_is_there_abstains`
8. `test_a_skipped_question_is_not_offered_again`

No pinned pilot module was touched. The interface changes since the brief, collected for the plan's Produces text:
- **`AgentStep`:** `.call_records` holds every executed attempt.
- **Eval record:** gains `attempts`; `target_right_before_act` is all attempts right, and `acted_on_wrong` is any attempt wrong.
- **Action records:**
  - every action has `cost_s` (charged seconds) and `resolution`;
  - Act and ActRaised also have `pre_checks`;
  - a stop for a target the task giver said is on the table has `result = {"reason": "on the table but not found"}`, and the step is `abstained`.
- **`step_config`:** `step_config("B2-noask").proactive` is True.
- **`routines.Context`:** gains `nonhome_images`.
- **`belief.Candidate`:** gains `image_id`.
