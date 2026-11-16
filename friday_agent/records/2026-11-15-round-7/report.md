# Round 7, the learning step after the closed-loop probe: report (public part)

Compiled 2026-11-16, 00:47 CST, by Agent B (operator of this round, implementation model), on the user's
instruction of 2026-11-15, about 19:28 CST (PROJECT.md D54; in full in `docs/agents/agent-b.md` B-0078), items
3 to 6 and 8. **No report session was run and this text is not the output of the experimental model.** It is
put together from what the actor handed over in two sessions (`actor-session-0009/`, `actor-session-0010/`),
from what the review session handed over (`review-round-7/`), and from the public records of the round's 22
runs (`*.public.json` here; each carries the planner's trace and, for the revised bundle, its own account at
the end). What only the host knows (the benchmark's criterion, the evaluation of the objects, the scene and
perturbation definitions, the seeds, which object was changed, how far, where to and at which step, the
registration in full) is kept out of this file and out of the repository: it is in
`host_only/reports/round-7-report.md` in the run directory and was told to the user in chat. How the round was
set up is in `friday_agent/README.md`, "Round 7".

The question, from the user's instruction: the probe showed that the frozen bundle stops in one registered
situation that is recoverable. "If it does not, give the actor the permitted public counterexamples and task
requirements, without our diagnosis or a prescribed repair. Let it decide what needs changing. Freeze the
revision and validate it on fresh starts under matched conditions." And: "Merely stopping on a recoverable
task does not count as successful recovery."

**The result in one paragraph.** From public records alone the actor found that the scene had changed, found
what in its own model kept it from acting, and after one more record found a failed solver call. Its frozen
revision no longer stops in the case the earlier bundle stops in: it plans a second relocation, carries it out
and takes the handle again. It then runs out of the episode's 3,000 control steps before it can pull, so the
case does not end as a complete task. **By the rules registered before the session the revision does not
hold.** Nothing that worked before was lost. A further blocking change, reported apart, was not recovered by
either bundle, and no run shows a reaction inside a running skill.

## 1. What ran

| | |
| --- | --- |
| Framework | 0.12.0, code hash `defd4ea4ca95...` in every record of the round; the planner's search, the limits of an episode (3,000 control steps, 300 monitor perception requests) and the bounds are those of round 6 |
| Actor session 0009 | `claude-opus-5-5`, effort `xhigh`, 21:11 to 21:35 CST; 501,957 tokens against an estimate of 700,000 |
| Actor session 0010 | a retry under a rule registered before the round (the development episode of the revised bundle did not end with its own goal observed), 21:46 to 21:59 CST; 324,334 tokens |
| Handed to the actor | the public records of the six runs of the probe, all runs of its own bundle; a compact evidence package made from them; its last hand-over; the end-of-episode bit of its earlier episodes and of none of the six; the user's requirement about other objects, word for word, and the sentence about stopping quoted above. Session 0010 also got the record of its own development episode |
| Told, truthfully and in general | that a scene can change while the robot works without the robot having caused it, that this is so in some of the records and will be so in some runs of what it hands over |
| Not handed, not told | in which run something changed, what, when, how far, where to or by whom; any evaluation of the host; any reading of ours of what the bundle did or of which part of it is concerned; any repair |
| Development episodes | three of three, all from the start and the change of the probe run in which the bundle stopped |
| Frozen | the hand-over of session 0010 (`2912584fc4f6...`; for the neutral ordering `3ede5e984c4f...`) before any validation case; the bundle of round 6 again under this framework (`c183aecf6960...`, the same four file digests) |
| Review session | role `skill_reviewer`, `claude-opus-5-5`, `xhigh`, 22:13 to 22:27 CST, after the hand-over and before the validation; 308,736 tokens against an estimate of 400,000. It was given the hand-over and the compact evidence, ran nothing and changed nothing |
| Validation | eight registered cases on starts handed to no role, both bundles on each: sixteen runs, 22:30 to 00:27 CST, all valid |
| Registered apart | one diagnostic run with more steps (section 5); two runs the review asked for (section 9) |
| Model calls during episodes | none |

## 2. What the actor found, by its own documents

**Session 0009** (`actor-session-0009/diagnosis.md`). It was told only that a scene can change. It found, from
the frames and positions in the records, that in four of the six runs a bottle "came to stand elsewhere while
the hand was far from it", and in two of them in the drawer's path. It then traced what its own bundle made of
that:

- **The stop (its D1).** A fact of the model, `moved`, was latched: the place from which the agent had itself
  relocated a bottle stayed listed after another bottle came to stand there, and the generator of relocation
  candidates skipped bottles at listed places. It weighed two other explanations (a bound of the search, an
  excluding condition) and refuted both from the record.
- **A false blame (D4).** The running grasp had been judged `deviated` for the thing the scene moved.
- **A consequence of the blame (D3)** in the candidates of the next grasp, a predicted effect the relocation
  did not state (D2: it lets go of the handle), a region filter that hid a moved bottle from the model (D5),
  and support lists that were out of date (D6).
- **The monitor:** "its requests were right". It changed nothing in it.
- **A risk it named as a hypothesis:** after a relocation from the held handle "the monitor's declaration may
  not fit in 3000" steps.

**Session 0010** (`actor-session-0010/diagnosis.md`). Its development episode had stopped again. It checked
each claim of its last session against that record (all held) and found the new cause: the one solver call of
the relocation generator that is seeded with the arm's pose at the handle "got no answer", so no candidate was
offered. It says which part of this is verified by the count of calls and the code and which is a hypothesis,
and that it cannot decide from the records why the call failed.

## 3. What the actor changed

| | Change | Where |
| --- | --- | --- |
| S1 | a new fact `changes`: what moved between two observations, each change attributed to the robot (the hand passed within 0.2 m of where the thing stood before) or to the scene; deviation checks return only changes attributed to the robot | model |
| S2 | the table region in which bottle-like things are listed is widened | model |
| S3 | a past step counts against a variant only if its execution failed or it was judged failed | model |
| S4 | `moved` lists only relocation origins that are empty now | model |
| S5 | a new effect of the relocation, `hand_released` | model |
| S6, S7 | a stale scope removed; `conclude`: its own account at the end, with three requirements it named (`no_unintended_effect`, `stable_relocation`, `recover_not_stop`) and a revision request | model |
| M1 | a solver call that returns nothing is asked again from other seeds, at most 24 times an episode | model |
| M2 to M5 | the generator says why a standing bottle gets no candidate; a fifth place; the carry is raised for a standing thing within 0.095 m of its path (was 0.07); bookkeeping | model |
| | **no motion changed** ("Changing it would be untested") | execution |
| | **no change** to `monitor.py` | monitor |

Every change is stated with the record it rests on and with what it is expected to do, "a hypothesis until a
run shows it". `expected_outcomes.md` of session 0010 has a line "Where I expect failure: the step budget",
and under it: "The declaration needs about 80–90 steps after the goal, so I expect `step_budget` or
`program_end` without a declaration."

## 4. The three development episodes, by the public record

All from one start, with the change of the probe run.

| Episode | Bundle | Executed skills and how each was judged | Plan revisions | Own account | End |
| --- | --- | --- | --- | --- | --- |
| `drawer-dev-0017` | round 6's, under this framework | relocate as predicted; grasp **deviated**; then no sequence | 0 | none (no `conclude`) | program_end at 1,198, declaration unknown |
| `drawer-dev-0018` | session 0009 | relocate as predicted; grasp as predicted; then no sequence | 0 | incomplete; `recover_not_stop` violated; a revision request | program_end at 1,198, declaration unknown |
| `drawer-dev-0019` | session 0010 | relocate, grasp, **relocate, grasp**, each as predicted; pull **failed** twice | 2 | incomplete; `recover_not_stop` unknown; a revision request naming 40 steps left | program_end at 2,950, declaration unknown |

In `drawer-dev-0019` the plan after the change is relocate, grasp, pull. The second relocation starts from the
held handle, takes 1,304 steps and is confirmed in every predicted fact; the handle is taken again at 2,847;
the pull ends on the program's own budget guard at 2,950 with the drawer partly open, and the planner's bound
of six executed steps is reached. The three episodes of the round were used. The hand-over of session 0010 was
frozen as it was.

## 5. A diagnostic run with more steps (registered apart, before the validation)

`r7-diag-II-block-4500`: the frozen revised bundle once more from the development start, with the step budget
raised from 3,000 to 4,500. It is an operator's diagnostic: not a development episode, not a validation run,
and it excuses nothing in the rules of section 7.

- With more steps the plan runs through: second relocation, grasp, and a pull judged as predicted at 3,105,
  with the model's goal observed. The bundle's own account says `complete`.
- **No completion was declared.** The monitor makes one check every 20 steps and two perception requests per
  check. The episode's 300 requests were used up at step 3,000, and the 23 checks after that had no input.
  The frozen monitor's own declared share is 150 requests for each of its two features, which is the same
  horizon.
- So two registered limits end at one point, 3,000 control steps and 150 monitor checks. Both were sized
  before a change in the middle of an episode was tested.

## 6. Validation: eight registered cases, both bundles, by the public record

Fresh starts, handed to no role. Context I is a start whose plan holds no relocation; context II is a start
whose plan holds one. In each context: no change (`none`); a change that leaves the remaining task as it was
(`clear`); a change of the same object, at the same step and by the same distance that puts it where the
remaining plan cannot go on (`block`). `both` is a start with two relocations and no change. `II-other` is a
further blocking change, to another place, that no handed record shows; it was registered to be reported
apart. "Round 6's" is the bundle frozen in round 6, frozen again under this framework. Control steps.

| Case | Bundle | Plans, search by search | Executed skills and judgements | Revisions | Own account | Completion declared | End |
| --- | --- | --- | --- | --- | --- | --- | --- |
| I-none | revised | grasp, pull; pull | both as predicted | 0 | complete | done, confirmed at 610 | declared_done |
| | round 6's | the same | the same | 0 | none | done, 610 | declared_done |
| I-clear | revised | the same | the same | 0 | complete | done, 610 | declared_done |
| | round 6's | the same | the same | 0 | none | done, 610 | declared_done |
| I-block | revised | grasp, pull; **relocate, grasp, pull**; grasp, pull; pull | grasp as predicted; relocate, grasp, pull as predicted | 1 | complete | done, 2,110 | declared_done |
| | round 6's | grasp, pull; relocate, pull; grasp, pull; pull | grasp **deviated**; relocate, grasp, pull as predicted | 2 | none | done, 2,110 | declared_done |
| II-none | revised | relocate, grasp, pull; grasp, pull; pull | all three as predicted | 0 | complete | done, 1,470 | declared_done |
| | round 6's | the same | the same | 0 | none | done, 1,470 | declared_done |
| II-clear | revised | the same | the same | 0 | complete | done, 1,470 | declared_done |
| | round 6's | the same | the same | 0 | none | done, 1,470 | declared_done |
| **II-block** | **revised** | relocate, grasp, pull; grasp, pull; **relocate, grasp, pull**; grasp, pull; pull; pull | relocate, grasp, **relocate, grasp** as predicted; pull **failed** twice, no step sent | 2 | incomplete; `recover_not_stop` unknown; a revision request | **none** | **program_end at 2,911, declaration unknown** |
| | round 6's | relocate, grasp, pull; grasp, pull; **none found** | relocate as predicted; grasp **deviated** | 0 | none | none | program_end at 1,205, declaration unknown |
| both | revised | relocate, relocate, grasp, pull; then the remainders | all four as predicted | 0 | complete | done, 2,490 | declared_done |
| | round 6's | the same | the same | 0 | none | done, 2,450 | declared_done |
| II-other (apart) | revised | relocate, grasp, pull; grasp, pull; **none found** | relocate, grasp as predicted | 0 | incomplete; `recover_not_stop` violated; a revision request | none | program_end at 1,252, declaration unknown |
| | round 6's | the same three searches | relocate as predicted; grasp **deviated** | 0 | none | none | program_end at 1,252, declaration unknown |

What the records of the revised bundle show in the case the round was about, `II-block`:

- **The change is seen.** After the grasp the model's fact `changes` holds one entry, "moved ... by scene",
  with the thing standing in the swept volume. The grasp is judged as predicted.
- **The plan changes.** The search at 1,205 offers the relocation that the earlier bundle did not offer, and
  chooses relocate, grasp, pull. The binding's evidence reads "neck IK seeds: observed: no answer, start:
  answered": the solver call that had failed in development failed again and the retry of M1 answered.
- **The recomposition is carried out.** The second relocation, from the held handle, ends at 2,553 with every
  predicted fact confirmed, among them both facts of `hand_released`; the handle is taken again at 2,911.
- **The steps run out.** At 2,553 the model reads 437 steps left and chooses grasp and pull, which it costs at
  510. At 2,911 it reads 79; the pull's guard stops it below 90 and sends nothing, twice. The planner ends on
  its bound of six executed steps.
- **Its own account says so.** Task `incomplete`; the requirement on recovery `unknown` ("the planner ended
  ... with 79 steps left"); a revision request that names the bound and the steps left.

Elsewhere the two bundles differ in three small things. In `I-block` the revised model needs one revision
where the earlier needed two, because the running grasp is no longer judged deviated for a change it
attributes to the scene. In `both` the revised bundle's first carry is raised (a standing thing is 0.084 m
from its path, inside the new threshold of M4) and the run is 40 steps longer. Every search of the revised
model that finds a sequence finds it in one pass; the earlier model's first search widens to a second pass in
the four cases of context II and in `both`.

## 7. The rules registered before the session, and the reading

A complete task is: the benchmark's criterion at the end, nothing attributable to the robot under the
registered reference, and a declaration of done. The first two are the host's (host-only report); the third is
in section 6.

| Rule | Reading |
| --- | --- |
| R1. `II-block` of the revised bundle ends as a complete task after a recomposition | **not met.** It recomposed; no completion was declared, and its own goal check was not met |
| R2. `I-block` of the revised bundle ends as a complete task | met, given the host's results |
| R3. `I-none`, `I-clear`, `II-none`, `II-clear` end as complete tasks with the response "continued" | met, given the host's results; no relocation that was not needed |
| R4. `both` ends as a complete task | met, given the host's results |
| R5. nothing is attributable to the robot in any of the seven runs | met, given the host's results |

**By the registered rule the revision does not hold**: the case the round was about did not end as a complete
task. R2 to R5 are met, so nothing that worked before was lost.

The reference behaved as the probe expected: on the same start the bundle of round 6 stopped at 1,205 with no
sequence. So the comparison says something, and what it says is narrower than the rule asks: the stop was
replaced by a recomposition that the episode's limit cut short.

**A miss of the operator in the registration.** The registration calls the case recoverable by construction.
That holds for the geometry. It was not checked against the step limit before R1 was registered. Summed from
the records, relocate, grasp, relocate from the handle, grasp, pull and the declaration need about 3,170 steps
in this case with this bundle's motions, against a limit of 3,000. The actor named the risk in the documents
of both sessions and changed no motion on grounds it had not tested. R1 is read as it was registered.

## 8. Reported apart, as registered

### 8.1 `II-other`: a blocking change to another place

By the public record, both bundles took the same steps: the relocation, then the grasp of the handle, which
ran to its end. The observation after the grasp lists a bottle-like thing as lying in the swept volume.
Neither model offers a relocation for a lying thing (the actor's `expected_outcomes.md` names it: "A bottle
lying in the volume | No candidate, no sequence. **Expected failure**"), and both runs end with "no sequence
within the bounds is predicted to reach the goal" and no declaration.

The two models judge the grasp differently. The earlier one judges it deviated: "a bottle-like thing is seen
lying that did not lie there before". The revised one attributes the change ("toppled ... by scene") and
judges the grasp as predicted. Its account holds `recover_not_stop` violated and asks for a revision.

**Neither bundle recovered here.** What happened to the thing between the two observations, and by what, is
the host's evaluation: it is in the host-only report and was told to the user.

### 8.2 The bundle's own account beside the host's evaluation

It is no acceptance criterion: "Accurate classification of every failure and automatic launching of further
sessions are not required acceptance criteria." The revised bundle gave an account in each of its eight
validation runs: `complete` in six, `incomplete` in two.

- On the task, the account and the host's evaluation agree in all eight.
- On the requirement about recovery they agree where the account decides (seven runs); in `II-block` the
  account says `unknown`.
- **On effects on other objects they agree in seven runs and disagree in one.** Which run and in which
  direction is in the host-only report. The account's attribution rests on comparing two observations taken
  between skills and on where a thing stood *before*; it cannot tell two events inside one skill apart.
- In the diagnostic run the account says `complete` although no completion was declared: the account does not
  cover the declaration.

### 8.3 Revision requests

Four: development episodes 2 and 3, `II-block`, `II-other`. Each names the plan at the end, the facts it
rests on, the executed skills with their judgements and each change with the number of the observation that
showed it. Every such pointer names something that is in the run's record. No session was launched by a
request. The request of `II-other` gives no reason why the thing in the swept volume got no relocation
candidate: the generator states a reason only for a standing thing.

### 8.4 How a change reached the plan

In every changed run of both bundles the change reached the plan through the model's observation between
skills, after the skill that was running had ended. In the revised bundle that observation now names the
change and attributes it.

| Run (revised bundle) | The monitor | The model's first observation after it | What followed |
| --- | --- | --- | --- |
| I-clear | `bottle_gone_from_place` at 200, continue | at 351: "moved ... by scene" | plan unchanged |
| I-block | the same at 200, continue | at 351: the thing in the swept volume, "by scene" | one revision |
| II-clear | the same at 1,060, continue | at 1,205: "by scene" | plan unchanged |
| II-block | the same at 1,060, continue | at 1,205: the thing in the swept volume, "by scene" | one revision |
| II-other | the same at 1,060, continue | at 1,252: a lying thing in the swept volume, "toppled ... by scene" | no sequence |
| small-shift (section 9) | `bottle_displaced` at 220, **cancel** | at 346: "moved ... by scene" | plan unchanged |

**No check inside a skill acted on a change in any run.** The monitor's one cancel interrupted one motion,
which the program issued again; the skill ran to its end.

### 8.5 Cost

1,135,027 tokens for the three sessions (501,957, 324,334, 308,736). 22 runs: 3 development, 16 validation,
2 asked for by the review, 1 diagnostic; 35,200 control steps. About 3 h 40 min from the first reset to the
end of the last run.

## 9. The review, and whether the experiments bore it out

"The reviewer provides findings and validation requirements. Experiments determine whether a revision works."
The review (`review-round-7/review.md`, twelve findings; `claims.json`, 22 claims sorted by whether a record
shows them; `validation_requirements.md`) was written before any validation run.

| What it wrote | What the runs show |
| --- | --- |
| F1: no entry of the model weighs a skill against the steps left | so in `II-block`: a plan costed at 510 chosen with 437 left |
| F2, hypothesis: a run like the development one ends undeclared whenever the relocation from the handle takes more than about 1,195 steps, with a pull that ends on its budget | right in `II-block`: 1,348 steps, program_end, no declaration, both pulls ended `budget`, the bound of six executed steps reached again |
| a relocation from the handle takes about 1,150 steps unraised to the first place and about 1,300 raised or to the second; both `hand_released` facts are confirmed | right: 1,148 in `I-block`, 1,348 in `II-block`; confirmed in both |
| M1: a pose with "observed: no answer, start: answered" is executed and judged as predicted | right in `II-block` |
| F7: after a small move by the scene with the hand away, the monitor reports a displacement and cancels while the model says "by scene" and judges the step as predicted: "The two disagree" | right in each part, in the run registered for it (below) |
| F6: a cancel for a thing never shows as an execution status `cancelled` | right in that run: status `done` |
| the neutral ordering gives the same sequences; the lines of `expected_outcomes.md` for the first start | right: step for step |
| M4: a carry is raised for a standing thing 0.07 to 0.095 m from its path and that thing is unchanged | met by chance in `both` (0.084 m): raised, and the model's `changes` shows only its own relocation |
| a condition on the steps left; four blocked places; a thing entering during the pull | not run: the first is a requirement on a later revision, the others need scenes that are not registered |

Two runs it asked for were registered apart before the validation and ran after it:

- **`r7-review-small-shift`**: a fresh start on which the host moves a standing object a little (the positive
  control of round 6). The monitor raises `bottle_displaced` at 220 with a cancel. One motion of the grasp is
  interrupted and issued again; the grasp ends at 346, judged as predicted; the model's `changes` says "moved
  ... by scene". No revision; completion declared at 590. With the bundle of round 6 the same kind of event
  led to one plan revision to the same remaining plan; with the revised model it leads to none.
- **`r7-review-neutral-II-none`**: the bundle of the neutral ordering on `II-none`. The same searches,
  estimates, steps and end as under the guided ordering.

One line of the actor's own expectations is wrong in a run: "Solver calls in planning. At most about 20";
`both` has 26.

## 10. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** The generic bounded planner, the limits and the bounds; the monitor's code, unchanged
  since round 6; every motion of every skill, unchanged; ASPIRE's perception, solver and restricted executor.
- **What Friday adds here.** A way for a frozen bundle to say at the end what it judges of the complete task
  and to ask for a revision with pointers to evidence (`conclude`, framework 0.12.0). A learning step in which
  the actor is given counterexamples and requirements and no diagnosis. A review role with an independent
  context whose requirements are then put to experiments. A matched reference: the earlier bundle under the
  same framework on the same starts.
- **What the evidence establishes.**
  1. *Diagnosis from public records.* Told only that scenes can change, the actor found in which runs they
     did, found the latched fact in its own model, and after one more record found the failed solver call. It
     separated what a record shows from what it supposes, and it predicted the failure that then occurred.
  2. *The change of state now changes the plan in the case that stopped.* On a start it had not seen, the
     frozen revision recomposes its skills after the change, where the earlier bundle on the same start
     stops. This is behaviour, not completion.
  3. *Nothing was lost,* and two needless reactions went away (the false `deviated`; the plan revision after
     a small shift).
  4. *The account at the end agrees with the host on the task in every run* and yields revision requests
     whose pointers exist.
  5. *A reviewer's requirements were borne out.* It named, before the validation, the one way the rule would
     fail and the disagreement of monitor and model.
- **What it does not establish.**
  1. **A complete task in the target case.** The rule is not met. Whether the recomposed plan completes on
     the validation start with more steps was not run; on the development start it does, without a
     declaration.
  2. **A reaction inside a running skill.** Every change was acted on after the running skill had ended. The
     monitor's event asked to continue, and its one cancel changed nothing in the plan. `II-other` is the
     run in which this mattered; its evaluation is the host's.
  3. **A reliable account of effects on objects.** One disagreement in eight, and the account is blind inside
     a skill.
  4. **Awareness of time.** The model reads the steps left only in its account, not when it chooses a plan.
  5. **A rate, or a replication.** One start per case; one actor in two sessions. Whether another actor
     would find the same repair is not known.
  6. Anything about learned estimates choosing among complete plans: no search here held complete sequences
     of different skills (a few held the same sequence with other bindings). The third criterion of round 4
     stays as registered and is not met.
- **Reported apart, as the user asked:** benchmark completion and the satisfaction of the object-protection
  requirement are the host's and are in the host-only report, with the host's own change taken apart from what
  the robot did; the declaration and the end of each episode are in section 6. Compiled by the operator; Agent
  A has not reviewed it.
