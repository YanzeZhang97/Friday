"""Friday 1.0 on this host: its episodes wired to the real processes, its GPU gate on the real markers, its own services.

What a real run needs and :mod:`friday_one.episodes` takes as arguments, made here from the campaign
(:class:`friday_one.config.Campaign`: ``dir``, ``tree``, ``services``, ``tasks``, ``tag``, ``run_root``, ``holds_path``)
and from the facts of the host (:class:`Machine`; operations study ``07-operations.md`` §1, §2.3 and §6):

* :func:`real_episodes`: one process per episode on the frozen tree (``<tree>/src`` on ``PYTHONPATH``), in the cleared
  environment ``deploy/friday run_dev`` gives an episode (LIBERO's configuration, EGL on the chosen card, the services'
  addresses); today's scoring commands in the cleared CPU environment of ``libero_env``; the plan of each task; the gate.
* :func:`real_gate`: :class:`friday_one.episodes.GpuGate` on the markers the other users of the card leave. It reads
  them and never writes them. Policy :func:`policy_1_0` (the coordinator's word for 1.0): the lowest priority; an
  episode starts only when the card has at least 40,000 MiB free, read twice 2 s apart, and no campaign's training or
  evaluation marker says an episode of it waits; one episode at a time. What else it reads (a campaign's driver in an
  episode, an evaluation slot, the zero-shot queue, the lock of the validation rounds) is written with every ask and
  holds nothing under this policy.
* :func:`start_services` / :func:`stop_services`: 1.0's own set (SAM3, PyRoki, the motion service) on ports 8984, 8986
  and 8988 in the tmux sessions ``f1x5-sam3``, ``f1x5-pyroki`` and ``f1x5-curobo``, each started as
  ``deploy/lib/services.sh`` starts it. Refused while one of the ports listens, or while the card would be left with
  less than 40,000 MiB free at rest once the set's about 5,680 MiB are taken. The sessions are named by the campaign's
  tag and the ports are those of its ``services``, so that two campaigns can each have a set (:func:`sessions_of`,
  :func:`ports_of`); no other session or process is ever addressed, and a session is always named ``-t "=name"``.

Nothing here runs at import. Every reading of the host (``nvidia-smi``, ``ss``, ``tmux``) goes through a function that
is an argument, so that the guards are tested on given readings.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shlex
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from friday_one import methods
from friday_one.methods import motion as motion_options
from friday_one.episodes import Episodes, GpuGate, ProcessRunner, Readings, Request, Scorer, disk_free_bytes, disk_reasons, pid_alive, stops_of_sessions

HOME = Path.home()
ASPIRE = HOME / "Documents" / "RoboticAgent" / "ASPIRE-v1"
RUNS = HOME / "friday-runs"
HOST = "127.0.0.1"
PORTS = {"sam3": 8984, "pyroki": 8986, "motion": 8988}
"""The ports of a campaign whose ``services`` name no others (:func:`service_addresses`): those of the first campaign of 1.0."""
SERVICES_STARTED = "services_started"  # events of the campaign's log (:func:`start_services`): what a restart knows its own set by
SERVICES_STOPPED = "services_stopped"
SET_MIB = 5_680
"""What 1.0's resident set takes of the card: SAM3 about 4,460 MiB and the motion service about 1,200 at rest (07 §1.4)."""
NEEDED_MIB = 40_000
"""Free memory the card keeps: the second campaign's margin beside a slot of the main evaluation (07 §1.5, §2.3)."""
CONFIRM_S = 2.0
EVERY_S = 10.0
FIVE_TASKS = ("libero_10/7", "libero_goal/8", "libero_goal/1", "libero_10/4", "libero_goal/4")
"""The tasks of the experiment: no check runs on them before the experiment does."""

class ServicesRefused(Exception):
    """1.0's services were not started (or not stopped): ``reasons`` say why; nothing was started."""

    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = tuple(reasons)


@dataclasses.dataclass(frozen=True)
class Machine:
    """The facts of the host a run of 1.0 uses (07 §6): the shared ASPIRE checkout and its environments, the card, the
    runs directory whose markers the gate reads, and the settings the services are started with."""

    aspire: Path = ASPIRE
    runs: Path = RUNS
    gpu: str = "0"
    host: str = HOST
    hf_home: Path = HOME / ".cache" / "huggingface"
    robot_descriptions_cache: Path | None = None
    start_timeout_s: float = 600.0
    path: str = "/usr/bin:/bin"

    @property
    def python_libero(self) -> Path:
        return self.aspire / ".venv-libero" / "bin" / "python"

    @property
    def python_of(self) -> dict[str, Path]:
        return {"sam3": self.aspire / ".venv-sam3" / "bin" / "python", "pyroki": self.aspire / ".venv-pyroki" / "bin" / "python",
                "motion": self.aspire / ".venv-curobo" / "bin" / "python"}

    @property
    def libero_config(self) -> Path:
        return self.aspire / ".libero"


# ================================================================================ environments
def source_of(campaign: Any) -> Path:
    """The framework's source of the campaign's frozen tree: ``<tree>/src`` (it holds ``friday_agent`` and ``friday_one``)."""
    return Path(campaign.tree) / "src"


def programs_path(campaign: Any) -> list[Path]:
    """What the processes that run a program import from: the campaign's sources; in an evaluation of programs frozen on
    another framework (``evaluation.tree``, whose code hash :func:`friday_one.stage_given.programs_of` holds to the
    checkpoint's) that framework first, and friday_one from the campaign's own as ever. The two lie in one folder of a tree,
    so the framework alone is given by a folder of the campaign that holds nothing but a link to it."""
    tree = (getattr(campaign, "evaluation", None) or {}).get("tree")
    if tree is None:
        return [source_of(campaign)]
    place, target = Path(campaign.dir) / "programs-tree", Path(tree) / "src" / "friday_agent"
    link = place / "friday_agent"
    if not link.is_symlink():
        place.mkdir(exist_ok=True)
        link.symlink_to(target)
    if link.resolve() != target.resolve():
        raise ValueError(f"{link} does not lead to {target}")
    return [place, source_of(campaign)]


def formal_record_of(campaign: Any) -> str:
    """How a formal run's record is written: the campaign's ``formal_record``, ``queued`` (the default: the same rows,
    written behind a queue) or ``full`` (today's writer), for a campaign whose GPU smoke did not show the queued record
    equal to the full one. A registered value, so that the smoke's answer needs no change of code."""
    return str((getattr(campaign, "raw", None) or {}).get("formal_record") or "queued")


def service_urls(campaign: Any) -> dict[str, str | None]:
    """The addresses an episode is given, from the campaign's ``services`` (``sam3``, ``pyroki``, ``motion``; ``grasp`` if it names one)."""
    services = dict(campaign.services)
    missing = [name for name in ("sam3", "pyroki", "motion") if not services.get(name)]
    if missing:
        raise ValueError(f"the campaign names no address of {', '.join(missing)}")
    return {"sam3": services["sam3"], "pyroki": services["pyroki"], "motion": services["motion"], "grasp": services.get("grasp")}


def episode_environment(campaign: Any, machine: Machine) -> dict[str, str]:
    """The cleared environment of one episode's process, as ``deploy/friday run_dev`` makes it (``PYTHONPATH`` is the runner's)."""
    urls = service_urls(campaign)
    told = {
        "HOME": str(HOME),
        "PATH": machine.path,
        "LIBERO_CONFIG_PATH": str(machine.libero_config),
        "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1",
        "MUJOCO_GL": "egl",
        "PYOPENGL_PLATFORM": "egl",
        "EGL_PLATFORM": "device",
        "CUDA_VISIBLE_DEVICES": machine.gpu,
        "MUJOCO_EGL_DEVICE_ID": machine.gpu,
        "CAP_HARNESS_SAM3_URL": str(urls["sam3"]),
        "FRIDAY_MOTION_URL": str(urls["motion"]),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if urls["grasp"]:
        told["FRIDAY_GRASP_URL"] = str(urls["grasp"])
    return told


def cpu_environment(machine: Machine) -> dict[str, str]:
    """The cleared environment of a CPU process of the episode's environment (``libero_env``: scoring, the scene world)."""
    return {"HOME": str(HOME), "PATH": machine.path, "CUDA_VISIBLE_DEVICES": "", "LIBERO_CONFIG_PATH": str(machine.libero_config), "MUJOCO_GL": "egl",
            "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}


# ================================================================================ the plan of a task
def plan_names() -> dict[str, str]:
    """The plan of ``libero_episode.plans()`` of every task, by ``<suite>/<number>``: the task's look-only plan."""
    from friday_agent.libero_episode import plans

    found: dict[str, list[str]] = {}
    for name, plan in plans().items():
        if plan.purpose == "development_collection" and Path(plan.program).name == "look_only.py" and plan.constructed_from is None and plan.scene_variant is None:
            found.setdefault(f"{plan.suite}/{plan.task_id}", []).append(name)
    return {task: names[0] for task, names in found.items() if len(names) == 1}


def plan_of_task(task: str, *, names: Mapping[str, str] | None = None) -> str:
    """The plan of one task (``libero_10/7`` → its look-only plan); ``KeyError`` for a task with no plan or with two."""
    known = plan_names() if names is None else names
    if task not in known:
        raise KeyError(f"no single look-only plan is registered for {task}")
    return known[task]


def placed_file(campaign: Any, task: str) -> Path:
    """Where the registered placed thing of ``task`` is kept for its scoring (``--placed``): ``<dir>/placed/<suite>__<number>.json``."""
    suite, number = task.split("/")
    return Path(campaign.dir) / "placed" / f"{suite}__{number}.json"


# ================================================================================ the gate
def gate_places(runs: Path = RUNS) -> dict[str, dict[str, Path]]:
    """Where the other users of the card say what they do (07 §2.1, §2.3): read by the gate, never written."""
    return {
        "campaigns": {"friday90": runs / "friday90", "friday90-second": runs / "friday90-second", "friday90-third": runs / "friday90-third"},
        "evaluations": {"friday90": runs / "friday90", "friday90-second": runs / "friday90-second"},
        "queues": {"zeroshot-holds": runs / "zeroshot" / "gpu" / "holds", "zeroshot-requests": runs / "zeroshot" / "gpu" / "requests"},
        "locks": {"x0596": runs / "gcp-checks" / "2026-12-20-framework-0.59.6" / "tools" / "verify" / "state" / "gate.lock"},
    }


def policy_1_0(readings: Readings, *, needed_mib: int = NEEDED_MIB) -> list[str]:
    """Why an episode of 1.0 waits now (empty: it may start): an episode of a campaign waits at its gate, the card has
    less than ``needed_mib`` free or cannot be read, the filesystem the runs are recorded on has less free space than
    the campaign's floor (``disk_below:<GB>``) or cannot be read, or the operator's hold file is there. Below the floor
    an episode waits: it is not refused, so no role is told of it and no stage ends for it, and 1.0 stops writing
    before the campaigns beside it reach their own floors (500 and 800 GB; 1.0's default is 1,000)."""
    why = [f"waits_at_its_gate:{name}" for name in readings.waiting]
    if readings.free_mib is None:
        why.append("gpu_not_readable")
    elif readings.free_mib < needed_mib:
        why.append(f"free_below:{needed_mib}")
    why += disk_reasons(readings)
    if readings.operator_hold:
        why.append("operator_hold")
    return why


def real_gate(campaign: Any, machine: Machine, *, free_mib: Callable[[], int | None] | None = None, disk_free: Callable[[Path], int] = disk_free_bytes,
              **options: Any) -> GpuGate:
    """The gate of 1.0 on this host: the markers of :func:`gate_places`, policy :func:`policy_1_0`, asks in ``<dir>/holds.jsonl``,
    the operator's hold file ``<dir>/HOLD``, and the free space of the run root's filesystem against the campaign's
    ``disk.floor_gb`` (``disk_free``: one ``statvfs`` at each reading)."""
    places = gate_places(machine.runs)
    return GpuGate(
        Path(campaign.holds_path),
        campaigns=places["campaigns"],
        evaluations=places["evaluations"],
        queues=places["queues"],
        locks=places["locks"],
        hold_file=Path(campaign.dir) / "HOLD",
        needed_mib=NEEDED_MIB,
        every_s=options.pop("every_s", EVERY_S),
        confirm_s=options.pop("confirm_s", CONFIRM_S),
        policy=policy_1_0,
        free_mib=free_mib if free_mib is not None else (lambda: gpu_free_mib(machine.gpu)),
        disk=Path(campaign.run_root),
        disk_floor_gb=campaign.disk_floor_gb,
        disk_free=disk_free,
        **options,
    )


# ================================================================================ the episodes
def real_episodes(
    campaign: Any,
    *,
    sessions_ledger: Any,
    episodes_ledger: Any,
    events: Any,
    ledger_campaign_file: Path,
    machine: Machine | None = None,
    gate: GpuGate | None = None,
    reference: Path | None = None,
    placed: Callable[[str], Path] | None = None,
    task_closed: Callable[[str], bool] = lambda task: False,
    popen: Callable[..., Any] = subprocess.Popen,
) -> Episodes:
    """The Host's episodes of ``campaign`` on this host.

    ``episodes_ledger`` is the ledger the episodes are entered on (a file apart from ``sessions_ledger``'s; both of the
    campaign's own configuration, ``ledger_campaign_file``, which the process of an episode opens its ledger with).
    What stops the campaign is read from ``sessions_ledger`` before every episode (an open session is no stop), and a
    ``stop_requested`` of ``events`` (:class:`friday_one.events.EventLog`) stops the next one too (None: a campaign without sessions); the name of each run
    is appended to ``events`` as ``run_named`` before its process starts. ``reference``: the evaluator's reference in the
    run root (``host_only/handling_reference.v4.json``); ``placed``: the file of what a task places (:func:`placed_file`).
    The process of an episode appends to the episodes' ledger file: an object read before it is not told of its entries.
    """
    machine = Machine() if machine is None else machine
    source = source_of(campaign)
    if not (source / "friday_agent" / "libero_episode.py").is_file() or not (source / "friday_one" / "episodes.py").is_file():
        raise ValueError(f"{campaign.tree} is not a tree of the framework with Friday 1.0 (no src/friday_agent and src/friday_one)")
    if sessions_ledger is not None and Path(episodes_ledger.path).resolve() == Path(sessions_ledger.path).resolve():
        raise ValueError("the episodes are entered on a ledger file of their own (B §2.6): one file blocks an episode while a session is open")
    run_root = Path(campaign.run_root)
    names = plan_names()
    runner = ProcessRunner(
        python=machine.python_libero,
        pythonpath=programs_path(campaign),
        environment=episode_environment(campaign, machine),
        run_root=run_root,
        config_dir=Path(campaign.dir) / "config",
        campaign_file=Path(ledger_campaign_file),
        ledger_file=Path(episodes_ledger.path),
        services=service_urls(campaign),
        work=Path(campaign.dir) / "episodes" / "requests",
        depth_as_integers=methods.value(campaign, "infra.depth_archive") == "integers",
        motion_checks=motion_options.checks_of(campaign),
        popen=popen,
    )
    from friday_agent import evaluation_versions
    from friday_one import config as campaign_config

    registered = getattr(campaign, "evaluation_version", None)
    if type(registered) is not int or registered not in evaluation_versions.TABLE:  # no campaign is judged by another version than the one it registers
        raise ValueError(f"this campaign registers evaluation version {registered!r}; the Host can judge a campaign by {evaluation_versions.told()} and judges none by another version than its own")
    judged = evaluation_versions.TABLE[registered]
    if judged.version != evaluation_versions.BASE and evaluation_versions.references_that_differ(judged.version, run_root / "host_only"):
        raise ValueError(f"evaluation version {judged.version} cannot judge this campaign: " + "; ".join(evaluation_versions.references_that_differ(judged.version, run_root / "host_only")))
    scorer = Scorer(
        python=machine.python_libero,
        pythonpath=[source],
        environment=cpu_environment(machine),
        reference=reference if reference is not None else run_root / "host_only" / "handling_reference.v4.json",
        placed=placed if placed is not None else (lambda task: placed_file(campaign, task)),
        evaluation_version=judged.version,
        shapes=run_root / "host_only" / evaluation_versions.SHAPES_FILE if evaluation_versions.SHAPES_FILE in judged.references else None,
        campaign_file=Path(campaign.dir) / campaign_config.FILE,
    )

    def stops() -> tuple[str, ...]:
        told = () if sessions_ledger is None else stops_of_sessions(sessions_ledger)
        if getattr(events.state(), "stop_requested", None):
            told += ("stop_requested",)
        return told

    def named(request: Request) -> None:
        events.append("run_named", run=request.name, purpose=request.purpose, episode=request.kind, record=request.record)

    prefix = re.sub(r"[^a-z0-9]", "", str(getattr(campaign, "tag", "") or "")) or "f1"
    return Episodes(
        run_root=run_root,
        host=Path(campaign.dir) / "episodes",
        runner=runner,
        plan_of_task=lambda task: plan_of_task(task, names=names),
        gate=gate if gate is not None else real_gate(campaign, machine),
        scorer=scorer,
        formal_record=formal_record_of(campaign),
        episode_parallelism=1,
        prefix=prefix,
        stops=stops,
        task_closed=task_closed,
        on_named=named,
    )


# ================================================================================ the services
def listening_ports(run: Callable[..., Any] = subprocess.run) -> set[int]:
    """The TCP ports that listen on this host now, as ``ss -ltnH`` tells them."""
    told = run(["ss", "-ltnH"], capture_output=True, text=True, timeout=30, check=False)
    if told.returncode != 0:
        raise ServicesRefused([f"ss could not be read (exit {told.returncode})"])
    found = set()
    for line in told.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 4:
            port = fields[3].rsplit(":", 1)[-1]
            if port.isdigit():
                found.add(int(port))
    return found


def parse_free_mib(text: str) -> int | None:
    """The free memory ``nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits`` tells of one card; None if it tells none."""
    try:
        return int(float(text.strip().splitlines()[0]))
    except (ValueError, IndexError):
        return None


def gpu_free_mib(gpu: str = "0", run: Callable[..., Any] = subprocess.run) -> int | None:
    """The free memory of card ``gpu`` now, in MiB, as ``nvidia-smi`` tells it; None when it cannot be read."""
    try:
        told = run(["nvidia-smi", "-i", gpu, "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_free_mib(told.stdout) if told.returncode == 0 else None


def sessions_of(campaign: Any) -> dict[str, str]:
    """The tmux sessions of a campaign's own set: named by its tag, so that two campaigns can each have a set and neither
    ever starts, finds or stops the other's."""
    return {"sam3": f"{campaign.tag}-sam3", "pyroki": f"{campaign.tag}-pyroki", "motion": f"{campaign.tag}-curobo"}


def ports_of(campaign: Any, machine: Machine) -> dict[str, int]:
    """The ports of a campaign's own set: those of the addresses its ``services`` name, where its episodes ask. ``ValueError``
    for an address that is not a port of this host, or two services at one port."""
    urls, found = service_urls(campaign), {}
    for name in ("sam3", "pyroki", "motion"):
        told = urlsplit(str(urls[name]))
        if told.hostname != machine.host or told.port is None:
            raise ValueError(f"the campaign's address of {name} is not a port of this host ({urls[name]}): its set cannot be started there")
        found[name] = told.port
    if len(set(found.values())) != len(found):
        raise ValueError(f"two services of the campaign are at one port: {found}")
    return found


def left_by_a_dead_host(campaign: Any, log: Any, *, sessions: Callable[[], set[str]], alive: Callable[[int], bool] = pid_alive) -> list[str]:
    """The services of this campaign that a Host which is gone left running: the campaign's log says a process started them
    and not that they were stopped, that process is not alive, and their sessions are there. While it is alive (a second
    ``run`` started by mistake) the set is in use and refuses the start as before; a session of the same name that the log
    knows nothing of is not the campaign's to stop."""
    told = [event for event in log.read() if event.get("kind") in (SERVICES_STARTED, SERVICES_STOPPED)]
    if not told or told[-1]["kind"] == SERVICES_STOPPED or type(told[-1].get("pid")) is not int or alive(told[-1]["pid"]):
        return []
    there, own = sessions(), sessions_of(campaign)
    return [name for name in told[-1].get("services") or () if own.get(name) in there]


def tmux_sessions(run: Callable[..., Any] = subprocess.run) -> set[str]:
    """The names of the tmux sessions of this user's server now (none when no server runs)."""
    told = run(["tmux", "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True, timeout=30, check=False)
    return set(told.stdout.split()) if told.returncode == 0 else set()


def free_twice(free_mib: Callable[[], int | None], *, gap_s: float = CONFIRM_S, sleep: Callable[[float], None] = time.sleep) -> int | None:
    """The smaller of two readings of the card's free memory ``gap_s`` apart; None when one cannot be read."""
    first = free_mib()
    sleep(gap_s)
    second = free_mib()
    return None if first is None or second is None else min(first, second)


@dataclasses.dataclass(frozen=True)
class Service:
    name: str
    session: str
    port: int
    cwd: Path
    command: tuple[str, ...]
    log: Path
    gpu: str | None


def service_set(campaign: Any, machine: Machine) -> dict[str, Service]:
    """The campaign's three services, each as ``deploy/lib/services.sh`` starts it, with its own ports, sessions and logs."""
    ports, sessions = ports_of(campaign, machine), sessions_of(campaign)
    state = Path(campaign.dir) / "services"
    logs = state / "logs"
    python = machine.python_of
    sam3 = ("env", "-i", f"HOME={HOME}", f"USER={os.environ.get('USER') or Path(HOME).name}", "PATH=/usr/local/bin:/usr/bin:/bin", "PYTHONPATH=",
            f"CUDA_VISIBLE_DEVICES={machine.gpu}", "HF_HUB_OFFLINE=1", f"HF_HOME={machine.hf_home}", "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1",
            "CAP_HARNESS_SERVICE_CONCURRENCY=1", str(python["sam3"]), "-m", "cap_harness.providers.sam3.service", "--device", "cuda", "--host", machine.host,
            "--port", str(ports["sam3"]))
    pyroki = ["env", "-i", f"HOME={HOME}", "PATH=/usr/bin:/bin", "CUDA_VISIBLE_DEVICES=", "JAX_PLATFORMS=cpu"]
    if machine.robot_descriptions_cache is not None:
        pyroki.append(f"ROBOT_DESCRIPTIONS_CACHE={machine.robot_descriptions_cache}")
    pyroki += [str(python["pyroki"]), "-m", "cap_harness.providers.pyroki.service", "--host", machine.host, "--port", str(ports["pyroki"])]
    motion = ("env", "-i", f"HOME={HOME}", "PATH=/usr/bin:/bin", f"CUDA_VISIBLE_DEVICES={machine.gpu}", "CAP_HARNESS_SERVICE_CONCURRENCY=1",
              f"PYTHONPATH={os.pathsep.join(map(str, programs_path(campaign)))}", str(python["motion"]), "-B", "-m", "friday_agent.motion_service", "--host", machine.host,
              "--port", str(ports["motion"]))
    return {
        "sam3": Service("sam3", sessions["sam3"], ports["sam3"], machine.aspire, sam3, logs / "sam3.log", machine.gpu),
        "pyroki": Service("pyroki", sessions["pyroki"], ports["pyroki"], state, tuple(pyroki), logs / "pyroki.log", None),
        "motion": Service("motion", sessions["motion"], ports["motion"], state, motion, logs / "motion.log", machine.gpu),
    }


def grasp_refusals(campaign: Any, machine: Machine, listening: set[int]) -> list[str]:
    """Why a campaign that is configured with grasp proposals (``services.grasp``; ``infra.grasp_proposals``) does not start: nothing
    listens at the address. The service is the operator's: the Host reads that its port listens, and never starts, stops or asks it.
    A service that falls silent later refuses the episodes asked for meanwhile, uncharged (``provider_does_not_answer:grasp``), as
    a service of the set does."""
    url = service_urls(campaign)["grasp"]
    if not url:
        return []
    told = urlsplit(str(url))
    if told.hostname != machine.host or told.port is None:
        return [f"grasp_service_is_not_a_port_of_this_host:{url}"]
    return [] if told.port in listening else [f"grasp_service_does_not_answer:{told.port} (the campaign is configured with it, and the Host does not start it)"]


def grasp_use(campaign: Any) -> dict[str, Any] | None:
    """What the campaign's runs asked of the grasp service, from each run's own summary (``protocol.provider_calls``): None for a
    campaign without one. ``runs_that_asked`` names them; a run that had the service and never asked is counted in ``runs``."""
    if not dict(campaign.services).get("grasp"):
        return None
    runs, asked, calls, failed = 0, [], 0, 0
    for path in sorted((Path(campaign.run_root) / "host_only").glob("*/summary.json")):
        try:
            told = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        runs += 1 if (told.get("services") or {}).get("grasp") else 0
        mine = [row for name, row in ((told.get("protocol") or {}).get("provider_calls") or {}).items() if name.split(".")[0] == "contact_graspnet"]
        if mine:
            asked.append(path.parent.name)
            calls, failed = calls + sum(int(row.get("calls") or 0) for row in mine), failed + sum(int(row.get("failed") or 0) for row in mine)
    return {"url": campaign.services["grasp"], "runs": runs, "runs_that_asked": asked, "calls": calls, "failed": failed}


def service_addresses(machine: Machine | None = None) -> dict[str, str]:
    """The addresses of a set at :data:`PORTS`, for a campaign's ``services``; a campaign beside another names ports of its own."""
    host = (machine or Machine()).host
    return {name: f"http://{host}:{port}" for name, port in PORTS.items()}


def start_refusals(
    campaign: Any,
    machine: Machine,
    *,
    ports: Callable[[], set[int]] = listening_ports,
    sessions: Callable[[], set[str]] = tmux_sessions,
    free_mib: Callable[[], int | None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[list[str], dict[str, Any]]:
    """Why 1.0's set may not be started now (empty: it may), and what was read: a port of the set listens, a session of
    the set exists, an environment or the motion service is missing, or the card read twice 2 s apart would keep less
    than 40,000 MiB free once the set's 5,680 MiB are taken (or cannot be read)."""
    free_mib = free_mib if free_mib is not None else (lambda: gpu_free_mib(machine.gpu))
    why: list[str] = []
    listening = ports()
    taken = sorted(port for port in ports_of(campaign, machine).values() if port in listening)
    why += [f"port_listens:{port}" for port in taken]
    existing = sorted(name for name in sessions() if name in sessions_of(campaign).values())
    why += [f"tmux_session_exists:{name}" for name in existing]
    why += [f"environment_missing:{name}" for name, python in machine.python_of.items() if not Path(python).is_file()]
    if not (source_of(campaign) / "friday_agent" / "motion_service.py").is_file():
        why.append("no_motion_service_in_the_tree")
    why += grasp_refusals(campaign, machine, listening)
    free = free_twice(free_mib, sleep=sleep)
    if free is None:
        why.append("gpu_not_readable")
    elif free - SET_MIB < NEEDED_MIB:
        why.append(f"free_at_rest_after_the_set_below:{NEEDED_MIB} ({free} - {SET_MIB} = {free - SET_MIB} MiB)")
    return why, {"listening": taken, "sessions": existing, "free_mib": free, "set_mib": SET_MIB, "needed_mib": NEEDED_MIB}


def _shell(command: Sequence[str]) -> str:
    return " ".join(shlex.quote(part) for part in command)


def start_services(
    campaign: Any,
    machine: Machine | None = None,
    *,
    run: Callable[..., Any] = subprocess.run,
    ports: Callable[[], set[int]] | None = None,
    sessions: Callable[[], set[str]] | None = None,
    free_mib: Callable[[], int | None] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    log: Any = None,
) -> dict[str, Any]:
    """Start the campaign's set and wait until each listens; ``ServicesRefused`` before anything starts when a guard holds.

    ``log``: the campaign's event log. The start and the stop are written there, and a set that a Host which was killed
    left running (:func:`left_by_a_dead_host`) is stopped first: its sessions and ports would refuse every later start.

    A service whose process ends before it listens, or that does not listen within the machine's start time, stops the
    start: the sessions this call started are ended (``stop_services``) and the refusal is raised.
    """
    machine = Machine() if machine is None else machine
    ports = ports if ports is not None else (lambda: listening_ports(run))
    sessions = sessions if sessions is not None else (lambda: tmux_sessions(run))
    free_mib = free_mib if free_mib is not None else (lambda: gpu_free_mib(machine.gpu, run))
    left = [] if log is None else left_by_a_dead_host(campaign, log, sessions=sessions)
    if left:
        log.append(SERVICES_STOPPED, services=stop_services(campaign, machine, run=run, only=left, ports=ports, sleep=sleep), left_by_a_dead_host=True)
    why, read = start_refusals(campaign, machine, ports=ports, sessions=sessions, free_mib=free_mib, sleep=sleep)
    if why:
        raise ServicesRefused(why)
    started: list[str] = []
    told: dict[str, Any] = {"read": read, "services": {}}
    if log is not None:  # before the first starts: a kill between two of them leaves what the log knows
        log.append(SERVICES_STARTED, pid=os.getpid(), services=list(sessions_of(campaign)), sessions=sessions_of(campaign), ports=ports_of(campaign, machine))
    try:
        for service in service_set(campaign, machine).values():
            service.log.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if service.cwd != machine.aspire:
                service.cwd.mkdir(parents=True, exist_ok=True, mode=0o700)
            with open(service.log, "a", encoding="utf-8") as output:
                output.write(f"\n=== {service.name} started {time.strftime('%F %T %Z')}: {_shell(service.command)}\n")
            line = f"{_shell(service.command)} >> {shlex.quote(str(service.log))} 2>&1"
            done = run(["tmux", "new-session", "-d", "-s", service.session, "-c", str(service.cwd), line], capture_output=True, text=True, timeout=30, check=False)
            if done.returncode != 0:
                raise ServicesRefused([f"tmux_new_session_failed:{service.session}"])
            started.append(service.name)
            began = clock()
            while service.port not in ports():
                if service.session not in sessions():
                    raise ServicesRefused([f"ended_before_it_listened:{service.name} (log {service.log})"])
                if clock() - began > machine.start_timeout_s:
                    raise ServicesRefused([f"not_listening_after:{service.name}:{machine.start_timeout_s:.0f}s (log {service.log})"])
                sleep(3.0)
            told["services"][service.name] = {"session": service.session, "port": service.port, "listening_after_s": round(clock() - began, 1), "log": str(service.log)}
    except BaseException:
        ended = stop_services(campaign, machine, run=run, only=started, ports=ports, sleep=sleep)
        if log is not None:
            log.append(SERVICES_STOPPED, services=ended)
        raise
    return told


def stop_services(
    campaign: Any,
    machine: Machine | None = None,
    *,
    run: Callable[..., Any] = subprocess.run,
    only: Sequence[str] | None = None,
    ports: Callable[[], set[int]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    log: Any = None,
) -> dict[str, str]:
    """End the campaign's own tmux sessions (those of ``only``, else all three) and nothing else; what became of each.
    ``log``: the campaign's event log, where it is written."""
    machine = Machine() if machine is None else machine
    ports = ports if ports is not None else (lambda: listening_ports(run))
    told: dict[str, str] = {}
    own, at = sessions_of(campaign), ports_of(campaign, machine)
    for name in (only if only is not None else tuple(own)):
        session = own[name]
        present = run(["tmux", "has-session", "-t", f"={session}"], capture_output=True, text=True, timeout=30, check=False).returncode == 0
        if not present:
            told[name] = "not_running"
            continue
        run(["tmux", "kill-session", "-t", f"={session}"], capture_output=True, text=True, timeout=30, check=False)
        for _ in range(30):
            if at[name] not in ports():
                break
            sleep(1.0)
        told[name] = "stopped" if at[name] not in ports() else "session_ended_port_still_listens"
    if log is not None:
        log.append(SERVICES_STOPPED, services=told)
    return told
