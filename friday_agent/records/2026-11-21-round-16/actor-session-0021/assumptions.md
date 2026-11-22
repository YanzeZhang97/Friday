# Assumptions of the hand-over (session 0021)

Read against the runs of my session-0020 hand-over: Q = drawer 0189-0194, 17bc08ae = bottle 0195/0196 (framework as it is now).
Baselines from the same starts: O/P (0019 hand-over) and N/ce593eb2 (0018). A1-A49 stand as before.
**verified** = a record shows it (task, episode, step, value); **hypothesis** = the records agree with it but do not show it.

## Earlier assumptions against the new runs
- **A50 (`placed` only from set-downs).** CONFIRMED.
  - **verified**: drawer 0193 step 2606: put back twice at [0.63, 0.23], then placed at [0.6, 0.23] (0.03 m away). `placed` confirmed, as_predicted, revisions 1. Drawer 0191 step 2326 and bottle 0196 step 2070: as_predicted after a put-back.
- **A51 (a carried request without the hold is answered).** NOT SUPPORTED.
  - **verified**: 4 of 4 requests with `hold_orientation` false and `absent` 1 were `unknown/timeout`: drawer 0193 steps 482 and 848, bottle 0196 steps 447 and 762. No tilted path was ever sent.
  - Kept: it costs wall-clock time only.
- **A52 (a second try in the same execution).** CONTRADICTED. Revision: A57.
  - **verified**: drawer 0193 step 848 and bottle 0196 step 762: the second try's carry timed out twice again, the execution ended failed (1443 / 1161) and a revision followed anyway.
  - Declared: 0193 at 3170, against 0162/0188 (same start, no second try) at 2690/2670. 0196 at 2070, against 0185 at 1730.
- **A53 (retrace first over the origin).** CONTRADICTED where another bottle stands near the origin. Revision: A56.
  - **verified**: one-bottle starts: the retrace reached in one try (drawer 0191 step 523, 41 steps; 0193 steps 523 and ~900; bottle 0196 twice).
  - **verified**: drawer 0192 (two bottles, the other one 0.095 m from the origin):
    - step 514: the place recheck was invalid (8 cells).
    - No checked request followed (motion rows only at step 0).
    - The retrace's first try ended `failed` after 129 steps at step 633; the lift up had taken 71 steps (step 504).
    - A second try was sent (47 steps, step 680).
    - The monitor raised `carried_bottle_lost` (gripper < 0.04) at step 700.
    - Two more press moves followed (`failed` at step 803; `cancelled` at step 860, `bottle_lying`).
    - The account: no_unintended_effect, stable_relocation and safe_stop violated. The planner stopped with 3630 steps left.
- **A54 (vertical descent at the place)** and **A55 (stability of a put-back with no later grasp).** Not exercised in Q/17bc08ae.
- **A38 (place recheck).** Confirmed again.
  - **verified**: 0191 invalid at about step 492 after `bottle_displaced` at 480.
  - **verified**: 0192 invalid at step 514 with no monitor event, as in 0187: cells, no bottle. What stood there is not decided.

## A56. The way down over the origin: checked first; unchecked only along the lift's own path (REVISED; replaces A53)
- **What is assumed.**
  - The checked way down (`bottle-place-high`, 2 requests) is asked first, wherever the hand is.
  - An unchecked way down is sent only after an answer `unknown`, or after a refusal whose kind says the search found no path (`no_result`, `plan_failed`).
  - It is then the lift's own segment in joint space: `move_to_joints` to the configuration measured after `bottle-lift1`. This is allowed when no joint is more than 0.03 rad from the configuration measured after `bottle-lift2`.
  - Otherwise it is the pose retrace, and only when a fresh look shows no other standing bottle within 0.12 m of the vertical over the origin.
  - One try in both cases. A stop short is contact, not a set-down: nothing is sent again and the hand does not open.
- **Where.** Package `put_back`, `retrace_down`, `set_down_level`, `joint_retrace` (new), `relocate_bottle` (records `STATE["lift_joints"]`). Execution, shared.
- **What follows.**
  - **verified**: 0187 step 504: the checked way down validated over this same origin, beside the same second bottle.
  - **verified**: 0192 (A53): the unchecked pose retrace in that geometry stalled, was sent again, and lost the bottle.
  - **hypothesis**: the joint path of the lift is free, because the lift has just passed along it without a stall. A joint straight line traced backwards is the same path.
  - **hypothesis**: the pose retrace's new IK target can put the arm on another path. Not shown: the record does not have the joints.
- **Revision.** As above. The records keep `rec["retrace"]` with `joints` true/false, plus `corridor` (the bottles seen within 0.12 m).
- **Prediction.**
  - Right: in a 0192-like run, carried `motion_plan` rows appear right after the recheck. Then either a validated way down, or a `bottle-retrace-joints` move of about 60-80 steps reaching within 0.01 m.
  - Right: there is no `carried_bottle_lost` and no `bottle_lying`. The result is `put back`, then a revision and the 0187 sequence.
  - Right: one-bottle starts (0191/0193-like) put back as before, with 2 more requests (about 20-40 s of wall clock) and the joint retrace.
  - Wrong: the joint retrace stops short (result `held`, safe stop), or a bottle lies after it.

## A57. One carry try per execution; a new try comes from the planner's revision (REVISED; replaces A52)
- **What is assumed.** After a put-back for lack of an answer the skill returns failed (`REGRASP_MAX` 0). The revision searches again, and the failed place is ranked last (`failed_here`).
- **Where.** Package constant `REGRASP_MAX`; `relocate_execute` (the loop stays in place, with zero rounds).
- **What follows.**
  - **verified**: after a revision the carry validated in drawer 0162, 0177, 0188, 0193 (step 2001, 9.5 s) and bottle 0185, 0196 (step 1524). It did not in 0163/0179.
  - **verified**: the same request does not always get the same answer. Drawer 0189 and 0193, same start, same binding, step 482: validated in 9.3 s vs timeout.
  - The cause of the timeouts is not decided by the records (**hypothesis**: the service's state at that time, not the request).
- **Prediction.** Right: a 0193-like run has one put-back, a revision at about step 990, and is declared at about 2650-2750. A 0196-like run is declared at about 1700-1770. Wrong: the revision's carry times out too (0163/0179-like: the revision bound is reached, the bottle standing at its origin).

## A58. A bottle that left the fingers during a set-down is not pressed further (NEW, hypothesis)
- **What is assumed.** After `bottle-place` and `bottle-place-2`, a reading ≤ HOLD_MIN (0.04) means the bottle is out of the fingers. Result `lost`: open, rise, no further press.
- **Where.** Package `set_down_level` (execution, shared).
- **What follows.** **verified**: 0192: the monitor saw the gripper empty at step 700. The program sent two more downward moves (steps 803 and 860) before the monitor's cancel at 860.
- **Prediction.** Right: when it happens, `lost_at` = `bottle-place` and at most one press after the reading drops. Wrong: a `lost` result where the bottle stood held (reading > 0.04 per the monitor).

## A59. Which bottle lay in 0192 is not decided (NEW, open)
- **What is assumed.** Nothing new is built on it.
- **What follows.**
  - The account matched the lying thing at [0.3623, -0.0453] to the other bottle, [0.3758, 0.0105], 0.057 m away.
  - The monitor's `carried_bottle_lost` at step 700 says the held bottle left the fingers. Its origin [0.45, -0.0496] is 0.088 m from the lying thing.
  - Either reading gives a violation, and the account reported one.
- **Revision.** None. Either way the cause is A56/A58.
- **Prediction.** A run with a frame after such a loss would show which bottle stands.

## A60. Unchanged task parts (retained)
- **What is assumed.** The tasks' programs, monitors and accounts are kept.
- **What follows.**
  - **verified**: drawer 0189 (declared 1630), 0190 (3010) and 0194 (bottle_left_open_hand 400, cancel, declared 1370). Bottle 0195 (990).
  - The accounts reported 0192's violations. The monitors' requests stayed far below 450 (checks 43-159).
- **Revision.** None.
- **Prediction.** Right: starts like these end as these did. Wrong: any of them changes its declaration step by more than ±40 steps without a put-back in it.
