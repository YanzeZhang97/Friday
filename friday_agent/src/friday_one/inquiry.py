"""A Curator's question to the Host (Friday 1.0.1, option ``inquiry.question``): from the records, or by one comparison under a change on record.

Framework 0.60.0 let a Curator ask the Proposer one question a task (``cycle_five.CURATOR_REQUEST``): a new Proposer session
designed scenes, the program as it ran and the copy adapted to the candidate were run in each, and the results came back in a
further Curator session: a session for every request, also for one the records alone answered. Friday 1.0 has nothing in
its place. This module restores the question without the session:

1. **The question carries its decision.** ``inquire`` names an entry, the kind of the question (a condition, an effect, a
   counterexample, the scope), the decision it bears on, what the Curator does if it holds, what it does if it fails, and which
   of the two it does if the question stays open. A question whose two answers lead to the same act is not taken: its answer
   could change nothing (the rule of value, part one).
2. **The records first.** The Host reads the ledger rows of that entry version (never a held-back start's) in the situation
   asked. A contradiction on record answers ``fails``; with a start named, a supporting row from that start answers ``holds``.
   No run, no token beyond the call.
3. **One run where a run can tell.** Under ``investigate``, where the records do not answer: among the changes of the scene
   that are on record for the copy's task (the scenes of its Proposer, already designed and paid for), those under which the
   task's frozen program has a valid run without a sign are the only ones where a difference would be the candidate's (the
   rule of value, part two: the gate's eligibility, carried to changed scenes). The copy that uses the entry is run from that
   same start under that same change by the gate's own reading (one repeat when it does not meet), inside the round's
   allowance and this module's bounds (:data:`EPISODES_PER_ROUND`, :data:`QUESTIONS_PER_ROUND`).
4. **The answer is a record, not evidence for a label.** ``curator_question`` and ``curator_question_answered`` in the task's
   log, a line in ``<store>/curation/inquiry.jsonl``: the entry, its version, the copy and its bundle, the claim, the runs, for a
   skill the bindings of its executed steps and whether its predicted effects were confirmed, the answer, and whether it
   differs from what the Curator would have done without it. Nothing is ingested: no label moves by it.

A question nothing on record can answer stays ``open`` (:func:`open_questions`): the place for a new change of the scene is the
existing conversation of the Proposer of a later task whose program takes the entry, which costs no session.

**What a run under a change the Host makes during the episode shows** is read by the framework's one reader of it,
:mod:`friday_one.retested` (``recovered``: the change came and the run shows no sign; ``avoided``: valid, no sign, and the change
never came, so the task was completed without the disturbance and recovery under it stays unverified; ``not_tested``,
``not_known``, ``no_valid_run``: the run shows neither). This module has no second set of words and no second reader
(:func:`change_of_run` is ``retested.read``; :func:`retest_reading` is ``retested.shows``). **What a run is evidence of**, for the
program that ran or against it, is that module's one answer per run (``retested.counts``, :func:`run_counts`): this module reads
neither a run's outcome nor its change to decide it. Two things are this module's own. A question is about the entry UNDER the
change, so a copy's run counts for the entry only by the strict term (the change on record as having come as asked), whatever the
campaign's ``proposer.change_rule``; the campaign's ``proposer.not_as_asked`` is taken as it is. And a difference between the two
runs is the candidate's only where the copy was asked no more than the frozen program was (:func:`comparison_reading`). One case
the Host's summary tells apart is kept apart: a change that did not come because the Host's attempt to make it FAILED
(``perturbation.error``; the Host's ``registered_change`` then reads ``failed:<name>``; the reader's words for it are
``retested.BY_ITS_FAILURE``) is ``not_tested``, never ``avoided``, and to a question evidence of nothing: the program avoided nothing.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_one import methods
from friday_one.curation import store as st

OPTION = "inquiry.question"
KINDS = ("condition", "effect", "counterexample", "scope")
DECISIONS = ("abstraction", "publication", "verification", "scope")
OTHERWISE = ("as_if_holds", "as_if_fails")
STATES = ("answered_from_records", "investigated", "refused", "open")
ANSWERS = ("holds", "fails", "mixed", "not_shown")
QUESTIONS_PER_ROUND = 2  # questions of a round that may be answered by a run
EPISODES_PER_ROUND = 4  # episodes of a round's allowance that questions may use
QUESTION = "curator_question"
ANSWERED = "curator_question_answered"
FILE = "inquiry.jsonl"
UNDER_A_CHANGE = "under_a_change"  # the gate's key for the purpose a copy is run under from a scene a trial was made in: the Host's retest of a changed program
NOT_EVIDENCE = "none: an answer is not evidence for a label"


def value(campaign: Any) -> str:
    return str(methods.value(campaign, OPTION))


# ---------------------------------------------------------------------------------------------- what a run under a change shows
def host_error(run: Any) -> str | None:
    """The name of what was raised when the Host tried to make the change of ``run``'s scene and failed (``perturbation.error`` of the
    Host's summary, read by ``friday_one.host_changes``); None: the change was made, the Host did not fail, or nothing says."""
    from friday_one import host_changes

    record = host_changes._record(run)
    return None if record is None or record.get("applied") is not None or not record.get("error") else str(record["error"])


def change_of_run(asks: Any, run: Any, host_dir: Any, *, look: Any = None, completed: Any = None, violated: Any = False) -> dict[str, Any]:
    """The change of one run, by the framework's one reader (:func:`friday_one.retested.read`): ``{"change", "said_by", "error"}``.
    ``change`` is the word :func:`friday_one.retested.read` gives, whatever its words are; ``look``: a reader of a campaign's files
    (:func:`friday_one.retested.reader`), without which nothing is read of a scene that asks, and nothing is claimed of it.
    ``error``: :func:`host_error`, asked only of a change that did not come."""
    from friday_one import retested

    change, said_by, _after = retested.read(asks, {}, run, host_dir, look=look, completed=completed, violated=violated)
    error = host_error(SimpleNamespace(host_dir=host_dir)) if change in (retested.DID_NOT_COME, *retested.BY_ITS_FAILURE) and host_dir else None
    return {"change": change, "said_by": said_by, "error": error}


def retest_reading(*, valid: Any, signs: Any, change: str, error: Any = None) -> str:
    """One run of a program from a start, read once: :func:`friday_one.retested.shows` over the ``change`` of the run
    (:func:`change_of_run`), with the one case kept apart: a valid run whose change did not come and whose Host names an
    ``error`` of its own is ``not_tested``, with or without a sign."""
    from friday_one import retested

    if valid and change == retested.DID_NOT_COME and error:
        return retested.NOT_TESTED
    return retested.shows(valid=valid, signs=signs, change=change)


def run_counts(side: Mapping[str, Any], *, strict: bool, void: bool = False) -> str | None:
    """What one run is evidence of, for the program that ran or against it (``retested.FOR``, ``retested.AGAINST``; None: neither): the
    framework's one answer per run (:func:`friday_one.retested.counts`) over ``side``, ``{"valid", "signs", "change": change_of_run}``.
    ``strict`` and ``void`` are its two terms (the options ``proposer.change_rule`` ``must_come`` and ``proposer.not_as_asked``
    ``void``). Neither, too, where the Host itself failed to make the change (:func:`host_error`)."""
    from friday_one import retested

    change = side.get("change") or {}
    if change.get("error"):
        return None
    return retested.counts(valid=side.get("valid"), signs=side.get("signs"), change=str(change.get("change") or retested.NOT_ASKED), strict=strict, void=void)


def comparison_reading(*, original: Mapping[str, Any], candidate: Mapping[str, Any], void: bool = False) -> dict[str, Any]:
    """The frozen program and the copy from one start under one change: ``original`` / ``candidate``: ``{"valid", "signs",
    "change": change_of_run}``; the candidate also the gate's ``reading`` (preserved | lost | not_tested | undetermined). ``void``:
    the campaign's ``proposer.not_as_asked`` ``void``.
    ``{"reading", "answer", "original", "candidate", "changes", "under_the_change", "counts"}``: ``original`` and ``candidate`` are
    words of :func:`retest_reading`, ``changes`` the two words of the change as the reader gave them, ``under_the_change`` in which
    of the two runs it is on record as made as asked (``both``, ``original_only``, ``candidate_only``, ``neither``; ``none_asked``),
    ``counts`` what each run counts as for a question (:func:`run_counts` by the strict term).

    What a run counts as is :func:`run_counts`, never this function's own reading of an outcome. The frozen program's run is a
    control when it counts for that program by the rule of 1.0; when it counts against it the reading is ``original_failed``, and
    in both other cases nothing is said of the candidate. ``preserved`` answers ``holds`` only when the copy's run counts for it
    by the strict term: a copy that met without the change as asked is ``avoided`` (or the reader's other word), which says
    nothing of the entry under it. ``lost`` answers ``fails`` only when the copy's run counts against it and the difference is
    the candidate's, the copy having been asked no more than the frozen program was: none asked; nothing came in its run; or the
    change came as asked in both. Otherwise ``undetermined``."""
    from friday_one import retested

    def word(side: Mapping[str, Any]) -> str:
        return str((side.get("change") or {}).get("change") or retested.NOT_ASKED)

    def read(side: Mapping[str, Any]) -> str:
        return retest_reading(valid=side.get("valid"), signs=side.get("signs"), change=word(side), error=(side.get("change") or {}).get("error"))

    one, other, changes = read(original), read(candidate), (word(original), word(candidate))
    made = (changes[0] == retested.MADE, changes[1] == retested.MADE)
    under = "none_asked" if all(change == retested.NOT_ASKED for change in changes) else {
        (True, True): "both", (True, False): "original_only", (False, True): "candidate_only", (False, False): "neither"}[made]
    evidence = run_counts(candidate, strict=True, void=void)
    told = {"original": one, "candidate": other, "changes": {"original": changes[0], "candidate": changes[1]}, "under_the_change": under,
            "counts": {"original": run_counts(original, strict=True, void=void), "candidate": evidence}}
    control = run_counts(original, strict=False, void=void)  # by the rule of 1.0: the frozen program met from there, whatever became of its change
    if control != retested.FOR:
        return {"reading": "original_failed" if control == retested.AGAINST else "undetermined", "answer": "not_shown", **told}
    reading = str(candidate.get("reading") or "undetermined")
    asked_no_more = changes[1] in (retested.NOT_ASKED, retested.DID_NOT_COME) or all(made)
    if reading == "lost" and not (evidence == retested.AGAINST and asked_no_more):
        reading = "undetermined"
    elif reading == "preserved" and evidence != retested.FOR:
        reading = other if other not in retested.REPAIRS else retested.NOT_TESTED
    answer = "fails" if reading == "lost" else "holds" if reading == "preserved" else "not_shown"
    return {"reading": reading, "answer": answer, **told}


# ---------------------------------------------------------------------------------------------- the question
def _norm(text: Any) -> str:
    return " ".join(str(text or "").lower().split()).strip(" .")


def question_key(round_: str, entry: str, version: str, kind: str, claim: str | None, start: str | None, decision: str, acts: Sequence[Any] = ()) -> str:
    """One question of one round: asked again in the same words about the same version it is the same question (and is not run
    again); with other acts under its answers it is another (a question refused for leading to one act may be asked properly)."""
    return hashlib.sha256(json.dumps([round_, entry, version, kind, claim or "", start or "", decision, [_norm(act) for act in acts]]).encode("utf-8")).hexdigest()[:16]


def worth(*, if_holds: Any, if_fails: Any) -> str | None:
    """The rule of value, part one: why the question is not taken, or None. Its two answers must lead to different acts."""
    if not _norm(if_holds) or not _norm(if_fails):
        return "what_you_will_do_under_each_answer_is_said"
    if _norm(if_holds) == _norm(if_fails):
        return "the_two_answers_lead_to_the_same_act"
    return None


def changes(answer: str, otherwise: str) -> bool:
    """Whether the answer differs from what the Curator said it would do with the question open."""
    return (answer == "fails" and otherwise == "as_if_holds") or (answer == "holds" and otherwise == "as_if_fails")


def from_records(rows: Sequence[Mapping[str, Any]], *, start: str | None) -> dict[str, Any]:
    """The answer of the rows on record (each ``{"polarity", "run", "task", "start", "claim", "row"}``, held-back ones left
    out by the caller): a contradiction answers ``fails`` (``mixed`` when the same situation also has support); with ``start``
    named, support from that start answers ``holds``; a question about no one start is not answered by support alone."""
    here = [row for row in rows if start is None or str(row.get("start")) == start]
    against = [row for row in here if row.get("polarity") == "-"]
    support = [row for row in here if row.get("polarity") == "+"]
    answer = None
    if against:
        answer = "mixed" if support and start is not None else "fails"
    elif support and start is not None:
        answer = "holds"
    return {"answer": answer, "supports": len(support), "contradictions": len(against), "runs": list(dict.fromkeys(str(row.get("run")) for row in [*against, *support]))[:8],
            "rows": [str(row.get("row")) for row in [*against, *support]][:8]}


def interventions(events: Sequence[Mapping[str, Any]], task: str, program: str | None, *, signs_of: Callable[[Mapping[str, Any]], list[str]] | None = None,
                  look: Any = None) -> list[dict[str, Any]]:
    """The changes of the scene on record for ``task`` under which its frozen program ``program`` has a valid run: the newest
    such run a start (a Proposer's trial of that program, or the Host's retest of it), with its signs and the change of that run
    (:func:`change_of_run`; whether a scene asks for one is the Proposer's question's to say, as the challenge stage reads it).
    ``[{start, word, run, signs, change}]`` in the order the starts were first run."""
    from friday_one import questions, stage_challenge
    from friday_one.events import fold
    from friday_one.repair import _signs, _start_word

    read = signs_of or _signs
    asks = stage_challenge._asks_a_change(questions.fold(events, task))
    found: dict[str, dict[str, Any]] = {}
    for sid, outputs in fold(events).done_with("run:"):
        start = outputs.get("start") or {}
        if not (sid.startswith("run:proposer:") or sid.startswith("run:host:")) or not start.get("scene") or start.get("task") != task:
            continue
        if not outputs.get("formal") or not outputs.get("valid") or outputs.get("bundle_hash") != program:
            continue
        record = outputs.get("run") or {}
        found[_start_word(start)] = {"start": start, "word": _start_word(start), "run": record.get("name"), "signs": read(outputs),
                                     "change": change_of_run(tuple(str(part) for part in start["scene"]) in asks, record.get("name"), record.get("host_dir"), look=look,
                                                             completed=outputs.get("completed"))}
    return list(found.values())


@dataclasses.dataclass
class Desk:
    """What the Host answers a round's questions with: the mode, the round's task and log, where the Host's records are, the logs
    of the campaign's tasks (read-only), and the file of questions and answers the store keeps."""

    mode: str
    task: str
    log: Any
    run_root: Path
    notes: Path
    events_of: Callable[[str], Sequence[Mapping[str, Any]]]
    held_out: Callable[[Any], bool] = lambda start: False
    look: Any = None  # the reader of a run's change over the campaign's files (``friday_one.retested.reader``); None: nothing is read
    void: bool = False  # the campaign's ``proposer.not_as_asked`` ``void``: a run whose change came and was not as asked is no evidence

    def lines(self) -> list[dict[str, Any]]:
        return st._read_lines(self.notes / FILE)

    def write(self, line: Mapping[str, Any]) -> None:
        st._append_lines(self.notes / FILE, [line])

    def used(self) -> dict[str, int]:
        mine = [line for line in self.lines() if line.get("round") == self.task]
        return {"questions": sum(1 for line in mine if line.get("state") == "investigated"), "episodes": sum(int(line.get("episodes") or 0) for line in mine)}

    def event_once(self, kind: str, key: str, **fields: Any) -> None:
        if not any(event.get("kind") == kind and event.get("key") == key for event in self.log.read()):
            self.log.append(kind, key=key, **fields)


def _held_out(campaign: Any) -> frozenset[int]:
    """The campaign's final held-out starts, from the framework's one reader of them among the modules of a task's stages (track T's
    ``transfer.held_out``). This track's modules name the key nowhere: the numbers are read only to refuse a start."""
    from friday_one import transfer

    return transfer.held_out(campaign)


def refuse_held_out(campaign: Any, start: Any) -> None:
    """No start of a campaign's final held-out set is run or read for a question or a repair."""
    seed = start.get("seed") if isinstance(start, Mapping) else getattr(start, "seed", None)
    if seed is not None and int(seed) in _held_out(campaign):
        raise ValueError("a start of the final held-out set is read by nothing that develops, verifies, revises or selects")


def desk(round_: Any) -> Desk | None:
    """The desk of a curation round (``stage_curate.Round``), None under ``off``."""
    campaign = round_.campaign
    mode = value(campaign)
    if mode == "off":
        return None
    tc = round_.tc

    def events_of(task: str) -> Sequence[Mapping[str, Any]]:
        if task == tc.task:
            return tc.log.read()
        from friday_one.events import EventLog
        from friday_one.task import task_dir

        names = [str(name) for name in campaign.tasks]
        path = task_dir(campaign, names.index(task) + 1) / "events.jsonl" if task in names else None
        return EventLog(path).read() if path is not None and path.is_file() else []

    from friday_one import retested, stage_challenge

    fresh = _held_out(campaign)  # never a start a question may be run from
    return Desk(mode=mode, task=tc.task, log=tc.log, run_root=Path(round_.episodes.run_root), notes=Path(round_.notes_dir), events_of=events_of,
                held_out=lambda start: (start or {}).get("seed") is not None and int(start["seed"]) in fresh, look=retested.reader(Path(round_.episodes.run_root).parent),
                void=stage_challenge.voids(tc))


def _subject(cur: Any, entry: Mapping[str, Any], version: Mapping[str, Any], named: str | None) -> Any:
    from friday_one.curation import call_check, cut_from
    from friday_one.curation.lift import COPY_MECHANICAL
    from friday_one.curation.tools import _refuse, _subjects

    copies = list(entry.get("copies") or ())
    if named is None:
        source = next((item for item in copies if item["role"] == COPY_MECHANICAL and item["task"] in entry["source_tasks"]), None)
        chosen = source or (copies[0] if copies else None)
        if chosen is None:
            raise _refuse(f"`{entry['name']}` has no copy to run; `lift` or `adapt` makes one.", spent=False)
        named = str(chosen["id"])
    subject = next(item for item in _subjects(cur, entry, [named], version) if item.copy_id == named)
    cut_from.refuse(cur, [subject])
    call_check.refuse_question(cur, entry, subject)
    return subject


def _bindings(run_root: Path, run: str, skill: str) -> list[dict[str, Any]]:
    from friday_one import forms

    steps = forms.step_rows(forms.planner_rows(Path(run_root) / "public" / run))
    return [{"key": step.get("key"), "binding": step.get("binding"), "judgement": step.get("judgement")} for step in steps if step.get("skill") == skill][:3]


def inquire(cur: Any, args: Mapping[str, Any]) -> dict[str, Any]:
    """The handler of the Curator's tool (``curation.tools`` format): the question, the records, where it holds the rule of value
    and one comparison under a change on record, the record of all of it."""
    from friday_one.curation.tools import _refuse, _short

    desk_: Desk = cur.inquiry
    entry = cur.entry(str(args["entry"]))
    version, draft = cur.draft(entry)
    kind, decision, otherwise = str(args.get("kind")), str(args.get("decision")), str(args.get("otherwise"))
    if kind not in KINDS or decision not in DECISIONS or otherwise not in OTHERWISE:
        raise _refuse(f"A question has a kind ({', '.join(KINDS)}), a decision ({', '.join(DECISIONS)}) and `otherwise` ({', '.join(OTHERWISE)}).", spent=False)
    text = str(args.get("question") or "").strip()
    if not text:
        raise _refuse("A question is asked in words: `question`.", spent=False)
    claim, start = str(args.get("claim") or "").strip() or None, str(args.get("start") or "").strip() or None
    key = question_key(desk_.task, entry["id"], version["version"], kind, claim, start, decision, (args.get("if_holds"), args.get("if_fails"), otherwise))
    base = {"question": key, "entry": entry["id"], "version": _short(version["version"]), "kind": kind, "decision": decision}
    before = next((line for line in desk_.lines() if line.get("key") == key), None)
    if before is not None:  # asked before in this round: the answer on record, and no second run
        return {**base, **{name: before.get(name) for name in ("state", "answer", "why", "records", "comparison", "suggests", "changes_the_decision")},
                "asked_before": True, "episodes": 0, "evidence": NOT_EVIDENCE}
    desk_.event_once(QUESTION, key, task=desk_.task, round=desk_.task, about=entry["id"], version=version["version"], question_kind=kind, claim=claim, decision=decision,
                     if_holds=str(args.get("if_holds") or ""), if_fails=str(args.get("if_fails") or ""), otherwise=otherwise, situation={"start": start}, text=text)

    def answered(state: str, answer: str, why: str | None, *, records: Mapping[str, Any] | None = None, comparison: Mapping[str, Any] | None = None, episodes: int = 0,
                 attribution: Mapping[str, Any] | None = None, host_note: str | None = None) -> dict[str, Any]:
        suggests = {"holds": "if_holds", "fails": "if_fails"}.get(answer)
        told = {"state": state, "answer": answer, "why": why, "records": dict(records or {}), "comparison": None if comparison is None else dict(comparison),
                "suggests": suggests, "changes_the_decision": changes(answer, otherwise), "episodes": episodes}
        line = {"key": key, "round": desk_.task, "entry": entry["id"], "name": entry["name"], "version": version["version"], "kind": kind, "claim": claim, "start": start,
                "decision": decision, "otherwise": otherwise, "text": text, "attribution": dict(attribution or {}), **told,
                **({} if host_note is None else {"host_note": host_note})}  # the Host's own words on what went wrong: on record, not in the answer
        desk_.write(line)
        desk_.event_once(ANSWERED, key, task=desk_.task, question_kind=kind, **{name: value_ for name, value_ in line.items() if name not in ("key", "kind")})
        return {**base, **told, "episodes_left": None if cur.gate is None else cur.gate.allowance.left(), "evidence": NOT_EVIDENCE}

    why = worth(if_holds=args.get("if_holds"), if_fails=args.get("if_fails"))
    if why is not None:
        return answered("refused", "not_shown", why)
    # ---- the records first: the rows of this entry version a session may see, in the situation asked
    hidden_runs, hidden_starts, marks = cur.hidden_runs(), cur.hidden_starts(), cur.store.marks()
    rows, held_back = [], 0
    for row in cur.store.rows(entry["id"], version["version"], claim=claim):
        if row.get("set") == "confirmation" or row["run"] in hidden_runs or (row["task"], str(row.get("start"))) in hidden_starts:
            held_back += 1
            continue
        rows.append({"polarity": cur.store.effective_polarity(row, marks), "run": row["run"], "task": row["task"], "start": row.get("start"), "claim": row["claim"], "row": row["id"]})
    earlier = [line for line in desk_.lines() if line.get("entry") == entry["id"] and line.get("version") == version["version"] and line.get("state") == "investigated"
               and line.get("answer") in ("holds", "fails") and (line.get("claim") or None) == claim and (start is None or (line.get("comparison") or {}).get("start") == start)]
    for line in earlier:  # an earlier answer by a run is a record too: the same copy version from the same start is not run again
        seen = line.get("comparison") or {}
        rows.append({"polarity": "+" if line["answer"] == "holds" else "-", "run": ((seen.get("candidate") or {}).get("runs") or [None])[-1], "task": seen.get("task"),
                     "start": seen.get("start"), "claim": claim, "row": f"question:{line.get('key')}"})
    records = {**from_records(rows, start=start), **({"held_back_rows": held_back} if held_back else {})}
    attribution = {"entry": entry["id"], "name": entry["name"], "version": version["version"], "claim": claim, "kind": kind}
    if records["answer"] is not None:
        return answered("answered_from_records", records.pop("answer"), None, records=records, attribution=attribution)
    records.pop("answer")
    if desk_.mode != "investigate" or cur.gate is None:
        return answered("open", "not_shown", "the_records_do_not_answer_it", records=records, attribution=attribution)
    # ---- one run where a run can tell (the rule of value, part two)
    used = desk_.used()
    if used["questions"] >= QUESTIONS_PER_ROUND or used["episodes"] + 2 > EPISODES_PER_ROUND or cur.gate.allowance.left() < 2:
        return answered("open", "not_shown", "no_episode_is_left_for_a_question", records=records, attribution=attribution)
    subject = _subject(cur, entry, version, str(args["copy"]) if args.get("copy") else None)
    found = interventions(desk_.events_of(subject.task), subject.task, subject.original.bundle, look=desk_.look)
    from friday_one import transfer

    a_copy = not found and transfer.stands_in(cur, subject.task, subject.original)  # ``transfer.adoption``: its runs on record were made of it as a copy, none is a trial
    if start is not None and start not in {item["word"] for item in found}:
        why = ("a_start_without_a_change_is_the_gates_to_read" if "/seed" in start else transfer.NO_TRIAL if a_copy
               else "no_valid_run_of_the_frozen_program_from_that_start_is_on_record")
        return answered("refused", "not_shown", why, records=records, attribution=attribution)
    tried = {(line.get("comparison") or {}).get("start") for line in desk_.lines() if line.get("entry") == entry["id"] and line.get("version") == version["version"]}
    # A control is a run of the frozen program that counts for it under the change: valid, no sign, and the change its scene asks for on
    # record as having come as asked (``friday_one.retested.counts`` by its strict term). Under any other run nothing is the same intervention.
    from friday_one import retested

    eligible = [item for item in found if not desk_.held_out(item["start"]) and (start is None or item["word"] == start) and (start is not None or item["word"] not in tried)
                and run_counts({"valid": True, **item}, strict=True, void=desk_.void) == retested.FOR]
    if not eligible:
        named = None if start is None else next((item for item in found if item["word"] == start and not desk_.held_out(item["start"])), None)
        why = ((transfer.NO_TRIAL if a_copy else "no_change_of_the_scene_on_record_that_the_frozen_program_met_under") if named is None else "the_frozen_program_shows_a_sign_there" if named["signs"]
               else "the_change_is_not_on_record_as_made_as_asked_in_the_frozen_programs_run_there")
        return answered("refused" if start is not None else "open", "not_shown", why, records=records, attribution=attribution)
    chosen = eligible[0]
    from friday_one import stage_curate

    from friday_one.curation.gate import OutOfEpisodes

    from friday_one.tools_proposer import TRIAL_PURPOSE

    made = stage_curate.start_from(chosen["start"])
    left = cur.gate.allowance.left()
    cur.gate.purposes.setdefault(UNDER_A_CHANGE, TRIAL_PURPOSE)  # a registered case of a trial is no start of a check: run as the Host retests a revision there
    try:
        reading = cur.gate.read_start(subject, [draft], draft, made, "try", xid=None, count=False, purpose=UNDER_A_CHANGE)
    except (ValueError, OutOfEpisodes) as error:  # the copy cannot be linked, or the machine ran nothing: no answer, and what was spent is told
        return answered("open", "not_shown", "the_copy_was_not_run", records=records, episodes=left - cur.gate.allowance.left(), attribution=attribution,
                        host_note=f"{type(error).__name__}: {error}"[:400])
    episodes = left - cur.gate.allowance.left()
    last = reading.runs[-1] if reading.runs else None
    asks = chosen["change"]["change"] != retested.NOT_ASKED  # of the scene, as the frozen program's run from it was read
    candidate = {"valid": reading.met is not None, "signs": [] if reading.met else ["task_not_met"], "reading": reading.reading, "entered": reading.entered,
                 "change": change_of_run(asks, last, desk_.run_root / "host_only" / str(last) if last else None, look=desk_.look if last else None, completed=reading.met)}
    read = comparison_reading(original={"valid": True, "signs": chosen["signs"], "change": chosen["change"]}, candidate=candidate, void=desk_.void)
    comparison = {"task": subject.task, "start": chosen["word"], "copy": subject.copy_id,
                  "original": {"run": chosen["run"], "reading": read["original"], "change": read["changes"]["original"]},
                  "candidate": {"runs": list(reading.runs), "met": reading.met, "entered": reading.entered, "reading": read["candidate"], "change": read["changes"]["candidate"],
                                "why": reading.why, **({"planner_ok": reading.planner_ok} if draft.kind == "skill" else {})},
                  "under_the_change": read["under_the_change"], "reading": read["reading"]}
    attribution.update(copy=subject.copy_id, task=subject.task, start=chosen["word"], runs=list(reading.runs), entered=reading.entered, counts=read["counts"],
                       effects_confirmed=reading.planner_ok if draft.kind == "skill" else None,
                       bindings=_bindings(desk_.run_root, str(last), draft.name) if last and draft.kind == "skill" else None)
    return answered("investigated", read["answer"], None, records=records, comparison=comparison, episodes=episodes, attribution=attribution)


_TEXT = {"type": "string"}
SCHEMA = {"type": "object",
          "properties": {"entry": _TEXT, "copy": _TEXT, "kind": {"type": "string", "enum": list(KINDS)}, "claim": _TEXT, "start": _TEXT,
                         "decision": {"type": "string", "enum": list(DECISIONS)}, "if_holds": _TEXT, "if_fails": _TEXT,
                         "otherwise": {"type": "string", "enum": list(OTHERWISE)}, "question": _TEXT},
          "required": ["entry", "kind", "decision", "if_holds", "if_fails", "otherwise", "question"]}


def curator_tools(cur: Any) -> list[tuple[str, str, dict[str, Any], Callable[[Any, Mapping[str, Any]], Any], bool]]:
    """The tool this track adds to the Curator's, in the format of ``curation.tools.TOOLS``; none under ``off`` (1.0)."""
    desk_ = getattr(cur, "inquiry", None)
    if desk_ is None:
        return []
    from friday_one import inquiry_texts as texts

    # What the tool says of itself is a row of the table of what a session is told (``curation.told``), read under the round's options.
    return [(texts.TOOL, texts.description({**dict(getattr(cur, "options", None) or {}), OPTION: desk_.mode}), SCHEMA, inquire, False)]


# ---------------------------------------------------------------------------------------------- what others read
def open_questions(store: Any, entries: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """The questions on file that no record and no run answered, oldest first, optionally of ``entries`` (ids) only: what a
    later round, or the Proposer of a task whose program takes the entry, could be shown. Read-only."""
    lines = st._read_lines(Path(str(store.dir)) / "curation" / FILE)
    settled = {(line.get("entry"), line.get("version"), line.get("claim")) for line in lines if line.get("answer") in ("holds", "fails")}
    return [{"key": line.get("key"), "entry": line.get("entry"), "version": line.get("version"), "kind": line.get("kind"), "claim": line.get("claim"),
             "decision": line.get("decision"), "asked_in": line.get("round"), "why": line.get("why")}
            for line in lines if line.get("state") == "open" and (line.get("entry"), line.get("version"), line.get("claim")) not in settled
            and (entries is None or line.get("entry") in entries)]


def account(logs: Sequence[Any]) -> dict[str, Any]:
    """Over the logs of a campaign's tasks: the questions asked and what became of them (host-only; for the report)."""
    states: dict[str, int] = {}
    episodes = changed = 0
    for log in logs:
        for event in (log.read() if hasattr(log, "read") else list(log)):
            if event.get("kind") == ANSWERED:
                states[str(event.get("state"))] = states.get(str(event.get("state")), 0) + 1
                episodes += int(event.get("episodes") or 0)
                changed += 1 if event.get("changes_the_decision") else 0
    return {"questions": sum(states.values()), "by_state": states, "episodes": episodes, "decisions_changed": changed}


__all__ = ["ANSWERED", "DECISIONS", "Desk", "KINDS", "QUESTION", "account", "change_of_run", "changes", "comparison_reading", "curator_tools", "desk",
           "from_records", "host_error", "inquire", "interventions", "open_questions", "question_key", "refuse_held_out", "retest_reading", "run_counts", "value", "worth"]
