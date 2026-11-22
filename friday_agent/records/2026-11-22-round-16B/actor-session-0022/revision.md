# Revision (session 0020)

Evidence names a record as task episode step value. Every predicted effect is a **hypothesis** until a run shows it (assumptions.md).

## Diagnosis of the runs of my 0019 hand-over (what did not meet what is required)
- **drawer 0203, bottle 0207 (framework as it is now).** Observed by the checking planner's answers at step 668 / 650: `bottle-place-high` ×2 and `bottle-back` ×2, all `unknown`/`timeout`. This came after a carry that was validated (482: 9.3 s; 447: 10.15 s) and executed.
  - What the program did: `set_down_*` returned no path and `put_back` ended `held`. The skill returned failed `bottle_held`.
  - What the planner did: no candidate (bottle in the hand), "no sequence", program end.
  - What the monitor did: 33/32 checks, no event.
  - What it violated: the episode ended with the bottle in the hand (account `safe_stop` and `stable_relocation` violated, `recover_not_stop` violated).
  - The unnamed assumption it rests on: A50 (a checked way down at the place is answered).
- **drawer 0163, 0179.** Every carried request was `timeout` from step 483 on, also at the validations (978, 2016). Three retrace put-backs, then the revision bound with the bottle standing at its origin. A safe stop, not a recovery (A52). The account said `stable_relocation` unknown.
- **drawer 0162/0177/0188, bottle 0167/0206.** The second relocation placed the bottle (completion holds) but `placed` was contradicted, so the step was judged failed. In the drawer runs that spent revision 2. The cause was the fact itself (A51).

## Shared package
### Retained
- `relocate_bottle` approach, gates, lift, place recheck, checked carry, `put_back`, `retrace_down`, `return_to_start`. A38/A46/A47 were confirmed: drawer 0161/0186 (recheck), bottle 0204 447-530 (retrace), drawer 0203 (no grasp with the bottle held).
- `free_move` second request with `absent` (A45). It was never answered in any record, and it stays at the cost of wall clock only.
- `relocate_candidates`, `place_pool`, `relocate_validate` (validation logic), `relocate_completion`, `grasp_account`, `interrupt_account`, `safe_stop_account`, `pool_account`.
- Entry `relocate_bottle`: roles, parameters, conditions and effects are unchanged.

### Generalized
- `origin_free` → `footprint_check(x, y, surface, hand_z, inner_min, outer_r)` (A53). It does the same at the origin (1 cell, 0.035 m; **verified** free in 0204/0206) and now also serves a place.
- `set_down_level(..., at_place)` and `set_down_raised` (**execution**): an unanswered `bottle-place-high` at the place is followed by `place_descend` (A50; 0203 step 668, 0207 step 650). A refusal, a cancel or a short end is never followed by it, and the release rules are unchanged.
- `relocate_bottle` (**execution**): a set-down that ended `lost`/`ended` is not followed by `put_back`.
- `free_move`: `STATE["last_move"]["any_refused"]`.
- `relocate_validate`: also keeps what it said of the descent (`STATE["validated_places"]`); its verdict is unchanged.
- `relocation_facts` (model, fact `placed` of both tasks): only the places of relocations whose result was `placed` (A51; 0206 step 1730, the bottle 0.0446 m from the put-back's place; 0162 step 2129). `relocate_execute` writes each relocation's result.
- `held_account`: also lists every `place_descent`.
- Entry `relocate_bottle`: `does`, one progress check (`place_descent`) and one counterexample of `placed_upright` (the five runs above).

### Replaced
- Nothing.

### Added
- `place_descend` (**execution**, A50). One straight move down over the place, sent after an unanswered checked way down, only with all of these:
  - the hand within 0.02 m of the place's vertical;
  - the search's validation of this place with its descent validated (0203: 2.75 s; 0207: 1.45 s);
  - a fresh frame showing the footprint free (≥ 3 cells seen within 0.035 m, < 3 occupied within 0.055 m).
- `validated_descent` (A50): reads `STATE["validated_places"]`.

## Task drawer: what belongs to this task alone
- `program.py`: `observe`, `grasp_handle`/`pull_drawer` and their candidates, conditions, checks and executions, `task_*` callbacks, `conclude`. These are the drawer's handle and drawer geometry, which the bottle task does not have. Changed: `conclude` counts a last put-back that the last observation sees standing at its origin as stable (A52; 0163 said unknown).
- `skill_model.json`: the fact text of `placed` (A51). `monitor.py` / `monitor_spec.json`: unchanged. The O/P/Q runs showed no false event: declared 1610-4170 with `pull_stalled` only.

## Task bottle: what belongs to this task alone
- `program.py`: `observe` (wine bottle, cabinet top, others), `goal_check`, `task_*` callbacks (the top as the place region), `wb_finish`, `conclude`. The goal and the place region are this task's. Changed: the evidence text of `placed`.
- `skill_model.json`: the fact text of `placed`. `monitor.py` / `monitor_spec.json`: unchanged (declared at 990/1570/1730 in e7a8a064/2720c472).

## Missing interface
- **What cannot be done.** I cannot check a given short path (a vertical descent of 0.03-0.12 m with a carried cylinder) against the current scene when the planner's search gives no answer. `plan_motion` only searches. In 0203/0207 four searches timed out, and the only check left to the program is its own cell count of the footprint.
- **Smallest general extension.** A check-only call, e.g. `check_motion(goal, carried, absent, path="linear")`. It answers validated/refused for the straight joint- or Cartesian-space segment from the present state, against the same scene and with the same carried spheres, without a search.
