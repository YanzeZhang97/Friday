"""How the campaign report tells the evidence of every claim (Friday 1.0.1, track H): the account of
:mod:`friday_one.evidence_account`, laid out. **Host-only**, as that account and as the whole report are: nothing of the
framework reads a report, no page of a role is made from one and no sandbox is given its folder (tests hold each of the three).

Two questions are easily taken for one:

* *what was a claim credited with?* The counts a submission's declaration carried when it was frozen, from the runs its
  conversation held then (``learning.per_task.<T>.credited_at_submission``). Nothing writes them again, so a program whose
  code changed last has next to none, however well it did afterwards;
* *what do the records show of it?* Every run on record in which this implementation ran, before or after (this module).

Neither stands in for the other, and the report gives both, each by its name.

:func:`of_account` gives one part for the groups it is asked for, so that the runs from the starts a campaign holds out are
in a part of their own (:func:`held_out_lines`) and in no number of the other. In a part:

* ``programs``: every program on record with its claims, preconditions (``conditions``) and effects apart. A claim's
  ``evidence`` has for each group the runs in which this implementation ran and the five kinds of
  :data:`friday_one.evidence_account.KINDS`, with the reasons (``why``) and the classes of run (``by_class``); None: no run of the
  group ran this implementation, which is no nought. Two programs in which a claim is the same (its identity) show the same
  runs: the numbers of two programs are never added;
* ``library``: each skill taken from the library once, whatever number of programs takes it (``taken_by``; a program names its
  places in this list in ``library``). ``read_on``: ``package``, the claims are the package's own and its runs are those of every
  task that took it; ``program``, the task's part of the program touches what the skill needs, so that what ran is not known to be
  the package's skill, and its claims were read on that program. ``content_version``: the digest of what the entry says and does by
  which the account tells its versions apart (:func:`friday_one.forms.entry_version`), which is not the version the store names it by;
* ``runs``, ``not_counted``: the counted runs by group and class, and those left out by reason;
* ``steps``: the steps executed in the counted runs, and how many of them have no row that says their execution was entered. That
  is a line for the reader: no count here depends on it.

This module reads no file: it is given the account and the function that counts it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any

PARTS = (("condition", "conditions"), ("effect", "effects"))
HELD_OUT = "held_out"
ENDED_WITH = ("final", "kept", "official", "relinked")  # the roles of a program a task ended with (friday_one.evidence_account)
WORDS = {"learning": "learning: verdict, ordinary, retests, trials", "curator": "the Curator's gates and controls", "final_known": "final verification, starts development knew", HELD_OUT: "every run from a held-out start"}
ORDER = "supporting / contradicting / undetermined / unobserved / interrupted (runs)"


# ------------------------------------------------------------------------------------------------ the part
def _evidence(claim: Mapping[str, Any], group: str, counts: Callable[[Mapping[str, Any], str], Mapping[str, int]]) -> dict[str, Any] | None:
    if not claim["runs"][group]:
        return None
    classes = claim["evidence"][group]
    why = Counter(f"{kind}: {item['why']}" for kinds in classes.values() for kind, items in kinds.items() for item in items if item["why"])
    return {"runs": claim["runs"][group], **counts(claim, group), "why": dict(sorted(why.items())), "by_class": {which: {kind: len(items) for kind, items in kinds.items() if items} for which, kinds in classes.items()}}


def of_account(account: Mapping[str, Any], counts: Callable[[Mapping[str, Any], str], Mapping[str, int]], *, groups: Sequence[str], kinds: Sequence[str]) -> dict[str, Any]:
    """The part of an account for ``groups`` (see the module). ``counts``, ``kinds``: :func:`friday_one.evidence_account.counts`
    and the kinds it counts."""
    library: dict[tuple[Any, ...], dict[str, Any]] = {}
    places: dict[tuple[Any, ...], int] = {}
    label_of: dict[Any, str] = {}
    for item in account["programs"]:  # a program linked anew may be the same bundle: the hash is the first one's
        if item["bundle_hash"]:
            label_of.setdefault(item["bundle_hash"], item["program"])
    programs = []
    for item in account["programs"]:
        one = {"program": item["program"], "T": f"T{item['task']}", "roles": list(item["roles"]), "stage": item["stage"], "bundle_hash": item["bundle_hash"],
               "relinked_from": label_of.get(item["relinked_from"], item["relinked_from"]), "why": item["why"], "conditions": None, "effects": None, "library": []}
        programs.append(one)
        if item["claims"] is None:
            continue
        one.update(conditions={}, effects={})
        taken: dict[tuple[Any, ...], dict[str, dict[str, Any]]] = {}
        for label, claim in item["claims"].items():
            skill, kind, name = label.split("/", 2)
            part = dict(PARTS)[kind]
            told = {"identity": claim["identity"], "identity_basis": claim["identity_basis"], "evidence": {group: _evidence(claim, group, counts) for group in groups}}
            if claim["library"] is None:
                one[part][f"{skill}/{name}"] = told
            else:
                of = claim["library"]
                taken.setdefault((of["name"], of["version"], of["read_on"], of["instance"]), {}).setdefault(part, {})[f"{skill}/{name}"] = told
        for (name, version, read_on, instance), claims in taken.items():
            # One row for what is the same skill in every sense a run is counted by: the entry, its version, how it was read, and the claims' identities.
            key = (name, version, read_on, instance, tuple(sorted((part, claim, str(told["identity"])) for part, found in claims.items() for claim, told in found.items())))
            if key not in library:
                places[key] = len(library)
                library[key] = {"name": name, "content_version": version, "read_on": read_on, "instance": instance, "taken_by": [], "conditions": claims.get("conditions", {}), "effects": claims.get("effects", {})}
            library[key]["taken_by"].append(item["program"])
            one["library"].append(places[key])

    runs: dict[str, Counter[str]] = {group: Counter() for group in groups}
    left = Counter(str(item["why"]).partition(":")[0] for item in account["left_out"])
    executed = unseen = 0
    for run in account["runs"].values():
        if run["group"] not in runs:
            left[run["group"]] += 1
            continue
        runs[run["group"]][run["class"]] += 1
        executed += len(run["steps"])
        unseen += sum(step["entered"]["step_start"] is False for step in run["steps"])
    return {"identity_scheme": account["identity_scheme"], "groups": list(groups), "kinds": list(kinds), "programs": programs, "library": list(library.values()),
            "runs": {group: dict(sorted(found.items())) for group, found in runs.items()}, "not_counted": dict(sorted(left.items())), "steps": {"executed": executed, "entry_not_on_record": unseen}}


# ------------------------------------------------------------------------------------------------ the words
def _cell(evidence: Mapping[str, Any] | None, kinds: Sequence[str]) -> str:
    return "-" if evidence is None else " / ".join(str(evidence[kind]) for kind in kinds) + f" ({evidence['runs']})"


def _ran(claims: Mapping[str, Mapping[str, Any]], groups: Sequence[str]) -> bool:
    return any(told["evidence"][group] is not None for told in claims.values() for group in groups)


def _title(one: Mapping[str, Any]) -> str:
    if one["relinked_from"] in (None, one["program"]):
        return one["program"] + (" (linked anew: the same bundle)" if one["relinked_from"] else "")
    return f"{one['program']} ({one['relinked_from']} linked anew)"


def _once(programs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Each bundle once: one that was linked anew and came out the same is not a second program, and its title says so."""
    found: dict[Any, dict[str, Any]] = {}
    for one in programs:
        first = found.setdefault(one["bundle_hash"] or one["program"], dict(one))
        if first["program"] != one["program"] and one["relinked_from"] is not None:
            first["relinked_from"] = first["program"]
    return list(found.values())


def _ended_with(told: Mapping[str, Any], T: str) -> list[Mapping[str, Any]]:
    """The programs a task ended with and those linked anew from them; of a task that has none, its last submission."""
    mine = [one for one in told["programs"] if one["T"] == T]
    return _once([one for one in mine if set(one["roles"]) & set(ENDED_WITH)] or mine[-1:])


def _claims_table(rows: Sequence[Mapping[str, Any]], part: str, told: Mapping[str, Any]) -> list[str]:
    groups, name = told["groups"], {"conditions": "precondition", "effects": "effect"}[part]
    found = [f"| {one['T']} | {_title(one)} | {claim} | " + " | ".join(_cell(of["evidence"][group], told["kinds"]) for group in groups) + " |" for one in rows for claim, of in (one[part] or {}).items()]
    return ["", f"| task | program | {name} | " + " | ".join(WORDS[group] for group in groups) + " |", "|---|---|---|" + "---|" * len(groups), *(found or ["| none | | |" + " |" * len(groups)])]


def _library_table(told: Mapping[str, Any]) -> list[str]:
    groups, of = told["groups"], {one["program"]: one["T"] for one in told["programs"]}
    out = ["", "| library skill | digest of its content (not the store's version) | its claims were read on | taken by | kind | claim | " + " | ".join(WORDS[group] for group in groups) + " |", "|---|---|---|---|---|---|" + "---|" * len(groups)]
    for row in told["library"]:
        by = Counter(of[label] for label in row["taken_by"])
        words = ", ".join(f"{count} program{'s' if count > 1 else ''} of {T}" for T, count in by.items())
        for kind, part in PARTS:
            out += [f"| {row['name']} | {str(row['content_version'])[:12]} | the {row['read_on']} | {words} | {'precondition' if kind == 'condition' else 'effect'} | {claim} | "
                    + " | ".join(_cell(claims["evidence"][group], told["kinds"]) for group in groups) + " |" for claim, claims in row[part].items()]
    return out


def _standing(claims: Mapping[str, Mapping[str, Any]] | None, group: str) -> str:
    """How many claims were supported alone, contradicted too, contradicted alone, and neither, in one group. Claims are counted, not steps."""
    if claims is None:
        return "not read"
    if not claims:
        return "none"
    count: Counter[str] = Counter()
    for told in claims.values():
        found = told["evidence"][group]
        count["no run" if found is None else "both" if found["supporting"] and found["contradicting"] else "supported" if found["supporting"] else "contradicted" if found["contradicting"] else "neither"] += 1
    return " / ".join(str(count[word]) for word in ("supported", "both", "contradicted", "neither", "no run"))


def lines(told: Mapping[str, Any], tasks: Sequence[str]) -> list[str]:
    """The part without the held-out starts, for the Markdown report. ``tasks``: the names ``T<k>`` in their order."""
    out = ["", "### What the records show of each claim", "",
           "The table above says what a claim was credited with when its declaration was frozen. This account asks another question: what do all the runs on record show of the implementation that is in the program, those "
           "after the submission included? Neither figure stands in for the other.", "",
           f"A cell counts executed steps, or a run where the skill was executed in none: {ORDER}. The runs in brackets are those in which this very implementation ran; `-`: none did. Undetermined: the step was judged and settled nothing. "
           "Unobserved: the implementation ran and the claim was not put to the test. Interrupted: the Host's own change of the scene came in the step. A claim that is the same in two programs shows the same runs in both, "
           "so the numbers of two programs, or of two groups, are never added."]
    if not told["programs"]:
        return [*out, "", "No program is on record."]
    ended = [one for T in tasks for one in _ended_with(told, T)]
    for part in ("conditions", "effects"):
        out += _claims_table(ended, part, told)
    if told["library"]:
        out += ["", "Skills taken from the library by reference, each once with the runs of every program that took it, and in none of the tables of programs. Read on the package: the claims are the package's own. "
                "Read on the program: the task's part of it touches what the skill needs, so what ran is not known to be the package's skill.", *_library_table(told)]
    names, bundles = {one["program"] for one in ended}, {one["bundle_hash"] for one in ended} - {None}
    others = [one for one in told["programs"] if one["program"] not in names and one["bundle_hash"] not in bundles]
    if others:
        out += ["", "The other programs on record, by their own claims in the learning runs. A cell counts claims: supported alone / supported and contradicted / contradicted alone / neither / no run of it.", "",
                "| task | program | stage | preconditions | effects |", "|---|---|---|---|---|"]
        out += [f"| {one['T']} | {one['program']} | {one['stage'] or '-'} | {_standing(one['conditions'], 'learning')} | {_standing(one['effects'], 'learning')} |" for one in others]
    unread = [f"{one['program']}: {one['why']}" for one in told["programs"] if one["why"]]
    counted = "; ".join(f"{WORDS[group].partition(':')[0]} " + (", ".join(f"{count} {which}" for which, count in found.items()) or "none") for group, found in told["runs"].items())
    left = "; ".join(f"{why.replace('_', ' ')}: told apart, at the end of this report ({count})" if why == HELD_OUT else f"{why.replace('_', ' ')} ({count})" for why, count in told["not_counted"].items())
    out += ["", f"Formal runs counted: {counted}. Not counted: {left or 'none'}." + (f" Programs that could not be read: {'; '.join(unread)}." if unread else ""),
            f"Of the {told['steps']['executed']} steps executed in the counted runs, {told['steps']['entry_not_on_record']} have no row that says their execution was entered; no count depends on it."]
    return out


def held_out_lines(told: Mapping[str, Any] | None, tasks: Sequence[str]) -> list[str]:
    """The part of the held-out starts, under a heading of its own; nothing where no such run was counted."""
    if not told or not any(told["runs"].values()):
        return []
    out = ["## HELD OUT: what the runs from the starts no role saw show of each claim", "",
           "HOST-ONLY. For the operator and the principal investigator; never copied into anything a role reads, and never given to another campaign. These runs are in no number of the parts above.", "", f"A cell: {ORDER}."]
    ran = _once([one for T in tasks for one in told["programs"] if one["T"] == T and any(one[part] and _ran(one[part], told["groups"]) for _, part in PARTS)])
    for part in ("conditions", "effects"):
        out += _claims_table(ran, part, told)
    if any(_ran(row[part], told["groups"]) for row in told["library"] for _, part in PARTS):
        out += _library_table(told)
    return [*out, "", f"Runs: {', '.join(f'{count} {which}' for which, count in told['runs'][HELD_OUT].items())}.", ""]


__all__ = ["held_out_lines", "lines", "of_account"]
