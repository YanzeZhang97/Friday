"""What the host does in a cycle of the fifth version of the harness (framework 0.43.0): the steps and the book-keeping behind :mod:`friday_agent.cycle_five`.

A mixin of :class:`friday_agent.cycle_core.Core`. Every method here is reached only in a cycle registered with
``cycle_harness: 5``; a cycle of an earlier version never calls one. Nothing here opens a model session or runs an
episode: a step that needs one is told by :meth:`five_step`, and the operator makes it after a notice.

- **The ordinary start** (:meth:`ordinary_plan`, :meth:`judge_ordinary`): one registered development start the host
  drew, run by the program as soon as it is frozen, and read by the signs of a counterexample.
- **A counterexample found late** (:meth:`judge_late`, :meth:`five_tests`, :meth:`late_tested`): every start of a
  Curator's check is told as the original program's failure, the candidate's alone, undetermined or none; the first
  goes to the Actor of the task, and both versions come back to the Curator side by side.
- **A paired test** (:meth:`pair_open`, :meth:`pair_looks_take`, :meth:`pair_prepare`, :meth:`pair_take`,
  :meth:`pair_freeze`): the scenes, the attempts, what the session says of each look, the frozen pair or ``unanswered``.
- **Two runs from the same scene** (:meth:`comparison_take`, :meth:`comparable`): read by rule, and given to the Actor
  only at equal quality.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Mapping, Sequence
from typing import Any

from friday_agent import cycle_five, development, learning_cycle, library


class FiveCore:
    """The fifth version's part of a cycle's host (see the module's text). Mixed into ``Core``."""

    @property
    def fifth(self) -> bool:
        """Whether the cycle is registered with the fifth version of the cycle's harness (framework 0.43.0, ``cycle_harness: 5``). It builds on the fourth."""
        return int(self.reg().get("cycle_harness", 1)) >= 5

    def five_book(self, state: dict[str, Any]) -> dict[str, Any]:
        """The book of the fifth version in the state of a cycle, beside the fourth's: the ordinary start, the late counterexamples, the pairs, the request and the comparisons."""
        book = self.pilot_book(state)
        book.setdefault("late", {"revisions": 0, "corrected": False, "judged": [], "found": [], "pending": [], "retest": None})
        for key in ("ordinary", "request"):
            book.setdefault(key, None)
        for key in ("pairs", "comparisons", "attribution"):
            book.setdefault(key, [])
        return book

    def five_terms(self) -> dict[str, Any]:
        """The limits of the fifth version as registered, with the user's numbers where the registration names none."""
        registered = self.reg()
        told, asked = registered.get("pilot") or {}, registered.get("scene_requests") or {}
        return {
            "late_revisions": int((told.get("late") or {}).get("revisions", cycle_five.LATE_REVISIONS)), "requests": int((told.get("curator") or {}).get("requests", cycle_five.REQUESTS)),
            "ordinary_start": (told.get("ordinary") or {}).get("start"), "pair_retries": int(asked.get("pair_retries", cycle_five.PAIR_RETRIES)),
            "ladder": {key: list(asked[key]) for key in ("near_m", "apart_m", "between") if key in asked},
        }

    def signs_of(self, state: Mapping[str, Any], run: str) -> list[str]:
        """The signs of a counterexample one valid run on record shows, by the rule every development run is read by."""
        told = self.traces(state, [run])[run]
        answers = ((state.get("quality") or {}).get("answers") or {}).get(run) or {}
        return learning_cycle.counterexample_signs(completed=told["completed"], contradicted=told["contradicted"], answers=list(answers.values()))

    def run_told(self, state: Mapping[str, Any], run: str) -> dict[str, Any]:
        """What a rule of the fifth version reads of one valid run: where it began, what the evaluator answered, the skills it executed in order, and its control steps."""
        from friday_agent import cycle_three
        from friday_agent.rows import read_rows

        info = state["runs"][run]
        steps = cycle_three.timeline(read_rows(self.public / run, "record"))
        executed = [str(step.get("skill")) for step in steps if step.get("skill")]
        answers = ((state.get("quality") or {}).get("answers") or {}).get(run) or {}
        return {"run": run, "task": info["task"], "cases": info["cases"], "case": info["case"], "program": info["session"], "library": info["package"], "completed": self.completed(run),
                "quality": {str(key): value for key, value in answers.items()}, "executed": executed, "control_steps": cycle_three.last_step(read_rows(self.public / run, "record"))}

    # ------------------------------------------------------------------------------- the ordinary development start
    def ordinary_plan(self, state: dict[str, Any]) -> None:
        """When a first program is frozen: the run of it from the ordinary start the host drew is due (once)."""
        book, start = self.five_book(state), self.five_terms()["ordinary_start"]
        if start is None or book["ordinary"] is not None or state.get("part") is None:
            return
        listed = self.reg()["cases"][self.task]
        if start not in listed or start == self.pilot_terms()["start"]:
            raise self._refused(f"the ordinary start `{start}` is a registered development start of the task other than the start of the first program")
        name = f"{self.tag}-{start}-{state['part']}"
        book["ordinary"] = {"start": start, "planned": name, "program": state["part"], "library": state["published"], "judged": False}
        state["to_run"] = [*(state.get("to_run") or []), self.run_item(state, name, task=self.task, session=state["part"], cases=listed[start]["cases"], case=start, kind="ordinary", handed_case=None)]
        self.log().add("ordinary_start_planned", chosen_by="rule", evidence=[], start=start, run=name, part=state["part"], library=state["published"], drawn=(self.reg().get("pilot") or {}).get("ordinary"),
                       what="one development start the host drew before anything ran, beside the cases the Proposer chooses: the frozen program runs from it once")

    def judge_ordinary(self, state: dict[str, Any]) -> None:
        """Read the run from the ordinary start by the signs of a counterexample (once): a sign goes to the Actor like any counterexample, and the record says that no question is behind it."""
        book = self.five_book(state)
        ordinary = book["ordinary"]
        if not ordinary or ordinary.get("judged"):
            return
        runs = [run for run, info in state["runs"].items() if info["kind"] == "ordinary" and info["session"] == ordinary["program"]]
        if not runs:
            return
        ordinary["judged"] = True
        valid = [run for run in runs if state["runs"][run]["valid"]]
        if not valid:
            ordinary["not_valid"] = True
            self.log().add("ordinary_handled", chosen_by="rule", evidence=runs, start=ordinary["start"], valid=False, what="the run from the ordinary start was not valid after its repeat: nothing of it is read")
            return
        run = valid[-1]
        signs = self.signs_of(state, run)
        ordinary.update(run=run, signs=signs)
        if signs:
            self.log().add("counterexample", chosen_by="rule", evidence=[run], proposer=None, signs=signs, in_the_trials={}, in_the_runs_the_actor_was_not_given={run: signs}, part=state["part"], library=state["published"],
                           what="the sign is in the run from the ordinary development start the host drew: no question of the Proposer is behind it")
            state["unseen"] = [*[name for name in state.get("unseen") or () if name != run], run]
        else:
            state.setdefault("handled", []).append(run)
            self.log().add("ordinary_handled", chosen_by="rule", evidence=[run], start=ordinary["start"], valid=True, part=state["part"], library=state["published"],
                           what="from the ordinary start the frozen program completed the task, every step ended as its skill predicts, and no principle was answered `violated`")

    # ------------------------------------------------------------------------------- a counterexample found late
    @staticmethod
    def _side(run: Mapping[str, Any] | None) -> dict[str, Any] | None:
        if run is None:
            return None
        valid = run.get("valid") is not False and not run.get("not_run")
        signs = learning_cycle.counterexample_signs(completed=bool(run.get("completed")), contradicted=bool(run.get("contradicted")), answers=list((run.get("quality") or {}).values())) if valid else []
        return {"run": run.get("name"), "valid": valid, "signs": signs}

    def judge_late(self, state: dict[str, Any]) -> None:
        """Read every start of the Curator's checks whose runs are in, by the fixed rule (:func:`friday_agent.cycle_five.attribution`); done once for a start of a check.

        A sign in a run of the program of a task as it was frozen is that program's, whatever the copy did: it is
        put on record with the program and the library that ran, and, for the task this cycle learns, left for the
        Actor while a revision of this kind is left. A sign in the copy alone is the candidate's, and nothing is
        opened here: the Curator's outcome and its one repair deal with it. Where one side has no valid run the
        case is ``undetermined`` and nothing is opened.
        """
        book = self.five_book(state)
        curation = state.get("curation") or {}
        if not book["first"]["frozen"] or not curation:
            return
        late, terms = book["late"], self.five_terms()
        pending: list[str] = []
        for check, result in sorted((curation.get("results") or {}).items()):
            if result.get("status") != "run":
                continue
            sides: dict[tuple[str, str], dict[str, Any]] = {}
            for run in result.get("runs") or ():
                if run.get("version") in ("candidate", "published") and (run.get("name") or run.get("not_run")):
                    # A run that was made again replaces the one that was not valid.
                    sides.setdefault((run["task"], run["case"]), {})[run["version"]] = run
            rows = []
            for (task, case), side in sorted(sides.items()):
                key = f"{check}|{task}|{case}"
                if key in late["judged"]:
                    continue
                late["judged"].append(key)
                original, copy = self._side(side.get("published")), self._side(side.get("candidate"))
                what = cycle_five.attribution(original, copy)
                row = {"check": check, "route": result.get("route"), "task": task, "start": case, "original": original, "copy": copy, "attribution": what}
                book["attribution"].append(row)
                rows.append(row)
                if what != cycle_five.ATTRIBUTIONS[0]:
                    continue
                name = original["run"]
                info = state["runs"][name]
                entry = {"run": name, "task": task, "start": case, "cases": info["cases"], "program": info["session"], "library": info["package"], "signs": original["signs"], "check": check, "route": result.get("route"),
                         "copy": copy, "revision": None, "why": None, "sides": []}
                own = task == self.task and info["session"] == state["part"] and info["package"] == self.published_label(state)
                if task != self.task:
                    # Framework 0.43.1 (the user, 2026-12-05, PROJECT.md D111): "record it as pending repair against the exact program,
                    # library version and development start that produced it. ... Defer reopening the earlier task's Actor to a
                    # separate decision." Nothing is opened here; the Curator of this cycle is given the evidence.
                    # The program of an earlier task runs here with the library as it is published now, under a session of its own
                    # that holds the earlier task's files unchanged: the record names both, and the bundle that was frozen for the run.
                    ran_as = self.handover(info["session"])
                    entry.update(repair=cycle_five.REPAIR_PENDING, part=ran_as.get("parent_session") or info["session"], bundle=self.bundle_of(name), library_sha256=library.snapshot_sha256(self.package_dir(info["package"])),
                                 library_version=state["published"] if info["package"] == self.published_label(state) else None, cycle=self.tag, accounted=None)
                    entry["why"] = ("The program is that of an earlier task, not of the task this cycle learns: the failure is on record as a repair that is pending, against that program, that version of the library and that start, "
                                    "and no session of that task's Actor is opened in this cycle.")
                    self.log().add("repair_pending", chosen_by="rule", evidence=[name], task=task, start=case, cases=info["cases"], program=entry["part"], ran_as_session=info["session"], bundle=entry["bundle"], library=info["package"],
                                   library_version=entry["library_version"], library_sha256=entry["library_sha256"], signs=original["signs"], found_by={"check": check, "route": result.get("route"), "cycle": self.tag},
                                   what="a counterexample to the program of an earlier task as it was frozen: on record against the program, the version of the library and the development start that produced it; "
                                        "no session of that task's Actor is opened in this cycle, and whether one is opened is decided apart")
                elif not own:
                    entry["why"] = ("The program is of another version than the one that runs now: the counterexample is on record for that version, "
                                    "and no session of the Actor is opened on it in this cycle.")
                elif terms["late_revisions"] - int(late["revisions"]) <= 0:
                    entry["why"] = "No revision of the program after a late counterexample is left in this cycle: the counterexample stays on record as it is."
                else:
                    pending.append(name)
                late["found"].append(entry)
                self.log().add("late_counterexample", chosen_by="rule", evidence=[name], check=check, route=result.get("route"), task=task, start=case, program=info["session"], library=info["package"], signs=original["signs"],
                               the_copy=copy, goes_to_the_actor=name in pending, why_not=entry["why"],
                               what="a run of a check that ran the program of the task as it was frozen, with the library it was frozen with, shows a sign: the counterexample is the program's own")
            if rows:
                self.log().add("attribution_recorded", chosen_by="rule", evidence=sorted({side["run"] for row in rows for side in (row["original"], row["copy"]) if side and side.get("run")}), check=check,
                               starts=[{key: row[key] for key in ("task", "start", "attribution")} for row in rows], rule="friday_agent.cycle_five.attribution")
        if pending:
            late["pending"] = sorted({*late["pending"], *pending})
            state["unseen"] = sorted({*(state.get("unseen") or ()), *pending})

    def part_runs(self, state: Mapping[str, Any], part: str) -> list[dict[str, Any]]:
        """The valid runs on record of one version of the program of the learning task with the published library, oldest first, each with its start and its signs."""
        label = self.published_label(state)
        found = []
        for run, info in state["runs"].items():
            if info["task"] == self.task and info["valid"] and info["session"] == part and info["package"] == label:
                found.append({"run": run, "handed": info.get("handed_case") or info["case"], "cases": info["cases"], "case": info["case"], "signs": self.signs_of(state, run)})
        return found

    def five_handed(self, state: Mapping[str, Any], handed_runs: Sequence[str], *, every_start: bool) -> list[str]:
        """The runs a revision of the fifth version is handed: one for each start, the newest; with ``every_start`` every start the program that runs has a valid run from.

        Two runs of one program from one start would be handed under one name; the newest stands for the start.
        """
        wanted = list(handed_runs) + ([item["run"] for item in self.part_runs(state, state["part"])] if every_start else [])
        order = list(state["runs"])
        newest: dict[tuple[str, str, str], str] = {}
        for run in sorted(set(wanted), key=order.index):
            info = state["runs"][run]
            newest[(info["session"], info["cases"], info["case"])] = run
        return sorted(newest.values(), key=order.index)

    def five_tests(self, state: Mapping[str, Any], opened: Mapping[str, Any], tests: Sequence[tuple[str, str, str]], *, parent: str) -> list[tuple[str, str, str]]:
        """The starts a revision is run from in a cycle of the fifth version: what the fourth names, and every start of a run the session was handed; for a revision after a late counterexample or on a comparison, every start the version it revises has a valid run from.

        "Preserve the original result and retest the revision on the failing start and previously successful starts."
        """
        told = list(tests)
        have = {(cases, case) for _handed, cases, case in told}
        runs = [item for item in self.part_runs(state, parent) if item["run"] in opened["handed_runs"] or opened.get("five") in ("late", "comparison")]
        for item in cycle_five.retest_of(runs):
            if (item["cases"], item["case"]) not in have:
                have.add((item["cases"], item["case"]))
                told.append((item["handed"], item["cases"], item["case"]))
        return told

    def late_revised(self, state: dict[str, Any], *, session: str | None, why: str | None, label: str | None = None, parent: str | None = None, tests: Sequence[tuple[str, str, str]] = ()) -> None:
        """Put on record what the Actor did with the late counterexamples it was handed: a revision (with the starts it is run from), or the program left as it is."""
        late = self.five_book(state)["late"]
        for entry in late["found"]:
            if entry["run"] in late["pending"]:
                entry["revision"] = {"session": session, "library": label, "kept": session is not None, "why": why}
        late["pending"] = []
        late["retest"] = None if session is None else {"session": session, "parent": parent, "tests": [list(test) for test in tests], "read": False}

    def five_revised(self, state: dict[str, Any], session: str, opened: Mapping[str, Any], *, parent: str, tests: Sequence[tuple[str, str, str]]) -> None:
        """Put on record what kind of revision the fifth version has taken, before any run of it: one after a late counterexample, or one on two runs from the same scene."""
        book = self.five_book(state)
        if book["late"]["pending"]:
            self.late_revised(state, session=session, why=None, label=opened["package"], parent=parent, tests=tests)
        for entry in book["comparisons"]:
            if entry.get("kept") is None and (entry.get("given") == opened["session"] or parent in (entry.get("revision") or ())):
                entry["revision"] = [*(entry.get("revision") or []), session]

    def five_left_as_is(self, state: dict[str, Any], session: str, *, why: str) -> None:
        """Put on record that a session of the fifth version left the program as it is: of a late counterexample, and of two runs from the same scene."""
        book = self.five_book(state)
        if book["late"]["pending"]:
            self.late_revised(state, session=None, why=why)
        for entry in book["comparisons"]:
            if entry.get("given") == session and entry.get("kept") is None and not entry.get("revision"):
                entry["kept"], entry["why"] = "unchanged", why

    def late_tested(self, state: dict[str, Any]) -> None:
        """When the runs that test a revision after a late counterexample are in: both versions side by side, for the Curator (once)."""
        late = self.five_book(state)["late"]
        retest = late.get("retest")
        if not retest or retest.get("read") or state.get("to_run"):
            return
        answers = (state.get("quality") or {}).get("answers") or {}

        def told(run: str | None) -> dict[str, Any] | None:
            return None if run is None else {"run": run, "completed": self.completed(run), "quality": {str(key): value for key, value in (answers.get(run) or {}).items()}, "signs": self.signs_of(state, run)}

        def newest(session: str, cases: str, case: str) -> str | None:
            found = [run for run, info in state["runs"].items() if info["valid"] and (info["session"], info["cases"], info["case"]) == (session, cases, case)]
            return found[-1] if found else None

        sides = []
        for handed, cases, case in retest["tests"]:
            before, after = told(newest(retest["parent"], cases, case)), told(newest(retest["session"], cases, case))
            if after is None:
                return      # a run of the revision is still to come
            sides.append({"start": handed, "failed_before": bool(before and before["signs"]), "before": before, "after": after})
        sides.sort(key=lambda side: (not side["failed_before"], side["start"]))      # the failing start first, then the starts the version before had completed
        retest["read"] = True
        still = [side["start"] for side in sides if side["after"]["signs"]]
        lost = [side["start"] for side in sides if side["after"]["signs"] and not side["failed_before"]]
        for entry in late["found"]:
            if (entry.get("revision") or {}).get("session") == retest["session"]:
                entry["sides"] = sides
                entry["revision"]["why"] = ("The revision shows no sign from any of these starts." if not still else
                                            f"The revision still shows a sign from: {', '.join(still)}." + (f" Of these the version before it had completed: {', '.join(lost)}." if lost else ""))
        self.log().add("late_revision_tested", chosen_by="rule", evidence=[side["after"]["run"] for side in sides], revision=retest["session"], parent=retest["parent"], library=state["published"],
                       starts=[{"start": side["start"], "failed_before": side["failed_before"], "before": (side["before"] or {}).get("run"), "signs_before": (side["before"] or {}).get("signs"), "after": side["after"]["run"], "signs_after": side["after"]["signs"]} for side in sides],
                       still_shows_a_sign_from=still, lost_a_start_the_version_before_completed=lost,
                       what="the revision of the program after a late counterexample was run from the failing start and from every start the version before it had a valid run from; both versions stay on record")

    def late_texts(self, state: Mapping[str, Any], returned: Sequence[str] = ()) -> dict[str, str]:
        """What a session of the Curator that is returned results is given of the fixed rule's reading: ``attribution`` and ``original_program``; and, when the answer to its request comes back, ``request`` (framework 0.43.1)."""
        book = (state.get("pilot") or {})
        found = [{**entry, "library": entry["library"]} for entry in (book.get("late") or {}).get("found") or ()]
        told = {"attribution": cycle_five.attribution_text(book.get("attribution") or ()), "original_program": cycle_five.original_text(found)}
        asked = (book.get("request") or {}).get("check")
        if asked is not None and asked in returned:
            told["request"] = cycle_five.request_trace_text(self.request_trace(state, asked))
        return told

    def bundle_of(self, run: str) -> str | None:
        """The digest of the frozen bundle a run on record ran, from the host's summary of the run."""
        path = self.host / run / "summary.json"
        return json.loads(path.read_text(encoding="utf-8")).get("bundle_hash") if path.is_file() else None

    def pending_repairs(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The counterexamples to the program of an earlier task that are on record in this cycle as repairs that are pending (framework 0.43.1)."""
        return [entry for entry in ((state.get("pilot") or {}).get("late") or {}).get("found") or () if entry.get("repair") == cycle_five.REPAIR_PENDING]

    def repairs_accounted(self, state: dict[str, Any], session: str, handed: Mapping[str, Any]) -> None:
        """Put on record what a hand-over of the Curator says of each repair that is pending: how the failure bears on what an entry is said to hold for (framework 0.43.1)."""
        said = {(str(item.get("task")), str(item.get("start"))): str(item.get("account")) for item in handed.get("pending_repairs") or () if isinstance(item, Mapping)}
        for entry in self.pending_repairs(state):
            account = said.get((str(entry["task"]), str(entry["start"])))
            if account is not None:
                entry["accounted"] = {"session": session, "account": account}
                self.log().add("repair_accounted", chosen_by=f"curator:{session}", evidence=[entry["run"]], task=entry["task"], start=entry["start"], program=entry.get("part") or entry["program"], library=entry["library"], account=account,
                               what="how the Curator of this cycle takes the failure of an earlier task's program into account in what it says an entry holds for; the repair itself stays pending")

    def request_trace(self, state: Mapping[str, Any], check: str) -> dict[str, Any]:
        """What ``verification/request.md`` tells of the Curator's request: the question, how the Proposer answered, the scenes, and each run with the program and the library behind it (framework 0.43.1; CPU)."""
        book, curation = state.get("pilot") or {}, state["curation"]
        request, result = book["request"], curation["results"][check]
        proposal = (curation.get("proposals") or {}).get(check) or {}
        pair = next((item for item in reversed(book.get("pairs") or ()) if item.get("for_check") == check), None)
        adapted = set((curation.get("adapted") or {}).values())
        cases = {(row["task"], row["start"]): row["attribution"] for row in book.get("attribution") or () if row["check"] == check}
        runs = []
        for run in result.get("runs") or ():
            name = run.get("name")
            kind = (state["trials"].get(run.get("case")) or {}).get("kind")
            if run.get("not_run") or run.get("valid") is False or name not in state["runs"]:
                runs.append({"scene": run.get("case"), "kind": kind, "version": run.get("version"), "run": name, "valid": False,
                             "program": "the copy adapted to your candidate, or the program with your candidate" if run.get("version") == "candidate" else "the program of the task"})
                continue
            info = state["runs"][name]
            side = self._side(run)
            program = ("the copy of the task's program adapted to your candidate" if info["session"] in adapted else "the program of the task, with your candidate") if run.get("version") == "candidate" else "the program of the task as it was frozen"
            runs.append({"scene": run["case"], "kind": kind, "program": program, "session": info["session"], "library": info["package"], "version": "your candidate" if run.get("version") == "candidate" else "the published version",
                         "bundle": self.bundle_of(name), "run": name, "valid": True, "completed": run.get("completed"), "quality": dict(run.get("quality") or {}), "signs": side["signs"], "attribution": cases.get((run["task"], run["case"]))})
        order = {"case": 0, "control": 1}
        runs.sort(key=lambda item: (order.get(item.get("kind"), 2), str(item.get("scene")), item.get("version") != "the published version"))
        told: dict[str, Any] = {
            "check": check, "about": request["about"], "question": request["question"], "explanations": list(result.get("explanations") or ()), "would_change": request["would_change"], "made_at": request.get("made_at"),
            "answer": {"session": result.get("answered_by") or (pair or {}).get("proposer"), "means": proposal.get("means") or proposal.get("decision"), "decision": proposal.get("decision"), "state": result.get("status"), "why_not": result.get("why_not")},
            "pair": None, "trials": None, "record": result.get("answer") if result.get("status") == "answered_from_the_records" else None, "runs": runs,
        }
        if pair is not None:
            frozen = pair.get("frozen") or {}
            scenes = {}
            for name, scene in pair["scenes"].items():
                how = f"the development start `{scene['start']}` as it is" if scene["native"] else (
                    f"made from a copy of the development start `{scene['start']}`: the host moved `{(scene.get('placement') or {}).get('place')}` and nothing else, as asked: {json.dumps(scene.get('placement'), ensure_ascii=False)}")
                establishes = (scene.get("observed") or {}).get("establishes") or ("-" if scene.get("qualified") is None else "yes" if scene["qualified"] else "no")
                scenes[name] = {"kind": scene["kind"], "how": how, "start": scene["start"], "handed_as": (frozen.get("trials") or {}).get(name), "condition": scene["condition"], "saw": scene.get("shows"), "establishes": establishes}
            told["pair"] = {"status": pair["status"], "native": list(pair["native"]), "constructed": pair["constructed"], "differs": pair["differs"], "why": pair["why"],
                            "supports": pair["supports"], "frozen": {"program": frozen["program"], "library": frozen["library"]} if frozen else None, "why_not": pair.get("unanswered"), "scenes": scenes}
        elif result.get("trials"):
            told["trials"] = [{"name": trial.get("name"), "kind": trial.get("kind"), "scene": trial.get("words")} for trial in result["trials"]]
        return told

    # ------------------------------------------------------------------------------- the step the fifth version's own rule decides
    def five_step(self, state: Mapping[str, Any]) -> dict[str, Any] | None:
        """The step a cycle of the fifth version takes where its own rule decides; None where the rule of the fourth does.

        A pair that waits for a look or for what its session says of the looks; then the Actor, for a counterexample
        found late, before the results of the checks go back to the Curator.
        """
        book = (state.get("pilot") or {})
        refused = state.get("last_refused") or {}
        pair = next((item for item in book.get("pairs") or () if item["status"] in cycle_five.PAIR_STATES[:2]), None)
        if pair is not None and not state.get("open_session"):
            if pair["status"] == cycle_five.PAIR_STATES[0]:
                return {"step": "pair_looks", "pair": pair["id"], "looks": [{"trial": name, "cases": scene["cases"], "case": scene["case"], "plan": self.reg()["learning_task"]["plan"]} for name, scene in sorted(pair["scenes"].items()) if scene.get("constructed") and scene.get("set_up") and not scene.get("look")],
                        "why": "a scene of a pair was made by a placement: the look at it is taken before its session says whether it shows its condition (a reset of the simulator and nothing else)"}
            return {"step": "session", "role": "proposer", "trigger": cycle_five.QUALIFICATION_TRIGGER, "records": [], "pair": pair["id"], **({"corrects": refused["session"]} if refused.get("role") == "proposer" and refused.get("pair") == pair["id"] else {})}
        late = book.get("late") or {}
        if late.get("pending") and state.get("unseen") and not state.get("open_session"):
            correcting = refused.get("role") == "actor" and not late.get("corrected")
            if self.five_terms()["late_revisions"] - int(late.get("revisions", 0)) + (1 if correcting else 0) > 0:
                return {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": list(state["unseen"]), "phase": "late", **({"corrects": refused["session"]} if correcting else {})}
        return None

    def five_after_runs(self, state: dict[str, Any]) -> None:
        """What the fifth version reads when no run is due any more (CPU)."""
        self.judge_ordinary(state)
        self.judge_late(state)
        self.pairs_read(state)
        self.late_tested(state)

    def _refused(self, text: str) -> Exception:
        from friday_agent.cycle_core import Refused

        return Refused(text)

    # ------------------------------------------------------------------------------- scenes asked for by a relation
    def realise_relational(self, trials: Sequence[Mapping[str, Any]], *, label: str, purpose: str) -> dict[str, dict[str, Any]]:
        """Set up the scene of each trial that asks for relations in the host's simulator (CPU): what the host can stand behind, and one sentence where it cannot.

        The record of what was tried, with the places and the reasons, is written to the cycle's directory and stays
        on the host. What a role is told of a scene that does not stand is :func:`friday_agent.cycle_five.coarse_refusal`.
        """
        import numpy as np

        from friday_agent.cycle_core import _sha

        if self.world is None:
            raise self._refused("no adapter of the host's simulator was given: the scene of a trial cannot be stood behind")
        world = self.world(self.reg())
        found: dict[str, dict[str, Any]] = {}
        host_only: dict[str, Any] = {}
        self.scenes.mkdir(exist_ok=True)
        for trial in trials:
            if "case" in trial:
                found[trial["name"]] = {"trial": trial, "refusals": [], "scene": None}
                continue
            realised = cycle_five.realise_relational(world, trial, ladder=self.five_terms()["ladder"])
            told = {"trial": trial, "refusals": realised["refusals"], "scene": None}
            if not realised["refusals"] and trial.get("placements"):
                path = self.scenes / f"{label}-{trial['name']}.npy"
                np.save(path, np.stack([world.state()]), allow_pickle=False)
                os.chmod(path, 0o600)
                told["scene"] = {"file": str(path), "sha256": _sha(path)}
            found[trial["name"]] = told
            host_only[trial["name"]] = {"trial": trial, "placed": realised["placed"], "facts": realised["facts"], "operations_of_the_simulator": realised["operations"], "tried": realised["tried"], "told_to_the_role": realised["refusals"], "scene": told["scene"]}
        (self.cycle / "feasibility").mkdir(exist_ok=True)
        (self.cycle / "feasibility" / f"{label}.json").write_text(json.dumps({"purpose": purpose, "host_only": "the places the host tried and why a scene did not stand are told to no role", "trials": host_only}, indent=1), encoding="utf-8")
        return found

    # ------------------------------------------------------------------------------- a paired test
    def pair_of(self, state: Mapping[str, Any], pair_id: str) -> dict[str, Any]:
        return next(item for item in (state.get("pilot") or {}).get("pairs") or () if item["id"] == pair_id)

    def pair_open(self, state: dict[str, Any], session: str, handed: Mapping[str, Any], *, for_check: str | None) -> dict[str, Any]:
        """Take the pair of a proposal of a paired test (CPU): which scene is native, what differs and what each has to show are on record before anything is set up; a second scene is set up once.

        Looking at the starts used no placement. Making the second scene is that scene's first set-up, whichever of
        the two it is, so the one further attempt of the pair is whole after it.
        """
        book, terms = self.five_book(state), self.five_terms()
        told, by_name = handed["pair"], {trial["name"]: trial for trial in handed["trials"]}
        constructed = told["scenes"].get("constructed")
        natives = [name for name in by_name if name != constructed]
        pair_id = f"pair-{session}"
        scenes: dict[str, Any] = {}
        for name, trial in by_name.items():
            scenes[name] = {"kind": trial["kind"], "start": trial["start"], "native": name in natives, "constructed": name == constructed, "condition": told["condition"][name],
                            # Framework 0.43.1: no scene qualifies before its session has said what the look at it shows (0.43.0 began a native scene as qualifying).
                            "set_up": name in natives, "look": self.reg()["starts"]["development"][trial["start"]]["look"] if name in natives else None, "qualified": None,
                            "placement": None if name in natives else dict(trial["placements"][0]), "cases": None, "case": None, "scene": None}
        pair = {"id": pair_id, "proposer": session, "for_check": for_check, "question": handed["question"], "scenes": scenes, "native": natives, "constructed": constructed,
                "differs": told["differs"], "why": told["why"], "supports": told["supports"], "attempts": [], "retries_left": terms["pair_retries"], "status": None, "frozen": None, "sessions": []}
        book["pairs"].append(pair)
        self.log().add("pair_recorded", chosen_by=f"proposer:{session}", evidence=list(handed.get("evidence") or ()), pair=pair_id, for_check=for_check, question=handed["question"],
                       native=natives, constructed=constructed, kinds={name: scene["kind"] for name, scene in scenes.items()}, starts={name: scene["start"] for name, scene in scenes.items()},
                       differs=told["differs"], why=told["why"], supports=told["supports"], condition=dict(told["condition"]), further_placement_attempts=pair["retries_left"],
                       **({"observed": {name: dict(said) for name, said in told["observed"].items()}} if constructed is None else {}),
                       what="which scene is native, what differs, why the pair answers the question and what it can support, on record before anything is set up; looking at the starts used no placement"
                            + ("; a scene that is made differs from its start by one thing the host moves, and the move may change several relations of place or of visibility" if constructed is not None else
                               "; with two development starts as they are, what the session saw in the look at each and whether that establishes the condition"))
        if constructed is None:
            # Framework 0.43.1 (the user, 2026-12-05, PROJECT.md D111): "have it record, in the original proposal, what it actually
            # observed in each reset view and whether that observation establishes the intended condition. It should be able to
            # say that the view is inconclusive. Freeze the pair only when both scenes qualify under the agreed rules." Both
            # scenes are native: their looks were in the session's hands, and its proposal says what it saw in each. 0.43.0 took
            # both scenes as qualifying because they were proposed.
            pair["status"] = cycle_five.PAIR_STATES[1]
            for name, said in told["observed"].items():
                scenes[name]["observed"] = {"saw": said["saw"], "establishes": said["establishes"]}
            self.pair_settle(state, pair, scenes=cycle_five.native_scenes(told["observed"]), retry=None, session=session, said_in="its proposal: both scenes are development starts as they are, and it says what it saw in the look at each")
        else:
            self.pair_attempt(state, pair, placement=scenes[constructed]["placement"], what="the first set-up of the scene", reason=None)
        return pair

    def pair_attempt(self, state: dict[str, Any], pair: dict[str, Any], *, placement: Mapping[str, Any], what: str, reason: str | None) -> None:
        """One placement attempt for the constructed scene of a pair (CPU): set up in the host's simulator, registered as a case of its own when it stands, and put on record either way."""
        name = pair["constructed"]
        scene = pair["scenes"][name]
        number = len(pair["attempts"]) + 1
        label = f"{self.tag}-{pair['proposer']}-a{number}"
        trial = {"name": name, "start": scene["start"], "placements": [dict(placement)], "kind": scene["kind"]}
        realised = self.realise_relational([trial], label=label, purpose=f"{pair['id']}, attempt {number}: {what}")[name]
        stands = not realised["refusals"]
        scene.update(placement=dict(placement), set_up=stands, look=None, qualified=None, cases=label if stands else None, case=name if stands else None, scene=realised["scene"])
        if stands:
            native_seed = self.reg()["starts"]["development"][scene["start"]]["native_seed"]
            self.register_cases(label, {name: {"variation": cycle_five.scene_words(trial), "intent": f"a scene of {pair['id']} of the learning cycle {self.tag}, attempt {number}", "scene": realised["scene"]["file"]}},
                                {name: {"situation": name, "seed": native_seed, "group": "development"}}, f"the learning cycle {self.tag}: a scene of {pair['id']}, set up by the host from a relation ({self.cycle.name}/feasibility/{label}.json)")
        pair["attempts"].append({"n": number, "trial": name, "what": what, "placement": dict(placement), "reason": reason, "result": "set_up" if stands else "the_host_could_not_set_it_up", "label": label, "at": time.time()})
        pair["status"] = cycle_five.PAIR_STATES[0] if stands else cycle_five.PAIR_STATES[1]
        self.log().add("pair_attempt", chosen_by="host", evidence=[], pair=pair["id"], n=number, trial=name, what=what, placement=dict(placement), reason=reason, result=pair["attempts"][-1]["result"],
                       further_placement_attempts_left=pair["retries_left"], told_to_the_role=realised["refusals"], host_record=f"{self.cycle.name}/feasibility/{label}.json")

    def pair_looks_take(self, pair_id: str, *given: Any) -> dict[str, Any]:
        """Enter the look at each scene of a pair that the host made by a placement (CPU): the public record of a reset of that scene and of nothing else.

        ``given``: a mapping from the name of a trial to the public record of the look at its scene, or texts ``TRIAL:RECORD`` (the driver's command line)."""
        looks: dict[str, str] = {}
        for item in given:
            looks.update(item if isinstance(item, Mapping) else dict([str(item).split(":", 1)]))
        state = self.load()
        pair = self.pair_of(state, pair_id)
        if pair["status"] != cycle_five.PAIR_STATES[0]:
            raise self._refused(f"{pair_id} does not wait for a look: it is `{pair['status']}`")
        for name, record in looks.items():
            scene = pair["scenes"].get(name)
            if scene is None or not scene.get("constructed") or not scene.get("set_up"):
                raise self._refused(f"`{name}` is no scene of {pair_id} that the host made by a placement and set up")
            if not (self.public / record / "record.jsonl").is_file():
                raise self._refused(f"the public record `{record}` of the look at `{name}` is not on record")
            scene["look"] = record
        waiting = [name for name, scene in pair["scenes"].items() if scene.get("constructed") and scene.get("set_up") and not scene.get("look")]
        if not waiting:
            pair["status"] = cycle_five.PAIR_STATES[1]
        self.log().add("pair_looks_taken", chosen_by="host", evidence=sorted(looks.values()), pair=pair_id, looks=dict(looks), still_waiting=waiting, what="a reset of the scene and nothing else; no program of a role ran")
        self.save(state)
        return {"pair": pair_id, "status": pair["status"], "waiting": waiting}

    def pair_prepare(self, session: str, step: Mapping[str, Any], corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of the session that says of each scene of its pair whether it shows its condition (CPU)."""
        from friday_agent.transfer_round import write_observation

        state, registered = self.load(), self.reg()
        pair = self.pair_of(state, step["pair"])
        places = self.where()
        workspace, session_dir = development._workspace(places, session), development._session_dir(places, session)
        workspace.mkdir(parents=True, exist_ok=False, mode=0o700)
        (workspace / "out").mkdir(mode=0o700)
        (workspace / "pair").mkdir()
        proposal = json.loads((self.cycle / "proposals" / f"{pair['proposer']}.json").read_text(encoding="utf-8"))
        (workspace / "pair" / "proposal.json").write_text(json.dumps(proposal, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        lines = ["# What the host says of each scene of the pair", ""]
        for name, scene in sorted(pair["scenes"].items()):
            if scene["native"]:
                lines.append(f"- `{name}` ({scene['kind']}): the development start `{scene['start']}` as it is. Its look is `starts/{scene['start']}/`.")
            elif scene["set_up"]:
                # Framework 0.43.1: what the host did is told as it is. One thing was moved; more than one relation may have changed with it.
                lines.append(f"- `{name}` ({scene['kind']}): made from a copy of the development start `{scene['start']}`. The host moved one thing, `{(scene.get('placement') or {}).get('place')}`, by the placement you asked for, and nothing else. "
                             f"The move may have changed several relations of place or of visibility at once. Its look is `pair/{name}/`.")
                write_observation(self.public / scene["look"], workspace / "pair" / name)
            else:
                lines.append(f"- `{name}` ({scene['kind']}): {cycle_five.coarse_refusal(name).split(': ', 1)[1]}.")
        lines += ["", f"Placement attempts made for the scene that is made: {len(pair['attempts'])}. Further attempts left for this pair: {pair['retries_left']}.", ""]
        (workspace / "pair" / "status.md").write_text("\n".join(lines), encoding="utf-8")
        for name, start in registered["starts"]["development"].items():
            write_observation(self.public / start["look"], workspace / "starts" / name)
        text = cycle_five.qualification_text(left=pair["retries_left"], allowance_tokens=registered["allowances_tokens"]["proposer"], operations=self.operations())
        refusals = json.loads((self.cycle / "proposals" / f"{corrects}.refusals.json").read_text(encoding="utf-8")) if corrects else []
        if refusals:
            text = text.rstrip("\n") + "\n\n## What the host refused\n\nWhat you handed over last was refused. The refusals, as texts about your file:\n\n" + "".join(f"- {line}\n" for line in refusals)
        (workspace / "task.md").write_text(text, encoding="utf-8")
        found = learning_cycle.leaks(workspace, [*self.sealed_words(), *self.request_words(but="proposer")])
        if found:
            shutil.rmtree(workspace)
            raise self._refused("the workspace of the Proposer would hold what it may not: " + "; ".join(found))
        told = {"session": session, "role": "proposer", "scope": "the_scenes_of_a_paired_test", "trigger": cycle_five.QUALIFICATION_TRIGGER, "pair": pair["id"], "cycle_harness": 5, "allowance_tokens": registered["allowances_tokens"]["proposer"],
                "retries_left": pair["retries_left"], "scenes": {name: {key: scene[key] for key in ("kind", "start", "native", "set_up", "look")} for name, scene in pair["scenes"].items()}, "refusals_told": list(refusals),
                "session_prompts": {"system": learning_cycle.PROPOSER_SYSTEM, "prompt": learning_cycle.PROMPT}, "framework_version": learning_cycle.FRAMEWORK_VERSION, "workspace": str(workspace), "time": time.time(),
                "files": learning_cycle._close(workspace)}
        learning_cycle._private_json(session_dir / "handover.json", told)
        self.log().add("trigger", chosen_by="rule", evidence=[], role="proposer", trigger=cycle_five.QUALIFICATION_TRIGGER, session=session, corrects=corrects, pair=pair["id"])
        state["sessions"]["proposer"].append(session)
        state["open_session"] = {"role": "proposer", "session": session, "trigger": cycle_five.QUALIFICATION_TRIGGER, "pair": pair["id"], "check": pair["for_check"], "corrects": corrects}
        pair["sessions"].append(session)
        self.save(state)
        return {"session": session, "trigger": cycle_five.QUALIFICATION_TRIGGER, "pair": pair["id"], "files": len(told["files"]), "retries_left": pair["retries_left"]}

    def pair_take(self, session: str) -> dict[str, Any]:
        """Read what a session said of the scenes of its pair (CPU): the pair is frozen, given its one further attempt, or put on record as ``unanswered``."""
        state = self.load()
        opened = state["open_session"]
        if opened["session"] != session or opened.get("trigger") != cycle_five.QUALIFICATION_TRIGGER:
            raise self._refused(f"session {session} is not the open session of a pair")
        pair = self.pair_of(state, opened["pair"])
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), cycle_five.PAIR_FILE)
        refusals = unread or cycle_five.qualification_refusals(handed, trials=sorted(pair["scenes"]), constructed=pair["constructed"], set_up={name: bool(scene["set_up"]) for name, scene in pair["scenes"].items()},
                                                             retries_left=pair["retries_left"], operations=self.operations())
        (self.cycle / "proposals").mkdir(exist_ok=True)
        state["open_session"] = None
        if refusals:
            (self.cycle / "proposals" / f"{session}.refusals.json").write_text(json.dumps(list(refusals), indent=1), encoding="utf-8")
            self.log().add("proposal_refused", chosen_by="host", session=session, refusals=list(refusals), pair=pair["id"])
            if opened.get("corrects"):
                state.pop("last_refused", None)
                self.pair_unanswered(state, pair, why="what its session said of the scenes was refused by the static check, and so was its one correction")
            else:
                state["last_refused"] = {"role": "proposer", "session": session, "pair": pair["id"]}
            self.save(state)
            return {"session": session, "pair": pair["id"], "refusals": refusals, "status": pair["status"]}
        (self.cycle / "proposals" / f"{session}.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
        state.pop("last_refused", None)
        self.pair_settle(state, pair, scenes=handed["scenes"], retry=handed.get("retry"), session=session, said_in=f"session {session}")
        self.save(state)
        return {"session": session, "pair": pair["id"], "refusals": [], "status": pair["status"], "retries_left": pair["retries_left"], "to_run": [run["name"] for run in state.get("to_run") or ()]}

    def pair_settle(self, state: dict[str, Any], pair: dict[str, Any], *, scenes: Mapping[str, Mapping[str, Any]], retry: Mapping[str, Any] | None, session: str, said_in: str) -> None:
        """Apply the fixed rule to what was said of the scenes of a pair (:func:`friday_agent.cycle_five.pair_after`)."""
        for name, said in scenes.items():
            pair["scenes"][name]["qualified"] = bool(said.get("qualifies"))
            pair["scenes"][name]["shows"] = said.get("shows")
        after = cycle_five.pair_after(scenes, retry=retry, retries_left=pair["retries_left"])
        self.log().add("pair_qualified", chosen_by=f"proposer:{session}", evidence=[scene["look"] for scene in pair["scenes"].values() if scene.get("look")], pair=pair["id"], said_in=said_in,
                       scenes={name: {"qualifies": bool(said.get("qualifies")), "shows": said.get("shows"), **({"establishes": said["establishes"]} if said.get("establishes") else {})} for name, said in scenes.items()},
                       retry=None if retry is None else dict(retry), follows=after)
        if after == "frozen":
            self.pair_freeze(state, pair)
        elif after == "retry":
            pair["retries_left"] -= 1
            host_failed = not pair["scenes"][pair["constructed"]]["set_up"]
            self.pair_attempt(state, pair, placement=retry["placement"], reason=str(retry["reason"]),
                              what="the one further attempt of the pair, after the host could not set the scene up" if host_failed else "the one further attempt of the pair, after its session could not find the condition in the look")
        else:
            missing = [name for name, said in scenes.items() if not said.get("qualifies")]
            if pair["constructed"] is None:
                # Framework 0.43.1: two development starts as they are. Nothing was placed, so there is no placement to try again.
                said_of = ", ".join(f"`{name}` (its look was said to be `{scenes[name].get('establishes')}`)" for name in sorted(missing))
                why = f"the looks at the two development starts do not both establish their conditions: {said_of}; both scenes are starts as they are, so nothing was placed and no placement can be tried again"
            else:
                why = f"no pair that shows its conditions was reached within the allowance: {', '.join(sorted(missing))} did not qualify, and " + ("no further attempt was asked for" if pair["retries_left"] > 0 else "no further placement attempt is left")
            self.pair_unanswered(state, pair, why=why)

    def pair_unanswered(self, state: dict[str, Any], pair: dict[str, Any], *, why: str) -> None:
        book = self.five_book(state)
        pair["status"] = cycle_five.PAIR_STATES[3]
        pair["unanswered"] = why       # framework 0.43.1: beside what the proposal said of why the pair answers its question (`why`), which 0.43.0 wrote over
        for_check = pair["for_check"]
        if for_check:
            state["verification"]["to_design"] = [name for name in state["verification"]["to_design"] if name != for_check]
            state["verification"]["unreturned"].append(for_check)
            state["curation"]["results"][for_check].update(status="not_run", why_not="the comparison the Proposer designed is `unanswered`: " + why)
            # Framework 0.43.1: the Proposer's own account goes back to the Curator with it, as its session wrote it (what it saw in each look among it).
            state["curation"]["proposals"][for_check] = json.loads((self.cycle / "proposals" / f"{pair['proposer']}.json").read_text(encoding="utf-8"))
            self.log().add("check_unresolved", chosen_by="rule", check=for_check, why=why)
        else:
            # The question was asked and stays unanswered: it is one of the task's questions, and none of its trials was used.
            state["passes"] += 1
            proposal = json.loads((self.cycle / "proposals" / f"{pair['proposer']}.json").read_text(encoding="utf-8"))
            book["questions"].append({"name": f"q{len(book['questions']) + 1}", "session": pair["proposer"], "question": proposal["question"], "assumption": proposal.get("assumption"), "exercises": list(proposal.get("exercises") or ()),
                                      "predicts": [dict(item) for item in proposal.get("predicts") or ()], "trials": {}, "retest_of": None, "readings": [], "open": False, "pair": pair["id"], "unanswered": why})
            state["judged_pass"] = state["passes"]
            # The proposal was taken, and the development history the Curator is given tells it as such, with why none of its trials ran.
            self.log().add("proposal_accepted", chosen_by=f"proposer:{pair['proposer']}", evidence=list(proposal.get("evidence") or ()), decision="trial", question=proposal["question"], for_check=None,
                           trials={}, kinds={}, from_the_catalog={}, reason="a paired test whose comparison is `unanswered`: " + why)
            self.log().add("trial_refused", chosen_by="host", session=pair["proposer"], trial="-", refusals=["the comparison of this pair is `unanswered`, and neither of its trials was run: " + why])
        self.log().add("pair_unanswered", chosen_by="rule", evidence=[], pair=pair["id"], for_check=for_check, why=why, attempts=pair["attempts"], trials_used=0,
                       what="the comparison is `unanswered`: no run was made, and no trial was used")

    def pair_freeze(self, state: dict[str, Any], pair: dict[str, Any]) -> None:
        """Freeze a pair whose two scenes qualify, with its labels, and make the runs of the frozen program due (CPU): "Once both scenes qualify, freeze the pair and its labels, then run the same frozen Actor program on each"."""
        session, for_check = pair["proposer"], pair["for_check"]
        proposal = json.loads((self.cycle / "proposals" / f"{session}.json").read_text(encoding="utf-8"))
        trials = [{**trial, "placements": [pair["scenes"][trial["name"]]["placement"]] if pair["scenes"][trial["name"]]["constructed"] else []} for trial in proposal["trials"]]
        realised = {name: {"trial": next(trial for trial in trials if trial["name"] == name), "refusals": [], "scene": scene["scene"], "registered": None if scene["native"] else {"cases": scene["cases"], "case": scene["case"]}}
                    for name, scene in pair["scenes"].items()}
        names = self.trials_schedule(state, session, {**proposal, "trials": trials}, feasible=trials, realised=realised, refused={}, for_check=for_check, label=f"{self.tag}-{session}")
        if for_check:
            state["curation"]["proposals"][for_check] = proposal      # framework 0.43.1: what goes back to the Curator is the proposal as its session wrote it
        pair["status"] = cycle_five.PAIR_STATES[2]
        pair["frozen"] = {"at": time.time(), "program": state["part"], "library": state["published"], "trials": dict(names),
                          "scenes": {name: {"kind": scene["kind"], "native": scene["native"], "start": scene["start"], "handed_as": names[name], "scene_sha256": (scene.get("scene") or {}).get("sha256"), "look": scene.get("look")} for name, scene in pair["scenes"].items()}}
        self.log().add("pair_frozen", chosen_by="rule", evidence=[scene["look"] for scene in pair["scenes"].values() if scene.get("look")], pair=pair["id"], for_check=for_check, program=state["part"], library=state["published"],
                       labels={names[name]: scene["kind"] for name, scene in pair["scenes"].items()}, native=[names[name] for name in pair["native"]], constructed=None if pair["constructed"] is None else names[pair["constructed"]],
                       attempts=len(pair["attempts"]), further_placement_attempts_left=pair["retries_left"], scenes=pair["frozen"]["scenes"],
                       what="both scenes qualify: the pair is frozen with its labels before any run, and the same frozen program runs once from each")

    def pairs_read(self, state: dict[str, Any]) -> None:
        """When the two runs of a frozen pair are in: what they show together, by the fixed rule (once)."""
        book = self.five_book(state)
        for pair in book["pairs"]:
            if pair["status"] != cycle_five.PAIR_STATES[2] or pair.get("reading") is not None or pair["for_check"]:
                continue
            runs = {}
            for name, handed in pair["frozen"]["trials"].items():
                found = [run for run, info in state["runs"].items() if info["valid"] and info.get("handed_case") == handed and info["kind"] == "trial" and info["session"] == pair["frozen"]["program"]]
                if found:
                    runs[name] = {**self.run_told(state, found[-1]), "kind": pair["scenes"][name]["kind"]}
            if len(runs) != 2:
                continue
            pair["reading"] = cycle_five.pair_reading(runs)
            self.log().add("pair_read", chosen_by="rule", evidence=sorted(told["run"] for told in runs.values()), pair=pair["id"], **{key: pair["reading"][key] for key in ("sequence_differs", "executed", "equal_quality", "control_steps", "cost", "establishes_an_omission", "what")})

    # ------------------------------------------------------------------------------- two runs from the same scene
    def comparison_take(self, state: dict[str, Any], session: str, handed: Mapping[str, Any]) -> dict[str, Any] | None:
        """Read the comparison a proposal names by the fixed rule (CPU): at equal quality from the same scene the two records are left for the Actor; otherwise it is kept with what was missing."""
        said = handed.get("comparison")
        if said is None:
            return None
        book = self.five_book(state)
        first, second = self.run_told(state, said["with"]), self.run_told(state, said["without"])
        reading = cycle_five.comparison_reading(first, second)
        current = set(self.current_runs(state))
        own = said["with"] if said["with"] in current else said["without"]
        other = said["without"] if own == said["with"] else said["with"]
        left = self.pilot_terms()["challenge_revisions"] - int(book["challenge"]["revisions"])
        entry = {"proposer": session, "with": said["with"], "without": said["without"], "own": own, "other": other, "reading": reading, "program": state["part"], "library": state["published"],
                 "given": None, "revision": None, "kept": None, "why": None}
        if reading["goes_to_the_actor"] and left <= 0:
            entry["why"] = "no revision of this phase is left: the two records stay on record, and the Actor is not opened on them"
        elif reading["goes_to_the_actor"] and state.get("unseen"):
            entry["why"] = "a counterexample is waiting for the Actor: the two records are given with it"
        book["comparisons"].append(entry)
        self.log().add("comparison_recorded", chosen_by=f"proposer:{session}", evidence=[said["with"], said["without"]], status=reading["status"], same_scene=reading["same_scene"], equal_quality=reading["equal_quality"],
                       goes_to_the_actor=reading["goes_to_the_actor"] and left > 0, missing=reading["missing"], control_steps=reading["control_steps"], programs=reading["programs"], why_not=entry["why"],
                       rule="friday_agent.cycle_five.comparison_reading: the same start and scene, both completed, both principles answered `met` for both; the Proposer's words about the action reach no other role")
        if reading["goes_to_the_actor"] and left > 0:
            entry["given"] = False
            state["unseen"] = [*[run for run in state.get("unseen") or () if run != own], own]
        return entry

    def comparable(self, state: dict[str, Any], session: str, names: Mapping[str, str]) -> dict[str, Any] | None:
        """What an Actor session is given of the comparisons that wait for it: the text of ``comparable.md`` and the other runs with the names they are given under; None when none waits."""
        book = self.five_book(state)
        waiting = [entry for entry in book["comparisons"] if entry.get("given") is False]
        if not waiting:
            return None
        pairs, others = [], {}
        for index, entry in enumerate(waiting, start=1):
            own, other = self.run_told(state, entry["own"]), self.run_told(state, entry["other"])
            other_name = f"c{index:02d}"
            others[other_name] = entry["other"]
            pairs.append({"start": state["runs"][entry["own"]].get("handed_case") or own["case"], "own": {**own, "name": names.get(entry["own"], entry["own"])}, "other": {**other, "name": other_name}})
            entry["given"] = session
        self.log().add("comparison_given", chosen_by="rule", evidence=sorted({run for entry in waiting for run in (entry["own"], entry["other"])}), to=f"actor:{session}", pairs=[{"own": entry["own"], "other": entry["other"]} for entry in waiting],
                       what="two public records from the same start and scene, of equal quality, with what the evaluator answered; nothing of the Proposer's words")
        return {"text": cycle_five.comparable_text(pairs), "others": others}

    def comparison_tested(self, state: dict[str, Any], failing: Sequence[str], *, left: int) -> bool:
        """After the retest of a revision made on a comparison: when it lost a start the version before it had completed and no revision is left, the version before it runs again ("Preserve the original passes"). Whether it did so."""
        book = self.five_book(state)
        entry = next((item for item in reversed(book["comparisons"]) if item.get("revision") and item.get("kept") is None), None)
        if entry is None or state["part"] not in entry["revision"]:
            return False
        if not failing:
            entry["kept"] = True
            return False
        if left > 0:
            return False
        parent = entry["program"]
        entry["kept"], entry["why"] = False, "the revision made on the comparison showed a sign in its retest, and no revision of this phase is left: the version before it runs again, with every run it had completed"
        state.setdefault("parts_not_kept", []).append(state["part"])
        self.log().add("revision_not_kept", chosen_by="rule", evidence=list(failing), revision=state["part"], restored=parent, library=state["published"], why=entry["why"])
        state["parts_before"] = [part for part in state["parts_before"] if part != parent]
        state["part"] = parent
        state["unseen"], state["tests_unseen"] = [], []
        return True
