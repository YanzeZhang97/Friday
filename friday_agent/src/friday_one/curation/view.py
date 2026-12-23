"""The library as a later Actor or Proposer reads it: an index and cards generated from the store, with the Host's label.

The merged design, section 8 ("Labels" and the release L(n)), C2 section 5. Nothing here decides a state: the state
and the label of an entry are the Host's (:func:`friday_one.curation.states.derive_entry`, :func:`...states.label`).

**Release** (:func:`release`). After a round the Host writes library version ``L<n>``: every entry whose state is
offered (``provisional``, ``verified_component``, ``verified_skill``, ``revised`` and not withdrawn) with the version
its state is of. The source of each offered version is the draft the store's code keeps
(:class:`friday_one.curation.lift.CodeStore`); a function of the library that the store keeps as an entry of its own
(a helper the ledger met inside another entry's code) is offered as part of the entry whose code holds it. The
package (one ``library.py`` beginning with the one import line, the catalog of the offered skills, and a README with
every card) is written through the existing store of library versions (:func:`friday_agent.library.release_initial`
for the first, :func:`friday_agent.library.release_offered` after it), and the record ``releases/L<n>.json`` of the
store names each (entry, version, state, label) with its card. Before anything is written, the identity of every
offered entry in the new package is computed again: an entry whose identity there is not its version is not offered
(it is listed under ``not_offered`` with the reason), so that a row of a later run always names a version the store
knows. A program loads a release as it loads any package (``package/`` of the version's directory). The catalog entry
of an offered skill holds, in the ``support`` and ``counterexamples`` of each condition and effect, the records the
Host credits to its version (:func:`friday_one.curation.ledger.credited`: the steps of the gate's valid runs of that
version; none when no gate ran), which the planner counts as it counts an Actor's own; the identity is read without
them (:func:`friday_one.curation.lift.evidence_free`).

**When a release is cut.** Whenever anything an Actor can see of an entry differs from the last release: its card
(:func:`actor_card`: contract, scope sentences and their marks, state, label, version, a skill's catalog entry and
the number of records credited to each of its claims) or
whether it is offered at all. The decision compares the cards this release would hold with the cards the last
release's file holds (:func:`visible_changes`), so a correction of documentation or scope alone, with the code
unchanged, reaches the next Actor. The file of each release holds the cards and their digests (``visible``) and is
never written again; the store keeps every earlier contract (``contract_history``) and every scope sentence, a
withdrawn one with when and why.

**What a role reads** (:func:`register_library_tools`): ``lib_index`` (one line per offered entry: name, kind,
signature, label), ``lib_find`` (the same lines for entries whose name, contract, scope or catalog text holds the
words), ``lib_card`` (the card: contract, scope with its mark, for a skill its roles, parameters, conditions and
effects, the label) and ``lib_source`` (the code of the entry as the package holds it). Every line of the index and of
a search carries the label; a card and a source begin with it. A draft, a rejected or a withdrawn entry is never in a
release, so it is never shown.
"""

from __future__ import annotations

import ast
import collections
import functools
import hashlib
import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import library as library_code
from friday_agent import skill_instance as instance
from friday_agent import skill_package

from friday_one.curation import carried, ledger, retrieval
from friday_one.curation.lift import EVIDENCE, HEADER, CodeStore, Draft, Workshop, identity, library_source, lines_of, version_in, with_evidence

OFFERED = ("provisional", "verified_component", "verified_skill", "revised")
PAGE = 40
FOUND = 12  # lines of one answer of the structured search
AT_ONCE = 8  # cards of one answer of the structured reading
FORM = 2  # the form of a release: 1 is 1.0's; 2 marks a scope sentence for the version its card shows (``Store.scope(version=...)``)
MARKS = {"shown": "shown", "shown_earlier": "shown on an earlier version", "stated": "stated, not shown"}


# ----------------------------------------------------------------------------------------------- cards
def _signature(source: str, name: str) -> str:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return f"{name}(...)"
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            bare = ast.FunctionDef(name=node.name, args=node.args, body=[ast.Pass()], decorator_list=[], returns=None, type_comment=None, type_params=[],
                                   lineno=1, col_offset=0, end_lineno=1, end_col_offset=0)
            return ast.unparse(bare).splitlines()[0].removeprefix("def ").removesuffix(":")
    return f"{name}(...)"


def card_of(entry: Mapping[str, Any], version: Mapping[str, Any], draft: Draft | None, *, state: str, label: str, scope: Sequence[Mapping[str, Any]],
            evidence: Mapping[str, Mapping[str, Mapping[str, Sequence[str]]]] | None = None, taken: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The card of one offered entry: what a later session reads of it. Nothing in it is a judgement but the label.
    ``evidence``: what the Host credits to a skill's claims (:func:`friday_one.curation.ledger.credited`); the card
    gives each condition and effect the number of its records, the numbers the planner reads from the release.
    ``taken``: for a skill with a schema (:mod:`friday_agent.skill_instance`), what its instances ran with (:func:`taken_with`);
    its card lists the ports and parameters. The card of an entry without one is what it was before there were schemas."""
    kind = "skill" if entry["kind"] == "skill" else "function"
    catalog = version.get("catalog") or (draft.catalog if draft is not None else None) or {}
    root = draft.root if draft is not None else entry["name"]
    told: dict[str, Any] = {
        "name": entry["name"], "entry": entry["id"], "kind": kind, "entry_kind": entry["kind"], "version": version["version"], "state": state, "label": label,
        "signature": _signature(draft.source, root) if draft is not None and kind == "function" else entry["name"],
        "contract": {key: entry.get("contract", {}).get(key) for key in ("when_needed", "responsibility", "caller_decides", "returns") if entry.get("contract", {}).get(key) is not None},
        "scope": [{"text": item["text"], "mark": _mark(entry, item), "rows": len(item.get("rows") or ())} for item in scope],
        "depends_on": list(version.get("depends_on") or ()), "lines": int(version.get("lines") or 0), **carried.on_card(entry),
    }
    if kind == "skill":
        told["skill"] = {
            "does": catalog.get("does"), "roles": catalog.get("roles") or {}, "parameters": catalog.get("parameters") or {},
            "conditions": [{"name": item.get("name"), "claim": item.get("claim"), "kind": item.get("kind"), **_counts(evidence, "conditions", item)}
                           for item in catalog.get("conditions") or () if isinstance(item, Mapping)],
            "effects": [{"name": item.get("name"), "claim": item.get("claim"), **_counts(evidence, "effects", item)} for item in catalog.get("effects") or () if isinstance(item, Mapping)],
            "register": {"shared": entry["name"], "needed_by": "{effect: [goal | <skill>.<condition>]} of your declaration"},
        }
        if isinstance(catalog.get(instance.SCHEMA), Mapping):
            told["skill"].update(_schema(catalog[instance.SCHEMA], taken or {}))
    return told


def _schema(schema: Mapping[str, Any], taken: Mapping[str, Any]) -> dict[str, Any]:
    """What the card of a skill with a schema says beside that of another: each port with the form of the fact it expects
    and what it means, each parameter with its default and what it ran with, and how many tasks' own programs took the skill."""
    ran = taken.get("parameters") or {}
    return {
        "ports": {name: {"form": instance.told(port["form"]), "means": port["means"]} for name, port in (schema.get(instance.PORTS) or {}).items()},
        "settings": {name: {"default": parameter["default"], "means": parameter["means"], **({"ran": ran[name]} if name in ran else {})}
                     for name, parameter in (schema.get(instance.PARAMETERS) or {}).items()},
        "taken_by": int(taken.get("tasks") or 0),
    }


def _mark(entry: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """What a scope sentence rests on: rows of this campaign, or those of the campaign a carried entry comes from, or none."""
    if item.get("shown_there") and item.get("type") == "stated" and entry.get(carried.FIELD):
        return f"shown in campaign {entry[carried.FIELD]['campaign']}"
    return MARKS[str(item.get("type"))]


def _counts(evidence: Mapping[str, Any] | None, part: str, item: Mapping[str, Any]) -> dict[str, int]:
    """How many records the Host credits to one claim, for each list the catalog entry gives it (:data:`EVIDENCE`)."""
    found = ((evidence or {}).get(part) or {}).get(str(item.get("name"))) or {}
    return {key: len(found.get(key) or ()) for key in EVIDENCE if key in item}


CARD_FIELDS = ("name", "entry", "kind", "entry_kind", "version", "state", "label", "signature", "contract", "scope", "depends_on", "lines", "skill", carried.FIELD)
"""Every field of a card. The card is everything an Actor can see of an entry: the index line, a search and ``lib_card``
read it; ``lib_source`` reads the package, whose code is the card's ``version`` and whose README is the cards."""


def evidence_summary(store: Any, eid: str, version: str) -> dict[str, dict[str, int]]:
    """The runs on record of one version of an entry and of its earlier ones: how many met and did not with the entry entered
    (development runs apart: they are no evidence), and of how many tasks. The structured reading's card tells it."""
    from friday_one.curation.store import role_class

    told: dict[str, dict[str, int]] = {}
    marks = store.marks()
    rows = [row for row in store.rows(eid) if row["claim"] == "met_with" and role_class(row["program_role"]) != "development"]
    for key, mine in (("this_version", True), ("earlier_versions", False)):
        read = [(row, store.effective_polarity(row, marks)) for row in rows if (row["version"] == version) is mine]
        told[key] = {"met": len({row["run"] for row, sign in read if sign == "+"}), "not_met": len({row["run"] for row, sign in read if sign == "-"}), "tasks": len({row["task"] for row, _sign in read})}
    return told


def taken_with(store: Any, eid: str, version: str) -> dict[str, Any]:
    """What the instances of one version of a skill ran with, read from the ledger rows of its executed steps
    (``detail.binding``; development runs apart), so that a release can be made again from the store:
    ``{"parameters": {name: {"tried", "as_predicted", "tasks"}}, "tasks": n}``. ``tried``: ``[lowest, highest]`` of a
    number, for another value the list of those given; ``as_predicted``: the same over the steps whose predicted facts
    were all confirmed, None when there was none. ``tasks`` of a parameter: how many tasks' programs ran a value of it;
    ``tasks`` of the skill: how many tasks' own programs entered it, in any version."""
    from friday_agent import reuse_account
    from friday_one.curation.store import role_class

    marks, steps, judged = store.marks(), [], {}
    takers: set[str] = set()
    for row in store.rows(eid):
        kind = role_class(row["program_role"])
        if row["claim"] == "met_with" and kind == "frozen":
            takers.add(row["task"])
        if row["version"] != version or kind == "development":
            continue
        at, detail = (row["run"], (row.get("locus") or {}).get("step")), row.get("detail") or {}
        if row["claim"] == "selected" and detail.get("entered") == reuse_account.ENTERED[0] and isinstance(detail.get("binding"), Mapping):
            steps.append((at, row["task"], detail["binding"].get("parameters") or {}))
        elif str(row["claim"]).startswith("effect("):
            judged.setdefault(at, set()).add(store.effective_polarity(row, marks))
    ran: dict[str, dict[str, list[Any]]] = {}
    for at, task, parameters in steps:
        for name, value in parameters.items():
            found = ran.setdefault(str(name), {"tried": [], "as_predicted": [], "tasks": []})
            found["tried"].append(value)
            found["tasks"].append(task)
            if judged.get(at) == {"+"}:
                found["as_predicted"].append(value)
    return {"parameters": {name: {"tried": _span(found["tried"]), "as_predicted": _span(found["as_predicted"]), "tasks": len(set(found["tasks"]))} for name, found in sorted(ran.items())},
            "tasks": len(takers)}


def _span(values: Sequence[Any]) -> list[Any] | None:
    """``[lowest, highest]`` of numbers; of other values each once, in the order they first ran; None for none."""
    if not values:
        return None
    if all(type(value) in (int, float) for value in values):
        return [min(values), max(values)]
    return [json.loads(text) for text in dict.fromkeys(json.dumps(value, ensure_ascii=False) for value in values)]


def actor_card(store: Any, item: Mapping[str, Any], draft: Draft | None, *, form: int = FORM, summary: bool = False) -> dict[str, Any]:
    """What an Actor can see of one offered entry (``item``: ``{entry, version, state, label}``): its card, made from the
    store as it reads now: the contract, every scope sentence not withdrawn with its mark typed anew from its rows, the
    state and the Host's label (the evidence counts), the version (the code) and, for a skill, its catalog entry with
    the number of records the Host credits to each claim (:func:`friday_one.curation.ledger.credited`).

    The one function the release decision (:func:`visible_changes`), the release file and the cards a session reads
    all go through, so that they cannot differ. ``form`` 1 makes a card as 1.0 did (:mod:`.history` makes its releases
    again by it). ``summary``: with :func:`evidence_summary` (option ``library.retrieval``)."""
    entry = store.entry(item["entry"])
    version = store.version(item["entry"], item["version"])
    evidence = ledger.credited(store, item["entry"], item["version"]) if entry["kind"] == "skill" else None
    scope = store.scope(item["entry"], version=item["version"] if form > 1 else None)
    card = card_of(entry, version, draft, state=item["state"], label=item["label"], scope=scope, evidence=evidence,
                   taken=taken_with(store, item["entry"], item["version"]) if evidence is not None and instance.SCHEMA in (version.get("catalog") or (draft.catalog if draft is not None else None) or {}) else None)
    return {**card, "evidence": evidence_summary(store, item["entry"], item["version"])} if summary else card


def visible_digest(card: Mapping[str, Any]) -> str:
    """The digest of what an Actor can see of an entry: the sha256 of its card, every field, in canonical JSON."""
    return hashlib.sha256(json.dumps(dict(card), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def visible_changes(previous: Mapping[str, Any] | None, cards: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What an Actor would see differ from the release ``previous`` (its record; None: no release yet) if ``cards`` were
    released: entries added or no longer offered, and for an entry offered in both, the fields of its card that differ.
    Empty when every card is the same, in the same order. The cards of ``previous`` are read as its file holds them."""
    before = [dict(item["card"]) for item in (previous or {}).get("offered") or () if isinstance(item.get("card"), Mapping)]
    old = {card["entry"]: card for card in before}
    new = {card["entry"]: dict(card) for card in cards}
    changes: list[dict[str, Any]] = []
    for card in cards:
        was = old.get(card["entry"])
        if was is None:
            changes.append({"entry": card["entry"], "name": card["name"], "change": "offered"})
        elif visible_digest(was) != visible_digest(card):
            fields = [key for key in sorted(set(was) | set(card)) if was.get(key) != card.get(key)]
            changes.append({"entry": card["entry"], "name": card["name"], "change": "card", "fields": fields})
    for card in before:
        if card["entry"] not in new:
            changes.append({"entry": card["entry"], "name": card["name"], "change": "no_longer_offered"})
    if not changes and [card["entry"] for card in before] != [card["entry"] for card in cards]:
        changes.append({"entry": None, "name": None, "change": "order"})
    return changes


def _records(item: Mapping[str, Any]) -> str:
    counts = [f"{key} {item[key]}" for key in EVIDENCE if key in item]
    return f" ({', '.join(counts)})" if counts else ""


def card_text(card: Mapping[str, Any]) -> str:
    lines = [f"{card['name']} · {card['kind']} · {card['label']}", f"signature: {card['signature']}"]
    lines += [told for told in (carried.line(card),) if told]
    contract = card.get("contract") or {}
    for key, title in (("when_needed", "when needed"), ("responsibility", "does"), ("caller_decides", "the caller decides")):
        if contract.get(key):
            lines.append(f"{title}: {contract[key]}")
    if contract.get("returns"):
        lines.append(f"returns: ok {json.dumps(contract['returns'].get('ok'), ensure_ascii=False)}; not ok {json.dumps(contract['returns'].get('not_ok'), ensure_ascii=False)}")
    for item in card.get("scope") or ():
        lines.append(f"scope ({item['mark']}): {item['text']}")
    skill = card.get("skill")
    if skill:
        if skill.get("does"):
            lines.append(f"skill: {skill['does']}")
        for name, port in (skill.get("ports") or {}).items():
            lines.append(f"port {name} ({port['form']}): {port['means']}")
        for name, setting in (skill.get("settings") or {}).items():
            lines.append(f"parameter {name}, set by your declaration, default {_value(setting['default'])}: {setting['means']}{_ran(setting)}")
        for name, text in (skill.get("roles") or {}).items():
            lines.append(f"role {name}: {text}")
        for name, text in (skill.get("parameters") or {}).items():
            lines.append(f"parameter {name}: {text}")
        for item in skill.get("conditions") or ():
            lines.append(f"condition {item['name']} ({item.get('kind')}): {item.get('claim')}{_records(item)}")
        for item in skill.get("effects") or ():
            lines.append(f"effect {item['name']}: {item.get('claim')}{_records(item)}")
        if "taken_by" in skill:
            lines.append(f"taken by the programs of {_tasks(skill['taken_by'])}")
            wired = ", ".join(f"\"{name}\": <a fact of yours>" for name in skill["ports"])
            lines.append(f"to register it: {{\"shared\": \"{card['name']}\", \"ports\": {{{wired}}}, \"parameters\": {{<parameter>: <value>}}, \"needed_by\": {{<effect>: [\"goal\" or "
                         "\"<skill>.<condition>\"]}} in your declaration's skills; every port is given a fact, no fact twice, and a parameter you do not name keeps its default")
        else:
            lines.append(f"to register it: {{\"shared\": \"{card['name']}\", \"needed_by\": {{<effect>: [\"goal\" or \"<skill>.<condition>\"]}}}} in your declaration's skills")
    if card.get("depends_on"):
        lines.append(f"rests on: {', '.join(card['depends_on'])}")
    return "\n".join(lines)


def _value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _tasks(count: int) -> str:
    return f"{count} task{'' if count == 1 else 's'}"


def _ran(setting: Mapping[str, Any]) -> str:
    """What a parameter ran with, for the text of a card; nothing when no step on record ran it."""
    ran = setting.get("ran")
    if not ran:
        return ""

    def told(span: Sequence[Any]) -> str:
        if all(type(value) in (int, float) for value in span):
            return _value(span[0]) if span[0] == span[-1] else f"{_value(span[0])} to {_value(span[-1])}"
        return ", ".join(_value(value) for value in span[:4]) + (f" and {len(span) - 4} more" if len(span) > 4 else "")

    seen = "" if ran["as_predicted"] == ran["tried"] else "; no step went as predicted" if ran["as_predicted"] is None else f"; steps that went as predicted had {told(ran['as_predicted'])}"
    return f" [run with {told(ran['tried'])} in {_tasks(ran['tasks'])}{seen}]"


def readme(cards: Sequence[Mapping[str, Any]], n: int) -> str:
    parts = [f"# The skill library, version L{n}\n", "Generated by the host from its store. The label of each entry is the host's.\n"]
    if not cards:
        parts.append("This version offers nothing.\n")
    for card in cards:
        parts.append("## " + card["name"] + "\n\n" + card_text(card) + "\n")
    return "\n".join(parts)


# ----------------------------------------------------------------------------------------------- release
def offered_entries(store: Any, *, derive: Callable[[Any, str], Any] | None = None, label: Callable[..., str] | None = None) -> list[dict[str, Any]]:
    """Every entry the Host offers now, in the order the entries were made: ``{entry, version, state, label}``."""
    from friday_one.curation import states

    derive = derive or (lambda st, eid: states.derive_entry(st, eid))
    label = label or (lambda st, eid, derived: states.label(st, eid, derived))
    found = []
    for entry in store.entries():
        derived = derive(store, entry["id"])
        if derived.state not in OFFERED or derived.version is None or (derived.state == "revised" and derived.substate == "withdrawn") or entry.get("withdrawn"):
            continue
        found.append({"entry": entry["id"], "name": entry["name"], "version": derived.version, "state": derived.state, "label": label(store, entry["id"], derived)})
    return found


def _ordered(drafts: Sequence[tuple[dict[str, Any], Draft]]) -> list[tuple[dict[str, Any], Draft]]:
    """Drafts so that one comes after every draft whose names it reads; otherwise in the order given."""
    left = list(drafts)
    waiting = collections.Counter(name for _item, draft in left for name in draft.bound())  # the names of the drafts left
    done: list[tuple[dict[str, Any], Draft]] = []
    bound: set[str] = set()
    while left:
        index = next((index for index, (_item, draft) in enumerate(left) if not any(name not in bound and waiting[name] for name in draft.depends_on)), None)
        if index is None:
            return done + left
        done.append(left.pop(index))
        names = done[-1][1].bound()
        bound |= names
        waiting.subtract(names)
    return done


def release(store: Any, n: int, *, code: CodeStore, workshop: Workshop, root: Path | str, task: str | None = None, offered: Sequence[Mapping[str, Any]] | None = None,
            by: str = "host", if_changed: bool = False, form: int = FORM, summary: bool = False) -> dict[str, Any]:
    """Write library version ``L<n>`` (see the module's text). Returns the store's release record with ``path`` (the
    package a program loads), ``library_version``, ``not_offered`` and ``changes`` (:func:`visible_changes` against the
    last release). ``if_changed``: write nothing, and return ``{"released": False, ...}``, when no card would differ
    from the last release's (the decision reads the cards this release would hold, made by :func:`actor_card`)."""
    root = Path(root)
    offered = list(offer for offer in (offered if offered is not None else offered_entries(store)))
    chosen: list[tuple[dict[str, Any], Draft]] = []
    within: list[dict[str, Any]] = []
    not_offered: list[dict[str, Any]] = []
    for item in offered:
        if code.has_draft(item["version"]):
            chosen.append((dict(item), code.draft(item["version"])))
        else:
            within.append(dict(item))
    chosen = _ordered(chosen)
    taken: dict[str, str] = {}
    kept: list[tuple[dict[str, Any], Draft]] = []
    for item, draft in chosen:
        clash = sorted(name for name in draft.bound() if name in taken)
        if clash:
            not_offered.append({**item, "why": f"its code binds {', '.join(clash)}, which {', '.join(sorted({taken[name] for name in clash}))} binds as well"})
            continue
        taken.update({name: item["name"] for name in draft.bound()})
        kept.append((item, draft))
    scratch = workshop._scratch_dir("release")
    parent = None
    try:
        source, catalog, _replaced, collisions = workshop.compose(None, [draft for _item, draft in kept], replace=False)
        if collisions:
            raise ValueError("the release's drafts collide: " + "; ".join(collisions))
        package = workshop.write_package(scratch / "package", source, catalog)
        # The identity of each offered entry in the package that will be released is its version, or it is not offered.
        ok: list[tuple[dict[str, Any], Draft | None]] = []
        for item, draft in kept:
            found = version_in(package, draft)
            if found != item["version"]:
                not_offered.append({**item, "why": f"its identity in this release is {found[:12]}, not its version {item['version'][:12]}"})
            else:
                ok.append((item, draft))
        functions = library_code.package_functions(package)
        for item in within:
            name = item["name"]
            if name not in functions:
                not_offered.append({**item, "why": "the store keeps no code of this version, and no offered entry's code defines it"})
                continue
            with identity():
                found = library_code.function_sha256(package, name)
            if found != item["version"]:
                not_offered.append({**item, "why": f"the code that defines it in this release has the identity {found[:12]}, not its version {item['version'][:12]}"})
                continue
            holder = next((other for other, draft in ok if draft is not None and name in draft.bound()), None)
            ok.append(({**item, "within": None if holder is None else holder["name"]}, None))
        offered_ids = {item["entry"] for item, _draft in ok}
        final_drafts = [draft for item, draft in kept if item["entry"] in offered_ids]
        source, catalog, _replaced, _collisions = workshop.compose(None, final_drafts, replace=False)
        skills = {item["name"]: item for item, draft in ok if draft is not None and draft.kind == "skill"}
        catalog = [with_evidence(element, ledger.credited(store, skills[element["name"]]["entry"], skills[element["name"]]["version"]))
                   if isinstance(element, Mapping) and element.get("name") in skills else element for element in catalog]
        cards = [actor_card(store, item, draft, form=form, summary=summary) for item, draft in ok]
        releases = store.releases()
        changes = visible_changes(releases[-1] if releases else None, cards)
        if if_changed and not changes:
            return {"released": False, "n": None, "changes": [], "not_offered": not_offered, "offered": [{**{k: item[k] for k in ("entry", "name", "version", "state", "label")},
                                                                                                          "visible": visible_digest(card)} for (item, _d), card in zip(ok, cards, strict=True)]}
        final = scratch / "final"
        workshop.write_package(final, source, catalog, readme=readme(cards, n))
        checked = skill_package.check_package(final, tool_names=(*workshop.tool_names, *workshop._kit_names))
        if checked["problems"]:
            raise ValueError("the release does not pass the package check: " + "; ".join(checked["problems"]))
        for item, draft in ok:  # neither the README nor the records credited are part of an identity; this is checked
            if draft is not None and version_in(final, draft, scratch=scratch) != item["version"]:
                raise ValueError(f"the identity of {item['name']} changed when the cards and the records were written")
        name = f"L{n}"
        existing = library_code.versions(root)
        with identity():
            if not existing:
                written = library_code.release_initial(root, name, final, label=name, by=by, note="generated by the host from its store")
            else:
                parent = existing[-1]["version"]
                try:
                    written = library_code.release_offered(root, version=name, parent=parent, package_dir=final, label=name, proposed_by={"by": by},
                                                           record={"offered": [{k: item[k] for k in ("entry", "name", "version", "state")} for item, _d in ok]})
                except ValueError:
                    written = None  # byte for byte the parent: the release names the parent's package
        library_version = name if written is not None else parent
        record = store.write_release(n, [{**{k: item[k] for k in ("entry", "name", "version", "state", "label")}, "card": card, "visible": visible_digest(card),
                                          **({"within": item["within"]} if item.get("within") else {})} for (item, _draft), card in zip(ok, cards, strict=True)],
                                     task=task, changes=changes, by=by, **({} if form == 1 else {"form": form, "summary": summary, "not_offered": not_offered}))
        record = {**record, "released": True, "path": str(root / library_version / library_code.PACKAGE_DIR), "library_version": library_version, "not_offered": not_offered}
        return record
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# ----------------------------------------------------------------------------------------------- the view
class LibraryView:
    """What a session reads of one release: the store's record ``L<n>`` and the package it names."""

    def __init__(self, record: Mapping[str, Any], package_dir: Path | str | None) -> None:
        self.record = dict(record)
        self.package_dir = None if package_dir is None else Path(package_dir)
        self.cards = [dict(item["card"]) for item in self.record.get("offered") or () if isinstance(item.get("card"), Mapping)]

    @classmethod
    def of(cls, store: Any, root: Path | str, n: int | None = None) -> LibraryView:
        """The view of release ``n`` (the last one when None) of ``store``, with its package below ``root``."""
        releases = store.releases()
        if not releases:
            return cls({"n": None, "offered": []}, None)
        record = releases[-1] if n is None else next(item for item in releases if item["n"] == n)
        versions = {item["version"] for item in library_code.versions(root)}
        name = record["label"] if record["label"] in versions else None
        if name is None and versions:
            # A release byte for byte its parent names the parent's package: the newest version numbered at most its own.
            numbered = sorted((int(str(version)[1:]), str(version)) for version in versions if str(version)[:1] == "L" and str(version)[1:].isdigit())
            below = [version for number, version in numbered if type(record.get("n")) is int and number <= record["n"]]
            name = below[-1] if below else sorted(versions)[-1]
        return cls(record, None if name is None else Path(root) / name / library_code.PACKAGE_DIR)

    def _card(self, name: str) -> dict[str, Any] | None:
        return next((card for card in self.cards if card["name"] == name), None)

    def line(self, card: Mapping[str, Any]) -> str:
        return f"{card['name']} · {card['kind']} · {card['signature']} · {card['label']}"

    def index(self, page: int = 1) -> dict[str, Any]:
        lines = [self.line(card) for card in self.cards]
        start = (max(1, page) - 1) * PAGE
        return {"library": self.record.get("label"), "entries": len(lines), "page": max(1, page), "pages": max(1, -(-len(lines) // PAGE)),
                "lines": lines[start:start + PAGE] if lines else [], **({} if lines else {"note": "the library offers no entry"})}

    def find(self, words: str, page: int = 1) -> dict[str, Any]:
        needle = [word for word in str(words or "").lower().split() if word]
        if not needle:
            return {"lines": [], "note": "say what to look for"}
        found = []
        for card in self.cards:
            text = json.dumps({key: card.get(key) for key in ("name", "contract", "scope", "skill", "signature")}, ensure_ascii=False).lower()
            if all(word in text for word in needle):
                found.append(self.line(card))
        start = (max(1, page) - 1) * PAGE
        return {"matches": len(found), "page": max(1, page), "lines": found[start:start + PAGE]}

    def card(self, name: str) -> str | None:
        card = self._card(name)
        return None if card is None else card_text(card)

    def source(self, name: str) -> str | None:
        card = self._card(name)
        if card is None or self.package_dir is None:
            return None
        with identity():
            reached = set(library_code.reaches(self.package_dir, name))
        return self._code(card, reached)

    @functools.cached_property
    def _read(self) -> tuple[ast.Module, list[str]]:
        """The library's source, read and parsed once: a release's package never changes."""
        text = (library_source(self.package_dir) if self.package_dir is not None else None) or ""
        return ast.parse(text), [line.rstrip("\r\n") for line in lines_of(text)]

    def _code(self, card: Mapping[str, Any], reached: set[str]) -> str:
        """The functions ``reached`` and the values they read, as the package holds them, with the entry's label first."""
        tree, lines = self._read
        needed: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in reached:
                needed |= {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}
        parts = []
        for node in tree.body:
            keep = (isinstance(node, ast.FunctionDef) and node.name in reached) or (not isinstance(node, ast.FunctionDef) and not isinstance(node, (ast.Import, ast.ImportFrom))
                                                                                  and skill_package._binds(node) & needed)
            if keep:
                parts.append("\n".join(lines[node.lineno - 1 - len(node.decorator_list if isinstance(node, ast.FunctionDef) else []):node.end_lineno]))
        head = f"# {card['name']} · {card['label']}\n" + HEADER
        if card["kind"] == "skill":
            catalog = skill_package.shared_entries(str(self.package_dir)).get(card["name"]) or {}
            head += "# its catalog entry: " + json.dumps(catalog, ensure_ascii=False) + "\n"
        return head + "\n\n" + "\n\n\n".join(parts) + "\n"


class StructuredView(LibraryView):
    """The same release read by structure (option ``library.retrieval``, value ``structured``; :mod:`.retrieval`).

    The index gives a line to each entry that says what it is for, with that sentence, and names every other entry once;
    a search is ranked and may ask for what an entry needs, brings about, is about, calls or is called by; a card names the
    entries it calls and that call it, and counts the runs of its version; several cards are one answer; a source gives
    the entry's own functions whole and each library function it calls by its signature. No entry is left out."""

    @functools.cached_property
    def graph(self) -> retrieval.Index:
        source = (library_source(self.package_dir) if self.package_dir is not None else None) or ""
        return retrieval.Index(self.cards, source, retrieval.catalog_of(self.package_dir) if self.package_dir is not None else {})

    def line(self, card: Mapping[str, Any]) -> str:
        contract, skill = card.get("contract") or {}, card.get("skill") or {}
        told = contract.get("when_needed") or contract.get("responsibility") or skill.get("does")
        if not told:
            own = self.graph.own.get(str(card["name"])) or []
            told = self.graph.functions[own[0]].documentation if own else ""
        label = " · ".join(str(card["label"]).split(" · ")[:2])
        return f"{card['signature']} · {card['kind']} · {label}" + (f" · {retrieval.shorten(told, 160)}" if told else "")

    def index(self, page: int = 1) -> dict[str, Any]:
        said = [card for card in self.cards if retrieval.documented(card)]
        rest = [str(card["name"]) for card in self.cards if not retrieval.documented(card)]
        page, pages = max(1, page), max(1, -(-len(said) // PAGE))
        told: dict[str, Any] = {"library": self.record.get("label"), "entries": len(self.cards), "page": page, "pages": pages,
                                "lines": [self.line(card) for card in said[(page - 1) * PAGE:page * PAGE]]}
        if rest and page == 1:
            told["also"] = f"{len(rest)} functions without a description of their own (lib_find searches their code too): {', '.join(rest)}"
        return told if self.cards else {**told, "note": "the library offers no entry"}

    def search(self, words: str, page: int = 1, *, where: str | None = None, calls: str | None = None, called_by: str | None = None) -> dict[str, Any]:
        if not (words.strip() or calls or called_by):
            return {"lines": [], "note": "say what to look for"}
        told = self.graph.find(words, where=where, calls=calls, called_by=called_by)
        found, start = told["found"], (max(1, page) - 1) * FOUND
        cards = {str(card["name"]): card for card in self.cards}
        lines = [self.line(cards[item["name"]]) + (f" · found in: {', '.join(item['fields'])}" if item["fields"] else "") for item in found[start:start + FOUND]]
        return {"matches": len(found), "page": max(1, page), "pages": max(1, -(-len(found) // FOUND)), "lines": lines, **({"in no entry": told["unknown"]} if told["unknown"] else {})}

    def card(self, name: str) -> str | None:
        card = self._card(name)
        if card is None:
            return None
        lines = [line for line in card_text(card).splitlines() if not line.startswith("rests on: ")]
        for title, names in (("calls", self.graph.calls[name]), ("called by", self.graph.called_by[name]), ("tools it uses", self.graph.tools[name])):
            if names:
                lines.append(f"{title}: {', '.join(names)}")
        for key, title in (("this_version", "runs of this version"), ("earlier_versions", "runs of earlier versions")):
            told = (card.get("evidence") or {}).get(key) or {}
            if told.get("met") or told.get("not_met"):
                lines.append(f"{title}: {told['met']} met, {told['not_met']} did not, in {told['tasks']} task(s)")
        return "\n".join(lines)

    def source(self, name: str, *, whole: bool = False) -> str | None:
        card = self._card(name)
        if card is None or self.package_dir is None:
            return None
        with identity():
            reached = set(library_code.reaches(self.package_dir, name))
        own = set(self.graph.own[name])
        if whole or not own or not reached - own:
            return super().source(name)
        left = [self.graph.functions[one] for one in sorted(reached - own) if one in self.graph.functions]
        told = "".join(f"# {function.signature()}  [{function.lines()} lines]" + (f": {retrieval.shorten(function.documentation, 120)}" if function.documentation else "") + "\n" for function in left)
        return self._code(card, own) + "\n\n# the library functions it calls or reaches (whole: true gives their code):\n" + told


STRUCTURED = "structured"


def register_library_tools(tools: Any, ctx: Any) -> LibraryView:
    """Add ``lib_index``, ``lib_find``, ``lib_card`` and ``lib_source`` to ``tools``; ``ctx.library`` is a
    :class:`LibraryView` (or ``ctx.extra["library_view"]``). Every result passes ``ctx.scan``; of an index or a search only
    the lines that hold such words are held back, and how many is said."""
    from friday_one.channel import Refusal

    view = ctx.library if isinstance(ctx.library, LibraryView) else ctx.extra.get("library_view")
    if not isinstance(view, LibraryView):
        raise ValueError("the library's tools need a LibraryView in ctx.library or ctx.extra['library_view']")
    option = getattr(getattr(ctx, "campaign", None), "method", None)
    if option is not None and option("library.retrieval") == STRUCTURED:
        view = StructuredView(view.record, view.package_dir)

    def give(value: Any) -> str:
        if isinstance(value, dict) and value.get("lines") and ctx.scan(json.dumps(value["lines"], ensure_ascii=False)):
            kept = [line for line in value["lines"] if not ctx.scan(line)]
            value = {**value, "lines": kept, "held back": f"{len(value['lines']) - len(kept)} line(s) with words this session may not be shown"}
        text = value if isinstance(value, str) else json.dumps(value, indent=1, ensure_ascii=False)
        if ctx.scan(text):
            raise Refusal("The answer holds words this session may not be shown; it was not given.")
        return text

    def lib_index(arguments: dict[str, Any], _call: Any) -> str:
        return give(view.index(int(arguments.get("page") or 1)))

    def lib_find(arguments: dict[str, Any], _call: Any) -> str:
        return give(view.find(str(arguments.get("words") or ""), int(arguments.get("page") or 1)))

    def not_offered(name: Any) -> Refusal:
        return Refusal(f"The library offers no entry `{str(name)[:80]}`; lib_index lists what it offers.", spent=False)

    def lib_search(arguments: dict[str, Any], _call: Any) -> str:
        assert isinstance(view, StructuredView)
        if arguments.get("called_by") and str(arguments["called_by"]) not in view.graph.own:
            raise not_offered(arguments["called_by"])
        return give(view.search(str(arguments.get("words") or ""), int(arguments.get("page") or 1), where=arguments.get("where"), calls=arguments.get("calls"), called_by=arguments.get("called_by")))

    def lib_cards(arguments: dict[str, Any], _call: Any) -> str:
        names = [str(name) for name in arguments.get("names") or ()][:AT_ONCE]
        told = [(name, view.card(name)) for name in names]
        if not any(text for _name, text in told):
            raise not_offered(names[0] if names else "")
        return "\n\n".join("(held back: it has words this session may not be shown)" if text and ctx.scan(text) else text or f"{name}: the library offers no such entry" for name, text in told)

    def lib_code(arguments: dict[str, Any], _call: Any) -> str:
        assert isinstance(view, StructuredView)
        text = view.source(str(arguments.get("name") or ""), whole=arguments.get("whole") is True)
        if text is None:
            raise not_offered(arguments.get("name"))
        return give(text)

    def lib_card(arguments: dict[str, Any], _call: Any) -> str:
        text = view.card(str(arguments.get("name") or ""))
        if text is None:
            raise Refusal(f"The library offers no entry `{str(arguments.get('name'))[:80]}`; lib_index lists what it offers.", spent=False)
        return give(text)

    def lib_source(arguments: dict[str, Any], _call: Any) -> str:
        text = view.source(str(arguments.get("name") or ""))
        if text is None:
            raise Refusal(f"The library offers no entry `{str(arguments.get('name'))[:80]}`; lib_index lists what it offers.", spent=False)
        return give(text)

    read_only = {"readOnlyHint": True}
    if ctx.role == "curator" and option is not None and option("library.overlaps") == "on_request":
        alike = StructuredView(view.record, view.package_dir)

        def lib_overlaps(arguments: dict[str, Any], _call: Any) -> str:
            name, page = arguments.get("name"), int(arguments.get("page") or 1)
            if name and str(name) not in alike.graph.own:
                raise not_offered(name)
            pairs = alike.graph.overlaps(str(name) if name else None)
            return give({"pairs": len(pairs), "page": page, "pages": max(1, -(-len(pairs) // FOUND)), "alike": pairs[(page - 1) * FOUND:page * FOUND]})

        tools.register("lib_overlaps", "Pairs of library entries whose code is alike, the most alike first (`name`: those of one entry): the same code under two names, the same but for values "
                       "written into it (with the two values), or similar (with the share kept and the count of what differs). It tells what is alike; whether two entries should be one is yours to judge.",
                       {"type": "object", "properties": {"name": {"type": "string"}, "page": {"type": "integer", "minimum": 1}}}, lib_overlaps, annotations=read_only)
    if isinstance(view, StructuredView):
        name, page = {"type": "string"}, {"type": "integer", "minimum": 1}
        tools.register("lib_index", "What the library offers: a line for each entry that has a description (how it is called, function or skill, the host's label, when it is needed), "
                       "and the names of the other functions.", {"type": "object", "properties": {"page": page}}, lib_index, annotations=read_only)
        tools.register("lib_find", "Search the library; the best matches come first. `words`: what you look for, in your own words (names, descriptions, scope and code are searched). "
                       "`where` searches one part only: needs (what must hold before), effects (what it brings about), about (objects, parameters, scope), code. "
                       "`calls`: only entries that call this entry or tool. `called_by`: only entries this entry calls.",
                       {"type": "object", "properties": {"words": {"type": "string"}, "where": {"type": "string", "enum": list(retrieval.WHERE)}, "calls": name, "called_by": name, "page": page}},
                       lib_search, annotations=read_only)
        tools.register("lib_card", f"The cards of up to {AT_ONCE} entries: when each is needed, what it does, what the caller decides, what it returns, its scope, what it calls and what calls it, "
                       "the runs on record of its version, for a skill its roles, parameters, conditions and effects and how to register it, and the host's label.",
                       {"type": "object", "properties": {"names": {"type": "array", "items": name, "minItems": 1, "maxItems": AT_ONCE}}, "required": ["names"]}, lib_cards, annotations=read_only)
        tools.register("lib_source", "One entry's own code with the values it reads, and the signature of each library function it calls. `whole`: the code of those functions too.",
                       {"type": "object", "properties": {"name": name, "whole": {"type": "boolean"}}, "required": ["name"]}, lib_code, annotations=read_only)
        return view
    tools.register("lib_index", "The entries the library offers, one line each: name, function or skill, how it is called, and the host's label of its evidence.",
                   {"type": "object", "properties": {"page": {"type": "integer", "minimum": 1}}}, lib_index, annotations=read_only)
    tools.register("lib_find", "The index lines of the entries whose name, documentation, scope or skill description holds every one of the words.",
                   {"type": "object", "properties": {"words": {"type": "string"}, "page": {"type": "integer", "minimum": 1}}, "required": ["words"]}, lib_find, annotations=read_only)
    # The fourth mark (_mark) exists only in a campaign that begins with another's library and shows what was observed there.
    there = "shown in the campaign the entry comes from, " if option is not None and carried.initial(ctx.campaign) and option(carried.OPTION) != carried.CODE_ONLY else ""
    tools.register("lib_card", f"One entry's card: when it is needed, what it does, what the caller decides, what it returns, its scope (shown, shown on an earlier version, {there}or stated), "
                   "for a skill its roles, parameters, conditions and effects and how to register it, and the host's label.",
                   {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}, lib_card, annotations=read_only)
    tools.register("lib_source", "One entry's code as the library holds it: its functions and the values they read, with its label first.",
                   {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}, lib_source, annotations=read_only)
    return view
