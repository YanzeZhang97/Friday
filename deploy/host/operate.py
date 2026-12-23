"""The operator's steps of a campaign's learning loop, one at a time. Host side, CPU.

    deploy/friday campaign status              where the sequence and the task that runs stand, and what is due
    deploy/friday campaign do                  take the step that is due, when it is a CPU step of the host
    deploy/friday campaign close               close the cycle that has stopped and put the boundary after its task
    deploy/friday campaign looks [--launch]    the looks that are due             (GPU: resets and renderings)
    deploy/friday campaign runs [--launch]     the batch of runs that is due      (GPU and the three services)
    deploy/friday campaign session [--launch]  the session of a role that is prepared   (the model client)
    deploy/friday campaign seq STEP ...        one step of friday_agent.sequence
    deploy/friday campaign step STEP ...       one step of friday_agent.cycle_host on the task that runs
    deploy/friday campaign scene START FILE    a relative scene request through the simulator's adapter

What is due is decided by the framework, never here: the state of the sequence (friday_agent.sequence) and the next step of the
cycle of the task that runs (friday_agent.cycle_host `next_step`). This file holds the operator's part that round 40 was driven
with by hand at UIC: which step of the host answers which next step, in which order a session is prepared, started and taken,
and what stands between two tasks. Every step of the host is a process of its own with the framework's own command line.

`do` starts no model session, no run of the simulator and no rendering. When one of those is due it says so and stops; the
operator starts it with `looks`, `runs` or `session`, each of which does nothing without `--launch`. `do` closes no cycle either:
when the driver says `stop` it tells the reason, and `close` is the operator's step. Nothing here loops: one call, one step.

A campaign of its own (framework 0.48.0): `status` tells the campaign's limits, what its ledger holds and whether it is closed. The
boundary after the last task closes the campaign (friday_agent.sequence): after it nothing is due, no task is chosen, and the ledger
starts nothing. A limit that is reached is told by the ledger's refusal of the launch it refuses; nothing here closes a task for it.

Stand-ins. With FRIDAY_STANDIN=<file.py> in the environment, the three launches are made by that file in the place of the
simulator, the services and the model (deploy/checks/standin.py, the CPU acceptance). Every record a stand-in leaves says that it
is one. Without the variable there is no stand-in anywhere in this file.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import places as P

PENDING = P.HOME / "operator.json"
# Which step of the host prepares and which takes the session the driver calls, by role and trigger; and the kind the registration
# estimates it under (`estimates_tokens`), which also names its allowance.
PREPARE = {("actor", "new_task"): ("new_task_prepare", "new_task_take", "actor_new_task"),
           ("actor", "adaptation_to_a_candidate"): ("actor_prepare", "actor_take", "actor_adaptation"),
           ("actor", None): ("actor_prepare", "actor_take", "actor"),
           ("proposer", None): ("proposer_prepare", "proposal_take", "proposer"),
           ("curator", "verification_results"): ("curator_prepare", "curation_take", "curator_return"),
           ("curator", None): ("curator_prepare", "curation_take", "curator")}
# The steps of the host that answer a next step of the driver which is no session, no batch of runs and no look.
# `advance` is the host's own book-keeping of a step that needs no session and no run (friday_agent.cycle_curation): an adaptation that
# is not made, a check that stays unresolved, results that are not returned. (Until 0.48.0 this table answered `adaptation_not_made`
# with `checks_plan`, which the framework refuses there; the CPU walk of a Curator's active verification found it.)
PLAIN = {"settle": "settle", "retest": "retest_plan", "recheck": "recheck_plan", "evaluator_runs": "checks_plan",
         "adaptation_not_made": "advance", "check_unresolved": "advance", "results_not_returned": "advance"}


# ----------------------------------------------------------------------------------------- the framework's own command line
def drive(module: str, registration: Path, step: str, *arguments: str, quiet: bool = False) -> tuple[int, Any]:
    """One step of the host: `python -m friday_agent.<module> --registration ... STEP ARGUMENT...`, in a process of its own."""
    command = [sys.executable, "-B", "-m", f"friday_agent.{module}", "--registration", str(registration), "--run-root", str(P.ROOT), "--config-dir", str(P.CONFIG), "--ledger", str(P.LEDGER),
               "--tools", str(P.TOOLS), "--world", str(P.WORLD), step, *[str(argument) for argument in arguments]]
    done = subprocess.run(command, capture_output=True, text=True)
    text = done.stdout
    if not text.startswith("{") and "\n{" in text:
        text = text[text.index("\n{") + 1:]        # a line the benchmark printed before the step's answer
    try:
        told = json.loads(text)
    except ValueError:
        told = {"_printed": done.stdout[-3000:]}     # the driver prints at most 6000 characters of a step's answer
    log = P.LOGS / "steps"
    log.mkdir(parents=True, exist_ok=True)
    number = len(list(log.iterdir())) + 1
    (log / f"{number:04d}-{module}-{step}.out").write_text(json.dumps({"at": time.strftime("%F %T %Z"), "command": command[3:], "exit": done.returncode}) + "\n" + done.stdout + ("\n--- stderr\n" + done.stderr[-6000:] if done.stderr.strip() else ""), encoding="utf-8")
    if done.returncode not in (0, 2):
        raise SystemExit(f"the host's step `{step} {' '.join(str(argument) for argument in arguments)}` failed (exit {done.returncode}); see {log / f'{number:04d}-{module}-{step}.out'}\n{done.stderr[-2500:]}")
    if not quiet:
        print(f"[{module} {step}{' ' + ' '.join(str(a) for a in arguments) if arguments else ''}] exit {done.returncode}" + (f": REFUSED: {told.get('refused')}" if isinstance(told, dict) and told.get("refused") else ""))
    return done.returncode, told


def seq(step: str, *arguments: str, quiet: bool = False) -> tuple[int, Any]:
    return drive("sequence", P.registration(), step, *arguments, quiet=quiet)


def sequence_state() -> dict[str, Any] | None:
    registered = json.loads(P.registration().read_text(encoding="utf-8"))
    path = P.HOST / registered["dir"] / "sequence.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def current_task(state: dict[str, Any]) -> dict[str, Any] | None:
    return state["tasks"][-1] if state["tasks"] else None


def cycle_registration(task: dict[str, Any]) -> Path:
    return P.HOST / task["registration"]


def step(task: dict[str, Any], name: str, *arguments: str, quiet: bool = False) -> tuple[int, Any]:
    return drive("cycle_host", cycle_registration(task), name, *arguments, quiet=quiet)


def cycle_state(task: dict[str, Any]) -> dict[str, Any] | None:
    path = P.HOST / task["cycle_dir"] / "state.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


# ----------------------------------------------------------------------------------------- what the operator has started
def pending() -> dict[str, Any] | None:
    return json.loads(PENDING.read_text(encoding="utf-8")) if PENDING.is_file() else None


def set_pending(told: dict[str, Any] | None) -> None:
    if told is None:
        PENDING.unlink(missing_ok=True)
    else:
        PENDING.write_text(json.dumps(told, indent=1), encoding="utf-8")


def next_session() -> str:
    """The name of the next session: four digits, one more than the last one of this run root."""
    found = [int(path.name) for path in (P.HOST / "dev").iterdir() if path.is_dir() and path.name.isdigit()] if (P.HOST / "dev").is_dir() else []
    return f"{max(found, default=0) + 1:04d}"


def session_ended(session: str) -> bool:
    return (P.HOST / "dev" / session / "session.json").is_file()


def run_on_record(name: str, evaluation: str | None) -> bool:
    return (P.HOST / name / "summary.json").is_file() and (evaluation is None or (P.HOST / name / evaluation).is_file())


def look_on_record(name: str) -> bool:
    return (P.HOST / name / "summary.json").is_file() and (P.PUBLIC / name / "record.jsonl").is_file()


def standin():
    named = os.environ.get("FRIDAY_STANDIN")
    if not named:
        return None
    spec = importlib.util.spec_from_file_location("friday_standin", named)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def entry(*arguments: str) -> list[str]:
    """A command of the entry point on this campaign (the launches are started through it, with its environment)."""
    return [str(P.DEPLOY / "friday"), "campaign", *arguments]


def entry_env() -> dict[str, str]:
    """The environment of a launch through the entry point: the settings in force here, and nothing else of this process."""
    env = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"]}
    env.update({name: value for name, value in os.environ.items() if name.startswith("FRIDAY_") and name not in ("FRIDAY_DEPLOY_DIR", "FRIDAY_CONFIG_FILE", "FRIDAY_STANDIN", "FRIDAY_STANDIN_FIXTURE")})
    if os.environ.get("FRIDAY_CONFIG_FILE"):
        env["FRIDAY_CONFIG"] = os.environ["FRIDAY_CONFIG_FILE"]
    return env


# ----------------------------------------------------------------------------------------- what is due
def due() -> dict[str, Any]:
    """What is due now, read from the records: the framework's state and next step, and what the operator started and has not taken."""
    if not P.registration().is_file():
        return {"due": "register", "what": "the sequence is not registered: `campaign authorize`, `campaign register library`, `campaign register write`"}
    state = sequence_state()
    if state is None:
        return {"due": "host", "do": "open", "what": "open the sequence: the pool, the registered dimensions of a comparison, the draw of the first task"}
    waiting = pending()
    if waiting is not None:
        return {"due": waiting["kind"], "pending": waiting, "what": waiting["what"]}
    registered = json.loads(P.registration().read_text(encoding="utf-8"))
    task = current_task(state)
    coming = state.get("next")
    if coming is not None:
        from friday_agent import sequence

        name = sequence.task_name(coming["task_id"])
        sheet = P.HOST / registered["dir"] / "sheets" / f"{name}.host.json"
        if not sheet.is_file():
            return {"due": "host", "do": "sheet", "task_id": coming["task_id"], "task": name, "what": f"write the host's sheet of {name} and register its development cases (CPU)"}
        looks = [start["look"] for start in json.loads(sheet.read_text(encoding="utf-8"))["starts"].values()]
        missing = [look for look in looks if not look_on_record(look)]
        if missing:
            return {"due": "looks", "task": name, "looks": missing, "what": f"the looks at the development starts of {name} are not on record: `campaign looks --launch` (a reset and a rendering each, on the GPU)"}
        return {"due": "host", "do": "register_task", "task": name, "what": f"register the cycle of {name} and open it"}
    if task is None:
        return {"due": "stop", "what": "the sequence holds no task and none is next: read `campaign seq status`"}
    opened = cycle_state(task)
    if opened is None:
        return {"due": "host", "do": "open_cycle", "task": task["name"], "what": f"open the cycle of {task['name']}"}
    if task.get("boundary") is None:
        _, told = step(task, "next_step", quiet=True)
        if told.get("step") != "stop":
            return {"due": "cycle", "task": task["name"], "next": told, "what": f"the cycle of {task['name']}: {told.get('step')}" + (f" ({told.get('role')}, {told.get('trigger')})" if told.get("step") == "session" else "")}
        # A stop is the driver's word that nothing further is due in this cycle, with its reason. Some reasons end a task (the Curator's
        # decision is settled; no runnable submission); others want the operator first (the host refused a step; a candidate awaits the
        # user's approval; no session is left or affordable). Which it is, is read by the operator: `do` closes nothing by itself.
        return {"due": "stopped", "task": task["name"], "why": told.get("why"), "next": told,
                "what": f"the cycle of {task['name']} has stopped: {'; '.join(told.get('why') or ())[:400]}. Read the reason. `campaign close` closes the cycle and puts the boundary after the task; nothing else does."}
    if len(state["tasks"]) >= int(registered.get("tasks", 3)) or state.get("closed"):
        closed = state.get("closed")
        return {"due": "done", "what": f"the sequence has its {len(state['tasks'])} tasks, each with its boundary: nothing is due"
                + ("" if not closed else f"; the campaign is closed ({closed['outcomes']['resolved']} resolved, {closed['outcomes']['unresolved']} unresolved), no task is chosen after it and the ledger starts nothing more")}
    return {"due": "host", "do": "choice", "what": "the boundary is on record and no task is next: prepare the session that chooses the next task"}


# ----------------------------------------------------------------------------------------- the CPU steps
def prepare_session(task: dict[str, Any], told: dict[str, Any]) -> int:
    role, trigger = told["role"], told.get("trigger")
    prepare, take, kind = PREPARE.get((role, trigger)) or PREPARE[(role, None)]
    if told.get("corrects"):
        kind = "correction" if "correction" in json.loads(cycle_registration(task).read_text(encoding="utf-8"))["estimates_tokens"] else kind
    session = next_session()
    code, answer = step(task, prepare, session, *([told["corrects"]] if told.get("corrects") else []))
    if code != 0:
        print(json.dumps(answer, indent=1)[:3000])
        return code
    registered = json.loads(cycle_registration(task).read_text(encoding="utf-8"))
    plan = registered["plans"].get(answer.get("task") or "") if isinstance(answer, dict) else None
    set_pending({"kind": "session", "task": task["name"], "role": role, "trigger": trigger, "session": session, "take": take, "estimate_kind": kind, "plan": plan or registered["learning_task"]["plan"],
                 "what": f"the session {session} of the {role} ({trigger}) is prepared: `campaign session --launch` starts it (the model client); `campaign do` takes its hand-over once it has ended"})
    print(json.dumps({"prepared": session, "role": role, "trigger": trigger, "corrects": told.get("corrects"), "workspace": answer.get("workspace") if isinstance(answer, dict) else None}, indent=1, default=str))
    return 0


def take_session(waiting: dict[str, Any]) -> int:
    session = waiting["session"]
    if not session_ended(session):
        print(f"the session {session} of the {waiting['role']} has not ended (no session.json): `campaign session --launch` starts it; nothing is taken")
        return 3
    if waiting["role"] == "choice":
        code, answer = seq("choice_take", session)
    else:
        state = sequence_state()
        code, answer = step(current_task(state), waiting["take"], session)
    if code == 0:      # a step the host refused to take (the guard of its own logic, for one) leaves what is pending as it is
        set_pending(None)
    print(json.dumps(answer, indent=1, default=str)[:3000])
    return code


def take_runs(waiting: dict[str, Any]) -> int:
    missing = [name for name in waiting["runs"] if not run_on_record(name, waiting.get("evaluation"))]
    if missing:
        print(f"runs of the batch {waiting['batch']} are not on record with their evaluation: {', '.join(missing)}: `campaign runs --launch`; nothing is taken")
        return 3
    code, answer = step(current_task(sequence_state()), "runs_take")
    if code == 0:      # a step the host refused to take (the guard of its own logic, for one) leaves what is pending as it is
        set_pending(None)
    print(json.dumps(answer, indent=1, default=str)[:3000])
    return code


def take_looks(waiting: dict[str, Any]) -> int:
    missing = [look["name"] for look in waiting["looks"] if not look_on_record(look["name"])]
    if missing:
        print(f"looks are not on record: {', '.join(missing)}: `campaign looks --launch`; nothing is taken")
        return 3
    code, answer = step(current_task(sequence_state()), "pair_looks_take", waiting["pair"], *[f"{look['trial']}:{look['name']}" for look in waiting["looks"]])
    if code == 0:      # a step the host refused to take (the guard of its own logic, for one) leaves what is pending as it is
        set_pending(None)
    print(json.dumps(answer, indent=1, default=str)[:3000])
    return code


def do() -> int:
    told = due()
    print(f"due: {told['what']}")
    kind = told["due"]
    if kind in ("register", "stop", "done", "stopped"):
        return 0 if kind == "done" else 3
    if kind == "session":
        return take_session(told["pending"])
    if kind == "runs":
        return take_runs(told["pending"])
    if kind == "pair_looks":
        return take_looks(told["pending"])
    if kind == "looks":
        return 3
    state = sequence_state()
    if kind == "host":
        what = told["do"]
        if what == "open":
            code, answer = seq("open")
            print(json.dumps(answer, indent=1, default=str)[:2000])
            return code
        if what == "sheet":
            done = subprocess.run([sys.executable, "-B", str(P.DEPLOY / "host" / "sheet.py"), "write", str(told["task_id"])])
            return done.returncode
        if what == "register_task":
            code, answer = seq("cycle_registration")
            print(json.dumps(answer, indent=1, default=str)[:2000])
            if code != 0:
                return code
            code, answer = step(current_task(sequence_state()), "open_cycle")
            print(json.dumps(answer, indent=1, default=str)[:1500])
            return code
        if what == "open_cycle":
            code, answer = step(current_task(state), "open_cycle")
            print(json.dumps(answer, indent=1, default=str)[:1500])
            return code
        if what == "choice":
            session = next_session()
            code, answer = seq("choice_prepare", session)
            # Framework 0.49.0: when one task is left under the counting rule the host takes it by rule, and no session is opened for it.
            if code == 0 and answer.get("session"):
                set_pending({"kind": "session", "role": "choice", "trigger": "next_task", "session": session, "take": "choice_take", "estimate_kind": "choice",
                             "what": f"the session {session} that chooses the next task is prepared: `campaign session --launch` starts it (the model client); `campaign do` takes its hand-over once it has ended"})
            print(json.dumps(answer, indent=1, default=str)[:2000])
            return code
    task = current_task(state)
    coming = told["next"]
    kind = coming["step"]
    if kind == "session":
        return prepare_session(task, coming)
    if kind == "runs":
        batch = f"{task['tag']}-b{len(list((P.HOST / task['cycle_dir'] / 'batches').glob('*.sh'))) + 1 if (P.HOST / task['cycle_dir'] / 'batches').is_dir() else 1}"
        code, answer = step(task, "batch", batch)
        if code == 0:
            evaluation = json.loads(cycle_registration(task).read_text(encoding="utf-8"))["scoring"].get("evaluation_file")
            set_pending({"kind": "runs", "task": task["name"], "batch": batch, "script": answer["script"], "runs": answer["runs"], "evaluation": evaluation,
                         "what": f"the batch {batch} is written ({len(answer['runs'])} runs): `campaign runs --launch` runs it (the GPU and the three services); `campaign do` takes the runs once they are on record"})
        print(json.dumps(answer, indent=1, default=str)[:2000])
        return code
    if kind == "pair_looks":
        looks = [{**look, "name": f"{task['tag']}-{coming['pair']}-look-{look['trial']}"} for look in coming["looks"]]
        set_pending({"kind": "pair_looks", "task": task["name"], "pair": coming["pair"], "looks": looks,
                     "what": f"the looks at the scenes the host made for {coming['pair']} are due ({', '.join(look['name'] for look in looks)}): `campaign looks --launch`; `campaign do` takes them once they are on record"})
        print(json.dumps({"pair": coming["pair"], "looks": looks}, indent=1))
        return 0
    if kind in PLAIN:
        code, answer = step(task, PLAIN[kind])
        print(json.dumps(answer, indent=1, default=str)[:3000])
        return code
    print(json.dumps({"the_driver_says": coming, "what": "no step of this command answers it: the operator reads the driver's reason and takes the step of friday_agent.cycle_host it calls for with `campaign step`"}, indent=1, default=str))
    return 3


def close() -> int:
    """Close the cycle of the task that runs and put the boundary after it: the operator's step, taken once the driver says `stop` and the reason was read."""
    told = due()
    if told["due"] != "stopped":
        print(f"nothing is closed: the cycle of the task that runs has not stopped ({told['what']})")
        return 3
    task = current_task(sequence_state())
    print(f"closing the cycle of {task['name']}, which stopped for: {'; '.join(told.get('why') or ())}")
    if not (cycle_state(task) or {}).get("closed"):
        code, answer = step(task, "close_cycle")
        print(json.dumps(answer, indent=1, default=str)[:1500])
        if code != 0:
            return code
    step(task, "activities")
    code, answer = seq("boundary")
    # The boundary of a campaign of its own also tells the task's outcome and what was used: told whole, so that it can be read back.
    print(json.dumps(answer, indent=1, default=str)[:None if isinstance(answer, dict) and "campaign_closed" in answer else 3000])
    return code


# ----------------------------------------------------------------------------------------- the three launches
def looks(launch: bool) -> int:
    told = due()
    if told["due"] == "looks":
        state, registered = sequence_state(), json.loads(P.registration().read_text(encoding="utf-8"))
        sheet = json.loads((P.HOST / registered["dir"] / "sheets" / f"{told['task']}.host.json").read_text(encoding="utf-8"))
        wanted = [{"name": start["look"], "plan": sheet["plan"], "cases": sheet["cases_label"], "case": case} for case, start in sorted(sheet["starts"].items()) if not look_on_record(start["look"])]
        del state
    elif told["due"] == "pair_looks":
        wanted = [look for look in told["pending"]["looks"] if not look_on_record(look["name"])]
    else:
        print(f"no look is due ({told['what']})")
        return 3
    if not launch:
        print(json.dumps({"looks_due": wanted, "launched": False, "what": "`campaign looks --launch` makes them, one at a time: each is a reset and a rendering on the GPU of the settings; no service is asked"}, indent=1))
        return 0
    made = standin()
    for look in wanted:
        out = P.LOGS / "looks" / f"{look['name']}.out"
        out.parent.mkdir(parents=True, exist_ok=True)
        if made is not None:
            made.look(look)
            print(f"{time.strftime('%T')} look {look['name']}: a stand-in")
            continue
        print(f"{time.strftime('%T')} start {look['name']}", flush=True)
        with open(out, "w", encoding="utf-8") as stream:
            code = subprocess.run(entry("look", look["plan"], look["cases"], look["case"], look["name"], "--launch"), stdout=stream, stderr=subprocess.STDOUT, env=entry_env()).returncode
        print(f"{time.strftime('%T')} end {look['name']} exit {code}", flush=True)
        if code != 0:
            print(f"stopped: see {out}")
            return code
    return 0


def runs(launch: bool, detach: bool) -> int:
    waiting = pending()
    if waiting is None or waiting["kind"] != "runs":
        print(f"no batch of runs is written ({due()['what']})")
        return 3
    if not launch:
        print(json.dumps({"batch": waiting["batch"], "script": waiting["script"], "runs": waiting["runs"], "launched": False,
                          "what": "`campaign runs --launch` runs the script: one episode at a time, each scored on the host side afterwards; the three services must answer (deploy/friday status)"}, indent=1))
        return 0
    made = standin()
    if made is not None:
        task = current_task(sequence_state())
        for item in (cycle_state(task) or {}).get("to_run") or ():
            if not run_on_record(item["name"], None):
                made.episode(task, item)
                print(f"{time.strftime('%T')} run {item['name']}: a stand-in")
        return 0
    out = P.LOGS / "batches" / f"{waiting['batch']}.run.out"
    out.parent.mkdir(parents=True, exist_ok=True)
    gpu = os.environ.get("FRIDAY_BATCH_GPU")
    env = {**entry_env(), **({"GPU": gpu} if gpu else {})}
    if detach:
        session = f"friday-{waiting['batch']}"
        prefix = " ".join(f"{key}={json.dumps(value)}" for key, value in env.items() if key not in ("HOME", "PATH"))
        code = subprocess.run(["tmux", "new-session", "-d", "-s", session, f"{prefix} bash {waiting['script']} > {out} 2>&1"]).returncode
        print(f"batch {waiting['batch']} started in tmux session {session} (exit {code}); its log: {out}")
        return code
    with open(out, "w", encoding="utf-8") as stream:
        code = subprocess.run(["bash", waiting["script"]], stdout=stream, stderr=subprocess.STDOUT, env=env).returncode
    print(out.read_text(encoding="utf-8")[-3000:])
    return code


def session(launch: bool) -> int:
    waiting = pending()
    if waiting is None or waiting["kind"] != "session":
        print(f"no session is prepared ({due()['what']})")
        return 3
    name = waiting["session"]
    if session_ended(name):
        print(f"the session {name} has ended: `campaign do` takes its hand-over")
        return 0
    state = sequence_state()
    task = current_task(state)
    if waiting["role"] == "choice":
        registered = json.loads(P.registration().read_text(encoding="utf-8"))
        command = [sys.executable, "-B", "-m", "friday_agent.sequence", "--registration", str(P.registration()), "--run-root", str(P.ROOT), "--config-dir", str(P.CONFIG), "--ledger", str(P.LEDGER),
                   "--tools", str(P.TOOLS), "--world", str(P.WORLD), "choice_run", name]
        shown = {"estimate_tokens": registered["terms"]["estimates_tokens"].get("choice"), "wall_clock_s": registered["terms"]["wall_clock_s"].get("choice"), "account": registered["ledger_account"]}
    else:
        registered = json.loads(cycle_registration(task).read_text(encoding="utf-8"))
        kind = waiting["estimate_kind"]
        if waiting["role"] == "actor":
            _, margin = step(task, "stop_margin", kind, quiet=True)
            shown = {"estimate_tokens": registered["estimates_tokens"][kind], "stop_margin_tokens": int(margin), "wall_clock_s": registered["wall_clock_s"]["actor"], "account": registered["ledger_account"]}
            # A campaign of its own names no account: its sessions are entered on its own ledger, and none is given to the launcher.
            command = entry("dev", "actor", "--session", name, "--plan", waiting["plan"], "--estimate-tokens", str(shown["estimate_tokens"]), "--stop-margin-tokens", str(shown["stop_margin_tokens"]),
                            "--wall-clock-s", str(shown["wall_clock_s"]), *(["--diagnostic", registered["ledger_account"]] if registered["ledger_account"] is not None else []))
        else:
            shown = {"estimate_tokens": registered["estimates_tokens"].get(kind), "wall_clock_s": registered["wall_clock_s"].get(waiting["role"]), "account": registered["ledger_account"]}
            command = [sys.executable, "-B", "-m", "friday_agent.cycle_host", "--registration", str(cycle_registration(task)), "--run-root", str(P.ROOT), "--config-dir", str(P.CONFIG), "--ledger", str(P.LEDGER),
                       "--tools", str(P.TOOLS), "--world", str(P.WORLD), "session_run", waiting["role"], name]
    if not launch:
        print(json.dumps({"session": name, "role": waiting["role"], "trigger": waiting["trigger"], **shown, "launched": False,
                          "what": "`campaign session --launch` starts it: a session of the model, charged to the account of the registration, or on the campaign's own ledger when it names none. "
                                  "Tell the user before a session is started."}, indent=1))
        return 0
    made = standin()
    if made is not None:
        made.session(task, {**waiting, "shown": shown})
        print(f"{time.strftime('%T')} session {name} ({waiting['role']}, {waiting['trigger']}): a stand-in")
        return 0
    out = P.LOGS / "sessions" / f"session-{name}.out"
    out.parent.mkdir(parents=True, exist_ok=True)
    times = out.with_suffix(".times")
    times.write_text(f"{json.dumps(shown)}\nstart {time.strftime('%F %T')}\n", encoding="utf-8")
    with open(out, "w", encoding="utf-8") as stream:
        code = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=entry_env() if waiting["role"] == "actor" else None).returncode
    with open(times, "a", encoding="utf-8") as stream:
        stream.write(f"exit {code}\nend {time.strftime('%F %T')}\n")
    print(f"session {name} ended with exit {code}; its output: {out}")
    return code


# ----------------------------------------------------------------------------------------- a scene request by itself
def scene(start: str, file: str) -> int:
    """A relative scene request through the host's adapter of the simulator (CPU), outside any session: what the host makes of it.

    The request is what a Proposer writes for a trial of the task that runs: `placements`, each a thing, a relation, a reference
    and (but for `on` and `between`) a distance in words; no coordinate. The answer is the framework's own, by the functions a
    proposal is taken with (friday_agent.cycle_five.placement_refusals and realise_relational, with the ladder of distances the
    cycle registered, through friday_agent.learning_cycle.realise and feasibility_refusals): whether the words are a request,
    whether a scene stands from that start, what the simulator was given and what it says of the result, and the digest of the
    state an episode would be started from. The same request from the same start gives the same state. Nothing is registered and
    no file of the cycle is written. What is printed is the host's: the places and the reasons reach no role.

    In a cycle whose Proposer is given the second account of the scene operations (`proposer_harness: 2`, framework 0.52.0) the
    request is of that account's form and is set up by the outline of a thing (friday_agent.cycle_five.realise_placed); the file may
    then be a mapping with `placements` and one `during`, whose shift is checked from the scene as a proposal's would be.
    """
    import hashlib

    import numpy as np

    from friday_agent import cycle_five
    from friday_agent.cycle_host import Cycle, world_from_file

    task = current_task(sequence_state() or {"tasks": []})
    if task is None:
        raise SystemExit("no task of the sequence is registered: a scene is asked for from a start of the task that runs")
    asked = json.loads(Path(file).read_text(encoding="utf-8"))
    placements = asked if isinstance(asked, list) else asked.get("placements", [asked])
    cycle = Cycle(cycle_registration(task), root=P.ROOT, config=P.CONFIG, ledger=P.LEDGER, tools=P.TOOLS, world=world_from_file(P.WORLD))
    operations = cycle.operations()
    by_outline = operations.account == 2
    during = asked.get("during") if isinstance(asked, dict) else None
    realise = cycle_five.realise_placed if by_outline else cycle_five.realise_relational
    static = [text for placement in placements for text in cycle_five.placement_refusals(placement, operations)]
    if during is not None:
        static += cycle_five.during_refusals(during, operations) if operations.during else ["`during` is not a field of a trial here: nothing changes during an episode"]
    if start not in operations.starts:
        static.append(f"`{start}` is no development start of the task: one of {list(operations.starts)}")
    if len(placements) > operations.max_operations:
        static.append(f"at most {operations.max_operations} placements in one scene")
    told: dict[str, Any] = {"task": task["name"], "start": start, "placements": placements, "a_request": not static, "refusals_of_form": static}
    if not static:
        import contextlib

        trial = {"name": "scene-check", "start": start, "placements": placements, **({"during": during} if during is not None else {})}
        with contextlib.redirect_stdout(sys.stderr):      # what the benchmark prints while it builds a scene is no part of the answer
            first = cycle.world(cycle.reg())
            realised = realise(first, trial, ladder=cycle.five_terms()["ladder"])
        told["feasible"] = not realised["refusals"]
        told["told_to_a_role"] = realised["refusals"] or "nothing: the scene stands"
        told["host_only"] = {"operations_of_the_simulator": realised["operations"], "placed": realised["placed"], "tried": [{"operations": item["operations"], "refusals": item["refusals"]} for item in realised["tried"]],
                             "facts": realised["facts"]}
        if by_outline and during is not None:
            told["host_only"]["shift_checked"] = realised.get("shift")
            if told["feasible"]:
                told["host_only"]["perturbation"] = cycle_five.during_spec(during, simulator_name=first.simulator_name, note="a scene check of the operator: nothing is registered")
        if told["feasible"]:
            digests = []
            with contextlib.redirect_stdout(sys.stderr):
                for _ in range(2):      # twice, each in an environment of its own: the same request from the same start gives the same state
                    world = cycle.world(cycle.reg())
                    again = realise(world, trial, ladder=cycle.five_terms()["ladder"])
                    digests.append((hashlib.sha256(np.ascontiguousarray(again["state"] if by_outline else world.state()).tobytes()).hexdigest(), again["operations"]))
            told["state_sha256"] = digests[0][0]
            told["made_twice_the_same_state"] = digests[0] == digests[1] and digests[0][1] == realised["operations"]
    print(json.dumps(told, indent=1, default=str))
    return 0 if told.get("feasible") else 2


def status() -> int:
    told = due()
    state = sequence_state() if P.registration().is_file() else None
    brief: dict[str, Any] = {"campaign": str(P.HOME), "due": told["due"], "what": told["what"]}
    if state is not None:
        brief["sequence"] = {"tasks": [{key: task.get(key) for key in ("number", "name", "tag", "library_before", "chosen_by", "part")} | {"boundary": task.get("boundary") is not None} for task in state["tasks"]],
                             "library": state["library"], "next": state.get("next") and {key: state["next"].get(key) for key in ("task_id", "chosen_by")}}
    if told.get("next"):
        brief["the_driver_says"] = told["next"]
    if told.get("pending"):
        brief["pending"] = {key: told["pending"].get(key) for key in ("kind", "session", "role", "trigger", "batch", "runs", "pair")}
    if P.CAMPAIGN_FILE.is_file():
        brief["campaign_of_its_own"] = campaign_told(state)
    print(json.dumps(brief, indent=1, default=str))
    return 0


def campaign_told(state: dict[str, Any] | None) -> dict[str, Any]:
    """A campaign of its own: its limits, what its ledger holds, how many of its tasks have closed and with which outcome, and whether it is closed (CPU; nothing is written)."""
    led = P.own_ledger()
    told = led.campaign_summary()
    closed = [(task.get("boundary") or {}).get("outcome", {}).get("outcome") for task in (state or {}).get("tasks") or () if task.get("boundary")]
    registered = json.loads(P.registration().read_text(encoding="utf-8")) if P.registration().is_file() else {}
    return {"name": led.entries[0]["campaign"], "limits": told["limits"], "authorized": told["authorized"], "started_at": told["started_at"], "window_ends_at": told["ends_at"], "elapsed_s": told["elapsed_s"],
            "tasks": registered.get("tasks"), "tasks_closed": len(closed), "resolved": closed.count("resolved"), "unresolved": closed.count("unresolved"), "closed": told["closed"],
            "usage": told["usage"], "nothing_starts_now_because": told["refused_now"] or list(led.blocked), "no_episode_starts_now_because": list(led.development_reset_refusal())}


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("operate status|do|close|looks|runs|session|seq|step|scene ...")
    command, arguments = sys.argv[1], sys.argv[2:]
    P.record()
    if command == "status":
        return status()
    if command == "do":
        return do()
    if command == "close":
        return close()
    if command == "looks":
        return looks("--launch" in arguments)
    if command == "runs":
        return runs("--launch" in arguments, "--detach" in arguments)
    if command == "session":
        return session("--launch" in arguments)
    if command == "seq":
        code, told = seq(*arguments)
        print(json.dumps(told, indent=1, default=str))
        return code
    if command == "step":
        task = current_task(sequence_state() or {"tasks": []})
        if task is None:
            raise SystemExit("no task of the sequence is registered")
        code, told = step(task, *arguments)
        print(json.dumps(told, indent=1, default=str))
        return code
    if command == "scene":
        if len(arguments) != 2:
            raise SystemExit("scene START PLACEMENT.json")
        return scene(*arguments)
    raise SystemExit(f"operate: no command {command}")


if __name__ == "__main__":
    sys.exit(main())
