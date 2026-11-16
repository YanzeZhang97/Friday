import math

# Skill model for "Open the middle layer of the drawer" (framework 0.9.0). The planner is the only entry:
# nothing here runs when the file is loaded.
#
# Facts (observe): the end effector, the gripper reading, the middle and top handles as segmented now, the
# closed reference of the middle handle in this episode, the drawer opening (segmented, or from the hand's
# travel while it holds the bar), the grasp depth, EVERY bottle-like thing seen (0021 had two), how many stand
# in the volume the drawer and the pulling hand sweep, the origins this episode's relocations emptied and the
# places they occupied, other things the bottle prompt returns (obstacles for a place).
#
# Changed in the session after episode 0038 (changes.md, M1-M5): M1 a solver call seeded with the observed joints
# that answers no is asked again from the start configuration, then unseeded (0038 search 2: the neck pose of the
# bottle the scene put in the path had no answer from the bar-holding seed, relocate_bottle offered nothing, no
# sequence); M2 why a bottle in the volume got no relocation candidate is printed and given to conclude; M3 a fifth
# place (0.57, 0.35); M4 the carry is raised for standing things within 0.095 m of its path (was 0.07); M5 how a
# history entry's execution ended is looked up under several names (bookkeeping).
# Changed in the session after episodes 0032-0037 (changes.md, S1-S7): S1 the fact `changes` (what changed among
# the bottle-like things since the last observation, attributed to the robot when the hand passed within 0.20 m of
# where the thing stood, else to the scene) and deviations from robot-attributed changes only (0034, 0037: the scene
# moved a bottle while the hand was far); S2 the bottle region widened to x 0.20..1.10, y -0.60..0.60 (0033, 0036:
# a moved bottle at x 0.86 was dropped); S3 a step judged only 'deviated' is not a failed grasp (0034 search 2);
# S4 `moved` lists only origins empty now (0037: a bottle on an emptied origin was never offered, no sequence);
# S5 effect hand_released of relocate_bottle (0034: relocate_bottle -> pull_drawer from a held bar); S6 the raised
# carry counted as tried (0022/0023); S7 conclude.
# Changed in an earlier session: the bottles are a list and relocate_bottle is bound to one of them
# (0021: the facts tracked one bottle, re-bound it to the second one after the first was placed and judged the
# relocation failed); E1 the carry is raised when a standing bottle is near its path (0021: the second carry
# toppled the first, placed bottle).
#
# Skills (the motions are those of the program of episodes 0009-0016 unless changes.md says otherwise):
#   relocate_bottle  one standing bottle in the swept volume: pick it by the neck from above, place it upright
#                    on free table, return the arm to its start configuration (0005-0021: 17 relocations);
#   grasp_handle     "first": the records' approach (lift, turn in free space, descend, level approach) for a
#                    closed drawer; "regrasp": back off and approach the handle where it is seen now;
#   pull_drawer      pull the held handle: 4 cm level segments to 0.07 m, pitch 30 degrees tips-down, 3 cm
#                    segments until the drawer stops.
# finish: open the gripper, back off, raise, look (report only), and send control steps away from the drawer
# so that the monitor can judge the scene at rest and declare.
#
# Changed against the program of 0009-0016 (changes.md):
#   P1 the grasp plan follows the segmented middle handle above 2 mm of difference (was 1 cm): 0014/0017
#      (4.1 mm, not shifted) are the only runs whose fingers closed shallow (+0.0007 against -0.0034) and the
#      only runs whose 30 degree pitch did not converge (1.53 degrees, steps 1262-1387);
#   P2 after a pitch that ends more than 1 degree from its target, the pitched segments are commanded with the
#      orientation the hand reached (0014: segment 3 reached its position, never converged, was cancelled);
#   P3 a segment that ends without success but reached its target y (within 3 mm) and gained >= 1 cm does not
#      end the pull (0014 / 0017 segment 3: -0.0404 / -0.0395 against target -0.0424); at the real stop the
#      last segment ended 9-10 mm short of its target (0009-0013, 0015, 0016), so that end is unchanged;
#   P4 the re-grasp is a skill the planner chooses, aimed at the handle as segmented now (0007's re-grasp aimed
#      from plan numbers plus hand travel and pushed the drawer 8.7 mm back).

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

# Middle-handle numbers of episode 0001 (identical in the segmentation of 0003-0006 and 0011).
EP1_HANDLE = {"x10": 0.37492, "x30": 0.395, "x50": 0.425, "y50": -0.15154, "z50": 0.11004}
# P1: shift the grasp plan when the seen handle differs from EP1_HANDLE by more than this (and less than 0.10)
PLAN_SHIFT_MIN = 0.002
DOWN = (0.0, 1.0, 0.0, 0.0)
HOLD_MIN = 0.04
HOLD_MAX = 0.65
OPEN_MIN = 0.5
RELEASED_MIN = 0.8
TILT_Y = 0.06
TILT_Z = 0.30
LEVEL_T = 90.0
PITCH_PATH = (75.0, 60.0)
PITCH_AT = 0.07
PULL_TOTAL = 0.24
STALL_GAIN = 0.01
# P2: a pitch that ends further than this from its target orientation did not converge (0014: 1.53;
# converged runs 0.46-0.69)
PITCH_CONVERGED_DEG = 1.0
# P3: a segment counts as having reached its target within this distance in y
SEG_REACHED = 0.003
SEG_CONTINUE_MAX = 3
# held-travel minus segmented opening after the pitched pull: 0.0102-0.0110 in 0009-0016
PITCH_SLIP = 0.0105
# the goal: segmented opening of the middle handle from its closed position
OPEN_GOAL_MIN = 0.14
OPEN_GOAL_MAX = 0.20
# what a pull to the stop gives: 0.1461-0.1477 in 0009-0013, 0015, 0016
PULL_PREDICT = 0.147
# grasp depth (EE y after the close minus the bar's segmented y): -0.0034 / -0.0041 when the plan follows the bar
DEPTH_RECORDS = -0.0034
FACE_TOL = 0.015
REGRASP_MIN_OPEN = 0.03
MID_Z = (0.085, 0.135)
TOP_Z = (0.16, 0.21)

# The wine bottle (as in the program of 0009-0016)
BOTTLE_FALLBACK = {"x": 0.476, "y": -0.060, "top": 0.152}
BOTTLE_AGREE = 0.03
BOTTLE_VIEW_BIAS_X = 0.012
BOTTLE_MIN_SCORE = 0.30
BOTTLE_GRIP_BELOW_TOP = 0.030
BOTTLE_CARRY_LIFT = 0.14
BOTTLE_HELD_MAX = 0.75
# places: the first is where 13 relocations put the bottle (0005-0017); the second was the old program's
# second choice (never used); (0.66, 0.31) was used once (0021 relocation 2); (0.68, 0.22) never tried;
# M3 (changes.md): (0.57, 0.35) last, where a bottle stood upright at the start of 0035-0038 (0.5679, 0.3494)
# until the scene took it away (never set down there)
BOTTLE_PLACES = ((0.61, 0.25), (0.58, 0.27), (0.66, 0.31), (0.68, 0.22), (0.57, 0.35))
PLACE_TOL = 0.05
PLACE_CLEAR = 0.05
BOTTLE_PLACE_DZ = -0.004
BOTTLE_PLACE_RETRY_ABOVE = 0.010
BOTTLE_PLACE2_DZ = -0.006
BOTTLE_MOVED = 0.03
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
BOTTLE_SAFE_PULL = 0.075
SWEEP = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.15}
DRAWER_PATH = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.06}
JOINT_LO = (-2.8973, -1.7628, -2.8973, -3.0718, -2.8973, -0.0175, -2.8973)
JOINT_HI = (2.8973, 1.7628, 2.8973, -0.0698, 2.8973, 3.7525, 2.8973)


# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------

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


FORWARD = tilted(90.0)
GRASP_Q["q"] = yawed_down(90.0)


def back_dir(t):
    rad = t * math.pi / 180.0
    return (0.0, math.sin(rad), math.cos(rad))


def offset(p, d, s):
    return (float(p[0]) + s * d[0], float(p[1]) + s * d[1], float(p[2]) + s * d[2])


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


def inside(region, x, y):
    return x >= region["x_min"] and x <= region["x_max"] and y >= region["y_min"] and y <= region["y_max"]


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


def start_settle():
    now = read_state()
    target = (now["p"][0], now["p"][1], now["p"][2] + 0.003)
    result = move_to_pose(Pose(target, tuple(now["q"]), FRAME["base"]), tolerance=0.002, max_steps=12)
    info = summarize(result)
    info["label"] = "start-settle"
    report["moves"].append(info)
    print("start-settle " + str(info))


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


def ik_seed_text(position, quat):
    key = str(rounded(position, 3)) + "|" + str(rounded(quat, 3))
    tried = STATE["ik_seed"].get(key)
    if tried is None:
        return "cached"
    return ", ".join(tried)


# ----------------------------------------------------------------------------------------------
# perception: handles
# ----------------------------------------------------------------------------------------------

def plausible_handle(stats):
    return (
        stats["x50"] > 0.25 and stats["x50"] < 0.65
        and stats["y50"] > -0.40 and stats["y50"] < 0.0
        and stats["z50"] > -0.02 and stats["z50"] < 0.30
    )


def z_of(item):
    return item["stats"]["z50"]


def look_handles():
    # one segmentation of the handles; "three" is the filter of the program of 0001-0016 (three distinct heights)
    found = segment_list("agentview", "gray horizontal drawer handle")
    out = {"ok": found["ok"], "items": [], "three": None}
    strict = []
    for cand in found["items"]:
        box = cand["box"]
        width = box[2] - box[0]
        height = box[3] - box[1]
        if width > 90.0 or height < 6.0:
            continue
        stats = cloud_stats(cand["seg"], "agentview")
        if stats is None:
            continue
        item = {"index": cand["index"], "score": cand["score"], "stats": stats, "box": box}
        out["items"].append(item)
        cu = (box[0] + box[2]) / 2.0
        cv = (box[1] + box[3]) / 2.0
        if width < 60.0 and height > 20.0 and cu > 200.0 and cu < 380.0 and cv > 100.0 and cv < 300.0 and plausible_handle(stats):
            strict.append(item)
    ordered = sorted(strict, key=z_of)
    distinct = []
    for item in ordered:
        if len(distinct) > 0 and abs(item["stats"]["z50"] - distinct[-1]["stats"]["z50"]) < 0.03:
            if item["score"] > distinct[-1]["score"]:
                distinct[-1] = item
        else:
            distinct.append(item)
    if len(distinct) == 3:
        out["three"] = distinct
    return out


def handle_entry(item, how):
    s = item["stats"]
    return {
        "x": round(s["x50"], 4),
        "y": round(s["y50"], 4),
        "z": round(s["z50"], 4),
        "x10": round(s["x10"], 4),
        "spread_y": round(s["y90"] - s["y10"], 4),
        "score": round(item["score"], 3),
        "n": s["n"],
        "how": how,
    }


def same_handle(entry, closed):
    if closed is None:
        return True
    if abs(entry["x"] - closed["x"]) > 0.04:
        return False
    if closed.get("z") is not None and abs(entry["z"] - closed["z"]) > 0.015:
        return False
    return True


def band_pick(items, zlo, zhi, closed):
    best = None
    for item in items:
        s = item["stats"]
        if item["score"] < 0.25 or s["n"] < 60:
            continue
        if s["z50"] < zlo or s["z50"] > zhi:
            continue
        if s["x50"] < 0.33 or s["x50"] > 0.50:
            continue
        if s["y50"] < -0.30 or s["y50"] > 0.10:
            continue
        if s["y90"] - s["y10"] > 0.045:
            continue
        if closed is not None and not same_handle(handle_entry(item, ""), closed):
            continue
        if best is None or item["score"] > best["score"]:
            best = item
    return best


def pick_handles(look):
    closed = STATE["closed"]
    middle = None
    top = None
    if look["three"] is not None:
        middle = handle_entry(look["three"][1], "middle of three heights")
        top = handle_entry(look["three"][2], "top of three heights")
        if top["z"] < TOP_Z[0] or top["z"] > TOP_Z[1]:
            top = None
        if middle["z"] < MID_Z[0] or middle["z"] > MID_Z[1] or not same_handle(middle, closed):
            middle = None
    if middle is None:
        best = band_pick(look["items"], MID_Z[0], MID_Z[1], closed)
        if best is not None:
            middle = handle_entry(best, "best in the middle height band")
    if top is None:
        best = band_pick(look["items"], TOP_Z[0], TOP_Z[1], None)
        if best is not None:
            top = handle_entry(best, "best in the top height band")
    return middle, top


def set_closed(middle, top, ee):
    # the closed reference: the first observation of this episode with the middle handle seen and the hand away
    if STATE["closed"] is not None or middle is None:
        return
    if distance(ee, (middle["x"], middle["y"], middle["z"])) < 0.10:
        return
    ref = {"x": middle["x"], "y": middle["y"], "z": middle["z"], "x10": middle["x10"]}
    if top is not None and middle["y"] - top["y"] > FACE_TOL:
        ref["y"] = top["y"]
        ref["source"] = "top handle (cabinet face): the middle handle was first seen " + str(round(middle["y"] - top["y"], 4)) + " m ahead of it"
        ref["open_at_start"] = round(middle["y"] - top["y"], 4)
    elif top is not None:
        ref["source"] = "middle handle at observation " + str(STATE["observations"]) + ", within " + str(FACE_TOL) + " of the top handle (closed)"
    else:
        ref["source"] = "middle handle at observation " + str(STATE["observations"]) + "; no top handle seen, taken as closed (hypothesis)"
    STATE["closed"] = ref
    report["handle"]["closed"] = ref
    report["handle"]["first_seen"] = middle
    print("closed reference " + str(ref))


def sweep_region(kind):
    closed = STATE["closed"]
    if closed is None:
        if kind == "sweep":
            return SWEEP
        return DRAWER_PATH
    hx = closed["x"]
    cy = closed["y"]
    y_max = cy + 0.30
    if kind == "path":
        y_max = cy + 0.21
    return {"x_min": hx - 0.145, "x_max": hx + 0.135, "y_min": cy - 0.04, "y_max": y_max}


# ----------------------------------------------------------------------------------------------
# perception: the wine bottle (as in the program of 0009-0016) and other things on the table
# ----------------------------------------------------------------------------------------------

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


def bottle_path_status(view):
    if not view["ok"]:
        return "unknown"
    region = sweep_region("path")
    inside_count = 0
    outside_count = 0
    for cand in view["candidates"]:
        if not bottle_like(cand):
            continue
        if inside(region, cand["x"], cand["y"]):
            inside_count = inside_count + 1
        elif cand["standing"]:
            outside_count = outside_count + 1
    if inside_count > 0:
        return "in_path"
    if outside_count > 0:
        return "clear"
    return "unknown"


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


def pick_bottle(view):
    last = STATE["bottle_last"]
    best = None
    near = None
    for cand in view["candidates"]:
        if not bottle_like(cand):
            continue
        if last is not None and horizontal((cand["x"], cand["y"]), last) <= 0.15:
            if near is None or cand["score"] > near["score"]:
                near = cand
        if best is None or cand["score"] > best["score"]:
            best = cand
    if near is not None:
        return near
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


# ----------------------------------------------------------------------------------------------
# S1: changes of bottle-like things between two observations, and whose doing they are
# ----------------------------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------------------------
# observe and goal
# ----------------------------------------------------------------------------------------------

def holding_now(st):
    g = STATE["grasp"]
    if g is None:
        return False
    if st["g"] <= HOLD_MIN or st["g"] >= HOLD_MAX:
        return False
    c = g["contact"]
    ee = st["p"]
    return abs(ee[0] - c[0]) <= 0.03 and abs(ee[2] - c[2]) <= 0.03 and ee[1] >= c[1] - 0.02


def observe(previous, focus):
    STATE["observations"] = STATE["observations"] + 1
    st = read_state()
    if STATE["start"] is None:
        STATE["start"] = {"p": st["p"], "q": st["q"], "j": st["j"], "j_raw": st["j_raw"], "g": st["g"]}
    ee = st["p"]
    look = look_handles()
    middle, top = pick_handles(look)
    set_closed(middle, top, ee)
    closed = STATE["closed"]
    holding = holding_now(st)
    g = STATE["grasp"]

    opening = None
    source = None
    opening_ev = "no closed reference or no handle seen"
    if holding:
        travel = ee[1] - g["bar_y"]
        slip = 0.0
        if STATE["t"] != LEVEL_T:
            slip = PITCH_SLIP
        opening = g["opening_at_grasp"] + travel - slip
        source = "held"
        STATE["held_last"] = {"opening": opening, "ee_y": ee[1]}
        opening_ev = (
            "hand holds the bar: EE y " + str(round(ee[1], 4)) + " minus the bar y seen before the grasp "
            + str(round(g["bar_y"], 4)) + " plus the opening at the grasp " + str(round(g["opening_at_grasp"], 4))
            + " minus " + str(slip) + " (pitched hand; 0009-0016: held travel minus segmented opening 0.0102-0.0110)"
        )
    elif middle is not None and closed is not None:
        opening = middle["y"] - closed["y"]
        source = "segmented"
        opening_ev = "middle handle y " + str(middle["y"]) + " minus closed y " + str(round(closed["y"], 4)) + " (" + closed["source"] + ")"
    elif STATE["held_last"] is not None:
        opening = STATE["held_last"]["opening"]
        source = "last held"
        opening_ev = "handle not seen now; the last opening measured while the hand held the bar in this episode"

    hand_clear = None
    if middle is not None:
        hand_clear = distance(ee, (middle["x"], middle["y"], middle["z"])) >= 0.10
    elif holding:
        hand_clear = False
    elif closed is not None and opening is not None and closed.get("z") is not None:
        hand_clear = distance(ee, (closed["x"], closed["y"] + opening, closed["z"])) >= 0.10

    depth = None
    if g is not None:
        depth = g["contact"][1] - g["bar_y"]

    view = bottle_view("observe-" + str(STATE["observations"]))
    bottles = None
    sweep_count = None
    obstacles = None
    sweep = sweep_region("sweep")
    if view["ok"]:
        bottles = bottle_list(view)
        sweep_count = 0
        for b in bottles:
            b["in_sweep"] = inside(sweep, b["x"], b["y"])
            if b["in_sweep"]:
                sweep_count = sweep_count + 1
        obstacles = list(view["others"])
        # places occupied by the relocations of this episode, in the order seen
        for rel in STATE["relocations"]:
            place = rel["place"]
            if not near_any(place, STATE["placed_seen"], 0.005):
                for b in bottles:
                    if b["standing"] and horizontal((b["x"], b["y"]), place) <= PLACE_TOL:
                        STATE["placed_seen"].append([place[0], place[1]])
                        break
    else:
        STATE["bottle_unanswered"] = STATE["bottle_unanswered"] + 1
    # S4 (changes.md): `moved` holds the origins of this episode's relocations (origins within MOVED_TOL of an
    # earlier one count once) that are empty NOW. It was latched ("kept from the observation that first saw each
    # emptied"): in 0037 the scene put a second bottle at (0.4603, -0.05), 0.0024 m from the emptied origin
    # (0.458, -0.0495); it stayed in `moved`, relocate_candidates skipped the bottle standing there and the
    # search of step 1198 found no sequence
    moved = None
    if bottles is not None:
        moved = []
        origins = []
        for rel in STATE["relocations"]:
            origin = rel["origin"]
            if near_any(origin, origins, MOVED_TOL):
                continue
            origins.append([origin[0], origin[1]])
            if not near_any(origin, bottles, MOVED_TOL):
                moved.append([origin[0], origin[1]])
        STATE["moved_last"] = moved
    elif STATE.get("moved_last") is not None:
        moved = [[m[0], m[1]] for m in STATE["moved_last"]]
    # S1: what changed among the bottle-like things since the last observation that saw them, and whose doing
    changes = None
    changes_ev = "no bottle segmentation now, or none before"
    if bottles is not None:
        st_path = [p for p in STATE["path"]]
        if STATE["last_bottles"] is not None:
            rels = []
            for rel in STATE["relocations"]:
                if item_of(rel, "obs", -1) >= STATE["last_bottles_obs"]:
                    rels.append(rel)
            changes = compute_changes(STATE["last_bottles"], bottles, st_path, rels)
            for c in changes:
                c["obs"] = STATE["observations"]
                STATE["all_changes"].append(c)
            changes_ev = (
                "against observation " + str(STATE["last_bottles_obs"]) + "; hand path of " + str(len(st_path))
                + " positions; 'robot' when the hand passed within " + str(ATTRIB_R) + " m of where the thing stood before"
            )
        STATE["last_bottles"] = [dict(b) for b in bottles]
        STATE["last_bottles_obs"] = STATE["observations"]
        STATE["path"] = [[round(ee[0], 4), round(ee[1], 4), round(ee[2], 4)]]
    placed = None
    if bottles is not None:
        placed = []
    for place in STATE["placed_seen"]:
        if bottles is None:
            break
        best = None
        for b in bottles:
            d = horizontal((b["x"], b["y"]), place)
            if b["standing"] and d <= PLACE_TOL and (best is None or d < best[0]):
                best = [d, b]
        if best is not None:
            placed.append([best[1]["x"], best[1]["y"]])

    facts = {
        "ee": {"value": rounded(ee), "evidence": "end-effector position, robot_base, measured"},
        "joints": None,
        "gripper": {"value": round(st["g"], 3), "evidence": "gripper reading, 0 closed 1 open"},
        "gripper_open": st["g"] >= RELEASED_MIN,
        "holding_handle": {
            "value": holding,
            "evidence": "reading " + str(round(st["g"], 3)) + " in (" + str(HOLD_MIN) + ", " + str(HOLD_MAX) + ") and the hand on the line of its grasp: " + str(holding),
        },
        "handle": None,
        "top_handle": None,
        "closed_y": None,
        "drawer_opening": None,
        "opening_source": source,
        "hand_clear": hand_clear,
        "grasp_depth": None,
        "bottles": None,
        "bottles_in_sweep": None,
        "bottle_in_sweep": None,
        "moved": {"value": moved, "evidence": "origins of this episode's relocations with nothing bottle-like within " + str(MOVED_TOL) + " m now (an origin with a bottle standing on it again is not in the list)"},
        "placed": None,
        "obstacles": None,
        "changes": {"value": changes, "evidence": changes_ev},
        "steps_left": steps_left(),
    }
    if bottles is not None:
        facts["bottles"] = {"value": bottles, "evidence": "every bottle-like candidate of 'wine bottle' now (score >= " + str(BOTTLE_MIN_SCORE) + ", standing or lying posture), best score first"}
        facts["bottles_in_sweep"] = {"value": sweep_count, "evidence": "bottle-like things inside x " + str(rounded((sweep["x_min"], sweep["x_max"]), 3)) + " y " + str(rounded((sweep["y_min"], sweep["y_max"]), 3))}
        facts["bottle_in_sweep"] = {"value": sweep_count > 0, "evidence": str(sweep_count) + " bottle-like thing(s) in the swept volume; the segmentation answered (no bottle-like thing at all counts as none in the volume)"}
        facts["placed"] = {"value": placed, "evidence": "standing bottle-like things seen within " + str(PLACE_TOL) + " m of the places this episode's relocations used, in the order seen"}
        facts["obstacles"] = {"value": obstacles, "evidence": "every candidate of the bottle prompt (score >= 0.03, >= 200 points, median z < 0.25), the bottles among them"}
    if st["j"] is not None:
        facts["joints"] = rounded(st["j"])
    if middle is not None:
        facts["handle"] = {"value": middle, "evidence": "segmented now: " + middle["how"]}
    if top is not None:
        facts["top_handle"] = {"value": top, "evidence": "segmented now"}
    if closed is not None:
        facts["closed_y"] = {"value": round(closed["y"], 4), "evidence": closed["source"] + " (this episode)"}
    if opening is not None:
        facts["drawer_opening"] = {"value": round(opening, 4), "evidence": opening_ev}
    if depth is not None:
        facts["grasp_depth"] = {"value": round(depth, 4), "evidence": "EE y after the close minus the bar y seen before the grasp (this episode)"}
    summary = {
        "n": STATE["observations"],
        "ee": rounded(ee),
        "grip": round(st["g"], 3),
        "holding": holding,
        "middle": middle,
        "top": top,
        "opening": None,
        "source": source,
        "bottles": bottles,
        "in_sweep": sweep_count,
        "moved": moved,
        "placed": placed,
        "changes": changes,
    }
    if changes is not None and len(changes) > 0:
        print("changes " + str(changes))
    if opening is not None:
        summary["opening"] = round(opening, 4)
    report["observations"].append(summary)
    print("observe " + str(summary))
    return facts


def goal_reached(facts):
    opening = fget(facts, "drawer_opening")
    if opening is None:
        return status("unknown", "the opening of the middle drawer is not known")
    text = "opening " + str(round(opening, 4)) + " (" + str(fget(facts, "opening_source", "predicted")) + ")"
    if opening > OPEN_GOAL_MAX:
        return status("unknown", text + " is more than " + str(OPEN_GOAL_MAX) + ": past any stop seen, a wrong binding")
    if opening >= OPEN_GOAL_MIN:
        return status("holds", text + " >= " + str(OPEN_GOAL_MIN))
    return status("fails", text + " < " + str(OPEN_GOAL_MIN))


# ----------------------------------------------------------------------------------------------
# skill relocate_bottle
# ----------------------------------------------------------------------------------------------

def place_clear_text(place, obstacles):
    sweep = sweep_region("sweep")
    if inside(sweep, place[0], place[1]):
        return False, "the place lies inside the swept volume"
    nearest = None
    for other in obstacles:
        d = horizontal(place, (other["x"], other["y"]))
        need = PLACE_CLEAR + float(item_of(other, "half", 0.0))
        if d < need:
            return False, "a thing at " + str([other["x"], other["y"]]) + " is " + str(round(d, 3)) + " m from the place (needs " + str(round(need, 3)) + ")"
        if nearest is None or d < nearest:
            nearest = d
    return True, "outside the swept volume; nearest other thing " + str(nearest) + " m"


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


def failed_places(history):
    bad = []
    for item in past(history, "relocate_bottle"):
        if item["bad"] and item["params"] is not None:
            bad.append((item_of(item["params"], "place_x"), item_of(item["params"], "place_y")))
    return bad


def place_order(history):
    # the records' place first; a place whose relocation failed in this episode after the others
    bad = failed_places(history)
    order = []
    for place in BOTTLE_PLACES:
        if (place[0], place[1]) not in bad:
            order.append(place)
    for place in BOTTLE_PLACES:
        if (place[0], place[1]) in bad:
            order.append(place)
    return order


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


def relocate_candidates(facts, limit, history):
    # one candidate per standing bottle-like thing in the swept volume that this sequence has not moved yet,
    # best score first; each with the first place (records' place first) clear of everything seen and of the
    # places used, with IK answers; the carry lift from carry_plan
    bottles = fget(facts, "bottles")
    if bottles is None:
        return []
    order = place_order(history)
    seed = fget(facts, "joints")
    out = []
    for b in bottles:
        if not item_of(b, "in_sweep", False) or not item_of(b, "standing", False):
            continue
        xy = (b["x"], b["y"])
        if is_moved(xy, facts):
            continue
        things = place_things(facts, xy)
        # M2: why each place was passed over, printed when the bottle gets no candidate (0038 search 2 left no
        # trace of it; the cause had to be read from the count of solver calls)
        passed = []
        offered = False
        for place in order:
            clear, why = place_clear_text(place, things)
            if not clear:
                passed.append(str(list(place)) + ": " + why)
                continue
            lift, blockers = carry_plan(facts, xy, place)
            best, log = best_yaw(b, place, seed, lift)
            if best is None:
                passed.append(str(list(place)) + ": lift " + str(lift) + ", yaw margins " + str(log) + " (none > 0.15)")
                continue
            carry_text = "carry 0.14 above the grasp (nothing standing within " + str(CARRY_CLEAR) + " m of the path)"
            if lift > BOTTLE_CARRY_LIFT + 0.001:
                carry_text = "carry raised to " + str(lift) + " above the grasp: standing things near the path " + str(blockers)
            neck = (b["x"], b["y"], b["top"] - BOTTLE_GRIP_BELOW_TOP)
            carry_text = carry_text + "; neck IK seeds: " + ik_seed_text(neck, yawed_down(best[0]))
            offered = True
            out.append({
                "roles": {"bottle": {"fact": "bottles", "x": b["x"], "y": b["y"]}},
                "parameters": {
                    "x": b["x"],
                    "y": b["y"],
                    "top": b["top"],
                    "place_x": place[0],
                    "place_y": place[1],
                    "yaw": best[0],
                    "lift": lift,
                },
                "evidence": "standing bottle at " + str([b["x"], b["y"]]) + " (score " + str(item_of(b, "score")) + ") in the swept volume; place " + str(list(place)) + " (" + why + "); " + carry_text + "; yaw margins " + str(log),
            })
            break
        if not offered:
            text = "relocate_candidates: no candidate for the standing bottle at " + str([b["x"], b["y"]]) + " (seed " + ("observed joints" if seed is not None else "none") + "): " + " | ".join(passed)
            STATE["reloc_none"] = text
            note(text[:1500])
    return out[:limit]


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


def relocate_place_clear(facts, binding):
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    x = par(binding, "x")
    y = par(binding, "y")
    if px is None or x is None:
        return status("unknown", "no place")
    if fget(facts, "obstacles") is None:
        return status("unknown", "no segmentation of the table")
    clear, why = place_clear_text((px, py), place_things(facts, (x, y)))
    if clear:
        return status("holds", why)
    return status("fails", why)


def relocate_place_tried(facts, binding):
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    if px is None:
        return status("unknown", "no place")
    if abs(px - BOTTLE_PLACES[0][0]) < 0.005 and abs(py - BOTTLE_PLACES[0][1]) < 0.005:
        return status("holds", "the place of 0005-0021 (16 relocations, every bottle upright)")
    if abs(px - 0.66) < 0.005 and abs(py - 0.31) < 0.005:
        return status("holds", "0021 second relocation: placed upright, 0.0046 m from the place, standing to the end")
    if abs(px - 0.57) < 0.005 and abs(py - 0.35) < 0.005:
        return status("unknown", "a bottle stood upright here at the start of 0035-0038 (0.5679, 0.3494); no record set one down here")
    return status("unknown", "no record placed a bottle here")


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


def relocate_carry_clear(facts, binding):
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    x = par(binding, "x")
    px = par(binding, "place_x")
    if x is None or px is None:
        return status("unknown", "binding incomplete")
    if lift <= BOTTLE_CARRY_LIFT + 0.001:
        return status("holds", "no standing bottle-like thing within " + str(CARRY_CLEAR) + " m of the carry path: the records' carry")
    # S6: the raised carry ran in 0022 and 0023 and left the bottle placed first standing (previous/diagnosis.md
    # 1b: (0.6214, 0.2457) through steps 1320-1600, (0.6215, 0.2447) from 1320 to 2490)
    return status("holds", "the carry is raised to " + str(lift) + " above the grasp to pass a standing thing near the path (0022, 0023: the passed bottle stayed standing)")


def relocate_predict(facts, binding):
    # effect out_of_sweep: the bound bottle leaves its origin and the swept volume; every other bottle-like
    # thing stays where it is (one fewer in the volume)
    x = par(binding, "x")
    y = par(binding, "y")
    count = fget(facts, "bottles_in_sweep")
    out = {}
    if count is not None:
        left = max(int(count) - 1, 0)
        out["bottles_in_sweep"] = left
        out["bottle_in_sweep"] = left > 0
    moved = [[m[0], m[1]] for m in fget(facts, "moved", [])]
    moved.append([x, y])
    out["moved"] = moved
    return out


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


def bottle_changes(before, after, origin, place):
    # an unwanted effect on the bottles: a bottle-like thing lying where none lay before, or a standing one at
    # a position where none stood before (not the place of this binding). 0021 observe-3: a bottle lying at
    # (0.6828, 0.2357) after the second relocation, where the first had stood at (0.6093, 0.2457)
    out = []
    b0 = fget(before, "bottles")
    b1 = fget(after, "bottles")
    if b0 is None or b1 is None:
        return out
    for a in b1:
        axy = (a["x"], a["y"])
        if item_of(a, "lying", False):
            was = False
            for b in b0:
                if item_of(b, "lying", False) and horizontal(axy, (b["x"], b["y"])) < 0.05:
                    was = True
            if not was:
                out.append({"what": "a bottle-like thing is seen lying that did not lie there before", "evidence": "at " + str(list(axy)) + " score " + str(item_of(a, "score"))})
            continue
        if not item_of(a, "standing", False):
            continue
        if near_any(axy, b0, MOVED_TOL):
            continue
        if place is not None and horizontal(axy, place) <= PLACE_TOL:
            continue
        out.append({"what": "a bottle-like thing stands where none stood before: something was moved that was not to be moved", "evidence": "at " + str(list(axy)) + " score " + str(item_of(a, "score"))})
    return out


def relocate_deviation(before, after, binding):
    # S1: the changes the observation after the skill attributes to the robot, its own relocation excepted
    # (compute_changes explains the bound bottle's origin and place by the relocation started in between)
    return robot_changes(after)


# ----------------------------------------------------------------------------------------------
# skill grasp_handle
# ----------------------------------------------------------------------------------------------

def plan_from_handle(h):
    # the grasp of 0002-0016: target 1 cm past the bar median, 4 mm below it, 2.5 cm past its x10; the
    # episode-0001 numbers are kept when the seen handle agrees with them within PLAN_SHIFT_MIN
    d = (h["x10"] - EP1_HANDLE["x10"], h["y"] - EP1_HANDLE["y50"], h["z"] - EP1_HANDLE["z50"])
    big = max(abs(d[0]), abs(d[1]), abs(d[2]))
    shift = (0.0, 0.0, 0.0)
    if big > PLAN_SHIFT_MIN and big < 0.10:
        shift = d
    gx = EP1_HANDLE["x10"] + 0.025 + shift[0]
    gy = EP1_HANDLE["y50"] - 0.010 + shift[1]
    gz = EP1_HANDLE["z50"] - 0.004 + shift[2]
    return {"x": round(gx, 5), "y": round(gy, 5), "z": round(gz, 5), "shift": rounded(shift), "delta": rounded(d)}


def grasp_candidates(facts, limit, history):
    if fget(facts, "holding_handle") is True:
        return []
    h = fget(facts, "handle")
    if h is None:
        return []
    opening = fget(facts, "drawer_opening")
    ee = fget(facts, "ee")
    near = False
    if ee is not None:
        near = distance(ee, (h["x"], h["y"], h["z"])) < 0.15
    before = past(history, "grasp_handle")
    first_failed = False
    for item in before:
        if item["bad"] and item["params"] is not None and item_of(item["params"], "variant") == "first":
            first_failed = True
    out = []
    if (opening is None or opening < REGRASP_MIN_OPEN) and not near:
        plan = plan_from_handle(h)
        first = {
            "roles": {"handle": {"fact": "handle", "y": h["y"]}},
            "parameters": {"variant": "first", "x": plan["x"], "y": plan["y"], "z": plan["z"], "t": LEVEL_T, "dz": 0.0},
            "evidence": "closed middle handle at " + str([h["x"], h["y"], h["z"]]) + "; difference to the episode-0001 numbers " + str(plan["delta"]) + ", plan shift " + str(plan["shift"]),
        }
        if not first_failed:
            # the records' approach is the only candidate for a closed drawer with the hand away
            return [first]
        out.append(first)
    t = LEVEL_T
    if opening is not None and opening >= PITCH_AT - 0.01:
        t = PITCH_PATH[-1]
    for dz in (0.0, -0.006, 0.006):
        out.append({
            "roles": {"handle": {"fact": "handle", "y": h["y"]}},
            "parameters": {
                "variant": "regrasp",
                "x": round(h["x10"] + 0.025, 5),
                "y": round(h["y"] - 0.006, 5),
                "z": round(h["z"] - 0.004 + dz, 5),
                "t": t,
                "dz": dz,
            },
            "evidence": "approach along the gripper axis to the handle seen now at " + str([h["x"], h["y"], h["z"]]),
        })
    good = []
    later = []
    for cand in out:
        bad = False
        for item in before:
            if item["bad"] and item["params"] is not None and item_of(item["params"], "variant") == cand["parameters"]["variant"] and item_of(item["params"], "dz") == cand["parameters"]["dz"]:
                bad = True
        if bad:
            later.append(cand)
        else:
            good.append(cand)
    return (good + later)[:limit]


def path_clear(facts, binding):
    inside_now = fget(facts, "bottle_in_sweep")
    if inside_now is None:
        return status("unknown", "the bottle segmentation did not answer: what stands in the swept volume is not known")
    if inside_now:
        return status("fails", str(fget(facts, "bottles_in_sweep", "a")) + " bottle-like thing(s) in the volume the drawer and the pulling hand sweep")
    return status("holds", "no bottle-like thing in the swept volume")


def hand_free(facts, binding):
    if fget(facts, "holding_handle") is True:
        return status("fails", "the hand holds the bar")
    return status("holds", "the hand holds nothing")


def grasp_reachable(facts, binding):
    x = par(binding, "x")
    if x is None:
        return status("unknown", "binding incomplete")
    t = par(binding, "t", LEVEL_T)
    target = (x, par(binding, "y"), par(binding, "z"))
    j = ik_cached(target, tilted(t), fget(facts, "joints"))
    if j is None:
        return status("fails", "no IK answer at " + str(rounded(target)) + " pitch " + str(90.0 - t))
    return status("holds", "IK answer at " + str(rounded(target)))


def grasp_variant_tried(facts, binding):
    variant = par(binding, "variant")
    opening = fget(facts, "drawer_opening")
    if variant == "first":
        return status("holds", "the approach of 0005-0017 to a closed drawer")
    if opening is not None and opening >= 0.13:
        return status("fails", "re-grasp at opening " + str(round(opening, 4)) + ": 0007 re-grasped at the stop, pushed the drawer back and did not hold")
    return status("unknown", "a re-grasp below 0.13 of opening was never tried")


def grasp_predict_hold(facts, binding):
    return {"holding_handle": True}


def grasp_predict_depth(facts, binding):
    if par(binding, "variant") == "first":
        return {"grasp_depth": DEPTH_RECORDS}
    return {"grasp_depth": -0.003}


def grasp_first(plan):
    gx = plan["x"]
    gy = plan["y"]
    gz = plan["z"]
    move("lift", (gx, TILT_Y, TILT_Z), DOWN, tries=3, max_steps=200)
    for angle in (30.0, 60.0, 90.0):
        move("tilt-" + str(int(angle)), (gx, TILT_Y, TILT_Z), tilted(angle), tries=4, max_steps=250, pos_tol=0.015, ang_tol=4.0)
    if FLAGS["ended"]:
        return False
    move("descend", (gx, 0.02, 0.21), FORWARD, tries=3, max_steps=200)
    move("pregrasp", (gx, gy + 0.11, gz), FORWARD, tries=3, max_steps=200, pos_tol=0.008)
    offsets = ((0.0, 0.0, 0.0), (0.0, -0.010, -0.012), (0.0, -0.010, 0.012))
    for attempt_index in range(len(offsets)):
        if FLAGS["ended"]:
            return False
        left = steps_left()
        if attempt_index > 0 and left < 600:
            note("not enough steps for grasp attempt " + str(attempt_index) + ": " + str(left))
            return False
        dx, dy, dz = offsets[attempt_index]
        tx = gx + dx
        ty = gy + dy
        tz = gz + dz
        record = {"tag": "grasp-" + str(attempt_index), "target": rounded((tx, ty, tz)), "steps_left": left}
        report["grasps"].append(record)
        if attempt_index > 0:
            gripper_cmd("reopen-" + str(attempt_index), "open")
            now = read_state()
            safe_y = max(now["p"][1], ty + 0.10)
            move("backoff-" + str(attempt_index), (now["p"][0], safe_y, now["p"][2]), FORWARD, tries=2, max_steps=120)
            move("pregrasp-" + str(attempt_index), (tx, ty + 0.10, tz), FORWARD, tries=3, max_steps=200, pos_tol=0.008)
        for depth in (0.065, 0.03, 0.0):
            move("approach-" + str(attempt_index) + "-" + str(int(round(depth * 1000))), (tx, ty + depth, tz), FORWARD, tries=2, max_steps=100, pos_tol=0.008)
        now = read_state()
        record["at_contact"] = rounded(now["p"])
        if FLAGS["ended"]:
            return False
        now = gripper_cmd("grip-" + str(attempt_index), "close")
        held = now["g"] > HOLD_MIN and now["g"] < HOLD_MAX
        record["reading"] = round(now["g"], 3)
        record["held"] = held
        print("grasp " + str(attempt_index) + " reading=" + str(round(now["g"], 3)) + " held=" + str(held))
        if held:
            return True
    return False


def grasp_again(p):
    # P4: approach the handle where it is seen now, along the gripper axis (level, or 30 degrees tips-down
    # when the drawer is open by 6 cm or more); the "at" move is one try so that it does not press on
    tag = "regrasp-" + str(len(report["grasps"]))
    t = float(p["t"])
    target = (float(p["x"]), float(p["y"]), float(p["z"]))
    gripper_cmd(tag + "-open", "open")
    now = read_state()
    b = back_dir(t)
    if distance(now["p"], target) < 0.15:
        t_now = STATE["t"]
        move(tag + "-backoff", offset(now["p"], back_dir(t_now), 0.08), tilted(t_now), tries=2, max_steps=80)
    else:
        move(tag + "-lift", (target[0], TILT_Y, TILT_Z), DOWN, tries=3, max_steps=200)
        for angle in (30.0, 60.0, 90.0):
            if angle <= t + 0.5:
                move(tag + "-tilt-" + str(int(angle)), (target[0], TILT_Y, TILT_Z), tilted(angle), tries=4, max_steps=250, pos_tol=0.015, ang_tol=4.0)
    move(tag + "-pre", offset(target, b, 0.10), tilted(t), tries=3, max_steps=150, pos_tol=0.008)
    move(tag + "-near", offset(target, b, 0.04), tilted(t), tries=2, max_steps=80, pos_tol=0.008)
    move(tag + "-at", target, tilted(t), tries=1, max_steps=60, pos_tol=0.008)
    now = gripper_cmd(tag + "-close", "close")
    held = now["g"] > HOLD_MIN and now["g"] < HOLD_MAX
    report["grasps"].append({"tag": tag, "t": t, "target": rounded(target), "at_contact": rounded(now["p"]), "reading": round(now["g"], 3), "held": held})
    print(tag + " held=" + str(held))
    return held, t


def grasp_execute(facts, binding):
    report["outcome"]["phase"] = "grasp_handle"
    h = fget(facts, "handle")
    if h is None:
        return {"status": "failed", "evidence": "no middle handle in the facts"}
    opening = fget(facts, "drawer_opening", 0.0)
    variant = par(binding, "variant", "first")
    plan = {"x": par(binding, "x"), "y": par(binding, "y"), "z": par(binding, "z")}
    report["plan"] = {"variant": variant, "grasp": rounded((plan["x"], plan["y"], plan["z"])), "handle": h, "opening": opening}
    if variant == "first":
        start_settle()
        held = grasp_first(plan)
        t = LEVEL_T
    else:
        held, t = grasp_again({"x": plan["x"], "y": plan["y"], "z": plan["z"], "t": par(binding, "t", LEVEL_T)})
    if FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode ended during the grasp"}
    now = read_state()
    STATE["grasp"] = {
        "bar_y": float(h["y"]),
        "bar_x": float(h["x"]),
        "bar_z": float(h["z"]),
        "contact": now["p"],
        "opening_at_grasp": float(opening),
        "variant": variant,
    }
    STATE["t"] = t
    STATE["q_pull"] = None
    STATE["pull_disp"] = 0.0
    depth = now["p"][1] - float(h["y"])
    report["outcome"]["grasp_depth"] = round(depth, 4)
    evidence = variant + " grasp: reading " + str(round(now["g"], 3)) + ", EE " + str(rounded(now["p"])) + ", depth " + str(round(depth, 4))
    if held:
        return {"status": "done", "evidence": evidence}
    return {"status": "failed", "evidence": evidence + ": not held"}


def grasp_completion(before, after, binding):
    if fget(after, "holding_handle") is True:
        return status("holds", "reading in the hold band, hand on the bar")
    return status("fails", "the hand does not hold the bar (reading " + str(fget(after, "gripper")) + ")")


def handle_deviation(before, after, binding):
    # every bottle-like thing, not one tracked bottle (0021: two bottles). S1: only what the robot's hand came
    # near; a change the scene made (0034 step 349, 0037 step 1198: hand >= 0.26 m from where the bottle stood)
    # is in the fact `changes` with by 'scene' and is not a deviation of this skill
    return robot_changes(after)


# ----------------------------------------------------------------------------------------------
# skill pull_drawer
# ----------------------------------------------------------------------------------------------

def pull_candidates(facts, limit, history):
    if fget(facts, "holding_handle") is not True:
        return []
    opening = fget(facts, "drawer_opening", 0.0)
    path = "level 4 cm to 0.07, pitch 30 degrees, 3 cm segments"
    if STATE["t"] != LEVEL_T or opening >= PITCH_AT:
        path = "3 cm segments, pitched"
    return [{
        "roles": {"handle": {"fact": "handle", "held": True}},
        "parameters": {"from_opening": round(float(opening), 3), "to": "stop", "path": path},
        "evidence": "the hand holds the bar; opening now " + str(round(float(opening), 4)),
    }]


def holding_cond(facts, binding):
    if fget(facts, "holding_handle") is True:
        return status("holds", "the hand holds the bar")
    return status("fails", "the hand does not hold the bar")


def depth_like_records(facts, binding):
    depth = fget(facts, "grasp_depth")
    if depth is None:
        return status("unknown", "no grasp in this episode yet")
    if depth >= -0.0075 and depth <= -0.0005:
        return status("holds", "grasp depth " + str(round(depth, 4)) + " within -0.0075..-0.0005 (records that reached the stop: -0.0034/-0.0041)")
    return status("fails", "grasp depth " + str(round(depth, 4)) + " outside -0.0075..-0.0005 (0014/0017 at +0.0007: pitch did not converge, pull ended at 0.115)")


def pull_predict(facts, binding):
    opening = fget(facts, "drawer_opening", 0.0)
    return {"drawer_opening": max(PULL_PREDICT, float(opening))}


def pitch_hand(o, log):
    reached_t = LEVEL_T
    for t in PITCH_PATH:
        if FLAGS["ended"]:
            break
        now = read_state()
        target = (o[0], now["p"][1], o[2])
        result = move_to_pose(Pose(target, tilted(t), FRAME["base"]), tolerance=0.01, max_steps=80)
        info = summarize(result)
        after = read_state()
        info["label"] = "pitch-" + str(int(round(90.0 - t)))
        info["at"] = rounded(after["p"])
        info["ang_err_deg"] = round(quat_angle_deg(after["q"], tilted(t)), 2)
        info["grip"] = round(after["g"], 3)
        log["pitch"].append(info)
        print("pitch " + str(info))
        if info["truncated"]:
            break
        if after["g"] < HOLD_MIN:
            return reached_t, True
        if info["ang_err_deg"] > 6.0:
            note("pitch to " + str(int(round(90.0 - t))) + " degrees not reached; keeping " + str(int(round(90.0 - reached_t))))
            break
        reached_t = t
        if info["cancelled"]:
            note("pitch move cancelled by the monitor")
            break
    return reached_t, False


def pull_drawer(disp_base, t, tag, guard):
    origin = read_state()
    o = origin["p"]
    log = {
        "tag": tag,
        "origin": rounded(o),
        "disp_base": round(disp_base, 4),
        "t_start": t,
        "grip_start": round(origin["g"], 3),
        "guard_clear_at_start": guard["clear"],
        "segments": [],
        "pitch": [],
        "continued": 0,
        "end": "limit",
    }
    best = disp_base
    seg_y = o[1]
    last_y = o[1]
    k = 0
    pitch_done = t != LEVEL_T
    for iteration in range(24):
        if FLAGS["ended"]:
            log["end"] = "episode ended"
            break
        if steps_left() < 90:
            log["end"] = "budget"
            break
        disp = disp_base + (last_y - o[1])
        if disp >= PULL_TOTAL:
            log["end"] = "total reached"
            break
        if (not guard["clear"]) and disp >= BOTTLE_SAFE_PULL - 0.015:
            view = bottle_view(tag + "-guard")
            state = bottle_path_status(view)
            guard["checks"].append({"tag": tag + "-guard", "disp": round(disp, 4), "status": state})
            if state == "clear":
                guard["clear"] = True
            else:
                log["end"] = "bottle_guard (" + state + ")"
                note("pull stopped at " + str(round(disp, 3)) + " m: bottle " + state + " for the drawer path")
                break
        if (not pitch_done) and disp >= PITCH_AT:
            pitch_done = True
            new_t, lost = pitch_hand(o, log)
            t = new_t
            now = read_state()
            if lost:
                log["end"] = "lost"
                break
            if t != LEVEL_T:
                err = quat_angle_deg(now["q"], tilted(t))
                if err > PITCH_CONVERGED_DEG:
                    # P2: command what the hand reached (0014: 1.53 degrees short, joints settled off target)
                    STATE["q_pull"] = [float(v) for v in now["q"]]
                    log["pitch_not_converged_deg"] = round(err, 2)
                    note("pitch ended " + str(round(err, 2)) + " degrees from its target: pitched segments use the reached orientation")
            if now["p"][1] > last_y:
                last_y = now["p"][1]
            seg_y = now["p"][1]
            k = 0
            continue
        step_len = 0.04
        if t != LEVEL_T:
            step_len = 0.03
        k = k + 1
        ty = seg_y + step_len * k
        if not guard["clear"]:
            cap_y = o[1] + (BOTTLE_SAFE_PULL - disp_base)
            if ty > cap_y:
                ty = cap_y
        q_seg = tilted(t)
        if t != LEVEL_T and STATE["q_pull"] is not None:
            q_seg = tuple(STATE["q_pull"])
        grip_before = read_state()["g"]
        target = (o[0], ty, o[2])
        result = move_to_pose(Pose(target, q_seg, FRAME["base"]), tolerance=0.01, max_steps=45)
        info = summarize(result)
        now = read_state()
        gain = now["p"][1] - last_y
        reached = abs(now["p"][1] - ty) <= SEG_REACHED
        info["t"] = t
        info["target_y"] = round(ty, 4)
        info["y"] = round(now["p"][1], 4)
        info["z"] = round(now["p"][2], 4)
        info["gain"] = round(gain, 4)
        info["reached"] = reached
        info["grip"] = round(now["g"], 3)
        info["ang_err_deg"] = round(quat_angle_deg(now["q"], q_seg), 2)
        log["segments"].append(info)
        print("pull " + tag + " seg " + str(len(log["segments"])) + " " + str(info))
        if info["truncated"]:
            log["end"] = "episode ended"
            break
        if now["g"] < HOLD_MIN:
            log["end"] = "lost"
            break
        if now["p"][1] > last_y:
            last_y = now["p"][1]
            if disp_base + (last_y - o[1]) > best:
                best = disp_base + (last_y - o[1])
        held_on = now["g"] > grip_before - 0.05
        if info["cancelled"]:
            # the monitor cancels a still pull (the stop: 0009-0016 step 1360/1380, last segment 9-10 mm short
            # of its target), a slipping bar or a bottle in the path. P3: go on only when this segment reached
            # its target, gained, the reading did not fall and the bottle is seen clear of the path
            if reached and gain >= STALL_GAIN and held_on and log["continued"] < SEG_CONTINUE_MAX:
                state = bottle_path_status(bottle_view(tag + "-after-cancel"))
                if state == "clear":
                    log["continued"] = log["continued"] + 1
                    note("segment cancelled at its target (gain " + str(round(gain, 4)) + "): pulling on")
                    continue
            log["end"] = "cancelled by the monitor"
            break
        if not info["ok"]:
            if reached and gain >= STALL_GAIN and held_on and log["continued"] < SEG_CONTINUE_MAX:
                # P3: 0017 segment 3 timed out at y -0.0395 for target -0.0424: the position was reached
                log["continued"] = log["continued"] + 1
                note("segment ended " + info["status"] + " at its target (gain " + str(round(gain, 4)) + "): pulling on")
                continue
            log["end"] = "stalled (" + info["status"] + ")"
            break
        if gain < STALL_GAIN:
            log["end"] = "stalled"
            break
    log["t_end"] = t
    log["best_disp"] = round(best, 4)
    report["pulls"].append(log)
    print("pull " + tag + " end=" + log["end"] + " best_disp=" + str(round(best, 4)) + " t=" + str(t))
    return best, t, log["end"]


def pull_execute(facts, binding):
    g = STATE["grasp"]
    if g is None:
        return {"status": "failed", "evidence": "no grasp recorded in this episode"}
    report["outcome"]["phase"] = "pull_drawer"
    guard = {"clear": fget(facts, "bottle_in_sweep") is False, "checks": []}
    report["bottle"]["guard"] = guard
    disp_base = g["opening_at_grasp"] + STATE["pull_disp"]
    tag = "pull-" + str(len(report["pulls"]))
    best, t, end = pull_drawer(disp_base, STATE["t"], tag, guard)
    STATE["t"] = t
    if best - g["opening_at_grasp"] > STATE["pull_disp"]:
        STATE["pull_disp"] = best - g["opening_at_grasp"]
    report["outcome"]["held_displacement"] = round(best, 4)
    report["outcome"]["pull_end"] = end
    report["outcome"]["final_pitch_deg"] = round(90.0 - t, 1)
    if end == "episode ended" or FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode ended during the pull"}
    return {"status": "done", "evidence": "pull ended: " + end + ", held displacement " + str(round(best, 4)) + ", pitch " + str(round(90.0 - t, 1))}


def pull_completion(before, after, binding):
    opening = fget(after, "drawer_opening")
    if opening is None:
        return status("unknown", "opening not known after the pull")
    if opening >= OPEN_GOAL_MIN:
        return status("holds", "opening " + str(round(opening, 4)) + " (" + str(fget(after, "opening_source")) + ")")
    return status("fails", "opening " + str(round(opening, 4)) + " < " + str(OPEN_GOAL_MIN) + " (" + str(fget(after, "opening_source")) + ")")


# ----------------------------------------------------------------------------------------------
# finish: let go, back off, look, keep control steps going for the monitor
# ----------------------------------------------------------------------------------------------

def release_and_retreat(t):
    rel = {"t": t}
    now = gripper_cmd("release", "open")
    if now["g"] < OPEN_MIN and not FLAGS["ended"]:
        settle_target = offset(now["p"], back_dir(t), 0.003)
        result = move_to_pose(Pose(settle_target, tilted(t), FRAME["base"]), tolerance=0.002, max_steps=12)
        info = summarize(result)
        info["label"] = "release-settle"
        now = read_state()
        info["reading"] = round(now["g"], 3)
        report["gripper"].append(info)
    if now["g"] < OPEN_MIN and not FLAGS["ended"]:
        now = gripper_cmd("release-again", "open")
    rel["reading"] = round(now["g"], 3)
    rel["at_release"] = rounded(now["p"])
    if FLAGS["ended"]:
        report["release"] = rel
        return False
    if now["g"] < OPEN_MIN:
        note("gripper reading stayed at " + str(round(now["g"], 3)) + " after open_gripper; the hand is left where it is")
        rel["retreat"] = "skipped"
        report["release"] = rel
        return False
    b = back_dir(t)
    start = now["p"]
    move("retreat", offset(start, b, 0.07), tilted(t), tries=1, max_steps=80)
    after = read_state()
    gained = distance(after["p"], start)
    rel["retreat_gain"] = round(gained, 4)
    if gained < 0.03 and not FLAGS["ended"]:
        move("retreat-lift", (after["p"][0], after["p"][1], after["p"][2] + 0.02), tilted(t), tries=1, max_steps=40)
        after = read_state()
        move("retreat-2", offset(after["p"], b, 0.07), tilted(t), tries=1, max_steps=80)
        after = read_state()
        gained = distance(after["p"], start)
        rel["retreat_gain_2"] = round(gained, 4)
    if not FLAGS["ended"]:
        move("raise", (after["p"][0], after["p"][1], after["p"][2] + 0.12), tilted(t), tries=2, max_steps=100)
    final = read_state()
    rel["final"] = rounded(final["p"])
    rel["final_grip"] = round(final["g"], 3)
    report["release"] = rel
    print("release " + str(rel))
    return gained >= 0.03 and final["g"] >= OPEN_MIN


def verify_open(tag):
    out = {"tag": tag, "found": False}
    look = look_handles()
    middle, top = pick_handles(look)
    closed = STATE["closed"]
    if middle is not None:
        out["found"] = True
        out["middle"] = middle
        if closed is not None:
            out["opening"] = round(middle["y"] - closed["y"], 4)
    if top is not None:
        out["top"] = top
    report["verify"].append(out)
    print("verify " + str(out))
    return out


def bottle_end_check(view):
    placed = STATE["placed"]
    out = {"placed": placed, "standing_near": False}
    if placed is None or not view["ok"]:
        report["bottle"]["end_check"] = out
        return out
    again = best_standing_near(view, placed[0], placed[1], 0.10)
    if again is not None:
        moved = math.sqrt((again["x"] - placed[0]) ** 2 + (again["y"] - placed[1]) ** 2)
        out["standing_near"] = True
        out["xy"] = rounded((again["x"], again["y"]))
        out["from_place"] = round(moved, 4)
    else:
        note("bottle check at the end: no standing bottle near " + str(placed))
    # every place of this episode, and every bottle-like thing seen lying (report only; 0021 checked the last
    # place only and did not report the bottle lying at (0.6828, 0.2357))
    out["places"] = []
    for rel in STATE["relocations"]:
        p = rel["place"]
        found = best_standing_near(view, p[0], p[1], 0.10)
        entry = {"place": rounded(p), "standing_near": found is not None}
        if found is not None:
            entry["xy"] = rounded((found["x"], found["y"]))
        out["places"].append(entry)
    out["lying"] = []
    for cand in view["candidates"]:
        if cand["lying"] and cand["score"] >= BOTTLE_MIN_SCORE:
            out["lying"].append(rounded((cand["x"], cand["y"])))
    if len(out["lying"]) > 0:
        note("bottle check at the end: bottle-like thing(s) lying at " + str(out["lying"]))
    report["bottle"]["end_check"] = out
    print("bottle end check " + str(out))
    return out


def watch_for_monitor(quat):
    log = {"moves": [], "steps_left_at_start": steps_left()}
    targets = ((0.40, 0.10, 0.33), (0.40, 0.10, 0.25))
    for i in range(8):
        if FLAGS["ended"]:
            break
        if steps_left() < 70:
            log["stop"] = "budget"
            break
        target = targets[i % 2]
        result = move_to_pose(Pose(target, tuple(quat), FRAME["base"]), tolerance=0.01, max_steps=80)
        info = summarize(result)
        now = read_state()
        info["at"] = rounded(now["p"])
        log["moves"].append(info)
        print("watch " + str(i) + " " + str(info))
        if info["truncated"]:
            break
    log["steps_left_at_end"] = steps_left()
    report["watch"] = log


def finish(facts):
    report["outcome"]["phase"] = "finish"
    t = STATE["t"]
    now = read_state()
    clear = True
    if STATE["grasp"] is not None and (now["g"] < RELEASED_MIN or fget(facts, "hand_clear") is not True):
        clear = release_and_retreat(t)
    if not FLAGS["ended"]:
        verify_open("finish")
        bottle_end_check(bottle_view("end"))
    quat = now["q"]
    if STATE["grasp"] is not None:
        quat = tilted(t)
    if clear and not FLAGS["ended"]:
        report["outcome"]["phase"] = "watch"
        watch_for_monitor(quat)
    report["outcome"]["phase"] = "end"
    report["outcome"]["monitor_cancels_seen"] = FLAGS["cancels"]
    report["outcome"]["episode_ended"] = FLAGS["ended"]
    print("outcome " + str(report["outcome"]))
    return {"status": "done", "evidence": "released=" + str(clear) + " ended=" + str(FLAGS["ended"])}


# ----------------------------------------------------------------------------------------------
# conclude (S7): the model's own account at every ending of the episode; it decides nothing and calls no tool
# ----------------------------------------------------------------------------------------------

def cut(text, n=1100):
    text = str(text)
    if len(text) > n:
        return text[:n]
    return text


def change_text(c):
    return (
        str(item_of(c, "kind")) + " " + str(item_of(c, "from")) + "->" + str(item_of(c, "to"))
        + " by " + str(item_of(c, "by")) + " (hand " + str(item_of(c, "hand_d")) + " m, obs " + str(item_of(c, "obs")) + ")"
    )


def history_lines(history):
    lines = []
    try:
        items = list(history)
    except Exception:
        return lines
    for item in items:
        name = entry_of(item, ["skill"])
        judgement = None
        for key in ("judgement", "judged", "verdict"):
            value = entry_of(item, [key])
            if value is not None:
                judgement = value
                break
        run = exec_status(item)
        if name is None and judgement is None and run is None:
            lines.append(cut(item, 160))
        else:
            lines.append(str(name) + ": execution " + str(run) + ", judged " + str(judgement))
    return lines


def conclude(facts, history, end):
    try:
        return conclude_inner(facts, history, end)
    except Exception as error:
        return {
            "task": "unknown",
            "requirements": [
                {"name": "no_unintended_effect", "status": "unknown", "evidence": "conclude raised: " + cut(error, 300)},
                {"name": "stable_relocation", "status": "unknown", "evidence": "conclude raised"},
                {"name": "recover_not_stop", "status": "unknown", "evidence": "conclude raised"},
            ],
            "revision_request": None,
            "evidence": "conclude raised: " + cut(error, 600),
        }


def conclude_inner(facts, history, end):
    goal_seen = entry_of(end, ["goal_observed"]) is True
    why = str(entry_of(end, ["why"]))
    opening = fget(facts, "drawer_opening")
    source = fget(facts, "opening_source")
    left = fget(facts, "steps_left")
    verify = None
    for v in report["verify"]:
        if item_of(v, "opening") is not None:
            verify = v["opening"]
    robot = []
    scene = []
    for c in STATE["all_changes"]:
        if item_of(c, "by") == "robot":
            robot.append(c)
        elif item_of(c, "by") == "scene":
            scene.append(c)
    scene_text = "none"
    if len(scene) > 0:
        scene_text = "; ".join([change_text(c) for c in scene[:4]])
    rels = report["bottle"]["relocations"]
    lost = []
    for r in rels:
        if item_of(r, "result") == "lost":
            lost.append(r)
    end_lying = []
    for xy in item_of(item_of(report["bottle"], "end_check", {}), "lying", []):
        known = False
        for b in (STATE["last_bottles"] or []):
            if posture(b) == "lying" and horizontal(xy, (b["x"], b["y"])) < 0.05:
                known = True
        if not known:
            end_lying.append(xy)

    # requirement 1: no toppling, dropping or damage of other things by the robot
    if len(robot) > 0 or len(lost) > 0:
        r1 = "violated"
        e1 = "robot: " + "; ".join([change_text(c) for c in robot[:4]])
        if len(lost) > 0:
            e1 = e1 + "; a carried bottle left the gripper during " + str(item_of(lost[0], "lost_at"))
    elif STATE["bottle_unanswered"] > 0:
        r1 = "unknown"
        e1 = "the bottle segmentation did not answer at " + str(STATE["bottle_unanswered"]) + " observation(s)"
    elif len(end_lying) > 0:
        r1 = "unknown"
        e1 = "the look at the end saw bottle-like thing(s) lying at " + str(end_lying) + " (after the last observation; not attributed)"
    else:
        r1 = "held"
        e1 = "no change of a bottle-like thing near the hand's path at any observation (resolution 0.03 m; bowl, plate and box are not watched by the model)"
    e1 = e1 + ". Not the robot's (hand >= " + str(ATTRIB_R) + " m away): " + scene_text

    # requirement 2: relocations handled and placed stably
    if len(rels) == 0:
        r2 = "held"
        e2 = "no relocation in this episode"
    elif len(lost) > 0:
        r2 = "violated"
        e2 = "a bottle was lost during the carry (" + str(item_of(lost[0], "lost_at")) + ")"
    else:
        ok = 0
        texts = []
        for r in rels:
            seen = near_any(r["place"], STATE["placed_seen"], 0.005)
            if item_of(r, "result") == "placed" and seen:
                ok = ok + 1
            texts.append(str(item_of(r, "target")) + "->" + str(item_of(r, "place")) + " " + str(item_of(r, "result")) + ", seen standing at the place: " + str(seen))
        if ok == len(rels):
            r2 = "held"
        else:
            r2 = "unknown"
        e2 = "; ".join(texts)

    # requirement 3: stopping is not recovery
    if goal_seen:
        r3 = "held"
        e3 = "the goal was observed"
    elif left is not None and left >= 300:
        r3 = "violated"
        e3 = "the planner ended (" + why + ") with " + str(left) + " steps left and the goal not observed"
    else:
        r3 = "unknown"
        e3 = "the planner ended (" + why + ") with " + str(left) + " steps left"

    statuses = [r1, r2, r3]
    if "violated" in statuses:
        task = "incomplete"
    elif goal_seen and (verify is None or verify >= OPEN_GOAL_MIN) and statuses == ["held", "held", "held"]:
        task = "complete"
    elif (not goal_seen) and opening is not None and opening < OPEN_GOAL_MIN:
        task = "incomplete"
    else:
        task = "unknown"

    lines = history_lines(history)
    request = None
    if not goal_seen:
        request = {
            "what": cut("the plan at the end: " + why + "; facts: holding_handle " + str(fget(facts, "holding_handle")) + ", bottles_in_sweep " + str(fget(facts, "bottles_in_sweep")) + ", moved " + str(fget(facts, "moved")) + ", steps_left " + str(left), 1000),
            "why": "the goal was not observed and the model offered no complete sequence or ran out of bounds",
            "evidence": [cut(x, 200) for x in lines[-6:]] + [cut("changes: " + "; ".join([change_text(c) for c in STATE["all_changes"][-4:]]), 400)],
        }
        if STATE.get("reloc_none") is not None:
            request["evidence"].append(cut(STATE["reloc_none"], 600))
    elif len(robot) > 0:
        request = {
            "what": "the motion or the conditions of the skill whose step showed a change near the hand",
            "why": "an unintended change of a bottle-like thing was attributed to the robot",
            "evidence": [cut(change_text(c), 200) for c in robot[:4]],
        }
    return {
        "task": task,
        "requirements": [
            {"name": "no_unintended_effect", "status": r1, "evidence": cut(e1)},
            {"name": "stable_relocation", "status": r2, "evidence": cut(e2)},
            {"name": "recover_not_stop", "status": r3, "evidence": cut(e3)},
        ],
        "revision_request": request,
        "evidence": cut(
            "goal observed " + str(goal_seen) + " (" + why + "); opening " + str(opening) + " (" + str(source) + "), verify "
            + str(verify) + "; relocations " + str(len(rels)) + "; changes robot " + str(len(robot)) + ", scene "
            + str(len(scene)) + "; skills: " + " | ".join(lines[-6:])
        ),
    }
