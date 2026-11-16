# Review of the skill model handed over in session 0010 ("Open the middle layer of the drawer")

Basis: `handed_over/` and `evidence/` (0032-0048) only. The support lists of the hand-over also cite 0005-0031
and `previous/…` files, which are not in /work and were not checked. **verified** = a record in /work or lines
of the hand-over show it; **hypothesis** = the records agree with it but do not show it.
Bundle C (0039-0048) is taken to be this hand-over (**hypothesis, records agree**): its accounts end the history lines
with "execution done" and put `steps_left` in the revision request's `what` (program.py 2715). 0038 (bundle B)
has neither.

## Findings, most important first

**F1. Nothing in the model represents the step budget, and the start where the scene moves a bottle into the
path during the grasp now ends at the budget. (verified)**
- Where: `skill_model.json` relocate_bottle `cost_steps` 870. No condition reads the fact `steps_left`: only
  `conclude` does. `program.py` pull_drawer 2278-2280 ends a pull with "budget" below 90 steps left, and
  pull_execute 2401-2403 then returns `done`.
- 0039: relocate_bottle from the held bar took 1198→2502 (1304 steps). grasp_handle ended at 2847. pull_drawer
  ran 2847→2950 and reached opening 0.0673 (held). A second pull_drawer followed at 2950. Both pulls had
  `drawer_opening` contradicted and were judged failed. The planner stopped at the 6-skill bound with 40 steps left.
- 0045: relocation 1205→2553 (1348 steps), grasp ended at 2911. Two pulls at 2911 sent no control step
  (control_steps 2911) and both have key `dc153b0e27d7`. The opening stayed at −0.0036, both pulls were
  contradicted, and 79 steps were left.
- The same relocation from the bar to (0.61, 0.25) took 1154 steps (0034 349→1503) and 1148 (0042 351→1499).
  From the start pose it took 852-856 steps (0035-0039, 0043-0045, 0047).
- expected_outcomes.md foresaw the failure ("Where I expect failure: the step budget"). Its numbers are
  contradicted:
  - the relocation was expected to take 1150-1250 steps; it took 1304 / 1348;
  - grasp_handle was expected to be chosen at about 2400; it was chosen at 2502 / 2553;
  - the goal was expected at about 2900-2960; it was never observed.
- **Hypothesis:** the extra ~150-200 steps come from the place (0.66, 0.31) with a raised carry. 0046 relocation 2
  (start pose → (0.66, 0.31)) took 884→1897 = 1013 steps. The `lift` and `place` parameters are not in /work.
- **Hypothesis:** after step ~1200 in this start, no sequence of these skills fits into 3000 steps. The recorded
  costs add up to more than 1800 steps: 1304 + 345 + about 160 for the pull + about 90 for the declaration.

**F2. A bottle lying in the swept volume is a dead end, and the generator says nothing about it. (verified)**
- 0047: the account says "toppled [0.5593, 0.3602]->[0.369, 0.0112] by scene (hand 0.3343 m, obs 3)". At the
  end `bottles_in_sweep` is 1. The planner ended with "no sequence …", 1738 steps left, `recover_not_stop` violated.
- relocate_candidates 1541 drops a bottle that is not standing before M2's per-place reasons are collected. So
  `STATE["reloc_none"]` is never set, and the revision request of 0047 carries no reason.
- M2 and lesson 2 cover a standing bottle with no clear or reachable place only. The hand-over listed "a bottle
  lying in the volume" as an expected failure; the record agrees.
- path_clear (both skills) also excludes a *lying* thing. No record in /work shows whether a lying bottle at
  (0.369, 0.011) blocks the drawer (**hypothesis**).

**F3. The monitor and the model disagree about bottle changes. (verified, causes noted)**
- **(a) Scene displacement.** 0048: the monitor raised `bottle_displaced` and asked cancel at step 220, during
  grasp_handle (ended 346). The model recorded "moved [0.5739, 0.339]->[0.6535, 0.3386] by scene (hand 0.3169 m)",
  no deviation, judged as_predicted.
  - monitor.py 558-584 treats any standing bottle found within `displaced_max_m` 0.25 of an emptied place as
    displaced. It does not ask how far the hand was.
  - Scene moves farther than 0.25 m (attributed to the scene in the accounts) gave `bottle_gone_from_place` with no
    cancel (0041, 0042 at step 200; 0038, 0039, 0044, 0045, 0047 at step 1060). 0033, 0034, 0036 and 0037 have
    the same event but no account in /work.
  - So whether a scene move cancels the robot's action depends on how far the bottle went.
  - Hypothesis: a cancel that lands on `close_gripper` or on a pull segment changes the outcome. In 0048 the grasp held.
- **(b) Lying.** 0047: the model saw a bottle newly lying in the volume. The monitor raised no `bottle_lying`; its
  only event was `bottle_gone_from_place` at 1060.
  - Hypothesis: the monitor's gates (`bottle_min_points` 300, `lying_min_horiz` 0.08, `lying_max_mz` 0.035,
    `on_table_max_p05z` 0.02) are stricter than program.py 904-908.
- **(c) Regions.** The monitor's table is x 0.30..0.85, y −0.35..0.45 (monitor_spec.json 82-85). The program's
  BOTTLE_REGION is x 0.20..1.10, y −0.60..0.60 (program.py 169, S2), and changes.md says "monitor.py: no change".
  - Bottles the scene put at x 0.8598 / 0.8599 (0041 obs 2, 0044 obs 3) are in the model's facts and outside
    the monitor's view.
  - No event in /work changed because of this; those moves were > 0.25 m.

**F4. The declared `on_cancel` entries never take effect. (verified: code, guides, 0048)**
- skill_guide §4 says `on_cancel` is looked up only when `execute` returns `cancelled`.
  - relocate_execute (1860-1881), grasp_execute (2136-2170) and pull_execute (2385-2403) return only `done` or `failed`.
  - `move` swallows a cancel and tries again (511-513).
- monitor_guide ("What a request does"): a cancelled result names the request and the monitor, not the event.
  So `execute` cannot tell `pull_stalled` from `bottle_in_drawer_path`.
- Every pull in /work ended on a `pull_stalled` cancel and was judged by its effects (0032 520 … 0048 500). That
  is the declared "check", but only because of how `execute` returns.
- The entries "failed" for `bottle_lying`, `bottle_displaced` and `bottle_in_drawer_path` cannot occur.
  `bottle_dropped`, which the monitor cancels on, is not listed at all.
- expected_outcomes "Monitor cancel bottle_in_drawer_path, pull_drawer judged failed" can happen only through a
  contradicted opening.
- The grasp_handle entry "bottle_displaced → failed" also contradicts S1 (scene changes are not deviations).

**F5. M1: the relocation from the bar was offered in bundle C, but /work does not show which solver seed answered.
(the relocation ran: verified; that the start seed caused it: hypothesis)**
- 0039 revision 1 at 1198 led to relocate_bottle at 2502 (done, placed at (0.6589, 0.3051)). 0045 did the same
  at 1205 / 2553. 0038 (bundle B) had no sequence at 1198.
- solver_calls_planning: 14 / 15 in 0039 / 0045 against 10 in 0038. The evidence that tells the causes apart
  (diagnosis D1: "neck IK seeds: observed: …, start: …") is not in /work.
- **Hypothesis risk:** `ik_cached` (689-696) caches per pose whatever the seed. A start-seed answer, or a None after
  every seed failed, is reused for any later arm configuration in the episode.
- Planning solver calls reached 26 in 0046, above expected_outcomes' "at most about 20".

**F6. M4 and lesson 3: the first record inside the gap that was never tried. (outcome verified; the raise is
inferred from carry_plan)**
- 0046 step 884: the carry from (0.465, −0.0386) to (0.61, 0.25) passed the other standing bottle (0.3978, 0.0144)
  at 0.084 m. I computed this with `seg_dist` from the account's coordinates. The distance lies in 0.07-0.095,
  where the carry is now raised and was not before.
- That bottle stayed: `bottles_in_sweep` 1 was confirmed, and at 1897 it was relocated from the same
  coordinates.
- Raised passes 0.005-0.013 m from a placed bottle: 0039 2502, 0045 2553, 0046 1897. `placed` was confirmed with
  two entries each time.
- No unraised pass in the gap exists, so lesson 3's "refuted by" case cannot be tested from these records.

**F7. hand_released is now checked from a held bar; four of its support entries are not shown in /work.
(verified)**
- holding_handle and ee were confirmed from the held bar at a closed drawer: 0039 2502, 0042 1499, 0045 2553.
  It was never tried from a pitched hand at an open drawer.
- The support entries 0034 step 1503 and 0035/0036/0037 step 852 count toward the reliability (0.857). Their
  /work records hold no hand_released prediction: bundle A's effects are only bottle_in_sweep, bottles_in_sweep,
  moved and placed.
- hand_released predicts `ee` but not `joints`. relocate_reachable (1600) and grasp_reachable (2036) seed the
  solver with `joints`, so within a search the skill after a relocation is checked with the joints from before it.
  Effect: hypothesis.

**F8. pull_drawer's binding is a label, so the "not again with the same binding" rule cannot help. (verified)**
pull_execute reads `STATE` (t, grasp, pull_disp), not the binding. Every pull from a closed drawer has the key
`dc153b0e27d7`, and 0045 executed it twice in a row.

**F9. M5 works. (verified)** 0038's account reads "execution None"; 0039-0048 read "execution done". `past()` is
judged by its judgement field either way.

**F10. Monitor requests near their bound in long runs. (verified)**
0039 used 147 and 0045 used 145 checks, against `max_requests` 150 per feature. Hypothesis: a goal near step 2960
would leave room for two confirming checks and the forced check.

**F11. `steps_left()` makes up 2000 when the task context can't be read (385-404).** The fact `steps_left` would
then hold an invented number (skill_guide §3: say None). No record shows this happening.

**F12. Where both judged, model and monitor agree. (verified)**
- Every run whose planner observed the goal was declared and confirmed: 0032-0036, 0040-0044, 0046, 0048.
- No run without the goal declared.
- Each `bottle_gone_from_place` in a run with an account matches a change the model put down to the scene
  (0038, 0039, 0041, 0042, 0044, 0045, 0047).

## Which entry each lesson and change belongs to (item 3)

| proposal | entry of the model | update / new | why |
| --- | --- | --- | --- |
| M1, lesson 1 (other seeds) | relocate_bottle.reachable (check, claim, scope), parameter `yaw`; grasp_handle.reachable shares `ik_cached` | update | Same claim, now with a different way to get the joints. Scope should add "which seed answered is not recorded in /work" (F5). |
| M2, lesson 2 (say why nothing) | relocate_bottle `candidates` (relocate_candidates) and `conclude`; no declaration entry | update | Bookkeeping inside the generator. It must also cover the filters before the place loop (F2). |
| M3 (fifth place) | parameters place_x/place_y; scope of place_clear and place_tried | update | A new value of an existing parameter; never tried. |
| M4, lesson 3 (0.095 m) | parameter `lift`, condition carry_clear | update | Same claim with a moved threshold; 0046 step 884 is its first record (F6). |
| M5 (execution status) | helper exec_status / past; no declaration entry | update | Bookkeeping (F9). |
| lesson 4 (check a fix against the next record) | none | — | A practice, not part of the model; it belongs in the validation runs. |
| new: step budget (F1) | new condition (basis definition, reading `steps_left`) on pull_drawer and on the head of a sequence; `cost_steps` of relocate_bottle; pull_execute's "budget" end | new condition; update `cost_steps` and execute | No entry reads the budget. The cost of a relocation depends on the hand's start and on the carry. |
| new: lying bottle (F2) | a new skill or a new posture of role `bottle` | new | relocate_bottle's grasp and role are for standing bottles only. Whether a lying bottle blocks the drawer is untested. |
| new: cancels (F3a, F4) | `checks.progress` of all three skills; monitor `judge_bottles` displaced rule | update | The declared reactions don't match what `execute` returns, and the monitor cancels where S1 sees no deviation. |
| new: monitor lying and region (F3b/c) | monitor_spec `table_*` and lying parameters | update | The monitor should watch what the model represents. |
| new: joints after a relocation (F7) | effect hand_released | update | Predict `joints` = the start joints next to `ee`. |

## Claims that list records which do not show them

- hand_released support: 0034 step 1503 and 0035/0036/0037 step 852 (F7).
- carry_clear support and `relocate_carry_clear`'s evidence text rely on 0022/0023 (`previous/diagnosis.md`),
  which are not in /work.
- Every support entry before 0032 rests on records outside /work. The reliabilities computed from them
  (changes.md) cannot be checked here.
- grasp_handle.variant_tried and depth say "first" for every grasp. /work records no variant; "first" follows from
  grasp_candidates (1974-1983), since every grasp in /work started with the drawer closed and the hand at its
  start pose.

## Functions I would change (left out of the package)

- `relocate_candidates`: gives no reason for a bottle in the volume that is not standing (F2). It also depends on
  the drawer's `sweep_region`.
- `pull_candidates` / `pull_execute`: they offer and report "done" for a pull that cannot or did not run (F1, F8).
- `steps_left`: invents 2000 (F11). It is not selected by name, but `relocate_bottle` calls it, so it is copied
  along; see the package README.
- `relocate_place_clear` / `place_clear_text`, `relocate_predict`, `relocate_place_tried`: not wrong for this task,
  but they encode the drawer's volume or this task's records.
- Outside program.py: monitor.py `judge_bottles` (F3a/b), monitor_spec table region (F3c), and the declaration's
  `on_cancel` entries (F4).
