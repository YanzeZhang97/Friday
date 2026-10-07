# Task 10 report: run driver, statistics and report

Status: DONE_WITH_CONCERNS. Snapshot: `task-10` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-10`). Base: snapshot `task-9-fix4`.

## What I implemented

Four new files, each byte-identical to its code block in `task-10-brief.md` (checked with `diff` against the blocks extracted from the brief; the brief equals the plan's Task 10 section, also checked with `diff`):

| file | lines | content |
|---|---|---|
| `pilot/tests/test_agent_stats.py` | 91 | the brief's 7 fake-data tests of the statistics |
| `pilot/cap_pilot/agent_stats.py` | 277 | `load_run`, `k_values`, `restrict_k`, `success_by_plan`, `paired_diff`, `noise_floor`, `identity_metrics`, `cost_metrics`, `calibration`, `regret`, `drift`, `cold_warm`, `ask_sweep`, `report`, `gates`, `render_markdown`, `THRESHOLDS` (plus the helpers `_rows`, `_ci`, `_time_per_state`, `_proactive`, `fmt`, `fci`) |
| `pilot/scripts/run_agent.py` | 166 | the run driver: one arm over a layout set, every flag of the Produces block, the refusal of a non-empty `--out`, the scene and writers inside `try`/`finally`, per-branch restore, the eval sidecars, `meta.json` with pinned hashes |
| `pilot/scripts/analyze_agent.py` | 24 | the analysis driver (`--runs`, `--out`; writes `<out>.json` and `<out>.md`) |

No other file in the repository changed. A `find -newer task-10-brief.md` shows only these four plus `progress.md` and `task-12-brief.md`, which carry the controller's timestamp 02:05:25, before I started. The snapshot differs from `task-9-fix4` by exactly these four files; `docs/` is unchanged.

## Tests and checks (commands and output)

RED (Step 2), before `agent_stats.py` existed:
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
tests/test_agent_stats.py:3: in <module>
    from cap_pilot import agent_stats as S
E   ImportError: cannot import name 'agent_stats' from 'cap_pilot' (/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/__init__.py)
ERROR tests/test_agent_stats.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.23s
```
The brief expected `ModuleNotFoundError`. Python 3.12 reports a missing submodule in `from cap_pilot import agent_stats` as `ImportError: cannot import name`, so this is the failure the brief meant.

A transcription slip I fixed before GREEN: my first copy of `agent_stats.py` came from a regex that stopped at the "```" string literal inside `render_markdown`, so the file was truncated. The test run showed `SyntaxError: unterminated string literal (detected at line 276)`. I extracted the blocks again with line-anchored fences and copied the file again. The file in place is byte-identical to the brief's block (277 lines).

GREEN (Step 4):
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
.......                                                                  [100%]
7 passed in 0.67s
```

Step 7, syntax check as the brief names it:
```
$ pilot/run.sh python -c "import ast; [ast.parse(open(f).read()) for f in ('scripts/run_agent.py', 'scripts/analyze_agent.py')]; print('ok')"
ok
```

Help of the run driver. This imports the whole simulator stack but constructs no Scene and contacts no server. Exit code 0. The LIBERO and robosuite banner lines are omitted here:
```
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/run_agent.py', run_name='__main__')"
usage: run_agent.py [-h] [--scene {scene1,scene2}] --layouts-from LAYOUTS_FROM
                    --out OUT --arm
                    {B0,B1,B2,B2-noask,B2-noobserve,B2-noverify,B2-fixed,B2-frozen,B2-noproactive}
                    [--perturbations PERTURBATIONS] [--limit LIMIT]
                    [--order-seed ORDER_SEED] [--ask-cost ASK_COST]
                    [--store-init STORE_INIT] [--plans PLANS]
                    [--contact-close CONTACT_CLOSE] [--sam3-url SAM3_URL]
                    [--molmo-url MOLMO_URL] [--yesno-weight YESNO_WEIGHT]
```

Import and help of the analysis driver (exit code 0):
```
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/analyze_agent.py', run_name='__main__')"
usage: analyze_agent.py [-h] --runs RUNS --out OUT
```

Fast suite. Before my files: `313 passed, 52 skipped, 5 warnings in 38.87s`. After:
```
$ pilot/run.sh pytest tests -q
320 passed, 52 skipped, 5 warnings in 38.57s
```
The 5 warnings are the pre-existing DeprecationWarnings: robosuite `__init__.py` lines 7, 8 and 9, the pyroki `Cost.create_factory`, and typing_extensions. The new tests add none under the default filters.

### Extra checks (scratchpad only, nothing written in the repository)

- **`analyze_agent.py` end to end on fake runs.** Two scenes, each with B0, B1, B2, B2rep, B2-fixed and B2-noask, plus an `ask_sweep` with points 3 and 10, all built with the test helper `_run`. Exit 0. `agent_report.json` (with `allow_nan=False`) and `agent_report.md` were written. The JSON has the keys `ask_sweep`, `gates`, `scenes`, `thresholds`. The markdown shows the gates table, the per-arm table, the paired differences (`B2-B2-fixed` included), the vs-B2 table, calibration, regret, cold and warm, and the sweep block. The UTF-8 characters δ and – were written without error under `run.sh`'s `env -i`.
- **`agent_stats` on records the real loop writes.** I ran `AgentStep.run` three times with the shared fakes (`tests/_agent_fakes.py`, the contested-target scenario of `test_agent_loop.py`, `act` and `yes_no_check` stubbed) and the driver's base keys including `target_name`. Then I ran every statistic on the files. All keys line up:
  - identity n = 3;
  - `resolution_actions_per_state` 1.0, read from the loop's `resolution` flag;
  - `regret` 0.0 from the recorded `cost_s`;
  - drift, cold and warm, and success all computed.

  The calibration bins hold only 6 of the 9 updates (concern 1).
- **Produces names.** Every `agent_stats` name in the Produces block exists. All 25 PINNED files exist, `agent/priors_v1.json` included. No `plans.jsonl` or `meta.json` key contains a token of `amodal.FORBIDDEN_TOKENS` (`true`, `truth`, `err`).

## Files changed

- created `pilot/tests/test_agent_stats.py`
- created `pilot/cap_pilot/agent_stats.py`
- created `pilot/scripts/run_agent.py`
- created `pilot/scripts/analyze_agent.py`

## Deviations from the brief

None in code: all four files are byte-identical to the brief's blocks. Process notes only:
- The RED failure reads `ImportError: cannot import name` rather than `ModuleNotFoundError` (see above).
- I wrote Steps 5 and 6 (both drivers) in one command, then ran Step 7's checks on both.

No brief line failed against the real modules, so no fix was needed. Every signature the driver composes matches the code:
- `Context` keyword fields (`nonhome_images` left at its default);
- `AgentStep(ctx, cfg_step, writer_agent, writer_eval, truth_xy, base, store=None, eval_base=None)`, `.prepare_state(belief, working, target)`, `.run(belief, target, dest, call_id, plan, call_index, rng)`, `.call_records`;
- `step_config(arm, ask_cost)`, `ARMS`;
- `Store(root, version, environment_id)`, `.load_table(priors)`, `.load_knowledge()`, `.load_corrector(factory)`, `.save_*`, `.status`, `.meta["corrector_reset"]`;
- `CapabilityTable.read_only` / `.version` / `.priors["costs_s"]`;
- `module_version(paths)`, `load_priors(path)`, `LanguagePriors(url, cache_path)`, `.pairs(vocab)`, `.shape_bin(name, vocab)`;
- `SceneBelief(environment_id, step)`, `OracleTaskGiver(truth_fn)`, `R.CorrectedOBB(corrector, table_top)`;
- `PLANS = [("direct", []), ("prep_o1", [0]), ("prep_o2", [1])]`, `perturb_layout(layout, k, home_q, config) -> (poses, robot_q, rng)`, `Writer`;
- `Scene.set_layout/.snapshot/.restore/.world_state/.close`, `PoseEstimator(scene, client)`, `.capture_views(seg, scale)`;
- `Memo(sam3, molmo)`, `.clear()`, `.n_calls`, `HybridGrounder(molmo, sam3, scale)`, `MolmoClient.alive()/.model`, `Sam3Client.alive()`;
- `PrimitiveParams(contact_close_steps=...)`, `CallRecord.d()/.success/.native_success`, `AmodalCorrector("binned", "contact", seed=...)`, `verify.WEIGHTS["vlm_yesno_wrist"]`.

## Self-review

- **CLI.** Every flag and default of the Produces block is present and the help prints them: `--scene` (default scene2), `--layouts-from`, `--out`, `--arm` (choices `loop.ARMS`), `--perturbations 3`, `--limit 0`, `--order-seed 0`, `--ask-cost 30.0`, `--store-init`, `--plans direct,prep_o1,prep_o2`, `--contact-close 60`, `--sam3-url`, `--molmo-url`, `--yesno-weight` (default `verify.WEIGHTS["vlm_yesno_wrist"]` = 0.5). The driver refuses an `--out` that exists and is not an empty directory before creating anything. The Scene and the writers live inside the `try`, and `finally` closes them.
- **Outputs.** The driver writes `meta.json` (run config, `code` hashes of the 25 PINNED files plus `scripts/run_agent.py`, `version`, `store_status`, `corrector_reset`, `table_read_only`), `steps.jsonl`, `steps.eval.jsonl`, `plans.jsonl`, `plans.eval.jsonl`, `calls.eval.jsonl` (every executed attempt, with `attempt`), `store/`, `images/` and `order.json`.
  - The base keys `{layout_id, parent_id, k, scene, state_index, target_name}` go into every record.
  - `band` and `clearance` go into the three eval files only.
  - One ask cost per run is applied to the loaded table's priors after `load_table`.
  - A read-only table predicts only: learning is off, a warning prints, and the table is not saved.
  - Every branch restores the snapshot, the home frames, the 2x frames, the tag, the clouds after `prepare_state` and a cleared Memo, and refreshes the truth.
  - A later call re-perceives into a new belief with empty clouds.
  - The truth is refreshed after every call.
  - The progress line prints the cumulative and the per-state time.
- **Truth rule.** The agent-visible outputs hold no truth-named field: `steps.jsonl` (guarded by the loop), `plans.jsonl` (base + plan, `outcomes_agent`, `success_agent`, `time_s`, `questions`, `n_calls`), `meta.json`, `order.json`, and `store/` (guarded by `Store`). Truth (landings, CallRecords, band, clearance, truth success) goes to the `*.eval.jsonl` files and the oracle only. One reading question remains on the invalid-layout row (concern 4).
- **Statistics units match the brief.**
  - A state is (layout_id, k); an episode is (layout_id, k, plan).
  - E-2 is per plan branch (right only when every acted call had the target on its own body), and acted-on-wrong is counted per step.
  - Questions are a mean over episodes. Proactive questions are unique ids, with the most states per id from the tag, skipping `skipped` records (R-16).
  - Resolution actions are counted by the loop's `resolution` flag (R-37).
  - `regret` reads each action's recorded `cost_s`, taking a routine's cost as the largest it was charged (R-46).
  - E-1 is inclusive. E-3 includes the proactive clause. E-5 uses B2 restricted to B2-fixed's k.
  - `ask_sweep` adds `B2_same_k`, and `report` adds `vs_B2[arm]`. The gates fail closed.
- **Fragility checked, no action.** `regret` pairs steps and steps.eval rows by position. This is correct because the loop writes the two records of a step in lockstep. A crash between the two writes only truncates the tail.

## Concerns (none blocks Task 11; 1 and 2 need a ruling because the fix changes behaviour)

1. **Calibration bins misplace boundary values (E-4 reads them).** `calibration` builds the bin edges with `np.arange(0.0, 1.0, 0.1)`, whose float edges are 0.30000000000000004, 0.6000000000000001 and 0.7000000000000001.
   - Probe over the shipped priors: p = 0.6 falls in no bin, p = 0.3 lands in the 0.2-0.3 bin, and p = 0.7 lands in the 0.6-0.7 bin. Every other value tested is binned once. In 20,000 random p every value fell in exactly one bin.
   - p = 0.6 is the prior of `VerifyMarked.resolves` and of `VerifyMarked.right` with all_visible False, so the first update of each such key is dropped from the bins. The real-loop probe above shows it: the bins hold 6 of 9 updates. `n` and the Brier score still count every update.
   - Later posteriors land exactly on 0.3, 0.6 or 0.7 occasionally too, for example 14/20.
   - Proposed one-line fix (a behaviour change, so not applied): bin by an integer index, `idx = np.clip(np.floor(p * 10 + EPS).astype(int), 0, 9)`, with `lo = idx / 10`. It bins every tested value once, in its decimal bin.
2. **PINNED omits two executor modules.** The version hash (`module_version` over PINNED) leaves out `planner.py` and `release.py`, both imported by `primitive.py`, the executor. The implementer notes list `planner.py` among the pinned pilot modules. It also leaves out `geometry2d.py`, used by the pinned `layouts.py`. A change to any of these would not change `version`, so a stored table would stay writable and a stored corrector would load. `bootstrap.py` and `features.py` (harness features) do not affect the agent. Adding the files changes the version recipe, so I did not add them.
3. **For the pre-declaration (Task 11), not a defect here.** `time_per_state_median_s` sums the three plan branches of a state. A step's `time_s` includes the executor's simulated seconds (the loop charges `sim_seconds`; a one-shot action's `cost_s` is the executor's seconds). So E-3's "extra time per state over B1" also contains execution-time differences, such as B2's grasp retry or a branch B1 abandons after a failed prep call. It is not only the agent's resolution overhead.
4. **Invalid-layout row (minor, truth-rule reading).** The row in `plans.jsonl` (`{base, invalid, message}`) carries the simulator's settle-check message (drift, tilt, fell, placed of the true state). This is harness bookkeeping as in the pilot, and no field is truth-named. A strict reading of the truth rule would put the message in `plans.eval.jsonl`.
5. **Marked-image names can collide across branches (minor, audit only).** Every branch's first call uses the state tag. A `VerifyMarked` image of object X written in one branch, for example a blocked neighbour's pre-check, is overwritten by a later branch's verify of X under the same tag. A step record can then point at an image another branch drew.
6. **Re-perception after a failed return (rare).** A call whose `return` stage failed after a successful release counts as placed for the agent (`physical_evidence`), so the branch goes on. The driver's next "home" capture can then be taken with the arm away from home. That wrist image is not filed in `ctx.nonhome_images`, which is R-38's rule applied to the driver. Frequency in the pilot data: 2 of 600 calls in `x_binned_frozen`, 0 of 1661 in `transfer_v2`.
7. **ResourceWarnings (cosmetic).** `json.load(open(...))` in `load_run` and `json.dump(..., open(...))` in the test helper leave files to refcounting. With `-W default`, `test_agent_stats.py` shows 26 ResourceWarnings. They are hidden under the default filters, so the brief's commands stay pristine. The pilot uses the same idiom.
8. **Progress line (cosmetic).** `calls={memo.n_calls}` shows the counts since the last `memo.clear()` (the last branch or call), not the state's total.

## Fix round (pre-review): rulings R-47 to R-52

Status: DONE. Snapshots: `task-10` (kept) and `task-10-fix1`.

**Interruption.** You reported that my previous turn was cut off after the edits. On my side the edits, the checks and a `task-10-fix1` snapshot had all been done. I re-verified from scratch:
- the diff of each file against `task-10` shows exactly the ruled changes, with no half-applied edit;
- I re-ran the statistics tests, the driver checks, the fast suite and the scratch check;
- I took the `task-10-fix1` snapshot again.

The outputs below are from that re-run.

### Changes per ruling

**R-47 (calibration bins), `agent_stats.calibration`.** The `np.arange` loop is replaced by an integer index, `idx = np.clip(np.floor(10 * p + EPS).astype(int), 0, 9)`. There is one bin per index present, with `lo = i / 10` and `hi = (i + 1) / 10`.

`hi` is written `(i + 1) / 10` instead of the ruling's `lo + 0.1`. The bin is the same, but the stored edge is 0.8, not 0.7999999999999999 (which is what 0.7 + 0.1 gives in floating point).

New test `test_calibration_bins_hold_every_boundary_value`: p = 0.6 lands in [0.6, 0.7), 0.3 in [0.3, 0.4), 0.7 in [0.7, 0.8), and 1.0 in [0.9, 1.0]. The bins hold 4 of the 4 updates. On the real-loop probe the bins now hold 9 of 9 updates; before the fix they held 6 of 9.

**R-48 (PINNED), `run_agent.py`.** PINNED now lists 28 files: 16 pilot modules first, then 12 agent files.
- `planner.py` is added after `collision.py`.
- `release.py` is added after `primitive.py`.
- `geometry2d.py` is added after `layouts.py`.

All 28 files exist and none is listed twice. The `version` of the current tree is `2c806d6c08e6`.

**R-49 (E-3 measures the agent's own time per episode), `agent_stats`.**
- New public function `agent_time(actions) -> float`. It sums the charged `cost_s` of every action whose routine is not Act or ActRaised, plus the `pre_checks` costs of the Act and ActRaised records. Nothing comes from the executor's seconds.
- `_time_per_state` is replaced by `_time_per_episode(run, agent_only)`. It groups by EPISODE (layout_id, k, plan) and sums either `agent_time(actions)` or `time_s`.
- `cost_metrics` reports `time_per_episode_median_s` (total) and `agent_time_per_episode_median_s`. Against a reference run it also reports `extra_time_median_s` (agent time, paired by episode, still the key E-3 reads together with `questions_per_state`) and `extra_total_time_median_s`.
- **No alias.** I kept no `time_per_state_median_s` alias. Its only two readers, gate E-5 and `render_markdown`, now read `time_per_episode_median_s`, so nothing reads the old key. This is the ruling's "rename consistently" branch. I chose it because the markdown header would otherwise label a per-episode median "per state".
- **Markdown.** The arm table's column is now "time per episode, total / agent (s)" and shows both medians. The vs-B2 table's column is now "B2 on those k: time per episode (s)".
- **E-5 still compares the total time per episode,** as the ruling's alias definition says. Switching it to agent time would be a one-key change if you want it.
- **New test `test_agent_time_leaves_out_the_executor_seconds`.**
  - The Act record's `cost_s` is 12.3: the executor's 12.0 s plus the 0.3 s check, following R-37's accounting. I read the ruling's "Act (cost 12.0)" as the executor's 12.0 s.
  - With a VerifyMarked of 1.2 s, agent time is 1.5 and total time is 13.5.
  - Against a one-shot reference of 10.0 s, the extra agent time is 1.5 and the extra total time is 3.5.
  - An ActRaised whose `pre_checks` hold a blocked neighbour's VerifyMarked gives 1.2.
- **Changed existing assertion** in `test_noise_floor_and_identity_and_cost`. It was `extra_time_median_s == 3.0`; it is now `extra_time_median_s == 0.0 and extra_total_time_median_s == 3.0`. Both fake runs record the same 1.2 s VerifyMarked, and the old 3.0 s difference was the total time, 5 s against 2 s.

**R-50 (truth discipline).**
- Driver: `wp.write({**base, "invalid": True})` and `wpe.write({**base, **eval_base, "invalid": True, "message": chk.message})`. I added `eval_base` so every `plans.eval.jsonl` row carries band and clearance.
- Necessary consequence in `agent_stats.load_run`: invalid rows are now dropped from `plans` and `plans_eval`. Every success statistic reads `plans_eval`. Without the filter, an invalid row made `success_by_plan`'s mean NaN (the RED run below shows n = 41), and `analyze_agent`'s `allow_nan=False` dump would raise.
- New test `test_invalid_states_stay_out_of_the_plan_tables`.

**R-51 (image names), driver.**
- A mutable holder `branch = {"plan": None}` is defined next to `save_image`.
- `save_image` prefixes `f"{plan}_"` to the file name when a plan is set.
- `branch["plan"] = None` is set just before the state's `prepare_state`, so the state's preparation has no prefix.
- `branch["plan"] = plan` is set at the top of each branch loop. The `ci > 0` `prepare_state` inside a branch therefore carries the prefix.

**R-52 (non-home capture after a failed return), driver `ci > 0` block.**
- `prev = call_recs[-1] if len(call_recs) == ci else None`. This reads "the `call_recs[-1]` just appended": `len(call_recs) == ci` holds exactly when the previous call executed.
- If `prev.failure_stage == "return"`, or a `stages` entry named "return" has ok False, then `ctx.nonhome_images.add(f"{ctx.tag}:robot0_eye_in_hand")` runs after the new tag is set. It carries a one-line comment.
- A probe of the condition's exact text from the file gives: a return failure True, a return stage not ok True, a clean success False, a lift failure False, no record False.
- Residual note: the one-shot arms B0 and B1 never consult `ctx.nonhome_images`. `oneshot_estimate` corrects every cloud, and `act(refit=False)` marks its geometry `home_only`. So R-52 has no effect for them. Unlike the pilot, which stopped at any failed call, they continue after a failed return. This happened in 2 of 600 calls in the pilot data.

### Tests, commands and output

RED, with the new and changed tests before the `agent_stats` edits:
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
E       assert (3.0 == 0.0 ± 1.0e-12                      (extra_time was still the total time)
E       assert ([0.2, 0.6000000000000001, 0.9] == [0.3, 0.6, 0.7, 0.9]
E       AttributeError: module 'cap_pilot.agent_stats' has no attribute 'agent_time'
E       assert (41 == 40)
FAILED tests/test_agent_stats.py::test_noise_floor_and_identity_and_cost
FAILED tests/test_agent_stats.py::test_calibration_bins_hold_every_boundary_value
FAILED tests/test_agent_stats.py::test_agent_time_leaves_out_the_executor_seconds
FAILED tests/test_agent_stats.py::test_invalid_states_stay_out_of_the_plan_tables
4 failed, 6 passed in 0.73s
```

GREEN, and the re-run after the interruption:
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
10 passed in 0.74s
$ pilot/run.sh python -c "import ast; [ast.parse(open(f).read()) for f in ('scripts/run_agent.py', 'scripts/analyze_agent.py')]; print('ok')"
ok
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/run_agent.py', run_name='__main__')"
usage: run_agent.py [-h] [--scene {scene1,scene2}] --layouts-from LAYOUTS_FROM --out OUT --arm {B0,B1,B2,B2-noask,...} ... [--yesno-weight YESNO_WEIGHT]   (exit 0, all 14 flags)
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/analyze_agent.py', run_name='__main__')"
usage: analyze_agent.py [-h] --runs RUNS --out OUT                                                                                                      (exit 0)
$ pilot/run.sh pytest tests -q
323 passed, 52 skipped, 5 warnings in 43.17s
```
The suite count is 320 + 3 new tests. The warnings are the same 5 pre-existing DeprecationWarnings.

Scratch checks (scratchpad only, nothing written in the repository):
- **`analyze_agent.py` end to end.** I ran it on fake runs for two scenes (B0, B1, B2, B2rep, B2-fixed, B2-noask, plus a sweep with points 3 and 10) and appended one invalid row to each B2 `plans.eval.jsonl`.
  - Exit 0. The markdown headers read "time per episode, total / agent (s)" and "B2 on those k: time per episode (s)". B2's row shows `5.0 / 1.2`.
  - The B2 cost dict is `time_per_episode_median_s` 5.0, `agent_time_per_episode_median_s` 1.2, `extra_time_median_s` 0.0, `extra_total_time_median_s` 3.0.
  - `time_per_state` appears nowhere in the JSON.
  - B2 success n = 40: the invalid row is left out.
  - E-5 compares 5.0 against 9.0. The gates compute E-1 True, E-2 False, E-3 True, E-4 False, E-5 True.
  - The calibration bins are `[(0.8, 0.9, 40)]`, and the sweep keys are `3`, `10`, `B2_same_k`.
- **Real-loop record probe.** Three `AgentStep.run` with the shared fakes:
  - the calibration bins hold 9 of 9 updates, in the bins 0.6, 0.8 and 0.9;
  - agent time is 1.2 s per step against a total of 13.2 s, of which 12.0 s is the executor's;
  - identity and success are unchanged.
- **`cost_metrics` edge cases,** with warnings raised as errors and none raised:
  - an empty reference gives `extra_*` None;
  - a partial reference pairs on the shared episodes only;
  - a run with no steps gives None everywhere.

### Files that differ from snapshot `task-9-fix4` (as of `task-10-fix1`)

- `pilot/cap_pilot/agent_stats.py`: new (299 lines; the R-47, R-49 and R-50 changes on top of the brief's block).
- `pilot/scripts/run_agent.py`: new (175 lines; the R-48, R-50, R-51 and R-52 changes on top of the brief's block).
- `pilot/scripts/analyze_agent.py`: new (24 lines; unchanged in this round, still byte-identical to the brief).
- `pilot/tests/test_agent_stats.py`: new (125 lines; the brief's 7 tests with one changed assertion, plus 3 new tests).
- `docs/superpowers/specs/2026-10-03-agent-v1-design.md`: the E-3 wording aligned with R-49. This edit is the controller's, at 02:24; I did not edit it.

### For the plan sync (the Produces block)

- `agent_stats` gains `agent_time(actions) -> float`.
- `cost_metrics` keys are now `time_per_episode_median_s`, `agent_time_per_episode_median_s`, `questions_per_state`, `proactive_questions`, `proactive_max_per_pair` and `resolution_actions_per_state`, plus `extra_time_median_s` (agent time) and `extra_total_time_median_s` against a reference. `time_per_state_median_s` is gone.
- `load_run` drops invalid rows.
- The driver writes the invalid row to both plan files, with the settle message only in `plans.eval.jsonl`.
- Marked-image file names carry the plan prefix inside a branch.
- PINNED lists 28 files.

### Concerns after the fix round

Concerns 1 to 6 of the first round are addressed by R-47 to R-52. Concerns 7 and 8 (ResourceWarnings under `-W default`, the progress line's `calls=` count) are cosmetic and unchanged. One new note: E-5 still compares total time per episode, not agent time; see R-49 above.

## Fix round 1 (post-review): rulings R-53 to R-62

Status: DONE. Snapshot: `task-10-fix2` (the labels `task-10` and `task-10-fix1` are kept).

### Changes per ruling

**R-53 (abstentions and E-2's denominator), `agent_stats`.**
- New `abstention_metrics(run)`, computed per episode (layout_id, k, plan). It returns:
  - `abstentions_per_episode`: the mean count of steps with `abstained`;
  - `share_episodes_without_act`: the episodes in which no step `acted`;
  - `episodes`;
  - `outcomes_agent`: the counts of `outcome_agent` values over the steps.
- `identity_metrics` gains `plans_with_act` (E-2's denominator: plan branches with an executed act, equal to the share's `n`) and `plans` (all plan branches).
- `report` adds `R["abstention"][arm]`. The markdown has a new table: "plans with an executed act (E-2 denominator)" as "k of n", abstentions per episode, episodes without an act, and agent outcomes.
- Test `test_abstentions_and_the_e2_denominator` uses one arm with 4 episodes, one of which abstains without acting. It checks 0.25 abstentions per episode, a 0.25 share without an act, outcomes `{abstained: 1, failure: 1, success: 3}`, and E-2 at 2/3 over 3 of 4 plans. It also checks the report keys and the markdown row `| B2-noask | 3 of 4 | 0.25 | 0.25 |`.
- To make the fake data match the loop's records, the brief's `_run` helper now writes `abstained: False` in its step records.
- Note: "episodes without an act" counts abstained, infeasible and blocked episodes alike; the outcome counts tell them apart.

**R-54 (E-1 needs both scenes), `gates`.**
- A new constant `DECLARED_SCENES = ("scene1", "scene2")`.
- E-1's verdict is None when a declared scene is missing (reported, not passed). With both scenes present it is True only when both pass. Undeclared scenes stay in `per_scene` but do not enter the verdict.
- A report with no scene at all keeps False (fail closed). This keeps the brief's assertion; the ruling covers the one-scene case.
- The markdown prints one line under the gates table: "E-1 needs both declared scenes (scene1, scene2): None means one is missing (reported, not passed)."
- New test `test_e1_needs_both_declared_scenes`: one scene gives None, both passing give True, one low bound gives False.
- In `test_gates_fail_closed_and_pass_on_a_clear_case` (a scene1-only report) the brief's "every verdict in (True, False)" now reads: E-2 to E-5 in (True, False), and E-1 is None with scene1's per-scene value a bool.

**R-55 (E-3's measured values in the markdown).** The arm table gains the column "extra over B1, agent / total (s)", filled from `extra_time_median_s` and `extra_total_time_median_s`, with – when a scene has no B1. The gates test now also asserts the header and B2's `| 0.0 / 3.0 |`: the same 1.2 s check in both runs, and 5 s against 2 s of total time.

**R-56.** `_ci(..., n_boot=1000)`. Test `test_ci_uses_1000_resamples` pins it with a monkeypatched `cluster_bootstrap_mean`.

**R-57 (regret).**
- Steps and eval records are paired by `call_id` through a dict of the eval rows; a step without an eval row is skipped, and `n_steps` counts the pairs.
- No eval rows, or no pair, gives `n_steps` 0 and `mean_regret_s` / `median_regret_s` None (not NaN).
- The docstring now says: a lower bound when some tried routine landed right, else the whole spent cost. The markdown line says the same.
- The fake records now carry the loop's `call_id`: the `_run` helper and the per-plan identity test.
- Test `test_regret_pairs_by_call_id_and_is_none_without_eval_rows` writes the eval rows in reverse order. It expects 5.0 by `call_id`; positional pairing gives 0.6. It also checks that a run without `steps.eval.jsonl` gives None.

**R-58 (`load_run`).** It raises `FileNotFoundError("run directory not found: <path>")` or `FileNotFoundError("plans.eval.jsonl not found: <path>")`. An existing but empty `plans.eval.jsonl` is accepted. The fix-round-0 tests that wrote only `steps.jsonl` now also write an empty `plans.eval.jsonl`. Test `test_load_run_refuses_a_missing_run`.

**R-59, driver.** `os.makedirs(<out>/images)` moved inside the `try`, after both server checks.

Scratch probe: I ran the driver with both URLs on the closed port 9; no Scene was built and no real server was contacted. It exits 1 with `PerceptionUnavailable: SAM3 not reachable at http://127.0.0.1:9`. A fresh `--out` is not created, and a pre-made empty `--out` stays empty (0 entries).

**R-60, driver.**
- `guard_record` is imported from `cap_pilot.agent.persist`.
- The `meta.json` dict is built as `meta`, guarded, then dumped.
- Both `plans.jsonl` row shapes (invalid, and plan) are guarded before `wp.write`.

Scratch probe: realistic meta dicts for scene1 and scene2 (real prompts, the 29 code hashes) and both row shapes pass, and a `true_xy` key is refused.

**R-61 (the plan's truth success), driver.**
- New module-level `SUCCESS_RULE` text and a pure `plan_truth(call_recs, attempts, n_calls, tol)` function. Its rule:
  - `raw` means every call ran and each call's last attempt succeeded;
  - `viol` means any executed attempt of the plan had a side effect above `tol`, or a toppled or off-table object;
  - the result is `success = raw and not viol`, plus `raw_success`, `side_effect_violation` and `success_rule`.
- This is harness.py's rule (`viol` accumulates over every executed call, strictly above `side_effect_tol`), extended over every attempt, since a grasp retry is its own executor call.
- The driver keeps `attempts` per branch (`attempts.extend(step.call_records)` after each call). `plans.eval.jsonl` rows carry `**plan_truth(call_recs, attempts, len(calls), prim.p.side_effect_tol)` and keep `native_success`.
- I added `raw_success` and `side_effect_violation` as the pilot's plan record has them.
- Test `test_plan_truth_success_follows_the_pilot_rule` loads the driver with `runpy.run_path`, so `main()` does not run. It checks:
  - all ok gives True, and a missing call gives False;
  - a failed first attempt that moved a neighbour 8 cm gives False (`raw` True, `viol` True);
  - a toppled or off-table object gives False;
  - a displacement exactly at the tolerance gives True;
  - the rule text names harness.py.
- Side effect of this test: running `test_agent_stats.py` alone now imports the simulator stack (about 3 s) and shows the 5 pre-existing DeprecationWarnings. The fast-suite count is unchanged at 5.

**R-62 (cold against warm), `agent_stats.cold_warm`.**
- It now returns `cold` (success over all states) and `warm` (success without the run's first state), plus `first_state_index`, `agent_time_cold_median_s` and `agent_time_warm_median_s` (the agent's own time per episode).
- `report` computes it for every arm (`R["cold_warm"][arm]`). The markdown shows one row per arm.
- Test `test_cold_warm_per_arm_with_agent_time`: success 0.5 (n = 2) cold against 1.0 (n = 1) warm; agent time 16.2 cold against 1.2 warm; the report has a `cold_warm` entry for each arm.

### Tests, commands and output

RED, with the new tests and the changed assertions before the code edits:
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
E       AttributeError: module 'cap_pilot.agent_stats' has no attribute 'abstention_metrics'
E       assert [500] == [1000]
E       assert (2 == 2 and 0.5999999999999996 == 5.0 ± 5.0e-06            (regret paired by position)
E       Failed: DID NOT RAISE FileNotFoundError
E       KeyError: 'plan_truth'
E       KeyError: 'first_state_index'
FAILED tests/test_agent_stats.py::test_gates_fail_closed_and_pass_on_a_clear_case          (E-1 verdict False, not None)
FAILED tests/test_agent_stats.py::test_abstentions_and_the_e2_denominator
FAILED tests/test_agent_stats.py::test_e1_needs_both_declared_scenes
FAILED tests/test_agent_stats.py::test_ci_uses_1000_resamples
FAILED tests/test_agent_stats.py::test_regret_pairs_by_call_id_and_is_none_without_eval_rows
FAILED tests/test_agent_stats.py::test_load_run_refuses_a_missing_run
FAILED tests/test_agent_stats.py::test_plan_truth_success_follows_the_pilot_rule
FAILED tests/test_agent_stats.py::test_cold_warm_per_arm_with_agent_time
8 failed, 9 passed, 5 warnings in 3.56s
```

GREEN:
```
$ pilot/run.sh pytest tests/test_agent_stats.py -q
17 passed, 5 warnings in 3.77s        (the 5 pre-existing DeprecationWarnings: robosuite lines 7/8/9, pyroki, typing_extensions; pulled in by the R-61 test's driver import)
$ pilot/run.sh python -c "import ast; [ast.parse(open(f).read()) for f in ('scripts/run_agent.py', 'scripts/analyze_agent.py')]; print('ok')"
ok
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/run_agent.py', run_name='__main__')"
usage: run_agent.py [-h] [--scene {scene1,scene2}] --layouts-from LAYOUTS_FROM --out OUT --arm {...} ... [--yesno-weight YESNO_WEIGHT]      (exit 0)
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/analyze_agent.py', run_name='__main__')"
usage: analyze_agent.py [-h] --runs RUNS --out OUT                                                                                      (exit 0)
$ pilot/run.sh pytest tests -q
330 passed, 52 skipped, 5 warnings in 43.13s       (323 + 7 new tests; the 5 warnings are the pre-existing DeprecationWarnings)
```

Scratch checks (scratchpad only):
- **`analyze_agent.py` end to end** on fake runs for two scenes (B0, B1, B2, B2rep, B2-fixed, B2-noask, plus a sweep with points 3 and 10). In B2-noask every fifth state's episode abstains without acting, and each B2 `plans.eval.jsonl` has one invalid row.
  - Exit 0. E-1 is True with both scenes, and the E-1 note line prints.
  - The arm table shows "extra over B1, agent / total (s)", for example B0 `0.0 / 3.0`.
  - The abstention table shows B2-noask at `16 of 20 | 0.20 | 0.20 | {"abstained": 4, "failure": 5, "success": 11}`.
  - `abstention`, `cold_warm` (every arm, with agent times) and `regret` (n_steps 40, paired by `call_id`) are all in the JSON.
- **The missing-run case.** A `runs.json` that names a missing run directory makes analyze_agent exit 1 with `FileNotFoundError: run directory not found: .../fake/scene1/no_such_run`, and no report file is written.
- **Real-loop record probe.** Three `AgentStep.run` with the shared fakes. Regret pairs all 3 steps by the loop's own `call_id`. Abstentions are 0.0 with outcomes `{success: 3}`, E-2's denominator is 3 of 3, and the calibration bins hold 9 of 9 updates. `cold_warm` gives 1.0 (n = 3) cold against 1.0 (n = 2) warm. The report has the keys `abstention` and `cold_warm`.

### Files that differ from snapshot `task-10-fix1` (as of `task-10-fix2`)

- `pilot/cap_pilot/agent_stats.py` (341 lines): R-53, R-54, R-55, R-56, R-57, R-58, R-62.
- `pilot/scripts/run_agent.py` (190 lines): R-59, R-60, R-61.
- `pilot/tests/test_agent_stats.py` (210 lines): 7 new tests; the `_run` helper and the per-plan identity test carry `call_id` (and `abstained` in the helper); the gates test's E-1 assertion and its two new markdown assertions; empty `plans.eval.jsonl` in the two fix-round-0 tests.

`pilot/scripts/analyze_agent.py` and `docs/` are unchanged since `task-10-fix1`. Against `task-9-fix4`, the four new files differ, plus your 02:24 spec edit.

### For the plan sync (the Produces block)

- `agent_stats` gains `abstention_metrics(run) -> dict`, `DECLARED_SCENES`, and `identity_metrics(...)["plans_with_act" / "plans"]`.
- `_ci` uses 1000 resamples.
- `regret` pairs by `call_id` and gives None without pairs.
- `load_run` raises `FileNotFoundError`.
- `cold_warm` adds `first_state_index` and `agent_time_{cold,warm}_median_s`, and `report` gives `R["cold_warm"]` per arm and `R["abstention"]` per arm.
- E-1's verdict can be None.
- The driver gains `SUCCESS_RULE` and `plan_truth(call_recs, attempts, n_calls, tol)`. `plans.eval.jsonl` rows carry `success`, `raw_success`, `side_effect_violation` and `success_rule`. `meta.json` and the `plans.jsonl` rows are guarded, and `<out>/images` is created after the server checks.

### Notes and concerns

1. **The proactive clarification charges no time.** `prepare_state` runs outside any step's time accounting, and the task giver's answers are instant. So cold-against-warm agent time shows only the clarification's indirect effect (fewer in-loop questions later). Its direct cost appears only as the proactive question count that E-3 checks. If the first state should "pay" in time, a fixed charge per asked clarification would have to be recorded. That would be a loop or driver change for a ruling.
2. **R-54 with no scene at all.** I kept False (fail closed) rather than None, as the brief's test asserts. Say if you want None there too.
3. Concerns 7 and 8 of the first round (ResourceWarnings under `-W default`, the progress line's `calls=` count) are unchanged and cosmetic. E-5 still compares total time per episode.
