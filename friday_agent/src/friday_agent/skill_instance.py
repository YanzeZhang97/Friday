"""A shared skill as a schema, and a task's instance of it: the whole meaning, as functions of plain values (Friday 1.0.1).

In Friday 1.0 a task takes a shared skill as it is, ``{"shared": "<name>"}``: "nothing else of a shared entry can be
changed from a task" (:func:`friday_agent.skill_package.expand_declaration`). The functions of such a skill read and
predict facts under the names its source task gave them, so a task whose facts mean the same under other names cannot
take it. A schema says which names those are; an instance says, for one task, which of the task's facts each stands
for.

**Schema** (in the entry of a package, beside the 1.0 keys)::

    "schema": {"ports":      {"<port>": {"form": <form>, "means": "<a sentence>"}, ...},
               "parameters": {"<name>": {"default": <value>, "means": "<a sentence>"}, ...}}

A *port* is a fact the skill's functions read or predict, by the name they use for it; its *form* says what a value of
it looks like (:func:`form_of`: read from recorded observations, never declared wider than they were). A *parameter*
is a value a task may set in the place of the default; the functions read it as they read a fact, by its name. A
parameter is a value, never code: a number, a truth value, a text or a list of numbers, and a task's value has the
form of the default.

**Instance** (in a task's declaration, in the place of the skill)::

    {"shared": "<name>", "ports": {"<port>": "<fact of the task>", ...}, "parameters": {"<name>": <value>, ...}}

The wiring names a fact of the task for every port and no fact twice. Parameters not named keep their defaults.

**Meaning.** With the wiring ``w`` and the values ``v``:

- every function of the skill is called on the *view* (:func:`view`): the task's facts read through ``w``. Port ``p``
  is the task's fact ``w(p)``, record for record; a parameter is a known value; nothing else of the task is visible,
  so an instance never reads a fact by the accident of its name;
- a prediction about port ``p`` is a prediction about ``w(p)`` (:func:`predicted`); a prediction about a name that is
  no port is a problem that is told, never a fact that is passed on;
- what a condition asks to be observed and the tolerances of an effect, written by port, are the task's facts by
  ``w`` (:func:`expand` writes them so);
- every binding says what it was run with (:func:`recorded`): ``ports``, the wiring, beside ``roles`` and
  ``parameters``, and the instance's values among its ``parameters``.

Under the identity wiring on its source task, a schema whose every touched fact is a port reads and predicts exactly
what the closed skill did. A lift checks the premise; the source gate then runs the instance.

**What does not change.** The code and the declared entry are one for every instance. An entry's identity is computed
from them, the schema included, and from no wiring. A reference without ``ports`` and ``parameters`` to an entry
without ``schema`` is Friday 1.0 to the byte: nothing of this module is called for it.

Nothing here reads a file, runs a function of a program or imports the planner. The Host (lifting, the check of a copy,
the ledger) and the kit (the expansion of a declaration, the planner) call these same functions. Those the planner calls
while an episode runs (``view``, ``predicted``, ``reads``, ``recorded``, ``given``) stand in
:mod:`friday_agent.isolation.instance`, the one package of Friday that is mounted into the worker, and are names of this
module too.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Mapping
from typing import Any

from friday_agent.isolation.instance import PARAMETER_SOURCE, PARAMETERS, PORTS, WIRED, given, predicted, read_wired, reads, recorded, view

SCHEMA = "schema"
REFERENCE_KEYS = (PORTS, PARAMETERS)  # what a reference to a schema says beyond the 1.0 keys
GRADES = ("same", "wider", "table")  # how a fact's form serves a port's, best first (:func:`agreement`)
SIMPLE = ("truth", "number", "text", "none")
ANY = "any"
TOLD_MEMBERS = 8  # members of a mapping that :func:`told` names
_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")  # the kit's rule for the name of a fact


# ------------------------------------------------------------------------------------------------ forms
def form_of(value: Any) -> Any:
    """What a value looks like, as plain JSON: ``truth``, ``number``, ``text``, ``none``; ``{"list": form, "length":
    n}`` for a list whose items are of one form; ``{"items": [form, ...]}`` for one whose items are not;
    ``{"members": {name: form}}`` for a mapping. A truth value is not a number."""
    if type(value) is bool:
        return "truth"
    if type(value) in (int, float):
        return "number"
    if isinstance(value, str):
        return "text"
    if value is None:
        return "none"
    if isinstance(value, (list, tuple)):
        forms = [form_of(item) for item in value]
        one: Any = None
        for form in forms:
            one = join(one, form)
        if not forms or one != ANY:
            return {"list": one, "length": len(forms)}
        return {"items": forms}
    if isinstance(value, Mapping):
        return {"members": {str(name): form_of(item) for name, item in sorted(value.items(), key=lambda pair: str(pair[0]))}}
    return ANY


def _one_form(forms: Iterable[Any]) -> Any:
    one: Any = None
    for form in forms:
        one = join(one, form)
    return one


def join(a: Any, b: Any) -> Any:
    """The narrowest form that holds both: what a fact looks like when it was observed as ``a`` and as ``b``.

    Lists of unequal length are a list of any length; mappings with the same names join name by name; mappings with
    other names are a table (``{"table": form}``: names to values of one form) when every member of both is of one
    form, and otherwise what both always had. Two values of different kinds are ``any``. ``None`` is "nothing seen
    yet" and joins to the other side."""
    if a is None:
        return b
    if b is None or a == b:
        return a
    if ANY in (a, b) or not (isinstance(a, dict) and isinstance(b, dict)):
        return ANY
    if "list" in a and "list" in b:
        return {"list": join(a["list"], b["list"]), "length": a["length"] if a["length"] == b["length"] else None}
    if "items" in a and "items" in b and len(a["items"]) == len(b["items"]):
        return {"items": [join(one, other) for one, other in zip(a["items"], b["items"])]}
    if ("list" in a or "items" in a) and ("list" in b or "items" in b):
        lengths = [form["length"] if "list" in form else len(form["items"]) for form in (a, b)]
        one = _one_form(item for form in (a, b) for item in ([form["list"]] if "list" in form else form["items"]))
        return {"list": one, "length": lengths[0] if lengths[0] == lengths[1] else None}
    if "members" in a and "members" in b:
        if set(a["members"]) == set(b["members"]):
            return {"members": {name: join(a["members"][name], b["members"][name]) for name in a["members"]}}
        one = _one_form([*a["members"].values(), *b["members"].values()])
        if one not in (None, ANY):
            return {"table": one}
        return {"members": {name: join(a["members"][name], b["members"][name]) for name in a["members"] if name in b["members"]}}
    if ("table" in a or "members" in a) and ("table" in b or "members" in b):
        one = _one_form(item for form in (a, b) for item in ([form["table"]] if "table" in form else form["members"].values()))
        return {"table": one} if one not in (None, ANY) else {"members": {}}
    return ANY


def joined(values: Iterable[Any]) -> Any:
    """The form of a fact over the values it was observed with; None when it was never observed."""
    return _one_form(form_of(value) for value in values)


def is_form(form: Any) -> bool:
    if form in SIMPLE or form == ANY:
        return True
    if not isinstance(form, dict):
        return False
    if set(form) == {"list", "length"}:
        return (form["list"] is None or is_form(form["list"])) and (form["length"] is None or type(form["length"]) is int)
    if set(form) == {"items"}:
        return isinstance(form["items"], list) and all(is_form(item) for item in form["items"])
    if set(form) == {"members"}:
        return isinstance(form["members"], dict) and all(isinstance(name, str) and is_form(item) for name, item in form["members"].items())
    if set(form) == {"table"}:
        return is_form(form["table"])
    return False


def _worse(grades: Iterable[str | None]) -> str | None:
    worst = "same"
    for grade in grades:
        if grade is None:
            return None
        if GRADES.index(grade) > GRADES.index(worst):
            worst = grade
    return worst


def agreement(port: Any, fact: Any) -> str | None:
    """Whether a fact observed with the form ``fact`` can stand where a port expects ``port``.

    ``same``: the forms are one. ``wider``: the fact has all the port's form asks for (the same kind; a list of the
    length asked, or of any where none is asked; every member the port names, each agreeing) and more. ``table``:
    both are mappings whose members are of one form, under other names: code that goes through the members serves,
    code that reads one by its name does not, and the forms cannot say which this is. ``None``: it cannot."""
    if port == fact:
        return "same"
    if port == ANY:
        return "wider"
    if fact == ANY or fact is None or not (isinstance(port, dict) and isinstance(fact, dict)):
        return None
    if ("list" in port or "items" in port) and ("list" in fact or "items" in fact):
        if "items" in port:
            theirs = fact["items"] if "items" in fact else None if fact["length"] != len(port["items"]) else [fact["list"]] * len(port["items"])
            if theirs is None or len(theirs) != len(port["items"]):
                return None
            return _worse(["wider" if "list" in fact else "same", *(agreement(one, other) for one, other in zip(port["items"], theirs))])
        length = fact["length"] if "list" in fact else len(fact["items"])
        if port["length"] is not None and port["length"] != length:
            return None
        items = [fact["list"]] if "list" in fact else fact["items"]
        inner = ["wider" if port["list"] is None or item is None else agreement(port["list"], item) for item in items]
        return _worse(["same" if "list" in fact and port["length"] == length else "wider", *inner])
    if "members" in port and "members" in fact:
        mine, theirs = port["members"], fact["members"]
        if set(mine) <= set(theirs):
            return _worse(["same" if set(mine) == set(theirs) else "wider", *(agreement(mine[name], theirs[name]) for name in mine)])
    if ("members" in port or "table" in port) and ("members" in fact or "table" in fact):
        if "members" in port and not port["members"]:
            return "wider"  # a mapping, with no member asked for
        asked = port["table"] if "table" in port else _one_form(port["members"].values())
        given = fact["table"] if "table" in fact else _one_form(fact["members"].values())
        if asked in (None, ANY) or given in (None, ANY) or agreement(asked, given) is None:
            return None
        return _worse(["same" if "table" in fact else "wider", agreement(asked, given)]) if "table" in port else "table"
    return None


def _plural(form: Any) -> str:
    words = {"truth": "truth values", "number": "numbers", "text": "texts", "none": "empty values", ANY: "values of more than one kind"}
    if form is None:
        return "items"
    if isinstance(form, str):
        return words[form]
    if "list" in form or "items" in form:
        return "lists (each " + told(form) + ")"
    return "mappings (each " + told(form) + ")"


def told(form: Any) -> str:
    """A form in words, for a card and a finding."""
    words = {"truth": "a truth value", "number": "a number", "text": "a text", "none": "no value", ANY: "values of more than one kind"}
    if form is None:
        return "never observed"
    if isinstance(form, str):
        return words[form]
    if "list" in form:
        if form["length"] is None:
            return "a list of " + _plural(form["list"])
        return "an empty list" if form["length"] == 0 else f"{form['length']} {_plural(form['list'])}" if form["length"] != 1 else "a list of one: " + told(form["list"])
    if "items" in form:
        return "a list of " + str(len(form["items"])) + ": " + ", ".join(told(item) for item in form["items"])
    if "table" in form:
        return "a mapping of names to " + _plural(form["table"])
    names = sorted(form["members"])
    if not names:
        return "a mapping"
    more = len(names) - TOLD_MEMBERS
    return "a mapping with " + ", ".join(f"{name} ({told(form['members'][name])})" for name in names[:TOLD_MEMBERS]) + (f" and {more} more" if more > 0 else "")


# ------------------------------------------------------------------------------------------------ a schema, a reference
def _named(value: Any) -> bool:
    return isinstance(value, str) and _NAME.fullmatch(value) is not None


def is_value(value: Any) -> bool:
    """What a parameter may hold: a number, a truth value, a text, or a list of numbers. Never code, never a mapping."""
    if type(value) in (bool, int, float, str):
        return True
    return isinstance(value, list) and bool(value) and all(type(item) in (int, float) for item in value)


def schema_problems(schema: Any, skill: Mapping[str, Any] | None = None) -> list[str]:
    """What keeps ``schema`` from being one, in words; empty when nothing does. With the entry it belongs to
    (``skill``): no parameter has the name of one of the entry's roles or open parameters, which a binding records
    beside it, and every fact the entry names in a condition's ``observe`` or in a tolerance is a port. A port may be
    named as a role is: a port is a fact, and the thing a role stands for is often a fact of its task too."""
    if not isinstance(schema, Mapping) or set(schema) - {PORTS, PARAMETERS} or not all(isinstance(schema.get(part, {}), Mapping) for part in (PORTS, PARAMETERS)):
        return [f"`{SCHEMA}` is an object with `{PORTS}` and `{PARAMETERS}`, each an object by name"]
    found: list[str] = []
    ports, parameters = schema.get(PORTS, {}), schema.get(PARAMETERS, {})
    for name, told_ in ports.items():
        if not _named(name) or not isinstance(told_, Mapping) or set(told_) != {"form", "means"} or not is_form(told_["form"]) or not (isinstance(told_["means"], str) and told_["means"].strip()):
            found.append(f"port `{name}`: a lower-case name with `form` (as the host reads it from observations) and `means` (a sentence)")
    for name, told_ in parameters.items():
        if not _named(name) or not isinstance(told_, Mapping) or set(told_) != {"default", "means"} or not is_value(told_["default"]) or not (isinstance(told_["means"], str) and told_["means"].strip()):
            found.append(f"parameter `{name}`: a lower-case name with `default` (a number, a truth value, a text or a list of numbers) and `means` (a sentence)")
    twice = sorted(set(ports) & set(parameters))
    if twice:
        found.append(f"{', '.join(twice)}: a name is a port or a parameter, not both")
    if skill is not None:
        taken = sorted(set(parameters) & (set(skill.get("roles") or {}) | set(skill.get("parameters") or {})))
        if taken:
            found.append(f"{', '.join(taken)}: a role or an open parameter of the skill has this name")
        named = {name for item in skill.get("conditions") or () if isinstance(item, Mapping) for name in item.get("observe") or ()}
        named |= {name for item in skill.get("effects") or () if isinstance(item, Mapping) and isinstance(item.get("tolerance"), Mapping) for name in item["tolerance"]}
        loose = sorted(str(name) for name in named if name not in ports)
        if loose:
            found.append(f"{', '.join(loose)}: a fact the entry names in `observe` or in a tolerance is a port")
    return found


def reference_problems(schema: Mapping[str, Any], reference: Mapping[str, Any], facts: Iterable[str] | None = None,
                       forms: Mapping[str, Any] | None = None) -> list[str]:
    """What keeps a reference from being an instance of ``schema``, in words: every port wired to a fact, no fact
    twice, no other port; every parameter one of the schema's with a value of its default's form. With ``facts`` (the
    names the task declares): every wired fact is one. With ``forms`` (the task's facts as they were observed): each
    agrees with its port's (:func:`agreement`); a fact never observed is not refused here."""
    found: list[str] = []
    ports, parameters = schema.get(PORTS, {}), schema.get(PARAMETERS, {})
    wiring = reference.get(PORTS, {})
    if not isinstance(wiring, Mapping) or not all(isinstance(fact, str) and fact for fact in wiring.values()):
        return [f"`{PORTS}` maps each port of the skill to a fact of the task"]
    missing = [name for name in ports if name not in wiring]
    if missing:
        found.append(f"not wired: {', '.join(missing)}. `{PORTS}` names a fact of the task for each port")
    extra = sorted(str(name) for name in wiring if name not in ports)
    if extra:
        found.append(f"{', '.join(extra)}: no port of the skill; it has: {', '.join(ports) or 'none'}")
    targets = [wiring[name] for name in ports if name in wiring]
    twice = sorted({fact for fact in targets if targets.count(fact) > 1})
    if twice:
        found.append(f"{', '.join(twice)}: a fact of the task is wired to one port")
    declared = None if facts is None else set(facts)
    for name in ports:
        fact = wiring.get(name)
        if fact is None:
            continue
        if declared is not None and fact not in declared:
            found.append(f"port `{name}`: the task declares no fact `{fact}`")
        elif forms is not None and forms.get(fact) is not None and agreement(ports[name]["form"], forms[fact]) is None:
            found.append(f"port `{name}` expects {told(ports[name]['form'])}; the task's `{fact}` was observed as {told(forms[fact])}")
    given = reference.get(PARAMETERS, {})
    if not isinstance(given, Mapping):
        return [*found, f"`{PARAMETERS}` maps a parameter of the skill to a value"]
    for name, value in given.items():
        if name not in parameters:
            found.append(f"`{name}`: no parameter of the skill; it has: {', '.join(parameters) or 'none'}")
        elif not is_value(value) or agreement(form_of(parameters[name]["default"]), form_of(value)) != "same":
            found.append(f"parameter `{name}` takes {told(form_of(parameters[name]['default']))}, as its default is")
    return found


def wired(schema: Mapping[str, Any], reference: Mapping[str, Any]) -> dict[str, Any]:
    """The instance a reference makes of a schema: ``{"ports": {port: fact}, "parameters": {name: value}}``, every
    parameter with the value it runs with (the reference's, else the default)."""
    given = reference.get(PARAMETERS) or {}
    return {PORTS: {name: reference[PORTS][name] for name in schema.get(PORTS, {})},
            PARAMETERS: {name: copy.deepcopy(given[name] if name in given else told_["default"]) for name, told_ in schema.get(PARAMETERS, {}).items()}}


def identity(schema: Mapping[str, Any]) -> dict[str, Any]:
    """The reference keys of the instance in which every port is the fact of its own name and every parameter its default."""
    return {PORTS: {name: name for name in schema.get(PORTS, {})}}


def written(skill: Mapping[str, Any], facts: Iterable[str] | None = None) -> bool:
    """Whether ``skill`` holds a schema and an instance of it, as :func:`expand` writes them into a declaration."""
    schema, made = skill.get(SCHEMA), skill.get(WIRED)
    try:
        return read_wired(made, WIRED) is not None and not schema_problems(schema) and not reference_problems(schema, made, facts) and set(made[PARAMETERS]) == set(schema.get(PARAMETERS, {}))
    except ValueError:
        return False


def expand(entry: Mapping[str, Any], reference: Mapping[str, Any], facts: Iterable[str] | None = None, forms: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The skill as it runs for the task that makes ``reference``: the entry, unchanged but for ``wired`` (the
    instance) and for the facts a condition asks to be observed and the tolerances of an effect, which are the task's
    by the wiring. ``ValueError`` with every problem of the schema and of the reference when there is one (``facts``,
    ``forms``: as :func:`reference_problems` takes them). The entry given is not changed."""
    schema = entry.get(SCHEMA)
    if schema is None:
        raise ValueError(f"`{entry.get('name')}` has no ports: it is taken as it is")
    found = schema_problems(schema, entry) or reference_problems(schema, reference, facts, forms)
    if found:
        raise ValueError("; ".join(found))
    skill = copy.deepcopy(dict(entry))
    instance = wired(schema, reference)
    fact = instance[PORTS]
    for item in skill.get("conditions") or ():
        if isinstance(item, dict) and isinstance(item.get("observe"), list):
            item["observe"] = [fact[name] for name in item["observe"]]
    for item in skill.get("effects") or ():
        if isinstance(item, dict) and isinstance(item.get("tolerance"), dict):
            item["tolerance"] = {fact[name]: value for name, value in item["tolerance"].items()}
    skill[WIRED] = instance
    return skill


def fact_names(names: Iterable[str], instance: Mapping[str, Any]) -> list[str]:
    """Names written by port, as the task's facts (a name that is no port stays)."""
    return [instance[PORTS].get(name, name) for name in names]


__all__ = [
    "ANY", "GRADES", "PARAMETERS", "PARAMETER_SOURCE", "PORTS", "REFERENCE_KEYS", "SCHEMA", "SIMPLE", "WIRED", "agreement", "expand", "fact_names", "form_of", "given",
    "identity", "is_form", "is_value", "join", "joined", "predicted", "reads", "recorded", "reference_problems", "schema_problems", "told", "view", "wired", "written",
]
