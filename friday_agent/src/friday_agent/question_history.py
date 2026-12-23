"""The questions the Proposer sessions of a campaign have put, and what became of each (framework 0.52.0). Host side; it runs nothing.

The user's instruction of 2026-12-11 (in full in ``docs/agents/agent-gcp.md``, GCP-0007): "At each Proposer session,
make the question history from the current campaign up to that point available in its read-only workspace. Include
earlier questions from the current task and preceding tasks. For each question, preserve: the original question, the
intended scene or intervention, and what was actually set up or triggered; the task, frozen program version, run ID,
observed behavior, task outcome, and existing quality verdicts; any Actor retest under that same question, with the
revised version and its own run ID and result. If the scene could not be set up, the event never triggered, or
execution stopped before reaching the behavior, say what happened and leave that behavior untested. Use existing
records to assemble this history. Keep judgments about similarity and difficulty with the Proposer".

What was found in the first GCP campaign (three tasks): three of its six questions were put on record as
``unanswered`` or refused because the host could not set their scenes up, and two of them were asked again, word for
word, by a later session of the same task that was told nothing of the first.

The history is read from what a cycle already keeps: the rows of its log (:data:`READ`), the proposal a session
handed over, and for each run whether the task was completed and whether the host made a registered change. Nothing
is judged here: no question is ranked, compared with another or called alike, and no count of a task's order, of its
first attempt or of its reuse is made. A run stays with the version of the code that made it: the run of the version
a question was put to and the run of a later version from the same scene are told apart (``role``).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

FILE_TEXT = "questions.md"
FILE_DATA = "questions.json"
DIRECTORY = "history"
SCHEMA = 1
# The rows of a cycle's log the history is read from; no other row is read.
READ = ("pair_recorded", "pair_attempt", "pair_qualified", "pair_frozen", "pair_unanswered", "proposal_accepted", "question_recorded", "proposal_refused", "trial_refused", "trial_run", "trial_read",
        "trial_handled", "quality_answered", "revision_test_run", "pair_read", "pair_revised_read", "question_not_expressible",
        # which version of the code runs: the first program that was frozen, a revision that was recorded, a revision that was not kept
        "first_program_frozen", "revision_recorded", "revision_not_kept")
STATUS = ("run", "not_set_up", "unanswered", "stopped", "pending")
ASKED = "the version the question was put to"
LATER = "a later version of the code, run again from the same scene"
EARLIER = "an earlier version of the code, from the same scene"
NO_SCENE = "the host can stand behind the scene of none of its trials"
UNTESTED = {
    "not_set_up": "the host could not set this scene up: no code ran from it, and what the question asks about is untested",
    "not_run": "this scene was not run: the comparison it belongs to was put on record as `unanswered`, and what the question asks about is untested",
    "invalid": "the run from this scene was not valid: it says nothing of the code, and what the question asks about is untested",
    "no_change": "the moment of the change the question asked for never came in this run, so nothing was changed: what the question asks about is untested",
    "not_reached": "the run ended before any of the skills the question is about was executed: the failure that was seen is on record, and what the question asks about is untested",
}


def _session(row: Mapping[str, Any]) -> str | None:
    by = row.get("chosen_by")
    return by.split(":", 1)[1] if isinstance(by, str) and by.startswith("proposer:") else None


def _trial(entry: dict[str, Any], name: str) -> dict[str, Any]:
    for trial in entry["trials"]:
        if trial["name"] == name:
            return trial
    entry["trials"].append({"name": name, "kind": None, "start": None, "placements": [], "during": None, "set_up": None, "told_by_the_host": [], "attempts": [], "predicted": None, "runs": [], "untested": None})
    return entry["trials"][-1]


def _entry(*, cycle: Mapping[str, Any], session: str | None, question: Any, means: str | None) -> dict[str, Any]:
    return {"id": f"{cycle['tag']}-{session}", "task": cycle["task"], "instruction": cycle.get("language"), "cycle": cycle["tag"], "session": session, "question": question, "assumption": None,
            "means": means, "status": STATUS[4], "for_the_curator": False, "retest_of": None, "exercises": [], "put_to_version": None, "library": None, "trials": [], "differs": None,
            "reason": None, "told_by_the_host": []}


def _of_proposal(entry: dict[str, Any], proposal: Any) -> None:
    """What the proposal a session handed over says of its trials: the start, the placements and the change during the episode of each, and what was predicted."""
    if not isinstance(proposal, Mapping):
        return
    entry["means"] = entry["means"] or proposal.get("means")
    entry["assumption"] = entry["assumption"] or proposal.get("assumption")
    if entry["question"] is None:
        entry["question"] = proposal.get("question")
    predicted = {item.get("trial"): item for item in proposal.get("predicts") or () if isinstance(item, Mapping)}
    for given in proposal.get("trials") or ():
        if not isinstance(given, Mapping) or not isinstance(given.get("name"), str):
            continue
        trial = _trial(entry, given["name"])
        trial.update(kind=trial["kind"] or given.get("kind"), start=trial["start"] or given.get("start"), placements=trial["placements"] or list(given.get("placements") or ()), during=trial["during"] or given.get("during"))
        if "case" in given:
            trial["case_of_the_catalog"] = given["case"]
        if given["name"] in predicted and trial["predicted"] is None:
            trial["predicted"] = {key: predicted[given["name"]].get(key) for key in ("completed", "principle_1", "principle_2", "because")}


def assemble(cycles: Sequence[Mapping[str, Any]], *, facts: Callable[[str], Mapping[str, Any]]) -> dict[str, Any]:
    """The history of the questions of the cycles given, oldest first.

    ``cycles``: each ``{"tag", "task", "language", "log": the rows of its log, "runs": the runs of its state,
    "proposals": {session: the proposal it handed over, whether it was taken or refused}}``. ``facts(run)``:
    ``{"completed": whether the task was completed at the end (None when not on record), "change": None for a run
    without a registered change, else {"made": bool, "native_step": n or None}}``.

    Returned: ``{"schema", "questions": [...], "not_expressible": [...]}``. A question holds its ``trials``; a trial
    its ``runs``, each with the version of the code that made it and its ``role`` (:data:`ASKED`, :data:`LATER` or :data:`EARLIER`);
    ``untested`` of a trial says why what was asked about was not seen, when it was not.
    """
    questions: list[dict[str, Any]] = []
    not_expressible: list[dict[str, Any]] = []
    for cycle in cycles:
        runs, proposals = cycle.get("runs") or {}, cycle.get("proposals") or {}
        by_session: dict[str, dict[str, Any]] = {}
        by_pair: dict[str, dict[str, Any]] = {}
        neutral: dict[str, tuple[dict[str, Any], str]] = {}       # the name the host handed a scene on under, to its question and its trial
        answers: dict[str, dict[str, str]] = {}
        seen: dict[str, dict[str, Any]] = {}                     # by run, the entry of the history that tells it
        versions: list[str] = []                                 # the versions of the code of this task, in the order each came to run
        current: list[str | None] = [None]                       # the version that runs at this row of the log
        own: list[dict[str, Any]] = []                           # the questions of this cycle

        def role_of(entry: Mapping[str, Any], version: Any, named: str, versions: Sequence[str] = versions) -> str:
            """A run stays with the version that made it, whichever row of the log names it first."""
            put_to = entry.get("put_to_version")
            if not put_to or not version:
                return named
            if version == put_to:
                return ASKED
            return EARLIER if version in versions and put_to in versions and versions.index(version) < versions.index(put_to) else LATER

        def opened(session: str | None, question: Any, means: str | None, current: list[str | None] = current, own: list[dict[str, Any]] = own) -> dict[str, Any]:
            entry = _entry(cycle=cycle, session=session, question=question, means=means)
            entry["put_to_version"] = current[0]                 # the version that ran when the question was put; a row that names the program says it again
            own.append(entry)
            _of_proposal(entry, proposals.get(session))
            questions.append(entry)
            if session is not None:
                by_session[session] = entry
            return entry

        def told(entry: dict[str, Any], trial: dict[str, Any], run: str, role: str) -> dict[str, Any]:
            if run in seen:
                return seen[run]
            info, found = runs.get(run) or {}, facts(run)
            role = role_of(entry, info.get("session"), role)
            item = {"run": run, "version": info.get("session"), "library": info.get("package"), "role": role, "valid": info.get("valid"), "completed": found.get("completed"),
                    "principle_1": None, "principle_2": None, "executed": None, "prediction_held": None, "signs": None, "reached_the_question": None, "change": found.get("change")}
            trial["runs"].append(item)
            seen[run] = item
            return item

        for row in cycle.get("log") or ():
            step, session = row.get("step"), _session(row)
            if step not in READ:
                continue
            if step in ("first_program_frozen", "revision_recorded", "revision_not_kept"):
                version = row.get("part") if step == "first_program_frozen" else row.get("session") if step == "revision_recorded" else row.get("restored")
                if isinstance(version, str):
                    current[0] = version
                    if version not in versions:
                        versions.append(version)
            elif step == "question_not_expressible":
                not_expressible.append({"task": cycle["task"], "cycle": cycle["tag"], "session": session, "question": row.get("question"), "limitation": row.get("limitation")})
            elif step == "quality_answered":
                if row.get("reading", "primary") == "primary" and row.get("principle") in (1, 2):
                    answers.setdefault(row["run"], {})[str(row["principle"])] = row.get("answer")
            elif step == "pair_recorded":
                entry = opened(session, row.get("question"), "paired_test")
                entry.update(pair=row.get("pair"), differs=row.get("differs"), for_the_curator=row.get("for_check") is not None)
                by_pair[row["pair"]] = entry
                for name, kind in (row.get("kinds") or {}).items():
                    trial = _trial(entry, name)
                    trial.update(kind=kind, start=(row.get("starts") or {}).get(name), condition=(row.get("condition") or {}).get(name))
                    if name in (row.get("native") or ()):
                        trial["set_up"] = True       # a development start as it is: nothing to set up
            elif step == "pair_attempt" and row.get("pair") in by_pair:
                trial = _trial(by_pair[row["pair"]], row["trial"])
                stands = row.get("result") == "set_up"
                trial["attempts"].append({"n": row.get("n"), "placement": row.get("placement"), "set_up": stands, "told_by_the_host": list(row.get("told_to_the_role") or ())})
                trial.update(set_up=stands, placements=[row["placement"]] if row.get("placement") else trial["placements"], told_by_the_host=list(row.get("told_to_the_role") or ()))
            elif step == "pair_qualified" and row.get("pair") in by_pair:
                # What the session that looked at the scenes said each look shows: its own words, of what was set up.
                for name, said in (row.get("scenes") or {}).items():
                    if isinstance(said, Mapping):
                        _trial(by_pair[row["pair"]], name)["look"] = {"session": session, "qualifies": said.get("qualifies"), "shows": said.get("shows")}
            elif step == "pair_frozen" and row.get("pair") in by_pair:
                by_pair[row["pair"]].update(put_to_version=row.get("program"), library=row.get("library"))
            elif step == "pair_unanswered" and row.get("pair") in by_pair:
                by_pair[row["pair"]].update(status=STATUS[2], reason=row.get("why"))
            elif step == "proposal_accepted":
                entry = by_session.get(session) if session in by_session and by_session[session]["status"] == STATUS[4] else None
                if row.get("decision") == "stop":
                    entry = opened(session, row.get("question"), None)
                    entry.update(status=STATUS[3], reason=row.get("reason"), for_the_curator=row.get("for_check") is not None)
                    continue
                if entry is None:
                    entry = opened(session, row.get("question"), None)
                    entry["for_the_curator"] = row.get("for_check") is not None
                for name, handed_as in (row.get("trials") or {}).items():
                    trial = _trial(entry, name)
                    trial.update(kind=(row.get("kinds") or {}).get(handed_as) or trial["kind"], set_up=True)
                    neutral[handed_as] = (entry, name)
                if row.get("trials"):
                    entry["status"] = STATUS[0]
            elif step == "question_recorded" and session in by_session:
                entry = by_session[session]
                entry.update(id=f"{cycle['tag']}-{row['question']}", assumption=row.get("assumption") or entry["assumption"], exercises=list(row.get("exercises") or ()),
                             put_to_version=row.get("program") or entry["put_to_version"], library=row.get("library") or entry["library"],
                             retest_of=None if row.get("retest_of") is None else f"{cycle['tag']}-{row['retest_of']}")
                for item in row.get("predicts") or ():
                    if isinstance(item, Mapping) and item.get("trial"):
                        _trial(entry, item["trial"])["predicted"] = {key: item.get(key) for key in ("completed", "principle_1", "principle_2", "because")}
            elif step == "proposal_refused" and row.get("why") == NO_SCENE:
                # A proposal whose scenes the host could not set up: its question was asked, and nothing ran. A proposal refused for its form is no
                # question yet: the session that corrects it hands the question over.
                entry = opened(row.get("session"), None, None)
                entry.update(status=STATUS[1], told_by_the_host=list(row.get("refusals") or ()))
                for trial in entry["trials"]:
                    if "case_of_the_catalog" not in trial:
                        trial.update(set_up=False, told_by_the_host=[text for text in row.get("refusals") or () if f"`{trial['name']}`" in text])
            elif step == "trial_refused" and row.get("session") in by_session and row.get("trial") not in (None, "-"):
                _trial(by_session[row["session"]], row["trial"]).update(set_up=False, told_by_the_host=list(row.get("refusals") or ()))
            elif step == "trial_run" and session in by_session:
                told(by_session[session], _trial(by_session[session], row["trial"]), row["run"], ASKED)["valid"] = row.get("valid")
            elif step == "trial_read" and row.get("proposer") in by_session:
                entry = by_session[row["proposer"]]
                for run in row.get("evidence") or ():
                    item = told(entry, _trial(entry, row["trial"]), run, ASKED)
                    item.update(prediction_held=row.get("prediction_held"), signs=list(row.get("signs") or ()), reached_the_question=None if row.get("question_open") is None else not row["question_open"])
            elif step == "revision_test_run" and row.get("handed_case") in neutral:
                entry, name = neutral[row["handed_case"]]
                told(entry, _trial(entry, name), row["run"], LATER).update(valid=row.get("valid"), revises=row.get("revises"))
            elif step in ("pair_read", "pair_revised_read") and row.get("pair") in by_pair:
                entry = by_pair[row["pair"]]
                of = row.get("runs_of_the_revision") if step == "pair_revised_read" else {name: next((item["run"] for item in _trial(entry, name)["runs"] if item["role"] == ASKED), None) for name in row.get("executed") or {}}
                for name, run in (of or {}).items():
                    if run:
                        told(entry, _trial(entry, name), run, LATER if step == "pair_revised_read" else ASKED)["executed"] = list((row.get("executed") or {}).get(name) or ())
        for run, item in seen.items():
            item.update(principle_1=(answers.get(run) or {}).get("1"), principle_2=(answers.get(run) or {}).get("2"))
        for entry in own:
            for trial in entry["trials"]:
                for item in trial["runs"]:
                    item["role"] = role_of(entry, item["version"], item["role"])       # once more, with every version of the task known
    for entry in questions:
        for trial in entry["trials"]:
            trial["untested"] = _untested(entry, trial)
        if entry["status"] == STATUS[4]:
            entry["status"] = STATUS[0] if any(trial["runs"] for trial in entry["trials"]) else STATUS[4]
    return {"schema": SCHEMA, "questions": questions, "not_expressible": not_expressible}


def _untested(entry: Mapping[str, Any], trial: Mapping[str, Any]) -> str | None:
    """Why what the question asks about was not seen from this scene; None when a run of the version it was put to reached it."""
    if trial["set_up"] is False:
        return UNTESTED["not_set_up"]
    asked = [item for item in trial["runs"] if item["role"] == ASKED]
    if not asked:
        return UNTESTED["not_run"] if entry["status"] in (STATUS[1], STATUS[2]) else None
    if all(item["valid"] is False for item in asked):
        return UNTESTED["invalid"]
    if trial.get("during") and all((item.get("change") or {}).get("made") is not True for item in asked):
        return UNTESTED["no_change"]
    if all(item["reached_the_question"] is False for item in asked):
        return UNTESTED["not_reached"]
    return None


# ----------------------------------------------------------------------------------- the text
def _scene(trial: Mapping[str, Any]) -> str:
    if trial.get("case_of_the_catalog"):
        return f"a case of the catalog, as it is registered: {json.dumps(trial['case_of_the_catalog'], ensure_ascii=False)}"
    start = f"the development start `{trial['start']}`" if trial.get("start") else "a development start"
    words = f"{start} as it is" if not trial.get("placements") else f"a copy of {start} with, as asked: {json.dumps(trial['placements'], ensure_ascii=False)}"
    return words + (f"; and during the episode, as asked: {json.dumps(trial['during'], ensure_ascii=False)}" if trial.get("during") else "")


def _run(item: Mapping[str, Any]) -> str:
    if item["valid"] is False:
        return f"run `{item['run']}` by the code of session {item['version']} ({item['role']}): the run was not valid."
    done = {True: "the task was completed", False: "the task was not completed", None: "whether the task was completed is not on record"}[item["completed"]]
    told = [done, f"principle 1 `{item['principle_1'] or 'not answered'}`, principle 2 `{item['principle_2'] or 'not answered'}`"]
    if item["executed"] is not None:
        told.append("skills executed, in order: " + (", ".join(f"`{name}`" for name in item["executed"]) or "none"))
    if item["signs"]:
        told.append("what the host read in it: " + ", ".join(item["signs"]))
    if item["prediction_held"] is not None:
        told.append("the prediction held" if item["prediction_held"] else "the prediction did not hold")
    if item.get("change") is not None:
        told.append(f"the host made the change at native step {item['change'].get('native_step')}" if item["change"].get("made") else "the host made no change: its moment never came")
    library = f" with the library {item['library']}" if item.get("library") else ""
    return f"run `{item['run']}` by the code of session {item['version']}{library} ({item['role']}): " + "; ".join(told) + "."


def text(history: Mapping[str, Any], *, now: Mapping[str, Any] | None = None) -> str:
    """``history/questions.md``: every question in the order it was put, by task. ``now``: ``{"task", "version"}`` of the code that runs now, told at the head."""
    lines = ["# The questions put so far in this campaign", "",
             "Every question a Proposer session of this campaign put before this session, oldest first: those of the tasks before this one, then those of this task.",
             "It is assembled by the host from its records and holds no judgment of its own: nothing is ranked, and nothing is called alike or hard.",
             "A run stays with the version of the code that made it. \"" + ASKED + "\" is the run the question was asked of;",
             "\"" + LATER + "\" is what a version the Actor wrote afterwards did from that scene;",
             "\"" + EARLIER + "\" is a run of a version before the one the question was put to.", ""]
    if now:
        lines += [f"The code that runs now for this task (`{now['task']}`) is that of session {now['version']}." if now.get("version") else f"This task is `{now['task']}`.", ""]
    if not history["questions"]:
        lines += ["No question has been put yet.", ""]
    task = None
    for entry in history["questions"]:
        if entry["task"] != task:
            task = entry["task"]
            lines += [f"## Task `{task}`" + (f": \"{entry['instruction']}\"" if entry.get("instruction") else ""), ""]
        status = {"run": "run", "not_set_up": "not set up: nothing ran", "unanswered": "put on record as `unanswered`: nothing ran", "stopped": "a proposal to stop: nothing was run for it", "pending": "taken, and not run yet"}[entry["status"]]
        lines += [f"### `{entry['id']}` (session {entry['session']}): {status}", ""]
        lines.append(f"- The question, as it was written: {entry['question']}")
        if entry.get("assumption"):
            lines.append(f"- The assumption it is about: {entry['assumption']}")
        if entry.get("retest_of"):
            lines.append(f"- It tests `{entry['retest_of']}` again.")
        if entry.get("for_the_curator"):
            lines.append("- It answers a request of the Curator.")
        if entry.get("exercises"):
            lines.append("- The skills it is about: " + ", ".join(f"`{name}`" for name in entry["exercises"]) + ".")
        if entry.get("put_to_version"):
            ran = any(trial["runs"] for trial in entry["trials"])
            lines.append((f"- Put to the code of session {entry['put_to_version']}" if ran else f"- The code of the task when this was put was that of session {entry['put_to_version']}; no run was made for it")
                         + (f" with the library {entry['library']}." if entry.get("library") else "."))
        if entry.get("differs"):
            lines.append(f"- What differs between the two scenes, as it was written: {entry['differs']}")
        if entry.get("reason"):
            lines.append(f"- {'Why it stopped' if entry['status'] == 'stopped' else 'What became of it'}: {entry['reason']}")
        for trial in entry["trials"]:
            lines.append(f"- Trial `{trial['name']}`" + (f" ({trial['kind']})" if trial.get("kind") else "") + f": {_scene(trial)}.")
            if trial.get("predicted"):
                said = trial["predicted"]
                lines.append(f"  - Predicted: the task {'completed' if said.get('completed') else 'not completed'}, principle 1 `{said.get('principle_1')}`, principle 2 `{said.get('principle_2')}`, because: {said.get('because')}")
            for attempt in trial.get("attempts") or ():
                lines.append(f"  - Set-up attempt {attempt['n']}, for {json.dumps(attempt['placement'], ensure_ascii=False)}: " + ("the host set the scene up." if attempt["set_up"] else "the host did not set the scene up." + "".join(f" {said}" for said in attempt["told_by_the_host"])))
            if trial["set_up"] is False and not trial.get("attempts"):
                lines.append("  - The host did not set the scene up." + "".join(f" {said}" for said in trial["told_by_the_host"]))
            if trial.get("look"):
                said = trial["look"]
                lines.append(f"  - The look at the scene before anything ran, as session {said['session']} read it: {'it shows the condition' if said.get('qualifies') else 'it does not show the condition'}. {said.get('shows') or ''}".rstrip())
            for item in trial["runs"]:
                lines.append("  - " + _run(item)[0].upper() + _run(item)[1:])
            if trial["untested"]:
                # What is untested is said of the runs of the version the question was put to: a later version's run from the scene is told on its own line.
                of = " by the version the question was put to" if any(item["role"] == ASKED for item in trial["runs"]) else ""
                lines.append(f"  - Untested{of}: {trial['untested']}.")
        lines.append("")
    if history["not_expressible"]:
        lines += ["## Questions a session wanted to ask and could not put with the scenes it could ask for", "",
                  "Each as its session wrote it, with the limit it named. What a session can ask for now is in `task.md`; some of these limits may no longer hold.", ""]
        for item in history["not_expressible"]:
            lines.append(f"- Task `{item['task']}`, session {item['session']}: {item['question']} (the limit it named: {item['limitation']})")
        lines.append("")
    return "\n".join(lines)


def counts(history: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """By task, how many questions were of each kind: a count of what was chosen, for a report. No rule reads it."""
    found: dict[str, dict[str, int]] = {}
    for entry in history["questions"]:
        kinds = found.setdefault(entry["task"], {"questions": 0, "stops": 0, "from_a_start_as_it_is": 0, "with_a_changed_initial_scene": 0, "with_a_change_during_the_episode": 0, "with_a_control": 0, "untested": 0})
        kinds["questions"] += 1
        kinds["stops"] += entry["status"] == STATUS[3]
        cases = [trial for trial in entry["trials"] if trial.get("kind") != "control"] or entry["trials"]
        kinds["with_a_change_during_the_episode"] += any(trial.get("during") for trial in cases)
        kinds["with_a_changed_initial_scene"] += any(trial.get("placements") for trial in cases) and not any(trial.get("during") for trial in cases)
        kinds["from_a_start_as_it_is"] += bool(cases) and not any(trial.get("placements") or trial.get("during") for trial in cases)
        kinds["with_a_control"] += any(trial.get("kind") == "control" for trial in entry["trials"])
        kinds["untested"] += bool(entry["trials"]) and all(trial["untested"] for trial in cases)
    return found
