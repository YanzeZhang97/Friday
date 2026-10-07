# Capability-aware agent v1.1, evaluation: pre-declaration

Written 2026-10-06 and frozen after the two-state smoke run per scene (`outputs/pilot/agent11_smoke_scene{2,1}`), before the first full run. The entries that depend on the smoke runs (the check of the pinned module hashes against the smoke runs' `meta.json`, the smoke's own figures) were filled after them. Written by a second Claude Code session on the user's decision of 2026-10-06; the execution ledger is `.superpowers/sdd/2026-10-06-agent-v1.1/progress.md`, which records every step and command of the re-run.

**What v1.1 is.** The v1 evaluation (26 runs, 2026-10-04 to 2026-10-06; [results](capability-agent-results.md)) ran under module version 2c806d6c08e6. Its final review found defects of that run version, corrected after the runs in one fix wave (results Section 7, item 20; `.superpowers/sdd/2026-10-03-agent-v1/final-fixwave-report.md`; module version 5638c92f539e), and left one parked defect to fix before any re-run (the v1 ledger's last rulings). v1.1 is **the same evaluation on the corrected code**: the same design, states, seeds, arms, k, servers, metrics, gates, thresholds and analysis code. Nothing in the agent's design changed; every code change corrects the implementation toward the design as written or as amended at execution (the design's notes "Amended after the runs" and "Aligned after the runs", 2026-10-06). The v1 pre-declaration ([capability-agent-predeclaration.md](capability-agent-predeclaration.md), frozen 2026-10-04) is not edited; this document replaces it for v1.1 and repeats what it keeps, so that it can be read alone. Where a passage is the v1 text, it is marked "(as v1)".

Design: [2026-10-03-agent-v1-design.md](superpowers/specs/2026-10-03-agent-v1-design.md), Sections 9.1 to 9.6 as amended at execution; the section numbers below are its. Statistics: `pilot/cap_pilot/agent_stats.py`; the gate clauses below follow its `THRESHOLDS` and `gates()`, unchanged since v1's freezing.

Question (as v1): whether the capability-aware agent (an explicit belief over what it perceives, a capability table, an expected-value choice between a marked check, a viewpoint change, a question to the task giver and acting) puts the named object on its own body and raises plan success over the ASPIRE-style baseline by more than the run-to-run noise in both LIBERO living-room scenes, at a time cost its budgets bound and with a calibrated table; and what each part contributes. Reported beside it, not gated: how the corrected code moves the v1 numbers (the section "Expected changes against v1").

## States, episodes, steps (as v1)

Scene 1: the 112 layouts of `outputs/pilot/transfer_v2` x k perturbations (`perturb_layout`, robot at home), 336 states at k = 3 (the design's "336 layouts" are these states). Scene 2: the 48 layouts of `outputs/pilot/transfer_scene2` x k perturbations, 144 states at k = 3. Three plans per state (`direct`, `prep_o1`, `prep_o2`), so a k = 3 run has 1008 plan evaluations in scene 1 and 432 in scene 2.

A **state** is (layout, k). An **episode** is one plan branch of a state, (layout, k, plan); the budgets and counters are per episode (design 4.4, amended at pre-flight). A **step** is one executor call inside an episode (a plan with a preparation has up to two). Plan success is the simulator's, by the pilot's rule (every call's last executed attempt succeeded and no executed attempt moved another object beyond the tolerance, toppled one or took one off the table), never the agent's own verdict. A state whose perturbed layout fails the settle check has no plans (an invalid row) and is left out of the tables. The assumptions of design Section 11 hold for every arm.

## Arms and runs (design 9.1; as v1, with the v1.1 output locations)

All arms on the same states and seeds, paired by (layout, k, plan). k = 3 for B0, B1, B2 and B2rep; the ablations and the ask-cost sweep run at k = 1, the first perturbation of each layout.

| Arm | k | Content | Question |
|---|---|---|---|
| B0 | 3 | text grounding, one-shot perception, the current executor | the ASPIRE-style baseline |
| B1 | 3 | hybrid grounding, one-shot, no doubt handling | the value of the better grounding alone |
| B2 | 3 | the agent of the design | main result |
| B2rep | 3 | B2 again, identical configuration | the noise floor δ (9.3) |
| B2-noask | 1 | no in-loop AskUser (the step abstains instead); the proactive clarification stays | the value of asking in the loop |
| B2-noobserve | 1 | no ObserveView | the value of viewpoint changes |
| B2-noverify | 1 | no VerifyMarked | the value of the marked check |
| B2-fixed | 1 | fixed-order policy: ObserveView in family order until the status rule confirms, then AskUser, then Act with the raised verification threshold | the value of capability planning (E-5) |
| B2-frozen | 1 | frozen capability table (the corrector, the extent statistics and the bindings keep learning) | the value of learning the table |
| B2-noproactive | 1 | no proactive clarification | the value of the once-per-environment clarification |
| ask3, ask10, ask100 | 1 | B2 with the ask cost 3, 10, 100 s | sensitivity (9.5) |

Runs are sequential, one Molmo client at a time (Molmo2-8B on 8122, SAM3 on 8114: the same server processes v1 used, up since 2026-09-30), order seed 0, ask cost 30 s unless named, wrist yes/no weight 0.0 (`--yesno-weight 0.0`, decided below), each from an empty store (the table from the priors; the corrector and the bindings from nothing), scene 2 first. Per scene: 4 runs at k = 3, 6 ablations and 3 sweep runs at k = 1; 26 runs in all. A k = 1 run covers 112 states (336 episodes) in scene 1 and 48 states (144 episodes) in scene 2.

Outputs: `outputs/pilot/agent11_<scene>_<arm>/` with the log `outputs/pilot/agent11_<scene>_<arm>.log`, by `.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh` (the v1 chain script with the prefix `agent11_` and timestamps; its log `outputs/pilot/agent11_chain.log`). The v1 outputs (`outputs/pilot/agent_scene*`) are not touched or reused; the driver refuses a non-empty output directory. The Molmo language-prior cache `outputs/pilot/agent_language_priors.json` is reused as it is (hash below), so every v1.1 run has v1's confusable pairs and shape priors.

## Metrics and units (design 9.2; as v1)

Computed by `agent_stats.py` from each run's `steps`, `steps.eval`, `plans` and `plans.eval` tables.

- Task success per plan: the mean of plan success over episodes, with the 95 % cluster-bootstrap CI by parent layout (1000 resamples, seed 0). Paired differences a - b on (layout_id, k, plan), only the k values both runs have, with the same CI.
- Target on its own body before acting: per episode, right when every acted call in it had the target on its own body before acting. The share's denominator is the episodes with an executed act (`plans_with_act`, of all episodes `plans`); an abstaining episode is left out of the share. Actions executed on a wrong target (`acted_on_wrong`): counted per step, with the number of steps.
- Abstentions: per episode, the mean number of abstaining steps (`abstentions_per_episode`) and the share of episodes with no executed act (`share_episodes_without_act`), beside the agent's outcome counts over steps.
- Time per episode, two measures: the total (the steps' `time_s`, the executor's simulated seconds included) and the agent's own (every action's charged `cost_s` except Act and ActRaised, plus the checks recorded inside an Act: the wrist yes/no and a blocked neighbour's marked check, `pre_checks`); medians over episodes (`time_per_episode_median_s`, `agent_time_per_episode_median_s`). The extra time over B1 is the median over episodes of the paired difference, for both measures (`extra_time_median_s` for the agent's own time, which E-3 reads; `extra_total_time_median_s`).
- Questions per episode (`questions_per_state`, mean over episodes of the in-loop questions asked), resolution actions per episode (`resolution_actions_per_state`, mean over episodes), proactive clarifications by unique id (`proactive_questions`) and the largest number of states one id was asked in (`proactive_max_per_pair`; a clarification skipped because no mark was visible asked nothing and is not counted). The keys say "state"; the unit is the episode.
- Calibration of the table (B2): every table update of the run, its predicted p before the update against the outcome (1 or 0), in bins by the integer index floor(10 p + 1e-9) clipped to 0..9; the bin's n, mean predicted and realised rate; the Brier score over all updates (`brier`); per routine, the n, the mean predicted p and the realised rate.
- Decision regret: per step, the resolution cost spent minus the cost of the cheapest tried routine whose leader landed on the right body, else the whole cost spent; a lower bound on the regret against the oracle choice.
- Table drift: the first third of states against the last third by state index (n, mean predicted, realised). Cold against warm: success per plan and the agent's own time with every state (cold) and without the run's first state, which pays the proactive clarifications (warm).

## Noise floor (design 9.3; as v1)

δ is the difference between two runs of B2 with identical configuration (Molmo is not bit-reproducible), per scene: the absolute difference of the success per plan of B2 and B2rep (all episodes of each run, unpaired). It is a single observed difference and is used as measured. In v1 it was 0.000 in both scenes because the pipeline reproduced itself decision for decision (results Section 7, item 1); the same is expected here and E-1's bar then reduces to a lower bound of at least 0. A non-zero δ would mean the pipeline is no longer reproducible under the servers' current state and is reported as such.

## Gates (design 9.4; as v1, unchanged)

Pre-declared and frozen before the runs, compared inclusively (a value equal to its threshold passes) and fail closed: a gate whose input is missing (a run, a value, a bin with n >= 20; for E-1 also a scene) is not passed. The tolerance of 1e-9 applies to the float comparisons of E-1 to E-4 only; the integer comparisons (E-2's count of actions on a wrong target, E-3's proactive maximum) carry none. Strict comparisons are marked. The thresholds of `agent_stats.THRESHOLDS`:

```
THRESHOLDS = {"E-1": {"lower_bound_at_least_delta": True}, "E-2": {"right_before_act_min": 0.90, "unit": "plan"},
              "E-3": {"extra_time_median_max_s": 6.0, "in_loop_questions_per_state_max": 1.0, "proactive_per_pair_per_environment_max": 1},
              "E-4": {"abs_calibration_gap_max": 0.10, "bin_n_min": 20}, "E-5": {"success_not_lower": True, "time_lower": True}}
```

E-2 to E-5 are computed per scene and pass when every scene in the report passes (both scenes are run). The comparisons with a k = 1 run (E-5) use B2's matching k only: the paired difference merges on (layout_id, k, plan), and B2's time is taken over the same k values.

- **E-1.** Design: "B2 - B0 success per plan has its 95 % cluster-bootstrap lower bound above δ in both scenes." Computed: in each scene, the lower end of the 95 % CI of the paired difference B2 - B0 (k = 3, by parent layout) is at least that scene's δ. E-1 passes only when both scenes are present and each passes; with one scene missing it is reported, not passed.
- **E-2.** Design: "the target is on its own body before acting in at least 0.90 of the plans, and actions on a wrong target are fewer than under B1." Computed: in each scene, B2's share of episodes whose every acted call had the target on its own body before acting, over the episodes with an executed act, is at least 0.90 (the point estimate; its CI is reported; the design's "plans" are the episodes); and B2's count of steps with an action on a wrong target is strictly fewer than B1's.
- **E-3.** Design: "median extra agent time per episode over B1 at most 6 s (the agent's own perception, decision and question time — every action's charged cost except the executor's seconds; the total time difference is reported beside it; aligned at execution 2026-10-04: an episode is a plan branch of a state); in-loop questions at most one per episode on average; proactive clarifications counted separately, at most one per confusable pair per environment." Computed: in each scene, the median over episodes of B2's agent time minus B1's is at most 6.0 s; the mean over episodes of the in-loop questions is at most 1.0; and no proactive clarification id was asked in more than one state (at most 1).
- **E-4.** Design: "on bins with n >= 20, |predicted p - realised| <= 0.10." Computed: in each scene, over B2's calibration bins (above) with n >= 20, every bin's mean predicted p differs from its realised rate by at most 0.10. With no bin of n >= 20 the gate is not passed.
- **E-5.** Design: "the expected-value policy against the fixed-order policy: success not lower (CI of the difference includes zero or is positive) and median total time per episode lower (aligned at execution 2026-10-04: per episode, total time including the executor's seconds, B2 restricted to the k values of the fixed-order run)." Computed: in each scene, on the k values B2-fixed has, the upper end of the 95 % CI of the paired difference B2 - B2-fixed is at least 0, and B2's median total time per episode (the executor's seconds included) is strictly lower than B2-fixed's.

Everything else is reported: the success and identity metrics of every arm, abstentions, the extra total time, regret, drift, cold against warm, the ablations' paired differences against B2 on its matching k, the sweep, and the comparison with v1's numbers. A gate that fails is reported as such and not re-run (as v1).

## Sensitivity (design 9.5; as v1)

The ask cost 3, 10, 30 and 100 s at k = 1 (ask3, ask10 and ask100 runs; the 30 s point is B2 on the same k), and the proactive clarification on and off (B2-noproactive against B2 on the same k). The priors' expected first actions are the v1 pre-declaration's (the question outranks the marked check on a contested target only below 3.5 s, ObserveView only below 6.9 s, the marked check on candidates not all visible only below 14 s). v1 found that the learned table, not the priors, set the sequence (the question first for most doubts at every ask cost, results Section 4.5), driven in part by the collapsed views' entry that the code change (c) below removes; the sequences taken are reported, not assumed.

## Power (design 9.6; v1's estimate, kept)

The power estimate is v1's (`pilot/scripts/agent_power.py`, `outputs/pilot/agent_power.{md,json}`; the v1 pre-declaration's section "Power" and its three declared observations on the estimate), with the same inputs, and it is not recomputed: the states, pairs, parents and the expected effects are the same, and the k = 3 rule held. What v1 then measured: δ = 0.000 in both scenes, and B2 - B0 of +0.301 [0.224, 0.405] in scene 2 and +0.239 [0.168, 0.304] in scene 1 (n 432 and 1008 pairs), above the expected effects 0.178 and 0.139. k stays 3. The caveats of the v1 estimate stand (the scaling beyond k = 3 is optimistic; the k = 3 decision assumed the agent leaves 0.10 of the targets wrong, measured in v1 as 0.031 and 0.009; E-1's power at the expected effect is about 0.61 to 0.70).

## What changed in the code since the v1 runs

Module versions (`module_version` over `PINNED` of `scripts/run_agent.py`): 2c806d6c08e6 (the 26 v1 runs) -> 5638c92f539e (the fix wave after the runs; the v1 workspace's snapshot `final-fixwave`) -> 37a2cc7b249f (this re-run; the fix wave plus the parked fix, snapshot `fix-acted` of the v1.1 workspace). Changed files: `agent/loop.py`, `agent/routines.py`, `agent/oracle_user.py`, `agent/knowledge.py` (behaviour), `agent/belief.py` and `agent/decide.py` (comments only). Every other pinned module has its v1 hash. The items, numbered as in the fix-wave report, with the measured effect of the defect in the v1 runs (results Section 7, item 20, B2 unless named):

| item | change (the design's rule) | defect in the v1 run version |
|---|---|---|
| 1 | `grasp_attempts` counts only a retry that runs | a failure that got no retry counted one (a recorded field; the v1 results' retry counts were corrected in the document) |
| 2 | the task giver judges the drawn marks only; a "which" question whose right body carries no drawn mark is answered "none", and the agent's "none" refutes the drawn candidates only (design Section 8 as amended) | the oracle judged undrawn marks and answered "cannot tell" when the right body's mark was not drawn: 18 of 158 "which" answers in scene 2 and 3 of 684 in scene 1; 11 of those 18 scene-2 steps then acted on a wrong target through ActRaised, 11 of B2's 13 wrong-target steps there |
| 3 | a search view for an absent target books its cost and `ObserveView.available` only: no resolution action, no `ObserveView.resolves` update (design 4.2 and 5 as amended) | searches were booked as `ObserveView.resolves` failures: 24 of that entry's 36 updates in scene 2 and 65 of 73 in scene 1; the S-tier entry fell to 0.200 and 0.104, which turned the views' scores negative and sent the policy to the question first (part of the scene-1 E-3 failure), and these updates sat in failing E-4 bins (all 39 of scene 1's 0.1-0.2 bin; 68 of the 247 updates of its five failing bins; 5 of 45 in scene 2) |
| 4 | the view plan is re-made around the fallback centre when the target has no live candidate; a search skips views already taken (design 4.2 as amended) | after a refutation the search re-took the stale candidate-aware view aimed at the refuted leader: 75 of B2's 77 search views in scene 1 (31 of the 65 available ones voted again for the refuted candidate), 8 of 26 in scene 2 |
| 5 | a marked check in which no camera could ask is unavailable: no cost, no resolution action, no update, not offered again on the same images (design 3.4 as amended) | charged 1.2 s, spent a resolution action and booked a `VerifyMarked.resolves` failure: 3 of B2's 23 marked checks in scene 2 (0 of 59 in scene 1); 3 of 4 in ask3 and 3 of 7 in ask10 (scene 2) |
| 6 | after the blocked neighbours' check the target's status is read again; a target no longer confirmed is not acted on, the policy decides again (design 4.6 as amended) | the blocked path re-ran the act on the stale status: 4 of 358 blocked single-act steps in scene 1 acted on a target that had turned contested; one booked a `VerifyMarked.right` update at 0.8 on the stale status |
| 7 | a conflicting rebind keeps the earlier shape bin and records the conflict (design Section 7 as amended) | a later answer with another bin replaced the earlier one silently; no such flip occurred in the 26 runs |
| 8 | comments, docstrings and the design's notes (no behaviour) | - |
| parked | after the action loop the step's `acted` is `bool(self.call_records)` (the attempts that ran) and, when an attempt ran but the last act was re-decided, `rec_call` is the last executed attempt's record, so `call_success`, `failure_stage` and `call` describe it (v1.1 workspace, snapshot `fix-acted`; test `test_a_step_with_an_executed_attempt_and_a_later_re_decided_act_is_recorded_as_acted`) | a step whose last act was re-decided after an earlier executed attempt would have recorded `acted` False and no call; reachable only through the re-decide path of item 6, which the v1 run version did not have |

Not changed and still as in v1: the one-candidate yes/no form of the marked check lets the agent camera's "yes" cast a vote although that camera's yes/no has weight 0 in verdicts (design Section 2 note; 4 of B2's confirmations by a one-candidate marked check in v1: 3 of 3 in scene 2, 1 of 3 in scene 1); the blocked path's neighbour VerifyMarked is charged even when it asks nothing; the view plan is not re-made when a refutation leaves live candidates or a search finds a candidate; the regret metric counts search views by routine name; r0 and the hypothesis rollouts use different seeds; store writes are not atomic; the executor's noise stream is shared across branches (inherited). These are the v1 final review's "out of scope, parked" items and stay disclosed.

## Pinned module hashes

The hashes below are the sha1 (first 12 characters) of each module in `PINNED` of `scripts/run_agent.py` and of the driver itself, taken from the files at freezing; module version 37a2cc7b249f. The two smoke runs' `meta.json` (`outputs/pilot/agent11_smoke_scene2` and `agent11_smoke_scene1`, run 2026-10-06 18:57 to 19:01) record these 29 hashes exactly, module version 37a2cc7b249f, and the files hashed again at freezing give the same values. The full runs are made with this code; each run's own `meta.json` records its hashes, and the results document reports any difference.

```json
{
 "observe.py": "809bf55ba1da",
 "observe_measure.py": "e51179c505e8",
 "grounding.py": "804d19616980",
 "grounding_measure.py": "d836b2fb2129",
 "perception.py": "b77915e1cda1",
 "scene.py": "6e492598cddd",
 "kinematics.py": "8865929d4c5d",
 "collision.py": "66d230949ea3",
 "planner.py": "ea5606f71faa",
 "harness.py": "71dff634529f",
 "primitive.py": "29994756dbc0",
 "release.py": "9e79c4eb77d2",
 "amodal.py": "27b90ec19619",
 "scenecfg.py": "7c1ab69a3aef",
 "layouts.py": "f73a7055a7d3",
 "geometry2d.py": "ae05809bd648",
 "agent/belief.py": "2ba5abd5d670",
 "agent/capability.py": "8a15027f5ff7",
 "agent/priors_v1.json": "c2641e944a85",
 "agent/knowledge.py": "40953a24b537",
 "agent/persist.py": "f49880e782dc",
 "agent/marked.py": "63030a757b63",
 "agent/priors.py": "afbf3208b1d4",
 "agent/verify.py": "8b5e32e75a11",
 "agent/oracle_user.py": "be62f3e380b5",
 "agent/routines.py": "2bc27d28348a",
 "agent/decide.py": "bf564a4bd153",
 "agent/loop.py": "2c9b560e0beb",
 "scripts/run_agent.py": "6e192d030d0a"
}
```

Against v1's freezing (its pre-declaration), the changed entries are `agent/belief.py` (dae6caf172ee), `agent/knowledge.py` (c1e3cb833614), `agent/oracle_user.py` (35fc5ebda24f), `agent/routines.py` (d4af5f114f02), `agent/decide.py` (c8279b1c6c56) and `agent/loop.py` (0a4de135d3dd at the runs, 5c8d1aa6586e after the fix wave); the other 23 are v1's.

The analysis code is not in `PINNED`. Its sha1 (first 12 characters of the file bytes), taken at freezing, together with that of the Molmo language-prior cache:

```
pilot/cap_pilot/agent_stats.py            68057353a798  the statistics and the gates (as at v1's freezing)
pilot/scripts/analyze_agent.py            70cba4d20eed  the report (v1 froze 0c7990273fd3; the docstring changed in the fix wave, disclosed in the v1 results; the code is the same)
pilot/cap_pilot/perception_stats.py       b5334ac20b6c  the cluster bootstrap that agent_stats.py imports (as at v1's freezing)
pilot/scripts/agent_power.py              96d0bfaf05b2  the power estimate (as at v1's freezing; not re-run)
outputs/pilot/agent_language_priors.json  c688f2611be1  the Molmo language-prior cache (as at v1's freezing; reused, not re-asked)
```

The analysis code is the same code that produced v1's report, so v1.1's numbers are computed as v1's were and the two are comparable table for table.

## The wrist yes/no weight

The yes/no check from the wrist camera on the object in view before the act (evidence kind `vlm_yesno_wrist`) enters verdicts at weight **0.0** in every v1.1 run (`--yesno-weight 0.0`, also in the smoke runs), as in v1's full runs. In v1 the weight was decided before the runs from the smoke's 11 right cases (ruling R-68, a declared deviation from the rule's text). Here it is decided from the v1 full runs, which measured the two rates the v1 rule names on 1740 right cases and 10 wrong ones (results Section 7, item 2, B2, final verdicts): false-"no" rate 59 of 297 (0.199) in scene 2 and 383 of 1443 (0.265) in scene 1, both above the rule's 0.15 bound; detection 0 of 4 and 3 of 6. Under the v1 rule's own false-"no" clause the weight is 0 in both scenes. The smoke's counts are reported below and do not decide anything: over the final verdicts of the 17 steps of the two smoke runs (8 in scene 2, 9 in scene 1), right 13, false "no" 4 (4 of 13 = 0.31), wrong 0, detected 0 (the target was on its own body before acting in all 17 steps, so no wrong case occurred). The weight of every full run is 0.0.

At weight 0.0 a wrist "no" does not make a placed outcome ambiguous and a wrist "yes" does not count as identity evidence; the question is still asked (0.3 s charged) and its answer logged in every step with reliability 0 (the arms other than B0 and B1, when the leader is visible in the wrist frame). As in v1, the verdicts are re-scored offline at weight 0.5 from the logged answers with the pilot's own `verify.verdict_from` and the loop's raised-threshold rule, and both readings of plan success ((a) an ambiguous step fails its plan; (b) the driver's truth rule) are reported beside the main numbers, so that the dependence of the headline on the weight is stated where the headline is made (the v1 results' Section 7, item 2, is the model).

## Expected changes against v1 (declared before the runs; reported, not gated)

The gates are absolute and v1.1 is judged on them alone; v1's numbers are a comparison. What the code changes are expected to move, with the v1 values they would move from (B2, k = 3, unless named):

- **Wrong-target acts in scene 2 (E-2's count).** 11 of B2's 13 wrong-target steps followed a "cannot tell" that item 2 removes; the count is expected to fall well below 13, and the share right before acting (0.969 [0.919, 0.995], 420 episodes with an act) to rise. In scene 1 (9 wrong-target steps, 0.991) little change is expected. E-2 is expected to pass again in both scenes.
- **The views' table entry and the first action on a doubt (E-3, E-4).** Without the search bookings of item 3 the S-tier `ObserveView.resolves` entry should stay near its prior (0.86) instead of collapsing to 0.200 / 0.104, so views and marked checks keep positive scores and the question is no longer the first action for most doubts. Scene 1's median extra agent time over B1 (30.6 s in v1, from 638 of 1008 episodes asking a 30 s question) is expected to fall; whether it falls to the 6 s of E-3 is open, because the question's own entries (`GroundHome.right` at 0.30 for a doubt and `AskUser.right` at 1.0) still never update, so the question keeps a positive score and is taken once the two resolution actions are spent or fail. E-3's question and proactive clauses are expected to pass again. E-4's bins change with the entry (in v1 the search bookings were all 39 updates of scene 1's 0.1-0.2 bin); whether E-4 passes is open, because `Act.success` alone would have failed it in scene 1 (its 0.5-0.6 bin: predicted 0.534, realised 0.382, n 55).
- **Searches after a refutation (item 4).** Fewer searches that vote again for the refuted candidate (31 of 65 available searches in scene 1); more targets found after a refutation, and so fewer steps ending absent, abstained or infeasible on a target that is on the table. v1's 28 scene-1 refutations of a correct leader (closed on nothing with the leader on the target's own body, bias 1) are not addressed by any change: the closed-on-nothing rule stands and those steps' outcomes are expected to repeat.
- **Marked checks (item 5)** change little: 3 of 23 checks in scene 2 are no longer charged; the ask3 and ask10 sweep points lose their 3 charged empty checks.
- **The blocked path (item 6)**: 4 of 358 blocked single-act steps in scene 1 decide again instead of acting on the stale status; a handful of steps at most.
- **Success per plan.** v1: scene 2 B0 0.532, B1 0.743, B2 0.833 (432 episodes); scene 1 0.434, 0.503, 0.673 (1008). B0 and B1 run no code path any change touched (their one-shot path has no oracle, no search, no marked check, no re-decide, and no retry, so even the `grasp_attempts` counter was never reached), so their numbers and records are expected to repeat exactly, apart from latencies and timestamps; B2's are expected to move with the items above, in both directions (fewer wrong-target placements; a different sequence of resolution actions whose own reliability is what v1.1 measures). No direction is declared for B2 - B0 or B2 - B1 beyond what the gates require.
- **E-5** has the same mechanics as in v1 (its time clause failed there by 0.025 s and 1.25 s of median total time); no direction is declared.
- **δ** is expected to be 0.000 again (the pipeline reproduced itself in v1 under one Molmo client, greedy decoding, the cached prior and seeded executors).

## Observations declared before the runs

- **The v1 observations still hold** and are not repeated in full: the near tie in the priors for an unverified one-candidate target (marked check 0.1000 per second against a view 0.1010; v1 saw no such doubt begin with a view); the raised verification threshold is never met by a v1 path (an ActRaised placement ends ambiguous unless the task giver confirms; the table learns nothing from it); the k = 1 runs see a third of the states and each learns from an empty store, so a comparison with B2 on the same states also carries B2's larger experience; the yes/no detection count labels each step by its last attempt and sees final verdicts only; the agent's time leaves out GroundHome's 2.0 s and the proactive clarification (counted separately, its direct cost reported as count x ask cost); the power table's scaling is optimistic beyond k = 3; E-1 has limited power at the expected effect.
- **The comparison with v1 is between two module versions on the same states and seeds**, with the same servers; the pairing by (layout, k, plan) is possible and will be reported for B2 (v1.1 minus v1) as a description, not a gate. The executor's seeds and the perturbations are the same, so a difference is the agent's behaviour, not the layouts'.
- **The servers are the same processes v1 used** (SAM3 since 2026-09-30 15:05, Molmo since 2026-09-30 20:56). A restart of either during the chain is recorded in the ledger; a Molmo restart may change answers and would be reported against δ.
- **GPU 1 is shared** with other users' jobs during the chain, as it was during v1 (wall-clock times are reported but are not the agent's cost; the agent's charged costs are fixed per action).
- **One environment per scene** (as v1): the proactive clarification is asked once per run; scene 2 has 24 parents and wide CIs.
- **Smoke runs.** Two states per scene, B2, `--limit 2`, weight 0.0 (v1's smoke used the default 0.5). Both finished (exit 0, no invalid state) on the shared GPU 1: scene 2 in 100.4 s (53.6 and 46.8 s per state; the first state asked its 3 proactive clarifications), scene 1 in 106.9 s (51.9 and 54.9 s; 1 proactive clarification), against the design's "about one minute per state". Every `steps.jsonl`, `plans.jsonl` and `meta.json` record passes `guard_record`; the output files are the seven of v1 plus `images/` (7 and 19 images) and `store/` (`capability.json`, `corrector.json`, `knowledge_<scene>.json`, `cases.jsonl`, `meta.json`); the knowledge files hold 6 bindings and 3 distinctness facts (scene 2) and 3 and 1 (scene 1), as v1's smoke did. The target was on its own body before acting in all 17 steps; plan success in truth 1 of 6 plans (scene 2) and 2 of 6 (scene 1) (v1's smoke: 1 of 12). One scene-1 step (`standard-2026-044B-2-prep_o2-0`) ended infeasible; v1's smoke also had one infeasible scene-1 step, after a closed-on-nothing refutation of a correct leader (bias 1), which no change addresses. The smoke runs are not part of the evaluation.
- **Nothing in this document changes after the first full run starts.** The code under `pilot/` does not change while the chain runs; every run's `meta.json` records the hashes, and a run whose hashes differ from the table above is reported and not used in the comparison without saying so.

## Procedure

1. Smoke (done before freezing): `pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent11_smoke_scene2 --arm B2 --limit 2 --yesno-weight 0.0`, and the same for scene 1 with `../outputs/pilot/transfer_v2`; checks: every `steps.jsonl` and `plans.jsonl` row and `meta.json` pass `guard_record`; the `code` hashes of both `meta.json` equal the table above; the output files are the seven of v1 plus `images/` and `store/`.
2. Freeze this document (the line at its end), snapshot `prefreeze` in the v1.1 workspace.
3. Chain: `bash .superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh` in a tmux session `cap-agent11`, log `outputs/pilot/agent11_chain.log`; 26 runs, scene 2 then scene 1, about 37 h by v1's wall times (11.3 h scene 2, 26.2 h scene 1), longer under GPU sharing. Progress is recorded in the ledger; an interim look at scene 2 is allowed (reading only; nothing in `outputs/` is written by it) and changes nothing here.
4. Analysis: `outputs/pilot/agent11_runs.json` (v1's `agent_runs.json` with the prefix `agent11_`), then `pilot/run.sh python scripts/analyze_agent.py --runs ../outputs/pilot/agent11_runs.json --out ../outputs/pilot/agent11_report`.
5. Results: `docs/capability-agent-v11-results.md` in the v1 results' section structure (what was run; gates; success and identity; what the agent did; calibration and learning; ablations; limits; provenance), plus the comparison with v1 and the offline 0.5 re-scoring; one status sentence in `docs/capability-transfer-pilot.md` line 3; snapshot `results`.

Frozen 2026-10-06 19:02 (after the smoke runs, before the first full run); no edits after this line.
