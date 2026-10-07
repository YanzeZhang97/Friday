# Identity doubts: can the agent tell what kind of error it faces? (three offline checks, 2026-10-02)

Status: exploratory spike, no pre-declaration. Decided in conversation on 2026-10-02 after the survey of identity-uncertainty methods: before writing a
stage-2 spec, measure three things on the data sub-project D already produced (docs/capability-observe-results.md; 1008 + 432 working objects, the home
estimates of the hybrid grounding H). Every number here is one pass over existing records plus one new Molmo measurement; nothing was tuned on a held-out
split, so the numbers are descriptive, not validated. Truth (the body each estimate lands on) enters as the label of what is being predicted, never as an
input the agent would see.

The three checks:

1. From what the agent can see at home (the agreement structure of its own estimates, the shapes of the candidates, a language prior over the task's
   object names, Molmo's "none"), can it tell a look-alike confusion from a semantic one from a right estimate? Without training, and with a small model?
2. What are the "nowhere" landings (the merged estimate on no body), and does an agent-visible cue predict them?
3. Does hypothesis verification on marked candidates (the survey's GuideGround idea: draw lettered markers on the candidates and ask the VLM which one is
   the object) fix the semantic confusions that viewing from another pose could not?

Scripts: `pilot/scripts/analyze_identity_cues.py` (checks 1 and 2; outputs `outputs/pilot/identity_cues_report.{md,json}`, prior in
`outputs/pilot/identity_cues_prior.json`), `pilot/scripts/measure_marked_verify.py` and `pilot/scripts/analyze_marked_verify.py` (check 3; outputs
`outputs/pilot/marked_verify_scene{1,2}/`, `outputs/pilot/marked_verify_report.{md,json}`).

Vocabulary of this note. *Kind* of a home estimate, by truth: **own** (lands on its object), **semantic** (tomato sauce on the ketchup, butter on the cream
cheese box: the pairs every witness confused in stage 1), **look-alike** (any other wrong body), **nowhere** (no body within 3 cm). *Doubt signals*, all
agent-visible: **W** (Molmo's point outside the top text instance, or no point), **X3** (the two home cameras' single-view centres more than 3 cm apart),
**D** (another prompt's estimate within 3 cm). *Candidates*: the deduplicated single-view centres of both cameras' chosen and text-top masks (1 to 4 per
object), the set the observe subtask already builds.

## 1. Check 1: separating the kinds from agent-visible cues

### 1a. What each kind looks like from the inside

Cue rates by kind (share of rows in which the cue is on). The language prior is Molmo's own text-only answer to "which pairs of these product names denote
similar kinds of product" over the scene's task vocabulary, recorded verbatim in the prior file: scene 1 (alphabet soup, cream cheese box, ketchup, tomato
sauce) gives one pair, ketchup ~ tomato sauce; scene 2 (seven names) gives butter ~ cream cheese box, ketchup ~ tomato sauce, milk ~ orange juice. "Shapes
differ" = two candidates whose sorted box extents differ by more than 3 cm in some dimension.

| scene | kind | n | any doubt | X3 | W | D | ≥ 2 candidates | shapes differ | name prior | Molmo none (a camera) | own body among candidates |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | own | 729 | 0.560 | 0.354 | 0.429 | 0.088 | 0.450 | 0.310 | 0.248 | 0.247 | 1.000 |
| 1 | look-alike | 80 | 1.000 | 0.950 | 0.975 | 0.775 | 1.000 | 0.938 | 0.075 | 0.662 | 0.800 |
| 1 | semantic | 135 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.489 | 0.844 |
| 1 | nowhere | 64 | 0.969 | 0.953 | 0.781 | 0.125 | 0.969 | 0.891 | 0.219 | 0.312 | 0.938 |
| 2 | own | 366 | 0.582 | 0.148 | 0.478 | 0.101 | 0.347 | 0.249 | 0.956 | 0.235 | 1.000 |
| 2 | look-alike | 25 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.880 | 0.400 | 1.000 | 0.680 |
| 2 | semantic | 15 | 1.000 | 0.400 | 0.667 | 0.867 | 0.600 | 0.533 | 1.000 | 0.200 | 0.133 |
| 2 | nowhere | 26 | 1.000 | 1.000 | 1.000 | 0.154 | 1.000 | 0.808 | 0.346 | 0.692 | 0.923 |

Three things stand out. Every wrong estimate raises a doubt (0.97 to 1.00), and X3 alone catches nearly all of them except scene 2's semantic rows, where
both cameras and the text-top mask agree on the ketchup (0.400 X3, 0.133 own body among the candidates: nothing the agent computes contains the right
answer). The "shapes differ" cue is not a semantic marker: look-alike confusions differ in shape as often (0.938 / 0.880) because a partial mask of the same
can gives a different box, and 25 to 31 % of right estimates with a second candidate differ too. The name prior is a prompt-level cue: it names every tomato
sauce row, right or wrong, and in scene 2 it names 96 % of right rows because milk, orange juice, ketchup and butter all have a partner.

### 1b. A rule without training

Rule: **own** when no doubt signal fired; else **semantic** when the prior names the prompt and (A) the candidates' shapes differ, (C) they differ or there is
a single candidate; else **appearance** (look-alike or nowhere, the class viewing can fix). Two doubt definitions: the stage-1 trigger (W or X3 or D) and
X3-or-D (W dropped, as stage 1 suggested).

| scene | rule | balanced accuracy | own precision / recall | appearance precision / recall | semantic precision / recall |
|---|---|---|---|---|---|
| 1 | A, W or X3 or D | 0.765 | 0.994 / 0.440 | 0.262 / 0.854 | 0.625 / 1.000 |
| 1 | A, X3 or D | 0.800 | 0.988 / 0.568 | 0.314 / 0.833 | 0.652 / 1.000 |
| 1 | C, X3 or D | 0.800 | 0.988 / 0.568 | 0.323 / 0.833 | 0.619 / 1.000 |
| 2 | A, W or X3 or D | 0.579 | 1.000 / 0.418 | 0.220 / 0.784 | 0.082 / 0.533 |
| 2 | A, X3 or D | 0.690 | 1.000 / 0.751 | 0.381 / 0.784 | 0.154 / 0.533 |
| 2 | C, X3 or D | 0.823 | 1.000 / 0.751 | 0.645 / 0.784 | 0.147 / 0.933 |

Scene 1: all 135 semantic rows are called semantic, at the price of 53 right rows and 19 look-alike or nowhere rows called semantic with them (precision
0.652). Scene 2: the rule catches 8 of 15 (A) or 14 of 15 (C) semantic rows, but 33 to 70 right rows come along, so the semantic call is right one time in
seven. The own class's recall (0.57 / 0.75) is the stage-1 false-alarm problem unchanged: X3 or D fires on 43 % / 25 % of right estimates.

### 1c. Does the split predict where viewing fails?

The payoff of the split is not the label but the decision: observe (cheap, works on appearance confusions) or verify / ask (semantic). Among the doubts stage 1
actually observed and resolved, the adoption's precision by what the rule (A, X3 or D) called the doubt:

| scene | rule says | adoption precision [cluster CI] | n | true kinds in the group |
|---|---|---|---|---|
| 1 | appearance | 0.872 [0.834, 0.909] | 382 | own 262, look-alike 73, nowhere 47 |
| 1 | semantic | 0.609 [0.501, 0.724] | 207 | semantic 135, own 53, nowhere 14, look-alike 5 |
| 1 | own (W-only doubts) | 0.917 [0.842, 0.980] | 96 | own 93, look-alike 2, nowhere 1 |
| 2 | appearance | 0.857 [0.766, 0.936] | 105 | own 58, nowhere 22, look-alike 18, semantic 7 |
| 2 | semantic | 0.692 [0.469, 0.902] | 52 | own 33, semantic 8, look-alike 7, nowhere 4 |
| 2 | own (W-only doubts) | 0.918 [0.813, 1.000] | 122 | own 122 |

So the rule does sort the doubts by whether a viewpoint change will help: 0.87 where it says appearance against 0.61 / 0.69 where it says semantic. The
semantic group is still half right estimates, which is what the verification step of check 3 has to sort out.

### 1d. A small trained model

A depth-3 decision tree and a logistic regression on fourteen agent-visible features (the three signals, the view distance, candidate count, shape
difference, name prior, Molmo-none count, hybrid flag count, instance-index count, the merged estimate's height and diameter, union merge, the two cameras'
extent ratio), grouped five-fold cross-validation by parent layout within a scene, and transfer from one scene to the other. Balanced accuracy on the
three-class target (own / appearance / semantic):

| model | scene 1 CV | scene 2 CV | fit scene 1, test scene 2 | fit scene 2, test scene 1 |
|---|---|---|---|---|
| tree (depth 3) | 0.820 | 0.574 | 0.668 | 0.575 |
| logistic | 0.922 | 0.691 | 0.710 | 0.557 |
| rule A, X3 or D (no fitting) | 0.800 | 0.690 | 0.690 | 0.800 |

The within-scene numbers are good and the cross-scene numbers are not (semantic recall 0.267 and 0.037 across scenes for the logistic model). The tree says
why: its first two splits are the merged estimate's diameter (importance 0.59) and height (0.07), that is, it learns "a tomato-sauce estimate that is tall and
thin sits on the bottle", the size signature of the body the mask landed on. That is the scene's confusion table in disguise, and it is what the user ruled
out as object-specific. The rule, which fits nothing, transfers by construction and is as good as the models where they transfer.

Reading of check 1: the agent can tell *that* it is in doubt (every wrong estimate raises a signal) and can tell, with the prior and the structure, *whether
viewing is likely to help* (0.87 against 0.61 to 0.69). It cannot tell a right estimate from a semantic one by looking at its own outputs, because the
semantic rows are the ones where everything it has agrees. A small model does not change that: trained on this data it memorises which object sizes go
with which prompt and does not carry to the other scene. No model training is recommended; the remaining question is verification, check 3.

## 2. Check 2: what the "nowhere" landings are

### 2a. Decomposition by the two single-view estimates (truth)

| scene | the two cameras' single-view landings | n | X3 | any doubt | own body among candidates | union merge |
|---|---|---|---|---|---|---|
| 1 | on two different bodies (the merged centre falls between them) | 32 | 1.000 | 1.000 | 1.000 | 1.000 |
| 1 | one camera's mask lands nowhere (a mask that is not one object) | 30 | 0.967 | 1.000 | 0.867 | 0.833 |
| 1 | both on the same body, merged centre off it | 2 | 0.000 | 0.000 | 1.000 | 1.000 |
| 2 | on two different bodies | 19 | 1.000 | 1.000 | 0.947 | 1.000 |
| 2 | one camera's mask lands nowhere | 7 | 1.000 | 1.000 | 0.857 | 1.000 |

Half of the nowhere class is not a bad mask at all: the two cameras each segmented a real object, different ones, and ASPIRE's union merge put the centre
between them. The other half is one camera's mask covering more than one object. In both cases X3 fires (61 of 64, 26 of 26) and the right body is among
the candidates (0.87 to 1.00), so the structural fix is already in the candidate representation: do not merge single-view clouds whose centres disagree,
carry them as candidates. No push or physical probe is needed for these rows.

### 2b. Can the agent see a mask that spans two objects?

Per home-camera record (2016 in scene 1, 864 in scene 2), the single-view estimate's landing is nowhere in 50 and 13 records. Area under the ROC curve of
each cue of that camera alone, for "lands nowhere" against everything else:

| cue | scene 1 AUC | scene 2 AUC | median when nowhere | median otherwise |
|---|---|---|---|---|
| longest box side (m) | 0.997 | 1.000 | 0.264 / 0.274 | 0.087 / 0.126 |
| middle box side (m) | 0.953 | 0.961 | 0.090 / 0.090 | 0.051 / 0.058 |
| points in the cloud | 0.525 | 0.311 | | |
| mask pixels | 0.523 | 0.301 | | |

A single-view box longer than 0.20 m along its longest side flags 54 records in scene 1 (precision 0.741, recall 0.800) and 14 in scene 2 (0.929, 1.000);
the misses in scene 1 are boxes between 0.15 and 0.20 m, where ketchup bottles live. The within-view signal is blind to these masks: Molmo's point falls
inside the big mask, so the hybrid flag rate is lower on them than elsewhere (0.040 against 0.167 in scene 1). The size cue is a weak scene prior (objects on
this table are under 20 cm) rather than object knowledge, and it works where W cannot.

Correction to the conversation of 2026-10-02: the three SAM3 point masks' sizes were said to be recorded; they are not. Under the hybrid grounding the point
prompt is only issued when Molmo's point falls outside every text instance, and only the top point mask is kept, so no point-mask size cue exists in these
records. The cue that works is the single-view box extent, which is recorded.

## 3. Check 3: hypothesis verification on marked candidates

Setup. For every doubt-kind row of stage 1 (scene 1: 135 semantic, 80 look-alike, 64 nowhere; scene 2: 15, 25, 26) and a seeded sample of 120 right
estimates per scene on which a doubt signal fired, the state was re-rendered (truth reproduced within 0.00 mm), the candidates were projected into both
home cameras' 2x renders and marked with lettered white discs (radius 15 px; letters shuffled per row), and Molmo answered three questions per camera:
*which* ("which marked object is the {prompt}? letter or none"), *vocab* (the same with the task's object names listed), *yes/no* ("is the marked object
the {prompt}?" with only that camera's own chosen candidate marked). 585 rows, 3092 calls, 0.29 s per call. A candidate is *visible* in a camera when it
projects into the image and the rendered depth there is within 3 cm of it (agent-computable). Decision rules without truth: **agree** adopts the letter
when both cameras answer the same letter (both must have a marked image), otherwise asks; **visible** uses only the cameras in which every candidate is
visible, one camera sufficing. The comparison is the observe subtask's adoption on the same rows.

### 3a. Per camera (rows with at least two candidates; pick-own rates given the right candidate is visible there)

| scene | kind | n | right body among candidates | agent cam, which | agent cam, vocab | wrist cam, which | wrist cam, vocab | none when right body absent |
|---|---|---|---|---|---|---|---|---|
| 1 | semantic | 135 | 0.844 | 0.112 | 0.178 | 0.650 | 0.617 | 0 of 21 |
| 1 | look-alike | 80 | 0.800 | 0.623 | 0.754 | 0.079 | 0.254 | 0 of 16 |
| 1 | nowhere | 62 | 0.935 | 0.875 | 0.917 | 0.568 | 0.750 | 0 of 4 |
| 1 | own (doubt fired) | 99 | 1.000 | 0.918 | 0.939 | 0.261 | 0.523 | |
| 2 | semantic | 9 | 0.222 | 0 of 1 | 1 of 1 | 1 of 1 | 1 of 1 | 0 of 7 |
| 2 | look-alike | 25 | 0.680 | 1.000 | 1.000 | 0.692 | 0.923 | 0 of 8 |
| 2 | nowhere | 26 | 0.923 | 0.864 | 0.818 | 0.412 | 0.824 | 0 of 2 |
| 2 | own (doubt fired) | 76 | 1.000 | 0.913 | 0.928 | 0.929 | 0.929 | |

Molmo never used the "none" option: in the 95 camera-rows (which form) where the right body was not among the marked candidates it picked a letter 95 times. Abstention
has to come from disagreement, not from the model.

The scene-1 wrist camera is a blind witness for cans: at the home pose it looks straight down, a can is a grey lid and only the cream cheese box is
readable (`outputs/pilot/marked_verify_scene1/frames/standard-2026-001A_k0_alphabet_soup_1_robot0_eye_in_hand.png`). Asked for alphabet soup it picks
the cream cheese box 35 times and the tomato-sauce can 34 times out of 80, the right can 3 times. The same blindness is what fires X3 on right estimates in
scene 1 (the wrist's single-view estimate is on another body in 75 % of the sampled own doubts). It is a camera-geometry fact the agent can know (the
elevation of its view of the candidates), not a property of the objects.

### 3b. Decision rules against the observe subtask on the same rows

| scene | kind | observe adoption precision | which / agree: coverage, precision | vocab / agree: coverage, precision | right or ask (which / vocab, agree) |
|---|---|---|---|---|---|
| 1 | semantic (135) | 0.511 [0.384, 0.644] | 0.037, 1.000 (n=5) | 0.067, 0.667 (n=9) | 1.000 / 0.978 |
| 1 | look-alike (80) | 0.725 [0.615, 0.825] | 0.275, 0.182 [0.000, 0.405] | 0.375, 0.433 [0.262, 0.627] | 0.775 / 0.787 |
| 1 | nowhere (62) | 0.823 [0.654, 0.962] | 0.532, 0.970 [0.879, 1.000] | 0.710, 0.955 [0.875, 1.000] | 0.984 / 0.968 |
| 1 | own (99) | 0.919 [0.862, 0.965] | 0.293, 0.897 [0.806, 1.000] | 0.505, 1.000 | 0.970 / 1.000 |
| 2 | semantic (9) | 0.111 [0.000, 0.500] | 0.444, 0.000 (n=4) | 0.444, 0.250 (n=4) | 0.556 / 0.667 |
| 2 | look-alike (25) | 0.680 [0.462, 0.870] | 0.520, 1.000 (n=13) | 0.640, 1.000 (n=16) | 1.000 / 1.000 |
| 2 | nowhere (26) | 0.808 [0.528, 0.932] | 0.462, 0.833 [0.545, 1.000] | 0.731, 0.842 [0.583, 0.967] | 0.923 / 0.885 |
| 2 | own (76) | 0.895 [0.806, 0.973] | 0.645, 0.980 [0.936, 1.000] | 0.671, 0.961 [0.894, 1.000] | 0.987 / 0.974 |

The "visible" rule (one camera suffices) has higher coverage and lower precision everywhere (semantic 0.098 to 0.156, look-alike 0.205 to 0.667, nowhere
0.684 to 0.808, own 0.796 to 0.931; full table in `outputs/pilot/marked_verify_report.md`): one witness re-asked on the image that produced the error
reproduces the error.

Four readings.

1. **Semantic confusions are not fixed by re-asking, and they are reliably flagged.** In scene 1 the agent camera picks the ketchup bottle 122 of 135 times;
   the wrist camera, when two candidates are in its frame (89 rows), picks the tomato-sauce can 58 times and the alphabet-soup can 29 times and never the
   ketchup, which mostly lies outside its frame. The two cameras agree in 5 (which) or 9 (vocab) rows and are then right 5 of 5 and 6 of 9, so "adopt on
   agreement, else ask" ends right or asking in 100 % / 98 % of the semantic rows, against 51 % right for the viewpoint change. Asked "is the marked object
   the tomato sauce?" of the ketchup bottle, Molmo says yes 85 % (scene 1) and 89 % (scene 2) of the time; the bottle's label reads "Tomato Ketchup". This is a
   word-level ambiguity that no camera pose and no re-asking of the same model resolves; the survey's reading holds, and the path is a clarification with the
   task giver, asked once and remembered. In scene 2 the right body is among the candidates in 2 of 15 semantic rows: verification can only choose among what
   the grounding produced.
2. **Same-looking objects need a new viewpoint, different objects need only a question.** Scene-1 look-alikes (two cans, or a can against a box seen from
   above) get agreement in 28 to 38 % of the rows and the agreement is wrong more often than right (0.18 / 0.43), where the viewpoint change was right 72.5 %
   of the time. Scene-2 look-alikes (a can against a carton), the nowhere rows (two different real objects, the merged centre between them) and the false
   alarms are settled by agreement at 0.83 to 1.00 precision, at or above the viewpoint change (0.68 to 0.92), for two 0.3 s questions per camera instead of a
   3 s view.
3. **The yes/no check detects wrong answers only from the close camera.** Over all rows, "no" is given to 28 % (scene 1) and 55 % (scene 2) of wrong
   candidates and to 8 % / 12 % of right ones; the agent camera says "no" to 7 % / 8 % of wrong candidates, the wrist camera to 44 % / 77 %. By kind: semantic
   15 % / 11 %, look-alike 35 % / 71 %, nowhere 48 % / 75 %. As a final check after a move, from the close view, it is worth its 0.3 s; from the home agent
   camera it is noise.
4. **Candidates from a blind witness should not vote.** The low agreement precision on scene-1 look-alikes is the wrist camera's top-down view, which the
   agent can recognise from its own geometry (elevation about 90°, label faces hidden). Weighting witnesses by view geometry is a stage-2 question this data
   cannot answer, because the home wrist view is always top-down here; the observe subtask's view family (S tier at 55°, C tier at 60°, Ctop at 90°) can.

## 4. What the three checks say for stage 2

- **No small model.** The agent can tell that it is in doubt (every wrong estimate raises X3 or D except scene 2's all-agree semantic rows), can tell with the
  language prior and the agreement structure whether a viewpoint change is likely to help (0.87 against 0.61 to 0.69), and cannot tell a right estimate from a
  semantic one by looking at its own outputs. A model trained on these rows learns object sizes (which body a tomato-sauce estimate sits on) and does not
  transfer across scenes (balanced accuracy 0.56 to 0.71 against 0.92 within scene). The no-training rule transfers by construction.
- **Representation.** Keep both cameras' single-view estimates as candidates instead of merging them (removes the nowhere class: 61 of 64 and 26 of 26 rows
  have X3 on and the right body among the candidates); drop a single-view mask whose box is longer than 0.20 m (a mask that is not one object; AUC 0.997 /
  1.000); the model's own "none" carries no information.
- **Order of actions for a doubt.** First the marked which-question in both home cameras (1.2 s for two forms, both cameras): agreement adopts, with the
  caveat that a top-down witness is blind to cans. Disagreement on a prompt the language prior pairs with another task name: a clarification question to the
  task giver with the marked image, asked once per task and remembered as the word's binding (the survey's KnowNo / CLARA path; corrections from interaction,
  not truth). Disagreement otherwise: the observe subtask (viewpoint change), which was right 72.5 % / 68 % on same-looking objects where re-asking was not.
  After a move: the yes/no check from the close camera (44 % / 77 % of wrong candidates caught at 8 % / 12 % false "no").
- **What the next measurement needs.** The witness-quality question (does view elevation predict a camera's reliability on cans?) and the cost of the
  clarification path (how many questions per task in the closed loop, and whether a remembered binding removes the semantic rows for the rest of the task)
  are the two things stage 1 and this spike did not measure; both belong in the stage-2 spec.

## Provenance

`pilot/scripts/analyze_identity_cues.py` (checks 1 and 2) reads `outputs/pilot/observe_scene{1,2}/observe.jsonl` and writes
`outputs/pilot/identity_cues_report.{md,json}`; the language prior is Molmo2-8B text-only on the vocabulary of `observe_<scene>/meta.json`
(`outputs/pilot/identity_cues_prior.json`, asked 2026-10-02; a first version of the script took the vocabulary from the working objects only, which left
ketchup out of scene 1 and paired tomato sauce with every other name; fixed before the numbers above). `pilot/scripts/measure_marked_verify.py --scene
scene2 --out ../outputs/pilot/marked_verify_scene2 --own-sample 120` and the same for scene 1 (logs `outputs/pilot/marked_verify_scene{1,2}.log`, 502 s
and 1239 s; 16 marked frames per scene under `frames/`), `pilot/scripts/analyze_marked_verify.py` -> `outputs/pilot/marked_verify_report.{md,json}`. Molmo
answers are single-run (Molmo is not bit-reproducible run to run, see the observe results). Classes own / semantic / look-alike / nowhere follow
`observe_stats.kind_of`.
