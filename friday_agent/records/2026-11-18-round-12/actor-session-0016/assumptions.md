# Assumptions of the hand-over (session 0016)

Read against the runs of the session-0015 hand-over: drawer 0056-0063 (compact), bottle 0029-0038 and 0064-0073 (0069, 0072, 0073 exported).
**verified** = a record shows it (named); **hypothesis** = the records agree, none shows it. A1-A16 as in session 0015.

## Earlier assumptions against the new runs (status only)
- **A1, A2, A5, A6, A8, A9, A11-A13.** Confirmed again. **verified**: quiet bottle 0029/0033/0064/0069 declared at 770. Drawer 0058 at 1450, 0057 at 3110, 0063 at 3070, 0062 at 2510 (compact).
- **A10/A16 (the scene's bowl move is not a deviation).** Confirmed. **verified**: bottle 0073 `bowl_moved` at 300, no cancel; account "by the scene: 1"; as_predicted; declared at 770. Also 0068 (280) and 0032/0035.
- **A14/A18 (a cancel at the first sighting, then a look).** Confirmed. **verified**: cancels at 240 (0030, 0034, 0036), at 260 (0031, 0037, 0038, 0065-0067) and at 280 (0070, 0071). Each was followed by a look that saw the bottle elsewhere, or came after the pre-close look had already stopped the skill. No close. interruptions_verified "held" in all 28 runs. No cancel in a still scene.
- **A17 (look right before the close).** Confirmed when the moved bottle was **visible**. **verified**: bottle 0065-0067 (invalidation at step 266 of the episode count = control step 256), 0070/0071 (control 271), drawer 0061 (274): "the close was not sent". **Contradicted** when nothing was visible: see A25.
- **A20 (drawer `bottle_left_open_hand`).** Confirmed. **verified**: 0056 at 240, 0059 at 260, 0061 at 280. Each time: one cancel, relocate failed, then grasp and pull, declared at 1110/1150/1170, account "complete". No false event in 0057, 0058, 0060, 0062 or 0063.
- **A21 (completion only for this execution's set-down).** Confirmed. **verified**: bottle 0072 step 597 and 0070 step 572: completion fails.
- **A23 (the account says when a close was invalid).** Confirmed. **verified**: 0072 account grasp_valid_at_close "violated" ("close at [0.4535, -0.036] read 0.05: the bottle had left ([[0.3547, -0.0397]])"), task "incomplete".
- **A24 (low masks count as "something there").** Open. Every still-scene close in the 28 runs was preceded by a look that saw the bound bottle (accounts: "closes N (pre-close look saw the bound bottle at N)"), and none relied on low masks.
- **A22 (a long move is the robot's after a hold).** Contradicted: see A27.
- **A19 (grip_held_min).** Not exercised: in 0072 no upright bottle was seen elsewhere after the close.

## A25. A look that sees nothing near the binding and nothing elsewhere means the grasp is still valid — CONTRADICTED
- **What is assumed.** `look_bound` returns `moved` only when a standing bottle is seen elsewhere. A look with no evidence at all lets the close go on.
- **Where.** Package `relocate_bottle` (shared by both tasks): the `pre-close-<n>` look, then `gripper_cmd(close)`.
- **What follows.** **verified**, bottle 0072:
  - Eye-in-hand frames: 49QM (step 249) and G2ZS (step 260) show the cork between the fingers; P4G3 (step 271) shows nothing between them and the bottle as a dark shape at the lower left.
  - Agentview: 8V3W (step 260) shows the bottle under the hand. At step 271 (overlay 84B6) it is hidden behind the arm; the 5 masks scored at most 0.0166, so `look_bottles` kept none.
  - stdout: `look pre-close-0 {'ok': True, 'near': None, 'elsewhere': [], 'moved': False, 'low_near': False}`. The close followed at 272 and read 0.05. `look retry` then saw the bottle at (0.3547, -0.0397).
  - The monitor's checks at 280 and 300 were "unknown" with no feature.bottle candidate; it raised no event.
  - An old successful check stood in for a new one, and missing evidence was taken as established truth.
- **Revision.** [execution, shared] `grasp_gate` gives a verdict:
  - `present`: positive evidence at the binding (agentview `near`, `other_near` or `low_near`, or the hand camera, A26). Only this verdict sends the close.
  - `moved`: no evidence near, and a standing bottle at a new spot (A28).
  - `unverified`: neither.
  - On `unverified`: rise to the pre-grasp height, gate again (`relook`); if `present`, descend once more and gate again (`pre-close-again`). Any other final verdict: no close, rise, and execute returns `failed` with `grasp_unverified` (or `grasp_invalid`).
- **Prediction.** Right: in a 0072-like run, stdout has `gate pre-close-0 ... 'verdict': 'moved'` (the hand camera sees the bottle elsewhere) or `'unverified'`, then `gate relook-0`, and no `gripper bottle-grip-0`. The step fails at about 560-620, the search rebinds, and the run is declared at about 1350-1420. grasp_valid_at_close is "held". Wrong: a close follows a gate whose verdict is not `present`, or a still-scene gate is `unverified` (watch whether the next observation finds the bottle at the binding).

## A26. The hand camera sees the bound bottle at the grasp pose and from the pre-grasp height (NEW, hypothesis)
- **What is assumed.** `segment_text("robot0_eye_in_hand", "wine bottle")` returns a mask of the cork and neck (score >= 0.15, >= 60 points). `mask_to_point_cloud` puts its median, in the robot frame, within 0.04 m of the binding, with z90 >= z_grip - 0.04. A bottle seen 0.06 m or more away (score >= 0.30, z90 >= 0.09) is elsewhere.
- **Where.** Package `look_hand`, called by `grasp_gate` only when agentview gives no evidence near the binding.
- **What follows.** **verified** only that the image shows it (49QM, G2ZS; P4G3 after the move). No record segments this camera (task.md: both cameras are supported, with points in the robot frame).
- **Revision.** New. It is never used to call a bottle present when agentview saw it elsewhere.
- **Prediction.** Right: in an occluded still scene, `look hand-...` has `near` with d < 0.02 and the close follows. Wrong: d > 0.04 for a bottle under the fingers (a frame or bias error), or a `near` on the fingers (score >= 0.15 with nothing there). Either shows in stdout `look hand-...` and in the overlay of that call.

## A27. A thing seen at its new spot by a look of the program before the hand came near it was moved by the scene — NEW (drawer 0060)
- **What is assumed.** `attribute_move` had only the whole hand path between two observations. A move the scene made before the carry was blamed on the carry that passed later (A22: "held since the previous observation").
- **Where.** Package `attribute_move` (both tasks' `changes`), read by `relocate_deviation` and both accounts.
- **What follows.** **verified**, drawer 0060:
  - The other bottle moved from (0.5608, 0.3545) to (0.7596, 0.3534). The monitor reported `bottle_displaced` at 280 (2 checks, every 20 steps: first seen there by 260) without a cancel; the hand was then at the bound bottle (0.4712, -0.0499).
  - The program said "robot (hand 0.1152 m)": the later carry to (0.61, 0.25) passed within 0.12 m of the old spot.
  - Results: step judged deviated, revision 1, account no_unintended_effect "violated", task "incomplete", although the run was declared at 1450.
- **Revision.** [state interpretation, shared] Every look of the program records a sighting: its tag, the standing on-table things not at the hand, and the hand path so far. A thing first sighted at its new spot (and not at its old one), while the path up to that look never came within 0.20 m of either spot, is "scene".
- **Prediction.** Right: in a 0060-like run, `changes` has `by 'scene'` with `seen_at` naming the look, relocate_bottle is as_predicted, there is no revision, the account says "complete", and declaration comes at about 1450. Wrong: a push by the hand called "scene" (a sighting can only show a spot reached before the hand came near).

## A28. In a look, "moved" needs a standing thing at a spot no other known bottle stands at — NEW
- **What is assumed.** `look_bound` called a binding moved when any standing thing stood 0.06 m or more away. In the drawer task the other bottle is always such a thing: the "elsewhere" lists of 0056, 0059 and 0061 hold (0.558, 0.35) or (0.5608, 0.3546), the unmoved other bottle (**verified**).
- **Where.** Package `look_bound` (every look), and `relocate_execute`, which passes the other bottles of `bottles` as `STATE["look_known"]`.
- **Revision.** `moved` = no evidence near, and a standing thing at least 0.06 m away that is not within 0.04 m of a known bottle. The bottle task has none known, so its looks are unchanged.
- **Prediction.** Right: 0053/0056-like drawer runs are still "moved" (the bound bottle stands at a new spot). Wrong: a drawer bottle that left to the other bottle's spot.

## A29. After a withheld close the unchanged planner rebinds from the newest observation (composition)
- **What is assumed.** A step that ends `failed` (`grasp_unverified` / `grasp_invalid`) is judged failed. The next search binds relocate_bottle to the bottle where `observe` sees it. The revision bound (2) leaves room for one more failure.
- **Where.** The planner; package `relocate_candidates` (the other turn first after a failure at the same spot).
- **What follows.** **verified**: bottle 0072 search 1 (step 597) rebinds at (0.3539, -0.0398), as_predicted at 1410. 0070 search 1 rebinds at (0.57, 0.2452). Drawer 0061: grasp_handle, then pull.
- **Revision.** The drawer's `failed_places` does not demote a place for `grasp_unverified` (as for grasp_invalid).
- **Prediction.** Right: one revision per withheld close and no `reached bound`. Wrong: three withheld closes in one run (planner ends, account recover_not_stop "violated").
