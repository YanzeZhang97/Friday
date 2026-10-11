"""LIBERO-Pro benchmark shell, part 1: the task catalogue, the instruction lexicon and the scene-config factory
(spec `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md` §5.1; bench plan Task 2).

The catalogue reads LIBERO-Pro's own BDDL files and initial-state files; nothing here touches the simulator or the agent. The scene config it
produces is the pilot's `SceneConfig` for one task of one suite: every object of the scene is in the working set (no parking), the basket is the
only fixture, SAM3 prompts come from the ten-name lexicon, and the measured specs are required (`MissingSpecs`) so Task 3 cannot be skipped silently."""
from __future__ import annotations
import hashlib
import json
import os
import re
from dataclasses import dataclass, asdict
from cap_pilot.scenecfg import SceneConfig

CAP_PILOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS_JSON = os.path.join(CAP_PILOT, "specs_libero_object.json")

# instruction phrase -> (body name, SAM3 prompt); the prompts of SCENE1 / SCENE2 are kept for the seven objects they cover
LEXICON = {
    "alphabet soup": ("alphabet_soup_1", "alphabet soup"),
    "bbq sauce": ("bbq_sauce_1", "bbq sauce"),
    "butter": ("butter_1", "butter"),
    "chocolate pudding": ("chocolate_pudding_1", "chocolate pudding"),
    "cream cheese": ("cream_cheese_1", "cream cheese box"),
    "ketchup": ("ketchup_1", "ketchup"),
    "milk": ("milk_1", "milk"),
    "orange juice": ("orange_juice_1", "orange juice"),
    "salad dressing": ("salad_dressing_1", "salad dressing"),
    "tomato sauce": ("tomato_sauce_1", "tomato sauce"),
}
PROMPT = {body: prompt for body, prompt in LEXICON.values()}
BOX_LIKE = frozenset({"cream_cheese_1", "butter_1", "chocolate_pudding_1"})      # box grasp family; the other seven are bottles, cans and cartons
BASKET = "basket_1"
INSTRUCTION = re.compile(r"^\s*pick\s+(?:up\s+)?the\s+(.+?)\s+and\s+place\s+it\s+in\s+the\s+basket\s*$", re.IGNORECASE)
VARIANTS = {"_swap": "swap", "_task": "task"}


class InstructionError(ValueError):
    """The instruction is not `Pick the <one of ten names> and place it in the basket`."""


class MissingSpecs(ValueError):
    """The measured-specs JSON is absent or lacks an object of the scene (bench plan Task 3 has not run for it)."""


def parse_instruction(text: str) -> str:
    """The body name the instruction asks for; raises InstructionError for anything outside the lexicon or the template."""
    m = INSTRUCTION.match(text)
    if not m:
        raise InstructionError(text)
    key = re.sub(r"\s+", " ", m.group(1).strip().lower())
    if key not in LEXICON:
        raise InstructionError(text)
    return LEXICON[key][0]


def _balanced(text: str, start: int) -> str:
    """The s-expression starting at text[start] == '(' including its closing parenthesis."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced parentheses")


def parse_bddl(text: str) -> dict:
    """Objects (name, type) in file order, the language line and the goal s-expression of a LIBERO BDDL problem."""
    m = re.search(r"\(:objects(.*?)\)", text, re.S)
    objects = tuple((a.strip(), b.strip()) for a, b in re.findall(r"(\S+)\s+-\s+(\S+)", m.group(1))) if m else ()
    m = re.search(r"\(:language\s+(.*?)\)", text, re.S)
    language = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    g = text.find("(:goal")
    goal = ""
    if g >= 0:
        inner = _balanced(text, g)[len("(:goal"):-1].strip()
        goal = re.sub(r"\s+", " ", inner)
    return {"objects": objects, "language": language, "goal": goal}


@dataclass(frozen=True)
class BenchTask:
    suite: str
    variant: str            # base | swap | task
    task_name: str          # the BDDL stem, e.g. pick_up_the_alphabet_soup_and_place_it_in_the_basket
    bddl_path: str
    init_path: str | None   # <init root>/<suite>/<task_name>.pruned_init (50 states)
    objects: tuple          # body names in BDDL order, basket included
    instruction: str
    target: str             # body name from the instruction
    goal: str               # the goal s-expression (recorded for phase 2)
    task_index: int | None  # position in the suite's task list (SceneConfig.task_id); None when libero is not importable

    def to_dict(self) -> dict:
        d = asdict(self); d["objects"] = list(self.objects); return d


def _variant_of(suite: str) -> str:
    for suffix, v in VARIANTS.items():
        if suite.endswith(suffix):
            return v
    return "base"


def _libero_roots():
    from libero.utils import get_libero_path
    return get_libero_path("bddl_files"), get_libero_path("init_states")


def _suite_indices(suite: str) -> dict:
    """bddl file name -> index in the suite's task order, via LIBERO's benchmark registry; {} when libero is not importable."""
    try:
        from libero import benchmark
        b = benchmark.get_benchmark_dict(help=False)[suite]()
        return {os.path.basename(f): i for i, f in enumerate(b.get_task_bddl_files())}
    except Exception:
        return {}


class Catalogue:
    def __init__(self, tasks: list):
        self.tasks = list(tasks)

    @staticmethod
    def load(suites, bddl_root: str | None = None, init_root: str | None = None, with_index: bool = True) -> "Catalogue":
        if bddl_root is None or init_root is None:
            b, i = _libero_roots(); bddl_root, init_root = bddl_root or b, init_root or i
        tasks = []
        for suite in suites:
            d = os.path.join(bddl_root, suite)
            indices = _suite_indices(suite) if with_index else {}
            for fn in sorted(os.listdir(d)):
                if not fn.endswith(".bddl"):
                    continue
                stem = fn[:-5]
                parsed = parse_bddl(open(os.path.join(d, fn), encoding="utf-8").read())
                init = os.path.join(init_root, suite, stem + ".pruned_init")
                tasks.append(BenchTask(suite, _variant_of(suite), stem, os.path.join(d, fn), init if os.path.exists(init) else None,
                                       tuple(n for n, _t in parsed["objects"]), parsed["language"], parse_instruction(parsed["language"]),
                                       parsed["goal"], indices.get(fn)))
        return Catalogue(tasks)

    def by(self, suite: str | None = None, variant: str | None = None, target: str | None = None) -> list:
        return [t for t in self.tasks if (suite is None or t.suite == suite) and (variant is None or t.variant == variant)
                and (target is None or t.target == target)]

    def to_json(self) -> str:
        return json.dumps([t.to_dict() for t in self.tasks], indent=1, sort_keys=True)

    def hash(self) -> str:
        """sha1 of the catalogue's content without machine-specific paths (for meta.json)."""
        rows = [{k: v for k, v in t.to_dict().items() if k not in ("bddl_path", "init_path")} for t in self.tasks]
        return hashlib.sha1(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def scene_config_for(task: BenchTask, specs_json: str | None = SPECS_JSON, require_specs: bool = True) -> SceneConfig:
    """The pilot's SceneConfig for one benchmark task: all graspable objects of the scene in BDDL order, the basket as the only fixture."""
    if task.task_index is None:
        raise ValueError(f"{task.suite}/{task.task_name}: task index unknown (libero not importable)")
    graspable = tuple(o for o in task.objects if o != BASKET)
    unknown = [o for o in graspable if o not in PROMPT]
    if unknown:
        raise ValueError(f"{task.task_name}: objects outside the lexicon: {unknown}")
    movable = graspable + (BASKET,)
    if require_specs:
        have = set(json.load(open(specs_json))) if specs_json and os.path.exists(specs_json) else set()
        missing = [n for n in movable if n not in have]
        if missing:
            raise MissingSpecs(f"{specs_json}: no measured specs for {missing} (run bench plan Task 3)")
    return SceneConfig(f"{task.suite}/{task.task_name}", task.task_index, movable, (BASKET,), {o: PROMPT[o] for o in graspable},
                       BOX_LIKE & set(graspable), (), specs_json, suite=task.suite)
