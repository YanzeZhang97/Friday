"""The part of :mod:`friday_one.curation.replay` that runs inside the sandbox: it is started there as a text of its own.

It loads two composed programs as the program worker does (the restricted executor, the planner as the entry point): the
original and the copy. For each state it is handed it makes the original's search with the planner the episode has, and
takes down every place that search looked at: the facts there (observed, or predicted by the steps before it) and the
bindings the generator offered on them. One place more holds the observed facts with the bindings the run itself
considered on them. At those places it calls the functions of the original's skill and of the skill
that stands in its place in the copy, each twice, and then makes the copy's own search. Nothing is executed; a tool a
function asks for is refused and noted. A program is loaded anew for each state. Where the host hands over what the
episode's planner had kept from the steps before a state, both searches are made with it.
"""

import json
import os
import sys


def main() -> None:
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    request = json.loads(sys.stdin.read())
    from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry
    from friday_isolation import loading, planner, worker

    worker.harden(memory_bytes=int(request["memory_bytes"]), cpu_seconds=int(request["cpu_seconds"]))
    worker.warm_array_methods()
    asked: list[str] = []
    most = int(request["places"])

    class Search(planner.Planner):
        """The planner, noting on which facts it asked each skill's generator, and for which bindings it read the conditions.
        A second pass on the same facts adds what it asks beyond the first: a binding is taken down once for its facts."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.places, self.omitted, self.missing = {}, 0, []  # missing: the facts the last call asked for and none knows
            self.noting, self.at, self.marks = False, None, {}  # at: the place of the last generator asked
            self.log = []  # for each function called on facts, the tools it asked for
            self.view, self.foretelling = None, False  # the facts as the skill asked last reads them: through its wiring, for an instance

        def _seen(self, skill, facts):
            self.view = super()._seen(skill, facts)
            if self.foretelling:
                self.view._reads = set()
            return self.view

        def _candidates(self, skill, facts, limit, after=()):
            found, error = super()._candidates(skill, facts, limit, after)
            if self.noting:
                mark = (skill.name, json.dumps({name: planner._fingerprint(record) for name, record in facts._records.items()}, sort_keys=True))
                held = self.places.setdefault(skill.name, [])
                if mark not in self.marks and len(held) < most:
                    held.append({"facts": dict(facts._records), "depth": len(after) + 1, "limits": [], "bindings": {}})
                    self.marks[mark] = held[-1]
                self.at = self.marks.get(mark)
                if self.at is None:
                    self.omitted += 1
                elif limit not in self.at["limits"]:
                    self.at["limits"].append(limit)
            return found, error

        def _conditions(self, skill, facts, binding):
            if self.noting and self.at is not None:
                own = planner._given(skill, binding)  # as its generator made it: what either program's functions are called with
                self.at["bindings"].setdefault(planner.key_of("", own), own)
            before = len(self.log)
            rows, factor, excluded = super()._conditions(skill, facts, binding)
            for row, tools in zip(rows, self.log[before:], strict=True):
                row["tools"] = tools
            return rows, factor, excluded

        def _read(self, phase, function, facts, *arguments):
            before = len(asked)
            value, reads, error = super()._read(phase, function, facts, *arguments)
            self.log.append(sorted(set(asked[before:])))
            self.missing = [read["fact"] for read in reads if read["source"] == "unknown"]
            return value, reads, error

        def offered(self, skill, facts, limit):
            self.missing = []
            self._generated.clear()
            return super()._candidates(skill, facts, limit, ())

        def foretold(self, skill, facts, binding):
            self.foretelling = True
            try:
                return self._predicted(skill, facts, binding, "replay")
            finally:
                self.foretelling = False
                reads, self.view._reads = self.view._reads, None
                missing = [{"fact": name} for name in sorted(reads) if name not in self.view._records]
                self.missing = sorted(item["fact"] for item in (missing if skill.wired is None else planner.instance.reads(missing, skill.wired)))

    def handed_on(memory, theirs, mine):
        """The memory of the original's planner as the copy's would hold it: each skill under the name the copy has for it, each binding as that skill records
        it, and each key, which holds the skill's name, made anew. ``theirs``, ``mine``: the skills of the two programs by name."""
        place = request["place"]

        def own(skill, binding):
            return planner._given(theirs[skill], binding)

        def recorded(skill, binding):
            wired = mine[place[skill]].wired
            return own(skill, binding) if wired is None else planner.instance.recorded(own(skill, binding), wired)

        return {**memory, "failed": [[[place[skill], planner.key_of(place[skill], own(skill, binding))] for skill, _key, binding in plan] for plan in memory["failed"]],
                "failed_skill": place.get(memory["failed_skill"]), "in_episode": {place[skill]: count for skill, count in memory["in_episode"].items()},
                "episode_steps": [[place[skill], recorded(skill, binding), did] for skill, binding, did in memory["episode_steps"]],
                "episode_failed": [[place[skill], recorded(skill, binding)] for skill, binding in memory["episode_failed"]]}

    def begun(model, options, state, theirs=None):
        """The planner of a program at a state. ``theirs``: the skills of the original, for the copy."""
        rows = []
        made = Search(model, options, note=rows.append)
        skills = {skill.name: skill for skill in made.model.skills}  # a history made from a run's rows has the bindings as recorded
        made.history = [{**item, "binding": planner._given(skills[item["skill"]], item["binding"])} if item.get("skill") in skills and item.get("binding") else item
                        for item in state.get("history") or ()]
        if state["memory"] is not None:
            remember(made, state["memory"] if theirs is None else handed_on(state["memory"], theirs, skills))  # noqa: F821 - of `friday_one/replay_memory.py`, whose text stands before this one
        facts = planner.Facts({name: {"value": told["value"], "source": "observed", "evidence": str(told.get("evidence") or ""), "by": None, "observation": 0}
                               for name, told in state["facts"].items() if told.get("value") is not None})
        return made, facts, rows

    def searched(made, facts, rows):
        status, _evidence, _resting, reads = made._goal(facts)
        made.noting = True
        chosen, _named = made.search(facts)
        made.noting = False
        passes = [[{"skill": item["skill"], "key": item.get("key"), "depth": item["depth"], "excluded_by": item.get("excluded_by"), "generator_error": item.get("generator_error"),
                    "conditions": [[part["name"], part["status"], bool(part["tools"])] for part in item.get("conditions") or ()]} for item in told["considered"]] for told in rows[-1]["passes"]]
        return {"goal": {"status": status, "missing": [read["fact"] for read in reads if read["source"] == "unknown"]},
                "chosen": None if chosen is None else [[step["skill"], step["key"]] for step in chosen.steps], "passes": passes}

    def once(made, skill, place):
        """What the functions of ``skill`` say at a place: its candidates, and for each binding its conditions and predictions."""

        def noting(function, *arguments):
            before = len(asked)
            return function(*arguments), sorted(set(asked[before:]))

        facts = planner.Facts(place["facts"])
        told = {"candidates": [], "bindings": []}
        for limit in place["limits"]:
            (found, error), tools = noting(made.offered, skill, facts, limit)
            told["candidates"].append({"keys": [planner.key_of("", planner._given(skill, item["binding"])) for item in found], "error": error, "tools": tools, "missing": made.missing})
        for binding in place["bindings"].values():
            rows, _factor, excluded = made._conditions(skill, facts, binding)
            (predicted, problems), more = noting(made.foretold, skill, facts, binding)
            told["bindings"].append({
                "conditions": [{"name": row["name"], "kind": row["kind"], "status": row["status"], "evidence": row["evidence"][:200], "tools": row["tools"],
                                "missing": [read["fact"] for read in row["reads"] if read["source"] == "unknown"]} for row in rows],
                "excluded_by": excluded, "missing_in_predictions": made.missing,
                "predicted": {name: None if record is None else {"value": record["value"], "tolerance": record["tolerance"]} for name, record in predicted.items()},
                "problems": problems, "prediction_tools": more,
            })
        return told

    def readings(model, options, state, skills, places, theirs=None):
        """``skills``: the skill of this program for each of the original's; ``places``: where the original's search looked."""
        made = begun(model, options, state, theirs)[0]
        of = {skill.name: skill for skill in made.model.skills}
        told = {}
        for original, name in skills:
            if name not in of or original in told:
                continue
            first = [once(made, of[name], place) for place in places.get(original, ())]
            again = [once(made, of[name], place) for place in places.get(original, ())]
            told[original] = {"skill": name, "places": first, "changes_when_asked_again": first != again}
        return told

    def refused(name):
        def tool(*_args, **_kwargs):
            asked.append(name)
            raise planner.ToolRefused(f"{name}: no tool is available in a replay")

        return tool

    def ran(source, entry):
        registry = ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, *planner.FRIDAY_TOOLS, planner.ENTRY_POINT))
        for name, layer, capability in request["tools"]:
            registry.add(name, refused(name), layer=layer, capability=capability, public=True)
        registry.add(planner.ENTRY_POINT, entry, layer="friday", capability="planning", public=True)
        outcome = loading.Executor(registry).execute_program(source)
        return None if outcome.ok else str(outcome.error.message if outcome.error is not None else "no result")[:400]

    answers = []
    for state in request["states"]:
        told: dict = {"state": state["name"], "original": {}, "copy": {}}
        places: dict = {}
        theirs: dict = {}

        def original_entry(model, options, state=state, told=told, places=places, theirs=theirs):
            made, facts, rows = begun(model, options, state)
            told["original"]["search"] = searched(made, facts, rows)
            told["original"]["omitted"] = made.omitted
            places.update(made.places)
            of = {skill.name: skill for skill in made.model.skills}
            theirs.update(of)
            for name, recorded in state["recorded"].items():
                bindings = [planner._given(of[name], binding) for binding in recorded] if name in of else recorded
                places[name] = [*places.get(name, ()), {"facts": dict(facts._records), "depth": 0, "limits": [], "bindings": dict(enumerate(bindings))}]
            told["original"]["skills"] = readings(model, options, state, [(one, one) for one, _other in request["pairs"]], places)
            return True

        def copy_entry(model, options, state=state, told=told, places=places, theirs=theirs):
            told["copy"]["skills"] = readings(model, options, state, request["pairs"], places, theirs)
            told["copy"]["search"] = searched(*begun(model, options, state, theirs))
            return True

        told["original"]["error"] = ran(request["original"], original_entry)
        if told["original"]["error"] is None:
            told["copy"]["error"] = ran(request["copy"], copy_entry)
        told["depths"] = {name: [place["depth"] for place in held] for name, held in places.items()}
        answers.append(told)
    json.dump({"answers": answers}, out)
    out.flush()


if __name__ == "__main__":
    main()
