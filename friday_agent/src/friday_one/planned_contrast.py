"""The conditions a campaign will run under, and what sets it apart from an earlier one, told before it runs.

A registration that names its contrast in advance has to say which difference each figure would speak of. For a ``campaign.json`` (also a draft, also with a
``methods`` section) this gives

* every condition :mod:`friday_one.conditions` knows, with the basis it is known on; those that are only known once the campaign has run apart;
* every methodological option with its value, by the class of what it changes, and which of them depart from the 1.0 rule;
* against an earlier campaign, every difference under one of :data:`CLASSES`, with the kinds of figure it bears on; an option that changes something of another class
  as well (``also_changes`` of :class:`friday_one.methods.Option`) is one difference and bears on its figures under both (``also``).

What is always on in this version and was not in the earlier one stands in ``configs/conditions/changes-<version>.json``. A contrast in which
differences of more than one class bear on a figure cannot give that figure's difference to any one of them: :func:`contrast` says so for every kind. A correction of the
report alone is listed with ``gone_when``: it leaves no difference once both campaigns are read by one report.

``python -m friday_one.planned_contrast CAMPAIGN [--against NAME_OR_PATH ...]`` prints it. Files are only read.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import VERSION, methods
from .conditions import KEYS, MATTERS, PROTOCOLS, Record, _brief, _said, load, of_campaign

RECORDS = Path(__file__).resolve().parents[2] / "configs" / "conditions"
CLASSES = ("defect_correction", "engineering_change", "method_option", "condition", "evaluator_version")
_OF_OPTION = {"method": "method_option", "conditions": "condition", "evaluator": "evaluator_version"}
MEASURED = ("contention.", "dates")  # conditions a campaign has only once it runs
FRAMEWORK = "infrastructure.framework_version"
# An option bears on every kind of figure unless it is known not to. ``infra.depth_archive``: every reader gets the same map in every bit; ``library.final_control``: runs of a class
# of their own, after everything a success is told of; ``quality.reassessment_version``: offline, in a store of its own.
OPTION_BEARS: dict[str, tuple[str, ...]] = {"infra.depth_archive": ("time",), "library.final_control": ("time", "episodes"), "quality.reassessment_version": ()}


def _bears(key: str) -> list[str]:
    return [kind for kind, starts in MATTERS.items() if key.startswith(starts)]


def registration_of(path: Path | str) -> dict[str, Any]:
    """The registration in a file: a ``campaign.json``, its directory, or a kept ``*-registration.json``."""
    place = Path(path)
    raw = json.loads((place / "campaign.json" if place.is_dir() else place).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{place} is no registration")
    return dict(raw["registration"]) if "registration_of" in raw else raw


def conditions_of(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Every condition with value and basis; ``unknown``: what the registration does not say; ``after_the_run``: what only the run can say."""
    record = of_campaign(raw)
    dark = [key for key in KEYS if not record.known(key)]
    return {"campaign": record.campaign, "label": record.label, "conditions": {key: dict(record.conditions[key]) for key in KEYS}, "unknown": [key for key in dark if not key.startswith(MEASURED)],
            "after_the_run": [key for key in dark if key.startswith(MEASURED)], "protocol": record.value("final_evaluation.protocol")}


def options_of(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Every option by the class of what it changes; ``problems``: what this version refuses in the ``methods`` section."""
    section = raw.get(methods.SECTION)
    problems = methods.problems(section)
    if problems:
        return {"problems": problems, "by_class": {}, "departures": {}}
    values, away = methods.effective(raw), methods.departures(raw)
    by_class: dict[str, dict[str, Any]] = {name: {} for name in methods.CLASSES}
    for name, option in methods.declared().items():
        by_class[option.changes][name] = {"value": values[name], "default": option.default, "proposed_by_its_track": option.recommended, "also_changes": list(option.also_changes), "departs": name in away,
                                          "summary": option.summary, "costs": option.costs}
    return {"problems": [], "by_class": by_class, "departures": away}


def changes_since(framework: Any, records: Path | str = RECORDS) -> dict[str, Any] | None:
    """The kept list of what is always on in this version and was not in ``framework`` (a registration's ``framework``); None where no list starts from it."""
    version, code = (framework.get("version"), framework.get("code_hash")) if isinstance(framework, Mapping) else (framework, None)
    for path in sorted(Path(records).glob("changes-*.json")):
        told = json.loads(path.read_text(encoding="utf-8"))
        wrong = [item["what"] for item in told["changes"] if item["class"] not in CLASSES[:2] or not set(item["bears_on"]) <= set(MATTERS)]
        if wrong:
            raise ValueError(f"{path.name}: {wrong} have no class of a change that is always on, or bear on an unknown kind")
        if code in told["from"]["code_hashes"] if code else version in told["from"]["versions"]:
            return told
    return None


def _named(name: str, records: Path | str) -> list[tuple[str, Mapping[str, Any] | None, Record]]:
    """The earlier campaigns ``name`` stands for: (name, its registration where one is kept, its conditions)."""
    place = Path(name).expanduser()
    if place.exists():
        raw = json.loads((place / "campaign.json" if place.is_dir() else place).read_text(encoding="utf-8"))
        if "conditions" in raw:
            return [(str(raw["campaign"]), None, Record(str(raw["campaign"]), str(raw.get("label") or raw["campaign"]), raw["conditions"]))]
        raw = registration_of(place)
        record = of_campaign(raw)
        return [(record.campaign, raw, record)]
    kept = Path(records) / f"{name}-registration.json"
    if kept.is_file():
        raw = registration_of(kept)
        return [(name, raw, of_campaign(raw))]
    held = load(records)
    found = [record for key, record in held.items() if key == name or key.startswith(name + "-")]
    if not found:
        raise ValueError(f"no conditions of {name!r}: a campaign is named as in {records}, or by the path of its campaign.json or of its conditions record")
    return [(record.campaign, None, record) for record in found]


def contrast(raw: Mapping[str, Any], name: str, *, records: Path | str = RECORDS) -> list[dict[str, Any]]:
    """The planned campaign against each earlier one ``name`` stands for: ``differences`` (each in one class, with what it bears on), ``unknown`` (a condition one
    side does not say: neither equal nor different), and by kind of figure the classes that bear on it."""
    options = options_of(raw)
    if options["problems"]:
        raise ValueError("; ".join(options["problems"]))
    mine = of_campaign(raw)
    told = []
    for label, earlier, theirs in _named(name, records):
        differences, unknown = [], []
        for key in KEYS:
            if key == FRAMEWORK or key.startswith(MEASURED):
                continue
            if not mine.known(key) or not theirs.known(key):
                unknown.append({"what": key, "unknown_in": [side for side, record in (("planned", mine), (label, theirs)) if not record.known(key)]})
            elif _said(mine.value(key)) != _said(theirs.value(key)):
                differences.append({"class": "evaluator_version" if key.startswith("evaluator.") else "condition", "what": key, "planned": mine.value(key), "earlier": theirs.value(key), "bears_on": _bears(key)})
        same_method = earlier is not None
        before = methods.effective(earlier) if same_method and not methods.problems(earlier.get(methods.SECTION)) else {}
        for option in methods.declared().values():
            value = methods.value(raw, option.name)
            if same_method and (type(value) is not type(before.get(option.name)) or value != before.get(option.name)):
                differences.append({"class": _OF_OPTION[option.changes], "what": option.name, "planned": value, "earlier": before.get(option.name), "bears_on": list(OPTION_BEARS.get(option.name, MATTERS)),
                                    **({"also": [_OF_OPTION[one] for one in option.also_changes]} if option.also_changes else {})})
        framework = theirs.value(FRAMEWORK)
        planned = raw.get("framework")
        same_code = isinstance(planned, Mapping) and isinstance(framework, Mapping) and bool(planned.get("code_hash")) and planned.get("code_hash") == framework.get("code_hash")
        listed = None if same_code or not same_method else changes_since(framework, records)
        for item in (listed or {}).get("changes", ()):
            differences.append({"class": item["class"], "what": item["what"], "planned": "on", "earlier": "off", "bears_on": item["bears_on"], "acts_on": item["acts_on"], "gone_when": item.get("gone_when"), "commits": item["commits"]})
        frameworks = ("the same code" if same_code else f"{listed['from']['versions'][0]} against {listed['to']}: what is always on is listed" + (f"; the changes of {', '.join(listed['tracks_not_yet_in'])} are not in the list yet" if listed.get("tracks_not_yet_in") else "")
                      if listed else "another method: its framework's changes are in no list, and the options have no value there" if not same_method else "another version, whose changes are in no list")
        bearing = {kind: dict(Counter(name for one in differences if kind in one["bears_on"] and not one.get("gone_when") for name in (one["class"], *one.get("also", ())))) for kind in MATTERS}
        asked = [str(record.value("final_evaluation.protocol")) for record in (mine, theirs)]
        told.append({"against": label, "label": theirs.label, "framework": {"planned": planned or {"version": VERSION, "note": "not registered yet: the version of this tree"}, "earlier": framework, "told": frameworks},
                     "differences": differences, "by_class": {one: sum(item["class"] == one for item in differences) for one in CLASSES}, "unknown": unknown, "bearing": bearing,
                     "one_class_only": {kind: next(iter(classes)) if len(classes) == 1 else None for kind, classes in bearing.items()},
                     "final_success_comparable": asked[0] == asked[1] and asked[0] in PROTOCOLS, "protocols": {"planned": asked[0], label: asked[1]}})
    return told


# ------------------------------------------------------------------------------------------------ words
def lines(raw: Mapping[str, Any], contrasts: Sequence[Mapping[str, Any]] = ()) -> list[str]:
    known, options = conditions_of(raw), options_of(raw)
    out = [f"# Conditions of {known['label']}", "", "| condition | value | basis |", "|---|---|---|"]
    out += [f"| {key} ({KEYS[key]}) | {_brief(item['value'], 400) if item['basis'] != 'unknown' else 'known only after the run' if key in known['after_the_run'] else 'NOT SAID BY THE REGISTRATION'} | {item['basis']} |" for key, item in known["conditions"].items()]
    out += ["", "## Options, by what they change", ""]
    if options["problems"]:
        out += ["**This version refuses the `methods` section:** " + "; ".join(options["problems"]) + ".", ""]
    else:
        out += [f"{len(options['departures'])} of {sum(map(len, options['by_class'].values()))} depart from the 1.0 rule.", "", "| class | option | value | 1.0 | " + methods.PROPOSED + " | adds |", "|---|---|---|---|---|---|"]
        out += [f"| {', '.join((kind, *one['also_changes']))} | `{name}` | {'**' if one['departs'] else ''}{_brief(one['value'])}{'**' if one['departs'] else ''} | {_brief(one['default'])} | {'—' if one['proposed_by_its_track'] is None else _brief(one['proposed_by_its_track'])} | {_brief(one['costs']) or '—'} |"
                for kind, told in options["by_class"].items() for name, one in told.items()]
    for one in contrasts:
        out += ["", f"## Against {one['label']} ({one['against']})", "", f"Frameworks: {one['framework']['told']}. Differences: " + ", ".join(f"{name.replace('_', ' ')} {count}" for name, count in one["by_class"].items()) + ".", "",
                "| a difference in | would hold together the effects of | |", "|---|---|---|"]
        for kind, classes in one["bearing"].items():
            word = "one class only" if one["one_class_only"][kind] else "nothing listed differs" if not classes else "the contrast cannot tell them apart"
            out.append(f"| {kind.replace('_', ' ')} | {', '.join(f'{name.replace(chr(95), chr(32))} ({count})' for name, count in classes.items()) or '—'} | {word} |")
        if not one["final_success_comparable"]:
            out += ["", f"Final success rates are not set side by side: the evaluations ask {' and '.join(sorted(set(map(str, one['protocols'].values()))))}."]
        for name in CLASSES:
            rows = [item for item in one["differences"] if item["class"] == name]
            if rows:
                out += ["", f"### {name.replace('_', ' ')}", "", "| what | planned | earlier | bears on |", "|---|---|---|---|"]
                out += [f"| {item['what']}{' (' + item['acts_on'] + ')' if item.get('acts_on') else ''}{' (also ' + ', '.join(item['also']).replace('_', ' ') + ')' if item.get('also') else ''} | {_brief(item['planned'])} | {_brief(item['earlier'])} | {', '.join(item['bears_on']).replace('_', ' ') or 'no figure of the campaign'}{'; gone when ' + item['gone_when'] if item.get('gone_when') else ''} |" for item in rows]
        if one["unknown"]:
            out += ["", "Neither equal nor different, because a side does not say it: " + "; ".join(f"{item['what']} ({', '.join(item['unknown_in'])})" for item in one["unknown"]) + "."]
    return [*out, ""]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one.planned_contrast", description=__doc__.split("\n\n")[0])
    parser.add_argument("campaign", help="a campaign.json, its directory, or a draft of one")
    parser.add_argument("--against", action="append", default=[], help="an earlier campaign, by its name in the records or by a path; may be given more than once")
    parser.add_argument("--records", default=str(RECORDS), help="where the conditions records and registrations are kept")
    parser.add_argument("--json", action="store_true")
    arguments = parser.parse_args(argv)
    raw = registration_of(arguments.campaign)
    try:
        contrasts = [one for name in arguments.against for one in contrast(raw, name, records=arguments.records)]
    except ValueError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    if arguments.json:
        print(json.dumps({"conditions": conditions_of(raw), "options": options_of(raw), "contrasts": contrasts}, indent=1, ensure_ascii=False))
    else:
        print("\n".join(lines(raw, contrasts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
