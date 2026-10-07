"""D role: are agent v1 scene-1 states identical to H1 transfer_v2 states? Compare the true initial poses of every object (eval-only)
of the first direct call per (layout, k)."""
import json, math
ROOT = '/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/'
A, T = {}, {}
for r in map(json.loads, open(ROOT + 'agent_scene1_B2/calls.eval.jsonl')):
    if r['plan'] == 'direct' and r['call_index'] == 0 and r.get('attempt', 0) == 0:
        A[(r['layout_id'], r['k'])] = r['pre_poses']
for r in map(json.loads, open(ROOT + 'transfer_v2/calls.jsonl')):
    if r.get('plan') == 'direct' and r.get('call_index', 0) == 0:
        T[(r['layout_id'], r['k'])] = r.get('pre_poses')
common = [k for k in A if k in T and T[k] is not None]
md, cnt = 0.0, 0
for k in common:
    for obj, (p, q) in A[k].items():
        if obj in T[k]:
            md = max(md, math.dist(p[:2], T[k][obj][0][:2])); cnt += 1
print(f'paired states {len(common)} (of {len(A)} with a first direct call); object poses compared {cnt}; max planar difference {md:.2e} m')
