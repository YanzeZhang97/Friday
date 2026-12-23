"""The part of :mod:`friday_one.plan_replay` that runs inside the sandbox: it is started there as a text of its own.

It loads a composed program as the program worker does (the restricted executor, the planner as the entry point) and
gives the entry another body: for each state it is handed it makes one search with the planner the episode has, on the
facts of the state and with what the episode's planner had kept from the steps before it, and executes nothing. A tool
the program asks for is refused and noted. The program is loaded anew for each state, so what one search leaves in the
module is not there for the next.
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

    class Search(planner.Planner):
        """The planner, noting what each generator read and returned and what asked for a tool."""

        def __init__(self, *args, assume=False, **kwargs):
            super().__init__(*args, **kwargs)
            self.assume = assume  # whether a generator is told the hypothetical steps before it as executed ones
            self.calls, self.steps, self.asked, self.last_reads = [], {}, [], []

        def _read(self, phase, function, facts, *arguments):
            before = len(asked)
            value, reads, error = super()._read(phase, function, facts, *arguments)
            self.last_reads = [read["fact"] for read in reads]
            if len(asked) > before:
                self.asked.append({"tools": sorted(set(asked[before:])), "answered": error is None})
            return value, reads, error

        def _predicted(self, skill, facts, binding, step):
            own = planner._given(skill, binding)  # as the planner's own history holds it
            self.steps[step] = {"skill": skill.name, "key": planner.key_of(skill.name, own), "binding": own, "execution": "done", "reason": None,
                                "judgement": "as_predicted"}
            return super()._predicted(skill, facts, binding, step)

        def _candidates(self, skill, facts, limit, after=()):
            before, made, kept = len(asked), self.counters["generator_calls"], self.history
            if self.assume:
                self._generated.clear()
                self.history = [*kept, *[self.steps[step] for step in after]]
            try:
                found, error = super()._candidates(skill, facts, limit, after)
            finally:
                self.history = kept
            if self.counters["generator_calls"] > made:
                self.calls.append({"skill": skill.name, "depth": len(after) + 1, "returned": len(found), "reads": self.last_reads, "error": error,
                                   "tools": sorted(set(asked[before:]))})
            return found, error

    def searched(model, options, state, assume=False):
        rows = []
        made = Search(model, options, note=rows.append, assume=assume)
        skills = {skill.name: skill for skill in made.model.skills}  # a history made from a run's rows has the bindings as recorded
        made.history = [{**item, "binding": planner._given(skills[item["skill"]], item["binding"])} if item.get("skill") in skills and item.get("binding") else item
                        for item in state.get("history") or ()]
        remember(made, state["memory"])  # noqa: F821 - of `friday_one/replay_memory.py`, whose text stands before this one
        facts = planner.Facts({name: {"value": told["value"], "source": "observed", "evidence": str(told.get("evidence") or ""), "by": None, "observation": 0}
                               for name, told in state["facts"].items() if told.get("value") is not None})
        status, evidence, _resting, reads = made._goal(facts)
        chosen, _named = made.search(facts)
        return {"rows": rows, "calls": made.calls, "asked": made.asked, "goal": {"status": status, "evidence": evidence, "reads": reads},
                "chosen": None if chosen is None else [{"skill": step["skill"], "key": step["key"]} for step in chosen.steps]}

    def entry_for(state, told):
        def entry(model, options):
            told["search"] = searched(model, options, state)
            if told["search"]["chosen"] is None:
                told["assuming_history"] = searched(model, options, state, assume=True)["chosen"]
                bounds = dict(options["bounds"])
                bounds.update(max_depth=bounds["max_depth"] + int(request["deeper"]), max_expansions=bounds["max_expansions"] * int(request["wider"]))
                told["beyond_bounds"] = searched(model, {**options, "bounds": bounds}, state)["chosen"]
            return True

        return entry

    def refused(name):
        def tool(*_args, **_kwargs):
            asked.append(name)
            raise planner.ToolRefused(f"{name}: no tool is available in a replay of a search")

        return tool

    answers = []
    for state in request["states"]:
        told = {}
        registry = ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, *planner.FRIDAY_TOOLS, planner.ENTRY_POINT))
        for name, layer, capability in request["tools"]:
            registry.add(name, refused(name), layer=layer, capability=capability, public=True)
        registry.add(planner.ENTRY_POINT, entry_for(state, told), layer="friday", capability="planning", public=True)
        outcome = loading.Executor(registry).execute_program(request["source"])
        error = None if outcome.ok else str(outcome.error.message if outcome.error is not None else "no result")[:400]
        answers.append({"state": state["name"], "error": error, **told})
    json.dump({"answers": answers}, out)
    out.flush()


if __name__ == "__main__":
    main()
