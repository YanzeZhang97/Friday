# Assumptions of the hand-over (session 0020)

Read against the runs of my session-0019 hand-over: O (drawer 0160-0165, 0169, 0171, 0173, 0175, 0177, 0179; framework then), P (drawer 0186-0188; framework now), bottle e7a8a064 (0166, 0167, 0181, 0183, 0185). Beside them N/ce593eb2 (0018 hand-over, same days: drawer 0168-0178 even, 0172; bottle 0180, 0182, 0184).
**verified** = a record shows it (task, episode, step, value); **hypothesis** = the records agree, none shows it. A1-A44 stand as before.

## Earlier assumptions against the new runs
- **A45 (a carried request is answered once the held bottle's points are left out).** CONTRADICTED.
  - **verified**: every execution request with `absent` came back `unknown/timeout`: drawer 0162/0177/0188 step ~483, 0163/0179 at each carry (34 timeouts each), bottle 0167/0185.
  - **verified**: carried requests *without* `absent` validated at execution: drawer 0160 step 485, 0162 steps 1487/1741, 0187 step 504.
  - **verified**: 0163 step 978: the validation's carry (start given, `absent`) timed out 5/5 times, while the uncarried approach validated 5/5, interleaved with those 5 at the same step.
  - Not decided: whether `carried`, `hold_orientation` or the service causes it. Revision: A51.
- **A46 (put-back by retracing the lift).** CONFIRMED.
  - **verified**: `put back retrace ... reached True` in drawer 0161, 0162, 0163 (×3), 0173, 0177, 0179 (×3), 0186, 0188 and bottle 0167, 0185. Every later relocation took the bottle standing at its origin (account `taken standing again`).
  - **verified**: no `bottle_lying` and no `carried_bottle_lost` in any O/P/e7a8a064 run.
  - The checked way down over the origin answered in 1 of those runs only (drawer 0187 step 504; the interpretation is a hypothesis). It was refused in 0161 (`plan_failed`), 0173 and 0186 (`no_result`), and timed out in the rest. Revision: A53.
- **A47 (no skill starts with a bottle in the hand).** Not exercised: no O/P relocation ended `held`. The 0018 hand-over runs from the same starts show what it guards against. **verified**: drawer 0172 (N) `carried_bottle_lost` 1960, `bottle_lying` 1980; 0176/0178 (N) `bottle_lying` 2960.
- **A48 (the account sees losses; `safe_stop`).** No loss happened. **verified**: 0163/0179 `safe_stop` held, "a safe stop, not a recovery", reported apart from `recover_not_stop` violated.
- **A49 (a put-back keeps the revision bound for later steps).** Confirmed where one relocation failed.
  - **verified**: drawer 0161/0173/0186: place invalid → put back → second relocation as_predicted → goal, revisions 1.
  - Not confirmed where every carry timed out: 0163/0179 had three failures, revision bound at 2979/2978 with 1511 steps left.
  - Revisions A50 and A52.
- **A38 (recheck of the place).** Confirmed again. **verified**: invalid at 0161 step 495, 0173/0186 step 492 (scene's bottle moved, monitor `bottle_displaced`).
  - Drawer 0187 put the bottle back at about step 504 with no monitor event. The account's text is cut, so whether the recheck was right is **not decided** by the records.

## A50. `placed` holds only the places where this episode set a bottle down (CONTRADICTED, unnamed so far)
- **What is assumed.** `relocation_facts` builds `placed` from every relocation the skill started, put-backs included.
- **Where.** Package `relocation_facts`, `relocate_execute` (`STATE["relocations"]`); effect `placed_upright`.
- **What follows.**
  - **verified**: drawer 0162 step 2129, 0177 step 2178, 0188 step 2114, bottle 0167 step 1770: execution done, completion holds, `placed` contradicted, so the step was judged failed and a revision was spent (0162/0177/0188: revisions 2).
  - Cause (**verified** by the numbers): the put-back's place (0.63, 0.26) lies 0.042 m from the new place (0.6, 0.23), within PLACE_TOL 0.05. The new bottle was counted for both places: two observed entries against one predicted.
- **Revision (model, shared).** Each entry of `STATE["relocations"]` keeps its result. Only `placed` entries (or ones without a result) feed `placed_seen`.
- **Prediction.** Right: in a 0162-like run the second relocation is as_predicted, with revisions 1. Wrong: `placed` is still contradicted after a put-back.

## A51. A carried request that got no answer gets one when asked again the same way (CONTRADICTED)
- **What is assumed.** `free_move` asks a carried move twice, both with `hold_orientation`.
- **Where.** Package `free_move` (execution), `relocate_validate`.
- **What follows.** **verified**: 0163/0179: 34 timeouts each, all carried and holding the orientation. No uncarried request was ever `unknown`.
- **Revision (execution, shared).** The second request after an `unknown` keeps the carried bottle and `absent` and drops `hold_orientation`. Its path is sent only when `max_orientation_deviation_deg` ≤ CARRY_TILT_MAX (10). A larger tilt is not sent, and the record says `tilt`. The validation's carry and descent do the same.
- **Prediction (hypothesis).** Right: in a 0163-like run, `report["moves"]` shows `hold False` validated with a tilt ≤ 10 and the carry is sent. Wrong: it times out too (then the cause is the carried thing or the service), or it validates with a tilt > 10 (not sent).

## A52. One carry try per execution (NEW, hypothesis)
- **What is assumed.** After a put-back for lack of an answer, the skill returns failed and the planner spends a revision.
- **Where.** Package `relocate_execute`, `regrasp_reason` (new; execution).
- **What follows.** **verified**: drawer 0162/0177/0188, bottle 0167/0185: the carry that timed out at about step 483 validated in the next relocation, 500-1000 steps later. Each of those cost a revision.
- **Revision (execution, shared).** The skill tries once more inside the same execution when four things hold: the put-back is `put back`, the carry state was `unknown`, the place recheck was not invalid, and at least RELOCATE_MIN_STEPS are left. It goes through the full gate again (approach, look, `present` before the close). The record keeps both tries (`retry_of`).
- **Prediction.** Right: a 0162-like run places within its first execution with no revision, declared about 600-900 steps earlier. Wrong: the second try times out too (about 250-350 steps more), or the gate stops it.

## A53. A put-back over the origin needs a checked way down first (CONTRADICTED by its yield)
- **What is assumed.** `put_back` asks the checked descent (2 requests) before the retrace.
- **Where.** Package `put_back` (execution).
- **What follows.** **verified**: of 13 put-backs over the origin (A46 list), 12 had no checked descent (refused or timeout) and were retraced. The one validated descent was 0187.
- **Revision (execution, shared).** Over the origin (≤ RETRACE_XY), the retrace with its fresh footprint check comes first. When the footprint is occupied, the checked descent is asked.
- **Prediction.** Right: two fewer requests per put-back, the same result `put back`, the bottle standing at its origin. Wrong: a retrace stops short (no release, result `held`).

## A54. When the carry got a path, the way down at the place gets one too (hypothesis, never contradicted)
- **What is assumed.** `set_down_level` and `set_down_raised` put the bottle back when the checked way down at the place is not `reached`. The way back is another carried request. When that gets no answer, the bottle stays in the hand over the place (bottle 0159-like, A46).
- **Where.** Package `set_down_level`, `set_down_raised`, `vertical_descent` (new; execution).
- **What follows.** No record shows a carry that validated followed by a way down without an answer. **verified**: every way down at a place after a validated carry validated (drawer 0160 step 642, 0162 1741, bottle 0167, 0185).
- **Revision (execution, shared).** Only after an `unknown`: never after a refusal, a cancel or a stop short. The hand must be over the place (≤ 0.02 m), and a fresh frame must show the footprint below the held bottle **free**: cells seen, fewer than 3 standing ≥ 0.03 m above the place's surface. Then one straight move goes down to where the checked path would have ended. An unseen footprint does not count as free. The release rules stay as they are.
- **Prediction.** Right: rare. When it runs, the record has `place_vertical` and the bottle stands at the place. Wrong: a bottle is seen lying at the place after it.

## A55. A put-back with no later grasp leaves the relocation's stability unknown (CONTRADICTED by the facts at the end)
- **What is assumed.** The drawer account counts a put-back as stable only when a later relocation took the bottle again.
- **Where.** Drawer `conclude_inner`.
- **What follows.** **verified**: 0163/0179 `stable_relocation` unknown, though the last observation had the bottle standing in the volume (`bottles_in_sweep 1`).
- **Revision (account, drawer).** A put-back is also stable when the last observation shows a standing bottle within 0.03 m of the spot where it was taken.
- **Prediction.** Right: a 0163-like account says held for each put-back. Wrong: held although the bottle was seen lying.
