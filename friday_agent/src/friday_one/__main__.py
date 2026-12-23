"""``python -m friday_one init | authorize | run | status | stop | clear``: one campaign of Friday 1.0 (design §10, §12).

    init DIR --campaign FILE --by NAME [--evaluator DIR] [--no-placed]
        Writes DIR/campaign.json (checked; never replaced by other bytes), the campaign's places, its own-campaign ledger
        configuration and two ledgers (sessions, episodes), the evaluator's reference, what each task places, and L0 by
        today's three calls; then ``campaign_initialized``. Starts no service, no session and no episode. Again on the
        same file: nothing.
    authorize DIR --by NAME --note TEXT
        Enters the PI's authorization of the campaign on both ledgers (``UsageLedger.authorize_campaign``). Only on the
        PI's own word: nothing of the campaign runs before it.
    run DIR [--standin]
        Checks first, and starts nothing when one fails (:func:`preflight`): the authorization, the login, the free space
        of the run root's filesystem against ``disk.floor_gb``, the frozen tree against the registered fingerprint, and
        friday_one's sources, texts and data, the evaluator's files, campaign.json and the effective options against those
        of the campaign's first start; and that the ledgers can be read and take a session. Then starts 1.0's services (``wiring.start_services``; a refusal is a hold, said and recorded), runs the machine from
        where the logs stand to the end, a stop or a halt, and stops the services. ``--standin``: a rehearsal campaign
        walked on the CPU with the stand-ins of :mod:`friday_one.standin` (no service, no model, no simulator).
    status DIR
        What the logs say, as JSON; the metrics rows made again.
    stop DIR [--by NAME]
        Appends ``stop_requested``: the machine stops at its next boundary and the episodes refuse the next run.
    clear DIR --by NAME --note TEXT [--friday-one-sha256 DIGEST]
        The operator's, after reading why the campaign halted (a halt of the machine, or paid extra usage drawn on): appends
        ``halt_cleared`` to every log the halt is in, so that ``run`` goes on. It also mends what an interruption left in
        the ledgers and ``run`` named (a cut last line, a session never closed or not counted, a stop), each on record
        (``ledger_mended``) and without dropping a charge. Refused when there is nothing to clear. With ``--identity``:
        the operator's acceptance of changed texts, evaluator files or options (:mod:`friday_one.identity`). With
        ``--friday-one-sha256``: the operator's acceptance of friday_one's sources of that digest, which ``run`` otherwise
        refuses when they are not those of the campaign's first start (``friday_one_change_cleared``).

Exit codes: 0 done (or the command's work done), 2 refused, 3 stopped or held, 4 halted.
"""

from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from friday_one import config, identity, recovery, stage_given
from friday_one.events import EventLog

EVALUATOR = Path.home() / "friday-deploy" / "fixtures" / "friday-loop-fixture-p40a-t33" / "evaluator"
"""Where today's evaluator files are (as ``deploy/checks/one_gpu_smoke.py`` reads them): ``handling_reference.v4.json``
and ``motion_reference.json``, copied into the campaign's run root at ``init``."""
LEDGER_CAMPAIGN = "ledger-campaign.yaml"
LEDGERS = ("sessions", "episodes")


def _load(directory: Path) -> config.Campaign:
    return config.Campaign.load(directory)


NO_ROLES = "none: an evaluation of given programs starts no model client, reads no login and asks no usage reading; its token ceiling is 0"


def ledger_file(campaign: config.Campaign) -> Path:
    return campaign.dir / LEDGER_CAMPAIGN


def ledgers_of(campaign: config.Campaign) -> tuple[str, ...]:
    """The ledgers a campaign has: an evaluation of given programs enters no session and has none to enter it on."""
    return ("episodes",) if stage_given.asked(campaign) else LEDGERS


def open_ledgers(campaign: config.Campaign) -> dict[str, Any]:
    from friday_agent.campaign import load_campaign
    from friday_agent.ledger import UsageLedger

    terms = load_campaign(ledger_file(campaign))
    return {name: UsageLedger.open(campaign.dir / f"{name}-ledger.jsonl", campaign=terms) for name in ledgers_of(campaign)}


# ---------------------------------------------------------------------------------------------- init
def put(path: Path, write: Callable[[Path], Any]) -> bool:
    """``path`` made by ``write(a place of its own)`` and then given its name, unless it is there: what bears the name is whole,
    whenever a stop came. Whether it was made now."""
    if path.exists():
        return False
    making = path.parent / ".making"
    shutil.rmtree(making, ignore_errors=True)  # of an initialization that was stopped
    making.mkdir(mode=0o700)
    write(making / path.name)
    (making / path.name).rename(path)
    shutil.rmtree(making)
    return True


def prepare(campaign: config.Campaign, *, by: str, evaluator: Path | None, placed: bool) -> dict[str, Any]:
    """What ``wiring.real_episodes`` needs, as ``deploy/checks/one_gpu_smoke.py`` makes it for its scratch campaign: the
    own-campaign ledger configuration (``schema_version: 2``; its limits are the campaign's own), the two ledgers, the
    evaluator's reference and motion reference, and the placed file of each task (``deploy/host/sheet.placed_of`` on
    the task's CPU scene world at its plan's seed). Each file is asked for by itself, and one that is there is kept: after a
    stop between two of them the next ``init`` makes the rest."""
    import yaml

    from friday_agent.campaign import OWN_TERMS_OF
    from friday_agent.libero_episode import MOTION_REFERENCE_FILE, register_motion_reference
    from friday_one import wiring

    for place in (campaign.dir / "placed", campaign.run_root / "host_only" / "dev"):
        place.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = ledger_file(campaign)
    if not target.exists():
        limits = campaign.budgets["campaign"]
        source = {"schema_version": 2, "campaign": campaign.name, "terms_of": OWN_TERMS_OF,
                  # The one ledger of an evaluation is of episodes, which take no token; its ceiling of 0 is the machine's to hold.
                  "limits": {"tokens": None if stage_given.asked(campaign) else limits.get("tokens"), "episodes": limits.get("episodes"), "hours": limits.get("hours")},
                  "recorded": {"date": time.strftime("%Y-%m-%d", time.gmtime()), "by": by, "sources": ["friday_one init: the campaign's own campaign.json"]}}
        put(target, lambda made: made.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8"))
    ledgers = open_ledgers(campaign)
    told: dict[str, Any] = {"ledgers": {name: str(ledger.path) for name, ledger in ledgers.items()}, "ledger_campaign_file": str(target)}
    host = campaign.run_root / "host_only"

    def motion_reference(made: Path) -> None:  # the framework writes it below a run root: one of its own, for this file
        register_motion_reference(made.parent, json.loads((evaluator / "motion_reference.json").read_text(encoding="utf-8")))
        (made.parent / "host_only" / MOTION_REFERENCE_FILE).rename(made)

    if evaluator is not None:
        copied = [put(host / "handling_reference.v4.json", lambda made: shutil.copyfile(evaluator / made.name, made)), put(host / MOTION_REFERENCE_FILE, motion_reference)]
        if any(copied):
            told["evaluator"] = str(evaluator)
    from friday_agent import evaluation_versions

    judged = evaluation_versions.TABLE.get(campaign.evaluation_version)
    for name in (judged.frozen_references if judged is not None and evaluator is not None else ()):  # none for version 11
        if not (host / name).exists():
            wrong = [said for said in evaluation_versions.references_that_differ(judged.version, evaluator) if said.startswith(name)]
            if wrong:
                raise ValueError(f"evaluation version {judged.version} is a frozen evaluation: {'; '.join(wrong)} in {evaluator}")
            put(host / name, lambda made: shutil.copyfile(evaluator / made.name, made))
    if placed:
        told["placed"] = {}
        for task in campaign.tasks:
            path = wiring.placed_file(campaign, task)
            put(path, lambda made, task=task: made.write_text(json.dumps(placed_of(campaign, task), indent=1), encoding="utf-8"))
            told["placed"][task] = str(path)
    return told


def placed_of(campaign: config.Campaign, task: str) -> Any:
    """What ``task`` places, by the framework's own rule (``deploy/host/sheet.placed_of``) on its CPU scene world (the
    ASPIRE environment's Python)."""
    import os

    from friday_agent.libero_episode import plans
    from friday_one import wiring
    from friday_one.tools_proposer import real_scene_world

    deploy = Path(__file__).resolve().parents[3] / "deploy"
    for name, value in (("FRIDAY_CAMPAIGN_DIR", str(campaign.dir)), ("FRIDAY_CLAUDE_CONFIG_DIR", str(campaign.dir / "config")), ("FRIDAY_DEPLOY_DIR", str(deploy))):
        os.environ.setdefault(name, value)  # what deploy/host/places.py reads when sheet.py is imported (this process only)
    if str(deploy / "host") not in sys.path:
        sys.path.insert(0, str(deploy / "host"))
    import sheet

    seed = int(plans()[wiring.plan_of_task(task)].seed)
    suite, number = task.split("/")
    world = real_scene_world({"s": seed}, suite=suite, task_id=int(number), world_file=deploy / "host" / "scene_world_pool.py")()
    return sheet.placed_of(world.w, seed)


def init(arguments: argparse.Namespace) -> int:
    import os

    from friday_one import wiring
    from friday_one.machine import initialize

    os.environ.setdefault("LIBERO_CONFIG_PATH", str(wiring.Machine().libero_config))  # L0's tool names read a plan's real adapter (this process only)

    directory = Path(arguments.dir).resolve()
    raw = json.loads(Path(arguments.campaign).read_text(encoding="utf-8"))
    config.write(directory / config.FILE, raw)
    campaign = _load(directory)
    told = prepare(campaign, by=arguments.by, evaluator=None if arguments.evaluator == "none" else Path(arguments.evaluator), placed=not arguments.no_placed)
    try:
        event = initialize(campaign, by=arguments.by)
    except ValueError as error:
        print(f"refused, and the campaign is not initialized: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"campaign": str(directory), "initialized": event.get("seq"), "library": event.get("library"), **told,
                      **({"evaluation": event["evaluation"], "roles": NO_ROLES} if stage_given.asked(campaign) else {})}, indent=1, default=str))
    return 0


def authorize(arguments: argparse.Namespace) -> int:
    from friday_agent import FRAMEWORK_VERSION

    campaign = _load(Path(arguments.dir))
    if EventLog(campaign.events_path).state().initialized is None:
        print("the campaign is not initialized", file=sys.stderr)
        return 2
    told = {}
    for name, ledger in open_ledgers(campaign).items():
        told[name] = ledger.authorize_campaign(by=arguments.by, note=arguments.note, checkpoint=("friday_one init: campaign_initialized",), framework_version=FRAMEWORK_VERSION)
    EventLog(campaign.events_path).append("campaign_authorized", by=arguments.by, note=arguments.note)
    print(json.dumps(told, indent=1, default=str))
    return 0


# ---------------------------------------------------------------------------------------------- run
def stage_of(name: str) -> Any:
    """``friday_one.stage_<name>.run`` of the track that owns it."""
    return importlib.import_module(f"friday_one.stage_{name}").run


SOCKETS = Path("/dev/shm")
"""Where a campaign's conversations keep their tool servers' sockets: ``/dev/shm/<campaign tag>/`` (0700), short enough
for a unix socket's path (a conversation's own directory is too deep in a campaign's tree)."""


def socket_root(campaign: config.Campaign, *, under: Path = SOCKETS) -> Path:
    """``<under>/<tag>/``, made 0700 and this user's, where every conversation of the campaign has its socket's directory
    (``sessions.Conversation.channel_dir``). A path a socket cannot have (over 107 bytes) is refused here, before any turn."""
    import os

    from friday_one.toolserver import SOCKET_NAME, SOCKET_PATH_BYTES

    root = Path(under) / campaign.tag
    longest = root / ("friday-one-" + "0" * 20) / SOCKET_NAME  # sessions.Conversation.channel_dir, a digest of 20 characters
    if len(os.fsencode(longest)) > SOCKET_PATH_BYTES:
        raise ValueError(f"the socket path {longest} is {len(os.fsencode(longest))} bytes, over the {SOCKET_PATH_BYTES} a unix socket holds: use a shorter tag")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink() or root.stat().st_uid != os.getuid():
        raise ValueError(f"{root} is not a directory of this user's own")
    os.chmod(root, 0o700)
    return root


def real_ports(campaign: config.Campaign, log: EventLog, ledgers: dict[str, Any], *, popen: Any = None, sockets: Path = SOCKETS, episodes: Any = None,
               run_turn: Any = None, scene_world: Any = None, operations: Any = None) -> Any:
    """The machine's ports of a real run, as ``deploy/checks/one_gpu_smoke.py`` and :mod:`friday_one.wiring` make them:
    the Host's episodes (``wiring.real_episodes``: the episode's process, the GPU gate, the scorer), the three stages of
    the tracks that own them (and the Actor's late revision, the machine's default), the curation's bundles (relinking
    and provenance, :class:`friday_one.curation.ports.Bundles`, frozen as the episodes' runs are), the usage line, and
    each task's context: its sessions on the sessions' ledger with their sockets below :func:`socket_root`, its frames
    (``FrameStore`` in each role's host directory), the library it opened with from the store, the perception tools from
    the campaign's services, the Curator's freezer (that of the episodes, ``curation.ports.episodes_freezer``), the
    Proposer's CPU scene world (``tools_proposer.real_scene_world``, made when first needed). Constructing them starts
    nothing. For tests and the CPU walk only: ``popen`` replaces the episodes' process; ``episodes`` replaces the Host's
    episodes (``Episodes`` on the stand-in runner); ``run_turn`` every session's turn (the stand-in client);
    ``scene_world`` and ``operations`` the Proposer's scene world."""
    import functools
    import subprocess

    from friday_one import wiring
    from friday_one.curation import ports as curation_ports
    from friday_one.curation.store import Store
    from friday_one.episodes import Start
    from friday_one.machine import Ports, UsageGuard
    from friday_one.task import TaskContext, task_dir

    initialized = log.state().initialized or {}
    library_root = Path((initialized.get("l0") or {}).get("library_root") or campaign.run_root / "host_only" / "library")
    store = Store(campaign.store_dir)
    channels = None if stage_given.asked(campaign) else socket_root(campaign, under=sockets)
    if episodes is None:
        episodes = wiring.real_episodes(campaign, sessions_ledger=ledgers.get("sessions"), episodes_ledger=ledgers["episodes"], events=log, ledger_campaign_file=ledger_file(campaign),
                                        task_closed=lambda task: log.state().is_done(f"T{campaign.task_index(task)}:settled"), popen=popen or subprocess.Popen)
    guard = None if stage_given.asked(campaign) else UsageGuard()

    def task_context(machine: Any, k: int, task: str, task_log: EventLog, host: Any) -> TaskContext:
        return TaskContext(campaign=campaign, task=task, index=k, dir=task_dir(campaign, k), log=task_log, episodes=host, sessions_ledger=ledgers.get("sessions"),
                           episodes_ledger=ledgers["episodes"], store=store, library_root=library_root, guard=guard, channel_root=channels, run_turn=run_turn)

    stages = {name: stage_of(name) for name in (() if stage_given.asked(campaign) else ("develop", "challenge", "curate"))}
    if scene_world is not None:
        stages["challenge"] = functools.partial(stages["challenge"], scene_world=scene_world, operations=operations)
    return Ports(stages=stages, episodes=episodes, make_start=lambda task, seed, scene: Start(task, seed, scene),
                 task_context=task_context, bundles=curation_ports.Bundles(campaign, store=store, freeze=curation_ports.episodes_freezer(episodes)), guard=guard)


def preflight(campaign: config.Campaign, log: EventLog, ledgers: Any = None, *, free_bytes: Any = None) -> list[str]:
    """Why nothing of a real run may start, all at once and before any service is started; empty when it may. The
    campaign is initialized; both ledgers hold the authorization (entered by ``authorize`` on the PI's own word) and are
    neither closed nor past their window; the login is named and is a directory; the run root's filesystem has at least
    the campaign's floor free (:func:`disk_refusals`); the frozen tree and friday_one's sources are the campaign's
    (:func:`identity_refusals`). An evaluation of given programs is asked for no login (:data:`NO_ROLES`), and for the checkpoint it
    was initialized with on the tree its programs were frozen on (:func:`friday_one.stage_given.refusals`). ``ledgers``: None opens the campaign's; ``free_bytes``: how free space is read (tests)."""
    if log.state().initialized is None:
        return ["the campaign is not initialized (`python -m friday_one init`)"]
    if ledgers is None:
        torn = recovery.torn_refusals(campaign, ledgers_of(campaign))
        if torn:
            return torn  # neither ledger can be trusted to be read whole
    found = []
    for name, ledger in (open_ledgers(campaign) if ledgers is None else ledgers).items():
        found += [f"the {name} ledger says {reason}" + (" (`python -m friday_one authorize`, on the PI's own word)" if reason == "campaign_not_authorized" else "")
                  for reason in ledger.campaign_refusal()]
    if stage_given.asked(campaign):
        found += stage_given.refusals(campaign)
    elif campaign.login_config is None:
        found.append("`login_config` is null: which login the roles use is the user's decision, entered at the freeze")
    elif not Path(campaign.login_config).is_dir():
        found.append(f"the login directory {campaign.login_config} is not there")
    found += disk_refusals(campaign, free_bytes=free_bytes)
    found += address_refusals(campaign)
    found += identity_refusals(campaign, log)
    return found


def address_refusals(campaign: config.Campaign) -> list[str]:
    """The addresses of ``services`` that no set of this host can answer (:func:`friday_one.wiring.ports_of`)."""
    from friday_one import wiring

    try:
        wiring.ports_of(campaign, wiring.Machine())
    except ValueError as error:
        return [str(error)]
    return []


def disk_refusals(campaign: config.Campaign, *, free_bytes: Any = None) -> list[str]:
    """The free space of the run root's filesystem under the campaign's ``disk.floor_gb`` (one ``statvfs``): no start.
    While a campaign runs the same floor holds every episode at the GPU gate (``wiring.policy_1_0``)."""
    from friday_one.episodes import GB, disk_free_bytes

    floor = float(campaign.disk_floor_gb)
    try:
        free = (free_bytes or disk_free_bytes)(Path(campaign.run_root))
    except OSError as error:
        return [f"the free space of {campaign.run_root} could not be read ({error})"]
    if free / GB < floor:
        return [f"{campaign.run_root} has {free / GB:,.1f} GB free, under the campaign's floor of {floor:,g} GB (`disk.floor_gb`): no episode would start"]
    return []


def friday_one_root() -> Path:
    """The friday_one this process runs: the frozen tree's, as ``deploy/one/drive.py`` starts ``run``."""
    return Path(__file__).resolve().parent


def friday_one_digest(root: Path | None = None) -> str:
    """SHA-256 of friday_one's sources under ``root`` (default :func:`friday_one_root`), read now, by the rule of
    ``machine.source_digest`` (which each start records as ``friday_one_sha256``)."""
    import hashlib

    root = friday_one_root() if root is None else Path(root)
    hasher = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" not in path.parts:
            hasher.update(path.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return hasher.hexdigest()


def identity_refusals(campaign: config.Campaign, log: EventLog) -> list[str]:
    """At every start, not only at ``init``: the frozen tree against the registered fingerprint, version and import
    place (``machine.tree_identity``; a rehearsal records and refuses nothing), and friday_one's sources against those
    of the campaign's first start (``friday_one_sha256`` of ``campaign_initialized``, else of the first
    ``orchestrator_started``), unless the operator accepted these by ``clear --friday-one-sha256``."""
    from friday_one.machine import tree_identity

    found = []
    try:
        tree_identity(campaign)
    except ValueError as error:
        found.append(f"the frozen tree is not the registered one: {error}")
    first, accepted = None, set()
    for event in log.read():
        if event.get("kind") in ("campaign_initialized", "orchestrator_started") and event.get("friday_one_sha256") and first is None:
            first = str(event["friday_one_sha256"])
        elif event.get("kind") == "friday_one_change_cleared":
            accepted.add(str(event.get("friday_one_sha256")))
    found += identity.refusals(campaign, log.read())
    now = friday_one_digest()
    if first is not None and now != first and now not in accepted:
        found.append(f"friday_one's sources are not those of the campaign's first start: {now} now against {first} then (after reading the change, the operator "
                     f"may accept it: `python -m friday_one clear {campaign.dir} --by NAME --note TEXT --friday-one-sha256 {now}`)")
    return found


def run(arguments: argparse.Namespace) -> int:
    """One start of the campaign, under its lock from before the first check until its services are stopped: a second start
    while a machine runs writes nothing there and touches no service (in 1.0 the lock was taken after both)."""
    from friday_one.machine import lock_of

    campaign = _load(Path(arguments.dir))
    with lock_of(campaign) as alone:
        if not alone:
            print("refused, and nothing was started or written: a machine runs this campaign", file=sys.stderr)
            return 2
        return _run(campaign, arguments)


def _run(campaign: config.Campaign, arguments: argparse.Namespace) -> int:
    from friday_one.machine import Machine

    log = EventLog(campaign.events_path)
    if arguments.standin:
        if not campaign.rehearsal:
            print("--standin walks a rehearsal campaign only", file=sys.stderr)
            return 2
        from friday_one.standin import Episodes, Turns, walk_ports

        outcome = Machine(campaign, walk_ports(episodes=Episodes(campaign.run_root), turns=Turns())).run(locked=True)
        print(outcome)
        return {"done": 0, "halted": 4}.get(outcome, 3)
    from friday_one import wiring
    from friday_one.machine import UsageGuard

    refused = preflight(campaign, log)
    if refused:
        print("refused, and nothing was started: " + "; ".join(refused), file=sys.stderr)
        return 2
    if stage_given.asked(campaign):
        print(f"roles: {NO_ROLES}", file=sys.stderr)
    held = None if stage_given.asked(campaign) else UsageGuard().check(campaign)  # the usage line as the newest reading on file tells it: said before a service starts
    if held is not None:
        log.append("orchestrator_stopped", reason=f"usage_hold: {held}")
        print(f"held, and nothing was started: {held}", file=sys.stderr)
        return 3
    ledgers = open_ledgers(campaign)
    left = []
    if "sessions" in ledgers:
        recovery.reopen_after_reset(campaign, ledgers["sessions"], log, now=time.time())
        left = recovery.session_refusals(campaign, ledgers["sessions"])
    if left:
        print("refused, and nothing was started: " + "; ".join(left), file=sys.stderr)
        return 2
    try:
        ports = real_ports(campaign, log, ledgers)
    except ModuleNotFoundError as error:
        print(f"a stage is not there yet: {error}", file=sys.stderr)
        return 2
    try:
        wiring.start_services(campaign, log=log)
    except wiring.ServicesRefused as refused:
        why = "; ".join(getattr(refused, "reasons", ()) or (str(refused),))
        log.append("orchestrator_stopped", reason=f"services_hold: {why}")
        print(f"held: the services may not start now ({why})", file=sys.stderr)
        return 3
    try:
        outcome = Machine(campaign, ports).run(locked=True)
    finally:
        try:
            wiring.stop_services(campaign, log=EventLog(campaign.events_path))
        except Exception as error:  # noqa: BLE001 - said; the next start of this campaign ends them, or the operator by their names (<tag>-*)
            print(f"the services were not stopped: {error}", file=sys.stderr)
    print(outcome)
    return {"done": 0, "halted": 4}.get(outcome, 3)


# ---------------------------------------------------------------------------------------------- status, stop
def status(arguments: argparse.Namespace) -> int:
    from friday_one import metrics
    from friday_one.machine import Machine, Ports
    from friday_one.task import TaskContext, task_dir

    campaign = _load(Path(arguments.dir))

    def task_context(machine: Any, k: int, task: str, task_log: EventLog, host: Any) -> TaskContext:
        return TaskContext(campaign=campaign, task=task, index=k, dir=task_dir(campaign, k), log=task_log, episodes=host)

    reader = Machine(campaign, Ports(stages={}, episodes=None, make_start=lambda task, seed, scene: None, task_context=task_context))
    told = reader.status()
    if campaign.events_path.exists() and not stage_given.asked(campaign):  # an evaluation has neither: its result is `evaluation`
        try:
            from friday_one import forecast

            told["forecast"] = forecast.of(campaign)
        except Exception as error:  # noqa: BLE001 - as below: a forecast that cannot be made keeps nothing from being told
            told["forecast_error"] = f"{type(error).__name__}: {error}"
        try:
            metrics.write(campaign)
            told["metrics"] = str(campaign.metrics_path)
        except Exception as error:  # noqa: BLE001 - status still says what the logs say
            told["metrics_error"] = f"{type(error).__name__}: {error}"
    print(json.dumps(told, indent=1, default=str))
    return 0


def stop(arguments: argparse.Namespace) -> int:
    campaign = _load(Path(arguments.dir))
    event = EventLog(campaign.events_path).append("stop_requested", by=arguments.by)
    print(json.dumps(event))
    return 0


def clear(arguments: argparse.Namespace) -> int:
    import re

    from friday_one.machine import lock_of
    from friday_one.task import task_dir

    campaign = _load(Path(arguments.dir))
    if getattr(arguments, "seven_day_line", None) is not None:
        from friday_one import usage

        with lock_of(campaign) as alone:
            if not alone:
                raise ValueError("a machine runs this campaign: the line is raised after it has held")
            print(json.dumps(usage.raise_line(campaign, arguments.seven_day_line, by=arguments.by, note=arguments.note, now=time.time()), default=str))
        return 0
    if getattr(arguments, "friday_one_sha256", None):
        if not re.fullmatch(r"[0-9a-f]{64}", arguments.friday_one_sha256):
            print("--friday-one-sha256 is the 64 hexadecimal digits `run` named", file=sys.stderr)
            return 2
        event = EventLog(campaign.events_path).append("friday_one_change_cleared", friday_one_sha256=arguments.friday_one_sha256, by=arguments.by, note=arguments.note)
        print(json.dumps(event, default=str))
        return 0
    if getattr(arguments, "identity", None):
        if not re.fullmatch(r"[0-9a-f]{64}", arguments.identity):
            print("--identity is the 64 hexadecimal digits `run` named", file=sys.stderr)
            return 2
        print(json.dumps(EventLog(campaign.events_path).append(identity.CLEARED, identity_sha256=arguments.identity, by=arguments.by, note=arguments.note), default=str))
        return 0
    logs = [EventLog(campaign.events_path)] + [EventLog(task_dir(campaign, k) / "events.jsonl") for k in range(1, len(campaign.tasks) + 1)
                                               if (task_dir(campaign, k) / "events.jsonl").is_file()]
    told = []
    for log in logs:
        halted = log.state().halted
        if halted is not None:
            told.append(log.append("halt_cleared", by=arguments.by, note=arguments.note, cleared_seq=halted.get("seq"), why=halted.get("why")))
    if ledger_file(campaign).is_file():
        with lock_of(campaign) as alone:
            if alone:
                told += recovery.mend_ledgers(campaign, logs[0], ledgers_of(campaign), open_ledgers, by=arguments.by, note=arguments.note)
            elif not told:
                print("a machine runs this campaign: nothing was cleared", file=sys.stderr)
                return 2
    if not told:
        print("the campaign is not halted and its ledgers stop nothing: nothing was cleared", file=sys.stderr)
        return 2
    print(json.dumps(told, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m friday_one", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("init")
    one.add_argument("dir")
    one.add_argument("--campaign", required=True)
    one.add_argument("--by", required=True)
    one.add_argument("--evaluator", default=str(EVALUATOR), help="directory of today's evaluator files, or 'none' (a rehearsal)")
    one.add_argument("--no-placed", action="store_true", help="write no placed file (a rehearsal without the ASPIRE scene world)")
    one.set_defaults(work=init)
    one = commands.add_parser("authorize")
    one.add_argument("dir")
    one.add_argument("--by", required=True)
    one.add_argument("--note", required=True)
    one.set_defaults(work=authorize)
    one = commands.add_parser("run")
    one.add_argument("dir")
    one.add_argument("--standin", action="store_true")
    one.set_defaults(work=run)
    one = commands.add_parser("status")
    one.add_argument("dir")
    one.set_defaults(work=status)
    one = commands.add_parser("stop")
    one.add_argument("dir")
    one.add_argument("--by", default="operator")
    one.set_defaults(work=stop)
    one = commands.add_parser("clear", help="the operator's: clear a halt after reading why (appends halt_cleared)",
                              description="The operator's to run, after reading why the campaign halted: appends halt_cleared to every log the halt is in.")
    one.add_argument("dir")
    one.add_argument("--by", required=True)
    one.add_argument("--note", required=True)
    one.add_argument("--identity", help="accept what the campaign runs on now (texts, evaluator files, options): the digest `run` names when it refuses it")
    one.add_argument("--friday-one-sha256", help="accept friday_one's sources of this digest at the next starts (run names it when it refuses them)")
    one.add_argument("--seven-day-line", type=float, metavar="N",
                     help="on the user's word after a hold: raise the line of the longer usage windows to N percent, for the windows of the newest reading only (note the user's words)")
    one.set_defaults(work=clear)
    arguments = parser.parse_args(argv)
    try:
        return int(arguments.work(arguments))
    except (ValueError, RuntimeError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
