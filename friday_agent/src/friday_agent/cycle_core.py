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

import copy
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
from friday_agent import development, evaluation_term, learning_cycle, library, quality_feedback, read_once, shared_round, skill_package, skill_round
from friday_agent import study as study_rules
from friday_agent.cycle_five_host import FiveCore
from friday_agent.rows import read_rows

CODE_FILES = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
REGISTRATION_FILE = "registration.json"  # the host's record beside a registered package: not part of the package


# Framework 0.39.0: the terms an addendum beside a registration may add to it. An addendum replaces no term: the registration
# stays as it was registered, and what it does not hold is read from the addendum that adds it.
# Framework 0.42.2 adds two (the user, 2026-12-04, PROJECT.md D99): `identity_rule` (:data:`friday_agent.library.IDENTITY_RULES`) and
# `late_ideas` (a return may add ideas without code; dated notes; the nomination of a note).
# Framework 0.42.3 adds one (the user, 2026-12-04, PROJECT.md D100): `function_scopes`, a claim of scope about a function entry.
# Framework 0.56.0 adds one (the user, 2026-12-14; :mod:`friday_agent.across_tasks`): `evidence_across_tasks`, under which what another task's own
# skill showed since a decision brings that decision back. It changes no rule by which a hand-over is taken or a candidate verified, so a
# cycle that is open may be given it.
# Framework 0.57.0 adds one (the user, 2026-12-14; :mod:`friday_agent.selective_review`): `selective_review`, which goes with `evidence_across_tasks`. Which
# earlier decisions a Curator looks at again is then its own choice by a fixed rule. It changes no rule by which a candidate is verified, so a cycle
# that is open may be given it; a session that is open when it is given was prepared without it and is taken without it.
# Framework 0.58.0 adds two (the user, 2026-12-14, after the blind validation of framework 0.57.0). `shared_already` (:mod:`friday_agent.skill_account`): a
# comparison of two tasks' skills may name, as the smaller part they share, what the published library holds already. It refuses nothing that was taken
# before, so a cycle that is open may be given it. `look_evidence` (:mod:`friday_agent.look_evidence`), which goes with `selective_review`: a look settles
# a question only on what it read of every task it concerns, and a question that is not settled is kept for a later session. A session that is open
# when it is given was prepared without it and is taken without it.
# Framework 0.59.4 adds one (the user, 2026-12-18; :mod:`friday_agent.correction_account`): `correction_account`, which goes with `carry_forward`. A session
# that corrects a refused hand-over of the Curator is given the host's account of the correction so far. It changes no check and no limit: every
# hand-over is taken or refused as before, so a cycle that is open may be given it, in the middle of a correction as well. It is read when a
# hand-over is refused and when the session that corrects it is prepared; a hand-over refused before it held is told with its refusals alone.
# Framework 0.59.5 adds none. `evaluation_version_9` (:mod:`friday_agent.evaluation_term`) is a term a cycle holds in its own text from its registration, or
# does not hold: the evaluation its steps read is fixed when it is registered, and an addendum that names the term is refused like any term that is not
# listed here. Framework 0.60.0 adds none either: `evaluation_version_11` is a term of the same kind (a cycle registered under it reads evaluation version 11).
ADDENDUM_TERMS = ("revision_after_checks", "return_to_the_curator", "recovered_hand_overs", "stop_safety_tokens", "identity_rule", "late_ideas", "function_scopes", "evidence_across_tasks",
                  "selective_review", "shared_already", "look_evidence", "correction_account")


def load_named_campaign(file: Path | str, named: Mapping[str, Any]) -> dict[str, Any] | None:
    """The campaign configuration a registration names (framework 0.48.0), or None when the file is not that configuration.

    ``named``: the ``campaign_configuration`` of a registration: the file, its SHA-256, the name of the campaign and its
    three limits. The file is read as it stands now: one that was edited since the registration, or another
    campaign's, is not loaded, so no step of a cycle opens a ledger under terms other than the registered ones.
    """
    from friday_agent.campaign import load_campaign

    path = Path(file)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != named.get("sha256"):
        return None
    loaded = load_campaign(path)
    if loaded.get("campaign") != named.get("name") or loaded.get("limits") != named.get("limits"):
        return None
    return loaded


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


def _functions_of(source: str) -> list[str]:
    """The names of the functions a source defines (framework 0.42.0)."""
    import ast

    return [node.name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]


# What :func:`friday_agent.skill_package.function_record` reads of a row of a run's public record (it reads no other key of a row).
FUNCTION_ROW_KEYS = ("record", "phase", "call_index", "event", "planner", "by", "tool", "step_index")


def function_rows(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The rows of a run's public record as :func:`friday_agent.skill_package.function_record` reads them (framework 0.59.2).

    That function reads a row in two ways. A control step counts for the call that sent it: ``record`` is ``step``,
    the phase is not ``hold`` and the index of the call is an integer. A row of the planner (``event`` is
    ``skill_search``) and the origin of a call (``event`` is ``call_origin``) are read in their order. Every other
    row is nothing to it, and of a row it reads the keys of ``FUNCTION_ROW_KEYS`` alone. What is returned holds, in
    the order of the record, every row of the planner and every origin of a call with those keys, and for every
    control step that counts and is neither of the two a row that says only that it is a step of its call (one
    object for all the steps of a call: nothing writes to a row). The function returns for these rows what it
    returns for the record, whatever function it is asked about. The record of a run is some megabytes, most of it
    the observations of its control steps; what is kept of it here is a small part.
    """
    kept: list[Mapping[str, Any]] = []
    steps: dict[int, dict[str, Any]] = {}
    for row in rows:
        if row.get("event") in ("skill_search", "call_origin"):
            kept.append({key: row[key] for key in FUNCTION_ROW_KEYS if key in row})
        elif row.get("record") == "step" and row.get("phase") != "hold" and type(row.get("call_index")) is int:
            index = row["call_index"]
            if index not in steps:
                steps[index] = {"record": "step", "call_index": index}
            kept.append(steps[index])
    return kept


class Core(FiveCore):
    """The places, the registration and the state of one cycle, and the steps up to the Actor's hand-over.

    What a cycle of the fifth version of the harness adds (framework 0.43.0) is in :class:`friday_agent.cycle_five_host.FiveCore`."""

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
        # Framework 0.48.0 (the user, 2026-12-10, PROJECT.md D125: "its own registration, name, run root and ledger"): a cycle of a
        # campaign of its own names the configuration its ledger belongs to (`campaign_configuration`) and who registered it. It is
        # read from the registration and from no default: the approved W0 file is what a registration without the term means.
        named = registered.get("campaign_configuration")
        if named is not None:
            if campaign_file is None:
                self.campaign_file = Path(named["file"])
            self.by = str(registered.get("by") or by)
        self.tag: str = registered["tag"]
        self.task: str = registered["learning_task"]["name"]
        self.cycle = self.host / registered["cycle_dir"]
        self.library = self.host / registered.get("library_dir", "library")
        self.scenes = self.host / "scenes"

    # ------------------------------------------------------------------------------- places and records
    def reg(self) -> dict[str, Any]:
        registered = json.loads(self.registration.read_text(encoding="utf-8"))
        for path in sorted(self.registration.parent.glob(self.registration.stem + ".addendum-*.json")):
            for key, value in (json.loads(path.read_text(encoding="utf-8")).get("terms") or {}).items():
                if key not in ADDENDUM_TERMS or key in registered:
                    raise Refused(f"{path.name} adds the term `{key}`: an addendum adds one of {list(ADDENDUM_TERMS)} that the registration does not hold, and replaces none")
                registered[key] = value
        return registered

    def where(self) -> Any:
        from friday_agent.rehearsal import places

        return places(self.root, self.config, self.ledger_file)

    def campaign(self) -> dict[str, Any]:
        from friday_agent.campaign import load_campaign

        named = self.reg().get("campaign_configuration")
        if named is None:
            return load_campaign(self.campaign_file)
        loaded = load_named_campaign(self.campaign_file, named)
        if loaded is None:
            raise Refused(f"the campaign configuration {self.campaign_file} is not the one this cycle was registered with (`campaign_configuration`: its file, its digest, its name and its limits)")
        return loaded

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

    @property
    def second(self) -> bool:
        """Whether the cycle is registered with the second version of the cycle's harness (framework 0.33.0, ``cycle_harness: 2``).

        The user's instruction of 2026-11-29 (PROJECT.md D82). Everything that version adds is behind this one
        registration: a cycle that does not name it runs as framework 0.32.0 ran it.
        """
        return int(self.reg().get("cycle_harness", 1)) >= 2

    @property
    def third(self) -> bool:
        """Whether the cycle is registered with the third version of the cycle's harness (framework 0.37.0, ``cycle_harness: 3``).

        It builds on the second: what each role is asked of the records, the whole public record of each run as files
        a session can read, and the host's record of what a session opened (:mod:`friday_agent.cycle_three`).
        """
        return int(self.reg().get("cycle_harness", 1)) >= 3

    @property
    def fourth(self) -> bool:
        """Whether the cycle is registered with the fourth version of the cycle's harness (framework 0.41.0, ``cycle_harness: 4``).

        One task of a sequence that starts with an empty learned library (:mod:`friday_agent.cycle_four`): a first
        program judged by the registered primary outcome from one start, the Proposer's questions with what each trial
        says of its prediction, and the Curator's ranked candidates with one repair and the rule by which a candidate
        enters the library. It builds on the third.
        """
        return int(self.reg().get("cycle_harness", 1)) >= 4

    @property
    def identity_rule(self) -> str:
        """The rule by which the identity of code is told in this cycle (framework 0.42.2; :func:`friday_agent.library.identity_rule`): what the registration, or an addendum of it, says, and the rule of 0.39.0 when it says nothing."""
        rule = self.reg().get("identity_rule", library.IDENTITY_RULES[0])
        if rule not in library.IDENTITY_RULES:
            raise Refused(f"`identity_rule` of the registration is one of {list(library.IDENTITY_RULES)}, not {rule!r}")
        return rule

    @property
    def late_ideas(self) -> bool:
        """Whether a return of the Curator may add ideas without code, and the frontier keeps dated notes (framework 0.42.2; the user, 2026-12-04, PROJECT.md D99)."""
        return self.fourth and self.reg().get("late_ideas") is True

    @property
    def function_scopes(self) -> bool:
        """Whether a claim of scope may be about a function of the package that is no shared skill (framework 0.42.3; the user, 2026-12-04, PROJECT.md D100)."""
        return self.fourth and self.reg().get("function_scopes") is True

    @property
    def library_compatibility(self) -> bool:
        """Whether a Curator is given what every program has (``api.md``) and its candidate is checked for the names it reads before it is taken (framework 0.46.0; the user, 2026-12-07, PROJECT.md D117; :mod:`friday_agent.compatibility`)."""
        return self.fourth and self.reg().get("library_compatibility") is True

    @property
    def keep_after_verification(self) -> bool:
        """Whether the hand-over that states the outcome of a round's verification may keep the library as it was (framework 0.49.0; the user, 2026-12-10, PROJECT.md D126; :mod:`friday_agent.kept_back`)."""
        from friday_agent import kept_back

        return self.fifth and self.reg().get(kept_back.TERM) is True

    @property
    def keep_if_repair_fails(self) -> bool:
        """Whether the hand-over that makes the one repair of a round may say that the library is kept as it was if the repair still fails (framework 0.50.0; the user, 2026-12-10, PROJECT.md D127; :mod:`friday_agent.repair_fallback`). It goes with :attr:`keep_after_verification`."""
        from friday_agent import repair_fallback

        return self.keep_after_verification and self.reg().get(repair_fallback.TERM) is True

    @property
    def carry_forward(self) -> bool:
        """Whether the host carries a round's frozen candidates and ranking forward, and the fixed rule names the session a refused hand-over of the Curator or the Proposer is corrected by (framework 0.51.0; the user, 2026-12-10, PROJECT.md D128; :mod:`friday_agent.carried_forward`)."""
        from friday_agent import carried_forward

        return self.fifth and self.reg().get(carried_forward.TERM) is True

    @property
    def whole_skills(self) -> bool:
        """Whether a Curator compares skills of two tasks part by part and is given the host's account of the item its round verified (framework 0.53.0; the user, 2026-12-11; :mod:`friday_agent.skill_account`)."""
        from friday_agent import skill_account

        return self.fifth and self.reg().get(skill_account.TERM) is True

    @property
    def evidence_across_tasks(self) -> bool:
        """Whether what another task's own skill showed since a decision brings that decision back, and a Curator is given the skills of every task's own side by side (framework 0.56.0; the user, 2026-12-14; :mod:`friday_agent.across_tasks`)."""
        from friday_agent import across_tasks

        return self.fifth and self.reg().get(across_tasks.TERM) is True

    @property
    def selective_review(self) -> bool:
        """Whether a Curator chooses by a fixed rule which earlier decisions it looks at again, and is given what is new once and the earlier decisions as an archive (framework 0.57.0; the user, 2026-12-14; :mod:`friday_agent.selective_review`)."""
        from friday_agent import selective_review

        return self.evidence_across_tasks and self.reg().get(selective_review.TERM) is True

    @property
    def shared_already(self) -> bool:
        """Whether a comparison of two tasks' skills may name, as the smaller part they share, what the published library holds already (framework 0.58.0; the user, 2026-12-14; :data:`friday_agent.skill_account.ALREADY_TERM`). It goes with :attr:`whole_skills`."""
        from friday_agent import skill_account

        return self.whole_skills and self.reg().get(skill_account.ALREADY_TERM) is True

    @property
    def look_evidence(self) -> bool:
        """Whether a look settles a question only on what it read of every task it concerns, and a question that is not settled is kept for a later session (framework 0.58.0; the user, 2026-12-14; :mod:`friday_agent.look_evidence`). It goes with :attr:`selective_review`."""
        from friday_agent import look_evidence

        return self.selective_review and self.reg().get(look_evidence.TERM) is True

    @property
    def correction_account(self) -> bool:
        """Whether a session that corrects a refused hand-over of the Curator is given the host's account of the correction so far: what its refusals read together, what the checks of the next stage find in the same files, and what the hand-overs before it were refused for (framework 0.59.4; the user, 2026-12-18; :mod:`friday_agent.correction_account`). It goes with :attr:`carry_forward`, under which the fixed rule names the session a refused hand-over is corrected by."""
        from friday_agent import correction_account

        return self.carry_forward and self.reg().get(correction_account.TERM) is True

    @property
    def actor_starter(self) -> int | None:
        """The version of the operator's starter the session that prepares a task is given beside the library, or None (framework 0.54.0; the user, 2026-12-11; :mod:`friday_agent.actor_start`)."""
        from friday_agent import actor_start

        return self.reg().get(actor_start.TERM)

    def draft_refusals(self, session: str) -> list[str]:
        """Why what a session that prepares a task handed over is no submission: its ``program.py`` is still the draft its ``out`` was given (framework 0.54.0). Static; empty under an earlier version of the Actor's harness."""
        from friday_agent import actor_start
        from friday_agent.transfer_round import NEUTRAL_OF_HARNESS

        harness = int(self.reg().get("actor_harness", 3))
        return actor_start.refusals(self.out_dir(session), NEUTRAL_OF_HARNESS[harness]) if harness >= actor_start.HARNESS else []

    def starter_recorded(self, session: str, sources: Mapping[str, str], *, of: str, chosen_by: str) -> dict[str, Any] | None:
        """Put on record which functions of some code that was handed over are the operator's starter's (framework 0.54.0). None where no starter is registered.

        ``of``: what the code is (the program of a part; the code a Curator hands over for the library). The record
        is the host's reading of the source (:func:`friday_agent.actor_start.taken`): it says where code came from,
        so that what the operator supplied is told apart from what a session wrote and from what a library learned.
        """
        from friday_agent import actor_start

        version = self.actor_starter
        if version is None:
            return None
        told = actor_start.taken(sources, version)
        self.log().add("starter_recorded", chosen_by=chosen_by, session=session, of=of, starter=told["starter"], identical=told["identical"], changed=told["changed"], not_found=told["not_found"],
                       lines_read=told["lines_read"], lines_of_identical_functions=told["lines_of_identical_functions"], files_not_read=told["files_not_read"], rule=told["rule"])
        return told

    def api_text(self) -> str:
        """``api.md`` as a session that prepares the task of this cycle is given it: the names of the language and the public tools, with what this host cannot answer (CPU; nothing is built or reset).

        Made the way a preparation makes it (:mod:`friday_agent.transfer_round`): from the plan of the task with the
        limits of the campaign, and the host's registration of the tools it cannot answer.
        """
        from friday_agent import transfer_round
        from friday_agent.libero_episode import plans

        told = self.campaign()
        seed_plan = dataclasses.replace(plans()[self.reg()["learning_task"]["plan"]], **development.episode_limits(told))
        seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(told))
        text, tool_names = development._real_documentation(seed_plan)
        return transfer_round.with_availability(text, self.reg().get("tools_unavailable_on_this_host") or {}, tool_names=tool_names)

    @property
    def cites(self) -> bool:
        """Whether the original side of a matched check may cite a run on record, and a case lists the runs from its registered start (framework 0.46.0; ``matched_runs: "cited"``; the user, 2026-12-07, PROJECT.md D117; :mod:`friday_agent.cited_runs`)."""
        from friday_agent import cited_runs

        return self.fifth and self.reg().get("matched_runs") == cited_runs.TERM

    def pilot_terms(self) -> dict[str, Any]:
        """The limits of the fourth version as registered (``pilot``), with the user's numbers where the registration names none."""
        from friday_agent import cycle_four

        told = self.reg().get("pilot") or {}
        return {
            "start": (told.get("first") or {}).get("start") or self.reg()["baseline"]["cases"][0],
            "first_revisions": int((told.get("first") or {}).get("revisions", cycle_four.FIRST_REVISIONS)),
            "questions": int((told.get("challenge") or {}).get("questions", cycle_four.QUESTIONS)),
            "challenge_revisions": int((told.get("challenge") or {}).get("revisions", cycle_four.CHALLENGE_REVISIONS)),
            "candidates": int((told.get("curator") or {}).get("candidates", cycle_four.CANDIDATES)),
            "repairs": int((told.get("curator") or {}).get("repairs", cycle_four.REPAIRS)),
        }

    @staticmethod
    def pilot_book(state: dict[str, Any]) -> dict[str, Any]:
        """The book of the fourth version in the state of a cycle: the first program, the questions, the candidates and the repair."""
        return state.setdefault("pilot", {
            "first": {"revisions": 0, "corrected": False, "frozen": None, "stopped": None}, "challenge": {"revisions": 0, "corrected": False, "tests_judged": []},
            "questions": [], "candidates": [], "round": None, "repair": None, "settled": [], "second_due": None,
        })

    @property
    def export_cache(self) -> Path:
        """Where the exported public records are kept: the registered directory of the host (`export_cache`), or the cycle's own."""
        named = self.reg().get("export_cache")
        return Path(named) if named else self.cycle / "exports"

    def exports(self, runs: Sequence[str]) -> dict[str, int]:
        """Export the public record of each of ``runs`` once (CPU; made from the public record alone) and tell its last control step."""
        from friday_agent import cycle_three

        return cycle_three.export_runs({run: self.public / run for run in runs}, self.export_cache, workers=int(self.reg().get("export_workers", 8)))

    def access(self, session: str, role: str, handed: Any, runs: Sequence[str] | Mapping[str, str]) -> dict[str, Any] | None:
        """Put on record what a session could open, what it opened and what its hand-over cites (the third version of the harness).

        ``runs``: the runs the session was given, by the names it was given them under. Read from the session's own
        stream after it ended; None when the session left no stream (a stand-in session of an acceptance run).
        """
        from friday_agent import cycle_three

        directory = development._session_dir(self.where(), session)
        record = json.loads((directory / "session.json").read_text(encoding="utf-8")) if (directory / "session.json").is_file() else {}
        stream = record.get("stream")
        if not stream or not Path(stream).is_file():
            return None
        files = [entry["path"] for entry in self.handover(session).get("files") or ()]
        told = cycle_three.access_record(files=files, reads=cycle_three.tool_reads(stream), handed=handed, runs=sorted(runs))
        (self.cycle / "access").mkdir(exist_ok=True)
        (self.cycle / "access" / f"{session}.json").write_text(json.dumps(told, indent=1, sort_keys=True), encoding="utf-8")
        opened, cited = told["opened"], told["cited"]
        self.log().add("access_recorded", chosen_by="host", session=session, role=role, could_open=told["could_open"], files_opened=len(opened["files"]), reads=opened["reads"], by_kind=opened["by_kind"],
                       runs_opened=opened["runs"], searches=len(opened["searches"]), runs_cited=cited["runs"], runs_cited_and_not_opened=cited["runs_cited_and_not_opened"], files_cited_and_not_opened=cited["files_cited_and_not_opened"])
        return told

    def part_of(self, state: Mapping[str, Any], task: str) -> str:
        """The session whose hand-over is the part of a task that runs now: the learning task's, a part this cycle
        published for another task (framework 0.33.0), or the one the registration names."""
        if task == self.task:
            return state["part"]
        return (state.get("task_parts") or {}).get(task) or self.reg()["tasks"][task]["part_session"]

    # ------------------------------------------------------------------------------- quality answers on request
    def requests_limit(self) -> int:
        return int((self.reg().get("quality_feedback") or {}).get("requests_at_a_hand_over", 0)) if self.second else 0

    def asking(self, *, runs: str, next_runs: str | None) -> str | None:
        """The paragraph a session is told about asking whether a run met a principle; None in a cycle of the first version.

        In a cycle of the fourth version the evaluator answers about every development run by rule, and the paragraph says that."""
        if self.fourth:
            return quality_feedback.by_rule_text()
        return quality_feedback.request_text(runs=runs, next_runs=next_runs, limit=self.requests_limit()) if self.second else None

    def quality_readings(self, run: str, task: str) -> dict[str, dict[int, str]] | None:
        """Host-only: what the host's evaluation says of each principle for one run, by both registered readings; None for a run that is not valid."""
        told = self.primary(run, task)
        if not told["valid"]:
            return None
        registered = self.reg()["scoring"]
        scored = json.loads(self.evaluation_of(run)[0].read_text(encoding="utf-8"))
        return quality_feedback.readings(scored, goal_at_end=bool(told["goal_at_end"]), moved=registered["moved_thing"][task])

    def quality_answer(self, state: dict[str, Any], run: str, principle: int, *, asked_by: str, request: int | None = None) -> str:
        """Answer one request about one run on record, by the fixed rule; the word a role may be given. Kept in the state and the record."""
        book = state.setdefault("quality", {"requests": [], "answers": {}, "pending": []})
        known = (book["answers"].get(run) or {}).get(str(principle))
        info = state["runs"][run]
        found = self.quality_readings(run, info["task"]) if info["valid"] else None
        word = quality_feedback.NOT_ASSESSED if found is None else found["primary"][principle]
        if known is None:
            book["answers"].setdefault(run, {})[str(principle)] = word
        if run in (book.get("carried") or {}) and str(principle) not in (book.setdefault("answered_here", {}).get(run) or []):
            # Framework 0.43.3: a verdict that was carried from an earlier cycle and that this cycle's own rule now answers as well
            # (a run on record that a check of this cycle uses again) is from here on a verdict of this cycle too.
            book["answered_here"].setdefault(run, []).append(str(principle))
        # The second registered reading stays on the host: it is in this line of the record and in no file a role is given.
        self.log().add(
            "quality_answered", chosen_by="rule", evidence=[run], run=run, task=info["task"], principle=principle, answer=word, asked_by=asked_by, request=request,
            reading="primary", sensitivity=None if found is None else (found.get("sensitivity") or {}).get(principle), already_on_record=known is not None,
        )
        return word

    def quality_take(self, state: dict[str, Any], session: str, role: str, *, names: Mapping[str, str], ahead: Mapping[str, Any] | None) -> list[str]:
        """Read the requests a session left beside its hand-over; refusals as texts about the file, empty when they are taken.

        ``names``: the name the session knows a run by, to the run. ``ahead``: what ``"next"`` asks about for this
        session (``{"session": S}``: the runs of the hand-over of session S; ``{"proposer": S}``: the runs of the
        trials session S proposes), or None when it cannot ask ahead. A request about runs on record is answered at
        once; one about runs to come waits for them (:meth:`quality_pending`). Nothing is told here: an answer
        reaches a session through ``quality.md`` when it is prepared.
        """
        if not self.second:
            return []
        path = self.out_dir(session) / quality_feedback.REQUESTS_FILE
        if not path.is_file():
            return []
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), quality_feedback.REQUESTS_FILE)
        refusals = unread or quality_feedback.request_refusals(handed, runs=list(names), limit=self.requests_limit(), next_allowed=ahead is not None)
        if refusals:
            return refusals
        book = state.setdefault("quality", {"requests": [], "answers": {}, "pending": []})
        for item in handed["requests"]:
            number = len(book["requests"])
            asked = item["runs"]
            book["requests"].append({"n": number, "role": role, "session": session, "principle": item["principle"], "runs": asked if asked == quality_feedback.NEXT else [names[name] for name in asked], "why": item["why"]})
            self.log().add("quality_requested", chosen_by=f"{role}:{session}", evidence=[] if asked == quality_feedback.NEXT else [names[name] for name in asked], request=number, principle=item["principle"], runs=asked, why=item["why"])
            if asked == quality_feedback.NEXT:
                book["pending"].append({"request": number, "role": role, "session": session, "principle": item["principle"], **dict(ahead or {})})
            else:
                for name in asked:
                    self.quality_answer(state, names[name], item["principle"], asked_by=f"{role}:{session}", request=number)
        return []

    def quality_pending(self, state: dict[str, Any], run: str, item: Mapping[str, Any], *, last_attempt: bool) -> None:
        """Answer the requests that wait for a run that has just been taken (``item``: the entry of ``to_run`` it was).

        A run that is not valid is not assessed and is made once more by the registered rule; the request then waits
        for that run, and is told as not assessed only when no further attempt follows.
        """
        info = state["runs"][run]
        for waiting in (state.get("quality") or {}).get("pending") or ():
            of_session = waiting.get("session") is not None and "proposer" not in waiting and info["session"] == waiting["session"]
            of_trials = "proposer" in waiting and info["kind"] == "trial" and (state["trials"].get(item.get("handed_case")) or {}).get("proposer") == waiting["proposer"]
            if (of_session or of_trials) and (info["valid"] or last_attempt):
                self.quality_answer(state, run, waiting["principle"], asked_by=f"{waiting['role']}:{waiting['session']}", request=waiting["request"])

    def answers_for(self, state: Mapping[str, Any], names: Mapping[str, str], *, marked: bool = False, carried: bool = True) -> list[dict[str, Any]]:
        """Every answer on record about the runs a session is handed (``names``: run to the name the session knows it by).

        ``marked`` (framework 0.39.0, for a session of the Curator): an answer restored from the cycle that is continued
        carries ``since``, when it was put on record (:meth:`friday_agent.cycle_host.Cycle.answers_restore`).
        ``carried`` (framework 0.43.3): whether the verdicts carried from the cycles of earlier tasks are among them
        (:meth:`friday_agent.cycle_five_host.FiveCore.answers_carry`). The user approved carrying them into a later
        Curator's evidence (PROJECT.md D112); 0.43.2 kept them in one book with the verdicts of the cycle itself, so an
        Actor that adapts a copy of an earlier task's part was given them too. A session of the Actor or of the
        Proposer is given the verdicts this cycle recorded, as before 0.43.2. Framework 0.44.0 (the user's decision of
        2026-12-06, PROJECT.md D114): a session that adapts a copy is given the outcome and both verdicts on record
        for each run it is handed, whichever cycle recorded them, by its own file
        (:func:`friday_agent.quality_feedback.adapter_text`, written in :meth:`actor_prepare`)."""
        book = (state.get("quality") or {}).get("answers") or {}
        since = ((state.get("quality") or {}).get("since") or {}) if marked else {}
        here = (state.get("quality") or {}).get("answered_here") or {}
        left_out = set() if carried else set((state.get("quality") or {}).get("carried") or ())
        return [{"run": names[run], "principle": int(principle), "answer": word, **({"since": since[run][principle]} if principle in (since.get(run) or {}) else {})}
                for run, told in sorted(book.items()) if run in names for principle, word in sorted(told.items()) if run not in left_out or principle in (here.get(run) or ())]

    def answers_undelivered(self) -> list[dict[str, Any]]:
        """The answers on record to requests of the Curator that no session of the Curator has been given (framework 0.33.2).

        An answer reaches a session through ``quality.md`` when the session is prepared, so the answers to what a
        session of the Curator asked at its hand-over are those put on record since the last session of the Curator
        was prepared. Read from the record of the cycle; what the answers say plays no part.
        """
        entries = self.log().entries()
        last = max((index for index, entry in enumerate(entries) if entry["step"] == "trigger" and entry.get("role") == "curator"), default=None)
        if last is None:
            return []
        return [{"run": entry["run"], "principle": entry["principle"], "request": entry.get("request")} for entry in entries[last + 1:]
                if entry["step"] == "quality_answered" and str(entry.get("asked_by") or "").startswith("curator:")]

    def request_words(self, but: str | None = None) -> list[str]:
        """Why sessions asked about quality: texts that reach no other role (``but``: the role whose own words are not looked for)."""
        return sorted({
            entry["why"].strip() for entry in self.log().entries()
            if entry["step"] == "quality_requested" and len(str(entry.get("why") or "").strip()) >= 4 and not (but is not None and str(entry.get("chosen_by")).startswith(f"{but}:"))
        })

    def operation_bounds(self) -> dict[str, Any] | None:
        """Where a thing may be set on the table, by start and reference, from the host's simulator (CPU); None when it does not tell.

        Framework 0.33.0 (the user: "Make feasible scene operations and bounds visible"). Each start is restored and
        left to come to rest without an operation; the adapter's own account names the part of the table the task
        uses, the same box its feasibility check applies. Written once to the cycle's directory.
        """
        if not self.second or self.world is None:
            return None
        path = self.cycle / "bounds.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        world, operations = self.world(self.reg()), self.operations()
        found: dict[str, Any] = {}
        for start in operations.starts:
            realised = learning_cycle.realise(world, {"start": start, "operations": []})
            box = realised["facts"].get("box_of_the_table_the_task_uses")
            if box is None:
                return None
            found[start] = learning_cycle.bounds_of(box, {name: world.centre(name) for name in operations.references})
        path.write_text(json.dumps(found, indent=1), encoding="utf-8")
        return found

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
        """Whether the task was completed at the end of a run, by the host's evaluation of it.

        Framework 0.32.0. ``task_success`` says it; ``complete`` says only that the record has its last rows, and
        0.31.0 (like the operator's script before it) read that one, so every run that ended was told as
        completed. No run it had read until then had failed its task; the first one that does is read rightly.
        A record that is not complete says nothing of the task: the step is refused.
        """
        evaluation = json.loads((self.host / run / "evaluation.json").read_text(encoding="utf-8"))
        if evaluation.get("complete") is not True or type(evaluation.get("task_success")) is not bool:
            raise Refused(f"the host's evaluation of {run} is not complete: whether the task was completed is not on record")
        return evaluation["task_success"]

    def evaluation(self, registered: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """The evaluation the steps of this cycle read, as its registration names it: ``file``, ``version`` and whether the cycle holds the term (framework 0.59.5).

        :func:`friday_agent.evaluation_term.registered`. A registration whose term and file do not agree is refused.
        Framework 0.60.0: under the term ``evaluation_version_11`` the version is 11 and the file ``handling.v11.json``.
        """
        try:
            return evaluation_term.registered(self.reg() if registered is None else registered)
        except ValueError as error:
            raise Refused(str(error)) from None

    def evaluation_of(self, run: str, registered: Mapping[str, Any] | None = None) -> tuple[Path, int | None]:
        """The file one run's evaluation is read from, and its version: the evaluation of the cycle that made and scored the run (framework 0.59.5).

        A run of this cycle is read from the file this cycle's registration names, and from no other. In a cycle
        registered under the term ``evaluation_version_9`` a run of an earlier task that the registration holds as
        history is read from the file the cycle that made it registered: the verdicts this cycle carries of it are
        that cycle's (:meth:`answers_carry`), and no run is read by two evaluators. When the cycle that made such a
        run is not on record its evaluation is not read. A cycle without the term reads every run from its own
        registered file, as every version before read it: the cycles of one sequence then name one file.

        Framework 0.60.0: the same holds under the term ``evaluation_version_11``. Such a cycle reads its own runs by
        version 11 and a run of an earlier task by the evaluation of the cycle that made it, which is version 8, 9 or
        11 as that cycle was registered.
        """
        registered = self.reg() if registered is None else registered
        own = self.evaluation(registered)
        if own["term"] and run in (registered.get("history") or {}):
            for cycle in self.earlier_cycles():
                if (cycle["state"].get("runs") or {}).get(run, {}).get("kind") not in (None, "history"):
                    path = self.host / f"registration-{cycle['tag']}.json"
                    try:
                        earlier = evaluation_term.registered(json.loads(path.read_text(encoding="utf-8")))
                    except (OSError, ValueError) as error:
                        raise Refused(f"{run} is a run of the cycle {cycle['tag']}, whose registration is not read ({error}): its evaluation is not read") from None
                    return self.host / run / earlier["file"], earlier["version"]
            raise Refused(f"{run} is a run of an earlier task, and the cycle that made it is not on record: its evaluation is not read")
        return self.host / run / own["file"], own["version"]

    def placed(self) -> dict[str, Any] | None:
        """By plan, the thing its task places (None for a task that places nothing); None when the registration names none.

        Framework 0.32.0, evaluation version 8 (PROJECT.md D78): "Apply the post-release tipping rule consistently
        across this study." Every task whose runs the cycle scores says what it places, or that it places nothing
        (``scoring.placed``, by task), and the task of the sealed comparison says it in the sealed registration
        (``downstream.placed``). The placed thing is the thing the task moves (``scoring.moved_thing``), so the two
        outcomes of a run are asked of the same thing.
        """
        from friday_agent import handling

        registered = self.reg()
        scoring = registered["scoring"]
        if "placed" not in scoring:
            return None
        # Framework 0.59.5: a cycle registered under the term `evaluation_version_9` reads version 9, which is given the same registration of a placed thing.
        # Framework 0.60.0: so is version 11, in a cycle registered under the term `evaluation_version_11`; it reads it for its side reading alone.
        ninth = self.evaluation(registered)["version"] in (9, 11)
        if self.evaluation(registered)["version"] not in (*handling.PLACED_VERSIONS, 11):
            raise Refused(f"what each task places is read by evaluation version 8 ({handling.HANDLING_FILE_V8}), or by version 9 in a cycle registered under the term "
                          f"`{evaluation_term.TERM}` ({handling.HANDLING_FILE_V9}): the registered evaluation file is {scoring.get('evaluation_file')}")
        plans = registered.get("plans") or {}
        named = dict(scoring["placed"])
        for task in plans:
            if task not in named:
                raise Refused(f"the registration does not say what {task} places, or that it places nothing (`scoring.placed`)")
        tasks = [(task, plans.get(task), told) for task, told in named.items()]
        sealed = registered.get("sealed")
        if sealed:
            test = json.loads((self.host / sealed["file"]).read_text(encoding="utf-8")).get("downstream") or {}
            if "plan" in test:
                if "placed" not in test:
                    raise Refused("the sealed registration does not say what the task of the comparison places, or that it places nothing (`downstream.placed`)")
                tasks.append((test.get("task") or self.task, test["plan"], test["placed"]))
        by_plan: dict[str, Any] = {}
        for task, plan, told in tasks:
            if plan is None:
                raise Refused(f"`scoring.placed` names {task}, which has no plan")
            problems = handling.placed_problems_v9(told) if ninth else handling.placed_problems(told)
            if problems:
                raise Refused(f"what {task} places: " + "; ".join(problems))
            if told is not None and told["thing"] != scoring["moved_thing"].get(task):
                raise Refused(f"what {task} places is the thing the task moves (`scoring.moved_thing`): {told['thing']} is registered as placed")
            if plan in by_plan and by_plan[plan] != told:
                raise Refused(f"two tasks of one plan ({plan}) place different things: a run is scored by its plan")
            by_plan[plan] = told
        return by_plan

    def placed_write(self) -> dict[str, Any]:
        """Write, by plan, what its task places into the cycle's directory, where the operator's scorer reads it; returns the directory.

        A batch of runs writes these files itself (:meth:`runs_script`). The step is for the runs of earlier rounds
        that the cycle reads: they are scored by the registered version, into a file of that version beside their
        recorded evaluations, before the cycle reads them.
        """
        by_plan = self.placed()
        if by_plan is None:
            raise Refused("the registration names no placed thing (`scoring.placed`): there is nothing to write")
        directory = self.cycle / "placed"
        directory.mkdir(parents=True, exist_ok=True)
        for plan, told in by_plan.items():
            (directory / f"{plan}.json").write_text(json.dumps(told, indent=1), encoding="utf-8")
        return {"directory": str(directory), "plans": by_plan}

    def placed_of(self, task: str) -> dict[str, Any] | None:
        """The thing a task places, as registered; the registration names placed things (:meth:`placed`)."""
        by_plan, registered = self.placed(), self.reg()
        plan = (registered.get("plans") or {}).get(task)
        if plan is None and registered.get("sealed"):
            test = json.loads((self.host / registered["sealed"]["file"]).read_text(encoding="utf-8")).get("downstream") or {}
            if (test.get("task") or self.task) == task:
                plan = test.get("plan")
        if by_plan is None or plan not in by_plan:
            raise Refused(f"what {task} places is not registered")
        return by_plan[plan]

    def primary(self, run: str, task: str) -> dict[str, Any]:
        """The primary outcome registered for the task: host-only, told to no role. ``ok`` is None for a run that is not valid.

        Of a cycle that registers what each task places (evaluation version 8), final placement and handling quality
        are told apart beside it, and a run that was scored with another placed thing than its task's is refused.
        Version 8 is the primary reading and decides ``ok``; the second registered reading of the same record
        (PROJECT.md D79) is told under ``sensitivity``, and an evaluation that lacks it is refused by the run's name.
        """
        from friday_agent.handling import SENSITIVITY_READING, placed_as_registered, primary_outcome

        whole = self.reg()
        registered = whole["scoring"]
        summary = json.loads((self.host / run / "summary.json").read_text(encoding="utf-8"))
        file, version = self.evaluation_of(run, whole)
        if not file.is_file():
            raise Refused(f"{run} has no evaluation of the registered version ({file.name}): it is scored before it is read")
        if version == 11:
            return self.primary_of_version_11(run, task, file, summary)
        scored = self.version_9_of(run, file) if version == 9 else json.loads(file.read_text(encoding="utf-8"))
        if "placed" in registered and (scored.get("evaluation_version") != (9 if version == 9 else 8) or placed_as_registered(scored) != self.placed_of(task)):
            raise Refused(f"{run} was not scored with what its task places ({task}): its evaluation is not read")
        if "placed" in registered and (scored.get("sensitivity") or {}).get("reading") != SENSITIVITY_READING:
            raise Refused(f"{run} has no sensitivity reading beside the primary one ({file.name}): it is scored again before it is read")
        goal = self.completed(run)
        moved = registered["moved_thing"][task]
        if moved is None:
            told = {"goal_at_end": goal, "objects_protected_throughout": bool(scored["clean"]), "primary": bool(goal and scored["clean"])}
        else:
            told = primary_outcome(scored, goal_at_end=goal, moved=moved)
        return {**told, "valid": not summary["invalid_reasons"], "ok": bool(told["primary"]) if not summary["invalid_reasons"] else None}

    def version_9_of(self, run: str, file: Path) -> dict[str, Any]:
        """An evaluation of version 9 as it is on record: read whole, or refused by the run's name (framework 0.59.5).

        One that is cut short, is of another version or leaves a correction out is no evaluation of version 9. No step
        reads version 8 of the run in its place: the run is scored again (``score.sh RUN PLACED``) before it is read.
        """
        try:
            scored = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            raise Refused(f"the evaluation of {run} ({file.name}) is not whole: it is scored again before it is read") from None
        found = evaluation_term.problems_of_version_9(scored)
        if found:
            raise Refused(f"the evaluation of {run} ({file.name}) is not one of version 9 ({'; '.join(found)}): it is scored again before it is read")
        return scored

    def version_11_of(self, run: str, file: Path) -> dict[str, Any]:
        """An evaluation of version 11 as the scoring of a run left it: read whole, or refused by the run's name (framework 0.60.0).

        One that is cut short, is of another version, lacks an answer, or was not written by the scoring of a run is no
        evaluation a cycle reads. No step reads version 8 or 9 of the run in its place: the run is scored again
        (``score.sh RUN PLACED``) before it is read.
        """
        try:
            scored = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            raise Refused(f"the evaluation of {run} ({file.name}) is not whole: it is scored again before it is read") from None
        found = evaluation_term.problems_of_version_11(scored)
        if found:
            raise Refused(f"the evaluation of {run} ({file.name}) is not one of version 11 ({'; '.join(found)}): it is scored again before it is read")
        return scored

    def primary_of_version_11(self, run: str, task: str, file: Path, summary: Mapping[str, Any]) -> dict[str, Any]:
        """The primary outcome of a run read by evaluation version 11 (framework 0.60.0): host-only, told to no role, with the keys :meth:`primary` tells.

        Version 11 holds its own goal and its own placements: principle 1 met is the final placement, principle 2 met
        the handling quality, and both the primary outcome, whatever the task moves. An answer that is
        ``undetermined`` is not met. The second registered reading of the same record is told under ``sensitivity``.
        An evaluation that was made with another placed thing than the task's, or whose goal is not the one the
        host's own evaluation of the run has, is refused by the run's name.
        """
        from friday_agent import handling_contact_v11
        from friday_agent.handling import placed_as_registered

        scored = self.version_11_of(run, file)
        if "placed" in self.reg()["scoring"] and placed_as_registered(scored) != self.placed_of(task):
            raise Refused(f"{run} was not scored with what its task places ({task}): its evaluation is not read")
        try:
            told = handling_contact_v11.primary_outcome(scored, goal_at_end=self.completed(run))
        except ValueError as error:
            raise Refused(f"the evaluation of {run} ({file.name}) is not read: {error}") from None
        return {**told, "valid": not summary["invalid_reasons"], "ok": bool(told["primary"]) if not summary["invalid_reasons"] else None}

    def release_tip(self, run: str) -> float | None:
        """Host-only, for the host's report alone: how far the placed thing of a run tipped at its release, as its evaluation measured it."""
        scored = json.loads(self.evaluation_of(run)[0].read_text(encoding="utf-8"))
        return (scored.get("placed") or {}).get("tipped_after_release_deg")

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

    def function_use(self, run: str, info: Mapping[str, Any], function: str) -> dict[str, Any]:
        """What the record of one run shows of one function of the package that ran it, bound to that package (framework 0.39.0).

        The user (2026-12-03 00:54 CST, PROJECT.md D94): "Bind the verification record to the exact package, source
        file, function, and implementation that ran." The package the run's session names, by its label and the
        digest of its files; the file of it that defines the function, by its digest, and the digest the source that
        ran names for that file; the identity of the function's code (:func:`friday_agent.library.function_sha256`);
        and, from the public record, the tool calls made with the function on the call stack and the control steps
        they sent, in all and by the executed skill they were made under
        (:func:`friday_agent.skill_package.function_record`). Only frames in the package's file count: a function of
        that name the part of the task defines again is told as such and is not the package's.
        """
        # Framework 0.45.0: what is read of one run and one function is read once for the length of a step (the records of a run do not change in it).
        memo = self.__dict__.setdefault("_function_use_read", {})
        key = (run, info["package"], function, library.identity_rule_now(), library.bound_names_now())
        if key in memo:
            return copy.deepcopy(memo[key])
        memo[key] = self._function_use(run, info, function)
        return copy.deepcopy(memo[key])

    def _function_use(self, run: str, info: Mapping[str, Any], function: str) -> dict[str, Any]:
        package = self.package_dir(info["package"])
        defined = library.package_functions(package).get(function)
        # The digest of the package is the one that is the same for the package as it was handed over and as it is registered
        # for runs (:func:`package_snapshot`): the registration writes a manifest of its own.
        told: dict[str, Any] = {"function": function, "package": info["package"], "package_snapshot_sha256": package_snapshot(package), "defined_in_the_package": defined is not None}
        if defined is None:
            return told
        summary = json.loads((self.host / run / "summary.json").read_text(encoding="utf-8"))
        source = Path(summary["plan"]["program"]).read_text(encoding="utf-8")
        record = skill_package.function_record(self.function_rows_of(run), source, function)
        if read_once.CHECK and record != skill_package.function_record(read_rows(self.public / run, "record"), source, function):
            raise read_once.Stale(f"what is kept of the public record of {run} tells another thing of `{function}` than the record read anew")
        part = f"{skill_package.PART_PACKAGE}{defined['file']}"
        of_the_package = record["by_part"].get(part, 0)
        told.update(
            file=defined["file"], file_sha256=defined["file_sha256"], file_that_ran_sha256=skill_package.part_digest(source, defined["file"]),
            implementation_sha256=library.function_sha256(package, function), calls_with_an_origin=record["calls_with_an_origin"],
            defined_again_by_the_part=any(name != part for name in record["by_part"]), by_part=record["by_part"],
        )
        if of_the_package and of_the_package == record["tool_calls"]:
            told.update({key: record[key] for key in ("tool_calls", "control_steps", "by_tool", "first_step", "last_step", "under")})
        else:
            # No frame of the package's file (or frames of another definition among them): nothing is claimed for the package's function.
            told.update(tool_calls=0, control_steps=0, by_tool={}, first_step=None, last_step=None, under=[])
        return told

    def function_rows_of(self, run: str) -> Sequence[Mapping[str, Any]]:
        """What the public record of a run holds for a question about a function, read once for the length of a step (framework 0.59.2).

        0.59.1 read the whole record of a run once more for every function of its package that was asked about, so
        that a step read the records of the runs as many times over as the library had functions. The record of a
        run that was taken is not written again: the answers about a run are kept for the length of a step on that
        ground since 0.45.0 (:meth:`function_use`), and the host's record of its calls since 0.44.0
        (``calls_record``). What is kept here is what :func:`function_rows` leaves of the record, and it is given
        again only while the file stands as it stood when it was read
        (:func:`friday_agent.read_once.file_signature`); a file that was written while it was read is not kept.
        ``FRIDAY_READ_ONCE=0`` reads the whole record at every call, as 0.59.1 did, and ``FRIDAY_READ_ONCE=check``
        reads it anew beside what is kept and stops at an answer that differs (:meth:`_function_use`).
        """
        if read_once.OFF:
            return read_rows(self.public / run, "record")
        kept = self.__dict__.setdefault("_function_rows_read", {})
        path = self.public / run / "record.jsonl"
        signature = read_once.file_signature(path)
        found = kept.get(run)
        if found is None or found[0] != signature:
            rows = function_rows(read_rows(self.public / run, "record"))
            if read_once.file_signature(path) != signature:
                kept.pop(run, None)
                return rows
            found = kept[run] = (signature, rows)
        return found[1]

    def with_functions(self, state: Mapping[str, Any], traces: Mapping[str, Mapping[str, Any]], functions: Sequence[str]) -> dict[str, dict[str, Any]]:
        """``traces`` with what each run shows of the named functions of its package (framework 0.39.0): the identity of each
        in the package that produced the run and the tool calls with it on the call stack. The record of a run is read
        only when its package defines the function; what is read is kept with the cycle."""
        if not functions:
            return {run: dict(told) for run, told in traces.items()}
        cache = self.cycle / "functions"
        cache.mkdir(exist_ok=True)
        defined: dict[str, dict[str, str]] = {}
        found = {}
        for run, told in traces.items():
            label = state["runs"][run]["package"]
            if label not in defined:
                package = self.package_dir(label)
                defined[label] = {name: library.function_sha256(package, name) for name in functions if name in library.package_functions(package)}
            calls = {}
            states: dict[str, dict[str, Any]] = {}
            for name in defined[label]:
                path = cache / f"{run}.{name}.json"
                if not path.exists():
                    path.write_text(json.dumps(self.function_use(run, state["runs"][run], name), indent=1, sort_keys=True), encoding="utf-8")
                used = json.loads(path.read_text(encoding="utf-8"))
                calls[name] = int(used.get("tool_calls", 0))
                if self.fifth:
                    # Framework 0.44.0: an entry into the code of the function that the host recorded in that run is an execution of it, whether or
                    # not the function called a tool. Without this an entry whose function calls no tool stayed `untested` whatever ran.
                    from friday_agent import shared_calls

                    record = self.calls_record(run)
                    calls[name] = max(calls[name], int(shared_calls.of_function(record["rows"], name, file=used.get("file"), source=record["source"])["entries"]))
                    # Framework 0.45.0 (PROJECT.md D115): what the record shows of the function running, as one of three: `observed`,
                    # `not_executed` (the host watched the whole run and recorded no entry) or `undetermined`. A claim of scope about a
                    # function is read from this, so that a record that cannot show either way supports no claim (0.44.0 read "no tool
                    # call with it on the call stack" as "it did not run").
                    execution = self.entry_execution(state, name, run)
                    states[name] = {"state": execution.get("state"), "why": execution.get("why")}
            found[run] = {**told, "function_implementations": dict(defined[label]), "function_calls": calls, **({"function_execution": states} if self.fifth else {})}
        return found

    def function_entries(self, handed: Mapping[str, Any], candidate_dir: Path, published_dir: Path) -> list[str]:
        """The entries of a hand-over that name a function of the package that is no shared skill (framework 0.39.0)."""
        shared = {*skill_package.shared_entries(candidate_dir), *skill_package.shared_entries(published_dir)}
        functions = {*library.package_functions(candidate_dir), *library.package_functions(published_dir)}
        return sorted({item["skill"] for item in handed.get("entries") or () if isinstance(item.get("skill"), str) and item["skill"] not in shared and item["skill"] in functions})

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

    def decisions_read(self, state: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        """The decisions on record as the fixed rule reads them (framework 0.56.0; :mod:`friday_agent.across_tasks`).

        In a cycle that brings a decision back on what other tasks showed, each decision is read with what it was made
        on of the other tasks' own skills. One made under the term carries that. One made before it does not: it is
        read from the records its session was given (those of the tasks and those returned to it, which together are
        what its round closed on), where the host still holds that session's hand-over and those runs, and is told as
        read so (``across_read_from``); where it does not, the decision is read without it, and every skill of
        another task's own counts as new to it. Nothing is written. Without the term: :meth:`decisions`.
        """
        decisions = self.decisions()
        if not self.evidence_across_tasks:
            return decisions
        from friday_agent import across_tasks

        given: dict[str, list[dict[str, Any]] | None] = {}
        for key, decision in decisions.items():
            if across_tasks.FIELD in decision:
                continue
            session = str(decision.get("session") or "")
            if session not in given:
                handed = self.dev / session / "handover.json"
                told = json.loads(handed.read_text(encoding="utf-8")) if session.isalnum() and handed.is_file() else {}
                # What a round closes on is what its last session was given: the records of the tasks and, apart from them, the runs that were returned to it.
                records, returned = told.get("records"), told.get("returned_records")
                named = [*[run for listed in (records.values() if isinstance(records, Mapping) else ()) for run in listed], *(returned if isinstance(returned, Mapping) else ())]
                runs = [run for run in dict.fromkeys(named) if run in state["runs"] and state["runs"][run]["valid"]]
                given[session] = learning_cycle.local_skills(self.traces(state, runs)) if runs else None
            if given[session] is not None:
                decision[across_tasks.FIELD] = across_tasks.horizon(given[session], key.split("/", 1)[0])
                decision["across_read_from"] = f"the records session {session} was given"
        return decisions

    # ------------------------------------------------------------------------------- the fixed rule
    def tokens_left(self) -> int:
        """What formal work may still be charged: what is left of the authorization, and no more than the working plan holds.

        Framework 0.32.0. 0.31.0 read what was left of the authorization, of which a reserve for registered
        diagnostics is no part of what a cycle may plan with.
        """
        return self.ledger().room_tokens(self.account())

    def account(self) -> str | None:
        """The account of the ledger every session of this cycle is charged to; None for the campaign's own allowance.

        Framework 0.41.0 (``ledger_account`` of the registration): a scoped account the campaign names and the ledger
        holds (:meth:`friday_agent.ledger.UsageLedger.register_scope`), for work the user bounded otherwise than by a
        token ceiling. A cycle that names none is charged as before.
        """
        named = self.reg().get("ledger_account")
        if named is not None and named not in self.ledger().scopes:
            raise Refused(f"the registration charges its sessions to the account `{named}`, which the ledger does not hold")
        return named

    def fence(self) -> int:
        """The tokens a cycle of a study leaves untouched (framework 0.32.0; 0 for a cycle of no study).

        Every preparation of the sealed comparison at its allowance, of the larger branch until the branch is locked
        (:func:`friday_agent.study.fence_tokens`), and what the registration says the later learning tasks need.
        The user (PROJECT.md D74): "protect the sealed comparison and all required independent preparations, and
        open additional learning passes only when their registered conditions hold."
        """
        told = self.reg().get("study")
        if not told:
            return 0
        lock = study_rules.read_lock(self.host / told["dir"] / study_rules.LOCK_FILE)
        kept = study_rules.fence_tokens(
            arms=None if lock is None else len(lock["arms"]), preparations_per_arm=study_rules.PREPARATIONS_PER_ARM, allowance_tokens=int(told["sealed"]["allowance_tokens_per_preparation"]),
        )
        return kept + int(told.get("kept_for_later_tasks_tokens", 0))

    def stop_margin(self, kind: str) -> int:
        """What has to be left of what formal work may still be charged when a running session of this kind is stopped.

        A session may use its allowance. In a study it may use no more than what formal work still holds above the
        fence, so that a session that runs to its limit leaves the sealed comparison paid for. The operator's
        launcher of an Actor session takes the number from here; :meth:`session_run` uses it itself.

        The launcher counts a session against :meth:`friday_agent.ledger.UsageLedger.room_tokens` and stops it once
        its stream has used more than that less the margin (:mod:`friday_agent.roles`), so the margin is counted
        from the room. Until 2026-11-27 20:50 it was counted from what is left of the authorization, which lies
        above the room by the diagnostic reserve: the margin was larger than the room, and the first session of the
        study was stopped at the first line of its stream, before the model had answered.
        """
        led, allowance = self.ledger(), int(self.reg()["allowances_tokens"][kind])
        room = led.room_tokens(self.account())
        state = self.load() if self.reg().get("ring_fence") else {}
        ring = self.ring(state)
        if ring is not None and not ring.get("released"):
            # Framework 0.33.0: a session of the independent round is stopped at what its ring still holds; every other session
            # at what formal work holds above the ring. Once the ring is released (0.33.1) the ordinary rule below holds.
            opened = state.get("open_session") or {}
            of_the_round = opened.get("role") in self.ring_roles() and opened.get("trigger") not in ("curator_request", "adaptation_to_a_candidate")
            return room - (min(allowance, ring["left"], room) if of_the_round else min(allowance, max(0, room - ring["left"])))
        if not self.reg().get("study"):
            # Framework 0.39.0 (`stop_safety_tokens`): a session is stopped when a message of its stream crosses the line, and one
            # message can be tens of thousands of tokens. A cycle may therefore keep at least so much of what formal work holds
            # out of every session's reach, so that the message that crosses the line cannot reach what lies beyond formal work
            # (the user, 2026-12-03: "Keep the diagnostic reserve intact."). It changes nothing while more than that is left
            # beside the session's allowance.
            return max(int(self.reg().get("stop_safety_tokens", 0)), room - allowance)
        return room - min(allowance, max(0, room - self.fence()))

    def session_tokens(self, session: str) -> int:
        """What a session of this cycle was charged, from the host's record of it; 0 for one that has no record of its end."""
        from friday_agent.ledger import budget_tokens

        path = self.dev / session / "session.json"
        usage = json.loads(path.read_text(encoding="utf-8")).get("usage") if path.is_file() else None
        return int(budget_tokens(usage)) if usage else 0

    def ring_roles(self) -> tuple[str, ...]:
        """The roles whose sessions of a pass are charged to the ring: the Proposer and the Actor, or those the registration names.

        Framework 0.37.0 (``ring_fence.sessions``): a ring kept for the Actor's revision alone leaves the Proposer's
        session to the ordinary rule, so that a proposal, or the correction of a refused one, cannot use up what a
        revision after a counterexample needs.
        """
        named = (self.reg().get("ring_fence") or {}).get("sessions")
        roles = tuple(named) if named else ("proposer", "actor")
        if not roles or any(role not in ("proposer", "actor") for role in roles):
            raise Refused("`ring_fence.sessions` names the Proposer, the Actor, or both")
        return roles

    def ring(self, state: Mapping[str, Any]) -> dict[str, int] | None:
        """The allocation ring-fenced for the independent Proposer round and a revision by the Actor; None when the registration names none.

        Framework 0.33.0 (``ring_fence.tokens``). Charged to it: the sessions of this cycle's passes, which are the
        Proposer's sessions that no check of the Curator opened and the Actor's sessions that are no adaptation. What
        it still holds is kept from every other session of the cycle, used or not.
        """
        told = self.reg().get("ring_fence")
        if not told:
            return None
        roles = self.ring_roles()
        spent = sum(
            self.session_tokens(str(entry["session"])) for entry in self.log().entries()
            if entry["step"] == "trigger" and entry.get("role") in roles and ((entry.get("role") == "proposer" and entry.get("trigger") != "curator_request") or (entry.get("role") == "actor" and entry.get("trigger") != "adaptation_to_a_candidate"))
        )
        left = max(0, int(told["tokens"]) - spent)
        if state.get("ring_released"):
            # Framework 0.33.1 (the user, 2026-11-29 19:36): "Once that work is complete, release its actual unused balance to the
            # Curator pilot." What the round did not use is formal work's again, for every session.
            return {"tokens": int(told["tokens"]), "spent": spent, "left": 0, "released": True, "unused_when_released": int(state["ring_released"]["unused"])}
        return {"tokens": int(told["tokens"]), "spent": spent, "left": left}

    @staticmethod
    def round_over(state: Mapping[str, Any], told: Mapping[str, Any]) -> bool:
        """Whether the independent round of the cycle is complete (framework 0.33.1): no session of it is open, no run is due,
        the Actor has been handed every run that calls for it, and the fixed rule calls the Proposer for no further pass."""
        opened = state.get("open_session") or {}
        of_the_round = opened.get("role") in ("proposer", "actor") and opened.get("trigger") not in ("curator_request", "adaptation_to_a_candidate")
        proposer_open = bool(told["proposer_triggers"]) and not told["proposer_stopped"] and told["trials_left"] > 0 and told["passes_left"] > 0
        return not (of_the_round or state.get("to_run") or told["unseen_runs"] or proposer_open)

    def current_runs(self, state: Mapping[str, Any]) -> list[str]:
        """The valid runs on record of the code of the learning task that runs now, with the published version."""
        return [
            run for run, info in state["runs"].items()
            if info["task"] == self.task and info["valid"] and info["session"] == state["part"] and info["package"] == self.published_label(state)
        ]

    def curator_sessions(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The Curator's sessions of a cycle against the number registered: the one count every decision of the host reads (framework 0.43.3).

        A session that corrects the cases of a hand-over's checks and nothing else uses none of the role's sessions
        (the user, 2026-12-05, PROJECT.md D112: "This correction should affect only the list of starts and should not
        consume the Curator's correction allowance"). 0.43.2 took that into account where the fixed rule opens a
        session, and not where the close of a round decides whether the second-ranked candidate may be tried, nor
        where a correction of the cases is itself to be opened: one count, read in one place, serves all of them.
        ``correction_of_the_cases_due``: a hand-over named a case that is not eligible and its correction is not
        opened yet; that session may be opened also when no session of the role is left.
        """
        registered = int(self.reg()["limits"]["sessions"]["curator"])
        opened = list(state["sessions"]["curator"])
        exempt = [session for session in state.get("starts_corrections") or () if session in opened] if self.fifth else []
        refused = state.get("last_refused") or {}
        due = bool(self.fifth and refused.get("role") == "curator" and refused.get("starts_only") and not state.get("open_session"))
        return {"registered": registered, "opened": len(opened), "corrections_of_the_cases_that_use_none": len(exempt), "used": len(opened) - len(exempt), "left": registered - (len(opened) - len(exempt)),
                "correction_of_the_cases_due": due}

    def cycle_state(self, state: Mapping[str, Any]) -> dict[str, Any]:
        """The state the fixed rule reads, from the record of the cycle and the registration."""
        registered = self.reg()
        limits = registered["limits"]
        told = self.traces(state, [run for run, info in state["runs"].items() if info["valid"]])
        notes = self.out_dir(state["part"]) / "notes.md" if state.get("part") else None
        proposer = learning_cycle.proposer_triggers(
            traces=told, runs_of_current_code=self.current_runs(state), notes=notes.read_text(encoding="utf-8") if notes is not None and notes.is_file() else None,
            # Framework 0.41.0: each of the questions of a task is the Proposer's own choice, so the review of a success is offered at every pass.
            second_pass=state["passes"] >= 1 and not self.fourth, revised_skills=state.get("revised_skills", []), expectations=state.get("expectations") or (),
            questions=[item["question"] for item in state.get("questions") or ()], review=self.second, review_first=self.third,
            # Framework 0.47.0: in a cycle whose Actor is registered with version 10 of its harness, what the matched runs show of a prediction of
            # the last revision is reported to the session that reviews the result and is no trigger.
            **({"predictions_reported": True} if self.named_starts else {}),
        )
        shared = sorted(skill_package.shared_entries(self.published_dir(state)))
        curator = {} if state.get("curation_closed") else learning_cycle.curator_triggers(
            traces=told, revised_since_curation=state["revised_since_curation"], shared=shared, decisions=self.decisions_read(state),
            # Framework 0.56.0: where the registration says so, what another task's own skill showed since a decision is a trigger as well.
            **({"across": True} if self.evidence_across_tasks else {}),
            # Framework 0.57.0: where the registration says so, such a decision awaits nothing: whether the session looks at it again is its choice.
            **({"selective": True} if self.selective_review else {}),
        )
        if state.get("continuation") and state.get("curation") is None and not state.get("curation_closed"):
            # Framework 0.38.0: a cycle that continues from a hand-over of the Curator calls the Curator on it, first of all its
            # triggers, until a hand-over of this cycle is taken.
            curator = {"continuation": [state["continuation"]["session"]], **curator}
        used = {role: len(sessions) for role, sessions in state["sessions"].items()}
        later = dict(registered["left_for_later_tokens"])
        if self.second:
            # Framework 0.33.1 (the user: "Budget for the Curator to receive the final results"): an adaptation leaves the return
            # of the results and every adaptation still to be made after it.
            waiting = len((state.get("verification") or {}).get("adaptations") or ())
            later["adaptation"] = int(later.get("adaptation", 0)) + max(0, waiting - 1) * int(registered["estimates_tokens"]["actor"])
        found = {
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
            # In a study the fence is kept like the registered reserve: no conditional session opens that would cut into it.
            "tokens_left": self.tokens_left(), "reserve_tokens": registered["reserve_tokens"] + self.fence(),
            "estimates": registered["estimates_tokens"], "later": later,
        }
        if self.fifth:
            # Framework 0.43.2 (PROJECT.md D112): a session that corrects the cases of a hand-over's checks, and nothing else, uses none of the Curator's sessions.
            # Framework 0.43.3: by the one count of the Curator's sessions (:meth:`curator_sessions`).
            found["sessions_left"]["curator"] = self.curator_sessions(state)["left"]
        if self.third and state.get("last_refused"):
            found["correcting"] = state["last_refused"]["role"]
        if self.third:
            found["review_first"] = True
        if self.fourth:
            self.pilot_state(state, found)
        if registered.get("ring_fence"):
            # The ring is kept while the independent round is open. When the round is over what it did not use is released:
            # the state then names no ring, and every session is opened by the ordinary rule.
            over = bool(state.get("ring_released")) or (self.second and self.round_over(state, found))
            found["independent_round_over"] = over
            if not over:
                found["ring_fence_left"] = self.ring(state)["left"]
                found["ring_fence_kinds"] = [f"pass_{role}" for role in self.ring_roles()]
        return found

    def next_step(self, state: Mapping[str, Any] | None = None) -> dict[str, Any]:
        state = self.load() if state is None else state
        if state.get("to_run"):
            return {"step": "runs", "runs": [run["name"] for run in state["to_run"]]}
        if state.get("refusals"):
            return {"step": "stop", "why": ["the host refused a step: " + "; ".join(state["refusals"])]}
        if self.fourth:
            step = self.pilot_step(state)
            if step is not None:
                return step
        if self.third and state.get("awaiting_validation") and not state["awaiting_validation"].get("rechecked") and self.reg().get("revision_after_checks") != "the_users_approval":
            # Framework 0.37.0 (the user, 2026-12-01): "Test the submitted candidate as written first. Freeze any revision
            # separately and recheck the counterexample and earlier passing controls."
            return {"step": "recheck", "package": state["awaiting_validation"]["package"], "why": "the Curator revised the candidate after its checks came back: the revision is frozen apart and run from the cases of those checks"}
        if state.get("awaiting_validation"):
            # Framework 0.33.1 (the user, 2026-11-29 19:36): "If it produces a revised candidate at that point, mark that version as
            # awaiting validation and bring me the evidence and estimate before a second pair of adaptations."
            # Framework 0.39.0 (the user, 2026-12-03 00:54 CST: "Keep the tested candidate frozen. Bring any proposed code change,
            # retest plan, and cost back for approval."): with `revision_after_checks: "the_users_approval"` the revision is not
            # rechecked either, and the cycle stops here.
            return {"step": "stop", "why": [f"the Curator revised the candidate after the adaptations of this cycle: `{state['awaiting_validation']['package']}` awaits validation, and a second pair of adaptations is the user's decision"]}
        told = self.cycle_state(state)
        if self.fifth and self.curator_sessions(state)["correction_of_the_cases_due"]:
            # Framework 0.43.3: the correction of the cases that is due uses none of the role's sessions, so it can be opened when none is left;
            # what it costs is charged like any session, and the rule still asks whether it is affordable.
            told = {**told, "sessions_left": {**told["sessions_left"], "curator": max(1, told["sessions_left"]["curator"])}}
        retest_only = False
        if self.fifth and told.get("passes_left", 1) <= 0 and self.retestable(state):
            # Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "Once both independent question slots are used, `q2` may still receive
            # its one optional retest if it meets the existing eligibility conditions and session, episode and budget limits permit it.").
            # The retest uses no question of the task, so the rule is asked as if one were left: it still asks for a trigger, a trial,
            # a session of the Proposer and the tokens. The session is told that it may test the open question again or stop.
            told, retest_only = {**told, "passes_left": 1}, True
        step = learning_cycle.next_step(told)
        if retest_only and step.get("role") == "proposer":
            step = {**step, "retest_only": [item["name"] for item in self.retestable(state)], "why": "the questions of the task are asked, and one of them is still open: it may be tested again once, which uses no question"}
        refused = state.get("last_refused") or {}
        if self.fifth and step.get("role") == "curator" and refused.get("role") == "curator" and refused.get("starts_only") and not state.get("open_session"):
            # Framework 0.43.2 (PROJECT.md D112): the session the rule calls corrects the cases of the hand-over that named a case that is not eligible,
            # and nothing else of it. The step says so, and that it counts as none of the role's corrections.
            step = {**step, "corrects": refused["session"], "corrects_the_cases_alone": True, "counts_as_a_correction": False}
        return self.correction_named(state, step)

    def correction_named(self, state: Mapping[str, Any], step: dict[str, Any]) -> dict[str, Any]:
        """The step, with the session its session corrects where the registration says so (framework 0.51.0; :func:`friday_agent.carried_forward.corrects`).

        The fixed rule calls the Curator or the Proposer again after a hand-over the host refused, on the estimate of
        a correction, and before 0.51.0 it did not say which hand-over the session corrects: a driver that takes the
        step as it is told prepared a session that was given neither the refused hand-over nor the reason. The step
        now names it, when the session is called on the trigger the refused one was opened on.
        """
        if not self.carry_forward or step.get("step") != "session":
            return step
        from friday_agent import carried_forward

        refused = state.get("last_refused") or {}
        trigger = None
        if refused.get("session") and refused.get("role") in carried_forward.ROLES:
            try:
                trigger = self.handover(refused["session"]).get("trigger")
            except (OSError, ValueError):
                trigger = None
        named = carried_forward.corrects(step, refused=refused, refused_trigger=trigger, open_session=state.get("open_session"))
        return step if named is None else {**step, "corrects": named}

    # ------------------------------------------------------------------------------- the fourth version of the harness (framework 0.41.0)
    def pilot_state(self, state: Mapping[str, Any], found: dict[str, Any]) -> None:
        """What the fixed rule reads of a cycle of the fourth version beside the rest: how many sessions each phase still has."""
        from friday_agent import cycle_four

        terms, book = self.pilot_terms(), state.get("pilot") or {}
        verification = state.get("verification") or {}
        correcting = (state.get("last_refused") or {}).get("role") == "actor" and not (book.get("challenge") or {}).get("corrected")
        if verification.get("adaptations"):
            found["sessions_left"]["actor"] = 1     # an adaptation is counted by `adaptations_left`
        else:
            found["sessions_left"]["actor"] = max(0, terms["challenge_revisions"] - int((book.get("challenge") or {}).get("revisions", 0))) + (1 if correcting else 0)
        found["passes_left"] = terms["questions"] - state["passes"]
        if state.get("curation") is None and not state.get("curation_closed") and (book.get("first") or {}).get("frozen"):
            found["curator_triggers"] = {cycle_four.CURATOR_TRIGGER: [state["part"]], **found["curator_triggers"]}

    def pilot_step(self, state: Mapping[str, Any]) -> dict[str, Any] | None:
        """The step a cycle of the fourth version takes where its own rule decides; None where the rule of the third version does.

        Until a version of the first program is frozen: the Actor for the run that did not meet the registered
        outcome, or the stop when none did within the registered revisions. After the Curator's checks: the retest
        of a repaired adapter, the decision on the candidate (``settle``), and the Curator's next candidate when the
        first did not enter the library.
        """
        from friday_agent import cycle_four

        book = state.get("pilot") or {}
        first = book.get("first") or {}
        refused = state.get("last_refused") or {}
        if first.get("stopped"):
            return {"step": "stop", "why": [first["stopped"]]}
        if state.get("part") is None:
            return None
        if not first.get("frozen"):
            if state.get("open_session"):
                return {"step": "stop", "why": [f"the session {state['open_session']['session']} is open: its hand-over is taken first"]}
            if state.get("unseen"):
                return {"step": "session", "role": "actor", "trigger": "new_development_evidence", "records": list(state["unseen"]), "phase": "first",
                        **({"corrects": refused["session"]} if refused.get("role") == "actor" else {})}
            return {"step": "stop", "why": ["the first program has no run that can be judged: the operator reads why (a run that is not valid after its repeat)"]}
        if self.fifth:
            # Framework 0.43.0: a pair that waits for a look or for its session, and the Actor for a counterexample found late,
            # before the results of the checks go back to the Curator.
            step = self.five_step(state)
            if step is not None:
                return step
        repair = book.get("repair") or {}
        waiting = state.get("awaiting_validation")
        if waiting and (waiting.get("documentation_only") or waiting.get("rechecked") or waiting.get("not_run")):
            return {"step": "settle", "why": "the candidate's checks and the runs of its repair are on record: the host decides by the registered rule"}
        if waiting:
            return None     # the recheck of a candidate whose code changed after its checks: the third version's step
        if state.get("verification") is None and state.get("candidate_awaiting_checks"):
            if repair.get("kind") == cycle_four.REPAIR_KINDS[1] and not repair.get("retested"):
                return {"step": "retest", "task": repair["task"], "why": "the adapter of one task was repaired: that task's cases are run again with the new copy"}
            return {"step": "settle", "why": "the Curator's hand-over is final: the host decides by the registered rule"}
        if book.get("second_due") and not state.get("open_session"):
            return {"step": "session", "role": "curator", "trigger": cycle_four.SECOND_TRIGGER, "records": [], "triggers": {cycle_four.SECOND_TRIGGER: [book["second_due"]["candidate"]]},
                    **({"corrects": refused["session"]} if refused.get("role") == "curator" else {})}
        if state.get("curation_closed"):
            return {"step": "stop", "why": ["the Curator's decision on this task is settled: " + "; ".join(f"{item['candidate']}: {item['decision']}" for item in book.get("settled") or ())]}
        return None

    def judge_first(self, state: dict[str, Any]) -> str | None:
        """Read the run of the current version of the first program from its one start, by the registered primary outcome (CPU).

        The user: "As soon as one version completes the task and meets both quality principles, freeze it and hand it
        to the Proposer with the development records, including earlier failures ... If no version qualifies, record
        where the task stopped". The outcome is the host's and is told to no role as such; what a role is told of a
        run is its public record, whether the task was completed, and the evaluator's word about each principle.
        """
        from friday_agent import cycle_four

        book, terms = self.pilot_book(state), self.pilot_terms()
        first = book["first"]
        if first["frozen"] or first["stopped"] or state.get("part") is None or state.get("to_run"):
            return None
        cases = self.reg()["cases"][self.task][terms["start"]]["cases"]
        runs = [run for run, info in state["runs"].items() if info["task"] == self.task and info["session"] == state["part"] and (info["cases"], info["case"]) == (cases, terms["start"])]
        if not runs:
            return None
        valid = [run for run in runs if state["runs"][run]["valid"]]
        told = self.primary(valid[-1], self.task) if valid else {"ok": None}
        verdict = cycle_four.first_judgement(valid=bool(valid), primary=told["ok"], revisions=int(first["revisions"]), limit=terms["first_revisions"])
        state["judged_pass"] = state["passes"]
        if first.get("judged") == [state["part"], runs[-1], first["revisions"]]:
            return verdict
        first["judged"] = [state["part"], runs[-1], first["revisions"]]
        self.log().add("first_program_judged", chosen_by="rule", evidence=runs[-1:], part=state["part"], run=valid[-1] if valid else None, revisions=first["revisions"], verdict=verdict,
                       outcome={key: told.get(key) for key in ("goal_at_end", "final_placement", "handling_quality", "primary", "objects_protected_throughout") if key in told})
        if verdict == "frozen":
            first["frozen"] = {"part": state["part"], "run": valid[-1], "revisions": first["revisions"]}
            state["unseen"] = []
            # The run that qualified is no counterexample: it calls no revision by itself, whatever a step of it showed. After the
            # freeze the Actor is called for a trial of a question, or for the retest of its own revision.
            state.setdefault("handled", []).append(valid[-1])
            book["challenge"]["tests_judged"] += [run for run in state.get("tests_unseen") or () if run not in book["challenge"]["tests_judged"]]
            self.log().add("first_program_frozen", chosen_by="rule", evidence=[valid[-1]], part=state["part"], revisions=first["revisions"], start=terms["start"],
                           what="this version completed the task and met both principles from its start: it is frozen and handed to the Proposer with the development records, earlier failures included")
            if self.fifth:
                self.ordinary_plan(state)       # framework 0.43.0: the one ordinary development start the host drew, beside the Proposer's cases
        elif verdict == "revise":
            state["unseen"] = [valid[-1]]
        elif verdict == "stopped":
            state["unseen"] = []
            first["stopped"] = (f"no version of the first program completed the task and met both principles from its start within {terms['first_revisions']} revision(s): "
                                f"the task stops at the Actor's stage, with the part of session {state['part']} as its last version")
            self.log().add("first_program_stopped", chosen_by="rule", evidence=[valid[-1]], part=state["part"], revisions=first["revisions"], why=first["stopped"])
        else:
            state["unseen"] = []
        return verdict

    def read_trial(self, state: dict[str, Any], run: str) -> dict[str, Any] | None:
        """What the run of a trial of a question says of the prediction made for it and of the question (:func:`friday_agent.cycle_four.trial_reading`)."""
        from friday_agent import cycle_four

        info = state["runs"][run]
        trial = state["trials"].get(info.get("handed_case") or "")
        book = self.pilot_book(state)
        question = next((item for item in book["questions"] if trial is not None and item["session"] == trial.get("proposer")), None)
        if trial is None or question is None or not info["valid"]:
            return None
        told = self.traces(state, [run])[run]
        answers = (state.get("quality") or {}).get("answers", {}).get(run) or {}
        signs = learning_cycle.counterexample_signs(completed=told["completed"], contradicted=told["contradicted"], answers=list(answers.values()))
        predicted = next((item for item in question["predicts"] if item.get("trial") == trial["name"]), None)
        reading = cycle_four.trial_reading(predicted=predicted, completed=bool(told["completed"]), answers=answers, executed={name: entry.get("executed", 0) for name, entry in told["skills"].items()},
                                           exercises=question["exercises"], signs=signs)
        reading.update(run=run, trial=trial["name"], handed_as=info.get("handed_case"), kind=trial["kind"], program=info["session"], library=info["package"])
        unmade = False
        if self.fifth and trial.get("during"):
            # Framework 0.52.0: a trial that asked for a change during the episode. Whether the host made it is read from the host's summary of the
            # run. When its moment never came nothing was changed: the prediction, which was made for the changed scene, is not read, and the
            # question stays open. What the run itself shows (a sign of a counterexample) is read as of any run.
            made = (self.run_facts(run).get("change") or {}).get("made")
            reading["change_made"] = made
            if made is not True:
                unmade = True
                reading.update(prediction_held=None, question_open=True)
        question["readings"].append(reading)
        cases = [item for item in question["readings"] if item["kind"] == "case"] or question["readings"]
        latest = {item["trial"]: item for item in cases}
        question["open"] = bool(latest) and all(item["question_open"] for item in latest.values())
        self.log().add("trial_read", chosen_by="rule", evidence=[run], question=question["name"], proposer=question["session"], **{key: reading.get(key) for key in ("trial", "kind", "program", "library", "prediction_held", "counterexample", "signs", "exercised", "question_open", "differs_in")},
                       **({"change_made": reading["change_made"]} if "change_made" in reading else {}))
        if reading["question_open"]:
            self.log().add("question_open", chosen_by="rule", evidence=[run], question=question["name"], proposer=question["session"], observed=signs, exercises=question["exercises"],
                           what="the moment of the change the trial asked for never came in this run, and nothing was changed: what the question asks about is untested, and the question is still open" if unmade else
                                "the code failed before any skill the question is about was executed: the failure is on record as a counterexample, and the question is still open")
        return reading

    def judge_tests(self, state: dict[str, Any]) -> None:
        """After the retest of a revision made in the Proposer's phase: a run that still shows a sign goes back to the Actor while a revision is left."""
        book, terms = self.pilot_book(state), self.pilot_terms()
        tests = [run for run in state.get("tests_unseen") or () if run not in book["challenge"]["tests_judged"] and state["runs"][run]["session"] == state["part"]]
        if not tests or state.get("unseen"):
            return
        book["challenge"]["tests_judged"] += tests
        told = self.traces(state, tests)
        answers = (state.get("quality") or {}).get("answers") or {}
        signs = {run: learning_cycle.counterexample_signs(completed=told[run]["completed"], contradicted=told[run]["contradicted"], answers=list((answers.get(run) or {}).values())) for run in tests}
        failing = [run for run in tests if signs[run]]
        if not failing:
            if self.fifth:
                self.comparison_tested(state, failing, left=0)
            return
        left = terms["challenge_revisions"] - int(book["challenge"]["revisions"])
        late = self.five_book(state)["late"] if self.fifth else {}
        after_late = bool((late.get("retest") or {}).get("session") == state["part"])
        if after_late:
            # Framework 0.43.0: the retest of a revision made after a late counterexample is held to the allowance of that kind.
            left = self.five_terms()["late_revisions"] - int(late["revisions"])
        self.log().add("counterexample", chosen_by="rule", evidence=failing, proposer=None, signs=sorted({sign for run in failing for sign in signs[run]}), in_the_trials={},
                       in_the_runs_the_actor_was_not_given={run: signs[run] for run in failing}, part=state["part"], library=state["published"],
                       what="the retest of a revision still shows a sign" + ("" if left > 0 else ": no revision of this phase is left, and the counterexample stays on record as it is"))
        if self.fifth and self.comparison_tested(state, failing, left=left):
            return
        if left > 0:
            state["unseen"] = failing
            if after_late:
                late["pending"] = list(failing)
        elif self.fifth:
            # Framework 0.43.3: no revision is left, and the counterexample stays on record against the version that produced it. It is judged:
            # 0.43.2 left it among the runs the Actor had not been given, so the rule that reads the trials of a later question raised it
            # again as that question's counterexample, and a trial the program completed was not recorded as handled.
            state.setdefault("handled", []).extend(run for run in failing if run not in state.get("handled", []))

    def pilot_actor_arguments(self, state: dict[str, Any], *, new_task: bool, adaptation: bool, corrects: str | None) -> list[str]:
        """The arguments of an Actor's preparation that say which session of which phase it is, and count it (version 8 of the Actor's harness)."""
        book, terms = self.pilot_book(state), self.pilot_terms()
        first = book["first"]
        phase = "challenge" if first["frozen"] else "first"
        counted = book[phase]
        # Framework 0.43.0: a revision after a counterexample found late has an allowance of its own. It is told as what it is: a
        # revision after the first freeze, with its number among those made since and the most that can still be made.
        late = self.five_book(state)["late"] if (self.fifth and first["frozen"] and not new_task and not adaptation and self.five_book(state)["late"]["pending"]) else None
        if late is not None:
            counted = late
        if new_task or adaptation:
            number, limit = 0, terms["first_revisions"] if new_task else 0
        else:
            if corrects is None:
                counted["revisions"] = int(counted["revisions"]) + 1
                counted["corrected"] = False
            else:
                counted["corrected"] = True
            number, limit = int(counted["revisions"]), terms["first_revisions"] if phase == "first" else terms["challenge_revisions"]
            if late is not None:
                made = int(book["challenge"]["revisions"])
                number, limit = made + int(late["revisions"]), made + self.five_terms()["late_revisions"]
        told = ["--pilot-phase", phase, "--revision", f"{number}:{limit}"]
        if phase == "first" and not new_task and not adaptation and number >= limit:
            told.append("--diagnosis")
        (self.cycle / "scope").mkdir(exist_ok=True)
        path = self.cycle / "scope" / f"{state['published']}.md"
        path.write_text(self.scope_text(state), encoding="utf-8")
        if not adaptation and self.offered(state):
            told.append("--reuse")      # framework 0.42.0: the library offers a callable entry, and the session says what its part takes from it
        return [*told, "--library-scope", str(path)]

    # ------------------------------------------------------------------------------- the frontier of the library (framework 0.42.0)
    def frontier(self) -> dict[str, Any]:
        """The host's record of every candidate put forward for the library (``frontier.json`` beside the versions); empty for a library without one.

        The user's answer of 2026-12-04 (PROJECT.md D98): "maintain a **Skill Transfer Frontier** that records what
        the Curator predicts could transfer, what later Actors actually use or change, and what the evidence supports
        for each version in each task." One entry for each candidate, under an ID that stays with it.
        """
        path = self.library / "frontier.json"
        told = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"entries": {}}
        told.setdefault("notes", [])      # framework 0.42.2: the Curator's dated notes, ideas kept beside the entries
        return told

    def frontier_save(self, told: Mapping[str, Any]) -> None:
        path = self.library / "frontier.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(told, indent=1, sort_keys=True), encoding="utf-8")
        temporary.replace(path)

    def offered(self, state: Mapping[str, Any]) -> dict[str, str]:
        """The callable entries the published version offers: the name of each function or shared skill to the ID of its entry of the frontier."""
        package = self.published_dir(state)
        names = {*skill_package.shared_entries(package), *library.package_functions(package)}
        return {entry["callable"]: key for key, entry in sorted(self.frontier()["entries"].items()) if entry.get("callable") in names and not entry.get("withdrawn")}

    def scope_text(self, state: Mapping[str, Any]) -> str:
        """``library_scope.md`` for the published version: every callable entry with its version, what it depends on, where it came from and its evidence (:func:`friday_agent.cycle_four.scope_text`)."""
        from friday_agent import cycle_four

        package = self.published_dir(state)
        entries = self.frontier()["entries"]
        shared, functions = skill_package.shared_entries(package), library.package_functions(package)
        language = {key: entry["language"] for key, entry in entries.items()}
        of_task = {entry["task"]: entry["language"] for entry in entries.values()} | {name: task["language"] for name, task in self.reg()["tasks"].items()}
        told = []
        for name, key in sorted(self.offered(state).items()):
            entry = entries[key]
            version = library.entry_identity(package, name)
            since = next((item["library"] for item in entry.get("versions") or () if item["implementation_sha256"] == version), state["published"])
            evidence: dict[str, Any] = {}
            for task, found in sorted((entry.get("evidence") or {}).items()):
                if found.get("version") == version:
                    evidence[of_task.get(task, task)] = {"status": found["status"], "starts": found.get("starts") or [],
                                                         # Framework 0.43.3: what a cycle of the fifth version recorded claim by claim, and what the Curator read of the caller.
                                                         # Framework 0.44.0: each reading of a caller with the copy it was made of (`use`).
                                                         # Framework 0.45.0: and with the code of the entry it was made with (`version`, `callers`).
                                                         **({key: found.get(key) for key in ("claims", "relied", "confirmed", "use", "copy", "callers", "version") if key in found} if (self.fifth and found.get("claims")) else {})}
            for task, use in sorted((entry.get("uses") or {}).items()):
                if use.get("version") == version and use.get("runs_reached") and of_task.get(task, task) not in evidence:
                    evidence[of_task.get(task, task)] = {"status": "used" if use.get("ok_runs") else "used_not_met", "starts": use.get("starts") or []}
            told.append({"name": name, "is": "a shared skill of the catalog" if name in shared else "a function", "file": (functions.get(name) or {}).get("file") or "skill_model.json", "version": version[:12], "since": since,
                         "depends_on": [item for item in library.reaches(package, name) if item != name], "from": language[key], "evidence": evidence})
            # Framework 0.46.0: the host's record that the package this version of the entry was released with passed the check of names, kept apart from its evidence.
            checked = next((item.get("compatibility") for item in entry.get("versions") or () if item["implementation_sha256"] == version and item.get("compatibility")), None)
            if checked:
                told[-1]["compatibility"] = dict(checked)
        if self.fifth:
            # Framework 0.43.3 (PROJECT.md D113): each claim is told as what it is, so that a later session reads exactly what the evidence supports.
            from friday_agent import cycle_five

            return cycle_five.scope_text(told)
        return cycle_four.scope_text(told)

    def reuse_take(self, state: Mapping[str, Any], session: str, package_label: str) -> list[str]:
        """Read what a part says it takes from the library (``reuse.json``) and check it against its files; refusals as texts about the file, empty when it is taken.

        Asked of a session only when the library it was given offers a callable entry. What is said is put on record
        with what the host reads from the source itself, which is recorded whether the session listed it or not.
        """
        from friday_agent import cycle_four
        from friday_agent.transfer_round import REUSE_FILE

        if not (self.handover(session).get("pilot") or {}).get("reuse_record"):
            return []
        out, package = self.out_dir(session), self.package_dir(package_label)
        handed, unread = learning_cycle.read_hand_over(out, REUSE_FILE)
        if unread:
            return list(unread)
        program = (out / "program.py").read_text(encoding="utf-8")
        declaration = json.loads((out / "skill_model.json").read_text(encoding="utf-8"))
        read = cycle_four.uptake_of(program, declaration, package)
        defines = sorted(name for name in _functions_of(program))
        entries = sorted({*skill_package.shared_entries(package), *library.package_functions(package)})
        refusals = cycle_four.reuse_refusals(handed, entries=entries, calls=sorted(read["functions_called"]), registers=read["registered_from_the_catalog"], defines=defines)
        if not refusals:
            self.log().add("reuse_recorded", chosen_by=f"actor:{session}", session=session, package=package_label, said=[dict(item) for item in handed],
                           read={"functions_called": {name: told["called_by"] for name, told in read["functions_called"].items()}, "registered_from_the_catalog": read["registered_from_the_catalog"],
                                 "derived": read["derived"], "incorporated": read["incorporated"]})
        return refusals

    def status(self) -> dict[str, Any]:
        state = self.load()
        told = self.cycle_state(state)
        brief = {key: told[key] for key in ("candidate_awaiting_checks", "verification", "unseen_runs", "trials_left", "passes_left", "verification_trials_left", "adaptations_left", "sessions_left", "proposer_stopped", "tokens_left")}
        if self.reg().get("ring_fence"):
            brief["ring_fence"] = {**self.ring(state), "independent_round_over": told.get("independent_round_over")}
        brief["proposer_triggers"] = {name: len(value) for name, value in told["proposer_triggers"].items()}
        brief["curator_triggers"] = {name: len(value) for name, value in told["curator_triggers"].items()}
        brief["to_run"] = [run["name"] for run in state.get("to_run") or ()]
        if self.fifth:
            # Framework 0.43.2 (PROJECT.md D112): "Count research questions separately from executed trials."
            # Framework 0.43.3: by the one rule the report by activity and the boundary use as well, with the episodes attempted and not valid,
            # and the Curator's sessions by the one count the host's decisions read.
            brief["questions"] = self.question_counts(state)
            brief["curator_sessions"] = self.curator_sessions(state)
        return {"next": self.next_step(state), "state": brief}

    # ------------------------------------------------------------------------------- the catalog, cases and scenes
    def catalog(self, state: Mapping[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
        """The development cases the host can run again, by task: the registered ones and the trials of this cycle.

        The rule of inclusion is the registration's and the same for every task: every development case registered
        for a task whose frozen part is on record. Sealed starts are in no list of the registration.
        """
        found: dict[str, dict[str, dict[str, Any]]] = {}
        for task, listed in self.reg()["cases"].items():
            # Framework 0.45.2: a case of an earlier task that is a scene the host made for a pair is kept on record under the name the
            # host registered it with, and the catalog's name stands beside it (:meth:`registered_case`). A run from it is a run from the
            # catalog's case. 0.45.1 and earlier compared the registered name with the catalog's and listed no run of such a case, so a
            # later Curator was told that nothing had run from it and that it was not eligible.
            earlier = task != self.task
            found[task] = {
                case: {"scene": told["scene"], "cases": told["cases"], "runs": sorted(run for run, info in state["runs"].items() if info["task"] == task and info["cases"] == told["cases"] and info["valid"]
                                                                                      and (info["case"] == case or (earlier and info.get("handed_case") == case)))}
                for case, told in listed.items()
            }
        for neutral, trial in state["trials"].items():
            if trial.get("scene_of_the_trial"):
                found.setdefault(self.task, {})[neutral] = {"scene": trial["words"], "cases": trial["cases"], "runs": sorted(run for run, info in state["runs"].items() if info["task"] == self.task and info["case"] == trial["case"] and info["cases"] == trial["cases"] and info["valid"])}
        if self.cites:
            # Framework 0.46.0 (the user, 2026-12-07, PROJECT.md D117: "Use the existing resolver so all three paths identify the same
            # registered initial state."): the runs of a case are the valid runs of its task that began from the start the case is
            # registered as (:meth:`registered_start`), under whatever name each was launched. Two names of one start list the same
            # runs; one name in two tasks does not. A case the registry does not resolve keeps the list made above.
            for task, listed in found.items():
                for case, entry in listed.items():
                    start = self.registered_start(state, task, case, label=entry["cases"])
                    if start is not None:
                        entry["runs"] = sorted(run for run, info in state["runs"].items() if info["task"] == task and info["valid"] and (self.start_of(task, info["cases"], info["case"]) or {}).get("identity") == start["identity"])
        return found

    def case_label(self, state: Mapping[str, Any], task: str, case: str) -> str:
        return self.catalog(state)[task][case]["cases"]

    def registered_case(self, state: Mapping[str, Any], task: str, case: str) -> str:
        """The name a case of the catalog is registered under with the host (framework 0.45.1; CPU).

        The catalog names a trial of this cycle by the neutral name it was run as. A scene the host made for a pair
        of the fifth version is registered when it is set up, before its look is taken, under the name its session
        gave it (:meth:`trials_schedule`), so the two names differ; every other case is registered under the name
        the catalog gives it. An episode is launched from the registered name. 0.43.0 to 0.45.0 launched a run of a
        Curator's check from the catalog's name, which the host's registry of cases does not hold for such a scene:
        the launcher refused the run before any reset (found in the first cycle that reached this step with the
        real launcher, 2026-12-07). A run from such a case is now planned, launched and kept on record under the
        registered name, with the catalog's name beside it (``handed_case``), as the runs of the trial itself and
        the retests of a revision from its scene always were.

        Framework 0.45.2: the same holds for a scene the host made in an earlier cycle of the sequence, which the
        catalog of a later cycle lists as a case of the earlier task under the neutral name of its trial. 0.45.1 took
        the registered name from the trials of the cycle that runs, so a check of a later cycle that named such a
        case was again planned under the catalog's name and refused by the launcher (found in the third cycle of
        the first sequence, 2026-12-07, the first check that reached back to a scene of an earlier task). The
        registered name of such a case is the name the runs on record from it were launched under: the runs of
        that task this cycle carries with that catalog name beside them and the label of cases the catalog gives
        the case. Where no such run is on record, or the runs do not agree, the catalog's name is returned as before.
        """
        trial = state["trials"].get(case) if task == self.task else None
        if trial and trial.get("scene_of_the_trial"):
            return str(trial["case"])
        if task != self.task:
            listed = ((self.reg().get("cases") or {}).get(task) or {}).get(case, {})
            # Framework 0.46.0: a registration of a later cycle that this version writes keeps the registered name beside the catalog's
            # (:meth:`friday_agent.sequence.Sequence.cycle_registration`, ``registered_as``). 0.45.1 had no place to read it from: the
            # registration of a later cycle listed the scene under the neutral name of its trial with the label of its cases, and the
            # name the host had registered it under was left in the record of the earlier cycle.
            if listed.get("registered_as"):
                return str(listed["registered_as"])
            label = listed.get("cases")
            names = {str(info["case"]) for info in state["runs"].values()
                     if info.get("task") == task and info.get("handed_case") == case and info.get("cases") == label and info.get("case")}
            if len(names) == 1:
                return names.pop()
            # Framework 0.46.0: where no run says it, the host's registry of cases does: a label that was registered for one scene
            # holds one case, and that is the case when the catalog's name is none of the label's.
            held = self.registered_names(label)
            if case not in held and len(held) == 1:
                return held[0]
        return case

    def registered_names(self, label: str | None) -> list[str]:
        """The names of the cases the host's registry holds under one label (the file the launcher reads); empty when it holds none."""
        found: list[str] = []
        try:
            path = skill_round.cases_path(self.host, label) if label else None
            if path is not None and path.is_file():
                found = sorted(json.loads(path.read_text(encoding="utf-8")).get("cases") or {})
        except (ValueError, OSError):
            found = []
        return found

    def start_of(self, task: str, label: str | None, name: str | None) -> dict[str, Any] | None:
        """The start the host registered one case as, read by the launcher's own resolver (framework 0.46.0; CPU, nothing is reset).

        ``label`` and ``name`` are what a run is launched with: the label of a collection of cases and the name of a
        case of it (:func:`friday_agent.skill_round.case_start`). ``identity`` tells the start by what the launcher
        would make of it: the plan of the task, the seed, the mode of the reset where the case names one, and the
        files of the scene by their digests (:func:`friday_agent.cited_runs.start_identity`). None when the registry
        holds no such case.
        """
        from friday_agent import cited_runs

        # A case is registered once and never changed, so a start that was read stays what it is; one that is not registered yet may be later.
        cache = self.__dict__.setdefault("_start_of", {})
        key = (task, label, name)
        if key not in cache:
            try:
                found = skill_round.case_start(self.host, str(label), str(name), groups=skill_round.GROUPS)
            except (ValueError, OSError, KeyError, TypeError):
                return None
            cache[key] = {"identity": cited_runs.start_identity(str((self.reg().get("plans") or {}).get(task)), found["start"]), "group": found["group"], "cases": label, "case": name}
        return dict(cache[key])

    def registered_start(self, state: Mapping[str, Any], task: str, case: str, *, label: str | None = None) -> dict[str, Any] | None:
        """The registered initial state a case of the catalog names (framework 0.46.0): the one reading the list of cases, the plan of a run and the lookup of runs on record share.

        The name is resolved within its task and its collection of cases (:meth:`registered_case`), and the start is
        read from the host's registry as the launcher reads it (:meth:`start_of`). ``label``: the label of the
        collection when the caller holds it; otherwise it is read from the registration, or from the trial of this
        cycle. None when the case, or its start, cannot be resolved.
        """
        if label is None:
            trial = state["trials"].get(case) if task == self.task else None
            if trial and trial.get("scene_of_the_trial"):
                label = trial["cases"]
            else:
                label = ((self.reg().get("cases") or {}).get(task) or {}).get(case, {}).get("cases")
        if label is None:
            return None
        return self.start_of(task, label, self.registered_case(state, task, case))

    def scene_of(self, state: Mapping[str, Any], task: str, case: str) -> str:
        listed = self.catalog(state).get(task, {})
        return listed[case]["scene"] if case in listed else f"the registered start {case} of the task (kept on the host)"

    def run_scene(self, state: Mapping[str, Any], task: str, run: Mapping[str, Any]) -> str:
        """The scene a run that is taken began from, in the words kept with it (CPU).

        A run of this cycle's task from a trial of this cycle is told with the trial's words, as always. Framework
        0.45.2: the catalog's name beside a run of another task is a name of that task's catalog (the neutral name of
        a trial of an earlier cycle), and the trials of this cycle bear the same neutral names. Such a run is told
        with the words the catalog has for that case of that task, and no trial of this cycle is read for it.
        """
        handed_case = run.get("handed_case")
        if task == self.task:
            return state["trials"][handed_case]["words"] if handed_case in state["trials"] else self.scene_of(state, task, run["case"])
        return self.scene_of(state, task, handed_case or run["case"])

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
        # Framework 0.37.0: a part entered again under a name of its own (`learning_task.part_entered_from`) is the same code
        # as the session it was entered from; a run of that session with the same library is told as such.
        entered_from = self.reg()["learning_task"].get("part_entered_from") if self.third else None
        same_code = (entered_from, self.published_label(state)) if entered_from and state["part"] == self.reg()["start"].get("part") else None
        found = {}
        for run, info in state["runs"].items():
            if info["task"] != self.task or not info["valid"] or (kinds is not None and info["kind"] not in kinds):
                continue
            if (info["session"], info["package"]) == current:
                found[run] = info["scene"] + "; run by the code that runs now"
            elif same_code is not None and (info["session"], info["package"]) == same_code:
                found[run] = info["scene"] + f"; run by the same code as runs now, under the session it was written in ({entered_from}); `sending.md` says how the motions of each run were sent"
            else:
                found[run] = info["scene"] + "; run by code that has since been revised or by another version of the library"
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
        if any("at" in item for item in results):
            # Framework 0.47.0: every start an expectation was read at is told by itself, with the two values that were measured.
            lines[2:3] = ["What the session that last revised the code said it expected, and what the matched runs (`pairs.md`) show of it by a fixed rule.",
                          "Each start an expectation was read at is told by itself, with the two values of the measure. A value is compared as it is, and",
                          "no tolerance is applied. A start that is untested has no run planned for it."]
        for item in results:
            when = "every start" if item["applies"] == "every_start" else f"some starts ({item.get('condition')})"
            if item.get("named"):
                when = "the starts " + ", ".join(f"`{start}`" for start in item["named"]) + f" ({item.get('condition')})"
            line = f"- skill `{item['skill']}`: {item['what']} Expected: `{item['measure']}` {item['direction']}, at {when}. The matched runs: `{item['status']}`"
            if "at" in item:
                lines += [line + ".", *[f"  - {sentence}" for sentence in learning_cycle.prediction_account(item)]]
            else:
                lines.append(line + (f" (starts {', '.join(item['starts'])})." if item["starts"] else "."))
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
        if self.fifth:
            from friday_agent import cycle_five

            if step["trigger"] == cycle_five.QUALIFICATION_TRIGGER:
                return self.pair_prepare(session, step, corrects)       # framework 0.43.0: the session that says of each scene of its pair whether it shows its condition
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
            if self.fifth and (self.five_book(state).get("request") or {}).get("item"):
                request["item"] = self.five_book(state)["request"]["item"]      # framework 0.43.2: the entry the Curator verifies in this round
            selectable = {task: sorted(listed) for task, listed in catalog.items()}
        records = self.task_records(state)
        refusals = json.loads((self.cycle / "proposals" / f"{corrects}.refusals.json").read_text(encoding="utf-8")) if corrects else ()
        places = self.where()
        development_starts = registered["starts"]["development"]
        more: dict[str, Any] = {}
        if self.second:
            more = {
                # Framework 0.43.0: a Proposer of the fifth version is given no table of offsets made from the host's simulator.
                "second": True, "bounds": None if self.fifth else self.operation_bounds(), "answers": self.answers_for(state, {run: run for run in records}, carried=not self.fifth),
                "asking": self.asking(runs="those of `records/`", next_runs=None if request else "the runs the host makes from the trials you propose"),
            }
        if self.third:
            self.exports(list(records))
            more.update(third=True, trajectory_cache=self.export_cache, part_note=self.reg()["learning_task"].get("part_note"),
                        also=[name for name in learning_cycle.PROPOSER_TRIGGERS if name in told["proposer_triggers"] and name != learning_cycle.REVIEW_TRIGGER])
        if self.fourth and request is None:
            self.pilot_book(state)
            more["fourth"] = {"number": state["passes"] + 1, "questions": self.pilot_terms()["questions"],
                              "open": [{"name": item["name"], "question": item["question"], "run": item["readings"][-1]["run"]} for item in self.retestable(state)]}
            if self.fifth and step.get("retest_only"):
                more["fourth"]["retest_only"] = True      # framework 0.44.0: the questions of the task are asked, and one of them may be tested again
        if self.fifth:
            # Framework 0.43.0: the questions of a task as the fifth version tells them, in the place of the fourth's; a session
            # that answers a request of the Curator is told that how to answer is its choice.
            more["fifth"] = {**(more.pop("fourth", None) or {}), "retries": self.five_terms()["pair_retries"]}
            if self.proposer_harness == 2:
                # Framework 0.52.0: how the host realises a placement, as registered, and the history of the campaign's questions up to this session.
                more["fifth"].update(scene_account=self.scene_account(), history=self.question_history(state))
        # Framework 0.47.0 (the user, 2026-12-09: "If a revision prediction misses, report what the Actor predicted, at which start, and what
        # was measured."): what the matched runs do not show of the predictions of the last revision, or could not test, told after the
        # reason of the call whatever it is. A session that answers a request of the Curator is told none of it.
        predictions = learning_cycle.prediction_lines(state.get("expectations") or ()) if self.named_starts and request is None else []
        if predictions:
            more["predictions"] = predictions
        handed = learning_cycle.prepare_proposer(
            workspace=development._workspace(places, session), session_dir=development._session_dir(places, session), session=session,
            language=registered["learning_task"]["language"], operations=self.operations(),
            requirements=() if self.principles() else registered["learning_task"]["requirements"], quality=self.quality(self.task),
            # Framework 0.43.1 (the user, 2026-12-05, PROJECT.md D111: "Give the Proposer read-only access to the current task's frozen
            # program under the existing public-data rules."): in a cycle of the fifth version, the files of the frozen program
            # beside its declaration, as copies. What the session writes changes nothing that runs.
            current={"skill_model": self.out_dir(state["part"]) / "skill_model.json", "notes": self.out_dir(state["part"]) / "notes.md",
                     **({"source": {name: self.out_dir(state["part"]) / name for name in cycle_five.SOURCE_FILES}} if self.fifth else {})},
            library_dir=self.published_dir(state), records={name: self.public / name for name in records}, covered=records,
            feedback={name: self.completed(name) for name in records}, starts={name: self.public / start["look"] for name, start in development_starts.items()},
            trigger=step["trigger"], trials_left=told["verification_trials_left"] if request else told["trials_left"], allowance_tokens=registered["allowances_tokens"]["proposer"],
            refusals=refusals, forbidden=[*self.sealed_words(), *(self.request_words(but="proposer") if self.second else ())], request=request, candidate_dir=candidate,
            questions=[f"{item['question']} (it would change: {item['would_change']})" for item in state.get("questions") or ()],
            cases={task: {case: {"scene": entry["scene"], "runs": entry["runs"]} for case, entry in listed.items()} for task, listed in catalog.items()},
            selectable=selectable, retained=retained, expectations=self.expectations_text(state), pairs=self.pairs(state),
            # Framework 0.32.0: the comparison of the library's documented scope with what the task registered and the planner selected.
            traces=self.traces(state, [run for run in records]) if registered.get("scope_comparison") else None, **more,
            # Framework 0.51.0 (PROJECT.md D128): where the registration says so, the session that corrects a refused proposal is given that proposal beside the refusals.
            **({"refused": self.out_dir(corrects) / learning_cycle.PROPOSAL_FILE} if (self.carry_forward and corrects and refusals and (self.out_dir(corrects) / learning_cycle.PROPOSAL_FILE).is_file()) else {}),
        )
        self.log().add("trigger", chosen_by="rule", evidence=step.get("records") or step.get("checks") or [], role="proposer", trigger=step["trigger"], session=session, corrects=corrects,
                       **({"predictions_told": predictions, "predictions_are": "facts the session is told beside the reason it is called; none of them is that reason"} if predictions else {}))
        state["sessions"]["proposer"].append(session)
        state["open_session"] = {"role": "proposer", "session": session, "trigger": step["trigger"], "check": (step.get("checks") or [None])[0], "selectable": selectable}
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "files": len(handed["files"]), "bytes": sum(entry["bytes"] for entry in handed["files"]), "records": len(records), "retained": retained}

    def session_run(self, role: str, session: str) -> dict[str, Any]:
        """Run a prepared session of the Proposer or the Curator (a model session: started by the operator after a notice)."""
        registered = self.reg()
        kind = "curator_return" if role == "curator" and self.handover(session)["trigger"] == "verification_results" else role
        led = self.ledger()
        estimate = registered["estimates_tokens"][kind]
        if self.third and self.handover(session).get("refusals_told") and "correction" in registered["estimates_tokens"]:
            # Framework 0.37.0: a session that corrects a refused hand-over is charged against the estimate of a correction.
            estimate = registered["estimates_tokens"]["correction"]
        told = learning_cycle.run_role(
            self.where(), self.campaign(), session=session, role=role, ledger=led, estimate_tokens=estimate,
            wall_clock_s=registered["wall_clock_s"][role], stop_margin_tokens=self.stop_margin(kind), account=self.account(),
        )
        return {key: told.get(key) for key in ("session", "role", "status", "reasons", "usage", "model_reported", "effort_sent", "reconciled", "handed_over")}

    def proposal_take(self, session: str) -> dict[str, Any]:
        """Read what a Proposer session handed over: the static checks, then the scenes (CPU). Nothing is run."""
        state = self.load()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "proposer":
            raise Refused(f"session {session} is not the open session of the Proposer")
        if self.fifth:
            from friday_agent import cycle_five

            if opened.get("trigger") == cycle_five.QUALIFICATION_TRIGGER:
                return self.pair_take(session)      # framework 0.43.0: what a session says of the scenes of its pair
        for_check = opened.get("check")
        told = self.cycle_state(state)
        handed, unread = learning_cycle.read_hand_over(self.out_dir(session), learning_cycle.PROPOSAL_FILE)
        records = self.task_records(state)
        left = told["verification_trials_left"] if for_check else told["trials_left"]
        read, five = handed, []
        if self.fifth and isinstance(handed, Mapping):
            # Framework 0.43.0: a scene is asked for by relations (`placements`), which the fifth version checks; what the earlier
            # versions check of a proposal they are given without them, and a paired test as the trial it is.
            five = [text for trial in handed.get("trials") or () for text in cycle_five.trial_refusals(trial, self.operations())]
            if self.proposer_harness == 2:
                # Framework 0.52.0: what the proposal rests on, and no change during the episode in a paired test (its two scenes are compared by a look before anything runs).
                five += cycle_five.basis_refusals(handed)
                if handed.get("means") == cycle_five.PAIRED and any(isinstance(trial, Mapping) and "during" in trial for trial in handed.get("trials") or ()):
                    five.append("a paired test takes no `during`: for a change during the episode, propose a trial of the kind `case` and, where a control helps, a second trial of the kind `control`")
            read = cycle_five.without_placements(handed)
        refusals = unread or [*five, *learning_cycle.proposal_refusals(read, operations=self.operations(), records=list(records), trials_left=left, cases=opened.get("selectable"))]
        if self.third:
            from friday_agent import cycle_three

            self.access(session, "proposer", handed, list(records))
            if not refusals and not for_check:
                # Framework 0.37.0: which claim is least well tested, and by what means the proposal investigates it.
                # Framework 0.43.0: in a cycle of the fifth version the evaluator answers by rule, so a question to it needs no file of requests
                # (the fourth version tells the same and refuses the means for the missing file: that stays as it was, for its cycles).
                refusals = cycle_three.claims_refusals(read, records=self.exports(list(records)), requested=self.fifth or (self.out_dir(session) / quality_feedback.REQUESTS_FILE).is_file())
            if self.fourth and not refusals and not for_check:
                from friday_agent import cycle_four

                self.pilot_book(state)
                refusals = cycle_four.proposal_refusals(handed, skills=sorted(self.declared(state["part"])), open_questions=[item["name"] for item in self.retestable(state)])
                if self.fifth and not refusals and isinstance(handed, Mapping) and handed.get("decision") == "trial" and handed.get("retests") is None and self.pilot_terms()["questions"] - int(state["passes"]) <= 0:
                    # Framework 0.44.0 (PROJECT.md D114): the session was opened for the one retest of an open question when no question of the task
                    # is left. A proposal of another question is not taken; its one correction may be the retest, or the proposal to stop.
                    refusals = [f"the {self.pilot_terms()['questions']} question(s) of this task are asked: this proposal may test an open question again (`\"retests\"`: one of {[item['name'] for item in self.retestable(state)]}) "
                                "or propose to stop, and a proposal of another question is not taken"]
            if self.fifth and not refusals:
                last = self.exports(list(records))
                refusals = [*cycle_five.pair_refusals(handed, starts=self.operations().starts),
                            *(cycle_five.request_refusals(handed, records=last) if for_check else cycle_five.comparison_refusals(handed, records=last, current=self.current_runs(state)))]
        if not refusals:
            # Framework 0.33.0: what the session asks about quality is read with its proposal, and refused with it when it is not in form.
            refusals = self.quality_take(state, session, "proposer", names={run: run for run in records}, ahead=None if for_check else {"proposer": session})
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
        if self.fifth and for_check:
            state["curation"]["results"][for_check]["answered_by"] = session      # framework 0.43.1: which session answered the Curator's request, for the way from its question to each run
        for item in handed.get("unexpressed") or ():
            # "Preserve worthwhile questions the harness cannot express" (the user, 2026-11-29): kept with the limitation, whatever the decision.
            self.log().add("question_not_expressible", chosen_by=f"proposer:{session}", question=item["question"], limitation=item["limitation"], for_check=for_check)
        if handed["decision"] == "stop":
            self.log().add("proposal_accepted", chosen_by=f"proposer:{session}", evidence=handed["evidence"], decision="stop", question=handed["question"], reason=handed["reason"], for_check=for_check)
            if for_check:
                state["verification"]["to_design"].remove(for_check)
                state["verification"]["unreturned"].append(for_check)
                state["curation"]["results"][for_check].update(status="not_run", why_not="the Proposer found no trial it may ask for that would tell the explanations apart: " + handed["reason"])
                state["curation"]["proposals"][for_check] = handed
                if self.fifth and handed.get("means") in ("existing_record", "evaluator_query"):
                    # Framework 0.43.0: the Proposer answers the request from what is on record; its account goes back to the Curator as the answer.
                    state["curation"]["results"][for_check].update(status="answered_from_the_records", why_not=None, means=handed["means"], answer=handed.get("answer"))
                    self.log().add("request_answered", chosen_by=f"proposer:{session}", evidence=[run for run in [(handed.get("answer") or {}).get("run")] if run], check=for_check, means=handed["means"], runs_made=0)
                else:
                    self.log().add("check_unresolved", chosen_by=f"proposer:{session}", check=for_check, why=handed["reason"])
            else:
                state["proposer_stopped"] = True
                if self.second:
                    self.judge_block(state, session)
                if self.fifth:
                    self.comparison_take(state, session, handed)     # framework 0.43.0: two runs from the same scene, read by rule
            state["open_session"] = None
            self.save(state)
            return result
        label = f"{self.tag}-{session}"
        if self.fifth and handed.get("means") == cycle_five.PAIRED:
            # Framework 0.43.0: a paired test is set up by the host's protocol for a pair; its trials are registered when the pair is frozen.
            pair = self.pair_open(state, session, handed, for_check=for_check)
            state["open_session"] = None
            state.pop("last_refused", None)
            self.save(state)
            result.update(pair=pair["id"], status=pair["status"], trials=(pair.get("frozen") or {}).get("trials") or {})
            return result
        purpose = f"check {for_check}" if for_check else f"pass {state['passes'] + 1}"
        realised = self.realise_relational(handed["trials"], label=label, purpose=purpose) if self.fifth else self.realise_trials(handed, label=label, purpose=purpose)
        feasible = [trial for trial in handed["trials"] if not realised[trial["name"]]["refusals"]]
        refused = {name: told_["refusals"] for name, told_ in realised.items() if told_["refusals"]}
        result["scene_refusals"] = refused
        if not feasible:
            return refuse([text for texts in refused.values() for text in texts], why="the host can stand behind the scene of none of its trials")
        names = self.trials_schedule(state, session, handed, feasible=feasible, realised=realised, refused=refused, for_check=for_check, label=label)
        state["open_session"] = None
        state.pop("last_refused", None)
        self.save(state)
        result["trials"] = names
        return result

    def trials_schedule(self, state: dict[str, Any], session: str, handed: Mapping[str, Any], *, feasible: Sequence[Mapping[str, Any]], realised: Mapping[str, Mapping[str, Any]], refused: Mapping[str, Sequence[str]],
                        for_check: str | None, label: str) -> dict[str, str]:
        """Enter the trials of an accepted proposal whose scenes stand: their neutral names, their cases, the question they belong to, and the runs that are due (CPU).

        The tail of :meth:`proposal_take` as it always was; a frozen pair of the fifth version comes here when both
        of its scenes qualify (:meth:`friday_agent.cycle_five_host.FiveCore.pair_freeze`), with a scene the host
        made by a placement already registered as a case of its own (``registered``).
        """
        registered = self.reg()
        if self.fifth:
            from friday_agent import cycle_five
        words = cycle_five.scene_words if self.fifth else self.scene_words
        prefix = "v" if for_check else "d"
        names = learning_cycle.neutral_names(feasible, taken=[name for name in state["trials"] if name.startswith(prefix)], prefix=prefix)
        development_starts = registered["starts"]["development"]
        catalog = self.catalog(state)
        situations, cases = {}, {}
        for trial in feasible:
            neutral, scene = names[trial["name"]], realised[trial["name"]]["scene"]
            entry: dict[str, Any] = {"proposer": session, "name": trial["name"], "kind": trial["kind"], "for": f"check:{for_check}" if for_check else f"pass-{state['passes'] + 1}"}
            already = realised[trial["name"]].get("registered")
            if "case" in trial:
                listed = catalog[trial["case"]["task"]][trial["case"]["case"]]
                # Framework 0.45.1: a case of the catalog is run from the name the host registered it under (:meth:`registered_case`).
                entry.update(task=trial["case"]["task"], cases=listed["cases"], case=self.registered_case(state, trial["case"]["task"], trial["case"]["case"]), words=listed["scene"], scene=None, scene_of_the_trial=False, start=None, operations=[])
            elif already:
                # A scene of a pair that the host made by a placement: registered when it was set up, before its look was taken.
                entry.update(task=self.task, cases=already["cases"], case=already["case"], words=words(trial), scene=scene, scene_of_the_trial=True, start=trial["start"], operations=trial.get("placements") or [])
            else:
                situations[neutral] = {"variation": words(trial), "intent": f"a trial of the learning cycle {self.tag}, chosen by the Proposer (session {session})", "scene": None if scene is None else scene["file"]}
                if self.fifth and trial.get("during"):
                    # Framework 0.52.0: the one change the trial asks the host to make during the episode is registered with the case, as a
                    # perturbation of :mod:`friday_agent.perturbation`, before anything runs. The file is the host's.
                    situations[neutral]["perturbation"] = str(self.during_file(label, neutral, trial["during"], session=session, spec=realised[trial["name"]]["during_spec"]))
                # Framework 0.41.0: a scene the host set up on a start that is placed for a seed is restored after the seeded reset of
                # that start's own seed (the file holds one row, which every seed restores), so that what the seed places beside the
                # saved state stands as at the native start. Before, such a scene was run with seed 1 whatever its start.
                seeded = self.fourth and scene is not None
                cases[neutral] = {"situation": neutral, "seed": 1 if (scene is not None and not seeded) else development_starts[trial["start"]]["native_seed"], "group": "development"}
                entry.update(task=self.task, cases=label, case=neutral, words=words(trial), scene=scene, scene_of_the_trial=True, start=trial["start"], operations=(trial.get("placements") if self.fifth else trial.get("operations")) or [])
                if self.fifth and trial.get("during"):
                    entry["during"] = dict(trial["during"])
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
                + [{"name": "-", "kind": trial["kind"], "start": trial.get("start"), "operations": (trial.get("placements") if self.fifth else trial.get("operations")) or [], "refused": refused[trial["name"]]} for trial in handed["trials"] if trial["name"] in refused],
            )
            state["verification"]["to_run"].append(for_check)
        else:
            state["passes"] += 1
            if self.fourth:
                # Framework 0.41.0: the question of this proposal, with what it predicts of each trial and which skills it is about,
                # put on record before any of its trials runs. A proposal that tests an open question again uses no question of the task.
                book = self.pilot_book(state)
                retests = handed.get("retests")
                if retests is not None:
                    state["passes"] -= 1
                    next(item for item in book["questions"] if item["name"] == retests)["retested"] = session
                    if self.fifth:
                        # Framework 0.44.0 (PROJECT.md D114): the trials of a retest are read like those of any proposal. The number of questions is
                        # what it was, so the mark that says "the trials of this pass are judged" still held, and 0.43.3 left the runs of a retest
                        # unread among the runs the Actor had not seen: a retest the program completed opened a session of the Actor.
                        state["judged_pass"] = None
                book["questions"].append({"name": self.question_name(state, retests), "session": session, "question": handed["question"], "assumption": handed["assumption"], "exercises": list(handed["exercises"]),
                                          "predicts": [dict(item) for item in handed["predicts"]], "trials": {trial["name"]: names[trial["name"]] for trial in feasible}, "retest_of": retests, "readings": [], "open": False})
                self.log().add("question_recorded", chosen_by=f"proposer:{session}", evidence=handed["evidence"], question=book["questions"][-1]["name"], assumption=handed["assumption"], exercises=list(handed["exercises"]),
                        predicts=[dict(item) for item in handed["predicts"]], trials=book["questions"][-1]["trials"], retest_of=retests, counts_as_a_question=retests is None, program=state["part"], library=state["published"])
            state["pass_trials"] = sorted(names.values())
            state["to_run"] = [self.run_item(state, f"{self.tag}-{neutral}-{state['part']}", task=self.task, session=state["part"], cases=state["trials"][neutral]["cases"], case=state["trials"][neutral]["case"], kind="trial", handed_case=neutral) for neutral in sorted(names.values())]
        return dict(names)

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
        # Evaluation version 8: a run is scored with what the task of its plan places (the third word of its line).
        by_plan = self.placed()
        if by_plan is not None:
            unknown = sorted({line.split()[3] for line in lines} - set(by_plan))
            if unknown:
                raise Refused("a run of a plan whose task does not say what it places cannot be scored: " + ", ".join(unknown))
            directory = self.placed_write()["directory"]
            score = f'{score}" "$1" "{directory}/$3.json'
        else:
            score = f'{score}" "$1'
        # Framework 0.44.0 (the user's decision of 2026-12-06, PROJECT.md D114): every run of a cycle of the fifth version is made with the host's
        # passive record of the program's calls into the functions of its skill library. The script of a cycle of an earlier version is what it was.
        watch = " --record-shared-calls" if self.fifth else ""
        path.write_text(f"""#!/bin/bash
# Operator's batch {name} of the learning cycle {self.tag} (written by friday_agent.cycle_core, framework {friday_agent.FRAMEWORK_VERSION}).
# One run at a time; a run on record is skipped; it stops when a service does not answer or a run leaves no record.
# GPU=<index> for the rendering device. Not edited while it runs.
T={self.tools}
R={self.root}
# Framework 0.55.0: the ports the three services of this campaign listen on are the ones the operator's file $T/service-ports names (one line), and 8114 8116 8118 where there is no such file.
ports() {{ for port in $(cat "$T/service-ports" 2>/dev/null || echo 8114 8116 8118); do if ! (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null; then echo "$(date '+%T') stopped: nothing answers on port $port"; exit 3; fi; done; }}
one() {{  # one NAME SESSION PLAN CASES CASE     a development episode of a session's hand-over
  if [ -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') skip $1: it is on record"; return; fi
  ports; echo "$(date '+%T') start $1 (session $2, $5)"
  "$T/dev.sh" episode --session "$2" --plan "$3" --cases "$4" --case "$5" --name "$1" --ordering guided{watch} --launch > "$T/episode-$1.out" 2>&1
  echo "$(date '+%T') end $1 exit $?"
  if [ ! -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') stopped: $1 left no record; see episode-$1.out"; exit 3; fi
  "$T/{score}"
}}
check() {{  # check NAME LABEL PLAN CASES CASE     a check of a frozen bundle
  if [ -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') skip $1: it is on record"; return; fi
  ports; echo "$(date '+%T') start $1 ($2, $5)"
  "$T/dev.sh" check --plan "$3" --cases "$4" --case "$5" --name "$1" --label "$2" --ordering guided{watch} --launch > "$T/check-$1.out" 2>&1
  echo "$(date '+%T') end $1 exit $?"
  if [ ! -e "$R/host_only/$1/summary.json" ]; then echo "$(date '+%T') stopped: $1 left no record; see check-$1.out"; exit 3; fi
  "$T/{score}"
}}
{body}
echo "$(date '+%T') {name} done"
""", encoding="utf-8")
        os.chmod(path, 0o700)
        return str(path)

    def recheck_how(self, task: str, cases: str, case: str) -> str:
        """How a run of the recheck of a revised candidate is launched (framework 0.59.1): as the run it rechecks was.

        A run of a Curator's check starts from a development case and is a development episode of its arm. The
        launcher's check of a frozen bundle starts from a validation or a spare case and from no other
        (:func:`friday_agent.development.check_plan`), so the form 0.37.0 gave every run of the recheck was refused
        from a development case before anything ran. From a development case the revised candidate, frozen apart
        under its own label as before, runs as a development episode of the arm that was frozen for it; the bundle a
        run ran is compared with the frozen one when the run is taken, in either form (:meth:`runs_take`). From any
        other case, and from one the registry does not hold, the form is the check it was.
        """
        start = self.start_of(task, cases, case)
        return "episode" if start is not None and start["group"] == "development" else "check"

    def batch(self, name: str) -> dict[str, Any]:
        """Write the script of the runs that are due (``to_run`` of the state)."""
        state, registered = self.load(), self.reg()
        # Framework 0.59.1: a run of a recheck that an earlier version planned as a check of a frozen bundle from a development case, which
        # the launcher refuses before anything runs. It is launched as :meth:`recheck_how` says, the record of the cycle says so once, and
        # a script that was written for it before is kept beside the new one.
        corrected = [run for run in state["to_run"] if run.get("kind") == "recheck" and run["how"] == "check" and self.recheck_how(run["task"], run["cases"], run["case"]) == "episode"]
        if corrected:
            for run in corrected:
                run["how"] = "episode"
            written = self.cycle / "batches" / f"{name}.sh"
            kept = None
            if written.is_file():
                kept = written.with_name(f"{name}.sh.as-first-written")
                if not kept.exists():
                    kept.write_bytes(written.read_bytes())
                    os.chmod(kept, 0o400)
            self.log().add("recheck_launch_corrected", chosen_by="host", evidence=[run["of"] for run in corrected], runs=[run["name"] for run in corrected], batch=name, script_kept=None if kept is None else kept.name,
                           what="the runs of a recheck were planned as checks of a frozen bundle from development cases, which the launcher starts from a validation or spare case and from no other: "
                                "none of them ran. Each is launched as a development episode of the arm that was frozen for it, from the same case; the bundle it runs is compared with the frozen one when the run is taken")
            self.save(state)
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
        if self.evaluation(registered)["version"] == 9:
            # Framework 0.59.5: before anything of the batch is entered. An evaluation of version 9 that is on record and is not whole, or is not one
            # of version 9, is refused by the run's name here, so that nothing of the batch is in the record or the state of the cycle when the step
            # is refused: the run is scored again and the step is taken as if for the first time. (A run that has no such file yet is left, as ever.)
            for run in state["to_run"]:
                if (self.host / run["name"] / "summary.json").is_file() and (self.host / run["name"] / evaluation).is_file():
                    self.version_9_of(run["name"], self.host / run["name"] / evaluation)
        if self.evaluation(registered)["version"] == 11:
            # Framework 0.60.0: the same of an evaluation of version 11, before anything of the batch is entered.
            for run in state["to_run"]:
                if (self.host / run["name"] / "summary.json").is_file() and (self.host / run["name"] / evaluation).is_file():
                    self.version_11_of(run["name"], self.host / run["name"] / evaluation)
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
            scene = self.run_scene(state, task, run)
            info = {"task": task, "session": run["session"], "package": package, "cases": run["cases"], "case": run["case"], "kind": run["kind"], "scene": scene,
                    "valid": valid, "attempt": run["attempt"], "slot": run.get("slot"), "handed_case": run.get("handed_case")}
            info["handed_as"] = (run.get("handed_case") or run["case"]) if run["kind"] == "trial" else f'{run.get("handed_case") or run["case"]}-{run["session"]}'
            state["runs"][name] = info
            if self.fifth and name not in state.setdefault("run_order", []):
                state["run_order"].append(name)      # framework 0.43.3: the order of recording, which the sorted keys of the saved state do not keep
            taken.append(name)
            if self.second:
                # Framework 0.33.0: the requests about quality that waited for this run. A run that is not valid is not assessed.
                self.quality_pending(state, name, run, last_attempt=valid or not (bool(summary["invalid_reasons"]) and run["attempt"] <= again))
            if self.fourth and valid and run["kind"] in ("baseline", "test", "trial", "ordinary"):
                # Framework 0.41.0: the evaluator answers about both principles for every development run, without a request.
                for principle in quality_feedback.PRINCIPLE_NUMBERS:
                    self.quality_answer(state, name, principle, asked_by="rule: every development run of a cycle of the fourth version is answered about both principles")
                if run.get("handed_case") in state["trials"]:
                    self.read_trial(state, name)
            if not valid:
                reasons = list(summary["invalid_reasons"]) or ["another bundle than the frozen one"]
                log.add("run_not_valid", chosen_by="host", evidence=[name], run=name, kind=run["kind"], attempt=run["attempt"], reasons=reasons)
                retried = bool(summary["invalid_reasons"]) and run["attempt"] <= again
                if run["kind"] == "check":
                    why = "the run was not valid and is made once more; nothing of it is read" if retried else "the run made again was not valid either; nothing of it is read" if run["attempt"] > 1 else "the run was not valid; nothing of it is read"
                    state["curation"]["results"][run["check"]].setdefault("runs", []).append({"name": name, "task": task, "case": run.get("handed_case") or run["case"], "scene": info["scene"], "version": run["version"], "valid": False, "why_not_valid": why})
                if run["kind"] == "recheck" and not retried:
                    state["awaiting_validation"]["recheck"]["not_run"].append({"task": task, "case": run.get("handed_case") or run["case"], "of": run["of"], "why": "the run of the revised candidate was not valid; nothing of it is read", "run": name})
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
                log.add("revision_test_run", chosen_by="rule", evidence=[f"hand-over of session {run['session']}"], run=name, case=run["case"], valid=True,
                        **({"revised_program": run["session"], "revises": run["revises"], "after_the_failures": list(run.get("after_the_failures") or ()), "handed_case": run.get("handed_case"),
                            "counts_as": "a retest of a revision by the Actor: one episode, counted once, and no trial of the Proposer"} if "revises" in run else {}))
                state.setdefault("tests_unseen", []).append(name)
            elif run["kind"] == "check":
                log.add("check_run", chosen_by=run["chosen_by"], evidence=[f"check {run['check']}"], check=run["check"], run=name, version=run["version"], case=run["case"], task=task, valid=True)
                state["curation"]["results"][run["check"]].setdefault("runs", []).append(self.check_run_told(state, name, run["check"], version=run["version"]))
            elif run["kind"] == "baseline":
                log.add("host_input", chosen_by="host", what="a run of the code that runs now from a development start as it is, registered before the cycle", run=name, case=run["case"], valid=True)
            elif run["kind"] == "ordinary":
                # Framework 0.43.0: the run from the ordinary development start the host drew. No question of the Proposer is behind it.
                log.add("ordinary_run", chosen_by="rule", evidence=[], run=name, case=run["case"], session=run["session"], valid=True, what="the frozen program from the one ordinary development start the host drew before anything ran")
            elif run["kind"] == "recheck":
                # Framework 0.37.0: a run of the revised candidate from a case of the checks that came back, beside the run of the
                # candidate as it was submitted.
                told = self.check_run_told(state, name, run["check"], version="candidate")
                told.update(version="revised", of=run["of"], signs_before=run["signs_before"], part=f"the hand-over of session {run['parent']} with the revised candidate (session {run['session']})")
                state["awaiting_validation"]["recheck"]["runs"].append(told)
                log.add("recheck_run", chosen_by="rule", evidence=[run["of"]], run=name, of=run["of"], check=run["check"], case=run["case"], task=task, valid=True)
            elif run["kind"] == "publication":
                log.add("publication_run", chosen_by="rule", run=name, version=run["version"], case=run["case"], task=task, valid=True, slot=run.get("slot"))
            elif run["kind"] == "retest":
                # Framework 0.41.0: a run of the copy whose adapter was repaired, from a case of the checks that came back.
                told = self.check_run_told(state, name, run["check"], version="candidate")
                told.update(version="adapter_repaired", of=run["of"], part=f"a copy adapted anew to the candidate (session {run['session']})")
                self.pilot_book(state)["repair"].setdefault("runs", []).append(told)
                log.add("retest_run", chosen_by="rule", evidence=[run["of"]], run=name, of=run["of"], check=run["check"], case=run["case"], task=task, valid=True)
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
        # Framework 0.45.1: the case is told by the name the catalog gives it, which is the name the Curator asked with. It is the
        # registered name for every run but one from a scene the host made for a pair of the fifth version (:meth:`registered_case`).
        found = {"name": name, "task": info["task"], "case": info.get("handed_case") or info["case"], "scene": info["scene"], "version": version, "valid": True, "completed": told["completed"],
                 "contradicted": told["contradicted"], "skill": {key: skill.get(key, 0) for key in ("selected", "executed", "verified")}}
        named = state["curation"]["results"][check]["skill"]
        if named not in told["skills"] and named not in told["implementations"] and named in library.package_functions(self.package_dir(state["curation"]["package"])):
            # Framework 0.39.0: the check is about a function of the candidate that is no shared skill. What the run shows of it
            # is read from the call stacks of its tool calls and bound to the package, the file and the code that ran.
            found["function"] = self.function_use(name, info, named)
            if self.fifth:
                # Framework 0.44.0: what the host's own record of the run's calls shows of that function, beside what its tool calls show.
                from friday_agent import shared_calls

                record = self.calls_record(name)
                recorded = shared_calls.of_function(record["rows"], named, file=found["function"].get("file"), source=record["source"])
                found["function"]["recorded"] = {key: recorded[key] for key in ("state", "why", "entries")}
        if self.second:
            # Framework 0.33.0 (the user: "Return selection, execution, effect, and whole-episode quality to the Curator, identifying
            # program self-checks and independent observations separately"): the part that ran, every skill the run executed,
            # the control steps of the skill under test by who sent them, and the evaluator's answer for each principle.
            adapted = ((state.get("curation") or {}).get("adapted") or {}).values()
            found["skill"].update({key: skill.get(key, 0) for key in ("control_steps", "control_steps_by_package_functions_only")})
            found["skills"] = {key: {"available": bool(entry.get("available")), **{count: entry.get(count, 0) for count in ("selected", "executed", "verified")}} for key, entry in told["skills"].items() if entry.get("selected") or entry.get("executed")}
            found["part"] = f"a copy adapted to the candidate (session {info['session']})" if info["session"] in adapted else f"the part as it runs now (session {info['session']})"
            found["quality"] = {str(principle): self.quality_answer(state, name, principle, asked_by="rule: a run of a check is returned with both principles") for principle in quality_feedback.PRINCIPLE_NUMBERS}  # type: ignore[arg-type]
        return found

    def judge_trials(self, state: dict[str, Any]) -> None:
        """Whether the trials of a pass exposed a counterexample, by the fixed rule (framework 0.33.0); done once for a pass.

        The user (PROJECT.md D82): "Run the frozen program on the proposed trial first. If the trial exposes a
        counterexample, give the Actor the permitted initial observation and public execution record ... If the
        original program already handles the case, record what that establishes about its scope." A counterexample
        (:func:`friday_agent.learning_cycle.counterexample_signs`) leaves the runs for the Actor; otherwise no Actor
        session is opened for them, and what they establish is put on record. The same signs are read from the runs of
        the code that runs now which the Actor has not been handed (the development block that called the Proposer):
        a sign there is a counterexample on record already, and the Actor is given it with the trials that probe it.
        """
        runs = list(state["unseen"])
        block = [run for run in self.current_runs(state) if run not in runs and run not in state.get("handed_to_actor", []) and run not in state.get("handled", [])]
        told = self.traces(state, [*runs, *block])
        answers = (state.get("quality") or {}).get("answers") or {}
        signs = {run: learning_cycle.counterexample_signs(completed=told[run]["completed"], contradicted=told[run]["contradicted"], answers=list((answers.get(run) or {}).values())) for run in [*runs, *block]}
        proposer = next((state["trials"][state["runs"][run]["handed_case"]]["proposer"] for run in runs if state["runs"][run].get("handed_case") in state["trials"]), None)
        state["judged_pass"] = state["passes"]
        if any(signs.values()):
            self.log().add("counterexample", chosen_by="rule", evidence=[run for run, found in signs.items() if found], proposer=proposer, signs=sorted({sign for found in signs.values() for sign in found}),
                           in_the_trials={run: signs[run] for run in runs}, in_the_runs_the_actor_was_not_given={run: signs[run] for run in block if signs[run]}, part=state["part"], library=state["published"])
            return
        establishes = "; ".join(
            f"from {state['runs'][run]['scene']}, the part of session {state['part']} with the library {state['published']} completed the task and every step ended as its skill predicts"
            + ("".join(f", and principle {principle} was answered `{word}`" for principle, word in sorted((answers.get(run) or {}).items())))
            for run in runs
        )
        self.log().add("trial_handled", chosen_by="rule", evidence=runs, proposer=proposer, part=state["part"], library=state["published"], establishes=establishes, answers={run: answers.get(run) or {} for run in runs})
        state.setdefault("handled", []).extend(runs)
        state["unseen"] = []

    def judge_block(self, state: dict[str, Any], proposer: str) -> None:
        """The Proposer proposed no trial: whether a run of the code that runs now, which the Actor has not been handed, is a counterexample (framework 0.33.1).

        The user (2026-11-29 19:36): "An authorized development run of the current code that the Actor has not
        previously seen may also trigger a revision. Record the trigger so we can tell which changes followed from the
        Proposer's trial and which came from other evidence." The same signs as for a trial, read by the same rule;
        a run that shows one is left for the Actor, and the record says that no trial is behind it.
        """
        block = [run for run in self.current_runs(state) if run not in state.get("handed_to_actor", []) and run not in state.get("handled", [])]
        told = self.traces(state, block)
        answers = (state.get("quality") or {}).get("answers") or {}
        signs = {run: learning_cycle.counterexample_signs(completed=told[run]["completed"], contradicted=told[run]["contradicted"], answers=list((answers.get(run) or {}).values())) for run in block}
        found = [run for run in block if signs[run]]
        if not found:
            return
        self.log().add("counterexample", chosen_by="rule", evidence=found, proposer=proposer, signs=sorted({sign for run in found for sign in signs[run]}), in_the_trials={},
                       in_the_runs_the_actor_was_not_given={run: signs[run] for run in found}, part=state["part"], library=state["published"], what="the Proposer proposed no trial: the sign is in a development run of the code that runs now")
        state["unseen"] = found

    def entry_statuses(self, state: Mapping[str, Any]) -> dict[str, str]:
        """The status of each entry the Curator's candidate adds or changes, by the records now (framework 0.33.0): ``untested`` until a run executes its code.

        Put on record when it is first told and whenever it changes ("Give an untested candidate an explicit status")."""
        curation = state.get("curation") or {}
        if not self.second or curation.get("retain", True) or not curation.get("package"):
            return {}
        identity = library.implementations(self.package_dir(curation["package"]))
        traces = self.traces(state, [run for run, info in state["runs"].items() if info["valid"]])
        # Framework 0.39.0: an entry that names a function of the package that is no shared skill has a status by the same rule,
        # read from the call stacks of the runs of the same code.
        of_functions = self.function_entries(curation["handed"], self.package_dir(curation["package"]), self.published_dir(state))
        if of_functions:
            traces = self.with_functions(state, traces, of_functions)
            identity = {**identity, **{name: library.function_sha256(self.package_dir(curation["package"]), name) for name in of_functions if name in library.package_functions(self.package_dir(curation["package"]))}}
        known = {entry.get("skill"): entry.get("status") for entry in self.log().entries() if entry["step"] == "entry_status" and entry.get("package") == curation["package"]}
        found = {}
        for item in curation["handed"].get("entries") or ():
            if item.get("change") == "withdrawn" or item.get("skill") not in identity:
                continue
            found[item["skill"]] = learning_cycle.entry_status(item["skill"], identity=identity[item["skill"]], traces=traces)
            if known.get(item["skill"]) != found[item["skill"]]:
                self.log().add("entry_status", chosen_by="host", package=curation["package"], skill=item["skill"], status=found[item["skill"]], said_by_the_curator=item.get("status"), change=item.get("change"))
        return found

    def after_runs(self, state: dict[str, Any]) -> None:
        """What follows when no run is due any more: the checks that were run are ready to return, the expectations of a revision are read."""
        first_open = self.fourth and not self.pilot_book(state)["first"]["frozen"]
        if first_open:
            # Framework 0.41.0: until a version of the first program is frozen, its runs from its one start are read by the registered primary outcome.
            self.judge_first(state)
        elif self.second and state.get("unseen") and state.get("judged_pass") != state["passes"]:
            self.judge_trials(state)
        if self.fourth and not first_open:
            self.judge_tests(state)
            repair = self.pilot_book(state).get("repair") or {}
            if repair.get("planned") is not None and not repair.get("retested"):
                repair["retested"] = True
        verification = state.get("verification")
        if verification and verification.get("to_run"):
            for name in verification["to_run"]:
                state["curation"]["results"][name]["status"] = "run"
            verification["unreturned"] += verification["to_run"]
            verification["to_run"] = []
            self.entry_statuses(state)
        waiting = state.get("awaiting_validation")
        if self.third and waiting and waiting.get("recheck") is not None and not waiting.get("rechecked"):
            # Framework 0.37.0: what the revised candidate did from the cases of the checks, beside the candidate as it was submitted.
            waiting["rechecked"] = True
            before = {item["name"]: item for item in waiting["tested"]["runs"]}
            sides = []
            for told in waiting["recheck"]["runs"]:
                signs = learning_cycle.counterexample_signs(completed=bool(told["completed"]), contradicted=bool(told["contradicted"]), answers=[word for word in (told.get("quality") or {}).values()])
                sides.append({"task": told["task"], "case": told["case"], "check": before[told["of"]]["check"], "submitted": told["of"], "signs_submitted": before[told["of"]]["signs"], "revised": told["name"], "signs_revised": signs,
                              "skill_revised": told["skill"]})
            waiting["recheck"]["sides"] = sides
            self.log().add("candidate_rechecked", chosen_by="rule", evidence=[side["revised"] for side in sides], package=waiting["package"], revises=waiting["revises"], sides=sides, not_run=waiting["recheck"]["not_run"],
                           what="the revised candidate, frozen apart, was run from the cases of the checks that came back; the copies of the parts are the ones adapted to the candidate before the change")
        if self.fifth and not first_open:
            self.five_after_runs(state)     # framework 0.43.0: the ordinary start, the starts of the Curator's checks, a frozen pair, the retest of a late revision
        handed = state.get("expectations_handed")
        if handed is not None and state.get("tests_unseen"):
            pairs = self.pairs(state)
            # Framework 0.47.0: what a session of version 10 of the Actor's harness expected at the starts it named is read at the matched
            # runs of those starts and at no other. A cycle of an earlier version is read as it was, and its record is what it was.
            # Every start is read by itself, with its two counts; a start without both runs is untested there, with the side that is missing.
            # What the records hold beside a pair (the signs of the run of the changed code, the answers about the principles) is carried
            # with the reading; nothing is judged anew, and no run is planned for a start that is untested.
            named = self.named_starts
            if named:
                state["expectations"] = learning_cycle.expectation_results(handed, self.pairs_beside(state, pairs), named=True, sides=self.retest_sides(state))
            else:
                state["expectations"] = learning_cycle.expectation_results(handed, pairs)
            state["questions"] = list(handed.get("questions") or ())
            state["expectations_handed"] = None
            more = {}
            if named:
                more = {"read_by": "every start by itself: an expectation that names starts at the matched runs of those starts and at no other, one that names none as before framework 0.47.0; "
                                   "the two values of the measure are compared as they are, and a named start without both runs is untested there",
                        "reported_to_the_review": learning_cycle.prediction_lines(state["expectations"]),
                        "opens": "nothing by itself: a prediction the matched runs do not show, or could not test, is told to the session that reviews the result; the signs of a run and the questions "
                                 "a session left are read by the rules they were read by"}
            self.log().add("expectations_read", chosen_by="rule", evidence=[pair["revised"] for pair in pairs],
                           results=[{key: item[key] for key in ("skill", "measure", "direction", "applies", "status", *(("starts", "otherwise", "at") if named else ()), *(("named", "unmatched") if "named" in item else ()))}
                                    for item in state["expectations"]],
                           pairs=[{key: pair[key] for key in ("start", "parent", "revised", "same_execution", "differs")} for pair in pairs], **more)

    # ------------------------------------------------------------------------------- the Actor
    def proposal_texts(self, state: Mapping[str, Any]) -> list[str]:
        words: list[str] = []
        for path in sorted((self.cycle / "proposals").glob("*.json")) if (self.cycle / "proposals").is_dir() else ():
            if not path.name.endswith(".refusals.json"):
                words += learning_cycle.proposal_words(json.loads(path.read_text(encoding="utf-8")))
                if self.fifth:
                    # Framework 0.43.0: what a session wrote of a pair and of two runs from the same scene reaches no other role either.
                    from friday_agent import cycle_five

                    words += cycle_five.words_of(json.loads(path.read_text(encoding="utf-8")))
        return words

    def actor_prepare(self, session: str, corrects: str | None = None) -> dict[str, Any]:
        """Write the workspace of an Actor session the fixed rule calls for: a revision of its part, or an adaptation to a candidate (CPU).

        Framework 0.33.0, a cycle of the second version of the harness: an adaptation is of the part of any registered
        task, one session for one task (the user: "Allow the Actor to connect the same frozen candidate to two isolated
        task copies, including an earlier task"); a revision is given the look at the start of each run of a trial it
        is handed ("the permitted initial observation"); and every session the answers on record about the runs it is
        handed. The part that runs now is copied for the session and stays as it is.
        """
        state, registered = self.load(), self.reg()
        step = self.next_step(state)
        if step.get("role") != "actor":
            raise Refused(f"the fixed rule does not call the Actor now: {step}")
        adaptation = step["trigger"] == "adaptation_to_a_candidate"
        name = (step.get("tasks") or [self.task])[0] if adaptation and self.second else self.task
        own = name == self.task
        task = registered["learning_task"] if own else {**registered["tasks"][name], "plan": registered["plans"][name]}
        part = self.part_of(state, name)
        looks = {start: told["look"] for start, told in registered["starts"]["development"].items()} if own else {}
        if self.fourth and own:
            # Framework 0.41.0: the Actor is given the one start its first program was written for; another development start
            # reaches it as the start of a trial it is handed ("Let the Actor solve one instance before the Proposer challenges it").
            looks = {self.pilot_terms()["start"]: looks[self.pilot_terms()["start"]]}
        first_look = looks[sorted(looks)[0]] if looks else None
        text = None
        said: dict[str, dict[str, str]] = {}      # framework 0.43.3: what the host says of a run it hands beside its record, and the name of a run kept beside another
        if adaptation:
            label = state["curation"]["package"]
            of_the_part = [run for run, info in state["runs"].items() if info["task"] == name and info["session"] == part and info["valid"] and (not own or info["package"] == self.published_label(state))]
            # The trials and tests of this cycle; when the part has none (an adaptation without a pass before it), its runs on record.
            handed_runs = [run for run in of_the_part if state["runs"][run]["kind"] in ("trial", "test")] or of_the_part
            if not own:
                # A task of an earlier cycle: the newest valid run of its part from each case, as many as the registration
                # allows, and the look at the start of some of them (the reset of each run's own public record).
                newest: dict[Any, str] = {}
                for run in (sorted(of_the_part, key=self.recorded(state).index) if self.fifth else of_the_part):      # framework 0.43.3: the newest by the order of recording
                    newest[(state["runs"][run]["cases"], state["runs"][run]["case"])] = run
                handed_runs = list(newest.values())[-int(registered["limits"].get("adaptation_evidence_runs", 6)):]
                if not handed_runs:
                    raise Refused(f"no valid run of the part of `{name}` (session {part}) is on record: its adaptation would be given no look and no evidence")
                looks = {state["runs"][run]["handed_as"]: run for run in handed_runs[:3]}
                first_look = looks[sorted(looks)[0]]
            (self.cycle / "curation").mkdir(exist_ok=True)
            text = self.cycle / "curation" / f"{session}.adaptation.txt"
            text.write_text(next(item["what"] for item in state["curation"]["handed"]["adaptations"] if item["task"] == name), encoding="utf-8")
            runs_next = len(registered["revision_tests"]["plain_starts"]) + len(state.get("pass_trials") or [])
            if self.second:
                # The runs that follow an adaptation are those of the Curator's checks on this task.
                asked = {item.get("case") for result in (state["curation"].get("results") or {}).values() for item in (result.get("runs") or result.get("planned") or ()) if isinstance(item, Mapping) and item.get("task") == name}
                runs_next = max(1, len(asked))
        else:
            label = self.published_label(state)
            earlier = [run for run, info in state["runs"].items() if info["task"] == self.task and info["valid"] and info["session"] == state["part"] and info["kind"] in ("history", "baseline") and run not in state.get("handed_to_actor", [])]
            handed_runs = list(dict.fromkeys(earlier + list(state["unseen"]) + list(state.get("tests_unseen") or [])))
            runs_next = len(state.get("pass_trials") or []) + len(registered["revision_tests"]["plain_starts"])
            if self.fifth:
                # Framework 0.43.0: a revision after a counterexample found late, or on two runs from the same scene, is handed the
                # newest run of the program from every start it has run from: the failing start and the starts it had completed, which
                # are the starts the revision is run from. No two runs of one program from one start are handed under one name.
                from friday_agent import cycle_five

                waiting = [entry for entry in self.five_book(state)["comparisons"] if entry.get("kept") is None and (entry.get("given") is False or state["part"] in (entry.get("revision") or ()))]
                five = "late" if step.get("phase") == "late" else "comparison" if waiting else None
                # Framework 0.43.3: a run that called the session stands for its start, and is told as such; an earlier run of the same
                # code from the same start that showed no sign is handed beside it under a name of its own.
                handed_runs, said = self.five_handed(state, handed_runs, every_start=five is not None,
                                                     triggers=[run for run in step.get("records") or () if run in state["runs"] and state["runs"][run]["valid"] and self.signs_of(state, run)])
                if five is not None:
                    runs_next = len(cycle_five.retest_of(self.part_runs(state, state["part"])))
            if self.second:
                first_start = self.pilot_terms()["start"] if self.fourth else None
                # Framework 0.44.0: a further failure from a start that called for the revision is handed under a name of its own; the look at that
                # start is given once, with the first of them.
                looks.update({state["runs"][run]["handed_as"]: run for run in handed_runs if not {"beside", "again"} & set(said.get(run) or {}) and (state["runs"][run]["kind"] == "trial"
                              or (self.fifth and state["runs"][run]["kind"] in ("ordinary", "check") and state["runs"][run]["case"] != first_start))})
        names = {run: (said.get(run) or {}).get("name") or state["runs"][run]["handed_as"] for run in handed_runs}
        harness = int(registered.get("actor_harness", 3))
        command = [
            "--method", "friday", "--session", session, "--plan", task["plan"], "--observation", first_look, "--runs", str(runs_next),
            "--allowance-tokens", str(registered["allowances_tokens"]["actor"]), "--repair-sessions", "1", "--package", label,
            "--previous-session", part, "--development", "--constructed-starts",
            *self.harness_arguments(harness, task, label=label, state=state),
        ]
        if harness >= 3:
            (self.cycle / "pairs").mkdir(exist_ok=True)
            pairs_file = self.cycle / "pairs" / f"{session}.md"
            told_pairs = self.pairs(state) if own else []
            if self.fifth:
                # Framework 0.43.0: a run of a Curator's check is told to an Actor under the host's name for it, here as everywhere in its workspace.
                under = lambda run: state["runs"][run]["handed_as"] if state["runs"][run]["kind"] == "check" else run  # noqa: E731
                told_pairs = [{**pair, "parent": under(pair["parent"]), "revised": under(pair["revised"])} for pair in told_pairs]
            pairs_file.write_text(learning_cycle.pairs_text(told_pairs), encoding="utf-8")
            command += ["--expectations", "--pairs", str(pairs_file)]
        if self.second:
            (self.cycle / "quality").mkdir(exist_ok=True)
            answers_file = self.cycle / "quality" / f"{session}.md"
            # Framework 0.43.2: the heading says what the file holds. Framework 0.43.3: an Actor is given the verdicts this cycle recorded
            # about the runs it is handed, as before 0.43.2; the verdicts carried from the cycles of earlier tasks are the Curator's.
            if self.fifth and adaptation:
                # Framework 0.44.0 (the user's decision of 2026-12-06, PROJECT.md D114): "Give the adapting Actor the recorded quality feedback
                # for its authorized runs. For each development run the adapter may already inspect, provide the task outcome and both quality
                # verdicts recorded for that run and frozen program version. Preserve the evaluator's wording and mark a missing verdict as
                # `unassessed`." The runs are the ones the session is handed anyway; the words are those on record for each, whichever cycle
                # recorded them; nothing else of the evaluator's record is told.
                book = (state.get("quality") or {}).get("answers") or {}
                given_feedback = [{"run": names[run], "completed": self.completed(run), "answers": {int(principle): word for principle, word in (book.get(run) or {}).items()}} for run in handed_runs]
                answers_file.write_text(quality_feedback.adapter_text(given_feedback), encoding="utf-8")
                carried_from = (state.get("quality") or {}).get("carried") or {}
                self.log().add("quality_given_to_an_adaptation", chosen_by="rule", evidence=list(handed_runs), session=session, task=name, part=part,
                               runs=[{"run": run, "as": names[run], "completed": told["completed"], **{f"principle_{principle}": told["answers"].get(principle) or quality_feedback.UNASSESSED for principle in quality_feedback.PRINCIPLE_NUMBERS},
                                      "recorded_by_the_cycle": carried_from.get(run, self.tag)} for run, told in zip(handed_runs, given_feedback, strict=True)],
                               what="the session that adapts a copy is given, for each run it is handed, whether the task was completed and the evaluator's word for each principle as it is on record for that run; "
                                    "a missing verdict is told as `unassessed`; no measurement and nothing sealed is told")
            else:
                answers_file.write_text(quality_feedback.answers_text(self.answers_for(state, names, carried=not self.fifth), by_rule=self.fifth), encoding="utf-8")
            command += ["--quality-answers", str(answers_file)]
        if harness >= 6:
            self.exports(handed_runs)
            command += ["--trajectory-cache", str(self.export_cache)]
        for look, record in sorted(looks.items()):
            command += ["--look", f"{look}:{record}"]
        for run in handed_runs:
            command += ["--earlier-run", f"{names[run]}:{run}:{'completed' if self.completed(run) else 'not'}"]
        for run in handed_runs:
            if run in said:
                # Which run called for the revision, and which is an earlier run of the same code kept beside it: `feedback.md` says each in the fifth version's words.
                # Framework 0.44.0: and which is a further failure from the same start that called for it as well.
                command += (["--beside", f"{names[run]}:{names[said[run]['beside']]}"] if "beside" in said[run] else ["--again", f"{names[run]}:{names[said[run]['again']]}"] if "again" in said[run] else ["--called", names[run]])
        if self.fifth:
            # Framework 0.45.0 (the user's decision of 2026-12-06, PROJECT.md D115): a session that repairs a program or adapts a copy is handed
            # the host's record of the calls into the functions of the library for the runs it is handed anyway, each under the name it has in
            # the workspace, with the frozen program and the version of the library that ran. The record was made beside the program while it
            # ran and gave it nothing; the session reads it afterwards. A session that prepares a task that has not run is handed no run.
            (self.cycle / "calls").mkdir(exist_ok=True)
            calls_file = self.cycle / "calls" / f"{session}.md"
            calls_text, calls_told = self.actor_calls_text(state, handed_runs, names, part=part, package=label, adaptation=adaptation)
            calls_file.write_text(calls_text, encoding="utf-8")
            command += ["--shared-calls", str(calls_file)]
            self.log().add("calls_given_to_an_actor", chosen_by="rule", evidence=list(handed_runs), session=session, task=name, part=part, adaptation=adaptation, runs=calls_told,
                           what="the session is handed the host's record of the calls into the functions of the library for the runs it is handed, under the names those runs have in its workspace; "
                                "the record was made beside the program and gave the running program nothing; no run the session is not handed is in it")
        comparable = self.comparable(state, session, names) if (self.fifth and not adaptation) else None
        if comparable is not None:
            # Framework 0.43.0: runs of other frozen code from the same start and scene, of equal quality, side by side with the session's own.
            (self.cycle / "comparable").mkdir(exist_ok=True)
            comparable_file = self.cycle / "comparable" / f"{session}.md"
            comparable_file.write_text(comparable["text"], encoding="utf-8")
            self.exports(list(comparable["others"].values()))
            command += ["--comparable", str(comparable_file)]
            for other_name, other_run in sorted(comparable["others"].items()):
                command += ["--comparable-run", f"{other_name}:{other_run}"]
        retest = None
        if harness >= 10 and not adaptation:
            # Framework 0.47.0 (the user's instruction of 2026-12-09: "The Actor should be able to identify those starts before the retest."):
            # the starts the take of this session plans its runs from, by the rule the take plans them by, are told by name before the session
            # runs. A start the session is given no run from and no look at is not told. Nothing of the plan is put on record here but this.
            planned = self.retest_planned(state, handed_runs, five=five)
            retest = self.retest_listed(state, planned, names, sorted(looks))
            (self.cycle / "retest").mkdir(exist_ok=True)
            retest_file = self.cycle / "retest" / f"{session}.json"
            retest_file.write_text(json.dumps(retest, indent=1, sort_keys=True), encoding="utf-8")
            command += ["--retest", str(retest_file)]
            self.log().add("starts_told", chosen_by="rule", evidence=list(handed_runs), session=session, part=part, starts=retest, planned=[handed for handed, _cases, _case in planned],
                           not_told=sorted({handed for handed, _cases, _case in planned} - set(retest)),
                           what="the session is told by name the starts what it hands over is run from again, each with the runs it is handed from it; a start it is given no run from and no look at is not told")
        if adaptation:
            command += ["--adaptation", str(text)]
        if corrects:
            command += ["--corrects", corrects, "--refusals", str(self.cycle / "hand-overs" / f"{corrects}.refusals.json")]
        if self.fourth:
            if (step.get("corrects") or corrects) and step.get("corrects") != corrects and step.get("phase") == "first":
                raise Refused(f"the fixed rule calls for the correction of session {step.get('corrects')}, and the preparation names {corrects}")
            command += self.pilot_actor_arguments(state, new_task=False, adaptation=adaptation, corrects=corrects)
        done = self.transfer_command(*command)
        if done.returncode != 0:
            raise Refused(f"the preparation failed: {done.stdout[-800:]} {done.stderr[-1200:]}")
        own_words: list[str] = []
        if self.fifth and not adaptation:
            # Framework 0.43.0: a run of a Curator's check is handed to a revision under the host's name for it. The name the run
            # has on the host, and the name of the check, say what the Curator was verifying: neither is in the workspace.
            own_words = sorted({name for run in handed_runs if state["runs"][run]["kind"] == "check" for name in (run, *[check for check, result in ((state.get("curation") or {}).get("results") or {}).items() if any(item.get("name") == run for item in result.get("runs") or ())])})
        # Framework 0.46.1: the words of another role may be in no file of the workspace but a copy, to the byte, of a file the Actor
        # itself handed over. A Proposer is given the frozen program and may put a sentence of the Actor's own into its proposal; the
        # Actor's file was then taken for a leak of the proposal, and no revision after that proposal's trials could be prepared.
        self.stop_on_leaks(session, [*self.sealed_words(), *(self.reg().get("words_no_actor_workspace_may_hold") or ()), *own_words], who="the Actor",
                           others=[*self.proposal_texts(state), *self.request_words(but="actor")], own=self.handed_over_by_the_actor(state, part))
        self.log().add("trigger", chosen_by="rule", evidence=handed_runs, role="actor", trigger=step["trigger"], session=session, corrects=corrects, package=label, actor_harness=harness, **({"task": name, "part": part, "looks": sorted(looks)} if self.second else {}),
                       **({"called_by": [run for run in handed_runs if run in said and "beside" not in said[run]], "handed_as": dict(names),
                           "kept_beside_for_comparison": {run: told["beside"] for run, told in said.items() if "beside" in told}} if said else {}))
        state["sessions"]["actor"].append(session)
        state["handed_to_actor"] = sorted({*state.get("handed_to_actor", []), *handed_runs})
        if adaptation:
            state["adaptations"] = state.get("adaptations", 0) + (0 if corrects else 1)
        state["open_session"] = {"role": "actor", "session": session, "trigger": step["trigger"], "handed_runs": handed_runs, "package": label, "harness": harness, "task": name,
                                 **({"corrects": corrects, "diagnosis": "--diagnosis" in command} if self.fourth else {}),
                                 **({"five": five, "comparable": sorted(comparable["others"].values()) if comparable is not None else [], "names": dict(names),
                                     "called_by": [run for run in handed_runs if run in said and "beside" not in said[run]],
                                     "beside": {run: told["beside"] for run, told in said.items() if "beside" in told}} if (self.fifth and not adaptation) else {}),
                                 **({"retest": retest} if retest is not None else {})}
        self.save(state)
        return {"session": session, "trigger": step["trigger"], "task": name, "package": label, "handed_runs": names, "prepared": done.stdout[done.stdout.find("{"):][:600]}

    # ------------------------------------------------------------------------------- the quality principles
    def principles(self) -> dict[str, Any] | None:
        """The public quality principles of this cycle, checked against what was registered; None when it registers none.

        The user (PROJECT.md D77): "Give the Proposer, Actor and Curator the same public quality principles. Freeze
        one version before learning and use it across all tasks and comparison arms." Version 4 of the Actor's
        harness tells them, so a cycle that uses it registers them and the two other roles are told the same; and
        the version of the code has to be the one the registration names.
        """
        from friday_agent import quality_principles

        registered = self.reg()
        named, fourth = registered.get("quality_principles"), int(registered.get("actor_harness", 3)) >= 4
        if named is None and not fourth:
            return None
        if named is None:
            raise Refused("version 4 of the Actor's harness tells the public quality principles: a cycle that uses it registers them (`quality_principles`), so that the Proposer and the Curator are told the same")
        if not fourth:
            raise Refused("the quality principles are registered with version 4 of the Actor's harness, which tells them: an Actor of an earlier version would be told other requirements than the two other roles")
        from friday_agent.transfer_round import PRINCIPLES_OF_HARNESS

        harness = int(registered.get("actor_harness", 3))
        if self.second and harness < 5:
            raise Refused("the second version of the cycle's harness is registered with version 5 of the Actor's harness, which tells the same two principles and the same request about quality")
        if harness >= 5 and not self.second:
            raise Refused("version 5 of the Actor's harness is registered with the second version of the cycle's harness (`cycle_harness: 2`): the three roles are told the same principles")
        if self.third != (harness >= 6):
            raise Refused("the third version of the cycle's harness (`cycle_harness: 3`) is registered with version 6 of the Actor's harness or a later one, and those versions with no other: the three roles are given the same kind of record")
        if self.fourth != (harness >= 8):
            raise Refused("the fourth version of the cycle's harness (`cycle_harness: 4`) is registered with version 8 of the Actor's harness or a later one, and those versions with no other: the three roles are told the same of a sequence of tasks")
        if self.fifth != (harness >= 9):
            # Framework 0.47.0: version 10 of the Actor's harness is version 9 with the starts of a revision told by name; it goes with the fifth version too.
            raise Refused("the fifth version of the cycle's harness (`cycle_harness: 5`) is registered with version 9 of the Actor's harness or with version 10, and those versions with no other: a revision may be given runs of other frozen code from the same scene")
        now = quality_principles.record(PRINCIPLES_OF_HARNESS[harness])
        if named.get("version") != now["version"] or named.get("sha256") != now["sha256"]:
            raise Refused(
                f"the quality principles of this code (version {now['version']}, {now['sha256'][:12]}) are not the version that was registered "
                f"(version {named.get('version')}, {str(named.get('sha256'))[:12]}): one version is frozen before learning and used across all tasks and arms"
            )
        return now

    def preferences(self, task: str, told: Mapping[str, Any] | None = None) -> tuple[str, ...]:
        """The short preferences a task adds to the principles, from its one place in the registration (none is usual)."""
        from friday_agent import quality_principles

        registered = self.reg()
        if told is None:
            told = registered["learning_task"] if task == self.task else registered["tasks"][task]
            also = (registered.get("tasks") or {}).get(task) or {}
            if task == self.task and "preferences" in also and list(also["preferences"]) != list(told.get("preferences") or ()):
                raise Refused(f"the preferences of {task} are registered in two places that do not agree (`learning_task` and `tasks`)")
        if told.get("task_requirements"):
            raise Refused("with the quality principles a task registers its goal and, when it has any, its preferences (`preferences`): it has no requirement lines of its own (`task_requirements`)")
        preferences = tuple(told.get("preferences") or ())
        refusals = quality_principles.preference_refusals(preferences, int((registered.get("quality_principles") or {}).get("version", quality_principles.VERSION)))
        if refusals:
            raise Refused("the preferences of a task: " + "; ".join(refusals))
        return preferences

    def quality(self, task: str | None) -> str | None:
        """What a role is told of quality: the principles, and the preferences of ``task`` when one is named. None without principles."""
        from friday_agent import quality_principles

        principles = self.principles()
        if principles is None:
            return None
        return quality_principles.block(self.preferences(task) if task is not None else (), principles["version"])

    def harness_arguments(self, harness: int, task: Mapping[str, Any], *, label: str, state: Mapping[str, Any]) -> list[str]:
        """The arguments of a preparation that follow from the version of the Actor's harness.

        Up to version 3: the session whose hand-over gives the examples, and the package they were handed over
        with when another version of the library is given. Version 4 (framework 0.32.0): the neutral examples, so
        neither; the preferences ``task`` adds to the quality principles every role is given, when it adds any; and
        the host's registration of the public tools it cannot answer, which the text of `api.md` then says.
        """
        registered = self.reg()
        if harness < 4:
            told = ["--actor-harness", str(harness), "--examples-session", registered["examples_session"]]
            return told + (["--package-of-examples", state["packages"]["L0"]] if label != state["packages"]["L0"] else [])
        self.principles()
        told = ["--actor-harness", str(harness)]
        if harness >= 5:
            told += ["--quality-requests", str(self.requests_limit())]
        for text in self.preferences("", task):
            told += ["--preference", text]
        unavailable = registered.get("tools_unavailable_on_this_host")
        if unavailable:
            path = self.cycle / "tools-unavailable-on-this-host.json"
            path.write_text(json.dumps(unavailable, indent=1), encoding="utf-8")
            told += ["--unavailable-tools", str(path)]
        return told

    def handed_over_by_the_actor(self, state: Mapping[str, Any], part: str | None = None) -> list[str]:
        """The SHA-256 of every file the Actor's sessions of this cycle handed over, and of the files of ``part`` (framework 0.46.1).

        What the Actor wrote itself: a copy of such a file in a workspace of the Actor tells it nothing of another role,
        whatever another role wrote afterwards (:meth:`stop_on_leaks`). ``part``: the session whose hand-over a session
        is opened for, which may be of an earlier cycle.
        """
        sessions = {*((state.get("sessions") or {}).get("actor") or ()), *([part] if part else [])}
        found: set[str] = set()
        for session in sorted(sessions):
            directory = self.out_dir(str(session))
            if directory.is_dir():
                found |= {hashlib.sha256(path.read_bytes()).hexdigest() for path in directory.rglob("*") if path.is_file()}
        return sorted(found)

    def stop_on_leaks(self, session: str, forbidden: Sequence[str], *, who: str, outside: Sequence[str] = (), allowed_below: str = "package/",
                      others: Sequence[str] = (), own: Sequence[str] = ()) -> None:
        """Scan the workspace of a prepared session; on a hit remove it and what the host recorded of it, and refuse.

        ``forbidden`` may be in no file; ``outside`` may be in no file except those below ``allowed_below`` (the
        released package may cite the names of the records its claims rest on; no record itself is in a workspace).
        ``others`` (framework 0.46.1): the words of other roles, which may be in no file but a copy, to the byte, of
        a file the role of the workspace handed over itself (``own``: the SHA-256 of each such file). Without ``own``
        they are looked for in every file, as ``forbidden`` is.
        """
        workspace = development._workspace(self.where(), session)
        found = learning_cycle.leaks(workspace, forbidden)
        found += [hit for hit in learning_cycle.leaks(workspace, outside) if not hit.startswith(allowed_below)]
        found += learning_cycle.leaks(workspace, others, but=own)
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
        """Read what an Actor session handed over: the static checks (CPU). Nothing is run.

        Framework 0.33.0, a cycle of the second version of the harness: the hand-over of an adaptation is the copy of
        the part of the task the session was opened for, checked with that task's plan and compared with that task's
        part, and what it changed is recorded (:mod:`friday_agent.adapter_record`). Of a revision, what the session
        says it changed, on which runs and with what prediction is put on record here, before any run of it is
        planned ("Before retesting, record what the Actor changed, which evidence motivated the change, and what
        difference it predicts").
        """
        from friday_agent import adapter_record

        state, registered = self.load(), self.reg()
        opened = state["open_session"]
        if opened["session"] != session or opened["role"] != "actor":
            raise Refused(f"session {session} is not the open session of the Actor")
        name = opened.get("task") or self.task
        own = name == self.task
        part = self.part_of(state, name)
        refusals = self.hand_over_check(session, registered["learning_task"]["plan"] if own else registered["plans"][name])
        part_out, out = self.out_dir(part), self.out_dir(session)
        changed = sorted(path.name for path in out.iterdir() if path.is_file() and (not (part_out / path.name).is_file() or path.read_bytes() != (part_out / path.name).read_bytes()))
        adaptation = opened["trigger"] == "adaptation_to_a_candidate"
        runs_changed = any(file in changed for file in CODE_FILES)
        revised: list[str] = []
        handed_expectations = None
        known = {(opened.get("names") or {}).get(run) or state["runs"][run]["handed_as"]: run for run in opened["handed_runs"]}      # framework 0.43.3: under the name each was handed by
        # Framework 0.47.0: the starts the session was told its change is run from (`retest.md`). They are starts of the plan this take
        # makes: the host checks that before anything of the hand-over is put on record, so that no expectation names a start no run is made from.
        told_starts = opened.get("retest") if int(opened.get("harness", 1)) >= 10 and opened["trigger"] != "adaptation_to_a_candidate" else None
        if told_starts is not None:
            now_planned = {handed for handed, _cases, _case in self.retest_planned(state, opened["handed_runs"], five=opened.get("five"))}
            if not set(told_starts) <= now_planned:
                raise Refused(f"session {session} was told its change is run from {sorted(told_starts)}, and the rule plans the runs from {sorted(now_planned)} now: the state changed while the session was open")
        if not refusals:
            before, after = self.declared(part), self.declared(session)
            revised = sorted(skill for skill in after if before.get(skill) != after[skill])
            if "program.py" in changed and not revised:
                revised = sorted(skill for skill, entry in after.items() if skill_package.SHARED not in entry)
            if opened.get("harness", 1) >= 3 and not adaptation:
                handed_expectations, unread = learning_cycle.read_hand_over(out, learning_cycle.EXPECTATIONS_FILE)
                refusals = unread or learning_cycle.expectation_refusals(handed_expectations, revised_skills=revised if runs_changed else [], **({"said": True, "runs": sorted(known)} if self.second else {}),
                                                                         **({"starts": sorted(told_starts)} if told_starts is not None else {}))
                if self.third and not refusals:
                    # Framework 0.37.0: which observation changed a decision, which run and stretch of it shows it, what remains uncertain.
                    from friday_agent import cycle_three

                    last = self.exports(list(known.values()))
                    given = [entry["path"] for entry in self.handover(session).get("files") or ()]
                    refusals = cycle_three.decisions_refusals(handed_expectations, runs={handed_as: last[run] for handed_as, run in known.items()}, files=given, changed=runs_changed)
        handed_adaptation = None
        if not refusals and adaptation and opened.get("harness", 1) >= 7:
            # Framework 0.40.0: what the copy took over from the part's own code and what became of that code, as the session
            # says it (`adaptation.json`), checked against the two versions of the part and the candidate. Static.
            handed_adaptation, unread = learning_cycle.read_hand_over(out, adapter_record.ADAPTATION_FILE)
            asked = [item["skill"] for item in state["curation"]["handed"].get("entries") or () if item.get("change") in ("added", "changed", "split")]
            refusals = unread or adapter_record.consolidation_refusals(handed_adaptation, original_dir=part_out, adapted_dir=out, candidate_dir=self.package_dir(opened["package"]), entries=asked)
        if self.third:
            self.access(session, "actor", handed_expectations, sorted(known))
        handed_diagnosis = None
        if self.fourth and not refusals and opened.get("diagnosis") and runs_changed:
            # Framework 0.41.0: before the last revision of a first program, the evidence behind the diagnosis, the intended change
            # and what is expected, as the session wrote them. Put on record below, before any run of the revision.
            from friday_agent import cycle_four
            from friday_agent.transfer_round import DIAGNOSIS_FILE

            handed_diagnosis, unread = learning_cycle.read_hand_over(out, DIAGNOSIS_FILE)
            last = self.exports(list(known.values()))
            refusals = unread or cycle_four.diagnosis_refusals(handed_diagnosis, runs={handed_as: last[run] for handed_as, run in known.items()})
        if self.fourth and not refusals and not adaptation:
            refusals = self.reuse_take(state, session, opened["package"])
        if not refusals:
            refusals = self.quality_take(state, session, "actor", names=known, ahead={"session": session})
        if refusals:
            (self.cycle / "hand-overs").mkdir(exist_ok=True)
            (self.cycle / "hand-overs" / f"{session}.refusals.json").write_text(json.dumps(refusals, indent=1), encoding="utf-8")
            self.log().add("hand_over_refused", chosen_by="host", session=session, role="actor", refusals=refusals)
            state["open_session"] = None
            state["last_refused"] = {"role": "actor", "session": session, "trigger": opened["trigger"]}
            if self.fourth and not adaptation and opened.get("corrects"):
                # The correction of a refused revision was refused as well: that revision is used, and the code stays as it was.
                state.pop("last_refused", None)
                self.log().add("actor_hand_over", chosen_by="rule", evidence=opened["handed_runs"], changed=[], declaration_changed=[], what="a revision and its one correction were refused by the static check: the code that runs stays as it is")
                state.setdefault("actor_left_as_is", []).append(session)
                if not self.pilot_book(state)["first"]["frozen"]:
                    self.pilot_book(state)["first"].pop("judged", None)
                    self.judge_first(state)
                else:
                    state["unseen"], state["tests_unseen"] = [], []
                    if self.fifth:
                        self.five_left_as_is(state, session, why="its revision and the one correction of it were refused by the static check: the program stays as it is")
            self.save(state)
            return {"session": session, "refusals": refusals, "changed": changed}
        if own and not adaptation and (out / "program.py").is_file():
            # Framework 0.54.0: where the code of a revision came from, as far as the operator's starter goes (nothing where none is registered).
            self.starter_recorded(session, {"program.py": (out / "program.py").read_text(encoding="utf-8")}, of="the program of a revision of the task's own part", chosen_by=f"actor:{session}")
        if handed_diagnosis is not None:
            self.log().add("diagnosis_recorded", chosen_by=f"actor:{session}", evidence=sorted({known[item["run"]] for item in handed_diagnosis["evidence"]}), session=session, parent=state["part"],
                           diagnosis=handed_diagnosis["diagnosis"], change=handed_diagnosis["change"], expect=handed_diagnosis["expect"],
                           evidence_said=[{"run": known[item["run"]], "steps": item["steps"], "shows": item["shows"]} for item in handed_diagnosis["evidence"]], before_any_run_of_it=True)
        if adaptation and self.second:
            state["curation"].setdefault("adapted", {})[name] = session
            state["verification"]["adaptations"] = [task for task in state["verification"]["adaptations"] if task != name]
            record = adapter_record.record(original_dir=part_out, adapted_dir=out, candidate_dir=self.package_dir(opened["package"]))
            state["curation"].setdefault("adapters", {})[name] = {"session": session, "original": part, "record": record, **({} if handed_adaptation is None else {"consolidation": handed_adaptation})}
            self.log().add("adaptation_hand_over", chosen_by=f"actor:{session}", evidence=opened["handed_runs"], changed=changed, package=opened["package"], declaration_changed=revised, task=name, original=part)
            self.log().add("adapter_recorded", chosen_by="host", task=name, session=session, original=part, package=opened["package"], program=record["program"], declaration=record["declaration"],
                           supplies=record["the_adapter_supplies"], observation=record["the_observation_behind_an_effect"], other_files_changed=record["other_files_changed"],
                           **({} if handed_adaptation is None else {"said_by_the_actor": {
                               "takes_over": [{"component": item["component"], "local_functions": list(item["local_functions"])} for item in handed_adaptation["takes_over"]],
                               "local_code": {status: sorted(item["function"] for item in handed_adaptation["local_code"] if item["status"] == status) for status in adapter_record.LOCAL_STATUSES},
                           }}))
            self.close_verification_if_done(state)
        elif adaptation:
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
            if self.fifth:
                self.five_left_as_is(state, session, why="the Actor was given the records and left the program as it is")
            if self.fourth and not self.pilot_book(state)["first"]["frozen"]:
                # A revision of a first program that changed nothing that runs is a revision used: the same run is read again.
                self.pilot_book(state)["first"].pop("judged", None)
                self.judge_first(state)
        else:
            self.log().add("actor_hand_over", chosen_by=f"actor:{session}", evidence=opened["handed_runs"], changed=changed, declaration_changed=revised, expectations=None if handed_expectations is None else len(handed_expectations["expectations"]))
            if self.second:
                cited = sorted({known[run] for item in (handed_expectations or {}).get("expectations") or () for run in item.get("evidence") or ()})
                of_a_trial = [run for run in cited if state["runs"][run]["kind"] == "trial"]
                self.log().add(
                    "revision_recorded", chosen_by=f"actor:{session}", evidence=cited, session=session, parent=state["part"],
                    # Framework 0.33.1: which of the runs the session names are trials the Proposer designed, and which are other
                    # development runs of the code ("which changes followed from the Proposer's trial and which came from other evidence").
                    followed_from={"trials_of_the_proposer": of_a_trial, "other_development_runs": [run for run in cited if run not in of_a_trial],
                                   "handed_trials": [run for run in opened["handed_runs"] if state["runs"][run]["kind"] == "trial"]},
                    changes=[{key: item.get(key) for key in ("skill", "what", "evidence", "predicts", "measure", "direction", "applies", "condition", *(("starts",) if told_starts is not None else ()))} for item in (handed_expectations or {}).get("expectations") or ()],
                    program=adapter_record.program_changes((part_out / "program.py").read_text(encoding="utf-8"), (out / "program.py").read_text(encoding="utf-8")), before_any_run_of_it=True,
                )
            state["parts_before"].append(state["part"])
            state["part"] = session
            state["revised_skills"] = revised
            state["revised_since_curation"] = sorted({*state["revised_since_curation"], self.task})
            state["unseen"], state["tests_unseen"] = [], []
            state["expectations"], state["questions"], state["expectations_handed"] = None, [], handed_expectations
            tests = self.plain_tests(state)      # framework 0.47.0: the rule as it was, in one place for the take and for what a session is told before it
            parent = state["parts_before"][-1]
            if self.fifth:
                # Framework 0.43.0: the failing start and the starts the version before had completed ("Preserve the original result
                # and retest the revision on the failing start and previously successful starts").
                tests = self.five_tests(state, opened, tests, parent=parent)
                tests = self.ordinary_retest(state, session, opened, tests, parent=parent)      # framework 0.43.2: the host's own check of the revision
                self.five_revised(state, session, opened, parent=parent, tests=tests)
            # Framework 0.44.0 (the user, 2026-12-06, PROJECT.md D114: "A rerun from that start after repair is an Actor repair retest. Link it to
            # the failure and the revised program, and count its episode and cost once."): the run of a revision from a start carries the
            # program it revises and every failure from that start that called the session. It is a retest of a revision and nothing else.
            failures = {(cases, case): [run for run in opened.get("called_by") or () if run in state["runs"] and (state["runs"][run]["cases"], state["runs"][run]["case"]) == (cases, case)] for _handed, cases, case in tests} if self.fifth else {}
            state["to_run"] = [self.run_item(state, f"{self.tag}-{handed}-{session}", task=self.task, session=session, cases=cases, case=case, kind="test", handed_case=handed,
                                             **({"revises": parent, "after_the_failures": failures[(cases, case)]} if self.fifth else {})) for handed, cases, case in tests]
            # The same starts by the code before the revision, where no valid run of it is on record: the other side of each pair.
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
        if verification is not None and not any(verification.get(key) for key in ("adaptations", "to_run", "to_design", "unreturned", "answers")):
            state["verification"] = None
            state["candidate_awaiting_checks"] = True
