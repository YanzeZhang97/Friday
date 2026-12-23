"""What the runs on record have exercised of a frozen program: counts only, for the Proposer's ``coverage`` tool.

Read from the public record of each run (the planner's rows, ``event`` ``skill_search``, and the origins of tool calls,
``event`` ``call_origin``) and, where the Host keeps one, from the call watch of the run
(:mod:`friday_agent.isolation.watch`: entries of functions, no value of the simulator). Nothing here ranks, orders by
need, compares with a threshold or suggests: every table is in the order of its names, and a zero is a count like any
other.

Counted, per run set:

- per skill: the plans chosen that hold it (``selected``), the steps the planner executed of it (``executions``), how
  each execution ended (``execution``) and the planner's judgement of each step (``judgements``);
- per condition (``skill.condition``): how often it was evaluated ``holds``, ``fails`` or ``unknown`` in the
  candidates the search rows keep (a search row keeps at most its first candidates: ``considered_omitted`` says how
  many it left out, whose conditions are not counted);
- per effect (``skill.effect``): how often an executed step found it ``confirmed``, ``contradicted`` or
  ``not_observed``;
- the functions of the program with no recorded entry (``functions_never_entered``, with the basis of the reading);
- the conditions whose every evaluation on record gave one and the same status (``conditions_one_value``).
"""

from __future__ import annotations

import ast
import dataclasses
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent.isolation.planner import STATUSES

JUDGEMENTS = ("as_predicted", "unconfirmed", "failed", "deviated")
EFFECT_VERDICTS = ("confirmed", "contradicted", "not_observed")
FUNCTIONS_BASIS = (
    "a function counts as entered when a run's planner rows show the planner called it (a condition evaluated, an effect predicted, "
    "candidates generated, a step validated or executed, the goal or the observation read), when a tool call was made with it on the "
    "call stack, or when the Host's call watch recorded an entry; a helper that calls no tool and that the watch does not watch is "
    "listed here even if it ran"
)
WATCH_FILE = "shared_calls.jsonl"


@dataclasses.dataclass
class RunRecord:
    """One run a role may read, as the Host hands it to the Proposer's tools. Nothing of it but what is named here is read.

    ``public``: the directory of the run's public record (``record.jsonl``); ``rows``: those rows already read (tests,
    or a cache); ``calls``: the rows of the run's call watch, when the Host keeps one; ``verdict``: of a formal run,
    ``{"valid", "completed", "principle_1", "principle_2"}`` as the registered verdict gave it, else None.
    """

    name: str
    task: str
    kind: str = ""  # as the machine names it: "first", "revision", "ordinary", "trial", "retest", ...
    program: str | None = None  # the identity of the program version that ran (bundle hash)
    scene: str = ""  # the start, or the words of the scene of a trial
    public: Path | None = None
    rows: Sequence[Mapping[str, Any]] | None = None
    calls: Sequence[Mapping[str, Any]] | None = None
    calls_file: Path | None = None
    verdict: Mapping[str, Any] | None = None

    def read_rows(self) -> list[Mapping[str, Any]]:
        if self.rows is not None:
            return list(self.rows)
        if self.public is None or not (Path(self.public) / "record.jsonl").is_file():
            return []
        from friday_agent.rows import read_rows

        return read_rows(self.public, "record")

    def read_calls(self) -> list[Mapping[str, Any]]:
        if self.calls is not None:
            return list(self.calls)
        if self.calls_file is None or not Path(self.calls_file).is_file():
            return []
        with open(self.calls_file, encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]


# ------------------------------------------------------------------------------ rows
def planner_rows(rows: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The planner's rows of a public record, in order."""
    return [row["planner"] for row in rows if row.get("event") == "skill_search" and isinstance(row.get("planner"), Mapping)]


def steps_of(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The steps the planner executed in a run, in order: skill, key, how the execution ended, the judgement."""
    found = []
    for told in planner_rows(rows):
        if told.get("kind") == "step" and isinstance(told.get("skill"), str):
            execution = told.get("execution") if isinstance(told.get("execution"), Mapping) else {}
            found.append({"skill": told["skill"], "key": told.get("key"), "execution": execution.get("status"), "judgement": told.get("judgement")})
    return found


def contradicted(rows: Iterable[Mapping[str, Any]]) -> bool:
    """Whether a step of the run ended otherwise than predicted: the planner's judgement of some step is not ``as_predicted`` (today's reading)."""
    return any(step["judgement"] != "as_predicted" for step in steps_of(rows))


def executed(rows: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """By skill, how many steps of it the planner closed in the run (what :func:`friday_agent.cycle_four.trial_reading` reads)."""
    found: dict[str, int] = {}
    for step in steps_of(rows):
        found[step["skill"]] = found.get(step["skill"], 0) + 1
    return found


def _zero(keys: Sequence[str]) -> dict[str, int]:
    return dict.fromkeys(keys, 0)


def _declared(declaration: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
    skills = (declaration or {}).get("skills") if isinstance(declaration, Mapping) else None
    return [skill for skill in skills or () if isinstance(skill, Mapping) and isinstance(skill.get("name"), str)]


def defined_functions(source: str | None) -> list[str]:
    """The functions a program defines at its top level, in the order of the source; empty for a source that does not parse."""
    if not source:
        return []
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    return list(dict.fromkeys(node.name for node in tree.body if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)))


# ------------------------------------------------------------------------------ counts
class _Counts:
    def __init__(self, declaration: Mapping[str, Any] | None) -> None:
        self.skills: dict[str, dict[str, Any]] = {}
        self.conditions: dict[str, dict[str, int]] = {}
        self.effects: dict[str, dict[str, int]] = {}
        self.omitted = 0
        self.entered: set[str] = set()
        self.called: dict[str, set[str]] = {}  # skill -> what the planner called of it: candidates, conditions, predict, validate, execute
        self.model_called: set[str] = set()  # observe, goal, finish, conclude
        for skill in _declared(declaration):
            self.skill(skill["name"])
            for condition in skill.get("conditions") or ():
                if isinstance(condition, Mapping) and isinstance(condition.get("name"), str):
                    self.conditions.setdefault(f"{skill['name']}.{condition['name']}", _zero(STATUSES))
            for effect in skill.get("effects") or ():
                if isinstance(effect, Mapping) and isinstance(effect.get("name"), str):
                    self.effects.setdefault(f"{skill['name']}.{effect['name']}", _zero(EFFECT_VERDICTS))

    def skill(self, name: str) -> dict[str, Any]:
        return self.skills.setdefault(name, {"selected": 0, "executions": 0, "execution": {}, "judgements": _zero(JUDGEMENTS)})

    def add(self, rows: Sequence[Mapping[str, Any]], calls: Sequence[Mapping[str, Any]]) -> None:
        for told in planner_rows(rows):
            kind = told.get("kind")
            if kind in ("start", "observation"):
                self.model_called.add("observe")
            elif kind == "goal_observed":
                self.model_called.add("goal")
                if told.get("finish"):
                    self.model_called.add("finish")
            elif kind == "conclusion":
                self.model_called.add("conclude")
            elif kind == "search":
                self._search(told)
            elif kind == "step" and isinstance(told.get("skill"), str):
                entry = self.skill(told["skill"])
                entry["executions"] += 1
                status = (told.get("execution") or {}).get("status") if isinstance(told.get("execution"), Mapping) else None
                entry["execution"][str(status)] = entry["execution"].get(str(status), 0) + 1
                judgement = told.get("judgement")
                entry["judgements"][str(judgement)] = entry["judgements"].get(str(judgement), 0) + 1
                self.called.setdefault(told["skill"], set()).update(("execute", "completion", "deviation"))
                for effect in told.get("effects") or ():
                    if not isinstance(effect, Mapping):
                        continue
                    name = effect.get("effect") if isinstance(effect.get("effect"), str) else f"(fact {effect.get('fact')})"
                    counted = self.effects.setdefault(f"{told['skill']}.{name}", _zero(EFFECT_VERDICTS))
                    counted[str(effect.get("verdict"))] = counted.get(str(effect.get("verdict")), 0) + 1
        for row in rows:
            if row.get("event") == "call_origin":
                self.entered.update(str(item[0]) for item in row.get("by") or () if isinstance(item, list | tuple) and item)
        for row in calls:
            if row.get("kind") == "entered" and isinstance(row.get("function"), str):
                self.entered.add(row["function"])
            elif row.get("kind") == "end" and isinstance(row.get("entries"), Mapping):
                self.entered.update(str(key).rsplit(":", 1)[0] for key, count in row["entries"].items() if count)

    def _search(self, told: Mapping[str, Any]) -> None:
        chosen = told.get("chosen")
        if isinstance(chosen, Mapping):
            for name in sorted({step.get("skill") for step in chosen.get("steps") or () if isinstance(step, Mapping) and isinstance(step.get("skill"), str)}):
                self.skill(name)["selected"] += 1
        for validation in told.get("validations") or ():
            if isinstance(validation, Mapping) and isinstance(validation.get("skill"), str):
                self.called.setdefault(validation["skill"], set()).add("validate")
        for one_pass in told.get("passes") or ():
            if not isinstance(one_pass, Mapping):
                continue
            self.omitted += int(one_pass.get("considered_omitted") or 0)
            for row in one_pass.get("considered") or ():
                if not isinstance(row, Mapping) or not isinstance(row.get("skill"), str):
                    continue
                skill = row["skill"]
                self.called.setdefault(skill, set()).add("candidates")
                if "goal" in row:
                    self.model_called.add("goal")
                if "predicted" in row:
                    self.called[skill].add("predict")
                for condition in row.get("conditions") or ():
                    if isinstance(condition, Mapping) and isinstance(condition.get("name"), str):
                        counted = self.conditions.setdefault(f"{skill}.{condition['name']}", _zero(STATUSES))
                        counted[str(condition.get("status"))] = counted.get(str(condition.get("status")), 0) + 1
                        self.called[skill].add(f"condition:{condition['name']}")

    def planner_entered(self, declaration: Mapping[str, Any] | None) -> set[str]:
        """The functions of the declaration the planner's rows show it called."""
        found: set[str] = set()
        if not isinstance(declaration, Mapping):
            return found
        for role in self.model_called:
            if isinstance(declaration.get(role), str):
                found.add(declaration[role])
        for skill in _declared(declaration):
            called = self.called.get(skill["name"], set())
            for role in ("candidates", "validate", "execute"):
                if role in called and isinstance(skill.get(role), str):
                    found.add(skill[role])
            checks = skill.get("checks") if isinstance(skill.get("checks"), Mapping) else {}
            for role in ("completion", "deviation"):
                if role in called and isinstance(checks.get(role), str):
                    found.add(checks[role])
            for condition in skill.get("conditions") or ():
                if isinstance(condition, Mapping) and f"condition:{condition.get('name')}" in called and isinstance(condition.get("check"), str):
                    found.add(condition["check"])
            if "predict" in called:
                found.update(effect["predict"] for effect in skill.get("effects") or () if isinstance(effect, Mapping) and isinstance(effect.get("predict"), str))
        return found


def coverage(runs: Sequence[RunRecord], *, source: str | None = None, declaration: Mapping[str, Any] | None = None,
             rows_of: Callable[[RunRecord], Sequence[Mapping[str, Any]]] | None = None) -> dict[str, Any]:
    """The counts of the module's text over ``runs``. ``source`` and ``declaration``: the frozen program and its skill model, for the
    functions never entered and for listing what is declared with a count of zero. ``rows_of`` reads a run's public rows (a cache)."""
    counts = _Counts(declaration)
    listed = []
    for run in runs:
        rows = list(rows_of(run) if rows_of is not None else run.read_rows())
        counts.add(rows, run.read_calls())
        listed.append({"run": run.name, "program": run.program, "rows": len(rows)})
    entered = counts.entered | counts.planner_entered(declaration)
    functions = defined_functions(source)
    conditions = {name: dict(told) for name, told in sorted(counts.conditions.items())}
    one_value = {}
    for name, told in conditions.items():
        statuses = [status for status, count in told.items() if count]
        if len(statuses) == 1:
            one_value[name] = {"status": statuses[0], "evaluations": told[statuses[0]]}
    return {
        "runs": listed,
        "skills": {name: told for name, told in sorted(counts.skills.items())},
        "conditions": conditions,
        "considered_omitted": counts.omitted,
        "effects": {name: dict(told) for name, told in sorted(counts.effects.items())},
        "functions_never_entered": sorted(name for name in functions if name not in entered) if source else None,
        "functions_defined": len(functions) if source else None,
        "functions_basis": FUNCTIONS_BASIS,
        "conditions_one_value": one_value,
    }


# ------------------------------------------------------------------------------ by claim of the program that runs now (Friday 1.0.1)
KIT_PREFIXES = ("kit_", "KIT_")  # the operator's kit: a program's own part may not bind such a name (friday_one.forms)


def cells(rows: Iterable[Mapping[str, Any]]) -> set[str]:
    """What one run showed of the claims, as ``skill.claim=status``: a condition seen with a status, an effect with a verdict, a
    step of a skill with a judgement. The Host's measure of what a trial added; no role is told."""
    counts = _Counts(None)
    counts.add(list(rows), ())
    told = {f"{name}={status}" for table in (counts.conditions, counts.effects) for name, by in table.items() for status, count in by.items() if count}
    return told | {f"{name}={judgement}" for name, entry in counts.skills.items() for judgement, count in entry["judgements"].items() if count}


def shown(rows: Sequence[Mapping[str, Any]], skills: Sequence[str]) -> dict[str, dict[str, Any]]:
    """What one run showed of each of ``skills``, by the reading the Curator's ledger has of a step
    (:func:`friday_one.curation.ledger.planner_steps`): how many steps of it were opened, and each that spoke against it, with the
    binding it ran with (an instance's ports and parameters in it), the effects that were contradicted, and, of a step that failed
    or contradicted an effect, the conditions that had been read as holding. The Host's record; no role is told."""
    from friday_one.curation.ledger import planner_steps

    steps = planner_steps(rows)
    told: dict[str, dict[str, Any]] = {}
    for skill in dict.fromkeys(skills):
        mine = [step for step in steps.values() if step.get("skill") == skill]
        against = []
        for step in mine:
            contradicted_effects = sorted({str(item.get("effect") if item.get("effect") is not None else f"fact:{item.get('fact')}") for item in step["effects"]
                                           if item.get("verdict") == "contradicted"})
            if step.get("judgement") == "failed" or contradicted_effects:
                against.append({"step": step["index"], "judgement": step.get("judgement"), "effects": contradicted_effects, "binding": step.get("binding"),
                                "conditions": [item["name"] for item in step["conditions"] or () if item.get("status") == "holds"] if step.get("joined") else None})
        told[skill] = {"steps": len(mine), "against": against}
    return told


class _Source:
    """The top-level names of a program with what each stands for and which others it uses (no line numbers: a function moved
    in its file is the same function)."""

    def __init__(self, source: str | None) -> None:
        self.body: dict[str, str] = {}
        self.uses: dict[str, set[str]] = {}
        try:
            tree = ast.parse(source or "")
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return
        nodes: dict[str, list[ast.AST]] = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                nodes.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for name in {inner.id for target in targets for inner in ast.walk(target) if isinstance(inner, ast.Name)}:
                    nodes.setdefault(name, []).append(node)
        for name, found in nodes.items():
            self.body[name] = "\n".join(ast.dump(node) for node in found)
            self.uses[name] = {inner.id for node in found for inner in ast.walk(node) if isinstance(inner, ast.Name) and inner.id in nodes} - {name}

    def closure(self, names: Iterable[str]) -> set[str]:
        """``names`` and every top-level name their code uses, at any remove."""
        found: set[str] = set()
        ahead = [name for name in names if name in self.body]
        while ahead:
            name = ahead.pop()
            if name not in found:
                found.add(name)
                ahead += sorted(self.uses[name] - found)
        return found


def _claims_of(declaration: Mapping[str, Any] | None) -> dict[str, tuple[str, str, Mapping[str, Any], Mapping[str, Any]]]:
    """The claims of a skill model by name: ``{"skill.name": (kind, "skill.name" as the planner's rows count it, entry, skill)}``. An
    effect named as a condition of its skill is listed as ``skill.name (effect)``."""
    found: dict[str, tuple[str, str, Mapping[str, Any], Mapping[str, Any]]] = {}
    for skill in _declared(declaration):
        for kind, listed in (("condition", skill.get("conditions")), ("effect", skill.get("effects"))):
            for entry in listed or ():
                if isinstance(entry, Mapping) and isinstance(entry.get("name"), str):
                    name = f"{skill['name']}.{entry['name']}"
                    found[name if name not in found else f"{name} (effect)"] = (kind, name, entry, skill)
    return found


def claim_identities(source: str | None, declaration: Mapping[str, Any] | None, *, scheme: int = 2, ran: Any = None) -> dict[str, str | None]:
    """The identity of each claim of a program (``skill.condition``, ``skill.effect``) as the ledger makes it, by the same function from
    the same inputs (:mod:`friday_one.applicability`): the evidence a program is credited with and the counts the Proposer
    reads start again at the same change. ``scheme``: the campaign's (``evidence.identity_scheme``). ``declaration``: the skill
    model with every skill of the library written out. ``ran``: the program as the ledger reads one that ran (a
    :class:`friday_one.forms.FormalRun`): its source, its monitor, the framework it was handed over under and, for scheme 3,
    its complete declaration. Without one (a program of which no more is on hand) ``source`` and ``declaration`` are all that is read."""
    from friday_one import applicability

    model = declaration if isinstance(declaration, Mapping) else {}
    read = (source or "", model, None, None, scheme, model) if ran is None else (ran.program, model, ran.monitor, ran.environment, scheme, ran.declaration)
    identities = applicability._identities(*read)
    return {name: (identities.claim(str(skill["name"]), kind, str(entry["name"])) or {}).get("identity")
            for name, (kind, _counted, entry, skill) in _claims_of(declaration).items()}


def claims(runs: Sequence[RunRecord], *, program: str | None, version_of: Callable[[str], Sequence[Any] | None],
           rows_of: Callable[[RunRecord], Sequence[Mapping[str, Any]]] | None = None, scopes: Mapping[str, Any] | None = None, scheme: int = 2) -> dict[str, Any]:
    """What the runs on record showed of each claim of ``program``, the program that runs now, in the order of the names:

    - ``counts``: how often it was seen with each status, in runs of a program that holds the claim under the same identity
      (:func:`claim_identities`); ``starts``: from how many distinct starts and scenes; ``before_it_changed``: how often it
      was seen under another, on other code, beside another monitor or under another framework, which is no evidence of it as it stands;
    - ``scope``: what ``scopes`` (track D) says of the claim, unchanged, when given;
    - ``functions``: the program's own functions with no recorded entry that no function on record as entered uses, at any
      remove; and how many others of them have no entry on record though the code of an entered function uses them.

    Counts and scopes only: nothing is ranked and no claim is singled out. ``version_of``: by a program's identity the source
    that ran, its skill model and, where the source holds a library's code too, the program's own part, and last the program as
    the ledger reads one that ran (``ran`` of :func:`claim_identities`); None when it is not on record (its runs then count for
    no claim). A skill taken from the library has its claims here as any other: their identity is read from the code that
    ran, and only the program's own functions are listed as never entered."""

    def identities_of(held: Sequence[Any]) -> dict[str, str | None]:
        return claim_identities(held[0], held[1], scheme=scheme, ran=held[3] if len(held) > 3 else None)

    held = (version_of(program) if program is not None else None) or (None, None)
    source, declaration, *own_part = held
    listed, now = _claims_of(declaration), identities_of(held)
    counted = {name: _zero(STATUSES if listed[name][0] == "condition" else EFFECT_VERDICTS) for name in now}
    seen_from: dict[str, set[str]] = {name: set() for name in now}
    before = dict.fromkeys(now, 0)
    identities: dict[str, dict[str, str | None]] = {}
    entered: set[str] = set()
    of_another = 0
    for run in runs:
        if run.program is not None and run.program not in identities:
            held = version_of(run.program)
            identities[run.program] = identities_of(held) if held is not None else {}
        counts = _Counts(None)
        counts.add(list(rows_of(run) if rows_of is not None else run.read_rows()), run.read_calls())
        if run.program == program:
            entered |= counts.entered | counts.planner_entered(declaration)
        else:
            of_another += 1
        for name, identity in now.items():
            table = counts.conditions if listed[name][0] == "condition" else counts.effects
            told = {status: count for status, count in table.get(listed[name][1], {}).items() if count}
            if told and (identity is None or identities.get(str(run.program), {}).get(name) != identity):
                before[name] += sum(told.values())
            elif told:
                seen_from[name].add(run.scene or run.name)
                for status, count in told.items():
                    counted[name][status] = counted[name].get(status, 0) + count
    code = _Source(source)
    own = [name for name in defined_functions(own_part[0] if own_part else source) if not name.startswith(KIT_PREFIXES)]
    used = code.closure(entered)
    quiet = [name for name in own if name not in entered]
    return {
        "runs": {"of_this_program": len(runs) - of_another, "of_others": of_another},
        "claims": {name: {"kind": listed[name][0], "counts": counted[name], "starts": len(seen_from[name]), "before_it_changed": before[name],
                          **({"scope": scopes[name]} if scopes is not None and name in scopes else {})} for name in sorted(now)},
        "functions": {"own": len(own), "never_entered": sorted(name for name in quiet if name not in used), "no_entry_on_record_but_used_by_one_that_ran": sum(name in used for name in quiet)},
    }
