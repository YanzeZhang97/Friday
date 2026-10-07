# Task 1 report: viewpoint geometry (pure)

**STATUS: DONE_WITH_CONCERNS** (all five tests pass; one sign defect in the brief's `hand_pose_from_camera` was found and fixed, see "Deviation 2" and "Concerns")

## Files created (no other file edited; no git used; no subagents)

- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/observe.py` (118 lines)
- `/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_observe.py` (76 lines)

Running pytest only refreshed the pre-existing `pilot/.pytest_cache` and `__pycache__` directories. A `find -newer` audit of `pilot/` and `docs/` shows exactly the two files above.

## Test commands and results

All run from the repo root through the wrapper.

| Step | Command | Result |
| --- | --- | --- |
| 2 (red, before the module existed) | `pilot/run.sh pytest tests/test_observe.py -q` | `5 failed in 0.11s`, every failure `ModuleNotFoundError: No module named 'cap_pilot.observe'` |
| 4 (brief's code verbatim) | same | `1 failed, 4 passed in 0.19s`; the failure is the roll-direction assertion of `test_hand_pose_round_trips_through_the_wrist_mount_and_roll_turns_about_the_viewing_axis` |
| 4 (after the one-line fix) | same | `5 passed in 0.14s` |
| final confirmation after the snapshot | same | `5 passed in 0.14s` |
| regression, whole non-slow suite | `pilot/run.sh pytest tests -q` | `156 passed, 48 skipped, 5 warnings in 26.24s` (the skips are the `PILOT_SLOW` simulator tests) |

## Snapshot

`bash .superpowers/sdd/2026-10-01-observe-subtask/snap.sh task1` printed:
`/data/home/yanzezhang/Documents/RoboticAgent/Friday/.superpowers/sdd/2026-10-01-observe-subtask/snapshots/task1`

`diff -rqN snapshots/base snapshots/task1` lists exactly `pilot/cap_pilot/observe.py` and `pilot/tests/test_observe.py`. The snapshot copies are byte-identical to the working files. The brief's "message" argument does not exist in `snap.sh` (it takes a label), so I used the label `task1` as instructed.

## Self-review

### Transcription check

I extracted the two ```python blocks from the brief and diffed them against the files I wrote. There are exactly three differences, listed below. The test file is otherwise byte-identical to the brief, and the module is identical except for the roll line.

**Deviation 1 (cosmetic).** The first line of each block, `# pilot/cap_pilot/observe.py` and `# pilot/tests/test_observe.py`, is the plan's file label. I did not copy it. No other file in the codebase starts with such a marker, and all modules start with their docstring.

**Deviation 2 (a defect of the brief, fixed).** `hand_pose_from_camera` in the brief fails its own last-but-one assertion.
- **Test expectation.** The test requires `roll_deg=+90` to turn the hand by +90 deg about the viewing direction. That direction is the hand's z, the approach axis. The test comment says so ("... and turns the hand by +90 deg about it"), and the docstring reads "after rolling the camera about its viewing axis by roll_deg".
- **What the code does.** It right-multiplies `Rz(+roll)`, a rotation about the camera's own +z axis. A MuJoCo camera looks along its **-z**, so +z points opposite to the viewing direction. Positive roll therefore turned the hand by **-roll** about the viewing direction.
- **Evidence.** A probe measured -45 and -90 deg for rolls of +45 and +90. The test's actual cross product was exactly -(hand z).
- **Origin.** The code comment "the viewing axis is the camera's z (looking along -z)" ignores the sign of the axis.
- **Fix.** One sign: `Rot.from_euler("z", -np.radians(roll_deg))`, with the inline comment reworded to say why. I corrected the code and not the test, because the test is the statement of intent and a right-handed roll about the viewing direction is the natural meaning of `roll_deg`.
- **After the fix.** The probe shows +45 / +90 / -90 giving +45 / +90 / -90 deg about the viewing direction, with the hand z equal to the viewing direction and the camera position fixed.
- **Downstream impact.**
  - `ROLLS_DEG = (0, 45, -45, 90, -90, 180)` is symmetric under sign, so availability of a view cannot change.
  - Only the order in which +/-45 and +/-90 are tried, and the sign of the `roll_deg` recorded by Task 3's `reachability`, depend on the convention.
  - I grepped the spec and the plan: no other test or code depends on the sign of a non-zero roll. Task 3's slow test asserts `roll_deg == 0.0`, and the synthetic records in Tasks 4 and 6 use `0.0`.
- **Alternative.** If you prefer the brief's original code, flip the test instead. Change `quat_to_rot(hq)[:, 2] * 1.0` to `* -1.0` and reword its comment to "-90 deg about the viewing direction (+90 about the camera's z)". Either way, the sign convention of `roll_deg` should be written down once.

### Independent checks (throwaway scripts in the scratchpad, nothing added to the repo)

- **Mount constants.** `WRIST_MOUNT` and `WRIST_FOVY` match robosuite's Panda XML (`ASPIRE/.../robosuite/models/assets/robots/panda/robot.xml`, line 238): `eye_in_hand`, pos `0.05 0 0`, quat `0 0.707108 0.707108 0`, fovy 75, on the `right_hand` body. The mount rotation sends the camera's -z to the hand's +z, which is what the approach-axis test relies on.
- **Quaternion helpers.** `rot_to_quat` and `quat_to_rot` are wxyz, unit norm, and round-trip on 200 random rotations.
- **Family views.** All seven are proper rotations that look at c, with the specified distance and elevation (checked with `atan2`). The horizon is level, and Ctop's image-up is along u. S90 and S-90 sit at +y and -y of c for u = -x.
- **Hand pose.** For all 7 family views times all 6 `ROLLS_DEG`: hand z equals the viewing direction, `camera_from_hand` returns the camera position, and the camera's world rotation relative to the unrolled one is `roll * f`.
- **`candidate_views`.** A randomized property check (random u, 2 to 5 random candidates, 4000 views) confirmed:
  - the chosen pair is the farthest apart;
  - the camera is on the perpendicular bisector of the pair and on the robot's side (along +u);
  - it looks at the midpoint at z = 0.47;
  - the tier distances are 0.35 and 0.22, the elevations 55 and 60, and the horizon is level.
- **Edge cases.** Mixed z handling, identical candidates falling back to S180 / C180, and the empty list all behave as described.

### Observations, not changed

- `rot_to_quat` / `quat_to_rot` duplicate in array form the helpers `scene.py` (`quat_wxyz_to_rot`, `rot_to_quat_wxyz`) and `kinematics.py` (`q_to_rot`, `rot_to_q`) already have. That is by the brief's interface, and it keeps `observe.py` free of simulator imports.
- `rot_to_quat` does not force w >= 0. q and -q are the same rotation, the test accepts both, and MuJoCo normalizes quaternions.
- In `candidate_views`, when the candidates' line is parallel to u the "robot side" rule is a tie (d . u = 0). The code breaks it deterministically by taking `-perp`.
- `WRIST_CAM`, `WRIST_FOVY`, `ROLLS_DEG`, `IK_POS_TOL`, `IK_ANG_TOL_DEG` and `TIER` are unused within Task 1. They are forward declarations for Tasks 3 and 6, as the brief and the pre-flight scan list.

## Concerns

1. **Roll sign (low severity, needs a ruling).** The convention is now "positive `roll_deg` = right-handed rotation about the viewing direction (the hand's z)", which differs from the brief's literal code. Please confirm it when reviewing, and make sure Task 3's reachability text and the results documentation describe `roll_deg` the same way.
