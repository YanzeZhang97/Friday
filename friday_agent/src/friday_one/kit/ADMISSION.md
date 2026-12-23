# The kit: why each function is admitted

The admission rule (design A §4.1, adopted by FRIDAY-1.0-DESIGN §6): (1) it could be written from the public tool
documentation alone, before any task was seen; (2) removing it makes a program longer, not less able; (3) it holds no
literal about the world (no object word, distance, angle, prompt, grasp or approach choice), only unit conversions and
constants of the API; (4) it is written new by the operator and derived from no earlier library, program or record.

Written on 2026-12-21 for Friday 1.0 from two sources: the public tool documentation the framework generates
(`friday_agent.api.public_api_documentation`) and upstream's data classes those tools return
(`cap_harness/contracts.py`, `errors.py`). Each line says: (1) the documentation it rests on; (2) what a program writes
in its place without it; (3) the literals it holds.

**What the writer opened, said plainly.** No earlier program, library, starter or example was opened while the kit
was written, or since: not `materials/starter-1/pick_place.py`, not any `program.py` of a campaign. Before writing it,
the writer read the investigation report `investigation/01-actor-harness.md` of the 1.0 design, whose section on the
starter lists the names of that file's functions (not their code). For the engineering of the forms the writer also
read the keys of one recorded hand-over (`handover.json`) and one recorded run summary of Friday-90, and, after the kit
was written, the shape of one recorded planner row. Nothing of these is in the kit.

**Overlap, declared.** The independent review of 2026-12-21 found that `kit_ended`, `kit_hand`, `kit_verdict` and
`kit_checked_path` / `kit_planned_path` correspond one to one to functions of `materials/starter-1/pick_place.py`
(the same result fields, the same validated-only rule; `kit_planned_path` also had the same planner literal, which is
now the caller's). These are four kinds of plumbing — how a tool call ended, where the hand is, a checked path, a
checked line — and they are the kinds the 0.54.0 study named, which the 0.54.0 starter also held. Two writers of
the same documentation write them alike; rule (4) holds here only as far as the statement above about what was opened.
For a comparison with the Starter variant, 1.0 carries the mechanism half of that variant's scaffold.

Every literal that is not an API constant is listed here so a reviewer can refuse it: the slerp guard `1e-9`
(numerical); `0.25`, `2.0`, `1.0` and `3` in the quaternion and matrix formulas (arithmetic); `KIT_NOTES_LIMIT = 200`
(a bound of the kit's own record); and the cuts of a message text at 200, 300 and 400 characters (`kit_ended`,
`kit_locate`, `kit_crop`). None is about the world. The API's own constants (`primary`, the limit of 8 targets of
`check_motion`) are named in their lines. `test_one_kit.py` holds the kit to this list.

## ended.py — how a tool call ended
- `kit_word`: (1) `ErrorCode`, `ExecutionStatus` are text enumerations; (2) a `str()` that gives the enum's name, not its value; (3) none.
- `kit_ended`: (1) the fields `ok`, `status`, `steps_executed`, `truncated`, `error.code/message/details`, `diagnostics["tracking"]` of the results the API documents ("one call is one action", "how a joint path is sent"); (2) a dozen guarded attribute reads per call site; (3) the API's code word `cancelled`.
- `kit_episode_over`: (1) "`truncated=True` says that the episode is over"; (2) one line; (3) none.
- `kit_verdict`: (1) `diagnostics["motion"]` / `["release"]` with `status` and `kind` of `plan_motion`, `check_motion`, `check_release`; (2) guarded mapping reads; (3) none (the part name is the caller's).

## vectors.py — arithmetic on lists
- `kit_vec`, `kit_add`, `kit_sub`, `kit_scale`, `kit_dot`, `kit_cross`, `kit_norm`, `kit_dist`, `kit_unit`, `kit_lerp`: (1) "no numpy import: array methods exist only on arrays a tool returned" (the language page); (2) the same loops in every program; (3) none.
- `kit_deg`, `kit_rad`: (1) angles are radians in the API; (2) `math.degrees`/`math.radians` calls; (3) unit conversion only.
- `kit_quat_unit`, `kit_quat_mul`, `kit_quat_conj`, `kit_quat_rotate`, `kit_quat_axis_angle`, `kit_quat_angle`, `kit_quat_slerp`, `kit_quat_matrix`, `kit_matrix_quat`, `kit_axes`: (1) `Pose.quaternion_wxyz` (unit, w first) and "the columns of its rotation matrix are the box's three axes" (`estimate_geometry`); (2) the standard quaternion formulas written again; (3) `1e-9` in `kit_quat_slerp` (numerical guard), nothing else.

## poses.py — poses as plain data
- `kit_parts`, `kit_pose`, `kit_pose_of`: (1) `Pose(position, quaternion_wxyz, frame)` is a data class a program may build; (2) conversions at each use; (3) none (the frame name is the caller's).
- `kit_apply`, `kit_express`, `kit_compose`, `kit_inverse`: (1) poses "in the base frame", camera poses, the box's pose "in the frame of the point cloud"; (2) rigid-transform arithmetic written again; (3) none.
- `kit_between`, `kit_line`, `kit_offset`: (1) "a straight piece in joint space is not a straight line of the hand" (`check_motion`); (2) interpolation and offset arithmetic; (3) none: the number of pieces and the offset are the caller's.

## robot.py — where the arm is, measured
- `kit_joints`, `kit_hand`, `kit_gripper`, `kit_base_frame`: (1) `get_robot_state` (per arm; "the arm of this robot is `primary`"); (2) indexing and conversion at each use; (3) the API's arm name `primary` as the default, as the tools have it.
- `kit_steps_left`: (1) `get_task_context` `metadata["episode_steps_remaining"]`; (2) a guarded read; (3) the API key.

## motion.py — checked motion
- `kit_send`: (1) "`trajectory` ... is sent with `execute_trajectory` ... at most once" for a `validated` verdict; (2) the check of the verdict and the call at each site; (3) the API's words `validated`, `motion`. It is kept as what its name says, a send of what a check validated: it sends nothing unvalidated, which is a policy, not an API rule (the API does not refuse an `unknown` verdict, which may be answered when asked again). Sending a path no check validated is the program's own call, made outside the kit. It never chooses a path.
- `kit_checked_path`: (1) `check_motion(path, arm, carried, absent)`; (2) check then `kit_send`; (3) none: the path, what is carried and what is absent are the caller's.
- `kit_planned_path`: (1) `plan_motion(goal, arm, strategy, carried, absent, hold_orientation)`; (2) the call and `kit_send`; (3) none: the strategy (which planner and solver; the API documents more than one) has no default and is the caller's, as are the goal and what is carried.
- `kit_line_path`: (1) `check_motion` takes "a list of at most 8 targets"; (2) `kit_line` and `Pose` construction; (3) the API's limit 8; the number of pieces is the caller's.

## locate.py — the locate chain
- `kit_masks`: (1) `SegmentationSet.segmentations` with `mask`, `score`, `label`, `box_xyxy`; (2) a loop at each site; (3) none.
- `kit_points`, `kit_box`: (1) `PointCloud.points` (N x 3, the cloud's frame) and `estimate_geometry` ("`extents` along the box's own axes"); (2) array reductions and pose conversion; (3) none.
- `kit_locate`: (1) `segment_text` → `mask_to_point_cloud` → `estimate_geometry`; (2) the chain written again, usually keeping only the first mask; it returns every mask it was asked for and says when more than one was given; (3) none: the camera, the prompt, the frame and how many masks are followed are the caller's, and it chooses no mask.
- `kit_crop`: (1) `crop_point_cloud(point_cloud, lower_xyz, upper_xyz)`; (2) a guarded call that keeps what the call raised, as `kit_locate` does; (3) the cut of the error text at 300 characters.

## claims.py — the forms the planner reads
- `kit_holds`, `kit_fails`, `kit_unknown`, `kit_judged`: (1) the planner's statuses `holds`, `fails`, `unknown` with `evidence` (the skill-model page); (2) a dictionary literal at each site; (3) the planner's words.
- `kit_fact`: (1) a fact as `{"value", "evidence"}`; (2) a literal; (3) none.
- `kit_done`, `kit_failed`, `kit_cancelled`, `kit_execution`: (1) `execute` returns `done`, `failed` or `cancelled` with a `reason` that `on_cancel` names; a cancelled call has the code `cancelled`; (2) the mapping from a result to a status at each site; (3) the planner's words; the cancel reason is the caller's.

## telemetry.py — the program's own record
- `KIT_NOTES`, `KIT_NOTES_LIMIT`, `kit_note`, `kit_notes`: (1) the program's own return value is recorded (the planner keeps a model's account); (2) a module-level list each program keeps; (3) `200`, the bound of the record (listed above).
- `kit_conclude`: (1) `conclude(facts, history, end)` returns `task` (`complete`, `incomplete`, `unknown`), `requirements`, `revision_request`, `evidence`; (2) a `conclude` of its own; (3) the planner's word `unknown`: it judges nothing.

## monitor.py, monitor_spec.json — a skeleton, documentation only
- `monitor` and its declaration: (1) the monitor interface (four arguments; `goal_status`, `progress_status`, `request`) and the declaration's fields; (2) nothing: it never runs. The Actor's monitor is mandatory and its own: `check` refuses a hand-over without both files and one whose `monitor.py` or `monitor_spec.json` is this skeleton unchanged. `doc monitor` shows it. (3) none: every name and number of the declaration is a placeholder.
