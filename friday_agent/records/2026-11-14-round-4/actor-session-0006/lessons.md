# Lessons of this session, as rules

Each rule says when it applies, the record it comes from, and what would refute it. The rules are
generalisations, i.e. **hypotheses** for other tasks; the evidence quoted is **verified**.

## 1. "Still" is not "stopped": judge a stop by the distance to the commanded target, not by speed

- **Applies when** a program or a monitor ends a motion because the arm stopped moving: pulls, pushes, insertions.
- **Evidence.**
  - 0014 step 1420: the hand stood still (joint speed 0.0016) at its segment target (y −0.0404 for −0.0424).
    The joints could not reach their commanded values after a pitch that did not converge.
  - The monitor took this for the drawer's stop. In 0017 the program's own "not ok → stalled" rule did the same.
  - At the real stop the last segment ended 9–10 mm short of its target (0009–0013, 0015, 0016).
- **Refuted by** a stop where the hand reaches its target, i.e. a mechanism that stops exactly at the
  commanded point.

## 2. Follow perception whenever following it costs nothing; a "small difference" threshold creates an untried regime

- **Applies when** a program reuses proven numbers unless perception differs by more than a threshold.
- **Evidence.** With a 1 cm threshold, 0014's 4.1 mm difference left its grasp 4 mm shallower than in every
  other run (+0.0007 against −0.0034). It was the only run whose pitch jammed.
  - Shifted starts (Δ > 1 cm) all ended at the same bar-relative depth.
  - The nominal start (Δ < 0.1 mm) is unchanged by a lower threshold.
- **Refuted by** a start shifted 2–10 mm whose shifted grasp does worse than the unshifted one.
  - **Caveat:** the records do not show that the depth caused the jam. 0007/0008 grasped deeper-off and pitched
    fine.

## 3. Count the skills of the longest start against the planner's depth before splitting

- **Applies when** writing a skill model for a planner with a bounded depth and a bounded number of executed
  skills.
- **Evidence.** Relocate, grasp, pull and release is 4 skills, but the search is 3 deep. Release always followed
  the pull in 13 records, so it went into `finish`, and the goal became the opening.
- **Refuted by** a run where a release chosen at run time would have done better than `finish`'s release.

## 4. In a generator, offer the records' choice alone when it applies; offer alternatives after a failure

- **Applies when** the hand-over is also run with an ordering that ignores estimates (`neutral`).
- **Evidence (guide).** Under `neutral` the planner takes candidates in an arbitrary fixed order. For a closed
  drawer, offering the untried re-grasp beside the records' approach would let it pick the untried one.
- **Refuted by** a neutral run that chose an untried candidate although the generator offered only one.

## 5. A proxy that agrees across runs can stand in for an occluded measurement

- **Applies when** the thing measured is hidden while the hand works on it.
- **Evidence.** Held travel minus segmented opening was 0.0102–0.0110 in nine runs, 0014's short pull included.
  So the opening is estimated while the hand holds the bar.
- **Refuted by** a run where the opening segmented after the release differs from the held estimate by more
  than 0.012 (the tolerance of `pull_drawer.opening`).

## 6. Two programs failing the same way from one start point to what they share

- **Applies when** the same start is run with different programs or monitors.
- **Evidence.** 0014 (new program and monitor) and 0017 (old program and monitor) jammed identically: 1.53°,
  126 steps, held 0.115/0.116. So neither the new monitor's cancel nor the new reference rule caused it. The
  cause lies in what they share: the unshifted grasp, the pitch, and the rule that a still or failed segment ends
  the pull.
- **Refuted by** nothing here; it is a rule of reading records.
