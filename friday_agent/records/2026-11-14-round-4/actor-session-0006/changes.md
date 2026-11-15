# Changes against my last hand-over

The program is now a skill model: `program.py` holds functions only, and `skill_model.json` declares them. The
monitor keeps its contract with two changes. The evidence is in `diagnosis.md`.

- **Verified** marks what a record shows.
- **Hypothesis** marks what only a run can show.

## What became of the last program

| last program (`previous/program.py`, `run()`) | now |
| --- | --- |
| `localize_handle`, `make_plan`, `bottle_plan`, `bottle_view` at the start | `observe`, after every skill. It returns the facts of `skill_model.json`: the closed reference set once from the first view; the opening, segmented or from the held travel; the bottle and whether it is in the swept volume; other things the bottle prompt returns |
| "if the bottle is in the sweep: `relocate_bottle` + `return_to_start`" | skill **`relocate_bottle`**. Chosen only when `bottle_in_sweep` is true. The place and the turn are chosen in `relocate_candidates`: first place clear of what is seen with IK answers, the records' place first, old yaw rule. Motions unchanged |
| `start_settle` + `grasp_first` | skill **`grasp_handle`**, variant `first`. Motions unchanged except P1 |
| `regrasp` inside the pull loop (only below 0.13) | skill **`grasp_handle`**, variant `regrasp`. The planner chooses it when the hand is free near the handle or the drawer is open ≥ 0.03. It aims at the handle as seen now (P4) |
| `pull_drawer` | skill **`pull_drawer`**. It can also be chosen again while the hand still holds the bar after a short pull. Changes P2, P3 |
| `release_and_retreat`, `verify_open`, `bottle_end_check`, `watch_for_monitor` | **`finish`**, run once when the goal holds. Motions unchanged; the release is skipped when no grasp happened |
| the `guard` against a bottle in the drawer path | condition `path_clear` (required, geometry) of `grasp_handle` and `pull_drawer`. The guard inside the pull stays for a bottle that is not seen |
| dropped | the re-grasp loop of `run()` (now the planner's choice); the fallback bottle position from the records |

Why release is not a skill:
- The planner searches 3 skills deep and executes at most 4. Relocate, grasp, pull and release would be 4, and
  no complete sequence would be found in the records' start.
- Every pull of the records ended with the same release.
- So the goal is the opening, and `finish` lets go. **Hypothesis**: the monitor still declares during the
  raise or the watch moves, as in 0009–0016.

## Changes of motion, each with its evidence

**P1. Plan shift threshold 1 cm → 2 mm** (`PLAN_SHIFT_MIN`).
- **Evidence (verified):** 0014/0017 differed by 4.1 mm and were not shifted. They had the only shallow grasp
  (+0.0007 against −0.0034/−0.0041) and the only pitch that did not converge (1.53°). See `diagnosis.md`
  explanation A.
- 0011 (Δ < 0.1 mm) keeps the episode-0001 numbers. Starts with Δ > 1 cm shift as before.
- **Rests on A**, which the records do not prove: 0007/0008 grasped much shallower and pitched fine.

**P2. After a pitch more than 1° from its target, pitched segments are commanded with the reached orientation.**
- **Evidence (verified):** in 0014 the joints settled 0.021 rad off the commanded q7, so no later move with
  that orientation could converge. Converged pitches ended 0.46–0.69° off.

**P3. A segment that ends not ok (timeout or monitor cancel) but reached its target y within 3 mm, gained ≥ 1 cm
and kept its reading does not end the pull.**
- After a cancel the bottle must also be seen clear of the path. At most 3 such continuations.
- **Evidence (verified):** 0014 segment 3 −0.0404 and 0017 −0.0395, both for target −0.0424. At the real stop
  the last segment ended 9.4–10 mm short (0009–0013, 0015, 0016), so those runs end where they did.

**P4. A re-grasp aims 6 mm past the handle as segmented now, and its last move is one try of 60 steps.**
- **Evidence (verified):** 0007's re-grasp aimed from plan + hand travel, 7.4 mm past a bar that had slipped,
  and pressed the drawer 8.7 mm back. **Never tried.**

**Opening while holding = EE y − bar y + opening at grasp − 0.0105 when pitched.**
- **Evidence (verified):** held minus segmented opening is 0.0102–0.0110 in all of 0009–0016 (0014: 0.115 →
  0.1045).

## Monitor (`monitor.py`)

**M1. `stall_guard_rel_m` 0.115 → 0.135** (declaration).
- **Evidence (verified):** 0014 step 1420 `pull_stalled` at 0.115 while the hand stood at its segment target.
  The real stalls came at 0.1569–0.1582 (seven runs).
- **Refuted by:** a run whose drawer stops between 0.12 and 0.135. The program then still stops on a short
  segment, but the monitor no longer cancels it.

**M2. `held` is not asked when the middle handle was first seen ≥ `open_min_m` ahead of the top handle and no
pulling check happened.**
- **Reason:** the planner may now choose no pull when the drawer is open at the start. The old rule would never
  declare such a start.
- **Never seen** in a record. **Refuted by:** a declaration with `held=open-at-start` in a run whose step-0 frame
  shows the middle drawer closed.

**Declaration:** `friday_agent` 0.8.0; sources of `stall_guard_rel_m` and `held_min_m` updated; `evidence_refs`
add 0009, 0014, 0017.

**Unchanged:** every other threshold, the features, the schedule, the bottle checks. They gave no false event in
nine runs, and the stall cancel at the stop held in seven.
