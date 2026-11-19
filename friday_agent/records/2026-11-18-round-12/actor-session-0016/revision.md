# Revision (session 0016)

Evidence is cited as task, episode, step, value or frame (check code). Control steps are the record's. `steps_used` (the account's "step") is control step + 10 (0072: invalidation "step 347" for the retry look after the move that ended at control step 337).
Every change is a **hypothesis** until a run shows it. "[execution]" marks a change in how a skill is executed.

## The runs against the predictions and the requirements (verified unless marked)

**Drawer (session 0015 hand-over, 0056-0063, compact evidence)**
- **As predicted:**
  - 0058 (quiet) declared at 1450 (predicted 1450-1470).
  - 0057 at 3110 (0050/0051-like); 0063 at 3070 (bottle_gone_from_place at 1060, predicted 3110 ± 30: 10 steps early).
  - 0062 (two bottles) at 2510 (predicted 2470-2490 ± 30).
- **0053-like, as predicted (A20, A17):**
  - 0056: `bottle_left_open_hand` cancel at 240; look `cancel-bottle-near-0` saw the bound bottle (0.4598, -0.0468) at (0.6498, 0.2449); no close.
  - 0059: cancel at 260.
  - 0061: the pre-close look at 274 stopped the close first; the monitor's cancel came at 280.
  - Then grasp and pull; declared at 1110/1150/1170 (predicted 1150-1180). Accounts: complete, grasp_valid_at_close "held".
- **0060: the account is wrong about requirement 1.**
  - The other bottle went (0.5608, 0.3545) → (0.7596, 0.3534). The monitor reported `bottle_displaced` at 280, which needs 2 checks every 20 steps, so it was first seen there at 260. It raised no cancel (hand far: as A20 intended).
  - The program, at observation 2 (step 847), called it "robot (hand 0.1152 m)": the later carry to (0.61, 0.25) passed 0.115 m from the old spot, and a bottle had been held since the previous observation (A22).
  - Step judged deviated, revision 1, account no_unintended_effect "violated", task "incomplete", revision request. The declaration at 1450 was as predicted.
  - What it concerns: the state judgement (who moved the bottle), not perception or execution. → A27.

**Bottle (session 0015 hand-over, 0029-0038, 0064-0073)**
- **As predicted:**
  - Quiet 0029, 0033, 0064, 0069: declared at 770.
  - Bowl moved by the scene (0032, 0035, 0068, 0073): event, no cancel, declared at 770; 0073 account "by the scene: 1".
  - Bound bottle moved during the descent: cancels at 240 (0030, 0034, 0036), at 260 (0031, 0037, 0038, 0065-0067) or at 280 (0070, 0071). Each was confirmed by a look or came after the pre-close look had already stopped the skill (0065-0067 at control step 256; 0070/0071 at 271). No close. Declared at 1270-1330 (predicted 1300-1350).
  - interruptions_verified "held" in every run; no cancel in a still scene.
- **0072: requirement not met** ("respond before closing at the invalid target"; "insufficient evidence ... not as established truth").
  - Observed:
    - Pre-grasp look at 224: the bottle at the binding (0.4535, -0.036).
    - Eye-in-hand: the cork between the fingers at 249 (49QM) and at 260 (G2ZS); nothing between them at 271 (P4G3).
    - Agentview: the bottle under the hand at 260 (8V3W); at 271 hidden behind the arm (overlay 84B6: 5 masks, best 0.0166).
  - Program: at-move 250-271 (`controller_failed`, reached within 0.0052). `look pre-close-0 {'ok': True, 'near': None, 'elsewhere': [], 'moved': False, 'low_near': False}`, so the close was sent at 272 and read 0.05. Then reopen, up, `look retry` moved (0.3547, -0.0397), `closed_at_invalid`.
  - Monitor: checks at 280 and 300 "unknown" (no feature.bottle candidate ≥ 0.3); no event.
  - Model: step 597 failed (completion fails: "did not set the bottle down"); search 1 rebinds at (0.3539, -0.0398); as_predicted at 1410; declared at 1410. Account: grasp_valid_at_close "violated", task "incomplete".
  - Rests on: an unnamed assumption of the shared package that a look seeing nothing leaves the grasp valid (A25). The session-0015 prediction "if both miss it, as 0053" covered only a move *during* the close. This move came before the close and was invisible to agentview.

## Shared package `standing_bottle_relocation`

### Retained
- Entry `relocate_bottle`: roles, parameters, conditions, effects and tolerances unchanged. A1-A16, A21, A23; bottle 0069/0073 and drawer 0058 as_predicted.
- `relocate_candidates`, `relocate_reachable`, `relocate_place_*`, `relocate_carry_clear`, `relocate_upright`, `relocate_predict*`, `relocate_completion` (A21; 0072 step 597 and 0070 step 572 fail as wanted), `relocate_deviation`. Evidence: the 28 runs above.
- `approach_move`, `move`, `summarize`, `cancel_reason`, `gripper_cmd`. A14/A18: 0030-0038 and 0065-0071 cancels, all confirmed by the look.
- `set_down_*`, `release_and_clear`, `put_back`, `return_to_start`, `carry_plan`, `best_yaw`, `yaw_margin`, `ik_*`, `bottle_view`, `bottle_list`, `relocation_facts`, `interrupt_account`, `invalidation_lines`, `rec_invalidation`, `reloc_text`. Evidence: declarations at 770/1450 unchanged in kind.

### Generalized
- `look_bound`: `elsewhere` = standing spots ≥ 0.06 m away that no other known bottle stands at (`STATE["look_known"]`). The rest go to `known_elsewhere`, and `moved` reads only `elsewhere` (A28).
  - Evidence: the drawer 0056/0059/0061 elsewhere lists held the unmoved other bottle (0.558-0.5608, 0.35).
  - Bottle task: no other bottle is known, so its looks are unchanged.
- `relocate_bottle` **[execution]**: the close needs gate verdict `present`. On `unverified`: rise, `relook`, a second descent only on `present`, then `pre-close-again`. Otherwise no close, result `unverified` (A25). Also a `carry-start` look after lift2, a sighting with no control step (A27).
  - Evidence: bottle 0072 control step 271, look all-empty, close at 272 read 0.05.
- `relocate_execute` **[execution]**: sets `STATE["look_known"]` from `bottles`. A result `unverified` drops the relocation (like moved) and returns failed `grasp_unverified` (A25, A28).
- `attribute_move`: a thing a look of the program saw at its new spot (and not at the old one), while the hand path up to that look stayed ≥ 0.20 m from both spots, is "scene", with `STATE["attrib_note"]` naming the look (A27).
  - Evidence: drawer 0060 (monitor `bottle_displaced` at 280, first seen at the new spot by 260; the hand was at the bound bottle; called "robot" at step 847).
- `compute_changes`: writes `seen_at` into a moved entry (A27).
- `look_bottles`: records a sighting (A27).
- `record_invalidation`: `kind` moved | unverified (A25). `invalidation_followup`: for unverified, whether the bottle stood at the binding after all (A25). `invalidation_short`: the unverified wording.
- `grasp_account`: a close counts as verified only after a `present` gate; a close without one is "violated"; withheld closes are listed apart (A25). Evidence: the 0072 text "pre-close look saw the bound bottle at 1" of 2 closes.
- Entry `relocate_bottle` (declaration): `does`, the gate's progress watch, the scope of `relocated`. Support gains bottle 0029-0073 and drawer 0057/0058/0060/0062/0063; counterexamples gain the 15 first relocations the scene defeated (bottle 0030-0038, 0065-0067, 0070-0072; drawer 0056/0059/0061).

### Replaced
- The pre-close `look_bound` whose "not moved" let the close go: it could not stay because "not moved" included "nothing seen at all" (0072 step 271). It is replaced by `grasp_gate`, in which absence of evidence is `unverified`.

### Added
- `grasp_gate`, `gate_summary`: the three-valued judgement of the grasp's condition (A25).
- `look_hand`: the bottle prompt in `robot0_eye_in_hand`, points in robot_base (A26). Evidence of need: 0072 frames P4G3/G2ZS show what agentview could not (84B6). Hypothesis that SAM3 finds the cork and neck there.
- `record_sighting`, `sighting_before` (A27).
- Constants GRASP_UNVERIFIED, HAND_CAM, HAND_LOOK_MIN 0.15, HAND_LOOK_POINTS 60, HAND_NEAR 0.04, HAND_REACH_DZ 0.04, HAND_AWAY_Z90 0.09, SIGHT_Z10 0.06, SIGHT_HAND_R 0.05. STATE keys look_known, sightings, gates, attrib_note.

## What belongs to task `drawer` alone
- `failed_places`: `grasp_unverified` does not demote a place (A29). The places list is this task's.
- `change_text`: shows `seen_at` (A27), in its account.
- `skill_model.json`: the `changes` text names the sighting rule.
- Unchanged: `monitor.py` / `monitor_spec.json`. `bottle_left_open_hand` was right in 0056/0059/0061, and the no-cancel `bottle_displaced` in 0060 too. Also observe, the hooks, grasp_handle, pull_drawer, finish, conclude (it reads the package's accounts).

## What belongs to task `bottle` alone
- `skill_model.json`: the `changes` text names the sighting rule.
- Unchanged: `monitor.py` / `monitor_spec.json`. Every cancel was confirmed (A18), and the bowl events raised no cancel. Its 20-step checks cannot cover 0072's 11-step window (260 → 271 → close at 272); the program's gate is what can. Also observe, the cabinet top, the hooks, `wb_finish`, conclude.

## Missing interface
- A program cannot read a monitor's deviation events that came **without** a cancel. Drawer 0060: the monitor saw `bottle_displaced` at 280 with the hand far from it; the program had to re-derive who moved the bottle from its own looks (A27).
  - Smallest general extension: a read-only tool that returns the monitor judgements recorded since a given control step (step, events, no request), callable outside `execute`.
  - What is handed over works without it.

## Predicted changes in a run (hypotheses)
- Bottle 0072-like: the gate `pre-close-0` is `moved` (hand camera elsewhere) or `unverified` → `relook-0` → no `bottle-grip-0` close. The step fails about 560-620 (`grasp_invalid` or `grasp_unverified`), it rebinds, and the run is declared about 1350-1420. grasp_valid_at_close "held"; task "complete".
- Drawer 0060-like: `changes` "scene" with `seen_at` naming `pre-close-0` or `carry-start`; relocate as_predicted; no revision; declared 1450; account "complete".
- Every recorded still start: gate `present` by agentview (no hand-camera call); the same steps and declarations as before.
