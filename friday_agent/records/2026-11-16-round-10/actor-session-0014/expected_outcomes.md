# Expected outcomes (session 0014)

Every line is a **hypothesis**. Nothing was run.

**Who sends the control steps** (trace/other-events.jsonl rows `call_origin`, field `by`):
- relocate_bottle:
  - `relocate_execute > relocate_bottle > approach_move > move` for bottle-pre, pre-again, near and at (also `> approach_move > look_bound` with no control step);
  - `relocate_bottle > move|gripper_cmd` for lift, carry and up;
  - `set_down_level|set_down_raised > move`, `release_and_clear > gripper_cmd|move`;
  - `relocate_execute > return_to_start > move|move_to_joints`.
- grasp_handle: `grasp_execute > grasp_first|grasp_again|start_settle`.
- pull_drawer: `pull_execute > pull_drawer|pitch_hand`.
- Finish: drawer `finish > release_and_retreat|watch_for_monitor`; bottle `wb_finish`.

## Task drawer

| start | sequence and binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0047-like (one bottle in the volume, quiet) | relocate_bottle (bottle about (0.45,-0.06), place (0.61,0.25), yaw +90, lift 0.14) -> grasp_handle (first) -> pull_drawer | relocation as_predicted near 852-863; pull_stalled cancel near 1380; declared 1470 ± 20 | none expected |
| 0045/0050-like (the scene moves the other bottle into the volume about step 1000, during the grasp) | as 0050: grasp not interrupted (the monitor reports `bottle_gone_from_place` at about 1060 without a cancel); then relocate_bottle from the bar to (0.66,0.31), lift about 0.203, then grasp, then pull | relocations as_predicted at about 852 and 2506; declared 3110 ± 30; the account lists the move "by scene" | the 6-skill bound if one more step fails (5 are used) |
| 0048-like (same, other start) | as 0048 | second relocation **as_predicted** (placed confirmed under 0.05), revisions 1, declared about 3090 | refuted if placed is still contradicted with completion holding |
| 0046-like (no bottle in the volume) | grasp_handle -> pull_drawer | declared 610 ± 20 | none |
| 0049-like (two bottles in the volume) | relocate -> relocate -> grasp -> pull | declared 2490 ± 30 | none |
| the scene moves the bound bottle ≤ 0.25 m during the approach (never recorded in drawer) | the drawer monitor's `bottle_displaced` cancels; `approach_move` looks and gets `moved`; step `cancelled`/`bottle_moved`, judged failed; the next search binds it where it stands, or goes to grasp when it is outside the volume | `look cancel-bottle-...` in stdout, `reason_event` in the move entry | a move > 0.25 m raises no cancel: caught by the pre-grasp look as before |
| the scene moves a bottle while the hand passes 0.10-0.20 m from it, to a spot far from the path | the change is "by scene" (attribute_move); no deviation; no revision | changes entry by "scene" | refuted if judged deviated |
| a bottle lying in the volume | no relocate candidate; the planner ends without a sequence; conclude asks for a revision | as before | expected failure (no skill rights a lying bottle) |
| ordering `neutral` | the same single candidates | the same | none |

## Task bottle

| start | sequence and binding | the record will show | where it can fail |
| --- | --- | --- | --- |
| 0017/0009-like (bottle at (0.579,-0.011), quiet) | relocate_bottle, place about (0.3772,-0.2448), surface_dz 0.22, lift about 0.29, yaw +90 | no monitor event; look pre-0 d < 0.01; blocked about 13 mm short; declared 750 ± 20 during `bottle-clear`; as_predicted; conclude complete, all held | a false `bottle_moved` while the hand occludes the bottle (0017 medians moved ≤ 0.004 m, so not expected) |
| 0019/0013-like (the scene moves the bowl 0.37 m about step 230) | as above | monitor `bowl_moved` at about 260 with no cancel; step **as_predicted** (bowl change "by scene"); conclude r1 **held**, no revision request; declared 750-770 | refuted if judged deviated again |
| 0012-like (the scene moves the bottle to about (0.58,0.245) between steps 20 and 40) | relocate_bottle (old spot) -> after the cancel and return, relocate_bottle (new spot) | monitor `bottle_moved` and cancel at about 60; `look cancel-bottle-pre-0` moved; step 1 **cancelled / bottle_moved**, judged failed, ending at about 210-320; search 1 binds (0.57,0.245); declared about 1000-1100 | if the move happens before step 20 the anchor is taken at the new spot: then as 0012 (look at 223, declared about 1230) |
| 0018-like (moved between the look at 223 and step 240) | the same two steps | cancel at about 260 during `bottle-at-0`; look moved; **no close**; `bottle-up-0`; step 1 cancelled about 530-545; declared about 1330-1345 | if the cancel comes after the close starts (262): as 0018 (missed, retry look, failed at 570, declared 1370) |
| the scene moves the bottle during the carry or after the release | while held: no `bottle_moved` (anchor dropped). After the release on top, if moved off the top: the goal fails at the next observation and the planner rebinds | the planner's next search | if moved during `wb_finish` the planner has ended: not declared (no record) |
| a false monitor cancel during the approach (bottle still there) | look sees it near; the move is re-sent (`-resume` label) | one extra look, about 0-20 steps more | none expected |
| ordering `neutral` | one candidate: the same | the same | none |

## Monitors
- **Drawer.** Unchanged: about 156 checks in a 3110-step run, none invalid.
- **Bottle.** `bottle_moved` appears only when the bottle's spot empties while it is not held; `bowl_moved` only for a jump > 0.15 m. Neither appears in a 0017-like run.
