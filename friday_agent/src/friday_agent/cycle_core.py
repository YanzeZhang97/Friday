"""The host's driver of a learning cycle, first part (framework 0.31.0): its state, its runs, the Proposer and the Actor.

Until framework 0.30.0 the steps a host takes between the sessions of a learning cycle (which run is due, what a role
is handed, how a hand-over is checked and routed) were an operator's script outside the repository, written for one
task and one round and changed while the round ran. The user's decision of 2026-11-26 (PROJECT.md D72): "Bring the
host logic for verification, publication, and version pairing under version control." This module and
:mod:`friday_agent.cycle_curation` and :mod:`friday_agent.cycle_host` are that logic, for any learning task: one
method is one step, none starts another, and which step comes next is the fixed rule
(:func:`friday_agent.learning_cycle.next_step`) on the state kept beside the record of the cycle.

What is registered is read from the registration (a JSON file on the host) and never from here. What stays outside
the repository: the registration and the sealed registration, the starts, the host's evaluations, and the adapter of
the host's simulator behind the scene operations (:class:`friday_agent.learning_cycle.World`), which holds names of
the simulator; its digest and those of the operator's launchers are part of the frozen harness
(:func:`friday_agent.cycle_host.host_record`).

A rehearsal on the CPU runs these same methods on a scratch run root. Two things only are stood in for there, by
the methods a rehearsal overrides: a model session (:meth:`Core.session_run`) and an episode in the simulator (the
operator's batch scripts, :meth:`Core.runs_script`).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import development, learning_cycle, library, shared_round, skill_package, skill_round
from friday_agent.rows import read_rows

CODE_FILES = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
REGISTRATION_FILE = "registration.json"  # the host's record beside a registered package: not part of the package


class Refused(Exception):
    """A step that is not taken, with why. Nothing was changed by the step."""


def package_snapshot(directory: Path | str) -> str:
    """The digest of what a package runs and says, whether it is held by a version of the library or registered for runs.

    Every file by its path and bytes, except the two the host writes itself: its ``registration.json``, and the
    manifest ``package.json``, which a registration rewrites with digests of its own; of the manifest the name of
    the package and the list of its files of code are taken.
    """
    root = Path(directory)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file() and item.name not in (REGISTRATION_FILE, skill_package.PACKAGE_FILE)):
        digest.update(str(path.relative_to(root)).encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    manifest = json.loads((root / skill_package.PACKAGE_FILE).read_text(encoding="utf-8"))
    files = [item["path"] if isinstance(item, Mapping) else item for item in manifest.get("files") or ()]
    digest.update(json.dumps({"name": manifest.get("name"), "files": sorted(files)}, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Core:
    """The places, the registration and the state of one cycle, and the steps up to the Actor's hand-over."""

    def __init__(
        self,
        registration: Path | str,
        *,
        root: Path | str,
        config: Path | str,
        ledger: Path | str,
        tools: Path | str | None = None,
        world: Callable[[Mapping[str, Any]], Any] | None = None,
        campaign_file: Path | str | None = None,
        by: str = "Agent B (operator)",
    ) -> None:
        self.registration = Path(registration)
        self.root, self.config, self.ledger_file = Path(root), Path(config), Path(ledger)
        self.host, self.public, self.dev = self.root / "host_only", self.root / "public", self.root / "host_only" / "dev"
        self.tools = None if tools is None else Path(tools)
        self.world = world
        self.campaign_file = Path(campaign_file) if campaign_file else Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml"
        self.by = by
        registered = self.reg()
        self.tag: str = registered["tag"]
        self.task: str = registered["learning_task"]["name"]
        self.cycle = self.host / registered["cycle_dir"]
        self.library = self.host / registered.get("library_dir", "library")
        self.scenes = self.host / "scenes"

    # ------------------------------------------------------------------------------- places and records
    def reg(self) -> dict[str, Any]:
        return json.loads(self.registration.read_text(encoding="utf-8"))

    def where(self) -> Any:
        from friday_agent.rehearsal import places

        return places(self.root, self.config, self.ledger_file)

    def campaign(self) -> dict[str, Any]:
        from friday_agent.campaign import load_campaign

        return load_campaign(self.campaign_file)

    def ledger(self) -> Any:
        from friday_agent.ledger import UsageLedger

        return UsageLedger.open(self.ledger_file, campaign=self.campaign())

    def log(self) -> learning_cycle.CycleLog:
        return learning_cycle.CycleLog(self.cycle / "cycle.jsonl")

    def load(self) -> dict[str, Any]:
        return json.loads((self.cycle / "state.json").read_text(encoding="utf-8"))

    def save(self, state: Mapping[str, Any]) -> None:
        path = self.cycle / "state.json"
        (self.cycle / "states").mkdir(parents=True, exist_ok=True)
        if path.exists():
            shutil.copyfile(path, self.cycle / "states" / f"state.{time.strftime('%Y%m%d-%H%M%S')}-{len(list((self.cycle / 'states').iterdir())):04d}.json")
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(temporary, path)

    def operations(self) -> learning_cycle.Operations:
        told = self.reg()["scene_operations"]
        return learning_cycle.Operations(**{key: tuple(value) if isinstance(value, list) else value for key, value in told.items()})

    def package_dir(self, label: str) -> Path:
        return self.dev / "packages" / label

    def out_dir(self, session: str) -> Path:
        return self.dev / session / "actor_out"

    def handover(self, session: str) -> dict[str, Any]:
        return json.loads((self.dev / session / "handover.json").read_text(encoding="utf-8"))

    def published_dir(self, state: Mapping[str, Any]) -> Path:
        return self.library / state["published"] / library.PACKAGE_DIR

    def published_label(self, state: Mapping[str, Any]) -> str:
        return state["packages"][state["published"]]

    # ------------------------------------------------------------------------------- commands of the framework (CPU)
    def _module(self, module: str, arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
        """One command of the framework's own command line on this run root, on the CPU."""
        command = [sys.executable, "-B", "-m", module, *arguments]
        return subprocess.run(command, capture_output=True, text=True, env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "GPU": ""})

    def dev_command(self, command: str, *arguments: str) -> subprocess.CompletedProcess[str]:
        places = ["--run-root", str(self.root), "--config-dir", str(self.config), "--ledger", str(self.ledger_file), "--campaign", str(self.campaign_file)]
        return self._module("friday_agent.development", [command, *places, *arguments])

    def transfer_command(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        places = ["--run-root", str(self.root), "--config-dir", str(self.config), "--ledger", str(self.ledger_file), "--campaign", str(self.campaign_file)]
        return self._module("friday_agent.transfer_round", [*places, *arguments])

    # ------------------------------------------------------------------------------- what a run shows
    def completed(self, run: str) -> bool:
        evaluation = json.loads((self.host / run / "evaluation.json").read_text(encoding="utf-8"))
        return bool(evaluation["complete"] if "complete" in evaluation else evaluation["task_success"])

    def primary(self, run: str, task: str) -> dict[str, Any]:
        """The primary outcome registered for the task: host-only, told to no role. ``ok`` is None for a run that is not valid."""
        from friday_agent.handling import primary_outcome

        registered = self.reg()["scoring"]
        summary = json.loads((self.host / run / "summary.json").read_text(encoding="utf-8"))
        scored = json.loads((self.host / run / registered.get("evaluation_file", "handling.v4.json")).read_text(encoding="utf-8"))
        goal = self.completed(run)
        moved = registered["moved_thing"][task]
        if moved is None:
            told = {"goal_at_end": goal, "objects_protected_throughout": bool(scored["clean"]), "primary": bool(goal and scored["clean"])}
        else:
            told = primary_outcome(scored, goal_at_end=goal, moved=moved)
        return {**told, "valid": not summary["invalid_reasons"], "ok": bool(told["primary"]) if not summary["invalid_reasons"] else None}

    def trace(self, run: str, info: Mapping[str, Any]) -> dict[str, Any]:
        """What the public record of a run shows of its skills (:func:`friday_agent.library.skill_trace` and the execution record)."""
        summary = json.loads((self.host / run / "summary.json").read_text(encoding="utf-8"))
        plan = summary["plan"]
        package = self.package_dir(info["package"])
        rows = read_rows(self.public / run, "record")
        own = Path(plan["skill_model"]).parent.parent / "actor_out" / "skill_model.json"
        _text, taken = skill_package.expand_declaration(own.read_text(encoding="utf-8"), package)
        available = sorted(skill_package.shared_entries(package))
        skills = library.skill_trace(rows, available=available, registered=taken["shared"])
        record = skill_package.execution_record(rows, Path(plan["program"]).read_text(encoding="utf-8"), taken["shared"])
        functions: dict[str, int] = {}
        own_functions: set[str] = set()
        for entry in record["executed"]:
            if entry["skill"] in skills:
                for key in ("control_steps", "control_steps_by_package_functions_only"):
                    skills[entry["skill"]][key] = skills[entry["skill"]].get(key, 0) + entry[key]
            for function in entry["functions"]:
                if function["part"].startswith("package/"):
                    functions[function["function"]] = functions.get(function["function"], 0) + function["control_steps"]
                    if not entry["shared_entry"]:
                        own_functions.add(function["function"])
        steps = [row["planner"] for row in rows if row.get("event") == "skill_search" and row["planner"].get("kind") == "step"]
        identity = library.implementations(package)
        return {
            "task": info["task"], "part": info["session"], "skills": skills, "contradicted": any(step.get("judgement") != "as_predicted" for step in steps),
            "completed": self.completed(run), "library_functions": functions, "own_skill_library_functions": sorted(own_functions),
            "implementations": {name: identity[name] for name in available}, "own_skills": list(taken["own"]), "registered": list(taken["shared"]),
        }

    def traces(self, state: Mapping[str, Any], runs: Sequence[str] | None = None) -> dict[str, dict[str, Any]]:
        cache = self.cycle / "traces"
        cache.mkdir(exist_ok=True)
        found = {}
        for run in runs if runs is not None else state["runs"]:
            path = cache / f"{run}.json"
            if not path.exists():
                path.write_text(json.dumps(self.trace(run, state["runs"][run]), indent=1, sort_keys=True), encoding="utf-8")
            found[run] = json.loads(path.read_text(encoding="utf-8"))
        return found

    def measures(self, run: str) -> dict[str, Any]:
        """What a run cost, from its public record (:func:`friday_agent.learning_cycle.run_measures`)."""
        from friday_agent.evidence import evidence_digest

        cache = self.cycle / "measures"
        cache.mkdir(exist_ok=True)
        path = cache / f"{run}.json"
        if not path.exists():
            path.write_text(json.dumps(learning_cycle.run_measures(evidence_digest(self.public / run)), sort_keys=True), encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8"))

    def pairs(self, state: Mapping[str, Any], *, task: str | None = None, sides: tuple[tuple[str, str], tuple[str, str]] | None = None) -> list[dict[str, Any]]:
        """Matched runs of a task side by side: two valid runs from the same registered case, one of each side.

        A side is ``(session, package label)``. Without ``sides``: the part before the last revision and the part
        that runs now, both with the published version. The newest valid run of each side from a case is taken.
        """
        task = task or self.task
        if sides is None:
            # The part before the last revision: of this cycle, or, at its start, the last one the registration names.
            before = state.get("parts_before") or self.reg()["learning_task"].get("parts_before_the_cycle") or []
            if not before or state.get("part") is None:
                return []
            label = self.published_label(state)
            sides = ((before[-1], label), (state["part"], label))
        by_case: dict[tuple[str, str], dict[int, str]] = {}
        for run, info in state["runs"].items():
            if info["task"] != task or not info["valid"] or info.get("cases") is None or info.get("case") is None:
                continue  # a run from no registered case has no match
            for index, side in enumerate(sides):
                if (info["session"], info["package"]) == side:
                    by_case.setdefault((info["cases"], info["case"]), {})[index] = run
        found = []
        for (_cases, case), runs in sorted(by_case.items()):
            if len(runs) == 2:
                pair = learning_cycle.pair_of(self.measures(runs[0]), self.measures(runs[1]))
                found.append({**pair, "start": state["runs"][runs[1]].get("handed_case") or case, "parent": runs[0], "revised": runs[1], "completed": [self.completed(runs[0]), self.completed(runs[1])]})
        return found

    def decisions(self) -> dict[str, dict[str, Any]]:
        """The decisions of Curators about the skills of the tasks' own, by ``task/skill`` (kept with the library)."""
        path = self.library / "considered.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    # ------------------------------------------------------------------------------- the fixed rule
    def tokens_left(self) -> int:
        return self.ledger().remaining_tokens

    def current_runs(self, state: Mapping[str, Any]) -> list[str]:
        """The valid runs on record of the code of the learning task that runs now, with the published version."""
        return [
            run for run, info in state["runs"].items()
            if info["task"] == self.task and info["valid"] and info["session"] == state["part"] and info["package"] == self.published_label(state)
        ]

    def cycle_state(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The state the fixed rule reads, from the record of the cycle and the registration."""
        registered = self.reg()
        limits = registered["limits"]
        told = self.traces(state, [run for run, info in state["runs"].items() if info["valid"]])
        notes = self.out_dir(state["part"]) / "notes.md" if state.get("part") else None
        proposer = learning_cycle.proposer_triggers(
            traces=told, runs_of_current_code=self.current_runs(state), notes=notes.read_text(encoding="utf-8") if notes is not None and notes.is_file() else None,
            second_pass=state["passes"] >= 1, revised_skills=state.get("revised_skills", []), expectations=state.get("expectations") or (),
            questions=[item["question"] for item in state.get("questions") or ()],
        )
        shared = sorted(skill_package.shared_entries(self.published_dir(state)))
        curator = {} if state.get("curation_closed") else learning_cycle.curator_triggers(
            traces=told, revised_since_curation=state["revised_since_curation"], shared=shared, decisions=self.decisions(),
        )
        used = {role: len(sessions) for role, sessions in state["sessions"].items()}
        return {
            "candidate_awaiting_checks": bool(state.get("candidate_awaiting_checks")),
            "verification": state.get("verification"),
            "unseen_runs": list(state["unseen"]),
            "trials_left": limits["development_trials"] - sum(1 for trial in state["trials"].values() if trial["for"].startswith("pass")),
            "passes_left": registered["passes"]["at_most"] - state["passes"],
            "verification_trials_left": limits["verification_trials"] - sum(1 for trial in state["trials"].values() if trial["for"].startswith("check")),
            "adaptations_left": limits["actor_adaptation_sessions"] - state.get("adaptations", 0),
            "sessions_left": {role: limits["sessions"][role] - used.get(role, 0) for role in ("proposer", "actor", "curator")},
            "proposer_stopped": bool(state.get("proposer_stopped")),
            "proposer_triggers": proposer, "curator_triggers": curator,
            "tokens_left": self.tokens_left(), "reserve_tokens": registered["reserve_tokens"],
            "estimates": registered["estimates_tokens"], "later": registered["left_for_later_tokens"],
        }

    def next_step(self, state: Mapping[str, Any] | None = None) -> dict[str, Any]:
        state = self.load() if state is None else state
        if state.get("to_run"):
            return {"step": "runs", "runs": [run["name"] for run in state["to_run"]]}
        if state.get("refusals"):
            return {"step": "stop", "why": ["the host refused a step: " + "; ".join(state["refusals"])]}
        return learning_cycle.next_step(self.cycle_state(state))

    def status(self) -> dict[str, Any]:
        state = self.load()
        told = self.cycle_state(state)
        brief = {key: told[key] for key in ("candidate_awaiting_checks", "verification", "unseen_runs", "trials_left", "passes_left", "verification_trials_left", "adaptations_left", "sessions_left", "proposer_stopped", "tokens_left")}
        brief["proposer_triggers"] = {name: len(value) for name, value in told["proposer_triggers"].items()}
        brief["curator_triggers"] = {name: len(value) for name, value in told["curator_triggers"].items()}
        brief["to_run"] = [run["name"] for run in state.get("to_run") or ()]
        return {"next": self.next_step(state), "state": brief}

    # ------------------------------------------------------------------------------- the catalog, cases and scenes
    def catalog(self, state: Mapping[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
        """The development cases the host can run again, by task: the registered ones and the trials of this cycle.

        The rule of inclusion is the registration's and the same for every task: every development case registered
        for a task whose frozen part is on record. Sealed starts are in no list of the registration.
        """
        found: dict[str, dict[str, dict[str, Any]]] = {}
        for task, listed in self.reg()["cases"].items():
            found[task] = {
                case: {"scene": told["scene"], "cases": told["cases"], "runs": sorted(run for run, info in state["runs"].items() if info["task"] == task and info["case"] == case and info["cases"] == told["cases"] and info["valid"])}
                for case, told in listed.items()
            }
        for neutral, trial in state["trials"].items():
            if trial.get("scene_of_the_trial"):
                found.setdefault(self.task, {})[neutral] = {"scene": trial["words"], "cases": trial["cases"], "runs": sorted(run for run, info in state["runs"].items() if info["task"] == self.task and info["case"] == trial["case"] and info["cases"] == trial["cases"] and info["valid"])}
        return found

    def case_label(self, state: Mapping[str, Any], task: str, case: str) -> str:
        return self.catalog(state)[task][case]["cases"]

    def scene_of(self, state: Mapping[str, Any], task: str, case: str) -> str:
        listed = self.catalog(state).get(task, {})
        return listed[case]["scene"] if case in listed else f"the registered start {case} of the task (kept on the host)"

    def register_cases(self, label: str, situations: Mapping[str, Any], cases: Mapping[str, Any], note: str) -> dict[str, Any]:
        """Register cases under a label of their own (once): the host's file of situations and starts."""
        path = self.cycle / "cases" / f"{label}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"situations": situations, "cases": cases}, indent=1), encoding="utf-8")
        done = self.dev_command("cases", "--plan", self.reg()["learning_task"]["plan"], "--cases", label, "--cases-file", str(path), "--by", self.by, "--note", note)
        if done.returncode != 0:
            raise Refused(f"cases {label}: {done.stdout[-600:]} {done.stderr[-600:]}")
        return json.loads(done.stdout)

    def realise_trials(self, proposal: Mapping[str, Any], *, label: str, purpose: str) -> dict[str, dict[str, Any]]:
        """Set up the scene of each trial of a proposal in the host's simulator (CPU) and tell what the host can stand behind."""
        import numpy as np

        if self.world is None:
            raise Refused("no adapter of the host's simulator was given: the scene of a trial cannot be stood behind")
        world = self.world(self.reg())
        found = {}
        self.scenes.mkdir(exist_ok=True)
        for trial in proposal["trials"]:
            if "case" in trial:
                found[trial["name"]] = {"trial": trial, "refusals": [], "scene": None, "placed": {}, "facts": {}}
                continue
            realised = learning_cycle.realise(world, trial)
            refusals = learning_cycle.feasibility_refusals(trial, realised)
            told = {"trial": trial, "placed": realised["placed"], "facts": realised["facts"], "refusals": refusals, "scene": None}
            if not refusals and trial.get("operations"):
                path = self.scenes / f"{label}-{trial['name']}.npy"
                np.save(path, np.stack([world.state()]), allow_pickle=False)
                os.chmod(path, 0o600)
                told["scene"] = {"file": str(path), "sha256": _sha(path)}
            found[trial["name"]] = told
        (self.cycle / "feasibility").mkdir(exist_ok=True)
        (self.cycle / "feasibility" / f"{label}.json").write_text(json.dumps({"purpose": purpose, "trials": found}, indent=1), encoding="utf-8")
        return found

    @staticmethod
    def scene_words(trial: Mapping[str, Any]) -> str:
        if not trial.get("operations"):
            return "a development start of the benchmark, as it is"
        return "a development start the host set up before the episode: " + json.dumps(trial["operations"], ensure_ascii=False)

    # ------------------------------------------------------------------------------- what a role is handed
    def sealed_words(self) -> list[str]:
        sealed = self.reg().get("sealed")
        return [] if not sealed else list(json.loads((self.host / sealed["file"]).read_text(encoding="utf-8"))["words_no_workspace_may_hold"])

    def task_records(self, state: Mapping[str, Any], *, kinds: Sequence[str] | None = None) -> dict[str, str]:
        """The valid runs of the learning task a role is handed, oldest first, each with one line on its scene and its code."""
        current = (state["part"], self.published_label(state))
        found = {}
        for run, info in state["runs"].items():
            if info["task"] != self.task or not info["valid"] or (kinds is not None and info["kind"] not in kinds):
                continue
            found[run] = info["scene"] + ("; run by the code that runs now" if (info["session"], info["package"]) == current else "; run by code that has since been revised or by another version of the library")
        return found

    def skill_guide_text(self) -> str:
        from friday_agent.isolation.planner import Bounds
        from friday_agent.libero_episode import plans

        told = self.campaign()
        bounds = Bounds.from_mapping(told["skill_search"]["bounds"])
        seed_plan = dataclasses.replace(plans()[self.reg()["learning_task"]["plan"]], **development.episode_limits(told))
        seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(told))
        state = self.load()
        files = tuple(file.path for file in skill_package.load_package(self.package_dir(self.published_label(state))).files)
        return skill_round.skill_guide(bounds, account=True) + shared_round.shared_guide(files) + skill_round.pool_guide(bounds) + (
            skill_round.motion_guide(bounds, seed_plan.search_policy) if seed_plan.search_policy is not None else ""
        )

    def expectations_text(self, state: Mapping[str, Any]) -> str | None:
        """``current/expectations.md``: what the Actor expected of its last revision and what the matched runs show of it."""
        results = state.get("expectations")
        if results is None:
            return None
        lines = ["# What was expected of the last revision", "", "What the session that last revised the code said it expected, and what the matched runs (`pairs.md`) show of it by a fixed rule.", ""]
        for item in results:
            when = "every start" if item["applies"] == "every_start" else f"some starts ({item.get('condition')})"
            lines.append(f"- skill `{item['skill']}`: {item['what']} Expected: `{item['measure']}` {item['direction']}, at {when}. The matched runs: `{item['status']}`" + (f" (starts {', '.join(item['starts'])})." if item["starts"] else "."))
        for item in state.get("questions") or ():
            lines.append(f"- question the session left: {item['question']} (it would change: {item['would_change']})")
        return "\n".join([*lines, ""])

    # ------------------------------------------------------------------------------- the Proposer
    def proposer_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of a Proposer session the fixed rule calls for (CPU). ``corrects``: the session whose proposal was refused."""
        state, registered = self.load(), self.reg()
        told = self.cycle_state(state)
        step = self.next_step(state)
        if step.get("role") != "proposer":
            raise Refused(f"the fixed rule does not call the Proposer now: {step}")
        request = candidate = None
        retained = False
        catalog = self.catalog(state)
        selectable = {self.task: sorted(catalog.get(self.task, {}))}
        if step["trigger"] == "curator_request":
            curation = state["curation"]
            asked = next(item for item in curation["handed"]["checks"] if item["id"] == step["checks"][0])
            retained = bool(curation["retain"])
            # With `retain` the package under check is the published version (framework 0.30.0 built a path from a missing label here).
            request, candidate = learning_cycle.request_of(asked), self.published_dir(state) if retained else self.out_dir(curation["session"]) / "package"
            selectable = {task: sorted(listed) for task, listed in catalog.items()}
        records = self.task_records(state)
        refusals = json.loads((self.cycle / "proposals" / f"{corrects}.refusals.json").read_text(encoding="utf-8")) if corrects else ()
        places = self.where()
        development_starts = registered["starts"]["development"]
        handed = learning_cycle.prepare_proposer(
            workspace=development._workspace(places, session), session_dir=development._session_dir(places, session), session=session,
            language=registered["learning_task"]["language"], requirements=registered["learning_task"]["requirements"], operations=self.operations(),
            current={"skill_model": self.out_dir(state["part"]) / "skill_model.json", "notes": self.out_dir(state["part"]) / "notes.md"},
            library_dir=self.published_dir(state), records={name: self.public / name for name in records}, covered=records,
            feedback={name: self.completed(name) for name in records}, starts={name: self.public / start["look"] for name, start in development_starts.items()},
            trigger=step["trigger"], trials_left=told["verification_trials_left"] if request else told["trials_left"], allowance_tokens=registered["allowances_tokens"]["proposer"],
            refusals=refusals, forbidden=self.sealed_words(), request=request, candidate_dir=candidate,
            questions=[f"{item['question']} (it would change: {item['would_change']})" for item in state.get("questions") or ()],
            cases={task: {case: {"scene": entry["scene"], "runs": entry["runs"]} for case, entry in listed.items()} for task, listed in catalog.items()},
            selectable=selectable, retained=retained, expectations=self.expectations_text(state), pairs=self.pairs(state),
        )
        self.log().add("trigger", chosen_by="rule", evidence=step.get("records") or step.get("checks") or [], role="proposer", trigger=step["trigger"], session=session, corrects=corrects)
        state["sessions"]["proposer"].append(session)
        state["open_session"] = {"role": "proposer", "session": session, "trigger": step["trigger"], "check": (step.get("checks") or [None])[0], "selectable": selectable}
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "files": len(handed["files"]), "bytes": sum(entry["bytes"] for entry in handed["files"]), "records": len(records), "retained": retained}

    def session_run(self, role: str, session: str) -> dict[str, Any]:
        """Run a prepared session of the Proposer or the Curator (a model session: started by the operator after a notice)."""
        registered = self.reg()
        kind = "curator_return" if role == "curator" and self.handover(session)["trigger"] == "verification_results" else role
        led = self.ledger()
        allowance = registered["allowances_tokens"][kind]
        told = learning_cycle.run_role(
            self.where(), self.campaign(), session=session, role=role, ledger=led, estimate_tokens=registered["estimates_tokens"][kind],
            wall_clock_s=registered["wall_clock_s"][role], stop_margin_tokens=max(0, led.remaining_tokens - allowance),
        )
        return {key: told.get(key) for key in ("session", "role", "status", "reasons", "usage", "model_reported", "effort_sent", "reconciled", "handed_over")}

    def proposal_take(self, session: str) -> dict[str, Any]:
        """Read what a Proposer session handed over: the static checks, then the scenes (CPU). Nothing is run."""
        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "proposer":
            raise Refused(f"session {session} is not the open session of the Proposer")
        for_check = opened.get("check")
        told = self.cycle_state(state)
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.PROPOSAL_FILE)
        records = self.task_records(state)
        left = told["verification_trials_left"] if for_check else told["trials_left"]
        refusals = unread or learning_cycle.proposal_refusals(handed, operations=self.operations(), records=list(records), trials_left=left, cases=opened.get("selectable"))
        (self.cycle / "proposals").mkdir(exist_ok=True)
        result: dict[str, Any] = {"session": session, "for_check": for_check, "decision": None if handed is None else handed.get("decision"), "refusals": refusals}

        def refuse(texts: Sequence[str], **more: Any) -> dict[str, Any]:
            (self.cycle / "proposals" / f"{session}.refusals.json").write_text(json.dumps(list(texts), indent=1), encoding="utf-8")
            self.log().add("proposal_refused", chosen_by="host", session=session, refusals=list(texts), **more)
            state["open_session"] = None
            state["last_refused"] = {"role": "proposer", "session": session}
            self.save(state)
            return result

        if refusals:
            return refuse(refusals)
        (self.cycle / "proposals" / f"{session}.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
        if handed["decision"] == "stop":
            self.log().add("proposal_accepted", chosen_by=f"proposer:{session}", evidence=handed["evidence"], decision="stop", question=handed["question"], reason=handed["reason"], for_check=for_check)
            if for_check:
                state["verification"]["to_design"].remove(for_check)
                state["verification"]["unreturned"].append(for_check)
                state["curation"]["results"][for_check].update(status="not_run", why_not="the Proposer found no trial it may ask for that would tell the explanations apart: " + handed["reason"])
                state["curation"]["proposals"][for_check] = handed
                self.log().add("check_unresolved", chosen_by=f"proposer:{session}", check=for_check, why=handed["reason"])
            else:
                state["proposer_stopped"] = True
            state["open_session"] = None
            self.save(state)
            return result
        label = f"{self.tag}-{session}"
        realised = self.realise_trials(handed, label=label, purpose=f"check {for_check}" if for_check else f"pass {state['passes'] + 1}")
        feasible = [trial for trial in handed["trials"] if not realised[trial["name"]]["refusals"]]
        refused = {name: told_["refusals"] for name, told_ in realised.items() if told_["refusals"]}
        result["scene_refusals"] = refused
        if not feasible:
            return refuse([text for texts in refused.values() for text in texts], why="the host can stand behind the scene of none of its trials")
        prefix = "v" if for_check else "d"
        names = learning_cycle.neutral_names(feasible, taken=[name for name in state["trials"] if name.startswith(prefix)], prefix=prefix)
        development_starts = registered["starts"]["development"]
        catalog = self.catalog(state)
        situations, cases = {}, {}
        for trial in feasible:
            neutral, scene = names[trial["name"]], realised[trial["name"]]["scene"]
            entry: dict[str, Any] = {"proposer": session, "name": trial["name"], "kind": trial["kind"], "for": f"check:{for_check}" if for_check else f"pass-{state['passes'] + 1}"}
            if "case" in trial:
                listed = catalog[trial["case"]["task"]][trial["case"]["case"]]
                entry.update(task=trial["case"]["task"], cases=listed["cases"], case=trial["case"]["case"], words=listed["scene"], scene=None, scene_of_the_trial=False, start=None, operations=[])
            else:
                situations[neutral] = {"variation": self.scene_words(trial), "intent": f"a trial of the learning cycle {self.tag}, chosen by the Proposer (session {session})", "scene": None if scene is None else scene["file"]}
                cases[neutral] = {"situation": neutral, "seed": 1 if scene is not None else development_starts[trial["start"]]["native_seed"], "group": "development"}
                entry.update(task=self.task, cases=label, case=neutral, words=self.scene_words(trial), scene=scene, scene_of_the_trial=True, start=trial["start"], operations=trial.get("operations") or [])
            state["trials"][neutral] = entry
        if cases:
            self.register_cases(label, situations, cases, f"the learning cycle {self.tag}: the trials of the Proposer's session {session}, set up by the host from its proposal ({self.cycle.name}/feasibility/{label}.json)")
        self.log().add("proposal_accepted", chosen_by=f"proposer:{session}", evidence=handed["evidence"], decision="trial", question=handed["question"], for_check=for_check,
                       trials={trial["name"]: names[trial["name"]] for trial in feasible}, kinds={names[trial["name"]]: trial["kind"] for trial in feasible},
                       from_the_catalog={names[trial["name"]]: trial["case"] for trial in feasible if "case" in trial})
        for name, texts in refused.items():
            self.log().add("trial_refused", chosen_by="host", session=session, trial=name, refusals=texts)
        if for_check:
            state["verification"]["to_design"].remove(for_check)
            state["curation"]["proposals"][for_check] = handed
            state["curation"]["results"][for_check].update(
                status="designed",
                trials=[{**state["trials"][names[trial["name"]]], "name": names[trial["name"]]} for trial in feasible]
                + [{"name": "-", "kind": trial["kind"], "start": trial.get("start"), "operations": trial.get("operations") or [], "refused": refused[trial["name"]]} for trial in handed["trials"] if trial["name"] in refused],
            )
            state["verification"]["to_run"].append(for_check)
        else:
            state["passes"] += 1
            state["pass_trials"] = sorted(names.values())
            state["to_run"] = [self.run_item(state, f"{self.tag}-{neutral}-{state['part']}", task=self.task, session=state["part"], cases=state["trials"][neutral]["cases"], case=state["trials"][neutral]["case"], kind="trial", handed_case=neutral) for neutral in sorted(names.values())]
        state["open_session"] = None
        state.pop("last_refused", None)
        self.save(state)
        result["trials"] = names
        return result

    # ------------------------------------------------------------------------------- runs
    @staticmethod
    def run_item(state: Mapping[str, Any], name: str, **told: Any) -> dict[str, Any]:
        return {"name": name, "how": "episode", "attempt": 1, **told}

    def runs_script(self, name: str, lines: Sequence[str]) -> str:
        """Write the operator's script of a batch of runs (one at a time; each scored on the host side afterwards)."""
        if self.tools is None:
            raise Refused("no directory of the operator's launchers was given: a batch of runs cannot be written")
        registered = self.reg()
        path = self.cycle / "batches" / f"{name}.sh"
        path.parent.mkdir(exist_ok=True)
        body = "\n".join(lines)
        score = registered.get("score_script", "score20.sh")
        path.write_text(f"""#!/bin/bash
# Operator's batch {name} of the learning cycle {self.tag} (written by friday_agent.cycle_core, framework {friday_agent.FRAMEWORK_VERSION}).
# One run at a time; a run on record is skipped; it stops when a service does not answer or a run leaves no record.
# GPU=<index> for the rendering device. Not edited while it runs.
T={self.tools}
R={self.root}
ports() {{ for port in 8114 8116 8118; do if ! (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null; then echo "$(date '+%T') stopped: nothing answers on port $port"; exit 3; fi; done; }}
one() {{  # one NAME SESSION PLAN CASES CASE     a development episode of a session's hand-over
  if [ -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') skip $1: it is on record"; return; fi
  ports; echo "$(date '+%T') start $1 (session $2, $5)"
  "$T/dev.sh" episode --session "$2" --plan "$3" --cases "$4" --case "$5" --name "$1" --ordering guided --launch > "$T/episode-$1.out" 2>&1
  echo "$(date '+%T') end $1 exit $?"
  if [ ! -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') stopped: $1 left no record; see episode-$1.out"; exit 3; fi
  "$T/{score}" "$1"
}}
check() {{  # check NAME LABEL PLAN CASES CASE     a check of a frozen bundle
  if [ -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') skip $1: it is on record"; return; fi
  ports; echo "$(date '+%T') start $1 ($2, $5)"
  "$T/dev.sh" check --plan "$3" --cases "$4" --case "$5" --name "$1" --label "$2" --ordering guided --launch > "$T/check-$1.out" 2>&1
  echo "$(date '+%T') end $1 exit $?"
  if [ ! -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') stopped: $1 left no record; see check-$1.out"; exit 3; fi
  "$T/{score}" "$1"
}}
{body}
echo "$(date '+%T') {name} done"
""", encoding="utf-8")
        os.chmod(path, 0o700)
        return str(path)

    def batch(self, name: str) -> dict[str, Any]:
        """Write the script of the runs that are due (``to_run`` of the state)."""
        state, registered = self.load(), self.reg()
        lines = []
        for run in state["to_run"]:
            plan = registered["plans"][run["task"]]
            lines.append(f'one {run["name"]} {run["session"]} {plan} {run["cases"]} {run["case"]}' if run["how"] == "episode" else f'check {run["name"]} {run["label"]} {plan} {run["cases"]} {run["case"]}')
        return {"script": self.runs_script(name, lines), "runs": [run["name"] for run in state["to_run"]]}

    def runs_take(self) -> dict[str, Any]:
        """Enter the runs that are on record into the record of the cycle (CPU).

        Framework 0.31.0. Before anything of a run is used, the bundle it ran is compared with the bundle its arm
        was frozen with (``expected_bundle_hash``): a run of another bundle is refused and counts for nothing. A run
        that is not valid is made once more under a name of its own, as registered (``retry``); when that one is
        not valid either, the result it was to give is recorded as not valid.
        """
        state, registered = self.load(), self.reg()
        again = int((registered.get("retry") or {}).get("invalid_runs", 1))
        evaluation = registered["scoring"].get("evaluation_file", "handling.v4.json")
        log = self.log()
        taken, left = [], []
        for run in state["to_run"]:
            name, task = run["name"], run["task"]
            if not (self.host / name / "summary.json").is_file() or not (self.host / name / evaluation).is_file():
                left.append(run)
                continue
            summary = json.loads((self.host / name / "summary.json").read_text(encoding="utf-8"))
            valid = not summary["invalid_reasons"]
            expected = run.get("expected_bundle_hash")
            if expected is not None:
                same = summary.get("bundle_hash") == expected
                log.add("digest_checked", chosen_by="host", evidence=[name], run=name, session=run["session"], ok=same, expected=expected[:16], found=str(summary.get("bundle_hash"))[:16])
                if not same:
                    state.setdefault("refusals", []).append(f"run {name} ran another bundle than the one its arm was frozen with: it is not scored and counts for nothing")
                    valid = False
            package = self.handover(run["session"])["package"]["label"]
            handed_case = run.get("handed_case")
            scene = state["trials"][handed_case]["words"] if handed_case in state["trials"] else self.scene_of(state, task, run["case"])
            info = {"task": task, "session": run["session"], "package": package, "cases": run["cases"], "case": run["case"], "kind": run["kind"], "scene": scene,
                    "valid": valid, "attempt": run["attempt"], "slot": run.get("slot"), "handed_case": run.get("handed_case")}
            info["handed_as"] = (run.get("handed_case") or run["case"]) if run["kind"] == "trial" else f'{run.get("handed_case") or run["case"]}-{run["session"]}'
            state["runs"][name] = info
            taken.append(name)
            if not valid:
                reasons = list(summary["invalid_reasons"]) or ["another bundle than the frozen one"]
                log.add("run_not_valid", chosen_by="host", evidence=[name], run=name, kind=run["kind"], attempt=run["attempt"], reasons=reasons)
                retried = bool(summary["invalid_reasons"]) and run["attempt"] <= again
                if run["kind"] == "check":
                    why = "the run was not valid and is made once more; nothing of it is read" if retried else "the run made again was not valid either; nothing of it is read" if run["attempt"] > 1 else "the run was not valid; nothing of it is read"
                    state["curation"]["results"][run["check"]].setdefault("runs", []).append({"name": name, "task": task, "case": run["case"], "scene": info["scene"], "version": run["version"], "valid": False, "why_not_valid": why})
                if retried:
                    retry = {**run, "name": f"{name}-r{run['attempt'] + 1}", "attempt": run["attempt"] + 1, "retry_of": name}
                    left.append(retry)
                    log.add("run_again", chosen_by="rule", evidence=[name], run=retry["name"], of=name, why="a run that is not valid is made once more, as registered")
                continue
            if run["kind"] == "trial":
                trial = state["trials"][run["handed_case"]]
                log.add("trial_run", chosen_by=f"proposer:{trial['proposer']}", evidence=[f"proposal of session {trial['proposer']}"], trial=trial["name"], handed_on_as=run["handed_case"], run=name, valid=True, kind=trial["kind"])
                state["unseen"].append(name)
            elif run["kind"] == "test":
                log.add("revision_test_run", chosen_by="rule", evidence=[f"hand-over of session {run['session']}"], run=name, case=run["case"], valid=True)
                state.setdefault("tests_unseen", []).append(name)
            elif run["kind"] == "check":
                log.add("check_run", chosen_by=run["chosen_by"], evidence=[f"check {run['check']}"], check=run["check"], run=name, version=run["version"], case=run["case"], task=task, valid=True)
                state["curation"]["results"][run["check"]].setdefault("runs", []).append(self.check_run_told(state, name, run["check"], version=run["version"]))
            elif run["kind"] == "baseline":
                log.add("host_input", chosen_by="host", what="a run of the code that runs now from a development start as it is, registered before the cycle", run=name, case=run["case"], valid=True)
            elif run["kind"] == "publication":
                log.add("publication_run", chosen_by="rule", run=name, version=run["version"], case=run["case"], task=task, valid=True, slot=run.get("slot"))
        state["to_run"] = left
        if not left:
            self.after_runs(state)
        self.save(state)
        return {"taken": taken, "left": [run["name"] for run in left], "completed": {name: self.completed(name) for name in taken if state["runs"][name]["valid"]}, "refusals": state.get("refusals", [])}

    def check_run_told(self, state: Mapping[str, Any], name: str, check: str, *, version: str) -> dict[str, Any]:
        """What the public record of one run of a check shows of the skill under test: what is returned to the Curator."""
        info = state["runs"][name]
        told = self.traces(state, [name])[name]
        skill = told["skills"].get(state["curation"]["results"][check]["skill"]) or {}
        return {"name": name, "task": info["task"], "case": info["case"], "scene": info["scene"], "version": version, "valid": True, "completed": told["completed"],
                "contradicted": told["contradicted"], "skill": {key: skill.get(key, 0) for key in ("selected", "executed", "verified")}}

    def after_runs(self, state: dict[str, Any]) -> None:
        """What follows when no run is due any more: the checks that were run are ready to return, the expectations of a revision are read."""
        verification = state.get("verification")
        if verification and verification.get("to_run"):
            for name in verification["to_run"]:
                state["curation"]["results"][name]["status"] = "run"
            verification["unreturned"] += verification["to_run"]
            verification["to_run"] = []
        handed = state.get("expectations_handed")
        if handed is not None and state.get("tests_unseen"):
            pairs = self.pairs(state)
            state["expectations"] = learning_cycle.expectation_results(handed, pairs)
            state["questions"] = list(handed.get("questions") or ())
            state["expectations_handed"] = None
            self.log().add("expectations_read", chosen_by="rule", evidence=[pair["revised"] for pair in pairs], results=[{key: item[key] for key in ("skill", "measure", "direction", "applies", "status")} for item in state["expectations"]],
                           pairs=[{key: pair[key] for key in ("start", "parent", "revised", "same_execution", "differs")} for pair in pairs])

    # ------------------------------------------------------------------------------- the Actor
    def proposal_texts(self, state: Mapping[str, Any]) -> list[str]:
        words: list[str] = []
        for path in sorted((self.cycle / "proposals").glob("*.json")) if (self.cycle / "proposals").is_dir() else ():
            if not path.name.endswith(".refusals.json"):
                words += learning_cycle.proposal_words(json.loads(path.read_text(encoding="utf-8")))
        return words

    def actor_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of an Actor session the fixed rule calls for: a revision of its part, or an adaptation to a candidate (CPU)."""
        state, registered = self.load(), self.reg()
        step = self.next_step(state)
        if step.get("role") != "actor":
            raise Refused(f"the fixed rule does not call the Actor now: {step}")
        adaptation = step["trigger"] == "adaptation_to_a_candidate"
        task = registered["learning_task"]
        looks = {name: start["look"] for name, start in registered["starts"]["development"].items()}
        text = None
        if adaptation:
            label = state["curation"]["package"]
            of_the_part = [run for run, info in state["runs"].items() if info["task"] == self.task and info["session"] == state["part"] and info["valid"] and info["package"] == self.published_label(state)]
            # The trials and tests of this cycle; when the part has none (an adaptation without a pass before it), its runs on record.
            handed_runs = [run for run in of_the_part if state["runs"][run]["kind"] in ("trial", "test")] or of_the_part
            (self.cycle / "curation").mkdir(exist_ok=True)
            text = self.cycle / "curation" / f"{session}.adaptation.txt"
            text.write_text(next(item["what"] for item in state["curation"]["handed"]["adaptations"] if item["task"] == self.task), encoding="utf-8")
            runs_next = len(registered["revision_tests"]["plain_starts"]) + len(state.get("pass_trials") or [])
        else:
            label = self.published_label(state)
            earlier = [run for run, info in state["runs"].items() if info["task"] == self.task and info["valid"] and info["session"] == state["part"] and info["kind"] in ("history", "baseline") and run not in state.get("handed_to_actor", [])]
            handed_runs = earlier + list(state["unseen"]) + list(state.get("tests_unseen") or [])
            runs_next = len(state.get("pass_trials") or []) + len(registered["revision_tests"]["plain_starts"])
        names = {run: state["runs"][run]["handed_as"] for run in handed_runs}
        harness = int(registered.get("actor_harness", 3))
        command = [
            "--method", "friday", "--session", session, "--plan", task["plan"], "--observation", looks[sorted(looks)[0]], "--runs", str(runs_next),
            "--allowance-tokens", str(registered["allowances_tokens"]["actor"]), "--repair-sessions", "1", "--package", label, "--examples-session", registered["examples_session"],
            "--previous-session", state["part"], "--actor-harness", str(harness), "--development", "--constructed-starts",
        ]
        if harness >= 3:
            (self.cycle / "pairs").mkdir(exist_ok=True)
            pairs_file = self.cycle / "pairs" / f"{session}.md"
            pairs_file.write_text(learning_cycle.pairs_text(self.pairs(state)), encoding="utf-8")
            command += ["--expectations", "--pairs", str(pairs_file)]
        if label != state["packages"]["L0"]:
            command += ["--package-of-examples", state["packages"]["L0"]]
        for name, record in sorted(looks.items()):
            command += ["--look", f"{name}:{record}"]
        for run in handed_runs:
            command += ["--earlier-run", f"{names[run]}:{run}:{'completed' if self.completed(run) else 'not'}"]
        if adaptation:
            command += ["--adaptation", str(text)]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        self.stop_on_leaks(session, [*self.proposal_texts(state), *self.sealed_words()], who="the Actor")
        self.log().add("trigger", chosen_by="rule", evidence=handed_runs, role="actor", trigger=step["trigger"], session=session, corrects=corrects, package=label, actor_harness=harness)
        state["sessions"]["actor"].append(session)
        state["handed_to_actor"] = sorted({*state.get("handed_to_actor", []), *handed_runs})
        if adaptation:
            state["adaptations"] = state.get("adaptations", 0) + (0 if corrects else 1)
        state["open_session"] = {"role": "actor", "session": session, "trigger": step["trigger"], "handed_runs": handed_runs, "package": label, "harness": harness}
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "package": label, "handed_runs": names, "prepared": done.stdout[done.stdout.find("{"):][:600]}

    def stop_on_leaks(self, session: str, forbidden: Sequence[str], *, who: str, outside: Sequence[str] = (), allowed_below: str = "package/") -> None:
        """Scan the workspace of a prepared session; on a hit remove it and what the host recorded of it, and refuse.

        ``forbidden`` may be in no file; ``outside`` may be in no file except those below ``allowed_below`` (the
        released package may cite the names of the records its claims rest on; no record itself is in a workspace).
        """
        workspace = development._workspace(self.where(), session)
        found = learning_cycle.leaks(workspace, forbidden)
        found += [hit for hit in learning_cycle.leaks(workspace, outside) if not hit.startswith(allowed_below)]
        if found:
            shutil.rmtree(workspace)
            shutil.rmtree(self.dev / session, ignore_errors=True)
            self.log().add("launch_refused", chosen_by="host", session=session, why=f"the workspace of {who} would hold what it may not", found=found[:20])
            raise Refused(f"the workspace of {who} would hold what it may not; it was removed and no session is started: " + "; ".join(found[:8]))

    def declared(self, session: str) -> dict[str, Any]:
        model = json.loads((self.out_dir(session) / "skill_model.json").read_text(encoding="utf-8"))
        return {str(entry.get("name") or entry.get(skill_package.SHARED)): entry for entry in model.get("skills", [])}

    def hand_over_check(self, session: str, plan: str) -> list[str]:
        done = self.dev_command("hand-over-check", "--session", session, "--plan", plan)
        try:
            checked = json.loads(done.stdout)
        except ValueError:
            raise Refused(f"the static check did not answer: {done.stdout[-600:]} {done.stderr[-800:]}") from None
        return list(checked.get("refusals") or checked.get("notes") or []) if checked.get("refused") else list(checked.get("refusals", []))

    def actor_take(self, session: str) -> dict[str, Any]:
        """Read what an Actor session handed over: the static checks (CPU). Nothing is run."""
        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "actor":
            raise Refused(f"session {session} is not the open session of the Actor")
        refusals = self.hand_over_check(session, registered["learning_task"]["plan"])
        part_out, out = self.out_dir(state["part"]), self.out_dir(session)
        changed = sorted(path.name for path in out.iterdir() if path.is_file() and (not (part_out / path.name).is_file() or path.read_bytes() != (part_out / path.name).read_bytes()))
        adaptation = opened["trigger"] == "adaptation_to_a_candidate"
        runs_changed = any(name in changed for name in CODE_FILES)
        revised: list[str] = []
        handed_expectations = None
        if not refusals:
            before, after = self.declared(state["part"]), self.declared(session)
            revised = sorted(name for name in after if before.get(name) != after[name])
            if "program.py" in changed and not revised:
                revised = sorted(name for name, entry in after.items() if skill_package.SHARED not in entry)
            if opened.get("harness", 1) >= 3 and not adaptation:
                handed_expectations, unread = learning_cycle.read_hand_over(out, learning_cycle.EXPECTATIONS_FILE)
                refusals = unread or learning_cycle.expectation_refusals(handed_expectations, revised_skills=revised if runs_changed else [])
        if refusals:
            (self.cycle / "hand-overs").mkdir(exist_ok=True)
            (self.cycle / "hand-overs" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("hand_over_refused", chosen_by="host", session=session, role="actor", refusals=refusals)
            state["open_session"] = None
            state["last_refused"] = {"role": "actor", "session": session, "trigger": opened["trigger"]}
            self.save(state)
            return {"session": session, "refusals": refusals, "changed": changed}
        if adaptation:
            state["curation"]["adapted"] = {self.task: session}
            state["verification"]["adaptations"] = []
            self.log().add("adaptation_hand_over", chosen_by=f"actor:{session}", evidence=opened["handed_runs"], changed=changed, package=opened["package"], declaration_changed=revised)
            # Framework 0.31.0: when nothing else of the Curator's loop is open, the adapted candidate goes to the publication
            # rule (0.30.0 left it there, and the fixed rule went on to its ordinary triggers).
            self.close_verification_if_done(state)
        elif not runs_changed:
            # Nothing that runs was changed: the part that runs now stays the part that runs now, and no run tests a revision.
            self.log().add("actor_hand_over", chosen_by=f"actor:{session}", evidence=opened["handed_runs"], changed=changed, declaration_changed=[], what="the Actor left the code that runs as it is")
            state["unseen"], state["tests_unseen"], state["revised_skills"] = [], [], []
            state["questions"] = list((handed_expectations or {}).get("questions") or ())
            state["expectations"] = None
            state.setdefault("actor_left_as_is", []).append(session)
        else:
            self.log().add("actor_hand_over", chosen_by=f"actor:{session}", evidence=opened["handed_runs"], changed=changed, declaration_changed=revised, expectations=None if handed_expectations is None else len(handed_expectations["expectations"]))
            state["parts_before"].append(state["part"])
            state["part"] = session
            state["revised_skills"] = revised
            state["revised_since_curation"] = sorted({*state["revised_since_curation"], self.task})
            state["unseen"], state["tests_unseen"] = [], []
            state["expectations"], state["questions"], state["expectations_handed"] = None, [], handed_expectations
            tests = [(case, state["trials"][case]["cases"], state["trials"][case]["case"]) for case in state.get("pass_trials") or () if state["trials"][case]["task"] == self.task]
            tests += [(case, registered["cases"][self.task][case]["cases"], case) for case in registered["revision_tests"]["plain_starts"]]
            state["to_run"] = [self.run_item(state, f"{self.tag}-{handed}-{session}", task=self.task, session=session, cases=cases, case=case, kind="test", handed_case=handed) for handed, cases, case in tests]
            # The same starts by the code before the revision, where no valid run of it is on record: the other side of each pair.
            parent = state["parts_before"][-1]
            for handed, cases, case in tests:
                if not any(info["valid"] and (info["session"], info["cases"], info["case"]) == (parent, cases, case) for info in state["runs"].values()):
                    state["to_run"].append(self.run_item(state, f"{self.tag}-{handed}-{parent}", task=self.task, session=parent, cases=cases, case=case, kind="baseline", handed_case=handed))
        state["open_session"] = None
        state.pop("last_refused", None)
        self.save(state)
        return {"session": session, "refusals": [], "changed": changed, "declaration_changed": revised, "to_run": [run["name"] for run in state.get("to_run") or ()]}

    @staticmethod
    def close_verification_if_done(state: dict[str, Any]) -> None:
        verification = state.get("verification")
        if verification is not None and not any(verification.get(key) for key in ("adaptations", "to_run", "to_design", "unreturned")):
            state["verification"] = None
            state["candidate_awaiting_checks"] = True
