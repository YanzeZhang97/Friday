# Lessons of this session, as rules

Each rule says when it applies, the record it comes from, and what would refute it. The rules are
generalisations, i.e. **hypotheses** for other tasks; the evidence quoted is **verified**.

## 1. A fact named in the singular hides the second thing: represent every instance the perception returns

- **Applies when** a model binds a role to "the" object of a category and observes it by tracking.
- **Evidence.** 0021 had two bottles (frame XLXJ).
  - The single `bottle` fact was re-bound after the first relocation to the other bottle, 0.10 m away.
  - So a correct relocation was judged failed (`search:6`).
  - The plan had counted one relocation for two bottles.
- **Refuted by** a start where listing every instance makes the planner choose worse than tracking one, for example duplicate masks counted as two things.

## 2. An unwanted-effect check must look at everything that can be affected, not at the thing the skill acts on

- **Applies to** deviation checks of programs and monitors.
- **Evidence.**
  - 0021: a placed bottle was toppled during the next carry (LS36, N3XW).
  - The program's deviation check (bound bottle only) returned nothing.
  - The monitor excused the lying bottle because the hand was near another one.
  - The end check looked at the last place only.
- **Refuted by** a scene where judging every candidate gives false events that a tracked-object check would not.

## 3. A motion that was safe in one-object scenes needs a clearance argument once objects multiply

- **Applies when** a carry, approach or sweep was validated only in scenes where nothing else stood in its way.
- **Evidence.**
  - The carry height (0.14 above the grasp) was safe in 15 relocations with nothing tall near the path.
  - It toppled a bottle 0.015 m from the path in 0021: the carried bottle's bottom at 0.14, the other's top at 0.152.
- **What to do.** State the clearance as geometry (the carried thing's bottom against the tops near the path), and change the motion only where the clearance fails.
- **Refuted by** a topple with the clearance satisfied.

## 4. When the limits change, re-derive every budget that was derived from them

- **Applies when** step budgets, request budgets or bounds change between sessions.
- **Evidence.** 100 feature requests per monitor feature were derived from 2000 steps. In 0021 (3000 steps) they ran out at step 2000, and the run could not be declared.
- **Refuted by** nothing; it is a rule of bookkeeping.

## 5. A geometric band that separates two activities in the records can stop separating them

- **Applies when** a monitor tells activities apart by position bands (here: pulling vs holding a bottle by z).
- **Evidence.** 0021's second bottle was grasped at z 0.1245, inside the pull band set from the records' bottle at 0.127 (step 1120). The hand's orientation separates the two activities by construction: axis vertical component 0 / −0.5 against −1.
- **What to do.** Prefer a feature that differs by construction (orientation, gripper command) over one that differs by where things happened to stand.
- **Refuted by** a pull with the gripper axis pointing down, or a bottle grasp with the axis level.

## 6. A start repeated with one change decides between explanations

- **Applies when** two explanations were left open for a start.
- **Evidence.** The 0014/0017 start came back as 0020, with the plan shifted by 4.1 mm. The pitch converged (0.51°) and the drawer reached its stop. That refuted "this start twists the hand whatever the depth".
- **Refuted by** nothing; it is a rule of reading records.
