"""Round 2, D (N's and T's question): after a zero-motion grasp_plan failure, is the scene the same as the initial state of the other branches?
For every grasp_plan failure (B2, both scenes): control steps, sim seconds, max object displacement post-pre, arm joint change; and for direct
grasp_plan failures, the difference between that call's object poses and the initial poses of the prep branch of the same state (call 0, attempt 0).
Wrist views (observe.PosedWrist.capture) set qpos kinematically and restore the scene snapshot on exit, so they move nothing (code read)."""
import json, math, collections
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
def load(p): return [json.loads(l) for l in open(p)]
for scene in ['scene1', 'scene2']:
    C = load(ROOT + f'agent_{scene}_B2/calls.eval.jsonl')
    home = json.load(open(ROOT + f'agent_{scene}_B2/../transfer_v2/executor.json'))['home_q'] if False else None
    by = {}
    for c in C:
        by[(c['layout_id'], c['k'], c['plan'], c['call_index'], c.get('attempt', 0))] = c
    gp = [c for c in C if c['failure_stage'] == 'grasp_plan']
    disp = max(max(math.dist(c['post_poses'][o][0], c['pre_poses'][o][0]) for o in c['pre_poses']) for c in gp)
    dq = max(max(abs(a - b) for a, b in zip(c['post_q'], c['pre_q'])) for c in gp)
    print(f'{scene}: grasp_plan failures {len(gp)}; control steps max {max(c["control_steps"] for c in gp)}; sim s max {max(c["sim_seconds"] for c in gp)}; '
          f'max object displacement {disp:.2e} m; max joint change {dq:.2e} rad')
    # direct gp failures vs initial state of the prep branch (call 0 attempt 0) of the same state
    diffs = []; qd = []
    for c in gp:
        if c['plan'] != 'direct':
            continue
        for pl in ('prep_o1', 'prep_o2'):
            p = by.get((c['layout_id'], c['k'], pl, 0, 0))
            if p is None:
                continue
            diffs.append(max(math.dist(c['post_poses'][o][0], p['pre_poses'][o][0]) for o in p['pre_poses']))
            qd.append(max(abs(a - b) for a, b in zip(c['post_q'], p['pre_q'])))
    print(f'   direct grasp_plan failure vs prep-branch initial state: pairs {len(diffs)}, max object pose difference {max(diffs):.2e} m, max arm difference {max(qd):.2e} rad')
