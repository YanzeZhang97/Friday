"""Read-only audit of ASPIRE-generated programs (code.py) in aspire-exec/work: lifting load, API usage, sandbox leakage.
Usage: python3 -I cap_corpus.py <root>   (prints a JSON summary; writes nothing)."""
import ast, hashlib, json, os, re, sys, collections

root = sys.argv[1]
API = {"get_observation","segment_sam3_text_prompt","segment_sam3_point_prompt","point_prompt_molmo","plan_grasp","plan_grasp_from_point_clouds",
       "get_oriented_bounding_box_from_3d_points","solve_ik","move_to_joints","open_gripper","close_gripper","goto_pose","goto_home_joint_position",
       "subsample_point_cloud","filter_noise","rotation_matrix_to_quaternion","decompose_transform","depth_to_point_cloud","mask_to_world_points",
       "pixel_to_world_point","transform_points","interpolate_segment","normalize_vector","select_top_down_grasp"}
MOTION = {"solve_ik","move_to_joints","goto_pose","goto_home_joint_position","open_gripper","close_gripper"}
PERCEPT = {"get_observation","segment_sam3_text_prompt","segment_sam3_point_prompt","point_prompt_molmo","plan_grasp","plan_grasp_from_point_clouds"}

progs = {}
for dp, dn, fn in os.walk(root):
    if "site-packages" in dp or ".venv" in dp:
        continue
    if "code.py" in fn:
        p = os.path.join(dp, "code.py")
        try:
            src = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        h = hashlib.sha1(src.encode()).hexdigest()[:12]
        rew = 1 if "reward_1.000" in dp else 0
        task = re.sub(r".*/(libero_[a-z0-9_]+/KITCHEN_SCENE\d+_[a-z_]+|libero_[a-z0-9_]+/LIVING_ROOM_SCENE\d+_[a-z_]+).*", r"\1", dp)
        e = progs.setdefault(h, {"src": src, "paths": 0, "succ": 0, "task": task})
        e["paths"] += 1; e["succ"] += rew

summ = collections.Counter(); per = []
api_calls = collections.Counter(); env_refs = 0; imports = collections.Counter(); parse_fail = 0
for h, e in progs.items():
    src = e["src"]
    try:
        tree = ast.parse(src)
    except SyntaxError:
        parse_fail += 1; continue
    nums, strs, funcs, top_funcs, params = [], [], 0, 0, []
    calls = collections.Counter(); uses_env = False; attr_env = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                nums.append(node.value)
            elif isinstance(node.value, str):
                strs.append(node.value)
        elif isinstance(node, ast.FunctionDef):
            funcs += 1
            params.append(len(node.args.args))
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
            if name in API:
                calls[name] += 1
        elif isinstance(node, ast.Name) and node.id in ("env", "APIS"):
            uses_env = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for m in mods:
                imports[(m or "").split(".")[0]] += 1
    top_funcs = sum(1 for n in tree.body if isinstance(n, ast.FunctionDef))
    # numeric literals that are not trivial (0, 1, -1, 2, small loop counts) are candidates for lifting
    nontriv = [v for v in nums if v not in (0, 1, 2, -1, 3, 0.0, 1.0, 0.5, 2.0)]
    metric_like = [v for v in nontriv if isinstance(v, float) and 0 < abs(v) < 1.0]   # metres / fractions
    prompt_strs = [s for s in strs if re.fullmatch(r"[a-z][a-z \-]{2,40}", s.strip() or "x") and " " in s or s in ("knob","stove","burner","microwave","mug","pan","drawer")]
    per.append({"h": h, "task": e["task"], "replays": e["paths"], "succ": e["succ"], "lines": src.count("\n") + 1, "n_num": len(nums), "n_nontriv": len(nontriv),
                "n_metric": len(metric_like), "n_str": len(strs), "funcs": funcs, "top_funcs": top_funcs, "uses_env": uses_env,
                "motion_calls": sum(calls[k] for k in MOTION), "percept_calls": sum(calls[k] for k in PERCEPT)})
    api_calls.update(calls)
    env_refs += uses_env

import statistics as st
def q(xs, p):
    xs = sorted(xs); return xs[min(len(xs)-1, int(p*(len(xs)-1)))] if xs else None
out = {"unique_programs": len(per), "parse_fail": parse_fail, "replays_total": sum(p["replays"] for p in per),
       "programs_with_any_success": sum(1 for p in per if p["succ"] > 0),
       "lines_median": q([p["lines"] for p in per], .5), "lines_p90": q([p["lines"] for p in per], .9),
       "nontrivial_numeric_literals_median": q([p["n_nontriv"] for p in per], .5), "p10": q([p["n_nontriv"] for p in per], .1), "p90": q([p["n_nontriv"] for p in per], .9),
       "metric_like_literals_median": q([p["n_metric"] for p in per], .5),
       "top_level_defs_median": q([p["top_funcs"] for p in per], .5), "programs_with_no_def": sum(1 for p in per if p["top_funcs"] == 0),
       "programs_referencing_env_or_APIS": env_refs,
       "api_call_sites_total": dict(api_calls.most_common()),
       "imports": dict(imports.most_common(12)),
       "by_task": {}}
bt = collections.defaultdict(list)
for p in per:
    bt[p["task"].split("/")[-1][:60]].append(p)
for t, ps in sorted(bt.items()):
    out["by_task"][t] = {"progs": len(ps), "succ_replays": sum(p["succ"] for p in ps), "replays": sum(p["replays"] for p in ps),
                         "nontriv_med": q([p["n_nontriv"] for p in ps], .5), "lines_med": q([p["lines"] for p in ps], .5)}
print(json.dumps(out, indent=1))
