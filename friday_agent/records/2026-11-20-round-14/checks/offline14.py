"""Agent A, 2026-11-20 (no simulator; read-only on every record): the first observation and the first search of a
hand-over under search policy 2, on a recorded public observation, with the planner that checks collisions live.

As offline13.first_search, with two additions of framework 0.19.0: the tools are those of an episode with the checking
planner (plan_motion with `carried`, `absent`, `hold_orientation`, through Friday's motion service), and the program
is composed with the policy of the campaign, so that the planner validates the first step of what it chooses. No tool
that sends a control step is served.

usage: offline14.py PACKAGE_DIR TASK_DIR RUN [STEP] [--ordering neutral] [--searches N] [--policy 1]
"""
import dataclasses
import json
import shutil
import sys
import tempfile
from pathlib import Path

from cap_harness.api import CapApi
from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry
from cap_harness.runtime import ProgramExecutor

import friday_agent
from friday_agent import motion, skill_model, skill_package
from friday_agent.api import FridayApi
from friday_agent.campaign import load_campaign
from friday_agent.isolation import planner as planner_module
from friday_agent.isolation.planner import Bounds, Planner, SearchPolicy, ToolGate
from friday_agent.isolation.worker import _gated
from offline13 import MOTION, Frame, RecordedIK, RecordedSegmentation, live_pyroki

CAMPAIGN = load_campaign(Path(friday_agent.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")


class Rows:
    """In place of the gated adapter of an episode: keeps the rows the API writes."""

    def __init__(self):
        self.rows = []

    def record_event(self, event, fields=None):
        self.rows.append({"event": event, **dict(fields or {})})


class OfflineApi(CapApi):
    """Upstream's API on a recorded observation, with Friday's plan_motion (what it carries, what is absent, the verdict)."""

    plan_motion = FridayApi.plan_motion
    _no_plan = staticmethod(FridayApi._no_plan)
    _with_verdict = staticmethod(FridayApi._with_verdict)
    _paced = staticmethod(FridayApi._paced)  # framework 0.19.1: a checked path at the pace the arm can follow
    _told_plan = FridayApi._told_plan

    def __init__(self, adapter, provider, **options):
        self._motion = provider
        self._issued = {}
        self._gated = Rows()
        super().__init__(adapter, **options)

    def _own_episode(self):
        return None


def assembled(package_dir, task_dir):
    """The assembled program and the expanded declaration of a task with a package, as the framework makes them."""
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp) / "package"
        shutil.copytree(package_dir, pkg)
        loaded = skill_package.load_package(pkg)
        (pkg / "package.json").write_bytes((json.dumps(dataclasses.replace(loaded, from_session=None).manifest(), indent=1, sort_keys=True) + "\n").encode())
        program = skill_package.assemble(pkg, (Path(task_dir) / "program.py").read_text(encoding="utf-8"))
        declaration, _ = skill_package.expand_declaration((Path(task_dir) / "skill_model.json").read_text(encoding="utf-8"), pkg)
    return program, declaration


def live_sam3(url="http://127.0.0.1:8114"):
    from cap_harness.providers.sam3.client import Sam3Provider
    return Sam3Provider(base_url=url)


def first_search(program, declaration, frame, *, ordering="guided", policy=None, searches=1, motion_url="http://127.0.0.1:8118", live_ik=True, ik_runs=(), live_segmentation=False):
    bounds = Bounds.from_mapping(CAMPAIGN["skill_search"]["bounds"])
    if policy is None:
        policy = SearchPolicy.from_mapping(CAMPAIGN["skill_search"]["policy"])
    composed = skill_model.compose(program, declaration, ordering=ordering, bounds=bounds, policy=policy)
    segmentation = RecordedSegmentation(frame.pub, frame.record.rows, live=live_sam3() if live_segmentation else None)
    ik = RecordedIK(runs=(frame.pub.name, *ik_runs), live=live_pyroki() if live_ik else None)
    provider = motion.MotionProvider(motion_url, timeout_s=(2.0, 30.0))
    api = OfflineApi(frame, provider, segmentation_provider=segmentation, ik_providers={"pyroki": ik}, integrated_pose_planning_providers={"curobo-integrated": provider},
                     trajectory_planning_providers={"curobo": provider}, default_camera="agentview")
    gate = ToolGate()
    rows, told = [], {}
    registry = ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, planner_module.ENTRY_POINT))

    def refused(name):
        def tool(*args, **kwargs):
            raise RuntimeError(f"offline: `{name}` sends control steps and is not served")
        tool.__name__ = name
        return tool

    for spec in api.register_tools(ToolRegistry()).all_specs(public_only=True):
        function = refused(spec.name) if spec.name.rsplit(".", 1)[-1] in MOTION else spec.function
        registry.add(spec.name, _gated(gate, spec.name, function), layer=spec.layer, capability=spec.capability, public=True)

    def run_skill_model(model, options):
        planner = Planner(model, options, gate=gate, note=rows.append)
        facts = planner.observe(None, None)
        chosen = None
        for _ in range(searches):
            chosen, facts = planner.plan(facts)
        told.update(planner=planner, facts=facts, chosen=chosen)
        return {"offline": True}

    registry.add(planner_module.ENTRY_POINT, run_skill_model, layer="friday", capability="planning", public=True)
    outcome = ProgramExecutor(registry).execute_program(composed)
    told.update(rows=rows, outcome=outcome, gate=gate, segmentation=segmentation, ik=ik, motion_rows=api._gated.rows, stdout=outcome.stdout)
    return told


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = sys.argv[1:]
    package_dir, task_dir, run = args[0], args[1], args[2]
    step = int(args[3]) if len(args) > 3 else 0
    ordering = opts[opts.index("--ordering") + 1] if "--ordering" in opts else "guided"
    policy = SearchPolicy() if "--policy" in opts and opts[opts.index("--policy") + 1] == "1" else None
    program, declaration = assembled(package_dir, task_dir)
    told = first_search(program, declaration, Frame(run, step), ordering=ordering, policy=policy, live_segmentation="--live-sam3" in opts)
    outcome = told["outcome"]
    print("program ok:", outcome.ok, "" if outcome.ok else outcome.error)
    for row in told["rows"]:
        if row["kind"] == "observation":
            print("observation", row["index"], "unknown", row.get("unknown"), "error", row.get("error"), "problems", row.get("problems"))
        if row["kind"] == "search":
            print("search", row["index"], "passes", [(p["limit"], len(p["considered"]), len(p["complete"])) for p in row["passes"]], "solver calls", row["solver_calls"])
            for item in row.get("validations", []):
                b = item["binding"]["parameters"]
                print("   validation", item["key"], "place", (b.get("place_x"), b.get("place_y")), b.get("place_class"), "->", item["status"], "|", item["evidence"], "| solver", item["solver_calls"])
            chosen = row["chosen"]
            print("   chosen:", None if chosen is None else [(s["skill"], s["binding"]["parameters"].get("place_x"), s["binding"]["parameters"].get("place_y")) for s in chosen["steps"]])
            print("   why:", row["why"][:400])
    print("gate planning", told["gate"].planning, "| motion rows", [(r["status"], r.get("kind"), r.get("waypoints")) for r in told["motion_rows"]])
    print("segmentation", dict(told["segmentation"].calls), "ik", dict(told["ik"].calls))
    if "--pool" in opts and told["stdout"]:
        for line in told["stdout"].splitlines():
            if line.startswith("place_pool"):
                print(line[:1500])
    if "--stdout" in opts and told["stdout"]:
        print("stdout tail:", told["stdout"][-1500:])
