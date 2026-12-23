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

Framework 0.43.2 (PROJECT.md D112) adds, behind the same registration:

- **The cases a replacement check may name** (:meth:`eligible_starts`, :meth:`missing_evidence`, :meth:`cases_marked`,
  :meth:`starts_flags`, :meth:`replacement_pending`): read from the public records and the verdicts on record, those
  of the cycles of earlier tasks among them (:meth:`answers_carry`, when the cycle is opened).
- **The ordinary start after a revision** (:meth:`ordinary_retest`, :meth:`ordinary_reruns_read`): the host's own check
  of the version that runs, at most the registered number of times, and what still fails when no revision is left.
- **One reselection of a pair of two development starts** (:meth:`pair_reselect`): the question and the conditions
  stay, nothing is placed, and every choice of starts is kept in order.
- **What a Curator keeps of another entry** (:meth:`later_review_take`), and **the runs of a cycle by activity**
  (:meth:`activities`, read-only): who selected each start, what was checked, and what it showed.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_agent import cycle_five, development, learning_cycle, library, quality_feedback, read_once, shared_calls

_MET = quality_feedback.ANSWERS[0]
_EARLIER_STATES = read_once.Kept()      # by the file of the state of an earlier cycle: the state as it was read (:meth:`FiveCore.earlier_cycles`)


class FiveCore:
    """The fifth version's part of a cycle's host (see the module's text). Mixed into ``Core``."""

    @property
    def fifth(self) -> bool:
        """Whether the cycle is registered with the fifth version of the cycle's harness (framework 0.43.0, ``cycle_harness: 5``). It builds on the fourth."""
        return int(self.reg().get("cycle_harness", 1)) >= 5

    @property
    def proposer_harness(self) -> int:
        """The version of what a Proposer of this cycle is given (framework 0.52.0; the user, 2026-12-11; :mod:`friday_agent.cycle_five`, :mod:`friday_agent.question_history`): 2 where the registration says so, in a cycle of the fifth version; else 1."""
        return 2 if self.fifth and self.reg().get("proposer_harness") == 2 else 1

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
            # Framework 0.43.2 (PROJECT.md D112): one reselection of a pair of two development starts, and the further runs from the ordinary start.
            "reselections": int(asked.get("reselections", cycle_five.RESELECTIONS)), "ordinary_reruns": int((told.get("ordinary") or {}).get("reruns", cycle_five.ORDINARY_RERUNS)),
            # Framework 0.52.0: the gaps of a placement by outline are registered beside the distances of the earlier form.
            "ladder": {key: list(asked[key]) for key in ("near_m", "apart_m", "between", "near_gap_m", "apart_gap_m") if key in asked},
        }

    # ------------------------------------------------------------------------------- the second version of what a Proposer is given (framework 0.52.0)
    def scene_account(self) -> dict[str, Any]:
        """What a Proposer is told of how a placement is realised: the gaps the host tries, as registered, and the margin of the part of the table it uses."""
        asked = self.reg().get("scene_requests") or {}
        return {"ladder": self.five_terms()["ladder"], "margin_m": asked.get("area_margin_m")}

    def run_facts(self, run: str) -> dict[str, Any]:
        """Of a run on the host's record: whether the task was completed at its end, and whether the host made the change that was registered for it. None where the record does not say."""
        found: dict[str, Any] = {"completed": None, "change": None}
        for name, read in (("evaluation.json", lambda told: found.update(completed=told["task_success"]) if told.get("complete") is True and type(told.get("task_success")) is bool else None),
                           ("summary.json", lambda told: found.update(change={"made": told["perturbation"].get("applied") is not None, "native_step": (told["perturbation"].get("applied") or {}).get("native_step"),
                                                                              "error": told["perturbation"].get("error")}) if isinstance(told.get("perturbation"), Mapping) else None)):
            path = self.host / run / name
            if path.is_file():
                with contextlib.suppress(ValueError, KeyError, TypeError):
                    read(json.loads(path.read_text(encoding="utf-8")))
        return found

    def question_history(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The history of the questions of the campaign up to now, for a Proposer session (CPU; it runs nothing): this cycle and the cycles of the earlier tasks the registration names, oldest first.

        Read from the records the cycles already keep (:mod:`friday_agent.question_history`). Returned: ``text``
        (``history/questions.md``), ``data`` (``history/questions.json``) and ``counts`` (by task, what was chosen),
        which no rule reads.
        """
        from friday_agent import question_history

        registered = self.reg()
        languages = {name: told.get("language") for name, told in (registered.get("tasks") or {}).items()}
        cycles = []
        for item in registered.get("history_cycles") or ():
            base = self.host / item["dir"]
            if (base / "state.json").is_file():
                cycles.append({**self.cycle_record(base, tag=item["tag"], task=item["task"], state=json.loads((base / "state.json").read_text(encoding="utf-8"))), "language": languages.get(item["task"])})
        cycles.append({**self.cycle_record(self.cycle, tag=self.tag, task=self.task, state=state), "language": registered["learning_task"]["language"]})
        history = question_history.assemble(cycles, facts=self.run_facts)
        return {"text": question_history.text(history, now={"task": self.task, "version": state.get("part")}), "data": history, "counts": question_history.counts(history)}

    def during_file(self, label: str, name: str, during: Mapping[str, Any], *, session: str, spec: Mapping[str, Any]) -> Path:
        """Write the registered perturbation that makes the one change a trial asked for during its episode (CPU; host-only), and say so in the cycle's record.

        ``spec``: what :func:`friday_agent.cycle_five.during_spec` made of the change when the scene of the trial was
        set up, with the names the simulator has for its things (:meth:`realise_relational`).
        """
        from friday_agent import perturbation

        spec = dict(spec)
        perturbation.PerturbationSpec.from_mapping(spec)      # ValueError: a file that is not a perturbation is not written
        path = self.cycle / "interventions" / f"{label}-{name}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
        os.chmod(path, 0o600)
        self.log().add("change_registered", chosen_by=f"proposer:{session}", evidence=[], case=name, cases=label, asked=dict(during), kind=spec["kind"], host_record=f"{self.cycle.name}/interventions/{path.name}",
                       what="one change the host makes once during the episode, when its condition holds in the simulator; nothing of it reaches the program, its monitor or a public record, and the host's summary of the run says whether it was made")
        return path

    # ------------------------------------------------------------------------------- the order in which runs were put on record (framework 0.43.3)
    def recorded(self, state: Mapping[str, Any]) -> list[str]:
        """The runs of the cycle's record in the order they were entered into it, oldest first (framework 0.43.3).

        The state is saved with its keys sorted, so the runs of a state that was read again stand in the order of
        their names, which says nothing of when a run was made: a run of a check sorts before the development run
        it follows whenever the Curator names its check by an early letter. 0.43.0 to 0.43.2 read "the newest run"
        from that order. The order of recording is kept apart (``run_order``, a list, which no sorting touches); a
        run the list does not name was on record before the list began (the runs of earlier cycles), and comes first.
        """
        listed = [run for run in state.get("run_order") or () if run in state["runs"]]
        known = set(listed)
        return [*[run for run in state["runs"] if run not in known], *listed]

    def newest(self, state: Mapping[str, Any], runs: Sequence[str]) -> str | None:
        """Of the runs named, the one that was put on record last; None when none is named."""
        named = set(runs)
        found = [run for run in self.recorded(state) if run in named]
        return found[-1] if found else None

    def history_order(self, state: Mapping[str, Any]) -> list[str]:
        """The order in which the runs a cycle begins with were put on record, from the records of the cycles of the earlier tasks (framework 0.43.3)."""
        seen: set[str] = set()
        order: list[str] = []
        for cycle in self.earlier_cycles():
            told = cycle["state"]
            listed = [run for run in told.get("run_order") or () if run in (told.get("runs") or {})]
            for run in [*[run for run in told.get("runs") or {} if run not in set(listed)], *listed]:
                if run in state["runs"] and run not in seen:
                    seen.add(run)
                    order.append(run)
        return [*[run for run in state["runs"] if run not in seen], *order]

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
                       activity=cycle_five.ACTIVITIES[2], selected_by="the host, by the registered rule", chosen_for_a_question_of_a_role=False,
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
        run = self.newest(state, valid)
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

    # ------------------------------------------------------------------------------- the starts a revision is run from, told before it (framework 0.47.0)
    @property
    def named_starts(self) -> bool:
        """Whether the Actor of the cycle is told by name the starts a revision is run from, and its expectations are read at the starts they name (framework 0.47.0, version 10 of the Actor's harness)."""
        return int(self.reg().get("actor_harness", 3)) >= 10

    def plain_tests(self, state: Mapping[str, Any]) -> list[tuple[str, str, str]]:
        """The starts every version of the cycle's harness runs a revision from: the trials of the pass, then the starts the registration names. Each ``(the name a role reads, the cases, the case)``."""
        tests = [(case, state["trials"][case]["cases"], state["trials"][case]["case"]) for case in state.get("pass_trials") or () if state["trials"][case]["task"] == self.task]
        return tests + [(case, self.reg()["cases"][self.task][case]["cases"], case) for case in self.reg()["revision_tests"]["plain_starts"]]

    def ordinary_retest_plan(self, state: Mapping[str, Any], five: str | None, tests: Sequence[tuple[str, str, str]]) -> tuple[list[tuple[str, str, str]], dict[str, Any] | None]:
        """What the rule of the ordinary start makes of the starts of a revision, and what it decided; nothing is put on record (framework 0.47.0).

        The rule is that of :meth:`ordinary_retest`, which puts its decision on record when the revision is taken.
        Returned with the starts: None where no ordinary start is on record, or ``{"start", "cases", "among", "made",
        "limit", "decision"}``, the decision being ``late`` (a revision after a counterexample found late: the starts
        as its own rule names them), ``not_made`` (the registered number of further runs is used: the start is left
        out) or ``planned`` (the start is among the starts, added where nothing else named it).
        """
        ordinary = ((state.get("pilot") or {}).get("ordinary")) or None
        if not ordinary:
            return list(tests), None
        start = ordinary["start"]
        cases = self.reg()["cases"][self.task][start]["cases"]
        limit = self.five_terms()["ordinary_reruns"]
        told, among = list(tests), any((listed, case) == (cases, start) for _handed, listed, case in tests)
        made = sum(1 for rerun in ordinary.get("reruns") or () if not rerun.get("late"))
        decided = {"start": start, "cases": cases, "among": among, "made": made, "limit": limit}
        if five == "late":
            return told, {**decided, "decision": "late"}
        if made >= limit:
            return [test for test in told if (test[1], test[2]) != (cases, start)], {**decided, "decision": "not_made"}
        if not among:
            told.append((start, cases, start))
        return told, {**decided, "decision": "planned"}

    def retest_planned(self, state: Mapping[str, Any], handed_runs: Sequence[str], *, five: str | None) -> list[tuple[str, str, str]]:
        """The starts the take of a revision plans its runs from, worked out before the session is opened; nothing is put on record (framework 0.47.0).

        The same rules in the same order as the take (``Core.actor_take``): the trials of the pass and the registered
        starts; in a cycle of the fifth version every start of a run the session is handed, or every start the
        program has run from (:meth:`five_tests`), and the ordinary start as its rule has it (:meth:`ordinary_retest_plan`).
        The program that is revised is the one that runs now.
        """
        tests = self.plain_tests(state)
        if self.fifth:
            tests = self.five_tests(state, {"handed_runs": list(handed_runs), "five": five}, tests, parent=state["part"])
            tests = self.ordinary_retest_plan(state, five, tests)[0]
        return tests

    def retest_listed(self, state: Mapping[str, Any], planned: Sequence[tuple[str, str, str]], names: Mapping[str, str], looks: Sequence[str] = ()) -> dict[str, list[str]]:
        """Of the starts a revision is run from, those its session can name: the name of each to the names its runs from it have in the workspace (framework 0.47.0).

        A start is listed where the session is handed a run from it (``names``: the run to the name it is handed by),
        or where the session is given the look at it under the start's own name (``looks``). A start the session is
        given nothing from is not told: the host's own run from the ordinary start is one, until a run from it is
        handed. Two starts of one name are told as one, with the runs of both.
        """
        listed: dict[str, list[str]] = {}
        for handed, cases, case in planned:
            runs = [name for run, name in names.items() if (state["runs"][run]["cases"], state["runs"][run]["case"]) == (cases, case)]
            if runs or handed in looks:
                listed[handed] = sorted({*listed.get(handed, ()), *runs})
        return listed

    def retest_sides(self, state: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        """Of each start the revision that runs now was run from: the valid run of the code before the change and of the changed code, and the runs that were made and are not valid (framework 0.47.0).

        The user (2026-12-09): "Have the host tell the Proposer which named start lacks a comparison and which side is
        missing." By the name a role reads the start under: ``original`` and ``revised``, the newest valid run of each
        side with the published version (None where none is on record), and ``not_valid``, by side, the runs of a side
        without a valid run that were made and are not valid. Read from the state; nothing is written and no run is planned.
        """
        before = state.get("parts_before") or []
        if not before or state.get("part") is None:
            return {}
        parent, part, label = before[-1], state["part"], self.published_label(state)
        starts: dict[str, tuple[Any, Any]] = {}
        for info in state["runs"].values():
            if info["task"] == self.task and info["session"] == part and info.get("kind") == "test" and info.get("cases") is not None:
                starts.setdefault(info.get("handed_case") or info["case"], (info["cases"], info["case"]))
        found: dict[str, dict[str, Any]] = {}
        for name, where in starts.items():
            entry: dict[str, Any] = {"original": None, "revised": None}
            tried: dict[str, list[str]] = {}
            for run, info in state["runs"].items():
                if info["task"] != self.task or (info.get("cases"), info.get("case")) != where or info.get("package") != label or info["session"] not in (parent, part):
                    continue
                side = "original" if info["session"] == parent else "revised"
                if info["valid"]:
                    entry[side] = run
                else:
                    tried.setdefault(side, []).append(run)
            missing = {side: runs for side, runs in tried.items() if entry[side] is None}
            if missing:
                entry["not_valid"] = missing
            found[name] = entry
        return found

    def pairs_beside(self, state: Mapping[str, Any], pairs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """Matched pairs with what the records hold beside their measures: the signs of a counterexample in the run of the changed code, and what the principles were answered for the two runs (framework 0.47.0).

        The user (2026-12-09): "Keep independent evidence actionable, such as repeated failed attempts, a contradicted
        skill effect, or a quality violation. Use the existing records for this distinction." The signs are those
        every development run is read by (:meth:`signs_of`); nothing is judged anew, and the pairs a role is given
        side by side are left as they are.
        """
        answers = (state.get("quality") or {}).get("answers") or {}
        return [{**pair, "signs": self.signs_of(state, pair["revised"]), "answers": [dict(answers.get(pair["parent"]) or {}), dict(answers.get(pair["revised"]) or {})]} for pair in pairs]

    def ordinary_retest(self, state: dict[str, Any], session: str, opened: Mapping[str, Any], tests: Sequence[tuple[str, str, str]], *, parent: str) -> list[tuple[str, str, str]]:
        """The starts a revision made while the Proposer's questions are put is run from, with the ordinary start among them (framework 0.43.2; CPU).

        The user's answer of 2026-12-05 (PROJECT.md D112): "After each Actor revision in the Proposer phase, rerun the
        revised program from the same host-selected ordinary start. Allow at most two additional ordinary-start runs
        per task. This keeps a host check on record for the version the Curator extracts from." The run is a retest
        like the others of the revision, so a sign in it goes back to the Actor while a revision is left, with the
        challenge that prompted the change. A revision after a counterexample found late is run from every start the
        version before it had run from, the ordinary start among them, by its own rule.

        Framework 0.47.0: what the rule decides is worked out by :meth:`ordinary_retest_plan`, which the host also asks before
        the session is opened; this method puts the decision on record. The starts and the records are what they were.
        """
        book = self.five_book(state)
        ordinary = book["ordinary"]
        told, decided = self.ordinary_retest_plan(state, opened.get("five"), tests)
        if decided is None:
            return told
        start, among, made, limit = decided["start"], decided["among"], decided["made"], decided["limit"]
        reruns = ordinary.setdefault("reruns", [])
        name = f"{self.tag}-{start}-{session}"
        if decided["decision"] == "late":
            # A revision after a counterexample found late: its own rule names every start the version before it had run from. Where the
            # ordinary start is among them the run is the host's check of this version as well, and counts as none of the further runs.
            if among:
                reruns.append({"program": session, "parent": parent, "planned": name, "added_by_this_rule": False, "late": True, "read": False})
                self.log().add("ordinary_rerun_planned", chosen_by="rule", evidence=[], start=start, run=name, program=session, revises=parent, library=state["published"], counts_as_a_further_run=False,
                               activity=cycle_five.ACTIVITIES[2], selected_by="the host, by the registered rule", chosen_for_a_question_of_a_role=False,
                               what="a revision after a counterexample found late is run from every start the version before it had run from: its run from the ordinary start is the host's own check of the version that runs")
            return told
        if decided["decision"] == "not_made":
            # The registered number of further runs is used: the start is left out, whatever else names it.
            self.log().add("ordinary_rerun_not_made", chosen_by="rule", evidence=[], start=start, program=session, further_runs_made=made, at_most=limit,
                           what="the registered number of further runs from the ordinary start is used: this revision is not run from it")
            return told
        reruns.append({"program": session, "parent": parent, "planned": name, "added_by_this_rule": not among, "read": False})
        self.log().add("ordinary_rerun_planned", chosen_by="rule", evidence=[], start=start, run=name, program=session, revises=parent, library=state["published"], n=made + 1, at_most=limit,
                       activity=cycle_five.ACTIVITIES[2], selected_by="the host, by the registered rule", chosen_for_a_question_of_a_role=False,
                       what="a revision made while the Proposer's questions are put is run from the same ordinary start the host drew, so that the host's own check is on record for the version that runs")
        return told

    def failing_requirements(self, state: Mapping[str, Any], run: str) -> list[str]:
        """Which requirement one valid run did not meet, in the words a role is told: the task at the end, each principle, and a step that ended otherwise than predicted."""
        told = self.traces(state, [run])[run]
        answers = ((state.get("quality") or {}).get("answers") or {}).get(run) or {}
        found = [] if told["completed"] else ["the task was not completed at the end"]
        found += [f"principle {principle} was answered `{answers.get(str(principle))}`" for principle in quality_feedback.PRINCIPLE_NUMBERS if answers.get(str(principle)) != _MET]
        return [*found, *(["a step ended otherwise than its skill predicts"] if told["contradicted"] else [])]

    def ordinary_reruns_read(self, state: dict[str, Any]) -> None:
        """Put on record what each further run from the ordinary start shows, once (framework 0.43.2; CPU).

        "If the revised program fails on that ordinary start and a revision remains within the existing allowance,
        return the public run record and evaluator verdicts to the Actor. ... If the allowance is exhausted, record
        which requirement still fails and on which start, then stop revising." Whether the run goes back to the
        Actor is decided by the rule every retest of a revision is read by; this puts the host's check on record
        for the version, and what still fails when no revision is left.
        """
        book = self.five_book(state)
        ordinary = book["ordinary"]
        for rerun in (ordinary or {}).get("reruns") or ():
            if rerun.get("read"):
                continue
            runs = [run for run, info in state["runs"].items() if info["task"] == self.task and info["session"] == rerun["program"] and info["kind"] == "test" and info["case"] == ordinary["start"]]
            if not runs:
                continue
            rerun["read"] = True
            valid = [run for run in runs if state["runs"][run]["valid"]]
            if not valid:
                rerun["not_valid"] = True
                self.log().add("ordinary_rerun_read", chosen_by="rule", evidence=runs, start=ordinary["start"], program=rerun["program"], valid=False, what="the further run from the ordinary start was not valid after its repeat: nothing of it is read")
                continue
            run = self.newest(state, valid)
            signs = self.signs_of(state, run)
            rerun.update(run=run, signs=signs)
            late = book["late"]
            after_late = (late.get("retest") or {}).get("session") == rerun["program"]
            left = (self.five_terms()["late_revisions"] - int(late["revisions"])) if after_late else (self.pilot_terms()["challenge_revisions"] - int(book["challenge"]["revisions"]))
            self.log().add("ordinary_rerun_read", chosen_by="rule", evidence=[run], start=ordinary["start"], program=rerun["program"], library=state["published"], valid=True, signs=signs, revisions_left=max(0, left),
                           activity=cycle_five.ACTIVITIES[2], selected_by="the host, by the registered rule",
                           what=("from the ordinary start the revised program completed the task, every step ended as its skill predicts, and no principle was answered `violated`" if not signs else
                                 "the revised program shows a sign from the ordinary start: " + ("the public record and the evaluator's verdicts go back to the Actor" if left > 0 else "no revision is left")))
            if signs and left <= 0:
                fails = self.failing_requirements(state, run)
                ordinary["still_fails"] = {"start": ordinary["start"], "program": rerun["program"], "run": run, "fails": fails}
                # Framework 0.43.3: kept by version. A later version's result is told beside it and replaces nothing of it.
                ordinary.setdefault("exhausted", []).append(dict(ordinary["still_fails"]))
                self.log().add("ordinary_still_fails", chosen_by="rule", evidence=[run], start=ordinary["start"], program=rerun["program"], library=state["published"], fails=fails,
                               what="no revision is left: which requirement the program that runs still does not meet from the ordinary start is on record, and revising stops")
            elif not signs and any(told["program"] != rerun["program"] for told in ordinary.get("exhausted") or ()):
                # Framework 0.43.3 (PROJECT.md D113): an earlier version failed from this start with no revision left, and a later authorized version
                # now completes it. Both are on record, each for its version.
                earlier = [told for told in ordinary["exhausted"] if told["program"] != rerun["program"]]
                ordinary["still_fails"] = None
                ordinary["resolved_by"] = {"program": rerun["program"], "run": run, "after": [told["program"] for told in earlier]}
                self.log().add("ordinary_later_version_passes", chosen_by="rule", evidence=[run, *[told["run"] for told in earlier]], start=ordinary["start"], program=rerun["program"], library=state["published"],
                               earlier_failures=[{key: told[key] for key in ("program", "run", "fails")} for told in earlier],
                               what="a later version of the program completes the ordinary start that an earlier version still failed from when no revision was left for it: "
                                    "the earlier failure stays on record for its version, and this run is the result of the version that runs now")

    # ------------------------------------------------------------------------------- the verdicts on record, and the cases a replacement check may name (framework 0.43.2)
    def earlier_cycles(self) -> list[dict[str, Any]]:
        """The cycles of the earlier tasks the registration names, each with its state: their development records are authorized for this cycle's Curator.

        Framework 0.59.2: the state of an earlier cycle is read from its file once while the file stands as it was
        read (:mod:`friday_agent.read_once`), and the one reading is what every call returns: it is read, and no
        caller changes anything of it. 0.59.1 read and parsed the state of every earlier cycle at every call, and a
        step asks for them once for every run it tells the origin of (508 times while one workspace of a Curator
        was written at the fifteenth task of a campaign).
        """
        found = []
        for item in self.reg().get("history_cycles") or ():
            path = self.host / item["dir"] / "state.json"
            if path.is_file():
                found.append({**item, "state": _EARLIER_STATES.get(os.fspath(path), lambda path=path: read_once.file_signature(path), lambda path=path: json.loads(path.read_text(encoding="utf-8")))})
        return found

    def answers_carry(self, state: dict[str, Any]) -> dict[str, str]:
        """Carry the verdicts the cycles of the earlier tasks recorded for their development runs into this cycle, when it is opened (CPU; no run is evaluated).

        The user's answer of 2026-12-05 (PROJECT.md D112): "Verdicts on record": carry the verdicts the earlier cycle
        already recorded for those development runs into the later Curator's `quality.md` and history. A cycle of an
        earlier version left them where they were, so that a later Curator was given the earlier tasks' records and
        whether each completed its task, and no verdict about them. Only runs this cycle holds are carried, each with
        the cycle that recorded it; the roles that are given no run of an earlier task are given none of them.
        """
        book = state.setdefault("quality", {"requests": [], "answers": {}, "pending": []})
        carried: dict[str, str] = {}
        for cycle in self.earlier_cycles():
            for run, told in ((cycle["state"].get("quality") or {}).get("answers") or {}).items():
                if run in state["runs"] and run not in book["answers"]:
                    book["answers"][run] = {str(principle): word for principle, word in told.items()}
                    carried[run] = cycle["tag"]
        if carried:
            book["carried"] = carried
            self.log().add("answers_carried", chosen_by="rule", evidence=sorted(carried), runs=len(carried), from_cycles=sorted(set(carried.values())),
                           what="the verdicts the cycles of the earlier tasks recorded for their development runs, as they were recorded; no run is evaluated again")
        return carried

    def program_of(self, session: str) -> str:
        """The session whose files a session runs: itself, or the part it holds unchanged beside another version of the library."""
        path = self.dev / session / "handover.json"
        handed = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        return handed["parent_session"] if handed.get("scope") == "task_part_with_a_version_of_the_library" and handed.get("parent_session") else session

    def source_words(self, state: Mapping[str, Any], run: str) -> str:
        """Where a run that makes a case eligible comes from, in words a role may read: the Actor's development, a challenge of the Proposer the program passed, the host's ordinary start, or a check."""
        info, made_in, learned = state["runs"][run], state, self.task
        if info["kind"] == "history":
            earlier = next((cycle for cycle in self.earlier_cycles() if (cycle["state"].get("runs") or {}).get(run, {}).get("kind") not in (None, "history")), None)
            if earlier is not None:
                made_in, learned, info = earlier["state"], earlier["task"], earlier["state"]["runs"][run]
        kind = info["kind"]
        ordinary = ((made_in.get("pilot") or {}).get("ordinary") or {}).get("start")
        of_a_trial = info.get("handed_case") in (made_in.get("trials") or {})
        if kind == "ordinary" or (kind in ("test", "baseline") and ordinary is not None and info.get("task") == learned and info.get("case") == ordinary and not of_a_trial):
            return "the ordinary start the host drew"
        if kind == "trial":
            return "a challenge of the Proposer that the program passed"
        if kind == "test":
            return "a challenge of the Proposer that the program passed after a revision" if of_a_trial else "the retest of a revision of the program"
        return {"baseline": "the Actor's development", "check": "a run of a check", "retest": "a run of a check", "recheck": "a run of a check"}.get(kind, "a development run on record")

    # ------------------------------------------------------------------------------- where a run comes from (framework 0.45.0)
    def version_name(self, state: Mapping[str, Any], label: str | None) -> str | None:
        """The name of the version of the library a registered package was released as (`L1`); None for a package that was never released (a candidate as it was tested, and then revised)."""
        known = {package: version for cycle in self.earlier_cycles() for version, package in (cycle["state"].get("packages") or {}).items()}
        known.update({package: version for version, package in (state.get("packages") or {}).items()})
        return known.get(label)

    def program_origin(self, session: str) -> dict[str, Any]:
        """What the program of one session is, read from the record of that session itself (framework 0.45.0).

        A task's own program, or a copy of one that a session of the Actor adapted to a candidate of the library, with
        the candidate it was adapted to and the session it was copied from. The record is the one the host wrote
        when it prepared the session, so it says the same in whichever cycle it is read: 0.44.0 read whether a run
        was of an adapted copy from the copies of the round that was open, and so told the copy of an earlier
        task, or of an earlier round, as that task's own program.
        """
        program = self.program_of(session)
        cache = self.__dict__.setdefault("_program_origin", {})
        if program not in cache:
            path = self.dev / program / "handover.json"
            handed = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            adapted = handed.get("scope") == "adaptation_of_a_task_part_to_a_candidate_of_the_library"
            cache[program] = {"session": program, "is": "copy" if adapted else "program", "adapted_to": ((handed.get("package") or {}).get("label") if isinstance(handed.get("package"), Mapping) else None) if adapted else None,
                              "copied_from": Path(str(handed["previous"])).parent.name if adapted and handed.get("previous") else None}
        return dict(cache[program])

    def run_origin(self, state: Mapping[str, Any], run: str) -> dict[str, Any]:
        """What one run on record was, read from the records of the cycle that made it (framework 0.45.0; CPU, nothing is run).

        The user (2026-12-06, PROJECT.md D115): "Preserve enough provenance to distinguish a successful local routine
        that motivated extraction, a source-task copy that used the function for verification, and a later Actor that
        independently chose and executed it. Keep the original run ID, program and library versions, and purpose."
        Returned: the run's ID, the cycle and the task it is of, the start it began from (the development start
        behind a trial that runs from one as it is), what it was made for, the check it belongs to, the frozen
        program that ran (:meth:`program_origin`) and the package and the version of the library it ran with. A run
        is named once by its ID wherever it is cited: citing it again runs nothing.
        """
        info = state["runs"][run]
        made_in, learned, tag = state, self.task, self.tag
        if info["kind"] == "history":
            earlier = next((cycle for cycle in self.earlier_cycles() if (cycle["state"].get("runs") or {}).get(run, {}).get("kind") not in (None, "history")), None)
            if earlier is not None:
                made_in, learned, tag, info = earlier["state"], earlier["task"], earlier["tag"], earlier["state"]["runs"][run]
        program = self.program_origin(info["session"])
        # Framework 0.46.0: a check that cites the run for its original side did not make it: the check a run belongs to is the one it was made for.
        results = sorted(((made_in.get("curation") or {}).get("results") or {}).items())
        check = next(({"id": name, "about": result.get("skill")} for name, result in results for item in result.get("runs") or () if item.get("name") == run and not item.get("cited")), None)
        cited_by = sorted(name for name, result in results for item in result.get("runs") or () if item.get("name") == run and item.get("cited"))
        kind = info["kind"]
        ordinary = ((made_in.get("pilot") or {}).get("ordinary") or {}).get("start")
        trials = made_in.get("trials") or {}
        trial = trials.get(info.get("handed_case") or "") or {}
        native = bool(trial.get("start")) and not trial.get("operations") and trial.get("scene") is None
        if kind == "baseline":
            made_for = "the Actor's development, from the start its first program was written for"
        elif kind == "ordinary":
            made_for = "the ordinary start the host drew (no role chose it)"
        elif kind == "trial":
            made_for = "a trial of the Proposer" + (f" ({trial['kind']})" if trial.get("kind") else "")
        elif kind == "test":
            made_for = ("the retest of a revision, from the scene of a trial of the Proposer" if info.get("handed_case") in trials
                        else "the retest of a revision, from the ordinary start the host drew" if (ordinary is not None and info.get("task") == learned and info.get("case") == ordinary) else "the retest of a revision")
        elif kind == "check":
            made_for = f"the check `{(check or {}).get('id')}` of the Curator about `{(check or {}).get('about')}`"
        elif kind == "retest":
            made_for = "the retest of a copy that was adapted anew (the one repair of a round)"
        elif kind == "recheck":
            made_for = "the recheck of a candidate whose code was revised (the one repair of a round)"
        else:
            made_for = "a development run on record"
        return {"run": run, "cycle": tag, "task": info.get("task"), "start": str(trial["start"]) if native else str(info.get("case")), "case": info.get("handed_case") or info.get("case"), "kind": kind, "made_for": made_for,
                "check": (check or {}).get("id"), "program": program["session"], "program_is": program["is"], "adapted_to": program["adapted_to"], "copied_from": program["copied_from"],
                "library": info.get("package"), "library_version": self.version_name(state, info.get("package")), "valid": bool(info.get("valid")),
                **({"cited_by": cited_by} if cited_by else {})}

    def library_use(self, part: str, label: str) -> dict[str, str | None]:
        """What the program of one session may take from one registered package of the library, by name, each with the identity of its code in that package. Static, and on the safe side.

        Framework 0.43.3 read the functions the program's code calls by their names and the entries its declaration
        registers (:func:`friday_agent.cycle_four.uptake_of`). Framework 0.44.0 (the user, 2026-12-06, PROJECT.md
        D114: "a static scan that misses a possible call is insufficient evidence of ... unchanged dependencies"): a
        call that reaches a function through another name (``check = f`` and then ``check(x)``) is no call by its
        name, so 0.43.3 took such a program to depend on nothing, and a start it had completed stayed eligible after
        the function was withdrawn. What counts now is every name of the package that the program's source or its
        declaration holds, however it uses it (:func:`friday_agent.library.may_take`). Two packages in which these
        are the same put the same code behind the program, whatever else one of them holds: an addition the program
        does not name changes nothing.
        """
        key = (part, label)
        cache = self.__dict__.setdefault("_library_use", {})
        if key not in cache:
            out, package = self.out_dir(part), self.package_dir(label)
            cache[key] = library.may_take(package, (out / "program.py").read_text(encoding="utf-8"), json.loads((out / "skill_model.json").read_text(encoding="utf-8")))
        return dict(cache[key])

    def calls_record(self, run: str) -> dict[str, Any]:
        """The host's record of one run's calls into the functions of its skill library, with the source that ran (framework 0.44.0). ``rows`` is None for a run that has no such record."""
        cache = self.__dict__.setdefault("_calls_record", {})
        if run not in cache:
            rows = shared_calls.read(self.host / run / shared_calls.FILE)
            source = None
            summary = self.host / run / "summary.json"
            if rows is not None and summary.is_file():
                program = Path(json.loads(summary.read_text(encoding="utf-8"))["plan"]["program"])
                source = program.read_text(encoding="utf-8") if program.is_file() else None
            cache[run] = {"rows": rows, "source": source}
        return cache[run]

    def case_runs(self, state: Mapping[str, Any], task: str, case: str, *, catalog: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """The runs on record from one case of the catalog, in the order of recording, told apart for the rule of a replacement check (framework 0.43.3).

        ``own``: the runs of the program of the task as it is frozen (under its own session, or under a session that
        holds its files unchanged beside another version of the library). ``applies``: those of them that ran with
        what the program takes from the library as the published version holds it now, so that they show the program
        as it runs now. ``differs``: for the others, which of what the program takes was of another identity, or was
        not held. The user (2026-12-06, PROJECT.md D113): "The task file can stay identical while a shared function it
        depends on changes. Verify that the recorded success supports the version being claimed. An unrelated
        addition to the library need not invalidate applicable evidence."

        ``catalog`` (framework 0.59.2): the catalog of this state (:meth:`catalog`), from a caller that has read it
        for this same reading and has changed nothing since. Without it the catalog is read here, as it always was.
        0.59.1 read it here for every case, and a reading of the eligible starts asks about every case of every
        task: the catalog was made once for each case it lists, each time from every run on record.
        """
        listed = (self.catalog(state) if catalog is None else catalog).get(task) or {}
        part, order = self.part_of(state, task), self.recorded(state)
        runs = sorted((run for run in (listed.get(case) or {}).get("runs") or () if state["runs"][run]["kind"] != "publication"), key=order.index)
        own = [run for run in runs if self.program_of(state["runs"][run]["session"]) == part]
        now = self.library_use(part, self.published_label(state))
        now_dir = self.package_dir(self.published_label(state))
        applies, differs = [], {}
        for run in own:
            then = self.library_use(part, state["runs"][run]["package"])
            both = dict(now)
            # Framework 0.44.0: a function of the library that the host recorded an entry into in that run was behind that run, whatever a
            # reading of the source finds. It is compared as well, with the code the published version holds under its name now.
            then_dir = self.package_dir(state["runs"][run]["package"])
            for name in sorted({call["function"] for call in shared_calls.calls(self.calls_record(run)["rows"])}):
                if name not in then and name in library.package_functions(then_dir):
                    then[name] = library.function_sha256(then_dir, name)
                    both[name] = library.function_sha256(now_dir, name) if name in library.package_functions(now_dir) else None
            if then == both:
                applies.append(run)
            else:
                differs[run] = sorted(name for name in {*then, *both} if then.get(name) != both.get(name))
        return {"runs": runs, "own": own, "applies": applies, "differs": differs, "part": part}

    def reuse_account(self, directory: str | None = None) -> dict[str, Any]:
        """Reuse told three ways, from the raw records of every run on record (framework 0.56.0; :mod:`friday_agent.reuse_account`). CPU; it reads, and changes nothing of the cycle.

        Component reuse (the functions of the library each task's program entered), direct planner reuse (a shared
        skill two tasks registered, selected and entered, under one identity of its implementation) and, of each
        execution that was entered, whether the expected effect was observed and whether the episode met the quality
        criteria. Each run is read from its own files: the public record, the host's record of calls, its summary.
        The record of the cycle gives the task of a run, its case and the evaluator's answers, and nothing else.
        ``directory``: a directory of the host, outside every workspace, to write the account into (as data and as a
        text); without one only the counts are returned. It is the host's: it names starts and the host's evaluation.
        """
        from friday_agent import reuse_account

        state = self.load()
        answers = (state.get("quality") or {}).get("answers") or {}
        readings = []
        for run in self.recorded(state):
            info = state["runs"][run]
            reading = reuse_account.read_run(self.root, run, task=info["task"], answers=answers.get(run), case=info.get("case"), kind=info.get("kind"))
            if reading["frozen"]["package"] != info.get("package"):
                raise self._refused(f"{run} is on record with the package `{info.get('package')}`, and the session its plan names was handed `{reading['frozen']['package']}`: its records are not read against either")
            reading["valid"] = bool(reading["valid"] and info["valid"])
            readings.append(reading)
        told = reuse_account.account(readings)
        written = None
        if directory is not None:
            target = Path(directory).resolve()
            if target == self.root.resolve() / "workspaces" or self.root.resolve() / "workspaces" in target.parents:
                raise self._refused("the account of reuse is the host's: it is written outside every workspace")
            written = reuse_account.write(target, told)
        return {"runs_read": told["runs_read"], "runs_counted": told["runs_counted"], "tasks": told["tasks"],
                "component_reuse": {key: value for key, value in told["component_reuse"].items() if key != "functions"},
                "direct_planner_reuse": {key: value for key, value in told["direct_planner_reuse"].items() if key != "skills"},
                "skills": {f"{skill['entry']}@{skill['implementation_sha256'][:12]}": {"directly_reused": skill["directly_reused"], "indeterminate": skill["indeterminate"], "why": skill["why"]}
                           for skill in told["direct_planner_reuse"]["skills"]},
                "runs_without_a_complete_record_of_calls": len(told["runs_without_a_complete_record_of_calls"]), "written": written, "host_only": True}

    def met(self, state: Mapping[str, Any], run: str) -> bool:
        """Whether one run on record completed its task with both principles answered `met`: the one reading of success the fifth version uses of a development run (framework 0.43.3)."""
        answers = ((state.get("quality") or {}).get("answers") or {}).get(run) or {}
        return bool(state["runs"][run]["valid"]) and self.completed(run) and all(answers.get(str(principle)) == _MET for principle in quality_feedback.PRINCIPLE_NUMBERS)

    def eligible_starts(self, state: Mapping[str, Any], *, catalog: Mapping[str, Any] | None = None) -> dict[str, dict[str, dict[str, Any]]]:
        """By task, the cases of the catalog that are eligible for a replacement check, each with the run that makes it so (framework 0.43.2; CPU).

        The user's answer of 2026-12-05 (PROJECT.md D112): "A start is eligible when the original frozen program has a
        recorded run from that start that completed the task and met both quality principles." The program of a task
        as it is frozen is the part that runs now, under its own session or under a session that holds its files
        unchanged beside another version of the library. Read from the public records and the verdicts on record;
        nothing is evaluated here. The run that is named is the first such run, which says where the success comes
        from (the Actor's development, a challenge the program passed, the host's ordinary start). Where the newest
        run of the same program from the same case did not do so, the mark says that as well: both runs are on record.

        Framework 0.43.3: first and newest are by the order of recording (:meth:`recorded`), and a run counts only when
        it ran with what the program takes from the library as the published version holds it now (:meth:`case_runs`).
        0.43.2 asked for the same files of the program and nothing of the library behind them.

        Framework 0.59.2: the catalog is read once for one reading of the eligible starts, and every case is read
        against it (``catalog``: from a caller that has read it for this same reading). Nothing between the cases
        changes the state, the registration or the host's registry of cases, so each reading of 0.59.1 returned
        the same catalog; what is read of each case, and in which order, is as it was.
        """
        found: dict[str, dict[str, dict[str, Any]]] = {}
        if catalog is None:
            catalog = self.catalog(state)
        for task, listed in catalog.items():
            found[task] = {}
            for case in listed:
                told = self.case_runs(state, task, case, catalog=catalog)
                ok = [run for run in told["applies"] if self.met(state, run)]
                if ok:
                    newest = told["applies"][-1]
                    found[task][case] = {"run": ok[0], "source": self.source_words(state, ok[0]) + ("" if newest in ok else f"; the newest run of the same program from it, `{newest}`, did not")}
        return found

    def missing_evidence(self, state: Mapping[str, Any], task: Any, case: Any, *, catalog: Mapping[str, Any] | None = None) -> str:
        """Which evidence is missing for a case to be eligible for a replacement check, in words a role may read (framework 0.43.2).

        ``catalog`` (framework 0.59.2): as for :meth:`case_runs`."""
        if catalog is None:
            catalog = self.catalog(state)
        listed = catalog.get(task) or {}
        if case not in listed:
            return "it is no case of that task the host can run again"
        told = self.case_runs(state, task, case, catalog=catalog)
        if not told["own"]:
            return f"no run of the program of `{task}` as it is frozen is on record from it" + ("; the runs on record from it are of another version of that program or of a copy adapted to a candidate" if told["runs"] else "")
        if not told["applies"]:
            # Framework 0.43.3: the files of the program are the same, and what it takes from the library is not.
            names = sorted({name for differs in told["differs"].values() for name in differs})
            return (f"the runs of the program of `{task}` as it is frozen that are on record from it ran with another version of what that program takes from the library ("
                    + ", ".join(f"`{name}`" for name in names) + "): they do not show the program as it runs with the library now")
        newest = told["applies"][-1]
        answers = ((state.get("quality") or {}).get("answers") or {}).get(newest) or {}
        lacks = [] if self.completed(newest) else ["the task was not completed at the end"]
        for principle in quality_feedback.PRINCIPLE_NUMBERS:
            word = answers.get(str(principle))
            if word != _MET:
                lacks.append(f"principle {principle} was answered `{word}`" if word else f"no verdict about principle {principle} is on record")
        return f"in the newest run of the program of `{task}` as it is frozen from it (`{newest}`), " + "; ".join(lacks)

    def cases_marked(self, state: Mapping[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
        """The catalog as a Curator of the fifth version is given it: every case marked as eligible for a replacement check, or with the evidence that is missing.

        Framework 0.59.2: one reading of the catalog serves the whole marking (0.59.1 read it once more for every case)."""
        catalog = self.catalog(state)
        eligible = self.eligible_starts(state, catalog=catalog)

        def scene(task: str, case: str, words: str) -> str:
            # Framework 0.43.3: a trial that runs from a development start as it is names that start, so that a case can be told from the start behind it.
            trial = state["trials"].get(case) or {}
            native = task == self.task and trial.get("start") and not trial.get("operations") and trial.get("scene") is None
            return f"{words} (the development start `{trial['start']}`)" if native else words

        marked = {task: {case: {"scene": scene(task, case, entry["scene"]), "runs": entry["runs"], "eligible": eligible[task].get(case), **({} if case in eligible[task] else {"missing": self.missing_evidence(state, task, case, catalog=catalog)})}
                         for case, entry in listed.items()} for task, listed in catalog.items()}
        if self.cites:
            # Framework 0.46.0 (PROJECT.md D117): two names of a task's catalog may stand for one registered start (a control of a pair that
            # runs a development start as it is). Each is told with the other, and the runs from that start are listed with both.
            from friday_agent import cited_runs

            for task, listed in marked.items():
                starts = {case: (self.registered_start(state, task, case) or {}).get("identity") for case in listed}
                for case, entry in listed.items():
                    others = [other for other in listed if other != case and starts[case] is not None and starts[other] == starts[case]]
                    if others:
                        entry["scene"] += cited_runs.SAME_START.format(others=", ".join(f"`{other}`" for other in others))
        return marked

    def starts_flags(self, state: Mapping[str, Any], handed: Any) -> list[dict[str, str]]:
        """The cases of a hand-over's checks to the evaluator that are not eligible for a replacement check, each with the evidence that is missing (CPU).

        Framework 0.59.2: one reading of the catalog serves the eligible starts and the evidence that is missing for each case flagged."""
        catalog = self.catalog(state)
        return cycle_five.starts_flags(handed, eligible=self.eligible_starts(state, catalog=catalog), missing=lambda task, case: self.missing_evidence(state, task, case, catalog=catalog))

    def replacement_pending(self, state: dict[str, Any], session: str, handed: Mapping[str, Any], *, item: str | None, entry: str | None) -> list[dict[str, Any]]:
        """Put on record the tasks of a hand-over whose replacement verification is pending because none of their cases is eligible (framework 0.43.2; CPU).

        "If no eligible start exists for a source task, record that replacement verification for that task is
        pending. If the Curator has a specific question about an untested condition, it can raise that question
        through the existing Proposer request." A source task is a task whose copy the hand-over has adapted to the
        item.
        """
        eligible = self.eligible_starts(state)
        book = self.five_book(state)
        known = {(told["task"], told["item"]) for told in book.setdefault("replacement_pending", [])}
        made = []
        for task in dict.fromkeys(str(told.get("task")) for told in handed.get("adaptations") or () if isinstance(told, Mapping)):
            if task in self.reg()["tasks"] and not eligible.get(task) and (task, item) not in known:
                told = {"task": task, "item": item, "entry": entry, "session": session, "cycle": self.tag, "program": self.part_of(state, task), "library": state["published"],
                        "why": f"no case of `{task}` has a run on record of its program as it is frozen that completed the task with both principles met"}
                book["replacement_pending"].append(told)
                made.append(told)
                self.log().add("replacement_pending", chosen_by="rule", evidence=[], **told,
                               what="no case of this task is eligible for a replacement check: its replacement verification is pending, and a question about a condition that was not tested may go to the Proposer")
        return made

    def later_review_take(self, state: Mapping[str, Any], session: str, handed: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Keep, with the frontier of the library, what a hand-over of the Curator noticed of an entry that is not the item it verifies (framework 0.43.2; CPU). Once for a session."""
        said = [item for item in handed.get(cycle_five.LATER_REVIEW) or () if isinstance(item, Mapping)]
        if not said:
            return []
        frontier = self.frontier()
        kept = frontier.setdefault("observations", [])
        ids = {entry["callable"]: key for key, entry in frontier["entries"].items() if entry.get("callable") and not entry.get("withdrawn")}
        item = ((state.get("pilot") or {}).get("round") or {}).get("item")
        made = []
        for told in said:
            if any(old["session"] == session and old["entry"] == told["entry"] and old["observation"] == told["observation"] for old in kept):
                continue
            entry = {"entry": told["entry"], "id": ids.get(told["entry"]), "observation": told["observation"], "records": list(told["records"]), "task": self.task, "cycle": self.tag, "session": session, "item": item, "at": time.time()}
            kept.append(entry)
            made.append(entry)
            self.log().add("observation_kept", chosen_by=f"curator:{session}", evidence=list(told["records"]), entry=told["entry"], id=entry["id"], observation=told["observation"], while_verifying=item,
                           what="what the Curator noticed of an entry that is not the item it verifies: kept with the frontier for a later review; nothing is run for it, and the entry may be ranked in its own right")
        if made:
            self.frontier_save(frontier)
        return made

    def entry_execution(self, state: Mapping[str, Any], entry: str, run: str | None) -> dict[str, Any]:
        """What the records of one run show of one entry of the library running: observed, not executed, or undetermined, each with its ground (framework 0.43.3; CPU).

        The user (2026-12-06, PROJECT.md D113): "A function can return a useful judgment without calling a tool. ...
        distinguish observed execution, confirmed non-execution where independent evidence exists, and `undetermined`."

        Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Have the host passively record entry into the exact
        shared implementation, including pure functions"; and of older records: "a static scan that misses a possible
        call is insufficient evidence of non-execution"). Where the run has the host's record of its calls into the
        library (:mod:`friday_agent.shared_calls`), that record decides for a function: an entry into its code is
        ``observed``, whatever name the program called it by and whether or not it returned; a record that was on
        until the program ended and holds no entry is ``not_executed``. Where the run has no such record, a tool
        call made with the function on the call stack is ``observed`` as before, and nothing else shows either way:
        it is ``undetermined``. 0.43.3 said ``not_executed`` where a reading of the source found no call by the
        function's name, so a copy that reached the function through another name was told as never running it.
        The package that ran defining no such function is ``not_executed`` as before. An entry of the catalog is
        executed by the planner, whose rows hold every step it closed; an entry into one of the functions it names
        that the planner's rows do not explain is told as that. Whether a caller acted on what a function returned
        is no part of this. ``implementation``: the identity of the code of the entry in the package that ran.
        ``calls``: the entries the host recorded, each with what called it, where in the run, and what came back.
        """
        from friday_agent import skill_package

        info = state["runs"].get(run) if run else None
        if info is None or not info.get("valid"):
            return {"state": None, "why": "no valid run", "implementation": None}
        package = self.package_dir(info["package"])
        record = self.calls_record(run)
        shared = skill_package.shared_entries(package)
        if entry in shared:
            traces = self.traces(state, [run])[run]
            steps = int((traces["skills"].get(entry) or {}).get("executed", 0))
            entered = [call for name in library._entry_functions(shared[entry]) for call in shared_calls.of_function(record["rows"], name, source=record["source"])["calls"]]
            more = {"calls": entered, "entries": len(entered)} if record["rows"] is not None else {}
            if steps:
                return {"state": cycle_five.EXECUTION[0], "why": f"the planner's rows show {steps} step(s) of it", "implementation": traces["implementations"].get(entry), "steps": steps, **more}
            if entered:
                return {"state": cycle_five.EXECUTION[0], "why": f"the planner's rows hold no step of it, and the host recorded {len(entered)} entr{'y' if len(entered) == 1 else 'ies'} into the functions it names: code of the program called them itself",
                        "implementation": traces["implementations"].get(entry), "steps": 0, **more}
            # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "Complete monitoring of that implementation with zero entries establishes
            # non-execution. Missing or incomplete coverage without positive evidence leaves execution `undetermined`."): the planner's rows hold
            # every step the planner closed, and they do not hold a call that code of the program makes to a function the entry names. Where
            # the host kept its record of the calls, the functions the entry names are read from it one by one: an entry the count at the end
            # establishes is `observed`; a record that covers the whole run and holds none is `not_executed`; anything less is `undetermined`.
            # A run made before the host kept that record is read as it was: the planner's rows are all there is.
            if record["rows"] is not None:
                of_each = [shared_calls.of_function(record["rows"], name, source=record["source"]) for name in library._entry_functions(shared[entry])]
                counted = sum(int(told.get("entries", 0)) for told in of_each if told["state"] == shared_calls.EXECUTION[0])
                if counted:
                    return {"state": cycle_five.EXECUTION[0], "why": f"the planner's rows hold no step of it, and the count at the end of the run holds {counted} entr{'y' if counted == 1 else 'ies'} into the functions it names "
                                                                      "(no row of an entry reached the record, so from where and what came back are not on record)",
                            "implementation": traces["implementations"].get(entry), "steps": 0, "entries": counted, "calls": [], "rows_missing": counted}
                if any(told["state"] != shared_calls.EXECUTION[1] for told in of_each):
                    why = next(told["why"] for told in of_each if told["state"] != shared_calls.EXECUTION[1])
                    return {"state": cycle_five.EXECUTION[2], "implementation": traces["implementations"].get(entry), **more,
                            "why": f"the planner's rows hold no step of it; whether code of the program called a function it names is not shown: {why}"}
            return {"state": cycle_five.EXECUTION[1], "why": "it is an entry of the catalog, and the planner's rows, which hold every step the planner closed, hold none of it"
                    + ("; the host watched the functions it names through the whole run and recorded no entry into them" if record["rows"] is not None else ""), "implementation": traces["implementations"].get(entry), **more}
        use = self.function_use(run, info, entry)
        if not use.get("defined_in_the_package"):
            return {"state": cycle_five.EXECUTION[1], "why": "the package that ran defines no function of that name", "implementation": None}
        identity = use.get("implementation_sha256")
        recorded = shared_calls.of_function(record["rows"], entry, file=use.get("file"), source=record["source"])
        if recorded["state"] == shared_calls.EXECUTION[0]:
            return {"state": cycle_five.EXECUTION[0], "why": recorded["why"], "implementation": identity, "entries": recorded["entries"], "calls": recorded["calls"], "by_the_record_of": "calls", "tool_calls": use.get("tool_calls", 0),
                    # Framework 0.45.0: entries the count at the end of the run establishes whose own rows are missing: the execution stands, the return is not on record.
                    **({"rows_missing": recorded["rows_missing"]} if recorded.get("rows_missing") else {})}
        if use.get("tool_calls"):
            return {"state": cycle_five.EXECUTION[0], "why": f"{use['tool_calls']} tool call(s) of the run were made with it on the call stack", "implementation": identity, "tool_calls": use["tool_calls"], "by_the_record_of": "tool_calls"}
        if recorded["state"] == shared_calls.EXECUTION[1]:
            return {"state": cycle_five.EXECUTION[1], "why": recorded["why"], "implementation": identity, "entries": 0, "calls": [], "by_the_record_of": "calls"}
        # No record of its calls decides: nothing shows either way of a function that calls no tool.
        why = (recorded["why"] if record["rows"] is not None else "that run has no record of the calls into the library (it was made before the host kept one)")
        return {"state": cycle_five.EXECUTION[2], "implementation": identity,
                "why": why + ", and no tool call of it was made with the function on the call stack: a function that calls no tool leaves no row of its own, and a reading of the source that finds no call by its name does not show that it never ran"}

    def calls_text(self, state: Mapping[str, Any], runs: Sequence[str]) -> str:
        """``shared_calls.md`` for a session of the Curator: the host's record of the calls into the functions of the library, for the runs it is given (framework 0.44.0).

        A run is listed when the host kept the record for it, or when the package it ran with defines a function:
        such a run made before the host kept the record is told as having none, which shows nothing either way.
        """
        told = []
        for run in runs:
            info = state["runs"].get(run)
            if info is None or not info.get("valid"):
                continue
            record = self.calls_record(run)
            if not library.package_functions(self.package_dir(info["package"])) and not shared_calls.state(record["rows"])["watched"]:
                continue      # the library that ran held no function: there was nothing to watch
            # Framework 0.45.0 (PROJECT.md D115): what ran is told from the record of the session that wrote it, the same in every cycle. 0.44.0
            # asked whether the session was among the copies of the round that was open, so a copy adapted in an earlier task, or before the
            # one repair of a round, was told as "the program of" its task.
            origin = self.run_origin(state, run)
            told.append({"run": run, "program": cycle_five.program_words(origin) + f"; the run was made as {origin['made_for']}", "library": info["package"], "rows": record["rows"], "source": record["source"],
                         "library_note": f" (released as {origin['library_version']})" if origin.get("library_version") else " (a candidate as it was tested, released as no version)"})
        return shared_calls.text(told)

    def actor_calls_text(self, state: Mapping[str, Any], runs: Sequence[str], names: Mapping[str, str], *, part: str, package: str, adaptation: bool) -> tuple[str, list[dict[str, Any]]]:
        """``shared_calls.md`` for a session of the Actor that repairs a program or adapts a copy: the host's record of the calls into the functions of the library, for the runs it is handed (framework 0.45.0).

        The user's decision of 2026-12-06 (PROJECT.md D115): "After an episode, a repairing or adapting Actor may
        inspect shared-function calls and recorded returns for the development runs already handed to that session.
        Use the Actor's existing run names and the corresponding frozen versions. If only entry is known, say so.
        Preserve the running program's observation boundary." The runs are the ones the session is handed anyway,
        each under the name it has in the workspace, with the frozen program and the version of the library that
        ran. The record was made beside the program while it ran and gave it nothing; it is handed to the session
        afterwards. Returned: the text, and what was told of each run, for the cycle's record.
        """
        told, logged = [], []
        for run in runs:
            info = state["runs"].get(run)
            if info is None:
                continue
            record = self.calls_record(run) if info.get("valid") else {"rows": None, "source": None}
            program = self.program_of(info["session"])
            version = self.version_name(state, info["package"])
            what = f"the program in `previous/`, as it was frozen (session {program})" if program == part else f"another frozen version of this program (session {program})"
            where = (f"version {version} of the library" if version else "a version of the library that was not released") + (", which is what `package/` holds" if info["package"] == package and not adaptation else "")
            functions = sorted(library.package_functions(self.package_dir(info["package"])))
            told.append({"run": names.get(run, run), "program": f"{what}, with {where}", "library": version or info["package"], "rows": record["rows"], "source": record["source"], "valid": bool(info.get("valid")),
                         "library_defines_functions": bool(functions)})
            shown = shared_calls.state(record["rows"])
            logged.append({"run": run, "as": names.get(run, run), "program": program, "library": info["package"], "library_version": version, "record": shown["record"], "on": shown["on"], "complete": shown["complete"],
                           "entries": len(shared_calls.calls(record["rows"])), "functions_of_the_library": len(functions)})
        return shared_calls.actor_text(told, adaptation=adaptation), logged

    def start_reading(self, state: Mapping[str, Any], *, route: str | None, entry: str, original: str | None, copy: str | None, eligible_by: str | None, identity: str | None = None) -> dict[str, Any]:
        """One start of a check about an entry, read by the one rule (:func:`friday_agent.cycle_five.matched_reading`) from the runs on record (framework 0.43.3; CPU).

        ``original`` and ``copy``: the run of the program as it is frozen and of the copy (or of the program with the
        candidate), or None. ``identity``: the identity of the code of the entry the reading is to speak for; a run
        of the copy in which the entry was of other code shows nothing of this code.
        """
        side = lambda run: None if run is None else {"run": run, "valid": bool((state["runs"].get(run) or {}).get("valid")), "met": self.met(state, run) if (state["runs"].get(run) or {}).get("valid") else None,  # noqa: E731
                                                     "session": (state["runs"].get(run) or {}).get("session")}
        execution = self.entry_execution(state, entry, copy)
        if identity is not None and execution.get("state") == cycle_five.EXECUTION[0] and execution.get("implementation") != identity:
            execution = {"state": cycle_five.EXECUTION[2], "why": "the entry that ran in that run was of other code than the version this record is about", "implementation": execution.get("implementation")}
        return cycle_five.matched_reading(route=route, eligible_by=eligible_by, original=side(original), copy=side(copy), execution=execution)

    def five_pairs(self, state: Mapping[str, Any], *, skill: str) -> list[dict[str, Any]]:
        """The matched runs of every check of the cycle about one entry, check by check and start by start, with the copy's run as it stands after a repair (framework 0.43.3).

        The fourth version read them as one table by task and case, so a scene of a request to the Proposer and a
        start of a replacement check stood in one calculation. Each row keeps the check it is of and that check's
        route, and the earlier run that made a start of a replacement check eligible.
        """
        from friday_agent import cycle_four

        curation, book = state["curation"], state.get("pilot") or {}
        waiting, repair = state.get("awaiting_validation") or {}, book.get("repair") or {}
        replaced: dict[str, str] | None = None
        repaired_task = None
        if waiting.get("rechecked"):
            replaced = {run["of"]: run["name"] for run in (waiting.get("recheck") or {}).get("runs") or ()}
        elif repair.get("kind") == cycle_four.REPAIR_KINDS[1] and repair.get("retested"):
            replaced, repaired_task = {run["of"]: run["name"] for run in repair.get("runs") or ()}, repair["task"]
        found = []
        for check, result in sorted((curation.get("results") or {}).items()):
            if result.get("skill") != skill:
                continue
            sides: dict[tuple[str, str], dict[str, str]] = {}
            for run in result.get("runs") or ():
                if run.get("name") and run.get("valid") is not False and run.get("version") in ("candidate", "published"):
                    sides.setdefault((run["task"], run["case"]), {})[run["version"]] = run["name"]
            for (task, case), side in sorted(sides.items()):
                candidate, before = side.get("candidate"), None
                if candidate is not None and replaced is not None and (repaired_task is None or task == repaired_task):
                    before, candidate = candidate, replaced.get(candidate)
                found.append({"check": check, "route": result.get("route"), "task": task, "start": case, "published": side.get("published"), "candidate": candidate,
                              **({"candidate_before_the_repair": before} if before is not None else {}), "eligible_by": ((result.get("eligible") or {}).get(f"{task}|{case}") or {}).get("run")})
        return found

    def five_evidence(self, state: Mapping[str, Any], *, item: str, name: str, identity: str) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        """What the matched runs of a round show of its item, task by task and claim by claim, with the matched runs behind it (framework 0.43.3; CPU).

        Every start of every check about the entry is read by the one rule (:meth:`start_reading`); the readings of
        a task are told claim by claim (:func:`friday_agent.cycle_five.task_evidence`). A task whose replacement
        verification is pending for want of an eligible case is told as such, also when a scene of a challenge was
        run in it: a challenge is no replacement check.
        """
        book = state.get("pilot") or {}
        by_task: dict[str, list[dict[str, Any]]] = {}
        pairs: list[dict[str, Any]] = []
        for row in self.five_pairs(state, skill=name):
            reading = {**self.start_reading(state, route=row["route"], entry=name, original=row["published"], copy=row["candidate"], eligible_by=row["eligible_by"], identity=identity), "start": row["start"], "check": row["check"]}
            by_task.setdefault(row["task"], []).append(reading)
            pairs.append({"task": row["task"], "start": row["start"], "check": row["check"], "route": row["route"], "claim": reading["claim"], "reading": reading["state"], "why": reading["why"],
                          "parent_ok": reading["original_met"], "candidate_ok": reading["copy_met"], "parent_missing": row["published"] is None, "eligible_by": row["eligible_by"], "execution": reading["execution"],
                          "runs": {"published": row["published"], "candidate": row["candidate"], **({"candidate_before_the_repair": row["candidate_before_the_repair"]} if "candidate_before_the_repair" in row else {})}})
        pending = {told["task"]: told["why"] for told in book.get("replacement_pending") or () if told.get("item") == item}
        evidence = {}
        for task in sorted({*by_task, *pending}):
            readings = by_task.get(task, [])
            evidence[task] = {**cycle_five.task_evidence(readings, pending=pending.get(task)), "starts": sorted({told["start"] for told in readings if told["claim"] == cycle_five.CLAIMS[0] and told.get("copy")}),
                              "copy_runs_made": len({told["copy"] for told in readings if told.get("copy")}), "rule": "friday_agent.cycle_five.matched_reading"}
        return evidence, pairs

    def trace_shows(self, state: Mapping[str, Any], entry: str, runs: Sequence[str]) -> list[dict[str, Any]]:
        """What the public record of each named run shows of one entry of the library (:meth:`entry_execution`): observed, not executed where other evidence shows it, or undetermined."""
        found = []
        for run in runs:
            told = self.entry_execution(state, entry, run if run in state["runs"] else None)
            found.append({"run": run, "state": told["state"], "why": told["why"]})
        return found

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
                # Framework 0.43.2 (PROJECT.md D112): "Check both that the function actually took over the intended responsibility and that
                # the episode preserved its success and quality." Two readings of one start, kept apart: what the record of the copy's
                # run shows of the entry, and whether the copy kept the task completed with both principles met where the program did.
                # Framework 0.43.3 (PROJECT.md D113): both readings by the one rule every part of the loop uses (:meth:`start_reading`). What the
                # record shows of the entry is observed, not executed, or undetermined; the replacement is preserved only from an eligible
                # start with both runs of this check completing the task with both principles met, and a scene of a request is told as a challenge.
                row["eligible_by"] = ((result.get("eligible") or {}).get(f"{task}|{case}") or {}).get("run")
                named = lambda told: told.get("name") if (told and told.get("name") in state["runs"]) else None  # noqa: E731
                row["reading"] = self.start_reading(state, route=result.get("route"), entry=result.get("skill"), original=named(side.get("published")), copy=named(side.get("candidate")), eligible_by=row["eligible_by"])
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
                if row.get("eligible_by"):
                    # Framework 0.43.2: "a previously successful original may fail when rerun. Preserve that result and route it appropriately."
                    # The route is the one above, whichever it is; the record also says that the program had completed this start before.
                    entry["completed_before"] = row["eligible_by"]
                late["found"].append(entry)
                self.log().add("late_counterexample", chosen_by="rule", evidence=[name], check=check, route=result.get("route"), task=task, start=case, program=info["session"], library=info["package"], signs=original["signs"],
                               the_copy=copy, goes_to_the_actor=name in pending, why_not=entry["why"],
                               **({"the_program_had_completed_this_start_before": row["eligible_by"], "both_runs_stay_on_record": True} if row.get("eligible_by") else {}),
                               what="a run of a check that ran the program of the task as it was frozen, with the library it was frozen with, shows a sign: the counterexample is the program's own")
            if rows:
                self.log().add("attribution_recorded", chosen_by="rule", evidence=sorted({side["run"] for row in rows for side in (row["original"], row["copy"]) if side and side.get("run")}), check=check,
                               starts=[{key: row[key] for key in ("task", "start", "attribution")} for row in rows], rule="friday_agent.cycle_five.attribution")
                if result.get("route") == "evaluator":
                    self.log().add("replacement_read", chosen_by="rule", evidence=sorted({side["run"] for row in rows for side in (row["original"], row["copy"]) if side and side.get("run")}), check=check, about=result.get("skill"),
                                   activity=cycle_five.ACTIVITIES[0], selected_by=f"curator:{result.get('asked_in')}", rule="friday_agent.cycle_five.matched_reading",
                                   starts=[{**{key: row[key] for key in ("task", "start", "eligible_by", "attribution")}, "original": (row["original"] or {}).get("run"), "copy": (row["copy"] or {}).get("run"),
                                            "the_entry_in_the_copys_run": row["reading"]["execution"], "why_of_that": row["reading"]["execution_why"], "replacement": row["reading"]["state"], "why": row["reading"]["why"]} for row in rows],
                                   what="two readings of each start, kept apart: what the record of the copy's run shows of the entry (observed, not executed, or undetermined), and whether the replacement preserved the task "
                                        "(an eligible start, and the program as it is frozen and the copy both completing the task with both principles met in these two runs); a run supports the claim it shows something of, and no other")
                elif result.get("route") == "proposer":
                    self.log().add("challenge_read", chosen_by="rule", evidence=sorted({side["run"] for row in rows for side in (row["original"], row["copy"]) if side and side.get("run")}), check=check, about=result.get("skill"),
                                   activity=cycle_five.ACTIVITIES[1], selected_by=f"proposer:{result.get('answered_by')}", rule="friday_agent.cycle_five.matched_reading",
                                   starts=[{**{key: row[key] for key in ("task", "start", "attribution")}, "original": (row["original"] or {}).get("run"), "copy": (row["copy"] or {}).get("run"),
                                            "the_entry_in_the_copys_run": row["reading"]["execution"], "why_of_that": row["reading"]["execution_why"], "in_the_challenge": row["reading"]["state"], "why": row["reading"]["why"]} for row in rows],
                                   what="the scenes of the Curator's request, read by the same rule and told as a challenge: what happened in each scene; none of them is a replacement check")
        if pending:
            late["pending"] = sorted({*late["pending"], *pending})
            state["unseen"] = sorted({*(state.get("unseen") or ()), *pending})

    def part_runs(self, state: Mapping[str, Any], part: str) -> list[dict[str, Any]]:
        """The valid runs on record of one version of the program of the learning task with the published library, oldest first, each with its start and its signs."""
        label = self.published_label(state)
        found = []
        for run in self.recorded(state):       # framework 0.43.3: the order of recording, not the order of the names
            info = state["runs"][run]
            if info["task"] == self.task and info["valid"] and info["session"] == part and info["package"] == label:
                found.append({"run": run, "handed": info.get("handed_case") or info["case"], "cases": info["cases"], "case": info["case"], "signs": self.signs_of(state, run)})
        return found

    def scene_key(self, state: Mapping[str, Any], run: str) -> tuple[str, str, str]:
        """The scene a run began from, as one key: a registered development start as it is (whether the run is of that case or of a trial that runs from it unchanged), or the case of a scene of its own (framework 0.43.3)."""
        info = state["runs"][run]
        # Framework 0.45.2: the catalog's name beside a run of another task is a name of that task's catalog, which the trials of this
        # cycle may bear as well (the neutral names are the same in every cycle). A trial of this cycle is read for a run of its task only.
        trial = (state["trials"].get(info.get("handed_case") or "") or {}) if info["task"] == self.task else {}
        if trial.get("start") and not trial.get("operations") and trial.get("scene") is None:
            return (info["task"], "start", str(trial["start"]))
        listed = self.reg()["cases"].get(info["task"]) or {}
        if info["case"] in listed and listed[info["case"]]["cases"] == info["cases"] and info["case"] not in state["trials"]:
            return (info["task"], "start", str(info["case"]))
        return (info["task"], str(info["cases"]), str(info["case"]))

    def trial_scene_key(self, state: Mapping[str, Any], handed: str) -> tuple[str, str, str] | None:
        """The scene a trial runs from, as the key :meth:`scene_key` gives a run of it (framework 0.45.0): a development start as it is, or the case of the scene the host made for it; None for a name that is no trial."""
        trial = state["trials"].get(handed)
        if not trial:
            return None
        task = str(trial.get("task") or self.task)
        if trial.get("start") and not trial.get("operations") and trial.get("scene") is None:
            return (task, "start", str(trial["start"]))
        return (task, str(trial["cases"]), str(trial["case"]))

    def five_handed(self, state: Mapping[str, Any], handed_runs: Sequence[str], *, every_start: bool, triggers: Sequence[str] = ()) -> tuple[list[str], dict[str, dict[str, str]]]:
        """The runs a revision of the fifth version is handed, and what is said of them beside their records.

        One run stands for each start of each program. Framework 0.43.3 (the user, 2026-12-06, PROJECT.md D113: "bind
        the repair request to the actual triggering run, its frozen program, and the library it used. Keep the
        earlier success as comparison evidence."): where a run that called the session (``triggers``, what the fixed
        rule names as the records of its step) is among the runs from a start, that run stands for the start,
        whatever else is on record from it; otherwise the run that was put on record last, by the order of recording.
        0.43.0 to 0.43.2 took "the newest" from the order of the names in the saved state, so an earlier success
        could stand for the start in the place of the failure that called the session.

        Beside a run that called the session and shows a sign, the newest earlier valid run of the same program
        from the same scene that shows none is handed as well, under a name of its own, as comparison evidence.
        Returned: the runs in the order of recording, and for the runs something is said of: ``{run: {"name": the
        name it is given under}}`` for a run that called the session, with ``"beside"`` (the run it is kept beside)
        for an earlier run. With ``every_start`` every start the program that runs has a valid run from is among them.

        Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Each triggering failure should keep its run ID,
        frozen program, library and permitted feedback. One Actor retest from the shared start can serve both
        failures."): every run that called the session is handed. 0.43.3 let one run stand for each start, so of
        two checks that made the same frozen program fail from one start only the later failure reached the Actor.
        The first of them, by the order of recording, is given under the name of its start; each further one under
        that name with its number, and ``"again"`` names the first.
        """
        wanted = list(handed_runs) + ([item["run"] for item in self.part_runs(state, state["part"])] if every_start else [])
        order = self.recorded(state)
        calling = [run for run in triggers if run in state["runs"]]
        by_start: dict[tuple[str, str, str], list[str]] = {}
        for run in sorted(set([*wanted, *calling]), key=order.index):
            info = state["runs"][run]
            by_start.setdefault((info["session"], info["cases"], info["case"]), []).append(run)
        chosen: list[str] = []
        said: dict[str, dict[str, str]] = {}
        for runs in by_start.values():
            called = [run for run in runs if run in calling]
            chosen += called if called else runs[-1:]
            for number, run in enumerate(called, start=1):
                base = state["runs"][run]["handed_as"]
                said[run] = {"name": base} if number == 1 else {"name": f"{base}-{number}", "again": called[0]}
        for run in [run for run in chosen if run in calling]:
            info = state["runs"][run]
            if not info["valid"] or not self.signs_of(state, run):
                continue
            key = self.scene_key(state, run)
            before = [other for other in order[:order.index(run)] if other not in chosen and state["runs"][other]["valid"] and state["runs"][other]["session"] == info["session"] and state["runs"][other]["package"] == info["package"]
                      and state["runs"][other]["kind"] != "publication" and self.scene_key(state, other) == key and not self.signs_of(state, other)]
            if before:
                earlier = before[-1]
                taken = {state["runs"][other]["handed_as"] for other in chosen if other not in said} | {told["name"] for told in said.values()}
                alias = state["runs"][earlier]["handed_as"] if state["runs"][earlier]["handed_as"] not in taken else f"{state['runs'][earlier]['handed_as']}-before"
                chosen.append(earlier)
                said[earlier] = {"name": alias, "beside": run}
        return sorted(chosen, key=order.index), said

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
        # Framework 0.43.3: which records the Actor's session was handed for each counterexample, and under which names: the way from the
        # failure to the revision, for the Curator (`verification/original_program.md`) and for the record.
        opened = state.get("open_session") or {}
        names, beside = dict(opened.get("names") or {}), dict(opened.get("beside") or {})
        called_by = [run for run in opened.get("called_by") or () if run in state["runs"]]
        for entry in late["found"]:
            if entry["run"] in late["pending"]:
                given = []
                if entry["run"] in names:
                    # Framework 0.44.0: every failure that called the session was handed. Each counterexample is told with its own run, and
                    # with the other runs the session was handed from the same scene: a further failure, and an earlier run kept beside one.
                    scene = self.scene_key(state, entry["run"])
                    others = [run for run in called_by if run != entry["run"] and self.scene_key(state, run) == scene]
                    kept = [run for run, of in beside.items() if of == entry["run"] or of in others]
                    given = [{"run": entry["run"], "name": names[entry["run"]], "called": True}, *[{"run": run, "name": names.get(run), "called": True, "another_failure_from_this_start": True} for run in others],
                             *[{"run": run, "name": names.get(run), "beside": True} for run in kept]]
                entry["revision"] = {"session": session, "library": label, "kept": session is not None, "why": why, **({"given": given, "given_in": opened.get("session")} if given else {})}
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
            return self.newest(state, [run for run, info in state["runs"].items() if info["valid"] and (info["session"], info["cases"], info["case"]) == (session, cases, case)])

        # Framework 0.43.3: the run that called the revision is the run of the version before that its start is told by, whatever else
        # that version has on record from the start; an earlier run of it from the same start that showed no sign is told beside it.
        # Framework 0.44.0 (PROJECT.md D114): each counterexample is read with its own failing run. Where two checks made the same program
        # fail from one start, 0.43.3 told both against the later failure; the one retest of the revision from that start serves both.
        entries = [entry for entry in late["found"] if (entry.get("revision") or {}).get("session") == retest["session"] and entry["run"] in state["runs"]]
        calling: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for entry in entries:
            calling.setdefault((state["runs"][entry["run"]]["cases"], state["runs"][entry["run"]]["case"]), []).append(entry)

        def sides_of(own: Mapping[str, Any] | None) -> list[dict[str, Any]] | None:
            sides = []
            for handed, cases, case in retest["tests"]:
                failures = calling.get((cases, case)) or []
                called = own if any(own is entry for entry in failures) else (failures[-1] if failures else None)
                before, after = told(called["run"] if called else newest(retest["parent"], cases, case)), told(newest(retest["session"], cases, case))
                if after is None:
                    return None     # a run of the revision is still to come
                sides.append({"start": handed, "failed_before": bool(before and before["signs"]), "before": before, "after": after,
                              **({"called_the_revision": True} if called else {}), **({"completed_before": told(called["completed_before"])} if called and called.get("completed_before") in state["runs"] else {}),
                              **({"failures_from_this_start": [entry["run"] for entry in failures], "one_retest_serves_them": True} if len(failures) > 1 else {})})
            return sorted(sides, key=lambda side: (not side["failed_before"], side["start"]))      # the failing start first, then the starts the version before had completed

        sides = sides_of(None)
        if sides is None:
            return
        retest["read"] = True
        still = [side["start"] for side in sides if side["after"]["signs"]]
        lost = [side["start"] for side in sides if side["after"]["signs"] and not side["failed_before"]]
        for entry in entries:
            entry["sides"] = sides_of(entry)
            entry["revision"]["why"] = ("The revision shows no sign from any of these starts." if not still else
                                        f"The revision still shows a sign from: {', '.join(still)}." + (f" Of these the version before it had completed: {', '.join(lost)}." if lost else ""))
        self.log().add("late_revision_tested", chosen_by="rule", evidence=[side["after"]["run"] for side in sides], revision=retest["session"], parent=retest["parent"], library=state["published"],
                       starts=[{"start": side["start"], "failed_before": side["failed_before"], "before": (side["before"] or {}).get("run"), "signs_before": (side["before"] or {}).get("signs"), "after": side["after"]["run"], "signs_after": side["after"]["signs"],
                                **({"failures_that_called_the_revision": list(side["failures_from_this_start"]), "one_retest_serves_them": True} if side.get("failures_from_this_start") else {})} for side in sides],
                       still_shows_a_sign_from=still, lost_a_start_the_version_before_completed=lost, counterexamples=[{"run": entry["run"], "check": entry.get("check"), "start": entry["start"]} for entry in entries],
                       what="the revision of the program after a late counterexample was run from the failing start and from every start the version before it had a valid run from; both versions stay on record"
                            + ("; one run of the revision from a start serves every failure that called for it from that start" if any(len(found) > 1 for found in calling.values()) else ""))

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
        connection = request.get("connection")
        told: dict[str, Any] = {
            "check": check, "about": request["about"], "question": request["question"], "explanations": list(result.get("explanations") or ()), "would_change": request["would_change"], "made_at": request.get("made_at"),
            # Framework 0.43.2: the item the request belongs to, and what ties another entry to it.
            "item": request.get("item"), "connection": None if not connection else {**connection, "shows": self.trace_shows(state, request["about"], connection.get("trace") or ())},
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
                scenes[name] = {"kind": scene["kind"], "how": how, "start": scene["start"], "handed_as": (frozen.get("trials") or {}).get(name), "condition": scene["condition"],
                                "saw": scene.get("shows") or (scene.get("observed") or {}).get("saw"), "establishes": establishes}
            told["pair"] = {"status": pair["status"], "native": list(pair["native"]), "constructed": pair["constructed"], "differs": pair["differs"], "why": pair["why"],
                            "supports": pair["supports"], "frozen": {"program": frozen["program"], "library": frozen["library"]} if frozen else None, "why_not": pair.get("unanswered"), "scenes": scenes,
                            "selections": [dict(choice) for choice in pair.get("selections") or ()], "no_alternative": pair.get("no_alternative")}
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
            return {"step": "session", "role": "proposer", "trigger": cycle_five.QUALIFICATION_TRIGGER, "records": [], "pair": pair["id"], **({"corrects": refused["session"]} if refused.get("role") == "proposer" and refused.get("pair") == pair["id"] else {}),
                    # Framework 0.43.2: a pair of two development starts whose first choice did not establish both conditions waits for its one reselection.
                    **({"reselection": True, "why": "the looks at the starts first chosen do not both establish their conditions: the question is open for its one reselection, and nothing is placed"} if pair["constructed"] is None else {})}
        late = book.get("late") or {}
        if late.get("pending") and state.get("unseen") and not state.get("open_session"):
            correcting = refused.get("role") == "actor" and not late.get("corrected")
            if self.five_terms()["late_revisions"] - int(late.get("revisions", 0)) + (1 if correcting else 0) > 0:
                return {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": list(state["unseen"]), "phase": "late", **({"corrects": refused["session"]} if correcting else {})}
        return None

    def five_after_runs(self, state: dict[str, Any]) -> None:
        """What the fifth version reads when no run is due any more (CPU)."""
        self.judge_ordinary(state)
        self.ordinary_reruns_read(state)      # framework 0.43.2: the host's own check of a revision, from the same ordinary start
        self.judge_late(state)
        self.pairs_read(state)
        self.pairs_revised_read(state)      # framework 0.44.0: what a revision did from the scenes of a pair, told for its own version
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
            # Framework 0.52.0: under the second account a placement is realised by the outline of a thing, and what did not hold is told.
            by_outline = self.operations().account == 2
            realised = (cycle_five.realise_placed if by_outline else cycle_five.realise_relational)(world, trial, ladder=self.five_terms()["ladder"])
            told = {"trial": trial, "refusals": realised["refusals"], "scene": None}
            if by_outline and trial.get("during") and not realised["refusals"]:
                # The registered perturbation that makes the change, with the simulator's names of its things: written when the trial is scheduled.
                told["during_spec"] = cycle_five.during_spec(trial["during"], simulator_name=world.simulator_name, note=f"the learning cycle {self.tag}: the one change the Proposer asked the host to make during the episode of the trial {trial['name']} ({label})")
            if not realised["refusals"] and trial.get("placements"):
                path = self.scenes / f"{label}-{trial['name']}.npy"
                np.save(path, np.stack([realised["state"] if by_outline else world.state()]), allow_pickle=False)
                os.chmod(path, 0o600)
                told["scene"] = {"file": str(path), "sha256": _sha(path)}
            found[trial["name"]] = told
            host_only[trial["name"]] = {"trial": trial, "placed": realised["placed"], "facts": realised["facts"], "operations_of_the_simulator": realised["operations"], "tried": realised["tried"], "told_to_the_role": realised["refusals"], "scene": told["scene"],
                                        **({"by_outline": True, "shift_checked": realised.get("shift"), "during_spec": told.get("during_spec")} if by_outline else {})}
        (self.cycle / "feasibility").mkdir(exist_ok=True)
        kept = "the places the host tried are told to no role; which of its checks did not hold is told" if self.operations().account == 2 else "the places the host tried and why a scene did not stand are told to no role"
        (self.cycle / "feasibility" / f"{label}.json").write_text(json.dumps({"purpose": purpose, "host_only": kept, "trials": host_only}, indent=1), encoding="utf-8")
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
                "differs": told["differs"], "why": told["why"], "supports": told["supports"], "attempts": [], "retries_left": terms["pair_retries"], "status": None, "frozen": None, "sessions": [],
                # Framework 0.43.2: every choice of the starts of a pair of two development starts, in order, and the reselections the question still has.
                "selections": [], "reselections_left": terms["reselections"] if constructed is None else 0}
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
                scenes[name]["observed"] = {key: said[key] for key in ("saw", "establishes", "missing") if said.get(key)}
            pair["selections"].append(self.selection(pair, session))
            self.pair_settle(state, pair, scenes=cycle_five.native_scenes(told["observed"]), retry=None, session=session, said_in="its proposal: both scenes are development starts as they are, and it says what it saw in the look at each")
        else:
            self.pair_attempt(state, pair, placement=scenes[constructed]["placement"], what="the first set-up of the scene", reason=None)
        return pair

    @staticmethod
    def selection(pair: Mapping[str, Any], session: str) -> dict[str, Any]:
        """One choice of the starts of a pair of two development starts, as it stands: by trial, the start and what its session said of the look at it."""
        return {"n": len(pair.get("selections") or ()) + 1, "session": session, "at": time.time(),
                "scenes": {name: {"start": scene["start"], **{key: (scene.get("observed") or {}).get(key) for key in ("saw", "establishes", "missing") if (scene.get("observed") or {}).get(key)}} for name, scene in pair["scenes"].items()}}

    def pair_reselect(self, state: dict[str, Any], pair: dict[str, Any], handed: Mapping[str, Any], session: str) -> None:
        """Take the one reselection of a pair of two development starts (framework 0.43.2; CPU): the question and the conditions stay, nothing is placed, and the fixed rule is applied to the pair as it then stands.

        The user's third decision of 2026-12-05 (PROJECT.md D112): "Allow one reselection from the same registered
        development pool. The Proposer may keep a suitable control and replace the challenge, keep a suitable challenge
        and replace the control, or replace both. No object is moved. ... If the new pair qualifies, freeze it and
        proceed. If it still does not qualify, or no suitable alternative exists, record the question as `unanswered`."
        """
        pair["reselections_left"] -= 1
        if "none" in handed:
            pair["no_alternative"] = handed["none"]
            pair["selections"].append({"n": len(pair["selections"]) + 1, "session": session, "at": time.time(), "none": handed["none"], "scenes": {}})
            self.log().add("pair_reselected", chosen_by=f"proposer:{session}", evidence=[], pair=pair["id"], for_check=pair["for_check"], none=handed["none"], reselections_left=pair["reselections_left"],
                           what="at the one reselection of the question its session named no other development start; the question and the conditions stayed as they were stated, and nothing was placed")
            self.pair_unanswered(state, pair, why=f"at the one reselection of the question its session named no other development start: {handed['none']}")
            return
        looks = self.reg()["starts"]["development"]
        before = {name: scene["start"] for name, scene in pair["scenes"].items()}
        for name, start in handed["starts"].items():
            scene = pair["scenes"][name]
            if start != scene["start"]:
                said = handed["observed"][name]
                scene.update(start=start, look=looks[start]["look"], qualified=None, shows=None, observed={key: said[key] for key in ("saw", "establishes", "missing") if said.get(key)})
        pair["selections"].append(self.selection(pair, session))
        replaced = sorted(name for name in before if pair["scenes"][name]["start"] != before[name])
        self.log().add("pair_reselected", chosen_by=f"proposer:{session}", evidence=[pair["scenes"][name]["look"] for name in replaced], pair=pair["id"], for_check=pair["for_check"], starts_before=before,
                       starts={name: scene["start"] for name, scene in pair["scenes"].items()}, replaced=replaced, kept=sorted(name for name in before if name not in replaced),
                       observed={name: dict(pair["scenes"][name]["observed"]) for name in replaced}, reselections_left=pair["reselections_left"],
                       what="the starts of the pair chosen again, once, from the same development starts; the question and the conditions are as they were stated with the first choice, and nothing was placed")
        self.pair_settle(state, pair, scenes=cycle_five.native_scenes({name: scene["observed"] for name, scene in pair["scenes"].items()}), retry=None, session=session, said_in=f"session {session}, at the one reselection of the question")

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
        pair["attempts"].append({"n": number, "trial": name, "what": what, "placement": dict(placement), "reason": reason, "result": "set_up" if stands else "the_host_could_not_set_it_up", "label": label, "at": time.time(),
                                 **({"told": list(realised["refusals"])} if self.operations().account == 2 else {})})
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
        reselecting = pair["constructed"] is None      # framework 0.43.2: both scenes are development starts as they are, and the starts are chosen again once
        lines = ["# What the host says of each scene of the pair", ""]
        for name, scene in sorted(pair["scenes"].items()):
            if scene["native"] and reselecting:
                said = scene.get("observed") or {}
                lines += [f"- `{name}` ({scene['kind']}): the development start `{scene['start']}` as it is. Its look is `starts/{scene['start']}/`.",
                          f"  - What a look at it has to show, as you stated it: {scene['condition']}", f"  - What you said you saw: {said.get('saw')}",
                          f"  - Whether you said that establishes the condition: `{said.get('establishes')}`.", *([f"  - What you said is missing: {said['missing']}"] if said.get("missing") else [])]
            elif scene["native"]:
                lines.append(f"- `{name}` ({scene['kind']}): the development start `{scene['start']}` as it is. Its look is `starts/{scene['start']}/`.")
            elif scene["set_up"]:
                # Framework 0.43.1: what the host did is told as it is. One thing was moved; more than one relation may have changed with it.
                lines.append(f"- `{name}` ({scene['kind']}): made from a copy of the development start `{scene['start']}`. The host moved one thing, `{(scene.get('placement') or {}).get('place')}`, by the placement you asked for, and nothing else. "
                             f"The move may have changed several relations of place or of visibility at once. Its look is `pair/{name}/`.")
                write_observation(self.public / scene["look"], workspace / "pair" / name)
            else:
                # Framework 0.52.0: under the second account the session is told which of the host's checks did not hold, as its proposal's session would be.
                said = next((attempt.get("told") for attempt in reversed(pair["attempts"]) if attempt["trial"] == name and attempt.get("told")), None)
                lines.append(f"- `{name}` ({scene['kind']}): " + (" ".join(text.split(": ", 1)[1] for text in said) if said else cycle_five.coarse_refusal(name).split(": ", 1)[1] + "."))
        lines += ["", (f"Nothing was placed and nothing was run. Reselections left for this question: {pair['reselections_left']}." if reselecting else
                       f"Placement attempts made for the scene that is made: {len(pair['attempts'])}. Further attempts left for this pair: {pair['retries_left']}."), ""]
        (workspace / "pair" / "status.md").write_text("\n".join(lines), encoding="utf-8")
        for name, start in registered["starts"]["development"].items():
            write_observation(self.public / start["look"], workspace / "starts" / name)
        text = (cycle_five.reselection_text(allowance_tokens=registered["allowances_tokens"]["proposer"], operations=self.operations()) if reselecting else
                cycle_five.qualification_text(left=pair["retries_left"], allowance_tokens=registered["allowances_tokens"]["proposer"], operations=self.operations(),
                                              **({"scene_account": self.scene_account()} if self.proposer_harness == 2 else {})))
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
                **({"reselection": True, "reselections_left": pair["reselections_left"]} if reselecting else {}),
                "session_prompts": {"system": learning_cycle.PROPOSER_SYSTEM, "prompt": learning_cycle.PROMPT}, "framework_version": learning_cycle.FRAMEWORK_VERSION, "workspace": str(workspace), "time": time.time(),
                "files": learning_cycle._close(workspace)}
        learning_cycle._private_json(session_dir / "handover.json", told)
        self.log().add("trigger", chosen_by="rule", evidence=[], role="proposer", trigger=cycle_five.QUALIFICATION_TRIGGER, session=session, corrects=corrects, pair=pair["id"])
        state["sessions"]["proposer"].append(session)
        state["open_session"] = {"role": "proposer", "session": session, "trigger": cycle_five.QUALIFICATION_TRIGGER, "pair": pair["id"], "check": pair["for_check"], "corrects": corrects}
        pair["sessions"].append(session)
        self.save(state)
        return {"session": session, "trigger": cycle_five.QUALIFICATION_TRIGGER, "pair": pair["id"], "files": len(told["files"]), "retries_left": pair["retries_left"], **({"reselection": True, "reselections_left": pair["reselections_left"]} if reselecting else {})}

    def pair_take(self, session: str) -> dict[str, Any]:
        """Read what a session said of the scenes of its pair (CPU): the pair is frozen, given its one further attempt, or put on record as ``unanswered``."""
        state = self.load()
        opened = state["open_session"]
        if opened["session"] != session or opened.get("trigger") != cycle_five.QUALIFICATION_TRIGGER:
            raise self._refused(f"session {session} is not the open session of a pair")
        pair = self.pair_of(state, opened["pair"])
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), cycle_five.PAIR_FILE)
        reselecting = pair["constructed"] is None      # framework 0.43.2
        if reselecting:
            refusals = unread or cycle_five.reselection_refusals(handed, chosen={name: scene["start"] for name, scene in pair["scenes"].items()}, said={name: scene.get("observed") or {} for name, scene in pair["scenes"].items()},
                                                                 starts=self.operations().starts)
        else:
            refusals = unread or cycle_five.qualification_refusals(handed, trials=sorted(pair["scenes"]), constructed=pair["constructed"], set_up={name: bool(scene["set_up"]) for name, scene in pair["scenes"].items()},
                                                                 retries_left=pair["retries_left"], operations=self.operations())
        (self.cycle / "proposals").mkdir(exist_ok=True)
        state["open_session"] = None
        if refusals:
            (self.cycle / "proposals" / f"{session}.refusals.json").write_text(json.dumps(list(refusals), indent=1), encoding="utf-8")
            self.log().add("proposal_refused", chosen_by="host", session=session, refusals=list(refusals), pair=pair["id"])
            if opened.get("corrects"):
                state.pop("last_refused", None)
                self.pair_unanswered(state, pair, why=("what its session handed over at the one reselection of the question was refused by the static check, and so was its one correction" if reselecting else
                                                       "what its session said of the scenes was refused by the static check, and so was its one correction"))
            else:
                state["last_refused"] = {"role": "proposer", "session": session, "pair": pair["id"]}
            self.save(state)
            return {"session": session, "pair": pair["id"], "refusals": refusals, "status": pair["status"]}
        (self.cycle / "proposals" / f"{session}.json").write_text(json.dumps(handed, indent=1), encoding="utf-8")
        state.pop("last_refused", None)
        if reselecting:
            self.pair_reselect(state, pair, handed, session)
        else:
            self.pair_settle(state, pair, scenes=handed["scenes"], retry=handed.get("retry"), session=session, said_in=f"session {session}")
        self.save(state)
        return {"session": session, "pair": pair["id"], "refusals": [], "status": pair["status"], "retries_left": pair["retries_left"], "to_run": [run["name"] for run in state.get("to_run") or ()]}

    def pair_settle(self, state: dict[str, Any], pair: dict[str, Any], *, scenes: Mapping[str, Mapping[str, Any]], retry: Mapping[str, Any] | None, session: str, said_in: str) -> None:
        """Apply the fixed rule to what was said of the scenes of a pair (:func:`friday_agent.cycle_five.pair_after`)."""
        for name, said in scenes.items():
            pair["scenes"][name]["qualified"] = bool(said.get("qualifies"))
            pair["scenes"][name]["shows"] = said.get("shows")
        after = cycle_five.pair_after(scenes, retry=retry, retries_left=pair["retries_left"])
        reselect = after == "unanswered" and pair["constructed"] is None and pair.get("reselections_left", 0) > 0      # framework 0.43.2
        self.log().add("pair_qualified", chosen_by=f"proposer:{session}", evidence=[scene["look"] for scene in pair["scenes"].values() if scene.get("look")], pair=pair["id"], said_in=said_in,
                       scenes={name: {"qualifies": bool(said.get("qualifies")), "shows": said.get("shows"), **({"establishes": said["establishes"]} if said.get("establishes") else {})} for name, said in scenes.items()},
                       retry=None if retry is None else dict(retry), follows="reselection" if reselect else after)
        if after == "frozen":
            self.pair_freeze(state, pair)
        elif after == "retry":
            pair["retries_left"] -= 1
            host_failed = not pair["scenes"][pair["constructed"]]["set_up"]
            self.pair_attempt(state, pair, placement=retry["placement"], reason=str(retry["reason"]),
                              what="the one further attempt of the pair, after the host could not set the scene up" if host_failed else "the one further attempt of the pair, after its session could not find the condition in the look")
        else:
            missing = [name for name, said in scenes.items() if not said.get("qualifies")]
            if pair["constructed"] is None and pair.get("reselections_left", 0) > 0:
                # Framework 0.43.2 (the user, 2026-12-05, PROJECT.md D112): "If the first selected pair cannot establish the question's
                # conditions before the Actor runs, keep the original question and the conditions already stated. Record what was
                # missing from the observation. Allow one reselection from the same registered development pool." The question stays
                # open and counts as no question yet; nothing is run and nothing is placed.
                pair["status"] = cycle_five.PAIR_STATES[1]
                self.log().add("pair_reselection_open", chosen_by="rule", evidence=[pair["scenes"][name]["look"] for name in sorted(missing)], pair=pair["id"], for_check=pair["for_check"], question=pair["question"],
                               did_not_establish={name: {"start": pair["scenes"][name]["start"], "condition": pair["scenes"][name]["condition"], **{key: scenes[name].get(key) for key in ("establishes", "missing") if scenes[name].get(key)}, "saw": scenes[name].get("shows")} for name in sorted(missing)},
                               reselections_left=pair["reselections_left"], questions_asked_so_far=0, trials_executed=0,
                               what="the looks at the starts first chosen do not both establish their conditions: the question and the conditions stay as they were stated, and the starts may be chosen again once from the same development starts")
                return
            if pair["constructed"] is None:
                # Framework 0.43.1: two development starts as they are. Nothing was placed, so there is no placement to try again.
                said_of = ", ".join(f"`{name}` (its look was said to be `{scenes[name].get('establishes')}`)" for name in sorted(missing))
                again = len(pair.get("selections") or ()) > 1
                why = (f"the looks at the two development starts {'chosen again ' if again else ''}do not both establish their conditions: {said_of}; both scenes are starts as they are, so nothing was placed and no placement can be tried again"
                       + ("; the one reselection of the question is used" if again else ""))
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
            proposal = json.loads((self.cycle / "proposals" / f"{pair['proposer']}.json").read_text(encoding="utf-8"))
            # Framework 0.43.3 (the user, 2026-12-06, PROJECT.md D113: "The record should retain this as an unanswered retest of `q1`, with
            # the second independent question still available."): a proposal that tests an open question again uses no question of the
            # task when its trials run, and none when it ends before any run. 0.43.2 recorded such a pair as a new question.
            retests = proposal.get("retests")
            if retests is None:
                state["passes"] += 1
            else:
                next(item for item in book["questions"] if item["name"] == retests)["retested"] = pair["proposer"]
            book["questions"].append({"name": self.question_name(state, retests), "session": pair["proposer"], "question": proposal["question"], "assumption": proposal.get("assumption"), "exercises": list(proposal.get("exercises") or ()),
                                      "predicts": [dict(item) for item in proposal.get("predicts") or ()], "trials": {}, "retest_of": retests, "readings": [], "open": False, "pair": pair["id"], "unanswered": why,
                                      "selections": len(pair.get("selections") or ())})
            state["judged_pass"] = state["passes"]
            # The proposal was taken, and the development history the Curator is given tells it as such, with why none of its trials ran.
            self.log().add("proposal_accepted", chosen_by=f"proposer:{pair['proposer']}", evidence=list(proposal.get("evidence") or ()), decision="trial", question=proposal["question"], for_check=None,
                           trials={}, kinds={}, from_the_catalog={}, reason="a paired test whose comparison is `unanswered`: " + why)
            self.log().add("trial_refused", chosen_by="host", session=pair["proposer"], trial="-", refusals=["the comparison of this pair is `unanswered`, and neither of its trials was run: " + why])
        retest_of = None if for_check else book["questions"][-1].get("retest_of")
        self.log().add("pair_unanswered", chosen_by="rule", evidence=[], pair=pair["id"], for_check=for_check, why=why, attempts=pair["attempts"], trials_used=0,
                       # Framework 0.43.2 (PROJECT.md D112): "record one question asked and zero trials executed. Preserve the selection history".
                       # Framework 0.43.3: a retest of an open question is told as that, and counts as no question of the task.
                       # Framework 0.45.0: `questions_asked` is what this proposal added to the questions of the task, so a retest adds none.
                       questions_asked=0 if (retest_of or for_check) else 1, counts_as_a_question_of_the_task=not for_check and retest_of is None, retest_of=retest_of, questions_of_the_task_asked_so_far=int(state["passes"]),
                       trials_executed=0, selections=[dict(choice) for choice in pair.get("selections") or ()],
                       what="the comparison is `unanswered`: " + ("a retest of an open question, which uses no question of the task; " if retest_of else "one question asked, ") + "no run made, and no trial used")

    def pair_freeze(self, state: dict[str, Any], pair: dict[str, Any]) -> None:
        """Freeze a pair whose two scenes qualify, with its labels, and make the runs of the frozen program due (CPU): "Once both scenes qualify, freeze the pair and its labels, then run the same frozen Actor program on each"."""
        session, for_check = pair["proposer"], pair["for_check"]
        proposal = json.loads((self.cycle / "proposals" / f"{session}.json").read_text(encoding="utf-8"))
        # Framework 0.43.2: a trial runs from the start of its scene as it was last chosen (the one reselection of two development starts may have replaced it).
        trials = [{**trial, "start": pair["scenes"][trial["name"]]["start"], "placements": [pair["scenes"][trial["name"]]["placement"]] if pair["scenes"][trial["name"]]["constructed"] else []} for trial in proposal["trials"]]
        realised = {name: {"trial": next(trial for trial in trials if trial["name"] == name), "refusals": [], "scene": scene["scene"], "registered": None if scene["native"] else {"cases": scene["cases"], "case": scene["case"]}}
                    for name, scene in pair["scenes"].items()}
        names = self.trials_schedule(state, session, {**proposal, "trials": trials}, feasible=trials, realised=realised, refused={}, for_check=for_check, label=f"{self.tag}-{session}")
        if for_check:
            state["curation"]["proposals"][for_check] = proposal      # framework 0.43.1: what goes back to the Curator is the proposal as its session wrote it
        pair["status"] = cycle_five.PAIR_STATES[2]
        pair["frozen"] = {"at": time.time(), "program": state["part"], "library": state["published"], "trials": dict(names),
                          "scenes": {name: {"kind": scene["kind"], "native": scene["native"], "start": scene["start"], "handed_as": names[name], "scene_sha256": (scene.get("scene") or {}).get("sha256"), "look": scene.get("look")} for name, scene in pair["scenes"].items()}}
        if not for_check and self.pilot_book(state)["questions"] and self.pilot_book(state)["questions"][-1]["session"] == session:
            self.pilot_book(state)["questions"][-1].update(pair=pair["id"], selections=len(pair.get("selections") or ()))
        # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "check the adjacent log entries that disagree about whether the single `q2`
        # retest used an independent question slot"). The driver charged none: a proposal that tests an open question again leaves the count
        # of the task's questions as it was, and the entry of the question says so. This entry said `counts_as_a_question_of_the_task: true`
        # of every pair that is no check of the Curator, a retest among them (the entry of a pair that ends unanswered was corrected in
        # 0.43.3, this one was not). It was a line of the record and nothing read it; it now says what was charged.
        retest_of = None if for_check else proposal.get("retests")
        self.log().add("pair_frozen", chosen_by="rule", evidence=[scene["look"] for scene in pair["scenes"].values() if scene.get("look")], pair=pair["id"], for_check=for_check, program=state["part"], library=state["published"],
                       questions_asked=0 if retest_of else 1, counts_as_a_question_of_the_task=not for_check and retest_of is None, retest_of=retest_of, questions_of_the_task_asked_so_far=int(state["passes"]),
                       selections=[dict(choice) for choice in pair.get("selections") or ()],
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
                    runs[name] = {**self.run_told(state, self.newest(state, found)), "kind": pair["scenes"][name]["kind"]}
            if len(runs) != 2:
                continue
            pair["reading"] = cycle_five.pair_reading(runs)
            self.log().add("pair_read", chosen_by="rule", evidence=sorted(told["run"] for told in runs.values()), pair=pair["id"], **{key: pair["reading"][key] for key in ("sequence_differs", "executed", "equal_quality", "control_steps", "cost", "establishes_an_omission", "what")})

    def pairs_revised_read(self, state: dict[str, Any]) -> None:
        """When a revision of the program has been rerun from a scene of a frozen pair: what that revision did there, told for its own version (framework 0.44.0; CPU; no run is added). Once for a revision.

        The user (2026-12-06, PROJECT.md D114): "Attribute observations to the version that produced them. If only
        the revised challenge ran, report what that revision did in that scene. Keep the old control with the old
        program. An already required Actor regression may serve as the revised control if it ran the same frozen
        revision and satisfies `q2`'s original pairing conditions. The Curator may cite its original run ID. It keeps
        its Actor regression label, its episode and cost are counted once, and the citation neither consumes nor
        restores any Proposer allowance. If no existing regression qualifies, leave the revised comparison unanswered
        and proceed without adding a run to complete the pair."

        The two runs of the pair stay with the program the pair was frozen with. A run of a revision from one of
        the pair's scenes is a retest of that revision: it is the same frozen scene the pair was frozen with, so
        where the revision has a valid one from the control scene as well, the two are read together by the rule of
        a pair, and where it has none the comparison for the revision is ``unanswered``. Nothing is scheduled here.
        """
        if state.get("to_run"):
            return
        book = self.five_book(state)
        order = self.recorded(state)
        for pair in book["pairs"]:
            frozen = pair.get("frozen")
            if pair["status"] != cycle_five.PAIR_STATES[2] or pair["for_check"] or not frozen:
                continue
            trial_of = {handed: name for name, handed in frozen["trials"].items()}
            tests: dict[str, dict[str, list[str]]] = {}
            for run in order:
                info = state["runs"][run]
                if info["kind"] == "test" and info["task"] == self.task and info.get("handed_case") in trial_of and info["session"] != frozen["program"]:
                    tests.setdefault(info["session"], {}).setdefault(trial_of[info["handed_case"]], []).append(run)
            known = {told["program"] for told in pair.setdefault("revised", [])}
            first = {name: self.newest(state, [run for run, info in state["runs"].items() if info["valid"] and info["kind"] == "trial" and info.get("handed_case") == handed and info["session"] == frozen["program"]])
                     for name, handed in frozen["trials"].items()}
            # Framework 0.45.0 (the user, 2026-12-06, PROJECT.md D115: "Recognize an existing matched Actor regression and account for it once.
            # ... Check whether the frozen program, library, and actual initial scene match. For a rearranged scene, the placement matters as
            # well as the seed."). The scene each trial of the pair began from, as one key (:meth:`scene_key`): a development start as it is,
            # whatever name the pair gave it, or the scene the host made by a placement, which no development start is. 0.44.0 asked for a
            # run of the revision under the pair's own label, so the revision's retest from the same development start, made under that
            # start's name, was not recognised, and the comparison was told as lacking a control.
            scene_of = {name: key for name, key in ((name, self.trial_scene_key(state, handed)) for name, handed in frozen["trials"].items()) if key is not None}
            for program, by_trial in tests.items():
                if program in known:
                    continue
                runs = {name: self.newest(state, [run for run in found if state["runs"][run]["valid"]]) for name, found in by_trial.items()}
                runs = {name: run for name, run in runs.items() if run is not None}
                kinds = {name: pair["scenes"][name]["kind"] for name in frozen["trials"]}
                of_program = [run for run in order if state["runs"][run]["kind"] == "test" and state["runs"][run]["task"] == self.task and state["runs"][run]["session"] == program and state["runs"][run]["valid"]]
                package = state["runs"][next(iter(runs.values()))]["package"] if runs else (state["runs"][of_program[-1]]["package"] if of_program else None)
                cited: dict[str, dict[str, Any]] = {}
                others: dict[str, list[str]] = {}
                for name in frozen["trials"]:
                    # The runs of this revision that began from the same scene under another name: the same frozen program, the same library, the same scene.
                    same = [run for run in of_program if name in scene_of and state["runs"][run]["package"] == package and state["runs"][run].get("handed_case") not in trial_of and self.scene_key(state, run) == scene_of[name]]
                    if name not in runs and same:
                        run = same[-1]
                        runs[name] = run
                        cited[name] = {"run": run, "its_name": state["runs"][run]["handed_as"], "it_is": "a retest of a revision by the Actor (a regression from a start the version before had run from)",
                                       "matches": {"program": program, "library": package, "scene": list(scene_of[name])}, "as": "the revised control" if kinds[name] == "control" else "the revised challenge",
                                       "counted": "once, as the Actor's retest it is", "proposer_allowance_used_or_restored": 0}
                    elif same:
                        others[name] = same
                told: dict[str, Any] = {"program": program, "library": package, "the_pair_was_frozen_with": frozen["program"],
                                        "runs_of_the_revision": {name: runs.get(name) for name in frozen["trials"]}, "kinds": kinds, "runs_of_the_pair": first, "scenes": {name: list(key) for name, key in scene_of.items()},
                                        "cited": cited, "other_runs_of_the_revision_from_these_scenes": others,
                                        "each_run_of_the_revision_is": "a retest of a revision by the Actor: counted once as that, and no trial of the Proposer", "runs_added_to_complete_the_pair": 0}
                if len(runs) == 2:
                    read = {name: {**self.run_told(state, run), "kind": kinds[name]} for name, run in runs.items()}
                    told.update(comparison="read", reading=cycle_five.pair_reading(read))
                else:
                    lacking = sorted(name for name in frozen["trials"] if name not in runs)
                    told.update(comparison="unanswered", lacking=lacking,
                                why="no valid run of this revision is on record from " + " and ".join(f"the scene of `{name}` ({kinds[name]})" for name in lacking)
                                    + ", under the pair's name for it or under another: the run of the pair from it is of the version before, and no run is added to complete the pair")
                pair["revised"].append(told)
                self.log().add("pair_revised_read", chosen_by="rule", evidence=sorted(runs.values()), pair=pair["id"], program=program, library=package, the_pair_was_frozen_with=frozen["program"], runs_of_the_revision=told["runs_of_the_revision"],
                               kinds=kinds, runs_of_the_pair=first, scenes=told["scenes"], cited=cited, other_runs_of_the_revision_from_these_scenes=others,
                               comparison=told["comparison"], lacking=told.get("lacking"), why=told.get("why"), runs_added_to_complete_the_pair=0,
                               **({key: told["reading"][key] for key in ("sequence_differs", "executed", "equal_quality", "control_steps", "cost")} if told["comparison"] == "read" else {}),
                               what="what a revision of the program did from the scenes of a pair that was frozen with the version before it: each run stays with the version that made it, and a run of the revision "
                                    "is a retest of that revision, whichever comparison it is read in"
                                    + ("; a retest of the same revision that began from the same scene under another name is read in the place of a run under the pair's name: it keeps its name and its ID, is counted once, "
                                       "and uses or restores no question, retest or trial of the Proposer" if cited else ""))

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

    # ------------------------------------------------------------------------------- the counts of a cycle, by one rule (framework 0.43.3)
    def question_counts(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The questions of the Proposer and the episodes of their trials, counted by one rule for the driver's status, the report by activity and the boundary (framework 0.43.3; CPU).

        The user (2026-12-06, PROJECT.md D113): "check how it reports a question abandoned before execution, an
        attempted episode with an invalid record, and a valid executed trial. These outcomes have different
        implications for evidence and cost." A question counts once, whether it was answered or not; a retest of an
        open question counts as none and is told apart. An episode of a trial is counted as attempted when its run is
        on record, as executed when that record is valid (which is what a trial is evidence by), and as not valid
        otherwise (which cost a run and shows nothing). 0.43.2 counted in three places, and told no attempt.
        ``the_driver_counts``: the number the fixed rule itself reads when it decides whether a question is left.
        """
        book = state.get("pilot") or {}
        questions = list(book.get("questions") or ())
        own = [item for item in questions if item.get("retest_of") is None]
        retests = [item for item in questions if item.get("retest_of") is not None]
        open_pair = next((pair for pair in book.get("pairs") or () if pair["status"] in cycle_five.PAIR_STATES[:2] and not pair.get("for_check")), None)
        trials = [info for info in state["runs"].values() if info["kind"] == "trial"]
        # Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "An invalid attempt retains its cost, and zero valid trials cannot count as a
        # question answered by a run."): a question is answered by a run when a trial of it has a valid run on record. 0.43.3 counted every
        # question whose trials were scheduled, also when every attempt left a record that is not valid.
        valid = lambda item: any(info["valid"] and info.get("handed_case") in set((item.get("trials") or {}).values()) for info in trials)  # noqa: E731
        tests = [info for info in state["runs"].values() if info["kind"] == "test" and info.get("handed_case") in state["trials"]]
        return {
            "asked": len(own), "at_most": self.pilot_terms()["questions"], "left": self.pilot_terms()["questions"] - int(state["passes"]), "the_driver_counts": int(state["passes"]),
            "answered_by_a_run": sum(1 for item in own if valid(item)), "asked_with_no_valid_trial": sum(1 for item in own if item.get("trials") and not valid(item)),
            "unanswered": sum(1 for item in own if item.get("unanswered")), "still_open": [item["name"] for item in own if self.question_open(state, item)],
            "retests_of_an_open_question": len(retests), "retests_unanswered": sum(1 for item in retests if item.get("unanswered")),
            "retests_with_no_valid_trial": sum(1 for item in retests if item.get("trials") and not valid(item)),
            "retest_used_for": [item["name"] for item in own if item.get("retested")], "retest_left_for": [item["name"] for item in self.retestable(state)],
            "open_before_any_run": None if open_pair is None else {"pair": open_pair["id"], "choices_of_starts": len(open_pair.get("selections") or ()), "reselections_left": open_pair.get("reselections_left", 0)},
            "trials_executed": sum(1 for info in trials if info["valid"]), "episodes_attempted": len(trials), "episodes_not_valid": sum(1 for info in trials if not info["valid"]),
            # A run of a revision from the scene of a trial is the Actor's retest of its repair: an episode of its own kind, counted here and in no count of the Proposer's.
            "repair_retests_from_a_scene_of_a_trial": {"valid": sum(1 for info in tests if info["valid"]), "attempted": len(tests)},
        }

    def retestable(self, state: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The questions of earlier proposals a proposal may test again: still open, and not tested again yet.

        Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Once accepted, the retest belongs to the original
        `q2`. It consumes no new question slot and cannot generate another retest, even if it ends unanswered."): in a
        cycle of the fifth version a retest is no question of its own, so it is never one of them. 0.43.3 offered a
        retest that failed before the behaviour it asks about for a retest of its own, and so on without an end.
        """
        book = state.get("pilot") or {}
        return [item for item in book.get("questions") or () if item.get("open") and not item.get("retested") and not (self.fifth and item.get("retest_of") is not None)]

    def question_name(self, state: Mapping[str, Any], retests: str | None) -> str:
        """The name a proposal's question is recorded under. In a cycle of the fifth version the questions of a task are numbered by themselves and a retest is named after its question (framework 0.44.0); before, every entry took the next number."""
        book = state.get("pilot") or {}
        if not self.fifth:
            return f"q{len(book.get('questions') or ()) + 1}"
        if retests is not None:
            return f"{retests}-retest"
        return f"q{sum(1 for item in book.get('questions') or () if item.get('retest_of') is None) + 1}"

    def question_open(self, state: Mapping[str, Any], question: Mapping[str, Any]) -> bool:
        """Whether a question of the task is still open, its one retest counted in (framework 0.44.0): a retest belongs to its question, so where a retest has a valid run, what that run shows says whether the question is open."""
        retest = next((item for item in (state.get("pilot") or {}).get("questions") or () if item.get("retest_of") == question["name"]), None)
        if retest is not None and retest.get("readings"):
            return bool(retest.get("open"))
        return bool(question.get("open"))

    def ordinary_report(self, state: Mapping[str, Any]) -> dict[str, Any] | None:
        """The host's own check from the ordinary start, version by version, with the result for the version that runs now and what is unresolved (framework 0.43.3; CPU).

        The user (2026-12-06, PROJECT.md D113): "Exercise a case where one program version exhausts its revisions with
        an ordinary-start failure and a later authorized version passes the same check. The final report should
        preserve the earlier failure and identify the final version's result." Each version the start was run by is
        told with its run and what it showed. ``exhausted``: the versions that still failed when no revision was left
        for them, each with what it did not meet; that record stays whatever came after. ``the_version_that_runs_now``:
        its own result from the start, or that it was not run from it. ``unresolved``: whether the version that runs
        now is on record as failing from the start (None where it was not run from it).
        """
        ordinary = (state.get("pilot") or {}).get("ordinary")
        if not ordinary:
            return None

        def told(program: str, run: str | None, **more: Any) -> dict[str, Any]:
            info = state["runs"].get(run) if run else None
            if info is None:
                return {"program": program, "run": run, "on_record": False, **more}
            if not info["valid"]:
                return {"program": program, "run": run, "valid": False, **more}
            signs = self.signs_of(state, run)
            return {"program": program, "run": run, "valid": True, "library": info["package"], "signs": signs, "fails": self.failing_requirements(state, run) if signs else [], **more}

        versions = [told(ordinary["program"], ordinary.get("run") or ordinary.get("planned"), the_first_frozen_version=True)]
        versions += [told(rerun["program"], rerun.get("run") or rerun.get("planned"), revises=rerun.get("parent"), counts_as_a_further_run=not rerun.get("late")) for rerun in ordinary.get("reruns") or ()]
        now = next((item for item in reversed(versions) if item["program"] == state.get("part")), None)
        final = {"program": state.get("part"), "run_from_the_ordinary_start": None, "why_not": "this version was not run from the ordinary start"} if now is None else now
        return {"start": ordinary["start"], "selected_by": "the host, by the registered rule", "chosen_for_a_question_of_a_role": False, "by_version": versions,
                "exhausted": list(ordinary.get("exhausted") or ([ordinary["still_fails"]] if ordinary.get("still_fails") else [])), "the_version_that_runs_now": final,
                "unresolved": None if now is None or not now.get("valid") else bool(now.get("signs")), "further_runs_at_most": self.five_terms()["ordinary_reruns"]}

    def beside_the_outcome(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """What stands beside the outcome of a task when its cycle has closed: the challenges that are open, and what the evaluator answered about the program that runs (framework 0.49.0; CPU).

        The user (2026-12-10, PROJECT.md D126): "Record a task as unresolved when no program froze or when the program in
        use at closure has an unresolved failure on the host's ordinary start. Report open challenges and quality
        outcomes alongside that label." Read from the record of the cycle, and nothing is judged anew. The challenges:
        the Proposer's questions by the one count of the cycle (:meth:`question_counts`), with the ones that are still
        open by name. The quality outcomes: every valid run on record of the program that runs at the close, each with
        where it began, whether the task was completed at its end and the evaluator's answer about each principle,
        and their counts. Neither decides the outcome, which is the fixed rule's
        (:func:`friday_agent.sequence.task_outcome`).
        """
        counted = self.question_counts(state)
        part = state.get("part")
        answers = (state.get("quality") or {}).get("answers") or {}
        runs = []
        for run, info in state["runs"].items():
            if part is None or not info.get("valid") or info.get("task") != self.task or info.get("session") != part or info.get("kind") == "history":
                continue
            said = answers.get(run) or {}
            runs.append({"run": run, "kind": info.get("kind"), "start": info.get("handed_case") or info.get("case"), "library": info.get("package"), "completed": bool(self.completed(run)),
                         "principles": {str(principle): said.get(str(principle)) or "not_answered" for principle in quality_feedback.PRINCIPLE_NUMBERS}, "completed_with_both_principles_met": self.met(state, run)})
        by_principle = {str(principle): {word: sum(1 for run in runs if run["principles"][str(principle)] == word) for word in sorted({run["principles"][str(principle)] for run in runs})} for principle in quality_feedback.PRINCIPLE_NUMBERS}
        return {
            "open_challenges": {"questions_asked": counted["asked"], "questions_still_open": list(counted["still_open"]), "questions_unanswered": counted["unanswered"], "questions_answered_by_a_run": counted["answered_by_a_run"],
                                "retests_unanswered": counted["retests_unanswered"], "a_pair_open_before_any_run": counted["open_before_any_run"]},
            "quality": {"program": part, "valid_runs": len(runs), "completed": sum(1 for run in runs if run["completed"]), "completed_with_both_principles_met": sum(1 for run in runs if run["completed_with_both_principles_met"]),
                        "by_principle": by_principle, "runs": runs},
            "rule": "friday_agent.cycle_five_host.FiveCore.beside_the_outcome: read from the record of the cycle; it decides nothing of the outcome",
        }

    # ------------------------------------------------------------------------------- the runs of a cycle by the activity each belongs to (framework 0.43.2)
    def activities(self) -> dict[str, Any]:
        """Host-only: the development runs of this cycle by the activity each belongs to, with who selected its start, what was checked and what it showed (CPU; nothing is written).

        The user's second decision of 2026-12-05 (PROJECT.md D112): "Please distinguish three activities in the harness
        and in the experimental record. Each answers a different question." The Curator's replacement checks, the
        Proposer's tests (its own questions, and what it designed at the Curator's request) and the host's own check
        from the ordinary start are told apart, each from the record of the cycle; the Actor's own development is
        told beside them. What is pending is told last. A verdict here is the word a role is told, and nothing else of
        the evaluator's record.
        """
        if not self.fifth:
            raise self._refused("the runs of a cycle are told by activity in a cycle of the fifth version of the harness")
        state = self.load()
        book, curation = state.get("pilot") or {}, state.get("curation") or {}
        answers = (state.get("quality") or {}).get("answers") or {}

        def told(run: str | None) -> dict[str, Any]:
            info = state["runs"].get(run) if run else None
            if info is None:
                return {"run": run, "on_record": False}
            if not info["valid"]:
                return {"run": run, "valid": False}
            return {"run": run, "valid": True, "program": info["session"], "library": info["package"], "start": info.get("handed_case") or info["case"], "completed": self.completed(run),
                    "principle_1": (answers.get(run) or {}).get("1"), "principle_2": (answers.get(run) or {}).get("2"), "signs": self.signs_of(state, run)}

        ordinary = book.get("ordinary")
        host = None
        if ordinary:
            host = {"selected_by": "the host, by the registered rule", "rule": (self.reg().get("pilot") or {}).get("ordinary"), "start": ordinary["start"], "chosen_for_a_question_of_a_role": False,
                    "what_was_checked": "the program of the task as it was frozen, run once from that start; and each revision made while the Proposer's questions were put, run from it again",
                    "first_frozen_version": {"program": ordinary["program"], **told(ordinary.get("run") or ordinary.get("planned"))},
                    "after_a_revision": [{"program": rerun["program"], "revises": rerun.get("parent"), **told(rerun.get("run") or rerun.get("planned"))} for rerun in ordinary.get("reruns") or ()],
                    "further_runs_at_most": self.five_terms()["ordinary_reruns"], "still_fails": ordinary.get("still_fails"),
                    # Framework 0.43.3: version by version, with the result of the version that runs now and the failures of versions that had no revision left.
                    **{key: value for key, value in (self.ordinary_report(state) or {}).items() if key in ("by_version", "exhausted", "the_version_that_runs_now", "unresolved")}}
        questions = []
        for question in book.get("questions") or ():
            runs = {}
            for name, neutral in (question.get("trials") or {}).items():
                made = [run for run, info in state["runs"].items() if info["kind"] == "trial" and info.get("handed_case") == neutral]
                runs[name] = {"handed_on_as": neutral, "kind": (state["trials"].get(neutral) or {}).get("kind"), "scene": (state["trials"].get(neutral) or {}).get("words"), "runs": [told(run) for run in made]}
            pair = next((item for item in book.get("pairs") or () if item["id"] == question.get("pair")), None)
            retest = next((item["name"] for item in book.get("questions") or () if item.get("retest_of") == question["name"]), None)
            questions.append({"question": question["name"], "selected_by": f"proposer:{question['session']}", "asked": question["question"], "retest_of": question.get("retest_of"), "counts_as_a_question": question.get("retest_of") is None,
                              "trials": runs, "trials_executed": sum(1 for trial in runs.values() for run in trial["runs"] if run.get("valid")), "unanswered": question.get("unanswered"),
                              "episodes_attempted": sum(len(trial["runs"]) for trial in runs.values()), "episodes_not_valid": sum(1 for trial in runs.values() for run in trial["runs"] if run.get("valid") is False),
                              "choices_of_starts": question.get("selections"), "still_open": self.question_open(state, question) if question.get("retest_of") is None else bool(question.get("open")),
                              # Framework 0.44.0: whether a trial of it has a valid run; its one retest; and every reading of it with the version of the
                              # program that made the run (a trial of the Proposer by the frozen program, or the Actor's retest of a revision from that scene).
                              "a_trial_has_a_valid_run": any(run.get("valid") for trial in runs.values() for run in trial["runs"]),
                              **({"its_retest": retest, "retest_used": bool(question.get("retested")), "may_be_tested_again": any(item is question for item in self.retestable(state))} if question.get("retest_of") is None else {"belongs_to": question["retest_of"], "may_be_tested_again": False}),
                              "readings_by_version": [{"run": reading["run"], "trial": reading["trial"], "kind": reading["kind"], "program": reading["program"], "library": reading["library"],
                                                       "the_run_is": "a trial of the Proposer" if state["runs"][reading["run"]]["kind"] == "trial" else "a retest of a revision by the Actor",
                                                       "counterexample": reading["counterexample"], "question_open": reading["question_open"]} for reading in question.get("readings") or () if reading["run"] in state["runs"]],
                              **({"what_a_revision_did_in_the_scenes_of_its_pair": [dict(told) for told in pair.get("revised") or ()]} if pair is not None and pair.get("revised") else {})})
        rows = list(book.get("attribution") or ())
        replacement, requested = [], []
        for check, result in sorted((curation.get("results") or {}).items()):
            # Framework 0.46.0: a run that is cited for the original side of a check is told with the run it was made as; it is one episode, counted there.
            cited = {item["name"]: item["cited"] for item in result.get("runs") or () if item.get("cited") and item.get("name")}
            starts = [{"task": row["task"], "start": row["start"], "eligible_by": row.get("eligible_by"), "original": told((row.get("original") or {}).get("run")), "copy": told((row.get("copy") or {}).get("run")),
                       **({"the_original_is_a_run_on_record": {key: cited[(row.get("original") or {}).get("run")].get(key) for key in ("run", "made_as", "agreeing", "executed_under", "cited_by_the_host", "counted")}}
                          if (row.get("original") or {}).get("run") in cited else {}),
                       "the_entry_in_the_copys_run": (row.get("reading") or {}).get("execution"), "why_of_that": (row.get("reading") or {}).get("execution_why"),
                       ("replacement" if result.get("route") == "evaluator" else "in_the_challenge"): (row.get("reading") or {}).get("state"), "why": (row.get("reading") or {}).get("why"),
                       "which_program_a_failure_belongs_to": row["attribution"]} for row in rows if row["check"] == check]
            if result.get("route") == "evaluator":
                replacement.append({"check": check, "about": result.get("skill"), "selected_by": f"curator:{result.get('asked_in')}", "state": result.get("status"),
                                    "what_was_checked": "from each start, the program of the task as it is frozen and the copy adapted to the candidate: what the record of the copy's run shows of the entry, and whether the replacement preserved the task "
                                                        "(an eligible start, and both runs of the check completing the task with both principles met)",
                                    "starts": starts})
            elif result.get("route") == "proposer":
                pair = next((item for item in reversed(book.get("pairs") or ()) if item.get("for_check") == check), None)
                request = book.get("request") or {}
                requested.append({"check": check, "about": result.get("skill"), "asked_by": f"curator:{result.get('asked_in')}", "selected_by": f"proposer:{result.get('answered_by')}" if result.get("answered_by") else None,
                                  "item": request.get("item"), "connection": request.get("connection"), "state": result.get("status"), "why_not": result.get("why_not"),
                                  "pair": None if pair is None else {"status": pair["status"], "choices_of_starts": pair.get("selections"), "unanswered": pair.get("unanswered")}, "starts": starts,
                                  "conclusion": request.get("conclusion") if request.get("check") == check else None})
        counted = self.question_counts(state)
        return {
            "cycle": self.tag, "task": self.task,
            cycle_five.ACTIVITIES[0]: replacement,
            cycle_five.ACTIVITIES[1]: {"questions_of_the_task": questions, "at_the_curators_request": requested},
            cycle_five.ACTIVITIES[2]: host,
            "counts": {"questions_asked": counted["asked"], "questions_at_most": counted["at_most"], "questions_unanswered": counted["unanswered"], "questions_answered_by_a_run": counted["answered_by_a_run"],
                       "questions_asked_with_no_valid_trial": counted["asked_with_no_valid_trial"], "questions_still_open": counted["still_open"],
                       "retests_of_an_open_question": counted["retests_of_an_open_question"], "retests_unanswered": counted["retests_unanswered"], "retests_with_no_valid_trial": counted["retests_with_no_valid_trial"],
                       "retest_used_for": counted["retest_used_for"], "retest_left_for": counted["retest_left_for"], "repair_retests_from_a_scene_of_a_trial": counted["repair_retests_from_a_scene_of_a_trial"],
                       "trials_executed": counted["trials_executed"], "episodes_attempted": counted["episodes_attempted"], "episodes_not_valid": counted["episodes_not_valid"],
                       "requests_of_the_curator": 1 if book.get("request") else 0, "requests_at_most": self.five_terms()["requests"]},
            "pending": {"repairs": [{key: entry.get(key) for key in ("task", "start", "part", "library", "run", "signs", "accounted")} for entry in self.pending_repairs(state)],
                        "replacement_verification": list(book.get("replacement_pending") or ()),
                        "kept_for_a_later_review": [item for item in self.frontier().get("observations") or () if item.get("cycle") == self.tag]},
        }
