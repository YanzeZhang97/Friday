"""A complete skill or a part of one, and one account of what the records show of a verified item (framework 0.53.0).

The user's instruction of 2026-12-11: "Support both complete planner skills and reusable Python functions. ... Let
the Curator choose which tasks and skills to compare. Have it consider whether two tasks can share a complete skill,
including candidate generation, checkable preconditions, predicted effects, execution, and outcome checks. Let it
decide what belongs in the shared entry and what each caller should supply as observations, bindings, parameters, or
goal dependencies. For a plausible complete skill, support registering the same frozen declaration and
implementation in two isolated source-task copies. Compare each copy with its original on matched starts where the
original completed the task with both quality principles met. Report what the caller delegated, whether the planner
selected the entry, whether it executed, what evidence supports its predicted effects, and whether task quality was
preserved. Identify when an effect is confirmed by the program's own check. If the evidence supports a smaller
shared responsibility, let the Curator extract that function and state its scope. Both forms can coexist. Record
later autonomous uptake separately, when a fresh Actor decides what to register or call."

What stood before, and what the first GCP campaign showed. Every part of this path existed: a candidate may be a
complete skill (an entry of the catalog, which a task registers by ``{"shared": name}``) or a function; the first
item of a ranking is verified in copies of the parts of the tasks it names, both copies calling the one frozen
implementation (:mod:`friday_agent.adapter_record`); a copy is compared with its task's own program from starts that
program completed with both principles met (:meth:`friday_agent.cycle_five_host.FiveCore.eligible_starts`); and what
a fresh Actor takes is recorded by itself (``reuse.json``, :func:`friday_agent.cycle_four.uptake_of`). In that
campaign no Curator put a complete skill forward, each for a reason it gave about one skill of its own task, and none
was asked to compare two tasks' skills part by part. And the earlier task of a comparison had no eligible start: its
frozen program was read as taking every name of the library, because it keeps a value under a key that spells a
name of :data:`friday_agent.library.DYNAMIC_NAMES` (corrected in :func:`friday_agent.library.may_take`).

What a cycle does where its registration says so (:data:`TERM`):

- **The Curator compares two tasks' skills part by part** (:data:`WHOLE`, :func:`refusals`). Where the frozen parts
  of two or more tasks are given, the first hand-over of a round carries ``whole_skills``: at least one comparison
  of one skill of each of two tasks, by the five parts of a skill (:data:`PARTS`), with what would belong in one
  entry, what each caller would still supply (:data:`SUPPLIES`), and a decision (:data:`DECISIONS`): a complete
  skill is put forward, a smaller part is, or the code stays in its tasks. Which tasks and skills are compared is
  the session's choice, and so is the decision: the host checks the form, and that a decision names a candidate of
  the form it says. The comparison is kept with the frontier.
- **One account of the item that was verified** (:func:`account`, :func:`text`), for each task whose copy ran. It is
  made by the host from records it already keeps and adds no run and no judgment: what the copy handed to the item
  and what it still supplies (the adapter record, the copy's own ``adaptation.json``), whether the planner chose the
  entry and executed it (the planner's rows), what the planner found of each predicted effect, and what the host's
  evaluator answered about the same run beside the run of the task's own program from the same start. What the
  planner finds of an effect is told as the program's own check (:data:`OWN_CHECK`): the planner compares the
  prediction with facts the task's own ``observe`` returned. The evaluator's answers are told apart
  (:data:`EVALUATOR`), and joined to an effect in one case only: an effect the copy's declaration says its goal
  rests on, in a run the evaluator found completed. The Curator is given the account when the runs come back
  (``verification/account.md``), and the host keeps it with the evidence of the item.

A function has no planner's choice and no predicted effect of its own: its account says what the copy handed to it,
whether its code ran (the host's record of the calls), and what the evaluator answered. What a later task's fresh
Actor does with an entry is no part of an account: it is recorded where it was (``reuse.json``, the frontier's
``uses``), as uptake, and is told apart from a verification by copies.

A cycle that does not name the term is what it was.

Framework 0.58.0 (the user, 2026-12-14, after the blind validation of framework 0.57.0: "`smaller_part` requires a
candidate from the current hand-over, so the Curator cannot formally record that two tasks already share a published
function. [...] A reference to an existing component should count as reuse of that component, and a newly proposed
planner-selectable skill should still meet the existing verification standard."). Where the registration also says
:data:`ALREADY_TERM`, a comparison that decides ``smaller_part`` may name, in the place of a candidate of its own
hand-over, what the published library holds already: by the ID the frontier gives the candidate it was put forward
as, or by the name of its code (:func:`refusals`, ``held``). Nothing is put forward for it and nothing is verified
for it: the comparison is kept as a statement that the two skills share that component, and the host sets beside it
what its own record of the calls shows, the runs of each of the two skills in which that code was entered
(:func:`held_record`). That is component reuse and is told as that: whether two planners selected and executed one
frozen skill is read from the records of the runs alone (:mod:`friday_agent.reuse_account`), and a complete skill
that is put forward is a candidate of the hand-over and is verified as before.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TERM = "whole_skills"       # the key of a registration under which a Curator compares two tasks' skills part by part and is given the account of a verified item
ALREADY_TERM = "shared_already"     # framework 0.58.0: the key under which a comparison may name, as the smaller part two skills share, what the published library holds already
HELD = "held_already"       # of a comparison on record: the component of the published library it names, with what the host's record of the calls shows of it
FIELD = "whole_skills"
ACCOUNT_FILE = "account.md"
PARTS = ("candidates", "conditions", "effects", "execute", "checks")
SUPPLIES = ("observations", "bindings", "parameters", "goal_dependencies")
DECISIONS = ("put_forward", "smaller_part", "keep_local")
FORMS = ("complete_skill", "function")
VERDICTS = ("confirmed", "contradicted", "not_observed")
OWN_CHECK = "the program's own check: the planner compared what was predicted with the facts the task's own `observe` returned after the step"
EVALUATOR = "the host's evaluator, which reads the episode and not the program's facts, and answers about the whole episode"
LIMITS = (
    "What the planner finds of an effect is the program's own check. It shows that the program observed what it predicted, with its own observation.",
    "The evaluator's answers are about the whole episode. They are joined to one effect only where the copy's declaration says its goal rests on that effect and the evaluator found the task completed.",
    "A start is matched, and the copy differs from the task's own program by more than the item: the list of what the copy changed is in `adapters.md`.",
    "Whether the code of the copy relied on what the item returned or commanded is a reading of that code, which the host does not make.",
)

WHOLE_MARK = "### One ranking, one item to verify\n"
WHOLE = """### A complete skill, or a part of one

A skill of a declaration is five parts together: how its candidates are generated, the conditions that are checked
before it is tried, the effects it predicts, its execution, and the checks of its outcome. An entry of the catalog
(`/work/out/package/skill_model.json`) shares all five as one: a task registers the entry by its name, and what it
holds is then the same in every task that registers it. A function shares one responsibility and leaves the rest
with each caller. A library may hold both, also for the same work: an entry of the catalog may call a function that
is offered by itself.

`/work/out/curation.json` also carries `{field}`.
{required}
Each item compares one skill of each of two tasks whose frozen parts you were given, where the two do corresponding
work. Which tasks and which skills you compare is yours to choose:

- `"skills"`: `{{task: the name of a skill of that task's declaration}}`, for two tasks.
- `"parts"`: for each of {parts}, a text: what the two skills have
  in common there and where they differ, from their code and from the records.
- `"shared_entry"`: what would belong in one entry that both tasks register.
- `"caller_supplies"`: what each caller would still supply, as four lists of texts, each of which may be empty:
  `"observations"` (the facts its `observe` returns under the names the entry reads), `"bindings"` (what fills the
  roles of a binding), `"parameters"` (the numbers and choices a caller sets) and `"goal_dependencies"` (which of its
  own conditions, or its goal, rest on an effect of the entry: `needed_by`).
- `"decision"`: one of {decisions}. `put_forward`: the evidence supports one
  complete skill for both tasks, and `"candidate"` names the candidate of kind `complete_skill` that you put forward
  for it, whose `callable` is an entry of the catalog of your package.
  `smaller_part`: the evidence supports a smaller shared responsibility, and `"candidate"` names the candidate of
  another kind that carries it; that candidate says what it takes over and what it leaves with its caller.
  `keep_local`: the records support neither, and no candidate is named.
- `"why"`: the evidence for the decision; with `smaller_part` or `keep_local`, what in the code or in the records
  speaks against sharing the whole skill.

A complete skill that heads your ranking is verified like any first item: name both tasks under `adaptations`. Each
copy registers the one frozen entry in the place of its own skill, and each copy is run beside its task's own program
from starts that program completed with both requirements met. Nothing here says that a whole skill is better than a
part of one, or that either is better than code that stays in its task: each decision is a result as it stands. In a
hand-over after the first of a round, `{field}` stays as the first gave it.

"""
# Framework 0.58.0, told only where the registration says `shared_already`: the smaller part may be one the published library holds.
SMALLER_OLD = ("  `smaller_part`: the evidence supports a smaller shared responsibility, and `\"candidate\"` names the candidate of\n"
               "  another kind that carries it; that candidate says what it takes over and what it leaves with its caller.\n")
SMALLER_NEW = (SMALLER_OLD
               + "  Where the published library holds that responsibility already and both skills use it, `\"candidate\"` names it\n"
                 "  instead: by the ID `frontier.md` gives the candidate it was put forward as, or by the name of its function.\n"
                 "  Nothing is put forward for it then, and no check is asked for it: the host keeps the comparison with what its\n"
                 "  record of the calls shows, the runs of each of the two skills in which that code was entered.\n")
REQUIRED = {True: "You were given the frozen parts of two or more tasks: it is a list with at least one item.",
            False: "You were given the frozen part of one task alone: it is an empty list."}
ACCOUNT_MARK = "### When the runs come back\n\n"
ACCOUNT_TOLD = (
    "`verification/{file}` then tells, for the item that was verified and for each task whose copy ran, what the host\n"
    "reads from the files and the records: what the copy handed to the item and what it still supplies, whether the\n"
    "planner chose the entry and executed it, what the planner found of each effect the entry predicts, and what the\n"
    "host's evaluator answered about the same run and about the run of the task's own program from the same start. What\n"
    "the planner finds of an effect is the program's own check: it compares the prediction with facts the task's own\n"
    "`observe` returned. The evaluator's answers are independent of the program and are about the whole episode. The\n"
    "file makes no reading for you: `relied` and `confirmed` are yours to say.\n\n"
)


def whole_text(tasks: int, *, already: bool = False) -> str:
    """What a Curator is told of the comparison, for a session that is given the frozen parts of ``tasks`` tasks.

    ``already`` (framework 0.58.0, :data:`ALREADY_TERM`): the smaller part may be one the published library holds.
    """
    named = lambda words: ", ".join(f"`{word}`" for word in words[:-1]) + f" and `{words[-1]}`"  # noqa: E731
    told = WHOLE.format(field=FIELD, required=REQUIRED[tasks >= 2], parts=named(PARTS), decisions=named(DECISIONS))
    if not already:
        return told
    if told.count(SMALLER_OLD) != 1:
        raise ValueError("a cycle whose comparisons may name what the library holds already changes the sentence on `smaller_part`, which the text does not hold once")
    return told.replace(SMALLER_OLD, SMALLER_NEW)


def curator_text(text: str, *, tasks: int, already: bool = False) -> str:
    """A Curator's task with the comparison of two tasks' skills and the account of a verified item, in the two places that tell them."""
    for mark, what in ((WHOLE_MARK, "the heading of the ranking"), (ACCOUNT_MARK, "the heading of what a return states")):
        if text.count(mark) != 1:
            raise ValueError(f"a cycle whose Curator compares whole skills changes {what}, which the text holds {text.count(mark)} times")
    if WHOLE.splitlines()[0] in text:
        raise ValueError("a cycle whose Curator compares whole skills tells the comparison once, and the text holds it already")
    return text.replace(WHOLE_MARK, whole_text(tasks, already=already) + WHOLE_MARK).replace(ACCOUNT_MARK, ACCOUNT_MARK + ACCOUNT_TOLD.format(file=ACCOUNT_FILE))


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def refusals(handed: Any, *, skills: Mapping[str, Sequence[str]], kinds: Mapping[str, tuple[str | None, str | None]], entries: Sequence[str] = (), frozen: Sequence[Any] | None = None,
             held: Mapping[str, Mapping[str, Any]] | None = None) -> list[str]:
    """Why the comparisons of a hand-over cannot be taken, as texts about its file; empty when they can.

    ``skills``: by task whose frozen part the session was given, the names of the skills of its declaration, its own
    and those it registers. ``kinds``: by name of a candidate of this hand-over, its kind and the code it names
    (``callable``), or None for an idea. ``entries``: the names of the entries of the catalog of the package that is
    handed over: a complete skill that is put forward is one of them, a declaration with its implementation, which a
    task registers as one. ``frozen``: for a hand-over after the first of a round, the comparisons as the first gave them.

    ``held`` (framework 0.58.0, :data:`ALREADY_TERM`; None where the registration does not say so): by a name a
    comparison may name it by (its ID of the frontier, or the name of its code), what the published library holds
    already and the package that is handed over still holds, with its ``form`` (one of :data:`FORMS`). With
    ``smaller_part`` such a name is taken in the place of a candidate of the hand-over, when it is no complete
    skill. A complete skill that is put forward is a candidate of the hand-over, as before: it is verified.
    """
    if not isinstance(handed, Mapping):
        return []
    listed = handed.get(FIELD)
    if frozen is not None:
        return [] if listed is None or listed == list(frozen) else [f"`{FIELD}` stays as your first hand-over of this round gave it"]
    if not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        return [f"`{FIELD}` is a list of comparisons, each a mapping; it is empty when the frozen part of one task alone is given"]
    if len(skills) < 2:
        return [f"`{FIELD}` compares skills of two tasks, and you were given the frozen part of one: it is an empty list"] if listed else []
    found = [] if listed else [f"`{FIELD}` holds at least one comparison: you were given the frozen parts of {len(skills)} tasks ({', '.join(sorted(skills))})"]
    for index, item in enumerate(listed):
        name = f"`{FIELD}` {index + 1}"
        compared = item.get("skills")
        if not isinstance(compared, Mapping) or len(compared) != 2 or not all(task in skills and skill in skills[task] for task, skill in compared.items()):
            found.append(f"{name}: `skills` maps each of two tasks you were given to a skill of its declaration: " + "; ".join(f"`{task}`: {sorted(names)}" for task, names in sorted(skills.items())))
        parts = item.get("parts")
        if not isinstance(parts, Mapping) or set(parts) != set(PARTS) or not all(_text(said) for said in parts.values()):
            found.append(f"{name}: `parts` says, for each of {list(PARTS)} and nothing else, what the two skills have in common and where they differ")
        found += [f"{name}: `{key}` is a text that says something" for key in ("shared_entry", "why") if not _text(item.get(key))]
        supplies = item.get("caller_supplies")
        if not isinstance(supplies, Mapping) or set(supplies) != set(SUPPLIES) or not all(isinstance(said, list) and all(_text(line) for line in said) for said in supplies.values()):
            found.append(f"{name}: `caller_supplies` holds {list(SUPPLIES)} and nothing else, each a list of texts that may be empty")
        decision, candidate = item.get("decision"), item.get("candidate")
        if decision not in DECISIONS:
            found.append(f"{name}: `decision` is one of {list(DECISIONS)}")
        elif decision == DECISIONS[2]:
            if candidate is not None:
                found.append(f"{name}: with `{DECISIONS[2]}` no candidate is named")
        elif candidate not in kinds:
            if held is not None and decision == DECISIONS[1] and isinstance(candidate, str) and candidate in held:
                if held[candidate].get("form") == FORMS[0]:
                    found.append(f"{name}: with `{DECISIONS[1]}`, `candidate` names something of another kind than `{FORMS[0]}`: `{candidate}` is an entry of the catalog the library holds, a complete skill")
            else:
                found.append(f"{name}: with `{decision}`, `candidate` names a candidate of this hand-over: {sorted(kinds)}"
                             + ("; with `smaller_part` it may name instead what the published library holds already and your package still holds, by its ID in `frontier.md` or by the name of its function"
                                if held is not None and decision == DECISIONS[1] else ""))
        else:
            kind, code = kinds[candidate]
            if decision == DECISIONS[0] and (kind != FORMS[0] or code not in entries):
                found.append(f"{name}: with `{DECISIONS[0]}`, `candidate` names a candidate of kind `{FORMS[0]}` whose `callable` is an entry of the catalog of `/work/out/package/` (`skill_model.json`): `{candidate}` is of kind `{kind}`"
                             + (" and names no code" if code is None else "" if code in entries else f", and `{code}` is no entry of the catalog"))
            if decision == DECISIONS[1] and kind == FORMS[0]:
                found.append(f"{name}: with `{DECISIONS[1]}`, `candidate` names a candidate of another kind than `{FORMS[0]}`: the smaller responsibility the evidence supports")
    return found


def held_record(item: Mapping[str, Any], *, held: Mapping[str, Any], entered: Mapping[tuple[str, str], Mapping[str, Any]], library: str) -> dict[str, Any]:
    """What the host keeps of a comparison that names a component the published library holds already (framework 0.58.0). Static.

    ``held``: the component as :func:`refusals` was given it (``callable``, ``frontier``, ``form``). ``entered``: by
    task and skill, in how many of the skill's runs with the host's record of calls each function of the library was
    entered while the planner executed it (:meth:`friday_agent.cycle_curation.Curation.skills_described`). The
    record says what the session named and what the calls on record show of it for each of the two skills. It is
    component reuse, observed or not: it says nothing of what a planner selected.
    """
    name = held["callable"]
    by_task = {}
    for task, skill in sorted((item.get("skills") or {}).items()):
        calls = entered.get((task, skill))
        by_task[task] = {"skill": skill, "runs_with_the_record_of_calls": None if calls is None else int(calls["runs"]),
                         "runs_in_which_it_was_entered": None if calls is None else int((calls.get("functions") or {}).get(name, 0))}
    observed = [bool(told["runs_in_which_it_was_entered"]) for told in by_task.values()]
    return {"named_as": item.get("candidate"), "callable": name, "frontier": held.get("frontier"), "form": held.get("form"), "library": library, "entered_while_the_planner_executed": by_task,
            "component_reuse": "observed_in_both" if len(observed) == 2 and all(observed) else "observed_in_one" if any(observed) else "not_observed",
            "what": "a component the published library holds, named by the comparison as what the two skills share: nothing is put forward and nothing is verified for it; the runs are the host's record of the calls, "
                    "and whether a planner selected and executed one frozen skill in both tasks is read from the records of the runs, not from this"}


def record(listed: Sequence[Mapping[str, Any]], *, task: str, session: str, at: float, held: Mapping[int, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The comparisons of a hand-over as the frontier keeps them: in the session's words, with the task whose Curator made them and when.

    ``held`` (framework 0.58.0): by the place of a comparison in the list, :func:`held_record` of the component of the published library it names.
    """
    return [{"by_the_curator_of": task, "session": session, "at": at, **{key: item.get(key) for key in ("skills", "parts", "shared_entry", "caller_supplies", "decision", "candidate", "why")},
             **({HELD: dict(held[index])} if held and index in held else {})} for index, item in enumerate(listed)]


def frontier_lines(kept: Sequence[Mapping[str, Any]]) -> list[str]:
    """What ``frontier.md`` tells of the comparisons earlier sessions made, each in the words of its session."""
    if not kept:
        return []
    lines = ["## Skills of two tasks that were compared part by part", "",
             "Each comparison is told in the words of the session that made it. A decision is that session's reading of the records it had.", ""]
    for item in kept:
        of = " and ".join(f"`{skill}` of `{task}`" for task, skill in sorted((item.get("skills") or {}).items()))
        named = f", candidate `{item['candidate']}`" if item.get("candidate") else ""
        if item.get(HELD):
            # Framework 0.58.0: what the comparison names is a component the library held already; beside it, what the host's record of the calls shows.
            told = item[HELD]
            shown = "; ".join(f"`{of_task['skill']}` of `{name}`: " + ("no run of it has the host's record of calls" if not of_task["runs_with_the_record_of_calls"] else
                                                                 f"entered in {of_task['runs_in_which_it_was_entered']} of {of_task['runs_with_the_record_of_calls']} run(s) with the host's record of calls")
                              for name, of_task in sorted(told["entered_while_the_planner_executed"].items()))
            named = f", the function `{told['callable']}` that the library held already (version {told['library']}; nothing was put forward for it. By the host's record of the calls, while the planner executed {shown})"
        lines += [f"- {of} (the Curator of `{item['by_the_curator_of']}`, session {item['session']}): `{item['decision']}`{named}. {item['why']}",
                  f"  One entry would hold: {item['shared_entry']}",
                  "  Each caller would supply: " + "; ".join(f"{key}: {', '.join(item['caller_supplies'][key]) or 'nothing'}" for key in SUPPLIES) + "."]
    return [*lines, ""]


# ----------------------------------------------------------------------------------- the account of a verified item
def delegated(name: str, *, entry: Mapping[str, Any] | None, adapter: Mapping[str, Any] | None, consolidation: Any = None, needed_by: Mapping[str, Sequence[str]] | None = None) -> dict[str, Any]:
    """What a copy handed to an item and what it still supplies, from the adapter record of the copy (:func:`friday_agent.adapter_record.record`). Static.

    ``entry``: the entry of the catalog under that name, or None for a function. ``needed_by``: what the copy's
    declaration says rests on each effect of the entry. ``consolidation``: the copy's ``adaptation.json`` as it was
    accepted, in the words of the session that adapted the copy.
    """
    told: dict[str, Any] = {"form": FORMS[0] if entry is not None else FORMS[1], "said_by_the_session_that_adapted_the_copy": consolidation}
    if adapter is None:
        return {**told, "adapter_record": None}
    declaration, candidate = adapter["declaration"], adapter["the_candidate"]
    told.update(
        the_part_supplies=list(adapter["the_adapter_supplies"]["functions_the_candidate_reads_from_the_part"]),
        the_facts_are_observed_by={"function": adapter["the_observation_behind_an_effect"]["the_facts_are_produced_by"], "code_of": adapter["the_observation_behind_an_effect"]["which_is_code_of"]},
        functions_removed_from_the_program=list(adapter["program"]["removed"]), code_lines={"before": adapter["program"]["code_lines_before"], "after": adapter["program"]["code_lines_after"]},
    )
    if entry is None:
        return {**told, "the_part_calls_it": name in candidate["functions_of_the_candidate_the_part_calls"]}
    registered = (candidate["registered_entries"].get(name) or {})
    conditions = [item for item in entry.get("conditions") or () if isinstance(item, Mapping)]
    effects = [item for item in entry.get("effects") or () if isinstance(item, Mapping)]
    checks = entry.get("checks") if isinstance(entry.get("checks"), Mapping) else {}
    return {
        **told,
        "registered_by_the_copy": name in declaration["shared_registered_after"], "registered_before_the_copy": name in declaration["shared_registered_before"],
        "skills_of_its_own_the_copy_no_longer_declares": list(declaration["own_skills_removed"]),
        "skills_of_its_own_the_copy_still_declares": list(declaration["own_skills_after"]),
        # The five parts of the skill, as the entry holds them: what a task that registers it no longer writes.
        "handed_over_with_the_entry": {
            PARTS[0]: entry.get("candidates"), PARTS[1]: [{"name": item.get("name"), "kind": item.get("kind"), "check": item.get("check")} for item in conditions],
            PARTS[2]: [{"name": item.get("name"), "predict": item.get("predict")} for item in effects], PARTS[3]: entry.get("execute"),
            PARTS[4]: {key: checks.get(key) for key in ("progress", "completion", "deviation") if checks.get(key) is not None},
        },
        "functions_of_the_entry_in_the_library": list(registered.get("functions_of_the_candidate") or ()), "functions_of_the_entry_in_the_part": list(registered.get("functions_of_the_part") or ()),
        "goal_dependencies_the_copy_states": {effect: list(targets) for effect, targets in sorted((needed_by or {}).items())},
    }


def run_reading(rows: Sequence[Mapping[str, Any]], name: str) -> dict[str, Any]:
    """What the planner's rows of one episode show of one skill: the plans that chose it, the steps it executed, and what the planner found of each predicted effect."""
    plans = chosen = 0
    steps: list[dict[str, Any]] = []
    for row in rows:
        told = row.get("planner") if row.get("event") == "skill_search" else None
        if not isinstance(told, Mapping):
            continue
        if told.get("kind") == "search" and isinstance(told.get("chosen"), Mapping):
            plans += 1
            chosen += any(step.get("skill") == name for step in told["chosen"].get("steps") or ())
        elif told.get("kind") == "step" and told.get("skill") == name:
            steps.append({
                "index": told.get("index"), "execution": (told.get("execution") or {}).get("status"), "judgement": told.get("judgement"),
                "effects": [{"effect": effect.get("effect"), "fact": effect.get("fact"), "verdict": effect.get("verdict")} for effect in told.get("effects") or ()],
                "completion_check": (told.get("completion") or {}).get("status"), "deviations": len(told.get("deviations") or ()),
            })
    return {"plans_chosen": plans, "plans_that_hold_it": chosen, "steps": steps}


def _side(run: Mapping[str, Any] | None) -> dict[str, Any] | None:
    return None if run is None else {"run": run.get("run"), "valid": run.get("valid"), "completed": run.get("completed"), "principles": dict(run.get("answers") or {}), "met": run.get("met")}


def account(name: str, *, task: str, entry: Mapping[str, Any] | None, handed: Mapping[str, Any], starts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """One account of an item in one task, from what the host has on record. Nothing is run and nothing is judged.

    ``handed``: :func:`delegated`. ``starts``: one mapping for each matched start of a check about the item:
    ``start``, ``check``, ``route``, ``eligible_by`` (the run that made the start eligible for a replacement check,
    or None), ``original`` and ``copy`` (each None or ``run``, ``valid``, ``completed`` by the host's evaluator,
    ``answers`` by principle, ``met``), ``reading`` (:func:`run_reading` of the copy's run, for an entry of the
    catalog) and ``execution`` (:meth:`friday_agent.cycle_five_host.FiveCore.entry_execution` of the copy's run).
    """
    rests = {effect for effect, targets in (handed.get("goal_dependencies_the_copy_states") or {}).items() if "goal" in targets}
    effects: dict[str, dict[str, Any]] = {}
    for item in (entry or {}).get("effects") or ():
        if isinstance(item, Mapping) and isinstance(item.get("name"), str):
            effects[item["name"]] = {"claim": item.get("claim"), "the_goal_rests_on_it": item["name"] in rests, **{verdict: [] for verdict in VERDICTS}, "runs_the_evaluator_found_completed": []}
    told_starts = []
    for start in starts:
        original, copy, reading = _side(start.get("original")), _side(start.get("copy")), start.get("reading")
        row: dict[str, Any] = {"start": start["start"], "check": start.get("check"), "route": start.get("route"), "eligible_by": start.get("eligible_by"), "original": original, "copy": copy,
                               "execution": {key: (start.get("execution") or {}).get(key) for key in ("state", "why")}}
        if entry is not None and reading is not None and copy is not None:
            row["planner"] = {"plans_chosen": reading["plans_chosen"], "plans_that_hold_it": reading["plans_that_hold_it"], "steps_executed": len(reading["steps"]),
                              "steps_done": sum(step["execution"] == "done" for step in reading["steps"]), "steps_as_predicted": sum(step["judgement"] == "as_predicted" for step in reading["steps"]),
                              "completion_checks": [step["completion_check"] for step in reading["steps"]]}
            for step in reading["steps"]:
                for effect in step["effects"]:
                    if effect["effect"] in effects and effect["verdict"] in VERDICTS:
                        effects[effect["effect"]][effect["verdict"]].append(copy["run"])
            for effect, kept in effects.items():
                if kept["the_goal_rests_on_it"] and copy["run"] in kept[VERDICTS[0]] and copy.get("valid") and copy.get("completed"):
                    kept["runs_the_evaluator_found_completed"].append(copy["run"])
        # Quality is preserved at a start the task's own program completed with both principles met, when the copy did so too. Other starts say nothing of it.
        if original is None or copy is None or not original.get("valid") or not copy.get("valid"):
            row["quality_preserved"] = None
        elif not original.get("met"):
            row["quality_preserved"] = None
            row["why_not_read"] = "the task's own program did not complete the task with both principles met from this start"
        else:
            row["quality_preserved"] = bool(copy.get("met"))
        told_starts.append(row)
    for kept in effects.values():
        for verdict in VERDICTS:
            kept[verdict] = sorted(set(kept[verdict]))
        kept["runs_the_evaluator_found_completed"] = sorted(set(kept["runs_the_evaluator_found_completed"]))
        confirmed, independent = kept[VERDICTS[0]], kept["runs_the_evaluator_found_completed"]
        kept["confirmed_by"] = (None if not confirmed else "the program's own check alone" if not independent
                                else f"the program's own check, and in {len(independent)} of those runs the host's evaluator found the task completed, which the copy's declaration says rests on this effect")
    read = [row["quality_preserved"] for row in told_starts if row["quality_preserved"] is not None]
    return {
        "item": name, "task": task, "form": handed["form"], "delegated": dict(handed), "starts": told_starts, "effects": effects,
        "quality": {"starts_read": len(read), "preserved": sum(read), "lost": len(read) - sum(read)},
        "own_check": OWN_CHECK, "evaluator": EVALUATOR, "limits": list(LIMITS),
    }


def brief(told: Mapping[str, Any]) -> dict[str, Any]:
    """What the frontier keeps of one account (:func:`account`), with the evidence of the item in that task: counts, and for each predicted effect what confirmed it."""
    copies = [row for row in told["starts"] if row.get("copy")]
    planner = [row["planner"] for row in copies if row.get("planner")]
    states: dict[str, int] = {}
    for row in copies:
        states[str(row["execution"]["state"])] = states.get(str(row["execution"]["state"]), 0) + 1
    return {
        "form": told["form"], "copy_runs": len(copies), "code_ran_by_the_hosts_record": states,
        "registered_by_the_copy": told["delegated"].get("registered_by_the_copy"),
        "planner": None if told["form"] != FORMS[0] else {"runs_with_a_chosen_plan_that_holds_it": sum(1 for item in planner if item["plans_that_hold_it"] > 0), "runs_in_which_it_was_executed": sum(1 for item in planner if item["steps_executed"] > 0),
                                                         "runs_in_which_every_step_of_it_was_as_predicted": sum(1 for item in planner if item["steps_executed"] > 0 and item["steps_as_predicted"] == item["steps_executed"])},
        "effects": {name: {**{verdict: len(kept[verdict]) for verdict in VERDICTS}, "the_goal_rests_on_it": kept["the_goal_rests_on_it"], "confirmed_by": kept["confirmed_by"]} for name, kept in told["effects"].items()},
        "quality": dict(told["quality"]),
    }


def evidence_lines(kept: Mapping[str, Any]) -> list[str]:
    """What ``frontier.md`` tells of the account kept with the evidence of an item in one task (:func:`brief`)."""
    quality = kept["quality"]
    ran = ", ".join(f"`{state}` in {count}" for state, count in sorted(kept["code_ran_by_the_hosts_record"].items())) or "no run of a copy"
    lines = [f"the host's account of this verification ({'a complete skill' if kept['form'] == FORMS[0] else 'a function'}; {kept['copy_runs']} run(s) of a copy): whether its code ran, by the host's record: {ran}."]
    if kept.get("planner") is not None:
        planner = kept["planner"]
        lines.append(f"the planner had it in a chosen plan in {planner['runs_with_a_chosen_plan_that_holds_it']} run(s), executed it in {planner['runs_in_which_it_was_executed']}, "
                     f"and judged every step of it as predicted in {planner['runs_in_which_every_step_of_it_was_as_predicted']}.")
    for name, effect in kept["effects"].items():
        lines.append(f"effect `{name}`: confirmed in {effect[VERDICTS[0]]} run(s), contradicted in {effect[VERDICTS[1]]}, not observed in {effect[VERDICTS[2]]}, each by the program's own check"
                     + (f"; confirmed by {effect['confirmed_by']}." if effect["confirmed_by"] else "; no run confirmed it."))
    lines.append(f"quality at the starts the task's own program completed with both requirements met: preserved at {quality['preserved']} of {quality['starts_read']}.")
    return lines


def _answers(side: Mapping[str, Any] | None) -> str:
    if side is None:
        return "no run on record"
    if not side.get("valid"):
        return f"run `{side['run']}`, not valid"
    principles = ", ".join(f"principle {number} `{answer}`" for number, answer in sorted(side["principles"].items())) or "no answer on record about the principles"
    return f"run `{side['run']}`: the task was {'completed' if side.get('completed') else 'not completed'}; {principles}"


def text(accounts: Sequence[Mapping[str, Any]]) -> str:
    """``verification/account.md``: the accounts of the item that was verified, task by task, as a text a Curator reads."""
    show = lambda names: ", ".join(f"`{name}`" for name in names) or "none"  # noqa: E731
    lines = ["# What the records show of the item that was verified", "",
             "Made by the host from the files of the copies and the records of the runs. Nothing here was run for it, and nothing is judged:",
             "whether the code of a copy relied on the item, and whether an independent observation confirmed what it predicted, are yours to say.", "",
             f"- What the planner found of an effect is {OWN_CHECK}.", f"- What is told of the task and of the two principles is by {EVALUATOR}.", ""]
    for told in accounts:
        handed = told["delegated"]
        lines += [f"## `{told['item']}` in `{told['task']}`" + (": an entry of the catalog (a complete skill)" if told["form"] == FORMS[0] else ": a function"), "", "### What the copy handed to it", ""]
        if handed.get("adapter_record", True) is None:
            lines.append("- No copy of this task's part was adapted to the item: nothing is on record of what a caller handed to it.")
        elif told["form"] == FORMS[0]:
            parts = handed["handed_over_with_the_entry"]
            lines += [
                f"- The copy's declaration {'registers the entry' if handed['registered_by_the_copy'] else 'does not register the entry'}"
                + (" (the part it was copied from registered it already)" if handed["registered_before_the_copy"] else "")
                + f". Skills of its own it no longer declares: {show(handed['skills_of_its_own_the_copy_no_longer_declares'])}; still declares: {show(handed['skills_of_its_own_the_copy_still_declares'])}.",
                f"- With the entry the copy takes: candidates from `{parts[PARTS[0]]}`; the conditions {show(item['name'] for item in parts[PARTS[1]])}; the effects {show(item['name'] for item in parts[PARTS[2]])}; "
                f"execution by `{parts[PARTS[3]]}`; the checks {show(f'{key}: {value}' for key, value in parts[PARTS[4]].items())}.",
                f"- Of the functions the entry names, code of the library: {show(handed['functions_of_the_entry_in_the_library'])}; code of the part: {show(handed['functions_of_the_entry_in_the_part'])}.",
                "- Goal dependencies the copy states (`needed_by`): " + ("; ".join(f"`{effect}` → {', '.join(targets)}" for effect, targets in handed["goal_dependencies_the_copy_states"].items()) or "none") + ".",
            ]
        else:
            lines.append(f"- Code of the copy {'names the function' if handed['the_part_calls_it'] else 'does not name the function'}.")
        if handed.get("adapter_record", True) is not None:
            observed = handed["the_facts_are_observed_by"]
            lines += [f"- What the part still supplies to the library's code (functions of the part that code reads): {show(handed['the_part_supplies'])}. The facts are observed by `{observed['function']}`, code of {observed['code_of']}.",
                      f"- Functions removed from the program: {show(handed['functions_removed_from_the_program'])}; lines of code {handed['code_lines']['before']} before, {handed['code_lines']['after']} after."]
        lines += ["", "### Start by start", ""]
        for row in told["starts"]:
            lines.append(f"- Start `{row['start']}` (check `{row['check']}`, route `{row['route']}`" + (f"; eligible by run `{row['eligible_by']}`" if row.get("eligible_by") else "") + "):")
            lines.append(f"  - The task's own program: {_answers(row['original'])}.")
            lines.append(f"  - The copy: {_answers(row['copy'])}.")
            if row.get("planner"):
                planner = row["planner"]
                lines.append(f"  - The planner chose {planner['plans_chosen']} plan(s), {planner['plans_that_hold_it']} of them with the entry; it executed the entry in {planner['steps_executed']} step(s), "
                             f"{planner['steps_done']} ended `done`, {planner['steps_as_predicted']} were judged `as_predicted`; the entry's own completion check said: {', '.join(str(said) for said in planner['completion_checks']) or 'nothing'}.")
            lines.append(f"  - Whether the code of the item ran, by the host's record: `{row['execution']['state']}` ({row['execution']['why']}).")
            preserved = row["quality_preserved"]
            lines.append("  - Quality: " + ("preserved (both runs completed the task with both principles `met`)." if preserved else "not preserved: the copy did not complete the task with both principles `met`." if preserved is False
                                           else f"not read here: {row.get('why_not_read') or 'one side has no valid run'}."))
        if told["effects"]:
            lines += ["", "### The effects the entry predicts", ""]
            for effect, kept in told["effects"].items():
                lines.append(f"- `{effect}`" + (" (the copy's declaration says its goal rests on it)" if kept["the_goal_rests_on_it"] else "") + f": confirmed in {len(kept[VERDICTS[0]])} run(s), contradicted in {len(kept[VERDICTS[1]])}, "
                             f"not observed in {len(kept[VERDICTS[2]])}, each by the program's own check. " + (f"Confirmed by {kept['confirmed_by']}." if kept["confirmed_by"] else "No run confirmed it."))
        quality = told["quality"]
        lines += ["", f"Quality at the starts the task's own program completed with both principles met: preserved at {quality['preserved']} of {quality['starts_read']}.", ""]
    lines += ["## What this does not establish", "", *[f"- {line}" for line in LIMITS], ""]
    return "\n".join(lines)
