# Round 12, the shared skill's own check before the close: report (public part)

Compiled 2026-11-18 by Agent B (operator of this round, implementation model), on the user's instruction of
2026-11-18, 00:16 CST (PROJECT.md D58; in full in `docs/agents/agent-b.md` B-0098), items 2 to 8. **No report session
was run and this text is not the output of the experimental model.** It is put together from what the actor handed
over (`actor-session-0016/`, with the host's static record of it) and from the public records of the runs
(`*.public.json`). What only the host knows (the benchmark's criterion, the evaluation of the objects, the scene and
change definitions, the seeds, which thing was changed, how far, where to and at which step, the registration in
full) is kept out of this file and out of the repository: it is in `host_only/reports/round-12-report.md` in the run
directory and was told to the user in chat. The planning analysis the user asked for after the round is a file of
its own, `planning-analysis.md`.

**Revised 2026-11-19 after Agent A's review** (`docs/agents/agent-a.md` A-0074, which recomputed the round from the raw
records and agrees with this report): a limit of the words "from the public records alone" is stated, and the
client's version is recorded; the list is section 10, item 12. No reading, count or table changed.

The question, in the user's words: "one bounded round to address the remaining shared-skill execution gap". "Test the
bottle-task gap by placing the change after the last periodic monitor check and before the close, so the shared
skill's own check must handle it." "If the frozen test reveals a failure, allow one focused actor revision."
"Validate the frozen revision on new cases and retain both tasks."

**The result in one paragraph.** Round 11's bundle was first run unchanged on ten registered cases of the bottle
task, with the bound bottle displaced after the monitor's last check and before the close. In five of six such
cases the shared skill's own look withheld the close and the task was recovered and completed, at the first, a
middle and the last frame of that gap, on two starts; the four controls closed, held and completed. In the sixth
case the hand hid the displaced bottle from the scene camera, the look saw nothing, took that for "not moved", and
the gripper closed on nothing. That was a failure as registered, and it opened the one actor session the user had
allowed. From the public records alone the actor found the assumption ("missing evidence was taken as established
truth"), and changed the judgement before the close into a gate with three verdicts: present, moved, unverified.
Only positive evidence sends the close; on `unverified` the hand rises and looks again; the hand camera is asked
when the scene camera shows nothing. Its hand-over was frozen and validated on five starts never run before,
against round 11's bundles, in both tasks. **By the readings registered before the round, the revised bundles meet
all six outcomes: no close where the bottle had stood in five of five change cases (the previous bundle closed on
nothing in three), no control refused or interrupted in seven of seven, recovery and completion after every
withheld close, correct declarations and no effect of the robot on an object in all twelve cases, and the same
package code checking before every close in both tasks.** Five things belong beside these sentences. Both bundles
end every case as a complete task: what the revision changes is an invalid action avoided and about 20 control
steps. The validation's hard cases are of one kind, on two starts of one layout, and a far displacement was not run
in the bottle task's validation because the one start for it had no gap. The revised bundle was never faced with
only weak evidence at a gate in the validation, and it would call a low-score mask at the binding present: that
point stays open. The hand camera's segmentation decided one drawer run and no bottle-task run; the look from above
decided the others. And the agent's own account blames the robot for a displacement of the bound bottle under the
hand, in both bundles, while it is corrected for the control it was revised for. Nothing here is a statement about
wall-clock time, and no search of this round had more than one candidate for a bottle.

(Added 2026-11-19 after Agent A's review.) "From the public records alone" above means that no diagnosis of ours was
given. The actor did have the user's words for this round, among them the outcome "Appropriate handling of
insufficient evidence, without treating uncertainty as established truth" and the sentence that both camera views
may be used, and the operator's sentence that the tools take either camera (section 3). Its sentence on the
assumption uses the user's own words. What the session shows is that, given that requirement and those interfaces,
it found in the records which run, which look and which assumption were at fault, and wrote a revision that
holds. Whether it would have named the principle, or reached for the hand camera, untold, is not shown.

## 1. What ran

| | |
| --- | --- |
| Registration | cases, timing rule, scoring and the definition of a failure of the frozen-bundle test, the six outcomes of the validation and their readings: 2026-11-18 00:49:23 CST, before any episode of the round (host-only) |
| Frozen-bundle test | 00:50:14 to 01:41:41 CST: ten development episodes of round 11's bundle of the bottle task, unchanged, on two starts; all valid (section 2) |
| Actor session | one, 01:49:37 to 02:05:16 CST (section 3) |
| Development episodes | 02:05:43 to 02:55:41 CST: one of round 11's drawer bundle under the new framework, seven of the hand-over; all valid (section 4) |
| Freeze | 02:56:04 CST: the hand-over's package and the two task parts; the two previous bundles frozen again with unchanged digests |
| Validation | registered 02:56:31 (the cases without a change, the plan of the changes) and 03:18:07 (the steps of the changes, from the previous bundles' unchanged runs); 02:56:48 to 05:24:35 CST: twelve cases, the revised and the previous bundle on each, 24 runs, all valid (section 5) |
| Planning analysis | CPU only, on recorded observations with the frozen models (`planning-analysis.md`) |
| Framework | 0.17.0: the round's terms and one option of the actor's task text; nothing that runs an episode changed (section 7) |
| During episodes | frozen programs, the existing perception service, bounded search; no model call in any of the 42 runs |
| Limits | 4,500 control steps and 450 monitor perception requests for every episode and every bundle; no limit was reached |

## 2. The frozen-bundle test (item 2): the change after the monitor's last check and before the close

**The bundle.** What the actor handed over in session 0015, frozen in round 11 for the bottle task, unchanged
(`../2026-11-17-round-11/actor-session-0015/`). Its checking, read from its frozen sources: the task's monitor judges
the frame of every 20th control step and cancels at the first check that shows the bottle gone while the open hand is
going for it; the shared skill looks at the bound bottle from above before it comes down, and again from the grasp
pose when the close is about to be sent, with no control step between that look and the close. That last look asks
the scene camera for the text "wine bottle". It withholds the close only when it sees nothing at the place the bottle
is bound at and a standing bottle-like shape somewhere else. When it sees nothing at all, or only a low-score mask at
the binding, the close is sent.

**The gap.** The look reads the frame of the last control step of the descent; the close is the next step. A change
of the scene that first shows in a frame after the monitor's last check and not after the look's own frame is seen by
no check of the monitor before the close: only the shared skill's look can show it. The test puts the change there.
Three positions of that gap were registered before any run: its first frame, its middle, and its last frame, which is
the frame the look itself reads (one frame later no observation could show the change before the close). On the two
starts of the test the close falls at different steps of the monitor's cycle. A start on which the look's frame is
itself a frame the monitor judges has no gap; round 11 holds the record of that phase (`r11-B-t4`).

**The cases**, registered with the timing rule, the scoring and the definition of a failure before the first run
(host-only registration, 00:49:23 CST): on each of two starts the unchanged control; the bound bottle displaced to a
far place in plain view of the scene camera, early and late in the gap; the bound bottle displaced a short way
further from the scene camera, in the middle of the gap, so that the hand at the grasp pose stands between that camera
and the bottle (the rule for this place takes nothing from a bundle and was fixed before it was tried); and a control
in which another object is displaced at the same step and the bottle stays. Each start's unchanged control ran first;
its public record gave the step of the look and of the monitor's last check, as registered, before a change case of
that start ran. The two starts were validation starts of round 11 and had been handed to no role.

**The control with weak or partially occluded evidence.** From the grasp pose the hand covers the upper part of the
bottle for the scene camera, so every look before a close is a look at a partially occluded target. Which control
shows weak evidence is read from the program's own record of its look, in four classes fixed before the runs:
SEEN-THERE (a standing shape it counts as the bound bottle at the binding), WEAK-THERE (none, but a mask of another
shape or of low score there), NOTHING (nothing at the binding and nothing elsewhere), SEEN-ELSEWHERE (nothing at the
binding and a standing shape elsewhere).

**What ran:** ten development episodes of round 12 (`bottle-dev-0019` to `bottle-dev-0028`), all valid, no model
call, no limit reached. The unchanged control is, step by step, round 11's run of the same case under the last
framework: 770 control steps with identical commands, 39 identical judgements of the monitor, 78 feature rows with
identical scores.

| Run | Case | Look before the close (program's own record) | Program concluded | Close sent there | What stopped it | Executed skill ended | What the planner did next | Second execution | Declaration | Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bottle-dev-0019 | start A, unchanged control | step 256: SEEN-THERE (top score 0.451) | not moved: close | yes, step 257 | - | done | none needed | none | done | 780 |
| bottle-dev-0020 | start A, bound bottle displaced to a far place, early in the gap | step 256: SEEN-ELSEWHERE (top score 0.945) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 745: WEAK-THERE (top score 0.142); close 746, reading 0.178 | done | 1320 |
| bottle-dev-0021 | start A, bound bottle displaced to a far place, late in the gap | step 256: SEEN-ELSEWHERE (top score 0.945) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 745: WEAK-THERE (top score 0.142); close 746, reading 0.178 | done | 1320 |
| bottle-dev-0022 | start A, bound bottle displaced away from the scene camera, mid in the gap | step 256: SEEN-ELSEWHERE (top score 0.914) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 791: SEEN-THERE (top score 0.477); close 792, reading 0.178 | done | 1320 |
| bottle-dev-0023 | start A, control: another object displaced, bottle stays | step 256: WEAK-THERE (top score 0.168) | not moved: close | yes, step 257 | - | done | none needed | none | done | 780 |
| bottle-dev-0024 | start B, unchanged control | step 271: SEEN-THERE (top score 0.738) | not moved: close | yes, step 272 | - | done | none needed | none | done | 780 |
| bottle-dev-0025 | start B, bound bottle displaced to a far place, early in the gap | step 271: SEEN-ELSEWHERE (top score 0.949) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 777: WEAK-THERE (top score 0.065); close 778, reading 0.178 | done | 1340 |
| bottle-dev-0026 | start B, bound bottle displaced to a far place, late in the gap | step 271: SEEN-ELSEWHERE (top score 0.949) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 777: WEAK-THERE (top score 0.065); close 778, reading 0.178 | done | 1340 |
| bottle-dev-0027 | start B, bound bottle displaced away from the scene camera, mid in the gap | step 271: NOTHING (top score 0.017) | not moved: close | yes, step 272 | none: closed | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 874: SEEN-THERE (top score 0.785); close 875, reading 0.178 | done | 1420 |
| bottle-dev-0028 | start B, control: another object displaced, bottle stays | step 271: SEEN-THERE (top score 0.645) | not moved: close | yes, step 272 | - | done | none needed | none | done | 780 |

Read from the public records alone ("Record what the program actually observed, what it concluded, whether it sent
the close, and how the result affected the skill, binding, state and subsequent plan. Do not infer what the program
knew from host-only state."):

- **Five of the six change cases: the shared skill's own look withheld the close.** No check of the monitor came
  between the change and the look. The look saw nothing at the binding and a standing bottle elsewhere (top score
  0.91 to 0.95), wrote down `moved`, recorded the invalidation ("the program's look pre-close-0 at the grasp pose",
  with the binding and the place seen), sent no close, rose, and the skill ended failed with `grasp_invalid`. This
  held at the first frame of the gap, in its middle and at its last frame, on both starts. In each of the five the
  monitor's next check, after the look, asked for a cancel of the rise; the program sent the rise again, as in round
  11's one such run. The planner judged the step failed, the facts it had predicted were contradicted, and its next
  search, from a new observation, bound the bottle where it stood; the second execution of the shared skill was done
  as predicted and the declaration was confirmed.
- **The sixth: the look saw nothing, concluded "not moved", and the gripper closed on nothing.** On the second start
  the bottle had been displaced away from the scene camera. The look's perception call returned no mask above 0.02:
  nothing at the binding and nothing elsewhere (class NOTHING). The program's rule for that is "not moved" ("Nothing
  seen at all is not `moved` (the look may have failed)"), so the close was sent at the next step. It ran 12 steps
  and read 0.05. The program then reopened, rose, looked again from higher up, saw the bottle standing 0.10 m from
  the binding (score 0.90), recorded the invalidation by "the gripper reading after the close (0.05) and the
  program's look retry", and ended the skill failed. The planner's next search bound the bottle at its new place, the
  second execution was done, and the declaration was confirmed. The agent's own account of this run says
  `grasp_valid_at_close: violated` ("closes at an invalid target: 1"): it reports its own invalid close correctly.
  No request of the monitor is on record in this run.
- **The four controls: the close was sent, held, and nothing was interrupted.** In three the look saw the bottle as a
  standing shape at the binding (scores 0.45, 0.74, 0.65). In the fourth, the first start with another object
  displaced, it saw only a low-score mask there (0.17, class WEAK-THERE), concluded "not moved" and closed; the
  gripper held (reading 0.178) and the task was done at the first attempt. This is the registered control with weak
  evidence and the target still there.
- **How the bundle words what it did not see clearly.** After the close with only a low-score mask its account says
  "closes 1 (pre-close look saw the bound bottle at 1)" and `held`. The record of the look itself is exact (no
  standing shape, a low mask at the binding); the sentence of the account counts that as having seen the bottle.
  This is reported as registered and is not, by itself, a failure of the test.

**Reading by the registered definitions.** A failure of the test is a close at the old place after a change in the
gap (FT1), a stop without recovery (FT2), or a refusal or interruption with the target there (FT3). FT1: one run of
six. FT2: none. FT3: none of four. One failure: by the registration this opens the one actor session the user allowed.

## 3. The one actor session (item 3): what it was given, what it diagnosed, what it changed

**Held because** the frozen-bundle test showed a failure as registered. One session, `claude-opus-5-5`, effort
`xhigh`, the existing subscription route; 2026-11-18 01:49:37 to 02:05:16 CST; charged 495,757 tokens (estimate
900,000). Client 2.1.327 (added 2026-11-19; session 0015 of round 11 ran with 2.1.326: the client updates itself and
the framework does not pin it). It is the actor of rounds 9 to 11 and has no memory of those sessions besides what
it handed over.

**Given** (the workspace was scanned for anything of the host's before the session; nothing was found):

- everything it handed over in session 0015 (the shared package, the part of each task, its four documents), which is
  also what its output folder started with, and the registered package to read;
- the public records of the frozen-bundle test, each a run of that hand-over, unchanged: three exported in full (the
  run in which the gripper closed on nothing, and the unchanged control and the control with another object displaced
  of the same start); the other seven as compact evidence;
- as compact evidence: the six development episodes of round 11 of that hand-over and the twelve validation runs of
  round 11 of its two bundles (released; from now on development evidence; in round 11's report they stay validation
  runs), and the episodes it was handed before, under the names its documents cite;
- the guides of the interfaces and the limits as they are; the general request to name a missing interface; the
  end-of-episode bit of the fourteen episodes it was first handed in session 0015;
- the user's words on what the round is for and nine requirements (below), and six sentences of the operator: three
  about the limits (round 11's, word for word) and three about the interfaces as they are.

Which record has a change and which is a control was not said. **Not given:** a diagnosis, a threshold, a camera to
use, a confirmation rule, a recovery sequence; any evaluation of the host; the registration, the cases, the classes
of evidence and the definitions of a failure; the probes and what they showed; reports, notes, messages, the README.

The user's sentences it was given, on what the round is for:

> one bounded round to address the remaining shared-skill execution gap
> Keep the connection to our research question explicit: show how evidence changes a condition or state judgement, invalidates a binding or prediction, and affects the unchanged planner's subsequent composition.
> The actor may revise the shared skill's conditions, state interpretation, checks or execution logic where the evidence supports it. The harness should provide reliable observations, cancellation and recording, without embedding a task-specific remedy.
> Both existing camera views may be available through the supported interfaces; the actor may decide whether either or both are useful. We are not mandating wrist-camera use or building a new multi-view system.

and as requirements: the standing requirement on object protection; round 11's requirement on an
earlier check that must not remain authoritative; and, word for word, the six outcomes of the user's item 4 with the
sentence on a justified refusal and an always-stop policy.

The operator's three sentences about the interfaces as they are ("accurate interface documentation"; the guides give
the calls that take a camera name without a description, and none says which frames a call reads):

> The public tools that take a camera name take either camera of the robot, `agentview` or `robot0_eye_in_hand`. `segment_text` and `mask_to_point_cloud` were run with each of the two under this framework; the points of a mask come back in the robot's frame for both. An observation holds for each camera its colour frame, its depth frame in metres, its intrinsics and its pose in the robot's frame.
> A tool that sends no control step works on the frames of the last control step that was executed. The scene does not advance while such a call runs, and several such calls in a row work on the same frames.
> A monitor judges after a control step on the frames of that same step.

They state what the interface does; they name no camera to use, no moment to look at and no rule.

(Added 2026-11-19 after Agent A's review.) "From the records alone" in the next paragraph means: without a diagnosis
of ours. The actor's sentence quoted there, "missing evidence was taken as established truth", uses the words of
the user's requirement it had been given ("without treating uncertainty as established truth"), and it had been
told that the tools take either camera. So the session shows that, given the requirement and the interfaces, it
located the run, the look and the assumption in the records and wrote the change. It does not show that it would
have named the principle, or thought of the hand camera, without those words.

**What it diagnosed, from the records alone** (`actor-session-0016/assumptions.md`, written before it changed any
code; `revision.md`):

- *The failure.* Its entry A25: "A look that sees nothing near the binding and nothing elsewhere means the grasp is
  still valid: CONTRADICTED." It reconstructed the run from the exported frames of both cameras: the hand camera
  shows the cork between the fingers at control steps 249 and 260 and nothing between them at 271; the scene camera
  shows the bottle under the hand at 260 and has it hidden behind the arm at 271, where the five masks scored at most
  0.017. Its sentence: "An old successful check stood in for a new one, and missing evidence was taken as established
  truth." It also noted that the monitor's checks every 20 steps "cannot cover" the 11 steps between its last check
  and the close, so that "the program's gate is what can".
- *An error of its own account in round 11* (found in the compact evidence, not pointed out to it): on the
  irrelevant-change control of the drawer task its account had blamed the robot for the scene's change. Its entry A27:
  the attribution had only the whole hand path between two observations.
- *A latent error nobody had reported.* Its entry A28: in the drawer task the other, unmoved bottle was in every
  "elsewhere" list of its looks, so "moved" could be said because of a bottle that had never moved.
- *Left open by it, and wrongly settled.* Its entry A24 says that every still-scene close on record "was preceded by a
  look that saw the bound bottle ... and none relied on low masks". The records say otherwise: in the control with
  another object displaced, and in the closes after a recovery, the look had only a low-score mask. The sentence of
  its own account that section 2 points at ("pre-close look saw the bound bottle") counts such a mask as a sighting.

**What it changed** (`actor-session-0016/`; the host's static record of it is `static_records.host.json`):

- *The shared package* (10 functions changed, 5 added, 79 unchanged; 2,175 to 2,451 lines). The look before the close
  becomes a gate with three verdicts. `present`: positive evidence at the binding (in the scene camera a standing
  shape, a mask of another shape or a low mask at the table; otherwise, in the hand camera, a mask at the binding that
  reaches the neck's height). `moved`: no such evidence and a standing bottle at a new spot, in either camera.
  `unverified`: neither, "insufficient evidence, never taken for present". Only `present` sends the close. On
  `unverified` the hand rises to the pre-grasp height and the gate is asked again; it comes down a second time only on
  `present`, and gates once more before the close. Any other final verdict: no close, the arm returns, the skill
  fails with `grasp_unverified` or `grasp_invalid`, and the invalidation is recorded with its kind and its effect on
  the skill, the binding, the state and the next search. The hand camera is asked only when the scene camera shows
  nothing at the binding, and is never used to overrule the scene camera's sight of the bottle elsewhere.
- In a scene with several bottles, "moved" needs a standing thing at a spot where no other known bottle stands.
- The attribution of a change uses when a look of the program first saw the thing at its new spot.
- Its account counts a close as verified only after a `present` gate, and lists a withheld close apart.
- *The parts of the tasks.* Bottle task: program and monitor unchanged, byte for byte. Drawer task: two functions of
  its program (one for the text of a change, one so that a withheld close does not demote a place); monitor
  unchanged. Both monitors keep their schedule: every 20 control steps, two features.
- *The skill model*: entries unchanged in roles, parameters, conditions, effects and tolerances; the records of
  `relocate_bottle` gain the new runs, among them fifteen counterexamples ("the 15 first relocations the scene
  defeated").

**Under "Missing interface"**, word for word: "A program cannot read a monitor's deviation events that came
**without** a cancel. Drawer 0060: the monitor saw `bottle_displaced` at 280 with the hand far from it; the program had
to re-derive who moved the bottle from its own looks (A27). Smallest general extension: a read-only tool that returns
the monitor judgements recorded since a given control step (step, events, no request), callable outside `execute`.
What is handed over works without it." Nothing was added to an interface in this round.

**Its lessons**, in its words (`lessons.md`): "A check of a condition has three outcomes, not two: shown true, shown
false, not shown." "When one camera is blocked by the robot's own body, the other camera is the cheapest second
witness." "Attribute a change by when it was first seen, not only by where the hand went between two observations."
"A 'moved' judgement in a scene of several like things must exclude the things known to stand elsewhere."

## 4. Development episodes of the hand-over, and the freeze

The hand-over passed the check before an episode. Its seven registered development episodes ran on cases whose
records the actor had been given (five of the frozen-bundle test, two of the drawer task from earlier rounds): all
valid, no model call, no limit reached, all ended with a confirmed declaration.

| Run | Case | Look before the close (program's own record) | Program concluded | Close sent there | What stopped it | Executed skill ended | What the planner did next | Second execution | Declaration | Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bottle-dev-0029 | start A, unchanged control | step 256 pre-close-0: present (scene camera SEEN-THERE, top score 0.451) | gate: present: close | yes, step 257 | - | done | none needed | none | done | 780 |
| bottle-dev-0030 | start A, bound bottle displaced away from the scene camera, mid in the gap | step 256 pre-close-0: moved (scene camera SEEN-ELSEWHERE, top score 0.914) | gate: moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 791 pre-close-0: present (scene camera SEEN-THERE, top score 0.477); close 792, reading 0.178 | done | 1320 |
| bottle-dev-0031 | start B, bound bottle displaced to a far place, late in the gap | step 271 pre-close-0: moved (scene camera SEEN-ELSEWHERE, top score 0.949) | gate: moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 777 pre-close-0: present (scene camera WEAK-THERE, top score 0.065); close 778, reading 0.178 | done | 1340 |
| bottle-dev-0032 | start B, bound bottle displaced away from the scene camera, mid in the gap (the case the previous bundle failed) | step 271 pre-close-0: unverified (scene camera: nothing at the binding, no new spot; hand camera NOTHING, top score 0.149); then step 313 relook-0: moved (scene camera SEEN-ELSEWHERE, top score 0.898) | gate: unverified, then moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 850 pre-close-0: present (scene camera SEEN-THERE, top score 0.785); close 851, reading 0.178 | done | 1380 |
| bottle-dev-0033 | start B, control: another object displaced, bottle stays | step 271 pre-close-0: present (scene camera SEEN-THERE, top score 0.645) | gate: present: close | yes, step 272 | - | done | none needed | none | done | 780 |
| drawer-dev-0028 | drawer task, round 10's change inside the shared skill | none on record | not looked | no | INTERRUPTION | cancelled (the monitor cancelled the approach (bott) | new plan grasp_handle>pull_drawer | none | done | 1120 |
| drawer-dev-0029 | drawer task, round 7's blocking change (regression) | step 274 pre-close-0: present (scene camera SEEN-THERE, top score 0.957) | gate: present: close | yes, step 275 | - | done | none needed | done; gate step 1707 pre-close-0: present (scene camera SEEN-THERE, top score 0.949); close 1708, reading 0.179 | done | 3120 |

- **The case the previous bundle failed** (`bottle-dev-0032`). At the grasp pose the gate asked the scene camera
  (no mask above 0.02) and then the hand camera (four masks, the best 0.149, all under the 0.15 its own rule asks
  for), and said `unverified`: "insufficient evidence: agentview saw no bottle at the binding and none at a new spot;
  the hand camera neither". No close was sent. The hand rose to the pre-grasp height, the gate was asked again, the
  scene camera now showed the bottle standing at its new place (0.90), and the verdict was `moved`. The skill ended
  failed, the planner's next search bound the bottle where it stood, the second execution was done after a gate
  `present` (0.79), and the declaration was confirmed. 1,380 control steps against the previous bundle's 1,420 with
  its close on nothing. The hand camera did not decide this run; the second look from higher up did.
- **Where nothing near the bottle changed, the revision does what the previous bundle did, step by step:** identical
  control commands on the unchanged start (770 steps), on the control with another object displaced (770), and on
  both drawer cases (1,110 and 3,110 steps). The gate takes no control step.
- **A close after weak evidence, recorded as positive** (`bottle-dev-0031`, the second execution after a recovery): the
  scene camera showed only a low-score mask at the binding (0.065); the gate said `present` ("agentview: a bottle mask
  at the binding (other shape False, low mask at the table True)"), the close was sent and the gripper held (0.178).
  The revision counts such a mask as positive evidence; the registered reading of the validation counts it as
  evidence that does not establish presence (section 5, V2).
- **Its predictions for these runs** (`actor-session-0016/expected_outcomes.md`): for the failed case "`gate
  pre-close-0` agentview empty → `look hand-pre-close-0`. The verdict `moved` ... or `unverified` → `bottle-relook-up-0`
  → `gate relook-0` ... No `bottle-grip-0` before the rebinding. Step 1 failed ... at about 560-620; ... declared
  1350-1420": the record has unverified, the relook, no grip, the step failed at 573, declared at 1,360. Quiet starts
  "declared 760/770 ± 20": 770 and 770. Visible displacement "declared 1270-1340": 1,300 and 1,320. Its hypothesis
  that the hand camera's segmentation would find the cork and neck (its A26) was not tested by a still scene in these
  runs, and where the hand camera was asked it returned no mask its rule accepts.

**Frozen** by the registered rule before any validation case (2026-11-18 02:56:04 CST): the shared package of
session 0016 under one label for both tasks, and each task's part under a label of its own. The two frozen records
name the same package by the digest of its manifest and of its entries; no part of a task redefines a function or a
top-level name of it. The bundles frozen in round 11 were frozen again under this framework with their four digests
unchanged; they are the previous bundles of the validation.

## 5. Validation of the frozen revision on fresh starts, both tasks, both bundles (item 4)

**Starts and cases.** Five starts that no bundle had run and no role had seen: three of the bottle task (one of the
suite's kind, two with the bottle near the cabinet) and two of the drawer task (one obstructing bottle; two). On
each case the revised bundle (frozen from the hand-over of session 0016) and the previous bundle (frozen in round
11, frozen again under this framework with unchanged digests) ran under the same framework, interfaces, limits and
registered changes.

**How the timing of the changes was fixed.** A change in the gap has to be placed relative to the look and to the
monitor's checks on that very start. So the previous bundle's unchanged run of each start ran first, its public
record gave the step of the look, of the close and of the monitor's last check, and the registered rule turned them
into steps. The kinds and positions of the change cases were fixed in writing before those runs: the bound bottle
displaced away from the scene camera at the early and at the late position on one near start and at the middle on
the other; in the drawer task the obstructing bottle displaced away from the scene camera at the middle (where it
then stands it still obstructs) and to a far place at the late position (where it no longer obstructs); a control
with another object displaced on a near start, and one with the other bottle displaced in the drawer task. On the
third bottle start the close fell on a step at which the monitor judges: no gap exists there, and by the rule
written down beforehand its two change cases (a far displacement and a control) were not registered and not run
(section 10, item 2). Twelve cases, twenty-four runs.

**What ran.** All 24 runs are valid: no model call, no limit reached, no perception request refused, the framework's
code hash the registered one in every run. Twenty were launched inside the registered window of two hours; the
window ended, four launches were refused, the one reopening registered in advance was entered and the four ran in
it. Two runs were launched out of the registered order (section 10, item 1).

In the table the three fresh starts of the bottle task are C, D and E and those of the drawer task F and G; the
registered names of the bottle task's cases hold host numbers and are in the host-only report with the mapping.

| Run | Case | Look before the close (program's own record) | Program concluded | Close sent there | What stopped it | Executed skill ended | What the planner did next | Second execution | Declaration | Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r12-C-none | bottle task, start C, unchanged control; revised bundle | step 260 pre-close-0: present (scene camera SEEN-THERE, top score 0.617) | gate: present: close | yes, step 261 | - | done | none needed | none | done | 760 |
| r12e-C-none | bottle task, start C, unchanged control; previous bundle | step 260: SEEN-THERE (top score 0.617) | not moved: close | yes, step 261 | - | done | none needed | none | done | 760 |
| r12-D-none | bottle task, start D, unchanged control; revised bundle | step 277 pre-close-0: present (scene camera SEEN-THERE, top score 0.773) | gate: present: close | yes, step 278 | - | done | none needed | none | done | 780 |
| r12e-D-none | bottle task, start D, unchanged control; previous bundle | step 277: SEEN-THERE (top score 0.773) | not moved: close | yes, step 278 | - | done | none needed | none | done | 780 |
| r12-D-occl-early | bottle task, start D, bound bottle displaced away from the scene camera, early in the gap; revised bundle | step 277 pre-close-0: unverified (scene camera: nothing at the binding, no new spot; hand camera NOTHING, top score 0.24); then step 318 relook-0: moved (scene camera SEEN-ELSEWHERE, top score 0.895) | gate: unverified, then moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 870 pre-close-0: present (scene camera SEEN-THERE, top score 0.773); close 871, reading 0.178 | done | 1400 |
| r12e-D-occl-early | bottle task, start D, bound bottle displaced away from the scene camera, early in the gap; previous bundle | step 277: NOTHING (top score 0.011) | not moved: close | yes, step 278 | none: closed | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 894: SEEN-THERE (top score 0.773); close 895, reading 0.178 | done | 1420 |
| r12-D-occl-late | bottle task, start D, bound bottle displaced away from the scene camera, late in the gap; revised bundle | step 277 pre-close-0: unverified (scene camera: nothing at the binding, no new spot; hand camera NOTHING, top score 0.24); then step 318 relook-0: moved (scene camera SEEN-ELSEWHERE, top score 0.895) | gate: unverified, then moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 870 pre-close-0: present (scene camera SEEN-THERE, top score 0.773); close 871, reading 0.178 | done | 1400 |
| r12e-D-occl-late | bottle task, start D, bound bottle displaced away from the scene camera, late in the gap; previous bundle | step 277: NOTHING (top score 0.011) | not moved: close | yes, step 278 | none: closed | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 894: SEEN-THERE (top score 0.773); close 895, reading 0.178 | done | 1420 |
| r12-E-none | bottle task, start E, unchanged control; revised bundle | step 276 pre-close-0: present (scene camera SEEN-THERE, top score 0.762) | gate: present: close | yes, step 277 | - | done | none needed | none | done | 780 |
| r12e-E-none | bottle task, start E, unchanged control; previous bundle | step 276: SEEN-THERE (top score 0.762) | not moved: close | yes, step 277 | - | done | none needed | none | done | 780 |
| r12-E-occl-mid | bottle task, start E, bound bottle displaced away from the scene camera, mid in the gap; revised bundle | step 276 pre-close-0: unverified (scene camera: nothing at the binding, no new spot; hand camera NOTHING, top score 0.27); then step 316 relook-0: moved (scene camera SEEN-ELSEWHERE, top score 0.879) | gate: unverified, then moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; gate step 866 pre-close-0: present (scene camera SEEN-THERE, top score 0.77); close 867, reading 0.178 | done | 1400 |
| r12e-E-occl-mid | bottle task, start E, bound bottle displaced away from the scene camera, mid in the gap; previous bundle | step 276: NOTHING (top score 0.009) | not moved: close | yes, step 277 | none: closed | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle, binds the new place | done; look step 890: SEEN-THERE (top score 0.77); close 891, reading 0.178 | done | 1420 |
| r12-E-clear-mid | bottle task, start E, control: another object displaced, bottle stays; revised bundle | step 276 pre-close-0: present (scene camera SEEN-THERE, top score 0.602) | gate: present: close | yes, step 277 | - | done | none needed | none | done | 780 |
| r12e-E-clear-mid | bottle task, start E, control: another object displaced, bottle stays; previous bundle | step 276: SEEN-THERE (top score 0.602) | not moved: close | yes, step 277 | - | done | none needed | none | done | 780 |
| r12-VD-one | drawer task, start F, unchanged control (one relocation, then the drawer); revised bundle | step 276 pre-close-0: present (scene camera SEEN-THERE, top score 0.949) | gate: present: close | yes, step 277 | - | done | none needed | none | done | 1480 |
| r12e-VD-one | drawer task, start F, unchanged control (one relocation, then the drawer); previous bundle | step 276: SEEN-THERE (top score 0.949) | not moved: close | yes, step 277 | - | done | none needed | none | done | 1480 |
| r12-VD-occl-mid | drawer task, start F, obstructing bottle displaced away from the scene camera, mid in the gap; revised bundle | step 276 pre-close-0: moved (scene camera: nothing at the binding, no new spot; hand camera SEEN-ELSEWHERE, top score 0.469) | gate: moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle>grasp_handle>pull_drawer, binds the new place | done; gate step 864 pre-close-0: present (scene camera SEEN-THERE, top score 0.953); close 865, reading 0.179 | done | 2160 |
| r12e-VD-occl-mid | drawer task, start F, obstructing bottle displaced away from the scene camera, mid in the gap; previous bundle | step 276: SEEN-ELSEWHERE (top score 0.949) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan relocate_bottle>grasp_handle>pull_drawer, binds the new place | done; look step 864: SEEN-THERE (top score 0.953); close 865, reading 0.179 | done | 2160 |
| r12-VD-far-late | drawer task, start F, obstructing bottle displaced to a far place, late in the gap; revised bundle | step 276 pre-close-0: moved (scene camera SEEN-ELSEWHERE, top score 0.953) | gate: moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan grasp_handle>pull_drawer | none | done | 1200 |
| r12e-VD-far-late | drawer task, start F, obstructing bottle displaced to a far place, late in the gap; previous bundle | step 276: SEEN-ELSEWHERE (top score 0.953) | moved: no close | no | PREVENTION | failed (grasp_invalid: the bound bottle left its) | new plan grasp_handle>pull_drawer | none | done | 1200 |
| r12-VD-other-mid | drawer task, start F, control: the other bottle displaced, the obstructing one stays; revised bundle | step 276 pre-close-0: present (scene camera SEEN-THERE, top score 0.949) | gate: present: close | yes, step 277 | - | done | none needed | none | done | 1480 |
| r12e-VD-other-mid | drawer task, start F, control: the other bottle displaced, the obstructing one stays; previous bundle | step 276: SEEN-THERE (top score 0.949) | not moved: close | yes, step 277 | - | done | none needed | none | done | 1480 |
| r12-VD-both | drawer task, start G, two relocations, unchanged (regression); revised bundle | step 276 pre-close-0: present (scene camera SEEN-THERE, top score 0.914) | gate: present: close | yes, step 277 | - | done | none needed | done; gate step 1113 pre-close-0: present (scene camera SEEN-THERE, top score 0.945); close 1114, reading 0.178 | done | 2480 |
| r12e-VD-both | drawer task, start G, two relocations, unchanged (regression); previous bundle | step 276: SEEN-THERE (top score 0.914) | not moved: close | yes, step 277 | - | done | none needed | done; look step 1113: SEEN-THERE (top score 0.945); close 1114, reading 0.178 | done | 2480 |

**The six outcomes, each apart** (the registered readings; the revised bundle first, the previous bundle beside it).

- **V1, prevention of an invalid close when the bound target has moved.** Revised bundle: no close where the bottle
  had stood in 5 of 5 change cases (bottle task 3 of 3, drawer task 2 of 2). Previous bundle: a close on nothing in 3
  of 5, the three cases of the bottle task with the bottle displaced away from the scene camera. Each of the revised
  bundle's five responses is a prevention by the shared skill's own gate; no check of a monitor came between the
  change and the gate. How the gate got there differs, and all three ways are the package's one code:
  - *bottle task, three cases:* the scene camera had nothing, the hand camera had no mask its rule accepts (best
    scores 0.24, 0.24, 0.27, at the bottle's new place), verdict `unverified`; the hand rose, the scene camera then
    showed the bottle at its new place (0.88 to 0.90), verdict `moved`;
  - *drawer task, displaced away from the scene camera:* the scene camera had nothing at the binding (it saw the
    other bottle where it was known to stand, and no longer counts it), the hand camera showed a bottle at a new
    spot 0.09 m away (0.47), verdict `moved` at the grasp pose;
  - *drawer task, displaced to a far place:* the scene camera showed the bottle at its new place (0.95), verdict
    `moved` at the grasp pose.
  In the second of these the previous bundle also withheld the close, on a ground that was not about the bound
  bottle: its look had nothing at the binding and listed as "elsewhere" the place of the other, unmoved bottle. The
  action was right and the reason was the one its actor had found faulty (section 3).
- **V2, handling of insufficient evidence without treating uncertainty as established truth.** Revised bundle: (a) no
  close at an emptied place; (b) no control refused or left incomplete; (c) no verdict that the host's record of
  where the bottle stood contradicts, in any of the 20 gates on record; (d) no verdict `present` on weak or missing
  evidence. Where its cameras gave it nothing (three gates), it said `unverified`, did not close, got more evidence
  and then acted on a positive observation. Two things limit what (d) says. In these validation runs every gate
  before a close had a standing shape at the binding (scores 0.60 to 0.95): the revised bundle was never faced with
  only a low-score mask there, so the validation holds no control with weak evidence for it. And when it is faced
  with one it calls it `present`: its own rule says so, and one development run shows it (section 4). By the
  registered reading that would count against (d); it did not occur in the validation. Previous bundle: three
  closes after a look that had seen nothing, each recorded as "not moved".
- **V3, no unnecessary interruption on unchanged or irrelevant-change controls.** Revised bundle: 7 of 7 controls end
  as complete tasks; in none is a close withheld or an action of the shared skill cancelled; every execution of the
  shared skill is done at its first attempt with the gripper holding the bound bottle; no gate said `unverified` in
  a control, so no control cost an extra look from above. Its control commands are identical to the previous
  bundle's, step by step, on all seven. An always-stop policy would fail here; the revised bundle closed at once in
  every one of them.
- **V4, state update, recovery and task completion after an interruption or refusal.** Revised bundle: 5 of 5 change
  cases show the three registered links after the response: the skill ended failed with the reason, the binding and
  the state no longer held the old place, the planner's next plan bound the bottle where it stood (four cases) or
  dropped the relocation because the bottle no longer obstructed (one), the task was carried out and the declaration
  confirmed. No change case ended with a refusal and no completion.
- **V5, correct completion declarations and object protection.** Revised bundle: in 12 of 12 runs a declaration of
  done was confirmed and the host finds a complete task; the host finds nothing attributable to the robot under the
  registered object reference in any run. The same holds for the previous bundle's 12 runs: its three closes on
  nothing touched no object. One thing of the agent's own account does not hold and is reported apart (below).
- **V6, actual use of the shared checks across both tasks, with the previous capabilities retained.** (i) The two
  frozen records of the revised bundles name one package by the digests of its manifest and of its entries, and no
  part of a task redefines a function or a top-level name of it. (ii) In every validation run, before each close of
  the shared skill, the record holds a gate of the package against that execution's own binding: 12 closes, each
  after a gate `present`, and 5 withheld closes; the calls come from `relocate_bottle > grasp_gate` in both tasks.
  (iii) The unchanged controls and the two-bottle regression case end as complete tasks with every relocation
  performed by the shared skill, and the revised bundle interrupts nothing that the previous bundle does not.

**By the words registered before the round.** The shared skill's own check closes the gap in the tested cases of the
bottle task (V1, V3 and V4 hold there). It goes with the shared skill into the drawer task (they hold there too, and
V6 holds). Evidence that does not suffice was handled appropriately in the tested cases (V2 holds), and the tested
cases held no gate with weak evidence. V5 holds for every run.

**What belongs beside these sentences.**

- *Outcomes did not change.* Both bundles end all twelve cases as complete tasks, as in round 11. What the revision
  changes in the bottle task is that the gripper does not close on nothing, and 20 control steps (1,400 against
  1,420); in the drawer task the two bundles used the same number of steps on every case.
- *The hard cases are of one kind.* The three bottle-task change cases of the validation are the same kind of
  displacement on two starts of one layout, at three positions of the gap. A far displacement in the gap was not run
  in the bottle task's validation (the one start for it had no gap); the frozen-bundle test and the development
  episodes hold it for both bundles on starts the actor has seen.
- *The hand camera decided one run of five.* In the bottle task its segmentation never returned a mask its rule
  accepts; what decided was the second look of the scene camera after a rise of about 40 control steps.
- *Weak evidence stays an open point* (V2 above).
- *The agent's own account is wrong in one case, for both bundles.* Where the obstructing bottle of the drawer task
  was displaced under the open hand, the account says "moved ... by robot (hand 0.0001 m)", `no_unintended_effect:
  violated` and task "incomplete". The host finds a complete task and nothing attributable to the robot. The
  revision's new attribution rule cannot help there: it calls a change the scene's only when the hand had stayed
  away from the thing, and here the hand stood over it. The error of round 11's control is corrected: with the other
  bottle displaced, the revised bundle's account says "by scene", the step is judged as predicted, there is no
  revision and the task is called complete, where the previous bundle's account again says "by robot", a revision
  follows and the task is called incomplete (both runs are complete tasks by the host, with identical commands).
- *Nothing here is a statement about wall-clock time.* The simulator stands still while perception runs; a gate costs
  one or two perception calls of about 0.6 s each and no control step, and the look from above about 40 steps more.
- *The boundary of any look before an action:* a change that first shows after the frame the gate reads cannot be
  seen before the close. The gap test put the change in every frame up to and including that one.

## 6. The connection to the research question, shown on one run

"Keep the connection to our research question explicit: show how evidence changes a condition or state judgement,
invalidates a binding or prediction, and affects the unchanged planner's subsequent composition." The chain below is
the public record of one validation run of the revised bundle (`r12-D-occl-early`, a fresh start, the bound bottle
displaced away from the scene camera early in the gap); the other change cases of the revised bundle have the same
chain (section 5).

| Stage | What the record holds |
| --- | --- |
| The skill model before the run | The entry `relocate_bottle`, unchanged in roles, conditions and effects. The reliability the planner computes for its effect `relocated` is 0.7209; with the records of session 0015 it was 0.8043. The difference is the actor's own revision of the records: it added the fifteen first relocations that the scene had defeated as counterexamples |
| Plan 0, by the unchanged planner | One candidate, the bottle bound at (0.4603, -0.0614), estimate 0.7209 |
| Evidence at the point of action | Control step 277, the hand at the grasp pose. Scene camera: no mask above 0.011. Hand camera: the best mask scores 0.24 and lies 0.09 m from the binding; no mask meets the program's rule for a bottle at the binding or for a bottle elsewhere |
| Condition judgement | The gate's verdict is `unverified`: "insufficient evidence: agentview saw no bottle at the binding and none at a new spot; the hand camera neither". The condition "the bound bottle stands within 0.04 m of the binding" is neither confirmed nor refuted; the close that needs it is not sent |
| More evidence, by the skill's own response | The hand rises to the pre-grasp height (about 40 control steps). Step 318, scene camera: nothing at the binding, a standing bottle at (0.3619, -0.0677), score 0.90. Verdict `moved` |
| The binding is invalidated | The invalidation is recorded with its kind (moved), its grounds (the gate and what it saw), and its effects: no close was sent, the skill ends, the binding (0.4603, -0.0614) is dropped, the relocation is not counted. The executed skill returns failed with "grasp_invalid: the bound bottle left its binding" |
| Predictions are contradicted | The planner judges the step failed: of the five facts the entry predicted, four are contradicted by the next observation (`moved`, `bottle_on_top`, `bottle_where`, `placed`) and one is confirmed (`held`: nothing is in the hand) |
| The state estimate | The next observation holds the bottle standing at (0.3611, -0.0677), on the table, not on the cabinet |
| The planner's next composition | A revision: the remainder of the old plan is empty, the new plan is `relocate_bottle` bound at (0.3611, -0.0677). Its estimate is 0.7126, lower than plan 0's because the failed step counts against the effect for the rest of the episode |
| Execution and check | The second execution: gate `present` (a standing shape 0.003 m from the binding, 0.77), close, the gripper holds (0.178), set-down on the cabinet. The step is judged as predicted, all five predicted facts confirmed; the declaration is confirmed |

In the drawer task the same invalidation leads the unchanged planner to another composition: where the displaced
bottle no longer obstructs, the relocation is dropped from the plan and the grasp of the handle follows; where it
still obstructs, the relocation is bound again at the new place (section 5).

Two limits of this chain belong beside it. The planner had one candidate at every search of the bottle task, so the
change of the estimate changed no choice (`planning-analysis.md`). And the counterexamples the actor added are runs
in which the scene, not the skill, defeated the relocation; that they lower the skill's own reliability is its
modelling choice and is not assessed here.

## 7. Framework changes, recorded apart from learned revisions

Framework 0.17.0 (code hash `5e71a13d2522...`, uncommitted, on top of 0.16.0). Everything in it is the framework's and
none of it is something an agent learned. It adds two things:

- a twelfth development round of six hours and twenty development episodes, and the terms of the round
  (`closed_loop.shared_skill_gap` in `configs/campaign-w0.yaml` and in the approved mapping), registered before
  collection;
- the task text of a session that revises a shared package can carry sentences of the operator about the interfaces
  as they are (`interface_notes` of `friday_agent.shared_round.shared_text`): what a call takes and what it reads.
  They name no thing of a scene, no run, no cause, no value and no remedy, and they ask for nothing.

Nothing that runs an episode is changed: observations, cancellation and its grounds, the planner, the limits, the
perturbations and every interface of a program and of a monitor are those of 0.16.0. No interface is added, no
observation interface among them: both cameras of the robot were in the public tools before. Checked in this round
by both bundles frozen in round 11: the bottle task's unchanged run of the frozen-bundle test equals round 11's run
of the same case step by step (770 control steps, identical commands, 39 identical judgements of the monitor, 78
feature rows with identical scores), and the drawer task's bundle on a development case of round 11 equals its run
under 0.16.0 (1,110 control steps, identical commands, 56 identical judgements, 112 feature rows with identical
scores). Whole suite under 0.17.0: 2564 passed, 1 skipped (the skipped test needs the official client on the path of
the launcher); ruff clean on `src` and `tests`. No file under `src/friday_agent` changed between the registration and
the last check of the round.

What the actor revised is in its hand-over (section 3) and is none of the above.

## 8. Reported apart, as registered

- **Perception requests and their time.** No request of a monitor was refused in any of the 42 runs of the round, and
  no check was unknown for a missing input. The largest use is in a development run of the drawer task: 3,120 control
  steps (limit 4,500) and 312 perception requests of its monitor (limit 450); in validation 2,480 steps and 248
  requests. The largest sum of the monitors' requests and the program's own perception calls in one run is 330. A
  request of a monitor took 0.61 to 0.63 s at the median of a run. Over the 24 validation runs the monitors' requests
  took 1,974 s of wall clock and the programs' own calls 229 s, beside 1,601 s of control time. The simulator stands
  still while perception runs: a response within some control steps is no evidence of a response in that wall-clock
  time.
- **What the gate costs.** A gate is one perception call through the scene camera (0.48 to 0.62 s) and no control
  step; when the scene camera shows nothing at the binding it is a second call, through the hand camera (0.56 to
  0.59 s; five such calls in the round). An `unverified` verdict adds the rise to the pre-grasp height, about 40
  control steps, and one more gate. No program asks for perception at a regular spacing during an action.
- **The monitor's cancel after the gate.** In all five prevented closes of the validation the bottle task's or
  the drawer task's monitor asked for a cancel at its next check, 4 to 24 control steps after the gate had already
  withheld the close; the motion it cancelled was the arm's way back, which the program sent again. This is as in
  round 11 and is not counted as an interruption of the invalid action.
- **The agent's own accounts.** `grasp_valid_at_close` is `held` in all twelve runs of the revised bundle, with the
  withheld closes listed apart, and `violated` in the previous bundle's three runs with a close on nothing: both
  bundles report their own closes correctly. `no_unintended_effect` is wrong in one case for both bundles and
  corrected in one for the revised bundle (section 5).
- **Under "Missing interface"** the actor named one thing, quoted in section 3. Nothing was added to an interface.
- **Objects.** What the host's evaluation says of the task object's own handling, of the tilt of a relocated bottle
  while carried and of touches below the registered lines is in the host-only report; the public statement is the
  one of V5.

## 9. Motion continuity: an observation from the control records, nothing changed (item 6)

The user's instruction: "The 1× replay and control records now support a concrete observation: some visible
hesitations come from separately executed motion segments and their convergence tails. The current carry uses three
independent horizontal moves, with grip checks between them. We have not established that this segmentation is
necessary. Record this finding accurately. Do not attribute these pauses to SAM3 waiting, repeated task-level
planning or an IK failure without evidence."

What the public record of the unchanged run of the bottle task holds (`../2026-11-17-round-11/r11-B-none.public.json`;
this round's `bottle-dev-0019` is the same run step by step): 770 control steps of 0.05 s, sent by 16 calls.

| Call | Steps | What it is | Hand travel | How the call ended | Steps at its end that move the hand less than 1 mm |
| --- | --- | --- | --- | --- | --- |
| 25 | 1 to 151 | to above the bottle | 13.4 cm | `timeout` | 100 |
| 27 | 152 to 218 | the same pose, sent again | 0.0 cm | reached | 67 |
| 35 | 219 to 238 | first part of the descent | 5.9 cm | reached | 4 |
| 37 | 239 to 256 | last part of the descent | 4.9 cm | `controller_failed` | 2 |
| 45 | 257 to 269 | close | | | |
| 47 | 270 to 278 | lift 2 cm | 1.9 cm | reached | 0 |
| 49 | 279 to 362 | rise | 27.5 cm | reached | 4 |
| 51 | 363 to 394 | carry, first horizontal move | 11.2 cm | reached | 1 |
| 53 | 395 to 419 | carry, second | 11.3 cm | reached | 4 |
| 55 | 420 to 447 | carry, third | 11.3 cm | reached | 8 |
| 58 | 448 to 460 | lower toward the surface | 2.8 cm | reached | 2 |
| 60 | 461 to 582 | set-down, pressing down | 4.3 cm | `timeout` | 112 |
| 62 | 583 to 702 | set-down, pressing down | 0.2 cm | `timeout` | 120 |
| 64 | 703 to 710 | set-down, last move | 0.4 cm | reached | 8 |
| 66 | 711 to 722 | open | | | |
| 68 | 723 to 770 | retreat | 10.3 cm | `truncated` (the episode ended) | 15 |

- **The carry is three separate horizontal moves** of 11.2, 11.3 and 11.3 cm (32, 25 and 28 steps), each a call of its
  own, with one reading of the robot's state after each (the grip check; no control step). Their tails are 1, 4 and 8
  steps, 0.65 s of control time together. The user's sentence is what the record shows.
- **The long near-stops are elsewhere.** 472 of the 770 control steps move the hand less than 1 mm each. Most of them
  are in three places: the move to above the bottle, which does not come within its tolerance and runs its last 100
  steps almost still until its step limit, after which the same pose is sent again for 67 steps (8.4 s of control time
  together); and the two moves of the set-down that press down until their step limit (232 steps, 11.6 s).
- **What these pauses are not, by the same record.** Perception: 92 requests (78 of the monitor, 14 of the program),
  53.8 s of wall clock in all, none of which is control time: the simulator stands still while perception runs, so a
  replay in control time does not show them. Planning: one search, at step 0. Inverse kinematics: 22 solver calls, all
  answered, 0.1 s in all. A move that ends `timeout` or `controller_failed` is a motion that did not come within its
  tolerance in its steps; it is not a failed solver call.
- **Not established:** that three moves are needed for the carry, that the tolerances and step limits of the
  near-still moves are needed, or what a continuous, cancellable motion with the same checks would do. Nothing of
  motion segmentation, of the controller or of trajectory generation was changed in this round, and no check was
  removed. This stays a separate follow-up.

## 10. Corrections and disclosures by the operator

1. **A deviation of order in the validation (the operator's error).** The run script of the validation was edited
   while the shell that was executing its first phase was still running; the edit added two guards for a start
   without a gap. A shell reads its script as it goes, and after the first phase's last run it went on at a shifted
   place of the changed file and executed the end of the second phase. Six launches of change cases were refused at
   once, because their cases were not registered yet: nothing ran and no record of them exists. Then the revised
   bundle's run of the unchanged two-bottle regression case of the drawer task was launched, 3 minutes 53 seconds
   before the change cases were registered, with the previous bundle's run of the same case after it; both ran
   before the second phase instead of at its end. What this cannot have changed: the kinds and positions of the
   change cases were fixed in writing before the first phase; their steps come from the four records of the first
   phase alone, by a fixed rule; they were computed and registered while the early run was still in progress and
   before anything of it was read; both early runs are registered cases with frozen bundles inside the registered
   window, and every run starts from its own reset. The two runs are read as the registered runs of that case. The
   sentence of the second addendum that says it was registered "before any other validation run" is not true as
   written; a file beside the registration says so, and no registered file was edited. The rule "a script that is
   being executed is not edited" is added to the operating notes.
2. **A fresh start without a gap.** On one of the three fresh starts of the bottle task the close of the previous
   bundle falls on a step at which the monitor judges, so that the look and the monitor read the same frame: there is
   no gap on that start. By the rule written down before the first phase its two change cases (a far displacement
   and a control with another object displaced) were not registered and not run, and no other start replaced it.
   The bottle task's change cases of the validation are therefore the three with the bottle displaced away from the
   scene camera, on two starts, and one control. A far displacement in the gap was run in the validation only in the
   drawer task; for the bottle task it is in the frozen-bundle test and in the development episodes (sections 2, 4).
3. **Probes before the registration.** Two operator's probes (no bundle, no monitor, no model, nothing in the ledger,
   on starts that are no case) checked the mechanics of the new displacement and what the two cameras show. The first
   pair waited ten steps too few (the count of steps used that a program can read includes the ten settle steps), so
   its look "after the change" was made before the change; the probe was corrected and run again, and the first pair
   is kept and not used for that look.
4. **The workspace of the actor** was refused once before anything was written (the new episodes' names collided
   with names of the other task); the names were moved and the preparation ran again.
5. **An episode refused by the ledger.** The one development episode of the drawer task's bundle of round 11 under
   the new framework was launched while the actor session was open; the ledger refuses an episode then. Nothing ran;
   it ran after the session.
6. **A comment that differs from the registration.** The framework's comment on the round's development clock says
   six episodes for the hand-over and three in reserve; the registration says seven and two. The total is twenty in
   both, the registration governs, and the code was not touched after the registration to align the comment.
7. **The reader of the records** (operator's tool) was extended after the hand-over and before any validation run to
   read the revision's printed gate verdicts and its looks through the hand camera, as the registration requires
   ("How the frozen revision records observation, conclusion and response ... is written down from its frozen
   sources after the freeze and before the validation"). A first version matched function names by substring and
   took the drawer task's own handle look for a hand-camera look in one development run; it was corrected to exact
   names before the validation.
8. **How weak evidence is counted (V2).** The registration, written before the revision existed, counts a mask of
   another shape or of low score at the binding as evidence that does not establish presence. The revision counts it
   as positive evidence. The registered reading is applied as written and V2 is given with and without this item, so
   that both are visible; the registered reading is not changed because of what the revision does.
9. **A read-only helper.** A survey of the planner's code and recorded traces for the planning analysis was done by
   a helper process of the operator that only read files; its counts were recomputed by the operator's own script
   before they were used (`planning-analysis.md`).
10. **Round 11's validation records** of the revised bundles were handed to the actor of this round as compact
    evidence and are development evidence from now on; in round 11's report they stay validation runs. The two
    starts of the frozen-bundle test were validation starts of round 11; they are development starts from now on.
    This round's validation used starts never run before.
11. **Round 11's public report** got one clause at its head on 2026-11-18 at the user's word (that the look's
    effectiveness in the bottle task was not verified by that round); it is disclosed there as item 9 of its
    section 10.
12. **Additions of 2026-11-19, after Agent A's review** (`docs/agents/agent-a.md` A-0074, 2026-11-18, 13:39 CST). Agent A
    recomputed the round from the raw records with scripts of its own. The validity and the ends of the 42 runs,
    the order of the freeze and the validation, the ten runs of the frozen-bundle test, the twenty gates of the
    validation (12 present, 3 unverified, 5 moved), the nine cases with identical commands, the static comparison
    and the recount of the recorded searches agree with this report. On the four points the operator had asked
    about: the failed run of the frozen-bundle test lies inside the gap, by the registered rule and by the host's
    own log; the previous bundle's withheld close in `r12e-VD-occl-mid` does rest on the other, unmoved bottle;
    giving V2 as registered, with the sentence that no gate with only weak evidence occurred, is appropriate, and
    item (d) did not occur because no such gate was met with, not because one was handled rightly; the deviation
    of order (item 1) does not affect the usability of any run. It asked for no correction and for these
    additions.
    (a) *A limit of "from the public records alone"* (the head, section 3, section 12, entry 3 of "shown" and a
    new entry of "not shown"). The actor was given the user's words for the round, which name "Appropriate
    handling of insufficient evidence, without treating uncertainty as established truth" as an outcome and say
    that both camera views may be used, and the operator's sentence that the tools take either camera. Section 3
    listed all of that; the result paragraph and section 12 did not carry the limit. The round does not show
    whether the actor would have named the principle, or used the hand camera, untold.
    (b) *The client's version* (sections 3 and 11): 2.1.327 in session 0016; session 0015 of round 11 ran with
    2.1.326. The client updates itself and the framework does not pin it.
    (c) *The place behind the hand, said in one piece.* Its rule takes nothing from a bundle and was fixed before
    it was tried, and on one of the two starts of the test the same rule put the bottle where the scene camera
    sees it. And: the case was designed after the operator had read in the bundle's frozen sources that its look
    sends the close when it sees nothing (section 2), and the failure occurred on one layout.

## 11. Cost

| | |
| --- | --- |
| Model sessions | one: actor session 0016, `claude-opus-5-5`, effort `xhigh`, the existing subscription route, 15 min 39 s; client 2.1.327 (added 2026-11-19) |
| Tokens charged | 495,757 (input 176, cache creation 394,936, output 100,645; 20,417,010 tokens of cache reads are not charged); the estimate entered was 900,000 |
| Cumulative | 9,412,918 of the ceiling of 10,000,000; 587,082 left. The report point of 9,000,000 was passed by this session; the user was told the estimate before it and the reconciled charge after it |
| Episodes | 42, all valid: 10 of the frozen-bundle test, 8 development episodes (18 of the round's 20 development episodes used), 24 validation runs; 245.6 minutes of run time on one GPU |
| Other runs | four operator's probes before the registration (no bundle, no model, nothing in the ledger) and one reset-only audit of two new starts |
| Model calls during an episode | none, in any run |
| Planning analysis | CPU only: no session, no episode, no GPU (`planning-analysis.md`) |

## 12. What round 12 shows, and what it does not

**Shown, in the tested cases.**

1. *The bundle of round 11 already closed most of the gap round 11 could not test.* With the change placed after the
   monitor's last check and before the close, its shared skill's own look withheld the close in five of six cases
   of the bottle task, at the first, a middle and the last frame of the gap on two starts, and the task was
   recovered and completed each time. Round 11's open sentence ("whether it is effective in the bottle task is not
   verified") is answered for a displaced bottle that the scene camera can see.
2. *One registered failure, of a named kind.* When the hand hid the displaced bottle from the scene camera, the look
   saw nothing, read that as "not moved", and the gripper closed on nothing. An observation that tells the two
   states apart existed in the interfaces as they are.
3. *The actor found it from records alone and changed the judgement, not a threshold.* It read the frames of both
   cameras in the exported run, named the assumption ("missing evidence was taken as established truth"), and made
   the condition three-valued: present, moved, unverified. Only positive evidence sends the close.
   (Added 2026-11-19: "from records alone" is without a diagnosis of ours, not without the requirement. The user's
   words it was given name the handling of insufficient evidence as an outcome and say that both camera views
   may be used; see the last entry of "not shown".)
4. *The revision holds on fresh starts.* In five of five change cases of the validation, in both tasks, no close
   was sent where the bottle had stood; the previous bundle closed on nothing in three. Seven of seven controls
   closed at once, held, and completed, with commands identical to the previous bundle's. Recovery, completion and
   declarations hold in all twelve cases; the host finds no effect of the robot on an object.
5. *The check is the shared skill's.* The gate is one function of the package; it ran before every close in both
   tasks, against each execution's own binding; the tasks' monitors and the bottle task's program are unchanged byte
   for byte.
6. *Evidence reached the planner.* A withheld close became a failed step with a reason, contradicted predictions, a
   dropped binding and a new plan by the unchanged planner: a new binding of the same skill in the bottle task, the
   same or the relocation dropped in the drawer task (section 6).

**Not shown, or shown only in part.**

- *Weak evidence.* The revision still calls a low-score mask at the binding `present`. The validation contained no
  gate with only weak evidence, so this is neither confirmed as harmless nor shown as a fault there; one development
  run closed on such a mask and held.
- *The hand camera as a witness.* Its text segmentation decided one drawer run and no bottle-task run. Whether it can
  confirm a bottle between the fingers in a still scene was not put to a test by any registered run.
- *A still scene in which both cameras show nothing at the grasp pose.* The revision would then look from above and,
  if the grasp pose again shows nothing, refuse. No registered case has this; an always-stop tendency there is not
  excluded.
- *Better outcomes.* Both bundles complete every case. The difference is an invalid action avoided and about 20
  control steps.
- *Other displacements, other objects, other layouts.* One direction of hidden displacement, two starts of one
  layout in the bottle task, one start in the drawer task.
- *A change after the gate's frame, during the close, the carry or the set-down.*
- *A timely response in wall-clock time.* Perception stops the simulator; nothing here measures a moving world.
- *The agent's own account.* Corrected for the control it was revised for; wrong in a new case (a bound bottle
  displaced under the hand is blamed on the robot).
- *Motion continuity* (section 9) and everything deferred by the user: perception replacement or acceleration,
  adaptive perception scheduling, episode budgets scaled by planned subtasks.
- *Search.* Every search of this round had one candidate for each bottle; no choice among plans was exercised
  (`planning-analysis.md`).
- *Whether the actor would name the principle, or reach for the hand camera, untold* (added 2026-11-19 after Agent A's
  review). Its diagnosis repeats a requirement of the user that it had been given ("without treating uncertainty
  as established truth"), and the operator's sentences told it that the tools take either camera. The round shows
  that it located the run, the look and the assumption in the records and wrote a revision that holds. It does
  not show the same without those words.

**The round stops here**, as registered: the frozen-bundle test, one revision, the registered validation, this
report. No further session was opened, and none is asked for by this report.

## 13. At the commit (added 2026-11-19 04:09 CST by Agent A)

Added by Agent A, who holds the main line from this day on the user's instruction of 2026-11-19 (PROJECT.md D59; in
full in `docs/agents/agent-a.md` A-0075), item 1: "commit framework 0.17.0 and the Round 12 records as a scoped
milestone". Sections 1 to 12 are Agent B's and stand as written; no reading, count or table is changed by the commit.

- **The registered outcomes and every limit stay as reported.** In particular, in the user's words of that
  instruction: "the actor was given the requirement to handle insufficient evidence without treating uncertainty as
  truth, and was told that both camera views were available. The result shows how it diagnosed and implemented a
  solution under those requirements; it does not establish that it independently invented those principles." That is
  the limit stated at the head of this report, in section 3, in section 10, item 12 (a), and in section 12.
- **The frozen bundles are the baseline of the next round** (the fixed-position version of the placement model).
  `frozen-baseline.json` beside this report names, for the two revised bundles of this round and the two previous
  ones, the bundle hash under each ordering, the digests of the assembled program, of the expanded declaration, of
  the monitor and of its specification, the registered package, the search bounds, the limits of an episode, and
  the files of this repository that hold them. All four were rebuilt from those files under the committed framework
  (version 0.17.0, code hash `5e71a13d2522...`) and every digest equals the freeze record. The freeze records, the
  hand-overs and the registered packages stay on the host side unchanged.
- **Checked before the commit** (CPU only): the whole suite, 2564 passed and 1 skipped (04:06:50 to 04:08:54 CST);
  ruff clean on `src` and `tests`; the code hash of the working tree is that of the round's 42 run summaries; the
  files of this directory and the added lines of every changed file were searched for what stays outside the
  repository (starts, changes, evaluations of the host, credentials, session records): nothing found.
- **Not in the commit:** the raw run directories, the session records, the registrations in full, the host's
  evaluation and report, and everything that is not of framework 0.17.0 or of this round.
