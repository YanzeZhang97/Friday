"""Which home camera's grounding vote was right (B-0056 (4)): for every object grounded at the home pose in a run, the candidate each camera voted
for (store/episodes.jsonl, belief_home.votes) is checked against the object's true position (calls.eval.jsonl pre_poses of the state's first call;
evaluation data, read here only to score the votes). 'Right' = the voted candidate's centre within AGREE_M (3 cm) of the true centre.
Run:  python3 -I camera_votes_check.py [run_dir]   (default outputs/pilot/agent12_scene1_Full)"""
import json, sys, collections
import numpy as np
RUN = sys.argv[1] if len(sys.argv) > 1 else "/data/home/yanzezhang/Documents/RoboticAgent/Friday/outputs/pilot/agent12_scene1_Full"
AG = 0.03
truth = {}
for l in open(f"{RUN}/calls.eval.jsonl"):
    r = json.loads(l); key = (r["layout_id"], r["k"])
    if key not in truth and r.get("pre_poses"):
        truth[key] = {n: np.array(v[0][:2]) for n, v in r["pre_poses"].items()}
stat = collections.Counter(); per_obj = collections.defaultdict(collections.Counter); n_states = 0
for l in open(f"{RUN}/store/episodes.jsonl"):
    e = json.loads(l); key = (e["layout_id"], e["k"])
    if key not in truth:
        continue
    n_states += 1; bh = e["belief_home"]; step = bh["step"]
    for name, ob in bh["objects"].items():
        t = truth[key].get(name)
        if t is None:
            continue
        right = {c["id"]: float(np.linalg.norm(np.array(c["center"][:2]) - t)) < AG for c in ob["candidates"]}
        v = {"home": ob["votes"].get(f"{step}:agentview"), "wrist": ob["votes"].get(f"{step}:robot0_eye_in_hand")}
        for cam, vid in v.items():
            k = "no vote" if vid is None else ("right" if right.get(vid, False) else "wrong")
            stat[(cam, k)] += 1; per_obj[name][(cam, k)] += 1
        if v["home"] is not None and v["wrist"] is not None:
            if v["home"] == v["wrist"]:
                stat[("both", "agree")] += 1
            else:
                stat[("both", "disagree")] += 1
                stat[("disagree", "wrist right" if right.get(v["wrist"]) else ("home right" if right.get(v["home"]) else "neither"))] += 1
        stat[("either", "right")] += int(any(right.get(x, False) for x in v.values() if x)); stat[("object", "n")] += 1
N = stat[("object", "n")]
print(f"run {RUN}\nstates {n_states}, object groundings {N}")
for cam in ("home", "wrist"):
    r, w, nv = stat[(cam, "right")], stat[(cam, "wrong")], stat[(cam, "no vote")]
    print(f"  {cam:6s} vote right {r} ({r/N:.3f}), wrong {w} ({w/N:.3f}), no vote {nv}")
print(f"  both voted: agree {stat[('both','agree')]}, disagree {stat[('both','disagree')]} -> " + ", ".join(f"{k[1]} {v}" for k, v in stat.items() if k[0] == "disagree"))
print(f"  at least one camera right: {stat[('either','right')]} ({stat[('either','right')]/N:.3f})")
for name, c in per_obj.items():
    tot = sum(v for k, v in c.items() if k[0] == "home")
    print(f"  {name:16s} home right {c[('home','right')]/tot:.2f}  wrist right {c[('wrist','right')]/tot:.2f}  (n={tot})")
