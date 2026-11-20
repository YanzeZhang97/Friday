"""Agent A, 2026-11-19 (CPU only; read-only on every record): the first observation and the first search of a bundle,
made outside an episode on a recorded public observation.

What runs is what an episode runs up to its first executed step: the assembled program of a session and its
declaration, composed by the framework (skill_model.compose), executed by upstream's restricted executor with a tool
registry (as the program worker builds it, each tool behind the planner's gate), and the framework's planner on the
declaration: `observe`, then `plan` (the search, and the observations a search asks for). Nothing is executed: no tool
that sends a control step is served.

The tools are upstream's own API (cap_harness.api.CapApi) on a stand-in adapter that holds one recorded observation:
  get_observation, get_robot_state      the recorded observation of one control step of a public record
  mask_to_point_cloud, crop_point_cloud, estimate_geometry      upstream's geometry on that observation
  segment_text                          the recorded answer of the perception provider for the same frame and the same
                                        prompt; for a prompt no record holds: not ok (or the live provider, when one is given)
  solve_ik                              the recorded answer for the same pose and seed; else the live solver, when one is given
An observation can be changed before it is used (`blank`): the depth of a rectangle of pixels set to zero, which is
how a frame looks where nothing was measured.
"""
import collections, dataclasses, hashlib, json
from pathlib import Path
import numpy as np
from cap_harness import contracts
from cap_harness.api import CapApi
from cap_harness.registry import SHARED_PUBLIC_TOOL_NAMES, ToolRegistry
from cap_harness.runtime import ProgramExecutor
from friday_agent import skill_model
from friday_agent.isolation import planner as planner_module
from friday_agent.isolation.planner import Bounds, Planner, ToolGate
from friday_agent.isolation.worker import _gated
from friday_agent.replay import _Record, _rebuild

ROOT = Path.home() / 'friday-runs' / 'w0-libero'
MOTION = set(planner_module.MOTION_TOOLS)


def sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def arr(node):
    return node['$array']['data'] if isinstance(node, dict) and '$array' in node else node


class RecordedSegmentation:
    """segment_text for one recorded frame: the provider's recorded answer for the same frame and prompt."""

    def __init__(self, pub, rows, live=None):
        self.pub, self.live = pub, live
        self.by = {}
        self.calls = collections.Counter()
        self.missing = []
        for row in rows:
            if row.get('event') == 'provider_call' and row.get('method') == 'segment_text' and row.get('ok'):
                camera, prompt = row['request']['args'][0], row['request']['args'][1]
                digest = (camera.get('rgb') or {}).get('sha256')
                self.by.setdefault((digest, prompt), row['result'])

    def segment_text(self, camera, text):
        key = (sha(camera.rgb), text)
        if key in self.by:
            self.calls['recorded'] += 1
            return _rebuild(self.pub, self.by[key])
        if self.live is not None:
            self.calls['live'] += 1
            return self.live.segment_text(camera, text)
        self.calls['missing'] += 1
        self.missing.append(text)
        return contracts.SegmentationSet(ok=False, error=contracts.ApiError(code=contracts.ErrorCode.EXECUTION_FAILED, message='offline: no recorded answer of the perception provider for this frame and prompt'))

    def segment_points(self, camera, points):
        self.calls['points_refused'] += 1
        return contracts.SegmentationSet(ok=False, error=contracts.ApiError(code=contracts.ErrorCode.EXECUTION_FAILED, message='offline: segment_points is not served'))


class RecordedIK:
    """solve_ik: recorded answers (pose and seed to four decimals) of the given runs, then a live provider when one is given."""

    def __init__(self, runs=(), live=None):
        self.recorded, self.live = {}, live
        self.calls = collections.Counter()
        for run in runs:
            with open(ROOT / 'public' / run / 'record.jsonl') as stream:
                for line in stream:
                    if '"pyroki"' not in line:
                        continue
                    row = json.loads(line)
                    if row.get('event') != 'provider_call' or row.get('provider') != 'pyroki':
                        continue
                    pose, state, result = row['request']['args'][0], row['request']['args'][1], row.get('result') or {}
                    self.recorded[self.key(arr(pose['position']), arr(pose['quaternion_wxyz']), arr(state['joint_positions']['primary']))] = (
                        bool(result.get('ok')), arr(result.get('joint_positions')) if result.get('ok') else None)

    @staticmethod
    def key(position, quat, seed):
        return (tuple(round(float(v), 4) for v in position), tuple(round(float(v), 4) for v in quat), tuple(round(float(v), 4) for v in seed))

    def solve_ik(self, target_pose, robot_state, *, arm='primary', **_):
        key = self.key(target_pose.position, target_pose.quaternion_wxyz, robot_state.joint_positions[arm])
        if key in self.recorded:
            self.calls['recorded'] += 1
            ok, joints = self.recorded[key]
        elif self.live is not None:
            self.calls['live'] += 1
            result = self.live.solve_ik(target_pose, robot_state, arm=arm)
            ok, joints = bool(result.ok), ([float(v) for v in result.joint_positions] if result.ok else None)
            self.recorded[key] = (ok, joints)
        else:
            self.calls['missing'] += 1
            return contracts.IKResult(ok=False, arm=arm, embodiment='libero', error=contracts.ApiError(code=contracts.ErrorCode.EXECUTION_FAILED, message='offline: no recorded answer of the solver for this pose and seed, and no live solver'))
        if not ok:
            return contracts.IKResult(ok=False, arm=arm, embodiment='libero', error=contracts.ApiError(code=contracts.ErrorCode.EXECUTION_FAILED, message='the solver found no joints'))
        return contracts.IKResult(ok=True, arm=arm, embodiment='libero', joint_positions=np.asarray(joints, dtype=np.float64))


class Frame:
    """A stand-in adapter that holds the recorded observation of one control step."""

    embodiment = 'libero'

    def __init__(self, run, step=0, blank=()):
        self.pub = ROOT / 'public' / run
        self.record = _Record(self.pub)
        self.observation = _rebuild(self.pub, self.record.observation_node(step))
        self.steps_used = step + 10
        for camera, (r0, r1, c0, c1) in blank:
            cam = self.observation.cameras[camera]
            depth = np.array(cam.depth_m, copy=True)
            depth[r0:r1, c0:c1] = 0.0
            cameras = dict(self.observation.cameras)
            cameras[camera] = dataclasses.replace(cam, depth_m=depth)
            self.observation = dataclasses.replace(self.observation, cameras=cameras)
        task = self.record.reset.get('task') or {}
        self.context = contracts.TaskContext(
            suite=str(task.get('suite', 'offline')), task_id=int(task.get('task_id', 0)), task_name=str(task.get('task_name', 'offline')),
            language=str(task.get('language', 'offline')), family=str(task.get('family', 'offline')),
            metadata={'episode_max_steps': 4500, 'episode_steps_used': self.steps_used, 'episode_steps_remaining': 4500 - self.steps_used})

    def get_observation(self):
        return self.observation

    def get_robot_state(self):
        return self.observation.robot_state

    def get_task_context(self):
        return self.context


def live_pyroki(url='http://127.0.0.1:8116'):
    from cap_harness.providers.pyroki.client import PyRokiProvider
    return PyRokiProvider(url)


def composed_of(session=None, *, program=None, declaration=None, ordering='guided', bounds=None):
    """The composed program of a frozen session (its assembled source and expanded declaration), or of the two texts given."""
    if session is not None:
        directory = ROOT / 'host_only' / 'dev' / session / 'assembled'
        program = (directory / 'program.py').read_text(encoding='utf-8')
        declaration = (directory / 'skill_model.json').read_text(encoding='utf-8')
    if bounds is None:
        import friday_agent
        from friday_agent.campaign import load_campaign
        campaign = load_campaign(Path(friday_agent.__file__).resolve().parents[2] / 'configs' / 'campaign-w0.yaml')
        bounds = Bounds.from_mapping(campaign['skill_search']['bounds'])
    return skill_model.compose(program, declaration, ordering=ordering, bounds=bounds)


def first_search(composed, frame, *, ik_runs=(), live_ik=None, live_segmentation=None, searches=1):
    """Run the composed program in upstream's executor up to and including its first search. Returns what was told."""
    segmentation = RecordedSegmentation(frame.pub, frame.record.rows, live=live_segmentation)
    ik = RecordedIK(runs=(frame.pub.name, *ik_runs), live=live_ik)
    api = CapApi(frame, segmentation_provider=segmentation, ik_providers={'pyroki': ik})
    gate = ToolGate()
    rows, told = [], {}
    registry = ToolRegistry(shared_public_names=(*SHARED_PUBLIC_TOOL_NAMES, planner_module.ENTRY_POINT))

    def refused(name):
        def tool(*args, **kwargs):
            raise RuntimeError(f'offline: `{name}` sends control steps and is not served')
        tool.__name__ = name
        return tool

    for spec in api.register_tools(ToolRegistry()).all_specs(public_only=True):
        function = refused(spec.name) if spec.name.rsplit('.', 1)[-1] in MOTION else spec.function
        registry.add(spec.name, _gated(gate, spec.name, function), layer=spec.layer, capability=spec.capability, public=True)

    def run_skill_model(model, options):
        planner = Planner(model, options, gate=gate, note=rows.append)
        facts = planner.observe(None, None)
        chosen = None
        for _ in range(searches):
            chosen, facts = planner.plan(facts)
        told.update(planner=planner, facts=facts, chosen=chosen)
        return {'offline': True}

    registry.add(planner_module.ENTRY_POINT, run_skill_model, layer='friday', capability='planning', public=True)
    outcome = ProgramExecutor(registry).execute_program(composed)
    told.update(rows=rows, outcome=outcome, gate=gate, segmentation=segmentation, ik=ik, stdout=outcome.stdout)
    return told


def summary(search):
    last = search['passes'][-1]
    return {
        'passes': len(search['passes']), 'considered': len(last['considered']),
        'excluded': sorted(f"{c['skill']}.{c['excluded_by']}" for c in last['considered'] if c.get('excluded_by')),
        'complete': sorted((round(c['estimate'], 4), c['cost_steps'], '>'.join(s['skill'] for s in c['steps'])) for c in last['complete']),
        'chosen': None if search['chosen'] is None else [(s['skill'], s['key']) for s in search['chosen']['steps']],
        'estimate': None if search['chosen'] is None else round(search['chosen']['estimate'], 4),
    }


def recorded_first(run):
    """The first observation row and the first search row of the planner's trace on record."""
    found = {}
    with open(ROOT / 'public' / run / 'record.jsonl') as stream:
        for line in stream:
            if '"skill_search"' not in line:
                continue
            row = json.loads(line).get('planner') or {}
            if row.get('kind') in ('observation', 'search') and row['kind'] not in found:
                found[row['kind']] = row
            if len(found) == 2:
                break
    return found
