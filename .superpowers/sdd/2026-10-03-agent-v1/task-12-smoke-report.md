# Task 12 Step 1: smoke runs of the agent driver (arm B2, two states per scene)

Written 2026-10-04, after the runs of 19:40 to 19:45 CDT. Scope: Step 1 of Task 12 only. No source file was edited and nothing in `docs/` was touched. Step 2 (the weight decision, the placeholders, the freeze) was not run: the yes/no counts in section 9 come from the brief's counting logic in a read-only script of mine (scratchpad `smoke_check.py`), and the rule is not applied here. No traceback occurred in either run.

## 0. The seven checks at a glance

| # | check | verdict | evidence in one line |
|---|---|---|---|
| 1 | both runs finished; per-state time under 120 s | PASS | exit codes 0 (scene 2) and 0 (scene 1); per-state seconds 57.9, 51.5 (scene 2) and 42.6, 45.8 (scene 1); both logs end with `done ... invalid states 0` |
| 2 | every `steps.jsonl` row passes `guard_record` | PASS | the brief's one-liner printed `guarded` for both scenes (8 and 7 rows); plans.jsonl, meta.json, order.json and store/* pass as well |
| 3 | `images/` holds the proactive clarification's marked images | PASS | scene 2: 3 `*_clarify_*` files (butter~cream-cheese-box, ketchup~tomato-sauce, milk~orange-juice); scene 1: 1 (ketchup~tomato-sauce) |
| 4 | `store/knowledge_<scene>.json` holds bindings and distinctness facts | PASS | scene 2: 6 bindings, 3 `different` facts, 3 clarified pairs; scene 1: 3 bindings, 1 `different` fact, 1 clarified pair (files printed in section 4) |
| 5 | outputs exist; `meta.json` fields; row counts | PASS | all seven files exist in both runs; `store_status` fresh/fresh/fresh, `table_read_only` false; calls.eval.jsonl 10 and 8 rows with all CallRecord fields; no CallRecord content in an agent-visible file (six name collisions explained in section 5) |
| 6 | quick read of the agent records | PASS (nothing crashed; observations in sections 6 and 10) | 15 steps; leader on the target before the act in 15 of 15; 4 retry entries, 2 blocked entries, 4 unperceived entries, 5 skipped entries (all `geometry.corr_info.skipped` = "mixed views"; no skipped question or verification); agent success equals truth success on all 12 plan branches (1 of 12) |
| 7 | `analyze_agent.py` runs end to end | PASS | exit 0, empty stderr, wrote `smoke_report.{json,md}`; all five gates False with per-scene None (no B0/B1 present), as expected |
| extra | fast suite (the brief's first Step 1 command) | PASS | `330 passed, 52 skipped, 5 warnings in 45.12s` |

## 1. What was run

Preconditions (read-only status calls): `pilot/serve_sam3.sh status` printed `up on 8114`, `pilot/serve_molmo.sh status` printed `up on 8122`; no `run_agent.py` process was running; neither `outputs/pilot/agent_smoke_scene1` nor `agent_smoke_scene2` existed, so nothing was deleted. `outputs/pilot/agent_language_priors.json` did not exist either (see section 10).

Commands, one after the other (scene 2 first), run from the repository root, stdout and stderr tee'd into the logs named below. `tee` hides the driver's status, so I stored `${PIPESTATUS[0]}`.

```
pilot/run.sh python scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/agent_smoke_scene2 --arm B2 --limit 2 2>&1 | tee .superpowers/sdd/2026-10-03-agent-v1/smoke_scene2.log
pilot/run.sh python scripts/run_agent.py --scene scene1 --layouts-from ../outputs/pilot/transfer_v2 --out ../outputs/pilot/agent_smoke_scene1 --arm B2 --limit 2 2>&1 | tee .superpowers/sdd/2026-10-03-agent-v1/smoke_scene1.log
```

Both drivers used the defaults the brief does not override: `--perturbations 3` (so `--limit 2` takes the first two of the shuffled (layout, k) jobs, order seed 0), `--ask-cost 30.0`, `--yesno-weight 0.5`, `--contact-close 60`, plans direct, prep_o1, prep_o2. GPU 1 was shared while I ran: before the first run `nvidia-smi` showed 19.3 GB in use and 99 % utilisation on GPU 1 (the SAM3 server, another user's policy server and other jobs), so the times below were measured under that load.

## 2. Check 1: the runs finished, per-state time

| run | driver exit code | process start | process end | wall clock |
|---|---|---|---|---|
| scene 2 | 0 | 2026-10-04 19:40:37 | 2026-10-04 19:42:42 | 125 s (setup before the first state about 14 s) |
| scene 1 | 0 | 2026-10-04 19:42:58 | 2026-10-04 19:44:40 | 102 s (setup about 12 s) |

Progress lines and the last line of each log, verbatim (`grep "this state\|^done"` of the tee'd logs; each log has 34 lines in total and `grep -ci traceback` gives 0 for both):

scene 2:
```
[   57.9s total,  57.9s this state; 1/2] scene2-butter_1-2028-019B k=2 arm=B2 proactive=3 calls={'segment': 6, 'point': 6, 'segment_point': 0}
[  109.4s total,  51.5s this state; 2/2] scene2-orange_juice_1-2028-008B k=1 arm=B2 proactive=0 calls={'segment': 6, 'point': 6, 'segment_point': 0}
done /data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent_smoke_scene2 invalid states 0
```

scene 1:
```
[   42.6s total,  42.6s this state; 1/2] standard-2026-044B k=2 arm=B2 proactive=1 calls={'segment': 2, 'point': 2, 'segment_point': 0}
[   88.3s total,  45.8s this state; 2/2] standard-2026-005A k=1 arm=B2 proactive=0 calls={'segment': 1, 'point': 1, 'segment_point': 0}
done /data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent_smoke_scene1 invalid states 0
```

Per-state seconds: scene 2 57.9 and 51.5 (mean 54.7); scene 1 42.6 and 45.8 (mean 44.2). The largest is 57.9 s against the brief's limit of 120 s. Other lines in the logs are the same start-up warnings earlier pilot logs carry (robosuite private macro file, two pyroki DeprecationWarnings, LIBERO datasets path, `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD`, a Gimbal lock UserWarning at scene construction); there is no `[warn]` line about a read-only table.

## 3. Check 2: `guard_record` over steps.jsonl

The brief's command, run once per scene (output `guarded`, exit 0 each time):

```
pilot/run.sh python -c "import json; from cap_pilot.agent.persist import guard_record; [guard_record(json.loads(l), 'row') for l in open('../outputs/pilot/agent_smoke_scene2/steps.jsonl')]; print('guarded')"
-> guarded
(same with agent_smoke_scene1)
-> guarded
```

Rows guarded: 8 (scene 2) and 7 (scene 1). Beyond the brief, a second call also passed `guard_record` on plans.jsonl (6 and 6 rows), store/cases.jsonl (5 and 6 rows), meta.json, order.json, store/meta.json, store/capability.json, store/corrector.json and store/knowledge_<scene>.json.

## 4. Checks 3 and 4: marked images and the knowledge files

### images/ (file names)

scene 2 (7 files; the three `*_clarify_*` files are the proactive clarification, state 0):
```
prep_o1_scene2-butter_1-2028-019B-2+r_tomato_sauce_1_agentview_ask.png
prep_o1_scene2-butter_1-2028-019B-2+r_tomato_sauce_1_agentview_verify.png
prep_o1_scene2-butter_1-2028-019B-2+r_tomato_sauce_1_robot0_eye_in_hand_verify.png
prep_o1_scene2-orange_juice_1-2028-008B-1_tomato_sauce_1_robot0_eye_in_hand_ask.png
scene2-butter_1-2028-019B-2_clarify_butter_cream-cheese-box.png
scene2-butter_1-2028-019B-2_clarify_ketchup_tomato-sauce.png
scene2-butter_1-2028-019B-2_clarify_milk_orange-juice.png
```

scene 1 (19 files; the single `*_clarify_*` file is the proactive clarification, state 0):
```
direct_standard-2026-005A-1_alphabet_soup_1_agentview_verify.png
direct_standard-2026-005A-1_alphabet_soup_1_robot0_eye_in_hand_verify.png
direct_standard-2026-005A-1_tomato_sauce_1_agentview_verify.png
direct_standard-2026-005A-1_tomato_sauce_1_robot0_eye_in_hand_verify.png
prep_o1_standard-2026-005A-1_alphabet_soup_1_agentview_ask.png
prep_o1_standard-2026-005A-1_alphabet_soup_1_agentview_verify.png
prep_o1_standard-2026-005A-1_alphabet_soup_1_robot0_eye_in_hand_verify.png
prep_o1_standard-2026-044B-2+r_alphabet_soup_1_agentview_ask.png
prep_o1_standard-2026-044B-2+r_alphabet_soup_1_agentview_verify.png
prep_o1_standard-2026-044B-2+r_alphabet_soup_1_robot0_eye_in_hand_verify.png
prep_o2_standard-2026-005A-1_alphabet_soup_1_agentview_verify.png
prep_o2_standard-2026-005A-1_alphabet_soup_1_robot0_eye_in_hand_verify.png
prep_o2_standard-2026-005A-1_tomato_sauce_1_agentview_ask.png
prep_o2_standard-2026-005A-1_tomato_sauce_1_agentview_verify.png
prep_o2_standard-2026-005A-1_tomato_sauce_1_robot0_eye_in_hand_verify.png
prep_o2_standard-2026-044B-2_tomato_sauce_1_agentview_ask.png
prep_o2_standard-2026-044B-2_tomato_sauce_1_agentview_verify.png
prep_o2_standard-2026-044B-2_tomato_sauce_1_robot0_eye_in_hand_verify.png
standard-2026-044B-2_clarify_ketchup_tomato-sauce.png
```

The other files are the in-loop `_ask` and `_verify` images, prefixed by the plan branch that took them (R-51). I opened the four clarification images: each shows letters on the candidate masks (scene 2 ketchup~tomato sauce: A on the ketchup bottle, B on the tomato sauce can; milk~orange juice: A on the milk carton, B on the tomato sauce can, C on the ketchup bottle, D on the orange juice carton; butter~cream cheese box: A on the small blue box, B on the butter; scene 1 ketchup~tomato sauce: A on the tomato sauce can, B on the ketchup bottle, C on the alphabet soup can), and the letters match the answers stored in the knowledge files below. State 1 of each scene asked no clarification (`proactive=0` in its progress line): the pairs were already in `clarified`.

### store/knowledge_scene2.json (verbatim)

```json
{
 "environment_id": "scene2",
 "bindings": {
  "butter": {
   "shape_bin": "flat",
   "excludes": [
    "cream cheese box"
   ],
   "question_record": {
    "answers": {
     "butter": "B",
     "cream cheese box": "A"
    },
    "tag": "scene2-butter_1-2028-019B-2",
    "image": "images/scene2-butter_1-2028-019B-2_clarify_butter_cream-cheese-box.png"
   },
   "created": "2026-10-04 19:41:16"
  },
  "cream cheese box": {
   "shape_bin": "flat",
   "excludes": [
    "butter"
   ],
   "question_record": {
    "answers": {
     "butter": "B",
     "cream cheese box": "A"
    },
    "tag": "scene2-butter_1-2028-019B-2",
    "image": "images/scene2-butter_1-2028-019B-2_clarify_butter_cream-cheese-box.png"
   },
   "created": "2026-10-04 19:41:16"
  },
  "ketchup": {
   "shape_bin": "tall",
   "excludes": [
    "tomato sauce"
   ],
   "question_record": {
    "answers": {
     "ketchup": "A",
     "tomato sauce": "B"
    },
    "tag": "scene2-butter_1-2028-019B-2",
    "image": "images/scene2-butter_1-2028-019B-2_clarify_ketchup_tomato-sauce.png"
   },
   "created": "2026-10-04 19:41:16"
  },
  "tomato sauce": {
   "shape_bin": "medium",
   "excludes": [
    "ketchup"
   ],
   "question_record": {
    "kind": "which",
    "answer": "A",
    "tag": "scene2-orange_juice_1-2028-008B-1",
    "image": "images/prep_o1_scene2-orange_juice_1-2028-008B-1_tomato_sauce_1_robot0_eye_in_hand_ask.png"
   },
   "created": "2026-10-04 19:41:16"
  },
  "milk": {
   "shape_bin": "tall",
   "excludes": [
    "orange juice"
   ],
   "question_record": {
    "answers": {
     "milk": "A",
     "orange juice": "D"
    },
    "tag": "scene2-butter_1-2028-019B-2",
    "image": "images/scene2-butter_1-2028-019B-2_clarify_milk_orange-juice.png"
   },
   "created": "2026-10-04 19:41:17"
  },
  "orange juice": {
   "shape_bin": "tall",
   "excludes": [
    "milk"
   ],
   "question_record": {
    "answers": {
     "milk": "A",
     "orange juice": "D"
    },
    "tag": "scene2-butter_1-2028-019B-2",
    "image": "images/scene2-butter_1-2028-019B-2_clarify_milk_orange-juice.png"
   },
   "created": "2026-10-04 19:41:17"
  }
 },
 "facts": {
  "butter|cream cheese box": "different",
  "ketchup|tomato sauce": "different",
  "milk|orange juice": "different"
 },
 "extents": {
  "tall": [
   0.14795067626970915,
   0.14982590997195144,
   0.14239636144211706
  ]
 },
 "clarified": [
  "butter|cream cheese box",
  "ketchup|tomato sauce",
  "milk|orange juice"
 ],
 "version": "2c806d6c08e6"
}
```

### store/knowledge_scene1.json (verbatim)

```json
{
 "environment_id": "scene1",
 "bindings": {
  "ketchup": {
   "shape_bin": "tall",
   "excludes": [
    "tomato sauce"
   ],
   "question_record": {
    "answers": {
     "ketchup": "B",
     "tomato sauce": "A"
    },
    "tag": "standard-2026-044B-2",
    "image": "images/standard-2026-044B-2_clarify_ketchup_tomato-sauce.png"
   },
   "created": "2026-10-04 19:43:27"
  },
  "tomato sauce": {
   "shape_bin": "medium",
   "excludes": [
    "ketchup"
   ],
   "question_record": {
    "kind": "which",
    "answer": "A",
    "tag": "standard-2026-005A-1",
    "image": "images/prep_o2_standard-2026-005A-1_tomato_sauce_1_agentview_ask.png"
   },
   "created": "2026-10-04 19:43:27"
  },
  "alphabet soup": {
   "shape_bin": "medium",
   "excludes": [],
   "question_record": {
    "kind": "which",
    "answer": "B",
    "tag": "standard-2026-005A-1",
    "image": "images/prep_o1_standard-2026-005A-1_alphabet_soup_1_agentview_ask.png"
   },
   "created": "2026-10-04 19:43:39"
  }
 },
 "facts": {
  "ketchup|tomato sauce": "different"
 },
 "extents": {
  "medium": [
   0.06819981740507328
  ]
 },
 "clarified": [
  "ketchup|tomato sauce"
 ],
 "version": "2c806d6c08e6"
}
```

The `tomato sauce` binding (both scenes) and the `alphabet soup` binding (scene 1) carry the question record of an in-loop `which` question, which replaced the proactive record (the latest record is kept, knowledge.py). The `extents` entries are the largest sides of objects confirmed by a placed outcome (scene 2: three `tall` records; scene 1: one `medium` record).

## 5. Check 5: outputs, meta.json, CallRecord fields

### Row counts

| file | scene 2 | scene 1 |
|---|---|---|
| meta.json (keys) | 23 | 23 |
| order.json (entries) | 2 | 2 |
| steps.jsonl (rows) | 8 | 7 |
| steps.eval.jsonl (rows) | 8 | 7 |
| plans.jsonl (rows) | 6 | 6 |
| plans.eval.jsonl (rows) | 6 | 6 |
| calls.eval.jsonl (rows) | 10 | 8 |
| store/cases.jsonl (rows) | 5 | 6 |
| images/ (files) | 7 | 19 |
| store/ other files | capability.json, corrector.json, knowledge_scene2.json, meta.json | capability.json, corrector.json, knowledge_scene1.json, meta.json |

Consistency: steps.jsonl and steps.eval.jsonl have the same number of rows; plans rows = 2 states x 3 plans = 6 in both; calls.eval.jsonl rows equal the executed attempts counted in steps.eval.jsonl (10 and 8); `order.json` is `[{"state_index": 0, "layout_id": "scene2-butter_1-2028-019B", "k": 2}, {"state_index": 1, "layout_id": "scene2-orange_juice_1-2028-008B", "k": 1}]` (scene 2) and `[{"state_index": 0, "layout_id": "standard-2026-044B", "k": 2}, {"state_index": 1, "layout_id": "standard-2026-005A", "k": 1}]` (scene 1); store/cases.jsonl holds one row per step whose outcome was not success (scene 2: 5 of 8 steps, scene 1: 6 of 7). There were no invalid states in either run (`invalid states 0`).

### meta.json

Both runs: `store_status` = `{"table": "fresh", "knowledge": "fresh", "corrector": "fresh"}`, `table_read_only` = false, `corrector_reset` = false, `store_init` = null, `arm` = B2, `n_states` = 2, `perturbations` = 3, `order_seed` = 0, `ask_cost` = 30.0, `yesno_weight` = 0.5, `contact_close` = 60, `plans` = direct, prep_o1, prep_o2, `molmo_model` = allenai/Molmo2-8B, `version` (module version) = 2c806d6c08e6. Pairs: scene 2 [['butter', 'cream cheese box'], ['ketchup', 'tomato sauce'], ['milk', 'orange juice']]; scene 1 [['ketchup', 'tomato sauce']]. `started` field in meta.json: 2026-10-04 19:40:51 (scene 2), 2026-10-04 19:43:10 (scene 1).

`code` (sha1[:12]), identical in the two meta.json files and identical to the files as they are now (re-hashed after both runs; nothing changed since):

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
 "agent/belief.py": "dae6caf172ee",
 "agent/capability.py": "8a15027f5ff7",
 "agent/priors_v1.json": "c2641e944a85",
 "agent/knowledge.py": "c1e3cb833614",
 "agent/persist.py": "f49880e782dc",
 "agent/marked.py": "63030a757b63",
 "agent/priors.py": "afbf3208b1d4",
 "agent/verify.py": "8b5e32e75a11",
 "agent/oracle_user.py": "35fc5ebda24f",
 "agent/routines.py": "d4af5f114f02",
 "agent/decide.py": "c8279b1c6c56",
 "agent/loop.py": "0a4de135d3dd",
 "scripts/run_agent.py": "6e192d030d0a"
}
```

For Step 2's pinning (informational, the controller computes its own at that time): `cap_pilot/agent_stats.py` sha1[:12] = 68057353a798 (file modified 2026-10-04 19:00), `scripts/analyze_agent.py` sha1[:12] = 0c7990273fd3 (file modified 2026-10-04 02:14).

### calls.eval.jsonl and CallRecord fields in agent-visible files

`calls.eval.jsonl` rows are `CallRecord.d()` (all 25 fields: call_id, obj, dest, success, failure_stage, stages, candidate_idx, pre_poses, post_poses, pre_q, post_q, control_steps, sim_seconds, path_length_rad, plan_wall, n_ik, n_checks, side_effects, toppled, off_table, rollout, native_success, version, plan_poses, contact) plus the state's base fields (layout_id, parent_id, k, scene, state_index, target_name), the layout's labels (band, clearance), `plan`, `call_index` and `attempt`. A grasp retry has its own row (`...-a2`, attempt 1) and a blocked-path re-plan has the `-r` id. Eight of the ten scene 2 rows and five of the eight scene 1 rows carry a contact log (with `truth_body` and `truth_xy_at_close`, which stay in this eval file).

A recursive key scan of meta.json, order.json, steps.jsonl, plans.jsonl and every file in store/ found none of obj, stages, candidate_idx, pre_poses, post_poses, pre_q, post_q, control_steps, sim_seconds, path_length_rad, plan_wall, n_checks, side_effects, toppled, off_table, rollout, native_success, plan_poses, contact. None of the eval-only top-level keys (home_leader_landing, target_right_before_act, acted_on_wrong, attempts, candidate_landings, resolution_landings, free_true_views, oracle_log, call_success, band, clearance, leader_landing, raw_success, side_effect_violation, success_rule) occurs in an agent-visible file either. Six CallRecord field names do occur as keys in agent-visible files, each with another meaning or by design:

- `call_id` and `dest`: the step's own identity and destination (steps.jsonl, cases.jsonl).
- `version`: the module version (meta.json, store/*).
- `success`: inside the capability-table update records (`updates[]`).
- `n_ik`: inside the ObserveView result (the IK count of the view check, not the executor's).
- `failure_stage`: inside `verdict.evidence[].payload` of the physical evidence, whose payload is `{placed, closed_on_nothing, held_after_lift, failure_stage}`. This is the only one that carries executor output into an agent-visible file; it is the declared outcome sensing (loop.py docstring: the executor's stage checks stand in for the robot's own outcome sensing), so I read it as by design. Please confirm that this is what the brief's "no agent-visible file has CallRecord fields" allows.

## 6. Check 6: a quick read of the agent records

Columns: `st` is the state index, `ci` the call index in the plan; each action is `routine (detail) cost_s` with the cost the loop charged (an Act's cost is the executor's seconds plus its pre-checks; `pre:` lists the checks recorded inside the Act). The truth columns come from plans.eval.jsonl. The yes/no tables of the Step 2 inputs are in section 9.


#### scene2: steps.jsonl rows in file order (8 rows)

| st | plan | ci | arm | target | status_home -> final | cands | actions in order (cost_s as charged) | outcome_agent | time_s | verdict (reason) |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | direct | 0 | B2 | butter_1 -> G | confirmed -> confirmed | 2 | Act (pre:YesNoCheck(0.3)) 0.3s | failure | 0.3 | failure (not placed: grasp_plan) |
| 0 | prep_o1 | 0 | B2 | tomato_sauce_1 -> P | confirmed -> confirmed | 3 | Act (retry:re-perceived, pre:YesNoCheck(0.3)) 13.9s -> ObserveView (A-S, resolves=False) 3.5s -> VerifyMarked (resolves=False) 1.2s -> AskUser (which, ans=A, resolves=True) 30.0s -> Act (pre:YesNoCheck(0.3)) 11.6s | failure | 60.1 | failure (not placed: lift) |
| 0 | prep_o2 | 0 | B2 | ketchup_1 -> P | confirmed -> confirmed | 1 | Act 14.3s | success | 14.3 | success (placed) |
| 0 | prep_o2 | 1 | B2 | butter_1 -> G | confirmed -> confirmed | 2 | Act (pre:YesNoCheck(0.3)) 0.3s | failure | 0.3 | failure (not placed: grasp_plan) |
| 1 | direct | 0 | B2 | orange_juice_1 -> G | confirmed -> confirmed | 1 | Act (retry:re-perceived, unperceived:tomato_sauce_1) 13.8s -> Act (unperceived:tomato_sauce_1) 10.8s | failure | 24.6 | failure (not placed: lift) |
| 1 | prep_o1 | 0 | B2 | tomato_sauce_1 -> P | absent -> confirmed | 3 | ObserveView (search, resolves=False) 3.5s -> ObserveView (S90, resolves=False) 3.5s -> AskUser (which, ans=A, resolves=True) 30.0s -> Act (pre:YesNoCheck(0.3)) 12.9s | failure | 49.8 | failure (not placed: transport_plan) |
| 1 | prep_o2 | 0 | B2 | ketchup_1 -> P | confirmed -> confirmed | 1 | Act (unperceived:tomato_sauce_1) 16.9s | success | 16.9 | success (placed) |
| 1 | prep_o2 | 1 | B2 | orange_juice_1 -> G | confirmed -> confirmed | 1 | Act (unperceived:tomato_sauce_1) 19.1s | success | 19.1 | success (placed) |

#### scene2: plan branches (plans.jsonl agent record; plans.eval.jsonl truth)

| st | layout / k / band | plan | outcomes_agent | success_agent | time_s | questions | truth success | raw_success | side_effect_violation | n_calls_attempted |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | scene2-butter_1-2028-019B / k=2 / blocked | direct | ['failure'] | False | 0.3 | 0 | False | False | False | 1 |
| 0 | scene2-butter_1-2028-019B / k=2 / blocked | prep_o1 | ['failure'] | False | 60.1 | 1 | False | False | False | 1 |
| 0 | scene2-butter_1-2028-019B / k=2 / blocked | prep_o2 | ['success', 'failure'] | False | 14.7 | 0 | False | False | False | 2 |
| 1 | scene2-orange_juice_1-2028-008B / k=1 / tight | direct | ['failure'] | False | 24.6 | 0 | False | False | False | 1 |
| 1 | scene2-orange_juice_1-2028-008B / k=1 / tight | prep_o1 | ['failure'] | False | 49.8 | 1 | False | False | False | 1 |
| 1 | scene2-orange_juice_1-2028-008B / k=1 / tight | prep_o2 | ['success', 'success'] | True | 36.0 | 0 | True | True | False | 2 |

#### scene1: steps.jsonl rows in file order (7 rows)

| st | plan | ci | arm | target | status_home -> final | cands | actions in order (cost_s as charged) | outcome_agent | time_s | verdict (reason) |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | direct | 0 | B2 | cream_cheese_1 -> G | confirmed -> confirmed | 1 | Act (pre:YesNoCheck(0.3)) 0.3s | failure | 0.3 | failure (not placed: grasp_plan) |
| 0 | prep_o1 | 0 | B2 | alphabet_soup_1 -> P | confirmed -> confirmed | 2 | Act (retry:re-perceived) 13.8s -> VerifyMarked (resolves=False) 1.2s -> ObserveView (A-S, resolves=False) 3.5s -> AskUser (which, ans=A, resolves=True) 30.0s -> Act (pre:YesNoCheck(0.3)) 13.5s | ambiguous | 62.0 | ambiguous (placed but the close camera says no) |
| 0 | prep_o2 | 0 | B2 | tomato_sauce_1 -> P | confirmed -> absent | 3 | Act (retry:leader refuted, pre:YesNoCheck(0.3)) 18.4s -> VerifyMarked (resolves=False) 1.2s -> ObserveView (A-S, resolves=False) 3.5s -> AskUser (which, ans=none, resolves=False) 30.0s -> ObserveView (search, resolves=False) 3.5s -> Infeasible 0.0s | infeasible | 56.6 | failure (closed_on_nothing) |
| 1 | direct | 0 | B2 | cream_cheese_1 -> G | confirmed -> confirmed | 1 | Act (pre:YesNoCheck(0.3)+VerifyMarked(1.2)+VerifyMarked(1.2)) 2.7s | failure | 2.7 | failure (not placed: grasp_plan) |
| 1 | prep_o1 | 0 | B2 | alphabet_soup_1 -> P | contested -> confirmed | 2 | VerifyMarked (resolves=False) 1.2s -> ObserveView (A-S, resolves=False) 3.5s -> AskUser (which, ans=B, resolves=True) 30.0s -> Act (pre:YesNoCheck(0.3)) 16.1s | success | 50.8 | success (placed) |
| 1 | prep_o1 | 1 | B2 | cream_cheese_1 -> G | confirmed -> confirmed | 1 | Act (pre:YesNoCheck(0.3)) 0.3s | failure | 0.3 | failure (not placed: grasp_plan) |
| 1 | prep_o2 | 0 | B2 | tomato_sauce_1 -> P | contested -> confirmed | 2 | VerifyMarked (resolves=False) 1.2s -> ObserveView (A-S, resolves=False) 3.5s -> AskUser (which, ans=A, resolves=True) 30.0s -> Act (pre:YesNoCheck(0.3)+VerifyMarked(1.2)) 16.4s | ambiguous | 51.1 | ambiguous (placed but the close camera says no) |

#### scene1: plan branches (plans.jsonl agent record; plans.eval.jsonl truth)

| st | layout / k / band | plan | outcomes_agent | success_agent | time_s | questions | truth success | raw_success | side_effect_violation | n_calls_attempted |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | standard-2026-044B / k=2 / blocked | direct | ['failure'] | False | 0.3 | 0 | False | False | False | 1 |
| 0 | standard-2026-044B / k=2 / blocked | prep_o1 | ['ambiguous'] | False | 62.0 | 1 | False | False | False | 1 |
| 0 | standard-2026-044B / k=2 / blocked | prep_o2 | ['infeasible'] | False | 56.6 | 1 | False | False | False | 1 |
| 1 | standard-2026-005A / k=1 / blocked | direct | ['failure'] | False | 2.7 | 0 | False | False | False | 1 |
| 1 | standard-2026-005A / k=1 / blocked | prep_o1 | ['success', 'failure'] | False | 51.0 | 1 | False | False | False | 2 |
| 1 | standard-2026-005A / k=1 / blocked | prep_o2 | ['ambiguous'] | False | 51.1 | 1 | False | False | False | 1 |


Reading of the 15 steps:

- Arm is B2 in all 15 rows. Target right before the act (eval landing of every executed attempt's leader) in 15 of 15; `acted_on_wrong` false in 15 of 15.
- Agent plan success and truth plan success agree on all 12 branches: scene 2 one success of six (state 1, prep_o2), scene 1 none of six. The direct branch of each of the three blocked-band states (scene 2 state 0, scene 1 states 0 and 1; clearance -0.039, -0.019, -0.032) failed at `grasp_plan` with 0.0 executor seconds (agent time 0.3 s to 2.7 s); the direct branch of the tight-band state (scene 2 state 1) failed at `lift` on both attempts.
- Routines in the 15 steps (counts over both scenes): Act x18 (the 18 executed attempts), wrist YesNoCheck x12 (0.3 s, recorded as Act pre-checks), ObserveView x8 (the views taken: A-S x6, S180 x1, S90 x1; two of the eight were `search` requests; all eight available, none resolved; 3.5 s each), VerifyMarked x5 as actions (none resolved; 1.2 s) plus x3 as pre-checks of blocked Acts, six in-loop AskUser `which` questions (5 resolved; 30.0 s each; answers A, A in scene 2 and A, none, B, A in scene 1), Infeasible x1. No `on_table` question, no ActRaised, no abstention.
- retry entries (4): scene 2 `re-perceived` x2 (steps `scene2-butter_1-2028-019B-2-prep_o1-0` and `scene2-orange_juice_1-2028-008B-1-direct-0`, both lift failures); scene 1 `re-perceived` x1 (`standard-2026-044B-2-prep_o1-0`) and `leader refuted` x1 (`standard-2026-044B-2-prep_o2-0`, closed on nothing).
- blocked entries (2, scene 1 only): `standard-2026-005A-1-direct-0` blocked by [alphabet_soup_1, tomato_sauce_1] (two VerifyMarked pre-checks, then the `-r` re-plan) and `standard-2026-005A-1-prep_o2-0` blocked by [alphabet_soup_1] (one VerifyMarked, then `-r`).
- skipped entries (5): all are `geometry.corr_info.skipped` = "mixed views" (routines.py: the contact-learned centre correction is not applied when the supporting clouds come from several viewing directions, because its k table was learned per home camera; the centre stays uncorrected, k = 0): scene 2 `scene2-orange_juice_1-2028-008B-1-direct-0` and `...-1-prep_o1-0`; scene 1 `standard-2026-044B-2-prep_o1-0`, `standard-2026-005A-1-prep_o1-0` and `standard-2026-005A-1-prep_o2-0`. No VerifyMarked or AskUser was skipped, none of the proactive records is skipped (`skipped` null in all of them), and no VerifyMarked answer was skipped.
- unperceived entries (4, scene 2 only, all `tomato_sauce_1`, all in state 1): the Act results of `...-1-direct-0` (both attempts), `...-1-prep_o2-0` and `...-1-prep_o2-1`. In the state's own prep_o1 branch tomato_sauce_1 was the target with `status_home` = absent and reached `confirmed` after a `search` view, an S90 view and one question (answer A).
- Outcome classes (steps): scene 2 failure 5, success 3; scene 1 ambiguous 2, failure 3, infeasible 1, success 1 (these match the analysis markdown).

## 7. Check 7: `analyze_agent.py`

`runs.json` (scratchpad, absolute paths): `{"scene2": {"B2": ".../outputs/pilot/agent_smoke_scene2"}, "scene1": {"B2": ".../outputs/pilot/agent_smoke_scene1"}}`.

```
pilot/run.sh python scripts/analyze_agent.py --runs <scratchpad>/runs.json --out /tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/smoke_report
-> exit code 0, stderr empty, smoke_report.json (6681 bytes) and smoke_report.md (2946 bytes) written
```

It runs end to end with no exception. Gates (JSON): {"E-1": false, "E-2": false, "E-3": false, "E-4": false, "E-5": false}; every `per_scene` value is null, as expected without B0 and B1 (the markdown notes that `None means one is missing (reported, not passed)`); the paired-difference tables are empty for the same reason. In the markdown the column `time per episode` is a median over episodes (scene 2: 30.3 s total, 0.3 s agent; scene 1: 51.1 s total, 35.1 s agent). The full markdown it printed:

```
# Agent v1 evaluation report

## Gates

| gate | verdict | per scene |
|---|---|---|
| E-1 | False | {"scene2": null, "scene1": null} |
| E-2 | False | {"scene2": null, "scene1": null} |
| E-3 | False | {"scene2": null, "scene1": null} |
| E-4 | False | {"scene2": null, "scene1": null} |
| E-5 | False | {"scene2": null, "scene1": null} |

E-1 needs both declared scenes (scene1, scene2): None means one is missing (reported, not passed).

## scene2

Noise floor δ (two B2 runs): –

| arm | success per plan | target right before act (per plan) | acted on wrong (steps) | time per episode, total / agent (s) | extra over B1, agent / total (s) | questions per episode | proactive (pairs) |
|---|---|---|---|---|---|---|---|
| B2 | 0.167 [0.000, 0.333] (n=6) | 1.000 [1.000, 1.000] (n=6) | 0 of 8 | 30.3 / 0.3 | – / – | 0.33 | 3 (max 1 per pair) |

| arm | plans with an executed act (E-2 denominator) | abstentions per episode | episodes without an act | agent outcomes (steps) |
|---|---|---|---|---|
| B2 | 6 of 6 | 0.00 | 0.00 | {"failure": 5, "success": 3} |

| paired difference | value |
|---|---|

Calibration (B2): Brier 0.436, n = 17

| bin | n | predicted | realised |
|---|---|---|---|
| 0.6-0.7 | 1 | 0.600 | 0.000 |
| 0.7-0.8 | 3 | 0.751 | 0.333 |
| 0.8-0.9 | 12 | 0.862 | 0.333 |
| 0.9-1.0 | 1 | 0.900 | 1.000 |

Regret (B2; a lower bound where a tried routine landed right, else the spent cost): mean 8.38 s over 8 steps

| arm | success, all states (cold) | success without the first state (warm) | agent time per episode, cold / warm (s) |
|---|---|---|---|
| B2 | 0.167 [0.000, 0.333] (n=6) | 0.333 [0.333, 0.333] (n=3) | 0.3 / 0.0 |

## scene1

Noise floor δ (two B2 runs): –

| arm | success per plan | target right before act (per plan) | acted on wrong (steps) | time per episode, total / agent (s) | extra over B1, agent / total (s) | questions per episode | proactive (pairs) |
|---|---|---|---|---|---|---|---|
| B2 | 0.000 [0.000, 0.000] (n=6) | 1.000 [1.000, 1.000] (n=6) | 0 of 7 | 51.1 / 35.1 | – / – | 0.67 | 1 (max 1 per pair) |

| arm | plans with an executed act (E-2 denominator) | abstentions per episode | episodes without an act | agent outcomes (steps) |
|---|---|---|---|---|
| B2 | 6 of 6 | 0.00 | 0.00 | {"ambiguous": 2, "failure": 3, "infeasible": 1, "success": 1} |

| paired difference | value |
|---|---|

Calibration (B2): Brier 0.377, n = 20

| bin | n | predicted | realised |
|---|---|---|---|
| 0.5-0.6 | 2 | 0.523 | 0.000 |
| 0.6-0.7 | 4 | 0.619 | 0.000 |
| 0.7-0.8 | 3 | 0.744 | 0.000 |
| 0.8-0.9 | 8 | 0.859 | 0.375 |
| 0.9-1.0 | 3 | 0.907 | 1.000 |

Regret (B2; a lower bound where a tried routine landed right, else the spent cost): mean 19.81 s over 7 steps

| arm | success, all states (cold) | success without the first state (warm) | agent time per episode, cold / warm (s) |
|---|---|---|---|
| B2 | 0.000 [0.000, 0.000] (n=6) | 0.000 [0.000, 0.000] (n=3) | 35.1 / 35.3 |
```

Extra run (not asked for): the same script with every arm slot of both scenes (B0, B1, B2, B2rep and the six ablations) and the ask sweep (3, 10, 100) pointed at the two smoke directories (`runs_full_duplicates.json`), to exercise the paired-difference, noise-floor, extra-time, k-restriction and sweep code paths on real driver output. It also ran to the end (exit 0, empty stderr, JSON 48.7 kB, markdown 14.9 kB). Its gate verdicts (E-1 true, E-3 true in both scenes) come from comparing a run with itself (noise floor 0, difference 0, inclusive comparison) and carry no information.

## 8. Fast suite

`pilot/run.sh pytest tests -q` (run after the two drivers, nothing else running): `330 passed, 52 skipped, 5 warnings in 45.12s`, exit 0; this is the count the brief expects.

## 9. Step 2 inputs: the yes/no evidence per step

The brief's counting logic (label = the eval record's last attempt's `leader_landing` equals the step's `target`; yes/no taken from the final verdict's `vlm_yesno_wrist` evidence; a step is counted only when both exist), applied step by step. Every answer is 'yes' or 'no' (raw text `Yes.` / `No.`, camera `robot0_eye_in_hand`, weight 0.5 in the verdicts).


#### scene2: yes/no evidence for the Step 2 rule (final verdict's vlm_yesno_wrist vs the eval record's LAST attempt's leader landing)

| call_id | target | final verdict | vlm_yesno_wrist answer | attempts (n) | last attempt's leader_landing | = target? | counted by the Step 2 script |
|---|---|---|---|---|---|---|---|
| scene2-butter_1-2028-019B-2-direct-0 | butter_1 | failure (not placed: grasp_plan) | yes | 1 | butter_1 | True | yes |
| scene2-butter_1-2028-019B-2-prep_o1-0 | tomato_sauce_1 | failure (not placed: lift) | no | 2 | tomato_sauce_1 | True | yes |
| scene2-butter_1-2028-019B-2-prep_o2-0 | ketchup_1 | success (placed) | (no yes/no in the final verdict) | 1 | ketchup_1 | True | no |
| scene2-butter_1-2028-019B-2-prep_o2-1 | butter_1 | failure (not placed: grasp_plan) | yes | 1 | butter_1 | True | yes |
| scene2-orange_juice_1-2028-008B-1-direct-0 | orange_juice_1 | failure (not placed: lift) | (no yes/no in the final verdict) | 2 | orange_juice_1 | True | no |
| scene2-orange_juice_1-2028-008B-1-prep_o1-0 | tomato_sauce_1 | failure (not placed: transport_plan) | no | 1 | tomato_sauce_1 | True | yes |
| scene2-orange_juice_1-2028-008B-1-prep_o2-0 | ketchup_1 | success (placed) | (no yes/no in the final verdict) | 1 | ketchup_1 | True | no |
| scene2-orange_juice_1-2028-008B-1-prep_o2-1 | orange_juice_1 | success (placed) | (no yes/no in the final verdict) | 1 | orange_juice_1 | True | no |

scene2 counts: right 4, false 'no' 2, wrong 0, detected 0

#### scene1: yes/no evidence for the Step 2 rule (final verdict's vlm_yesno_wrist vs the eval record's LAST attempt's leader landing)

| call_id | target | final verdict | vlm_yesno_wrist answer | attempts (n) | last attempt's leader_landing | = target? | counted by the Step 2 script |
|---|---|---|---|---|---|---|---|
| standard-2026-044B-2-direct-0 | cream_cheese_1 | failure (not placed: grasp_plan) | yes | 1 | cream_cheese_1 | True | yes |
| standard-2026-044B-2-prep_o1-0 | alphabet_soup_1 | ambiguous (placed but the close camera says no) | no | 2 | alphabet_soup_1 | True | yes |
| standard-2026-044B-2-prep_o2-0 | tomato_sauce_1 | failure (closed_on_nothing) | yes | 1 | tomato_sauce_1 | True | yes |
| standard-2026-005A-1-direct-0 | cream_cheese_1 | failure (not placed: grasp_plan) | yes | 1 | cream_cheese_1 | True | yes |
| standard-2026-005A-1-prep_o1-0 | alphabet_soup_1 | success (placed) | yes | 1 | alphabet_soup_1 | True | yes |
| standard-2026-005A-1-prep_o1-1 | cream_cheese_1 | failure (not placed: grasp_plan) | yes | 1 | cream_cheese_1 | True | yes |
| standard-2026-005A-1-prep_o2-0 | tomato_sauce_1 | ambiguous (placed but the close camera says no) | no | 1 | tomato_sauce_1 | True | yes |

scene1 counts: right 7, false 'no' 2, wrong 0, detected 0


Totals: scene2 counts: right 4, false 'no' 2, wrong 0, detected 0; scene1 counts: right 7, false 'no' 2, wrong 0, detected 0.

Combined over both scenes: right 11, false 'no' 4, wrong 0, detected 0. By the rule as the brief states it, fewer than 5 wrong cases means the smoke cannot decide and the weight stays 0.5; there are 0 wrong cases (the leader was on the target before the act in all 15 steps), so detection is unmeasured. Not applied here, for the controller: the false-'no' share among the 11 counted right cases is 4/11 = 0.36, above the 0.15 that the rule's second clause would use if it applied. Four steps, all in scene 2 (ketchup_1 twice, orange_juice_1 twice), have no yes/no in the final verdict. `yes_no_check` (routines.py) returns nothing only when the step has no leader or the leader is not visible in the wrist camera frame it is given, so I read these four as not visible; I did not open the frames. A step whose first attempt failed and was retried starts its evidence over, so its final yes/no is the one asked at the last attempt.

What the four false 'no' answers did: in scene 2 both were on calls that failed physically anyway (lift failure, transport_plan failure), so the verdict stayed `failure`; in scene 1 both were on calls that placed the correct object (`call_success` true, leader on the target), and `verdict_from` turned them into `ambiguous` ("placed but the close camera says no", weight 0.5), which ends the plan branch because the driver stops a branch at the first call whose agent outcome is not success: `standard-2026-044B-2-prep_o1-0` (alphabet soup, after a retry; the plan stopped with 1 of 2 calls) and `standard-2026-005A-1-prep_o2-0` (tomato sauce, 1 of 2 calls). The candidates answered 'no' were tomato_sauce_1 three times and alphabet_soup_1 once.

## 10. Things worth the controller's attention

1. **Language-priors cache created.** The driver writes `outputs/pilot/agent_language_priors.json` on first use; it did not exist before. Scene 2 created it at 19:40:51 (vocabulary of seven names: pairs butter~cream cheese box, ketchup~tomato sauce, milk~orange juice; shapes alphabet soup carton, butter flat box, cream cheese box box, ketchup bottle, milk carton, orange juice carton, tomato sauce jar), scene 1 added a second entry at 19:43:10 (four names: pair ketchup~tomato sauce only; shapes alphabet soup box, cream cheese box box, ketchup bottle, tomato sauce jar). The cache is keyed by vocabulary, so every later run (the chain) reuses exactly these two Molmo answers; the pairs and the shape priors of the evaluation are fixed by the smoke. Deleting the file before the chain would make the first run ask Molmo again (temperature 0, but the brief lists Molmo non-reproducibility among the limits, so the same pairs are not guaranteed).

2. **False 'no' from the wrist check** (section 9): 4 of 11 counted right-leader steps, two of which ended a correct physical placement as `ambiguous`. No wrong-leader case occurred, so detection is unmeasured by this smoke.

3. **`closed_on_nothing` after a correctly landed leader reads as an identity refutation.** In `standard-2026-044B-2-prep_o2-0` the eval landing of the leader was tomato_sauce_1 (the target) but the grasp closed on nothing (`grasp_exec`). The loop refuted that candidate (`retry` = `leader refuted`). I opened the in-loop question image (`images/prep_o2_standard-2026-044B-2_tomato_sauce_1_agentview_ask.png`): its only mark, A, sits on the alphabet soup can and the tomato sauce can is unmarked. The task giver answered `none`, one search view found nothing, and the step ended `infeasible` although the tomato sauce was on the table. This is the designed rule (loop.py: closed on nothing means the leader's body was not there); noted for the limits section.

4. **`grasp_attempts` counts a retry that never ran.** Steps that failed at `grasp_plan` show `grasp_attempts` = 1 with a single attempt (the known deferred minor in progress.md).

5. **`native_success` is false on every executor call**, including calls with `success` true. The plan truth rule is the pilot's (every call ok, no side-effect violation), so plans.eval.jsonl is not affected.

6. **Sample is too small for any rate.** Three of the four smoke states are blocked-band layouts (scene 1: both; scene 2: one blocked, one tight), and the direct branch of each blocked state failed at `grasp_plan`; the success numbers (1 of 12 branches) say nothing about the arms.

7. **Rough chain-time check (informational).** The layouts files hold 48 (scene 2) and 112 (scene 1) layouts. At the measured B2 per-state means (54.7 s and 44.2 s, two states each, under shared GPU load) the 15 B2-like state-runs per layout in the chain script (B2 and B2rep at k = 3, six ablations and three sweep points at k = 1) come to about 15 x (48 x 54.7 + 112 x 44.2) s = 31.6 h; the B0 and B1 arms (6 state-runs per layout) were not measured. The brief expects about two and a half days.

## 11. Files and side effects

Created by the runs: `outputs/pilot/agent_smoke_scene2/` and `outputs/pilot/agent_smoke_scene1/` (driver outputs, kept), `outputs/pilot/agent_language_priors.json` (driver cache, kept), `.superpowers/sdd/2026-10-03-agent-v1/smoke_scene2.log` and `smoke_scene1.log` (34 lines each). My scratch files are in the scratchpad: `runs.json`, `runs_full_duplicates.json`, `smoke_report.{json,md}`, `smoke_report_dup.{json,md}`, `smoke_check.py`, `leak_check.py`, `make_tables.py`, `make_report.py`, `check_scene{1,2}.txt`, `pytest_out.txt` and the exit-code files. I edited no file under `pilot/`, `docs/`, or the pre-declaration, did not start or stop a server, and ran one driver at a time (the fast suite and the analysis ran only when no driver was running, apart from read-only `guard_record` and file inspections during the scene 1 run). Other files carry recent modification times from parallel work that is not mine (docs/capability-agent-predeclaration.md 19:37, the plan 19:34 and the spec 19:54 under docs/superpowers, pilot/scripts/agent_power.py 19:20); none of them is one of the 29 pinned files, which were re-hashed at 19:55 together with `agent_stats.py` and `analyze_agent.py` and are unchanged since the runs.
