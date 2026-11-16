# After round 5: six frozen episodes on three new starts, and one carry-height comparison: report (public part)

Compiled 2026-11-15 11:30 CST by Agent B (operator, implementation model), on the user's follow-up instruction of
2026-11-15, 09:49 CST (PROJECT.md D51; in full in `docs/agents/agent-b.md` B-0072), items 3 and 4. **No model
session and no report session was run for this, and this text is not the output of the experimental model.** It
is put together from the public records of seven runs (`*.public.json` here; each carries the planner's trace
under `planner`). What only the host knows (the benchmark's criterion, the evaluation and the measurements of the
objects, the scene definitions, the seeds, the registration of the cases) is kept out of this file and out of the
repository: it is in `host_only/reports/follow-up-round-5-report.md` in the run directory and was told to the
user in chat. The account of how the runs were set up is in `friday_agent/README.md`, "After round 5".

What this is and is not. It runs the two bundles frozen in round 5, unchanged, on three more starts. It tests
frozen artifacts across starts; it does not replicate the learning process. Three starts and two bundles are six
counts, and no rate is estimated from them.

## 1. What ran

| | |
| --- | --- |
| Milestone | commit `147f194`: framework 0.9.0, the public records of round 5 and the documents |
| Bundles | the revised bundle of round 5 (session 0007, `6b10f908e1b5...`) and the earlier one (the four files frozen in round 4, `a3222e85d051...`), both as frozen, ordering guided |
| Code | a detached worktree of the commit: code hash `698f2e4084ac...` in every record here, the hash of the frozen records |
| Limits | those of round 5, unchanged: 3,000 control steps, 300 monitor requests, the bounds of the search |
| Starts | three, registered before any of them was run: two with one obstructing object and one bystander (one at each of the two obstructing positions registered in round 5, the bystander's position drawn by a fixed-seed rule), one with both obstructing. No perception and no bundle was run on them before registration |
| Runs | six frozen checks in pairs, the revised bundle first; then one run of an operator's labelled variant (section 4). All valid. No model call |
| Window | the stage of the frozen checks of round 5, opened once more for this registered set; its first window is kept on record |

## 2. The six frozen episodes, by the public record

"In the swept volume" is each model's own fact. Control steps.

| Start | Bundle | Candidates at the first look, in the model's order (score, in the volume?) | First search and its bindings | Predictions against the next observation | Revisions | The bundle's own goal check at the end | Completion declared | Episode ended |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| one obstructs (first position) | revised | 0.953 outside; 0.945 inside | relocate > grasp > pull; the relocation bound to the candidate inside the volume, the second by score; place (0.68, 0.22), the fourth of its list | 7 confirmed | 0 | held | 1,500, confirmed at 1,510 | 1,510, declared |
| | earlier | its one bottle fact: the 0.953 candidate, whose position lies outside its own swept volume | relocate > grasp > pull; the relocation bound to that candidate | `bottle_in_sweep` contradicted 3 times | 2, the bound | never held | no | 2,099, program end |
| one obstructs (second position) | revised | 0.953 outside; 0.945 inside | relocate > grasp > pull; bound to the candidate inside the volume; place (0.61, 0.25) | 7 confirmed | 0 | held | 1,460, confirmed at 1,470 | 1,470, declared |
| | earlier | its one bottle fact: the 0.953 candidate, outside its own swept volume | relocate > grasp > pull; bound to that candidate | `bottle_in_sweep` contradicted 3 times | 2, the bound | never held | no | 2,158, program end |
| both obstruct | revised | 0.914 inside; 0.914 inside | relocate > relocate > grasp > pull; one relocation bound to each; places (0.61, 0.25) and (0.66, 0.31); carry lift 0.14, then 0.205 | 11 confirmed | 0 | held | 2,460, confirmed at 2,470 | 2,470, declared |
| | earlier | its one bottle fact: one of the two (0.914) | relocate > grasp > pull; bound to that one | contradicted once, confirmed 3 times | 2, the bound | never held: the pull was never started | no | 2,175, program end |

- **The ordering was not selected for.** The scores were not known before the runs. In both one-obstructor
  starts the candidate outside the swept volume scored higher, as in round 5's `val-one`.
- **The revised model's selection does not follow the score**: it lists every candidate and offers a relocation
  for those its own fact puts in the swept volume. In all three starts its first search is the sequence that its
  own facts call for, every prediction is confirmed, and no plan is revised.
- **The earlier model fails the same way on both one-obstructor starts as in `val-one`**: its relocation is bound
  to its one bottle fact, the top-scoring candidate, while its fact that something is in the swept volume comes
  from the other. It relocates the same thing three times and ends on the bound of revisions.
- **On the both-obstructing start the earlier model fails in a way round 5 did not show.** After its second
  relocation its completion check read the one bottle fact, which was then the other standing thing ("bottle at
  [0.61, 0.2463] standing, 0.081 m from the place"), and judged the step failed. During the grasp its own check
  then reported "the wine bottle moved while the drawer was handled: from [0.61, 0.2463] to [0.6589, 0.3058]",
  the two places at which its two relocations had set things down. The bound on revisions ended the planner
  before the pull. In round 5 its goal check held on all three starts of this situation. In two of them one of the
  two things was seen lying after the second relocation, so only one standing thing was left for that fact to
  name. In the third both were seen standing with the same score (0.953) and the fact named the one just set down
  at every look. Here the two standing things scored 0.957 and 0.953, then 0.949 and 0.949, and the fact named
  first the other one and then changed. Which of two standing things a single fact names turns on such scores.

## 3. The monitors: refused requests apart from judgements

| Start | Bundle | Checks | Checks without input (declared share of requests used up) | `bottle_displaced` events | Other cancel requests |
| --- | --- | --- | --- | --- | --- |
| one obstructs (first position) | revised | 76 | 0 | none | `pull_stalled` at 1,420 |
| | earlier | 104 | 4, from step 2,020 | none | none |
| one obstructs (second position) | revised | 74 | 0 | 1 check, cancel at 620 | `pull_stalled` at 1,380 |
| | earlier | 107 | 7, from step 2,020 | none | none |
| both obstruct | revised | 124 | 0 | 6 checks, 1,620 to 2,280, cancel at 1,620 | `pull_stalled` at 2,380 |
| | earlier | 108 | 8, from step 2,020 | 4 checks, 1,540 to 1,980, cancel at 1,540 | none |

- **The `bottle_displaced` events are of the kind described in section 10.6 of the round 5 report.** In each, the
  `from` and the `to` positions are the two places at which the bundle's own perception sees a standing candidate
  at those checks, and they alternate from event to event. Whether an object moved is the host's reading and is in
  the host-only report.
- **Refused requests are a resource limit, not a judgement.** The earlier monitor's declared share of 100 requests
  per feature ran out at step 2,000 in all three of its runs. The revised monitor's share was never used up.
- **Declarations**: the revised bundle declared in all three runs and each declaration was confirmed; the earlier
  bundle declared in none, and in none did its own goal check hold.
- Each cancel request interrupted one action and the program went on.

## 4. The carry-height comparison

Round 5 credited the standing bottles to the model revision and the carry change jointly, "until a run separates
them". This is that run, on one start.

- **The variant** is an operator's labelled variant of the revised bundle, not an actor's bundle: the hand-over of
  session 0007 with two lines removed (`variant-fixed-carry.program.diff` here). `carry_plan` then returns the
  carry height of every record before the revision, 0.14 m above the grasp, whatever stands near the path. That
  one value is the candidate parameter, the height the solver checks ask about and the height the motion uses.
  The skill-model declaration, the monitor and its declaration are unchanged. The change was registered on the
  host side before the run.
- **The start** is `val-both-1` of round 5, on which both frozen bundles are on record. The variant ran the plan
  of the revised bundle's record there (the same limits, bounds and ordering) under the same framework code. Its
  first look returned the same two candidates with the same scores and positions as that record, so the existing
  record of the full bundle is used for the comparison and no further run was made.

| By the public record | Full revised bundle (`round5-val-both-1`, round 5) | Variant (`round5-variant-fixed-carry-val-both-1`) |
| --- | --- | --- |
| First search | relocate > relocate > grasp > pull | the same sequence |
| Bindings, places, yaws | each relocation bound to one thing; places (0.61, 0.25) and (0.66, 0.31) | the same |
| Carry lift of the two relocations | 0.14, then 0.205 | 0.14, then 0.14 |
| After the second relocation | every effect confirmed | the effect that every placed thing stands is **contradicted** (predicted two places, one observed); deviation "a bottle-like thing is seen lying that did not lie there before"; the step judged deviated; one revision, to the same remaining plan |
| Monitor | `bottle_displaced` at 2 checks, cancel at 1,960 | `bottle_lying` from step 1,400 to the end, cancel at 1,400 |
| The bundle's own goal check at the end | held | held |
| Completion declared | 2,480, confirmed at 2,490 | 2,420, confirmed at 2,430 |

Read for this one start:

- **The plan is retained without the height adaptation**: the same sequence and the same bindings at the first
  search. The estimates of the two runs are not comparable, because an advisory condition of the model reads the
  lift parameter and reports "holds" in the variant; this side effect was registered beforehand.
- **Keeping the placed thing standing depends on the height adaptation**: with the lower carry the variant's own
  perception sees a thing lying after the second carry, as the earlier bundle's did in round 5; with the raised
  carry the full bundle sees both standing.
- **The two are not independent.** The raise is computed from the model's facts about the standing things near
  the path. Without those facts there is nothing to compute it from; without the raise the facts do not prevent
  the fall. What the revised representation adds by itself on this start is that the fall is noticed: an effect is
  contradicted, a deviation is raised, and the monitor reports it. The earlier bundle's record of the same start
  registered nothing.
- One start and one variant run: no general claim. The measurements of the objects are in the host-only report.

## 5. Costs

| Start | Bundle | Candidates | Generator calls | Condition evaluations | Solver calls while planning | Searches | Executed skills | Control steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| one obstructs (first position) | revised | 9 | 20 | 42 | 5 | 3 | 3 | 1,510 |
| | earlier | 24 | 48 | 120 | 17 | 4 | 3 | 2,099 |
| one obstructs (second position) | revised | 9 | 20 | 42 | 6 | 3 | 3 | 1,470 |
| | earlier | 24 | 48 | 120 | 17 | 4 | 3 | 2,158 |
| both obstruct | revised | 21 | 38 | 134 | 19 | 4 | 4 | 2,470 |
| | earlier | 17 | 37 | 77 | 9 | 4 | 3 | 2,175 |

The pattern of round 5: where one of two obstructs the revised model searches less; where both obstruct it
searches more. More search is not counted as an improvement and less is not claimed as one. Episode lengths are
not times to the goal.

## 6. What this shows, and what it does not

- **Shown, on three starts selected by a written rule:** the frozen revised bundle chose the thing its own fact
  puts in the swept volume where one of two is there, at either position and against the order of the scores;
  planned both relocations at its first search where both are there; had every prediction confirmed; and declared
  in all three, each declaration confirmed. The frozen earlier bundle's own goal check held in none of the three.
- **Shown about the monitor of the revised bundle:** the `bottle_displaced` cancel of round 5 recurs on new starts,
  in two of three. It is the observed shortfall of round 5, as a frozen artifact has to show it. It is what the
  next actor session is asked about.
- **Shown by the comparison, on one start:** which part of the revision does what (section 4).
- **Not shown:** a rate; anything about another learning session; transfer beyond same-layout starts of one task
  with a second instance of one object class; bystanders in other parts of the table; three objects, lying
  objects, or objects that overlap in the image; any benefit of learned plan estimates (the third criterion of
  round 4 is untouched by these runs and stays not met under its registered definition).
- **A caution.** The earlier bundle's three failures here have two causes, both of which the revision addressed.
  They are not three independent findings.
- **Reported apart, as the user asked:** benchmark completion and completion satisfying the registered
  object-protection criteria are the host's and are in the host-only report; the completion declaration and the
  episode's end are in section 2. Compiled by the operator; Agent A has not reviewed it.

## 7. Qualifications added after review (2026-11-15, 19:55 CST)

Agent A reviewed these runs on 2026-11-15 (`docs/agents/agent-a.md`, A-0064). It recomputed the ledger, the frozen
bundles, the runs and these public summaries independently and found them consistent with this report. It asked
for qualifications to the reading. The user agreed to them (about 19:28 CST). The sections above are unchanged,
so the sentence "Agent A has not reviewed it" in section 6 describes the state before this section.

1. **Whose reading this is.** Section 6 is the operator's reading of six frozen runs and one comparison. The user
   has not set its wording as it did for round 5 (PROJECT.md D50).
2. **The object being carried.** Nothing in the frozen bundles observes an object while the hand carries it:
   neither the monitor nor the skill model holds a fact about its pose in the hand. The host evaluates carried
   objects under the same registered reference as the others; its findings on that point are in the host-only
   report (addendum of 2026-11-15) and were told to the user in chat.
