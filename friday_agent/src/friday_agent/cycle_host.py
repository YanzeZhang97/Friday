"""The host's driver of a learning cycle, third part (framework 0.31.0): opening a cycle, the frozen harness, retention and the downstream arms.

See :mod:`friday_agent.cycle_core` and :mod:`friday_agent.cycle_curation`. This part holds

- the **opening** of a cycle from its registration (the first state, the first lines of the record) and the
  preparation of a learning task that has no part yet (one new-task session of the Actor with the published library);
- the **record of the host's own logic** (:func:`host_record`): the digests of this driver, of the framework it runs
  with, of the operator's launchers and of the adapter of the simulator. It is registered with the harness, and a step
  that changes anything is refused when the digest is no longer the registered one (or one an addendum names);
- **source-task retention**: the code before the cycle and the code after it, each an arm that is frozen and checked
  (:meth:`friday_agent.cycle_curation.Curation.arm`), so that "after" is the part that runs now with the version
  published now, whichever of the two the cycle changed;
- the **downstream arms** (the same Actor preparing a sealed task with different packages): a workspace that holds
  what it may not is removed and nothing is launched.

    python -m friday_agent.cycle_host --registration FILE --run-root DIR --config-dir DIR --ledger FILE [--tools DIR] [--world FILE] STEP [ARGUMENT ...]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import development, learning_cycle, library
from friday_agent.cycle_core import Refused
from friday_agent.cycle_curation import Curation

READ_ONLY = ("status", "next_step", "host_check", "read", "compare", "host_record_now")


def host_record(*, scripts: Sequence[Path | str] = (), world: Path | str | None = None) -> dict[str, Any]:
    """The digests of the host's own logic: every source file of the framework, the operator's launchers, the simulator's adapter."""
    package = Path(friday_agent.__file__).resolve().parent
    sources = {str(path.relative_to(package)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(package.rglob("*.py"))}
    tree = hashlib.sha256(json.dumps(sources, sort_keys=True).encode("utf-8")).hexdigest()
    told = {
        "framework_version": friday_agent.FRAMEWORK_VERSION,
        "framework_sources_sha256": tree,
        "driver": {name: sources[name] for name in ("cycle_core.py", "cycle_curation.py", "cycle_host.py", "learning_cycle.py", "library.py")},
        "scripts": {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in scripts},
        "simulator_adapter": None if world is None else {"file": str(world), "sha256": hashlib.sha256(Path(world).read_bytes()).hexdigest()},
    }
    return {**told, "sha256": hashlib.sha256(json.dumps(told, sort_keys=True).encode("utf-8")).hexdigest()}


def world_from_file(path: Path | str) -> Callable[[Mapping[str, Any]], Any]:
    """The adapter of the host's simulator, kept on the host: a file that defines ``SceneWorld(starts)``."""
    def make(registered: Mapping[str, Any]) -> Any:
        spec = importlib.util.spec_from_file_location("friday_host_scene_world", str(path))
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(Path(path).resolve().parent))
        spec.loader.exec_module(module)
        return module.SceneWorld({name: start["native_seed"] for name, start in registered["starts"]["development"].items()})

    return make


class Cycle(Curation):
    """One learning cycle on the host: every step, from the registration to the retention runs and the downstream arms."""

    world_file: Path | None = None

    # ------------------------------------------------------------------------------- the host's own logic
    def host_record_now(self) -> dict[str, Any]:
        registered = self.reg()
        return host_record(scripts=registered.get("host_scripts") or (), world=self.world_file)

    def host_check(self) -> dict[str, Any]:
        """Whether the host's logic is what was registered (or what an addendum of the registration names)."""
        registered = self.reg().get("host")
        now = self.host_record_now()
        if registered is None:
            return {"registered": None, "now": now["sha256"], "ok": True, "why": "the registration names no digest of the host's logic (a rehearsal)"}
        allowed = [registered["sha256"]]
        for path in sorted(self.registration.parent.glob(self.registration.stem + ".addendum-*.json")):
            allowed += [json.loads(path.read_text(encoding="utf-8")).get("host_sha256")]
        return {"registered": registered["sha256"], "now": now["sha256"], "ok": now["sha256"] in allowed, "addenda": len(allowed) - 1}

    def guard(self) -> None:
        told = self.host_check()
        if not told["ok"]:
            raise Refused(f"the host's logic is not what was registered ({told['now'][:12]} against {told['registered'][:12]}): no step is taken until an addendum of the registration names what changed")

    # ------------------------------------------------------------------------------- opening a cycle
    def harness(self) -> dict[str, Any]:
        from friday_agent.transfer_round import actor_harness

        registered = self.reg()
        return learning_cycle.harness_record(
            campaign=self.campaign(), actor=actor_harness(int(registered.get("actor_harness", 3))), operations=self.operations(), limits=registered["limits"],
            criteria=registered["scoring"]["criteria"], host=self.host_record_now(),
        )

    def open_cycle(self) -> dict[str, Any]:
        """Write the first state and the first lines of the record from the registration. Done once."""
        registered = self.reg()
        if (self.cycle / "state.json").exists():
            raise Refused("this cycle is open: its state is on record")
        self.cycle.mkdir(parents=True, exist_ok=True, mode=0o700)
        start = registered["start"]
        state = {
            "published": start["published"], "packages": dict(start["packages"]), "part": start.get("part"), "parts_before": [], "runs": dict(registered.get("history") or {}), "trials": {},
            "passes": 0, "unseen": [], "tests_unseen": [], "to_run": [], "sessions": {"proposer": [], "actor": [], "curator": []}, "proposer_stopped": False,
            "revised_since_curation": [], "revised_skills": [], "adaptations": 0, "curation": None, "verification": None, "candidate_awaiting_checks": False, "curation_closed": False,
            "open_session": None, "expectations": None, "questions": [], "refusals": [], "snapshots": {"start": {"library": start["published"], "part": start.get("part")}},
        }
        library.read_version(self.library, start["published"])  # ValueError when the version on disk is not what was published
        harness = self.harness()
        (self.cycle / "harness.json").write_text(json.dumps(harness, indent=1, sort_keys=True), encoding="utf-8")
        self.save(state)
        log = self.log()
        log.add("cycle_opened", chosen_by="host", library=start["published"], part=start.get("part"), registration=str(self.registration), harness_sha256=harness["sha256"], host_sha256=harness["host"]["sha256"])
        for item in registered.get("researcher_input_before_the_cycle") or ():
            log.add("researcher_input", chosen_by="researcher", what=item["what"], minutes=item["minutes"])
        return {"opened": self.tag, "library": start["published"], "part": start.get("part"), "runs_on_record": len(state["runs"]), "harness_sha256": harness["sha256"]}

    def next_step(self, state: Mapping[str, Any] | None = None) -> dict[str, Any]:
        state = self.load() if state is None else state
        if state.get("part") is None and not state.get("to_run"):
            return {"step": "session", "role": "actor", "trigger": "new_task", "records": []}
        return super().next_step(state)

    def new_task_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of the session that prepares a learning task that has no part: the Actor's new-task preparation (CPU)."""
        state, registered = self.load(), self.reg()
        if state.get("part") is not None:
            raise Refused("the learning task has a part: it is revised, not prepared anew")
        task, label = registered["learning_task"], self.published_label(state)
        looks = registered["starts"]["development"]
        command = [
            "--method", "friday", "--session", session, "--plan", task["plan"], "--observation", looks[sorted(looks)[0]]["look"], "--runs", str(len(registered["baseline"]["cases"])),
            "--allowance-tokens", str(registered["allowances_tokens"]["actor_new_task"]), "--repair-sessions", "1", "--package", label, "--examples-session", registered["examples_session"],
            "--actor-harness", str(registered.get("actor_harness", 3)), "--constructed-starts",
        ]
        if label != state["packages"]["L0"]:
            command += ["--package-of-examples", state["packages"]["L0"]]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        self.stop_on_leaks(session, self.sealed_words(), who="the Actor")
        self.log().add("trigger", chosen_by="rule", role="actor", trigger="new_task", session=session, corrects=corrects, package=label, actor_harness=registered.get("actor_harness", 3))
        state["sessions"]["actor"].append(session)
        state["open_session"] = {"role": "actor", "session": session, "trigger": "new_task", "handed_runs": [], "package": label}
        self.save(state)
        return {"session": session, "trigger": "new_task", "package": label, "prepared": done.stdout[done.stdout.find("{"):][:600]}

    def new_task_take(self, session: str) -> dict[str, Any]:
        """Read what the new-task session handed over: the static checks (CPU); the part of the learning task is then this one."""
        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["trigger"] != "new_task":
            raise Refused(f"session {session} is not the open new-task session")
        refusals = self.hand_over_check(session, registered["learning_task"]["plan"])
        if refusals:
            (self.cycle / "hand-overs").mkdir(exist_ok=True)
            (self.cycle / "hand-overs" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("hand_over_refused", chosen_by="host", session=session, role="actor", refusals=refusals)
            state["open_session"] = None
            state["last_refused"] = {"role": "actor", "session": session, "trigger": "new_task"}
            self.save(state)
            return {"session": session, "refusals": refusals}
        registered_skills = sorted(self.declared(session))
        self.log().add("actor_hand_over", chosen_by=f"actor:{session}", changed=["a new part"], declaration_changed=registered_skills, what="the first part of the learning task, prepared without a run")
        state["part"], state["open_session"] = session, None
        state["snapshots"]["first_part"] = session
        state.pop("last_refused", None)
        state["to_run"] = self.baseline_runs(state)
        self.save(state)
        return {"session": session, "refusals": [], "declares": registered_skills, "to_run": [run["name"] for run in state["to_run"]]}

    def baseline_runs(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The runs of the code that runs now from the registered plain development starts that have no valid run of it."""
        registered = self.reg()
        found = []
        for case in registered["baseline"]["cases"]:
            cases = registered["cases"][self.task][case]["cases"]
            if not any(info["valid"] and (info["session"], info["cases"], info["case"]) == (state["part"], cases, case) for info in state["runs"].values()):
                found.append(self.run_item(state, f"{self.tag}-{case}-{state['part']}", task=self.task, session=state["part"], cases=cases, case=case, kind="baseline", handed_case=case))
        return found

    def baseline_plan(self) -> dict[str, Any]:
        state = self.load()
        if state.get("to_run"):
            raise Refused("runs are due already")
        state["to_run"] = self.baseline_runs(state)
        self.save(state)
        return {"to_run": [run["name"] for run in state["to_run"]]}

    def close_cycle(self) -> dict[str, Any]:
        """Record the snapshots the cycle ends with (the library and the part of the learning task), once the fixed rule stops."""
        state = self.load()
        step = self.next_step(state)
        if step["step"] != "stop":
            raise Refused(f"the cycle has not stopped: {step}")
        if "stopped" not in state:
            self.log().add("stop", chosen_by="rule", why=step["why"])
            state["stopped"] = step["why"]
        state["snapshots"]["end"] = {"library": state["published"], "part": state["part"], "library_snapshot_sha256": library.read_version(self.library, state["published"])["snapshot_sha256"]}
        self.save(state)
        return {"stopped": step["why"], "snapshots": state["snapshots"]}

    # ------------------------------------------------------------------------------- source-task retention
    def sealed(self) -> dict[str, Any]:
        return json.loads((self.host / self.reg()["sealed"]["file"]).read_text(encoding="utf-8"))

    def retention_batch(self) -> dict[str, Any]:
        """The script of the retention runs of the learning task: the code before the cycle and the code after it, on the sealed starts.

        Both sides are arms (:meth:`arm`): "before" is the part and the version the cycle began with, "after" the part
        that runs now with the version published now. They are the same arm when the cycle changed neither.
        """
        state, registered = self.load(), self.reg()
        sealed = self.sealed()["source_task_retention"]
        start = state["snapshots"]["start"]
        if start["part"] is None:
            raise Refused("the learning task had no part before the cycle: there is no code before it to retain against")
        before = self.arm(state, self.task, start["library"], part=start["part"])
        after = self.arm(state, self.task, "published")
        if before["session"] == after["session"]:
            return {"skipped": "neither the part nor the library changed: the two arms are the same code", "arm": before}
        lines, runs, k = [], [], 0
        plan = registered["plans"][self.task]
        for name in sorted(sealed["starts"]):
            for letter in sealed["letters"]:
                pair = [("B", before), ("A", after)]
                for tag, arm in pair if k % 2 == 0 else pair[::-1]:
                    run = f"{self.tag}r{tag}-{name}-{letter}"
                    lines.append(f"check {run} {arm['label']} {plan} {sealed['cases']} {name}-{letter}")
                    runs.append({"name": run, "arm": tag, "session": arm["session"], "expected_bundle_hash": arm["bundle_hash"]})
                k += 1
        (self.cycle / "retention.json").write_text(json.dumps({"before": before, "after": after, "runs": runs}, indent=1), encoding="utf-8")
        return {"script": self.runs_script(f"{self.tag}-retention", lines), "runs": len(lines), "before": before, "after": after}

    def retention_check(self) -> dict[str, Any]:
        """Compare the bundle each retention run ran with the bundle of its arm (CPU). A run of another bundle is named."""
        book = json.loads((self.cycle / "retention.json").read_text(encoding="utf-8"))
        wrong, missing = [], []
        for run in book["runs"]:
            path = self.host / run["name"] / "summary.json"
            if not path.is_file():
                missing.append(run["name"])
            elif json.loads(path.read_text(encoding="utf-8")).get("bundle_hash") != run["expected_bundle_hash"]:
                wrong.append(run["name"])
        self.log().add("digest_checked", chosen_by="host", what="the retention runs against their arms", ok=not wrong and not missing, wrong=wrong, missing=missing)
        return {"runs": len(book["runs"]), "of_another_bundle": wrong, "not_on_record": missing}

    # ------------------------------------------------------------------------------- the downstream arms
    def downstream_book(self) -> dict[str, Any]:
        path = self.cycle / "downstream.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"arms": {}}

    def downstream_prepare(self, arm: str, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of one arm's preparation of the sealed downstream task: the frozen new-task text, the examples, the one look, its package.

        The workspace is scanned before anything is recorded as prepared: the words of every proposal and the names of
        the roles and their files may be in no file; the names of the learning cycle's runs may be in no file outside
        the package (a released package may cite the records its claims rest on). On a hit the workspace is removed,
        the launch is refused, and nothing is started.
        """
        state = self.load()
        sealed = self.sealed()
        test = sealed["downstream"]
        if arm not in test["arms"]:
            raise Refused(f"the sealed registration names the arms {sorted(test['arms'])}")
        told = self.downstream_book()
        named = test["arms"][arm]
        label = named["package"] if "package" in named else state["packages"][named["version"]]
        each = told.get("allowance_tokens") or int(test["allowance_tokens_per_arm"])
        command = [
            "--method", "friday", "--session", session, "--plan", test["plan"], "--observation", test["look"], "--runs", str(test["runs"]), "--allowance-tokens", str(each),
            "--repair-sessions", str(test.get("repair_sessions", 1)), "--package", label, "--examples-session", self.reg()["examples_session"], "--actor-harness", str(test.get("actor_harness", 2)),
            "--constructed-starts",
        ]
        if label != state["packages"]["L0"]:
            command += ["--package-of-examples", state["packages"]["L0"]]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        never = [*self.proposal_texts(state), "learning cycle", "Proposer", "Curator", learning_cycle.CURATION_FILE, learning_cycle.PROPOSAL_FILE, *(named.get("words_this_arm_may_not_hold") or ())]
        self.stop_on_leaks(session, never, who=f"the arm {arm}", outside=[run for run in state["runs"] if run.startswith(self.tag)])
        told.setdefault("allowance_tokens", each)
        told["arms"][arm] = {"session": session, "package": label, "corrects": corrects, "prepared": done.stdout[done.stdout.find("{"):][:600]}
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return told["arms"][arm]

    def compare(self, first: str, second: str) -> dict[str, Any]:
        """What differs between the workspaces of two arms: it has to be the package and what the text says of it, and nothing else."""
        places = self.where()
        a, b = (development._workspace(places, session) for session in (first, second))

        def files(root: Path) -> dict[str, bytes]:
            return {str(path.relative_to(root)): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}

        left, right = files(a), files(b)
        differing = sorted(name for name in set(left) | set(right) if left.get(name) != right.get(name))
        return {"files": [len(left), len(right)], "differing": differing, "outside_the_package": [name for name in differing if not name.startswith("package/") and name != "task.md"],
                "task_md_differs": left.get("task.md") != right.get("task.md")}

    def downstream_take(self, arm: str) -> dict[str, Any]:
        """The static check of an arm's hand-over (CPU); a refusal is written for the one correcting session."""
        told = self.downstream_book()
        session = told["arms"][arm]["session"]
        refusals = self.hand_over_check(session, self.sealed()["downstream"]["plan"])
        if refusals:
            (self.cycle / "hand-overs").mkdir(exist_ok=True)
            (self.cycle / "hand-overs" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
        told["arms"][arm]["refusals"] = refusals
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"arm": arm, "session": session, "refusals": refusals}

    def downstream_freeze(self, arm: str) -> dict[str, Any]:
        """Freeze an arm's first submission before any run (CPU), and check that it names the package of its arm."""
        told = self.downstream_book()
        entry = told["arms"][arm]
        session = entry["session"]
        if self.handover(session)["package"]["label"] != entry["package"]:
            raise Refused(f"the session {session} of the arm {arm} does not name the package {entry['package']}")
        label = f"{self.tag}-down-{arm}"
        record = self.frozen(label, session, self.sealed()["downstream"]["plan"], f"the downstream test of the learning cycle {self.tag}: the first submission of the arm {arm} (session {session}), frozen before any run after its static checks")
        entry.update(frozen=label, bundle_hash=(record.get("bundle_hash_by_ordering") or {}).get("guided") or record["bundle_hash"])
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"arm": arm, "label": label}

    def evaluation_batch(self) -> dict[str, Any]:
        """The script of the runs of the downstream test: every start and letter by every arm; the order of the arms rotates from start to start."""
        test = self.sealed()["downstream"]
        told = self.downstream_book()
        arms = [arm for arm in test["order"] if arm in told["arms"] and told["arms"][arm].get("frozen")]
        if len(arms) < 2:
            raise Refused("fewer than two arms are frozen: there is nothing to compare")
        lines, runs, k = [], [], 0
        for start in sorted(test["starts"]):
            for letter in test["letters"]:
                for arm in arms[k % len(arms):] + arms[:k % len(arms)]:
                    run = f"{self.tag}e{arm}-{start}-{letter}"
                    lines.append(f"check {run} {told['arms'][arm]['frozen']} {test['plan']} {test['cases']} {start}-{letter}")
                    runs.append({"name": run, "arm": arm, "expected_bundle_hash": told["arms"][arm]["bundle_hash"]})
                k += 1
        told["runs"] = runs
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"script": self.runs_script(f"{self.tag}-evaluation", lines), "runs": len(lines), "arms": arms}

    def read(self, prefix: str, task: str | None = None) -> dict[str, Any]:
        """Host-only: the primary outcome of every run on record whose name begins with the prefix."""
        found = {}
        for directory in sorted(self.host.glob(prefix + "*")):
            if (directory / "summary.json").is_file() and (directory / self.reg()["scoring"].get("evaluation_file", "handling.v4.json")).is_file():
                found[directory.name] = self.primary(directory.name, task or self.task)
        return found


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One step of a learning cycle on the host (framework 0.31.0)")
    parser.add_argument("--registration", required=True, type=Path)
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--config-dir", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--tools", type=Path, help="the directory of the operator's launchers (for the scripts of runs)")
    parser.add_argument("--world", type=Path, help="the host's adapter of the simulator behind the scene operations")
    parser.add_argument("step")
    parser.add_argument("arguments", nargs="*")
    options = parser.parse_args(arguments)
    cycle = Cycle(options.registration, root=options.run_root, config=options.config_dir, ledger=options.ledger, tools=options.tools, world=None if options.world is None else world_from_file(options.world))
    cycle.world_file = options.world
    step = getattr(cycle, options.step, None)
    if step is None or options.step.startswith("_"):
        parser.error(f"no step {options.step}")
    try:
        if options.step not in READ_ONLY:
            cycle.guard()
        told = step(*options.arguments)
    except Refused as refused:
        print(json.dumps({"refused": str(refused)}, indent=1))
        return 2
    print(json.dumps(told, indent=1, default=str)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
