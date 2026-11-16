# Changes against the hand-over that ran 0038

The evidence is in `diagnosis.md`. What each change will do is a **hypothesis** until a run shows it.

## Model

### M1. The solver is asked again from other seeds (D1)

**What.** In `ik_joints`, a call seeded with the observed joints that returns no answer is asked again:
- first seeded with the start configuration;
- then unseeded.

Details:
- At most 24 such extra calls in an episode, to protect the 120 solver calls of the planning phase.
- Which seed answered is kept per pose, and the relocation binding's evidence names it (`neck IK seeds: …`).
- `reachable` (relocate_bottle, grasp_handle) and the `yaw` choice read the same cached answers.

**Evidence.**
- 0038 call 113 `ik_failed` and search 2 with no candidate.
- The same pose was answered from the start seed (0038 search 0, margin 0.539) and from another bar seed (0034 search 1, margin 0.557).

**Expected.** In a 0038-like run, search 2 at step 1198 binds `relocate_bottle` to (0.4603, −0.05), place (0.66, 0.31), lift about 0.203, yaw +90, with the evidence "observed: no answer, start: answered" (or "observed: answered").

### M2. When a bottle in the volume gets no relocation candidate, the generator prints why

**What.**
- It prints, per place, the reason (not clear, or the yaw margins).
- `conclude` adds the reason to its `revision_request`.

**Evidence.** In 0038 the cause had to be read from the count of the solver calls. Bookkeeping only.

### M3. Fifth place (0.57, 0.35), last in the order

**What.**
- It is where bottle A stood upright at the start of 0035–0038.
- `place_tried` is `unknown` there.

**Expected.** It is used only when the other four are not clear or unreachable.

### M4. `carry_plan`: the carry is raised for a standing thing within 0.095 m of its path (was 0.07)

**Evidence.**
- 0021: an unraised pass at 0.097 m left the bottle standing; one at 0.015 m toppled it.
- No unraised pass in between was ever tried. The raised carry ran in 0022/0023.
- In a 0038-like scene the carry to (0.68, 0.22) would pass the placed bottle at 0.0708 m, below its top.

**Expected.** No change in the recorded starts: their nearest passes are 0.108 m (start 2) and 0.111 m (0034).

### M5. `exec_status` reads the execution's end under several names (D3)

**What.** Used by `past()` and by `conclude`. Bookkeeping.

### Declaration

- The `yaw`, `lift` and `place_x` texts are updated, and so are the claims of `reachable` and `carry_clear`.
- Each condition and effect that held or was confirmed in 0038 gets one support entry.
- 0038 step 1198 is a scope note of `reachable`, since the condition was never judged there. No new counterexample.
- New reliabilities:
  - `out_of_sweep` 0.95
  - `holds_bar` 0.917
  - `depth` 0.870
  - `hand_released` 0.857

## Execution

**No change.**
- Relocating directly from the held bar worked in 0034 (1154 steps, no contact: frames XDGW/JTK6, previous/diagnosis.md D7), with the bottle at the same point.
- Nothing in 0037/0038 executed it.

## Monitor

**`monitor.py`: no change.**
- In 0038 every judgement was as in 0037.
- `bottle_gone_from_place` at 1060 was a true report of the scene's move (8TDG/GN6R).
- Nothing was cancelled.

**`monitor_spec.json`:** `evidence_refs` adds `episodes/0038/trace/monitors.jsonl`. Nothing else changed.
