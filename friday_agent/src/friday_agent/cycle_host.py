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
import re
import os
import shutil
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import development, learning_cycle, library, versions
from friday_agent import study as study_rules
from friday_agent.cycle_core import CODE_FILES, Refused
from friday_agent.cycle_curation import Curation

# Framework 0.56.0: `reuse_account` reads the raw records of the runs and changes nothing of the cycle (:mod:`friday_agent.reuse_account`).
READ_ONLY = ("status", "next_step", "host_check", "read", "compare", "host_record_now", "branch", "fence", "stop_margin", "boundaries", "comparison_tally", "principles", "placed", "activities", "reuse_account")


def host_record(*, scripts: Sequence[Path | str] = (), world: Path | str | None = None) -> dict[str, Any]:
    """The digests of the host's own logic: every source file of the framework, the operator's launchers, the simulator's adapter."""
    package = Path(friday_agent.__file__).resolve().parent
    sources = {str(path.relative_to(package)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(package.rglob("*.py"))}
    told = {
        "framework_version": friday_agent.FRAMEWORK_VERSION,
        # Framework 0.32.0: the rule of every run's ``identity.framework.code_hash`` and of the registrations before 0.31.0, so
        # that the digest registered for a cycle is the one its runs carry. 0.31.0 took the digest of a JSON map of the
        # files' digests under this name: two numbers for one tree that could not be compared.
        "framework_sources_sha256": versions.tree_hash(package),
        "framework_sources_rule": "friday_agent.versions.tree_hash",
        "driver": {name: sources[name] for name in ("cycle_core.py", "cycle_curation.py", "cycle_host.py", "learning_cycle.py", "library.py")},
        "scripts": {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in scripts},
        "simulator_adapter": None if world is None else {"file": str(world), "sha256": hashlib.sha256(Path(world).read_bytes()).hexdigest()},
    }
    # The host's file of constructed tasks (framework 0.32.0), when the environment names one: a changed goal or instruction
    # of a constructed task is a change of the host's logic like any other. Without one the record is what it was.
    from friday_agent.libero_episode import host_plans_file

    if host_plans_file() is not None:
        told["host_plans"] = {"file": str(host_plans_file()), "sha256": hashlib.sha256(host_plans_file().read_bytes()).hexdigest()}
    return {**told, "sha256": hashlib.sha256(json.dumps(told, sort_keys=True).encode("utf-8")).hexdigest()}


def world_from_file(path: Path | str) -> Callable[[Mapping[str, Any]], Any]:
    """The adapter of the host's simulator, kept on the host: a file that defines ``SceneWorld(starts)``."""
    def make(registered: Mapping[str, Any]) -> Any:
        spec = importlib.util.spec_from_file_location("friday_host_scene_world", str(path))
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(Path(path).resolve().parent))
        spec.loader.exec_module(module)
        if hasattr(module, "from_registration"):
            # Framework 0.41.0: one adapter for every task of a pool, which reads from the registration which task it is.
            return module.from_registration(registered)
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
            # Framework 0.32.0: a registration without the digest is a rehearsal only when it says so in a word. 0.31.0 let
            # every step pass here without a word, so a formal registration that had lost the entry ran unguarded.
            rehearsal = self.reg().get("rehearsal") is True
            why = "a rehearsal: the registration says so and names no digest of the host's logic" if rehearsal else (
                "the registration names no digest of the host's logic and does not say `rehearsal: true`: a formal cycle registers the digest")
            return {"registered": None, "now": now["sha256"], "ok": rehearsal, "rehearsal": rehearsal, "why": why}
        allowed = [registered["sha256"]]
        for path in sorted(self.registration.parent.glob(self.registration.stem + ".addendum-*.json")):
            allowed += [json.loads(path.read_text(encoding="utf-8")).get("host_sha256")]
        return {"registered": registered["sha256"], "now": now["sha256"], "ok": now["sha256"] in allowed, "addenda": len(allowed) - 1}

    def guard(self) -> None:
        told = self.host_check()
        if not told["ok"] and told["registered"] is None:
            raise Refused(told["why"])
        if not told["ok"]:
            raise Refused(f"the host's logic is not what was registered ({told['now'][:12]} against {told['registered'][:12]}): no step is taken until an addendum of the registration names what changed")

    # ------------------------------------------------------------------------------- opening a cycle
    def harness(self) -> dict[str, Any]:
        from friday_agent.transfer_round import actor_harness

        registered = self.reg()
        actor = actor_harness(int(registered.get("actor_harness", 3)))
        if self.actor_starter is not None:
            # Framework 0.54.0: the operator's starter is frozen with the harness of the cycle, by its digest, and is told as no part of the library.
            from friday_agent import actor_start

            actor = {**actor, "starter": actor_start.starter_record(self.actor_starter)}
        return learning_cycle.harness_record(
            campaign=self.campaign(), actor=actor, operations=self.operations(), limits=registered["limits"],
            criteria=registered["scoring"]["criteria"], host=self.host_record_now(),
            quality=self.principles() is not None, scope=bool(registered.get("scope_comparison")),
            **({"second": True, "requests": self.requests_limit()} if self.second else {}), **({"third": True} if self.third else {}), **({"fourth": True} if self.fourth else {}),
            **({"fifth": True} if self.fifth else {}),
            # Framework 0.59.4 (the user, 2026-12-19): a cycle opened under `correction_account` has the term in its frozen harness, and so another digest of it.
            **({"correction_account": True} if self.correction_account else {}),
        )

    def open_cycle(self) -> dict[str, Any]:
        """Write the first state and the first lines of the record from the registration. Done once."""
        registered = self.reg()
        if (self.cycle / "state.json").exists():
            raise Refused("this cycle is open: its state is on record")
        if int(registered.get("actor_harness", 3)) >= 10 and not self.fifth:
            # Framework 0.47.0 (the user, 2026-12-09: "Keep this opt-in as `actor_harness: 10` with `cycle_harness: 5`."): what version 10
            # tells a revision and how its predictions are read belong to the fifth version of the cycle's harness, and to no earlier one.
            raise Refused("version 10 of the Actor's harness (`actor_harness: 10`) is registered with the fifth version of the cycle's harness (`cycle_harness: 5`) and with no earlier one: this cycle is not opened")
        if self.actor_starter is not None:
            # Framework 0.54.0: the starter goes with the version of the Actor's harness whose text tells a session of it.
            from friday_agent import actor_start

            if self.actor_starter not in actor_start.STARTER_VERSIONS or int(registered.get("actor_harness", 3)) < actor_start.HARNESS:
                raise Refused(f"`{actor_start.TERM}` names a version of the operator's starter ({list(actor_start.STARTER_VERSIONS)}) and goes with version {actor_start.HARNESS} of the Actor's harness: this cycle is not opened")
        self.placed()   # evaluation version 8: what each task places is in order before anything is opened
        start = registered["start"]
        state = {
            "published": start["published"], "packages": dict(start["packages"]), "part": start.get("part"), "parts_before": [], "runs": dict(registered.get("history") or {}), "trials": {},
            "passes": 0, "unseen": [], "tests_unseen": [], "to_run": [], "sessions": {"proposer": [], "actor": [], "curator": []}, "proposer_stopped": False,
            "revised_since_curation": [], "revised_skills": [], "adaptations": 0, "curation": None, "verification": None, "candidate_awaiting_checks": False, "curation_closed": False,
            "open_session": None, "expectations": None, "questions": [], "refusals": [], "snapshots": {"start": {"library": start["published"], "part": start.get("part")}},
        }
        if self.fourth:
            # Framework 0.41.0: the book of the fourth version, and the registered start of the first program.
            self.pilot_book(state)
            if self.pilot_terms()["start"] not in registered["cases"][self.task]:
                raise Refused(f"the start of the first program ({self.pilot_terms()['start']}) is no registered case of {self.task}")
        if registered.get("study"):
            # The user (PROJECT.md D73): "Start each new learning task with the most recently released library."
            latest = study_rules.library_for_the_next_task(self.boundaries(), initial=registered["study"]["initial_library"])
            if start["published"] != latest:
                raise Refused(f"a learning task of a study starts with the most recently released library ({latest}), not {start['published']}")
            if self.task not in registered["study"]["tasks"] or any(entry["after"] == self.task for entry in self.boundaries()):
                raise Refused(f"{self.task} is no learning task of the study that still has its cycle to run")
        library.read_version(self.library, start["published"])  # ValueError when the version on disk is not what was published
        continues = start.get("continues")
        if continues:
            # Framework 0.38.0 (the user, 2026-12-02 13:42 CST, PROJECT.md D93: "Register the continuation separately and keep
            # Round 32 closed with its original outcome."): the cycle continues from a hand-over of the Curator that an earlier
            # cycle took, which stays where it is and as it is. The registration names its session and the digests of its file
            # and of its package; a hand-over on disk that is not the one registered opens nothing.
            source = self.out_dir(continues["session"])
            found = {"curation_sha256": hashlib.sha256((source / learning_cycle.CURATION_FILE).read_bytes()).hexdigest() if (source / learning_cycle.CURATION_FILE).is_file() else None,
                     "package_snapshot_sha256": library.snapshot_sha256(source / "package") if (source / "package").is_dir() else None}
            if any(found[key] is None or found[key] != continues.get(key) for key in found):
                raise Refused(f"the hand-over of session {continues['session']} on record is not the one the registration continues from: {found}")
            state["continuation"] = {"session": continues["session"], "from_cycle": continues.get("cycle_dir"), "used_ids": list(continues.get("used_ids") or ()), **found}
            # What held when that hand-over was made and still holds: the tasks whose part was revised since the library was last published.
            state["revised_since_curation"] = sorted(start.get("revised_since_curation") or ())
        self.cycle.mkdir(parents=True, exist_ok=True, mode=0o700)
        harness = self.harness()
        (self.cycle / "harness.json").write_text(json.dumps(harness, indent=1, sort_keys=True), encoding="utf-8")
        self.save(state)
        log = self.log()
        log.add("cycle_opened", chosen_by="host", library=start["published"], part=start.get("part"), registration=str(self.registration), harness_sha256=harness["sha256"], host_sha256=harness["host"]["sha256"])
        if self.fifth:
            # Framework 0.43.2: the verdicts the cycles of the earlier tasks recorded for the development runs this cycle is given.
            # Framework 0.43.3: and the order in which those runs were put on record, which the sorted keys of a saved state do not keep.
            self.answers_carry(state)
            state["run_order"] = self.history_order(state)
            self.save(state)
        if continues:
            log.add("continuation", chosen_by="user", evidence=[], session=continues["session"], from_cycle=continues.get("cycle_dir"), curation_sha256=state["continuation"]["curation_sha256"],
                    package_snapshot_sha256=state["continuation"]["package_snapshot_sha256"], instruction=continues.get("instruction"),
                    what="the cycle continues from this hand-over of the Curator, which stays in the record of its own cycle as it was taken")
        if registered["learning_task"].get("part_developed_with"):
            # What the part a cycle starts from was written with, when that is not what this cycle gives (framework 0.32.0).
            log.add("part_at_the_start", chosen_by="host", part=start.get("part"), developed_with=registered["learning_task"]["part_developed_with"])
        if registered["learning_task"].get("preferences_on_record"):
            # What is on record of the short preferences the roles of this task are told, e.g. that an earlier cycle of the
            # task did not tell them (framework 0.32.0, PROJECT.md D78).
            log.add(
                "preferences_at_the_start", chosen_by="host", preferences=list(registered["learning_task"].get("preferences") or ()),
                on_record=registered["learning_task"]["preferences_on_record"],
            )
        for item in registered.get("researcher_input_before_the_cycle") or ():
            log.add("researcher_input", chosen_by="researcher", what=item["what"], minutes=item["minutes"])
        return {"opened": self.tag, "library": start["published"], "part": start.get("part"), "runs_on_record": len(state["runs"]), "harness_sha256": harness["sha256"]}

    def next_step(self, state: Mapping[str, Any] | None = None) -> dict[str, Any]:
        state = self.load() if state is None else state
        if state.get("part") is None and not state.get("to_run"):
            first = ((state.get("pilot") or {}).get("first") or {}) if self.fourth else {}
            if first.get("stopped"):
                return {"step": "stop", "why": [first["stopped"]]}
            refused = state.get("last_refused") or {}
            return {"step": "session", "role": "actor", "trigger": "new_task", "records": [], **({"corrects": refused["session"]} if self.fourth and refused.get("trigger") == "new_task" else {})}
        return super().next_step(state)

    def new_task_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of the session that prepares a learning task that has no part: the Actor's new-task preparation (CPU)."""
        state, registered = self.load(), self.reg()
        if state.get("part") is not None:
            raise Refused("the learning task has a part: it is revised, not prepared anew")
        task, label = registered["learning_task"], self.published_label(state)
        looks = registered["starts"]["development"]
        command = [
            "--method", "friday", "--session", session, "--plan", task["plan"], "--observation", looks[self.pilot_terms()["start"] if self.fourth else sorted(looks)[0]]["look"], "--runs", str(len(registered["baseline"]["cases"])),
            "--allowance-tokens", str(registered["allowances_tokens"]["actor_new_task"]), "--repair-sessions", "1", "--package", label, "--constructed-starts",
            *self.harness_arguments(int(registered.get("actor_harness", 3)), task, label=label, state=state),
            *(["--starter", str(self.actor_starter)] if self.actor_starter is not None else []),      # framework 0.54.0: given beside the library, to this session and to its correction
        ]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        if self.fourth:
            step = self.next_step(state)
            if step.get("trigger") != "new_task" or step.get("corrects") != corrects:
                raise Refused(f"the fixed rule does not call for this preparation now: {step}")
            command += self.pilot_actor_arguments(state, new_task=True, adaptation=False, corrects=corrects)
            self.pilot_book(state)["first"]["corrected"] = corrects is not None
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        self.stop_on_leaks(session, [*self.sealed_words(), *(registered.get("words_no_actor_workspace_may_hold") or ())], who="the Actor")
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
        # Framework 0.54.0: a hand-over whose program is still the draft its `out` was given is no submission, and is told as that before anything is checked.
        refusals = self.draft_refusals(session) or self.hand_over_check(session, registered["learning_task"]["plan"])
        if self.fourth and not refusals:
            # Framework 0.42.0: what the first program says it takes from the library it was given, when that library offers something.
            refusals = self.reuse_take(state, session, opened["package"])
        if not refusals:
            # Framework 0.33.0: a new-task session may ask ahead about the runs of what it hands over.
            refusals = self.quality_take(state, session, "actor", names={}, ahead={"session": session})
        if refusals:
            (self.cycle / "hand-overs").mkdir(exist_ok=True)
            (self.cycle / "hand-overs" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("hand_over_refused", chosen_by="host", session=session, role="actor", refusals=refusals)
            state["open_session"] = None
            state["last_refused"] = {"role": "actor", "session": session, "trigger": "new_task"}
            if self.fourth and self.pilot_book(state)["first"]["corrected"]:
                # The first program and its one correction were refused by the static check: the task has no runnable submission.
                first = self.pilot_book(state)["first"]
                first["stopped"] = "the first program and its one correction were refused by the static check: the task has no runnable submission, and stops at the Actor's stage"
                state.pop("last_refused", None)
                self.log().add("first_program_stopped", chosen_by="rule", evidence=[], part=None, revisions=0, why=first["stopped"])
            self.save(state)
            return {"session": session, "refusals": refusals}
        registered_skills = sorted(self.declared(session))
        self.log().add("actor_hand_over", chosen_by=f"actor:{session}", changed=["a new part"], declaration_changed=registered_skills, what="the first part of the learning task, prepared without a run")
        # Framework 0.54.0: which functions of the first program are the operator's starter's (nothing where none is registered).
        self.starter_recorded(session, {"program.py": (self.out_dir(session) / "program.py").read_text(encoding="utf-8")}, of="the first program of the task", chosen_by=f"actor:{session}")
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

    # ------------------------------------------------------------------------------- framework 0.39.0: what a continuation needed
    def hand_over_recover(self, session: str) -> dict[str, Any]:
        """Restore a file of the open session's hand-over from the record of that session, byte for byte (CPU; nothing is run).

        The user (2026-12-03 00:54 CST, PROJECT.md D94): "Recover the 0069 hand-over as issued. Restore the submission
        form byte for byte from the session record and verify its digest against the preserved copy. Keep the
        candidate code, dependencies, and package exactly as handed over." A session that reaches its token limit is
        stopped at once: a file it was writing in its last call is in its stream and not on disk. The registration (an
        addendum, ``recovered_hand_overs``) names the session, the file and the digest of its bytes. The last call of
        the session's stream that writes that file is read; it has to be a call the stream holds no result for (it
        never ran), and its content has to have the registered digest. The file is then written beside what the
        session handed over, of which nothing else is touched, and the recovery is entered on the cycle's record as the
        user's decision. Nothing is taken here: the hand-over is read by :meth:`curation_take` like any other.
        """
        state = self.load()
        named = (self.reg().get("recovered_hand_overs") or {}).get(session)
        opened = state.get("open_session") or {}
        if named is None:
            raise Refused(f"the registration names no hand-over of session {session} to recover")
        if opened.get("session") != session:
            raise Refused(f"session {session} is not the open session: a hand-over that was taken or refused is not recovered")
        target = self.out_dir(session) / named["file"]
        if target.exists():
            raise Refused(f"{named['file']} is among what session {session} handed over: nothing is recovered over a file that is there")
        told = json.loads((self.dev / session / "session.json").read_text(encoding="utf-8"))
        calls: dict[str, dict[str, Any]] = {}
        results: set[str] = set()
        lines = 0
        for line in Path(told["stream"]).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            lines += 1
            content = ((json.loads(line).get("message") or {}).get("content")) if line.lstrip().startswith("{") else None
            for block in content if isinstance(content, list) else ():
                if isinstance(block, Mapping) and block.get("type") == "tool_use" and block.get("name") == "Write" and (block.get("input") or {}).get("file_path") == f"/work/out/{named['file']}":
                    calls[str(block.get("id"))] = {"content": (block.get("input") or {}).get("content"), "line": lines}
                elif isinstance(block, Mapping) and block.get("type") == "tool_result":
                    results.add(str(block.get("tool_use_id")))
        if not calls:
            raise Refused(f"the stream of session {session} holds no call that writes /work/out/{named['file']}")
        last = list(calls)[-1]
        text = calls[last]["content"]
        if last in results or not isinstance(text, str):
            raise Refused(f"the last call of session {session} that writes {named['file']} has a result in its stream: the file it wrote is the session's own, and nothing is recovered")
        data = text.encode("utf-8")
        digest = hashlib.sha256(data).hexdigest()
        if digest != named["sha256"]:
            raise Refused(f"the content of that call has the digest {digest[:16]}, and the registration names {str(named['sha256'])[:16]}: nothing is recovered")
        before = {str(path.relative_to(self.out_dir(session))): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(self.out_dir(session).rglob("*")) if path.is_file()}
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
        after = {str(path.relative_to(self.out_dir(session))): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(self.out_dir(session).rglob("*")) if path.is_file()}
        if {key: value for key, value in after.items() if key != named["file"]} != before:
            raise Refused("what the session handed over changed while the file was restored")
        record = {"session": session, "file": named["file"], "sha256": digest, "bytes": len(data), "stream": told["stream"], "stream_sha256": hashlib.sha256(Path(told["stream"]).read_bytes()).hexdigest(),
                  "tool_use_id": last, "stream_line": calls[last]["line"], "calls_that_write_the_file": len(calls), "the_call_has_a_result": False, "session_status": told.get("status"),
                  "handed_over_as_it_was": before, "package_snapshot_sha256": library.snapshot_sha256(self.out_dir(session) / "package") if (self.out_dir(session) / "package").is_dir() else None,
                  "why": named.get("why"), "time": time.time(), "by": self.by}
        (self.cycle / "curation").mkdir(exist_ok=True)
        (self.cycle / "curation" / f"{session}.recovered.json").write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
        self.log().add("hand_over_recovered", chosen_by="user", evidence=[], session=session, file=named["file"], sha256=digest, bytes=len(data), tool_use_id=last, session_status=told.get("status"),
                       package_snapshot_sha256=record["package_snapshot_sha256"], why=named.get("why"),
                       what="the file was in the last call of the session's stream and not on disk: the session was stopped at its token limit before the call ran. It is restored byte for byte; nothing else of the hand-over is touched")
        return {key: record[key] for key in ("session", "file", "sha256", "bytes", "tool_use_id", "session_status", "package_snapshot_sha256")}

    def answers_restore(self) -> dict[str, Any]:
        """Give this cycle the answers about quality that are on record in the cycle it continues from (CPU; no session, no run).

        The user (2026-12-03 00:54 CST, PROJECT.md D94): "restore the Round 32 development quality answers that 0069
        was entitled to see. Label when they became available." A cycle that continues from a hand-over opens with the
        runs of the earlier cycle and without its answers, so the session that continued was given a ``quality.md``
        that said none was on record. Every answer the earlier cycle holds about a run that is on this cycle's record
        is entered here as it stands, with the time it was first put on record there; an answer this cycle already
        holds is left. No evaluation is read again and nothing is answered anew.
        """
        state = self.load()
        continued = state.get("continuation") or {}
        if not self.second or not continued.get("from_cycle"):
            raise Refused("answers are restored to a cycle of the second version of the harness that continues from a hand-over of an earlier cycle")
        source = self.host / continued["from_cycle"]
        earlier = json.loads((source / "state.json").read_text(encoding="utf-8"))
        first: dict[tuple[str, str], float] = {}
        for entry in learning_cycle.CycleLog(source / "cycle.jsonl").entries():
            if entry["step"] == "quality_answered":
                first.setdefault((str(entry["run"]), str(entry["principle"])), float(entry["time"]))
        tag = next((item["tag"] for item in self.reg().get("history_cycles") or () if item["dir"] == continued["from_cycle"]), continued["from_cycle"])
        book = state.setdefault("quality", {"requests": [], "answers": {}, "pending": []})
        since = book.setdefault("since", {})
        restored, not_on_this_record, already = [], [], []
        for run, told in sorted(((earlier.get("quality") or {}).get("answers") or {}).items()):
            for principle, word in sorted(told.items()):
                if run not in state["runs"]:
                    not_on_this_record.append((run, principle))
                elif (book["answers"].get(run) or {}).get(principle) is not None:
                    already.append((run, principle))
                else:
                    when = first.get((run, principle))
                    book["answers"].setdefault(run, {})[principle] = word
                    since.setdefault(run, {})[principle] = (time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(when)) if when else "an earlier cycle") + f", in the cycle {tag} (restored)"
                    restored.append((run, principle))
        self.log().add("answers_restored", chosen_by="user", evidence=sorted({run for run, _principle in restored}), from_cycle=continued["from_cycle"], answers=len(restored), runs=len({run for run, _principle in restored}),
                       not_on_this_record=len(not_on_this_record), already_on_record=len(already),
                       what="the answers about quality on record in the cycle that is continued, about runs on this cycle's record, entered as they stand with the time each was first put on record")
        self.save(state)
        return {"restored": len(restored), "runs": len({run for run, _principle in restored}), "not_on_this_record": len(not_on_this_record), "already_on_record": len(already)}

    def observations_take(self, file: str) -> dict[str, Any]:
        """Take what the host established independently about the runs of the Curator's checks, to return it with their results (CPU).

        The user (2026-12-03 00:54 CST, PROJECT.md D94): "After all eight episodes, give the Curator the host's
        independent verdict for every original and adapted run. These verdicts are authorized development feedback
        for its final return. ... Keep raw host trajectories and other host-only measurements on the host side."
        ``file`` is a text the operator's diagnostic wrote, by a rule put on record before the runs were read. It is
        taken once the runs of the checks are on record and before the session that is returned them is prepared; it
        is kept with the cycle, and the workspace it goes into is searched for what a role may not hold like every
        other file of it. The framework knows nothing of what it says.
        """
        state = self.load()
        verification = state.get("verification")
        step = self.next_step(state)
        if not verification or step.get("trigger") != "verification_results" or state.get("open_session"):
            raise Refused(f"the host's observations are taken when the results of the Curator's checks are ready to be returned: {step}")
        if not (self.reg().get("return_to_the_curator") or {}).get("observations"):
            raise Refused("the registration does not return observations of the host with the results")
        text = Path(file).read_text(encoding="utf-8")
        if not text.strip():
            raise Refused("the file says nothing")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        (self.cycle / "observations").mkdir(exist_ok=True)
        kept = Path("observations") / f"{digest[:16]}.md"
        (self.cycle / kept).write_text(text, encoding="utf-8")
        runs = sorted({run["name"] for name in step.get("checks") or () for run in state["curation"]["results"][name].get("runs") or () if run.get("name")})
        verification["observations"] = {"file": str(kept), "sha256": digest, "bytes": len(text.encode("utf-8")), "source": str(file)}
        self.log().add("observations_given", chosen_by="host", evidence=runs, sha256=digest, bytes=len(text.encode("utf-8")), source=str(file), checks=list(step.get("checks") or ()),
                       what="what the host established about the runs of the checks independently of the program, by a rule put on record before the runs were read; returned to the Curator with the results")
        self.save(state)
        return {"taken": str(kept), "sha256": digest, "runs_named": runs}

    # ------------------------------------------------------------------------------- a study of several tasks
    def study_dir(self) -> Path:
        told = self.reg().get("study")
        if not told:
            raise Refused("the registration names no study")
        return self.host / told["dir"]

    def boundaries(self) -> list[dict[str, Any]]:
        """The boundaries recorded so far, after each learning task of the study in turn."""
        path = self.study_dir() / study_rules.BOUNDARIES_FILE
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def boundary_record(self) -> dict[str, Any]:
        """Record the boundary after this learning task and keep its snapshots: the library and the part as the task left them.

        The user (PROJECT.md D73): "Save the task and library snapshots at each boundary, including decisions to
        retain a version unchanged." Done once, after the cycle has closed.
        """
        state, registered = self.load(), self.reg()
        end, start = state["snapshots"].get("end"), state["snapshots"]["start"]
        if end is None:
            raise Refused("the cycle is not closed: the boundary after a task is recorded once its cycle has stopped")
        out = self.out_dir(end["part"])
        part = {"session": end["part"], "files_sha256": {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in CODE_FILES if (out / name).is_file()}}
        if start["part"] is not None and registered["learning_task"].get("part_developed_with"):
            part["the_part_the_task_began_with"] = {"session": start["part"], "developed_with": registered["learning_task"]["part_developed_with"]}
        boundaries = self.boundaries()
        try:
            told = study_rules.boundary(
                boundaries, after=self.task, decision="retain" if end["library"] == start["library"] else "publish", library_version=end["library"],
                library_snapshot_sha256=end["library_snapshot_sha256"], task_part=part, time=time.time(),
            )
        except ValueError as refused:
            raise Refused(str(refused)) from None
        keep = self.study_dir() / "snapshots" / self.task
        keep.mkdir(parents=True, exist_ok=False)
        shutil.copytree(self.library / end["library"], keep / "library" / end["library"])
        shutil.copytree(out, keep / "task_part" / end["part"])
        (self.study_dir() / study_rules.BOUNDARIES_FILE).write_text(json.dumps(boundaries, indent=1, sort_keys=True), encoding="utf-8")
        self.log().add("boundary", chosen_by="host", after=self.task, decision=told["decision"], library=end["library"], library_snapshot_sha256=end["library_snapshot_sha256"], part=end["part"], snapshots=str(keep))
        return {**told, "snapshots": str(keep), "next_task_starts_with": study_rules.library_for_the_next_task(boundaries, initial=registered["study"]["initial_library"])}

    def provenance_record(self) -> dict[str, Any]:
        """After the boundary of this task: record the provenance of what its cycle shared or considered sharing.

        The user (PROJECT.md D73): "Record which role first proposed any shared knowledge, how verification affected
        its scope, and whether a later task used it." Compiled from the record of this cycle and from the library
        before the task and after it (:mod:`friday_agent.study`), and added to the study's file once. Before that,
        the valid runs of this task made in this cycle tell whether the task used what was on record before it; and
        the first call of a study writes what is on record of the library the study starts with, from the
        registration (``study.initial_library_provenance``).
        """
        state, registered = self.load(), self.reg()
        if not any(entry["after"] == self.task for entry in self.boundaries()):
            raise Refused("the boundary after this task is not recorded: the provenance is compiled once it is")
        path = self.study_dir() / study_rules.PROVENANCE_FILE
        start, end = state["snapshots"]["start"], state["snapshots"]["end"]
        log = self.log().entries()
        if path.exists() and any(entry["after"] == self.task for entry in json.loads(path.read_text(encoding="utf-8"))["boundaries"]):
            raise Refused(f"the provenance of the boundary after {self.task} is recorded already")
        if not path.exists():
            initial = registered["study"].get("initial_library_provenance")
            if initial is None:
                raise Refused("the study registers what is on record of the library it starts with (`study.initial_library_provenance`): the provenance of shared knowledge begins there")
            study_rules.record_provenance(path, after=study_rules.BEFORE_THE_STUDY, library_before=None, library_after=registered["study"]["initial_library"], items=initial, log=[], time=time.time())
        runs = sorted(run for run, info in state["runs"].items() if info["task"] == self.task and info["valid"] and info.get("kind") != "history")
        differences = None
        if end["library"] != start["library"]:
            differences = study_rules.library_differences(
                self.library / start["library"] / library.PACKAGE_DIR, self.library / end["library"] / library.PACKAGE_DIR, common_sha256=registered["common_package"]["sha256"],
            )
        try:
            used = study_rules.add_later_use(path, task=self.task, traces=self.traces(state, runs), library_at_the_start=start["library"], time=time.time())
            told = study_rules.record_provenance(
                path, after=self.task, library_before=start["library"], library_after=end["library"], items=study_rules.shared_items(differences, log), log=log, time=time.time(),
            )
        except ValueError as refused:
            raise Refused(str(refused)) from None
        self.log().add("provenance", chosen_by="host", evidence=runs, after=self.task, items=len(told["items"]), used_by_this_task=used["used"], file=str(path))
        return {**told, "used_by_this_task": used, "runs_read": runs, "file": str(path)}

    def branch(self) -> dict[str, Any] | None:
        """The lock of the branch of the sealed comparison as it was written, or None when no branch is locked."""
        try:
            return study_rules.read_lock(self.study_dir() / study_rules.LOCK_FILE)
        except ValueError as refused:
            raise Refused(str(refused)) from None

    def branch_lock(self) -> dict[str, Any]:
        """Lock the branch of the sealed comparison, once, from the two versions of the library as they are on disk.

        After the last learning task has its boundary and before any sealed preparation. The lock is a file of the
        study, written once and never rewritten: every later step, of this process or another, reads it.
        """
        registered = self.reg()
        told = registered.get("study")
        if not told:
            raise Refused("the registration names no study")
        boundaries = self.boundaries()
        if [entry["after"] for entry in boundaries] != list(told["tasks"]):
            raise Refused(f"the branch is locked once every learning task has its boundary ({', '.join(told['tasks'])}); on record: {', '.join(entry['after'] for entry in boundaries) or 'none'}")
        if self.downstream_book()["arms"]:
            raise Refused("a sealed preparation is on record: the branch is locked before any sealed preparation")
        first, final = told["initial_library"], boundaries[-1]["library_version"]
        directories = {version: self.library / version / library.PACKAGE_DIR for version in (first, final)}
        try:
            differences = study_rules.library_differences(directories[first], directories[final], common_sha256=registered["common_package"]["sha256"])
            lock = study_rules.lock_branch(differences, first=first, final=final)
            lock["roles"] = {study_rules.NO_LIBRARY: study_rules.NO_LIBRARY, "first": first, "final": final if len(lock["arms"]) == 3 else None}
            lock["differences"] = differences
            written = study_rules.write_lock(
                self.study_dir() / study_rules.LOCK_FILE, lock, time=time.time(), snapshots={version: library.snapshot_sha256(directory) for version, directory in directories.items()},
            )
        except ValueError as refused:
            raise Refused(str(refused)) from None
        self.log().add("branch_locked", chosen_by="rule", branch=written["branch"], arms=written["arms"], basis=written["basis"], formatting_only=written["formatting_only"], sha256=written["sha256"])
        return written

    def ablation_select(self, changes_file: str) -> dict[str, Any]:
        """Choose the one change a conditional ablation withdraws, by the registered rule, once and before any sealed preparation.

        ``changes_file``: the changes of the library with their provenance (:func:`friday_agent.study.ablation_target`),
        compiled on the host from the record of the cycles. None that qualifies means no ablation.
        """
        if self.downstream_book()["arms"]:
            raise Refused("a sealed preparation is on record: the change of the ablation is chosen before any sealed preparation")
        try:
            told = {**study_rules.ablation_target(json.loads(Path(changes_file).read_text(encoding="utf-8"))), "chosen_at": time.time()}
        except ValueError as refused:
            raise Refused(str(refused)) from None
        path = self.study_dir() / study_rules.ABLATION_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise Refused("the change of the ablation is chosen already: the choice on record stands") from None
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(told, stream, indent=1, sort_keys=True)
        self.log().add("ablation_target", chosen_by="rule", target=told["target"], eligible=[entry["name"] for entry in told["eligible"]], not_eligible=sorted(told["not_eligible"]))
        return told

    def arm_of_the_branch(self, state: Mapping[str, Any], slot: str, named: Mapping[str, Any]) -> str:
        """The package of one preparation of the sealed comparison of a study: its arm has to be in the locked branch.

        ``named`` is the sealed registration's entry of the slot: ``arm`` is ``no_library`` (with its ``package``),
        ``first`` or ``final``. Refused without a lock, for an arm the branch leaves out, and when the version on
        disk is no longer the one the branch was locked on.
        """
        lock = self.branch()
        if lock is None:
            raise Refused("the branch of the comparison is not locked: no sealed preparation is written before it is")
        if named["arm"] not in lock["roles"]:
            raise Refused(f"the arm of a sealed preparation is one of {sorted(lock['roles'])}")
        version = lock["roles"][named["arm"]]
        if version is None:
            raise Refused(f"the locked branch ({lock['branch']}) does not include the arm {named['arm']}: {slot} is not prepared")
        if named["arm"] == study_rules.NO_LIBRARY:
            return named["package"]
        if library.snapshot_sha256(self.library / version / library.PACKAGE_DIR) != lock["snapshots"][version]:
            raise Refused(f"the version {version} on disk is not what the branch was locked on: no sealed preparation is written with it")
        return state["packages"][version]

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

    def evaluation_check(self) -> dict[str, Any]:
        """Compare the bundle each run of the downstream test ran with the frozen bundle of its arm (CPU). Framework 0.32.0."""
        wrong, missing = [], []
        runs = self.downstream_book().get("runs", [])
        for run in runs:
            path = self.host / run["name"] / "summary.json"
            if not path.is_file():
                missing.append(run["name"])
            elif json.loads(path.read_text(encoding="utf-8")).get("bundle_hash") != run["expected_bundle_hash"]:
                wrong.append(run["name"])
        self.log().add("digest_checked", chosen_by="host", what="the runs of the downstream test against their arms", ok=not wrong and not missing, wrong=wrong, missing=missing)
        return {"runs": len(runs), "of_another_bundle": wrong, "not_on_record": missing}

    def expected_bundles(self) -> dict[str, str]:
        """By run, the bundle its arm was frozen with: the retention runs and the runs of the downstream test, as their scripts were written."""
        expected: dict[str, str] = {}
        for name in ("retention.json", "downstream.json"):
            path = self.cycle / name
            if path.exists():
                for run in json.loads(path.read_text(encoding="utf-8")).get("runs", ()):
                    expected[run["name"]] = run["expected_bundle_hash"]
        return expected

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
        previous = told["arms"].get(arm) or {}
        if previous.get("terminal"):
            raise Refused(f"the preparation {arm} ended with no runnable submission: it is not prepared again")
        if corrects:
            # The permitted correction (the user, PROJECT.md D77): a refused hand-over is corrected as often as registered, and no more.
            if previous.get("session") != corrects:
                raise Refused(f"a correcting session corrects the session on record of its preparation ({previous.get('session')}), not {corrects}")
            if not previous.get("refusals"):
                raise Refused(f"the hand-over of session {corrects} was not refused by the static check: there is nothing to correct")
            if int(previous.get("corrections", 0)) >= int(test.get("repair_sessions", 1)):
                raise Refused(f"the permitted correction has been used for {arm}: a hand-over still refused ends as no runnable submission (`downstream_no_submission`)")
        if self.reg().get("study"):
            # A study (framework 0.32.0): ``arm`` names one preparation of an arm, and the arm has to be in the locked branch.
            label = self.arm_of_the_branch(state, arm, named)
        else:
            label = named["package"] if "package" in named else state["packages"][named["version"]]
        each = told.get("allowance_tokens") or int(test["allowance_tokens_per_arm"])
        command = [
            "--method", "friday", "--session", session, "--plan", test["plan"], "--observation", test["look"], "--runs", str(test["runs"]), "--allowance-tokens", str(each),
            "--repair-sessions", str(test.get("repair_sessions", 1)), "--package", label, "--constructed-starts",
            *self.harness_arguments(int(test.get("actor_harness", 2)), test, label=label, state=state),
        ]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        never = [*self.proposal_texts(state), "learning cycle", "Proposer", "Curator", learning_cycle.CURATION_FILE, learning_cycle.PROPOSAL_FILE, *(named.get("words_this_arm_may_not_hold") or ())]
        self.stop_on_leaks(session, never, who=f"the arm {arm}", outside=[run for run in state["runs"] if run.startswith(self.tag)])
        told.setdefault("allowance_tokens", each)
        told["arms"][arm] = {
            "session": session, "package": label, "corrects": corrects, "prepared": done.stdout[done.stdout.find("{"):][:600],
            "corrections": int(previous.get("corrections", 0)) + 1 if corrects else 0, "sessions": [*(previous.get("sessions") or ([corrects] if corrects else [])), session],
        }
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
        if entry.get("terminal"):
            raise Refused(f"the preparation {arm} ended with no runnable submission: nothing of it is frozen")
        if entry.get("refusals"):
            raise Refused(f"the hand-over of session {session} was refused by the static check: it is corrected once, or ends as no runnable submission, and is not frozen as it is")
        if self.handover(session)["package"]["label"] != entry["package"]:
            raise Refused(f"the session {session} of the arm {arm} does not name the package {entry['package']}")
        # A frozen bundle is labelled by letters, digits and '-'; a preparation of a study is named `<arm>.<k>` (framework
        # 0.32.0: the label was the name as it is, and no preparation of a study could be frozen).
        of = lambda name: "-".join(part for part in re.split(r"[^A-Za-z0-9]+", name) if part)  # noqa: E731
        if sum(of(other) == of(arm) for other in self.sealed()["downstream"]["arms"]) != 1:
            raise Refused(f"two preparations of the sealed registration would be frozen under one label ({of(arm)})")
        label = f"{self.tag}-down-{of(arm)}"
        record = self.frozen(label, session, self.sealed()["downstream"]["plan"], f"the downstream test of the learning cycle {self.tag}: the first submission of the arm {arm} (session {session}), frozen before any run after its static checks")
        entry.update(frozen=label, bundle_hash=(record.get("bundle_hash_by_ordering") or {}).get("guided") or record["bundle_hash"])
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"arm": arm, "label": label}

    def evaluation_batch(self) -> dict[str, Any]:
        """The script of the runs of the downstream test: every start and letter by every arm; the order of the arms rotates from start to start."""
        test = self.sealed()["downstream"]
        told = self.downstream_book()
        arms = [arm for arm in test["order"] if arm in told["arms"] and told["arms"][arm].get("frozen")]
        # A preparation that ended with no runnable submission keeps its assigned starts and runs none of them (PROJECT.md D77).
        ended = [arm for arm in test["order"] if arm in told["arms"] and told["arms"][arm].get("terminal")]
        if self.reg().get("study"):
            # "Once locked, complete both preparations of every included arm": no run is scripted before every one is frozen
            # or has its terminal outcome on record.
            lock = self.branch()
            if lock is None:
                raise Refused("the branch of the comparison is not locked")
            due = sorted(slot for slot, named in test["arms"].items() if lock["roles"].get(named["arm"]) is not None and slot not in arms and slot not in ended)
            if due:
                raise Refused("both preparations of every included arm are completed before a run of the comparison: not frozen: " + ", ".join(due))
            if not arms:
                raise Refused("no preparation of the comparison has a runnable submission: there is no run to script")
        else:
            # Framework 0.40.0: a preparation that ended with no runnable submission keeps its assigned starts in the tally and runs
            # none of them, and the other preparations run (the rule of PROJECT.md D77, which the user asked for again on
            # 2026-12-03, D95, item 4); until then a comparison outside a study was not scripted with fewer than two frozen arms.
            # Framework 0.40.1: every preparation the sealed registration names is frozen or has its terminal outcome on record
            # before a run is scripted, as in a study. 0.40.0 counted the arms that were frozen or ended and asked for two, which
            # is all of them only when there are two: with four preparations, the runs of three were scripted while the fourth was
            # still refused and not ended (found by the CPU acceptance of 2026-12-03, before any comparison of more than two).
            if sorted(test["order"]) != sorted(test["arms"]):
                raise Refused("the order of the sealed registration names every preparation once: " + ", ".join(sorted(set(test["order"]) ^ set(test["arms"])) or sorted(test["order"])))
            due = [slot for slot in test["order"] if slot not in arms and slot not in ended]
            if due:
                raise Refused("every preparation of the comparison is frozen or has ended with no runnable submission before a run of it: not frozen: " + ", ".join(due))
            if not arms:
                raise Refused("no preparation of the comparison has a runnable submission: there is no run to script")
        lines, runs, k = [], [], 0
        for start in sorted(test["starts"]):
            for letter in test["letters"]:
                for arm in arms[k % len(arms):] + arms[:k % len(arms)]:
                    run = f"{self.tag}e{arm}-{start}-{letter}"
                    lines.append(f"check {run} {told['arms'][arm]['frozen']} {test['plan']} {test['cases']} {start}-{letter}")
                    runs.append({"name": run, "arm": arm, "expected_bundle_hash": told["arms"][arm]["bundle_hash"]})
                k += 1
        told["runs"] = runs
        told["assigned_and_not_executed"] = [
            {"name": f"{self.tag}e{arm}-{start}-{letter}", "arm": arm, "why": told["arms"][arm]["terminal"]} for arm in ended for start in sorted(test["starts"]) for letter in test["letters"]
        ]
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"script": self.runs_script(f"{self.tag}-evaluation", lines), "runs": len(lines), "arms": arms, "no_runnable_submission": ended}

    def downstream_no_submission(self, arm: str) -> dict[str, Any]:
        """Record the terminal outcome of a sealed preparation whose hand-over is still refused after the permitted correction.

        The user (PROJECT.md D77): "If a submission still fails the static check after the permitted correction,
        record 'no runnable submission' as its terminal preparation outcome. Its assigned starts remain in the
        primary-outcome denominator, with zero successes. Report zero episodes executed and leave execution-only
        measures, such as tilt and control steps, unmeasured. The other preparations can then proceed under the
        locked protocol. Apply this rule equally across arms and repetitions." The step reads the book alone, so it
        is the same for every arm and repetition: the last static check on record refused the hand-over, and the
        registered number of correcting sessions has been used. A session lost to the infrastructure is no
        submission that was refused: it is made again by the existing rule before its hand-over is checked.
        """
        told = self.downstream_book()
        entry = told["arms"].get(arm)
        if entry is None:
            raise Refused(f"no preparation of {arm} is on record")
        if entry.get("terminal"):
            raise Refused(f"the preparation {arm} has ended with no runnable submission already: the outcome on record stands")
        if entry.get("frozen"):
            raise Refused(f"the submission of {arm} is frozen: it is a runnable submission")
        if "refusals" not in entry:
            raise Refused(f"the static check of the hand-over of session {entry['session']} is not on record (`downstream_take`)")
        if not entry["refusals"]:
            raise Refused(f"the hand-over of session {entry['session']} passed its static check: it is frozen, not ended")
        if int(entry.get("corrections", 0)) < int(self.sealed()["downstream"].get("repair_sessions", 1)):
            raise Refused(f"the permitted correction has not been used for {arm}: a refused hand-over is corrected first")
        sessions = list(entry.get("sessions") or [name for name in (entry.get("corrects"), entry["session"]) if name])
        entry.update(terminal=study_rules.NO_RUNNABLE_SUBMISSION, sessions=sessions)
        (self.cycle / "downstream.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        self.log().add("no_runnable_submission", chosen_by="rule", evidence=sessions, arm=arm, sessions=sessions, refusals=list(entry["refusals"])[:20])
        return {"arm": arm, "terminal": entry["terminal"], "sessions": sessions, "refusals": list(entry["refusals"])}

    def comparison_tally(self) -> dict[str, Any]:
        """Host-only: the primary outcome of the sealed comparison by preparation and by arm, every assigned start counted.

        A preparation with a frozen submission: its runs on record, read as :meth:`read` reads them. A preparation
        that ended with no runnable submission: its assigned starts stay in the denominator with no success, no
        episode is executed, and the measures that only an execution gives are unmeasured. A run that is not on
        record yet is named and makes the tally incomplete; it is not counted as a failure.
        """
        test, told = self.sealed()["downstream"], self.downstream_book()
        lock = self.branch() if self.reg().get("study") else None
        slots = [slot for slot in test["order"] if slot in told["arms"] and (lock is None or lock["roles"].get(test["arms"][slot].get("arm")) is not None)]
        read = self.read(f"{self.tag}e", test.get("task"))
        each = len(test["starts"]) * len(test["letters"])
        # Final placement and handling quality are outcomes of their own (PROJECT.md D78): counted over the runs that
        # were executed, beside the primary outcome, when the evaluation tells them apart.
        # Both registered readings of the same runs are counted (PROJECT.md D79): version 8 is the primary one, and
        # the sensitivity reading, in which the registered angle of a tip is by itself no effect, is told beside it.
        apart = ("final_placement", "handling_quality")
        told_apart = "placed" in self.reg()["scoring"] or any(key in outcome for outcome in read.values() for key in apart)
        by_preparation: dict[str, dict[str, Any]] = {}
        for slot in slots:
            entry, arm = told["arms"][slot], test["arms"][slot].get("arm", slot)
            if entry.get("terminal"):
                by_preparation[slot] = {
                    "arm": arm, "preparation_outcome": entry["terminal"], "assigned": each, "executed": 0, "primary_met": 0, "denominator": each,
                    "execution_only_measures": "unmeasured: no episode was executed", "runs": [],
                }
                if told_apart:
                    # No episode was executed: neither reading has a success on its assigned starts, and there is no pair to count.
                    by_preparation[slot].update({f"{key}_met": None for key in apart}, sensitivity_primary_met=0, sensitivity_handling_quality_met=None, paired=None)
                continue
            names = [run["name"] for run in told.get("runs", ()) if run["arm"] == slot]
            on_record = [name for name in names if name in read]
            valid = [name for name in on_record if read[name]["valid"]]
            by_preparation[slot] = {
                "arm": arm, "preparation_outcome": "frozen" if entry.get("frozen") else "open", "assigned": each, "executed": len(valid),
                "primary_met": sum(1 for name in valid if read[name]["ok"]), "denominator": each - (len(on_record) - len(valid)),
                "execution_only_measures": "measured over the executed runs", "runs": valid,
                "not_valid": [name for name in on_record if not read[name]["valid"]], "not_on_record": [name for name in names if name not in read],
            }
            if told_apart:
                paired = study_rules.paired_readings({name: read[name] for name in valid})
                by_preparation[slot].update({f"{key}_met": sum(1 for name in valid if read[name].get(key)) for key in apart})
                by_preparation[slot].update(
                    sensitivity_primary_met=paired["sensitivity_primary_met"],
                    sensitivity_handling_quality_met=paired["handling_quality"][study_rules.PAIRED[0]] + paired["handling_quality"][study_rules.PAIRED[1]],
                    paired=paired,
                )
        by_arm: dict[str, dict[str, Any]] = {}
        for entry in by_preparation.values():
            total = by_arm.setdefault(entry["arm"], {"preparations": 0, "no_runnable_submission": 0, "assigned": 0, "executed": 0, "primary_met": 0, "denominator": 0})
            total["preparations"] += 1
            total["no_runnable_submission"] += entry["preparation_outcome"] == study_rules.NO_RUNNABLE_SUBMISSION
            for key in ("assigned", "executed", "primary_met", "denominator"):
                total[key] += entry[key]
            if told_apart:
                for key in (*(f"{name}_met" for name in apart), "sensitivity_primary_met", "sensitivity_handling_quality_met"):
                    total[key] = total.get(key, 0) + (entry[key] or 0)
                pairs = total.setdefault("paired_primary_outcome", {**dict.fromkeys(study_rules.PAIRED, 0), "assigned_and_not_executed": 0})
                if entry["paired"] is None:
                    pairs["assigned_and_not_executed"] += entry["assigned"]
                else:
                    for key in study_rules.PAIRED:
                        pairs[key] += entry["paired"]["primary_outcome"][key]
        complete = all(entry["preparation_outcome"] != "open" and not entry.get("not_on_record") and (entry["preparation_outcome"] != "frozen" or entry["executed"] + len(entry["not_valid"]) == each) for entry in by_preparation.values())
        return {"by_preparation": by_preparation, "by_arm": by_arm, "complete": bool(complete)}

    def paired_readings(self) -> dict[str, Any]:
        """Host-only: both registered readings of the runs on the cycle's record, as pairs, by task and by arm.

        The user (PROJECT.md D79): "Please preregister and report both scoring readings on the same trajectories. Keep
        version 8 as the primary outcome ... Use the same release reference and observation window for both readings.
        Report the paired counts by task and arm, identify how many verdicts change solely because of the tipping
        rule, and give the measured angles for those cases in the host report. This requires no additional episodes."
        Every valid run the cycle has on record is read once, as :meth:`primary` reads it: the runs of the cycle's
        state by task (those made in this cycle apart from the runs of earlier rounds it reads), the retention runs,
        and the runs of the sealed comparison by arm. A run whose evaluation is not the registered one is refused by
        its name. The cases whose verdict differs are named with the tip their evaluation measured. The whole report
        is written beside the cycle's own record on the host's side (``paired_readings.json``); it is told to no role,
        the cycle's record is given no line of it, and it is no part of what a cycle publishes.
        """
        from friday_agent.handling import SENSITIVITY_READING

        state = self.load()
        groups: dict[str, dict[str, dict[str, Any]]] = {}
        named: dict[str, str] = {}
        for run, info in sorted(state.get("runs", {}).items()):
            if info.get("valid"):
                part = "of_earlier_rounds" if info.get("kind") == "history" else "of_this_cycle"
                groups.setdefault(info["task"], {}).setdefault(part, {})[run] = self.primary(run, info["task"])
                named[run] = f"task {info['task']}, {part.replace('_', ' ')}"
        told: dict[str, Any] = {
            "readings": {"primary": f"evaluation version {self.evaluation()['version'] or 8}", "sensitivity": SENSITIVITY_READING},
            "by_task": {task: {part: study_rules.paired_readings(runs) for part, runs in parts.items()} for task, parts in groups.items()},
        }
        every: dict[str, dict[str, Any]] = {run: outcome for parts in groups.values() for runs in parts.values() for run, outcome in runs.items()}
        if (self.cycle / "retention.json").is_file():
            read = self.read(f"{self.tag}r")
            sides: dict[str, dict[str, Any]] = {}
            for run in json.loads((self.cycle / "retention.json").read_text(encoding="utf-8"))["runs"]:
                if run["name"] in read:
                    sides.setdefault(run["arm"], {})[run["name"]] = read[run["name"]]
                    named[run["name"]] = f"retention of task {self.task}, side {run['arm']}"
            told["retention"] = {side: study_rules.paired_readings(runs) for side, runs in sorted(sides.items())}
            every.update({run: outcome for runs in sides.values() for run, outcome in runs.items()})
        book = self.downstream_book() if self.reg().get("sealed") and (self.cycle / "downstream.json").is_file() else {}
        if book.get("runs"):
            test = self.sealed()["downstream"]
            read = self.read(f"{self.tag}e", test.get("task"))
            arms: dict[str, dict[str, Any]] = {}
            slots: dict[str, dict[str, Any]] = {}
            for run in book["runs"]:
                if run["name"] in read:
                    arm = test["arms"][run["arm"]].get("arm", run["arm"])
                    arms.setdefault(arm, {})[run["name"]] = read[run["name"]]
                    slots.setdefault(run["arm"], {})[run["name"]] = read[run["name"]]
                    named[run["name"]] = f"sealed comparison, arm {arm}"
            told["sealed_comparison"] = {
                "by_arm": {arm: study_rules.paired_readings(runs) for arm, runs in sorted(arms.items())},
                "by_preparation": {slot: study_rules.paired_readings(runs) for slot, runs in sorted(slots.items())},
                "assigned_and_not_executed": len(book.get("assigned_and_not_executed") or ()),
            }
            every.update({run: outcome for runs in arms.values() for run, outcome in runs.items()})
        whole = study_rules.paired_readings(every)
        told["verdicts_that_differ_by_the_tip_rule_alone"] = {
            "handling_quality": len(whole["handling_quality_differs_by_the_tip_rule_alone"]), "primary_outcome": len(whole["primary_outcome_differs_by_the_tip_rule_alone"]),
        }
        told["cases"] = [
            {
                "run": run, "of": named[run], "tipped_after_release_deg": self.release_tip(run), "final_placement": every[run].get("final_placement"),
                "primary_outcome": {"primary": bool(every[run]["primary"]), "sensitivity": bool(every[run]["sensitivity"]["primary"])},
                "handling_quality": {"primary": bool(every[run]["handling_quality"]), "sensitivity": bool(every[run]["sensitivity"]["handling_quality"])},
            }
            for run in whole["handling_quality_differs_by_the_tip_rule_alone"]
        ]
        told["met_by_the_primary_reading_only"] = whole["met_by_the_primary_reading_only"]
        told["runs_read"] = whole["runs"]
        report = self.cycle / "paired_readings.json"
        told["report"] = str(report)
        report.write_text(json.dumps(told, indent=1), encoding="utf-8")
        return told

    def read(self, prefix: str, task: str | None = None) -> dict[str, Any]:
        """Host-only: the primary outcome of every run on record whose name begins with the prefix.

        Framework 0.32.0: a retention run or a run of the downstream test that ran another bundle than the frozen one
        of its arm is told as such and has no outcome (``ok`` None, as a run that is not valid): it counts for
        nothing wherever outcomes are counted. 0.31.0 named such runs in :meth:`retention_check` and read their
        outcomes here all the same.
        """
        found = {}
        expected = self.expected_bundles()
        for directory in sorted(self.host.glob(prefix + "*")):
            if (directory / "summary.json").is_file() and (directory / self.reg()["scoring"].get("evaluation_file", "handling.v4.json")).is_file():
                bundle = json.loads((directory / "summary.json").read_text(encoding="utf-8")).get("bundle_hash")
                if directory.name in expected and bundle != expected[directory.name]:
                    found[directory.name] = {"of_another_bundle": True, "expected_bundle_hash": expected[directory.name], "bundle_hash": bundle, "valid": False, "ok": None}
                else:
                    found[directory.name] = self.primary(directory.name, task or self.task)
        return found


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One step of a learning cycle on the host")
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
        # Framework 0.42.2: every identity of code a step tells is told by the rule the registration names.
        # Framework 0.45.0: in a cycle of the fifth version a function is followed through a name a counted statement binds as well.
        with library.identity_rule(cycle.identity_rule, bound_names=cycle.fifth):
            told = step(*options.arguments)
    except Refused as refused:
        print(json.dumps({"refused": str(refused)}, indent=1))
        return 2
    print(json.dumps(told, indent=1, default=str)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
