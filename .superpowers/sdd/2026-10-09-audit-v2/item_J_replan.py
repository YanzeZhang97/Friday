"""Item J: re-planning replay on the recorded planning poses (CPU, through pilot/run.sh; zero GPU compute, an EGL context only).
Step 0 (feasibility): rebuild the planning world of the logged direct calls from calls.eval plan_poses + pre_q, run the planner's rollout with the
run's own seed, compare grasp_ok with the logged rollout. Variants (if feasible): neighbours at their true poses (evaluation-only), neighbours shifted
by the per-scene mean bias vector; particle check. Usage: pilot/run.sh python <this file> --scene scene1 --arm B2 --mode feasibility --limit 50 --out <json>
Reads only; writes the --out json."""
import argparse, json, os, sys, time, collections
import numpy as np
sys.path.insert(0, '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot')
from cap_pilot import bootstrap
bootstrap.setup(os.environ.get('PILOT_GPU', '1'))
from cap_pilot.scene import Scene  # noqa: E402
from cap_pilot.scenecfg import SCENES  # noqa: E402
from cap_pilot.layouts import load, load_specs  # noqa: E402
from cap_pilot.harness import perturb_layout  # noqa: E402
from cap_pilot.kinematics import Kin  # noqa: E402
from cap_pilot.collision import KinematicWorld  # noqa: E402
from cap_pilot.planner import Planner  # noqa: E402
from cap_pilot.primitive import Primitive, PrimitiveParams, stable_seed  # noqa: E402
from cap_pilot.agent.loop import DESTS  # noqa: E402
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot'
LAYOUTS = {'scene1': 'transfer_v2', 'scene2': 'transfer_scene2'}
BIAS_MM = {'scene1': (9.6, 1.1), 'scene2': (9.6, 0.9)}       # item K (r2_bias_acted on v1.1): mean planar error of B2's non-acted working-set objects

def load_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--scene', default='scene1'); ap.add_argument('--arm', default='B2'); ap.add_argument('--mode', default='feasibility', choices=['feasibility', 'variants', 'particles'])
    ap.add_argument('--limit', type=int, default=50); ap.add_argument('--out', required=True); ap.add_argument('--particles', type=int, default=32); ap.add_argument('--seed', type=int, default=20261009)
    a = ap.parse_args()
    cfg = SCENES[a.scene]; load_specs(cfg)
    scene = Scene(config=cfg); kin = Kin(scene.base_pos); world = KinematicWorld(scene, kin); planner = Planner(kin, world)
    prim = Primitive(scene, kin, world, planner, PrimitiveParams(contact_close_steps=60))
    lays = {l.layout_id: l for l in load(os.path.join(ROOT, LAYOUTS[a.scene], 'layouts.json'))}
    d = os.path.join(ROOT, f'agent11_{a.scene}_{a.arm}')
    calls = [c for c in load_jsonl(d + '/calls.eval.jsonl') if c['plan'] == 'direct' and c.get('attempt', 0) == 0 and c.get('plan_poses')]
    calls.sort(key=lambda c: (c['state_index'], c['call_index']))
    if a.limit:
        calls = calls[:a.limit]
    # known-geometry label (scene 1 only): the transfer_v2 direct plan failed at grasp planning on call 0 -> infeasible
    T = {}
    if a.scene == 'scene1':
        for r in load_jsonl(os.path.join(ROOT, 'transfer_v2', 'plans.jsonl')):
            T[(r['layout_id'], r['k'], r['plan'])] = not (r.get('failure_stage') == 'grasp_plan' and r.get('failure_call') == 0)
    # empirical planar errors (evaluation-only) for the particle check: acted objects (targets) and non-acted working-set objects (neighbours)
    err_t, err_n = [], []
    if a.mode == 'particles':
        for c in load_jsonl(d + '/calls.eval.jsonl'):
            l = lays[c['layout_id']]
            for o in [l.target] + list(l.neighbors):
                if o in c['plan_poses'] and o in c['pre_poses']:
                    e = np.array(c['plan_poses'][o][0][:2]) - np.array(c['pre_poses'][o][0][:2])
                    if np.linalg.norm(e) < 0.05:
                        (err_t if o == c['obj'] else err_n).append(e)
        err_t, err_n = np.array(err_t), np.array(err_n)
    rng = np.random.default_rng(a.seed)
    out = []; t_start = time.time(); cur_layout = None
    for i, c in enumerate(calls):
        l = lays[c['layout_id']]
        if cur_layout != (c['layout_id'], c['k']):
            poses, robot_q, _ = perturb_layout(l, int(c['k']), scene.home_q, cfg); chk = scene.set_layout(poses, robot_q=robot_q); cur_layout = (c['layout_id'], c['k'])
        ws = scene.world_state(); WS = type(ws)
        base_poses = {n: (np.asarray(pq[0], float), np.asarray(pq[1], float)) for n, pq in c['plan_poses'].items()}
        for n, pq in ws.poses.items():                       # objects the log does not list stay at the scene's state
            base_poses.setdefault(n, (np.asarray(pq[0], float), np.asarray(pq[1], float)))
        q = np.asarray(c['pre_q'], float) if c.get('pre_q') else np.asarray(ws.robot_q, float)
        seed = stable_seed(c['call_id'], 'hyp', 'leaders'); dest = DESTS[c['dest']]; tgt = c['obj']
        def roll(poses):
            r = prim.rollout(WS(poses, q.copy()), tgt, dest, seed); return dict(grasp_ok=bool(r.grasp_ok), all_ok=bool(r.all_ok), candidate_idx=r.candidate_idx, wall=r.wall, detail=str(r.detail)[:400])
        rec = dict(call_id=c['call_id'], layout_id=c['layout_id'], k=c['k'], target=tgt, band=c.get('band'), logged_grasp_ok=bool(c['rollout']['grasp_ok']), logged_candidate_idx=c['rollout'].get('candidate_idx'),
                   logged_success=bool(c['success']), truth_feasible=T.get((c['layout_id'], c['k'], 'direct')))
        rec['as_logged'] = roll(base_poses)
        if a.mode in ('variants', 'particles'):
            nb = list(l.neighbors)
            p_truth = dict(base_poses)
            for n in nb:
                if n in c['pre_poses']:
                    p_truth[n] = (np.asarray(c['pre_poses'][n][0], float), base_poses[n][1])      # true planar position, the planning quaternion kept
            rec['neighbours_truth'] = roll(p_truth)
            bx, by = BIAS_MM[a.scene]; p_bias = dict(base_poses)
            for n in nb:
                p, qq = base_poses[n]; p_bias[n] = (p - np.array([bx / 1000.0, by / 1000.0, 0.0]), qq)
            rec['neighbours_debiased'] = roll(p_bias)
        if a.mode == 'particles':
            hits = 0; hits16 = 0
            for s_ in range(a.particles):
                pp = dict(p_bias)
                et = err_t[rng.integers(len(err_t))]; p, qq = pp[tgt]; pp[tgt] = (p - np.array([et[0], et[1], 0.0]), qq)
                for n in nb:
                    en = err_n[rng.integers(len(err_n))]; p, qq = pp[n]; pp[n] = (p - np.array([en[0], en[1], 0.0]), qq)
                ok = roll(pp)['grasp_ok']; hits += ok; hits16 += ok if s_ < 16 else 0
            rec['particle_p32'] = hits / a.particles; rec['particle_p16'] = hits16 / min(16, a.particles)
        out.append(rec)
        if (i + 1) % 10 == 0 or i + 1 == len(calls):
            agree = sum(r['as_logged']['grasp_ok'] == r['logged_grasp_ok'] for r in out)
            print(f'[{i+1}/{len(calls)}] {time.time()-t_start:.0f}s; as-logged grasp_ok agrees with the log in {agree}/{len(out)}', flush=True)
    with open(a.out, 'w') as f:
        json.dump(dict(scene=a.scene, arm=a.arm, mode=a.mode, n=len(out), seconds=time.time() - t_start, records=out), f, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    agree = sum(r['as_logged']['grasp_ok'] == r['logged_grasp_ok'] for r in out)
    print(f'done: {len(out)} calls in {time.time()-t_start:.0f}s; as-logged agreement {agree}/{len(out)}; mismatches: {[(r["call_id"], r["logged_grasp_ok"], r["as_logged"]["grasp_ok"]) for r in out if r["as_logged"]["grasp_ok"] != r["logged_grasp_ok"]][:10]}')

if __name__ == '__main__':
    main()
