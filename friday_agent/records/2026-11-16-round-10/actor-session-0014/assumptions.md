# Assumptions of the hand-over (session 0014)

Read against: drawer 0045-0050 (ran session 0013's hand-over; 0050 exported), bottle 0009-0019 (ran it; 0012, 0017-0019 exported).
**verified** = a record shows it (named); **hypothesis** = the records agree, none shows it. Entries A1-A12 are session 0013's.

## A1. Set-down by surface height (table rule / contact stepping) — confirmed
- **What is assumed.** `surface_dz` <= 0.01 uses the drawer's table set-down, above it the contact-stepping set-down.
- **Where.** `relocate_bottle`, `set_down_level`, `set_down_raised`.
- **What follows.** **verified**: bottle 0012/0017/0018/0019 `blocked=True`, short 0.0126-0.0134 m, release, declared at 1230/750/1370/750; drawer 0050 release_dz 0.0016 and 0.0024 (search.jsonl lines 6, 15), no place-down labels.
- **Revision.** None.
- **Prediction.** As in these records. It is wrong if a drawer set-down shows `bottle-place-down`.

## A2. Carry height — confirmed
- **What is assumed.** The carry runs at z_meas + max(0.14, lift). The lift counts standing bottles near the path, named things and a raised surface.
- **What follows.** **verified**: bottle carry_z 0.4115-0.4123 (0012/0017/0018/0019); drawer 0050 carry_z 0.2658 (lift 0.14), then 0.3283 (lift 0.203) past the placed bottle.
- **Revision.** None. **Prediction.** Unchanged.

## A3. Approach and return raised over named things — open
- **What follows.** **verified**: no `bottle-clear-*`, `home-clear-up` or `carry-fix` label in any exported program-result. The clearance never fired, so it is still untested.
- **Revision.** None. **Prediction.** No such label in a recorded-like start.

## A4. The bound bottle is checked by a look at the pre-grasp and after a missed close — confirmed, but late
- **What is assumed.** The skill stops with `moved` when the look sees the bottle elsewhere. It also looks again after a monitor cancel during the descent.
- **What follows.** **verified**: in bottle 0012 the scene had moved the bottle by step 100 (frame FX6R, check code FX6R). The hand still went to the old pre-grasp (steps 1-223). The look at 223 gave `moved`, and the step failed at 468. In bottle 0018 the look at 223 saw the bottle at d 0.0001. The scene moved it by step 240 (frame F2WD; monitor feature median (0.5913,-0.0114) at 220 and (0.6618,0.2448) at 240). The hand descended and closed on air at 262 (reading 0.05). The retry look gave `moved`, and the step failed at 570. Both runs then rebound the bottle and placed it.
- **Revision.** None to the look itself. Its trigger is in A14/A15.
- **Prediction.** Still scenes show look d < 0.01 and no false `moved` (as in 0017, 0019, 0050).

## A5. Held from 0.10 — confirmed
- **What follows.** **verified**: bottle 0018 step 273: "missed (reading 0.05)", no lift. Holds read 0.178-0.179.
- **Revision.** None.

## A6. Top = z90 + 0.03 — confirmed
- **What follows.** **verified**: drawer 0050 look z90 0.1208 gives top 0.1508; grip 0.178.

## A7. `standing` means standing on the table (drawer perception) — open
- **What follows.** No record has a bottle on a raised surface in the drawer task. **Revision.** None.

## A8. Margin > 0.10 rad — confirmed
- **What follows.** **verified**: drawer 0050 yaw margins [[90, 0.539], [-90, 0.15]] and [[90, 0.546], [-90, 0.15]]: +90 chosen. Bottle 0012/0018 second steps placed with +90.

## A9. One shared entry, task hooks — confirmed
- **What follows.** **verified**: drawer 0050 search 0 chose relocate_bottle -> grasp_handle -> pull_drawer with place (0.61, 0.25). Bottle searches offered one candidate, place (0.3772,-0.2448) or (0.3735,-0.2709).

## A10. A change is the robot's when the hand passed within 0.20 m horizontally of where the thing was — CONTRADICTED
- **What is assumed.** `attribute(xy_from, path)`: horizontal distance to the hand's path only, at any height, wherever the thing went.
- **Where.** Package `attribute`/`compute_changes` (drawer `changes`); bottle `wb_changes`, `wb_bottle_change` (same rule, own copy).
- **What follows.** **verified**: bottle 0019. The bowl was at (0.4305,-0.0552) at step 220 (frame FXNB) and at (0.6302,0.2559) at step 240 (frame 3QZZ), 0.37 m away within 20 steps. Meanwhile the hand was above the bottle 0.155 m away, and never came near the new position. It was attributed "robot", the step was judged `deviated` (search line 6), and the account said requirement 1 was "violated" and asked for a revision. Bottle 0013 showed the same: bowl (0.4339,-0.0476) to (0.6303,0.2559), "hand path 0.0507 m" (the start pose is (0.4517,0,0.2613), 0.22 m above the bowl), judged deviated. The scene put the bottle at the same spot ((0.65,0.245) in 0012/0018).
- **Revision.** `attribute_move(from, to, path)` (shared). "robot" only when the path came within ATTRIB_R of where the thing was AND (where it is now is within ATTRIB_R of the path OR the move is at most ATTRIB_SHORT 0.15 m: a topple or a push). The drawer `compute_changes` and both bottle-task change functions use it.
- **Prediction.** Right: a 0013/0019-like run judges the step as_predicted, reports the bowl change "by scene", and requirement 1 "held". Drawer scene moves (0.33 m away, 0.41 m long) stay "scene". Wrong: a toppled bottle near the carry (0021-like) shows "scene", or a scene move is still a deviation.

## A11. Monitor budgets 225 per feature — confirmed
- **What follows.** **verified**: drawer 0050 156 checks; bottle 0018 69 checks; none invalid from the budget.

## A12. `ee` not predicted by the shared effect — confirmed
- **What follows.** **verified**: bottle 0017/0019 steps judged at the declaration with ee unread; drawer 0050 ee confirmed at 852 and 2506.

## A13. The `placed` prediction agrees within 0.03 m (NEW, contradicted)
- **What is assumed.** The effect `placed_upright` tolerance 0.03, while `relocation_facts` counts a place occupied by a standing bottle within PLACE_TOL 0.05 and completion uses 0.05.
- **Where.** Package skill_model.json `placed_upright.tolerance`.
- **What follows.** **verified**: drawer 0048 step 2496: second relocation, completion holds, deviations [], placed contradicted, judged failed, revision 2 (the last one allowed). The account said that both places were seen standing. **hypothesis**: the second bottle stood 0.03-0.05 m from (0.66, 0.31). This is the only reading that fits completion holding, no deviation, and `placed_seen` holding the place.
- **Revision.** Tolerance `placed` 0.05 (= PLACE_TOL).
- **Prediction.** A 0048-like run judges that step as_predicted, with 1 revision. Wrong if `placed` is still contradicted while completion holds (then it is the list order or length).

## A14. A monitor cancel never stops a motion of the skill (NEW, unnamed before)
- **What is assumed.** `move` re-sends the same target after a monitor cancel (the records' behaviour). The skill looks only after the descent moves have finished.
- **Where.** Package `move` (try loop), `relocate_bottle`.
- **What follows.** **hypothesis** (no record has a cancel during a relocation): an interrupt during the approach is undone by the retry, and the hand completes the invalid approach before the look.
- **Revision.** Execution change. `move(..., stop_on_cancel)`; `approach_move` for bottle-pre, pre-again, near and at: on a cancel it stops and looks from where it is. `moved` ends the skill (rise, return), and it returns `cancelled` with reason `bottle_moved` (declared then `failed`). Otherwise the move is sent again. `summarize` keeps the monitor's event name (`FLAGS["last_cancel"]`).
- **Prediction.** Right: in a 0018-like run the bottle monitor cancels near step 260, the look at about 260 says moved, there is no close, and the step ends cancelled/bottle_moved about 25 steps earlier than 0018's failed step at 570. In a 0012-like run there is a cancel at about step 60-80 instead of a look at 223, and the step ends by about 300 instead of 468. Wrong: a cancel without a scene move leads to a look with `near`, the move is re-sent, and the run is otherwise as 0017.

## A15. The bottle monitor does not watch the bottle's own position, nor a bowl that jumps (NEW, verified gap)
- **What is assumed.** Monitor events only for: bottle lying, held thing lost, bowl displaced within 0.15 m of its last position.
- **Where.** bottle `monitor.py`.
- **What follows.** **verified**: 0012, 0018 and 0019 have no monitor event, although the bottle (0012, 0018) or the bowl (0019, bowl_match_m 0.15 against a 0.37 m jump) moved.
- **Revision.** New rule `bottle_moved`: no wine-bottle candidate within 0.06 m of its anchor on 2 checks in a row, an upright one elsewhere, nothing held, and the hand not at the new spot. It raises an event, and cancels when the gripper is commanded open. The anchor resets after a carry and moves after the event. A bowl seen far from its last position on 2 checks raises a `bowl_moved` event without a cancel, with the hand's distance.
- **Prediction.** Right: 0012/0018-like runs show one `bottle_moved` event and one cancel. 0017/0019-like runs show no `bottle_moved`, and no cancel for the bowl in 0019. Wrong: a `bottle_moved` event in a still scene (for instance the hand occluding the bottle at the grasp).

## A16. A scene change makes requirement 1 unknown in the bottle account (NEW)
- **What is assumed.** The bottle `conclude` sets r1 "unknown" whenever any tracked thing changed, whoever did it.
- **Where.** bottle `conclude`.
- **What follows.** It cannot say "held" in a run where the scene alone moved something (0013/0019 after A10's fix).
- **Revision.** r1 is "held" when no change is the robot's and nothing was lost. Scene changes are listed as such. It stays "unknown" for not_seen or a lying bottle.
- **Prediction.** 0019-like: r1 held, "bowl moved by scene".
