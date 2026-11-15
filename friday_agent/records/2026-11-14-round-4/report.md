# Round 4, the skill-model milestone: report (public part)

Compiled 2026-11-15 about 00:10 CST by Agent A (operator, implementation model), on the user's
instruction of 2026-11-14 about 20:55 CST (PROJECT.md D46; in full in `docs/agents/agent-a.md`
A-0061). **No report session was run and this text is not the output of the experimental model.** It
is put together from what the actor of session 0006 handed over with its code
(`actor-session-0006/`: `diagnosis.md`, `changes.md`, `expected_outcomes.md`, `lessons.md`,
`skill_model.json`) and from the public records of the round's sixteen runs (`*.public.json` here;
each carries the planner's trace under `planner`). What only the host knows (the benchmark's
criterion step by step, the measurements of the other objects, the outcome tables, the scene
definitions, the registration of the cases) is kept out of this file and out of the repository: it
is in `host_only/reports/round-4-report.md` in the run directory and was told to the user in chat.
The full public account is `friday_agent/README.md`, "Round 4".

## 1. What ran

| | |
| --- | --- |
| Framework | 0.8.0 (not committed when the round ran; every record names its code hash) |
| Actor session | 0006, `claude-opus-5-5`, effort `xhigh`, 2026-11-14 22:13:55 to 22:39:27 CST, 523,823 tokens charged (estimate 900,000). The only model session of the round |
| Handed to it | the public exports of the eight runs of its last bundle and of the earlier bundle's run from the start of the one in which its monitor had not declared; its last hand-over; the guides; the user's requirement about other objects, word for word; one bit each for the eight episodes of earlier sessions |
| Hand-over | `program.py` (functions only), `skill_model.json`, `monitor.py`, `monitor_spec.json`, four learning records. The static check refused nothing and noted nothing |
| Development episodes | `drawer-dev-0009` (the recorded scene, the first start), `drawer-dev-0010` (the registered development case of the second situation), `drawer-dev-0011` (the start of the run that had not declared): the round's three |
| Frozen bundle | `b405fe5b53be...` (ordering `guided`), `664fbe68ecaf...` (`neutral`), 22:56:22 CST (`frozen-round-4.json`) |
| Validation | `round4-val-1` to `-5`: the frozen bundle, unchanged, on five cases registered before any result: two of the recorded situation, two of the situation without the need of a preparation, one of a situation no development episode shows. All valid; no spare used |
| Paired check | `round4-neutral-val-1`, `-3`, `-5`: the same frozen hand-over under the ordering `neutral`, one case of each situation |
| Baseline | `r3bundle-r4-val-1` to `-5`: the bundle frozen in round 3, unchanged, under its own framework code (0.7.1), on the same five cases |
| Model calls during episodes | none |

## 2. What the actor handed over

**A skill model of three skills** (`skill_model.json`), each with its own candidates, conditions,
effects, code and checks:

| Skill | Bound at run time | Conditions (kind, basis; records for / against) | Predicted effects, and what rests on them |
| --- | --- | --- | --- |
| `relocate_bottle` | the bottle as seen now (position, top), a place, a turn of the hand | `reachable` (required, solver; 9/0), `place_clear` (required, geometry; 3/0), `place_tried` (advisory, learned; 9/0), `upright` (advisory, learned; 9/0) | `out_of_sweep`: nothing bottle-like in the swept volume -> `grasp_handle.path_clear`, `pull_drawer.path_clear` |
| `grasp_handle` | the handle as seen now; a grasp variant and target, shifted by the seen handle's difference | `path_clear` (required, geometry; 9/0), `hand_free` (required, definition), `reachable` (advisory, solver; 4/0), `variant_tried` (advisory, learned; 9/1) | `holds_bar` -> `pull_drawer.holding`; `depth` -> `pull_drawer.depth_like_records` |
| `pull_drawer` | the held handle; the opening it starts from | `holding` (required, definition), `path_clear` (required, geometry; 4/0), `depth_like_records` (advisory, learned; 7/0) | `opening` -> the goal |

`observe` returns sixteen facts from the public observations; the goal check reads the opening;
`finish` releases, retreats and sends the watch moves during which the monitor declares. The release
is not a skill: the actor counted relocate, grasp, pull and release as four against a search depth
of three.

**Competing explanations for the run that had not declared** (`diagnosis.md`). Four: a grasp 4 mm
shallower than in every other run makes the pitch twist the hand against the bar (A); something else
of that start does (B); the drawer stops there (C); the monitor's stall rule was right (D). Evidence
for and against each, and the observation that would tell A from B: a run from that start with the
grasp plan shifted. It wrote that the records do not decide between A and B, and which explanation
each change rests on.

**Changes of motion and monitor** (`changes.md`), each with its evidence: the grasp plan follows the
seen handle above 2 mm in place of 1 cm (rests on A); pitched segments use the reached orientation
after a pitch that ends more than 1 degree off; a segment that reaches its target is not taken for
the stop; a re-grasp aims at the handle as seen now; the monitor's stall guard 0.115 -> 0.135; the
fallback to the bottle position of the records is dropped.

**Lessons** (`lessons.md`), six rules with conditions, evidence and what would refute each. The
first: "'Still' is not 'stopped': judge a stop by the distance to the commanded target, not by speed."

## 3. What the public records show

| Run | Ordering | Sequences chosen, search by search | Executed skills, each judged | Candidates considered | Solver / perception calls while planning | Ended |
| --- | --- | --- | --- | --- | --- | --- |
| `drawer-dev-0009` | guided | relocate > grasp > pull; grasp > pull; pull | 3, all `as_predicted` | 13 | 5 / 8 | monitor declared, confirmed; 1450 steps |
| `drawer-dev-0010` | guided | grasp > pull; pull | 2, all `as_predicted` | 5 | 1 / 6 | declared, confirmed; 590 |
| `drawer-dev-0011` | guided | relocate > grasp > pull; grasp > pull; pull | 3, all `as_predicted` | 13 | 5 / 8 | declared, confirmed; 1450 |
| `round4-val-1`, `-2` | guided | relocate > grasp > pull; grasp > pull; pull | 3, all `as_predicted` | 13 | 6 / 8 | declared, confirmed; 1450 |
| `round4-val-3`, `-4` | guided | grasp > pull; pull | 2, all `as_predicted` | 5 | 1 / 6 | declared, confirmed; 610 |
| `round4-val-5` | guided | relocate > grasp > pull; grasp > pull; pull | 3, all `as_predicted` | 13 | 5 / 8 | declared, confirmed; 1470 |
| `round4-neutral-val-1`, `-3`, `-5` | neutral | as the guided run of the same case | as the guided run | 13, 5, 13 | 6 / 8, 1 / 6, 5 / 8 | as the guided run |
| `r3bundle-r4-val-1` | fixed program | - | - | - | - | not declared; program ended at 1765; its monitor read an opening of 0.105 |
| `r3bundle-r4-val-2`, `-5` | fixed program | - | - | - | - | declared, confirmed; 1450, 1470 |
| `r3bundle-r4-val-3` | fixed program | - | - | - | - | declared, confirmed; 1330, after "bottle relocation ended: missed" |
| `r3bundle-r4-val-4` | fixed program | - | - | - | - | not declared; program ended at 1667; opening read 0.105; "bottle relocation ended: missed" |

In the eleven runs of the skill model no prediction was contradicted, no step failed or deviated, no
revision happened, and the monitor reported no event about another object.

**How a sequence came about** (`drawer-dev-0009`, first search). `grasp_handle` as a first step is
excluded: `path_clear` fails on the observed fact `bottle_in_sweep`. After `relocate_bottle` the same
condition holds on the fact that skill predicts, with the weight of that effect's reliability (0.91);
`pull_drawer.holding` and `depth_like_records` hold on the facts `grasp_handle` predicts (0.83, 0.73);
the goal holds on the predicted opening (0.73). Estimate 0.364; one complete sequence. After each
executed skill the predicted facts are confirmed by the next observation
(`bottle_in_sweep` false; `holding_handle` true and `grasp_depth` -0.0043 for -0.0034 within 0.005;
`drawer_opening` 0.1467 for 0.147 within 0.012). In `drawer-dev-0010` the bottle is seen outside the
swept volume: `relocate_bottle` has no candidate, `grasp_handle` is not excluded, the sequence is
`grasp_handle > pull_drawer`.

**Bindings** follow the observation of the episode: the bottle at (0.4709, -0.0461) and
(0.4743, -0.0514) in `round4-val-1` and `-2`, at (0.4246, -0.0439) in `round4-val-5`, where its top
is taken from the cloud (0.1503) and the margin of the chosen turn is 0.428 against about 0.58; the
grasp target shifted by the seen handle's difference in every run.

**The start of the run that had not declared** (`drawer-dev-0011`): plan shifted by
(0.002, -0.0043, -0.0004); grasp depth -0.004; the 30-degree pitch ended 0.51 degrees from its
target (1.53 in the two earlier runs from that start); the pull went to the stop. That is the
observation the actor had named as supporting its explanation A.

**The earlier bundle where the bottle starts elsewhere** (`r3bundle-r4-val-3`, `-4`): its program
saw no standing bottle in the swept volume, took the bottle's position from its records and closed
the gripper twice where no bottle stood, then went on when it saw the bottle outside the path.

## 4. The acceptance criteria, against the public record

| Criterion | Reading | Basis |
| --- | --- | --- |
| The same frozen skill code and model select different bindings, parameters or plans in different situations | met | one bundle; two sequences; bindings as in section 3 |
| An executed plan composes separately represented skills, one establishing a condition a later one needs | met, in a minimal form | `relocate_bottle` establishes `path_clear` of the two later skills, `grasp_handle` establishes `holding` of the pull; read on predicted facts in the search, confirmed after execution; the first skill is left out where it is not needed |
| The search uses the exported conditions or effects to make an actual choice | **not met under the registered definition** | Registered before collection: "the search uses the exported conditions or effects to make an actual choice (complete sequences with different estimates in one search, the chosen one differing between situations for that reason)". All 29 searches produced exactly one complete plan, so the experiment did not demonstrate selection among multiple complete plans based on differing estimates. **Partial evidence obtained:** the same frozen skill model composed different skill sequences across situations using its conditions and effects (whether the preparation runs is decided by `path_clear` on observed against predicted facts). This is evidence, not a pass under a weaker reading |
| Traces show candidates, evidence, the chosen plan and the execution checks | met | `planner` in every `*.public.json` here |
| Previously successful behaviour is retained | by the public record: yes | from starts like the records the monitor declares at the same steps as in round 3 and reports no event about another object; the host's evaluation is in the host-only report |

*Corrected 2026-11-15 about 02:21 CST by Agent B on the user's decision of about 02:16 CST (in full in
`docs/agents/agent-b.md`, B-0065): the third row read "met narrowly", with the basis "whether the
preparation runs is decided by `path_clear` on observed against predicted facts; the estimates never
decided between two complete sequences". The criterion stands as it was registered before collection,
and the weaker reading is not counted as a pass. The other rows are unchanged.*

Reported apart: **parameter adaptation** (the grasp-plan threshold, which is all the start of
`drawer-dev-0011` needed; the relocation bound to where the bottle is seen); **composition** (as in
the table; minimal); **recovery: not exercised** (the re-grasp variant, the "pulling on" rule, the
reached-orientation rule and the second monitor change never ran).

## 5. The paired check

Under `neutral` the three paired runs are the guided runs again: the same sequences, bindings,
counts and endings. **No saving of search by learned guidance is shown and none is claimed.** Every
generator of the model offers one candidate, and the condition that decides between the two
sequences is declared `required` on the basis `geometry`, so it excludes instead of ranking. The
actor's fourth lesson says it offered the records' choice alone because the guide had told it that
the hand-over also runs under the ordering that ignores estimates. Its `path_clear` rests on records
(nine, and one observed push); the framework takes the declared basis as it is given.

## 6. Limits

One task and one layout; three situations that differ in where one thing starts; five validation
cases; one actor session; no revision of the model after a run. The search never ranked, recovery
was never needed, and no bound was reached. The operator supplied the planner, its estimate rule,
the orderings, the bounds, the interface with its check and guide (the example is about three joints
of an arm in which one skill establishes a condition of another), the situations and the user's
requirement; the actor every skill, role, parameter, generator, condition, effect, check and claim.
The records of the five validation cases have been run with both bundles; a later validation needs
cases of its own once these records are handed to an actor.
