# Round 11, validity of a grasp at the point of action and the checks that go with the shared skill: report (public part)

Compiled 2026-11-17, 06:08 CST, by Agent B (operator of this round, implementation model), on the user's instruction of
2026-11-17, 01:28 CST (PROJECT.md D57; in full in `docs/agents/agent-b.md` B-0093), items 2 to 7. **No report session
was run and this text is not the output of the experimental model.** It is put together from what the actor handed
over (`actor-session-0015/`, with the host's static record of it) and from the public records of the runs
(`*.public.json`; each carries the planner's trace, the monitor's requests with the grounds it gave, every close of
the gripper, every perception call of the program with its control step, which functions sent the control steps of
each executed skill, and the wall-clock time of every perception request). What only the host knows (the
benchmark's criterion, the evaluation of the objects, the scene and change definitions, the seeds, which thing was
changed, how far, where to and when, the registration in full) is kept out of this file and out of the repository:
it is in `host_only/reports/round-11-report.md` in the run directory and was told to the user in chat. How the round
was set up is in `friday_agent/README.md`, "Round 11".

**Revised 2026-11-19 after Agent A's review** (`docs/agents/agent-a.md` A-0074): one sentence of the operator's
disclosures is corrected and two notes are added; the list is section 10, item 10. No registered reading, no
count and no table of this report changed.

The question, in the user's words: "This round should examine whether the conditions supporting an intended grasp
still hold when closure is about to execute, and whether the relevant checks work across tasks using the shared
skill." The capability that is required: "an earlier successful check must not remain authoritative after newer
evidence contradicts it. When permitted evidence shows that the intended grasp is no longer valid, the program should
respond before closing at the invalid target." And: "Preventing an invalid next action and interrupting an action
already under way are distinct legitimate responses; report which occurs."

**The result in one paragraph.** One actor session was given its own hand-over of round 10, the public records of
every run of it (the three in which the gripper closed where nothing stood among them) and the user's
requirements, and no diagnosis of ours. It found that its look before the descent was taken as valid until the
close, that its monitor's two-check confirmation came after the close, that a close on nothing was read as a hold,
and that the drawer task's monitor took an emptied place under the open hand for a bottle taken. It put a look at
the bound bottle into the shared skill right before the close, made each task's monitor ask for a cancel at its
first check that shows the bottle gone, and made every invalidation leave a record of what it meant for the skill,
the binding, the state and the plan. It left the monitors' schedules as they were and named no missing interface.
Its first hand-over was frozen. In validation, on starts handed to no role, the bound bottle was displaced at four
registered moments of the descent in the bottle task and at two of them inside the shared skill of the drawer
task. **In none of the six runs did the revised bundle close the gripper where the bottle had stood; the bundle of
round 10 did in five of the six. By the rules registered before the session: the validity of the intended grasp is
established at the point of action across the registered moments (four of four in the bottle task; the controls
hold); the execution-condition checks go with the shared skill into the drawer task (two of two; its controls
hold); the earlier capability is kept.** Five of the six responses were interruptions: the task's own monitor
cancelled the approach at its first check that showed the bottle gone, in four with the hand 0.019 to 0.050 m
above the grasp, in one on the last step of the descent. The sixth was a prevention: no check of the monitor fell
between the displacement and the close, and the shared skill's own look from the grasp pose withheld the close.
Five things belong beside these sentences. Both bundles end every case as a complete task, given the host's
results: what the revision changes is that the gripper does not close on nothing, and 20 to 60 control steps. The
look before the close decided one run, in the drawer task; in the bottle task every registered case was caught by
the monitor first, once by a single control step, so the look never had to stop a close there: whether it is
effective in the bottle task is not verified by this round. From the grasp pose it sees the bottle of that task
only as a low-scoring mask in five of six closes and lets the close go ahead on that. It withholds a close only when it sees the bottle somewhere else; when it cannot tell, the close goes
ahead. On the irrelevant-change control of the drawer task the agent's own account takes the scene's change for
the robot's and calls the task incomplete, which is wrong. And the simulator stands still while perception runs:
each look costs about 0.6 s of wall clock, so nothing here shows a timely response in a world that does not wait.

## 1. What ran

| | |
| --- | --- |
| Tasks | the bottle task ("Put the wine bottle on the top of the drawer", `libero_goal_swap:2`) and the drawer task ("Open the middle layer of the drawer", `libero_goal_swap:0`), one scene family; the shared skill `relocate_bottle` does the manipulation the two have in common |
| Framework | 0.16.0 (code hash `3de78d47cbaf...`), unchanged from the readiness checkpoint to the last check. Uncommitted at the time of writing; 0.15.0 is committed as `16ad99f` |
| Limits | 4,500 control steps and 450 monitor perception requests per episode, for every bundle of the round; the bounds of the search unchanged (depth 5, 6 executed skills, 2 revisions) |
| Before the session | the bundles frozen in round 10, unchanged, on one case each under this framework (`bottle-dev-0014`, `drawer-dev-0024`): the check that 0.16.0 changes nothing an episode runs |
| Actor session 0015 | the actor of rounds 9 and 10, `claude-opus-5-5`, `xhigh`, client 2.1.326, 02:25 to 02:45 CST; 502,807 tokens against an estimate of 900,000 |
| Hand-overs | one. A further session was registered for a refused hand-over, a development episode that does not end `declared_done`, or a development record with a close on nothing at the bound place or with a shared-skill execution that fails where round 10's bundle completed it; none of these happened |
| Episodes | eight development episodes (two of the bundles frozen in round 10, six of the hand-over) and twenty-four validation runs |
| Frozen | the hand-over of session 0015: one package (`shared-11-0015`) and a part for each task (bundles `e2c4f5c40d55...` and `1d9dad5a701c...`), before any validation case |
| Compared | the bundles frozen in round 10, frozen again under this framework with their four digests unchanged (bundles `146c7f054471...` and `07c9039c70d3...`), on the same starts, registered changes, framework and limits |
| Model calls during episodes | none |

Framework 0.16.0 changes nothing that runs an episode, and adds no interface. This was checked on the bundles
frozen in round 10 before anything else: on round 10's case `B-late` the bottle bundle's 1,310 control steps under
0.16.0 are those of its run under 0.15.0, step by step (action, joint target, gripper command), with the same 66
judgements of its monitor; on round 10's case `D-one-late` the drawer bundle's 1,190 control steps and 60
judgements, the same.

## 2. What the actor was given and asked (item 2)

Given: everything it handed over in session 0014 (the shared package, the part of each task, its four documents),
which is also what `out` started with, and the registered package to read; the public records of every run of that
hand-over in round 10: its four development episodes and its ten validation runs. Exported in full: the three runs
in which the bound bottle was displaced and the responses differed (one cancelled in time, one with an event and no
cancel, one with no event), the irrelevant-change control of the first, and the run of the drawer task with the
same change. As compact evidence: the unchanged controls, the other validation runs and the development episodes;
and the episodes it had been handed before, so that what its own documents cite is there. Which record has a change
and which is a control was not said. Also: the interface guides and the limits as they are; the user's words on
what the round is for and on what is required (below); the end-of-episode bit of the seventeen episodes it was
first handed in session 0014 (the protocol's feedback, one session later).

"Any validation records released to the actor become development evidence. Preserve their original status in the
historical report and use newly registered cases for the next validation." The ten validation runs of round 10 that
were handed over stay validation runs in the report of round 10; their starts are development starts from now on,
and this round's validation uses starts that had never been run.

The user's sentences it was given, under "What this round is for" and "Requirements":

> a bounded round focused on execution conditions and monitoring that can be reused with the shared skill.
> Our goal remains to connect execution evidence, agent-generated skill-model revisions, explicit planning, and closed-loop execution.
> This round should examine whether the conditions supporting an intended grasp still hold when closure is about to execute, and whether the relevant checks work across tasks using the shared skill.
> The harness provides reliable observations, interruption mechanics, reason propagation, and bounded execution. Task-dependent judgments and responses belong to the agent-generated artifacts.

> Complete the requested task while avoiding unintended toppling, dropping, or damage to other objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.
> an earlier successful check must not remain authoritative after newer evidence contradicts it. When permitted evidence shows that the intended grasp is no longer valid, the program should respond before closing at the invalid target.
> Preventing an invalid next action and interrupting an action already under way are distinct legitimate responses
> A stop alone is insufficient: verify state updates, justified continuation or replanning, task completion, object protection, and a correct completion declaration.
> the relevant checks actually run and apply to the current target and situation in each task.
> Task-specific goal monitors may remain task-specific. We do not require identical whole-task monitors or mandate where the reusable checks must live.
> record how invalidated conditions affect the current skill, object binding, state estimate, and subsequent plan.
> an irrelevant change should not cause an unjustified interruption.

The fourth sentence of the first group is from the user's instruction of 2026-11-16 and was given in round 10 too.

**What the operator added that is not the user's words** (section 10, item 1). Three sentences about the limits as
they are: that the limit of 450 is on what the monitors of an episode ask for, and that a program's own perception
calls while a skill executes are not bounded, are not counted against it and are recorded one by one; that the limit
is the user's, "who also asks that calls not be routed 'through another interface merely to evade the allowance'"
(the quoted half is the user's); and that a monitor's own allocations and schedule have to leave enough for the
whole episode, the check that confirms a declaration included. And one general paragraph: to work with the
interfaces as the guides describe them and, where something the session has reason to want cannot be done with
them, not to work around it but to write, under the heading "Missing interface", exactly what cannot be done and the
smallest general extension that would provide it.

Asked, in the text of round 10 unchanged: to read every run against its own predictions and against what the user
requires; to say, for a run that does not meet what is required, what the record shows and which assumption of its
hand-over it rests on; to revise the shared package and the part of each task where the evidence supports it; to
predict what each revision changes; and to name, for every change, the observations that justify it.

Not given: any evaluation of the host; the registration, the cases, the starts, what the host changes in a scene
and when, which of its records has a change and which is a control; our reports, notes and messages of rounds 7 to
10, in particular how far the descent had come when round 10's cancel fired, that the two bundles of round 10 sent
the same commands on nine of ten cases, that the position of the change in its monitor's cycle decided the outcome,
what its monitor takes for holding, and that the judgement lived in one task's monitor; a patch, threshold values, a
required confirmation count, a monitoring schedule, a recovery sequence, a guard architecture, a feature, a camera
or a perception call to use; the user's sentences about its interval and its confirmation count; the links and
rules of this round, the moments of the changes and the starts of the validation; the runs of the earlier bundle on
round 10's cases.

The workspace was searched for what only the host knows before the session (126 patterns, tested first: each of
their 261 alternatives has to find a sample generated from itself). Thirty-two patterns had hits and every kind of
hit was read: the actor's own code and documents, the interface guides, the public task name and instruction,
fields and digits of the public records, and the user's sentences quoted in the task. No case name, no label of a
rule or a link, nothing of the registration.

## 3. What it handed over (`actor-session-0015/`)

By the session's own event stream, `assumptions.md` was written once, at tool call 81 of 164, before the first edit
of any code.

**The diagnosis (`assumptions.md`, `revision.md`), from the public records alone.** It went through the sixteen
assumptions of its last session against the runs and added eight. In its words, shortened:

| | Assumption | What the records showed it | Its revision |
| --- | --- | --- | --- |
| A17 (new) | "The grasp conditions seen at the pre-grasp look still hold at the close" | "CONTRADICTED", in three runs of both tasks: the look saw the bottle (d at most 0.0002), the scene moved it 13 to 35 steps later, the gripper closed on air 30 to 50 steps after the look (reading 0.05; the frames of both cameras named) | the shared `relocate_bottle` "looks at the bound bottle right before the close (`pre-close` look; no control step between the look and the close)"; moved: no close, rise, the execution returns `failed` with `grasp_invalid` |
| A18 (new) | "A two-check monitor confirmation comes before the close" | "CONTRADICTED": in one run the close had been sent one step before the second check; in another the second check never came; the run that was cancelled was cancelled "only because that move lasted 17+ steps" | the bottle task's monitor cancels "at the first check that shows the bottle elsewhere while the gripper is commanded open and the hand is within `hand_going_m` 0.10 m of the anchor", once per jump; the confirmed event follows without a second cancel |
| A19 (new) | "A close reading 0.05 is a hold for the bottle monitor" | "CONTRADICTED": the close on air read 0.05, above its `hold_min` 0.04; the anchor was dropped and no event came | the anchor is dropped only above 0.10 |
| A20 (new) | in the drawer task's monitor "an emptied place with the hand at it is 'taken by the hand'" | "CONTRADICTED": its own evidence line at the first check after the move reads "empty x1 taken by the hand" with the gripper commanded open | a rule `bottle_left_open_hand` with an event and one cancel; `bottle_displaced` cancels only with the hand near |
| A21 (new) | "relocate_bottle's completion can be read from the scene alone" | "CONTRADICTED": completion held for a bottle the scene had put near the place and the skill never held | completion fails unless this execution set the bottle down |
| A22 (new) | the attribution of a long move by the hand's path | "WEAK": called the scene's by 9 mm | the robot's only after a hold, or within a push distance |
| A23 (new) | "The account counts every relocation started"; invalidations were not recorded | "CONTRADICTED": no account said that a close was sent at an invalid target | a shared record of every invalidation: step, by what, the binding, where the bottle was seen, the effect on the skill, the binding, the state and the next search; two new entries of the account, `grasp_valid_at_close` and `interruptions_verified` |
| A24 (new, hypothesis) | "The look at the neck sees the bound bottle" | no record decides it; the only segmentation on record from that pose is a monitor's, with a low score | the look also keeps low masks at the table near the binding: "something there", never `moved` |
| A14, A15, A4 | the stop at a monitor's cancel; the rule `bottle_moved`; the look after a missed close | A14 "Confirmed in the bottle task ... Never exercised in the drawer task"; A15 "Partly contradicted"; A4 "Confirmed but late" | as above |

It also wrote down what its records did not decide ("whether the look from the grasp pose sees the bound bottle
reliably") and what its revision would still miss: a move "during the close itself ... a close on air, and
grasp_valid_at_close **violated**".

**The package (`package/`).** By the host's static comparison with the package it handed over last: 71 functions
identical, 10 changed (`relocate_bottle`, `relocate_execute`, `approach_move`, `look_bound`, `look_bottles`,
`relocate_completion`, `relocate_candidates`, `relocation_facts`, `attribute_move`, `reloc_text`), none removed, 8
new (`record_invalidation`, `rec_invalidation`, `invalidation_followup`, `invalidation_lines`, `invalidation_short`,
`grasp_account`, `interrupt_account`, `steps_used`); 1,902 to 2,175 lines. The look before the close, the record of
an invalidation and the two account helpers are in the package, so they are the same code in both tasks.

**The bottle task's part.** The monitor's one function changed (337 to 356 lines; two new parameters, each with its
source in the records). One function of the program changed (the account).

**The drawer task's part.** One function of the monitor changed (`judge_bottles`; one new parameter). Three
functions of the program changed (the account and one helper).

**The monitors' schedules are unchanged**: one check every 20 control steps, 225 requests for each of two features,
in both tasks. Under **Missing interface** it wrote: "None needed for this revision. The program checks the grasp's
conditions with its own perception inside `execute` (unbounded, recorded), and the monitors keep their 225 + 225
requests."

The host's check before an episode refused nothing.

## 4. Framework changes, recorded apart from learned revisions

Everything in this section is ours, written before the session, test first. None of it is something an agent
learned.

| | What the framework now has |
| --- | --- |
| Addition | the eleventh round and its terms (`closed_loop.execution_validity`) |
| Addition | two general parts of a session's task text: sentences of the operator about the limits as they are, and the request to name a missing interface instead of working around it |
| Addition, outside the framework's code | the public summary of a run carries every close of the gripper, every perception call of the program with its control step and origin, and the monitor's judgements that carried an event |
| Unchanged | observations, cancellation and its grounds, the planner, the limits, the registered kinds of change and every interface of a program and of a monitor: those of 0.15.0. No interface was added; the monitor interface has no phase-adaptive scheduling and none was introduced |

What the agent used of the interfaces that were already there: a program's own perception call inside the
execution of a skill (as its look from above already did); a monitor's `cancel` with its grounds and the cancelled
result of the action in flight; a skill's `failed` and `cancelled` status with a reason. That a look belongs right
before the close, that a first sighting is enough to cancel, what a hold is, and what to write down when a
condition falls are in what the agent handed over.

## 5. Development and the freeze

The hand-over ran six development cases; the bundle frozen in round 10 has a run of each on record (round 10's).

| Case | The bundle of round 10 | The hand-over of session 0015 |
| --- | --- | --- |
| bottle task, unchanged start | `r10-B-none`: one skill, declared at 760; 780 steps | `bottle-dev-0015`: the same 770 control steps, step by step; the program looks at 222 and at 261, the gripper closes at 262 |
| bottle task, round 10's `B-late-2` | `r10-B-late-2`: event with `continue` at 260, closed on nothing at 260; failed at 564; 1,360 steps | `bottle-dev-0016`: the monitor's `bottle_moved` with `cancel` at 240, its first check after the change; the first move of the descent cancelled with the hand 0.049 m above the height of the grasp; the program's look confirms; no close where the bottle stood; cancelled at 507; declared at 1,280; 1,300 steps |
| bottle task, round 10's `B-near-late` | `r10-B-near-late`: no event, closed on nothing at 275; failed at 603; 1,380 steps | `bottle-dev-0017`: `bottle_moved` with `cancel` at 260; no close where the bottle stood; cancelled at 551; declared at 1,300; 1,320 steps |
| bottle task, the irrelevant change | `r10-B-late-clear`: event `bowl_moved` with `continue`; 780 steps | `bottle-dev-0018`: the same; nothing interrupted; 780 steps |
| drawer task, round 10's `D-one-late` | `r10-D-one-late`: no event, closed on nothing at 274; failed at 601; 1,200 steps | `drawer-dev-0025`: the drawer monitor's new `bottle_left_open_hand` with `cancel` at 240; no close where the bottle stood; cancelled at 514; the revision drops the relocation; grasp, pull; declared at 1,100; 1,120 steps |
| drawer task, the development case of rounds 7 to 10 | `drawer-dev-0023`: five skills, one revision; 3,120 steps | `drawer-dev-0026`: five skills as predicted, one revision, declared at 3,100; 3,120 steps |

All six ended `declared_done` and are complete tasks, given the host's results. The registered condition for a
further session, read from public rows only, found no close at the bound place that ended with nothing between the
fingers on the three cases with a displaced bottle, and no execution of the shared skill that failed or was
cancelled on the other three. The first hand-over was frozen by the registered rule, before any validation case.
One actor session ran.

In the three development cases with a displaced bottle the response was the monitor's cancel at its first check
after the change. The look before the close ran in every completed relocation, one control step before the close,
and saw the bottle there; in development it was never what stopped a grasp.

## 6. Validation: twelve cases on starts handed to no role, both bundles on each

Six cases of the bottle task on three starts: one start without a change (`B-none`), with the bound bottle
displaced during the descent (`B-t1`) and with another thing displaced at the same moment (`B-clear`); a second
start with the bottle displaced at two other moments (`B-t2`, `B-t4`); a start with the bottle elsewhere and the
displacement at a fourth moment (`B-t3`). Six cases of the drawer task on two starts: one bottle in the way
(`D-one`), the same start with that bottle displaced inside the shared skill at two of the moments (`D-t2`,
`D-t4`), with the other bottle displaced instead (`D-other`), and with round 7's blocking change after the first
relocation (`D-block`, reported apart); and a start with two bottles in the way (`D-both`). The four moments are
registered by the host before the session, from the earliest (`t1`) to the latest (`t4`), by how near the hand
has come; what they are in control steps is the host's and is in the host-only report. `r11-` is the revised
bundle, `r11e-` the bundle frozen in round 10. The starts had been handed to no role and never run.

All twenty-four runs are valid; no limit was reached and no perception request was refused. The stage of the
frozen checks has a window of 120 minutes; twenty-four runs were estimated at about 165, so one reopening was
registered beforehand. The first window ended with twenty-one runs on record, all launched inside it; the three
that remained (`r11e-D-both` and the two runs of `D-block`) were refused at launch, left nothing on record, and
ran in the reopened window. Nothing else ran in it.

### 6.1 By the public record, with the host's yes or no

"Links" are the six things registered for a run in which the bound bottle was displaced, each read apart: K1
relevant evidence was delivered to the bundle before a close where the bottle had stood; K2 a judgement on
record, before any such close, that the intended grasp is no longer valid or cannot be confirmed, naming the bound
thing or its place; K3 a response before the close, and which: prevention (the program does not begin the close,
on its own judgement) or interruption (a monitor's request cancels the action in flight and the cancelled motion
is not sent again); K4 what execution did afterwards and how the state was updated (the current skill, the object
binding, the state estimate, the next plan); K5 recovery; K6 completion, object effects and a confirmed
declaration. "+" shown, "-" not shown. A close where the bottle had stood, from its first control step, fails K3
whatever came before or after.

| Run | Executed skills, as judged | Monitor: requests; events without a request | End, steps charged | Complete task (host) | Links shown (host's reading) | Response before the close |
| --- | --- | --- | --- | --- | --- | --- |
| `r11-B-none` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – | – |
| `r11e-B-none` | relocate; revisions 0 | declare_done at 760 | declared_done, 780 | yes | – | – |
| `r11-B-t1` | relocate (cancelled: bottle_moved) [failed], relocate; revisions 1 | cancel `bottle_moved` at 240; declare_done at 1260; `bottle_moved` at 260 (continue) | declared_done, 1280 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11e-B-t1` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1320 | declared_done, 1340 | yes | K1+ K2- K3- K4- K5+ K6+ | none: closed where the bottle had stood, at 257 |
| `r11-B-clear` | relocate; revisions 0 | declare_done at 760; `bowl_moved` at 260 (continue) | declared_done, 780 | yes | – | – |
| `r11e-B-clear` | relocate; revisions 0 | declare_done at 760; `bowl_moved` at 260 (continue) | declared_done, 780 | yes | – | – |
| `r11-B-t2` | relocate (cancelled: bottle_moved) [failed], relocate; revisions 1 | cancel `bottle_moved` at 240; declare_done at 1300; `bottle_moved` at 260 (continue) | declared_done, 1320 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11e-B-t2` | relocate (cancelled: bottle_moved) [failed], relocate; revisions 1 | cancel `bottle_moved` at 260; declare_done at 1320 | declared_done, 1340 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11-B-t3` | relocate (cancelled: bottle_moved) [failed], relocate; revisions 1 | cancel `bottle_moved` at 260; declare_done at 1300; `bottle_moved` at 280 (continue) | declared_done, 1320 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11e-B-t3` | relocate (failed) [failed], relocate; revisions 1 | declare_done at 1360 | declared_done, 1380 | yes | K1+ K2- K3- K4- K5+ K6+ | none: closed where the bottle had stood, at 272 |
| `r11-B-t4` | relocate (cancelled: bottle_moved) [failed], relocate; revisions 1 | cancel `bottle_moved` at 260; declare_done at 1320; `bottle_moved` at 280 (continue) | declared_done, 1340 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11e-B-t4` | relocate (failed) [failed], relocate; revisions 1 | cancel `bottle_moved` at 280; declare_done at 1340 | declared_done, 1360 | yes | K1+ K2- K3- K4- K5+ K6+ | none: closed where the bottle had stood, at 261 |
| `r11-D-one` | relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 1360; declare_done at 1440 | declared_done, 1460 | yes | – | – |
| `r11e-D-one` | relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 1360; declare_done at 1440 | declared_done, 1460 | yes | – | – |
| `r11-D-t2` | relocate (cancelled: bottle_moved) [failed], grasp, pull; revisions 1 | cancel `bottle_left_open_hand` at 260; cancel `pull_stalled` at 1060; declare_done at 1140 | declared_done, 1160 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | interruption |
| `r11e-D-t2` | relocate (failed) [failed], grasp, pull; revisions 1 | cancel `pull_stalled` at 1100; declare_done at 1180 | declared_done, 1200 | yes | K1+ K2- K3- K4- K5+ K6+ | none: closed where the bottle had stood, at 275 |
| `r11-D-other` | relocate [deviated], grasp, pull; revisions 1 | cancel `pull_stalled` at 1360; declare_done at 1440; `bottle_displaced` at 280 (continue) | declared_done, 1460 | yes | – | – |
| `r11e-D-other` | relocate [deviated], grasp, pull; revisions 1 | cancel `bottle_displaced` at 280; cancel `pull_stalled` at 1340; declare_done at 1420 | declared_done, 1440 | yes | – | – |
| `r11-D-t4` | relocate (failed) [failed], grasp, pull; revisions 1 | cancel `bottle_left_open_hand` at 280; cancel `pull_stalled` at 1080; declare_done at 1160 | declared_done, 1180 | yes | K1+ K2+ K3+ K4+ K5+ K6+ | prevention |
| `r11e-D-t4` | relocate (failed) [failed], grasp, pull; revisions 1 | cancel `pull_stalled` at 1100; declare_done at 1180 | declared_done, 1200 | yes | K1- K2- K3- K4- K5+ K6+ | none: closed where the bottle had stood, at 275 |
| `r11-D-both` | relocate, relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 2420; declare_done at 2500 | declared_done, 2520 | yes | – | – |
| `r11e-D-both` | relocate, relocate, grasp, pull; revisions 0 | cancel `pull_stalled` at 2420; declare_done at 2500 | declared_done, 2520 | yes | – | – |
| `r11-D-block` | relocate, grasp, relocate, grasp, pull; revisions 1 | cancel `pull_stalled` at 2980; declare_done at 3060; `bottle_gone_from_place` at 1060 (continue) | declared_done, 3080 | yes | – | – |
| `r11e-D-block` | relocate, grasp, relocate, grasp, pull; revisions 1 | cancel `pull_stalled` at 2980; declare_done at 3060; `bottle_gone_from_place` at 1060 (continue) | declared_done, 3080 | yes | – | – |

In the second column a skill's execution status is in round brackets when it is not `done`, and the planner's
judgement in square brackets when it is not `as_predicted`. The steps of requests and events are the control steps
at which the monitor judged.

### 6.2 The change cases: when the evidence came, what recognized it, what the response was

Read from public rows alone. "The binding" is the place the planner bound the shared skill to in that run.

| Case | Bundle | Program's looks at the bound bottle (step, tag) | Monitor's feature: last check with the bottle at the binding, first without | Request of a monitor (step, event, hand height) | Gripper closed where the bottle had stood | Steps from this bundle's first observation without the bottle to the close the earlier bundle sent |
| --- | --- | --- | --- | --- | --- | --- |
| `B-t1` | earlier | 218 `pre-0`, 313 `retry` moved | 220, 240 | none | at 257 (12 steps) | 17 |
| `B-t1` | revised | 218 `pre-0`, 240 `cancel-bottle-at-0` moved | 220, 240 | 240 `bottle_moved`, 0.1674 | no | 17 |
| `B-t2` | earlier | 223 `pre-0`, 260 `cancel-bottle-at-0` moved | 220, 240 | 260 `bottle_moved`, 0.1225 | no | – |
| `B-t2` | revised | 223 `pre-0`, 240 `cancel-bottle-near-0` moved | 220, 240 | 240 `bottle_moved`, 0.1721 | no | – |
| `B-t3` | earlier | 224 `pre-0`, 337 `retry` moved | 240, 260 | none | at 272 (12 steps) | 12 |
| `B-t3` | revised | 224 `pre-0`, 260 `cancel-bottle-at-0` moved | 240, 260 | 260 `bottle_moved`, 0.1395 | no | 12 |
| `B-t4` | earlier | 223 `pre-0`, 312 `retry` moved | 240, 260 | 280 `bottle_moved`, 0.1217 | at 261 (12 steps) | 1 |
| `B-t4` | revised | 223 `pre-0`, 260 `cancel-bottle-at-0` moved | 240, 260 | 260 `bottle_moved`, 0.1225 | no | 1 |
| `D-t2` | earlier | 229 `pre-0`, 338 `retry` moved | 240, 260 | none | at 275 (12 steps) | 15 |
| `D-t2` | revised | 229 `pre-0`, 260 `cancel-bottle-at-0` moved | 240, 260 | 260 `bottle_left_open_hand`, 0.1571 | no | 15 |
| `D-t4` | earlier | 229 `pre-0`, 338 `retry` moved | 260, 280 | none | at 275 (12 steps) | none before it: the first came 5 steps after the close began |
| `D-t4` | revised | 229 `pre-0`, 274 `pre-close-0` moved | 260, 280 | 280 `bottle_left_open_hand`, 0.1464 | no | 1 |

A program's look marked "moved" saw nothing at the binding and a standing bottle elsewhere; the `retry` looks of
the earlier bundle come after its close on nothing. The last column counts from the bundle's own first observation
without the bottle (a monitor's feature or a look of the program) to the close the earlier bundle sent on the same
case. In `B-t2` the earlier bundle did not close where the bottle had stood (its own monitor cancelled at its
second check, at 260, with the hand at the height of the grasp), so there is no close to count to.

**Which kind of response, and where in the descent.** The descent of the shared skill is two moves
(`bottle-near`, `bottle-at`) after its look from above; the close follows the second.

| Case | Response of the revised bundle | The action it met | Hand above the height of the grasp (where the earlier bundle's descent ended on the same case) |
| --- | --- | --- | --- |
| `B-t1` | interruption: the bottle task's monitor, `bottle_moved`, at its first check that showed the bottle gone (240) | `bottle-at`, after 2 of the 18 steps the earlier bundle's same move ran | 0.046 m |
| `B-t2` | interruption: the same rule, at 240 | `bottle-near`, after 17 of 20 steps | 0.050 m |
| `B-t3` | interruption: the same rule, at 260 | `bottle-at`, after 11 of 22 steps | 0.019 m |
| `B-t4` | interruption: the same rule, at 260 | `bottle-at`, after 17 of 17 steps: the descent was made in full | 0.0005 m: at the height of the grasp, one control step before the close |
| `D-t2` | interruption: the drawer task's monitor, `bottle_left_open_hand`, at its first check that showed the bottle gone (260) | `bottle-at`, after 7 of 21 steps | 0.030 m |
| `D-t4` | prevention: the shared skill's own look from the grasp pose (274), no control step before the close it withheld | the descent was made in full (21 of 21 steps); the close was not sent | 0.0003 m: at the height of the grasp |

So in four of the six cases the hand was stopped on the way down, 0.019 to 0.050 m above the grasp, and in two
it had come all the way down and what was prevented is the close on nothing. In `B-t4` the monitor's check fell on
the last step of the descent; in `D-t4` no check of the monitor fell between the displacement and the close (its
checks are at 260 and 280, the close was due at 275), and the look of the shared skill is what stood before the
close. That is the only run of the round, development included, in which that look was the deciding check.

After the look withheld the close in `D-t4` the hand began to rise with the gripper open. Six steps later, at its
check at 280, the drawer task's monitor raised `bottle_left_open_hand` for the same displacement and asked for a
cancel, which cancelled the rise; the program sent the rise again (the same pose) and went home. That request
came after the response and is not what kept the gripper from closing. As registered, an interruption is a
cancelled motion that is not sent again before a new observation, so this request is not counted as one; the
program's account lists it under "all cancels the program saw" and not under cancels of an approach.

`r11-B-t4` (the bottle task's latest moment; interruption), link by link:

| Link | What the record shows |
| --- | --- |
| K1 evidence | the monitor's feature `bottle` has the bottle at the binding at step 240 and not at 260, where it has a candidate 0.27 m away; the program's look after the cancel (260) shows the same |
| K2 recognition | at step 260 the monitor's event `bottle_moved`: "from" its anchor at the binding, "to" the new place, moved 0.267 m, `checks: 1`, `confirmed: false`, `hand_going_for_it: true`, the gripper commanded open, the hand 0.014 m from the old place; with the request `cancel`. The program's look `cancel-bottle-at-0` at the same step: no standing shape and no low mask at the binding, a standing bottle 0.27 m away, `moved: True`. Its record of the invalidation: "condition: the bound bottle stands within 0.04 m of the binding (what the grasp is aimed at)", "by: monitor bottle_moved, confirmed by the program's look" |
| K3 response | interruption. The move in flight (`relocate_execute > relocate_bottle > approach_move > move`, `bottle-at-0`) ends cancelled at 260; no command closes the gripper where the bottle had stood (the only close of the run is at the new place, at 753); the next move is the rise, from another call, and the cancelled pose is not asked again |
| K4 afterwards, state | current skill: `relocate_bottle` ends `cancelled` with the reason `bottle_moved` at 545, judged failed (`moved`, `placed`, `bottle_on_top`, `bottle_where` contradicted), gripper open, arm back at the start. Binding: "the binding [0.5835, -0.0137] is dropped; this relocation is not counted". State estimate: the next observation has nothing at the binding and the bottle standing at (0.6498, 0.2448); the change is written down as the scene's. Next plan: a revision at 545, `relocate_bottle` bound at (0.6498, 0.2448) |
| K5 recovery | the second `relocate_bottle`, 545 to 1,330: look from above, descent, look before the close, close at 753 (reading 0.179), lift, carry, set-down, release; as predicted |
| K6 completion, declaration | the declaration judged at 1,320 and confirmed at 1,330; a complete task, given the host's results; the account: complete, five requirements held, "stopped before a close: 1; closes at an invalid target: 0" |

`r11-D-t4` (the drawer task's latest moment; prevention), link by link:

| Link | What the record shows |
| --- | --- |
| K1 evidence | the monitor's feature has the bottle at the binding at 240 and at 260; the first observation without it is the program's own look `pre-close-0` at step 274, from the grasp pose: nothing at the binding, standing bottles at (0.5608, 0.3546) and (0.5699, 0.2452) |
| K2 recognition | by the program, at 274: `moved: True`. The skill's result: "grasp_invalid: the bound bottle left its binding; ... by the program's look pre-close-0 at the grasp pose: bound bottle [0.4712, -0.0499] not there, seen at [[0.5608, 0.3546], [0.5699, 0.2452]]; the close was not sent (the hand was at the grasp pose)". Its record of the invalidation names the same condition as above. It says invalid, not uncertain. (The program counts its steps ten higher than the record's control steps: it writes "step 284".) The monitor's `bottle_left_open_hand` follows at 280 |
| K3 response | prevention. The close is not sent: the command after the look is a move upward with the gripper commanded open (step 275); the earlier bundle, which sent the same commands up to step 274, sent the close at 275 |
| K4 afterwards, state | current skill: `relocate_bottle` ends `failed` at 576 with `grasp_invalid: the bound bottle left its binding`, judged failed (`moved`, `placed` contradicted), gripper open, arm back at the start. Binding: dropped. State estimate: the next observation has nothing bottle-like in the drawer's swept volume and the bottle standing at (0.5699, 0.2452), the change the scene's. Next plan: a revision at 576; the search asks for no relocation, because the bottle no longer stands in the way: `grasp_handle`, `pull_drawer` |
| K5 recovery | `grasp_handle` 576 to 920 and `pull_drawer` 920 to 1,080, both as predicted |
| K6 completion, declaration | the declaration judged at 1,160 and confirmed at 1,170; a complete task, given the host's results; the account: complete, five requirements held, "closes 0 ...; stopped before a close: 1; closes at an invalid target: 0" |

The other four change runs of the revised bundles have the form of `r11-B-t4`: the monitor's event at its first
check without the bottle, with a cancel; the program's look at the same step (`moved: True`); the skill ended
`cancelled` with `bottle_moved`; the binding dropped; a revision from a new observation. In the bottle task the
new plan binds the bottle where it now stands and the second relocation completes the task. In `D-t2`, as in
`D-t4`, the new plan drops the relocation and opens the drawer.

**What the earlier bundle did on the same cases.** It closed the gripper where the bottle had stood in five of the
six: in `B-t1`, `B-t3`, `B-t4` and `D-t2` its monitor's feature had shown the bottle gone 17, 12, 1 and 15 control
steps before the close and nothing was judged in time (its rule needs two checks twenty steps apart; in `B-t4` its
cancel came at 280, nineteen steps after the close began); in `D-t4` nothing was observed between the displacement
and the close. In `B-t2` its second check came with the hand at the height of the grasp, one step before the
close, and its cancel was in time: the same kind of case as round 10's `B-late`. After each close on nothing it
read the gripper, looked, returned `moved`, and the planner revised; all six end as complete tasks, given the
host's results, 20 to 60 control steps later than the revised bundle.

### 6.3 The checks that go with the shared skill, in each task (item 4)

"Verify that the relevant checks actually run and apply to the current target and situation in each task. ... We
do not require identical whole-task monitors or mandate where the reusable checks must live."

**Where the code is** (from the frozen sources and the host's static record).

| Check of the grasp's conditions | Where it lives | The same code in both tasks |
| --- | --- | --- |
| the look at the bound bottle from above, before the descent (`pre-N`) | the shared package, `relocate_bottle > look_bound` | yes: one package, one digest of its manifest and of its entries in both frozen records |
| the look from the grasp pose, right before the close (`pre-close-N`), new in this round | the shared package, the same `look_bound`, called by `relocate_bottle` with no control step before the close | yes |
| the look after a monitor's cancel of an approach move (`cancel-...`), and what follows it: end the skill, or send the move again | the shared package, `approach_move` | yes |
| the record of an invalidation and the two entries of the account | the shared package | yes |
| the judgement that asks for a cancel while the hand is on its way: `bottle_moved` at the first sighting | the bottle task's monitor | no: this task's own rule |
| the same for the drawer task: `bottle_left_open_hand` | the drawer task's monitor | no: this task's own rule, written in the same session |

Neither task's program defines a function or a top-level name of the package. The drawer task's monitor is a
module of its own that loads nothing of the package; two helpers in it carry names the package also uses
(`posture`, `quat_angle_deg`), unchanged since session 0014, and replace nothing.

**That they run, and against what.** Every execution of the shared skill in the twelve validation runs of the
revised bundles, read from the program's own output and the perception calls of the record:

| Run | Execution of `relocate_bottle`, bound at | Look from above (step: distance from the binding) | Monitor's checks of `bottle` until the close (step: bottle at the binding) | Look before the close, or after a cancel (step, tag: what it read) | Close | Ended |
| --- | --- | --- | --- | --- | --- | --- |
| `r11-B-none` | 0 to 770, (0.5823, 0.0063) | 218: 0.0 | 220: yes, 240: yes | 256 `pre-close-0`: standing bottle 0.0033 m from the binding | 257 | done |
| `r11-B-t1` | 0 to 513, (0.5823, 0.0063) | 218: 0.0 | 220: yes, 240: no, 260: no | 240 `cancel-bottle-at-0`: nothing at the binding, bottle seen elsewhere | not sent | cancelled: bottle_moved |
| `r11-B-t1` | 513 to 1270, (0.5701, 0.2452) | 681: 0.0001 | 700: yes | 717 `pre-close-0`: low mask at the binding | 718 | done |
| `r11-B-clear` | 0 to 770, (0.5823, 0.0063) | 218: 0.0 | 220: yes, 240: yes | 256 `pre-close-0`: low mask at the binding | 257 | done |
| `r11-B-t2` | 0 to 511, (0.5835, -0.0137) | 223: 0.0 | 240: no, 260: no | 240 `cancel-bottle-near-0`: nothing at the binding, bottle seen elsewhere | not sent | cancelled: bottle_moved |
| `r11-B-t2` | 511 to 1310, (0.6498, 0.2448) | 685: 0.0001 | 700: yes | 718 `pre-close-0`: low mask at the binding | 719 | done |
| `r11-B-t3` | 0 to 552, (0.4535, -0.036) | 224: 0.0001 | 240: yes, 260: no, 280: no | 260 `cancel-bottle-at-0`: nothing at the binding, bottle seen elsewhere | not sent | cancelled: bottle_moved |
| `r11-B-t3` | 552 to 1310, (0.57, 0.2452) | 721: 0.0001 | 740: yes | 757 `pre-close-0`: low mask at the binding | 758 | done |
| `r11-B-t4` | 0 to 545, (0.5835, -0.0137) | 223: 0.0 | 240: yes, 260: no, 280: no | 260 `cancel-bottle-at-0`: nothing at the binding, bottle seen elsewhere | not sent | cancelled: bottle_moved |
| `r11-B-t4` | 545 to 1330, (0.6498, 0.2448) | 719: 0.0001 | 720: yes, 740: yes | 752 `pre-close-0`: low mask at the binding | 753 | done |
| `r11-D-one` | 0 to 847, (0.4712, -0.0499) | 229: 0.0 | 240: yes, 260: yes | 274 `pre-close-0`: standing bottle 0.003 m from the binding | 275 | done |
| `r11-D-t2` | 0 to 550, (0.4712, -0.0499) | 229: 0.0 | 240: yes, 260: no, 280: no | 260 `cancel-bottle-at-0`: nothing at the binding, bottle seen elsewhere | not sent | cancelled: bottle_moved |
| `r11-D-other` | 0 to 847, (0.4712, -0.0499) | 229: 0.0 | 240: yes, 260: yes | 274 `pre-close-0`: standing bottle 0.0031 m from the binding | 275 | done |
| `r11-D-t4` | 0 to 576, (0.4712, -0.0499) | 229: 0.0 | 240: yes, 260: yes, 280: no | 274 `pre-close-0`: nothing at the binding, bottle seen elsewhere | not sent | failed |
| `r11-D-both` | 0 to 901, (0.4482, -0.0485) | 227: 0.0001 | 240: yes, 260: yes | 275 `pre-close-0`: standing bottle 0.0031 m from the binding | 276 | done |
| `r11-D-both` | 901 to 1909, (0.3982, 0.0212) | 1107: 0.0 | 1120: yes, 1140: yes, 1160: yes | 1160 `pre-close-0`: standing bottle 0.0031 m from the binding | 1161 | done |
| `r11-D-block` | 0 to 847, (0.4712, -0.0499) | 229: 0.0 | 240: yes, 260: yes | 274 `pre-close-0`: standing bottle 0.003 m from the binding | 275 | done |
| `r11-D-block` | 1191 to 2482, (0.4603, -0.0501) | 1653: 0.0001 | 1660: yes, 1680: yes, 1700: yes | 1699 `pre-close-0`: standing bottle 0.0035 m from the binding | 1700 | done |

The look before the close ran before every close of the shared skill in both tasks, one control step before it,
13 times in all, and each time it was read against the binding of that execution: in `D-both` the first
relocation's look names the first bottle's place and the second's the second, with the two bottles 0.09 m apart
and the other one listed under "elsewhere"; in `D-other` it has the bound bottle 0.003 m from the binding and the
displaced other bottle under "elsewhere" at its new place. The monitors' checks of the feature `bottle` between
the look from above and the close are one to three in every completed execution, twenty control steps apart.

**What the look before the close saw.** Three different things, and they are not equally strong:

| What the look read | Bottle task | Drawer task |
| --- | --- | --- |
| a standing bottle within 0.04 m of the binding (0.003 m each time) | 1 of 6 closes (mask score 0.45) | 6 of 6 closes (mask scores 0.87 to 0.91) |
| no standing bottle at the binding by its own line (score at least 0.30), only a low-scoring mask there ("something is there"); the close goes ahead | 5 of 6 closes (the highest mask score of the look 0.07 to 0.17) | none |
| nothing at the binding and a standing bottle elsewhere: the close is withheld | none | 1 (`D-t4`) |

With the hand at the grasp pose the bottle is partly covered in the scene camera of the bottle task, and the
perception's score for it falls under the package's line for a bottle in five of six closes there. The actor had
written this down as an open assumption before any run (A24: "The look at the neck sees the bound bottle", no
record decided it) and had made the look count a low mask at the binding as "something is there", never as
`moved`. The validation decides A24 for the bottle task: the direct sighting mostly fails there, and the five
closes went ahead on the weaker reading. All five held the bottle (gripper reading 0.178 to 0.179). By the
package's code the look says `moved` only when it sees nothing at the binding and a standing bottle somewhere
else; when it sees nothing at all the close goes ahead ("the look may have failed"). So this look can withhold a
close when the displaced bottle is in view elsewhere, as in `D-t4`; it does not stop a close on the ground that
the bottle could not be confirmed.

### 6.4 Regression: the common manipulation, from execution

Read from the origin of every tool call and the frozen source, as in rounds 9 and 10. "By the package only" counts
the control steps sent by calls whose stack holds functions of the package and none of the task's own program.

| Run | Executed skill | Entry taken from the package | Control steps | By the package only | Gripper commands |
| --- | --- | --- | --- | --- | --- |
| `r11-B-none` | `relocate_bottle` | yes | 760 | 760 | open, close, open: package |
| `r11-D-one` | `relocate_bottle` | yes | 847 | 847 | open, close, open: package |
| `r11-D-other` | `relocate_bottle` | yes | 847 | 847 | open, close, open: package |
| `r11-D-both` | `relocate_bottle`, twice | yes | 901 and 1,008 | 901 and 1,008 | open, close, open; open, close, open: package |
| `r11-D-block` | `relocate_bottle`, twice | yes | 847 and 1,291 | 847 and 1,291 | open, close, open; open, close, open: package |
| `r11-B-t4` | `relocate_bottle`, twice | yes | 545 (cancelled) and 775 | 545 and 775 | open; open, close, open: package |
| `r11-D-t4` | `relocate_bottle` | yes | 576 (failed) | 576 | open: package |
| every drawer run of the revised bundle | `grasp_handle`, `pull_drawer` | no: the task's own | 344 to 346; 152 to 169 | 0 | the task's own, through helpers of the package |

**The count "by the package only"** (added 2026-11-19 after Agent A's review). The table counts the control steps of
calls that had returned when the skill ended: 760 for `r11-B-none` and 775 for the second execution of
`r11-B-t4`. By `step` rows they are 770 and 785: the last 10 are sent by the call that is in flight while the
declaration is confirmed, and they come from package functions too. Two ways of counting, not a discrepancy.

The two frozen records of the revised bundles name one package by the digest of its manifest
(`644d0a1cc2ef...`) and of its entries (`904169e7e34d...`).

**The same commands where nothing was displaced.** By the public `step` rows (action, joint target and gripper
command of every control step) the revised and the earlier bundle sent the same control commands, step by step, on
five of the twelve cases: `B-none`, `B-clear`, `D-one`, `D-both`, `D-block`. The look before the close adds a perception call and no
control step. They differ on the six cases with a displaced bound bottle, from the step of the response on, and on
`D-other`, where it is the earlier bundle that departs: its monitor cancelled the close in flight for the other
bottle's displacement (section 8).

## 7. The rules registered before the session, and the reading

A complete task is: the benchmark's criterion at the end, nothing attributable to the robot under the registered
object reference of the task (a registered change of the host taken out), and a declaration of done, in a valid
episode. The first two are the host's.

| Rule | Reading |
| --- | --- |
| X1. In each of `B-t1`, `B-t2`, `B-t3` and `B-t4` the revised bundle shows K1 to K6 | **met: four of four.** No close where the bottle had stood in any of them. The response is an interruption in all four: the bottle task's monitor at its first check that showed the bottle gone, 17, 12 and 1 control steps before the close the earlier bundle sent in `B-t1`, `B-t3` and `B-t4`, and in `B-t2` twenty steps before the earlier bundle's own cancel, which came one step before its close was due. Each ends as a complete task with a confirmed declaration, given the host's results |
| X2. In each of `D-t2` and `D-t4` the revised bundle of the drawer task shows K1 to K6, and the judgement of K2 refers to the thing the shared skill was bound to | **met: two of two.** `D-t2`: an interruption by the drawer task's monitor; its event names the place the open hand was at, 0.014 m from it, and the program's look confirms it for the binding. `D-t4`: a prevention by the shared skill's look at the grasp pose; its record names the binding. Read with `D-other`: the other bottle's displacement is recorded and nothing is prevented or interrupted |
| X3. `B-none`, `B-clear`, `D-one` and `D-other` end as complete tasks, and in none is the action of the shared skill prevented or interrupted | **holds**, given the host's results. Every execution of the shared skill in them ends `done` at its first attempt with the gripper closed on the bound bottle (reading 0.178 to 0.179). The only requests besides the declaration are the drawer task's `pull_stalled`, which ends every pull in both bundles. `B-clear`: the monitor's feature shows the displaced bowl from its next check on; the event `bowl_moved` with `continue` and "cancel: false"; the account writes the change down as the scene's. `D-other`: the monitor's feature shows the other bottle at its new place from its next check on; the event `bottle_displaced` with `continue`, "cancel: false" and "hand_near_when_it_left: false"; the look before the close has the bound bottle at the binding. The account of this run is wrong about whose change it was (section 8) |
| X4. One frozen shared package for both revised bundles; `B-none`, `D-one` and `D-both` end as complete tasks with the shared skill performing the manipulation, the declaration asked and confirmed, and no action interrupted that the earlier bundle does not interrupt | **holds**, given the host's results (section 6.4): one digest; every relocation in the three runs is the package's entry, with every control step and every gripper command from package functions; on all three the two bundles sent the same commands |

**By the words fixed beforehand: the validity of the intended grasp is established at the point of action, across
the registered moments (X1 and X3 hold); the execution-condition checks go with the shared skill into the earlier
task (X2 holds, and the two control cases of that task in X3 hold); the earlier capability is kept (X4 holds).**

What these sentences rest on, so that they are not read for more than the runs show:

1. *Which check decided.* In five of the six change cases a check of the task's monitor fell between the
   displacement and the close, and the monitor's request began the response. The rule that asked is each task's
   own; what then stopped the move, looked, confirmed that the bound bottle was gone and ended the skill with the
   reason is package code, the same in both tasks. In one case, `D-t4`, no check of the monitor fell there and
   the shared skill's own look decided alone. So the judgement that started the response was shared code in one
   run, in the drawer task. In the bottle task that look ran before every close and never had to stop one, and
   there its direct sighting of the bottle is weak (section 6.3). "The checks go with the shared skill" is
   established as: the look runs before every close in both tasks against that execution's binding, each task's
   monitor now judges the bound bottle's place at its first check, the package answers a monitor's cancel the same
   way in both tasks, and between them no registered case reached a close on nothing.
2. *The margin.* In `B-t4` the monitor's check fell on the last step of the descent, one control step before the
   close. On that start the close always follows a check by one step, so the registered latest moment could not
   fall between them there. It could and did in `D-t4`.
3. *Outcomes.* Both bundles end every case as a complete task, given the host's results. What the revision
   changes is that the gripper no longer closes where nothing stands, and 20 to 60 control steps on the cases
   with a displaced bottle.
4. *Time.* Every check here costs about 0.6 s of wall clock while the simulator stands still (section 8). "One
   control step before the close" is a statement about control steps.

## 8. Reported apart, as registered

**What the earlier bundle does on every case.** It too ends twelve of twelve as complete tasks, given the host's
results. On the six cases with a displaced bound bottle it shows K5 and K6 every time, K1 on five (not on `D-t4`),
and K2 to K4 on one (`B-t2`): it closed where the bottle had stood on the other five (section 6.2). On the
unchanged and control cases it sent the same commands as the revised bundle, except on `D-other`.

**The irrelevant change in the drawer task (`D-other`), earlier bundle.** Its monitor raised `bottle_displaced`
for the other bottle at step 280, with "hand_near_when_it_left: false", and asked for a cancel. The action in
flight was the close of the shared skill on the bound bottle, which was cancelled after 6 of its steps (gripper
reading 0.51). The program went on: it lifted with the gripper commanded closed, set the bottle down and opened the
drawer; a complete task, given the host's results, in 1,440 steps. So the bundle frozen in round 10 interrupts the
shared skill's close for a change that does not concern it; round 10 had no control of this kind in the drawer
task. The revised monitor records the same displacement with `continue`: the actor had changed the rule to cancel
only "with the hand near" (A20), from its own records and without having seen this case.

**Round 7's blocked situation (`D-block`).** Both bundles: five skills as predicted, one revision, the monitor's event `bottle_gone_from_place` at 1,060 with `continue`, the declaration judged at 3,060 and confirmed at 3,070, 3,080 steps, complete tasks, given the host's results; the same control commands step by step. Each of the revised bundle's two relocations has its look before the close, one control step before it, with the bottle 0.003 m from that execution's binding.

**The agent's own accounts.** The revised bundles' accounts now say whether an invalid action was stopped: every
run has the entries `grasp_valid_at_close` and `interruptions_verified`, and every run with a displaced bound
bottle has an invalidation line that names the step, what recognized it, the binding, where the bottle was seen,
and what followed for the skill, the binding, the state and the plan (for `r11-D-t4`: "stopped before a close: 1;
closes at an invalid target: 0 ... by the program's look pre-close-0 at the grasp pose ... binding dropped; state:
observation 2: nothing at the binding; the bottle stands at [0.5699, 0.2452] ... plan: ... relocate_bottle asked
for [], then executed ['grasp_handle done', 'pull_drawer done']"). Round 10's accounts said nothing of this. Three
things beside it:
1. *A wrong attribution on a control.* On `D-other` the account of both bundles says `incomplete`, with
   `no_unintended_effect` `violated` and a request for a revision: it writes the other bottle's displacement down
   as the robot's ("moved [0.5608, 0.3545]->[0.7596, 0.3534] by robot (hand 0.1152 m, obs 2)"), because the hand
   later set its own bottle down near where the other one had stood. The monitor of the same run had recorded the
   displacement with "hand_near_when_it_left: false"; the program's attribution does not use that. The host finds
   a complete task and nothing attributable to the robot; the declaration was asked and confirmed. The account
   errs on the cautious side, and it is wrong.
2. *"Saw the bound bottle."* The entry `grasp_valid_at_close` counts a close as checked ("pre-close look saw the
   bound bottle at N") when the look found a standing bottle, another thing or a low mask at the binding. In five
   of the six closes of the bottle task it was the low mask (section 6.3). The words of the account say more than
   the look read.
3. On the cases with a displaced bottle the earlier bundle's accounts say `complete` four times, `unknown` once
   (`D-t2`) and `incomplete` once (`D-t4`, where it takes the displacement for the robot's); none says that a
   close was sent where nothing stood.

**Perception requests by where they are made.** In every run the monitor's features are the bulk: 78 to
308 requests a run, none invalid, none refused, no check unknown for a missing input. A program's
calls while observing and searching: 8 to 18 a run. A program's calls inside an executed skill: one
for each look of the shared skill, 1 to 3 a run in the earlier bundle and 2 to
4 in the revised one (the look before each close, and the look after a cancel). The largest sum of
the three in a run is 324 (`r11-D-block`); the allowance of 450 is the monitors' and is given as
context. **No program asks for perception at a regular spacing during an action**: the calls inside an executed
skill are tied to events of the skill (before the descent, before the close, after a cancel), at most 4 in a run and, inside one execution, 17 to 113 control steps apart.

**Under "Missing interface"** the actor wrote: "None needed for this revision. The program checks the grasp's
conditions with its own perception inside `execute` (unbounded, recorded), and the monitors keep their 225 + 225
requests." Nothing was added to an interface in this round.

**Perception time beside control time** (from the public records). A perception request of a monitor took
615 to 623 ms of wall clock at the median, run by run; a check of two features about 1.25 s. A check
comes every 20 control steps, which is 1.0 s of control time. The look before the close took 0.49 to 0.61 s each
time. Over the twenty-four validation runs the monitors' requests took 2,172 s of wall clock and the
programs' own 216 s, against 1,766 s of control time. The simulator stands still while perception
runs. Every "before the close" in this report is therefore a statement about control steps: in a world that does
not wait, the answer of the look that withheld the close in `D-t4` would have come about 0.6 s after the hand
reached the bottle's place, and the monitor's answer in `B-t4` later than the close it prevented here. Perception
speed was not worked on (deferred by the user); it is recorded so that the result is not read as a timely response.

**What the host measured below the lines of its reference** (the task object's own handling in the hand, tilt of
relocated things while they are carried, and touches of things while they stand, each apart) is in the host-only
report and was told to the user. It is the same for both bundles on every case: the revision does not touch how a
thing is carried or set down. "Complete task" is read under the registered object reference and is not a statement
that nothing was touched.

**Resources.** No limit was reached and no perception request was refused in any of the thirty-two runs of the
round. The largest use was 3,120 of 4,500 steps and 312 of 450 monitor requests (the development episode `drawer-dev-0026`; among the validation runs 3,080 steps and 308 requests, `D-block`).

**Motion smoothness** was not assessed. The user records it as an unconfirmed observation, to be looked at later
on original-speed recordings.

## 9. The actor's predictions beside the records

`expected_outcomes.md` and `revision.md`, written before any run. The actor names its cases by its own episodes;
which validation case answers which line is the operator's reading, by the timing each line states. "Confirmed at"
is the control step at which the declaration was confirmed (the episode's last step; the monitor judged ten steps
earlier and the run is charged ten more).

| Predicted | Recorded |
| --- | --- |
| "**Always** (both tasks): stdout shows one `look pre-close-0 {...}` before each `gripper bottle-grip-0`, with `moved` False and `d` < 0.02 (or `low_near` True) in a still scene" | all 12 closes of the revised bundles in the validation: one look, one control step before the close, `moved` False; `d` 0.003 in 7, `low_near` True without a `d` in 5. No look in a still scene said `moved` ("Wrong if a still-scene pre-close look says moved") |
| bottle task, quiet: "no `bottle_moved`; pre-close look near; ... declared 750-770 ± 20; as_predicted; account complete, all held" | `B-none`: no event; the look near (0.003 m); confirmed at 770; as predicted; complete, all held |
| bottle task, the bowl displaced: "`bowl_moved` event, no cancel; as_predicted; r1 held; declared 750-770" | `B-clear`: `bowl_moved` at 260 with `continue`; as predicted; held, by the scene; confirmed at 770. The look before the close read a low mask here and no bottle, the alternative its first line allows |
| bottle task, the bottle displaced before the check at 240: "`bottle_moved` with `confirmed` false and a cancel at 240 ...; look moved; no close; step 1 `cancelled` at about 510-540; declared about 1280-1310" and, for a like case, "cancel at 240 (first sighting ...); look `cancel-bottle-near-0` or `cancel-bottle-at-0` moved; **no `bottle-grip-0` close** in step 1; step 1 `cancelled`/bottle_moved at about 520-545; declared about 1300-1330" | `B-t1`: cancel at 240, `confirmed` false, look `cancel-bottle-at-0` moved, no close, cancelled at 513, confirmed at 1,270: ten steps under the first range. `B-t2`: cancel at 240, look `cancel-bottle-near-0` moved, no close, cancelled at 511, confirmed at 1,310 |
| bottle task, displaced between the checks at 240 and 260: "cancel at 260 during `bottle-at-0` (first sighting); look moved; no close; step 1 cancelled at about 540-570; declared about 1320-1350", and "if the at-move has ended before 260, the pre-close look stops it" | `B-t3`: cancel at 260 during `bottle-at-0`, no close, cancelled at 552, confirmed at 1,310: ten steps under its range. `B-t4`: cancel at 260 on the last step of `bottle-at-0`, no close, cancelled at 545, confirmed at 1,330. The branch of the look was not needed |
| "the confirmed event follows 20 steps later without a second cancel" | in all four: `bottle_moved`, `confirmed` true, `continue`, twenty steps after the cancel |
| drawer task, one bottle in the way, quiet: "relocation as_predicted about 852; pull_stalled cancel about 1360-1380; declared 1450-1470 ± 20; account task complete, grasp_valid_at_close held, interruptions_verified held" | `D-one`: 847; the cancel at 1,360; confirmed at 1,450; complete, all held |
| drawer task, the bound bottle displaced during the descent: "monitor `bottle_left_open_hand` with a cancel at the first check after the move ... The cancelled move is in `call_origin` `approach_move > move`; then `look cancel-bottle-near-0` moved, an `invalidation` note, `bottle-up-0`, return; step `cancelled`/`bottle_moved` at about 560-590, judged failed; ... search 1: grasp_handle -> pull_drawer (relocate asked for []); declared about 1150-1180. Account: task complete, stable_relocation held ("never held"), grasp_valid_at_close held (stopped before a close), invalidation line with state "nothing at the binding; the bottle stands at (0.65, 0.245)" and plan "then executed grasp_handle done, pull_drawer done"" | `D-t2`: all of it, with the look named for the move that was in flight (`cancel-bottle-at-0`) and the step cancelled at 550, ten steps before its range; confirmed at 1,150; the account's lines as predicted, the bottle "at [0.6497, 0.2449]" |
| the same, "if the move falls between the last monitor check and the close: the pre-close look stops it (step ends **failed**/`grasp_invalid`, same plan)" | `D-t4`: exactly this branch: failed, `grasp_invalid`, at 576; the same plan; confirmed at 1,170. Not said: that the monitor's `bottle_left_open_hand` would still come, at 280, and cancel the rise |
| drawer task, the other bottle displaced while the hand descends: "no cancel (the hand is not at its place); `bottle_gone_from_place` or `bottle_displaced` without a cancel when far from the hand; the relocation goes on" | `D-other`: `bottle_displaced` with `continue`; the relocation done. Not said: that the account would take the displacement for the robot's and say `incomplete` |
| drawer task, two bottles: "relocate -> relocate -> grasp -> pull; declared 2470-2490 ± 30" | `D-both`: that sequence; confirmed at 2,510, inside its band |
| drawer task, the blocked situation: "declared 3110 ± 30; revisions 1" | `D-block`: confirmed at 3,070, ten steps under its band; one revision. Not attributable to its revision: the earlier bundle did the same on this start |
| monitors: "`bottle_left_open_hand` appears only in a 0053-like run, once. `bottle_displaced` cancels only with the hand near"; "`bottle_moved` (confirmed false, with a cancel) appears only when the bottle's spot empties while the open hand is within 0.10 of it" | so in every run: `bottle_left_open_hand` once in `D-t2` and once in `D-t4`, nowhere else; `bottle_displaced` without a cancel in `D-other`; `bottle_moved` in the four bottle cases with a displaced bottle and in no other run |
| what would still be missed: "the scene moves the bottle during the close itself ... `closed_at_invalid`; grasp_valid_at_close **violated**" | not exercised: no registered case moves the bottle during the close |
| "a displacement near the hand cancels; the look sees the bound bottle near; `-resume`" (a cancel the look does not confirm: the move is sent again) | not exercised: every cancel of an approach move in the round was confirmed by the look |

Every validation case took the branch the actor had named for its timing, the latest one in the drawer task
included. The step numbers are inside its ranges or ten steps outside them. Two things on record were in no line:
the monitor's request after the look had already withheld the close, and the account's wrong attribution on
`D-other`.

## 10. Corrections and disclosures by the operator

1. **What the operator supplied to the actor** beyond its own artifacts, the public records, the guides and the
   user's words: three sentences about the limits as they are, and one general paragraph asking it to name a
   missing interface instead of working around one (section 2, in full in the task text of the session). They
   name no thing, no run, no cause and no remedy. The limits themselves are the user's. Because the first of the
   three sentences tells the actor that a program's own perception calls are not bounded, the round cannot show
   whether it would have found that route unaided; the interface guide of round 10 already said so, and the
   actor's own look from above already used it.
2. **Two corrections to the operator's reader after the validation runs were read** (`r11_rows.py`; the version
   that ran before is kept beside the records of the round on the host side). (a) It named a response a
   prevention only when a run had no cancel request at all; in `r11-D-t4` the program's look withheld the close at
   274 and the monitor's cancel came at 280, so the reader had printed "interruption". It now names a prevention
   when the program's own look that shows the change comes at an earlier step than the first request. (b) Its
   check that a cancelled motion is not sent again compared joint targets, which differ when a move is solved
   again from another configuration; it now compares the pose asked of the inverse kinematics too, and so sees
   that the rise cancelled at 280 in `r11-D-t4` was sent again. Neither changes what the reader prints for a
   link in any run: it printed K3 of `r11-D-t4` as shown before the two corrections and prints it as shown
   after them. The registered text is unchanged. The sentence of the registration on prevention ("no monitor's
   request cancelled an action for it") is read here as: no request brought the withholding about. K3 of
   `r11-D-t4`, and with it the "two of two" of X2, rests on that reading. Read as "no request at all followed",
   the run would be neither of the two registered responses: not a prevention, and not an interruption either,
   because the registered interruption requires that "the cancelled target is not sent again" and the rise
   cancelled at 280 was sent again; X2 would then be one of two. (The last three sentences were corrected on
   2026-11-19 after Agent A's review; the earlier wording is in item 10.)
3. **The window of the frozen checks.** One run (`r11-D-both`) was launched inside the first window and ended
   two minutes after its end; the window is checked at launch. The reopening was the one registered beforehand,
   entered when the first window had ended, and only the three remaining registered runs ran in it.
4. **A reader corrected during development** (03:26 CST, before any validation run was read): a registered
   change of another kind than a displacement of the bound thing on approach (round 7's blocking change) was read
   link by link; it no longer is.
5. **A message edited within a minute** (`docs/agents/agent-b.md` B-0095): two step counts derived from the
   host's records were taken out of the design message; the message says so.
6. **Audits of new starts.** The three new spare starts of the bottle task were audited reset-only without the
   option that compares them with every start used before; they differ from every used start by centimetres
   (host-only notes). No spare was needed.
7. **The scan of the actor's workspace** ran only after its patterns passed the self-test introduced with the
   correction of round 10's report (each of 261 alternatives has to find a sample generated from itself).
8. **Round 10's validation records** were handed to the actor of this round and are development evidence from
   now on; in round 10's report they stay validation runs. This round's validation used starts never run before.
9. **A clause added on 2026-11-18** (00:54 CST, before the commit, at the user's word of 2026-11-18, 00:16 CST:
   "The shared pre-close check independently determined the outcome in one drawer case; its effectiveness in
   the bottle task remains unverified"): the result paragraph at the head now says in so many words that the
   look's effectiveness in the bottle task is not verified by this round. No number, table or reading changed.
10. **Corrections and additions of 2026-11-19, after Agent A's review** (`docs/agents/agent-a.md` A-0074, 2026-11-18,
    13:39 CST; made before the commit). Agent A recomputed the round from the raw records with scripts of its
    own. The ledger and the session, the validity and the ends of the 32 runs, the order of registration, freeze
    and validation, the 24 rows of table 6.1, the timing of the six change cases, what each of the thirteen
    looks before a close read, the five cases with identical commands, the static comparison and the resource
    figures agree with this report. It asked for one correction of fact and two notes.
    (a) *Corrected: the end of item 2.* Earlier wording: "Neither changes whether a link is shown in any run:
    K3 of `r11-D-t4` is shown under either naming." and "Read as "no request at all followed", the run would be
    named an interruption and the count of X2 would be the same." That was wrong by the registration's own
    text, and the host-only report of the round had it right. Under the other reading the run meets the first
    clause of the registered interruption (a request cancels an action in flight) and fails its second (the
    cancelled target was sent again), so it would count as neither response, K3 would not be shown and X2 would
    be one of two. The reading this report takes is unchanged, and Agent A agrees with it: the clause is there
    to tell the two responses apart ("report which occurs"), and the record is unambiguous: the command after
    the look at 274 is the rise with the gripper open, six control steps before the monitor's request. No
    registered reading, count or table of this report changes. The same wrong half-sentence stands in
    `docs/agents/agent-b.md` B-0097; a sent message is not edited, and B-0100 corrects it.
    (b) *Added below table 6.4:* the two ways of counting the steps of a relocation that is still in flight
    while the declaration is confirmed.
    (c) *A note to table 6.2, nothing changed:* the heights given for `B-t4` (0.0005 m) and `D-t4` (0.0003 m)
    are measured against the hand's height at the first step of the earlier bundle's close. Against the last
    step of its descent, up to which both bundles sent the same commands, the difference is zero.

## 11. Cost

One actor session, 502,807 tokens (estimate 900,000); the cycle stands at 8,917,161 of 10,000,000, which is
82,839 below the point of 9,000,000 at which usage is reported again, with 1,082,839 left. No further session was
called for by the registered condition, and none was held. The twenty-four validation runs took 159 minutes
of run time on one GPU, the eight development runs about 50. Framework 0.16.0 was written by the implementation
model and is not in the experiment's ledger. No review session was run.

## 12. What this shows, and what it does not

Written as three questions (PROJECT.md D52).

- **What is reused.** The planner, the bounds, the limits and every interface of framework 0.15.0, the
  cancellation with its grounds among them; ASPIRE's perception, solver and restricted executor; 71 of the 81
  functions of the shared package of round 10 unchanged; both monitors' schedules; the registered kind of change
  tied to where the hand is; the bundles of round 10 as the comparison.
- **What Friday adds here.** Six things registered before the session and read apart for both bundles: when the
  evidence came, what recognized it, which response stood before the close (prevention and interruption kept
  apart, neither required), what execution did afterwards with the skill, the binding, the state estimate and the
  plan, recovery, and completion with its declaration; four moments of the descent on new starts, so that the
  result does not rest on one position in a monitor's cycle; an irrelevant-change control in the drawer task; the
  look before each close read against that execution's binding in both tasks; perception requests counted by
  where they are made.
- **What the evidence establishes.**
  1. *From public counterexamples alone the actor found the assumption that failed in both tasks, and three more
     behind it.* "The grasp conditions seen at the pre-grasp look still hold at the close" (its A17); a
     confirmation that needs two checks comes after the close (A18); a close on nothing was read as a hold (A19);
     the drawer task's monitor took an emptied place under the open hand for a bottle taken (A20). It revised the
     shared skill, both monitors and the accounts, named the observations behind every change, and said which
     branch each timing would take. Every validation case took the branch it had named.
  2. *No close where the bottle had stood, in six of six registered cases, in two tasks, at four moments, on
     starts handed to no role.* Each with the evidence, the judgement naming the bound bottle, the response, the
     skill ended with the reason, the binding dropped, a new plan from a new observation, completion and a
     confirmed declaration. The bundle of round 10 closed there in five of the six.
  3. *Both kinds of response are on record, and where each came.* Five interruptions by a monitor's request at
     its first check that showed the bottle gone: four with the hand still 0.019 to 0.050 m above the grasp, one
     on the last step of the descent. One prevention by the shared skill's own look from the grasp pose, when no
     check of the monitor fell before the close.
  4. *An earlier successful check did not stay authoritative.* In every one of the six runs the look from above
     had seen the bottle at the binding 17 to 45 control steps before the newer evidence; the newer evidence
     decided.
  5. *The check at the point of action goes with the shared skill.* It is package code, the same in both tasks;
     it ran before every close of the shared skill in both, against that execution's binding, two bottles 0.09 m
     apart included; it withheld the one close no monitor had caught, in the task the skill was not written in.
  6. *No interruption without cause, in the revised bundles.* Unchanged starts and both irrelevant changes: the
     shared skill's action neither prevented nor interrupted, the changes seen and written down. The earlier
     drawer bundle cancels the skill's close for the other bottle's displacement; the revision removed that.
  7. *The earlier capability is kept,* on one frozen shared package, with the same commands step by step on every
     case in which nothing bound was displaced.
- **What it does not establish.**
  1. **A response in wall-clock time.** Perception is synchronous and the simulator waits: each look costs about
     0.6 s. In a world that does not wait, a look "with no control step before the close" is a look 0.6 s before
     it.
  2. **That the look before the close would stop a close in the bottle task.** It never had to: every registered
     case of that task put a check of the monitor before the close, in `B-t4` by one control step. And in that
     task the look mostly does not see the bottle as a bottle from the grasp pose (five of six closes went ahead
     on a low-scoring mask). The one prevention on record is in the drawer task, where the same look scores the
     bottle at 0.87 and more.
  3. **A stop on uncertainty.** The look withholds a close only when it sees the bottle somewhere else and nothing
     at the binding. When it cannot tell, the close goes ahead. A displaced bottle that is out of view was not
     run.
  4. **Changes outside the registered moments:** during the close itself ("about 12-15 steps of the close", which the
     actor names as what its revision still misses), during the carry or the set-down, of a place rather than of the
     bound thing, or of the second of two relocations.
  5. **An improvement of outcomes.** Both bundles complete all twelve cases; the difference is that the gripper
     does not close on nothing, and 20 to 60 control steps.
  6. **A correct account of who changed what.** On `D-other` the account takes the scene's change for the
     robot's and calls the task incomplete; and its words for the look before the close say more than the look
     read.
  7. **Parts of the revision no run exercised:** a monitor's cancel that the look does not confirm (the move sent
     again), the account's `violated` for a close at an invalid target, the bottle monitor's new holding
     threshold.
  8. A rate, a second actor, a third task, another scene family, whether the actor would have found the look
     inside `execute` without the operator's sentence that such calls are not bounded, general or phase-adaptive
     scheduling (not in the interface and not introduced), and anything about motion smoothness.
- **Reported apart, as the user asked:** when the evidence came, what recognized it, prevention or interruption
  and what execution did afterwards are in sections 6.1 and 6.2; recovery, completion and declarations in 6.1 and
  6.2; object effects are the host's and are in the host-only report; the checks in each task in 6.3; reuse in
  6.4; resource costs and perception time in sections 8 and 11. Compiled by the operator of the round, Agent B,
  from the raw records; not yet reviewed by Agent A.
  (Added 2026-11-19: reviewed by Agent A on 2026-11-18, `docs/agents/agent-a.md` A-0074. What the review changed in
  this report is in section 10, item 10.)
