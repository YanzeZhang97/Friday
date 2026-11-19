# Assumptions of the hand-over (session 0015)

Read against the runs of session 0014's hand-over: drawer 0051-0055 (0053 exported), bottle 0020-0028 (0024, 0025, 0026, 0028 exported).
**verified** = a record shows it (named); **hypothesis** = the records agree, none shows it. A1-A16 are session 0014's (status only).

## Earlier assumptions, against the new runs
- **A1 (set-down by surface height), A2 (carry height), A5 (held from 0.10), A6 (top = z90+0.03), A8 (margin), A9 (one entry), A11 (budgets), A12 (ee).** Confirmed again. **verified**: bottle 0024/0026 blocked 0.0132/0.0135 m short at place-down-0, released 0.951, declared at 1310/1350. Drawer 0051/0054/0055 declared at 3110/2470/3090 (compact evidence). Revision: none.
- **A3 (raised approach/return), A7 (`standing` = on the table).** Still open: no record exercises them.
- **A10 (attribute_move) and A16 (scene changes keep requirement 1 held).** Confirmed. **verified**: bottle 0022 and 0025, bowl moved 0.362-0.37 m by the scene (0025 monitor step 260: `bowl_moved` shift 0.362 with no cancel), step as_predicted, r1 "held", no revision request. It is weakened by A22.
- **A13 (placed tolerance 0.05).** Confirmed. **verified**: drawer 0055, second relocation as_predicted, 1 revision, declared at 3090 (as predicted for a 0048-like run).
- **A14 (stop at a monitor cancel and look).** Confirmed in the bottle task. **verified**: bottle 0024, cancel at 260 during `bottle-at-0` (17 steps in); look `cancel-bottle-at-0` moved, the bottle elsewhere at (0.5699, 0.2452); no close; `cancelled`/`bottle_moved` at 541; rebound, placed, declared at 1310. Bottle 0021 (compact): cancelled bottle_moved at 545, declared at 1330. Never exercised in the drawer task: its monitor raised no cancel (A20).
- **A15 (bottle monitor `bottle_moved`).** Partly contradicted. It fired in 0024 and 0026 at 260 (2 checks), and too late in 0026 (A18). It never fired in 0028 (A19).
- **A4 (the look stops the skill).** Confirmed but late. The look after a close on air caught every move (0026, 0028, drawer 0053), and only after the close (A17).

## A17. The grasp conditions seen at the pre-grasp look still hold at the close — CONTRADICTED
- **What is assumed.** The bound bottle, seen within 0.04 m of the binding at the pre-grasp look, is still there when the gripper closes about 30-50 steps later. Nothing looks again before the close.
- **Where.** Package `relocate_bottle` (shared by both tasks): pre-grasp look, then the near and at moves, then `gripper_cmd(close)`.
- **What follows.** **verified** in three runs, both tasks:
  - Drawer 0053: look pre-0 d≈0 at about step 227. At step 220 the bottle stands at the binding (frame WDFB, eye-in-hand VTDD). At step 240 it is at (0.65, 0.245) (frame 9KVW). The close came at about step 273 and read 0.05, with the eye-in-hand view empty at 260 (WZNW). The retry look said moved; failed at 601.
  - Bottle 0026: look d 0.0001. Moved by step 240 (HL9S); closed at 259, reading 0.05 (eye-in-hand 3Q3Q shows nothing between the fingers).
  - Bottle 0028: look d 0.0002. Still in place at 240 (monitor median (0.4637,-0.0454)), at (0.582, 0.245) at 260 (frame 4VD4). Closed at 274, reading 0.05 (DL2F).
- **Revision.** [execution, shared] `relocate_bottle` looks at the bound bottle right before the close (`pre-close` look; no control step between the look and the close). Moved → no close, rise to the pre-grasp height, result `moved`, and an invalidation entry (A23). The execute returns `failed` with evidence `grasp_invalid ...`.
- **Prediction.** Right: in a 0026/0028/0053-like run where no monitor interrupted, stdout shows `look pre-close-0 ... 'moved': True` and no `gripper bottle-grip-0`. The step ends failed about 20-40 steps earlier than 564/603/601, and the next search rebinds or, in the drawer, goes on to the grasp. Wrong: a reading of 0.05 after a close is followed by a `retry` look with moved, or a pre-close look calls a bottle moved that the next observation sees at the binding.

## A18. A two-check monitor confirmation comes before the close — CONTRADICTED
- **What is assumed.** `bottle_moved` needs 2 checks (40 steps) and cancels only then.
- **Where.** bottle `monitor.py` rule 2b; `confirm_checks` 2.
- **What follows.** **verified**:
  - Bottle 0026: the event at 260 has `checks` 2 and `gripper_commanded_open` false, so the bottle was first seen elsewhere at 240 and the close had been sent at 259. No cancel.
  - Bottle 0028: first seen elsewhere at 260; the close at 274 came before a second check.
  - Bottle 0024: the cancel at 260 hit the at-move only because that move lasted 17+ steps.
- **Revision.** Cancel at the first check that shows the bottle elsewhere while the gripper is commanded open and the hand is within `hand_going_m` 0.10 m of the anchor (once per jump; event `bottle_moved`, `confirmed` false). The confirmed event follows at the second check, without a second cancel.
- **Prediction.** 0026-like: cancel at 240 during the near move. 0028-like: cancel at 260 during the at move. In both, look moved and no close. Wrong: a cancel in a still scene. The program's look then sees the bottle near and the move is re-sent (`-resume`).

## A19. A close reading 0.05 is a hold for the bottle monitor — CONTRADICTED
- **What is assumed.** `holding` = commanded closed and reading above `hold_min` 0.04. The anchor is dropped while holding.
- **What follows.** **verified**: in bottle 0028 the air-close read 0.05 at 274. At the check at 280 the anchor was dropped, then retaken at the new spot: no `bottle_moved` event although the bottle stood at (0.582, 0.245) from 260 on.
- **Revision.** The anchor is dropped only above `grip_held_min` 0.10 (= package BOTTLE_GRIP_MIN; held 0.175-0.179).
- **Prediction.** If a close on air still happens, the next check raises `bottle_moved` (confirmed).

## A20. In the drawer monitor, an emptied place with the hand at it is "taken by the hand" — CONTRADICTED
- **What is assumed.** `owned` = the empty hand at the place. An owned place that empties raises nothing.
- **Where.** drawer `monitor.py` judge_bottles.
- **What follows.** **verified**: drawer 0053 monitors.jsonl. At step 240 the evidence line reads "[0.4718, -0.0468] empty x1 taken by the hand" with the gripper commanded open and nothing carried, and a standing bottle at no place, (0.6618, 0.2449). At 260 the bottle was a "first seen" place. No event and no cancel.
- **Revision.** New rule `bottle_left_open_hand`: a place empty while the open, not-carrying hand is at it (own_radius_m), with a standing bottle at no place at least `left_min_m` 0.06 away and not at the hand. It gives an event and one cancel. Also, `bottle_displaced` now cancels only when the hand was near the place when it emptied or is near the new spot; otherwise it is an event only (requirement: no unjustified interruption).
- **Prediction.** 0053-like: event and cancel at 240 during the near move. The look sees the bottle elsewhere, there is no close, and the step ends cancelled/bottle_moved. Wrong: the event in a still scene (a bottle hidden by the hand plus the other bottle's median jumping more than 0.03).

## A21. relocate_bottle's completion can be read from the scene alone — CONTRADICTED
- **What follows.** **verified**: drawer 0053 step 601. Completion "holds": a standing bottle within 0.05 of (0.61, 0.25) and the origin empty. But the scene had put it there (0.6498, 0.2449) and the skill never held it (result moved).
- **Revision.** `relocate_completion` fails unless this execution set the bottle down (`STATE["last_reloc"]` result placed).
- **Prediction.** A 0053-like step shows completion fails with "the skill did not set the bottle down".

## A22. A long move is the robot's when its new spot is within 0.20 m of the hand's path — WEAK
- **What follows.** **verified**: drawer 0053. The scene's 0.348 m move ended 0.209 m from the return path (home-via (0.4997, 0.0994)): "scene" by 9 mm, though the hand held nothing (the close read 0.05).
- **Revision.** A move longer than 0.15 m is the robot's only if the hand held a bottle since the previous observation and the new spot is within 0.20 m of the path, or if the new spot is within 0.12 m of the path (a push).
- **Prediction.** 0053-like: "scene" with the reason "nothing held". Wrong: a push of more than 0.15 m that ends more than 0.12 m from the path is called "scene".

## A23. The account counts every relocation started — CONTRADICTED; invalidations were not recorded
- **What follows.** **verified**: drawer 0053 account: stable_relocation "unknown" ("[0.4598,-0.0468]->[0.61,0.25] moved, seen standing at the place: False"), task "unknown". The bottle was never held. No account said that a close was sent at an invalid target (0026/0028/0053: all "held").
- **Revision.** Only relocations in which the bottle was held count for stable_relocation. New entries: `grasp_valid_at_close` and `interruptions_verified`. The shared `STATE["invalidations"]` records each invalidation: step, by what, the binding, where the bottle was seen, the effect on the skill, the binding, the state (filled at the next observation) and the next search. `conclude` adds the steps that followed.
- **Prediction.** A 0053-like run: task "complete", grasp_valid_at_close "held" (prevented) or "violated" (a close on air). An invalidation line ends with what the next search offered.

## A24. The look at the neck sees the bound bottle (NEW, hypothesis)
- **What is assumed.** With the hand at the neck, the bottle prompt returns the bound bottle as a mask whose points reach the table.
- **What follows.** **verified** risk: bottle 0025 feature at step 260 (hand at the neck): best score 0.361 (0.92 before), p05-p95 z span 0.080, close to look_bottles' score 0.30 and span 0.06.
- **Revision.** The look also keeps `low` masks (score >= 0.05, at least 150 points, z10 <= 0.05). One within 0.04 m of the binding means "something there", never moved.
- **Prediction.** No false pre-close `moved` in still scenes (look d < 0.02, or `other_near`/`low_near` true). Wrong: the next observation sees the bottle at the binding after a pre-close `moved`.
