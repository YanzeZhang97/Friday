# Lessons from this session, written as rules

Each rule gives when it applies, the record it comes from, and what would refute it. "Verified" marks what
a record shows; the rules themselves are generalisations, i.e. hypotheses for other tasks.

## 1. Measure a change of a part from that part's own state at the start of this episode, never from a constant of earlier records

- **Applies when** a monitor judges the change of something in the scene (an opening, a displacement, a
  lift) and the starts of the task are not all the same.
- **Evidence** (verified).
  - Episodes 0001–0006 all had the closed middle handle at y −0.1515, so a constant looked safe.
  - In 0007 and 0008 the cabinet stood 1.73 / 1.54 cm toward −y. The monitor's reference fell back to the
    constant, and it under-read the opening by exactly that much (0.1328 instead of 0.1501; 0.1428
    instead of 0.1582).
  - The same medians, subtracted from the run's own closed handle (seen at 57–58 checks to 0.5 mm), give
    the right number.
- **Refuted by** a task whose part cannot be observed before it is touched. There, the start state must
  come from elsewhere, for example a fixed part of the same object such as the top handle here.

## 2. A fallback to a remembered value must give `unknown`, not a computed judgement

- **Applies when** a monitor has a rule like "use the observation if it agrees with X, else use X".
- **Evidence** (verified). Lines 400–402 of last session's monitor did exactly that. In 0008 the result
  was a `declare_done` resting on a number 1.5 cm wrong that passed by 2.8 mm; in 0007, 15 checks of
  `unknown` with the evidence in plain view.
  - Without the fallback, the observation would have been used in both.
  - Had the observation been missing, `unknown` would have been the honest answer.
- **Refuted by** a record where the observed value is wrong more often than the constant. None so far:
  the closed medians repeated to 0.5 mm in every run.

## 3. Judge a threshold's margin against the spread across starts, not the repeat within one run

- **Applies when** choosing or checking any threshold of a monitor or a program.
- **Evidence** (verified).
  - Last session I set 0.14 against openings of 0.1464–0.1498 with a within-run repeat of 0.1 mm, and
    called the 6 mm margin "twice the spread".
  - The spread across starts turned out to be 1.2 cm in the segmented travel at the stop (0.1464 nominal,
    0.158 shifted), and 1.5–1.7 cm in the cabinet's position.
  - 0008 passed by 2.8 mm only by luck.
- **Refuted by** a task whose starts never vary. Two identical records (0005 = 0006 to the fourth decimal)
  are one data point, not two.

## 4. A `move_to_pose` that reports success stops up to its tolerance short; its end point is not a contact

- **Applies when** a program approaches an object with `move_to_pose(tolerance=0.01)` and reads the end
  pose as "where the object is".
- **Evidence** (verified). `approach-0-0` ended at (0.3997, −0.1549, 0.1061), pos_err 0.0066, in all four
  runs, although the bar was 1.7 cm further away in 0007 than in 0005. Last session I read the 6.6 mm as
  a contact.
- **Refuted by** a run where the approach end point changes with the object's position while the target
  stays the same.

## 5. Shift a grasp plan from the records whenever perception disagrees by more than the grasp's tolerance, not only by "large" amounts

- **Applies when** a program reuses grasp numbers proven in earlier records and checks them against the
  current perception.
- **Evidence** (verified).
  - With a 2 cm threshold, 1.55 and 1.73 cm shifts were ignored, and the fingers closed 1.5–1.7 cm
    shallower on the bar.
  - In 0007 the bar slid out of the fingertips at the stop (reading 0.25 → 0.01 in 15 steps); in 0008 it
    held.
  - The fingertips' grip depth, not the arm's reach, sets the tolerance here: about 1 cm.
- **Refuted by** a shifted start where the 1 cm shift gives a grasp that does not hold, or holds worse
  than the unshifted one. That would show the records' grasp point, not the bar, was what mattered.

## 6. Do not re-grasp a part near the end of its travel; a re-grasp aimed from plan numbers pushes it back

- **Applies when** the hand loses a sliding or rotating part (drawer, door) after most of its travel.
- **Evidence** (verified, 0007).
  - The bar was lost at 0.1436 of held travel, with the drawer already at its stop.
  - The re-grasp aimed at plan + travel, 2 cm deeper than the bar relative to the hand. It pressed the
    drawer 8.7 mm back (monitor medians −0.0107 → −0.0194; gripper reading forced to 1.0 at step 1424)
    and did not hold.
- **Refuted by** a record where a re-grasp at ≥ 0.13 travel gains opening without pushing back.

## 7. Read the grip reading as a force sign: rising at a stall means held at a stop, falling while the hand moves means slipping

- **Applies to** a two-position parallel gripper holding a handle under position control.
- **Evidence** (verified).
  - At the drawer's stop the reading rose: 0.1996 → 0.2139 → 0.2304 (0005); 0.2495 → 0.2709 → 0.2723
    (0008); 0.2146 → 0.2316 (0004).
  - While the bar slid out it fell: 0.2459 → 0.1272 → 0.0138 (0007).
  - A drop of ≥ 0.05 between checks separates the two in every record.
- **Refuted by** a held pull whose reading falls by ≥ 0.05 between two checks, or a slip that keeps the
  reading flat.

## 8. A monitor that only samples every N steps sees a maximum only if it is still there at a check

- **Applies when** a monitor condition is a running maximum of something that rises and then collapses
  (held travel before a slip, a lift height before a drop).
- **Evidence** (verified). In 0007 `held` reached 0.1662 only because check 1340 fell while the slipping bar
  still read 0.127. Ten steps earlier, the last holding check would have given 0.140, below the 0.15 then
  required.
- **Rule.** Keep such a threshold a clear step below the typical value (here 0.12 against 0.157–0.18).
  Make the primary condition a state that persists, such as the handle's position at rest.
- **Refuted by** a schedule fine enough that the maximum is always sampled (not possible here within the
  200-request budget).

## 9. A set-down aimed below the measured pick height by the controller's shortfall places the object without a drop

- **Applies when** a held object is set down with position control on the surface it was picked from.
- **Evidence** (verified). Aiming 4 mm below the grasp height (last session's change) gave `release_dz`
  +0.0016/+0.0017 in four runs, against +0.0089 with a +4 mm target in 0004. The bottle stood upright to
  the end each time.
- **Refuted by** a `release_dz` ≥ 8 mm again, or the object pressed so hard that it moves at the release.

## 10. When two records are identical, say so and count them once

- **Evidence** (verified). 0005 and 0006 have the same digest, the same `steps.csv` rows to the fourth
  decimal, and the same evidence lines. The simulator is deterministic for a given start.
- **Rule.** A repeated start confirms that the code is deterministic, nothing about other starts. Look for
  the records whose starts differ (here 0007/0008) before generalising.
