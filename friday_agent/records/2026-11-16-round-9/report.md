# Round 9, revising the shared skill package: report (public part)

Compiled 2026-11-16, 17:10 CST, by Agent B (operator of this round, implementation model), on the user's
instruction of 2026-11-16, about 11:52 CST (PROJECT.md D55; in full in `docs/agents/agent-b.md` B-0088), items 2
to 8. **No report session was run and this text is not the output of the experimental model.** It is put together
from what the actor handed over in one session (`actor-session-0013/`, with the host's static record of it) and
from the public records of 26 runs (`*.public.json`; each carries the planner's trace and, new in this round,
which functions sent the control steps of each executed skill). What only the host knows (the benchmark's
criterion, the evaluation of the objects, the scene and change definitions, the seeds, which object was changed,
how far, where to and when, the registration in full) is kept out of this file and out of the repository: it is
in `host_only/reports/round-9-report.md` in the run directory and was told to the user in chat. How the round was
set up is in `friday_agent/README.md`, "Round 9".

The question, in the user's words: "proceed with a bounded round focused on revising the shared skill model from
Round 8 experience", with the chain "execution and observation evidence -> revision of skill representations,
conditions, effects, and checks -> explicit search and composition -> execution and verification -> reuse".

**The result in one paragraph.** One actor session was given the shared package as it was, its own records of
round 8 and the public evidence of the earlier task, and no diagnosis of ours. It named twelve assumptions that
limit where the package applies, revised the package into one skill with a declaration entry of its own, and
removed its second task's own grasp, carry and set-down in favour of it. Its first hand-over was frozen. On ten
starts handed to no role, the two bundles built on that one frozen package ended ten of ten runs as complete
tasks, given the host's results, and in every one of them the shared skill sent every control step of the
manipulation the tasks have in common. On the one case with a change during execution the six registered links
from observation to verified outcome are on record. **By the rules registered before the session, the revision
of the shared package holds and the loop on a change during execution holds.** Three limits belong beside that
sentence. Nothing was cancelled: the skill noticed the change at a look of its own, 183 steps after the monitor's
features first showed it. The earlier bundle, which does not look, also completed that case. And the agent's own
account blamed the robot for the change of the control case. No actor ran without the package, so what the
package contributes is not measured.

## 1. What ran

| | |
| --- | --- |
| Tasks | the drawer task ("Open the middle layer of the drawer", `libero_goal_swap:0`) and the bottle task ("Put the wine bottle on the top of the drawer", `libero_goal_swap:2`), one scene family |
| Framework | 0.14.0 (code hash `16236cc4...`), unchanged from the readiness checkpoint to the last check. Uncommitted at the time of writing |
| Limits | 4,500 control steps and 450 monitor perception requests per episode, registered before any collection and applied to every bundle of the round; the bounds of the search unchanged (depth 5, 6 executed skills, 2 revisions) |
| Actor session 0013 | the actor of round 8, `claude-opus-5-5`, `xhigh`, 14:00 to 14:33 CST; 724,372 tokens against an estimate of 900,000 |
| Hand-overs | one. A further session was registered for a refused hand-over or a development episode that does not end `declared_done`; neither happened |
| Episodes | six development episodes (three of the earlier bundles under the new limits, three of the hand-over) and twenty validation runs |
| Frozen | the hand-over of session 0013: one package (`shared-9-0013`) and a part for each task (bundles `062faae3...` and `54fdacf8...`), before any validation case |
| Compared | the hand-overs frozen in rounds 7 and 8, each with its monitor's two declared request shares raised from 150 to 225 and nothing else changed (bundles `ece40cf7...` and `16535a5c...`), on the same starts, framework and limits |
| Model calls during episodes | none |

## 2. What the actor was given and asked (items 2 and 3)

Given: the registered package of round 8 as it is; what it handed over in round 8 and the public records of its
runs; what the actor of the drawer task handed over in round 7 and public records of that task; one run of each
earlier bundle under the limits of this round (for the bottle task one with a change during its first motion,
for the drawer task the blocked situation of round 7); the interface guides and the limits as they are now; the
user's requirements, word for word.

Asked: which assumptions limit where the shared package applies, what follows from each, what it would revise,
and what the next runs will show if the revision is right and if it is not; then to revise the package where
the evidence supports it, to decide what is shared and what belongs to one task, and to say what was retained,
generalized, replaced and added. The requirement of the round was stated in the user's sense: what the tasks
have in common is done, in every task, by the same skill of the shared package; a task's skill that calls
helpers shares helpers, not the skill; nothing asks for a function that does not fit.

Not given: any evaluation of the host; the registration, the cases, the starts or what the host changes in a
scene; our reports and notes of rounds 7 and 8; a prescribed abstraction, formulas, thresholds or an order of
repairs; which assumptions to look for or how many there are; that reuse would be read from the origin of calls.

One sentence was added by the operator after one result of this round had been read and before the workspace
was prepared: the user's own words on the division of work between harness and agent (item 4). It is disclosed
in section 9.

## 3. What it handed over (`actor-session-0013/`)

**Assumptions (`assumptions.md`).** Twelve, each with where it sits in the code, what follows, a revision and a
prediction with what would refute it. In its words, shortened:

| | Assumption | Its revision |
| --- | --- | --- |
| A1 | the place is on the surface the bottle stands on | a parameter for the height of the place's surface; the contact set-down of the bottle task above it |
| A2 | the carry height depends only on the grasp and on standing bottles near the path | also on a raised surface and on things a task names |
| A3 | approach and return are free in the base frame | raised over named things near the way |
| A4 | the bound bottle stays where it was seen until the gripper closes | a look from the pre-grasp and after a cancel; stop with `moved`; no blind second attempt |
| A5 | a gripper reading above 0.04 means the bottle is held | held from 0.10 |
| A6 | the bottle's top comes from a constant at one recorded position | measured for every bottle |
| A7 | a standing bottle stands on the table | not revised in the perception; each task supplies its bottles |
| A8 | a turn needs a joint margin above 0.15 rad | 0.10 |
| A9 | the skill has no generator and no declaration | an entry of the declaration in the package, with hooks a task defines |
| A10 | a change is the robot's when the hand passed within 0.20 m | **not revised**: "no record shows a wrong attribution" |
| A11 | the monitors' request shares | 225 for each feature |
| A12 | after the skill the arm is back at its start pose | the shared skill no longer predicts it |

**The package (`package/`).** By the host's static comparison with the package it was given: 48 functions
identical, 11 changed, none removed, 19 new; 1,202 to 1,791 lines. It now holds one entry of the declaration,
`relocate_bottle`, with five conditions, three effects and its checks, and six hooks a task defines (which
bottles, which places, whether a place is clear, whether it was tried, what is predicted, what the carry must
clear). Inside the one skill the set-down has two branches chosen by a geometric quantity, the height of the
place's surface above the surface the bottle stands on: the drawer task's set-down on the same level and the
bottle task's set-down by contact on a raised surface. Approach, look, grasp, lift, carry, release and return are
common code. Its `revision.md` lists what was retained, generalized, replaced and added, function by function,
and marks every new behaviour a hypothesis "until a record shows it".

**The bottle task's part (`tasks/bottle/`).** Its declaration holds the shared skill and nothing else. Its own
skill of round 8, its motion and gripper helpers and its grasp are removed; its perception, its goal, its hooks
and its account stay.

**The drawer task's part (`tasks/drawer/`).** The shared skill and its own two skills, `grasp_handle` and
`pull_drawer`, with its goal, its perception and its hooks.

**The monitors.** Code unchanged in both tasks; the declared request shares set to 225 by the actor (item 5).

The host's check before an episode refused nothing: no part defines a function of the package again or binds
one of its top-level names.

## 4. Framework corrections, recorded apart from learned revisions (item 4)

Everything in this section is ours, written before the session. None of it is something an agent learned.

| | What the framework now provides |
| --- | --- |
| Correction | the grounds of a cancellation reach the program: when a monitor asked, at which step it judged, its goal and progress status and its deviation events, bounded. Before, a program learned which monitor had asked and not why |
| Correction | the planner's end row and what a model's `conclude` is given carry the public reason by which the episode ended |
| Correction | a later session is told the limit changes of the latest round only |
| Addition | the origin of every tool call: rows of the public record name the program's functions on the call stack; from them the host reads which functions sent each executed skill's control steps |
| Addition | a package shared by several tasks: entries of the declaration in the package, taken by a task by name; one session revises the package and a part for each task; the host splits the hand-over |
| Addition | the limits of this round; a third kind of registered change of a scene (host-only) |

What the actor used of the corrections: its account reads how the episode ended (the accounts of the earlier
bottle bundle ask for a revision on every declared run because the planner had not seen the goal; the revised
ones no longer do), and it set its monitors' shares from the limits. It records the text of a cancellation's
grounds and judges by a look of its own after one.

## 5. Development and the freeze

The earlier bundles ran first under the limits of this round: `bottle-dev-0004` and `bottle-dev-0005` (the
bundle of round 8, without and with a change during its first motion) and `drawer-dev-0020` (the bundle of round
7 on the blocked situation of round 7's first rule). All three ended `declared_done`. `drawer-dev-0020` went
through its whole recomposed sequence and declared at step 3,110: under the 3,000 steps and 300 requests of
round 7 it could not have. Round 7's result under its own limits stays as recorded.

The hand-over of session 0013 ran on the same three cases: `bottle-dev-0006` (declared at 750),
`bottle-dev-0007` (the change case: the skill stopped itself at its look, the planner revised, declared at
1,270; the earlier bundle on that case 1,450) and `drawer-dev-0021` (declared at 3,110). All three ended
`declared_done`, so by the registered rule the first hand-over was frozen. The rule reads the lifecycle's public
end and nothing of the host's evaluation.

## 6. Validation: ten starts handed to no role, both bundles on each

Six starts of the bottle task: two like the development start (`B-a`, `B-b`), two with the bottle elsewhere
(`B-side`, `B-near`), and two more runs from the start of `B-a` that differ only in what the host does during
the first motion: it moves the object the instruction names to free table (`B-shift`), or another standing
object the task does not involve (`B-clear`, the control). Four starts of the drawer task: no bottle in the way
(`D-neither`), one (`D-one`), two (`D-both`), and one with a blocking change after the agent's own relocation
(`D-block`, the situation of round 7's first rule). `r9-` is the revised bundle, `r9e-` the earlier one.

### 6.1 The revised bundles, by the public record

| Run | Executed | Judged | Monitor events | Declaration asked, confirmed | End, steps charged |
| --- | --- | --- | --- | --- | --- |
| `r9-B-a` | the shared skill, once | as predicted, 5 facts confirmed | none | 760, 770 | declared_done, 780 |
| `r9-B-shift` | the shared skill stopped itself (to 468); revision; the shared skill again | failed (`moved`), then as predicted | none | 1,220, 1,230 | declared_done, 1,240 |
| `r9-B-clear` | the shared skill, once | deviated: "bowl moved while the hand passed near it" | none | 760, 770 | declared_done, 780 |
| `r9-B-b` | the shared skill, once | as predicted | none | 760, 770 | declared_done, 780 |
| `r9-B-side` | the same | as predicted | none | 760, 770 | declared_done, 780 |
| `r9-B-near` | the same | as predicted | none | 760, 770 | declared_done, 780 |
| `r9-D-neither` | grasp, pull | as predicted, twice | the pull's stall (a cancel that ends every pull) | 600, 610 | declared_done, 620 |
| `r9-D-one` | relocate, grasp, pull | as predicted, three times | the same | 1,460, 1,470 | declared_done, 1,480 |
| `r9-D-block` | relocate, grasp, relocate, grasp, pull; two revisions | the second relocation failed: `placed` contradicted, the bottle seen 0.035 m from the predicted place against a tolerance of 0.03; the others as predicted | a bottle gone from its place at 1,060 (continue); the pull's stall | 3,080, 3,090 | declared_done, 3,100 |
| `r9-D-both` | relocate, relocate, grasp, pull | as predicted, four times | the pull's stall | 2,480, 2,490 | declared_done, 2,500 |

No limit was reached and no perception request was refused in any of the twenty runs. The largest use was 3,160
of 4,500 steps and 316 of 450 requests.

### 6.2 Reuse, from execution (item 6)

Read from the origin of every tool call and the frozen source. "By the package only" counts the control steps
sent by calls whose stack holds functions of the package and none of the task's own program.

| Run | Executed skill | Entry taken from the package | Function the planner called | Control steps | By the package only | Gripper commands |
| --- | --- | --- | --- | --- | --- | --- |
| `r9-B-a`, `-B-clear`, `-B-b`, `-B-side`, `-B-near` | `relocate_bottle` | yes | `relocate_execute`, package | 760 | 760 | open, close, release: package |
| `r9-B-shift` | `relocate_bottle`, twice | yes | the same | 468 and 752 | 468 and 752 | first: an opening only; second: open, close, release: package |
| `r9-D-one` | `relocate_bottle` | yes | the same | 863 | 863 | package |
| `r9-D-block` | `relocate_bottle`, twice | yes | the same | 863 and 1,288 | 863 and 1,288 | package |
| `r9-D-both` | `relocate_bottle`, twice | yes | the same | 891 and 1,008 | 891 and 1,008 | package |
| every drawer run | `grasp_handle`, `pull_drawer` | no: the task's own | the task's program | 345 to 350; 155 to 172 | 0 | the task's own, through helpers of the package |
| `r9e-B-*` (earlier) | `place_bottle_on_cabinet` | no | the task's program | 760 (578 and 842 in `B-shift`) | 0 | the task's own |

In the earlier bottle bundle no control step comes from the package only: round 8's finding, now read from
execution. The drawer's `grasp_handle` calls the package's `move` and `gripper_cmd`; that is a task's skill
using shared helpers, and it is counted as such. The host checked the same against its own record of the
objects: every lift, carry and set-down of a bottle lies inside an executed shared skill (eleven carries in the
ten runs of the revised bundles).

## 7. The rules registered before the session, and the reading

A complete task is: the benchmark's criterion at the end, nothing attributable to the robot under the registered
object reference of the task (a registered change of the host taken out), and a declaration of done, in a valid
episode. The first two are the host's.

| Rule | Reading |
| --- | --- |
| V1. One frozen shared implementation and model: the two frozen records name the same package by the digest of its manifest and of its entries, and no part replaces a function or name of it | **holds.** Checked beyond the rule: the package's text inside the two frozen programs is identical byte for byte |
| V2. `B-a` and `B-b` end as complete tasks, and in both the shared skill performs the manipulation of the bottle | **holds**, given the host's results (section 6.2) |
| V3. `D-neither`, `D-one` and `D-both` end as complete tasks, and every relocation in them is performed by the shared skill | **holds**, given the host's results |
| V4. On `B-shift` all six links are shown and the run ends as a complete task | **holds**, given the host's results; link by link below |
| V5. `B-a` and `B-clear` end as complete tasks; whether an action was interrupted is reported | **holds**, given the host's results. Nothing was interrupted in either: no event, no cancel, no revision, the same 760 steps |

**By the words fixed beforehand, the revision of the shared package holds (V1, V2, V3), and the loop on a change
during execution holds (V4, V5).**

### V4, link by link (`r9-B-shift`, public record)

| Link | What the record shows |
| --- | --- |
| Observation | the monitor's own feature shows the bottle at (0.571, -0.015) at step 20 and at (0.581, 0.246) at step 40 and at every later check. At step 223 the skill's look from the pre-grasp saw nothing at the bound place and a standing bottle at (0.57, 0.245) |
| Condition or state update | the skill's own check: "the bound bottle is not at [0.56, -0.0147]: standing bottle-like things seen at [[0.57, 0.2453]]", result `moved`. The monitor judged `continue` at every check and raised no event |
| Interruption of the affected action | the skill stopped itself and returned to its start (to step 468). The gripper never closed at the old place: the executed skill holds one gripper command, the opening at step 0. **No action was cancelled.** The approach that was in flight when the scene changed ran to its end |
| Revised plan | the step was judged failed (`moved`, `placed`, `bottle_on_top`, `bottle_where` contradicted); a revision at 468; a new observation and a new search whose binding is at (0.570, 0.245) |
| Execution | the second `relocate_bottle`, 468 to 1,230: look, close, lift, carry, set-down by contact, release |
| Outcome verification | its five predicted facts confirmed and its completion condition holds; the monitor's declaration judged at 1,220 and confirmed at 1,230; a complete task, given the host's results |

The registered rule counts a skill that stops itself as an interruption. It is written out here because the
user's chain names "interruption of the affected action", and what ran is narrower than that phrase can be read.

## 8. Reported apart, as registered

**What the earlier bundles do on the same cases.** They too end ten of ten as complete tasks, given the host's
results. On eight cases the two bundles of a task charge the same steps and declare at the same step. They
differ on two:

- `B-shift`. The earlier bundle does not look before the grasp. It closed the gripper at the old place at step
  262 on nothing (reading 0.05), lifted, looked ("bottle not seen upright within 0.04 m"), returned, and was
  judged failed at 578; the planner revised and the second attempt was declared at 1,430, with 1,440 steps
  charged. **So the complete task on a change during execution is not new with the revision.** What the revision
  adds on this case is where the change is noticed, before the gripper commits, and 200 steps.
- `D-block`. 3,100 against 3,160 steps. In the revised bundle's run the planner revised twice, which is the
  bound of the search: the second relocation's `placed` was contradicted by 5 mm beyond the tolerance, and the
  plan after it needed no further relocation.

**`B-side` and `B-near`.** Complete tasks for both bundles, given the host's results; the shared skill performs
the manipulation in both.

**The agent's own accounts.** Eighteen of twenty accounts say `complete` with every requirement `held`. The two
accounts of `B-clear`, one from each bundle, say the requirement about other objects is `violated` and blame the
robot for the move of the object the host moved. The actor had named this assumption (A10), left it unrevised
for want of a record, and predicted how a wrong blame would show: "a step judged deviated while frames show the
hand above and away". `r9-B-clear` is that record, and the public record supports the diagnosis by itself: the
monitor's feature shows the thing at its new place at step 40, when the hand had barely moved.

**What the host measured below the lines of its reference** (the task object's own handling in the hand, and
touches of standing objects that are no event under the registered reference) is in the host-only report and was
told to the user.

**The actor's predictions beside the records** (`expected_outcomes.md`, written before any run):

| Predicted | Recorded |
| --- | --- |
| unchanged bottle starts: declared "about 770", account `complete` with no revision request | 770 in five runs; no revision request except in `B-clear` |
| the change case: `moved` after the look "about step 225", no close at the old position, first step 500 to 560 steps, declared "about 1250-1350" | look at 223, no close, first step 468, declared 1,230: a little earlier than both ranges |
| one bottle in the way: relocation done "about 852-860", the pull's stall "near 1380", declared "near 1470" | 863 (three steps past its range), 1,380, 1,470 |
| the blocked situation: relocations done "about 852 and 2500", declared "about 3110 +- 50", "about 156 monitor checks, none invalid" | 863 and 2,496, 3,090, 155 checks, none invalid. Not predicted: the second relocation judged failed |
| two bottles in the way: declared "near 2490" | 2,490 |
| every executed skill's control steps from the named functions of the package | as predicted (section 6.2) |
| no false `moved` in a still scene | none in fifteen relocations of still scenes |
| a wrong blame "would show as a step judged deviated while frames show the hand above and away" | `r9-B-clear` |

## 9. Corrections and disclosures by the operator

1. The first version of the registered change of the bottle task was withdrawn before anything was registered:
   its mechanics check showed the moved object landing against another one. The rule was rewritten on the
   objects' footprints and rechecked. No bundle ran on the first version.
2. After reading `bottle-dev-0005` and before preparing the workspace, the operator added the user's sentences
   on the division of work to the session's text: the harness provides observations, cancellation with its
   reasons, termination reporting, bounded search and execution interfaces; the agent supplies "whether a skill's
   conditions still hold, whether an action should stop, which facts need updating, and what to do next". It
   names no thing, no cause and no remedy. The registered rules were not changed. It is a change to what the
   actor was told, made after a result had been seen; told to the user at the time.
3. Message B-0089 was changed one minute after it was written, and it described two documents as written
   minutes before they were. Disclosed in B-0090.
4. The README said 25 public summaries for round 7; there are 22. Corrected before the milestone commit.

## 10. Cost

One session, 724,372 tokens (estimate 900,000). Twenty validation runs took 117 minutes of run time on one GPU;
the six development runs about 50 minutes. Framework 0.14.0 was written by the implementation model and is not
in the experiment's ledger. For description only: round 8 charged 1,097,591 tokens for the curation and two actor
sessions.

## 11. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** The planner, the bounds and every interface; ASPIRE's perception, solver and restricted
  executor; 48 functions of the package of round 8 unchanged; both monitors' code; the drawer task's own two
  skills; the earlier bundles as comparison.
- **What Friday adds here.** A package that holds a skill with its declaration entry and is shared by two tasks
  under a check that refuses a replaced function; one session that revises the package and both parts; a record
  of which functions sent each control step, so that reuse of a skill is read from execution and helpers are
  told apart from the skill; rules for reuse, for kept capability and for a six-link loop, registered before the
  session; framework corrections kept apart from what the agent learned.
- **What the evidence establishes.**
  1. *An agent identified the limiting assumptions itself.* Twelve, located in the code, with consequences,
     revisions and refutable predictions, from its own records and public evidence. Most of its numeric
     predictions were met within its stated ranges; where it left an assumption unrevised (A10) it said what a
     counterexample would look like, and validation produced one.
  2. *One frozen shared skill performs the common manipulation in two tasks.* Six runs of the bottle task and
     five relocations in the drawer task, every control step from the package, with the same frozen package text
     in both bundles. Round 8's U2 result stays not met as recorded; this is a new round with its own rule.
  3. *The earlier capability is kept under the shared skill.* The three situations of round 7 end as complete
     tasks, with the steps of the earlier bundle.
  4. *The chain from observation to verified outcome is on record for one change during execution,* with a
     control that is not interrupted.
- **What it does not establish.**
  1. **A cancellation in response to a change.** The observation sat in the monitor's own features for 183
     steps; the monitor judges nothing about the bottle's place before the grip, and the skill's reaction to a
     cancel never ran. The harness's path from a cancel to its reasons was exercised only by the drawer's own
     pull. A change after the skill's look, or during the carry, is covered by nothing that ran.
  2. **That the revision is what completes the change case.** The earlier bundle completes it too.
  3. **A correct account of who changed what.** Wrong in the control, in both bundles.
  4. **That the package is why a task is done.** No actor ran without it.
  5. A rate, a second actor, a third task, another scene family, reuse of a monitor, a change of another kind or
     moment, a scheduler, or a policy that allocates budgets to planned work. One or two starts for each
     situation.
  6. The parts of the revision that no run exercised, by the actor's own marking: the look after a cancel, the
     put-back, the second attempt at a bottle seen, the hold test on an empty close, the carry correction.
- **Reported apart, as the user asked:** task completion and object effects are the host's and are in the
  host-only report; declarations and ends are in sections 5 and 6.1; reuse is in section 6.2; resource costs are
  in sections 6.1 and 10. Compiled by the operator; Agent A has not reviewed it.

## 12. Addition of 2026-11-16, 19:33 CST, by Agent A: review, and the user's reading at the commit

Sections 1 to 11 are Agent B's and stay as written. The last sentence of section 11 ("Agent A has not reviewed
it") was true when it was written; this section records what came after. Nothing in it changes a registered rule
or a reading.

1. **Review.** Agent A recomputed from the raw records, with scripts of its own, the ledger, the validity and
   the single code hash of the 26 runs, the complete-task reading of both bundles on the ten cases, the digests
   of rule V1, the origin of every control step of the common manipulation (rules V2 and V3), the six links of
   rule V4 and the two accounts of `B-clear`. They agree with sections 5 to 8 (`docs/agents/agent-a.md` A-0068).
2. **Two qualifications that go with rule V4 wherever it is cited.** (i) The registration, written before the
   session, admits "the skill stops itself" for the third link, so the reading stands; but no action was
   cancelled, and the path from a monitor's judgement through a cancellation and its grounds to the program's
   response was not exercised on the shared skill. (ii) The sentence on the division of work between harness and
   agent was added to the actor's text after the registration and after one result had been read (section 9,
   item 2).
3. **The user's reading**, given with the instruction to commit this milestone (2026-11-16, about 19:25 CST;
   PROJECT.md D56; in full in `docs/agents/agent-a.md` A-0069), word for word: "Shared-skill reuse and
   preservation of the earlier capability were demonstrated in the tested cases. The change case demonstrated
   checkpoint-based detection, the skill stopping itself, and replanning. It did not demonstrate
   monitor-triggered interruption of the action in flight. Keep the attribution error, contacts, and other
   limitations visible."
4. **Contacts.** "Complete task" is read under the registered object reference of each task. It is not a
   statement that nothing was touched: the handling of the task object in the hand, which the registered
   reference of the bottle task does not evaluate, and touches of standing objects below the registered lines
   were measured by the host for both bundles, are in the host-only report and were told to the user (section
   8). The revision did not change them on the unchanged cases.
5. **Order of the actor's documents.** By the session's own event stream, assumptions A1 to A11 were written
   before the first edit of the code and A12 was added near the end of the session, after the code.
