# Revision (session 0020)

Evidence: runs of my session-0019 hand-over (drawer O 0160-0165, 0169, 0171, 0173, 0175, 0177, 0179; P 0186-0188; bottle e7a8a064 0166, 0167, 0181, 0183, 0185). **verified** = a record shows it; everything predicted is a **hypothesis**.

## Diagnosis in short
- The O/P/e7a8a064 runs reached the goal in every run but drawer 0163 and 0179 (**verified**: index.md). No `bottle_lying`, no `carried_bottle_lost`, and no close at an invalid target in them (accounts: "closes at an invalid target: 0").
- 0163/0179 (**verified**, digest `motion`) show what failed:
  - Every carried request timed out (34 each), at execution (steps 483, 1487, 2497) and in the validations at 978 and 2016.
  - Each relocation then ended `put back` by the retrace, so the bottle stood at its origin again.
  - Three such failures reached the revision bound (2979/2978, 1511 steps left). The account said `safe_stop` held and `recover_not_stop` violated.
  - What this concerns: how a skill was executed, i.e. an assumption of the shared package that a carried request gets an answer (A45, A51). The cause of the timeouts is not decided by the records.
- 0162/0177/0188 and bottle 0167 (**verified**, csv): the second relocation was done and its completion held, but `placed` was contradicted, so it was judged failed. What this concerns: a predicted effect against a wrong observed fact (A50). It cost a revision each time, and the task still completed.
- Drawer 0187 (**verified**) ended at 4170 of 4500 steps after three relocations, the first one put back at about step 504 with no monitor event. Whether that place recheck was right is **not decided** (the account text is cut).

## Shared package

### Retained
- `relocate_bottle` approach, look, `grasp_gate`, close, lift, `place_recheck`, `return_to_start`, the guards for a bottle in the hand. **verified** in O/P: closes 1-3 per run, each after a `present` gate; rechecks invalid at 0161 step 495 and 0173/0186 step 492 (A38).
- `retrace_down`, `origin_free`'s rule and thresholds (A46; **verified** put-backs in 0161-0188 and bottle 0167/0185).
- `place_pool` and the conditions and classes (A41: body gaps ≥ 0.02 stood in every O/P placement).
- `held_absent` stays on the second carried request (A45 contradicted, but no sign that it hurts; it is also what the validation passes).
- `safe_stop_account`, `grasp_account`, `interrupt_account`, `pool_account`, all unchanged.

### Generalized
- `free_move` (**execution**, A51). After an `unknown` to a carried request that held the orientation, the second request drops `hold_orientation`. It is sent only when the planner's reported turn is ≤ 10°. Evidence: 0163/0179, 34/34 carried+hold requests timed out; 0163 step 978, uncarried 5/5 validated in the same step.
- `relocate_validate` (A51). Its carry and descent go through `held_plan`, the same rule as `free_move`. Evidence: 0163 steps 978/2016, every validation `unknown` (validations_unknown 11).
- `put_back` (**execution**, A53). Over the origin, the retrace with its footprint check comes first, then the checked way down. Evidence: the checked way down over the origin answered 1 of 13 times (0187 step 504). It was refused in 0161 (`plan_failed`), 0173 and 0186 (`no_result`), and timed out in 0162, 0163, 0167, 0177, 0179, 0185 and 0188.
- `set_down_level` (new argument `vertical`) and `set_down_raised` (**execution**, A54). After an `unknown` way down at the place they call `vertical_descent`. A refusal, a cancel or a stop short never leads there. Evidence of need: the way back is a carried request too, and bottle 0159 ended with the bottle in the hand when that was unanswered. No record shows it at a place.
- `origin_free` (A54) takes an optional `surface`, so it can judge a place's footprint (the cabinet top).
- `relocation_facts` (A50): only relocations whose result is `placed` give `placed` places. Evidence: drawer 0162 step 2129, 0177 step 2178, 0188 step 2114, bottle 0167 step 1770 (`placed` contradicted, place gap 0.042 < 0.05).
- `relocate_execute` (**execution**, A50/A52): keeps its result in `STATE["relocations"]` and makes the second try (below).
- `held_account` lists second tries and vertical descents.
- Entry `relocate_bottle`: `does`, a new progress watch (A51-A54), and the scope of `placed_upright` (model error, not counterexamples).

### Replaced
- Nothing is removed. Two things were written again:
  - The second carried request with `hold_orientation`. It answered in 0 of 0163/0179's 17 + 17 attempts, so it could not stay as the only second request.
  - The put-back's order over the origin (checked way down first). Its yield was 1/13, and every one of those 12 failures cost two requests.

### Added
- `held_plan` (A51), as above.
- `regrasp_reason` + the loop in `relocate_execute` (**execution**, A52). After `put back` for lack of an answer to the carry, with the place not invalidated, the hand free and ≥ 1450 steps left, the skill takes the bottle again at `origin_taken`. It goes through the same approach, look and gate, and tries the carry once more (`REGRASP_MAX` 1). Evidence: drawer 0162 (carry validated at 1487 after the timeouts at 483), 0177, 0188, bottle 0167/0185.
- `vertical_descent` (**execution**, A54). It needs the hand within 0.02 m of the vertical and a fresh frame whose footprint is **free** (unseen is not free). It makes one straight move with `stop_on_cancel`. The release rule is unchanged: only after an executed move that came down to the grasp height.
- Constants: `CARRY_TILT_MAX` 10 (validated carries turned 0.002-0.25°: 0160 step 485 0.171, 0187 step 504 0.248) and `REGRASP_MAX` 1.

## What belongs to the task `drawer` alone
- `conclude_inner`: a put-back with no later grasp is stable when the last observation shows a standing bottle within 0.03 m of `origin_taken` (A55; 0163/0179 said unknown). This is how the drawer's own account reads its own facts (`last_bottles`). The bottle task judges stability from `bottle_on_top` instead.
- Everything else as handed over in 0019: `grasp_handle`, `pull_drawer`, the volume and the place region. The bottle in the hand blocks the grasp (A47, not exercised).

## What belongs to the task `bottle` alone
- Nothing changed. Its goal (the bottle on the top), its place spec (the measured top) and its monitor's declaration are the bottle task's own. It takes all of this session's changes through the shared skill.

## Missing interface
- A program cannot tell why a checked request came back `unknown/timeout`: `diagnostics["motion"]` reports neither the time the planner spent nor its time budget, and `plan_motion` takes no budget. It therefore cannot tell a request that is too hard for the budget (worth simplifying) from a service that is not answering (worth asking later). Smallest general extension: report `planning_time_s` and `time_budget_s` in `diagnostics["motion"]` for every answer, or accept an optional `time_budget_s` argument up to a framework maximum.
