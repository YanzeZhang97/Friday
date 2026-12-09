"""The development history a Curator is given at each of its decisions (framework 0.33.0).

The user's instruction of 2026-11-29 (PROJECT.md D82): "Before its first decision, provide a compact index covering
the Actor's own development and the independent Proposer trial, including any Actor revision and retest. When the
Curator returns from checks it requested, update the same index with the third stage, including any
Proposer-designed trial, Actor adaptations, and evaluator results. Cover all authorized development runs available
by that point across the registered tasks, including successes, failures, and controls. Link each question or
candidate to the relevant program and adapter versions, expected effect, run summaries, matched comparisons, and
permitted quality feedback. Mark refused, invalid, and unrun trials so the Curator can see what remains unanswered.
Keep sealed evaluation and retention results outside this history."

The index is rebuilt from the host's records each time it is given, so the second time it holds what happened in
between. It is made of what a role may know and nothing else:

* the **runs**: every development run on record of every registered task, valid or not, with the scene it began
  from, the part and the version of the library that ran, whether the task was completed at the end and whether a
  step ended otherwise than predicted (the public record), and the answers on record about quality
  (:mod:`friday_agent.quality_feedback`). A run the host made for its decision on a candidate (``publication``) is
  left out, and so is everything of a sealed comparison: neither is in what :func:`collect` is passed;
* the **questions**: each proposal of a Proposer with what became of each of its trials (run, refused by the host,
  not valid, not run), what it could not express, and whether the frozen code handled the trial; each question an
  Actor left; each check of a Curator with its route, its state and the verdict;
* the **revisions** of a part, with what the session said it changed, on which runs, and what it expected, and what
  the matched runs showed by the fixed rule;
* the **candidates** of the library: their entries with the status of each, the adaptations made for them, their
  checks, and the host's decision as one word.

:func:`collect` takes records and returns one structure; :func:`text` writes it as ``history.md``. Nothing here
reads a file: :meth:`friday_agent.cycle_curation.Curation.history` gathers the records of this cycle and of the
cycles the registration names.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

KIND_WORDS = {
    "history": "an earlier development run",
    "baseline": "a development start, as it is",
    "trial": "a trial of the Proposer",
    "test": "a retest of a revision",
    "check": "a run of a check of the Curator",
    # Framework 0.43.2 (a cycle of the fifth version of the harness is the only one that has such a run): the host's own check,
    # told as what it is. 0.43.0 and 0.43.1 told it by the bare word `ordinary`.
    "ordinary": "the ordinary start the host drew by a registered rule (no role chose it)",
}
LEFT_OUT = ("publication",)


def _role(entry: Mapping[str, Any]) -> tuple[str, str]:
    role, _, session = str(entry.get("chosen_by") or "").partition(":")
    return role, session


def collect(
    cycles: Sequence[Mapping[str, Any]],
    *,
    facts: Mapping[str, Mapping[str, Any]],
    answers: Mapping[str, Mapping[str, str]] | None = None,
    versions: Mapping[str, str] | None = None,
    parts: Mapping[str, Sequence[str]] | None = None,
    selections: bool = False,
) -> dict[str, Any]:
    """The history as one structure, from the records of the cycles, oldest first.

    A cycle is ``tag``, ``task`` (its learning task), ``log`` (the lines of its record), ``runs`` and ``trials`` (of
    its state), ``proposals`` and ``curations`` (session to what was handed over) and ``questions`` (Actor session to
    the questions it left). ``facts``: by run, ``completed`` and ``contradicted`` as the public record shows them
    (absent for a run that is not valid). ``answers``: by run, a principle to the answer on record. ``versions``:
    the label of a registered package to the name of the version of the library it is. ``parts``: by task, the
    sessions whose hand-over was its part, oldest first, as far as the registration names them.

    ``selections`` (framework 0.43.3, for the Curator of a cycle of the fifth version; the user, 2026-12-06, PROJECT.md
    D113: "It should be able to tell what was first selected, why it changed, which start was frozen, and which run
    answered the question."): a question that was put as a paired test is told with every choice of its starts in
    order, what its session said of each look, the starts that were frozen, and the development start each of its
    trials ran from; a trial designed for a check of the Curator is told with the runs of that check; and a session
    that only chose the starts of a pair again is told with the pair and not as a proposal of its own. Without it
    the history is what it always was: a question named the first choice of its starts, and no later one.
    """
    answers, versions = answers or {}, versions or {}
    runs: dict[str, dict[str, Any]] = {}
    trial_kind: dict[str, str] = {}
    for cycle in cycles:
        for entry in cycle.get("log") or ():
            if entry.get("step") == "trial_run":
                trial_kind[entry["run"]] = entry.get("kind") or "case"
        for name, info in (cycle.get("runs") or {}).items():
            kind = info.get("kind") or "history"
            if kind in LEFT_OUT:
                runs.pop(name, None)
                continue
            known = runs.get(name)
            if known is not None and (kind == "history" or known["kind"] != "history"):
                continue  # the cycle that made the run says what it was; a later cycle carries it as history
            fact = facts.get(name) or {}
            scene = info.get("scene")
            trial = (cycle.get("trials") or {}).get(info.get("handed_case") or info.get("case")) or {}
            if selections and trial.get("start") and not trial.get("operations") and trial.get("scene") is None:
                scene = f"the development start `{trial['start']}` of the benchmark, as it is"      # which registered start a trial that moves nothing ran from
            runs[name] = {
                "name": name, "task": info.get("task"), "case": info.get("handed_case") or info.get("case"), "scene": scene, "kind": kind, "cycle": cycle["tag"],
                "part": info.get("session"), "library": versions.get(info.get("package"), info.get("package")), "valid": bool(info.get("valid")),
                "completed": fact.get("completed"), "contradicted": fact.get("contradicted"), "answers": dict(answers.get(name) or {}),
            }
    for name, kind in trial_kind.items():
        if name in runs:
            runs[name]["trial_kind"] = kind
    questions: list[dict[str, Any]] = []
    revisions: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    made: dict[str, list[str]] = {task: list(sessions) for task, sessions in (parts or {}).items()}
    for cycle in cycles:
        tag, task, log = cycle["tag"], cycle.get("task"), list(cycle.get("log") or ())
        proposals, curations = cycle.get("proposals") or {}, cycle.get("curations") or {}
        triggers = {entry.get("session"): entry.get("trigger") for entry in log if entry.get("step") == "trigger"}
        by_proposer: dict[str, dict[str, Any]] = {}
        pairs: dict[str, dict[str, Any]] = {}
        trials_of = cycle.get("trials") or {}
        for entry in log:
            step = entry.get("step")
            role, session = _role(entry)
            if selections and step in ("pair_recorded", "pair_reselected", "pair_frozen", "pair_unanswered", "pair_attempt", "pair_revised_read") or (selections and step == "proposal_refused" and entry.get("pair")):
                # Framework 0.43.3: the choices of the starts of a paired test, in order, with what its session said of each look.
                pair = pairs.setdefault(str(entry.get("pair")), {"id": entry.get("pair"), "choices": [], "refused": [], "attempts": 0, "frozen": None, "unanswered": None, "revised": []})
                if step == "pair_recorded":
                    proposal = proposals.get(session) or {}
                    pair.update(proposer=session, for_check=entry.get("for_check"), native=list(entry.get("native") or ()), constructed=entry.get("constructed"), kinds=dict(entry.get("kinds") or {}), condition=dict(entry.get("condition") or {}))
                    pair["choices"].append({"n": 1, "session": session, "starts": dict(entry.get("starts") or {}), "observed": dict(entry.get("observed") or {})})
                    item = by_proposer.setdefault(session, {
                        "by": "proposer", "session": session, "cycle": tag, "task": task, "trigger": triggers.get(session), "for_check": entry.get("for_check"), "trials": [],
                        "unexpressed": list(proposal.get("unexpressed") or ()), "outcome": None, "file": session if proposal else None, "decision": "trial", "question": entry.get("question"),
                    })
                    item["pair"] = pair
                elif step == "pair_reselected":
                    before = pair["choices"][-1]["starts"] if pair["choices"] else {}
                    pair["choices"].append({"n": len(pair["choices"]) + 1, "session": session, "starts": dict(entry.get("starts") or before), "observed": dict(entry.get("observed") or {}), "kept": list(entry.get("kept") or ()),
                                            "replaced": list(entry.get("replaced") or ()), "none": entry.get("none"), "file": session if session in proposals else None})
                elif step == "pair_attempt":
                    pair["attempts"] += 1
                elif step == "pair_frozen":
                    pair["frozen"] = {name: {"kind": scene.get("kind"), "start": scene.get("start"), "native": scene.get("native"), "handed_as": scene.get("handed_as")} for name, scene in (entry.get("scenes") or {}).items()}
                elif step == "pair_unanswered":
                    pair["unanswered"] = entry.get("why")
                elif step == "pair_revised_read":
                    # Framework 0.44.0: what a revision of the program did from the scenes of this pair, told for its own version.
                    pair["revised"].append({key: entry.get(key) for key in ("program", "the_pair_was_frozen_with", "runs_of_the_revision", "kinds", "runs_of_the_pair", "comparison", "lacking", "cited", "library",
                                                                             "other_runs_of_the_revision_from_these_scenes")})
                else:
                    pair["refused"].append({"session": str(entry.get("session")), "why": list(entry.get("refusals") or ())})
                    left.append({"what": f"what the Proposer's session {entry.get('session')} handed over for the scenes of its paired test ({entry.get('pair')}) was refused by the host: " + "; ".join(entry.get("refusals") or ()), "cycle": tag})
                continue
            if step in ("proposal_accepted", "proposal_refused"):
                session = session if step == "proposal_accepted" else str(entry.get("session"))
                proposal = proposals.get(session) or {}
                item = by_proposer.setdefault(session, {
                    "by": "proposer", "session": session, "cycle": tag, "task": task, "trigger": triggers.get(session), "for_check": entry.get("for_check"), "trials": [],
                    "unexpressed": list(proposal.get("unexpressed") or ()), "outcome": None, "file": session if proposal else None,
                })
                if step == "proposal_refused":
                    item.update(decision="refused by the host", question=proposal.get("question"), why=list(entry.get("refusals") or ()))
                    continue
                item.update(decision=entry.get("decision"), question=entry.get("question"), reason=entry.get("reason") or proposal.get("reason"))
                kinds = entry.get("kinds") or {}
                for name, neutral in sorted((entry.get("trials") or {}).items(), key=lambda pair: pair[1]):
                    told_trial = trials_of.get(neutral) or {}
                    words = told_trial.get("words")
                    if selections and told_trial.get("start") and not told_trial.get("operations") and told_trial.get("scene") is None:
                        words = f"the development start `{told_trial['start']}` of the benchmark, as it is"
                    item["trials"].append({"name": neutral, "kind": kinds.get(neutral), "status": "not run", "runs": [], "scene": words, **({"asked_as": name} if selections else {})})
            elif step == "trial_refused":
                item = by_proposer.get(str(entry.get("session")))
                if item is not None:
                    item["trials"].append({"name": "-", "kind": None, "status": "refused by the host", "runs": [], "why": list(entry.get("refusals") or ())})
            elif step in ("trial_run", "run_not_valid"):
                neutral = entry.get("handed_on_as")
                for item in by_proposer.values():
                    for trial in item["trials"]:
                        if neutral is not None and trial["name"] == neutral and step == "trial_run":
                            trial["status"], trial["runs"] = "run", [*trial["runs"], entry["run"]]
                if step == "run_not_valid" and entry.get("kind") == "trial":
                    left.append({"what": f"run `{entry.get('run')}` of a trial was not valid" + (" and was made once more" if entry.get("attempt") == 1 else " again: nothing of the trial is on record"), "cycle": tag})
            elif step in ("trial_handled", "counterexample"):
                item = by_proposer.get(str(entry.get("proposer")))
                if item is not None:
                    item["outcome"] = "the frozen code handled the trial(s): " + str(entry.get("establishes")) if step == "trial_handled" else "a counterexample: " + ", ".join(entry.get("signs") or ()) + (" (in a run on record the Actor had not been given)" if entry.get("in_the_runs_the_actor_was_not_given") and not any((entry.get("in_the_trials") or {}).values()) else "") + "; the Actor was given the runs"
            elif step == "actor_hand_over" and role == "actor":
                changed = list(entry.get("declaration_changed") or ())
                if entry.get("what", "").startswith("the first part"):
                    revisions.append({"task": task, "session": session, "cycle": tag, "what": "the first part of the task, prepared without a run", "skills": changed, "expectations": [], "said": []})
                    continue
                revision = {"task": task, "session": session, "cycle": tag, "skills": changed, "expectations": [], "said": [],
                            "what": entry.get("what") or ("a revision of the part" if changed or any(name.endswith(".py") or name == "skill_model.json" for name in entry.get("changed") or ()) else "the code that runs was left as it is")}
                revisions.append(revision)
                for question in (cycle.get("questions") or {}).get(session) or ():
                    questions.append({"by": "actor", "session": session, "cycle": tag, "task": task, "question": question.get("question"), "would_change": question.get("would_change")})
            elif step == "revision_recorded":
                for revision in revisions:
                    if revision["session"] == str(entry.get("session")):
                        revision["said"] = list(entry.get("changes") or ())
            elif step == "expectations_read":
                if revisions:
                    revisions[-1]["expectations"] = list(entry.get("results") or ())
            elif step == "adaptation_hand_over":
                for candidate in candidates[::-1]:
                    if candidate["package"] == entry.get("package"):
                        candidate["adaptations_made"].append({"task": entry.get("task") or task, "session": session, "changed": list(entry.get("changed") or ()), "declaration_changed": list(entry.get("declaration_changed") or ())})
                        break
            elif step == "candidate" and role == "curator":
                curation = curations.get(session) or {}
                asked = {check.get("id"): check for check in curation.get("checks") or () if isinstance(check, Mapping)}
                told = {entry_.get("skill"): entry_ for entry_ in curation.get("entries") or () if isinstance(entry_, Mapping)}
                candidates.append({
                    "session": session, "cycle": tag, "task": task, "decision": entry.get("decision"), "summary": entry.get("summary"), "package": entry.get("package"),
                    "entries": [{"skill": item["skill"], "change": item["change"], "status": (told.get(item["skill"]) or {}).get("status"), "expected_effect": (told.get(item["skill"]) or {}).get("expected_effect"),
                                 "scope": (told.get(item["skill"]) or {}).get("scope")} for item in entry.get("entries") or ()],
                    "adaptations_asked": list(entry.get("adaptations") or ()), "adaptations_made": [], "settled": None, "statuses": {}, "expected_by_task": dict(entry.get("expected_by_task") or {}),
                    "checks": [{"id": name, "skill": (asked.get(name) or {}).get("skill"), "route": (asked.get(name) or {}).get("route"), "question": (asked.get(name) or {}).get("question"),
                                "prediction": (asked.get(name) or {}).get("prediction"), "status": None, "runs": [], "verdict": None} for name in entry.get("checks") or ()],
                })
            elif step in ("check_routed", "check_run", "check_unresolved", "verdict"):
                for candidate in candidates[::-1]:
                    check = next((item for item in candidate["checks"] if item["id"] == entry.get("check")), None)
                    if check is None:
                        continue
                    if step == "check_routed":
                        check["status"] = entry.get("status")
                    elif step == "check_run":
                        check["runs"].append(entry.get("run"))
                        check["status"] = "run"
                        if selections:
                            # Framework 0.43.3: a trial the Proposer designed for this check ran as runs of the check; 0.43.2 told such a trial as `not run`.
                            for item in by_proposer.values():
                                if item.get("for_check") == entry.get("check"):
                                    for trial in item["trials"]:
                                        if trial["name"] == entry.get("case"):
                                            trial["status"], trial["runs"] = "run", [*trial["runs"], entry["run"]]
                    elif step == "check_unresolved":
                        check["status"] = "not run: " + str(entry.get("why"))
                    else:
                        check["verdict"] = f"{entry.get('decision')}: {entry.get('why')}"
                    break
            elif step == "entry_status":
                for candidate in candidates[::-1]:
                    if candidate["package"] == entry.get("package"):
                        candidate["statuses"][entry.get("skill")] = entry.get("status")
                        break
            elif step == "candidate_settled":
                for candidate in candidates[::-1]:
                    if candidate["package"] == entry.get("candidate") or candidate["settled"] is None:
                        candidate["settled"] = entry.get("decision") + (f" as {entry['version']}" if entry.get("version") else "")
                        break
            elif step == "candidate_awaiting_validation":
                for candidate in candidates[::-1]:
                    if candidate["package"] == entry.get("package"):
                        candidate["settled"] = f"awaiting validation: it revises `{entry.get('revises')}` after the parts were adapted to that one, and no run has executed it"
                        break
            elif step == "curation_refused":
                left.append({"what": f"a hand-over of the Curator (session {entry.get('session')}) was refused by the static checks and corrected or dropped", "cycle": tag})
        questions += list(by_proposer.values())
    for item in questions:
        if item["by"] == "proposer":
            left += [{"what": f"a trial of the Proposer's session {item['session']} was refused by the host: " + "; ".join(trial.get("why") or ()), "cycle": item["cycle"]} for trial in item["trials"] if trial["status"] == "refused by the host"]
            left += [{"what": f"the proposal of the Proposer's session {item['session']} was refused by the host: " + "; ".join(item.get("why") or ()), "cycle": item["cycle"]}] if item.get("decision") == "refused by the host" else []
            left += [{"what": f"a question the Proposer's session {item['session']} could not express: {extra.get('question')} (what stops it: {extra.get('limitation')})", "cycle": item["cycle"]} for extra in item["unexpressed"]]
    for candidate in candidates:
        left += [{"what": f"check `{check['id']}` of the Curator's session {candidate['session']}: {check['status']}", "cycle": candidate["cycle"]} for check in candidate["checks"] if str(check["status"]).startswith("not run")]
    left += [{"what": f"run `{name}` was not valid: it shows nothing", "cycle": run["cycle"]} for name, run in runs.items() if not run["valid"]]
    return {"runs": runs, "questions": questions, "revisions": revisions, "candidates": candidates, "left": left, "parts": made}


def _yes(value: Any) -> str:
    return "-" if value is None else "yes" if value else "no"


def pair_lines(pair: Mapping[str, Any], *, cycle: str) -> list[str]:
    """What the history tells of a paired test beside its trials: every choice of its starts in order, what its session said of each look, what was frozen, or why it ended unanswered (framework 0.43.3)."""
    kinds, native = pair.get("kinds") or {}, len(pair.get("native") or ()) == 2
    lines = ["- A paired test of two development starts as they are; nothing was placed." if native else
             f"- A paired test: one scene is a development start as it is, the other is made from it by one placement ({pair.get('attempts', 0)} placement attempt(s))."]
    if native:
        lines.append("- The starts it chose, in order. Its question and the condition of each scene stayed as it first stated them:")
        for choice in pair.get("choices") or ():
            if choice.get("none"):
                lines.append(f"  - choice {choice['n']} (session {choice['session']}, the one reselection): it named no other start. Its reason: {choice['none']}")
                continue
            told = []
            for name, start in sorted((choice.get("starts") or {}).items()):
                said = (choice.get("observed") or {}).get(name)
                if said is None and choice["n"] > 1:
                    told.append(f"`{name}` ({kinds.get(name)}) kept at `{start}`")
                    continue
                said = said or {}
                told.append(f"`{name}` ({kinds.get(name)}) from `{start}`: it said the look establishes its condition: `{said.get('establishes')}`"
                            + (f"; what it said is missing: {said['missing']}" if said.get("missing") else ""))
            lines.append(f"  - choice {choice['n']} (session {choice['session']}" + (", the one reselection" if choice["n"] > 1 else "") + "): " + "; ".join(told) + "."
                         + (f" Its hand-over in full: `history/proposals/{cycle}-{choice['file']}.json`." if choice.get("file") else ""))
    if pair.get("frozen"):
        lines.append("- Frozen with its labels before any run: " + "; ".join(
            f"`{name}` ({scene.get('kind')}) runs from `{scene.get('start')}`" + (" as it is" if scene.get("native") else ", with one thing placed") + f", as trial `{scene.get('handed_as')}`" for name, scene in sorted(pair["frozen"].items())) + ".")
    if pair.get("unanswered"):
        lines.append(f"- Not frozen: the comparison is `unanswered`, and no run was made. {pair['unanswered']}")
    for told in pair.get("revised") or ():
        # Framework 0.44.0 (PROJECT.md D114): the two runs of the pair are of the version it was frozen with. What a revision did from its scenes is
        # told for that revision: each such run is a retest of a revision, and none was made to complete the pair.
        kinds, of_pair, runs = told.get("kinds") or {}, told.get("runs_of_the_pair") or {}, told.get("runs_of_the_revision") or {}
        cited = told.get("cited") or {}
        lines.append(f"- The two runs of this pair are of the program of session {told.get('the_pair_was_frozen_with')}: " + "; ".join(f"`{name}` ({kinds.get(name)}): `{run}`" for name, run in sorted(of_pair.items()) if run) + ".")
        ran = [f"from the scene of `{name}` ({kinds.get(name)}) as `{run}`" for name, run in sorted(runs.items()) if run]
        lines.append(f"- After that program was revised (session {told.get('program')}), the revision was run " + " and ".join(ran) + ". "
                     + ("Each of these is a retest of that revision: it shows what the revision did in that scene, and stays what it is." if len(ran) > 1 else "It is a retest of that revision: it shows what the revision did in that scene, and stays what it is."))
        for name, found in sorted(cited.items()):
            # Framework 0.45.0 (PROJECT.md D115): a retest of the same revision from the same scene, made under that scene's own name, read in the place of a run under the pair's name.
            lines.append(f"  No valid run of the revision is on record under the pair's name for the scene of `{name}` ({kinds.get(name)}). The revision's retest `{found.get('run')}`, made under the name `{found.get('its_name')}`, "
                         f"began from that same scene with the same frozen program (session {told.get('program')}) and the same library: it is read as {found.get('as')} under its own ID. It stays the Actor's retest of its revision, "
                         "was made once, and uses or restores no question, retest or trial of the Proposer.")
        if told.get("comparison") == "read":
            lines.append("  Both scenes are the ones the pair was frozen with, so for the revision the two retests may be read side by side as its challenge and its control. No run was made for that.")
        else:
            lacking = ", ".join(f"`{name}` ({kinds.get(name)})" for name in told.get("lacking") or ())
            lines.append(f"  No valid run of the revision is on record from the scene of {lacking}, under the pair's name for it or under another: the run of the pair from it is of the version before, so for the revision the comparison is "
                         "`unanswered`. What the revision did in the other scene is told above, on its own. No run was made to complete the pair.")
    for refused in pair.get("refused") or ():
        lines.append(f"- What session {refused['session']} handed over for the scenes of this pair was refused by the host and corrected or dropped.")
    return lines


def expectation_line(result: Mapping[str, Any]) -> str:
    """One expectation of a revision as the history tells it: what was expected, and what the matched runs show.

    Framework 0.47.0: a reading that tells every start by itself (a cycle whose Actor is registered with version 10 of
    its harness) is told with each start, its two counts and what they show, or which of its two runs is missing
    (:func:`friday_agent.learning_cycle.prediction_account`). A reading of an earlier version is told as it was.
    """
    from friday_agent import learning_cycle

    scope = result.get("applies") if not result.get("named") else f"at the starts {', '.join(result['named'])}"
    line = f"  - It expected of `{result.get('skill')}`: `{result.get('measure')}` {result.get('direction')} ({scope}); the matched runs: `{result.get('status')}`."
    account = [sentence.split(" Beside it, ")[0] for sentence in learning_cycle.prediction_account(result)]
    return line + ("".join(f" {sentence}" for sentence in account) if account else "")


def text(history: Mapping[str, Any], *, tasks: Mapping[str, str], pairs: bool = True, summaries: bool = True) -> str:
    """``history.md``: the structure of :func:`collect` as a text. ``tasks``: name to the instruction of each registered task."""
    lines = [
        "# The development history", "",
        "Rebuilt by the host from its records for this session. Everything here is made from what a role may know: the public",
        "records, the hand-overs of the sessions, the host's checks of form, and the evaluator's answers to requests about",
        "quality. The runs the host makes for its own decision on a candidate of the library are not part of it.", "",
        "## The parts of the tasks", "",
    ]
    for task, language in tasks.items():
        sessions = (history.get("parts") or {}).get(task) or []
        lines.append(f'- `{task}` ("{language}"): ' + (" then ".join(f"session {session}" for session in sessions) if sessions else "no part on record of this history") + ".")
    lines += ["", "## The development runs", ""]
    for task in tasks:
        listed = [run for run in history["runs"].values() if run["task"] == task]
        if not listed:
            continue
        lines += [f"### `{task}`", "", "| run | what it was | the scene it began from | the part that ran | library | valid | completed | a step otherwise than predicted | answers about quality |", "|---|---|---|---|---|---|---|---|---|"]
        for run in listed:
            kind = KIND_WORDS.get(run["kind"], run["kind"]) + (f" ({run['trial_kind']})" if run.get("trial_kind") else "")
            told = ", ".join(f"principle {principle}: {answer}" for principle, answer in sorted(run["answers"].items())) or "not asked"
            lines.append(f"| `{run['name']}` | {kind} | `{run['case']}`: {run['scene']} | {run['part']} | {run['library']} | {_yes(run['valid'])} | {_yes(run['completed']) if run['valid'] else 'not valid'} | {_yes(run['contradicted']) if run['valid'] else '-'} | {told if run['valid'] else 'not assessed'} |")
        lines.append("")
    lines += [
        "## The questions that were put to a trial or a check", "",
        "What a session asked, explained or predicted is what it proposed. What a run established is in the tables of runs above",
        "and in `What the runs established`, which the host writes by a fixed rule from the public record and the evaluator's",
        "answers. A proposal in full (`history/proposals/`) is the first and never the second.", "",
    ]
    for item in history["questions"]:
        if item["by"] == "proposer":
            of = f"for check `{item['for_check']}` of the Curator" if item.get("for_check") else f"called on `{item.get('trigger')}`"
            lines.append(f"### The Proposer, session {item['session']} (cycle {item['cycle']}, task `{item['task']}`, {of})")
            lines += ["", f"- Proposed by the session, its question: {item.get('question')}", f"- Its decision: {item.get('decision')}" + (f". {item['reason']}" if item.get("reason") and item.get("decision") == "stop" else "")]
            lines += pair_lines(item["pair"], cycle=item["cycle"]) if item.get("pair") else []
            for trial in item["trials"]:
                became = f"run as {', '.join('`' + run + '`' for run in trial['runs'])}" if trial["status"] == "run" else trial["status"] + (": " + "; ".join(trial.get("why") or ()) if trial.get("why") else "")
                lines.append(f"- Trial `{trial['name']}`" + (f" ({trial['kind']})" if trial.get("kind") else "") + (f", the proposal's `{trial['asked_as']}`" if trial.get("asked_as") else "") + (f", {trial['scene']}" if trial.get("scene") else "") + f": {became}.")
            lines += [f"- A question it could not express: {extra.get('question')} What stops it: {extra.get('limitation')}" for extra in item["unexpressed"]]
            if item.get("outcome"):
                lines.append(f"- What the runs established (the host's rule): {item['outcome']}.")
            if item.get("file"):
                lines.append(f"- Its proposal in full: `history/proposals/{item['file']}.json`." + (" It names the starts of its first choice; the starts that ran are the ones frozen, above." if len((item.get("pair") or {}).get("choices") or ()) > 1 else ""))
        else:
            lines.append(f"### The Actor, session {item['session']} (cycle {item['cycle']}, task `{item['task']}`), left a question")
            lines += ["", f"- {item.get('question')} It would change: {item.get('would_change')}"]
        lines.append("")
    lines += ["## The revisions of a part", ""]
    for revision in history["revisions"]:
        lines.append(f"- task `{revision['task']}`, session {revision['session']} (cycle {revision['cycle']}): {revision['what']}" + (f"; skills added or changed: {', '.join('`' + name + '`' for name in revision['skills'])}" if revision["skills"] else "") + ".")
        for said in revision["said"]:
            lines.append(f"  - It said of `{said.get('skill')}`: {said.get('what')} Motivated by: {', '.join(said.get('evidence') or ()) or 'no run named'}. It predicted: {said.get('predicts') or '-'}")
        for result in revision["expectations"]:
            lines.append(expectation_line(result))
    if pairs:
        lines += ["", "The matched runs of each revision, and of a candidate against the published version, are side by side in `pairs.md`."]
    lines += ["", "## The candidates of the library", ""]
    for candidate in history["candidates"]:
        lines.append(f"### Candidate `{candidate['package']}` (the Curator's session {candidate['session']}, cycle {candidate['cycle']}): `{candidate['decision']}`")
        # Framework 0.42.2: a session that chooses the next task is given no summary of a hand-over, which may speak of ideas
        # that have no code ("Keep them out of Actor workspaces and task-selection sessions").
        lines += ["", f"- {candidate.get('summary')}"] if summaries else [""]
        for entry in candidate["entries"]:
            status = candidate["statuses"].get(entry["skill"]) or entry.get("status")
            lines.append(f"- Entry `{entry['skill']}` ({entry['change']}" + (f", {status}" if status else "") + ")" + (f": expected effect: {entry['expected_effect']} Scope: {entry.get('scope')}" if entry.get("expected_effect") else "."))
        for name, expected in (candidate.get("expected_by_task") or {}).items():
            lines.append(f"- Expected of it in `{name}`, said before any run: {expected}")
        for made in candidate["adaptations_made"]:
            lines.append(f"- The part of `{made['task']}` was adapted to it in a copy (session {made['session']}): files changed: {', '.join(made['changed']) or 'none'}; skills of the declaration changed: {', '.join(made['declaration_changed']) or 'none'}.")
        for check in candidate["checks"]:
            lines.append(f"- Check `{check['id']}` (`{check.get('skill')}`, `{check.get('route')}`): {check.get('question')} State: `{check.get('status')}`" + (f"; runs {', '.join('`' + str(run) + '`' for run in check['runs'])}" if check["runs"] else "") + (f". Verdict: {check['verdict']}" if check.get("verdict") else "."))
        lines.append(f"- The host's decision: {candidate['settled'] or 'not yet made'}.")
        lines.append("")
    lines += ["## What remains unanswered", ""]
    lines += [f"- (cycle {item['cycle']}) {item['what']}" for item in history["left"]] or ["- Nothing is on record as refused, not valid or not run."]
    return "\n".join([*lines, ""])
