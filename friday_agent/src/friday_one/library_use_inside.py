"""The part of :mod:`friday_one.library_use` that runs inside the sandbox: it is started there as a text of its own.

It loads a composed program as the program worker does (the restricted executor, the planner as the entry point). Its
declaration holds only skills of the library the program did not take. On the facts of each state it is handed it asks
each skill's generator for its bindings and reads the conditions for each: what the planner does at the first step of a
search. Nothing is searched further, nothing is executed, and a tool a function asks for is refused and noted. The
program is loaded anew for each state.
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

    class First(planner.Planner):
        """The planner, noting which facts a function asked for that no observation holds."""

        absent: set = set()

        def _read(self, phase, function, facts, *arguments):
            value, reads, error = super()._read(phase, function, facts, *arguments)
            self.absent |= {read["fact"] for read in reads if read["source"] == "unknown"}
            return value, reads, error

    def reading(model, options, state):
        made = First(model, options, note=lambda _row: None)
        made.history = [dict(item) for item in state["history"]]
        facts = planner.Facts({name: {"value": told["value"], "source": "observed", "evidence": str(told.get("evidence") or ""), "by": None, "observation": 0}
                               for name, told in state["facts"].items() if told.get("value") is not None})
        told = {}
        for skill in made.model.skills:
            made.absent, before = set(), len(asked)
            found, error = made._candidates(skill, facts, made.bounds.max_candidates)
            bindings = []
            for item in found:
                rows, _factor, excluded = made._conditions(skill, facts, item["binding"])
                bindings.append({"excluded_by": excluded, "unknown": [row["name"] for row in rows if row["status"] not in ("holds", "fails")]})
            told[skill.name] = {"bindings": bindings, "error": error, "absent": sorted(made.absent), "asked_a_tool": len(asked) > before}
        return told

    def refused(name):
        def tool(*_args, **_kwargs):
            asked.append(name)
            raise planner.ToolRefused(f"{name}: no tool is available in a reading of the library")

        return tool

    answers = []
    for state in request["states"]:
        told = {}

        def entry(model, options, state=state, told=told):
            told.update(reading(model, options, state))
            return True

        registry = ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, *planner.FRIDAY_TOOLS, planner.ENTRY_POINT))
        for name in request["tools"]:
            registry.add(name, refused(name), layer="public", capability="public", public=True)
        registry.add(planner.ENTRY_POINT, entry, layer="friday", capability="planning", public=True)
        outcome = loading.Executor(registry).execute_program(request["source"])
        answers.append({"state": state["name"], "error": None if outcome.ok else str(outcome.error.message if outcome.error is not None else "no result")[:400], "skills": told})
    json.dump({"answers": answers}, out)
    out.flush()


if __name__ == "__main__":
    main()
