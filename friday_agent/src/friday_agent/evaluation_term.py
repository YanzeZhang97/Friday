"""Which evaluation the steps of a cycle read: the registered term ``evaluation_version_9`` (framework 0.59.5).

The user's instruction of 2026-12-20: "Introduce an explicit registered term that enables evaluation version 9 for
newly registered task cycles. Preserve both ``handling.v8.json`` and ``handling.v9.json`` for every subsequent scored
episode. V9 should determine training feedback and acceptance decisions for cycles registered under the new term. V8
should remain available for comparison and reproducibility." And: "Ensure that a missing, invalid or unreproducible
V9 result cannot silently fall back to V8 for a cycle registered under V9."

Evaluation version 9 (:func:`friday_agent.handling.score_handling_v9`) is version 8 with two measurements corrected:
the tilt of a thing is measured against gravity, and a thing is inside its registered carrier when the goal's own
conjunct says so. No reference value, no principle and no criterion differs.

**The term.** ``evaluation_version_9: true`` is a term of a sequence's registration. A sequence that is open is given
it by an addendum of its own registration (:data:`friday_agent.sequence.SEQUENCE_ADDENDUM_TERMS`), between two tasks,
and it holds for the cycles that are registered after. It is no term an addendum of a task's registration may add
(:data:`friday_agent.cycle_core.ADDENDUM_TERMS` does not hold it, and a cycle refuses an addendum that names it): the
evaluation a cycle reads is fixed when the cycle is registered, and nothing changes it afterwards. An addendum
replaces no term and takes none back.

**What a cycle registered under the term holds, in its own text.** The term itself, and a ``scoring`` that names
version 9 (:func:`scoring_of_a_cycle`): ``evaluator`` and ``evaluation_file`` (``handling.v9.json``), the primary
reading, and under ``beside`` the evaluator and the file of version 8, which the same scoring writes for every run and
which no step of the cycle reads. A registration whose term and file do not agree is refused (:func:`registered`).

**One evaluator for one run.** A run is read by the evaluation of the cycle that made and scored it, and by no
other. Three things follow, and each is how the framework already worked:

- the runs of a cycle are read from the file its registration names. One that lacks it, or whose file is not a whole
  evaluation of that version with what its task places, is refused by its name and counts for nothing until it is
  scored: there is no reading of another version in its place;
- the verdicts a later cycle carries from the cycle of an earlier task are the verdicts that cycle recorded, each with
  the cycle that gave it (:meth:`friday_agent.cycle_five_host.FiveCore.answers_carry`: "no run is evaluated again"),
  and where a later cycle reads the evaluation of such a run it reads the file the earlier cycle registered;
- the two sides of a matched check are read by one evaluator: a run on record is cited for the original side only
  when it was scored under the registered rules of the cycle that cites it, the evaluator and its file among them
  (:mod:`friday_agent.cited_runs`, unchanged), and otherwise the original side is run in the cycle that checks.

This module holds no number of the evaluator and does not import it: the two file names are compared with the
evaluator's own in its tests.

**Framework 0.60.0: the term ``evaluation_version_11``.** The user's instruction of 2026-12-20: "implement the
necessary integration so that the new evaluator can become the registered primary evaluator for future training
cycles. Ensure that the same primary evaluation consistently governs" the Actor's feedback and freezing, the
Proposer's counterexamples, the Curator's checks and the host's decisions; "Comparisons between original and
replacement programs must use a consistent evaluator. Preserve the provenance of historical judgments and do not
silently reinterpret previously registered outcomes."

Evaluation version 11 (:mod:`friday_agent.handling_contact_v11`) is no correction of version 8: it reads the two
quality principles from the contacts and forces of the recorded simulator states. Its term is given and held exactly
as the term of version 9 is: a term of a sequence's registration alone, given once by one addendum between two
tasks, never taken back, held in its own text by every cycle registered after it. Such a cycle names
``handling.v11.json`` as the file its steps read, says the criterion of its primary outcome in version 11's words,
and names under ``scoring.beside`` the two evaluations the same scoring writes of every run and no step of the cycle
reads: version 9 and version 8. A sequence may hold the term of version 9 or not when it is given the term of version
11; a cycle that holds both reads version 11. Everything above about one evaluator for one run holds as it is said,
with version 11 in the place of version 9: a run is read by the evaluation of the cycle that made and scored it, the
verdicts of earlier cycles are carried as they were recorded, and a run on record is cited for the original side of a
check only when it was scored under the same registered scoring, so no check compares readings of two evaluators.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

TERM = "evaluation_version_9"
FILE_V8 = "handling.v8.json"      # friday_agent.handling.HANDLING_FILE_V8
FILE_V9 = "handling.v9.json"      # friday_agent.handling.HANDLING_FILE_V9
VERSION_OF_FILE = {FILE_V8: 8, FILE_V9: 9}
EVALUATOR_V9 = ("friday_agent.handling, evaluation version 9 (version 8 with two measurements corrected: the tilt of a thing against gravity, and a carried thing "
                "inside its carrier by the goal's own conjunct), with its two registered readings")
PRIMARY_V9 = "evaluation version 9"
BESIDE = "evaluation version 8 of the same record, written by the same scoring of every run; kept for comparison, read by no step of this cycle and told to no role"

# Framework 0.60.0. The file of version 11 is not among VERSION_OF_FILE: that table is of the versions `friday_agent.handling` reads a placed thing by.
TERM_11 = "evaluation_version_11"
FILE_V11 = "handling.v11.json"    # friday_agent.handling_contact_v11.HANDLING_FILE_V11, friday_agent.scoring_v11.FILE
TERMS = (TERM, TERM_11)
EVALUATOR_V11 = ("friday_agent.handling_contact_v11, evaluation version 11 (the two quality principles read from the contacts and forces of the recorded simulator states: "
                 "docs/research/quality-evaluation-0.60.0-v11.md), with its two registered readings")
PRIMARY_V11 = "evaluation version 11"
PRIMARY_OUTCOME_V11 = ("the benchmark's goal holds at the end and stays held once the robot is gone, every thing the goal places is released, stays where it was left and is carried by "
                       "its destination, oriented as the task states where the task states an orientation, and the verdict of the primary reading is clean")
BESIDE_11 = ("evaluation versions 9 and 8 of the same record, written by the same scoring of every run before version 11 is made; kept for comparison on the host, "
             "read by no step of this cycle and told to no role")
ANSWERS_OF_VERSION_11 = ("met", "violated", "undetermined")      # friday_agent.quality_feedback.ANSWERS
SECOND_READING = "release_tip_measured_and_not_scored"           # friday_agent.handling.SENSITIVITY_READING


def held(registration: Mapping[str, Any]) -> bool:
    """Whether a registration (of a sequence with its addenda merged, or of a cycle) holds the term."""
    return registration.get(TERM) is True


def held_11(registration: Mapping[str, Any]) -> bool:
    """Whether a registration (of a sequence with its addenda merged, or of a cycle) holds the term of evaluation version 11 (framework 0.60.0)."""
    return registration.get(TERM_11) is True


def scoring_of_a_cycle(scoring: Mapping[str, Any], *, under_the_term: bool, eleventh: bool = False) -> dict[str, Any]:
    """The ``scoring`` a cycle is registered with: the sequence's as it is, or, under the term, with version 9 named as what the cycle reads.

    ``scoring``: the scoring of the sequence's registration with what the tasks of the cycle move and place. Under
    the term the sequence has to be one that was registered with evaluation version 8: version 9 is that version
    with two measurements corrected, and of no other.

    ``eleventh`` (framework 0.60.0): the sequence holds the term of evaluation version 11, with the term of version 9
    or without it. The cycle is then registered with version 11 as what it reads (:func:`scoring_of_a_cycle_11`).
    """
    if eleventh:
        return scoring_of_a_cycle_11(scoring, ninth=under_the_term)
    told = dict(scoring)
    if not under_the_term:
        return told
    if told.get("evaluation_file") != FILE_V8:
        raise ValueError(f"the term `{TERM}` goes with a sequence that was registered with evaluation version 8 ({FILE_V8}): this one names {told.get('evaluation_file')!r}")
    told["beside"] = {"evaluator": told.get("evaluator"), "evaluation_file": FILE_V8, "what": BESIDE}
    told["evaluator"] = EVALUATOR_V9
    told["evaluation_file"] = FILE_V9
    told["readings"] = {**dict(told.get("readings") or {}), "primary": PRIMARY_V9}
    return told


def registered(registration: Mapping[str, Any]) -> dict[str, Any]:
    """What a cycle's registration says of the evaluation its steps read: ``file``, ``version`` (None for a file of an earlier form) and ``term``.

    The term and the file go together, and a registration in which they do not is not read: ValueError, with what it
    holds. A registration without the term is read as every version before 0.59.5 read it.
    """
    scoring = registration.get("scoring") or {}
    file = scoring.get("evaluation_file", "handling.v4.json")
    term = registration.get(TERM)
    if term is not None and term is not True:
        raise ValueError(f"`{TERM}` is a switch: it is true or it is not there, and this registration holds {term!r}")
    # Framework 0.60.0: the term of version 11 and its file go together in the same way, and a cycle that holds both terms reads version 11.
    eleventh = registration.get(TERM_11)
    if eleventh is not None and eleventh is not True:
        raise ValueError(f"`{TERM_11}` is a switch: it is true or it is not there, and this registration holds {eleventh!r}")
    if (file == FILE_V11) != (eleventh is True):
        raise ValueError(f"the registration names {file} as the evaluation its steps read and {'holds' if eleventh is True else 'does not hold'} the term `{TERM_11}`: "
                         f"the term and {FILE_V11} go together, and a cycle is registered with both or with neither")
    if eleventh is True:
        return {"file": file, "version": 11, "term": True}
    if (file == FILE_V9) != (term is True):
        raise ValueError(f"the registration names {file} as the evaluation its steps read and {'holds' if term is True else 'does not hold'} the term `{TERM}`: "
                         f"the term and {FILE_V9} go together, and a cycle is registered with both or with neither")
    return {"file": file, "version": VERSION_OF_FILE.get(file), "term": term is True}


def problems_of_version_9(scored: Any) -> list[str]:
    """Why a file that is to be an evaluation of version 9 is not one a cycle reads; empty for one that is.

    A reading with one correction, or with none, is a comparison (:func:`friday_agent.handling.score_handling_v9`
    never writes one): a file that says it left a correction out is not version 9.
    """
    if not isinstance(scored, Mapping):
        return ["it is not an evaluation"]
    found = []
    if scored.get("evaluation_version") != 9:
        found.append(f"it is of evaluation version {scored.get('evaluation_version')!r}")
    corrections = scored.get("corrections")
    if not isinstance(corrections, Mapping) or sorted(corrections) != ["containment", "orientation"] or scored.get("corrections_left_out") != []:
        found.append("it does not hold both corrections of version 9")
    if not isinstance(scored.get("version_8"), Mapping) or scored["version_8"].get("evaluation_version") != 8:
        found.append("it does not tell version 8's reading of the same record beside its own")
    return found


# ------------------------------------------------------------------------------- framework 0.60.0: the term of evaluation version 11
def scoring_of_a_cycle_11(scoring: Mapping[str, Any], *, ninth: bool) -> dict[str, Any]:
    """The ``scoring`` a cycle is registered with under the term ``evaluation_version_11``.

    ``scoring`` is the scoring of the sequence's registration (evaluation version 8, as every sequence is
    registered) with what the tasks of the cycle move and place; ``ninth`` says whether the sequence holds the term
    of version 9 as well, that is, which evaluation the cycles registered just before read. The cycle names version
    11 as its evaluator, its file and its primary reading, and says the criterion of the primary outcome in version
    11's words. ``beside`` names the two evaluations the same scoring writes of every run, the registered words of
    the criterion they decide by, and which of them the cycles before the term read. The second registered reading,
    what is reported, the reference and what each task moves and places are the sequence's, as they are.
    """
    told = dict(scoring)
    if told.get("evaluation_file") != FILE_V8:
        raise ValueError(f"the term `{TERM_11}` goes with a sequence that was registered with evaluation version 8 ({FILE_V8}): this one names {told.get('evaluation_file')!r}")
    criteria = dict(told.get("criteria") or {})
    told["beside"] = {
        "what": BESIDE_11,
        "evaluations": [{"evaluation_version": 9, "evaluator": EVALUATOR_V9, "evaluation_file": FILE_V9}, {"evaluation_version": 8, "evaluator": told.get("evaluator"), "evaluation_file": FILE_V8}],
        "primary_outcome_of_those": criteria.get("primary_outcome"),
        "read_by_the_cycles_before_the_term": 9 if ninth else 8,
    }
    told["evaluator"] = EVALUATOR_V11
    told["evaluation_file"] = FILE_V11
    told["readings"] = {**dict(told.get("readings") or {}), "primary": PRIMARY_V11}
    told["criteria"] = {**criteria, "primary_outcome": PRIMARY_OUTCOME_V11}
    return told


def version_read(registration: Mapping[str, Any]) -> int:
    """The number of the evaluation version a cycle's registration says its steps read, for a text that names it: 11, 9 or 8."""
    return 11 if held_11(registration) else 9 if held(registration) else 8


def problems_of_version_11(scored: Any) -> list[str]:
    """Why a file that is to be an evaluation of version 11 is not one a cycle reads; empty for one that is.

    A cycle reads the evaluation the scoring of a run wrote (:mod:`friday_agent.scoring_v11`): whole, of version 11,
    with an answer to each principle by both registered readings, with the goal it read and whether the record could
    be put back into a scene, and with what it was given and where it comes from (``placed``, ``scored``). An
    evaluation made by another tool for a comparison holds neither and is not read.
    """
    if not isinstance(scored, Mapping):
        return ["it is not an evaluation"]
    found = []
    if scored.get("evaluation_version") != 11:
        found.append(f"it is of evaluation version {scored.get('evaluation_version')!r}")
    second = (scored.get("readings") or {}).get(SECOND_READING) if isinstance(scored.get("readings"), Mapping) else None
    answers = [scored.get("principle_1"), scored.get("principle_2"), *([second.get("principle_1"), second.get("principle_2")] if isinstance(second, Mapping) else [None])]
    if any(answer not in ANSWERS_OF_VERSION_11 for answer in answers):
        found.append("it does not answer both principles by both registered readings")
    if not isinstance(scored.get("goal"), Mapping) or type(scored["goal"].get("at_the_end")) is not bool:
        found.append("it does not say whether the goal held at the end")
    if not isinstance(scored.get("reconstruction"), Mapping) or type(scored["reconstruction"].get("reconstructable")) is not bool:
        found.append("it does not say whether the record could be put back into a scene")
    if "placed" not in scored or not isinstance(scored.get("scored"), Mapping) or scored["scored"].get("by") != "friday_agent.scoring_v11":
        found.append("it was not written by the scoring of a run (it holds no `placed` or no `scored`)")
    return found
