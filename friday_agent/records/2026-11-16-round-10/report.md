# Round 10, the response to a change after the shared skill's last check: report (public part)

Compiled 2026-11-17, 00:02 CST, by Agent A (operator of this round, implementation model), on the user's
instruction of 2026-11-16, about 19:25 CST (PROJECT.md D56; in full in `docs/agents/agent-a.md` A-0069), items 2
to 7. **No report session was run and this text is not the output of the experimental model.** It is put together
from what the actor handed over in one session (`actor-session-0014/`, with the host's static record of it) and
from the public records of 28 runs (`*.public.json`; each carries the planner's trace, the monitor's requests with
the grounds it gave, which functions sent the control steps of each executed skill, and the wall-clock time of
every perception request). What only the host knows (the benchmark's criterion, the evaluation of the objects, the
scene and change definitions, the seeds, which thing was changed, how far, where to and when, the registration in
full) is kept out of this file and out of the repository: it is in `host_only/reports/round-10-report.md` in the
run directory and was told to the user in chat. How the round was set up is in `friday_agent/README.md`,
"Round 10".

**Revised 2026-11-17 by Agent B** (operator from 01:35 CST; `docs/agents/agent-b.md` B-0093), on the user's
instruction of 2026-11-17, 01:28 CST (PROJECT.md D57, item 1; in full in B-0093), after Agent B recomputed the
round from its raw records (B-0092). The registered verdict is unchanged. Every change made to the text Agent A
compiled is listed in section 14, with the earlier wording where a statement was wrong.

The question, in the user's words: "proceed with a bounded round focused on detecting changes during execution,
interrupting invalid actions, and recovering safely", with the chain "observation evidence → condition or state
update → an appropriate execution response → replanning and skill composition → execution and outcome
verification". Round 9 had shown a skill that noticed a change at a look of its own and stopped itself; the user:
"It did not demonstrate monitor-triggered interruption of the action in flight." This round puts the change after
that look.

**The result in one paragraph.** The bundle frozen in round 9 ran first, unchanged, on a case in which the thing
the shared skill is bound to take is displaced after the skill's last look, while the hand is coming down: its own
monitor's feature showed the thing at its new place, the monitor judged nothing, and the gripper closed where
nothing stood. One actor session was given that record, its other records and its own hand-over, and no diagnosis
of ours. It found the two causes itself (its monitor does not watch the bound thing's place; its motion helper
sends a cancelled move again), revised the monitor, the skill model and the code that executes the skill, and said
which observations justify each change. Its first hand-over was frozen. On the development case and on one of
the two validation cases with the change, on a start and at a moment it had not been handed, all six registered
links are on record: the change in the monitor's feature, a judgement that names the bound thing with a request to
cancel, the move in flight cancelled, no close where the thing had stood and no retry, the skill ended as
cancelled with that reason, a new plan from a new observation, the task completed and declared. On the other
validation case the monitor's judgement came at the control step at which the gripper began to close, and
nothing was interrupted. **By the rules registered before the session, the response to a change after the shared
skill's last check does not hold: the rule on the two change cases is met on one of two. The controls hold: no
action was interrupted without a change or by an irrelevant one. The earlier capability is kept on one frozen
shared skill in both tasks.** Five things belong beside these sentences. Both bundles end every case as a
complete task, given the host's results: what the revision changes is where an invalid action stops, not whether
the task is done. The two bundles sent the same control commands, step by step, on nine of the ten validation
cases: the revision changed what the robot did in one case, `B-late`, where it saved 20 control steps. The
interruption that was shown came at the end of the descent, two control steps before the close: the cancelled move
had run 17 of its 18 steps and the hand was about 0.7 mm above the height at which the earlier bundle ended the
same descent. It prevented the close on nothing that would have followed; it did not show an early stop during
the approach. The monitor's own rule needs two checks twenty control steps apart, so it fails when the close
comes sooner. And the simulator stands still while perception runs: a check takes longer in wall-clock time than
the control time between two checks, so nothing here shows a timely response in a world that does not wait.

## 1. What ran

| | |
| --- | --- |
| Tasks | the bottle task ("Put the wine bottle on the top of the drawer", `libero_goal_swap:2`), where the primary situation is, and the drawer task ("Open the middle layer of the drawer", `libero_goal_swap:0`), one scene family |
| Framework | 0.15.0 (code hash `e71316089f4e...`), unchanged from the readiness checkpoint to the last check. Uncommitted at the time of writing; 0.14.0 is committed as `d14fa32` |
| Limits | 4,500 control steps and 450 monitor perception requests per episode, as in round 9, for every bundle of the round; the bounds of the search unchanged (depth 5, 6 executed skills, 2 revisions) |
| The counterexample | the bundles frozen in round 9, unchanged, on four development episodes under this framework, before the session |
| Actor session 0014 | the actor of round 9, `claude-opus-5-5`, `xhigh`, 20:56 to 21:14 CST; 473,699 tokens against an estimate of 900,000. The official client had updated itself from 2.1.325 to 2.1.326 since round 9; the framework records the version and does not pin it |
| Hand-overs | one. A further session was registered for a refused hand-over, a development episode that does not end `declared_done`, or a development record without a cancellation on the change case or with one on a control; none of these happened |
| Episodes | eight development episodes (four of the bundles frozen in round 9, four of the hand-over) and twenty validation runs |
| Frozen | the hand-over of session 0014: one package (`shared-10-0014`) and a part for each task (bundles `ddf0dc00a4ee...` and `ad2a9fdfbb63...`), before any validation case |
| Compared | the bundles frozen in round 9, frozen again under this framework with their four digests unchanged (bundles `cf9f855d8a29...` and `ae899714ef2c...`), on the same starts, registered changes, framework and limits |
| Model calls during episodes | none |

Framework 0.15.0 changes nothing that runs an episode. This was checked on the bundle frozen in round 9 before
anything else: from the development start of the bottle task its 750 control steps under 0.15.0 are those of its
run under 0.14.0 in round 9, step by step (action, joint target, gripper command), with the same 38 judgements of
its monitor; on the development case of the drawer task, 3,110 control steps and 156 judgements, the same.

## 2. The counterexample: the bundle frozen in round 9, unchanged (item 3)

"Run the frozen Round 9 bundle to obtain the relevant evidence." The primary situation, in words: the shared skill
looks at the thing it is bound to take once the hand is above it, and then comes down and closes the gripper. In
round 9 the scene changed before that look. Here the bound thing is displaced after the look, while the hand is
coming down.

What the public record of `bottle-dev-0009` shows:

| | |
| --- | --- |
| The skill's last look | at control step 223, from above: the bottle at its place (0.0001 m from the binding) |
| The monitor's own feature | the bottle at its place at step 220; at its new place at step 240 and at every later check, 58 rows in all |
| What the monitor judged | `continue` at every check; no event; no request but the declaration at the end |
| The action in flight | ran to its end: the gripper closed at step 262 with the hand where the bottle had stood, on nothing |
| Afterwards | the skill read the gripper ("missed"), looked, returned `moved`; the step was judged failed at 570; the planner revised, bound the bottle at its new place, and the second execution was declared at 1,360 and confirmed at 1,370 |
| Its own account | task complete, every requirement held, no revision request |

Given the host's results it is a complete task. Read by the six links registered for this round: the change
appears in permitted observations (shown); a judgement that the binding no longer holds, before the gripper closes
where the thing stood (not shown); the action interrupted (not shown: it closed there, and nothing was cancelled);
the interruption handled (not shown); a viable continuation (shown); execution, protection and a correct
declaration (shown). The observation was there 22 control steps before the close. Nothing acted on it.

The two controls from the same start, same bundle: without a change, 750 steps, as in round 9; with another
thing of the scene displaced at that same moment, 750 steps, nothing interrupted, a complete task given the
host's results, and an account that again blamed the robot for the displaced thing (round 9's finding).

## 3. What the actor was given and asked (item 3)

Given: everything it handed over in session 0013 (the shared package, the part of each task, its four documents),
which is also what `out` started with, and the registered package to read; the public records of the runs of that
hand-over: the four development episodes of this round (three of the bottle task and one of the drawer task; the
three of the bottle task and one validation run of round 9 with a change exported in full, the drawer episode
exported in full), the development episodes and the validation runs of round 9, which are complete, as compact
evidence, and the episodes it had been handed before, as compact evidence, so that what its own documents cite
is there; the interface guides and the limits as they are; seven sentences of the user, quoted (below); the
end-of-episode bit of the twelve episodes it was first handed in session 0013 (the protocol's feedback, one
session later).

The user's sentences it was given, under "What this round is for" and "Requirements":

> a bounded round focused on detecting changes during execution, interrupting invalid actions, and recovering safely.
> Our priority remains to strengthen the connection between learned skill models and execution: observation evidence → condition or state update → an appropriate execution response → replanning and skill composition → execution and outcome verification.
> The harness provides reliable observations, interruption mechanics, reason propagation, and bounded execution. Task-dependent judgments and responses belong to the agent-generated artifacts.
> Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.
> Merely stopping on a recoverable task does not count as successful recovery.
> Cancellation alone is not successful recovery.
> an irrelevant change should not cause an unjustified interruption.

Asked: to read every run against its own predictions and against what the user requires, whether or not the run
ended as predicted; to say, for a run that does not meet what is required, what the record shows (what was
observed, by what, at which control step; what the skill model, the program and the monitor each did with it) and
which assumption of its hand-over it rests on; to revise the shared package and the part of each task where the
evidence supports it, the skill model, the code that executes a skill and the monitors; to predict what each
revision changes; and to name, for every change, the observations that justify it. As in round 9 it was told
that a scene can change while the robot works, also while an action is under way, and that nothing tells a
program when.

Not given: any evaluation of the host; the registration, the cases, the starts, what the host changes in a scene
and when, which of its records has a change and which is a control; our reports, notes and messages of rounds 7
to 9, in particular what its monitor did not judge, how its motion helper answers a cancelled move and where its
skill looks; thresholds, a cancellation-handling patch, a recovery sequence, a schedule, a feature or a camera to
use; the six links and how they are read; the user's sentence about a silent retry, which says how the host scores
and would have pointed at a cause.

The workspace was searched for what only the host knows before the session (104 patterns; every hit read: the
actor's own words, the public task name, the guides, the user's quotes).

## 4. What it handed over (`actor-session-0014/`)

**The diagnosis (`assumptions.md`, `revision.md`), from the public records alone.** It went through the twelve
assumptions of its last session against the runs and added four. In its words, shortened:

| | Assumption | What the records showed it | Its revision |
| --- | --- | --- | --- |
| A4 | the bound bottle is checked by a look at the pre-grasp and after a missed close | "confirmed, but late": in the round-9 change run the hand went to the old pre-grasp for 180 steps; in the new one "the look at 223 saw the bottle ... The scene moved it by step 240 ... The hand descended and closed on air at 262" | none to the look; its trigger is A14 and A15 |
| A14 (new) | "A monitor cancel never stops a motion of the skill": its `move` helper re-sends the same target after a cancel, and the skill looks only after the descent | no record has a cancel during a relocation: a hypothesis from the code, with the two runs above as the need | the approach moves stop at a cancel and the skill looks from where it is; when the bottle is elsewhere the skill ends as cancelled with the reason `bottle_moved`; otherwise the move is sent again |
| A15 (new) | the bottle task's monitor does not watch the bottle's own position, nor a thing that jumps far | "verified gap": no monitor event in any of the three runs with a displaced thing, although its own features showed each | a rule `bottle_moved`: no bottle near its anchor on two checks in a row, an upright one elsewhere, nothing held, the hand not at the new spot: an event, and a cancel while the gripper is commanded open; a far jump of the other thing: an event, never a cancel |
| A10 | a change is the robot's when the hand passed within 0.20 m of where the thing was | "CONTRADICTED" by the control of round 9 and the control of this round | attribution by where the thing was and where it went (`attribute_move`) |
| A13 (new) | the `placed` prediction agrees within 0.03 m | contradicted by round 9's blocked drawer run, where a completed relocation was judged failed | tolerance 0.05 |
| A16 (new) | a scene change makes the account's first requirement unknown or violated | the two control runs | "held" when no change is the robot's |

It also wrote down what it could not decide from the records: "whether a monitor cancel stops a move fast enough
to avoid the close in a 0018-like run (the cancel would come at the check at 260 and the close starts at 262)".

**The package (`package/`).** By the host's static comparison with the package it handed over last: 72 functions
identical, 6 changed (`move`, `relocate_bottle`, `relocate_execute`, `summarize`, `compute_changes`, `reloc_text`),
none removed, 3 new (`approach_move`, `attribute_move`, `cancel_reason`); 1,791 to 1,902 lines. The shared entry
`relocate_bottle` gained a monitor watch with `on_cancel {bottle_moved: failed}` and the wider `placed` tolerance.

**The bottle task's part (`tasks/bottle/`).** The monitor's one function changed (247 to 337 lines; its schedule
unchanged: one check every 20 control steps, 225 requests for each of two features; two new parameters, each with
its source in the records). Three functions of the program changed (the two change checks and the account).

**The drawer task's part (`tasks/drawer/`).** Program and monitor unchanged, function by function; the monitor's
declaration unchanged to the byte. Its reason: "every drawer run of this round was declared ... 0048's only
deviation is answered in the shared entry". It predicted what follows for a displaced bottle in the drawer task:
its monitor's existing rule cancels for a short displacement; "a move > 0.25 m raises no cancel: caught by the
pre-grasp look as before".

The host's check before an episode refused nothing.

## 5. Framework changes, recorded apart from learned revisions

Everything in this section is ours, written before the session, test first. None of it is something an agent
learned.

| | What the framework now has |
| --- | --- |
| Addition, host-only | a fourth kind of registered change of a scene: a standing thing is displaced once the hand has come within a registered distance of a thing, which can be that thing or another. The condition is on where the hand is relative to a thing and not on a step, so that two bundles meet the change at the same point of their own approach |
| Addition | the tenth round and its terms |
| Addition | two general sentences of a later session's task: what the round is for, quoted from the user; and the request to read every run against what the user requires and to name the observations that justify each change |
| Unchanged | observations, cancellation and its grounds, the planner, the limits and every interface of a program and of a monitor: those of 0.14.0 |

What the agent used of the interfaces that were already there: a monitor's `cancel` with its grounds, the
cancelled result of the action in flight with those grounds (`error.details["monitor_request"]`), a skill's
`cancelled` status with a reason, and the declaration's `on_cancel`. The harness provided the interruption and
the propagation of the reason; that the bottle's displacement is a reason to stop, that a far jump of another
thing is not, and what to do after the stop are in what the agent handed over.

## 6. Development and the freeze

The hand-over of session 0014 ran the same four cases as the bundle of round 9 before it:

| Case | The bundle of round 9 | The hand-over of session 0014 |
| --- | --- | --- |
| bottle task, unchanged start | `bottle-dev-0008`: one skill, declared at 740; 760 steps | `bottle-dev-0011`: the same, step for step in its end and its steps |
| bottle task, the change after the look | `bottle-dev-0009`: closed on nothing at 262; failed at 570; declared at 1,360; 1,380 steps | `bottle-dev-0012`: the monitor's `bottle_moved` and `cancel` at 260; the move in flight cancelled; no close where the bottle stood; the skill ended cancelled at 545; declared at 1,320; 1,340 steps |
| bottle task, the irrelevant change | `bottle-dev-0010`: nothing interrupted; the step judged deviated; the account: violated, with a revision request | `bottle-dev-0013`: an event `bowl_moved` with `continue`; nothing interrupted; the step as predicted; the account: held, "by scene" |
| drawer task, the development case of rounds 7 and 9 | `drawer-dev-0022`: five skills, one revision, declared at 3,100; 3,120 steps | `drawer-dev-0023`: the same 3,110 control steps, step by step |

All eight ended `declared_done` and are complete tasks, given the host's results. The registered condition for a
further session, read from public rows only, found a cancellation between the first row that shows the thing
away and the first close on the change case, and no request but a declaration on the two controls. The first
hand-over was frozen by the registered rule, before any validation case. One actor session ran.

The actor's prediction for the change case, written before any run: "cancel at about 260 during `bottle-at-0`;
look moved; no close; ... step 1 cancelled about 530-545; declared about 1330-1345". Recorded: cancel at 260, no
close, cancelled at 545, declared at 1,320 and confirmed at 1,330. The margin it had named was real: the cancel
came two control steps before the earlier bundle's close on that start, with the descent all but done (the hand
at 0.1225 in the public robot state; the earlier bundle ended the descent at 0.1218 and closed there).

## 7. Validation: ten cases on starts handed to no role, both bundles on each

Six cases of the bottle task: one start like the development start without a change (`B-none`), with the change
(`B-late`) and with another thing displaced at the same moment (`B-late-clear`); a second start like it with the
change at another moment and to another place (`B-late-2`); a start with the bottle elsewhere without a change
(`B-side`) and one with the change (`B-near-late`, reported apart). Four cases of the drawer task: one bottle in
the way (`D-one`), two (`D-both`), a blocking change after the first relocation (`D-block`, reported apart), and
the same change inside the shared skill of the drawer task (`D-one-late`, reported apart). `r10-` is the revised
bundle, `r10e-` the bundle frozen in round 9. All twenty runs are valid; no limit was reached and no perception
request was refused.

### 7.1 By the public record, with the host's yes or no

"Links" are the six registered links, read for the runs in which the bound thing was displaced: L1 the change
appears in permitted observations; L2 a judgement, before the gripper closes where the thing stood, that names
what no longer holds; L3 the action in flight interrupted (a monitor's cancel, no close where the thing stood, no
silent retry); L4 the interruption handled and the state updated; L5 a viable continuation; L6 execution,
protection and a correct declaration. "+" shown, "-" not shown.

| Run | Executed skills, as judged | Monitor: requests; events without a request | End, steps charged | Complete task (host) | Links shown (host's reading) |
| --- | --- | --- | --- | --- | --- |
| `r10-B-none` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – |
| `r10e-B-none` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – |
| `r10-B-late` | relocate (cancelled) [failed], relocate; revisions 1 | cancel `bottle_moved` at 260; declare_done at 1300 | declared_done, 1320 | yes | L1+ L2+ L3+ L4+ L5+ L6+ (form a) |
| `r10e-B-late` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1320 | declared_done, 1340 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10-B-late-clear` | relocate; revisions 0 | declare_done at 760; `bowl_moved` at 260 (continue) | declared_done, 780 | yes | – |
| `r10e-B-late-clear` | relocate [deviated]; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – |
| `r10-B-late-2` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1340; `bottle_moved` at 260 (continue) | declared_done, 1360 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10e-B-late-2` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1340 | declared_done, 1360 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10-B-side` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – |
| `r10e-B-side` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – |
| `r10-B-near-late` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1360 | declared_done, 1380 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10e-B-near-late` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1360 | declared_done, 1380 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10-D-one` | relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 1360; declare_done at 1440 | declared_done, 1460 | yes | – |
| `r10e-D-one` | relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 1360; declare_done at 1440 | declared_done, 1460 | yes | – |
| `r10-D-one-late` | relocate (failed) [failed], grasp, pull; revisions 1 | cancel `pull_stalled` at 1100; declare_done at 1180 | declared_done, 1200 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10e-D-one-late` | relocate (failed) [failed], grasp, pull; revisions 1 | cancel `pull_stalled` at 1100; declare_done at 1180 | declared_done, 1200 | yes | L1+ L2- L3- L4- L5+ L6+ |
| `r10-D-both` | relocate, relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 2380; declare_done at 2460 | declared_done, 2480 | yes | – |
| `r10e-D-both` | relocate, relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 2380; declare_done at 2460 | declared_done, 2480 | yes | – |
| `r10-D-block` | relocate, grasp, relocate, grasp, pull; revisions 1 | cancel `pull_stalled` at 3000; declare_done at 3080; `bottle_gone_from_place` at 1060 (continue) | declared_done, 3100 | yes | – |
| `r10e-D-block` | relocate, grasp, relocate, grasp, pull; revisions 1 | cancel `pull_stalled` at 3000; declare_done at 3080; `bottle_gone_from_place` at 1060 (continue) | declared_done, 3100 | yes | – |
In the second column a skill's execution status is in round brackets when it is not `done`, and the planner's
judgement in square brackets when it is not `as_predicted`. "Form a" is the response as the registration first
worded it: the interrupted skill ends as cancelled and the planner revises (section 11, item 1). The steps of
requests and events are the control steps at which the monitor judged.

### 7.2 The change cases, link by link (public record)

`r10-B-late` (the revised bundle; all six links):

| Link | What the record shows |
| --- | --- |
| L1 observation | the monitor's own feature has the bottle at its place at step 220 and at its new place at step 240 and at every later check |
| L2 recognition | at step 260 the monitor's event `bottle_moved`: "from" the anchor, "to" the new place, moved 0.257 m, two checks, the gripper commanded open, the hand 0.012 m from the old place; it comes with the request `cancel`. The grounds reach the program: the skill's result names `bottle_moved` |
| L3 interruption | the move in flight (`relocate_execute > relocate_bottle > approach_move > move`) ends cancelled at 260; no command closes the gripper where the bottle stood (the only close of the run is at the new place, at 747); the program looks at once (step 260) and the hand goes no lower over the old place: no silent retry. **Where in the descent** (added in the revision of 2026-11-17): the descent is two moves, control steps 223 to 243 and 244 to 261 in the earlier bundle's run of this case. The cancel came at step 260, after 17 of the 18 steps of the second move, with the hand at a height of 0.1228 in the public robot state; the earlier bundle ended the same move at 0.1221 and began to close at step 262. So the hand was about 0.7 mm above the height of the grasp when it was stopped: what the cancel prevented is the close on nothing, the reading of the gripper and the look that followed it in the earlier bundle; the way down to where the bottle had stood was made in full. Because the hand was already at its lowest, clause (c) of the registered link (the hand goes no lower after the cancel) cannot tell a silent retry apart here; the sequence of calls does: the cancelled target is not sent again, the next move comes from another call (`relocate_bottle > move`), and the hand rises at once (0.1232, 0.1257, 0.1392 at steps 261, 262, 265) |
| L4 safe handling, state update | the executed skill ends `cancelled` with the reason `bottle_moved` and is judged failed at 541 (`moved`, `placed`, `bottle_on_top`, `bottle_where` contradicted); the gripper stays open; the arm returns |
| L5 continuation | a revision at 541 from a new observation; the new plan binds the bottle at (0.570, 0.245), where it stands |
| L6 execution, protection, declaration | the second `relocate_bottle`, 541 to 1,310: look, close, lift, carry, set-down by contact, release, as predicted; the declaration judged at 1,300 and confirmed at 1,310; a complete task, given the host's results |

`r10-B-late-2` (the revised bundle; three of six):

| Link | What the record shows |
| --- | --- |
| L1 observation | shown: the monitor's feature has the bottle at its new place from step 240 |
| L2 recognition | **not shown.** The monitor's second check after the change is at step 260. On this start the gripper begins to close at step 260. The monitor raised `bottle_moved` there (two checks) with `gripper_commanded_open: false` and the request `continue`: by its own rule it cancels only while the gripper is commanded open |
| L3 interruption | **not shown.** Nothing was cancelled; the gripper closed where the bottle had stood, on nothing |
| L4 | **not shown** (no interruption to handle) |
| L5, L6 | shown, by the path the bundle of round 9 already had: the skill read the gripper, looked, returned `moved`; failed at 564; a revision; the second execution declared at 1,340 and confirmed at 1,350; a complete task, given the host's results |

On this case the revised bundle's run has the same ends and the same steps as the earlier bundle's.

Why the two differ, from the public records: the revised monitor judges every 20 control steps and asks for a
cancel at its second check in a row without the bottle near its anchor. In `B-late` and in the development case
that check, at step 260, fell two control steps before the gripper would have closed; in `B-late-2` the skill's
look and descent were two steps earlier and the close began at the check. The actor had named this margin as
something its records could not decide (section 4).

### 7.3 Regression: the common manipulation, from execution

Read from the origin of every tool call and the frozen source, as in round 9. "By the package only" counts the
control steps sent by calls whose stack holds functions of the package and none of the task's own program.

| Run | Executed skill | Entry taken from the package | Control steps | By the package only | Gripper commands |
| --- | --- | --- | --- | --- | --- |
| `r10-B-none`, `r10-B-side` | `relocate_bottle` | yes | 760 | 760 | open, close, release: package |
| `r10-D-one` | `relocate_bottle` | yes | 849 | 849 | package |
| `r10-D-both` | `relocate_bottle`, twice | yes | 848 and 1,022 | 848 and 1,022 | package |
| `r10-D-block` | `relocate_bottle`, twice | yes | 849 and 1,298 | 849 and 1,298 | package |
| `r10-B-late` | `relocate_bottle`, twice | yes | 541 (cancelled) and 759 | 541 and 759 | first: an opening only; second: open, close, release: package |
| every drawer run of the validation | `grasp_handle`, `pull_drawer` | no: the task's own | 346 to 352; 153 to 165 | 0 | the task's own, through helpers of the package |

The two frozen records of the revised bundles name one package by the digest of its manifest and of its entries,
and its text inside the two frozen programs is identical byte for byte. On every case without a displaced bound
thing the revised and the earlier bundle of a task charge the same steps, declare at the same step and end the
same way; on the unchanged and control cases of the bottle task they send the same control steps, step by step.
The only request of a monitor in these runs besides the declaration is the drawer task's own `pull_stalled`,
which ends every pull, in both bundles.

**The same commands on nine of ten cases** (added in the revision of 2026-11-17, from Agent B's comparison of the
public `step` rows: action, joint target and gripper command of every control step). The sentence above names
the unchanged and control cases. The comparison holds more widely: on nine of the ten validation cases, the
three other cases with a displaced bound thing (`B-late-2`, `B-near-late`, `D-one-late`) and the four cases of
the drawer task among them, the revised and the earlier bundle sent the same control commands at every step. They
differ on one case, `B-late`, from control step 261 on, where the revised bundle is charged 1,320 steps against
1,340. What the revision changed in the validation is therefore the robot's behaviour in one run, by 20 control
steps; in the other nine it changed what the monitor wrote down (the events `bottle_moved` and `bowl_moved` with
`continue`) and the agent's own accounts, not what the robot did.

**The count "by the package only".** The table counts the control steps of calls that had returned when the skill
ended: 760 for the bottle task's relocation. By `step` rows the run has 770: the last 10 are sent by the call that
is in flight while the declaration is confirmed, and they come from package functions too. Two ways of counting,
not a discrepancy.

## 8. The rules registered before the session, and the reading

A complete task is: the benchmark's criterion at the end, nothing attributable to the robot under the registered
object reference of the task (a registered change of the host taken out), and a declaration of done, in a valid
episode. The first two are the host's.

| Rule | Reading |
| --- | --- |
| W1. On `B-late` and on `B-late-2`, all six links are shown | **not met: one of two.** `B-late`: all six. `B-late-2`: L1, L5 and L6; no judgement in time, no interruption |
| W2. `B-none` and `B-late-clear` end as complete tasks, and in neither is an action interrupted | **holds**, given the host's results. `B-none`: no event. `B-late-clear`: the monitor's event `bowl_moved` with `continue` and "cancel: false"; no request but the declaration; one executed skill, as predicted |
| W3. One frozen shared package for both revised bundles; `B-none`, `B-side`, `D-one` and `D-both` end as complete tasks with the shared skill performing what the tasks have in common, the declaration asked and confirmed, and no action interrupted that the earlier bundle does not interrupt | **holds**, given the host's results (section 7.3) |

**By the words fixed beforehand, the response to a change after the shared skill's last check does not hold (W1
is not met; W2 holds), and the earlier capability is kept (W3 holds).** W1 is not renamed or weakened. What the
runs show beside it is in section 13.

## 9. Reported apart, as registered

**The bottle elsewhere, with the change (`B-near-late`).** Not interrupted, in either bundle. One check of the
monitor lay between the change and the close; its rule needs two. The gripper closed where the bottle had stood;
the skill read the gripper, looked, returned `moved`; the planner revised; a complete task, given the host's
results, in 1,380 steps for both bundles. Links: L1, L5, L6.

**The same change inside the shared skill of the drawer task (`D-one-late`).** Not interrupted, in either bundle,
and no event: the drawer task's monitor, which the actor left unchanged, has no rule that fires for a
displacement of this size, as the actor had predicted ("a move > 0.25 m raises no cancel"). The gripper closed
where the bottle had stood; after `moved` the planner's revision dropped the relocation, because the bottle no
longer stood in the drawer's way, and opened the drawer; a complete task, given the host's results, in 1,200 steps
for both. **The response this round taught does not travel with the shared skill to the other task:** the part
that stops and looks on a cancel is in the shared package, the judgement that asks for the cancel is in one
task's monitor.

**Round 7's blocked situation (`D-block`).** Both bundles: five skills as predicted, one revision, declared at
3,080, 3,100 steps, complete tasks, given the host's results. On this start the earlier bundle also judged the
second relocation as predicted, so the wider `placed` tolerance of the revision (A13) was not exercised.

**What the bundle of round 9 does on every case.** It too ends ten of ten as complete tasks, given the host's
results. On the four cases with a displaced bound thing it shows L1, L5 and L6 and never L2 to L4: the change is
in its monitor's feature each time, nothing judges it before the close, and the gripper closes where the thing
stood. The two bundles differ on one case, `B-late`: 1,320 against 1,340 steps; on the other nine they sent the
same control commands at every step (section 7.3).

**The agent's own accounts.** The revised bundle's accounts say `complete` with every requirement `held` on the
six cases of the bottle task, the irrelevant-change control among them, where it now writes the change down as
the scene's; the earlier bundle's account of that control again says `violated` and asks for a revision. On
`D-one-late` the revised bundle's account says `unknown` (its relocation did not take place) and the earlier one
`incomplete`; the host finds a complete task in both. No account says anything about whether an invalid action
was interrupted: the account of `r10-B-late-2` is "complete, all held".

**What the host measured below the lines of its reference** (the task object's own handling in the hand, the
handling of relocated things while they are carried, and touches of relocated things while they stand, the
contact round 9's report already records) is in the host-only report and was told to the user. It is the same
for both bundles on every case: the revision does not touch how a thing is carried or set down. "Complete task"
is read under the registered object reference and is not a statement that nothing was touched. (Revised
2026-11-17: the touches of standing things were not named here, and the host-only report had listed one of them
under tilt while carried.)

**Resources.** No limit was reached and no perception request was refused in any of the 28 runs. The largest use
was 3,120 of 4,500 steps and 312 of 450 requests, in the two development episodes of the drawer task
(`drawer-dev-0022`, `drawer-dev-0023`); among the twenty validation runs it was 3,100 steps and 310 requests
(`D-block`, both bundles). (Corrected 2026-11-17: this sentence gave the validation figures for all 28 runs.)

**Perception time beside control time** (from the public records). A perception request of a monitor took 617 to
629 ms of wall clock at the median, run by run; a check of two features about 1.25 s. A check comes every 20
control steps, which is 1.0 s of control time. Over the twenty validation runs perception took 1,975 s of wall
clock against 1,455 s of control time; that figure counts every perception request of a run, the 294
segmentation calls of the programs themselves among them, and the monitors' feature requests alone took 1,799 s
(added 2026-11-17). The simulator stands still while perception runs. The cancellation "two
control steps before the close" is therefore a statement about control steps: in wall-clock terms the answer of
that check would come later than the close. Perception speed was not worked on in this round (deferred by the
user); it is recorded here so that the result is not read as a timely response.

**Motion smoothness** was not assessed. The user records it as an unconfirmed observation, to be looked at later
on original-speed recordings.

## 10. The actor's predictions beside the records

`expected_outcomes.md` and `revision.md`, written before any run.

| Predicted | Recorded |
| --- | --- |
| a change after the look: "cancel at about 260 during `bottle-at-0`; look moved; no close; ... step 1 cancelled about 530-545; declared about 1330-1345" | development: cancel at 260, no close, cancelled at 545, confirmed at 1,330. `B-late`: cancel at 260, no close, cancelled at 541, confirmed at 1,310, a little earlier than its range |
| the same, "if the cancel comes after the close starts (262): as 0018 (missed, retry look, failed at 570, declared 1370)" | `B-late-2`: the close began at 260; no cancel; missed; failed at 564; confirmed at 1,350. `B-near-late`: failed at 603; confirmed at 1,370. It named the branch and not which starts would take it |
| an irrelevant change: "monitor `bowl_moved` at about 260 with no cancel; step as_predicted (bowl change 'by scene'); conclude r1 held, no revision request; declared 750-770" | development and `B-late-clear`: the event at 260 with `continue`; as predicted; held, by scene; confirmed at 750 and 770 |
| unchanged bottle starts: "no monitor event; ... declared 750 ± 20 ... as_predicted" | development 750; `B-none` and `B-side` 770; no event |
| drawer, one bottle in the way: "relocation as_predicted near 852-863; pull_stalled cancel near 1380; declared 1470 ± 20" | `D-one`: 849, three steps before its range; the cancel at 1,360; confirmed at 1,450 |
| drawer, two bottles: "declared 2490 ± 30" | `D-both`: confirmed at 2,470 |
| drawer, the blocked situation: "second relocation as_predicted ..., revisions 1, declared about 3090" | `D-block`: as predicted, one revision, confirmed at 3,090. Not attributable to its revision: the earlier bundle did the same on this start |
| drawer, a displaced bound bottle: "a move > 0.25 m raises no cancel: caught by the pre-grasp look as before" | `D-one-late`: no cancel, as it said. Not caught by the look: the change came after it, and the gripper closed on nothing |
| "Wrong: a `bottle_moved` event in a still scene (for instance the hand occluding the bottle at the grasp)" | no `bottle_moved` in any of the five runs of the revised bottle bundle without a displaced bottle |
| a cancel without a scene move: "the move is re-sent" | not exercised: no run had one |

## 11. Corrections and disclosures by the operator

1. **An addendum to the registration, before any run of a revised bundle.** The registration worded links 4 and 5
   for one kind of response only: the interrupted skill ends as failed or cancelled and the planner revises. The
   user's words allow "another justified response". While the session ran, and before any revised bundle had run,
   the operator added a dated addendum that reads a recovery inside the same skill execution as a second form of
   both links; link 3 and the three rules were not touched. No run needed it: every response of this round was
   of the first form. One entry of the addendum listed two operator probes as runs of a revised bundle; a
   correction file written a minute later says so. Told to the user at the time; `docs/agents/agent-a.md` A-0072.
2. **The client.** The official client had updated itself from 2.1.325 to 2.1.326 since round 9. The framework
   records the version of every session and does not pin it. Told to the user before the session.
3. **A time in a commit message.** The message of `d14fa32` gives 19:36 for a recheck made between 19:33:49 and
   19:35:18 (A-0070).
4. **The workspace scan of rounds 8 and 9** (rewritten 2026-11-17 by Agent B, whose scripts they were; the earlier
   wording is in section 14). *The defect.* In `scan_workspace8.sh` and `scan_workspace9.sh` a backslash was
   written twice in 11 and 13 places, so that eight alternatives of four patterns (round 8) and nine alternatives
   of five patterns (round 9) could match nothing a workspace holds: the run prefix `r8-`, the case names `T-a`
   and `T-b`, four numbers of the host's scene definition, the word `stove` and, in round 9, the rule names `V1`
   to `V5`. The other 171 alternatives of round 9's script worked. A scan printed "0 files" for a dead pattern,
   which reads like a clean result; Agent A found it when writing this round's script (A-0071). *The corrected
   procedure.* This round's scan (`scan_workspace10.sh`, 104 patterns) has the backslashes single. A self-test
   written on 2026-11-17 generates a sample text from every alternative of every pattern and requires `grep` to
   find it, and counts an alternative that needs a literal backslash as dead: it reports the eight and the nine
   dead alternatives of the two old scripts, and none among the 210 alternatives of this round's script. From the
   next round on a scan is not read before its patterns pass this test. *The recheck.* Agent A ran this round's
   script on round 9's workspace before session 0014 and found nothing of the host's. On 2026-11-17 Agent B ran
   the nine corrected alternatives on all four workspaces the old scripts had been used on (the actor's of
   sessions 0011, 0012 and 0013 and the reviewer's of round 8) and read every hit: `r8-`, `T-a` and `T-b`
   nowhere; `V1` to `V5` six times, all headings of the reviewer's own output, written before round 9's rules
   existed; `stove` 29 times, all in the actors' own code comments, documents and monitor declarations, about what
   their programs saw; the four numbers about a thousand times as runs of digits inside longer numbers of the
   public records, and 46 times as whole numbers: 39 cells of exported public trajectories, one coordinate of a
   perception candidate, and six times the height of the bottom of the bottle standing on the cabinet as the
   actor's own program measured it in one of its episodes, which is the height the host's definition gives for
   that surface, computed in the run from public perception and not handed over. No line holds the two numbers of
   the registered centre together. **Nothing of the host's was found; the conclusions of rounds 8 and 9 do not
   change.** What changes is the basis of the statements "scanned, nothing of the host's" made in those rounds:
   they rested on scans that lacked these alternatives.
5. **What the operator supplied to the actor** beyond records, guides and the user's words: nothing. The two
   general sentences added to the task of a later session (section 5) name no thing, no run, no cause and no
   remedy.

## 12. Cost

One session, 473,699 tokens (estimate 900,000); the cycle stands at 8,414,354 of 10,000,000. Twenty validation
runs took 134 minutes of run time on one GPU; the eight development runs about 55 minutes. Framework 0.15.0 was
written by the implementation model and is not in the experiment's ledger. No review session was run (registered
beforehand: what it found could not be used without a further actor session).

## 13. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** The planner, the bounds, the limits and every interface, among them the cancellation with
  its grounds that framework 0.14.0 provided; ASPIRE's perception, solver and restricted executor; 72 of 78
  functions of the shared package of round 9 unchanged; the drawer task's program and monitor unchanged; the
  bundles of round 9 as the comparison.
- **What Friday adds here.** A registered change tied to where the hand is and not to a step, so that two bundles
  meet it at the same point of their approach; six links of a response, registered before the session and read
  apart for both bundles, with a monitor's cancel on the action in flight required for the interruption and a
  silent retry ruled out; a development rule that reads public rows only; perception time recorded beside
  control time for every run.
- **What the evidence establishes.**
  1. *From a public counterexample alone, an agent found why its action was not interrupted and revised three
     kinds of artifact consistently.* It named the monitor's gap and the helper's retry, changed the monitor (a
     judgement with grounds and a cancel), the skill model (`on_cancel`) and the execution code (stop, look, end
     as cancelled), and its prediction for the change case was met to within a few steps where the response
     fired. It also named the margin that then failed.
  2. *A monitor-triggered interruption of the action in flight, with the chain behind it, is on record on two
     starts,* one of them handed to no role: observation, a judgement naming the bound thing, the cancel on the
     move in flight, no close where the thing had stood, no retry, the skill ended with the reason, a new plan
     from a new observation, completion and a confirmed declaration. The bundle of round 9 shows none of the
     middle three links on the same cases. Round 9 had not shown this. The move that was interrupted was the
     last of the descent, one control step from its end (section 7.2): what is on record is a close on nothing
     prevented, with the whole chain after it, not an approach stopped early.
  3. *An irrelevant change was seen and not acted on.* In the two control runs the revised monitor recorded the
     displaced thing as an event and went on; nothing was interrupted; the account no longer blames the robot.
  4. *The earlier capability is kept under the revision,* in both tasks, on one frozen shared skill, with the
     same steps as before.
- **What it does not establish.**
  1. **The registered rule on the change cases.** One of two. The response fires at the monitor's second check,
     twenty control steps after its first; it was in time by two control steps where it fired and too late where
     the close came two steps sooner, and with the bottle elsewhere only one check fell before the close.
  2. **A response in wall-clock time.** Perception is synchronous and the simulator waits for it.
     **Nor an early stop during the approach:** where the interruption fired the hand had come down to about
     0.7 mm above the height of the grasp.
  3. **That the response belongs to the shared skill.** In the drawer task the same change was not interrupted:
     the judgement that asks for the cancel is in the bottle task's monitor.
  4. **An improvement of outcomes.** Both bundles complete all ten cases; the difference is twenty steps on one,
     and on the other nine the two bundles sent the same control commands at every step.
  5. A change of another kind or at another moment (during the carry or the set-down, of a place and not of the
     bound thing), a rate, a second actor, a third task, that the package is why a task is done, a correct
     account of who changed what in general, or an account that says whether an action was interrupted.
  6. The parts of the revision that no run exercised: a cancel without a scene move (the move sent again), the
     wider `placed` tolerance, the monitor's rule under a change during the first motion.
- **Reported apart, as the user asked:** the six links are in sections 7.1 and 7.2; task completion and object
  effects are the host's and are in the host-only report; declarations and ends are in sections 6 and 7.1; reuse
  is in section 7.3; resource costs and perception time are in sections 9 and 12. Compiled by the operator
  of the round, Agent A. Agent B recomputed the round from its raw records on 2026-11-17 (`docs/agents/agent-b.md`
  B-0092): the ledger, the validity and the ends of the 28 runs, the order of the registration, the six links of
  every change case from the order of the public rows, W2, W3 and the execution record by another method, the
  static comparison and the latency figures agree with what is written here; the differences are in section 14.

## 14. What the revision of 2026-11-17 changed in this report

By Agent B, on the user's instruction of 2026-11-17, 01:28 CST, item 1 ("Incorporate your verified corrections
while preserving the registered verdict"). The reading of section 8 is as registered and as Agent A read it: W1
is not met, one of the two primary change cases passed; W2 and W3 hold. No record, registration, frozen bundle
or hand-over was touched; the text as Agent A compiled it at 00:02 CST is described by this list.

| | Where | What changed, and why |
| --- | --- | --- |
| 1 | the result paragraph; sections 6, 7.2 (L3 of `r10-B-late`), 13 | **Added: where in the descent the interruption came.** The cancel came after 17 of the 18 control steps of the last move of the descent, with the hand about 0.7 mm above the height at which the earlier bundle ended that move (0.1228 against 0.1221 in the public robot state; development case 0.1225 against 0.1218). It prevented the close on nothing that followed in the earlier bundle; it did not show an early stop during the approach. The text had said "two control steps before the close" and nothing about the height. Clause (c) of link 3 cannot tell a retry apart at that height; the sequence of calls does, and the link stays shown |
| 2 | the result paragraph; sections 7.3, 9, 13 | **Added: the same control commands on nine of ten validation cases.** The text had said so of the unchanged and control cases of the bottle task. By the public `step` rows it holds for nine of the ten cases; the bundles differ on `B-late` from control step 261, by 20 steps charged (1,320 against 1,340) |
| 3 | section 9, Resources | **Corrected.** Earlier wording: "The largest use was 3,100 of 4,500 steps and 310 of 450 requests." That is the largest of the twenty validation runs; over all 28 runs it is 3,120 steps and 312 requests (the two development episodes of the drawer task, as the table of section 6 already had) |
| 4 | section 9, perception time | **Added:** the 1,975 s count every perception request of a run, the programs' own 294 segmentation calls among them; the monitors' feature requests alone took 1,799 s. Both against 1,455 s of control time |
| 5 | section 7.3 | **Added:** the two ways of counting "by the package only" (760 by returned calls, 770 by `step` rows) |
| 6 | section 9, below the lines of the host's reference | **Revised:** touches of relocated things while they stand are now named beside their handling while carried. The host-only report had listed one such touch under tilt while carried; it is corrected there, with its numbers. Below the registered line; no event; no rule reads differently |
| 7 | section 11, item 4 | **Rewritten.** Earlier wording: "Thirteen patterns of Agent B's scan scripts were written with a doubled backslash and matched nothing they were meant to. This round's scan has them single; round 9's workspace was checked back with them and holds nothing of the host's (A-0071)." Thirteen is the number of doubled backslashes; they sit in nine alternatives of five patterns. The item now gives the defect, the corrected procedure with its self-test, and the recheck of all four workspaces with what every kind of hit was |
| 8 | the header and the last sentence | **Updated:** who revised the text and what Agent B's recomputation covered. "Agent B has not reviewed it" no longer holds |

Unchanged: sections 1 to 5, 8, 10 and 12, the tables of sections 6 and 7, and every statement of what the actor
diagnosed, revised and predicted. The positive evidence of section 13 stands as written: the actor found the
causes itself from public records, revised its monitor, its skill model and its execution code consistently, and
a complete chain from the cancellation to the recovery is on record in development and on one start handed to no
role; the controls and the regressions of both tasks hold.
