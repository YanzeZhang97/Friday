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

import copy
import hashlib
import json
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any

import friday_agent
from friday_agent import adapter_record, common_package, compatibility, development, learning_cycle, library, quality_feedback, shared_calls, shared_round, side_by_side, skill_package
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
                # Framework 0.43.0: a part may be revised after its copy was adapted (a counterexample found late). The copy is set
                # beside the version it was adapted from, so that no pair mixes two versions of a program.
                original = ((curation.get("adapters") or {}).get(task) or {}).get("original") if self.fifth else None
                sides = (self.arm_session(state, task, "published", create=False, part=original), self.arm_session(state, task, "candidate", create=False))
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

    def history(self, state: Mapping[str, Any], *, summaries: bool = True) -> dict[str, Any]:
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
            # Framework 0.43.3: for a Curator of a cycle of the fifth version, a paired test is told with every choice of its starts and with
            # the starts that were frozen. The session that chooses the next task is given the history as it was.
            **({"selections": True} if (self.fifth and summaries) else {}),
        )
        proposals = {f"{cycle['tag']}-{session}": proposal for cycle in cycles for session, proposal in cycle["proposals"].items()}
        for item in told["questions"]:
            if item["by"] == "proposer" and item.get("file"):
                item["file"] = f"{item['cycle']}-{item['file']}"
        text = development_history.text(told, tasks={name: task["language"] for name, task in registered["tasks"].items()}, summaries=summaries)
        return {"text": text, "proposals": proposals, "told": told}

    def proposal_words_given(self, state: Mapping[str, Any]) -> list[str]:
        """The texts of the proposals a Curator of this cycle is given: what its package may not repeat."""
        words: list[str] = []
        for proposal in self.history(state)["proposals"].values():
            words += learning_cycle.proposal_words(proposal)
            if self.fifth:
                # Framework 0.43.1: what a session wrote of a pair, of a look at a scene and of two runs from the same scene is given
                # to the Curator (its history, its trace of a request) and may not go on into a package, which sessions of the Actor read.
                from friday_agent import cycle_five

                words += cycle_five.words_of(proposal)
        return sorted(set(words))

    @side_by_side.during      # framework 0.59.3: the timelines and the digests of the runs are made by a few processes, which are ended when this returns or raises
    def curator_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of a Curator session the fixed rule calls for (CPU)."""
        state, registered = self.load(), self.reg()
        told = self.cycle_state(state)
        step = self.next_step(state)
        if step.get("role") != "curator":
            raise Refused(f"the fixed rule does not call the Curator now: {step}")
        returning = step["trigger"] == "verification_results"
        # Framework 0.43.2 (PROJECT.md D112): a session that corrects the cases of a hand-over's checks, and nothing else of it.
        refused_last = state.get("last_refused") or {}
        starts_only = bool(self.fifth and corrects and refused_last.get("starts_only") and refused_last.get("session") == corrects)
        limits, estimates = registered["limits"], registered["estimates_tokens"]
        curation = state.get("curation") or {}
        # Framework 0.38.0: a session opened on `continuation` is given the hand-over the cycle continues from, and may not
        # use again the names of checks that hand-over and the ones before it used.
        continued = state.get("continuation") if step["trigger"] == "continuation" else None
        used_ids = list(curation.get("used_ids") or (continued or {}).get("used_ids") or ())
        kind = "curator_return" if returning else "curator"
        left_after = told["tokens_left"] - estimates[kind] - told["reserve_tokens"] - told.get("ring_fence_left", 0)
        returns_left = limits["returns_to_the_curator"] - curation.get("returns", 0) - (1 if returning else 0)
        sessions_after = max(0, min(returns_left, told["sessions_left"]["curator"] - (0 if starts_only else 1), left_after // estimates["curator_return"]))
        requests = limits["proposer_requests_per_curator_session"] if (told["verification_trials_left"] > 0 and told["sessions_left"]["proposer"] > 0 and left_after >= estimates["proposer"] + estimates["curator_return"]) else 0
        if self.fifth:
            # Framework 0.43.0: "one optional Proposer request per task, usable at its first hand-over or after it sees matched results".
            requests = min(requests, max(0, self.five_terms()["requests"] - (1 if self.five_book(state)["request"] else 0)))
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
            # Framework 0.46.0: a run that a check cites for its original side was not made for the check. It stays where it was made, among
            # the development records of its task, and the results name it as cited (:func:`friday_agent.cited_runs.told_line`).
            returned_runs = sorted({run["name"] for result in results for run in result.get("runs") or () if run.get("name") and run.get("valid") is not False and not run.get("cited")})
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
        # Framework 0.59.4 (the user, 2026-12-18; :mod:`friday_agent.correction_account`): where the registration says so, a session that corrects a
        # refused hand-over is given, after the refusals, what the host adds to them: what they read together, what the checks of the next stage find
        # in the same files, and what the hand-overs of this correction before it were refused for. A session that corrects the cases of a
        # hand-over's checks alone is told what it was told.
        correction = self.correction_told(corrects) if (corrects and not starts_only and self.correction_account) else None
        tasks = self.curator_tasks(state, exclude=returned_runs)
        given = sorted(run for task in tasks.values() for run in task["records"])
        history = [f"{record['version']}: {record.get('note') or record.get('decision')}" for record in library.versions(self.library)]
        traces = self.traces(state, given)
        # Framework 0.56.0 (:mod:`friday_agent.across_tasks`): where the registration says so, a decision is open again as well on what a skill of
        # another task's own showed since it was made.
        local = learning_cycle.local_skills(traces, self.decisions_read(state), **({"across": True} if self.evidence_across_tasks else {}), **({"selective": True} if self.selective_review else {}))
        if self.selective_review:
            # Framework 0.57.0 (:mod:`friday_agent.selective_review`): a decision that only another task's execution speaks to awaits nothing: whether the
            # session looks at it again is its own choice. In a session after the first hand-over of a round, the decisions that hand-over looked at
            # again await a decision like every skill that awaited one then: the hand-over that closes the round says what becomes of each.
            from friday_agent import selective_review

            local = selective_review.with_looked(local, curation.get(selective_review.FIELD))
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
            from friday_agent import cycle_three

            self.exports([*given, *returned_runs])
            candidate_dir = self.out_dir(curation["session"]) / "package" if (curation.get("session") and not curation.get("retain")) else None
            shared = sorted({*skill_package.shared_entries(self.published_dir(state)), *(skill_package.shared_entries(candidate_dir) if candidate_dir is not None and candidate_dir.is_dir() else ())})
            listed = [*given, *[run for run in returned_runs if run in state["runs"]]]
            # Framework 0.59.3: the timelines of the runs are made side by side (cycle_three.timelines); 0.59.2 read their records one after another here.
            found = cycle_three.challenges(self.traces(state, listed), cycle_three.timelines({run: self.public / run for run in listed}), shared=shared, answers=more["answers"])
            more.update(third=True, trajectory_cache=self.export_cache, challenges=cycle_three.challenges_text(found), part_note=registered["learning_task"].get("part_note"))
            self.log().add("challenges_given", chosen_by="rule", evidence=sorted({item["run"] for item in found}), to=f"curator:{session}", runs=len({item["run"] for item in found}), skills=sorted({item["skill"] for item in found}))
            if self.fourth:
                # Framework 0.41.0: the candidates of a task, whether the one repair is still to make, why the first candidate did
                # not enter the library when the session is opened for the next, and the host's record of where each entry has run.
                from friday_agent import cycle_four

                book = self.pilot_book(state)
                if not returning and step["trigger"] != cycle_four.SECOND_TRIGGER and not corrects:
                    self.frontier_uses(state)       # what the program of this task took from the library, read before the Curator reviews it
                frontier = self.frontier()
                entries = frontier["entries"]
                due = book.get("second_due") or {}
                languages = {name: task["language"] for name, task in registered["tasks"].items()}
                more["fourth"] = {"candidates": self.pilot_terms()["candidates"], "earlier": any(entry["task"] != self.task for entry in entries.values()),
                                  "second": {"why": due.get("why"), "item": due.get("item")} if step["trigger"] == cycle_four.SECOND_TRIGGER else None,
                                  "repair_left": not book.get("repair"), "library_scope": self.scope_text(state),
                                  # Framework 0.43.2: what a session noticed of an entry while it verified another item is told with the frontier.
                                  "frontier": cycle_four.frontier_text(entries, languages=languages, **({"notes": frontier["notes"]} if self.late_ideas else {}),
                                                                       **({"observations": frontier["observations"]} if self.fifth and frontier.get("observations") else {}),
                                                                       # Framework 0.53.0: the comparisons of two tasks' skills that earlier sessions made.
                                                                       **({"compared": frontier.get("whole_skills") or (), "accounts": True} if self.whole_skills else {})),
                                  **({"late": True} if self.late_ideas else {}), **({"function_scopes": True} if self.function_scopes else {})}
                if self.fifth:
                    # Framework 0.43.0: whether the one request of this task is still to make; and, when results come back, which
                    # program a failure of a run of the checks belongs to, with both versions of a program the Actor revised.
                    # Framework 0.43.1: when the answer to its request comes back, the way from its question to each run (`verification/request.md`).
                    more["fifth"] = {"request_left": requests > 0, **(self.late_texts(state, step["checks"]) if returning else {}), **({"starts_only": True} if starts_only else {}),
                                     # Framework 0.46.0: where the registration cites runs, the task says how the original side of a replacement check is made.
                                     **({"cites": True} if self.cites else {}),
                                     # Framework 0.49.0: where the registration says so, the hand-over that states an outcome may keep the library as it was.
                                     **({"keeps": True} if self.keep_after_verification else {}),
                                     # Framework 0.50.0: where the registration says so, the hand-over that makes the one repair of a round may say what holds if the repair still fails.
                                     **({"keeps_if_repair_fails": True} if self.keep_if_repair_fails else {}),
                                     # Framework 0.51.0: where the registration says so, the host carries the candidates and the ranking of a round forward, and the task says so.
                                     **({"carried": True} if self.carry_forward else {}),
                                     # Framework 0.53.0: where the registration says so, the task tells the comparison of two tasks' skills part by part, and a
                                     # session that is returned the runs is given the host's account of the item (:mod:`friday_agent.skill_account`).
                                     # Framework 0.58.0: where the registration also says so, the smaller part of a comparison may be one the published library holds already.
                                     **({"whole_skills": {"tasks": len(tasks), **({"account": self.skill_account_text(state)} if returning else {}), **({"already": True} if self.shared_already else {})}}
                                        if self.whole_skills else {}),
                                     # Framework 0.56.0: where the registration says so, the skills of every task's own side by side, with what was recorded of
                                     # other tasks since each decision (:mod:`friday_agent.across_tasks`).
                                     **({"evidence_across_tasks": {"local_skills": self.local_skills_across(state, local, tasks, traces)}} if self.evidence_across_tasks else {}),
                                     # Framework 0.57.0: where the registration says so, what is new is told once and the earlier decisions are an archive; the files
                                     # are written with the workspace, from the same list, declarations and record of calls.
                                     # Framework 0.58.0: where the registration also says so, the questions no look settled are written beside the archive
                                     # (:mod:`friday_agent.look_evidence`), and the task says how a look settles a question and what becomes of an open one.
                                     **({"selective_review": {**dict(zip(("listed", "declarations", "entered"), (local, *self.skills_described(state, local, tasks)), strict=True)),
                                                              **({"evidence": {"questions": self.questions_book()}} if self.look_evidence else {})}} if self.selective_review else {}),
                                     # Framework 0.44.0: the calls into the functions of the library, as the host recorded them, for every run the session is given.
                                     "shared_calls": self.calls_text(state, [*given, *[run for run in returned_runs if run in state["runs"]]])}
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
            library_dir=self.published_dir(state), tasks=tasks, traces=traces, trigger=step["trigger"], history=history,
            # Framework 0.46.0 (PROJECT.md D117): where the registration says so, the session is given what every program has (`api.md`), and
            # section 12 of its guide tells the rule of the check its package is put to.
            skill_guide=compatibility.guide_text(self.skill_guide_text()) if self.library_compatibility else self.skill_guide_text(),
            **({"api_text": self.api_text()} if self.library_compatibility else {}),
            allowance_tokens=registered["allowances_tokens"][kind], refusals=refusals, previous_out=previous_out,
            # Framework 0.33.2: why another role asked about quality reaches no workspace of the Curator; the preparation stops when it would.
            forbidden=[*self.sealed_words(), *(self.request_words(but="curator") if self.second else ())],
            # Framework 0.43.2: in a cycle of the fifth version every case is marked as eligible for a replacement check, or with the evidence that is missing.
            cases=self.cases_marked(state) if self.fifth else {task: {case: {"scene": entry["scene"], "runs": entry["runs"]} for case, entry in listed.items()} for task, listed in catalog.items()}, limits=told_limits,
            **({"continues_from": self.out_dir(continued["session"])} if continued else {}),
            used_ids=used_ids, verification=verification, triggers=step.get("triggers") or told["curator_triggers"], local=local, pairs=self.all_pairs(state),
            retained=retained and returning and not corrects, quality=self.quality(None), **({"correction": correction} if correction is not None else {}), **more,
        )
        awaiting = [{"task": item["task"], "skill": item["skill"]} for item in local if item["awaits"]]
        log = self.log()
        log.add("trigger", chosen_by="rule", evidence=step.get("records") or step.get("checks") or [], role="curator", trigger=step["trigger"], session=session, corrects=corrects, limits=told_limits,
                triggers=sorted(step.get("triggers") or told["curator_triggers"]), awaiting=[f"{item['task']}/{item['skill']}" for item in awaiting],
                **({"corrects_the_cases_of_its_checks_alone": True, "counts_as_a_correction": False} if starts_only else {}))
        if correction is not None:
            # The user, 2026-12-19: "a `correction_account_given` event with `given=false` must not be counted as a session receiving additional
            # feedback." A session whose task was given the account has the line of one name; one the term held for and whose task is the task it
            # would have been has the line of another, with why; and what could not be made or read of the account has a line of its own.
            from friday_agent import correction_account

            told_of_it = dict(handed.get("correction_account_told") or correction["told"])
            for failure in [*correction["failures"], *([f"the account was not added to the task: {told_of_it['failed']}"] if told_of_it.get("failed") else [])]:
                log.add(correction_account.FAILED, chosen_by="rule", session=session, corrects=corrects, at="preparation", error=failure,
                        went_on="the session is prepared as it would have been without what could not be made or read; the refusals it is given are what they were")
            if told_of_it.get("given"):
                log.add(correction_account.GIVEN, chosen_by="rule", to=f"curator:{session}", session=session, corrects=corrects, **{key: value for key, value in told_of_it.items() if key != "given"},
                        what="the account of the correction so far, after the refusals in the task of the session that corrects a refused hand-over: made by rule from the role's own hand-overs, "
                             "the refusals its sessions were given and the published library; no check and no limit is changed by it")
            else:
                log.add(correction_account.NOT_GIVEN, chosen_by="rule", to=f"curator:{session}", session=session, corrects=corrects, hand_overs=told_of_it.get("hand_overs") or [],
                        why="it could not be made or added (see the line of what failed)" if (told_of_it.get("failed") or (correction["failures"] and correction["text"] is None)) else "the host had nothing to add to the refusals",
                        what="the term held for this session, which corrects a refused hand-over, and its task is the task it would have been without the term: no account was added to it")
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
        if starts_only:
            state.setdefault("starts_corrections", []).append(session)      # it uses none of the Curator's sessions (cycle_state)
        state["open_session"] = {
            **({"starts_correction": corrects} if starts_only else {}),
            "role": "curator", "session": session, "trigger": step["trigger"], "limits": told_limits, "returned": list(step.get("checks") or []) if returning else [],
            "records": given + returned_runs, "cases": {task: sorted(listed) for task, listed in catalog.items()}, "used_ids": used_ids, "local": awaiting,
            # Framework 0.57.0: the session was prepared under the term, and is taken under it whatever the registration says by then.
            # Framework 0.58.0: likewise the term on what a look rests on, with the keys of the questions that were open when the session was prepared.
            **({"selective": {"optional": [[item["task"], item["skill"]] for item in local if item.get("optional")],
                              **({"evidence": {"questions_open": self.questions_open()}} if self.look_evidence else {})}} if self.selective_review else {}),
            **({"answers_returned": answers_back} if answers_back else {}),
            **({"consolidation": more["consolidation"]} if more.get("consolidation") else {}),
        }
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "limits": told_limits, "files": len(handed["files"]), "bytes": sum(entry["bytes"] for entry in handed["files"]), "records": len(given), "returned": handed["returned"], "awaiting": awaiting,
                **({"correction_account": dict(handed.get("correction_account_told") or correction["told"])} if correction is not None else {})}

    def correction_told(self, corrects: str) -> dict[str, Any]:
        """The account a session that corrects the hand-over of ``corrects`` is given, and what the record keeps of it (framework 0.59.4; :mod:`friday_agent.correction_account`).

        The hand-overs of the correction are read from this cycle's record: the hand-overs of the Curator the host refused one after
        another, each made by the session that corrected the one before it, up to ``corrects``. Of each, what its session was told
        it was refused for (the file the host keeps the refusals in) and the files as the host keeps them; of the last, what the
        host put on record when it refused it. ``text`` is None when there is nothing to add to the refusals.

        The user, 2026-12-19: "ensure that a failure in optional diagnostic generation does not unnecessarily block the existing
        correction path. [...] make any diagnostic failure visible in the host's audit records." Nothing here stops the
        preparation of the session: a record of the host's that cannot be read is left out (the hand-over is then told with its
        refusals alone), an account that cannot be made is not given, and ``failures`` says what and why, for the cycle's record.
        """
        from friday_agent import correction_account

        hand_overs: list[dict[str, Any]] = []
        failures: list[str] = []
        try:
            for item in correction_account.sequence(self.log().entries(), corrects) or [corrects]:
                refused = self.cycle / "curation" / f"{item}.refusals.json"
                record, unread = correction_account.kept(self.cycle, item)
                if unread:
                    failures.append(f"what the host put on record of the hand-over of session {item} beside its refusals was not read: {unread}")
                hand_overs.append({"session": item, "refusals": json.loads(refused.read_text(encoding="utf-8")) if refused.is_file() else [], "files": correction_account.files(self.out_dir(item)), "account": record})
            made = correction_account.account(hand_overs)
            return {"text": made["text"], "told": correction_account.told_record(hand_overs, made), "failures": failures}
        except Exception as error:      # noqa: BLE001 - the account is what the host adds: the session is prepared without it
            failures.append(correction_account.safe(f"the account could not be made: {type(error).__name__}: {error}")[:400])
            return {"text": None, "told": correction_account.told_record(hand_overs, None), "failures": failures}

    def correction_shown(self, session: str) -> dict[str, Any] | None:
        """Put on record whether the stream of a session that was given an account shows the lines of it; None for a session that was given none (framework 0.59.4).

        The user, 2026-12-19: "Please ensure that future analysis can reliably distinguish: [...] Whether the model was shown that
        feedback, where observable from its tool stream." A session reads its task with the tool `Read`, and its stream keeps what
        came back: the account counts as shown when one of its lines of ``task.md`` did (:func:`friday_agent.correction_account.shown_record`).
        A session that left no stream (a stand-in) is told as that. Nothing is decided by it, and nothing it cannot read stops the
        hand-over from being read.
        """
        from friday_agent import correction_account, look_evidence

        try:
            told = self.handover(session).get("correction_account_told") or {}
            if not told.get("given") or not told.get("lines"):
                return None
            directory = development._session_dir(self.where(), session)
            record = json.loads((directory / "session.json").read_text(encoding="utf-8")) if (directory / "session.json").is_file() else {}
            stream = record.get("stream")
            found = correction_account.shown_record(look_evidence.shown([stream]) if stream and Path(stream).is_file() else None, told["lines"])
        except Exception as error:      # noqa: BLE001 - what a later analysis reads; the hand-over is read whatever this finds
            self.log().add(correction_account.FAILED, chosen_by="rule", session=session, at="take", error=correction_account.safe(f"{type(error).__name__}: {error}")[:400],
                           went_on="the hand-over is read as it would have been; whether the session was shown its account is not on record")
            return None
        self.log().add(correction_account.SHOWN, chosen_by="rule", session=session, **found,
                       what="whether a `Read` of the session returned lines of the account at the end of its task, by its stream; what the session made of them is not read")
        return found

    def correction_recorded(self, session: str, facts: Mapping[str, Any] | None, read_ahead: Mapping[str, Any] | None, published: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
        """Put on record, beside the refusals of a hand-over, what the host can add to them for the session that corrects it (framework 0.59.4; :mod:`friday_agent.correction_account`).

        ``facts``: what the checks of the claims of scope read where they refused. ``read_ahead``: what the checks of the next stage
        find in the same files, or None when they were made anyway or cannot be made. ``published``: what the hand-over does with
        the claims of scope the published library makes (:meth:`published_claims_read`), or None where that was not read. The
        refusals themselves are in their own file and in their own line of the record, as before; nothing here decides whether a
        hand-over is taken.

        The record is kept in a directory of the cycle that holds nothing else and that no reader of the cycle's hand-overs reads
        (:data:`friday_agent.correction_account.ACCOUNT_DIR`), and is written whole or not at all. Whatever goes wrong in making
        or writing it is put in the cycle's record and stops nothing: the hand-over was refused before this was called, and the
        session that corrects it is then given its refusals alone. Returns the record, or None when none was written.
        """
        from friday_agent import correction_account

        try:
            facts = dict(facts or {})
            told = {"session": session, "format": correction_account.FORMAT, "framework_version": friday_agent.FRAMEWORK_VERSION, "together": correction_account.together(facts),
                    "ahead": dict(read_ahead) if read_ahead is not None else None,
                    "facts": {key: facts[key] for key in ("notes", "notes_compared", "share_scope", "scope") if key in facts} if ("notes" in facts or "share_scope" in facts) else None,
                    "published": dict(published) if published is not None else None,
                    # The user, 2026-12-19 (the twenty-third task of the first campaign): what a check of the form asked of each field it refused for, and the form of what was there.
                    "fields": list(facts.get("fields") or ()), "fields_not_read": list(facts.get("fields_not_read") or ())}
            correction_account.keep(self.cycle, session, told)
        except Exception as error:      # noqa: BLE001 - the record is what the host adds to a refusal that stands
            self.log().add(correction_account.FAILED, chosen_by="rule", session=session, at="refusal", error=correction_account.safe(f"{type(error).__name__}: {error}")[:400],
                           went_on="the hand-over is refused by its refusals, which are on record as they were; nothing was put on record beside them")
            return None
        self.log().add(correction_account.RECORDED, chosen_by="rule", session=session, read_together=len(told["together"]), read_ahead=None if read_ahead is None else len(read_ahead["refusals"]),
                       ahead_not_read=None if read_ahead is None else read_ahead["not_read"], ahead_checks=None if read_ahead is None else read_ahead["checks"],
                       read_fields={"refusals": len(told["fields"]), "fields": sum(len(item["asked"]) for item in told["fields"]), "not_met": sum(1 for item in told["fields"] for one in item["asked"] if not one["met"]),
                                    "of_what_is_read_ahead": len((read_ahead or {}).get("fields") or ()), "not_read": len(told["fields_not_read"])},
                       kept_in=f"{correction_account.ACCOUNT_DIR}/{session}.json",
                       what="beside the refusals of a hand-over: what the checks of the claims of scope read on both sides where they refused, what the checks of the form asked of each field they "
                            "refused for and the form of what was there, and what the checks of the next stages find in the same files; kept apart from the refusals, which are what they were")
        if read_ahead is not None and read_ahead["not_read"]:
            self.log().add(correction_account.FAILED, chosen_by="rule", session=session, at="read_ahead", error=read_ahead["not_read"],
                           went_on="nothing is told of the checks that come next; the hand-over is refused by its refusals, which are what they were" if not read_ahead["refusals"] else
                                   "of the checks that come next, what the ones that could be read find is told and nothing of the ones named here; the hand-over is refused by its refusals, which are what they were")
        if told["fields_not_read"]:
            self.log().add(correction_account.FAILED, chosen_by="rule", session=session, at="fields", error=correction_account.safe("; ".join(told["fields_not_read"]))[:400],
                           went_on="the fields of that refusal are not told; the hand-over is refused by its refusals, which are what they were")
        return told

    def published_claims_read(self, session: str, handed: Mapping[str, Any], *, candidate_dir: Path, published_dir: Path, records: Sequence[str], package_read: bool) -> dict[str, Any] | None:
        """Put on record what a hand-over that changes the package does with the claims of scope the published library makes; None when that library makes none (framework 0.59.4).

        The user, 2026-12-19: "Recognize existing structured scope declarations that are absent from its candidate package. [...]
        Distinguish intentional changes in applicability from accidental omissions during correction." And: "Avoid blindly copying
        obsolete claims, forcing the Curator to retain every historical declaration, introducing automatic executable preconditions
        from textual restrictions, or silently modifying a submitted package on the Curator's behalf."

        Read by :func:`friday_agent.correction_account.published_claims` from the two catalogs, ``scopes`` of the hand-over, the runs
        the session was given, and the identity of the code of what each published claim is about in the two packages (the identity
        the checks of a hand-over compare entries by). A package its own checks refuse is not read (``package_read``), as the
        checks of the claims of scope do not read it. One line of the cycle's record for every such hand-over, taken or refused;
        where it is refused, what was read goes with the host's record of it to the session that corrects it. Nothing is written
        into a package, nothing of a hand-over is changed, and nothing here decides whether it is taken: whatever goes wrong is put
        in the cycle's record and the hand-over is read as it would have been.
        """
        from friday_agent import correction_account

        try:
            published = learning_cycle._scope_notes(published_dir)
            if not published:
                return None
            code: dict[str, str] | None = None
            if package_read:
                before, after = library.implementations(published_dir), library.implementations(candidate_dir)
                functions_before, functions_after = library.package_functions(published_dir), library.package_functions(candidate_dir)
                code = {}
                for name in sorted({note.get("scope_of") for note in published if isinstance(note.get("scope_of"), str)}):
                    try:
                        if name in before or name in after:
                            code[name] = "gone" if name not in after else "same" if before.get(name) == after[name] else "other"
                        elif name in functions_after:
                            code[name] = "same" if name in functions_before and library.function_sha256(published_dir, name) == library.function_sha256(candidate_dir, name) else "other"
                        else:
                            code[name] = "gone"
                    except (KeyError, ValueError, SyntaxError):
                        code[name] = "unread"
            read = correction_account.published_claims(published, learning_cycle._scope_notes(candidate_dir) if package_read else None, handed.get("scopes"), code=code, records=records)
            if read is None:
                return None
            self.log().add(correction_account.PUBLISHED, chosen_by="rule", session=session, decision=correction_account.safe(str(handed.get("decision"))), **correction_account.published_counts(read),
                           what="what a hand-over that changes the package does with the claims of scope the published library makes: objects, names of runs and identities of code compared, "
                                "nothing of what a claim says read; it decides nothing, and nothing is copied into the package")
            return read
        except Exception as error:      # noqa: BLE001 - what the host adds for a later reader: the hand-over is read whatever this finds
            self.log().add(correction_account.FAILED, chosen_by="rule", session=session, at="published_claims", error=correction_account.safe(f"{type(error).__name__}: {error}")[:400],
                           went_on="the hand-over is read as it would have been; what it does with the claims of the published library is not on record and is told to no session")
            return None

    def tool_names(self, state: Mapping[str, Any]) -> list[str]:
        return list(self.handover(state["part"])["tool_names"])

    # ------------------------------------------------------------------------------- the Curator's hand-over
    def curation_take(self, session: str) -> dict[str, Any]:
        """Read what a Curator session handed over: the static checks, then the routing of its checks (CPU). Nothing is run."""
        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "curator":
            raise Refused(f"session {session} is not the open session of the Curator")
        if self.correction_account:
            # Framework 0.59.4 (the user, 2026-12-19): of a session that was given the account, whether its stream shows the lines of it. It decides nothing.
            self.correction_shown(session)
        curation = state.get("curation") or {}
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.CURATION_FILE)
        carried = None
        if self.carry_forward and not unread and isinstance(handed, Mapping):
            # Framework 0.51.0 (the user, 2026-12-10, PROJECT.md D128; :mod:`friday_agent.carried_forward`): "The ranking was frozen before
            # verification. Prefer having the host carry it forward so the Curator can focus on what the evidence supports and what to do
            # with the candidate." A hand-over after the first of a round is taken with the candidates and the ranking the first froze: it
            # may leave them out, and a ranking it gives names the same item in every place, by its name or by its ID. What it says
            # otherwise of them is refused below with every other refusal; the session's own file stays as it was handed over.
            from friday_agent import carried_forward

            frozen = self.frozen_round(state, opened)
            if frozen is not None:
                handed, carried = carried_forward.read(handed, frozen=frozen, late=self.late_ideas)
                self.log().add("round_carried_forward", chosen_by="rule", session=session, first_hand_over=carried["first_hand_over"], ranking=carried["ranking"], candidates=carried["candidates"], texts=carried["texts"],
                               refused=bool(carried["refusals"]), rule=carried["rule"],
                               what="a hand-over after the first of a round, read with the candidates and the ranking that hand-over froze: what it left out is carried forward, and what it says of them is what was frozen or is refused")
        published_dir = self.published_dir(state)
        retain = handed is not None and handed.get("decision") == "retain"
        candidate_dir = published_dir if retain or handed is None else self.out_dir(session) / "package"
        # Framework 0.49.0 (the user, 2026-12-10, PROJECT.md D126; :mod:`friday_agent.kept_back`): a hand-over that follows the runs of a round's
        # verification, in which a package was tested, and says `retain` keeps the library as it was before the round. The host takes
        # the published version, as with any `retain`; the candidates of the round are read against the package as it was tested.
        keeps = self.keeps_after_verification(state, opened, curation, retain)
        names = self.tool_names(state)
        package_refusals = [] if candidate_dir == published_dir else shared_round.package_refusals(candidate_dir, names, may_share_none=self.fourth)
        if candidate_dir != published_dir:
            # Framework 0.32.0: a study that registers a common file (`common_package.sha256`) takes no candidate that changed it.
            package_refusals = [*package_refusals, *common_package.common_refusals(candidate_dir, (registered.get("common_package") or {}).get("sha256"))]
        incompatible: list[str] = []
        if candidate_dir != published_dir and self.library_compatibility and handed is not None:
            # Framework 0.46.0 (the user, 2026-12-07, PROJECT.md D117): "At hand-over, check the entire candidate package under the same
            # compatibility rules a downstream Actor faces. If a dependency is unavailable, tell the Curator which library function
            # references which missing name, so it can correct the code at its source." The whole package is read by itself, by the rule
            # of the check of a program; nothing is run, and what the host keeps of it says nothing of what the code does. Its refusals
            # stand beside the others of the hand-over: the package can be read, so everything else of the hand-over is checked as it is.
            found = compatibility.missing_names(candidate_dir, names)
            if found["read"]:
                alone = compatibility.program_check(candidate_dir, names)      # the check of a program itself, on the package with a program that defines nothing
                incompatible = compatibility.refusals(found, alone)
                kept = compatibility.record(found, names, alone)
                self.log().add("compatibility_checked", chosen_by="host", session=session, package_snapshot_sha256=library.snapshot_sha256(candidate_dir), compatible=kept["compatible"], missing=kept["missing"],
                               functions_read=kept["functions_read"], rule=kept["rule"], names_given_sha256=kept["names_given_sha256"], says_nothing_of_behaviour=True,
                               the_check_of_a_program_on_the_package_alone=kept["the_check_of_a_program_on_the_package_with_a_program_that_defines_nothing"],
                               what="the candidate package read by itself, by the rule the program of a task is checked by: every name a function reads is defined by the package or given to every program")
        previous = self.out_dir(curation["session"]) / "package" if (opened["returned"] and curation.get("session") and not curation.get("retain")) else None
        told_traces = self.traces(state, [run for run in opened["records"] if run in state["runs"]])
        from friday_agent import selective_review

        selective: dict[str, Any] | None = None
        if opened.get("selective") is not None:
            # Framework 0.57.0 (:mod:`friday_agent.selective_review`): the skills as the session was told them; the decisions its completed looks name,
            # which it answers for like the skills that await a decision; and the ones it may look at again and did not, which are not given again.
            listed_now = selective_review.with_looked(learning_cycle.local_skills(told_traces, self.decisions_read(state), across=True, selective=True), curation.get(selective_review.FIELD))
            carried_questions = curation.get(selective_review.FIELD)
            # Framework 0.58.0 (:mod:`friday_agent.look_evidence`): in a session that was prepared under that term, a decision is given again only by
            # a look that settled its question; one that left its question open names its decisions without answering for them.
            evidence = opened["selective"].get("evidence")
            named = {} if carried_questions else selective_review.looked(handed, listed_now, settled_only=evidence is not None)
            could = sorted(tuple(pair) for pair in opened["selective"].get("optional") or ())      # as the session was told, at its preparation
            answered = [key for key in could if key in named]
            selective = {"listed": listed_now, "frozen": carried_questions, "looked": answered, "optional": [key for key in could if key not in answered], "evidence": evidence,
                         # What the Curator's sessions of this cycle were shown, read from their streams; None where one of them left none (a stand-in).
                         "reads": self.shown_to_the_curator(state) if evidence is not None and not carried_questions else None}
        # Framework 0.59.4 (:mod:`friday_agent.correction_account`): where the registration says so, the checks of the claims of scope put what they read
        # where they refuse into `facts`. What is refused is the same with it and without it.
        facts: dict[str, Any] | None = {} if self.correction_account else None
        # The same term (the user, 2026-12-19, on the claims of scope a version loses): of a hand-over that changes the package, what it does with the
        # claims the published library makes. Read before the checks and apart from them; it decides nothing and changes no file.
        published_read = (self.published_claims_read(session, handed, candidate_dir=candidate_dir, published_dir=published_dir, records=opened["records"], package_read=not package_refusals)
                          if self.correction_account and not unread and isinstance(handed, Mapping) and not retain else None)
        refusals = unread or learning_cycle.curation_refusals(
            handed, parent_dir=published_dir, candidate_dir=candidate_dir, records=opened["records"], tasks=list(registered["tasks"]), package_refusals=package_refusals,
            cases=opened["cases"], returned=opened["returned"], used_ids=opened["used_ids"], limits=opened["limits"], previous_dir=previous,
            local=[*(opened.get("local") or ()), *[{"task": task, "skill": skill} for task, skill in (selective or {}).get("looked") or ()]],
            **({"optional": selective["optional"]} if selective and selective["optional"] else {}),
            **({"settled": True} if selective and selective.get("evidence") is not None else {}),
            **({"second": True} if self.second else {}), **({"function_scopes": True} if self.function_scopes else {}),
            # Framework 0.56.0: in a cycle that brings a decision back on what other tasks showed, what is said of a skill may name an entry the
            # published library holds already and the hand-over leaves as it is. A decision that shared something earlier is given again so.
            **({"standing": True} if self.evidence_across_tasks else {}),
            **({"facts": facts} if facts is not None else {}),
        )
        if not unread and incompatible:
            refusals = [*refusals, *incompatible]
        if not unread and selective is not None:
            # Framework 0.57.0: the questions the hand-over raised about earlier decisions and the looks it took, read as a form. A hand-over after
            # the first of a round leaves them as the first gave them.
            refusals = [*refusals, *selective_review.refusals(handed, listed=selective["listed"], records=opened["records"], traces=told_traces,
                                                              frozen=selective["frozen"].get("handed") if selective["frozen"] else None, **({"evidence": True} if selective["evidence"] is not None else {}),
                                                              **({"facts": facts} if facts is not None else {}))]
            if selective["evidence"] is not None:
                # Framework 0.58.0: what a look that settles its question rests on, of every skill the question concerns; and what the sessions were shown of it.
                # Where a skill's own functions are is read from the parts the session was given, as the archive tells them.
                from friday_agent import across_tasks, look_evidence

                given_tasks = self.handover(session).get("tasks") or {}
                selective["where"] = {task: selective_review._functions(development._workspace(self.where(), session) / "tasks" / task / "part") for task in given_tasks}
                selective["declared"] = {task: across_tasks.declared(development._workspace(self.where(), session) / "tasks" / task / "part") for task in given_tasks}
                refusals = [*refusals, *look_evidence.refusals(handed, listed=selective["listed"], records=opened["records"], traces=told_traces, tasks=list(registered["tasks"]),
                                                               open_keys=selective["evidence"].get("questions_open") or (), reads=selective["reads"],
                                                               workspace=development._workspace(self.where(), session), frozen=selective["frozen"].get("handed") if selective["frozen"] else None,
                                                               where=selective["where"], declarations=selective["declared"])]
        if not unread and opened.get("consolidation"):
            # Framework 0.40.0: what the candidate took over in each adapted copy, what remains local and which paths ran, as the Curator reads it.
            refusals = [*refusals, *learning_cycle.consolidation_refusals(handed, opened["consolidation"])]
        compared_ahead: dict[str, Any] | None = None
        if self.third:
            from friday_agent import cycle_three

            self.access(session, "curator", handed, opened["records"])

            def compared(read: Any, fields: dict[str, Any] | None) -> list[str]:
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
                return cycle_three.comparison_refusals(read, tasks=told_tasks, **({"facts": fields} if fields is not None else {}))

            if not refusals:
                refusals = compared(handed, facts)
            elif self.correction_account and not unread and isinstance(handed, Mapping):
                # Framework 0.59.4 (the user, 2026-12-19, on the twenty-third task of the first campaign): these checks are made only of a hand-over the checks
                # above refuse nothing of, so what they refuse was told one session late, of a file that had not changed. Where the registration says so
                # they are read ahead like the checks of the fourth version below: of a copy of the hand-over, with a mapping of their own for the
                # fields they read, and kept apart. `refusals` is not touched here, and whatever they cannot read tells nothing of them.
                from friday_agent import correction_account

                ahead_fields: dict[str, Any] = {}
                compared_ahead = correction_account.ahead(lambda: compared(copy.deepcopy(handed), ahead_fields), correction_account.AHEAD_COMPARED)
                compared_ahead["fields"] = list(ahead_fields.get("fields") or ()) if compared_ahead["not_read"] is None else []
                if ahead_fields.get("fields_not_read") and facts is not None:
                    facts.setdefault("fields_not_read", []).extend(ahead_fields["fields_not_read"])
        read_ahead: dict[str, Any] | None = None
        if self.fourth and not refusals:
            refusals = self.pilot_refusals(state, handed, opened=opened, curation=curation, candidate_dir=candidate_dir, published_dir=published_dir, retain=retain, keeps=keeps)
        elif self.fourth and self.correction_account and not unread and isinstance(handed, Mapping) and not package_refusals:
            # Framework 0.59.4 (the user, 2026-12-18; :mod:`friday_agent.correction_account`): "Consider reporting multiple independently detectable errors
            # together when this can be done safely and deterministically." The hand-over is refused by what refused it above, and the checks of the
            # fourth version are not made of it; where the registration says so they are made all the same, of copies of the state and of the
            # hand-over, and what they find is kept apart for the session that corrects it. They are static: they run nothing and record nothing (what they
            # read of a run is the host's own cache of its public record; where a run has none yet it is made, as by any step that reads the run). A hand-over whose
            # form was refused may hold what they cannot read: then nothing is told of them. `refusals` is not touched here.
            from friday_agent import correction_account

            def next_checks() -> list[str]:
                apart = copy.deepcopy(state)
                return self.pilot_refusals(apart, copy.deepcopy(handed), opened=apart["open_session"], curation=apart.get("curation") or {}, candidate_dir=candidate_dir,
                                           published_dir=published_dir, retain=retain, keeps=keeps)

            read_ahead = correction_account.ahead(next_checks)
        if compared_ahead is not None:
            # What was read ahead of the two stages, as one record, the earlier stage first.
            from friday_agent import correction_account

            read_ahead = correction_account.ahead_together([compared_ahead, read_ahead])
        if carried is not None and carried["refusals"]:
            # Framework 0.51.0: what the hand-over says of the frozen candidates or ranking and cannot be taken, told first and with every other refusal.
            refusals = [*carried["refusals"], *refusals]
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
            shared_now = library.implementations(candidate_dir)
            # Framework 0.42.3: a claim about a function of the package is read from the tool calls made with it on the call stack.
            about = sorted({item["skill"] for item in handed["scopes"] if item["skill"] not in shared_now and item["skill"] in library.package_functions(candidate_dir)}) if self.function_scopes else []
            scopes = learning_cycle.scope_results(handed["scopes"], implementations=shared_now, traces=self.with_functions(state, told_traces, about) if about else told_traces,
                                                  functions={name: library.function_sha256(candidate_dir, name) for name in about})
            for index, item in enumerate(scopes):
                self.log().add("scope_checked", chosen_by="host", evidence=item["same_implementation"], skill=item["skill"], supported=item["supported"], status=item["status"], session=session,
                               **({"of_a_function": True, "the_host_establishes": item["the_host_establishes"]} if item.get("of_a_function") else {}))
                if not item["supported"]:
                    refusals = [*refusals, f"claim of scope {index + 1} (`{item['skill']}`): you said its records show the skill as `{item['shows']}`; "
                                + (("these show otherwise: " + ", ".join(f"`{found['run']}` (`{found['shows']}`)" for found in item["contradicting"]) + ". ") if item["contradicting"] else "")
                                + (("these are records of another implementation of the skill: " + ", ".join(f"`{run}`" for run in item["another_implementation"]) + ". ") if item["another_implementation"] else "")
                                # Framework 0.45.0: a record that cannot show whether a function ran is told as that, and supports no claim either way.
                                + (("these do not show whether it ran: " + "; ".join(f"`{found['run']}` ({found['why']})" for found in item["undetermined"]) + ". ") if item.get("undetermined") else "")
                                + "A claim of scope cites records of the same frozen implementation that all show what it says"]
        (self.cycle / "curation").mkdir(exist_ok=True)
        if self.fifth and isinstance(handed, Mapping) and not unread:
            # Framework 0.43.2 (the user's answer of 2026-12-05, PROJECT.md D112): "If the Curator includes an ineligible start, flag
            # that start and explain which evidence is missing. Let the Curator remove it or replace it with an eligible one.
            # Preserve the candidate function exactly as submitted and keep every other valid pairing. This correction should
            # affect only the list of starts and should not consume the Curator's correction allowance."
            from friday_agent import cycle_five

            book = self.five_book(state)
            corrected = opened.get("starts_correction")
            if corrected:
                # The session corrects the cases of a hand-over and nothing else: the package and everything else are as they were handed over.
                before = json.loads((self.cycle / "curation" / f"{corrected}.flagged.json").read_text(encoding="utf-8"))
                same_package = (handed.get("decision") == "retain") or library.snapshot_sha256(self.out_dir(corrected) / "package") == library.snapshot_sha256(candidate_dir)
                refusals = [*refusals, *cycle_five.starts_only_refusals(before, handed, flags=book["starts"][-1]["flags"], same_package=same_package)]
            flags = self.starts_flags(state, handed)
            lines = [cycle_five.STARTS_FLAG.format(**flag) for flag in flags]
            if flags and not refusals and not corrected:
                # Nothing else is refused: the list of cases is corrected once, outside the role's corrections. Nothing of the hand-over is run or changed.
                (self.cycle / "curation" / f"{session}.refusals.json").write_text(json.dumps(lines, indent=1), encoding="utf-8")
                (self.cycle / "curation" / f"{session}.flagged.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
                book.setdefault("starts", []).append({"flagged": session, "flags": flags, "package_snapshot_sha256": None if retain else library.snapshot_sha256(candidate_dir), "corrected_by": None})
                self.log().add("starts_flagged", chosen_by="host", session=session, flags=flags, counts_as_a_correction=False, corrections_of_the_cases_at_most=cycle_five.STARTS_CORRECTIONS,
                               what="a check to the evaluator names a case that is not eligible for a replacement check: the case is named with the evidence that is missing, and the list of cases alone is corrected, "
                                    "outside the role's corrections; the package and every other pairing stay as they were handed over")
                state["open_session"] = None
                state["last_refused"] = {"role": "curator", "session": session, "starts_only": True}
                self.save(state)
                return {"session": session, "refusals": lines, "starts_only": True, "flags": flags}
            # Something else is refused as well, or the cases were corrected once already: the cases are refused with the rest.
            refusals = [*refusals, *lines]
            if corrected and not refusals:
                book["starts"][-1]["corrected_by"] = session
                was = {(flag["check"], flag["task"], flag["start"]) for flag in book["starts"][-1]["flags"]}
                now = {(str(check.get("id")), case.get("task"), case.get("case")) for check in handed.get("checks") or () if isinstance(check, Mapping) and check.get("route") == "evaluator" for case in check.get("cases") or ()}
                self.log().add("starts_corrected", chosen_by=f"curator:{session}", session=session, corrects=corrected, left_out_or_replaced=sorted(was), cases_now=sorted(now), counts_as_a_correction=False,
                               package_as_handed_over=True, what="the cases of the checks corrected, and nothing else: the package and every other pairing are as they were handed over")
        if refusals:
            (self.cycle / "curation" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("curation_refused", chosen_by="host", session=session, refusals=refusals)
            if self.correction_account:
                # Framework 0.59.4: beside the refusals, which are what they were, what the host can add to them for the session that corrects this hand-over.
                self.correction_recorded(session, facts, read_ahead, published_read)
            state["open_session"] = None
            state["last_refused"] = {"role": "curator", "session": session}
            self.save(state)
            return {"session": session, "refusals": refusals, **({"carried_forward": {key: carried[key] for key in ("first_hand_over", "ranking", "candidates", "texts")}} if carried is not None else {})}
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
        # Framework 0.57.0: the host's account of the questions and looks of the first hand-over of a round, kept with the round. What the session
        # was shown (the archive and the decisions it could look at again, in its hand-over record) stays apart from what its looks cited.
        reconsidered = curation.get(selective_review.FIELD)
        if selective is not None and not selective["frozen"]:
            audited = None
            if selective["evidence"] is not None:
                from friday_agent import look_evidence

                audited = look_evidence.audit(handed, listed=selective["listed"], traces=told_traces, reads=selective["reads"], where=selective.get("where"), declarations=selective.get("declared"))
            reconsidered = selective_review.account(handed, listed=selective["listed"], traces=told_traces, workspace=development._workspace(self.where(), session),
                                                    entries={*skill_package.shared_entries(published_dir), *library.package_functions(published_dir)}, **({"evidence": audited} if audited is not None else {}))
            log.add(selective_review.STEP, chosen_by=f"curator:{session}", evidence=sorted({run for question in reconsidered["questions"] for run in question.get("cited") or ()}), session=session,
                    questions=reconsidered["questions"], none=reconsidered["none"], order=reconsidered["order"], purposes_looked_at=reconsidered["purposes_looked_at"], decisions=reconsidered["decisions"],
                    optional=reconsidered["optional"], counts=reconsidered["counts"], notes=reconsidered["notes"], rule=reconsidered["rule"], reserve_tokens=reconsidered["reserve_tokens"],
                    what="the questions the hand-over raised about earlier decisions and the looks it took: the session chose them; the host counts what the rule counts with, and a decision no completed look names stands as it was"
                         if audited is None else
                         "the questions the hand-over raised about earlier decisions and the looks it took: the session chose them; the host counts what the rule counts with and sets beside each look what it rested on; "
                         "a decision that no look which settled its question names stands as it was")
            if audited is not None:
                # Framework 0.58.0: a question that no look settled is kept beside the versions of the library, where the session of a later task finds it;
                # one of them that this hand-over took up is closed where its look settled it, or where the session said why it is no longer worth a look.
                import time

                book, done = look_evidence.keep(self.questions_book(), handed, task=self.task, session=session, at=time.time(), known=selective_review.ids(selective["listed"]))
                self.questions_save(book)
                reconsidered = {**reconsidered, "questions_kept": done}
                log.add(look_evidence.STEP, chosen_by=f"curator:{session}", evidence=sorted({run for question in reconsidered["questions"] for run in question.get("cited") or ()}), session=session, **done,
                        open_now=sorted(look_evidence.open_questions(book)), streams_read=None if selective["reads"] is None else selective["reads"]["streams"],
                        what="what the hand-over did to the questions on record: the ones no look settled are kept open, with what the session found and what it said would settle them; "
                             "a question changes nothing about the decisions it names")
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
        eligible_now = self.eligible_starts(state) if self.fifth else {}
        for told in routed:
            told["candidate"] = candidate_told
            told["asked_in"] = session
            if self.fifth and told["route"] == "evaluator" and told.get("runs"):
                # Framework 0.43.2: the run that made each case of a replacement check eligible when it was asked for.
                told["eligible"] = {f"{run['task']}|{run['case']}": eligible_now[run["task"]][run["case"]] for run in told["runs"] if run["case"] in eligible_now.get(run["task"], {})}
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
            **({selective_review.FIELD: reconsidered} if reconsidered is not None else {}),
        }
        if keeps:
            # Framework 0.49.0: the package as it was tested, with the copies that were adapted to it, stays on record under the label it was registered with.
            import time

            from friday_agent import kept_back

            tested = self.out_dir(curation["session"]) / "package"
            state["curation"][kept_back.FIELD] = {
                **kept_back.record(task=self.task, session=session, library=state["published"], package=curation["package"], snapshot_sha256=library.snapshot_sha256(tested), tested_in=curation["session"],
                                   item=(self.pilot_book(state).get("round") or {}).get("item"), handed=handed, at=time.time()),
                "adapted": dict(curation.get("adapted") or {}), "adapters": dict(curation.get("adapters") or {}),
            }
            log.add("library_kept_after_verification", chosen_by=f"curator:{session}", evidence=list(state["curation"][kept_back.FIELD]["records"]), session=session, library=state["published"], package=curation["package"],
                    package_snapshot_sha256=state["curation"][kept_back.FIELD]["package_snapshot_sha256"], item=state["curation"][kept_back.FIELD]["item_verified"], outcome=handed.get("outcome"),
                    why=state["curation"][kept_back.FIELD]["why"], scope=state["curation"][kept_back.FIELD]["scope"], rule=kept_back.RULE,
                    what="the hand-over that states the outcome of the verification keeps the library as it was: no version is made of the package, which stays on record as it was tested")
        if self.keep_if_repair_fails:
            # Framework 0.50.0 (PROJECT.md D127; :mod:`friday_agent.repair_fallback`): the word of the hand-over that makes the one repair of the round,
            # kept with the package as it was tested before the repair. Nothing is decided by it here: the repair and its runs are made as
            # before, and the close of the round reads them. The word is that hand-over's: a later hand-over that is taken says it anew, with
            # its own package, or there is none.
            import time

            from friday_agent import cycle_four, repair_fallback

            item_now = (self.pilot_book(state).get("round") or {}).get("item")
            if not retain and isinstance(handed.get(repair_fallback.FIELD), Mapping):
                asked_of = handed.get("repair")
                state["curation"][repair_fallback.FIELD] = repair_fallback.record(
                    task=self.task, session=session, library=state["published"], item=item_now, handed=handed, at=time.time(),
                    before={"package": curation["package"], "package_snapshot_sha256": library.snapshot_sha256(self.out_dir(curation["session"]) / "package"), "handed_over_in": curation["session"],
                            # The copies that were adapted to the package as it was tested: a change of the code is run again with them as they are.
                            "adapted": dict(curation.get("adapted") or {}), "adapters": dict(curation.get("adapters") or {})},
                    # The package as this session handed it over: with the repaired code, or, where the repair is of one task's adapter, with the code as it was tested.
                    repair={"kind": cycle_four.REPAIR_KINDS[1 if asked_of else 0], **({"task": asked_of["task"]} if asked_of else {}), "package": label, "package_snapshot_sha256": library.snapshot_sha256(candidate_dir)})
                said = state["curation"][repair_fallback.FIELD]
                log.add("repair_fallback_recorded", chosen_by=f"curator:{session}", evidence=list(said["records"]), session=session, item=item_now, library=state["published"], decision=said["decision"], why=said["why"], scope=said["scope"],
                        before_the_repair=said["before_the_repair"], repair=said["repair"], rule=repair_fallback.RULE,
                        what="the hand-over that makes the one repair of the round says that the library is kept as it was if the repair still fails: the repair and its runs are made as before, and the close of the round reads them")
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
            self.pilot_after_curation(state, session=session, handed=handed, label=label, previous=curation, candidate_dir=candidate_dir, awaiting=awaiting, retain=retain, trigger=opened["trigger"], returned=bool(opened["returned"]))
        if self.fifth:
            # Framework 0.43.0: the one request of a task to the Proposer, in the Curator's words, put on record with when it was
            # made; and, in the hand-over that follows its answer, what the Curator concludes and what stays uncertain.
            book = self.five_book(state)
            for told in routed:
                if told["route"] == "proposer":
                    asked = next(item for item in handed["checks"] if item["id"] == told["id"])
                    # Framework 0.43.2: the request belongs to the item verified in the round; another entry is asked about with what ties it to that item.
                    item_entry = self.pilot_item_entry(state)
                    connection = dict(asked["connection"]) if asked["skill"] != item_entry and isinstance(asked.get("connection"), Mapping) else None
                    book["request"] = {"check": told["id"], "session": session, "made_at": "a hand-over that follows the runs of its checks" if opened["returned"] else "the first hand-over of the round", "status": told["status"],
                                       "about": asked["skill"], "question": asked["question"], "would_change": asked["would_change"], "conclusion": None, "item": item_entry, "connection": connection}
                    log.add("request_recorded", chosen_by=f"curator:{session}", evidence=list((connection or {}).get("trace") or ()), check=told["id"], about=asked["skill"], made_at=book["request"]["made_at"], status=told["status"], question=asked["question"],
                            explanations=list(asked.get("explanations") or ()), would_change=asked["would_change"], requests_of_this_task=self.five_terms()["requests"],
                            item=item_entry, about_the_item=asked["skill"] == item_entry, connection=connection,
                            **({"the_trace_shows_of_that_entry": self.trace_shows(state, asked["skill"], connection.get("trace") or ())} if connection else {}))
            request = book.get("request")
            if request and request["check"] in opened["returned"]:
                verdict = next((item for item in handed.get("verdicts") or () if item.get("check") == request["check"]), None)
                if verdict is not None:
                    request["conclusion"] = {"session": session, "decision": verdict["decision"], "why": verdict["why"], "uncertain": verdict.get("uncertain"), "state_of_the_answer": (state["curation"]["results"].get(request["check"]) or {}).get("status")}
                    # Framework 0.43.1: the conclusion is a line of the cycle's record of its own, with what stays uncertain and the outcome the hand-over states of the item it verifies.
                    log.add("request_concluded", chosen_by=f"curator:{session}", evidence=[run["name"] for run in (state["curation"]["results"].get(request["check"]) or {}).get("runs") or () if run.get("name")],
                            check=request["check"], about=request["about"], decision=verdict["decision"], why=verdict["why"], uncertain=verdict.get("uncertain"), state_of_the_answer=request["conclusion"]["state_of_the_answer"],
                            outcome_of_the_item_verified=handed.get("outcome"), hand_over=f"{self.cycle.name}/curation/{session}.json")
            if opened["returned"] and handed.get("pending_repairs"):
                self.repairs_accounted(state, session, handed)      # framework 0.43.1: what the hand-over says of each repair that is pending
            # Framework 0.43.2: what the hand-over noticed of an entry that is not the item it verifies; and, in the hand-over that asks
            # for the verification of an item, the tasks whose replacement verification is pending for want of an eligible case.
            self.later_review_take(state, session, handed)
            if not opened["returned"]:
                item_id = ((state.get("pilot") or {}).get("round") or {}).get("item")
                if item_id is not None:
                    self.replacement_pending(state, session, handed, item=item_id, entry=self.pilot_item_entry(state))
        state["open_session"] = None
        state.pop("last_refused", None)
        self.save(state)
        return {"session": session, "decision": handed["decision"], "package": label, "awaiting_validation": awaiting, "entries": [(item["skill"], item["change"]) for item in handed.get("entries") or ()], "adaptations": wanted,
                "checks": {told["id"]: (told["route"], told["status"]) for told in routed}, "verdicts": [(item["check"], item["decision"]) for item in handed.get("verdicts") or ()],
                "considered": [(item["task"], item["skill"], item["disposition"]) for item in handed.get("considered") or ()], "final": state["candidate_awaiting_checks"],
                **({"carried_forward": {key: carried[key] for key in ("first_hand_over", "ranking", "candidates", "texts")}} if carried is not None else {})}

    def frozen_round(self, state: Mapping[str, Any], opened: Mapping[str, Any]) -> dict[str, Any] | None:
        """What the first hand-over of the round froze, for a hand-over that follows it; None for the first hand-over of a round and where no round is on record (framework 0.51.0; :mod:`friday_agent.carried_forward`).

        The candidates are read from that hand-over as the host put it on record; the IDs are the ones the frontier
        gave them; an earlier entry the ranking holds by its ID is also known by the name the frontier has for it.
        """
        from friday_agent import carried_forward, cycle_four

        round_ = ((state.get("pilot") or {}).get("round")) if self.fourth else None
        if round_ is None or not round_.get("session") or (not opened.get("returned") and opened.get("trigger") != cycle_four.SECOND_TRIGGER):
            return None
        first = json.loads((self.cycle / "curation" / f"{round_['session']}.json").read_text(encoding="utf-8"))
        by_name = {item.get("name"): item for item in first.get("candidates") or () if isinstance(item, Mapping)}
        entries = self.frontier()["entries"]
        return carried_forward.frozen_round(
            session=round_["session"], names=round_["names"], ids=round_.get("ids") or {}, ranking=round_["ranking_as_handed"], candidates=[by_name[name] for name in round_["names"] if name in by_name],
            earlier_names={key: entries[key]["name"] for key in round_["ranking_as_handed"] if key in entries and entries[key]["task"] != self.task}, why_first=round_.get("why_first"), would_change=round_.get("would_change"))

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
        if returns_left <= 0 or self.curator_sessions(state)["left"] <= 0:      # framework 0.43.3: the one count of the Curator's sessions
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
        if self.fifth:
            return self.newest(state, found)      # framework 0.43.3: the newest by the order of recording, not by the order of the names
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
                # Framework 0.45.1: the run is planned under the name the host registered the case under (:meth:`registered_case`), with
                # the catalog's name beside it where the two differ: a scene the host made for a pair of the fifth version.
                registered_as = self.registered_case(state, asked["task"], asked["case"])
                beside = {"handed_case": asked["case"]} if registered_as != asked["case"] else {}
                cited = None
                if self.cites:
                    # Framework 0.46.0 (the user, 2026-12-07, PROJECT.md D117: "When planning the original side of a matched check, use the
                    # existing scene registration and frozen run records. If they establish the match, cite the old run ID and run the adapted
                    # copy as planned. ... If the records are missing, ambiguous, or inconsistent on a condition that matters, rerun the
                    # original arm."). The copy's side is always run. The decision is made from records alone and is put on record either way.
                    on_record = None
                    if asked["version"] == "published":
                        cited = self.original_on_record(state, arm, task=asked["task"], case=asked["case"], cases=cases, registered_as=registered_as, check=name)
                        on_record = cited["cite"]
                        log.add("original_side_decided", chosen_by="rule", evidence=[on_record] if on_record else [], check=name, task=asked["task"], case=asked["case"], cases=cases, registered_as=registered_as,
                                cited=on_record, why=cited["why"], agreeing=cited["agreeing"], considered=cited["considered"], runs_read=cited.get("runs_read"), bundle=str(arm["bundle_hash"])[:16], rule=cited["rule"],
                                what="whether a run on record is the run the original side of this check would make: the same bundle from the same registered start under the same settings and scoring, "
                                     "with the evidence on the host; otherwise the original side is run")
                else:
                    on_record = None if anew else self.valid_run(state, session=arm["session"], cases=cases, case=registered_as)
                if on_record:
                    told = self.check_run_told({**state, "curation": curation}, on_record, name, version=asked["version"])
                    if cited is not None:
                        told["cited"] = cited["record"]
                    result["runs"].append(told)
                    log.add("check_run", chosen_by=chosen_by, evidence=[on_record], check=name, run=on_record, version=asked["version"], case=asked["case"], task=asked["task"], reused=True,
                            **({"cited": cited["record"]} if cited is not None else {}))
                    reused.append(on_record)
                    continue
                short = {"candidate": "c", "published": "p"}[asked["version"]]
                to_run.append(self.arm_run(state, f"{self.tag}-{name}-{asked['task']}-{asked['case']}-{short}", arm, cases=cases, case=registered_as, kind="check", check=name, chosen_by=chosen_by, **beside))
        state["to_run"] = to_run
        if not to_run:
            self.after_runs(state)
        self.save(state)
        return {"to_run": [run["name"] for run in to_run], "reused": reused}

    # ------------------------------------------------------------------------------- a run on record as the original side (framework 0.46.0)
    def planned_inputs(self, arm: Mapping[str, Any], *, task: str, cases: str, case: str, name: str) -> dict[str, Any] | None:
        """The plan the launcher would run for one run of an arm from a registered case, asked of the launcher without launching (CPU; nothing is built or reset). None when the launcher plans none."""
        done = self.dev_command("episode", "--session", arm["session"], "--plan", self.reg()["plans"][task], "--cases", cases, "--case", case, "--name", name, "--ordering", "guided")
        if done.returncode != 0:
            return None
        try:
            told = json.loads(done.stdout)
        except ValueError:
            return None
        return dict(told["plan"]) if isinstance(told, Mapping) and told.get("launched") is False and isinstance(told.get("plan"), Mapping) and not told.get("program_refusal") else None

    def registration_of(self, state: Mapping[str, Any], run: str) -> dict[str, Any] | None:
        """The registration of the cycle that made and scored a run this cycle holds: this cycle's, or that of the cycle of an earlier task; None when it is not on record."""
        if (state["runs"].get(run) or {}).get("kind") != "history":
            return self.reg()
        for cycle in self.earlier_cycles():
            if (cycle["state"].get("runs") or {}).get(run, {}).get("kind") not in (None, "history"):
                path = self.host / f"registration-{cycle['tag']}.json"
                try:
                    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
                except ValueError:
                    return None
        return None

    def original_on_record(self, state: Mapping[str, Any], arm: Mapping[str, Any], *, task: str, case: str, cases: str, registered_as: str, check: str) -> dict[str, Any]:
        """Whether a run on record is the run the original side of a check would make, decided from records alone (framework 0.46.0; CPU, nothing is reset or run).

        The planned inputs are the launcher's own (:meth:`planned_inputs`) and the registered start is the one the
        list of cases and the plan of a run use (:meth:`Core.start_of`); each valid run of the task this cycle holds is
        read with the host's summary of it, the start its own case is registered as, the registration it was scored
        under, and whether its evaluation and public record are on the host
        (:func:`friday_agent.cited_runs.decide`). ``record``: what is kept with a cited run, with the role label and
        the provenance of that run as the cycle that made it recorded them (:meth:`run_origin`), the version of the
        host that cites and the framework that executed.
        """
        from friday_agent import cited_runs, cycle_five

        start = self.start_of(task, cases, registered_as)
        planned = None if start is None else self.planned_inputs(arm, task=task, cases=cases, case=registered_as, name=f"{self.tag}-{check}-{task}-{case}-p")
        if start is None or planned is None:
            why = "the host's registry of cases does not resolve the case" if start is None else "the launcher plans no run of this arm from the case as the records stand"
            return {"cite": None, "why": why + ": the original side is run", "agreeing": [], "considered": [], "rule": cited_runs.RULE, "record": None}
        evaluation = self.reg()["scoring"].get("evaluation_file", "handling.v4.json")
        answers = (state.get("quality") or {}).get("answers") or {}
        order = self.recorded(state)
        candidates = []
        for run, info in state["runs"].items():
            if info.get("task") != task:
                continue
            path = self.host / run / "summary.json"
            try:
                summary = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
            except ValueError:
                summary = None
            own = self.start_of(task, info.get("cases"), info.get("case"))
            scored_under = self.registration_of(state, run)
            outcome = None
            if info.get("valid") and (self.host / run / "evaluation.json").is_file():
                try:
                    outcome = {"completed": self.completed(run), **{str(principle): (answers.get(run) or {}).get(str(principle)) for principle in quality_feedback.PRINCIPLE_NUMBERS}}
                except Refused:
                    outcome = None
            candidates.append({
                "run": run, "kind": info.get("kind"), "valid": bool(info.get("valid")), "summary": summary, "start": None if own is None else own["identity"], "group": None if own is None else own["group"],
                "scoring": None if scored_under is None else cited_runs.canonical(cited_runs.scoring_rules(scored_under, task)),
                "evaluation": (self.host / run / evaluation).is_file() and (self.host / run / "evaluation.json").is_file(), "public": (self.public / run).is_dir(),
                "outcome": outcome, "same_name": (info.get("cases"), info.get("case")) == (cases, registered_as), "order": order.index(run) if run in order else -1,
            })
        decided = cited_runs.decide(candidates, planned=planned, bundle_hash=arm["bundle_hash"], start=start["identity"], scoring=cited_runs.canonical(cited_runs.scoring_rules(self.reg(), task)), shared_calls=self.fifth)
        record = None
        if decided["cite"]:
            origin = self.run_origin(state, decided["cite"])
            record = {"rule": decided["rule"], "run": decided["cite"], "for_the_check": check, "bundle_hash": arm["bundle_hash"], "registered_start": {"cases": cases, "case": registered_as, **start["identity"]},
                      "agreeing": decided["agreeing"], "origin": origin, "made_as": cycle_five.origin_words(origin),
                      "cited_by_the_host": {"framework_version": friday_agent.FRAMEWORK_VERSION, "host_sha256": (self.reg().get("host") or {}).get("sha256")},
                      "executed_under": decided.get("executed_under"), "counted": "once, as the run it was made as: citing it makes no episode and adds no cost"}
        return {**decided, "record": record}

    def checks_replan(self) -> dict[str, Any]:
        """Plan again, by the rule of this version, the runs of checks that are due and could not be launched (framework 0.45.1; CPU, no session, no run).

        A run of a check that 0.43.0 to 0.45.0 planned from a scene the host made for a pair of the fifth version was
        planned under the catalog's name of that scene, which the host's registry of cases does not hold
        (:meth:`registered_case`): the launcher refuses it before any reset, so nothing of it is on record. Each such
        run that is still due and has left no record is planned again under the registered name, with the catalog's
        name beside it. Its own name, its arm, its check and its frozen bundle stay what they were. A run that is on
        record, a run of another kind and a run whose case is registered under the catalog's name are left as they
        are, so that the step changes nothing when there is nothing of this kind. The record of the cycle says what
        was changed.
        """
        state = self.load()
        changed: list[dict[str, Any]] = []
        for run in state.get("to_run") or ():
            if run.get("kind") != "check" or run.get("handed_case") or (self.host / run["name"] / "summary.json").is_file():
                continue
            registered_as = self.registered_case(state, run["task"], run["case"])
            if registered_as == run["case"]:
                continue
            changed.append({"run": run["name"], "check": run.get("check"), "cases": run["cases"], "planned_from": run["case"], "registered_as": registered_as})
            run.update(case=registered_as, handed_case=changed[-1]["planned_from"])
        if changed:
            self.log().add("check_runs_replanned", chosen_by="host", evidence=[item["run"] for item in changed], runs=changed,
                           what="a run of a check from a scene the host made for a pair was planned under the catalog's name of the scene, which the host's registry of cases does not hold: "
                                "the launcher refused it before any reset and nothing of it is on record; it is planned again under the registered name, with the catalog's name beside it; "
                                "its name, its arm, its check and its frozen bundle are what they were")
            self.save(state)
        return {"replanned": changed, "left_as_they_are": [run["name"] for run in state.get("to_run") or () if run["name"] not in {item["run"] for item in changed}]}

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
                # Framework 0.45.1: from the case the run that is rechecked began from, under the name the host registered it under.
                before = state["runs"].get(item["name"]) or {}
                beside = {"handed_case": before["handed_case"]} if before.get("handed_case") and before.get("handed_case") != before.get("case") else {}
                # Framework 0.59.1: launched as the run it rechecks was (:meth:`friday_agent.cycle_core.Core.recheck_how`).
                case = before.get("case") or item["case"]
                to_run.append(self.arm_run(state, f"{self.tag}-rc{state['curation']['n']}-{task}-{item['case']}", arm, cases=item["cases"], case=case, how=self.recheck_how(task, item["cases"], case), kind="recheck", check=item["check"], of=item["name"], parent=parent, signs_before=item["signs"], **beside))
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

    # ------------------------------------------------------------------------------- the fourth version of the harness (frameworks 0.41.0 and 0.42.0)
    def frontier_uses(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """Read what the programs of this cycle's task took from the library they were given, and enter it into the frontier (CPU; nothing is run).

        Two readings that are kept apart. From the source of the first program and of the program that runs now: what
        its declaration registers from the catalog, which functions of the library its code calls, and which of its
        functions hold code made from one (:func:`friday_agent.cycle_four.uptake_of`); beside it what the session said
        (``reuse.json``). From the public records of the task's own runs: which entries ran, with the library's code
        on the call stack, and whether the run met the registered outcome.
        """
        from friday_agent import cycle_four

        frontier = self.frontier()
        entries, offered = frontier["entries"], self.offered(state)
        if not offered or state.get("part") is None:
            return {}
        package = self.published_dir(state)
        shared = skill_package.shared_entries(package)
        parts = [part for part in [(state.get("snapshots") or {}).get("first_part"), *state.get("parts_before", []), state["part"]] if part]
        first, now = parts[0], state["part"]
        read = {}
        for part in dict.fromkeys((first, now)):
            out = self.out_dir(part)
            told = cycle_four.uptake_of((out / "program.py").read_text(encoding="utf-8"), json.loads((out / "skill_model.json").read_text(encoding="utf-8")), package)
            said, _unread = learning_cycle.read_hand_over(out, "reuse.json") if (out / "reuse.json").is_file() else ([], [])
            read[part] = {"read": told, "said": said if isinstance(said, list) else []}
        named_by = {part: library.named_in((self.out_dir(part) / "program.py").read_text(encoding="utf-8"), json.loads((self.out_dir(part) / "skill_model.json").read_text(encoding="utf-8"))) for part in read} if self.fifth else {}
        # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "If the frontier handed to a later Curator omits an eligible run, fix it
        # before the pilot"). In a cycle of the fifth version a run counts whatever it was made for: the Actor's development start, the
        # ordinary start the host drew, a trial of the Proposer, the retest of a revision, and the program's own side of a check of the
        # Curator. 0.44.0 took the kinds of the fourth version, which has no ordinary start: the run of a task's own program from the start
        # the host drew was left out of the frontier although the host's record showed the entry running in it, and so was the program's
        # side of a check. Every run is of a frozen version of the task's own program with the library that is published.
        kinds = ("baseline", "test", "trial", "ordinary", "check") if self.fifth else ("baseline", "test", "trial")
        own_runs = [run for run, info in state["runs"].items() if info["valid"] and info["task"] == self.task and info["session"] in parts and info["kind"] in kinds and info["package"] == self.published_label(state)]
        if self.fifth:
            own_runs = sorted(own_runs, key=self.recorded(state).index)
        traces = self.traces(state, own_runs) if own_runs else {}
        found = {}
        for name, key in offered.items():
            reached, ok, starts, told_runs = [], [], [], []
            for run in own_runs:
                info = state["runs"][run]
                ran = (traces[run]["skills"].get(name) or {}).get("executed", 0) > 0 if name in shared else self.function_use(run, info, name).get("tool_calls", 0) > 0
                execution = None
                if self.fifth:
                    # Framework 0.44.0: the host's record of the run's calls shows an entry into the code of a function also where no tool call does.
                    execution = self.entry_execution(state, name, run)
                    ran = ran or execution["state"] == "observed"
                    # Framework 0.45.0: every run of the task's own program with this version of the library, with where it comes from and what
                    # the host's record shows of the entry in it; a run is told once, by its ID, whichever readings cite it.
                    told_runs.append({**self.run_origin(state, run), "execution": "observed" if ran else execution["state"], "entries": execution.get("entries"), "met": self.met(state, run)})
                if ran:
                    reached.append(run)
                    starts.append(told_runs[-1]["start"] if self.fifth else info["case"])
                    if self.primary(run, self.task)["ok"]:
                        ok.append(run)
            of = read[now]["read"]
            use = {
                "program": now, "first_program": first, "version": library.entry_identity(package, name), "library": state["published"],
                "declared": [dict(item) for item in read[now]["said"] if isinstance(item, Mapping) and item.get("entry") == name],
                "declared_by_the_first_program": [dict(item) for item in read[first]["said"] if isinstance(item, Mapping) and item.get("entry") == name],
                "read": {"called_by": (of["functions_called"].get(name) or {}).get("called_by") or [], "reached_from_the_declaration": bool((of["functions_called"].get(name) or {}).get("reached_from_the_declaration")),
                         "registered": name in of["registered_from_the_catalog"], "derived": [item for item in of["derived"] if item["function_of_the_library"] in library.reaches(package, name)],
                         # Framework 0.44.0 (PROJECT.md D114): whether the program's source or its declaration names the entry at all. A reading that
                         # finds no call by its name is no finding that the program does not reach it: a call may go through another name.
                         **({"named": name in named_by[now]} if self.fifth else {})},
                "read_of_the_first_program": {"called_by": (read[first]["read"]["functions_called"].get(name) or {}).get("called_by") or [], "registered": name in read[first]["read"]["registered_from_the_catalog"],
                                              "derived": [item for item in read[first]["read"]["derived"] if item["function_of_the_library"] in library.reaches(package, name)]},
                "runs_reached": reached, "ok_runs": ok, "starts": sorted(set(starts)),
                **({"runs": told_runs} if self.fifth else {}),
            }
            entries[key].setdefault("uses", {})[self.task] = use
            found[key] = {"called_by": use["read"]["called_by"], "registered": use["read"]["registered"], "derived": len(use["read"]["derived"]), "runs_reached": len(reached), "ok_runs": len(ok)}
        self.frontier_save(frontier)
        self.log().add("uses_read", chosen_by="host", evidence=sorted({run for key in found for run in entries[key]["uses"][self.task]["runs_reached"]}), task=self.task, program=now, first_program=first, library=state["published"], entries=found)
        return found

    def keeps_after_verification(self, state: Mapping[str, Any], opened: Mapping[str, Any], curation: Mapping[str, Any], retain: bool) -> bool:
        """Whether a hand-over that says ``retain`` keeps the library as it was after the runs of a round's verification (framework 0.49.0; :mod:`friday_agent.kept_back`).

        Where the registration says so: the session was returned the results of checks, the hand-over before it
        handed a package over (it was not itself ``retain``), and the round verifies an item. Any other ``retain``
        is what it was: the library as it is, with nothing of a round to keep back.
        """
        from friday_agent import cycle_four

        return bool(self.keep_after_verification and retain and opened.get("returned") and opened.get("trigger") != cycle_four.SECOND_TRIGGER and curation.get("session") and curation.get("package")
                    and not curation.get("retain") and ((state.get("pilot") or {}).get("round") or {}).get("item"))

    def pilot_refusals(self, state: Mapping[str, Any], handed: Any, *, opened: Mapping[str, Any], curation: Mapping[str, Any], candidate_dir: Path, published_dir: Path, retain: bool, keeps: bool = False) -> list[str]:
        """What the fourth version checks of a Curator's hand-over beside the rest: its candidates, reviews and ranking, the one item it verifies, the outcome of a return, and what its package holds. Static.

        ``keeps`` (framework 0.49.0): the hand-over keeps the library as it was after the runs of the round's
        verification (:meth:`keeps_after_verification`): its candidates name the code of the package as it was tested.
        """
        from friday_agent import cycle_four

        book = self.pilot_book(state)
        frontier = self.frontier()
        entries = frontier["entries"]
        late = self.late_ideas
        returned, second = bool(opened["returned"]), opened["trigger"] == cycle_four.SECOND_TRIGGER
        first_of_round = not returned and not second
        known = {key: {"open": not entry.get("withdrawn"), "callable": entry.get("callable")} for key, entry in entries.items() if entry["task"] != self.task}
        names_now = sorted({*skill_package.shared_entries(candidate_dir), *library.package_functions(candidate_dir)})
        if keeps:
            # Framework 0.49.0: the candidates of the round are frozen with the names of their code, which is the code of the package as it was tested.
            tested_dir = self.out_dir(curation["session"]) / "package"
            names_now = sorted({*names_now, *skill_package.shared_entries(tested_dir), *library.package_functions(tested_dir)})
        round_ = book.get("round")
        # Framework 0.42.4: with the names and the ranking, the note each candidate of the round was put forward from.
        frozen = None if (first_of_round or round_ is None) else {"names": round_["names"], "ranking": round_["ranking_as_handed"],
                                                                  "from_notes": {entry["name"]: entry["from_note"] for entry in entries.values() if entry["task"] == self.task and entry.get("from_note")}}
        refusals = cycle_four.candidates_refusals(handed, records=opened["records"], callable_names=names_now, known=known, limit=self.pilot_terms()["candidates"], frozen=frozen,
                                                  **({"late": True, "notes": [note["id"] for note in frontier["notes"] if not note.get("nominated_as")]} if late else {}))
        if refusals:
            return refusals
        if self.keep_after_verification:
            from friday_agent import kept_back

            refusals += kept_back.refusals(handed, keeps=keeps, records=opened["records"], asks=any(isinstance(check, Mapping) and check.get("route") == "proposer" for check in handed.get("checks") or ()))
        if self.whole_skills:
            # Framework 0.53.0: the comparison of two tasks' skills part by part, of the first hand-over of a round; a later hand-over leaves it as it was.
            from friday_agent import skill_account

            # Framework 0.58.0: where the registration says so, a comparison that decides `smaller_part` may name what the published library holds already.
            refusals += skill_account.refusals(handed, skills=self.declared_skills(state), kinds={item["name"]: (item.get("kind"), item.get("callable")) for item in handed["candidates"]},
                                               entries=sorted(skill_package.shared_entries(candidate_dir)), frozen=None if (first_of_round or round_ is None) else list(round_.get(skill_account.FIELD) or ()),
                                               **({"held": self.held_already(state, candidate_dir)} if self.shared_already else {}))
        implements = dict(handed.get("implements") or {}) if late else {}
        callable_of = {**{key: entry["callable"] for key, entry in known.items()}, **implements, **{item["name"]: item.get("callable") for item in handed["candidates"]}}
        ranking = list(handed["ranking"])
        asks = [check for check in handed.get("checks") or () if isinstance(check, Mapping) and check.get("route") == "proposer"] if self.fifth else []
        # Framework 0.43.0: the one request of a task to the Proposer need not be about the item verified in the round.
        verified = {**handed, "checks": [check for check in handed.get("checks") or () if check not in asks]} if asks else handed
        if first_of_round or second:
            item_now = (ranking[0] if ranking else None) if first_of_round else ranking[1]
            found = cycle_four.verification_refusals(verified, item=item_now, callable_of=callable_of)
            if self.fifth:
                # Framework 0.43.1: the refusal speaks of the checks put to the evaluator.
                from friday_agent import cycle_five

                found = [line.replace(cycle_five.CHECK_ITEM_OLD, cycle_five.CHECK_ITEM_NEW) for line in found]
                # Framework 0.43.2 (PROJECT.md D112): "If no eligible start exists for a source task, record that replacement verification
                # for that task is pending." Where no task the item is adapted for has an eligible case, no run can be asked of the evaluator.
                named = [str(told.get("task")) for told in handed.get("adaptations") or () if isinstance(told, Mapping)] or [self.task]
                eligible = self.eligible_starts(state)
                if not any(eligible.get(task) for task in named):
                    found = [line for line in found if "is verified by runs" not in line]
                # "If the Curator is verifying A, its optional request to the Proposer should answer a question that could change its decision about A."
                if item_now is None or callable_of.get(item_now) is not None:
                    found += cycle_five.request_scope_refusals(asks, item=item_now, entry=None if item_now is None else callable_of.get(item_now), records=opened["records"])
            refusals += found
        elif asks:
            # Framework 0.43.0: a hand-over that follows the runs and carries the request states no outcome yet, changes no code and names no repair.
            from friday_agent import cycle_five

            code_changed = bool(curation.get("session")) and not curation.get("retain") and not retain and not library.same_code(self.out_dir(curation["session"]) / "package", candidate_dir)
            if handed.get("outcome") is not None or handed.get("repair") is not None or code_changed:
                refusals.append('a hand-over that carries the request to the Proposer states no outcome yet: `"outcome": null`, the package as it was tested, and no `repair`; the outcome is stated in the hand-over that follows the answer')
            if any(isinstance(check, Mapping) and check.get("route") == "evaluator" for check in handed.get("checks") or ()):
                refusals.append(cycle_five.RETURN_NEW)
            # Framework 0.43.2: a request made after the runs belongs to the item of the round as well.
            refusals += cycle_five.request_scope_refusals(asks, item=(book.get("round") or {}).get("item"), entry=self.pilot_item_entry(state), records=opened["records"])
        else:
            copies = sorted(curation.get("adapted") or {})
            if self.fifth:
                # Framework 0.43.3: the same reading as the close of the round uses, check by check (a scene of a request and a case of a
                # replacement check are no longer one table). A copy that lost a run the program completed is a loss wherever it happened.
                from friday_agent import cycle_five

                entry_now = self.pilot_item_entry(state)
                lost = entry_now is not None and any(self.start_reading(state, route=row["route"], entry=entry_now, original=row["published"], copy=row["candidate"], eligible_by=row["eligible_by"])["state"] == cycle_five.READINGS[1]
                                                     for row in self.five_pairs(state, skill=entry_now))
            else:
                sides = self.pilot_pairs(state, skill=self.pilot_item_entry(state))
                lost = any(side.get("published") and side.get("candidate") and self.primary(side["published"], task)["ok"] and self.primary(side["candidate"], task)["ok"] is False for (task, _case), side in sides.items())
            code_changed = bool(curation.get("session")) and not curation.get("retain") and not retain and not library.same_code(self.out_dir(curation["session"]) / "package", candidate_dir)
            refusals += [*cycle_four.reading_refusals(handed, copies), *cycle_four.outcome_refusals(handed, lost=lost, code_changed=code_changed, repair_left=not book.get("repair")),
                         *cycle_four.repair_refusals(handed, adapted=copies, left=not book.get("repair"))]
            if self.fifth:
                # Framework 0.44.0: a reading of a caller names the run of that copy it was made in; the host keeps it with that run and that copy.
                of_copy = {task: sorted(run for run, info in state["runs"].items() if info["valid"] and info["task"] == task and info["session"] == copy) for task, copy in (curation.get("adapted") or {}).items()}
                refusals += cycle_five.reading_run_refusals(handed, of_copy)
            if any(isinstance(check, Mapping) and check.get("route") != "existing_evidence" for check in handed.get("checks") or ()):
                refusals.append("a return asks for no further run: the verification of the round is closed, repaired, or passed to the second item of your ranking")
            if self.fifth:
                # Framework 0.43.0: the verdict on the request says what its answer leaves uncertain.
                asked = (self.five_book(state).get("request") or {}).get("check")
                verdict = next((item for item in handed.get("verdicts") or () if isinstance(item, Mapping) and item.get("check") == asked), None)
                if asked in opened["returned"] and (verdict is None or not isinstance(verdict.get("uncertain"), str) or not verdict["uncertain"].strip()):
                    refusals.append(f'the verdict on `{asked}`, your request to the Proposer, also says `"uncertain"`: what the answer leaves uncertain, or "nothing"')
                # Framework 0.43.1: a hand-over that states an outcome while a repair of an earlier task's program is pending says how that failure bears on what it claims.
                from friday_agent import cycle_five

                refusals += cycle_five.repairs_refusals(handed, pending=self.pending_repairs(state))
        if self.keep_if_repair_fails:
            # Framework 0.50.0 (the user, 2026-12-10, PROJECT.md D127; :mod:`friday_agent.repair_fallback`): the hand-over that states `defect` and
            # makes the one repair of the round may say that the library is kept as it was if the repair still fails. The word goes with
            # that hand-over and with no other: the first of a round, one opened for the second item, and one that carries the request
            # to the Proposer make no repair.
            from friday_agent import repair_fallback

            states = returned and not second and not asks and not retain
            changed = states and bool(curation.get("session")) and not curation.get("retain") and not library.same_code(self.out_dir(curation["session"]) / "package", candidate_dir)
            refusals += repair_fallback.refusals(handed, repairs=bool(states and handed.get("outcome") == cycle_four.OUTCOMES[2] and (changed or handed.get("repair") is not None)), records=opened["records"])
        if self.fifth:
            # Framework 0.43.2: what a hand-over keeps of another entry for a later review names an entry and the records that show it.
            from friday_agent import cycle_five

            refusals += cycle_five.later_review_refusals(handed, entries=sorted({*names_now, *skill_package.shared_entries(published_dir), *library.package_functions(published_dir)}), records=opened["records"])
        if not retain:
            offered = self.offered(state)
            parent = {name: library.entry_identity(published_dir, name) for name in offered}
            candidate = {name: library.entry_identity(candidate_dir, name) for name in offered if name in names_now}
            offers = sorted({*[name for name in offered if name in names_now], *[item["callable"] for item in handed["candidates"] if item.get("callable")], *implements.values()})
            reached = sorted({function for name in offers for function in library.reaches(candidate_dir, name)})
            refusals += cycle_four.package_refusals(parent=parent, candidate=candidate, reached=reached, defined=sorted(library.package_functions(candidate_dir)), entries=offers)
        return refusals

    def curation_retake(self, session: str, word: str) -> dict[str, Any]:
        """Take again, at the user's word, the hand-over of a session of the Curator that the host refused, as it was handed over (CPU; framework 0.42.2).

        For a refusal that a rule of the host made and the hand-over did not deserve, once the rule is what the user
        decided (2026-12-04, PROJECT.md D99: "Fix rule, re-take"). The session is the one the host refused last, no
        session was opened since, and nothing else of the cycle's state has changed; the files are the ones the
        session's own record lists, byte for byte. The refusals that were told stay on record; the hand-over is then
        put to every check of :meth:`curation_take` as any hand-over is, and may be refused by them.
        """
        state = self.load()
        if state.get("last_refused") != {"role": "curator", "session": session} or state.get("open_session") is not None:
            raise Refused(f"{session} is not the session of the Curator the host refused last, or a session was opened since")
        before = None
        for path in sorted((self.cycle / "states").glob("state.*.json")):
            told = json.loads(path.read_text(encoding="utf-8"))
            if (told.get("open_session") or {}).get("session") == session and (told.get("open_session") or {}).get("role") == "curator":
                before = told
        if before is None:
            raise Refused(f"no state of the cycle on record holds the open session {session}")
        apart = ("open_session", "last_refused")
        if {key: value for key, value in state.items() if key not in apart} != {key: value for key, value in before.items() if key not in apart}:
            raise Refused(f"the state of the cycle changed since the hand-over of {session} was refused: it is not taken again")
        listed = {item["path"]: item["sha256"] for item in json.loads((self.dev / session / "session.json").read_text(encoding="utf-8")).get("handed_over") or ()}
        out = self.out_dir(session)
        now = {str(path.relative_to(out)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(out.rglob("*")) if path.is_file()}
        if not listed or any(now.get(name) != digest for name, digest in listed.items()):
            raise Refused(f"the files of the hand-over of {session} are not the ones its session's record lists")
        refusals = json.loads((self.cycle / "curation" / f"{session}.refusals.json").read_text(encoding="utf-8"))
        state["open_session"] = before["open_session"]
        if before.get("last_refused") is None:
            state.pop("last_refused", None)
        else:
            state["last_refused"] = before["last_refused"]
        self.save(state)
        self.log().add("hand_over_retaken", chosen_by="user", session=session, refusals_told_before=refusals, files=len(listed), word=word, identity_rule=self.identity_rule,
                       what="a hand-over the host refused is taken again as it was handed over, at the user's word; the refusals that were told stay on record, and every check of a hand-over is made again")
        return {"retaken": session, "refusals_told_before": refusals, **self.curation_take(session)}

    def late_ideas_take(self, frontier: dict[str, Any], round_: Mapping[str, Any], *, session: str, handed: Mapping[str, Any], published: str) -> list[dict[str, Any]]:
        """Enter what a hand-over after the first of a round adds (framework 0.42.2; the user, 2026-12-04, PROJECT.md D99).

        "If task 1 has room within its limit of three new candidates, give it a frontier ID and count it toward that
        limit. If all three slots are filled, keep it in the dated Curator notes only. In either case, leave task 1's
        frozen ranking, verification choice, and results unchanged." An idea without code that follows the candidates
        the first hand-over froze is entered once, in the session's words: on the frontier under an ID of this task
        while the task has put forward fewer candidates than it may, as a dated note beyond that. The reviews of
        earlier entries that this task had not reviewed yet (an entry that was entered since) are entered with them.
        """
        import time

        entries, log, limit = frontier["entries"], self.log(), self.pilot_terms()["candidates"]
        recorded = {entry["name"] for entry in entries.values() if entry["task"] == self.task} | {note["words"].get("name") for note in frontier["notes"] if note["task"] == self.task}
        made = []
        for item in list(handed.get("candidates") or ())[len(round_["names"]):]:
            if item.get("callable") is not None or item["name"] in recorded:
                continue
            words = {name: item.get(name) for name in ("name", "kind", "when_needed", "responsibility", "caller_decides", "records")}
            mine = [key for key, entry in entries.items() if entry["task"] == self.task]
            now = time.time()
            if len(mine) < limit:
                key = next(f"{self.task}-c{number}" for number in range(len(mine) + 1, len(mine) + limit + 2) if f"{self.task}-c{number}" not in entries)
                entries[key] = {"id": key, "name": item["name"], "kind": item["kind"], "task": self.task, "language": self.reg()["learning_task"]["language"], "session": session, "proposed_at": now, "entered_at": now,
                                "proposed_with_library": published, "prediction": {name: item[name] for name in ("when_needed", "responsibility", "caller_decides", "records")},
                                "callable": None, "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None,
                                "late": {"session": session, "after": round_["session"], "status": "an unverified idea without code"}}
                made.append({"id": key, "kept_as": "an entry of the frontier", **words})
                log.add("idea_recorded", chosen_by=f"curator:{session}", evidence=sorted(item.get("records") or ()), session=session, candidate=key, name=item["name"], kind=item["kind"],
                        what="an idea without code added after the first hand-over of the round: an unverified entry of the frontier that counts as one of this task's new candidates; the ranking, the item verified and its results are as they were")
            else:
                key = f"{self.task}-n{sum(1 for note in frontier['notes'] if note['task'] == self.task) + 1}"
                frontier["notes"].append({"id": key, "task": self.task, "language": self.reg()["learning_task"]["language"], "session": session, "proposed_at": now, "entered_at": now, "words": words,
                                          "why_a_note": f"the task had put forward its {limit} candidates", "status": "an unverified idea without code", "nominated_as": None})
                made.append({"id": key, "kept_as": "a dated note", **words})
                log.add("note_recorded", chosen_by=f"curator:{session}", evidence=sorted(item.get("records") or ()), session=session, note=key, name=item["name"], kind=item["kind"],
                        what=f"an idea without code added after the task had put forward its {limit} candidates: kept as a dated note of the Curator")
            recorded.add(item["name"])
        reviewed = []
        for review in handed.get("reviews") or ():
            entry = entries.get(review.get("id")) if isinstance(review, Mapping) else None
            if entry is not None and entry["task"] != self.task and not any(told["task"] == self.task for told in entry.get("reviews") or ()):
                entry.setdefault("reviews", []).append({"task": self.task, "session": session, **{name: review.get(name) for name in ("need_arose", "implementation_ran", "caller_relied", "independently_confirmed", "why", "non_use")}})
                reviewed.append(review["id"])
        if reviewed:
            log.add("reviews_recorded", chosen_by=f"curator:{session}", session=session, reviews=[{name: review.get(name) for name in ("id", "need_arose", "implementation_ran", "caller_relied", "independently_confirmed", "non_use")}
                                                                                               for review in handed["reviews"] if review.get("id") in reviewed], what="of entries this task had not reviewed yet")
        if made or reviewed:
            self.frontier_save(frontier)
        return made

    def frontier_enter_late(self, session: str, name: str, word: str) -> dict[str, Any]:
        """Enter on the frontier an idea of a hand-over the host refused, at the user's word (CPU; framework 0.42.2).

        The user, 2026-12-04 (PROJECT.md D99): "Please preserve the late task 1 idea in the Curator's original words.
        Record when it was proposed and when it was entered, and label it as an unverified idea without code. If task 1
        has room within its limit of three new candidates, give it a frontier ID and count it toward that limit. If all
        three slots are filled, keep it in the dated Curator notes only. In either case, leave task 1's frozen
        ranking, verification choice, and results unchanged."

        ``session``: a session of the Curator of this cycle whose hand-over is on record; ``name``: the candidate of it
        that has no code and is no entry of the frontier; ``word``: whose word this is, for the record. The words are
        read from the session's hand-over as it was put on record, and the time it was proposed is the time of that
        file. Nothing of the cycle's state, of a ranking or of a result is changed.
        """
        import time

        if not self.late_ideas:
            raise Refused("the registration of this cycle does not say `late_ideas`: an idea of a refused hand-over is entered only where a late idea may be")
        state = self.load()
        if session not in state["sessions"]["curator"]:
            raise Refused(f"{session} is no session of the Curator of this cycle")
        path = self.out_dir(session) / learning_cycle.CURATION_FILE
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.CURATION_FILE)
        found = [item for item in (handed.get("candidates") or () if isinstance(handed, Mapping) else ()) if isinstance(item, Mapping) and item.get("name") == name]
        if unread or len(found) != 1 or found[0].get("callable") is not None:
            raise Refused(f"the hand-over of session {session} holds no candidate `{name}` without code")
        item = found[0]
        frontier = self.frontier()
        entries, limit = frontier["entries"], self.pilot_terms()["candidates"]
        if any(entry["task"] == self.task and entry["name"] == name for entry in entries.values()) or any(note["task"] == self.task and note["words"].get("name") == name for note in frontier["notes"]):
            raise Refused(f"`{name}` of the task {self.task} is on record already")
        words = {key: item.get(key) for key in ("name", "kind", "when_needed", "responsibility", "caller_decides", "records")}
        mine = [key for key, entry in entries.items() if entry["task"] == self.task]
        proposed, now = path.stat().st_mtime, time.time()
        source = {"refused_hand_over": session, "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "word": word, "by": self.by}
        if len(mine) < limit:
            key = next(f"{self.task}-c{number}" for number in range(len(mine) + 1, len(mine) + limit + 2) if f"{self.task}-c{number}" not in entries)
            entries[key] = {"id": key, "name": item["name"], "kind": item["kind"], "task": self.task, "language": self.reg()["learning_task"]["language"], "session": session, "proposed_at": proposed, "entered_at": now,
                            "proposed_with_library": next((entries[other]["proposed_with_library"] for other in mine), state["published"]),
                            "prediction": {key_: item[key_] for key_ in ("when_needed", "responsibility", "caller_decides", "records")},
                            "callable": None, "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None,
                            "late": {"session": session, "after": (state["pilot"].get("round") or {}).get("session"), "status": "an unverified idea without code", **source}}
            kept = "an entry of the frontier"
        else:
            key = f"{self.task}-n{sum(1 for note in frontier['notes'] if note['task'] == self.task) + 1}"
            frontier["notes"].append({"id": key, "task": self.task, "language": self.reg()["learning_task"]["language"], "session": session, "proposed_at": proposed, "entered_at": now, "words": words,
                                      "why_a_note": f"the task had put forward its {limit} candidates", "status": "an unverified idea without code", "nominated_as": None, **source})
            kept = "a dated note"
        self.frontier_save(frontier)
        self.log().add("idea_entered", chosen_by="user", evidence=sorted(item.get("records") or ()), session=session, candidate=key, name=name, kind=item.get("kind"), kept_as=kept, proposed_at=proposed, entered_at=now, word=word,
                       what="an idea without code of a hand-over the host refused, entered in the session's words at the user's word; the ranking of the round, the item it verified and its results are as they were")
        return {"id": key, "kept_as": kept, "name": name, "task": self.task, "proposed_at": time.strftime("%F %T %Z", time.localtime(proposed)), "entered_at": time.strftime("%F %T %Z", time.localtime(now)),
                "candidates_of_the_task": len([entry for entry in entries.values() if entry["task"] == self.task]), "limit": limit}

    def declared_skills(self, state: Mapping[str, Any]) -> dict[str, list[str]]:
        """By task whose frozen part a Curator of this cycle is given, the names of the skills of its declaration: its own and those it registers from the library (framework 0.53.0; static)."""
        found: dict[str, list[str]] = {}
        for name in self.reg()["tasks"]:
            try:
                model = json.loads((self.out_dir(self.part_of(state, name)) / "skill_model.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            skills = model.get("skills") if isinstance(model, Mapping) else None
            found[name] = sorted({str(skill.get("name") or skill.get(skill_package.SHARED)) for skill in skills or () if isinstance(skill, Mapping) and (skill.get("name") or skill.get(skill_package.SHARED))})
        return found

    def questions_book(self) -> dict[str, Any]:
        """The questions Curators raised about earlier decisions that the host keeps, open or closed (``questions.json`` beside the versions; framework 0.58.0, :mod:`friday_agent.look_evidence`)."""
        from friday_agent import look_evidence

        path = self.library / look_evidence.BOOK_FILE
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"n": {}, "questions": {}}

    def questions_save(self, told: Mapping[str, Any]) -> None:
        from friday_agent import look_evidence

        path = self.library / look_evidence.BOOK_FILE
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(told, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)

    def questions_open(self) -> list[str]:
        """The keys of the questions on record that no look settled."""
        from friday_agent import look_evidence

        return sorted(look_evidence.open_questions(self.questions_book()))

    def shown_to_the_curator(self, state: Mapping[str, Any]) -> dict[str, Any] | None:
        """What the Curator's sessions of this cycle were shown of their workspaces, read from their streams; None where one of them left no stream (framework 0.58.0; CPU).

        Every session of the Curator in this cycle counts, so that a hand-over that corrects a refused one rests on
        what the refused session read. A stand-in session of an acceptance run leaves no stream: nothing is told of it.
        """
        from friday_agent import look_evidence

        streams = []
        for name in state["sessions"]["curator"]:
            directory = development._session_dir(self.where(), name)
            record = json.loads((directory / "session.json").read_text(encoding="utf-8")) if (directory / "session.json").is_file() else {}
            if not record.get("stream") or not Path(record["stream"]).is_file():
                return None
            streams.append(record["stream"])
        return look_evidence.shown(streams) if streams else None

    def held_already(self, state: Mapping[str, Any], candidate_dir: Path) -> dict[str, dict[str, Any]]:
        """By a name a comparison may name it by, what the published library holds already and the package that is handed over still holds (framework 0.58.0; static).

        A function of the package or an entry of its catalog, under its own name and under the ID of every entry of the
        frontier that was put forward as it and is not withdrawn (:data:`friday_agent.skill_account.ALREADY_TERM`).
        """
        from friday_agent import skill_account

        published = self.published_dir(state)
        entries = set(skill_package.shared_entries(published)) & set(skill_package.shared_entries(candidate_dir))
        functions = (set(library.package_functions(published)) & set(library.package_functions(candidate_dir))) - entries
        found: dict[str, dict[str, Any]] = {name: {"callable": name, "frontier": None, "form": skill_account.FORMS[1]} for name in sorted(functions)}
        found.update({name: {"callable": name, "frontier": None, "form": skill_account.FORMS[0]} for name in sorted(entries)})
        for key, entry in sorted(self.frontier()["entries"].items()):
            code = entry.get("callable")
            if entry.get("withdrawn") or code not in functions | entries:
                continue
            if found[code]["frontier"] is None:
                found[code] = {**found[code], "frontier": key}
            found.setdefault(key, {**found[code], "frontier": key})
        return found

    def held_compared(self, state: Mapping[str, Any], compared: Sequence[Mapping[str, Any]], candidate_dir: Path, *, new: Collection[str]) -> dict[int, dict[str, Any]]:
        """By its place in the list, what the host keeps of each comparison that names a component the published library holds already (framework 0.58.0; CPU, no run).

        ``new``: the names of the candidates of the hand-over, which a comparison names first. The runs are the ones
        the round was given; the calls are the host's own record of them (:meth:`skills_described`).
        """
        from friday_agent import skill_account

        held = self.held_already(state, candidate_dir)
        named = {index: held[item["candidate"]] for index, item in enumerate(compared)
                 if item.get("decision") == skill_account.DECISIONS[1] and isinstance(item.get("candidate"), str) and item["candidate"] not in new and item["candidate"] in held}
        if not named:
            return {}
        given = [run for run in (state.get("curation") or {}).get("records") or () if run in state["runs"]]
        _declared, entered = self.skills_described(state, learning_cycle.local_skills(self.traces(state, given)), {})
        return {index: skill_account.held_record(compared[index], held=component, entered=entered, library=state["published"]) for index, component in named.items()}

    def skill_accounts(self, state: Mapping[str, Any], package_dir: Path | None = None) -> list[dict[str, Any]]:
        """The host's account of the item a round verifies, for each task with a copy or a matched run of a check about it (framework 0.53.0; CPU; :mod:`friday_agent.skill_account`).

        Made from what the cycle already keeps: the record of each adapted copy and what its session said of it, the
        copy's declaration, the matched runs of every check about the item (:meth:`five_pairs`), the planner's rows
        and the host's record of the calls in the copy's run, the evaluator's reading of each run and the answers on
        record about the two principles. Nothing is run, and nothing is judged. ``package_dir``: the package whose
        code the runs were made with, where it is not the one the Curator's last hand-over holds.
        """
        from friday_agent import skill_account

        name = self.pilot_item_entry(state)
        curation = state.get("curation") or {}
        if name is None or not curation.get("session"):
            return []
        package_dir = self.out_dir(curation["session"]) / "package" if package_dir is None else package_dir
        entry = skill_package.shared_entries(package_dir).get(name) if package_dir.is_dir() else None
        answers = (state.get("quality") or {}).get("answers") or {}

        def side(run: str | None) -> dict[str, Any] | None:
            if run is None or run not in state["runs"]:
                return None
            valid = bool(state["runs"][run]["valid"])
            return {"run": run, "valid": valid, "completed": self.completed(run) if valid else None, "answers": dict(answers.get(run) or {}), "met": self.met(state, run) if valid else None}

        rows = self.five_pairs(state, skill=name)
        adapters, adapted = curation.get("adapters") or {}, curation.get("adapted") or {}
        found = []
        for task in sorted({*adapters, *(row["task"] for row in rows)}):
            adapter = adapters.get(task) or {}
            needed: dict[str, list[str]] = {}
            if entry is not None and adapted.get(task):
                # What the copy's declaration says rests on each effect of the entry: its own word where it gives one, the entry's otherwise.
                try:
                    model = json.loads((self.out_dir(adapted[task]) / "skill_model.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    model = {}
                reference = next((skill for skill in (model.get("skills") if isinstance(model, Mapping) else None) or () if isinstance(skill, Mapping) and skill.get(skill_package.SHARED) == name), None)
                if reference is not None:
                    said = reference.get("needed_by") if isinstance(reference.get("needed_by"), Mapping) else {}
                    for effect in entry.get("effects") or ():
                        if isinstance(effect, Mapping) and isinstance(effect.get("name"), str):
                            targets = said.get(effect["name"], effect.get("needed_by") or [])
                            if isinstance(targets, list) and targets:
                                needed[effect["name"]] = [str(target) for target in targets]
            handed = skill_account.delegated(name, entry=entry, adapter=adapter.get("record"), consolidation=adapter.get("consolidation"), needed_by=needed)
            starts = []
            for row in rows:
                if row["task"] != task:
                    continue
                copy = row["candidate"] if row["candidate"] in state["runs"] else None
                starts.append({"start": row["start"], "check": row["check"], "route": row["route"], "eligible_by": row["eligible_by"], "original": side(row["published"]), "copy": side(copy),
                               "reading": skill_account.run_reading(read_rows(self.public / copy, "record"), name) if (entry is not None and copy is not None) else None,
                               "execution": self.entry_execution(state, name, copy)})
            found.append(skill_account.account(name, task=task, entry=entry, handed=handed, starts=starts))
        return found

    def skill_account_text(self, state: Mapping[str, Any]) -> str:
        """``verification/account.md`` of a session that is returned the runs of a round's verification (framework 0.53.0)."""
        from friday_agent import skill_account

        return skill_account.text(self.skill_accounts(state))

    def pilot_item_entry(self, state: Mapping[str, Any]) -> str | None:
        """The entry of the package that implements the item verified now: a function or a shared skill; None when no item is verified."""
        round_ = (state.get("pilot") or {}).get("round") or {}
        if not round_.get("item"):
            return None
        return (self.frontier()["entries"].get(round_["item"]) or {}).get("callable")

    def pilot_after_curation(self, state: dict[str, Any], *, session: str, handed: Mapping[str, Any], label: str, previous: Mapping[str, Any], candidate_dir: Path, awaiting: bool, retain: bool, trigger: str, returned: bool) -> None:
        """What a hand-over of the Curator means for the frontier and for the one verification of a round (CPU; nothing is run).

        The first hand-over of a round gives each new candidate its ID, enters what the session predicted of it and
        what it says of the earlier entries, and freezes the ranking before anything is run ("Freeze one combined
        ranking before active verification"). A return states the outcome; with ``defect`` one repair is made: a
        package whose code differs from the one that was tested is rechecked from every case (the third version's
        recheck), and the repair of one task's adapter has a copy of that task adapted anew and that task's cases
        run again (:meth:`retest_plan`). A session opened for the second item of the ranking has copies adapted for
        that item.
        """
        import time

        from friday_agent import cycle_four

        book, log = self.pilot_book(state), self.log()
        frontier = self.frontier()
        entries = frontier["entries"]
        second = trigger == cycle_four.SECOND_TRIGGER
        if self.function_scopes:
            # Framework 0.42.3: a claim of scope about an entry of the library is kept with that entry of the frontier, once.
            by_callable = {entry["callable"]: key for key, entry in entries.items() if entry.get("callable") and not entry.get("withdrawn")}
            kept = False
            for claim in handed.get("scopes") or ():
                key = by_callable.get(claim.get("skill"))
                if key is not None and not any(told["task"] == self.task and told["restriction"] == claim["restriction"] for told in entries[key].get("narrowings") or ()):
                    entries[key].setdefault("narrowings", []).append({"task": self.task, "session": session, "restriction": claim["restriction"], "shows": claim["shows"], "records": list(claim["records"]), "at": time.time()})
                    kept = True
            if kept:
                self.frontier_save(frontier)
        if not returned and not second:
            ids: dict[str, str] = {}
            for number, item in enumerate(handed.get("candidates") or (), start=1):
                key = f"{self.task}-c{number}"
                ids[item["name"]] = key
                entries[key] = {"id": key, "name": item["name"], "kind": item["kind"], "task": self.task, "language": self.reg()["learning_task"]["language"], "session": session, "proposed_at": time.time(),
                                "proposed_with_library": state["published"], "prediction": {name: item[name] for name in ("when_needed", "responsibility", "caller_decides", "records")},
                                "callable": item.get("callable"), "versions": [], "evidence": {}, "uses": {}, "reviews": [], "rounds": [], "withdrawn": None}
                if self.fifth:
                    # Framework 0.45.0 (PROJECT.md D115): the records a candidate is put forward from are kept with where each comes from: the frozen
                    # program and the version of the library that ran, the start, and what the run was made for. They are runs that were made
                    # before the library held the entry: what ran in them was code of the task's own.
                    entries[key]["prediction"]["records_told"] = [self.run_origin(state, run) for run in item.get("records") or () if run in state["runs"]]
                if self.late_ideas and item.get("from_note"):
                    # Framework 0.42.2: a dated note put forward formally. It counts as one of this task's new candidates.
                    note = next(note for note in frontier["notes"] if note["id"] == item["from_note"])
                    note["nominated_as"], note["nominated_in"], note["nominated_at"] = key, session, time.time()
                    entries[key]["from_note"] = note["id"]
                    log.add("note_nominated", chosen_by=f"curator:{session}", evidence=sorted(item.get("records") or ()), session=session, note=note["id"], candidate=key, what="a dated note put forward formally: it counts as one of this task's new candidates")
            for key, name in sorted((dict(handed.get("implements") or {}) if self.late_ideas else {}).items()):
                # Framework 0.42.2: an earlier idea is given code. It keeps its ID and uses none of this task's new candidates.
                entries[key]["callable"] = name
                entries[key]["implemented"] = {"session": session, "task": self.task, "callable": name, "library": state["published"], "at": time.time()}
                log.add("idea_implemented", chosen_by=f"curator:{session}", session=session, candidate=key, callable=name, what="an earlier idea without code is given code; it keeps its ID")
            for review in handed.get("reviews") or ():
                entries[review["id"]].setdefault("reviews", []).append({"task": self.task, "session": session, **{name: review.get(name) for name in ("need_arose", "implementation_ran", "caller_relied", "independently_confirmed", "why", "non_use")}})
            ranking = [ids.get(name, name) for name in handed.get("ranking") or ()]
            for place, key in enumerate(ranking, start=1):
                entries[key].setdefault("rounds", []).append({"task": self.task, "session": session, "place": place, "verified_actively": place == 1, "outcome": None})
            book["candidates"] = [{"id": ids[item["name"]], **{name: item.get(name) for name in ("name", "kind", "callable")}} for item in handed.get("candidates") or ()]
            book["round"] = {"session": session, "names": [item["name"] for item in handed.get("candidates") or ()], "ids": ids, "ranking_as_handed": list(handed.get("ranking") or ()), "ranking": ranking,
                             "item": ranking[0] if ranking else None, "tried": ranking[:1], "why_first": handed.get("why_first"), "would_change": handed.get("would_change"), "returns": [], "evidence": {}}
            if self.whole_skills:
                # Framework 0.53.0: the comparisons of two tasks' skills, in the session's words, with the round they were made in and with the frontier,
                # where every later Curator reads them. A decision is a result as it stands: `keep_local` is kept as `put_forward` is.
                from friday_agent import skill_account

                compared = [dict(item) for item in handed.get(skill_account.FIELD) or ()]
                book["round"][skill_account.FIELD] = compared
                # Framework 0.58.0: a comparison that names what the published library holds already is kept with what the host's record of the calls
                # shows of that component for each of the two skills. Nothing is put forward for it, and no run is made.
                of_the_library = self.held_compared(state, compared, candidate_dir, new={item["name"] for item in handed.get("candidates") or ()}) if self.shared_already else {}
                kept = skill_account.record(compared, task=self.task, session=session, at=time.time(), **({"held": of_the_library} if of_the_library else {}))
                frontier.setdefault(skill_account.FIELD, []).extend(kept)
                log.add("whole_skills_compared", chosen_by=f"curator:{session}", evidence=sorted({run for item in handed.get("candidates") or () for run in item.get("records") or ()}), session=session,
                        tasks_given=sorted(self.reg()["tasks"]), comparisons=[{key: item.get(key) for key in ("skills", "decision", "candidate", skill_account.HELD) if key != skill_account.HELD or item.get(key)} for item in kept],
                        what="skills of two tasks compared part by part by the session; which tasks and skills, and the decision, are the session's"
                             + ("; where a comparison names a component the published library holds already, the host's record of the calls is set beside it (component reuse, observed or not)" if of_the_library else ""))
            self.frontier_save(frontier)
            log.add("candidates_recorded", chosen_by=f"curator:{session}", evidence=sorted({run for item in handed.get("candidates") or () for run in item.get("records") or ()}), session=session, package=label,
                    candidates=[{"id": ids[item["name"]], **{name: item.get(name) for name in ("name", "kind", "when_needed", "responsibility", "caller_decides", "callable")}} for item in handed.get("candidates") or ()])
            if handed.get("reviews"):
                log.add("reviews_recorded", chosen_by=f"curator:{session}", session=session, reviews=[{name: review.get(name) for name in ("id", "need_arose", "implementation_ran", "caller_relied", "independently_confirmed", "non_use")} for review in handed["reviews"]])
            log.add("ranking_frozen", chosen_by=f"curator:{session}", session=session, ranking=ranking, verified_actively=ranking[0] if ranking else None, why_first=handed.get("why_first"), would_change=handed.get("would_change"),
                    before_any_run_of_it=True, what="one combined ranking of this task's new candidates and the earlier ones whose claims are open; the first item is the one verified actively in this round")
            # Framework 0.54.0: which functions of the code that is put forward for the library are the operator's starter's as they were given, so
            # that what a library holds of the operator's is told apart from what was learned (nothing where no starter is registered).
            self.starter_recorded(session, {path.name: path.read_text(encoding="utf-8") for path in sorted(candidate_dir.glob("*.py"))}, of="the code a Curator handed over for the library", chosen_by="host")
            return
        round_ = book["round"]
        if self.late_ideas:
            self.late_ideas_take(frontier, round_, session=session, handed=handed, published=state["published"])
        if self.fifth and returned and not second and any(check.get("route") == "proposer" for check in handed.get("checks") or ()):
            return      # framework 0.43.0: the hand-over carries the request to the Proposer and states no outcome yet
        if second:
            item = round_["ranking"][1]
            round_["item"] = item
            round_["tried"].append(item)
            book["second_due"] = None
            for candidate in handed.get("candidates") or ():      # an idea that is given code for its verification
                key = round_["ids"].get(candidate["name"])
                if key is not None and entries[key].get("callable") != candidate.get("callable"):
                    entries[key]["callable"] = candidate.get("callable")
            entries[item]["rounds"][-1]["verified_actively"] = True
            self.frontier_save(frontier)
            state["curation"]["adapted_for_an_earlier_item"] = dict(previous.get("adapted") or {})
            state["curation"]["adapted"], state["curation"]["adapters"] = {}, {}
            room = max(0, int(self.reg()["limits"]["actor_adaptation_sessions"]) - int(state.get("adaptations", 0)))
            wanted = [entry["task"] for entry in handed.get("adaptations") or ()]
            verification = state.get("verification") or {"adaptations": [], "to_run": [], "to_design": [], "unreturned": []}
            verification["adaptations"] = wanted[:room]
            state["verification"], state["candidate_awaiting_checks"] = verification, False
            log.add("ranking_frozen", chosen_by="rule", session=session, ranking=round_["ranking"], verified_actively=item, what="the second item of the same frozen ranking is verified, after the first did not hold", before_any_run_of_it=True)
            return
        readings = [{name: entry.get(name) for name in ("task", "relied", "relied_why", "confirmed", "confirmed_why")} for entry in handed.get("consolidation") or () if isinstance(entry, Mapping)]
        if self.fifth:
            # Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Keep the old judgment with its caller version and cited run."): a
            # reading of a caller is kept with the copy that was read, the run it was read in and the session that read it. 0.43.3 kept the
            # reading by task alone, so after a copy was adapted anew it was told beside the runs of the new copy as if it were of that one.
            # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "A later Actor should be able to tell which caller, shared implementation,
            # and run a conclusion describes."): a reading is kept with the code of the entry that ran in the run it names as well, and the
            # copy is read from that run. 0.44.0 took the copy from the copies of the hand-over it had just taken, which names none once
            # the package is revised, and kept no version of the entry's code: after the one repair of a round by a change of the shared
            # code, the reading of the code before the change was told beside the runs of the revised code as if it were of them.
            adapted = dict(previous.get("adapted") or {})
            given = {entry.get("task"): entry for entry in handed.get("consolidation") or () if isinstance(entry, Mapping)}
            entry_name = (entries.get(round_.get("item")) or {}).get("callable")

            def bound(reading: Mapping[str, Any]) -> dict[str, Any]:
                said_of = given.get(reading["task"]) or {}
                run = said_of.get("run") if isinstance(said_of.get("run"), str) else None
                info = state["runs"].get(run) if run else None
                package = (info or {}).get("package") or previous.get("package")
                implementation = None
                if entry_name and package and (entry_name in library.package_functions(self.package_dir(package)) or entry_name in skill_package.shared_entries(self.package_dir(package))):
                    implementation = library.entry_identity(self.package_dir(package), entry_name)
                return {**reading, "copy": self.program_of(info["session"]) if info else adapted.get(reading["task"]), "run": run, "records": list(said_of.get("records") or ()), "session": session,
                        "implementation": implementation, "library": package, "start": None if info is None else (info.get("handed_case") or info.get("case"))}

            readings = [bound(reading) for reading in readings]
        round_["returns"].append({"session": session, "item": round_["item"], "outcome": handed.get("outcome"), "readings": readings, "repair": handed.get("repair")})
        log.add("outcome_recorded", chosen_by=f"curator:{session}", session=session, item=round_["item"], outcome=handed.get("outcome"), readings=readings)
        waiting = state.get("awaiting_validation")
        if awaiting and waiting is not None:
            waiting["tested_session"] = previous["session"]
            if library.same_code(self.out_dir(previous["session"]) / "package", candidate_dir):
                waiting["documentation_only"] = True
                log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind="documentation_only", package=label, revises=previous.get("package"),
                        what="the package differs from the one that was tested in its documentation alone: the same code ran, and no run is made for it")
            else:
                book["repair"] = {"kind": cycle_four.REPAIR_KINDS[0], "session": session, "package": label, "revises": previous.get("package"), "item": round_["item"]}
                log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind=cycle_four.REPAIR_KINDS[0], package=label, revises=previous.get("package"), item=round_["item"],
                        what="the code of the item was repaired after its checks came back: the package is frozen apart and run once from each case of those checks, with the copies as they were adapted")
            return
        asked = handed.get("repair")
        if asked and not retain and state["curation"].get("adapted", {}).get(asked["task"]):
            task = asked["task"]
            before = state["curation"]["adapted"].pop(task)
            state["curation"].setdefault("adapters_before_a_repair", {})[task] = (state["curation"].get("adapters") or {}).get(task)
            book["repair"] = {"kind": cycle_four.REPAIR_KINDS[1], "task": task, "session": session, "copy_before": before, "planned": None, "runs": [], "item": round_["item"]}
            state["verification"] = {"adaptations": [task], "to_run": [], "to_design": [], "unreturned": []}
            state["candidate_awaiting_checks"] = False
            log.add("repair_recorded", chosen_by=f"curator:{session}", session=session, kind=cycle_four.REPAIR_KINDS[1], task=task, package=label, copy_before=before, item=round_["item"],
                    what="the adapter of one task is repaired: a session of the Actor adapts a copy of that task's part anew, and that task's cases are run again")

    def retest_plan(self) -> dict[str, Any]:
        """The runs that retest a task whose adapter was repaired (CPU, no session): the new copy, from each case the copy before it ran from."""
        state = self.load()
        step = self.next_step(state)
        if step["step"] != "retest":
            raise Refused(f"the fixed rule does not call for the retest of a repaired adapter now: {step}")
        book, curation = self.pilot_book(state), state["curation"]
        repair, task = book["repair"], book["repair"]["task"]
        entry = self.pilot_item_entry(state)
        arm = self.arm(state, task, "candidate")
        tested = [(check, run) for check, result in (curation.get("results") or {}).items() if result.get("skill") == entry for run in result.get("runs") or ()
                  if run.get("name") and run.get("valid") is not False and run.get("version") == "candidate" and run.get("task") == task]
        # Framework 0.45.1: from the case the run that is retested began from, under the name the host registered it under (the name a
        # run is told to the Curator by is the catalog's, which is not the registered one for a scene the host made for a pair).
        beside = {run["name"]: ({"handed_case": state["runs"][run["name"]]["handed_case"]} if state["runs"][run["name"]].get("handed_case") and state["runs"][run["name"]]["handed_case"] != state["runs"][run["name"]]["case"] else {})
                  for _check, run in tested}
        to_run = [self.arm_run(state, f"{self.tag}-rt{curation['n']}-{task}-{run['case']}", arm, cases=state["runs"][run["name"]]["cases"], case=state["runs"][run["name"]]["case"], kind="retest", check=check, of=run["name"], **beside[run["name"]])
                  for check, run in tested]
        repair["planned"] = [item["name"] for item in to_run]
        state["to_run"] = to_run
        self.log().add("retest_planned", chosen_by="rule", evidence=[run["name"] for _check, run in tested], task=task, session=arm["session"], package=arm["package"], runs=repair["planned"])
        if not to_run:
            self.after_runs(state)
        self.save(state)
        return {"task": task, "to_run": repair["planned"]}

    def pilot_pairs(self, state: Mapping[str, Any], *, skill: str | None = None) -> dict[tuple[str, str], dict[str, Any]]:
        """The matched runs of the verification of one item, by task and case: the part as it runs now, and the adapted copy with the package as it is decided on.

        ``skill``: the entry the checks are about (the item that is verified now); None for every check of the cycle.
        """
        from friday_agent import cycle_four

        curation, book = state["curation"], state.get("pilot") or {}
        sides: dict[tuple[str, str], dict[str, Any]] = {}
        for result in (curation.get("results") or {}).values():
            if skill is not None and result.get("skill") != skill:
                continue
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
        """Close the verification of a round by the rules of the fourth version (CPU): record what the runs show of the item, then offer the Curator's package as the next version, or open the session for the second item.

        The user's answer of 2026-12-04 (PROJECT.md D98). What the host records of the item, by task
        (:func:`friday_agent.cycle_four.evidence_of`): ``verified`` when no copy lost a run the part itself met the
        registered outcome in and the item ran in such a run; ``check_failed`` when a copy lost one;
        ``execution_undetermined`` when a run was made and its record cannot show the item running; ``unverified``
        otherwise. "Conditional fallback. If there is no evidence-supported repair for a failed check, or the repair
        still fails, the Curator may try the second-ranked item from the same frozen list": when the item's check
        failed, or the Curator said that no repair is supported, and the ranking holds a second item, a session of the
        Curator is due for it. Otherwise the round is closed and the package the Curator last handed over becomes the
        next version of the library: every callable entry is offered with the evidence it has, verified or not, and
        no run decides whether it is offered. The evidence stays with the version of the code that earned it.
        """
        from friday_agent import cycle_four

        state = self.load()
        if state.get("to_run"):
            raise Refused("runs are due: the round is closed when they are on record")
        step = self.next_step(state)
        if step["step"] != "settle":
            raise Refused(f"the fixed rule does not call for the close of a round's verification now: {step}")
        curation, book, log = state["curation"], self.pilot_book(state), self.log()
        round_ = book.get("round") or {"item": None, "ranking": [], "tried": [], "returns": [], "evidence": {}}
        retain = bool(curation["retain"])
        session, label = curation["session"], curation["package"]
        published_dir = self.published_dir(state)
        package_dir = published_dir if retain else self.out_dir(session) / "package"
        # Framework 0.49.0 (PROJECT.md D126; :mod:`friday_agent.kept_back`): the round was closed with the library as it was, after the runs of its
        # verification. What those runs show of the item is recorded as for a package that is released, with the code as it was tested.
        from friday_agent import kept_back

        kept = curation.get(kept_back.FIELD) if retain else None
        tested_dir = self.out_dir(kept["package_handed_over_in"]) / "package" if kept else None
        if kept and library.snapshot_sha256(tested_dir) != kept["package_snapshot_sha256"]:
            raise Refused(f"the package {kept['package']} is not what it was when the library was kept as it was: its record is not made from other files")
        frontier = self.frontier()
        entries = frontier["entries"]
        item = round_.get("item")
        outcome = (round_["returns"][-1]["outcome"] if round_.get("returns") and round_["returns"][-1]["item"] == item else None)
        evidence: dict[str, Any] = {}
        pairs: list[dict[str, Any]] = []
        if item is not None and (not retain or kept):
            name = entries[item]["callable"]
            shared = skill_package.shared_entries(tested_dir if kept else package_dir)
            identity = library.entry_identity(tested_dir if kept else package_dir, name)
            readings = {reading["task"]: reading for reading in (round_["returns"][-1]["readings"] if round_.get("returns") else ())}
            by = f"a copy of the task's part adapted to it, in the verification of the round of {self.task}" + (f"; one repair ({book['repair']['kind']})" if (book.get("repair") or {}).get("item") == item else "")
            if self.fifth:
                # Framework 0.43.3 (the user, 2026-12-06, PROJECT.md D113): what the runs show of the item is recorded claim by claim. A replacement
                # is `preserved` in a task only from an eligible start with the program as it is frozen and its copy both completing the task
                # with both principles met in the two runs of one check; a scene of a request to the Proposer is told as a challenge; whether
                # the entry ran, and what a copy did by itself, are told beside it. 0.43.2 and the fourth version recorded `verified` whenever
                # a copy completed the task with the entry running, whatever the program itself had done, in a check or in a scene of a request.
                evidence, pairs = self.five_evidence(state, item=item, name=name, identity=identity)
                # Framework 0.44.0 (PROJECT.md D114): what the Curator read of a caller is told with the copy it read. The runs the evidence of
                # a task is made of are those of the copy that ran last; a reading of a copy that was adapted anew afterwards (the one repair
                # of the round) stays a reading of that earlier copy, and for the later copy `relied` and `confirmed` are not said.
                # Framework 0.45.0 (PROJECT.md D115): a reading is of the runs that are told when both its caller and the code of the entry it
                # was made with are the ones those runs are of. The caller of the runs told is read from the runs themselves (the session whose
                # files ran), and the code is the identity the evidence is recorded for. A reading made before the code was revised (the one
                # repair of a round by a change of the shared code) or before the copy was adapted anew stays a reading of what ran then.
                adapted_now = dict((kept or curation).get("adapted") or {})
                said: dict[str, list[dict[str, Any]]] = {}
                for back in round_.get("returns") or ():
                    if back.get("item") != item:
                        continue
                    for reading in back.get("readings") or ():
                        of_task = said.setdefault(reading["task"], [])
                        same = lambda other, reading=reading: (other.get("copy"), other.get("implementation")) == (reading.get("copy"), reading.get("implementation"))  # noqa: E731
                        of_task[:] = [other for other in of_task if not same(other)] + [dict(reading)]      # the newest reading of each caller with each version of the code
                repaired = (book.get("repair") or {}).get("item") == item
                for task, told in evidence.items():
                    callers = sorted({self.program_of(ran) for ran in (told["claims"].get("copies") or {}).values() if ran})
                    copy_now = callers[0] if len(callers) == 1 else adapted_now.get(task)
                    use = []
                    for reading in said.get(task, []):
                        same_caller = reading.get("copy") is not None and reading.get("copy") in callers
                        same_code = reading.get("implementation") == identity
                        use.append({**{key: reading.get(key) for key in ("relied", "relied_why", "confirmed", "confirmed_why", "copy", "run", "records", "session", "implementation", "library", "start")},
                                    "of_the_caller_whose_runs_are_told": same_caller, "of_the_code_whose_runs_are_told": same_code, "of_the_copy_whose_runs_are_told": same_caller and same_code})
                    current = next((reading for reading in use if reading["of_the_copy_whose_runs_are_told"]), None)
                    # Each run behind the record, once, with where it comes from: the program's side and the copy's side of each check, and a copy's run before the one repair.
                    behind = sorted({run for pair in pairs if pair["task"] == task for run in pair["runs"].values() if run and run in state["runs"]}, key=self.recorded(state).index)
                    entries[item].setdefault("evidence", {})[task] = {**told, "version": identity, "library": None, "outcome": outcome, "copy": copy_now, "callers": callers, "use": use,
                                                                      "relied": (current or {}).get("relied"), "confirmed": (current or {}).get("confirmed"), "by": by,
                                                                      # The outcome is the word of the last return. Where the one repair of the round followed it, it was said of what had run until then.
                                                                      "outcome_stated_before_the_repair": bool(repaired and outcome is not None),
                                                                      "runs": [self.run_origin(state, run) for run in behind]}
                round_["evidence"][item] = evidence
                entries[item]["rounds"][-1]["outcome"] = outcome
                if repaired and outcome is not None:
                    entries[item]["rounds"][-1]["outcome_stated_before_the_repair"] = True
                if self.whole_skills:
                    # Framework 0.53.0 (:mod:`friday_agent.skill_account`): the host's account of the item, task by task, as the runs stand at the close
                    # of the round: the whole of it in a file of the cycle, and what the frontier keeps of it with the evidence it is of.
                    from friday_agent import skill_account

                    accounts = self.skill_accounts(state, tested_dir if kept else package_dir)
                    path = self.cycle / "curation" / f"account-{item}.json"
                    path.write_text(json.dumps(accounts, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
                    briefs = {told["task"]: skill_account.brief(told) for told in accounts}
                    for task, told in briefs.items():
                        if task in entries[item].get("evidence", {}):
                            entries[item]["evidence"][task]["account"] = {**told, "file": f"curation/{path.name}", "sha256": _sha(path)}
                    log.add("account_recorded", chosen_by="host", evidence=sorted({row[side]["run"] for told in accounts for row in told["starts"] for side in ("original", "copy") if row.get(side)}), item=item, entry=name,
                            version=identity, file=f"curation/{path.name}", sha256=_sha(path), by_task=briefs, rule="friday_agent.skill_account.account",
                            what="made from the records the cycle keeps; nothing was run for it and nothing is judged: an effect the planner found confirmed is told as the program's own check")
                log.add("evidence_recorded", chosen_by="host", evidence=sorted({run for pair in pairs for run in pair["runs"].values() if run}), item=item, entry=name, version=identity, outcome_said=outcome,
                        by_task={task: {"status": told["status"], "replacement": told["claims"]["replacement"]["state"], "starts": told["starts"], "copy_runs_made": told["copy_runs_made"],
                                        "execution_in_the_runs_of_a_copy": {key: len(runs) for key, runs in told["claims"]["execution_in_the_runs_of_a_copy"].items()},
                                        "a_copy_completed_the_task": len(told["claims"]["a_copy_completed_the_task"]["met"]),
                                        "challenge": {key: len(found) for key, found in told["claims"]["challenge"].items() if found}} for task, told in evidence.items()},
                        pairs=[{key: pair[key] for key in ("task", "start", "check", "route", "claim", "reading", "why", "parent_ok", "candidate_ok", "eligible_by", "execution")} for pair in pairs], repair=book.get("repair"),
                        rule="friday_agent.cycle_five.matched_reading")
            else:
                sides = self.pilot_pairs(state, skill=name)
                ran = []
                for (task, case), side in sorted(sides.items()):
                    parent, candidate = side.get("published"), side.get("candidate")
                    pair = {"task": task, "start": case, "parent_ok": None if parent is None else self.primary(parent, task)["ok"], "candidate_ok": None if candidate is None else self.primary(candidate, task)["ok"],
                            "parent_missing": parent is None, "runs": {"published": parent, "candidate": candidate, **({"candidate_before_the_repair": side["candidate_before_the_repair"]} if "candidate_before_the_repair" in side else {})}}
                    pairs.append(pair)
                    if candidate is None:
                        continue
                    info = state["runs"][candidate]
                    if name in shared:
                        traces = self.traces(state, [candidate])[candidate]
                        executed = (traces["skills"].get(name) or {}).get("executed", 0) > 0 and traces["implementations"].get(name) == identity
                    else:
                        use = self.function_use(candidate, info, name)
                        executed = use.get("tool_calls", 0) > 0 and use.get("implementation_sha256") == identity
                    if executed:
                        ran.append({"run": candidate, "task": task, "start": case, "ok": bool(pair["candidate_ok"])})
                called = {}
                for task, copy in (curation.get("adapted") or {}).items():
                    out = self.out_dir(copy)
                    read = cycle_four.uptake_of((out / "program.py").read_text(encoding="utf-8"), json.loads((out / "skill_model.json").read_text(encoding="utf-8")), package_dir)
                    called[task] = name in read["functions_called"] or name in read["registered_from_the_catalog"]
                evidence = cycle_four.evidence_of(pairs, ran, called_by_the_copy=called)
                readings = {reading["task"]: reading for reading in (round_["returns"][-1]["readings"] if round_.get("returns") else ())}
                for task, told in evidence.items():
                    entries[item].setdefault("evidence", {})[task] = {
                        **told, "version": identity, "library": None, "outcome": outcome, "relied": (readings.get(task) or {}).get("relied"), "confirmed": (readings.get(task) or {}).get("confirmed"),
                        "by": f"a copy of the task's part adapted to it, in the verification of the round of {self.task}" + (f"; one repair ({book['repair']['kind']})" if (book.get("repair") or {}).get("item") == item else ""),
                    }
                round_["evidence"][item] = evidence
                entries[item]["rounds"][-1]["outcome"] = outcome
                log.add("evidence_recorded", chosen_by="host", evidence=sorted({run for pair in pairs for run in pair["runs"].values() if run}), item=item, entry=name, version=identity, outcome_said=outcome,
                        by_task={task: {key: told[key] for key in ("status", "starts", "runs_it_ran_in_with_the_outcome_met", "copy_runs_made")} for task, told in evidence.items()},
                        pairs=[{key: pair[key] for key in ("task", "start", "parent_ok", "candidate_ok")} for pair in pairs], repair=book.get("repair"), rule="friday_agent.cycle_four.evidence_of")
        failed = any(told["status"] == cycle_four.EVIDENCE[1] for told in evidence.values()) or outcome == cycle_four.OUTCOMES[3]
        # Framework 0.50.0 (the user, 2026-12-10, PROJECT.md D127; :mod:`friday_agent.repair_fallback`): "When the Curator chooses that option and the
        # result is explicitly `check_failed`, honor it. ... Keep `undetermined` distinct from failure. This decision should take no
        # additional Curator session." The hand-over that made the one repair of the round said that the library is kept as it was if the
        # repair still fails. What the runs of the repair show of the item is read here, by the rule that read every other run of the
        # round. Some task `check_failed`: the round is closed with the library as it was, as a hand-over that says `retain` after the
        # runs closes it (:mod:`friday_agent.kept_back`), with the package as it was tested after the repair. Anything else, runs that do
        # not tell included: the word does not apply, and the round closes by the registered rule as it did.
        fallback = None
        said = curation.get("if_repair_fails") if (self.keep_if_repair_fails and not retain and item is not None) else None
        if said is not None and said.get("item") == item:
            import time

            from friday_agent import repair_fallback

            made = book.get("repair") or {}
            waiting_now = state.get("awaiting_validation") or {}
            of_item = made.get("item") == item
            adapter = (made.get("kind") if of_item else said["repair"].get("kind")) == cycle_four.REPAIR_KINDS[1]
            # The repair of one task's adapter is run again in that task alone: its record is the one read. A check that failed in another
            # task before the repair stands as it was, is told beside the reading, and decides nothing of it.
            of_task = (made.get("task") if of_item else said["repair"].get("task")) if adapter else None
            copy_after = (curation.get("adapted") or {}).get(made.get("task")) if (of_item and adapter) else None
            # A repair of an adapter is made when a copy of the task's part was adapted anew; where no session of the Actor was left for it,
            # the part ran as it was, and the record says that no repair was made.
            was_made = of_item and (copy_after is not None if adapter else True)
            read = repair_fallback.reading({task: told["status"] for task, told in evidence.items()}, repaired=was_made, of_task=of_task)
            if not of_item:
                # The hand-over asked for a repair and none is on record as made of the item: the fourth version records a hand-over that changes the
                # documentation of its package alone as no repair, also where it names the adapter of a task, and runs nothing after it. The host's
                # record of the item is then what the first runs showed, and the record of the round says that no run followed a repair.
                repair_told = {**{key: said["repair"][key] for key in ("kind", "task", "package") if said["repair"].get(key) is not None}, "session": said["session"], "made": False, "runs": [],
                               "documentation_only": bool(waiting_now.get("documentation_only"))}
            elif adapter:
                repair_told = {"kind": made["kind"], "session": made.get("session"), "task": made.get("task"), "made": was_made, "copy_before": made.get("copy_before"), "copy_after": copy_after,
                               "runs": [{key: run.get(key) for key in ("name", "of", "task", "case")} for run in made.get("runs") or ()]}
            else:
                repair_told = {"kind": made.get("kind"), "session": made.get("session"), "package": made.get("package"), "revises": made.get("revises"), "made": True,
                               "runs": [{key: run.get(key) for key in ("name", "of", "task", "case")} for run in (waiting_now.get("recheck") or {}).get("runs") or ()],
                               "not_run": [dict(told) for told in (waiting_now.get("recheck") or {}).get("not_run") or ()]}
            fallback = {"session": said["session"], "item": item, "decision": said["decision"], "applies": read["applies"], "result": read["result"], "why": read["why"], "by_task": read["by_task"], "read_in": read["read_in"],
                        **({"standing_failed_elsewhere": read["standing_failed_elsewhere"]} if read["standing_failed_elsewhere"] else {}), "repair": repair_told}
            # Before anything is written of it: the package whose candidates would be kept back is the one the session handed over with the word.
            if read["applies"] and library.snapshot_sha256(package_dir) != said["repair"]["package_snapshot_sha256"]:
                raise Refused(f"the package {label} is not what it was when its session handed it over with the repair: its record is not made from other files")
            log.add("repair_fallback_read", chosen_by="rule", evidence=sorted({run for pair in pairs for run in pair["runs"].values() if run}), session=said["session"], item=item, applies=read["applies"], result=read["result"],
                    by_task=read["by_task"], read_in=read["read_in"], standing_failed_elsewhere=read["standing_failed_elsewhere"], why=read["why"], repair=repair_told, rule=repair_fallback.RULE,
                    what=("where the repair is read, the check of the item is failed at the close of the round, and the session that stated `defect` had said that the library is then kept as it was: the round is closed with the library as it was, and no session is opened"
                          if read["applies"] else "the session that stated `defect` had said that the library is kept as it was if the repair still fails; where the repair is read, the host's record of the item holds no failed check, so that does not apply"))
            if read["applies"]:
                # The package as it was tested last, after the repair, is the one whose candidates are kept back; the library is taken as it is published.
                tested_dir = package_dir
                # The copies the tested package ran with: those of the hand-over, or, after a change of the code (which is run again with the
                # copies as they were adapted), those that were adapted to the package before the repair.
                kept = {**repair_fallback.kept(said, library=state["published"], package=label, snapshot_sha256=library.snapshot_sha256(tested_dir), tested_in=session, read=read, repair=repair_told, at=time.time()),
                        "adapted": dict(curation.get("adapted") or said["before_the_repair"].get("adapted") or {}), "adapters": dict(curation.get("adapters") or said["before_the_repair"].get("adapters") or {})}
                retain, package_dir = True, published_dir
                state["curation"][kept_back.FIELD] = kept
        # Framework 0.43.3: the one count of the Curator's sessions, in which a session that corrected the cases of a hand-over alone uses none
        # (0.43.2 counted it here, so the second-ranked candidate could be left untried while the driver's status showed a session left).
        left = self.curator_sessions(state)["left"]
        state["candidate_awaiting_checks"], state["verification"] = False, None
        if state.get("awaiting_validation"):
            state.setdefault("validations", []).append(state["awaiting_validation"])
            state["awaiting_validation"] = None
        book["settled"].append({"candidate": item, "decision": "check_failed" if failed else "closed", "outcome": outcome, "evidence": evidence, "pairs": pairs, "package": kept["package"] if kept else label, "session": session,
                                "repair": book.get("repair"), **({"library_kept": state["published"], "kept_back": True} if kept else {}),
                                # Framework 0.50.0: what the hand-over that made the repair said of a repair that still fails, and what the host read of its runs.
                                **({"repair_fallback": fallback} if fallback else {})})
        # Framework 0.49.0: a round that its Curator closed with the library as it was verifies no second item.
        if failed and len(round_["ranking"]) >= 2 and len(round_["tried"]) < 2 and left > 0 and not kept:
            lost = any(told["status"] == cycle_four.EVIDENCE[1] for told in evidence.values())
            why = ("the one repair of the round was made, and a copy adapted to it still lost a run that the part itself completed with both requirements met" if lost and (book.get("repair") or {}).get("item") == item
                   else "a copy adapted to it lost a run that the part itself completed with both requirements met" if lost else "you found that the records support no specific repair")
            second = round_["ranking"][1]
            book["second_due"] = {"candidate": second, "item": entries[second]["name"], "why": why, "after": item}
            state["curation_closed"] = False
            self.frontier_save(frontier)
            log.add("second_candidate_due", chosen_by="rule", after=item, candidate=second, why=why)
            self.save(state)
            return {"closed": False, "second_due": book["second_due"], "host_only": {"evidence": {task: told["status"] for task, told in evidence.items()}}}
        version = state["published"]
        offered_now = sorted({*skill_package.shared_entries(package_dir), *library.package_functions(package_dir)})
        changed = (not retain) and library.snapshot_sha256(package_dir) != library.read_version(self.library, state["published"])["snapshot_sha256"]
        if changed:
            version = f"L{len(library.versions(self.library))}"
        shared = skill_package.shared_entries(package_dir)
        functions = library.package_functions(package_dir)
        compatible = None
        if changed and self.library_compatibility:
            # Framework 0.46.0 (PROJECT.md D117: "Check shared-library compatibility before publication."): the package as it is released
            # is read once more, and a package in which a function reads a name that nothing gives it is not offered. The record of the
            # check is kept with the version of each entry, apart from its evidence: it says nothing of what the code does.
            read, alone = compatibility.missing_names(package_dir, self.tool_names(state)), compatibility.program_check(package_dir, self.tool_names(state))
            compatible = compatibility.record(read, self.tool_names(state), alone)
            if not compatible["compatible"]:
                raise Refused("the package that is to be offered as the next version reads names that nothing gives it, and is not offered: " + "; ".join(compatibility.refusals(read, alone) or read.get("problems") or ["it could not be read"]))
        told_entries = {}
        kept_entries: dict[str, Any] = {}
        tested_names = sorted({*skill_package.shared_entries(tested_dir), *library.package_functions(tested_dir)}) if kept else []
        for key, entry in sorted(entries.items()):
            name = entry.get("callable")
            if kept and name is not None and name in tested_names and name not in offered_now and not entry.get("versions"):
                # Framework 0.49.0: a candidate of the round whose code is in the package as it was tested, and in no version of the library. The
                # code, the check that failed and the Curator's reason stay with it for a later review; from here on it names no code of the
                # library, so no version holds it and no session that prepares a task is given it.
                from friday_agent import cycle_five

                identity = library.entry_identity(tested_dir, name)
                in_shared = name in skill_package.shared_entries(tested_dir)
                lost = [{"check": pair["check"], "task": pair["task"], "start": pair["start"], "why": pair["why"], "original": pair["runs"]["published"], "copy": pair["runs"]["candidate"],
                         # Framework 0.50.0: where the one repair of the round was made, the copy's run before it.
                         **({"copy_before_the_repair": pair["runs"]["candidate_before_the_repair"]} if pair["runs"].get("candidate_before_the_repair") else {})}
                        for pair in pairs if key == item and pair.get("claim") == cycle_five.CLAIMS[0] and pair.get("reading") == cycle_five.READINGS[1]]
                if entry.get(kept_back.FIELD):
                    entry.setdefault("kept_back_before", []).append(entry[kept_back.FIELD])
                entry[kept_back.FIELD] = kept_back.entry_record(
                    {name_: kept[name_] for name_ in ("task", "session", "at", "library_kept", "package", "package_snapshot_sha256", "package_handed_over_in", "item_verified", "outcome_stated", "why", "scope", "records", "rule",
                                                      *(("after_a_repair",) if kept.get("after_a_repair") else ()))},
                    callable_name=name, is_a="a shared skill of the catalog" if in_shared else "a function", file=(library.package_functions(tested_dir).get(name) or {}).get("file") or "skill_model.json",
                    implementation_sha256=identity, depends_on=[other for other in library.reaches(tested_dir, name) if other != name], verified=key == item,
                    evidence={task: told["status"] for task, told in (entry.get("evidence") or {}).items() if told.get("version") == identity}, failed=lost)
                entry["callable"] = None
                kept_entries[key] = {"name": name, "version": identity, "the_item_verified": key == item, "evidence": entry[kept_back.FIELD]["evidence"], "checks_failed": len(lost)}
                continue
            if name in offered_now:
                identity = library.entry_identity(package_dir, name)
                if not entry.get("versions") or entry["versions"][-1]["implementation_sha256"] != identity:
                    entry.setdefault("versions", []).append({"library": version, "name": name, "file": (functions.get(name) or {}).get("file") or "skill_model.json", "is": "a shared skill of the catalog" if name in shared else "a function",
                                                            "implementation_sha256": identity, "depends_on": [other for other in library.reaches(package_dir, name) if other != name],
                                                            **({"compatibility": {key: compatible[key] for key in ("checked", "compatible", "rule", "framework_version", "names_given_sha256")} | {"library": version}} if compatible else {})})
                for told in (entry.get("evidence") or {}).values():
                    if told.get("version") == identity and told.get("library") is None:
                        told["library"] = version
                told_entries[key] = {"name": name, "version": identity, "evidence": {task: told["status"] for task, told in (entry.get("evidence") or {}).items() if told.get("version") == identity}}
            elif name is not None and entry.get("versions") and not entry.get("withdrawn"):
                entry["withdrawn"] = {"library": version, "task": self.task, "session": session}
        if changed:
            library.release_offered(self.library, version=version, parent=state["published"], package_dir=package_dir, label=label, proposed_by={"role": "curator", "session": session},
                                    record={"entries": told_entries, "round": {key: round_.get(key) for key in ("ranking", "tried", "why_first", "would_change")}, "task": self.task,
                                            **({"compatibility": compatible} if compatible else {})})
            state["published"] = version
            state["packages"][version] = label
            if self.fifth:
                # Framework 0.45.0: the runs of this round that ran with the package as it is released are told with the version it now is.
                for entry in entries.values():
                    for told in (entry.get("evidence") or {}).values():
                        for origin in told.get("runs") or ():
                            if origin.get("library") == label and origin.get("library_version") is None:
                                origin["library_version"] = version
        self.frontier_save(frontier)
        log.add("library_offered" if changed else "candidate_settled", chosen_by="host", evidence=sorted({run for pair in pairs for run in pair["runs"].values() if run}), version=version, parent=None if not changed else curation.get("parent") or None,
                decision="offered_with_its_evidence" if changed else "retain", entries=told_entries, ideas_without_code=sorted(key for key, entry in entries.items() if entry.get("callable") is None and not entry.get(kept_back.FIELD)),
                # Framework 0.49.0: the candidates that were kept back with the package as it was tested, and why.
                **({"kept_back": kept_entries, "package_kept_back": kept["package"], "package_snapshot_sha256": kept["package_snapshot_sha256"], "library_kept": state["published"], "why": kept["why"], "scope": kept["scope"],
                    "rule": kept["rule"], **({"after_a_repair": kept["after_a_repair"]} if kept.get("after_a_repair") else {})} if kept else {}),
                # Framework 0.50.0: the word said with the repair did not apply, and the round closed by the registered rule.
                **({"repair_fallback": fallback} if fallback and not fallback["applies"] else {}),
                # Framework 0.46.0: the check of names the released package passed, told apart from the evidence of its entries.
                **({"compatibility": {key: compatible[key] for key in ("checked", "compatible", "rule", "functions_read", "names_given_sha256")}} if compatible else {}),
                withdrawn=sorted(key for key, entry in entries.items() if (entry.get("withdrawn") or {}).get("library") == version and changed))
        # Framework 0.50.0: a round that was closed with the library as it was because the repair still failed shared nothing. What its hand-over
        # said of a skill of a task's own to share goes with the package that was kept back, and is not entered as a decision: the skill
        # awaits one as it did. (A hand-over that says `retain` can say `keep_local` alone, so the round of 0.49.0 has nothing of the kind.)
        self.record_decisions(state, curation, shared_nothing=bool(kept and kept.get("after_a_repair")))
        state["revised_since_curation"] = []
        state["settled"] = {"decision": "offered_with_its_evidence" if changed else "retain", "reasons": [], "version": version if changed else None}
        if kept:
            state["settled"][kept_back.FIELD] = {**{name_: kept[name_] for name_ in ("session", "library_kept", "package", "package_snapshot_sha256", "item_verified", "outcome_stated", "why", "scope", "records", "rule")},
                                                 "candidates": kept_entries, "check_failed": bool(failed), **({"after_a_repair": kept["after_a_repair"]} if kept.get("after_a_repair") else {})}
        if fallback:
            state["settled"]["repair_fallback"] = fallback
        state["curation_closed"] = True
        self.save(state)
        return {"closed": True, "decision": state["settled"]["decision"], "version": version, "entries": sorted(told_entries), **({"kept_back": sorted(kept_entries), "package_kept_back": kept["package"]} if kept else {}),
                **({"repair_fallback": {key: fallback[key] for key in ("applies", "result")}} if fallback else {}),
                "host_only": {"evidence": {task: told["status"] for task, told in evidence.items()}, "pairs": [(pair["task"], pair["start"], pair["parent_ok"], pair["candidate_ok"]) for pair in pairs]}}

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

    def local_skills_across(self, state: Mapping[str, Any], local: Sequence[Mapping[str, Any]], tasks: Mapping[str, Mapping[str, Any]], traces: Mapping[str, Mapping[str, Any]]) -> str:
        """``local_skills.md`` of a cycle that brings a decision back on what other tasks showed (framework 0.56.0; :func:`friday_agent.across_tasks.text`).

        The declarations are read from the parts the session is given; which functions of the library were entered
        while the planner executed a skill, from the host's record of the calls of each of its runs
        (:meth:`calls_record`). Nothing is compared here and nothing is added to what the session is given elsewhere.
        """
        from friday_agent import across_tasks

        declarations, entered = self.skills_described(state, local, tasks)
        return across_tasks.text(local, declarations=declarations, entered=entered)

    def skills_described(self, state: Mapping[str, Any], local: Sequence[Mapping[str, Any]], tasks: Mapping[str, Mapping[str, Any]]) -> tuple[dict[str, Any], dict[tuple[str, str], dict[str, Any]]]:
        """By task, the skills its part declares; and by task and skill, in how many of its runs each function of the library was entered while the planner executed it."""
        from friday_agent import across_tasks

        declarations = {name: across_tasks.declared(task["part"]) for name, task in tasks.items()}
        entered: dict[tuple[str, str], dict[str, Any]] = {}
        for item in local:
            told = entered.setdefault((item["task"], item["skill"]), {"runs": 0, "functions": {}})
            for run in item["runs"]:
                rows = self.calls_record(run)["rows"] if run in state["runs"] else None
                if rows is None:
                    continue
                told["runs"] += 1
                under = {call["function"] for call in shared_calls.calls(rows) if isinstance(call.get("under"), Mapping) and call["under"].get("skill") == item["skill"]
                         and str(call.get("part") or "").startswith(skill_package.PART_PACKAGE)}
                for name in under:
                    told["functions"][name] = told["functions"].get(name, 0) + 1
        return declarations, entered

    def record_decisions(self, state: Mapping[str, Any], curation: Mapping[str, Any], *, shared_nothing: bool = False) -> None:
        """Keep, with the library, what the Curator decided of each skill of a task's own, and on which records.

        ``shared_nothing`` (framework 0.50.0): the round was closed with the library as it was although its hand-over
        changed the package, so what that hand-over meant to share was shared nowhere. Only what it kept local is
        a decision that stands. In a cycle that brings a decision back on what other tasks showed (framework 0.56.0)
        so is what it said of a skill whose knowledge the library held already: an item that names an entry the
        hand-over neither listed nor made a claim of scope about shared nothing in this round, and the library it
        names is the one that was kept.
        """
        handed = curation["handed"]
        stands: set[Any] = set()
        if shared_nothing and self.evidence_across_tasks:
            of_this_round = {entry.get("skill") for name in ("entries", "scopes") for entry in handed.get(name) or () if isinstance(entry, Mapping)}
            stands = {item.get("entry") for item in handed.get("considered") or () if item.get("disposition") != "keep_local" and isinstance(item.get("entry"), str)} - of_this_round
        considered = [item for item in handed.get("considered") or () if not shared_nothing or item.get("disposition") == "keep_local" or item.get("entry") in stands]
        if not considered:
            return
        traces = self.traces(state, [run for run in curation.get("records") or () if run in state["runs"]])
        listed = {(item["task"], item["skill"]): item for item in learning_cycle.local_skills(traces)}
        decisions = self.decisions()
        # Framework 0.57.0 (:mod:`friday_agent.selective_review`): the decisions that completed looks of the round's first hand-over gave again without
        # their awaiting one. What such a decision is made on of the other tasks grows by what its looks cited, and by nothing else.
        looks = {key: told for key, told in ((curation.get("reconsideration") or {}).get("decisions") or {}).items() if told.get("optional")}
        before = self.decisions_read(state) if looks else {}
        for item in considered:
            seen = listed.get((item["task"], item["skill"]), {"runs": [], "endings": {}, "parts": []})
            decisions[f"{item['task']}/{item['skill']}"] = {
                "disposition": item["disposition"], "why": item["why"], "entry": item.get("entry"), "session": curation["session"], "cycle": self.tag, "library_after": state["published"],
                "records": list(seen["runs"]), "endings": sorted(seen["endings"]), "parts": list(seen["parts"]),
            }
            if f"{item['task']}/{item['skill']}" in looks and f"{item['task']}/{item['skill']}" in before:
                from friday_agent import selective_review

                key = f"{item['task']}/{item['skill']}"
                cited = learning_cycle.local_skills({run: told for run, told in traces.items() if run in looks[key]["cited"]})
                decisions[key] = selective_review.given_again(before[key], decisions[key], look=looks[key], session=curation["session"], cited=cited, task=item["task"])
            elif self.evidence_across_tasks:
                # Framework 0.56.0 (:mod:`friday_agent.across_tasks`): what the decision was made on of the other tasks' own skills, so that what
                # one of them shows later can bring it back.
                from friday_agent import across_tasks

                decisions[f"{item['task']}/{item['skill']}"][across_tasks.FIELD] = across_tasks.horizon(list(listed.values()), item["task"])
        path = self.library / "considered.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(decisions, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
