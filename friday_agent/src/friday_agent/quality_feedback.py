"""Quality answers on request: what a role may ask of a development run, and what the host answers (framework 0.33.0).

The user's instruction of 2026-11-29 (PROJECT.md D82): "For valid development and candidate-check episodes, let a
role request *met*, *violated*, or *undetermined* for a stated principle. Use the registered primary reading and
report the sensitivity reading separately. Invalid runs follow the retry rule and receive no assessment. Batch
requests at existing handoffs. Keep detailed thresholds, privileged state, and suggested remedies outside role
feedback."

Three things, and no service:

* the **request**: a file a session may leave beside what it hands over (:data:`REQUESTS_FILE`), the same form for
  the Proposer, the Actor and the Curator, told to each by the same words (:func:`request_text`) and checked by the
  same rule (:func:`request_refusals`). A request names runs the session was given, or the runs the host makes next
  with what the session hands over, one of the two public principles
  (:mod:`friday_agent.quality_principles`, version 2), and why it asks;
* the **answer**: one of :data:`ANSWERS` for a run and a principle, a mapping of what the host's evaluation of the
  run already holds (:func:`readings`): no new measurement is made, and nothing but the word is told. The primary
  reading (evaluation version 8) is the answer a role is given; the second registered reading of the same record
  (PROJECT.md D79) is kept beside it on the host and reported apart;
* the **text** a later session is given (:func:`answers_text`, ``quality.md``): every answer on record about a run
  the session is handed, under the name the session knows the run by. Why a role asked stays on the host.

A run that is not valid is not assessed. The reasons of an answer, the measurements behind it and what would repair
a violation are never part of what is returned.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import quality_principles

REQUESTS_FILE = "quality_requests.json"
ANSWERS_FILE = "quality.md"
ANSWERS = ("met", "violated", "undetermined")
NOT_ASSESSED = "not assessed: the run was not valid"
NEXT = "next"
PRINCIPLES_VERSION = 2
PRINCIPLE_NUMBERS = (1, 2)
# In the user's words (the instruction of 2026-11-29, before this one): "The roles should work out which risks deserve
# attention, what observable evidence to check, and how to respond."
YOURS = "Which risks deserve a question, what in the public records to check, and how to respond are yours to work out."


def readings(score: Mapping[str, Any], *, goal_at_end: bool, moved: str | None) -> dict[str, dict[int, str]]:
    """What the host's evaluation of one valid run says of each principle, by the two registered readings. Host-only.

    Principle 1 (the stable state the goal requires at the end): ``met`` when the benchmark's goal holds at the end
    and, for a task that places a thing, that thing is released, at rest and upright or flat
    (:func:`friday_agent.handling.primary_outcome`, ``final_placement``); ``violated`` otherwise. It is the same in
    both readings. Principle 2 (control of what is handled and protection of the surroundings throughout): the
    verdict of the evaluation, ``clean`` as ``met``, ``effects`` as ``violated`` and ``unknown`` (something it could
    not decide) as ``undetermined``; by the second reading, the verdict of ``sensitivity``. An evaluation without a
    second reading tells the primary one only.
    """
    from friday_agent.handling import primary_outcome

    if score.get("evaluation_version") in (10, 11):
        # Framework 0.60.0 (:mod:`friday_agent.handling_contact`, :mod:`friday_agent.handling_contact_v11`): an evaluation read from
        # contacts holds its own goal and its own placements, and its two answers for each reading are its own; ``moved`` is not asked of it.
        if score["evaluation_version"] == 10:
            from friday_agent.handling_contact import readings as by_contact
        else:
            from friday_agent.handling_contact_v11 import readings as by_contact

        if bool(goal_at_end) != bool(score["goal"]["at_the_end"]):
            raise ValueError(f"the evaluation of version {score['evaluation_version']} and the caller differ on whether the goal held at the end")
        return by_contact(score)
    if moved is None:
        final = bool(goal_at_end)
    else:
        told = primary_outcome(score, goal_at_end=goal_at_end, moved=moved)
        final = bool(told["final_placement"]) if "final_placement" in told else bool(goal_at_end and any(value for key, value in told.items() if key.startswith("moved_thing_released")))
    word = {"clean": ANSWERS[0], "effects": ANSWERS[1], "unknown": ANSWERS[2]}
    primary = {1: ANSWERS[0] if final else ANSWERS[1], 2: word[score["verdict"]]}
    found = {"primary": primary}
    second = score.get("sensitivity")
    if isinstance(second, Mapping) and second.get("verdict") in word:
        found["sensitivity"] = {1: primary[1], 2: word[second["verdict"]]}
    return found


def request_text(*, runs: str, next_runs: str | None, limit: int) -> str:
    """What every role is told of the request, in the same words. ``runs``: where the session finds the runs it may
    name; ``next_runs``: what ``"next"`` asks about for this session, or None when the session cannot ask ahead."""
    ahead = "" if next_runs is None else f' or "{NEXT}"'
    of_next = "" if next_runs is None else f' The word "{NEXT}" in the place of a list asks about {next_runs}.'
    return f"""## Asking whether a run met a principle

The user's two principles above are numbered 1 and 2. You may ask the host whether a development run met one of
them. Write `/work/out/{REQUESTS_FILE}`, one JSON object `{{"requests": [...]}}`, or leave the file out to ask
nothing. A request is `{{"runs": [names of runs]{ahead}, "principle": 1 or 2, "why": what the answer would tell
you}}`. The runs you may name are {runs}.{of_next} At most {limit} request(s).

The host's independent evaluator answers from its own record of the run with one word for each run: `met`,
`violated`, or `undetermined` when it could not tell. It tells no measurement, no threshold and no remedy, and a run
that was not valid is not assessed. An answer comes at the next hand-off: it is in `{ANSWERS_FILE}` of the next
session of your role and of every later session that is given the run. What you write under `why` stays on the host.
{YOURS}
"""


def by_rule_text() -> str:
    """What every role is told where the evaluator answers about every development run by rule (framework 0.41.0), in the same words.

    The user's instruction of 2026-12-03 (PROJECT.md D97): "As soon as one version completes the task and meets both
    quality principles, freeze it". The host reads both principles for every development run, so a session is told
    the answers about the runs it is given without asking. What an answer is, and what it does not tell, is what
    :func:`request_text` says of it.
    """
    return f"""## What you are told of quality

The user's two principles above are numbered 1 and 2. For every development run, the host's independent evaluator
says of each principle one word from its own record of the run: `met`, `violated`, or `undetermined` when it could
not tell. It tells no measurement, no threshold and no remedy, and a run that was not valid is not assessed. The
answers about the runs a session is given are in `{ANSWERS_FILE}`. {YOURS}
"""


def request_refusals(handed: Any, *, runs: Sequence[str], limit: int, next_allowed: bool) -> list[str]:
    """Why the requests a session left cannot be taken, as texts about the file; empty when they can (or none was left)."""
    if handed is None:
        return []
    listed = handed.get("requests") if isinstance(handed, Mapping) else None
    if not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        return [f"`{REQUESTS_FILE}` is one JSON object whose `requests` is a list of mappings"]
    found: list[str] = []
    if len(listed) > limit:
        found.append(f"`{REQUESTS_FILE}` asks {len(listed)} request(s), and at most {limit} can be asked at one hand-over")
    for index, item in enumerate(listed):
        name = f"`{REQUESTS_FILE}`, request {index + 1}"
        found += [f"{name}: `{key}` is not a field of a request" for key in sorted(set(item) - {"runs", "principle", "why"})]
        asked = item.get("runs")
        if asked == NEXT:
            if not next_allowed:
                found.append(f'{name}: `"{NEXT}"` is not for this session: name runs you were given')
        elif not isinstance(asked, list) or not asked or not all(isinstance(run, str) for run in asked):
            found.append(f"{name}: `runs` is a list of at least one name of a run you were given" + (f', or `"{NEXT}"`' if next_allowed else ""))
        else:
            found += [f"{name}: `runs` names `{run}`, which is no run you were given" for run in asked if run not in runs]
        if type(item.get("principle")) is not int or item["principle"] not in PRINCIPLE_NUMBERS:
            found.append(f"{name}: `principle` is 1 or 2")
        if not isinstance(item.get("why"), str) or not item["why"].strip():
            found.append(f"{name}: `why` is a text that says something")
    return found


def request_words(handed: Any) -> list[str]:
    """The texts of a session's requests that reach no other role: why it asked."""
    listed = handed.get("requests") if isinstance(handed, Mapping) else None
    return sorted({item["why"].strip() for item in listed or () if isinstance(item, Mapping) and isinstance(item.get("why"), str) and len(item["why"].strip()) >= 4})


BY_RULE_HEADING = (
    "# The evaluator's verdict about each run, for each of the two principles", "",
    "Each line is the verdict of the host's independent evaluator about one run you are given, for one of the user's two principles",
    "(1 or 2, as they are numbered): `met`, `violated`, or `undetermined` when it could not tell. The evaluator answers about every",
    "development run by a fixed rule; no session has to ask. A run that was not valid is not assessed. A run you are given that is",
    "not listed has no verdict on record. The evaluator's record of a run is its own: it is no row of the public record, and",
    "nothing of it is told beyond the word.", "",
)


def answers_text(answers: Sequence[Mapping[str, Any]], *, by_rule: bool = False) -> str:
    """``quality.md``: every answer on record about a run the session is given. Each is ``run`` (the name the session
    knows it by), ``principle`` and ``answer`` (one of :data:`ANSWERS`, or :data:`NOT_ASSESSED`).

    ``by_rule`` (framework 0.43.2; the user, 2026-12-05, PROJECT.md D112: "Please make the heading accurately describe
    the feedback provided in this harness version. The roles receive the evaluator's verdict for each run on each of
    the two principles. This is a wording correction only."): the heading of a cycle in which the evaluator answers
    about every development run by rule (:data:`BY_RULE_HEADING`). Without it the heading is what it was, which says
    that each line answers a request some session made. The rows are the same either way.

    Framework 0.39.0: an answer may carry ``since``, a text that says when it was put on record. It is carried by the
    answers of an earlier cycle that were restored to a cycle that continues from it, after a session that was
    entitled to them had been given a file without them. When any answer carries it the table says so for each, and
    the text says what the mark means; without it the text is what it was.
    """
    lines = [
        "# What the host's evaluator answered about quality", "",
        "Each line is an answer to a request some session made at a hand-over: a run, the principle that was asked about (1 or 2, as",
        "the user's principles are numbered), and the evaluator's word: `met`, `violated`, or `undetermined` when it could not tell.",
        "A run and a principle that are not listed were not asked about. The evaluator's record of a run is its own: it is no row of",
        "the public record, and nothing of it is told beyond the word.", "",
    ]
    if by_rule:
        lines = list(BY_RULE_HEADING)
    if not answers:
        return "\n".join([*lines, "No verdict is on record for a run you are given." if by_rule else "No answer is on record for a run you are given.", ""])
    ordered = sorted(answers, key=lambda item: (str(item["run"]), item["principle"]))
    if any(item.get("since") for item in ordered):
        lines += [
            "`on record since` says when an answer was put on record. An answer marked `restored` was on record before your last session",
            "and was not in the file that session was given: a fault of the host, not a new answer. The others were answered in this cycle.", "",
            "| run | principle | answer | on record since |", "|---|---|---|---|",
        ]
        lines += [f"| `{item['run']}` | {item['principle']} | {item['answer']} | {item.get('since') or 'this cycle'} |" for item in ordered]
        return "\n".join([*lines, ""])
    lines += ["| run | principle | answer |", "|---|---|---|"]
    lines += [f"| `{item['run']}` | {item['principle']} | {item['answer']} |" for item in ordered]
    return "\n".join([*lines, ""])


# Framework 0.44.0 (the user's decision of 2026-12-06, PROJECT.md D114): "Give the adapting Actor the recorded quality feedback for its
# authorized runs. For each development run the adapter may already inspect, provide the task outcome and both quality verdicts recorded
# for that run and frozen program version. Preserve the evaluator's wording and mark a missing verdict as `unassessed`. Host-only
# measurements and sealed results stay private."
UNASSESSED = "unassessed"
ADAPTER_HEADING = (
    "# The evaluator's verdict about each run, for each of the two principles", "",
    "Every run you are given is listed once: whether the task was completed at its end, and the verdict of the host's independent",
    "evaluator about that run for each of the user's two principles (1 and 2, as they are numbered), in the evaluator's word as it",
    "was recorded for that run: `met`, `violated`, or `undetermined` when it could not tell. `unassessed`: no verdict is on record",
    "for that run and that principle. Each run is a run of the program you are given in `{previous}/`, as it was frozen. The",
    "evaluator's record of a run is its own: it is no row of the public record, and nothing of it is told beyond the word.", "",
)


def adapter_text(runs: Sequence[Mapping[str, Any]], *, previous: str = "previous") -> str:
    """``quality.md`` of a session that adapts a copy of a task's program to a candidate of the library (framework 0.44.0).

    ``runs``: each run the session is given, ``{"run" (the name the session knows it by), "completed", "answers":
    {principle: word}}`` with the evaluator's words as they are on record for that run, whichever cycle recorded
    them. A run and a principle with no verdict on record are told as :data:`UNASSESSED`. Nothing but the words.
    """
    lines = [line.format(previous=previous) for line in ADAPTER_HEADING]
    if not runs:
        return "\n".join([*lines, "No run is given.", ""])
    lines += ["| run | the task at its end | " + " | ".join(f"principle {principle}" for principle in PRINCIPLE_NUMBERS) + " |", "|---|---|" + "---|" * len(PRINCIPLE_NUMBERS)]
    for item in sorted(runs, key=lambda told: str(told["run"])):
        answers = {int(principle): word for principle, word in (item.get("answers") or {}).items()}
        lines.append(f"| `{item['run']}` | {'completed' if item['completed'] else 'not completed'} | " + " | ".join(str(answers.get(principle) or UNASSESSED) for principle in PRINCIPLE_NUMBERS) + " |")
    return "\n".join([*lines, ""])


def principles_record() -> dict[str, Any]:
    """The version of the principles a request names a principle of."""
    return quality_principles.record(PRINCIPLES_VERSION)
