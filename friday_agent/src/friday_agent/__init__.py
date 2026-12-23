"""Friday agent: execution layer in which generated control, monitoring and
recovery programs run without any LLM call between reset and termination.

Built on ASPIRE v1 (``cap_harness``), which stays read-only. This package adds
what Friday needs on top of it: a lifecycle gate with action cancellation, a
whitelist projection of step feedback, monitors declared by a MonitorSpec,
sandboxed worker processes for the code of a bundle, records on disk, a
host-only evaluator, a shared usage ledger and a launcher for offline roles.

0.2.0 (2026-11-13): the program and the monitors of a run execute in worker
processes; 0.1.0 executed them in the process of the host.

0.2.1 (2026-11-13): what the subscription rehearsal found. The names of the
executor's language are documented for programs and monitors; a monitor that
reads a name it is not given is refused before the episode; a monitor's error
is recorded with one line of its text and its line; the launcher keeps the
client's own transcript with the host and reads the effort that was sent.

0.2.2 (2026-11-13): a second rehearsal (the user's ruling of that day). The
ledger carries the operator's entry of an approval; a rehearsal starts only
while the ledger and the campaign configuration name the same number; a
rehearsal can use the ledger of the cycle from a run directory of its own.

0.3.0 (2026-11-13): the first episodes on the real LIBERO simulator. A host
entry runs one planned episode on upstream's ``OffScreenRenderEnv`` behind the
gate (``libero_episode``); the simulator's whole state is kept for the host at
the reset and at every step; every call of a perception or planning provider
is written to the public record; the development clock starts immediately
before the first development reset.

0.4.0 (2026-11-13): the first development cycle (the user's instruction of
that day). A public record is exported for inspection in the layout of ASPIRE
v1's recorded runs, with upstream's own keyframe and overlay code
(``trajectory``); a monitor can be given the camera calibration and features
the host computes with a fixed perception module on the frames of its checks
(``features``), within the campaign's limits; rows carry the index of the
tool call the host was serving; the workers make the first call of the array
reductions before a source runs; the host measures a development episode
against its motion reference (``motion_score``); the ledger carries the
amendment of the development clock and the window it opens; ``development``
drives one cycle: prepare a workspace, run an actor session, run what it
handed over.

0.5.0 (2026-11-13): the continuation batch (the user's instruction of that
evening). Two corrections by the framework, found in the first development
cycle and not learned by an agent: the documentation of the gripper tools
says which openings the robot holds (``api``), and a failure of a provider
reaches the program, the public record and an export without the address of
the service or the text it answered (``providers``). An actor session can be
required to hand over a monitor, is handed requirements of the task that the
user gave, and is told what each request of a monitor does; the one
continuation batch is activated by a record (``development``). The host
measures what an episode did to the objects the task does not ask to move
(``disturbance``), apart from the benchmark's own criterion.

0.6.0 (2026-11-14): the round of the user's instruction of that day. Three
corrections by the framework, none of them learned by an agent. (1) The
geometry of a feature candidate (``geometry_stats``, ``features``): until
now it carried the sizes of a PCA-oriented box along the box's own axes
under a name and a documentation that read as sizes along the robot frame's
x, y and z, without the orientation of the box; it now carries sizes along
the frame's axes, the oriented box with its axes, and the statistics of the
points, each defined with its frame and unit, and the program documentation
of ``estimate_geometry`` says what its extents are. (2) The host's
evaluation of dropping (``disturbance``, version 2): the height below the
start keeps its measurement under that name; dropping is a descent while
nothing carries the object; what the record cannot decide is unknown or not
evaluated; version 1 results are not rewritten. (3) Frozen checks and the
final report run inside windows of their own in the ledger. New: CPU
diagnostics from a public record (``replay``): feature requests told again
from their recorded masks and depth, and a monitor judged again, open loop;
the ledger carries an amendment of the allowance and a further development
round with a readiness checkpoint; a later bundle is frozen beside the
first; an actor session can be scoped to diagnosing and revising the monitor
that ran; a final-report session of a round (``development``).

0.7.0 (2026-11-14, afternoon): preparation of the round after it (the user's
instruction of that day, about 15:20 CST). One correction by the framework,
not learned by an agent: until 0.6.0 every actor task said that the program
runs "from the same start", while a frozen bundle was then also run from
other starts of the task; the task of a session can now say what is true,
that what is handed over runs from several starts, among them unseen ones
(``development.task_text(reliability_revision=True)``). New: that session
scope (why the monitor declared in some runs and not in others, and a
monitor that holds on unseen starts; no thing, cause, parameter or formula
is named); the groups of handed episodes that ran one bundle are read from
their public records; every export has a ``digest.md`` of what its monitors
judged; the audit of initial states (``init_audit``: resets only, states
compared within a tolerance); the latency of a declaration in the host's
completion score; a stage that was interrupted can be given a fresh window
by an entry of the operator (``ledger.reopen_stage``). Added the same
evening, before the commit, on the user's instruction of about 17:30 CST:
the allowance is 4,500,000 and the ledger takes each amendment the
configuration lists as an entry of its own; a third round on the terms of
the second; the session hands over its learning records with its code
(``development.LEARNING_RECORDS``: diagnosis, changes, expected outcomes,
lessons, each statement marked verified or hypothesis); a report is compiled
from those and from the host's structured results, with no report-only
session over the full traces by default; ``outcomes`` puts the host's scores
of runs side by side for such a report (host-only; it decides nothing).

0.7.1 (2026-11-14, evening; before any development run of round 3): a
development episode can start from another start whose record the actor of
that session was handed (``development.handed_starts``, ``episode --seed``):
the starts of seeds 1 to 3 are development cases since their records are
handed. A start whose record the actor was not handed is refused, so a start
kept for validation cannot become a development start.

0.8.0 (2026-11-14, night; the user's instruction of about 20:55 CST): the
next milestone is a small, executable demonstration of searchable and
composable skill models learned from experience. An actor hands over a
skill model (``skill_model``): a declaration of skills with their roles and
open parameters, candidate generators, conditions, predicted effects and
checks, each claim with its records and its scope, and the functions it
names. A generic, bounded local search of the framework
(``isolation.planner``) is the only entry of such an episode: it observes
through the model, selects bindings, parameters and a short sequence of
skills, executes one skill at a time, compares each prediction with what is
observed and revises the rest within bounds. Predicted facts stay apart
from observed ones; a learned or uncertain condition lowers an estimate and
never excludes; no model is called and no state of the simulator is read.
The ordering ``neutral`` is the paired check: the same skills, candidates,
bounds and execution checks without the estimates a model's records give.
The planner's trace is in the public record (event ``skill_search``) and in
every export (``trace/search.jsonl``, ``digest.md``). The host can build an
episode from a registered variation of the scene (``scene_variant`` of a
plan; host-only), and the cases of a round -- development, validation,
spares, each a situation and a seed -- are registered once, before any
episode (``skill_round.register_cases``). A fourth round and the bounds of
the search are in the configuration; the allowance is unchanged.

0.9.0 (2026-11-15, by Agent B as operator of the round; the user's
instruction of about 02:35 CST): the round after the first skill model tests
whether an actor can learn a better searchable and composable model from the
evidence of its own runs. Nothing of the planner is changed. Generic resource
limits are raised for a situation with two obstructing objects, registered
before collection and the same for the earlier and the revised model: an
episode has 3,000 control steps in place of 2,000 (``episode_limits`` of the
campaign, applied to every plan of ``development``), its monitors may make
300 perception requests in place of 200, and four bounds of the search are
raised (skills in a sequence 3 to 5, generator calls of a pass 24 to 120,
solver calls 60 to 120, executed skills 4 to 6). Earlier results stay under
the limits their records name. A situation may carry a registered
perturbation (``perturbation``; host-only): one thing the host does to the
scene once, when a condition on the simulator's state holds -- for the
recovery probe a carried object is set standing below the hand. It is
configuration of a run, not part of a bundle, and no public row tells of it.
An actor session can be scoped to revising the skill model it handed over
before (``skill_round.revision_text``, ``prepare --revision``): it is handed
the runs of its own model and told truthfully that the number and the
arrangement of things can vary; no cause, representation or action is given;
changes of the model and changes of the execution are asked for apart; the
declaration of the last hand-over is in ``out`` with the code; the limits
that were raised are named with what they were. The outcome rows tell which
limits a run reached and what a perturbation did (``outcomes``). The
allowance is 5,000,000, a fifth round is in the configuration, and the
effort of the implementation is ``max`` (the user's word of that day).

0.10.0 (2026-11-15, by Agent B as operator; the user's follow-up instruction
of 09:49 CST): what follows round 5. Nothing of the planner, of the limits of
an episode or of the bounds of the search is changed. The allowance is
6,000,000; a sixth round and the terms of the follow-up (six frozen episodes
and one attribution comparison without a model session, then one focused
actor session with its validation) are in the configuration, registered
before anything of it was launched. A stage that ended can be given one more
window by an entry of the operator from the development entry
(``stage-reopen``); the window that ended stays on record. A second kind of
registered perturbation exists (``perturbation``; host-only): a standing
object is moved once, at a registered step, while nothing lifts it -- a
positive control for a monitor that has to report a real displacement. An
actor session can be scoped to what its monitor judged in the runs of its
bundle (``skill_round.judgement_text``, ``prepare --judgement``): it is asked
to establish from the records which events the scene supports, to diagnose
the others and to revise the monitoring while it still reports real adverse
effects; no finding, cause or way to decide is given; evidence, proposed
changes and expected outcomes are required before anything runs. Its
workspace gets a compact evidence package beside the full exports
(``development.evidence_package``: one line per handed episode and one line
per check of its monitor, made from the exports only).

0.10.1 (2026-11-15, by Agent B as operator; the user's instruction of about
19:28 CST): the allowance only. It is 10,000,000 (4,000,000 added to
6,000,000, every earlier charge retained, one more entry in the ledger). The
campaign names the number of cumulative use at which the user asked to be
told again (9,000,000); the ledger's summary says when that report is due and
refuses nothing because of it. No per-session allowance exists or is added.

0.11.0 (2026-11-15, by Agent B as operator; the same instruction, items 4 and
6): the host's side of a probe of the closed loop. Nothing of the planner, of
the limits of an episode or of the bounds of the search is changed, and
``isolation`` is untouched. What the host itself changed in a scene stays
apart from what the robot did (``disturbance.attribute_host_changes``): the
series of an object the host moved is cut at the change and each part is
measured against the pose it started in, under the registered reference; the
result is written beside the other evaluations and rewrites neither. A run
with a registered perturbation says at the top of its host summary whether
the host made the change (``registered_change``: applied, not applied,
failed), and the outcome rows carry it: a change that did not happen is not
read as an agent that missed it (Agent A's review, A-0064 (2)(vi)).

0.12.0 (2026-11-15, by Agent B as operator; the same instruction, items 3 to
8): what the learning step after the probe, a review, a curation and a reuse
on a nearby task need.
Nothing of the search, of the limits of an episode or of the bounds is
changed, and a skill model without the one new optional entry runs as
before, row for row. A second task of the scene family has plans of its own
(``libero_episode.plans``: two tasks of the suite, each with the operator's
look-only program) and the development entry names the task it works on
(``--plan``). A skill package is reusable skill code selected from a
hand-over (``skill_package``): a selection can be given by the names of
functions, and the host then copies them from the hand-over with what they
reach and read, as they are; a package is checked without being run, each of
its functions is told as identical to the hand-over's, changed or new, and what
runs for a session that was given one is the source assembled from the
registered package and the session's own program, with what became of each
function of the package (reused unchanged, rewritten, unused, added, called
by the session's code) written beside it. A lightweight offline role,
``skill_reviewer``, reviews a hand-over against the compact evidence of its
runs and curates such a package when asked (``development.prepare_review``,
``run_review``; phase ``confirmation``, no window of a round); it runs
nothing and registers nothing. Compact evidence gives an episode in a small
dictionary made from its public record only (``evidence``). A fresh actor
can be prepared for a task it has not worked on with a registered package
and no last hand-over (``prepare --package --reuse``;
``reuse_round.reuse_text``), and hands over what it reused, parameterized,
added and rewrote. A skill model may name ``conclude``: its own account at
the end of an episode, of the complete task, of each requirement and of what
it would revise, recorded as a row of the planner's trace and deciding
nothing. The task of a revision of a skill model can say, truthfully and in
general, that a scene can change while the robot works, and can make the
model's own account part of the hand-over (``prepare --revision
--scene-changes --require-account``; a declaration without ``conclude`` is
then refused before an episode). What follows round 6 is in the
configuration, registered before collection (``closed_loop``): the probe of
the frozen bundle and, as a seventh development round on the terms of the
sixth, the learning step that follows it, with its validation window.

Version 0.13.0 (2026-11-16) registers the reuse step (the same instruction,
items 7 and 8) and changes nothing else: an eighth development round on the
terms of the seventh with one episode more, because the first record of a
task that has none is the operator's look-only collection, and the terms of
the step under ``closed_loop.reuse_step`` (the task, where the package comes
from and who selects it, what a fresh actor is and is not given, what is
recorded apart, and that no comparison without the package is run here). The
planner, the limits of an episode, the bounds, the interface of a program,
of a monitor and of a skill model are those of 0.12.0.

Version 0.13.1 (2026-11-16) corrects one omission in what a fresh actor with
a package is told. Every other first task text says that the monitor judges,
during the episode, whether the task is complete and is what declares it,
and that the program has to keep sending control steps while the monitor
looks; ``reuse_round.reuse_text`` did not. The first such actor handed over
a monitor that never declares, and its development episode ended with the
task's criterion met and nothing declared. The sentence is now in that task,
and a later session of an actor that was given a package is told it once
more (``reuse_round.completion_note``). Text only: nothing that runs an
episode, plans, checks or scores is changed.

Version 0.13.2 (2026-11-16, after the last check of round 8) corrects the
static record of what a session did with a package
(``skill_package.reuse_record``). It follows names, and it took a local
variable of a session's function for a use of a package function of that
name: in round 8 one such variable made it count five functions (50 lines)
as reused that the session does not use. A function's parameters and the
names it binds are now its own. Nothing that runs an episode is changed, and
a package is selected and copied as before.

Version 0.14.0 (2026-11-16) is for the round in which an actor revises a
skill package that two tasks share (the user's instruction of 2026-11-16,
about 11:52 CST; PROJECT.md D55; ``closed_loop.shared_revision``, round 9).
Everything in it is the framework's: none of it is something an agent
learned, and a report keeps it apart from what an actor revised (item 4 of
the instruction: "Record framework corrections separately from learned
revisions").

Corrections of what the framework provides ("reliable observations,
cancellation and reason propagation, termination reporting, bounded search,
and execution interfaces"):

- The grounds of a cancellation reach the program. When a monitor's request
  cancels an action, ``error.details["monitor_request"]`` of that action's
  result now carries what the monitor said in that judgement
  (``judged_at_step``, ``goal_status``, ``progress_status`` and its
  ``deviation_events``, bounded) beside the request and the monitor's name.
  Until now a program learned which monitor had asked and not why, so no
  program could tell one reason from another without looking again itself.
  What a program does with a reason stays the program's.
- The planner says how an episode ended. Its ``end`` row, and the ``end`` a
  model's ``conclude`` is given, carry ``episode_end``: the public reason by
  which the episode ended when it ended during the program
  (``declared_done``, ``step_budget``, ...), or nothing when the planner
  ended by itself. Round 8 froze a bundle on an end row that said "the
  episode ended" where the episode had been declared done.
- ``development.limit_changes`` tells the amendments of the latest round
  that amended anything, and no longer the last amendment of each list
  whichever round it was of.

Additions:

- The origin of every tool call. The program worker sends, with each call,
  the functions of the program that are on the call stack, and the public
  record keeps them (``call_origin``). ``skill_package.execution_record``
  reads from them which functions sent the control steps of each executed
  skill and whether each is a function of the package or of a task's own
  program: reuse is read from execution, not from a count of calls.
- A package shared by several tasks. A package can hold the entries of the
  declaration for the skills it shares; a task's declaration takes one by
  its name and gets the entry as it is
  (``skill_package.expand_declaration``, ``development.declaration_of_session``);
  a task's part may not replace a function of a shared package
  (``development.shared_refusals``). ``shared_round`` prepares a session
  that revises such a package for two tasks at once and splits what it
  hands over into one registered package and one part for each task.
  ``skill_package.remainder`` takes out of a program what a package holds of
  it; ``skill_package.package_diff`` tells what became of each function of
  an earlier package.
- The limits of an episode from round 9 on: 4,500 control steps and 450
  perception requests of its monitors, registered before collection and the
  same for the bundles that are compared. A ninth development round of six
  hours and fourteen episodes.
- A third kind of registered perturbation,
  ``standing_object_shifted_in_motion``: a standing thing is displaced once
  the hand has travelled a registered distance, that is while a motion of
  the robot is under way, whatever step that motion starts at. Host-only.

Version 0.15.0 (2026-11-16) is for the round on a change of the scene after
the shared skill's last check (the user's instruction of 2026-11-16, about
19:25 CST; PROJECT.md D56; in full in docs/agents/agent-a.md A-0069;
``closed_loop.interruption_response``, round 10). Everything in it is the
framework's, and nothing that runs an episode is changed: observations,
cancellation and its grounds, the planner, the limits and every interface of
a program and of a monitor are those of 0.14.0, so a bundle frozen under
0.14.0 behaves under 0.15.0 as it did.

- A fourth kind of registered perturbation,
  ``standing_object_shifted_on_approach``: a standing thing is displaced
  once the hand has come within a registered distance of a thing, which can
  be that thing itself (the thing the hand is coming for is gone when the
  hand arrives) or another one (a control). The condition is on where the
  hand is relative to a thing, so the change comes at the same point of an
  approach for any bundle, after whatever that bundle looked at on its way.
  Host-only.
- A tenth development round of six hours and fourteen episodes, and the
  terms of the round, registered before collection: one primary situation
  with an unchanged and an irrelevant-change control, the counterexample
  from the bundle frozen in round 9, six links scored apart, validation on
  starts and change timings no role was handed, a regression set for both
  tasks.
- A later session that revises a shared package can be told what the round
  is for in the user's own words (``round_focus`` of
  :func:`friday_agent.shared_round.shared_text`) and asked to read every run
  against what the user requires as well as against its own predictions,
  and to name the observations that justify each change
  (``read_against_requirements``). The text names no thing of a scene, no
  run, no cause and no remedy.

Version 0.16.0 (2026-11-17) is for the round on the validity of a grasp at
the point of action and on the checks that go with the shared skill (the
user's instruction of 2026-11-17, 01:28 CST; PROJECT.md D57; in full in
docs/agents/agent-b.md B-0093; ``closed_loop.execution_validity``, round 11).
Everything in it is the framework's, and nothing that runs an episode is
changed: observations, cancellation and its grounds, the planner, the
limits, the perturbations and every interface of a program and of a monitor
are those of 0.15.0, so a bundle frozen under 0.15.0 behaves under 0.16.0
as it did. No interface is added: the monitor interface has no
phase-adaptive scheduling, and none is introduced.

- An eleventh development round of six hours and sixteen episodes, and the
  terms of the round, registered before collection: the capability that is
  required, the two kinds of response that are legitimate and are reported
  apart, what is verified after a stop, the checks in both tasks, validation
  on new starts and on change timings that cover different positions in the
  monitoring cycle, what stays deferred.
- A session that revises a shared package can be told more about the limits
  as they are, in sentences of the operator that say what a limit counts
  and what it does not (``limit_notes`` of
  :func:`friday_agent.shared_round.shared_text`), and can be asked to work
  with the interfaces as the guides describe them and to name exactly what
  is missing, with the smallest general extension, where they do not carry
  what it has reason to want (``interface_gaps``). Neither names a thing of
  a scene, a run, a cause, a value or a remedy.

Version 0.17.0 (2026-11-18) is for the round on the shared skill's own
check before the close (the user's instruction of 2026-11-18, 00:16 CST;
PROJECT.md D58; in full in docs/agents/agent-b.md B-0098;
``closed_loop.shared_skill_gap``, round 12). Everything in it is the
framework's, and nothing that runs an episode is changed: observations,
cancellation and its grounds, the planner, the limits, the perturbations
and every interface of a program and of a monitor are those of 0.16.0, so
a bundle frozen under 0.16.0 behaves under 0.17.0 as it did. No interface
is added, no observation interface among them: both cameras of the robot
were in the public tools before.

- A twelfth development round of six hours and twenty episodes, and the
  terms of the round, registered before collection: a frozen-bundle test
  first, with the change after the monitor's last periodic check and before
  the close and with controls in which the target is still there; at most
  one revision by the actor, and only if that test reveals a failure;
  validation of a frozen revision on fresh cases in both tasks, six
  outcomes apart; the point at which the round stops; what stays deferred.
- A session that revises a shared package can be told facts of the
  interfaces as they are, in sentences of the operator that say what a
  call takes and what it reads (``interface_notes`` of
  :func:`friday_agent.shared_round.shared_text`). They name no thing of a
  scene, no run, no cause, no value and no remedy, and they ask for
  nothing.

Version 0.18.0 (2026-11-19) is for the round on placement candidates (the
user's instruction of 2026-11-19, about 04:00 CST; PROJECT.md D59; in full
in docs/agents/agent-a.md A-0075; ``closed_loop.placement_candidates``,
round 13). "Keep the planner unchanged where its interfaces suffice. If
candidate-dependent information requires an interface extension, document
and version the smallest necessary change separately from the actor's
learned revision." Everything here is the framework's and nothing of it is
learned by an actor. A bundle frozen under 0.17.0 runs under 0.18.0 as it
did, row for row: every addition is taken only by a skill whose declaration
asks for it.

- **A pool of candidates** (:mod:`friday_agent.isolation.planner`). Until
  now a generator was asked for the candidates of a pass and restricted
  itself, so its order decided which candidates a restricted pass saw under
  both orderings; and a skill had one cost whatever it was bound to. A
  skill that declares ``pool`` hands the planner its whole bounded pool,
  in the order the model prefers, and the planner makes the restriction of
  a pass: in the model's order under ``guided``, in the order of the keys
  under ``neutral``. The two orderings then have the same pool, and what a
  model prefers decides nothing under ``neutral``. A candidate of a pool
  may carry a cost of its own; an entry marked ``rejected`` is recorded with
  its reason and never considered; and every call of the generator is
  recorded with what it was asked, what it returned and how many solver
  and perception calls it made.
- **A thirteenth development round** of six hours and twelve episodes, and
  the terms of the round, registered before collection.
- **What a session can be handed**
  (:func:`friday_agent.shared_round.prepare_shared_workspace`): material
  from outside the project that the user allows as a reference, named with
  its source and recorded as given by the operator; the section of the
  guide on a pool; and, in the compact evidence, a table of every execution
  of a named skill with the binding that was executed beside its outcome
  (:func:`friday_agent.evidence.executed_rows`).
- **A margin below the allowance** (:mod:`friday_agent.roles`): a session
  can be stopped as soon as less than a margin is left, so that the
  cumulative allowance is not crossed by the message that reaches it.

Version 0.19.0 (2026-11-20) is for the round that connects the candidates of
a model, the search and the monitored execution to a validation of motions
(the user's instruction of 2026-11-19, about 23:50 CST; PROJECT.md D60; in
full in docs/agents/agent-a.md A-0079; round 14). Everything here is the
framework's: engineering, and nothing of it is learned by an actor.

- **The allowance** (configuration and ledger): the cumulative limit of the
  cycle is raised from 10,000,000 to 15,000,000 by one more amendment, an
  entry appended to the ledger. Every earlier charge stays; the subscription
  route, the model and effort of the roles and the counting are what they
  were.
- **A planner of motions that checks collisions**
  (:mod:`friday_agent.motion`, :mod:`friday_agent.motion_service`,
  :mod:`friday_agent.api`). "Use the existing ASPIRE interfaces and cuRobo
  where suitable": the client, the service, the scene made of the public
  depth points, the planning context and the tool ``plan_motion`` are
  upstream's. Friday adds what upstream's service has no way to say: what the
  hand carries (attached to the robot model for one request, so that it is
  checked along the whole path), what the frame shows that will not be there,
  an orientation of the hand that is held, where the arm was when the scene
  was seen for a plan that starts elsewhere, and a verdict in three words --
  ``validated``, ``refused``, ``unknown``. A timeout and a missing answer are
  ``unknown``, never a refusal. A trajectory that planner issued is sent by
  ``execute_trajectory`` through the same gate as every motion and at most
  once: after a cancellation what was left of it is discarded. Every request
  and every trajectory that is sent is a public row (``motion_plan``,
  ``motion_execution``). An episode whose plan names no such planner is built
  and runs as before.
- **Search policy 2** (:mod:`friday_agent.isolation.planner`), versioned by
  itself: an entry ``policy`` of the planner's options, apart from the bounds
  and from anything a model learned. "The selector does not certify
  feasibility. If a candidate produces no validated motion, search must be
  able to consider alternatives within a bound." A skill may declare
  ``validate``; the planner calls it for the first step of the sequence it
  chose, before anything is executed. A refused step is set aside and the
  next complete sequence is taken; when none is left the candidate lists are
  widened once, whatever the estimates say. An unknown validation is set
  aside for that search only. A program composed without a policy is, to the
  byte, what it was.
- **A fourteenth development round** of twelve hours and thirty-six episodes
  with its terms (``closed_loop.motion_validation``), the planner and the
  policy as entries of every plan from that round on
  (:func:`friday_agent.development.execution_fields`), the section of the
  guide on validated motion (:func:`friday_agent.skill_round.motion_guide`)
  and the part ``motion`` of a compact digest
  (:mod:`friday_agent.evidence`).

What this version does not do. A validation is a check against what the
cameras show: unseen space is not in the scene. The carried thing is covered
by at most four spheres, a little larger than the thing. The descent to a
thing that is grasped, the lift after the close, the last centimetres of a
set-down and the return to the start pose are not planned by the checking
planner. Nothing here says how firmly a thing is held.

Version 0.19.1 (2026-11-20) corrects how a checked path is sent. It is
engineering, found by the operator on the first simulator run of round 14
(a reading of that run's public record) before any readiness result was
read.

- **The pace of a checked path** (:func:`friday_agent.api.paced`,
  ``CHECKED_STEP_RAD``). Upstream sends one waypoint of a planner's path per
  control step and waits at the last one. The arm of this benchmark turns a
  joint by about 0.008 rad in a control step, and the planner's waypoints
  were up to 0.03 rad apart: under 0.19.0 the arm reached the end of every
  validated path, and on the way it was up to 0.15 rad away from it (the
  carry with a bottle in the hand) and the longest path ended in a timeout
  with its last joint 0.26 rad short. A validation of a path the arm does
  not follow validates little. A path the checking planner issued is now cut
  into steps of at most 0.005 rad on the straight pieces between the
  planner's own waypoints: every waypoint stays, no point is added off the
  path, and the trajectory that is issued, digested, sent once and told in
  the public rows is the paced one (``waypoints`` the control steps it is
  sent in, ``planned_waypoints`` what the planner returned,
  ``step_limit_rad``). Nothing else changes: the planner, its scene, the
  verdicts, the gate and the rule of sending once are those of 0.19.0. A
  plan that was not checked is upstream's, as before.

Version 0.20.0 (2026-11-20) is what the fifteenth round needs (the user's
instruction of 2026-11-20, about 15:40 CST, PROJECT.md D61: "Prioritize the
remaining execution-state-planning loop", "Give it the task requirements and
accurate interface documentation", "Keep the current collision model fixed
for this learning comparison"). All of it is engineering and none of it is
something an actor learned. **The collision model is not touched**: the cover
of a carried thing (:func:`friday_agent.motion.cover`), what is left out of a
scene, the verdicts and the service are those of 0.19.1, byte for byte.

- **A registered fault of an interface**
  (:mod:`friday_agent.interface_fault`, host-only). One kind:
  ``checking_planner_silent_while_carrying``. From the first request that
  names a carried thing while a skill is being executed, a request that
  names a carried thing is not sent: the host lets the registered time pass
  and the client returns what a request returns that got no answer in time
  (``unknown``, kind ``timeout``), until the end of that skill or of the
  episode. A request that carries nothing, and every request of an episode
  without a fault, is the request the client sent before. A skill then ends
  with the thing still in the hand on any start, without a change of the
  scene and without relying on where the planner happens to refuse. Like a
  perturbation of the scene it is configuration of a run (a plan names it by
  file, digest and label; a registered situation may carry it), it is in no
  bundle and in no public row, and the host's summary says at which request
  and in which skill it started, how many requests it silenced and when it
  ended.
- **The host can listen to the planner's notes**
  (:func:`friday_agent.run.run_episode`, ``on_planner_note``): the rows the
  public record keeps as ``skill_search`` are told to a listener of the
  host after they are written. The record is the same with and without one.
- **Two interfaces documented exactly.** ``get_robot_state`` had no text:
  it now says what each field is, and that the opening of the gripper is a
  measurement and not the last command. The guide of a skill model names
  the keys of an entry of ``history`` as the planner writes them and says
  that the text an ``execute`` returned is not among them. Both interfaces
  are what they were.
- **The terms of round 15** (``closed_loop.execution_state``, and the
  fifteenth round of the development clock: eight hours, twenty-four
  episodes).

A bundle frozen under 0.19.1 is, under 0.20.0, the bundle it was: the tools
and their registered texts, the planner of a search and the policy are
unchanged, and a run without a fault asks the checking planner what it asked
before.

Version 0.20.1 (2026-11-21) is one generic fix of the harness, versioned on
its own (the user's instruction of 2026-11-21, 20:23 CST, PROJECT.md D62,
item 2: "If the host listener that stages a test fails, make that failure
visible to the evaluator. Version any necessary generic harness fixes
separately and leave task-specific repairs to the actor."):

- **A listener of the host that fails is seen.** Under 0.20.0 what the
  host's listener to the planner's notes raised was dropped, so that a fault
  of an interface whose listener failed could start or end at other points
  than registered without anything saying so. Now each note the listener
  raised on is kept with the type and text of what was raised
  (``EpisodeReport.listener_failures``) and told to the host's record as a
  fault ``listener_failed``; the summary of a run with a listener counts them
  (``host_listener``: how many, and the first) and the entry of its fault
  says how many (``listener_failures``); the row of the outcome table tells
  the count (``host_listener_failures``) and reads such a fault as
  ``listener_failed``, not as one that ran. As before, a listener never ends
  or voids the episode, and nothing of it reaches a public row.

A bundle frozen under 0.20.0 is, under 0.20.1, the bundle it was: no tool,
text, planner, policy or collision model changed.

Version 0.21.0 (2026-11-21) is what the sixteenth round needs (the user's
instruction of 2026-11-21, 20:23 CST, PROJECT.md D62; in full in
docs/agents/agent-a.md A-0093), apart from the fix of 0.20.1:

- **A standing thing moved after another was taken up**
  (:mod:`friday_agent.perturbation`, the fifth kind
  ``standing_object_shifted_after_lift``): at the first native step at which
  a named thing has risen a registered height above where it started, a
  standing thing at rest is moved by a registered offset on its surface, and
  up to three more standing things with offsets of their own (``also``), all
  at that same step, so that a region can be made occupied. It
  is how the host makes "the chosen destination becomes occupied after
  pickup" happen at the same point of any bundle's own work. Like every
  perturbation it is the host's: configuration of a run, in no bundle and in
  no public row. When the host's own changes are taken apart from what the
  robot did (``disturbance.host_changes_of``), each thing such a change moved
  is a change of its own.
- **The terms of round 16** (``closed_loop.reached_state_continuation``, and
  the sixteenth round of the development clock: eight hours, twenty-four
  episodes).

A bundle frozen under 0.20.1 is, under 0.21.0, the bundle it was: no tool,
text, planner, policy or collision model changed, and a run without a
perturbation of the fifth kind is the run it was.

Version 0.21.1 (2026-11-21) is a second generic fix of the harness, versioned
on its own (the user's instruction of 2026-11-21, PROJECT.md D62, item 2):

- **A hand-over is taken whole, up to the size a package source may have.**
  The copy of what a session wrote left out every file over 200,000 bytes
  without a word, although a source of a skill package may have up to
  1 MiB (``skill_package.MAX_SOURCE_BYTES``): session 0020 handed over a
  package source of 201,083 bytes, the copy dropped it, and the package was
  refused for a file it had. The limit of a handed-over file is now that of
  a package source (``rehearsal.MAX_FILE_BYTES``), and the record of a
  session names every file it left out for its size
  (``development.left_out_for_size``).

A bundle frozen under 0.21.0 is, under 0.21.1, the bundle it was: nothing a
program or an episode uses changed.

Version 0.21.2 (2026-11-22) is a generic correction of the public record,
versioned on its own (the user's instruction of 2026-11-22 to Agent B:
"If a generic interface or recording defect prevents the handoff from being
tested, fix and version it separately"; what is to be recorded of a
hand-over includes "what it executed"):

- **Every action is a row** (:mod:`friday_agent.api`). A trajectory that was
  sent had a row (``motion_execution``); a servo of the joints
  (``move_to_joints``), the gripper, ``go_home`` and a single ``step`` had
  none, so that control steps were sent which no row named as a motion --
  the gap named in the report of round 16, section 14, item 2 -- and a
  trajectory sent inside another tool was told ``completed`` when the action
  around it had been cancelled on its last step. Each call of one of the ten
  tools that send control steps now ends with one row ``action_execution``:
  the tool, the call it belongs to, the control steps it sent with whatever
  it called underneath, how the action ended (``completed``, ``cancelled``,
  ``episode_ended``, ``failed`` with the code of its error, ``raised`` with
  the type of the exception), for a cancelled or ended action whether the
  tool had reached its own end, and ``checked_path``: true only for a path
  the checking planner issued that is sent as an action of its own. Nothing
  is decided by the row: no result of a tool, no row that was written before
  and nothing a program is given changes. The export of a record, the compact
  evidence (:mod:`friday_agent.evidence`, ``motion.actions``) and the guide of
  a skill model say what the row holds.

A bundle frozen under 0.21.1 has, under 0.21.2, the program, the declaration,
the monitor and the package it had; its bundle hash names the framework and is
another. A run under 0.21.2 sends the control steps it sent under 0.21.1 and
writes the same rows, with the row of each action added: checked by running
recorded episodes of round 16 again on the CPU, row by row.

Version 0.22.0 (2026-11-22) is what round 16B needs on the host side (the
user's instruction of 2026-11-22 to Agent B, PROJECT.md D63: "trace what
happens when a skill ends with the bottle still in the gripper", "If the
handoff never occurs, mark that capability as untested"). Engineering, and
nothing a program meets:

- **A second registered fault of an interface**
  (:mod:`friday_agent.interface_fault`),
  ``checking_planner_silent_once_carried_away``. Round 15's fault is silent
  from the first carried request of a skill, while the hand is still over the
  place the thing was taken from; a bundle that can put the thing back there
  never ends a skill holding it, and in round 16A none did. The second kind
  leaves the first carried path of a skill alone: the first request that names
  a carried thing while a skill executes fixes where the hand was, and from
  the first such request made with the hand a registered horizontal distance
  away from there every request that names a carried thing gets no answer,
  until that skill has ended and been judged, or to the end of the episode.
  The client tells the fault where the hand is for a plan that starts where
  the arm is (:mod:`friday_agent.motion`) and tells it to nothing else. Like
  the first kind it is the host's: configuration of a run, in no bundle, no
  public row and no workspace, and it changes nothing of the planner or of a
  request that is answered.
- **The terms of round 16B** (``closed_loop.held_state_handoff``, and the
  seventeenth round of the development clock: eight hours, twenty-six
  episodes). Round 16 as it stands is 16A; its terms and its window are what
  they were.

A bundle frozen under 0.21.2 is, under 0.22.0, the bundle it was: no tool,
text, planner, policy or collision model changed, and a run without a fault of
the second kind is the run it was.

Version 0.23.0 (2026-11-22) is one generic interface, versioned and tested on
its own (the user's instruction of 2026-11-22 to Agent B after the review of
round 16, PROJECT.md D64: "I approve adding the generic check-only interface
the actor requested if the existing API cannot validate a proposed short
segment. It should let a skill submit a path from the measured arm pose, with
the carried object attached, and receive a result without executing the
motion. Distinguish a validated path, a rejected path, and an unanswered
request. Version and test the interface separately, document it for the
actor, and expose it equally to both bundles. Continue using cuRobo and keep
collision-model calibration separate."). The actor of round 16B had named it
as a missing interface. Engineering, not something an agent learned.

- **What was there cannot do it.** ``plan_motion`` asks the planner for a
  path of its own to a goal: it searches, and it cannot be told to look at a
  path the caller proposes. ``solve_ik`` answers for one configuration,
  without a scene and without a carried thing.
- **``check_motion``** (:mod:`friday_agent.api`). A program proposes a path
  from where the arm is: one target or up to eight, each a pose or joint
  positions, joined by straight pieces in joint space. The path is cut into
  the points the arm is asked to be at when it is sent (one per control
  step, no joint more than 0.005 rad from the point before), and every point
  is checked by the planner that checks collisions, with what the hand
  carries attached: against the scene the cameras show, against the arm
  itself and against its joint limits. Nothing is searched and nothing
  moves. The verdict has the three words of a plan: ``validated`` (the path
  comes back as a trajectory, which ``execute_trajectory`` sends at most
  once, behind the gate), ``refused`` (a point is not free: the kind, and
  where along the path the first such point is) and ``unknown`` (no answer:
  a timeout, no service, a request that could not be read). An unanswered
  request is never told as a refusal.
- **The service's side** (:mod:`friday_agent.motion_check`, registered by
  :mod:`friday_agent.motion_service` as ``/friday/check``). It applies the
  check upstream's service makes of a start and a goal before it plans
  (cuRobo's ``check_samples_feasibility``) to every point, in the world of
  that one request: its scene with the arm's own points left out, and its
  carried thing attached as ``/plan`` attaches it. The collision model, the
  robot model, the scene and the spheres of a carried thing are those of a
  plan: ``plan`` and everything it calls are unchanged, and no value of the
  collision model is set anywhere.
- **The record.** Every call is a row ``motion_check``. A path it validated
  is sent like one the planner issued; the rows of its execution and of its
  action say ``checked_by`` ``check_motion``, so that a path the planner chose
  and a path a program proposed are told apart. The export, the compact
  evidence and the guide of a skill model say what the rows hold.
- **The count.** A call is a solver call, counted with ``plan_motion``.
- **A registered fault of an interface** is told what a request asks for.
  The two kinds registered so far are faults of the planner's search: a check
  is counted apart and is answered.
- **The documentation says what ``duration_s`` is**: how long a path lasts
  when it is sent, not the time the planner took. The field was named without
  that and was read as the planner's time (round 16A's report, corrected).

The tool is the one public tool that is not upstream's. The list of public
tools is part of a bundle, so a bundle frozen under 0.22.0 does not run under
0.23.0 as it is: it is frozen again under it, not a character of its program,
declaration, monitor or package changed, and both bundles of a comparison are
given the same tools. A run that calls no check sends the control steps it
sent and writes the rows it wrote.

Version 0.24.0 (2026-11-22) is what the round after 16B needs on the host
side (the user's instruction of 2026-11-22 to Agent B, PROJECT.md D64:
"register a case that genuinely exercises the planner after a skill returns
with the object still held", "Please keep bottle-specific recovery policy out
of the harness"). Engineering, and nothing a program meets:

- **A registered fault of an interface says what it silences**
  (:mod:`friday_agent.interface_fault`, ``silences``). The two kinds were
  registered when the planner had one request. With 0.23.0 it has a second,
  the check of a proposed path, which the faults registered so far leave
  alone. A fault can now be registered with ``silences`` ``plans_and_checks``:
  the service then gives no answer to either request for a carried thing, so
  that a skill cannot check its way out of the situation and has to decide
  what to do without an answer. A file without the entry is the fault it was.
- **The terms of the round** (``closed_loop.planning_after_handoff``; the
  user's count calls it round 17 and the development clock counts it as its
  eighteenth round: eight hours, twenty-six episodes). Rounds 16A and 16B and
  their windows are what they were.

A bundle frozen under 0.23.0 is, under 0.24.0, the bundle it was, and a run
without a fault that silences checks is the run it was.

Version 0.25.0 (2026-11-23) is one correction of the host's own evaluation,
in a version of its own (the user's instruction of 2026-11-23 to Agent B,
PROJECT.md D65: "Fix the host evaluator in a separate version. Test that it
distinguishes a bottle held motionless in the gripper from one released and
standing stably on a surface. Preserve the historical scores and Round 17's
documented interpretation."). Host-only, and nothing a program meets:

- **Evaluation version 3 of the effects on objects**
  (:mod:`friday_agent.disturbance`). Version 2 took a thing that had been
  lifted in the hand and was at rest at the end for placed stably. Rest is
  not support: in round 17 a bottle held motionless in the gripper at the end
  of an episode was scored as placed. Version 3 keeps every measurement and
  every reference value of version 2 and adds whether the hand has let go,
  from the record alone: since the last step the thing moved with the hand,
  the hand left it (its position in the frame of the hand changed by the
  reference) or the fingers opened (the public record's measured opening
  rose by the reference). Placed stably needs the release; a thing that was
  lifted and is in the hand at the end is carried and not placed stably,
  whatever its speed, and is listed in ``in_the_hand_at_the_end``.
- **No score on record changes.** A version 3 result is written to files of
  its own (``disturbance.v3.json``, ``disturbance.v3.attributed.json``); a
  version 2 reference is evaluated by the code it was evaluated by and writes
  the files it wrote. Round 17's registered reading of object protection (a
  clean evaluation and no bottle in the gripper at the end) stays the reading
  of that round. The table of outcomes reads version 3 where a run was
  scored under it and version 2 otherwise, and names the version.

Programs, bundles, the planner, the motion service and every row of a run
are what they were under 0.24.0.

Version 0.26.0 (2026-11-23) is what the round after 17 needs on the host side
(the user's instruction of 2026-11-23 to Agent B, PROJECT.md D65: "Before
development, register two genuine handoff conditions in which a skill ends
with the object still held"; in the second, "None of the earlier placement
alternatives for that object remains feasible"). Engineering, and nothing a
program meets:

- **A registered change can move several standing things at one step while
  the hand is under way** (:mod:`friday_agent.perturbation`, a sixth kind,
  ``standing_objects_shifted_in_motion``). The third kind moves one thing
  when the hand has travelled a registered distance; the fifth moves up to
  four after a lift. Making every earlier placement of a carried thing
  occupied while it is carried needs both: the travel of the hand of the
  third with the ``also`` of the fifth. A file of an earlier kind is the
  change it was. The evaluation of objects takes each thing the host moved
  apart, as for the fifth kind.
- **The terms of the round** (``closed_loop.planner_continuation``; the
  user's count calls it round 18 and the development clock counts it as its
  nineteenth round: eight hours, twenty-six episodes), with the one
  capability requirement an actor is given in the user's words. Round 17 and
  its windows are what they were.

A bundle frozen under 0.24.0 is, under 0.26.0, the bundle it was, and a run
without a change of the sixth kind is the run it was.

Version 0.27.0 (2026-11-24) is what a comparison before round 19 needs on the
host side (the user's instruction of 2026-11-24 to Agent B, PROJECT.md D66:
"Record two cumulative wall-clock times from handoff: time to select the next
task action, and time until cuRobo validates both the carried approach and
the descent to the selected placement"). Engineering, and nothing a program
meets:

- **The host's clock of every public row**
  (:class:`friday_agent.recording.TimedPublicRecorder`). A run of the real
  simulator writes, beside the host's record, one line for each row of the
  public record: when the row arrived (the wall clock and a monotonic clock)
  and when it had been written. Rows of the public record carried the
  simulated time and the duration of a provider's call, and nothing that says
  how long the program and the planner took between two rows. The public
  record is written by the same recorder as before and is byte for byte what
  it is without the clock; no program, monitor or offline role is handed a
  time of it.
- **The terms of the comparison** (``closed_loop.earlier_placements_first``;
  not a round of the user's count; the development clock counts it as its
  twentieth round, eight hours and twenty-six episodes, with no actor
  session): two frozen policies from the same held-state snapshot, the
  eligible earlier placements checked first against round 18's direct
  regeneration. Round 18 and its windows are what they were.

A bundle frozen under 0.26.0 is, under 0.27.0, the bundle it was, and every
row of a run is the row it was.

Version 0.28.0 (2026-11-25) is what a frozen-transfer pilot needs on the host
side (the user's instructions of 2026-11-24 and 2026-11-25 to Agent B,
PROJECT.md D67 and D68: the frozen system of round 18 could not be given a
new goal through an interface it has, "the existing interfaces could not
express the new goal; no episodes were run"; then "one offline preparation
session per method, followed by frozen execution"). Nothing a program meets
is changed: the tools, the planner, the policy of a search, the monitors'
interface and the shared package of round 18 are what they were.

- **The two preparation workspaces** (:mod:`friday_agent.transfer_round`).
  One text is told to both sessions alike (the task, the user's requirements,
  the one look at the scene, how the hand-over is used, the limits and the
  allowance); what differs is what each method has of its own (the frozen
  hand-over of round 18 with its registered package for Friday, the tracked
  files of the pinned release for ASPIRE) and what each hands over. The one
  look is the reset of a public record written out for a reader without array
  tools: the colour frames, the robot's state, and the depth frame as a grid
  of heights. A session whose hand-over record names its own prompts is
  started with those (:func:`friday_agent.development.run_actor`).
- **Frozen before the first run**
  (:func:`friday_agent.development.freeze_bundle` without an episode;
  ``freeze --before-any-run``): "freeze each submission before its first
  target-task rollout". The bundle hash is the one the plan of the hand-over
  would run under, told without building or resetting anything; the static
  checks have to pass first; the record says that nothing had run. A check of
  such a bundle is the check it is for every other.
- **The task of the pilot as a plan** (``bowl-on-plate-collection``:
  ``libero_goal_swap`` task 8 from the benchmark's own saved starts).
- **The host's evaluation of object effects is unchanged** (version 3); tests
  state what it tells of a task that moves one thing onto another
  (``tests/unit/test_disturbance_bowl_on_plate.py``).

A bundle frozen under 0.27.0 is, under 0.28.0, the bundle it was.

Version 0.29.0 (2026-11-25) is what a comparison on three registered
conditions of one instruction needs on the host side (the user's instruction
of 2026-11-25 to Agent B after the review of round 19, PROJECT.md D69).
Nothing a program meets is changed.

- **Evaluation version 4 of object effects** (:mod:`friday_agent.handling`):
  "Determine handling phases from the observed trajectory." A grasp is read
  from the gripper's own opening in the public record; the thing it held is
  the thing that moved with the hand and rose between the closing and the
  opening. While a thing is handled its tilt is measured and reported and is
  not an effect by itself; a standing thing keeps the tilt reference, and a
  push counts also when the thing moved as the hand moved, so "a later grasp
  cannot erase a knock that occurred before the grasp". A handled thing has
  to be released, at rest and upright at the end. Versions 1 to 3 are
  untouched, no recorded evaluation is rewritten, and version 4 tells
  version 3's reading beside its own.
- **Saved starts as a registered variation of a scene**
  (:class:`friday_agent.libero_episode.SavedStartsRegistry`): a variation may
  be a file of simulator states of the suite's own definition of the task,
  one row a start, so that a condition can be made from a benchmark's own
  start by moving one thing. Read without unpickling; a plan restores them
  only in the mode that restores saved states.
- **A second preparation** (:func:`friday_agent.transfer_round.prepare` with
  ``second``): both sessions are told the same task, the same requirements
  and the same unlabelled looks; each has its own earlier hand-over, the
  digests of the public records of its own runs, and what an actor is told
  of an episode besides its record.
- **The terms of the comparison** (``closed_loop.bowl_on_plate_conditions``;
  the development clock's twenty-second round) and the amendment of the
  cumulative allowance from 15,000,000 to 17,000,000 on the same ledger.

A bundle frozen under 0.28.0 is, under 0.29.0, the bundle it was.

Version 0.30.0 (2026-11-25) is the harness of one learning cycle of three
offline roles, on the host side only (the user's instruction of 2026-11-25
about 18:40 CST, PROJECT.md D70; the architecture reference is
docs/research/2026-11-25-friday-proposer-actor-curator-design.md). An episode
runs a frozen snapshot and calls no model, as before; nothing of the executor,
the planner, the public tools or an evaluation changes.

- **The released skill library** (:mod:`friday_agent.library`): the versions
  of the shared package, each written once with its parent, the proposal it
  came from, what the host checked and what it decided. The host computes the
  identity of the implementation of each shared skill, the evidence level of
  each (``candidate``, or ``validated_across_two_goals`` once the same frozen
  implementation was executed with its predicted effects confirmed in runs of
  two goals that each met their quality requirements), the decision on a
  candidate from its static checks, acceptance runs and regression runs, and
  the trace of each skill in a record (available, registered, selected,
  executed, verified).
- **The Proposer and the Curator** (:mod:`friday_agent.learning_cycle`; the
  roles ``proposer`` and ``curator`` of the campaign): their texts, their
  workspaces, the checks of what each hands over (a proposal of development
  trials from registered scene operations; a candidate package with its
  supporting records, expected effect and tested limits), the fixed rule of
  which role runs next on which trigger and when a cycle stops, the host's
  record of the cycle (who chose each trial, on which evidence each change
  rests, every researcher input with its minutes), and the scan that keeps
  the Proposer's question, explanations and expectations out of the Actor's
  hand-off and what is sealed out of every workspace.
- **The Actor's harness, versioned** (:data:`friday_agent.transfer_round.ACTOR_HARNESS_VERSIONS`):
  version 2 adds the user's one sentence to the preparation of a new task,
  "When preparing a new task, first consult the released skill library and
  decide which skills, if any, to register for the task.", and lets the
  second preparation's text serve a revision between development runs.
  Version 1 is every text as it was, to the byte.

No terms of a round are registered by this version: the learning cycle's
task pair, budgets and criteria are registered apart, before collection.

Version 0.31.0 (2026-11-26) repairs that harness after its first cycle and
brings the host's side of it under version control (the user's decision of
2026-11-26 about 15:48 CST, PROJECT.md D72). An episode still runs a frozen
snapshot and calls no model; nothing of the executor, the planner or the
public tools changes, and evaluation versions 1 to 4 read as they did.

- **The host's driver** (:mod:`friday_agent.cycle_core`,
  :mod:`friday_agent.cycle_curation`, :mod:`friday_agent.cycle_host`): the
  steps between sessions, until now an operator's script for one task and one
  round. A hand-over that keeps the library can ask the evaluator or the
  Proposer about it and is returned the result; a run that is not valid is
  made once more, as registered; an adapted candidate goes on to the
  publication rule; every arm (a part with one version of the library) is
  frozen and checked before its runs, and a run of another bundle counts for
  nothing; a workspace that holds what it may not is removed and no session
  starts. The digests of this logic and of the operator's launchers are part
  of the frozen harness.
- **The publication rule** (:func:`friday_agent.library.decide`) no longer
  decides on nothing: a changed package without its registered comparisons,
  or with a side that has no valid run, stays a candidate. A package that
  changes no code and no entry is published on its claims of scope alone,
  each checked against the records it cites.
- **The roles' rules** (:mod:`friday_agent.learning_cycle`): a neutral trigger
  gives the Curator every skill of a task's own that has run and has not been
  decided about, or has new evidence since (it may share a skill, a
  condition, a check or a claim of scope, or keep it local); the Proposer and
  the Curator are given one catalog of the development cases the host can
  run again; a proposal says what each explanation predicts for each trial; a
  check on existing evidence says what its records show, and a record that
  shows otherwise comes back to the Curator; names may have forty characters,
  and the texts say so.
- **Matched runs side by side** (``pairs.md``) go to the Actor and the
  Curator: the planner's counters and the control steps of the code before a
  change and after it. **The Actor's harness, version 3**, asks a revision
  what it expects of its changes (``expectations.json``); the host compares
  that with the matched runs by a fixed rule, and a second pass opens on an
  expectation they contradict or on a condition no run met, not on less
  search at equal execution, which the pairs already answer.
- **Evaluation version 5** (:mod:`friday_agent.handling`) is version 4 with
  the host's registered mid-episode changes as an input: a thing the host
  moved is read before the change and after it, and what the robot did to it
  later still counts. Without a host change it reads as version 4.

No terms of a round are registered by this version either.

Version 0.32.0 (2026-11-27, in work) prepares the expanded study the user
decided on 2026-11-26 at 23:39 CST (PROJECT.md D73). An episode still runs a
frozen snapshot and calls no model, and evaluation versions 1 to 5 read as
they did.

- **The working plan and the diagnostic reserve**
  (:mod:`friday_agent.ledger`, :mod:`friday_agent.roles`): the cumulative
  authorization is 32,000,000 tokens (28,000,000 by the decision of
  2026-11-26, then 32,000,000 by the answer of 2026-11-27, PROJECT.md D74),
  two more amendments on the same ledger with every earlier charge retained;
  formal work, which includes the Curator's returns, the Proposer's trials
  for the Curator and second passes under the registered rules, is planned
  against 30,000,000, and the 2,000,000 between them are only for
  preregistered conditional diagnostics. A diagnostic is registered on the ledger with its
  trigger, its question and its allowance, and the trigger that fired is
  recorded before the first draw. A session names the diagnostic it belongs
  to, or none: a formal session is refused when it is estimated beyond the
  plan and is stopped at what the plan still holds, a diagnostic session at
  its allowance within the reserve. A formal repeat cannot be charged to
  the reserve.
- **Evaluation version 6** (:mod:`friday_agent.handling`) is version 5 with
  one thing measured in the frame of the part that carries it, for a task
  that puts a bowl into a drawer which may be left open or pushed shut. A
  registered carrier names the thing, the joint the part slides on, where
  the part goes in the world for one unit of the joint, and how the record
  says the thing is inside it (the benchmark's own goal holds at the step).
  A thing that rides with the part has not moved; one that slides in it, or
  stays behind while the part moves under it, has. With no movement of the
  part while the thing is inside it reads as version 5.
- **The driver's guards** (:mod:`friday_agent.cycle_host`), three points of
  the review of 0.31.0: the digest of the sources in the host's record is
  taken by the rule of every run's ``code_hash``
  (:func:`friday_agent.versions.tree_hash`), so the two can be compared; a
  registration that names no digest of the host's logic is refused unless
  it says ``rehearsal: true``; and a retention run or a run of the
  downstream test that ran another bundle than the frozen one of its arm
  has no outcome where outcomes are read, with a check of the downstream
  runs beside the one of the retention runs.
- **A constructed task** (:mod:`friday_agent.libero_episode`): a plan may
  name a task built on the scene and the saved starts of one of the suite's
  own, with a definition file, a name and an instruction of its own
  (``constructed_from``, ``instruction``). The record says that the task is
  constructed, and what it is built from stays with the host.
- **The common package beside the library**
  (:mod:`friday_agent.common_package`; the user's decision of 2026-11-27,
  PROJECT.md D75): a registered list of helper functions is cut out of the
  one source of a released library as it stands, every comment is removed
  and a comment that states the contract of each is written above it, and
  the library is laid out as that common file and its own source without
  what moved. The layout is refused unless every function is the function
  it was and every shared skill keeps the identity it has in the release
  (:func:`friday_agent.library.implementation_sha256`). A preparation
  without a library is given the same common file, an empty catalog, and
  the two tables the helpers write to with the keys they read. A comparison
  of libraries then covers the named skills and the learned execution
  helpers, which stay in the library's own source.
- **Neutral materials** (:mod:`friday_agent.neutral_materials`): one
  example for each family of public tools and a skeleton of the four files
  of a hand-over, written by the operator, the same in every preparation,
  with nothing of a task in them; one digest names the set.
- **The Actor's harness, version 4**
  (:data:`friday_agent.transfer_round.ACTOR_HARNESS_VERSIONS`): the user's
  sentence on the skill catalog, the package told as the common file beside
  the library released for the task, the neutral materials in the place of
  the two earlier tasks and their session notes, and each task's own
  requirement in the user's words. Versions 1 to 3 are what they were, to
  the byte.
- **The Proposer's comparison of scope**
  (:data:`friday_agent.learning_cycle.SCOPE_WORDS`): given a table of what
  became of each skill in the runs on record (``use.md``), the Proposer is
  told in the user's words that it may compare the library's documented
  scope with what the task registered and what the planner selected, and
  that a skill not used is by itself no reason for a trial.

The user's revisions of 2026-11-27 13:28 (PROJECT.md D76), before any
session, registration or run of the study:

- **The Actor's text, version 4, as revised**
  (:mod:`friday_agent.transfer_round`): an independent preparation is told
  the guarantee that is kept (``GUARANTEE``) in the place of "this task has
  not been run by anyone"; the guidance on quality by phase
  (``QUALITY_BY_PHASE``) follows each task's own requirement, the same in a
  preparation and in a revision and in every arm; a revision of the first
  learning task is given the neutral examples and keeps that task's own
  sentences; ``api.md`` says which public tools the host cannot answer
  (``with_availability``).
- **Evaluation version 7** (:func:`friday_agent.handling.score_handling_v7`):
  version 5's reading with one registered thing read flat against gravity
  once it has been handled, on either of its broad faces; how far it turned
  after the fingers opened is measured, and whether such a turn is an effect
  is the registration's. Versions 4 to 6 and every recorded evaluation are
  untouched.
- **The rules of the study** (:mod:`friday_agent.study`): the comparison of
  two versions of the library reads every file the Actor is given and what
  the executor loads (the manifest's guidance and the order of the sources
  among them) and says when a difference is formatting alone; the lock of
  the branch is a file written once; the one change of a conditional
  ablation is chosen by a registered ranking.
- **The driver's steps of a study** (:mod:`friday_agent.cycle_host`,
  :mod:`friday_agent.cycle_core`): the boundary after a task with its
  snapshots, the lock of the branch, the sealed preparations by arm and
  preparation, and the tokens kept for the sealed comparison (no conditional
  session opens that would cut into them, and a running one is stopped
  before it does). **A correction:** whether a task was completed is read
  from ``task_success`` of the host's evaluation; 0.31.0 read ``complete``,
  which says only that the record has its last rows. No run it had read
  until then had failed its task.
- **A constructed task in a learning cycle**
  (:mod:`friday_agent.libero_episode`): its definition file is named by the
  plan in fields of its own, so that its scene can be varied by saved starts
  the host set up for a trial; and the host registers constructed tasks in a
  file of its own (``FRIDAY_HOST_PLANS``), which every command that takes a
  plan by name then reads and whose digest is part of the host's record.

The user's decisions of 2026-11-27 16:00 (PROJECT.md D77), likewise before any
session, registration or run of the study. They replace three things of the
revisions above: the task's own requirement line with the guidance by phase
after it, the registered choice of how a turn after the release is read, and
the first learning task's own sentences in its revisions.

- **One frozen version of the public quality principles for the three
  roles** (:mod:`friday_agent.quality_principles`): the same lines in every
  text of the Proposer, the Actor (version 4) and the Curator, for every task
  and every arm, rendered by one function. A task supplies its goal and, when
  acceptance depends on something the goal and the principles leave open, one
  short preference. A cycle registers the version and its digest, and a
  preparation is refused when the code holds another.
- **Evaluation version 7, a tip after the release scored apart from the final
  placement** (:func:`friday_agent.handling.score_handling_v7`): the
  reference is the orientation at the release; a tip of the registered angle
  or more in the settling of the release is a loss of control
  (``tipped_after_release``), and whether the thing then ends released, at
  rest and flat is told by itself. The registration no longer chooses a
  reading.
- **A sealed preparation with no runnable submission**
  (:mod:`friday_agent.cycle_host`): a hand-over still refused after the
  permitted correction ends as ``no_runnable_submission``; its assigned
  starts stay in the denominator of the primary outcome with no success, no
  episode of it is executed, and the other preparations run
  (``downstream_no_submission``, ``comparison_tally``). **A correction:** a
  preparation of a study, named ``<arm>.<k>``, could not be frozen, because
  a frozen bundle is labelled by letters, digits and ``-``; found by the CPU
  acceptance before any sealed preparation existed.
- **The provenance of shared knowledge** (:mod:`friday_agent.study`,
  ``provenance_record`` of the driver): for what a learning task shared or
  considered sharing, which role first proposed it, how verification
  affected its scope, and whether a later task used it, compiled from the
  cycle's own record and the runs' records at each boundary.

The user's decision of 2026-11-27 17:44 (PROJECT.md D78), likewise before any
session, registration or run of the study: "Apply the post-release tipping
rule consistently across this study. [...] Keep final placement and handling
quality as separate outcomes. [...] Implement this in a new evaluator version
and preserve the historical evaluations as recorded."

- **Evaluation version 8, one reading for the thing a task places**
  (:func:`friday_agent.handling.score_handling_v8`): the placed thing is a
  registration of its own (the thing; whether it ends upright or flat, with
  the normal of the broad faces of a flat thing; the carrier of a thing put
  into a part that slides), and a task that places nothing is given none.
  The orientation reference of a release is the last control step before
  the fingers begin to open, read from the fingers' own opening in the
  public record; the tip is measured against gravity from that step to the
  end of the registered settling after the fingers have opened; a tip of
  the registered angle or more is a loss of control, and the final placement
  is credited by itself. ``primary_outcome`` tells ``final_placement`` and
  ``handling_quality`` apart beside ``primary``. With no such tip, version 8
  is version 5, 6 (with a carrier) or 7 (a flat thing), effect for effect.
  Versions 1 to 7 and every recorded evaluation stay as they are.
- **What each task places, in the driver** (:mod:`friday_agent.cycle_core`,
  :mod:`friday_agent.cycle_host`): a cycle registers it by task
  (``scoring.placed``) and the sealed registration for the task of the
  comparison; the driver writes it by plan for the operator's scorer
  (``placed_write``, and with every batch of runs), refuses a run that was
  scored with another placed thing than its task's or has no evaluation of
  the registered version, and counts final placement and handling quality
  apart in the tally of the comparison (over the runs that were executed;
  unmeasured for a preparation with no runnable submission, whose starts
  stay in the denominator of the primary outcome). A cycle also records
  what is on record of the preferences its roles are told
  (``learning_task.preferences_on_record``).

The user's decision of 2026-11-27 19:12 (PROJECT.md D79), likewise before any
session, registration or run of the study: "Please preregister and report
both scoring readings on the same trajectories. Keep version 8 as the primary
outcome. Add a sensitivity analysis in which release-phase tipping is
measured and reported, but crossing the angle threshold alone does not fail
handling quality. Keep every other requirement identical [...] Use the same
release reference and observation window for both readings. Report the
paired counts by task and arm, identify how many verdicts change solely
because of the tipping rule [...] This requires no additional episodes."

- **A second reading in every evaluation of version 8**
  (``sensitivity``, :data:`friday_agent.handling.SENSITIVITY_READING`): the
  same release, reference step, window and measured tip, every effect but
  the one of the tip rule, and the verdict that follows. Version 8 stays the
  primary reading and decides every count that was a count before;
  ``primary_outcome`` tells handling quality and the primary outcome by the
  second reading beside it, and an evaluation without it is not read.
- **Both readings counted as pairs** (:func:`friday_agent.study.paired_readings`;
  the driver's ``comparison_tally`` by preparation and by arm, and the
  host-only step ``paired_readings`` by task, for the retention runs and by
  arm). The runs whose verdict differs, which can only be by the tip rule,
  are named with the tip their evaluation measured; that report is written
  on the host's side beside the cycle's own record and is given to no role.
- **A round the campaign names that is not run**
  (:meth:`friday_agent.ledger.UsageLedger.record_round_not_run`, the
  operator's ``round-not-run``): an entry of its own, after which the round
  that follows is the next one. The paired test the campaign names as its
  twenty-fourth round was skipped by its own terms when the library was
  retained; nothing of it is rewritten.
- **The terms of the study in the campaign** (``closed_loop.learning_study``
  and the development clock's twenty-fifth to twenty-ninth rounds): the three
  learning tasks in turn, the materials, the one version of the public
  quality principles, the two readings, the sealed comparison with its
  branches, the one conditional ablation, and the budget. Nothing in it
  names the sealed goal, a reference value or a measurement.
- **The top-drawer task from saved starts**
  (``bowl-in-top-drawer-saved-collection``): the third learning task is run
  from the benchmark's own saved starts like the first, because a start the
  host sets up for a development trial is a file of saved states. The plan
  of framework 0.12.0 that places things procedurally for a seed is
  unchanged.
- **Regression cases of a publication named task by task**
  (``publication.regression.cases`` as a map): a later learning task checks
  a candidate against the tasks before the study on their registered
  validation starts and against the earlier learning tasks of the study on
  their development starts. One label for every task, and none, are read as
  before.

Two changes made while the study ran, each recorded in an addendum to the
registration of the cycle it was made in (the sources of the framework are
part of the host's record of a cycle):

- 2026-11-27 20:50, during the first learning task: the stop margin a cycle
  gives the launcher of a session is counted from what formal work still
  holds (:meth:`friday_agent.cycle_core.Core.stop_margin`). It was counted
  from what is left of the authorization, which lies above that by the
  diagnostic reserve, and the first session of the study was stopped at the
  first line of its stream.
- 2026-11-28, after the third learning task and before any sealed
  preparation (the user's decision of 2026-11-28, PROJECT.md D80): the
  launcher of an Actor session names the registered conditional diagnostic
  the session belongs to (:func:`friday_agent.development.run_actor`,
  ``diagnostic``; the command ``actor --diagnostic NAME``), so that the fresh
  preparations of the conditional ablation are charged to the diagnostic
  reserve as registered. The request of a role and the ledger held the field
  already; the launcher of the Actor did not pass it. A session that names
  none is formal work, as before.

Version 0.33.0 (2026-11-29, in work) is the second version of the harness of
a learning cycle, for a pilot of one question: whether the Curator can
discover a shared subskill and have the same candidate verified in two tasks
(the user's instructions of 2026-11-29, PROJECT.md D82, after a read-only
review of the harness, docs/agents/agent-b.md B-0130 and B-0131). Everything
it adds is behind one registration, ``cycle_harness: 2``, with version 5 of
the Actor's harness; a cycle that does not name it runs as 0.32.0 ran it, and
no earlier text, record or evaluation is changed. An episode still runs a
frozen snapshot and calls no model.

- **Two public principles, numbered** (:mod:`friday_agent.quality_principles`,
  version 2): the stable state the goal requires at the end, and control of
  what is handled with protection of the surroundings throughout, the second
  closing with the registered distinction between tilt in a controlled carry
  and an uncontrolled tip. Version 1 stays what the study was told.
- **Quality answers on request** (:mod:`friday_agent.quality_feedback`): a
  session of any role may leave ``quality_requests.json`` beside its
  hand-over, naming runs it was given, or the runs made next with what it
  hands over, and a principle. The host answers by a fixed rule from the
  evaluation it holds (``met``, ``violated``, ``undetermined``; a run that
  is not valid is not assessed), tells the primary reading, and keeps the
  second registered reading beside it on the host. An answer is given to
  later sessions that are handed the run (``quality.md``); why a role asked
  stays on the host. No threshold, measurement or remedy is told.
- **The Proposer chooses what to investigate after a success**
  (:mod:`friday_agent.learning_cycle`): a trigger of its own when nothing
  else holds (``review_after_success``), the latitude said whatever called
  it, the part of the table the host's check applies made visible as
  offsets from the things a place is given by, and the questions it cannot
  express kept with the limitation that stops each (``unexpressed``). The
  frozen code runs a trial first; the Actor is opened for a counterexample
  only (the task not completed, a step otherwise than predicted, a principle
  answered ``violated``), with the look at the start of the trial; when the
  frozen code handles the trial, what that establishes is put on record.
  A revision says which runs motivated each change and what it predicts,
  recorded before any run of it.
- **The development history** (:mod:`friday_agent.history`): at each of its
  decisions the Curator is given one index, rebuilt from the host's records,
  of every authorized development run of every registered task, every
  question with what became of it (run, refused, not valid, not run), every
  revision, and every candidate with the host's decision as one word.
  Publication runs and sealed tests are no part of it. What a hand-over
  cites of what it was given is recorded on the host.
- **The same frozen candidate on two task copies**
  (:mod:`friday_agent.cycle_core`, :mod:`friday_agent.cycle_curation`,
  :mod:`friday_agent.adapter_record`): an entry no record ran is named
  ``untested`` and says what would change the Curator's mind; an adaptation
  is of the part of any registered task, one Actor session for one task, on
  a copy, the part that runs now kept; the host records what each copy
  changed and what the part supplies to the candidate; and a run of a check
  returns the program's own check of the effect apart from the independent
  evaluator's observations (completion and each principle), with every
  skill the run executed.
- **The allowance** (:mod:`friday_agent.campaign`): the cumulative ceiling
  is 33,000,000 tokens, 31,000,000 for formal work and 2,000,000 for
  registered diagnostics, one more amendment on the same ledger with every
  earlier charge retained.
- **A response-limit observer** (:mod:`friday_agent.roles`): what the
  launcher can see of a session that reaches the client's limit of one
  response is logged and warned of at each retry boundary; no session is
  stopped by it.

Version 0.33.1 (2026-11-29) is what the user's instruction that started the
pilot changed in the second version of the cycle's harness, before any
session of it ("Please register and run the pilot", 2026-11-29 19:36 CST;
PROJECT.md D83). Nothing of a cycle without ``cycle_harness: 2`` changes.

- **The two principles in the user's words of that instruction**
  (:mod:`friday_agent.quality_principles`, version 2): the lines version 2
  was first drafted with were told to no session and are kept beside them.
- **The ring is released when the independent round is over**
  (:meth:`friday_agent.cycle_core.Core.round_over`): "Once that work is
  complete, release its actual unused balance to the Curator pilot." The
  release is put on record with what was used and what was not.
- **The return of the final results is budgeted for**: the Curator's first
  session leaves a return when the registration says so
  (``left_for_later_tokens.curator``), and an adaptation leaves the return
  and every adaptation still to be made.
- **A run of the current code the Actor has not seen** is read by the
  counterexample rule also when the Proposer proposes no trial, and a
  revision records which of the runs it names are trials of the Proposer.
- **A candidate the Curator revises after the adaptations** is registered,
  recorded as awaiting validation, and not run: the cycle stops there.
- **The development history** says what a session proposed apart from what
  the runs established.

Version 0.33.2 (2026-11-29) is one rule more of the second version of the
cycle's harness (the user's instruction of 2026-11-29 23:54 CST, PROJECT.md
D84): the answers to what a session of the Curator asked about quality at
its hand-over are returned to a session of the Curator before its decision
is final, while a return is left, whatever the answers say
(:meth:`friday_agent.cycle_core.Core.answers_undelivered`,
``answers_to_return`` and ``answers_returned`` in the record). A hand-over
taken before the rule existed is reopened by a step of its own
(:meth:`friday_agent.cycle_curation.Curation.answers_return`). The text of
the return says that an answer is about a whole run, in the user's words.
And a correction: the copy of a task's part that a session of the Curator is
given no longer holds the file of what the Actor asked of the host about
quality (0.33.0 and 0.33.1 copied it with the part, so the Curator's session
of the pilot could read the Actor's two reasons); the preparation of a
Proposer's or a Curator's workspace now stops when a reason another role
gave for a request is found in it.

Version 0.34.0 (2026-11-30) is a change of the Actor's harness, and of
nothing a role wrote (the user's instruction of 2026-11-30, PROJECT.md D86:
"Extend the existing trajectory-tracking protection to ordinary motion").
Every joint path that is sent is cut to the pace of the arm when it is sent
and followed by what the joints are measured to do
(:mod:`friday_agent.tracking`):

- **What was audited.** The pace of 0.19.1 held only for a path the checking
  planner issued or validated, and such a path was sent open loop. The line
  of ``move_to_pose`` without a strategy (upstream's inverse kinematics and
  pieces of up to 0.05 rad, one a control step), the servo of
  ``move_to_joints`` and of ``go_home``, and a trajectory a program built
  were sent as upstream sends them. The arm cannot follow those: its joints
  run at their limits one by one and the hand leaves the line. A skill that
  tries again, or falls back from a refused plan to ``move_to_pose``, took
  that route.
- **What is sent now.** ``execute_trajectory`` (the adapter's loop is
  Friday's own), and with it ``move_to_pose``; ``move_to_joints`` (the
  straight line to the target in place of the servo), and with it
  ``go_home``. A point is asked while the measured joints are within
  0.04 rad of the one before; the same point is asked again while they lag;
  nothing further is sent when the lag has not come down over eight waiting
  steps or the control steps of the call are used up. The result then is a
  ``timeout`` whose details name the reason (``tracking_stalled``,
  ``tracking_budget``; ``joint_convergence_timeout`` for the budget of
  ``move_to_joints``) and carry the measured joint positions and the piece
  of the path that was left. A cancellation by a monitor and the end of the
  episode reach the program as before.
- **What is recorded.** A row ``motion_tracking`` for every path that was
  followed, ``tracking`` (and the steps waited) in the row of its action and
  in the row of a trajectory, and how paths are sent in the row of the
  reset. ``checked_path`` is what it was: tracking says whether the arm was
  on the path, not whether the path was free, and the two are told apart.
- **What a path costs.** More control steps than before: its points at
  0.005 rad a step, and the steps the arm was waited for.
- ``tracking=False`` builds the adapter with upstream's loop and servo, as
  every version before this one sent them, for a comparison on one state.
  The single ``step``, the gripper tools and ``move_synchronized`` are
  untouched.

Version 0.35.0 (2026-11-30) adds, to the same harness and by the same
instruction (PROJECT.md D86: "Extend collision checking through release and
withdrawal"), the check of a release and the release that was checked
(:mod:`friday_agent.release`, :mod:`friday_agent.panda_model`). It changes
nothing for a program that does not call the two tools.

- **What was missing.** A path that ends with the thing on what it is put on
  was refused by ``check_motion`` and ``plan_motion``, so the last steps
  before a release, the opening of the fingers and the retreat were sent
  unchecked. The planner's description keeps the fingers fully open, so what
  they pass when they open was never looked at. And a check asked after the
  descent no longer sees what is beside the hand.
- **``check_release``** (public, a solver call, nothing moves): the descent
  with the thing, the opening of the fingers from where they are measured to
  be, and the retreat of the empty hand, against every point the public
  cameras show when it is asked, at one point to a millimetre. The thing may
  meet the regions the caller names as its support; the hand may meet
  nothing. The arm is the planner's own description: its spheres for the
  links of the arm, and for the hand and the two fingers the collision shapes
  that description names (the spheres reach up to 7 mm beyond those shapes).
  The answer is ``validated``, ``refused`` (the phase, the kind, the part,
  how near, the point of the scene) or ``unknown`` (no scene, or more than a
  fifth of the space the hand takes at the release was not seen: hidden from
  every camera, or so near the arm or the thing that a surface there was
  taken for theirs).
- **``execute_release``** (public, sends control steps, one action): opens
  the hand and sends the retreat that was checked, at most once and only
  where the check holds (the measured joints within 0.02 rad of the release
  window, the hand not further closed); otherwise ``stale_plan`` and nothing
  is sent.
- **What is recorded.** Rows ``release_check`` and ``release_execution``;
  ``checked_release`` in the row of the action; the descent a check issued is
  sent under the rule of every checked path, also in an episode without the
  planner, and its rows say ``checked_by`` ``check_release``.
- **What it is not.** It is made by the host on the CPU from the cameras and
  the description (numpy and scipy): no service is asked. The thing is taken
  to move with the hand until the hand opens; the arm is not checked against
  itself; nothing is said of the thing once it is let go.

Version 0.36.0 (2026-11-30) adds, on the host side only, what an independent
trial of another method needs (the user's decision of 2026-11-30, PROJECT.md
D88: "Use the Round 30 executor and tool boundary you proposed, including the
upstream execution loops, ``plan_motion`` and ``check_motion``. The later
tracking and release-check changes remain outside this trial."). The default
of every episode is unchanged.

- **An episode can be sent as before 0.34.0.** A plan may name
  ``motion_execution`` ``upstream_loops``. Its adapter is built without
  tracking, so a trajectory, a joint target and the way home are sent by
  upstream's loops; its program is given the tools of framework 0.33.1 with
  their documentation of that time (:class:`friday_agent.api.UpstreamLoopsApi`:
  upstream's shared tools and ``check_motion``; the two tools of a release are
  not registered); its public reset row is the row of 0.33.1. The host's
  summary names the option in the plan. A bundle is checked under the option
  it was frozen with. Every command that plans an episode or tells its tools
  takes ``--motion-execution``.
- **The export of a record tells what the record can hold.** The text of an
  export describes the rows of a followed path and of a release only for a
  record whose reset says its paths were followed.
- **The workspaces of an independent trial**
  (:mod:`friday_agent.independent_trial`): a first preparation with the public
  quality principles of the three roles, the task's preference, the pinned
  release, the API documentation and one look at the start its code first runs
  from; and a revision that is given the whole public record of every run of
  its own code as an export, whether the task was completed, and the
  evaluator's one word for each of the two principles.
- **The terms.** The cumulative allowance is 35,000,000 tokens (33,000,000
  planned for formal work, 2,000,000 for registered diagnostics), entered as an
  amendment on the same ledger; the development clock's thirty-first round.
Version 0.37.0 (2026-12-01) is the third version of the harness of a learning
cycle (``cycle_harness: 3``, with version 6 of the Actor's harness), on the
user's instruction of 2026-12-01 (PROJECT.md D89: "Give the Proposer and
Curator clearer mandates ... Close the loop on counterexamples and verify
reuse"). A cycle that does not name it runs as it did; an episode still runs
a frozen snapshot and calls no model; no version of the evaluation changes.

- **What each role is asked** (:mod:`friday_agent.cycle_three`): the Proposer,
  of the runs on record, which claim about generalization or quality is
  least well tested and worth investigating, with the choice of means left to
  it (a record it has, a question to the evaluator, a trial, a control, or
  stopping); the Actor, at its hand-over, which observation changed a
  decision, which run and stretch of it shows it, and what remains uncertain;
  the Curator, to select two related tasks and compare their own code and
  stretches of their runs, to say of an entry it adds what kind of thing it is
  and what it returns to its caller on success, failure and uncertainty, and
  to say of a behaviour it keeps local what difference in the records
  supports that. No text names a task, a thing or a skill.
- **Stretches of runs**: every role is given the whole public record of each
  run it is handed as files a session can read
  (:func:`friday_agent.trajectory.export_trajectory`, exported once for each
  record), with a table of which skill ran over which control steps.
- **What a session opened** is read from its own stream after it ended and
  put on record beside what it could open and what its hand-over cites.
- **A run that challenges a shared skill** is laid out for the Curator by a
  fixed rule from the public records and the answers on record: whether the
  skill ran, what the program's own check said, the first step that ended
  otherwise than predicted, and what ran after it.
- **A candidate revised after its checks came back** is frozen apart and run
  once more from the cases of those checks, with the copies of the parts as
  they were adapted (:meth:`friday_agent.cycle_curation.Curation.recheck_plan`);
  the candidate as it was submitted was tested first. Where the revision
  needs a part to change with it, nothing of that task is run and the record
  says that the two have to change together.
- **The development clock's thirty-second round** is in the campaign (the
  operator's safety limits; the user set no window).

Version 0.37.1 (2026-12-01) is one correction of the host's check of a
Curator's hand-over, made while the cycle of round 32 was open, on the user's
decision of 2026-12-01 22:02 CST (PROJECT.md D90; the registration of the
round has an addendum for it). The check of a comparison counted as "the runs
you were given" only the runs below ``tasks/``; a run that came back to the
Curator with the results of its checks, below ``verification/``, was refused
there as "not a run you were given", which was untrue
(:func:`friday_agent.cycle_three.runs_given`). No text a role reads, no
tool, no scoring and nothing an episode runs changed.

Version 0.38.0 (2026-12-02) is what a continuation from a hand-over of the
Curator needs, on the user's instruction of 2026-12-02 13:42 CST
(PROJECT.md D93: "Make only the changes needed to continue from 0068,
preserve its output, and verify an accepted candidate."). Round 32 stays
closed as it was recorded; nothing of its registration, its state or its
record is changed by this version.

- **A cycle can continue from a hand-over of the Curator** that an earlier
  cycle took (``start.continues`` of a registration: the session and the
  digests of its file and of its package; a hand-over on disk that differs
  opens nothing). The fixed rule then calls the Curator on ``continuation``,
  first of its triggers, until a hand-over of the new cycle is taken. The
  session is given that hand-over as ``previous/``, its package to change or
  to leave, the records it is entitled to as every session of the Curator
  is, and the names of checks it may not use again.
- **The user's question comes before the form.** The session is opened with
  a prompt of its own (:data:`friday_agent.learning_cycle.CONTINUATION_PROMPT`)
  that asks it to read ``question.md`` and to write its answer, in its own
  words, to ``out/answer.md`` before it opens ``task.md``. The form is in the
  workspace all the while: one prompt opens a session, and no second message
  is sent. Whether the order was kept is read from the session's own stream.
  The question is the user's, word for word; the text beside it names no kind
  of candidate, no task and no skill.
- **The runs of a check can all be made anew** (``matched_runs: "made_anew"``
  of a registration): the side of a matched pair that runs the part as it is
  with the published library is then run again beside the candidate's, where
  a valid run of it from the same case on record answered before.
- **The cumulative allowance is 36,750,000 tokens**, 34,750,000 of them for
  formal work, with the diagnostic reserve as it was, as an amendment on the
  same ledger; **the development clock's thirty-third round** is in the
  campaign (the operator's safety limits; the user set no window). Its terms
  let the first session of any role open it
  (:data:`friday_agent.ledger.ANY_SESSION_OPENS_THE_ROUND`): the round is the
  Curator's loop alone, and until now only an Actor session or a reset of the
  simulator opened a round.

No tool, no scoring, nothing an episode runs and no text of the Proposer or
the Actor changed. The Curator's task text is what it was for every trigger
that existed before.

Version 0.39.0 (2026-12-03) is the smallest change of the host that lets the
candidate of that continuation be tested as it was handed over (the user's
instruction of 2026-12-03 00:54 CST, PROJECT.md D94: "Make the smallest host
change needed to test this candidate. Allow a Curator entry and its
evaluation request to name a function in the frozen package. Bind the
verification record to the exact package, source file, function, and
implementation that ran."). The Curator's session had added a module with a
function that a skill of a task's own is to call, had named that function in
an entry and in two checks, and had reached its token limit while it wrote
the form.

- **An entry and a check may name a function of the package that is no
  shared skill** (:func:`friday_agent.learning_cycle.curation_refusals`,
  :func:`~friday_agent.learning_cycle.check_refusals`). The function has to
  be defined in the package; a name that is neither a shared skill nor a
  function is refused as before. A check about a function is put to the
  evaluator: the planner's rows, which a check on existing evidence reads,
  tell nothing of a function. No planner action is registered for it: a
  task's own skill calls it, because the package and the part of a task are
  one source.
- **The identity of an implementation** (:func:`friday_agent.library.implementation_sha256`)
  counts the statements at the top level of the files that hold a function
  the skill reaches, and of another file only what the skill's code names or
  what is not an assignment of a literal. Until now every statement of every
  file counted, so a module added beside a skill made every record of that
  skill a record "of another implementation". For a package in which every
  file holds a function reached, the identity is the number it was. A
  function has an identity by the same rule
  (:func:`~friday_agent.library.function_sha256`), and
  :func:`~friday_agent.library.dependencies` tells what an identity rests on
  and which statements were counted because they could not be shown
  independent.
- **What a run shows of a function** (:meth:`friday_agent.cycle_core.Core.function_use`,
  :func:`friday_agent.skill_package.function_record`): the package that ran
  by its label and the digest of its files, the file that defines the
  function with its digest and the digest the source that ran names for it,
  the identity of the function's code, and from the public record the tool
  calls made with the function on the call stack and the control steps they
  sent, by the executed skill they were made under. It is returned with each
  run of a check about a function, and an entry that names a function is
  ``supported`` once a run shows it so.
- **A file of a hand-over can be restored from the record of its session**
  (:meth:`friday_agent.cycle_host.Cycle.hand_over_recover`), when an addendum
  to the registration names the session, the file and the digest: the last
  call of the stream that writes the file, which the stream holds no result
  for, with content of that digest. Nothing else of the hand-over is touched.
- **What a session that is returned results may be given beside them**, as an
  addendum to the registration says (``return_to_the_curator``): a question
  of the user, answered in ``out/answer.md`` before the task is opened; facts
  of the process; what the host established independently about the runs
  (``verification/observations.md``, taken by
  :meth:`~friday_agent.cycle_host.Cycle.observations_take`; the framework
  knows nothing of what it says); and the answers about quality of the cycle
  that is continued, restored with the time each was put on record
  (:meth:`~friday_agent.cycle_host.Cycle.answers_restore`).
- **A candidate changed after its checks can be left to the user**
  (``revision_after_checks: "the_users_approval"``): it is recorded as
  awaiting validation, the session is told so, and no run of it is made.
- **An addendum beside a registration may add terms** the registration does
  not hold (:data:`friday_agent.cycle_core.ADDENDUM_TERMS`); it replaces none.
- The publication rule refuses a candidate that lists a function: it says
  what supports a shared skill and not what supports a function.
- **A session can be stopped with a registered safety still left of what
  formal work holds** (``stop_safety_tokens``): a session is stopped when a
  message of its stream crosses the line, and one message can be tens of
  thousands of tokens. Nothing changes while more than that is left beside
  the session's allowance.

No tool, no scoring, nothing an episode runs and no text of the Proposer or
the Actor changed. The Curator's form says, for every session from here on,
that an entry and a check may name a function of the package.

Version 0.40.0 (2026-12-03) lets the roles maintain the code they
consolidate (the user's instruction of 2026-12-03, PROJECT.md D95, items 2
and 3): "Make the smallest change needed in the existing Actor adaptation
and Curator return." It is version 7 of the Actor's harness; every earlier
version of every text is what it was, to the byte.

- **An adaptation says what its copy took over**
  (``adaptation.json``, :mod:`friday_agent.adapter_record`): for each
  component of the package the copy connects and the part did not, which
  work of the part's own code it does, and what became of the code that did
  it: ``removed``, ``kept_as_fallback`` with the condition it serves, or
  ``kept_uncertain`` with what could not be established. The host checks the
  file against the files (what is told as removed is gone and unnamed, what
  is told as kept is there, a fallback is still named and names its
  condition) and decides nothing of what is redundant: it holds no analysis
  of a program beyond the names a file defines and uses.
- **The Curator's return reads that record with the runs**
  (:data:`friday_agent.learning_cycle.CONSOLIDATION_FORM`):
  ``verification/adapters.md`` holds what the copy's session said and, for
  each run of the copy that came back, which of the functions it named the
  public record shows on the call stack of a tool call
  (:func:`friday_agent.adapter_record.ran`); the form's ``consolidation``
  says what the candidate took over, what remains local and which paths ran.
  A function that calls no tool leaves no such row, and the text says so.
- **A preparation is told in one sentence that a library may hold functions
  that are no entry of its catalog**, which code of the part may call
  (:data:`friday_agent.transfer_round.FUNCTIONS_SENTENCE`). It names no
  function and recommends none.

No tool, no scoring and nothing an episode runs changed. A cycle whose
registration names an earlier version of the Actor's harness is told and
asked what it was.

Version 0.40.1 (2026-12-03) is what a comparison of four preparations on a
task that was never prepared needs (the user's decision of 2026-12-03,
PROJECT.md D96):

- **No run of a comparison is scripted while a preparation is neither frozen
  nor ended** (:meth:`friday_agent.cycle_host.Cycle.evaluation_batch`).
  0.40.0 counted the preparations that were frozen or had ended with no
  runnable submission and asked for two, which is all of them only when
  there are two; the CPU acceptance the user asked for before registration
  showed the runs of three scripted while the fourth was refused twice and
  its terminal outcome was not on record. Every preparation the sealed
  registration names now has to be frozen or ended, as in a study, and the
  order has to name each of them once.
- **The cumulative authorization is 41,350,000 tokens** ("Raise the
  cumulative ceiling to 41.35M tokens. Allocate the increase to formal work
  and preserve the diagnostic reserve."): an amendment of its own on the
  same ledger, 39,350,000 for formal work and the reserve of 2,000,000 as it
  was. **The development clock's thirty-fourth round** is the comparison.

No text of any role, no tool, no scoring and nothing an episode runs
changed.

Version 0.41.0 (2026-12-03) is a sequence of tasks that starts with an empty
learned library (the user's instruction of 2026-12-03, PROJECT.md D97:
"Please update the Friday harness and run a three-task pilot starting with an
empty learned skill library. The priority is to complete the learning loop
and see what Friday actually learns."). Everything is behind one
registration, ``cycle_harness: 4`` with ``actor_harness: 8``, and one module
of steps between tasks:

- **The fourth version of the cycle's harness**
  (:mod:`friday_agent.cycle_four`): a first program judged by the registered
  primary outcome from one start and frozen as soon as a version meets it,
  with at most three revisions; the Proposer's two questions, each with what
  it predicts and the skills it is about, read by a fixed rule; two revisions
  after the first freeze; the Curator's ranked candidates with one repair;
  and a candidate that enters the next version of the library by the
  existing decision rule on the matched runs of its checks, a function of
  the package that is no shared skill included.
- **Version 8 of the Actor's harness**
  (:func:`friday_agent.transfer_round.eighth_text`), and the evaluator's
  word about both principles for every development run, by rule.
- **A sequence** (:mod:`friday_agent.sequence`): the pool of the benchmark
  with its native seeded starts, families by a registered rule, a
  reproducible draw of the first task, the registration of each task's cycle
  by rule, the boundary after a task with what its first program took from
  the library, and the choice of the next task by a session of the role that
  maintains the library, whose reason stays on the host.
- **A scoped account of the ledger without a token ceiling**
  (:meth:`friday_agent.ledger.UsageLedger.register_scope`), and the
  development clock's thirty-fifth round.

A cycle that does not name the fourth version runs as before; an episode
still runs a frozen snapshot and calls no model; no version of the
evaluation changed.

Version 0.42.0 (2026-12-04) is what the user's answer of 2026-12-04
(PROJECT.md D98) changed before the first task of such a sequence was drawn;
version 0.41.0 was told to no session:

- **No fixed families**: the first task is drawn from the distinct
  instructions of the pool and its scene apart; the next task is chosen by
  likeness along registered dimensions
  (:data:`friday_agent.sequence.DIMENSIONS`), with the alternatives weighed
  and what the choice preserves and changes kept on the host.
- **A cold start**: a library that holds no helper file
  (:func:`friday_agent.common_package.cold_library`), and a second version
  of the neutral skeleton, which shows where observations, preconditions,
  predicted effects, checks and monitoring belong.
- **The frontier of the library** (:meth:`friday_agent.cycle_core.Core.frontier`):
  every candidate a Curator puts forward under an ID that stays with it;
  every callable entry offered to the next Actor with its version, its
  dependencies, its provenance and its evidence, verified or not
  (:func:`friday_agent.library.release_offered`); what each later task did
  with it, as its session said and as the host reads it from the source
  and the runs; one combined ranking and one item verified actively in a
  round, with four outcomes, one repair and a conditional fallback; and an
  entry that is never changed in place.

Version 0.42.1 (2026-12-04) changes one thing, in
:mod:`friday_agent.sequence`: the session that chooses the next task chooses
an instruction, and where the benchmark sets that instruction in several
scenes the task that stands for it is the one the registered seed of the
scene draws (:func:`friday_agent.sequence.instance_of`), as for the first
task. Version 0.42.0 let the session name any task with the instruction.
Nothing a cycle of a task is told or runs changed.

Version 0.42.2 (2026-12-04) is what the user decided on two things the first
two tasks of the sequence showed (PROJECT.md D99); a cycle runs with either
only where its registration, or an addendum of it, says so:

- **The identity of code** (``identity_rule: named``;
  :func:`friday_agent.library.identity_rule`): in the file that holds a
  function, an assignment of a literal counts for the function's identity
  only when its code names what is bound. With the rule of 0.39.0, a
  constant added beside a new function changed the identity of every
  function of the file, and the host refused a hand-over for changing an
  entry it had not changed. A hand-over refused so is taken again at the
  user's word (:meth:`friday_agent.cycle_curation.Curation.curation_retake`).
- **Ideas that come late, and dated notes** (``late_ideas``): a hand-over
  after the first of a round may add ideas without code. One is entered on
  the frontier while its task has put forward fewer candidates than it may,
  and kept as a dated note of the Curator beyond that; a later session may
  put a note forward formally or give an earlier idea code under its ID.
  The frozen ranking, the item verified and its results stay as they were.
  The session that chooses the next task is given neither, and no summary
  of a hand-over.

Version 0.42.3 (2026-12-04) adds one thing the third task of the sequence
showed (PROJECT.md D100; ``function_scopes`` of a registration or an addendum):
a claim of scope may be about a function of the package that is no shared
skill, so that a Curator can narrow an entry of a library whose entries are
functions. A record shows of a function whether the same code ran
(:func:`friday_agent.learning_cycle.function_evidence_of`); a function
narrowed by a claim alone is listed as ``narrowed``, and the claim is kept
with its entry of the frontier.

Version 0.42.4 (2026-12-04) corrects one defect of 0.42.2 (PROJECT.md D101):
a hand-over after the first of a round was refused when it repeated, as it
was, a candidate the first hand-over had put forward from a dated note. The
note it came from is frozen with the candidate
(:func:`friday_agent.cycle_four.candidates_refusals`, ``frozen["from_notes"]``).

Version 0.42.5 (2026-12-04) adds what one blinded review of recordings needs
on the ledger, and nothing else (PROJECT.md D102: "Give one fresh session a
blinded video review."): the role ``video_reviewer`` among the roles of the
campaign, and the scoped account ``video-review-36`` with a ceiling of
3,000,000 tokens, charged apart from the campaign's allowance like the
account of the pilot. No text of the Proposer, the Actor or the Curator, no
tool, no scoring and nothing an episode runs changed; the reviewer's
instructions, its recordings and the host's judgments are the operator's,
on the host side.

Version 0.42.6 (2026-12-05) adds what a review of the same recordings by two
sessions needs on the ledger, and nothing else (PROJECT.md D104: "Give two
fresh, independent sessions the same VLM, effort, review budget, task
instructions, anonymized episode order, and synchronized multi-view RGB
footage."): the scoped accounts ``video-feedback-37-a`` and
``video-feedback-37-b``, one for each session, with the same ceiling, charged
apart from the campaign's allowance. The launcher, the tools of a role and its
sandbox are what they were: a reviewer has the file tools, and what it plays
and what it asks to be tracked are files of its workspace, written there by
the operator's tools on the host side.

Version 0.42.7 (2026-12-05) adds what a review of the same recordings with
colour and with colour and depth needs on the ledger, and nothing else
(PROJECT.md D106: "Run a fresh RGB reviewer as well as a fresh RGB-D
reviewer."): the scoped accounts ``video-rgbd-38-a`` and ``video-rgbd-38-b``,
one for each reviewer, with the same ceiling, charged apart from the
campaign's allowance. A reviewer is one session an episode (the user's choice,
D107), and the eight sessions of a reviewer draw on its account. The launcher,
the tools of a role and its sandbox are what they were.

Version 0.42.8 (2026-12-05) lets the ceiling of a scoped account be raised by
an amendment of its own (:meth:`friday_agent.ledger.UsageLedger.amend_scope_ceiling`),
as the cumulative allowance of the campaign is: the step is one the campaign
names for the account, the entry that registered the account keeps its
number, and every charge stays. The campaign names one such step for each of
``video-rgbd-38-a`` and ``video-rgbd-38-b``, from 6,500,000 to 7,500,000
(PROJECT.md D108: "Continue, 7.5M per arm").

Version 0.43.0 (2026-12-05) is the fifth version of the cycle's harness
(:mod:`friday_agent.cycle_five`, :mod:`friday_agent.cycle_five_host`; PROJECT.md
D110), behind ``cycle_harness: 5`` with ``actor_harness: 9``: three gaps of
the three-task pilot, each closed by the smallest change. A counterexample to
the frozen program of a task that a run of a Curator's check shows goes to the
Actor of that task, as a revision of the program that ran with the library it
ran with, and is run again from the failing start and from every start that
version had completed; one ordinary development start, drawn by the host
before anything runs, is run beside the Proposer's cases. A Curator has one
request to the Proposer for a task, at its first hand-over or after the runs
of its checks, and every start of its checks is told as the original
program's failure, the candidate's alone, or undetermined. A Proposer asks
for a scene by a relation in words and is given no table of offsets made from
the simulator; a paired test is set up by a protocol of the host with one
further placement attempt across the pair; and two runs from the same scene
are given to the Actor only at equal quality. A cycle of an earlier version
runs as before, and every text of an earlier version is what it was.

Version 0.43.1 (2026-12-05) amends the fifth version before any cycle was
registered with it (PROJECT.md D111; no cycle of version 5 had run). A
counterexample to the program of an earlier task that a check of the current
cycle exposes is put on record as a repair that is pending, against the
program, the version of the library and the development start that produced
it; the Curator of the current cycle is given the evidence and says how it
bears on what it claims, and no session of the earlier task's Actor is opened.
A Proposer is given the frozen source of the current task's program beside
its declaration, as copies. A comparison of two runs names runs of the
cycle's own development records and no other. A pair of two development
starts as they are carries, in its proposal, what the session saw in the look
at each and whether that establishes the condition (``yes``, ``no`` or
``inconclusive``), and is frozen only when both say ``yes``; 0.43.0 took such
a pair as qualifying because it was proposed. A scene the host makes is told
as what it is: one thing moved, which may change several relations of place
or of visibility. The list of what a Proposer is given tells the frozen
source, the result for the task and the evaluator's verdict for each
principle as they are; the Curator's text tells the item it verifies actively
apart from its one request to the Proposer, which may be about another entry;
and a Curator that is returned the answer to its request is given the way
from its question to each run (``verification/request.md``). No scoring, no
evaluator and nothing a role is told of quality changed.

Version 0.43.2 (2026-12-06) amends the fifth version again, still before any
cycle was registered with it (PROJECT.md D112: five decisions of the user and
three answers). Three activities are told apart in the harness and in the
record of a cycle, each with its own question. A check a Curator puts to the
evaluator is a replacement check: it names cases from which the program of
their task, as it is frozen, has a run on record that completed the task with
both principles answered ``met``. The catalog a Curator is given marks every
case as eligible or not, with the evidence that is missing; a case that is
not eligible is named and the list of cases alone is corrected, outside the
role's corrections; a task without an eligible case has its replacement
verification on record as pending. The one request of a Curator to the
Proposer is about the item it verifies, or about another entry with the
records that point to it and why it bears on the decision about the item;
what a Curator notices of another entry apart from that is kept with the
frontier for a later review. The host's own check from the ordinary start is
made again for each revision made while the Proposer's questions are put, at
most twice for a task, and what still fails when no revision is left is on
record. A pair of two development starts whose looks do not both establish
their conditions leaves its question open for one reselection from the same
starts, with the question and the conditions as they were stated and nothing
moved; questions and trials are counted apart. A Curator is given the
verdicts on record in the cycles of the earlier tasks for the development
runs of those tasks it is given; no run is evaluated again. The heading of
``quality.md`` says what the file holds in a cycle of this version: the
evaluator's verdict for each run and principle, by rule. No scoring and no
evaluator changed; a cycle of an earlier version runs as before, and every
text of an earlier version is what it was.

Version 0.43.3 (2026-12-06) amends the fifth version once more, still before
any cycle was registered with it (PROJECT.md D113: the user's review of
0.43.2 against seven findings, each taken as a hypothesis and checked on the
frozen copy through the normal driver before anything was changed). Runs are
read in the order they were put on record: the state is saved with its keys
sorted, so "the newest run" of 0.43.0 to 0.43.2 was the last by name, and an
earlier success could reach the Actor in the place of the failure that called
its revision. The run that called a revision is now the run its start is told
by, the Actor is told which run that is, and an earlier run of the same code
from the same start that showed no sign is handed beside it under a name of
its own; the Curator is given the way from the failure through the revision
to the retest. One reading of a matched start (``cycle_five.matched_reading``)
serves the report of a start, the close of a round and what the library
records: a replacement is ``preserved`` in a task only from an eligible start
with the program as it is frozen and its copy both completing the task with
both principles met in the two runs of one check; a scene of a request to the
Proposer is told as a challenge; whether the entry ran (observed, not
executed where other evidence shows it, or undetermined), what a copy did by
itself and what was read of the caller are told beside it, each as what it
is, to the Curator and to the Actor of a later task. A start is eligible by a
run that ran with what the program takes from the library as the library
holds it now. A retest of an open question that ends before any run is a
retest and uses no question of the task; the questions, the trials executed
and the episodes attempted are counted by one rule. The Curator's sessions
are counted in one place, so that a correction of the cases of a hand-over
uses none of them wherever the host decides. The verdicts carried from the
cycles of earlier tasks are the Curator's; an Actor and a Proposer are given
the verdicts of the cycle itself, as before 0.43.2. A paired test is told in
the Curator's history with every choice of its starts and the starts that
were frozen. The host's check from the ordinary start is told version by
version, with the result of the version that runs now. No scoring, no
evaluator and no verdict changed; a cycle of an earlier version runs as
before, and every text of an earlier version is what it was.

Version 0.44.0 (2026-12-06) amends the fifth version again, still before any
cycle was registered with it (PROJECT.md D114: four suspected defects of
0.43.3, each checked on the frozen copy through the normal driver before
anything was changed, and two changes the user decided for this version).
Every run that called a revision is handed to the Actor, each under a name of
its own: of two checks that made the same frozen program fail from one start,
0.43.3 handed the later failure alone and told both counterexamples against
it. A retest of an open question is read like the trials of any proposal: the
number of questions does not change with it, so 0.43.3 left its runs unread
among the runs the Actor had not seen, and a retest the program completed
opened a session of the Actor. A question that is still open may be tested
again once also when no question of the task is left; the retest belongs to
its question and cannot itself be tested again. A question is answered by a
run when a trial of it has a valid run. A run of a revision from a start
carries the program it revises and the failures that called for it; what a
revision did from the scenes of a pair is told for that revision, and no run
is added to complete a pair.

The host keeps a passive record of a program's calls into the functions of
its skill library (``friday_agent.isolation.watch``, ``friday_agent.shared_calls``):
every entry into the code of such a function, what called it, where in the run
it happened and what came back, also for a function that calls no tool and for
a call that goes through another name. It rests on the interpreter's own
monitoring interface, wraps nothing, and gives the program nothing; the public
record of a run is the same with and without it. It is asked for by a run
(``--record-shared-calls``; every run of a cycle of the fifth version asks for
it) and is kept on the host. What the records of a run show of an entry
running rests on it; a run without it shows a function only by a tool call
made with it on the call stack, and a reading of the source that finds no call
by a function's name is no evidence that it did not run (0.43.3 took it as
such). What a program may take from the library, which decides whether a run
still makes a start eligible, is read from the names its source holds and not
from the calls a reading finds. A Curator is given the record of the runs it
is given and states three things apart: the host records whether an entry ran;
the Curator reads, from the code of one copy and the path of one run, what
part its return had in a decision of the caller, and whether an observation
independent of the program's own check supports what it judged. Each reading
is kept with the copy and the run it was made of, so that a reading of a copy
that was adapted anew afterwards is told as a reading of the earlier copy. A
session that adapts a copy is given, for each run it is handed, whether the
task was completed and the evaluator's word for each principle as it is on
record for that run; a verdict that is not on record is told as
``unassessed``. No scoring, no evaluator, no verdict and no rule by which a
candidate is verified changed; a cycle of an earlier version runs as before
and asks for no record of calls, and every text of an earlier version is what
it was.

Version 0.45.0 (2026-12-06) amends the fifth version again, still before any
cycle was registered with it (PROJECT.md D115: four findings about 0.44.0,
each checked on the frozen copy through the normal driver before anything was
changed, and one change the user decided for this version). A reading of a
caller is kept with the caller, the code of the entry that ran in the run it
names, and that run: 0.44.0 kept it with the copy alone, so a reading made
before the code of the candidate was revised was told beside the runs of the
revised code as if it were of them. The identity of code follows a function
through a name a counted statement binds (``library.identity_rule(...,
bound_names=True)``, entered by a cycle of the fifth version): a helper that an
entry reaches through a name its file binds at the top level was no part of
the entry's identity, so a change of the helper alone left the identity as it
was. The frontier lists every run of a task's own program that reached an
entry, whatever the run was made for: 0.44.0 left out the run from the
ordinary start the host drew and the program's side of a check. Every run is
told with where it comes from, read from the record of the session that wrote
what ran: the records a candidate was put forward from, the runs of its
verification, and the runs of a later task's own program; a copy adapted to a
candidate is told as that in every later hand-over. What a revision did from
the scenes of a pair counts a retest of the same revision from the same scene
under whatever name it was made, by the frozen program, the library and the
scene itself, and the record of a retest's pair says that it used no question
of the task. An entry that the count at the end of a run holds is ``observed``
also when the row of the entry is missing; a claim of scope about a function,
where a registration lets one be made, is read by the three states of the
host's record; an entry of the catalog is ``not_executed`` only where the
whole run was watched. A session of the Actor that repairs a program or
adapts a copy is handed the host's record of the calls into the library for
the runs it is handed, under the names those runs have in its workspace
(``shared_calls.md``); a session that prepares a task that has not run is
handed none. No scoring, no evaluator, no verdict and no rule by which a
candidate is verified changed; a cycle of an earlier version runs as before,
and every text of an earlier version is what it was.

Version 0.45.1 (2026-12-07) corrects one fault of the host that the first
cycle registered with the fifth version met with the real launcher. A scene
the host makes for a pair is registered, before its look, under the name its
session gave it, and the catalog names it as the trial it was run as. A run of
a Curator's check from such a scene was planned under the catalog's name,
which the host's registry of cases does not hold, and the launcher refused it
before any reset; the runs of the trial itself and the retests of a revision
from its scene were always planned under the registered name. A run from a
case of the catalog is now planned, launched and kept on record under the
registered name (``Core.registered_case``), with the catalog's name beside it,
in the plan of a check, of its recheck, of the retest of a repaired copy, and
for a trial that names a case of the catalog; the Curator is told the case by
the name it asked with. ``checks_replan`` plans again a run of a check that is
due, was planned under a name the registry does not hold and has left no
record. Nothing changes for a case that is registered under the catalog's
name, which is every case of a cycle of an earlier version. No text of any
role, no scoring, no evaluator, no verdict and no rule by which a candidate is
verified changed.

Version 0.45.2 (2026-12-07) completes that correction for a scene the host
made in an earlier cycle of a sequence. The catalog of a later cycle lists
such a scene as a case of the earlier task under the neutral name of its
trial, and 0.45.1 took the registered name from the trials of the cycle that
runs. Two things followed, both met in the third cycle of the first sequence,
the first to reach back to a scene of an earlier task. A check that named such
a case was again planned under the catalog's name and refused by the launcher
before any reset. And the catalog listed no run of such a case, because it
compared the registered name with its own, so a later Curator was told that
nothing had run from the case and that it was not eligible for a replacement
check, whatever was on record from it. ``Core.registered_case`` now returns,
for a case of another task, the name the runs on record from it were launched
under; ``Core.catalog`` lists those runs under the catalog's case; a run of
another task is told with the words the catalog has for its case
(``Core.run_scene``), and a trial of the cycle that runs, which may bear the
same neutral name, is read for a run of its own task only (there and in
``FiveCore.scene_key``). ``checks_replan`` plans a refused run again, as in
0.45.1. Nothing changes for a run of the cycle's own task, nor for a case that
is registered under the catalog's name. No text of any role's guidance, no
scoring, no evaluator, no verdict and no rule by which a candidate is verified
changed; what a Curator of a later cycle is told of the cases of an earlier
task (the runs on record from them, and whether each is eligible by the
registered rule) is now what the records hold.

Version 0.46.0 (2026-12-07) is two changes the first sequence of the fifth
version called for (the user's instruction of 2026-12-07, PROJECT.md D117),
each checked first against the frozen copies and the archived runs.

**A shared library is checked for compatibility before it is taken, and the
restricted runtime gives ``isinstance``.** A candidate of that sequence read
``isinstance``, which no program was given; the host computed the open name
when the candidate was handed over and did not use it, the Curator was given
no text that says which names a program has, and both sessions that adapted a
copy of a part to the candidate were refused for a name of the library, in
words that named their own ``program.py``. Now:

- ``isinstance`` is among the names every source is given
  (:data:`friday_agent.isolation.loading.ADDED_NAMES`). Upstream's executor is
  not changed and nothing of ASPIRE is written: the name is added to the
  namespace upstream builds for a source
  (:class:`friday_agent.isolation.loading.Executor`), and the check of a
  source and the text a role is given of the language are made from the same
  list. This holds for every source this version runs; a bundle frozen under
  an earlier framework runs from the tree of that framework, as before.
- Where a registration says ``library_compatibility: true``
  (:mod:`friday_agent.compatibility`): a Curator is given ``api.md``, the
  text a session that prepares a task is given of what every program has;
  its guide tells the rule; and when it hands over a package the host reads
  the whole package by itself, by the rule the program of a task is checked
  by. A function that reads a name the package does not define and no program
  is given is refused before anything runs, with the function, the name and
  the line, so that the code is corrected where it was written. A package is
  read once more before it is offered as a version.
- The check reads names and runs nothing. What the host keeps of it is kept
  apart from the evidence of an entry: ``library_scope.md`` and
  ``frontier.md`` tell an entry whose package passed it as compatible, and one
  that no run has checked as compatible with its behaviour unverified.

**The original side of a matched check may cite a run on record.** The
registered term of that sequence was that both sides of a check are made
anew, and seven of the Curators' originals repeated a run that was on record.
Where a registration says ``matched_runs: "cited"``
(:mod:`friday_agent.cited_runs`), the copy's side is run as planned and the
original side is decided from records alone
(:meth:`friday_agent.cycle_curation.Curation.original_on_record`): a run is
cited when it ran the bundle the arm is frozen with, from the registered
start the check names, under the plan the launcher would run now (every
field, each file by the digest of its content), was scored under the same
registered rules, is a valid development run the cycle holds, and its
evidence is on the host; several such runs have to agree on the outcome.
Anything missing, ambiguous or inconsistent leaves the original side to be
run, with the reason on record. A cited run keeps the label and the
provenance it was made with, is told to the Curator as cited, and is counted
once, where it was made; the record keeps the version of the host that cites
and the framework that executed. ``"made_anew"`` and a registration without
the term are what they were.

One resolver tells which registered start a case of the catalog names
(:meth:`friday_agent.cycle_core.Core.registered_start`): the name is resolved
within its task and its collection of cases, and the start is read from the
host's registry as the launcher reads it. 0.45.1 resolved a scene the host
made within its own cycle from that cycle's trials, and had nothing to read
the name of an earlier cycle's scene from: the registration of a later cycle
listed such a scene under the neutral name of its trial and left the
registered name in the record of the earlier cycle. A registration this
version writes keeps the registered name (``registered_as``); a registration
of an earlier version is resolved from the runs on record, as in 0.45.2, and
then from the registry itself. With the term ``"cited"`` the list of cases
gives a case the runs from its registered start, under whatever name each was
launched, so that two names of one start list the same runs and are told as
one start.

No scoring, no evaluator, no verdict and no rule by which a candidate is
verified changed. A cycle whose registration names neither term is told what
it was told and plans what it planned, but for the one name every source is
now given.

Version 0.46.1 (2026-12-08) corrects one fault of the host that the first
task of the second sequence of the fifth version met. Before a session of the
Actor starts, its workspace is searched for the words of the other roles: the
question, the explanations, the expectations, the reason and the trial names
of every proposal, and why another role asked about quality. A Proposer of
the fifth version is given the frozen program of the task. One put a question
the Actor had written in its own ``expectations.json`` into its proposal,
word for word, as a question no scene could ask; the Actor's revision after
that proposal's trials is given the files of its own program, the search
found the sentence in the Actor's own file, and the preparation was refused
every time it was asked for, so that no revision after a counterexample could
be opened. The words of another role are now looked for in every file of an
Actor's workspace but a copy, to the byte, of a file the Actor's own sessions
of the cycle handed over, or of the part the session is opened for
(``Core.handed_over_by_the_actor``; ``learning_cycle.leaks`` with ``but``).
Such a file tells the Actor nothing it did not write. The same words in any
other file, or in a file that differs from the Actor's by one byte, are found
as before, the name of every file is looked at as before, and what is sealed
and what a registration keeps from every Actor's workspace is looked for in
every file, the Actor's own included. No text of any role, no scoring, no
evaluator, no verdict and no rule by which a candidate is verified changed.

Version 0.47.0 (2026-12-09) is the first change made on the GCP host, on the
branch ``dev/gcp-harness``, after two instructions of the user of that day.
The first: "fix how the host checks an Actor's prediction that a measured
behavior will stay the same at particular development starts after a
revision. The Actor should be able to identify those starts before the
retest. Judge the prediction against the matched before-and-after records for
the starts it actually named. An unrelated unchanged start cannot establish
the prediction, and a missing pair should remain unverified." The second, on
the first version of the change: "If a revision prediction misses, report
what the Actor predicted, at which start, and what was measured. Reserve 'a
skill ended otherwise than its declaration predicted' for an actual
discrepancy between a skill's predicted effect and the execution evidence. If
both happened, report both"; of a count of control steps missed by one, "Make
that finding available in the ordinary review. That discrepancy alone should
neither open an extra Proposer pass nor consume a question. Keep independent
evidence actionable, such as repeated failed attempts, a contradicted skill
effect, or a quality violation. Use the existing records for this
distinction"; and of a named start without both runs, "A missing pair alone
should neither consume a question nor automatically schedule a run."

The review of round 40
(``records/2026-12-09-round-40-closeout/harness-review.md``, section 1) found
that an expectation of ``same`` at ``some_starts`` could not be read as met:
the rule read only the matched pairs in which the measure differs, so that
every reading of it was a trigger of the Proposer, and in round 40 that
reading alone was what the Proposer's second pass was called on in two
tasks. The session was told no name of a start its change would be run from,
its condition was words the host could not read, and the Proposer that was
called on it was told that a skill had ended otherwise than its declaration
predicted, of records in which none had.

In a cycle registered with version 10 of the Actor's harness
(``actor_harness: 10``, which is registered with ``cycle_harness: 5`` and
with no earlier version of the cycle's harness: a sequence refuses the term
otherwise, and so does the opening of a cycle):

- **The starts are told before the retest.** When a revision is prepared the
  host plans, by the rule the take plans the retest by and without putting
  anything on record of it, the starts the changed code will be run from
  (:meth:`friday_agent.cycle_five_host.FiveCore.retest_planned`). The session
  is given ``retest.md``: those starts under the names ``pairs.md`` gives
  them, each with the runs of ``evidence/`` that began from it
  (:func:`friday_agent.transfer_round.retest_text`). Only a start the
  session is given a run from or a look at is told: the start the host drew
  for its own run is told once a run from it is handed to the session. What
  was told is on record (``starts_told``), and a hand-over is refused when
  the rule no longer plans a run from a start that was told.
- **An expectation names its starts.** An expectation at ``some_starts`` may
  carry ``"starts"``, names of ``retest.md``; one of ``same`` at
  ``some_starts`` names at least one. A hand-over that names none, or a name
  that was not told, is refused before any run in words that say what to
  supply and list the names
  (:func:`friday_agent.learning_cycle.expectation_refusals`), and the
  session's one existing correction is told them. The names are on record
  with the revision before any run of it. The text of a revision says that
  ``same`` is exact, and that a session chooses the expectations that test
  its diagnosis: of a start its change should leave alone it need not predict
  that the episode keeps its length.
- **Each start is read by itself**
  (:func:`friday_agent.learning_cycle.expectation_results` with ``named``).
  At a start the two values of the measure go on record with the names of
  the two runs: met when they show the direction, not met when they show
  otherwise, the values compared as they are and without a tolerance; and
  **untested** when the two runs are not both on record, with the side that
  is missing, the run of the other side, and the runs that were made and are
  not valid (:meth:`friday_agent.cycle_five_host.FiveCore.retest_sides`).
  What is found at one start stands whatever another shows. An expectation is
  ``as_expected`` when every start it names shows the direction,
  ``not_as_expected`` when one shows otherwise, and
  ``no_matched_run_at_a_named_start`` when none shows otherwise and one is
  untested.
- **A prediction is reported, and is no trigger**
  (:func:`friday_agent.learning_cycle.prediction_lines`;
  :func:`friday_agent.learning_cycle.proposer_triggers` with
  ``predictions_reported``). What the matched runs do not show of a
  prediction of the last revision, or could not test, is told to the session
  that reviews the result, after the reason it is called: what was predicted,
  at which start, the two values and the runs they are from, and, beside a
  start that is not as predicted, what the existing records of the same two
  runs hold: whether each completed the task, whether the planner chose the
  same plans, the execution attempts, what the evaluator answered about the
  two principles, and the signs of a counterexample in the run of the changed
  code (:meth:`friday_agent.cycle_five_host.FiveCore.pairs_beside`). It opens
  no pass by itself, uses no question of the task, and no run is planned for
  an untested start. ``contradicted_prediction`` names runs in which a skill
  ended otherwise than its declaration predicted and nothing else; when both
  happened the session is told both. What the records hold independently of
  a prediction is read by the rules it was read by: a run of a retest that
  did not complete the task, in which a step ended otherwise than its skill
  predicts, or about which a principle was answered ``violated`` is a
  counterexample, and goes back to the Actor while a revision is left; a
  question a session left and the notes of the code that runs are listed as
  before.
- The Proposer's ``current/expectations.md`` and the Curator's history tell
  every expectation start by start, in the same words.

An expectation of ``fewer`` or ``more`` at ``some_starts`` that names no
start is read by the pairs in which its measure differs, as before, and when
no such pair is on record its condition is an untested assumption, as before
(PROJECT.md D72): no start by itself is read for it. One at ``every_start``
is read by every pair. A cycle registered with an earlier version of the
Actor's harness is told what it was told, is read by the rule of 0.46.1 and
is recorded with the keys it had: the texts of versions 1 to 9 are what they
were, to the byte, and so is what a Proposer and a Curator are told in such a
cycle. No scoring, no evaluator, no verdict and no rule by which a candidate
is verified changed.

Version 0.48.0 (2026-12-10) gives an experiment a campaign of its own, on the
GCP host and the branch ``dev/gcp-harness``, after the user's instruction of
that day (PROJECT.md D125): "Please prepare Friday for one continuous run of
18 distinct LIBERO-90 tasks. ... Give the experiment its own configuration and
ledger. ... Choose the implementation that lets a new experiment use its own
registration, name, run root and ledger, independently of W0 round 35 and the
`pilot-35` account. Preserve the historical W0 registrations and records.
Make the campaign-wide token ceiling, episode ceiling and time window
independently optional. For the proposed 18-task experiment, I intend to
leave all three unset and use task completion as the stopping rule. Continue
to record actual tokens, episodes and elapsed time by task and for the
campaign as a whole. Keep the current per-task rules ... Keep the evaluator
and role-access boundaries as registered."

Until 0.47.0 every entry point loaded one file, the approved W0
configuration, and a ledger could only be a ledger of it: a new experiment
was a further round of W0 with an account W0 named (round 35, ``pilot-35``),
on a ledger in which the rounds before it were entered as not run.

- **A campaign of its own**
  (:func:`friday_agent.campaign.own_campaign`, ``schema_version: 2``). Its
  file holds its name, ``terms_of: w0-first-drawer``, its three limits
  (``tokens``, ``episodes``, ``hours``: each a number, or ``null`` for none)
  and where it is recorded, and nothing else. The model and the roles, the
  access route, what a monitor may use, the bounds of a search and the limits
  of an episode are the approved W0 values, taken from the code when the file
  is read: they are not written again and cannot differ
  (:func:`friday_agent.campaign.validate_campaign`). It names no round, no
  account, no rehearsal, no amendment and no stage. The approved W0 file is
  read and checked as it was.
- **Its ledger** (:mod:`friday_agent.ledger`) is opened under its own name,
  with its limits in the first line; a ledger of W0 is not a ledger of it,
  and the other way round. ``campaign_authorized`` is the operator's entry of
  the user's authorization, made once, before which nothing starts;
  ``campaign_start`` is written at the first session or episode after it;
  every episode is one entry (``development_reset``, or ``check_reset`` for a
  check of a frozen bundle), and a reset in which no program of a role runs
  (a look at a start) is recorded by itself (``collection_reset``) and is no
  episode of a ceiling, as it was none of a round's; ``campaign_closed`` is
  its end, after which nothing starts. A limit that is ``None`` refuses nothing. A token ceiling
  binds as the allowance always did; a ceiling of episodes refuses the next
  episode (``campaign_episodes_used_up``); a window refuses everything after
  its end (``campaign_window_over``). What was used is counted whatever the
  limits are (:meth:`friday_agent.ledger.UsageLedger.usage_between`).
- **A registration names its campaign** (``campaign_configuration``: the
  file, its digest, the name, the limits). A sequence that names one opens
  the ledger with it, registers every cycle with it, and its cycles read it
  from their registration (:func:`friday_agent.cycle_core.load_named_campaign`);
  a file that was edited since, or another campaign's, is refused. Such a
  sequence names no account (``ledger_account: null``) and is registered by
  whom its registration says. A registration without the term means the
  approved W0 file, as before.
- **A sequence may have up to 26 tasks** (:data:`friday_agent.sequence.TASK_LETTERS`;
  the tag of a ninth task could not be written before). The first eight
  letters are what they were. A sequence refuses a number of tasks beyond the
  letters or beyond the distinct instructions of its pool when it is opened.
- **The boundary after a task of such a sequence** records the outcome of the
  task by a fixed rule (:func:`friday_agent.sequence.task_outcome`:
  ``unresolved`` when no version of its program was frozen, or when the
  program that runs at the close fails the host's check from the ordinary
  start; the task counts all the same), the identity of the library before
  and after, what the ledger holds of the task (sessions and tokens by role,
  episodes, elapsed time; the session that chose the task included) and what
  the campaign has used so far. **The boundary after the last task closes the
  campaign**: the sequence records it, the ledger gets ``campaign_closed``,
  no choice of a further task is due, and no session or episode starts.

Nothing a role is told changed: every text of every harness version is what
it was, and so are the per-task rules (the Actor's revisions, the Proposer's
questions and trials, the Curator's candidates and its verification, the
limits of an episode), the evaluator and the scoring. A sequence registered
without ``campaign_configuration`` is driven and recorded as under 0.47.0.

Version 0.49.0 (2026-12-10) makes the number of tasks of a sequence a matter
of its pool, lets a Curator keep the library as it was once the runs of its
verification are back, and tells the choice of the next task in words that
hold after any number of tasks. The user's decision of 2026-12-10
(PROJECT.md D126) on the review of 0.48.0, which is frozen as it was
accepted. Each of the three is behind a term of the registration: a sequence
or a cycle that does not name it is driven and told as under 0.48.0.

- **What the tasks of a sequence are counted by** (``task_counting``;
  :data:`friday_agent.sequence.COUNTING_RULES`). ``distinct_instructions`` is
  the rule every sequence had: an instruction that several tasks of the pool
  share counts once, and the task that stands for it is drawn by the
  registered seed of the scene. ``task_ids`` counts every task of the pool:
  the same instruction in another scene is another task, the first task is
  drawn uniformly from the task IDs, and the session that chooses is told
  every task that is left. The registration says the rule, how many tasks
  were asked for and how many the pool has under the rule
  (:func:`friday_agent.sequence.counting`); a sequence that asks for more is
  refused when it is opened (:func:`friday_agent.sequence.count_refusal`).
  When one task is left the host takes it by rule and opens no session.
- **The tags of the cycles set no limit** (:func:`friday_agent.sequence.tag_suffix`):
  the first 26 tasks keep the letters they had, and the tasks after them have
  two letters and more (27 is ``aa``).
- **The choice of the next task** is told to consider all of the work so far
  in the place of "With two tasks learned, consider both"
  (:data:`friday_agent.sequence.CHOICE_CONSIDER_NEW`); the preference, in the
  user's words, is as it was.
- **Keeping the library after a verification** (``keep_after_verification``;
  :mod:`friday_agent.kept_back`). The hand-over that states the outcome of a
  round's verification may say ``retain`` with any outcome but ``defect``.
  Until now such a hand-over was refused, and a candidate whose check had
  failed could only be released with the evidence ``check_failed``. The
  library then stays at the version it had; the host records what the
  matched runs show of the item as for a released package, and keeps with
  each candidate of the round the package as it was tested, the check that
  failed and the Curator's reason and, where the records support one, the
  narrower scope it recorded. A candidate that was kept back names no code of
  the library: no session that prepares a task is given it, and a later
  session of the Curator reads it in ``frontier.md``. Without ``retain`` a
  round closes as it did, and a candidate that was not verified actively is
  offered as before.
- **Beside the outcome of a task** the boundary of a campaign of its own now
  tells the challenges that are open and what the evaluator answered about
  the valid runs of the program that runs at the close
  (:meth:`friday_agent.cycle_five_host.FiveCore.beside_the_outcome`). The
  rule of the outcome is the one of 0.48.0.

The texts of the Actor and of the Proposer are what they were. A Curator is
told the new option, and a session that chooses is told the new sentence,
only where the registration names the term; the per-task rules, the limits of
an episode, the evaluator and the scoring are unchanged.

Version 0.50.0 (2026-12-10) lets the Curator say, with the one repair of a
round, that the library is kept as it was if the repair still fails. The
user's instruction of 2026-12-10 (PROJECT.md D127), given with the acceptance
of 0.49.0, which is frozen as it was accepted: "Let the Curator state at
submission time, 'If this repair still fails verification, retain the prior
library.' When the Curator chooses that option and the result is explicitly
`check_failed`, honor it. Preserve the candidate, repair, run IDs, evidence
and reason in the host record, and give the next Actor the prior library
unchanged. Keep `undetermined` distinct from failure. This decision should
take no additional Curator session." It is behind a term of the registration
(``keep_if_repair_fails``, which goes with ``keep_after_verification``;
:mod:`friday_agent.repair_fallback`): a sequence or a cycle that does not
name it is driven and told as under 0.49.0.

- **What stood.** With the outcome ``defect`` a Curator makes the one repair
  of the round, and the runs of a repair are made after its session and are
  not returned to it. A repaired candidate whose check failed again was
  offered with the evidence ``check_failed`` (or the second item of the
  ranking was verified); the option of 0.49.0 goes with every outcome but
  ``defect``.
- **The word.** The hand-over that states ``defect`` and makes the repair may
  carry ``"if_repair_fails": {"decision": "retain", "why", "scope",
  "records"}``. The host checks it like ``kept_back`` and keeps it with the
  hand-over, beside the package as it was tested before the repair
  (``repair_fallback_recorded``). The repair and its runs are made as before.
- **The close of the round** reads the runs of the repair by the rule that
  reads every run of a verification
  (:func:`friday_agent.cycle_five.task_evidence`), with no session. When the
  record of the item in some task is ``check_failed``, the round is closed
  with the library as it was, in the form a ``retain`` after the runs closes
  one: no version is made, every candidate of the package as it was tested
  after the repair is kept on the frontier with its code, the check that
  failed with its runs (the copy's run before the repair among them), the
  Curator's reason and scope, and, new here, the repair: its kind, the package
  before and after it or the copy before and after it, and the runs before
  and after it. The second item of the ranking is not verified. When no task
  is ``check_failed`` the word does not apply and the round closes by the
  registered rule as it did. That is so for a repair that held and for runs
  that do not tell: ``replacement_undetermined`` is no failed check and is
  not read as one. What was read, and whether the word applied, is on record
  either way (``repair_fallback_read``; the round's settled record; the
  boundary after the task).
- **Which tasks are read.** A change of the code of the item is run again
  in every task of the item, and every task is read. The repair of one
  task's adapter is run again in that task alone, and that task's record is
  the one read: a check that failed in another task before the repair was
  not run again, is told beside the reading and is no result of the repair.
- **The next task** is given what the cycle closed with: the version the
  library had before the round, unchanged, and nothing of the candidate.
  What the hand-over meant to share of a task's own skills was shared
  nowhere and is not entered as a decision.
- **A repair that was asked for and not made.** A hand-over that changes the
  documentation of its package alone and names the adapter of a task is, by
  the rule of the fourth version of the cycle's harness, a change of
  documentation and no repair, and nothing is run after it. That rule is not
  changed. The word said with such a hand-over is read on the host's record
  of the item in that task all the same: ``check_failed`` keeps the library,
  and the record says that no repair is on record as made
  (``repair.made: false``).

A Curator is told the option after what it is told of the repair, in a session
that is returned the results of its checks while the repair is still to make,
and nowhere else. The texts of the Actor and of the Proposer, the repair and
its runs, the per-task rules, the limits of an episode, the evaluator and the
scoring are unchanged, and no session is added.

Version 0.51.0 (2026-12-10) corrects how a hand-over that follows the runs of
a round is read, and how a refused hand-over of the Curator or of the Proposer
is corrected. The first task of the campaign of five that Round 41 began on
0.50.0 showed both: its Curator was returned the results of its check in ten
sessions, each ranked the candidates of its round by the IDs the frontier
showed for them, each was refused with a list of allowed names that held none,
none was told why the one before it was refused, and the host released the
candidate by its rule for results that were not returned. The user's
instruction of 2026-12-10 (PROJECT.md D128): "Fix both the normal return and
the correction path. The ranking was frozen before verification. Prefer having
the host carry it forward so the Curator can focus on what the evidence
supports and what to do with the candidate. If the form still requires the
ranking, a library ID and a name that uniquely identify the same candidate in
the same position should agree. A changed order or ambiguous identity should
still be refused. When a submission genuinely needs correction, the next
eligible session must receive the refused submission, the specific reason, and
the relevant values from its own frozen hand-over. Keep the existing
correction limits. Check the Proposer path too if it uses the same routing."
It is behind a term of the registration (``carry_forward``, in a cycle of the
fifth version of the cycle's harness; :mod:`friday_agent.carried_forward`): a
sequence or a cycle that does not name it is driven, told and checked as under
0.50.0.

- **The host carries the round forward.** A hand-over after the first of a
  round may leave ``candidates``, ``ranking``, ``why_first`` and
  ``would_change`` out, and the host takes each as the first hand-over froze
  it (:func:`friday_agent.carried_forward.read`; ``round_carried_forward``).
  A ranking that is given is the frozen one when every place names the item
  the first hand-over ranked there, by its name or by its ID. Another order,
  another length, a word that names no item of the ranking and a word that
  names two are refused, and the refusal tells the frozen ranking with both
  words of each item and what differs. What a hand-over may add to the
  candidates is what it could before, and a candidate with code that is added
  after the runs is refused by its name. The Curator is told so where its
  task speaks of the runs that come back.
- **A refused hand-over is corrected by the role's next session.** Where the
  fixed rule calls the Curator or the Proposer again on the trigger of the
  session that was refused last, the step names that session (``corrects``;
  :meth:`friday_agent.cycle_core.Core.correction_named`). The session is
  prepared as a correction always was: with what was handed over, with the
  refusals as texts about its files and, for a Curator that is returned
  results, with the hand-over that froze the round; a Proposer is given its
  refused proposal for reading (``previous/proposal.json``).
- **The limits** are what they were. A correcting session is a session of
  its role, counted among the sessions the registration gives the role, and
  entered on the estimate registered for a correction.

The first hand-over of a round, what a round froze, the rule by which a
candidate enters the library, the rule for results that are not returned, the
per-task rules, the limits of an episode, the evaluator and the scoring are
unchanged.

Version 0.51.1 (2026-12-11) is an operational correction of the role launcher
and changes nothing a role is told, nothing that is checked, run or scored.
The client keeps, beside the transcript of a session
(``projects/<folder>/<session id>.jsonl`` in the configuration directory that
every role session shares), a folder of the same name: the output of a tool
that was too large for the conversation, and what it kept when a session
summarized itself. The launcher took the transcript to the host and left that
folder, so a later session of any role started beside it (found in the first
GCP campaign, 2026-12-10/11; the operator moved the folders by hand at each
stop of the driver and found no session that had read one). The user,
2026-12-11: "The previously discussed session-isolation cleanup is approved.
Archive the client's leftover side folder alongside its transcript and verify
that the next role session cannot read it. Keep this operational change
separate from the research changes."

- **The folder goes to the host with the transcript**
  (:func:`friday_agent.roles.take_side_files`): to
  ``sessions/<ledger id>/client-side-files`` of the host's record, mode 0700,
  with what it held in the ledger's record of the session
  (``client_side_files``). A link under that name is removed and not
  followed. An interrupted session's transcript and folder are taken too.
- **No session starts beside what an earlier one left**
  (:func:`friday_agent.roles.sweep_projects`): whatever lies below
  ``projects/`` when a session is about to start is moved, as it is, to
  ``sessions/found-before-a-session/`` of the host's record and told
  (``found_before_the_session``); nothing is deleted. It is moved only when
  no other session is running in that configuration directory
  (:class:`friday_agent.roles.SessionsLock`, a lock file beside the directory
  that no sandbox binds); otherwise it is left and told.
- **The probe of the role sandbox looks for it**
  (``see_files_of_an_earlier_session``, one more of
  :data:`friday_agent.roles.ROLE_SANDBOX_CHECKS`): it plants an earlier
  session as the client leaves one, lets the launcher take it as at the end
  of a session, and looks below ``projects/`` from inside the sandbox of the
  next.

Version 0.52.0 (2026-12-11) is the second version of what a Proposer is given
(``proposer_harness: 2`` of a registration; a sequence that does not name it
is told, checked and set up as before). The user, 2026-12-11: "Give the
Proposer enough history to decide what is worth testing next. Start with the
three unanswered questions in the latest campaign. For each, check what the
Proposer requested, what the interface could express, what the host
attempted, and what the records establish about feasibility. Give the
Proposer an accurate account of the scene operations available to it. At
each Proposer session, make the question history from the current campaign
up to that point available in its read-only workspace. ... It can then
choose a native start, a changed initial scene, an intervention during
execution, or stop. It also decides whether a control would help."

What the first GCP campaign showed. Its unanswered questions, and the
proposals that were refused before them, were stopped by the host's own
rules of placement and not by the scenes: a place beside a thing was a
distance between two centres whatever the size of either; the centre of a
fixture was the origin of its model, which need not be the middle of the
surface a thing is set on; and a thing could be set only inside the box
around the places the movable things themselves start at. The session was
told one sentence, and a later session of the same task, told nothing of
it, asked for the same scene again. Its Proposers also wrote down what they
could not ask for: a turn, a distance of their choosing, a change while the
code runs.

- **The history of the campaign's questions**
  (:mod:`friday_agent.question_history`;
  :meth:`friday_agent.cycle_five_host.FiveCore.question_history`): every
  Proposer session finds ``history/questions.md`` and
  ``history/questions.json`` in its workspace, with every question put
  before it, those of the earlier tasks first. For each: its words, the
  scene or the change that was asked for, what the host set up, the
  version of the code it was put to, each run with its version, outcome
  and verdicts, and what a later version did from the same scene. A run
  stays with the version that made it. A scene that was not set up, a
  change whose moment never came and a run that ended before the behaviour
  in question are told as what they are, and that behaviour as untested.
  The host assembles it from records the cycles already keep and judges
  nothing in it. What a fresh Actor is given does not change.
- **A proposal says what it rests on** (``basis``: what earlier trials
  established, what the code that runs now has been seen doing, what is
  uncertain; :func:`friday_agent.cycle_five.basis_refusals`). Its form is
  checked; what it says is the session's.
- **A placement is realised by the outline of a thing, and the Proposer is
  told how** (:data:`friday_agent.cycle_five.SCENES_SECTION_2`,
  :func:`friday_agent.cycle_five.realise_placed`; the host's adapter does
  the placing, ``deploy/host/scene_world_pool.py``): a gap between the
  thing and what it would first meet, `on` a named surface of a fixture or
  over a thing's centre of mass, a turn about the vertical, and the part
  of the table that holds every thing and fixture of the task. A placement
  may name its gap (``gap_cm``) and a turn (``turn_deg``); it still gives
  no coordinate and is given none.
- **A scene that is not set up is told with what did not hold**
  (:func:`friday_agent.cycle_five.refusal_account`): which of the checks
  the Proposer was told, at how many of the places tried. This sets aside
  one sentence of 0.43.0 ("tells one sentence when it cannot"); the places
  and the numbers stay in the host's record.
- **One change during an episode** (``during`` of a trial;
  :data:`friday_agent.cycle_five.DURING_SECTION`,
  :func:`friday_agent.cycle_five.during_spec`): a thing shifted when the
  hand comes near a thing, when another thing has been lifted, or when the
  hand has travelled a distance; or a carried thing set down. It is
  registered with the case of the trial as a perturbation of
  :mod:`friday_agent.perturbation`, which the simulator's gate already
  applies and the evaluator already takes apart from the robot's handling.
  The program is told nothing. When the moment never comes, the trial's
  prediction is not read and its question stays open
  (:meth:`friday_agent.cycle_core.Core.read_trial`). A paired test takes
  none: its two scenes are compared by a look before anything runs.

Whether a control helps, and whether a start as it is, a changed scene, a
change during the episode or a stop is worth a run, are the session's to
decide; no rule reads task order, a first attempt or a count of reuse.

Version 0.53.0 (2026-12-11) is about the two forms a shared skill may take
(``whole_skills: true`` of a registration; a sequence that does not name it
is told, checked and recorded as before), and corrects one reading of a
program for every cycle. The user, 2026-12-11: "Support both complete
planner skills and reusable Python functions. ... Let the Curator choose
which tasks and skills to compare. Have it consider whether two tasks can
share a complete skill, including candidate generation, checkable
preconditions, predicted effects, execution, and outcome checks. Let it
decide what belongs in the shared entry and what each caller should supply
as observations, bindings, parameters, or goal dependencies. For a
plausible complete skill, support registering the same frozen declaration
and implementation in two isolated source-task copies. Compare each copy
with its original on matched starts where the original completed the task
with both quality principles met. Report what the caller delegated, whether
the planner selected the entry, whether it executed, what evidence supports
its predicted effects, and whether task quality was preserved. Identify
when an effect is confirmed by the program's own check. If the evidence
supports a smaller shared responsibility, let the Curator extract that
function and state its scope. Both forms can coexist. Record later
autonomous uptake separately".

What stood before, and what the first GCP campaign showed. The path existed
in every part: a candidate may be an entry of the catalog, which a task
registers by its name with the goal dependencies that are its own
(:func:`friday_agent.skill_package.expand_declaration`), or a function; the
first item of a ranking is verified in copies of the parts of the tasks the
Curator names, each copy with the one frozen implementation
(:mod:`friday_agent.adapter_record`); a copy is run beside its task's own
program from starts that program completed with both principles met; and
what a fresh Actor takes is recorded by itself. In that campaign each
Curator put functions and ideas forward and gave its reason for keeping its
own task's skills whole in their task; none was asked to set two tasks'
skills side by side. And a verification in an earlier task could not have
been asked for: its frozen program was read as taking every name of the
library, so no run of it counted once the library had changed.

- **A text that spells a name is no use of it**
  (:func:`friday_agent.library.identifiers_in`,
  :func:`friday_agent.library.may_take`), for every cycle. A program takes
  every name of the library when it holds, as an identifier, a name through
  which code reaches names it does not write out
  (:data:`friday_agent.library.DYNAMIC_NAMES`). 0.44.0 read the texts of a
  program as well, and one of those names is an everyday word that a
  program may use as a key. Such a program was read as depending on every
  entry, every later version of the library stood as a change behind it,
  and its earlier runs made no start eligible. A text that spells a name
  of the package still takes that name.
- **The Curator compares skills of two tasks part by part**
  (:data:`friday_agent.skill_account.WHOLE`,
  :func:`friday_agent.skill_account.refusals`). Where the frozen parts of
  two or more tasks are given, the first hand-over of a round holds at
  least one comparison of one skill of each of two tasks, by the five
  parts of a skill, with what one entry would hold, what each caller would
  still supply (observations, bindings, parameters, goal dependencies), and
  a decision: a complete skill is put forward, a smaller part is, or the
  code stays in its tasks. Which tasks and skills, and the decision, are
  the session's; the host checks the form and that a decision names a
  candidate of the form it says: a complete skill that is put forward is
  an entry of the catalog of the package, a declaration with its
  implementation that a task registers as one. The comparison is kept with
  the round and with the frontier, where later Curators read it.
- **One account of the item that was verified**
  (:func:`friday_agent.skill_account.account`;
  :meth:`friday_agent.cycle_curation.Curation.skill_accounts`), for each
  task with a copy or a matched run, made by the host from records it
  already keeps: what the copy handed to the item and what it still
  supplies, whether the planner chose the entry and executed it, what the
  planner found of each predicted effect, and what the host's evaluator
  answered about the copy's run beside the run of the task's own program
  from the same start. What the planner finds of an effect is told as the
  program's own check; the evaluator's answers are told apart, and joined
  to an effect in one case alone (an effect the copy's declaration says
  its goal rests on, in a run the evaluator found completed). Quality is
  read at the starts the task's own program completed with both principles
  met. The Curator is given the account when the runs come back
  (``verification/account.md``); the host records it at the close of the
  round and keeps its counts with the evidence of the item on the frontier.
  It adds no run and no judgment: whether a copy relied on the item stays
  the Curator's reading.

The session that chooses the next task and a fresh Actor are given neither
the comparisons nor the account (:func:`friday_agent.cycle_four.frontier_text`
tells them where the preparation of a Curator asks for them, and to no
other reader): what an Actor is offered, and what it then registers or
calls of its own accord (``reuse.json``, the uses on the frontier), are
recorded where they were.

Version 0.54.0 (2026-12-11) is about what the session that prepares a task
starts from (:mod:`friday_agent.actor_start`), behind two registered terms
(``actor_harness: 11``; ``actor_starter: 1``). A sequence that names
neither is told and checked as before. The user, 2026-12-11: "Help the
Actor reach its first quality-passing program sooner. Use the existing logs
to identify four points where timestamps are available: when the Actor
started, first wrote task code, submitted its first accepted program, and
first completed an episode with both quality principles met. Find where it
spent time and what work recurred across tasks. The UIC note ... proposes
an editable four-file scaffold and an optional generic pick-and-place
implementation. Decide what to supply based on what you find. Keep supplied
code identifiable and separate from the learned library, which starts at
`L0`. Report time to first accepted submission and time to first
quality-passing program separately. A live run will be needed to establish
whether either improves."

What the first GCP campaign showed. In each task the first hand-over of the
Actor was taken, and the first episode of that program completed the task
with both principles met: the time to the first accepted submission and
the time to the first quality-passing program differ by one run of the
host. No time went to a refused hand-over or to a revision. Nearly all of
it lay between the last file the session read and the first file it wrote,
which was a whole program; the rest followed within minutes. And the first
programs define many functions under the same names, each written anew: a
fresh Actor is given nothing of an earlier task but the library. (The
times are the operator's report, ``deploy/operator/actor_times.py``.)

- **A draft to edit** (version 11 of the Actor's harness). The ``out`` of
  the session that prepares a task holds the four files of a hand-over:
  the skeleton of the neutral examples, as it is. The task says so, says
  that a file may be written in parts and changed again, and says that a
  hand-over whose ``program.py`` is still the draft is not taken: the host
  refuses it as no submission before anything else is checked, so an
  untouched draft is never an accepted hand-over. The session that
  corrects a refused hand-over is given that hand-over, as before, and is
  told that the session before it had the draft. A revision and an
  adaptation are told what version 10 tells them, to the byte: they always
  began from the files that ran.
- **A starter of the operator's** (``actor_starter``; with version 11
  only). ``starter/`` in the workspace of the session that prepares a
  task, and of its correction: functions for taking one thing from above
  and setting it down, every motion a path the planner that checks
  collisions issued or validated, the release by the checked release of
  the public tools; written for no task, with nothing chosen on one. It is
  no part of the library: it is not in ``package/``, in no version of the
  library and on no frontier, and nothing of it runs unless a session
  copies it into its ``program.py``. The cycle's harness holds it by its
  digest. No function of it has run on the simulator; its README says so
  to the session.
- **Where code came from is on record** (``starter_recorded``;
  :func:`friday_agent.actor_start.taken`). For the first program of a
  task, for every revision of it, and for the code a Curator puts forward
  for the library, the host reads which functions are the starter's as
  they were given (under whatever name) and which bear a name of the
  starter and differ. What a library holds of the operator's is thereby
  told apart from what was learned; a function that was renamed and
  changed is not found, and the record says by which rule it reads.

Whether either shortens the way to a first quality-passing program is not
shown by anything here: that takes sessions of the model. The two are
terms of their own so that a run can tell them apart, and the starter is
named by no default: with it, a later Actor may take from the operator
what it would otherwise take from the library, which changes what a
campaign shows about transfer.

Version 0.55.0 (2026-12-12) is about campaigns that run side by side on one
list of tasks from several suites, and about a frozen bundle that is checked
on another benchmark. The user, 2026-12-12: "Run a five-task experiment
comparing training cost on LIBERO and direct transfer to SafeLIBERO for
three arms ... Use one shared five-task list. All IDs are zero-based. Only
the first row fixes the training order. The remaining four rows form an
unordered pool. After each task, each Friday arm's Curator ... choose the
next task from their own remaining pool, using only that arm's learning
history. ... libero_10 / 4 and libero_goal / 4 must remain distinct
throughout registration, execution, and reporting. ... Keep each arm's
code, writable workspace, model-client session directory, learned skills,
and run records separate. ... Queue only GPU episodes, and only when GPU
capacity requires it." A sequence that names none of the new terms is told
and checked as before, and its registration reads as it did.

- **Two more suites, and a pool of several**
  (:data:`friday_agent.libero_episode.POOLS`). ``libero_10`` and
  ``libero_goal`` of the pinned release are pools, set up as the release
  sets them up. Their tasks have the numbers the benchmark's own list
  gives them, read from the checkout as text, which is not the order of
  the names of their definition files. A registration may name several
  suites joined by ``+``. A task of such a pool has a number of its own in
  the pool that says its suite (:func:`friday_agent.libero_episode.pool_id`:
  1000 times the place of the suite in the name, plus the benchmark's
  number there), and its record names the suite and that number beside
  it: ``libero_10`` / 4 is 1004 (``t1004``, plan ``l10-04``) and
  ``libero_goal`` / 4 is 2004 (``t2004``, plan ``lgo-04``), in the
  registration, the sheet, the cycle and every run. A suite whose
  definition files name no scene sets its tasks in one scene, named by the
  suite.
- **A list of tasks** (``task_list``; :func:`friday_agent.sequence.listed_tasks`).
  A registration may name the tasks the sequence has and which is first.
  The first task is then that one and nothing is drawn; a session that
  chooses the next task is given the listed tasks that are left and no
  other task of the pool; the last one is taken by rule, as before. It
  goes with counting by task ID and with as many tasks as are listed.
- **Sessions of one campaign beside a shared login**
  (:func:`friday_agent.roles.login_directory`). Campaigns that run at the
  same time use one subscription login. The configuration directory a
  campaign is given may be a directory of its own that names the login
  directory in one file; a session's sandbox then binds the login
  directory as the client's and the campaign's own ``projects/`` over the
  one there. No session sees, moves or starts beside a transcript of
  another campaign, and each campaign has a lock of its own.
- **SafeLIBERO** (:data:`friday_agent.libero_episode.SAFELIBERO_SUITES`).
  Where the environment names the release, every task of it at each of its
  two levels has a plan that starts from a saved initial state, so that a
  frozen bundle is checked on it by the command that checks one on another
  seed (``development check --plan ... --seed N``). Nothing is developed
  on it and no role is given anything of it. The package the episode's
  process imports, the two levels as suites and the record of the
  obstacle are the host's (``deploy/safelibero``).
- **The services of a campaign.** The script of a batch of runs asks the
  ports the operator's file ``service-ports`` names, where there is one,
  so that campaigns with services of their own do not wait on each other.

Version 0.56.0 (2026-12-14) is about two things the five-task experiment
could not show. The user, 2026-12-14: "The Curator can compare actions
across tasks. The gap is what brings an earlier decision back for
consideration. An action can receive a local-only decision in one task. A
later task can then demonstrate a similar effect under a different action
name, while the earlier decision receives no new evidence under its
original task and action name. ... Leave candidate discovery to the
Curator. Do not supply a candidate name, a task pair, or a desired
conclusion." And: "The current records can show that shared code ran or
that a replacement preserved episode quality. Either can happen when a
local action calls a shared helper. A shared action can also appear in a
plan even though the episode stops before execution reaches it. These
cases need separate accounting." A cycle that does not name the new term
is told and checked as before; the account changes nothing of a cycle.

- **What another task's own skill showed brings a decision back**
  (``evidence_across_tasks``; :mod:`friday_agent.across_tasks`). A decision
  of a Curator about a skill of a task's own was open again only on runs of
  that skill, under its task and its name. With the term a decision keeps
  what it was made on of the other tasks' own skills, and it awaits a
  decision again when a skill of another task's own was executed that it
  was not made on, or one it was made on ended otherwise or ran under a
  revised part since (``evidence_of_other_tasks``; the trigger
  ``evidence_of_other_tasks_on_a_decision``). It is a rule of the records:
  every skill of every other task counts alike, whatever its name and
  whatever it does. The host compares no two skills and names no pair, no
  candidate and no conclusion. The Curator answers in the form it has
  (``considered``): a complete skill, a smaller part, or the decision as it
  was, given again with why it stands.
- **A decision that shared something can be given again**
  (:func:`friday_agent.learning_cycle.considered_refusals`, ``standing``).
  An item of ``considered`` that shares had to name an entry of the same
  hand-over, and with ``retain`` it was refused. A decision that shared
  something in an earlier round names the entry it went into then, so the
  first real session under the term (2026-12-14, on a copy of the
  five-task archive) was refused for giving three such decisions again and
  for one skill of the new task whose knowledge an earlier round had put
  into the library. In a cycle with the term an item may name an entry the
  published library holds and the hand-over leaves as it is, by the
  identity of its code (with ``share_scope``: a skill a claim of scope of
  the published library is about, which the package still makes word for
  word). Such an item changes nothing of the package and goes with
  ``retain``; when a round is closed with the library as it was, it is a
  decision that stands. The task says so where it lists the skills that
  await a decision. A value of ``entry`` that is no name is refused where
  it ended the step with an error. The same rule had refused two sessions
  of that archive under 0.55.0; a cycle without the term is checked as it
  was.
- **The skills of every task side by side** (``local_skills.md`` under the
  term; :func:`friday_agent.across_tasks.text`). For each skill of a task's
  own: what its declaration says it does and predicts, its runs by how they
  ended, the functions of the library entered while the planner executed
  it, the decision on record with its reason, and which skills of other
  tasks were recorded since. Every line is copied or counted from what the
  session is given already.
- **The account of reuse** (:mod:`friday_agent.reuse_account`; the step
  ``reuse_account DIR`` of a cycle of the fifth version). Read from the raw
  records of the runs and from nothing a role or the host concluded, three
  results that are kept apart. *Component reuse*: which function of the
  library each task entered, from which of its skills, with the rows of
  the host's record of calls. *Direct planner reuse*: one frozen skill
  counts when two tasks registered the same entry with the same
  implementation digest and in each the planner chose it and execution
  entered it; for each task the initial state, the frozen identity, the
  selection and the entry into its ``execute`` are kept. *Effect and
  quality*: for each execution whether the predicted effect was observed,
  and whether the episode met the quality criteria, counted apart from the
  execution; what the records do not hold is ``unknown``. A step the
  records cannot settle is ``undetermined`` and is counted nowhere. The
  functions an entry names are entered by the planner's search as well, in
  an episode that never executes the entry: such an entry is told as one
  under no step, and is no execution of the skill.

A known cost of the term, told with it: at every new task each earlier
decision is open again, so the list a Curator answers grows with the
number of local skills of the campaign.

Version 0.57.0 (2026-12-14) is about that cost. The user, 2026-12-14:
"Please implement and validate the selective-review policy described in
`docs/research/curator-selective-reconsideration.md`. ... Give the Curator
a compact summary of new executions and a searchable archive of earlier
decisions, including the reasons for those decisions. Ask it to actively
look for a reusable operation, state check, or planner-selectable action
that the current library does not yet express. A single observed
execution, a concrete clue from another task, and a feasible check that
could disprove the connection are enough to justify a first look. When the
budget permits, give a plausible new hypothesis that first look. Keep the
existing verification standard for admitting anything to the library. Let
the Curator choose the hypothesis and records itself. Keep candidate
names, task pairs, and previous outcomes out of its instructions. Zero
nominations is a valid result." A cycle that does not name the new term
is told and checked as it was under 0.56.0.

- **Which earlier decisions a Curator looks at again is its own choice,
  by a fixed rule** (``selective_review``, which goes with
  ``evidence_across_tasks``; :mod:`friday_agent.selective_review`). What a
  session must answer is what it was before 0.56.0: a skill no decision is
  about, and a skill whose own runs since its decision show another ending
  or a revised part. A decision that only another task's execution speaks
  to awaits nothing (:func:`friday_agent.learning_cycle.local_skills`,
  ``selective``).
- **What is new is told once, and the earlier decisions are an archive**
  (:func:`friday_agent.selective_review.write`): ``local_skills.md`` holds
  the skills that await a decision; ``decisions/index.md`` one line for
  each decision on record and ``decisions/<task>.md`` each in full, with
  its reason and where its code is, by lines; ``decisions/sizes.md`` what
  there is to read, as an estimate of tokens.
- **The session raises questions and looks by the rule the task tells**
  (``reconsideration`` of the hand-over): a question ties earlier
  decisions to an execution they were not made on and names two findings
  that lead to different dispositions; high priority before low, then a
  purpose that has had no look, then the least additional reading; a look
  is started while its reading fits what is left after 600,000 tokens are
  kept for the hand-over. A session has file tools only, so it applies the
  rule itself. The launcher keeps ``balance.md`` in its workspace while it
  runs (:func:`friday_agent.roles.balance_text`), and the host reads
  afterwards how the looks went (:func:`friday_agent.selective_review.account`,
  the step ``reconsideration_recorded``): it counts, and refuses nothing
  of the order.
- **A decision is given again only by a completed look that cites an
  execution new to it** (:func:`friday_agent.selective_review.refusals`,
  :func:`friday_agent.learning_cycle.considered_refusals`, ``optional``).
  One that no look names stands as it is and is in the archive again next
  time. What a decision is made on of the other tasks grows by what its
  look cited, and by nothing that was only shown
  (:func:`friday_agent.selective_review.given_again`). In a session after
  the first of a round, the decisions the first hand-over looked at again
  await a decision like the others.

Version 0.58.0 (2026-12-14) follows the blind validation of 0.57.0, in
which the one hand-over was refused by two rules of form that existed
before and no session corrected it. The user, 2026-12-14: "Let the Curator
submit conclusions the evidence supports. ... A reference to an existing
component should count as reuse of that component, and a newly proposed
planner-selectable skill should still meet the existing verification
standard. ... One observed execution, a concrete clue from another task,
and a feasible check that could disprove the connection should be enough
to open an investigation. Keep the Curator free to choose its own
hypotheses, including reusable operations, state checks, and
planner-selectable actions. Zero nominations is a valid outcome. ...
Please ensure the cited evidence bears on the decision and distinguish a
supported rejection from an unresolved hypothesis. Relevant code or
archived traces from both tasks can be sufficient. A worthwhile unresolved
question should be recoverable by a later Curator. Consider making
declared preconditions as easy to find in the archive index as predicted
effects." Three terms, each a switch a sequence carries to every cycle it
registers; a cycle that names none of them is told and checked as it was
under 0.57.0. How a question is opened, which question is looked at next
and what it takes for an entry to be verified are what they were.

- **A sequence carries** ``function_scopes`` **to its cycles**
  (:data:`friday_agent.sequence.SEQUENCE_ADDENDUM_TERMS`). The term is of
  0.42.3: a claim of scope may be about a function of the library, read
  from the record of calls for whether the same code ran. It was a term of
  a cycle alone, which no campaign registers, so a Curator whose look
  reassessed a function was refused the claim of scope the look supported.
- **A comparison may name what the library holds already**
  (``shared_already``, which goes with ``whole_skills``;
  :func:`friday_agent.skill_account.refusals`). A comparison of two tasks'
  skills that decides ``smaller_part`` named a candidate of its own
  hand-over. With the term it may name instead a component the published
  library and the handed package both hold, by the ID of the frontier or
  by its name, that is no complete skill. Nothing is put forward for it.
  The host keeps the comparison with what its record of calls shows of
  that component for each of the two skills
  (:func:`friday_agent.skill_account.held_record`): component reuse, told
  as ``observed_in_both``, ``observed_in_one`` or ``not_observed``, and as
  unknown where a skill has no record of calls. Direct planner reuse is
  read from the records of the runs alone, as before
  (:mod:`friday_agent.reuse_account`), and a complete skill that is put
  forward is a candidate of the hand-over, verified as before.
- **A look settles a question on what it read of every skill the question
  concerns** (``look_evidence``, which goes with ``selective_review`` and
  ``function_scopes``; :mod:`friday_agent.look_evidence`). A question names
  the skill whose execution it is about (``action``), and the runs it is
  anchored in show the planner executing that skill; a run is new to a
  decision only when that skill was executed in it, where any run of the
  decision's own task had counted. A look that says ``holds`` or
  ``does_not_hold`` names in ``basis``, for the skill of the action and
  for the skill of each decision it names, lines of a function that
  skill's declaration names or a file of a run of its task in which it was
  executed; other code of the same task is nothing of the skill. A side
  that is not named is refused, and so is a side of which the sessions of
  the cycle were shown too little, where their streams are on record: of
  a function, less than half of its lines or fewer than three, and of the
  files of a run, nothing (:func:`friday_agent.look_evidence.refusals`,
  :func:`friday_agent.look_evidence.needed`). A run that is cited and was
  never opened covers no side: the archive of the earlier campaigns shows
  sessions citing most runs without opening them. What the lines mean
  stays the Curator's judgment.
- **A question no look settled is kept**
  (:func:`friday_agent.look_evidence.keep`; ``questions.json`` beside the
  versions of the library; the step ``questions_kept``). A look that says
  ``undetermined``, or was interrupted, says what would settle it
  (``needs``) and gives no decision again: the decisions it names stand
  with what they were made on, so the execution that raised the question
  stays new to them. Such a question, and one of high priority that had no
  look, is listed for every later session (``decisions/questions.md``, one
  line for a question, with what was found and what would settle it in the
  file of the task whose session raised it, so that the list grows by a
  line) and marked in the index beside the decisions it names; a later
  question takes it up by its key (``continues``), a look that settles it
  closes it, and ``withdrawn`` with a reason closes it without a look.
- **The conditions a declaration states are in the index**
  (:func:`friday_agent.selective_review.archive`, ``conditions``), beside
  the effects it predicts, in ``decisions/index.md`` and
  ``local_skills.md``. ``decisions/sizes.md`` lists the files at the top
  of the workspace one by one and counts a task's files together, with one
  file for each task, and the task says that the files at the top grow
  with every task and that a long one is searched before it is read whole.

The same version answers a question of capacity (the user, 2026-12-14: "We
are open to raising the limits. ... Define an early-warning threshold and
the action available to the operator while there is still time to act.").
What a session may use and how many sessions a task may open are copied
from the registration of a sequence into the registration of every cycle,
and nothing could change them once a sequence was registered.

- **An addendum of a sequence may raise them**
  (:data:`friday_agent.sequence.RAISE_TERM`,
  :func:`friday_agent.sequence.raise_refusals`,
  :func:`friday_agent.sequence.raised`): the allowance and the estimate of
  a kind of session, the wall clock of a role, the sessions a role may open
  in a task, the returns to the Curator. It raises and never lowers, names
  nothing of how much evidence a decision takes, and holds for the cycles
  registered after it and the choices of a next task after it; a cycle
  that is registered keeps its numbers. Several addenda may raise: each
  number is the largest one of them names. The operator's
  ``campaign forecast`` (``deploy/host/forecast.py``), which reads what a
  campaign used against these numbers, is no part of the framework.

Version 0.59.0 (2026-12-14) is about one service of the host. The user,
2026-12-14: "Contact-GraspNet is now available on this host ... please
reuse the running service and verify it through Friday's actual program
API with one non-evaluation point cloud. Confirm that generate_grasps
returns valid candidates and select_grasp can select one. Then remove the
stale unavailability notice for those two tools from the new campaign
configuration and check the generated Actor-facing api.md. Let each Actor
decide whether the tool applies to its task. Record availability at launch
and actual use during training so we can distinguish the two. Keep the
archived five-task experiment and the 0.58.0 blind Curator check on their
original tool configuration." Until now an episode built the public API
without a provider of grasp proposals, whatever ran on the host:
``generate_grasps`` answered that its backend is not configured, and every
campaign told its roles so (``tools_unavailable_on_this_host``, framework
0.32.0). An episode of a host that names no service is built, told and
recorded as under 0.58.0.

- **A host names the service, and an episode is given its provider**
  (:data:`friday_agent.libero_episode.GRASP_VARIABLE`,
  :func:`friday_agent.libero_episode.grasp_url_of`,
  :func:`friday_agent.libero_episode.real_grasps`,
  :func:`friday_agent.libero_episode.api_options`). The address has no
  default. With one, :func:`friday_agent.libero_episode.run_plan` builds
  ASPIRE's Contact-GraspNet client with its defaults and hands it to the
  public API under upstream's name of the backend
  (:data:`friday_agent.libero_episode.GRASP_BACKEND`); ``select_grasp`` is
  upstream's and asks nothing. Nothing of a task is in it: no object, no
  strategy, no number.
- **Availability and use are two records.** The address is among the
  ``services`` of the run's summary, and the episode is refused while the
  service is silent (``provider_does_not_answer:grasp``), like the other
  services: no episode of such a host runs without the tool. Every call is
  a row of the public record under the provider ``contact_graspnet``, as
  the calls of the other providers are, and counted in the summary's
  ``provider_calls``: a run without such a row did not use it.
- **Whether a program calls it is the Actor's.** No text of the framework
  says when a grasp proposal applies. What a role is told of the tools a
  host cannot answer is the campaign's registration, as before; the
  deployment registers a campaign only when that notice and the host's
  setting agree (``deploy/host/register.py``), and records the address
  with the host at registration.

Version 0.59.1 (2026-12-15) is an operational correction of one step of
the host: how the runs of the recheck of a revised candidate are launched
(framework 0.37.0; the one repair of a round, framework 0.50.0). No rule
of the cycle changes: what a role is given, what a hand-over may say, how
a run is judged and what enters the library are as under 0.59.0.

- **The defect.** The recheck runs the revised candidate, frozen apart,
  once from each case of the checks that came back. 0.37.0 planned every
  such run as the launcher's check of a frozen bundle. That check starts
  from a validation or a spare case and from no other
  (:func:`friday_agent.development.check_plan`), and the runs of a
  Curator's checks start from development cases: the first recheck of a
  campaign with real runs was refused by the launcher before anything
  ran, and its batch stopped with no run on record. The stand-ins of the
  acceptance do not go through the launcher and had not met it.
- **The correction** (:meth:`friday_agent.cycle_core.Core.recheck_how`).
  A run of the recheck is launched as the run it rechecks was: from a
  development case, a development episode of the arm that was frozen for
  the revised candidate, as the retest of a repaired copy has been since
  0.41.0; from any other case, the check it was. The arm, its label, the
  case and the bundle that is expected are what they were, and the bundle
  a run ran is compared with the frozen one when the run is taken.
- **A recheck that was planned before.** :meth:`friday_agent.cycle_core.Core.batch`
  gives the runs of such a recheck that did not run the form above, says
  so once in the record of the cycle (``recheck_launch_corrected``), and
  keeps the script that was written for them beside the new one. An arm
  frozen under 0.59.0 runs from the frozen copy of 0.59.0, as every
  frozen arm runs from the version its record names.

Version 0.59.2 (2026-12-18) changes how long the host takes and nothing
else. The user (2026-12-17): "make Friday computationally scalable to
LIBERO-90 and beyond, while preserving the experimental methodology,
evidence, and decision rules exactly." No rule of the cycle changes: what
a role is given, what a hand-over may say, how a run is judged, which
starts are eligible, what the identity of a piece of code is and what
enters the library are as under 0.59.1, and a step writes what it wrote
under 0.59.1.

- **What was slow.** By the fifteenth task of a sequence one preparation
  of a Curator's workspace took 13 minutes and one reading of a
  hand-over up to 36. Nearly all of it was the same reading done again:
  one step parsed one file of the library (220 KB) 26,790 times and took
  the identity of the code of its functions 4,591 times, because every
  question about a package read and parsed the package anew; and a
  reading of the eligible starts read the catalog of the cases of every
  cycle once more for every case of every cycle, so that the cost of one
  such question grew with the square of what was on record. And what a
  run shows of a function was read from the whole public record of the
  run once more for every function asked about: at the ninth task of
  the second campaign one reading of a hand-over read such records 611
  times, which was 73 of its 102 seconds once the rest was read once.
- **A file of a package is read once a process**
  (:mod:`friday_agent.read_once`, :mod:`friday_agent.library`). What is
  parsed of a file is kept by the digest of its bytes, and what follows
  for a package (its functions, the identity of each under each rule of
  identity and each set of bound names) by the digests of all its files.
  A package on disk is given again without reading it only while the
  size, the times and the inode of the directory and of every file in it
  are what they were, and only after a second reading at least a quarter
  of a second later found the same; a package that is refused is read
  again at every call. Nothing is kept between processes and nothing is
  written. ``FRIDAY_READ_ONCE=0`` reads everything anew, as 0.59.1 did;
  ``FRIDAY_READ_ONCE=check`` reads anew beside everything that is kept
  and stops at a difference (:class:`friday_agent.read_once.Stale`).
- **The rule of identity is the one it was.** The functions of 0.59.1
  stay in the module under the names ``_identity_anew``,
  ``_implementation_sha256_anew``, ``_package_functions_anew``,
  ``_function_sha256_anew``, ``_identifiers_in_anew``, ``_named_in_anew``
  and ``_may_take_anew``; what is reached by direct and indirect calls,
  by a name that is only mentioned, by the statements at the top of a
  file and by the constants a function reads is computed by the same
  steps over what was parsed once, and the order in which a package or
  an entry is refused is the same.
- **One reading of the catalog answers one question**
  (:meth:`friday_agent.cycle_five_host.Host.eligible_starts`,
  ``cases_marked``, ``starts_flags``, ``case_runs``,
  ``missing_evidence``). The state of the cycle is still read anew at
  every question, so an answer about quality that arrives while a
  hand-over is read is seen by the next question as before; the states
  of the cycles of the earlier tasks, which this cycle only reads, are
  read once a process (``earlier_cycles``), by the same rule as a
  package.
- **The record of a run is read once for all the functions asked about**
  (:func:`friday_agent.cycle_core.function_rows`,
  :meth:`friday_agent.cycle_core.Core.function_rows_of`). What a run
  shows of a function is told by
  :func:`friday_agent.skill_package.function_record`, which is as it
  was. Of a record it reads the rows of the planner's searches and of
  the origins of the calls, eight keys of each, and counts the steps of
  each tool call; that much of a record is kept for the length of the
  process, and it is given again only while the size, the times and the
  inode of the file are what they were when it was read. The answer for
  every function of the source that ran is the same from what is kept
  as from the whole record in each of the 502 runs the two campaigns
  had on record on 2026-12-17 (40,207 questions).
- **The name of a file below a workspace** is made once for the file
  (:func:`friday_agent.learning_cycle._below`, used where a workspace is
  closed and where it is searched for what must not be in it).

At the fifteenth task of the campaign of 2026-12-14 three steps were
replayed from copies of the same records with the sources of 0.59.1 and
with these, and wrote the same bytes: the preparation of a Curator's
workspace that took 797 seconds in the campaign took 870 and 186 in the
replay, the reading of its hand-over that took 380 took 418 and 15, and
the reading of the third hand-over of that round, which took 1,570, took
1,804 and 44. What still grows with the number of runs on record grows
in proportion to it: the digest of the evidence of each run and one
reading of its record for what it shows of the functions, the digests
of the files of a workspace and the search of them.

A new version has a new digest of its sources, as every version has: an
open campaign goes on under it by an addendum of its registrations, an
arm frozen before runs from the copy of the version it was frozen with,
and a run made under an earlier version is a run of another bundle where
the rule asks for the same one (``deploy/CAMPAIGN.md``, "When a campaign
goes on under a later version").

Version 0.59.3 (2026-12-18) changes how long an episode takes to record
and how long the host takes to prepare a workspace, and nothing else. The
user (2026-12-18): "This must remain a performance-only release." No rule
of the cycle changes, and nothing that is written does: the record of an
episode, the workspace of a role and the record of its hand-over are, byte
for byte, what 0.59.2 writes from the same input.

- **What was slow.** In the two campaigns of 2026-12-14 the row of a
  control step took 158 ms and 179 ms to write on the average of 440,493
  such rows, which was 72% and 75% of the time of their episodes: the
  four camera arrays of a step were compressed one after another. And the
  first preparation of a Curator's workspace in the seventeenth task
  (213,635 files, 16 GB, 220 runs on record) took 298 seconds under
  0.59.2: every file was read twice by one thread, the first time from a
  disk that gives one thread less than half of what it can give, and the
  public record of every run on record was parsed twice, one run after
  another.
- **The arrays of one row are compressed side by side**
  (:mod:`friday_agent.rows`). Each large array of a row is its own entry
  of the archive; a writer hands them to four threads of its own, each of
  which makes of one array the stream :mod:`zipfile` would have made of
  it, and the archive is written by :mod:`zipfile` as before, entry by
  entry in the order of the row. :meth:`RowWriter.write` returns when the
  archive and the line of the row are written, as before, and what an
  array cannot be written for is raised there, as before. Whatever stops
  the writing of a row (an interrupt of the terminal, a disk that is
  full) ends as it ended: what is raised, and what is left of the
  archive, is what 0.59.2 raised and left at that point; and it ends the
  threads with what they hold before it goes on, so that no thread reads
  an array of a row once ``write`` has returned or raised. A process
  finds once whether its interpreter writes such an archive as it writes
  any other (:func:`friday_agent.rows.side_by_side_agrees`); where it does
  not, and where a thread cannot be started, every archive is written as
  0.59.2 wrote it. So is a row whose arrays hold 64 MB or more together
  (a control step holds nine), and a row that is asked for while another
  is being written.
- **The files of a workspace are looked into by a few threads**
  (:func:`friday_agent.learning_cycle.leaks`). Before a session starts
  every file of its workspace is read twice, as it was: once to look for
  the texts the role may not see, and once more, when the workspace is
  closed, to list the file with its digest. The first reading is the one
  that waits for the disk, and it is now made by a few threads: every
  file is read whole, what is found is gathered in the order of the
  files, and a file that cannot be read raises what it raised. Nothing of
  that reading is kept. The closing
  (:func:`friday_agent.learning_cycle._close`) is the code of 0.59.2,
  untouched: it reads every file again and takes its digest of what it
  reads then, from memory now. ``_leaks_in_turn`` is the check of 0.59.2,
  left as it was to compare with and to fall back on.
- **The digests and the timelines of the runs are made by a few
  processes** (:mod:`friday_agent.side_by_side`,
  :func:`friday_agent.evidence.write_digests`,
  :func:`friday_agent.cycle_three.timelines`). Each is made of the public
  record of one run and of nothing else; the results are taken in the
  order of the runs, so the files are written in the order and with the
  bytes of 0.59.2, and what a record cannot be read for is raised where
  it was, by the same call made again in the process of the step. A
  process is given its run as bytes, and a result is taken only for the
  run that makes the very same bytes. There
  are such processes only inside the preparation of a Proposer's or a
  Curator's workspace; they are ended when it returns or raises (one
  that is still computing then is waited for five seconds and ended: it
  reads and computes, and what is lost with it is an answer nobody
  waits for), and a step that is killed takes them with it; where the
  processes cannot be made, or only some of them, those that were made
  are ended and the step makes its digests itself. Every other caller
  makes its digests one after another, as before.
- **An interrupt of the terminal ends a row and a step as it ended
  them.** 0.59.2 had neither threads nor processes, and an interrupt was
  raised where it came. The pools and the waits of the standard library
  take locks of their own in functions of Python, and an interrupt
  between two lines of those can leave a lock taken for good: the thread
  that was interrupted and one of its threads then wait for each other.
  So the threads of a writer, and those that read the files of a
  workspace, are dealt with by single calls of C (two queues of the C
  library and a lock for the end of each thread), between which an
  interrupt leaves nothing half done; and a step calls into its pool of
  processes, which is the standard library's, only while the interrupt
  is held back, to be raised when the call has returned (at once, a
  tenth of a second later at the most where the call waits for a result,
  or when the processes have been made or have ended). On an interrupt
  the threads are ended with what they have (what they are doing is
  waited for: the array or the file a thread is at; what they have not
  begun is not begun) before the interrupt goes on, and so are the
  processes; either ending is tried a second time where an interrupt
  stopped the first. No thread waits with a limit of time to find out
  that it is not needed: it ends when it is given the word to end, which
  is put before an ending begins, again for a thread that has not ended
  after five seconds, and by the interpreter itself where threads are
  let go of without having been ended.
- **What bounds it.** A writer uses four threads
  (``rows.RECORD_WORKERS``), a step of the host at most eight threads or
  eight processes (``side_by_side.WORKERS``), never more than the
  processors the process may run on. A writer holds one row at a time,
  and beside the caller's arrays at most a serialized and a compressed
  copy of a row of less than 64 MB; a step holds at most eight files of
  a workspace at a time, and one at a time of those of 32 MB or more,
  and what it found in each until all are read. ``FRIDAY_RECORD_WORKERS=0`` and
  ``FRIDAY_HOST_WORKERS=0`` in the environment of a process run the code
  of 0.59.2; they are for tests, because the launcher of a campaign gives
  a step an environment of its own.

The step that prepared that workspace was run again from a copy of the
records as they stood, each time with none of the files in memory: it
took about 275 seconds with the sources of 0.59.2 and less than half of
that with these, and wrote the same bytes, which but for the moments are
the bytes on record. Archives of thirty episodes of the two campaigns
were written again from their arrays, and each is byte for byte the
archive on record. The first reading of a workspace is now about as fast
as the disk gives the files, and both readings still read all of them:
what grows with the number of runs on record grows in proportion to it,
as under 0.59.2 (``friday_agent/README.md`` has the numbers, and what
was measured and left out of this version).

Like every version it has a new digest of its sources, and what the last
paragraph on 0.59.2 says of a campaign that goes on under a later version
holds for it.

Version 0.59.4 (2026-12-18) adds to what a session of the Curator is told
when it corrects a hand-over the host refused, in a cycle whose
registration holds a new term, and changes nothing else. The user
(2026-12-18): "The improvement should be limited to correction feedback
and recovery support." No check changes, and so no hand-over is taken
that was refused, and none refused that was taken. A registration
without the term (every one before this version) is read as before: a
workspace is prepared and a hand-over taken as 0.59.3 did, byte for
byte.

- **What went wrong.** In the twentieth task of the first campaign of
  2026-12-14 the host refused six hand-overs of the Curator in a row
  (sessions 0213 to 0218) and took the seventh; the six sessions that
  corrected them were charged 595,535 tokens. Two checks refused in
  turn. One asks that what a ``share_scope`` item of ``considered``
  names be a skill a claim of ``scopes`` is about; the other that the
  objects with ``scope_of`` among the ``notes`` of the package be the
  claims of ``scopes`` and no others. Each refusal told its own rule
  alone, and a session that corrects a hand-over is given that hand-over
  and its refusals and nothing of the ones before (framework 0.51.0):
  the task of each session was, byte for byte, the task of the session
  two before it, and each undid what the one before had done. In the
  fifteenth task of the second campaign the second of the two checks
  refused session 0170. The two did not take turns there; the hand-over
  that corrected it was refused by a later stage of the reading, because
  a hand-over is read in stages and a stage is made only when the one
  before it refused nothing.
- **The term ``correction_account``**
  (:mod:`friday_agent.correction_account`; a switch, ``true`` or left
  out; it goes with ``carry_forward`` and speaks of the Curator alone; an
  addendum may add it to an open sequence and to an open cycle). With it
  the task of a session that corrects a refused hand-over ends with one
  more section, made by rule from the role's own hand-overs and from the
  host's record of the correction. It has up to three parts (four since
  the user's second message of 2026-12-19, below), each there only when
  it has something to tell. *What the refusals read together*:
  where the two checks of the claims of scope refused, what the host
  read on both sides (how many claims, which objects stand on one side
  alone, which of them the published library holds word for word) and
  the rules of the two checks side by side. *What the checks that come
  next find*: when the form of a hand-over was refused, what the static
  checks of the next stage (:meth:`Curation.pilot_refusals`) refuse of
  the same files. *The hand-overs refused before*: from the second
  refused hand-over of a correction on, what each earlier one was
  refused for, oldest first, which files changed since the last, and
  which are again, byte for byte, what an earlier one held. A correction
  is the run of hand-overs of the Curator that the host refused one
  after another in one cycle, each made by the session that corrected
  the one before it; it ends when a hand-over is taken, and nothing of
  another correction, role, task or campaign is in it. Two files of the
  workspace differ for it and no others: the task, and
  ``decisions/sizes.md``, whose one row for the task tells the size the
  task now has.
- **What the host does not do.** It changes no file of a hand-over. The
  section names no skill to share, no decision to take and no file to
  change: it tells what stands in the files and what the checks ask. A
  hand-over is refused by the refusals that refused it and by no others:
  what is read ahead is made on copies, is kept apart
  (``correction-account/<session>.json`` of the cycle, a directory that
  holds nothing else and that no reader of a cycle's hand-overs reads)
  and decides nothing, and when the checks of the next stage cannot read
  a hand-over that was refused already, nothing is told of them. The refusals a session is given, the
  file the host keeps them in and their line of the record are what they
  were, word for word. A session that corrects only the cases of its
  checks (``starts_flagged``) is given what it was given, and so is
  every session that corrects nothing, and every Actor and Proposer.
- **What is on record.** Five lines of a cycle's record (six since the
  user's second message of 2026-12-19, below), each of which says one
  thing. ``correction_account_recorded`` when a hand-over is
  refused. ``correction_account_given`` when the session that corrects
  it is prepared and the section was added to its task, with the
  hand-overs it tells of, its parts, its size, its digest and the lines
  of the task it is; ``correction_account_not_given`` when the term held
  and nothing was added, with why. A session counts as one that was
  given the section by the line ``correction_account_given`` and by
  nothing else (:func:`correction_account.sessions_given`).
  ``correction_account_shown`` when the hand-over of such a session is
  read: whether a `Read` of its stream returned lines of the section
  (true, false, or not known where the session left no stream).
  ``correction_account_failed`` for whatever of this could not be made
  or read, with what went on without it. The record of the session's
  hand-over keeps the same under ``correction_account_told``, and the
  digest of the fixed texts. A cycle that is opened under the term has
  the term in its frozen harness (``harness.json``; the role, the form,
  the digest of the fixed texts, the bounds), and so another
  ``harness_sha256`` in its line ``cycle_opened`` than a cycle opened
  without it, whose harness and digest are what they were.
- **After the user's review of 2026-12-19** (the same version; it was
  given to no campaign before). *What is told is what was read.* The
  host reads a hand-over in stages, and the section says so where it
  tells of earlier hand-overs: a refusal that is not told again is not
  thereby made good. Where the claims of the published library were not
  set against the ``notes`` of a package (one that was itself refused)
  the section says that this was not read, and not that there are none.
  An object of ``notes`` and a claim of ``scopes`` are set value against
  value only where one of each is about a thing; with more of them only
  how many stand on each side is told, whatever order a hand-over lists
  them in. The rule the section tells says of a claim about a function
  of the package that is no shared skill what the host reads for it:
  whether that code ran, and nothing of what the function returned
  (:func:`learning_cycle.function_evidence_of`, which is what it was).
  *A bound.* Lines of one kind (the same but for the names between
  backticks) are told once with what the others name; every part stays
  within a number of characters of its own and the whole within 9,000
  (12,000 with the part added below), whatever the size of the library,
  and what is not shown is counted.
  *A record that stops nothing.* The host's record of a refused
  hand-over is written under another name and renamed, into a directory
  of its own; one that cannot be read, a section that cannot be made, a
  name that is no text a file can hold: each is told in the cycle's
  record, and the hand-over is refused, and the session that corrects it
  prepared, as without the term. *No file a registration counts is
  changed.* The first draft added the term to ``deploy/host/addendum.py``
  and ``deploy/host/register.py`` and a line to ``deploy/lib/campaign.sh``:
  three of the files every registration of both campaigns counts, in the
  one checkout both run from. They are what they were. An open campaign
  is given the term by its own registered tool of addenda, as it is,
  through ``deploy/operator/framework-switch/term.sh``; the tool of the
  switch (``fswitch.py``) reads, before it changes anything, whether the
  campaign holds a term the framework it would go on under does not
  know, and then changes nothing.
- **After the user's second message of 2026-12-19, on the claims of
  scope a version of the library loses** (the same version; it was given
  to no campaign before). *What was found.* A version is published with
  the ``notes`` its package was handed over with, and a hand-over that
  changes the package may hold among its ``notes`` only the claims its
  ``scopes`` makes (:func:`learning_cycle.scope_refusals`): a claim of
  scope the published library makes is in the next version only when
  the hand-over makes it again. No text a session is given says so. In
  the two campaigns as they stood on 2026-12-19 at 05:41 UTC, 88 claims
  were left out of the next version although that version kept the code
  they were about and said nothing else of it (56 in the first
  campaign, at five versions; 32 in the second, at one), each citing
  only records its session had been given; no session of either
  campaign was given anything of this version. The session of the
  user's test left out five of six the same way, and said why: for the
  form of its hand-over, not because the five no longer held.
  *What is added, under the same term.* For every hand-over that changes
  the package the host reads what it does with the claims the published
  library makes (:func:`correction_account.published_claims`): how many
  it makes again; of the others, which stand in ``notes`` alone, in
  ``scopes`` alone or in neither, and whether as they stand they are
  about the code the published version has and cite only records the
  session was given, about code the package changed, about an entry it
  no longer holds, or cite a record the session was not given. That is
  a sixth line of the cycle's record,
  ``correction_account_published_claims``, written for a hand-over that
  is taken as for one that is refused. Where a hand-over is refused and
  does not make every one of those claims again, the section its
  correcting session is given has a fourth part: those numbers, what
  the claims are about, what the earlier hand-overs of the correction
  did with the same claims, and the rule as the host applies it (a
  version is published with the ``notes`` handed over; the host adds
  none and carries none over; a claim that is made again is read like
  every claim of ``scopes``; no check asks for an item of ``entries``
  for one; a text of ``README.md`` is no claim; which to make again, to
  make in other words or to leave out is the session's to decide, and
  no check asks for any). *What is not done.* Nothing is copied into a
  package and no claim is made for a session; no check reads the new
  line; a claim made again on records of other code is refused by the
  check that always refused it
  (:func:`learning_cycle.scope_results`). A hand-over that is taken at
  once is told nothing, as before: its line of the record is all there
  is of it. The part stays within 1,800 characters and its rule, the
  whole section within 12,000. The host's record of a refused hand-over
  has the form 2; one of the form 1, which no campaign holds, is read
  as one that says nothing of this.

In the two campaigns as they stood on 2026-12-18 at 21:57 UTC (36
cycles, the last of each campaign still open) the host refused 44
hand-overs of the Curator in 31 corrections, and the 44 sessions that
corrected them were charged 8,004,934 tokens. Thirteen of the 44 were refused after another
of the same correction, and those are what this version is about.
Whether a session that is given the section needs fewer hand-overs is a
question for sessions of the model. The tests of this version ran none;
on 2026-12-19 the user approved one session off the campaigns, and
docs/research/curator-correction-account.md tells whether it was run and
what it did (``friday_agent/README.md`` has the figures, every text a session is
given, what was replayed from the records of the two campaigns, and
what was proposed and left out because it would change a rule).

Like every version it has a new digest of its sources, and what the last
paragraph on 0.59.2 says of a campaign that goes on under a later version
holds for it; a campaign that goes on under it is given nothing new
until a registration of it holds the term.

Version 0.59.5 (2026-12-20) corrects two measurements of the host's
evaluator of object effects, in a new version of that evaluator, and
changes nothing else. The user (2026-12-20): "The scope of 0.59.5 is
strictly measurement correction. [...] Do not modify Actor, Proposer or
Curator behavior, task selection, library admission, budgets,
information boundaries or training protocols." No rule, no reference
value and no requirement of the evaluation changes: fifteen degrees are
a tilt, two centimetres a displacement and a drop, a release settles for
a second, and a placed thing ends released, at rest and upright or flat,
as before. Evaluation versions 1 to 8 are what they were, byte for byte
over the records they were made of, and a registration that names
version 8 (every one before this version) is scored by version 8.

- **What went wrong, 1: the tilt.** Versions 2 to 8 read the tilt of a
  thing as the angle between its own z axis now and at the start. That
  is its tip only when its z axis stood upright. Six kinds of things of
  LIBERO-90 stand on their own y axis (alphabet soup, tomato sauce,
  ketchup, milk, orange juice, salad dressing). A can of soup turned a
  quarter about the vertical in the hand and set down upright (0.4
  degrees from where it stood) was read as toppled by 89 degrees and
  not upright at the end; and a fall of such a thing about its own z
  axis would have been read as no tilt at all.
- **What went wrong, 2: the drawer.** Versions 6 and 8 measure a thing
  that lies in a drawer in the drawer's frame while "the benchmark's
  goal holds", which stood for "the thing is inside". Of "put the
  chocolate pudding in the top drawer of the cabinet and close it" the
  goal holds only when the drawer has arrived. A pudding that rode
  151.9 mm with the drawer and moved 0.1 mm in it was measured in the
  world for all but the last 1.2 mm and read as displaced.
- **Evaluation version 9** (:func:`friday_agent.handling.score_handling_v9`,
  ``handling.v9.json``) is version 8 with both measurements corrected.
  The tilt is measured against gravity
  (:func:`friday_agent.disturbance.tilt_against_gravity`): the
  direction of the thing's own frame that pointed straight up at the
  reference pose is followed, and the tilt is its angle to the vertical
  now. It is the rule the tip of a release has had since version 8,
  used wherever a tilt is read. No table of kinds, no axis by name: a
  thing that stands on its z axis reads as before. And a thing is
  inside its registered carrier when the goal's own conjuncts ``in``
  of it hold, each conjunct read by the benchmark's own predicate from
  the simulator's states of the host's record
  (:mod:`friday_agent.goal_parts`, new): the benchmark's environment of
  the run is built on the CPU without a renderer, shown every recorded
  state as the benchmark judged it (the places of one simulation substep
  before, which is what its reward read; the joints as recorded), and
  asked. Before it is relied on the replay is checked against the
  record: the same model, the same layout of the seed, the thing where
  the record has it to within its own movement over the step, and the
  replayed goal the recorded reward at every step; a replay that
  differs at any step is not relied on and the thing is undecided
  (``inside_not_reproduced``). Everything else of the carrier is version 6's:
  a thing that slides in the drawer has moved by how far it slid, one
  that stays where it was while the drawer moves under it by as much
  as the drawer, and a thing outside the drawer is measured where it
  stands.
- **Both readings are kept.** A run scored by version 9 has version
  8's verdict over the same record beside it, each correction can be
  left out to tell what it changes by itself, and no file of an
  earlier version is touched. ``deploy/operator/rescore-0595`` reads
  the runs a campaign has on record again, offline and on the CPU,
  into a store of its own: a cutoff with digests, version 8 made again
  and compared byte for byte with the evaluation on record, then the
  four readings. ``docs/research/measurement-corrections-0.59.5.md``
  has what that found in the two campaigns of 2026-12-14.
- **The term ``evaluation_version_9``** (the user, 2026-12-20, after the
  offline reading: "adopt evaluation version 9 prospectively";
  :mod:`friday_agent.evaluation_term`). A term of the registration of a
  sequence alone, given once by an addendum between two tasks. Every
  cycle registered after it holds it in its own text, and names
  ``handling.v9.json`` as the evaluation its steps read
  (``scoring.evaluation_file``), with version 8 of the same record named
  beside it (``scoring.beside``). No addendum gives it to a task that is
  registered: a cycle is opened under the term or without it, and the
  evaluation it reads is fixed when it is registered. It is not taken
  back. No reference value, principle, criterion, limit or text of a
  role differs under it: a role is told the same words, answered by the
  corrected measurement.
- **Every scored run has both files.** The scoring step of a campaign
  (``python -m friday_agent.handling RUN PUBLIC --evaluation-version 8
  --placed FILE``, the command the entry point has always made) writes
  ``handling.v8.json`` as it did, byte for byte, and then
  ``handling.v9.json`` beside it, whole or not at all
  (:func:`friday_agent.handling.version_9_beside`). A failure of version
  9 leaves version 8 as it was written, the exit code what it was, a
  line on stderr and a record of its own
  (``handling.v9.not-written-<UTC>.json``): it is never answered by a
  file that looks like an evaluation.
- **One evaluator for one run.** A cycle reads its runs from the file
  its registration names and from no other
  (:meth:`friday_agent.cycle_core.Core.evaluation_of`). A run of a cycle
  under the term that has no ``handling.v9.json``, or one that is cut
  short, is of another version or leaves a correction out, is refused
  by its name, before anything of its batch is entered, and is scored
  again before it is read: version 8 of the run is read in its place
  by no step. The verdicts a cycle carries from the cycles of earlier
  tasks are the ones those cycles recorded, each with the cycle that
  gave it, as before; where a cycle under the term reads the
  evaluation of a run of an earlier task, it reads the file that
  task's cycle registered. And the registered rule by which a run on
  record is cited for the original side of a matched check
  (:mod:`friday_agent.cited_runs`, unchanged) compares the registered
  scoring of the two cycles, the evaluator among it: a run scored under
  version 8 is not cited by a cycle that reads version 9, and the
  original side is then run, so that both sides of a matched pair are
  read by one evaluator. A cycle without the term reads version 8 as
  every version before read it, whatever stands beside it.
- **What this version does not do.** It changes no run, verdict,
  registration, frozen program or library that is on record: the
  corrected readings of the runs made before the term are in the
  offline store and nowhere in a campaign. Whether a wine bottle
  on a rack, a ketchup bottle in a shallow drawer, a book in a caddy or
  a bowl in a bowl should count as placed when it ends more than
  fifteen degrees from how it stood is a question of method that the
  user left outside this version; those runs read as they did.

Like every version it has a new digest of its sources, and what the last
paragraph on 0.59.2 says of a campaign that goes on under a later version
holds for it; a campaign that goes on under it without the term is scored
and told as before, with ``handling.v9.json`` written beside every run.
A campaign that holds the term goes on under a framework that reads it:
0.59.4 refuses a cycle whose registration names version 9.

Version 0.60.0 (2026-12-20) adds an evaluation of the two quality
principles that is read from contacts, and the registered term under
which a campaign's cycles read it. The user's instructions of
2026-12-20: first, "whether we can faithfully operationalize the
original two quality principles across diverse manipulation tasks while
allowing the agent to discover appropriate placement strategies
independently"; then, "prepare it for formal integration into the
training loop ... so that the new evaluator can become the registered
primary evaluator for future training cycles", with "Do not deploy,
register or enable the new evaluator in either campaign yet." The
principles a role is told are version 2, word for word; versions 1 to 9
of the evaluation, their files and every registration that names one
read as they did.

* **What is scored is what the principles entail or a task states.**
  Versions 4 to 9 ask that a handled thing end as it started (upright,
  or flat for three kinds), which no public sentence says. The
  evaluation read from contacts asks of a placed thing that the goal
  holds and keeps holding, that the robot has let go and is not what
  holds it up, that it stays where it was left and that its destination
  bears it; and an orientation only where a task states one publicly.
* **The evidence is the simulator's states of the host's record, put
  back into the benchmark's scene on the CPU** (``contact_evidence``,
  ``contact_evidence_v2``): who touches what at every step, whether the
  two fingers squeeze a thing and in which sense, what holds each thing
  up, and the scene simulated on from the last state with the robot
  taken away.
* **Two versions, each frozen before the records of the campaigns were
  read by it.** Version 10 (``handling_contact``,
  ``docs/research/quality-evaluation-0.60.0.md``) is the first: it is
  kept as it was frozen and is read by no cycle. Version 11
  (``handling_contact_v11``,
  ``docs/research/quality-evaluation-0.60.0-v11.md``) refines three
  things of it: a grasp has a sense (a pinch, or a grasp from inside
  held by outward pressure) and is let go by the motion that relieves
  it; a squeeze that ends without such a motion is a loss and has no
  time to settle, while a lapse with the thing in its place in the hand
  is no end; and a placement is asked over five horizons beside the one
  that decides, with every measure told with its share of the reference
  it was compared with. No registered reference is changed.
* **Readings computed beside the primary one decide nothing**: without
  the rule of the tip of a release (D79, the second registered
  reading), with the orientation requirement of version 8 kept, and
  with open vessels asked to keep their opening up.
* **The scoring of a run writes version 11 beside versions 8 and 9**
  (``scoring_v11``). The registered scoring command is unchanged; after
  ``handling.v8.json`` and ``handling.v9.json`` it leaves
  ``contact_evidence.v2.npz`` and ``handling.v11.json`` in the run's
  host-only folder, made by a process of its own with a limit of time,
  so that nothing of version 11 can change or delay the two files
  before it. No cycle reads the new files unless its registration says
  so.
* **The term ``evaluation_version_11``** (``evaluation_term``) is a term
  of a sequence's registration alone, given once by one addendum
  between two tasks and never taken back, exactly as the term of
  version 9 is. A cycle registered after it names
  ``handling.v11.json`` as the file its steps read and versions 9 and 8
  beside it; ``cycle_core`` then reads version 11 wherever a cycle
  reads an evaluation: what a role is told of each principle, the
  judgement of the Actor's stage, the signs of a counterexample, the
  Curator's checks and the outcome of the task. One run is read by one
  evaluator: a run of an earlier cycle by the evaluation that cycle
  registered, the verdicts of earlier cycles as they were recorded, and
  the two sides of a check by the evaluation of the cycle that checks
  (a run scored under other registered rules is not cited). A run
  without a whole evaluation of version 11 is refused by its name and
  no other version is read in its place.

``deploy/operator/quality-eval`` holds the controls, the tools that read
a campaign's runs again into a store of their own, and the checks of the
scoring step and of the cycles' decisions on the records;
``deploy/operator/framework-switch/README-0.60.0.md`` says how a
campaign would adopt the version and the term. Nothing of the Actor, the
Proposer, the Curator, the planner, admission, a budget, a limit or the
choice of tasks is changed, and no file a registration of a running
campaign counts. No campaign names these sources and no registration
holds the term: both wait for the user's review.

The measurement corrections of 0.59.5 (evaluation version 9) are joined
with it here as that version was released: a campaign that holds the
term ``evaluation_version_9`` goes on under these sources as under
0.59.5, and the tests of that term pass as they are but for one line
that counted the terms of a sequence. The evaluation read from contacts
reads nothing of version 9. It takes five names of ``handling`` and
three of ``disturbance``, each of which 0.59.5 left as it was, and it
corrects the two measurements by its own means: a tilt is the turn of
the direction of gravity as the thing sees it, whichever of its axes
stands up, and a carried thing is measured in the frame of what bears
it, a closing drawer among them.

"""

FRAMEWORK_VERSION = "1.0.1rc1"

__all__ = ["FRAMEWORK_VERSION"]
