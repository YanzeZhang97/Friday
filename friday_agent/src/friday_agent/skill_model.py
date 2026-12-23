"""The skill model an actor hands over: its declaration, the check before an episode, and the program composed from it.

A skill model is two files. ``skill_model.json`` is the declaration: the
facts the model observes, the goal, and for each skill its roles and open
parameters, the function that generates its candidates (and, since framework
0.18.0, whether that function returns a whole bounded pool for the planner to
restrict: ``pool``), optionally the function that says whether the motions of
a step are validated (``validate``, framework 0.19.0), its conditions, its
predicted effects, the function that executes it and its checks, each claim
with the records that support it, the records that speak against it and its
scope. ``program.py`` holds the functions the declaration names.

Nothing of the declaration is decoration. :func:`compose` turns it into the
program that runs: the functions of ``program.py`` followed by one call of
the planner (:mod:`friday_agent.isolation.planner`) on the declaration, with
the bounds of the campaign and the ordering of the plan. The planner is the
only entry of the episode; ``program.py`` itself may not call a tool while it
is loaded (the planner's gate refuses it). What the planner does with each
part is in that module.

:func:`check` refuses, without running anything, what cannot run: a
declaration that is not of this form, a function that is not defined at the
top level of the source with the arguments the planner calls it with, a
source the executor would refuse. Its text is about the hand-over only and
can go back to its writer. :func:`notes` says what will run otherwise than
declared (a ``required`` condition on a learned basis is used as advisory).

The declaration is small on purpose: no general planning language, no world
model. The goal of the task and the way an episode is evaluated are not part
of it and cannot be changed by it.

A declaration may name a function ``conclude`` (framework 0.12.0): the
model's own account at the end of an episode, of the complete task, of each
requirement it was given and of what it would have revised. The planner
records what it returns and decides nothing by it.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import skill_instance as instances
from friday_agent.isolation.planner import AFTER_CANCEL, ENTRY_POINT, HARD_BASES, KINDS, ORDERINGS, SOFT_BASES, Bounds, SearchPolicy, read_evidence

SCHEMA = 1
MODEL_FILE = "skill_model.json"
_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,79}")
_TOP = ("schema", "task", "facts", "observe", "goal", "finish", "conclude", "skills")
_SKILL = ("name", "does", "roles", "parameters", "candidates", "pool", "validate", "conditions", "effects", "execute", "checks", "cost_steps")
_CONDITION = ("name", "claim", "kind", "basis", "check", "observe", "support", "counterexamples", "scope")
_EFFECT = ("name", "claim", "predict", "tolerance", "needed_by", "support", "counterexamples", "scope")
_CHECKS = ("progress", "completion", "deviation")
_PROGRESS = ("watch", "by", "on_cancel")
# How many positional arguments the planner calls each function with.
ARITY = {"observe": 2, "goal": 1, "finish": 1, "conclude": 3, "candidates": 3, "validate": 2, "check": 2, "predict": 2, "execute": 2, "completion": 3, "deviation": 3}
SIGNATURES = {
    "observe": "observe(previous, focus)",
    "goal": "check(facts)",
    "finish": "finish(facts)",
    "conclude": "conclude(facts, history, end)",
    "candidates": "candidates(facts, limit, history)",
    "validate": "validate(facts, binding)",
    "check": "check(facts, binding)",
    "predict": "predict(facts, binding)",
    "execute": "execute(facts, binding)",
    "completion": "completion(before, after, binding)",
    "deviation": "deviation(before, after, binding)",
}


def sha256_of(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(_text(item) for item in value)


def _keys(mapping: Mapping[str, Any], allowed: Sequence[str], where: str, found: list[str]) -> None:
    extra = sorted(set(mapping) - set(allowed))
    if extra:
        found.append(f"{where}: unknown {'entry' if len(extra) == 1 else 'entries'} {', '.join(extra)}; it has: {', '.join(allowed)}")


def _functions(source: str) -> dict[str, int | None] | None:
    """The functions defined at the top level of ``source``: how many positional arguments each takes (None: any)."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    found: dict[str, int | None] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            arguments = node.args
            flexible = arguments.vararg is not None or arguments.defaults or arguments.kwonlyargs
            found[node.name] = None if flexible else len(arguments.posonlyargs) + len(arguments.args)
    return found


class _Checker:
    def __init__(self, functions: Mapping[str, int | None]) -> None:
        self.functions = functions
        self.found: list[str] = []
        self.notes: list[str] = []

    def function(self, value: Any, role: str, where: str, optional: bool = False) -> None:
        if value is None and optional:
            return
        if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
            self.found.append(f"{where}: names a function of program.py by its name (called as `{SIGNATURES[role]}`)")
            return
        if value not in self.functions:
            self.found.append(f"{where}: program.py defines no function `{value}` at its top level")
            return
        arity = self.functions[value]
        if arity is not None and arity != ARITY[role]:
            self.found.append(f"{where}: `{value}` takes {arity} argument{'s' if arity != 1 else ''}; it is called as `{SIGNATURES[role]}`")

    def claim(self, entry: Mapping[str, Any], where: str) -> None:
        for name in ("support", "counterexamples"):
            if not _texts(entry.get(name)):
                self.found.append(f"{where}.{name}: a list of the records it names, each a text (an empty list when there is none)")
        if not _text(entry.get("scope")):
            self.found.append(f"{where}.scope: a text that says where the claim was seen to hold and where it was not tried")
        if not _text(entry.get("claim")):
            self.found.append(f"{where}.claim: a text that says what is claimed")

    def model(self, model: Any) -> None:
        found = self.found
        if not isinstance(model, dict):
            found.append("skill_model.json must be a JSON object")
            return
        # ``evidence`` (framework 1.0.1) is the Host's entry: the records of the skills' steps with their bindings, in the form
        # the planner reads. Any other entry of that name is an unknown entry, in the words it always had.
        _keys({key: value for key, value in model.items() if key != EVIDENCE} if host_evidence(model.get(EVIDENCE)) else model, _TOP, "skill_model.json", found)
        if model.get("schema") != SCHEMA:
            found.append(f"schema: {SCHEMA}")
        if not _text(model.get("task")):
            found.append("task: the instruction of the task, word for word")
        facts = model.get("facts")
        if not isinstance(facts, dict) or not facts or not all(_NAME.fullmatch(name) and _text(text) for name, text in facts.items()):
            found.append("facts: an object that maps each fact `observe` can return (lower-case name) to a text: what it means, its frame and unit, how it is observed")
            facts = {}
        self.function(model.get("observe"), "observe", "observe")
        goal = model.get("goal")
        if not isinstance(goal, dict):
            found.append("goal: an object with `check` (a function) and `meaning` (a text)")
        else:
            _keys(goal, ("check", "meaning"), "goal", found)
            self.function(goal.get("check"), "goal", "goal.check")
            if not _text(goal.get("meaning")):
                found.append("goal.meaning: a text that says from which facts the goal is judged")
        self.function(model.get("finish"), "finish", "finish", optional=True)
        # Optional (framework 0.12.0): the model's own account at the end of an episode. It decides nothing.
        self.function(model.get("conclude"), "conclude", "conclude", optional=True)
        skills = model.get("skills")
        if not isinstance(skills, list) or not skills or not all(isinstance(skill, dict) for skill in skills):
            found.append("skills: a list of at least one skill, each an object")
            return
        names = [skill.get("name") for skill in skills]
        conditions_of = {
            skill.get("name"): {item.get("name") for item in skill.get("conditions") or () if isinstance(item, dict)}
            for skill in skills
        }
        for index, skill in enumerate(skills):
            name = skill.get("name")
            where = f"skills[{index}]" if not isinstance(name, str) else f"skill `{name}`"
            # ``schema`` and ``wired`` (framework 1.0.1) are written together where a task takes a schema of its library
            # (``skill_package.expand_declaration``). Anything else of these names is an unknown entry, in the words it always had.
            taken = instances.SCHEMA in skill and instances.written(skill, facts)
            _keys({key: value for key, value in skill.items() if key not in (instances.SCHEMA, instances.WIRED)} if taken else skill, _SKILL, where, found)
            if not isinstance(name, str) or _NAME.fullmatch(name) is None:
                found.append(f"{where}.name: a lower-case name (letters, digits, `_`)")
            elif names.count(name) > 1:
                found.append(f"{where}: two skills have this name")
            if not _text(skill.get("does")):
                found.append(f"{where}.does: a text that says what the skill does")
            for part, what in (("roles", "each role to the observed thing that can fill it"), ("parameters", "each parameter that is chosen at run time to what it is chosen from")):
                value = skill.get(part)
                if not isinstance(value, dict) or not all(_NAME.fullmatch(key) and _text(text) for key, text in value.items()):
                    found.append(f"{where}.{part}: an object that maps {what} (texts; `{{}}` when there is none)")
            self.function(skill.get("candidates"), "candidates", f"{where}.candidates")
            self.function(skill.get("execute"), "execute", f"{where}.execute")
            cost = skill.get("cost_steps")
            if type(cost) not in (int, float) or cost < 0:
                found.append(f"{where}.cost_steps: the control steps the skill is expected to take, a non-negative number")
            if "pool" in skill and type(skill["pool"]) is not bool:
                # Optional (framework 0.18.0): the generator returns its whole bounded pool and the planner restricts a pass.
                found.append(f"{where}.pool: true or false: whether `candidates` returns its whole pool for the planner to restrict (may be left out)")
            if "validate" in skill:
                # Optional (framework 0.19.0): says whether the motions of a step are validated, refused or unknown.
                self.function(skill["validate"], "validate", f"{where}.validate")
            conditions = skill.get("conditions")
            if not isinstance(conditions, list) or not all(isinstance(item, dict) for item in conditions):
                found.append(f"{where}.conditions: a list of conditions, each an object (an empty list when there is none)")
                conditions = []
            seen: set[str] = set()
            for position, item in enumerate(conditions):
                label = item.get("name")
                at = f"{where}.conditions[{position}]" if not isinstance(label, str) else f"{where}, condition `{label}`"
                _keys(item, _CONDITION, at, found)
                if not isinstance(label, str) or _NAME.fullmatch(label) is None or label in seen:
                    found.append(f"{at}.name: a lower-case name, used once in the skill")
                else:
                    seen.add(label)
                if item.get("kind") not in KINDS:
                    found.append(f"{at}.kind: one of {', '.join(KINDS)}")
                if item.get("basis") not in HARD_BASES + SOFT_BASES:
                    found.append(f"{at}.basis: one of {', '.join(HARD_BASES + SOFT_BASES)}")
                elif item.get("kind") == "required" and item.get("basis") in SOFT_BASES:
                    self.notes.append(
                        f"{at}: declared `required` on the basis `{item['basis']}`; only a condition whose basis is "
                        f"{', '.join(HARD_BASES)} excludes a candidate, so this one is used as `advisory`"
                    )
                self.function(item.get("check"), "check", f"{at}.check")
                observe = item.get("observe", [])
                if not isinstance(observe, list) or not all(isinstance(fact, str) and fact in facts for fact in observe):
                    found.append(f"{at}.observe: a list of facts of `facts` to observe again when the condition is unknown (may be left out)")
                self.claim(item, at)
            effects = skill.get("effects")
            if not isinstance(effects, list) or not all(isinstance(item, dict) for item in effects):
                found.append(f"{where}.effects: a list of effects, each an object")
                effects = []
            if not effects and isinstance(skill.get("effects"), list):
                self.notes.append(f"{where}: no effect is declared, so no search will find that it brings the goal or another skill's condition nearer")
            seen = set()
            for position, item in enumerate(effects):
                label = item.get("name")
                at = f"{where}.effects[{position}]" if not isinstance(label, str) else f"{where}, effect `{label}`"
                _keys(item, _EFFECT, at, found)
                if not isinstance(label, str) or _NAME.fullmatch(label) is None or label in seen:
                    found.append(f"{at}.name: a lower-case name, used once in the skill")
                else:
                    seen.add(label)
                self.function(item.get("predict"), "predict", f"{at}.predict")
                tolerance = item.get("tolerance", 0)
                numbers = list(tolerance.values()) if isinstance(tolerance, dict) else [tolerance]
                if not all(type(number) in (int, float) and number >= 0 for number in numbers):
                    found.append(f"{at}.tolerance: a non-negative number, or an object that maps a predicted fact to one (how far an observed number may lie from the predicted one)")
                needed = item.get("needed_by", [])
                if not isinstance(needed, list) or not all(isinstance(target, str) for target in needed):
                    found.append(f"{at}.needed_by: a list of `goal` and `<skill>.<condition>` (may be left out)")
                else:
                    for target in needed:
                        skill_name, _, condition = target.partition(".")
                        if target != "goal" and condition not in conditions_of.get(skill_name, ()):
                            found.append(f"{at}.needed_by: `{target}` is neither `goal` nor a condition of a skill, written `<skill>.<condition>`")
                self.claim(item, at)
            checks = skill.get("checks")
            if not isinstance(checks, dict):
                found.append(f"{where}.checks: an object with `progress`, `completion` and `deviation`")
                continue
            _keys(checks, _CHECKS, f"{where}.checks", found)
            self.function(checks.get("completion"), "completion", f"{where}.checks.completion", optional=True)
            self.function(checks.get("deviation"), "deviation", f"{where}.checks.deviation", optional=True)
            progress = checks.get("progress")
            if not isinstance(progress, list) or not all(isinstance(item, dict) for item in progress):
                found.append(f"{where}.checks.progress: a list (may be empty) of what is watched while the skill runs, each an object")
                continue
            for position, item in enumerate(progress):
                at = f"{where}.checks.progress[{position}]"
                _keys(item, _PROGRESS, at, found)
                if not _text(item.get("watch")) or item.get("by") not in ("monitor", "program"):
                    found.append(f"{at}: `watch` (a text: what is watched and what it shows) and `by` (`monitor` or `program`)")
                cancel = item.get("on_cancel")
                if cancel is not None and not (
                    isinstance(cancel, dict) and set(cancel) == {"reason", "then"} and _text(cancel.get("reason")) and cancel.get("then") in AFTER_CANCEL
                ):
                    found.append(
                        f"{at}.on_cancel: an object with `reason` (the reason `execute` reports when the monitor cancelled the skill) "
                        f"and `then` (one of {', '.join(AFTER_CANCEL)}: judge the skill by its checks, or count it as failed)"
                    )


def calls_while_loaded(source: str, tool_names: Sequence[str]) -> list[str]:
    """The tool calls a source makes while it is loaded, as texts with their lines. Nothing is executed.

    A source of a skill model is loaded before the planner starts; a tool
    that is called then is refused by the planner's gate and the program
    fails. Found here: a tool called at the top level, and a function of the
    source called at the top level that calls a tool, itself or through
    other functions of the source. What is reached in another way (a
    function passed as a value and called later) is found by the gate, when
    the episode runs.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    plain_names = {name for name in tool_names if "." not in name}
    spaces = {name.split(".")[0] for name in tool_names if "." in name}

    def tool_of(call: ast.Call) -> str | None:
        target = call.func
        while isinstance(target, ast.Attribute):
            target = target.value
        if isinstance(target, ast.Name) and (
            (target is call.func and target.id in plain_names) or (target is not call.func and target.id in spaces)
        ):
            return ast.unparse(call.func)
        return None

    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    # For each function of the source: a tool it calls, directly or through other functions of the source.
    reaches: dict[str, str] = {}
    for name, node in functions.items():
        direct = next((tool for call in ast.walk(node) if isinstance(call, ast.Call) and (tool := tool_of(call)) is not None), None)
        if direct is not None:
            reaches[name] = f"the tool `{direct}`"
    changed = True
    while changed:
        changed = False
        for name, node in functions.items():
            if name in reaches:
                continue
            for call in ast.walk(node):
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in reaches:
                    reaches[name] = f"{reaches[call.func.id]} through `{call.func.id}`"
                    changed = True
                    break
    found: list[str] = []
    for statement in tree.body:
        if isinstance(statement, ast.FunctionDef):
            continue
        for node in ast.walk(statement):
            if not isinstance(node, ast.Call):
                continue
            tool = tool_of(node)
            if tool is not None:
                found.append(
                    f"program.py, line {node.lineno}: `{tool}` is called while the source is loaded. "
                    "Tools are called inside the functions of the skill model, when the planner calls them"
                )
            elif isinstance(node.func, ast.Name) and node.func.id in reaches:
                found.append(
                    f"program.py, line {node.lineno}: `{node.func.id}` is called while the source is loaded and calls "
                    f"{reaches[node.func.id]}. Nothing of the source runs by itself: the planner is the only entry"
                )
    return found


EVIDENCE = "evidence"  # the entry of a declaration that holds the records the planner scores steps by (1.0.1)


def host_evidence(entry: Any) -> bool:
    """Whether ``entry`` has the form of the evidence a Host writes into a declaration (``planner.read_evidence``)."""
    if not isinstance(entry, dict):
        return False
    try:
        return read_evidence(entry) is not None
    except ValueError:
        return False


def parse(text: str) -> tuple[Any, str | None]:
    try:
        return json.loads(text), None
    except ValueError as error:
        return None, f"skill_model.json is not JSON: {error}"


def check(model_text: str, program_source: str, tool_names: Sequence[str]) -> list[str]:
    """Why this skill model cannot run, as a list of texts; empty when it can. Nothing of it is executed."""
    from friday_agent.development import program_refusal  # the check of a source that upstream's executor makes

    found: list[str] = []
    model, error = parse(model_text)
    if error is not None:
        found.append(error)
    refusal = program_refusal(program_source, tool_names) if isinstance(program_source, str) else "program rejected: no source"
    if refusal is not None:
        found.append(f"program.py: {refusal}")
    functions = _functions(program_source) if isinstance(program_source, str) else None
    if functions is not None and ENTRY_POINT in functions:
        found.append(f"program.py: `{ENTRY_POINT}` is the planner's entry; the source may not define a function of this name")
    if isinstance(program_source, str):
        found.extend(calls_while_loaded(program_source, tool_names))
    if error is None:
        checker = _Checker(functions if functions is not None else {})
        checker.model(model)
        found.extend(checker.found)
        if not found:
            composed = compose(program_source, model_text, ordering="guided", bounds=Bounds())
            refusal = program_refusal(composed, (*tool_names, ENTRY_POINT))
            if refusal is not None:
                found.append(f"the program composed from the model: {refusal}")
    return found


def notes(model_text: str, program_source: str) -> list[str]:
    """What will run otherwise than the declaration says, as a list of texts."""
    model, error = parse(model_text)
    if error is not None:
        return []
    checker = _Checker(_functions(program_source) or {})
    checker.model(model)
    return checker.notes


# ------------------------------------------------------------------------------- compose
class _Reference(str):
    """The name of a function of the source, written into the composed program as the name itself."""


def _literal(value: Any) -> str:
    if isinstance(value, _Reference):
        return str(value)
    if value is None or isinstance(value, bool | int | float | str):
        return repr(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key!r}: {_literal(item)}" for key, item in value.items()) + "}"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(_literal(item) for item in value) + "]"
    raise TypeError(f"{type(value).__name__} cannot be written into a composed program")


def _reference(value: Any) -> _Reference | None:
    return None if value is None else _Reference(value)


def runtime_form(model: Mapping[str, Any]) -> dict[str, Any]:
    """The declaration as the planner reads it: functions by reference, claims by the number of their records."""
    skills = []
    for skill in model["skills"]:
        checks = skill["checks"]
        skills.append(
            {
                "name": skill["name"],
                # Written only where a declaration says it: the program composed from a declaration without a pool is,
                # to the byte, what it was before the entry existed (framework 0.18.0).
                **({"pool": True} if skill.get("pool") is True else {}),
                # And so is a validation of motions (framework 0.19.0): only where a declaration names one.
                **({"validate": _reference(skill["validate"])} if skill.get("validate") is not None else {}),
                # And so is the wiring of an instance of a schema (framework 1.0.1): only for a skill that is one.
                **({instances.WIRED: skill[instances.WIRED]} if skill.get(instances.WIRED) is not None else {}),
                "candidates": _reference(skill["candidates"]),
                "conditions": [
                    {
                        "name": item["name"],
                        "kind": item["kind"],
                        "basis": item["basis"],
                        "check": _reference(item["check"]),
                        "observe": list(item.get("observe", [])),
                        "support": len(item["support"]),
                        "counterexamples": len(item["counterexamples"]),
                    }
                    for item in skill["conditions"]
                ],
                "effects": [
                    {
                        "name": item["name"],
                        "predict": _reference(item["predict"]),
                        "tolerance": item.get("tolerance", 0),
                        "support": len(item["support"]),
                        "counterexamples": len(item["counterexamples"]),
                    }
                    for item in skill["effects"]
                ],
                "execute": _reference(skill["execute"]),
                "completion": _reference(checks.get("completion")),
                "deviation": _reference(checks.get("deviation")),
                "after_cancel": {
                    item["on_cancel"]["reason"]: item["on_cancel"]["then"] for item in checks["progress"] if item.get("on_cancel") is not None
                },
                "cost_steps": skill["cost_steps"],
            }
        )
    told = {
        "observe": _reference(model["observe"]),
        "goal": _reference(model["goal"]["check"]),
        "finish": _reference(model.get("finish")),
        "skills": skills,
    }
    if model.get("conclude") is not None:
        # Written only when the declaration names one: the program composed from a declaration without it is,
        # to the byte, what it was before the entry existed.
        told["conclude"] = _reference(model["conclude"])
    if model.get(EVIDENCE) is not None:
        # Written only when the declaration holds one (1.0.1): without it the composed program is, to the byte, what it was.
        told[EVIDENCE] = model[EVIDENCE]
    return told


MARK = "# ---- composed by Friday from skill_model.json: the planner is the entry of the episode"


def compose(program_source: str, model_text: str, *, ordering: str, bounds: Bounds, policy: SearchPolicy | None = None) -> str:
    """The program that runs: the functions of ``program_source``, then one call of the planner on the model.

    The digest of the declaration is written into the program, so that the
    bundle hash of an episode names the declaration to the byte, and so are
    the ordering and the bounds: the same hand-over under another ordering is
    another bundle, told apart by this one line. The policy of the search
    (framework 0.19.0) is an entry of its own in that line and is written only
    when it is not the first: a program composed without one is, to the byte,
    what it was before the entry existed.
    """
    if ordering not in ORDERINGS:
        raise ValueError(f"the ordering of a search is one of: {', '.join(ORDERINGS)}")
    if policy is not None and not isinstance(policy, SearchPolicy):
        raise TypeError("the policy of a search is a SearchPolicy")
    model = json.loads(model_text)
    options = {"ordering": ordering, "bounds": bounds.to_mapping()}
    if policy is not None and policy.version != 1:
        options["policy"] = policy.to_mapping()
    return (
        f"{program_source.rstrip()}\n\n\n{MARK}\n"
        f"# skill_model.json sha256 {sha256_of(model_text)}\n"
        f"result = {ENTRY_POINT}({_literal(runtime_form(model))}, {_literal(options)})\n"
    )


def declared_summary(model: Mapping[str, Any]) -> dict[str, Any]:
    """What a report says of a declaration without its functions: skills, roles, open parameters, claims and their records."""
    return {
        "facts": sorted(model.get("facts", {})),
        "skills": [
            {
                "name": skill["name"],
                "roles": sorted(skill["roles"]),
                "parameters": sorted(skill["parameters"]),
                "conditions": [
                    {
                        "name": item["name"],
                        "kind": item["kind"],
                        "basis": item["basis"],
                        "support": len(item["support"]),
                        "counterexamples": len(item["counterexamples"]),
                    }
                    for item in skill["conditions"]
                ],
                "effects": [
                    {"name": item["name"], "needed_by": list(item.get("needed_by", [])), "support": len(item["support"]), "counterexamples": len(item["counterexamples"])}
                    for item in skill["effects"]
                ],
                "cost_steps": skill["cost_steps"],
                **({"pool": True} if skill.get("pool") is True else {}),
                **({"validate": True} if skill.get("validate") is not None else {}),
            }
            for skill in model["skills"]
        ],
    }


# --------------------------------------------------------------------------- the example
# The example of the guide an actor is handed (`skill_guide.md`), and of the tests: a hand-over that passes
# the check and runs in the program worker on the arm of the stand-in environment. It is about nothing but
# three joints of an arm: no thing of a scene, no task of the benchmark.
EXAMPLE_PROGRAM = '''RAISED = 0.04
JOINTS = {"second": 1, "third": 2}


def joints():
    return [float(value) for value in get_robot_state().joint_positions["primary"]]


def observe(previous, focus):
    now = joints()
    return {
        "angle": {"value": now[0], "evidence": "first joint as measured"},
        "turned": {"second": now[1], "third": now[2]},
        "pressed": now[1] >= 0.03 and now[0] >= RAISED,
    }


def goal_reached(facts):
    pressed = facts.get("pressed")
    if pressed is None:
        return {"status": "unknown", "evidence": "pressed is not observed"}
    return {"status": "holds" if pressed else "fails", "evidence": "pressed=" + str(pressed)}


def turn(index, by):
    target = joints()
    target[index] = target[index] + by
    moved = move_to_joints(target)
    return {"status": "done" if moved.ok else "failed", "evidence": "steps " + str(moved.steps_executed)}


def raise_candidates(facts, limit, history):
    return [{"roles": {}, "parameters": {"by": 0.05}, "evidence": "the travel of records a and b"}]


def raise_predict(facts, binding):
    return {"angle": facts.get("angle", 0.0) + binding["parameters"]["by"]}


def raise_execute(facts, binding):
    return turn(0, binding["parameters"]["by"])


def press_candidates(facts, limit, history):
    found = []
    for name in ("second", "third"):
        found.append({"roles": {"joint": name}, "parameters": {"by": 0.05}, "evidence": "a joint that can be turned"})
    return found[:limit]


def raised(facts, binding):
    angle = facts.get("angle")
    if angle is None:
        return {"status": "unknown", "evidence": "the first joint is not observed"}
    return {"status": "holds" if angle >= RAISED else "fails", "evidence": "angle " + str(round(angle, 3)) + " against " + str(RAISED)}


def joint_known(facts, binding):
    if binding["roles"]["joint"] == "second":
        return {"status": "holds", "evidence": "the joint of records a and b"}
    return {"status": "unknown", "evidence": "no record of pressing with this joint"}


def press_predict(facts, binding):
    return {"pressed": True}


def press_execute(facts, binding):
    return turn(JOINTS[binding["roles"]["joint"]], binding["parameters"]["by"])


def press_deviation(before, after, binding):
    moved = abs(after.get("angle", 0.0) - before.get("angle", 0.0))
    if moved > 0.02:
        return [{"what": "the first joint moved while pressing", "evidence": "by " + str(round(moved, 3))}]
    return []
'''


def example_model() -> dict[str, Any]:
    """The declaration that goes with :data:`EXAMPLE_PROGRAM`."""
    return {
        "schema": SCHEMA,
        "task": "press while the arm is raised",
        "facts": {
            "angle": "angle of the first joint, radians, measured",
            "turned": "angles of the second and the third joint by name, radians, measured",
            "pressed": "true when the second joint is turned by 0.03 or more while the first is raised",
        },
        "observe": "observe",
        "goal": {"check": "goal_reached", "meaning": "the fact `pressed`"},
        "finish": None,
        "skills": [
            {
                "name": "press",
                "does": "turns one joint by a given angle",
                "roles": {"joint": "the joint that is turned: one of those `turned` names"},
                "parameters": {"by": "how far it is turned, radians"},
                "candidates": "press_candidates",
                "conditions": [
                    {
                        "name": "raised",
                        "claim": "pressing has its effect only while the first joint is at 0.04 or more",
                        "kind": "advisory",
                        "basis": "learned",
                        "check": "raised",
                        "observe": ["angle"],
                        "support": ["record a: pressed at angle 0.05", "record b: pressed at angle 0.06"],
                        "counterexamples": [],
                        "scope": "seen at angles 0.05 and 0.06; not tried between 0.00 and 0.05",
                    },
                    {
                        "name": "joint_known",
                        "claim": "turning the second joint is what presses",
                        "kind": "advisory",
                        "basis": "learned",
                        "check": "joint_known",
                        "support": ["record a", "record b"],
                        "counterexamples": [],
                        "scope": "the third joint was never tried",
                    },
                ],
                "effects": [
                    {
                        "name": "pressed",
                        "claim": "after the turn the fact `pressed` is true",
                        "predict": "press_predict",
                        "needed_by": ["goal"],
                        "support": ["record a", "record b"],
                        "counterexamples": [],
                        "scope": "with both conditions holding",
                    }
                ],
                "execute": "press_execute",
                "checks": {
                    "progress": [],
                    "completion": None,
                    "deviation": "press_deviation",
                },
                "cost_steps": 4,
            },
            {
                "name": "raise_arm",
                "does": "turns the first joint by a given angle",
                "roles": {},
                "parameters": {"by": "how far, radians"},
                "candidates": "raise_candidates",
                "conditions": [],
                "effects": [
                    {
                        "name": "angle",
                        "claim": "the first joint ends where it was sent",
                        "predict": "raise_predict",
                        "tolerance": 0.02,
                        "needed_by": ["press.raised"],
                        "support": ["record a", "record b"],
                        "counterexamples": [],
                        "scope": "travels of 0.05; the joint tolerance of `move_to_joints` is 0.01",
                    }
                ],
                "execute": "raise_execute",
                "checks": {
                    "progress": [{"watch": "the first joint against its target, at the end of the move", "by": "program"}],
                    "completion": None,
                    "deviation": None,
                },
                "cost_steps": 4,
            },
        ],
    }
