"""The conditions two figures were made under, as data; and a comparison that cannot be printed without them.

Two campaigns' figures side by side invite one conclusion, that the methods differ. Whatever else differed says how far it holds. So a
campaign compared here has a *conditions record*: every key of :data:`KEYS`, each with its value, on what basis it is known
(``record``, ``document``, ``inferred``, ``unknown``) and where from. :class:`Comparison` takes quantities, not text: it refuses a campaign
without a record, refuses final success rates of different evaluation protocols in one row, and prints beneath every row the
conditions that differ and matter for its kind. A condition unknown on one side is told as unknown, never as equal.

The final verification of a campaign on fresh LIBERO starts (``libero_fresh_starts``), the held-out LIBERO starts another
method is scored on (``libero_held_out_states``) and the zero-shot transfer to SafeLIBERO scenes (``safelibero_zero_shot``) are three
questions; a table answers one of them.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .accounting import Rate, Tally

BASES = ("record", "document", "inferred", "unknown")
FINAL = "final_success"
PROTOCOLS = {
    "libero_fresh_starts": "the campaign's own final programs on LIBERO starts no role of it had seen, each program run once a start",
    "libero_held_out_states": "a method's programs on the LIBERO starts it held out of its development",
    "safelibero_zero_shot": "programs frozen after LIBERO, run unchanged in SafeLIBERO scenes: other definitions, with obstacles",
    "checkpoint_as_frozen": "the programs of a checkpoint run again without a model, each with the code it was frozen with",
    "checkpoint_linked": "the programs of a checkpoint linked anew with the framework that runs them, without a model: other programs than the frozen ones",
}
KEYS: dict[str, str] = {
    "tasks.order": "the tasks in the order they were met", "tasks.chosen_by": "who chose the order", "tasks.instructions": "the sentence each task was given with", "tasks.pool": "the suites",
    "practice.allowed": "whether a program could be run before its verdict", "practice.quota": "how many practice runs, steps, queries", "practice.feedback": "what a practice run told",
    "development.starts": "the seeds or states used while developing", "development.start_mapping": "how a seed becomes a scene", "development.evaluation_overlap": "whether final starts were used in development",
    "starts.scene_identity": "which starts of other campaigns and tasks are the same scenes",
    "evaluator.version": "who decided success", "evaluator.resolved_rule": "what `resolved` means", "evaluator.quality_principles": "whether handling and bystanders were judged",
    "model.id": "the model", "model.effort": "its effort", "model.client_version": "the client",
    "budget.verdict_runs": "verdict runs", "budget.revisions": "revisions", "budget.sessions_or_turns": "sessions or turns", "budget.tokens": "token caps", "budget.episode_limits": "how long an episode may run",
    "budget.challenge": "testing for counterexamples", "budget.curator_episodes": "episodes for the library",
    "infrastructure.framework_version": "the framework", "infrastructure.operator_code_given": "code the operator gave", "infrastructure.starting_library": "the library at the start",
    "infrastructure.library_isolation": "whose library it was",
    "services.perception": "perception", "services.ik": "inverse kinematics", "services.motion": "motion planning", "services.grasp": "grasp proposals", "services.privileged_state": "simulator state shown to anyone",
    "final_evaluation.protocol": "what the final evaluation asks", "final_evaluation.starts": "its starts", "final_evaluation.runs_per_task": "its runs a task",
    "parallelism.episodes": "episodes at once", "parallelism.agents": "agents at once",
    "contention.concurrent_campaigns": "what else ran on the machine", "contention.gpu_wait_s": "time waited for the GPU", "contention.usage_holds_s": "time held for the subscription",
    "recording.mode": "what a run recorded", "dates": "when",
}
_WORK = ("tasks.", "practice.", "model.", "budget.", "infrastructure.", "services.")
MATTERS: dict[str, tuple[str, ...]] = {  # the conditions that bear on a kind of quantity, by the start of their keys
    "success": (*_WORK, "development.", "starts.", "evaluator."),
    FINAL: (*_WORK, "development.", "starts.", "evaluator.", "final_evaluation."),
    "time": (*_WORK, "evaluator.resolved_rule", "evaluator.quality_principles", "parallelism.", "contention.", "recording."),
    "tokens": (*_WORK, "evaluator.resolved_rule", "evaluator.quality_principles", "parallelism.agents"),
    "episodes": (*_WORK, "evaluator.resolved_rule", "parallelism.episodes"),
    "reuse": (*_WORK, "evaluator.version"),
}


class NotComparable(ValueError):
    """The figures may not be set side by side as asked."""


@dataclasses.dataclass(frozen=True)
class Record:
    campaign: str
    label: str
    conditions: Mapping[str, Mapping[str, Any]]

    def __post_init__(self) -> None:
        missing, unknown = sorted(set(KEYS) - set(self.conditions)), sorted(set(self.conditions) - set(KEYS))
        if missing or unknown:
            raise ValueError(f"the conditions record of {self.campaign} lacks {missing} and has the unknown keys {unknown}")
        for key, item in self.conditions.items():
            if item.get("basis") not in BASES or "value" not in item:
                raise ValueError(f"{self.campaign}: {key} has no value with a basis")

    def value(self, key: str) -> Any:
        return self.conditions[key]["value"]

    def known(self, key: str) -> bool:
        return self.conditions[key]["basis"] != "unknown"


def load(directory: Path | str) -> dict[str, Record]:
    """The conditions records of a directory, by campaign; other files of it (no ``conditions``) are passed over."""
    told = {}
    for path in sorted(Path(directory).glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(item, Mapping) and "conditions" in item:
            told[str(item["campaign"])] = Record(str(item["campaign"]), str(item.get("label") or item["campaign"]), item["conditions"])
    return told


def _said(value: Any) -> Any:
    """A value as it is compared: the layout of a text and the case of its first letter are no difference."""
    if isinstance(value, str):
        text = " ".join(value.split())
        return text[:1].lower() + text[1:]
    if isinstance(value, Mapping):
        return {key: _said(item) for key, item in value.items()}
    return [_said(item) for item in value] if isinstance(value, list) else value


def differences(records: Sequence[Record], kind: str) -> list[dict[str, Any]]:
    """The conditions that bear on ``kind`` and are not known to be the same in every record."""
    if kind not in MATTERS:
        raise ValueError(f"no conditions are named for a quantity of kind {kind!r}")
    told = []
    for key, words in KEYS.items():
        if not key.startswith(MATTERS[kind]):
            continue
        dark = [record.campaign for record in records if not record.known(key)]
        if dark or any(_said(record.value(key)) != _said(records[0].value(key)) for record in records[1:]):
            told.append({"condition": key, "asks": words, "unknown_in": dark, "values": {record.campaign: record.value(key) if record.known(key) else "unknown" for record in records}})
    return told


# ------------------------------------------------------------------------------------------------ quantities
@dataclasses.dataclass(frozen=True)
class Quantity:
    """One figure of one campaign. ``definition``: what exactly was counted, in words; two figures with other definitions get no ratio.
    A success is a :class:`~friday_one.accounting.Rate` or :class:`~friday_one.accounting.Tally`, never a bare share."""

    campaign: str
    value: Rate | Tally | float | int | None
    definition: str
    protocol: str | None = None


def _shown(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, Tally):
        return f"{value.conditional_success.numerator} of {value.conditional_success.denominator} valid ({value.coverage.numerator} of {value.coverage.denominator} planned)"
    if isinstance(value, Rate):
        return f"{value.numerator} of {value.denominator} {value.of}".strip()
    return f"{value:,.2f}" if isinstance(value, float) else f"{value:,}"


class Comparison:
    """Rows of figures of several campaigns, each row with the conditions that differ. ``records``: by campaign (:func:`load`)."""

    def __init__(self, records: Mapping[str, Record]) -> None:
        self.records = dict(records)
        self.rows: list[dict[str, Any]] = []

    def row(self, name: str, kind: str, quantities: Iterable[Quantity]) -> dict[str, Any]:
        items = list(quantities)
        if len({item.campaign for item in items}) != len(items) or len(items) < 2:
            raise NotComparable(f"{name}: a comparison needs figures of two campaigns or more, one each")
        lost = [item.campaign for item in items if item.campaign not in self.records]
        if lost:
            raise NotComparable(f"{name}: no conditions record of {', '.join(lost)}: the figures are not set side by side without it")
        if kind in ("success", FINAL):
            bare = [item.campaign for item in items if item.value is not None and not isinstance(item.value, (Rate, Tally))]
            if bare:
                raise NotComparable(f"{name}: the success of {', '.join(bare)} is a bare number: give what it counts and of how many")
        if kind == FINAL:
            protocols = {item.protocol for item in items}
            if None in protocols or not protocols <= set(PROTOCOLS):
                raise NotComparable(f"{name}: a final success needs its protocol, one of {', '.join(PROTOCOLS)}")
            if len(protocols) > 1:
                raise NotComparable(f"{name}: {' and '.join(sorted(map(str, protocols)))} ask different questions: one table each (evaluation_tables)")
        same = len({item.definition for item in items}) == 1
        first = items[0].value
        ratios = {item.campaign: None if not same or not isinstance(first, (int, float)) or not isinstance(item.value, (int, float)) or not item.value else first / item.value for item in items[1:]}
        told = {"figure": name, "kind": kind, "values": {item.campaign: item.value.told() if isinstance(item.value, (Rate, Tally)) else item.value for item in items},
                "shown": {item.campaign: _shown(item.value) for item in items}, "definitions": {item.campaign: item.definition for item in items}, "same_definition": same,
                "ratio_of_the_first_to": ratios, "protocol": items[0].protocol, "conditions_that_differ": differences([self.records[item.campaign] for item in items], kind)}
        self.rows.append(told)
        return told

    def told(self) -> list[dict[str, Any]]:
        return self.rows

    def lines(self) -> list[str]:
        """Every row with its differing conditions named; the values of the conditions once, in the table after them."""
        if not self.rows:
            return []
        campaigns = list(dict.fromkeys(campaign for row in self.rows for campaign in row["shown"]))
        labels = {name: self.records[name].label for name in campaigns}
        out = ["| figure | " + " | ".join(labels[name] for name in campaigns) + " | same definition | conditions that differ and bear on it |", "|---|" + "---|" * (len(campaigns) + 2)]
        for row in self.rows:
            cells = []
            for name in campaigns:
                ratio = row["ratio_of_the_first_to"].get(name)
                cells.append(row["shown"].get(name, "—") + (f" (×{ratio:.2f})" if ratio is not None else ""))
            told = row["conditions_that_differ"]
            out.append(f"| {row['figure']} | " + " | ".join(cells) + f" | {'yes' if row['same_definition'] else 'no'} | {len(told)}: " + ", ".join(item["condition"] for item in told) + " |")
        out += ["", "(×r): the first campaign's figure over this one's, given only where the definitions are the same.", ""]
        for row in self.rows:
            if not row["same_definition"]:
                out.append(f"- {row['figure']}: " + "; ".join(f"{labels[name]}: {words}" for name, words in row["definitions"].items()))
        shown: dict[str, dict[str, Any]] = {}
        for row in self.rows:
            for item in row["conditions_that_differ"]:
                into = shown.setdefault(item["condition"], {"asks": item["asks"], "values": {}})
                into["values"].update(item["values"])
        out += ["", "| condition | " + " | ".join(labels[name] for name in campaigns) + " |", "|---|" + "---|" * len(campaigns)]
        for key, item in shown.items():
            out.append(f"| {key} ({item['asks']}) | " + " | ".join(_brief(item["values"].get(name, "—")) for name in campaigns) + " |")
        return [*out, ""]


def _brief(value: Any, most: int = 220) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= most else text[:most].rstrip() + " …"


def evaluation_tables(quantities: Iterable[tuple[str, Quantity]], records: Mapping[str, Record]) -> dict[str, Comparison | list[tuple[str, Quantity]]]:
    """Final success rates, one table for each protocol, never mixed. ``quantities``: (row name, figure). A protocol only one campaign ran gives its
    figures as they are: there is nothing to compare them with."""
    by_protocol: dict[str, dict[str, list[Quantity]]] = {}
    for name, item in quantities:
        if item.protocol not in PROTOCOLS:
            raise NotComparable(f"{name}: a final success needs its protocol, one of {', '.join(PROTOCOLS)}")
        by_protocol.setdefault(item.protocol, {}).setdefault(name, []).append(item)
    told: dict[str, Comparison | list[tuple[str, Quantity]]] = {}
    for protocol, rows in by_protocol.items():
        if all(len(items) > 1 for items in rows.values()):
            table = Comparison(records)
            for name, items in rows.items():
                table.row(name, FINAL, items)
            told[protocol] = table
        else:
            told[protocol] = [(name, item) for name, items in rows.items() for item in items]
    return told


# ------------------------------------------------------------------------------------------------ a campaign's own record
def of_campaign(raw: Mapping[str, Any], *, holds: Mapping[str, float] | None = None, begin: str | None = None, end: str | None = None) -> Record:
    """The conditions record of a campaign of this framework from its registration (``campaign.json``) and its measured waits
    (``holds``: ``gpu_wait_s``, ``subscription_hold_s``). What a registration does not say is ``unknown``: a comparison names it."""
    budgets, quotas, seeds, services = (raw.get(key) or {} for key in ("budgets", "quotas", "seeds", "services"))
    first, challenge, curator = (budgets.get("first") or {}, budgets.get("challenge") or {}, quotas.get("curator") or {})
    definitions = raw.get("task_definitions") or {}
    where = "campaign.json"
    told: dict[str, dict[str, Any]] = {key: {"value": None, "basis": "unknown", "source": None} for key in KEYS}

    def put(key: str, value: Any, basis: str = "record", source: str = where) -> None:
        if value is not None:
            told[key] = {"value": value, "basis": basis, "source": source}

    put("tasks.order", list(raw["tasks"]) if raw.get("tasks") else None)
    put("tasks.chosen_by", {"list": "fixed list by the operator", "curator": "the Curator", "draw": "a draw registered with the campaign"}.get(str(raw.get("chosen_by")), raw.get("chosen_by")))
    put("tasks.instructions", {task: item.get("language") for task, item in definitions.items()} or None)
    put("tasks.pool", raw.get("pool"))
    if quotas:
        put("practice.allowed", bool((quotas.get("first") or {}).get("practice_runs")))
        put("practice.quota", {key: quotas[key] for key in ("first", "per_revision", "challenge_revision") if key in quotas})
    put("practice.feedback", "a practice run returns its own public record and no word of the evaluator; a verdict run tells completed, and each principle met or not", "document", "the Actor's pages")
    put("development.starts", seeds or None)
    put("development.start_mapping", "a seed places the things anew at the reset; no saved state of the benchmark is applied; a trial may move a thing from such a start", "document", "libero_episode.py (init_mode seeded)")
    if seeds.get("final_fresh"):
        known = [seed for seed in (seeds.get("first"), seeds.get("ordinary")) if seed is not None]
        put("development.evaluation_overlap", {"fresh_starts_used_in_development": sorted(set(seeds["final_fresh"]) & {*known, *(seeds.get("trials") or ()), *(seeds.get("pool") or ())}), "known_starts_run_again": known})
        put("final_evaluation.protocol", "libero_fresh_starts", "document", "machine.py, the final stage")
        put("final_evaluation.starts", {"fresh": seeds["final_fresh"], "known": known})
        put("final_evaluation.runs_per_task", {"fresh": len(seeds["final_fresh"]), "known": len(known)})
    given = raw.get("evaluation") if isinstance(raw.get("evaluation"), Mapping) else None
    if given is not None:  # a campaign that only runs given programs asks another question than a learning campaign's final stage
        put("final_evaluation.protocol", {"as_frozen": "checkpoint_as_frozen", "linked": "checkpoint_linked"}.get(str(given.get("programs", "as_frozen"))))
    put("starts.scene_identity", "a seed gives one scene, the same in every campaign with the seeded reset, and in every task whose definition places the same things", "record", "the first state of runs with equal seeds")
    put("evaluator.version", raw.get("evaluation_version"))
    put("evaluator.resolved_rule", "a verdict run from the registered start completed the task with both principles met, within the first program's revisions; practice runs came before it", "document", "stage_develop.py")
    put("evaluator.quality_principles", {"used": True}, "document", "quality_principles.py")
    put("model.id", raw.get("model"))
    put("model.effort", raw.get("effort"))
    if first:
        put("budget.verdict_runs", {"first_verdict": first.get("runs"), "after_each_revision": 1})
        put("budget.revisions", {"first_program": first.get("revisions"), "challenge": challenge.get("revisions"), "late": challenge.get("late_revisions")})
        put("budget.challenge", {key: challenge.get(key) for key in ("questions", "trials_per_question", "retests_of_an_open_question")})
        put("budget.sessions_or_turns", {"turns_per_task": budgets.get("turns_per_task"), "turn_wall_clock_s": budgets.get("turn_wall_clock_s")})
        put("budget.tokens", {"per_turn": budgets.get("turn_tokens"), "per_stage": budgets.get("stage_tokens"), "campaign": (budgets.get("campaign") or {}).get("tokens")})
        put("budget.episode_limits", budgets.get("episode"))
    if curator:
        put("budget.curator_episodes", {"per_round": curator.get("episodes_per_round"), "carry_max": curator.get("episodes_carry_max")})
    put("infrastructure.framework_version", raw.get("framework"))
    if raw.get("tasks") and given is None:
        library = raw.get("library") if isinstance(raw.get("library"), Mapping) else {}
        if library.get("initial"):
            put("infrastructure.starting_library", library["initial"])
        else:
            put("infrastructure.starting_library", "L0, empty", "document", "machine.py: the first task opens on the empty library")
        put("infrastructure.library_isolation", "own store; nothing of another campaign" if not library.get("initial") else "own store, begun from the given library", "document", "the campaign's own directory")
    for key, service in (("services.perception", "sam3"), ("services.ik", "pyroki"), ("services.motion", "motion"), ("services.grasp", "grasp")):
        if services:
            put(key, {"sam3": "SAM3", "pyroki": "PyRoki", "motion": "cuRobo", "grasp": "Contact-GraspNet"}[service] if services.get(service) else "none")
    put("services.privileged_state", {"program": False, "roles": False}, "document", "the seal on the public record")
    put("parallelism.episodes", raw.get("episode_parallelism"))
    put("parallelism.agents", 1, "document", "machine.py: one turn at a time")
    if holds is not None:
        put("contention.gpu_wait_s", holds.get("gpu_wait_s"), "record", "episodes/runs.jsonl")
        put("contention.usage_holds_s", holds.get("subscription_hold_s"), "record", "holds.jsonl")
    if begin:
        put("dates", {"first": begin, "last": end}, "record", "events.jsonl")
    name = str(raw.get("tag") or raw.get("name") or "this campaign")
    return Record(name, str(raw.get("name") or name), told)
