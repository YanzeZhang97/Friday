# Assumptions of the hand-over (session 0020)

Read against the runs of my session-0019 hand-over: O (drawer 0160-0165, 0169, 0171, 0173, 0175, 0177, 0179; bottle e7a8a064 0166, 0167, 0181, 0183, 0185), P/Q (drawer 0186-0188, 0197-0202; bottle 2720c472 0204-0206) and R (drawer 0203, bottle 4cf0dcbd 0207: the framework as it is now), beside N (my 0018 hand-over, same days: drawer 0168-0178 even, bottle 0180-0184 even).
**verified** = a record shows it (task, episode, step, value); **hypothesis** = the records agree, none shows it. A1-A44 stand as before.

## Earlier assumptions against the new runs
- **A38 (recheck of the place before the carry).** Confirmed again. **verified**: drawer 0161/0173 (`bottle_displaced` 420), 0186/0200 (480): first relocation put back, second placed, declared 2850/2890/2890/2890.
- **A40 (checked return).** Confirmed. **verified**: `ee` confirmed after every placed relocation of O/P/Q (difference 0.0003-0.0068, `executed-relocate_bottle.csv`).
- **A45 (a second carried request with the held bottle `absent` is answered).** CONTRADICTED. **verified**: no request with `start: measured`, `carried: 1`, `absent: 1` was `validated` in any record. Every one of them came back `unknown`/`timeout`: drawer 0163 steps 483, 1487, 2497; 0203 step 668; bottle 0204 step 447; 0207 step 650 (each time right after the same request without `absent` timed out). The request stays (it costs wall clock only); nothing depends on it any more (A50).
- **A46 (retrace of the lift for a put-back).** Confirmed. **verified**: bottle 0204 steps 447-530: carry and descent at the origin `timeout`, `put back retrace ... footprint free, reached True, at [0.5788, -0.0003, 0.1552]`; taken standing again at (0.5803, 0.0047) and placed (declared 1730). The same in 0185 and 0206, and three times each in drawer 0163 and 0179 (account: "taken standing again").
- **A47 (no grasp of the handle with a bottle in the hand).** Confirmed. **verified**: drawer 0203 step 668: facts `bottle_in_hand True`, "relocate_candidates: a bottle is still in the hand", no `grasp_handle` step; no `carried_bottle_lost` and no `bottle_lying` in any O/P/Q/R run (N 0172/0176/0178 had them).
- **A48 (the account sees a held bottle).** Confirmed. **verified**: 0203/0207 `safe_stop` violated ("with a bottle in the hand"); 0163/0179 `safe_stop` held, `recover_not_stop` violated.
- **A49 (a put-back saves the revision for a retry).** Confirmed where the timeouts cleared. **verified**: 0161 (same start as 0150) declared 2850 with 1 revision; 0162/0177/0188/0202 declared after a put-back. Not where they persisted (A52).

## A50. After a validated and executed carry, the checked way down at the place is answered (CONTRADICTED, unnamed so far)
- **What is assumed.** `set_down_level`/`set_down_raised` start with a checked `bottle-place-high` with the bottle in the hand. When it is not `reached`, the bottle goes back on a checked path (`put_back`). I took it that at least one of the two would be answered.
- **Where.** Package `set_down_level`, `set_down_raised`, `put_back` (execution).
- **What follows.** **verified** drawer 0203: the carry was validated at 482 (9.3 s) and executed to 668. At 668 there were 4 requests (place-high ×2, back ×2), all `unknown`/`timeout`. Result `held`, "no sequence", the episode ended at 668 with the bottle in the hand, 3822 steps left. **verified** bottle 0207: the same at 650 (the carry was validated at 447 in 10.15 s); the bottle hung at bottom 0.2871 over the cabinet top (z 0.2155). Both validations at step 0 had validated this descent from the carry's end (0203: 2.75 s; 0207: 1.45 s). The place recheck at the carry start was valid (0207 step 457, 0 cells).
- **Revision (execution, shared): `place_descend`.** After a `bottle-place-high` that was only unanswered (every try `unknown`, none `refused`, no cancel), the hand goes down over the place in one straight move to the height the checked move asked for. All four of these must hold:
  - (a) the hand is within 0.02 m of the vertical over the place;
  - (b) the search's validation of this place validated its descent leg;
  - (c) a fresh agentview frame, cropped 0.02 m below the held bottle, shows the footprint: at least 3 cells within 0.035 m seen;
  - (d) fewer than 3 cells within 0.055 m stand 0.03 m or more above the place's surface. At the search every occupied cell was more than 0.0625 m away (`gap_cell` ≥ 0.02).

  Not seen, or occupied: no descent; the checked put-back follows as before. A cancel stops the move and nothing is resent. The release rules are unchanged: level, the hand opens only within 0.02 m of the grasp height; raised, only on a contact of a move that was sent. The record says `place_descent` and why.
- **Prediction.** Right: a 0203-like run has `place_descent ... sent` in the record and `placed`, then grasp and pull, declared at about 1650. A 0207-like run is declared at about 1000. Wrong: the footprint is `unknown` (the held bottle hides it): no descent, `held` as before; or the descent stops short: put-back.

## A51. `placed` lists only bottles the skill set down (CONTRADICTED, unnamed so far)
- **What is assumed.** `relocation_facts` counts a place of every relocation started as "seen occupied" when a standing thing is within 0.05 m of it.
- **Where.** Package `relocation_facts` (fact `placed` of both tasks), `relocate_predict_placed`.
- **What follows.** **verified**: the second relocation was `done` but `placed` was contradicted, so the step was judged failed:
  - drawer 0162 step 2129, 0177 step 2178, 0188 step 2114: revision 2 spent;
  - bottle 0167 step 1770 and 0206 step 1730: on the top, judged failed.

  In each run the first relocation had been put back, and its place was within 0.05 m of where the second bottle then stood (0206: bottle (0.4028, -0.2214), 0.0446 m from the first place (0.3692, -0.2508)). The observed `placed` held that bottle twice. Bottle 0204 (same start): 0.0504 m, confirmed.
- **Revision (model, shared fact).** A place enters `placed_seen` only for a relocation whose result was `placed` (`STATE["relocations"]` keeps the result).
- **Prediction.** Right: in 0162/0206-like runs the second relocation is `as_predicted` and the revisions are one fewer (0162-like: 1). Wrong: `placed` contradicted again in such a run.

## A52. Unanswered carried requests clear within an episode (CONTRADICTED; no recovery established)
- **What is assumed.** A put-back and a new search give the planning service another chance.
- **Where.** Package `free_move` with `carried`; the planner's bound of 2 revisions.
- **What follows.** **verified** drawer 0163 and 0179: every carried request from step 483 on was `timeout`, also the validations from given starts (0163 steps 978, 2016). Requests without `carried` were validated (12.95-18.25 s). Three put-backs, then "the bound on revisions is reached" with the bottle standing at its origin. **verified** 0204: cleared by step 848. The cause is **not decided** by the records.
- **Revision.** None for the motion: a carry without a checked path is not sent; this stays a safe stop. Account: a put-back that the last observation sees standing within 0.03 m of its origin counts as handled stably (0163 said `unknown`).
- **Prediction.** Right: 0163-like runs end as before, with `safe_stop` held, `recover_not_stop` violated and `stable_relocation` held. Wrong: a carry is sent without a validated path.

## A53. A footprint seen from agentview with the bottle held above it is visible (NEW, hypothesis)
- **What is assumed.** With the held bottle 0.07-0.14 m above the place, agentview sees the cells right under it.
- **Where.** `footprint_check` (shared by the origin retrace and `place_descend`).
- **What follows.** **verified** only for the origin: 0204/0206 "footprint free". At a place it was never run.
- **Revision.** `origin_free` becomes `footprint_check(x, y, surface, hand_z, inner_min, outer_r)`. The origin keeps its rule: 1 cell seen, 0.035 m.
- **Prediction.** Right: `place_descent.check.seen` ≥ 3 in a 0203/0207-like run. Wrong: `seen` < 3, the descent is not sent and the bottle stays held.
