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
import numpy as np
from cap_pilot.scenecfg import SceneConfig
from cap_pilot import layouts as L
from cap_pilot.agent import persist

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


# ----------------------------------------------------------------------------- Task 4: initial states -> Layout; the bench truth guard
BENCH_TRUTH_KEYS = frozenset({"bddl_success", "cf_success", "band", "clearance", "side_effect_violation"})


def guard_bench_record(rec, what: str) -> None:
    """persist.guard_record plus the benchmark's own truth keys: none of them may appear in an agent-visible row."""
    persist.guard_record(rec, what)
    def walk(o):
        if isinstance(o, dict):
            bad = BENCH_TRUTH_KEYS & set(o.keys())
            if bad:
                raise ValueError(f"{what}: benchmark truth keys in an agent-visible record: {sorted(bad)}")
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
    walk(rec)


def load_init_states(task: BenchTask) -> np.ndarray:
    """LIBERO's recorded initial states of the task (50 x state dim), read from its `.pruned_init` file."""
    import torch
    if not task.init_path:
        raise FileNotFoundError(f"{task.suite}/{task.task_name}: no init file")
    return np.asarray(torch.load(task.init_path, weights_only=False))


def yaw_from_quat(q_wxyz, canonical_wxyz) -> float:
    """The layout yaw of an object: the z-rotation that takes its canonical orientation to the current one (inverse of Scene.set_layout)."""
    from cap_pilot.scene import quat_wxyz_to_rot
    r = quat_wxyz_to_rot(np.asarray(q_wxyz, float)) * quat_wxyz_to_rot(np.asarray(canonical_wxyz, float)).inv()
    m = r.as_matrix()
    return float(np.arctan2(m[1, 0], m[0, 0]))


@dataclass(frozen=True)
class StateCheck:
    ok: bool
    drift: float
    tilt: float
    fell: bool
    message: str


class BenchScene:
    """The pilot's Scene on a benchmark task, with the support surface measured from the scene instead of the living-room constant:
    libero_object scenes rest their objects on z = 0 (the robot stands at floor level, the agentview camera sits elsewhere), so every height the
    executor derives from `table_top` must come from the scene itself. Built as a factory so Scene (a pinned file) stays untouched."""

    @staticmethod
    def build(config: SceneConfig, **kw):
        from cap_pilot.scene import Scene
        s = Scene(config=config, **kw)
        graspable = [n for n in config.movable if n not in config.fixtures]
        bottoms = [float(s._aabb(n)[0][2]) for n in graspable]
        s.table_top = float(np.median(bottoms))                     # the objects rest on the support surface after Scene's own settle
        s.bench_surface_measured = {"table_top": s.table_top, "bottoms_spread": float(max(bottoms) - min(bottoms))}
        return s

    @staticmethod
    def camera_names(scene) -> list:
        import mujoco
        m = scene.model
        return [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_CAMERA, i) for i in range(m.ncam)]


def apply_init_state(scene, state, robot_home: bool = True, settle_steps: int = 40, stability_steps: int = 10) -> StateCheck:
    """Put the simulator into one of LIBERO's initial states, then settle it as every LIBERO evaluation does (the recorded states are
    pre-settle: objects rise a few centimetres to rest during the first steps), and check the objects are then stable. With `robot_home`
    the arm is placed at the pilot's home configuration so the agent's cameras see the scene as in the living-room runs."""
    import mujoco
    scene.env.set_init_state(np.asarray(state))
    d = scene.data
    if robot_home:
        d.qpos[scene.jadr] = scene.home_q
    d.qpos[scene.finger_adr] = [0.04, -0.04]
    d.qvel[:] = 0.0
    d.qacc_warmstart[:] = 0.0
    mujoco.mj_forward(scene.model, d)
    scene.robot.controller.goal_qpos = None
    scene.robot.gripper.current_action = np.array([1.0, -1.0])
    scene.grip_cmd = -1.0
    scene.env.env._update_observables(force=True)
    names = [n for n in scene.movable if n != BASKET]
    for _ in range(settle_steps):
        scene.step(np.zeros(7), -1.0)
    mid = {n: scene.object_pose(n)[0].copy() for n in names}
    for _ in range(stability_steps):
        scene.step(np.zeros(7), -1.0)
    drift = max(float(np.linalg.norm(scene.object_pose(n)[0] - mid[n])) for n in names)
    tilt = max(scene.tilt_deg(n) for n in names)
    fell = any(scene.object_pose(n)[0][2] < scene.table_top - 0.05 for n in names)
    ok = drift < 0.003 and tilt < 3.0 and not fell
    return StateCheck(ok, drift, float(tilt), bool(fell), f"drift={drift:.4f} tilt={tilt:.1f} fell={fell}")


def layout_from_state(scene, task: BenchTask, seed: int, init_index: int, config: SceneConfig, gripper=None) -> L.Layout:
    """The pilot's Layout for the simulator's current state: (x, y, yaw) of every graspable object, the instruction's target, the other
    objects as neighbours, and the clearance band as an evaluation label. `L.load_specs(config)` is called so the new objects have specs."""
    L.load_specs(config)
    graspable = [n for n in config.movable if n not in config.fixtures]
    poses = {}
    for n in graspable:
        pos, quat = scene.object_pose(n)
        poses[n] = (float(pos[0]), float(pos[1]), yaw_from_quat(quat, scene.objects[n].canonical_quat))
    with_fixtures = dict(poses)
    for f in config.fixtures:
        pos, quat = scene.object_pose(f)
        with_fixtures[f] = (float(pos[0]), float(pos[1]), yaw_from_quat(quat, scene.objects[f].canonical_quat))
    clr, _per = L.clearance_proxy(task.target, with_fixtures, gripper or L.DEFAULT_GRIPPER, config)
    return L.Layout(layout_id=f"{task.suite}__{task.task_name}__s{seed:02d}", parent_id=f"{task.suite}__{task.task_name}", variant=task.variant,     # slash-free: ids name files
                    role_set="bench", target=task.target,
                    neighbors=tuple(sorted((n for n in graspable if n != task.target), key=lambda n: float(np.hypot(poses[n][0] - poses[task.target][0], poses[n][1] - poses[task.target][1])))),
                    poses=poses,
                    band=L.band_of(clr), clearance=float(clr), seed=int(seed))
