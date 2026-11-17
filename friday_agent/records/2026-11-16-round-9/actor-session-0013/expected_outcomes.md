# Expected outcomes (session 0013)

Every line is a **hypothesis**: nothing was run. Each line says what the record will show.
- **Control steps.** The rows `call_origin` will name the function that sent each skill's control steps:
  - relocate_bottle: `relocate_execute > relocate_bottle > move|gripper_cmd` (also `set_down_level`/`set_down_raised` > `move`, `release_and_clear` > `gripper_cmd`), and `relocate_execute > return_to_start > move|move_to_joints`;
  - grasp_handle: `grasp_execute > grasp_first|grasp_again|start_settle > move|gripper_cmd|move_to_pose`;
  - pull_drawer: `pull_execute > pull_drawer|pitch_hand > move_to_pose`;
  - drawer finish: `finish > release_and_retreat|watch_for_monitor`;
  - bottle finish: `wb_finish > move_to_joints`.
- **Every relocation prints `look pre-0 {...}`.** Refuted if `moved` is True while the frame shows the bound bottle where it was.

## Task drawer

| start (record) | expected sequence and binding | record will show | where it can fail |
| --- | --- | --- | --- |
| 0040 (bottle in the volume, the other outside, scene quiet) | relocate_bottle -> grasp_handle -> pull_drawer. Bottle about (0.458, -0.05), top 0.150-0.154, place (0.61, 0.25), surface_dz 0, lift 0.14, yaw 90. Then grasp_handle -> pull_drawer, then pull_drawer | relocation done at about step 852-860 (`bottle-place`, release_dz about 0.0016; no `bottle-place-down` label); `look pre-0` d < 0.01; pull_stalled cancel near 1380; declared near 1470 | a false `moved` (the look misses the bound bottle) |
| 0041/0044/0039 (the scene moves the other bottle into the path about step 1000) | as 0044: after the grasp a second relocation from the bar to (0.66, 0.31), lift about 0.203. The raised carry asks a 4th IK pose (the lift), so solver calls rise by 1-2. Then grasp, pull | relocations done at about 852 and 2500; declared about 3110 ± 50 (4500 budget); about 156 monitor checks, none invalid | no candidate at step about 1200 if the new lift pose has no IK answer (relocate_candidates note in stdout and conclude) |
| 0042 (no bottle in the volume at first; the scene puts one there during the grasp) | grasp_handle -> pull_drawer; then relocate_bottle (from the bar) -> grasp_handle -> pull_drawer | relocation done near 1499; declared near 2110 | as above |
| 0043 (two bottles in the volume) | relocate_bottle -> relocate_bottle -> grasp_handle -> pull_drawer; the second place clear of the first | two relocations, then grasp and pull; declared near 2490 | a raised second carry with no IK at the lift pose |
| the scene moves the bound bottle before the hand reaches it (never recorded in drawer) | step fails with "relocation moved". The next search binds it where it now is if it is still in the volume, otherwise grasp_handle | stdout `look pre-0` with `moved: True`; a revision | the bound of 2 revisions with other scene moves |
| a bottle lying in the volume | no candidate, no sequence: the planner ends; conclude asks for a revision | `relocate_candidates` offers nothing (task_bottles keeps standing ones only) | expected failure: no skill rights a lying bottle |
| three bottles in the volume | relocate x3 -> grasp -> pull (5 skills, the bound) | third place from the list, clear of the two placed | no clear place left; a 6-skill bound if anything fails |
| ordering `neutral` | the same bindings (one candidate per bottle) | the same | none expected |

## Task bottle

| start (record) | expected sequence and binding | record will show | where it can fail |
| --- | --- | --- | --- |
| 0003/0002 (bottle (0.579, -0.011), top z 0.2155) | relocate_bottle once. Place (0.3764, -0.2445), surface_dz about 0.220, lift about 0.290, yaw 90 (margin about 0.69), grip_dz 0.03; estimate about 0.95, the `relocated` reliability (was 0.667) | `bottle-pre-0`, `look pre-0` with `near`; grip about 0.178; carry z about 0.412; `bottle-place-down-0` blocked about 13 mm short; release; declared during `bottle-clear` at about 750-780. The step: execution done "placed and released; the episode ended before the return"; relocated confirmed; conclude: complete, no revision request | the IK order of the poses changed (neck, place, carry end, lift): a margin under 0.10 would remove yaw 90 (0.69 in the records) |
| 0004 / 0005 / 0006 / 0007 (bottle at (0.577, 0.006) / (0.585, 0) / (0.605, 0.118) / (0.471, -0.046)) | as above with that bottle | declared about 770 | none expected |
| 0008 (the scene moves the bottle to about (0.65, 0.245) in the first 60 steps) | relocate_bottle fails with `moved` after `look pre-0` (about step 225), return via (0.50, 0.10, 0.30); search 1 binds (0.65, 0.245), yaw +90 (0.692), new place on the top | first step about 225 + return (about 300) = 500-560 steps, judged failed, with no close at the old position; declared about 1250-1350 (0008: 1450) | if the look sees nothing at all: the grasp closes on air, the reading 0.05 is now "missed"; retry look; failed as in 0008 but without the lift |
| the bottle already on the top | no skill; goal holds at observation 0; wb_finish sways joint 1 | monitor declares within about 60 steps | none expected |
| a thing on the top at the median | the place moves to a free grid point (`why` says the rule); place_tried holds | set-down elsewhere on the top | no free point: place_tried fails, still chosen (only candidate) |
| the scene puts something on the place during the carry | nothing looks at the place: `bottle-place-down-0` blocked higher; release on the thing | monitor bottle_lying cancel or a robot deviation | expected failure (no record) |
| a missed grasp | reading < 0.10: reopen, look, 8 mm lower if seen within 0.04; else failed, and the next search offers the other turn first | `retry_xy` in the record | none expected |
| ordering `neutral` | one candidate: the same | the same | none |

## Monitors
- **Both monitors.** `max_requests` 225: no `missing_input` before step 4480. Refuted by an invalid check before the declaration.
- **Bottle.** No new events; the look runs between control steps, so nothing changes in monitors.jsonl.
