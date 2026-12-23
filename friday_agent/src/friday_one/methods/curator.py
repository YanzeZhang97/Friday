"""The options of track C (`curator.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`."""

from __future__ import annotations

from friday_one.methods import Option

# How the tokens in the costs below were counted.
MEASURED = "what a session reads was counted in characters on the tree and on the stand-ins' items and divided by four; no session was run"

OPTIONS: list[Option] = [
    Option(
        name="curator.third_run",
        default=False,
        changes="conditions",
        summary=("A start of a gate, an adoption or a regression that two runs of the copy left open (no valid run; or one run that did not meet and "
                 "one that met) is run a third time: met, it reads preserved; not met, it stays unresolved and is never counted as lost. Off (1.0): a "
                 "start has at most two runs."),
        objectives=(2, 3),
        costs=("at most one more episode for each start two runs left open, from the round's own episodes (no allowance is raised): about 0.1 "
               "episode a start at a success rate of 0.9 per run, 0.05 at 0.95. It relaxes the standard for an unreliable copy as curator.rerun open "
               "does, and is proposed by nobody for the same reason. Probability that a gate repeated until it decides verifies a copy, by the "
               "share of its runs that meet, off / on: 95 %: 0.98 / 0.98; 90 %: 0.91 / 0.94; 80 %: 0.60 / 0.76; 50 %: 0.02 / 0.08 (derived by "
               "enumeration, not measured on episodes). It stays stricter than the gate of 1.0 as it ran, which passed over such a start (0.78 at 80 %)"),
    ),
    Option(
        name="curator.confirmation_floor",
        default=0,
        changes="method",
        also_changes=("conditions",),
        summary=("The held-back starts a gate needs. 0 (1.0): a task whose frozen original met from one gate start is gated on that start alone, "
                 "with none held back. 1: such a task is not gated, and no episode of a copy is spent on it."),
        allowed=(0, 1),
        objectives=(3,),
        costs="none: it takes away a gate 1.0 would run",
        recommended=1,
    ),
    Option(
        name="curator.unresolved_tasks",
        default="closed",
        changes="method",
        summary=("What the Curator may read of a task that ended without an accepted program. closed (as 1.0 ran): its units, runs and sources are "
                 "not offered; a run whose name is known is read, and a unit of it can be disposed of or anchor a hypothesis. read: its last "
                 "submitted program (the program of its last valid formal run) stands in for reading, comparing and citing, marked as not accepted. "
                 "Under both, nothing is lifted from such a task and no copy is made of it: the gate needs an original that met."),
        allowed=("closed", "read"),
        objectives=(2, 3),
        costs="no episode; the tokens of what a session chooses to read of such a task",
        recommended="read",
    ),
    Option(
        name="curator.skill_form",
        default="closed",
        allowed=("closed", "ports"),
        changes="method",
        objectives=(2, 3),
        summary=("What a shared skill is. closed (1.0): it reads and predicts facts under the names its source task gave them, and a task takes it as it is. "
                 "ports: a skill is lifted as a schema (friday_agent.skill_instance): a task that takes it says which of its own facts each port is and may set "
                 "a parameter, and the Actor's page on the declaration says how. The option acts where a skill is lifted and where a page is written; a run "
                 "reads none of it: the wiring is an entry of the frozen declaration."),
        costs=("no episode; about 200 tokens (849 characters) in the task text of each conversation of the Actor, and about 310 tokens (1,226 characters) once in a "
               "session of the Curator. Proposed as an arm of its own, and only together with curator.replay told: where a condition held at every "
               "recorded reading the records cannot tell two checks apart, and the replay is what says so before an episode. Whether an Actor takes a "
               "schema is not measured"),
        recommended="ports",
    ),
    Option(
        name="curator.similarity",
        default="tokens",
        changes="method",
        summary=("What `similar_code` and `compare` read. tokens (1.0): the share of tokens two sources have in common, aligned statements, and the constants "
                 "and names of either side. structure: their syntax trees: the share one piece of code standing for both would keep, what a caller would have to "
                 "supply for it to be either, by kind (facts, numbers, words, other values, procedures, names), and the statements only one side has; for a skill "
                 "also those of its functions that are elsewhere in the same form. `lib_overlaps` reads the trees whatever this says. Two bounds of structure are chosen and rest on no "
                 "stated rule: a unit is listed from a share of 0.7 on where the session names none, and two functions of two pieces are taken for one another from 0.5 on."),
        allowed=("tokens", "structure"),
        objectives=(3,),
        costs="no episode and no session; processor time of the Host, more for a skill named than for a function (measured on archived programs)",
        recommended="structure",
    ),
    Option(
        name="curator.library_use",
        default="recorded",
        allowed=("recorded", "shown"),
        changes="method",
        objectives=(3,),
        summary=("What the Curator is told of what tasks' programs did with an entry (friday_one.library_use: read by the Host from their code, their runs and the "
                 "Actor's calls, in every campaign). recorded: nothing; it is in the store and in the report. shown: `show` of an entry has the field `library_use`: "
                 "which programs hold code alike it, the parts in which each differs and the runs in which such a part ran, and which did not take it, with how its "
                 "conditions read on the facts those programs' runs observed. Beside curator.candidates listed or ranked, a listed function whose code in the task "
                 "just finished is like an entry has the same record of the two, and rule 15 of the Curator's text says so. Code is alike from the bounds of curator.similarity "
                 "structure on, 0.7, and 0.5 for an entry whose source the Actor opened; both are chosen."),
        costs=("no episode and no session; a longer answer of `show` for an entry with such a record (its length was measured on an archive of an earlier framework), none for another. "
               "Beside a list: about 85 tokens (346 characters) once a session, and a longer line for a listed function with such a unit at each reading of the worklist (measured on "
               "the same archive); no session was run"),
        recommended="shown",
    ),
    Option(
        name="curator.replay",
        default="off",
        changes="method",
        also_changes=("conditions",),
        summary=("Whether the Host evaluates the planner's side of a copy (the conditions, predictions and candidates of its skills, its goal check and "
                 "its search) on the facts the task's own runs recorded, beside the original's, and tells the Curator where the two read alike. off "
                 "(1.0): nothing is evaluated before a gate's episodes. told: the answers of `lift`, `edit_entry`, `adapt` and `run_gate` carry the "
                 "counts and the first differences, and a required condition that fails wherever the original's held is a static finding of the gate "
                 "(G1), which stops it before an episode. It is no evidence: no row is written and no label rests on it."),
        allowed=("off", "told"),
        objectives=(1, 2),
        costs=("no episode, no service, no model turn of its own. CPU of the Host to link each copy and to compare it (measured on archived programs, at the lowest "
               "priority); a comparison is given up after 90 s of waiting. An edit compares every copy of its entry. Some text in each answer that carries it "
               "(estimated on a recorded store)"),
        recommended="told",
    ),
    Option(
        name="curator.rerun",
        default="all",
        changes="conditions",
        summary=("What a further gate or regression of the same version runs after one that ended insufficient. all (1.0): every start again, as a new "
                 "experiment. open: the experiment goes on: its registered starts and its settled readings stand, and only the starts that settled "
                 "nothing are run again (the same version, copy, start, evaluator and environment; the held-back starts stay hidden). This relaxes the "
                 "standard for an unreliable copy, since settled starts are not put at risk again. Probability that a gate repeated until it decides verifies "
                 "a copy, by the share of its runs that meet, all / open: 95 %: 0.98 / 0.98; 80 %: 0.60 / 0.75; 50 %: 0.02 / 0.09 (derived). unread: the "
                 "experiment goes on only while no start it left unsettled holds a valid run: a start nothing was read from (no valid run, or no "
                 "episode left for it) is run alone, and a start whose valid runs settled nothing makes the further gate a new experiment, as "
                 "under all. Under unread a gate reads what one uninterrupted experiment would have read: no reading is drawn a second time, and the "
                 "probabilities are those of all."),
        allowed=("all", "open", "unread"),
        objectives=(3,),
        costs=("none: it spares episodes, at most 11 of the 12 pairs of a repeated regression, and their time (derived from the rule, not measured). open is "
               "not proposed: a cost alone is no ground for a relaxed standard. unread relaxes nothing: on a bench without faults it changes only the probability of no outcome, "
               "and with faults it takes away only what each fault adds to the strictness of a gate under all (derived, not measured)"),
        recommended="unread",
    ),
    Option(
        name="curator.disabled_run",
        default="each_version",
        changes="conditions",
        summary=("The run of a gate with the entry disabled. each_version (1.0): every version of an entry has its own. on_record: an earlier gate's run "
                 "stands, whatever it gave, where the copy, the start and all the code that can still run with the entry disabled are the same. A disabled function is its "
                 "parameters and one constant answer: two versions of it are the same program too where only its parameters differ and every call of it, written out in the copy "
                 "and the library, fits both lists of parameters, whose defaults are literals. A function used as a value, a call that fits one list only, another "
                 "answer, or other code that can run: the run is made. on_record also covers the Host's run after a later task, that task's own program with "
                 "an earlier version of the entry disabled: it stands for a repaired version too, where the two disabled entries are the same program. Under each_version the Host makes "
                 "that run again for the repaired version, one episode a program."),
        allowed=("each_version", "on_record"),
        objectives=(3,),
        costs="none: it spares one episode a repaired version, and one for each later task's program that relied on the version before, and their time (derived, not measured)",
        recommended="on_record",
    ),
    Option(
        name="curator.disabled_value",
        default="declared",
        changes="method",
        also_changes=("conditions",),
        summary=("What an entry that is a function returns in a run the Host makes with the entry disabled: a gate's, a regression's, and the one after a later task. "
                 "declared (1.0): the first not-ok value declared with the code of its version, by an edit or a repair; where the code declares none, the call raises "
                 "an error, whatever the entry's documentation says. documented: where the code declares none, the first not-ok value of the documentation (`document`), "
                 "and an error only where that has none either. A version then keeps the form it had in its first such run that stands (one of a failed gate does not): what is "
                 "documented afterwards counts for the next version. Under either value a repaired version whose form is another than that of the version before it owes a run of its own; "
                 "in a library carried from a campaign under the other value, the form of the version before is the one its runs on record had. "
                 "Only under documented does the answer of `document` say that the values come too late for the version, and that of an edit or a repair that values given with the "
                 "code of a version on file are not taken. The values decide differently in both directions. Under documented an entry whose not-ok value came through `document` "
                 "alone can be admitted where 1.0 refused it: a check that raises reads unknown, which excludes nothing, so under declared a copy that rests on the check can meet with "
                 "the entry disabled, and its gate fails. And under documented an entry whose programs fall back on that value is refused where 1.0 admitted it: under declared the "
                 "error ends the program, which does not meet; under documented the program falls back and can meet without the entry, so its gate fails, or a later "
                 "task does not count for its verification."),
        allowed=("declared", "documented"),
        objectives=(3,),
        costs=("no episode in a first gate, which makes the run under both values; where the documentation gave the repaired version another value than the one before it returned, "
               "one episode more for each task's copy a regression preserved and, beside curator.disabled_run: on_record, one for each later task's program that relied on the version before, "
               "whose run is then made again as under each_version (derived from the rule; not measured: how often it happens). A sentence in the answers of `document`, of an "
               "edit and of a repair that say the values come too late or are not taken"),
    ),
    Option(
        name="curator.disabled_undetermined",
        default="not_met",
        changes="method",
        also_changes=("conditions",),
        summary=("What a gate's own run with the entry disabled shows where the evaluation leaves it undetermined: the run is valid, was not said to have failed the task, and no "
                 "principle is violated, and one that a gate needs is open. not_met (1.0): it counts as a run that did not meet, which is what the gate asks to see, so the open "
                 "evaluation works in the entry's favour. no_outcome: it shows nothing, as in the run with the entry disabled of a later task's program, which is read so under either "
                 "value. It is run once more from the same start, and where that settles nothing either the gate is told as one without a valid run with the entry disabled is in 1.0: "
                 "insufficient (sensitivity_invalid), with no outcome. The copy is not confirmed, no version is published, no attempt is used, and the gate can be run again. The same "
                 "holds of the run a regression makes of a repaired entry (insufficient: control_owed): the repaired version stays a draft. The Host runs that regression again at the "
                 "start of a later round only while the entry has no published version and no gate of it failed; where an earlier version is published, it does not. no_outcome never "
                 "lets a gate pass that not_met does not."),
        allowed=("not_met", "no_outcome"),
        objectives=(3,),
        costs="one episode more for each such run left undetermined, and the episodes of a gate or a regression that is run again because of it (not measured: how often it happens)",
        recommended="no_outcome",
    ),
    Option(
        name="curator.failure_cause",
        default="run",
        changes="method",
        summary=("Where the Curator reads why a copy lost a working start. run (1.0): the answer of run_gate gives the reading of the start (lost, entry_not_entered), and "
                 "what ended the run, an exception among it, is shown by `run` when it is asked of that run. told: the answer holds it too, under `causes` of the copy, "
                 "with the values `run` shows, from the same function: how the run ended where it did not simply return, and the first step whose execution was not done. "
                 "Runs of one cause are told once with their names, at most three causes a copy, no text of more than 600 characters. Nothing of a held-back start, and "
                 "nothing in the answer of final."),
        allowed=("run", "told"),
        objectives=(3,),
        costs="a few hundred tokens in the answer of a gate a copy failed; it may spare the calls of `run` in which the same is looked up",
        recommended="told",
    ),
    Option(
        name="curator.gate_end",
        default="all",
        changes="method",
        also_changes=("conditions",),
        summary=("What a gate does not run once a start, or the source copy, has decided. all (1.0): every start of every phase of every copy is run. source_failed: the source copy "
                 "goes first, and where its working phase or its held-back starts failed, those of the other copies are not started; no run of another copy counts while the source copy of "
                 "that version has not passed, and they are gated with the version whose source copy passes. raised: and a working phase ends at a failed start whose valid runs, two at "
                 "least, raised the same exception after the same number of control steps; a held-back phase does not, since that starts of it were not run would tell the Curator why "
                 "the one before them failed. failed: and a phase ends at its first failed start, a held-back one too; what the Curator is told of that phase then says one thing of the held-back starts that 1.0 "
                 "keeps from it: how many of them came before the failed one; never which start it was or why. That is a reason not to register failed. A failed start decides its phase, so the "
                 "verdict, the outcome and the count of repairs are those of all; the repeat of a run that did not meet is made under every value, and no phase ends at a start that is "
                 "open or insufficient. "
                 "What raised sees: an exception that ended the program, its observation or its conclusion, which the record holds in a field the program cannot write. It does not see "
                 "an exception in a step of a planner's program: where execute raised, the record says so in the text that otherwise holds the program's own words, and a program "
                 "that catches its exceptions reports a failed step; such a failure ends no phase early under raised, only under failed. "
                 "What it changes besides: a start that was not run is untested and marked on the experiment (readings.ended_early), so the lost starts of an ended phase are at least "
                 "those counted, and there are fewer conflicts than under all. A held-back start that was not run is not spent, so a repaired version may be confirmed on other "
                 "starts than under all. The runs of copies that are not started leave no rows: the label of a utility entry, which counts every task and run it was entered in, those of "
                 "a version whose source copy failed among them, reads fewer tasks and runs than under all. raised and failed need curator.failure_cause: told."),
        allowed=("all", "source_failed", "raised", "failed"),
        objectives=(3,),
        costs="none: it spares episodes of gates that failed. Under raised and failed the Curator is not told how the starts after the deciding one went",
        recommended="raised",
    ),
    Option(
        name="curator.credit",
        default="root",
        changes="method",
        also_changes=("conditions",),
        summary=("What a run of a copy is counted for. root (1.0): a run counts for an entry when the entry's function was entered. exercised: an experiment in whose counted runs the "
                 "entry issued no tool call, while a run of another experiment of the same version did, only answered a call. It keeps its outcome, and a source copy that passed still "
                 "publishes; its task is not one of the two tasks a component is verified in, and its steps are not among those the label counts, unless another passed experiment "
                 "there acted. The same holds of a later task's own program, by the runs its control with the entry disabled was made for. An entry that issues no tool call in any "
                 "experiment, a pure computation, is counted as under root, and so is a run whose record does not say. The label of a verified component adds in how many of its "
                 "tasks the entry acted and how many of its functions ran in each; which functions, and which tools, is on the record of each run (readings.run_facts), under every value. "
                 "The rule is written on each experiment and read there, so a campaign on record keeps its own. It never makes a state stronger: a component verified under exercised is "
                 "verified under root, and the numbers of verified components under the two values are not the same measure. Skills are not touched. "
                 "What it does not tell: an entry that reaches its aim without a tool call by design is read as one that only answers, where another experiment of the version acts."),
        allowed=("root", "exercised"),
        objectives=(2, 3),
        costs="no episode. A component whose source copy only answers needs a passed copy in which it acts in the source task, or a third task",
        recommended="exercised",
    ),
    Option(
        name="curator.call_check",
        default="off",
        changes="method",
        summary=("Whether the Host reads, before a copy runs, that its calls of the entry can fit the entry's definition. off (1.0): a copy whose names resolve is run. "
                 "proven: a copy in which every use of the entry's function is a call whose arguments cannot be bound to its parameters is not run. Such a call raises "
                 "before the function is entered, and a gate counts only runs in which it was entered, so no run of the copy could pass. The Curator is told each call, the "
                 "definition and what is missing or surplus, in the answer of the edit or the copy that brings it about and again at the gate, a try or a question; no episode and no repair is used, "
                 "and the record says that nothing ran. Where that is not proven the copy runs "
                 "as under off, and a call that cannot fit is told beside its readings. curator.replay does not find such a call where only execute reaches it: the replay reads the "
                 "planner's side of a copy and executes nothing. The check says nothing of a call that fits (its values, the form of what comes back, a branch that only answers "
                 "an old call), and a copy that does not use the entry at all runs. "
                 "Beside the method, proven moves an allowance: an entry that 1.0 would have rejected after an interface failure and one later failure of execution can be repaired once "
                 "more; no entry is admitted on less evidence."),
        also_changes=("conditions",),
        allowed=("off", "proven"),
        objectives=(3,),
        costs="no episode; a little processor time of the Host a copy. It spares the episodes of the copies of a call that holds such a copy (the runs of the original are made in a later gate)",
        recommended="proven",
    ),
    Option(
        name="curator.source_copy",
        default="mechanical",
        changes="method",
        also_changes=("conditions",),
        summary=("Which copy of its source program carries the source gate of a version. mechanical (1.0): the Host's own copy, the original program with the lifted code taken out and its calls "
                 "sent to the entry. adapted_when_shut: where the Host has proven that no call of that copy can enter the version (curator.call_check: proven, without which a campaign "
                 "with this value is refused), run_gate takes as `source` a copy of the same task that the Curator wrote. It is refused, with nothing run or spent, where the own copy can enter; "
                 "where its patch changes a statement, the declaration or a file beside the code the entry takes over; where a use of the entry in it is not a call shown to fit; and where "
                 "what it adds can reach a tool that moves the robot without passing through the entry. The gate is the same: the Host's starts, the repeat, the run with the entry disabled, "
                 "the held-back starts, the attempts and the publication. Each counted run is read for who moved the robot: one in which the patch did, or in which the entry moved nothing "
                 "where the code it took over had, is no passed start. A start lost in a run whose program ended by an exception fails the gate and is not laid to the entry in the ledger, since "
                 "the record does not say in which function it was raised; nor is any lost held-back start, since the counters of the ledger would tell the Curator which way it was lost, "
                 "and `final` names no cause of a failure for such a copy. "
                 "What it does not show: that the entry answers the call of the unit it was lifted from. The label of the version says so wherever it goes, the record of the experiment too, and "
                 "the own copy is on record as not run. The label says it of a version repaired from such a one as well, until a gate of its own passes. "
                 "Where the check keeps the own copy from running, its answer names `source` beside the two things it names under mechanical. "
                 "Where the own copy can enter, nothing differs from mechanical but the texts. The code that says the entry takes a unit over is the Curator's word (`replaces`, a disposition, "
                 "an anchor): the Host checks that the patch keeps to it."),
        allowed=("mechanical", "adapted_when_shut"),
        objectives=(3,),
        costs="no episode of its own: a gate of the adapted copy takes what the gate of the own copy would have taken. Not measured: how often a round uses it",
        recommended=None,
    ),
    Option(
        name="curator.skill_episodes",
        default="round",
        changes="conditions",
        summary=("Episodes for a skill that waits for its second task. round (1.0): the round's episodes go to the gates in the order they come. reserve: "
                 "while a provisional skill has a copy in a second task, one gate with its originals on file (7 episodes with 3 working and 3 held-back "
                 "starts) is kept out of the reach of the source gates of components in each round. allowance: the gates of a skill that has a copy in a "
                 "second task may go beyond the round's own episodes once those are spent, by at most 26 episodes in each block of 5 tasks (what a "
                 "block leaves lapses); every such episode is counted in the round's record."),
        allowed=("round", "reserve", "allowance"),
        objectives=(3,),
        costs=("reserve: no episode is added, and a component's gate may wait a round. allowance: at most 5.2 more episodes a task on average, and their time "
               "(projected from its cap, not measured)"),
        recommended="reserve",
    ),
    Option(
        name="curator.shown_ground",
        default="text",
        changes="method",
        summary=("What a disposition `keep_local` whose ground is `shown` may cite. text (1.0): any text; the store checks only that a cited row exists. "
                 "resolved: each record is a run that executed the unit, a row of the ledger, or a run or a source (a unit, an entry, a copy) the session "
                 "opened in this round, which the Host has on its record of the round's calls; another record is refused, with that sentence. The line "
                 "between what was not investigated and what was investigated and kept local rests on it."),
        allowed=("text", "resolved"),
        objectives=(3,),
        costs="no episode; about 40 tokens (155 characters) once a session",
        recommended="resolved",
    ),
    Option(
        name="curator.candidates",
        default="named",
        changes="method",
        summary=("What the worklist tells by itself of what there is to look at. named (1.0): nothing; the tools answer what a session names. listed: for "
                 "the task just finished, the families its functions joined: functions of two tasks or more that are one once names and constants are set "
                 "aside (curation.structure) and that no entry holds; at most 8, each with its units, the number of tasks, what differs by kind and the "
                 "least episodes a test would cost, in the order of the records. ranked: the same items in the order of n / (1 + e) * (1 + 1 / sqrt(1 + m)), "
                 "n the tasks, e those episodes, m the items of its class investigated so far (curation.candidates.order_value). The list is every family "
                 "the task joined: the Host states no hypothesis and prefers no pair. Skills alike by what they read and predict are listed under no "
                 "value: that likeness told the pairs a Curator compared from the others only weakly (measured on archived campaigns). The limits of the list (8 functions; "
                 "a skill from 2 such functions on, beside at most 2 skills of other tasks), the least size of a listed function (30 nodes of its syntax tree, below which "
                 "two are alike by being short) and the form of the order of ranked are chosen and rest on no stated rule; that order puts more tasks and a cheaper test first, and a class looked at seldom before "
                 "one looked at often."),
        allowed=("named", "listed", "ranked"),
        objectives=(2, 3),
        costs=("no episode; about 200 tokens (815 characters; ranked 889) once a session; at each reading of the worklist a listed function is about 60 tokens, at "
               "most 8 of them, and a listed skill about 120 (" + MEASURED + ")"),
        recommended="listed",
    ),
    Option(
        name="curator.reopen",
        default="needs",
        changes="method",
        summary=("When an earlier decision comes back to the worklist. needs (1.0): when the needs a session stated for a held hypothesis are met. events: "
                 "also when something was recorded on it since: a unit an earlier round left in its task whose family a function of the task just finished "
                 "joined, and an entry with two runs of one statement, one for and one against, under one binding (applicability.same_binding), of which "
                 "one was recorded in this round. Each comes back once, in the round its record appears in; nothing is reopened by a rule that names an item."),
        allowed=("needs", "events"),
        objectives=(2, 3),
        costs="no episode; about 170 tokens (686 characters) once a session; about 45 tokens an item in the worklist's answer (" + MEASURED + ")",
        recommended="events",
    ),
    Option(
        name="curator.planning_view",
        default="none",
        changes="method",
        summary=("What the Curator is given of the conditions and effects of a task's program. none (as 1.0 ran): their code. claims: each condition and effect of a "
                 "task's own skills is a unit it can name, with two things of the record whose counts are never added. For both: at how many searches, of those a step was taken "
                 "from or the run ended with, the planner evaluated it, and how it answered. For a condition: at how many of those searches, made again without it on the recorded "
                 "facts (friday_one.plan_replay), the sequence chosen is another, the same or undecided. For an effect: of the searches whose chosen sequence has its prediction, "
                 "at how many a condition of a later step that read it held on what was predicted and not on what was observed for the same candidate, at how many one held on what "
                 "was observed already or was not asked on it, at how many the goal check read it, and at how many neither did, all from the planner's own rows; a condition that "
                 "read several predictions counts for each of them, and the step and the condition are not named. The tool `history` gives both for each version of the "
                 "program the claim stood in, joined by its name, and says whether the claim's code as a run could execute it is the same (friday_one.forms.live_record, whatever "
                 "`evidence.identity_scheme` is); a hypothesis may rest on claims and the Host sets its kind. Read are the valid runs of the task's own program that no gate and no "
                 "other experiment made, none from a start a gate holds back; the claims of a program adopted under `transfer.adoption` stay at no search, since the ledger holds "
                 "only a gate's runs of such a copy. No rate, order, comparison or word on what a count means; nothing is owed for a claim. Off (1.0): no text, tool or answer has any of it."),
        allowed=("none", "claims"),
        objectives=(2, 3),
        costs=("no episode and no session; about 840 tokens (3,356 characters) once a session, about 40 tokens a condition and 85 an effect in each answer of `units`, and in "
               "an answer of `history` about 55 (a condition) or 100 (an effect) tokens a version and the names of its runs (" + MEASURED + "). Before a session opens the Host "
               "makes the searches of the runs entered since again, once whole and once for each condition they evaluated, up to six in one sandbox: processor time of the Host, "
               "which grows with both (measured on a recorded campaign); an effect is read from the record. Nothing is known of what a Curator does with it: no session has read "
               "it, and no value is proposed"),
    ),
    Option(
        name="curator.exploration",
        default="none",
        changes="method",
        summary=("Whether a round owes an answer to what the worklist listed (curator.candidates: listed or ranked; with named nothing is listed and nothing "
                 "is owed). none (1.0): no. floor: the first listed item of each kind (a check of facts, another function) gets one disposition of the "
                 "unit of the task just finished, as a skill of that task does; close_round asks for it. It makes 'looked and kept local' a record, so "
                 "that the share of rounds in which something was listed and nothing investigated (curation.candidates.monitored) can be read."),
        allowed=("none", "floor"),
        objectives=(3,),
        costs="no episode; about 90 tokens (357 characters) once a session; at most two dispositions a round, a tool call each",
        recommended="floor",
    ),
]
