# Pre-flight rulings (2026-10-03) on preflight-scan.md Section E

The spec (docs/superpowers/specs/2026-10-03-agent-v1-design.md) is the binding authority; where a ruling changes the spec, the spec gets an
"(Amended at pre-flight, 2026-10-03: ...)" note in the section named, in the style of the planning-time amendments. Every ruling is applied to the plan
text and code (docs/superpowers/plans/2026-10-03-agent-v1.md) so that each task brief is self-contained.

E1 — extent convention. `Candidate.extent = [hx, hy, hz]`: hx >= hy the horizontal side lengths of the fitted box, hz the side along the most vertical
axis (the column of `ObjectEstimate.R` with the largest |R[2, i]|). Add `ordered_extent(extent, R) -> list[3]` to belief.py (R None -> the input is
already in this convention) and call it in routines before `add_candidate`. Checks: ratio on hx (spec 3.2a "largest extent" of the box between
cameras), gripper on hy (spec 3.2c smallest horizontal extent), environment on max(extent) (3.2d); `Knowledge.record_extent` records max(extent).
Keep the T1 test's expectations (big [0.26, 0.09, 0.05]: ratio, environment, gripper all True). Cost if wrong: one wrong contested mark per odd box.
E2 — ratio is symmetric (spec 3.2a); fix the test: f2["ratio"] is True.
E3 — `leader()` returns the live human-confirmed candidate first (s1 = its support, s2 = the best support among the others); the human witness is
what plan_state and act must follow (spec 3.6 reliability 1.0).
E4 — fake points (30, 30) / (90, 30) in the T8 and T9 tests, as test_observe_measure uses.
E5 — the two T9 tests pass `pairs=set()` (the proactive path is exercised by the Task 12 smoke, which expects its marked images).
E6 — patch `R.visible` in the T9 loop test as T8 does.
E7 — T4 test samples x = 32 + RADIUS - 5 (inside the white disc, outside the 3 px outline); the file has 7 tests.
E8 — recompute every "Expected: N passed" line from the amended scratch run; the T8 hint about hd=inf is replaced by the real cause.
E9 — `view_plan(ctx, ob, fallback_xy=None)`: with no live candidates the search centre is `fallback_xy` (the loop passes the mean of the other
objects' live candidate centres) else the point 0.5 m in front of the robot base (`scene.base_pos + [0.5, 0, 0]`, z = table_top). Review Focus 2 gets
a test that reaches view_plan on an absent object through the real `_observe` if the fakes allow it cheaply; otherwise a unit test of `view_plan` on a
belief without candidates (no IndexError, the family poses returned around the fallback) plus the existing loop test with the `_observe` patch.
E10 — absent branch of `choose_next`: ObserveView(search) only when `options.views` is non-empty; else AskUser("on_table") within budget; else Infeasible.
E11 — the driver restores `ctx.frames`, `ctx.frames_hi`, `ctx.tag` (and clears the memo) to the state's home captures at the start of every plan
branch; `ctx.clouds` is snapshotted after `prepare_state` and restored (copied) with the deep-copied belief0 at every branch start and reset whenever a
new SceneBelief is created; the truth dict the oracle and the landings read is refreshed from `scene.world_state()` after every call.
E12 — `act` seeds the geometry fit with `np.random.default_rng(stable_seed(call_id, "geo"))`; the executor's rng is not drawn before `execute`
(spec 9.1: arms share execution noise). `act` gets `call_id` as a parameter.
E13 — priors JSON: `GroundHome.right` status unverified = 0.30 (spec 5: contested or unverified 0.30). `Act.success` {} = 0.88 stays; spec 5's row
becomes "0.88 (the mean of the deterministic ceilings 0.84 / 0.92; the environment is not a condition key, so no per-scene prior)" — amend the spec.
E14 — priors JSON: drop the two single-key `name_class` rows; add `{"status": "confirmed", "name_class": "confusable_unbound"}: 0.60` (source: scene 1
tomato sauce 135 of 336 wrong although the cameras agree). `prior_for` resolves equal-length ties by file order and the JSON must hold no two
equal-length rows that can both match one condition (add a T2 test that asserts this on the shipped file). Spec 5's table rows change accordingly
(the 'bound' row goes: a bound name uses the status rows, its binding acts as an exclusion).
E15 — AskUser's `p_r` = `table.predict("AskUser.right", {})["p"]` (both call sites); the analysis takes every action's recorded `cost_s` instead of a
hard-coded cost table (the ask10 / ask100 runs carry their own ask cost).
E16 — drop the `counters.resolutions >= budget.resolution_actions` disjunct from the post-budget fallback (spec 4.4: a question only for a
confusable name or p_now < 0.5).
E17 — the driver refuses any non-empty `--out` directory (any entry inside), and the Scene (and everything that needs closing) is created inside the
`try` so the `finally` always closes it.
E18 — the CallRecord stream is written to `calls.eval.jsonl` (truth); no agent-visible file carries CallRecord fields.
E19 — gates: (i) E-3 adds "proactive clarifications at most one per pair per environment", computed from the proactive log deduplicated by an id
`"{environment_id}:{a}~{b}"` carried by every proactive entry; the step record's `proactive` field holds only the entries asked in that state's own
`prepare_state` (the log is reset per state), and `proactive_questions` counts unique ids. (ii) E-1 is inclusive: lower bound >= delta (spec 9.4
"compared inclusively"). (iii) E-2 is per plan: a plan branch counts as right when every acted call in it had `target_right_before_act` True; the
rate's unit is (layout, k, plan); "fewer actions on a wrong target than under B1" compares the counts of acted_on_wrong steps. (iv) E-5 and every
comparison with a k = 1 run restrict B2's success pairs and cost medians to the k values present in the other run.
E20 — "per state" in the budgets means per episode: a plan branch of a state is one episode with its own Counters (as the plan has); `questions_per_state`
is the mean over episodes (layout, k, plan), not the sum over branches. Amend spec 4.4's wording ("per target per episode; each plan branch of a state
is one episode").
E21 — in-loop AskUser keeps the "which" form (spec 8 allows it; one 30 s question instead of one per letter). On a letter answer it writes a binding
for the name (the chosen candidate's shape bin, excludes = []); no distinctness fact from a single-name question (facts come from the proactive
clarification, which asks about both names of a pair). Amend spec 3.6 accordingly.
E22 — (a) `ctx.clouds` receives points only from voting masks (`if vote:`); the pose comes from the clouds of the images that support the leader
(spec 3.1). (b) the ObserveView candidate runs `extent_flags` (other = None, env_p90 from knowledge, grasp_target = the object is the step's target) and
a hit marks the object contested. (c) view availability is checked under every combination of the contested neighbours' candidates, with the same cap
as `act` (beyond the cap: leaders only, recorded as `hypotheses_capped`): a view is available only if free under every hypothesis (spec 3.5).
E23 — `act(..., refit: bool)`: the loop passes `refit = not cfg.oneshot`; with `refit=False` and `ob.pose` set by `oneshot_estimate`, that pose is used
and no geometry fit runs; `ctx._oneshot_geometry` is removed.
E24 — the Act.success key `clearance_band` becomes `clearance_bin`, computed from the belief: d = min over the other objects' leaders of
(|xy_target - xy_other| - (hx_target + hx_other) / 2), binned with `cap_pilot.layouts.band_of` (edges blocked < 0, tight < 0.02, near < 0.06, free);
None when no other object has a leader. `Layout.band` stays in the eval sidecar only. Amend spec 2's "clearance band (as in the pilot)" to say so.
E25 — fix the text mismatches listed (T2 L458 description vs code; the file-structure table names match the code; T4 lists WHICH; T10/T12 runs.json
shape agrees with the code; T12 per-state time wording matches the printed cumulative time, or print the per-state time; T11's pre-declaration carries
the "<5 wrong cases" rule and the hashes paragraph T12 cites).
E26 — `corrector.json` = {"version", "environment_id", "state"}; every `cases.jsonl` row carries "version" and "environment_id"; a corrector whose
version differs is not loaded: the factory's fresh corrector is used and `corrector_reset: true` is recorded in the store's `meta.json`.
E27 — the two guard-only tests assert something explicit (json.dumps round trip and the presence of the named keys); the T7 budget test drives
`counters.resolutions` up as actions are chosen and asserts VerifyMarked is chosen at most once and no resolution action after the budget (Review Focus 4);
the fake Context builders live once in `pilot/tests/_agent_fakes.py` (created by Task 8, imported by Task 9's tests); the shape-features-plus-correct
block becomes one helper in routines.py used by `_estimate` and `oneshot_estimate`.
