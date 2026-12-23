"""The Actor's own tools: ``status``, ``check``, ``practice``, ``submit``, ``wait``, ``run_view`` and ``doc``.

Every check runs inside a tool call and returns all it found at once (:func:`friday_one.submissions.check`). A call
that fails the static check is no run and spends nothing. The budgets are counted here, on the Host, never by the
model, in one state file of the conversation (``<ctx.host>/actor/state.json``), so a resumed or a fresh turn reads the
same counts:

* a stage ``develop`` (the first program): practice runs and control steps of ``Campaign.develop_allowance(n)``
  after ``n`` verdicts that led to a revision, and ``Campaign.verdicts_allowed()`` verdict runs (registered: 1 + 3);
* a stage ``challenge-<k>`` (a revision after a challenge): ``Campaign.challenge_allowance()`` and one verdict run.

Only a valid verdict run counts (an invalid one is not assessed and is run again); a practice run counts once it
left a summary (an interrupted one is never charged). What follows a verdict is today's fixed rule
(``cycle_four.first_judgement``); after ``frozen`` or ``stopped`` no submission is taken.

Host work (a practice run, a formal run) runs on a thread of its own; the call waits at most
``Campaign.inline_wait_s`` and otherwise returns a ticket that ``wait`` redeems (or that the Host delivers when it
resumes the conversation: :func:`finished` and :func:`mark_delivered`, or :func:`undelivered`). Every call that waits on
a ticket (the call that became one, each ``wait``) notes the part of its own time the ticket's run waited at the GPU
gate (``gpu_wait_s``, :func:`_note_gate`), which a turn's wall clock leaves out. One run is in flight
at a time per conversation. A ticket is named by its kind and its number in the stage (``submit-2``), so that two walks
of a stage that did the same things name the same tickets.

What the machine gives through ``ctx.extra`` (all optional except ``freeze`` for ``submit``):

``freeze``           a callable ``(submission_dir, label) -> frozen record`` (:class:`Freezer`, :func:`freezer_of`)
``verdict_start``    the registered start of the stage's verdict runs (default ``Start(task, seeds.first)``)
``formal_purpose``   the purpose of a verdict run (default ``development_revision``)
``package``          the registered package the Actor is given (``handover.json["package"]``), or none (L0)
``account_required`` whether the model must name a ``conclude`` (default ``False``)
``actor_api``        ``(documentation, tool names)`` of the program's public tools as the Host's adapter has them
                     (default: generated from the adapter's code without starting anything, :func:`public_api`)
``verdicts``         verdict runs of a ``challenge-<k>`` stage (default 1)
``out``              the directory below the workspace that holds the files (``out``: ``/work/out``; default the workspace)
"""

from __future__ import annotations

import dataclasses
import hashlib
import inspect
import json
import math
import os
import re
import threading
import time
import types
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday_one import applicability, decision_facts, forms, host_changes, library_use, methods, monitor_dry, plan_diagnosis, plan_replay, practice_signals, run_texts, submissions, verdict_findings
from friday_one.channel import CallContext, Refusal, ToolSet
from friday_one.methods import motion as motion_options

TOOL_NAMES = ("status", "check", "practice", "submit", "wait", "run_view", "doc")
DOCS = Path(__file__).resolve().with_name("docs")
STATE_DIR = "actor"
STATE_FILE = "state.json"
DEFAULT_WAIT_S = 240.0
TEXT_CHARS = 24_000  # about 8,000 tokens: the cap of one tool text (design §4)
TICKET_CHARS = 100  # kept free for the line that names a result's ticket
PAGE_ITEMS = 40
ANSWERS = ("met", "violated", "undetermined")
REPEATED_CHECK = "Repeated: the last {n} refusals of the check were for these reasons, line numbers aside."
REPEATED_RUN = "Repeated: from this start, {runs} ended in the same way: the same steps with the same judgements and accounts, numbers aside."
REPLAYED = "Searches of these files made again on facts your runs observed at their start (nothing is executed; a sequence found is no promise that its steps succeed):"
GRANTED = "This run got further than every run before it in this stage: one more practice run is granted ({n} of {most})."
GRANTS_MOST = 3  # practice runs `actor.practice_allocation: progress` grants in a stage at most
WITHHELD = "The Host withheld this result: it held words that may not reach you. Nothing of it is shown; the Host has recorded why."
_LOCK = threading.RLock()
_RUNNING: dict[str, threading.Thread] = {}  # tickets of this process still running, by conversation and id (:func:`_key`)
_THREADS: dict[str, threading.Thread] = {}  # the thread of every ticket of this process, kept after it ends (its runs' gate waits)
_GATE_NOTED: dict[str, dict[str, float]] = {}  # by ticket: what the calls noted of its run's gate wait, and up to when
_GATE_LOCK = threading.Lock()
_CLAIMS: dict[str, threading.Lock] = {}  # by conversation (its host directory): a run being started
_LABEL = re.compile(r"[^a-z0-9]+")


# ------------------------------------------------------------------------------------------------ the program's API
_API_CACHE: dict[str, Any] = {}

# Short texts for the public tools whose own documentation is empty, written from the data classes they return.
_SHORT = {
    "crop_point_cloud": "The points of `point_cloud` inside the axis-aligned box from `lower_xyz` to `upper_xyz` (metres, the cloud's frame), as a `PointCloud`.",
    "estimate_geometry": "An oriented box around the points: `ObjectGeometry` with `pose` (centre and orientation, the cloud's frame), `extents` (metres, along the box's own axes) and `point_count`.",
    "generate_grasps": "Grasp candidates for the masked thing seen by `camera_name`: a `GraspSet` (`ok`, `grasps`, `error`). The backend may be absent on a host; then `ok` is false with the code `unsupported`.",
    "get_observation": "The current `Observation`: `cameras` by name (each with `rgb`, `depth_m`, `intrinsics`, `camera_pose`, `frame`), `robot_state`, `task_context`, `timestamp_s`.",
    "libero.get_controller_metadata": "A mapping that describes the controller of the benchmark's robot.",
    "libero.get_task_metadata": "A mapping that describes the task as the benchmark states it.",
    "localize_object": "`segment_text` on one camera, its first mask projected to points and boxed: a `LocalizationResult` (`ok`, `geometry`, `segmentation`, `point_cloud`, `error`).",
    "mask_to_point_cloud": "The depth pixels under `mask` as a `PointCloud` (`points` N x 3 in `target_frame`, `frame`, `colors`).",
    "plan_synchronized_motion": "A plan for several arms at once, by arm name: a `SynchronizedPlanResult`. This robot has one arm, `primary`.",
    "segment_points": "Masks of what lies under the pixel points `points_px` (N x 2, x then y) in `camera_name`'s image: a `SegmentationSet` (`ok`, `segmentations`, `error`).",
    "segment_text": "Masks of what the text names in `camera_name`'s image, best first: a `SegmentationSet` (`ok`, `segmentations` each with `mask`, `label`, `score`, `box_xyxy`; `error`).",
    "select_grasp": "One candidate of a `GraspSet`: `strategy` `top_down` or `highest_score`; None when the set is not ok.",
    "solve_ik": "Joint positions that put the hand at `target_pose`: an `IKResult` (`ok`, `joint_positions`, `error`).",
}


def public_api(ctx: Any = None) -> tuple[str, tuple[str, ...]]:
    """The documentation of the program's public tools and their names: ``ctx.extra["actor_api"]`` when the Host gives
    it, else generated from the code of the gated LIBERO adapter without starting it (no simulator, no service)."""
    given = getattr(ctx, "extra", {}).get("actor_api") if ctx is not None else None
    if given is not None:
        return str(given[0]), tuple(given[1])
    checks = motion_options.checks_of(getattr(ctx, "campaign", None))
    key = "api" if checks is None else f"api {json.dumps(checks, sort_keys=True)}"  # the options of the motion tools change their texts
    if key not in _API_CACHE:
        from friday_agent import api
        from friday_agent.adapters.libero_gated import GatedLiberoAdapter
        from friday_agent.motion_options import canonical

        shell = object.__new__(GatedLiberoAdapter)  # only the class's own methods and their documentation are read
        shell._tracking = True
        shell._motion_checks = canonical(checks)
        _API_CACHE[key] = (api.public_api_documentation(shell), tuple(spec.name for spec in api.public_tool_specs(shell)))
    return _API_CACHE[key]


def api_sections(documentation: str) -> tuple[str, dict[str, str]]:
    """The language part of the documentation and one section per tool (its heading line and text)."""
    head, _, tools = documentation.partition("\n# Public tools of a program\n")
    sections: dict[str, str] = {}
    for block in re.split(r"\n(?=## )", "\n" + tools):
        block = block.strip("\n")
        if not block.startswith("## "):
            continue
        name = block[3:].split("(", 1)[0].strip()
        text = block
        if name in _SHORT and "(no description)" in text:
            text = text.replace("(no description)", _SHORT[name])
        elif name in _SHORT and len(text.splitlines()) <= 2:
            text = text + "\n\n" + _SHORT[name]
        sections[name] = text
    return head.strip(), sections


# ------------------------------------------------------------------------------------------------ documentation
def _page(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


def _kit_dir(ctx: Any) -> Path:
    """The kit of the conversation's campaign (``actor.kit_log``); without a conversation, the kit of 1.0."""
    return submissions.KIT_DIR if ctx is None else submissions.kit_dir_of(ctx.campaign)


def kit_page(name: str | None = None, kit_dir: Path = submissions.KIT_DIR) -> str:
    """``kit`` (every kit function, its signature and first line, and what the kit reserves) or ``kit:<name>`` (its documentation and source)."""
    functions = submissions.kit_functions(kit_dir)
    if name is None:
        lines = ["# The kit", "", "Functions every program has, ahead of its own text (do not define a `kit_` name; copy one under your own name to change it).", ""]
        current = None
        for item in functions:
            if item["file"] != current:
                current = item["file"]
                lines += ["", f"## {current}"]
            lines.append(f"- `{item['signature']}`: {item['summary']}")
        for reserved in submissions.kit_reserved(kit_dir):
            lines += ["", f"`{reserved}`, the log behind `kit_note` and `kit_notes`, is the kit's alone: a program that names it is refused, also in a copy of one of the two under your own name."]
        return "\n".join(lines).strip() + "\n"
    found = next((item for item in functions if item["name"] == name), None)
    if found is None:
        raise KeyError(name)
    return f"# {found['signature']}\n\nkit/{found['file']}\n\n```python\n{found['source']}\n```\n"


def tool_table(tools: ToolSet) -> str:
    """The Host tools of the conversation, one line each: name, arguments, description."""
    lines = []
    for described in tools.describe():
        schema = described.get("inputSchema") or {}
        required = set(schema.get("required") or ())
        arguments = ", ".join(f"{key}" + ("" if key in required else "?") for key in (schema.get("properties") or {}))
        lines.append(f"- `{described['name']}({arguments})`: {described['description']}")
    return "\n".join(lines)


def api_signatures(ctx: Any = None) -> str:
    """One line per public tool of a program: its signature as the documentation heads it."""
    _language, sections = api_sections(public_api(ctx)[0])
    return "\n".join(f"- `{text.splitlines()[0][3:].strip()}`" for text in sections.values())


def doc_pages(ctx: Any = None) -> list[str]:
    """The names of the pages ``doc`` gives."""
    _language, sections = api_sections(public_api(ctx)[0])
    fixed = ["language", "skill_model", "planner", "monitor", "kit"]
    return fixed + [f"api:{name}" for name in sections] + [f"kit:{item['name']}" for item in submissions.kit_functions(_kit_dir(ctx))]


def _skill_model_page(ctx: Any) -> str:
    """The page of the declaration; under ``curator.skill_form: ports`` with the paragraph on a library skill that reads its facts through ports, under
    ``actor.library_because: optional`` with the one on the sentence a skill may hold."""
    ports = ctx is not None and methods.value(ctx.campaign, "curator.skill_form") == "ports"
    said = ctx is not None and option(ctx, "library_because") == "optional"
    return _page("actor_page_skill_model.md") + ("\n" + _page("actor_option_skill_ports.md") if ports else "") + ("\n" + _page("actor_option_library_because.md") if said else "")


def _alternatives(ctx: Any) -> str:
    """The text of ``actor.alternatives: said``, with the bounds of the campaign file the Actor's programs are frozen with. Every sentence
    is one of the planner as it is (``tests/unit/test_one_alternatives.py`` holds those that can be tried to it)."""
    # What an entry of ``history`` holds ends with `judgement`, as the planner writes it. When an entry says more (whether the step sent a
    # control step, what a solver refused in it), the sentence of the page that lists its keys says so too.
    # The text states what the planner and the tools do and says nothing of what to build from it: not that an earlier skill can predict the fact a
    # later condition reads, and not that a skill can restore what an earlier one needs (a way back). Finding these is the Actor's. Nor does it say
    # that `unknown` lowers an estimate: of a predicted fact without records `holds` lowers it more
    # (``test_of_a_predicted_fact_without_records_unknown_weighs_more_than_holds``).
    freezer = (getattr(ctx, "extra", None) or {}).get("freeze")
    if freezer is None:
        raise ValueError("the bounds of the campaign's planner are not known here: the page cannot state them")
    bounds = freezer.bounds
    # ``Planner.search`` and, after `validate`, ``Planner._settle``; neither makes one when it would ask for no more than the first.
    second = (f"A second pass, over the\nfirst {bounds.max_candidates}, is made only when the first leaves no sequence, when the estimate of the one it would take is below a bound\n"
              "of the planner, or when `validate` was asked of every first step and validated none.") if bounds.max_candidates > bounds.initial_candidates else "A search makes no\nsecond pass."
    filled = {"first": bounds.initial_candidates, "second": second, "revisions": bounds.max_revisions, "attempts": bounds.max_execution_attempts}
    text = _page("actor_option_alternatives.md")
    for name, value in filled.items():
        text = text.replace("{" + name + "}", str(value))
    return text


# What `friday_agent.isolation.loading.check_tree` refuses of a source beside what the generated page says, in the words of its refusals
# (`FORMAT_REFUSED`, `INTERPRETER_REFUSED`); tests/unit/test_source_validation.py asks every half of it of the check.
LANGUAGE_REFUSALS = (
    "`.format` and `.format_map` are allowed only on a text written out at that place whose fields take no attribute and no index (`{0.x}`, `{0[x]}`); an f-string says the same.\n"
    "The attributes that lead to the interpreter that runs the source are refused by name, whatever they are taken of: `gi_frame`, `f_back`, `tb_frame`, `co_consts`, `cell_contents` and the like."
)


def doc_text(page: str, ctx: Any = None, tools: ToolSet | None = None) -> str:
    """One page of documentation; ``KeyError`` for a name that is none."""
    if page in ("", "index"):
        return "Pages: " + ", ".join(doc_pages(ctx)) + "\n"
    if page == "language":
        language, _ = api_sections(public_api(ctx)[0])
        return language.rstrip("\n") + "\n" + LANGUAGE_REFUSALS + "\n\nEvery program also has the kit ahead of its own text: see `kit`.\n"
    if page == "skill_model":
        return _skill_model_page(ctx)
    if page == "planner":
        late, alternatives = (ctx is not None and option(ctx, name) == "said" for name in ("late_values", "alternatives"))
        staged = ctx is not None and methods.value(ctx.campaign, "evidence.attribution") == applicability.STAGED
        return (_page("actor_page_planner.md") + ("\n" + _page("actor_option_attribution.md") if staged else "")
                + ("\n" + _page("actor_option_late_values.md") if late else "") + ("\n" + _alternatives(ctx) if alternatives else ""))
    if page == "monitor":
        source, spec = submissions.kit_monitor()
        return (_page("actor_page_monitor.md") + "\n## The kit's skeleton (refused handed over unchanged)\n\n```python\n" + source.rstrip()
                + "\n```\n\n```json\n" + json.dumps(spec, indent=1, ensure_ascii=False) + "\n```\n")
    if page == "kit":
        return kit_page(kit_dir=_kit_dir(ctx))
    if page.startswith("kit:"):
        return kit_page(page[4:], _kit_dir(ctx))
    if page.startswith("api:"):
        _language, sections = api_sections(public_api(ctx)[0])
        name = page[4:]
        if name not in sections:
            raise KeyError(page)
        return sections[name] + "\n"
    if page.startswith("tool:") and tools is not None:
        described = next((item for item in tools.describe() if item["name"] == page[5:]), None)
        if described is None:
            raise KeyError(page)
        return json.dumps(described, indent=1) + "\n"
    raise KeyError(page)


def budgets_text(campaign: Any, stage: str) -> str:
    """The budgets of a stage as the start text states them."""
    if stage == "develop":
        first = campaign.develop_allowance(0)
        more = campaign.quotas["per_revision"]
        return (f"Verdict runs: {campaign.verdicts_allowed()} at most (the first and up to {int(campaign.budgets['first']['revisions'])} revisions), from the registered start. "
                f"Practice runs: {first['practice_runs']}, control steps in all: {first['control_steps']}; each verdict that leads to a revision adds "
                f"{int(more['practice_runs'])} practice runs and {int(more['control_steps'])} control steps; unused ones carry over. "
                f"An episode ends at {campaign.episode_max_steps()} control steps.")
    told = campaign.challenge_allowance()
    return (f"One submission: `submit` freezes your files and the Host runs them from the starts a revision is retested on. "
            f"Practice runs: {told['practice_runs']}, control steps in all: {told['control_steps']}. "
            f"An episode ends at {campaign.episode_max_steps()} control steps.")


def start_text(ctx: Any, tools: ToolSet) -> tuple[str, str]:
    """The two texts a conversation starts with: the system text and the task text (template filled)."""
    system = verdict_findings.system_text(getattr(ctx, "campaign", None), _page("actor_system.md"))
    task = _page("actor_task.md")
    instruction = ctx.campaign.instruction(ctx.task) if hasattr(ctx.campaign, "instruction") else str(ctx.task)
    from friday_agent import quality_principles

    definition = (getattr(ctx.campaign, "task_definitions", None) or {}).get(ctx.task) or {}
    principles = quality_principles.block(tuple(definition.get("preferences") or ()), version=int((ctx.extra or {}).get("principles_version", 2)))
    filled = (task.replace("{instruction}", instruction).replace("{principles}", principles).replace("{budgets}", budgets_text(ctx.campaign, ctx.stage))
              .replace("{tools}", tool_table(tools)).replace("{api}", api_signatures(ctx)).replace("{kit}", kit_page(kit_dir=_kit_dir(ctx)).split("\n", 3)[-1].strip())
              .replace("{skill_model}", _skill_model_page(ctx).split("\n", 1)[1].strip()))
    if option(ctx, "early_draft"):
        filled = filled.rstrip("\n") + "\n\n" + _page("actor_option_early_draft.md")
    return system, filled


# ------------------------------------------------------------------------------------------------ freezing
@dataclasses.dataclass
class Freezer:
    """How a submission is frozen before its verdict run: ``submissions.freeze`` with the plan the formal run is planned with."""

    where: Any  # rehearsal.Places of the run root
    seed_plan: Any  # libero_episode.EpisodePlan with the campaign's limits and execution fields
    bounds: Any  # isolation.planner.Bounds of the campaign
    hasher: Callable[[Any], str] | None = None  # None: development.bundle_hash_of_plan (needs the Host's simulator)
    by: str = "friday_one.tools_actor"

    def __call__(self, submission_dir: Path, label: str, note: str = "a submission of the Actor, before its verdict run") -> dict[str, Any]:
        from friday_agent import development

        try:
            return submissions.freeze(self.where, submission_dir, label, seed_plan=self.seed_plan, bounds=self.bounds, by=self.by, note=note, hasher=self.hasher)
        except FileExistsError:
            return json.loads(development._frozen(self.where, label).read_text(encoding="utf-8"))


def freezer_of(run_root: Path | str, campaign: Mapping[str, Any], plan_name: str, *, hasher: Callable[[Any], str] | None = None,
               motion_checks: Mapping[str, str] | None = None) -> Freezer:
    """A :class:`Freezer` whose plan is made as ``episodes.plan_of`` makes a formal run's (the campaign file of the runner, and its ``motion_checks``)."""
    from friday_agent import development
    from friday_agent.isolation.planner import Bounds
    from friday_agent.libero_episode import plans
    from friday_agent.rehearsal import Places

    seed_plan = dataclasses.replace(plans()[plan_name], **development.episode_limits(campaign))
    seed_plan = dataclasses.replace(seed_plan, **development.execution_fields(campaign), motion_checks=motion_checks)
    root = Path(run_root)
    return Freezer(where=Places(root=root, config=root / "config-not-used"), seed_plan=seed_plan, bounds=Bounds.from_mapping(campaign["skill_search"]["bounds"]), hasher=hasher)


# ------------------------------------------------------------------------------------------------ state
def _state_path(ctx: Any) -> Path:
    return Path(ctx.host) / STATE_DIR / STATE_FILE


def _empty_state(ctx: Any) -> dict[str, Any]:
    return {"task": ctx.task, "stage": ctx.stage, "practice_runs": 0, "control_steps": 0, "verdicts": [], "invalid_verdict_runs": 0,
            "submissions": [], "runs": {}, "tickets": {}, "checks": {"passed": 0, "refused": 0}, "check_log": [], "sessions": 0, "written": {}}


def load_state(ctx: Any) -> dict[str, Any]:
    path = _state_path(ctx)
    if not path.is_file():
        return _empty_state(ctx)
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("stage") != ctx.stage:  # a new stage of the same conversation: the run and check counts start again, the runs stay held;
        # the closing counts of the stage before are kept in its ``earlier`` entry (``checks``: {passed, refused} of that stage), and the log
        # of single checks goes on: its rows name their stage (one written without it is of the stage before)
        state ={**_empty_state(ctx), "runs": state.get("runs", {}), "sessions": state.get("sessions", 0), "written": state.get("written", {}),
                 "check_log": [{"stage": state.get("stage"), **row} for row in state.get("check_log") or ()],
                 "earlier": [*state.get("earlier", []), {key: state.get(key) for key in ("stage", "practice_runs", "control_steps", "verdicts", "submitted", "checks")}]}
    return state


def save_state(ctx: Any, state: Mapping[str, Any]) -> None:
    path = _state_path(ctx)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
    temporary.write_text(json.dumps(state, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _turn(ctx: Any) -> int | None:
    """The number of the turn the conversation is in, in its stage, from the task's log (``turn:<role>:<stage>:<n>``); None without one."""
    events = getattr(ctx, "events", None)
    prefix = f"turn:{ctx.role}:{ctx.stage}:"
    started = events.state().steps if hasattr(events, "state") else ()
    return max((int(sid[len(prefix):]) for sid in started if sid.startswith(prefix) and sid[len(prefix):].isdigit()), default=None)


def in_order(state: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The runs of a conversation in the order they were given to it. The state is saved with its keys in the order of the alphabet,
    so each run has its number (``order``); one of a state written before that has none and comes first."""
    return sorted(state["runs"].items(), key=lambda item: item[1].get("order") or 0)


def _order(state: Mapping[str, Any], name: str) -> int:
    held = (state["runs"].get(name) or {}).get("order")
    return held or 1 + max((run.get("order") or 0 for run in state["runs"].values()), default=0)


def _version(submission: Path) -> str | None:
    """The version a submission is: its files as the Actor wrote them, whatever directory holds them. A verdict run of unchanged files has a
    directory of its own and is the same version. The files as they run do not tell that: between two submissions the Host writes into them what
    the runs held by then show (the evidence of the declaration, ``forms.complete_model``; the sources of the monitor's numbers, ``forms.complete_monitor``)."""
    digest = hashlib.sha256()
    try:
        for name in submissions.HANDS_OVER:  # a submission has all four (``submissions.write``)
            digest.update(name.encode() + b"\0" + (submission / "actor_in" / name).read_bytes() + b"\0")
    except OSError:
        return None
    return digest.hexdigest()


def _look_record(ctx: Any) -> Path | None:
    """The public record of the Host's look of the registered start (the step ``machine:look`` of the task's log): short, and with every
    recorded array, where a run keeps the images of some steps and only the digest of the others."""
    events = getattr(ctx, "events", None)
    told = events.state().outputs("machine:look") if hasattr(events, "state") else None
    directory = ((told or {}).get("run") or {}).get("directory")
    return Path(directory) if directory and (Path(directory) / "record.jsonl").is_file() else None


def revisions_of(state: Mapping[str, Any]) -> int:
    return sum(1 for verdict in state.get("verdicts", ()) if verdict.get("judgement") == "revise")


def allowance(ctx: Any, state: Mapping[str, Any]) -> dict[str, int]:
    """Practice runs, control steps and verdict runs of this stage now (the registered numbers, never the model's)."""
    campaign = ctx.campaign
    if ctx.stage == "develop":
        told = campaign.develop_allowance(revisions_of(state))
        verdicts = campaign.verdicts_allowed()
    else:
        told = campaign.challenge_allowance()
        verdicts = int((ctx.extra or {}).get("verdicts", 1))
    more = granted(ctx)
    return {"practice_runs": int(told["practice_runs"]) + more["runs"], "control_steps": int(told["control_steps"]) + more["steps"], "verdict_runs": int(verdicts)}


def granted(ctx: Any) -> dict[str, int]:
    """What ``actor.practice_allocation`` granted in this stage: the ``practice_granted`` events of the task's log, the one
    count (the machine's guard reads the same events, ``HostEpisodes.allowance``); nothing under the registered allocation."""
    if option(ctx, "practice_allocation") != "progress" or not hasattr(getattr(ctx, "events", None), "read"):
        return {"runs": 0, "steps": 0}
    return practice_signals.granted(ctx.events.read(), ctx.stage)


def option(ctx: Any, name: str) -> Any:
    """The value of the option ``actor.<name>`` in the campaign of this conversation."""
    return methods.value(ctx.campaign, f"actor.{name}")


def left(ctx: Any, state: Mapping[str, Any]) -> dict[str, int]:
    given = allowance(ctx, state)
    return {
        "practice_runs": given["practice_runs"] - int(state["practice_runs"]),
        "control_steps": given["control_steps"] - int(state["control_steps"]),
        "verdict_runs": given["verdict_runs"] - len(state["verdicts"]),
    }


def closed(state: Mapping[str, Any]) -> str | None:
    """``frozen`` or ``stopped`` once a verdict closed the first program's stage, ``submitted`` once a challenge revision
    was frozen for the Host's retests; None while the stage is open."""
    if state.get("submitted"):
        return "submitted"
    last = state["verdicts"][-1]["judgement"] if state.get("verdicts") else None
    return last if last in ("frozen", "stopped", "done") else None


def undelivered(ctx: Any) -> list[dict[str, Any]]:
    """Results of finished tickets not yet given to the model, marked as given (the Host resumes the conversation with them)."""
    with _LOCK:
        state = load_state(ctx)
        found = [dict(ticket) for ticket in state["tickets"].values() if ticket.get("status") == "done" and not ticket.get("delivered")]
        for ticket in found:
            state["tickets"][ticket["id"]]["delivered"] = True
        if found:
            save_state(ctx, state)
    return found


def _monitor_thresholds(submission: Path) -> dict[str, int] | None:
    """The sources of a submission's monitor numbers as its forms record counts them: ``{shown, stated_not_shown}``."""
    try:
        told = json.loads((Path(submission) / "forms.json").read_text(encoding="utf-8")).get("monitor_sources")
    except (OSError, ValueError):
        return None
    return {"shown": int(told["shown"]), "stated_not_shown": int(told["stated_not_shown"])} if isinstance(told, Mapping) else None


def cut(text: str) -> str:
    """A tool text at most :data:`TEXT_CHARS` long, saying where it was cut."""
    return text if len(text) <= TEXT_CHARS else text[:TEXT_CHARS] + f"\n[cut at {TEXT_CHARS} characters: ask for a smaller part]"


def _key(ctx: Any, ticket_id: str) -> str:
    return f"{Path(ctx.host).resolve()}::{ticket_id}"


LOST = "The run of this ticket was interrupted when the Host restarted. It was not charged; run it again."


def _settle(ctx: Any, state: dict[str, Any]) -> bool:
    """A ticket that was running in a process that is gone. The Host's record of its run is the one count: a run done
    there (made, or adopted at a recovery) is taken as the ticket's thread would have taken it, and the ticket says it
    was completed (``recovered``); only a run the Host holds no completed record of is lost, never charged, run again."""
    settled = False
    for ticket in state["tickets"].values():
        if ticket.get("status") != "running" or _key(ctx, ticket["id"]) in _RUNNING:
            continue
        found = _host_run(ctx, ticket["id"]) if ticket.get("kind") in ("practice", "submit") else None
        if found is None:
            ticket.update(status="done", lost=True, text=LOST)
        else:
            run, verdict, outputs = found
            if ticket["kind"] == "practice":
                text = _take_practice(ctx, state, run, Path(str(ticket.get("submission") or "")), outputs.get("charged"), recovered=True)
            else:
                record = dict(ticket.get("record") or {})
                entry, remaining, digest = _take_verdict(ctx, state, run, verdict, record)
                events = getattr(ctx, "events", None)
                told = list(events.read()) if hasattr(events, "read") else []
                if entry is not None and not any(event.get("kind") == "actor_verdict" and event.get("run") == entry["run"] for event in told):
                    _event(ctx, "actor_verdict", **entry)  # once: the thread may have written it before the kill
                if entry is not None and not any(event.get("kind") == library_use.EVENT and event.get("run") == entry["run"] for event in told):
                    _library_use(ctx, record, run)  # the kill may have come between the two
                text = _verdict_text(ctx, run, verdict, entry, record, remaining, digest, state)
            ticket.update(status="done", recovered=True, text=text, ended=time.time())
        settled = True
    return settled


def _note_gate(ctx: Any, ticket_id: str, ticket: Mapping[str, Any], call: CallContext) -> None:
    """Note on ``call`` (``gpu_wait_s``) the seconds of its own time the ticket's run waited at the GPU gate: a turn's
    wall clock leaves them out (:mod:`friday_one.sessions`), as each call ends. The calls of a ticket claim disjoint
    spans of time, and their notes together never pass what the run waited (:func:`friday_one.episodes.gate_seconds`,
    read while the run waits). Episodes that do not tell the wait as it goes: the run's own ``gpu_wait_s`` once it is
    done, noted once, at most the call's own time."""
    from friday_one.episodes import gate_seconds

    key, now = _key(ctx, ticket_id), time.time()
    with _GATE_LOCK:
        noted = _GATE_NOTED.setdefault(key, {"until": 0.0, "seconds": 0.0})
        since = max(float(call.started), noted["until"])
        told = gate_seconds(_THREADS.get(key), since, now)
        if told is not None:
            seconds = min(told[0], told[1] - noted["seconds"])
        else:
            waited = ticket.get("gpu_wait_s") if ticket.get("status") == "done" else None
            seconds = min(float(waited) - noted["seconds"], now - since) if isinstance(waited, (int, float)) else 0.0
        seconds = math.floor(max(0.0, seconds) * 1000.0) / 1000.0
        noted["until"], noted["seconds"] = max(noted["until"], now), noted["seconds"] + seconds
    if seconds > 0:
        call.note(gpu_wait_s=seconds)


def _host_run(ctx: Any, ticket_id: Any) -> tuple[Any, Any, dict[str, Any]] | None:
    """The Host's done record of the run made for ticket ``ticket_id`` (``HostEpisodes.ticket_run``), or None (episodes
    that keep none: the run is read as it ends)."""
    finder = getattr(getattr(ctx, "episodes", None), "ticket_run", None)
    if ticket_id is None or not callable(finder):
        return None
    return finder(str(ticket_id))


def _ticket_option(function: Any, ticket: Any) -> dict[str, Any]:
    """``{"ticket": ticket}`` for episodes whose runs take the ticket they are made for, else nothing."""
    try:
        parameters = inspect.signature(function).parameters
    except (TypeError, ValueError):
        return {}
    takes = "ticket" in parameters or any(item.kind is inspect.Parameter.VAR_KEYWORD for item in parameters.values())
    return {"ticket": str(ticket)} if takes and ticket is not None else {}


BESIDE = "This run beside the earlier ones from the same start:"
HELD_BEFORE = "- {step} did what it predicted in {run} and not in this run. {changed}"
CHANGED = "Changed for this skill between the two versions: {parts}."
UNCHANGED = "Nothing changed for this skill between the two versions."
NOT_YET = "- {step} has not done what it predicted in {n} versions in a row ({runs})."


def _changed_for(skill: str, before: Path, after: Path) -> str:
    """What changed for one skill between two versions, in a sentence; "" when the files do not say."""
    try:
        told = changed_between(before, after)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    if skill in told["added"] or skill in told["removed"]:
        return ""
    parts = [*(told["changed"].get(skill) or ()), *(f"{part} (shared by every skill)" for part in told.get("model_level") or ())]
    return CHANGED.format(parts=", ".join(parts)) if parts else UNCHANGED


def _beside(ctx: Any, state: Mapping[str, Any], name: str) -> list[str]:
    """What a run says together with the earlier ones from its start, when the option ``actor.run_history`` tells it."""
    if option(ctx, "run_history") != "steps" or name not in state["runs"]:
        return []
    runs = dict(in_order(state))
    found = run_texts.across(name, runs)
    lines = [HELD_BEFORE.format(step=run_texts.named(row["step"]), run=row["run"], changed=_changed_for(row["step"]["skill"], Path(runs[row["run"]]["submission"]), Path(runs[name]["submission"]))).rstrip()
             for row in found["held_before"]]
    lines += [NOT_YET.format(step=run_texts.named(row["step"]), n=row["versions"], runs=", ".join(row["runs"])) for row in found["not_yet"]]
    return [BESIDE, *lines] if lines else []


def _hold_run(ctx: Any, state: dict[str, Any], run: Any, submission: Path, kind: str, digest: Mapping[str, Any]) -> None:
    state["runs"][run.name] = {"kind": kind, "directory": str(run.directory), "submission": str(submission), "start": dataclasses.asdict(run.start), "monitor": _monitor_health(digest),
                               "valid": getattr(run, "valid", None),  # read where runs other than verdict runs count (``evidence.sources``)
                               "order": _order(state, run.name), "files": _version(submission), "steps": run_texts.steps_of(digest), "goal_observed": practice_signals.signature(digest)["met"]}
    for row in run_texts.across(run.name, dict(in_order(state)))["held_before"]:
        _event(ctx, "actor_step_lost", run=run.name, skill=row["step"]["skill"], roles=row["step"]["roles"], held_in=row["run"])
    frames = getattr(ctx, "frames", None)
    if frames is not None:
        try:
            frames.permit(run)
        except ValueError:
            pass  # a run without a public record has no frames to see


def _event(ctx: Any, kind: str, **fields: Any) -> None:
    append = getattr(ctx.events, "append", None) if getattr(ctx, "events", None) is not None else None
    if append is not None:
        append(kind, role="actor", task=ctx.task, stage=ctx.stage, **fields)


def _take_practice(ctx: Any, state: dict[str, Any], run: Any, submission: Path, charged: Mapping[str, Any] | None, *, recovered: bool = False) -> str:
    """A practice run taken into the conversation's state (counted, held) and the text of its ticket. ``charged``: what the
    Host's record charged (``{runs, steps}``), the one count when the episodes keep one; else read from the run. A run
    the state holds already (its thread took it and a kill came before its ticket was done) is not counted again."""
    from friday_one.episodes import public_digest

    digest = public_digest(run)
    if (state["runs"].get(run.name) or {}).get("kind") == "practice":  # taken by the ticket's thread before a kill: counted already
        charged = {"runs": 1, "steps": 0} if charged is None else charged
    elif charged is None:
        made = run.summary is not None
        steps = int((digest.get("steps") or {}).get("charged") or (digest.get("steps") or {}).get("count") or 0) if made else 0
        charged = {"runs": 1 if made else 0, "steps": steps}
    if (state["runs"].get(run.name) or {}).get("kind") != "practice":
        state["practice_runs"] += int(charged["runs"])
        state["control_steps"] += int(charged["steps"])
        _hold_run(ctx, state, run, submission, "practice", digest)
    said = _signal(ctx, state, run.name, digest, counted=bool(int(charged["runs"])))
    remaining = left(ctx, state)
    how = " (interrupted: not charged)" if not int(charged["runs"]) else (" (completed and charged before the Host restarted)" if recovered else "")
    head = f"Practice run {run.name}{how}. Left in this stage: {remaining['practice_runs']} practice runs, {remaining['control_steps']} control steps."
    head = "\n".join([head, *_host_changed(ctx, run), *said, *_beside(ctx, state, run.name)]) + "\n"
    return head + digest_text(digest, beside=_counted(ctx, run.directory, digest) + _no_plan(ctx, run.directory, submission), head=len(head), lists=str(option(ctx, "frame_lists")))


def _host_changed(ctx: Any, run: Any) -> list[str]:
    """Of a practice run from a scene that asks the Host for a change during the run: whether it came (option ``proposer.revision_account``)."""
    change = host_changes.told(run) if methods.value(ctx.campaign, "proposer.revision_account") == "full" else None
    return [] if change is None else [host_changes.sentence(run.name, change)]


def _signal(ctx: Any, state: dict[str, Any], name: str, digest: Mapping[str, Any], *, counted: bool) -> list[str]:
    """Keep with a practice run what it newly showed (:mod:`friday_one.practice_signals`), grant a run where the option
    says so, and give the sentences the option ``actor.repeats`` tells of it."""
    held = state["runs"].get(name)
    if held is None or not counted:
        return []
    earlier = [(other, item) for other, item in state["runs"].items() if other != name and item.get("stage") == ctx.stage and item.get("signature")]
    new = held.get("signature") is None
    if new:
        found = practice_signals.signature(digest)
        same = [] if found["met"] else practice_signals.alike(found, held["start"], earlier)
        held.update(stage=ctx.stage, signature=found, same_as=same)
        if same:
            _event(ctx, "actor_run_repeated", run=name, same_as=same, repeat=len(same) + 1)
    lines = [REPEATED_RUN.format(runs=", ".join([*held["same_as"], name]))] if held.get("same_as") and option(ctx, "repeats") != "counted" else []
    if new and option(ctx, "practice_allocation") == "progress" and hasattr(getattr(ctx, "events", None), "read"):
        before, room = granted(ctx), left(ctx, state)
        if room["practice_runs"] <= 0 and before["runs"] < GRANTS_MOST and practice_signals.advanced([*[item["signature"] for _other, item in earlier], held["signature"]]):
            steps = max(0, int(ctx.campaign.episode_max_steps()) - max(0, room["control_steps"]))
            _event(ctx, practice_signals.GRANTED, runs=1, steps=steps, run=name)
            lines.append(GRANTED.format(n=before["runs"] + 1, most=GRANTS_MOST))
    return lines


def _no_plan(ctx: Any, record: Path | str, submission: Path) -> str:
    """Why the planner of a run ended without a sequence, when the option ``actor.plan_diagnosis`` tells it: read from the
    run's public record and the files that ran. "" otherwise, and when the record does not say."""
    if option(ctx, "plan_diagnosis") == "off":
        return ""
    try:
        program, model = submissions.running(submission)
        found = plan_diagnosis.diagnose(forms.planner_rows(record), program=program, model=json.loads(model))
    except (OSError, ValueError, KeyError, TypeError):
        return ""  # a diagnosis is beside the result: what it cannot read keeps nothing from the Actor
    return "" if found is None else plan_diagnosis.text(found) + "\n"


def _counted(ctx: Any, record: Path | str, digest: Mapping[str, Any]) -> str:
    """What the option ``actor.repeats`` tells of one run from its own public record (:func:`friday_one.practice_signals.counts`): "" at its
    default, and where every count is zero."""
    from friday_one import report

    if option(ctx, "repeats") == "counted":
        return ""
    lines = practice_signals.counts(digest, report.public_rows(record) or (), forms.planner_rows(record))
    return "".join(line + "\n" for line in lines)


def _take_verdict(ctx: Any, state: dict[str, Any], run: Any, verdict: Any, record: Mapping[str, Any]) -> tuple[dict[str, Any] | None, dict[str, int], dict[str, Any]]:
    """A verdict run taken into the conversation's state: held; a valid one judged and counted (``entry``, None for a run
    that is not valid); what is left; the run's public digest. A run taken already is given back as it was taken."""
    from friday_agent.cycle_four import first_judgement, trial_reading
    from friday_one.episodes import public_digest

    digest = public_digest(run)
    taken = next((entry for entry in state["verdicts"] if entry.get("run") == run.name), None)
    if taken is not None or (not verdict.valid and run.name in state["runs"]):  # taken by the ticket's thread before a kill
        return taken, left(ctx, state), digest
    _hold_run(ctx, state, run, Path(str(record.get("submission") or "")), "formal", digest)
    if not verdict.valid:
        state["invalid_verdict_runs"] += 1
        return None, left(ctx, state), digest
    primary = bool(verdict.completed) and all(verdict.principles.get(key) == "met" for key in ("principle_1", "principle_2"))
    if ctx.stage == "develop":
        judgement = first_judgement(valid=True, primary=primary, revisions=revisions_of(state), limit=int(ctx.campaign.budgets["first"]["revisions"]))
    else:
        judgement = "frozen" if primary else ("revise" if len(state["verdicts"]) + 1 < allowance(ctx, state)["verdict_runs"] else "done")
    reading = trial_reading(predicted=record.get("expect"), completed=bool(verdict.completed),
                            answers={"1": verdict.principles.get("principle_1"), "2": verdict.principles.get("principle_2")},
                            executed={}, exercises=(), signs=())
    entry = {"n": record.get("n"), "run": run.name, "label": record.get("label"), "valid": True, "completed": verdict.completed, "principles": dict(verdict.principles),
             "judgement": judgement, "prediction_held": reading.get("prediction_held"), "differs_in": reading.get("differs_in")}
    state["verdicts"].append(entry)
    return entry, left(ctx, state), digest


def _met(verdict: Mapping[str, Any]) -> bool:
    """Whether a verdict the conversation holds is the registered outcome, as the step of its run says it (:func:`friday_one.machine.met_of`)."""
    from friday_one.machine import met_of

    return met_of(verdict)


def _library_use(ctx: Any, record: Mapping[str, Any], run: Any) -> None:
    """What a submission with a valid verdict run did with the library, on the Host's record (:mod:`friday_one.library_use`); nothing of it is told here."""
    submission = Path(str(record.get("submission") or ""))
    told = library_use.at_submission(ctx.campaign, {"session_dir": str(submission), "label": record.get("label")}, Path(ctx.host) / "tools.jsonl", run.name,
                                     lambda: forms.planner_rows(run.directory))
    _event(ctx, library_use.EVENT, **told)


def _verdict_text(ctx: Any, run: Any, verdict: Any, entry: Mapping[str, Any] | None, record: Mapping[str, Any], remaining: Mapping[str, int], digest: Mapping[str, Any],
                  state: Mapping[str, Any]) -> str:
    if entry is None:
        head = f"Verdict run {run.name} is not valid: it is not assessed and used no verdict run. Submit again.\n"
        return head + digest_text(digest, beside=_counted(ctx, run.directory, digest), head=len(head), lists=str(option(ctx, "frame_lists")))
    changed = changed_between(Path(record["previous"]), Path(record["submission"])) if record.get("previous") else None
    follows = {"frozen": "accepted: the stage is closed", "revise": "revise: you may submit again", "stopped": "no revision is left: the stage is closed",
               "done": "no verdict run is left: the stage is closed"}
    if ctx.stage != "develop":
        follows["frozen"] = "met from this start: the stage is closed; the Host also runs this version from the registered start"
    told = {
        "verdict": verdict_findings.for_the_actor(getattr(ctx, "campaign", None), run, {"completed": verdict.completed, "principle_1": verdict.principles.get("principle_1"), "principle_2": verdict.principles.get("principle_2")}),
        "what_follows": follows[str(entry["judgement"])],
        "your_expectation_held": entry.get("prediction_held"),
        "differs_in": entry.get("differs_in"),
        "left": dict(remaining),
        "changed_since_the_last_submission": changed,
    }
    head = "\n".join([f"Verdict run {run.name}.", json.dumps(told, indent=1, default=str), *_beside(ctx, state, run.name)]) + "\n"
    return head + digest_text(digest, beside=_counted(ctx, run.directory, digest) + _no_plan(ctx, run.directory, Path(str(record["submission"]))), head=len(head), lists=str(option(ctx, "frame_lists")))


def settle_lost(ctx: Any) -> dict[str, Any]:
    """The state with every ticket of a process that is gone settled as lost (saved when one was); what the stage
    calls when it starts or resumes."""
    with _LOCK:
        state = load_state(ctx)
        if _settle(ctx, state):
            save_state(ctx, state)
        return state


def running(ctx: Any) -> list[str]:
    """Tickets of this conversation whose run is in flight in this process."""
    with _LOCK:
        state = load_state(ctx)
        return [key for key, ticket in state["tickets"].items() if ticket.get("status") == "running" and _key(ctx, key) in _RUNNING]


def join_running(ctx: Any, timeout_s: float) -> list[str]:
    """Wait at most ``timeout_s`` for the runs in flight; the tickets still running after it."""
    deadline = time.monotonic() + max(0.0, timeout_s)
    for ticket_id in running(ctx):
        thread = _RUNNING.get(_key(ctx, ticket_id))
        if thread is not None:
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
    return running(ctx)


def finished(ctx: Any) -> list[dict[str, Any]]:
    """Finished tickets whose result the model was not given, oldest first (nothing is marked: :func:`mark_delivered`)."""
    with _LOCK:
        state = load_state(ctx)
    found = [dict(ticket) for ticket in state["tickets"].values() if ticket.get("status") == "done" and not ticket.get("delivered")]
    return sorted(found, key=lambda ticket: (float(ticket.get("asked") or 0.0), ticket["id"]))


def ticket_texts(ctx: Any, ids: Sequence[str]) -> dict[str, dict[str, Any]]:
    """The tickets ``ids`` as the state holds them (a delivered one too)."""
    with _LOCK:
        state = load_state(ctx)
    return {key: dict(state["tickets"][key]) for key in ids if key in state["tickets"]}


def mark_delivered(ctx: Any, ids: Sequence[str]) -> None:
    """Mark the tickets ``ids`` as given to the model (again: no change)."""
    with _LOCK:
        state = load_state(ctx)
        changed = False
        for key in ids:
            ticket = state["tickets"].get(key)
            if ticket is not None and not ticket.get("delivered"):
                ticket["delivered"] = True
                changed = True
        if changed:
            save_state(ctx, state)


def hand_run(ctx: Any, name: str, directory: Path | str, start: Mapping[str, Any], kind: str = "handed", *, ran: Path | str | None = None, valid: Any = None) -> None:
    """Give the conversation a run it did not ask for (the new run of the frozen program that opens a challenge stage):
    it holds it from now on (``run_view``, its frames, ``start`` of a practice run, the evidence of a ``change``).
    ``ran``: the session of the version it ran, and ``valid``: whether it is valid, for the evidence it may count as
    (``evidence.sources``; nothing else reads the two)."""
    with _LOCK:
        state = load_state(ctx)
        state["runs"][name] = {"kind": kind, "directory": str(directory), "submission": "", "start": dict(start),
                               "order": _order(state, name), **({} if ran is None else {"ran": str(ran)}), **({} if valid is None else {"valid": valid})}
        save_state(ctx, state)
    frames = getattr(ctx, "frames", None)
    if frames is not None:
        try:
            frames.permit(types.SimpleNamespace(name=name, directory=Path(directory)))
        except ValueError:
            pass  # a run without a public record has no frames to see


# ------------------------------------------------------------------------------------------------ the tools
class ActorTools:
    """The handlers of one conversation's tools, over ``ctx``."""

    def __init__(self, ctx: Any, tools: ToolSet) -> None:
        self.ctx = ctx
        self.tools = tools
        self.extra = ctx.extra if isinstance(getattr(ctx, "extra", None), dict) else {}
        self.wait_s = float(getattr(ctx.campaign, "inline_wait_s", DEFAULT_WAIT_S) or DEFAULT_WAIT_S)
        self._local = threading.local()  # the claim a call holds, by the thread of the call

    # ---- helpers
    def _told(self, text: str, *, spent: bool = True) -> str:
        """Every text bound for the Actor passes the leak scan; a hit withholds it."""
        text = cut(text)
        if self.ctx.scan(text):
            raise Refusal(WITHHELD, spent=spent)
        return text

    def _where(self) -> Any:
        from friday_agent.rehearsal import Places

        root = Path(self.ctx.episodes.run_root)
        return Places(root=root, config=root / "config-not-used")

    def _work(self) -> Path:
        return Path(self.ctx.work) / str(self.extra.get("out", ""))

    def _task_text(self) -> str:
        campaign = self.ctx.campaign
        return campaign.instruction(self.ctx.task) if hasattr(campaign, "instruction") else str(self.ctx.task)

    def _tool_names(self) -> tuple[str, ...]:
        return public_api(self.ctx)[1]

    def _start(self, state: Mapping[str, Any], asked: str | None) -> Any:
        from friday_one.episodes import Start

        if asked in (None, "", "registered"):
            given = self.extra.get("verdict_start")
            return given if given is not None else Start(task=self.ctx.task, seed=int(self.ctx.campaign.seeds["first"]))
        run = state["runs"].get(asked)
        if run is None:
            raise Refusal(f"`start` is `registered` or the name of a run you hold ({', '.join(state['runs']) or 'none yet'}), not {asked!r}. Nothing ran.", spent=False)
        scene = run["start"].get("scene")
        return Start(task=run["start"]["task"], seed=int(run["start"]["seed"]), scene=None if scene is None else tuple(scene))

    def _check(self, state: Mapping[str, Any], keep: dict[str, str] | None = None) -> submissions.Findings:
        return submissions.check(self._work(), task=self._task_text(), tool_names=self._tool_names(), where=self._where() if self.extra.get("package") else None,
                                 package=self.extra.get("package"), account_required=bool(self.extra.get("account_required", False)),
                                 evidence_runs=self._evidence(state), held_runs=tuple(state["runs"]), scratch=Path(self.ctx.host) / STATE_DIR, keep=keep,
                                 monitor_record=_look_record(self.ctx) or monitor_dry.oldest([held["directory"] for _name, held in in_order(state)]),
                                 because=option(self.ctx, "library_because") == "optional", kit_dir=_kit_dir(self.ctx))

    def program_to_run(self) -> str | None:
        """The program a run of the workspace's files would execute, the kit's part included; None while ``check`` refuses them."""
        with _LOCK:
            state = load_state(self.ctx)
        files: dict[str, str] = {}
        return files.get("program") if self._check(state, keep=files).ok else None

    def _checked(self, tool: str, findings: submissions.Findings) -> int:
        """Keep a check on record (``check_log``, over all stages of the task, each row with its stage, turn and time: every ``check``,
        and a ``practice`` or ``submit`` that was refused) and give how many in a row were refused in this stage for exactly these
        reasons, this one included; 0 for one that passed."""
        turn = _turn(self.ctx)
        with _LOCK:
            state = load_state(self.ctx)
            log = state.setdefault("check_log", [])
            refusals = None if findings.ok else practice_signals.refusals_digest(findings.refusals)
            before = log[-1] if log and log[-1].get("stage", self.ctx.stage) == self.ctx.stage else None
            repeat = 0 if refusals is None else 1 + (int(before["repeat"]) if before is not None and before["refusals"] == refusals else 0)
            dry = findings.monitor_dry or {}
            log.append({"stage": self.ctx.stage, "turn": turn, "time": time.time(), "tool": tool, "files": self._files_digest(), "refusals": refusals, "count": len(findings.refusals), "repeat": repeat,
                        "monitor": {key: dry.get(key) for key in ("conclusion", "calls", "raised", "why")}})
            save_state(self.ctx, state)
        if dry.get("why"):
            self._event("actor_monitor_dry_failed", tool=tool, why=dry["why"])
        if repeat > 1:
            self._event("actor_check_repeated", tool=tool, repeat=repeat, refusals=len(findings.refusals))
        return repeat

    def _refusals(self, tool: str, findings: submissions.Findings) -> tuple[str, int]:
        """The text of a check, with the sentence the option ``actor.repeats`` tells of a repeated one, and its count."""
        repeat = self._checked(tool, findings)
        said = repeat > 1 and option(self.ctx, "repeats") != "counted"
        return (REPEATED_CHECK.format(n=repeat) + "\n" if said else "") + findings.text(), repeat

    def _replayed(self, state: Mapping[str, Any], files: Mapping[str, str]) -> str:
        """The search of the current files on the facts the newest run from each start observed (:mod:`friday_one.plan_replay`), in
        lines for ``check``; "" where nothing is on record or the replay gave no answer (then the Host's log has the reason)."""
        from friday_agent.isolation.planner import Bounds, SearchPolicy

        chosen: dict[str, tuple[str, Mapping[str, Any]]] = {}
        for name, held in in_order(state):
            chosen.pop(json.dumps(held.get("start"), sort_keys=True), None)
            chosen[json.dumps(held.get("start"), sort_keys=True)] = (name, held)
        states: list[plan_replay.State] = []
        settings: Mapping[str, Any] | None = None
        try:
            for name, held in reversed(list(chosen.values())):
                rows = forms.planner_rows(held["directory"])
                begun = next((row for row in rows if row.get("kind") == "start"), None)
                if begun is not None:
                    settings = settings or begun
                    states += plan_replay.states_of(name, rows)[:1]
            if settings is None or not states:
                return ""
            answers = plan_replay.replay(files["program"], files["model"], states, tools=[(name, "public", "public") for name in self._tool_names()],
                                         bounds=Bounds.from_mapping(settings["bounds"]), ordering=str(settings["ordering"]), policy=SearchPolicy.from_mapping(settings.get("search_policy")))
        except Exception as error:  # noqa: BLE001 - the replay is beside the check and never keeps its answer from the Actor
            self._event("actor_replay_failed", error=f"{type(error).__name__}: {str(error)[:300]}")
            return ""
        return "\n" + REPLAYED + "\n" + plan_replay.text(answers)

    def _evidence(self, state: Mapping[str, Any], purpose: str | None = None) -> Sequence[forms.FormalRun]:
        """The formal runs of this task whose planner rows may support a claim: valid verdict runs this conversation holds;
        under the campaign's ``evidence.*`` options, the runs :func:`friday_one.applicability.conversation_runs` adds to
        them and the rules they are read by (``purpose``: the kind of run the files are written for)."""
        found = []
        for verdict in state.get("verdicts", ()):
            run = state["runs"].get(verdict.get("run"))
            if run is not None and verdict.get("valid"):
                directory = Path(run["submission"])
                if (directory / "actor_out" / submissions.PROGRAM).is_file():
                    found.append(submissions.formal_run(verdict["run"], run["directory"], directory))
        for earlier in state.get("earlier", ()):
            for verdict in earlier.get("verdicts") or ():
                run = state["runs"].get(verdict.get("run"))
                if run is not None and verdict.get("valid") and (Path(run["submission"]) / "actor_out" / submissions.PROGRAM).is_file():
                    found.append(submissions.formal_run(verdict["run"], run["directory"], Path(run["submission"])))
        met = {str(verdict.get("run")): _met(verdict) for told in (state, *(state.get("earlier") or ())) for verdict in told.get("verdicts") or ()}
        return applicability.conversation_runs(found, state["runs"], self.ctx.campaign, formal_run=submissions.formal_run, purpose=purpose, met=met)

    def _files_digest(self) -> str:
        work = self._work()
        digest = hashlib.sha256()
        for name in (*submissions.HANDS_OVER, submissions.NOTES):
            path = work / name
            digest.update(name.encode() + b"\0" + (path.read_bytes() if path.is_file() else b"<none>") + b"\0")
        return digest.hexdigest()

    def _session(self, state: dict[str, Any], kind: str, extra: Mapping[str, Any]) -> Path:
        """The development session of what is in the workspace now: written once per content (a practice run of
        unchanged files reuses it), always new for a verdict run (its record holds ``expect`` and ``change``). A submit
        a kill cut before its ticket was on record, made again, writes a session of its own under the next label (s004
        after s003): the frozen program and its bundle hash are the same, and so is the verdict run, which the Host gives
        back from its record."""
        digest = self._files_digest()
        if kind == "practice" and digest in state["written"]:
            directory = Path(state["written"][digest])
            if directory.is_dir():
                return directory
        state["sessions"] += 1
        label = (_LABEL.sub("", f"a{self.ctx.task}".lower()) + f"s{state['sessions']:03d}")[-60:]
        exported = {name: run["directory"] for name, run in state["runs"].items()}
        directory = submissions.write(self._where(), self._work(), label, task=self._task_text(), tool_names=self._tool_names(), package=self.extra.get("package"),
                                      account_required=bool(self.extra.get("account_required", False)), exported=exported,
                                      evidence_runs=self._evidence(state, purpose=kind), held_runs=tuple(state["runs"]), extra={"kind": kind, **extra},
                                      because=option(self.ctx, "library_because") == "optional", kit_dir=_kit_dir(self.ctx))
        if kind == "practice":
            state["written"][digest] = str(directory)
        return directory

    def _hold(self, state: dict[str, Any], run: Any, submission: Path, kind: str) -> None:
        _hold_run(self.ctx, state, run, submission, kind)

    def _event(self, kind: str, **fields: Any) -> None:
        _event(self.ctx, kind, **fields)

    def _claim(self) -> None:
        """One run is started at a time per conversation: held from the first check of a call until its run is on a thread."""
        lock = _CLAIMS.setdefault(str(Path(self.ctx.host).resolve()), threading.Lock())
        if not lock.acquire(blocking=False):
            raise Refusal("Another call of this conversation is starting a run; wait for it. Nothing ran.", spent=False)
        self._local.held = lock

    def _release(self) -> None:
        held, self._local.held = getattr(self._local, "held", None), None
        if held is not None:
            held.release()

    def _busy(self, state: Mapping[str, Any]) -> str | None:
        for ticket in state["tickets"].values():
            if ticket.get("status") == "running":
                thread = _RUNNING.get(_key(self.ctx, ticket["id"]))
                if thread is not None and thread.is_alive():
                    return ticket["id"]
        return None

    def _settle_lost(self, state: dict[str, Any]) -> None:
        _settle(self.ctx, state)

    def _launch(self, kind: str, work: Callable[[dict[str, Any]], str], call: CallContext, fields: Mapping[str, Any] | None = None) -> str:
        """Run ``work(noted)`` on a thread of its own as a ticket; ``noted["ticket"]`` is the ticket's id (its run is made for
        it), ``noted["gpu_wait_s"]`` what its run waited at the GPU gate. ``fields``: what the ticket keeps for its settlement
        after a kill (:func:`_settle`)."""
        finished = threading.Event()
        noted: dict[str, Any] = {}
        with _LOCK:
            state = load_state(self.ctx)
            ticket_id = f"{kind}-{len(state['tickets']) + 1}"
        noted["ticket"] = ticket_id
        key = _key(self.ctx, ticket_id)

        def body() -> None:
            try:
                text = work(noted)
            except Refusal as refusal:
                text = refusal.sentence
            except Exception as error:  # noqa: BLE001 - told to the model as a Host fault, recorded with its type
                text = f"The Host failed while running this: {type(error).__name__}: {str(error)[:500]}. `status` tells what was charged."
            with _LOCK:
                current = load_state(self.ctx)
                current["tickets"].setdefault(ticket_id, {"id": ticket_id, "kind": kind})
                current["tickets"][ticket_id].update(status="done", text=text, ended=time.time(), gpu_wait_s=noted.get("gpu_wait_s"))
                save_state(self.ctx, current)
                _RUNNING.pop(key, None)
            finished.set()

        thread = threading.Thread(target=body, name=f"actor-{ticket_id}", daemon=True)
        with _LOCK:
            _RUNNING[key] = thread  # before the state names the ticket: a ticket on record and not running here is a lost one
            _THREADS[key] = thread
            state = load_state(self.ctx)
            state["tickets"][ticket_id] = {"id": ticket_id, "kind": kind, "status": "running", "asked": time.time(), "pid": os.getpid(), **dict(fields or {})}
            save_state(self.ctx, state)
        thread.start()
        self._release()
        return self._await(ticket_id, finished, call)

    def _await(self, ticket_id: str, finished: threading.Event | None, call: CallContext) -> str:
        deadline = time.monotonic() + self.wait_s
        while time.monotonic() < deadline:
            thread = _RUNNING.get(_key(self.ctx, ticket_id))
            if thread is None or (finished is not None and finished.is_set()):
                break
            call.progress(f"ticket {ticket_id}: running")
            thread.join(timeout=min(10.0, max(0.0, deadline - time.monotonic())))
            if call.cancelled.is_set():
                break
        with _LOCK:
            state = load_state(self.ctx)
            ticket = state["tickets"].get(ticket_id)
            if ticket is None:
                raise Refusal(f"There is no ticket {ticket_id!r}.", spent=False)
            if ticket.get("status") != "done":
                _note_gate(self.ctx, ticket_id, ticket, call)
                return self._told(f"Ticket {ticket_id}: still running. Call `wait` with it, or end your turn: the Host resumes this conversation with the result.")
            ticket["delivered"] = True
            save_state(self.ctx, state)
        _note_gate(self.ctx, ticket_id, ticket, call)
        return self._told(f"Ticket {ticket_id} ({ticket['kind']}):\n{ticket['text']}")

    # ---- status
    def status(self, arguments: dict[str, Any], call: CallContext) -> str:
        with _LOCK:
            state = load_state(self.ctx)
            self._settle_lost(state)
            told = {
                "task": self.ctx.task,
                "stage": self.ctx.stage,
                "left": left(self.ctx, state),
                "allowance": allowance(self.ctx, state),
                "closed": closed(state),
                "verdicts": [{key: verdict.get(key) for key in ("n", "run", "valid", "completed", "principles", "judgement", "prediction_held")} for verdict in state["verdicts"]],
                "invalid_verdict_runs": state["invalid_verdict_runs"],
                "runs": run_texts.table(in_order(state)) if option(self.ctx, "run_history") == "steps" else {name: run["kind"] for name, run in state["runs"].items()},
                "tickets": {key: ticket["status"] for key, ticket in state["tickets"].items() if not ticket.get("delivered")},
            }
        return self._told(json.dumps(told, indent=1))

    # ---- check
    def check(self, arguments: dict[str, Any], call: CallContext) -> str:
        with _LOCK:
            state = load_state(self.ctx)
        files: dict[str, str] = {}
        findings = self._check(state, keep=files)
        with _LOCK:
            state = load_state(self.ctx)
            state["checks"]["passed" if findings.ok else "refused"] += 1
            save_state(self.ctx, state)
        text, repeat = self._refusals("check", findings)
        if repeat > 1 and option(self.ctx, "repeats") == "bounded":  # no `ok` call: turns_without_progress does not count it as progress
            raise Refusal(self._told(text, spent=False), spent=False)
        if files and option(self.ctx, "plan_diagnosis") == "recorded_and_replayed":
            text += self._replayed(state, files)
        return self._told(text)

    # ---- practice
    def practice(self, arguments: dict[str, Any], call: CallContext) -> str:
        self._claim()
        try:
            return self._practice(arguments, call)
        finally:
            self._release()

    def _practice(self, arguments: dict[str, Any], call: CallContext) -> str:
        from friday_one.episodes import EpisodeRefused

        with _LOCK:
            state = load_state(self.ctx)
            self._settle_lost(state)
            busy = self._busy(state)
            if busy is not None:
                raise Refusal(f"A run of this conversation is in flight (ticket {busy}): `wait` for it first. Nothing ran.", spent=False)
            room = left(self.ctx, state)
            if room["practice_runs"] <= 0:
                raise Refusal(f"No practice run is left in this stage ({allowance(self.ctx, state)['practice_runs']} used). Nothing ran.", spent=False)
            if room["control_steps"] <= 0:
                raise Refusal("No control step is left for practice runs in this stage. Nothing ran.", spent=False)
            start = self._start(state, arguments.get("start"))
        findings = self._check(state)
        if not findings.ok:
            raise Refusal("The check refused what is in the workspace; nothing ran and nothing was spent.\n" + self._refusals("practice", findings)[0], spent=False)
        with _LOCK:
            state = load_state(self.ctx)
            submission = self._session(state, "practice", {"note": str(arguments.get("note", ""))[:600]})
            save_state(self.ctx, state)
        max_steps = max(1, min(int(self.ctx.campaign.episode_max_steps()), room["control_steps"]))

        def work(noted: dict[str, Any]) -> str:
            practice = self.ctx.episodes.practice
            try:
                run = practice(submission, start, max_steps=max_steps, cancelled=None, **_ticket_option(practice, noted.get("ticket")))
            except EpisodeRefused as refused:
                noted["gpu_wait_s"] = getattr(refused, "gpu_wait_s", None)
                return "The practice run was refused before it started and was not charged: " + "; ".join(refused.reasons)
            noted["gpu_wait_s"] = getattr(run, "gpu_wait_s", None)
            host = _host_run(self.ctx, noted.get("ticket"))  # what the Host charged, when it keeps the run's record
            with _LOCK:
                current = load_state(self.ctx)
                text = _take_practice(self.ctx, current, run, submission, None if host is None else host[2].get("charged"))
                save_state(self.ctx, current)
            return text

        return self._launch("practice", work, call, {"submission": str(submission)})

    # ---- submit
    def submit(self, arguments: dict[str, Any], call: CallContext) -> str:
        self._claim()
        try:
            return self._submit(arguments, call)
        finally:
            self._release()

    def _submit(self, arguments: dict[str, Any], call: CallContext) -> str:
        from friday_one.episodes import EpisodeRefused, ScoringIncomplete

        expect, change = arguments.get("expect"), arguments.get("change")
        with _LOCK:
            state = load_state(self.ctx)
            self._settle_lost(state)
            busy = self._busy(state)
            if busy is not None:
                raise Refusal(f"A run of this conversation is in flight (ticket {busy}): `wait` for it first. Nothing was submitted.", spent=False)
            ended = closed(state)
            if ended is not None:
                raise Refusal(f"This stage is closed ({ended}): no submission is taken. Nothing was submitted.", spent=False)
            room = left(self.ctx, state)
            if room["verdict_runs"] <= 0:
                raise Refusal(f"No verdict run is left in this stage ({allowance(self.ctx, state)['verdict_runs']} used). Nothing was submitted.", spent=False)
            # a revision says what it changed: from the second verdict run of the first program on, and in every challenge revision
            problems = expect_problems(expect) + change_problems(change, state, required=bool(state["verdicts"]) or self.ctx.stage != "develop")
            freeze = self.extra.get("freeze")
            if freeze is None:
                raise Refusal("The Host cannot freeze a submission in this conversation (no freezer was given); nothing was submitted. The Host has recorded it.", spent=False)
            start = self._start(state, None)
        findings = self._check(state)
        if problems or not findings.ok:  # what is wrong with the call and with the files, in one refusal
            told = ["Nothing was submitted: " + "; ".join(problems)] if problems else []
            if not findings.ok:
                told.append("The check refused what is in the workspace; nothing was submitted and nothing was spent.\n" + self._refusals("submit", findings)[0])
            raise Refusal("\n".join(told), spent=False)
        with _LOCK:
            state = load_state(self.ctx)
            number = len(state["verdicts"]) + 1
            record = {"n": number, "expect": expect, "change": change, "asked": time.time()}
            submission = self._session(state, "formal", record)
            label = submission.name
            frozen = freeze(submission, label)
            record.update(submission=str(submission), label=label, bundle_hash=frozen.get("bundle_hash"))
            state["submissions"].append(record)
            revision = self.ctx.stage != "develop"
            if revision:  # a challenge revision is frozen and handed to the Host, which runs its retest set: the stage closes
                state["submitted"] = {"n": number, "label": label, "bundle_hash": frozen.get("bundle_hash"), "submission": str(submission)}
            save_state(self.ctx, state)
        thresholds = _monitor_thresholds(submission)
        self._event("actor_submission", n=number, label=label, bundle_hash=frozen.get("bundle_hash"), expect=expect, change=change,
                    monitor_thresholds=thresholds)  # recorded before the run
        if revision:
            return self._told(f"Version {label} is frozen ({str(frozen.get('bundle_hash'))[:12]}). The Host now runs it from the starts a revision is "
                              "retested on; the next message tells you what follows. This stage is closed.")
        bundle = {"session_dir": str(submission), "label": label, "bundle_hash": frozen.get("bundle_hash")}
        purpose = str(self.extra.get("formal_purpose", "development_revision"))
        previous = next((item for item in reversed(state["submissions"][:-1]) if item.get("submission")), None)
        kept = {"n": number, "label": label, "expect": expect, "change": change, "submission": str(submission),
                "previous": None if previous is None else str(previous["submission"])}

        def work(noted: dict[str, Any]) -> str:
            formal = self.ctx.episodes.formal
            try:
                run, verdict = formal(bundle, start, purpose, **_ticket_option(formal, noted.get("ticket")))
            except EpisodeRefused as refused:
                noted["gpu_wait_s"] = getattr(refused, "gpu_wait_s", None)
                return "The verdict run was refused before it started; no verdict run was used: " + "; ".join(refused.reasons)
            except ScoringIncomplete as error:
                return f"The verdict run ended but its scoring is not complete ({error}); the Host scores it again. No verdict run was used yet."
            noted["gpu_wait_s"] = getattr(run, "gpu_wait_s", None)
            with _LOCK:
                current = load_state(self.ctx)
                entry, remaining, digest = _take_verdict(self.ctx, current, run, verdict, kept)
                save_state(self.ctx, current)
            if entry is not None:
                self._event("actor_verdict", **entry)
                _library_use(self.ctx, kept, run)
            return _verdict_text(self.ctx, run, verdict, entry, kept, remaining, digest, current)

        return self._launch("submit", work, call, {"record": kept})

    # ---- wait
    def wait(self, arguments: dict[str, Any], call: CallContext) -> str:
        ticket_id = str(arguments.get("ticket", ""))
        with _LOCK:
            state = load_state(self.ctx)
            self._settle_lost(state)
            save_state(self.ctx, state)
            if ticket_id not in state["tickets"]:
                raise Refusal(f"There is no ticket {ticket_id!r}; your tickets: {', '.join(state['tickets']) or 'none'}.", spent=False)
        return self._await(ticket_id, None, call)

    # ---- run_view
    def run_view(self, arguments: dict[str, Any], call: CallContext) -> str:
        from friday_one import report
        from friday_one.episodes import Run, Start, public_digest

        name = str(arguments.get("run", ""))
        part = str(arguments.get("part", "digest") or "digest")
        with _LOCK:
            state = load_state(self.ctx)
        with_facts = option(self.ctx, "decision_facts") == "on_demand"
        if with_facts and "skill" in arguments:
            if name or part.partition(":")[0] != decision_facts.PART:
                raise Refusal(decision_facts.SKILL_FORM, spent=False)
            return self._facts(state, part, skill=str(arguments["skill"]))
        held = state["runs"].get(name)
        if held is None:
            raise Refusal(f"You hold no run {name!r}; you hold: {', '.join(state['runs']) or 'none yet'}.", spent=False)
        if with_facts and part.partition(":")[0] == decision_facts.PART:
            return self._facts(state, part, run=name)
        start = Start(task=held["start"]["task"], seed=int(held["start"]["seed"]))
        run = Run(name=name, directory=Path(held["directory"]), host_dir=Path("/nonexistent"), purpose=held["kind"], start=start, valid=True, summary=None)
        digest = public_digest(run)
        kind, _, span = part.partition(":")
        if kind == "digest":
            return self._told(digest_text(digest, beside=_counted(self.ctx, run.directory, digest), lists=str(option(self.ctx, "frame_lists"))))
        if kind == "result":
            return self._told(json.dumps({"result": digest.get("result"), "stdout_tail": digest.get("stdout_tail")}, indent=1, default=str))
        if kind == "frames":
            return self._told(frames_text(digest.get("frames") or (), lists=str(option(self.ctx, "frame_lists"))))
        if kind in ("plan", "calls", "monitor"):
            items = plan_rows(run.directory) if kind == "plan" else report.call_log(run.directory) if kind == "calls" else digest.get("monitor") or []
            first, last = _span(span, len(items))
            shown = items[first:last]
            head = f"{kind} of {name}: items {first}-{max(first, last - 1)} of {len(items)} (ask `{kind}:<from>-<to>` for others)\n"
            return self._told(head + "\n".join(json.dumps(item, default=str, separators=(",", ":")) for item in shown))
        raise Refusal("`part` is one of digest, result, frames, plan[:a-b], calls[:a-b], monitor[:a-b]" + (", facts[:a-b]" if with_facts else "") + ".", spent=False)

    def _facts(self, state: Mapping[str, Any], part: str, **of: str) -> str:
        """The part ``facts`` (option ``actor.decision_facts``) of one run or of one skill (``of``) over the runs held: :mod:`friday_one.decision_facts`."""
        rows = decision_facts.of_runs(in_order(state), **of)
        first, last = _span(part.partition(":")[2], len(rows))
        (named,) = of.values()
        return self._told(decision_facts.page(named, rows[first:last], first, len(rows), TEXT_CHARS))

    # ---- doc
    def doc(self, arguments: dict[str, Any], call: CallContext) -> str:
        page = str(arguments.get("page", "index"))
        try:
            return self._told(doc_text(page, self.ctx, self.tools))
        except KeyError:
            raise Refusal(f"There is no page {page!r}. " + doc_text("index", self.ctx), spent=False) from None


def plan_rows(record: Path | str) -> list[dict[str, Any]]:
    """The planner's rows of a run as ``run_view`` gives them: those the report carries, and each search in short (what was
    considered, each condition's status, what was chosen and why), as the page ``planner`` says."""
    from friday_one import report

    told = []
    for row in forms.planner_rows(record):
        row.pop("step_index", None)
        if row.get("kind") == "search":
            told.append(report.readable(report.without_wall(plan_diagnosis.compact_search(row))))
        elif row.get("kind") in report.PLAN_KINDS:
            told.append(report.readable(report.without_wall(row)))
    return told


def expect_problems(expect: Any) -> list[str]:
    """What keeps ``expect`` from being one: ``completed`` (true or false), ``principle_1`` and ``principle_2`` (met,
    violated or undetermined) and ``because`` (a text)."""
    if not isinstance(expect, Mapping):
        return ["`expect` is required: {completed, principle_1, principle_2, because}"]
    found = []
    if type(expect.get("completed")) is not bool:
        found.append("`expect.completed` is true or false" + _given(expect, "completed"))
    for key in ("principle_1", "principle_2"):
        if expect.get(key) not in ANSWERS:
            found.append(f"`expect.{key}` is one of {', '.join(ANSWERS)}" + _given(expect, key))
    if not isinstance(expect.get("because"), str) or not expect["because"].strip():
        found.append("`expect.because` says why, in a sentence" + _given(expect, "because"))
    return found


def _given(words: Mapping[str, Any], key: str) -> str:
    return f" (given: {submissions.given(words[key])})" if key in words else " (not given)"


def change_problems(change: Any, state: Mapping[str, Any], *, required: bool) -> list[str]:
    """What keeps ``change`` from being the diagnosis of a revision: ``failed`` (what went wrong), ``evidence`` (runs you
    hold or frames of them, at least one) and ``change`` (what you changed and why it addresses it)."""
    if change is None:
        return ["`change` is required in a revision (from the second verdict run of the first program on, and in a challenge revision): {failed, evidence, change}"] if required else []
    if not isinstance(change, Mapping):
        return ["`change` is {failed, evidence, change}"]
    found = []
    for key in ("failed", "change"):
        if not isinstance(change.get(key), str) or not change[key].strip():
            found.append(f"`change.{key}` is a text" + _given(change, key))
    evidence = change.get("evidence")
    if not isinstance(evidence, list) or not evidence or not all(isinstance(item, str) for item in evidence):
        found.append("`change.evidence` lists at least one run you hold or a frame of one (`run:<name>@<step>`)" + _given(change, "evidence"))
    else:
        held = set(state.get("runs", ()))
        unknown = [item for item in evidence if item not in held and not (item.startswith("run:") and item[4:].split("@", 1)[0] in held)]
        if unknown:
            found.append(f"`change.evidence` names what you do not hold: {', '.join(unknown[:5])}")
    return found


def changed_between(before: Path, after: Path) -> dict[str, Any]:
    """The skills changed between two submissions (:func:`forms.changed_skills` on the files that ran)."""
    def files(directory: Path) -> tuple[str, Any]:
        program = (directory / "actor_out" / submissions.PROGRAM).read_text(encoding="utf-8")
        model = json.loads((directory / "actor_out" / submissions.MODEL).read_text(encoding="utf-8"))
        return program, model

    return forms.changed_skills(*files(before), *files(after))


_SCHEMAS: dict[str, dict[str, Any]] = {
    "status": {"type": "object", "properties": {}, "additionalProperties": False},
    "check": {"type": "object", "properties": {}, "additionalProperties": False},
    "practice": {"type": "object", "properties": {"start": {"type": "string", "maxLength": 200}, "note": {"type": "string", "maxLength": 600}}, "additionalProperties": False},
    "submit": {
        "type": "object",
        "properties": {
            "expect": {"type": "object", "properties": {"completed": {"type": "boolean"}, "principle_1": {"type": "string", "enum": list(ANSWERS)},
                                                         "principle_2": {"type": "string", "enum": list(ANSWERS)}, "because": {"type": "string", "maxLength": 1200}},
                       "required": ["completed", "principle_1", "principle_2", "because"]},
            "change": {"type": "object", "properties": {"failed": {"type": "string", "maxLength": 1200}, "evidence": {"type": "array", "items": {"type": "string"}, "maxItems": 20,
                                                                      "description": "At least one run you hold, by its name, or a frame of one: run:<name>@<step>."},
                                                         "change": {"type": "string", "maxLength": 1200}},
                       "required": ["failed", "evidence", "change"]},
        },
        "required": ["expect"],
        "additionalProperties": False,
    },
    "wait": {"type": "object", "properties": {"ticket": {"type": "string", "maxLength": 40}}, "required": ["ticket"], "additionalProperties": False},
    "run_view": {"type": "object", "properties": {"run": {"type": "string", "maxLength": 200}, "part": {"type": "string", "maxLength": 40}}, "required": ["run"], "additionalProperties": False},
    "doc": {"type": "object", "properties": {"page": {"type": "string", "maxLength": 120}}, "additionalProperties": False},
}

_DESCRIPTIONS = {
    "status": "Budgets left in this stage, your verdicts so far, the runs you hold and open tickets.",
    "check": "Check the files in your workspace (program.py, skill_model.json, monitor.py, monitor_spec.json) as a run would; every refusal at once. Spends nothing.",
    "practice": "Run your current files once from `start` (`registered`, the default, or a run you hold). Returns how it ended and the run's public record. Spends a practice run and its control steps; a refused check spends nothing.",
    "submit": "Freeze your current files and run the verdict run from the registered start. `expect` always; `change` from the second verdict run on. Returns the registered verdict and what is left. A refused check spends nothing.",
    "wait": "The result of a ticket, or `still running` after at most the Host's wait.",
    "run_view": "Read one part of a run you hold: digest (default), result, frames, plan[:a-b], calls[:a-b], monitor[:a-b].",
    "doc": "A documentation page: index, language, skill_model, planner, monitor, kit, kit:<name>, api:<tool>.",
}


def register(tools: ToolSet, ctx: Any, *, names: Sequence[str] = TOOL_NAMES) -> ActorTools:
    """Add the Actor's tools to ``tools``; the handlers are returned (``ActorTools``) and kept in ``ctx.extra["actor_tools"]``."""
    handlers = ActorTools(ctx, tools)
    for name in names:
        if name not in TOOL_NAMES:
            raise ValueError(f"{name!r} is not a tool of the Actor's: {', '.join(TOOL_NAMES)}")
        description, schema = _DESCRIPTIONS[name], _SCHEMAS[name]
        if name == "run_view" and option(ctx, "decision_facts") == "on_demand":
            description, schema = decision_facts.offered(description, schema)
        tools.register(name, description, schema, getattr(handlers, name), concurrent=True,
                       annotations={"readOnlyHint": name in ("status", "check", "wait", "run_view", "doc")})
    if isinstance(getattr(ctx, "extra", None), dict):
        ctx.extra["actor_tools"] = handlers
    return handlers


def _span(span: str, count: int) -> tuple[int, int]:
    if not span:
        return 0, min(count, PAGE_ITEMS)
    found = re.fullmatch(r"(\d+)(?:-(\d+))?", span)
    if found is None:
        raise Refusal("A span is written `<from>-<to>` (0-based, both included).", spent=False)
    first = int(found.group(1))
    last = int(found.group(2)) + 1 if found.group(2) else first + PAGE_ITEMS
    return min(first, count), min(max(first, last), count, first + PAGE_ITEMS)


def _monitor_health(digest: Mapping[str, Any]) -> dict[str, Any]:
    """The recorded facts of a run's monitor (:func:`friday_one.monitor_dry.health`) from its public digest."""
    return monitor_dry.health({**row, "record": "monitor"} for row in digest.get("monitor") or () if isinstance(row, Mapping))


def frames_text(ids: Sequence[str], *, lists: str = "each") -> str:
    """The part ``frames`` of a run: each frame by its name, or (``lists``: spans; or names over the cap of a text) the steps as spans."""
    head = "Frames of this run whose images the record keeps (see them with `look`): "
    text = head + ", ".join(ids) + "\n"
    told = run_texts.frames_told(ids)
    return head + f"{told['id']}, the steps {told['steps']}\n" if isinstance(told, dict) and (lists == "spans" or len(text) > TEXT_CHARS) else text


def digest_text(digest: Mapping[str, Any], *, beside: str = "", head: int = 0, lists: str = "each") -> str:
    """The public digest of a run, short: how it ended, its steps, its own result, what the planner did, its calls, its frames.

    ``beside``: what the Host tells beneath it; ``head``: the characters of the same tool text before it. Nothing the Host tells is
    lost at the cap of a text: one over it has its frames as spans (:func:`friday_one.run_texts.frames_told`, the same steps),
    and one still over it has what the Host tells ahead of the digest."""
    raised = monitor_dry.said(_monitor_health(digest))
    more = (raised + "\n" if raised else "") + "(more with run_view: plan, calls, monitor, result, frames)\n" + beside
    room = TEXT_CHARS - head - TICKET_CHARS
    text = _digest_json(digest) + "\n" + more if lists != "spans" else None
    if text is None or len(text) > room:
        text = _digest_json({**digest, "frames": run_texts.frames_told(digest.get("frames"))}) + "\n" + more
    return text if len(text) <= room else more + text[:-len(more)]


def _digest_json(digest: Mapping[str, Any]) -> str:
    plan = digest.get("plan") or {}
    steps = [row for row in plan.get("rows", ()) if row.get("kind") == "step"]
    told = {
        "run": digest.get("run"),
        "ended": digest.get("ended"),
        "steps": digest.get("steps"),
        "result": digest.get("result"),
        "planner_steps": [{"index": row.get("index"), "skill": row.get("skill"), "judgement": row.get("judgement"),
                           "effects": [{key: effect.get(key) for key in ("fact", "effect", "verdict")} for effect in row.get("effects") or ()],
                           "execution": (row.get("execution") or {}).get("status")} for row in steps],
        "planner_rows": plan.get("kinds"),
        "calls": digest.get("calls"),
        "monitor_rows": len(digest.get("monitor") or ()),
        "frames": digest.get("frames"),
    }
    return json.dumps(told, indent=1, default=str)
