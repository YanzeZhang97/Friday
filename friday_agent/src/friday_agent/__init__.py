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
"""

FRAMEWORK_VERSION = "0.10.0"

__all__ = ["FRAMEWORK_VERSION"]
