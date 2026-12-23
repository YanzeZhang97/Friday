"""The Proposer's questions as the Host keeps them: a fold of the task's event log, the history over the campaign, and the
three nested usefulness counts.

Every fact here is read from events the Proposer's tools appended (kinds below) and from two kinds the machine appends
when the Actor's challenge turn and its retest have run (:data:`REVISION`, :data:`RETEST`). Nothing is judged here: no
question is ranked, compared with another or called alike; the history is in the order the questions were asked.

Usefulness of a task's questions (design §7, last sentence), three nested counts, each of trial runs:

- ``C1``: a valid trial run that shows at least one registered sign (:data:`friday_agent.learning_cycle.COUNTEREXAMPLE_SIGNS`);
- ``C2``: a ``C1`` run that a challenge revision cites and that changed code or a claim's scope;
- ``C3``: a ``C2`` run whose retest by the revised program met the outcome (completed, both principles met).

Each count divides the Proposer's budget tokens, its model minutes and its trial episodes (:func:`usefulness`).
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

# Appended by friday_one.tools_proposer.
SCENE_CHECK = "proposer_scene_check"  # {task, slot, trial, digest, stands, told}
REFUSED = "proposer_refused"  # {task, slot, findings, words}
QUESTION = "proposer_question"  # {task, question, number, retest_of, text, assumption, exercises, notes, trials, program, label}; before any trial runs
# A question spent without a run (``spent``: why): a proposal refused because the task was already complete in a trial's scene
# when no scene check of the question was left (design §15, amendment 4). It counts as asked, with no trial.
SPENT = "the_task_was_already_complete_in_a_scene_and_no_scene_check_was_left"
TRIAL_STARTED = "proposer_trial_started"  # {task, question, trial, neutral, step}: once per run step of a trial
TRIAL_FAILED = "proposer_trial_failed"  # {task, question, trial, neutral, error, refused}: refused, the reasons of the Host's episodes when they refused the run
TRIAL_INVALID = "proposer_trial_invalid"  # {task, question, trial, neutral, run, attempt, retried}: a run that is not valid; today's rule runs it once more
TRIAL_READ = "proposer_trial_read"  # {task, question, trial, neutral, run, public, valid, completed, answers, reading, invalid_runs}
READINGS_TOLD = "proposer_readings_told"  # {task, neutrals}
UNEXPRESSIBLE = "proposer_unexpressible"  # {task, question, limitation}
FINISH = "proposer_finish"  # {task, reason}
# Appended by the machine (track M), read here.
REVISION = "challenge_revision"  # {task, revision, question, questions, handed, evidence, cites: [run], code_changed: bool, scope_changed: bool, program, passed}
RETEST = "retest_read"  # {task, of: the trial run retested, run, met: bool, question: the trial's own, revision, program}

# ---- the class of what became of a proposal or a trial (Friday 1.0.1): recorded with the events above (``outcome``, ``outcomes``)
# and read from any record, those of 1.0 included, by :func:`outcomes`.
NOT_IN_FORM = "not_in_form"  # the call was not complete or not consistent: nothing of the world was asked
UNSUPPORTED = "unsupported_construction"  # a scene the operations have no form, name or range for
UNREACHABLE = "unreachable_scene"  # in form, and the Host could not stand behind it, or nothing is left to do in it
INVALID = "invalid_execution"  # neither the run nor its one repeat was valid
COUNTEREXAMPLE = "counterexample"  # a valid run that shows a registered sign
NO_SIGN = "no_sign"  # a valid run without a sign in which what the question asks about ran
UNTESTED = "untested"  # nothing was shown of the question: no run, or a valid run without a sign that never came to it
OUTCOMES = (NOT_IN_FORM, UNSUPPORTED, UNREACHABLE, INVALID, COUNTEREXAMPLE, NO_SIGN, UNTESTED)
_COULD_NOT_STAND = ("the host could not set ", "the task is already complete in this scene")
_OUTSIDE_THE_FORMS = ("is one of", "is not a field of a", "is not a field of that moment", "is a number from", "is two different things", "is a list of at most", "can be moved",
                      "each a number from")

KINDS = (SCENE_CHECK, REFUSED, QUESTION, TRIAL_STARTED, TRIAL_FAILED, TRIAL_INVALID, TRIAL_READ, READINGS_TOLD, UNEXPRESSIBLE, FINISH)


def _kind(event: Mapping[str, Any]) -> Any:
    return event.get("kind", event.get("event"))


@dataclasses.dataclass
class Book:
    """What the events of one task say of its Proposer's questions."""

    task: str
    questions: list[dict[str, Any]] = dataclasses.field(default_factory=list)  # QUESTION events, each with "readings", "started", "failed"
    refused: int = 0
    scene_checks: dict[int, int] = dataclasses.field(default_factory=dict)  # proposal slot -> scene realisations
    checked: dict[str, dict[str, Any]] = dataclasses.field(default_factory=dict)  # digest of a trial's scene -> the last SCENE_CHECK of it
    unexpressible: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    finished: dict[str, Any] | None = None
    told: set[str] = dataclasses.field(default_factory=set)
    words: list[str] = dataclasses.field(default_factory=list)  # the texts today's ``learning_cycle.proposal_words`` takes: questions, trial names, what could not be expressed
    sentences: list[str] = dataclasses.field(default_factory=list)  # the Proposer's other texts, taken as ``cycle_five.words_of`` takes a session's free texts

    @property
    def asked(self) -> int:
        """Questions asked: accepted proposals that are no retest."""
        return sum(1 for item in self.questions if item.get("retest_of") is None)

    @property
    def retests(self) -> int:
        return sum(1 for item in self.questions if item.get("retest_of") is not None)

    @property
    def slot(self) -> int:
        """The number of the proposal now being prepared: accepted proposals and one."""
        return len(self.questions) + 1

    def question(self, name: str) -> dict[str, Any] | None:
        return next((item for item in self.questions if item["question"] == name), None)

    def is_open(self, item: Mapping[str, Any]) -> bool:
        """Today's rule (``cycle_core.read_trial``, ``cycle_five_host.question_open``): open when every latest reading of its
        ``case`` trials (all trials when it has none) is ``question_open``; a retest with readings decides for its question."""
        retest = next((other for other in self.questions if other.get("retest_of") == item["question"]), None)
        if retest is not None and retest["readings"]:
            return self.is_open(retest)
        readings = [reading for reading in item["readings"].values() if reading.get("reading")]
        cases = [reading for reading in readings if reading.get("kind") == "case"] or readings
        return bool(cases) and all(reading["reading"].get("question_open") for reading in cases)

    def retestable(self, at_most: int = 1) -> list[str]:
        """Questions a proposal may test again: open, not tested again yet, no retest themselves; none once ``at_most`` retests are used."""
        if self.retests >= at_most:
            return []
        return [item["question"] for item in self.questions if item.get("retest_of") is None and self.is_open(item)
                and not any(other.get("retest_of") == item["question"] for other in self.questions)]

    def pending(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        """Trials of accepted proposals with no reading yet: (question, trial)."""
        return [(item, trial) for item in self.questions for trial in item.get("trials") or () if trial["neutral"] not in item["readings"]]

    def neutrals(self) -> list[str]:
        return [trial["neutral"] for item in self.questions for trial in item.get("trials") or ()]


def fold(events: Iterable[Mapping[str, Any]], task: str | None = None) -> Book:
    """The :class:`Book` of one task from its events (those of other tasks, and other kinds, are passed over)."""
    book = Book(task=task or "")
    for event in events:
        kind = _kind(event)
        if kind not in KINDS and kind not in (REVISION, RETEST):
            continue
        if task is not None and event.get("task") not in (None, task):
            continue
        if kind == QUESTION:
            book.questions.append({**{key: value for key, value in event.items() if key not in ("kind", "event")}, "readings": {}, "started": {}, "failed": {}, "invalid": {}})
            texts, sentences = _texts_of_question(event)
            book.words += texts
            book.sentences += sentences
        elif kind in (TRIAL_STARTED, TRIAL_FAILED, TRIAL_INVALID, TRIAL_READ):
            item = book.question(str(event.get("question")))
            if item is None:
                continue
            neutral = str(event.get("neutral"))
            if kind == TRIAL_STARTED:
                item["started"][neutral] = item["started"].get(neutral, 0) + 1
            elif kind == TRIAL_FAILED:
                item["failed"][neutral] = event.get("error")
            elif kind == TRIAL_INVALID:
                item["invalid"].setdefault(neutral, []).append(event.get("run"))
            else:
                trial = next((one for one in item.get("trials") or () if one["neutral"] == neutral), {})
                item["readings"][neutral] = {**{key: value for key, value in event.items() if key not in ("kind", "event")}, "kind": trial.get("kind")}
        elif kind == SCENE_CHECK:
            slot = int(event.get("slot") or 0)
            if event.get("realised"):
                book.scene_checks[slot] = book.scene_checks.get(slot, 0) + 1
            if isinstance(event.get("digest"), str):
                book.checked[event["digest"]] = dict(event)
            if isinstance(event.get("trial"), str):
                book.sentences.append(event["trial"])  # a name only checked; a proposed trial's name is a word of its question
        elif kind == REFUSED:
            book.refused += 1
            book.words += [text for text in event.get("words") or () if isinstance(text, str)]
            book.sentences += [text for text in event.get("sentences") or () if isinstance(text, str)]
        elif kind == READINGS_TOLD:
            book.told.update(str(name) for name in event.get("neutrals") or ())
        elif kind == UNEXPRESSIBLE:
            book.unexpressible.append({"question": event.get("question"), "limitation": event.get("limitation")})
            book.words += [text for text in (event.get("question"), event.get("limitation")) if isinstance(text, str)]
        elif kind == FINISH:
            book.finished = {"reason": event.get("reason")}
            book.sentences += [event["reason"]] if isinstance(event.get("reason"), str) else []
    return book


def texts_of(proposal: Any) -> tuple[list[str], list[str]]:
    """The texts of a (slim) proposal that reach no other role, in today's two classes: ``(words, sentences)``.

    ``words`` are what ``learning_cycle.proposal_words`` takes of a proposal (its question and its trials' names);
    ``sentences`` are the free texts the slim form adds (its assumption, notes and the ``because`` of each prediction),
    taken as ``cycle_five.words_of`` takes a session's own free texts (what a proposal rests on, a reason).
    """
    if not isinstance(proposal, Mapping):
        return [], []
    words, sentences = [proposal.get("question")], [proposal.get("assumption"), proposal.get("notes")]
    for trial in proposal.get("trials") or () if isinstance(proposal.get("trials"), list) else ():
        if isinstance(trial, Mapping):
            words.append(trial.get("name"))
            predicts = trial.get("predicts") if isinstance(trial.get("predicts"), Mapping) else {}
            sentences.append(predicts.get("because"))
    return [text for text in words if isinstance(text, str)], [text for text in sentences if isinstance(text, str)]


def _texts_of_question(event: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    return texts_of({**event, "question": event.get("text")})  # the event's ``question`` is the Host's name of it (q1)


# ------------------------------------------------------------------------------ the seal
TEXT_AT_LEAST = 4  # learning_cycle.proposal_words (and learning_cycle.leaks): a text shorter is not looked for
SENTENCE_AT_LEAST = 12  # cycle_five.words_of: "sentences only (twelve characters and more): a short word could be in any file"
_TOKEN = re.compile(r"[a-z0-9]+")


def vocabulary(public: Iterable[str]) -> frozenset[str]:
    """The words of what every role is told anyway (the task's instruction, the public names of its things), lower case."""
    return frozenset(token for text in public if isinstance(text, str) for token in _TOKEN.findall(text.lower()))


def said_by_the_task(text: str, known: frozenset[str] | set[str]) -> bool:
    """Whether ``text`` could be found, case ignored, in a text made of ``known`` words with anything but a letter or a digit between them.

    Its inner words are all known, its first word ends a known word and its last word begins one (one word: lies in a
    known word). Such a text says nothing of the Proposer that the task does not, and would withhold ordinary results."""
    tokens = _TOKEN.findall(text.lower())
    if not tokens:
        return True
    if len(tokens) == 1:
        return any(tokens[0] in word for word in known)
    return (any(word.endswith(tokens[0]) for word in known) and any(word.startswith(tokens[-1]) for word in known)
            and all(token in known for token in tokens[1:-1]))


def words(events: Iterable[Mapping[str, Any]], task: str | None = None, *, public: Iterable[str] = ()) -> set[str]:
    """The Proposer's texts of the task that may reach no other role, by today's filter, stripped.

    Today's filter: a text of :func:`friday_agent.learning_cycle.proposal_words`'s class of four characters or more, a
    free text of :func:`friday_agent.cycle_five.words_of`'s class of twelve or more. Neither of today's functions leaves
    out the words of the task; here a text that :func:`said_by_the_task` of ``public`` (the instruction and the public
    names of things) is left out too, so that a wider source of texts never withholds a result made of the task's own words.
    """
    book = fold(events, task)
    found = {text.strip() for text in book.words if isinstance(text, str) and len(text.strip()) >= TEXT_AT_LEAST}
    found |= {text.strip() for text in book.sentences if isinstance(text, str) and len(text.strip()) >= SENTENCE_AT_LEAST}
    known = vocabulary(public)
    return {text for text in found if not said_by_the_task(text, known)}


# ------------------------------------------------------------------------------ history
DECISIONS = {True: "taken", False: "refused"}  # what the Host decided of a revision (``passed``)


def _after(events: Sequence[Mapping[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """By the run of a trial: the revisions that cite it, each with what was decided of it, and its retests."""
    cited: dict[str, list[dict[str, Any]]] = {}
    retested: dict[str, list[dict[str, Any]]] = {}
    # a record of 1.0 names the revision a retest ran and not its program
    revised = {(event.get("task"), event.get("revision")): event.get("program") for event in events if _kind(event) == REVISION}
    for event in events:
        if _kind(event) == REVISION:
            for run in event.get("cites") or ():
                cited.setdefault(str(run), []).append({"program": event.get("program"), "decision": DECISIONS.get(event.get("passed"), NOT_ON_RECORD), "code_changed": bool(event.get("code_changed")), "scope_changed": bool(event.get("scope_changed")),
                                                      **({"library_changed": event["library_changed"]} if event.get("library_changed") else {})})
        elif _kind(event) == RETEST and event.get("of") is not None:
            retested.setdefault(str(event["of"]), []).append({**{key: event.get(key) for key in ("run", "met", "change_made", "after_the_change", "change_failed")},
                                                               "program": event.get("program") or revised.get((event.get("task"), event.get("revision")))})
    return cited, retested


def versions(events: Iterable[Mapping[str, Any]], task: str | None = None) -> dict[str, int]:
    """The programs of a task that its questions, trials, revisions and retests name, numbered from 1 in the order of the record."""
    found: dict[str, int] = {}
    for event in events:
        if _kind(event) in (QUESTION, TRIAL_READ, REVISION, RETEST) and event.get("task") in (None, task) and event.get("program"):
            found.setdefault(str(event["program"]), len(found) + 1)
    return found


def _refused_entries(events: Sequence[Mapping[str, Any]], task: str) -> list[dict[str, Any]]:
    """The proposals of a task that were refused and the scenes that did not stand, with what the Proposer was told of them."""
    return [{"task": task, "refused": "proposal" if _kind(event) == REFUSED else "scene", **({"trial": event["trial"]} if event.get("trial") else {}),
             "because": list((event.get("findings") if _kind(event) == REFUSED else event.get("told")) or ())}
            for event in events if event.get("task") in (None, task)
            and (_kind(event) == REFUSED or (_kind(event) == SCENE_CHECK and event.get("stands") is not True and event.get("by") != "propose"))]


def entries(events: Sequence[Mapping[str, Any]], tasks: Sequence[str], *, full: bool = False, look: Any = None) -> list[dict[str, Any]]:
    """Every question of the campaign, in the order of ``tasks`` and then of asking, with what came of it; then the questions the
    Proposer recorded it could not express. No judgement, no order but that one. A trial's ``revisions`` are those that cite its run,
    taken or refused, and its ``retests`` say whether its scene's change came as asked (:func:`friday_one.retested.as_told`; ``look``: where a
    record of 1.0 does not say, :func:`friday_one.retested.reader`). ``full`` (option ``proposer.history_account``): also the version of the
    program (1, 2, ...) each trial and retest ran, the class of what a trial showed (:func:`outcome_of`), and what was refused."""
    from friday_one import retested

    cited, again = _after(events)
    found: list[dict[str, Any]] = []
    for task in tasks:
        book = fold(events, task)
        version = versions(events, task) if full else {}
        for item in book.questions:
            trials = []
            for trial in item.get("trials") or ():
                read = item["readings"].get(trial["neutral"]) or {}
                reading = read.get("reading") or {}
                told = {key: trial.get(key) for key in ("name", "kind", "start", "placements", "during") if trial.get(key) is not None}
                if read:
                    told.update(run=read.get("run"), valid=read.get("valid"), completed=read.get("completed"), principles=read.get("answers"),
                                signs=reading.get("signs"), prediction_held=reading.get("prediction_held"), question_open=reading.get("question_open"))
                    if "change_made" in reading:
                        told["change_made"] = reading["change_made"]
                    if "change" in reading:  # options proposer.change_rule and proposer.not_as_asked: it came, and is not on record as having come as asked
                        told["change"] = reading["change"]
                    if read.get("run") in cited:
                        told["revisions"] = [{**revision, **({"version": version.get(str(revision["program"]))} if full else {})} for revision in cited[read["run"]]]
                    if read.get("run") in again:
                        told["retests"] = [{**retested.as_told(trial.get("during"), entry, look=look), **({"version": version.get(str(entry["program"]))} if full else {})}
                                           for entry in again[read["run"]]]
                    if full:
                        shown = outcome_of(read, during=bool(trial.get("during")))
                        told.update(version=version.get(str(read.get("program"))), outcome=shown["outcome"],
                                    **({"question_untested_because": shown["untested_because"]} if shown["untested_because"] else {}))
                elif trial["neutral"] in item["failed"]:
                    told["run"] = "not run: the episode failed on the Host"
                else:
                    told["run"] = "not yet read"
                trials.append(told)
            found.append({"task": task, "question": item["question"], "retest_of": item.get("retest_of"), "asked": item.get("text"),
                          "assumption": item.get("assumption"), "exercises": item.get("exercises"), "trials": trials, "open": book.is_open(item),
                          **({"spent": item["spent"]} if item.get("spent") else {})})
        found += [{"task": task, "not_expressible": entry["question"], "limitation": entry["limitation"]} for entry in book.unexpressible]
        if full:
            found += _refused_entries(events, task)
    return found


def history(events: Sequence[Mapping[str, Any]], tasks: Sequence[str], query: str = "", *, offset: int = 0, limit: int = 12, full: bool = False,
            look: Any = None) -> dict[str, Any]:
    """The entries of :func:`entries` whose text holds every word of ``query`` (case ignored), from ``offset``, at most ``limit``."""
    terms = [word for word in str(query or "").lower().split() if word]
    matching = [entry for entry in entries(events, tasks, full=full, look=look) if all(term in json.dumps(entry, ensure_ascii=False).lower() for term in terms)]
    shown = matching[max(0, int(offset)): max(0, int(offset)) + max(1, int(limit))]
    return {"matching": len(matching), "offset": max(0, int(offset)), "entries": shown,
            "more": max(0, len(matching) - max(0, int(offset)) - len(shown))}


# ------------------------------------------------------------------------------ usefulness
def usefulness(events: Sequence[Mapping[str, Any]], task: str, *, budget_tokens: float | None = None, model_minutes: float | None = None) -> dict[str, Any]:
    """The three nested counts of the module's text for one task, and the Proposer's cost divided by each.

    ``budget_tokens`` and ``model_minutes``: the Proposer's totals for the task (sessions ledger); trial episodes are
    counted here, one per run step a trial started (an invalid run's repeat is a step of its own; a run that failed or
    that a kill cut, made again under the same step, is counted once: ``proposer_trial_failed`` tells a failure).
    """
    book = fold(events, task)
    cited, retested = _after([event for event in events if event.get("task") in (None, task)])
    c1, c2, c3, vacuous = [], [], [], []
    for item in book.questions:
        for read in item["readings"].values():
            run = read.get("run")
            if not read.get("valid") or not (read.get("reading") or {}).get("signs"):
                continue
            c1.append(run)
            if any(entry["code_changed"] or entry["scope_changed"] or entry.get("library_changed") for entry in cited.get(str(run), ())):
                c2.append(run)
                if any(entry.get("met") is True for entry in retested.get(str(run), ())):
                    c3.append(run)
                    if all(entry.get("change_made") is False for entry in retested[str(run)] if entry.get("met") is True):
                        vacuous.append(run)  # met only where the change its scene asks for never came
    episodes = sum(sum(item["started"].values()) for item in book.questions)
    costs = {"budget_tokens": budget_tokens, "model_minutes": model_minutes, "trial_episodes": episodes}
    per = {name: {cost: (None if value is None or not runs else round(value / len(runs), 3)) for cost, value in costs.items()}
           for name, runs in (("C1", c1), ("C2", c2), ("C3", c3))}
    return {"task": task, "C1": len(c1), "C2": len(c2), "C3": len(c3), "runs": {"C1": c1, "C2": c2, "C3": c3}, "cost": costs, "per": per,
            "C3_change_never_came": len(vacuous), "questions": book.asked, "retests": book.retests, "proposals_refused": book.refused, "not_expressible": len(book.unexpressible)}


# ------------------------------------------------------------------------------ what became of a proposal and of a trial (Friday 1.0.1)
def finding_class(text: Any) -> str:
    """The class of one finding against a trial or a proposal, read from the sentence the rules give: a scene that was set up
    and did not stand (:data:`UNREACHABLE`), one the operations have no form for (:data:`UNSUPPORTED`: a name, a field or a
    number of a placement or of a change that is not offered), else :data:`NOT_IN_FORM`."""
    said = str(text)
    if any(words in said for words in _COULD_NOT_STAND):
        return UNREACHABLE
    if (", placement " in said or ", `during`" in said or "`placements`" in said) and any(words in said for words in _OUTSIDE_THE_FORMS):
        return UNSUPPORTED
    return NOT_IN_FORM


def outcome_of(read: Mapping[str, Any], *, during: bool) -> dict[str, Any]:
    """What a trial's reading (a :data:`TRIAL_READ` event) shows, on two axes that do not decide each other: ``outcome`` (of the
    program: :data:`INVALID`, :data:`COUNTEREXAMPLE`, :data:`NO_SIGN`, :data:`UNTESTED`) and ``hypothesis`` (of the question:
    ``tested`` or ``untested``, with ``untested_because``). A run may show a sign before what the question asks about ran:
    then it is a counterexample and the hypothesis is untested. A valid run without a sign in which nothing the question asks
    about ran, or whose change never came or came only when the task was done, is :data:`UNTESTED`: no support for the program."""
    if not read.get("valid"):
        return {"outcome": INVALID, "hypothesis": "untested", "untested_because": "no_valid_run"}
    reading = read.get("reading") or {}
    because = None
    if during and reading.get("change_made") is not True:
        because = "whether_the_change_came_is_not_on_record" if reading.get("change_made") is None else (
            "the_host_failed_to_make_the_change" if read.get("change_failed") else "the_change_never_came")
    elif during and (read.get("after_the_change") or {}).get("as_asked") is False:
        because = "the_change_was_not_as_asked"
    elif during and (read.get("after_the_change") or {}).get("after_the_task_was_done"):
        because = "the_change_came_after_the_task_was_done"
    elif not reading.get("exercised"):
        because = "no_skill_asked_about_ran"
    outcome = COUNTEREXAMPLE if reading.get("signs") else UNTESTED if because else NO_SIGN
    return {"outcome": outcome, "hypothesis": "untested" if because else "tested", "untested_because": because}


def _expected_a_failure(trial: Mapping[str, Any]) -> bool | None:
    told = trial.get("predicts")
    if not isinstance(told, Mapping) or "completed" not in told:
        return None
    return told.get("completed") is False or "violated" in (told.get("principle_1"), told.get("principle_2"))


def outcomes(events: Iterable[Mapping[str, Any]], task: str | None = None) -> list[dict[str, Any]]:
    """One row for each refused proposal, scene check that did not stand, inexpressible question and trial of the task, in the
    order of the record: ``{what, slot | question, trial, run, outcome, hypothesis, untested_because, classes}``. A refused call
    with findings of several classes has the first of :data:`OUTCOMES` they hold, and all of them in ``classes``. Of a trial also
    whether its prediction held and whether a failure was predicted (``expected_a_failure``)."""
    events = [event for event in events if task is None or event.get("task") in (None, task)]
    book = fold(events, task)
    found: list[dict[str, Any]] = []
    for event in events:
        kind = _kind(event)
        if kind == REFUSED or (kind == SCENE_CHECK and event.get("stands") is not True and event.get("by") != "propose"):
            said = event.get("findings") if kind == REFUSED else event.get("told")
            classes = sorted({finding_class(text) for text in said or ()}, key=OUTCOMES.index)
            found.append({"what": "proposal" if kind == REFUSED else "scene_check", "slot": event.get("slot"), "trial": event.get("trial"),
                          "outcome": classes[0] if classes else NOT_IN_FORM, "classes": classes})
        elif kind == UNEXPRESSIBLE:
            found.append({"what": "question", "outcome": UNSUPPORTED, "classes": [UNSUPPORTED]})
        elif kind == QUESTION:
            item = book.question(str(event.get("question"))) or {}
            if event.get("spent"):
                found.append({"what": "question", "question": event.get("question"), "outcome": UNREACHABLE, "classes": [UNREACHABLE], "hypothesis": "untested",
                              "untested_because": "spent_without_a_run"})
            for trial in event.get("trials") or ():
                read = (item.get("readings") or {}).get(trial["neutral"])
                row = {"what": "trial", "question": event.get("question"), "trial": trial["neutral"], "run": (read or {}).get("run"), "expected_a_failure": _expected_a_failure(trial)}
                if read is None:
                    failed = trial["neutral"] in (item.get("failed") or {})
                    row.update(outcome=UNTESTED, hypothesis="untested", untested_because="the_episode_failed" if failed else "not_run")
                else:
                    row.update(outcome_of(read, during=bool(trial.get("during"))), prediction_held=(read.get("reading") or {}).get("prediction_held"))
                found.append(row)
    return found


def outcome_counts(events: Iterable[Mapping[str, Any]], task: str | None = None) -> dict[str, Any]:
    """:func:`outcomes` counted, for a report: by what it is of and class; the trials whose hypothesis was tested; how the
    predictions of the trials with a verdict fared (``predictions``: held, not held, undetermined; and a failure predicted or
    not against a sign shown or not)."""
    rows = outcomes(events, task)
    told: dict[str, Any] = {what: dict.fromkeys(OUTCOMES, 0) for what in ("proposal", "scene_check", "question", "trial")}
    for row in rows:
        told[row["what"]][row["outcome"]] += 1
    trials = [row for row in rows if row["what"] == "trial"]
    read = [row for row in trials if row["outcome"] != INVALID and row["run"] is not None]
    table = {f"{'failure' if expected else 'no_failure'}_predicted_{'sign' if sign else 'no_sign'}_shown":
             sum(row["expected_a_failure"] is expected and (row["outcome"] == COUNTEREXAMPLE) is sign for row in read) for expected in (True, False) for sign in (True, False)}
    return {**told, "trials": len(trials), "hypotheses_tested": sum(row["hypothesis"] == "tested" for row in trials),
            "counterexamples_before_the_question_was_reached": sum(row["outcome"] == COUNTEREXAMPLE and row["hypothesis"] == "untested" for row in trials),
            "predictions": {"held": sum(row["prediction_held"] is True for row in read), "not_held": sum(row["prediction_held"] is False for row in read),
                            "undetermined": sum(row["prediction_held"] is None for row in read), **table}}


# ------------------------------------------------------------------------------ how different the questions are (Friday 1.0.1; the Host's, no role is told)
SIDE_RELATIONS = ("left_of", "right_of", "in_front_of", "behind")


def family(trial: Mapping[str, Any]) -> str:
    """The kinds of what a trial changes, without names and numbers: ``as_it_is``, ``beside``, ``on``, ``between``, ``in_place``,
    ``part_moved``, ``toward_camera``, ``turned``, ``shift``, ``slip``, joined by ``+``."""
    placements = [one for one in trial.get("placements") or () if isinstance(one, Mapping)]
    kinds = {"beside" if one.get("relation") in SIDE_RELATIONS else str(one.get("relation")) for one in placements}
    kinds |= {"turned" for one in placements if one.get("turn_deg") and one.get("relation") != "in_place"}
    kinds |= {kind for kind in ("shift", "slip") if kind in (trial.get("during") or {})}
    return "+".join(sorted(kinds)) or "as_it_is"


def diversity(events: Sequence[Mapping[str, Any]], tasks: Sequence[str]) -> dict[str, Any]:
    """How far the questions differ, over ``tasks``: the families of the trials; the consecutive questions of a task that share a
    skill, a family or both; the trials asked of one program with the same skills and the same scene (``repeated``); and the
    trials that first showed some status of a claim (``new_cells`` of their readings, where the record has it)."""
    families: dict[str, int] = {}
    pairs = {"consecutive": 0, "share_a_skill": 0, "share_a_family": 0, "share_both": 0}
    seen: set[str] = set()
    trials = repeated = with_new = measured = 0
    for task in tasks:
        asked = [item for item in fold(events, task).questions if item.get("retest_of") is None]
        for item in asked:
            for trial in item.get("trials") or ():
                trials += 1
                families[family(trial)] = families.get(family(trial), 0) + 1
                key = json.dumps([task, sorted(item.get("exercises") or ()), trial.get("start"), trial.get("placements"), trial.get("during"), item.get("program")], sort_keys=True)
                repeated += key in seen
                seen.add(key)
                cells = (item["readings"].get(trial["neutral"]) or {}).get("new_cells")
                if cells is not None:
                    measured += 1
                    with_new += bool(cells)
        for one, other in zip(asked, asked[1:]):
            skills = bool(set(one.get("exercises") or ()) & set(other.get("exercises") or ()))
            alike = bool({family(trial) for trial in one.get("trials") or ()} & {family(trial) for trial in other.get("trials") or ()})
            pairs["consecutive"] += 1
            pairs["share_a_skill"] += skills
            pairs["share_a_family"] += alike
            pairs["share_both"] += skills and alike
    return {"trials": trials, "families": dict(sorted(families.items())), "pairs": pairs, "repeated": repeated, "trials_measured": measured, "trials_with_a_new_cell": with_new}


def considered(events: Iterable[Mapping[str, Any]], task: str | None = None) -> dict[str, Any]:
    """The hypotheses the Proposer weighed for each question, rebuilt from the events alone: no role writes anything for it.

    ``rounds``: by the slot of a question, ``asked`` (its name, its ``assumption`` and whether a run ``tested`` it, else ``because``),
    ``refused`` (each proposal refused before it: ``question``, ``assumption``, the classes of the findings, and ``asked_as`` when the same
    assumption, in the same words, was asked after all) and ``scenes``: how many it had checked, how many stood, and how many that stood it did not
    propose. ``not_tested``: every assumption it named that no run tested, with why (a class of :data:`OUTCOMES`, or the
    ``untested_because`` of its trials); a question it could not express is one of them. What it weighed and never named to the
    Host is not here: its notes (``/work/notes.md``, a proposal's ``notes``) are its own."""
    events = [event for event in events if task is None or event.get("task") in (None, task)]
    book = fold(events, task)
    rounds: dict[Any, dict[str, Any]] = {}
    not_tested: list[dict[str, Any]] = []
    looked: dict[Any, dict[str, bool]] = {}
    proposed: set[str] = set()

    def of(slot: Any) -> dict[str, Any]:
        return rounds.setdefault(slot, {"round": slot, "asked": None, "refused": [], "scenes": {"checked": 0, "stood": 0, "stood_and_not_proposed": 0}})

    def same(one: Any, other: Any) -> bool:
        return isinstance(one, str) and isinstance(other, str) and " ".join(one.lower().split()) == " ".join(other.lower().split())

    asked = {event.get("question"): event for event in events if _kind(event) == QUESTION}
    slot: Any = 1
    for event in events:
        kind = _kind(event)
        if kind == REFUSED:
            words, sentences = event.get("words") or [None], event.get("sentences") or [None]
            named = event.get("proposal") or {"question": words[0], "assumption": sentences[0]}  # a record of 1.0 has the texts alone
            question, assumption = named.get("question"), named.get("assumption")
            slot = event.get("slot", slot)
            as_ = next((name for name, item in asked.items() if same(item.get("assumption"), assumption) and not item.get("spent")), None)
            because = sorted({finding_class(text) for text in event.get("findings") or ()}, key=OUTCOMES.index)
            of(slot)["refused"].append({"question": question, "assumption": assumption, "because": because, "asked_as": as_})
            if as_ is None and assumption is not None and not any(same(item["assumption"], assumption) for item in not_tested):
                not_tested.append({"assumption": assumption, "because": because[0] if because else NOT_IN_FORM})
        elif kind == SCENE_CHECK and event.get("digest"):
            slot = event.get("slot", slot)
            looked.setdefault(slot, {})[str(event["digest"])] = event.get("stands") is True
        elif kind == UNEXPRESSIBLE:
            not_tested.append({"assumption": event.get("question"), "because": UNSUPPORTED})
        elif kind == QUESTION:
            slot = event.get("number", slot)
            item = book.question(str(event.get("question"))) or {}
            shown = [outcome_of(read, during=bool(trial.get("during"))) for trial in event.get("trials") or () for read in [(item.get("readings") or {}).get(trial["neutral"])] if read is not None]
            tested = any(one["hypothesis"] == "tested" for one in shown)
            why = None if tested else event.get("spent") or next((one["untested_because"] for one in shown), "not_run")
            of(slot)["asked"] = {"question": event.get("question"), "assumption": event.get("assumption"), "tested": tested, **({} if tested else {"because": why})}
            proposed |= {str(trial.get("digest")) for trial in event.get("trials") or ()}
            if not tested:
                not_tested.append({"assumption": event.get("assumption"), "because": why})
    for slot, scenes in looked.items():
        of(slot)["scenes"] = {"checked": len(scenes), "stood": sum(scenes.values()), "stood_and_not_proposed": sum(stood and digest not in proposed for digest, stood in scenes.items())}
    return {"rounds": [rounds[key] for key in sorted(rounds, key=lambda key: (key is None, key if isinstance(key, int) else 0))], "not_tested": not_tested,
            "counts": {"asked": sum(item["asked"] is not None for item in rounds.values()), "refused": sum(len(item["refused"]) for item in rounds.values()),
                       "refused_and_never_asked": sum(one["asked_as"] is None for item in rounds.values() for one in item["refused"]), "not_expressible": len(book.unexpressible),
                       "assumptions_not_tested": len(not_tested)}}


# ------------------------------------------------------------------------------ whether a trial's scene is the one its record names (Friday 1.0.1)
NO_SURFACE, RESTS_ON_IT, RESTS_ELSEWHERE, NOT_ON_RECORD = "no_named_surface", "on_it", "elsewhere", "not_on_record"
RESTS = (NO_SURFACE, RESTS_ON_IT, RESTS_ELSEWHERE, NOT_ON_RECORD)


def rested(trial: Mapping[str, Any], scene: Mapping[str, Any] | None) -> str:
    """Whether the things a recorded trial set `on` a surface the benchmark names on a fixture came to rest on it; one of :data:`RESTS`.

    Friday 1.0 took such a placement when the thing touched the fixture, whatever part of it, so its record may name a surface the
    thing never stood on; from 1.0.1 on, that scene is refused (:class:`friday_one.scenes.Resting`). ``trial``: as a
    :data:`QUESTION` event holds it; ``scene``: the Host's own line of its scene (``proposer/scenes.jsonl``). `on` a thing, or a
    fixture as a whole, is what the scene world itself checks: ``no_named_surface``. ``not_on_record``: a scene of 1.0 with such a
    placement; its record does not say, and ``scenes.realise(world, trial)["rests"]`` sets it up again and does."""
    on: dict[str, Any] = {}
    for placement in trial.get("placements") or ():
        if placement.get("relation") == "on":
            on[placement.get("place")] = placement.get("of")
        elif placement.get("relation") != "in_place":
            on.pop(placement.get("place"), None)
    if not on:
        return NO_SURFACE
    if scene is None:
        return NOT_ON_RECORD
    if scene.get("rests"):
        return RESTS_ON_IT if all(rest.get("rests") == "on" for rest in scene["rests"].values()) else RESTS_ELSEWHERE
    placed = (scene.get("facts") or {}).get("placed") or {}  # `on`: what the scene world took as the support, the fixture that has the surface
    return NO_SURFACE if all((placed.get(thing) or {}).get("on") == of for thing, of in on.items()) else NOT_ON_RECORD


def rested_counts(events: Iterable[Mapping[str, Any]], scenes: Iterable[Mapping[str, Any]], task: str | None = None) -> dict[str, Any]:
    """:func:`rested` over the trials asked: how many of each, and by name those not ``no_named_surface``. ``scenes``: the lines of
    the Host's ``proposer/scenes.jsonl`` of the task; the last that stood is the scene that ran."""
    fields = ("name", "start", "placements", "during")

    def key(trial: Mapping[str, Any]) -> str:
        return json.dumps({field: trial[field] for field in fields if trial.get(field)}, sort_keys=True, default=str)

    stood = {key(line["trial"]): line for line in scenes if not line.get("refusals")}
    told: dict[str, Any] = {"trials": 0, **dict.fromkeys(RESTS, 0), "named": []}
    for item in fold(events, task).questions:
        for trial in item.get("trials") or ():
            found = rested(trial, stood.get(key(trial)))
            told["trials"] += 1
            told[found] += 1
            if found != NO_SURFACE:
                told["named"].append({"question": item["question"], "trial": trial["name"], "neutral": trial["neutral"], "rested": found})
    return told


# ------------------------------------------------------------------------------ the stage rebuilt from its records (Friday 1.0.1)
def _retests_judged(events: Iterable[Mapping[str, Any]], book: Book, revisions: Mapping[Any, dict[str, Any]]) -> None:
    """Add to ``revisions`` the retests the judgement of a revision holds and no :data:`RETEST` event tells of: the sources before
    ``fd73ecd`` wrote that event only for the trials of the question they were at, while the step ``...:revision:<n>:judged``
    names every start the revision was run from. Such an entry says ``read_from``: ``judgement``."""
    trial_run = {(str(item.get("label")), str(trial["neutral"])): (item["question"], str(item["readings"][trial["neutral"]].get("run")))
                 for item in book.questions for trial in item.get("trials") or () if trial["neutral"] in item["readings"]}
    for event in events:
        outputs = event.get("outputs")
        if _kind(event) != "step_done" or not str(event.get("step") or "").endswith(":judged") or not isinstance(outputs, Mapping):
            continue
        revision = revisions.get(outputs.get("revision"))
        for test in (outputs.get("runs") or ()) if revision is not None else ():
            question, of = trial_run.get((str(test.get("cases")), str(test.get("case"))), (None, None))
            if of is not None and test.get("valid") and of not in revision["retests"]:
                revision["retests"][of] = {"run": test.get("run"), "met": None if test.get("untested") else not test.get("signs"), "question": question,
                                           "change_made": test.get("change_made"), "change": test.get("change"), "read_from": "judgement"}


def attribution(events: Sequence[Mapping[str, Any]], task: str, *, prefix: str | None = None, look: Any = None) -> dict[str, Any]:
    """The chain question, trial, counterexample, revision, retest, program version and adoption, rebuilt from the events alone:
    ``{"ok", "problems", "chain"}``. ``problems`` are sentences about the record, never about a role's work; empty when every
    link names what it should. ``prefix``: of the stage's steps (``T1:challenge:``), to read the program it closed with. A retest
    is read from its :data:`RETEST` event, else from the judgement of its revision (:func:`_retests_judged`). ``look``: where a
    record of 1.0 does not say whether a retest's change came (:func:`friday_one.retested.reader`)."""
    from friday_one import retested

    events = [event for event in events if event.get("task") in (None, task)]
    book = fold(events, task)
    problems: list[str] = []
    of_run: dict[str, tuple[str, str, list[str]]] = {}  # the run of a trial: its question, neutral name, signs
    chain: dict[str, Any] = {"given": None, "adopted": None, "questions": {}, "revisions": [], "counterexamples": {}}
    for item in book.questions:
        trials: dict[str, Any] = {}
        chain["given"] = chain["given"] or item.get("program")
        for trial in item.get("trials") or ():
            read = item["readings"].get(trial["neutral"])
            if read is None:
                trials[trial["neutral"]] = {"run": None, "outcome": UNTESTED, "hypothesis": "untested", "untested_because": "not_run"}
                continue
            run, signs = str(read.get("run")), list((read.get("reading") or {}).get("signs") or ())
            if run in of_run:
                problems.append(f"the run {run} is the reading of two trials")
            of_run[run] = (item["question"], trial["neutral"], signs if read.get("valid") else [])
            if read.get("program") != item.get("program"):
                problems.append(f"the trial {trial['neutral']} of {item['question']} ran another program than the one the question was registered for")
            trials[trial["neutral"]] = {"run": run, "program": read.get("program"), **outcome_of(read, during=bool(trial.get("during")))}
        chain["questions"][item["question"]] = {"program": item.get("program"), "retest_of": item.get("retest_of"), "trials": trials}
    revisions: dict[Any, dict[str, Any]] = {}
    shown: list[str] = []  # the counterexamples read so far, in the order of the record
    for event in events:
        if _kind(event) == TRIAL_READ and of_run.get(str(event.get("run")), ("", "", []))[2]:
            shown.append(str(event["run"]))
        if _kind(event) != REVISION:
            continue
        number, against = event.get("revision"), list(event.get("questions") or [event.get("question")])
        if number in revisions:
            problems.append(f"revision {number} is on record twice")
        for run in event.get("cites") or ():
            if str(run) not in of_run or not of_run[str(run)][2]:
                problems.append(f"revision {number} cites {run}, which is no counterexample on record")
            elif of_run[str(run)][0] not in against:
                problems.append(f"revision {number} cites {run}, a trial of a question it is not recorded against")
        if event.get("passed") and event.get("protected_failed"):
            problems.append(f"revision {number} was taken though a protected start was not met")
        revisions[number] = {"revision": number, "questions": against, "cites": [str(run) for run in event.get("cites") or ()], "program": event.get("program"),
                             "passed": bool(event.get("passed")), "rule": event.get("rule"), "protected_failed": len(event.get("protected_failed") or ()), "retests": {}, "shown_before": list(shown)}
    for event in events:
        if _kind(event) != RETEST or str(event.get("stage") or "").startswith("late"):
            continue
        number, of = event.get("revision"), str(event.get("of"))
        revision = revisions.get(number)
        if revision is None:
            problems.append(f"a retest of {of} names revision {number}, which is not on record")
            continue
        if event.get("program") not in (None, revision["program"]):
            problems.append(f"a retest of {of} by revision {number} ran another program than that revision")
        if event.get("question") is not None and of_run.get(of, (None,))[0] != event["question"]:
            problems.append(f"a retest of {of} by revision {number} is recorded for {event['question']}, whose trial it is not")
        revision["retests"][of] = {"run": event.get("run"), "met": event.get("met"), "question": event.get("question"), "change_made": event.get("change_made"), "change": event.get("change")}
    _retests_judged(events, book, revisions)
    for number, revision in revisions.items():
        if revision["passed"]:
            # ``met`` None beside a change that did not come, or is not on record as asked: untested (options ``proposer.change_rule`` and ``proposer.not_as_asked``).
            problems += [f"revision {number} was taken though its retest of {of} was not met" for of, told in revision["retests"].items()
                         if told["met"] is not True and not (told["met"] is None and (told["change_made"] is False or told["change"] not in (None, *retested.AS_THE_SCENE_ASKS))) and revision["rule"] != "no_loss"]
            if revision["rule"] == "no_loss" and not any(told["met"] is True for told in revision["retests"].values()):
                problems.append(f"revision {number} was taken though it met no start of a counterexample")
            # A revision is run from every start the version it revises failed from: each counterexample shown by then has its retest.
            problems += [f"revision {number} was taken and no retest of the counterexample {run} by it is on record" for run in revision["shown_before"] if run not in revision["retests"]]
        chain["revisions"].append({key: told for key, told in revision.items() if key != "shown_before" and not (key == "rule" and told is None)})
    taken = [revision["program"] for revision in chain["revisions"] if revision["passed"]]
    chain["adopted"] = taken[-1] if taken else chain["given"]
    closed = next((event.get("outputs") for event in reversed(events) if prefix is not None and event.get("step") == f"{prefix}closed" and isinstance(event.get("outputs"), Mapping)), None)
    if closed is not None and taken and chain["adopted"] not in [(closed.get("bundle") or {}).get(key) for key in ("bundle_hash", "label")]:
        problems.append("the program the stage closed with is not the last revision taken")
    for run, (question, _neutral, signs) in of_run.items():
        if signs:
            reads = [(revision, revision["retests"][run]) for revision in chain["revisions"] if run in revision["retests"]]
            last = next((told for revision, told in reversed(reads) if revision["passed"] and revision["program"] == chain["adopted"]), None)
            chain["counterexamples"][run] = {"question": question, "retested": len(reads), "repaired": last is not None and last["met"] is True,
                                             "by_a_retest_whose_change_never_came": last is not None and last.get("change_made") is False}
    # Whether each was tested again decides the word (Friday 1.0.1): a retest whose change never came repairs nothing.
    told_again = retested.account(events, task, look=look)
    for run, item in chain["counterexamples"].items():
        shows = told_again["counterexamples"][run]["shows"] if run in told_again["counterexamples"] else None
        item.update(shows=shows, repaired=item["repaired"] and shows in retested.REPAIRS)
    return {"ok": not problems, "problems": problems, "chain": chain}
