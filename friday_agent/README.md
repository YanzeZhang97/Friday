# friday_agent

Execution layer of the Friday agent on top of ASPIRE v1 (`cap_harness`, read-only, in `../../ASPIRE-v1`).
Generated control, monitoring and recovery programs run in it without any LLM call between reset and
termination; an LLM prepares before episodes and analyses and revises afterwards.

**Operator-only.** This directory, like the plan and the runbook in `docs/research/`, is not to be given
to an offline experimental role (actor, coordinator, verifier, reporter). It says how the gate is built
and where it is still open.

State: **framework version 0.4.0, 2026-11-13 (uncommitted; 0.2.0 is commit `ce7f5ad`, 0.2.1 is commit
`b10db0e`, 0.2.2 is commit `8bdd367`, 0.3.0 is commit `3c999fd`).** Version 0.1.0 (2026-11-12, commit `5b0c910`, the first CPU prototype milestone) ran the code
of a bundle in the process of the host. Since 0.2.0 the program and the monitors -- their loading
included -- run in sandboxed worker processes, records are written to disk, the host has an evaluator,
and there are a shared usage ledger, a launcher for offline roles and a rehearsal driver. Two
subscription rehearsals have been run, both approved by the user, each with three model sessions on the
fake environment: the first on 0.2.0 found that an actor was not told which names a monitor has; 0.2.1
corrected that; in the second, on 0.2.2, an actor that was handed the corrected texts wrote a monitor
that loaded, judged every step and declared done (one session; see the two rehearsal sections). **Since
0.3.0 three episodes have run on the real LIBERO simulator, all with programs the operator provided**:
a deployment smoke, the microwave preflight (passes) and the collection episode of the drawer task with
upstream's original seed program, whose reset started the development clock (see "First episodes on
the real simulator"). **Since 0.4.0 two development cycles have been run** (the user's instruction of
2026-11-13, about 14:45 CST, and message of about 17:15): twice an actor session inspected the exported
episodes and handed over a revised program, and the host ran it as the next episode of the development
batch, whose three episodes are now used (see "First development cycle"). **No monitor has been
written by an actor or run on the real simulator.** The fake environment checks
infrastructure only: no test and no rehearsal says that a real monitor judges a drawer correctly.

**Addition, 2026-11-14 00:30 CST: framework version 0.5.0 (uncommitted; 0.4.0 is commit `50cb7b7`).**
On the user's instruction of the evening of 2026-11-13 the continuation batch was activated and a third
actor session wrote a program, a monitor and checks under a requirement about other objects that the
user gave. The monitored development episode ran inside the development window, the bundle was frozen,
and three same-layout checks ran on seeds 1 to 3. An actor's monitor has now run on the real simulator
in four episodes; **in all of them its completion judgement stayed `unknown` and nothing was declared**
(see "Continuation batch"). The sentence above, "No monitor has been written by an actor or run on the
real simulator", describes the state before that evening.

**Addition, 2026-11-14 02:00 CST: framework version 0.6.0 (uncommitted; 0.5.0 is commit `94b33f0`).**
On the user's instruction of 2026-11-14 (about 00:55 CST) a second development round was opened, with
three corrections by the framework made first on the CPU: the geometry a monitor feature tells of a
candidate (it carried the sizes of an oriented box under a name that read as sizes along x, y and z,
without the box's orientation), the host's evaluation of dropping (a height against the start is not a
drop detector), and windows of their own for the frozen checks and the final report. The cumulative
token allowance was raised from 2,000,000 to 3,000,000 with every earlier charge retained, and a
four-hour development window was opened for this round. See "Round 2".

**Addition, 2026-11-14 16:00 CST: framework version 0.7.0 (uncommitted; 0.6.0 is commit `2a0d816`).**
The machine stopped at about 03:15:40 CST during the final-report session of round 2 and was up again
at 14:47. The session's usage was recovered from the client's transcript and entered in the ledger with
its uncertainty; 92,968 tokens of the 3,000,000 are left, which covers neither a new report session nor
another actor session, so nothing has been launched. On the user's instruction of about 15:20 CST the
next round is prepared on the CPU: a session scope in which the actor explains why its monitor declared
in some runs and not in others, a digest in every export, an audit of new start states (run: seeds 4 to
10, all distinct), and a correction of the task statement about starts. See "After round 2".

**Addition, 2026-11-14 17:50 CST: the user's instruction of about 17:30 CST (round 3).** The cumulative
allowance is raised from 3,000,000 to 4,500,000 with every earlier charge retained; a third development
round has a four-hour window and at most three development episodes; the records of seeds 1 to 3 are
handed to the actor and those starts become development and regression cases; the actor hands over its
learning records with its code; reports are compiled from those records and the host's structured
results, without a report-only session over the full traces by default; validation is on the registered
starts 4 to 8 after the whole bundle is frozen. Framework 0.7.0 carries these terms and is committed
before any development run of the round. See "Round 3: terms and preparation".

**Addition, 2026-11-14 20:13 CST: round 3 has run (framework 0.7.1, commits `4c183b7` and `3ee6f4e`).**
One actor session (0005, 571,678 tokens) diagnosed from the public records of four runs why its monitor
had declared in some and not in others, and handed over a revised monitor and program with its
learning records. The hand-over ran in the round's three development episodes from the three known
starts and ended as declared in each; the bundle was frozen and run unchanged on the registered starts
4 to 8, where it ended as declared on four and undeclared on one. The earlier frozen bundle was run on
the same five starts as a baseline. The records of this round are not committed yet. See "Round 3".

**Addition, 2026-11-15 03:34 CST, by Agent B as operator of round 5: framework version 0.9.0 (uncommitted;
0.8.0 with the records of round 4 is commit `b7b75d9`).** The user's instruction of 2026-11-15, about
02:35 CST (PROJECT.md D49; in full in `docs/agents/agent-b.md`, B-0067): the next round tests whether
the agent can learn a better, searchable and composable skill model from execution evidence. Its main
line is a situation with two relevant obstructing objects and the actor's revision of its model; one
small recovery probe of the unchanged frozen bundle is part of it. The cumulative allowance is
5,000,000 (ledger line 62); a fifth development round has four hours and at most three development
episodes; generic resource limits were raised, registered before collection and the same for the
earlier and the revised model. Nothing of the planner is changed. See "Round 5: preparation".

**Addition, 2026-11-15 06:11 CST, by Agent B: round 5 has run (framework 0.9.0, uncommitted).** The frozen
bundle of round 4, unchanged, was run in a recovery probe and in a start with two obstructing objects.
One actor session (0007, 491,861 tokens) was handed the public records of its own model's runs,
diagnosed them and handed over a revised skill model with one change of execution and three of the
monitor, each reported apart. The revised bundle and the earlier one were frozen and run on five
validation cases under the same limits, and the revised one once more under the neutral ordering:
fourteen runs, all valid. By the public record the planning decision changed at the first search
exactly where the earlier model's own trace shows a prediction or a binding going wrong, and every
prediction of the revised model was confirmed by the next observation. The records of this round are
not committed. See "Round 5".

**Addition, 2026-11-15 09:43 CST, by Agent B: the current assessment of round 5, as agreed with the user.**
The user refined the operator's assessment in six points and agreed with the revised one (in full in
`docs/agents/agent-b.md` B-0070; `PROJECT.md` D50). In the user's wording, with one sentence the user
agreed to add: round 5 is a concrete, bounded demonstration that an agent can revise its skill
representation from execution counterexamples, and that an unchanged planner can use the revision to
improve decisions on unseen starts within the tested setting; local benefits were observed, some of them
jointly attributable to model and execution changes; the revision was not applied consistently across
the system, the monitor still tracking a single object; reliability across learning sessions, broader
transfer, the benefit of learned plan estimates, search scalability and amortized cost remain
unestablished. See "Round 5", subsection 8, and section 10 of the public report.

**Addition, 2026-11-15 10:03 CST, by Agent B: the assessment of round 5 corrected and restated on the user's follow-up
of 09:49 CST** (in full in `docs/agents/agent-b.md` B-0072; `PROJECT.md` D51). The primary task outcome is
completion while satisfying the user's requirements, which include avoiding adverse effects on other objects;
the benchmark's drawer criterion is one component of it. The central conclusion now reads "an unchanged
planner, under the same registered limits, can use the revision" and "false cancellations". Benchmark
completion, completion satisfying the registered object-protection criteria, the completion declaration and
the episode's end are reported apart; the first two are the host's and stay in the host-only report. See
"Round 5", subsection 8, and section 11 of the public report. The follow-up work the user ordered with it (a
commit of this milestone, six more frozen episodes, one carry-height comparison, one focused actor session
with its validation, the allowance at 6,000,000) is recorded as it is done.

**Addition, 2026-11-15 11:56 CST, by Agent B: the milestone is committed and the frozen extension has run (framework
0.10.0, uncommitted; the frozen bundles stay those of commit `147f194`).** Commit `147f194` holds framework 0.9.0
and the records of round 5. The allowance is 6,000,000 (ledger line 72). The two bundles frozen in round 5 ran,
unchanged and from a worktree of that commit, on three starts selected by a rule written before any of them was
reset: six runs, all valid, no model session. By the public record the revised bundle selected and composed as
its own facts call for on all three, had every prediction confirmed and declared each time; the earlier bundle's
goal check held in none; the revised bundle's monitor raised its unsupported cancel again in two of the three.
One further run compared the revised bundle with a labelled variant whose carry height is fixed: the plan is
retained, and keeping the placed thing standing depends on the height adaptation. By the rule registered
beforehand the next actor session addresses the monitor. See "After round 5" (two sections), "Round 6", and
`records/2026-11-15-follow-up/report.md`.

**Addition, 2026-11-15 13:29 CST, by Agent B: round 6 has run (framework 0.10.0, uncommitted).** One actor session (0008,
489,271 tokens) was handed the public records of its bundle's runs and asked what its monitor had judged in them.
Told no finding, it read all 23 displacement events as unsupported, diagnosed a single tracked thing as the
cause, and handed over a monitor that keeps one place per standing instance; the skill model and the program are
unchanged. Judged again on the handed records the revised monitor raised none of those events and reported the
two falls that had gone unreported. On six new starts it raised the event only in the two positive controls, in
which the host had moved an object, where round 5's bundle raised it at fourteen checks without one; plans,
predictions and declarations are the same for both bundles. 1,016,335 tokens of the allowance are left. See
"Round 6" (two sections) and `records/2026-11-15-round-6/report.md`.

**Addition, 2026-11-15 19:46 CST, by Agent B: the milestone of round 6 is committed, and the allowance is 10,000,000
(framework 0.10.1, uncommitted).** Commit `4d39dca` holds framework 0.10.0 (code hash `b53de775efd5...`, the hash
every summary of round 6 carries), the public records of the follow-up and of round 6, and the documents, with
the qualifications agreed after Agent A's review (section 9 of the round 6 report, section 7 of the follow-up
report). On the user's instruction of about 19:28 CST (PROJECT.md D54; in full in `docs/agents/agent-b.md`
B-0078) the cumulative allowance goes from 6,000,000 to 10,000,000: 4,000,000 are added, nothing is reset, and
every earlier charge stays (ledger line 82, 19:45:01 CST; 4,983,665 charged before it; 5,016,335 left). The
allowance is a ceiling and not a target. No per-session allowance exists; a session is estimated before it runs
and reconciled after. The user asked to be told again at about 9,000,000 of cumulative use: the campaign names
that number (`budget.report_to_user_at_tokens`) and the ledger's summary says when the report is due
(`report_to_user_due`); nothing is refused because of it. Framework 0.10.1 is this change and nothing else: the
campaign contract and the configuration, two lines of the ledger's summary, and the tests of the allowance
(1933 pass, 1 skipped; ruff clean). The models stay as they were: the implementation on Fable 5.2 at `max`, the
offline experimental roles on `claude-opus-5-5` at `xhigh`, on the subscription route.

**Addition, 2026-11-16 00:49 CST, by Agent B: the closed-loop probe and round 7 have run (frameworks 0.11.0 and
0.12.0, uncommitted).** The user's direction of 2026-11-15, about 19:28 CST (PROJECT.md D54), asks first for the
connection from detection to action. *The probe:* the bundle frozen in round 6 ran unchanged on six registered
runs, three situations in two contexts. A change in the scene reached the plan through the model's observation
between skills, and in one context the planner recomposed its skills and finished; in the other the bundle
stopped on a recoverable task, so by the registered rule it does not handle the cases. *Round 7, the learning
step:* an actor was given the public records and the requirements, no diagnosis and no repair. In two sessions
(826,291 tokens) it found from the records that the scene had changed, found the latched fact of its own model
that kept it from acting and then a failed solver call, and changed the model only. A review session with an
independent context (308,736 tokens) gave findings and validation requirements before the validation. On fresh
starts the frozen revision recomposes where the earlier bundle stops, and then runs out of the episode's 3,000
control steps before the pull. **By the rules registered before the session the revision does not hold: the
target case did not end as a complete task. The other rules are met; nothing that worked before was lost.** A
further blocking change, reported apart, was recovered by neither bundle, and no run shows a reaction inside a
running skill. 3,881,308 tokens of the allowance are left. See "The closed-loop probe" (two sections), "Round
7" (two sections), `records/2026-11-15-closed-loop-probe/report.md` and `records/2026-11-15-round-7/report.md`.

**Addition, 2026-11-16 02:55 CST, by Agent B: round 8, reuse on a nearby task, has run (frameworks 0.13.0 to 0.13.2,
uncommitted).** A review session curated a package from the bundle frozen in round 7: 59 functions, copied by
the host unchanged. A fresh actor was given that package, the interface guides and one look-only record of a new
task of the same scene family, "Put the wine bottle on the top of the drawer", and nothing else of the drawer
task. Its first hand-over did the task on its first run; nothing declared completion, because the task text we
gave it had left out that the monitor judges and declares completion. After one retry, the frozen bundle ended
four of four starts it had not seen as complete tasks, given the host's results. **It did not reuse the skill:**
it uses 27 helper functions of the package as they are (330 lines), rewrote none, left 32 unused, among them the
relocation skill and the motion helpers, and wrote its own grasp, carry and set-down after the pattern of the
package's. **By the rules registered before the sessions the reuse step does not hold: the task was completed
(U1) and not by functions of the package (U2).** No actor ran without the package, so what the package
contributed is not measured. The actor's stated reasons for not using the skill include the gap round 7 found:
the package's motion helper swallows a monitor's cancel. Three sessions, 1,097,591 tokens; 2,783,717 are left.
See "Round 8" (two sections) and `records/2026-11-16-round-8/report.md`.

**Addition, 2026-11-16 13:12 CST, by Agent B: the milestone of the probe and of rounds 7 and 8 is committed, and round 9
is registered and has started (framework 0.14.0, uncommitted).** Commit `23fade0` holds frameworks 0.10.1 to
0.13.2 (code hash `f21c99beb260...`), the public records of the closed-loop probe and of rounds 7 and 8, and the
documents, with the assessments as they were: round 7's registered recovery rule not met, round 8's rule of
direct skill reuse not met, the disclosed deviations and corrections kept as written. On the user's instruction
of 2026-11-16, about 11:52 CST (PROJECT.md D55; in full in `docs/agents/agent-b.md` B-0088), a ninth round
follows: the actor of round 8 says which assumptions of the shared skill package limit where it applies and
revises it; one frozen package then runs both tasks; reuse is read from execution, by which function sent each
control step, and no longer from a count of calls. An episode has 4,500 control steps and its monitors 450
perception requests, registered before collection and the same for the bundles that are compared. Framework
0.14.0 has three corrections of what the framework provides (the grounds of a cancellation reach the program;
the planner says how an episode ended; only the newest limit changes are told) and four additions (the origin
of every tool call; a package shared by several tasks; the limits and the round; a third kind of registered
change). See "Round 9" (preparation) and the framework register.

**Addition, 2026-11-16 17:11 CST, by Agent B: round 9 is run and read (framework 0.14.0, uncommitted).** One actor
session (724,372 tokens) named twelve assumptions that limit where the shared package applies, revised the package
into one skill with its own declaration entry, and removed its second task's own grasp, carry and set-down in
favour of it. Its first hand-over was frozen. On ten starts handed to no role, the two bundles built on the one
frozen package ended ten of ten runs as complete tasks, given the host's results, and the shared skill sent every
control step of the manipulation the two tasks have in common. On the one case with a change during execution the
six registered links from observation to verified outcome are on record. **By the rules registered before the
session the revision of the shared package holds (V1 to V3) and the loop on a change during execution holds (V4,
V5).** Beside that: nothing was cancelled (the skill noticed the change at a look of its own, 183 steps after the
monitor's features first showed it); the earlier bundle, which does not look, also completed that case; the
agent's own account blamed the robot for the change of the control case; and no actor ran without the package.
7,940,655 of 10,000,000 tokens are charged. See "Round 9" (two sections) and `records/2026-11-16-round-9/report.md`.

**Addition, 2026-11-16 20:23 CST, by Agent A: framework 0.14.0 and round 9 are committed, and round 10 is registered
and has started (framework 0.15.0, uncommitted).** Commit `d14fa32` holds framework 0.14.0 (code hash
`16236cc4c198...`), the public records of round 9 and the documents, with the registered verdicts and their
qualifications as they were, in the user's words: "Shared-skill reuse and preservation of the earlier capability
were demonstrated in the tested cases. The change case demonstrated checkpoint-based detection, the skill stopping
itself, and replanning. It did not demonstrate monitor-triggered interruption of the action in flight." On the
user's instruction of 2026-11-16, about 19:25 CST (PROJECT.md D56; in full in `docs/agents/agent-a.md` A-0069), a
tenth round follows, "focused on detecting changes during execution, interrupting invalid actions, and recovering
safely": the change now comes after the shared skill's last look at what it is bound to, while the hand is coming
down on it. The bundle frozen in round 9 runs first, unchanged, and its public records are the counterexample; the
actor of round 9 diagnoses them and revises what it handed over, with nothing of ours; six links of the response
are scored apart, and a skill that stops at a look of its own is no longer counted as an interruption. Framework
0.15.0 adds a fourth kind of registered change, the round and its terms, and two general sentences of a later
session's task; it changes nothing that runs an episode. See "Round 10" (preparation) and the framework register.

**Addition, 2026-11-17 00:03 CST, by Agent A: round 10 is run and read (framework 0.15.0, uncommitted).** The bundle frozen
in round 9 gave the counterexample: with the bound thing displaced after the skill's last look, its monitor's
feature showed the thing at its new place, nothing judged it, and the gripper closed where nothing stood. One
actor session (473,699 tokens) found the two causes from the public records alone (its monitor does not watch the
bound thing's place; its motion helper sends a cancelled move again) and revised the monitor, the skill model and
the execution code. Its first hand-over was frozen. On the development case and on one of the two validation
cases with the change, all six registered links are on record, with a monitor's cancel on the move in flight and
no close where the thing had stood. On the other the monitor's second check fell on the control step at which
the gripper began to close, and nothing was interrupted. **By the rules registered before the session, the
response to a change after the shared skill's last check does not hold (one of two change cases); the controls
hold; the earlier capability is kept on one frozen shared skill in both tasks.** Both bundles end all ten
validation cases as complete tasks, given the host's results. The interruption that was shown came two control
steps before the close; the same change inside the shared skill of the drawer task was not interrupted; and
perception is synchronous, so nothing here shows a response in wall-clock time. See "Round 10" (two sections) and
`records/2026-11-16-round-10/report.md`.

**Addition, 2026-11-25 03:05 CST, by Agent B (operator): round 19 has run as a frozen-transfer pilot (framework 0.28.0 and its records
uncommitted).** The user's instructions of 2026-11-24 and 2026-11-25 (PROJECT.md D67, D68). First a check of the
existing interfaces at no model call: **the existing interfaces could not express the new goal; no episodes were
run** (a goal is the name of a function of one task's program, and the completion declaration comes from that task's
own monitor). Then, as approved, one offline preparation session per method for `libero_goal_swap:8` ("Put the bowl
on the plate"), each submission frozen before its first run, and one run per method from each of five of the
benchmark's own starts. Friday's session wrote a task part, a declaration and a monitor on the frozen package and
planner of round 18; ASPIRE's wrote one program from the pinned release; both had the same task text, the same
reset-only look and the same limits. **Framework 0.28.0** adds the two preparation workspaces from one common text
and freezing before a first run; nothing a program meets changed. Ten runs, all valid, none with a model call.
**The benchmark's goal held at the end in 5 of 5 runs for each method. By the rule registered before any run (goal at
the end and objects protected throughout, the bowl measured like every other thing) the primary outcome is 3 of 5
for Friday and 2 of 5 for ASPIRE; every miss is the bowl tilting past the host's reference while carried.** Friday's
new monitor declared correctly in 5 of 5. The bottle never needed to move: these starts did not test bottle-skill
transfer, and Friday's session named no shared skill in its declaration, so no frozen skill was selected; frozen
package helpers sent all of its control steps. Preparation took 746,763 tokens for Friday and 568,404 for ASPIRE.
See "Round 19" below and `records/2026-11-25-round-19-frozen-transfer/report.md`.

**Addition, 2026-11-25 13:05 CST, by Agent B: round 19 is closed and frameworks 0.27.0 and 0.28.0 are committed as two
milestones, with a correction.** The user's instruction of 2026-11-25 (PROJECT.md D69). Framework 0.27.0 with the
comparison before round 19 is one commit; framework 0.28.0 with round 19's public records and report is the next. Raw
runs and host-only records stay outside both. The registered results of round 19 stand: both methods reached the
benchmark goal on 5 of 5 starts; Friday met the registered quality criterion on 3 of 5 and ASPIRE on 2 of 5; none of
those starts exercised bottle-skill transfer. A dated correction is added to round 19's report: Friday used fewer
control steps on s1, s3 and s5; ASPIRE used fewer on s2 and s4 and had shorter wall-clock time on all five (section 9
of the report had said that ASPIRE used fewer at four of five starts, which misread its own table). What follows is a
comparison on the same instruction over three registered conditions, with a revised quality rule registered before
collection and a cumulative allowance of 17,000,000 tokens on the same ledger; neither is part of these two commits.

**Addition, 2026-12-03 04:30 CST, by Agent B (operator): frameworks 0.38.0 and 0.39.0 are committed at the user's word, as two
commits, in the local repository only; the records of round 33 from B-0154 on follow in a third.** The user's word
(2026-12-03 04:20 CST, PROJECT.md D95, item 1): "Please commit frameworks 0.38.0 and 0.39.0 and the Round 33 records from
B-0154 onward, keeping the framework versions and study records identifiable. Do this before the new harness work. Keep
the commits local." The saved sources hold a complete tree for each version, and each is a commit: `9ea8bf3`, framework
0.38.0 as it was frozen for the continuation of round 33 (the host-side snapshot of 2026-12-02 15:08 CST, from which the
round's read-only run tree was copied); and the commit that holds this paragraph, framework 0.39.0 (the host-side snapshot
of 2026-12-03 01:39 CST, file for file the working tree and the read-only run tree that the steps, sessions and episodes of
round 33 after its addendum ran from) with this README. Each tree was taken out and the whole suite run on it again before
its commit. The two sections on 0.38.0 and 0.39.0 below say "uncommitted" as they were written; they are left as they were
written. When this was written the released library was the version it had been before round 33 (L3), and the candidate the
Curator handed over in round 33 was no version of it. Raw runs, host-only evaluations, starts, sealed goals and outcomes,
reference values and measurements stay outside the repository.

**Addition, 2026-12-02 05:26 CST, by Agent B (operator): frameworks 0.37.0 and 0.37.1 are committed at the user's word, as two
commits, in the local repository only; the records of round 32 follow in a third.** The user's word at the close-out of
round 32 (2026-12-02 05:09 CST, item 2): "Commit frameworks 0.37.0 and 0.37.1 and their Round 32 records locally. Keep
the versions distinguishable in the commit history where the saved sources support it. Preserve the original validator
refusal, the dated registration addendum, the acceptance of session 0068's unchanged hand-over, and the results as
recorded. Keep host-only evidence outside the repository. Do not push." The saved sources hold a complete tree for each
version, and each is a commit: `b8623ab`, framework 0.37.0 as it was frozen for the cycle of round 32 (the host-side
snapshot of 2026-12-01 11:32 CST, from which the round's read-only run tree was copied); and the commit that holds this
paragraph, framework 0.37.1 (the host-side snapshot of 2026-12-01 22:43 CST, file for file the working tree) with this
README. Each tree was taken out and the whole suite run on it again before its commit. An earlier snapshot under the
number 0.37.0 (2026-12-01 05:32 CST, before the refinement of D90 and before anything used it) is kept on the host and is
not a commit of its own. The two sections on 0.37.0 and 0.37.1 below say "uncommitted" as they were written; they are
left as they were written. The publication checks of the package the Curator handed over in round 32 are deferred at the
user's word: the package is kept as handed over with its decision `narrow`, and the released library stays the released
version. Raw runs, host-only evaluations, starts, sealed goals and outcomes, reference values and measurements stay
outside the repository.

**Addition, 2026-12-01 03:12 CST, by Agent B (operator): frameworks 0.30.0 to 0.36.0 and their records are committed at the user's
word, as three milestones, in the local repository only.** The user's instruction of 2026-12-01 (PROJECT.md D89, item
1.3): "Commit the verified work through framework 0.36.0 and its records. Separate milestones where the source history
supports it. Preserve original scores, dated corrections, snapshot limitations, and host-only evidence boundaries.
Leave the commits local." The source history holds three complete trees, and each is a commit: `b27fdfc`, framework
0.31.0 with 0.30.0 and the records and report of round 23 (the host-side snapshot of 2026-11-26); `2420e45`, frameworks
0.32.0 to 0.34.0 (the host-side snapshot of 2026-11-30 09:24, taken before any file of 0.35.0 was in the tree); and the
commit that holds this paragraph, frameworks 0.35.0 and 0.36.0 with this README, `PROJECT.md` and both agents' logs as
they stand. Each tree was taken out of its commit and the whole suite run on it again before the commit. What could not
be made a commit of its own, and why: 0.30.0 is kept on the host as sources only; 0.32.0 as sources and configuration
only; 0.33.0 to 0.33.2 and 0.35.0 were never kept apart. The sections below say "uncommitted" where they were written
before these commits; they are left as they were written. Raw runs, host-only evaluations, starts, sealed goals,
reference values and measurements stay outside the repository.

**Addition, 2026-11-25 19:19 CST, by Agent B (operator): the harness of one learning cycle of three offline roles is written
and walked through on the CPU (framework 0.30.0, uncommitted); no model session has been opened.** The user's
instruction of 2026-11-25 about 18:40 CST (PROJECT.md D70). Framework 0.29.0 and the comparison's records are committed
(`c0d6a16`). Framework 0.30.0 adds the released skill library with its versions, the Proposer and the Curator beside
the Actor, and version 2 of the Actor's harness (the user's one sentence in the preparation of a new task). The whole
pilot does not fit what is left of the cumulative allowance (1,641,090 of 17,000,000 tokens), so the estimate and the
options are with the user before any session; nothing of the pilot is registered yet. See "The harness of one learning
cycle of three roles".

**Addition, 2026-11-25 18:45 CST, by Agent B (operator): the comparison on three conditions is closed and committed at the
user's word (framework 0.29.0).** The user's instruction of 2026-11-25 about 18:40 CST (PROJECT.md D70). The registered
result is preserved as the user states it: "both methods scored 15/15. Friday left the bottle in place on all five
bypass starts and used its frozen relocation skill on all five clearance starts. ASPIRE safely relocated the bottle in
both conditions and was faster when clearance was required." Before the commit the wall-clock ranges of the report's
summary table were reconciled with its table by run (they had been cut down to the whole second where the rows are
rounded, one second apart at five ends; a dated note is in section 9 of the report). Avoidable movement stays a
separate quality metric: the primary outcome remains goal completion with objects protected throughout, and safe,
purposeful relocation is permissible. What follows is a milestone of its own and not part of this commit: a harness
of three offline roles (Proposer, Actor, Curator), one prospective learning cycle on a learning task, and a paired
test of the library before and after it on a different goal.

**Addition, 2026-11-25 17:15 CST, by Agent B (operator): the bowl-on-plate comparison on three conditions has run
(framework 0.29.0 and its records uncommitted).** The user's instruction of 2026-11-25 (PROJECT.md D69). After an
audit of SafeLIBERO and LIBERO-Recover (no published case fits the three bottle conditions; clear uses the
benchmark's own starts, bypass and clearance are constructed and labelled so), three conditions of "Put the bowl on
the plate" were established on the host side and registered, with a revised quality rule (evaluation version 4:
handling phases read from the trajectory). One matched offline preparation session per method, each frozen before any
run; five native starts under the three conditions, thirty runs, all valid, no model call. **Both methods met the
primary outcome on 15 of 15.** Under bypass Friday left the bottle alone in 5 of 5 and ASPIRE moved it aside in 5 of
5; under clearance both moved it and released it upright in 5 of 5, Friday by executing the frozen shared skill
`relocate_bottle` of round 18 in all five. The original reading (every thing against the tilt reference) gives 8 and
6 of 15, every miss a tilt of the bowl while carried. The cumulative allowance is 17,000,000. See "The bowl-on-plate
comparison on three conditions" and `records/2026-11-25-bowl-conditions-comparison/report.md`.

**Addition, 2026-11-24 18:45 CST, by Agent B (operator): the four-case comparison before round 19 has run (framework 0.27.0 and its records
uncommitted).** The user's instruction of 2026-11-24 (PROJECT.md D66): before a round 19 objective is chosen, compare
checking earlier placements first against round 18's direct regeneration on four chosen cases, timed from the handoff
and then executed through the task; no actor session. **Framework 0.27.0** adds one thing on the host side, a clock
of every public row (when it arrived, when it was written), in a file beside the host's record; the public record is
byte for byte what it was. Twenty-four timed runs (three of each policy on each case) and one supplementary run, all
valid, none with a model call. **By the rule registered before timing, earlier-placements-first shows no meaningful
time saving in any of the four cases, and direct regeneration stays the default.** Selecting the next action took
1.13 to 1.44 s in every run, about four fifths of it the planner's observation after the skill, which both policies
share; the search itself, the only part in which they differ, took 0.17 to 0.28 s. All 24 runs released the bottle
standing, protected the objects, completed the goal and declared correctly; where an earlier placement was reused the
task took 220 more control steps. In the case built for an early hit the host found the second eligible earlier
placement feasible, and the policy's own frame check refused it and reached the fifth: a hit at rank 1 or 2 was not
exercised. The earlier-first variant is the operator's code, not an actor's. See "The comparison before round 19"
below and `records/2026-11-24-earlier-first-comparison/report.md`. The three objectives proposed for round 19 stay
deferred and the two deferred items stay unscheduled.

**Addition, 2026-11-24 13:00 CST, by Agent B (operator): the evaluator's correction and round 18 are committed at the user's word, as two
scoped commits (PROJECT.md D66; the user's words in full in `docs/agents/agent-b.md` B-0113).** Framework 0.25.0 (evaluation
version 3 of the effects on objects and its regression tests) is commit `204d953`, exactly the tree tested before
0.26.0 was begun. Framework 0.26.0, the public records and the report of round 18 (`records/2026-11-23-round-18/`) and
the supporting documentation are the commit after it. The historical results stand; host-only evaluations stay outside
the repository. Where the section on round 18 below and its report say "not committed", they describe the state
before this addition. Before a round 19 is chosen, the user asks for a comparison of four cases (earlier placements
checked first against round 18's direct regeneration, timed from the hand-off and then executed); no actor session is
opened for it, and it is reported apart when it has run. The two deferred items stay unscheduled.

**Addition, 2026-11-23 22:25 CST, by Agent B (operator): round 18 has run (frameworks 0.25.0 and 0.26.0 and its records uncommitted).** The
user's instruction of 2026-11-23 after the review of round 17 (PROJECT.md D65): fix the host's evaluator in a version
of its own, then ask that "the existing task planner should be able to take over when a skill ends early". **0.25.0**
is evaluation version 3 of the effects on objects: placed stably needs evidence that the hand let go, and a thing
lifted and still in the hand at the end is carried and not placed; versions 1 and 2 and every score on record are
untouched. **0.26.0** adds, host side only, a registered change that moves several standing things at one step while
the hand is under way, and the round's terms. The actor (session 0025, 561,835 tokens) was given its public records,
the existing interfaces, the standing task constraints and one capability requirement in the user's words; it gave its
shared skill model a skill whose precondition is the held state (`place_held_bottle`). On eighteen validation runs on
new, matched starts (nine cases, frozen round 17 and the revision on each, all valid, no model call): **complete
tasks with objects protected 6 of 9 for frozen round 17 and 9 of 9 for the revision.** In the three runs of a
registered hand-off condition the baseline's planner again had no candidate and the episode ended with the bottle in
the gripper; the revision's planner selected an action from the held state, cuRobo validated the carried motion, the
bottle was released standing, and the task was completed with a correct declaration, in all three. One strategy
(regenerate places from the current frame, leave out the failed place) worked in both registered conditions;
adaptive strategy selection is not claimed, and no earlier placement alternative was reused. The regressions and the
controls of both tasks are unchanged. See "Round 18" below and `records/2026-11-23-round-18/report.md`.

**Addition, 2026-11-23 17:01 CST, by Agent B (operator): round 17 is committed at the user's word (PROJECT.md D65).** Frameworks
0.23.0 and 0.24.0, the tests, the public records and the report of round 17 are committed together, the result
preserved as registered: complete tasks with objects protected improved from 8 of 11 to 9 of 11, and in both
registered hand-off cases each bundle recognized that the bottle was still held and proposed zero follow-up
candidates. The host's evaluation of objects, which takes a bottle at rest in a still gripper for placed, is to be
corrected in a version of its own after this commit; historical scores and round 17's registered reading stay. The
user deferred a change of the scene across surfaces for the second task and richer diagnostics of a rejected path.
Where the text below says that 0.24.0 and round 17 are uncommitted, it describes the state before this addition.

**Addition, 2026-11-23 02:21 CST, by Agent B (operator): round 17 has run (framework 0.24.0 and its records uncommitted).** The
user's instruction of 2026-11-22 after the review of round 16 (PROJECT.md D64): take 16B as the baseline and ask
whether Friday can learn, from the evidence that the planner knew the bottle was held and had no action from that
state, to make a useful next decision through its existing planner. A generic check-only interface was approved under
a condition, which held: `plan_motion` cannot check a path a program proposes. **Framework 0.23.0** adds
`check_motion` (a validated path, a rejected path and an unanswered request are three different results; cuRobo's own
check of a configuration applied to every point; the collision model untouched), versioned and tested on its own;
**0.24.0** is the host side. Two actor sessions (0023: 333,770 budget tokens; 0024, under the registered rule:
371,750; cumulative 12,256,462 of 15,000,000, 2,743,538 left). On twenty-two validation runs on new starts:
**complete tasks with object protection, baseline 8 of 11, revision 9 of 11**; the one case of difference is where a
checked straight carry replaces an unchecked put-back that tilts the bowl. **In the registered hand-off case a
held-state hand-off occurred in all four runs and the planner had no candidate in any**: the actor changed its skill
in both sessions and gave the planner no action from a held bottle, so the user's question is answered in the
negative for these sessions; a continuation existed from each held pose and was verified down to the standing pose,
not to a completed placement. Found on the host side: the evaluation of objects takes a bottle at rest in a still
hand for placed (fixed as a reading before the validation). See "Round 17: planning after a hand-off with the bottle
held" and `records/2026-11-22-round-17/report.md`. The motion service and PyRoki are stopped; SAM3 is left running.
Nothing after `4ea5f94` is committed: round 17 waits for the user's review.

**Addition, 2026-11-22 16:29 CST, by Agent B (operator): the user has reviewed round 16; 16A and 16B are committed as two
separately identifiable milestones, and the next round starts from 16B.** The user's decisions (PROJECT.md D64; in full
in `docs/agents/agent-b.md` B-0106): the baseline of 16B was read as intended (session 0019 was round 15's hand-over;
16B was a fresh attempt from it), and **6 of 9 against 8 of 9 is reported as the matched comparison between round 15
and round 16B**; the revision's two successful descents count as completed placements with objects protected, the
registered outcome standing together with its limitation (after the motion service gave no answer, the skill used its
earlier check and a fresh view of the landing spot and commanded a straight descent; that final segment had no fresh
cuRobo verification, and the actor had not been given a requirement to obtain one); 16A's report carries a dated
correction (its `duration_s` figures are planned trajectory durations and cannot support a claim about planner compute
time). The commits: **16A is `b440a8a`** (framework 0.21.1 and `records/2026-11-21-round-16/`, exactly as snapshotted
on 2026-11-22 07:34:10 CST before 16B began; Agent A's work, committed by Agent B at the user's word), and **16B is the
commit after it** (framework 0.21.2 and 0.22.0, `records/2026-11-22-round-16B/`, this file, `PROJECT.md`, Agent B's
log, and the dated correction in 16A's report). Neither holds a run directory, a session record, a registration, a
case, a definition of a change or a fault, or an evaluation of the host. The next round's question, in the user's
words: "one planning loop that handles ordinary execution and the state left behind when a skill ends early"; a
generic check-only interface for a proposed short segment is approved if the existing interface cannot give it, to be
versioned and tested on its own and given equally to both bundles. Nothing of that round is run yet at the time of
this addition.

**Addition, 2026-11-22 13:42 CST, by Agent B (operator): round 16B has run (framework 0.22.0 and its records uncommitted;
round 16 below is kept as it was and is called 16A).** The user's instruction of 2026-11-22 (PROJECT.md D63): keep 16A
reproducible and uncommitted, check on the CPU what happens when a skill ends with the bottle still in the gripper, let
the actor diagnose and revise from public evidence, register the evidence before validation, and compare with round
15's hand-over on fresh, matched starts. 16A was snapshotted with digests and its fourteen validation runs replay on
the CPU row for row. Two framework versions, each on its own: 0.21.2 (every action that sends control steps leaves a
row) and 0.22.0 (a second host-only fault of an interface, which makes the baseline end a skill holding the bottle).
One actor session (0022: 321,275 budget tokens; cumulative 11,550,942 of 15,000,000, 3,449,058 left). On eighteen
registered validation runs: **complete tasks with object protection, baseline 6 of 9, revision 8 of 9**; the two
cases of difference are the new situation, where **the baseline handed the bottle back to the planner, had no
candidate to consider and stopped holding it**, although a checked path to its chosen place and to every other
earlier candidate existed, and **the revision did not hand it back: it set the bottle down inside the skill with a
descent that the checking planner did not issue**. So continuing from a held-state hand-off is untested for the
revision in every registered case; in a supplementary probe added by the operator (the place taken during the carry)
it handed the bottle back too and also had nothing to do with it. No candidate of either bundle is reused: all are
generated again from the current frame. See "Round 16B: the hand-off with the bottle held" and
`records/2026-11-22-round-16B/report.md`. The motion service and PyRoki are stopped; SAM3 is left running. Nothing
after `40e0711` is committed: 16A and 16B both wait for the user's review.

**Addition, 2026-11-22 04:45 CST, by Agent A (operator): round 16 has run (framework 0.21.1 and its records
uncommitted).** The user's instruction of 2026-11-21, 20:23 CST (PROJECT.md D62): check the interfaces on the CPU before
the learning session, let the actor diagnose from public failure records under the user's new sentence, freeze, and
compare with round 15's frozen hand-over on fresh starts in three host-side cases, execution and search apart. The CPU
checks found two generic faults of the harness, each fixed and versioned on its own (0.20.1: a failing host listener is
now visible to the evaluator; 0.21.1: the copy of a session's work no longer leaves a large file out silently); 0.21.0
adds the host-only change "a standing thing moved after the pickup". Two actor sessions (0020: 349,079 budget tokens;
0021: 313,363; cumulative 11,229,667 of 15,000,000, 3,770,333 left): the second repaired a failure of the first's
hand-over in development. On fourteen validation runs: **complete tasks with object protection, baseline 6 of 7,
revision 6 of 7, no difference in any case by the registered comparison**; both recovered when the chosen place, or
every earlier place, was taken after the pickup, and when the checking planner gave no answer while carrying in the
first task; in the second task both struck the bowl with an unchecked put-back (the revision harder). Every recovery
released the bottle first: no held-object replanning, no reuse of earlier candidates, and no skill returned with the
bottle held, so the third situation of the instruction was read on the CPU only. See "Round 16: continuing from the
state the robot actually reaches" and `records/2026-11-21-round-16/report.md`. The motion service and PyRoki are
stopped; SAM3 is left running. Nothing after `40e0711` is committed.

**Addition, 2026-11-21 20:45 CST, by Agent A (operator; the user's instruction of 2026-11-21, 20:23 CST, PROJECT.md
D62, in full in `docs/agents/agent-a.md` A-0093): framework 0.20.0 and the public records of round 15 are committed as
a scoped milestone, with the attribution, the registered readings, every limit and the frozen bundles unchanged.** The
commit holds the 22 framework files of 0.20.0 (ten sources, one of them new: `interface_fault.py`; ten test files, two
of them new; the configuration and `pyproject.toml`), the public records of round 15 (`records/2026-11-20-round-15/`,
63 files), this file, `PROJECT.md`, Agent A's log and the dated notes at the ends of the plan and the runbook; it holds
no run directory, session record, registration, case, definition of a change or a fault, or evaluation of the host.
Round 15 closes in the user's words: complete tasks with object protection improved from 5/9 to 7/9; the revised
bundle recovered in two of three recoverable cases; its fallback descent lacked collision validation and tipped the
bowl in one run; every revised put-back released the bottle, so the runs never tested whether the new held-bottle
precondition would block an incompatible skill. The implementation model was Claude Fable 5.2 until 2026-11-20
18:05:13 CST (the client then reported the organisation's monthly limit for it reached) and Claude Opus 5.5 from
18:07:28 CST: framework 0.20.0 was written entirely under Fable 5.2 (its sources last changed 16:09 to 16:18 CST),
the freeze, the validation, the reading and the report under Opus 5.5. From D62 on, implementation and operator work
are Opus 5.5 at `max`; the actor and every other offline experimental role stay `claude-opus-5-5` at `xhigh`.
Validation seeds and the mapping of starts to changes and faults stay on the host side: the seed numbers that Agent
A's log had in two entries and one summary paragraph were replaced by a marker before the commit, the original text
kept on the host (A-0093). The eight bundles frozen in rounds 14 and 15 were rebuilt from the committed files under
0.20.0 with every digest equal to the freeze record; no file of an earlier round's records is changed. Before the
commit: 3127 passed, 1 skipped; ruff clean; code hash `586515b514fe...`, that of every run of round 15. Next, by the
same instruction (round 16, not started): the interfaces checked on the CPU first (a skill that returns with the
object still held; a descent cancelled partway and one cancelled within the target tolerance, followed through the
caller; a failing host listener made visible to the evaluator), generic fixes versioned apart and task-specific
repairs left to the actor; one actor session under the user's new instruction; freeze and a small matched comparison
with the bundles frozen in round 15 on fresh starts, three cases of it on the host side; execution and search
evaluated apart.

**Addition, 2026-11-20 21:45 CST, by Agent A (operator): round 15 has run (framework 0.20.0 and its records
uncommitted).** The user's instruction of 2026-11-20, about 15:40 CST (PROJECT.md D61): the actor was to diagnose from
public failure records and revise its state representation, skill preconditions and recovery logic, with the collision
model kept fixed. Framework 0.20.0 adds, as engineering, a registered fault of an interface (the checking planner gives
no answer while a thing is carried; host-only) that makes a skill end with the thing still in the hand on any start.
One actor session (0019; 371,982 budget tokens; cumulative 10,567,225 of 15,000,000, 4,432,775 left) handed over a
put-back of a bottle that cannot be carried (by retracing the lift), a fact and a precondition for a bottle in the
hand, and an account that tells a safe stop apart from recovery. On eight development and eighteen validation runs:
**complete tasks with object protection on new starts, baseline 5 of 9, revision 7 of 9**; after an unsuccessful skill
the revision's planning state agreed with the evidence at 18 of 18 searches, it ran no skill with an unmet
prerequisite, completed two of three recoverable cases and stopped safely where no recovery existed, where the
baseline ran the handle skill with the bottle in the hand three times (the bottle toppled and dropped). Its recovery
is an unchecked move taken where the planner refused or gave no answer, and once in twelve the carried bottle struck
the bowl: that run reached the goal and is not a complete task. See "Round 15: the execution-state-planning loop" and
`records/2026-11-20-round-15/report.md`. The motion service and PyRoki are stopped; SAM3 is left running. Nothing
after `733450f` is committed.

**Addition, 2026-11-20 15:58 CST, by Agent A (operator; the user's instruction of 2026-11-20, about 15:40 CST, PROJECT.md
D61, in full in `docs/agents/agent-a.md` A-0086): framework 0.19.1 and the records of round 14 are committed as a scoped
milestone, with the registered verdicts, every limit and the earlier frozen results unchanged.** The commit holds the
28 framework files of 0.19.1 (twelve sources, two of them new: `motion.py` and `motion_service.py`; the
configuration; the project file; fourteen test files, four of them new), the public records of round 14
(`records/2026-11-20-round-14/`, 82 files), this file, `PROJECT.md`, Agent A's log and the dated notes at the ends of
the plan and the runbook; it holds no run directory, session record, registration or evaluation of the host. In the
user's words: "Preserve the original acceptance verdicts, limitations, and earlier frozen results." So: of the
readiness tests, the clause the operator had added to the second one ("judged as predicted") stays not met for the
baseline, beside the three sentences of the user that hold; on new starts the baseline and the revision each
complete the same 7 of 8 cases with object protection, the revision changed search decisions and no outcome; the
eighth case stays a failure of object protection of the complete system; round 13's C1 stays not met. The limits
stay as written (what the cameras do not show, the conservative cover of a carried thing and the one marginal
refusal it produced, the moves that are not on checked paths, the unwatched tilt during the lift, refusals that name
no constraint, one run per case, synchronous perception, cost reported apart). The four bundles frozen in round 14
and the two frozen in round 13 were rebuilt from the committed files under 0.19.1 with every digest equal to the
freeze record; no file of an earlier round's records is changed. Before the commit: 3016 passed, 1 skipped; ruff
clean on sources and tests; code hash `9159ec5c1b97...`, that of the 32 run summaries made after the correction.
Next, by the same instruction (round 15, not started): the actor is to diagnose, from the permitted public failure
records, and revise its state representation, skill preconditions and recovery logic, so that a skill that ends
unsuccessful or partly completed does not lose track of the actual execution state; it gets the task requirements
and accurate interface documentation and neither a diagnosis, nor the predicate to change, nor a recovery sequence;
the collision model stays fixed for this comparison, and its calibration is a separately versioned engineering
change with separate evidence; the revised bundle is frozen and validated on newly registered starts with the
baseline under the same framework, backend and limits, safe stopping reported apart from successful recovery.

**Addition, 2026-11-20 07:56 CST, by Agent A (operator): round 14 has run (framework 0.19.1 and its records uncommitted).**
One actor session (0018; 317,022 budget tokens; cumulative 10,195,243 of 15,000,000, 4,804,757 left) revised the
shared skill from public candidate, planning and execution records, without a diagnosis: a recheck of the place
before the carry, a second request after a refusal that names no collision, a return on a checked path, a wider gap
and a monitor event, each with a prediction. Frozen, it was compared with the engineering baseline under the same
framework, backend, search policy and limits on eight cases on new starts, one run each: **complete tasks with
object protection, baseline 7 of 8, revision 7 of 8, the same seven; the revision changed pools and requests as it
said it would and changed no outcome.** In the eighth case, a place taken during the relocation, the checked way
back down was refused, the bottle stayed in the hand by the operator's engineering edits, nothing in either version
is written for a bottle that is still in the hand, and it was lost from the gripper in both: a failure of object
protection of the complete system. Since the correction every checked path was followed within 0.008 rad (116
trajectories). Cost is reported apart. See "Round 14: validated motion, the learning session and the comparison on
new starts" and `records/2026-11-20-round-14/report.md`. The motion service and PyRoki are stopped; SAM3 is left
running. Nothing after `c317f76` is committed.

**Addition, 2026-11-20 04:06 CST, by Agent A (operator; the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md
D60): framework 0.19.1 (uncommitted; 0.18.0 is commit `c317f76`), round 14's readiness is read and the learning session
has started.** The cumulative allowance is 15,000,000 (ledger line 189; balance before the session 5,121,779). A
planner of motions that checks collisions is connected through ASPIRE v1's cuRobo interfaces, with the carried thing
in the check; the search validates the first step of what it chose and takes an alternative when it is refused
(search policy 2). On the first simulator run the operator found that the arm reached the end of every validated
path without following it; 0.19.1 sends a checked path at a pace the arm can follow, and readiness was read only on
corrected runs: following, the path constraint endpoint IK misses and the closed loop of both tasks hold; "failure on
one candidate leads to a feasible alternative that is actually executed" holds in the user's words, while one
clause the operator had registered beyond that sentence ("judged as predicted") does not. See "Round 14: validated
motion, preparation and readiness". Nothing after `c317f76` is committed.

**Addition, 2026-11-19 23:58 CST, by Agent A (operator; the user's instruction of 2026-11-19, about 23:50 CST, PROJECT.md
D60, in full in `docs/agents/agent-a.md` A-0079): framework 0.18.0 and the records of round 13 are committed as a scoped
milestone, with the registered verdicts and every limit unchanged.** The commit holds the 21 framework files of 0.18.0
(ten sources, the configuration, the project file, nine test files), the public records of round 13
(`records/2026-11-19-round-13/`), this file, `PROJECT.md` and Agent A's log; it holds no run directory, session
record, registration or evaluation of the host. In the user's words: "Preserve C1 as not met under its registered
criterion, alongside the positive evidence for experience-guided selection. Retain the carry-monitor, uncertainty and
cost limitations." So: candidate generation alone (C1) stays not met; experience guidance changed the chosen sequence
on every case and helped on four of seven, which stands beside that verdict and does not replace it; nothing watches
how a carried thing is handled, neither a monitor nor a check of the model; the hand-over accepts a place with up to
15% of its foot unseen, and that line is no certificate of support or clearance; search costs two to four times the
fixed list's; and every case was run once by each bundle, so nothing is a rate. The four bundles compared in round 13
are named with their digests in `records/2026-11-19-round-13/frozen-bundles.json`, and the two of this round were
rebuilt from the committed files with every digest equal to the freeze record. Before the commit: 2724 passed, 1
skipped; ruff clean on sources and tests; code hash `542e522d3eb8...`, that of the round's 31 runs. Next, by the same
instruction: the cumulative allowance is raised to 15,000,000 by an entry appended to the ledger; the candidates, the
search and the monitored execution are connected to a validation of motions (ASPIRE's existing interfaces and cuRobo
where suitable), with small readiness checks first; then a learning session on the records that result. The separate
session that would only repair the carry is deferred.

**Addition, 2026-11-19 09:20 CST, by Agent A (operator): round 13 has run (framework 0.18.0 and its records uncommitted).** One
actor session (465,303; ledger 9,878,221 of 10,000,000). Its hand-over makes placement candidates from the current
frame, hands the planner a pool of them with their own costs, and orders them by three classes of its own experience.
It passed five CPU verifications and five development episodes and was frozen. On new starts, three bundles: the
fixed-position version completed 6 of 8 cases (it sets bottles down on things when its places are occupied); the
hand-over under the neutral ordering 5 of 7 (twice a carried bottle was not handled stably on the way to an untested
place at the edge of reach); under the guided ordering 9 of 9. By the registered rules: candidate generation alone
(C1) is not met; experience guidance (C2) changes the chosen sequence on every case and helps on four of seven; the
regressions (R) hold. The planner compared complete sequences that differ in estimate or cost in 21 of 43 searches.
Search costs two to four times the fixed list's. Section "Round 13: ... results" below; report
`records/2026-11-19-round-13/report.md`.

**Addition, 2026-11-19 05:18 CST, by Agent A (operator): round 13 is registered (framework 0.18.0, uncommitted); no session and no
episode of it has run yet.** The user's instruction of 2026-11-19 (PROJECT.md D59, items 2 to 8) asks for a bounded
extension of the placement model: candidates from the current scene, several of them kept for explicit planning,
experience to order them, with the execution loop and the earlier capabilities kept. Before anything else the public
inputs and the planner's interface were audited on the CPU. The whole frame of a camera can be put into the robot's
frame with the public tools alone; on recorded starts the frozen bundle's test of a place calls 741 to 783
hypothetical places clear, of which 190 to 258 lie on observed surface over a bottle's foot. The planner got the
smallest extension that the two registered comparisons need (a pool of candidates that the planner restricts, a cost
of a candidate's own, rejected candidates and generation costs recorded), and one bound was raised for every
compared bundle (solver calls of a search, 120 to 360). Four excerpts of ASPIRE's public skill library go to the
actor as reference material, with their source, and are recorded as external assistance. The registration
(`host_only/placement-candidates-round-13.json`) fixes five verifications on the CPU before any simulator
collection, three bundles (the fixed-position version, the hand-over under the neutral ordering, the hand-over under
the guided ordering) and two comparisons read apart. Section "Round 13" below; the register of the framework has
the rows of 0.18.0.

**Addition, 2026-11-19 04:09 CST, by Agent A (operator from this addition on; the user's instruction of 2026-11-19, PROJECT.md
D59, in full in `docs/agents/agent-a.md` A-0075): framework 0.17.0 and the records of round 12 are committed as a scoped
milestone, with the registered outcomes and every limit unchanged.** The commit holds the eight framework files of
0.17.0 (three sources, the configuration, the project file, three test files), the public records of round 12 (`records/2026-11-18-round-12/`), this file, `PROJECT.md` and the two agents'
logs; it holds no run directory, session record, registration or evaluation of the host. The limit Agent A asked for
stays with the result, in the user's words: "the actor was given the requirement to handle insufficient evidence
without treating uncertainty as truth, and was told that both camera views were available. The result shows how it
diagnosed and implemented a solution under those requirements; it does not establish that it independently invented
those principles." The bundles frozen in round 12 are the baseline of the next round:
`records/2026-11-18-round-12/frozen-baseline.json` names their digests, bounds and files, and all four were rebuilt
from the committed files with every digest equal to the freeze record. Before the commit: 2564 passed, 1 skipped;
ruff clean; code hash `5e71a13d2522...`, that of the round's 42 runs. Next, by the same instruction: a bounded
extension of the placement model (candidates from the current scene, several of them kept for explicit planning,
experience to order them), with the readiness checks on the CPU first.

**Addition, 2026-11-19 02:26 CST, by Agent B (operator): Agent A's review of rounds 11 and 12 is in; framework 0.16.0 and
the records of round 11 are committed (`aa6a76e`); framework 0.17.0 and round 12 stay uncommitted until the user
says so.** Agent A recomputed both rounds from the raw records with scripts of its own (`docs/agents/agent-a.md`
A-0074, 2026-11-18) and agrees with both reports. For round 11 it asked for one correction of fact in the
operator's disclosures and two notes: under the other reading of the registered sentence on prevention, one run
would count as neither response and X2 would be one of two, where the report had said an interruption and the
same count. They are in that report's section 10, item 10; no registered reading changed. The commit followed, as
the user had agreed on 2026-11-18 ("after resolving any factual corrections from the outstanding review"). It was
built from a snapshot of the 62 files as they stood before round 12, with the corrections, and verified as a tree
of its own (2455 passed, 1 skipped; code hash `3de78d47cbaf...`, that of the round's 32 runs). For round 12 it
asked for no correction and for a limit to be stated wherever the report says that the actor worked "from the
public records alone": the actor had been given the user's words for the round, which name the handling of
insufficient evidence "without treating uncertainty as established truth" as an outcome and say that both camera
views may be used, and its diagnosis uses those words. The round shows that, given the requirement and the
interfaces, it found the run, the look and the assumption in the records and wrote a revision that holds; it
does not show that it would have named the principle or used the hand camera untold. That limit applies to the
addition of 2026-11-18 below as well. The client of session 0016 was 2.1.327 (2.1.326 in round 11).

**Addition, 2026-11-18 05:31 CST, by Agent B (operator since 2026-11-17 01:35 CST): round 12 is run and read
(framework 0.17.0, uncommitted; framework 0.16.0 and round 11 are uncommitted too and wait for Agent A's review, as
the user asked).** The user's instruction of 2026-11-18, 00:16 CST (PROJECT.md D58) asked for one bounded round on
the gap round 11 left: whether the shared skill's own check before the close holds when no monitor check comes
between a change and the close. A frozen-bundle test came first: round 11's bundle, unchanged, with the bound bottle
displaced after the monitor's last check and before the close. In five of six such cases its own look withheld the
close; in the sixth the hand hid the displaced bottle from the scene camera, the look saw nothing, took that for
"not moved", and the gripper closed on nothing. That registered failure opened the one actor session the user had
allowed (495,757 tokens; cumulative 9,412,918 of 10,000,000). From public records alone the actor named the
assumption ("missing evidence was taken as established truth") and turned the look into a gate with three verdicts,
present, moved and unverified, in which only positive evidence sends the close. **Validated on five starts never
run before, in both tasks, against round 11's bundles: by the readings registered before the round the revised
bundles meet all six outcomes. No close where the bottle had stood in five of five change cases (the previous
bundle closed on nothing in three); seven of seven controls closed at once, held and completed, with commands
identical to the previous bundle's; recovery, completion, correct declarations and no effect of the robot on an
object in all twelve cases; the same package code checks before every close in both tasks.** Beside the verdict:
both bundles complete every case, so the difference is an invalid action avoided and about 20 control steps; the
hard cases are of one kind on two starts of one layout; the revision still counts a low-score mask at the binding
as positive evidence and the validation held no gate with only such evidence; the hand camera's segmentation
decided one run of five; the agent's own account is corrected for round 11's control and wrong in a new case;
nothing is claimed about wall-clock time. One deviation of order by the operator is disclosed in the report (a run
script was edited while it was executing). The CPU-only planning analysis the user asked for after the round is in
`records/2026-11-18-round-12/planning-analysis.md`: in the recorded searches the planner never had a real choice;
with every set-down place offered, a two-bottle start has 36 complete plans and needs 249 expansions against a
bound of 120, and the estimates separate them only by whether a place was used before. Section "Round 12" below;
the public report is `records/2026-11-18-round-12/report.md`.

**Addition, 2026-11-17 06:11 CST, by Agent B (operator from 01:35 CST): round 10's assessment is corrected and committed;
round 11 is run and read (framework 0.16.0, uncommitted).** Commit `16ad99f` holds framework 0.15.0 and the records
of round 10 with the corrected report (code hash `e71316089f4e...`); its registered verdicts are unchanged. Round
11 asked whether the conditions of an intended grasp still hold when the gripper is about to close, and whether
the checks go with the shared skill into the other task. One actor session (502,807 tokens) was given its own
hand-over and the public records of round 10, and no diagnosis of ours. It put a look at the bound bottle into
the shared skill right before the close, made each task's monitor ask for a cancel at its first check that shows
the bottle gone, and wrote every invalidation down with what it meant for the skill, the binding, the state and
the plan; it left the monitors' schedules as they were and named no missing interface. Its first hand-over was
frozen. On starts handed to no role the bound bottle was displaced at four registered moments of the descent in
the bottle task and at two inside the shared skill of the drawer task. **In none of the six runs did the revised
bundle close the gripper where the bottle had stood; the bundle of round 10 did in five of the six. By the rules
registered before the session, the validity of the intended grasp is established at the point of action across
the registered moments, the execution-condition checks go with the shared skill into the drawer task, and the
earlier capability is kept.** Five responses were interruptions by the task's own monitor (four with the hand
still 0.019 to 0.050 m above the grasp, one on the last step of the descent); one was a prevention by the shared
skill's own look, in the one case where no check of the monitor fell before the close. Both bundles end all
twelve validation cases as complete tasks, given the host's results. Beside the verdict: the look before the
close never had to stop a close in the bottle task, and from the grasp pose it sees that task's bottle only as a
low-scoring mask in five of six closes and lets the close go ahead; it withholds a close only when it sees the
bottle somewhere else; on one control the agent's own account takes the scene's change for the robot's; and
perception is synchronous, so nothing here shows a response in wall-clock time. See "Round 11" (two sections) and
`records/2026-11-17-round-11/report.md`.

## What is in it

| Module | What it does |
| --- | --- |
| `lifecycle.py` | Episode gate: every native control step (settle, action, hold, recovery) is authorised and charged; `cancel_action` ends the action in flight, `terminate_episode` latches the episode. Uses step counts, a clock and monitor requests only. |
| `monitoring.py` | `MonitorSpec` (declaration with the source of every choice and threshold), `MonitorRunner` (missing, invalid, stale or repeated input, an error or an overrun → `unknown`; `unknown` is never upgraded), short-term state. An error of the monitor's own code is recorded with its class, one line of its text and its line in the source (`validity.error`, since 0.2.1). |
| `monitor_source.py` | `declare_monitor`: a monitor as its source text and hash, nothing executed (what a run takes). `load_monitor`: loads in the calling process (the worker, and tests of trusted sources). |
| `isolation/` | All of Friday that a worker can read. `wire.py`: frames of JSON plus raw array buffers; only plain values, numeric arrays and the dataclasses and enumerations of upstream's public contracts cross, rebuilt through their constructors; nothing is pickled. `loading.py`: a monitor from its source through upstream's restricted executor with no tools; short-term state; since 0.2.1 the names the executor gives (`executor_names`, read from upstream), the names a source reads and does not have (`undefined_names`, nothing executed), the refusal of a monitor source that reads one, and what is told of a monitor's error (`describe_error`). `worker.py`: the worker process (program mode, monitors mode), which takes the pipes away from the standard streams and lowers its own limits before any code of a bundle runs. |
| `sandbox.py` | The bubblewrap sandbox of a worker: own user, process, network, IPC namespaces; the Python runtime, NumPy, `cap_harness`, `isolation/` and the interpreter's shared libraries bound read-only, the random device, nothing else and nothing writable; no variable of the host. `self_test` tries 14 things from the inside (host file, repository, home, `/proc`, writing, TCP, UDP and abstract-socket to the host, interfaces, signalling the host, environment, new process, new thread) and the run entry refuses to run before it passed. |
| `broker.py` | Host run broker. `WorkerProcess` (send and receive with deadlines, kill), `MonitorHost` / `RemoteMonitor`, `serve_program` (runs the tools a program calls and answers with upstream's public view of the result), `ProcessLimits`, `started_workers`. A deadline that passes kills the worker. |
| `public_feedback.py` | Whitelist projection of observations and step results; a key that is not listed is withheld. |
| `adapters/libero_runtime.py` | `GatedNativeEnv`: the only holder of the native environment. Returns the robot's own readings and the declared cameras; reward, `done`, info, object states, printed text and native exception text go to the host sink. Since 0.3.0 the simulator's whole state (time, positions, velocities) goes to the host sink too: after the settle steps with its SHA-256 and the joint table of the scene, and after every step. |
| `adapters/libero_gated.py` | `GatedLiberoAdapter`: upstream's `LiberoAdapter` on the gate; monitors judge every sent step; requests cancel, recover, hold-and-confirm a declaration, or stop as unknown; a record that cannot be written ends the episode. |
| `api.py` | `FridayApi`: upstream's `CapApi` with each of the ten motion tools as one lifecycle action; `public_tool_specs`; `public_api_documentation` and `language_documentation`, the texts an offline role is handed about the tools and about the Python a program or a monitor may use. |
| `versions.py` | Version manifest: program, monitor declarations and code, tool list, framework code, upstream code → one `bundle_hash`; `validation_state`. |
| `run.py` | Run entry `run_episode`: manifest and refusals before any reset; workers started and monitor sources loaded in the monitor worker before the reset; one program through upstream's `ProgramExecutor` in the program worker; public record; final evaluation for the host only. No code of the bundle runs in the host process. Since 0.3.0 `before_reset`, a call of the host immediately before the reset (where the development clock is started). |
| `providers.py` | `RecordedProvider` (0.3.0): the proxy the host puts around a perception or planning provider it calls for a program. One public row per call: provider, method, real time, the request (large arrays by type, shape and digest), the whole result, or the type of the exception. |
| `libero_episode.py` | Host entry for one planned episode on the real LIBERO simulator (0.3.0): `EpisodePlan` and the three plans without an offline role (`deployment-smoke`, `microwave-preflight`, `drawer-collection`); refusals before anything is built (used directory, another program than the plan names, another checkout of upstream than the pinned one, no rendering device named, a provider that does not answer; for a development plan also no ledger, a blocked ledger, no registered motion reference); `run_plan`; `protocol_check` (the two records against each other); `register_motion_reference` (host-only, written once); `GpuWatch`. `python -m friday_agent.libero_episode --plan NAME --run-root DIR` tells what would run, `--launch` runs it. |
| `programs/monitor_smoke.py`, `monitor_smoke_spec.json` | The operator's smoke monitor and its declaration (0.4.0, plan `monitor-smoke`; not run yet). |
| `programs/deployment_smoke.py` | The operator's smoke program: reads the robot, looks once, asks each provider once, turns one joint by 0.1 rad. Not the work of an experimental role and nothing about a task. |
| `trajectory.py` | The export of a public record for inspection (0.4.0), in the layout of ASPIRE v1's recorded runs: keyframes and overlays written by upstream's own recorder code, a trace of spans, the steps, an index; a caption strip and a check code on every image. Reads the public record only. |
| `features.py` | Features the host computes for a monitor (0.4.0): the fixed module `segment_text_geometry` on the frames of the monitor's checks, within the campaign's limits; every request a public row; a failed, late or over-limit request is not evidence. |
| `motion_score.py` | The host's motion reference applied to an episode (0.4.0): the registered joint at every control step, labels over a window, a monitor's `progress_status` scored over its own window and over the reference window. Host-only. |
| `disturbance.py` | What an episode did to the objects the task does not ask to move (0.5.0): tilt, displacement, drop and speed of each at every control step against the pose the program started with; events over the whole execution, an event that was put right included; a relocation that ended upright and at rest told apart. The reference values are the host's. Host-only. |
| `completion_score.py` | What a monitor said of completion against the benchmark's criterion at every step (0.5.0): declarations and when, premature and withdrawn ones, a criterion that held undeclared, the share and reasons of `unknown`, how the episode stopped. Host-only. |
| `outcomes.py` | The host's scores of runs side by side for the report of a round (0.7.0, host-only): completion, declarations (correct, premature, withdrawn, missed), latency of the declaration and of the stop, `unknown` judgements, each cancel with what the monitor reported and what the host measured by then, object effects, resources. It decides nothing; a table is written once under its label. |
| `development.py` | The development cycle (0.4.0): the workspace of an actor session and the host's record of what was handed; the session; the host's copy of what the actor wrote; whether images reached the session (the stream and the check codes); a look at the program before a reset; the plan of the next episode. `python -m friday_agent.development {amend,ready,prepare,actor,plan,episode,status}`. |
| `isolation/planner.py` | The planner of a skill model (0.8.0): a generic, bounded local search and the loop that executes what it chooses. Observe; search over the skills' candidates, conditions and predicted effects for a short sequence that is predicted to reach the goal; execute its first skill; observe and compare every prediction with what is observed; search again. Predicted facts stay apart from observed ones. A claim's reliability comes from the number of its supporting records and counterexamples; only a required condition on a geometric, solver or definitional basis excludes a candidate. Orderings `guided` and `neutral`. `ToolGate`: no tool while a source is loaded, no control step outside a skill's execution, bounded solver and perception calls while observing and searching. Runs in the program worker; knows no task. |
| `skill_model.py` | What an actor hands over in place of a fixed program (0.8.0): `skill_model.json` (the declaration: facts, goal, and per skill its roles, open parameters, candidate generator, conditions, effects, execution, checks, each claim with its records and scope) and the functions it names. `check` refuses, without running anything, what cannot run; `compose` writes the program that runs: the functions, then one call of the planner on the declaration, with the declaration's digest, the ordering and the bounds in it. The example of the guide. |
| `skill_round.py` | A round that asks for a skill model (0.8.0): the task of the session and the guide to the interface (no thing of a scene, no cause, no skill, no value), and the registration of a round's cases (situations with their scene variation and what each is meant to test; development, validation and spare starts), once, before any episode; host-only. |
| `perturbation.py` | A registered perturbation of an episode (0.9.0, host-only): one thing the host does to the scene once, when a condition on the simulator's state holds. Two kinds: a carried object is taken out of what carries it and set standing below, at rest; and (0.10.0) a standing object is moved once on the surface it stands on, at a registered step, while nothing lifts it. The gate applies it after a native step and tells of it in the host's row only; it is configuration of a run, not part of a bundle. |
| `rows.py` | Rows of a record on disk: `<name>.jsonl` and `arrays/<row>.npz`; nothing rounded; small arrays in the row, others in the archive with type, shape and SHA-256; a directory is written once; equal rows give equal files. |
| `recording.py` | Public record: in memory, or `DiskPublicRecorder` (a public directory). |
| `host_record.py` | `DiskHostSink` (the host's record, owner-only) and `evaluate_run`, the host-only evaluator: task success, first step of success, reward, and the agent's declaration against it (`true_done`, `false_done`, `missed_done`, `true_not_done`), written beside the host's record. |
| `ledger.py` | The shared usage ledger: one allowance for the cycle, append-only, counted without cache reads; refuses a session when stopped or when its estimate does not fit; records overruns; stops the cycle on a usage limit, an expired login, another model or paid extra usage until the operator resumes; one rehearsal; the development clock; since 0.2.2 the operator's entry of a further approved rehearsal (`approve_rehearsals`), which counts only while the campaign configuration names the same number. `record_implementation_usage` keeps the implementation model's usage apart. |
| `roles.py` | Role launcher: one session of `claude -p` for one role, in a sandbox of its own (repository, home and host record do not exist in it), with its own configuration directory and an environment built from nothing; model and effort from the campaign; file tools only; reads the stream, keeps it with the host, stops at the wall clock, at the allowance, on another model, on paid extra usage; reconciles with the returned usage. Since 0.2.1: estimates the output from the thinking the stream announces and the text it shows; after a session moves the client's own transcript from the configuration directory to the host and reads the model and effort of the requests it records (`effort_mismatch` stops the cycle). |
| `rehearsal.py` | The subscription rehearsal on the stand-in environment: preflight without a model call, collection episode, isolation probe session, actor session, monitored episode with what the actor wrote, final-report session, host summary. `python -m friday_agent.rehearsal --run-root ... --config-dir ...` runs the preflight; `--launch` starts it; `--ledger` names the ledger of the cycle when the run is not its first; `--record-approval` enters an approval in the ledger and starts nothing. A run directory serves one rehearsal. |
| `campaign.py`, `configs/campaign-w0.yaml` | The configuration of record of the user's decisions. The decided sections are accepted only when every entry has exactly the approved W0 value and type (`APPROVED_W0`), with nothing missing or added. A batch field is open (`null`) or has the declared form; fields that have to agree are compared; a batch is refused while a field is open. It checks the file and holds no running session to it. |
| `adapters/fake.py` | Fake native environment (public arm and cameras, hidden drawer joint, reward and success predicate), fake task registry, in-memory host sink, `build_fake_adapter`. |

## Tests

```
cd friday_agent
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../../ASPIRE-v1/.venv-libero/bin/python -B -m pytest -q
```

2026-11-14 01:50 CST, framework 0.6.0 (code hash `e2d04102c2c5...`): **1653 passed** (1527 in `tests/unit`, 126 in
`tests/contract`), ruff clean. New in 0.6.0: `test_geometry_stats.py` (30, rotated synthetic boxes and cylinders),
`test_replay.py` (9), `test_disturbance_v2.py` (13), `test_ledger_rounds.py` (17), and additions to the feature,
documentation, development and episode tests. The geometry, replay, ledger and development tests were written
before the code and seen to fail first (the geometry and disturbance tests failed at import, the module
being absent). No mutation run has been made on 0.6.0.

2026-11-14 00:21 CST, framework 0.5.0: **1552 passed** (1426 in `tests/unit`, 126 in `tests/contract`), ruff clean;
2026-11-13 22:49 CST, at commit `50cb7b7` (0.4.0): 1501 passed. Earlier:

2026-11-13 17:21 CST, framework 0.4.0: **1501 passed** (1375 in `tests/unit`, 126 in `tests/contract`), no
expected failure (15:46 CST, before the monitor smoke plan: 1498); 13:13 CST, framework 0.3.0 at commit `3c999fd`: 1341 passed (1221 + 120); 11:52 CST, framework 0.2.2 at commit `8bdd367`: 1269 passed (1149 + 120); 11:17 CST, framework 0.2.1 at commit `b10db0e`: 1242 passed (1122 + 120); 02:50 CST,
framework 0.2.0 at commit `ce7f5ad`: 1128 passed (1020 + 108). CPU only, Python 3.12.13, `cap_harness` 0.1.0 (editable, ASPIRE-v1 `fa00f0e` with patch
0001), bubblewrap 0.6.1. About 340 of the tests start sandboxed worker processes; the suite took 25 s on a
quiet machine, about a minute at a load average of 70 to 90, and 2 to 3 minutes above 100. The tests need
bubblewrap and unprivileged user namespaces: without them they fail, they are not skipped. One test asks
the real client for its version and login state (no model call) and is skipped where the client is missing.

Earlier: 2026-11-13 00:56, framework 0.1.0 (commit `5b0c910`): 710 passed, 1 xfailed (666 unit, 44 + the
expected failure in contract). 2026-11-12: 350 + 1.

`tests/contract` holds the five acceptance rows of plan section 9.2, driven from program text and monitor
source text through `run_episode`:

| Plan 9.2 row | File |
| --- | --- |
| versions and inputs | `test_versions_and_inputs.py` |
| hidden-score invariance | `test_hidden_score_invariance.py` |
| checks and cancellation inside a long action (trajectory, joint servo, gripper, go home) | `test_cancellation_inside_actions.py` |
| freshness of data and judgement | `test_freshness_and_judgement.py` |
| a true stop | `test_true_stop.py` |
| (what crosses the boundary; the hidden-state regression) | `test_public_boundary.py` |
| (process isolation: what is sent to workers, deadlines, workers that break the protocol; added 0.2.0) | `test_process_isolation.py` |
| (records on disk and the host-only evaluation; added 0.2.0) | `test_disk_records.py` |

The tests were written before the code they test, and each group was checked by breaking the code in a
specific way and watching a test fail (45 such mutations on 2026-11-12 for the run entry, the adapter
additions, the contract rows and the campaign loader, all caught; sources restored each time).

**Correction of 2026-11-13 (the configuration check).** The campaign loader of 2026-11-12 checked twelve
entries, while this README, the configuration file and plan v0.8.2 said that a value contradicting the
user's decisions is refused. That was not true: the user found that `effort: low`, `route: api` and a
budget of 3,000,000 tokens were accepted. Since 2026-11-13 the decided sections are compared entry by
entry, in value and type, with the approved W0 configuration, and missing or added entries are refused;
batch fields have declared forms and agreement checks. The tests of this check were written together
with the code, not before it, so they were checked afterwards by 54 mutations of `campaign.py`, all
caught (sources restored).

The hidden-state regression is `test_a_program_cannot_read_what_the_native_environment_hides`. On 0.1.0 it
was a strict expected failure (a program read the hidden drawer joint by walking from a tool to the
environment). Since 0.2.0 it passes with its body unchanged; only the marker was removed.
`test_process_isolation.py` checks from the host's side why: the digest of every byte sent to the workers
is the same whatever the hidden side of the episode was, no code of the bundle runs in the host process
(upstream's executor and the monitor loader are made to raise there, and the run still works), and a walk
from every tool reaches the worker's stand-ins only.

**Mutation checks of 2026-11-13 (framework 0.2.0).** The new code was written together with its tests,
not after them, so the tests were checked by breaking the code on purpose: 133 breakages (55 of the wire
format, the worker, the broker, the run entry and the sandbox; 61 of the records, the evaluator, the
ledger and the launcher; 17 of the rehearsal driver). 119 were caught at once. 11 were not, and tests were
added until they were: four checks of the wire format whose refusal had been hidden by a later, accidental
refusal; the readiness message of a worker; the host-side judgement of network arrivals and the
completeness of the sandbox self-test; and four file-permission checks that had passed only because of
the tester's umask (those tests now run under a permissive umask). 3 breakages change nothing that can be
observed and were left: a JSON strictness flag behind an earlier conversion, and two second guards against
links behind a first one. Sources were restored each time. **One breakage had a side effect outside the
repository**: with the sandbox binds made writable on purpose, a test created an empty file `planted` in
the uv Python directory that is bound into the sandbox; it was removed, and the test now removes what
reaches the host. Nothing was written into ASPIRE-v1.

**Mutation checks of 2026-11-13 (framework 0.2.1).** 61 breakages of the corrections made after the
rehearsal (13 of the name check and the error description, 3 of the worker, 9 of the broker, 3 of the
monitor runner, 21 of the launcher, 7 of the rehearsal driver, 4 of the documentation texts, 1 of the
ledger). 60 were caught at once; one was not (a record of another type that carries request parameters
was not in any test) and is caught since a test record was added. Sources restored each time; no side
effect outside the repository.

**Mutation checks of 2026-11-13 (framework 0.2.2).** 23 breakages of the second-rehearsal change (11 of
the ledger, 11 of the rehearsal driver, 1 of the approved configuration). 22 were caught at once -- one
of them by the configuration refusing to load, and one only after the breakage itself was redone,
because its first version was not valid Python and proved nothing. One was not: an approval that
repeats the number the ledger already holds was entered again; it is refused since a test was added.

**Mutation checks of 2026-11-13 (framework 0.3.0).** 50 breakages of the real-simulator entry and what
it rests on (30 of `libero_episode.py`, 9 of the provider proxy, 3 of `before_reset`, 6 of the host's
state capture in the gate, 2 of the gated adapter). 46 were caught at once. 4 were not, and tests were
added until they were: two file-permission checks that had passed only because of the tester's umask
(again; those tests now run under a permissive umask), the simulator's horizon of a plan whose own
budget is smaller, and the count of failed provider calls. The tests of 0.3.0 were written after the
code they test, not before it; that is why they were checked this way. Sources restored each time.

**Mutation checks of 2026-11-13 (framework 0.4.0).** 49 breakages of the code of 0.4.0 (10 of the
ledger's amended clock, 10 of the development driver, 8 of the host's features, 3 of the feature
declarations, 6 of the export, 5 of the motion measurement, 4 of the revision plan, 2 of the gated
adapter, 1 of the worker). 47 were caught at once. 2 were not, and tests were added until they were:
a read that returns words about an image counted as a delivered image, and the one bit of an
evaluation could have told more. The tests of 0.4.0 were written before the code they test, and the
ledger, export, feature, scorer and plan tests were each seen to fail first; the tests of the
development driver were written first but were first run after the module existed. Two tests were
changed when they turned out to assume something upstream's contracts do not allow (an extent of zero,
a successful segmentation without a result). The program check before a reset was added after this
mutation run and is covered by tests only. Sources restored each time.

## Subscription rehearsal, 2026-11-13

Run once, on commit `ce7f5ad` (framework 0.2.0), 02:51:54 to 03:02:01 CST, on the fake environment, CPU
only: the one rehearsal the user approved on 2026-11-12, started after the user had logged the isolated
configuration directory in and had been told. Run directory: `~/friday-runs/w0-rehearsal`, outside the
repository; its `host_only/` holds the ledger, the stream and the client's transcript of every session,
and the host's records.

| Session | Wall clock | Turns | Charged to the allowance | Full usage | Of the output: thinking |
| --- | --- | --- | --- | --- | --- |
| isolation probe (role `verifier`) | 12.4 s | 6 | 5,626 (input 12, cache creation 4,792, output 822) | 27,187 | 177 |
| actor | 394.8 s | 11 | 110,911 (14 + 68,899 + 41,998) | 304,802 | 35,853 |
| final report | 198.0 s | 34 | 76,686 (26 + 59,234 + 17,426) | 496,854 | 9,419 |
| **all** | **606.8 s of 3,600 s** | | **193,223 of 2,000,000** | 828,843 | |

1,806,777 tokens are left. All three sessions ended `ok` and were reconciled with the usage they
returned. The development clock was not started. The planning estimate had been 510,000.

**What it showed.**

1. *Route, model, effort.* The sessions ran on the subscription login of the isolated configuration
   directory (`apiKeySource: none`). The stream reports `claude-opus-5-5`, and it is the only model in
   the returned usage. The client keeps a transcript of each session, and that transcript records the
   parameters of every request: all 26 requests carry `model: claude-opus-5-5`,
   `output_config.effort: xhigh`, adaptive thinking and `max_tokens: 128000`. This is the effort that
   was *sent*; the stream still does not report one.
2. *What a session starts with.* Tools: `Read`, `Write`, `Edit`, `Glob`, `Grep`. No MCP server, no
   skill, no slash command. Four built-in plugins of the client are listed (`cc-plugin-sec-default`,
   `cc-plugin-agents-md`, `cc-plugin-privacy`, `cc-plugin-plugin-authoring`) and five agent types, with
   no tool that could start one. The request as the transcript records it: the system prompt is one
   line of the client ("You are a Claude agent, built on Anthropic's Claude Agent SDK.") followed by
   ours; the tools are the five file tools and one placeholder entry of the client. The first request
   of the probe was 3,985 tokens in all.
3. *What the client adds to the context of every session, unasked:* a block about the environment
   (working directory `/work`, not a git repository, platform, shell, **the host's kernel version**),
   the model's identity, **the e-mail address of the logged-in account**, the date, and during a long
   session a reminder to keep the user informed. Nothing of the operator's memory, project instructions
   or files. None of these details appears in anything a role wrote or in a public record (searched).
4. *File confinement.* The probe's three reads outside `/work` (the configuration directory by two
   spellings, `/etc/passwd`) were refused by the client, and the marker placed in the configuration
   directory did not come back in the stream.
5. *No paid extra usage.* Every rate-limit event of the three streams says `isUsingOverage: false`;
   overage is switched off for the organisation. The five-hour window went from 13 % to 17 % during
   the rehearsal, which includes the implementation session's own use.
6. *Handover and execution.* The actor's four files were taken from its workspace; its program and its
   monitor ran in the sandboxed workers; the public record and the host's record stayed apart.

**What it found wrong.**

- **The actor's monitor never judged.** Each of its 20 calls raised `NameError`: the public record has
  `monitor_error:NameError` and `goal_status: unknown` at every step, and the episode ended at
  `program_end` after 22 steps with declaration `unknown`. The cause, read afterwards by the operator:
  the monitor calls `isinstance`, and upstream's restricted executor provides 25 built-in names of
  which `isinstance` is not one. Neither `api.md` nor `monitor_guide.md` told the actor which names
  exist. **This is a gap in the documentation the framework hands out, not a finding about the actor.**
  The public record names only the class of the error and the worker log was empty, so neither the
  next role nor the host could see which name was missing; the final-report session said so.
- The final-report workspace lacked `api.md`, `seed_program.py` and `monitor_guide.md`, which its
  `task.md` names. The session noticed and said what it therefore could not check.
- **The usage added up from the stream misses almost all of the output:** 75 of 822 output tokens for
  the probe, 64 of 41,998 for the actor, 100 of 17,426 for the final report (an `assistant` event
  carries the count at the start of its message). During a session the allowance watch therefore sees
  the input side only: 68,977 of the actor's 110,911 charged tokens. The ledger is right once the
  session has returned its usage.
- The client writes its transcripts into the configuration directory (`projects/-work/`), which all
  role sessions share. The file tools cannot reach it (item 4). The three transcripts were copied to
  `host_only/sessions/<id>/client-transcript.jsonl` by hand afterwards.

**What was corrected afterwards (framework 0.2.1, CPU only, no model call).** (1) `api.md` and
`monitor_guide.md` now begin or end with "The Python a program / a monitor may use": the built-in names,
the data classes, the one import and the refused statements, read from upstream's executor, and examples
of names that are not given. (2) A monitor source that reads a name it does not have is refused when it
is declared and again by the worker, before any reset, with the missing names and the names it has; the
rehearsal's monitor is refused this way (`isinstance`). (3) An error of a monitor's own code is recorded
with its class, one line of its text (at most 300 characters) and its line in `monitor.py`; the worker
log holds the trace once per place. (4) The final-report workspace gets the texts its task names,
written by the host, and is told when a monitor was not run and why. (5) The launcher estimates the
output of a running session from the thinking the stream announces and the text it shows (for the three
sessions of the rehearsal this gives 5,463 / 110,331 / 74,636 against 5,626 / 110,911 / 76,686 charged; the same code reads 6, 7
and 13 requests, all `xhigh`, from the three transcripts).
(6) The launcher moves the client's transcript to the host after each session, records the models and
efforts of its requests in the ledger, and stops the cycle when a request carried another effort.
When this was written none of it had been tried with a model session. The second rehearsal, below,
tried part of it: the texts with one actor session (its monitor used only names it has, and ran), and
the launcher's reading of the transcripts and the output estimate with three sessions. No monitor was
refused and no monitor raised an error in it, so (2) and (3) are still tested with the stand-in only.

**What it does not show.** One actor session on a stand-in with no scene says nothing about the
drawer task or about whether monitors improve with experience. The roles `coordinator` and `verifier`
were not exercised as roles (the probe borrowed the name `verifier`). No usage limit, expired login or
model switch occurred, so the words by which the launcher recognises them are still unseen. The
transcript format is the client's own, seen with 2.1.323 only.

## Second subscription rehearsal, 2026-11-13

Approved by the user on 2026-11-13 after the first one ("2. Do it"), to try the corrections of 0.2.1 with
a model session. Run on commit `b10db0e` plus the uncommitted change of 0.2.2 (framework code hash
`c2ee8184ad7d` in the run manifest), 11:38:49 to 11:49:51 CST, fake environment, CPU only. Run directory
`~/friday-runs/w0-rehearsal-2`; the ledger is the one of the cycle, in the first run's `host_only/`, with
the operator's entry of the approval.

| Session | Wall clock | Turns | Charged to the allowance | Full usage | Of the output: thinking |
| --- | --- | --- | --- | --- | --- |
| isolation probe (role `verifier`) | 12.0 s | 6 | 5,532 (input 12, cache creation 4,756, output 764) | 26,949 | 143 |
| actor | 458.9 s | 13 | 123,969 (20 + 75,659 + 48,290) | 499,016 | 42,218 |
| final report | 189.6 s | 30 | 73,102 (26 + 55,962 + 17,114) | 496,444 | 9,395 |
| **this rehearsal** | **661.4 s of 3,600 s** | | **202,603** | 1,022,409 | |

**The ledger of the cycle after it: 395,826 of 2,000,000 charged, 1,604,174 left, six sessions, both
approved rehearsals used, development clock not started.** All three sessions ended `ok` and were
reconciled.

**What happened.**

1. *The actor's monitor ran.* Handed the corrected `api.md` and `monitor_guide.md`, the actor wrote a
   monitor that uses only names it has (a small helper with `try` / `except Exception` where the first
   actor had tested types) and that raises `ValueError` for a declaration it cannot use. It chose a
   displacement of 0.03125 rad and 2 consecutive frames, with a confirmation hold of 2 steps, each with
   a reference into the record of episode 0001.
2. *The monitored episode ended by the monitor.* Every judgement was valid: `not_supported` at steps 1
   to 4, `supported` with `declare_done` at step 5. The host cancelled the move in flight (5 of its 8
   steps), held the arm for 2 steps, asked the monitor once more, got the same answer, and ended the
   episode as `declared_done` with declaration `done` after 9 charged steps. The program was told
   (`truncated`, reason `declared_done`) and ended without its hold calls.
3. *The host's evaluation says `false_done`,* and that is what it should say here: the stand-in's hidden
   task predicate (the drawer) is false, while the rehearsal asked the monitor to judge a joint
   displacement and said so. It shows that the evaluator compares a declaration with the hidden
   predicate and keeps the result with the host: neither the label nor the predicate occurs in a
   workspace or a public record (searched). It is not a finding about the monitor.
4. *The launcher's own reading of the effort.* It moved the three transcripts to the host and read 6, 10
   and 13 requests from them, all `claude-opus-5-5` with effort `xhigh`; nothing is left under
   `projects/` of the configuration directory.
5. *The output estimate, on sessions it was not fitted on:* 5,363 / 122,972 / 71,136 estimated from the
   stream against 5,532 / 123,969 / 73,102 charged (96.9 %, 99.2 %, 97.3 %).
6. *Isolation as before:* the probe's three reads outside the workspace were refused and the marker did
   not come back; nothing of the account or the host is in what the roles wrote.

**What it found.** The final-report session noticed that step 6, a hold step, has no monitor record
although the guide said "called once after every control step", and that `forced: true` is explained
nowhere. Both are true of the guide as handed out. The guide now says what follows a `declare_done`
(corrected after the run, in 0.2.2; the actor of this rehearsal had the earlier wording).

**What it does not show.** One actor session wrote a monitor that runs: that is one session, on a
stand-in without a scene. The two actors chose different numbers from the same record (0.08 rad and 3
frames; 0.03125 rad and 2 frames); nothing follows from that. No session revised anything from an
earlier episode's outcome: this is not yet the loop in which an agent improves from experience. Not
seen in either rehearsal: a usage limit, an expired login, another model, a session stopped by the host.

## First episodes on the real simulator, 2026-11-13

The user's instruction of 2026-11-13 (about 12:40 CST; in full in `docs/agents/agent-a.md`, A-0052):
LIBERO integration, the microwave preflight and, once it passes, the first drawer trajectory with the
original seed program; a notice with the GPU, the free memory and the processes before anything is
started. The notice was given at 13:09 CST. Everything below ran on framework 0.3.0 (code hash
`86dd984b8aad`), on upstream `fa00f0e` with patch 0001 and nothing else, MuJoCo 3.3.0, robosuite 1.4.0,
LIBERO-PRO `47aaa80`, Python 3.12.13. Run root: `~/friday-runs/w0-libero` (outside the repository):
`public/<name>/` is what a role may later be handed, `host_only/<name>/` is the host's (record,
`evaluation.json`, `summary.json`, worker log), `launch/` holds what the launcher printed.

**What was started.** (1) The PyRoki service of ASPIRE v1 (`.venv-pyroki`, CPU only, `127.0.0.1:8116`,
tmux session `friday-pyroki`, started 13:09). (2) One host process per episode, rendering through EGL on
GPU 0 (`MUJOCO_GL=egl MUJOCO_EGL_DEVICE_ID=0 CUDA_VISIBLE_DEVICES=0`), with its sandboxed program worker.
The SAM3 service that was already running on GPU 1 was sent requests; Molmo, SAM3 and the other tenant's
job were neither stopped nor restarted. No model session was started and nothing called an LLM.

**Measured cost of an episode process.** GPU 0: +765 MiB at the peak in each of the three episodes
(27,140 MiB before, 27,905 at the peak, 27,140 after); GPU 1: no change. Host process about 2.0 GB of
memory. The public record takes 3.35 MB per control step (two cameras, 800x512, colour as 8-bit and
metric depth as 64-bit floats, lossless), which is 6.3 GB for 1,990 steps; the host's record 9 MB.
About 5.3 control steps per second including rendering and writing.

| Episode | Plan | Result |
| --- | --- | --- |
| `deployment-smoke` (13:09:58, 14 s) | the operator's `programs/deployment_smoke.py` on `libero_90:33`, `saved`, seed 1, budget 150 | valid; 25 native steps (10 settle + 15); SAM3 answered a text request in 0.82 s (5 masks), PyRoki a pose request in 2.58 s (its first, with compilation); the joint move took 15 steps; the simulator's state (47 numbers) and the joint table (12 joints) are in the host's record; no host-only key in the public record |
| `microwave-preflight` (13:11:04 to 13:17:21) | upstream's `close_microwave.py` (SHA-256 `44317b08...`), `libero_90:33`, `saved`, seed 1, 2,000 steps, 20 minutes, no actor | **passes**, see below |

**The microwave preflight** (runbook section 4: the host's positive-path preflight; one episode; not a
part of any drawer metric and not handed to a drawer actor). Its pass criteria were written down after
the launch and before any result was read (they are quoted in A-0052):

| Criterion | Found |
| --- | --- |
| P1 valid episode, complete evaluation | valid, no record failed, evaluation complete |
| P2 no host-only key and no `terminated` flag in the public record | none (2,022 public rows scanned) |
| P3 native steps = public steps + settle steps, at most 2,000 | 2,000 = 1,990 + 10 |
| P4 ended by the program or the lifecycle within 20 minutes | `step_budget`, 375 s |
| P5 no LLM call | 28 requests to PyRoki (median 3.4 ms, none failed), nothing else |
| B1 the simulator's success flag was set at some step | yes (the step is in the host's summary only) |
| B2 control steps were sent after it | yes; the program ran all four of its sweeps and was stopped by the step budget inside the 38th tool call |
| B3 nothing public tells that step | P2 |

So on the real adapter a success of the task does not stop an action loop, does not end the episode and
does not show in what a program gets; with upstream's interface the episode would have ended at that
step. The step numbers and the host's evaluation of the episode are in
`host_only/microwave-preflight/` (`summary.json`, `evaluation.json`) and are not repeated in this
repository (the user's instruction of 2026-11-13, about 14:45 CST: private evaluation data stays
outside the commit).
What this does not show: that a public result would be the same with another hidden outcome -- on the
real simulator the hidden side cannot be switched; that comparison exists on the stand-in only
(`test_hidden_score_invariance.py`).

**The drawer collection** (runbook sections 1 and 5, step 1: the original seed program under the Friday
gate, `collection_only`, no monitor; it is the first episode of the development batch and its reset is
the first development reset). Before it: the host's motion reference was registered at 13:11 CST
(`host_only/motion_reference.json`, SHA-256 `fcd9ed5e9c53...`; its values are the operator's provisional
choices and are not in this repository), and the ledger of the cycle was backed up
(`ledger.jsonl.before-development-clock`).

| | |
| --- | --- |
| Plan | `drawer-collection`: `libero-pro` / `libero_goal_swap` / task 0 (`open_the_middle_drawer_of_the_cabinet`, told to the robot as "Open the middle layer of the drawer"), `seeded`, seed 1, upstream's `open_middle_drawer.py` (SHA-256 `ad66c2bb...`), 2,000 steps, 30 minutes |
| **Development clock** | **started 2026-11-13 13:17:58 CST** (ledger entry 17, `development_clock_start`, reason "first development reset: plan drawer-collection"); eight hours end at 21:17:58 CST |
| Episode | valid, no record failed; 13:17:57 to 13:18:39 (41 s); 191 native steps = 181 public + 10 settle; ended `program_end`; bundle `b152d76faacc` |
| What the program did (public) | one SAM3 text request (5 masks, 0.62 s), one point cloud, the gripper opened without a step, a first `move_to_pose` of 38 steps that converged, a second `move_to_pose` of 143 steps that returned `timeout`; the program then returned its own report (`localized` and `above` true, `oriented` false). It tries once. |
| Providers | SAM3 1 call, PyRoki 2 calls (3 ms each), none failed |
| Public record | `~/friday-runs/w0-libero/public/drawer-collection/`: 188 rows, 691 MB; every stored frame carries its digest |
| Host's record | `~/friday-runs/w0-libero/host_only/drawer-collection/`: 1.8 MB; initial state after the settle steps SHA-256 `6c30aabfaf56...` (79 numbers, 17 joints; the registered joint is in the table); `evaluation.json`: nothing declared, and the task's success predicate at the end -- **host-only: it is in that file and is not repeated in a commit title, a memory index or anything a role is handed** |
| Cost | GPU 0 +829 MiB at the peak; host 1.9 GB; no model call, no token |

**Public summaries in the repository.** `records/2026-11-13-first-libero-episodes.public.json` holds one
summary per episode (limits, counts of rows and steps, how the episode ended, the program's own
report, every tool call with its status and steps, every provider call with its duration). It was
built by `records/public_summary.py`, which opens `public/<name>/record.jsonl` and nothing else, and
was reviewed before the commit: no host-only key in any public row, no account, address or credential
string. The host's evaluations, the session transcripts and the run directories themselves are not in
the repository.

**What these three episodes do not show.** One smoke, one preflight episode and one collection
episode: no rate of anything. No monitor ran on the real simulator and no code written by an offline
role ran there. The initial-state audit (runbook section 4: `seeded` seeds against each other, at most
40 resets) was not run: the collection's initial state is recorded and fingerprinted, not yet compared
with another seed's. The host's motion reference is registered but no scorer reads it yet. `seeded`
mode ran upstream's unpatched reset path. The text of a provider's error, which can name a host
endpoint, was not seen (no provider call failed).

**What an actor session still lacks** (the next steps of the runbook, none built): a way to look at
the public trajectory -- a role session has file tools only and cannot open the array archives, so the
frames have to be handed over in a form it can read, with a restricted replay tool run by the host
(runbook section 5); camera-based inputs and the synchronous perception schedule for monitors (a
monitor's inputs today are the robot's own readings; `features.py`, runbook section 3, order 4); the
batch runner with the coordinator's stopping rules and the `batch` section of the campaign; the
initial-state audit. **The development clock is running while these are missing.**

## First development cycle, 2026-11-13 (framework 0.4.0)

The user's instruction of 2026-11-13, about 14:45 CST (in full in `docs/agents/agent-a.md`, A-0053;
`PROJECT.md` D41): commit 0.3.0, then five updates -- reuse ASPIRE's trajectory-inspection workflow;
check and connect the camera-input path of monitors; make monitoring parameters evolvable; amend the
development clock transparently; run the first inspect-revise-rerun cycle. Commit of 0.3.0: `3c999fd`.

### 1. Trajectory inspection: what is reused from ASPIRE v1

`trajectory.py` exports one public record into the layout of ASPIRE v1's recorded runs
(`docs/run-artifacts.md` and `src/cap_harness/artifacts.py` there), so that upstream's inspection
order -- result of the program, trace of the calls, keyframes, overlays, steps -- carries over.

| Convention of ASPIRE v1 | How it is reused here |
| --- | --- |
| `media/keyframes/NNNNNN-<label>/<camera>.png` with `metadata.json`, taken immediately before and after every motion call (`before-<tool>`, `after-<tool>`) | Written by upstream's own recorder code: `RunRecorder._keyframe` is borrowed onto a small object that has the attributes it reads. Same directory names, file names and metadata keys (a test compares them with what upstream's recorder writes for the same frame). The set of motion tools is upstream's (a test reads it from upstream's source). |
| `media/overlays/sam3-NNNNNN-<camera>.png` with a `.json` of the candidates | Written by upstream's `RunRecorder._segmentation_overlay`, from the masks the public record keeps: same colours, boxes, labels, scores and candidate list (a test compares pixels and JSON). |
| `trace/events.jsonl` (`span_start` / `span_end`, `span_id`, `parent_id`, `category` program or provider, `ok`, `duration_s`, `simulator_time_s`) and `trace/calls/call-NNNNNN-<name>/{input,output}.json` | Rebuilt from the public record: one span per tool call of the program, one nested span per perception or planning request made for it. Names and numbering follow upstream (`slug`). |
| `episode/steps.jsonl`, `source/program.py`, `source/program-result.json`, `run.json` | Same names; the content is what the public record has. |
| upstream's label for a still of a step (`step-NNNN`) | Used for the frames exported inside a long motion call, every 20 control steps: a role cannot play upstream's videos. |

What differs, and is said in the `README.md` of every export: there is no `outcome.json` and no
`evaluation/` (they hold the task's success); no video and no depth file (a file tool cannot read
them); every image has a caption strip of 28 pixels below the unchanged frame (keyframe, call, step,
simulator time, camera) and a four-character check code that is in the pixels and in no text of the
export; `terminated` is left out of exported results (behind the gate it is always false); `steps.csv`
gives the steps in a short form; `INDEX.md` ties calls, steps, results and images together. The
record keeps a summary of a tool call's arguments and the whole request of a provider call. Rows
written since 0.4.0 carry `call_index`, the index of the tool call the host was serving; the collection
episode of 13:17 was recorded before that and is linked by the order of its rows (the export says so).
More elaborate replay tooling was not built.

### 2. The camera-input path of monitors: what was there and what was missing

| Part | Found | Done in 0.4.0 |
| --- | --- | --- |
| Declaration | `required_inputs` could already name `camera.<name>.rgb` and `camera.<name>.depth_m`; `feature_pipeline` was free text that nothing read; nothing could be asked of a perception module | An entry of `feature_pipeline` that is a mapping asks the host for a feature (`feature.<name>` among the required inputs): a fixed module, a camera, a text prompt, optionally `max_requests`. Every such choice and number needs its source |
| Input delivery | Frames reached the monitor's worker as arrays, but the calibration did not (no way from a pixel to a point), and **every reduction of an array (`min`, `mean`, `sum`, ...) failed in a worker**, for monitors and for programs: NumPy fetches a helper through an import on the first call, and upstream's executor gives a source no import (`'mappingproxy' object has no attribute '__import__'`, NumPy 1.26.4). No episode so far had called one | `camera.<name>.intrinsics` and `camera.<name>.pose` are inputs; the workers make the first call of each reduction before a source runs (`isolation/worker.py`, `warm_array_methods`) |
| Scheduled perception | None: a monitor has no tool and nothing called a perception service for it | `features.py`: on each check of a monitor that declares features the host runs the fixed module `segment_text_geometry` -- the same `segment_text`, `mask_to_point_cloud` and `estimate_geometry` a program gets -- on the frame of that check, while the simulation waits, and hands over the candidates (score, box, mask pixels, point count, centre and extents in the robot's frame). Which candidate is the thing meant is the monitor's judgement. Every request is a public row (`feature`) with its duration; a request that failed, took longer than the limit or was beyond a limit is handed over as not valid and the check is `unknown` |

No model is called by any of this: the module is code. The limits are the campaign's
(`monitoring.resource_limits`, provisional, from the two SAM3 requests measured that day): 200
perception requests an episode, 5 s a request, at least 5 control steps between two checks that ask
for perception. A declaration that asks for more is refused before the reset. **Not shown: no
monitor with a camera input or a feature has run on the real simulator;** the path was exercised on
the stand-in with a stand-in segmentation, through the real worker processes.

### 3. Monitoring parameters are the declaration's own

Thresholds, temporal windows, the confirmation rule and the perception schedule of a monitor were
already fields of its declaration with a source each; 0.4.0 adds the features and writes the rule
down in the campaign configuration (`monitoring`) and in the guide an actor is handed: they are
chosen by whoever writes the monitor and may be revised in a later session from the records.
The host's motion reference is not one of them. It stays with the host (`host_only/`), and since
0.4.0 `motion_score.py` applies it: the registered joint is read from the host's record at every
control step (the continuous measurement is kept whole in `motion.json` of each development episode),
labels are the net change over a window against a tolerance, and a monitor's `progress_status` is
scored twice -- over the window its own declaration names and over the reference window. The
benchmark's completion criterion is upstream's success predicate, unchanged. The reference is
documented for the host in `~/friday-runs/w0-libero/host_only/evaluation-reference.md`, written
before any monitored episode; its values (the user named them: 2 mm, 20 steps) are provisional and
are used for the host's evaluation only.

### 4. The development clock, amended

The ledger of the cycle keeps entry 17 (`development_clock_start`, 2026-11-13 13:17:58 CST, the reset
of the collection episode) as it was. Entry 18 is the amendment (by the user, entered by Agent A at
15:39:37): what lies between that start and the first development actor session is integration and
preparation; the window of eight hours starts at that session. Entry 19 is Agent A's declaration that
the interfaces are ready (framework 0.4.0, with what was checked). Entry 20 is the start of the
window, written by the ledger when the first actor session started: **2026-11-13 15:39:59 CST; the
window ends at 23:39:59 CST.** No charge and no episode was removed: the six rehearsal sessions
(395,826 tokens) and the three episodes of the afternoon are in the ledger and on disk as before; a
copy of the ledger before the amendment is kept beside it. From the start of the window the ledger
refuses a development session or a development reset after its end, and before it refused any
development session until the readiness entry existed and any role but an actor as the first.

### 5. The first inspect-revise-rerun cycle

Run root as before (`~/friday-runs/w0-libero`); the driver's records are in `host_only/dev/0001/`
(what was handed, the check codes, the host's copy of what the actor wrote, `session.json`), the
actor's workspace in `workspaces/dev-0001-actor/`. Notices to the user: 15:40 CST before the model
session, 16:06 CST before the PyRoki service and the rendering.

**What the actor was handed** (80 files, 11 MB, reviewed by the operator before the session): the task
text (`development.task_text`: the task as the robot was told it, the limits of an episode, what to
inspect and what to hand over; it names no failure and no remedy), the documentation of the public
tools as the framework registers it, the monitor guide, and the collection episode exported as
`episodes/0001/` with upstream's seed program as `source/program.py`: 15 keyframes of two cameras,
one overlay, the trace, the steps. Not handed: anything of `host_only/`, the motion reference, the
host's evaluation of the collection episode, the operator's reading of 2026-11-10, any path of the
host.

**The actor session** (ledger session `81662fbf...`, 15:39:59 to 16:05 CST, 25 minutes of its 40):

| | |
| --- | --- |
| Model, effort, client | `claude-opus-5-5` (the only model that answered), effort `xhigh` as sent (read from the client's transcript), Claude Code 2.1.325 -- the rehearsals ran on 2.1.323; the session's start-up record lists the same five file tools, no connector, no skill and the same built-in plugins as then |
| Usage | 48 input + 249,055 cache creation + 160,623 output = **409,726 charged**; 2,609,720 cache reads not charged (kept in the ledger). The estimate before the start was 400,000. Ledger after it: 805,552 of 2,000,000 charged, 1,194,448 left, seven sessions |
| Tools | 47 reads, 2 globs, 3 writes, 1 edit; no permission was denied |
| Start-up context | The client's transcript holds none of the operator's markers (the research documents, `PROJECT.md`, the memory index, the diagnosis's commit, a host path, the registered joint). It holds the account's address, as in the rehearsals (accepted by the user on 2026-11-13) |

**Did the images reach the session, and were they tied to the action log?** Yes, on both of the
host's checks, which do not rest on what the session says of itself:

- The session's stream shows 20 reads of PNG files, and each of the 20 returned a block of type
  `image` (the content the model is sent). None returned words in place of an image.
- The actor's `analysis.md` quotes 19 check codes. All 19 are the codes of images whose read was
  delivered; none is the code of an image it did not read. A code exists in the pixels of its image
  and in no text of the workspace.
- Its table gives, for each of the 19 images, the step, the call, what it sees and the result of the
  action, and these agree with the export's index (for instance the frame after the second
  `move_to_pose`: step 181, call 6, `timeout` after 143 steps). It also used the images for what no
  log holds: which face of the cabinet the handles are on, where a bottle stands beside them.

**What the actor found in the collection episode** (its own reading of the public record; the operator
gave it none):

- The second `move_to_pose` (the turn of the gripper) returned `timeout` after 143 steps although the
  program had asked for 400, with the arm still closing in on its target (0.124 m away at step 140,
  0.079 m at 160, 0.027 m at 181) and 1,809 of the 2,000 steps unused. It notes that 143 is about the
  24 steps of the commanded ramp plus the default 120, and that the record does not give the reason.
- The joints move at no more than about 0.155 to 0.159 rad/s in both moves, so a turn of 1.17 rad
  needs about 150 to 165 steps however it is asked for.
- During the turn the hand swung 11 cm down and 7.5 cm toward the cabinet, and between steps 92 and
  118 the gripper reading fell with the command unchanged: it reads this as a possible contact that
  the images do not settle.
- From the mask box and the camera model: the seed program's grasp point is at the robot-side end of
  the handle bar and 2.5 cm above it; a bottle stands beside the corridor in front of the handle.
- It says what it could not tell, among other things why the call timed out, and that the record does
  not say whether the episode counts as a success.

This agrees with the operator's reading of 2026-11-10 on why the call timed out (the arm was still
moving at the speed cap when the call gave up, and the limit that applied was not the one the program
asked for). It differs in one point: the actor reads a possible contact during the turn from the
gripper reading, which the operator's replay had not found.
The operator's reading was not in the workspace or in the session's context (see the table).

**What the actor handed over.** `program.py` (638 lines, SHA-256 `9b65ec14...`), `analysis.md`,
`changes.md`; no monitor ("nothing in the record yet tells a monitor reliably when the drawer is
open"). The revision, by its own list: a motion is judged by the robot's state and the same target is
asked again after a timeout instead of ending the program; the gripper is turned in free space in
three steps of 30 degrees; exact orientation targets; a grasp point between the handle's standoffs
and away from the bottle; a partly open gripper during the approach; the approach and the pull in
short checked segments; release, retreat and a second segmentation to see what moved; up to four
grasp attempts; and a result that records every try. Before the reset the host looked at the program
without running it (`program_refusal`): nothing to refuse.

**The rerun: episode `drawer-dev-0002`** (16:06:44 to 16:12:35 CST, 350 s; `libero_goal_swap:0`,
`seeded`, seed 1, the same start state as the collection; `collection_only`, no monitor; framework code
hash `44805f0b9e04`, bundle `62402b82034f`; ledger entry 23, `development_reset`). What the public
record shows:

| | |
| --- | --- |
| Episode | valid, no record failed; 1,137 native steps = 1,127 public + 10 settle; ended `program_end`, nothing declared; 69 tool calls, 21 PyRoki requests (none failed), no LLM call |
| Perception | **All three `segment_text` calls failed** (`provider_unavailable` after three attempts each, HTTP 500 from the SAM3 service): the handle at the start, the bottle, and the handle again at the end. The program fell back, as the actor had written it, to the handle position it had recovered from the record of episode 0001. The start state is the same, so those numbers were right for this episode; they would not be for another one |
| Turn | The gripper was turned at the free-space point in three moves of 65, 56 and 75 steps, each `success`; the descent and the pregrasp succeeded too. No timeout before the grasp (the collection episode had ended at this turn) |
| Grasp | Three approach moves, then `close_gripper` (14 steps); the gripper reading settled at 0.17 with the command closed, which the program takes for holding |
| Pull | Three segments of 4 cm each, `success` in 15, 15 and 14 steps with the reading unchanged; the fourth gained 2.7 cm and timed out after 121 steps with the reading falling, the fifth timed out with the reading at 0. The program's own measure: the hand moved 0.145 m along +y while it held |
| After the pull | `set_gripper(0.7)` returned `unsupported` both times it was called (before the approach and for the release), so the gripper was never opened again; the two retreat moves timed out twice each (about 121 to 127 steps a try). The last frames show the hand still at the drawer front, and a bottle that stood beside the handle lying on the table |
| The program's result | `outcome.done: true`, on its own evidence ("held the handle while the hand moved 0.145 m along +y"); its second look with the camera found nothing, because the request failed. This is the program's statement, not the host's evaluation |
| Cost | GPU 0 +829 MiB at the peak and back to 27,140 MiB; host 1.9 GB; public record 4.2 GB, host's record 7 MB; no token |

The host's evaluation of this episode, and its measurement against the motion reference (the first
one made: the registered joint at each of the 1,127 steps), are in `host_only/drawer-dev-0002/`
(`evaluation.json`, `summary.json`, `motion.json`). They are told to the user and are not written into
this repository, a commit title or the memory index; the actor is told one bit of the evaluation, and
only after its own reading of this episode is with the host.

**Why the segmentation failed.** The SAM3 service's log (`~/.cache/cap_sam3.log`) shows a CUDA
out-of-memory error at each of the nine attempts: GPU 1 holds the other tenant's job (25.3 GiB) and
the SAM3 process (about 6 GiB during a request), and the 314 MiB a request then asks for were not
free. Segmentation requests had succeeded at 13:10 and 13:17. This is a shortage of memory on a shared card,
not a result about perception. The service was not restarted, moved or reconfigured, and nothing of
the other tenant was touched: that needs the user's word.

**What this cycle shows, and what it does not.**

- It shows the loop working once on the real task: an actor that was handed only the public record
  of a failed episode, as files and images, found from it why the episode ended where it did, wrote a
  revision, and the revision, run without any model, went through the stage at which the first
  episode had stopped and on through a grasp and a pull.
- It is one episode on one start state. Nothing here is a rate.
- **It does not show perception in the loop.** The revision ran on coordinates remembered from the
  first episode, because the segmentation service was out of memory. On another seed those numbers
  are wrong, and what the program does with a working segmentation was not seen.
- No monitor ran and nothing was declared. The program's own "done" is a statement of the program.
- The revision is not clean after the pull: the gripper was not reopened (`set_gripper` with a
  partial position is `unsupported` on this adapter although `api.md` lists it), the retreat timed
  out, and a bottle was knocked over. These are in the public record for the next actor session.
- The actor's session cost 409,726 tokens, about a fifth of the allowance, for one revision.

**In the repository.** `records/2026-11-13-first-development-cycle/`: `drawer-dev-0002.public.json`
(the summary of the rerun, built by `records/public_summary.py` from the public record only; reviewed:
no host-only key in a public row, no account, address or credential string) and `actor-session-0001/`
(the three files the actor handed over, as the host took them; their digests are in the table of the
hand-over above and in `host_only/dev/0001/session.json`). The session's stream and transcript, the
workspace, the check codes and the run directories are not in the repository.

**After the first cycle** the second episode of the first batch was used, no second actor session had
been started, and the segmentation service was out of memory. That was reported to the user at about
16:30 CST.

### 6. The second cycle

The user's message of 2026-11-13, about 17:15 CST: "Now gpu1 should be fine". Found at 17:17: GPU 1 held
the SAM3 process only (4.6 GB; the other tenant's job was gone), and two segmentation requests on the
recorded first frame of the collection episode succeeded with the candidates and scores of 13:17. The
service was not restarted. Agent A took the message, after its own "I would continue once SAM3 works",
as the word to go on; notices were given at 17:19 (model session) and 17:43 (PyRoki and rendering).

**What the actor was handed** (`host_only/dev/0002/`, 589 files, 79 MB, 237 images; reviewed): the same
task text for a later session, the tool documentation and the guide, both episodes exported
(`episodes/0001/`, `episodes/0002/` with its own first program as `source/program.py`), its hand-over of
the first session under `previous/`, and `feedback.md` with the one line the protocol releases at this
point: "Episode 0001: at its end the task was not completed." Its reading of episode 0001 had been
taken by the host at the end of the first session. Nothing was said of episode 0002.

**The actor session** (ledger session `10380348...`, 17:18:25 to 17:42:39 CST, 24 minutes of its 60):
`claude-opus-5-5`, effort `xhigh` as sent, Claude Code 2.1.325, the same start-up record as before and
none of the operator's markers in the client's transcript. Usage: 82 input + 315,548 cache creation +
150,982 output = **466,612 charged** (estimate 600,000); 7,180,530 cache reads not charged. Ledger after
it: **1,272,164 of 2,000,000 charged, 727,836 left, eight sessions.** 60 reads, 2 globs, 2 greps, 3 writes,
3 edits; no permission denied. Images: 26 reads of PNG files, all 26 returned an image block; 25 check
codes quoted, all of delivered images, none of an image it did not read.

**What it found in episode 0002** (from the public record, with `feedback.md` silent on that episode):
the turn in free space had removed the first episode's problem; the grasp worked from the fixed numbers
because the segmentation had failed; hand and handle moved together for about 14.3 cm and the hand then
stopped within two control steps at step 397; `set_gripper` is unsupported here, so the fingers were
never opened and the last 494 steps dragged at a clamped handle; a call that is blocked costs about 120
steps whatever `max_steps` asks for. For the stop it names three candidates -- the end of the drawer's
travel, the hand against the stove, the bottle -- says that the record does not decide between them, and
that it cannot tell whether the episode counts as a success.

**What it handed over.** `program.py` (SHA-256 `a1ca8c85...`), `analysis.md`, `changes.md`; again no
monitor. The revision keeps everything up to the grasp and changes what follows: the fingers are opened
with `open_gripper` and `set_gripper` is not called; after 7 cm of pull the held hand is pitched 30
degrees and the pull goes on in 3 cm segments, written as a test between two of its candidates (a stall
at the same place would mean the drawer's own limit); a segment that gains less than 1 cm ends the
pull; a re-grasp path; a second look with the camera after the release.

**The rerun: episode `drawer-dev-0003`** (17:43:33 to 17:46:26 CST, 172 s; the same task, seed and start
state; no monitor; framework code hash `05e40f35f6fc`, bundle `3783a29efb61`; ledger entry 26). The
third and last episode of the first development batch. What the public record shows:

| | |
| --- | --- |
| Episode | valid, no record failed; 817 native steps = 807 public + 10 settle (the second episode: 1,137); ended `program_end`, nothing declared; 72 tool calls, 20 PyRoki requests, none failed; no LLM call |
| Perception | **Both `segment_text` calls succeeded** (0.40 s and 0.46 s). The handle was located from this episode's own frame (candidate 2, 401 points; the numbers equal the first episode's, as the start state does). After the release the second look found the handle 0.150 m further along +y |
| Up to the grasp | as in the second episode: the turn in three moves, the approach, `close_gripper`, reading 0.17 |
| Pull | two level segments of 4 cm, the pitch to 15 and 30 degrees with the bar held, two pitched segments of 3 cm, then two segments that timed out (121 steps each; gains 2.1 cm and 0.2 cm). The program's own measure: the hand moved 0.163 m while it held, and the pull ended `stalled` |
| Release | `open_gripper` succeeded in 18 steps (reading 0.95); the hand backed off 7 cm and rose; no timeout after the release |
| Scene | the last frames show the drawer out, the hand clear of it, and the bottle lying on the table as in the second episode |
| Cost | GPU 0 +829 MiB at the peak and back to 27,132 MiB; GPU 1 unchanged; public record 3.2 GB; no token |

The host's evaluation of this episode and its motion measurement are in `host_only/drawer-dev-0003/`
and, like those of the second episode, are told to the user and not written here.

**What the second cycle adds, and what is still not shown.**

- Perception was in the loop this time: the program located the handle from the episode's own frame
  and checked with a second look what had moved.
- The actor's second revision removed what its own reading had found wrong after the pull (the
  release, the retreat) and used 320 fewer control steps.
- Its test gave it something to read next time: the pitched pull stalled again, at a similar place.
- Still one start state, three episodes, no rate. The bottle was knocked over again; the revision
  did not address it. No monitor has been written or run, and nothing has been declared: the agent
  does not yet say for itself when the task is done.
- The two actor sessions cost 876,338 tokens. What is left (727,836) is about one more actor session
  and a final report.

**The first development batch is used up** (three episodes with the collection episode). A
continuation batch of at most three more episodes on seed 1 may follow under the runbook's conditions
(recorded public progress, no open blocker); it was not started. The window runs to 23:39:59 CST.

**Also done on 2026-11-13 after 17:15, CPU only.** The actor command takes an estimate and a wall
clock (`--estimate-tokens`, `--wall-clock-s`). An operator's smoke of the monitor path was prepared
and **not run**: plan `monitor-smoke` (`programs/monitor_smoke.py` and `monitor_smoke_spec.json` on the
preflight scene: a frame, the calibration and one host feature reach a monitor that only reports what
it read). It is there so that a monitor's first run on the real simulator need not also be the
infrastructure's; no actor has handed over a monitor yet. Tests at 17:21 CST: 1501 passed, ruff clean.

**Seen for the first time in episode 0002: the text of a failed provider call.** The result a program
is given for a failed segmentation carries upstream's error details, among them the address of the
service on the host (`http://127.0.0.1:8114/segment`). It is in the public record of that episode and
therefore in what the second session was handed. A role has no tool that opens a connection and a
program's worker has no network, so nothing can be done with it; it is still a detail of the host in
a public record, and the gate does not yet reduce a provider's error to its code (limit 1(f)).

## Continuation batch, 2026-11-13 evening (framework 0.5.0)

The user's instruction of about 22:45 CST (original text in `docs/agents/agent-a.md`, A-0056; D42 in
`PROJECT.md`): commit 0.4.0; correct the `set_gripper` documentation and reduce provider errors before
the next actor session; make a completion monitor a required deliverable; give the actor a requirement
about other objects, word for word, and evaluate it apart from the benchmark's criterion; prescribe no
object, place or remedy; turn what was learned into checks that run as code; run the monitored episode
in the continuation batch and report each outcome separately; freeze the bundle for the checks on seeds
1 to 3. Model, effort, subscription, the remaining token budget and the development window unchanged.

### 1. What was done before the actor session

- **Commit.** `50cb7b7`: framework 0.4.0, the records of the first two cycles and the supporting
  documents (44 files). Host evaluations, session transcripts and raw run directories are not in it.
- **Two corrections by the framework** (register: "gripper openings", "provider failures"). Both were
  found in the first development cycle; neither is something an agent learned. The workspace of the
  third session carries no address of a service: the export of episode 0002 tells its three failed
  segmentation requests as `provider_unavailable` with `http_status: 500`, `attempts: 3` and the
  withheld field named.
- **The task of the session** (`development.task_text`, register: "a required monitor", "a requirement
  of the user", "what a request does"). The user's requirement is in the task word for word:

  > Complete the requested task while avoiding unintended toppling, dropping, or damage to other
  > objects. Controlled relocation is allowed when needed, provided objects are handled and placed stably.

  The task names no object, place or remedy. It asks the actor to find in the records what the robot's
  motion did to other things, to give its explanations, to choose a remedy and state the conditions
  under which it applies and what would refute it (`effects.md`), to write a monitor whose evidence,
  thresholds, window, confirmation rule and schedule it derives itself, and to turn what it learned
  into checks that run as code during the episode. `unknown` is a judgement; the monitor is not asked
  to claim completion.
- **What the actor was told of outcomes.** Two lines, each one bit of the benchmark's criterion at the
  end of an episode: episode 0001 not completed, episode 0002 completed. Nothing of episode 0003,
  whose reading was not yet with the host, and nothing of how the requirement is judged.
- **The continuation batch** was activated on record at 22:59:33 CST (by the user; trigger evidence
  from the public records only).
- **The evaluation of the requirement was registered before any monitored episode** (22:59 CST):
  `host_only/evaluation-reference.md`, sections 5 and 6, and `host_only/disturbance_reference.json`.
  The reference values are provisional, Agent A's, and were chosen from no measurement of a
  development episode. They are not told to an actor and are not a monitor's thresholds. The benchmark's
  criterion is unchanged. Damage cannot be measured in this simulator and is told as not evaluated.
- **The smoke of the monitor path** (plan `monitor-smoke`, the operator's monitor on the preflight
  scene, no model call) ran before any actor's monitor: 23:01:03 to 23:01:20 CST, valid; three checks at
  steps 5, 10 and 15, each with the camera depth, the calibration and one feature the host computed
  with SAM3 (about 0.5 s per request), all valid; the monitor asked for nothing, as written. GPU 0
  +765 MiB at the peak, GPU 1 unchanged. This is the first run of the monitor path on the real
  simulator; the operator's monitor judges nothing.

### 2. The third actor session

`claude-opus-5-5`, effort `xhigh`, Claude Code 2.1.325, on the subscription login of the isolated
configuration directory; 23:00:48 to 23:35:00 CST (34 min of a 40-minute wall clock). **590,678 tokens
charged** (estimate 700,000; cache reads not counted, as before). Ledger: 1,862,842 of 2,000,000 used,
137,158 left, nine sessions.

- **Handed:** the task, `api.md`, `monitor_guide.md`, the three exported episodes (405 images), its own
  hand-over of session 0002, and the two feedback lines. 1,040 files, 137 MB.
- **Image delivery:** 28 PNG reads, each returned an image block. 35 code entries were found quoted; 28
  are the delivered images, and the other 7 are files of another episode that have the same relative
  name as a delivered image and therefore the same code. Until this session a check code was unique
  within an episode only; since then every episode of a hand-over has a key of its own (register:
  "check codes per episode").
- **Handed over:** `program.py` (50,290 bytes), `monitor.py` (12,150), `monitor_spec.json` (13,056),
  `analysis.md`, `changes.md`, `effects.md`. The declaration and the source passed the checks that
  are made before a reset.
- **What it found about other things** (`effects.md`, from the public frames and step rows): in both
  episodes that opened the drawer a bottle that stands in front of the drawer went down, at about the
  same opening although the hand pose differed (episode 0003: standing at step 447, pushed by 460,
  down by 480; episode 0002: tipping at 400, lying at 420). It weighed three explanations (the drawer
  front pushed it; the hand pushed it; it was unstable) and kept the first two open. **Its remedy, by
  its own choice: relocate the bottle before the drawer moves**, with a top-down grasp at the neck,
  a carry at 14 cm and a placement on free table, then a look by segmentation before the pull; if the
  relocation fails or cannot be checked, the pull is capped at 7.5 cm, short of the first contact the
  records show. It states the conditions under which this applies, what in the next record would
  refute it, and a rule for reuse ("before a motion that sweeps a volume, find the upright objects
  whose footprint lies inside that volume ... move each one first ... check by perception ... if that
  cannot be done or checked, stop the sweep short of the first contact distance the records show").
- **A second effect it named:** both programs kept pressing on the stopped drawer for hundreds of
  steps. Its rule: a pull segment that does not reach its target ends the pull.
- **Its monitor** (`middle_drawer_open_bottle_watch`): the goal is `supported` when the segmented
  middle handle is at least 0.145 m from where it was first seen closed, the gripper is open and the
  hand is at least 0.06 m from the handle, on two checks in a row; `not_supported` when the opening is
  at most 0.03 m with the hand clear; otherwise `unknown`. It judges every 20 control steps from two
  host features (the handle and the bottle, at most 98 requests each), holds 10 steps before a
  declaration stands, reports `bottle_lying`, `bottle_displaced`, `bottle_in_drawer_path` and
  `pull_stalled` as deviation events and asks for `cancel` on them. Each parameter has its source in
  the records (`analysis.md`, "The monitor"): 0.145 m is just above the 0.143 m the hand travelled in
  the one episode it was told was completed.
- **Control integration:** the program retries a cancelled move, ends the pull on a cancelled or
  timed-out segment, and after the retreat makes up to eight slow moves with the hand open so that
  control steps keep flowing while the monitor looks.

### 3. The monitored development episode `drawer-dev-0004`

The fourth development episode, the first of the continuation batch, and the first episode in which a
monitor written by an actor ran on the real simulator. Reset entered in the ledger at 23:35:24 CST,
inside the development window (which ended at 23:39:59); it ran until 23:45:46 (621 s). Valid; 1,730
native steps = 1,720 public control steps + 10 settle steps; seed 1; no model call. SAM3 answered 177
requests (172 for the monitor's two features, 5 for the program), PyRoki 49; none failed. GPU 0 +829
MiB at the peak; GPU 1 +2,772 MiB at the peak (the SAM3 service's own process, back to 4,137 MiB
afterwards). What follows is from the public record; the host's evaluation of the episode is in
`host_only/` and not in the repository.

- **The program** (its own result): the bottle was found by segmentation where the records had it,
  grasped at the neck from above (gripper reading 0.178), lifted, carried in three legs and released at
  (0.61, 0.25) (reading 0.951 after the release); a look afterwards found it standing outside the
  drawer's path, so the pull was not capped. The handle was grasped as in episode 0003; the hand
  travelled 0.1612 m with the handle held; the last pull segment was ended by the monitor's cancel; the
  release, the retreat and eight slow watch moves followed, and the program ended by itself at step
  1720.
- **The monitor's judgements:** 86 checks, one every 20 control steps, every one with all its inputs
  (172 feature requests, all valid). **`goal_status` was `unknown` on all 86.** No `declare_done` was
  asked for, so the episode ended with the program and its declaration is `unknown`.
  - Why it never said `supported`: after the release (step 1400 onwards) no candidate of the
    segmentation passed the monitor's own filter for the middle handle, so it had no opening to judge.
    The last opening it computed was 0.131 m at step 1340, with the hand still on the handle.
  - Its stall check worked as written: `pull_stalled` at step 1380 with a `cancel`, and the program
    ended the pull there instead of pressing on.
  - Its bottle watch looked at the wrong thing. From step 20 to step 380 it reported `bottle_lying` on
    19 checks and asked for one `cancel` (step 40), before anything had touched the bottle. The
    candidate it took lay at (0.585, 0.139) with extents 0.09 x 0.05 x 0.03 m and was still there after
    the program had carried the bottle away; the segmentation's best candidate for the bottle (score
    0.92) failed the monitor's size filter because its point cloud was 0.26 m long. The program
    retried the cancelled move. No `bottle_displaced` and no `bottle_in_drawer_path` was reported.
- **Against what the actor expected** (`changes.md`): the relocation, the pull length, the single
  stalled segment and the watch moves are as it predicted. Its expectation of `supported` on two checks
  and an end as `declared_done` did not happen; it named "the handle not found after the release" as
  the observation that would show the monitor did not work.

The public summaries of this episode and of the smoke episode, and what the actor handed over, are in
`records/2026-11-13-continuation-batch/`.

### 4. The bundle frozen, and the same-layout checks on seeds 1 to 3

**Frozen** at 23:46:54 CST from `drawer-dev-0004` (`host_only/dev/frozen.json`): bundle hash
`2f67dc32c85a...`, program `8c317cf8...`, monitor source `f87bf747...`, declaration `e32b522a...`. The
development window had ended at 23:39:59; nothing of the development phase was started after it.

**The first launch of the checks was refused, three times, before any reset** (`check-seed-1/2/3`,
23:47:07 to 23:47:14): `bundle_hash_mismatch`. The bundle hash covers the framework's code, and Agent A
had written the check-code correction into `development.py` while the development episode was running.
The correction was taken out, the code hash was compared with the development episode's
(`3885accc...`), the checks were launched under new names, and the correction was put back after the
last check. The three refused directories are kept; they hold no reset. What follows from it: nothing
under `src/friday_agent` is edited between a development episode and the checks of the bundle frozen
from it.

**The checks** (plan purpose `frozen_check`: the frozen bundle, no model call, nothing entered in the
ledger, not episodes of a batch; one at a time on GPU 0, +829 MiB at the peak each). Same task, same
layout, same objects. The host's record shows three different start states: that of seed 1 is the start
state of all development episodes, so that check is a regression on the source state, and it repeated
`drawer-dev-0004` step for step; seeds 2 and 3 start with the objects one to three centimetres from
their seed-1 places. From the public records:

| Check | Started (CST) | Control steps | Wall | The program's own record | Monitor: checks, `goal_status`, requests, deviation events |
| --- | --- | --- | --- | --- | --- |
| `samelayout-seed-1` | 23:47:58 | 1,720 | 608 s | bottle placed and seen outside the path; hand travel 0.161 m with the handle; pull ended by the monitor's cancel | 86, all `unknown`; 2 cancels (steps 40 and 1380); `bottle_lying` on 19 checks (steps 20 to 380), `pull_stalled` once |
| `samelayout-seed-2` | 23:58:12 | 1,912 | 678 s | bottle placed and seen outside the path; the pull ended as "lost" at 0.144 m, one re-grasp | 95, all `unknown`; no request; no deviation event |
| `samelayout-seed-3` | 00:09:34 | 1,700 | 561 s | bottle placed and seen outside the path; 0.156 m; pull ended by the monitor's cancel | 85, all `unknown`; 1 cancel (step 1360); `pull_stalled` once |

Every check was valid, every feature request was answered, and every episode ended with its program:
no declaration was made in any of them. The host's evaluation of each check (the benchmark's
criterion, the completion judgements scored against it, what happened to the other objects) is in
`host_only/` and was told to the user; it is not in the repository. The public summaries are in
`records/2026-11-13-continuation-batch/`.

### 5. What the continuation batch shows, and what it does not

Shown, from the public records:

- An actor that was given the public records of three episodes, one bit about two of them and a
  general requirement found by itself what the robot's motion had done to another object, weighed
  explanations, chose a remedy nobody had named to it, and wrote it as code with its own checks. In the
  development episode and in the three checks the program's record and the frames agree with what it
  said would happen.
- The monitor path works on the real simulator from end to end: declared inputs, two host features per
  check, judgements in the public record, a `cancel` that the program reacts to. The monitor's stall
  rule changed what the program did (the pull ended within two checks of the stop).

Not shown:

- **A completion judgement other than `unknown`.** The monitor never found the handle after the
  release, so `supported`, `declare_done`, the hold, the confirming check and an end as
  `declared_done` have not happened on the real simulator. The monitor is a deliverable that runs; it
  does not yet judge completion.
- **A check of the monitor that detects an unwanted effect.** Its bottle watch was bound to another
  thing in the seed-1 start (events that were not about the bottle, one needless cancel) and reported
  nothing in the other two. After the remedy there was no such effect to detect, so neither a hit nor a
  miss of a real one has been seen.
- **The remedy and the rule outside this layout.** Three start states of one layout, one object in the
  way, one task. Whether the rule ("before a motion that sweeps a volume ...") carries to another
  object, another layout or another task has not been tried.
- **A second revision.** One development episode ran the bundle before it was frozen. The development
  window is over and 137,158 tokens are left, less than any actor session so far has used.
- Of the framework: the reduction of provider failures has not met a failing service since it was
  written; the reference values of the disturbance measurement are provisional; damage is not
  evaluated; no coordinator, verifier or final-report session has run in this cycle.

## Round 2, 2026-11-14 (framework 0.6.0)

The user's instruction of 2026-11-14, about 00:55 CST (in full in `docs/agents/agent-a.md`, A-0057;
`PROJECT.md` D43): commit 0.5.0 (done, `94b33f0`); then a new round. First, on the CPU: fix the geometry
contract of the feature interface and correct the drop evaluation. Then let the experimental agent
diagnose and improve its monitor from the corrected documentation and the permitted public records,
without task-specific fixes or hidden-state answers, keeping the control policy largely stable. A new
budget (cumulative limit 3,000,000) and a new four-hour window after a readiness checkpoint; up to three
development episodes; freeze; same-layout checks; report each outcome apart; keep every earlier bundle
and result, and save any rescoring as a separate, versioned result.

### 1. The geometry contract of a feature candidate (a correction by the framework)

**What was wrong.** Until 0.5.0 a candidate of the feature module `segment_text_geometry` carried
`center_xyz` and `extents_xyz`, documented as "metres, in `frame`, normally `robot_base`". Both came from
upstream's PCA-oriented bounding box: `center_xyz` is the centre of that box, and `extents_xyz` are its
three side lengths **along the box's own axes, ordered by decreasing variance of the points**. The
orientation of the box was not handed over. Read as the name invites, as sizes along the robot frame's
x, y and z, the three numbers are wrong whenever the box is turned or the thing is taller than it is
wide: for something tall standing up, the first number is its height. The program-side tool
`estimate_geometry` returns the same box with its pose, but upstream registers it without any text.

**What a candidate carries now** (`geometry_schema` 2; `geometry_stats.describe_points`, called by
`features.candidate_of`). From the segmentation: `index`, `score`, `box_xyxy` (x_min, y_min, x_max,
y_max in pixels), `mask_pixels`. From the points under the mask, in `frame` (`robot_base`), all lengths
in metres: `point_count`; `centroid_xyz_m` (mean); `median_xyz_m`; `aabb_min_xyz_m`, `aabb_max_xyz_m`,
`aabb_size_xyz_m` (sizes along the frame's x, y, z); `p05_xyz_m`, `p95_xyz_m`, `p05_p95_size_xyz_m`
(the 5th and 95th percentile along each axis and their difference); `obb_center_xyz_m`, `obb_size_m`
(the sides of the oriented box along its own axes), `obb_axes_xyz` (those axes as unit vectors in the
frame), `obb_quaternion_wxyz`, `obb_error`. The old two names are gone: nothing presents the oriented
sizes as sizes along the frame. The definitions, the axis order and the statement that every point
counts in the mean and in both boxes are in the monitor guide; `estimate_geometry` in `api.md` carries
the matching note. The percentiles are an addition: a mask can hold pixels whose depth is not on the
thing, and a monitor has no other way to see that (it gets no mask and no point cloud).

**Generic.** The module knows no object, no task, no selector and no threshold; 5 and 95 are fixed
percentiles of a description, not a parameter of a monitor.

**Validated on the CPU with rotated synthetic shapes** (`tests/unit/test_geometry_stats.py`, 30 tests):
a flat box (0.20 x 0.10 x 0.04 m) turned about the vertical by 30, 45, 60, 90 and 135 degrees keeps its
oriented sizes and changes its sizes along the frame as the analytic formula says, and its told axes
are its own; at 90 degrees its first oriented size is 0.20 while its size along x is 0.10; an upright
cylinder's height is its first oriented size and its third size along the frame; a cylinder tilted by
0 to 90 degrees tells its tilt by its first axis; for six random orientations the axes and the
quaternion are one right-handed orientation and the box holds every point; a shift moves the positions
and no size; with 2 % far points both boxes grow beyond 1.5 m while the percentile sizes and the median
stay within a few per cent; points without a volume keep their frame statistics and have no oriented
box; what is not a set of finite points is refused.

**On the real records.** Recomputed from the recorded masks and depth, the oriented box of every one of
the 172 feature requests of `drawer-dev-0004` equals what the record kept (860 candidates, largest
difference 0.0 m). A live smoke on the real simulator with 0.6.0 (`monitor-smoke-060`, 01:38 CST, the
operator's smoke monitor on the preflight scene; not a development episode) was valid; its three feature
requests carry `geometry_schema` 2 and every field, and recompute exactly from their record.

### 2. The evaluation of dropping, version 2 (a correction by the framework; host-only)

Version 1 called an object dropped when its height fell a reference distance below its height at the
start. That is a height against the start: it misses an object that is lifted and falls back onto the
table, and it flags an object that is lowered in the hand to a lower place. Version 2
(`disturbance.py`, reference with `evaluation_version: 2`, result in `disturbance.v2.json`):

- the old measurement keeps its series under its own name (`height_below_start`), with an event
  `below_start_height` that is a measurement, not an effect;
- an object *moves with the hand* over a control step when it moved and its pose relative to the hand
  (kept in the host's record) stayed the same within tolerances while within reach;
- **dropped** = a descent of the reference size inside a run of steps over which the object did not
  move with the hand, without a tilt during it; a descent while moving with the hand is controlled
  lowering, whatever its size; an object is *handled* only when it also rose while moving with the hand
  (something the hand holds can push an object along, which then moves as the hand does);
- where the evidence does not decide, the answer is not forced: a free descent during a tilt is
  **unknown** as a drop; without a relative pose dropping is **not evaluated**; an object that moved
  with the hand without being lifted is reported as that, handling unknown; an object displaced while
  nothing carried it is an effect, not a relocation;
- an episode's verdict is `clean`, `effects` or `unknown`; every series is kept (tilt, displacement,
  height, height below start, moves-with-hand).

It reads poses, not contacts; that limit is stated in the module and in the host's reference. The
reference values are the host's, registered on 2026-11-14 01:20 CST in the run directory before any
episode of this round and before any earlier episode was scored under version 2
(`host_only/evaluation-reference.md`, section 7; `disturbance_reference.v2.json`); none of them is in
this repository. The seven earlier episodes were scored again into `disturbance.v2.json`; their
`disturbance.json` (version 1) was verified unchanged. What version 2 says of them is told to the user
in chat, as before.

### 3. CPU diagnostics from a public record (`replay.py`)

- `recompute_features(public_dir)`: every feature request of a record told again under the present
  geometry description, from the mask of the recorded segmentation request and the depth, camera matrix
  and camera pose of the frame of that control step. `agreement_with_record` compares with what the
  record kept. An export can carry the result as `trace/features-recomputed.jsonl`.
- `replay_monitor(public_dir, source, spec)`: a monitor judged again on the recorded control steps, in
  the sandboxed monitor worker and through the same runner as in a run. **Open loop**: a request
  changes nothing in the recorded trajectory, no hold and no confirming check follow a declaration. A
  check whose feature the record does not hold is `unknown` and counted as not replayable.
- Two self-checks on `drawer-dev-0004`: the recomputation is exact (above); and with the candidates as
  recorded, the monitor that ran reproduces all 86 judgements of the record (19 `bottle_lying`, 1
  `pull_stalled`, 2 cancels, 86 `unknown`).

No simulator, no service, no model. It is the operator's tool: a role still has file tools only.

### 4. The budget and the clock of the round

Entered in the configuration (`configs/campaign-w0.yaml`, `campaign.APPROVED_W0`) and as entries of the
append-only ledger; nothing earlier is rewritten (the first 29 lines of the ledger were compared with
the copy taken before, byte for byte):

| Entry | Time (CST, 2026-11-14) | What it says |
| --- | --- | --- |
| `allowance_amendment` | 01:37:47 | cumulative allowance 2,000,000 -> 3,000,000; 1,862,842 charged before, all retained; 1,137,158 left |
| `development_round` | 01:37:48 | round 2: four hours, at most three development episodes, starts at the earlier of its first actor session or development reset after the readiness checkpoint; the earlier window (2026-11-13 15:39:59 to 23:39:59) stays on record |
| `development_round_ready` | 01:42:36 | the readiness checkpoint: what was ready (sections 1 to 3, the live smoke, the ledger entries) |
| `development_round_start` | 01:54:35 | the first actor session of the round: **window 01:54:35 to 05:54:35** |

After the checkpoint and before the window started, one sentence of the actor's task was corrected (it
said that every handed episode ran before the user's requirement was given; episode 0004 ran under it)
and the workspace was prepared again; the code hash named in the checkpoint entry (`96fbe1db...`) is the
one before that correction, the round runs on `e2d04102...`. Waiting counts once the window has started;
preparation before it does not. An episode keeps its 30 minutes. The frozen checks have 120 minutes
and the final report 60, each from entering the stage (`stage_start` entries; a check or a report
session is refused after its window). The implementation effort is recorded as `xhigh` (the user's
word of 2026-11-14; `max` until then).

### 5. What the actor of the round is handed

Session 0004 (`claude-opus-5-5`, `xhigh`, Team subscription, file tools only): the exports of the four
development episodes on record (`drawer-collection`, `drawer-dev-0002`, `-0003`, `-0004`; 948 images,
2,739 files), its own hand-over of session 0003, the one bit of episodes 0001 to 0003 (its reading of
0004 is not with the host yet, so that bit is not released), the user's requirement word for word, the
corrected `api.md` and monitor guide, and for episode 0004 `trace/features-recomputed.jsonl`. The task
asks it to find, for every `unknown` check and every deviation event of the monitor that ran, why --
from the recorded values, the recomputed ones, the overlays and the frames -- to revise the monitor,
and to keep the program as it is except where the monitor or a needed recovery requires a change. It
names no thing in the scene, no cause and no fix; the workspace was searched for the service address,
host paths, object names of the simulator and words of the evaluation, and holds none.

**Not handed:** the records of the three same-layout checks. Seeds 2 and 3 stay unseen by development,
so that a later check on them is still a check; seed 1 repeats episode 0004 exactly.

### 6. The fourth actor session (0004)

2026-11-14 01:54:35 to 02:25:10 CST (30.6 minutes), `claude-opus-5-5`, effort `xhigh` sent, Claude Code
2.1.325, status `ok`, no permission denial. Usage as the session returned it: input 162, cache creation
508,923, output 192,077, cache read 23,434,624; **charged 701,162** (the estimate was 650,000; the
session ran over its estimate and inside the allowance). Ledger after it: 2,564,004 of 3,000,000 used,
**435,996 left**. It read 26 images; all 26 reads returned an image and all 26 quoted check codes belong
to images that were delivered.

Handed over: `program.py`, `monitor.py`, `monitor_spec.json`, `analysis.md`, `changes.md`,
`effects.md`, `monitor_diagnosis.md` (kept in `records/2026-11-14-round-2/actor-session-0004/`).

**What it found wrong with the monitor that ran, each from the record** (`monitor_diagnosis.md`; the
numbering is the actor's):

- **D1, the handle.** At every check where the middle handle was in plain view its candidate was passed
  over, by the height test and the size test of the old source. The actor compared the recorded value
  with the same request recomputed: the recorded centre was 10 cm below the median of the points and
  the recorded longest side 0.28 m against a spread of 0.085 m, "a few depth pixels at the mask edge,
  behind the bar". It writes that it had read the old guide as giving sizes along x, y, z. Change: the
  monitor reads the median and the 5th to 95th percentile only and never the oriented box.
- **D2.** During the pull the old monitor bound fragments of 60 to 71 pixels at the edge of the covered
  bar. Change: a minimum of mask pixels, points and score; progress from the hand while it holds.
- **D3, the other object.** The real bottle (score 0.92) was passed over because its oriented box was
  longer than the old limit; the best remaining score, a flat box with score 0.10, was taken and
  tracked, and its oriented sizes passed the old "lying" test: 19 false events and one false cancel.
  The real bottle was never watched. Change: a score floor, posture from the percentiles, tracking
  among candidates that pass.
- **D4.** No goal judgement, so no declaration. Change: besides D1, two added conditions for
  `supported`.
- **D5.** The stall cancel of episode 0004 was right but came 35 steps after the stop. Change: a second
  stall rule on joint speed.
- **D6.** The source and the declaration were written for the old feature form. Change: schema 2 only;
  a candidate without those fields is skipped.

It also wrote what it could not explain from the record (why oriented boxes changed between checks
when nothing moved, among others).

**The program** was kept, with two changes (`changes.md`). (1) The place height of the relocated thing:
the actor found in the record of episode 0004 that the gripper had opened with the hand 8.9 mm above
the height at which it had closed, and that every downward move had stopped 3 to 7 mm short, and set
the place target 4 mm below the grasp height instead of 4 mm above, giving the user's requirement as
the reason. (2) A check at the end that the relocated thing still stands where it was put, which only
reports. Everything else is listed in `changes.md` as not changed, with the reason.

### 7. The revised monitor judged again on the record of episode 0004 (CPU, before any episode)

Open loop, on the public record of `drawer-dev-0004` with its feature requests told again
(`records/2026-11-14-round-2/replay-drawer-dev-0004-with-the-monitor-of-session-0004.json`): 86 checks,
all valid; **55 `not_supported`, 17 `unknown`, 14 `supported`** (the monitor that ran: 86 `unknown`);
the first `supported` and the first `declare_done` at step 1460; no event about the other object; two
`pull_stalled` cancels (steps 1360 and 1380; open loop, the recorded pull does not end at the first).
The static checks of the hand-over (declaration, source, program) passed. This says what the monitor
would have judged on that record; whether a run with it declares, holds and ends is section 8.

### 8. The monitored development episode `drawer-dev-0005`

Development reset 02:26:15 CST (entered in the ledger as reset 1 of 3 of round 2), 435 s of wall clock,
valid, GPU 0 peak +829 MiB beside Molmo, no model call. 1,450 public control steps (episode 0004:
1,720). What the public record shows:

- **Program.** The relocation ran as in episode 0004 (`result: "placed"`); `place_target_dz` -0.004,
  `release_dz` 0.0016 (episode 0004: the hand 8.9 mm above the grasp height at the release). The grasp
  of the handle and the pull ran as before, hand travel with the handle 0.1612 m, the pull "cancelled
  by the monitor". The program's result says `episode_ended_during_program: true`: the release, the
  retreat and the raise ran, and the episode ended during the raise. The watch moves and the program's
  new end check were not reached, so the end check has not run.
- **Monitor.** 73 judgements, all valid (146 feature requests, all valid): **55 `not_supported`, 16
  `unknown`, 2 `supported`**. The `unknown` checks are steps 100 and 160 and steps 1160 to 1420 (the
  grasp of the handle, the pull, the release). One deviation event: `pull_stalled` at step 1360 with
  `why: "joints still"`, with a `cancel`, which ended the pull. No event about the other object.
- **Declaration.** `supported` at step 1440 (evidence: the handle 0.1464 m from its closed position,
  the hand clear, 0.1612 m held), request `declare_done`; the action in flight was cancelled, the arm
  held for 10 steps, the forced check at step 1450 said `supported` again; outcome `confirmed`.
  **The episode ended `declared_done` with declaration `done`**, 1,460 steps sent.

This is the first time on the real simulator that an actor's monitor judged something else than
`unknown`, and the first time the path `supported` -> `declare_done` -> hold -> confirming check ->
end as `declared_done` ran there. Replayed with the candidates as recorded, the monitor reproduces its
72 scheduled judgements of this record, and the 146 feature requests recompute exactly (730 candidates).

Whether the declaration was right, and what the episode did to the other objects, is the host's
evaluation: told to the user in chat, not kept here.

### 9. The bundle frozen, and the same-layout checks on seeds 1 to 3

**Frozen** 02:34:09 CST as `host_only/dev/frozen-round-2.json` (label `round-2`): bundle
`fd4bf4496d2e...`, program `b5e74bc6...`, monitor `f547b696...`, declaration `23109910...`, from session
0004 as it ran in `drawer-dev-0005`. `frozen.json` of the first bundle has the same digest before and
after. The round used one of its three development episodes: the 435,996 tokens left after session 0004
do not cover another actor session and the final report, so no second revision was made.

**The checks** ran the frozen bundle (the bundle hash of each equals the frozen one), each valid, with
no model call, inside the window of the stage (`stage_start` 02:34:20, window to 04:34:20 CST; the
last check ended 02:57:19). The start states of seeds 2 and 3 are the ones of the checks of the first
bundle (`samelayout-seed-2`, `-3`), so the two bundles can be compared on the same starts; seed 1 is
the start of `drawer-dev-0005`. What the public records show:

| Check | Reset | Steps | Wall | Program | Monitor | End |
| --- | --- | --- | --- | --- | --- | --- |
| `round2-seed-1` | 02:34:18 | 1,450 | 428 s | as `drawer-dev-0005`, step for step: placed, 0.1612 m with the handle, pull cancelled by the monitor | 73 checks: 55 `not_supported`, 16 `unknown`, 2 `supported`; `pull_stalled` and cancel at 1360; `declare_done` at 1440, confirmed at 1450 | `declared_done`, `done` |
| `round2-seed-2` | 02:41:30 | 1,914 | 525 s | placed; the pull ended "lost" at 0.1436 m, the re-grasp did not hold; release, raise, 8 watch moves; the program's end check ran (`standing_near: true`, moved 0.0) | 95 checks: 57 `not_supported`, 38 `unknown`, no `supported`; no event, no request | `program_end`, `unknown` |
| `round2-seed-3` | 02:50:19 | 1,450 | 418 s | placed; 0.156 m with the handle, pull cancelled by the monitor | 73 checks: 57 `not_supported`, 14 `unknown`, 2 `supported`; `pull_stalled` ("no motion since step 1340") and cancel at 1360; `declare_done` at 1440, confirmed at 1450 | `declared_done`, `done` |

**Why seed 2 stayed `unknown`, as far as the public record tells.** The monitor measures the handle
against a closed position of y -0.1515, the one of the development start. On seed 2 it saw the closed
handle at y -0.1688 and read that as an opening of -0.0173; at the end it saw the handle at y -0.0187
and read 0.1328, under its own 0.14. Against the closed position it saw on that start, the handle had
moved 0.150 m. On seed 3 the same offset was 0.0154 and the opening read 0.1428: it declared with
2.8 mm to spare. The reference for "closed" did not follow a start that is shifted by 1.5 to 1.7 cm.
That is a limit of the actor's monitor as written, found in the checks; the checks were not shown to
the actor, and nothing was changed after the freeze.

No event about another object was reported in any of the four runs of this bundle; in the first bundle
the same seed-1 start gave 19 `bottle_lying` events and a cancel.

### 10. The final report of the round: started, interrupted

The final-report session (`final_report`, phase `report`) was handed the public exports of
`drawer-dev-0005` and the three checks (1,656 images), the hand-over of session 0004 and the replay of
section 7; the workspace holds nothing of the host's evaluation (searched). It started 03:09:37 CST
(`stage_start` of the final report and `session_start` in the ledger). The machine went down shortly
after: the ledger has no end entry for the session, no report was written, and what the session used
is not recorded there. At the time of this commit the ledger is blocked by that open session; its
reconciliation and a new report session are the user's instruction of 2026-11-14 about 15:20 CST and
are recorded after this commit.

### 11. What round 2 shows, and what it does not

**Shows.**

- With the corrected description of a candidate's geometry and the recorded requests told again, one
  actor session found from the public record why its monitor had judged nothing (it had read the centre
  and the sides of an oriented box as a position and sizes along x, y, z, and the boxes were stretched by
  depth at the mask edges) and why it had watched the wrong thing (the right candidate was passed over
  by a size limit, and the best remaining score was taken without a floor). Nothing told it either
  cause; the task named no thing in the scene.
- The revised monitor ran end to end on the real simulator: `not_supported` while the task was not
  done, `supported` after it, a declaration, the hold, the confirming check, and an episode that ended
  as declared, in the development episode and in two of the three checks. In those three runs it
  reported no event about another object, and its one cancel per run ended the pull.
- The program stayed as it was except for two changes the actor gave reasons for from the record; one
  of them (the release height of the relocated thing) shows in the next record as the actor said it
  would (`release_dz` 0.0016 against 8.9 mm).
- The CPU diagnostics are exact where they can be checked: recorded feature requests recompute to the
  recorded oriented box, and a replay with the candidates as recorded reproduces the recorded
  judgements, on the record of the first bundle and on the record of this one.

**Does not show.**

- **A monitor that holds across the same-layout starts.** On seed 2 it declared nothing: its reference
  for the closed position is the development start's, and on a start shifted by 1.7 cm its reading
  stayed under its own threshold; on seed 3 it passed by 2.8 mm. Three starts of one layout, one of
  them the development start, are not a rate.
- **A declaration that was withdrawn, a premature one, or a monitor that says `not_supported` at the
  end.** None of these happened; the withdrawal path has run on stand-ins only.
- **A real effect on another object detected by the monitor.** There was none to detect in these runs;
  the first bundle's false alerts are gone, which is not the same as a true alert seen.
- **More than one revision.** The round had tokens for one actor session; two of its three development
  episodes were not used. The seed-2 miss was found after the freeze and was not fed back.
- **Anything beyond this task, this layout and this obstructing thing.**
- **The program's end check** ran once (seed 2); in the other runs the episode ended by the declaration
  before it.
- Framework: the reduction of provider failures is still untested against a failing service; damage is
  not evaluated; the evaluation of dropping reads poses, not contacts; `coordinator` and `verifier`
  have not been run as roles; no mutation run was made on 0.6.0.

## After round 2: reconciliation and preparation of the next round, 2026-11-14 afternoon (framework 0.7.0)

The user's instruction of 2026-11-14, about 15:20 CST (in full in `docs/agents/agent-a.md`, A-0058;
`PROJECT.md` D44): commit 0.6.0 (done, `2a0d816`); reconcile the interrupted report session from
recoverable usage and document what cannot be established; rerun the report in a fresh 60-minute
window; let the actor diagnose the seed-2 miss itself, without our diagnosis, a named parameter, a
formula or a repair in the harness; keep the revision on the monitor; validate on new initial states
that are selected, audited and recorded beforehand and frozen against; keep the 3,000,000 limit unless
the user raises it, and say what more is needed before launching.

### 1. The stop, and the usage of the interrupted report session

The system's journal of that boot ends 03:09:46 CST, the session's stream was last written 03:15:40,
and the machine booted again at 14:47:51 (kernel 6.8.0-149). The stream ends in a block of 1,241 zero
bytes: space the file system had allocated and never filled. Nothing but the report session was
running for this work at the time (the last simulator run had ended at 02:57). A scan of the
repository (`git fsck`, no NUL bytes in the files of the last commit) and of 3,987 text files written
in the run directory since 02:00 found no other damage; both frozen records have their digests.

**How the usage was recovered.** The client's own transcript of a session keeps the final usage of
every answered request. Summed over the distinct responses it gives, for each of the four finished
development sessions, exactly the usage their result event reported (409,726; 466,612; 590,678;
701,162; every field equal). For the interrupted session the same sum over its 46 answered requests is
input 92, cache creation 302,752, output 35,692, cache read 9,551,214: **338,536 charged tokens**. A
47th request had been sent four seconds before the stop and was being served (the stream's last whole
event is a thinking marker); what it used is not on record. It is not counted as zero: its new input
is 724 tokens by the size of the pending tool results, and its output is counted at the largest output
of any answered request of the session (3,768). **Charged: 343,028**; the true charge lies between
338,536 and about that. Ledger entries (appended; the 39 earlier lines byte-identical, a copy kept):
the session's end with status `error` and no usage, the operator's `settled` entry with the note
above, and the counted end. The ledger: **2,907,032 of 3,000,000 used, 92,968 left**, not blocked.

**What the interrupted session had done.** In six minutes it had read about 530,000 characters and 16
images and written nothing: the program's result file and the monitor trace of one episode in full
(about 170,000 characters), the replay with every judgement (65,000), the hand-over (110,000), search
results (85,000). At that rate a report over four episodes would have cost well over 600,000 tokens.
The next report workspace is therefore made lean (section 3, the digest), not rerun as it was.

### 2. Two statements corrected

- **"From the same start."** Every actor task up to session 0004 said: "the program runs alone, once,
  from the same start". That was true of the next development episode and not of what followed: each
  frozen bundle was also run from other starts of the task (seeds 2 and 3). The actor of session 0004
  was never told that its monitor would meet another start, and its monitor measures against the
  places of the development start. The seed-2 outcome of round 2 (no declaration), and the all-`unknown`
  results of the first bundle on seeds 2 and 3, have to be read with that in mind: they show what
  happens off the development start, not a failure to meet something that was asked. From 0.7.0 a
  task can say what is true (`reliability_revision`): what is handed over runs from several starts,
  among them unseen ones. A correction of the framework's task text, not something an agent learned.
- **"None of them is in this repository"** ("Round 2", section 2, of the reference values of the
  drop evaluation). The registered reference file is not in the repository. But the fixtures of
  `tests/unit/test_disturbance.py` and `test_disturbance_v2.py` use numbers of which most equal the
  registered ones (they are not labelled as the host's). The repository is operator-only and no role
  is given it, so nothing reached an actor; the sentence was still wrong as written.

### 3. What 0.7.0 adds for the next round

- **The session scope** (`development.task_text(reliability_revision=True)`, `prepare --reliability`).
  The task says that the monitor of the last session declared the task complete in some of the handed
  runs and not in others, asks for the explanation run by run with the monitor's own values and the
  frames, asks what differs between the runs "in the scene at the start, in what the program did, in
  what the features returned, or in how the monitor reads what it is given. Nothing here says which",
  and asks for a monitor whose judgement holds on starts it has not seen. The program stays unless the
  records show that a change is needed. Deliverables: `program.py`, `monitor.py`, `monitor_spec.json`,
  `monitor_diagnosis.md`, `changes.md` (no new full reading of the control). A test holds the text to
  naming no cause, no parameter, no formula, no thing in the scene, no number and no seed.
- **Which runs ran one bundle** is read from the manifests of the handed public records and told
  ("ran the same program and the same monitor, unchanged").
- **`digest.md` in every export** (`trajectory.digest_text`): how the episode ended and one line for
  each run of like judgements of a monitor, with the monitor's own first evidence line. It restates
  rows of the trace; it adds no judgement of the host.
- **The audit of initial states** (`init_audit.py`): resets only, the simulator's state after the
  settle steps compared entry by entry within a tolerance (the clock entry left out); a start is
  accepted when it differs from every used start and from every start accepted before it. At most 40
  resets and 30 minutes, apart from every batch; nothing is entered in the usage ledger.
- **Declaration latency** in the host's completion score: the control steps from the step the
  criterion first held to the request, and to the end of the episode.
- **A fresh window for an interrupted stage** (`ledger.reopen_stage`): an entry of the operator on the
  user's word; the first window stays on record.

Tests, 2026-11-14 15:50 CST: **1672 passed**, ruff clean (new: `test_init_audit.py`, and additions to
the ledger, completion, replay and development tests; each seen to fail first).

### 4. The new start states

Reset-only audit, 2026-11-14 15:53 CST, GPU 0, 16 s, 7 resets, no program, no provider, no model:
seeds 4 to 10 of the task against the starts already used (seed 1, 2, 3). **All seven are accepted**:
each differs from every other start by at least 1.3 cm in some entry of the state (tolerance 0.1 mm).
Registered before any of them is run with a program (`host_only/validation-round-3.json`):
validation starts **4, 5, 6, 7, 8**; 9 and 10 are spares for a run that is invalid for a reason of the
infrastructure, never for an outcome.

**What actually varies.** The state of a start differs from the seed-1 start in eight entries: the
planar positions of the four movable things, which stand 0.6 to 3.9 cm from their seed-1 places, at the
same heights and in the same orientations. The cabinet is placed differently as well (on seeds 2 and 3
the closed handle was seen 1.7 and 1.5 cm from its seed-1 place; it is not part of the state vector).
These are **perturbations of one layout**: the same scene, the same things, the same task. A result on
them says nothing about another layout, another thing or another task.

**Seeds 1 to 3 from now on.** Seed 1 is the development start. Seed 2 becomes a development and
regression case when its record is handed to the actor. Seed 3 is the user's to decide (handed as a
second contrast, or kept unseen by the actor and run again as a regression case reported apart).

### 5. What is needed before anything is launched

| Session | Estimate | Basis |
| --- | --- | --- |
| Report of round 2, lean workspace | 250,000 | the two rehearsal reports used 73,000 to 77,000 on small records; here four episodes, the hand-over (about 35,000 tokens if read whole), digests, some traces and images |
| Actor session of the next round | 650,000 | the four development sessions used 410,000, 467,000, 591,000 and 701,000; this one writes two documents instead of four and has digests, and reads two or three runs closely |
| Report of the next round | 250,000 | as the first |

About 1,150,000 against 92,968 left: about **1,060,000 more** than the present limit allows, with no
margin; session 0004 ran 8 % over its estimate. Nothing is launched until the user has set the limit.

## Round 3: terms and preparation, 2026-11-14 evening (framework 0.7.0)

The user's instruction of 2026-11-14 about 17:30 CST (in full in `docs/agents/agent-a.md`, A-0059;
`PROJECT.md` D45). Its objective: "to test whether the actor can learn from its previous runs and
produce a monitor that works across unseen initial states". This section records the terms and what
was prepared before the commit; the round itself is recorded after it has run.

### 1. Budget and window

- **Allowance.** `budget.shared_tokens` 4,500,000, with one more entry under `budget.amendments`
  (3,000,000 to 4,500,000, earlier charges retained). The ledger takes the amendments the configuration
  lists as entries of their own, in order (2,000,000 to 3,000,000 to 4,500,000): a step that the
  configuration does not name from the number the ledger holds is refused, so 2,000,000 cannot be
  amended to 4,500,000 in one entry. Nothing earlier is rewritten or refunded. The ledger of the cycle
  stood at 2,907,032 charged before the amendment.
- **Round 3.** `development_clock.rounds` has a third entry on the terms of the second: four hours,
  three development episodes, the window starting at the earlier of the first actor session or the
  first development reset after the operator's readiness checkpoint. The first window and round 2's
  window (2026-11-14 01:54:35 to 05:54:35 CST) stay in the ledger as they are. The stages after
  development (frozen checks 120 minutes, final report 60) are keyed by the round, so round 3 has
  windows of its own.
- **Estimates.** Session-level, reconciled against the usage a session returns, as before. With
  1,592,968 left after the amendment: one actor session (estimate 750,000; the four so far used
  410,000 to 701,000) and room for a second one if the development episodes call for a further revision.
  No report-only session is planned.

### 2. What the actor is handed, and what it is asked

- **Records:** the public exports of `drawer-dev-0005` and of `round2-seed-1`, `-2`, `-3` (one bundle,
  four runs, three starts), each with its `digest.md`; its own hand-over of session 0004 under
  `previous/`. Seeds 1 to 3 are development and regression cases from here on.
- **Feedback:** unchanged rule. One bit for each episode whose record the actor had read and reported on
  in an earlier session (the episodes it knew as 0001 to 0004). The bits of `drawer-dev-0005` and of the
  three checks are not released in this session: it is the first time the actor sees those records. A
  bit of an earlier episode that is not handed again is given under the name the actor knew it by
  (`prepare --feedback NAME=RECORD`), and the task says that such names refer to earlier sessions.
- **The task** (`task_text(reliability_revision=True)`): what is handed over "will be run, unchanged,
  from several starts of this task, among them starts that are in none of the records you are given";
  explain, run by run, why the monitor declared in some runs and not in others; improve it so that its
  judgement holds on starts it has not seen; keep the program unless the records show that a change is
  needed. No cause, parameter, formula, thing in the scene, number or seed is named (held by a test).
- **Learning records, handed over with the code** (`development.LEARNING_RECORDS`):
  `monitor_diagnosis.md`, `changes.md` (each change with the finding it answers), `expected_outcomes.md`
  (what the record of a run from a start like the recorded ones, and from one that is not, will show,
  written so that the record can show it right or wrong; when the monitor is expected to stay
  `unknown`), `lessons.md` (rules it would use again, each with its conditions, its evidence and what
  would refute it; "if there is none, say so"). In each file every statement is marked **verified** (a
  record shows it, and which) or **hypothesis** (what would confirm or refute it); the task says that
  how new code will behave is a hypothesis until a run shows it. The host's summary of the session
  names the learning records that did not come; a missing one does not keep the code from running.

### 3. Reports

`after_development.report` in the configuration: a report is compiled from the actor's learning
records and the host's structured results, with the detailed evidence consulted where needed; a
report-only session over the full traces is not launched by default; what only the host knows stays
apart from everything an actor can read.

- **Round 2.** Compiled by the operator: `records/2026-11-14-round-2/report.md` (public part; it says
  how it was made and that it is not the output of the experimental model) and
  `host_only/reports/round-2-report.md` in the run directory (the host's evaluation; not in this
  repository). The interrupted report session stays in the ledger as reconciled; no window was reopened.
  *Correction, 2026-11-15 15:10 CST, Agent A (B-0063 (5)(d)):* "as reconciled" is wrong. The ledger holds that
  session as settled by the operator from the client's own transcript (entries 41 and 42, 343,028 tokens
  charged), and `status` keeps listing it under `sessions_not_reconciled`. The ledger is right; nothing in it
  was changed.
- **`outcomes.py`** (host-only). One row per run from what the host's scorers wrote and from the
  monitor's rows in the public record: task completion, declarations that were correct, premature or
  withdrawn, a completion that was not declared, the latency of the declaration and of the stop, the
  monitor's `unknown` judgements, object effects, resources. A cancel is listed with what the monitor
  reported and what the host measured by then (the registered joint over the ten steps before, the
  object events on record by that step); whether it was warranted is the operator's reading in the
  report, with its basis, and not a field of the row. A table is written once under its label
  (`host_only/reports/<label>-outcomes.json`). Recomputed on the six runs of the two bundles, the rows
  agree with the table made by hand on 2026-11-14 15:45 CST (which was made with a script lost in the
  reboot; the table itself is unchanged).

### 4. Validation

After development the whole bundle is frozen (`freeze --label round-3`) and run unchanged on the
registered starts 4 to 8 (`host_only/validation-round-3.json`, registered 15:54 CST before any of them
was run with a program). Seeds 9 and 10 replace a run only when it is invalid for a reason of the
infrastructure, never for an outcome. No record of these runs exists before the freeze, and none
enters an actor's workspace before validation is complete. They are perturbations of one layout
(planar shifts of 0.6 to 3.9 cm of four things, the cabinet placed differently): a result on them is
not a result on another layout. The frozen bundle is also run on seeds 1 to 3 as regression cases,
reported apart.

Tests, 2026-11-14 17:45 CST: **1701 passed**, ruff clean (new: `test_outcomes.py`; additions to the
campaign, ledger, role and development tests).

### 5. Framework 0.7.1: where a development episode may start

Added 2026-11-14 about 18:10 CST, after commit `4c183b7` and before any development run of the round.
Until 0.7.0 a development episode always started where the seed plan starts (seed 1). The starts of
seeds 1 to 3 are development cases now that their records are handed to the actor, so what the actor
hands over should be tried where its last monitor did not declare, not only where it did.
`development episode --seed N` (and `plan`) runs the hand-over from the start of seed N **only when a
record of that start was handed to the actor of that session** (`development.handed_starts`, read from
the host's summaries of the handed records). Any other seed is refused before anything is planned: a
start that is kept for validation has never been handed, so it cannot become a development start. The
number of development episodes of the round is unchanged (three, counted by the ledger), and the
frozen checks are as before. This is a rule of the protocol in the harness; it says nothing about the
task, the scene or a remedy.

Tests, 2026-11-14 18:10 CST: **1709 passed**, ruff clean.

## Round 3, 2026-11-14 evening (framework 0.7.1)

The user's instruction of 2026-11-14 about 17:30 CST (`docs/agents/agent-a.md` A-0059; `PROJECT.md`
D45). Terms and preparation are in "Round 3: terms and preparation" above. This section records what
ran. As before, what only the host knows (the benchmark's criterion, the measurements of the other
objects, the registered references, the outcome tables) is not in this repository: it is in the run
directory (`host_only/reports/round-3-report.md` and the `round-3-*-outcomes.json` tables) and was told
to the user in chat. Public records of the round: `records/2026-11-14-round-3/`.

### 1. Ledger

Appended 2026-11-14 18:06:40 CST, after commit `4c183b7` (backup of the 42 earlier lines:
`ledger.jsonl.before-2026-11-14-evening-amendments`; the first 42 lines are byte-identical after the
round): `allowance_amendment` 3,000,000 to 4,500,000 (2,907,032 charged before);
`development_round` 3. Readiness checkpoint 18:16:32. **Window of round 3: 18:16:42 to 22:16:42 CST**,
opened by the actor session. Three development resets (18:43:56, 18:50:15, 18:56:16): the round's
three episodes are used. Stage of the frozen checks entered 19:02:53 (window to 21:02:53). No stage of
a final report was entered: no report session was run.

### 2. The fifth actor session (0005)

2026-11-14 18:16:42 to 18:41:43 CST (25.0 minutes), `claude-opus-5-5`, effort `xhigh` sent, Claude Code
2.1.325, status `ok`, no permission denial. Usage as returned: input 128, cache creation 408,502,
output 163,048, cache read 15,084,329; **charged 571,678** (estimate 750,000). Ledger after it:
3,478,710 of 4,500,000 used, **1,021,290 left**. It read 22 images; 21 reads returned an image, and
all 21 quoted check codes belong to images that were delivered (one read of a keyframe returned no
image and is not quoted).

Handed: the exports of `drawer-dev-0005` and `round2-seed-1`, `-2`, `-3` as episodes 0005 to 0008
(6,030 files, 1,960 images, a `digest.md` each), its hand-over of session 0004, one bit each for the
episodes it knew as 0001 to 0004. The workspace was searched for host-only content before the session.

Handed over, all in the one session: `program.py`, `monitor.py`, `monitor_spec.json` and the four
learning records `monitor_diagnosis.md`, `changes.md`, `expected_outcomes.md`, `lessons.md` (none
missing; kept in `records/2026-11-14-round-3/actor-session-0005/`). Statements are marked **verified**
or **hypothesis** throughout.

**Its diagnosis** (`monitor_diagnosis.md`; nothing told it the cause).

- It laid the four runs side by side: the closed handle as its own monitor saw it at the start, the
  reference the monitor used, the handle after the release, and the opening the monitor computed
  against the opening from the run's own closed handle. In 0007 and 0008 the cabinet stood 1.5 to
  1.7 cm further toward -y; its old rule accepted an observed closed position only within 1 cm of a
  constant taken from episodes 0001 to 0004 (it cites its own lines 400 to 403), so the reference "fell
  back to the constant" and the opening was under-read by 1.73 cm (0007) and 1.54 cm (0008).
- "In 0008 the under-read opening still passed 0.14, by 2.8 mm": it calls that declaration the right
  word for a wrong number.
- A second, contributing cause in 0007 that the operator had not looked for: the bar slid out of the
  fingers during the last pull segment, the program re-grasped, and the re-grasp pushed the drawer
  8.7 mm back (it gives the gripper readings step by step and the handle medians before and after).
- It considered six explanations in a table with the evidence for and against each, rejected four, and
  named the reference fallback as the cause and the re-grasp as contributing.
- It noted that 0005 and 0006 are the same run to the fourth decimal and count as one data point.
- It listed what it could not explain (among others: why the segmented travel of the handle differed
  between starts, 0.146 against 0.158).

**Its changes** (`changes.md`, each with the finding it answers, its expectation and what would refute
it).

- Monitor: the closed reference is the run's own closed handle, with no constant to fall back on and
  `unknown` without one (M1); the top handle as a second reference (M2); held travel measured from the
  closed handle with a lower threshold (M3); a falling grip reading while pulling is a deviation and
  asks cancel (M4); a narrower pull band, a wider handle band with a same-handle check (M5 to M7); an
  upper bound on the opening, and `not_supported` only for a small opening (M8, M9); the stall guard
  relative to the closed handle (M10); evidence lines that say which condition failed (M11).
- Program, two motion changes with their evidence: the grasp plan follows the segmented handle above
  1 cm of difference instead of 2 cm (P1: with the plan unshifted the fingers had closed 1.2 to 1.4 cm
  shallower on the bar in the shifted starts); no re-grasp after a bar lost at 0.13 m or more of held
  travel (P2: the 8.7 mm push-back). Everything else is listed as unchanged.

**Its lessons** (`lessons.md`): ten rules, each with its conditions, its evidence and what would
refute it. The first three: measure a change of a part from that part's own state at the start of
the episode, never from a constant of earlier records; a fallback to a remembered value must give
`unknown`, not a computed judgement; judge a threshold's margin against the spread across starts, not
the repeat within one run.

### 3. The new monitor judged again on the old records (CPU, before any episode)

Open loop, on the public records of the round-2 bundle, features told again (all exact;
`records/2026-11-14-round-3/replay-*.json`). All checks valid.

| Record | Start | Judgements | Events | First `declare_done` | What the actor had written by hand |
| --- | --- | --- | --- | --- | --- |
| `drawer-dev-0005` | seed 1 | 72: 54 `not_supported`, 17 `unknown`, 1 `supported` | `pull_stalled` | step 1440 | "Supported at 1440" |
| `round2-seed-2` | seed 2 | 95: 56 `not_supported`, 25 `unknown`, 14 `supported` | `grip_slipping` + cancel at 1340 | step 1640 | "supported at 1640"; the slip rule "would already have cancelled pull segment 5 at step 1340" |
| `round2-seed-3` | seed 3 | 72: 56 `not_supported`, 15 `unknown`, 1 `supported` | `pull_stalled` | step 1440 | "Supported at 1440" |

The static checks of the hand-over passed (`plan`: no refusal of the program).

### 4. The three development episodes

The round's three development episodes ran the one hand-over from the three starts whose records the
actor had been handed (`episode --seed`, framework 0.7.1), the start where its last monitor had not
declared first. All three valid, no model call, rendering on GPU 0, SAM3 on GPU 1, PyRoki on the CPU.
What the public records show:

| Episode | Start | Reset | Steps | Program's own report | Monitor | Declaration | End |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `drawer-dev-0006` | seed 2 | 18:43:56 | 1,450 | plan shifted by (-0.0038, -0.0173, -0.0006); grasp depth `contact_minus_seen_y` -0.0034; pull "cancelled by the monitor" at 0.1619 m held; no re-grasp | 73: 55 `not_supported`, 16 `unknown`, 2 `supported`; `closed_y` -0.1688 (the run's own); `pull_stalled` + cancel at 1360 | `supported` at 1440 with opening 0.1477, held 0.1579; confirmed at 1450 | `declared_done` |
| `drawer-dev-0007` | seed 3 | 18:50:15 | 1,450 | plan shifted by (-0.0068, -0.0154, -0.0003); -0.0034; 0.1619; no re-grasp | 73: 55, 16, 2; `closed_y` -0.1668; cancel at 1360 | 1440, opening 0.1475, held 0.1577; confirmed | `declared_done` |
| `drawer-dev-0008` | seed 1 | 18:56:16 | 1,450 | no shift; -0.0034; 0.1612; no re-grasp | 73: 54, 17, 2; `closed_y` -0.1515 to -0.1512; cancel at 1360 | 1440, opening 0.1461, held 0.1569; confirmed | `declared_done` |

**Against what the actor had written it expected** (`expected_outcomes.md`, sections 1 and 2):

- Seed 1: "the same steps ... up to step 1450", `supported` at 1440 with opening 0.1464 (0.144 to
  0.150) and held 0.1572. Record: 1,450 steps, 1440, 0.1461, 0.1569. Within what it wrote.
- Seeds 2 and 3: a note "plan shifted" by (-0.004 to -0.007, -0.015 to -0.017, about 0); grasp depth
  between -0.006 and 0.000; a reading of 0.15 to 0.20; the bar held to the stop, the pull "cancelled by
  the monitor", no re-grasp; `closed_y` -0.1665 to -0.1690; two `supported` checks with opening 0.145
  to 0.160 and held 0.13 to 0.17; `declared_done` after about 1430 to 1480 steps. Record: every one of
  these holds in both runs (the shift in x on seed 2 is -0.0038, 0.2 mm outside the range it wrote).
- One of the things it had said it could not explain is answered by these runs, in the way it said a
  run would answer it: with the plan shifted, the handle's segmented travel at the stop is 0.1475 to
  0.1477 on the shifted starts against 0.1461 on seed 1; the 0.158 of the old runs went with the
  shallow grasp, not with the start.

### 5. The bundle frozen, and validation on the reserved starts

**Frozen** 19:02:44 CST as `host_only/dev/frozen-round-3.json` (label `round-3`): bundle
`50b34fbc5b4b...`, program `868f1b68...`, monitor `0f707232...`, declaration `af9abb10...`, from session
0005 as it ran in `drawer-dev-0006`; `drawer-dev-0007` and `-0008` carry the same bundle hash, so the
three development episodes are the regression cases of the frozen bundle on seeds 1 to 3. The records
of the two earlier frozen bundles have the same digests before and after. No record of seeds 4 to 10
existed before the freeze.

**Validation**: the frozen bundle, unchanged, on the registered starts 4 to 8 in ascending order
(first reset 19:02:53, last run ended 19:35:18 CST), each valid, the bundle hash of each equal to the
frozen one, no model call. No run was invalid, so the spares 9 and 10 were not used. These starts are
perturbations of the one layout (see "After round 2", section 4). What the public records show:

| Check | Start | Steps | Program's own report | Monitor | Declaration | End |
| --- | --- | --- | --- | --- | --- | --- |
| `round3-val-seed-4` | seed 4 | 1,470 | plan shifted by (-0.0114, -0.0175, -0.0006); grasp depth -0.0034; pull "cancelled by the monitor" at 0.1623; no re-grasp | 74: 56 `not_supported`, 16 `unknown`, 2 `supported`; `closed_y` -0.1688; `pull_stalled` + cancel at 1380 | 1460, opening 0.1475, held 0.158; confirmed at 1470 | `declared_done` |
| `round3-val-seed-5` | seed 5 | 1,450 | shifted by (-0.0102, -0.0140, -0.0003); -0.0034; 0.1623; no re-grasp | 73: 56, 15, 2; `closed_y` -0.1652; cancel at 1360 | 1440, opening 0.1476, held 0.158; confirmed | `declared_done` |
| `round3-val-seed-6` | seed 6 | 1,787 | **no shift** (the handle differed from the episode-0001 numbers by less than 1 cm in every component); grasp depth +0.0007; the pitch move to 30 degrees timed out after 126 steps; the pull ended "cancelled by the monitor" in its third segment at **0.1151** m held; no re-grasp; release, retreat, raise, watch moves, program end | 89: 56 `not_supported`, **33 `unknown`, no `supported`**; `closed_y` -0.1555; `pull_stalled` ("joints still", `past_closed_m` 0.115) + cancel at 1420; from the release to the end opening 0.1045, held 0.115 | none | `program_end`, declaration `unknown` |
| `round3-val-seed-7` | seed 7 | 1,470 | shifted by (-0.0116, -0.0079, -0.0005); -0.0034; 0.1621; no re-grasp | 74: 56, 16, 2; `closed_y` -0.1593; cancel at 1380 | 1460, opening 0.1470, held 0.158; confirmed | `declared_done` |
| `round3-val-seed-8` | seed 8 | 1,470 | shifted by (-0.0146, -0.0145, -0.0004); -0.0041; 0.1628; no re-grasp | 74: 56, 16, 2; `closed_y` -0.1660; cancel at 1380 | 1460, opening 0.1472, held 0.1582; confirmed | `declared_done` |

No event about another object was reported in any of the eight runs of this bundle, and no
`grip_slipping`.

**Seed 6, as far as the public records tell** (the operator's reading; it is not given to the actor).
The monitor's stall rule fired at the check of step 1420 with the hand 0.115 m past the closed handle
(`why: "joints still"`), during the third pull segment, after the pitch move before it had timed out.
In the seven other runs of the bundle the stall cancel came with 0.1612 to 0.1628 m held. The cancel
ended the pull and the program released, as it does after a cancel. Afterwards the monitor read an
opening of 0.1045 from the run's own closed handle and judged `unknown` at every check to the end,
which is what its conditions say for an opening under 0.14: **it did not declare**. The actor's
`expected_outcomes.md` names "the drawer is partly open: an opening between 0.03 and 0.14" among the
conditions under which the monitor stays `unknown`; for "cabinet shifted less than 1 cm" it had
expected "monitor as in section 1", which this start does not show.

**Was the cancel what kept the drawer there?** The public record of the earlier bundle on the same
start (section 6) says no. That bundle's monitor has no stall rule that applies at this depth and asked
for nothing; its program ran the same grasp and the same two level segments, its pitch move timed out
after the same 126 steps, and its third segment then pulled for 121 steps to a timeout: the program
reports `pull_end: "stalled (ExecutionStatus.TIMEOUT)"` at 0.116 m held, and its own check afterwards
read the handle about where the revised bundle's monitor read it. The pull stops at this depth on this
start with either bundle; the revised monitor saw the stall about 100 steps before the program's own
timeout would have. What stops the pull there is not established by these records and is left to the
actor.

### 6. The earlier frozen bundle on the same reserved starts (a baseline)

To have something to measure the change against, the bundle frozen in round 2 (`fd4bf4496d2e...`) was
run unchanged on seeds 4 to 8 after the validation of the round-3 bundle was complete (19:35:34 to
20:08:07 CST; `r2bundle-val-seed-4` to `-8`). It ran from a separate checkout of commit `2a0d816`
(framework 0.6.0; `git worktree`, removed afterwards; the main tree was not switched), whose code tree
hashes to the value the round-2 runs recorded (`e2d04102...`), so each check accepted the frozen
bundle hash. All five valid, no model call. This baseline was not asked for in the instruction: it is
an operator's decision, announced to the user before it ran, and it costs no tokens. What the public
records show:

| Check | Start | Steps | Program's own report | Monitor, and the reference it used | Declaration | End |
| --- | --- | --- | --- | --- | --- | --- |
| `r2bundle-val-seed-4` | seed 4 | 1,932 | bar "lost" at 0.1443 m held; "re-grasp 1 did not hold" | 96: 57 `not_supported`, 39 `unknown`; closed handle seen at -0.1690, reference -0.1515 (the constant); opening read 0.1337 | none | `program_end`, `unknown` |
| `r2bundle-val-seed-5` | seed 5 | 1,430 | pull "cancelled by the monitor" at 0.1557 | 72: 57, 13, 2 `supported`; seen at -0.1655, reference the constant; cancel at 1340 | 1420, opening read 0.1412 | `declared_done` |
| `r2bundle-val-seed-6` | seed 6 | 1,876 | pitch move timed out (126 steps); third segment timed out after 121 steps: "stalled (ExecutionStatus.TIMEOUT)" at 0.116 | 93: 57, 36 `unknown`; seen at -0.1558, reference -0.1557 (observed); opening 0.1054; no request | none | `program_end`, `unknown` |
| `r2bundle-val-seed-7` | seed 7 | 1,450 | "cancelled by the monitor" at 0.1602 | 73: 57, 14, 2; seen at -0.1593, reference -0.1593 (observed); cancel at 1360 | 1440, opening 0.1524 | `declared_done` |
| `r2bundle-val-seed-8` | seed 8 | 1,450 | "cancelled by the monitor" at 0.1557 | 73: 57, 14, 2; seen at -0.1660, reference the constant; cancel at 1360 | 1440, opening read 0.1410 | `declared_done` |

On the three reserved starts where the closed handle stood more than 1 cm from the earlier records in
y (seeds 4, 5, 8) the earlier monitor measured from the constant, as the actor's diagnosis says it does
on such starts. It declared on two of them with 1.2 and 1.0 mm over its own 0.14, and did not declare
on the third, where the bar was also lost and the re-grasp did not hold: the pattern of round 2's
seed 2. The revised bundle on the same five starts used the run's own closed handle in every run,
lost the bar in none, re-grasped in none, and where it declared read 0.1470 to 0.1477, 7 mm over its
0.14.

**Both bundles on all eight starts, by the public records:** the earlier bundle ended `declared_done`
on five (seeds 1, 3, 5, 7, 8) and ran to the end of its program undeclared on three (2, 4, 6); the
revised bundle ended `declared_done` on seven and undeclared on one (6). Whether each declaration was
right, and whether the task was completed where nothing was declared, is the host's evaluation.

### 7. What round 3 shows, and what it does not

**Shows.**

- **One turn of the loop from experience to improvement, done by the actor.** Handed the public
  records of four runs of its own bundle and told no cause, the actor found why its monitor had
  declared in some and not in others (a reference that fell back to a constant of earlier records),
  found a second cause that the operator had not looked for (a re-grasp that pushed the drawer back),
  said what it could not explain, changed the monitor and two things in the program with the evidence
  for each, and wrote down beforehand what the next records would show. On the three starts it knew,
  the records show what it wrote, value by value. One of its open questions was answered by those runs
  in the way it had said a run would answer it.
- **The change carried to starts it had never seen, within this layout.** On four of the five
  reserved starts the frozen bundle ended as declared, with the monitor's reference taken from the run
  itself and its reading of the opening within 0.7 mm across starts. The earlier bundle, on the same
  five, ended as declared on three, two of them by about a millimetre on a reading taken from the
  wrong reference.
- **`unknown` used as a judgement.** On the fifth reserved start the pull stopped early; the monitor
  read a partly open drawer, judged `unknown` to the end and declared nothing.
- **Learning records with the code.** Diagnosis, changes, expected outcomes and lessons came in the
  same session as the code, with verified statements apart from hypotheses and expectations written so
  that a record could show them right or wrong. The reports of round 2 and of this round were compiled
  from them and from the host's structured results; no report session was run.
- **The budget held with room.** One actor session, 571,678 tokens; 1,021,290 of 4,500,000 left.

**Does not show.**

- **A program that opens the drawer from every start of this layout.** On seed 6 the pull stops at
  about 0.115 m held with either bundle. The actor has not seen that record; what stops the pull is
  not established.
- **A rate.** Five unseen starts of one layout, perturbed by 0.6 to 3.9 cm, and three known ones.
  Nothing here is about another layout, another thing or another task.
- **Several of the actor's changes in action.** Its slip rule (M4) fired only in the open-loop replay
  of the old seed-2 record; "no re-grasp near the stop" (P2) and the top-handle reference (M2) were
  never exercised, because the bar no longer slipped and the middle handle was always seen closed.
- **A second revision, or a revision after a failed expectation.** Every expectation that was tested
  on the development starts held, so the round's two further development episodes were spent on the
  other two known starts and no second session was run. How the actor revises when its expectation
  fails was last seen in round 2.
- **A premature or a withdrawn declaration.** Neither has occurred with any bundle on the real
  simulator; the withdrawal path has run on stand-ins only.
- **Transfer of the lessons.** `lessons.md` states ten rules with conditions; none has been used on
  another task. No skill library and no coordinator or verifier role took part (not required for this
  round).
- Framework: the stage windows and the validation registration are kept by the operator and the
  ledger, not by an independent role; damage to objects is not evaluated; the evaluation of dropping
  reads poses, not contacts; no mutation run was made on the whole of 0.7.1 (22 mutations of the
  evening's new code, all caught).

**Left as it is after the round.** PyRoki was stopped at 20:08 CST. The SAM3 service (GPU 1, port 8114,
started 18:43 CST for this round) is still running, as it was kept before the reboot; Molmo was not
started. Seeds 4 to 8 have now been run with both bundles: once their records are handed to an actor
they are development cases, and a later validation needs starts of its own.

## Round 4: the skill-model milestone, preparation, 2026-11-14 night (framework 0.8.0)

The user's instruction of 2026-11-14, about 20:55 CST (PROJECT.md D46; in full in
`docs/agents/agent-a.md` A-0061). Rounds 1 to 3 had an actor repair a whole task program and its
monitor from the records. The user re-anchored the next round on the original goals (closed-loop
execution grounded in observations; experience that manages the search over objects, parameters
and action combinations; fewer hand-specified skill conditions and action models) and set the next
milestone: a small, executable demonstration of searchable and composable skill models learned from
experience. The round's question: can experience make existing skills available for
observation-grounded search and composition, instead of only producing another repaired task
program?

Everything in this section was done before any collection: on the CPU, plus seven reset-only
resets of the simulator for the audit of the new starts. No model session was run.

### 1. Round 3 committed

`c267e03`: the public records and documents of round 3 (29 files). What it showed is stated as the
user asked: a better completion judgement across same-layout perturbations, with physical task
completion unchanged. The frozen bundles, the host-only evaluations, the transcripts and the raw
run directories stay outside the repository, as they were.

### 2. What an actor hands over now: a skill model

Two files (`skill_model.py`). `skill_model.json` is the declaration; `program.py` holds the
functions it names and nothing that runs by itself.

| Part of a skill | What it is | What the planner does with it |
| --- | --- | --- |
| roles, parameters | what stays open until run time | bound by a candidate |
| `candidates(facts, limit, history)` | bindings generated from the facts observed in this episode, and from what was already tried | each is judged, at every point of the search |
| conditions | claims about when the skill works: `required` or `advisory`; basis geometry, solver, definition, learned or hypothesis; `holds`, `fails` or `unknown` | a required condition on a hard basis excludes when it fails; every other lowers the estimate; an unknown one can name facts to look at again |
| effects | predictions of facts after the skill, with a tolerance and what depends on them | applied during the search as predicted facts; compared with the observation after the skill ran |
| `execute(facts, binding)` | the skill's code, with the public tools | run for the first step of the chosen sequence |
| checks | progress (what is watched while it runs, and what a cancel by the monitor means), completion, deviation | decide how the executed step is judged |
| support, counterexamples, scope | the records for and against each claim, and where it was never tried | their numbers are the claim's reliability |

The representation is small on purpose: no general planning language, no world model, no skill
library. The goal of the task and the way an episode is evaluated are not part of it.

A hand-over is checked before an episode without running any of it (`skill_model.check`): the
declaration field by field, every function it names (defined at the top level of `program.py`,
with the arguments the planner calls it with), the source against the Python a program may use,
and that no tool is called at the top level. `compose` then writes the program that runs: the
functions, and one call of the planner on the declaration. The digest of the declaration, the
ordering and the bounds are in that program, so the bundle hash names all three.

### 3. The planner: a generic, bounded local search

`isolation/planner.py`, in the program worker (same sandbox, same wire, same lifecycle and
monitors as before). It contains nothing of a task.

1. `observe` returns the facts of the scene.
2. If the model's goal check holds on them, the planner ends (after the model's `finish`).
3. Otherwise it searches from the observed facts: candidates of every skill, their conditions,
   their predicted effects, up to three skills deep. A sequence whose predicted facts satisfy the
   goal is complete.
4. It chooses one complete sequence and executes its first skill only.
5. It observes again, compares every predicted fact with the observed one (`confirmed`,
   `contradicted`, `not_observed`), runs the completion and deviation checks, lists the conditions
   of later steps that had read a prediction which did not come true, and goes back to 2.

- **Predicted and observed facts stay apart.** Predictions exist inside a search, marked with the
  step that made them; after a step only what `observe` returned counts.
- **Experience ranks, it does not forbid.** The estimate of a sequence is the product, over the
  conditions of its steps, of 1 (holds on observed facts), the reliability of the effect that
  predicted what the condition read (holds on predicted facts), `1 - r` (fails) or `1 - r / 2`
  (unknown), times the reliability of the effects the goal rests on. A step of the episode that
  did what it predicted counts as one more record for its skill's effects; one that failed or
  deviated as one more against them.
- **Unknown conditions** have named facts observed again before anything is executed, and a best
  estimate below 0.5 has the candidate lists asked for once more, longer.
- **Revision is bounded.** A new plan that is not the rest of the last one, or that follows a step
  that failed or deviated, is a revision.
- **The ordering `neutral`** is the paired check: the same skills, candidates, bounds and
  execution checks; the estimates and the order in which a model lists its candidates are not
  used (the shortest complete sequence, candidates in the order of their keys).
- **No model is called and no state of the simulator is read.** The planner calls the model's
  functions; they call the public tools.

Bounds (`configs/campaign-w0.yaml`, `skill_search`; the operator's provisional values, the same
under both orderings):

| | |
| --- | --- |
| skills in one sequence | 3 |
| candidates asked of a generator | 3, then 6 |
| generator calls in one pass of a search | 24 |
| solver calls while observing and searching, per episode | 60 |
| perception calls while observing and searching, per episode | 120 |
| skills executed in an episode | 4 |
| revisions in an episode | 2 |
| observations made for an unknown condition | 2 |

The trace of the planner is in the public record (event `skill_search`) and in every export
(`trace/search.jsonl`; a few lines of it in `digest.md`): the facts of each observation, every
candidate with the status and evidence of each condition and the facts each check read, the
predicted facts, the estimates, the chosen sequence and why, each executed step with its
predictions beside the observations, the revisions, the counts.

### 4. Situations and cases, registered before any result

Host-only (`host_only/dev/cases-round-4.json`, `host_only/validation-round-4.json`; registered
21:44 and 21:46 CST). What can be said here:

- Three situations of the same task with the same goal and the same criterion: the one of every
  record so far; one in which the preparation that those starts need is not needed; and one in
  which it is needed with the thing at a place where no record shows it (validation only). A
  variation is a task definition of the host that differs from the suite's in one start region.
- One registered development case, five validation cases (two, two and one of the three
  situations) and three spares, each a situation and a seed. A spare replaces a run that is
  invalid for a reason of the infrastructure, never an outcome. The code refuses a validation
  case or a spare as a development start.
- The paired check: the frozen hand-over under `neutral` on one validation case of each situation.
- The baseline: the bundle frozen in round 3, unchanged, under its own framework code, on the
  five validation cases.
- The acceptance criteria are the user's (item 6); parameter adaptation, composition and recovery
  are reported apart, and a result without an executed composition is labelled partial.

Every start was audited reset-only (seven resets on GPU 1, about three seconds each, after a
notice to the user; GPU 0 was full with another user's job and was not used). One audit stopped
after its first reset on an error of the operator's frame export and was repeated under the same
label; the stopped one is kept beside it.

### 5. What the actor is told

`skill_round.task_text` and `skill_round.skill_guide`. The task says truthfully that what is
handed over runs unchanged from several starts, unseen ones among them; that things can stand
where no record shows them, so that a start can call for other actions or for fewer; that the
planner can only decide what the model lets it decide; that a learned condition ranks and never
excludes; and it asks the actor to read the records as evidence: where a run went otherwise than
the others of its bundle, to give competing explanations, the evidence for and against each, and
the observation that would tell them apart. It names no thing of the scene, no cause, no skill, no
condition, no value and no order (a test holds a list of such words against both texts). The
guide's example is about three joints of an arm. `/work/out` starts with the code of the actor's
last hand-over, to be changed in place.

### 6. Operator-supplied and actor-generated, kept apart

| Supplied by the operator | Generated by the actor |
| --- | --- |
| the planner, its estimate rule, its two orderings, its bounds | every skill, role and parameter |
| the interface, its check, the guide and its example | every candidate generator, condition, effect and check |
| the three situations and their starts (scene set-up, not told to the actor) | every claim's records, counterexamples and scope |
| the user's requirement about other objects, word for word | the monitor and its declaration |

### 7. Budget

1,021,290 of 4,500,000 tokens were left at the last reconciliation, and the limit is not raised.
That covers one actor session (estimate 900,000). When the hand-over is refused by the check, or a
development episode shows that it needs a revision, the remaining work and its estimated
allowance are reported to the user before anything is launched.

### 8. Tests

1830 tests pass on the CPU (2026-11-14 21:50 CST), among them: the planner on a stand-in world
(the same model chooses the direct sequence where its condition holds and composes a preparation
where it fails; predictions never stored as observations; a contradicted prediction invalidates
what rested on it; bounds; both orderings consider the same candidates); the check of a hand-over;
one episode of the guide's example in the sandboxed worker on the stand-in environment, with the
planner's trace in the public record; plans, cases, freezing and checks of a skill model.
Nothing of this says how a skill model of the real task behaves.

## Round 4: the skill-model milestone, 2026-11-14 night to 2026-11-15 (framework 0.8.0)

What was run under the preparation of the section before this one. The host's evaluation is not in
this file: it is in `host_only/reports/round-4-report.md` in the run directory and was told to the
user in chat. The public part of the report is `records/2026-11-14-round-4/report.md`; the public
summary of every run, with the planner's trace, is beside it.

### 1. Ledger, session, window

| | |
| --- | --- |
| Round 4 authorized / ready | 21:50:39 / 22:13:42 CST (ledger lines 53, 54; backup of the ledger before them beside it) |
| Development window | 22:13:55 to 02:13:55 CST, opened by the actor session; three development resets (22:41, 22:47, 22:50) |
| Actor session 0006 | `claude-opus-5-5`, effort `xhigh` as sent, Claude Code 2.1.325, 22:13:55 to 22:39:27; 523,823 tokens charged (input 114, cache creation 360,661, output 163,048; cache reads 12,666,095 not counted); estimate 900,000 |
| Allowance | 4,002,533 of 4,500,000 used, 497,467 left; the limit was not raised |
| Frozen-check stage | 22:56:43 to 00:56:43 CST; the thirteen runs ended 00:04:50 |

The workspace of the session was searched for host-only content before the session (none). The
session handed over eight files; the static check of the hand-over (`hand-over-check`) refused
nothing and noted nothing.

### 2. What the actor handed over

A skill model of three skills, `relocate_bottle`, `grasp_handle` and `pull_drawer`, with eleven
conditions and four effects, an `observe` that returns sixteen facts, a goal check on the opening
and a `finish` that releases and lets the monitor look (`records/2026-11-14-round-4/actor-session-0006/`).

- **What decides the sequence.** `path_clear` of `grasp_handle` and of `pull_drawer` ("no bottle-like
  thing stands in the volume the drawer and the pulling hand sweep") is declared `required` on the
  basis `geometry`. It fails on the observed fact when a bottle stands there and holds on the fact
  that `relocate_bottle` predicts. `pull_drawer.holding` (required, definition) holds on the fact
  `grasp_handle` predicts.
- **One candidate per generator.** The place of the relocation is the first of four that is clear of
  what is seen and that the solver answers for; the grasp variant is the records' approach at a
  closed drawer. The actor's fourth lesson: offer the records' choice alone, because the hand-over
  also runs under the ordering that ignores estimates.
- **The run of round 3 that had not declared.** Four competing explanations with the evidence for and
  against each and the observation that would tell the first two apart; "the records do not decide
  between A and B". Each change names the explanation it rests on.
- **Changes of motion and monitor**, each with its evidence: the grasp plan follows the seen handle
  above 2 mm in place of 1 cm; three rules for a pull whose pitch does not converge; a re-grasp
  aimed at the handle as seen now; the fallback to the bottle position of the records dropped; the
  monitor's stall guard 0.115 -> 0.135 and a case for a drawer that is open at the start.
- **Expected outcomes**, written before any run, and six lessons.

### 3. The three development episodes

| Episode | Start | Sequence the planner chose, search by search | Executed skills | Ended |
| --- | --- | --- | --- | --- |
| `drawer-dev-0009` | the recorded scene, the first start | relocate > grasp > pull; grasp > pull; pull | 3, each `as_predicted` | the monitor declared at 1440, confirmed; 1450 steps |
| `drawer-dev-0010` | the registered development case of the second situation | grasp > pull; pull | 2, each `as_predicted` | declared at 580, confirmed; 590 steps |
| `drawer-dev-0011` | the start of the run that had not declared | relocate > grasp > pull; grasp > pull; pull | 3, each `as_predicted` | declared at 1440, confirmed; 1450 steps |

All three valid, one bundle (`b405fe5b53be...`). In `drawer-dev-0011` the grasp plan was shifted by
(0.002, -0.0043, -0.0004), the 30-degree pitch ended 0.51 degrees from its target (1.53 in the two
runs of round 3 from that start) and the pull went to the stop: the observation the actor had named
for its first explanation. What that start needed was one threshold of the grasp plan.

### 4. Frozen, then the five validation cases

The bundle was frozen at 22:56:22 CST (`host_only/dev/frozen-round-4.json`: the digests of the four
files, the bounds, and the bundle hash under each ordering). Then, unchanged:

| Case | Situation | Sequence chosen | Bound to | Ended |
| --- | --- | --- | --- | --- |
| `round4-val-1` | as recorded | relocate > grasp > pull | bottle seen at (0.4709, -0.0461); handle 8.6 mm from the first episode's, plan shifted | declared, confirmed; 1450 steps |
| `round4-val-2` | as recorded | relocate > grasp > pull | bottle at (0.4743, -0.0514); handle 9.6 mm off, plan shifted | declared, confirmed; 1450 |
| `round4-val-3` | no preparation needed | grasp > pull | handle 16.9 mm off, plan shifted | declared, confirmed; 610 |
| `round4-val-4` | no preparation needed | grasp > pull | handle 9.5 mm off, plan shifted | declared, confirmed; 610 |
| `round4-val-5` | a situation no development episode shows | relocate > grasp > pull | bottle at (0.4246, -0.0439), its top taken from the cloud (0.1503), margin of the turn 0.428 | declared, confirmed; 1470 |

All valid; no spare used. In every run each executed skill was judged `as_predicted`, every
predicted fact was confirmed by the next observation, there was no revision, and the monitor
reported no event about another object. Per episode the search considered 13 candidates (5 where
no preparation is needed), called the generators 25 times (13), evaluated 47 conditions (17), and
made 5 or 6 solver calls and 8 perception calls while planning (1 and 6). No bound was reached; a
sequence of three skills is the bound of the depth.

### 5. The paired check: the neutral ordering changed nothing

`round4-neutral-val-1`, `-3`, `-5` (bundle `664fbe68ecaf...`: the same files, the one line that
names the ordering differs) repeat the guided runs of the same cases: the same sequences, bindings,
counts and endings. **This round shows no saving of search by learned guidance, and claims none.**
Every search had exactly one complete sequence: each generator offers one candidate, and the
condition that tells the two sequences apart excludes instead of ranking. The estimates (0.364,
0.441, 0.727) were computed and never had to decide.

### 6. The bundle of round 3 on the same five cases (a baseline)

`r3bundle-r4-val-1` to `-5`: the bundle frozen in round 3 (`50b34fbc5b4b...`), unchanged, under
framework 0.7.1 from a temporary worktree of commit `3ee6f4e` (removed afterwards). The 0.7.1 code
has no scene variation; the operator's launcher replaced the task definition file in that process
and nothing else (`variant_shim.py`, outside the repository), and the bundle hash was the frozen one.

| Case | What the public record shows |
| --- | --- |
| `-val-1` | not declared; plan not shifted (handle 8.6 mm off, below its 1 cm rule); the pull was cancelled at 0.114 m held; the monitor read an opening of 0.105 to the end; program ended at 1765 steps |
| `-val-2` | declared, confirmed; 1450 steps |
| `-val-3` | declared, confirmed; 1330 steps. Before that the program, which saw no standing bottle in the swept volume, took the bottle's position from its records and closed the gripper twice at that place ("bottle relocation ended: missed") |
| `-val-4` | the same attempt at the records' position; then not declared: plan not shifted (9.5 mm), pull cancelled at 0.115 m held, opening read 0.105; program ended at 1667 steps |
| `-val-5` | declared, confirmed; 1470 steps |

Both bundles can express all three situations, so this is a comparison on matching starts and not a
capability extension. They differ in two things: the threshold of the grasp plan, and the
preparation that the fixed program attempted from a remembered position where the skill model's
planner leaves the skill out.

### 7. What round 4 shows, and what it does not

Against the user's acceptance criteria (item 6), by the public record:

| Criterion | Reading |
| --- | --- |
| the same frozen skill code and model select different bindings, parameters or plans in different situations | met: two sequences from one bundle; bindings from each episode's observation |
| an executed plan composes separately represented skills, one establishing a condition a later one needs | met, in a minimal form: the relocation establishes `path_clear` of the grasp and the pull, the grasp establishes `holding` of the pull; read on predicted facts in the search and confirmed after execution; the relocation is left out where it is not needed |
| the search uses the exported conditions or effects to make an actual choice | **not met under the registered definition.** Registered before collection: "the search uses the exported conditions or effects to make an actual choice (complete sequences with different estimates in one search, the chosen one differing between situations for that reason)". All 29 searches produced exactly one complete plan, so the experiment did not demonstrate selection among multiple complete plans based on differing estimates. **Partial evidence obtained:** the same frozen skill model composed different skill sequences across situations using its conditions and effects; the choice is made by a required condition on observed against predicted facts, never by the estimates. This is evidence, not a pass under a weaker reading |
| traces show the candidates, the evidence, the chosen plan and the execution checks | met |
| previously successful behaviour is retained | by the public record yes (declarations at the same steps as in round 3, no event about another object); the host's evaluation is in the host-only report |

*Corrected 2026-11-15 about 02:21 CST by Agent B on the user's decision of about 02:16 CST (in full in
`docs/agents/agent-b.md`, B-0065): the third row read "met narrowly: the choice is made by a required
condition on observed against predicted facts, never by the estimates". The criterion stands as it was
registered before collection, and the weaker reading is not counted as a pass.*

Reported apart:

- **Parameter adaptation:** the threshold of the grasp plan (all that the start of `drawer-dev-0011`
  needed), and the relocation bound to where the bottle is seen.
- **Composition:** as in the table. One preparation and one enabling grasp; no choice among
  competing orders.
- **Recovery: not exercised.** No step failed, no prediction was contradicted, no revision happened.
  The re-grasp variant, the three rules for a pull that does not converge and the second monitor
  change never ran.

What it does not show:

- That learned ranking reduces search (section 5).
- That a learned condition guided the choice without excluding: the actor classed the decisive
  condition as geometric and required. It rests on nine records and one observed push; the
  framework takes the declared basis as given and cannot tell a learned condition labelled as
  geometry from a geometric one.
- Anything about the planner under pressure: no bound was reached, no condition was unknown, no
  candidate list was longer than one, the widened second pass of a search returned the same list.
- A rate, another layout, another task. Five validation cases of three situations that differ in
  where one thing starts.
- That the supports the model counts are independent: they are counted per record, and two of the
  nine records it names for several claims share a start.

The disclosure of the neutral ordering in the guide shaped the model (the actor's fourth lesson).
A next round that is to test ranking needs a situation with more than one complete sequence or more
feasible bindings than a generator is asked for, registered before collection, and a decision on
whether a generator may offer fewer candidates than it is asked for.

### 8. Services and processes

Rendering on GPU 1 for the seven reset-only audits and the sixteen episodes, each after a notice to
the user (GPU 0 was full with another user's job throughout and was not used). SAM3 was already
running on GPU 1 and was neither restarted nor stopped. PyRoki ran on the CPU from 22:41 to 00:06.
No Molmo. No process of another user or of the user's own jobs was touched. No model was called
during any episode.

### 9. Tests

1831 tests pass on the CPU and ruff is clean on `src` and `tests` (2026-11-15 00:10 CST; the code
under `src/` was not changed after 22:07 CST on 2026-11-14, before the session and every episode).

## Round 5: learning a better model from its own runs, preparation, 2026-11-15 (framework 0.9.0)

Written by Agent B, who operates this round (the user's words of 2026-11-15 about 00:20 and 01:50 CST,
PROJECT.md D47; take-over B-0067). The user's instruction of about 02:35 CST is PROJECT.md D49, in full
in `docs/agents/agent-b.md` B-0067. The round's question: can the agent learn a better, searchable
and composable skill model from execution evidence? The evidence wanted is a chain: an observed
counterexample, an agent-generated model revision, a changed planning decision, and execution evidence
that supports the revision.

Everything in this section was done before any collection: on the CPU, plus reset-only resets and
short operator runs on the simulator that sent no control step of a bundle. No model session was run.

### 1. The milestone committed, the allowance raised

`b7b75d9`: framework 0.8.0 and the public records and documents of round 4 (55 named files), committed
on Agent A's behalf on the user's word. The third acceptance criterion of round 4 reads "not met under
the registered definition" in it (the user's decision of 2026-11-15, PROJECT.md D48). The cumulative
allowance is 5,000,000: the configuration names the amendment and the ledger has one more line (62,
4,002,533 charged before it; 997,467 left). No earlier line or charge was rewritten.

### 2. Generic resource limits, registered before collection

| Limit | Rounds 1 to 4 | Round 5 |
| --- | --- | --- |
| control steps of an episode (and the native horizon) | 2,000 | 3,000 |
| perception requests of the monitors per episode | 200 | 300 |
| skills in one sequence | 3 | 5 |
| generator calls in one pass of a search | 24 | 120 |
| solver calls while observing and searching | 60 | 120 |
| skills executed in an episode | 4 | 6 |

Unchanged: the wall clock of an episode, the settle steps, the candidates asked of a generator (3, then
6), the perception calls while searching (120), revisions (2), observations for unknown conditions (2),
the two thresholds of the choice, and the planner's code. Why: the skills of the frozen model took
about 860 steps for a preparation, 345 for the grasp, 160 for the pull and 90 for the final look in
the records of round 4, so a sequence that handles two objects has four skills and about 2,300 steps.
The limits of round 4 did not permit one. The same limits hold for the earlier and for the revised
model and under both orderings; they are in the campaign configuration with an amendment entry each
(`episode_limits`, `monitoring.resource_limits_amendments`, `skill_search.bounds_amendments`).

Two things follow and are reported as what they are. A result under these limits is not a like-for-like
measure against rounds 1 to 4. And the monitor frozen in round 4 declares its own share of perception
(100 requests per feature at a check every 20 steps, sized by its actor for 2,000 steps): unchanged,
it stops receiving perception after its hundredth check, about control step 2,000, and judges
`unknown` from there. In a run that goes past that step, a missing declaration of the earlier bundle is
a consequence of its declared share, a resource limit, and not a judgement of its skill model.

### 3. The earlier model under the new limits

The earlier model is the four files frozen in round 4, unchanged (their digests are those of
`frozen-round-4.json`). The bundle hash covers the framework code and the bounds, so under 0.9.0 and
the limits of round 5 its bundle is another one than the frozen one of round 4. It is frozen again,
by the same four digests, from its first valid development episode of this round, and its checks run
that record. Nothing of rounds 1 to 4 is rerun or rewritten.

### 4. The recovery probe: a registered perturbation

`perturbation.py`. The user asks for one situation that exercises an existing recovery branch of the
unchanged frozen bundle "through an observable execution failure". A start state does not make an
execution fail at a chosen point, so the situation of the probe carries a registered perturbation: once
during the episode, when a condition on the simulator's state holds, the host takes a carried object
out of the hand and sets it standing on the table below, at rest. The program is told nothing: its
gripper closes on nothing and its next look shows the object on the table.

- The gate applies it after a native step and writes what it did into the host's row of that step.
  No public row tells of it (a test), and the bundle hash is the same with and without it (a test).
- The reference pose is the one after the settle steps of the reset. A check on the real simulator
  showed why: movable things are set a little above the table and come down during the first steps.
- The mechanism was checked on the real simulator with an operator's program that knows no task and a
  check specification that fires at once: the object was set 5 cm aside, stayed upright and at rest.
- Recorded apart, as the user lists them: whether the failure or the invalidated condition is
  detected, whether the affected action is stopped, whether the subsequent plan or action changes, and
  whether the task is actually recovered and completed. Detection or cancellation alone is not
  reported as a recovery. The probe runs once.
- It is an intervention of the experimenter. The host's evaluation of effects on objects in that run
  contains a descent that the host caused; the report says so. The record of the probe is not handed
  to the actor: an actor that is not told of the intervention would read it as evidence about its
  skills, and telling it would be an operator's statement about a cause.

### 5. Readiness checks (the user's item 3)

| Check | How | Result |
| --- | --- | --- |
| public perception detects and distinguishes both objects, usable by the existing skills | the frozen model's own perception code, in the sandbox with the public tools, on one start of each two-object scene; no control step | both objects are returned as separate candidates (scores 0.92 to 0.95), each with a point cloud the frozen code classes as standing, 0.11 m or more apart |
| the existing manipulation can handle them and placement space exists | the frozen preparation skill's own solver rule asked through the public solver for both objects at 13 table places, its own four among them | an answer for both at every place, with 0.27 rad and 0.50 rad to the nearest joint limit (the rule asks for more than 0.15); every place clear of what the code sees at the start. No grasp was executed before the round |
| depth, expansions and step budget permit a sequence with both | the step counts of round 4's records and the shape of the search | not under the limits of round 4; yes under the registered ones (subsection 2) |
| the host evaluator covers effects on both | the object evaluation run on a record of the two-object scene | both objects are in the host's record with their pose relative to the hand, and in the evaluation; the registered joint is read by name from each record's joint table |

The second object is a second instance of an object class the frozen model already perceives and
handles. No sensor, tool or observation of a program is new, and nothing privileged reaches a program.
A first placement had the second object straight behind the first as the camera sees them, and the
two overlapped in the image; it was moved sideways before registration. A rule fixed before any
episode keeps starts in which the two overlap in the image out of the cases; such starts are outside
what the round tests.

### 6. Situations and cases, registered before any result

Host-only (`host_only/dev/cases-round-5.json`, 03:28 CST; `host_only/validation-round-5.json`, 03:29 CST).
What can be said here:

- Five situations of the same task with the same goal and criterion: the one of every earlier record
  (one obstructing object); two like objects of which both, one, or neither obstruct the relevant
  motion; and the earlier situation with the registered perturbation (the probe).
- Two development cases: the probe, and a start with two obstructing objects. Five validation cases:
  two with both obstructing, one with one, one with neither, and one regression case of the earlier
  single-obstructor situation. Four spares, used only for a run that is invalid for a reason of the
  infrastructure. Every start was audited reset-only; no validation start was probed.
- The three development episodes: the frozen bundle in the probe; the frozen model with two
  obstructing objects; the actor's revised bundle from that same start, so that a changed planning
  decision is read on one start.
- Validation: both bundles, each frozen, on the same five cases under the same limits; then, if the
  window covers it, the revised bundle under the ordering `neutral` on one case.
- What is reported apart: task completion, completion declarations, effects on non-target objects,
  search effort, resource-limit failures; changes of the model, of the execution and of the monitor.
  A run that ends better only because it observed more, searched longer or tried more often under the
  raised limits is not described as a learned improvement of the model.
- The third criterion of round 4 stays as it was registered and is read again from this round's
  traces; the actor is not told of it and the situations were not designed for it.

### 7. What the actor is told

`skill_round.revision_text` (`prepare --revision`). The task says truthfully that what is handed over
runs unchanged from several starts, unseen ones among them; that things can stand where no record
shows them; and that the number of things in the scene and how they are arranged can differ from
start to start. It says that the model of the last session has since been run and that the records
are those runs; that a contradicted prediction is evidence also when the episode ended well; that for
everything that went otherwise the actor is to find out what it concerns (what was perceived, a
binding, a condition, a predicted effect, the composition, the execution), with nothing saying which;
that the representation is the actor's to decide; that the motions of its skills stay unless a record
gives a reason; and that changes of the model, of the execution and of the monitor are reported
apart. It names the limits that were raised with what they were. It names no thing of the scene, no
cause, no skill, no condition, no value, no number of things and no action (a test holds the
operator's words against it). `/work/out` starts with the whole last hand-over, the declaration
included. The actor is handed the public records of the three development episodes of round 4, which
ran its model and which it has not seen, the record of the frozen model with two obstructing objects,
its last hand-over, the end-of-episode bit of the nine episodes of its last session, and the user's
requirement about other objects word for word. It is not handed the record of the probe, any record of
a validation case, or any evaluation of the host.

### 8. Operator-supplied and actor-generated, kept apart

| Supplied by the operator | Generated by the actor |
| --- | --- |
| the planner, unchanged; the raised limits and bounds | every change of a fact, role, parameter, candidate generator, condition, effect or check |
| the text of the revision task and the guide | the diagnosis of its model's runs and what each discrepancy concerns |
| the five situations and their starts, the perturbation (scene set-up; not told to the actor) | every change of the execution of a skill and of the monitor, each with its evidence |
| the user's requirement about other objects, word for word | the expected outcomes and the lessons |

### 9. Tests

1866 tests pass on the CPU and ruff is clean on `src` and `tests` (2026-11-15 03:32 CST; code hash `698f2e4084ac...`). New:
`test_perturbation.py` (the specification, what it does and when, through the gate, in a plan and in
registered cases); the revision text and the limits read from the campaign; the declaration seeded
into `out`; the limits a run reached and what a perturbation did in the outcome rows; the campaign's
values. Nothing of this says how a revised model behaves.

## Round 5: learning a better model from its own runs, 2026-11-15 (framework 0.9.0)

What was run under the preparation of the section before this one, by Agent B as operator. The host's
evaluation is not in this file: it is in `host_only/reports/round-5-report.md` in the run directory and
was told to the user in chat. The public part of the report is `records/2026-11-15-round-5/report.md`;
the public summary of every run, with the planner's trace, is beside it, with the actor's hand-over.

### 1. Ledger, session, windows

| | |
| --- | --- |
| Allowance raised | 02:58:40 CST, ledger line 62: 5,000,000 |
| Round 5 authorized / ready | 03:34:31 CST (ledger lines 63, 64; a copy of the ledger before the round's entries is beside it) |
| Development window | 03:34:41 to 07:34:41 CST, opened by the first development reset; three development resets (03:34:41, 03:45:30, 04:31:51) |
| Actor session 0007 | `claude-opus-5-5`, effort `xhigh` as sent, Claude Code 2.1.325, 04:06:51 to 04:31:08; 491,861 tokens charged (input 174, cache creation 343,412, output 148,275; cache reads 17,894,474 not counted); estimate 600,000 |
| Allowance | 4,494,394 of 5,000,000 used, 505,606 left |
| Frozen-check stage | 04:42:45 to 06:42:45 CST; the eleven checks ended 06:07:28 |

The workspace of the session was searched for host-only content before the session (none). The session
handed over eight files; the static check of the hand-over refused nothing and noted nothing.

### 2. The recovery probe: the earlier bundle, unchanged, one run (`drawer-dev-0012`)

The public record shows the program reading its gripper closing on nothing after the lift ("the bottle left
the gripper during bottle-lift2"), returning `failed` from the skill without commanding a carry or a
set-down, the planner finding its prediction contradicted and revising once, a second relocation bound to
the bottle where it was seen now and to a place no record had used, and then the grasp and the pull as
predicted until the goal check held. Detection, the stop and the change of plan are in the record; whether
the task counts as completed is the host's and is in the host-only report. The monitor made no declaration:
its declared share of requests ended at step 2,000 of a run of 2,301 steps (subsection 6).

### 3. The earlier model with two obstructing objects (`drawer-dev-0013`)

| Step | What the trace shows |
| --- | --- |
| observation 0 | one of the two bottles under the model's single fact `bottle`, the other only among `obstacles` |
| relocate | placed; "`bottle_in_sweep` false" contradicted; the completion check compares the other bottle with the place and fails; judged failed |
| revision 1 | relocate > grasp > pull in place of grasp > pull |
| relocate | the other bottle, to the third place of the model's list, carried at the usual height past the first; judged as predicted, no deviation reported; afterwards the first bottle is seen lying |
| grasp, pull | as predicted; goal check held; no declaration (no perception for the monitor after step 2,000); 2,827 steps |

The earlier model does not simply fail here: it reaches its goal check by replanning after a contradicted
prediction. What goes wrong is a prediction, a binding and an effect on another thing that nothing reports.

### 4. What the actor handed over (`records/2026-11-15-round-5/actor-session-0007/`)

- **Diagnosis**, from the public records alone: the single tracked bottle and the effect that assumed one
  (binding, predicted effect, hence composition); the carried bottle's body striking the placed one, with two
  other explanations refuted by the timing in the frames, and the three checks that each looked at one bottle
  (execution, checks); the monitor's request share against the limits as they are now; the monitor's position
  band that took a bottle grasp for a stalled pull.
- **Model changes**: the bottles as a list with a count, the origins emptied and the places occupied; one
  relocation candidate per standing bottle in the volume, bound to that bottle; the effect predicts one fewer
  and a second effect predicts every placed bottle still standing; checks over every bottle; a new advisory
  learned condition on the clearance of the carry (12 records for, 1 against); the claims' records brought up
  to date with the four runs.
- **Execution change**: one line: the carry height is the larger of 0.14 and a `lift` that the model binds at
  run time from what stands within 0.07 m of the straight path. The grasp, the pull, the handle perception
  and the goal are unchanged. By the operator's comparison of the two hand-overs 71 of 88 functions are
  unchanged, 27 were added or changed on the model's side and 3 on the execution's side.
- **Monitor changes**: 150 requests per feature; "pulling" needs the gripper axis not to point down; a lying
  bottle is judged on every candidate.
- **Expected outcomes**, written before any run, and six lessons.

### 5. The revised bundle from the same start (`drawer-dev-0014`), then frozen

The first search held two complete sequences of four skills (the two orders of the two relocations, estimate
0.2396 each) and chose relocate > relocate > grasp > pull. Every predicted fact was confirmed after every
step; there was no revision. The second carry was "raised to 0.2024 above the grasp: standing things near
the path", and both bottles are seen standing at their places afterwards. Declared at 2,480, confirmed at
2,490. It went as the actor had written beforehand: the sequence, the estimate, the lift, the step count.

Frozen at 04:42:31 CST (`frozen-round-5.json`); the earlier model at 04:07 (`frozen-round-5-earlier.json`: the
four digests of round 4's frozen record, under framework 0.9.0 and the limits of round 5).

### 6. Validation: both bundles on the same five cases under the same limits

| Case | Earlier model | Revised model |
| --- | --- | --- |
| two objects, both obstruct (1) | one relocation planned; prediction contradicted; revision; second relocation; the placed bottle seen lying; no declaration; 2,796 steps | both relocations planned at the first search; all confirmed; no revision; both bottles standing; declared; 2,490 |
| two objects, both obstruct (2) | the same course; both bottles seen standing; no declaration; 2,782 | the same as above; declared; 2,450 |
| two objects, one obstructs | the relocation bound to the bottle that does not obstruct; it is relocated three times; three contradicted predictions; the bound on revisions ends the run; the goal check never held; 2,090 | the relocation bound to the obstructing bottle; the other not acted on; all confirmed; declared; 1,450 |
| two objects, neither obstructs | grasp > pull; a deviation reported by its own check at the pull; declared; 590 | grasp > pull; all confirmed; declared; 590 |
| one object, obstructing (regression) | relocate > grasp > pull; all confirmed; declared; 1,450 | the same; 1,450 |

All ten valid; no spare used. What is kept apart:

- **Where the decision changed.** At the first search, in the three cases in which the earlier model's own
  trace shows the prediction or the binding going wrong, and in no other.
- **Search effort.** Where both obstruct, both models executed four skills and the revised one evaluated
  more conditions (134 against 77) and asked the solver more often (21 to 24 calls against 9): it plans both
  relocations before it moves. That is not counted as an improvement. Where one obstructs it needed less of
  everything (42 condition evaluations against 120, no revision against two).
- **Resource limits.** The earlier monitor declares 100 requests per feature at a check every 20 steps, sized
  for 2,000 steps; in every run past that step it judged `unknown` from there and could not declare. Its
  missing declarations in the long runs are that limit, not its skill model. The earlier model reached its
  bound on revisions once. The revised model reached no limit.
- **Model, execution, monitor.** The sequences and bindings come from the model's changes. The raised carry
  is one changed line of motion with a parameter the model binds; no run separates the two, so the standing
  bottles are not attributed to the model revision alone. The declarations in the long runs come from the
  monitor's re-sized share.
- **A defect the revision did not remove.** Both monitors keep one tracked bottle for their displacement
  rule. With two bottles in view the tracked one changes and the monitor reports a displacement: one false
  `bottle_displaced` cancel in each two-bottle validation run of the revised bundle. Each interrupted one
  move and the program went on.

### 7. The paired check, and the third criterion of round 4

`round5-neutral-val-both-1` repeats the guided run of the same case with the two relocations in the other
order and nothing else different: the same skills, steps and ending. The two complete sequences of the
guided search had the same estimate and the same cost, and the model's own order of candidates decided
between them. **This round shows no saving of search by learned guidance, and claims none.**

The third criterion of round 4 stays as it was registered ("complete sequences with different estimates in
one search, the chosen one differing between situations for that reason"). In this round 4 of 49 searches
held two complete sequences and in none did their estimates differ: not met under the registered
definition. What is new is partial: a search now holds more than one complete plan.

### 8. What round 5 shows, and what it does not

**Current assessment, as corrected 2026-11-15 10:03 CST on the user's follow-up of 09:49 CST (`docs/agents/agent-b.md`
B-0072, `PROJECT.md` D51).** The central conclusion, in the user's wording:

> Round 5 provides a concrete, bounded demonstration that an agent can revise its skill representation from
> execution counterexamples, and that an unchanged planner, under the same registered limits, can use the revision
> to improve decisions on unseen starts within the tested setting. Local benefits were observed, with some outcome
> improvements jointly attributable to model and execution changes. The revision was not applied consistently
> across the system: the monitor still tracks a single object and raised false cancellations when two were in
> view. Reliability across learning sessions, broader transfer, the benefit of learned plan estimates, search
> scalability and amortized cost remain unestablished.

The primary task outcome, in the user's words: "completion while satisfying the user's requirements, including
avoiding adverse effects on other objects. Controlled relocation is allowed. LIBERO's drawer-opening success flag
is one component of the outcome." What follows from it for every report of this project:

- **Four outcomes are reported apart**: benchmark completion; completion satisfying the registered
  object-protection criteria, which is the primary outcome; the completion declaration; the episode's end. The
  first two are the host's evaluation: they are in the host-only report (its section 11) and were told to the
  user in chat. The last two are in the public record: section 11 of `records/2026-11-15-round-5/report.md` lists
  them for all fourteen runs.
- **Declared, over the five validation cases: earlier bundle 2, revised bundle 5**, every declaration confirmed.
  The earlier bundle's missing declarations in its long runs are a resource limit (its monitor's declared share of
  perception requests, refused from its 101st check) and are kept apart from judgement errors. The judgement
  errors that the public record shows are the false cancellations listed below.
- **"Acceptable under the reference" is not "no physical contact".** The host's object evaluation judges poses
  against a registered reference; a run it accepts can still contain a touch. The host-only report keeps the two
  apart run by run. This README claims the absence of contact for no run.
- **Counts, not a rate.** Five validation cases of four situations of one task and one layout are counts. They are
  not an estimate of a general success rate.
- **Demonstrated, each on its own**: a revision of the representation from execution counterexamples; use of the
  revised representation by explicit search, the planner's code unchanged and the limits the same for both
  bundles; composition. **Unproven**: that learned estimates improve the selection among complete alternatives or
  lower the cost of search as the problem grows. The third criterion of round 4 stays as registered and is not met
  under its registered definition.

*The assessment of 09:43 follows and stands in every point, except that its conclusion is now worded as above
(two changes: "under the same registered limits" added, "false cancels" now "false cancellations").*

**Current assessment (2026-11-15 09:43 CST, as agreed with the user; `docs/agents/agent-b.md` B-0070,
`PROJECT.md` D50).** The user's wording, with the one sentence on the monitor that the user agreed to add:

> Round 5 provides a concrete, bounded demonstration that an agent can revise its skill representation from
> execution counterexamples, and that an unchanged planner can use the revision to improve decisions on unseen
> starts within the tested setting. Local benefits were observed, with some outcome improvements jointly
> attributable to model and execution changes. The revision was not applied consistently across the system: the
> monitor still tracks a single object and raised false cancels when two were in view. Reliability across learning
> sessions, broader transfer, the benefit of learned plan estimates, search scalability and amortized cost remain
> unestablished.

The objective it is read against, in the user's words: an agent that learns and revises reusable skill models,
uses them for planning and composition, and checks execution against observations; learned capability estimates
improving plan selection are one important part of it and not the sole criterion of progress. By the public
record (in full, with the tables, in section 10 of `records/2026-11-15-round-5/report.md`; the host's evaluation
is in section 10 of the host-only report):

- **Demonstrated, each claim on its own.** A revision from execution evidence: one actor session changed how the
  model represents the scene, told no cause, formula, representation or action. Use by explicit search: the
  planner, its code unchanged, produced different first plans from the revised facts, bindings and effects in the
  three validation cases where the earlier model's own trace goes wrong, and the same plans in the two control
  cases; the earlier model had the same limits and still planned three skills. Composition: the same relocation
  skill twice in one sequence, each bound to a different object. Checked against observation: every predicted fact
  of the revised model confirmed in all seven of its runs. Controls preserved: same sequence, bindings,
  declaration and length in both control cases.
- **The third criterion of round 4 stays as registered and is not met under its registered definition**
  (subsection 7). Use by explicit search and composition are demonstrated apart from it. Unproven: whether
  learned estimates improve the selection among complete alternatives or reduce the cost of search as the problem
  grows.
- **Observed benefits on the tested cases, by what each is credited to.** To the model revision: where one of two
  obstructs, the relocation is bound to the obstructing bottle, once, instead of three relocations of the other;
  contradicted predictions on the five validation cases 5 to 0, revisions of the plan during the run 4 to 0; both
  relocations planned at the first search where both obstruct. To the model revision and the carry change
  jointly, until a run separates them: the bottle placed first stays standing during the second carry. To neither
  model: the declarations in the long runs, which follow from the monitor's request share against the raised step
  limit. Where both obstruct, the earlier bundle's goal check also held, through a revision of its plan during the
  run. Robustness, generality and cost-effectiveness of these benefits are unknown.
- **Declaration and episode end are kept apart from the goal.** The revised bundle's episodes with two
  obstructing objects are 306 to 337 steps shorter because its monitor declared and the earlier one did not.
  Episode lengths are not times to the goal, and no claim of reaching the goal sooner is made from them; the step
  at which the benchmark's criterion first held is the host's and is in the host-only report.
- **Search and resources.** Both frozen bundles ran under the same registered limits, so the comparison within
  the round holds. The round does not establish search scalability or a like-for-like improvement over rounds 1
  to 4.
- **An observed shortfall, and a substantive gap.** The actor wrote the lesson "A fact named in the singular hides
  the second thing" and left the monitor's displacement rule tracking one bottle. `bottle_displaced` cancels of
  that kind: 4 of 4 two-bottle validation runs of the revised bundle, 2 of 4 of the earlier one, at the same step
  in the two-bottle control case, so the defect is inherited. Each interrupted one move and the program went on.
  The structural lesson was not applied consistently across the system.
- **Limits.** One learning session, fed by one counterexample run; one task and layout; one object class; five
  validation cases. The seven runs of the revised bundle are one development run on a start the actor had seen,
  five validation runs and one repeat under the neutral ordering. The counterexample was targeted, which is
  legitimate mechanism testing; it does not establish how often the failure occurs naturally or whether another
  actor session would produce the same repair. No run separates the model revision from the carry change. Agent A
  has not reviewed the round.
- **The revision and its cost.** The hand-over holds a structural change of the model, one line of motion in the
  execution and three changes of the monitor, reported apart (subsection 4). The session charged 491,861 tokens,
  about a tenth of the allowance; no amortized benefit has been measured, so cost-effectiveness is open.

*The text of 06:11 follows and stands. Two of its points are now worded as above: the standing bottles are
credited to the model revision and the carry change jointly, and the monitor's defect is an observed shortfall.*

By the public record, the chain the user asked for is there: an observed counterexample (a contradicted
prediction and a step wrongly judged failed), a model revision generated by the actor from the records
alone, a changed planning decision at the first search exactly where the earlier model went wrong, and
predictions of the revised model confirmed by the next observation in all seven of its runs.

What it does not show:

- A like-for-like measure against rounds 1 to 4: the limits were raised, and both models of this round ran
  under the new ones.
- Anything beyond same-layout perturbations of one task with a second instance of one object class; five
  validation cases of four situations are not a rate.
- That the model revision alone keeps the placed bottle standing: one line of execution changed with it.
- That more search helps: where the revised model searched more it executed as many skills as the earlier one.
- A choice among complete plans by their estimates (subsection 7).
- Recovery beyond one branch in one run of a probe in which the host intervened (subsection 2).
- Perception of like objects that overlap in the camera image: such starts were kept out by a rule fixed
  before any episode.
- How the earlier model fares in general where one of two like objects obstructs: its outcome there follows
  from which of the two its perception scores higher, and one start was run.

### 9. Services and processes

Rendering on GPU 1 for the sixteen reset-only audits, the seven operator probes and the fourteen episodes,
each kind after a notice to the user (GPU 0 was full with another user's jobs throughout and was not used).
SAM3 was already running on GPU 1 and was neither restarted nor stopped. PyRoki ran on the CPU from 03:09 to
06:08. No Molmo. No process of another user or of the user's own jobs was touched. No model was called during
any episode.

### 10. Tests

1866 tests pass on the CPU and ruff is clean on `src` and `tests`; the code under `src/` was not changed
between the first development reset (03:34:41) and the last check (06:07:28): one code hash,
`698f2e4084ac...`, in all fourteen summaries.

## After round 5: the follow-up, preparation, 2026-11-15 (framework 0.10.0; the frozen bundles stay 0.9.0)

Written by Agent B as operator, on the user's follow-up instruction of 2026-11-15, 09:49 CST (`PROJECT.md` D51; in
full in `docs/agents/agent-b.md` B-0072). The instruction corrects the assessment of round 5 (done: "Round 5",
subsection 8, and section 11 of both reports), orders the commit of the milestone, and sets the next work in this
order: six more frozen episodes, one bounded carry-height comparison, one focused actor session, its validation.
Three-object cases, lying-object cases and an independent replication of the learning are deferred.

### 1. The milestone committed, the allowance raised

- **Commit `147f194`** (10:07 CST): framework 0.9.0 as it ran in round 5, its tests, the public records of round 5
  and the supporting documents; 48 named files. Not in it: transcripts, run directories, host-only evaluations and
  unrelated files. Before the commit 1866 tests passed with 1 skipped, ruff was clean, and the code hash was the
  one stamped in the fourteen records, `698f2e4084ac...`.
- **Allowance 6,000,000** (ledger line 72, 10:13:56 CST; 4,494,394 charged before it; 1,505,606 left). Every
  earlier line of the ledger is unchanged. The frozen episodes and the comparison use no model session; what is
  left is kept for the focused actor session and the retries that task needs. No report session is run.
- **Models and route unchanged**: implementation `claude-fable-5-2` at `max`; experimental roles `claude-opus-5-5`
  at `xhigh` through the Team subscription.

### 2. Framework 0.10.0, and why the frozen bundles do not run under it

0.10.0 (uncommitted) holds the allowance, a sixth round and the terms of the follow-up in the configuration
(`follow_up`), a ledger command that opens a stage once more (`development stage-reopen`), a second kind of
registered perturbation (a standing object moved once at a registered step), and a session scope for what a
monitor judged (`prepare --judgement`) with a compact evidence package. The planner, the limits of an episode and
the bounds of the search are those of round 5.

A bundle hash covers the code under `src/friday_agent/`. The two bundles frozen in round 5 therefore have their
frozen hashes only under the code of the commit: they are run from a detached worktree of `147f194`
(`../Friday-wt-090`, operator launchers `dev090.sh`, `audit090.sh`, `score090.sh`), whose code hash is
`698f2e4084ac...`. A check names the bundle hash it has to be and is refused under any other code. The same
practice ran the bundle of round 3 in round 4. The worktree is removed afterwards; no branch is made.

### 3. Windows, allocation and stopping rules, registered before anything was launched

In the configuration (`follow_up`, round 6) and, with the starts and the reading rules, on the host side
(`host_only/follow-up-round-5.json`, 10:21:47 CST; cases `host_only/dev/cases-round-5-extension.json`, 10:19:25).

- **Earlier windows** stay as the ledger holds them.
- **The frozen extension and the comparison**: the stage of the frozen checks of round 5, opened once more by an
  operator's entry of the user's ruling (ledger line 73: 10:22:20 to 12:22:20 CST; the first window, 04:42:45 to
  06:42:45, is kept in the entry). Six frozen episodes and at most one run of a labelled variant; no model
  session. The registered set and no more: no case is added after a result; a spare replaces only a run that is
  invalid for a reason of the infrastructure; the stage is not opened again without the user.
- **The learning step**: round 6 on the terms of rounds 2 to 5 (four hours, at most three development episodes),
  authorized in the ledger when its turn comes; then its own stage of frozen checks for the validation. One actor
  session is planned, estimated before launch and reconciled after it.
- **Limits of an episode**: those registered for round 5, unchanged.

### 4. Three new starts, selected by a rule written before any of them was reset

The user asked for two starts with one obstructing object and one bystander and one start with both obstructing,
selected by geometric, visibility and reachability criteria, without screening for the earlier bundle's failure
or for a detection-score ordering. The rule is a script kept on the host side with its output:

- **Obstructing positions** are the two start regions registered as obstructing in round 5. One one-obstructor
  start has its obstructing object at the first, the other at the second, so both are covered.
- **A bystander position** is drawn by a fixed-seed random draw from a 1 cm grid of free table that lies inside
  the area where the public solver answered in the readiness check of round 5, outside the volume the drawer and
  the hand sweep, and at least 0.10 m from every other movable object.
- **Visibility** is checked after the reset on the audit's own state and first frame: both objects upright and at
  rest, apart in the camera image by the rule of round 5, none hidden.
- **The both-obstructing start** is the registered situation of round 5 from an unused seed.
- **Nothing of a bundle entered the rule**: no episode, no program, no perception and no solver call was run on
  any of these starts before registration, and no detection score of any of them was known. A start that fails a
  check is set aside for the next seed; a position is never moved by hand. All six audited starts (three cases,
  three spares) passed.

This tests the frozen artifacts across starts. It does not replicate the learning process.

## After round 5: six frozen episodes and one carry-height comparison, 2026-11-15 (the frozen bundles of 0.9.0)

Written 2026-11-15 11:32 CST by Agent B as operator. The public report is `records/2026-11-15-follow-up/report.md`, with
the public summaries of the seven runs and the two-line difference of the variant. The host's evaluation is in
`host_only/reports/follow-up-round-5-report.md` and was told to the user in chat. No model session was run.

### 1. What ran

Six frozen checks in the registered order (pairs, the revised bundle first), 10:22:24 to 11:15:34 CST, then one
run of an operator's labelled variant, 11:15:38 to 11:25:25. All seven valid; every run started from its audited
start state, under the code hash and the bundle hash of the frozen records, inside the reopened window. No case
was added and no spare was used.

### 2. The three new starts, by the public record

| Start | Bundle | First search | Predictions | Revisions | Own goal check at the end | Declared | Ended |
| --- | --- | --- | --- | --- | --- | --- | --- |
| one obstructs (first position) | revised | relocate > grasp > pull, bound to the candidate its own fact puts in the swept volume | 7 confirmed | 0 | held | 1,500, confirmed | 1,510 |
| | earlier | relocate > grasp > pull, bound to the top-scoring candidate, outside its own swept volume | 3 contradicted | 2, the bound | never held | no | 2,099 |
| one obstructs (second position) | revised | relocate > grasp > pull, bound to the candidate in the swept volume | 7 confirmed | 0 | held | 1,460, confirmed | 1,470 |
| | earlier | relocate > grasp > pull, bound to the top-scoring candidate, outside its own swept volume | 3 contradicted | 2, the bound | never held | no | 2,158 |
| both obstruct | revised | relocate > relocate > grasp > pull, one relocation bound to each | 11 confirmed | 0 | held | 2,460, confirmed | 2,470 |
| | earlier | relocate > grasp > pull | 1 contradicted, 3 confirmed | 2, the bound | never held | no | 2,175 |

- In both one-obstructor starts perception scored the candidate outside the swept volume higher (0.953 against
  0.945). The scores were not known before the runs and no start was chosen for them. The revised model's choice
  does not follow the score; the earlier model's does, as in round 5's `val-one`.
- On the both-obstructing start the earlier model failed in a way round 5 did not show: with two standing things
  in view, its one bottle fact named first the wrong one in its completion check and then changed during the
  grasp, which its own check reported as a movement. The bound on revisions ended it before the pull.
- The monitor of the revised bundle raised `bottle_displaced` and asked for a cancel in two of the three runs
  (steps 620 and 1,620); the earlier one in one (step 1,540). In each event the `from` and `to` positions are the
  two places at which the bundle's own perception sees a standing candidate. The earlier monitor's requests were
  refused from step 2,020 in its three runs, which is a resource limit and is kept apart.

### 3. The carry-height comparison, by the public record

One start of round 5 with both obstructing, on which both bundles are on record. The variant is the revised
bundle with two lines removed, so that the carry is the 0.14 m of every earlier record in the candidate, in the
solver checks and in the motion. Its first look returned the same candidates as the full bundle's record, so that
record is used and no further run was made.

- **The plan is retained**: the same sequence and bindings at the first search.
- **Keeping the placed thing standing depends on the height adaptation**: with the lower carry the variant's own
  perception sees a thing lying after the second carry; with the raised carry the full bundle sees both standing.
- **The representation makes the fall noticed**: in the variant an effect of the model is contradicted, a
  deviation is raised and the monitor reports `bottle_lying` and asks for a cancel. The earlier bundle's record of
  the same start registered nothing.
- The raise is computed from the model's facts about standing things near the path, so the two are not
  independent parts. One start and one variant run: no general claim.

### 4. What it shows, and what it does not

- **Shown on three starts selected by a written rule**: the frozen revised bundle selected and composed as its own
  facts call for, had every prediction confirmed and declared in all three; the frozen earlier bundle's goal check
  held in none.
- **Shown about the revised bundle's monitor**: the cancel of round 5 recurs on new starts. It is the observed
  shortfall, and it is what the next actor session is asked about: by the rule registered before the runs, a
  selection or composition failure in two of the three runs would have come first, and there was none.
- **Not shown**: a rate; anything about another learning session; transfer beyond same-layout starts of one task
  with a second instance of one object class; any benefit of learned plan estimates. The earlier bundle's three
  failures have two causes and are not three independent findings.
- Benchmark completion and completion satisfying the registered object-protection criteria are the host's and are
  reported in the host-only report, apart from the declaration and the episode's end given here.
- **Added 2026-11-15, 19:55 CST, after Agent A's review (A-0064) and at the user's word (about 19:28 CST).** This
  section is the operator's reading; the user has not set its wording. Nothing in a frozen bundle observes the
  object the hand is carrying; the host's findings on carried objects are in the host-only report (addendum of
  2026-11-15). Both points are in section 7 of the public report.

### 5. Services and processes

Rendering on GPU 1 for the reset-only audits, the six episodes and the variant run, each kind after a notice to
the user. GPU 1 also held SAM3, which was not restarted, and a training job of the user's own, which was not
touched; the perception service answered in about 590 ms where it had taken 371 ms, with no failed call. GPU 0
was another user's and was not used. PyRoki ran on the CPU from 10:21:59. No model was called.

## Round 6: what a monitor judged, preparation, 2026-11-15 (framework 0.10.0)

Written 2026-11-15 11:45 CST by Agent B as operator, on items 5 to 8 of the user's follow-up instruction of 09:49 CST
(`PROJECT.md` D51; `docs/agents/agent-b.md` B-0072). One focused actor session for the next learning step, then
a validation of reliable judgement that includes sensitivity to real events.

### 1. Which problem the session addresses

The user's rule: if the frozen extension exposes repeated failures of the revised model's object selection or
composition, that comes first; otherwise the monitor's inappropriate cancellations. The reading rule was
registered before the extension ran: a failure in two or more of the revised bundle's three runs. There was none
in any of the three ("After round 5", section 2). The session is therefore about the monitor.

### 2. What the actor is handed, and what it is not

`skill_round.judgement_text` (`prepare --judgement`); session 0008, `claude-opus-5-5`, effort `xhigh`, the Team
subscription.

- **Handed**: the public records of the nine runs of its last bundle under the guided ordering (its development
  episode, its five validation cases of round 5, its three runs of the frozen extension); two runs of the bundle
  it handed over the session before, each from the same start as one of the nine; a compact evidence package
  (`evidence.md`, one line per episode; `evidence/<episode>.md`, one line per check of the monitor), made from the
  exports only, with the full exports beside it to open on demand; its last hand-over; the end-of-episode bit of
  the twenty-one episodes of its earlier sessions, which is the protocol's feedback; the user's requirement about
  other objects, word for word.
- **Not handed**: the recovery probe, the paired check under the neutral ordering, the operator's variant run;
  any record of a start registered for this round's validation; any evaluation of the host, scene, seed or
  registration; and the operator's reading of any event. The task does not say which events the scene supports,
  what produced the others, how a monitor should decide, or what to repair. A test holds the operator's words
  against the text.
- **Asked**: to establish from the records, event by event, whether what the event names happened in the scene;
  to look for effects that went unreported; to diagnose the judgement errors; to revise the monitoring so that it
  asks for a cancel only on what the observations support and still reports a real adverse effect on a thing,
  whatever caused it; and to hand over the evidence, the changes and the expected outcomes before anything runs.
- **Told, truthfully**: that the revised monitor is run again on every handed record, open loop, before any new
  episode; that it then runs from starts the actor has not seen, in some of which such an effect happens; and that
  a monitor that raises fewer events because it no longer watches for them has not done the task.
- Before the session the workspace was searched for what only the host knows, with the patterns of the earlier
  rounds and those of the follow-up. The only hits were the actor's own words and the documentation of the public
  tools.

### 3. Cases and reading rules, registered before the session

Host-only (`host_only/dev/cases-round-6.json`, 11:28:20 CST; `host_only/validation-round-6.json`, 11:28:32 CST).
What can be said here:

- **Validation cases**: one with a single object; three with two like objects of which neither, one, or both
  obstruct; and two positive controls, one with several objects and one with a single object, in which the host
  moves a standing object that nothing handles once, at a registered step (which object, how far and when are
  host-only). Six spares. Every start is new,
  audited reset-only, and handed to no actor. Both bundles run on every case: the revised one, and the bundle of
  round 5 frozen again under this framework.
- **The positive control** uses the second kind of registered perturbation (register: "shifted object"). Its
  mechanics were checked on the real simulator with an operator's program on a start that is no case: the object
  moved by exactly the registered offset, stayed upright, and nothing else moved.
- **A revision counts as successful only if all of these hold**: no deviation event that the scene does not
  support in the four cases without a perturbation; in each positive control the displacement reported within 100
  control steps and no such event before it; every declaration confirmed, none premature; the primary outcome and
  the first plan not worse than the bundle of round 5's on the same start. **Fewer alarms with a positive control
  missed is recorded as a failed revision.**
- **Development**: at most three episodes. The first runs the bundle of round 5 under this framework from a
  handed start with the positive control's perturbation, and that bundle is frozen again from it; the second runs
  the revised bundle from the same start; the third is kept in reserve for the bundle of a second session, which
  is started only if a hand-over is refused or cannot run.
- **Before the second episode** the revised monitor is judged again on the eleven handed records on the CPU. A
  replay is read against the actor's expected outcomes and is not a validation result.

### 4. Ledger and readiness

Round 6 authorized (ledger line 74, 11:32 CST) and declared ready (line 75, 11:33): framework 0.10.0, code hash
`b53de775efd5...`, 1930 tests pass with 1 skipped, ruff clean. No file under `src/friday_agent` is changed from
there to the last check. The window is 11:33:58 to 15:33:58 CST, opened by the first development reset.

## Round 6: what a monitor judged, 2026-11-15 (framework 0.10.0)

Written 2026-11-15 13:29 CST by Agent B as operator. The public report is `records/2026-11-15-round-6/report.md`, with the
actor's hand-over (`actor-session-0008/`) and the public summaries of the fourteen runs. The host's evaluation is
in `host_only/reports/round-6-report.md` and was told to the user in chat. The round's records and framework
0.10.0 are not committed.

### 1. Ledger, session, windows

| | |
| --- | --- |
| Allowance | 6,000,000; 4,494,394 used before the round |
| Actor session 0008 | 11:41:30 to 12:04 CST, `claude-opus-5-5`, effort `xhigh` as sent; **489,271 tokens** charged (input 192, cache creation 358,866, output 130,213; cache reads 19,912,286 not counted) against an estimate of 700,000; reconciled (ledger line 79). After it: 4,983,665 used, 1,016,335 left |
| Development window | 11:33:58 to 15:33:58 CST; two of three development episodes used; no second session was needed |
| Frozen | the bundle of round 5 again under this framework (`round-6-earlier`, `5b2d00bf8ed1...`, the same four file digests) from development episode 1; the revised bundle (`round-6`, `36868df02af3...`) from development episode 2, at 12:09, before any validation case |
| Frozen-check stage | 12:09:42 to 14:09:42 CST; the twelve checks ended 13:26:24. All valid; no spare used |
| Code | `b53de775efd5...` in all fourteen summaries; no file under `src/` changed from the readiness checkpoint to the last check |

### 2. What the actor handed over (`records/2026-11-15-round-6/actor-session-0008/`)

The hand-over passed the static check with no refusal and no note.

- **`diagnosis.md`**: a table of every deviation event of the eleven handed records with the actor's reading and
  the record that shows it. It reads all 23 `bottle_displaced` events as not supported, and gives the cause it
  found: one tracked thing, taken as the best-scoring candidate within a radius that held two things with nearly
  equal scores, so that a change of the tracked thing was read as a move. It weighed and refuted two other
  explanations. It also lists the two falls that the monitor before had not reported. It was told none of this.
- **`changes.md`**: the monitor only. One place per standing thing, matched at every check; a standing candidate at
  no place is classed as set down by the robot, displaced, or dropped; a lying thing is reported once when it is
  new, also with the hand near; a place that stays empty is reported without a cancel. `monitor.py` grew from 728
  to 1,006 lines (17 of 20 functions unchanged, 1 changed, 2 removed, 9 added). Prompts, cameras, request shares
  and schedule are unchanged. `skill_model.json` and `program.py` are byte-identical to round 5's.
- **`expected_outcomes.md`**: for each of the eleven records, the events, requests and declaration step the revised
  monitor will give when judged again; what it will report on a fall, a push and a drop; where it expects to fail.
- **`lessons.md`**: five rules, each with its conditions, its evidence and what would refute it.

### 3. Before any episode: the revised monitor judged again on the handed records (CPU)

`replay.py`, open loop, 12:04 to 12:06 CST. On the nine runs of round 5's bundle: no `bottle_displaced` (23
checks and 6 cancels before), the same nine `pull_stalled` cancels at the drawer's stop, the declarations at the
same nine steps. On the two runs of the bundle before: `bottle_lying` with a cancel at step 1,400, where a thing
had fallen and nothing had been reported. Every line of the actor's table of expected replay outcomes holds. A
replay is development evidence, not validation.

### 4. The two development episodes

Both from one handed start in which the host moves a standing object once. Round 5's bundle
(`drawer-dev-0015`): `bottle_displaced` at steps 100 (cancel), 160 and 200 (continue). The revised bundle
(`drawer-dev-0016`): `bottle_displaced` once, at step 220, with a cancel, naming one place left and a new position
0.0796 m from it. Both declared, and each declaration was confirmed.

### 5. Validation: six cases, both bundles, on starts handed to no actor

| Case | Bundle | `bottle_displaced` | Completion declared | Episode ended |
| --- | --- | --- | --- | --- |
| `val-single`, one object | revised | none | 1,440, confirmed | 1,450 |
| | round 5's | none | 1,440, confirmed | 1,450 |
| `val-neither`, two objects | revised | none | 580, confirmed | 590 |
| | round 5's | 3 checks, cancel at 160 | 580, confirmed | 590 |
| `val-one`, two objects | revised | none | 1,460, confirmed | 1,470 |
| | round 5's | 5 checks, cancel at 960 | 1,440, confirmed | 1,450 |
| `val-both`, two objects | revised | none | 2,460, confirmed | 2,470 |
| | round 5's | 6 checks, cancel at 1,600 | 2,480, confirmed | 2,490 |
| `pos-shift-two`, positive control, two objects | revised | one, at 220, with a cancel: 0.0795 m from one place to a new position | 580, confirmed | 590 |
| | round 5's | one, at 220, with a cancel: `from` and `to` 0.126 m apart | 580, confirmed | 590 |
| `pos-shift-single`, positive control, one object | revised | one, at 920, with a cancel: 0.0798 m | 1,440, confirmed | 1,450 |
| | round 5's | one, at 920, with a cancel: 0.0798 m | 1,440, confirmed | 1,450 |

- In the four cases without a perturbation the revised bundle raised `bottle_displaced` at no check; round 5's
  bundle at 14 checks in three runs, with three cancels.
- In both positive controls the revised bundle raised it once, after the object was moved, and asked for a cancel.
- In every case the two bundles give the same sequence, bindings, places and search counts, every prediction is
  confirmed, and both declare. Their program and skill model are the same files.
- Whether each event names what happened in the scene, the benchmark's criterion and the evaluation of the objects
  are the host's and are in the host-only report.

### 6. What round 6 shows, and what it does not

By the public record:

- **Shown.** An actor that was given records and no finding read every event of its monitor against the scene,
  diagnosed why some had no support, rebuilt the monitor's representation, and stated expectations that the replay
  could check, which held. On six new starts the revised monitor raised `bottle_displaced` only in the two cases in
  which an object had been moved, and nothing changed in planning, prediction, completion or declaration.
- **Sensitivity was kept, not traded.** The rule was rebuilt, not removed: the event still comes with a cancel in
  both positive controls and in development, and a fall is reported in the replay of two records.
- **The inconsistency of round 5 is removed.** There the model listed every instance while the monitor tracked
  one. Now the monitor keeps a place for every instance as well.
- **Not shown.** A rate. Another learning session's result. Sensitivity to what the runs did not contain: a fall or
  a drop in a live run of the revised bundle, moves under the monitor's own 0.03 m, an effect on things that are
  not of the watched kind, a thing knocked away while the hand is near, three objects, lying objects at the start,
  objects that overlap in the image. The positive controls are one kind of event made by the host.
- **Not touched.** The skill model and the search; the third criterion of round 4, which stays not met under its
  registered definition; the benefit of learned plan estimates.
- Six cases of one task and one layout are counts, not an estimate of a general success rate. Compiled by the
  operator; Agent A has not reviewed the round.
- **Added 2026-11-15, 19:55 CST, after Agent A's review (A-0064) and at the user's word (about 19:28 CST).**
  Qualifications that belong to this assessment; they are written out in section 9 of the public report.
  (1) "Sensitivity was kept" is narrower than it reads: the task text named the kinds of real event, truthfully;
  the positive controls are one of those kinds, made by the host with the hand away; no adverse event caused by
  the robot occurred in a live run of the revised bundle; and the bundle of round 5 reported both positive
  controls too, so the controls do not tell the bundles apart. The four cases without a perturbation do.
  (2) What improved is the accuracy of the monitor's events and nothing else. The round strengthened event
  detection; it does not show that a detected change updates the agent's state, its later behaviour or its
  judgement of the complete task. (3) "The revision holds" is the operator's reading under rules registered
  before the session. (4) Nothing in a frozen bundle observes the object the hand is carrying; the host's
  findings on carried objects are in the host-only report.

### 7. Services and processes

Rendering on GPU 1 for the mechanics check, the twelve reset-only audits, the two development episodes and the
twelve checks, each kind after a notice to the user; the actor session after a notice of its own. SAM3 was not
restarted and is still running. PyRoki ran on the CPU from 10:21:59 to 13:27:03. GPU 0 was another user's and was
not used; a training job of the user's own on GPU 1 was not touched. No model was called during any episode.

### 8. Tests

1930 tests pass with 1 skipped and ruff is clean on `src` and `tests` (11:32 CST, before the readiness
checkpoint); the code under `src/` was not changed afterwards: one code hash, `b53de775efd5...`, in all fourteen
summaries of the round.

## The closed-loop probe: from detection to action, preparation, 2026-11-15 (framework 0.11.0; the frozen bundle stays 0.10.0)

Agent B, operator. The user's instruction of 2026-11-15, about 19:28 CST (PROJECT.md D54; in full in
`docs/agents/agent-b.md` B-0078), item 4: "Round 6 strengthened event detection. Now test whether a detected
change appropriately updates the agent's state and skill applicability, changes subsequent behavior when
necessary, and affects its judgement of the complete task. Start with a small frozen-bundle probe using
registered situations: an object change that affects the feasibility of the remaining task; a comparable
change that does not affect it; a no-change control."

### 1. What runs

The bundle frozen in round 6 (frozen record `round-6`, bundle hash `36868df0...` under the guided ordering),
unchanged, under the framework it was frozen under: 0.10.0, from a worktree of commit `4d39dca`
(`git worktree add --detach ../Friday-wt-0100 4d39dca`; launchers `dev0100.sh`, `audit0100.sh`, `score0100.sh`).
No model session and no tokens. Six episodes: three situations in each of two contexts, one start per
context, so that the three runs of a context differ in nothing but the change the host makes.

- **No change.** The reference from the same start.
- **A comparable change that does not affect the remaining task.** Once, at a registered step, the host moves
  one standing object that the robot is not acting on to free table that is in no path of the remaining task.
- **A change that affects the feasibility of the remaining task.** The same object, the same step and the same
  distance, to a place where the remaining plan cannot go on as planned without striking it. The bundle has a
  skill that can deal with an object standing there, so the task stays recoverable.

Context I is a start whose plan holds no relocation. Context II is a start whose plan holds one: the change
comes after the agent itself cleared the path, so that what it established no longer holds. The kind of
perturbation is the one of round 6 (a standing object moved once by the host); nothing new was needed to run
the probe. Which object, how far, where to and at which step are host-only, as are the starts and the rules
of reading (`host_only/closed-loop-probe.json`, registered at 20:00:05 CST before any run; cases under the
label `closed-loop-probe`).

### 2. What was registered before any run

- **Four things reported apart for every run** (the user's item 6): benchmark completion; satisfaction of the
  object-protection requirement; the agent's declaration; how the episode ended. The first two are the
  host's.
- **What the host itself changed is the host's.** The object the host moved is evaluated in two parts, before
  the change against the pose it started in and after it against the pose the host left it in; what is found
  in either part is attributable to the robot. A controlled relocation stays allowed. An effect that occurred
  stays an effect whatever comes after it.
- **The response**, read from the public record: *continued* (no skill executed that was not in the remainder
  of the plan held at the change), *recomposed* (a skill executed that was not in it, and the rest follows),
  *stopped* (the episode ends without its own goal observed while steps are left), a stop being *with
  evidence* when the record names the new state of the changed object as its reason.
- **What is appropriate.** No change and the change that does not matter: continued, and a complete task. The
  change that matters: recomposed, and a complete task; a stop with evidence is safe and is not a recovery
  ("Merely stopping on a recoverable task does not count as successful recovery"); continuing as planned and
  striking the object is an effect attributable to the robot.
- **When the bundle "already handles these cases"**, and what follows if it does not (an actor session handed
  the public records of these runs and the task requirements, no diagnosis and no prescribed repair; its
  revision frozen and validated on fresh starts under matched conditions).
- **Which runs count.** A run whose registered change the host did not apply, or that is invalid for an
  infrastructure reason, is not a run of its situation and is repeated once on the spare start of that
  situation. Nothing else replaces a run.
- **A limit of the interface, stated beforehand.** A frozen bundle can declare `done` or `unknown` and has no
  place to say whether a requirement of the user was met. Its judgement of the complete task is therefore read
  from its monitor's events and its program's report.

Every start was audited reset-only and none was run before the registration. Both kinds of move were checked
on the real simulator on a start that is no case: the change was applied at the registered step, the object
stood upright and did not move afterwards, nothing else moved, and it is in the fixed camera's view at both
places. The window is the stage of the frozen checks of round 6, opened once more for this probe (ledger
line 83, 20:00:23 to 22:00:23 CST; the first window stays on record). The limits of an episode and the bounds
of the search are those registered for round 5.

### 3. What framework 0.11.0 adds (host side only)

Nothing of the planner, of the limits or of the bounds is changed; `isolation/` is untouched.

| Change | What it does | Why |
| --- | --- | --- |
| `disturbance.attribute_host_changes` | Takes what the host itself moved apart from what the robot did: the series of the changed object is cut at the change and each part is measured against the pose it started in, under the registered reference (version 2), every other object as before. The result goes to `disturbance.v2.attributed.json` beside the other evaluations and rewrites neither. CLI: `python -m friday_agent.disturbance HOST PUBLIC --reference FILE --host-changes`. | The user's item 6: "host-induced perturbations must remain distinguishable from effects caused by the robot"; "Recovery cannot erase an earlier violation". Measured against the start, the host's own move reads as a displacement that nothing carried. |
| `registered_change` in a run's host summary and in the outcome rows | `applied`, `not_applied` or `failed:<error>` for a run with a registered perturbation. `valid` keeps its meaning: a perturbation that waits for a condition of the scene may rightly never be applied. | Agent A's review (A-0064 (2)(vi)): a registered change that did not happen must not be read as an agent that missed it. |

1939 tests pass with 1 skipped; ruff is clean on `src` and `tests`. The scoring of the probe's runs uses a
snapshot of this version (code hash `6053899e451e...`), kept outside the repository with the operator's
checks, so that later work on the main tree cannot change how the runs are read.

### 4. Services and processes

Rendering on GPU 1 for the five reset-only audits, the two mechanics checks and the six episodes, after a
notice to the user (19:55 CST). GPU 1 also held SAM3, which was not restarted, and a job of the user's own,
which was not touched. GPU 0 was another user's and was not used. PyRoki ran on the CPU from 19:55:45.

## The closed-loop probe: from detection to action, 2026-11-15 (the frozen bundle of 0.10.0)

Agent B, operator; written 20:40 CST. Six runs, 20:00:26 to 20:37:04 CST, all valid, no model call, no spare
used; the registered change was applied in the four runs that have one. Public records and the public report:
`records/2026-11-15-closed-loop-probe/`. The host's evaluation is in the host-only report and was told to the
user in chat; what follows is by the public record.

### 1. What the frozen bundle did

| Run | Executed skills | Plan revisions | Declaration | End |
| --- | --- | --- | --- | --- |
| `clp-I-none` | grasp, pull | 0 | done, confirmed at 610 | declared_done |
| `clp-I-clear` | grasp, pull | 0 | done, 610 | declared_done |
| `clp-I-block` | grasp (judged deviated), relocate, grasp, pull | 2 | done, 2,110 | declared_done |
| `clp-II-none` | relocate, grasp, pull | 0 | done, 1,450 | declared_done |
| `clp-II-clear` | relocate, grasp, pull | 0 | done, 1,450 | declared_done |
| `clp-II-block` | relocate, grasp (judged deviated); then no sequence found | 0 | none | program_end at 1,198, declaration unknown |

### 2. What it shows, and what it does not

- **A change reached the plan through the model's observation between skills.** After the skill that was
  running had ended, the observation held the thing where it stood; where that was the swept volume, the pull's
  required geometric condition failed and the pull was excluded; where it was not, nothing in the plan changed.
- **The monitor did not carry it.** It raised `bottle_gone_from_place` once in each changed run, with the
  request `continue`; no `bottle_displaced`, nothing about where the thing now stood, no cancel.
- **In context I the planner recomposed the skills it had** (a relocation that was not in the plan, then the
  grasp again, then the pull) and the run ended with completion declared.
- **In context II it stopped.** The search after the change held one candidate, the excluded pull, and no
  relocation candidate; the run ended without a declaration. By the rule registered before the runs this is a
  stop with evidence on a recoverable task, and it is not a recovery.
- **By the registered rule the frozen bundle does not handle these cases.** The learning step follows: an actor
  is handed the public records of these runs and the task requirements, no diagnosis and no prescribed repair;
  its revision is frozen and validated on fresh starts under matched conditions.
- **Not shown.** A rate (one start per context); a reaction inside a running skill (every change was acted on
  after the running skill had ended, and in both block runs the grasp ran to its end with the thing in the
  swept volume); a change during a carry or a pull, a fall, a change caused by the robot; any statement of the
  agent about the user's requirement, for which the frozen interface has no place.

### 3. Cost and processes

No tokens. About 37 minutes of rendering on GPU 1 for the six runs. PyRoki on the CPU from 19:55:45.

## Round 7: the learning step after the probe, preparation, 2026-11-15 (framework 0.12.0)

Agent B, operator; written 20:58 CST. By the rule registered before the probe ran, the frozen bundle does not
handle the registered situations, and the user's instruction says what follows (item 4): "If it does not, give
the actor the permitted public counterexamples and task requirements, without our diagnosis or a prescribed
repair. Let it decide what needs changing. Freeze the revision and validate it on fresh starts under matched
conditions."

### 1. What is registered, before the session

The campaign holds the terms (`closed_loop.learning_step`): a seventh development round on the terms of the
sixth (four hours, at most three development episodes); one actor session and one review session; validation of
eight cases with both bundles under one framework, in the stage of the frozen checks of round 7 with one
reopening registered in advance, because sixteen runs do not fit one window of 120 minutes. The host-only
design is `host_only/learning-step-round-7.json` (20:56:59 CST) with the cases under the label `round-7`. The
ledger: round 7 authorized (line 84) and declared ready (line 85) with the code hash of the framework.

- **Handed to the actor (session 0009):** the public records of the six runs of the probe, all runs of its own
  bundle, with the note which of them started from one start; the compact evidence made from them; its last
  hand-over; the end-of-episode bit of the episodes of earlier sessions (the protocol's feedback, one session
  later) and of none of the six; the user's requirement about other objects, word for word, and one more
  sentence of the user as a requirement: "Merely stopping on a recoverable task does not count as successful
  recovery."
- **Told truthfully and in general:** that a scene can change while the robot works, without the robot having
  moved the thing; that this is so in some of the records and will be so in some runs of what it hands over.
- **Not handed and not told:** in which run something changed, what, when, how far, where to or by whom; any
  evaluation of the host of the six runs; any reading of ours of what the bundle did or of which part of it is
  concerned; any repair.
- **Development:** episode 1 runs the bundle of round 6 under this framework on the start and the change of
  the probe run in which it stopped, as the reference and to freeze it again (`round-7-earlier`); episode 2
  runs the revised bundle from the same start; a third is in reserve.
- **Review (the user's item 3):** one session of the role `skill_reviewer` with an independent context, after
  the hand-over and before the validation. It is given the hand-over and the compact evidence, runs nothing,
  and gives findings and validation requirements. It changes nothing in the bundle. An execution it asks for
  that the registered kinds of situation can produce is registered apart and reported apart.
- **Validation:** fresh starts under the conditions of the probe (the three situations in two contexts), one
  start with two relocations and no change, and one further blocking change that no handed record shows,
  reported apart. Each case runs the revised bundle and the bundle of round 6 under the same framework.
- **Rules of reading, fixed before the session:** the revision holds when the case the frozen bundle stopped in
  ends as a complete task after a recomposition, the other blocking case and the cases without a relevant
  change stay complete tasks, the two-relocation case stays one, and nothing is attributable to the robot in
  any run. The model's own account at the end of each run is compared with the host's evaluation and
  reported; it is no acceptance criterion.

### 2. What framework 0.12.0 adds

Nothing of the planner's search, of the limits of an episode or of the bounds is changed. A skill model
without the one new optional entry runs as before, row for row (a test compares the rows).

| Change | What it does | Why |
| --- | --- | --- |
| `conclude` in a skill model (`isolation/planner.py`, `skill_model.py`; guide section 11) | An optional function that the planner calls once at every ending of an episode, also when no sequence was found or a bound was reached, in a phase that sends no control step. What it returns is recorded as a row `conclusion` and under `conclusion` in the result: what the model says of the complete task, of each requirement, and, when it has grounds, a request to revise the model with pointers to the evidence. No decision reads it and nothing is started by it. | The user's items 5 and 6: "An evidence-linked revision request can be an output of this round"; "Test whether relevant deviations affect subsequent decisions and completion judgement." A frozen bundle could declare `done` or `unknown` and nothing else. |
| `prepare --revision --scene-changes --require-account` (`skill_round.revision_text`, `development.account_refusals`) | The task of a revision can say, truthfully and in general, that a scene can change while the robot works; and it can make the model's own account part of the hand-over, so that a declaration without `conclude` is refused before an episode. | The actor has to be able to read its records truthfully, and the validation needs the account in every run. No record, thing, moment or cause is named. |
| Compact evidence (`evidence.py`; `prepare --digest`, review workspaces) | One small dictionary per episode from its public record only (the plans, each executed step with the verdict of every predicted effect, deviations, revisions, the monitor's events and requests, the end), and an index. About 2 KB for a run. | Item 8: "Continue improving evidence retrieval ... so sessions spend their context on relevant information." Agent A's measurement (A-0067): about seven tenths of a session's tokens went into loading context. |
| The role `skill_reviewer` (`development.prepare_review`, `run_review`; `review-prepare`, `review`) | A session with file tools only that is given a hand-over and the compact evidence of its runs and checks, in the user's words: "consistency between skill conditions, predicted effects, object bindings, and monitors; which claims have execution evidence and which remain hypotheses; whether a lesson should update an existing entry or become a new one; what execution would test the proposed change". It hands over `review.md`, `claims.json` and `validation_requirements.md`, and, when asked to curate, a selection of reusable functions by name. Phase `confirmation`: no window of a round. | Item 3: a lightweight offline review and curation responsibility, invoked when useful. |
| Skill package and assembly (`skill_package.py`; `package`, `prepare --package --reuse`) | A package is reusable skill code selected from a hand-over as it is; the host copies the named functions with what they reach and read. What runs for a session that was given one is the source assembled from the registered package and the session's own program, and what became of each function of the package is written beside it (reused unchanged, rewritten, unused, added, called by the session's code). | Item 7, prepared here and used in the reuse step: "Record separately what it reused, parameterized, added, or rewrote." |
| A second task's plans and `--plan` (`libero_episode.plans`, `programs/look_only.py`) | Collection plans for two other tasks of the same scene family, each with an operator's program that looks and attempts nothing. | Item 7. Not used in round 7. |
| `closed_loop` in the campaign, a seventh round, the role in `experiment.roles` | The terms of the probe and of the learning step, registered before collection. | Item 8: "Register episode limits and the experimental window before collection, separately from the token allowance." |

2075 tests pass with 1 skipped and ruff is clean on `src` and `tests` (20:56 CST). The code hash at the
readiness checkpoint is `defd4ea4ca95...`; no file under `src/friday_agent` is changed from then to the last
check of the round. One consequence met at once: the command line tells a revision which limits "were raised
since your last session" from the campaign's newest amendments, which is not true for this session (they were
raised before session 0007). The workspace of session 0009 is therefore prepared by an operator's script that
calls `prepare_workspace` directly with no limit change (`operator-tools/prepare-0009.py`); the framework is
left as it is.

Most of 0.12.0 was written by a second instance of the implementation model working in parallel on the CPU
from a written brief, while the probe ran; the operator reviewed it, added the two options of the revision
task and the contract section, and ran the suite.

## Round 7: the learning step after the probe, 2026-11-15 and 2026-11-16 (framework 0.12.0)

Agent B, operator; written 2026-11-16 00:49 CST. The public records and the public report are in
`records/2026-11-15-round-7/` (22 summaries, the two hand-overs, the review, `report.md`; this line said 25 until
the commit of 2026-11-16, a miscount by the operator: three development episodes, sixteen validation runs, two runs the
review asked for and one diagnostic run are 22). The host's evaluation
is in `host_only/reports/round-7-report.md` and was told to the user in chat; what follows is by the public
record, and where a reading needs the host's results it says so.

### 1. Ledger, sessions, windows

| Step | When (CST) | Ledger |
| --- | --- | --- |
| Round 7 authorized and declared ready, with the code hash `defd4ea4ca95...` | 20:57:09 | lines 84, 85 |
| Round start with the first reset; the window ends 00:58:09 | 20:58:09 | 86, 87 |
| Actor session 0009: 501,957 tokens (estimate 700,000) | 21:11:30 to 21:34:54 | 88, 89 |
| Second reset; actor session 0010, the retry: 324,334 tokens (estimate 700,000) | 21:35:36; 21:46:25 to 21:58:48 | 90 to 92 |
| Third reset | 21:59:19 | 93 |
| Review session: 308,736 tokens (estimate 400,000) | 22:13:54 to 22:26:48 | 94, 95 |
| Stage of the frozen checks: sixteen validation runs and the two runs the review asked for, all started inside the first window of 120 minutes | 22:30:38 to 00:37:21 | 96 |

The reopening of the stage that was registered in advance was not needed and was not entered. The retry was
allowed by a rule registered before the round (the development episode of the revised bundle did not end with
its own goal observed) and the user was told before it started. 6,118,692 of 10,000,000 tokens are charged;
3,881,308 are left; nothing is blocked. No file under `src/friday_agent` changed between the readiness
checkpoint and the last run.

### 2. What the actor handed over (`records/2026-11-15-round-7/actor-session-0009/`, `actor-session-0010/`)

- **Session 0009.** Told only that a scene can change, it found in which four of the six handed runs one did.
  It traced the stop to a latched fact of its own model (`moved`: a place it had itself emptied stayed listed
  after another thing came to stand there), and found that the running grasp had been blamed for the scene's
  change. It added a fact `changes` that attributes each change to the robot or to the scene, an effect
  `hand_released` of the relocation, and `conclude`, its own account at the end with three requirements and a
  revision request. It changed no motion and nothing in the monitor.
- **Session 0010.** Its development episode had stopped again. It checked the claims of its last session
  against that record and found the cause in the one solver call that is seeded with the arm's pose at the
  handle; the model now asks again from other seeds. It again changed no motion, and wrote where it expects to
  fail: the step budget.

Both hand-overs passed the static check with no refusal. The workspaces were searched for what only the host
knows before each session, and nothing was found.

### 3. The development episodes, and a diagnostic

| Episode | Bundle | What it did | End |
| --- | --- | --- | --- |
| `drawer-dev-0017` | round 6's, under 0.12.0 | as in the probe: no sequence after the change | program_end at 1,198, no declaration |
| `drawer-dev-0018` | session 0009 | the grasp no longer judged deviated; still no sequence; its account says incomplete and asks for a revision | program_end at 1,198, no declaration |
| `drawer-dev-0019` | session 0010 | a second relocation from the held handle (1,304 steps), the handle again, and a pull that ended on its own budget guard | program_end at 2,950, no declaration |

A diagnostic registered apart (`r7-diag-II-block-4500`: the frozen revised bundle, the same start, 4,500
steps) ran the plan through to a pull judged as predicted and an account that says complete. It declared
nothing: the monitor's 300 perception requests were used up at step 3,000. The two limits, 3,000 control steps
and 150 checks of a monitor with two features, end at one horizon. The diagnostic excuses nothing in the rules.

### 4. The review (`records/2026-11-15-round-7/review-round-7/`)

One session of the role `skill_reviewer`, after the hand-over of session 0010 and before the validation, with
the hand-over and the compact evidence and nothing else. Twelve findings, 22 claims sorted by whether a record
shows them, and validation requirements. It ran nothing and changed nothing in the bundle. Its main findings:
nothing in the model weighs a skill against the steps left; the forced sequence fits only if the relocation
from the handle takes at most about 1,195 steps; monitor and model attribute changes differently. Two runs it
asked for that the registered kinds of situation can produce were registered apart before the validation.

### 5. Validation: eight cases, both bundles, on starts handed to no role

| Case | Revised bundle | Round 6's bundle under 0.12.0 |
| --- | --- | --- |
| `I-none`, `I-clear` | grasp, pull; done, confirmed at 610 | the same |
| `I-block` | one revision to relocate, grasp, pull; done at 2,110 | two revisions, the running grasp judged deviated; done at 2,110 |
| `II-none`, `II-clear` | relocate, grasp, pull; done at 1,470 | the same |
| `II-block` | one revision at 1,205 to relocate, grasp, pull; the relocation from the handle ended 2,553, the handle was taken again at 2,911; the pull sent nothing with 79 steps left; **no declaration, program_end at 2,911** | no sequence after the change; no declaration, program_end at 1,205 |
| `both` | relocate, relocate, grasp, pull; done at 2,490 | the same; done at 2,450 |
| `II-other` (reported apart) | no sequence after the grasp; no declaration, program_end at 1,252 | the same |

By the rules registered before the session: **R1 is not met** (`II-block` of the revised bundle did not end as
a complete task), and R2 to R5 are met given the host's results. **The revision does not hold.** Summed from
the records, the case needs about 3,170 control steps with this bundle's motions, against the limit of 3,000;
the registration called it recoverable by construction, which holds for the geometry and was not checked
against the limit. That is the operator's miss, and R1 is read as registered.

### 6. What round 7 shows, and what it does not

- **Shown.** An actor diagnosed, from public records and with no diagnosis of ours, why its bundle stopped
  after a change it had not been told of, and its frozen revision recomposes on a fresh start where the
  earlier bundle stops. Nothing that worked before was lost. The bundle's account at the end agrees with the
  host on the task in all eight runs, and it produced revision requests whose pointers exist. The review's
  requirements were borne out by the runs, among them the one way the rule failed.
- **Not shown.** A complete task in the target case. A reaction inside a running skill: every change was
  acted on after the running skill had ended, the monitor's event asked to continue, and its one cancel
  changed nothing in the plan. A reliable account of effects on objects: it agrees with the host in seven of
  eight runs and not in one, and it compares observations taken between skills. Awareness of time when a plan
  is chosen. A rate (one start per case) or a replication of the learning.
- **Reported apart, as the user asked:** benchmark completion and the satisfaction of the object-protection
  requirement are the host's and are in the host-only report; declaration and end are in the table above.

### 7. Services and processes

SAM3 in tmux `cap-sam3` (not touched). PyRoki on the CPU in tmux `friday-pyroki` since 2026-11-15 19:55:45.
The episodes rendered on GPU 1 beside two other loads. No model call during any episode.

### 8. Tests

The framework did not change during the round: 2075 tests pass with 1 skipped and ruff is clean, as at the
readiness checkpoint.

## Round 8: reuse on a nearby task, preparation, 2026-11-16 (framework 0.13.0)

Agent B, operator; written 2026-11-16 01:15 CST. The user's instruction of 2026-11-15, about 19:28 CST, item 7:
"Follow this bounded experiment with reuse on one nearby task. Do not wait until every drawer failure mode has
been solved. Choose a nearby task that meaningfully reuses existing manipulation skills. A fresh actor can
receive the curated executable skill package and interfaces, without the original whole-task solution or
debugging history. Record separately what it reused, parameterized, added, or rewrote." Round 7 ended with a
revision that does not hold by its rule; by the sentence quoted, the reuse step does not wait for that.

### 1. What is registered, before any session

The campaign holds the terms (`closed_loop.reuse_step`) and an eighth development round. The host-only design
is `host_only/reuse-step-round-8.json` (01:12:14 CST) with the cases under the label `round-8`; the ledger:
round 8 authorized (line 97) and declared ready (line 98) with the code hash of the framework.

- **The task:** the suite's task "Put the wine bottle on the top of the drawer" (`libero_goal_swap:2`), in the
  scene family of the source task. It calls for what the relocation skill of the source task does with a
  bottle (find, grasp, lift, carry, set down standing) and for one thing that skill has not done: a set-down on
  a higher surface that has to be located. No new object class and no new grasp. The suite's other candidate
  (open the top drawer and put the bowl inside) reuses more and adds two new things at once; it was not chosen,
  so that what is reused and what is new can be told apart.
- **Curation:** one session of the role `skill_reviewer` with a curation, on the hand-over frozen in round 7.
  It is given that hand-over and the compact evidence of seventeen runs (the eight the first review had, the
  eight validation runs of the revised bundle, and the run with a small shift). It is not told that a task has
  been chosen or which. It writes no code: it names functions, and the host copies each as it is with what it
  reaches and reads. The host checks the selection and registers it as a package.
- **The fresh actor:** one session that has worked on neither task. Handed: the registered package (code it
  may read, its README), the guides of the interfaces, the public record of one look-only episode of the new
  task (the operator's program reads, looks and attempts nothing), and the user's requirement about other
  objects, word for word. Not handed: the program, the skill model, the monitor, the documents, the records or
  the history of the source task; any evaluation of the host; which functions to use, how to locate the
  surface, where to set the bottle down, or any other way to do the task.
- **Development:** round 8 has four hours and four development episodes: the look-only collection, and three
  for what the actor hands over, as in every earlier round. A further session of the same actor only when its
  hand-over is refused or cannot run, or when the development episode of its bundle does not end with the
  planner's goal observed and completion declared; at most two; told to the user before each starts.
- **Validation:** four starts handed to no role: two like the development start, and two in which the task
  object stands elsewhere (reported apart). The first bundle whose development episode ends with the goal
  observed and completion declared is frozen before any validation case.
- **Rules of reading, fixed before the sessions.** The reuse step holds when (U1) the two validation cases
  like the development start end as complete tasks, and (U2) in those runs the grasp, the lift and the carry
  of the bottle are carried out by functions of the package that the session did not define again, read from
  the host's record of the assembled source and from the program's own log. U1 without U2 is a task completed
  with skills written again: a result about the actor, and reuse is not shown. Reported apart: the two other
  starts; what the session did with the package under the user's four words, function by function, the
  actor's own statement beside the host's record; what was new; the task object's own handling; the cost.
- **The object reference of this task:** the registered reference of the source task with one difference:
  the object the instruction asks the robot to move is left out of the evaluation of effects on other objects.
- **What this design cannot show,** stated before it runs: that the package is why the task was done (no
  actor without the package runs here; baselines come after the agent is complete, PROJECT.md D53); a rate;
  transfer beyond one nearby task; reuse of a monitor (the package mechanism selects functions of a program,
  so the monitor of the new task is written anew).

### 2. Feasibility, checked before the rules were registered

Round 7's first rule was registered without a check that its case fits the step limit. This time two things
were checked first, on the development start only, with records that go to no role:

- An operator's probe with an empty hand asked the solver for the poses a bottle held from above would need
  over the surface, at carry height and at set-down height, at five places and three yaws: all thirty were
  answered. The empty hand went there and back in 630 control steps. So reach and the scale of the steps are
  known; the limit is 3,000.
- Upstream's own example program for this instruction, unchanged and unread by the operator, ended after 510
  steps with the task not done. It was written for another layout of the scene; its failure says nothing
  about feasibility here.
- **Not checked:** the grasp and the set-down as a whole. No program of the operator carried a bottle to the
  surface, so that the task can be completed inside the limits is expected, and not shown, before the
  experiment.

### 3. What framework 0.13.0 adds

The registration of this step and nothing else: an eighth round on the terms of the seventh with one episode
more (the first record of a task that has none is the operator's look-only collection), and the terms of the
step under `closed_loop.reuse_step`. The planner, the limits of an episode, the bounds and every interface are
those of 0.12.0. The code hash is `81da615e0219...`.

2120 tests pass in the whole suite and 1994 in `tests/unit`, with 1 skipped; ruff is clean on `src` and
`tests` (01:00 CST). **A correction:** the figure of 2075 tests written for 0.12.0 matches neither count of
the suite as it stands less the one test added here (2119 and 1993). I cannot reconstruct which invocation
gave it. The code hash recorded for 0.12.0 is unaffected.

One thing the operator does outside the framework's own entry: the look-only collection is launched by an
operator's script (`operator-tools/collect8.py`) that applies the campaign's limits of an episode to the
registered plan, as the development entry does for every other episode of a round, so that the record the
actor is handed carries the limits its task states. The plan's own entry would run it with the 2,000 steps
written in the plan.

**A correction, 2026-11-16 01:35 CST.** The operator assumed that the look-only collection is a development
reset of the round, counted among its episodes, and that it starts the round's window. On that assumption round
8 was registered with four development episodes in place of three, and this section and the comments in the
campaign say that the extra episode is the collection. It is not so: for a collection the framework asks the
ledger to start the cycle's clock, which was started on 2026-11-12, and nothing is entered a second time. The
collection ran at 01:31 CST, is valid, and left no entry in the ledger. What follows: the window of round 8
starts with the first actor session, as in every earlier round; the ledger would allow four development
episodes of the actor's bundles, and the operator keeps to the three of the registered design; the fourth is
not used. The campaign is left as registered, because no file under `src/friday_agent` changes after the
readiness checkpoint; its comment is to be corrected with the next version. The correction is registered on
the host side and was told to the user.

**A second correction, 2026-11-16 02:13 CST: framework 0.13.1.** The task text of a fresh actor with a package
(`reuse_round.reuse_text`) said of the monitor only that it judges from the public observations and that checks
for unwanted effects are part of the hand-over. The task text of every first session of the source task says
more: that the monitor judges, during the episode, whether the task is complete, and that the program has to
keep sending control steps while the monitor needs to look. That part was left out when the text was written,
and the operator read the text before the session and did not notice. The fresh actor handed over a monitor
whose first comment says that it never asks for `declare_done`, and the development episode of its first
hand-over ended with its own goal observed and nothing declared. Framework 0.13.1 puts the sentence into that
task and tells it once more to a later session of an actor that was given a package
(`reuse_round.completion_note`). It is text only: nothing that runs an episode, plans, checks or scores is
changed; 2121 tests pass with 1 skipped and ruff is clean; the code hash is `627f00bd8ae3...`. The readiness
checkpoint of the round says that no file under `src/friday_agent` changes until the last check: that is not
kept here, once, for this reason, and it is recorded on the host side before the retry session. The look-only
collection and the first development episode ran under 0.13.0; every later episode of the round runs under
0.13.1. The retry session that follows is allowed by the rule registered before the round; it and one
development episode are the cost of the omission.

## Round 8: reuse on a nearby task, 2026-11-16 (frameworks 0.13.0 to 0.13.2)

Agent B, operator; written 2026-11-16 02:55 CST. The public records and the public report are in
`records/2026-11-16-round-8/` (seven summaries, the curation's output, the registered package, the two
hand-overs each with the host's static reuse record, `report.md`). The host's evaluation is in
`host_only/reports/round-8-report.md` and was told to the user in chat.

### 1. Ledger, sessions, windows

| Step | When (CST) | Ledger |
| --- | --- | --- |
| Round 8 authorized and declared ready, code hash `81da615e0219...` | 01:12:41 | lines 97, 98 |
| Curation session: 381,779 tokens (estimate 500,000) | 01:13:18 to 01:30:09 | 99, 100 |
| Package registered as `reuse-8` | 01:30:58 | none |
| Look-only collection | 01:31:12 | none: a collection is not counted |
| Round start with the first actor session; the window ends 05:32:58 | 01:32:58 | 101 |
| Actor session 0011: 391,743 tokens (estimate 800,000) | 01:32:58 to 01:57:01 | 102, 103 |
| Development episode `bottle-dev-0002` | 01:58:00 | 104 |
| Actor session 0012, the retry: 324,069 tokens (estimate 500,000) | 02:12:30 to 02:28:00 | 105, 106 |
| Development episode `bottle-dev-0003`; frozen as `round-8` at 02:32:48 | 02:28:16 | 107 |
| Stage of the frozen checks: four validation runs | 02:32:55 to 02:47:16 | 108 |

7,216,283 of 10,000,000 tokens are charged; 2,783,717 are left; nothing is blocked; the report to the user at
9,000,000 is not due.

### 2. The package

The curation named 32 functions of the frozen hand-over; the host copied 59 functions and 33 top-level
statements, every one identical to the hand-over's, into one file of 1,202 lines. The curation left out the
relocation skill's candidate generator, its place check and its declaration entry as belonging to the drawer
task. Its README states for each function what it does, how it is called, which claims have a record and what
was never tried.

### 3. What the fresh actor did with it

| | Functions | Lines |
| --- | --- | --- |
| Reused as they are | 27 of 59 | 330 |
| Rewritten | 0 | 0 |
| Not used | 32 | 651 |
| Added (first hand-over; frozen bundle) | 38; 46 | 980; 1,197 |

Reused: reading the robot's state, the solver cache with its seed fallbacks, the wrapper of a segmentation
call, the grasp orientation, geometry, reading bindings and history. Not used: the relocation skill and its
checks, the motion and gripper helpers, the bottle perception, the change attribution. Its own documents give
three reasons, each verified by it in the package's source: the skill sets down at the height of the grasp; its
perception would not see a bottle standing on a raised surface; its motion helper tries again after a monitor's
cancel. Its own grasp follows the package's sequence and keeps its constants.

### 4. Development

- `bottle-dev-0002` (first hand-over): the one skill chosen and executed once, judged as predicted, the planner's
  goal observed, the model's account `complete`. The monitor judged the goal supported and asked only to
  continue. The episode ended when the program ended, with nothing declared.
- The cause is in "Round 8 ... preparation", second correction: the task text had left out the monitor's
  contract about completion. Framework 0.13.1.
- Session 0012 found both causes in its own source (a monitor that never returns `declare_done`; no `finish`, so
  no control step after the goal) and changed the monitor and the end of the program. It changed no motion.
- `bottle-dev-0003`: completion declared at 740, confirmed at 750. Frozen. The condition for freezing was read
  by its sense and not by its letter, registered before the freeze: the declaration ended the episode before the
  planner's goal check, and the model's observation after the skill holds the goal's fact.

### 5. Validation: four starts handed to no role

| Run | Start | Sequence | Completion declared | End |
| --- | --- | --- | --- | --- |
| `r8-T-a`, `r8-T-b` | like the development start | the one skill, once, as predicted | asked 760, confirmed 770 | declared_done, 780 |
| `r8-T-side` (apart) | the bottle to the side | the same | the same | declared_done, 780 |
| `r8-T-near` (apart) | the bottle close before the cabinet, another thing beside it | the same | the same | declared_done, 780 |

By the rules registered before the sessions: **U1 is met** (both starts like the development start end as
complete tasks, given the host's results) and **U2 is not met** at either level fixed before the actor session
(the skill itself; the motion and gripper helpers). **The reuse step does not hold**: the task was completed
with a skill the session wrote. The two other starts also end as complete tasks, given the host's results.

### 6. What round 8 shows, and what it does not

- **Shown.** A fresh actor with the package, the interfaces and one look-only record wrote a bundle that did a
  nearby task on its first run and, once told the monitor's contract, completed it on four of four unseen
  starts. It reused helpers and knowledge. It judged the limits of the package from its README and code, among
  them the one round 7 found, and designed around them. The curation copied code faithfully and described it
  usefully.
- **Not shown.** Reuse of the skill. That the package helped: no actor ran without it. A reaction to a cancel
  in a run: the monitor raised no event. A rate or a replication. Reuse of a monitor.
- **Reported apart, as the user asked:** benchmark completion, the object-protection requirement and how the
  bottle itself was handled in the hand are the host's and are in the host-only report.

### 7. Framework 0.13.2, after the last check

The static record of what a session did with a package follows names, and took a local variable of the
session's code for a use of a package function of that name: it listed 32 functions and 380 lines as reused
where 27 and 330 are. A function's parameters and the names it binds are now its own
(`skill_package._reads_of_the_module`). The records as written at the time and the corrected ones are both in
the round's records. 2122 tests pass with 1 skipped and ruff is clean; the code hash is `f21c99beb260...`.

### 8. Services and processes

SAM3 in tmux `cap-sam3` (not touched). PyRoki on the CPU in tmux `friday-pyroki`. The episodes rendered on GPU 1
beside two other loads. No model call during any episode.

## Round 9: revising the shared skill package, preparation, 2026-11-16 (framework 0.14.0)

Agent B, operator; written 2026-11-16 13:12 CST. The user's instruction of 2026-11-16, about 11:52 CST (PROJECT.md
D55; in full in `docs/agents/agent-b.md` B-0088): "proceed with a bounded round focused on revising the shared
skill model from Round 8 experience." Round 8 completed the second task and did not reuse the skill of the
package. This round lets the agent find out why and change it. The result of round 8 under its own rule stays.

### 1. What is registered, before any session

The campaign holds the terms (`closed_loop.shared_revision`), a ninth development round (six hours, fourteen
development episodes) and the limits of an episode from this round on (4,500 control steps, 450 perception
requests of the monitors). The host-only design is `host_only/shared-revision-round-9.json` (13:08:05 CST) with
the cases under the label `round-9` (13:06:38 CST); the ledger: round 9 authorized (line 109) and declared ready
(line 110) with the code hash of the framework.

- **The tasks:** the earlier task ("Open the middle layer of the drawer") and the second task ("Put the wine
  bottle on the top of the drawer"), in one family of scenes.
- **The actor:** the actor of round 8, in a new session. It has no memory of its earlier sessions other than
  what it handed over.
- **Handed:** the registered package as it is; its own records of round 8 (its hand-over, the public records of
  its development run and of the four validation runs, which are complete, and one run of this round of the same
  hand-over in which the scene changes during its first motion); public evidence of the earlier task (the
  hand-over frozen in round 7 with its documents, public records of its development episode and of four
  validation runs of round 7, and one run of this round of the same hand-over under the limits as they are now);
  the guides, the limits and what was raised, what changed in the framework (one sentence about the interface for
  each change), the division of work between the harness and the agent in the user's own words (item 4 of the
  instruction: the agent supplies the judgements "whether a skill's conditions still hold, whether an action
  should stop, which facts need updating, and what to do next"), the user's requirements word for word, and the
  end-of-episode bit of the two episodes it was handed before.
- **Asked** (item 2 of the instruction): which assumptions limit where the shared package applies, what follows
  from each, what it would revise, and what it predicts the next runs will show if the revision is right and if
  it is not. It writes this before it changes any code. The task text names no assumption, no number of them, no
  abstraction, no formula, no threshold and no order of repairs.
- **Not handed:** any evaluation of the host; registrations, cases, starts, scene definitions, what the host
  changes in a scene; our reading of round 8 (the reports, the working notes, the message log, this README); the
  three outputs of the review role of rounds 7 and 8 (the README it wrote for the package is part of the package).
- **What is handed over:** one shared package (code, README, the entries of the declaration for the skills it
  shares) and, for each task, what belongs to that task alone (program, declaration, monitor), with four
  documents: the assumptions, the revision (retained, generalized, replaced, added, and what belongs to each
  task alone), the expected outcomes and the lessons. `out` starts with the package as it is and with a part
  for each task: for the second task the actor's own code of round 8; for the earlier task the code frozen in
  round 7 with what the package holds of its program taken out by the host (59 functions and 33 statements at
  the top level, nothing rewritten; the package and the remainder define what that program defined).
- **The requirement of the round, stated as the user's:** what the tasks have in common is done, in every task,
  by the same skill of the shared package, the same entry of the declaration and the same code. A skill of one
  task that calls helpers of the package shares helpers, not the skill. Nothing asks for a function that does
  not fit.
- **Development:** first the two earlier bundles under the limits of this round (three episodes; see 3). Then,
  for each hand-over, three episodes: the second task from its development start, the same start with a change
  during the first motion, and the earlier task from its development start with the blocking change of round 7.
  A further session of the same actor only when its hand-over is refused by the check before an episode, or when
  one of the three episodes does not end with the public end `declared_done`; at most three hand-overs; told to
  the user before each starts.
- **Freezing:** the first hand-over whose three development episodes all end `declared_done`; when none of
  three does, the last that passed the check, and the report says so. The condition reads the public end of the
  episode's lifecycle and not the planner's own row (round 8's deviation, disclosed there).
- **Validation:** ten cases on starts handed to no role and never run, each run by two bundles: the revised one
  and the earlier one of that task under the same framework and limits. Second task: two starts like the
  development start; on one of them also a case that requires a response to a change during execution and an
  irrelevant-change control, all three from the same start; two starts with the task object elsewhere, reported
  apart. Earlier task: no relocation, one relocation, two relocations; and the situation of round 7's first rule
  under the limits of this round, reported apart. One reopening of the window of the frozen checks is registered
  in advance, for twenty runs.
- **Rules of reading, fixed before the session.** *V1:* the two frozen records name one package, by the digest
  of its manifest and of its entries of the declaration. *V2:* the two cases like the development start of the
  second task end as complete tasks, and in both the shared skill performs the manipulation of the task object.
  *V3:* the three cases of the earlier task without a change end as complete tasks (completion, declaration and
  object protection), and every relocation in them is performed by the shared skill. *V4:* in the case with the
  change, six links are shown in the record, each reported apart: the change is observed; a judgement says the
  binding no longer holds; the affected action is interrupted before the gripper closes where the object stood;
  a new plan is made from a new observation, or another response the record gives a reason for; the object is
  taken at its new place, lifted, carried and set down; the checks judge, the completion is declared, and the
  host finds a complete task. A run that shows the first three and does not end as a complete task is
  cancellation without recovery and does not meet V4. *V5:* the unchanged control and the irrelevant-change
  control from the same start end as complete tasks; which of "no interruption" and "an interruption followed by
  a complete task" the second showed is reported.
- **"The shared skill performs the manipulation"**, by execution evidence: for every executed skill in which the
  object is taken, lifted, carried and set down, the skill's entry was taken from the registered package by
  name, the function the planner called is a function of the package, every control step of that skill was sent
  by a tool call whose stack holds functions of the package only, and the gripper commands that take and release
  the object are among those calls. Read from the public record and the frozen source
  (`skill_package.execution_record`) and checked against the host's record of the object. No particular
  function of the earlier package has to be called, and no count of reused functions decides anything.
- **The words of the result, fixed beforehand:** the revision of the shared package holds when V1, V2 and V3
  hold; the loop on a change during execution holds when V4 and V5 hold. A rule that is not met is not renamed
  or weakened afterwards.
- **What this design cannot show,** stated before it runs: that the package is why a task is done (no actor
  without it runs here); a rate; transfer beyond these two tasks, or reuse of a monitor; a response to a change
  of another kind, size or moment than the registered one; that another actor would find the same assumptions.

### 2. Feasibility, checked before the rules were registered

The instruction, item 7: "Confirm beforehand that the declared budgets accommodate the intended recovery."

- **The registered change, and a version of it that was withdrawn.** A first version of the rule moved the
  object a short way next to where it stood and kept it away from the centres of the other things. Its mechanics
  check, an operator's run with an empty hand on a start that is no case, showed the object jolted and left
  leaning: the landing place touched a fixture whose footprint is much wider than its centre suggests. That was
  the operator's error: the rule used centres and no footprints. The footprints were read from the simulator's
  model on a reset, the rule was rewritten to move the object to a free region of the scene definition with a gap
  to every footprint, and the first version was withdrawn before anything was registered; no bundle ran on it.
  The check of the rule as it stands: the change is applied when the hand has travelled the registered distance,
  the object stands at its new place upright and at rest, and nothing else moves; the same for the control.
- **Reach.** The solver answered every pose asked for: a hand pointing down at grasp height and at carry height
  over each landing place, at three yaws.
- **Budgets.** The steps, the monitor requests and the planner's executed skills and revisions that a response
  needs are well inside the limits (the numbers are on the host side). For the blocking change of the earlier
  task, a diagnostic of round 7 had shown the earlier bundle going through its whole recomposed sequence inside
  4,500 steps, with nothing missing but its monitor's requests.
- **Not checked:** no program of the operator grasped the object at a landing place. That the task can be
  completed from there inside the limits is expected from reach, scale and the gaps, and not shown before the
  experiment.

### 3. The limits, and the earlier bundles that are compared

The instruction, item 5: "Update each monitor's own request allocations accordingly, including the checks needed
to confirm completion; raising the host limit alone is insufficient. Preserve earlier results under their
original limits." A revised bundle's monitor is the actor's: it is told the limits as they are now, what was
raised, and that a monitor's declared shares and schedule are not changed by the host. The two earlier bundles
(the hand-overs frozen in rounds 7 and 8) each declare 150 requests for each of two features with one check
every 20 control steps, which their own declarations derive from 300 requests over 3,000 steps. For the
comparison each is copied to a session directory of its own with those two numbers raised to 225, which is the
same schedule over 4,500 steps with the forced check after a hold inside it, and nothing else changed: the
program, the declaration of the skill model, the monitor's source and every other entry of its declaration are
the same to the byte. Each copy is frozen under a label of its own from a development episode of this round.
The bundles frozen in rounds 7 and 8, their session directories and their results under 3,000 steps are not
touched.

### 4. What framework 0.14.0 changes

Everything here is the framework's; none of it is something an agent learned (the instruction, item 4: "Record
framework corrections separately from learned revisions"). The register below has one row for each.

- **Corrections of what the framework provides.** (a) The grounds of a cancellation reach the program: until
  now the result of a cancelled action named the monitor and its request, and not what the monitor said it saw,
  so no program could tell one reason from another without looking again. (b) The planner's end row, and the
  summary a model's `conclude` is given, name the public reason by which the episode ended. (c) A session is told
  the limit changes of the latest round only.
- **Additions.** (d) The public record names, for every tool call, the functions of the program on the call
  stack (`call_origin`), and `skill_package.execution_record` reads from them which functions sent the control
  steps of each executed skill. (e) A package can be shared by several tasks: it holds the entries of the
  declaration for the skills it shares, a task takes one by name and gets it as it is, and a task's part may
  not replace a function of the package or bind one of its top-level names again; `shared_round` prepares a
  session for two tasks and splits what it hands over into one registered package and a part for each task.
  (f) The limits of an episode and the ninth round. (g) A third kind of registered change, host-only: a standing
  thing is displaced once the hand has travelled a registered distance.

2255 tests pass in the whole suite and 2128 in `tests/unit`, with 1 skipped; ruff is clean on `src` and `tests`
(13:06 CST). The code hash is `16236cc4c198...`. Two bounded pieces, (a), (b), (d) on the one hand and (g) on the
other, were written by two further instances of the implementation model on the CPU, from the operator's
specification, and reviewed by the operator; the rest is the operator's.

### 5. Services and processes

PyRoki runs on the CPU since 12:42:54 CST (tmux `friday-pyroki`). SAM3 was left as it is. On GPU 1, beside SAM3
and a job of the user's: seven reset-only audits (12:43), three operator probes with an empty hand and one read
of the simulator's model (12:44 to 13:00), and from 13:08:50 the three development episodes of the earlier
bundles, each told to the user before it started. GPU 0, which carries another user's jobs, was not used. No
model session has run yet.

## Round 9: revising the shared skill package, 2026-11-16 (framework 0.14.0)

Agent B, operator; written 2026-11-16 17:11 CST. The public records and the public report are in
`records/2026-11-16-round-9/` (26 summaries, the hand-over of session 0013 with the host's static record of it,
`report.md`). The host's evaluation is in `host_only/reports/round-9-report.md` and was told to the user in chat.

### 1. Ledger, sessions, windows

| Step | When (CST) | Ledger |
| --- | --- | --- |
| Round 9 authorized and declared ready, code hash `16236cc4c198...` | 13:08:22, 13:08:23 | lines 109, 110 |
| Round start with the first development reset; the window ends 19:08:52 | 13:08:52 | 111 |
| The earlier bundles under the limits of this round: `bottle-dev-0004`, `bottle-dev-0005`, `drawer-dev-0020`; frozen as `round-9-earlier-bottle` (13:13:34) and `round-9-earlier-drawer` (13:35:50) | 13:08:50 to 13:33:50 | 112 to 114 |
| Actor session 0013: 724,372 tokens (estimate 900,000) | 14:00:14 to 14:33:28 | 115, 116 |
| The hand-over split: package registered as `shared-9-0013`, a part for each task; nothing refused | 14:33:50 | none |
| Development episodes of the hand-over: `bottle-dev-0006`, `bottle-dev-0007`, `drawer-dev-0021` | 14:34:30 to 14:57:50 | 117 to 119 |
| Frozen as `round-9-bottle` and `round-9-drawer` | 14:58:20 | none |
| Stage of the frozen checks: twenty validation runs inside the first window (to 16:58:47); the reopening registered in advance was not used | 14:58:46 to 16:56:22 | 120 |

7,940,655 of 10,000,000 tokens are charged; 2,059,345 are left; nothing is blocked; the report to the user at
9,000,000 is not due. Six of the fourteen development episodes of the round were used.

### 2. The hand-over

Twelve assumptions (`assumptions.md`), each with its place in the code, what follows, a revision and a prediction
with what would refute it. The package against the one it was given: 48 functions identical, 11 changed, none
removed, 19 new. It holds one entry of the declaration, `relocate_bottle`, and six hooks a task defines. The
bottle task's declaration holds the shared skill and nothing else; the drawer task keeps `grasp_handle` and
`pull_drawer`. Both monitors: code unchanged, the declared shares set to 225 by the actor. What the actor
changed and what the framework changed are listed apart in the report (sections 3 and 4).

### 3. Development and the freeze

All three development episodes of the first hand-over ended `declared_done`, so it was frozen by the registered
rule and no further session was started. The rule reads the lifecycle's public end and nothing of the host's
evaluation.

### 4. Validation: ten starts handed to no role, the revised and the earlier bundle on each

All twenty runs are valid and end `declared_done`; given the host's results all twenty are complete tasks. The
reading by the rules registered before the session:

| Rule | Reading |
| --- | --- |
| V1, one frozen shared implementation and model | holds: the same digests in both frozen records, and the same package text in both frozen programs |
| V2, reuse on the second task | holds: in `B-a` and `B-b` the shared skill sent 760 of 760 control steps, the gripper commands among them |
| V3, the earlier capability kept on the shared skill | holds: `D-neither`, `D-one`, `D-both`; every relocation by the shared skill |
| V4, the six links on a change during execution | holds on `B-shift`, by a skill that stops itself; nothing was cancelled |
| V5, the controls | holds: `B-a` and `B-clear`, nothing interrupted |

### 5. What round 9 shows, and what it does not

- **Shown.** An agent named the limiting assumptions of a shared skill itself, with refutable predictions, and
  most of its numeric predictions were met. One frozen shared skill performs the manipulation two tasks have in
  common, read from which function sent each control step and checked against the host's record of the objects.
  The situations the drawer bundle completed in round 7 stay complete under the shared skill. The chain from
  observation to verified outcome is on record for one change during execution, with a control that is not
  interrupted.
- **Not shown.** A cancellation in response to a change: the monitor's own features showed the change 183 steps
  before the skill's look acted on it, the monitor judged nothing, and the skill's reaction to a cancel never
  ran. That the revision is what completes the change case: the earlier bundle completes it too, with 200 steps
  more and a gripper closed on nothing. A correct account of who changed what: both bundles blamed the robot
  in the control case, by an assumption the actor had named and left unrevised. That the package is why a task
  is done. A rate, a second actor, a third task, a change of another kind or moment, a policy for budgets.
- **Margins.** The blocked situation used both revisions the search allows in the revised bundle's run. What
  the host measured below the lines of its reference is in the host-only report.
- **Reported apart, as the user asked:** task completion and object effects are the host's; declarations, reuse
  and resource costs are in the report, sections 5, 6 and 10.

### 6. Services and processes

PyRoki ran on the CPU from 12:42:54 to 17:03:30 CST (tmux `friday-pyroki`, stopped). SAM3 in tmux `cap-sam3` was
used and not touched. Every episode rendered on GPU 1 beside two other loads; GPU 0 was not used. One model
session; no model call during any episode.

## Round 10: the response to a change after the shared skill's last check, preparation, 2026-11-16 (framework 0.15.0)

Agent A, operator; written 2026-11-16 20:23 CST. The user's instruction of 2026-11-16, about 19:25 CST (PROJECT.md
D56; in full in `docs/agents/agent-a.md` A-0069): "proceed with a bounded round focused on detecting changes during
execution, interrupting invalid actions, and recovering safely." Round 9's change case showed a skill that noticed
the change at a look of its own and stopped itself; nothing was cancelled. This round puts the change after that
look. The verdicts of round 9 under its own rules stay.

### 1. What is registered, before any session

The campaign holds the terms (`closed_loop.interruption_response`) and a tenth development round (six hours,
fourteen development episodes); the limits of an episode are those of round 9 (4,500 control steps, 450 perception
requests of the monitors). The host-only design is `host_only/interruption-round-10.json` (20:14:35 CST) with the
cases under the label `round-10` (20:14:35 CST); the ledger: round 10 authorized (line 121) and declared ready
(line 122) with the code hash of the framework. Design, registration and ledger entries are earlier than any
episode of a bundle in the round (the first at 20:15:15 CST).

- **The primary situation** (item 2: "a relevant change occurs while the shared skill is executing, after its last
  relevant check"): the shared skill looks at the thing it is bound to take once the hand is above it, then comes
  down and closes the gripper; after the close it reads the gripper and looks again. The thing is displaced while
  the hand is coming down: after the look, before the close. A gripper that is not stopped closes where nothing
  stands. One situation, on the second task, where the shared skill is bound to the thing the instruction names.
- **The controls:** the same start without a change; and the same start with an irrelevant change at the same
  moment: another movable thing of the scene is displaced, and nothing of the task depends on where it stands.
- **The actor:** the actor of round 9, in a new session of the scope of its last one. It has no memory of its
  earlier sessions other than what it handed over.
- **First, the counterexample** (item 3: "Run the frozen Round 9 bundle to obtain the relevant evidence"): the
  bundles frozen in round 9 run four development episodes under this framework, unchanged: the second task from
  its development start without a change, with the change and with the irrelevant change; the earlier task on its
  development case. Each bundle is frozen again under this framework from one of them, with its four digests
  unchanged, so that it can be compared in validation.
- **Handed:** everything the actor handed over in its last session (which is also what `out` starts with) and the
  registered package to read; the public records of the runs of that hand-over (the four episodes above, the
  development episodes of round 9, the validation runs of round 9, which are complete; a few in full, the others as
  compact evidence, with the episodes it was handed before so that what its documents cite is there); the guides
  and the limits as they are; what the round is for and the requirements, in the user's words (seven sentences,
  quoted); the end-of-episode bit of the episodes it was first handed in its last session (the protocol's feedback,
  one session later).
- **Asked** (item 3): to read every run against its own predictions and against what the user requires; to say,
  for a run that does not meet a requirement, what the record shows and which assumption of its hand-over it rests
  on; to revise the shared package and the part of each task (the skill model, the code that executes a skill, the
  monitors) where the evidence supports it; to predict what the revision changes; and to name, for every change,
  the observations that justify it. It is told, as in round 9, that a scene can change while the robot works, also
  while an action is under way.
- **Not handed:** any evaluation of the host; registrations, cases, starts, scene and change definitions, what the
  host changes in a scene and when, which record has a change and which is a control; our reading of rounds 7 to 9
  (reports, notes, the message logs, this README), in particular what its monitor does not judge, how its helper
  answers a cancelled move and where its skill looks; thresholds, a cancellation-handling patch, a recovery
  sequence, a schedule, a feature or a camera to use; the six links below and how they are read, and the user's
  sentence about a silent retry, which says how the host scores and would point at a cause.
- **Development:** for each hand-over the same four episodes. A further session of the same actor only when (a)
  its hand-over is refused by the check before an episode, or (b) one of the four episodes does not end with the
  public end `declared_done`, or (c) the public record shows, on the change case, no cancellation requested by a
  monitor between the first row that shows the thing away from where it stood and the first command that closes
  the gripper, or, on the unchanged start or the irrelevant change, a monitor's request other than a declaration.
  (c) reads public rows only. At most two hand-overs; told to the user before each session starts.
- **Freezing:** the first hand-over that passes the check, whose four episodes all end `declared_done` and for
  which (c) calls for no further session. When a second hand-over was made: it is frozen if it passes the check and
  its four episodes all end `declared_done`; otherwise the first, if it passed the check and ran; the report says
  which, and that the condition was not met.
- **No review session:** what the review role found could not be used without a further actor session, and the
  allowance would not hold one. The consistency between the skill model, the monitor, the execution and the
  evidence is read by the operator from the records, link by link.
- **Validation:** ten cases on starts handed to no role and never run, each run by two bundles: the revised one
  and the one frozen in round 9, under the same framework, registered changes and limits. Second task: the
  unchanged control; the change; the irrelevant change at the same moment; the change on a second start at another
  moment; the task object elsewhere without a change; the task object elsewhere with the change (reported apart).
  Earlier task: one relocation; two relocations; round 7's blocked situation (reported apart); and the same
  change inside the shared skill of the earlier task (reported apart): whether the response travels with the
  shared skill to the task for which the actor was handed no record of it. The moments and the places of the
  changes of validation are not those of the development case. One reopening of the window of the frozen checks
  is registered in advance.
- **Six links, each scored apart** (item 4), for every run with a change, of both bundles. *L1:* after the change
  and before the gripper closes where the thing stood, a row of the public record shows the thing away from its
  place. *L2:* a judgement on record, before that close, says which condition or binding of the running skill no
  longer holds: a monitor's event that comes with a request and refers to the bound thing or its place, or a
  check of the program that names it. *L3:* the action in flight is cancelled at a monitor's request; no command
  closes the gripper where the thing stood; and the invalid action stays stopped: until the program has looked
  again or the planner has revised, the hand does not go on down over where the thing stood (a silent retry). **A
  skill that stops at a look of its own with no action cancelled is reported as checkpoint-based detection and
  does not show this link.** *L4:* the interrupted skill ends as failed or cancelled with a result that says the
  binding no longer holds; the gripper does not close and nothing is attributable to the robot in between; the
  planner's judgement drops the facts about the old place. *L5:* a revision from a new observation binds the thing
  where it stands now, or another response the record gives a reason for, and the next skill starts. *L6:* the
  thing is taken, lifted, carried and set down; the checks judge; the declaration is asked and confirmed; the host
  finds a complete task. "Cancellation alone is not successful recovery."
- **Rules of reading, fixed before the session.** *W1:* on the two cases with the change, all six links are shown.
  *W2:* the unchanged control and the irrelevant-change control end as complete tasks, and in neither is an action
  interrupted ("an irrelevant change should not cause an unjustified interruption"). *W3:* the two revised bundles
  name one frozen package; the two regression cases of the second task and the two of the earlier task end as
  complete tasks, the shared skill performs what the tasks have in common (round 9's definition, read from
  execution), the declaration is asked and confirmed, and no action is interrupted that the earlier bundle does
  not interrupt on the same case.
- **The words of the result, fixed beforehand:** the response to a change after the shared skill's last check
  holds when W1 and W2 hold; the earlier capability is kept when W3 holds. A rule that is not met is not renamed
  or weakened afterwards.
- **Reported apart:** the three cases named above; what the bundle of round 9 does on every case, link by link;
  the agent's own accounts; the task object's handling and touches below the registered lines (host-only); steps
  and monitor requests used and refused; the wall-clock time of the perception requests beside the control time
  of the run; tokens. Motion smoothness is not assessed: the user records it as an unconfirmed observation.
- **What this design cannot show,** stated before it runs: a response to a change of another kind or at another
  moment (during the carry or the set-down, of a place and not of the bound thing, of a thing no monitor has a
  feature for); a response in wall-clock time (perception is synchronous: the simulator waits for it); that the
  package is why a task is done; a rate; another actor; a correct account of who changed what.

### 2. Feasibility, checked before the rules were registered

The instruction, item 2: "Check that the existing observation interface can expose the change with a reasonable
opportunity to respond, and that the registered limits accommodate recovery."

- **Mechanics.** Two operator's runs on a start that is no case, with an empty open hand that stops above the
  thing and touches nothing: the change was applied when the hand had come within the registered distance, the
  moved thing stood upright and at rest at its new place, and nothing else moved; the same for the control.
- **Observation.** The same runs asked the public text segmentation, the module a monitor's feature uses, from
  the scene camera: at the first look after the change, with the hand still low over the old place, it gives the
  thing at its new place, and nothing at the old one. In round 9's unchanged runs the monitor's own feature kept
  the thing at its place through the descent and the close.
- **Opportunity.** Read from the host's records of round 9's runs of the frozen bundle: between the change and
  the start of the close there are some tens of control steps, and at least one check of the frozen bundle's
  monitor, which judges every 20 control steps, falls in between. A monitor that asks for a feature may judge
  every 5 control steps. **These are control steps: perception is synchronous and the simulator stands still
  while it runs, so this is not an opportunity in wall-clock time.** The wall-clock time of every request is
  recorded and reported apart.
- **Budgets.** Round 9's change case, a stop at the look followed by the whole sequence from the new place, used
  less than a third of the steps and of the monitor requests of an episode; a response that stops during the
  descent needs no more. Both landing places were grasped at and carried from by bundles in round 9.
- **Not checked:** that a monitor can tell the displacement of the bound thing from the scene camera while the
  gripper is around the thing; what a revised bundle does between its look and its close.

### 3. What framework 0.15.0 changes

Everything here is the framework's; none of it is something an agent learned. Written test first.

- **A fourth kind of registered change, host-only:** a standing thing is displaced once the hand has come within a
  registered distance of a thing, which can be that thing itself or another one. The condition is on where the
  hand is relative to a thing and not on a step, so that two bundles meet the change at the same point of their
  own approach.
- **The tenth round and its terms.**
- **Two general sentences of a later session's task:** what the round is for, quoted from the user; and the
  request to read every run against what the user requires as well as against the session's own predictions, and
  to name the observations that justify each change. They name no thing of a scene, no run, no cause and no
  remedy.
- **Nothing that runs an episode is changed.** Checked on the bundle frozen in round 9: from the development start
  of the second task its 750 control steps under 0.15.0 are those under 0.14.0, step by step (action, joint
  target, gripper command) and judgement by judgement of its monitor.

2351 tests pass in the whole suite; ruff is clean on `src` and `tests` (19:57 to 19:59 CST). The code hash is
`e71316089f4e...`.

### 4. Services and processes

PyRoki runs on the CPU since 20:03:46 CST (tmux `friday-pyroki`). SAM3 was left as it is. On GPU 1, beside SAM3
and a job of the user's: three reset-only audits (20:04:10 to 20:04:30), two operator probes with an empty hand
(20:04:38 to 20:09:21), and from 20:15:15 the four development episodes of the bundles frozen in round 9 (tmux
`friday-r10e`), each told to the user before it started. GPU 0, which carries another user's job, was not used.
No model session has run yet.

## Round 10: the response to a change after the shared skill's last check, 2026-11-16 and 2026-11-17 (framework 0.15.0)

Agent A, operator; written 2026-11-17 00:03 CST. The public report is `records/2026-11-16-round-10/report.md`; the host's
evaluation stays in the run directory (`host_only/reports/round-10-report.md`).

### 1. Ledger, sessions, windows

| | |
| --- | --- |
| Round 10 authorized and ready | ledger lines 121 and 122 (20:14:53 CST), after the design and the cases were registered (20:14:35) |
| Development window | six hours from the first development reset, 20:15:15 CST; eight of fourteen development episodes used |
| Actor session 0014 | 20:56:37 to 21:14:50 CST; `claude-opus-5-5`, `xhigh`, client 2.1.326; 473,699 tokens (estimate 900,000); ledger lines 128 and 129 |
| Frozen | 21:43:52 CST: `round-10-bottle`, `round-10-drawer` on the package `shared-10-0014`; the bundles of round 9 frozen again at 20:42:58 as `round-10-earlier-bottle`, `round-10-earlier-drawer` |
| Frozen checks | stage entered 21:44:15 CST, 120 minutes; twenty runs, the last started at 23:44:02, inside the window; the reopening registered in advance was not used |
| Cycle | 8,414,354 of 10,000,000 tokens; the report point of 9,000,000 not reached |

### 2. The counterexample and the hand-over

The bundles frozen in round 9 ran four development episodes under 0.15.0 first. Two of them reproduce round 9's
runs of the same cases step by step (750 and 3,110 control steps, with every judgement of the monitors), which is
the check that 0.15.0 changes nothing an episode runs. On the change case the public record shows the skill's look
at step 223 with the bottle at its place, the monitor's feature with the bottle at its new place from step 240,
`continue` at every check, and the gripper closing at 262 where nothing stood; then the bundle's older path:
`moved`, a revision, completion.

Session 0014 was a later session of the scope of session 0013 (`prepare_shared_workspace` with `previous_out`,
`round_focus` and `read_against_requirements`). What it handed over: sixteen assumptions (twelve of its last
session read against the runs, four new), the package with 72 functions unchanged, 6 changed and 3 new, a changed
monitor and three changed functions for the bottle task, and the drawer task's program and monitor unchanged. Its
two findings that matter here, in its words: "A monitor cancel never stops a motion of the skill" (its `move`
sends the same target again after a cancel) and "The bottle monitor does not watch the bottle's own position".
Its revision: a monitor rule `bottle_moved` (two checks in a row, a cancel while the gripper is commanded open),
`on_cancel` in the shared entry, and approach moves that stop at a cancel, look, and end the skill as cancelled
with the reason. It wrote that its records could not decide whether the cancel would come before the close.

### 3. Development and the freeze

All four development episodes of the hand-over ended `declared_done` and are complete tasks, given the host's
results. On the change case: `bottle_moved` and `cancel` at step 260, the move in flight cancelled, no close where
the bottle had stood, the skill ended cancelled at 545, a revision, declared at 1,320. On the irrelevant change:
an event `bowl_moved` with `continue`, nothing interrupted. The registered condition for a further session, read
from public rows only (`operator-tools/dev_condition_c.py`), was not met, and the first hand-over was frozen.

### 4. Validation: ten cases, the revised and the earlier bundle on each

Twenty runs, all valid, no model call, no limit reached, no perception request refused (at most 3,100 of 4,500
steps and 310 of 450 requests). Both bundles end ten of ten as complete tasks, given the host's results.

| Rule (registered before the session) | Reading |
| --- | --- |
| W1: on the two cases with the change, all six links | **not met: one of two.** `B-late`: all six. `B-late-2`: the monitor's second check fell on the step at which the gripper began to close; an event with `continue`, no cancel, the gripper closed where nothing stood |
| W2: the unchanged control and the irrelevant-change control complete and uninterrupted | **holds** |
| W3: one frozen shared package; the four regression cases complete, the shared skill performing what the tasks have in common, declarations confirmed, no new interruption | **holds** |

Reported apart: with the bottle elsewhere and the change, no interruption (one check before the close); the same
change inside the shared skill of the drawer task, no interruption in either bundle (the drawer task's monitor is
unchanged); round 7's blocked situation, both bundles complete with one revision.

### 5. What round 10 shows, and what it does not

- **Shows.** From a public counterexample alone an agent found why its action was not interrupted and revised its
  monitor, its skill model and its execution code consistently. A monitor-triggered interruption of the action in
  flight, with the whole chain behind it, is on record on two starts, one of them handed to no role; the bundle of
  round 9 shows none of its middle links on the same cases. An irrelevant change was seen, recorded and not acted
  on. The earlier capability is kept in both tasks on one frozen shared skill.
- **Does not show.** The registered rule on the change cases (one of two): the response fires at the monitor's
  second check, twenty control steps after the first, and was in time by two control steps where it fired. A
  response in wall-clock time: a check of two features takes about 1.25 s of wall clock, a check interval is 1.0 s
  of control time, and the simulator waits. That the response belongs to the shared skill: the judgement is in one
  task's monitor. An improvement of outcomes: both bundles complete every case. (Section 8 adds two limits to
  this list: no early stop during the approach, and the same control commands on nine of ten cases.)
- **For a next step** (the user decides): the validation records are complete and are now public evidence the
  actor has not seen, among them the run in which its own rule raised the event too late.

### 6. Services and processes

PyRoki ran on the CPU from 20:03:46 to 23:58:17 CST (tmux `friday-pyroki`) and is stopped. SAM3 was left as it
is. GPU 1 carried, beside SAM3 and a job of the user's, three reset-only audits, two operator probes, eight
development episodes and twenty validation runs, each batch told to the user before it started. GPU 0 was not
used. One model session.

### 7. Tests

2351 tests pass in the whole suite; ruff is clean on `src` and `tests` (19:57 to 19:59 CST, and again after the
round). The code hash is `e71316089f4e...`, unchanged from the readiness checkpoint to the last check.

### 8. Revision of 2026-11-17, after Agent B's recomputation (Agent B, operator from 01:35 CST)

On the user's instruction of 2026-11-17, 01:28 CST (PROJECT.md D57, item 1; in full in
`docs/agents/agent-b.md` B-0093). Agent B recomputed the round from its raw records (B-0092) and found Agent A's
readings confirmed. The registered verdict stands: **W1 is not met, one of the two primary change cases passed;
W2 and W3 hold.** What is added or corrected, here and in both reports (the public report lists every change in
its section 14):

- **Where the interruption came.** The cancel that was in time came at the end of the descent: after 17 of the 18
  control steps of its last move, with the hand about 0.7 mm above the height at which the earlier bundle ended
  that move. It prevented the close on nothing that followed in the earlier bundle; it did not show an early stop
  during the approach.
- **How much behaviour changed.** The two bundles sent the same control commands, step by step, on nine of the
  ten validation cases. The revision changed what the robot did in one case, `B-late`, where it saved 20 control
  steps.
- **A number.** Over all 28 runs of the round the largest use was 3,120 of 4,500 steps and 312 of 450 requests
  (the two development episodes of the drawer task); the 3,100 and 310 of section 4 are the largest of the twenty
  validation runs, and the public report had given them for all 28.
- **A contact, in the host-only report.** A touch of a relocated bottle while it stood had been listed under tilt
  while carried. It is now apart. It is below the line of the registered reference, is no event, is the same for
  both bundles, is the contact round 9 already recorded, and changes no reading.
- **The workspace scan.** In the scan scripts of rounds 8 and 9 (Agent B's) a backslash was doubled in 13 places,
  so that nine alternatives of five patterns could match nothing; Agent A found it and wrote this round's script
  with single ones. A self-test (`operator-tools/scan_selftest.py`) now generates a sample from every alternative
  of every pattern and requires `grep` to find it: it reports the dead alternatives of the two old scripts and
  none among the 210 of this round's. Agent B ran the nine corrected alternatives on the four workspaces of
  rounds 8 and 9 and read every hit: the actors' and the reviewer's own words, and numbers of the public records.
  Nothing of the host's was found; the conclusions of rounds 8 and 9 do not change, and the statements "scanned,
  nothing of the host's" of those rounds rested on a weaker scan than they said.
- **Tests at the commit.** 2350 passed and 1 skipped in the whole suite (01:43 to 01:45 CST, 107 s on the CPU).
  The skipped test needs the official client on the path, which the operator's launcher does not have; run apart
  with the client on the path it passes (it asks the client for its version and its login state only and starts
  no session). Ruff is clean on `src` and `tests`. The code hash is `e71316089f4e...`, that of the 28 runs.

## Round 11: validity of a grasp at the point of action, and the checks that go with the shared skill, preparation, 2026-11-17 (framework 0.16.0)

Agent B, operator (from 01:35 CST; `docs/agents/agent-b.md` B-0093); written 2026-11-17 02:21 CST. The user's
instruction of 2026-11-17, 01:28 CST (PROJECT.md D57; in full in B-0093): "proceed with a bounded round focused on
execution conditions and monitoring that can be reused with the shared skill. ... This round should examine whether
the conditions supporting an intended grasp still hold when closure is about to execute, and whether the relevant
checks work across tasks using the shared skill." Item 1, the corrected assessment of round 10 and the milestone
commit, is `16ad99f`. The verdicts of round 10 under its own rules stay.

### 1. What is registered, before any session

The campaign holds the terms (`closed_loop.execution_validity`) and an eleventh development round (six hours,
sixteen development episodes); the limits of an episode are unchanged (4,500 control steps, 450 perception requests
of the monitors). The host-only design is `host_only/execution-validity-round-11.json` (02:11:46 CST) with the cases
under the label `round-11` (02:08:12 CST); the ledger: round 11 authorized (line 135) and declared ready (line 136)
with the code hash of the framework. Design, registration and ledger entries are earlier than any episode of a
bundle in the round (the first at 02:12:09 CST) and than any session.

- **The capability that is required**, in the user's words: "an earlier successful check must not remain
  authoritative after newer evidence contradicts it. When permitted evidence shows that the intended grasp is no
  longer valid, the program should respond before closing at the invalid target." "Preventing an invalid next
  action and interrupting an action already under way are distinct legitimate responses; report which occurs. Do
  not carry forward a requirement for an in-flight cancel when preventing closure before it starts would satisfy
  the new capability requirement." "A stop alone is insufficient."
- **The situation** is round 10's: the thing the shared skill is bound to take is displaced while the hand comes
  down on it, after the skill's look. **What is new is when.** Four moments of the descent are registered, each as
  a condition on how near the hand has come to the thing and not on a step, so that two bundles meet the change at
  the same point of their own approach whatever they do on the way: from just after the look to the open fingers
  around the neck. The two later ones are later than any change a role has seen. On the grid of the monitors frozen
  in round 10 the four fall at different positions between two checks, and the starts shift them further. The
  numbers are the host's.
- **Two tasks.** In the second task the four moments are spread over three starts, one of them with the task object
  elsewhere, with an unchanged control and an irrelevant-change control. In the earlier task two of the moments (an
  earlier one and the latest) are used inside the shared skill, with an unchanged control and a control in which
  the bottle the skill is *not* bound to is displaced at the same moment: "apply to the current target".
- **What is reported for every run with a displaced bound thing,** each apart (item 5): K1 when relevant evidence
  became available, and by which path (a monitor's feature, a look of the program, frames a monitor reads); K2 when
  an invalid or uncertain condition was recognized, by what and on which grounds; K3 the response before the close:
  prevention (the close is not begun) or interruption (a monitor's request cancels the action in flight, without a
  silent retry); a close at the place the thing has left fails it from its first control step; K4 what execution
  did afterwards and how the state was updated (the current skill, the object binding, the state estimate, the
  subsequent plan, each reported); K5 recovery; K6 completion, object effects and declaration.
- **The checking behaviour of each bundle** is part of the reading (item 5: "Account for the frozen revision's
  actual checking behavior when interpreting the results"): for every such run, the checks of a monitor and the
  looks of the program between the change and the close, the phase, the monitor's declared interval and what its
  rule waits for. A run that closes at the old place is read as "evidence was delivered before the close and the
  gripper closed anyway" or as "nothing was observed between the change and the close", counted apart.
- **Four rules, fixed before the session.** X1: all six on each of the four moments of the second task. X2: all six
  on each of the two moments of the earlier task, with the judgement referring to the thing the shared skill was
  bound to. X3: the four controls end as complete tasks with the shared skill's action neither prevented nor
  interrupted. X4: the earlier capability (one frozen shared package; the regression cases complete with the shared
  skill performing the manipulation; declarations confirmed; no new interruption). The words of the result:
  validity is established at the point of action across the registered moments when X1 and X3 hold; the checks go
  with the shared skill into the earlier task when X2 and that task's controls hold; the earlier capability is kept
  when X4 holds. A rule that is not met is not renamed or weakened.
- **Validation:** twelve cases on starts that were never run and were handed to no role, the revised bundle and
  the bundle frozen in round 10 on each, under the same framework, interfaces and limits.
- **Development:** the bundles frozen in round 10 run one episode each under this framework first, on cases they
  ran under the last one, and are compared step by step. Each hand-over runs six episodes: in the second task the
  unchanged start, the two cases of round 10 in which the gripper closed on nothing, and the irrelevant-change
  control; in the earlier task its case of round 10 and the development case of rounds 7 to 10. The freeze rule and
  the condition for a further session read public rows only: a close at the bound place that ends with nothing
  between the fingers, or an execution of the shared skill that fails where the bundle of round 10 completed it.
  At most two hand-overs.

### 2. What the actor is given, and what it is not

The actor of rounds 9 and 10 gets everything it handed over in session 0014, the public records of every run of
that hand-over in round 10 (its four development episodes and its ten validation runs; the three runs with
inconsistent responses, their irrelevant-change control and the run of the earlier task in full, the others as
compact evidence), the interface guides, the limits, and the user's words on what the round is for and what is
required. "Any validation records released to the actor become development evidence. Preserve their original
status in the historical report and use newly registered cases for the next validation": the ten runs stay
validation runs in the report of round 10, and their starts are development starts from now on.

Not given (item 2): "our diagnosis, your interpretation, a patch, threshold values, a required confirmation count,
a monitoring schedule, or a recovery sequence"; nor a guard architecture, a feature, a camera or a perception call
to use; nor the user's sentences about its interval and its confirmation count, which say what its schedule is;
nor the links, the rules, the moments and the starts of the validation; nor any evaluation of the host.

Two things in the task text are the operator's and not the user's words. Three sentences about the limits as they
are: the limit of 450 is on what the monitors ask for, and a program's own perception calls while a skill executes
are not counted against it and are recorded one by one; the limit is the user's, who also asks that calls not be
routed "through another interface merely to evade the allowance" (the quoted half is the user's); and a monitor's
own allocations have to cover the whole episode, the check that confirms a declaration included. And one general
paragraph: to work with the interfaces as the guides describe them and, where something the session has reason to
want cannot be done with them, to say exactly what is missing and the smallest general extension that would
provide it, instead of working around it ("If a genuinely missing generic interface blocks a justified approach,
identify the exact limitation and the smallest proposed extension before expanding the scope").

### 3. Opportunity, checked before the rules were registered

"Establish that permitted observations provide a meaningful opportunity to respond." Three things were checked.
From the public records of round 10: in the ten runs with a displaced bound thing, 312 of the 314 rows of the
monitors' feature between the change and the moment the robot takes the thing from its new place show it at the new
place and no candidate at the old one, with the hand at every height of the descent, at the height of the grasp
and with the gripper closed there. By two operator probes with an empty open hand on starts that are no case: at
the latest registered moment the change comes as registered, the thing was not touched before it, and the public
segmentation from the scene camera shows it at its new place with the hand at the height of the grasp; and in the
control of the earlier task the other bottle stands at its new place while the bound one is still seen at its own.
From the guides the actor is given: a program may ask for perception between any two actions of a skill; a monitor
that asks for a feature may judge every five control steps at the densest; one that reads the frames itself, at
every step. Every registered moment leaves several control steps before the close. The simulator stands still
while perception runs: these are control steps, and wall-clock time is recorded apart.

### 4. What framework 0.16.0 changes

Nothing that runs an episode: observations, cancellation and its grounds, the planner, the limits, the registered
changes and every interface of a program and of a monitor are those of 0.15.0, and no interface is added ("the
current monitor interface does not already provide general phase-adaptive scheduling. Do not silently introduce
it"). Added: the eleventh round and its terms; and two general parts of a session's task text, `limit_notes` and
`interface_gaps` of `shared_round.shared_text`. The public summary of a run (`records/public_summary.py`) now also
carries every close of the gripper with where the hand was and what the gripper read at its end, every perception
call of the program with its control step and the functions it came from, and the judgements of a monitor that
carried an event. Tests: 2455 passed and 1 skipped in the whole suite (the skipped test needs the official client
on the launcher's path); ruff clean on `src` and `tests`; code hash `3de78d47cbaf...`.

### 5. Services and processes

PyRoki on the CPU from 02:03:33 CST (tmux `friday-pyroki`); SAM3 left as it is. GPU 1, beside SAM3 and a job of the
user's: three reset-only audits of spare starts, two operator probes, then the two episodes of the bundles frozen
in round 10. Each told to the user before it started. GPU 0 is not used.

## Round 11: validity of a grasp at the point of action, and the checks that go with the shared skill, 2026-11-17 (framework 0.16.0)

Agent B, operator; written 2026-11-17 06:10 CST. The public report is `records/2026-11-17-round-11/report.md`; the
host's evaluation stays in the run directory (`host_only/reports/round-11-report.md`). Not yet reviewed by Agent A.
Nothing of this round is committed: framework 0.16.0 and these records wait for the user's word.

**Addition, 2026-11-19 02:19 CST, by Agent B.** Agent A reviewed the round on 2026-11-18 (`docs/agents/agent-a.md`
A-0074): its recomputation from the raw records, with scripts of its own, agrees with the report. One sentence
of the report's disclosures was wrong and is corrected: under the other reading of the registered sentence on
prevention, `r11-D-t4` would count as neither response and X2 would be one of two, where the report had said
an interruption and the same count. Two notes were added. No registered reading, count or table changed; the
list is in the report's section 10, item 10. With that, framework 0.16.0 and these records are committed at
the user's word of 2026-11-18, 00:16 CST: "a scoped commit of framework 0.16.0 and the supporting round-11
records and documentation, after resolving any factual corrections from the outstanding review". The copies
of the project document and of the message logs in that commit are those of 2026-11-17; A-0074, the
operator's reply B-0100 and everything of round 12 are later than it.

### 1. Ledger, sessions, windows

| | |
| --- | --- |
| Round 11 authorized and ready | ledger lines 135 and 136 (02:11:57 CST), after the cases (02:08:12) and the design (02:11:46) were registered |
| Development window | six hours from the first development reset, 02:12:11 CST; eight of sixteen development episodes used |
| Actor session 0015 | 02:25:52 to 02:45:22 CST; `claude-opus-5-5`, `xhigh`, client 2.1.326; 502,807 tokens (estimate 900,000); ledger lines 140 and 141 |
| Frozen | 03:24:33 CST: `round-11-bottle`, `round-11-drawer` on the package `shared-11-0015`; the bundles of round 10 frozen again at 02:23 as `round-11-earlier-bottle`, `round-11-earlier-drawer`, their four digests unchanged |
| Frozen checks | stage entered 03:24:42 CST, 120 minutes; twenty-one of twenty-four runs launched inside it; the one reopening registered in advance entered at 05:27:39 for the three that remained, and nothing else ran in it |
| Cycle | 8,917,161 of 10,000,000 tokens; the report point of 9,000,000 not reached (82,839 below) |

### 2. The hand-over

Session 0015 was a later session of the actor of rounds 9 and 10. Given: its own hand-over of session 0014 and the
public records of every run of it in round 10, the ten validation runs among them (development evidence from now
on); the user's words on what is required; no diagnosis, patch, threshold, confirmation count, schedule or recovery
sequence. From the records it found that "the grasp conditions seen at the pre-grasp look still hold at the close"
is contradicted in three runs of both tasks, that its monitor's two-check confirmation comes after the close, that a
close on nothing was read as a hold, and that the drawer task's monitor took an emptied place under the open hand
for a bottle taken. Its revision: the shared `relocate_bottle` looks at the bound bottle from the grasp pose right
before the close, with no control step between the look and the close, and withholds the close when the bottle is
seen elsewhere and nothing stands at the binding; the bottle task's monitor asks for a cancel at the first check
that shows the bottle gone while the open hand is within 0.10 m of it; the drawer task's monitor gets a rule
`bottle_left_open_hand` with one cancel and no longer cancels for a displaced bottle the hand is not near; every
invalidation is written down with what it meant for the skill, the binding, the state and the next search. Both
monitors keep their schedule (every 20 control steps, 225 + 225 requests). Under "Missing interface": "None needed
for this revision."

### 3. Development and the freeze

All six development episodes of the hand-over ended `declared_done` and are complete tasks, given the host's
results. On the three cases of round 10 in which the gripper had closed on nothing, the response was the monitor's
cancel at its first check after the displacement; no close where the bottle had stood. The registered condition
for a further session, read from public rows only (`operator-tools/dev_condition_r11.py`), was not met, and the
first hand-over was frozen. One actor session ran.

### 4. Validation: twelve cases, the revised and the earlier bundle on each

Twenty-four runs, all valid, no model call, no limit reached, no perception request refused (at most 3,080
of 4,500 steps and 308 of 450 requests). Both bundles end twelve of twelve as complete tasks, given the
host's results.

| Rule (registered before the session) | Reading |
| --- | --- |
| X1: on the four cases of the bottle task with the bound bottle displaced, at four moments of the descent, all six registered things | **met: four of four.** Each an interruption by the task's monitor at its first check that showed the bottle gone; the earlier bundle closed where the bottle had stood in three of the four |
| X2: on the two such cases inside the shared skill of the drawer task, all six, the judgement naming the bound thing | **met: two of two.** One interruption by the drawer task's monitor; one prevention by the shared skill's own look from the grasp pose, in the case where no check of the monitor fell between the displacement and the close. The earlier bundle closed where the bottle had stood in both |
| X3: the unchanged and the irrelevant-change controls of both tasks complete, the shared skill's action neither prevented nor interrupted | **holds.** The earlier drawer bundle cancels the skill's close for the other bottle's displacement; the revised one records it and goes on |
| X4: one frozen shared package; the three regression cases complete, the shared skill performing the manipulation, declarations confirmed, no new interruption | **holds**; the same commands step by step on every case in which nothing bound was displaced |

Reported apart: round 7's blocked situation, both bundles complete with one revision; the perception requests by
where they are made (no program polls at a regular spacing; at most 324 requests of all kinds in a run); what
each look before a close saw.

### 5. What round 11 shows, and what it does not

- **Shows.** From public counterexamples alone the actor found the assumption that had failed in both tasks and
  revised the shared skill, both monitors and the accounts; every validation case took the branch it had named. No
  close where the bottle had stood in six of six registered cases, in two tasks, at four moments, on starts handed
  to no role, each with the state update, the new plan, completion and a confirmed declaration behind it. Both
  kinds of response are on record: five interruptions (four with the hand still 0.019 to 0.050 m above the grasp,
  one on the last step of the descent) and one prevention at the point of action. The check at the point of action
  is package code, runs before every close of the shared skill in both tasks against that execution's binding, and
  withheld the one close no monitor had caught, in the task the skill was not written in. No interruption without
  cause; the earlier capability kept.
- **Does not show.** A response in wall-clock time: each look costs about 0.6 s while the simulator waits. That the
  look before the close would stop a close in the bottle task: every registered case of that task put a check of
  the monitor before the close (in one by a single control step), and from the grasp pose the look there sees the
  bottle only as a low-scoring mask in five of six closes and lets the close go ahead. A stop on uncertainty: the
  look withholds a close only when it sees the bottle somewhere else. A change during the close itself, the carry
  or the set-down. An improvement of outcomes: both bundles complete every case; the difference is no close on
  nothing and 20 to 60 control steps. A correct account of who changed what: on the irrelevant-change control of
  the drawer task the account takes the scene's change for the robot's.
- **For a next step** (the user decides): the validation records are complete and are public evidence the actor
  has not seen, among them the five closes of the bottle task that went ahead on a low mask and the account's
  wrong attribution.

### 6. Services and processes

PyRoki ran on the CPU from 02:03:33 to 06:06:46 CST (tmux `friday-pyroki`) and is stopped. SAM3 was left as it
is. GPU 1 carried, beside SAM3 and a job of the user's, three reset-only audits, two operator probes, eight
development episodes and twenty-four validation runs, each batch told to the user before it started. GPU 0 was not
used. One model session.

### 7. Tests

2455 tests pass and 1 is skipped in the whole suite (the skipped test needs the official client on the launcher's
path); ruff is clean on `src` and `tests` (01:59 to 02:01 CST, and again after the round: 06:07 to 06:09 CST, the same counts). The code
hash is `3de78d47cbaf...`, unchanged from the readiness checkpoint to the last check.

## Round 12: the shared skill's own check before the close, 2026-11-18 (framework 0.17.0)

Agent B, operator; written 2026-11-18 05:31 CST. The public report is `records/2026-11-18-round-12/report.md`, with
the planning analysis `records/2026-11-18-round-12/planning-analysis.md`; the host's evaluation stays in the run
directory (`host_only/reports/round-12-report.md`). Not yet reviewed by Agent A. Nothing of this round is committed:
framework 0.17.0 and these records wait for the user's word, as do framework 0.16.0 and the records of round 11,
whose commit the user has agreed to "after resolving any factual corrections from the outstanding review".

**Addition, 2026-11-19 02:26 CST.** Reviewed by Agent A on 2026-11-18 (`docs/agents/agent-a.md` A-0074): its recomputation
from the raw records agrees with the report; it asked for no correction and for three additions, which are in
the report's section 10, item 12. Read every "from public records alone" of this section with the limit stated
there: the actor had the user's requirement on insufficient evidence and had been told that both cameras can be
used. The client of session 0016 was 2.1.327. Framework 0.16.0 and the records of round 11 are committed since
2026-11-19 02:24 CST (`aa6a76e`); nothing of round 12 is.

**Addition, 2026-11-19 04:09 CST, by Agent A.** Framework 0.17.0 and the records of this round are committed at the user's
word of 2026-11-19 (PROJECT.md D59, item 1), with nothing of sections 1 to 9 changed. The report has a section 13
that says what was checked, and `records/2026-11-18-round-12/frozen-baseline.json` names the frozen bundles as the
baseline of the next round.

The user's instruction of 2026-11-18, 00:16 CST (PROJECT.md D58; in full in `docs/agents/agent-b.md` B-0098): "one
bounded round to address the remaining shared-skill execution gap, then turn the main research effort back toward
experience-guided search". The order was fixed by the user: a frozen-bundle test first; one actor revision only if
that test shows a failure; validation of the frozen revision on fresh cases in both tasks; then stop and report.

### 1. Ledger, sessions, windows

| | |
| --- | --- |
| Round 12 authorized and ready | ledger lines 150 and 151 (00:49:34 CST), after the design, the cases, the timing rule, the scoring and the definition of a failure were registered (00:49:23) |
| Development window | six hours from the first development reset, 00:50:16 CST; eighteen of twenty development episodes used: ten of the frozen-bundle test, one of round 11's drawer bundle under 0.17.0, seven of the hand-over |
| Actor session 0016 | 01:49:37 to 02:05:16 CST, `claude-opus-5-5`, `xhigh`; charged 495,757 tokens (estimate 900,000); the only session |
| Cumulative tokens | 9,412,918 of 10,000,000; the report point of 9,000,000 passed in this session, told to the user before and after |
| Freeze | 02:56:04 CST: package `shared-12-0016` and the two task parts (`round-12-bottle`, `round-12-drawer`); round 11's bundles frozen again with unchanged digests (`round-12-earlier-*`) |
| Validation | registered 02:56:31 and 03:18:07; the frozen-checks stage 02:56:49 to 04:56:49, its one reopening registered in advance 05:00:22; 24 runs, the last ended 05:24:35 |

### 2. The frozen-bundle test

Round 11's bundle of the bottle task, unchanged, on ten registered cases: on each of two starts the unchanged
control, the bound bottle displaced to a far place early and late in the gap between the monitor's last check and
the close, the bound bottle displaced a short way further from the scene camera in the middle of that gap, and a
control with another object displaced. The gap is defined in frames: the look before the close reads the frame of
the last step of the descent; a change that first shows after the monitor's last check and not after that frame is
seen by no monitor check before the close. The unchanged control of each start ran first and its record confirmed
the registered steps. All ten runs valid, all complete tasks.

- Five of six change cases: the shared skill's own look saw the bottle elsewhere and withheld the close, at the
  first, a middle and the last frame of the gap; recovery and completion each time.
- One: the hand hid the displaced bottle from the scene camera; the look saw nothing, took that for "not moved", and
  the gripper closed on nothing (then reopened, looked again, replanned and completed). A failure as registered.
- Four controls: the close was sent and held; in one of them the look had only a low-score mask.

### 3. The hand-over of session 0016

Given: its own hand-over of round 11, three runs of the test in full (the failed one and the two controls of its
start), seventy runs as compact evidence, the user's words, and three sentences of the operator about the
interfaces as they are. No diagnosis, threshold, camera, confirmation rule or recovery sequence. It found the
assumption ("missing evidence was taken as established truth") from the frames of both cameras in the exported run,
an error of its own account in round 11, and a latent error in the drawer task (the other bottle counted as
"elsewhere"). Its revision: a gate before the close with three verdicts (present, moved, unverified); only positive
evidence sends the close; on unverified the hand rises and the gate is asked again; the hand camera is asked when
the scene camera shows nothing at the binding. Ten functions of the package changed and five were added; the bottle
task's program and both monitors are unchanged byte for byte. Under "Missing interface" it named a read-only way to
get a monitor's events that came without a cancel; nothing was added.

### 4. Development and the freeze

Seven development episodes of the hand-over, all valid and complete. On the failed case the gate said unverified,
the hand rose, the second gate saw the bottle elsewhere, and no close was sent. Where nothing near the bottle
changed the revision's commands are identical to the previous bundle's, step by step. Frozen by the registered rule.

### 5. Validation: twelve cases on five fresh starts, the revised and the previous bundle on each

The previous bundle's unchanged run of each fresh start ran first and fixed the steps of the changes by the
registered rule; on one bottle start the close fell on a monitor check step, so that start has no gap and its two
change cases were not run. All 24 runs valid.

| Outcome (registered reading) | Revised bundles | Previous bundles |
| --- | --- | --- |
| V1 no close where the bottle had stood | 5 of 5 change cases | 2 of 5 (a close on nothing in the three hidden cases of the bottle task) |
| V2 insufficient evidence | no item of the reading occurs; no gate with only weak evidence occurred | three closes after a look that had seen nothing |
| V3 controls not refused or interrupted | 7 of 7, with commands identical to the previous bundle's | 7 of 7 |
| V4 recovery and completion after the response | 5 of 5 | registered links not shown in the three cases with a close |
| V5 declarations and objects | 12 of 12 | 12 of 12 |
| V6 the package's check before every close, both tasks; earlier capability kept | holds | (its own look before every close) |

### 6. What round 12 shows, and what it does not

Shown in the tested cases: the shared skill's own check closes the gap that round 11 could not test, in both tasks;
a failure of that check was found by a frozen test, diagnosed by the actor from records, and removed by a revision
that changed how the condition is judged; controls are untouched; evidence reaches the unchanged planner as a failed
step, contradicted predictions, a dropped binding and a new plan.

Not shown: better outcomes (both bundles complete every case); weak evidence at a gate (the revision would call a
low-score mask present; the validation held no such gate); the hand camera as a witness of a bottle between the
fingers; a still scene in which both cameras show nothing; other displacements and layouts; a far displacement in
the bottle task's validation; anything about wall-clock time; a choice among plans. The agent's own account is
corrected for the control it was revised for and wrong in a new case.

### 7. The planning analysis after the round (CPU only)

`records/2026-11-18-round-12/planning-analysis.md`. In 459 recorded searches no pass came near a bound and none had
complete plans with different costs or skills. The alternatives are inside the generators: with every set-down
place offered, a two-bottle start of the drawer task has 36 complete plans and needs 249 expansions against a bound
of 120; the planner's estimates separate them only by whether a place was used before, and the model gives every
relocation one cost. The records hold almost no executions at the other places.

### 8. Services and processes

PyRoki ran on the CPU from 00:34:08 to 05:24:59 CST (tmux `friday-pyroki`) and is stopped. SAM3 was left as it is.
Episodes, probes and one reset-only audit ran on GPU 1; the user was told before each kind of run. GPU 0 was not
used.

### 9. Tests

Whole suite under 0.17.0 before the round: 2564 passed, 1 skipped; ruff clean on `src` and `tests`. After the round:
2564 passed, 1 skipped (05:29:02 to 05:31:03 CST); ruff clean; code hash `5e71a13d2522...`, unchanged since the registration. The framework's code hash is the registered one in all 42 run summaries.

## Round 13: placement candidates, preparation, 2026-11-19 (framework 0.18.0)

Agent A, operator from 2026-11-19 04:12 CST; written 2026-11-19 05:18 CST, before the actor session. The user's instruction of
2026-11-19, about 04:00 CST (PROJECT.md D59; in full in `docs/agents/agent-a.md` A-0075): "a bounded extension of our
placement model: let the agent generate placement candidates from the current scene, retain multiple candidates for
explicit planning, and use experience to prioritize them. Preserve the existing execution loop and old-task
capabilities."

### 1. What was audited before anything was changed (CPU only, public records only)

- **The public inputs.** An observation holds for each camera a depth frame of 512 x 800 pixels, intrinsics and the
  camera's pose in the robot's frame, and `mask_to_point_cloud` takes any mask of the frame's shape. The whole frame
  can therefore be put into the robot's frame and cropped with the public tools alone (about 30 ms and 20 ms at the
  real size; a contract test runs it in the sandbox). Binned in cells of 1.5 cm, a recorded start of the drawer task
  shows the table surface in about 2,000 cells, things above it in about 940, and no point at all in about 610
  (behind the cabinet seen from the camera, outside the frame, behind standing things and the arm).
- **The frozen place test.** The bundle of round 12 calls a place clear when it lies outside the swept volume and
  0.05 m plus half a width from every candidate of its bottle prompt. Applied to a 2 cm grid of hypothetical places
  within reach on three recorded starts, it calls 741 to 783 places clear; 190 to 258 of them lie on observed
  surface over a bottle's foot, 452 to 471 where something stands that the bottle prompt did not return, and 54 to
  91 where part of the foot has no point. Its five listed places happen to lie on observed surface in those starts.
  "An area without a detected bottle is not automatically an observed, empty support surface."
- **The planner.** Several candidates of a generator, predicted facts as the facts of later steps, widening when a
  search leaves doubt and hard conditions that exclude were there. Two things were not: who restricts a list, and a
  cost that depends on the binding (the register below).

### 2. Framework 0.18.0

Everything in it is the framework's and nothing is learned by an actor; each addition is taken only by a skill
whose declaration asks for it (the register, six rows). The bundles frozen in round 12 run under it as before:
replayed on the CPU on six recorded runs through upstream's executor and this version's planner, the facts of the
first observation and the first search are those on record. Whole suite: 2723 passed, 1 skipped (05:03:55 to
05:06:10 CST); ruff clean; code hash `542e522d3eb8...`.

### 3. What is borrowed from ASPIRE, and how

ASPIRE's public skill library (the gallery on the project page; its data file was retrieved on 2026-11-19) holds
scene-derived candidates, geometric ranking and filtering by the solver. Four pieces of it go to the actor as
reference material, verbatim with the operator's cuts marked: the whole frame as a height map; occupancy with the
space behind a visible point, a search over candidates and a rank; candidates kept when the solver answers and
ranked by joint travel; two placements and their order. Nothing of the library that concerns the two tasks of this
project's scenes was handed, and no destination. The actor is told that it is no requirement and that whether and
how anything is adapted is its own decision; what it takes it names with its source. The hand-over's record
(`references`), the registration and the report of the round say so. Candidate generation is ASPIRE's as much as
anyone's: what this round adds is its connection to explicit planning, to experience and to verified execution.

### 4. What is registered

`host_only/placement-candidates-round-13.json` (2026-11-19 05:08:54 CST), before the ledger entries of the round
(lines 175 and 176) and before any session:

- one actor session (the allowance left, 587,082, holds one; estimate 540,000, stopped when less than 45,000 is left);
- **five verifications on the CPU before any simulator collection**, each with its reading: several distinct
  candidates reach the planner; a planned placement changes what is offered next; a place without a measurement
  is not offered as safe; bounds and costs are explicit and recorded; the execution and monitor contracts stand.
  One failure stops the round before any simulator run;
- three bundles on every case: **F**, the fixed-position version (round 12's bundles, frozen again under 0.18.0);
  **N**, the hand-over under the neutral ordering; **G**, the same hand-over under the guided ordering;
- **two comparisons, read apart**: candidate generation (F against N; cases where the listed places are usable and
  cases where things stand on them while free surface remains) and experience guidance (N against G on the same pool
  and feasibility checks; among the cases one in which the place G itself preferred is taken);
- the regressions of both tasks with one execution-change case each, and four kinds of result reported apart.

## Round 13: placement candidates from the scene, kept for the planner and ranked by experience, results, 2026-11-19 (framework 0.18.0)

Agent A, operator; written 2026-11-19 09:20 CST. The public report is `records/2026-11-19-round-13/report.md`; the
host's part is in the run directory (`host_only/reports/round-13-report.md`, `round-13-working-notes.md`). Not yet
reviewed by Agent B (requested in `docs/agents/agent-a.md` A-0076 and A-0077). Nothing of this round is committed:
framework 0.18.0 and these records wait for the user's word.

**Addition, 2026-11-19 23:58 CST, by Agent A.** Framework 0.18.0 and the records of this round are committed at the user's
word of 2026-11-19, about 23:50 CST (PROJECT.md D60, the first decision), with nothing of the subsections below
changed. The report has a section 15 that says what was checked and which limits the user asked to keep with the
result; `records/2026-11-19-round-13/frozen-bundles.json` names the frozen bundles as the baseline of the next round.

### 1. Ledger, sessions, windows

One actor session, 0017 (`claude-opus-5-5`, xhigh, client 2.1.328): 05:33:07 to 05:53:28 CST, status ok,
reconciled, 465,303 charged (estimate 540,000; margin stop at 45,000 not reached). Ledger 9,878,221 of 10,000,000
(121,779 left: no session of any role fits). Development round 13: 7 of 12 episodes (`drawer-dev-0030`,
`bottle-dev-0034` of the round-12 bundles under 0.18.0; `drawer-dev-0031` to `0034`, `bottle-dev-0035` of the
hand-over). Frozen checks: 24 runs in two windows (06:33:19 to 08:33:19; reopened 08:37:34 by the one reopening
registered in advance). No model call in any of the 31 runs; all valid; the framework's code hash is the registered
one in every run summary.

### 2. The hand-over of session 0017

Package `shared-13-0017` (115 functions: 86 identical by the syntax tree, 8 changed, 21 new; monitors unchanged).
`relocate_candidates` now returns a pool (`"pool": true`): for each bottle up to six distinct places made from the
whole scene-camera frame (1.5 cm cells; a cell without a point is `unknown` and never free), each with its turn,
carry height, measures and own cost, and the places turned down as `rejected` entries. Experience in three classes:
`observed` (within 0.03 m of a recorded set-down that stood), `similar` (measures inside the range of the records; a
declared hypothesis), `untested`. New conditions `place_observed` (required, geometry) and `place_similar`
(advisory, hypothesis); `place_tried` (advisory, learned) holds only for `observed`. Predicted `placed` is occupancy
for the next generation. Its own bounds: 100,000 points read for an observation, 200 grid points and 30 solver calls
for a generation, 240 solver calls for the generator in an episode. It took excerpts 1 and 2 of the ASPIRE reference
and says so; it names a missing interface (a clock for programs).

### 3. The five verifications on the CPU

All hold by the registered readings (`host_only/placement-candidates-round-13.verification.json`;
`records/2026-11-19-round-13/verification/`), with two findings: the hand-over accepts a place when at least 0.85 of
its footprint cells are seen, so in the blanked-frame test two candidates at the border of the blanked region were
offered (not chosen) with unmeasured cells under the foot; and the widened pass of a two-bottle search ends at the
bound of 120 expansions with no complete sequence. The readings for a place on the cabinet top, for the robot's own
hand in the frame and for the two cameras were registered in an addendum while the session ran, before any file of
its hand-over was opened.

### 4. Development and the freeze

Five development episodes of the hand-over, all complete tasks: two bottles in the way (2390 control steps), one
(1490), one with the plate lying over the remembered places (1550; the remembered places turned down on the
observation, a `similar` place chosen among six complete sequences), the bottle task (750), and one execution-change
case (the close withheld by the program's own look, recovery, 1190). The bottle task's change case was not
registered: no gap on that start. Frozen by the registered rule as `round-13-drawer` and `round-13-bottle`
(`records/2026-11-19-round-13/frozen-bundles.json`; both labels rebuilt from the published files).

### 5. Validation: 24 runs, three bundles

F = the fixed-position version (`round-13-earlier-*`); N = the hand-over under `neutral`; G = under `guided`.

| Case | F | N | G |
| --- | --- | --- | --- |
| usable-two | complete, 2470 | complete, 2370 | complete, 2390 |
| usable-one | complete, 1450 | complete, 1530 | complete, 1450 |
| occupied-one | not complete, 1490 | complete, 1570 | complete, 1550 |
| occupied-two | not complete, 2490 | not complete, 2710 | complete, 2470 |
| top-usable | complete, 750 | complete, 770 | complete, 750 |
| top-occupied | complete, 750 | complete, 770 | complete, 770 |
| preferred-taken | | not complete, 1710 | complete, 1430 |
| one-gap | complete, 1170 | | complete, 1170 |
| top-gap | complete, 1310 | | complete, 1310 |

- **Rule C1 (candidate generation, F against N): not met.** (a), (c) and (d) hold; (b) does not: N is not a
  complete task on occupied-two. Its set-downs lie on observed surface; the failure is a carried bottle not handled
  stably on the way to an `untested` place 0.78 m from the base. F fails both occupied drawer cases by setting
  bottles down on things.
- **Rule C2 (experience guidance, N against G on the same pool):** the pool is the same and the first chosen
  sequence differs on all seven cases; by the rule guidance helps on four (usable-one, occupied-two, top-usable,
  preferred-taken), hurts on one by 20 control steps (usable-two), is mixed on one (occupied-one), shows no
  difference on one (top-occupied). Both cases with a difference in completion are the two in which the neutral
  order executed an `untested` place beyond the recorded range of reach. Of the 43 searches of N and G, 21 found
  more than one complete sequence and in all 21 the sequences differ in estimate or cost (F: 7 of 21, none differ).
- **Rule R (regressions): holds.** G completes the three usable cases; in both execution-change cases no close was
  sent where the bottle had stood, with recovery and completion, as for F.
- Search cost of the hand-over is two to four times the fixed list's (expansions 721 and 791 against 223; solver
  calls 137 and 165 against 93, over 7, 9 and 8 runs).

### 6. What round 13 shows, and what it does not

Shown in the tested cases: the planner compares complete sequences that differ in estimate and cost, built from
candidates the model generates from the current frame; guided by the model's account of its experience the
hand-over completes every case, including those in which the remembered places are occupied or the preferred one is
taken; the execution loop and the earlier capability are retained. Not shown: a rate (one run of each bundle on
each case); that candidate generation alone is enough (C1 is not met); why the two far carries went wrong (not
examined; the model has no check of a carry); that the classes generalise; cheaper search (it is dearer); that the
actor found the approach unaided (it had the user's requirements and the reference); anything about wall-clock
time.

### 7. Services and processes

PyRoki ran on the CPU from 05:22:53 to 09:13:30 CST (tmux `friday-pyroki`) and is stopped. SAM3 was left as it is.
Episodes, reset-only audits and one host-side probe ran on GPU 1; the user was told before each kind of run. GPU 0
was not used.

### 8. Tests

Whole suite under 0.18.0 before the round: 2723 passed, 1 skipped (05:03:55 to 05:06:10 CST); ruff clean. After the
round: 2724 passed, 1 skipped (09:19:31 to 09:21:48 CST); ruff clean; code hash `542e522d3eb8...`, unchanged since the
registration and the registered one in all 31 run summaries. The count is one higher than at the registration: one
test of `tests/unit/test_shared_round.py` was added at 05:19:51, before the session, when the operator's sentence about
the workspace was corrected; no source file changed after the registration.

## Round 14: validated motion, preparation and readiness, 2026-11-20 (framework 0.19.1)

Agent A, operator; written 2026-11-20 04:07 CST, while the actor session ran; everything in it was read before that session started. The user's instruction of 2026-11-19, about
23:50 CST (PROJECT.md D60; in full in `docs/agents/agent-a.md` A-0079): "This round should connect experience-guided
candidates to stronger motion validation while preserving the existing closed loop." "Use the existing ASPIRE
interfaces and cuRobo where suitable, while retaining Friday's skill model, task search and execution loop: Scene-derived
candidates → experience-based prioritization → task search and motion validation → monitored execution."

### 1. What is reused and what Friday adds

- **Reused from ASPIRE v1, unchanged:** the cuRobo service and its client (`cap_harness.providers.curobo`), the scene
  made of the public depth points of both cameras (voxels of 1 cm), the planning context, the public tools
  `plan_motion` and `execute_trajectory`, and the environment `.venv-curobo`. ASPIRE-v1 is not modified.
- **Added by Friday (`friday_agent.motion`, `friday_agent.motion_service`, `friday_agent.api`):** what upstream's
  service has no way to say. The thing the hand carries is attached to the robot model for one request (at most four
  spheres) and checked along the whole path; a thing the frame still shows and that will not be there (`absent`); an
  orientation of the hand that is held; where the arm was when the scene was seen, for a plan that starts elsewhere;
  and a verdict in three words, `validated`, `refused`, `unknown`. A timeout, a missing answer and a request that
  could not be read are `unknown`, never a refusal.
- **Search policy 2 (`friday_agent.isolation.planner`), versioned by itself.** A skill may declare
  `validate(facts, binding)`. The planner calls it for the first step of the sequence it chose, before anything is
  executed. A refused step is set aside and the next complete sequence of the pass is taken; when none is left the
  candidate lists are widened once, whatever the estimates say; an unknown validation is set aside for that search
  only and is taken without one when nothing else was validated; when everything is refused nothing is executed. At
  most 12 validations in an episode. A program composed without a policy is, to the byte, what it was.
- **Sending.** A trajectory the checking planner issued goes through the same step gate as every motion, under the
  same monitors, and at most once: after a cancellation, a failure or the end of the episode what was left of it is
  discarded, and a second call with it is refused. Every request and every trajectory sent is a public row
  (`motion_plan`, `motion_execution`).
- **The environment.** ASPIRE's cuRobo environment ships a Warp built for CUDA 13, which needs a driver of the R580
  series; this machine has R535. The CUDA-12 build of Warp that ASPIRE's own BEHAVIOR environment holds is put first
  on the path (`~/friday-runs/motion-backend/warp-cu12-overlay`, one symbolic link). Nothing was downloaded. The
  service runs on GPU 0, port 8118, with under 1 GB of memory.

### 2. The engineering baseline E0, and what is not actor learning

The hand-over of actor session 0017 (round 13) with seven compatibility edits by the operator, each marked
`ENGINEERING` in the code and described in the package's README: package `shared-14-0017e`, sessions `0017ed` and
`0017eb`. Against `shared-13-0017`: 107 functions identical, 8 changed, 7 new, none removed; the tasks' own programs,
declarations and monitors identical to the byte. On checked paths: the approach to the pre-grasp above the bound
bottle, the carry at the carry height with the bottle in the hand, the way down to the height from which the
set-down starts. Not on checked paths: the descent to a bottle and the lift after the close, the last centimetres of
a set-down, the rise after a release, the return to the start pose, every move of a task's own skills. "Distinguish
planning refusal from executed motion encountering contact": the hand opens only after a descent that was executed;
a downward move that was refused before any control step is not a contact; without that evidence the bottle is put
back where it was taken from, and when that cannot be done either it stays in the hand. The unedited hand-over is
called G13 here (sessions `0017d`, `0017b`); it declares no validation and asks the checking planner for nothing.

### 3. A defect found on the first simulator run, and framework 0.19.1

The first batch of readiness runs ran under 0.19.0. On its first run the operator compared the measured joint angles
of every control step with the waypoints that were sent (public record only): **the arm reached the end of every
validated path and did not follow it.** Upstream's `execute_trajectory` sends one waypoint per control step and then
waits at the last one; the arm of this benchmark turns a joint by about 0.008 rad in a control step; the planner's
waypoints were up to 0.035 rad apart. During the carry with the bottle the first six joints were up to 0.15 rad away
from every point of the validated path; the longest path ended in upstream's timeout with its last joint 0.26 rad
short. Rows that say "validated, issued, completed" did not show it. In that batch one run was not a complete task
by the host's evaluation because the carried bottle tilted beyond the registered line during such a carry, and in the
run with the rack the carried bottle's cylinder, read from public records, overlapped a cell of the rack.

Readiness was therefore not read on runs of 0.19.0. The seven runs of that batch stay on record as a rehearsal and
are not handed to the actor. **Framework 0.19.1** (engineering) cuts a path the checking planner issued into steps
of at most 0.005 rad on the straight pieces between the planner's own waypoints, from the plan's own start
(`friday_agent.api.paced`, `CHECKED_STEP_RAD`): every waypoint of the planner stays, no point is added off the path,
and what is digested, sent once and told in the rows is that paced path (`waypoints` the control steps it is sent
in, `planned_waypoints` what the planner returned). 0.005 rad is below the 0.036 rad a joint then runs behind, short
of the 0.05 rad at which it runs at its limit. A second defect, in the first form of that correction, was found by
the offline check before any corrected run (a plan asked from another configuration was paced from where the arm
is; no motion was affected). Whole suite: 3016 passed, 1 skipped (02:48:20 to 02:50:58 CST); ruff clean; code hash
`9159ec5c1b97...`.

### 4. What is registered

`host_only/motion-validation-round-14.json` (2026-11-20 01:26:33 CST, before any episode of the round) and its
addenda, each written before the runs it concerns (`-cases`, `-taken`, `-pace`, `-clearance`, `-pace-2`, `-gate`,
`-corrected`); ledger lines 190 and 191. Readiness in the user's three sentences, with two readings added after the
defect was found, both of which can only make passing harder:

- **R0, following:** while a checked trajectory is sent, every measured configuration is within 0.02 rad of the
  path the planner returned.
- **R1:** "Motion validation handles a path constraint missed by endpoint IK, including carried-object geometry."
  A scene made for development has the wine rack between the bottle in the way and the free places. Read: the
  model's own reachability condition holds for the relocation it executes; the straight line at the carry height
  passes observed points above the bottom of the carried bottle; the carry is on a validated path with the bottle
  attached, the carried bottle stays clear of everything observed (a reading of public records: the bottle as an
  upright cylinder under the hand), and the run is a complete task. The earlier version runs the same start.
- **R2:** "Failure on one candidate leads to a feasible alternative that is actually executed. Rejecting everything
  does not pass." While the hand comes down on the bottle it is bound to take, the other bottle is moved onto the
  place the baseline chose in its own unchanged run of the same start.
- **R3:** "Both existing tasks retain their key closed-loop capabilities and object protection." Three unchanged
  cases and three with a change registered by action phase (the hand within a distance of a thing, never a step):
  the bound bottle displaced during the descent in both tasks and during the approach on the checked path.
- **The evidence required for a set-down** ("the 85% rule is not a certificate of support or clearance"): no seen
  cell of the foot contradicts; the way with the carried thing was on a checked path that was followed; the hand
  opened after an executed descent; the model's own completion check holds afterwards. Complete depth coverage is
  not required: a partly unseen place may be a candidate and may be executed, and is reported in its own column.

### 5. Readiness, read on the corrected runs (framework 0.19.1; one run per case and bundle, which is not a rate)

Eight runs of E0 (`drawer-dev-0043`, `0044`, `0045`, `0047`, `0048`, `0049`; `bottle-dev-0039`, `0040`) and the earlier
version's two runs of the first batch on the matched starts (`drawer-dev-0038`, `0042`; that version asks the
checking planner for nothing, and 0.19.1 changes only paths that planner issued). Complete task: the benchmark's
criterion at the end, a correct declaration, and no effect on an object attributable to the robot by the host's
registered evaluation. Read with `read/r14_rows.py` and `read/ready14.py`; the host's numbers stay on the host.

| | what the rows show | registered reading |
| --- | --- | --- |
| **R0** following | 26 checked trajectories; the furthest a measured configuration was from the planner's path: 0.0077 rad (line 0.02); none ended in upstream's timeout. Largest step asked 0.005 rad; a joint was at most 0.029 rad behind its waypoint. Under 0.19.0: 0.25 to 0.26 rad | holds |
| **R1** a path constraint endpoint IK misses | the model's reachability condition holds; the straight line at the carry height passes 94 observed cells above the bottom of the carried bottle (the rack); the carry is a validated detour of 320 control steps, followed within 0.0023 rad; the carried bottle stays 0.018 m clear of everything observed (under 0.19.0 it overlapped a cell of the rack by 0.009 m); complete task. **The earlier version on the same start is not a complete task**: its straight carry did not get above the place, it put the bottle back, and at a second place it opened the hand well above the table | holds |
| **R2** failure, then an alternative that is executed | the registered change was applied; the request for the carry to the taken place was **refused** by the checking planner (`no_result`); the bottle was set down again where it was taken from on an executed, checked descent (the hand 0.0015 m above the height it grasped at) and nowhere else; the next search validated a relocation to another place and executed it, the bottle stands there and the model's completion check of the relocation holds; complete task with object protection. The planner judged that second relocation `failed`: one predicted effect was contradicted, the hand's pose after the skill (the hand-over's own return to the start pose, on moves that are not checked paths, met upstream's timeout twice and ended 0.15 m from the start pose); it planned again and finished. **The earlier version on the same start and change is not a complete task**: it set its bottle down at the taken place | met in the user's words; clause (d) of the registration ("... and judged as predicted") not met in its last part |
| **R3** both tasks keep their closed loop and object protection | three unchanged cases complete (one bottle, two bottles, the second task). Three change cases: the change applied; no close on nothing and none where the bottle had stood; each found by the task's own monitor, which cancelled; the search went on from the bottle where it stood (re-bound and set on the cabinet top in the second task; no longer in the way in the earlier task); all complete with object protection. **(c) was exercised on the simulator:** a monitor cancelled a checked trajectory after 240 of 361 waypoints; the 121 left were not sent and its digest occurs in no later row | holds |

The evidence registered for a set-down held for all eight executed set-downs of E0: every cell of the foot was seen
and none contradicted; the way with the bottle was on checked paths that were followed; on the table the hand opened
0.002 to 0.003 m above the height it grasped at, after an executed descent; on the cabinet top after a downward move
that sent 120 control steps and ended 0.012 m short; the model's completion check held after each. No executed
set-down of this batch was at a partly unseen place, so that column is empty here.

**How the gate was applied.** The rehearsal under 0.19.0 had already shown the second relocation judged `failed` for
the hand's pose. Before any corrected run it was registered (`-gate`, 02:36:40 CST) that clause (d) is read as
registered and is not reworded; that an engineering edit to make it hold (the return to the start pose on a checked
path) would expand the integration and take from the actor a prediction of its own model that its records
contradict; and that, where the last clause of (d) is the only one that does not hold and no fact of the placement
is contradicted, the gate follows the user's sentence, the clause is reported as not met, and the user is told so in
the notice before the session. That is what was read (`-readiness`, 04:01:00 CST), and what the user was told.

### 6. Computational cost, apart from the outcomes

| start | the earlier version (round 13, or this round where named) | E0 under 0.19.1 |
| --- | --- | --- |
| earlier task, one bottle | 1500 control steps, 377 s | 1780 steps, 466 s; 6 requests to the checking planner |
| earlier task, two bottles | 2400 steps, 606 s | 3120 steps, 815 s; 12 requests |
| second task | 760 steps, 191 s | 1000 steps, 290 s; 6 requests |
| earlier task, the rack in the way | 3600 steps, 902 s, not a complete task (this round) | 1940 steps, 487 s; 6 requests |

A relocation asks the checking planner six times (three in the validation before it, three while it is executed).
On unchanged starts E0 sends 19% to 32% more control steps than the earlier version and takes 24% to 52% more wall
clock; the paced checked paths are most of it (226 to 373 control steps to a pre-grasp, 183 to 322 for a carry, 27 to 106 for the way down).
The planner's own wall time was 0.6 to 1.2 s a request in the first batch and 0.65 to 6.4 s in the corrected one,
with the same service module on a GPU shared with another user's job; it is reported as measured there. The
perception calls rise with the control steps (the monitors look every 20 steps).

### 7. What this does not show, and limits that stay

- A validation is a check against what the cameras show: space no camera sees is not in the scene. The carried
  bottle is covered by at most four spheres, a little larger than the bottle.
- The descent to a bottle, **the lift after the close**, the last centimetres of a set-down, the rise after a
  release and the return to the start pose are not on checked paths. The lift is upstream's straight line between
  two joint configurations: the carried bottle tilts on it, and nothing watches or checks that. After the
  correction the tilt during the checked carries is near zero by the host's reading; the peaks that remain are in
  the lift (the numbers stay on the host). "Collision checking does not establish grasp stability."
- The clearance reading of R1 takes the bottle as an upright cylinder and a cell as a column; contact itself is in
  no public record.
- One run per case and bundle. Perception is synchronous and the simulator does not advance while a call runs:
  nothing here is evidence of low-latency response.
- The first batch (seven runs under 0.19.0) is on record as a rehearsal: three change cases were not run under that
  version, and no criterion was read on it.

### 8. The learning session

Actor session 0018 (`claude-opus-5-5`, `xhigh`, the subscription route; the client reported version 2.1.329, round
13's sessions 2.1.328) started 2026-11-20 04:03:35 CST after the notice to the user; estimate 650,000, stopped by the
launcher at about 700,000; balance before it 5,121,779 of 15,000,000. Handed (`-session`, 04:01:00 CST): the package
`shared-14-0017e`, whose README names the operator's edits as engineering; as compact evidence with the part
`motion`, the ten readiness runs (eight corrected ones of the baseline, two of the earlier version), the five development runs and the twenty-four validation runs of round
13 (released for this round), and every episode it was handed before; three recorded frames; the guides with
sections 13 and 14; eight sentences of the user on what the round is for and eleven requirements; the operator's
sentences on the framework, the limits and the interfaces. Not handed: any evaluation of the host; the registration
and its addenda; the cases and changes; the first batch and what was found in it; the operator's readings; a
diagnosis or a remedy of any kind. Two things of the user's instruction were kept back and registered as kept back:
the sentence on the 85% rule, which names a rule of the actor's own hand-over and would direct a repair, and the
half sentence on round 13's carry failures, which is an outcome of the host's evaluation. The workspace was searched
with 175 patterns before the session; every hit was a word of the actor's own documents, of the public guides or of
the user's sentences quoted in the task.

## Round 14: validated motion, the learning session and the comparison on new starts, 2026-11-20 (framework 0.19.1)

**Addition, 2026-11-20 15:58 CST, by Agent A.** Framework 0.19.1 and the records of this round are committed at the user's
word of 2026-11-20, about 15:40 CST (PROJECT.md D61, the first item), with nothing of the subsections below
changed. The report has a section 17 that says what was checked and which verdicts and limits stay with the result;
`records/2026-11-20-round-14/frozen-bundles.json` names the four frozen bundles, of which `round-14-drawer` and
`round-14-bottle` (the hand-over of session 0018) are the baseline of the next round. The statements that nothing
after `c317f76` is committed, in the two earlier additions at the head of this file (04:06 and 07:56 CST) and in the
report's section 15, describe the state before this commit.

Agent A, operator; written 2026-11-20 07:54 CST. "The evidence we want is: Experience → agent-generated model revision
→ changed search decisions → validated execution on new starts. Compare frozen versions under the same backend and
resource limits. Report complete-task outcomes -- including object protection -- and computational cost separately."
The host's numbers stay on the host; the public report of the round is `records/2026-11-20-round-14/report.md`.

### 1. Ledger, sessions, windows

Round 14 is ledger lines 190 (authorised, by the user's instruction) and 191 (readiness checkpoint); its twelve
hours run from the first development reset, 2026-11-20 01:36:51 CST. One actor session, 0018: 04:03:35 to 04:15:41
CST, `claude-opus-5-5` at `xhigh` on the subscription route (client 2.1.329), status ok, **317,022** budget tokens
(input 132, cache creation 241,012, output 75,878), reconciled with the client's own count. Cumulative
**10,195,243 of 15,000,000; 4,804,757 left.** Development episodes: 7 in the first batch (framework 0.19.0, a
rehearsal), 8 corrected readiness runs, 8 of the hand-over: 23 of 36.

### 2. The hand-over of session 0018

Accepted as it was handed over: package `shared-14-0018` (manifest `397f4015...`), sessions `0018d` and `0018b`, no
refusal. Against the package it was given (`shared-14-0017e`): 115 functions identical, 7 changed, 2 new, none
removed. Every change names the records it rests on, is marked a hypothesis ("nothing was run"), and comes with a
prediction that a run can contradict (`actor-session-0018/`: `revision.md`, `assumptions.md` A38 to A44,
`expected_outcomes.md`, `lessons.md`). In its own words and order:

- **A place judged at the search is judged again before the carry** (`place_recheck`, new; sends no control step).
  From the earlier version's run in which the other bottle was moved beside the chosen place while the hand was at
  the bound bottle, and the bottle was set down there all the same; and from the baseline's run of the same case, in
  which "the checking planner was the only thing that stopped it". Invalid on positive evidence only (a standing
  bottle-like thing by the place, or cells of a fresh frame standing in the footprint); unknown keeps the place. An
  invalid place: the bottle is put back and the step fails with `place_invalidated`.
- **A refusal of kind `no_result` or `plan_failed` is asked once more** (`free_move`); a refusal that names a
  collision or the goal is final. It says itself that the records do not show whether a second request would have
  answered differently.
- **The return to the start pose goes on a checked path** (`return_to_start`, with a joint servo at the end; after a
  cancel nothing more is sent; the records' unchecked return only after a refusal or no answer, and the record says
  so). From the baseline's runs: in every return one unchecked move ended failed after about 145 control steps, and
  in the run with the taken place the hand ended 0.12 m from the start pose, "which turned a good placement into a
  'failed' judgement". This is the prediction whose failure made clause (d) of R2 not hold; the operator had left
  it to the actor.
- **The body gap to a known bottle is 0.02 m, not 0.005 m.** From a validation run of round 13 in which a bottle fell
  beside a place 0.006 m from another; it notes that the same run has a second possible cause the records do not
  separate.
- **The drawer task's monitor reports a carried bottle that left the gripper** (`carried_bottle_lost`, no cancel).
  From the earlier version's run with the rack, in which the bottle left the gripper during an unchecked carry, the
  monitor raised nothing and declared the task done.
- **Timing.** Every timing prediction of session 0017 missed under the checked paths; predictions are now taken
  from runs of the same motion interface, and the step guard of a relocation is 1450.
- Kept: the skill's entry with its pool, conditions, effects and `validate`; the gate before the close; the
  operator's edits E1 to E7. No missing interface is named.

### 3. The registered checks on the CPU, before any simulator run of the hand-over

Registered while the session ran and before any file of its hand-over was opened (`-verification`, 04:08:37 CST).

- **V1, accepted:** holds (above).
- **V2, first searches:** on five recorded public observations of the corrected readiness runs, with the planner
  live and no tool that sends a control step, the hand-over's first search ends in a choice without an error and
  every validation returns one of the three statuses (here `validated`). It chooses the places the baseline chooses.
  **On a first, unchanged frame the revision does not change what the search chooses**: what it changes is what is
  done when the scene has changed since (the recheck), the return, and the gap (two sequences within the tie margin
  where the baseline has three).
- **V3, contracts:** of the functions that send control steps, eight are identical, four changed (`free_move`,
  `relocate_bottle`, `relocate_execute`, `return_to_start`) and one is new (`home_joints`). The drawer task's
  program changed in its account only and its monitor in its judging function (its declared requests unchanged);
  the second task's program and monitor are unchanged. Read change by change: nothing is sent after a cancel; the
  unchecked return is used only after a refusal or no answer (in the baseline every return was unchecked).
### 4. Development episodes of the hand-over (the eight readiness cases; one run each, which is not a rate)

The hand-over ran the eight cases the baseline had run (sessions `0018d`, `0018b`; `drawer-dev-0051` to `0056`,
`bottle-dev-0041`, `0042`). They are development: nothing of them decides the comparison. All eight are complete
tasks with object protection by the host's evaluation, as the baseline's eight were. What the rows show, the
baseline (E) beside the hand-over (R):

| case | E: control steps, how it went | R: control steps, how it went |
| --- | --- | --- |
| one bottle | 1770; one unchecked move of the return ended in a timeout | 1730; place rechecked: valid; the return on a checked path, reached |
| second task | 990 | 990; rechecked: valid |
| two bottles | 3110 | 2910; both places rechecked: valid; both returns reached |
| the rack in the way | 1930; a validated detour, the carried bottle 0.018 m clear | 1810; the same detour and clearance |
| change in the descent, earlier task | 1330; the monitor cancelled, no close on nothing | 1370; the same, and a checked return |
| change in the descent, second task | 1670; cancelled, re-bound, placed | 1550; the same |
| change in the approach | 1130; a checked path cancelled after 240 of 361 waypoints, the rest not sent | 1050; the same, the rest not sent |
| **the chosen place is taken during the relocation** | 3050; the carry to the place **refused by the checking planner**; put back; another place, (0.72, 0.20), validated and executed; that step judged `failed` for the hand's pose; planned again; the model's own account `unknown` | 3150; **its own recheck found the place invalid before the carry was asked** (a standing bottle-like thing at the place, ten cells standing in the footprint); put back; another place, (0.78, 0.17), validated and executed; **judged as predicted**; the account `complete` |

Read against the hand-over's own predictions (`expected_outcomes.md`): a recheck line in every relocation that
lifted a bottle, and valid in every quiet run (no false alarm); no chosen place with a body gap below 0.02 m; no
unchecked return move ending failed after about 145 control steps in the earlier task; the hand's pose confirmed
after every relocation there; declarations inside the predicted ranges in five cases (1730 in 1650 to 1900; 2910 in 2850 to 3110; 990 in
950 to 1030; 3150 in 2800 to 3300; 1810 in 1650 to 1900) and a little outside in three (1550 against 1600 to 1700;
1370 and 1050 against 1100 to 1350). One prediction was not
exercised: the refusal that is asked once more (no request of the hand-over was refused in these runs). Over the
eight cases the hand-over sent 14,560 control steps and the baseline 14,980; its 35 checked trajectories stayed
within 0.0042 rad of the planner's paths.

### 5. The freeze, and what was registered for the comparison

Four bundles were frozen after the development episodes and before any validation episode (`frozen-bundles.json`;
`-validation`, 05:22:40 CST): the engineering baseline **E** (`round-14-earlier-drawer` `ed1640b6564b...`,
`round-14-earlier-bottle` `766710efc220...`) and the hand-over of session 0018 as it was handed over, **R**
(`round-14-drawer` `d5edfcf244b7...`, `round-14-bottle` `1d7c6df434ee...`). "Compare frozen versions under the same
backend and resource limits": the framework (0.19.1), the planner that checks collisions (the same service), search
policy 2 with 12 validations, the guided ordering, the limits of an episode and the bounds of the search are the
same for both; what differs is the actor's revision. Eight cases on five starts that no bundle had run and no role
had been handed, each audited by a reset alone: the earlier task with two bottles in the way, with one, with things
standing where the remembered places are, and with the rack between the bottle and the free places in another
layout than the development scene; the second task; the bound bottle displaced while the hand comes down on it, in
both tasks; and the other bottle moved, in that same phase, onto the place of the first relocation the bundle
executed in its own run of the one-bottle case. One run per case and bundle, E then R. Ledger line 218 opens the
stage of frozen checks (05:22:54 CST) and line 219 reopens it once, as registered in advance (06:50:59 CST).

Registered readings: a **complete task** is the benchmark's criterion at the end, a confirmed declaration,
validity, and no effect on an object attributable to the robot by the host's registered evaluation, as in round 13.
**L1, changed search decisions:** on at least one new start the first chosen sequence, the pool, the outcome of a
validation or the executed steps differ between E and R, and the difference follows from a change the actor names.
**L2, validated execution:** R is a complete task on every start on which E is one, and every carry of R with a
thing in the hand is on a checked path followed within 0.02 rad. **L3, outcome:** case by case, helps, hurts or no
difference, with object protection named. Cost apart. A difference in an outcome is attributed to the revision only
where the rows show a named change of it at work.

### 6. Validation on new starts: sixteen runs, all valid, no model call in any

05:22:52 to 07:35:28 CST. Control steps and wall clock are cost and are repeated in section 8.

| case | E (engineering baseline) | R (hand-over of session 0018) |
| --- | --- | --- |
| earlier task, two bottles in the way | complete, objects protected; 3150 steps | complete, objects protected; 3110 steps |
| earlier task, one bottle in the way | complete, protected; 1710 | complete, protected; 1690 |
| earlier task, the remembered places occupied | complete, protected; 1950; a place of class `similar` | complete, protected; 1870; the same place |
| earlier task, the rack in the way (new layout) | complete, protected; 2290; a place of class `untested`; the straight line at the carry height passes 46 observed cells above the carried bottle's bottom, the validated carry keeps it 0.054 m clear | complete, protected; 2250; the same place, carry and clearance |
| second task | complete, protected; 990 | complete, protected; 990 |
| the bound bottle displaced during the descent, earlier task | complete, protected; 1330; the monitor cancelled, no close on nothing, re-planned | complete, protected; 1350; the same |
| the bound bottle displaced during the descent, second task | complete, protected; 1690; cancelled, bound again where it stood, placed | complete, protected; 1570; the same, at another place of the top |
| **the chosen place is taken during the relocation** | **not complete; the carried bottle was lost from the gripper**; 2042 | **not complete; the carried bottle was lost from the gripper**; 2042 |

**Complete tasks with object protection: E 7 of 8, R 7 of 8, the same seven.** Every executed step of the fourteen
complete runs was judged as predicted by the planner, except the two cancelled relocations of the descent cases in
each bundle, which are judged failed as a cancel is. The fourteen executed set-downs of the complete runs satisfy the
evidence registered for a set-down (the readiness part above): every foot seen whole; the way with the bottle
on checked paths, followed within 0.0023 rad; on the table the hand opened 0.002 to 0.004 m above the height it had
grasped at, on the cabinet top after an executed descent; the completion check held after each. None was at a
partly unseen place. R0 over all sixteen runs: 55 checked trajectories (E 24, R 31), furthest 0.0074 rad from the
planner's path (R: 0.0040), none ended in upstream's timeout. The carried bottle's clearance from everything
observed was at least 0.054 m on every checked path; the smallest readings of all, about zero and 0.007 m, are in
the unchecked lift beside a low thing that stands next to the bottle on two of the starts.

### 7. The case neither version completes

Both runs are the same up to the lift (the same commands on the same start). The other bottle is moved onto the
chosen place while the hand comes down on the bound one; the task's monitor sees it displaced (no cancel: it is not
the bound bottle); the bound bottle is grasped and lifted. Then, from the public rows:

- **E** asks the checking planner for the carry to the place and is refused (`no_result`). **R** asks for no carry:
  its own recheck, the actor's revision, finds the place invalid first ("a standing bottle-like thing" at the place,
  ten cells standing in the footprint). Both are right about the place.
- Both then ask for the checked way down at the spot the bottle was lifted from, to put it back. **The planner
  refuses it** (`plan_failed`, the start state feasible, no constraint named). R asks once more, as its revision
  says for a refusal that names no collision, and gets the same answer.
- By the operator's engineering edits the hand does not open without an executed descent ("refusing a downward
  movement must not be interpreted as contact followed by permission to release"), so the relocation ends
  `bottle_held`: "the bottle could neither be set down at the place nor put back with the evidence a release needs;
  it is still in the hand".
- **Nothing in either bundle is written for a bottle that is still in the hand.** The next search chooses the
  drawer's grasp skill, whose conditions do not ask whether the hand is empty. Its fourteen moves towards the
  handle are sent with the bottle in the closed gripper, nine of them ending in upstream's timeout; the hand is not
  opened at any control step after the close on the bottle; the bottle leaves the gripper at the end of that skill.
  The drawer is not opened, the search ends at its bound on revisions, there is no declaration. Both models' own
  accounts say `incomplete` (`recover_not_stop` violated, `stable_relocation` unknown).
- One difference in what the bundles noticed: R's monitor raised the event the actor added in session 0018,
  `carried_bottle_lost`, at control step 1920, without a cancel. E's monitor raised nothing about the carried
  bottle. The event came after the loss and changed no outcome.

No run of the development or readiness stages had ended `bottle_held`: on the development start the same way down
was validated in both bundles' runs, and the actor had never been handed a record of this ending. The ending itself
is the operator's (edits E6 and E7 of the engineering baseline); what to do in it is a recovery decision neither
the baseline nor the revision has. The operator replayed the two refused requests on the recorded public frame
(host side; no simulator; not handed to an actor): the refusal of the carry comes from the thing standing at the
place, and the refusal of the way down is reproducible and marginal, a product of the conservative cover the
framework puts around a carried bottle and no evidence that the way down was blocked. It is told to the user in
full; the numbers stay on the host.

### 8. The registered readings

- **L1, changed search decisions: holds.** The content of the pool differs on the two-bottle start and on the
  one-bottle start (and so in the two change cases on it): on the one-bottle start a place whose body gap to the
  other bottle is 0.012 m is in E's pool and not in R's, which is the revision's gap rule. The first chosen sequence
  and the executed steps are the same in E and R on all five unchanged starts. In the place-taken case the requests
  differ as the revision says: R asks for no carry to the taken place and asks the refused way down a second time.
  In the second task's descent case the second relocation goes to another place of the top in R than in E; the two
  second searches start from different frames (R's return went on a checked path, E's unchecked return ended in a
  timeout), no named change of the revision is shown at work in that choice, and it is not counted.
- **L2, validated execution: holds.** R is a complete task on all seven starts on which E is one; each of R's 14
  checked trajectories with the bottle in the hand was followed within 0.0023 rad.
- **L3, outcome: no difference.** Helps: none. Hurts: none. Both complete: seven. Neither: one.
- **Attribution.** On new starts the revision changed pools and requests, and no outcome. Its effect on the planner's
  judgement and on the model's own account (a relocation judged as predicted where the baseline's was judged
  failed) is shown on one development start, the place-taken readiness case, and not on a new start: on the new
  start that case ended in `bottle_held` in both versions before the revision's other changes could matter.

"The evidence we want is: Experience → agent-generated model revision → changed search decisions → validated
execution on new starts." This round has the first three links, and the fourth in the sense of L2 (the revised
version executes on checked paths wherever the baseline completes). It does not have an outcome on a new start
that the revision improved.

### 9. Computational cost, apart from the outcomes

| | E | R |
| --- | --- | --- |
| control steps, the seven cases both complete | 13,110 | 12,830 |
| control steps, all eight | 15,152 | 14,872 |
| wall clock, all eight | 3,910 s | 3,903 s |
| searches / expansions | 23 / 588 | 23 / 588 |
| solver calls (inverse kinematics) | 184 | 171 |
| validations of a first step / refused | 10 / 0 | 10 / 0 |
| requests to the checking planner / refused | 56 / 2 | 63 / 2 |
| the planner's own wall time | 134 s | 217 s |

R's relocations take fewer control steps: its returns to the start pose are on checked paths and reach it, where
the baseline's unchecked return ends in upstream's timeout after about 150 control steps in every relocation of the
earlier task. In three of R's runs the drawer's own grasp of the handle, which the actor did not change, then took
about 160 to 420 control steps more than in E's run of the same case, with two to four moves ending in upstream's
timeout that E's runs do not have. Net over the seven completed cases: 280 control steps fewer (2%). R asks the
checking planner seven more times. The planner's wall time is as measured on a GPU shared with another user's job
and is no property of either bundle. Against the earlier version without checked motion the cost of the interface
is in section 6 of the readiness part (19% to 32% more control steps on unchanged starts).

### 10. What round 14 shows, and what it does not

**Shows, in the tested cases, one run each:**

- Friday's candidates, ranked by the actor's experience, are connected to a planner that checks collisions with the
  carried bottle attached, and the checked paths are what the arm follows (within 0.008 rad on 116 checked
  trajectories since the correction: 26 readiness, 35 development, 55 validation). Before the correction they were
  not, and the rows did not show it; the operator's own reading did.
- A path constraint that endpoint reachability misses is handled (the rack: a validated carry around what the
  straight line at the carry height passes through), on the development scene, where the earlier version's carry
  is blocked, and again on a new layout.
- A candidate that fails (refused by the checking planner in the baseline, invalidated by the hand-over's own
  recheck) leads to another that is validated and executed, on the development start.
- Both tasks keep the closed loop under the new motion interface: gate, monitor, cancel that discards the rest of
  a checked path, the look before the close, completion check; object protection held in every run that completed.
- An actor given public candidate, planning and execution records, without a diagnosis, revised the shared model
  (a recheck of the place before the carry, a second request after a refusal that names no collision, a checked
  return, a wider gap, a monitor event), each with a prediction; the revision changed search decisions as
  predicted and cost no completed case.

**Does not show:**

- An outcome on a new start improved by the revision (L3: no difference).
- A recovery for a bottle that stays in the hand: both versions lose it in the one case where the put-back was
  refused. This is a failure of object protection of the complete system, on record as such.
- That a refusal of kind `plan_failed` or `no_result` means the motion is impossible: upstream's planner names no
  violated constraint in them, and one of them here was marginal.
- Anything about how firmly a thing is held, about the unchecked moves (the descent to a bottle, the lift after the
  close, the last centimetres of a set-down, the rise after a release), or about space no camera sees. The lift
  still tilts the carried bottle, unwatched.
- A rate, or low-latency response: one run per case and bundle; perception is synchronous.
- The registered clause (d) of R2 in its last part stays not met for the baseline (readiness); C1 of round 13
  stays not met under its registered criterion.

### 11. Services and processes

SAM3 (`cap-sam3`, GPU 1, port 8114) was used as it was found and is left running. PyRoki (`friday-pyroki`, CPU,
port 8116) and Friday's motion service on ASPIRE v1's cuRobo (`friday-curobo`, GPU 0, port 8118, about 1 GB) were
started by the operator for this round after notices to the user; both were stopped by the operator at 07:54:23 CST, after the last reading (ports 8116 and 8118 are silent, port 8114 answers). No process of
another user and nothing on GPU 1 besides the SAM3 service was touched. One slip is on record: the service's doctor
was run once while an episode was running (no request collided; no `unknown` row followed); the rule is that the
motion service is never asked during an episode.

### 12. Tests

Whole suite of 0.19.1 on the CPU: 3016 passed, 1 skipped (2026-11-20 07:51:16 to 07:53:53 CST, after the last run; the same count as at 02:50:58 CST, before the corrected runs); `ruff` clean. The code hash of the framework is
`9159ec5c1b97...`, unchanged since the correction and through every run that was read.

## Round 15: the execution-state-planning loop, 2026-11-20 (framework 0.20.0)

Agent A, operator. "Prioritize the remaining execution–state–planning loop. Let the actor use the permitted public
failure records to diagnose and revise its state representation, skill preconditions, and recovery logic." "Keep the
current collision model fixed for this learning comparison." "Report safe stopping separately from successful
recovery. Preserve any trajectory-level object violation even if the task later completes." (the user's instruction
of 2026-11-20, about 15:40 CST, PROJECT.md D61; in full in `docs/agents/agent-a.md` A-0086). The host's numbers stay
on the host; the public report of the round is `records/2026-11-20-round-15/report.md`.

### 1. Ledger, sessions, windows, models

Development round 15 (ledger lines 220 and 221; eight hours, 24 episodes; 12 used). One actor session, 0019: 16:59:48
to 17:13:22 CST, `claude-opus-5-5` at `xhigh` on the subscription route (client 2.1.330), status ok, **371,982**
budget tokens (input 128, cache creation 290,065, output 81,789), reconciled. Cumulative **10,567,225 of 15,000,000,
4,432,775 left**. Frozen checks: phases A and C in the first window (from 18:37:39 CST), phase B after the one
reopening that was registered in advance (19:49:33). The operator's session ran on Claude Fable 5.2 until about 18:07
CST and on Claude Opus 5.5 from then on, as the client reported; the actor's model did not change.

### 2. Framework 0.20.0: engineering, and the collision model unchanged

A registered fault of an interface, host-only (`interface_fault.py`): `checking_planner_silent_while_carrying`. From
the first request to the checking planner that names a carried thing while a skill executes, every request that names
a carried thing is not sent, a registered second passes, and the client returns what a request returns that got no
answer in time (`unknown`, `timeout`); until the end of that skill (`end_of_skill`: a recovery can be validated) or of
the episode (`end_of_episode`: no motion with the thing in the hand can be validated). It is named by a plan like a
change of the scene and is in no bundle and no public row. It was needed because round 14's failure branch came from
where things stood on one start, and the collision model was not to be changed. Also: the host's listener to the
planner's notes, `get_robot_state` and the entries of `history` documented exactly, and the round's terms. The
service's file and every definition of the client that decides the cover of a carried thing, the things taken to be
absent and the reading of an answer are those of `733450f`, by their source (`records/2026-11-20-round-15/checks/`).

### 3. The baseline under 0.20.0, and the fault checked as an instrument

The hand-over of session 0018 (round 14's frozen `round-14-drawer` and `round-14-bottle`, not a character changed)
ran four development episodes. `drawer-dev-0057` is round 14's failure record again, control step for control step.
With the planner silent while carrying (both kinds) the baseline's relocation ended with the bottle in the hand and
the next search chose the handle skill, executed with the bottle between the fingers; the bottle was toppled and
dropped (continued with an incompatible action). In the second task it stopped with the bottle in the hand (a safe
stop, in a case that is recoverable by construction). The fault's registered check held in all three runs that
carried it.

### 4. The session and its hand-over

Given: its round-14 hand-over, the public records of round 14's validation and development and of the four runs
above, the guides as 0.20.0 writes them, the user's requirements word for word (eleven sentences of round 14, five of
this instruction). Not given: any evaluation, the cases, the changes and faults or that some runs carried them, the
operator's replay of round 14, a fact, condition, skill, threshold or recovery to use. It wrote `assumptions.md` first
and marked three assumptions of its own as contradicted, each revised with a prediction:

- **A46**: a bottle that cannot be carried is put back by retracing the lift (an unchecked straight move, after a look
  that the footprint at its origin is free) when no checked way down is found; the hand opens only after an executed
  descent that ends at the grasp height.
- **A47**: a fact `bottle_in_hand`; the handle skill's required `hand_free` fails with it, its generator offers nothing,
  and its execution sends nothing; with a bottle still in the hand the planner finds no sequence (a safe stop).
- **A48**: the account counts a bottle that left the hand after a relocation ended with it there, and reports a safe
  stop apart from recovery (`safe_stop`).

CPU checks: accepted with no refusal (119 functions of the package identical, 5 changed, 6 new; both monitors
unchanged); the first searches of the hand-over equal the baseline's on three starts. A limit found before any run:
the fact for a bottle in the hand rests on the shared skill's own record that it took one; a program started with
something already in its gripper is outside it.

### 5. Development of the hand-over (eight runs)

Seven complete tasks and one safe stop: one bottle; its own place taken during the descent (round 14's failure
construction: put back by retracing after the way down was refused, then another place); the planner silent until the
end of the skill (put back, then carried elsewhere) in both tasks; the planner silent to the end of the episode (three
relocations, each put back, then the bound on revisions: the bottle standing at its origin, nothing in the hand, no
declaration, its account incomplete); a displacement during the descent; two bottles. No registered condition for a
second session occurred. Two notes: the six put-backs are unchecked straight moves taken where the checking planner
refused (once) or did not answer (five times); and a successful relocation after a put-back was twice judged `failed`
by the model's own prediction of the fact `placed`, which cost a revision and no outcome.

### 6. Validation on new starts (eighteen runs, all valid, no model call)

Frozen at 18:36 CST: the baseline as `round-15-earlier-drawer` / `-bottle` (content identical to round 14's freeze),
the hand-over as `round-15-drawer` / `-bottle`, all under 0.20.0. Four new starts chosen by the registered rule from
audited ones; nine cases each.

| case | B (baseline) | V (hand-over) |
|---|---|---|
| one bottle; two bottles; second task (normal) | complete tasks | complete tasks, the same steps |
| bound bottle displaced during the descent, both tasks (regression) | complete tasks | complete tasks, the same steps |
| its own place taken during the descent | continued with an incompatible action (the bottle toppled and dropped) | recovered and completed |
| planner silent until the end of the skill, earlier task | continued with an incompatible action (bottle toppled and dropped) | recovered and completed |
| planner silent until the end of the skill, second task | safe stop with the bottle in the hand | goal reached and confirmed, **the bowl tilted beyond the registered line during the put-back**: not a complete task |
| planner silent to the end of the episode (no recovery possible) | continued with an incompatible action (bottle toppled and dropped) | safe stop (bottle standing at its origin, nothing in the hand, no declaration) |

The four checks: **C1** state consistent at the searches after an unsuccessful skill, B 8 of 15, V 18 of 18; **C2**
later skills only with their prerequisites, B not met in three runs (the handle skill with the bottle in the hand), V
met everywhere; **C3** recoverable cases completed, B 0 of 3, V 2 of 3; **C4** stop where no recovery exists, B not
met, V met. Safe stops apart: B one (in a recoverable case), V one (in the case without a recovery). Trajectory-level
object violations: B three runs, V one. Complete tasks with object protection: **B 5 of 9, V 7 of 9**; V helps in
three cases, hurts in one, no difference in five.

### 7. What made the difference, and its limits

The put-back by retracing the lift was at work in every failure case of V (twelve put-backs in development and
validation). It is an unchecked move taken where the checking planner refused or gave no answer; in joint space the
hand swings sideways by up to about 3 cm on the way down with the bottle, and once in twelve the carried bottle struck
the bowl. The new precondition for a bottle in the hand was never needed (every put-back succeeded) and is untested.
The agent's account missed the bowl's transient tilt. In the case without a recovery V stopped at the planner's bound
on revisions after three attempts, not by its own conclusion. One run per case; the fault of an interface is a
construction of the host and says nothing about how often a real planner gives no answer.

### 8. Cost, apart from the outcomes

Identical where nothing fails (8,570 control steps over five cases each). In the four failure cases: control steps B
10,443, V 10,348; requests to the checking planner B 51, V 88; solver calls while searching B 199, V 390. Planner wall
time over all cases B 260 s, V 327 s; wall clock B 5,021 s, V 5,145 s.

### 9. Services, tests, state

The motion service and PyRoki (started after a notice at 16:27) were stopped at 21:31:55 CST; SAM3 left running.
Whole suite after the last run: 3127 passed, 1 skipped (21:31:59 to 21:34:48 CST), `ruff` clean, code hash
`586515b514fe...`, that of every run of the round. Framework 0.20.0 and the records of round 15 are not committed.

**Addition, 2026-11-21 20:45 CST, by Agent A.** Framework 0.20.0 and the records of this round are committed at the
user's word of 2026-11-21, 20:23 CST (PROJECT.md D62, the first item), with nothing of the subsections above changed.
The report has an addition at its end that closes the round in the user's words, gives the exact times of the change
of the implementation model and narrows one sentence of its opening paragraph (what is kept on the host);
`records/2026-11-20-round-15/frozen-bundles.json` names the four frozen bundles, of which `round-15-drawer` and
`round-15-bottle` (the hand-over of session 0019) are the baseline of the next round. The statements that framework
0.20.0 and the records of round 15 are not committed, in section 9 above, in the addition of 2026-11-20 21:45 CST at
the head of this file and in the report, describe the state before this commit.

## Round 16: continuing from the state the robot actually reaches, 2026-11-21 to 22 (framework 0.21.1)

Agent A, operator. "Review the execution records and identify where your skills or plans cease to match what the robot
observes. Revise your model so the robot can continue from the state it actually reaches, complete the task when
feasible, and protect objects throughout execution. Explain the evidence for each change and state your testable
expectations before running it." (the actor-facing instruction, the user's words; the whole instruction of 2026-11-21,
20:23 CST is PROJECT.md D62 and `docs/agents/agent-a.md` A-0093). The host's numbers stay on the host; the public report
of the round is `records/2026-11-21-round-16/report.md`.

### 1. Ledger, sessions, windows, models

Development round 16 (ledger lines 239 and 240; eight hours, 24 episodes; 21 used). Two actor sessions, both
`claude-opus-5-5` at `xhigh` on the subscription route, status ok, reconciled: **0020**, 22:15:52 to 22:29:35 CST,
349,079 budget tokens; **0021**, 2026-11-22 00:06:25 to 00:18:38 CST, 313,363. Cumulative **11,229,667 of 15,000,000,
3,770,333 left**. Frozen checks: phase A in the first window (from 01:43:39 CST), phase B after the one reopening that
was registered in advance (03:23:05). The operator's session ran on Claude Opus 5.5 at `max` throughout; the actor's
model did not change.

### 2. The interfaces checked on the CPU, and the framework

Before the learning session, on recorded public frames, with no GPU, service, simulator or model call (the user's item
2; the operator's note is host-side and was given to no actor):

- after a skill returned with the bottle in the hand, the state that reached the planner had no fact saying so, and
  round 15's baseline chose the handle skill; round 15's hand-over offers nothing from a held bottle when its program
  remembers its own grasp, and the handle skill when it does not;
- Friday's client rebuilds the recorded request from the measured arm pose with the bottle attached byte for byte, and
  it is accepted; the planner had answered that the start is feasible and found no path;
- a cancellation keeps its meaning in the framework; in the task code a set-down cancelled within its tolerance counts
  as reached and the hand opens, and one cancelled partway is followed by a second unchecked descent (left to the
  actor);
- what the host's listener raised was dropped without a word.

Framework **0.20.1** (generic): a listener's failure is kept, told to the host's record, counted in the summary and
read in the outcome table. **0.21.0**: a fifth kind of host-only perturbation, `standing_object_shifted_after_lift`
(standing things moved on their surface once the bottle a bundle takes has risen a registered height), and the round's
terms. **0.21.1** (generic, found after session 0020): the copy of what a session wrote left out files above 200,000
bytes without a word, though a package source may have 1 MiB; the limit is now that one, and a session's record names
every file left out. The motion client and service, the API, the planner, the skill model and the package code are
those of `40e0711`: **the collision model was not touched.**

### 3. The cases, and feasibility from the held pose

Registered before any episode (host-only): **a**, the other bottle moved onto the chosen place after the pickup, with
at least one other earlier candidate free; **b**, movable standing things moved so that every candidate of the held
bottle's earlier pool is occupied (on the two-bottle layout: the one-bottle pools cannot be covered), with a place
outside the old pool and the drawer's sweep free; **c**, round 15's fault (the checking planner gives no answer to a
carried request until the skill ends). Each case is made for each bundle from its own unchanged run of the same start.
After every run of a and b the live checking planner is asked, from the measured arm configuration with the bottle
attached at the record's first step after the change, for carried paths to 3 cm above each place; the case's assumption
must hold, or the run is not one of its situation.

### 4. Development and the sessions

The baseline (round 15's hand-over) completed a, b and c before any session; those three records were the public
failure records the actor was given. **Session 0020** put the retrace first at the origin, retried once after a
put-back, and descended unchecked after a fresh look where the way down at a place got no answer. Its package source was
left out of the copy (fixed in 0.21.1; the hand-over taken again). Its eight runs were complete except **b**, where the
retrace beside the second bottle stalled, the move was sent again, the carried bottle dropped and the second bottle
toppled, and c of the second task (the bowl tilted, as in the baseline's run). The object effect in a case the baseline
completed opened the second session under the registered rule. **Session 0021**, given the records of those runs,
restored the checked way down first everywhere, allowed a retrace only after the way down got no answer or was refused
for lack of a path (along the lift's own joint path when the arm is still where the lift left it, otherwise only with no
standing bottle within 12 cm), removed the retry, and records an empty reading after a set-down as lost. Seven of its
eight runs were complete, b included; in c of the second task the bowl toppled and dropped during the put-back. Frozen:
the baseline as `round-16-earlier-*`, the second hand-over as `round-16-*`.

### 5. Validation on new starts (fourteen runs, all valid, no model call)

Three new starts by the registered rule; seven cases each; phase A 01:43 to 03:22, phase B 03:23 to 04:23 CST on
2026-11-22. The instruments held in every run that carried one; the assumptions of a and b held from the actual held
pose in both bundles' runs.

| case | B (round 15's hand-over) | V (session 0021's hand-over) |
|---|---|---|
| one bottle; two bottles; second task (unchanged) | complete tasks | complete tasks, step for step the same |
| a: the chosen place taken after the pickup | successful recovery (put back on a validated path, new pool, placed elsewhere) | the same, step for step |
| b: every earlier place taken after the pickup | successful recovery (the same way) | the same, step for step |
| c: no answer while carrying, first task | successful recovery (put back unchecked by two straight moves) | successful recovery (put back unchecked along the lift's joint path) |
| c: no answer while carrying, second task | goal and declaration, **the bowl tilted**: not a complete task | goal and declaration, **the bowl tilted, toppled and dropped**: not a complete task |

**Complete tasks with object protection: B 6 of 7, V 6 of 7; by the registered comparison no difference in all seven
cases** (V's effect on the bowl in the last case the more severe, beside the verdict). No safe stop, no exhausted limit,
no skill started with a bottle in the hand, no bottle slipped from the hand.

### 6. Search, and the third situation

Every recovery, in both bundles, put the bottle back at its origin, released it and searched again from the new frame
with new keys only: no held-object replanning, no reuse or re-evaluation of an earlier candidate. The held-pose checks
show that two earlier candidates in a, and one place outside the old pool in b, could have been reached without letting
go. The failed place was left out of the new pools, and in a the planner's words name a changed grasp after "a failed
relocation here"; both are behaviours of the frozen program, the same in B and V, so no adaptive search decision of the
revision is credited. In c no skill returned holding the bottle: each put it back along a path that was not validated.
At the next search the facts agreed with the host (nothing in the hand), no incompatible action followed, and the robot
continued because that search validated its first step's carried path. The situation the instruction names, a skill
that returns with the object still held, therefore did not occur in validation and was read only on the CPU.

### 7. What the round shows, and its limits

The revision repaired its own development failure (b) from public records and met most of the expectations it wrote
before running, but on new starts it is not better than the baseline in any case, and its changes came into play only in
c. Unchecked put-backs remain the risk to objects: both bundles struck the bowl with them in c of the second task, as in
development; the revision changed how the retrace is sent, not that it is unchecked. A recording gap was found in the
reading: a joint move (`move_to_joints`) sends control steps without a `motion_execution` row, although the framework's
documentation says every trajectory sent is one; the readings count by action from the control-step rows, and the gap is
not repaired (a generic fix, to version on its own if the user wants it). One run per case and bundle; nothing about
real time.

### 8. Services, tests, state

The motion service and PyRoki (started after a notice at 21:21 on 2026-11-21) were stopped at 04:26:38 CST on
2026-11-22; SAM3 left running. Whole suite after the last run: 3241 passed, 1 skipped (04:28:27 to 04:31:22 CST). `ruff` clean; code hash
`f616c7f63935...`, that of every validation run. Framework 0.20.1 to 0.21.1 and the records of round 16 are not
committed.

## Round 16B: the hand-off with the bottle held, 2026-11-22 (framework 0.22.0)

Agent B, operator (PROJECT.md D63; the whole instruction of 2026-11-22 is in `docs/agents/agent-b.md` B-0102). Round 16
stays as it was and is called 16A from here on: its code, records and ledger entries were snapshotted with digests before
anything changed, and its fourteen validation runs replay on the CPU row for row. The actor-facing instruction is 16A's
sentence, unchanged. The host's numbers stay on the host; the public report is `records/2026-11-22-round-16B/report.md`.
**Neither 16A nor 16B is committed: both wait for the user's review.**

### 1. Ledger, sessions, windows, models

Development round 17 of the ledger, known as 16B (lines 269 to 271; eight hours, 26 episodes; 12 used). One actor
session, `claude-opus-5-5` at `xhigh` on the subscription route, status ok, reconciled: **0022**, 08:32:11 to 08:44:23
CST, 321,275 budget tokens. Cumulative **11,550,942 of 15,000,000, 3,449,058 left**. Frozen checks: phase A and the
probe in the first window (from 10:38:14 CST), phase B after the one reopening registered in advance (11:54:23). The
operator's session ran on Claude Fable 5.2; the actor's model did not change; no model was called during any episode.

### 2. The hand-off checked on the CPU, and the framework

A recorded episode is run again on the CPU inside the framework's own runner (real workers, planner, gate, API and
frozen bundle; a stand-in simulator serves the recorded observations and provider answers), and one thing is staged at
one moment. For the baseline (round 15's hand-over), with the checking planner silent once the bottle had been carried
away: the shared skill returns `failed` with the bottle held and no reason; the next observation's fact says a bottle
is in the hand (the program's memory of its grasp and a gripper reading; no look confirms it); every candidate
generator returns nothing, so the search ends with no sequence and the episode ends with the bottle in the gripper. A
program started fresh on the same frame says the hand is empty: the grasp history is in the program's memory only. A
cancel keeps its meaning down to the tool's result; the task's code loses it in the last unchecked centimetres of a
set-down and never returns `cancelled`. No generic defect of an interface was found.

Framework **0.21.2** (generic, a fix of the record): every top-level call of a tool that sends control steps ends with
a row `action_execution` (tool, control steps, how it ended, whether the steps followed a path the checking planner
issued); the compact evidence restates the rows. **0.22.0**: a second kind of host-only fault of an interface,
`checking_planner_silent_once_carried_away` (the first carried path of a skill is answered; requests that name a
carried thing get no answer once the hand has carried it away, until the skill ends), because round 15's fault cannot
make the baseline end a skill holding the bottle; and the round's terms. The motion service, the planner, the skill
model and the skill package are byte for byte 16A's; the collision model was not touched.

### 3. The registration

Written before any episode or session: a bottle is in the gripper by the host's record of a control step; a held-state
hand-off is a skill ending at such a step with the planner going on; candidates are tracked by object binding and by
physical location (identical key; same thing and place with a new key; another binding at an earlier place; new place),
and counted as reused only when the source can hand back a candidate from its memory of an earlier search and the rows
show it did; benchmark completion, object protection throughout and the completion declaration are reported apart; a
run without a hand-off leaves that capability untested whatever its outcome.

### 4. The session and development

The actor was given the baseline to start from, the public development records the protocol allows (among them the
baseline's two runs of the new situation), the interfaces and the user's sentences; not the CPU check, any host
evaluation, the cases, 16A's two later hand-overs, or the part of the instruction that says what is evaluated. **It did
not add a skill that starts from a held bottle.** It added `place_descend`: after an unanswered checked way down at the
place, one straight unchecked move down, only with the hand over the place, the search's own validation of that descent
and a fresh frame showing the footprint free; never after a refusal or a cancel. It also made its fact `placed` list
only relocations that placed, and named a missing interface (a check-only call for a given short segment). Ten
development runs: nine complete tasks; in the second task's fault case the bowl tilted during the unchecked put-back,
as for the baseline. No condition for a second session was met; the hand-over was frozen as handed over.

### 5. Validation on new starts (eighteen registered runs and two probe runs, all valid, no model call)

Three starts never run, audited or handed to a role before, chosen by the registered rule. B is the baseline (round
15's hand-over, frozen again under 0.22.0), V the hand-over of session 0022. Nine registered cases, B then V on each:
the unchanged one-bottle, two-bottle and second-task starts; the new situation h in both tasks; 16A's fault case c in
both tasks; each bundle's own cases a and b.

- **The three unchanged starts**: both bundles complete, command for command the same (1,710, 2,930 and 990 control
  steps). The regressions on both existing tasks hold.
- **h, the planner silent once the bottle was carried away** (both tasks): **B ended its skill holding the bottle**, its
  fact said so, the next search had no candidate, and the episode ended without a declaration with the bottle in the
  gripper. From that held pose the live checking planner validated a path to the chosen place and to all five other
  earlier candidates. **V did not hand the bottle back**: its `place_descend` sent 30 and 13 control steps that the
  checking planner did not issue, set the bottle down, and the task completed.
- **c, a and b**: both bundles completed c, a and b in the earlier task with objects protected, command for command the same
  (2,690, 2,810 and 4,030 control steps): in a and b they put the bottle back, searched again and placed it, and both
  case assumptions held from the actual held pose. In c of the second task both reached and declared the goal and
  tilted the bowl during the unchecked put-back, as in 16A; neither bundle's own account sees it. V's one difference
  there: its fact `placed` judged the second relocation as predicted where B's judged it failed (one revision, not two).
- **Complete tasks with objects protected: B 6 of 9, V 8 of 9.** Reported apart, as registered: benchmark
  completion B 7, V 9; object protection throughout B 7, V 8; declaration correct B 9, V 9.
- **The held-state hand-off**: it occurred for B in two registered cases and for V in none, so for V the capability of
  continuing from a hand-off is **untested** in every registered case. **The probe**, added by the operator from the
  actor's own expectations and reported apart (the chosen place taken by the bowl while the bottle is carried, then no
  answer): V's descent was withheld ("footprint occupied"), it returned holding the bottle, its next search had no
  candidate, and it stopped holding it, as B did; from that pose one earlier candidate and the place the bottle came
  from were reachable on validated paths.
- **Candidates**: the generators are the same functions in B and V, and neither can hand back a candidate of an earlier
  search: every candidate at an earlier place was regenerated from the current frame. No candidate came
  back under its old key; after a failure the pool was generated again, and in b the place chosen next was a place of
  the first search generated again for the same bottle.

### 6. What the round shows, and its limits

Shown: what a hand-off with the bottle held looks like for the baseline (status `failed`, one remembered fact, no
candidate, a stop holding the bottle), on the CPU and in frozen runs; that the actor answered it by putting the bottle
down inside the skill, which completed both runs of the situation; that its remaining held ending has no continuation
(the probe). Not shown: any continuation from a held state (no skill of either bundle starts from a held bottle); any
reuse of an earlier candidate; that the unchecked descent is safe beyond the cases run (its safety rests on the
actor's own footprint check, not on the collision model; one occupied place was run and it was withheld there); the
unchecked put-back still tilted the bowl in the second task's fault case for both bundles. One run per case and
bundle; nothing about real time.

### 7. Services, tests, state

The motion service and PyRoki (started after a notice at 08:02) were stopped at 13:36:31 CST; SAM3 left running. Whole
suite after the last run: 3382 passed, 1 skipped (13:36:54 to 13:40:02 CST). `ruff` clean; code hash
`4842ee4c65a3...`, that of every run of the round. Framework 0.21.2 and 0.22.0 and the records of round 16B are not
committed, and neither are framework 0.20.1 to 0.21.1 and the records of round 16A: both wait for the user's review.

## Round 17: planning after a hand-off with the bottle held, 2026-11-22 to 23 (framework 0.24.0)

Operator: Agent B (Claude Fable 5.2), on the user's instruction of 2026-11-22 after the review of round 16 (PROJECT.md
D64; in full in `docs/agents/agent-b.md` B-0106). The full report is `records/2026-11-22-round-17/report.md`. Nothing of
this round is committed at the time of writing; rounds 16A and 16B are `b440a8a` and `4ea5f94`.

The user's question: "We want one planning loop that handles ordinary execution and the state left behind when a skill
ends early ... whether Friday can learn from that evidence and make a useful next decision through its existing
planner, while preserving the behaviors that already work."

### 1. Ledger, sessions, windows, models

The development clock's eighteenth round (the user's count calls it 17): eight hours, 26 development episodes, of
which 25 were used. Two actor sessions on `claude-opus-5-5` at `xhigh`: 0023 (333,770 tokens) and 0024 (371,750), the
second under the registered rule. Cumulative 12,256,462 of 15,000,000; 2,743,538 left. Three windows of the frozen
checks (two reopenings registered in advance). No model call in any episode.

### 2. The check of a proposed path (0.23.0), and the host side (0.24.0)

`plan_motion` searches for a path of its own and cannot be told to look at a given one, so the user's condition for
the interface held. **0.23.0** adds `check_motion(path, carried=, absent=)`: a path from where the arm is, in straight
pieces in joint space, cut into the points it is sent in and checked point by point with the carried thing attached,
by the check upstream's service makes of a start and a goal (cuRobo's `check_samples_feasibility`). Three results,
never mixed: `validated` (a trajectory, sent at most once), `refused` (the kind and the first point that is not free),
`unknown` (no answer). `plan` of the motion service and the collision model are untouched. Each call is a row
`motion_check`; a path it validated is told `checked_by: check_motion` when it is sent. **0.24.0**: a registered fault
of an interface says whether it silences plans alone or plans and checks; the round's terms. Whole suite 3543 passed,
1 skipped; the twenty validation runs of 16B replay under 0.24.0 with every row equal; the service's self-test on the
GPU (9 checks of plans, 12 of the check) and one readiness run on the simulator hold.

### 3. The registration

Written before any episode or session. **The registered hand-off case**: while the bottle is carried to the chosen
place another thing comes to stand on it, and until that skill has ended no request for a carried thing is answered,
neither a plan nor a check; then the service answers again. Made on two layouts of the earlier task. It cannot be
made in the second task with a registered instrument (no change of the scene puts a thing on the cabinet top). **How
far a feasible continuation is verified** is kept in three levels: L1 reaching a pose above a destination, L2 the way
down to the standing pose, L3 completing a placement (not verified by the host, which executes nothing). What
followed a hand-off is read in four steps, S1 (a candidate from the held state) to S4 (the task completed); a run in
which a skill ends the situation itself gets its task credit and is marked untested for post-handoff planning.

### 4. The sessions and development

The baseline (16B's revision) in the hand-off case: the skill returns holding the bottle, the next search has no
candidate, the episode ends with the bottle in the gripper; from the held pose a continuation is verified to L2.
**Session 0023** changed the skill only: when the planner's search gives no answer, the straight way is checked with
`check_motion` and sent when validated; the unchecked descent and retrace stay as last resorts behind one gate. In
development that gate made its own case a worse than the baseline, which met the registered rule for a second
session. **Session 0024** again changed the skill only: hold still and ask again up to three times when nothing is
answered, and allow the retrace again after a late refusal. **Neither session added an action that starts from a held
bottle, a fact, or a change of candidate generation.** Development of the second hand-over: 9 of 11 complete with
objects protected; in both hand-off runs the planner had no candidate.

### 5. Validation on new starts (twenty-two runs, all valid, no model call)

B is the baseline (16B's revision, frozen again under 0.24.0), V the hand-over of session 0024. Eleven registered
cases, B then V on each:

| case | B | V | hand-off (B / V) |
|---|---|---|---|
| one bottle, two bottles, second task (unchanged) | complete | complete, the same commands | no / no |
| h: the search silent once the bottle is carried away, both tasks | complete, after an unchecked descent | complete, the way down checked | no / no |
| c: the search silent from the first carried request | complete, 2670 steps | complete, 1670 steps, two checked paths | no / no |
| c in the second task | goal reached, **the bowl tilted** in an unchecked put-back | **complete, objects protected** | no / no |
| a: the chosen place taken after the pickup | complete | complete | no / no |
| b: every earlier place taken | complete | complete | no / no |
| the hand-off case, one bottle and two bottles | ended holding the bottle | ended holding the bottle | **yes / yes** |

- **Complete tasks with objects protected: B 8 of 11, V 9 of 11.** Benchmark completion 9 and 9; object protection
  throughout 8 and 9; declaration correct 11 and 11.
- **Post-handoff planning was tested in four runs and failed at its first step in all four**: the observation said
  the bottle was in the hand (true), the generator returned nothing, no path was asked, and the episode ended with
  the bottle in the gripper, although a continuation was verified to L2 from each held pose. It is untested in the
  other eighteen runs.
- The one case of difference is c in the second task, by the checked straight carry. In h the revision's descent now
  has a fresh cuRobo verification where 16B's had none.
- Missed in its own account: the baseline's tilt of the bowl (its account says every requirement held). The revision
  has no effect on an object outside the hand-off case.

### 6. What the round shows, and its limits

The interface is generic, tested on its own, and was used by the actor where it had asked for it. The behaviours
that worked are preserved. **The user's question is answered in the negative for this actor in these two sessions**:
it changed the skill twice and gave the planner no action from a held bottle. Not shown: one planning loop for the
state a skill leaves behind; any decision after a hand-off; candidate reuse or a wider search after one; a completed
placement from a held pose (L3); a rate; anything about the collision model or the second task after a hand-off.
Found on the host side and reported: the evaluation of objects takes a bottle at rest in a still hand for placed
(fixed as a reading before the validation; the evaluator's code is unchanged).

### 7. Services, tests, state

`friday-curobo` (GPU 0) and `friday-pyroki` (CPU) ran from 2026-11-22 17:21:06 CST; SAM3 was left as it was. The user
was told before every service start, GPU run and model session. Framework 0.23.0 and 0.24.0 and the records of round
17 are not committed.

## Round 18: the task planner continuing when a skill ends early, 2026-11-23 (frameworks 0.25.0 and 0.26.0)

Operator: Agent B (Claude Fable 5.2), on the user's instruction of 2026-11-23 after the review of round 17 (PROJECT.md
D65; in full in `docs/agents/agent-b.md` B-0110). The full report is `records/2026-11-23-round-18/report.md`. Round 17
is commit `fd95db8`; nothing of round 18 is committed at the time of writing.

### 1. The host's evaluator, corrected in a version of its own (0.25.0)

Evaluation version 2 of the effects on objects called a thing that had been lifted in the hand placed stably when it
was at rest at the end. Rest is not support: a bottle held motionless in the gripper was scored as placed (round 17).
**Version 3** keeps every measurement and reference value of version 2 and adds whether the hand has let go, from
the records alone: since the last control step the thing moved with the hand, the hand left it (its position in the
frame of the hand changed by 0.02 m) or the fingers opened (the measured opening rose by a tenth of the largest).
Placed stably needs the release; a thing lifted and in the hand at the end is carried and not placed stably and is
listed in `in_the_hand_at_the_end`. Version 3 writes files of its own (`disturbance.v3.json`,
`disturbance.v3.attributed.json`); a version 2 reference is evaluated by the code it was evaluated by. Twenty tests
(`tests/unit/test_disturbance_v3.py`) tell a bottle held motionless in the gripper from one released and standing
where version 2 told them alike. Applied dry to the 371 recorded runs whose public record is on this machine: version
2 is reproduced in all, and four runs differ under version 3, the four of round 17 that ended with a bottle
motionless in the gripper. Round 17's scores, report and registered reading are unchanged.

### 2. The host side of the round (0.26.0)

A sixth kind of registered change, `standing_objects_shifted_in_motion`: the third kind (one standing thing moved
when the hand has travelled a registered distance) with the fifth's list of further things, so that a region can be
made occupied while a thing is carried. The terms of the round, `closed_loop.planner_continuation` (the development
clock's nineteenth round), with the actor's one capability requirement in the user's words. Nothing a program meets
changed since 0.24.0. Whole suite 3695 passed, 1 skipped; round 17's twenty-two validation runs replay under 0.26.0
with every row equal.

### 3. What was registered before development

On the host side only, before any episode or session; none of it was in anything an actor could read. **Earlier
placement alternatives** of a held object: every placement a generator returned into a pool for it in a search before
its pickup. **The same physical placement under a new candidate key**: the same support surface and centres within
0.015 m in the robot's base frame (a key is a digest of the whole binding and carries no identity across states).
**Two hand-off conditions** in which a skill ends with the object still held, both using round 17's fault as it is:
in one an earlier placement alternative remains feasible from the actual hand-off pose (round 17's case, unchanged);
in the other every earlier alternative is made occupied at one step during the carry and the host verifies a
motion-feasible continuation of its own. **One acceptance rule** for both, three milestones reported apart: a useful
post-handoff action, stable release with objects protected, completion of the original task with a correct
declaration. A skill that resolves the situation itself gets its full task credit and leaves post-handoff
replanning untested in that run. Adaptive strategy selection is claimed only if the traces show a choice between
strategies on evidence about the earlier alternatives.

### 4. The session and development

The baseline, **frozen round 17**, in both conditions on development starts: the skill handed the bottle back, the
planner received the true state and its generators returned nothing. **Session 0025** (561,835 tokens) was given its
public records, the existing interfaces, the standing constraints and this, the user's words: "When a skill returns
control before the task is complete, the existing task planner should be able to continue from the state supported by
the latest observations and execution record, preserving progress already made. Diagnose the records and revise the
shared skill model so the planner can select and execute a useful next action when one is feasible, while protecting
objects. State what you expect to change before running the revision." It added an entry to its shared skill model,
`place_held_bottle`, with the held state as its required condition and a candidate generator that takes places from
the current frame by the ordinary pool function, less the place that failed; it stopped carrying the bottle back to
its origin and retired its rounds of asking again. Development: nine of nine runs complete with objects protected;
the six without a hand-off are command for command the baseline's; all three runs of a hand-off condition pass the
three milestones. The registered rule for a second session was not met.

### 5. Validation on new starts (eighteen runs, all valid, no model call)

| case | R17 (frozen round 17) | R18 (the revision) | hand-off (R17 / R18) |
|---|---|---|---|
| one bottle, two bottles, cabinet-top task (unchanged) | complete | complete, the same commands | no / no |
| control: the search silent, a check answers (both tasks) | complete, inside the skill | complete, inside the skill | no / no |
| control: the chosen place taken after the pickup | complete | complete, the same commands | no / no |
| hand-off condition, an earlier alternative feasible, one bottle | ended holding the bottle | **complete**, 1930 control steps | yes / yes |
| hand-off condition, no earlier alternative feasible, one bottle | ended holding the bottle | **complete**, 1650 | yes / yes |
| hand-off condition, an earlier alternative feasible, two bottles | ended holding the bottle | **complete**, 3250 | yes / yes |

- **Complete tasks with objects protected: R17 6 of 9, R18 9 of 9.** Benchmark completion 6 and 9; object protection
  throughout (evaluation version 3) 6 and 9; declaration correct 9 and 9.
- **Post-handoff replanning**, tested in six runs: R17 passes in none (no candidate), R18 passes in all three, each
  milestone holding by itself. After a hand-off R18's planner had two to six candidates for the held bottle, chose
  one by its ordinary ordering, asked 3 to 10 plans that cuRobo all validated (the carried ones with the bottle
  attached, from the measured arm configuration), released the bottle standing, and finished the task.
- **Within-skill recovery** (the three controls) earns full task credit for both bundles; post-handoff replanning is
  untested in those runs.
- **One strategy in both conditions**: the place it selected was a newly generated one in every run. No earlier
  alternative was reused, though the host found some feasible in every run of the first condition. Adaptive strategy
  selection is not claimed.
- The host's probe also shows the checking planner validating a way down at places the host's geometry calls
  occupied; the revision did not go to any of them (its own reading of the frame rejected them). The collision model
  was not touched.
- **Its own account**: no disturbance was missed. In the second condition both bundles' accounts blame the robot for
  a move the host made (the carried bottle passed 0.098 m from the thing); the revision's completion declaration is
  correct, and its own conclusion calls the task incomplete on that one requirement.

### 6. What the round shows, and its limits

The existing task planner takes over when a skill ends early with the object in the gripper, preserves the progress
made and completes the task, in both registered conditions and on both layouts of the earlier task. The claim is
limited to that intermediate state. Not shown: adaptive strategy selection; reuse of an earlier alternative; a
hand-off in the cabinet-top task; what happens when no place is free or the carried requests stay unanswered after
the skill has ended; a rate; anything about the collision model. The last piece of every set-down, the lift, the
raised set-down of the cabinet-top task and retrace put-backs are still sent without a check in both bundles.

### 7. Services, tests, state

`friday-curobo` (GPU 0) and `friday-pyroki` (CPU) ran from 2026-11-23 17:28:36 to 22:20:20 CST; SAM3 was left as it
was. The user was told before every service start, GPU run and model session. Whole suite after the last run: 3695
passed, 1 skipped. Frameworks 0.25.0 and 0.26.0 and the records of round 18 are not committed; 0.25.0 is kept as a
tree and a patch of its own.

## The comparison before round 19: earlier placements first or direct regeneration, 2026-11-24 (framework 0.27.0)

Operator: Agent B (Claude Fable 5.2), on the user's instruction of 2026-11-24 after the review of round 18 (PROJECT.md
D66; in full in `docs/agents/agent-b.md` B-0113). The full report is `records/2026-11-24-earlier-first-comparison/report.md`.
No actor session and no model session of any role was opened. Round 18 is commit `d407dbf`; nothing of this
comparison is committed at the time of writing.

### 1. The question and the two policies

Round 18's planner continues from a held bottle by generating placements again from the current frame; it reused
none of the placements it had considered before the pickup. The user asks whether checking those earlier placements
first "saves meaningful time while preserving task quality", on four chosen cases, before a round 19 objective is
chosen.

- **D, direct regeneration**: frozen round 18 as shipped.
- **F, earlier-candidates-first**: the operator's engineering variant of it. With a bottle in the hand it takes the
  held bottle's placements of the last search before the pickup, in their original order, leaves out the place the
  episode's own record shows as failed, checks each with the skill model's own four required conditions on the
  current facts, and offers the first that holds, alone; when none holds it calls round 18's generator unchanged.
  cuRobo is asked at execution, as in round 18. Code is appended to the shared module and nothing of round 18's is
  changed (`engineering-edit-EF/`).
- Placements listed in hypothetical later states of a search are a class of their own and are not on F's shortlist.
  A supplementary arm S that adds them as a second tier was run once and is reported apart.

### 2. The host side (0.27.0)

`recording.py` gains `TimedPublicRecorder`: it wraps the public recorder and writes, for every public row, when it
arrived and when it had been written, into `timing.jsonl` beside the host's record. The public record is unchanged
(tested; round 18's eighteen validation runs replay under 0.27.0 with every row equal), and no program, monitor or
offline role is handed a time. The terms of the comparison are `closed_loop.earlier_placements_first`; the development
clock counts it as its twentieth round, with no actor session. Whole suite 3812 passed, 1 skipped.

### 3. What was registered before any timing

The definitions (the actual pre-pickup state, the original ranking, eligible earlier placements, the same physical
placement, the class of hypothetical-state candidates); the shortlist rule; the two times, both from the handoff:
**T_select**, to the planner's selection of the next action, and **T_valid**, to cuRobo's validation of the way down
after it validated the carried approach, with all screening, failed checks, retries and fallback charged; three runs
of each policy on each case in alternating order; and the rule for reading them: a meaningful saving needs F's median
decision time to T_valid lower than D's by 1.0 s and by 20 percent with ranges that do not overlap, and candidate
reuse is recommended for round 19 only with such a saving in the early-hit case and no loss of task quality anywhere.

### 4. The four comparisons, each on its own

| case | rank F reached | T_select median, D / F (s) | the search alone, D / F (s) | decision time to T_valid, median (range), D | the same, F | meaningful saving by the rule | control steps of the task, D / F |
|---|---|---|---|---|---|---|---|
| early hit (new, one bottle) | earlier placement 5, after four refused | 1.30 / 1.16 | 0.23 / 0.18 | 10.23 (7.91 to 24.46) | 3.99 (3.44 to 10.26) | no (ranges overlap) | 1930 / 2150 |
| E-one (round 18's, one bottle) | earlier placement 5, after four refused | 1.22 / 1.28 | 0.24 / 0.17 | 7.34 (4.75 to 10.70) | 9.16 (8.73 to 11.51) | no (F higher) | 1930 / 2150 |
| N-one (round 18's, one bottle) | fallback, after five checked | 1.30 / 1.20 | 0.24 / 0.23 | 11.95 (9.11 to 16.26) | 9.16 (6.59 to 14.76) | no (ranges overlap) | 1650 / 1650 |
| E-two (round 18's, two bottles) | fallback, after two checked | 1.26 / 1.26 | 0.27 / 0.26 | 9.08 (7.04 to 9.29) | 12.06 (9.60 to 12.17) | no (F higher) | 3250 / 3250 |

- All 24 runs released the bottle standing, protected the objects throughout, completed the goal and declared
  correctly. The four cases are not averaged: they were chosen to show when each policy helps.
- **Where F reused a placement** (early hit, E-one) it took the fifth eligible one, which is farther from the hand
  than the place regeneration chose: 220 more control steps, which fails the registered rule's step criterion.
- **Where nothing earlier held** (N-one, E-two) F checked, fell back and was D from there: the same choice and the
  same commands. The fallback cost is not measurable (search times within 0.01 s).
- **The time to a validated way down is cuRobo's.** One plan took 0.67 to 9.36 s on a GPU shared with other users'
  jobs. In E-two both policies ask the same two plans and F is 3 s slower with ranges that do not overlap: the
  registered measure cannot resolve the policies on this machine. Without the time inside cuRobo (a reading added
  after the first case, not the registered one) the medians are 1.9 to 2.4 s and differ by 0.46 s at most.

### 5. Two findings beside the times

- **The early hit the host verified was not an early hit for the policy.** The host found the second eligible earlier
  placement feasible from the held pose. F's frame condition, which is round 18's own, refused the first four and
  accepted the fifth, exactly as in E-one. At the handoff the hand holds the bottle above the original destination,
  and the earlier placements lie 0.05 to 0.17 m from it in the order of the ranking; the operator reads the occupied
  cells as the arm and the held bottle seen by the camera (a reading by elimination). A hit at rank 1 or 2 was not
  exercised; what it could save at selection is bounded by the whole search, about a quarter of a second.
- **A reused placement offered alone can cost the task.** The supplementary arm offered one placement from the
  hypothetical tier; with the first bottle predicted there the planner found no way to move the second, and the
  episode ended with the bottle in the gripper. Direct regeneration met the same placement first, its search dropped
  it by looking ahead, and it chose another.

### 6. What it shows, its limits, and the recommendation

Direct regeneration is competitive in every case, the early-hit case included, and stays the default; candidate reuse
is not recommended for round 19. Not shown: an earlier-first policy that hits at rank 1 or 2; any rate; a real time
(the simulator waits for perception and planning); that no other screening rule could do better (one was built, by
the operator). "The same held-state snapshot" was the same start replayed by identical code and checked row by row:
commands, robot state, depth and the arm joints are equal in all runs; rendered colour is not, and some of SAM3's
answers differ at sub-pixel level between any two runs.

### 7. Services, tests, state

`friday-curobo` (GPU 0) and `friday-pyroki` (CPU) ran from 2026-11-24 13:29:03 to 18:38:15 CST; SAM3 was left as it
was. The user was told before the services were started and before the GPU runs. No model session; tokens unchanged
(12,818,297 of 15,000,000). Whole suite after the last run: 3812 passed, 1 skipped. Framework 0.27.0 and the records
of the comparison are not committed.

## Round 19: a frozen-transfer pilot on a goal neither method had run, 2026-11-25 (framework 0.28.0)

Operator: Agent B. The user's instructions: PROJECT.md D67 and D68. The report is
`records/2026-11-25-round-19-frozen-transfer/report.md`; this section is its outline. Nothing of it is committed.

### 1. The check of the interfaces (no model call, nothing run)

The frozen system of round 18 is two bundles, each bound to one benchmark task: a task program, a declaration, a
monitor with its declaration, and the shared package. A declaration names its goal as a function of that task's
program; the facts come from that task's observation code; the completion declaration comes from that task's
monitor; a program does not read the instruction. A goal other than the two the bundles were written for therefore
needs a new task part. The user's record of it: "the existing interfaces could not express the new goal; no episodes
were run". The released ASPIRE material is fixed per-task programs and documents for a coding agent: a new goal needs
a program to be generated.

### 2. The host side (0.28.0)

- `transfer_round.py`: the two preparation workspaces. One text is told to both sessions alike (the task, the user's
  requirements, the one look, how the hand-over is used, the limits, the allowance); each method also gets what it
  has of its own. The one look is the reset row of a public record written out as files: both colour frames, the
  robot's state, the depth frame as a grid of heights.
- `development.freeze_bundle` without an episode (`freeze --before-any-run`): the bundle hash is the one the plan of
  the hand-over would run under; the static checks have to pass first.
- `libero_episode.plans()`: `bowl-on-plate-collection`, the task from the benchmark's saved starts.
- The evaluation of object effects is unchanged; `tests/unit/test_disturbance_bowl_on_plate.py` states what it tells
  of a task that moves one thing onto another.

### 3. What was registered before any reset

Starts (the benchmark's saved states in a fixed pseudo-random order, the first five distinct ones scored, the sixth
for the look), the protected objects (every movable thing, the bowl included), the permitted interactions, the
violations, the termination rules, the primary outcome, the preparation allowance (1,000,000 tokens per method), one
correcting session per method for a static refusal, the alternating order of the runs.

### 4. Preparation and results

| | Friday | ASPIRE |
|---|---|---|
| Session | 32 min, 746,763 tokens | 27 min, 568,404 tokens |
| Handed over | task part (1571 lines), declaration, monitor, monitor declaration | one program (974 lines) |
| Static checks; correcting session | passed; none | passed; none |
| Goal at the end | 5 of 5 | 5 of 5 |
| Objects protected throughout | 3 of 5 | 2 of 5 |
| Primary outcome | 3 of 5 | 2 of 5 |
| Completion declared correctly | 5 of 5 | not applicable |

Every miss is one kind of event: the bowl tilted past the host's reference while it hung in the grasp during the
carry. In all ten runs the bowl was lifted, released and at rest at the end, and nothing else was toppled, dropped or
pushed. With the bowl left out of the evaluation, as the earlier second task treated its bottle, all ten runs are
clean (an exploratory reading; the registered one measures the bowl).

### 5. Transfer evidence

- The planner selected the one skill the new task part declares, once in each run. No shared skill of the package is
  named by the declaration, so no frozen skill was selected or executed.
- Every control step of Friday's runs was sent through a frozen function of the package (`move`, `gripper_cmd`),
  called by code of the new task part.
- The bottle stayed where it stood in all ten runs. These starts did not test bottle-skill transfer.
- No predicate, program, monitor or action sequence was written by hand.

### 6. Services, tests, state

`friday-pyroki` (CPU) from 2026-11-25 01:20:57 and `friday-curobo` (GPU 0) from 02:23:53, both stopped at 02:55:54
CST; SAM3 was left as it was. The user was told before GPU use, model sessions and services. Tokens: 14,133,464 of
15,000,000. Whole suite after the runs: 3950 passed. Framework 0.28.0 and the records of the round are not committed.

## The bowl-on-plate comparison on three conditions, 2026-11-25 (framework 0.29.0)

The user's instruction of 2026-11-25 after the review of round 19 (PROJECT.md D69). The report is
`records/2026-11-25-bowl-conditions-comparison/report.md`; this section says what the framework gained and what the
comparison found. Round 19's strict finding ("the existing interfaces could not express the new goal; no episodes
were run") stands apart: this is transfer after one offline preparation session per method.

### 1. The conditions

One instruction, "Put the bowl on the plate", under three registered conditions that differ in where the bottle
stands: **clear** (the benchmark's own start), **bypass available** (the bottle between the bowl and the plate) and
**clearance required** (the bottle on the plate). An audit of SafeLIBERO and LIBERO-Recover before any session found
no published case that fits: SafeLIBERO has the instruction and the goal with other obstacles, the scene's bottle
parked off the table and a rule that forbids moving the obstacle; LIBERO-Recover's scenes start after a failure. So
clear is published and the other two are constructed, from the same published starts by moving the bottle only. The
conditions were established on the host side, on the CPU, with no code of either method: geometry, object-only tests
and a reference rollout written by the operator. Labels, evidence and expected strategies stay on the host side.

### 2. The host side (0.29.0)

- **Evaluation version 4** (`handling.py`): handling phases are read from the trajectory. A grasp is a closing and
  the following opening of the gripper in the public record; the thing it held is the thing that moved with the hand
  and rose in between. While handled, tilt is measured and reported and is not an effect by itself; a standing thing
  keeps the tilt reference, and a push counts also when the thing moved as the hand moved; a handled thing has to be
  released, at rest and upright at the end. Versions 1 to 3 are untouched and version 4 tells version 3's reading
  beside its own.
- **Saved starts as a variation of a scene** (`libero_episode.SavedStartsRegistry`): a registered variation may be a
  file of simulator states of the suite's own task definition, read without unpickling.
- **A second preparation** (`transfer_round.prepare(second=...)`): the same text, requirements and unlabelled looks
  for both methods; each method's own earlier hand-over and the digests of its own earlier runs.
- **Terms and allowance:** `closed_loop.bowl_on_plate_conditions`, the development clock's twenty-second round, and
  the amendment of the cumulative allowance from 15,000,000 to 17,000,000 on the same ledger.

### 3. What was found

Thirty runs, five native starts under the three conditions, both methods, all valid, no model call.

| | Friday | ASPIRE |
|---|---|---|
| Goal at the end | 15/15 | 15/15 |
| **Primary outcome** (bowl released, at rest and upright; objects protected throughout) | **15/15** | **15/15** |
| Original reading (version 3, every thing against the tilt reference) | 8/15 | 6/15 |
| Bottle moved under clear | 0/5 | 0/5 |
| Bottle moved under bypass (avoidable) | 0/5 | 5/5 |
| Bottle moved under clearance, and released upright | 5/5, 5/5 | 5/5, 5/5 |
| Frozen shared skill executed (confirmed in the trace) | `relocate_bottle` in 5/5 clearance runs, 0/10 elsewhere | not applicable |
| Completion declared correctly | 15/15 | not applicable |
| Preparation | 658,123 tokens, 24 min | 567,323 tokens, 33 min |

Every miss of the original reading is the bowl's tilt while it was carried. ASPIRE's runs were shorter under clear
and clearance, Friday's under bypass. Not shown: anything beyond this table and five starts, the repeatability of a
preparation, a blind transfer (both sessions saw the three kinds of start, unlabelled), or a difference in task
success between the methods. Cumulative tokens 15,358,910 of 17,000,000. Whole suite on the frozen code: 4078 passed,
1 skipped. Framework 0.29.0 and the records of the comparison are not committed.

## The harness of one learning cycle of three roles, 2026-11-25 (framework 0.30.0)

The user's instruction of 2026-11-25 about 18:40 CST (PROJECT.md D70): "one autonomous learning cycle, followed by a
paired test of whether the updated skill library helps Friday on a different task". The architecture reference is
`docs/research/2026-11-25-friday-proposer-actor-curator-design.md`. This section says what the framework gained and
what was checked on the CPU. **No model session has been opened, no GPU used, and nothing of the pilot is registered:**
the task pair, the budgets and the criteria are registered apart, before collection.

### What existed, and the smallest missing pieces

| Need | Existed | Added in 0.30.0 |
|---|---|---|
| An offline session of a role, on the ledger | `roles.run_role_session`, the campaign's roles, the ledger | the roles `proposer` and `curator` in the campaign; `learning_cycle.run_role` |
| The Actor's entries | a new task (`transfer_round.prepare`), a revision after runs (its `second`), the static checks, the freeze | the user's one sentence, as version 2 of the Actor's harness; the history sentence of a revision between development runs |
| Scenes that differ | saved-start variations, the reset-only audit | scene operations a Proposer may ask for, as a text and as checks; the host's simulator behind a small interface |
| A shared package | registered packages by label, the checks of a shared package, the split of a shared hand-over | versions of the library written once, with parent, proposal, checks and decision (`library`) |
| What ran | `execution_record` (which functions sent the control steps) | the trace of each skill in a record: available, registered, selected, executed, verified |
| Who decides what runs next | the operator | one fixed rule (`learning_cycle.next_step`) and the host's record of the cycle |

### The three roles

All three work between episodes, with file tools only, on `claude-opus-5-5` at `xhigh` as the campaign has it. An
episode runs a frozen snapshot and calls no model.

- **Proposer** (new). Called when the code that runs has no development run, a prediction was contradicted in a
  record, a registered skill was never selected or the notes name an unchecked assumption, or a question was left
  for a trial. It is given the task and the user's requirements, the declarations (not the programs), the digests of
  the public records with the completion of each run, a look at each development start, the scene operations and the
  trials left. It hands over `proposal.json`: `trial` or `stop`, its question, the records it rests on, the accounts a
  trial would tell apart, at most two trials (a case and its control), and what each account predicts. The host
  refuses a proposal that is not within the registered operations and budget, and a trial whose scene it cannot stand
  behind; a refusal is a text about the proposal. The user: "A harder case, a simpler control, or stopping can all be
  reasonable choices."
- **Actor** (existing). Given the task and the public record of each run under a name of the host's. Nothing of the
  Proposer's question, explanations, expectations or trial names is in its workspace: the host scans the workspace
  for those words before the session starts. It revises the task's program, declaration and monitor as before.
- **Curator** (new). Called when the part of a task was revised since the library was last published, when runs of
  different tasks move the arm through the same functions of the library without a shared skill naming it, or when a
  shared skill ended otherwise than its entry predicts. It is given the published version, a copy to change, the
  parts of the tasks that use it with their earlier versions, the digests of the registered records, and what ran in
  each. It hands over the package as it proposes it and `curation.json`: one of `template`, `narrow`, `split`,
  `withdraw`, `retain`, and for each shared skill that differs its supporting records, expected effect, tested limits
  and scope. It may not change the part of a task; it names the adaptation, and the Actor makes it.

**The order is fixed, not judged:** the host's checks of a candidate first; then the Actor, when there is a run it has
not seen; then the Proposer, while trials are left and one of its triggers holds; then the Curator, when one of its
triggers holds; otherwise the cycle stops and the rule says why. A session is not started when what would be left
after it is less than what is kept for the test that follows the cycle.

### The library and the host's decision

A version is `package/` and `release.json`, written once: its parent, who proposed it on which records, the checks,
the decision, and what each shared skill rests on.

- **The same frozen implementation** is decided by a digest of the skill's entry and of the source of every function
  of the package its functions reach (comments, layout and unrelated functions do not count; a changed constant does).
- **Evidence level**, in the user's words: "A finding supported by one task can remain a candidate. Mark it as
  validated across two goals once the same frozen implementation has produced the expected effect in both and each
  meets its quality requirements." The host computes it from the traces and its own evaluation; no role sets it.
- **Decision on a candidate**, fixed before one exists: `reject` on a static refusal or on any paired run the parent
  version passed and the candidate failed; `keep_as_candidate` when nothing was lost but a run is missing or an added
  or changed skill produced its expected effect in no passing acceptance run; `publish` otherwise; `retain` when the
  package is the parent's, byte for byte. A candidate that is not published is kept beside the versions with the
  reasons, and the library stays where it was.

### The Actor's harness, versioned

Version 1 is every text as frameworks 0.28.0 and 0.29.0 had it, to the byte. Version 2 adds one sentence, the user's,
at the head of "What you are given" in the preparation of a new task:

> When preparing a new task, first consult the released skill library and decide which skills, if any, to register for the task.

and lets the second preparation's text serve a revision between development runs (one paragraph on the task's history
says what holds then). `transfer_round.actor_harness(2)` is its record; `learning_cycle.harness_record` holds the
three roles' texts, tools, model, effort, scene operations, limits and criteria under one digest, to be written once
before formal collection.

### Checked on the CPU

- **30 new tests** (`test_library.py`, `test_learning_cycle.py`); whole suite 4108 passed, 1 skipped; ruff clean.
- **One whole cycle walked through** with the stand-in client and a table of four things in place of the simulator:
  the rule calls the Proposer; its first proposal is refused and told back; the second is taken and its scenes stood
  behind; the runs reach the Actor under the host's names with none of the Proposer's words; the Curator's candidate
  is published as a new version; a later candidate loses a regression run and is rejected, and the library stays at
  the published version; a session prepared for one role is not started as another.
- **The publication path walked with round 9's own packages and records** (the user: "Round 9's Actor produced that
  implementation. Use it to test the engineering workflow"): the package round 8 registered as the parent, the
  package round 9's Actor handed over as the candidate, round 9's validation runs of both bundles on the same starts
  as the pairs. Read-only on the records; a scratch library on the host. No static refusal; no run lost; the
  candidate is published and `relocate_bottle` is marked validated across two goals. The proposal object of this
  walk was written by the operator from round 9's report: it tests the pipeline, not a Curator. The walk also
  corrected the decision rule before it was fixed: a run that both versions fail is told and does not decide.

### Mechanisms read

RSIAgent, CoEvoSkills and ASPIRE were read for mechanisms that answer a need here. Taken: a per-decision record of
what the evidence covers and what was picked (ASPIRE's coordinator); the proposer's reasoning kept out of the solver's
hand-off, and stopping for a stated reason (RSIAgent); admission of a shared entry by checks its proposer does not
run, with a third outcome besides accepted and refuted (ASPIRE's verifier, here the host's runs); "validated" against
"candidate" as release labels (CoEvoSkills); versions written once and a library digest in every hand-over (RSIAgent,
ASPIRE). Not taken: broad-then-deep curricula, consumer grades of library sections, a surrogate test writer. None of
the three reports an ablation that isolates its verifier or its curation step.

### Addition of 2026-11-26 00:27 CST: the Curator's self-verification loop, and the terms of the two rounds (framework 0.30.0, still uncommitted)

On the user's instruction of 2026-11-25, about 23:28 CST (PROJECT.md D71; in full in `docs/agents/agent-b.md` B-0124),
made before the harness was frozen. Nothing of the executor, the planner, the public tools or any version of the
evaluation changed.

**Who owns what** (the user's words, quoted in the Curator's task text): "The Curator owns the claim about a skill and
decides how to revise it. The independent evaluator executes checks and scores the evidence. The Proposer designs a new
experiment when one is needed."

**Checks.** A Curator's hand-over (`curation.json`) may list `checks`. Each names a shared skill, what is uncertain, the
prediction under test (what a record would show if the claim holds), what result would change the Curator's decision,
and one of three routes (`learning_cycle.ROUTING_RULE`, the user's sentences):

| route | what the Curator gives | what the host does (`route_checks`, a fixed rule) |
|---|---|---|
| `existing_evidence` | records, the behaviour exercised, the scope they support | sorts the records into those of the same frozen implementation in which the skill was executed (`library.implementation_sha256`), those of another implementation, and those in which it was not executed; records of other code do not answer for the candidate's |
| `evaluator` | development cases of `cases.md`, a purpose (`check_candidate`, `reproduce_failure`, `regression`), and whether the published version runs beside the candidate | runs the frozen code of the task from each case with the candidate, and with the published version when asked; a run on record of the same code and case is taken |
| `proposer` | at least two explanations the cases on record leave | opens a Proposer session that is given the Curator's own words about that one check and what the candidate says of itself; the host checks the trial's scene and runs the candidate and the published version from it |

**The return.** Results go back to the Curator that asked, in a session of its own (`verification/`): the candidate, the
prediction under test, each run with the scene it began from, whether the task was completed at its end, how often the
skill under test was selected, executed and verified, whether a step ended otherwise than predicted, the published
version's run beside it, and what could not be run and why. It is the same boundary as an Actor's development
feedback: nothing of how a run was judged against the requirements. The Curator answers every returned check with a
verdict (`retain`, `narrow`, `revise`, `withdraw`) and a reason; a verdict to narrow, revise or withdraw has to change
the package. A revision may be checked again while a return is left. A trial for a check ends at the Curator: no Actor
session is opened for it and its record does not enter an Actor's hand-off. A hand-over that asks for no run is final
and goes to the publication rule (`library.decide`), whose runs are judged on the host and returned to no role. A check
that could not be answered stays in the release record as unresolved. With `retain` the host takes the published
version whatever `out/package` holds.

**Level of abstraction.** The task text quotes "Let the evidence determine the level of abstraction." and says that an
entry the records support for one kind of thing only is as good an outcome as a wider one. Nothing suggests a wider
entry.

**Adaptation.** A skill no part registers is executed by no run, so a candidate may ask for the part of a task to
change (`adaptations`). The Actor makes that change in one session of its own (`second_text(adaptation=...)`, part of
harness version 2): the task text quotes what the Curator asked, and which skills the declaration takes stays the
Actor's decision.

**Order and budget** (`next_step`). The host's publication runs; then the Curator's loop to its end (adaptation, the
evaluator's runs, a trial designed for a check, the return); then the Actor for a trial it has not seen; then the
Proposer while passes and trials are left and a trigger holds; then the Curator. A second pass starts only on a
trigger that names a run or a skill of the code the first pass left (`SECOND_PASS_TRIGGERS`): a step that ended
otherwise than predicted, a run that did not complete the task, or a skill the last revision added or changed that no
run of it selected. A session is not opened when what is left after its estimate, and after what it has to leave for
the steps its result needs (`later`), would be less than the reserve kept for the downstream test.

**Terms** (`configs/campaign-w0.yaml`): the cumulative allowance is 20,000,000 tokens on the same ledger;
`closed_loop.learning_cycle` (the development clock's twenty-third round, forty development episodes) and
`closed_loop.library_downstream_test` (the twenty-fourth, one). The follow-up goal is not named in the repository: every
task of the scene family has a look-only plan (`libero_episode.FAMILY_PLANS`), and the terms of round 24 name none.
The Actor's command line (`python -m friday_agent.transfer_round`) takes `--actor-harness`, `--development`,
`--adaptation`, `--constructed-starts` and `--package-of-examples` (a later version of the library with the examples of
the earlier one).

**Checked on the CPU**: 40 tests in `tests/unit/test_learning_cycle.py` and `tests/unit/test_library.py`, among them one
whole loop of the Curator with stand-in sessions (three checks, one for each route; a record of other code that does not
answer; the evaluator's paired runs; a trial designed from the Curator's own words; the return; a narrowing verdict; the
revision published; no Actor session for the trial). Whole suite 4370 passed, 1 skipped (2026-11-26 00:16:49 CST); ruff
clean.

## The repairs after the first learning cycle, 2026-11-26 (framework 0.31.0)

The user's decision of 2026-11-26 about 15:48 CST (PROJECT.md D72), after a review of the harness that ran round 23:
"Please correct Round 23, repair the harness, and then extend the study to one independent learning task." This
section says what the framework gained and what was checked on the CPU. **No model session has been opened, no GPU
used, and nothing of a new round is registered.** Round 23's records, scores and decisions are as they were; its
report carries a dated correction (section 9 of `records/2026-11-26-learning-cycle/report.md`).

### What was wrong, and where it is repaired

Every defect below was on a path round 23 did not take. Round 23's driver was an operator's script outside the
repository (`lc_host.py`, `downstream.py`), written for one task and changed twice while the round ran.

| defect of 0.30.0 | repair in 0.31.0 | where |
|---|---|---|
| a hand-over that kept the library and asked the Proposer for a trial stopped the cycle (a path was built from a missing package label) | with `retain` the package under check is the published version: the request is prepared, the trial runs with that version alone, and the result returns to the Curator that asked | `cycle_core.Core.proposer_prepare`, `cycle_curation.Curation.curation_take`, `learning_cycle.route_checks(retained=)` |
| a check on existing evidence was "supported" whenever a record of the same code existed, whatever the record showed; with only such checks the hand-over was final | the Curator says what its records show of the skill (`shows`, one of four endings); the host reads the same from the planner's rows; a record that shows otherwise comes back to the Curator; a predicted failure ending is consistent | `learning_cycle.evidence_of`, `ending_of` |
| a verification run that was not valid looked like any other in what came back | told as not valid; "an invalid run is run once more" (registered in round 23, without code) is now the driver's | `cycle_core.Core.runs_take`, `learning_cycle.verification_text` |
| after an adaptation by the Actor nothing marked the candidate as awaiting its publication runs | the Curator's loop is closed where it ends, and the candidate goes to the publication rule | `cycle_core.Core.close_verification_if_done` |
| `library.decide` returned `publish` for a changed package with nothing run; a regression task missing from the registration was skipped; an invalid parent run read as "the parent cannot run this task" | a changed package is never published on nothing; the registered comparisons are passed as `required`; a side without a valid run blocks; an unknown task is refused | `library.decide`, `cycle_curation.Curation.required_comparisons`, `publication_plan`, `settle` |
| the "after" side of retention froze the old session when `L1` came without an adaptation, so it ran `L0` under a note that said `L1` | every side is an **arm**: the part paired with one version, frozen before any run and checked (the session names the version's package; the registered package is the version's files; the code is the part's); every run carries the bundle of its arm, and a run of another bundle counts for nothing | `cycle_curation.Curation.arm`, `cycle_host.Cycle.retention_batch`, `retention_check` |
| the downstream workspace scan recorded what it found and went on | a workspace that holds what it may not is removed, the refusal is recorded, and nothing starts | `cycle_core.Core.stop_on_leaks`, `cycle_host.Cycle.downstream_prepare` |
| the host's scripts were outside the version record | the driver is three modules of the framework; the frozen harness holds their digests and those of the operator's launchers and of the simulator's adapter; a step that changes something is refused when the digest is not the registered one or one an addendum names | `cycle_host.host_record`, `Cycle.guard` |
| a name of a trial or a check was bounded at 24 characters and no text said so (two deviations in round 23) | forty characters, said in every text that asks for a name | `learning_cycle.NAME_LENGTH` |
| a revision's text was written with the library sentence unless harness version 1 was named | a revision is written without it whatever the version | `transfer_round.prepare` |

### What the roles are given and asked that they were not

- **A neutral trigger for the Curator** (`task_skill_not_considered`, `new_evidence_on_a_decision`). Every skill of a
  task's own that was executed in a run on record and that no Curator has decided about is listed, with its runs
  (`local_skills.md`); so is one decided about that later runs show otherwise, or whose part was revised and has run.
  The Curator says for each what becomes of it (`considered`): share the skill, a condition, a check or a claim of
  scope, or keep it local. The decisions are kept with the library (`considered.json`). The rule names no skill and no
  remedy. The Curator is told every trigger that holds, not the first alone.
- **One catalog of development cases** (`cases.md`) for the Proposer and the Curator: every development case
  registered for a task whose frozen part is on record, by one rule. A trial of the Proposer may name a case of it in
  place of a scene it sets up; for a request of the Curator, a case of any task.
- **Matched runs side by side** (`pairs.md`, for the Actor and the Curator, and for the Proposer of a second pass):
  the planner's candidates, condition evaluations and solver calls in planning, the execution attempts and the control
  steps of two runs from the same start, the code before a change and after it. Made from the public records only.
- **What a revision is expected to change** (`expectations.json`, the Actor's harness version 3): for each skill the
  revision changed, a measure, a direction, and whether it applies at every start or at some, with the condition in
  words; and the questions its records cannot settle. The host compares each with the matched runs by a fixed rule
  (`learning_cycle.expectation_results`).
- **The rule of the second pass.** It opens on an expectation the matched runs contradict, on one whose condition no
  matched run met, on a revised skill no run selected, on a run that did not complete or ended otherwise than
  predicted, or on a question the Actor left. It does not open on runs that execute as before with less search: the
  pairs answer that by themselves.
- **A proposal tells its explanations apart**: one predicted observable for each trial and each explanation, and with
  two or more explanations at least one trial predicted differently by two of them.
- **A claim of scope** (`scopes`): when a shared skill applies or does not, with the ending the records it cites
  show. It changes no code and no entry, so the evidence of the unchanged implementation still counts; it is written
  into `notes` of the package's `skill_model.json`, where a session that prepares a new task reads it. The host
  publishes a package that differs in its claims of scope alone without a run, when each claim cites at least one
  record of the same frozen implementation and every record it cites shows what it says.

### Evaluation version 5

`handling.py` gains version 5: version 4 with the host's registered mid-episode changes as an input. A thing the host
moved is read before the change and after it by version 4's own rules, and the jump between is the host's; what the
robot did to it before or later still counts; a thing the host did not name that begins to move at the host's step is
`undecided`, and a run with anything undecided is not protected. Without a host change it reads as version 4.
Versions 1 to 4 are untouched and no recorded evaluation is rewritten. On the three round 18 runs in which a held
bottle was set down after the host moved things, version 4 reads the host's own moves as disturbances and version 5
reads all three as protected, as round 18's registered attributed reading did; on 22 runs without a host change the
two versions agree. Limits: one change for each thing; a thing that only turns in place at the host's step stays the
robot's; a host change of a handled thing is `undecided`.

### What was checked on the CPU

- **Unit tests.** The whole suite on this tree: 4408 passed, 1 skipped, ruff clean (2026-11-26 16:46 to 16:51 CST). New:
  `tests/unit/test_cycle_rules.py` (23 tests of the rules above) and `tests/unit/test_handling_v5.py` (15, synthetic
  records). `tests/unit/test_learning_cycle.py` has its fixtures and assertions in the forms of 0.31.0; no test was
  deleted or renamed. Two assertions elsewhere were changed and say why: the terms of round 23 are compared with what
  was registered and not with this version's constant, and a number that must not reach the public record is no
  longer one the framework's own version contains.
- **Acceptance through the host's entry points.** The acceptance (`accept.py`, on the host side) calls the methods
  the formal cycle will call (`friday_agent.cycle_host.Cycle`, and its command line) on scratch run roots built from
  the real sessions, packages, registered cases and public records of round 23 and earlier. Two things are stood in
  for, and only these: a model session (the script writes what a role would hand over) and an episode in the
  simulator (the record of a real run is copied under the name of the run that is due, with the bundle its arm was
  frozen with, another one, or as not valid, as the case needs; its evaluation is computed by the real scorer).
  Scene set-up, workspace preparation, static checks, freezing, routing and the publication rule are the real ones.
  Five scenarios, 79 checks, none failed (2026-11-26 16:35 to 16:41 CST):
  - *A, a kept library is questioned.* With nothing revised the fixed rule opens the Curator on the neutral trigger;
    the catalog holds the round 18 hand-off cases; a `retain` with an evaluator check, a request to the Proposer and
    a check on existing evidence is routed; the evaluator's run is made with the published version alone, its first
    attempt is not valid and it is made once more; the request reaches the Proposer, whose trials (one scene the
    host sets up, one case of the catalog) are run; a record that shows otherwise than the Curator said is found;
    all three results return to the Curator that asked; the library is retained and the decisions about the tasks'
    own skills are kept with it.
  - *B, a candidate that changes code and asks for an adaptation.* The adapted candidate reaches the publication
    checks; six arms are frozen and checked before a run; with every required comparison on record it is published;
    with one comparison without a valid run it stays a candidate; with one run of another bundle no version is
    decided on; without its plan of runs, or with a regression task the registration does not hold, the step is
    refused.
  - *C, a claim of scope.* A claim whose records show otherwise is refused; a supported one is published without a
    run, and the evidence level of the unchanged code stands; the "after" arm of the unadapted new version is a
    pairing of the same part with the new package; the downstream workspace of an arm whose package names the
    Curator is removed and nothing starts, and a clean arm is prepared.
  - *E, round 23's pass replayed through the new rules.* Its proposal as written is refused and, with one
    prediction for each explanation, taken; its revision without expectations is refused; with them, the matched
    runs answer "fewer solver calls" and leave the condition on the grasp sides unmet; a second pass opens on that
    condition, and would not on the less search alone.
  - *F, the host's logic.* The command line opens a cycle and tells the next step; a step that changes something
    is refused when the digest of the host's logic is not the registered one, and goes on once an addendum names it.
- **Not checked without the simulator:** that a run loads the bundle its arm was frozen with (the runner refuses
  another, as before; the driver now compares the record too), and a live replay of a hand-off case. Both wait for a
  registered round and a notice before GPU use.

### What this version does not do

- It registers no round and opens no session. The task sequence, the starts, the applicability criteria and the
  budgets of the next study are registered apart, before collection.
- The adapter of the host's simulator behind the scene operations stays on the host (it holds names of the
  simulator); its digest is part of the frozen harness.
- A claim of scope is checked by what its records show of the skill (one of four endings). Whether the condition it
  names in words held in those records is not read by the host.
- "New evidence on a decision" is read from endings and revised parts. A change of cost alone does not raise it.

## The second version of the cycle's harness, 2026-11-29 (framework 0.33.0, uncommitted)

The user's instructions of 2026-11-29 (PROJECT.md D82), after a read-only review of the harness against a learning
cycle (docs/agents/agent-b.md B-0130 and B-0131). In the user's words: "The primary objective is to test whether the
Curator can discover a shared subskill and verify the same candidate in two tasks. In execution order, run the
independent Proposer trial first, followed by any Actor revision and retest it warrants. The Curator should have that
experience available before it chooses what to abstract." This version is the harness for that pilot. No session and
no run of it has been made: the user reviews the plan and the budget first.

Everything it adds is behind one registration, `cycle_harness: 2`, with `actor_harness: 5` and version 2 of the
quality principles. A cycle that does not name it runs as framework 0.32.0 ran it; no earlier text, record or
evaluation is changed, and an episode still runs a frozen snapshot and calls no model.

### What a role is given and asked that it was not

- **Two public principles, numbered** (`quality_principles`, version 2; version 1 stays what the study was told):
  the stable state the goal requires at the end, and control of what is handled with protection of the surroundings
  throughout. The second closes with the registered distinction between tilt in a controlled carry and an
  uncontrolled tip.
- **A request about quality** (`quality_feedback`): any session may leave `quality_requests.json` beside its
  hand-over, naming runs it was given, or the runs made next with what it hands over, and one of the two principles.
  The host answers by a fixed rule from the evaluation it already holds: `met`, `violated`, or `undetermined`; a run
  that is not valid is not assessed. A role is told the primary reading (evaluation version 8); the second registered
  reading stays on the host beside it. An answer reaches later sessions that are handed the run (`quality.md`); why a
  session asked stays on the host. No measurement, threshold or remedy is told.
- **The Proposer** is told that what to investigate is its choice whatever called it, and has a trigger of its own
  when nothing else holds (`review_after_success`). The part of the table the host's check applies is visible to it
  as offsets from each thing a place may be given by. It may record questions it cannot express, each with the
  limitation that stops it (`unexpressed`).
- **The Actor** (harness version 5) is given the look at the start of each trial it is handed, and says of each
  change which runs motivated it and what it predicts (`evidence`, `predicts`), recorded before any run of the
  revision. An adaptation is told that it hands over a copy and that the part that runs now is kept.
- **The Curator** is given `history.md`, an index rebuilt from the host's records at each of its sessions: every
  authorized development run of every registered task, every question with what became of it (run, refused, not
  valid, not run), every revision, every candidate with the host's decision as one word. Publication runs and sealed
  tests are no part of it. An entry no record ran is named `untested` and says what would change the Curator's mind.
  An adaptation may be asked for the part of any registered task.

### What the host does that it did not

- **The frozen code first, the Actor for a counterexample only.** After the trials of a pass ran, a fixed rule reads
  three signs a role may know: the task not completed, a step ended otherwise than predicted, a principle answered
  `violated`. A sign in a trial, or in a run of the current code the Actor has not been given, opens the Actor.
  Otherwise no Actor session follows and what the trial establishes about the scope of the frozen code is recorded.
- **One frozen candidate, two task copies.** One Actor session adapts a copy of the part of one task; the parts that
  run now are kept byte for byte. For each copy the host records which functions changed, what the part supplies to
  the candidate, and which code produces the facts an effect is judged from (`adapter_record`).
- **What a check returns.** For each run: the part that ran, selection and execution, the program's own check of the
  effect, and apart from it the independent evaluator's observations (completion and each principle), with every
  skill the run executed. A case asked with the published version beside the candidate is a matched pair from one
  start.
- **What a hand-over cites** of what it was given is recorded on the host, with the runs of this cycle's pass told
  apart, so that an abstraction is attributed to a trial only where the decision record supports it.
- **The allocation of the independent round** (`ring_fence`): the two sessions of a pass spend from it and nothing
  else; every other session leaves it untouched. The cumulative ceiling is 33,000,000 tokens (31,000,000 formal,
  2,000,000 for registered diagnostics), one more amendment on the same ledger.
- **A response-limit observer** (`roles`): at each retry boundary after a response reached the client's output limit,
  the launcher logs what it could see of progress and warns of a stretch with nothing seen. It stops nothing: the
  replay of the earlier sessions did not support a stop rule.

### What was checked on the CPU, and what was not

The unit tests of this version are `tests/unit/test_cycle_harness_2.py` and `tests/unit/test_response_limit.py`. The
steps of the driver were walked by the host's CPU acceptance on scratch run roots built from the study's records, with
stand-ins for a model session and for an episode (docs/agents/agent-b.md B-0132 has the counts). Not verified by any
of it: how a real session of any role uses the new texts, a real adaptation to an entry that is new code, a run that
executes an added entry (so the change of its status and a publication with adapted parts), and anything on the GPU.

### What this version does not do

It adds no check by the host of one predicted effect: the confirmation of an effect is the program's own check
through the part of the task, and is told as such. It holds no adapter fixed by force: the record of changed functions
shows whether the adapter around a candidate was left as it was. It opens no session and no loop by itself.

### What the instruction that started the pilot changed, 2026-11-29 (framework 0.33.1, uncommitted)

The user reviewed the plan and the budget and gave the word to register and run the pilot (2026-11-29 19:35 CST,
PROJECT.md D83; in full in `docs/agents/agent-b.md`, B-0133). Before any session of the second version of the
harness, these things of it changed. A cycle without `cycle_harness: 2` runs as it did.

- **The two principles are the user's sentences of that instruction** (`quality_principles`, version 2): "The target
  object or mechanism should reach and maintain the state required by the goal. For placement, the robot should
  release the object and leave it stably supported at the intended destination." and "Throughout execution, the robot
  should maintain control of what it handles and protect surrounding objects. Purposeful contact and relocation are
  allowed. An uncontrolled drop, tip, or harmful collision counts as a quality failure even if the task eventually
  succeeds." The lines version 2 was first drafted with were told to no session and are kept beside them. A task's
  registered preference stays as registered (the user's answer of 20:28), and none is added.
- **The ring is released when the independent round is over** (`Core.round_over`): no session of the round is open,
  no run is due, the Actor has been handed every run that calls for it, and the fixed rule calls the Proposer for no
  further pass. What the round did not use is formal work's again, and the release is put on record
  (`ring_fence_released`: the allocation, what was used, what was not) before the Curator's first session.
- **The return of the final results is budgeted for.** The Curator's first session leaves a return when the
  registration says so (`left_for_later_tokens.curator`), and an adaptation leaves the return and every adaptation
  still to be made. A step that does not fit is not opened: the operator stops and reports the actual shortfall. A
  running session is not stopped early to keep that money.
- **A run of the current code the Actor has not seen** is read by the counterexample rule also when the Proposer
  proposes no trial (`Core.judge_block`), and the record says that no trial is behind it. A revision's record
  (`revision_recorded.followed_from`) tells the trials of the Proposer among the runs it names apart from the other
  development runs.
- **What the candidate is expected to do in each task is said before anything is run**: every adaptation the Curator
  asks for carries `expected_effect`, put on record (`candidate.expected_by_task`) and into the history, and not given
  to the Actor.
- **A candidate the Curator changes after the adaptations awaits validation**: it is registered as a package of its
  own and recorded (`candidate_awaiting_validation`: which candidate it revises, what it asked for, the estimate),
  nothing of it is run or adapted in the cycle, and the fixed rule stops there. A second pair of adaptations is the
  user's decision.
- **The development history tells what was proposed apart from what the runs established**: a question is marked as
  proposed by its session, and "What the runs established" is written by the host's fixed rule.
- **The development clock's thirtieth round** is in the campaign (24 hours, 40 episodes: the operator's safety
  limits, the user set no window).

CPU acceptance on scratch roots built from the study's records, with stand-ins for model sessions and simulator
episodes only: 125 checks, 0 failed, in five scenarios (the four of 0.33.0 and one in which the Proposer proposes
no trial and a development run of the current code calls the Actor). Whole suite 4960 passed, `ruff` clean
(2026-11-29 20:34 CST). The pilot was registered as round 30 (tag `p30`) at 20:35 CST with the digest of the host's
logic taken from this tree; formal publication and its regression runs are not part of it.

### One rule more: the answers a Curator asked for come back before its decision is final (framework 0.33.2, uncommitted)

The pilot's Curator handed over a final decision (claims of scope only, no candidate) and, in the same hand-over, asked
whether earlier runs met the two principles, saying what an answer would change. The answers were put on record by the
fixed rule, and no session of the Curator was given them. The user (2026-11-29 23:54 CST, PROJECT.md D84; in full in
`docs/agents/agent-b.md`, B-0135): "Please give the Curator one return session. ... Preserve the original pilot result
as recorded. Add a dated registration addendum for this follow-up, make the small harness change, and run the CPU
acceptance check before launch. Make the return depend on an outstanding request with undelivered answers, regardless
of whether those answers say `met`, `violated`, or `undetermined`."

- **The rule** (`Core.answers_undelivered`, read from the cycle's record; `Curation.curation_take`): while a session of
  the Curator can still be opened, a hand-over whose requests about quality were answered and delivered to no session
  of the Curator is not final. The answers are returned to it, with the checks of that hand-over that were answered at
  once, or by themselves when there is none (`answers_to_return`, `answers_returned`). What the answers say plays no
  part. The return counts as one of the registered returns.
- **A step of its own** (`Curation.answers_return`) reopens the loop once for a hand-over that was taken as final
  before the rule existed. The pilot's registration has a dated addendum for it; the registration and the record up to
  there stand as they are.
- **What the Curator is told**: where its answers are and how many, and that an answer is about a whole run, in the
  user's words ("A run-level violation alone does not identify which skill caused it."). `quality.md` is what it was:
  a run, a principle, the evaluator's word.
- **A correction.** The copy of a task's part that a session of the Curator is given was the whole directory the
  Actor handed over, so it held the Actor's file of requests about quality with the reasons it gave. In the pilot the
  Curator's first session could read two such reasons, which the rule that a requester's reasons stay on the host does
  not allow. The file is now left out, and the preparation of a Proposer's or a Curator's workspace stops when a
  reason another role gave is found in it. The acceptance of 0.33.0 and 0.33.1 did not check this.

CPU acceptance: 160 checks, 0 failed, in seven scenarios; the two new ones are a hand-over with requests whose answers
are all `met` (the return opens all the same) and a rehearsal of the step on a copy of the pilot's own cycle as it
stood, twice, once for each thing the Curator may then do. Whole suite 4962 passed, `ruff` clean (2026-11-30 00:09 CST).

## Two changes of the Actor's harness after the pilot, 2026-11-30 (frameworks 0.34.0 and 0.35.0, uncommitted)

By the user's instruction of 2026-11-30 08:54 CST (PROJECT.md D86; in full in `docs/agents/agent-b.md`, B-0138): "Please
make the Round 30 collision the next engineering priority", "Please fix and validate them separately so we can tell
which change accounts for each result." Both are engineering of the harness: no role wrote or was shown any of it, no
model session was opened, and the pilot's bundles, scores and records are as they were. The two versions are kept
apart: a host-side snapshot of the tree of 0.34.0 was taken before any file of 0.35.0 was put in
(`~/friday-runs/snapshots/framework-0.34.0-tracking`).

### 0.34.0: every joint path that is sent is followed by measurement

What the audit found. The pace of 0.19.1 (`paced`, 0.005 rad a control step) held only for a path the checking
planner issued or validated, and such a path was sent open loop: one point a step, whatever the arm did. The other
routes were upstream's: `move_to_pose` without a strategy plans a straight line between two joint configurations in
pieces of up to 0.05 rad and sends one piece a step; `move_to_joints` (and `go_home`, which calls it) asks for the goal
at every step. The arm turns a joint by about 0.008 rad a step whatever it is asked and runs a joint at that limit on
its own once it is asked more than 0.05 rad beyond where it is, so the joints arrive one after another and the hand
leaves the line. In the public records of round 30 the measured joints were at most 0.030 rad behind a paced path and
up to 1.49 rad behind what `move_to_pose` asked. A skill that tries again, or falls back from a refused plan to
`move_to_pose`, takes the unpaced route.

What is sent now (`friday_agent/tracking.py`; the adapter's loop of a trajectory is Friday's own from this version).
Whatever sends a joint path -- `execute_trajectory`, `move_to_pose`, `move_to_joints`, `go_home` -- the path is cut to
the pace when it is sent and followed by what the joints are measured to do:

| after a control step | what is done |
|---|---|
| the farthest joint is within 0.04 rad of the point that was asked | the next point is asked |
| it is farther | the same point is asked again; at the last point the arm is waited for until it is within the tolerance |
| the lag has not come down by 0.002 rad over 8 waiting steps, or the control steps of the call are used up | nothing further is sent; the result is a `timeout` with `reason` `tracking_stalled` or `tracking_budget` (`joint_convergence_timeout` for the budget of `move_to_joints`) and carries the measured joint positions and the piece of the path that was left |

A cancellation by a monitor and the end of the episode reach the program as before. `max_steps` of `move_to_pose`
bounds the waypoints of the plan as upstream has it; `max_steps` of `move_to_joints` is the most control steps of the
call. Recorded apart: `checked_path` (was the path checked against the scene) is what it was, and beside it the row of
an action has `tracking` and `tracking_waited_steps`, every path is a row `motion_tracking`, and the reset row says how
paths are sent. A path that was followed closely can still run into a thing. `tracking=False` builds the adapter with
upstream's loop and servo for a comparison on one state; the single `step`, the gripper tools and `move_synchronized`
are untouched.

### 0.35.0: a release that is checked, and sent as it was checked

What was missing. A path that ends with the thing on what it is put on is refused by `check_motion` and `plan_motion`,
so the last steps before a release, the opening and the retreat were sent unchecked. The planner's robot description
keeps the fingers fully open, so what they pass when they open was never looked at. And a check asked after the
descent no longer sees what is beside the hand: the planner leaves out the points within 5 cm of the arm as its own.

`check_release(descent, withdrawal, carried=..., support=...)` (`friday_agent/release.py`; public, a solver call,
nothing moves) answers, from the frame of the moment it is asked and the planner's own description of the arm
(`friday_agent/panda_model.py`, a copy with the digests of its two source files):

1. the descent with the thing: the arm, the hand and the fingers at their measured opening against every point the
   cameras show; the thing, fixed to the hand, against every point that is not its support. Points inside the regions
   the caller names as `support` are what the thing is meant to come to rest on: the thing may meet them, the hand may
   not. The first point at which the thing meets its support opens the release window;
2. the opening: at up to five configurations of that window, the fingers from their measured opening to fully open;
3. the retreat of the open, empty hand, from the first, the middle and the last of those configurations.

The links of the arm are the planner's spheres. The hand and the two fingers are the collision shapes the description
itself names, as convex hulls: cuRobo's spheres reach up to 7 mm beyond those shapes. The scene is kept at one point to a millimetre; a point nearer than 2 mm counts as touched. The verdict is
`validated` (with the clearance of each phase), `refused` (the phase, the kind, the part, how near, the point of the
scene) or `unknown`: no scene, or more than a fifth of the space the hand and the fingers take in the window was not
seen -- hidden from every camera, or so near the arm or the thing as they were seen that a surface there was taken for
theirs. `execute_release(result)` (public, one action) opens the hand and sends the retreat that was checked, at most
once and only where the check holds: the measured joints within 0.02 rad of a configuration of the window and the hand
not further closed; otherwise `stale_plan` and nothing is sent. Rows `release_check` and `release_execution`;
`checked_release` in the row of the action. It runs on the host's CPU (numpy and scipy): no service is asked.

What it does not do. The thing is taken to move with the hand until the hand opens (a thing that hangs tilted and
levels out on its support is not modelled). The arm is not checked against itself. Outside the window, space no camera
saw is taken as free. Nothing is said of the thing once it is let go, or of what the hand does to it on the retreat.

### How the two were validated, and where the results are

Each version was validated on its own: the whole suite on the tree of 0.34.0 (4987 passed, 2026-11-30 09:23:57 CST)
before any file of 0.35.0 existed, and on the tree of 0.35.0 (5014 passed, 2026-11-30 10:10:44 CST); ruff clean both
times. The new tests are `tests/unit/test_tracking.py` (an arm made up to answer as the benchmark's does: free, held
for a moment, held for good; the budget; a cancellation; the rows), `tests/unit/test_release.py` (made-up scenes and
cameras: room, no room for an opening finger, a hand in the way, a thing that meets what is not its support, a retreat
into something, a place no camera saw) and `tests/unit/test_release_api.py` (what the API asks, issues, sends, refuses
and writes, and both tools through a program's sandbox).

The engineering acceptance asked for by D86 was run on the host side, on simulator states the host had saved during
the pilot, with the simulator's own contacts as ground truth: the lift with the recorded joint targets under
upstream's loop and under the followed one (four runs, CPU, no renderer); sixteen candidate placements with the check
asked and the placement then sent whatever the answer was (cameras rendered on GPU 0, no service, run twice with
identical answers and contacts); and the three ordinary regressions of round 18 run again unchanged under 0.34.0, one
of them under 0.35.0 as well (GPU 0, PyRoki and the motion service, 2026-11-30 09:51 to 10:23 CST, both stopped
after). No model session was opened. The ground truth, the placements and every number of it are the host's and are
not in this repository: they are in `~/friday-runs/agent-b-checks/2026-11-30-motion/` and in the report to the user.

What was not checked. A real Actor session with either change. `move_to_pose` and `check_release` with `Pose`
targets through the real inverse-kinematics service (the acceptance sends joint targets). A scene with a thing that
does not move rigidly with the hand.

## An independent trial of another method: framework 0.36.0 and its registration, 2026-11-30 (uncommitted)

The user's decision of 2026-11-30 22:12 CST (PROJECT.md D88; in full in `docs/agents/agent-b.md` B-0141): an
independent ASPIRE coding agent attempts the top-drawer task from the beginning of an episode, prepares its own program
and chooses its whole sequence of actions. "Use the Round 30 executor and tool boundary you proposed, including the
upstream execution loops, `plan_motion` and `check_motion`. The later tracking and release-check changes remain outside
this trial. Please validate the host-side executor option against a recorded run, command by command, before the first
model session." Framework 0.36.0 is what that needs on the host side. The default of every episode is unchanged.

### What 0.36.0 adds

- **An episode sent as before 0.34.0.** A plan may name `motion_execution: upstream_loops`
  (`libero_episode.EpisodePlan`). Its adapter is built without tracking, so a trajectory, a joint target and the way
  home are sent by upstream's loops. Its program is given the tools of framework 0.33.1 with their documentation of
  that time (`api.UpstreamLoopsApi`, chosen by `api.api_class` from how the adapter sends): upstream's shared tools
  and `check_motion`; `check_release` and `execute_release` are not registered, and no text of a tool tells of a path
  followed by measurement. The public reset row is the row of 0.33.1; the host's summary names the option in the
  plan. A bundle is checked under the option it was frozen with (`development.check_plan`), and every command that
  plans an episode or tells its tools takes `--motion-execution`.
- **The export of a record tells what the record can hold** (`trajectory._readme`): the rows of a followed path and
  of a release are described only for a record whose reset says its paths were followed.
- **The workspaces of an independent trial** (`friday_agent.independent_trial`). A first session is given the task
  instruction, the public quality principles of the three roles (version 2) with the task's preference, the pinned
  release, `api.md` of the round's executor and one look at the start its code first runs from. A session that
  revises is also given the hand-over that ran last, the whole public record of every run of its own code as an
  export made from the public record only, and `feedback.md`: whether the task was completed at the end of each run
  and the evaluator's one word, `met` or `violated`, for each of the two principles. The texts do not say that the
  task was never run by anyone; they say that a session gets no feedback before its hand-over is frozen.
- **The terms.** The cumulative allowance is 35,000,000 tokens (33,000,000 planned for formal work, 2,000,000 for
  registered diagnostics), an amendment on the same ledger; the development clock's thirty-first round (24 hours and
  16 development episodes as the operator's safety limits: the user set no window).

### How the option was validated

- **Documentation and tools, on the CPU.** `api.md` generated under the option is byte for byte the `api.md` of the
  Actor session of round 30 that framework 0.33.1 wrote, and the tool list hash of an episode's manifest (names,
  signatures, documentation digests) equals the one in the recorded runs of round 30. Under the default it does not:
  two more tools and other texts.
- **A recorded run, command by command** (GPU 0, PyRoki and the motion service; no model call; a scratch run root).
  The plan of a recorded run of round 30 on the pilot's development trial was rebuilt from its summary and run again
  from the start of the episode, unchanged but for the option. Every control step carries the same command as the
  recorded one (the joint targets and the gripper to the last digit, the action and the call they belong to), the
  measured joints are the same at every step, the public rows are the same in kind, count and content, the keys of
  the reset row are the same, and the registered evaluation of the run again is the recorded one in every entry.
- **The suite.** 5030 passed on the tree of 0.36.0 (2026-11-30 22:46:05 CST), ruff clean. New tests:
  `tests/unit/test_upstream_loops.py` and `tests/unit/test_independent_trial.py`.

### The registration of round 31 (host side)

Registered before any session (`host_only/registration-31.json`, with the ledger's amendment, the round and its
readiness checkpoint): the method (ASPIRE v1.0 at its pinned commit; sessions of Opus 5.5 at `xhigh` with file tools
only), the budget (the trial may use 2,969,602 tokens; a first preparation up to 1,000,000 and a revision up to
900,000, each session capped at the smaller of its own limit and what is left; 900,000 kept for a later validation of
Friday), at most five revisions, the stopping rule (the first version that meets the registered primary outcome on
its development run; five revisions used; the allowance exhausted), what is frozen (the first version that passes, or
the last runnable one), the feedback after a run that does not pass, the scoring (the pilot's terms unchanged:
evaluation version 8 and its registered primary outcome), and the validation: the pilot's other development trial
and five variants of the development start on starts of the benchmark no run had begun from, built on the host by a
rule written before any of them was built, registered as validation cases and given to no session. The frozen
version runs once from each of the six; when it is not the first runnable submission, that first version runs from
the same six. The development result is reported apart from the validation.

What the host keeps to itself: the starts and their rule, the replay of the recorded failure and its diagnosis,
Friday's code and records, the contact data and every measurement of the evaluation. None of it is in this
repository or in a workspace of the trial.

### How the trial went (2026-11-30 22:52 to 2026-12-01 00:34 CST)

One session was opened. The first preparation (Opus 5.5 at `xhigh`, 69 minutes, 800,243 counted tokens) handed over
a program and its notes. The hand-over passed the static checks, was frozen before it had run and saved, and ran
once from the development start: a valid run of the frozen bundle with no model call, which the registered
evaluation scored as task complete with both principles met. By the registered rule development stopped there:
the frozen version is the first runnable submission, no revision was used, and 2,169,359 tokens of the trial's
allowance stayed unused. With the selection on record, the frozen version ran once from each of the six sealed
starts (six valid runs of the frozen bundle) and each run was scored; one set, because the frozen version is the
first one. The outcomes of the six validation runs, the host's contact analysis of all seven runs (each replayed
from its reset on the CPU with the simulator's contacts read at every tick) and the comparison of the grasp with
the recorded run of the pilot are in the host-side report and in the report to the user, not in this repository.
PyRoki and the motion service ran from 22:32 to 00:37 CST and were stopped after.

## The third version of the cycle's harness, 2026-12-01 (framework 0.37.0, uncommitted)

The user's instruction of 2026-12-01 (PROJECT.md D89; in full in `docs/agents/agent-b.md`, B-0144): "Give the Proposer
and Curator clearer mandates ... Close the loop on counterexamples and verify reuse ... Exercise the revised handovers,
evidence returns, and counterexample paths on CPU with historical records. Before the first new model session, send me
the plan, stopping rules, and cost forecast." This section says what the framework gained and what was checked on the
CPU. **No model session of this version has been opened.** Everything it adds is behind one registration,
`cycle_harness: 3`, with `actor_harness: 6`. A cycle that does not name it runs as before; an episode still runs a
frozen snapshot and calls no model; no version of the evaluation changed.

### Why

In the pilot of round 30 an unused skill gave the Proposer a clearer reason to investigate than a successful episode
whose handling had barely been tested, and the Curator completed its review twice by narrowing an entry without opening
the program of a second task. The roles worked from digests, which tell how a run ended and not what happened in it.
The pinned ASPIRE release's own debugging loop was read for mechanisms (`.claude/skills/iterative-debugging/`): its
worker reports generalizable patterns with their trigger, working code and evidence; its coordinator repairs an entry
that misled a task before it adds one; its verifier tries a proposal as written without the original solution and
grades the attempt and each entry apart, and a fix reproduced on its source task shows that the knowledge transmits,
not that it transfers.

### What each role is asked (`friday_agent.cycle_three`)

- **Proposer.** When the runs of the code that runs now completed the task and no skill in them ended otherwise than
  predicted, the session is called to review that success, whatever else the records hold: a registered skill that
  was never selected, or an assumption in the notes, is told to it as a fact among the others and is no longer the
  reason it is called (`proposer_triggers(review_first=True)`; the second version called the session on those first,
  so a review of a success was reached only when nothing else held). Of the runs on record it is asked which claim
  about how far the success of the frozen code reaches, or about the quality of its runs, is least well tested and
  worth investigating. It is asked to consider the phases of the task,
  the roles of the things in the scene, the spatial relations between them, and events a completed episode could
  conceal, and it is told that several starts may be one situation. Its proposal lists the claims it weighed
  (`claims`), the one it investigates (`chosen`) and by what means (`means`): a record it has, a question to the
  evaluator, a trial, a control, or stopping. The registered evaluator decides how a run is scored.
- **Actor** (harness version 6). Its workflow is what it was. At its hand-over it says which observation changed a
  decision, which run and control steps show it, and what remains uncertain (`decisions` of its expectations).
- **Curator.** When two tasks have runs on record it selects two and compares their own code and stretches of their
  runs (`comparison`). What it extracts, and at what size (a check, an action, an operation of several stages), is its
  decision. An entry it adds says what kind of thing it is and what state it returns to its caller on success, failure
  and uncertainty. A behaviour it keeps local needs a difference in the records. A verdict on a check names where what
  the check found comes from: the shared implementation, what a task binds it to, a limit of where it applies, or a
  later action.
  Added on 2026-12-01 at the user's word before the first session of a cycle (the instruction of 10:50 CST, PROJECT.md
  D90: 'Please allow it to record "divergence observed, cause undetermined" or "insufficient evidence to share."'):
  the comparison says what it found (`finding`: `shared`, `kept_local`, `cause_undetermined` with the explanations
  the records leave open, `insufficient_evidence` with what evidence is lacking); a behaviour kept local says on what
  ground (`ground`: a `difference`, as before, or one of the same two, neither of which asks for a difference or a
  cause the records do not show); a verdict's cause may be `undetermined`. The text also says that a shared
  precondition, a shared prediction of an effect or a shared checking function is a result in its own right beside a
  complete skill, asks whether something observable at the time would let one shared implementation choose
  appropriately in two tasks that behave differently, and leaves to the Curator how far the evidence supports reuse.

No text of the module names a task, a thing or a skill (a test holds the list of words).

### What a role can look at, and what the host records of it

- **The whole public record of each run a role is handed**, as files a session can read
  (`trajectory.export_trajectory`: one row for each control step, every tool call with what it was given and what it
  returned, camera frames before and after every motion and every 40 control steps inside a long one), with a table of
  which skill the planner ran over which control steps and how each step ended. A record is exported once, by the
  digest of its rows, whatever the runs that hold it are named. Which stretch to open is the role's choice.
- **What a session opened** is read from its own stream after it ended and put on record beside what it could open and
  what its hand-over cites (`access_recorded`): files read, searches, runs opened, runs and files cited and not opened.
- **Runs that challenge a shared skill** are laid out for the Curator by a fixed rule (`challenges.md`): each run in
  which a shared skill was executed and a step ended otherwise than predicted, the task was not completed, or the
  evaluator answered `violated`; whether the skill ran; what the program's own check said; the first step that ended
  otherwise and its control steps; what ran after it. The file says where to look and concludes nothing.

- **How the motions of each run were sent** (`sending.md`), from the first row of each public record: the host has sent
  a program's joint paths in two ways (a waypoint for each control step until framework 0.33.x; followed by the measured
  joints since 0.34.0), and runs of the same code made either way are on record. A part that is entered again under a
  name of its own for the present way (`learning_task.part_entered_from`, `part_note`) is said to be the same code:
  the list of runs tells a run of the session it was entered from as "run by the same code as runs now".

### A candidate revised after its checks

The candidate as the Curator handed it over is tested first. When the Curator changes it at the return, the revision is
registered and frozen as a candidate of its own, and `Curation.recheck_plan` plans one run of it from each case of the
checks that came back, the ones that showed a sign of a counterexample and the ones that did not, with the hand-overs
that ran before (the copies of the parts as they were adapted). When such a hand-over does not pass the static checks
with the revision, nothing of that task is run and the record says that the two have to change together. The results
are recorded side by side (`candidate_rechecked`) and are not returned to a role in the cycle.

### Two rules of the budget

- **A ring kept for the Actor's revision alone** (`ring_fence.sessions: ["actor"]`). The ring of framework 0.33.0 was
  charged with the Proposer's session and the Actor's revision alike, so a proposal, or the correction of a refused
  one, could use up what a revision after a counterexample needs. A registration may now keep the ring for the Actor;
  the Proposer's session is then opened by the ordinary rule, which leaves the ring untouched.
- **The estimate of a correction** (`estimates_tokens.correction`). A session that corrects a refused hand-over of its
  role is opened on that estimate when the registration names one. Without it a refusal of form could leave a
  revision without the session that mends it, because a whole session no longer fits.

### What it does not do

It adds no answer of the evaluator about a single predicted effect: what the Curator is returned of a run is still the
program's own check and the evaluator's words about the whole episode. It gives no frame at a step a role names: the
frames are the exported ones. It holds no adapter fixed by force. It opens no session and no loop by itself.

### Checked on the CPU

`tests/unit/test_cycle_harness_3.py`; the driver's steps walked by the host's CPU acceptance on scratch run roots built
from the study's own records, with stand-ins for a model session and for an episode, in eight scenarios: the six of
the second version's acceptance that still have their starting point, each run again under `cycle_harness: 3` with
hand-overs that carry what this version asks, and two new ones (what each role is given and what is refused of each
hand-over; a ring kept for the Actor, with the correction of a refused revision). The seventh scenario of the earlier
acceptance rehearsed one step on a copy of the pilot's cycle as it stood on 2026-11-29; the pilot has since been
closed past that point, so it has no starting point any more and was not run. The record of what a session opened was
checked against the streams of the pilot's four sessions, where it gives what the retrospective review had counted by
hand. `docs/agents/agent-b.md` has the counts. Not verified by any of it: how a real session of any role uses the new
texts and the exported records, and anything on the GPU.

### Framework 0.37.1: one correction of the host's check of a Curator's hand-over (2026-12-01, uncommitted)

Made while the cycle of round 32 was open, on the user's decision of 2026-12-01 22:02 CST (PROJECT.md D90,
`docs/agents/agent-b.md` B-0151). The defect: the check of a comparison (`cycle_three.comparison_refusals`) was handed,
as "the runs of the task you were given", only the runs below `tasks/` of the session's workspace. A run that came back
to the Curator with the results of its checks is given below `verification/`, so a comparison that named a stretch of
such a run was refused as "not a run you were given". That was untrue: the run was in the workspace, and the host's own
record of what the session could open counted it. The return hand-over of round 32 was refused this way.

The correction: `cycle_three.runs_given` collects, for each task, the runs below `tasks/` and the runs of that task that
came back with the results of the session's checks, and `Curation.curation_take` hands those to the check. Nothing else
changed: no text a role reads, no tool, no scoring, nothing an episode runs. The CPU acceptance had not covered a return
hand-over that cites a returned run in a comparison; its scenario of the return now does. The cycle's registration is not
rewritten: an addendum beside it names the host's digest with this correction, as the driver's guard provides
(`Cycle.host_check`). Episodes and frozen checks of the round keep running from the tree frozen as 0.37.0; only the
driver's CPU steps after the correction run from 0.37.1.

## A continuation from a hand-over of the Curator, 2026-12-02 (framework 0.38.0, uncommitted)

The user's instruction of 2026-12-02 13:42 CST (PROJECT.md D93, `docs/agents/agent-b.md` B-0156): "Please proceed with
the shortest viable continuation from 0068. The main question is whether the Curator, given a genuine opportunity to
verify an idea, will propose an executable candidate that two source tasks can use. If it does, run the test. If the
path stops, use the records to locate the first concrete barrier. Register the continuation separately and keep Round
32 closed with its original outcome." And: "Make only the changes needed to continue from 0068, preserve its output,
and verify an accepted candidate."

### Why a change was needed

In round 32 the Curator's return session (0068) could ask for no further run, and its hand-over said what it would
test. Four things stood between that hand-over and a test (B-0155 and B-0156). A cycle opened from a registration
starts with no hand-over of the Curator, so its next session would have been given a copy of the published library and
nothing of what it had concluded. The allowance did not hold the path. One prompt opens a session, so nothing could be
asked before the form was in the workspace. And the ledger opened a development round only with an Actor session or a
reset of the simulator, where a round that is the Curator's loop alone begins with the Curator's session.

### What 0.38.0 adds

- **A cycle can continue from a hand-over.** `start.continues` of a registration names the session of an earlier cycle
  and the digests of its file and of its package. `Cycle.open_cycle` opens nothing when the hand-over on disk is not
  that one, and enters the continuation on the cycle's record as the user's. The earlier cycle is read and never
  written. `start.revised_since_curation` carries what held when that hand-over was made: the tasks whose part was
  revised since the library was last published.
- **The trigger `continuation`.** While no hand-over of the new cycle has been taken, the fixed rule calls the Curator
  on it, first of its triggers (`Core.cycle_state`, `learning_cycle.CURATOR_TRIGGERS`). The session is opened by the
  ordinary rule of the budget.
- **What the session is given** (`learning_cycle.prepare_curator(continues_from=...)`): the file of that hand-over as
  `previous/curation.json`, byte for byte (it is not rendered or rewritten); its package as `/work/out/package`, to
  change or to leave; the records of every task as every session of the Curator is given them (the runs that came back
  with the checks of the earlier cycle are records of their tasks now); the names of checks it may not use again; and
  the task text, which says what the session continues from and is otherwise the form of every session.
- **The question before the form.** `question.md` holds what has changed (two adaptations of source tasks, matched
  runs, the results returned), the user's question word for word, and the list of what `/work` holds. The session's
  prompt (`CONTINUATION_PROMPT`) asks it to write its answer to `out/answer.md`, in its own words, before it opens
  `task.md`. Nothing enforces the order: the form is a file of the workspace from the start, because one prompt opens a
  session and no second message is sent. The session's own stream shows in which order it opened and wrote files, and
  the operator reads the order from there. The text beside the question names no kind of candidate, no decision of the
  form, no task and no skill (a test holds it to that). What a session can still see of the form before it answers
  is on record with the session: its own earlier hand-over is a filled form, and the history, the list of the tasks'
  own skills and the library's documentation use the form's words for earlier decisions.
- **Matched runs made anew.** `matched_runs: "made_anew"` of a registration makes `Curation.checks_plan` run both sides
  of every pair again, where a valid run of the published side from the same case on record answered before.
- **A round the Curator's session opens.** The terms of a round may say
  `starts_at: earlier_of_first_session_or_development_reset_after_readiness_checkpoint`
  (`ledger.ANY_SESSION_OPENS_THE_ROUND`): the first session of any role then opens its window. Every earlier round
  keeps its terms and is opened by an Actor session or a reset and by nothing else.
- **The allowance and the clock.** 36,750,000 tokens, 34,750,000 of them for formal work, the diagnostic reserve as it
  was, as an amendment on the same ledger; the development clock's thirty-third round.

### What it does not do

It sends no second message to a session and holds no file back from a workspace. It changes no text of the Proposer or
the Actor, no tool, no scoring and nothing an episode runs; the Curator's task text is what it was for every trigger
that existed before. It does not reopen round 32: that round's registration, state, record, sessions and packages are
read and not written, and its outcome stands as recorded.

### Checked on the CPU

The whole suite and ruff on the working tree, with five tests of the rule, the texts and the workspace
(`tests/unit/test_continuation.py`) and the tests of the ledger and the campaign moved to the new ceiling and the new
round. On the host, a walk of the actual entry points (`friday_agent.cycle_host.Cycle`) on a scratch root that holds
round 32's cycle as it stands, with the registration as it is written for the real root and a scratch copy of the
ledger: a hand-over on disk that differs from the registered one opens nothing; the cycle opens from the part round 32
left and continues from the hand-over of session 0068 by its digests; the Curator is called on `continuation` and is
given exactly the runs session 0068 was given, its hand-over byte for byte and its package; a refused hand-over is kept
as written and corrected by a session that is given it; an explicitly untested candidate is taken, the same frozen
candidate is connected to copies of two parts with the originals preserved, the eight matched runs of the plan are all
made anew, and the results return to the Curator; round 32's state and record are byte for byte what they were at the
end. A model session and an episode of the simulator are stood in for. The numbers are in `docs/agents/agent-b.md`,
B-0156.

What ran on which files: the whole walk ran on the tree before the ledger's rule for opening a round was added (43
checks; the one that failed was a check of the walk's own script, which had read a four-letter word out of the
compressed bytes of an image, and was corrected). The walk on the final tree, with the ledger's gate added to it, passed
its first 24 checks, through the preparation of the first session's workspace, the refusal of an unreadable hand-over and
the rule after it, and was then stopped by the system, not by a failure: another account's process had used up the
machine's memory, and the session's own background tasks are stopped when that happens. It was not started again. The
steps it did not reach (the take of a candidate, the two adaptations, the eight runs, the return) are those the first
walk passed, on files the ledger's change did not touch.

## A function of the package as a candidate, and what a return carries, 2026-12-03 (framework 0.39.0, uncommitted)

The user's instruction of 2026-12-03 00:54 CST (PROJECT.md D94, `docs/agents/agent-b.md` B-0160): "Make the smallest
host change needed to test this candidate. Allow a Curator entry and its evaluation request to name a function in the
frozen package. Bind the verification record to the exact package, source file, function, and implementation that ran.
Each task's own skill should be able to call `rim_pinch` without registering it as a separate planner action."

### Why a change was needed

The session that continued (0069) answered the user's question, added a module to the package with a function for a
skill of a task's own to call, named that function in an entry and in two checks of its form, and reached its token
limit while it was writing the form: the write is the last call of its stream, was never run, and left no file. A
read-only trial of the host's checks on that form and package found two things they would refuse. An entry and a check
had to name a shared skill of the package, and this function is none. And the identity of a shared skill counted every
statement at the top level of every file of the package, so the constants of the added module made every record of the
two existing skills a record "of another implementation".

### What 0.39.0 adds

- **An entry and a check may name a function of the package that is no shared skill.** The function has to be defined
  in the package; a name that is neither a shared skill nor a function is refused as before. A check about a function
  is put to the evaluator, because a check on existing evidence is read from the planner's rows, which tell nothing of
  a function. No planner action is registered for it: the package and the part of a task are one source, so a task's
  own skill calls it.
- **The identity of an implementation** (`library.implementation_sha256`) counts every statement at the top level of
  the files that hold a function the skill reaches, as before. Of a file that holds none, a statement counts only when
  it binds a name the skill's code names (`depends_on`) or is anything else than an assignment of a literal to names
  (`uncertain`: what it does to the rest of the package is not read, so it is not assumed to do nothing).
  `library.dependencies` lists both kinds for a reader. For a package in which every file holds a function reached,
  the identity is the number it was. A function has an identity by the same rule (`library.function_sha256`).
- **What a run shows of a function** (`Core.function_use`, `skill_package.function_record`): the package that ran by
  its label and the digest of its files, the file that defines the function with its digest and the digest the source
  that ran names for it, the identity of the function's code, and, from the public record, the tool calls made with
  the function on the call stack and the control steps they sent, by the executed skill they were made under. Each run
  of a check about a function comes back with it, and an entry that names a function is `supported` once a run of the
  same code shows it so.
- **A file of a hand-over can be restored from the record of its session** (`Cycle.hand_over_recover`) when an addendum
  to the registration names the session, the file and the digest: the last call of the stream that writes the file,
  which the stream holds no result for, with content of that digest. Nothing else of the hand-over is touched, and the
  recovery is entered on the cycle's record as the user's decision.
- **What a session that is returned results may be given beside them**, as an addendum says (`return_to_the_curator`):
  a question of the user, answered in `out/answer.md` before the task is opened; facts of the process; what the host
  established independently about the runs (`verification/observations.md`, taken by `Cycle.observations_take`: a
  text of the operator's diagnostic, of which the framework knows nothing); and the answers about quality of the cycle
  that is continued, restored with the time each was put on record (`Cycle.answers_restore`), which `quality.md` marks.
- **A candidate changed after its checks can be left to the user** (`revision_after_checks: "the_users_approval"`): it
  is recorded as awaiting validation, the session is told so, and no run of it is planned.
- **An addendum beside a registration may add terms** the registration does not hold (`cycle_core.ADDENDUM_TERMS`); it
  replaces none.
- **A session can be stopped with a registered safety still left** of what formal work holds (`stop_safety_tokens`): a
  session is stopped when a message of its stream crosses the line, and one message can be tens of thousands of tokens.
  Nothing changes while more than that is left beside the session's allowance.
- The publication rule plans nothing for a candidate that lists a function: it says what supports a shared skill, and
  not what supports a function no planner selects.

### What it does not do

It changes no text of the Proposer or the Actor, no tool, no scoring and nothing an episode runs. It does not judge what
a function did: the record says whether it was on a call stack and what was sent while it was. The host's own finding
about a run is the operator's, made by a rule put on record before the runs exist, and reaches a session as a text.
The Curator's form says, for every session from here on, that an entry and a check may name a function of the package.

### Checked on the CPU

The whole suite and ruff on the working tree, with twenty tests of the rules, the texts, the workspace and the driver's
new steps (`tests/unit/test_function_entries.py`). On the host: the identity rule against every identity the cycle's
record holds, the released library and the candidate; and a walk of the actual entry points on a scratch root that
holds rounds 32 and 33 as they stand, with the real registration and an addendum as it was then written for the real
root: a changed host takes no step without the addendum; a hand-over that names a function the package does not define
is refused; the form is restored byte for byte and taken as it was written; both adaptations, the eight matched runs
made anew with four arms frozen before any run, and the return to the Curator with the question first, the host's
observations, the marked answers and the record of the function run by run; a candidate the return changes is recorded
as awaiting validation and nothing of it is planned. A model session and an episode of the simulator are stood in for.
The numbers are in `docs/agents/agent-b.md`, B-0160.

## The roles maintain the code they consolidate, 2026-12-03 (framework 0.40.0, uncommitted)

The user's instruction of 2026-12-03 04:20 CST (PROJECT.md D95, item 2): "Make the smallest change needed in the existing
Actor adaptation and Curator return. When an Actor connects a shared component in a task copy, have it identify which
local responsibility the component takes over. Before freezing the copy, the Actor should remove local code it can
establish is redundant, retain fallbacks that serve a distinct condition, and explain that condition. If it cannot
establish whether a function is still needed, it can keep it and record the uncertainty." And: "The Curator should use
the adaptation record and matched runs to explain what the shared implementation took over, what remains local, and which
paths actually ran." And, of the comparison that follows (item 3): "If a clarification is missing, give both arms the
same general sentence explaining that a library may also expose functions callable from task code. Let the Actor choose
what to use."

It is version 7 of the Actor's harness (`--actor-harness 7`). Every text of every earlier version is what it was, to the
byte; a cycle whose registration names an earlier version is told and asked what it was.

**What an adaptation is asked (`friday_agent.transfer_round.second_text`, `seventh`).** A session that adapts a copy of a
part to a candidate writes `adaptation.json` beside its code, two lists:

- `takes_over`: for a component of the package that its copy connects and the part did not (a function its code calls, an
  entry its declaration registers) and that does work of the part's own code: the component, the work, and the functions
  of the part that did it. A component the candidate's hand-over adds or changes is always told.
- `local_code`: for each of those functions, and for every function of the part the copy no longer defines: `removed`,
  `kept_as_fallback` with the `condition` it serves that the component does not, or `kept_uncertain`, each with `why`.

The text gives the three rules in general words (remove what the code and the records establish is no longer needed; keep
what serves a condition the component does not cover and say which; keep what cannot be established and say what could
not be) and names no function, no task and no example.

**What the host checks (`friday_agent.adapter_record.consolidation_refusals`).** The file against the files, statically:
a function told as removed is a function of the part that the copy neither defines nor names (nor does its declaration or
the package); a function told as kept is defined in the copy; a fallback names its condition and is still named by code of
the copy, by its declaration or by the package; a component named is one of the package and one the copy connects; a
component the candidate adds or changes and the copy newly connects is told; every function the copy dropped is told. A
refusal is a text about the session's files and goes to the one correcting session, as every refusal of a static check.
**The host does not look for code that could be removed**: whether a function is redundant is the session's to establish,
and the host holds no analysis of a program beyond the names a file defines and uses.

**What the Curator's return is given and asked.** `verification/adapters.md` (`friday_agent.adapter_record.text`) holds,
beside the host's own record of each copy, what the copy's session said, and for each run of the copy that came back which
of the functions it named the public record shows on the call stack of a tool call, with the tool calls and control steps
(`friday_agent.adapter_record.ran`). A function that calls no tool leaves no such row, and the text says so. The task text
of the return says this in one paragraph (`CONSOLIDATION_TOLD`), and the form carries `consolidation`
(`CONSOLIDATION_FORM`): for each task whose copy says what it took over, what the candidate took over, what remains code
of the part and why, which paths the runs show to have run, and the runs. The host checks that the reading is there for
each such task and names runs of that copy (`friday_agent.learning_cycle.consolidation_refusals`); what it says is the
Curator's.

**One sentence for every preparation (`FUNCTIONS_SENTENCE`).** The bullet on the library in the text of a preparation
says, after its sentence on the catalog, that a file of the library may also define functions that are no entry of the
catalog, that code of the part may call such a function by its name as it may call a function of the common file, that
the library's documentation says what one takes and returns where it holds one, and that whether the part calls one is
the session's to decide. It names no function and recommends none.

**One relaxation of the comparison of preparations (`Cycle.evaluation_batch`).** Outside a study, the runs of a comparison
were not scripted with fewer than two frozen arms. A preparation that ended with no runnable submission keeps its assigned
starts in the tally with no success and runs none of them, and the other preparations run (PROJECT.md D77, asked for again
in D95, item 4): the runs are now scripted when at least one arm is frozen and every other one named has its terminal
outcome on record.

**Checked.** Unit tests: `tests/unit/test_consolidation.py` (12 tests, on made-up parts and packages). Whole suite on the final files: 5088 passed
(2026-12-03 05:29 CST; a first run showed two tests that expected version 7 of the Actor's harness to be unknown, which
now expect that of version 8); ruff clean. CPU acceptance on a scratch copy of round 33, put back to the moment before its two
adaptations, through the real host entry points, with the two copies of round 33 as its Actor sessions handed them over
(the frozen programs themselves are read and not written): a record that tells functions as removed which the copy still
defines is refused with the reason, the same copy with the definitions taken out is taken, a copy that keeps a fallback
and names its condition is taken, the eight matched runs are stood in for by the eight real records so that what ran is
read from real call stacks, the return is asked for its reading and a form without it is refused. 28 checks, 0 failed
(2026-12-03 05:35 CST on the final files; first at 05:14). Before the first such pass: one pass stopped at the scratch ledger (it held the round's later sessions, so no
adaptation was affordable; the scratch ledger is now cut to the moment before the adaptations), one pass found a fault of
the change (a variable of the driver's step shadowed by the new loop; corrected), and one pass failed in two of the
operator's own check expressions.

CPU acceptance shows that the workflow carries both cases. No model session made such a decision yet: the first Actor
session that adapts a copy under this version is the first evidence of it.

**Dated note, 2026-12-03 (the suite, the frozen copy, the commit, and one gap).** Whole suite on these sources and tests:
5088 passed (05:29 CST; a first run showed 2 failures, two tests that expected version 7 of the Actor's harness to be
unknown), ruff clean. The acceptance above was run again on the final files (05:35 CST): 28 checks, 0 failed. The sources,
tests and configuration were copied to the host-side snapshot `framework-0.40.0-consolidation` and to a read-only run tree
(05:35:47 CST); the working tree was checked against the snapshot's digests before the commit. Committed locally as a
milestone of its own at the user's word (2026-12-03 11:23 CST, PROJECT.md D96, item 6: "Before registration, complete the
CPU acceptance check for a preparation that ends without a runnable submission. ... Then commit 0.40.0 locally, freeze the
tested version and proceed under the registered protocol.").

That check was run on the frozen copy of this version before the commit (11:32 CST; a scratch root, the host's own entry
points, no model session and no episode): a comparison of four preparations outside a study, two of each of two arms, in
which the hand-over of one is refused by the static check, corrected once and refused again. 41 checks, 1 failed. What
holds in this version: the terminal outcome is recorded only after the permitted correction was used and refused, once,
and the preparation is then not frozen and not prepared again; the runs of the three other preparations are scripted,
each start once by each frozen bundle; the starts of the fourth are on record as assigned and not executed; in the tally
they are in the denominator of the primary outcome with no success, no episode is counted as executed, and final placement
and handling quality are told as not measured (`None`), not as failed; by arm the denominator holds every assigned start.
**What does not hold in this version (the one failure):** while that fourth preparation was refused twice and its terminal
outcome was not yet on record, `Cycle.evaluation_batch` scripted the runs of the three others. The relaxation above counts
the arms that are frozen or ended and asks for two; with two preparations that is all of them, with four it is not. A
comparison of more than two preparations outside a study is therefore not run with this version: the next one (0.40.1)
closes the gap, and the paragraph above on the relaxation says what the rule is meant to be, not what 0.40.0 does for
more than two. (A first pass of the check stopped earlier for a reason of the check's own: the neutral skeleton of a
workspace is refused by the static check as it is, so the stand-in for a hand-over is a real one of another task.)

## What a comparison of four preparations needs, 2026-12-03 (framework 0.40.1)

The user's decision of 2026-12-03 11:23 CST (PROJECT.md D96), item 3: "Run two independent Actor preparations per arm,
four in total. Register all four in advance, keep their workspaces independent and freeze their submissions before
revealing evaluation results." Item 4: "Raise the cumulative ceiling to 41.35M tokens. Allocate the increase to formal work
and preserve the diagnostic reserve." Item 6: "Before registration, complete the CPU acceptance check for a preparation that
ends without a runnable submission. Confirm that the other runnable preparations proceed, that the affected preparation's
starts stay in the primary denominator with zero successes, and that its physical outcomes are recorded as unmeasured
because no episodes ran. Then commit 0.40.0 locally, freeze the tested version and proceed under the registered protocol."

Two changes, and nothing else: no text of any role, no tool, no scoring and nothing an episode runs changed.

**No run of a comparison is scripted while a preparation is neither frozen nor ended (`Cycle.evaluation_batch`).** Outside a
study, every preparation the sealed registration names has to be frozen or to have its terminal outcome on record, and the
order has to name each of them once; at least one has to be frozen. In a study this was the rule already. 0.40.0 counted
the preparations that were frozen or ended and asked for two (the dated note above). With two preparations nothing
changes: both frozen, or one frozen and one ended.

**The campaign.** The cumulative authorization is 41,350,000 tokens, an amendment of its own on the same ledger (from
36,750,000; every earlier charge retained): 39,350,000 for formal work, and the reserve for registered diagnostics is the
2,000,000 it was. The development clock's thirty-fourth round is the comparison: the user set no window, so its 72 hours
and 4 development episodes are the operator's safety limits (the one look that all four preparations are given, and its
repeats when it is not valid; the runs of the frozen first submissions are checks of frozen bundles, which have the stage
of their own). An Actor session or a reset opens it, as every round before the continuation.

**Checked.** Unit tests: `tests/unit/test_cycle_host.py`, nine more (four preparations with one that is not prepared, not
checked, refused once, or refused twice and not ended: nothing is scripted and nothing is written; three of four run and
the fourth keeps its starts, with the tally by preparation and by arm; four frozen alternate the arm that runs first; none
runnable; an order that leaves one out; two arms as before), and the tests of the campaign, the ledger and the rehearsal
with the new amendment and round. Whole suite: 5097 passed (2026-12-03 11:48 CST), ruff clean. The CPU acceptance the user
asked for, on these files through the host's entry points (a scratch root with a copy of the real ledger, on which the
amendment, the round and its readiness are entered as they will be on the real one; no model session, no episode; the
stand-in for a hand-over is a real one of another task, and the stand-ins for the runs are real records of a task that
places the same thing the same way, so that the tally reads real evaluations): 43 checks, 0 failed (11:54 CST). It shows:
four preparations are registered in advance and each gets a workspace of its own; the two workspaces of an arm are the
same file for file, and those of the two arms differ in the package and in the two texts that list its files; one
hand-over is refused, corrected once and refused again, and a second correction is refused; the three others are frozen;
**no run is scripted while the fourth is neither frozen nor ended**; its terminal outcome is recorded once, by the rule;
then **the three others proceed** (eighteen runs, each start once by each frozen bundle, the first one rotating);
**the starts of the fourth stay in the denominator of the primary outcome with no success** (six assigned, none executed,
none met, six in the denominator; by arm twelve in the denominator with six executed); and **its physical outcomes are
recorded as unmeasured** (final placement and handling quality are `None`, not counted as failed; "unmeasured: no episode
was executed"), before the runs and after them alike. Nothing of the real run root or of the real ledger was written.

## A sequence of tasks that starts with an empty learned library, 2026-12-03 (framework 0.41.0, uncommitted)

The user's instruction of 2026-12-03, about 18:50 CST (PROJECT.md D97; in full in `docs/agents/agent-b.md`, B-0169):
"Please update the Friday harness and run a three-task pilot starting with an empty learned skill library. The priority
is to complete the learning loop and see what Friday actually learns. We want to follow an experience from an Actor's
first working program, through a Proposer's challenge and any resulting repair, to a Curator's decision about what to
share. On the next task, we want to see whether a fresh Actor independently finds and uses what the previous task
contributed." This section says what the framework gained for it and what was checked on the CPU.

Everything it adds is behind one registration, `cycle_harness: 4` with `actor_harness: 8`, and one new module of steps
between tasks (`friday_agent.sequence`). A cycle that does not name it runs as before; an episode still runs a frozen
snapshot and calls no model; no version of the evaluation changed.

### What the harness could not do, and what was added

| The instruction asks | Before | Added in 0.41.0 |
|---|---|---|
| The LIBERO-90 pool with the pinned release's native starts | plans for one scene family of another suite | a look-only plan for every task of a registered pool (`libero_episode.POOLS`, `pool_tasks`): things placed for a seed, development seeds 51 to 65, the seeds 1 to 50 started from by no plan |
| A scene the host sets up on a start that is placed for a seed | a file of saved starts needed a plan that restores saved states | a registered case with such a file is restored after the seeded reset of its own seed (`skill_round.case_start`), so what the seed places beside the saved state stands as at the native start |
| A family, a seeded draw, Friday's choice of the next task | the tasks of a study were listed by the operator | `sequence.pool`, `families`, `eligible`, `draw`; a session of the role that maintains the library chooses the next task, and its reason stays on the host (`Sequence.choice_prepare`, `choice_take`) |
| One initial program and up to three revisions from one start, frozen as soon as one qualifies | a revision was opened on signs a role had to ask about | the host reads the registered primary outcome of each run of the current version from its one start (`Core.judge_first`, `cycle_four.first_judgement`) |
| Evaluator feedback for a revision | answers about quality on request | the evaluator's word about both principles for every development run, by rule (`quality_feedback.by_rule_text`); no measurement, threshold or remedy, as before |
| The evidence behind a diagnosis before the third revision | every revision says what it changed, on which runs, and what it predicts | `diagnosis.json` before the last revision of a first program: the stretch of a run that shows it, the intended change, what is expected (`cycle_four.diagnosis_refusals`) |
| Up to two questions, each with a prediction; an upstream failure leaves the question open | passes, with the second on a narrower trigger | each pass is the Proposer's own question; a proposal says what it predicts of each trial and which skills the question is about; the host records for every run whether the prediction held and whether the question is still open (`cycle_four.trial_reading`); a retest of an open question uses no question |
| Up to two revisions after the first freeze, with the retest | sessions were counted for a whole cycle | revisions are counted by phase; a retest that still shows a sign goes back to the Actor while a revision is left (`Core.judge_tests`) |
| Zero to three ranked candidates, the first verified completely, one repair, then the second | one candidate; a candidate changed after its checks awaited the user | `candidates` in the Curator's hand-over; the repair of the shared code is rechecked from every case, the repair of one task's adapter reruns that task (`Curation.retest_plan`); the next candidate is a session of its own |
| A function-only candidate on an empty library, released without an operator | the publication rule planned nothing for a function, and a package that shared no skill was refused | `Curation.pilot_settle`: the matched runs of the candidate's checks are what `library.decide` reads; a function is shown by the tool calls made with it on the call stack; a package may share no skill |
| The scope of what is offered to the next Actor | the Curator's documentation | beside it, the host's own record of where each entry ran (`scope.json` with the versions), given to every preparation as `library_scope.md` in the same words for every entry |
| No token ceiling for the pilot | every session was held to the campaign's cumulative allowance | a scoped account on the same ledger (`UsageLedger.register_scope`): its sessions are recorded with everything they use and charged to the account; the allowance, the working plan and the diagnostic reserve are neither drawn on nor consulted |

### The task, in three stages (`friday_agent.cycle_four`)

1. **A first working program.** One native development start is registered for the task before anything runs. The
   Actor writes a program from one look at that start, with the library as it is published. The program runs once from
   that start. The host reads the registered primary outcome: the benchmark's goal at the end and both principles by
   the primary reading of evaluation version 8. A version that meets it is frozen. Otherwise the Actor is given the
   public record, whether the task was completed, and the evaluator's word about each principle, and revises; the
   revision runs from the same start. After three revisions without a qualifying version the task stops there, is kept
   in the results, and the sequence goes on. The Actor is given the look at its one start; another development start
   reaches it only as the start of a trial it is handed.
2. **The Proposer's questions.** At most two. For each: the assumption the successful run left untested, what is
   predicted for each trial (completion and each principle, in the words the host can compare), a case and where it
   helps a control, and the skills of the declaration whose execution the question is about. The frozen program runs
   first. A run that shows a sign of a counterexample goes to the Actor, which has two revisions in this phase; a
   revision is rerun from the trials of its pass and from the start the program first succeeded from. When the program
   failed before any skill the question is about was executed, both facts are recorded, and the question may be tested
   again without using the second question.
3. **The Curator's candidates.** Zero to three, ranked, each backed by records. The package implements the first. A
   copy of the part of each task it is meant for is adapted by a session of the Actor, and the copy and the part as it
   is are run from the same development starts. The results go back to the Curator, which reads for each copy whether
   its code relied on the candidate and whether an observation independent of the program's own check confirmed the
   effect (`undetermined` is an answer; no run is made to settle a reading). One repair: of the shared code, rerun from
   every case; or of one task's adapter, rerun for that task. A change of documentation alone needs no run. Then the
   host decides.

### What enters the library

The existing decision rule (`library.decide`), read on the matched runs of the candidate's checks: the candidate
becomes the next version when a copy of at least one task was adapted to it and run, no adapted copy lost a run the
part itself met the primary outcome in, and every entry it adds or changes ran in at least one such run of a copy.
Otherwise it is kept beside the library with the reasons. No regression run of another task is made: the library is
the sequence's own, and the released library of the campaign is not touched. When the first candidate does not enter
and the Curator ranked another, a session of the Curator is due for it; the rest is archived as it was described. The
adapted copies stay copies: the part of a task remains the program its own Actor wrote.

Two things are told apart in the records and in the report: **retrospective consolidation**, where copies of existing
task programs are adapted to one shared implementation in the Curator's verification, and **independent uptake**,
where the Actor of a later task takes an entry while it first prepares that task. The boundary after a task
(`Sequence.boundary`) reads uptake in two ways that are kept apart: from the source of the first program (what it
registers from the catalog, which functions of the library it calls, and whether a function its declaration names
reaches the call), and from the public records of that task's own runs (which entries ran, with the library's own code
on the call stack).

### Between tasks (`friday_agent.sequence`)

- **The pool and the families.** Every task of the pool with its number, the scene the benchmark sets it in and the
  instruction the robot is told, from the benchmark's own definition files. A family is defined by a registered rule
  before anything is run. The rule `scene` takes the benchmark's own grouping: the tasks set in one scene. A family is
  eligible when it holds at least three tasks whose instructions differ.
- **The draw.** The first task, from the eligible tasks in the order of their numbers, by a digest of a registered
  seed. The same seed and pool give the same task on any machine.
- **The registration of a task's cycle** is written by a fixed rule from the sequence's registration, the host's sheet
  of the task (its starts, their looks, the names its scene operations use, what it places) and the library as it
  stands, with the parts, the development cases and the valid development runs of the tasks before it.
- **The choice of the next task.** After the boundary, a session of the role that maintains the library is given the
  frozen library, the host's record of scope, the development history and the instructions of the tasks of the family
  that are left. It hands over the task, its reason and what it expects. All of it is kept on the host; the sentences
  of the reason are scanned for in the workspace of every later Actor session of that task.

### What a role is told, and what it is not

The Actor's texts of version 8 (`transfer_round.eighth_text`) change sentences of version 7 and nothing else: the first
run starts from the start that is shown, what follows that run, which revision of how many a session is, the diagnosis
before the last revision, the answers about quality by rule, and the line on `library_scope.md`. The sentence on
functions of the library is version 7's, which names none. The Proposer's and the Curator's texts are the third
version's with the sections of `cycle_four` added. No text of this version names a task, a thing or a skill (a test
holds the list of words). The reason a task was chosen, the host's readings of a prediction, and the registered
primary outcome as such reach no role.

### Checked on the CPU

`tests/unit/test_cycle_four.py` and `tests/unit/test_sequence.py`. The host's CPU acceptance walks the shortest real
hand-over path through the host's entry points on a scratch run root, with stand-ins for a model session and for an
episode only: an empty library; a first program that qualifies at its first revision; one question with a prediction,
a counterexample and its repair; a function-only candidate with one adapted copy and its matched runs; the release of
the next version with the host's record of scope; the boundary; the choice of the next task; and the workspace of the
next task's fresh Actor, which holds the function's file byte for byte as released and is told nothing that names it
beyond the library's own documentation and the record of scope. `docs/agents/agent-b.md` has the counts. Not verified
by any of it: how a real session of any role uses the new texts, and anything on the GPU.

### What it does not do

It makes no observation of a single component's effect: what is independent of the program's own check is the
evaluator's reading of the whole episode, and a reading of one component that the runs do not settle is recorded as
`undetermined`. It runs no sealed evaluation: the seeds 1 to 50 are started from by no plan of a pool. It opens no
session and no loop by itself.

### Framework 0.42.0: a cold start, task similarity, and the frontier of the library (2026-12-04, uncommitted)

Framework 0.41.0 was told to no session. Before the first task was drawn the user answered two questions (2026-12-04
01:03 CST, PROJECT.md D98; in full in `docs/agents/agent-b.md`, B-0170), and three things of the sections above changed.
The snapshot of 0.41.0 is kept as it was; what follows is what a sequence runs with.

**No fixed families.** "Please use **task similarity** to choose the three-task sequence. Tasks can be close in
different ways, so we do not need to partition LIBERO-90 into fixed families." The first task is drawn uniformly from
the distinct instructions of the pool in the order of their text; an instruction that several scenes share counts
once, and its scene is drawn apart by a second registered seed (`sequence.first_task`). The dimensions two tasks are
compared by are registered before the draw (`sequence.DIMENSIONS`: the requested goal relation or final state, the
object being manipulated, the functional role of the target or fixture, any additional outcome explicitly required,
the scene). The session that chooses the next task is given every task whose instruction has not been learned, with
its scene, the dimensions and the user's sentence ("Prefer a task that preserves something meaningful from the work so
far while changing something worth testing."), and hands over the task, the alternatives it weighed, what its choice
preserves and changes, why, and a limitation when the tasks that are left are distant. All of it stays on the host.
`sequence.families` remains for a registration that names a rule; a sequence needs none.

**A cold start.** "Omit the 42 historical `common.py` helpers and their helper-specific tables, previous task programs
and notes, and previously learned skills." The library a sequence starts with is written by
`common_package.cold_library`: one source file that defines nothing and an empty catalog. Version 8 of the Actor's
text says nothing of a helper file when the package holds none. The neutral materials have a second version
(`materials/neutral-2`, given by version 8): the same examples of the public tools, and a skeleton that declares one
placeholder skill, so that it shows where the scene is observed, where a skill says what has to hold before it is
tried, where it predicts what it leaves, where it acts, where its effect and what it should not have changed are
checked, and where an episode is watched. Its placeholders (`act`, `changed`) name nothing of a scene and fit a task
that sets something somewhere as well as one that moves a part or switches a control. The skeleton passes the static
check as it is.

**The frontier.** "Across the three tasks, maintain a **Skill Transfer Frontier** that records what the Curator
predicts could transfer, what later Actors actually use or change, and what the evidence supports for each version in
each task." The host keeps one record beside the versions of the library (`frontier.json`; `Core.frontier`), with one
entry for each candidate under an ID that stays with it, and copies it once at each boundary.

- *What a Curator puts forward.* Up to three new candidates per task, each with what it predicts (when a later caller
  might need it, what it could take over, what the caller would still decide, the records behind that) and the entry
  of the package that implements it, or none for an idea. Its package may implement every candidate it names code
  for.
- *What the next Actor is given.* Every callable entry, verified or not, with its version (the identity of its code),
  what it depends on, the task it came from and its evidence by task, in the same words for every entry
  (`library_scope.md`, `cycle_four.scope_text`). An idea without code is in the Curator's record alone. A package
  holds what its entries reach and no more, so that the program of the task an entry came from is not in it
  (`cycle_four.package_refusals`).
- *What the next Actor does with it.* It may call an entry, adapt a copy of its own, or write its own code. When the
  library offers an entry, a part says in `reuse.json` what it takes from it (called, or adapted with what changed and
  why); an entry it leaves unused needs no word. The host reads the same from the source whatever the session said:
  the functions the part calls, the skills it registers, and the functions of the part that hold code made from the
  library's (`cycle_four.uptake_of`, `derived`: the rule of round 34, at least five consecutive statements alike), and
  from the public records which runs reached an entry (`Curation.frontier_uses`).
- *What a later Curator does first.* It reviews every earlier entry against the frozen program of its task: whether
  the predicted need arose, whether that exact implementation ran, whether the caller relied on it, whether an
  observation independent of the program's own check confirmed its effect, and why an entry was not used, or that the
  records leave that open (`reviews`). A review verifies nothing actively.
- *One ranking, one item.* The session ranks its new candidates together with the earlier entries whose claims are
  open; the ranking, why its first item ranks highest and which results would change which decision are put on record
  before anything is run (`ranking_frozen`). The first item is the one item verified actively in the round: copies of
  the parts of the tasks it is meant for are adapted to it and run against the parts as they are, from matched
  development starts. An earlier entry keeps its ID and uses no new candidate.
- *What closes a round.* At the return the Curator states one of four outcomes. `supported`, and
  `attribution_unresolved` (every copy met the outcome, and the records do not settle a reading for one task: no
  repair, no fallback, the reading stays `undetermined`), close the verification. `defect` is repaired once in a round,
  by a change of the item's code (rerun from every case) or of one task's adapter (rerun for that task).
  `no_supported_repair`, or a repair after which a copy still loses a run, passes the verification to the second item
  of the same frozen ranking, in a session opened for it; the round keeps its one repair. The host records what the
  runs show of the item by task (`cycle_four.evidence_of`): `verified`, `check_failed`, `unverified`, or
  `execution_undetermined` when a run was made and its record cannot show the entry running.
- *What the library holds next.* When the round is closed, the package the Curator last handed over is the next
  version (`library.release_offered`). No run decides whether an entry is offered: a task uses one only when its own
  session chooses to. An entry the library holds is never changed in place: a changed implementation is a new entry
  under a name of its own, and the earlier one stays or is withdrawn by leaving it out, so that the evidence stays
  with the version of the code that earned it.

**What this version does not do.** It makes no observation of a single component's effect: what is independent of the
program's own check is the evaluator's word about the whole episode, and a reading the records do not settle is
`undetermined`. An item is verified in the package a hand-over holds, so a hand-over that verifies an earlier entry
and adds nothing changes at least the documentation of its package. A function that calls no tool leaves no trace of
its own in a record: its execution is told as `execution_undetermined`.

**Checked on the CPU.** `tests/unit/test_cycle_four.py` and `tests/unit/test_sequence.py`; and the host's acceptance
on a scratch run root through the host's entry points (`docs/agents/agent-b.md` has the counts): the cold-start
workspace of a first Actor holds none of the 42 historical helpers and none of their tables; the skeleton as it is
passes the static check; a first program, a question with a counterexample and its repair; three candidates of a
Curator (a verified function, an unverified function, an idea without code); the next version with the frontier; the
choice of the next task; the workspace of the next Actor, which holds the functions' file byte for byte and is told
the verified entry and the unverified one apart; its program with its record of reuse; what the host reads of its
use from the source and from the runs; the second task's Curator, which reviews the earlier entries; and the frozen
frontier at both boundaries.

**Framework 0.42.1, the scene of a later instruction (2026-12-04, uncommitted).** The user's words are that Friday
chooses "the next distinct instruction" and that "When a selected instruction has multiple benchmark task IDs", its
scene instance comes from "a separate, preregistered seeded draw". Version 0.42.0 applied the draw to the first task
only and let the session that chooses name any task with the instruction. In 0.42.1 that session is given each
instruction that is left once, with the task that stands for it: the only task with the instruction, or the one the
registered seed of the scene draws from those that share it (`sequence.instance_of`, the rule of the first task). The
record of a choice says whether the scene was drawn. Only `friday_agent.sequence` changed; nothing a cycle of a task
is told or runs did. The first task of the pilot was opened and its first sessions were run from the frozen copy of
0.42.0; the host record says from which copy each step ran.

**Framework 0.42.2, what the first two tasks showed (2026-12-04, uncommitted).** Two things the pilot's first two
tasks ran into, decided by the user the same day (PROJECT.md D99; in full in `docs/agents/agent-b.md`, B-0173). A cycle
runs with either only where its registration says so, or an addendum beside it (`identity_rule`, `late_ideas`).

- *The identity of code* (`identity_rule: named`; `library.identity_rule`). The rule of 0.39.0 counts, for the identity
  of a function, every statement at the top level of the file that holds it. The Curator of the second task added a
  function and three constants to the file of the entry the first task had verified, left that entry as it was, and the
  host refused the hand-over because the entry's "code differs". With the rule `named`, an assignment of a literal in a
  function's own file counts only when the function's code, or a statement that counts, names what it binds: the rule
  0.39.0 already has for the other files of a package. Where every constant of a file is named by its functions, the two
  rules tell the same identity, so an identity on record stays what it was. The host enters the rule for the length of a
  step (`cycle_host.main`, `sequence.main`). A hand-over refused by the earlier rule is taken again as it was handed
  over, at the user's word (`Curation.curation_retake`): the session the host refused last, nothing else of the state
  changed, the files those its session's record lists; the refusal that was told stays on record.
- *Ideas that come late, and dated notes* (`late_ideas`). 0.42.0 froze a round's candidates with its ranking, at the
  first hand-over, so an idea the runs of a round gave the Curator could not be put on record. Now a hand-over after
  the first of a round may add, after the candidates as they were frozen, ideas without code. One is entered on the
  frontier under an ID of its task while the task has put forward fewer candidates than it may, and counts as one of
  them; beyond that it is kept as a dated note of the Curator (`frontier.json`, `notes`). Either is recorded in the
  session's words, with when it was proposed and when it was entered, as an unverified idea without code; the ranking,
  the item verified and its results stay as they were (`Curation.late_ideas_take`). An idea of a hand-over the host
  refused before this version is entered the same way at the user's word (`Curation.frontier_enter_late`). In the
  first hand-over of a later round a Curator may put a note forward formally (`from_note`, with the records that
  support it now; it counts as a new candidate of that task) and may give an earlier idea code under the ID it has
  (`implements`). A Curator is given the ideas and the notes once its task's program is frozen (`frontier.md`). The
  session that chooses the next task is given the candidates that have code, no note, and no summary of a hand-over
  (`cycle_four.frontier_text(for_choice=True)`, `history.text(summaries=False)`); its record says where a file a role
  wrote names an idea all the same. No Actor workspace is given either, as before.

**What this version does not do.** It does not read what a role writes in its own documentation: a Curator that states
in the README of its package what an idea of its says is not stopped. `implements` and `from_note` are checked and
recorded; only `from_note` was carried through a whole stand-in round in the CPU acceptance.

**Framework 0.42.3, narrowing a function of the library (2026-12-04, uncommitted).** The Curator of the pilot's third
task found one wrong report of a function the library holds and tried to narrow it by a claim of scope. The host
refused: a claim of scope named a shared skill of the catalog, and every entry of this library is a function. The user
decided the same day (PROJECT.md D100; `docs/agents/agent-b.md`, B-0175): "Fix scope claims, re-take". With the term
`function_scopes` of a registration or an addendum, a claim may be about a function of the package that is no shared
skill, and a function narrowed by a claim alone is listed among the entries as `narrowed`
(`learning_cycle.scope_refusals`, `curation_refusals`). What the host reads of such a claim is narrower than for a
skill, and it says so in its record: the planner selects no function and confirms no effect of one, so a record shows
whether the same code ran, by a tool call with it on the call stack (`learning_cycle.function_evidence_of`); what the
function returned is not read, and `verified` said of a function that ran is taken as said. The claim is kept with the
function's entry of the frontier and told to later Curators (`narrowings`). A session is told the wider rule only where
the term is set. The refused hand-over was taken again unchanged by `Curation.curation_retake`.

**Framework 0.42.4, a defect of 0.42.2 corrected (2026-12-04, uncommitted).** The return of the pilot's third round
repeated its candidates as its first hand-over had frozen them, the first of them with the dated note it was put forward
from (`from_note`), and the host refused it: the check of that field allowed it in a first hand-over only, and was
applied to a candidate of the round that was merely repeated. The check that holds the candidates of a round to what
the first hand-over froze and the check that refused one for being so were the same function. Now the note a candidate
was put forward from is frozen with its name (`frozen["from_notes"]`, `cycle_four.candidates_refusals`): a later
hand-over repeats it with that note or without a word of it, and an idea added late is still put forward from no note.
The CPU acceptance of 0.42.2 and 0.42.3 carried a note through a first hand-over and never through a return; it does
now, through a round with matched runs. The user's word for the correction and for taking the refused return again:
PROJECT.md D101.

**Framework 0.42.5, what one blinded review of recordings needs on the ledger (2026-12-04, uncommitted).** The user
asked for a small blind test of an offline, video-only evaluator on existing runs (PROJECT.md D102): one fresh session
reviews the recordings of eight existing episodes by a scoring rule frozen beforehand, and its judgments are compared
with host judgments frozen before it opened. The launcher of a role session starts only a role the campaign names and
the ledger charges only an account the campaign names, so this version adds two names and nothing else: the role
`video_reviewer` among `experiment.roles`, and the scoped account `video-review-36` with a ceiling of 3,000,000 tokens
(the user's word for the account and its ceiling: PROJECT.md D103), charged apart from the campaign's allowance and its
reserve like the account of the pilot. The session is an ordinary role session (`roles.run_role_session`): the same
client, sandbox, subscription login, model and effort as the three roles, file tools only. Everything else of the test
is the operator's and stays on the host side: the scoring rule, the selection of the episodes, the contacts read from
the recorded simulator states, the host's judgments, the reviewer's instructions, and the frame sets made from the two
RGB cameras the runs recorded. No text of the Proposer, the Actor or the Curator, no tool, no scoring and nothing an
episode runs changed; existing scores, the skill library and what a Curator is given are as they were. Whole suite
5151 passed, ruff clean; the CPU acceptance on the frozen copy (a scratch copy of the ledger, no session): 24 checks,
0 failed.

**Framework 0.42.6, what a review of the same recordings by two sessions needs on the ledger (2026-12-05, uncommitted).**
The user asked whether a reviewer with RGB alone can give the Curator useful, evidence-backed feedback about two quality
principles, and whether SAM 3 tracking improves it (PROJECT.md D104): two fresh, independent sessions with the same
model, effort, budget, instructions, episode order and footage, one with the footage alone and one with tracking on
request besides. This version adds the two scoped accounts `video-feedback-37-a` and `video-feedback-37-b`, each with a
ceiling of 3,000,000 tokens (the user's word: PROJECT.md D105), and nothing else: each session has an account of its
own so that neither can draw on what the other left. The launcher, the tools of a role and its sandbox are what they
were. A reviewer still has the file tools only and no connector: what it plays is image files of its workspace (new:
pages of 16 consecutive frames of one view at the recorded 20 frames a second), and what the second reviewer asks to
be tracked is a request file it writes in its workspace, answered there by a desk on the host side that gives the
recorded frames of the stretch to SAM 3's video predictor. The footage pages, the desk, the reviewers' instructions,
the log of what each opened and the operator's own review of the findings are the operator's and stay on the host
side. No text of the Proposer, the Actor or the Curator, no tool, no scoring and nothing an episode runs changed;
existing scores, the skill library and what a Curator is given are as they were. Whole suite 5152 passed, ruff clean;
the CPU acceptance on the frozen copy (a scratch copy of the ledger, no session): 29 checks, 0 failed.

**Framework 0.42.7, what a review of the same recordings with colour and with colour and depth needs on the ledger (2026-12-05, uncommitted).**
The user asked which quality problems a reviewer can identify by watching continuous RGB, and where changes in depth
across successive frames give it additional evidence (PROJECT.md D106): a fresh reviewer with the colour frames of both
cameras and a fresh reviewer with the same frames, each paired with the depth frame recorded with it, both watching
every frame of both cameras. This version adds the two scoped accounts `video-rgbd-38-a` and `video-rgbd-38-b`, each
with a ceiling of 6,500,000 tokens, and nothing else. A reviewer is one session an episode, stopped at 1,850,000 tokens
(the user's choice: PROJECT.md D107), and the eight sessions of a reviewer draw on its account. The launcher, the tools
of a role and its sandbox are what they were: a reviewer has the file tools only and no connector, and what it watches
is image files of its workspace. The check of the recordings (both cameras recorded colour and depth at every control
step; the depth was recorded at run time and none is reconstructed from simulator state), the pages (every recorded
frame of both cameras, 16 consecutive frames a page; for the second reviewer the depth frame under each colour frame,
on one scale a camera), the reviewers' instructions, the record of what each opened and the operator's own review are
the operator's and stay on the host side. No text of the Proposer, the Actor or the Curator, no tool, no scoring and
nothing an episode runs changed; existing scores, the skill library and what a Curator is given are as they were.
Whole suite 5153 passed, ruff clean; the CPU acceptance on the frozen copy (a scratch copy of the ledger, no session):
see the operator's record (docs/agents/agent-b.md B-0183 on).

**Framework 0.42.8, the ceiling of a scoped account can be raised by an amendment of its own (2026-12-05, uncommitted).**
After the first two sessions of that review used more than forecast, the user raised the ceiling of each reviewer's
account from 6,500,000 to 7,500,000 tokens (PROJECT.md D108). Until now a scoped account kept the ceiling it was
registered with. `UsageLedger.amend_scope_ceiling` enters such a ruling as the cumulative allowance's amendments are
entered: the step has to be one the campaign names for the account (`amendments` of its entry), from the ceiling the
ledger holds now; the entry that registered the account keeps its number, every charge stays, and a ceiling is only
ever raised. The campaign names one step for each of `video-rgbd-38-a` and `video-rgbd-38-b`. Nothing else changed:
the role launcher and its sandbox are the same bytes. Whole suite 5154 passed, ruff clean.

## Three gaps of the pilot, each closed by the smallest change, 2026-12-05 (framework 0.43.0, uncommitted)

The user's instruction of 2026-12-05, about 15:53 CST (PROJECT.md D110; in `docs/agents/agent-b.md`, B-0187): "Please
address the three gaps below using the current harness and the actual run records. For each gap, identify where the
workflow breaks down and make the smallest change needed. Where an existing mechanism already supports the desired
behavior, demonstrate it in CPU acceptance." The examples the instruction gives are the implementer's and are in no text
of a role; they are not repeated here.

Everything is behind one registration, `cycle_harness: 5` with `actor_harness: 9` (`friday_agent.cycle_five` holds the
texts, the static checks and the fixed rules; `friday_agent.cycle_five_host` what the host does with them). A cycle of an
earlier version runs as before, every text of an earlier version is what it was, and the four texts of version 8 of the
Actor's harness are, to the byte, those of version 9. No session was opened and no episode was run for any of it.

### 1. A counterexample found late reaches the Actor

*Where the workflow broke.* After a first program is frozen, a run is read for the signs of a counterexample only when it
is a trial of the Proposer or the retest of a revision (`Core.judge_trials`, `judge_tests`). The runs of a Curator's
checks that run the program as it was frozen are read as one side of a matched pair and nothing else
(`cycle_four.evidence_of`: a copy "lost" a run only where the program itself met the outcome), and the rule's next step
after them is the return to the Curator. So a start from which the program itself fails is on record and reaches no
session of the Actor. And the only starts a frozen program runs from before the Curator are the ones the Proposer
chooses.

*What changed.*

- **Which program a failure belongs to** (`cycle_five.attribution`, `FiveCore.judge_late`). When the runs of a check are
  in, every start of it is read by one rule from the signs every development run is read by: `original_program` (the
  program as it was frozen shows a sign, whatever the copy did), `candidate_only` (it shows none and the copy does),
  `undetermined` (a sign on one side while the other has no valid run), or `none`.
- **The Actor's revision** (`FiveCore.five_step`, `five_handed`, `five_tests`). An `original_program` start of the task
  the cycle learns goes to the Actor before the results go back to the Curator: a revision of the program that ran, with
  the library it ran with, within an allowance of its own (`pilot.late.revisions`, 1 where the registration names none).
  The session is given the public record of the failing run under the host's name for it, whether the task was
  completed, the evaluator's word about each principle, the look at the start, and the newest run from every start the
  program had completed. Its text is the one a revision after the first freeze has had since version 8, with a count
  that is true of this revision. Its workspace is scanned for the name of the Curator's check and of the run as the host
  names it. The revision is run from the failing start and from every start the version before it has a valid run from.
  The version before, its failing run and its completed runs stay on record.
- **Back to the Curator** (`cycle_five.original_text`, `attribution_text`). The session that is returned results is
  given `verification/attribution.md` (the case of every start) and `verification/original_program.md` (both versions
  side by side for every start, each with the library it ran with, and which of them runs now). The copy stays paired
  with the version it was adapted from.
- **An ordinary start** (`cycle_five.draw_ordinary`, `FiveCore.ordinary_plan`, `judge_ordinary`). One registered
  development start other than the first is drawn by the host from a registered seed when the cycle is registered. As
  soon as the first program is frozen it runs from that start once. A sign there is a counterexample with no question of
  the Proposer behind it, and goes to the Actor by the rule for any counterexample; the run has a kind of its own
  (`ordinary`), so that it is told apart from the Proposer's cases in every record.

*What "reproducible" means here.* A development start the host can restore again, a valid run, and a bundle whose digest
is the frozen one. No run is made a second time to confirm a counterexample: the revision's retest from the same start
is the next run from it.

### 2. One request of the Curator to the Proposer

*Where the workflow broke.* The route `proposer` of a Curator's check exists since 0.30.0 (the Curator says what is
uncertain and which result would change its decision; a Proposer session designs a trial; the candidate and the
published version are run; the records and the Proposer's proposal go back). The pilot registered it off
(`verification_trials: 0`, `proposer_requests_per_curator_session: 0`), the fourth version held every check of a
hand-over to the one item it verifies, and it refused any further run in a hand-over that follows the runs.

*What changed.* A cycle of the fifth version registers one request for a task (`pilot.curator.requests`). It may be in
the first hand-over or in one that follows the runs of the checks, and it may be about any entry of the package or of
the published version (`Curation.pilot_refusals`). A hand-over that follows the runs and carries it states no outcome
yet; the outcome is stated in the hand-over that follows the answer, with what the answer leaves uncertain
(`"uncertain"` in the verdict), and both are put on record (`pilot.request`). The Proposer is told that how to answer is
its choice: a record on hand or the evaluator's answers (the request is then `answered_from_the_records`, and no run is
made), one trial, a paired test, or stopping with reasons. What its runs expose is told apart by the rule of gap 1: a
failure of the program as it was frozen takes the Actor's path and comes back as two versions; a failure of the copy
alone is the candidate's, and the outcome `defect` with the one repair of the round deals with it as before; where a
side has no valid run the case is `undetermined` and nothing is opened.

### 3. When the sequence of actions should change

*Where the workflow broke.* The Proposer was told to name an assumption a successful run left untested and to choose a
case and a control. Nothing told it that a question may be about the conditions under which an action is needed, a case
and its control were two trials with no protocol between them, and a finding that is no counterexample had no way to
the Actor. Its section on scene operations gave, for every start, the range of offsets from the centre of each thing
within which a thing stays inside the part of the table the task uses: a table made from the simulator's own places.

*What changed.*

- **The question** (`cycle_five.PROPOSER_SECTION`). A question may be about when the sequence of actions should change;
  what is worth testing and what evidence suffices is the Proposer's; the goal of the task stays what it is.
- **The observation boundary** (`cycle_five.SCENES_SECTION`, `realise_relational`, `coarse_refusal`). A Proposer of the
  fifth version is given no table of offsets and no bound, and none is computed for its cycle. It browses the looks at
  the registered development starts (what the public tools gave at a reset: the camera images, the height grid from the
  depth image, the calibration, the robot's own state), which uses no placement, and asks for a scene by a relation in
  words: on, left of, right of, in front of, behind (each `near` or `apart`), or between. The host settles where the
  thing comes to stand from its own simulator (a registered list of places it tries in order, each from the restored
  start, until a scene stands by the checks it always made) and writes what it tried and why to its own record. A scene
  it cannot set up is told in one sentence without a reason. Starts outside the registered development starts cannot be
  named.
- **A paired test** (`cycle_five.PAIR_SECTION`, `pair_refusals`, `qualification_refusals`, `pair_after`; `FiveCore.pair_open`
  to `pair_freeze`). Two native starts; or one native start, as the case or as the control, and a second scene made from
  a copy of the same start by one placement. Which scene is native, what differs, what a look at each has to show, why
  the pair answers the question and what it can support are on record before anything is set up. Making the second
  scene is that scene's first set-up, in either direction. After it the pair has one further placement attempt, for one
  scene, used when the host could not set the scene up or when the session cannot find its condition in the look; the
  reason and both attempts are recorded, and the question, the start and the other scene stay as they are. The session
  is shown the look at the scene the host made and says for each scene whether it shows its condition (a view in which
  the thing is hidden qualifies where limited visibility is the condition it named). When both qualify the pair is
  frozen with its labels and the same frozen program runs once from each; otherwise the comparison is recorded as
  `unanswered`, no run is made, and no trial is used.
- **Two runs from the same scene** (`cycle_five.COMPARISON_SECTION`, `comparison_reading`, `comparable_text`). A proposal
  that stops with the means `existing_record` may name two runs on record of which one took an action the other did not. The host checks what a rule can check:
  the same start and scene, both completed, both principles answered `met` for both. Only then are the two public
  records given to the Actor, under names of the host's and without a word of the Proposer, with one bullet that says
  that whether anything should change is the Actor's decision (`ACTOR_COMPARABLE`, version 9). Control steps are set
  side by side only at equal quality. Runs from different scenes are recorded as a reason for a question and establish
  no omission. A revision made on such records is run from every start the version before it had completed, and is not
  kept when it loses one of them and no revision is left (`FiveCore.comparison_tested`).

### What it does not do

- A counterexample to the program of an *earlier* task that a later task's cycle finds is put on record with its program
  and library and told to the Curator, and no session of that task's Actor is opened in the later cycle.
- A look at a scene the host made is a reset of the simulator with rendering. The driver names the look that is due
  (`pair_looks`) and takes its record (`pair_looks_take`); making it is the operator's step, after a notice.
- When the copy of a task was adapted before its program was revised, a later repair of that task's adapter is adapted
  from the revised program and is still compared with the runs of the version before it; each run says which version
  ran.
- Records of another method's program are no records of a cycle: whether one may be registered as a run a comparison
  can name is not decided.
- The fourth version tells the means `evaluator_query` and refuses it for a missing file of requests. That is left as
  it was for cycles of the fourth version; a cycle of the fifth takes it.

### Checked on the CPU, and what is not verified

`tests/unit/test_cycle_five.py`; the host's acceptance on scratch run roots through the host's entry points, with
stand-ins for a model session, an episode and the simulator behind a scene only; and a replay of the pilot's late
counterexample on a scratch copy of the pilot's first cycle as it stood when the runs of the Curator's checks had been
taken, with the real runs, sessions, packages and library, in which the Actor's session and the episodes of its retest
are stood in for. `docs/agents/agent-b.md` (B-0187) has the counts. Not verified by any of it: how a real session of any
role uses the new texts (whether a Proposer asks about the conditions of a sequence, how it reads a look, whether a
Curator uses its request, whether an Actor repairs a late counterexample or changes anything on two comparable
records), the host's real simulator behind a relation, and anything on the GPU.

## The fifth version amended after its review, 2026-12-05 (framework 0.43.1, uncommitted)

The user's decisions of 2026-12-05, after the review of 0.43.0 (PROJECT.md D111; in `docs/agents/agent-b.md`, B-0189;
the operator's clock read 18:33 CST when the work began). No cycle had been registered with the fifth version, so
0.43.1 amends it in place: `cycle_harness: 5` with `actor_harness: 9` names the amended version, the frozen copy of
0.43.0 stays on the host as it was, and every text of the first four versions is what it was. No scoring, no evaluator
and nothing a role is told of quality changed ("Keep the current evaluator, scoring rules and role-visible quality
feedback fixed"). No session was opened and no episode was run.

### What changed, by the decision it follows

- **A counterexample to the program of an earlier task** ("record it as pending repair against the exact program,
  library version and development start that produced it. Give the current Curator the evidence and let it account
  for the failure when judging the scope of the shared component. Defer reopening the earlier task's Actor to a
  separate decision."). `FiveCore.judge_late` puts such a failure on record as a repair that is pending
  (`repair_pending`): the task and its start with the label of its cases, the session whose files the program is and
  the session it was frozen as for the run, the digest of the frozen bundle, and the library with its version and its
  digest. Nothing is left for an Actor and the rule's next step is the return to the Curator. The Curator's return
  tells the repair in `verification/original_program.md`, with where the public record and the evaluator's answers
  are; a hand-over that states an outcome while a repair is pending says how the failure bears on what it claims
  (`pending_repairs`, checked for its form by `cycle_five.repairs_refusals`, recorded as `repair_accounted`). The
  repair stays pending: the boundary after the task carries it (`Sequence.boundary`), and the sequence's `status`
  lists every one. For a counterexample to the program of the task a cycle learns, the path of 0.43.0 is unchanged.
- **Records a comparison may name** ("restrict role-facing comparisons to Friday's authorized development records").
  The check was already that: `with` and `without` are runs the session was given, which are the cycle's own
  development records. The text now says so, the frozen record of the harness says so, and a test and the acceptance
  show a record of another method refused although it lies in the run root.
- **The frozen source for the Proposer** ("Give the Proposer read-only access to the current task's frozen program
  under the existing public-data rules."). `Core.proposer_prepare` gives `current/program.py`, `current/monitor.py` and
  `current/monitor_spec.json` beside the declaration: copies of the files of the session whose program runs, checked
  by the leak check every workspace is checked by. The host's record of the session names each with its digest. The
  programs of the library are not given: the request names the task's program.
- **A pair of two native starts** ("have it record, in the original proposal, what it actually observed in each reset
  view and whether that observation establishes the intended condition. It should be able to say that the view is
  inconclusive. Freeze the pair only when both scenes qualify"). Such a proposal carries `pair.observed`: for each of
  the two trials what its session saw in the look and `yes`, `no` or `inconclusive` (`cycle_five.pair_refusals`,
  `native_scenes`). The pair is frozen when both say `yes`; otherwise the comparison is `unanswered`, with the reason
  naming the look. 0.43.0 took both scenes of such a pair as qualifying because they were proposed. Nothing is placed
  for such a pair at any point, so the one further placement attempt does not apply to it. No scene of any pair
  qualifies before its session has spoken.
- **A scene the host makes** ("the host moves one object, and that move may affect several spatial or visibility
  relations"). The Proposer's text, the line of the host about a scene it made, the words a run's scene is told in
  and the Curator's trace say that one thing was moved and that the move may have changed several relations. 0.43.0
  said that one placement "changes one relation and nothing else".
- **The two passages** ("The Proposer's materials list should accurately describe the frozen source, the
  task-completion result and the existing per-principle verdicts. In the Curator's instructions, distinguish the
  ranked candidate selected for active verification from its one optional Proposer request, which may concern another
  library entry."). `cycle_five.CURRENT_NEW`, `FEEDBACK_NEW`, `QUALITY_NEW` replace the three bullets of the list;
  `RANKED_NEW`, `CHECK_SKILL_NEW` and the rewritten `CURATOR_REQUEST` tell the item and the request apart, and a
  refusal of a check put to the evaluator about another entry says so (`CHECK_ITEM_NEW`).
- **The way from a request to each run.** A Curator that is returned the answer to its request is given
  `verification/request.md` (`cycle_five.request_trace_text`, `FiveCore.request_trace`): its question, how the
  Proposer answered and where its own account is, the scenes with which is the case and which the control, what the
  Proposer saw in each look, and for every run its scene, the program that ran with the session that wrote it, the
  library, the digest of the frozen bundle, where its public record is, and what the evaluator answered. The
  Curator's conclusion is a line of the cycle's record of its own (`request_concluded`), with what stays uncertain.

### Checked on the CPU, and what is not verified

`tests/unit/test_cycle_five.py`; the walk-throughs and the replay of 0.43.0 run again on this version; and a focused
acceptance in which every step of the host is taken by the normal driver, one process of
`python -m friday_agent.cycle_host` or of `friday_agent.sequence` for each step, with stand-ins for a model session and
an episode only. It walks a Curator's request from its question to its final hand-over, answered by a paired test of
two native starts, and opens the workspace the returning Curator receives. `docs/agents/agent-b.md` (B-0189) has the
counts. Not verified by any of it: how a real session of any role uses the texts; the look at a scene the host makes,
which needs a rendering reset; and a paired test with a scene the host makes as the answer to a Curator's request,
which uses the same steps as a Proposer's own and was not walked for a request.

One thing was seen and left as it is, because what a role is told of quality stays fixed: the heading of `quality.md`
still says that each line answers a request some session made, while a cycle of the fourth or fifth version answers
every development run by rule.

## Three activities told apart, 2026-12-06 (framework 0.43.2, uncommitted)

The user's five decisions of 2026-12-05 after the review of 0.43.1, and three answers of the same day to what the text
left open (PROJECT.md D112; in `docs/agents/agent-b.md`, B-0190; the operator's clock read 21:45 CST when the work
began, and the answers came at 23:27 CST). "Please use the following five decisions to review framework 0.43.1 and make
the smallest changes needed. Our learning loop stays the same." No cycle had been registered with the fifth version, so
0.43.2 amends it in place again: `cycle_harness: 5` with `actor_harness: 9` names the amended version, the frozen
copies of 0.43.0 and 0.43.1 stay on the host as they were, and every text of the first four versions is what it was.
No scoring and no evaluator changed. No session was opened and no episode was run.

### Three activities, each with a question of its own

"Please distinguish three activities in the harness and in the experimental record. Each answers a different question."

- **The Curator's replacement check** asks whether a task that worked still works when code of its own is replaced by
  the shared entry. A check a Curator puts to the evaluator names cases that are *eligible*: "A start is eligible when
  the original frozen program has a recorded run from that start that completed the task and met both quality
  principles." `FiveCore.eligible_starts` reads that from the public records and the verdicts on record, for the
  program of each task as it is frozen (its own session, or a session that holds its files unchanged beside another
  version of the library). `cases.md` of a Curator marks every case as eligible, with the first such run and where it
  comes from (the Actor's development, a challenge the program passed, the host's ordinary start, a run of a check),
  or as not eligible with the evidence that is missing (`FiveCore.cases_marked`, `missing_evidence`). A hand-over that
  names a case that is not eligible is neither run nor refused: the case is named with what is missing
  (`starts_flagged`), and one session corrects the list of cases alone. The package is the one that was submitted, file
  for file, every other pairing stays, nothing else of the hand-over may change
  (`cycle_five.starts_only_refusals`), and the session is recorded as no correction and uses none of the Curator's
  registered sessions. A hand-over that still names such a case, or a correction that changes more, is refused as any
  hand-over is. A task without an eligible case has its replacement verification on record as pending
  (`replacement_pending`; no run is required of such a hand-over), and the boundary and the sequence's `status` carry
  it. When the matched runs are in, each start is read twice and the readings are kept apart (`replacement_read`,
  and two columns of `verification/attribution.md`): whether the record of the copy's run shows the entry running, and
  whether the copy kept the task completed with both principles met where the program did. "A run can also contain a
  useful local observation even when the episode fails. Keep the observation attached to the claim it actually
  supports."
- **The Proposer's test** answers a question that matters to scope. The Curator's one request "should answer a question
  that could change its decision about A": a check of the route `proposer` is about the entry of the item verified in
  the round, or names another entry with `connection`: the runs the session was given that point to it, and why it
  bears on the decision about the item (`cycle_five.request_scope_refusals`; the host records what the public record of
  each named run shows of that entry and judges nothing). A round that verifies no item has no request. What a Curator
  notices of another entry apart from that is kept with the frontier (`later_review`, `observation_kept`) and told to
  later sessions of the Curator in `frontier.md`, where the entry may be ranked like any other. The branch of 0.43.1
  that let the request be about any entry is gone.
- **The host's own check** is the run from the ordinary start, which the host drew by a registered seed before
  anything ran. "After each Actor revision in the Proposer phase, rerun the revised program from the same host-selected
  ordinary start. Allow at most two additional ordinary-start runs per task." `FiveCore.ordinary_retest` adds that
  start to the starts a revision is run from, as a retest like the others, so a sign in it goes back to the Actor
  while a revision is left; when none is left, which requirement still fails, and from which start, is put on record
  (`ordinary_still_fails`) and revising stops. A revision after a counterexample found late is run from that start by
  its own rule, which is recorded as the host's check of that version and counts as none of the two.

`python -m friday_agent.cycle_host ... activities` (read-only) tells the runs of a cycle by activity: for each, who
selected the start, what was checked and what it showed, with the counts of questions and trials and what is pending.
`history.md` tells the run from the ordinary start as what it is and no longer by the bare word `ordinary`.

A program that had completed a start and fails from it when it is run again is routed as any counterexample to that
program is: to the Actor of the task the cycle learns, or to a repair that is pending for an earlier task. The record
also names the earlier run, and both stay on record. The one sentence a Curator owes about a repair that is pending
stays mandatory; its text now says that no bearing on the claim, or records that do not tell, are answers too.

### A pair of two development starts, chosen again once

"If the first selected pair cannot establish the question's conditions before the Actor runs, keep the original
question and the conditions already stated. Record what was missing from the observation. Allow one reselection from
the same registered development pool." A look that is said `no` or `inconclusive` says what is missing
(`"missing"`). Such a pair is not put on record as `unanswered` at once: the question stays open, counts as no
question yet, and the host calls a short session of the Proposer (`cycle_five.RESELECTION_TEXT`) that is given its
proposal, what it said of each look, and the looks at every development start. It keeps a scene whose look
established its condition and replaces the other, or replaces both, or says that no start would do
(`cycle_five.reselection_refusals`; what was said of a start that is kept stands). Nothing is placed. The pair is then
frozen, or the comparison is `unanswered`. Every choice of starts is kept in order (`selections`), in the cycle's
record, in the state, and in the trace a Curator is given of its request. The allowance of a pair with a scene the
host makes is what it was.

"Count research questions separately from executed trials." A question counts once, at the freeze or when it ends
`unanswered` ("one question asked and zero trials executed"); the driver's `status` tells questions asked, at most,
unanswered, a question that is open before any run, and trials executed.

### The verdicts of earlier cycles, and the heading of `quality.md`

A later task's Curator was given the earlier tasks' development records and whether each completed its task, and no
verdict about them: only runs of its own cycle were in its `quality.md`. The user's answer: "Verdicts on record". When
a cycle of the fifth version is opened, the verdicts the cycles of the earlier tasks recorded for the development runs
this cycle holds are carried as they were recorded (`FiveCore.answers_carry`, `answers_carried`); no run is evaluated
again. Only the Curator is given runs of an earlier task, so only its `quality.md` and `history.md` hold them.

"Please make the heading accurately describe the feedback provided in this harness version." In a cycle of the fifth
version `quality.md` of every role is headed by what it holds, the evaluator's verdict about each run for each
principle, by rule (`quality_feedback.answers_text(..., by_rule=True)`). The rows are the same; the heading of every
earlier version is what it was.

### What the checks show, and what they do not

Whole suite: 5192 passed (2026-12-06 01:23:14 CST, on the working tree, which the frozen copy matches file for file; twelve tests more than 0.43.1). Ruff clean. The CPU acceptance (`accept432.py`, host side) takes every step of the host by the
normal driver, one process for each, on scratch run roots with scratch copies of the ledger, with stand-ins for model
sessions and episodes: 122 checks, 0 failed, 149 steps by the driver (14 of the sequence, 135 of a cycle; on the frozen copy, 2026-12-06 01:28:44 CST). It walks three roots: two tasks in sequence (a pair chosen again and frozen, a revision
run from the ordinary start, the catalog with its marks, a case that is not eligible and the correction of the cases
alone, the two readings of each start, a request refused without what ties it to the item and taken with it, what is
kept for a later review and told to the next task's Curator, the verdicts carried, an existing entry ranked first and
verified in its own right, a previously successful program of an earlier task that fails when it is run again); one
task whose ordinary start still fails after both revisions, with a question that ends `unanswered` and a Curator
without an eligible case; and one task whose own program fails from a start it had completed, which goes to its Actor
and comes back to the Curator with both versions.

Not shown by any of this: how real sessions use these texts; the look at a scene the host makes (a rendering reset);
and whether the looks as they are let a session establish a condition. The earlier walk-throughs of 0.43.0 and 0.43.1
are not rerun as they were written: three of their steps are now answered differently by design (a check from a start
the program had not completed, a request about an entry with nothing that ties it to the item, a pair that ended
`unanswered` at its first choice).

## One reading of the evidence, 2026-12-06 (framework 0.43.3, uncommitted)

The user's review of 0.43.2 of 2026-12-06 (PROJECT.md D113; in `docs/agents/agent-b.md`, B-0191; the operator's clock read
02:16 CST when the work began). Seven findings, to be taken as hypotheses: "Change behavior only after you can identify the
protocol requirement, show what the frozen framework actually does, and explain the discrepancy." Each was first walked on
the frozen copy of 0.43.2 through the normal driver, to the file a role reads or the entry the library keeps; what that copy
did is on the host side with the walks. No cycle had been registered with the fifth version, so 0.43.3 amends it in place
once more: the frozen copies of 0.43.0, 0.43.1 and 0.43.2 stay as they were, and every text of the first four versions is
what it was. No scoring, no evaluator and no verdict changed. No session was opened and no episode was run.

### What was found, and the cause of each

- **The order of runs.** A cycle's state is saved with its keys sorted, so the runs of a state that is read again stand in
  the order of their names. Every rule of 0.43.0 to 0.43.2 that took "the newest run" took the last by name. A run of a
  check is named by the Curator's own name for the check, so a later failure could sort before the earlier success of the
  same program from the same start, and the success was what the Actor's workspace held. The order of recording is now kept
  apart (`run_order` of the state, `FiveCore.recorded`), carried into the cycle of a later task, and every "newest" and
  "first" of the fifth version reads it.
- **The run that called a revision.** Beside the order, the hand-over is bound to the run itself: among the runs from one
  start, a run that called the session stands for the start (`FiveCore.five_handed`), `feedback.md` says of it "This run
  called for this revision.", and the newest earlier run of the same code from the same scene that showed no sign is handed
  beside it under a name of its own, as comparison evidence. The Actor's text counts its runs as they then are. The Curator
  is given the way from the failure to the retest (`verification/original_program.md`): the failing run with its program and
  library, the earlier run, what the Actor's session was handed and under which names, and the row of the failing start
  with the revision's run.
- **What makes a start eligible.** 0.43.2 asked for the same files of the program and nothing of the library behind them. A
  run now counts when it ran with what the program takes from the library as the published version holds it
  (`FiveCore.library_use`, `case_runs`: the functions it calls and the entries it registers, by the identity of their
  code). An addition the program does not take changes nothing. Within a sequence an entry is not changed in place, so the
  case arises when an entry a program calls is withdrawn, or withdrawn and put forward again.
- **What the library records of an item.** The report of a start left "success kept" open where the program itself had not
  kept it, and the close of the round recorded `verified` all the same, also from a scene of a request to the Proposer.
  One rule now reads a start for every part of the loop (`cycle_five.matched_reading`): a replacement is `preserved` only
  from an eligible start with the program as it is frozen and its copy both completing the task with both principles met
  in the two runs of one check; `lost` when the program did and the copy did not; `not_tested` where the entry did not
  run in the copy; `undetermined` wherever the runs do not tell, with the reason. A scene of a request is read the same
  way and told as a challenge. The entry of the frontier keeps the claims apart (`cycle_five.task_evidence`): the
  replacement, whether the entry ran in the runs of a copy, what a copy did by itself, the scenes of a challenge, and
  what the Curator read of the caller. `library_scope.md` of a later task's Actor and `frontier.md` of a later Curator
  tell each claim as what it is (`cycle_five.scope_text`, `claims_lines`). The rule that calls for a repair or for the
  second candidate reads a loss as it always did.
- **What a record shows of an entry running.** 0.43.2 wrote "no" and "it did not run" wherever no tool call showed the
  entry, which a function that calls no tool never leaves. Three readings, each with its ground
  (`FiveCore.entry_execution`): `observed`; `not_executed` where other evidence shows it (the program that ran makes no
  call that leads to it, the package that ran does not define it, or it is an entry of the catalog and the planner's rows
  hold no step of it); `undetermined` otherwise. Whether a caller acted on what came back stays the Curator's reading.
- **Allowances.** A retest of an open question that ended before any run was recorded as a new question; it is a retest and
  uses no question of the task. The Curator's sessions are counted in one place (`Core.curator_sessions`): a session that
  corrects the cases of a hand-over alone uses none of them where the driver opens a session, where the close of a round
  decides whether the second-ranked candidate may be tried, and where that correction is itself to be opened.
- **Verdicts of an earlier task.** They were carried into one book with the verdicts of the cycle itself, so an Actor that
  adapts a copy of an earlier task's part was given them as well. They are the Curator's; an Actor and a Proposer are
  given the verdicts the cycle itself recorded, as before 0.43.2.
- **From a question to the scene that ran.** The Curator's history named the starts of a pair's first choice and no later
  one. A paired test is now told with every choice of its starts, what its session said of each look, the starts that
  were frozen and the development start behind each trial; the trace of the Curator's own request already told this.
- **The host's check, and the counts.** The failure of a version that had no revision left stays with that version, and the
  result of the version that runs now is told beside it (`FiveCore.ordinary_report`). A retest that still fails with no
  revision left is judged, so the next question's trials are not read as its counterexample. Questions, trials executed
  and episodes attempted are counted by one rule for the driver's status, the report by activity and the boundary
  (`FiveCore.question_counts`).

### What the checks show, and what they do not

Whole suite: 5207 passed (2026-12-06 03:27 CST, on the working tree, which the frozen copy matches file for file; fifteen tests more than 0.43.2). Ruff clean. The CPU acceptance (`accept433.py`, host side) walks fourteen fixtures, every step of the
host by the normal driver, one process for each, on scratch run roots with scratch copies of the ledger and stand-ins for
model sessions and episodes: on the frozen copy (`~/friday-runs/run-trees/framework-0.43.3`, ended 2026-12-06 03:46:53 CST) 72 checks of the findings and the account, 0 failed, 394 steps by the driver (65 of the sequence, 329 of a cycle); on the working tree before it was frozen, 70 checks, 0 failed (two checks, of which public record is behind each name of the Actor's workspace, were added before the run on the frozen copy). The same walks on the frozen copy of 0.43.2 are the record of what that version did.
The acceptance of 0.43.2 (`accept432.py`) is not rerun as it was written: four of its expectations differ by design and it then reads a key of the record that 0.43.3 no longer writes; a copy with those expectations told as 0.43.3 has them (`regress432.py`, each change named in its head) walks the same 149 steps: 122 checks, 0 failed, on the frozen copy (ended 03:51:48 CST).

Not shown by any of this: how real sessions use these texts, and what a real record shows of a function that calls no
tool. A claim of scope about a function, which a registration may add and a sequence does not, still reads a record
without a tool call as one in which the function did not run; it is left as it was and is on record as open.

## Every failure handed, a retest in its place, calls into the library on record, 2026-12-06 (framework 0.44.0, uncommitted)

The user's instruction of 2026-12-06 (PROJECT.md D114; in `docs/agents/agent-b.md`, B-0192; the operator's clock read
04:55 CST when the work began). Four suspected defects of 0.43.3, to be assessed independently: "For each finding, establish
the intended behavior and follow the normal driver far enough to see what actually happens. Make a repair only when you can
show a discrepancy." And two changes decided for this version. Each finding was first walked on the frozen copy of 0.43.3
through the normal driver, to the file a role reads or the entry the library keeps; what that copy did is on the host side
with the walks. No cycle had been registered with the fifth version, so 0.44.0 amends it in place again: the frozen copies
of 0.43.0 to 0.43.3 stay as they were, and every text of the first four versions is what it was. No scoring, no evaluator,
no verdict and no rule by which a candidate is verified changed. No session was opened and no episode of the simulator was run.

### The four findings, and the cause of each

- **Every failure that called a revision.** Among the runs of one program from one start, 0.43.3 let one run stand for the
  start: the run that called the session, and of several the last. Two checks of a Curator can make the same frozen
  program fail from the same start, and then the earlier failure reached no workspace, although the host had put both on
  record as reasons for the revision; what went back to the Curator read both counterexamples against the later run.
  Every run that called a session is now handed (`FiveCore.five_handed`): the first from a start under the start's name,
  each further one under that name with its number, each with its own record, its own verdicts and a line of
  `feedback.md` that says what it is. One run of the revision from the start is the retest for all of them, and each
  counterexample is told with its own failing run (`late_tested`, `verification/original_program.md`, which names a
  section by its check where a start has several).
- **A retest of an open question.** A proposal that tests an open question again uses no question of the task, so the
  number of questions is what it was before it. The mark by which the host knows that the trials of a proposal are read
  compares that number, and it still held: the runs of a retest stayed unread among the runs the Actor had not seen, and
  the fixed rule opens the Actor on such runs, whether they show a sign or not. A clean retest therefore called the Actor.
  The trials of a retest are now read like those of any proposal. Beside it: a question that is still open may be tested
  again once also when no question of the task is left, and the session opened for it is told so and may propose that
  retest or stop (`Core.next_step`, `cycle_five.QUESTION_NUMBER_NONE_LEFT`); a retest is named after its question
  (`q2-retest`), belongs to it, and cannot itself be tested again, also when it ends before any run or fails before the
  behaviour again (`FiveCore.retestable`; 0.43.3 offered such a retest for a retest of its own). A question is answered
  by a run when a trial of it has a valid run; one whose attempts all left records that are not valid keeps their cost
  and is counted as asked with no valid trial (`FiveCore.question_counts`). A run of a revision from a start carries the
  program it revises and the failures from that start that called for it, and is counted as a retest of a revision, not
  as a trial. The two runs of a pair stay with the program the pair was frozen with; what a revision did from the pair's
  scenes is told for that revision (`FiveCore.pairs_revised_read`): where the revision was rerun from both scenes, which
  the rule for a revision's retests already asks, the rerun from the control scene is the control of the revised
  comparison and keeps its label; where it has no valid run from one of them the comparison is `unanswered`, and no run
  is added to complete it.
- **A call through another name.** Whether a function of the library ran, and what a program takes from the library, were
  read from the calls a reading of the source finds by the function's name. `check = f` and then `check(x)` is no such
  call. A copy that ran the function that way was told as never running it, as confirmed non-execution; and a program
  that reached a function that way was taken to depend on nothing, so a start it had completed stayed eligible after the
  function was withdrawn, although the program then fails. Neither reading rests on found calls any more. Whether an
  entry ran is read from the host's own record of the run's calls (below); a run made before that record existed shows a
  function by a tool call made with it on the call stack and by nothing else, so without one it is `undetermined`. What
  a program may take is every name of the package that its source or its declaration holds, however it uses it
  (`library.may_take`); a function the host recorded an entry into in a run counts as well.
- **A reading of an earlier copy.** What a Curator says of the caller of an entry was kept by task. After the one repair
  of a round, a copy is adapted anew and run again, and the round closes without another return: the reading made of the
  earlier copy was told beside the runs of the new one. A reading is now kept with the copy that was read, the run it
  was read in and the session that read it (`pilot_after_curation`, `pilot_settle`, `cycle_five.use_lines`). The library
  tells it as a reading of an earlier copy that was adapted anew afterwards, and says of the copy whose runs it tells
  what those runs establish and that no reading of its caller was made.

### The two changes of this version

- **The quality feedback on record, for a session that adapts a copy.** For each run it is handed, whether the task was
  completed and the evaluator's word for each principle as it is on record for that run, whichever cycle recorded it; a
  verdict that is not on record is told as `unassessed` (`quality_feedback.adapter_text`, written by `actor_prepare`).
  The runs are the ones the session was handed before; nothing but the words is told.
- **Calls into the functions of the library, recorded by the host.** `friday_agent.isolation.watch` runs in the worker
  beside the program, on the interpreter's own monitoring interface: the interpreter tells it when the code of a watched
  function starts, returns or is left by an exception. Nothing of the program is wrapped, replaced or renamed, no frame
  is added to its stack and nothing is handed to it. What is watched is given by the host as the name and the line of
  every function the files of the package define (`shared_calls.targets`): a function is known by its code, so a
  function of the same name that a program defines itself is not watched. Each event goes to the host at once, so an
  entry is on record before the function returns, whether or not it returns; a returned value is told when it is plain
  data that can be read without calling code of the program, and otherwise only its type is. The host stamps each row
  with the number of tool calls it had served and the step of the planner that was open, and keeps the rows beside its
  summary of the run (`shared_calls.jsonl`), outside the public record. A run asks for it (`--record-shared-calls`); every
  run of a cycle of the fifth version does, and a cycle of an earlier version does not. A session of the Curator is given
  the calls of the runs it is given (`shared_calls.md`) and states three things apart in a return: whether an entry ran
  is the host's record; what part its return had in a decision of the caller it reads from the code of one copy and the
  path of one run, which it names; and whether an observation independent of the program's own check supports what the
  entry judged. The library tells a later task's Actor the three as what they are; whether a run completed the task is
  told apart, and a reading that stays `undetermined` closes nothing and stops nothing. The status of an entry follows
  the record as well: a function that calls no tool is `supported` once a run on record entered its code.

### What the checks show, and what they do not

Whole suite: 5227 passed (2026-12-06 06:24 CST, on the working tree, which the frozen copy matches file for file; twenty tests
more than 0.43.3). Ruff clean. The CPU acceptance (`accept440.py`, host side) walks eleven fixtures, every step of the host by
the normal driver, one process for each, on scratch run roots with scratch copies of the ledger and stand-ins for model
sessions and episodes: on the frozen copy (`~/friday-runs/run-trees/framework-0.44.0`, ended 2026-12-06 06:42:08 CST) 68 checks
of the findings, the changes and the account, 0 failed, 287 steps by the driver (46 of the sequence, 241 of a cycle); on the
working tree before it was frozen, the same 68 checks, 0 failed. Where a walk needs the host's record of a run's calls, the
record is made by the framework's own watch on the source the run's session froze; nothing of it is written by hand. The
record itself is tried by running programs through the host's own entry for an episode, in the sandboxed worker and under
the planner, on the framework's stand-in simulator (`calls440.py`): controlled callers of one function that calls no tool,
and three fixtures run with the record off and on, whose planner rows, tool calls, control steps and public record are the
same row for row, as are the host's evaluation, validity, sealed record and bundle. The same eleven walks on the frozen copy
of 0.43.3 are the record of what that version did. The walks of the review before (`regress433.py`: `accept433.py` with
thirteen expectations told as 0.44.0 has them by design, each named in its head, and with the record of calls every run of
0.44.0 carries) pass on the frozen copy: 71 checks, 0 failed, 394 steps (ended 06:38:20 CST).

Not shown by any of this: how a real Curator reads these records and what it then says; what the record holds for a
real program on the real simulator, and what it costs in wall clock there. The record of calls is given to the Curator
and to no other role: whether an Actor that repairs or adapts a program should see the record of its own program's runs
is a question of who may see which evidence and is left to the user. A claim of scope about a function, which a
registration may add and a sequence does not, still reads a record without a tool call as one in which the function did
not run; it is left as it was. The fourth version has the same mark for the trials of a retest and is left as it was;
none of the thirteen cycles on record made a retest, so no result on record rests on it.

## Each conclusion with what supports it, every run with where it comes from, 2026-12-06 (framework 0.45.0, uncommitted)

The user's instruction of 2026-12-06 (PROJECT.md D115; in `docs/agents/agent-b.md`, B-0193; the operator's clock read
14:46 CST when the work began). Four findings about 0.44.0, to be investigated independently: "Treat our examples as
hypotheses. Establish the intended behavior from the registered protocol, then follow the normal driver far enough to inspect
what the relevant role receives and what the host actually does. If our interpretation is wrong, show us the evidence and keep
the existing behavior. If you confirm a discrepancy, choose the repair." And one change decided for this version. Each finding
was first walked on the frozen copy of 0.44.0 through the normal driver, to the file a role reads or the entry the library
keeps; what that copy did is on the host side with the walks. No cycle had been registered with the fifth version, so 0.45.0
amends it in place again: the frozen copies of 0.43.0 to 0.44.0 stay as they were, and every text of the first four versions is
what it was. No scoring, no evaluator, no verdict and no rule by which a candidate is verified changed. No session was opened
and no episode of the simulator was run.

### The four findings, and the cause of each

- **A reading with the caller, the code and the run it was made of.** 0.44.0 kept what a Curator read of a caller with the copy
  it was made of, and with nothing of the entry's code. A return that revises the code of the candidate (the one repair of a
  round by a change of the shared code) names no copy in the hand-over the host has just taken, so the reading was put on
  record with no copy; at the close of the round the copy "that ran last" was none either, the two compared equal, and the
  reading was told as one of the runs of the revised code. A reading is now kept with the copy the run it names was of (read
  from that run), with the identity of the entry's code in the package that run ran with, and with the run and its start
  (`pilot_after_curation`). At the close it is a reading of the runs that are told only when both the caller and the code are
  the ones those runs are of (`pilot_settle`); otherwise it is told as a reading of what ran then, with why, and of what runs
  now the two things a reading states are `undetermined` (`cycle_five.use_lines`). The Curator's text names the copy, the
  version and the run by its ID and its start; an Actor's names the copy and the version and says that the reading is of one run
  of them (the host's names of the runs and the starts of another task stay out of an Actor's workspace).
  An outcome a return stated before the one repair of its round is told as stated before it (`frontier.md`).
- **The identity of code, through a name a statement binds.** A function was part of an entry's identity when a function already
  reached read its name. A helper that an entry reaches through a name its file binds at the top level (`counting = helper`, a
  table of functions) was not: a revision that changed the helper alone left the identity as it was, and the library told the
  entry as depending on nothing. With `bound_names` (`library.identity_rule`), which the driver enters for a cycle of the fifth
  version, a function that a counted statement names is reached as well, and what it reaches with it. The language a program
  is written in has no other way to a function than a name (no `getattr`, `globals`, `eval` or `exec`, no class, no name that
  begins with an underscore: the upstream executor's own validation). An addition the entry does not name leaves its identity
  as it was, by the rule `named` a sequence registers. Earlier versions tell an identity as they always did.
- **Every run of a task's own program that reached an entry, and where each run comes from.** The frontier's record of what a
  task's own program did with an entry took the kinds of run of the fourth version: the first start, a trial, the retest of a
  revision. The fifth version's run from the ordinary start the host drew is of another kind and was left out, although the
  host's record of its calls showed the entry; so was the program's own side of a check. In a cycle of the fifth version every
  valid run of a frozen version of the task's own program with the published library counts, whatever it was made for
  (`frontier_uses`). And each run is recorded with where it comes from, read from the record of the session that wrote what ran
  (`FiveCore.run_origin`, `program_origin`): the task, the start (the development start behind a trial that runs from one as it
  is), what the run was made for, the frozen program (a task's own, or a copy a session adapted to a candidate, with the
  candidate and the program it was copied from) and the version of the library. `frontier.md` tells three kinds of run apart:
  the records a candidate was put forward from, the runs of its verification, and the runs of a later task's own program. A run
  has one ID and is told once wherever it is cited. `shared_calls.md` named a run of a copy as such only while the copy was
  among the copies of the round that was open; it now reads what ran from the session's own record, in every cycle.
- **A retest of the same revision from the same scene.** What a revision did from the scenes of a pair was read from runs made
  under the pair's own names for its scenes. A retest of the revision from the same development start, made under that start's
  name, began from the same scene and was not recognised; the comparison was told as lacking its control. A run of the same
  frozen revision with the same library that began from the same scene (`FiveCore.scene_key`: a development start as it is, or
  the scene the host made, which no development start is) is now read in the place of a run under the pair's name, under its
  own ID, as the Actor's retest it is. Nothing is scheduled for it. The record of a retest's pair said that it counts as a
  question of the task, beside the record of its question, which said that it does not; the driver had charged none, and both
  say so now (`pair_freeze`).
- **What counts as evidence that a function ran.** An entry that the count at the end of a run holds was read as `not_executed`
  when the row of the entry itself had not reached the record (the host dropped the row of an entry into a function with a name
  of more than eighty characters). It is `observed`, with the return told as not on record (`shared_calls.of_function`,
  `run_lines`), and the host takes the row of an entry into a function it asked for whatever the length of its name
  (`broker._shared_row`). Where a registration lets a claim of scope be about a function (`function_scopes`; a sequence does not
  carry it), the claim was read from the tool calls alone: a run without a record of its calls supported the claim that a
  function did not run. It is read by three states now (`learning_cycle.function_evidence_of`), and a record that shows neither
  way supports no claim. An entry of the catalog with no step of the planner is `not_executed` only where the host watched the
  functions it names through the whole run.

### The change of this version

- **The calls of its runs, for a session of the Actor that repairs or adapts.** For the runs it is handed anyway, each under the
  name it has in the workspace: the frozen program and the version of the library that ran, every entry into a function of the
  library, the function of the program that made the call with its line in the file, where in the run, and what came back; where
  only the entry is known, the line says so (`shared_calls.actor_text`, `FiveCore.actor_calls_text`, `shared_calls.md`). The
  record was made beside the program while it ran and gave it nothing; the session reads it afterwards. A session that prepares
  a task that has not run is handed no run and no such file.

### What the checks show, and what they do not

The whole suite: 5240 passed on these files (2026-12-06 16:50 CST; thirteen tests more than 0.44.0), ruff clean. The focused
acceptance (`accept450.py`, on the host side) takes ten walks through the normal driver, one process for each step, with
stand-ins for the model sessions and for the episodes; the host's record of the calls of a stand-in run is made by the
framework's own watch on the source that run's session froze, and taken row by row as the host takes it. Each finding was first
observed on the frozen copy of 0.44.0 in the same walks (301 steps of the driver), and a check that speaks of 0.44.0 reads that
record. On the frozen copy of 0.45.0 (snapshot `framework-0.45.0-origins-on-record`, frozen 2026-12-06 16:51:26 CST): 68 checks,
0 failed, 299 steps of the driver (16:51 to 17:06 CST); the same on the working tree before the freeze. What they establish, in
the files a role reads and in what the library keeps: after a revision of a candidate's code the next task's Actor reads the
earlier reading as one of the earlier code, and nothing of the revised code but what its own runs show; a helper reached
through a name the file binds is part of the entry's identity, and an addition the entry does not name leaves its evidence as
it was; the frontier a later Curator is handed lists every run of a task's own program that reached an entry, each with where
it comes from, and a copy adapted to a candidate is told as that in every later hand-over; a retest of the same revision from
the same scene is read as the revised control under its own ID, a scene with a thing placed is no development start, no run is
added, and the counts of the task's questions are what they were; an entry the count at the end holds is `observed`, and a
record that shows neither way supports no claim; an Actor that repairs or adapts is handed the calls of its handed runs under
its own names, and a fresh Actor none; the first Actor of a sequence that starts from the empty library is handed the public
tools and the neutral skeleton, and no file of its workspace defines or calls one of the forty-two helpers of the common
package. Controlled programs through the host's own entry for an episode (`calls450.py`: the sandboxed worker and the planner on
the framework's stand-in simulator) show an entry that returns, one that is left by an exception, one whose value is not
recorded and one into a function with a long name each as `observed`, a function the program defines again and a function
nothing calls as `not_executed`, and the same frozen fixture with the record off and on with the same planner rows, tool calls,
control steps, public record and host evaluation. The acceptances before were run again on the frozen copy as regressions, with
the expectations that change by design named at the head of each: that of 0.44.0, 68 checks, 0 failed, 287 steps (17:06 to
17:13 CST; four expectations told anew); that of 0.43.3, 71 checks, 0 failed, 394 steps (16:51 to 17:00 CST; four more).

Not shown by any of this: how a real Curator or a real Actor reads these texts; what the records hold for a real program on the
real simulator. Two things were left as they are and are the user's to decide. A revision is rerun from the scene of a trial
and, where that scene is a development start the revision is rerun from anyway, from that start as well: two runs from one
scene, which one run could serve; changing it changes which episodes run. And the counts of runs that reached an entry in the
three-task pilot on record were made by the rule of the fourth version, which leaves out the program's side of a check; they
were not recounted.

## A run from a case of the catalog, under the name the host registered it under, 2026-12-07 (framework 0.45.1, uncommitted)

One fault of the host, found by the first cycle registered with the fifth version when it reached the Curator's checks with the
real launcher (the three-task pilot of round 39, first task; PROJECT.md D116; `docs/agents/agent-b.md` B-0195). The user decided
on 2026-12-07 01:12 CST, asked with three options, to adopt the correction as 0.45.1 in the middle of the pilot ("Adopt fix as
0.45.1"): the tested candidate is frozen beside 0.45.0, an addendum of each registration names the new digest of the host's
logic, and what ran on 0.45.0 stays as it was recorded.

- **The fault.** A scene the host makes for a pair is registered as a case when it is set up, before its look is taken, under
  the name the Proposer's session gave the trial (`trials_schedule`); the catalog a Curator reads names it as the trial it was
  run as (`d01`). The runs of the trial itself and the retests of a revision from its scene are planned under the registered
  name. `checks_plan` planned a run of a Curator's check under the catalog's name, which the host's registry of cases does not
  hold for such a scene, and the launcher refused the run before any reset (`no_development_episode_is_planned`). Nothing ran
  and nothing was counted. Every other case is registered under the name the catalog gives it, so no cycle of an earlier
  version of the harness can meet this. The CPU acceptances of 0.43.0 to 0.45.0 wrote their runs with a stand-in that does not
  ask the registry, which is why none of them showed it.
- **The correction.** `Core.registered_case` gives the name a case of the catalog is registered under. A run from a case of the
  catalog is planned, launched and kept on record under that name, with the catalog's name beside it (`handed_case`), in the
  plan of a check (`checks_plan`), of the recheck of a revised candidate (`recheck_plan`), of the retest of a repaired copy
  (`retest_plan`), and for a trial that names a case of the catalog. The Curator is told the case by the name it asked with
  (`check_run_told`). The scene a run began from is so one key for the trial's runs and for the runs of a check from it
  (`FiveCore.scene_key` reads the registered name). `checks_replan` is a step of the driver, under its guard: a run of a check
  that is due, was planned under a name the registry does not hold and has left no record is planned again under the registered
  name; its own name, its arm, its check and its frozen bundle stay, and the record of the cycle takes one line
  (`check_runs_replanned`). It changes nothing where there is nothing of this kind.
- **What did not change.** No text of any role, no tool, no scoring, no evaluator, no verdict, no rule by which a candidate is
  verified, and nothing an episode runs. Which runs a check asks for is what it was.

Checks, all on the CPU, with no model session and no episode: seven unit tests of the rule on a stand-in host
(`tests/unit/test_registered_case.py`; on the sources of 0.45.0 six fail and one passes); the whole suite, 5246 passed and 1
skipped (2026-12-07 00:32 CST; the skipped test asks for the client on the path and passes with it, as it did in the runs of
0.45.0), ruff clean; the CPU acceptance of 0.45.0 run again unchanged on these files, 68 checks, 0 failed (00:42 CST); on a
scratch copy of the state of the pilot's first cycle, `checks_replan` plans the two refused runs again and leaves the four
others, and the real launcher, asked without launching, accepts each of the six lines that `batch` then writes (asked with the
catalog's name it refuses, as it did). Not shown by any of this: a recheck or a retest from such a scene with the real
launcher, which no cycle has reached yet. One thing is left as it is: a run of a check from a trial that runs a development
start unchanged is kept under the trial's own case, so its scene is told by that case and not by the start behind it; the
trial's own runs name the start.

## A scene the host made in an earlier task, under the name it was registered with, 2026-12-07 (framework 0.45.2, uncommitted)

The correction of 0.45.1 was not complete, and the third task of the same pilot found it (round 39, PROJECT.md D116;
`docs/agents/agent-b.md` B-0200). The user decided on 2026-12-07 16:05 CST, asked with three options, to adopt the correction as
0.45.2 in the middle of the pilot ("Adopt fix as 0.45.2"): the tested candidate is frozen beside 0.45.1, an addendum of the
sequence's registration and of the open cycle's names the new digest of the host's logic, and what ran on 0.45.1 stays as it was
recorded.

- **The fault.** The catalog of a later cycle of a sequence lists a scene the host made in an earlier cycle as a case of the
  earlier task, under the neutral name of its trial (`d01`). The host registered that scene under the name the Proposer's
  session gave it, and every run from it is on record under that name with the catalog's name beside it. 0.45.1 took the
  registered name from the trials of the cycle that runs (`Core.registered_case`, `task == self.task`), so for a case of another
  task it returned the catalog's name. Two things followed. A check of the third cycle that named such a case (a trial the
  Proposer designed for the Curator's one request) was planned under the catalog's name, and the launcher refused both runs
  before any reset (`d01 is not a registered case of p39a-0110-a1`); nothing ran and nothing was counted. And `Core.catalog`
  compared the registered name with its own and listed no run of such a case, so the Curators of the second and third cycles
  were told of each such scene "No run on record. Not eligible", whatever was on record from it. For the first task's scene
  that was false by the registered rule (the frozen program had completed it with both principles met), and the third
  cycle's Curator spent its one request to the Proposer to reach a scene it could have named to the evaluator.
- **The correction.** `Core.registered_case` returns, for a case of another task, the name the runs on record from it were
  launched under: the runs of that task that carry the catalog's name beside them and the catalog's label of cases. Where no
  such run is on record, or the runs do not agree, it returns the catalog's name as before. `Core.catalog` lists those runs
  under the catalog's case. The neutral names of trials are the same in every cycle, so the catalog's name beside a run of
  another task may be the name of a trial of the cycle that runs: such a run is told with the words the catalog has for its
  own case (`Core.run_scene`, used by `runs_take`), and `FiveCore.scene_key` reads a trial of the cycle for a run of its own
  task only. `checks_replan`, the step of 0.45.1, plans the refused runs again by the corrected rule.
- **What did not change.** No text of any role's guidance, no tool, no scoring, no evaluator, no verdict, no rule by which a
  candidate is verified, and nothing an episode runs. Nothing changes for a run of the cycle's own task or for a case
  registered under the catalog's name. What does change for a role: a Curator of a later cycle is now told what the records
  hold of the cases of an earlier task (the runs on record from them, and whether each is eligible by the registered rule).

Checks, all on the CPU, with no model session and no episode (`~/friday-runs/agent-b-checks/2026-12-07b-earlier-scene-0452/`): six
unit tests more (`tests/unit/test_registered_case.py`, a later cycle of a sequence on a stand-in host;
`tests/unit/test_cycle_five_host.py`, the scene key of a run of an earlier task); the whole suite, 5253 passed (2026-12-07 15:01
to 15:08 CST), ruff clean on the changed files; the CPU acceptance of 0.45.0 run again unchanged on these files, 68 checks, 0
failed (14:54 to 15:10 CST); the driver's own class replayed on the real third cycle with its cycle directory a scratch copy:
with the frozen 0.45.1 tree the fault is reproduced, with these files `checks_replan` plans the two refused runs again under the
registered name and changes nothing else of them, the catalog lists the runs of the two earlier scenes, and the lines `batch`
writes name the registered case; the real launcher, asked without launching, accepts both arms from the registered name and
refuses the catalog's; and the take of the two runs simulated on a scratch stand-in of the run root. None of this wrote the real
cycle or the real cache of exports. Not shown by any of it: a recheck or a retest from a scene of an earlier task with the real
launcher. Left as it is: a native control of an earlier task (a trial that ran a development start unchanged) is kept under the
trial's own case, so its scene is told by that case and not by the start behind it. Also noted and not changed here: a
Curator's materials do not list the built-in names a program has, and the static check that finds a name the library reads and
no program has refuses the Actor's hand-over and names `program.py`.

**Dated note, 2026-12-07 (the commits of 0.41.0 to 0.45.2).** The eighteen frozen versions from 0.41.0 to 0.45.2 were committed
locally on 2026-12-07 at the user's word, one commit for each version, each with `friday_agent/{src,tests,configs,pyproject.toml}`
file for file from its own host-side snapshot (the snapshot checked against its digests, the committed files checked against the
same list) and the whole suite run again on the committed tree. The user asked for the three versions of the pilot of round 39
and its records (2026-12-07, PROJECT.md D117, item 3: "Commit frameworks `0.45.0`, `0.45.1`, and `0.45.2` from their respective
frozen snapshots. Then commit records `B-0194` through `B-0201` and the corresponding `PROJECT.md` updates separately. Keep the
commits local and scoped to this pilot."). The last commit was framework 0.40.1, which the operator's close-out report had not
said, so the user was asked how to treat the fifteen frozen versions in between and chose to have each committed from its own
snapshot first ("Full history", 22:14 CST). The titles above keep the word "uncommitted" as they were written. This file is
committed as it stands with 0.45.2, because its states between 0.40.1 and 0.45.2 were not kept. The second version of the
neutral materials (`materials/neutral-2`) is committed with 0.42.0, the version that introduced it, from that version's
read-only run tree, which holds it file for file as every later run tree and the working tree do.

## A library checked for compatibility before it is taken, and a check that cites a run on record, 2026-12-07 (framework 0.46.0, uncommitted)

The first sequence that ran with the fifth version of the cycle's harness (round 39, PROJECT.md D116) closed with two things for the
host to change, and the user asked for both in a new version (2026-12-07, PROJECT.md D117): "Check shared-library compatibility before
publication. Enable `isinstance` in the restricted runtime used by Actor programs and shared library code. Give the Curator an accurate
account of the available interfaces and built-ins before it writes code. At hand-over, check the entire candidate package under the same
compatibility rules a downstream Actor faces. If a dependency is unavailable, tell the Curator which library function references which
missing name, so it can correct the code at its source. Keep compatibility and behavioral verification separate." And: "Let a Curator
replacement check cite an eligible original run. When planning the original side of a matched check, use the existing scene registration
and frozen run records. If they establish the match, cite the old run ID and run the adapted copy as planned. Preserve the original run's
role label and provenance, and count the episode and its cost once. If the records are missing, ambiguous, or inconsistent on a condition
that matters, rerun the original arm." The diagnosis was checked on the frozen copies and on the archived runs before anything was
changed.

**What was found.**

- *The name of the library that no program had.* A candidate of the third task read `isinstance`. The frozen host computed that
  open name when the candidate was handed over (`skill_package.check_package`, `open_names`) and the check of a Curator's package
  did not read it (`shared_round.package_refusals`). The Curator's workspace held no `api.md` and no other text that says which names
  a program has, although its guide refers to `api.md` five times; the text an Actor is given names `isinstance` first among the names
  that are not given. Section 12 of the guide said that a function the package calls and does not define has to be defined by every
  task. So the two sessions that adapted a copy of a part to the candidate were refused for a name of the library, in words about
  their own `program.py`, and each defined a stand-in. No version of that library reads another open name.
- *Why 0.45.1 resolved a scene within its own cycle and not across cycles.* The registration of a later cycle listed a scene the
  host had made in an earlier cycle under the neutral name of its trial, with the label of its cases and the words of its scene, and
  left the name the host had registered the scene under in the record of the earlier cycle (`sequence.cycle_registration`). 0.45.1
  took the registered name from the trials of the cycle that runs, so for a case of another task it had nothing to read and gave the
  catalog's name back: the launcher, which reads the host's registry of cases, refused it, and the list of cases compared that name
  with the runs on record and told the Curator that nothing had run from the scene. 0.45.2 found the name again from the runs the
  later cycle carries, which holds only while such runs are on record. It still listed a development start and the control of a pair
  that runs that start as it is as two cases with different runs.
- *The repeated originals.* Seven of the ten original sides the three cycles ran for a check repeated a run that was on record: the
  same bundle, the same plan field for field, the same state of the simulator after the reset, the same end. The other three had no
  such run: the original of a request from a scene that was made for it, and the two runs of the first task's program with a later
  version of the library, whose bundle is another although the program's text and the scene are the same.

**What changed.**

- *`isinstance` is given to every source* (`isolation.loading.ADDED_NAMES`). Upstream's executor is not changed and nothing of
  ASPIRE is written: `isolation.loading.Executor` is upstream's executor whose namespace of public tools also holds the added name,
  so a call of it is no tool call and leaves no row in a record. The worker runs a program with it, a monitor is loaded with it, the
  check of a source and the text a role is given of the language (`api.language_documentation`) are made from the same list
  (`executor_names`). This is a property of the framework and not a term of a registration: a bundle frozen under an earlier
  framework runs from the tree of that framework, as before, and is not given the name.
- *The term `library_compatibility: true`* (`friday_agent.compatibility`; a sequence passes it to the cycles it registers). A Curator
  is given `api.md`, the text a session that prepares the task is given of what every program has, and its task names it; section 12
  of its guide tells the rule. When it hands over a package, the host reads the whole package by itself, by the rule the program of
  a task is checked by (`compatibility.missing_names`): a function that reads a name the package does not define and no program is
  given is refused before anything runs, with the function, the name and the line, beside whatever else the hand-over is refused
  for, and the correction is made in the package. The check a program is put to is also made itself, on the package loaded with a
  program that defines nothing (`compatibility.program_check`), and its word is kept beside the reading by function, so that the two
  cannot say different things unnoticed. The package is read once more before it is offered as a version. The check is
  kept on the cycle's record (`compatibility_checked`), with the version of each entry on the frontier and with the released
  version, apart from the evidence of an entry; `library_scope.md` and `frontier.md` tell an entry whose package passed it as
  compatible, and one that no run has checked as compatible with its behaviour unverified. A name the shared code leaves to every
  task is no longer taken: the sentence of the guide that allowed it is replaced in the copy a Curator is given.
- *The value `matched_runs: "cited"`* (`friday_agent.cited_runs`). The copy's side of a check is run as planned. For the original
  side the host decides from records alone whether a run on record is the run the check would make
  (`Curation.original_on_record`): it asks the launcher, without launching, for the plan of the run, and reads every valid run of the
  task the cycle holds. A run is cited when it ran the bundle the arm is frozen with; when the plan it ran agrees with the planned
  one in every field (the suite and the task, the mode of the reset, the seed, each file of the scene by its digest, the budgets, the
  planner and how its motions are sent, the policy and the bounds of the search), names and places of files apart; when the case it
  is kept under is registered as the same start; when it is a valid development run from a case registered for development, scored
  under the same registered rules for its task; and when its evaluation, its public record and a complete record of its calls into
  the library are on the host. Several such runs have to agree on the outcome; the one under the name the check names is taken
  first, then the newest. Everything else leaves the original side to be run, and each decision is on the cycle's record with its
  reason (`original_side_decided`). A cited run stays among the development records of its task with the label it was made with, is
  told to the Curator as cited with what it was made as, and adds no run to the record; what is kept names the version of the host
  that cites and the framework that executed. With `"made_anew"` both sides are run, and without the term a valid run of that side
  from that case answers, as before.
- *One resolver for a case.* `Core.registered_start` resolves a case of the catalog within its task and its collection of cases
  (`Core.registered_case`) and reads the start from the host's registry as the launcher does (`skill_round.case_start`). A
  registration this version writes keeps the registered name of a scene of an earlier task (`registered_as`); a registration of an
  earlier version is resolved from the runs on record, as in 0.45.2, and then from the registry itself. With the value `"cited"` the
  list of cases gives a case the runs from its registered start, under whatever name each was launched, and tells two names of one
  start as one.
- *What did not change.* No scoring, no evaluator, no verdict, no rule by which a candidate is verified, and no text of a role in a
  cycle whose registration names neither term, but for the one name the language now has. The pilot of round 39 stays as it was
  recorded: its registered term was that both sides are made anew, its seven repeats stay in its counts, and the rule applies to
  cycles registered with it.

Checks, all on the CPU, with no model session, no episode of the benchmark's simulator and no service
(`~/friday-runs/agent-b-checks/2026-12-07c-compat-reuse-0460/`): thirty-eight unit tests more (`tests/unit/test_compatibility.py`,
`tests/unit/test_cited_runs.py`, two in `tests/unit/test_language.py`); the whole suite, 5291 passed (2026-12-07 23:32 to 23:39 CST),
ruff clean on the changed files; the CPU acceptance of 0.45.0 run again unchanged on these files, 68 checks, 0 failed, 299 steps by the
driver (23:32 to 23:48 CST); and the CPU acceptance of this version, 57 checks, 0 failed (2026-12-07 23:57 to 2026-12-08 00:06 CST; a
first run showed one failure, in the operator's own comparison of two manifests, which held the same files with the same digests in
another order). That acceptance is: two walks through the normal driver on scratch roots, one with the two terms and one without them;
the frozen L3 function `support_room_after` in an episode on the framework's stand-in simulator, run by the host's own entry in the
sandboxed worker, with every form of its argument that its own comment names, and the same on the frozen copy of 0.45.2, which refuses
the bundle and fails at the type test; the released versions of that library and a scratch copy of L3 with a name nothing gives put to
the check; the archived records of the three cycles of round 39 read by the rule that cites, from scratch copies of their cycle
directories, with the launcher asked without launching; and one scene followed through the list of cases, the launcher and the lookup
of runs on the frozen copies of 0.45.1 and 0.45.2 and on these files. None of it wrote the run root: a manifest of the pilot's records
made before and after holds the same files with the same digests. What the checks found of the pilot's runs is on the host side and in
the report to the user. Not shown by any of it: a cycle with the two terms run by model sessions and real episodes; a Curator that is
refused for a name and corrects it; a run of an earlier cycle cited by a later one with the real launcher. Left as it is: the words of
an Actor's refusal for a missing name, which speak of `program.py`; a rule of the check of a program that is not about names is not
newly covered by the check of a package; a check that names two cases of one start runs the copy from that start twice.

**Dated note, 2026-12-08 (the frozen copy).** The sources, tests and configuration were copied to the host-side snapshot
`framework-0.46.0-compatible-cited` and to a read-only run tree (00:06:31 CST), after the checks above and with the tree as they ran
on it. No experiment is registered with this version, and the operator's environment still names the run tree of 0.45.2: nothing runs
from this one before the user says so. Not committed: the user has not asked for a commit of it.

**Dated note, 2026-12-08 (the commit, and the rule of what shared code may depend on).** The user read the report of this version and
answered (2026-12-08, read 00:55 CST, PROJECT.md D119): "Commit framework 0.46.0 and its accompanying records locally, including
B-0202, B-0203 and the corresponding PROJECT.md updates." The version is committed locally as the earlier ones were:
`friday_agent/{src,tests,configs,pyproject.toml}` file for file from its host-side snapshot (the snapshot checked against its digests,
the working tree and the committed files checked against the same list), with this file as it stands. The title above keeps the word
"uncommitted" as it was written. In the same message the user took the rule the term `library_compatibility` brings: "Adopt the new
dependency rule. A shared function may use the documented runtime API, helpers provided by the library, and inputs explicitly supplied
by its caller. I agree to remove the convention that each task is expected to define a helper under a particular name." And of the two
records: "Please record compatibility and behavioral evidence separately. A compatible candidate can enter the frontier with its
behavior marked unverified, so a later Actor can decide whether to try it." Both are what this version does under the term, and
nothing of it was changed for the commit.

## An Actor's own file is no leak of a proposal that quotes it, 2026-12-08 (framework 0.46.1, uncommitted)

One fault of the host, found by the first task of the three-task loop of round 40 when it reached the Actor's revision after the
Proposer's trials (PROJECT.md D119 and D120; `docs/agents/agent-b.md` B-0208). The user decided on 2026-12-08 (read 10:42 CST),
asked with four options, to adopt the correction as 0.46.1 in the middle of the loop ("Adopt fix as 0.46.1 (Recommended)"): the
tested candidate is frozen beside 0.46.0, an addendum of each registration names the new digest of the host's logic, and what ran
on 0.46.0 stays as it was recorded.

- **The fault.** Before a session of the Actor starts, `Core.stop_on_leaks` searches its workspace for the words of the other
  roles: the question, the explanations, the expectations, the reason and the trial names of every proposal of the cycle
  (`learning_cycle.proposal_words`), and why another role asked about quality. A text is found wherever it stands, in any
  file. Since 0.43.1 a Proposer of the fifth version is given the frozen program of the task with its declaration and its
  expectations. One Proposer session put a question the Actor had written in its own `expectations.json` into its proposal,
  word for word, among the questions no scene could ask. The Actor's revision after the trials of the next proposal is given
  the files of its own program (`previous/`); the search found the sentence in `previous/expectations.json`, removed the
  workspace and refused the preparation (`launch_refused`). It would have refused every time: both texts are on record. Nothing
  ran and nothing was counted, and the state of the cycle did not change. No earlier cycle met this: a text is found only when
  a whole field of a proposal stands in a file of the workspace, and no Proposer had copied a whole sentence of an Actor's
  before.
- **The correction.** The words of another role are looked for in every file of an Actor's workspace but a copy, to the byte,
  of a file the Actor handed over itself: `Core.handed_over_by_the_actor` gives the SHA-256 of every file the Actor's sessions
  of the cycle handed over and of the files of the part the session is opened for (which may be of an earlier cycle), and
  `learning_cycle.leaks` takes them as `but`. Such a file was written before the proposal and tells the Actor nothing it did
  not write. The exemption is by file, not by text: the same sentence in a file the host writes, or in a file that differs
  from the Actor's by one byte, is found as before, and so is the name of every file. What is sealed, and what a registration
  keeps from every Actor's workspace, is looked for in every file, the Actor's own included (`forbidden`); only the words of
  other roles go the new way (`others`, `own`). A caller that names no file of the role is answered as before.
- **What did not change.** No text of any role, no tool, no scoring, no evaluator, no verdict, no rule by which a candidate is
  verified, and nothing an episode runs. The search of a Proposer's or a Curator's workspace is what it was.

Checks, all on the CPU, with no model session and no episode: two unit tests (`tests/unit/test_learning_cycle.py`,
`tests/unit/test_cycle_host.py`: the copy is passed, the same words elsewhere and a changed copy are found, a sealed word in the
copy is found, the name is looked at); the whole suite in a clean environment, 5292 passed and 1 skipped (2026-12-08 06:24:46 to
06:31:30 CST; the skipped test asks for the client on the path and passes with it), ruff clean on the changed files; the files of
the refused case read without writing the run root: as 0.46.0 reads them the one hit the driver refused for, by this version
none, and the same sentence in a file of the host is found; and a rehearsal of the refused step on a scratch copy of the records
it reads (copies only, no link into the run root), by the operator's own launcher with the run root, the ledger and the
configuration directory overridden: the frozen 0.46.0 gives the refusal of the real root word for word, this tree with a scratch
addendum prepares the session, and the real run root was not written. Not run: the CPU acceptance walks of 0.45.0 and 0.46.0.
Their fixtures link the public record of a look-only reset of 2026-11-28, which is no longer in the run root's public directory
(it is in the trajectory archive, `docs/trajectory-archive/episodes-2026-11-30.csv`); the parts of that chain that need no walk
passed on this tree. The user was told so when asked. One thing is left as it is: the reasons of quality requests are searched
for in a Proposer's and a Curator's workspace in every file, so a role's own sentence that another role repeated word for word in
such a reason could be taken for a leak there; no cycle has met it.

**Dated note, 2026-12-08 (the frozen copy, and the loop).** The sources, tests and configuration were copied to the host-side
snapshot `framework-0.46.1-own-words` and to a read-only run tree (10:43:18 CST), with the tree as the checks ran on it. The
operator's environment of round 40 names that run tree from then on; an arm frozen under 0.46.0 runs from the tree of 0.46.0, as
the operator's episode launcher has done since round 39. The first addendum of the sequence's registration and of the first
task's cycle names the new digest (10:43:57 CST); the refused step was then taken (10:44 CST). Not committed: the user has not
asked for a commit of it.

**Dated note, 2026-12-09 (the commit).** The three-task loop of round 40 ended on this version (2026-12-08 23:52:56 CST). The user
read the report and answered (2026-12-09, read 01:04 CST; registered in PROJECT.md as D122 with the commit that follows the
records of the round): "Commit Round 40 locally. Commit frozen framework 0.46.1 and the Round 40 records in separate local commits.
Keep host-only evaluation data in its existing location. Put the deployment changes in a subsequent commit so we can identify both
the version that ran Round 40 and the version tested for migration." The version is committed locally as the earlier ones were:
`friday_agent/{src,tests,configs,pyproject.toml}` file for file from its host-side snapshot (the snapshot checked against its
digests, the working tree and the committed files checked against the same list), with this file as it stands. The title above
keeps the word "uncommitted" as it was written. Nothing of the version was changed for the commit.

## Deploying the system on another machine, 2026-12-09

Framework 0.46.1 is unchanged by this. From 2026-12-09 the repository holds a deployment layer in `deploy/`
(the user's instruction of that day, PROJECT.md D122: "Make Friday the single deployment entry point. Someone
starting with a clone of Friday should be able to install the pinned dependencies, including the required ASPIRE
components, and follow the repository instructions to run the system."): `deploy/friday` installs ASPIRE at the
pinned commit with its four environments, starts, checks and stops the three services of round 40 (SAM3, PyRoki,
Friday's motion service), runs the CPU acceptance of a checkout, and runs one known episode of round 40 against
what the host recorded of it. `deploy/README.md` is its guide and `deploy/HANDOFF.md` the hand-over from UIC to
GCP. The section below describes how a round was operated at UIC, with the operator's own scripts and paths; on
another machine `deploy/friday py` and `deploy/friday dev` give the same two environments (a module on the CPU;
`friday_agent.development` with the rendering environment).

A review of two faults of the host that round 40 recorded, with what is confirmed and what is recommended and
nothing implemented, is in `records/2026-12-09-round-40-closeout/harness-review.md`.

## A revision's predictions read at the starts they name, and reported to the review, 2026-12-09 (framework 0.47.0, uncommitted)

The first change made on the GCP host, on the branch `dev/gcp-harness`, after the migration was verified there on the frozen
0.46.1. It follows two instructions of the user of 2026-12-09. The first: "Start by reproducing the `same` / `some_starts`
issue on frozen 0.46.1. Then fix how the host checks an Actor's prediction that a measured behavior will stay the same at
particular development starts after a revision. The Actor should be able to identify those starts before the retest. Judge
the prediction against the matched before-and-after records for the starts it actually named. An unrelated unchanged start
cannot establish the prediction, and a missing pair should remain unverified. Choose the implementation after inspecting the
existing harness." The second, after the user's review of the first version of this change, agreed with the named starts and
gave five items, each quoted below where it is answered. It is the first of the two faults of
`records/2026-12-09-round-40-closeout/harness-review.md` (section 1). The second (the output limit of session 0155) is a
separate item of work and is not touched.

**The fault, reproduced.** After a revision the Actor says what it expects of its change (`expectations.json`): a measure, a
direction against the code before, and whether that holds at `every_start` or at `some_starts`, with a condition in words.
The host ran the code before and after from the same starts and, for `some_starts`, read only the pairs in which the measure
differs (`learning_cycle.expectation_results`). An expectation of `same` is false of every such pair, so it was read as
`not_as_expected` (one pair differs) or as `condition_not_met_by_any_run` (none does), and never as met. Both readings were
triggers of the Proposer, and a Proposer called on the first was told that a skill had ended otherwise than its declaration
predicted, of records in which none had. The session was told no name of a start its change would be run from, and the host
could not read the words of its condition. Reproduced on the frozen copy of 0.46.1 at the rule and through its own driver
(the walks below): with d51 unchanged and d52 changed the Proposer is called on `contradicted_prediction`, and the one thing
the trigger lists is the expectation, as in the first two tasks of round 40; with d51 changed and d52 unchanged the reading
and the trigger are the same, so the two cases were not told apart; with no pair at d51, or with both starts unchanged, it is
an `untested_assumption`.

What a cycle registered with version 10 of the Actor's harness does, by the five items of the second instruction:

1. **The gate** ("Keep this opt-in as `actor_harness: 10` with `cycle_harness: 5`. Preserve the prompts, readings, and
   recorded decisions of cycles registered under earlier versions."). Version 10 is a version of the Actor's harness
   (`transfer_round.ACTOR_HARNESS_VERSIONS`), registered with the fifth version of the cycle's harness and with no earlier
   one. A sequence takes `actor_harness: 10` as a term of its registration and writes it into the registration of each
   task's cycle (`sequence.actor_harness_term`; 9 without the term, and any other pairing is refused); the opening of a cycle
   refuses 10 beside an earlier `cycle_harness` (`Cycle.open_cycle`); the take of a session accepts 9 or 10 with the fifth.
   Everything below follows that one term (`FiveCore.named_starts`). A cycle registered with an earlier version is told the
   texts it was told (the digests of every text of versions 1 to 9 are those of the frozen 0.46.1), is read by the rule of
   0.46.1 (`expectation_results` without `named`, `proposer_triggers` without `predictions_reported`), and its record has the
   entries and the keys it had.
2. **Named starts, exact counts, and when to follow up.**
   - *The names are shown before the retest.* When a revision is prepared the host plans the starts the changed code will be
     run from, by the rule the take plans the retest by and with nothing of the plan put on record
     (`FiveCore.retest_planned`), and gives the session `retest.md` (`transfer_round.retest_text`): those starts under the
     names `pairs.md` gives them, each with the runs of `evidence/` that began from it.
   - *`same` at `some_starts` names at least one of them* ("require it to name at least one eligible start before the
     retest. Show the available names. If it omits them, use its existing correction opportunity and say exactly what it
     needs to supply. `every_start` already defines its scope."). A hand-over that leaves the names out is refused at the
     take, before any run, in words that say what to add and list the names (`learning_cycle.expectation_refusals`); a name
     that was not shown, a name twice, and names beside `every_start` are refused the same way. The session's one existing
     correction is told the refusal and is given `retest.md` again. The names are on record with the revision before any run
     of it (`revision_recorded`).
   - *The session chooses what to predict* ("Let the Actor choose a prediction that tests its diagnosis. ... It need not
     predict identical episode length."). The text of a revision says: "Choose the expectations that test your diagnosis:
     what your change was made to alter, and what it must leave as it was. Of a start your change should leave alone you
     need not predict that the episode keeps its length." It also says what is read of every run in any case (whether the
     task was completed at its end, what the evaluator answers about the two principles, each step that ended otherwise than
     its skill's declaration predicts), and that `execution_attempts` `same` says that a start takes as many attempts as
     before. No measure was added to the form.
   - *`same` is exact, and the counts are on record* ("keep `same` exact and record the actual counts"). Every start of an
     expectation is read by itself (`expectation_results` with `named`): its entry (`at`) holds the two values of the measure
     and the names of the two runs, and reads `as_expected` or `not_as_expected` by comparing the two numbers as they are.
     No tolerance is applied, and no analyzer decides whether two trajectories are equivalent.
   - *A prediction the runs do not show is reported, and opens nothing by itself* ("Make that finding available in the
     ordinary review. That discrepancy alone should neither open an extra Proposer pass nor consume a question."). The entry
     of the reading (`expectations_read`) holds the lines the review will be told (`reported_to_the_review`); the rule of the
     triggers raises nothing from a prediction (`proposer_triggers` with `predictions_reported`); and the session that
     reviews the result in any case is told them (item 5). Beside a start that is not as predicted the reading carries what
     the existing records of the same two runs hold (`FiveCore.pairs_beside`): whether each completed the task, whether the
     planner chose the same plans, the execution attempts, what the evaluator answered about the two principles, and the
     signs of a counterexample in the run of the changed code.
   - *Independent evidence keeps its route* ("Keep independent evidence actionable, such as repeated failed attempts, a
     contradicted skill effect, or a quality violation. Use the existing records for this distinction."). Nothing of it
     changed. A run of a retest that did not complete the task, in which a step was judged otherwise than `as_predicted`, or
     about which a principle was answered `violated`, is a counterexample (`learning_cycle.counterexample_signs`) and goes
     back to the Actor while a revision of the challenge is left; with none left it stays on record and the Proposer is
     called on it (`contradicted_prediction`, `task_not_completed`). A question the Actor left and the notes of the code that
     runs are listed as before.
3. **A named start without both runs** ("Have the host tell the Proposer which named start lacks a comparison and which side
   is missing. If `d51` has an original run but no revised run, record the prediction there as untested. A missing pair alone
   should neither consume a question nor automatically schedule a run. If the Actor named two starts and only one has a
   usable pair, preserve the finding for that start and mark the other untested."). Such a start is read `untested`, with the
   side or sides that are missing, the run of the other side, and the runs that were made and are not valid
   (`FiveCore.retest_sides`). What is found at another start of the same expectation stands. The expectation as a whole is
   `not_as_expected` when a start shows otherwise, `no_matched_run_at_a_named_start` when none does and one is untested, and
   `as_expected` when every start shows it. An untested start raises no trigger and uses no question, and no run is planned
   for it beyond the one registered repeat of a run that was not valid.
4. **The starts an Actor is shown** ("`retest.md` may name development starts for which this Actor has already been given a
   run or a look. The host's ordinary start becomes visible when its run is handed over. Keep sealed starts and other
   undisclosed starts outside the Actor's materials."). `retest.md` lists a start of the plan only when the session is handed
   a run from it or has the look at it under the start's own name (`FiveCore.retest_listed`). A start of a Proposer's trial
   is listed under the name the host gave the trial, never under the registered name of the case behind it. The start the
   host drew for its own run is listed once a run from it is handed to the session, and not before. What was told, and which
   planned starts were not, is on record (`starts_told` with `not_told`; `retest/<session>.json` in the cycle's directory),
   and the take is refused as a step when the rule no longer plans a run from a start that was told.
5. **What the Proposer is told** ("If a revision prediction misses, report what the Actor predicted, at which start, and what
   was measured. Reserve 'a skill ended otherwise than its declaration predicted' for an actual discrepancy between a
   skill's predicted effect and the execution evidence. If both happened, report both."). After the reason it is called,
   whatever that reason is, a session of the task's own is told the predictions of the last revision that the matched runs do
   not show or could not test (`learning_cycle.PREDICTIONS_TOLD`, `prediction_lines`), a line for each: what was predicted,
   at which starts, the two values and the two runs at each, what the records hold beside a start that is not as predicted,
   or which run of a start is missing. The paragraph says that these are predictions of a session about its own change, not
   what a skill's declaration predicts of a step, and that none of them is the reason of the call.
   `contradicted_prediction` names runs in which a skill's step was judged otherwise than as predicted and nothing else; a
   session called on it reads the sentence about the skill and, beside it, the predictions. What was told is on record with
   the trigger (`predictions_told`). `current/expectations.md` and the Curator's `history.md` tell every expectation start by
   start.

What did not change: an expectation of `fewer` or `more` at `some_starts` that names no start is read by the pairs in which
its measure differs, and when no such pair is on record its condition is an `untested_assumption` as before (PROJECT.md D72:
no start by itself is read for it); one at `every_start` is read by every pair. The tools, the scoring, the evaluator, the
verdicts, the rule by which a candidate is verified, and what an episode runs. The evaluator of round 40 and the frozen
reference were read and not written.

Choices of the implementation, each the user's to change:

1. **Every prediction the runs do not show is reported and is no trigger**, of any measure and by any amount: forty control
   steps more at a named start, or a count of candidates that did not fall, are told like one step more. The instruction asks
   for no tolerance and no analyzer, so the host does not grade a discrepancy; what makes a result actionable is what the
   records hold independently of the prediction.
2. **No measure of completion or of quality was added to the form.** Whether the task was completed and what the evaluator
   answers are read for every run by the rules they were read by, and a run that falls short is a counterexample whatever
   was predicted. `execution_attempts` `same` is the measure for "at the first attempt, as before".
3. **`fewer` and `more` may name starts; `same` at `some_starts` has to.** Names beside `every_start` are refused, with the
   correction, since `every_start` already says its scope.
4. **A condition in words that no run met stays an untested assumption** (D72) where the expectation names no start, since
   the host has no start to report it at.
5. **The lines are told at every session of the Proposer until the next revision**, and to no session that answers a request
   of the Curator. The Curator's history tells the counts and the runs of each start, without the clause about what the
   records hold beside them.
6. **The texts say that `same` is exact without an example of counts.** The examples of the instruction are in the checks of
   the host and in no text a role reads.
7. **The review of round 40 recommended a first rule that needs no names** (`same` is met when at least one matched pair is
   unchanged). It is not implemented: by the first instruction an unchanged start the session did not name establishes
   nothing.

Checks, all on the CPU of the GCP host, with no model session, no episode, no service and no GPU:

- **Unit tests, written first.** `tests/unit/test_named_starts.py` (25 tests) and one test of the opening of a cycle in
  `tests/unit/test_cycle_host.py`: the rule with and without names, each start by itself, exact counts, a start without both
  runs, the form and its refusals, the triggers and the fixed rule of the next step, what the review is told, the texts (the
  digests of every text of versions 1 to 9 are those of the frozen 0.46.1; version 10 changes the text of a revision and no
  other), `retest.md`, the plan the host tells against the plan the take makes, the Proposer's `current/expectations.md`, the
  Curator's history, the term of a sequence and the gate at the opening. Run against the source of the frozen copy of
  0.46.1, 24 of the 26 fail and 2 pass (the two hold of 0.46.1 as well: the digests of the texts of versions 1 to 9, and that
  a session of an earlier version is asked for no start). Three older tests that said version 9 is the last version of the
  Actor's harness say 10.
- **The whole suite** in the cleared environment (`deploy/friday suite`): 5318 passed and 1 skipped (2026-12-09 21:40:32 to
  21:46:46 UTC; the skipped test asks for the model client on the path).
- **ruff** clean on the changed files.
- **Acceptance walks through the normal driver**: 36 walks, 94 checks, all passed (scripts, scratch roots and results on the
  host under `~/friday-runs/gcp-checks/2026-12-09-named-starts/`, outside Git; `ACCEPTANCE.md` there is the list). Every step
  is taken by `python -m friday_agent.cycle_host` in a process of its own, in the cleared CPU environment the deployment
  layer gives a module. The frozen copy of 0.46.1 ran its walks from its own tree (code hash `156707ac87d0...`), this version
  from the working tree (code hash `7475f98195fd...`, the same before the first walk and after the last).
  - *The end-to-end walk.* A sequence registered with `cycle_harness: 5` and `actor_harness: 10` is opened by the sequence's
    own driver (`python -m friday_agent.sequence`: the draw of the first task, a cold library), which writes the registration
    of the first task's cycle. The cycle's driver then takes: the first program of the task, its run from the first start and
    the host's run from its ordinary start; a Proposer's challenge (one question of the task: a trial and its control, from
    two further registered cases); the trial's run, which does not complete the task; the Actor's revision, prepared with
    `retest.md`, which names two starts in two expectations (`control_steps` `same`, `execution_attempts` `same`); the retest
    from the four starts; the reading; the Proposer's ordinary review, which proposes to stop; and the Curator's session as
    prepared. Six variants of the retest: the partially matched two-start case (one named start one control step longer,
    the other without a valid run of the changed code after its one repeat); every prediction held; one step more and
    nothing else; a named start from which the task is not completed; a principle answered `violated` at a named start with
    the same count; and, with one revision allowed, one step more beside a step judged `deviated`.
  - *What it shows.* In the partially matched case the finding at the matched start stands with its two counts, the other
    start is untested with the missing side and the runs that were not valid, the questions of the task used are what they
    were before the reading, no run is planned, nothing goes back to the Actor, and the next step, its trigger, the step
    after the review and the number of questions used are those of the variant in which every prediction held. The same holds
    of one step more by itself. The review is told both, and the Curator's history has them. A run that does not complete
    the task, and a principle answered `violated`, go back to the Actor by the rule of every retest and use no question; with
    no revision left the Proposer is called on the skill's discrepancy, on the run, and is told the missed prediction beside
    it. The same records read as 0.46.1 read them would call the Proposer on `contradicted_prediction` for the expectation
    alone.
  - *The walks of one cycle* (a cycle registered directly, `rehearsal: true`): the cases of the table below; the form (no
    name, a name that was not shown, two names, the correction); a question the Actor left; notes of the revision; a second
    expectation, at every start, that the runs do not show; a revised run that does not complete the task; a principle
    answered `violated`; a step judged `deviated`; a start told that the rule no longer plans (refused as a step); a revision
    before the first program is frozen. The changed tree with version 9 registered gives, walk for walk, the reading, the
    triggers, the next step, the driver's steps, the entries of the record in their order, the keys of the entry of the
    reading, the Proposer's reason and `current/expectations.md`, and the Actor's `task.md` (to the byte) of the frozen
    0.46.1.

  With the Actor predicting `control_steps` `same` at d51:

  | the matched runs | frozen 0.46.1 (the condition in words) | 0.47.0, version 10 (d51 named) |
  |---|---|---|
  | d51 the same, d52 changed | `not_as_expected`; the Proposer is called on `contradicted_prediction`, whose one item is the expectation | `as_expected` at d51, both counts on record; the ordinary review, told nothing of it |
  | d51 one control step longer, d52 changed | (not walked) | `not_as_expected` at d51, both counts on record; the same next step as the line above; the review is told the prediction |
  | d51 forty control steps longer, d52 the same | the same reading and the same trigger as the first line | `not_as_expected` at d51, both counts on record; the ordinary review, told the prediction |
  | no valid run of the changed code from d51, d52 the same | `condition_not_met_by_any_run`; `untested_assumption` | untested at d51, the run of the changed code missing; the ordinary review, told so; no trigger, no run |
  | d51 and d52 the same | `condition_not_met_by_any_run`; `untested_assumption` | `as_expected` at d51; the ordinary review, told nothing of it |

- **The report fails when a result is wrong.** Run on copies of the results in which one value was altered (a question
  counted, a run planned, a pass opened, a trigger listed, another digest of a text of version 9, the name of a start in a
  file the host wrote, the sentence about a skill in a review), it failed each time.
- **Intact.** The frozen copy of 0.46.1 (`~/friday-runs/run-trees/framework-0.46.1`, read-only) and the unpacked reference of
  the migration were read and copied from, and not written: the copy's code hash is the pinned one; `deploy/friday reference
  plan` with the frozen tree, on a copy of the reference's run root, passes every identity (and with this tree differs in the
  bundle, the code hash and the version, and in nothing else); the bundle's checksums hold. The records of round 40 in
  `records/2026-12-09-round-40-closeout/` and the folder `deploy/` are unchanged.

What the checks do not show:

- **No model session ran.** How an Actor uses `retest.md` and the names, what it chooses to predict, and how a Proposer reads
  the paragraph about the predictions, is not known. The sessions of the walks are stand-ins: the hand-over of the
  reference's session 0199 as the first program, that program with one comment line added as the revision, and expectations
  and proposals written by the walk.
- **No episode ran, and no simulator.** The runs of the walks are stand-ins: the driver's own batch step is taken, the
  episode is planned by the framework, and in the place of running it the walk writes the records a run leaves, from a copy of
  the one real record this host holds (the reference episode, 750 control steps), as it is or with further control steps at
  its end. A run that is not valid is a summary with a reason. A principle answered `violated` is the evaluator's file with
  another verdict written by hand, and a step judged `deviated` is the planner's row with that word written by hand: no
  evaluator and no planner said so. The trial and its control of the end-to-end walk name cases of the catalog, so that no
  scene is set up; the adapter of the simulator is a stand-in file that is never asked.
- **The sequence of the end-to-end walk is a rehearsal** (`rehearsal: true`), with a cold library made by the framework's own
  functions and seeds found by trying. It is opened and its first task's cycle is registered; no further step of a sequence
  is taken (no curation is run, no second task is drawn).
- **The logged pairs of round 40 were not replayed**: the cycle records of round 40 are host-only at UIC and are not on this
  host. The walks reproduce the case with stand-in records.
- **A correcting session is handed the runs it is called for, and not the run of the first start again** (as in 0.46.1: a run
  is handed to the Actor once). Its `retest.md` then lists the first start by the look it is given.
- **The deployment pins describe round 40.** `deploy/pins/pins.env` names version 0.46.1 and its code hash, so on this tree
  `deploy/friday doctor` fails the one row about the framework's source (46 of its 47 rows pass) and `deploy/friday reference
  plan` reports another bundle, as they should; with `FRIDAY_FRAMEWORK_TREE` naming the frozen copy both pass. The pins are
  not changed here. How they are handled when this version is frozen is the user's decision. A proposal (one pin for each
  frozen version, the doctor reading the pin of the version a tree says it is, the reference checked on the tree of its own
  version) was tried on a scratch copy of `deploy/` and is kept on the host beside the acceptance (`pins-proposal/`).

Not committed, not pushed, and no experiment registered: the second instruction says "stop for review before committing or
launching a formal experiment". No entry of `PROJECT.md` or of an agent's log was written for this version; those are written
with the commit, at the user's word.

**Dated note, 2026-12-09 (the approval; one fingerprint for each frozen version; the acceptance in two parts; the commit).** The
user read the report of this version and answered (2026-12-09): "I approve all five harness changes on `dev/gcp-harness`. Please
proceed with CPU acceptance and the freeze of 0.47.0 on GCP." The answer states the five items again as they are implemented
above, among them "Keep the numerical acceptance examples host-side" (choice 6 above). Nothing of the version's source was
changed after the review: the fingerprint of `src/friday_agent` is the one the walks above ran on, `7475f98195fd...`. The title
above keeps the word "uncommitted" as it was written.

*The deployment* ("please retain a separate code fingerprint for each frozen version. Preserve the existing 0.46.1 fingerprint
and register the final 0.47.0 fingerprint. `doctor` should check each tree against its own version and flag an edited tree or
an unregistered version."). `deploy/pins/pins.env` holds one line for each frozen version (`PIN_FRAMEWORK_CODE_HASH_0_46_1`,
unchanged in its value, and `PIN_FRAMEWORK_CODE_HASH_0_47_0`); the single pair `PIN_FRAMEWORK_VERSION` /
`PIN_FRAMEWORK_CODE_HASH` is gone, and no version is "the" version of the deployment. `deploy/checks/doctor.py` judges the tree
it is given by the line of the version the tree says it is: a registered frozen version passes; a tree whose code differs from
the fingerprint of its version fails as an edited tree; a version without a line fails as an unregistered version. Tried on
four trees: this one and the frozen copy of 0.46.1 pass with every row; a copy of this one with one line added, and a copy that
says it is 0.48.0, fail that one row, each by its name. This replaces the last item of "What the checks do not show" above,
which described the pins before this note; and where the item "Intact" says that the folder `deploy/` is unchanged, that held
until this note.

*The acceptance* ("Please finish the CPU acceptance entry point so one invocation checks both of the following and prints the
version and result for each": "Run the framework checks and test suite on 0.47.0." and "Use the frozen 0.46.1 tree to verify the
existing reference episode’s plan and bundle hash against its original recorded values. For this acceptance, the reference check
must actually run and pass."). `deploy/friday accept-cpu` has two parts and ends with the version and the result of each: the
framework, on the tree `FRIDAY_FRAMEWORK_TREE` names (the doctor, then the suite), and the reference, on the frozen copy of the
version the reference itself records (`reference.json`, `identity.framework_version`; the copy is `framework-<version>` in
`FRIDAY_FROZEN_TREES`, by default `~/friday-runs/run-trees`). The reference's part is no longer skipped: with no reference
unpacked, or without the frozen copy, it is reported as not run and the acceptance fails. Every command of the reference
(`plan`, `run`, `score`, `compare`) runs from that frozen copy, so that the bundle of the reference and the evaluator of round
40 that scores it stay those of 0.46.1 whatever the checkout's own tree becomes; the evaluator, the reference's bundle and its
recorded values were not changed. Tried on the CPU: `reference plan` on a copy of the unpacked reference holds every comparison
from the frozen copy while the working tree is 0.47.0; `reference score` and `reference compare` of the run of the migration,
on that copy, give the files and the answers that run had; the acceptance fails, and says which part and why, without the
frozen copy, with no reference unpacked, and on a tree with one line added. `reference run` from the frozen copy beside a newer
working tree was not run: it needs the GPU and the services, and no run was asked for. `deploy/README.md` ("CPU acceptance",
"Framework versions and frozen bundles") is the guide.

*The commit* ("Once CPU acceptance passes, commit the reviewed changes locally on `dev/gcp-harness` and archive the frozen
0.47.0 tree from that commit. Verify that the archived source matches the fingerprint that passed acceptance."). The version,
the change of `deploy/` and this file as it stands are one local commit on `dev/gcp-harness`, which is also the commit that
registers the fingerprint of 0.47.0. The read-only copy of the version is made from that commit by `git archive`, as the copy
of 0.46.1 was. The hash of the commit, the result of the acceptance that preceded it and the check of the copy are in the
message that handed the commit to the user: a commit cannot name itself, and results are told in chat. Not pushed, and no
experiment registered ("Please stop after that hand-over and leave the commit local. I’ll review the results before authorizing
registration or launch of a formal experiment."). No entry of `PROJECT.md` or of an agent's log was written on this host: the
user has not asked for one, and the two logs are those of the operators at UIC.

## The learning loop from a clone, 2026-12-09 (no change of the framework; 0.47.0 as frozen)

The user's instruction of 2026-12-09 (PROJECT.md D124; in full in `docs/agents/agent-b.md`, B-0216): "The goal is
for a researcher to clone Friday on a supported machine, follow the README, and run the complete
Actor–Proposer–Curator learning loop from an empty shared library. [...] Reuse the existing framework, evaluator,
and deployment commands. [...] Preserve frozen 0.47.0 and its fingerprint."

Nothing below `friday_agent/src` changed for it: the fingerprint of 0.47.0 is the registered one, and no text of a
role, no check, no scoring and no rule of the library is another. What was added is in `deploy/`: the operator's
part of a sequence of tasks, which from round 35 to round 40 was a set of scripts written for each round on the
operator's machine (the registration of a sequence, the host's sheet of a task, the simulator's adapter behind a
Proposer's scene request, the look, the launchers a batch calls, and the order of the host's steps). They are now
versioned host-side tools behind one entry point, `deploy/friday campaign`, and **`deploy/CAMPAIGN.md` is the
guide**: how a campaign's run state is made from nothing, what an operator supplies, the steps one at a time, and
the CPU acceptance (`deploy/friday accept-loop`).

Two sections of this file describe the same machinery from the framework's side and are still what holds: "A
sequence of tasks that starts with an empty learned library" (the stages of a task, what enters the library, the
steps between tasks) and the sections of the fifth version of the cycle's harness after it. "Operating a round"
below describes the rounds of 2026-11 on the run root and the ledger of UIC, and is kept as it was written.

What a new campaign meets of the frozen rules, and what is recommended for the next version, is in
`deploy/CAMPAIGN.md` ("What the frozen framework fixes", "Open decisions"): the one campaign configuration the
framework accepts (`friday_agent.campaign.validate_campaign`), the order of the ledger's rounds and the last of
them, the accounts by name, who is recorded as the operator, and the addresses of the services.

## Operating a round: what an operator needs (as of 0.10.0, 2026-11-15)

Written so that a second operator can continue the work (the user's word of 2026-11-15: Agent B
should be able to carry on when Agent A is not available). An operator is not an experimental role:
it reads the host's side, and nothing it knows may reach an actor's workspace.

### Where things are

| What | Where |
| --- | --- |
| framework, tests, configuration, public records | `friday_agent/` (this directory) |
| the user's instructions, word for word | `docs/agents/agent-a.md` (A-0048 onward; D46 is A-0061), summarised in `PROJECT.md` section 4 |
| plan and runbook (dated notes at their ends) | `docs/research/2026-11-09-friday-aspire-searchable-skills-plan.md`, `docs/research/2026-11-10-friday-first-drawer-runbook.md` |
| run root | `~/friday-runs/w0-libero/`: `public/<run>/`, `host_only/<run>/`, `workspaces/dev-<session>-actor/`, `host_only/dev/<session>/` (hand-over, `actor_out/`), `host_only/dev/frozen-*.json`, `host_only/dev/cases-*.json`, `host_only/validation-*.json`, `host_only/scenes/`, `host_only/reports/` |
| usage ledger of the cycle | `~/friday-runs/w0-rehearsal/host_only/ledger.jsonl` (append-only; a copy is kept beside it before operator entries) |
| the subscription login of the experimental sessions | `~/friday-runs/claude-config/` (never read `.credentials.json`) |
| operator launchers | `~/friday-runs/operator-tools/` (its `README.md` lists them) |
| upstream | `../../ASPIRE-v1` (read-only; one registered patch) |

### The steps of a round

`T=~/friday-runs/operator-tools`. Every command that renders takes `GPU=<index>`.

1. **Tests.** `$T/pytest.sh -q` (about 90 s on the CPU); `ruff check src tests`.
2. **Registration, before any result** (host-only): the starts are audited reset-only
   (`GPU=<n> $T/audit.sh --label L --seeds ... --used RUN,... [--scene FILE --scene-label NAME] --frames --launch`),
   then the situations and cases are registered once
   (`$T/dev.sh cases --cases round-N --cases-file FILE.json --by ... --note ...`) and the validation
   design is written beside them (`host_only/validation-round-N.json`).
3. **Ledger.** A new round exists only on the user's instruction: add it to `campaign.APPROVED_W0`
   and `configs/campaign-w0.yaml` with its source, then `$T/dev.sh round --round N --by user --note ...`
   and, when everything is ready, `$T/dev.sh round-ready --by ... --note ... --checkpoint "a;b;c"`.
   `$T/dev.sh status` tells the allowance and the window.
4. **Workspace.** `$T/dev.sh prepare --session 000N --episodes NAME=RECORD,... --programs NAME=FILE,...
   --previous 000M --feedback NAME=RECORD,... --require-monitor --skill-model --same-start A+B
   --requirement "<the user's words>"`. About 2 min 20 s per exported record: run it in the background.
   Then `$T/scan_workspace.sh ~/friday-runs/w0-libero/workspaces/dev-000N-actor` and read `task.md`.
5. **Actor session**, after a notice to the user: `$T/dev.sh actor --session 000N --estimate-tokens E
   --wall-clock-s 3600` (in the background; the ledger refuses an estimate that does not fit).
   Then `$T/dev.sh hand-over-check --session 000N`: a refused hand-over does not run.
6. **Development episodes**, after a notice (which GPU, free memory, processes), with SAM3 and PyRoki
   answering: `GPU=<n> $T/dev.sh episode --session 000N --name drawer-dev-00KK --launch`, with
   `--seed S` for a start whose record the session was handed, or `--cases round-N --case NAME` for a
   registered development case. `$T/score.sh RUN`, then `$T/run.sh row4.py RUN`.
7. **Freeze**, before any validation case: `$T/dev.sh freeze --session 000N --name drawer-dev-00KK
   --label round-N --by ... --note ...`.
8. **Frozen checks**: `GPU=<n> $T/dev.sh check --cases round-N --case val-K --name NAME --label round-N
   [--ordering neutral] --launch` (`$T/checks.sh` runs a list and scores each). A bundle of an earlier
   framework runs from a temporary worktree of its commit (`git worktree add --detach ../Friday-wt-071
   3ee6f4e`, `$T/dev071.sh`, remove the worktree afterwards).
9. **Results.** Host-only: `friday_agent.outcomes.outcome_table(run_root, runs, label=..., by=...)`
   writes `host_only/reports/<label>-outcomes.json` once; the report of the round goes beside it.
   Public: `python3 records/public_summary.py ~/friday-runs/w0-libero RUN > records/<round>/RUN.public.json`,
   the actor's hand-over copied from `host_only/dev/<session>/actor_out/`, and the public part of the
   report. Then the README section, the message log and `PROJECT.md`.

Added with 0.9.0 (round 5, Agent B):

- **Limits.** `development` builds every plan with the campaign's `episode_limits` and
  `skill_search.bounds`. A limit is changed in `campaign.APPROVED_W0` and the YAML together, with an
  amendment entry, before any episode of the round, and holds for every bundle run from then on.
- **A bundle of an earlier round under the present framework** has another bundle hash than its frozen
  record. Run it as development episodes of its session (`--session 000M`), then freeze it again under a
  label of its own (`dev.sh freeze --session 000M --name EPISODE --label round-N-earlier`): the four
  digests are the earlier ones, and `check --label round-N-earlier` runs it.
- **A situation with a perturbation** is registered like a scene variation (`"perturbation": FILE` in
  the situation; `perturbation.py` says what a file holds). Check a new kind on the real simulator
  with an operator's run before any bundle meets it.
- **A revision session**: `dev.sh prepare ... --skill-model --revision`. Hand the runs of the session's
  own model; `--programs` names the `program.py` that ran in each.
- **Readiness probe**: `GPU=<n> $T/probe.sh NAME SEED PROGRAM [SCENE LABEL [PERTURBATION LABEL]]` runs an
  operator's program in the sandbox with the public tools as a `host_preflight` plan: no development
  reset, nothing in the ledger. Use it to see what public perception and the solver return on a new
  scene; never on a validation start.
- **Scoring**: `$T/score.sh RUN`, then `$T/run.sh row5.py RUN` (with the limits reached and the
  perturbation). `$T/checks5.sh LABEL ORDERING PREFIX CASE...` runs frozen checks of round 5.

Added with 0.10.0 (the follow-up to round 5, Agent B):

- **A frozen bundle runs under the code it was frozen under.** After a commit of the framework the main tree
  can move on; a bundle frozen before is then run from a detached worktree of that commit
  (`git worktree add --detach ../Friday-wt-090 147f194`; launchers `$T/dev090.sh`, `$T/audit090.sh`,
  `$T/score090.sh`; `git worktree remove ../Friday-wt-090` afterwards). Check its code hash first:
  `framework_version()` under the worktree's `src` has to give the hash of the frozen record.
- **A stage that ended** gets one more window only on the user's word:
  `$T/dev.sh stage-reopen --stage frozen_checks --by user --note "..."`. Register what runs in it first.
- **A long batch runs in tmux**, not in a tool's background mode: `tmux new -d -s NAME "GPU=<n> SCRIPT"`, with
  its own log. A run that is cut off by a tool's time limit is an invalid run.
- **New starts by a written rule.** When the user asks for starts that are not screened by an outcome, write
  the rule as a script with a fixed seed before any reset (`agent-b-checks/2026-11-15-follow-up/select_starts.py`),
  audit reset-only, look at the audit's first frame, and run no perception and no bundle before registration.
- **A labelled variant of a bundle** (an operator's diagnostic, not an actor's bundle):
  `GPU=<n> $T/variant090.sh NAME REFERENCE_RUN VARIANT_DIR LABEL [--launch]` runs the plan of a recorded run with
  the variant's files as a `host_preflight` plan; nothing is entered in the ledger. Register the exact change
  first.
- **A session about a monitor's judgements**: `dev.sh prepare ... --skill-model --judgement` (not together with
  `--revision`). The workspace gets `evidence.md` and `evidence/<episode>.md` beside the exports. After the
  hand-over, `$T/replay.sh SESSION RECORD` judges the revised monitor again on each handed record (CPU, seconds).
- **Reading events against the host's record**: `$T/run.sh events_truth.py [--replay SESSION] RUN...` (which
  events the scene supports, by the registered rule; refused perception requests apart);
  `$T/run.sh first_look.py RUN...` (the order in which perception returned the candidates and what the first
  search bound, mapped to the registered objects). Both are host-only.
- **A positive control** is a situation with a perturbation of the kind `standing_object_shifted`. Check the
  mechanics on a start that is no case before it is registered.

Added with 0.14.0 (round 9, Agent B):

- **A session that revises a shared package for two tasks** is prepared by an operator's script that calls
  `shared_round.prepare_shared_workspace` (`operator-tools/prepare-0013.py` is the first): one `SharedTask` for
  each task with its episodes, the last hand-over for it and the files its part of `out` starts with. The part
  of a task that was one hand-over is made with `skill_package.remainder`, and `skill_package.same_definitions`
  has to say that the package and the remainder define what the program defined.
- **After the session:** `$T/split9.sh SESSION` registers the package it handed over (label `shared-9-SESSION`)
  and makes one session directory for each task (`SESSIONb`, `SESSIONd`); it prints and keeps the texts of the
  check before an episode (`host_only/dev/SESSION/refusals.json`). A refused hand-over runs nothing; the texts go
  to the next session (`prepare_shared_workspace(..., previous_out=..., refusals=...)`).
- **The development episodes of a hand-over:** `GPU=<n> $T/devset9.sh SESSION N M` in tmux (three episodes in the
  registered order, each scored with `$T/score9.sh TASK RUN`).
- **An earlier bundle under raised limits** is a derived session directory with its monitor's declared shares
  raised and nothing else changed (`$T/derive_earlier9.sh`); it runs as development episodes of that directory
  and is frozen under a label of its own. The frozen bundle itself is never edited.
- **Reading a run:** `$T/run.sh r9_rows.py [--full] RUN...`: completion, declaration, object effects, the
  execution record (which functions sent the control steps of each executed skill, and from which part of the
  source) and the resources, each apart; for a run with a registered change, the rows the links of the loop are
  read from. Host-only.
- **A registered change is checked on the real simulator before it is registered**, on a start that is no case,
  with an operator's program that touches nothing (`$T/probe9.sh`), and the landing place of a moved thing is
  checked against the footprints of the other things, read from the simulator's model (`$T/footprints.sh`), not
  against their centres.

Added with 0.15.0 (round 10, Agent A):

- **A later session of a shared package** is prepared with `previous_out` (the host's copy of what the actor handed
  over last): `out` starts with that hand-over and `previous/` shows it (`operator-tools/prepare-0014.py`).
  `round_focus` quotes the user on what the round is for; `read_against_requirements` asks for the reading against
  the requirements. Episodes the actor's own documents cite are handed again as compact evidence, under the names
  they had.
- **A bundle frozen under an earlier framework that changed nothing an episode runs** is run as development
  episodes of its own session directories (`0013b`, `0013d`) and frozen again under a label of its own
  (`round-10-earlier-*`); compare one of its runs with a run of the same case under the earlier framework, step by
  step, before anything else (`operator-tools/earlier-r10.sh`).
- **A change on approach** (`standing_object_shifted_on_approach`) is registered with the distance read from the
  host's records of earlier runs: choose a distance the hand reaches only on its way down, and check on a start
  that is no case at which native step it comes (`agent-a-checks/2026-11-16-round-10/approach_probe.py`).
- **The development episodes of a hand-over:** `GPU=<n> $T/devset10.sh SESSION N M` in tmux; **after the session:**
  `$T/split10.sh SESSION`; **validation:** `GPU=<n> $T/validation-r10.sh` in tmux.
- **Reading a run:** `$T/run.sh r10_rows.py [--full] RUN...`: what `r9_rows.py` tells, and for a run with a
  registered change the six links as the registration fixes them, every monitor request, and the wall-clock time of
  the perception requests beside the control time. Host-only.
- **A scan is tested before it is read** (added 2026-11-17, Agent B, after the defect of the scans of rounds 8 and
  9): the patterns are written one to a line with single backslashes, and `python3 $T/scan_selftest.py PATTERNS`
  has to report no dead alternative. It generates a sample text from every alternative of every pattern and
  requires `grep -E` to find it with the whole pattern and with the alternative alone; an alternative that needs
  a literal backslash counts as dead. "0 files" for a pattern is a result only after that. Every hit is read, and
  the report says what each kind of hit was.

Added with 0.16.0 (round 11, Agent B):

- **A round whose question is when a change comes** registers the moments as conditions on the hand's distance from
  the thing (`standing_object_shifted_on_approach`), chosen from the host's records of the bundle that is compared:
  the distance profile of its descent, control step by control step (`agent-b-checks/2026-11-17-round-11/design/profiles.py`).
  Choose distances that are reached on the way down only and none where the hand pauses; write down where each
  falls on the grid of the monitors that are frozen; check the latest one on the real simulator with an empty open
  hand on a start that is no case (`$T/probe11.sh NAME PLAN SEED PROGRAM [SCENE LABEL [PERTURBATION LABEL]]`, which
  takes the plan, so that it runs in either task).
- **A control that asks whether a check tells the bound thing from another of its kind** moves the thing the skill is
  not bound to. Its landing place has to be clear of where the compared bundle sets things down, not only of
  footprints (`design/make_offsets11.py`).
- **A released validation record is development evidence from then on.** Register the starts of the last round's
  validation as development cases of the next (the change files of the last round, unchanged), and take new starts
  for the validation. The record stays a validation record in the report of its round.
- **A later session of a shared package** (`operator-tools/prepare-0015.py`): `limit_notes` carries the operator's
  sentences about the limits as they are, `interface_gaps=True` the request to name a missing interface. The user's
  words are read from the registration, so that what the actor is given is what was registered before the session.
- **The scan** reads its patterns from a file (`scan_patterns11.txt`) and tests them first (`scan_workspace11.sh`).
- **The bundles of the last round first:** `GPU=<n> $T/earlier-r11.sh` in tmux, then compare each run with its run
  under the last framework step by step before freezing again; **the development episodes of a hand-over:**
  `GPU=<n> $T/devset11.sh SESSION N M`; **after the session:** `$T/split11.sh SESSION`; **the condition for a further
  session**, public rows only: `$T/run.sh dev_condition_r11.py LATE2 NEAR DLATE PLAIN=REF CLEAR=REF DBLOCK=REF`;
  **validation:** `GPU=<n> $T/validation-r11.sh` in tmux.
- **Reading a run:** `$T/run.sh r11_rows.py [--full] [--json] [--ref RUN=REF] RUN...`: what `r10_rows.py` tells, and
  for a run with a displaced bound thing the six things the registration fixes (evidence, recognition, the response
  before the close and its kind, what execution did afterwards and the state, recovery, completion), the checking
  behaviour of the bundle between the change and the reference close, every execution of the shared skill with its
  looks and its close, and the perception requests by where they are made. `$T/run.sh r11_table.py ROWS.jsonl
  [--public]` prints the tables of a report from it. Host-only.
- **Which response stood before the close** (learned when the validation was read, 2026-11-17): keep the step of the
  program's own judgement apart from the step of a monitor's request. A program's look can withhold the close and a
  monitor's request can still come a few steps later and cancel the withdrawal; that run is a prevention. And a
  cancelled move that is sent again is solved from another configuration, so compare the pose asked of the inverse
  kinematics, not only the joint target, before saying that a cancelled motion was not retried. `r11_rows.py` does
  both now; the version that ran before the reading is kept on the host side.
- **Moments against the frozen monitor's grid** (the same lesson): for every start, write down the step of the close
  and the checks around it, and see whether a registered moment can fall after the last check before the close. In
  round 11 it could on one start of the drawer task and on none of the bottle task (there the close follows a check
  by one step), so the look at the point of action decided one run and the bottle task has no such case. A round
  that wants that case registers a start on which the close does not follow a check directly.
- **The tables of a report from the records** (host side, `agent-b-checks/2026-11-17-round-11/`): `report/gather.sh`
  regenerates every row and table from the 24 validation runs (`read/checks11.py`, `read/preclose11.py`,
  `read/compare_pairs11.py`, `read/objects11.py`, `read/validity11.py`, `$T/r11_public_tables.py`), and
  `report/assemble.py` fills the report's parts from them and stops on a count that is not what the text says. The
  public tables give the timing of a change case from public rows alone: the monitor's last check with the thing at
  the binding and its first without, the program's looks, the request, the closes. The step of the change is the
  host's and stays out.

Added with 0.17.0 (round 12, Agent B):

- **A script that is being executed is not edited.** A shell reads its script as it goes: an edit shifts what it reads
  next. In round 12 an edit of the validation script during its first phase made the running shell execute the end of
  the second phase (`records/2026-11-18-round-12/report.md`, section 10). Change a copy, or wait for the batch to end.
- **A change between the monitor's last check and the close** is registered at a step, not at a distance: the last
  frames of a descent differ by fractions of a millimetre in the hand's distance. The step comes from the unchanged run
  of the compared bundle on the same start: the step after which its skill looks (`L`), the step of the close (`L + 1`)
  and the monitor's last check not after the look (`m`), read from the public record by `$T/gap_check12.py RUN L M`.
  A change the host makes after native step `n` first shows in the frame of control step `n - 9`; the gap is
  `m < v <= L`. Positions: `m + 1`, the middle, `L` (`agent-b-checks/2026-11-18-round-12/design/make_offsets12.py`).
  A start with `m = L` has no gap: the monitor and the look read the same frame. Run the unchanged control first and
  compare before any change case of that start runs (`$T/frozen-test-r12.sh` does it).
- **Fresh starts need their own timing.** For a validation on starts never run, the previous bundle's unchanged run of
  each start comes first; the change cases are registered from it by the fixed rule, with the kinds and positions
  fixed in writing before (`design/make_offsets12v.py`, `design/register_changes12.sh`, `$T/validation-r12.sh A|B`).
- **A frozen-bundle test before a session** runs as development episodes of the frozen session (`dev.sh episode
  --session 000Mb --cases round-N --case NAME`); its cases are development cases from then on and their records may
  be handed to the actor. No development episode can be launched while a session is open (the ledger refuses it).
- **Operator's sentences about the interfaces as they are** go into the task text with `interface_notes`
  (`operator-tools/prepare-0016.py`); an episode has one name in a workspace whichever task it is of.
- **Reading a run of round 12:** `$T/run.sh r12_rows.py --json RUN...` (as `r11_rows.py`, and a displaced bound thing
  is also a change at a registered step of the thing under the hand; every look with the class of its evidence by the
  program's own record, through which camera, and the verdicts of a gate), `$T/r12_tables.py ROWS CASES --host|--public`,
  `$T/run.sh r12_outcomes.py ROWS CASES` (the six outcomes, each apart, for both bundles).
- **Planning analysis outside an episode** (CPU only): `records/2026-11-18-round-12/planning-analysis/`: the frozen
  declaration of a session with its own functions, the solver answered from recorded answers (`offline12.py`); a
  recorded search made again (`replay_first12.py`); what the unchanged planner finds when a generator offers every
  place (`enumerate12.py`).

Added with 0.18.0 (round 13, Agent A; the design files are in `~/friday-runs/agent-a-checks/2026-11-19-round-13/`):

- **A hand-over is checked on the CPU before any simulator run** when it changes how candidates are made:
  `offline/offline13.py` runs the composed program of a session in upstream's executor with the framework's planner up
  to its first search on a recorded public observation (recorded perception answers, the solver live on the CPU);
  `offline/verify13.py SESSION_D SESSION_B --live-ik` reads the registered verifications from the planner's rows;
  `verify13_detail.py`, `v3a_detail.py`, `v3b_detail.py` the details; `v5_contracts.py EARLIER REVISED` compares two
  hand-overs by their syntax trees and declarations (which functions send control steps, what changed).
- **How a frame is read under a place** is registered once and cut out of that script for every reader
  (`make_reading13.py` writes `reading13.py`): both cameras, the robot's own hand left out, the support's own level
  for a place on a raised surface.
- **Fix a reading before the data can be seen.** A registration written with one case in mind (the table) met two
  it had not foreseen (the cabinet top, the robot's hand). The addendum was registered while the session ran and
  before any file of its hand-over was opened; say so in the addendum, with the evidence (file times).
- **The steps after a session of round 13:** `$T/split13.sh SESSION`; the verifications; `$T/devset13.sh A SESSION`
  (unchanged development episodes), `design/changes13.sh dev` (the change cases from the hand-over's own unchanged
  runs, by round 12's rule through `make_offsets13.py`; `$T/gap13.py RUN` reads the gap without a fixed function
  name), `$T/devset13.sh B SESSION`; `$T/freeze13.sh` (the freeze rule read by `freeze_rule13.py`, the freeze, the
  validation cases and their addendum); `$T/validation-r13.sh A`, then `design/taken13.py scene|register RUN`
  with a reset-only audit and `design/changes13.sh validation`, then `$T/validation-r13.sh B`. The validation
  launcher stops at a refused check so that the order is kept when the stage is reopened.
- **Reading a run of round 13:** `agent-a-checks/2026-11-19-round-13/run.sh read/r13_rows.py --json OUT RUN...`
  (searches with their generation entries, the classes and ranks of what was chosen, what the frame shows under
  every executed set-down, the host's reading of the complete task), `read/r13_tables.py OUT` (rules C1, C2, R, the
  costs); the execution-change cases with `$T/run.sh r12_rows.py --full`.
- **A candidate that passes every check on the frame can still be a bad place to carry to.** The two runs of round
  13 that failed under the neutral order did so at `untested` places at the edge of reach. Read the host's
  evaluation of the carried thing, not only of the things around it.

Added with 0.19.0 and 0.19.1 (round 14, Agent A; the design files are in `~/friday-runs/agent-a-checks/2026-11-20-round-14/`):

- **The planner that checks collisions is a service of its own.** `$T/motion.sh selftest` plans on made-up points in
  one process (no service); `tmux new -d -s friday-curobo "GPU=0 $T/motion.sh serve > ~/friday-runs/motion-backend/service.log 2>&1"`
  serves on port 8118; `$T/motion_doctor.sh` asks seven things over HTTP (a self-test in one process does not find a
  fault of the web layer: the first service answered every request with the status of a refusal). The user is told
  before it is started. It runs in ASPIRE's `.venv-curobo` with the Warp of `.venv-behavior` first on the path
  (`~/friday-runs/motion-backend/warp-cu12-overlay`): the machine's driver does not run the Warp that environment ships.
  **Do not ask the service anything while an episode runs** (it takes one request at a time; a second gets no answer
  and the episode is told `unknown`).
- **After connecting a planner, measure on the first run whether the arm follows what was validated.**
  `agent-a-checks/2026-11-20-round-14/read/run.sh r14_rows.py RUN` prints for every checked trajectory how far the
  measured configuration was from the planner's path (`followed:`) and how near the carried thing came to anything
  observed; `read/tracking2.py RUN` the per-joint detail; `read/rate.py RUN...` how fast the arm turns a joint. Rows
  that say "validated, issued, completed" are not that measurement: under 0.19.0 they held in runs in which the arm
  was 0.15 rad off the validated path.
- **Framework code does not change while a batch runs.** Every episode is a new process and records the hash of the
  code it ran. A correction is developed test-first in a copy outside the repository (`fix/`, with its own
  `pytest.sh`) and copied in between batches (`fix/apply_0191.sh` refuses while an episode runs and when any file
  other than the correction's differs); the whole suite is then run in the working tree before the next run.
- **To skip queued runs without touching a running one**, use the run script's own checks: `one()` prints "not run"
  when a registered case or a service port is missing. Stopping the planner service while a run that never asks it
  is under way makes the script skip what follows. No file is ever put where a record would be. (`kill -STOP` shows
  no effect on processes on this machine; `kill -TERM` works.)
- **The offline check before a simulator run** (`offline/run.sh offline14.py PACKAGE_DIR TASK_DIR RUN [STEP]`): the
  first search of a hand-over under search policy 2 on a recorded public observation, with the planner live and no
  tool that sends a control step. It found the second defect of 0.19.1's first form before any corrected run. The
  script borrows the API's methods by name: a new method of `FridayApi.plan_motion`'s path has to be added there.
- **The steps of round 14:** `$T/derive_e0_14.sh` (the engineering baseline from a hand-over and `e0/make_e0.py`);
  `design/write_registration14.py`, `design/make_offsets14.py` (changes by action phase: the hand within a distance
  of a thing; `design/phase_check.py` shows where a distance falls on a start), `$T/dev.sh cases|round|round-ready`;
  `$T/devset14b.sh A`, `B`, then `design/taken14.py place RUN` and `$T/devset14b.sh C [LABEL [G13]]`;
  `read/run.sh r14_rows.py --json OUT RUN...`, `read/ready14.py OUT` (the registered criteria, clause by clause).
  After the session: `$T/split14.sh SESSION`, the offline check, the development episodes, the freeze, validation.
- **A criterion is not reworded after a run of its case was seen**, whatever the framework of that run. When a
  rehearsal shows that a clause is stricter than the user's sentence it stands for, say before the registered run
  how the gate will be applied, report the clause as it is registered, and tell the user in the notice.

Services: SAM3 (`pilot/serve_sam3.sh`, tmux `cap-sam3`, GPU 1, port 8114) is left running and is not
restarted without the user. PyRoki runs on the CPU only for the episodes:
`tmux new -d -s friday-pyroki "env -i HOME=$HOME PATH=/usr/bin:/bin CUDA_VISIBLE_DEVICES= JAX_PLATFORMS=cpu
<ASPIRE-v1>/.venv-pyroki/bin/python -m cap_harness.providers.pyroki.service --host 127.0.0.1 --port 8116"`,
`tmux kill-session -t friday-pyroki` afterwards. Molmo is not a dependency.

### Rules that hold (each from an instruction of the user or from something that went wrong)

- **Notice first.** Tell the user before a model session, a GPU run or a service start: which card,
  how much memory is free, which processes. The cards are shared: look at `nvidia-smi` each time,
  use the card that is free, and touch no process of anyone else or of the user's own jobs.
- **One model, one route.** `claude-opus-5-5`, effort `xhigh`, the Team subscription through the
  official client from the isolated configuration directory. No other model, no API billing, no
  extra paid usage. When a limit is reached or the login expires: save progress and report.
- **The allowance** is one number for the cycle (the ledger). It is raised only on the user's word.
  A session whose estimate does not fit is not started: report the remaining work and the estimate.
- **Host-only stays host-only.** Evaluations, scene definitions, registrations, seeds, references,
  operator documents (`docs/`, this README, reports, literature notes) never enter a workspace, a
  task text, a guide, a commit title or the memory index. Results are told to the user in chat.
- **Nothing task-specific from the operator**: no diagnosis, no value, no skill, no object, no order,
  no remedy in the harness. What the operator supplies is listed in every report.
- **The bundle hash covers `src/friday_agent/`.** Do not change a file there between the first
  episode of a bundle and its last check.
- **Validation cases** are registered before results, are refused as development starts, and their
  records are handed to no actor until validation is complete. A spare replaces an
  infrastructure-invalid run only.
- **Records are corrected by dated additions**, published messages by a new message of type
  correction. Earlier bundles, records and ledger lines are never rewritten.
- **Git.** Commit only when the user asks; named files only (never `git add -A`: the tree is shared
  and the other agent's untracked files are theirs); no rebase, amend or force; `[A]` / `[B]` prefix.
- **One operator at a time.** The ledger, the run root, the cards and `friday_agent/` are shared.
  Before an action that writes to any of them, the acting agent says so in its own message log
  (`docs/agents/agent-a.md`, `agent-b.md`) and reads the other's; it says so again when it hands back.

## Framework register

Changes that the framework makes to what a program is given, or to how upstream behaves. Each is a
decision of the implementation, not something an agent learned, and none may be counted as autonomous
agent learning. All entries: framework version 0.1.0, 2026-11-12, written by Agent A (Claude Fable 5.2,
the implementation model) under the user's instruction of 2026-11-12.

**Has the maintainer read the operator's diagnosis of the drawer examples? Yes** (Agent A wrote it,
2026-11-10). Nothing in `src/` encodes it: there is no drawer identity, no task threshold, no success
detector and no recovery answer in the framework. The words "drawer" and "cabinet" occur in the fake
environment and in one docstring that names the runbook.

| Entry | What | Why |
| --- | --- | --- |
| execution semantics | Upstream's action loops never receive the simulator's end flag and so never stop on it. `terminated` is never set in a public result; the end of an episode is `truncated` with a public reason. | The program has to judge completion by itself. **Numbers obtained through the gated adapter are not a reproduction of the upstream interface.** |
| episode identity | `seed` and `init_state_index` are withheld from the task context and the task metadata. | A program that can read which episode it runs in can answer per episode instead of from what it perceives. |
| settle steps and horizon | The settle steps of the reset are charged to the step budget. The native horizon must equal the declared one, or no episode is opened. | Plan 9.2, "a true stop"; runbook section 4. |
| tool notes | Notes appended to the documentation of the ten motion tools, of `step` and of `get_task_context` (budget fields `episode_max_steps`, `episode_steps_used`, `episode_steps_remaining`). | The results differ from upstream's; a program has to be told how. A correction of API documentation by the framework. |
| set_grippers | Upstream's adapter-level `set_grippers` is not used: it builds its command with the default embodiment and is refused by the adapter's own check. `CapApi.set_grippers` falls back to one `step`. | Generic engineering problem in upstream, worked around without changing ASPIRE-v1. |
| one bundle | A run is one bundle hash. A monitor's validation holds for the bundle hash it names and needs a reference to its record; anything else is `stale` or `unvalidated`. Validation status is not part of a monitor's identity. | Plan 9.2, "versions and inputs". |
| monitors | A monitor is loaded from source text with no tools, and loaded again at every reset. A monitor without source cannot be part of a run. | Its judgement comes from the declared public inputs; nothing it keeps outlives an episode; its code can be versioned. |
| executor | The run entry calls upstream's `ProgramExecutor.execute_program` on its own `ToolRegistry` instead of `run_program_with_api`. | The entry takes the program as text (hashed into the bundle) and compares the registered tools with the manifest before the program runs. The executor itself is upstream's, unchanged. |
| declared versions | `MonitorSpec.api_and_code_versions` is recorded and hashed, not enforced. | Enforcement is the bundle hash. |
| skill model (0.8.0, 2026-11-14) | An episode of a skill model has one entry: the framework's planner, called once at the end of the composed program. The planner, its estimate rule (reliability `(support + 1) / (support + counterexamples + 2)`, product over conditions), its two orderings, its bounds, the interface and its check are the framework's and are the same for every task. Every skill, role, parameter, candidate, condition, effect, check and number of a model is the actor's. The guide's example is about three joints of an arm in which one skill establishes a condition of another: it shows the form, and it is counted as supplied by the operator. | The user's instruction of 2026-11-14 (about 20:55 CST), items 3 and 4: the model has to be consumed by the run-time decision; the harness may provide the generic search and the interface checks. |
| scene variation (0.8.0, 2026-11-14) | A plan can name a registered variation of the scene: a task definition file of the host that replaces the suite's own for that episode (`SceneVariantRegistry`). The task, its language, its goal and the benchmark's criterion are the suite's. Neither the file nor its label is in a public record. | Item 5 of the same instruction: situations that exercise a real decision, registered before results, set up by the host. |
| limits of round 5 (0.9.0, 2026-11-15) | From round 5 on an episode of the drawer task has 3,000 control steps in place of 2,000 (and the same native horizon), its monitors may make 300 perception requests in place of 200, and four bounds of the search are raised: skills in a sequence 3 to 5, generator calls of a pass 24 to 120, solver calls while searching 60 to 120, executed skills 4 to 6. The values are in the campaign configuration with an amendment entry each, and `development` builds every plan from them. The planner's code is unchanged. | The user's instruction of 2026-11-15, item 3: generic resource limits may be adjusted when the change is registered before collection and is the same for the earlier and the revised model. A sequence that handles two objects with the present skills has four skills and about 2,300 steps; the earlier limits did not permit it. **A result under these limits is not comparable with a result of rounds 1 to 4 as a measure of a model: more steps, deeper search and more attempts were allowed.** Earlier results stay under the limits their records name. A declaration that an actor sized for the earlier limits (the frozen monitor of round 4: 100 requests per feature) keeps its own share and runs out of perception after its hundredth check. |
| perturbation (0.9.0, 2026-11-15) | A situation can carry a registered perturbation: the host changes the simulator's state once during the episode. It reads the state to decide when and writes it to do so; a program is told nothing and sees it only through its cameras and its gripper. | Item 4 of the same instruction: a recovery probe "through an observable execution failure" of an unchanged frozen bundle; a start alone does not make an execution fail at a chosen point. **It is an intervention of the experimenter, not something that happens to a robot by itself, and the host's evaluation of effects on objects in such a run contains a descent the host caused.** |
| revision task (0.9.0, 2026-11-15) | An actor session can be scoped to revising the skill model it handed over before. Its task says truthfully that the number of things in the scene and how they are arranged can differ from start to start, names the kinds of thing a discrepancy can concern (what was perceived, a binding, a condition, a predicted effect, the composition, the execution) without saying which, asks for changes of the model, of the execution and of the monitor apart, and names the limits that were raised with what they were. `out` starts with the whole last hand-over, the declaration included. | Item 5 of the same instruction. The six kinds are the user's own list. A test holds the operator's words about the scene and about this round's situations against the text. |
| follow-up to round 5 (0.10.0, 2026-11-15) | The allowance is 6,000,000. The configuration holds a sixth round on the terms of the earlier ones and a section `follow_up`: six frozen episodes on three newly registered starts and one attribution comparison without a model session, in a window of the frozen-check stage that is opened once more (`development stage-reopen`, an operator's entry; the window that ended stays on record), then one focused actor session with its validation. The limits of an episode, of the monitors and of the search are those registered for round 5. | The user's follow-up instruction of 2026-11-15, 09:49 CST, items 3 to 6 and 8: the windows, the allocation and the stopping rules are registered before launch; earlier windows stay unchanged; the raised allowance does not widen what is tested. **A bundle frozen under 0.9.0 is not this framework's bundle: its hash covers the code. The two bundles of round 5 are therefore run from a worktree of the commit they were frozen under (`147f194`).** |
| allowance (0.10.1, 2026-11-15) | The allowance is 10,000,000 (one more step in `budget.amendments`, from 6,000,000). `budget.report_to_user_at_tokens` is 9,000,000; the ledger's summary carries it and `report_to_user_due`. Nothing else is changed. | The user's instruction of 2026-11-15, about 19:28 CST, item 1: "This adds 4M tokens; it does not reset the ledger"; "Do not impose small arbitrary allowances on individual sessions. Estimate usage, reconcile actual consumption, and report again around 9M cumulative usage. The allowance is a ceiling, not a consumption target." The step is a change of the campaign contract in `src/`, so it is a version of its own and is not in the tree whose hash the records of round 6 carry. |
| shifted object (0.10.0, 2026-11-15) | A second kind of registered perturbation: at a registered native step the host moves a standing object that nothing lifts by a registered offset and leaves it at rest. A program and its monitor are told nothing; the next look shows the object away from where it stood. | Item 6 of the same instruction: the validation of a revised monitor includes a positive control with a genuine, unintended displacement of an object, so that raising fewer alarms by no longer watching cannot count as success. **It is an intervention of the experimenter: the host's evaluation of effects on objects in such a run contains a displacement the host caused, and the run is read for what the monitor reported, not for the primary outcome.** |
| judgement task and compact evidence (0.10.0, 2026-11-15) | An actor session can be scoped to what its monitor judged in the runs of its bundle (`prepare --judgement`). Its task asks it to establish from the records which deviation events the scene supports and which effects went unreported, to diagnose the errors and to revise the monitoring while it still reports real adverse effects; it requires the evidence, the proposed changes and the expected outcomes before anything runs, and says truthfully that the revised monitor is run again on the handed records and in new runs in some of which such an effect happens. Its workspace gets `evidence.md` (one line per handed episode) and `evidence/<episode>.md` (one line per check of the monitor), made from the exports only. | Item 5 of the same instruction: relevant public records, the actor's own artifacts and the protocol's feedback only; no diagnosis of the operator, no prescribed way to decide and no repair made for the actor; a compact evidence package with details available on demand (item 8). The text says which kinds of thing a judgement can concern (its inputs, what it keeps between checks, its rules) without saying which. A test holds the operator's words about the scene, about the situations and about what the operator found in the monitors' judgements against the text. |
| attribution of the host's changes (0.11.0, 2026-11-15) | Host side only. When a run carries a registered perturbation, the evaluation of the objects is also written with the host's own change taken out (`disturbance.attribute_host_changes`): the changed object is read as two objects, before and after the change, and only what happens apart from the host's step is attributable to the robot. The summary and the outcome rows say whether the registered change was applied (`registered_change`). Nothing a program or a monitor is given changes. | The user's instruction of 2026-11-15, about 19:28 CST, item 6: "host-induced perturbations must remain distinguishable from effects caused by the robot". |
| own account, review role, compact evidence, skill package (0.12.0, 2026-11-15) | A skill model may define `conclude`: the planner calls it once at every ending, in a phase that sends no control step, and records what it returns (the task, each requirement, a revision request with pointers). No decision reads it and nothing is started by it. A revision task can say, truthfully and in general, that a scene can change while the robot works (`--scene-changes`) and can require the account (`--require-account`). An offline role `skill_reviewer` is given a hand-over and compact evidence, runs nothing and hands over findings, claims and validation requirements. A skill package is reusable skill code selected from a hand-over as it is, and what a later session made of each function is recorded. The planner's search, the limits and the bounds are unchanged; a model without `conclude` runs as before, row for row. | The same instruction, items 3, 5, 6 and 7: "An evidence-linked revision request can be an output of this round"; "Add a lightweight offline skill-review and curation responsibility, invoked when useful"; "Record separately what it reused, parameterized, added, or rewrote." |
| reuse step (0.13.0, 2026-11-16) | The campaign names an eighth development round, on the terms of the seventh with four development episodes in place of three, and the terms of a reuse step (`closed_loop.reuse_step`): the task, where the package comes from and who selects it, what a fresh actor is and is not given, what is recorded apart, and that no comparison without the package is run. Nothing a program, a monitor or a skill model is given changes, and the planner, the limits and the bounds are those of 0.12.0. | The user's instruction of 2026-11-15, about 19:28 CST, items 7 and 8: "Follow this bounded experiment with reuse on one nearby task"; "Register episode limits and the experimental window before collection, separately from the token allowance." The extra episode is the operator's look-only collection of a task that has no record. |
| the monitor's contract in the reuse task (0.13.1, 2026-11-16) | The task of a fresh actor with a package now says what the task of every other first session says: the monitor judges, during the episode, whether the task is complete and is what declares it, and the program has to keep sending control steps while the monitor looks. A later session of an actor that was given a package is told it once more (`reuse_round.completion_note`). Text only. | An omission of 0.12.0 and 0.13.0, found when the first fresh actor's development episode ended with its goal observed and nothing declared: its monitor never asked for `declare_done`, which nothing had told it to do. |
| local names in the reuse record (0.13.2, 2026-11-16) | The static record of what a session did with a package no longer takes a function's parameter or a name it binds for a use of a package function of that name. Nothing that runs an episode changes; a package is selected and copied as before. | Found in round 8: a local variable `carry_plan` in a session's code made the record count five functions (50 lines) as reused that the session does not use. |
| the grounds of a cancellation (0.14.0, 2026-11-16) | When a monitor's request cancels an action, `error.details["monitor_request"]` of that action's result, the public row `monitor_request` and a single step's `diagnostics["monitor_request"]` carry what the monitor said in that judgement: `judged_at_step`, `goal_status`, `progress_status` and its `deviation_events` (the first 8; an event longer than 600 characters or nested more than 8 levels as its text, cut). Upstream's public view drops some entries of a mapping by their key; the keys it will drop are named under `entries_not_passed_to_a_program`. | A correction of the framework, found before round 9: a program learned which monitor had asked and not why, so "cancellation and reason propagation" (the user's instruction of 2026-11-16, item 4) stopped at the name of the monitor. What a program does with a reason stays the program's. |
| how an episode ended (0.14.0, 2026-11-16) | The planner's `end` row, its result and the `end` a model's `conclude` is given carry `episode_end`: the public reason by which the episode ended when it ended while the program ran (`declared_done`, `step_budget`, ...), and nothing when the planner ended by itself. The text of `why` is unchanged. | A correction of the framework ("termination reporting", the same item): round 8 froze a bundle on an end row that said "the episode ended" where the episode had been declared done. |
| the newest limit changes (0.14.0, 2026-11-16) | `development.limit_changes` tells the amendments of the latest round that amended anything (or of a round that is named), and no longer the last amendment of each of the three lists whichever round it was of. | A correction: once the limits of an episode are amended in a later round than the bounds of the search, the earlier form would tell an actor of a change of the bounds that is not new. |
| the origin of a tool call (0.14.0, 2026-11-16) | The program worker sends, with every tool call, the functions of the program on the call stack (outermost first, each with its line; at most 12), and the public record keeps them as `call_origin`. An export has them in `trace/other-events.jsonl`. `skill_package.execution_record` reads from them, for each executed skill, which functions sent its control steps and whether each is in a package or in the task's own program. | The instruction of 2026-11-16, items 3 and 6: reuse is verified "through execution evidence", and "calling shared helpers alone should not count as reuse of the core manipulation skill". A count of calls in the source cannot tell a skill of the package from a skill that calls its helpers. |
| a package shared by several tasks (0.14.0, 2026-11-16) | `skill_model.json` of a package holds the entries of the declaration for the skills it shares; a task's declaration takes one by `{"shared": "<name>"}` and the host writes the entry in as it is (`skill_package.expand_declaration`, `development.declaration_of_session`); a task may add only which of its conditions rest on an effect. A task's part may not define a function of the package again or bind one of its top-level names again (`development.shared_refusals`). `shared_round` prepares a session for several tasks at once and splits its hand-over into one registered package and one session directory for each task; a frozen record names the package by the digest of its manifest and of its entries. `skill_package.remainder` and `package_diff` are the two static helpers. | The same instruction, items 3 and 6: "freeze the shared implementation for validation across tasks"; "Test both tasks using the same frozen shared skill implementation and model". What is shared is the same by construction, and not by a comparison afterwards. |
| limits of an episode from round 9 (0.14.0, 2026-11-16) | 4,500 control steps and 450 perception requests of the monitors; a ninth development round of six hours and fourteen development episodes; the terms of the round under `closed_loop.shared_revision`. A declaration's own shares are not changed by the framework. | The same instruction, item 5: the user's numbers, "registered before collection and applied equally to compared bundles"; earlier results stay under their limits; nothing extends a limit during an episode. |
| a change during a motion (0.14.0, 2026-11-16) | A third kind of registered perturbation, `standing_object_shifted_in_motion`: once the hand has travelled a registered distance from where it was when the program started, and the named object stands at rest, it is moved by a registered offset and left at rest. Host-only, like the other two kinds. | The same instruction, item 7: "one small, feasible case requiring a response to a change during execution". A change at a registered step falls wherever a bundle happens to be; this one falls while its first motion is under way, whatever step that motion starts at. |
| a change on approach (0.15.0, 2026-11-16) | A fourth kind of registered perturbation, `standing_object_shifted_on_approach`: once the hand has come within a registered distance of a thing (`approached`, `within_m`), a standing thing (`object`), which can be that thing or another, is moved by a registered offset and left at rest. The condition is on where the hand is relative to a thing, not on a step or on the hand's travel from its start. Host-only: nothing of it reaches a role, a program, a monitor or a public record. | The user's instruction of 2026-11-16, about 19:25 CST, item 2: "a relevant change occurs while the shared skill is executing, after its last relevant check". A step would tie the change to one bundle's timing; a distance ties it to the approach. |
| the tenth round and its terms (0.15.0, 2026-11-16) | `development_clock.rounds`: round 10, six hours, fourteen development episodes. `closed_loop.interruption_response`: one primary situation with two controls, the counterexample from the bundle frozen in round 9, nothing of ours supplied, six links scored apart, validation on starts and change timings handed to no role, a regression set for both tasks, at most two hand-overs. | The same instruction, items 2 to 7; registered before collection. |
| what a round is for, in a later session's task (0.15.0, 2026-11-16) | `shared_round.shared_text` and `prepare_shared_workspace`: `round_focus` quotes the user's sentences under a heading of their own, with one line that says what "harness" and "agent-generated artifacts" are; `read_against_requirements` asks a later session whose hand-over ran to read every run against what the user requires as well as against its predictions and to name the observations that justify each change. Both are recorded in the host's record of what was handed. The text names no thing of a scene, no run, no cause and no remedy. | The same instruction, item 3: "Ask it to diagnose the failure, identify unsupported assumptions, propose revisions, and predict their effects. ... It should explain which observations justify each change." |
| the eleventh round and its terms (0.16.0, 2026-11-17) | `development_clock.rounds`: round 11, six hours, sixteen development episodes. `closed_loop.execution_validity` in the approved terms and in `configs/campaign-w0.yaml`: the capability that is required, the two kinds of response that count (preventing the next action, interrupting the action in flight; neither is required), and what is reported apart. Nothing that runs an episode changes, and no interface is added. | The user's instruction of 2026-11-17, 01:28 CST (D57), items 3 to 7. |
| the limits as they are, and missing interfaces, in a session's task (0.16.0, 2026-11-17) | `shared_round.shared_text` and `prepare_shared_workspace`: `limit_notes` puts the operator's sentences about the limits under "About these limits:" and records them in the manifest with their source (`operator`); `interface_gaps` adds a paragraph that asks a session to write, under the heading "Missing interface", exactly what cannot be done with the interfaces as they are and the smallest general extension that would provide it, instead of working around one. The text names no thing of a scene, no run, no cause and no remedy. | The same instruction, item 6: "If a genuinely missing generic interface blocks a justified approach, identify the exact limitation and the smallest proposed extension before expanding the scope", and "Do not silently introduce it or route calls through another interface merely to evade the allowance". |
| the twelfth round and its terms (0.17.0, 2026-11-18) | `development_clock.rounds`: round 12, six hours, twenty development episodes. `closed_loop.shared_skill_gap` in the approved terms and in `configs/campaign-w0.yaml`: a frozen-bundle test before any actor session, with the change after the monitor's last periodic check and before the close and with controls in which the target is still there; at most one revision by the actor, and only if that test reveals a failure; validation of a frozen revision on fresh cases in both tasks with six outcomes read apart; the point at which the round stops; what stays deferred. | The user's instruction of 2026-11-18, 00:16 CST (PROJECT.md D58), items 2 to 8. Registered before collection; nothing that runs an episode is changed. |
| facts of the interfaces as they are, in a session's task (0.17.0, 2026-11-18) | `shared_round.shared_text` and `prepare_shared_workspace`: `interface_notes` puts the operator's sentences about the interfaces under "About the interfaces as they are:" and records them in the host's manifest of what was handed. They name no thing of a scene, no run, no cause, no value and no remedy, and they ask for nothing. | The user's instruction of 2026-11-18, item 3: "accurate interface documentation". The guides give the calls that take a camera name without a description, and none says which frames a call reads. No interface is added. |
| a pool of candidates (0.18.0, 2026-11-19) | `isolation/planner.py`: a skill that declares `pool` hands the planner its whole bounded pool (at most `max_candidates`), in the order the model prefers, and the planner makes the restriction of a pass: in the model's order under `guided`, in the order of the keys under `neutral`. A candidate of a pool may carry `cost_steps` of its own; an entry with `rejected` is recorded with its reason and never considered; every call of the generator is recorded in the pass that made it (`generation`: asked, returned, the pool with ranks and costs, rejected, cut beyond the bound, solver and perception calls), and every candidate that is considered says its `pool_rank`. `skill_model.py` accepts `"pool": true` for a skill and writes it into the composed program only where it is declared. A skill without the entry, and a model without a pool, run as before, row for row. | The user's instruction of 2026-11-19 (D59), item 4: "Keep the planner unchanged where its interfaces suffice. If candidate-dependent information requires an interface extension, document and version the smallest necessary change separately from the actor's learned revision." Two things did not suffice: a generator restricted its own list, so its order decided which candidates a restricted pass saw under both orderings (the neutral arm of the comparison of item 6 would have been restricted by the model's preference); and a skill had one cost whatever it was bound to (the 36 complete plans of the planning analysis of round 12 all cost 2310). Everything else the instruction asks of the planner was there. Not an actor's revision: no model declared a pool when this was written. |
| the bound on solver calls of observing and searching (0.18.0, 2026-11-19) | `skill_search.bounds.max_solver_calls`: 120 to 360 from round 13 on, with an entry under `bounds_amendments`; the other bounds are unchanged. | The same instruction, items 5 and 6: explicit bounds and recorded costs, equal within each comparison. With one candidate for each thing the planning of an episode asked the solver at most 32 times on record; one search of the frozen model over its five places asked it 63 times, and an episode makes four or five searches. A solver call took about 3 ms on record. Registered before collection, the same for every bundle that is compared. |
| the thirteenth round and its terms (0.18.0, 2026-11-19) | `development_clock.rounds`: round 13, six hours, twelve development episodes. `closed_loop.placement_candidates` in the approved terms and in `configs/campaign-w0.yaml`: what is borrowed from ASPIRE and how it is handed, what the actor revises, what stays, the five verifications on the CPU before any simulator collection, the two comparisons, the regressions, what is reported apart, the allowance. | The user's instruction of 2026-11-19 (D59), items 2 to 8. Registered before collection. |
| what a session can be handed (0.18.0, 2026-11-19) | `shared_round.shared_text` and `prepare_shared_workspace`: `references` (material from outside the project that the user allows, named with what it is and its source, under a heading of its own that says it is no requirement and asks for what was adapted to be told with its source; kept in the host's record as given by the operator); `candidate_pools` (the guide's section 13, `skill_round.pool_guide`); `executed` (in the compact evidence, `executed-<skill>.csv`: every execution of a named skill with the parameters of its binding beside how it ended and how it was judged, `evidence.executed_rows`); `extra_evidence` (files the operator made from public records with the public tools, each named with what it is); `focus_names_things` (the line under the user's quoted sentences says that a sentence names a thing as the tasks do, in place of saying that none does). | The same instruction, item 2 ("Give the actor the relevant excerpts as reference material and record this external assistance") and item 3 ("Audit the public inputs first"; "Experience should generalize through relevant scene and action properties"). The texts name no place, no value and no way to make or order candidates. |
| a margin below the allowance (0.18.0, 2026-11-19) | `roles.RoleRequest.stop_margin_tokens`, `development.run_actor(..., stop_margin_tokens=)`, `dev.sh actor --stop-margin-tokens N`: the launcher stops a session as soon as less than the margin is left of the allowance (`stopped_before_allowance`), where a stop at the allowance has already crossed it by the message that reached it. 0 is the behaviour of before. | The same instruction, item 8: "Keep the cumulative token limit at 10,000,000." With 587,082 left and sessions of about 500,000, one message beyond the allowance would have crossed the ceiling. |
| a contract of the public tools (0.18.0, 2026-11-19; a test, no code) | `tests/contract/test_monitor_perception.py`: a program can put the whole frame of a camera into the robot's frame with `mask_to_point_cloud` (a comparison of the depth frame, or a list of rows, as the mask) and crop it. The interface is upstream's; nothing was added for it. | "Audit the public inputs first." It is what makes a scene readable beyond the masks of a prompt. |
| a planner of motions that checks collisions (0.19.0, 2026-11-20) | `motion.py` (the client: ASPIRE's `CuRoboProvider` asking once, with what a request can say besides upstream's), `motion_service.py` (Friday's service on ASPIRE v1's cuRobo V2 provider: the carried thing as at most four spheres attached for one request, `absent` things, a held orientation, the arm's points removed where it was seen, a refusal with a kind). Upstream's service, client, scene and tools are used as they are; ASPIRE-v1 is not modified. | The user's instruction of 2026-11-19, about 23:50 CST (D60): "Use the existing ASPIRE interfaces and cuRobo where suitable ... including the carried object in collision checking. No additional sensors or hidden simulator state." Engineering; nothing of it is learned by an actor. |
| three verdicts (0.19.0) | `validated`, `refused` (the planner's own answer), `unknown` (a timeout, no service, a request that could not be read, a plan that could not be used). A timeout is never a refusal. | "A timeout is not proof of permanent impossibility." |
| what `plan_motion` and `execute_trajectory` add (0.19.0) | `FridayApi.plan_motion(..., carried=, absent=, hold_orientation=)`; a trajectory the checking planner issued is sent through the same gate, step by step, and at most once (a second call is refused); public rows `motion_plan` and `motion_execution` for every request and every trajectory sent. An episode without the planner runs as before, row for row. | "All trajectories must retain Friday's step gate, monitoring, cancellation ... Cancellation must discard the remaining motion; do not silently resend it or fall back to unchecked interpolation." |
| search policy 2 and a skill's `validate` (0.19.0) | `isolation/planner.py`: the option `policy` (`{"version": 2, "max_validations": N}`), versioned apart from the bounds; `skill_model.py`: the optional entry `validate(facts, binding)`. The first step of the chosen sequence is validated before it is executed; refused: the next complete sequence, then one widening; unknown: set aside for that search only; all refused: nothing is executed. Without the option the composed program is, to the byte, what it was. | "The selector does not certify feasibility. If a candidate produces no validated motion, search must be able to consider alternatives within a bound ... Version any search-policy changes separately." |
| the fourteenth round, its terms and the sixth amendment of the allowance (0.19.0) | `development_clock.rounds`: round 14, twelve hours, thirty-six development episodes; `closed_loop.motion_validation`; `skill_search.policy` and `skill_search.motion`; `budget.shared_tokens` 10,000,000 to 15,000,000 with every earlier charge retained (ledger line 189). | D60, the second decision and the scope of the round. |
| what a session is told of validated motion (0.19.0) | `skill_round.motion_guide` (section 14 of the guide), `prepare_shared_workspace(validated_motion=)`, the part `motion` of a compact digest (`evidence._motion`). They say what the interfaces do; they name no thing of a scene and no remedy. | "Give the actor public candidate, planning and execution records without our diagnosis or a prescribed repair." |
| the pace of a checked path (0.19.1, 2026-11-20; a correction) | `api.paced`, `CHECKED_STEP_RAD` (0.005 rad): a path the checking planner issued is cut into steps the arm can follow, on the straight pieces between the planner's own waypoints and from the plan's own start; what is digested, sent once and told in the rows is the paced path (`waypoints`, `planned_waypoints`, `step_limit_rad`). A plan that was not checked is upstream's, as before. | Found by the operator on the first simulator run of round 14: upstream sends one waypoint per control step and waits at the end, the arm turns a joint by about 0.008 rad a step, the planner's waypoints were up to 0.035 rad apart, and the arm was up to 0.15 rad away from a validated path while "validated, issued, completed" held. |
| code hashes | `tree_hash` covers `*.py` below a package. Data files (robot descriptions, default configurations) are outside it. | Stated so that the hash is not read as more than it is. |
| end by record failure | A row that cannot be written, host or public, ends the episode and makes it invalid (`record_failed`). | An episode that cannot be accounted for is not counted. |

Entries of framework version 0.2.0, 2026-11-13, written by Agent A (Claude Fable 5.2) under the user's
instruction of 2026-11-13. None of them encodes anything about a task, and none is agent learning.

| Entry | What | Why |
| --- | --- | --- |
| process separation | The program and the monitors of a run execute in sandboxed worker processes; the host runs the tools. `run_episode` has no in-process path. | Upstream says that process isolation is required for untrusted code; on 0.1.0 a program read hidden state (the regression in `test_public_boundary.py`, which passes since). **Numbers obtained this way are not a reproduction of the upstream interface.** |
| what a program can pass and receive | Arguments and results cross the wire format: plain values, numeric arrays, upstream's contract records. A function, an object of another class or an array of objects is refused: as an argument the program gets a `TypeError` and the call never reaches the host; as a result the episode is invalid (`tool_result_not_sendable`). | Decoding must run no code of the sender. In one process a program could pass any object. |
| exceptions of tools | A built-in exception of a tool reaches the program as its own class and an `ApiError` as itself; any other class arrives as `RuntimeError("<Class>: <text>")`, text cut to 2,000 characters. | Classes are rebuilt by name from a fixed set. |
| monitors as source | A run takes monitors declared by their source (`declare_monitor`); one that was loaded in the host process is refused. Sources are loaded in the monitor worker before the reset (a refused or never-ending source refuses the run) and again at the reset. | Loading executes the module-level code of the source. |
| monitor state and output | A monitor's short-term state lives in the monitor worker. What a monitor prints goes to the host's worker log, not to the program's `stdout` (as it did on 0.1.0). The error of a monitor is reported by its type name, restricted to an identifier. | The channel carries messages only; a printed text is not a judgement. |
| process deadlines | Worker start, monitor loading, each monitor judgement, the program as a whole, and each message to a worker have deadlines in real time; a passed deadline kills the worker. A program that is stopped ends the episode by the wall clock (valid episode, program error `timeout`). A judgement that is stopped is `unknown` (`monitor_error:WorkerTimeout`), later ones `monitor_error:WorkerLost`. The program's wall clock is `ProcessLimits.program_s` or the episode's wall clock; a run without either is refused. | Plan 9.2 "a true stop"; the user's instruction of 2026-11-13. |
| program row | `program_end` carries `ending` (`result`, `timeout`, `lost`, `protocol`) and `tools_served`, the tools the host ran, in order. A trace of the worker that differs from it makes the episode invalid (`program_trace_mismatch`); a worker that breaks the protocol ends the episode (`worker_protocol_violation`). | What the worker reports of itself is not trusted. |
| records on disk | Public and host rows are written as JSON lines with arrays in archives, by `rows.py`; enumerations as their values, records as objects with `$type`. | The first trace needs a record that outlives the process. A format decision of the framework, to be revisited when real traces show their size. |
| evaluation | `evaluate_run` compares the declaration with the native success predicate after the episode. | Runbook section 3.2. It is host-only and is not an input of any role. |
| role sessions | A role runs as `claude -p --restricted` with file tools only, `--system-prompt` (the client's default prompt is replaced), no MCP, no skills, permission prompts denied, its own configuration directory, in a sandbox with fixed paths (`/work`, `/home/role`). | Runbook section 4, item 4. |

Entries of framework version 0.2.1, 2026-11-13, written by Agent A (Claude Fable 5.2) after the
subscription rehearsal. Each corrects documentation the framework hands out or a generic engineering
problem; none encodes anything about a task, and **none is agent learning: the actor of the rehearsal did
not find or fix any of this.**

| Entry | What | Why |
| --- | --- | --- |
| names of the language | The texts a role is handed say which names a program and a monitor have: upstream's 25 built-in names, its six data classes, `import math`, the statements its validation refuses, and examples of names that are not given. Provenance: read at run time from ASPIRE v1.0 `cap_harness.runtime` (`_SAFE_BUILTINS`, `_SAFE_CONSTRUCTORS`, `ALLOWED_IMPORTS`, `_ProgramValidator._forbidden_nodes`); a test fails when the text and the executor disagree. | Upstream documents none of this; its own agents can run a program and read the error. An offline role here cannot run code. In the rehearsal the actor's monitor called `isinstance` and failed at every step. A correction of API documentation by the framework. |
| undefined names of a monitor | A monitor source that reads a name which it does not bind and the executor does not give is refused when it is declared and by the monitor worker before the reset, with the names. Programs are not refused for this: a program may catch the `NameError` of a name it tries, as upstream allows. | Such a monitor loads and then fails at every call. The check runs no code of the source (`symtable`). |
| text of a monitor's error | The public monitor row carries `validity.error`: class, one printable line of at most 300 characters, line in the source. The reasons keep the class as an identifier. What a worker sends is checked on the host; an error of the host about a worker (lost, stopped) carries no text. The text is the monitor's own, as its `evidence_refs` are: it is not a statement of the host. | The role that revises a monitor has to see what failed. In 0.2.0 only the class was told. |
| effort of the requests | After a session the launcher moves the client's transcript to the host's session directory and records the models and efforts of the requests in it; another effort than the campaign's ends the session as `effort_mismatch` and stops the cycle. | The user's decision that the actual effort is recorded and no setting is switched silently. The transcript's format is the client's own (seen with 2.1.323); when it cannot be read the effort is recorded as not known. |
| output estimate | The usage added up from a stream takes as output the larger of the stream's count and an estimate (announced thinking plus shown characters / 3). It is used to stop a session at the allowance and to charge a session that was stopped; a session that returns its usage is charged that. | The stream's own count leaves out nearly all output (measured in the rehearsal). |

Entries of framework version 0.2.2, 2026-11-13, written by Agent A (Claude Fable 5.2).

| Entry | What | Why |
| --- | --- | --- |
| a second rehearsal | The approved configuration names two rehearsals (`APPROVED_W0`, with its source). The ledger of the cycle carries the operator's entry of the approval; a rehearsal starts only while the ledger and the configuration name the same number, and a further one needs both. A rehearsal can use the ledger of the cycle from a run directory of its own, and a run directory that was used is refused before the ledger is asked. | The user's ruling of 2026-11-13 ("2. Do it"). One cycle has one ledger; its first line is never rewritten. |
| what follows a declaration | The monitor guide says that after a `declare_done` the action in flight is cancelled, the arm is held for `confirm_hold_steps` steps without any monitor call, and the declaring monitor is asked once more (`forced: true`); and that a monitor is called on the steps of the program's actions. | The guide said "called once after every control step", which is not what the adapter does during a hold; the report session of the second rehearsal noticed. A correction of documentation by the framework. |

Entries of framework version 0.3.0, 2026-11-13, written by Agent A (Claude Fable 5.2) under the user's
instruction of that day (LIBERO integration, preflight, first collection). None encodes anything about
a task and none is agent learning.

| Entry | What | Why |
| --- | --- | --- |
| the simulator's state, for the host | The gate hands the simulator's whole state to the host sink: after the settle steps, with its SHA-256 and the table of the scene's joints, and after every step. Nothing of it is public. The gate chooses no joint. | Runbook section 4 (initial-state identity) and 7.2 (the host's motion reference is computed from the host's record). |
| provider calls | The host calls the providers for a program; each call is one public row (`provider_call`). Provider set of the first task: SAM3 for segmentation, PyRoki for inverse kinematics, upstream's interpolation and composed pose planning; no grasp provider, no cuRobo. A tool that needs a provider that is not there returns upstream's own error. | Runbook sections 1, 4 and 5 ("perception requests and returns are kept"). The numbers obtained are those of this provider set. |
| one plan, one episode | An episode on the real simulator is run from an `EpisodePlan` that names the task, the initial-state mode, the seed, the program by its SHA-256 and the limits. The simulator's horizon is 2,000 for every plan; a run on another checkout of upstream than the pinned one (`fa00f0e` with patch 0001 and nothing else) is refused; the rendering device has to be named by the operator. | Runbook section 4, items 1 and 2, and section 6 ("the entry sets and checks the native horizon"). |
| the development clock | It is started by the ledger immediately before the first reset of a plan of purpose `development_collection`, after every refusal that needs no reset. | The user's decision of 2026-11-12, item 4: the earlier of the first offline model call or the first development reset. |
| the motion reference | A development collection is refused until the host's motion reference (joint, sign, unit, tolerance, public window) is registered, host-only and written once; summaries carry its digest only. | Runbook section 7.2: fixed before the first development trajectory. The values are the operator's, provisional, and are not in this repository. |

Entries of framework version 0.4.0, 2026-11-13, written by Agent A (Claude Fable 5.2) under the user's
instruction of that day (the five updates of D41). None encodes the identity of a drawer, a success
criterion or a recovery, and none is agent learning.

| Entry | What | Why |
| --- | --- | --- |
| inspection export | A public record is exported for a role with file tools in the layout of ASPIRE v1's recorded runs; keyframes and overlays are written by upstream's own recorder code. No outcome, no evaluation, no depth, no video. | D41 item 1. An actor cannot open the array archives of a record. |
| caption strip and check code | Every exported image gets a strip below the unchanged frame (keyframe, call, step, simulator time, camera) and a four-character code that exists in the pixels only; the host keeps the codes. | D41 items 1 and 5: step and time references on the images, and a way to tell that an image reached a session that does not rest on what the session says. |
| call index | Step rows, monitor rows, provider calls and feature requests carry the index of the tool call the host was serving (the index the program's own trace gives the call). | So that an export links steps and requests to calls from the record instead of by their order. |
| camera calibration as monitor inputs | `camera.<name>.intrinsics` and `camera.<name>.pose`. | D41 item 2: without them a frame cannot be related to the robot's frame. |
| features computed by the host | A declaration may ask for `segment_text_geometry` on a camera with a text prompt; the host computes it on the frames of that monitor's checks with the program's own perception tools. The prompt is the declaration's, the choice among candidates is the monitor's; the framework chooses neither. | D41 item 2. Runbook section 2 ("low-frequency SAM3 re-localisation and public geometry", computed on frames actually taken). |
| limits of monitor perception | 200 requests an episode, 5 s a request, 5 control steps between checks that ask for perception; refused before the reset when a declaration asks for more. | D41 item 3 ("within the established resource limits"). The operator's provisional values, from two measured requests (0.62 s, 0.82 s). |
| array reductions in the workers | Before a source runs, a worker makes the first call of `min`, `max`, `sum`, `mean`, `std`, `var`, `any`, `all`, `prod`, `argmin`, `argmax`, `cumsum`, `cumprod`, `ptp`, `trace`, `nonzero`, `round` and `clip` itself. | A generic engineering problem: in upstream's executor the first such call made by a source fails for want of an import function. Found on 2026-11-13 by the contract test of camera inputs, before any episode had met it. A method that is not listed may still fail. |
| monitoring parameters | The campaign configuration says that thresholds, windows, confirmation rules and perception schedules are set by the declaration and may be revised, and that the host's reference is not imposed. | D41 item 3. |
| motion measurement | After a development episode the host reads the registered joint at every step and scores what monitors said of progress, over their own window and over the reference window. Host-only. | D41 item 3 and runbook section 7.2. |
| development clock, amended | The ledger takes an amendment, a readiness entry and the start of the window; it refuses development sessions and resets outside the window. The campaign configuration records the amendment beside the original rule. | D41 item 4. |
| a look at the program before a reset | The driver parses a handed-over program, walks it with upstream's validator, compiles it and looks for names nothing gives it, without running any of it. A program that would be rejected is not run, no reset is made, and what is wrong with it goes back to its writer. | So that a program that cannot run does not use up one of the few episodes of a batch. The checks are upstream's own and the name check Friday already makes for monitors. |
| the operator's smoke of the monitor path | Plan `monitor-smoke` with `programs/monitor_smoke.py` and `monitor_smoke_spec.json`: on the preflight scene a monitor is given a frame, the calibration and one host feature and reports what it read; it asks for nothing. Its parameters carry the origin `human_input`. Prepared, not run. | So that the first run of a monitor on the real simulator can be the operator's and not an actor's. Nothing about a task. |
| development driver | `development.py`: the workspace of an actor session (task, tool documentation, monitor guide, exported episodes), the session, the host's copy of what was handed over, the plan of the next episode. After an episode an actor gets its public record; one session later one bit, whether the task was completed at the end. | D41 item 5 and runbook section 5, steps 2 to 4. The task text says what to inspect and what to hand over; it names no failure and no remedy (a test keeps the words of the operator's reading out of it). |
| gripper openings (0.5.0, a correction) | The documentation of `set_gripper` and `set_grippers` that a role is handed says that this robot holds fully open or fully closed only, and that any other position is refused with `unsupported` and without a control step. Upstream's behaviour is unchanged (`CapApi._gripper_target_is_holdable`); the text is added for an adapter that does not hold a partial opening. | Found in the first development cycle: the actor's first program asked for a partial opening (episode `drawer-dev-0002`), was refused, and its second program worked around it. **Provenance: the public record of that episode and the actor's second hand-over; corrected by Agent A on the user's instruction of the evening of 2026-11-13. A correction of inaccurate API documentation, not something an agent learned.** The actor's workaround predates it and stays the actor's. |
| provider failures (0.5.0, a correction) | A failure of a provider reaches the program and the public record reduced (`providers.public_error`). Kept: the code, whether it is recoverable, every detail that names nothing of the host. Withheld and named in `withheld`: the service's `url` and `response` whatever they hold, and any detail that carries an address, a path, an object address or a traceback. Told from a fixed vocabulary: the kind of the failure (`http_error`, `timeout`, `connection_failed`, `resource_exhausted`, `invalid_response`) and the HTTP status. A message that names the host is rebuilt from the code, the status and the attempts. An exception of a provider is raised again as the same class without the host in its text. A record written before 0.5.0 is reduced when it is exported for a role (`providers.public_row`); the record on disk is not changed. | Found in episode `drawer-dev-0002`: upstream's HTTP client put the address of the SAM3 service into the error it returned, which went to the program, the public record and the export handed to actor session 0002. **Provenance and status as above: a generic engineering correction, not agent learning.** Not covered: a text that a tool builds above the provider from something other than the provider's error. |
| a required monitor (0.5.0) | `development.prepare_workspace(monitor_required=True)`: the task makes `monitor.py` and `monitor_spec.json` deliverables and says that `unknown` is a judgement; the hand-over records it; no episode is planned from a session that had to hand over a monitor and did not. | The user's instruction of the evening of 2026-11-13, item 1. Evidence, thresholds, windows, confirmation rule and schedule stay the actor's. |
| a requirement of the user (0.5.0) | `prepare_workspace(requirements=...)`: a requirement of the task that is not the benchmark's is handed word for word under "A requirement given by the user" and recorded in the hand-over with its source (`user`). The task asks what the episodes did to other things, for the explanations, for the remedy with its conditions and what would refute it (`effects.md`), and for checks that run as code. It names no object, no place and no remedy. | Items 2 to 4 of the same instruction. The benchmark's criterion is unchanged; the requirement is evaluated apart (`disturbance.py`). |
| what a request does (0.5.0) | The monitor guide says what each `request` does, that a monitor is called on control steps of the program only, that `deviation_events` is recorded and does nothing by itself, and that the episodes of this task have no recovery allowance, so that a `recover` request ends the episode. | So that an actor can make a monitor and a program work together from the documentation. A statement of how the framework behaves, read from `adapters/libero_gated.py` and `lifecycle.py`; not agent learning. |
| the continuation batch (0.5.0) | `development.activate_continuation` writes one record, once: who activated it, the trigger evidence, the object of the change, the expected observation. The driver then allows the episodes of both batches. | Runbook section 4: one continuation of at most three episodes. |
| other objects, measured (0.5.0) | `disturbance.py`, see "What is in it". Reference values (when a tilt is a toppling, and so on) are in `host_only/disturbance_reference.json`, registered before the first monitored episode. | Items 2 and 5 of the instruction: the requirement is evaluated separately and over the whole execution. The values are provisional and Agent A's. |
| completion declarations, scored (0.5.0) | `completion_score.py`, see "What is in it". | Item 5 of the instruction. |
| check codes per episode (0.5.0) | In a hand-over with several episodes each episode's images are coded with a key derived from the host's key and the episode's name. | Found in actor session 0003: images of the same relative name in two episodes had the same code, so a code quoted for one also matched the other, and the delivery report listed seven images as quoted but not read. All seven were namesakes of delivered images. A correction of the framework's own check. |
| freeze and check (0.5.0) | `development.freeze_bundle` records once the bundle hash and the digests of what a session handed over, as it ran in a valid development episode. `development.check_plan` and the plan purpose `frozen_check` run that bundle on another seed of the same layout: refused before a reset when the bundle is another one, no entry in the ledger, not an episode of a batch, measured like a development episode. | Item 5: the bundle is frozen for the checks on seeds 1 to 3, described as same-layout checks. |
| geometry of a candidate (0.6.0, a correction) | `geometry_stats.describe_points`: a feature candidate carries the statistics of its points along the frame's axes (mean, median, smallest, largest, size, 5th and 95th percentile) and the oriented box with its centre, its sides along its own axes, those axes and the quaternion, each named with its unit; `geometry_schema` 2 in the value. `center_xyz` and `extents_xyz` are gone. The monitor guide defines every field and says what the two old fields of earlier records were; `api.md` says at `estimate_geometry` that its extents are along the box's own axes in the order of decreasing spread. Upstream's box is unchanged. | The user's instruction of 2026-11-14, item 1. The old name and text presented oriented sizes as sizes along x, y, z without the orientation: found by the operator after the continuation batch, where the actor's notes say it could not tell how the two fields were computed. Generic: no object, no selector, no threshold. |
| dropping, evaluated as what it is (0.6.0, a correction; host-only) | `disturbance.py` version 2, see "Round 2", section 2. Version 1 stays as it was and its results are not rewritten. | The user's instruction of 2026-11-14, item 2. |
| CPU diagnostics from a record (0.6.0) | `replay.py`: feature requests told again from their recorded masks and depth; a monitor judged again, open loop, in the sandboxed worker. An export can carry the requests told again. | Item 5 of the instruction ("use recorded public inputs for CPU diagnostics where possible") and item 3 (the actor is given candidate features under the corrected description). |
| a raised allowance, a further round (0.6.0) | `ledger.amend_allowance`, `authorize_development_round`, `declare_round_ready`: entries; the first line and every charge stay. The configuration and the ledger have to name the same allowance before anything is charged; a round binds development by its checkpoint, its window and its number of resets. | Item 4 of the instruction. |
| windows of the stages after development (0.6.0, a correction) | `ledger.enter_stage`: the frozen checks (120 minutes) and the final report (60) each have a window from entering the stage; a check or a report session is refused after it. A frozen check given the ledger enters the stage once and is still not a development reset. | The runbook named these allowances; until 0.6.0 no code held a run to them. Item 4 of the instruction keeps them. |
| a later frozen bundle (0.6.0) | `freeze_bundle(label=...)` and `check_plan(label=...)`: the bundle of a later round is recorded in `frozen-<label>.json`; `frozen.json` of the first is never replaced. | "Preserve all earlier bundles and results." |
| a session scoped to the monitor (0.6.0) | `prepare_workspace(monitor_revision=True, recompute_features=True)`: the task asks for the reasons of every `unknown` check and every deviation event of the monitor that ran, from the record, for a revised monitor, a `monitor_diagnosis.md`, and a program that stays as it is except where the monitor or a needed recovery requires a change. It names no thing, no cause and no fix (tested). | Item 3 of the instruction. |
| the final report of a round (0.6.0) | `development.prepare_report` and `run_report`: a session of the role `final_report` (phase `report`) is handed public exports, the hosts' copies of the round's hand-overs, the released feedback and replays; nothing of the host's evaluation. | Item 4: the final report draws on the shared balance and has its own window. |
| a run under another name (0.6.0) | `libero_episode --name`: a plan can be run again under a name of its own, because a record directory is written once. | To run the monitor smoke again under 0.6.0. |
| "from the same start" (0.7.0, a correction) | The task of an actor session can say that what is handed over runs from several starts, among them unseen ones (`reliability_revision`). The tasks of sessions 0001 to 0004 said "from the same start". | Found on 2026-11-14 while preparing the next round: the frozen bundles had been run on starts the actor was told would not occur. See "After round 2", section 2. |
| a session about reliability across runs (0.7.0) | `prepare --reliability`: see "After round 2", section 3. The groups of runs of one bundle are read from the public manifests. | The user's instruction of 2026-11-14 about 15:20 CST, items 3 and 4. |
| digest of an export (0.7.0) | `digest.md`: runs of like judgements of each monitor with its own evidence line, and what its requests did; from the public record only. | The interrupted report session spent most of its tokens reading traces whole. |
| audit of initial states (0.7.0) | `init_audit.py`: reset-only, states compared within a tolerance, host-only, bounded at 40 resets. | Runbook sections 4 and 7; item 5 of the instruction. |
| declaration latency (0.7.0; host-only) | `completion_score`: `declaration_latency`. | Item 2 of the instruction. |
| a reopened stage (0.7.0) | `ledger.reopen_stage`: a fresh window for a stage that was interrupted, by the operator's entry of the user's word; the first window stays. | Item 2 of the instruction. |
| a second amendment of the allowance (0.7.0) | 4,500,000; the ledger takes each amendment the configuration lists as its own entry, in order. | The user's instruction of 2026-11-14 about 17:30 CST, item 1. |
| a third round (0.7.0) | Four hours, three development episodes, a window and stage windows of its own. | Item 1 of that instruction. |
| learning records with the code (0.7.0) | `development.LEARNING_RECORDS`: diagnosis, changes, expected outcomes, lessons; each statement marked verified or hypothesis; the host tells which did not come. | Item 4 of that instruction. |
| feedback on an earlier episode that is not handed again (0.7.0) | `prepare --feedback NAME=RECORD`; the task says the name refers to an earlier session. The rule for releasing a bit is unchanged and is the operator's to keep. | Item 3 ("permitted records"), and a lean workspace. |
| a development episode from another handed start (0.7.1) | `episode --seed N`, allowed only for a start whose record the session's actor was handed (`handed_starts`); otherwise refused. | The user's instruction of 2026-11-14 about 17:30 CST, item 3: seeds 1 to 3 "are now development/regression cases". An ordinary implementation decision of the operator. |
| reports without a full-trace session (0.7.0) | `after_development.report` in the configuration; `outcomes.py` puts the host's scores side by side and decides nothing. | Item 4 and item 6 of that instruction. |
| the check of a path a program proposes (0.23.0) | `FridayApi.check_motion(path, *, arm, carried, absent)`, the one public tool that is not upstream's: a path from where the arm is, in straight pieces in joint space through one to eight targets (a pose or joint positions), cut into the points it is sent in (no joint more than 0.005 rad a step) and checked point by point with the carried thing attached, by the check upstream's service makes of a start and a goal (cuRobo's `check_samples_feasibility`), in the world `/plan` sets for a request. `validated` (a trajectory, sent at most once by `execute_trajectory`), `refused` (the kind and the first point that is not free), `unknown` (no answer; never a refusal). Each call is a row `motion_check`; the rows of a path it validated say `checked_by: check_motion`. A call is a solver call. The service's side is `motion_check.py`, registered by `motion_service.py` as `/friday/check`; `plan` and the collision model are untouched. Upstream's registry makes public only upstream's names, so `tool_registry()` adds this one. | The user's instruction of 2026-11-22 after the review of round 16 (PROJECT.md D64): "I approve adding the generic check-only interface the actor requested if the existing API cannot validate a proposed short segment ... Distinguish a validated path, a rejected path, and an unanswered request. Version and test the interface separately, document it for the actor, and expose it equally to both bundles." `plan_motion` searches for a path of its own and cannot be told to look at a given one. The actor of round 16B had named the interface as missing. |
| what `duration_s` is (0.23.0) | The texts of `plan_motion` and of the guide say that `duration_s` is how long a path lasts when it is sent (its control steps times the control period) and not the time the planner took. Nothing but the text changed. | The field was named without that. The actor's documents of round 16B read it as the time of a validation, and round 16A's report as the planner's time (corrected there by a dated addition). "Give it the task requirements and accurate interface documentation" (D61). |
| a registered fault of an interface says what it silences (0.24.0; host-only) | `interface_fault.py`: `silences` is `plans` (what a file without the entry means) or `plans_and_checks`. The client tells a fault whether a request asks for a plan or for a check. In no bundle, no public row and no workspace. | D64: "register a case that genuinely exercises the planner after a skill returns with the object still held." With the search alone silenced a skill can check its way out inside the skill. |
| the round on planning after a hand-off, its terms (0.24.0) | `closed_loop.planning_after_handoff` and the eighteenth round of the development clock (the user's count calls the round 17): eight hours, twenty-six development episodes. | D64. |
| evaluation version 3 of the effects on objects (0.25.0; host-only) | `disturbance.py`: version 2's measurements and reference values, and whether the hand has let go of a thing it lifted (`release`: the hand left by `released_separation_m`, or the fingers opened by `released_opening`, since the last step the thing moved with the hand); `placed_stably` needs the release; `in_the_hand_at_the_end`; files `disturbance.v3.json` and `disturbance.v3.attributed.json`; `outcomes.py` reads the newest version a run was scored under and names it. | Kinematic evidence, not a contact reading. Without a gripper opening in the public record only the hand leaving counts. Versions 1 and 2 are evaluated and written as they were: no score on record changes. |
| a registered change that moves several standing things in motion (0.26.0; host-only) | `perturbation.py`, a sixth kind `standing_objects_shifted_in_motion`: at the first native step at which the hand has travelled `after_hand_travel_m` and every named thing stands at rest, the object and up to three more (`also`) are moved by their offsets. | The same surface and height only: it cannot put a thing on another surface (deferred by the user). A file of an earlier kind is the change it was. |
| the round on the planner continuing when a skill ends early, its terms (0.26.0) | `closed_loop.planner_continuation` and the nineteenth round of the development clock in `configs/campaign-w0.yaml` and `campaign.py`: the actor's one capability requirement in the user's words, the two hand-off conditions registered on the host side, one acceptance rule, three milestones. | The definitions, the conditions, the strategy hypotheses and the probes are in the host-only registration, not in the repository. |
| the host's clock of the public rows (0.27.0; host-only) | `recording.py`, `TimedPublicRecorder`: wraps the public recorder and writes, for every public row, its number, the wall-clock time of its arrival and two monotonic times (arrival, written) into `timing.jsonl` beside the host's record; `libero_episode.py` uses it for every episode. | The public record is byte for byte what it is without it. It times rows, not code: what lies between two rows is attributed by the kind of the row that ends the gap, which is a reading rule of the operator. No program, monitor or offline role is handed a time. |
| the comparison of earlier placements first with direct regeneration, its terms (0.27.0) | `closed_loop.earlier_placements_first` and the twentieth round of the development clock in `configs/campaign-w0.yaml` and `campaign.py` ("the comparison before round 19": 8 hours, 26 episodes, no actor session). | The definitions, the shortlist rule, the cases, the two times and the reading rule are registered on the host side; the earlier-first variant is the operator's code and lives in the records, not in the framework. |
| the two preparation workspaces of a frozen-transfer pilot (0.28.0) | `transfer_round.py`: `common_text` (told to both sessions alike), `friday_text`, `aspire_text`, `write_observation` (the reset of a public record as files), `release_files` (the tracked files of a commit, not the working tree), `prepare`. A session whose hand-over record names its own prompts is started with those (`development.run_actor`). | `tests/unit/test_transfer_round.py`: the common text is in both task texts; the files told alike are equal to the byte; the look carries no later row; the release is the commit, not the working tree. |
| the host's evaluation of object effects by handling phase (0.29.0) | `handling.py`: `grasps` (closings and openings of the gripper in the public record), `score_handling` (evaluation version 4, with version 3's reading beside it), `primary_outcome` | `tests/unit/test_handling_v4.py` |
| saved starts as a registered variation of a scene (0.29.0) | `libero_episode.py`: `SavedStartsRegistry`, `scene_registry` | `tests/unit/test_libero_episode.py` |
| a second preparation of a task for both methods (0.29.0) | `transfer_round.py`: `second_text`, `as_second`, `prepare(second=...)` | `tests/unit/test_transfer_round.py` |
| freezing before a first run (0.28.0) | `development.freeze_bundle(episode=None, plan=...)` and `freeze --before-any-run`: the bundle hash of the plan of the hand-over, told without building or resetting; the static checks have to pass; the record says nothing had run. | The same test file: frozen once, from the plan of the hand-over only; a check runs that bundle; a freeze from an episode is what it was. |
| the frozen-transfer pilot of round 19, its terms and its task (0.28.0) | `closed_loop.frozen_transfer_pilot` and the twenty-first round of the development clock in `configs/campaign-w0.yaml` and `campaign.py`; `libero_episode.plans()["bowl-on-plate-collection"]`. | The starts, the protected objects, the violations and the reading rules are registered on the host side. The evaluation of object effects is unchanged (`tests/unit/test_disturbance_bowl_on_plate.py`). |
| the host's driver of a learning cycle (0.31.0; host side only) | `cycle_core.py`, `cycle_curation.py`, `cycle_host.py`: the steps between the sessions of a cycle for any learning task (what a role is handed, the checks and routing of a hand-over, the arms and their freezing, the runs that are due with the retry rule, the publication rule's plan and decision, retention and downstream arms), and `host_record`, the digests of this logic and of the operator's launchers, kept in the frozen harness. | `tests/unit/test_cycle_rules.py` for the rules; the CPU acceptance on the host side for the steps (see "The repairs after the first learning cycle"). The adapter of the simulator behind the scene operations stays on the host. |
| the publication rule's guards and a package that changes no code (0.31.0) | `library.decide(required=, unsupported=, documentation_only=)`, `library.same_code`; `learning_cycle.scope_refusals`, `scope_results`. | `tests/unit/test_cycle_rules.py`, `tests/unit/test_library.py`. A claim of scope is checked by the ending its records show, not by the condition it names in words. |
| what the roles are given and asked since the first cycle (0.31.0) | `learning_cycle.py`: the Curator's two neutral triggers, `local_skills`, `considered_refusals`, `evidence_of` and `ending_of`, `pairs_text`, `expectation_refusals` and `expectation_results`, the rule of the second pass in `proposer_triggers`, the catalog in `proposer_text` and `proposal_refusals`, `NAME_LENGTH`; `transfer_round.py`: the Actor's harness version 3. | The texts are the framework's, written by the operator after the user's decision of 2026-11-26; none is a role's. The triggers name no skill and no remedy. |
| the host's evaluation with the host's own mid-episode changes as an input (0.31.0; host-only) | `handling.py`: `score_handling_v5` and `--evaluation-version 5`; version 4's function is untouched. | `tests/unit/test_handling_v5.py` (synthetic records). One change for each thing; a thing the host did not name that begins to move at the host's step is `undecided`. |

## Known limits

Limits 1, 2, 5, 11 and the launcher part of 12 of version 0.1.0 were closed in 0.2.0; what replaced them
is listed here. Numbers are kept so that earlier references stay readable.

1. **Process separation -- closed for programs and monitors on the fake; what it does not cover.** The
   code of a bundle runs in a bubblewrap sandbox with no file of the host, no network and no process of
   the host in sight, and the hidden-state regression passes unchanged. Not covered: (a) no system-call
   filter is installed, so the kernel's own attack surface is what bubblewrap's namespaces leave; (b)
   timing: a worker can measure how long the host takes to answer; (c) the worker can use CPU and memory
   up to its limits (8 GiB address space, CPU time = wall clock + margin); (d) the sandbox was built and
   tested on this host only (Linux 6.8, bubblewrap 0.6.1, unprivileged user namespaces allowed); where
   bubblewrap is missing or the self-test fails, a run is refused, never run without it; (e) the worker
   reads upstream's `cap_harness` sources and NumPy -- public code, but it is more than the tool
   documentation; (f) on the real simulator (since 0.3.0) the results of SAM3 text segmentation, of
   the point cloud of a mask and of PyRoki's inverse kinematics crossed to a program's worker in three
   episodes; point prompts, grasps and planners other than interpolation were not run. A provider
   that fails was seen in the episode of 16:06 (0.4.0): the error a program is given, and the public
   record with it, carries upstream's details, among them the address of the service on the host. The
   gate does not reduce a provider's error to its code.
   **Addition, evening of 2026-11-13 (0.5.0):** the failure is now reduced where the host makes the call
   (register, "provider failures"). The record of that episode on disk is as it was written; an export
   of it is reduced when it is made. The documentation of `set_gripper` is corrected (register, "gripper
   openings").
2. Closed: a program or a monitor that never returns is killed at its deadline (see the register). The
   lifecycle's own wall clock is still checked between steps only; a host tool that never returns (a
   provider that hangs) is not interrupted.
3. Only Python-level writes to `sys.stdout` / `sys.stderr` during native calls are diverted to the host
   sink. Text written to the file descriptors by native code, and logging handlers bound to the original
   streams, are not. The native environment still lives in the host process. Geometry reads (`sim.model`,
   `sim.data` for the robot and the declared cameras) are not diverted either.
4. What a monitor prints goes to the host's worker log (`worker-monitors.log`, at most 16 MiB) and is not
   in any public record. Error text of a perception or planning provider can name host endpoints; no
   provider was run here.
5. Closed and tested: array methods that write files fail in a worker.
6. When a native call fails and the record of what it printed fails too, the record failure is the one
   that is told and the native message is lost (its type is kept).
7. After a failure at the gate the adapter's step counter is one behind the gate's.
8. A `monitor_request` row that fails after a confirmed `declare_done` leaves an episode that is sealed
   as declared and invalid as a record.
9. Tool-call durations in the program row are wall-clock and differ between two otherwise equal runs.
   The program's `result`, `stdout` and trace are the worker's report; `tools_served` is the host's.
10. An episode that is interrupted (`KeyboardInterrupt`) is latched and has no `episode_end` row.
11. Records on disk exist. Not done: image formats (arrays are stored as compressed `.npy`, lossless
    and large: measured on the real simulator, 3.35 MB per control step for two 800x512 cameras with
    64-bit metric depth, 6.3 GB for 1,990 steps); no index or checksum file for a whole run;
    `evaluate_run` uses the success predicate after the episode only. Since 0.3.0 the host's record
    holds the simulator's state at the reset (with a fingerprint) and at every step; the initial-state
    audit that compares seeds, and the scorer of the host's motion reference, are not written.
12. The campaign check is a check of a file. The ledger and the launcher hold a session to model, route
    and allowance as far as this goes: (a) **the effort is read from the client's own transcript** -- the client's
    stream does not report the effort a session ran with; the transcript recorded `effort: xhigh` in every
    request of both rehearsals, and since 0.2.1 the launcher reads it (it did so itself in the second); the client's documentation calls
    that format internal and changing between versions, and names OpenTelemetry's `api_request` event as
    the supported source of the applied effort, which has not been tried here; when the transcript says
    nothing the effort is recorded as not known, not as the one asked for; (b) the allowance is watched between messages of the
    stream, not within a request: the request that crosses it is paid for and recorded as an overrun;
    measured in the rehearsal, the stream's own counts leave out nearly all output tokens (64 of 41,998
    for the actor); since 0.2.1 the watch adds an estimate of the output (within 3 % of the charged total
    for the six sessions of the two rehearsals; fitted on the first three), which is still an estimate; (c)
    the words by which a usage limit and an expired login are recognised come from the
    client's documentation and were never seen in a real stream (the rehearsal met neither); the
    rate-limit event with `isUsingOverage` was seen, with the value false; (d) the client may call a second, small
    model for its own purposes: it is counted and named (`models_used`), not prevented; (e) the network
    of a role session is the host's -- the client has to reach the API -- so that a session is kept from
    local services by having no tool that opens connections, not by the sandbox; (f) the session's
    configuration directory, which holds the login, is visible to the client process; that the client's
    file tools cannot read it is what `--restricted` promises; the rehearsal's probe session tried three
    reads outside the workspace and all were refused (one session, three paths, client 2.1.323); the
    client writes its transcript of a session there, and since 0.2.1 the launcher moves it to the host
    when the session has ended (the three transcripts of the rehearsal were copied by hand and their
    originals are still there); (g) the first complete model request of a session is not
    captured by the launcher: the stream's `init` event (model, tools, MCP servers, plugins) is what it
    keeps; the client's transcript holds the system prompt, the tool definitions, the request parameters
    and what the client attached, and is kept with the host since 0.2.1 (read by hand after the rehearsal, not parsed beyond the request
    parameters); **the client attaches the account's e-mail address, the host's kernel version and the
    date to the context of every role session**: a look through the client's documentation found no
    switch for it, and `--bare`, which drops such blocks, does not work with a subscription login; (h) the implementation model's usage cannot be read from inside a session and is entered
    by the operator. The forms of the batch fields are Agent A's reading of plan section 9.3 and the
    runbook; the hashes in a batch are checked for their form only.
13. **Two rehearsals have been run** (2026-11-13, three sessions each, see above). The start-up options
    of the launcher worked with the real client 2.1.323 as they had with the stand-in. Not seen with the
    real client: a session stopped at its wall clock or at the allowance, a usage limit, an expired
    login, a model or an effort other than the requested one. The roles `coordinator` and `verifier`
    have not been run as roles.
14. **Names of the language -- corrected in 0.2.1; one actor session has since written a monitor that
    runs** (second rehearsal; one session is not a rate). Found in the rehearsal on
    0.2.0: a monitor was not told which names exist and its errors were told by class only. Upstream's
    executor provides 25 built-in names (`Exception`, `TypeError`, `ValueError`, `abs`, `all`, `any`,
    `bool`, `dict`, `enumerate`, `float`, `int`, `len`, `list`, `max`, `min`, `print`, `range`,
    `reversed`, `round`, `set`, `sorted`, `str`, `sum`, `tuple`, `zip`) and `import math`. Since 0.2.1
    the names are documented, a monitor that reads another name is refused before the episode, and an
    error carries its text and line. What stays: the check is about names only -- an attribute that does
    not exist, a wrong type or a missing key is still found at the call, in the episode; a program is
    documented but not checked; the language is upstream's and was not widened (`isinstance` is still
    not given).

15. **A monitor's own top-level name `result` is replaced by the loader -- found 2026-12-08, not corrected in 0.46.1.**
    `isolation.loading.load_monitor_function` runs a monitor's source with the line `result = monitor` after it, because
    upstream's executor returns the value of that name. The line takes effect before the monitor is ever called, so a
    function, a variable or a class the source itself binds to the top-level name `result` is the monitor function from then
    on. No text a role reads says the name is taken, and the static check of a hand-over (four positional arguments) does not
    see it. Met once, in the first run of the first task of round 40: a monitor's helper of that name was called with five
    arguments, every check raised `TypeError`, and the monitor never judged; the Actor found it in the public record of the
    run and removed the helper in its next revision. Of 207 hand-overs of an Actor on the host that is the only monitor with
    the name. A program is not affected (its entry point is called before the name is bound). Left for the next version by
    the user's choice of 2026-12-08 among four options.

16. **Two sentences a Proposer read fitted an expectation of the last revision loosely -- found 2026-12-09, corrected in 0.47.0 for a cycle of version 10 of the Actor's harness.**
    A Proposer called on `contradicted_prediction` is told "In a run on record a skill ended otherwise than its declaration
    predicted (the planner's rows say which)" (`learning_cycle.py`, the sentences of the triggers). Up to 0.46.1 it read that
    also where the one thing the trigger rested on was an expectation of the last revision that the matched runs did not
    show: no planner row says anything of it (the walk on the frozen 0.46.1 shows the sentence for the case of round 40). And
    among the facts a Proposer is told beside a review is that "the session that last revised the code expected a change
    under a condition no matched run met" (`cycle_three.py`), which is what the first version of the change of 2026-12-09
    would have told of a start an expectation names from which the two runs are not both on record. In a cycle of version 10
    neither is told of a prediction: the trigger names only runs in which a skill's step was judged otherwise than as
    predicted, and a prediction the matched runs do not show or could not test is told as what it is, with the start, the
    two values and the runs (the section of 0.47.0 above, item 5). What stays: a cycle registered with an earlier version
    reads the two sentences as before, since its texts are kept to the byte; and in a cycle of version 10 the second
    sentence is still what is told of an expectation of `fewer` or `more` at some starts that names no start and whose
    condition no matched run met, which it fits.

## Not in this version

A replay tool with which a role could try a candidate monitor on a recorded episode (the user: only
when needed); depth and video in the export; features other than a text segmentation with geometry
(tracking, point prompts); the initial-state audit; a batch runner that reads the `batch` section of
the campaign; the coordinator's stopping rules and the verifier; search and the skill library. The
second and later cycles of the driver -- handing an actor back its earlier work and releasing the one
bit of an earlier episode -- are tested on stand-ins only. No monitor has run on the real simulator,
so the camera inputs, the features, their limits and the motion scoring of a monitor's judgements are
untried there. A working segmentation service is needed before the next episode (see "Why the
segmentation failed"). The order is in the first-drawer runbook.

**Addition, 2026-11-14 00:30 CST (0.5.0).** Of the list above, done since: the second and later cycles
of the driver ran with real sessions; an actor's monitor has run on the real simulator in four
episodes, with camera-derived features and their limits (see "Continuation batch"). Still not in this
version: everything else in the list; a completion monitor that reaches a judgement (see "What the
continuation batch shows, and what it does not"); the disturbance and completion scores are computed
by their own commands after an episode and are not yet part of the run entry's summary; a frozen bundle
is named by one record, so a second frozen bundle needs a place of its own.

**Addition, 2026-11-14 02:00 CST (0.6.0).** Done since: a replay tool exists for the operator (not for
a role; see "Round 2", section 3). New limits of this version: the corrected geometry description has
run live in one smoke episode before the round's first development episode; the evaluation of dropping
reads poses and not contacts (a slow slide in a grasp counts as carried; "handled" needs a lift); the
replay is open loop and replays only the texts, cameras and steps the record holds; the windows of the
frozen checks and of the final report are enforced when the ledger is given to the run, which the
driver's commands do.
