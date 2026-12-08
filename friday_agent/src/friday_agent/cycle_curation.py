"""The host's driver of a learning cycle, second part (framework 0.31.0): the Curator, its checks, the arms and the publication rule.

See :mod:`friday_agent.cycle_core`. What this part repairs of the operator's script of framework 0.30.0, each on a
path that script never ran:

- a hand-over that keeps the library (``retain``) and asks the evaluator or the Proposer about it is routed, run with
  the published version alone, and returned to the Curator that asked (the script built a path from a missing label);
- a check whose records show otherwise than the Curator said is returned to it, also when every check rests on
  existing evidence (the script made such a hand-over final);
- an **arm** is the part of a task paired with one version of the library, frozen before any run, and checked: the
  session of the arm holds the intended part and names the intended package, whose files are the version's
  (:meth:`Curation.arm`). Every run of an arm carries the bundle it has to run under (the script ran the "after" side
  of an unadapted candidate with the published package);
- the publication rule is given the comparisons registered as required and refuses to decide on a changed package
  without its plan of runs; a regression task the registration does not hold is refused, not skipped.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import adapter_record, common_package, development, learning_cycle, library, shared_round
from friday_agent import history as development_history
from friday_agent.cycle_core import CODE_FILES, Core, Refused, _sha, package_snapshot
from friday_agent.rows import read_rows


class Curation(Core):
    """The steps of the Curator's loop and of the publication rule."""

    # ------------------------------------------------------------------------------- what the Curator is handed
    def curator_tasks(self, state: Mapping[str, Any], exclude: Sequence[str] = ()) -> dict[str, dict[str, Any]]:
        registered = self.reg()
        tasks = {}
        for name, told in registered["tasks"].items():
            part_session = self.part_of(state, name)
            records = {run: self.public / run for run, info in state["runs"].items() if info["task"] == name and info["valid"] and info["kind"] != "publication" and run not in exclude}
            earlier = {}
            if name == self.task:
                earlier = {f"session-{session}": self.out_dir(session) for session in [*registered["learning_task"].get("parts_before_the_cycle", []), *state["parts_before"]]}
            tasks[name] = {"language": told["language"], "part": self.out_dir(part_session), "earlier": earlier, "records": records, "feedback": {run: self.completed(run) for run in records}}
            if self.principles() is not None:
                tasks[name]["preferences"] = list(self.preferences(name))
        return tasks

    def all_pairs(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Every matched pair the Curator is given: the revisions of the learning task's part, and candidate against published."""
        found = [{**pair, "start": f"{self.task}/{pair['start']}"} for pair in self.pairs(state)]
        curation = state.get("curation") or {}
        if curation.get("package") and not curation.get("retain"):
            for task in self.reg()["tasks"]:
                sides = (self.arm_session(state, task, "published", create=False), self.arm_session(state, task, "candidate", create=False))
                if None not in sides:
                    found += [{**pair, "start": f"{task}/{pair['start']} (published and candidate)"} for pair in self.pairs(state, task=task, sides=((sides[0], self.published_label(state)), (sides[1], curation["package"])))]
        return found

    def cycle_record(self, directory: Any, *, tag: str, task: str, state: Mapping[str, Any]) -> dict[str, Any]:
        """What the history reads of one cycle: its record, its runs and trials, the hand-overs of its Proposer and Curator, the questions its Actor left."""
        proposals, curations, questions = {}, {}, {}
        for path in sorted((directory / "proposals").glob("*.json")) if (directory / "proposals").is_dir() else ():
            if not path.name.endswith(".refusals.json"):
                proposals[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        for refused in sorted((directory / "proposals").glob("*.refusals.json")) if (directory / "proposals").is_dir() else ():
            session = refused.name.split(".")[0]
            handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.PROPOSAL_FILE)
            if session not in proposals and not unread and isinstance(handed, Mapping):
                proposals[session] = dict(handed)
        for path in sorted((directory / "curation").glob("*.json")) if (directory / "curation").is_dir() else ():
            if not path.name.endswith(".refusals.json"):
                curations[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        for session in (state.get("sessions") or {}).get("actor") or ():
            handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.EXPECTATIONS_FILE)
            if not unread and isinstance(handed, Mapping) and handed.get("questions"):
                questions[session] = [item for item in handed["questions"] if isinstance(item, Mapping)]
        return {"tag": tag, "task": task, "log": learning_cycle.CycleLog(directory / "cycle.jsonl").entries(), "runs": state.get("runs") or {}, "trials": state.get("trials") or {},
                "proposals": proposals, "curations": curations, "questions": questions, "packages": state.get("packages") or {},
                "parts": [part for part in [(state.get("snapshots") or {}).get("start", {}).get("part"), *(state.get("parts_before") or ()), state.get("part")] if part]}

    def history(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The development history a Curator is given (framework 0.33.0): this cycle and the cycles the registration names, oldest first.

        ``history_cycles`` of the registration lists the earlier cycles whose records are authorized (``dir`` below
        the host's directory, ``tag``, ``task``). Returns ``text`` (``history.md``), ``proposals`` (by the name of
        their file) and ``told`` (the structure, for the host's record). Publication runs are not in it
        (:data:`friday_agent.history.LEFT_OUT`); nothing of a sealed comparison is in a cycle's runs.
        """
        registered = self.reg()
        cycles = []
        for item in registered.get("history_cycles") or ():
            base = self.host / item["dir"]
            cycles.append(self.cycle_record(base, tag=item["tag"], task=item["task"], state=json.loads((base / "state.json").read_text(encoding="utf-8"))))
        cycles.append(self.cycle_record(self.cycle, tag=self.tag, task=self.task, state=state))
        valid = [run for run, info in state["runs"].items() if info["valid"] and info.get("kind") not in development_history.LEFT_OUT]
        traces = self.traces(state, valid)
        versions = {label: version for cycle in cycles for version, label in cycle["packages"].items()}
        parts: dict[str, list[str]] = {}
        for cycle in cycles:
            for part in cycle["parts"]:
                if part not in parts.setdefault(cycle["task"], []):
                    parts[cycle["task"]].append(part)
        for name in registered["tasks"]:
            if self.part_of(state, name) not in parts.setdefault(name, []):
                parts[name].append(self.part_of(state, name))
        told = development_history.collect(
            cycles, facts={run: {"completed": traces[run]["completed"], "contradicted": traces[run]["contradicted"]} for run in valid},
            answers=(state.get("quality") or {}).get("answers") or {}, versions=versions, parts=parts,
        )
        proposals = {f"{cycle['tag']}-{session}": proposal for cycle in cycles for session, proposal in cycle["proposals"].items()}
        for item in told["questions"]:
            if item["by"] == "proposer" and item.get("file"):
                item["file"] = f"{item['cycle']}-{item['file']}"
        text = development_history.text(told, tasks={name: task["language"] for name, task in registered["tasks"].items()})
        return {"text": text, "proposals": proposals, "told": told}

    def proposal_words_given(self, state: Mapping[str, Any]) -> list[str]:
        """The texts of the proposals a Curator of this cycle is given: what its package may not repeat."""
        words: list[str] = []
        for proposal in self.history(state)["proposals"].values():
            words += learning_cycle.proposal_words(proposal)
        return sorted(set(words))

    def curator_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of a Curator session the fixed rule calls for (CPU)."""
        state, registered = self.load(), self.reg()
        told = self.cycle_state(state)
        step = self.next_step(state)
        if step.get("role") != "curator":
            raise Refused(f"the fixed rule does not call the Curator now: {step}")
        returning = step["trigger"] == "verification_results"
        limits, estimates = registered["limits"], registered["estimates_tokens"]
        curation = state.get("curation") or {}
        # Framework 0.38.0: a session opened on `continuation` is given the hand-over the cycle continues from, and may not
        # use again the names of checks that hand-over and the ones before it used.
        continued = state.get("continuation") if step["trigger"] == "continuation" else None
        used_ids = list(curation.get("used_ids") or (continued or {}).get("used_ids") or ())
        kind = "curator_return" if returning else "curator"
        left_after = told["tokens_left"] - estimates[kind] - told["reserve_tokens"] - told.get("ring_fence_left", 0)
        returns_left = limits["returns_to_the_curator"] - curation.get("returns", 0) - (1 if returning else 0)
        sessions_after = max(0, min(returns_left, told["sessions_left"]["curator"] - 1, left_after // estimates["curator_return"]))
        requests = limits["proposer_requests_per_curator_session"] if (told["verification_trials_left"] > 0 and told["sessions_left"]["proposer"] > 0 and left_after >= estimates["proposer"] + estimates["curator_return"]) else 0
        told_limits = {"runs": limits["evaluator_runs_per_curator_session"], "proposer_requests": requests, "sessions_after_this": int(sessions_after), "adaptations": told["adaptations_left"]}
        if self.second and returning and curation.get("adapted") and not curation.get("retain"):
            # Framework 0.33.1: parts were adapted to the candidate that comes back. One that is changed now awaits validation.
            told_limits["revised_candidate"] = "awaits_validation"
        verification = previous_out = None
        returned_runs: list[str] = []
        retained = bool(curation.get("retain"))
        # Framework 0.33.2: the answers to what the last session of the Curator asked about quality, when they come back now.
        answers_back = int((state.get("verification") or {}).get("answers") or 0) if (self.second and returning) else 0
        undelivered = self.answers_undelivered() if answers_back else []
        if returning:
            results = [dict(curation["results"][name]) for name in step["checks"]]
            returned_runs = sorted({run["name"] for result in results for run in result.get("runs") or () if run.get("name") and run.get("valid") is not False})
            verification = {
                "results": results, "records": {run: self.public / run for run in returned_runs}, "feedback": {run: self.completed(run) for run in returned_runs},
                "proposals": {name: curation["proposals"][name] for name in step["checks"] if name in curation.get("proposals", {})},
            }
            previous_out = self.out_dir(curation["session"])
        refusals: Sequence[str] = ()
        if corrects:
            refusals = json.loads((self.cycle / "curation" / f"{corrects}.refusals.json").read_text(encoding="utf-8"))
            if verification is not None:
                verification["asked"] = self.out_dir(curation["session"]) / learning_cycle.CURATION_FILE
            previous_out = self.out_dir(corrects)
        tasks = self.curator_tasks(state, exclude=returned_runs)
        given = sorted(run for task in tasks.values() for run in task["records"])
        history = [f"{record['version']}: {record.get('note') or record.get('decision')}" for record in library.versions(self.library)]
        traces = self.traces(state, given)
        local = learning_cycle.local_skills(traces, self.decisions())
        catalog = self.catalog(state)
        places = self.where()
        more: dict[str, Any] = {}
        if self.second:
            # Framework 0.33.0: the development history, rebuilt for this session; the answers on record about the runs it is
            # given; and, when results come back, what each adapted copy of a part changed.
            told_history = self.history(state)
            executed: dict[str, list[dict[str, Any]]] = {}
            for result in (verification or {}).get("results") or ():
                for run in result.get("runs") or ():
                    if run.get("name") and str(run.get("part", "")).startswith("a copy adapted") and (run.get("skill") or {}).get("executed"):
                        executed.setdefault(run["task"], []).append({"run": run["name"], "skill": result["skill"], **{key: run["skill"].get(key, 0) for key in ("control_steps", "control_steps_by_package_functions_only")}})
            adapters = curation.get("adapters") or {}
            consolidation_asked: dict[str, list[str]] = {}
            if returning and any(adapter.get("consolidation") is not None for adapter in adapters.values()):
                # Framework 0.40.0: for each run of an adapted copy that comes back, which of the functions the copy's session named
                # (the components it connected, the code of the part it kept) the public record shows on the call stack of a tool call.
                # Made for the text of this session; the state keeps the copies' records as they were taken.
                adapters = {task: dict(adapter) for task, adapter in adapters.items()}
                for task, adapter in adapters.items():
                    if adapter.get("consolidation") is None:
                        continue
                    names = adapter_record.consolidation_names(adapter["consolidation"])
                    of_the_copy = [run for run in returned_runs if run in state["runs"] and state["runs"][run]["task"] == task and state["runs"][run]["session"] == adapter["session"]]
                    adapter["ran"] = [{"run": run, **adapter_record.ran(read_rows(self.public / run, "record"), Path(json.loads((self.host / run / "summary.json").read_text(encoding="utf-8"))["plan"]["program"]).read_text(encoding="utf-8"), names)}
                                      for run in of_the_copy]
                    consolidation_asked[task] = of_the_copy
            more = {
                "second": True, "development_history": told_history["text"], "proposals": told_history["proposals"],
                "answers": self.answers_for(state, {run: run for run in [*given, *returned_runs]}, marked=True), "asking": self.asking(runs="those of `tasks/` and `verification/`", next_runs=None),
                "adapters": adapter_record.text(adapters, executed=executed) if (returning and adapters) else None,
                "answers_back": answers_back,
                **({"consolidation": consolidation_asked} if consolidation_asked else {}),
            }
        if self.third:
            # Framework 0.37.0: the whole public record of every run the session is given, and the runs that challenge a shared
            # skill laid out by a fixed rule from the public records and the answers on record.
            from friday_agent import cycle_three, skill_package

            self.exports([*given, *returned_runs])
            candidate_dir = self.out_dir(curation["session"]) / "package" if (curation.get("session") and not curation.get("retain")) else None
            shared = sorted({*skill_package.shared_entries(self.published_dir(state)), *(skill_package.shared_entries(candidate_dir) if candidate_dir is not None and candidate_dir.is_dir() else ())})
            listed = [*given, *[run for run in returned_runs if run in state["runs"]]]
            found = cycle_three.challenges(self.traces(state, listed), {run: cycle_three.timeline(read_rows(self.public / run, "record")) for run in listed}, shared=shared, answers=more["answers"])
            more.update(third=True, trajectory_cache=self.export_cache, challenges=cycle_three.challenges_text(found), part_note=registered["learning_task"].get("part_note"))
            self.log().add("challenges_given", chosen_by="rule", evidence=sorted({item["run"] for item in found}), to=f"curator:{session}", runs=len({item["run"] for item in found}), skills=sorted({item["skill"] for item in found}))
            if self.fourth:
                # Framework 0.41.0: the candidates of a task, whether the one repair is still to make, why the first candidate did
                # not enter the library when the session is opened for the next, and the host's record of where each entry has run.
                from friday_agent import cycle_four

                book = self.pilot_book(state)
                more["fourth"] = {"candidates": self.pilot_terms()["candidates"], "second": (book.get("second_due") or {}).get("why") if step["trigger"] == cycle_four.SECOND_TRIGGER else None,
                                  "repair_left": not book.get("repair"), "library_scope": self.scope_text(state)}
            self.log().add("history_given", chosen_by="host", evidence=sorted(told_history["told"]["runs"]), to=f"curator:{session}", runs=len(told_history["told"]["runs"]), questions=len(told_history["told"]["questions"]),
                           revisions=len(told_history["told"]["revisions"]), candidates=len(told_history["told"]["candidates"]), left_unanswered=len(told_history["told"]["left"]), bytes=len(told_history["text"].encode("utf-8")))
        if returning:
            # Framework 0.39.0 (the user, 2026-12-03 00:54 CST, PROJECT.md D94): what a session that is returned results is given
            # beside them, as the registration (an addendum to it) says: the user's question, facts of the process, what the host
            # established independently about the runs, and the answers about quality restored from the cycle that is continued.
            back = registered.get("return_to_the_curator") or {}
            seen = (state.get("verification") or {}).get("observations")
            if back.get("observations") and not seen:
                raise Refused("the registration returns the host's own observations with the results, and none has been taken (observations_take)")
            if back.get("question"):
                more["question"] = str(back["question"])
                more["host_notes"] = [str(line) for line in back.get("notes") or ()]
            if seen:
                more["observations"] = (self.cycle / seen["file"]).read_text(encoding="utf-8")
                if hashlib.sha256(more["observations"].encode("utf-8")).hexdigest() != seen["sha256"]:
                    raise Refused("the host's observations on disk are not the file that was taken")
            restored = sum(1 for item in more.get("answers") or () if item.get("since"))
            if restored:
                more["restored_answers"] = restored
            if told_limits.get("revised_candidate") and registered.get("revision_after_checks") == "the_users_approval":
                more["revision_awaits_approval"] = True
        handed = learning_cycle.prepare_curator(
            workspace=development._workspace(places, session), session_dir=development._session_dir(places, session), session=session, version=state["published"],
            library_dir=self.published_dir(state), tasks=tasks, traces=traces, skill_guide=self.skill_guide_text(), trigger=step["trigger"], history=history,
            allowance_tokens=registered["allowances_tokens"][kind], refusals=refusals, previous_out=previous_out,
            # Framework 0.33.2: why another role asked about quality reaches no workspace of the Curator; the preparation stops when it would.
            forbidden=[*self.sealed_words(), *(self.request_words(but="curator") if self.second else ())],
            cases={task: {case: {"scene": entry["scene"], "runs": entry["runs"]} for case, entry in listed.items()} for task, listed in catalog.items()}, limits=told_limits,
            **({"continues_from": self.out_dir(continued["session"])} if continued else {}),
            used_ids=used_ids, verification=verification, triggers=step.get("triggers") or told["curator_triggers"], local=local, pairs=self.all_pairs(state),
            retained=retained and returning and not corrects, quality=self.quality(None), **more,
        )
        awaiting = [{"task": item["task"], "skill": item["skill"]} for item in local if item["awaits"]]
        log = self.log()
        log.add("trigger", chosen_by="rule", evidence=step.get("records") or step.get("checks") or [], role="curator", trigger=step["trigger"], session=session, corrects=corrects, limits=told_limits,
                triggers=sorted(step.get("triggers") or told["curator_triggers"]), awaiting=[f"{item['task']}/{item['skill']}" for item in awaiting])
        if returning:
            log.add("results_returned", chosen_by="host", evidence=returned_runs, checks=step["checks"], to=f"curator:{session}", asked_by=f"curator:{curation['session']}",
                    **({"with_them": {key: (more[key] if key in ("restored_answers", "revision_awaits_approval") else True) for key in ("question", "observations", "restored_answers", "revision_awaits_approval") if more.get(key)}}
                       if any(more.get(key) for key in ("question", "observations", "restored_answers", "revision_awaits_approval")) else {}))
        if undelivered:
            given_now = {(item["run"], item["principle"]) for item in more["answers"]}
            log.add("answers_returned", chosen_by="host", evidence=sorted({item["run"] for item in undelivered}), to=f"curator:{session}", asked_by=f"curator:{curation['session']}", answers=len(undelivered),
                    requests=sorted({item["request"] for item in undelivered if item["request"] is not None}), in_its_quality_file=sum(1 for item in undelivered if (item["run"], int(item["principle"])) in given_now))
        if registered.get("ring_fence") and told.get("independent_round_over") and not state.get("ring_released"):
            # Framework 0.33.1 (the user, 2026-11-29 19:36): "Once that work is complete, release its actual unused balance to the
            # Curator pilot." Recorded where it first counts: at the first session opened after the independent round.
            ring = self.ring(state)
            state["ring_released"] = {"tokens": ring["tokens"], "spent": ring["spent"], "unused": ring["left"], "before_session": session}
            log.add("ring_fence_released", chosen_by="rule", tokens=ring["tokens"], spent=ring["spent"], unused=ring["left"], before_session=session, to="every later session of this cycle")
        state["sessions"]["curator"].append(session)
        state["open_session"] = {
            "role": "curator", "session": session, "trigger": step["trigger"], "limits": told_limits, "returned": list(step.get("checks") or []) if returning else [],
            "records": given + returned_runs, "cases": {task: sorted(listed) for task, listed in catalog.items()}, "used_ids": used_ids, "local": awaiting,
            **({"answers_returned": answers_back} if answers_back else {}),
            **({"consolidation": more["consolidation"]} if more.get("consolidation") else {}),
        }
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "limits": told_limits, "files": len(handed["files"]), "bytes": sum(entry["bytes"] for entry in handed["files"]), "records": len(given), "returned": handed["returned"], "awaiting": awaiting}

    def tool_names(self, state: Mapping[str, Any]) -> list[str]:
        return list(self.handover(state["part"])["tool_names"])

    # ------------------------------------------------------------------------------- the Curator's hand-over
    def curation_take(self, session: str) -> dict[str, Any]:
        """Read what a Curator session handed over: the static checks, then the routing of its checks (CPU). Nothing is run."""
        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "curator":
            raise Refused(f"session {session} is not the open session of the Curator")
        curation = state.get("curation") or {}
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.CURATION_FILE)
        published_dir = self.published_dir(state)
        retain = handed is not None and handed.get("decision") == "retain"
        candidate_dir = published_dir if retain or handed is None else self.out_dir(session) / "package"
        names = self.tool_names(state)
        package_refusals = [] if candidate_dir == published_dir else shared_round.package_refusals(candidate_dir, names, may_share_none=self.fourth)
        if candidate_dir != published_dir:
            # Framework 0.32.0: a study that registers a common file (`common_package.sha256`) takes no candidate that changed it.
            package_refusals = [*package_refusals, *common_package.common_refusals(candidate_dir, (registered.get("common_package") or {}).get("sha256"))]
        previous = self.out_dir(curation["session"]) / "package" if (opened["returned"] and curation.get("session") and not curation.get("retain")) else None
        refusals = unread or learning_cycle.curation_refusals(
            handed, parent_dir=published_dir, candidate_dir=candidate_dir, records=opened["records"], tasks=list(registered["tasks"]), package_refusals=package_refusals,
            cases=opened["cases"], returned=opened["returned"], used_ids=opened["used_ids"], limits=opened["limits"], previous_dir=previous, local=opened.get("local") or (),
            **({"second": True} if self.second else {}),
        )
        if not unread and opened.get("consolidation"):
            # Framework 0.40.0: what the candidate took over in each adapted copy, what remains local and which paths ran, as the Curator reads it.
            refusals = [*refusals, *learning_cycle.consolidation_refusals(handed, opened["consolidation"])]
        told_traces = self.traces(state, [run for run in opened["records"] if run in state["runs"]])
        if self.third:
            from friday_agent import cycle_three

            self.access(session, "curator", handed, opened["records"])
            if not refusals:
                # Framework 0.37.0: the comparison of two tasks, what an added entry returns to its caller, and what
                # difference in the records supports a behaviour kept local.
                files = [entry["path"] for entry in self.handover(session).get("files") or ()]
                last = self.exports([run for run in opened["records"] if (self.public / run).is_dir()])
                told_tasks = {}
                # Framework 0.37.1: the runs that came back with the results of its checks are runs it was given, each of its task.
                came_back = [(curation.get("results") or {}).get(name) or {} for name in opened["returned"]]
                runs_of = cycle_three.runs_given(
                    {name: self.handover(session)["records"].get(name) or {} for name in self.handover(session).get("tasks") or {}}, came_back,
                    returned=sorted(self.handover(session).get("returned_records") or ()), last=last,
                )
                for name in self.handover(session).get("tasks") or {}:
                    below = [path for path in files if path.startswith(f"tasks/{name}/")]
                    told_tasks[name] = {"files": {*below, *[path.removeprefix(f"tasks/{name}/") for path in below]}, "runs": runs_of[name]}
                refusals = cycle_three.comparison_refusals(handed, tasks=told_tasks)
        if self.fourth and not refusals:
            from friday_agent import cycle_four

            copies = sorted(curation.get("adapted") or {}) if opened["returned"] else []
            refusals = [*cycle_four.candidates_refusals(handed, records=opened["records"], limit=self.pilot_terms()["candidates"]),
                        *(cycle_four.reading_refusals(handed, copies) if not retain else []),
                        *cycle_four.repair_refusals(handed, adapted=copies, left=not self.pilot_book(state).get("repair"))]
        if self.second and not refusals and not retain:
            # Framework 0.33.0: an entry that is said supported was run by a record the session was given; and the package,
            # which sessions of the Actor read, repeats nothing of a proposal.
            # Framework 0.39.0: an entry that names a function of the package that is no shared skill is `supported` when a record the
            # session was given shows the same code of it on a call stack. Records are read for it only when an entry says so.
            of_functions = self.function_entries(handed, candidate_dir, published_dir)
            said_supported = [item["skill"] for item in handed.get("entries") or () if item.get("skill") in of_functions and item.get("status") == learning_cycle.ENTRY_STATUS[1] and item.get("change") != "withdrawn"]
            identities = {**library.implementations(candidate_dir), **{name: library.function_sha256(candidate_dir, name) for name in of_functions if name in library.package_functions(candidate_dir)}}
            refusals = learning_cycle.status_refusals(handed.get("entries") or (), candidate=identities, traces=self.with_functions(state, told_traces, said_supported) if said_supported else told_traces)
            refusals += [f"package: `{hit.split(': ', 1)[0]}` repeats a text of a proposal ({hit.split(': ', 1)[1]}): the package is read by sessions that are given none of the Proposer's words" for hit in learning_cycle.leaks(candidate_dir, self.proposal_words_given(state))]
        if self.second and not refusals:
            refusals = self.quality_take(state, session, "curator", names={run: run for run in opened["records"] if run in state["runs"]}, ahead=None)
        scopes: list[dict[str, Any]] = []
        if not refusals and handed.get("scopes"):
            # A claim of scope is checked where it is made: against the records it cites, of the same frozen implementation.
            scopes = learning_cycle.scope_results(handed["scopes"], implementations=library.implementations(candidate_dir), traces=told_traces)
            for index, item in enumerate(scopes):
                self.log().add("scope_checked", chosen_by="host", evidence=item["same_implementation"], skill=item["skill"], supported=item["supported"], status=item["status"], session=session)
                if not item["supported"]:
                    refusals = [*refusals, f"claim of scope {index + 1} (`{item['skill']}`): you said its records show the skill as `{item['shows']}`; "
                                + (("these show otherwise: " + ", ".join(f"`{found['run']}` (`{found['shows']}`)" for found in item["contradicting"]) + ". ") if item["contradicting"] else "")
                                + (("these are records of another implementation of the skill: " + ", ".join(f"`{run}`" for run in item["another_implementation"]) + ". ") if item["another_implementation"] else "")
                                + "A claim of scope cites records of the same frozen implementation that all show what it says"]
        (self.cycle / "curation").mkdir(exist_ok=True)
        if refusals:
            (self.cycle / "curation" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("curation_refused", chosen_by="host", session=session, refusals=refusals)
            state["open_session"] = None
            state["last_refused"] = {"role": "curator", "session": session}
            self.save(state)
            return {"session": session, "refusals": refusals}
        (self.cycle / "curation" / f"{session}.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
        number = curation.get("n", 0) + 1
        same = False
        if retain:
            label, number = self.published_label(state), curation.get("n", 0)
        else:
            same = curation.get("package") and not curation.get("retain") and library.snapshot_sha256(self.out_dir(curation["session"]) / "package") == library.snapshot_sha256(candidate_dir)
            if same:
                label, number = curation["package"], curation["n"]
            else:
                label = f"{self.tag}-c{number}"
                development.register_package(self.where(), label, candidate_dir, by=self.by, note=f"the learning cycle {self.tag}: candidate {number} of the library, handed over by the Curator's session {session}", tool_names=names)
        log = self.log()
        for verdict in handed.get("verdicts") or ():
            log.add("verdict", chosen_by=f"curator:{session}", evidence=[run["name"] for run in (curation["results"][verdict["check"]].get("runs") or ()) if run.get("name")], check=verdict["check"], decision=verdict["decision"], why=verdict["why"])
        for item in handed.get("considered") or ():
            log.add("considered", chosen_by=f"curator:{session}", evidence=item.get("records") or [], task=item["task"], skill=item["skill"], disposition=item["disposition"], why=item["why"], entry=item.get("entry"))
        routed = learning_cycle.route_checks(handed, candidate=library.implementations(candidate_dir), published=library.implementations(published_dir), traces=told_traces, limits=opened["limits"], retained=retain)
        # Framework 0.33.1 (the user, 2026-11-29 19:36): "If it produces a revised candidate at that point, mark that version as
        # awaiting validation and bring me the evidence and estimate before a second pair of adaptations." A candidate that
        # differs from the one the parts were adapted to is registered and recorded, and nothing of it is run in this cycle.
        awaiting = bool(self.second and opened["returned"] and not retain and not same and curation.get("adapted"))
        if awaiting:
            for told in routed:
                if told["status"] in ("to_run", "to_design"):
                    told.update(status="not_run", why_not="the candidate was revised after the adaptations of this cycle: it awaits validation, and what it takes is the user's decision")
        results = dict(curation.get("results") or {})
        candidate_told = {"label": label, "snapshot_sha256": library.snapshot_sha256(candidate_dir), "published": retain}
        for told in routed:
            told["candidate"] = candidate_told
            told["asked_in"] = session
            results[told["id"]] = told
            log.add("check_routed", chosen_by="rule", evidence=told.get("same_implementation") or [], check=told["id"], skill=told["skill"], route=told["route"], status=told["status"], asked_by=f"curator:{session}")
        log.add("candidate", chosen_by=f"curator:{session}", evidence=sorted({name for item in handed.get("entries") or () for name in item.get("supporting_records") or ()}), decision=handed["decision"], summary=handed["summary"],
                entries=[{"skill": item["skill"], "change": item["change"]} for item in handed.get("entries") or ()], package=label, adaptations=[item["task"] for item in handed.get("adaptations") or ()],
                checks=[told["id"] for told in routed], scopes=[{"skill": item["skill"], "supported": item["supported"]} for item in scopes],
                **({"expected_by_task": {item["task"]: item.get("expected_effect") for item in handed.get("adaptations") or ()}} if self.second else {}), **self.citations(state, handed, opened["records"]))
        to_run = [told["id"] for told in routed if told["status"] == "to_run"]
        to_design = [told["id"] for told in routed if told["status"] == "to_design"]
        contradicted = [told["id"] for told in routed if told["status"] == "contradicted_by_a_record_named"]
        answered = [told["id"] for told in routed if told["route"] == "existing_evidence" or told["status"] == "not_run"]
        adapted = curation.get("adapted", {}) if (not retain and label == curation.get("package")) else {}
        wanted = [item["task"] for item in handed.get("adaptations") or ()] if not retain else []
        if self.second:
            # Framework 0.33.0: the same frozen candidate is connected to a copy of the part of every task the Curator names,
            # one session of the Actor for each, as far as the registered sessions go.
            room = 0 if awaiting else max(0, int(registered["limits"]["actor_adaptation_sessions"]) - int(state.get("adaptations", 0)))
            waiting = [task for task in wanted if task not in adapted]
            adaptations = waiting[:room]
            for task in () if awaiting else waiting[room:]:
                log.add("adaptation_not_made", chosen_by="rule", task=task, why="no session of the Actor is left in this cycle for another adaptation: the part of this task runs as it is")
        else:
            adaptations = [task for task in wanted if task == self.task and task not in adapted]
            for task in wanted:
                if task != self.task:
                    log.add("adaptation_not_made", chosen_by="rule", task=task, why="an adaptation is made for the learning task only in this cycle: the part of this task runs as it is")
        state["curation"] = {
            "session": session, "n": number, "handed": handed, "package": label, "retain": retain, "results": results, "proposals": curation.get("proposals", {}),
            "used_ids": [*opened["used_ids"], *[told["id"] for told in routed]], "returns": curation.get("returns", 0) + (1 if (opened["returned"] or opened.get("answers_returned")) else 0), "adapted": adapted,
            "records": list(opened["records"]), "scopes": scopes,
        }
        if self.second:
            state["curation"]["adapters"] = (curation.get("adapters") or {}) if adapted else {}
            self.entry_statuses(state)
        # A record that shows otherwise than the Curator said is returned to it while a session of its own is left to return to.
        # Framework 0.33.2 (the user, 2026-11-29 23:54: "Make the return depend on an outstanding request with undelivered
        # answers, regardless of whether those answers say `met`, `violated`, or `undetermined`."): what this session asked
        # about quality was answered on record when its hand-over was taken, and no session of the Curator has been given
        # the answers. While a session of its own can still be opened, they are returned to it before its decision is final.
        undelivered = self.answers_undelivered() if (self.second and not awaiting and opened["limits"]["sessions_after_this"] > 0) else []
        pending = bool(to_run or to_design or (contradicted and opened["limits"]["sessions_after_this"] > 0) or undelivered)
        state["verification"] = {"adaptations": adaptations, "to_run": to_run, "to_design": to_design, "unreturned": answered if pending else [],
                                 **({"answers": len(undelivered)} if undelivered else {})} if (pending or adaptations) else None
        if undelivered:
            log.add("answers_to_return", chosen_by="rule", evidence=sorted({item["run"] for item in undelivered}), session=session, answers=len(undelivered),
                    requests=sorted({item["request"] for item in undelivered if item["request"] is not None}), checks_returned_with_them=answered,
                    what="the session asked about quality at its hand-over: the answers are returned to a session of the Curator before its decision is final")
        if contradicted and not pending:
            for name in contradicted:
                log.add("check_unresolved", chosen_by="rule", check=name, why="a record named shows otherwise than the Curator said, and no session of the Curator is left to return it to")
        state["candidate_awaiting_checks"] = state["verification"] is None
        if awaiting:
            estimates = registered["estimates_tokens"]
            tasks_to_adapt = wanted or sorted(curation.get("adapted") or ())
            state["verification"], state["candidate_awaiting_checks"] = None, False
            state["awaiting_validation"] = {
                "package": label, "session": session, "revises": curation.get("package"), "adaptations_asked": wanted, "checks_asked": [told["id"] for told in routed],
                "estimate_tokens": {"adaptations": len(tasks_to_adapt) * int(estimates["actor"]), "return_to_the_curator": int(estimates["curator_return"])},
            }
            if self.third:
                # Framework 0.37.0: the runs of the candidate as it was submitted that the revision is rechecked from, each with the
                # signs a role may know of it (:data:`friday_agent.learning_cycle.COUNTEREXAMPLE_SIGNS`).
                tested = []
                for check in opened["returned"]:
                    for run in (curation.get("results") or {}).get(check, {}).get("runs") or ():
                        if run.get("name") and run.get("valid") is not False and run.get("version") == "candidate":
                            signs = learning_cycle.counterexample_signs(completed=bool(run.get("completed")), contradicted=bool(run.get("contradicted")), answers=list((run.get("quality") or {}).values()))
                            tested.append({"check": check, "name": run["name"], "task": run["task"], "case": run["case"], "cases": state["runs"][run["name"]]["cases"], "session": state["runs"][run["name"]]["session"], "signs": signs})
                state["awaiting_validation"]["tested"] = {"package": curation.get("package"), "runs": tested}
            log.add("candidate_awaiting_validation", chosen_by="rule", evidence=[], package=label, revises=curation.get("package"), session=session,
                    entries=[{"skill": item["skill"], "change": item["change"], "status": item.get("status")} for item in handed.get("entries") or ()],
                    adaptations_asked=wanted, checks_asked=[told["id"] for told in routed], estimate_tokens=state["awaiting_validation"]["estimate_tokens"],
                    what="the Curator changed the candidate after the parts were adapted to the one it had handed over: no run has executed this version, and none is made in this cycle")
        if self.fourth:
            self.pilot_after_curation(state, session=session, handed=handed, label=label, previous=curation, candidate_dir=candidate_dir, awaiting=awaiting, retain=retain, trigger=opened["trigger"])
        state["open_session"] = None
        state.pop("last_refused", None)
        self.save(state)
        return {"session": session, "decision": handed["decision"], "package": label, "awaiting_validation": awaiting, "entries": [(item["skill"], item["change"]) for item in handed.get("entries") or ()], "adaptations": wanted,
                "checks": {told["id"]: (told["route"], told["status"]) for told in routed}, "verdicts": [(item["check"], item["decision"]) for item in handed.get("verdicts") or ()],
                "considered": [(item["task"], item["skill"], item["disposition"]) for item in handed.get("considered") or ()], "final": state["candidate_awaiting_checks"]}

    def answers_return(self) -> dict[str, Any]:
        """Reopen the Curator's loop for one return when a final hand-over left answers about quality undelivered (framework 0.33.2; CPU, no session).

        The rule of :meth:`curation_take` for a hand-over that was taken before the rule existed: the candidate awaits
        the host's runs, nothing of the loop is open, the last session of the Curator asked about quality, the answers
        are on record and no session of the Curator was given them, and a return is left. The checks of that
        hand-over, which were answered at once, are returned with them. Whatever the answers say plays no part.
        """
        state, registered = self.load(), self.reg()
        if not self.second:
            raise Refused("answers about quality belong to the second version of the cycle's harness")
        curation = state.get("curation") or {}
        if not state.get("candidate_awaiting_checks") or state.get("verification") or state.get("open_session") or state.get("to_run") or state.get("awaiting_validation") or state.get("curation_closed") or state.get("publication"):
            raise Refused("the cycle is not at a final hand-over of the Curator with nothing else open")
        undelivered = self.answers_undelivered()
        if not undelivered:
            raise Refused("no answer to a request of the Curator awaits delivery")
        returns_left = int(registered["limits"]["returns_to_the_curator"]) - int(curation.get("returns", 0))
        if returns_left <= 0 or int(registered["limits"]["sessions"]["curator"]) - len(state["sessions"]["curator"]) <= 0:
            raise Refused("no return to the Curator is left in this cycle")
        checks = [name for name, told in (curation.get("results") or {}).items() if told.get("asked_in") == curation.get("session")]
        state["verification"] = {"adaptations": [], "to_run": [], "to_design": [], "unreturned": checks, "answers": len(undelivered)}
        state["candidate_awaiting_checks"] = False
        self.log().add("answers_to_return", chosen_by="rule", evidence=sorted({item["run"] for item in undelivered}), session=curation.get("session"), answers=len(undelivered),
                       requests=sorted({item["request"] for item in undelivered if item["request"] is not None}), checks_returned_with_them=checks,
                       what="the session asked about quality at its final hand-over: the answers are returned to a session of the Curator, and its decision is final after that")
        self.save(state)
        return {"answers": len(undelivered), "runs": len({item["run"] for item in undelivered}), "checks_returned_with_them": checks, "next": self.next_step(state)}

    def advance(self) -> dict[str, Any]:
        """Apply a step of the fixed rule that is the host's own book-keeping (no session, no run)."""
        state = self.load()
        step = self.next_step(state)
        verification = state.get("verification")
        log = self.log()
        if step["step"] == "adaptation_not_made":
            log.add("adaptation_not_made", chosen_by="rule", tasks=step["tasks"], why=step["why"])
            verification["adaptations"] = []
        elif step["step"] == "check_unresolved":
            for name in step["checks"]:
                state["curation"]["results"][name].update(status="not_run", why_not=step["why"])
                log.add("check_unresolved", chosen_by="rule", check=name, why=step["why"])
            verification["unreturned"] += step["checks"]
            verification["to_design"] = []
        elif step["step"] == "results_not_returned":
            log.add("host_input", chosen_by="rule", what="results not returned", checks=step["checks"], why=step["why"])
            state["verification"] = verification = None
            state["candidate_awaiting_checks"] = True
        elif step["step"] == "stop":
            log.add("stop", chosen_by="rule", why=step["why"])
            state["stopped"] = step["why"]
        else:
            return {"nothing_to_apply": step}
        self.close_verification_if_done(state)
        self.save(state)
        return {"applied": step}

    # ------------------------------------------------------------------------------- arms: a part with a version
    def frozen(self, label: str, session: str, plan: str, note: str) -> dict[str, Any]:
        """Freeze the hand-over of a session before any run, under a label (CPU); the record when the label is frozen."""
        path = self.dev / f"frozen-{label}.json"
        if not path.is_file():
            done = self.dev_command("freeze", "--session", session, "--plan", plan, "--before-any-run", "--label", label, "--by", self.by, "--note", note)
            if done.returncode != 0 or not path.is_file():
                raise Refused(f"freeze {label}: {done.stdout[-900:]} {done.stderr[-600:]}")
        return json.loads(path.read_text(encoding="utf-8"))

    def arm_session(self, state: Mapping[str, Any], task: str, version: str, *, create: bool = True, part: str | None = None) -> str | None:
        """The session whose hand-over is the part of ``task`` with one version of the library; a pairing is written when none is.

        ``version``: ``published``, ``candidate`` (the Curator's, the published one when it kept the library), or the
        name of a released version. ``part``: another session's part of the task than the one that runs now.
        """
        registered = self.reg()
        if task not in registered["tasks"]:
            raise Refused(f"the registration holds no task `{task}`: no arm of it can be run")
        part = part or self.part_of(state, task)
        curation = state.get("curation") or {}
        candidate = version == "candidate" and not curation.get("retain", True)
        if candidate and (task == self.task or self.second) and (curation.get("adapted") or {}).get(task):
            return curation["adapted"][task]
        label = curation["package"] if candidate else self.published_label(state) if version in ("published", "candidate") else state["packages"][version]
        if self.handover(part)["package"]["label"] == label:
            return part
        name = f"{part}x{hashlib.sha256(label.encode('utf-8')).hexdigest()[:8]}"  # a session is named by letters and digits
        if not (self.dev / name / "handover.json").is_file():
            if not create:
                return None
            handed = self.handover(part)
            learning_cycle.task_session(
                self.where(), session=name, parent=part, task=task, plan=registered["plans"][task], part_dir=self.out_dir(part), package_label=label,
                tool_names=handed["tool_names"], requirements=handed.get("requirements") or (), account_required=bool(handed.get("account_required")),
            )
        return name

    def arm(self, state: Mapping[str, Any], task: str, version: str, *, part: str | None = None) -> dict[str, Any]:
        """One arm, frozen and checked: the part of ``task`` with the published version, the candidate, or a named version.

        Checked before any run: the session names the package of that version; the files of that registered package
        are the version's, byte for byte; the code the session holds is the part's (or the adaptation's). The frozen
        record gives the bundle every run of the arm has to run under.
        """
        registered = self.reg()
        curation = state.get("curation") or {}
        candidate = version == "candidate" and not curation.get("retain", True)
        session = self.arm_session(state, task, version, part=part)
        label = curation["package"] if candidate else self.published_label(state) if version in ("published", "candidate") else state["packages"][version]
        source = self.out_dir(curation["session"]) / "package" if candidate else self.library / (state["published"] if version in ("published", "candidate") else version) / library.PACKAGE_DIR
        handed = self.handover(session)
        problems = []
        if handed["package"]["label"] != label:
            problems.append(f"the session {session} names the package {handed['package']['label']}, and the arm is to run with {label}")
        if package_snapshot(self.package_dir(label)) != package_snapshot(source):
            problems.append(f"the registered package {label} is not the files of the version the arm is to run with")
        adapted = candidate and (task == self.task or self.second) and (curation.get("adapted") or {}).get(task) == session
        part = part or self.part_of(state, task)
        if not adapted:
            problems += [f"the session {session} does not hold the {name} of the part of the task ({part})" for name in CODE_FILES if (self.out_dir(part) / name).is_file() and _sha(self.out_dir(session) / name) != _sha(self.out_dir(part) / name)]
        # A frozen bundle is labelled by letters, digits and '-': a task named with an underscore is written with '-' in the label
        # (framework 0.33.0; until then no arm of such a task had been frozen, and the label of one was refused).
        frozen_label = f"{self.tag}-{task.replace('_', '-')}-{session}"
        record = None
        if not problems:
            record = self.frozen(frozen_label, session, registered["plans"][task], f"the learning cycle {self.tag}: the part of the task {task} (session {part}) with the package {label}, frozen before any run of this arm")
            if record["session"] != session or (record.get("package") or {}).get("label") != label:
                problems.append(f"the bundle frozen as {frozen_label} is of session {record['session']} with the package {(record.get('package') or {}).get('label')}, not of {session} with {label}")
        self.log().add("digest_checked", chosen_by="host", what="an arm before its runs", task=task, version=version, session=session, package=label, ok=not problems, problems=problems,
                       bundle=None if record is None else str((record.get("bundle_hash_by_ordering") or {}).get("guided") or record["bundle_hash"])[:16])
        if problems:
            raise Refused("an arm is not what it is said to be, and nothing of it is run: " + "; ".join(problems))
        return {"task": task, "version": version, "session": session, "package": label, "label": frozen_label, "bundle_hash": (record.get("bundle_hash_by_ordering") or {}).get("guided") or record["bundle_hash"]}

    def arm_run(self, state: Mapping[str, Any], name: str, arm: Mapping[str, Any], *, cases: str, case: str, how: str = "episode", **told: Any) -> dict[str, Any]:
        return {"name": name, "task": arm["task"], "session": arm["session"], "label": arm["label"], "cases": cases, "case": case, "how": how, "attempt": 1, "version": arm["version"],
                "expected_bundle_hash": arm["bundle_hash"], **told}

    def valid_run(self, state: Mapping[str, Any], *, session: str, cases: str, case: str, slot: str | None = None) -> str | None:
        found = [run for run, info in state["runs"].items() if info["valid"] and (info["session"], info["cases"], info["case"]) == (session, cases, case) and (slot is None or info.get("slot") in (None, slot))]
        return found[-1] if found else None

    # ------------------------------------------------------------------------------- the evaluator's runs of a check
    def checks_plan(self) -> dict[str, Any]:
        """The runs of the checks that are due (the route ``evaluator``, and trials the Proposer designed): written to ``to_run``."""
        state = self.load()
        step = self.next_step(state)
        if step["step"] != "evaluator_runs":
            raise Refused(f"the fixed rule does not call for the evaluator's runs now: {step}")
        curation = state["curation"]
        to_run, reused = [], []
        log = self.log()
        if self.second:
            state.setdefault("quality", {"requests": [], "answers": {}, "pending": []})
        for name in step["checks"]:
            result = curation["results"][name]
            if result["route"] == "evaluator":
                wanted = result.pop("runs")
            else:
                versions = ("published",) if curation["retain"] else ("candidate", "published")
                wanted = [{"task": trial["task"], "case": trial["case"], "cases": trial["cases"], "version": version} for trial in result["trials"] if not trial.get("refused") for version in versions]
            result["planned"], result["runs"] = wanted, []
            designer = next((trial["proposer"] for trial in result.get("trials") or () if trial.get("proposer")), None)
            chosen_by = f"curator:{result['asked_in']}" if result["route"] == "evaluator" else f"proposer:{designer}" if designer else "host"
            for asked in wanted:
                arm = self.arm(state, asked["task"], asked["version"])
                cases = asked.get("cases") or self.case_label(state, asked["task"], asked["case"])
                # Framework 0.38.0: a registration may ask that every run of a check is made anew (`matched_runs: "made_anew"`), so
                # that both sides of a pair run on the same day under the same services (the user, 2026-12-02: "Run the planned
                # eight episodes: two matched development starts per task, each run with the original and adapted program.").
                # Without it a valid run of that side from that case already on record answers, as before.
                anew = self.reg().get("matched_runs") == "made_anew"
                on_record = None if anew else self.valid_run(state, session=arm["session"], cases=cases, case=asked["case"])
                if on_record:
                    result["runs"].append(self.check_run_told({**state, "curation": curation}, on_record, name, version=asked["version"]))
                    log.add("check_run", chosen_by=chosen_by, evidence=[on_record], check=name, run=on_record, version=asked["version"], case=asked["case"], task=asked["task"], reused=True)
                    reused.append(on_record)
                    continue
                short = {"candidate": "c", "published": "p"}[asked["version"]]
                to_run.append(self.arm_run(state, f"{self.tag}-{name}-{asked['task']}-{asked['case']}-{short}", arm, cases=cases, case=asked["case"], kind="check", check=name, chosen_by=chosen_by))
        state["to_run"] = to_run
        if not to_run:
            self.after_runs(state)
        self.save(state)
        return {"to_run": [run["name"] for run in to_run], "reused": reused}

    # ------------------------------------------------------------------------------- the recheck of a revised candidate
    def recheck_plan(self) -> dict[str, Any]:
        """The runs that recheck a candidate the Curator revised after its checks came back (framework 0.37.0; CPU, no session).

        The user (2026-12-01, PROJECT.md D89): "Test the submitted candidate as written first. Freeze any revision
        separately and recheck the counterexample and earlier passing controls." The candidate as it was submitted has
        run. For each of its runs that came back, the hand-over that ran (a copy of a part adapted to the candidate,
        or a part as it is) is paired with the revised candidate without a model session, checked statically, frozen
        under a label of its own, and run once from the same case. When the pairing does not pass the static checks,
        the candidate and the adapter have to change together: nothing of that task is run, and the record says so.
        """
        state, registered = self.load(), self.reg()
        step = self.next_step(state)
        if step["step"] != "recheck":
            raise Refused(f"the fixed rule does not call for the recheck of a revised candidate now: {step}")
        waiting = state["awaiting_validation"]
        label, log = waiting["package"], self.log()
        to_run: list[dict[str, Any]] = []
        not_run: list[dict[str, Any]] = []
        arms: dict[str, dict[str, Any] | None] = {}
        for item in waiting["tested"]["runs"]:
            task, parent = item["task"], item["session"]
            if parent not in arms:
                name = f"{parent}x{hashlib.sha256(label.encode('utf-8')).hexdigest()[:8]}"
                handed = self.handover(parent)
                if not (self.dev / name / "handover.json").is_file():
                    learning_cycle.task_session(
                        self.where(), session=name, parent=parent, task=task, plan=registered["plans"][task], part_dir=self.out_dir(parent), package_label=label,
                        tool_names=handed["tool_names"], requirements=handed.get("requirements") or (), account_required=bool(handed.get("account_required")),
                    )
                refusals = self.hand_over_check(name, registered["plans"][task])
                if refusals:
                    arms[parent] = None
                    not_run.append({"task": task, "session": parent, "why": "the hand-over that ran with the candidate as it was submitted does not pass the static checks with the revised candidate: the two have to change together", "refusals": refusals})
                    log.add("recheck_not_run", chosen_by="host", task=task, session=parent, package=label, refusals=refusals)
                else:
                    frozen_label = f"{self.tag}-{task.replace('_', '-')}-{name}"
                    record = self.frozen(frozen_label, name, registered["plans"][task], f"the learning cycle {self.tag}: the hand-over of session {parent} with the revised candidate {label}, frozen before its recheck")
                    arms[parent] = {"task": task, "version": "candidate", "session": name, "package": label, "label": frozen_label, "bundle_hash": (record.get("bundle_hash_by_ordering") or {}).get("guided") or record["bundle_hash"]}
            arm = arms[parent]
            if arm is not None:
                to_run.append(self.arm_run(state, f"{self.tag}-rc{state['curation']['n']}-{task}-{item['case']}", arm, cases=item["cases"], case=item["case"], how="check", kind="recheck", check=item["check"], of=item["name"], parent=parent, signs_before=item["signs"]))
        waiting["recheck"] = {"not_run": not_run, "runs": [], "planned": [run["name"] for run in to_run]}
        state["to_run"] = to_run
        log.add("recheck_planned", chosen_by="rule", evidence=[item["name"] for item in waiting["tested"]["runs"]], package=label, revises=waiting["revises"], runs=[run["name"] for run in to_run], not_run=[item["task"] for item in not_run])
        if not to_run:
            self.after_runs(state)
        self.save(state)
        return {"package": label, "to_run": [run["name"] for run in to_run], "not_run": not_run}

    # ------------------------------------------------------------------------------- publication
    def required_comparisons(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The comparisons a changed package has to pass, from the registration and the trials that ran in this cycle."""
        registered = self.reg()["publication"]
        found = [{"kind": "acceptance", "task": self.task, "start": case, "cases": self.case_label(state, self.task, case), "how": "episode"} for case in registered["acceptance"]]
        found += [{"kind": "acceptance", "task": self.task, "start": neutral, "cases": trial["cases"], "case": trial["case"], "how": "episode"} for neutral, trial in sorted(state["trials"].items())
                  if trial["task"] == self.task and any(info["case"] == trial["case"] and info["cases"] == trial["cases"] for info in state["runs"].values())]
        # Regression cases: registered validation starts under one label (run as checks of the frozen arm), or, without a
        # label, development cases of the catalog (run as episodes of the frozen arm's session). The label may be given
        # task by task (framework 0.32.0): a task it does not name takes its cases from the catalog.
        labels = registered["regression"].get("cases")
        by_task = labels if isinstance(labels, Mapping) else {task: labels for task in registered["regression"]["tasks"]}
        for task in by_task:
            if task not in registered["regression"]["tasks"]:
                raise Refused(f"the registration names a label for the task `{task}` and lists no regression case of it")
        for task, listed in registered["regression"]["tasks"].items():
            if task not in self.reg()["tasks"]:
                raise Refused(f"the registration lists regression cases of the task `{task}` and holds no such task: nothing is skipped silently")
            label = by_task.get(task)
            found += [{"kind": "regression", "task": task, "start": case, "cases": label or self.case_label(state, task, case), "how": "check" if label else "episode"} for case in listed]
        return found

    def publication_plan(self) -> dict[str, Any]:
        """The paired runs of the publication rule for the Curator's final hand-over: written to ``to_run`` (CPU)."""
        state = self.load()
        if not state.get("candidate_awaiting_checks"):
            raise Refused("no final hand-over of the Curator awaits the publication rule")
        curation = state["curation"]
        if curation["retain"]:
            state["publication"] = {"required": [], "slots": {}, "retain": True}
            self.save(state)
            return {"retain": True, "to_run": []}
        candidate_dir = self.out_dir(curation["session"]) / "package"
        of_functions = self.function_entries(curation["handed"], candidate_dir, self.published_dir(state))
        if of_functions:
            # Framework 0.39.0: the publication rule says what supports a shared skill (executed, with its predicted effects
            # confirmed, in a run that met its requirements). It does not say what supports a function no planner selects.
            raise Refused(f"the candidate lists {of_functions}, function(s) of the package that are no shared skill: the publication rule does not say what supports such an entry, and whether the candidate is published is the user's decision")
        if library.same_code(self.published_dir(state), candidate_dir):
            state["publication"] = {"required": [], "slots": {}, "documentation_only": True}
            self.save(state)
            return {"documentation_only": True, "to_run": []}
        required = self.required_comparisons(state)
        slots: dict[str, dict[str, Any]] = {}
        to_run = []
        for item in required:
            for version in ("published", "candidate"):
                arm = self.arm(state, item["task"], version)
                case = item.get("case", item["start"])
                slot = f"{item['kind']}|{item['task']}|{item['start']}|{version}"
                slots[slot] = {"session": arm["session"], "cases": item["cases"], "case": case}
                if self.valid_run(state, session=arm["session"], cases=item["cases"], case=case) is None:
                    to_run.append(self.arm_run(state, f"{self.tag}-pub-{item['task']}-{item['start']}-{version[0]}", arm, cases=item["cases"], case=case, how=item["how"], kind="publication", slot=slot))
        state["publication"] = {"required": [{key: item[key] for key in ("kind", "task", "start")} for item in required], "slots": slots}
        state["to_run"] = to_run
        self.save(state)
        return {"to_run": [run["name"] for run in to_run], "required": len(required), "taken_from_the_record": 2 * len(required) - len(to_run)}

    def settle(self) -> dict[str, Any]:
        """Apply the publication rule to the Curator's final hand-over (CPU): a new version, a candidate kept beside, or the library as it is."""
        if self.fourth:
            return self.pilot_settle()
        state, registered = self.load(), self.reg()
        curation = state["curation"]
        handed = curation["handed"]
        log = self.log()
        if state.get("to_run"):
            raise Refused("runs are due: the publication rule is applied when they are on record")
        if state.get("refusals"):
            log.add("publication_refused", chosen_by="host", why=state["refusals"])
            raise Refused("the host refused a step of this cycle, and no version is decided on: " + "; ".join(state["refusals"]))
        book = state.get("publication")
        if book is None:
            log.add("publication_refused", chosen_by="host", why=["the plan of the publication runs was not made"])
            raise Refused("the plan of the publication runs was not made (publication_plan): a hand-over is not decided on without it")
        published_dir = self.published_dir(state)
        candidate_dir = published_dir if curation["retain"] else self.out_dir(curation["session"]) / "package"
        documentation_only = (not curation["retain"]) and library.same_code(published_dir, candidate_dir)

        def side(slot: str) -> tuple[str | None, bool | None]:
            told = book["slots"][slot]
            run = self.valid_run(state, session=told["session"], cases=told["cases"], case=told["case"])
            return run, None if run is None else self.primary(run, slot.split("|")[1])["ok"]

        acceptance, regression, candidate_runs = [], [], []
        for item in book["required"]:
            (parent_run, parent_ok), (candidate_run, candidate_ok) = (side(f"{item['kind']}|{item['task']}|{item['start']}|{version}") for version in ("published", "candidate"))
            pair = {"task": item["task"], "start": item["start"], "parent_ok": parent_ok, "candidate_ok": candidate_ok, "parent_missing": parent_run is None, "runs": {"published": parent_run, "candidate": candidate_run}}
            (acceptance if item["kind"] == "acceptance" else regression).append(pair)
            if candidate_run is not None:
                candidate_runs.append((candidate_run, item["task"]))
        if not curation["retain"]:
            candidate_runs += [(run, info["task"]) for run, info in state["runs"].items() if info["package"] == curation["package"] and info["valid"] and (run, info["task"]) not in candidate_runs]
        told = self.traces(state, [run for run, _ in candidate_runs])

        def supports(run: str, task: str, skill: str) -> bool:
            entry = told[run]["skills"].get(skill) or {}
            return entry.get("executed", 0) > 0 and entry.get("verified", 0) >= entry["executed"] and bool(self.primary(run, task)["ok"])

        before, after = library.implementations(published_dir), library.implementations(candidate_dir)
        changed = [item["skill"] for item in handed.get("entries") or () if item["change"] != "withdrawn" and before.get(item["skill"]) != after.get(item["skill"])]
        effects = {skill: [run for run, task in candidate_runs if supports(run, task, skill)] for skill in changed}
        valid = [run for run, info in state["runs"].items() if info["valid"]]
        every = self.traces(state, valid)
        goals = {name: task["language"] for name, task in registered["tasks"].items()}
        uses = [
            {"skill": skill, "implementation": every[run]["implementations"][skill], "goal": goals[state["runs"][run]["task"]], "record": run, "verified": entry["verified"] >= entry["executed"], "quality_met": bool(self.primary(run, state["runs"][run]["task"])["ok"])}
            for run in valid for skill, entry in every[run]["skills"].items() if entry["available"] and entry["executed"]
        ]
        unresolved = {name: result.get("why_not") or result["status"] for name, result in (curation.get("results") or {}).items() if result["status"] in ("not_run", "not_supported_by_the_records_named", "contradicted_by_a_record_named", "to_run", "to_design", "designed")}
        unsupported = [f"`{item['skill']}`: {item['restriction']}" for item in curation.get("scopes") or () if not item["supported"]]
        if documentation_only and not (curation.get("scopes") or ()):
            unsupported.append("the package changes no code and no entry, and states no claim of scope")
        number = curation["n"]
        version = f"L{len(library.versions(self.library))}"
        settled = library.settle_candidate(
            self.library, name=f"{self.tag}-c{number}", version=version, parent=state["published"], package_dir=candidate_dir,
            proposal={**handed, "unresolved_checks": unresolved, "checks_as_routed": curation.get("results") or {}, "claims_of_scope_as_checked": curation.get("scopes") or []},
            proposed_by={"role": "curator", "session": curation["session"]}, static_refusals=[], acceptance=acceptance, regression=regression, effects=effects, uses=uses, label=curation["package"],
            required=book["required"], unsupported=unsupported, documentation_only=documentation_only,
        )
        log.add("candidate_settled", chosen_by="host", evidence=sorted({run for run, _ in candidate_runs}), decision=settled["decision"], reasons=settled["reasons"], version=settled.get("version"),
                candidate=f"{self.tag}-c{number}", unresolved_checks=sorted(unresolved), required=len(book["required"]), documentation_only=documentation_only)
        if settled["decision"] == "publish":
            state["published"] = version
            state["packages"][version] = curation["package"]
            if (curation.get("adapted") or {}).get(self.task):
                state["parts_before"].append(state["part"])
                state["part"] = curation["adapted"][self.task]
            for task, adapted_session in sorted((curation.get("adapted") or {}).items()) if self.second else ():
                if task != self.task:
                    # Framework 0.33.0: the copy adapted to the published candidate is the part of that task from here on; the part it was copied from is kept and named.
                    state.setdefault("task_parts_before", {}).setdefault(task, []).append(self.part_of(state, task))
                    state.setdefault("task_parts", {})[task] = adapted_session
        self.record_decisions(state, curation)
        state["candidate_awaiting_checks"], state["curation_closed"], state["verification"] = False, True, None
        state["revised_since_curation"] = []
        state["settled"] = {"decision": settled["decision"], "reasons": settled["reasons"], "version": settled.get("version")}
        self.save(state)
        host_only = {"acceptance": [(run["start"], run["parent_ok"], run["candidate_ok"]) for run in acceptance], "regression": [(run["task"], run["start"], run["parent_ok"], run["candidate_ok"]) for run in regression],
                     "effects": {skill: len(runs) for skill, runs in effects.items()}}
        return {"decision": settled["decision"], "reasons": settled["reasons"], "version": settled.get("version"), "host_only": host_only, "unresolved": unresolved,
                "evidence": {skill: (level["level"], {goal: len(runs) for goal, runs in level["supported_by"].items()}) for skill, level in (settled.get("evidence") or {}).items()}}

    # ------------------------------------------------------------------------------- the fourth version of the harness (framework 0.41.0)
    def pilot_after_curation(self, state: dict[str, Any], *, session: str, handed: Mapping[str, Any], label: str, previous: Mapping[str, Any], candidate_dir: Path, awaiting: bool, retain: bool, trigger: str) -> None:
        """What a hand-over of the Curator means for the candidates and the one repair of a task (CPU; nothing is run).

        The user: "If the first candidate has a specific, repairable defect, allow one repair. Retest both source
        tasks when shared code changes and the affected task when only its adapter changes." A package whose code
        differs from the one the copies were adapted to is the repair of the shared code: the third version's recheck
        runs it from every case of the checks that came back. A package that differs in its documentation alone needs
        no run. A repair of one task's adapter leaves the package as it is: the copy of that task is adapted anew by a
        session of the Actor, and that task's cases are run again (:meth:`retest_plan`).
        """
        from friday_agent import cycle_four

        book, log = self.pilot_book(state), self.log()
        book["candidates"] = [dict(item) for item in handed.get("candidates") or ()]
        log.add("candidates_recorded", chosen_by=f"curator:{session}", evidence=sorted({run for item in book["candidates"] for run in item.get("records") or ()}), session=session, trigger=trigger,
                candidates=[{key: item.get(key) for key in ("rank", "name", "kind", "responsibility", "shared", "local")} for item in book["candidates"]], package=label, implements=(book["candidates"][0]["name"] if book["candidates"] and not retain else None))
        if trigger == cycle_four.SECOND_TRIGGER:
            book["second_due"] = None
        waiting = state.get("awaiting_validation")
        if awaiting and waiting is not None:
            waiting["tested_session"] = previous["session"]
            if library.same_code(self.out_dir(previous["session"]) / "package", candidate_dir):
                waiting["documentation_only"] = True
                log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind="documentation_only", package=label, revises=previous.get("package"),
                        what="the package differs from the tested candidate in its documentation alone: the same code ran, and no run is made for it")
            elif book.get("repair"):
                waiting["not_run"] = "the one repair of this candidate has been made: the package changed now is recorded and not run, and the decision is on the candidate as it was last tested"
                log.add("repair_recorded", chosen_by="rule", session=session, kind="refused", package=label, revises=previous.get("package"), what=waiting["not_run"])
            else:
                book["repair"] = {"kind": cycle_four.REPAIR_KINDS[0], "session": session, "package": label, "revises": previous.get("package")}
                log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind=cycle_four.REPAIR_KINDS[0], package=label, revises=previous.get("package"),
                        what="the code of the candidate was changed after its checks came back: it is frozen apart and run once from each case of those checks, with the copies as they were adapted")
            return
        asked = handed.get("repair")
        if asked and not retain and state["curation"].get("adapted", {}).get(asked["task"]):
            task = asked["task"]
            before = state["curation"]["adapted"].pop(task)
            state["curation"].setdefault("adapters_before_a_repair", {})[task] = (state["curation"].get("adapters") or {}).get(task)
            book["repair"] = {"kind": cycle_four.REPAIR_KINDS[1], "task": task, "session": session, "copy_before": before, "planned": None, "runs": []}
            state["verification"] = {"adaptations": [task], "to_run": [], "to_design": [], "unreturned": []}
            state["candidate_awaiting_checks"] = False
            log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind=cycle_four.REPAIR_KINDS[1], task=task, package=label, copy_before=before,
                    what="the adapter of one task is repaired: a session of the Actor adapts a copy of that task's part anew, and that task's cases are run again")

    def retest_plan(self) -> dict[str, Any]:
        """The runs that retest a task whose adapter was repaired (CPU, no session): the new copy, from each case the copy before it ran from."""
        state = self.load()
        step = self.next_step(state)
        if step["step"] != "retest":
            raise Refused(f"the fixed rule does not call for the retest of a repaired adapter now: {step}")
        book, curation = self.pilot_book(state), state["curation"]
        repair, task = book["repair"], book["repair"]["task"]
        arm = self.arm(state, task, "candidate")
        tested = [(check, run) for check, result in (curation.get("results") or {}).items() for run in result.get("runs") or ()
                  if run.get("name") and run.get("valid") is not False and run.get("version") == "candidate" and run.get("task") == task]
        to_run = [self.arm_run(state, f"{self.tag}-rt{curation['n']}-{task}-{run['case']}", arm, cases=state["runs"][run["name"]]["cases"], case=run["case"], kind="retest", check=check, of=run["name"]) for check, run in tested]
        repair["planned"] = [item["name"] for item in to_run]
        state["to_run"] = to_run
        self.log().add("retest_planned", chosen_by="rule", evidence=[run["name"] for _check, run in tested], task=task, session=arm["session"], package=arm["package"], runs=repair["planned"])
        if not to_run:
            self.after_runs(state)
        self.save(state)
        return {"task": task, "to_run": repair["planned"]}

    def pilot_pairs(self, state: Mapping[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        """The matched runs of the candidate's verification, by task and case: the part as it runs now, and the adapted copy with the candidate as it is decided on."""
        from friday_agent import cycle_four

        curation, book = state["curation"], state.get("pilot") or {}
        sides: dict[tuple[str, str], dict[str, Any]] = {}
        for result in (curation.get("results") or {}).values():
            for run in result.get("runs") or ():
                if run.get("name") and run.get("valid") is not False and run.get("version") in ("candidate", "published"):
                    sides.setdefault((run["task"], run["case"]), {})[run["version"]] = run["name"]
        waiting, repair = state.get("awaiting_validation") or {}, book.get("repair") or {}
        if waiting.get("rechecked"):
            revised = {(run["task"], run["case"]): run["name"] for run in (waiting.get("recheck") or {}).get("runs") or ()}
            for key, side in sides.items():
                if "candidate" in side:
                    side["candidate_before_the_repair"], side["candidate"] = side["candidate"], revised.get(key)
        elif repair.get("kind") == cycle_four.REPAIR_KINDS[1] and repair.get("retested"):
            again = {(run["task"], run["case"]): run["name"] for run in repair.get("runs") or ()}
            for key, side in sides.items():
                if key[0] == repair["task"] and "candidate" in side:
                    side["candidate_before_the_repair"], side["candidate"] = side["candidate"], again.get(key)
        return sides

    def pilot_settle(self) -> dict[str, Any]:
        """Decide on the Curator's candidate by the rule of the fourth version (CPU): the next version of the library, or the candidate kept beside it.

        The user: "A component exercised in one source task may be offered to the next Actor with that limited scope
        clearly recorded." The matched runs of the candidate's checks are what the existing decision rule reads
        (:func:`friday_agent.library.decide`): a candidate enters the library when a copy of at least one task was
        adapted to it and run, no adapted copy lost a run the part itself met the registered primary outcome in, and
        every entry it adds or changes ran in at least one such run of a copy. A function of the package that is no
        shared skill is such an entry: the record shows it by the tool calls made with it on the call stack. Where
        each entry ran is put on record beside the versions (``scope.json``), and no regression run of another task is
        made: the library is this sequence's own. When the first candidate does not enter and the Curator ranked
        another, a session of the Curator is due for it; what is not handed over is archived as it was described.
        """
        from friday_agent import cycle_four, skill_package

        state, registered = self.load(), self.reg()
        if state.get("to_run"):
            raise Refused("runs are due: the candidate is decided on when they are on record")
        step = self.next_step(state)
        if step["step"] != "settle":
            raise Refused(f"the fixed rule does not call for the decision on a candidate now: {step}")
        curation, book, log = state["curation"], self.pilot_book(state), self.log()
        handed, waiting = curation["handed"], state.get("awaiting_validation") or {}
        published_dir = self.published_dir(state)
        retain = bool(curation["retain"])
        session = waiting["tested_session"] if waiting.get("not_run") else curation["session"]
        label = waiting["revises"] if waiting.get("not_run") else curation["package"]
        candidate_dir = published_dir if retain else self.out_dir(session) / "package"
        name = f"{self.tag}-c{curation['n']}" + ("r" if retain and (self.library / library.CANDIDATES_DIR / f"{self.tag}-c{curation['n']}").exists() else "")
        version = f"L{len(library.versions(self.library))}"
        sides = {} if retain else self.pilot_pairs(state)
        pairs, ran = [], {}
        entries = [] if retain else [item["skill"] for item in handed.get("entries") or () if item.get("change") in ("added", "changed", "split")]
        shared = {} if retain else skill_package.shared_entries(candidate_dir)
        functions = {} if retain else library.package_functions(candidate_dir)
        ran = {entry: [] for entry in entries}
        for (task, case), side in sorted(sides.items()):
            parent, candidate = side.get("published"), side.get("candidate")
            pair = {"task": task, "start": case, "parent_ok": None if parent is None else self.primary(parent, task)["ok"], "candidate_ok": None if candidate is None else self.primary(candidate, task)["ok"],
                    "parent_missing": parent is None, "runs": {"published": parent, "candidate": candidate, **({"candidate_before_the_repair": side["candidate_before_the_repair"]} if "candidate_before_the_repair" in side else {})}}
            pairs.append(pair)
            if candidate is None:
                continue
            info = state["runs"][candidate]
            traces = self.traces(state, [candidate])[candidate]
            for entry in entries:
                if entry in shared:
                    executed = (traces["skills"].get(entry) or {}).get("executed", 0) > 0 and traces["implementations"].get(entry) == library.implementation_sha256(candidate_dir, entry)
                elif entry in functions:
                    use = self.function_use(candidate, info, entry)
                    executed = use.get("tool_calls", 0) > 0 and use.get("implementation_sha256") == library.function_sha256(candidate_dir, entry)
                else:
                    executed = False
                if executed:
                    ran[entry].append({"run": candidate, "task": task, "start": case, "ok": bool(pair["candidate_ok"])})
        inputs = cycle_four.release_inputs(pairs, ran)
        documentation_only = (not retain) and library.same_code(published_dir, candidate_dir)
        unsupported = [f"`{item['skill']}`: {item['restriction']}" for item in curation.get("scopes") or () if not item["supported"]]
        if documentation_only and not (curation.get("scopes") or ()):
            unsupported.append("the package changes no code and no entry, and states no claim of scope")
        unresolved = {check: result.get("why_not") or result["status"] for check, result in (curation.get("results") or {}).items() if result["status"] in ("not_run", "not_supported_by_the_records_named", "contradicted_by_a_record_named", "to_run", "to_design", "designed")}
        settled = library.settle_candidate(
            self.library, name=name, version=version, parent=state["published"], package_dir=candidate_dir,
            proposal={**handed, "unresolved_checks": unresolved, "checks_as_routed": curation.get("results") or {}, "scope_by_the_hosts_record": inputs["scope"], "repair": book.get("repair"), "candidates_as_ranked": book.get("candidates")},
            proposed_by={"role": "curator", "session": session}, static_refusals=[], acceptance=inputs["acceptance"], regression=[], effects=inputs["effects"], uses=[], label=label,
            required=inputs["required"], unsupported=unsupported, documentation_only=documentation_only,
        )
        candidates = book.get("candidates") or []
        decided = (candidates[0]["name"] if candidates else None) if not retain else None
        log.add("candidate_settled", chosen_by="host", evidence=sorted({run for side in sides.values() for run in side.values() if run}), decision=settled["decision"], reasons=settled["reasons"], version=settled.get("version"),
                candidate=name, of_the_curators_candidates=decided, pairs=[{key: pair[key] for key in ("task", "start", "parent_ok", "candidate_ok")} for pair in pairs],
                ran={entry: [{key: item[key] for key in ("run", "task", "ok")} for item in runs] for entry, runs in ran.items()}, unresolved_checks=sorted(unresolved), rule="friday_agent.cycle_four: the matched runs of the candidate's checks, read by friday_agent.library.decide")
        book["settled"].append({"candidate": name, "of_the_curators_candidates": decided, "decision": settled["decision"], "reasons": settled["reasons"], "version": settled.get("version"), "package": label, "session": session,
                                "pairs": pairs, "ran": ran, "scope": inputs["scope"], "repair": book.get("repair")})
        if settled["decision"] == "publish":
            state["published"] = version
            state["packages"][version] = label
            self.scope_enter(state, version=version, package_dir=candidate_dir, ran=ran)
        elif not retain:
            log.add("candidate_archived", chosen_by="rule", candidate=name, of_the_curators_candidates=decided, decision=settled["decision"], reasons=settled["reasons"],
                    not_handed_over=[item["name"] for item in candidates[1:]], what="the candidate is kept beside the library with the reasons; the library stays as it is")
        self.record_decisions(state, curation)
        state["candidate_awaiting_checks"], state["verification"] = False, None
        if state.get("awaiting_validation"):
            state.setdefault("validations", []).append(state["awaiting_validation"])
            state["awaiting_validation"] = None
        state["revised_since_curation"] = []
        state["settled"] = {"decision": settled["decision"], "reasons": settled["reasons"], "version": settled.get("version")}
        left = int(registered["limits"]["sessions"]["curator"]) - len(state["sessions"]["curator"])
        if settled["decision"] not in ("publish", "retain") and len(candidates) >= 2 and not book.get("second_tried") and left > 0:
            # "If there is no supported repair or the retest still fails, the Curator may try the second candidate. Archive the remaining ideas."
            book["second_tried"] = True
            book["second_due"] = {"candidate": candidates[1]["name"], "why": "; ".join(settled["reasons"])[:900], "after": name}
            state["curation_closed"] = False
            log.add("second_candidate_due", chosen_by="rule", after=name, candidate=candidates[1]["name"], why=settled["reasons"])
        else:
            state["curation_closed"] = True
        self.save(state)
        return {"decision": settled["decision"], "reasons": settled["reasons"], "version": settled.get("version"), "candidate": name, "second_due": book.get("second_due"),
                "host_only": {"pairs": [(pair["task"], pair["start"], pair["parent_ok"], pair["candidate_ok"]) for pair in pairs], "ran": {entry: len(runs) for entry, runs in ran.items()}}}

    def scope_enter(self, state: Mapping[str, Any], *, version: str, package_dir: Path, ran: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
        """Enter where the entries of a version ran into the host's record of scope (``scope.json`` beside the versions). Written whole, kept with the library."""
        registered = self.reg()
        languages = {name: task["language"] for name, task in registered["tasks"].items()}
        record = self.scope_record()
        functions = library.package_functions(package_dir)
        for entry, runs in ran.items():
            told = record.setdefault(entry, {"since": version, "file": (functions.get(entry) or {}).get("file"), "tasks": {}})
            for item in runs:
                if not item.get("ok"):
                    continue
                of_task = told["tasks"].setdefault(item["task"], {"language": languages.get(item["task"], item["task"]), "starts": [], "runs": [], "how": {}})
                if item["start"] not in of_task["starts"]:
                    of_task["starts"].append(item["start"])
                if item["run"] not in of_task["runs"]:
                    of_task["runs"].append(item["run"])
                    of_task["how"][item["run"]] = item.get("how", "a copy of the task's part adapted to the candidate, in the Curator's verification")
        path = self.library / "scope.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
        self.log().add("scope_recorded", chosen_by="host", evidence=sorted({item["run"] for runs in ran.values() for item in runs if item.get("ok")}), version=version,
                       entries={entry: sorted(record[entry]["tasks"]) for entry in ran if entry in record})
        return record

    def citations(self, state: Mapping[str, Any], handed: Mapping[str, Any], given: Sequence[str]) -> dict[str, Any]:
        """Host-only, for the report: what a Curator was given and what its hand-over cites (framework 0.33.0); empty in a cycle of the first version.

        The user (PROJECT.md D82): "distinguish evidence available to the Curator from evidence it actually cited.
        Attribute an abstraction to the latest Proposer trial only if the decision record supports that link." The
        runs of this cycle's passes (the trials the Proposer chose and the retests of a revision that followed) are
        told apart among what is cited.
        """
        if not self.second:
            return {}
        cited = learning_cycle.cited_records(handed, given)
        of_the_passes = sorted(run for run, info in state["runs"].items() if info["task"] == self.task and info["kind"] in ("trial", "test") and info.get("handed_case") in state["trials"] | {case: None for case in self.reg()["revision_tests"]["plain_starts"]})
        return {"available_runs": len(given), "cited": cited, "runs_of_this_cycles_passes": of_the_passes, "cited_runs_of_this_cycles_passes": sorted(set(of_the_passes) & {*cited["named"], *cited["mentioned"]})}

    def record_decisions(self, state: Mapping[str, Any], curation: Mapping[str, Any]) -> None:
        """Keep, with the library, what the Curator decided of each skill of a task's own, and on which records."""
        considered = curation["handed"].get("considered") or ()
        if not considered:
            return
        traces = self.traces(state, [run for run in curation.get("records") or () if run in state["runs"]])
        listed = {(item["task"], item["skill"]): item for item in learning_cycle.local_skills(traces)}
        decisions = self.decisions()
        for item in considered:
            seen = listed.get((item["task"], item["skill"]), {"runs": [], "endings": {}, "parts": []})
            decisions[f"{item['task']}/{item['skill']}"] = {
                "disposition": item["disposition"], "why": item["why"], "entry": item.get("entry"), "session": curation["session"], "cycle": self.tag, "library_after": state["published"],
                "records": list(seen["runs"]), "endings": sorted(seen["endings"]), "parts": list(seen["parts"]),
            }
        path = self.library / "considered.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(decisions, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
