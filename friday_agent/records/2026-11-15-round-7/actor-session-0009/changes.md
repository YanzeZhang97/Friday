# Changes against the hand-over that ran 0032–0037

The evidence is in `diagnosis.md`. What each change is expected to do is a **hypothesis** until a run shows it.

## Model (`skill_model.json`, the model functions of `program.py`)

### S1. New fact `changes`; deviations only for changes attributed to the robot (D4, D5)

**What.**
- `observe` compares `bottles` with those of the last observation that answered (same posture within 0.03 m = unchanged).
- Relocations started in between explain their origin and their place.
- The remaining "gone" and "new" are paired nearest first, within 0.60 m.
- Each change is `robot` when the hand positions read in between pass within `ATTRIB_R` = 0.20 m of where the thing stood before, else `scene`. A thing that appeared from nowhere is judged by where it stands now.
- `relocate_deviation` and `handle_deviation` now return only `robot` changes. "Gone" is new among them.
- `read_state` keeps every position it reads. This is bookkeeping only; no motion changes.

**Evidence.** 0034 step 349 and 0037 step 1198: the hand was at least 0.26 m from where the bottle stood (frames 9XR3/DKLZ, VJQS/QKSK).

**Expected.** In 0034/0037-like runs `grasp_handle` is judged `as_predicted`, and the observation shows a `moved … by scene` entry. A topple near the hand (as in 0021) is still a deviation.

### S2. Bottle region widened: x 0.30–0.85 → 0.20–1.10, y −0.35..0.45 → −0.60..0.60 (D5)

**Evidence.** 0033 `program-result.json` line 3185 (x50 0.8717 skipped); 0036 observation 2.

**Expected.** In 0033/0036-like runs `bottles` lists the bottle at about (0.86, 0.05–0.10), and `changes` shows it `moved … by scene`.

### S3. `past()`: a step is bad only if its execution failed or was cancelled, or it was judged `failed` (D3)

**Evidence.** 0034 search 2.

**Expected.** After a held grasp judged `deviated`, only `first` is offered for a closed drawer, and no widened search follows.

### S4. `moved` lists only the relocation origins that are empty now (D1)

**What.** It was latched. Origins within 0.03 m of an earlier one count once.

**Evidence.** 0037 search 2.

**Expected.** A bottle the scene puts on an emptied origin gets a `relocate_bottle` candidate.

### S5. New effect `hand_released` of `relocate_bottle` (D2)

**What.**
- `holding_handle` false, predicted only when it was true.
- `ee` back at the start pose, tolerance 0.03 m.
- It is needed by `grasp_handle.hand_free` and `pull_drawer.holding`.
- The `does` text says the skill lets go of the bar.

**Support.** 0034 step 1503; 0035/0036/0037 step 852 (EE within 0.6 mm of the start).

**Expected.** From a held bar with a bottle in the path, the planner chooses `relocate_bottle -> grasp_handle -> pull_drawer`. There is no revision after the relocation.

### S6. `carry_clear` returns `holds` for a raised carry, citing 0022 and 0023 (previous/diagnosis.md 1b)

**What.** It was `unknown`, with the scope "never run". That scope was stale.

**Expected.** A raised-carry candidate is no longer lowered to 1 − r/2.

### S7. `conclude` named in the declaration (required)

**What it returns.**
- `task`.
- Three requirements:
  - `no_unintended_effect`, from the robot-attributed changes, a lost bottle, or unanswered segmentation;
  - `stable_relocation`;
  - `recover_not_stop`, which is violated when the planner ended without the goal with 300 or more steps left.
- A `revision_request` when the goal was not observed or a robot change occurred.

It calls no tool.

### Support and counterexamples brought up to date (D6)

- **Records added.**
  - Every condition and effect gets one entry per record of 0032–0037 in which it was judged and held, or was confirmed.
  - The two first grasps judged `deviated` (0034 step 349, 0037 step 1198) are entered as support, with a note: their effects were confirmed and the deviation was the scene's.
- **No new counterexample.**
- **Expected.** At step 0 of start 2 the estimate is about 0.60 (was 0.4878), so there is no widened search there.
- **New and descriptive text.**
  - The facts `changes` and `moved` (new meaning).
  - The role text of `bottle`.
  - The `variant` parameter.

## Execution (`execute`, `finish`)

**No change of any motion.**
- D7 (the slow wrist turn when relocating from the bar) caused no failure.
- Changing it would be untested.
- The only execution-side change is bookkeeping: `read_state` logs positions (S1), and `relocate_execute` records the observation index of each relocation (`obs`).

## Monitor (`monitor.py`, `monitor_spec.json`)

**`monitor.py`: no change.** Every event in 0032–0037 was a true report, and every cancel was the stall at the drawer's stop.

**Declaration.**
- `api_and_code_versions.friday_agent` 0.10.0 → 0.12.0, the version the guides now describe.
- `evidence_refs` add the monitors.jsonl of 0032–0037.
- Nothing else changed.

**Expected.** The same judgements as in 0032–0037 on like starts.
