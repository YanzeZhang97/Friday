"""Whether an earlier program still fits the library it is linked with now, and which of its evidence is still its own.

The final verification runs every task's final program against the last library. Between the two the library may have
changed what the program takes from it: a function repaired or withdrawn, another signature, a shared skill's
declaration. 1.0 copied the program's files as they were and froze them, which left two things unsaid:

**The evidence of the program's own skills** (:func:`evidence`). A local skill's conditions and effects carry the runs
that support or contradict them, and the planner reads their counts. A run is credited to a claim by the identity of
the code the claim computes, on the *assembled* program (:func:`friday_one.forms.claim_record`), so a claim whose code
reaches a changed library function is another claim once the program is linked anew. For a claim ``c`` with the
identities ``I_a(c)`` (as authored) and ``I_f(c)`` (as linked now) and its evidence rows ``r``, each with the identity
``I(r)`` under which it was observed::

    credited(c) = { r : I(r) = I_f(c) }        kept, not credited: every other row, under its own identity

This is the rule a submission is credited by (``forms.claim_ledger``), applied at the one place 1.0 did not apply it.
Nothing is dropped: what is not credited stays listed in the linked session's ``forms.json``.

**Whether the program still fits** (:func:`check`). Read statically, nothing runs: each name the program takes from the
library, what changed behind it (its own code, something it reaches, its signature, its declaration, its removal),
the calls that no longer bind, names the program and the later library both define, and the framework's refusals of the
linked program that the authored one did not have. ``incompatible`` is a finding of a static reading, never a reason to
skip a run: a program that can be frozen is run, and the runs say what became of it.

**The numbers of a shared skill** (``library.handed``, :func:`stands`, :func:`handed`). A shared skill's declaration holds
the runs the Host credits to its version, the planner weighs a step by how many they are, and they grow with every later
gate. A program linked anew therefore ran with other numbers than it was verified with even where :func:`check` finds
nothing changed: ``unchanged`` speaks of code and declaration. That is the rule of 1.0 (``live``). Under ``pinned`` such a
program is run as the bundle it was adopted as, and where it is linked anew the record names each number that moved.

Host-side records only: no role reads any of this.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import inspect
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library as library_code
from friday_agent import skill_package

from friday_one import forms

UNCHANGED, COMPATIBLE, INCOMPATIBLE = "unchanged", "changed_compatible", "incompatible"
BINDS = " (a name the package binds)"  # how ``library.may_take`` tells a constant from a function
_KEYS = {"condition": "conditions", "effect": "effects"}
_RECORDS = ("support", "counterexamples")
HANDED, HANDED_AT = "library.handed", "evidence.handed_at"
LIVE, PINNED = "live", "pinned"
AS_ADOPTED, LINKED_ANEW = "as_adopted", "linked_anew"
REFUSED = (f"`methods.{HANDED}` is `{PINNED}`, by which the program of a settled task runs at the final verification with the numbers it was verified with, and `methods.{HANDED_AT}` is `run`, "
           "by which the Host composes those numbers anew at the start of every formal run, the final ones among them: set one of the two to its default")


# ================================================================================================ the evidence
def _monitor(actor_out: Path) -> tuple[str, str] | None:
    source, spec = actor_out / "monitor.py", actor_out / "monitor_spec.json"
    return (source.read_text(encoding="utf-8"), spec.read_text(encoding="utf-8")) if source.is_file() and spec.is_file() else None


def _json(path: Path) -> dict[str, Any]:
    try:
        told = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return told if isinstance(told, dict) else {}


def _written_out(declaration: str, package: Path | str | None) -> str | None:
    try:
        return skill_package.expand_declaration(declaration, package)[0]
    except (OSError, ValueError):
        return None


def evidence(session: Path | str, authored_package: Path | str | None, final_package: Path | str, *,
             scheme: int = forms.IDENTITY_SCHEME) -> tuple[bytes | None, dict[str, Any]]:
    """The declaration of ``session`` as it stands linked with ``final_package``, and its claims (``forms.json``'s form).

    The bytes are the session's own when no claim's credited runs differ. A session without recorded claims (written
    before 1.0 kept them) is read from its files: what its declaration cites was shown of the program it was authored as.
    ``scheme``: the campaign's (``evidence.identity_scheme``); under 3 each of the two programs is read with its declaration
    as the package it is linked with writes it out.
    """
    session = Path(session)
    out = session / "actor_out"
    declaration = out / "skill_model.json"
    if not declaration.is_file():
        return None, {}
    data = declaration.read_bytes()
    try:
        model = json.loads(data)
    except ValueError:
        return data, {}
    if not isinstance(model, dict) or not (out / "program.py").is_file():
        return data, {}
    program = (out / "program.py").read_text(encoding="utf-8")
    monitor = _monitor(out)
    handed = _json(session / "handover.json")
    then = {key: handed.get(key) for key in forms.ENVIRONMENT}
    authored = program if authored_package is None else skill_package.assemble(authored_package, program)
    linked = skill_package.assemble(final_package, program)
    text = data.decode("utf-8")
    complete = (_written_out(text, authored_package), _written_out(text, final_package)) if scheme == 3 else (None, None)
    recorded = _json(session / "forms.json").get("claims") or {}
    claims: dict[str, dict[str, Any]] = {}
    changed = False
    for skill in model.get("skills") or ():
        if not isinstance(skill, dict) or skill_package.SHARED in skill or not isinstance(skill.get("name"), str):
            continue
        for kind, key in _KEYS.items():
            for item in skill.get(key) or ():
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    continue
                label = f"{skill['name']}/{kind}/{item['name']}"
                was = forms.claim_record(authored, model, skill["name"], kind, item["name"], monitor=monitor, environment=then, scheme=scheme, declaration=complete[0]) or {}
                now = forms.claim_record(linked, model, skill["name"], kind, item["name"], monitor=monitor, environment=forms.ENVIRONMENT, scheme=scheme, declaration=complete[1]) or {}
                told = recorded.get(label) or {}
                same_rule = told.get("rule") is not None and told.get("rule") == now.get("rule")
                rows = [{"run": None, "identity": told["identity"] if same_rule else was.get("identity"), "identity_basis": (told if same_rule else was).get("identity_basis"),
                         **{part: list(item.get(part) or ()) for part in _RECORDS}}]
                # A row kept apart earlier has an identity of the rule it was recorded under: under another rule it is comparable to nothing.
                rows += [{**row, "identity": row.get("identity") if same_rule else None} for row in told.get("not_credited") or ()]
                claim: dict[str, Any] = {**now, "authored_identity": was.get("identity"), "support": [], "counterexamples": [], "not_credited": []}
                for row in rows:
                    if row["identity"] is not None and row["identity"] == now.get("identity"):
                        for part in _RECORDS:
                            claim[part] += [one for one in row.get(part) or () if one not in claim[part]]
                    elif any(row.get(part) for part in _RECORDS):
                        claim["not_credited"].append(row)
                if any(list(item.get(part) or ()) != claim[part] for part in _RECORDS):
                    changed = True
                    item.update({part: list(claim[part]) for part in _RECORDS})
                claims[label] = claim
    if isinstance(model.get("evidence"), dict):  # under `evidence.planner_score: steps` the planner is handed rows of steps: those of a step that is another step now go
        from friday_one import applicability

        changed = bool(applicability.relinked(model, authored, linked, monitor=monitor, then=then, environment=forms.ENVIRONMENT, scheme=scheme, declarations=complete)) or changed
    return (json.dumps(model, indent=1, ensure_ascii=False) + "\n").encode("utf-8") if changed else data, claims


# ================================================================================================ the fit
def _parameters(arguments: ast.arguments) -> list[inspect.Parameter]:
    told: list[inspect.Parameter] = []
    positional = [*((arg, inspect.Parameter.POSITIONAL_ONLY) for arg in arguments.posonlyargs), *((arg, inspect.Parameter.POSITIONAL_OR_KEYWORD) for arg in arguments.args)]
    without = len(positional) - len(arguments.defaults)
    for index, (arg, kind) in enumerate(positional):
        told.append(inspect.Parameter(arg.arg, kind, default=inspect.Parameter.empty if index < without else None))
    if arguments.vararg is not None:
        told.append(inspect.Parameter(arguments.vararg.arg, inspect.Parameter.VAR_POSITIONAL))
    for arg, default in zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True):
        told.append(inspect.Parameter(arg.arg, inspect.Parameter.KEYWORD_ONLY, default=inspect.Parameter.empty if default is None else None))
    if arguments.kwarg is not None:
        told.append(inspect.Parameter(arguments.kwarg.arg, inspect.Parameter.VAR_KEYWORD))
    return told


def bind(call: ast.Call, function: ast.FunctionDef) -> str:
    """Whether a call fits a function's signature: ``ok``, ``unknown`` (it unpacks its arguments), or why not."""
    if any(isinstance(arg, ast.Starred) for arg in call.args) or any(word.arg is None for word in call.keywords):
        return "unknown"
    try:
        inspect.Signature(_parameters(function.args)).bind(*[None] * len(call.args), **{str(word.arg): None for word in call.keywords})
    except TypeError as refused:
        return str(refused)
    return "ok"


class _Code:
    """The top level of a package (or of a program): what each name is bound to, and what each name reaches."""

    def __init__(self, texts: Iterable[str]) -> None:
        self.functions: dict[str, ast.FunctionDef] = {}
        self.bound: dict[str, list[str]] = {}
        self.reads: dict[str, set[str]] = {}
        for text in texts:
            for node in ast.parse(text).body:
                if isinstance(node, ast.Import | ast.ImportFrom):
                    continue
                reads = skill_package._reads_of_the_module(node)
                if isinstance(node, ast.FunctionDef):
                    self.functions[node.name] = node
                for name in skill_package._binds(node):
                    if isinstance(node, ast.FunctionDef):  # a later definition of a name is the one that stands
                        self.bound[name], self.reads[name] = [], set()
                    self.bound.setdefault(name, []).append(skill_package._normalised(node))
                    self.reads.setdefault(name, set()).update(reads - {name})

    @classmethod
    def of(cls, package: Path | str) -> _Code:
        return cls(file.text for file in skill_package.load_package(package).files)

    def closure(self, names: Iterable[str]) -> set[str]:
        found: set[str] = set()
        waiting = [name for name in names if name in self.bound]
        while waiting:
            name = waiting.pop()
            if name not in found:
                found.add(name)
                waiting += [read for read in self.reads[name] if read in self.bound]
        return found

    def digest(self, names: Iterable[str]) -> str:
        """The code of ``names`` and of everything they reach, without documentation and positions."""
        return hashlib.sha256(json.dumps([[name, self.bound[name]] for name in sorted(self.closure(names))], ensure_ascii=False).encode("utf-8")).hexdigest()

    def alone(self, name: str) -> str | None:
        """A function's code without its name: what stays when it is renamed."""
        node = self.functions.get(name)
        if node is None:
            return None
        node = copy.deepcopy(node)
        node.name = "_"
        return skill_package._normalised(node)


def _plain(entry: Mapping[str, Any]) -> dict[str, Any]:
    """A shared skill's declaration without the records the Host writes into it."""
    told = copy.deepcopy(dict(entry))
    for key in _KEYS.values():
        for item in told.get(key) or ():
            if isinstance(item, dict):
                for part in _RECORDS:
                    item.pop(part, None)
    return told


def _named(entry: Mapping[str, Any], key: str) -> dict[str, Any]:
    return {str(item.get("name")): item for item in entry.get(key) or () if isinstance(item, Mapping)}


def _declaration_changes(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    a, b = _plain(before), _plain(after)
    told = [f"{key} changed" for key in sorted(set(a) | set(b)) if key not in _KEYS.values() and a.get(key) != b.get(key)]
    for kind, key in _KEYS.items():
        was, now = _named(a, key), _named(b, key)
        told += [f"{kind} `{name}` removed" for name in sorted(set(was) - set(now))] + [f"{kind} `{name}` added" for name in sorted(set(now) - set(was))]
        told += [f"{kind} `{name}`: {field} changed" for name in sorted(set(was) & set(now)) for field in sorted(set(was[name]) | set(now[name]))
                 if field not in ("claim", "scope", "needed_by") and was[name].get(field) != now[name].get(field)]
    return told


def _calls(program: ast.Module, name: str) -> list[tuple[str, ast.Call]]:
    """The program's calls of the module's ``name``, each with the function it stands in."""
    found = []
    for node in program.body:
        if name not in skill_package._reads_of_the_module(node):
            continue
        owner = node.name if isinstance(node, ast.FunctionDef) else "<top level>"
        found += [(owner, item) for item in ast.walk(node) if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == name]
    return found


def check(program: str, declaration: str | None, authored_package: Path | str, final_package: Path | str, *, owners_then: Mapping[str, Mapping[str, Any]] | None = None,
          owners_now: Mapping[str, Mapping[str, Any]] | None = None, withdrawn: Mapping[str, Any] | None = None, refusals: Sequence[str] = ()) -> dict[str, Any]:
    """What changed behind each name ``program`` takes from the library, and whether the program still fits (see the module's text).

    ``owners_then``, ``owners_now``: name -> ``{entry, version}`` of the two releases; ``withdrawn``: entry -> why, for the
    entries withdrawn since; ``refusals``: what the framework refuses of the linked program and did not of the authored one.
    """
    owners_then, owners_now, withdrawn = owners_then or {}, owners_now or {}, withdrawn or {}
    try:
        model = json.loads(declaration) if declaration else None
    except ValueError:
        model = None
    before, after, tree = _Code.of(authored_package), _Code.of(final_package), ast.parse(program)
    mine = _Code([program])
    then, now = skill_package.shared_entries(authored_package), skill_package.shared_entries(final_package)
    shared = [item[skill_package.SHARED] for item in (model or {}).get("skills") or () if isinstance(item, dict) and isinstance(item.get(skill_package.SHARED), str)]
    needed = {item[skill_package.SHARED]: item.get("needed_by") or {} for item in (model or {}).get("skills") or () if isinstance(item, dict) and item.get(skill_package.SHARED) in shared}
    read = {name for node in tree.body for name in skill_package._reads_of_the_module(node)} | set(skill_package._model_references(declaration)) | set(shared)
    taken = [name.removesuffix(BINDS) for name in library_code.may_take(authored_package, program, model) if not name.startswith("(")]
    findings: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []

    def owner(told: Mapping[str, Mapping[str, Any]], name: str) -> dict[str, Any]:
        return {"entry": (told.get(name) or {}).get("entry"), "version": (told.get(name) or {}).get("version")}

    for name in taken:
        is_skill = name in then
        roots_then = library_code._entry_functions(then[name]) if is_skill else [name]
        row: dict[str, Any] = {"name": name, "kind": "shared_skill" if is_skill else "function" if name in before.functions else "constant", "read": name in read,
                               "authored": {**owner(owners_then, name), "code_sha256": before.digest(roots_then)}, "final": None, "change": [], "via": []}
        rows.append(row)
        if name not in (now if is_skill else after.bound):
            entry = row["authored"]["entry"]
            twins = [] if is_skill else sorted(other for other in after.functions if after.alone(other) == before.alone(name)) if name in before.functions else []
            row["change"] = ["renamed"] if twins else ["withdrawn"] if entry in withdrawn else ["missing"]
            row["renamed_to"] = twins
            if row["read"] and name not in mine.bound:
                findings.append({"finding": row["change"][0], "name": name, "told": f"the library binds no `{name}`"
                                 + (f"; the same code stands as {', '.join(f'`{twin}`' for twin in twins)}" if twins else f"; its entry was withdrawn: {withdrawn[entry]}" if entry in withdrawn else "")})
            continue
        roots_now = library_code._entry_functions(now[name]) if is_skill else [name]
        row["final"] = {**owner(owners_now, name), "code_sha256": after.digest(roots_now)}
        moved = {one for one in before.closure(roots_then) | after.closure(roots_now) if before.bound.get(one) != after.bound.get(one)}
        if moved & (set(roots_then) | set(roots_now)):
            row["change"].append("own_code")
        if moved - set(roots_then) - set(roots_now):
            row["change"].append("dependency")
        row["via"] = sorted(moved)
        if is_skill:
            told = _declaration_changes(then[name], now[name])
            if told:
                row["change"].append("declaration")
                row["declaration"] = told
            for effect in sorted(set(needed.get(name) or ()) - set(_named(now[name], "effects"))):
                findings.append({"finding": "declaration", "name": name, "told": f"the program rests on the effect `{effect}` of `{name}`, which the skill no longer declares"})
        elif name in before.functions and name in after.functions and ast.dump(before.functions[name].args) != ast.dump(after.functions[name].args):
            row["change"].append("signature")
            row["signature"] = {"authored": f"{name}({ast.unparse(before.functions[name].args)})", "final": f"{name}({ast.unparse(after.functions[name].args)})"}
            for where, call in _calls(tree, name) if name not in mine.bound else ():
                told_now = bind(call, after.functions[name])
                if told_now not in ("ok", "unknown") and bind(call, before.functions[name]) == "ok":
                    findings.append({"finding": "signature", "name": name, "told": f"`{where}` calls `{ast.unparse(call)[:200]}`: {told_now}"})
    # A name both define is the program's (it is loaded last), for every library function that reaches it too.
    collisions = sorted((set(mine.bound) & set(after.bound)) - set(before.bound))
    reached = after.closure(name for name in taken if name in after.bound)
    for name in collisions:
        if name in reached:
            findings.append({"finding": "collision", "name": name, "told": f"the program defines `{name}`, which the library now defines too and what the program takes reaches"})
    findings += [{"finding": "refused", "name": None, "told": str(text)[:2000]} for text in refusals]
    changed = [row["name"] for row in rows if row["change"]]
    return {"verdict": INCOMPATIBLE if findings else COMPATIBLE if changed or collisions else UNCHANGED, "findings": findings, "changed": changed, "taken": rows, "collisions": collisions,
            "dynamic": bool(library_code.identifiers_in(program) & library_code.DYNAMIC_NAMES)}


# ================================================================================================ the numbers of a shared skill
def problems(raw: Any) -> list[str]:
    """What keeps ``library.handed`` of a campaign.json from standing with the other options (called by ``config.problems``)."""
    from friday_one import methods

    return [REFUSED] if methods.value(raw, HANDED) == PINNED and methods.value(raw, HANDED_AT) == "run" else []


def stands(told: Mapping[str, Any]) -> bool:
    """Whether what :func:`check` told of a program lets its adopted bundle be run as it is under ``pinned``: nothing it takes
    from the library changed, and it has no name by which it could reach what it does not write out."""
    return told["verdict"] == UNCHANGED and not told["dynamic"]


def _version(package: Path | str, name: str) -> str:
    """The version of a shared skill in any package, the library of a gate's copy too: the identity of its code there
    (:func:`friday_one.curation.lift.version_in`)."""
    from friday_one.curation import lift

    with lift.identity(), lift.evidence_free(package, names=[name]) as plain:
        return library_code.entry_identity(plain, name)


def handed(declaration: str | None, adopted_with: Path | str, final_package: Path | str, *, ran: str | None, owners: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """The record ``library.handed: pinned`` adds to the compatibility of a program with the final library: ``ran``, which
    bundle was run (:data:`AS_ADOPTED`, :data:`LINKED_ANEW`; None: none could be linked), and ``numbers``, for each condition
    and effect of a shared skill the program registers whose numbers are not the same in the two libraries, the pair
    ``[runs for, runs against]`` of the library it was adopted with and of the final one (None: the claim, or the skill, is not
    in that library), with its entry and the version there. A pair that is the same in both is not listed, whatever runs it
    counts. The program ran with the first pair where it ran as adopted, else with the second. ``owners``: name ->
    ``{entry, version}`` of the final release, else of the earlier one. For the Host's record alone: no role is told it."""
    try:
        model = json.loads(declaration) if declaration else None
    except ValueError:
        model = None
    names = [item[skill_package.SHARED] for item in (model or {}).get("skills") or () if isinstance(item, dict) and isinstance(item.get(skill_package.SHARED), str)]
    then, now = skill_package.shared_entries(adopted_with), skill_package.shared_entries(final_package)

    def pairs(entry: Mapping[str, Any]) -> dict[str, list[int]]:
        return {f"{kind}/{name}": [len(item.get(part) or ()) for part in _RECORDS] for kind, key in _KEYS.items() for name, item in _named(entry, key).items()}

    numbers: list[dict[str, Any]] = []
    for name in dict.fromkeys(names):
        before, after = pairs(then.get(name) or {}), pairs(now.get(name) or {})
        moved = [claim for claim in (*before, *(claim for claim in after if claim not in before)) if before.get(claim) != after.get(claim)]
        if moved:
            version = {"adopted": _version(adopted_with, name) if name in then else None, "final": _version(final_package, name) if name in now else None}
            numbers += [{"entry": ((owners or {}).get(name) or {}).get("entry"), "name": name, "claim": claim, "version": version, "adopted": before.get(claim), "final": after.get(claim)}
                        for claim in moved]
    return {"rule": PINNED, "ran": ran, "numbers": numbers}


def claims_told(claims: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """What of the program's own evidence went where at a relink, for the record: by claim, and the counts."""
    rows = [{"claim": label, "authored_identity": claim.get("authored_identity"), "final_identity": claim.get("identity"),
             "same": claim.get("authored_identity") is not None and claim.get("authored_identity") == claim.get("identity"),
             "credited": sum(len(claim.get(part) or ()) for part in _RECORDS),
             "kept_not_credited": sum(len(row.get(part) or ()) for row in claim.get("not_credited") or () for part in _RECORDS)} for label, claim in sorted(claims.items())]
    return {"claims": rows, "other_code_now": sum(1 for row in rows if not row["same"]), "credited": sum(row["credited"] for row in rows),
            "kept_not_credited": sum(row["kept_not_credited"] for row in rows)}


__all__: Sequence[str] = ("AS_ADOPTED", "COMPATIBLE", "HANDED", "INCOMPATIBLE", "LINKED_ANEW", "LIVE", "PINNED", "REFUSED", "UNCHANGED", "bind", "check", "claims_told", "evidence", "handed", "problems",
                          "stands")
