"""The Proposer's tools (design §7, B §6): one conversation per task, both questions in it, each trial's reading returned to it.

``register(tools, ctx)`` adds ``coverage``, ``runs``, ``compare``, ``history``, ``scene_ops``, ``scene_check``, ``propose``,
``unexpressible`` and ``finish``; the perception tools and ``run_view`` are other tracks' and are registered beside these.
``ctx`` is a :class:`friday_one.context.RoleContext` whose ``extra["proposer"]`` is a :class:`Bench`: what the machine
gives the Proposer of its task.

What the Host offers is counts and checks: it nominates no question, no scene and no ranking. What a tool returns is
the public record of runs the Proposer holds, the registered verdict of a run that has been run, or the sentences
today's rules give (form checks; the realisation of a scene on a CPU scene world, with no renderer, no robot command,
no service and no ledger). Nothing privileged of the simulator, and no outcome of a trial before it is run.

Rules are today's functions, called unchanged and all at once (today's take is staged; here every finding is returned
in the one call): :func:`friday_agent.cycle_five.trial_refusals` (with ``placement_refusals`` and ``during_refusals``),
:func:`friday_agent.learning_cycle.proposal_refusals` on the trials without their placements
(:func:`friday_agent.cycle_five.without_placements`), :func:`friday_agent.cycle_four.proposal_refusals`; the scene by
:func:`friday_agent.cycle_five.realise_placed` (whose checks are :func:`friday_agent.cycle_five.standing_refusals`); the
reading of a trial by :func:`friday_agent.learning_cycle.counterexample_signs` and
:func:`friday_agent.cycle_four.trial_reading`. The registered counts are enforced here: 2 questions, 2 trials a
proposal, 2 placements a trial, 1 retest of an open question, 8 scene checks a proposal.

State is a fold of the task's event log (:mod:`friday_one.questions`): a restart loses nothing but a trial in flight,
which :func:`pending` lists and :func:`run_pending` runs again.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import re
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from friday_agent import cycle_five, cycle_four, learning_cycle, skill_round
from friday_one import coverage as coverage_mod
from friday_one import host_changes, host_errors, methods, questions, retested, run_texts, scenes
from friday_one import proposer_texts as texts
from friday_one.channel import CallContext, Refusal, ToolSet
from friday_one.coverage import RunRecord

QUOTAS = {"questions": 2, "trials": 2, "operations": 2, "retests": 1, "scene_checks": 8}
TRIAL_PURPOSE = "development_revision"  # what today's trial runs are: formal development episodes of the frozen program from a registered case
INLINE_WAIT_S = 240.0
MAX_TEXT = 30_000  # characters of one result (the design caps a result near 8,000 tokens)
HOST_COMPLETED = "(completed by the Host: a field the slim form does not have)"
SLIM_FIELDS = ("question", "assumption", "exercises", "trials", "retests", "notes")
STANDS = "trial `{name}`: the host can stand behind this scene as asked"
FINISHED = "The Proposer's part of this task is finished: no scene is checked and nothing is proposed any more."
TOOLS = ("coverage", "runs", "run_view", "compare", "history", "scene_ops", "scene_check", "propose", "unexpressible", "finish")
VIEW_PARTS = ("digest", "result", "frames", "plan", "calls", "monitor")
PAGE_ITEMS = 40


# ------------------------------------------------------------------------------ the forms of a trial
# What `scene_ops` gives, and what the descriptions of `propose` and `scene_check` say of the same fields (Friday 1.0.1: a call
# that takes an object tells its form before it is made, not only in a refusal).
PLACEMENT_FORMS = ('{"place": T, "relation": "on", "of": R}',
                   '{"place": T, "relation": "left_of" | "right_of" | "in_front_of" | "behind", "of": R, "distance": "near" | "apart"}  (or "gap_cm": N in the place of "distance")',
                   '{"place": T, "relation": "between", "of": [A, B]}',
                   '{"place": T, "relation": "in_place", "turn_deg": N}')
DURING_FORMS = ('{"shift": T, "direction": "left" | "right" | "toward_robot" | "away_from_robot", "by_cm": N, "when": W}', '{"slip": T, "after_carried_cm": N}')
PREDICTS_FORM = 'an object {"completed": true|false, "principle_1": "met"|"violated", "principle_2": "met"|"violated", "because": one sentence}'
WHEN_FORMS = ('{"hand_within_cm": N, "of": R}', '{"lifted": X}', '{"hand_travelled_cm": N}')


# ------------------------------------------------------------------------------ the counts and the role text
SYSTEM_FILE = Path(__file__).resolve().with_name("docs") / "proposer_system.md"


def campaign_quotas(campaign: Any) -> dict[str, int]:
    """The Proposer's counts as the campaign registers them (``budgets.challenge``, ``quotas.proposer_question``); the
    placements of a trial are the scene operations' own account (:data:`QUOTAS`), which the campaign does not register. With
    ``proposer.allocation`` ``pooled`` the trials of the task (``trials_in_all``) are spent over up to as many questions."""
    told = campaign.budgets["challenge"]
    found = {**QUOTAS, "questions": int(told["questions"]), "trials": int(told["trials_per_question"]), "retests": int(told["retests_of_an_open_question"]),
             "scene_checks": int(campaign.quotas["proposer_question"]["scene_checks"])}
    if methods.value(campaign, "proposer.allocation") == "pooled":
        found["questions"] = found["trials_in_all"] = found["questions"] * found["trials"]
    return found


def system_text(quotas: Mapping[str, int] | None = None, campaign: Any = None) -> str:
    """The Proposer's role text with its counts filled in (design §15, amendment 11): constant but for the counts and, where the
    campaign sets an option of track B that the role is to know of, one sentence of :mod:`friday_one.proposer_texts` for each."""
    counts = {**QUOTAS, **dict(quotas or {})}
    text = SYSTEM_FILE.read_text(encoding="utf-8").format(questions=int(counts["questions"]), trials=int(counts["trials"]), placements=int(counts["operations"]),
                                                          retests=int(counts["retests"]), scene_checks=int(counts["scene_checks"]))
    more = []
    if counts.get("trials_in_all"):
        more.append(texts.POOLED_ROLE.format(total=int(counts["trials_in_all"]), questions=int(counts["questions"]), trials=int(counts["trials"])))
    if methods.value(campaign, "proposer.pacing") == "after_repair":
        more.append(texts.PACED_ROLE)
    if methods.value(campaign, "proposer.change_rule") == "must_come":
        more.append(texts.MUST_COME if methods.value(campaign, "proposer.not_as_asked") == "void" else f"{texts.MUST_COME} {texts.A_SIGN_ALWAYS_COUNTS}")
    if methods.value(campaign, "proposer.not_as_asked") == "void":
        more.append(texts.NOT_AS_ASKED_IS_VOID)
    if methods.value(campaign, "proposer.recovery_rule") == "after_change":
        more.append(texts.RECOVERY)
    if "sight" in methods.value(campaign, "proposer.scene_forms"):
        assert texts.ROLE_NOTHING_ELSE in text, "the role text says what a scene check tells"
        text = text.replace(texts.ROLE_NOTHING_ELSE, texts.ROLE_AND_THE_CAMERA)
    if more:
        head, mark, tail = text.partition("\n## What a counterexample is")
        assert mark, "the role text has the section on counterexamples after the counts"
        text = head + "\n" + "\n".join(more) + "\n" + mark + tail
    return text


# ------------------------------------------------------------------------------ what the machine gives
def _now(value: Any) -> Any:
    """A value, or what a function of no argument gives now (the frozen program changes after a challenge revision)."""
    return value() if callable(value) and not isinstance(value, type) else value


@dataclasses.dataclass
class Bench:
    """What the Proposer's tools are given of one task, by the machine (``ctx.extra["proposer"]``).

    ``operations``: the registered scene operations (:class:`friday_agent.learning_cycle.Operations`, account 2);
    ``starts``: the development starts a trial may begin from, by name, with their native seeds; ``skills``: the skills
    the frozen declaration registers, those it takes from the library with its own, and ``origins`` where each comes from
    (for the records: told to no role); ``bundle``, ``program``, ``source``, ``declaration``: the frozen program that runs
    now, its identity, its ``program.py`` and its skill model (each a value or a function of no argument); ``runs``:
    this task's runs the Proposer holds (trial runs are added from the event log); ``earlier_tasks`` and
    ``earlier_events``: this campaign's tasks before this one, in order, and their events; ``methods``: the campaign, or its
    ``methods`` section as ``{"methods": {...}}``, whose options of track B the tools read (None: the rules of 1.0); ``hold``: the
    questions whose signs the Host has not gone on with yet (option ``proposer.pacing``); ``version_of``: the source and
    the skill model of a program by its identity, and ``scopes``: what track D says of each claim (option
    ``proposer.coverage_account``); ``scene_world``: the CPU
    scene world, or a function of no argument that makes it once (kept alive for the task); ``ladder``: the registered
    places tried; ``make_start``: ``(task, seed, scene) -> friday_one.episodes.Start``; ``instruction``: the task's
    instruction as every role reads it, whose words (with the public names of the things) the seal does not look for.
    """

    operations: learning_cycle.Operations | Callable[[], learning_cycle.Operations]
    starts: Mapping[str, int]
    skills: Sequence[str] | Callable[[], Sequence[str]]
    bundle: Any
    program: Any = None
    source: Any = None
    declaration: Any = None
    runs: Callable[[], Sequence[RunRecord]] = lambda: ()
    earlier_tasks: Sequence[str] = ()
    earlier_events: Callable[[], Sequence[Mapping[str, Any]]] = lambda: ()
    earlier_runs: Callable[[], Sequence[RunRecord]] = lambda: ()
    scene_world: Any = None
    ladder: Mapping[str, Sequence[float]] = dataclasses.field(default_factory=dict)
    quotas: Mapping[str, int] = dataclasses.field(default_factory=lambda: dict(QUOTAS))
    inline_wait_s: float | None = None
    purpose: str = TRIAL_PURPOSE
    prefix: str = "d"
    make_start: Callable[[str, int, tuple[str, str]], Any] | None = None
    cases_root: Path | None = None  # default: <the episodes' run root>/host_only, where friday_one.episodes reads a case
    instruction: str = ""
    retries: int = 1  # an invalid trial run is run once more under a new name (today's registered ``retry.invalid_runs``)

    step_prefix: str | None = None  # the ids of the trials' episode steps in the task's log; default "<T>:challenge:"
    methods: Any = None
    hold: Callable[[], Sequence[str]] = lambda: ()
    version_of: Callable[[str], Sequence[Any] | None] | None = None
    origins: Callable[[], Mapping[str, Mapping[str, Any]]] = lambda: {}
    motions: Callable[[], Sequence[Any]] = lambda: ()  # the Host's records of the valid runs of the program as it stands in which the Host changed nothing
    scopes: Callable[[], Mapping[str, Any]] | None = None

    def method(self, name: str) -> Any:
        """The value of the option ``proposer.<name>`` of this campaign (the rule of 1.0 when it names none)."""
        return methods.value(self.methods, f"proposer.{name}")

    def public(self) -> list[str]:
        """What every role is told anyway: the instruction and the public names of the things, references and surfaces
        (the names once the operations are known: a scene world made lazily is not made for this)."""
        ops = self._ops
        return [self.instruction] + ([] if ops is None else [*ops.movable, *ops.references, *ops.surfaces])

    def __post_init__(self) -> None:
        self.quotas = {**QUOTAS, **dict(self.quotas)}
        self._world: Any = None
        self._world_lock = threading.RLock()
        self._ops: learning_cycle.Operations | None = None
        self._kept: dict[str, Any] = {}
        if isinstance(self.operations, learning_cycle.Operations):
            self._ops = self._checked(self.operations)
        elif not callable(self.operations):
            raise ValueError("`operations` is the scene operations, or a function of no argument that gives them (made when first needed)")

    def _checked(self, operations: learning_cycle.Operations) -> learning_cycle.Operations:
        missing = [name for name in operations.starts if name not in self.starts]
        if missing or not self.starts:
            raise ValueError(f"every start of the scene operations has a native seed: {missing}")
        if operations.account != 2:
            raise ValueError("the Proposer of 1.0 sets scenes by outline (the second account of the scene operations, `realise_placed`)")
        # The registered counts are the ones checked: at most so many placements a trial, so many trials a proposal.
        return dataclasses.replace(operations, max_operations=int(self.quotas["operations"]), max_trials_per_proposal=int(self.quotas["trials"]))

    def ops(self) -> learning_cycle.Operations:
        """The scene operations, checked; made on first use when they were given as a function (of the scene world, say)."""
        with self._world_lock:
            if self._ops is None:
                self._ops = self._checked(self.operations())
            return self._ops

    def world(self) -> Any:
        """The scene world of the task, made once and kept."""
        with self._world_lock:
            if self._world is None:
                if self.scene_world is None:
                    raise RuntimeError("no scene world was given to the Proposer's tools")
                made = self.scene_world
                self._world = made() if callable(made) and not hasattr(made, "restore") else made
            return self._world


    def _once(self, name: str, make: Callable[[], Any]) -> Any:
        with self._world_lock:
            if name not in self._kept:
                self._kept[name] = make()
            return self._kept[name]

    def forms(self) -> tuple[str, ...]:
        """The scene forms beyond those of 1.0 this campaign enables."""
        return tuple(self.method("scene_forms"))

    def parts(self) -> list[str]:
        """The parts of fixtures a trial may ask to be moved, when the campaign enables that form."""
        return self._once("parts", lambda: sorted(scenes.parts(self.world()))) if "opening" in self.forms() else []

    def covered(self) -> dict[str, list[str]]:
        """The surfaces covered from above, with the starts at which they are, told when the campaign gives the full account."""
        return self._once("covered", lambda: scenes.covered(self.world(), list(self.ops().starts))) if self.method("scene_account") == "full" else {}

    def account(self) -> list[str]:
        """The sentences ``scene_ops`` adds under the campaign's options, made once (they read the scene world)."""
        def made() -> list[str]:
            told: list[str] = []
            if self.method("scene_account") == "full":
                world, starts = self.world(), list(self.ops().starts)
                told += scenes.account(self.ops(), covered_at=self.covered(), alike_at=scenes.alike(world, starts), side=scenes.camera_side(world))
            return told + scenes.forms_account(self.forms())

        return self._once("account", made)


def operations_of(world: Any, starts: Sequence[str], *, during: bool = True) -> learning_cycle.Operations:
    """The scene operations of a task from its scene world, by today's rule (``deploy/host/sheet.py``): movable things, every
    thing and fixture as a reference, the surfaces the benchmark names on a fixture."""
    things, fixtures = sorted(world.w.things.values()), sorted(world.w.fixtures.values())
    return learning_cycle.Operations(starts=tuple(starts), movable=tuple(things), references=tuple(sorted({*things, *fixtures})),
                                     surfaces=tuple(sorted(world.surfaces)), account=2, during=during, max_operations=QUOTAS["operations"],
                                     max_trials_per_proposal=QUOTAS["trials"])


def real_scene_world(starts: Mapping[str, int], *, suite: str, task_id: int, world_file: Path | str | None = None) -> Callable[[], Any]:
    """A function that makes the Host's CPU scene world of a task (``deploy/host/scene_world_pool.py``) when first needed.

    It needs, in the Host's process: the LIBERO, robosuite, MuJoCo and ``cap_harness`` imports of the ASPIRE environment,
    the benchmark's task files, and the CPU (no renderer, no camera, no service, no GPU). Building it resets the
    environment at every start's seed, which takes some seconds, and so does each place tried then.
    """
    from friday_agent.cycle_host import world_from_file

    path = Path(world_file) if world_file is not None else Path(__file__).resolve().parents[3] / "deploy" / "host" / "scene_world_pool.py"
    registered = {"learning_task": {"suite": suite, "task_id": int(task_id)}, "starts": {"development": {name: {"native_seed": int(seed)} for name, seed in starts.items()}}}
    return lambda: world_from_file(path)(registered)


# ------------------------------------------------------------------------------ the slim proposal
def full_form(slim: Mapping[str, Any]) -> dict[str, Any]:
    """The proposal of today's form a slim proposal stands for: what the rule functions read.

    Fields the slim form dropped (``decision``, ``reason``, ``evidence``, ``explanations``, ``expected``) are completed by
    the Host with values the rules take, so that no finding is ever about them; ``predicts`` moves from each trial to the
    list today's form has; a trial's ``name`` defaults to ``t1``, ``t2`` and its ``kind`` to ``case``.
    """
    full: dict[str, Any] = {"decision": "trial", "question": slim.get("question"), "reason": HOST_COMPLETED, "evidence": [], "explanations": [HOST_COMPLETED],
                            "assumption": slim.get("assumption"), "exercises": slim.get("exercises"), "trials": [], "predicts": [], "expected": []}
    if "retests" in slim:
        full["retests"] = slim["retests"]
    trials = slim.get("trials")
    if not isinstance(trials, list):
        full["trials"] = trials
        return full
    for index, trial in enumerate(trials):
        if not isinstance(trial, Mapping):
            full["trials"].append(trial)
            continue
        told = {key: value for key, value in trial.items() if key not in ("predicts", "case")}
        told.setdefault("name", f"t{index + 1}")
        told.setdefault("kind", "case")
        full["trials"].append(told)
        name = told["name"]
        if "predicts" in trial:
            predicts = trial["predicts"]
            full["predicts"].append({**(dict(predicts) if isinstance(predicts, Mapping) else {}), "trial": name})
        full["expected"].append({"trial": name if isinstance(name, str) else "", "if": 1, "observable": HOST_COMPLETED})
    return full


def _unique(texts: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(texts))


def proposal_findings(slim: Any, *, operations: learning_cycle.Operations, skills: Sequence[str], open_questions: Sequence[str], asked: int,
                      trials_left: int, questions_limit: int = QUOTAS["questions"], retests_left: int = QUOTAS["retests"], records: Sequence[str] = (),
                      retests_limit: int = QUOTAS["retests"], forms: Sequence[str] = (), parts: Sequence[str] = ()) -> list[str]:
    """Every finding against a slim proposal, all at once, in today's sentences; empty when it can be taken. Static: nothing runs."""
    if not isinstance(slim, Mapping):
        return ["a proposal is one JSON object"]
    found = [f"`{key}` is not a field of a proposal: it has {', '.join(f'`{name}`' for name in SLIM_FIELDS)}" for key in slim if key not in SLIM_FIELDS]
    full = full_form(slim)
    trials = full["trials"] if isinstance(full["trials"], list) else []
    found += _case_findings(slim.get("trials"))
    found += [text for trial in trials for text in scenes.findings(trial, operations, forms, parts)]
    found += learning_cycle.proposal_refusals(cycle_five.without_placements(full), operations=operations, records=list(records), trials_left=trials_left, cases=None)
    found += [text.replace("`current/skill_model.json`", texts.SKILLS_NAMED) for text in cycle_four.proposal_refusals(full, skills=sorted(skills), open_questions=list(open_questions))]
    if slim.get("retests") is None and asked >= questions_limit:
        # Today's rule when no question is left (``cycle_core.proposal_take``, framework 0.44.0): only the retest of an open question is taken.
        if open_questions:
            found.append(f"the {questions_limit} question(s) of this task are asked: this proposal may test an open question again "
                         f"(`\"retests\"`: one of {list(open_questions)}) or the Proposer finishes, and a proposal of another question is not taken")
        else:
            found.append(f"the {questions_limit} question(s) of this task are asked and no open question is left to test again: a proposal is not taken; `finish` ends the Proposer's part")
    elif slim.get("retests") is not None and retests_left <= 0:
        found.append(f"the {retests_limit} retest(s) of an open question of this task are used")
    return _shaped(slim["trials"], found) if "trials" in slim else _unique(found)


GIVEN_AS = "{where} was given as {given}; it takes {takes}, given as such and not as a text of it"


def _shaped(trials: Any, found: Sequence[str]) -> list[str]:
    """``found``, once each, with what was given in another shape than its field takes told first, by what it was given as and what it
    takes. The sentences the rules give about such a field are left out: they read a text, or one object where a list
    belongs, as a list that is too long or as fields that are missing, and whoever sent it reads that its list is a list."""
    kinds = {str: "a text", Mapping: "one object", list: "a list", type(None): "null"}

    def told(where: str, value: Any, takes: str) -> str:
        return GIVEN_AS.format(where=where, given=next((said for kind, said in kinds.items() if isinstance(value, kind)), "a number or a truth value"), takes=takes)

    shapes: list[str] = []
    derived: list[str] = []  # how the sentences that say the same less plainly begin
    if not isinstance(trials, list):
        shapes.append(told("`trials`", trials, "a list of trials, each an object"))
        derived.append("a proposal of a trial lists at least one under `trials`")
    for index, trial in enumerate(trials if isinstance(trials, list) else ()):
        if not isinstance(trial, Mapping):
            shapes.append(told(f"trial {index + 1}", trial, "an object"))
            derived.append(f"trial {index + 1} is a mapping")
            continue
        name = trial.get("name", f"t{index + 1}")
        placements = trial.get("placements")
        if "placements" in trial and not isinstance(placements, list):
            shapes.append(told(f"`placements` of `{name}`", placements, f"a list of objects, each {'; or '.join(PLACEMENT_FORMS)}"))
            derived.append(f"trial `{name}`: `placements` is a list of at most")
        for number, placement in enumerate(placements if isinstance(placements, list) else ()):
            if not isinstance(placement, Mapping):
                shapes.append(told(f"placement {number + 1} of `{name}`", placement, f"an object, {'; or '.join(PLACEMENT_FORMS)}"))
                derived.append(f"trial `{name}`, placement {number + 1}: a placement is a mapping")
        if trial.get("during") is not None and not isinstance(trial["during"], Mapping):
            shapes.append(told(f"`during` of `{name}`", trial["during"], f"an object, {'; or '.join(DURING_FORMS)}"))
            derived.append(f"trial `{name}`, `during`: `during` is one change, a mapping")
        if "predicts" in trial and not isinstance(trial["predicts"], Mapping):
            shapes.append(told(f"`predicts` of `{name}`", trial["predicts"], PREDICTS_FORM))
            derived.append(f"`predicts` of `{name}`: ")
    return _unique([*shapes, *(text for text in found if not text.startswith(tuple(derived)))] if derived else found)


def _case_findings(trials: Any) -> list[str]:
    """A case of the catalog is no field of the slim form (the catalog is not offered): told in the words today's rule uses for an unknown field."""
    if not isinstance(trials, list):
        return []
    return [f"trial `{trial.get('name', f't{index + 1}')}`: `case` is not a field of a trial" for index, trial in enumerate(trials) if isinstance(trial, Mapping) and "case" in trial]


def trial_findings(trial: Any, operations: learning_cycle.Operations, *, forms: Sequence[str] = (), parts: Sequence[str] = ()) -> list[str]:
    """The findings of :func:`proposal_findings` that are about one trial alone (what ``scene_check`` checks before the scene)."""
    probe = {"question": HOST_COMPLETED, "assumption": HOST_COMPLETED, "exercises": [], "trials": [trial]}
    full = full_form(probe)
    found = _case_findings([trial])
    found += [text for one in full["trials"] for text in scenes.findings(one, operations, forms, parts)]
    found += learning_cycle.proposal_refusals(cycle_five.without_placements(full), operations=operations, records=[], trials_left=1, cases=None)
    return _shaped([trial], found)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=repr)


def scene_digest(trial: Mapping[str, Any]) -> str:
    """What a realisation depends on: the trial's name (it is in the sentences), start, placements and change during the episode."""
    return hashlib.sha256(_canonical({key: trial.get(key) for key in ("name", "start", "placements", "during")}).encode("utf-8")).hexdigest()


def _plain(value: Any) -> Any:
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    return repr(value)


# ------------------------------------------------------------------------------ the seal
def proposer_words(ctx: Any, *, public: Sequence[str] | None = None) -> set[str]:
    """The texts the Proposer wrote in the task that may reach no other role, from the task's event log, by today's filter
    (:func:`friday_one.questions.words`): questions, trial names and what it could not express of four characters or more;
    its assumptions, notes, the ``because`` of its predictions, names only checked and why it finished of twelve or more;
    refused proposals alike. A text made of the task's own words is left out: ``public`` (default: the instruction and the
    public names of the :class:`Bench` in ``ctx.extra["proposer"]``). Track M scans everything bound for the Actor against
    it (:func:`scanner`, and :func:`friday_agent.learning_cycle.leaks` for files)."""
    if ctx is None or getattr(ctx, "events", None) is None:
        return set()
    if public is None:
        bench = (getattr(ctx, "extra", None) or {}).get("proposer")
        public = bench.public() if isinstance(bench, Bench) else ()
    return questions.words(ctx.events.read(), getattr(ctx, "task", None), public=public)


def scanner(words: Sequence[str] | set[str]) -> Callable[[str], list[str]]:
    """``scan(text) -> the words found``, by :func:`friday_agent.learning_cycle.leaks`'s rule: case ignored, texts of four characters or more."""
    needles = sorted({word.strip() for word in words if isinstance(word, str) and len(word.strip()) >= 4})
    lowered = [(word, word.lower()) for word in needles]

    def scan(text: str) -> list[str]:
        told = str(text).lower()
        return [word for word, needle in lowered if needle in told]

    return scan


# ------------------------------------------------------------------------------ what a scene check may say
# Design §15, amendment 4 (REVIEW-opus finding 4): a scene check does not say whether the task is already complete in a
# scene; the take at `propose` does, as today, and a proposal refused for it charges one scene check of the question (the
# question itself when none is left). What a thing set touches is not named: it is one with whether the thing rests,
# upright, on what it was set on, and on that alone.
COMPLETE = "the task is already complete in this scene"  # learning_cycle.feasibility_refusals' sentence, told at `propose` only
_SETTLED_TODAY = "does not stand upright and at rest where it is set"  # learning_cycle.feasibility_refusals
SETTLED = "is not at rest, upright, on what it is set on and on nothing else"


def _folded(text: str) -> str:
    return str(text).replace(_SETTLED_TODAY, SETTLED)


class _SceneTold:
    """The scene world as the Proposer's checks read it: every fact as the world has it, but a thing that is not upright, not
    at rest, not on what it was set on or that touches another thing is told in one sentence (:data:`SETTLED`), and whether
    the task holds in the scene is read only when ``completion``. ``raw``: the world's own facts, for the Host's record."""

    def __init__(self, world: Any, *, completion: bool) -> None:
        self._world, self._completion = world, completion
        self.raw: list[dict[str, Any]] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self._world, name)

    def facts(self) -> dict[str, Any]:
        facts = self._world.facts()
        self.raw.append(facts)
        things = {}
        for thing, told in (facts.get("things") or {}).items():
            told = dict(told)
            alone = bool(told.get("upright")) and bool(told.get("at_rest")) and told.get("on_the_table_or_a_support") is not False and not told.get("touches")
            told.update(upright=alone, at_rest=alone, touches=[])
            if "on_the_table_or_a_support" in told:
                told["on_the_table_or_a_support"] = True
            things[thing] = told
        return {**facts, "things": things, "goal_holds": bool(facts.get("goal_holds")) and self._completion}


# ------------------------------------------------------------------------------ the tool set
class _Proposer:
    """The tools' shared state in one conversation: a lock, the realisations already made, the trials in flight."""

    def __init__(self, ctx: Any, bench: Bench) -> None:
        self.ctx, self.bench = ctx, bench
        self.lock = threading.RLock()
        self.realised: dict[str, dict[str, Any]] = {}
        self.worker: threading.Thread | None = None
        self.done = threading.Event()
        self.done.set()
        self.rows: dict[str, tuple[Any, list[Mapping[str, Any]]]] = {}
        self.place = Path(ctx.host) / "proposer"
        self.gpu_wait_s = 0.0  # what this conversation's trial runs waited at the GPU gate, as their runs tell it

    # ---- records
    def events(self) -> list[Mapping[str, Any]]:
        return list(self.ctx.events.read()) if self.ctx.events is not None else []

    def append(self, kind: str, **fields: Any) -> None:
        with self.lock:
            self.ctx.events.append(kind, task=self.ctx.task, **fields)

    def book(self) -> questions.Book:
        return questions.fold(self.events(), self.ctx.task)

    def host_line(self, name: str, row: Mapping[str, Any]) -> None:
        self.place.mkdir(parents=True, exist_ok=True)
        with open(self.place / name, "a", encoding="utf-8") as stream:
            stream.write(json.dumps({"time": time.time(), **row}, ensure_ascii=False, default=_plain) + "\n")

    def reply(self, value: Any) -> str:
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1, default=_plain)
        if len(text) > MAX_TEXT:
            text = text[:MAX_TEXT] + "\n[cut by the Host at its limit of a result: ask for less]"
        hits = self.ctx.scan(text) if callable(getattr(self.ctx, "scan", None)) else []
        if hits:
            raise Refusal("The Host withheld this result: it holds text this role may not be given.", spent=False)
        return text

    # ---- what the Proposer holds
    def trial_runs(self) -> list[RunRecord]:
        found = []
        for item in self.book().questions:
            for trial in item.get("trials") or ():
                read = item["readings"].get(trial["neutral"])
                if read and read.get("run"):
                    found.append(RunRecord(name=str(read["run"]), task=self.ctx.task, kind="trial", program=read.get("program"),
                                           scene=cycle_five.scene_words(trial), public=Path(read["public"]) if read.get("public") else None,
                                           verdict={"valid": read.get("valid"), "completed": read.get("completed"), **_principles(read.get("answers"))}))
        return found

    def visible(self) -> list[RunRecord]:
        given = list(self.bench.runs() or ())
        names = {run.name for run in given}
        return given + [run for run in self.trial_runs() if run.name not in names]

    def rows_of(self, run: RunRecord) -> list[Mapping[str, Any]]:
        if run.rows is not None or run.public is None:
            return run.read_rows()
        path = Path(run.public) / "record.jsonl"
        signature = (path.stat().st_mtime_ns, path.stat().st_size) if path.is_file() else None
        kept = self.rows.get(str(path))
        if kept is None or kept[0] != signature:
            kept = self.rows[str(path)] = (signature, run.read_rows())
        return kept[1]

    def run_named(self, name: Any) -> RunRecord:
        found = next((run for run in self.visible() if run.name == name), None)
        if found is None:
            raise Refusal(f"There is no run {str(name)[:80]!r} among the runs this conversation holds; `runs` lists them.", spent=False)
        return found

    # ---- the scene
    def realise(self, trial: Mapping[str, Any], *, completion: bool) -> dict[str, Any]:
        """The scene of one trial on the scene world, as today's take sets it up (CPU), read as :class:`_SceneTold` reads it:
        ``completion`` (the take at ``propose``) also refuses a scene in which the task is already complete; a scene check
        does not. Host-only details go to a host file."""
        digest = scene_digest(trial)
        key = f"{digest}:{'take' if completion else 'check'}"
        if key in self.realised:
            return self.realised[key]
        world = _SceneTold(self.bench.world(), completion=completion)
        asked = {key: trial[key] for key in ("name", "start", "placements", "during") if key in trial}
        realised = scenes.realise(world, asked, forms=self.bench.forms(), ladder=dict(self.bench.ladder))
        if "sight" in self.bench.forms() and not completion:
            realised["sight"], realised["sight_shares"] = scenes.sight(self.bench.world(), asked, realised)
        realised["refusals"] = [_folded(text) for text in realised["refusals"]]
        if trial.get("during") and not realised["refusals"]:
            realised["during_spec"] = cycle_five.during_spec(trial["during"], simulator_name=world.simulator_name,
                                                             note=f"Friday 1.0, task {self.ctx.task}: the one change the Proposer asked the host to make during the episode of the trial {trial.get('name')}")
        self.host_line("scenes.jsonl", {"trial": asked, "digest": digest, "completion_tested": completion, "refusals": realised["refusals"], "placed": realised.get("placed"),
                                        "facts": world.raw[-1] if world.raw else None, "goal_held_at_places": sum(1 for facts in world.raw if facts.get("goal_holds")),
                                        "operations_of_the_simulator": realised.get("operations"), "tried": realised.get("tried"), "shift": realised.get("shift"),
                                        "during_spec": realised.get("during_spec"),
                                        **{key: realised[key] for key in ("extended", "rests", "sight_shares") if key in realised}})
        self.realised[key] = realised
        return realised

    def nearness(self, spec: Mapping[str, Any] | None) -> dict[str, Any] | None:
        """Under ``proposer.change_rule`` ``must_come``: how close the runs on record of the program as it stands came to the moment
        of the change a trial asks for (``spec``, :func:`friday_one.host_changes.near`), with the sentence that says it: a fact of the program's
        own motion, whatever is asked. None without such a run, or when it could not be read."""
        if spec is None or self.bench.method("change_rule") != "must_come":
            return None
        try:
            runs = list(self.bench.motions())
            found = [one for one in (host_changes.near(SimpleNamespace(host_dir=place), spec) for place in runs) if one is not None]
            if not found:
                return None
            met, best = sum(came for came, _cm in found), (min if spec["kind"] == "standing_object_shifted_on_approach" else max)(cm for _came, cm in found)
            moment, nearest = texts.NEAREST[spec["kind"]]
            said = (texts.MOMENT_MET.format(met=met, n=len(found), moment=moment) if met
                    else texts.MOMENT_NOT_MET.format(n=len(found), moment=moment, nearest=nearest.format(cm=best)))
            return {"runs": len(found), "met": met, "nearest_cm": best, "told": said}
        except Exception as error:  # noqa: BLE001 - a fact beside the scene check, which stands without it
            self.host_line("errors.jsonl", {"where": "nearness", "error": f"{type(error).__name__}: {error}"})
            return None

    def checked(self, trial: Mapping[str, Any]) -> bool:
        return f"{scene_digest(trial)}:check" in self.realised

    # ---- the GPU gate
    def waited(self, seconds: Any) -> None:
        if isinstance(seconds, (int, float)) and seconds > 0:
            with self.lock:
                self.gpu_wait_s += float(seconds)

    # ---- counts
    def trials_left(self, book: questions.Book, *, retest: bool = False) -> int:
        in_all = self.bench.quotas.get("trials_in_all")
        if in_all:  # pooled: the questions share the trials; a retest has its own, as it always had
            return int(self.bench.quotas["trials"]) if retest else int(in_all) - sum(len(item.get("trials") or ()) for item in book.questions if item.get("retest_of") is None)
        total = int(self.bench.quotas["trials"]) * (int(self.bench.quotas["questions"]) + int(self.bench.quotas["retests"]))
        return total - len(book.neutrals())

    def scene_checks_left(self, book: questions.Book) -> int:
        return int(self.bench.quotas["scene_checks"]) - book.scene_checks.get(book.slot, 0)


def _principles(answers: Any) -> dict[str, Any]:
    answers = answers if isinstance(answers, Mapping) else {}
    return {"principle_1": answers.get("1"), "principle_2": answers.get("2")}


def _answers(principles: Any) -> dict[str, str]:
    """The registered verdict's word for each principle, keyed as :func:`friday_agent.cycle_four.trial_reading` reads them ("1", "2")."""
    found: dict[str, str] = {}
    for key, value in (principles or {}).items() if isinstance(principles, Mapping) else ():
        number = str(key).rsplit("_", 1)[-1]
        if number in ("1", "2"):
            found[number] = str(value)
    return found


def _slug(task: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(task).lower()).strip("-") or "task"


def _default_start(task: str, seed: int, case: tuple[str, str]) -> Any:
    from friday_one.episodes import Start  # track E: ``scene`` is ``(label of the cases, case)``

    return Start(task, seed, scene=case)


def _cases_root(state: _Proposer) -> Path:
    """Where the trials' cases are registered: the ``host_only`` of the run root the episodes read them from."""
    if state.bench.cases_root is not None:
        return Path(state.bench.cases_root)
    root = getattr(state.ctx.episodes, "run_root", None)
    return Path(root) / "host_only" if root is not None else Path(state.ctx.host)


# ------------------------------------------------------------------------------ trials
def _reading_text(item: Mapping[str, Any], read: Mapping[str, Any]) -> dict[str, Any]:
    reading = read.get("reading") or {}
    told: dict[str, Any] = {"question": item["question"], "trial": read.get("trial"), "run": read.get("run"), "valid": read.get("valid")}
    if read.get("valid"):
        told.update(completed=read.get("completed"), **_principles(read.get("answers")), signs=reading.get("signs"), counterexample=reading.get("counterexample"),
                    prediction_held=reading.get("prediction_held"), differs_in=reading.get("differs_in"), exercised=reading.get("exercised"),
                    question_open=reading.get("question_open"))
        if "change_made" in reading:
            told["change_made"] = reading["change_made"]
        if reading.get("recovered_after_the_change"):  # option proposer.recovery_rule
            told["recovered"] = True
        if "change" in reading:  # options proposer.change_rule and proposer.not_as_asked
            told["note"] = texts.OF_THE_CHANGE[reading["change"]] + (texts.ITS_SIGNS_COUNT if reading.get("signs_not_read") is None else texts.IT_IS_NOT_READ)
    else:
        told["note"] = "neither the run nor its one retry under a new name was valid: the trial shows nothing of the question and is not read"
    before = [name for name in read.get("invalid_runs") or () if name != read.get("run")]
    if before:
        told["runs_not_valid"] = before
    return told


def episode_outputs(run: Any, verdict: Any) -> dict[str, Any]:
    """What the log keeps of one formal run and its verdict: enough to read it again after a restart without running it."""
    valid = bool(getattr(verdict, "valid", False)) and getattr(run, "valid", True) is not False
    return {"run": str(run.name), "directory": None if getattr(run, "directory", None) is None else str(run.directory),
            "host_dir": None if getattr(run, "host_dir", None) is None else str(run.host_dir), "valid": valid,
            "completed": bool(getattr(verdict, "completed", False)) if valid else None, "principles": dict(getattr(verdict, "principles", None) or {}) if valid else {},
            "gpu_wait_s": getattr(run, "gpu_wait_s", None)}


def formal_episode(ctx: Any, step_id: str | None, bundle: Any, start: Any, purpose: str, *, waited: Callable[[Any], None] | None = None,
                   **inputs: Any) -> dict[str, Any]:
    """One formal run of ``bundle`` from ``start`` and its verdict, as :func:`episode_outputs`; the step ``step_id`` of the
    task's log when the log keeps steps (done already: its outputs, and nothing runs). The step is a CPU step around the
    call: the machine's episodes (``friday_one.machine.HostEpisodes``) make the run an episode step of their own, adopt it
    after a kill, and give the run on record when a counted run of the same program from the same start is asked for
    again. An exception is the episode's own: the step is closed as failed and the exception passes on. ``waited`` is given
    the seconds a run made now waited at the GPU gate (``Run.gpu_wait_s``, or ``EpisodeRefused.gpu_wait_s``)."""
    def made() -> dict[str, Any]:
        try:
            told = episode_outputs(*ctx.episodes.formal(bundle, start, purpose))
        except Exception as error:
            if waited is not None:
                waited(getattr(error, "gpu_wait_s", None))
            raise
        if waited is not None:
            waited(told.get("gpu_wait_s"))
        return told

    log = getattr(ctx, "events", None)
    if step_id is None or not hasattr(log, "step"):
        return made()
    with log.step(step_id, kind="cpu", **inputs) as step:
        if not step.done_already:
            step.done(**made())
    return dict(step.outputs or {})


def signs_of(outputs: Mapping[str, Any]) -> tuple[list[str], list[Mapping[str, Any]]]:
    """The registered signs of a valid run (``learning_cycle.counterexample_signs``) and its public rows."""
    rows = RunRecord(name=str(outputs.get("run")), task="", public=Path(outputs["directory"]) if outputs.get("directory") else None).read_rows()
    answers = _answers(outputs.get("principles"))
    return learning_cycle.counterexample_signs(completed=bool(outputs.get("completed")), contradicted=coverage_mod.contradicted(rows), answers=list(answers.values())), rows


def signs_under_a_change(campaign: Any, outputs: Mapping[str, Any], signs: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> tuple[list[str], dict[str, Any]]:
    """The signs of a valid run whose scene asks the Host for a change, as the campaign's options read them, and what is recorded of
    the change: ``change_made``, once it was made ``after_the_change`` (:func:`friday_one.host_changes.shown`), and where the Host failed to make it
    ``change_failed`` (:func:`friday_one.host_changes.failed`), under every option.

    ``proposer.recovery_rule`` ``after_change``: a run that recovered shows no sign, though the step under way when the change came
    ended otherwise than predicted (``recovered_after_the_change``). ``proposer.not_as_asked`` ``void``: a run in another scene than the one
    asked for (``retested.ANOTHER_SCENE``) shows none either way; what it showed is kept as ``signs_not_read``. The defaults leave the signs as they
    are, and so does every value of ``proposer.change_rule``."""
    run = SimpleNamespace(host_dir=outputs.get("host_dir"), directory=outputs.get("directory"))
    after = host_changes.shown(run, rows, completed=outputs.get("completed"), violated="violated" in _answers(outputs.get("principles")).values())
    failed = host_changes.failed(run)
    more: dict[str, Any] = {"change_made": host_changes.made(run), **({} if after is None else {"after_the_change": after}), **({} if failed is None else {"change_failed": failed})}
    if methods.value(campaign, "proposer.not_as_asked") == "void" and retested.change_of(True, more) in retested.ANOTHER_SCENE:
        return [], {**more, "signs_not_read": list(signs)}
    if after is not None and signs and after["recovered"] and methods.value(campaign, "proposer.recovery_rule") == "after_change":
        return [], {**more, "recovered_after_the_change": True}
    return list(signs), more


def _run_trial(state: _Proposer, item: Mapping[str, Any], trial: Mapping[str, Any]) -> None:
    ctx, bench = state.ctx, state.bench
    ids = {"question": item["question"], "trial": trial["name"], "neutral": trial["neutral"]}
    prefix = bench.step_prefix if bench.step_prefix is not None else f"{(getattr(ctx, 'extra', None) or {}).get('T', 'T')}:challenge:"
    # Today's rule for every taken run (``cycle_core.runs_take``: validity, one retry): a run that is not valid is made once more
    # under a name of its own; when that one is not valid either, the trial has no reading. No run is charged to a budget: the
    # trials of a question are counted, not their runs. The runs already found not valid are in the log (a walk that resumes).
    # Each run is a step of the task's log: a run that ended before a kill is read from the step and not made again.
    invalid = [str(name) for name in (item.get("invalid") or {}).get(trial["neutral"]) or ()]
    told: dict[str, Any] | None = None
    log = getattr(ctx, "events", None)
    while len(invalid) <= bench.retries:
        step_id = f"{prefix}{item['question']}:{trial['neutral']}:run:{len(invalid) + 1}"
        if not (hasattr(log, "state") and log.state().is_done(step_id)) and not any(
                event.get("kind") == questions.TRIAL_STARTED and event.get("step") == step_id for event in state.events()):
            # once per run step, whatever restarts come between it and the run's end (an episode that ended before a restart
            # was counted when it started; one a kill cut and the restart made again is the same step)
            state.append(questions.TRIAL_STARTED, **ids, step=step_id)
        try:
            # The registered case: the episode starts from its seed, restores its scene and carries its change (``skill_round.case_start``, track E).
            seed = int(bench.starts[trial["start"]])
            start = (bench.make_start or _default_start)(ctx.task, seed, (item["label"], trial["neutral"]))
            told = formal_episode(ctx, step_id, _now(bench.bundle), start, bench.purpose, waited=state.waited, task=ctx.task, seed=seed,
                                  case=[item["label"], trial["neutral"]], program=_now(bench.program))
        except Exception as error:  # noqa: BLE001 - recorded; the trial stays pending and is run again by run_pending
            # A refusal of the Host's episodes (``EpisodeRefused.reasons``) is recorded as such: the stage stops for the operator.
            refused = [str(reason) for reason in getattr(error, "reasons", None) or ()] if type(error).__name__ == "EpisodeRefused" else None
            state.append(questions.TRIAL_FAILED, **ids, error=f"{type(error).__name__}: {str(error)[:500]}", refused=refused)
            return
        if told["valid"]:
            break
        retried = len(invalid) < bench.retries
        state.append(questions.TRIAL_INVALID, **ids, run=told["run"], attempt=len(invalid) + 1, retried=retried)
        invalid.append(told["run"])
        told = None
    if told is None:  # neither run was valid (or the log already held both): no reading
        state.append(questions.TRIAL_READ, **ids, run=invalid[-1], public=None, host=None, program=_now(bench.program), valid=False, completed=None, answers={},
                     reading=None, invalid_runs=invalid, **questions.outcome_of({"valid": False}, during=bool(trial.get("during"))))
        return
    completed, answers = bool(told["completed"]), _answers(told["principles"])
    signs, rows = signs_of(told)
    changed: dict[str, Any] = {}
    if trial.get("during"):
        signs, changed = signs_under_a_change(bench.methods, told, signs, rows)
    reading = cycle_four.trial_reading(predicted=trial.get("predicts"), completed=completed, answers=answers, executed=coverage_mod.executed(rows),
                                       exercises=list(item.get("exercises") or ()), signs=signs)
    if trial.get("during"):
        # Today's rule (framework 0.52.0): when the moment of the change never came, nothing was changed; the prediction is not read and the question stays open.
        reading.update({key: value for key, value in changed.items() if key not in ("after_the_change", "change_failed")})
        # So it is under the options when it came and is not on record as having come as asked; whether its signs count is another matter (``retested.counts``).
        # A change that did not come needs no word more, unless the Host failed to make it.
        change = retested.change_of(True, changed)
        if change != retested.DID_NOT_COME and changed["change_made"] is not None and retested.counts(valid=True, signs=(), change=change, strict=bench.method("change_rule") == "must_come", void=bench.method("not_as_asked") == "void") is None:
            reading["change"] = change
        if changed["change_made"] is not True or "change" in reading:
            reading.update(prediction_held=None, question_open=True)
    after = {key: changed[key] for key in ("after_the_change", "change_failed") if key in changed}
    state.append(questions.TRIAL_READ, **ids, run=told["run"], public=told["directory"], host=told["host_dir"], program=_now(bench.program), valid=True,
                 completed=completed, answers=answers, reading=reading, invalid_runs=invalid,
                 **after, **questions.outcome_of({"valid": True, "reading": reading, **after}, during=bool(trial.get("during"))), new_cells=_new_cells(state, told["run"], rows),
                 skills=_shown_of(state, told["run"], rows, item))
    frames = getattr(ctx, "frames", None)
    if frames is not None and hasattr(frames, "permit") and told["directory"]:
        try:
            frames.permit(SimpleNamespace(name=told["run"], directory=Path(told["directory"])))  # the Proposer may look at the frames of a run it holds
        except Exception as error:  # noqa: BLE001 - the reading stands; the frames are not offered
            state.host_line("errors.jsonl", {"where": "frames", "run": told["run"], "error": f"{type(error).__name__}: {error}"})


def _new_cells(state: _Proposer, name: str, rows: Sequence[Mapping[str, Any]]) -> list[str] | None:
    """What this run showed of the claims (:func:`friday_one.coverage.cells`) that no run the Proposer held before it had: the
    Host's measure of what the trial added, told to no role. None when a record could not be read."""
    try:
        before: set[str] = set()
        for run in state.visible():
            if run.name != name:
                before |= coverage_mod.cells(state.rows_of(run))
        return sorted(coverage_mod.cells(rows) - before)
    except Exception as error:  # noqa: BLE001 - a measure of the Host's: the reading stands without it
        state.host_line("errors.jsonl", {"where": "new_cells", "run": name, "error": f"{type(error).__name__}: {error}"})
        return None


def _origins_of(state: _Proposer, exercises: Any) -> list[dict[str, Any]] | None:
    """Which implementation each skill a question names is (``stage_challenge.origins``), as the program stands when it is asked: a
    program may take another version later. Kept for the records and told to no role; None when it could not be read."""
    try:
        held = _now(state.bench.origins)
        return [{"skill": name, **dict(held.get(name) or {"from": None})} for name in dict.fromkeys(exercises or ()) if isinstance(name, str)]
    except Exception as error:  # noqa: BLE001 - a record of the Host's: the question stands without it
        state.host_line("errors.jsonl", {"where": "origins", "error": f"{type(error).__name__}: {error}"})
        return None


def _shown_of(state: _Proposer, name: str, rows: Sequence[Mapping[str, Any]], item: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    """What a trial's run showed of each skill its question names (:func:`friday_one.coverage.shown`), with the implementation the
    question was asked of: the evidence of a trial is of that entry, version and instance, or of the program's own skill."""
    try:
        asked = {told["skill"]: told for told in item.get("skills") or ()}
        return [{**asked.get(skill, {"skill": skill}), **told} for skill, told in coverage_mod.shown(rows, list(item.get("exercises") or ())).items()]
    except Exception as error:  # noqa: BLE001 - as above: the reading stands without it
        state.host_line("errors.jsonl", {"where": "shown", "run": name, "error": f"{type(error).__name__}: {error}"})
        return None


def _run_question(state: _Proposer, name: str) -> None:
    try:
        for question, trial in state.book().pending():
            if question["question"] == name:
                _run_trial(state, question, trial)
    except Exception as error:  # noqa: BLE001 - a fault of the Host's own reading; recorded, the trial stays pending
        state.host_line("errors.jsonl", {"where": "trials", "question": name, "error": f"{type(error).__name__}: {error}"})
    finally:
        state.done.set()


def _gate_share(state: _Proposer, waited_before: float, call: CallContext) -> float:
    """The seconds of ``call``'s own time the runs of the question's worker waited at the GPU gate, as the episodes tell
    the waits while they go (:func:`friday_one.episodes.gate_seconds`); episodes that do not: what the runs that ended
    during the call waited (``Run.gpu_wait_s``), all of it within the call since the worker started in it."""
    from friday_one.episodes import gate_seconds

    told = gate_seconds(state.worker, float(call.started), time.time())
    seconds = told[0] if told is not None else state.gpu_wait_s - waited_before
    return math.floor(max(0.0, seconds) * 1000.0) / 1000.0


def _start_trials(state: _Proposer, name: str) -> None:
    with state.lock:
        state.done.clear()
        state.worker = threading.Thread(target=_run_question, args=(state, name), name=f"proposer-trials-{name}", daemon=True)
        state.worker.start()


def _untold(state: _Proposer) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    book = state.book()
    return [(item, read) for item in book.questions for neutral, read in item["readings"].items() if neutral not in book.told]


def _tell(state: _Proposer, found: Sequence[tuple[Mapping[str, Any], Mapping[str, Any]]]) -> list[dict[str, Any]]:
    if found:
        state.append(questions.READINGS_TOLD, neutrals=[read["neutral"] for _item, read in found])
    book = state.book()
    told = [_reading_text(item, read) for item, read in found]
    for entry in told:
        item = book.question(entry["question"])
        if item is not None and not book.pending():
            entry["question_now_open"] = book.is_open(item)
    return told


def _state(ctx: Any) -> _Proposer:
    found = ctx.extra.get("proposer_tools")
    if not isinstance(found, _Proposer):
        raise RuntimeError("the Proposer's tools are not registered in this context")
    return found


def pending(ctx: Any) -> list[dict[str, Any]]:
    """Trials accepted and not read (a restart while they ran, or an episode that failed): ``{question, trial, neutral}``."""
    return [{"question": item["question"], "trial": trial["name"], "neutral": trial["neutral"]} for item, trial in questions.fold(ctx.events.read(), ctx.task).pending()]


def run_pending(ctx: Any) -> int:
    """Run the trials :func:`pending` lists, in this thread (the machine, at a restart), once the trials in flight are done.
    Returns how many were run."""
    state = _state(ctx)
    state.done.wait()
    count = 0
    with state.lock:
        for item, trial in state.book().pending():
            _run_trial(state, item, trial)
            count += 1
    return count


def wait_trials(ctx: Any, timeout: float | None = None) -> bool:
    """Wait for the trials in flight; True when none is."""
    return _state(ctx).done.wait(timeout)


def deliver(ctx: Any) -> str | None:
    """The readings not yet given to the Proposer, as the text the Host resumes the conversation with; None when there are none. Marks them given."""
    state = _state(ctx)
    found = _untold(state)
    if not found:
        return None
    return state.reply({"readings": _tell(state, found)})


def untold_readings(ctx: Any) -> list[tuple[str, dict[str, Any]]]:
    """The readings not yet given to the Proposer, ``(neutral name, what it is told)``, oldest first; nothing is marked
    (:func:`mark_told` does, once the text that holds them is on record)."""
    return [(str(read["neutral"]), _reading_text(item, read)) for item, read in _untold(_state(ctx))]


def readings_of(ctx: Any, names: Sequence[str]) -> list[tuple[str, dict[str, Any]]]:
    """The readings of the trials of the questions ``names``, told or not, ``(neutral name, what it is told)``: what a
    turn taken again after a kill is told of the questions its cut call registered."""
    book = _state(ctx).book()
    return [(str(read["neutral"]), _reading_text(item, read)) for item in book.questions if item["question"] in set(names) for read in item["readings"].values()]


def mark_told(ctx: Any, neutrals: Sequence[str]) -> None:
    """Record that the readings of ``neutrals`` were given to the Proposer (those already recorded are passed over)."""
    state = _state(ctx)
    new = [str(name) for name in neutrals if str(name) not in state.book().told]
    if new:
        state.append(questions.READINGS_TOLD, neutrals=new)


def finished(ctx: Any) -> bool:
    return questions.fold(ctx.events.read(), ctx.task).finished is not None


# ------------------------------------------------------------------------------ handlers
def _coverage(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    bench = state.bench
    named = arguments.get("runs")
    runs = state.visible()
    if named:
        unknown = [name for name in named if name not in {run.name for run in runs}]
        if unknown:
            raise Refusal(f"These are no runs this conversation holds: {unknown[:8]}; `runs` lists them.", spent=False)
        runs = [run for run in runs if run.name in named]
    if bench.method("coverage_account") == "claims":
        told: dict[str, Any] = {"this_task": _claims(state, runs)}
    else:
        told = {"this_task": coverage_mod.coverage(runs, source=_now(bench.source), declaration=_now(bench.declaration), rows_of=state.rows_of)}
    if arguments.get("scope") == "campaign":
        by_task: dict[str, list[RunRecord]] = {}
        for run in bench.earlier_runs() or ():
            by_task.setdefault(run.task, []).append(run)
        told["earlier_tasks"] = {task: coverage_mod.coverage(by_task[task], rows_of=state.rows_of) for task in bench.earlier_tasks if task in by_task}
    return state.reply(told)


def _claims(state: _Proposer, runs: Sequence[RunRecord]) -> dict[str, Any]:
    """The counts by claim of the program that runs now (option ``proposer.coverage_account``), beside the counts by skill."""
    bench = state.bench
    program, version_of = _now(bench.program), bench.version_of
    told = coverage_mod.coverage(runs, declaration=_now(bench.declaration), rows_of=state.rows_of)
    by_claim = coverage_mod.claims(runs, program=program, rows_of=state.rows_of, scopes=None if bench.scopes is None else bench.scopes(),
                                   scheme=methods.value(bench.methods, "evidence.identity_scheme"),
                                   version_of=version_of or (lambda name: (_now(bench.source), _now(bench.declaration)) if name == program else None))
    return {"runs": by_claim["runs"], "skills": told["skills"], "claims": by_claim["claims"], "considered_omitted": told["considered_omitted"], "functions": by_claim["functions"],
            "how_it_is_counted": texts.CLAIMS_BASIS}


def _runs(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    listed = []
    for run in state.bench.runs() or ():
        verdict = dict(run.verdict or {})
        listed.append({"run": run.name, "kind": run.kind, "scene": run.scene, "program": run.program, **{key: verdict.get(key) for key in ("valid", "completed", "principle_1", "principle_2")}})
    book = state.book()
    trials = [_reading_text(item, read) for item in book.questions for read in item["readings"].values()]
    untold = _untold(state)
    if untold:
        _tell(state, untold)
    return state.reply({"runs": listed, "trials": trials, "pending": [{"question": item["question"], "trial": trial["name"]} for item, trial in book.pending()]})


def _run_view(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    """One part of a run this conversation holds, from its public record, in the forms of the Actor's ``run_view`` (track F)."""
    from friday_one import report
    from friday_one.tools_actor import digest_text

    run = state.run_named(arguments.get("run"))
    if run.public is None:
        raise Refusal(f"The run {run.name} has no public record to read.", spent=False)
    kind, _, span = str(arguments.get("part") or "digest").partition(":")
    if kind not in VIEW_PARTS:
        raise Refusal("`part` is one of digest, result, frames, plan[:a-b], calls[:a-b], monitor[:a-b].", spent=False)
    digest = report.practice_report(Path(run.public), name=run.name)
    if kind == "digest":
        return state.reply(digest_text(digest))
    if kind == "result":
        return state.reply({"result": digest.get("result"), "stdout_tail": digest.get("stdout_tail")})
    if kind == "frames":
        head, frames = "Frames of this run whose images the record keeps (see them with `look`): ", digest.get("frames") or ()
        named, spans = head + ", ".join(frames) + "\n", run_texts.frames_told(frames)
        # over the limit of a result the list would lose its end: the same steps as spans, in the form of the Actor's tool
        return state.reply(f"{head}{spans['id']}, the steps {spans['steps']}\n" if len(named) > MAX_TEXT and isinstance(spans, dict) else named)
    items = (digest.get("plan") or {}).get("rows", []) if kind == "plan" else report.call_log(Path(run.public)) if kind == "calls" else digest.get("monitor") or []
    found = re.fullmatch(r"(\d+)(?:-(\d+))?", span) if span else None
    if span and found is None:
        raise Refusal("A span is written `<from>-<to>` (0-based, both included).", spent=False)
    first = int(found.group(1)) if found else 0
    last = (int(found.group(2)) + 1 if found.group(2) else first + PAGE_ITEMS) if found else PAGE_ITEMS
    first, last = min(first, len(items)), min(max(first, last), len(items), first + PAGE_ITEMS)
    head = f"{kind} of {run.name}: items {first}-{max(first, last - 1)} of {len(items)} (ask `{kind}:<from>-<to>` for others)\n"
    return state.reply(head + "\n".join(json.dumps(item, default=str, separators=(",", ":")) for item in items[first:last]))


def _compare(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    first, second = state.run_named(arguments.get("a")), state.run_named(arguments.get("b"))

    def side(run: RunRecord) -> dict[str, Any]:
        rows = state.rows_of(run)
        planner = coverage_mod.planner_rows(rows)
        plans = [[step.get("skill") for step in (told.get("chosen") or {}).get("steps") or ()] for told in planner if told.get("kind") == "search" and isinstance(told.get("chosen"), Mapping)]
        end = next((told for told in reversed(planner) if told.get("kind") == "end"), {})
        verdict = dict(run.verdict or {})
        return {"run": run.name, "program": run.program, "scene": run.scene, "steps": coverage_mod.steps_of(rows), "plans": plans,
                "end": {key: end.get(key) for key in ("goal_observed", "why", "episode_end")} if end else None,
                "verdict": {key: verdict.get(key) for key in ("valid", "completed", "principle_1", "principle_2")} if verdict else None}

    a, b = side(first), side(second)
    key = lambda step: (step["skill"], step["key"], step["execution"], step["judgement"])  # noqa: E731
    diverge = next((index for index in range(max(len(a["steps"]), len(b["steps"])))
                    if index >= len(a["steps"]) or index >= len(b["steps"]) or key(a["steps"][index]) != key(b["steps"][index])), None)
    plan = next((index for index in range(max(len(a["plans"]), len(b["plans"])))
                 if index >= len(a["plans"]) or index >= len(b["plans"]) or a["plans"][index] != b["plans"][index]), None)
    window = 0 if diverge is None else max(0, diverge - 2)
    for told in (a, b):
        told["steps_from"] = window
        told["steps_in_all"] = len(told["steps"])
        told["steps"] = told["steps"][window: window + 30]
        told["plans_in_all"] = len(told["plans"])
        told["plans"] = told["plans"][:20]
    return state.reply({"first_diverging_step": diverge, "first_diverging_plan": plan, "a": a, "b": b})


def _history(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    events = [*(state.bench.earlier_events() or ()), *state.events()]
    tasks = [*state.bench.earlier_tasks, state.ctx.task]
    return state.reply(questions.history(events, tasks, str(arguments.get("query") or ""), offset=int(arguments.get("offset") or 0),
                                         full=state.bench.method("history_account") == "full", look=retested.reader(getattr(state.ctx.campaign, "dir", None))))


def _scene_ops(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    ops, quotas, book = state.bench.ops(), state.bench.quotas, state.book()
    told: dict[str, Any] = {
        "starts": list(ops.starts),
        "movable": list(ops.movable),
        "references": list(ops.references),
        "surfaces": list(ops.surfaces),
        "placement": {
            "forms": list(PLACEMENT_FORMS),
            "turn_deg": f"optional on every form, {-cycle_five.TURN_DEG:g} to {cycle_five.TURN_DEG:g}: a turn about the vertical, counter-clockwise seen from above",
            "gap_cm": list(cycle_five.GAP_CM),
            "T": "one of `movable`; R, A, B: one of `references` (`on` also takes one of `surfaces`); directions are the robot's",
            "no_coordinates": "a placement gives no coordinate; where exactly a thing comes to stand is the Host's to settle",
        },
        "trial": '{"name"?: lower-case letters, digits and -, "kind"?: "case" | "control", "start": one of `starts`, "placements": [at most '
                 f'{ops.max_operations}], "during"?: one change, "predicts": {{"completed": true | false, "principle_1": "met" | "violated", "principle_2": "met" | "violated", "because": one sentence}}}}',
        "counts": {"questions": quotas["questions"], "trials_a_proposal": quotas["trials"], "placements_a_trial": quotas["operations"],
                   "retests_of_an_open_question": quotas["retests"], "scene_checks_a_proposal": quotas["scene_checks"]},
        "left": {"questions": max(0, int(quotas["questions"]) - book.asked), "retests": max(0, int(quotas["retests"]) - book.retests),
                 "scene_checks_now": max(0, state.scene_checks_left(book)), "retestable": book.retestable(int(quotas["retests"])), "finished": book.finished is not None},
        "what_the_host_checks_of_a_scene": "it sets each named thing by its outline, lowers it to first contact and lets the scene come to rest without the robot; "
                                           "it stands behind the scene when the thing set is at rest, upright, on what it was set on and on nothing else, lies within "
                                           "the part of the table the task uses, and no other thing moved. Whether the robot can reach or see the thing is not "
                                           "checked: that is part of what a trial shows.",
        "what_only_propose_checks": "that the task is not already complete in a trial's scene before the robot moves. `scene_check` does not say it; a proposal "
                                    "refused for it uses one scene check of the proposal, and the question itself when no scene check is left.",
    }
    if ops.during:
        told["during"] = {
            "forms": list(DURING_FORMS),
            "when": list(WHEN_FORMS),
            "bounds_cm": {"by_cm": list(cycle_five.SHIFT_CM), "hand_within_cm": list(cycle_five.HAND_WITHIN_CM), "hand_travelled_cm": list(cycle_five.HAND_TRAVELLED_CM),
                          "after_carried_cm": list(cycle_five.CARRIED_CM)},
            "what_it_is": "one change the Host makes once during the episode, when its moment comes; nothing tells the program. When the moment never comes nothing is "
                          "changed, and the question stays open. Of a shift the scene check also checks that the thing, moved that far, would stand.",
        }
    if quotas.get("trials_in_all"):
        told["left"]["trials"] = max(0, state.trials_left(book))
    if state.bench.parts():
        told["parts"] = state.bench.parts()
    if state.bench.account():
        told["account"] = state.bench.account()
    return state.reply(told)


def _scene_check(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    trial = arguments.get("trial")
    with state.lock:
        book = state.book()
        if book.finished is not None:
            raise Refusal(FINISHED, spent=False)
        named = full_form({"trials": [trial]})["trials"][0] if isinstance(trial, Mapping) else trial
        name = named.get("name") if isinstance(named, Mapping) and isinstance(named.get("name"), str) else None
        form = trial_findings(trial, state.bench.ops(), forms=state.bench.forms(), parts=state.bench.parts())
        if form:
            state.append(questions.SCENE_CHECK, slot=book.slot, trial=name, digest=None, realised=False, stands=None, told=form, outcomes=[questions.finding_class(text) for text in form])
            return state.reply("\n".join([*form, "The scene was not set up: the trial is not in form. This used no scene check."]))
        digest = scene_digest(named)
        cached = state.checked(named)
        if not cached and state.scene_checks_left(book) <= 0:
            raise Refusal(f"The {state.bench.quotas['scene_checks']} scene checks of this proposal are used; the next proposal has its own.", spent=False)
        realised = state.realise(named, completion=False)  # never whether the task is complete in it (amendment 4)
        near = state.nearness(realised.get("during_spec"))
        told = list(realised["refusals"]) or [STANDS.format(name=name), *(realised.get("sight") or ()), *([near["told"]] if near else [])]
        state.append(questions.SCENE_CHECK, slot=book.slot, trial=name, digest=digest, realised=not cached, stands=not realised["refusals"], told=told,
                     **({"near": {key: value for key, value in near.items() if key != "told"}} if near else {}), outcomes=[questions.finding_class(text) for text in realised["refusals"]])
        left = state.scene_checks_left(state.book())
    return state.reply("\n".join([*told, f"Scene checks left for this proposal: {max(0, left)}."]))


def _register_cases(state: _Proposer, name: str, trials: Sequence[dict[str, Any]], realised: Mapping[str, Mapping[str, Any]]) -> str:
    """Register the trials' scenes as cases before anything runs (``skill_round.register_cases``, today's guarantee): the scene
    that stands as a file of one saved state, and the change during the episode as a registered perturbation."""
    import numpy as np

    from friday_agent import perturbation

    ctx = state.ctx
    root = _cases_root(state)
    base = f"{_slug(ctx.task)}-{name}"
    label, attempt = base, 1
    while skill_round.cases_path(root, label).exists():
        attempt += 1
        label = f"{base}-{attempt}"
    situations: dict[str, Any] = {}
    cases: dict[str, Any] = {}
    for trial in trials:
        neutral, told = trial["neutral"], realised[trial["digest"]]
        scene_file = None
        if trial.get("placements"):
            (state.place / "scenes").mkdir(parents=True, exist_ok=True)
            scene_file = state.place / "scenes" / f"{label}-{neutral}.npy"
            np.save(scene_file, np.stack([np.asarray(told["state"], dtype=np.float64)]), allow_pickle=False)
            os.chmod(scene_file, 0o600)
        situation: dict[str, Any] = {"variation": cycle_five.scene_words(trial), "intent": f"a trial of the challenge of {ctx.task}, chosen by the Proposer ({name})", "scene": None if scene_file is None else str(scene_file)}
        if trial.get("during") and told.get("during_spec"):
            spec = dict(told["during_spec"])
            perturbation.PerturbationSpec.from_mapping(spec)
            (state.place / "interventions").mkdir(parents=True, exist_ok=True)
            path = state.place / "interventions" / f"{label}-{neutral}.json"
            path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
            os.chmod(path, 0o600)
            situation["perturbation"] = str(path)
        situations[neutral] = situation
        cases[neutral] = {"situation": neutral, "seed": int(state.bench.starts[trial["start"]]), "group": "development"}
    skill_round.register_cases(root, label, situations=situations, cases=cases, by="friday_one.tools_proposer",
                               note=f"Friday 1.0, task {ctx.task}: the trials of the Proposer's proposal {name}, set up by the Host from its scene checks")
    return label


def _propose(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    bench = state.bench
    with state.lock:
        book = state.book()
        if book.finished is not None:
            raise Refusal(FINISHED, spent=False)
        if not state.done.is_set() or book.pending():
            raise Refusal("The trials of the last proposal are not all read yet; a proposal is taken after their readings.", spent=False)
        held = list(bench.hold()) if bench.method("pacing") == "after_repair" else []
        if held:  # Friday 1.0.1: the next question is put to the program as it stands after the signs of the last one were gone on with
            raise Refusal(texts.PACED_REFUSAL.format(questions=", ".join(held)), spent=False)
        quotas = bench.quotas
        retestable = book.retestable(int(quotas["retests"]))
        findings = proposal_findings(arguments, operations=bench.ops(), skills=list(_now(bench.skills)), open_questions=retestable, asked=book.asked,
                                     trials_left=state.trials_left(book, retest=arguments.get("retests") is not None), questions_limit=int(quotas["questions"]),
                                     retests_left=int(quotas["retests"]) - book.retests, retests_limit=int(quotas["retests"]), forms=bench.forms(), parts=bench.parts())
        full = full_form(arguments)
        realised: dict[str, dict[str, Any]] = {}
        if not findings:
            for trial in full["trials"]:
                told = state.realise(trial, completion=True)  # today's take: the scene, and whether the task is already complete in it
                realised[scene_digest(trial)] = told
                findings += told["refusals"]
        retest = arguments.get("retests")
        name = f"{retest}-retest" if retest is not None else f"q{book.asked + 1}"
        if findings:
            words, sentences = questions.texts_of(arguments)
            complete = [text for told in realised.values() for text in told["refusals"] if COMPLETE in text]
            state.append(questions.REFUSED, slot=book.slot, proposal={key: arguments.get(key) for key in ("question", "assumption", "exercises")}, findings=findings, words=words, sentences=sentences, completion=bool(complete),
                         outcomes=[questions.finding_class(text) for text in findings])
            said = "The proposal was not taken; nothing of it was recorded as a question or run."
            if complete:
                # Amendment 4: a refusal that says the task is complete in a scene is charged, so that it cannot be asked without bound.
                if state.scene_checks_left(book) > 0:
                    state.append(questions.SCENE_CHECK, slot=book.slot, trial=None, digest=None, realised=True, stands=False, told=complete, by="propose")
                    said = (f"The proposal was not taken; nothing of it ran. The task was already complete in a trial's scene: this refusal used one scene check "
                            f"of this proposal ({max(0, state.scene_checks_left(state.book()))} left).")
                else:
                    state.append(questions.QUESTION, question=name, number=book.slot, retest_of=retest, text=arguments.get("question"), assumption=arguments.get("assumption"),
                                 exercises=list(arguments.get("exercises") or ()), skills=_origins_of(state, arguments.get("exercises")), notes=arguments.get("notes"), trials=[],
                                 program=_now(bench.program), label=None,
                                 spent=questions.SPENT)
                    said = (f"The proposal was not taken and nothing of it ran. The task was already complete in a trial's scene and no scene check of this "
                            f"proposal was left: the proposal spent {'the retest' if retest is not None else 'the question'} {name}.")
            raise Refusal(said + " Every finding:\n- " + "\n- ".join(findings), spent=False)
        neutral = learning_cycle.neutral_names(full["trials"], taken=book.neutrals(), prefix=bench.prefix)
        predicts = {item["trial"]: {key: value for key, value in item.items() if key != "trial"} for item in full["predicts"]}
        trials = [{**{key: trial[key] for key in ("name", "kind", "start", "placements", "during") if key in trial}, "neutral": neutral[trial["name"]],
                   "predicts": predicts.get(trial["name"]), "digest": scene_digest(trial)} for trial in full["trials"]]
        label = _register_cases(state, name, trials, realised)
        waited_before = state.gpu_wait_s
        # The question, its assumption and what it predicts of each trial are on record before any trial runs.
        state.append(questions.QUESTION, question=name, number=book.slot, retest_of=retest, text=arguments.get("question"), assumption=arguments.get("assumption"),
                     exercises=list(arguments.get("exercises") or ()), skills=_origins_of(state, arguments.get("exercises")), notes=arguments.get("notes"), trials=trials,
                     program=_now(bench.program), label=label)
        _start_trials(state, name)
    wait_s = bench.inline_wait_s if bench.inline_wait_s is not None else getattr(getattr(state.ctx, "campaign", None), "inline_wait_s", INLINE_WAIT_S)
    deadline = time.monotonic() + float(wait_s)
    while not state.done.wait(timeout=max(0.0, min(15.0, deadline - time.monotonic()))):
        if time.monotonic() >= deadline or call.cancelled.is_set():
            break
        call.progress(f"the trials of {name} are running")
    # The part of this call's own time the trials' runs waited at the GPU gate, a run still waiting included: a turn's wall
    # clock leaves it out (friday_one.sessions). Only this call waits on them: later calls read their readings at once.
    call.note(gpu_wait_s=_gate_share(state, waited_before, call))
    accepted = {"accepted": name, "retest_of": retest, "trials": {trial["name"]: trial["neutral"] for trial in trials}}
    if not state.done.is_set():
        return state.reply({**accepted, "ticket": name, "told": "The trials are running. Their readings come to you when they are read: in an answer of `runs`, or as the "
                                                               "message the Host resumes this conversation with."})
    mine = [(item, read) for item, read in _untold(state) if item["question"] == name]
    told = {**accepted, "readings": _tell(state, mine), "pending": [trial["name"] for item, trial in state.book().pending() if item["question"] == name]}
    if bench.method("pacing") == "after_repair" and bench.hold():
        told["next"] = texts.PACED_FIRST
    return state.reply(told)


def _unexpressible(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    found = [f"`{key}` is a text that says something" for key in ("question", "limitation") if not (isinstance(arguments.get(key), str) and arguments[key].strip())]
    if found:
        raise Refusal("Not recorded: " + "; ".join(found) + ".", spent=False)
    state.append(questions.UNEXPRESSIBLE, question=arguments["question"], limitation=arguments["limitation"], outcome=questions.UNSUPPORTED)
    return state.reply("Recorded with this campaign's questions. It uses no question and no trial.")


def _finish(state: _Proposer, arguments: Mapping[str, Any], call: CallContext) -> str:
    with state.lock:
        book = state.book()
        if book.finished is None:
            state.append(questions.FINISH, reason=str(arguments.get("reason") or ""))
    running = "" if state.done.is_set() else " Trials still running are read and kept."
    return state.reply(FINISHED + running)


# ------------------------------------------------------------------------------ registration
# No JSON type is declared on what the Proposer writes: the broker would refuse a mistyped call before the handler sees it, and
# then neither would today's rules say what is wrong in their words nor would its texts be kept for the seal. Types are told in words.
def _trial_schema(counts: Mapping[str, int]) -> dict[str, Any]:
    return {
        "description": f"One trial (an object): a start, at most {int(counts['operations'])} placement(s), at most one change during the episode, and what you predict of it.",
        "properties": {
            "name": {"description": "text: lower-case letters, digits and '-', at most 40; default t1, t2"},
            "kind": {"description": "text: case (default) or control"},
            "start": {"description": "text: a development start, as `scene_ops` lists them"},
            "placements": {"description": f"list of at most {int(counts['operations'])} placement(s), each an object: {'; or '.join(PLACEMENT_FORMS)}. `scene_ops` gives the names"},
            "during": {"description": f"optional object, one change during the episode: {'; or '.join(DURING_FORMS)}; W: {'; or '.join(WHEN_FORMS)}. `scene_ops` gives the names and the bounds"},
            "predicts": {"description": f"{PREDICTS_FORM}; read by propose only, and recorded before the trial runs"},
        },
    }


def register(tools: ToolSet, ctx: Any) -> None:
    """Add the Proposer's tools to ``tools``; ``ctx.extra["proposer"]`` is the task's :class:`Bench`."""
    bench = ctx.extra.get("proposer")
    if not isinstance(bench, Bench):
        raise ValueError("the Proposer's tools need ctx.extra['proposer'], a friday_one.tools_proposer.Bench")
    if ctx.events is None:
        raise ValueError("the Proposer's tools keep their state in the task's event log: ctx.events")
    state = _Proposer(ctx, bench)
    ctx.extra["proposer_tools"] = state
    counts = bench.quotas

    def bind(handler: Callable[[_Proposer, Mapping[str, Any], CallContext], str]) -> Callable[[dict[str, Any], CallContext], str]:
        def run(arguments: dict[str, Any], call: CallContext) -> str:
            try:
                return handler(state, arguments, call)
            except Refusal:
                raise
            except Exception as error:  # noqa: BLE001 - its message may name what only the Host may read (a simulator's name): kept on the Host
                state.host_line("errors.jsonl", {"tool": handler.__name__, "error": f"{type(error).__name__}: {error}", "at": host_errors.raised_at(error)})
                raise RuntimeError("the Host could not complete this call; what went wrong is recorded on the Host") from None

        return run

    read_only = {"readOnlyHint": True}
    by_claim = bench.method("coverage_account") == "claims"
    tools.register("coverage", (texts.CLAIMS_TOOL if by_claim else
                   "Counts of what the runs on record exercised of the frozen program: per skill executions and step judgements; per condition holds, fails, "
                   "unknown; per effect confirmed, contradicted, not observed; functions with no recorded entry; conditions that only ever gave one status. ") +
                   "Counts only. `scope`: task (default) or campaign; `runs`: restrict to these runs.",
                   {"type": "object", "properties": {"scope": {"type": "string", "enum": ["task", "campaign"]}, "runs": {"type": "array", "items": {"type": "string"}}}},
                   bind(_coverage), annotations=read_only)
    tools.register("runs", "The runs of this task you hold: how each ended (valid, completed, the word for each principle), and every trial's reading.",
                   {"type": "object", "properties": {}}, bind(_runs), annotations=read_only)
    tools.register("run_view", "Read one part of a run you hold, from its public record: digest (default), result, frames, plan[:a-b], calls[:a-b], monitor[:a-b].",
                   {"type": "object", "properties": {"run": {"type": "string"}, "part": {"type": "string"}}, "required": ["run"]}, bind(_run_view), annotations=read_only)
    tools.register("compare", "Two runs you hold side by side from their public records: executed steps with judgements, chosen plans, how each ended, the verdict, "
                   "and the first step and plan where they differ.",
                   {"type": "object", "properties": {"a": {"type": "string"}, "b": {"type": "string"}}, "required": ["a", "b"]}, bind(_compare), annotations=read_only)
    tools.register("history", "This campaign's questions so far, oldest first, with their trials, readings, the revisions made after them (taken or refused), retests and "
                   "whether each is open, and what could not be expressed. A retest that showed no sign has `met` null when the change its scene asks for is not on record as having come as asked (`change`). `query`: words an entry must hold; `offset`: where to continue.",
                   {"type": "object", "properties": {"query": {"type": "string"}, "offset": {"type": "integer"}}}, bind(_history), annotations=read_only)
    tools.register("scene_ops", "The scene operations of this task: starts, things that may be placed and named, the forms of a placement, a trial and a change "
                   "during the episode, the registered counts and what is left.", {"type": "object", "properties": {}}, bind(_scene_ops), annotations=read_only)
    tools.register("scene_check", "Check one trial's form, then set its scene up on the Host's simulator without the robot and say whether the Host can stand behind "
                   f"it, in sentences; not whether the task would already be complete in it. {int(counts['scene_checks'])} checks a proposal; a trial that is not "
                   "in form uses none.",
                   {"type": "object", "properties": {"trial": _trial_schema(counts)}}, bind(_scene_check))
    tools.register("propose", f"Propose one question with at most {int(counts['trials'])} trial(s). Every rule is checked in the call and every finding is returned; "
                   "a refused proposal uses nothing, except one refused because the task was already complete in a trial's scene: it uses one scene check, or "
                   "the question when none is left. Taken, its predictions are recorded, the frozen program runs each trial, and each trial's reading comes back.",
                   {"type": "object", "properties": {
                       "question": {"description": "text: what you want to find out"}, "assumption": {"description": "text: the assumption the runs on record left untested"},
                       "exercises": {"description": "list of the names of skills of the frozen program the question is about"},
                       "trials": {"description": f"list of at most {int(counts['trials'])} trial(s)", "items": _trial_schema(counts)},
                       "retests": {"description": "optional text: an open question to test again (uses no question), as `scene_ops` lists them"},
                       "notes": {"description": "optional text, never refused"}}},
                   bind(_propose))
    tools.register("unexpressible", "Record a question worth a trial that the scene operations cannot set up, and what keeps them from it. Uses no question.",
                   {"type": "object", "properties": {"question": {"description": "text"}, "limitation": {"description": "text"}}},
                   bind(_unexpressible))
    tools.register("finish", "End your part of this task: no further scene check or proposal. `reason`: one sentence.",
                   {"type": "object", "properties": {"reason": {"description": "text"}}}, bind(_finish))


__all__ = ["Bench", "COMPLETE", "QUOTAS", "SETTLED", "SYSTEM_FILE", "TOOLS", "campaign_quotas", "deliver", "episode_outputs", "finished", "formal_episode", "full_form", "operations_of", "pending", "proposal_findings", "proposer_words",
           "mark_told", "readings_of", "real_scene_world", "register", "run_pending", "scanner", "scene_digest", "signs_of", "system_text", "trial_findings", "untold_readings", "wait_trials"]
