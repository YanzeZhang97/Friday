"""The CPU acceptance of the campaign entry point: the learning loop of the three roles from an empty library, into a second task. Host side.

    deploy/friday accept-loop --fixture DIR [--must-not-contain PATH ...] [--keep]

It makes a campaign from nothing in a scratch directory and takes it through `deploy/friday campaign ...`, every step a process of
the documented entry point, as an operator would:

  1. the run state from nothing (`init`, `authorize`, `register`): a new ledger, an empty library, a registration;
  2. the task-selection protocol on that registration (the registered draw of the first task; later the session that chooses);
  3. the task's materials: the host's sheet from the benchmark's own environment, the looks, the registration of its cycle;
  4. the roles through their workspaces: a first program, the run that fails, the failure handed back to the Actor, its revision,
     the freeze, the host's ordinary start;
  5. a relative scene request: through `campaign scene`, and then as a Proposer's paired test, which the host sets up through the
     simulator's adapter, saves and registers as a development start;
  6. the Curator's hand-over, the host's decision, the released version of the library;
  7. the boundary, the choice of the next task, and the workspace of the second task's fresh Actor with that library in it.

Three things are stood in for, and only these (deploy/checks/standin.py says what each is): the model sessions of the roles, the
simulator's runs with the three services behind them, and the looks. No GPU, no service, no model, no token. The simulator's adapter
behind the scene request is the real one, on the CPU; so are the entry point, the host's steps, the framework's checks of every
hand-over, the ledger and the library.

Not exercised, and so not shown by a PASS: a real session of any role; a real episode, a real look and the evaluator on a record of
this machine; the Curator's active verification (an adapted copy, matched runs, the results returned to the Curator, a repair, a
retest, a recheck) and the session of the Proposer a Curator may ask for; a counterexample found by a Proposer's trial; a second
question that is asked; the third task.

`--must-not-contain PATH` names a path that nothing the walk writes may mention (an old run root, another checkout, a tools folder
of another machine); the files the stand-ins copied from the fixture are records of earlier runs and are left out of that search.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

DEPLOY = Path(__file__).resolve().parents[1]
ENTRY = DEPLOY / "friday"
CHECKS: list[dict[str, Any]] = []
RELATIONS = ("left_of", "in_front_of", "behind", "right_of")
# What a role's workspace may never hold of the host's side of a run, by file name.
HOST_FILES = ("host.jsonl", "evaluation.json", "handling.v8.json", "completion.json", "summary.json", "shared_calls.jsonl", "handling_reference.v4.json", "motion_reference.json")
# What no file of the entry point, of the host's tools or of the stand-ins may name: a place of one machine.
MACHINE = re.compile(r"/data/home|/home/[a-z]|operator-tools|friday-runs/w0-|~/friday-runs/w0|run-trees/framework-0")


def check(section: str, what: str, ok: bool, **told: Any) -> bool:
    CHECKS.append({"section": section, "what": what, "ok": bool(ok), **({} if ok else {"told": told})})
    print(f"{'ok  ' if ok else 'FAIL'} [{section}] {what}" + (f"\n       {json.dumps(told, default=str)[:900]}" if told and not ok else ""), flush=True)
    return bool(ok)


class Walk:
    def __init__(self, home: Path, config: Path, fixture: Path) -> None:
        self.home, self.fixture = home, fixture
        self.env = {**os.environ, "FRIDAY_CAMPAIGN_DIR": str(home), "FRIDAY_CLAUDE_CONFIG_DIR": str(config), "FRIDAY_STANDIN": str(DEPLOY / "checks" / "standin.py"), "FRIDAY_STANDIN_FIXTURE": str(fixture)}
        self.root, self.host = home / "run-root", home / "run-root" / "host_only"
        self.steps = 0

    def run(self, *arguments: str) -> tuple[int, str]:
        """One command of the entry point: `deploy/friday campaign ARGUMENT...`."""
        self.steps += 1
        done = subprocess.run([str(ENTRY), "campaign", *arguments], capture_output=True, text=True, env=self.env)
        return done.returncode, done.stdout + (("\n" + done.stderr[-1500:]) if done.returncode not in (0, 2, 3) else "")

    def told(self, *arguments: str) -> tuple[int, Any]:
        code, text = self.run(*arguments)
        found = text[text.index("\n{") + 1:] if not text.startswith("{") and "\n{" in text else text
        try:
            return code, json.loads(found[:found.rindex("}") + 1])
        except ValueError:
            return code, {"_printed": text[-1200:]}

    def due(self) -> dict[str, Any]:
        return self.told("status")[1]

    def do(self) -> tuple[int, str]:
        return self.run("do")

    def json(self, *parts: str) -> Any:
        return json.loads(self.host.joinpath(*parts).read_text(encoding="utf-8"))

    def stood_in(self, kind: str) -> list[dict[str, Any]]:
        path = self.home / "standin.json"
        return [item for item in (json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []) if item["kind"] == kind]

    def session(self, section: str, role: str, trigger: str, *, expect_refusals: bool = False) -> dict[str, Any]:
        """One session of a role: the host prepares it, the stand-in hands over, the host takes the hand-over. Returns what the take told."""
        before = self.due()
        said = before.get("the_driver_says") or {}
        ok = before.get("due") in ("cycle", "host") and (role == "choice" or (said.get("role"), said.get("trigger")) == (role, trigger))
        check(section, f"the driver calls a session of the {role} ({trigger})", ok, status=before)
        code, text = self.do()
        pending = self.due().get("pending") or {}
        check(section, f"`campaign do` prepares it and starts nothing: the session {pending.get('session')} waits for `campaign session --launch`",
              code == 0 and pending.get("kind") == "session" and pending.get("role") == role and not (self.host / "dev" / str(pending.get("session")) / "session.json").exists(), code=code, text=text[-600:])
        code, shown = self.told("session")
        check(section, "`campaign session` without `--launch` says what would be started, and starts nothing", code == 0 and shown.get("launched") is False and not (self.host / "dev" / pending["session"] / "session.json").exists(), shown=shown)
        code, text = self.run("session", "--launch")
        check(section, f"the stand-in hands over in the place of the model session {pending['session']}", code == 0 and "a stand-in" in text, text=text[-400:])
        code, text = self.do()
        took = json.loads(text[text.index("\n{") + 1:text.rindex("}") + 1]) if "\n{" in text else {}
        refused = bool(took.get("refusals")) or code != 0
        check(section, f"the host takes the hand-over of {pending['session']} by its own checks" + (", which refuse it" if expect_refusals else ": no refusal"), refused == expect_refusals, code=code, took=took, text=text[-700:])
        return {"session": pending["session"], **took}

    def runs(self, section: str, count: int) -> list[str]:
        """The batch of runs that is due: the host writes its script, the stand-in leaves the records, the host takes them."""
        code, text = self.do()
        waiting = json.loads((self.home / "operator.json").read_text(encoding="utf-8")) if (self.home / "operator.json").is_file() else {}
        script = Path(waiting.get("script", "/nonexistent"))
        body = script.read_text(encoding="utf-8") if script.is_file() else ""
        check(section, f"`campaign do` writes the script of the batch ({len(waiting.get('runs') or ())} run(s)) and runs nothing; the script calls this campaign's own launchers",
              code == 0 and len(waiting.get("runs") or ()) == count and f"T={self.home / 'tools'}" in body and '"$T/dev.sh" episode' in body and '"$T/score.sh"' in body
              and not any((self.host / name / "summary.json").exists() for name in waiting.get("runs") or ()), code=code, waiting=waiting, text=text[-500:])
        code, shown = self.told("runs")
        check(section, "`campaign runs` without `--launch` says what would be run, and runs nothing", code == 0 and shown.get("launched") is False, shown=shown)
        code, text = self.run("runs", "--launch")
        check(section, "the stand-in leaves a recorded run under each name in the place of the simulator", code == 0 and text.count("a stand-in") == count, text=text[-500:])
        code, text = self.do()
        took = json.loads(text[text.index("\n{") + 1:text.rindex("}") + 1]) if "\n{" in text else {}
        check(section, f"the host takes the runs: {took.get('taken')}", code == 0 and sorted(took.get("taken") or ()) == sorted(waiting.get("runs") or ()) and not took.get("refusals") and not took.get("left"), took=took, text=text[-500:])
        self.last_runs = took
        return list(took.get("taken") or ())

    def looks(self, section: str, count: int) -> None:
        code, shown = self.told("looks")
        names = [look["name"] for look in shown.get("looks_due") or ()]
        check(section, f"`campaign looks` without `--launch` names the {count} look(s) that are due, and makes none", code == 0 and len(names) == count and shown.get("launched") is False and not any((self.host / name).exists() for name in names), shown=shown)
        code, text = self.do()
        check(section, "`campaign do` takes nothing while a look is due (exit 3)", code == 3, code=code, text=text[-300:])
        code, text = self.run("looks", "--launch")
        check(section, "the stand-in leaves the recorded look under each name in the place of a reset and a rendering", code == 0 and text.count("a stand-in") == count, text=text[-400:])


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def workspace_of(walk: Walk, session: str) -> Path:
    return Path(walk.json("dev", session, "handover.json")["workspace"])


def host_files_in(workspace: Path) -> list[str]:
    return sorted(str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file() and path.name in HOST_FILES)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fixture", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--must-not-contain", nargs="*", default=[])
    options = parser.parse_args()
    fixture, scratch = options.fixture.resolve(), options.scratch
    started = time.time()
    manifest = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
    sums = [line.split("  ", 1) for line in (fixture / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if line.strip()]
    wrong = [name for digest, name in sums if not (fixture / name).is_file() or sha(fixture / name) != digest]
    section = "0. the fixture and the checkout"
    check(section, f"the fixture is whole: {len(sums)} files with the digests it lists", not wrong, wrong=wrong[:5])
    logic = [DEPLOY / "friday", *sorted((DEPLOY / "lib").glob("*")), *sorted((DEPLOY / "host").glob("*.py")), DEPLOY / "checks" / "standin.py", DEPLOY / "checks" / "accept_loop.py", DEPLOY / "checks" / "make_loop_fixture.py",
             DEPLOY / "campaign.example.yaml", DEPLOY / "config.example.env"]
    named = {str(path.relative_to(DEPLOY)): sorted(set(MACHINE.findall(path.read_text(encoding="utf-8")))) for path in logic if path.is_file() and path.name != "accept_loop.py"}
    check(section, f"no file of the entry point, of the host's tools or of the stand-ins names a place of one machine ({len(named)} files read)", not any(named.values()), named={key: value for key, value in named.items() if value})

    home, config = scratch / "campaign", scratch / "model-config"
    config.mkdir(parents=True)
    walk = Walk(home, config, fixture)

    # ------------------------------------------------------------------ 1. the run state from nothing
    section = "1. the run state from nothing"
    code, told = walk.told("init", "--evaluator", str(fixture / "evaluator"), "--by", "the CPU acceptance of the loop")
    record = json.loads((home / "campaign.json").read_text(encoding="utf-8")) if (home / "campaign.json").is_file() else {}
    check(section, "`campaign init` makes the campaign in an empty directory: run root, ledger, launchers, the evaluator's two files checked against their pins",
          code == 0 and record.get("framework", {}).get("registered_frozen_version") is True and (home / "run-root" / "host_only" / "handling_reference.v4.json").is_file()
          and (home / "run-root" / "host_only" / "motion_reference.json").is_file() and all(os.access(home / "tools" / name, os.X_OK) for name in ("dev.sh", "score.sh")), code=code, told=told)
    ledger = [json.loads(line) for line in (home / "ledger.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    check(section, "the ledger is new: one line, written now; no earlier ledger, registration, run root or archive was read", len(ledger) == 1 and ledger[0]["entry"] == "open" and "nothing" in str(record.get("started_from")), ledger=ledger[:2])
    print(f"       (the ledger's first line names the campaign `{ledger[0].get('campaign')}` with {ledger[0].get('allowance_tokens')} tokens: the one configuration the frozen framework accepts)")
    code, text = walk.run("init", "--evaluator", str(fixture / "evaluator"))
    check(section, "a second `init` of the same directory is refused", code != 0 and "made once" in text, code=code, text=text[-300:])
    experiment = home / "experiment.yaml"
    template = (DEPLOY / "campaign.example.yaml").read_text(encoding="utf-8")
    check(section, "the experiment's configuration is the template, to be filled in", experiment.read_text(encoding="utf-8") == template)
    code, text = walk.run("register", "library")
    check(section, "nothing is registered from a template that is not filled in", code != 0 and "instructions" in text, code=code, text=text[-300:])
    from friday_agent import sequence

    tasks = sequence.pool(manifest["suite"])
    seed = next(value for value in range(100000) if sequence.first_task(tasks, seed=value, instance_seed=0)["task_id"] == manifest["task_id"])
    filled = (template.replace("tag: e41 ", "tag: acc ").replace('by: "the operator"', 'by: "the CPU acceptance of the loop"')
              .replace('  - "FILL IN: who authorized this experiment, when, and where that is recorded"', '  - "the CPU acceptance of the campaign entry point with stand-ins: no experiment and no authorization"')
              .replace("  seed: null\n  instance_seed: null\n  ordinary_seed: null", f"  seed: {seed}\n  instance_seed: 0\n  ordinary_seed: 7"))
    experiment.write_text(filled, encoding="utf-8")
    code, text = walk.run("register", "write")
    check(section, "a registration is refused while the ledger holds no authorization", code != 0 and "campaign authorize" in text, code=code, text=text[-300:])
    code, told = walk.told("authorize", "--by", "the CPU acceptance of the loop", "--note", "a scratch ledger of the CPU acceptance: no authorization of an experiment")
    held = told.get("ledger") or {}
    check(section, "`campaign authorize` writes the operator's entries on the frozen terms: the round is authorized and ready, the account registered, nothing blocked",
          code == 0 and held.get("round_ready") is True and held.get("blocked") == [] and held.get("reset_refused_now") == [] and len(held.get("accounts") or {}) == 1, code=code, told=told)
    entries_after_authorize = held.get("entries")
    code, told = walk.told("register", "library")
    check(section, "`campaign register library` releases the empty library L0: no shared skill, no function", code == 0 and told.get("shared_skills") == [] and told.get("functions") == [], code=code, told=told)
    code, told = walk.told("register", "write")
    registration = home / "run-root" / "host_only" / "registration-acc.json"
    registered = json.loads(registration.read_text(encoding="utf-8")) if registration.is_file() else {}
    check(section, f"`campaign register write` registers the sequence on framework {registered.get('framework_version')} with the digest of the host's own logic",
          code == 0 and registered.get("tag") == "acc" and len(str((registered.get("host_at_registration") or {}).get("sha256"))) == 64 and registered.get("cycle_harness") == 5, code=code, told=told)
    scripts = registered.get("host_scripts") or []
    check(section, "the host's logic it registers is the checkout's own files and this campaign's launchers, and the simulator's adapter of the checkout",
          bool(scripts) and all(path.startswith(str(DEPLOY)) or path.startswith(str(home / "tools")) for path in scripts) and registered.get("world") == str(DEPLOY / "host" / "scene_world_pool.py"), scripts=scripts)
    code, text = walk.run("register", "write")
    check(section, "a registration is written once", code != 0 and "written once" in text, code=code, text=text[-300:])

    # ------------------------------------------------------------------ 2. the task-selection protocol
    section = "2. the first task by the registered draw"
    code, text = walk.do()
    state = walk.json(registered["dir"], "sequence.json")
    drawn = sequence.first_task(tasks, seed=int(registered["draw"]["seed"]), instance_seed=int(registered["draw"]["instance_seed"]))
    check(section, "`campaign do` opens the sequence: the first task is the one the registered seeds draw by the framework's rule, and nothing else chose it",
          code == 0 and state["next"]["task_id"] == drawn["task_id"] == manifest["task_id"] and state["next"]["chosen_by"] == "the registered draw" and state["library"] == ["L0"], code=code, state=state)
    first = sequence.task_name(manifest["task_id"])

    # ------------------------------------------------------------------ 3. the task's materials
    section = "3. the task's materials"
    code, text = walk.do()
    sheet_file = walk.host / registered["dir"] / "sheets" / f"{first}.host.json"
    sheet = json.loads(sheet_file.read_text(encoding="utf-8")) if sheet_file.is_file() else {}
    check(section, "`campaign do` writes the host's sheet from the benchmark's own environment (CPU, no rendering) and registers the development cases",
          code == 0 and len(sheet.get("starts") or {}) == 5 and bool(sheet.get("movable")) and (walk.host / "dev" / f"cases-{sheet.get('cases_label')}.json").is_file(), code=code, text=text[-400:])
    walk.looks(section, 5)
    code, text = walk.do()
    state = walk.json(registered["dir"], "sequence.json")
    task = state["tasks"][0] if state["tasks"] else {}
    cycle = walk.json(task.get("registration", "missing.json")) if task else {}
    check(section, "`campaign do` registers the cycle of the task by the framework's rule and opens it: the library it starts with is L0, the Actor's harness is the registered one",
          code == 0 and cycle.get("start", {}).get("published") == "L0" and cycle.get("actor_harness") == 10 and cycle.get("world") == str(DEPLOY / "host" / "scene_world_pool.py")
          and (walk.host / task["cycle_dir"] / "state.json").is_file(), code=code, text=text[-500:])

    # ------------------------------------------------------------------ 4. the first program, the failure, the revision
    section = "4. a first program, its failure back to the Actor, the revision"
    took = walk.session(section, "actor", "new_task")
    one = took["session"]
    work = workspace_of(walk, one)
    check(section, "the workspace of the first Actor holds the look at its one start, the empty library and its record of scope, and no file of the host's side of a run",
          (work / "observation").is_dir() and (work / "library_scope.md").is_file() and not host_files_in(work), files=host_files_in(work))
    walk.runs(section, 1)
    check(section, "the run did not complete the task (the fixture's recorded run of that program)", list((walk.last_runs.get("completed") or {}).values()) == [False], took=walk.last_runs)
    failed = walk.last_runs["taken"][0]
    status = walk.due()
    check(section, "the driver hands the failing run back to the Actor for a revision", (status.get("the_driver_says") or {}).get("records") == [failed] and (status.get("the_driver_says") or {}).get("phase") == "first", status=status)
    took = walk.session(section, "actor", "new_development_evidence")
    two = took["session"]
    work = workspace_of(walk, two)
    handed = sorted(path.name for path in (work / "evidence").iterdir()) if (work / "evidence").is_dir() else []
    quality = (work / "quality.md").read_text(encoding="utf-8") if (work / "quality.md").is_file() else ""
    check(section, "the revising Actor was given the public record of the failing run and the evaluator's word about both principles, and no file of the host's side",
          any(failed.split("-", 1)[1] in name for name in handed) and "violated" in quality + "met" and bool(quality) and not host_files_in(work), handed=handed, files=host_files_in(work))
    walk.runs(section, 1)
    state = walk.json(task["cycle_dir"], "state.json")
    frozen = ((state.get("pilot") or {}).get("first") or {}).get("frozen") or {}
    check(section, "the revision's run met the registered outcome and the host froze that version as the task's program", frozen.get("part") == two and frozen.get("revisions") == 1, first=(state.get("pilot") or {}).get("first"))
    walk.runs(section, 1)
    state = walk.json(task["cycle_dir"], "state.json")
    check(section, "the host ran the frozen program from the ordinary start it drew before anything of the task ran", any(run.get("kind") == "ordinary" for run in state["runs"].values()), kinds=sorted({run.get("kind") for run in state["runs"].values()}))

    # ------------------------------------------------------------------ 5. a relative scene request
    section = "5. a relative scene request"
    requests = scratch / "requests"
    requests.mkdir()
    movable, references = list(sheet["movable"]), list(sheet["references"])
    (requests / "coordinate.json").write_text(json.dumps({"place": movable[0], "relation": "left_of", "of": next(name for name in references if name != movable[0]), "distance": "near", "xy": [0.1, 0.2]}), encoding="utf-8")
    starts = sorted(sheet["starts"])
    code, told = walk.told("scene", starts[0], str(requests / "coordinate.json"))
    check(section, "a request that gives a coordinate is no request: `campaign scene` refuses it by the framework's rule of form, and nothing is simulated", code == 2 and told.get("a_request") is False and bool(told.get("refusals_of_form")) and "feasible" not in told, code=code, told=told)
    others = [name for name in references if name != movable[0]]
    candidates = [{"place": movable[0], "relation": relation, "of": other, "distance": distance} for distance in ("near", "apart") for relation in RELATIONS for other in others]
    feasible, refused = None, None
    for start in [name for name in starts if name != sheet["first_start"]][:3]:
        for index, placement in enumerate(candidates[:10]):
            file = requests / f"{start}-{index}.json"
            file.write_text(json.dumps(placement), encoding="utf-8")
            code, told = walk.told("scene", start, str(file))
            if told.get("feasible") is True and feasible is None:
                feasible = {"start": start, "placement": placement, "told": told, "code": code}
            elif told.get("feasible") is False and refused is None:
                refused = {"start": start, "placement": placement, "told": told, "code": code}
            if feasible and refused:
                break
        if feasible:
            break
    check(section, "a relative request the scene has no room for is told to a role in one coarse sentence; the places tried and the reasons stay on the host",
          refused is not None and refused["code"] == 2 and len(refused["told"].get("told_to_a_role") or ()) == 1 and "could not set this scene up" in refused["told"]["told_to_a_role"][0]
          and len((refused["told"].get("host_only") or {}).get("tried") or ()) >= 1, refused=refused and {key: refused[key] for key in ("start", "code")})
    check(section, "a relative request (a thing, a relation, a reference, a distance in words) is set up by the simulator's adapter from a registered start, and comes to rest as a scene the host stands behind",
          feasible is not None and feasible["code"] == 0 and len(str(feasible["told"].get("state_sha256"))) == 64, tried=len(candidates))
    check(section, "the same request from the same start gives the same state twice: the scene is a reproducible start", bool(feasible) and feasible["told"].get("made_twice_the_same_state") is True)
    if feasible is None:
        return finish(scratch, started, walk)
    (home / "standin-scene.json").write_text(json.dumps({"start": feasible["start"], "placement": feasible["placement"]}), encoding="utf-8")
    took = walk.session(section, "proposer", "review_after_success")
    three = took["session"]
    check(section, "the host takes the Proposer's paired test (one start as it is, one scene made by that one placement) and sets the scene up itself", took.get("status") == "awaiting_looks" and bool(took.get("pair")), took=took)
    work = workspace_of(walk, three)
    check(section, "the Proposer's workspace held a look at every development start, and no file of the host's side of a run", sorted(path.name for path in (work / "starts").iterdir()) == starts and not host_files_in(work), files=host_files_in(work))
    scenes = sorted((walk.host / "scenes").glob("*.npy"))
    import numpy as np

    saved = hashlib.sha256(np.ascontiguousarray(np.load(scenes[0])[0]).tobytes()).hexdigest() if scenes else None
    check(section, "the scene is saved on the host as the state an episode restores, and it is the state `campaign scene` gave for the same request", len(scenes) == 1 and saved == feasible["told"]["state_sha256"], scenes=[path.name for path in scenes], saved=saved)
    state = walk.json(task["cycle_dir"], "state.json")
    pair = ((state.get("pilot") or {}).get("pairs") or [{}])[0]
    made = next((scene for scene in (pair.get("scenes") or {}).values() if scene.get("constructed")), {})
    cases_file = walk.host / "dev" / f"cases-{made.get('cases')}.json"
    case = json.loads(cases_file.read_text(encoding="utf-8")) if cases_file.is_file() else {}
    situation = next(iter((case.get("situations") or {}).values()), {})
    check(section, "the saved scene is registered as a development case with the digest of its file: a start a later run can be made from again",
          bool(made.get("set_up")) and situation.get("scene") == str(scenes[0]) and situation.get("scene_sha256") == sha(scenes[0]) and all(entry.get("group") == "development" for entry in (case.get("cases") or {}).values()), made=made, situation=situation)
    feasibility = sorted((walk.host / task["cycle_dir"] / "feasibility").glob("*.json"))
    check(section, "what the host tried and why is kept in the cycle's own directory, on the host", len(feasibility) >= 1 and "told to no role" in feasibility[0].read_text(encoding="utf-8"))
    status = walk.due()
    check(section, "the driver asks for the look at the scene the host made before its session says whether it shows its condition", (status.get("the_driver_says") or {}).get("step") == "pair_looks", status=status)
    code, text = walk.do()
    walk.looks(section, 1)
    code, text = walk.do()
    check(section, "`campaign do` takes the look at the made scene", code == 0 and "awaiting_qualification" in text, code=code, text=text[-400:])
    took = walk.session(section, "proposer", "pair_qualification")
    walk.runs(section, 2)
    state = walk.json(task["cycle_dir"], "state.json")
    trial_cases = sorted({run.get("cases") for run in state["runs"].values() if run.get("kind") == "trial"})
    check(section, "the frozen program is run once from each scene of the pair, the made scene by its registered case", made.get("cases") in trial_cases and len([run for run in state["runs"].values() if run.get("kind") == "trial"]) == 2, trial_cases=trial_cases)

    # ------------------------------------------------------------------ 6. the Curator's decision and the library
    section = "6. the Curator's decision and the released library"
    took = walk.session(section, "proposer", "review_after_success")
    check(section, "the Proposer's second question is a stop, which the host takes", took.get("decision") == "stop", took=took)
    took = walk.session(section, "curator", "review_of_a_task")
    curator = took["session"]
    work = workspace_of(walk, curator)
    check(section, "the Curator's workspace held the library, the frontier and the task's records, and no file of the host's side of a run", (work / "library").is_dir() and (work / "frontier.md").is_file() and not host_files_in(work), files=host_files_in(work))
    status = walk.due()
    check(section, "with a hand-over that asks for no active verification the driver calls for the host's decision", (status.get("the_driver_says") or {}).get("step") == "settle", status=status)
    code, text = walk.do()
    settled = json.loads(text[text.index("\n{") + 1:text.rindex("}") + 1]) if "\n{" in text else {}
    library = walk.host / registered["library_dir"]
    released = library / "L1" / "package" / "standin_shared.py"
    check(section, f"the host decides by its registered rule and releases the next version of the library: {settled.get('version')} ({settled.get('decision')})",
          code == 0 and settled.get("closed") is True and settled.get("version") == "L1" and released.is_file() and released.read_bytes() == (walk.host / "dev" / curator / "actor_out" / "package" / "standin_shared.py").read_bytes(), settled=settled)
    status = walk.due()
    code, text = walk.do()
    state = walk.json(registered["dir"], "sequence.json")
    check(section, "the driver says the cycle has stopped, with its reason; `campaign do` closes nothing by itself (exit 3)",
          status.get("due") == "stopped" and "settled" in status.get("what", "") and code == 3 and state["tasks"][0].get("boundary") is None, status=status, code=code)
    code, text = walk.run("close")
    state = walk.json(registered["dir"], "sequence.json")
    check(section, "`campaign close` closes the cycle and puts the boundary after the task: the library stands at L0, L1 and the frontier is copied",
          code == 0 and state["tasks"][0].get("boundary") is not None and state["library"] == ["L0", "L1"] and state.get("next") is None, code=code, text=text[-500:])
    code, text = walk.run("close")
    check(section, "a second `campaign close` closes nothing", code == 3 and "nothing is closed" in text, code=code, text=text[-300:])

    # ------------------------------------------------------------------ 7. the hand-off into a second task
    section = "7. the hand-off into a second task"
    took = walk.session(section, "choice", "next_task")
    state = walk.json(registered["dir"], "sequence.json")
    coming = state.get("next") or {}
    check(section, "the next task is the one the choosing session named, and the sequence's own state says a session chose it", coming.get("task_id") is not None and coming.get("task_id") != manifest["task_id"] and "draw" not in str(coming.get("chosen_by")), coming=coming)
    second = sequence.task_name(coming["task_id"])
    code, text = walk.do()
    check(section, f"`campaign do` writes the host's sheet of the second task ({second}) from the benchmark's own environment", code == 0 and (walk.host / registered["dir"] / "sheets" / f"{second}.host.json").is_file(), code=code, text=text[-400:])
    walk.looks(section, 5)
    code, text = walk.do()
    state = walk.json(registered["dir"], "sequence.json")
    cycle = walk.json(state["tasks"][1]["registration"])
    check(section, "the cycle of the second task is registered with the released library: it starts with L1, and with the first task's part and development runs as its history",
          code == 0 and cycle["start"]["published"] == "L1" and state["tasks"][1]["library_before"] == "L1" and first in cycle["tasks"] and len(cycle.get("history") or {}) >= 1, start=cycle.get("start"), text=text[-400:])
    before = walk.due()
    code, text = walk.do()
    pending = walk.due().get("pending") or {}
    check(section, "`campaign do` prepares the session of the second task's fresh Actor", (before.get("the_driver_says") or {}).get("trigger") == "new_task" and code == 0 and pending.get("role") == "actor", code=code, text=text[-500:])
    work = workspace_of(walk, pending["session"])
    given = sorted(work.rglob("standin_shared.py"))
    scope = (work / "library_scope.md").read_text(encoding="utf-8") if (work / "library_scope.md").is_file() else ""
    check(section, "its workspace holds the function's file byte for byte as released", len(given) == 1 and given[0].read_bytes() == released.read_bytes(), given=[str(path.relative_to(work)) for path in given])
    check(section, "the host's record of scope names both entries with what is on record of them: compatible by the check of names, behaviour unverified",
          "standin_steady" in scope and "standin_count" in scope and "behaviour unverified" in scope and "since L1" in scope, scope=scope[-600:])
    choice = json.loads((walk.host / "dev" / took["session"] / "actor_out" / "next_task.json").read_text(encoding="utf-8"))
    leaked = [str(path.relative_to(work)) for path in work.rglob("*") if path.is_file() and path.suffix in (".md", ".json", ".py", ".txt") and choice["reason"] in path.read_text(encoding="utf-8", errors="ignore")]
    check(section, "the workspace holds nothing of the choosing session's reason, and no file of the host's side of a run", not leaked and not host_files_in(work), leaked=leaked, files=host_files_in(work))

    # ------------------------------------------------------------------ 8. independence
    section = "8. what the walk touched"
    ledger = [json.loads(line) for line in (home / "ledger.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    check(section, "the stand-ins made no entry on the ledger: no session, no reset, no token", len(ledger) == entries_after_authorize and not any(entry["entry"] in ("session_start", "development_reset") for entry in ledger), entries=len(ledger))
    stood = {kind: len(walk.stood_in(kind)) for kind in ("look", "episode", "session")}
    marked = [name for name in (item["name"] for item in walk.stood_in("episode") + walk.stood_in("look")) if "stand_in_for_a_simulator_run" not in walk.json(name, "summary.json")]
    unmarked = [item["session"] for item in walk.stood_in("session") if walk.json("dev", item["session"], "session.json").get("stand_in_for_a_model_session") is not True]
    check(section, f"every record a stand-in left says that it is one ({stood['look']} looks, {stood['episode']} runs, {stood['session']} sessions)", not marked and not unmarked, runs=marked, sessions=unmarked)
    copied = {walk.host / item["name"] for item in walk.stood_in("episode") + walk.stood_in("look")} | {walk.root / "public" / item["name"] for item in walk.stood_in("episode") + walk.stood_in("look")}
    forbidden = [str(Path(path).expanduser()) for path in options.must_not_contain]
    hits: dict[str, list[str]] = {}
    read = 0
    for path in sorted(home.rglob("*")):
        if not path.is_file() or path.is_symlink() or any(parent in copied for parent in path.parents) or "exports" in path.relative_to(home).parts or path.stat().st_size > 20_000_000:
            continue
        if any(part in ("evidence", "trajectories", "records", "history", "tasks", "current") for part in path.relative_to(home).parts) and "workspaces" in path.relative_to(home).parts:
            continue        # a role's copy of a recorded run of the fixture, or of a recorded program
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        read += 1
        found = [name for name in forbidden if name in text]
        if found:
            hits[str(path.relative_to(home))] = found
    check(section, f"nothing the walk wrote names one of the {len(forbidden)} places it was told to stay clear of ({read} text files read; the fixture's own recorded files are left out)", not hits, hits=dict(list(hits.items())[:6]))
    return finish(scratch, started, walk)


def finish(scratch: Path, started: float, walk: Walk) -> int:
    failed = [item for item in CHECKS if not item["ok"]]
    stood = {kind: len(walk.stood_in(kind)) for kind in ("look", "episode", "session")}
    told = {"result": "PASS" if not failed else "FAIL", "checks": len(CHECKS), "failed": len(failed), "commands_of_the_entry_point": walk.steps, "stand_ins": stood, "seconds": round(time.time() - started, 1), "scratch": str(scratch), "failures": failed}
    (scratch / "accept-loop.json").write_text(json.dumps({**told, "all": CHECKS}, indent=1, default=str), encoding="utf-8")
    print(f"accept-loop: {told['result']}: {told['checks']} checks, {told['failed']} failed; {walk.steps} commands of the entry point; stand-ins: {stood['session']} sessions, {stood['episode']} runs, {stood['look']} looks; "
          f"{told['seconds']} s; no model, no service, no GPU")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
