import math
report = {
    "observations": [],
    "handle": {},
    "bottle": {"seen": [], "relocation": {}, "relocations": [], "guard": {}},
    "plan": {},
    "gripper": [],
    "moves": [],
    "grasps": [],
    "pulls": [],
    "release": {},
    "verify": [],
    "watch": {},
    "outcome": {"phase": "start"},
    "notes": [],
}
FLAGS = {"ended": False, "cancels": 0}
FRAME = {"base": "robot_base"}
STATE = {
    "start": None,
    "closed": None,
    "grasp": None,
    "held_last": None,
    "pull_disp": 0.0,
    "t": 90.0,
    "q_pull": None,
    "ik": {},
    "bottle_last": None,
    "placed": None,
    "observations": 0,
    # every relocation started in this episode: {"origin": [x, y], "place": [x, y]}
    "relocations": [],
    # places seen occupied, in the order the observations confirmed them
    "placed_seen": [],
    # S1 (changes.md): the hand positions read since the last observation that saw the bottles (read_state
    # appends every position it reads; no motion is changed by it), the bottles of that observation, and every
    # change of a bottle-like thing found between two observations, with whom it is attributed to
    "path": [],
    "last_bottles": None,
    "last_bottles_obs": 0,
    "all_changes": [],
    "bottle_unanswered": 0,
    # M1: which seeds each solver answer took, by pose key (bookkeeping for the evidence of a binding)
    "ik_seed": {},
    "ik_last": {},
    "ik_fallbacks": 0,
    # M2: why a bottle in the swept volume got no relocation candidate (the last search that had one)
    "reloc_none": None,
}
GRASP_Q = {"q": None, "yaw": 90.0}
# M1: fallback solver calls (start seed, unseeded) allowed in an episode
IK_FALLBACK_MAX = 24
DOWN = (0.0, 1.0, 0.0, 0.0)
HOLD_MIN = 0.04
OPEN_MIN = 0.5
# The wine bottle (as in the program of 0009-0016)
BOTTLE_FALLBACK = {"x": 0.476, "y": -0.060, "top": 0.152}
BOTTLE_AGREE = 0.03
BOTTLE_VIEW_BIAS_X = 0.012
BOTTLE_MIN_SCORE = 0.30
BOTTLE_GRIP_BELOW_TOP = 0.030
BOTTLE_CARRY_LIFT = 0.14
BOTTLE_HELD_MAX = 0.75
PLACE_TOL = 0.05
BOTTLE_PLACE_DZ = -0.004
BOTTLE_PLACE_RETRY_ABOVE = 0.010
BOTTLE_PLACE2_DZ = -0.006
# several bottles (0021: two standing in the swept volume): masks within this distance are one thing; a
# bottle's origin counts as emptied when nothing bottle-like is seen within MOVED_TOL of it
MERGE_TOL = 0.03
MOVED_TOL = 0.03
# S2 (changes.md): where a bottle-like thing counts as on the table. Was x 0.30..0.85, y -0.35..0.45: 0033 and
# 0036 had a bottle moved by the scene to (0.8597, 0.0961) / (0.8598, 0.0516) (obstacles of observation 1/2,
# score 0.957/0.953; frames TJ2W step 349 and 6C6F step 1440 show it standing on the table) that `bottles`
# dropped, so no check saw it move
# (x_min 0.20: the stove parts the prompt returns lie at x50 0.26-0.27 with score <= 0.133, 0033 program-result)
BOTTLE_REGION = {"x_min": 0.20, "x_max": 1.10, "y_min": -0.60, "y_max": 0.60}
# S1: a change of a bottle-like thing is the robot's when the hand passed within ATTRIB_R (horizontal) of where
# the thing stood before (of where it stands now when nothing was seen before). 0034 and 0037: a bottle went
# 0.30-0.41 m into the drawer's path while the hand was at least 0.26 m from where it stood (frames 9XR3/DKLZ
# steps 80/100, VJQS/QKSK steps 940/980); the drawer reaches 0.14 m to each side of the hand
ATTRIB_R = 0.20
PAIR_MAX = 0.60
# the carry (E1): a standing bottle-like thing within CARRY_CLEAR of the straight carry path lifts the carry so
# that the carried bottle's bottom passes CARRY_MARGIN above its top. 0021 call 100 (bottle-carry-3): the
# carried bottle's bottom 0.14 above the table passed 0.015 m from a placed bottle whose top is 0.152 and
# toppled it (frames LS36 step 1320, N3XW step 1360); the first carry of 0021 passed the other bottle at
# 0.097 m and left it standing (observe-2: (0.3745, 0.0322) against (0.3742, 0.0323) before)
# M4 (changes.md): was 0.07. An unraised carry passed a standing bottle at 0.097 m and left it standing (0021
# relocation 1) and toppled one at 0.015 m (0021 relocation 2); no record has an unraised pass in between. In a
# 0038-like scene the carry to (0.68, 0.22) would pass the placed bottle at 0.0708 m, 1.3 cm below its top,
# unraised. The raised carry is the tried one for such passes (0022, 0023)
CARRY_CLEAR = 0.095
CARRY_MARGIN = 0.05
PLACED_TOP = 0.155
JOINT_LO = (-2.8973, -1.7628, -2.8973, -3.0718, -2.8973, -0.0175, -2.8973)
JOINT_HI = (2.8973, 1.7628, 2.8973, -0.0698, 2.8973, 3.7525, 2.8973)


def note(text):
    report["notes"].append(text)
    print(text)


def rounded(values, digits=4):
    return [round(float(v), digits) for v in values]


def rounded_stats(stats):
    out = {}
    for key in stats:
        if key == "n":
            out[key] = stats[key]
        else:
            out[key] = round(float(stats[key]), 4)
    return out


def quantile(values, fraction):
    ordered = sorted(values)
    if len(ordered) == 0:
        return None
    return ordered[int(round((len(ordered) - 1) * fraction))]


def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def qnormalize(q):
    n = math.sqrt(sum(float(v) * float(v) for v in q))
    return tuple(float(v) / n for v in q)


def tilted(angle_deg):
    # rotation about the base x axis by -angle applied to DOWN (the same quaternions as in 0002-0016):
    # 90 is level (gripper axis along -y), 60 is 30 degrees tips-down
    half = angle_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), -math.sin(half), 0.0, 0.0), DOWN))


def yawed_down(yaw_deg):
    half = yaw_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), 0.0, 0.0, math.sin(half)), DOWN))


GRASP_Q["q"] = yawed_down(90.0)


def quat_angle_deg(a, b):
    na = math.sqrt(sum(float(v) * float(v) for v in a))
    nb = math.sqrt(sum(float(v) * float(v) for v in b))
    dot = abs(sum(float(a[i]) * float(b[i]) for i in range(4))) / (na * nb)
    if dot > 1.0:
        dot = 1.0
    return math.degrees(2.0 * math.acos(dot))


def distance(a, b):
    return math.sqrt(sum((float(a[i]) - float(b[i])) ** 2 for i in range(3)))


def horizontal(a, b):
    return math.sqrt((float(a[0]) - float(b[0])) ** 2 + (float(a[1]) - float(b[1])) ** 2)


def par(binding, key, default=None):
    try:
        return binding["parameters"][key]
    except Exception:
        return default


def fget(facts, name, default=None):
    try:
        value = facts.get(name)
    except Exception:
        return default
    if value is None:
        return default
    return value


def item_of(d, key, default=None):
    try:
        value = d[key]
    except Exception:
        return default
    if value is None:
        return default
    return value


def status(state, evidence):
    return {"status": state, "evidence": evidence}


def entry_of(item, keys):
    # item[k1][k2]... or None
    value = item
    for key in keys:
        try:
            value = value[key]
        except Exception:
            return None
    return value


RUN_STATES = ("done", "failed", "cancelled")


def exec_status(item):
    # how a history entry's execution ended. 0038 conclusion: 'execution None' for both steps, so neither
    # ['execution']['status'] nor ['status'] is where the planner keeps it; several names are asked (bookkeeping)
    for keys in (["execution", "status"], ["execution_status"], ["executed", "status"], ["execute", "status"],
                 ["result", "status"], ["status"], ["execution"], ["ended"], ["outcome"]):
        value = entry_of(item, keys)
        if value is None:
            continue
        text = str(value)
        if text in RUN_STATES:
            return text
        inner = entry_of(value, ["status"])
        if inner is not None and str(inner) in RUN_STATES:
            return str(inner)
    return None


def past(history, skill):
    # the executed skills of this episode with this name: their parameters and whether they went wrong.
    # S3 (changes.md): "bad" is an execution that failed or was cancelled, or a judgement 'failed' (a prediction
    # contradicted, completion failed). A step judged only 'deviated' is not bad: 0034 step 349 held the bar
    # (holding_handle and grasp_depth confirmed) and was judged deviated for a bottle the scene moved; the old
    # text test ('deviated' in the record) put the 'first' grasp behind three re-grasps and the search had to be
    # widened (search 2, step 1503)
    out = []
    try:
        items = list(history)
    except Exception:
        return out
    for item in items:
        text = str(item)
        name = entry_of(item, ["skill"])
        if name is not None:
            if str(name) != skill:
                continue
        elif skill not in text:
            continue
        params = entry_of(item, ["binding", "parameters"])
        judgement = None
        for key in ("judgement", "judged", "verdict"):
            value = entry_of(item, [key])
            if value is not None:
                judgement = str(value)
                break
        run = exec_status(item)
        if judgement is None and run is None:
            bad = ("'failed'" in text) or ('"failed"' in text)
        else:
            bad = judgement == "failed" or str(run) in ("failed", "cancelled")
        out.append({"bad": bad, "params": params, "judgement": judgement, "run": None if run is None else str(run)})
    return out


def steps_left():
    context = None
    try:
        context = get_task_context()
    except Exception:
        return 2000
    meta = None
    try:
        meta = context.metadata
    except Exception:
        meta = None
    if meta is None:
        try:
            meta = context["metadata"]
        except Exception:
            meta = None
    try:
        return int(meta["episode_steps_remaining"])
    except Exception:
        return 2000


def read_state():
    state = get_robot_state()
    pose = state.end_effector_poses["primary"]
    grip = -1.0
    try:
        grip = float(state.gripper_positions["primary"])
    except Exception:
        grip = -1.0
    try:
        FRAME["base"] = state.base_frame
    except Exception:
        pass
    raw = None
    joints = None
    try:
        raw = state.joint_positions["primary"]
        joints = [float(v) for v in raw]
    except Exception:
        joints = None
    # S1: every hand position read is kept for the attribution of changes (bookkeeping only)
    try:
        STATE["path"].append([round(float(pose.position[0]), 4), round(float(pose.position[1]), 4), round(float(pose.position[2]), 4)])
        if len(STATE["path"]) > 600:
            STATE["path"] = STATE["path"][-600:]
    except Exception:
        pass
    return {
        "p": [float(v) for v in pose.position],
        "q": [float(v) for v in pose.quaternion_wxyz],
        "g": grip,
        "j": joints,
        "j_raw": raw,
    }


def summarize(result):
    info = {"ok": False, "status": "unknown", "steps": -1, "truncated": False, "cancelled": False}
    try:
        info["ok"] = bool(result.ok)
    except Exception:
        pass
    try:
        info["status"] = str(result.status)
    except Exception:
        pass
    try:
        info["steps"] = int(result.steps_executed)
    except Exception:
        pass
    try:
        info["truncated"] = bool(result.truncated)
    except Exception:
        pass
    if not info["ok"]:
        text = info["status"]
        try:
            text = text + " " + str(result.error.code)
        except Exception:
            pass
        request = None
        try:
            request = result.error.details["monitor_request"]
        except Exception:
            request = None
        if request is not None:
            info["monitor_request"] = str(request)[:200]
            text = text + " " + str(request)
        if "cancel" in text.lower():
            info["cancelled"] = True
            FLAGS["cancels"] = FLAGS["cancels"] + 1
    if info["truncated"]:
        FLAGS["ended"] = True
        try:
            info["reason"] = str(result.error.details["reason"])
        except Exception:
            pass
    return info


def move(label, position, quat, tries=3, max_steps=200, pos_tol=0.010, ang_tol=4.0, tolerance=0.01):
    target = tuple(float(v) for v in position)
    orientation = tuple(float(v) for v in quat)
    entry = {"label": label, "target": rounded(target), "tries": [], "reached": False}
    best = None
    now = None
    for attempt in range(tries):
        if FLAGS["ended"]:
            entry["skipped"] = "episode ended"
            break
        result = move_to_pose(Pose(target, orientation, FRAME["base"]), tolerance=tolerance, max_steps=max_steps)
        info = summarize(result)
        now = read_state()
        pos_err = distance(now["p"], target)
        ang_err = quat_angle_deg(now["q"], orientation)
        info["pos_err"] = round(pos_err, 4)
        info["ang_err_deg"] = round(ang_err, 2)
        info["at"] = rounded(now["p"])
        info["grip"] = round(now["g"], 3)
        entry["tries"].append(info)
        if info["truncated"]:
            break
        if pos_err <= pos_tol and ang_err <= ang_tol:
            entry["reached"] = True
            break
        if info["cancelled"]:
            entry["cancelled"] = entry.get("cancelled", 0) + 1
            continue
        score = pos_err + 0.002 * ang_err
        if best is not None and best - score < 0.002:
            entry["stalled"] = True
            break
        best = score
    if now is None:
        now = read_state()
    report["moves"].append(entry)
    last = {}
    if len(entry["tries"]) > 0:
        last = entry["tries"][-1]
    print("move " + label + " reached=" + str(entry["reached"]) + " tries=" + str(len(entry["tries"])) + " last=" + str(last))
    return entry["reached"], now


def gripper_cmd(label, kind):
    info = {"label": label, "kind": kind}
    if FLAGS["ended"]:
        info["skipped"] = "episode ended"
        report["gripper"].append(info)
        return read_state()
    try:
        if kind == "open":
            result = open_gripper()
        else:
            result = close_gripper()
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
    now = read_state()
    info["reading"] = round(now["g"], 3)
    info["at"] = rounded(now["p"])
    report["gripper"].append(info)
    print("gripper " + label + " " + kind + " reading=" + str(round(now["g"], 3)))
    return now


def segment_list(camera, prompt):
    out = {"ok": False, "items": []}
    try:
        found = segment_text(camera, prompt)
    except Exception as error:
        note("segment_text failed on " + camera + " for '" + prompt + "': " + str(error))
        return out
    try:
        out["ok"] = bool(found.ok)
    except Exception:
        out["ok"] = False
    if not out["ok"]:
        note("segment_text returned not ok for '" + prompt + "'")
        return out
    segs = []
    try:
        segs = list(found.segmentations)
    except Exception:
        segs = []
    for index, seg in enumerate(segs):
        try:
            box = [float(v) for v in seg.box_xyxy]
        except Exception:
            continue
        score = 0.0
        try:
            score = float(seg.score)
        except Exception:
            score = 0.0
        out["items"].append({"index": index, "box": box, "score": score, "seg": seg})
    return out


def cloud_stats(seg, camera):
    xs = []
    ys = []
    zs = []
    try:
        cloud = mask_to_point_cloud(seg, camera)
        for point in cloud.points:
            xs.append(float(point[0]))
            ys.append(float(point[1]))
            zs.append(float(point[2]))
    except Exception as error:
        note("mask_to_point_cloud failed: " + str(error))
        return None
    if len(xs) < 20:
        return None
    stats = {"n": len(xs)}
    for name, values in (("x", xs), ("y", ys), ("z", zs)):
        for fraction, tag in ((0.1, "10"), (0.3, "30"), (0.5, "50"), (0.9, "90")):
            stats[name + tag] = quantile(values, fraction)
    stats["z98"] = quantile(zs, 0.98)
    return stats


def joint_margin(joints):
    margin = 10.0
    for i in range(7):
        v = float(joints[i])
        margin = min(margin, v - JOINT_LO[i], JOINT_HI[i] - v)
    return margin


def same_joints(a, b):
    try:
        for i in range(7):
            if abs(float(a[i]) - float(b[i])) > 0.001:
                return False
        return True
    except Exception:
        return False


def ik_seeds(seed):
    # M1 (changes.md): the seeds asked in turn. 0038 search 2 (step 1198): the neck pose (0.4603, -0.05, 0.122)
    # with the hand turned +90, seeded with the joints of the hand holding the bar, came back ik_failed (call
    # 113) and the old code asked no other seed, so relocate_bottle offered nothing and no sequence was found;
    # the same pose had an answer from the start configuration (0038 search 0, margin 0.539) and from another
    # bar-holding seed (0034 search 1, margin 0.557)
    # at most IK_FALLBACK_MAX calls of the fallback in an episode (the planner serves 120 solver calls while
    # observing, searching and checking; 0038 used 10)
    out = []
    if seed is not None:
        out.append(["observed", seed])
        if STATE["ik_fallbacks"] >= IK_FALLBACK_MAX:
            return out
    start = STATE["start"]
    if start is not None and start.get("j") is not None:
        if seed is None or not same_joints(seed, start["j"]):
            out.append(["start", start["j"]])
    out.append(["none", None])
    return out


def ik_joints(position, quat, seed):
    tried = []
    for item in ik_seeds(seed):
        name = item[0]
        s = item[1]
        if len(tried) > 0:
            STATE["ik_fallbacks"] = STATE["ik_fallbacks"] + 1
        result = None
        try:
            if s is None:
                result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]))
            else:
                result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]), s)
        except Exception as error:
            tried.append(name + ": raised " + str(error)[:80])
            continue
        ok = False
        joints = None
        try:
            ok = bool(result.ok)
            if ok:
                joints = [float(v) for v in result.joint_positions]
        except Exception:
            ok = False
        if ok and joints is not None:
            tried.append(name + ": answered")
            STATE["ik_last"] = {"seed": name, "tried": tried}
            return joints
        tried.append(name + ": no answer")
    STATE["ik_last"] = {"seed": None, "tried": tried}
    return None


def ik_cached(position, quat, seed):
    key = str(rounded(position, 3)) + "|" + str(rounded(quat, 3))
    if key in STATE["ik"]:
        return STATE["ik"][key]
    joints = ik_joints(position, quat, seed)
    STATE["ik"][key] = joints
    STATE["ik_seed"][key] = item_of(STATE.get("ik_last", {}), "tried", [])
    return joints


def bottle_view(tag):
    view = {"tag": tag, "ok": False, "candidates": [], "others": []}
    found = segment_list("agentview", "wine bottle")
    view["ok"] = found["ok"]
    summary = {"tag": tag, "ok": found["ok"], "candidates": []}
    for item in found["items"]:
        box = item["box"]
        entry = {"index": item["index"], "box": rounded(box, 1), "score": round(item["score"], 3)}
        width = box[2] - box[0]
        height = box[3] - box[1]
        if width > 160.0 or height > 200.0:
            entry["skip"] = "box too large"
            summary["candidates"].append(entry)
            continue
        stats = cloud_stats(item["seg"], "agentview")
        if stats is None:
            entry["skip"] = "no cloud"
            summary["candidates"].append(entry)
            continue
        entry["stats"] = rounded_stats(stats)
        half = 0.5 * math.sqrt((stats["x90"] - stats["x10"]) ** 2 + (stats["y90"] - stats["y10"]) ** 2)
        if stats["z50"] < 0.25 and stats["n"] >= 200 and item["score"] >= 0.03:
            view["others"].append({
                "x": round(stats["x50"] - BOTTLE_VIEW_BIAS_X, 4),
                "y": round(stats["y50"], 4),
                "half": round(half, 4),
                "z98": round(stats["z98"], 4),
                "score": round(item["score"], 3),
            })
        region = BOTTLE_REGION
        plausible = (
            stats["x50"] > region["x_min"] and stats["x50"] < region["x_max"]
            and stats["y50"] > region["y_min"] and stats["y50"] < region["y_max"]
            and stats["z50"] > -0.03 and stats["z50"] < 0.30
        )
        if not plausible:
            entry["skip"] = "outside the table region"
            summary["candidates"].append(entry)
            continue
        span = stats["z90"] - stats["z10"]
        spread_x = stats["x90"] - stats["x10"]
        spread_y = stats["y90"] - stats["y10"]
        standing = (
            stats["z90"] >= 0.09 and stats["z90"] <= 0.20 and stats["z10"] <= 0.06 and span >= 0.05
            and spread_x <= 0.10 and spread_y <= 0.10
        )
        lying = stats["z90"] < 0.075 and stats["z50"] < 0.05 and spread_x <= 0.20 and spread_y <= 0.20
        lifted = stats["z10"] > 0.06
        cand = {
            "index": item["index"],
            "score": item["score"],
            "x": stats["x50"] - BOTTLE_VIEW_BIAS_X,
            "y": stats["y50"],
            "z10": stats["z10"],
            "z50": stats["z50"],
            "z90": stats["z90"],
            "standing": standing,
            "lying": lying,
            "lifted": lifted,
        }
        entry["xy"] = rounded((cand["x"], cand["y"]))
        entry["standing"] = standing
        entry["lying"] = lying
        entry["lifted"] = lifted
        summary["candidates"].append(entry)
        view["candidates"].append(cand)
    report["bottle"]["seen"].append(summary)
    print("bottle view " + tag + " ok=" + str(found["ok"]) + " candidates=" + str(summary["candidates"]))
    return view


def bottle_like(cand):
    return cand["score"] >= BOTTLE_MIN_SCORE and (cand["standing"] or cand["lying"])


def best_standing_near(view, x, y, radius):
    best = None
    for cand in view["candidates"]:
        if not cand["standing"] or cand["score"] < BOTTLE_MIN_SCORE:
            continue
        if abs(cand["x"] - x) > radius or abs(cand["y"] - y) > radius:
            continue
        if best is None or cand["score"] > best["score"]:
            best = cand
    return best


def bottle_top(cand):
    fb = BOTTLE_FALLBACK
    if abs(cand["x"] - fb["x"]) <= BOTTLE_AGREE and abs(cand["y"] - fb["y"]) <= BOTTLE_AGREE:
        return fb["top"]
    return min(max(cand["z90"] + 0.03, 0.12), 0.18)


def bottle_list(view):
    # every bottle-like candidate (score >= 0.3, standing or lying posture), best score first; two masks
    # within MERGE_TOL are one thing (0021: duplicate masks at 0.085 / 0.078 beside 0.922 / 0.93)
    ordered = sorted(view["candidates"], key=score_key, reverse=True)
    out = []
    for cand in ordered:
        if not bottle_like(cand):
            continue
        dup = False
        for other in out:
            if horizontal((cand["x"], cand["y"]), (other["x"], other["y"])) < MERGE_TOL:
                dup = True
        if dup:
            continue
        out.append({
            "x": round(cand["x"], 4),
            "y": round(cand["y"], 4),
            "z90": round(cand["z90"], 4),
            "top": round(bottle_top(cand), 4),
            "standing": cand["standing"],
            "lying": cand["lying"],
            "lifted": cand["lifted"],
            "score": round(cand["score"], 3),
        })
    return out


def score_key(cand):
    return cand["score"]


def xy_of(item):
    try:
        return (float(item["x"]), float(item["y"]))
    except Exception:
        pass
    try:
        return (float(item[0]), float(item[1]))
    except Exception:
        return None


def near_any(xy, items, tol):
    for item in items:
        other = xy_of(item)
        if other is not None and horizontal(xy, other) < tol:
            return True
    return False


def seg_dist(p, a, b):
    # horizontal distance of point p from the segment a-b
    dx = float(b[0]) - float(a[0])
    dy = float(b[1]) - float(a[1])
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return horizontal(p, a)
    t = ((float(p[0]) - float(a[0])) * dx + (float(p[1]) - float(a[1])) * dy) / l2
    t = min(1.0, max(0.0, t))
    return math.sqrt((float(p[0]) - (float(a[0]) + t * dx)) ** 2 + (float(p[1]) - (float(a[1]) + t * dy)) ** 2)


def posture(b):
    if item_of(b, "standing", False):
        return "standing"
    if item_of(b, "lying", False):
        return "lying"
    return "other"


def path_dist(xy, path):
    # the smallest horizontal distance from xy to the hand's path (the positions read, joined in order)
    best = None
    for i in range(len(path)):
        if i == 0:
            d = horizontal(xy, path[0])
        else:
            d = seg_dist(xy, path[i - 1], path[i])
        if best is None or d < best:
            best = d
    return best


def attribute(xy, path):
    d = None
    if path is not None and len(path) > 0:
        d = path_dist(xy, path)
    if d is None:
        return "robot", None
    if d < ATTRIB_R:
        return "robot", round(d, 4)
    return "scene", round(d, 4)


def compute_changes(prev, now, path, rels):
    # prev, now: `bottles` lists of two observations; rels: the relocations started between them. A thing is
    # unchanged when one of the same posture is within MOVED_TOL; a relocation explains its origin emptied and a
    # standing thing at its place; a thing gone and a thing new are paired nearest first (within PAIR_MAX)
    olds = []
    for b in prev:
        k = posture(b)
        if k != "other":
            olds.append({"xy": (float(b["x"]), float(b["y"])), "k": k, "used": False})
    news = []
    for b in now:
        k = posture(b)
        if k != "other":
            news.append({"xy": (float(b["x"]), float(b["y"])), "k": k, "used": False})
    gone = []
    for o in olds:
        kept = False
        for n in news:
            if n["k"] == o["k"] and horizontal(n["xy"], o["xy"]) < MOVED_TOL:
                kept = True
        if not kept:
            gone.append(o)
    new = []
    for n in news:
        was = False
        for o in olds:
            if n["k"] == o["k"] and horizontal(n["xy"], o["xy"]) < MOVED_TOL:
                was = True
        if not was:
            new.append(n)
    out = []
    for rel in rels:
        origin = rel["origin"]
        place = rel["place"]
        entry = {"kind": "relocated", "from": rounded(origin), "to": None, "by": "robot (intended)", "hand_d": 0.0}
        for g in gone:
            if not g["used"] and g["k"] == "standing" and horizontal(g["xy"], origin) < MOVED_TOL:
                g["used"] = True
                break
        for n in new:
            if not n["used"] and n["k"] == "standing" and horizontal(n["xy"], place) <= PLACE_TOL:
                n["used"] = True
                entry["to"] = rounded(n["xy"])
                break
        out.append(entry)
    for n in new:
        if n["used"]:
            continue
        best = None
        for g in gone:
            if g["used"]:
                continue
            d = horizontal(n["xy"], g["xy"])
            if d <= PAIR_MAX and (best is None or d < best[0]):
                best = [d, g]
        n["used"] = True
        if best is not None:
            g = best[1]
            g["used"] = True
            kind = "moved"
            if n["k"] == "lying" and g["k"] == "standing":
                kind = "toppled"
            by, d = attribute(g["xy"], path)
            out.append({"kind": kind, "from": rounded(g["xy"]), "to": rounded(n["xy"]), "posture": n["k"], "by": by, "hand_d": d})
        else:
            by, d = attribute(n["xy"], path)
            out.append({"kind": "appeared", "from": None, "to": rounded(n["xy"]), "posture": n["k"], "by": by, "hand_d": d})
    for g in gone:
        if g["used"]:
            continue
        by, d = attribute(g["xy"], path)
        out.append({"kind": "gone", "from": rounded(g["xy"]), "to": None, "posture": g["k"], "by": by, "hand_d": d})
    return out


def robot_changes(facts):
    # the changes of the last observation that are the robot's and were not intended (deviations)
    out = []
    changes = fget(facts, "changes")
    if changes is None:
        return out
    for c in changes:
        if item_of(c, "by") != "robot":
            continue
        what = "a bottle-like thing " + str(item_of(c, "kind")) + " while the hand passed near it"
        if item_of(c, "kind") == "toppled":
            what = "a standing bottle-like thing now lies: toppled near the hand's path"
        elif item_of(c, "kind") == "appeared" and item_of(c, "posture") == "lying":
            what = "a bottle-like thing is seen lying that did not lie there before"
        elif item_of(c, "kind") == "appeared":
            what = "a bottle-like thing stands where none stood before: something was moved that was not to be moved"
        out.append({"what": what, "evidence": "from " + str(item_of(c, "from")) + " to " + str(item_of(c, "to")) + ", hand path " + str(item_of(c, "hand_d")) + " m from it (robot within " + str(ATTRIB_R) + ")"})
    return out


def best_yaw(b, place, seed, lift):
    # the rule of the program of 0005-0016: of the hand turns +90 and -90 take the one whose joint solutions
    # at the neck and at the place stay furthest from the joint limits (> 0.15 rad; +90 unless -90 is better
    # by 0.05). 0014: +90 margin 0.556, -90 margin 0.15. With a raised carry (E1) the end of the carry above
    # the place is asked too
    best = None
    log = []
    z_grip = b["top"] - BOTTLE_GRIP_BELOW_TOP
    for yaw in (90.0, -90.0):
        q = yawed_down(yaw)
        margin = yaw_margin((b["x"], b["y"]), z_grip, place, q, seed, lift)
        log.append([yaw, margin])
        if margin is not None and margin > 0.15:
            if best is None or margin > best[1] + 0.05:
                best = [yaw, margin]
    return best, log


def yaw_margin(xy, z_grip, place, q, seed, lift):
    j1 = ik_cached((xy[0], xy[1], z_grip), q, seed)
    if j1 is None:
        return None
    j2 = ik_cached((place[0], place[1], z_grip + 0.004), q, j1)
    if j2 is None:
        return None
    margin = min(joint_margin(j1), joint_margin(j2))
    if lift > BOTTLE_CARRY_LIFT + 0.001:
        j3 = ik_cached((place[0], place[1], z_grip + lift), q, j2)
        if j3 is None:
            return None
        margin = min(margin, joint_margin(j3))
    return round(margin, 3)


def is_moved(xy, facts):
    return near_any(xy, fget(facts, "moved", []), MOVED_TOL)


def place_things(facts, xy):
    # what a place must keep clear of: every thing the bottle prompt returns, except the bottle to be moved
    # and bottles already moved away (in this sequence), plus the places bottles were (or are predicted) put
    out = []
    for other in fget(facts, "obstacles", []):
        oxy = xy_of(other)
        if oxy is None:
            continue
        if horizontal(oxy, xy) < 0.05:
            continue
        if is_moved(oxy, facts):
            continue
        out.append(other)
    for p in fget(facts, "placed", []):
        out.append({"x": p[0], "y": p[1], "half": 0.023})
    return out


def carry_plan(facts, xy, place):
    # E1: the standing bottle-like things (not the carried one, not moved away; placed bottles at their places)
    # within CARRY_CLEAR of the straight carry path; the carry lift that passes the carried bottle's bottom
    # CARRY_MARGIN above the tallest of them, never lower than the records' 0.14
    blockers = []
    for b in fget(facts, "bottles", []):
        bxy = xy_of(b)
        if bxy is None or horizontal(bxy, xy) < MOVED_TOL or is_moved(bxy, facts):
            continue
        if not item_of(b, "standing", False):
            continue
        d = seg_dist(bxy, xy, place)
        if d < CARRY_CLEAR:
            blockers.append({"xy": rounded(bxy), "d": round(d, 4), "top": float(item_of(b, "top", PLACED_TOP))})
    for p in fget(facts, "placed", []):
        if near_any((p[0], p[1]), fget(facts, "bottles", []), MOVED_TOL) and not is_moved((p[0], p[1]), facts):
            # an observed placed bottle is in `bottles` already
            continue
        d = seg_dist(p, xy, place)
        if d < CARRY_CLEAR:
            blockers.append({"xy": rounded(p), "d": round(d, 4), "top": PLACED_TOP})
    lift = BOTTLE_CARRY_LIFT
    for item in blockers:
        lift = max(lift, item["top"] + CARRY_MARGIN)
    return round(lift, 4), blockers


def relocate_reachable(facts, binding):
    x = par(binding, "x")
    y = par(binding, "y")
    top = par(binding, "top")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    yaw = par(binding, "yaw", 90.0)
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    if x is None or px is None or top is None:
        return status("unknown", "binding incomplete")
    q = yawed_down(yaw)
    z_grip = top - BOTTLE_GRIP_BELOW_TOP
    seed = fget(facts, "joints")
    j1 = ik_cached((x, y, z_grip), q, seed)
    if j1 is None:
        return status("fails", "no IK answer for the neck grasp at " + str(rounded((x, y, z_grip))) + " yaw " + str(yaw))
    j2 = ik_cached((px, py, z_grip + 0.004), q, j1)
    if j2 is None:
        return status("fails", "no IK answer at the place " + str(rounded((px, py))) + " yaw " + str(yaw))
    margin = min(joint_margin(j1), joint_margin(j2))
    text = "IK at grasp and place"
    if lift > BOTTLE_CARRY_LIFT + 0.001:
        j3 = ik_cached((px, py, z_grip + lift), q, j2)
        if j3 is None:
            return status("fails", "no IK answer for the raised carry above the place at z " + str(round(z_grip + lift, 4)))
        margin = min(margin, joint_margin(j3))
        text = "IK at grasp, place and the raised carry above it"
    if margin <= 0.15:
        return status("fails", "joint-limit margin " + str(round(margin, 3)) + " rad <= 0.15")
    return status("holds", text + ", joint-limit margin " + str(round(margin, 3)) + " rad")


def bound_bottle(facts, binding):
    x = par(binding, "x")
    y = par(binding, "y")
    if x is None:
        return None
    best = None
    for b in fget(facts, "bottles", []):
        d = horizontal((b["x"], b["y"]), (x, y))
        if d < MOVED_TOL and (best is None or d < best[0]):
            best = [d, b]
    if best is None:
        return None
    return best[1]


def relocate_upright(facts, binding):
    b = bound_bottle(facts, binding)
    if b is None:
        return status("unknown", "the bound bottle is not among the bottles seen")
    if item_of(b, "standing", False):
        return status("holds", "standing, top taken at " + str(item_of(b, "top")))
    return status("fails", "not standing")


def relocate_predict_hand(facts, binding):
    # effect hand_released (S5, changes.md): the skill opens the gripper before it goes to the bottle and ends
    # with the arm at its start pose. 0034 search 1 (step 349): without this prediction the planner composed
    # relocate_bottle -> pull_drawer from a hand holding the bar; the relocation let go of it (observation 2,
    # holding_handle false, gripper 0.999) and the plan was revised at step 1503
    out = {}
    if fget(facts, "holding_handle") is True:
        out["holding_handle"] = False
    start = STATE["start"]
    if start is not None:
        out["ee"] = rounded(start["p"])
    return out


def relocate_predict_placed(facts, binding):
    # effect placed_upright: the bound bottle stands at the place and every bottle placed before still stands
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    placed = [[p[0], p[1]] for p in fget(facts, "placed", [])]
    placed.append([px, py])
    return {"placed": placed}


def relocate_bottle(bx, by, top, place, yaw, lift):
    rec = {
        "target": rounded((bx, by)),
        "top": round(top, 4),
        "steps_left": steps_left(),
        "result": "aborted",
        "proprio_ok": False,
        "tries": [],
        "place": rounded(place),
        "yaw": yaw,
        "carry_lift": round(lift, 4),
    }
    report["bottle"]["relocation"] = rec
    report["bottle"]["relocations"].append(rec)
    gq = yawed_down(yaw)
    GRASP_Q["q"] = gq
    GRASP_Q["yaw"] = yaw
    for attempt in range(2):
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        z_grip = top - BOTTLE_GRIP_BELOW_TOP - 0.008 * attempt
        info = {"attempt": attempt, "xy": rounded((bx, by)), "z_grip": round(z_grip, 4)}
        rec["tries"].append(info)
        gripper_cmd("bottle-open-" + str(attempt), "open")
        ok, now = move("bottle-pre-" + str(attempt), (bx, by, top + 0.08), gq, tries=3, max_steps=200, pos_tol=0.010, ang_tol=4.0)
        if not ok:
            info["stop"] = "pre-grasp not reached"
            return rec
        move("bottle-near-" + str(attempt), (bx, by, top + 0.02), gq, tries=2, max_steps=120, pos_tol=0.008, tolerance=0.005)
        ok, now = move("bottle-at-" + str(attempt), (bx, by, z_grip), gq, tries=2, max_steps=120, pos_tol=0.008, tolerance=0.003)
        xy_err = horizontal(now["p"], (bx, by))
        info["xy_err"] = round(xy_err, 4)
        info["z_at"] = round(now["p"][2], 4)
        if xy_err > 0.015 or abs(now["p"][2] - z_grip) > 0.012:
            info["stop"] = "grasp pose not reached"
            move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            return rec
        now = gripper_cmd("bottle-grip-" + str(attempt), "close")
        info["reading"] = round(now["g"], 3)
        z_meas = now["p"][2]
        held = now["g"] > HOLD_MIN and now["g"] < BOTTLE_HELD_MAX
        if held:
            ok, now = move("bottle-lift1-" + str(attempt), (bx, by, z_meas + 0.02), gq, tries=2, max_steps=80, pos_tol=0.008)
            info["reading_lift1"] = round(now["g"], 3)
            held = now["g"] > HOLD_MIN
            if not held:
                info["stop"] = "slipped during the first 2 cm"
        else:
            info["stop"] = "missed (reading " + str(round(now["g"], 3)) + ")"
        if not held:
            gripper_cmd("bottle-reopen-" + str(attempt), "open")
            move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            if attempt == 0 and not FLAGS["ended"]:
                view = bottle_view("bottle-retry")
                again = best_standing_near(view, bx, by, 0.04)
                if again is not None:
                    bx = again["x"]
                    by = again["y"]
                continue
            rec["result"] = "missed"
            return rec
        rec["z_grip_measured"] = round(z_meas, 4)
        # E1: 0.14 as in the records unless a standing thing near the path needs more (carry_plan)
        zc = z_meas + max(BOTTLE_CARRY_LIFT, float(lift))
        legs = [("bottle-lift2", (bx, by, zc))]
        index = 1
        for fraction in (1.0 / 3.0, 2.0 / 3.0, 1.0):
            point = (bx + fraction * (place[0] - bx), by + fraction * (place[1] - by))
            legs.append(("bottle-carry-" + str(index), (point[0], point[1], zc)))
            index = index + 1
        lost_at = None
        for leg in legs:
            ok, now = move(leg[0], leg[1], gq, tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
            if now["g"] <= HOLD_MIN:
                lost_at = leg[0]
                rec["lost_reading"] = round(now["g"], 3)
                break
            if FLAGS["ended"]:
                rec["result"] = "episode ended"
                return rec
        if lost_at is not None:
            rec["result"] = "lost"
            rec["lost_at"] = lost_at
            note("the bottle left the gripper during " + lost_at)
            gripper_cmd("bottle-open-after-loss", "open")
            now = read_state()
            move("bottle-up-after-loss", (now["p"][0], now["p"][1], max(now["p"][2], 0.28)), gq, tries=1, max_steps=120)
            return rec
        px = place[0]
        py = place[1]
        move("bottle-place-high", (px, py, z_meas + 0.03), gq, tries=2, max_steps=150, pos_tol=0.010)
        rec["place_target_dz"] = BOTTLE_PLACE_DZ
        ok, now = move("bottle-place", (px, py, z_meas + BOTTLE_PLACE_DZ), gq, tries=1, max_steps=80, pos_tol=0.008, tolerance=0.003)
        if now["p"][2] - z_meas > BOTTLE_PLACE_RETRY_ABOVE and not FLAGS["ended"]:
            rec["place2_target_dz"] = BOTTLE_PLACE2_DZ
            ok, now = move("bottle-place-2", (px, py, z_meas + BOTTLE_PLACE2_DZ), gq, tries=1, max_steps=60, pos_tol=0.006, tolerance=0.002)
        rec["place_at"] = rounded(now["p"])
        rec["place_dz"] = round(now["p"][2] - z_meas, 4)
        rec["reading_before_release"] = round(now["g"], 3)
        held_to_place = now["g"] > HOLD_MIN
        now = gripper_cmd("bottle-release", "open")
        rec["release_reading"] = round(now["g"], 3)
        rec["release_dz"] = round(now["p"][2] - z_meas, 4)
        move("bottle-clear", (px, py, max(z_meas + 0.17, 0.28)), gq, tries=2, max_steps=150, pos_tol=0.015)
        rec["result"] = "placed"
        rec["proprio_ok"] = held_to_place and now["g"] >= OPEN_MIN
        print("bottle relocation " + str(rec))
        return rec
    return rec


def return_to_start():
    start = STATE["start"]
    if start is None:
        return
    move("home-via", (0.50, 0.10, 0.30), GRASP_Q["q"], tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
    move("home-high", (start["p"][0], start["p"][1], 0.28), tuple(start["q"]), tries=3, max_steps=250, pos_tol=0.012, ang_tol=5.0)
    move("home", tuple(start["p"]), tuple(start["q"]), tries=2, max_steps=150, pos_tol=0.008, ang_tol=4.0)
    if start["j_raw"] is None or FLAGS["ended"]:
        return
    info = {"label": "home-joints"}
    try:
        result = move_to_joints(start["j_raw"], tolerance=0.01, max_steps=150)
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
        note("move_to_joints failed: " + str(error))
    now = read_state()
    info["at"] = rounded(now["p"])
    report["moves"].append(info)
    print("home-joints " + str(info))


def relocate_execute(facts, binding):
    report["outcome"]["phase"] = "relocate_bottle"
    x = par(binding, "x")
    y = par(binding, "y")
    top = par(binding, "top", BOTTLE_FALLBACK["top"])
    place = (par(binding, "place_x"), par(binding, "place_y"))
    yaw = par(binding, "yaw", 90.0)
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    if x is None or place[0] is None:
        return {"status": "failed", "evidence": "binding incomplete"}
    STATE["relocations"].append({"origin": [x, y], "place": [place[0], place[1]], "obs": STATE["observations"]})
    rec = relocate_bottle(x, y, top, place, yaw, lift)
    if FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode ended during the relocation"}
    report["outcome"]["phase"] = "return-to-start"
    return_to_start()
    if FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode ended during the return to the start"}
    if rec["result"] == "placed":
        STATE["placed"] = rounded(place)
        return {"status": "done", "evidence": "placed at " + str(rec.get("place_at")) + ", release_dz " + str(rec.get("release_dz")) + ", reading " + str(rec.get("release_reading"))}
    return {"status": "failed", "evidence": "relocation " + rec["result"]}


def relocate_completion(before, after, binding):
    # the bound bottle: a standing bottle-like thing at the place, nothing bottle-like left at its origin
    bottles = fget(after, "bottles")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    x = par(binding, "x")
    y = par(binding, "y")
    if bottles is None or px is None or x is None:
        return status("unknown", "no bottle segmentation after the relocation")
    at_place = None
    for b in bottles:
        d = horizontal((b["x"], b["y"]), (px, py))
        if item_of(b, "standing", False) and d <= PLACE_TOL and (at_place is None or d < at_place):
            at_place = d
    left = near_any((x, y), bottles, MOVED_TOL)
    if at_place is not None and not left:
        return status("holds", "standing " + str(round(at_place, 4)) + " m from the place; nothing bottle-like left at " + str([x, y]))
    return status("fails", "standing at the place: " + str(at_place is not None) + "; still something bottle-like at the origin " + str([x, y]) + ": " + str(left))


def relocate_deviation(before, after, binding):
    # S1: the changes the observation after the skill attributes to the robot, its own relocation excepted
    # (compute_changes explains the bound bottle's origin and place by the relocation started in between)
    return robot_changes(after)
