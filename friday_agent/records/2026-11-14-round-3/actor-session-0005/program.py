import math

# Program for the episode after 0008 of "Open the middle layer of the drawer".
#
# It is the program of episodes 0005-0008, changed only where changes.md says:
#   - the grasp plan follows the segmented middle handle when it differs from the episode-0001 numbers
#     by more than 1 cm (it was 2 cm). In episodes 0007 and 0008 the handle was 1.7 / 1.5 cm toward -y,
#     the plan was not shifted, the approach ended at the same EE point (0.3997, -0.1549, 0.1061) as in
#     0005/0006, and so the fingers closed 1.7 / 1.5 cm shallower on the bar; in 0007 the bar slid out of
#     the fingertips at the drawer's stop (grip reading 0.25 -> 0.01, steps 1330-1345);
#   - after a lost bar the program re-grasps only when the drawer has been pulled less than 0.13 m (it was
#     0.15). In episode 0007 the bar was lost at 0.1436 of held travel with the drawer already at its
#     stop, and the re-grasp pushed the drawer 8.7 mm back (monitor handle median y -0.0107 at step 1420,
#     -0.0194 at step 1440) and did not hold (reading 0.794);
#   - verify_open also reports the opening from the handle as this episode first saw it (report only).
# Everything else (bottle relocation, return to the start joints, grasp, 8 cm level pull, 30 degree
# pitch, 3 cm pitched segments, release, retreat, raise, watch moves for the monitor) is unchanged.
#
# This program:
#   1. localizes the handles and the wine bottle;
#   2. if the bottle stands in the space that the drawer and the pulling hand sweep, picks it up from
#      above by its neck (hand turned 90 degrees about the vertical) and places it upright on free table
#      in front of the stove, then looks where it is;
#   3. returns the arm to its start configuration and repeats the grasp and pull of the middle handle
#      (8 cm level, pitch 30 degrees tips-down, 3 cm segments); it ends the pull at the first segment
#      that does not reach its target or that the monitor cancels (the monitor cancels a stalled pull
#      and a bar that slips out of the fingers);
#   4. opens the gripper, backs off, raises, and keeps sending control steps with the hand away from the
#      drawer and the bottle so that the monitor can judge the scene and declare the task done.
# No set_gripper call is made.

report = {
    "task": "unknown",
    "budget": {},
    "start": {},
    "handle": {"candidates": []},
    "bottle": {"seen": [], "plan": {}, "relocation": {}, "guard": {}},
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

# Middle-handle numbers of episode 0001 (identical in the segmentation of episodes 0003-0006).
EP1_HANDLE = {"x10": 0.37492, "x30": 0.395, "x50": 0.425, "y50": -0.15154, "z50": 0.11004}
# the middle handle as this episode's start segmentation saw it (filled by localize_handle)
HANDLE_SEEN = {"y50": None}
# shift the grasp plan when the seen handle differs from EP1_HANDLE by more than this (and less than
# 0.10). Episodes 0007/0008: 1.73 / 1.55 cm in y, not shifted at 0.02, shallow grasp, bar lost at the
# stop in 0007.
PLAN_SHIFT_MIN = 0.01
# re-grasp after a lost bar only below this held displacement. Episode 0007: lost at 0.1436 with the
# drawer at its stop; the re-grasp pushed it back 8.7 mm.
REGRASP_MAX_DISP = 0.13
DOWN = (0.0, 1.0, 0.0, 0.0)
HOLD_MIN = 0.04
HOLD_MAX = 0.65
OPEN_MIN = 0.5
TILT_Y = 0.06
TILT_Z = 0.30
LEVEL_T = 90.0
# tilted(75) is 15 degrees tips-down from level, tilted(60) is 30 degrees tips-down
PITCH_PATH = (75.0, 60.0)
PITCH_AT = 0.07
PULL_TOTAL = 0.24
STALL_GAIN = 0.01

# The wine bottle. Centre and top from the start frame of episodes 0002-0004 (agentview: centre
# (0.476, -0.060), about 0.04 m across, top 0.150-0.155 m; segmented at (0.4696, -0.0613) in episode 0004).
BOTTLE_FALLBACK = {"x": 0.476, "y": -0.060, "top": 0.152}
BOTTLE_AGREE = 0.03
# the cloud of the visible half of the bottle lies about 0.012 m toward the camera (+x) of its axis
BOTTLE_VIEW_BIAS_X = 0.012
BOTTLE_MIN_SCORE = 0.30
BOTTLE_GRIP_BELOW_TOP = 0.030
BOTTLE_CARRY_LIFT = 0.14
BOTTLE_HELD_MAX = 0.75
# free table in front (+x) of the stove and to the +y side of the cream-cheese box (episode 0004: placed
# at (0.61, 0.25), seen standing there from step 520 to step 1720)
BOTTLE_PLACES = ((0.61, 0.25), (0.58, 0.27))
PLACE_TOL = 0.05
# set-down height relative to the EE height measured when the gripper closed on the standing bottle.
# Episode 0004: target +0.004 stopped at +0.0106 (controller_failed, 11 steps) and the gripper opened at
# +0.0089; every downward move of that episode stopped 3-7 mm short of its target. Episodes 0005-0008
# with -0.004: place_dz +0.0027, release_dz +0.0016/+0.0017.
BOTTLE_PLACE_DZ = -0.004
BOTTLE_PLACE_RETRY_ABOVE = 0.010
BOTTLE_PLACE2_DZ = -0.006
# the placed bottle counts as moved when its segmented centre is this far from where it was seen after the
# relocation (segmentation of the standing bottle repeated to 0.5 mm in episode 0004)
BOTTLE_MOVED = 0.03
BOTTLE_SAFE_PULL = 0.075
# volume swept by the drawer (front at x <= ~0.50, face from y -0.175 to about -0.01 when open) and by the
# hand that pulls it (body up to about 0.13 m behind the gripper point)
SWEEP = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.15}
DRAWER_PATH = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.06}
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
    # rotation about the base x axis by -angle, applied to the pointing-down orientation
    # (the same function as in episodes 0002-0008, so that the same quaternions are commanded):
    # 90 gives the gripper axis along -y with the finger axis vertical (level);
    # smaller values point the fingertips down: the gripper axis is (0, -sin t, -cos t)
    half = angle_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), -math.sin(half), 0.0, 0.0), DOWN))


def yawed_down(yaw_deg):
    # pointing down, turned about the base z axis; DOWN has its fingers opening along y,
    # a 90 degree turn makes them open along x
    half = yaw_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), 0.0, 0.0, math.sin(half)), DOWN))


FORWARD = tilted(90.0)
GRASP_Q = {"q": yawed_down(90.0), "yaw": 90.0}


def back_dir(t):
    # unit vector from the fingertips back along the gripper axis, for orientation tilted(t)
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
    joints = None
    try:
        joints = state.joint_positions["primary"]
    except Exception:
        joints = None
    return {
        "p": [float(v) for v in pose.position],
        "q": [float(v) for v in pose.quaternion_wxyz],
        "g": grip,
        "j": joints,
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
        result = move_to_pose(
            Pose(target, orientation, FRAME["base"]),
            tolerance=tolerance,
            max_steps=max_steps,
        )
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
            # a monitor cancel (bottle seen lying or displaced, or a declaration that was withdrawn) is asked
            # once; try the move again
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
    # kind is "open" or "close"; set_gripper is unsupported in this embodiment (episode 0002)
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
    # the same 3 mm lift episodes 0002-0008 made before their first big motion (5 steps there)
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


def plausible_handle(stats):
    return (
        stats["x50"] > 0.25 and stats["x50"] < 0.65
        and stats["y50"] > -0.40 and stats["y50"] < 0.0
        and stats["z50"] > -0.02 and stats["z50"] < 0.30
    )


def z_of(item):
    return item["stats"]["z50"]


def localize_handle():
    # same filter as episodes 0001-0008; returns the middle handle's cloud numbers or None
    found = segment_list("agentview", "gray horizontal drawer handle")
    kept = []
    for candidate in found["items"]:
        box = candidate["box"]
        width = box[2] - box[0]
        height = box[3] - box[1]
        cu = (box[0] + box[2]) / 2.0
        cv = (box[1] + box[3]) / 2.0
        entry = {"index": candidate["index"], "box": rounded(box, 1), "score": round(candidate["score"], 3)}
        if width < 60.0 and height > 20.0 and cu > 200.0 and cu < 380.0 and cv > 100.0 and cv < 300.0:
            stats = cloud_stats(candidate["seg"], "agentview")
            if stats is not None:
                entry["stats"] = rounded_stats(stats)
                if plausible_handle(stats):
                    kept.append({"index": candidate["index"], "score": candidate["score"], "stats": stats})
                    entry["kept"] = True
        report["handle"]["candidates"].append(entry)
    ordered = sorted(kept, key=z_of)
    distinct = []
    for item in ordered:
        if len(distinct) > 0 and abs(item["stats"]["z50"] - distinct[-1]["stats"]["z50"]) < 0.03:
            if item["score"] > distinct[-1]["score"]:
                distinct[-1] = item
        else:
            distinct.append(item)
    report["handle"]["distinct_heights"] = [round(item["stats"]["z50"], 4) for item in distinct]
    if len(distinct) != 3:
        report["handle"]["chosen"] = "none (" + str(len(distinct)) + " distinct heights)"
        print("handle: no middle-of-three; distinct heights " + str(report["handle"]["distinct_heights"]))
        return None
    s = distinct[1]["stats"]
    seen = {"x10": s["x10"], "x50": s["x50"], "y50": s["y50"], "z50": s["z50"], "n": s["n"], "index": distinct[1]["index"]}
    HANDLE_SEEN["y50"] = float(s["y50"])
    report["handle"]["chosen"] = rounded_stats(seen)
    print("handle seen " + str(report["handle"]["chosen"]))
    return seen


def make_plan(seen):
    # The grasp of episodes 0002-0006 held: target (0.39992, -0.16154, 0.10604), computed from the
    # episode-0001 numbers exactly as here. A segmentation that disagrees by more than PLAN_SHIFT_MIN
    # (1 cm; and less than 10 cm) shifts the whole plan; otherwise the proven numbers are kept.
    shift = (0.0, 0.0, 0.0)
    if seen is not None:
        d = (seen["x10"] - EP1_HANDLE["x10"], seen["y50"] - EP1_HANDLE["y50"], seen["z50"] - EP1_HANDLE["z50"])
        report["handle"]["delta_to_ep1"] = rounded(d)
        big = max(abs(d[0]), abs(d[1]), abs(d[2]))
        if big > PLAN_SHIFT_MIN and big < 0.10:
            shift = d
            note("handle differs from episode 0001 by " + str(rounded(d)) + ": plan shifted")
    gx = EP1_HANDLE["x10"] + 0.025 + shift[0]
    gy = EP1_HANDLE["y50"] - 0.010 + shift[1]
    gz = EP1_HANDLE["z50"] - 0.004 + shift[2]
    plan = {"x": gx, "y": gy, "z": gz}
    report["plan"] = {
        "grasp": rounded((gx, gy, gz)),
        "pregrasp": rounded((gx, gy + 0.11, gz)),
        "tilt_point": rounded((gx, TILT_Y, TILT_Z)),
        "forward_quat": rounded(FORWARD),
        "pitched_quat": rounded(tilted(PITCH_PATH[-1])),
        "pitch_at": PITCH_AT,
        "shift": rounded(shift),
        "shift_min": PLAN_SHIFT_MIN,
    }
    print("plan " + str(report["plan"]))
    return plan


# ----------------------------------------------------------------------------------------------
# the wine bottle
# ----------------------------------------------------------------------------------------------

def bottle_view(tag):
    # one agentview segmentation of "wine bottle"; every candidate gets its cloud numbers and a posture
    view = {"tag": tag, "ok": False, "candidates": []}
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
        plausible = (
            stats["x50"] > 0.30 and stats["x50"] < 0.85
            and stats["y50"] > -0.35 and stats["y50"] < 0.45
            and stats["z50"] > -0.03 and stats["z50"] < 0.30
        )
        if not plausible:
            entry["skip"] = "outside the table region"
            summary["candidates"].append(entry)
            continue
        span = stats["z90"] - stats["z10"]
        spread_x = stats["x90"] - stats["x10"]
        spread_y = stats["y90"] - stats["y10"]
        # a standing bottle is about 0.04 m across and 0.15 m tall; lying, about 0.04 m high and
        # 0.15 m long. The spreads keep the cabinet face and the bowl out.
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
    # "in_path": a bottle-like candidate (standing or lying) inside the drawer's path;
    # "clear": none inside and a standing bottle seen outside; "unknown": anything else
    if not view["ok"]:
        return "unknown"
    inside_count = 0
    outside_count = 0
    for cand in view["candidates"]:
        if not bottle_like(cand):
            continue
        if inside(DRAWER_PATH, cand["x"], cand["y"]):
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


def bottle_plan():
    view = bottle_view("start")
    fb = BOTTLE_FALLBACK
    plan = {"x": fb["x"], "y": fb["y"], "top": fb["top"], "source": "records", "standing": "unknown", "seg_ok": view["ok"]}
    agree = best_standing_near(view, fb["x"], fb["y"], BOTTLE_AGREE)
    if agree is not None:
        plan["x"] = agree["x"]
        plan["y"] = agree["y"]
        plan["standing"] = "yes"
        plan["source"] = "segmentation, within 3 cm of the records"
    else:
        other = None
        for cand in view["candidates"]:
            if cand["standing"] and cand["score"] >= BOTTLE_MIN_SCORE and inside(SWEEP, cand["x"], cand["y"]):
                if other is None or cand["score"] > other["score"]:
                    other = cand
        if other is not None:
            plan["x"] = other["x"]
            plan["y"] = other["y"]
            # top of a standing bottle about 0.03 m above the 90th percentile of its cloud
            plan["top"] = min(max(other["z90"] + 0.03, 0.12), 0.18)
            plan["standing"] = "yes"
            plan["source"] = "segmentation, away from the records"
        else:
            for cand in view["candidates"]:
                if cand["lying"] and cand["score"] >= BOTTLE_MIN_SCORE and abs(cand["x"] - fb["x"]) < 0.08 and abs(cand["y"] - fb["y"]) < 0.10:
                    plan["standing"] = "no"
            if view["ok"]:
                plan["source"] = "records (segmentation saw no standing bottle in the swept volume)"
    plan["in_sweep"] = inside(SWEEP, plan["x"], plan["y"])
    report["bottle"]["plan"] = {
        "xy": rounded((plan["x"], plan["y"])),
        "top": round(plan["top"], 4),
        "source": plan["source"],
        "standing": plan["standing"],
        "in_sweep": plan["in_sweep"],
        "seg_ok": plan["seg_ok"],
    }
    print("bottle plan " + str(report["bottle"]["plan"]))
    return plan


def joint_margin(joints):
    margin = 10.0
    for i in range(7):
        v = float(joints[i])
        margin = min(margin, v - JOINT_LO[i], JOINT_HI[i] - v)
    return margin


def ik_joints(position, quat, seed):
    result = None
    if seed is not None:
        try:
            result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]), seed)
        except Exception:
            result = None
    if result is None:
        try:
            result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]))
        except Exception as error:
            note("solve_ik failed: " + str(error))
            return None
    try:
        if not bool(result.ok):
            return None
        return [float(v) for v in result.joint_positions]
    except Exception:
        return None


def choose_grasp_yaw(bx, by, z_grip):
    # the hand's long side (finger travel, about 0.2 m) must lie along x at the bottle: along y it would
    # reach the top handle. Of the two turns (+90, -90) take the one whose joint solutions at the bottle
    # and at the place stay furthest from the joint limits; also pick a reachable place.
    log = {"options": []}
    best = None
    seed = read_state()["j"]
    for place in BOTTLE_PLACES:
        for yaw in (90.0, -90.0):
            q = yawed_down(yaw)
            j1 = ik_joints((bx, by, z_grip), q, seed)
            j2 = None
            if j1 is not None:
                j2 = ik_joints((place[0], place[1], z_grip + 0.004), q, j1)
            margin = None
            if j1 is not None and j2 is not None:
                margin = round(min(joint_margin(j1), joint_margin(j2)), 3)
            log["options"].append({"place": rounded(place), "yaw": yaw, "margin": margin})
            if margin is not None and margin > 0.15:
                if best is None or margin > best["margin"] + 0.05:
                    best = {"place": place, "yaw": yaw, "q": q, "margin": margin}
        if best is not None:
            break
    if best is None:
        best = {"place": BOTTLE_PLACES[0], "yaw": 90.0, "q": yawed_down(90.0), "margin": None}
        note("no IK answer for the bottle grasp/place; using yaw +90 and the first place")
    log["chosen"] = {"place": rounded(best["place"]), "yaw": best["yaw"], "margin": best["margin"]}
    report["bottle"]["yaw_choice"] = log
    print("bottle yaw choice " + str(log))
    return best


def carry_path(bx, by, place):
    px = place[0]
    py = place[1]
    points = []
    for fraction in (1.0 / 3.0, 2.0 / 3.0, 1.0):
        points.append((bx + fraction * (px - bx), by + fraction * (py - by)))
    return points


def relocate_bottle(plan):
    rec = {
        "target": rounded((plan["x"], plan["y"])),
        "top": round(plan["top"], 4),
        "steps_left": steps_left(),
        "result": "aborted",
        "proprio_ok": False,
        "tries": [],
    }
    report["bottle"]["relocation"] = rec
    bx = plan["x"]
    by = plan["y"]
    top = plan["top"]
    choice = choose_grasp_yaw(bx, by, top - BOTTLE_GRIP_BELOW_TOP)
    gq = choice["q"]
    place = choice["place"]
    GRASP_Q["q"] = gq
    GRASP_Q["yaw"] = choice["yaw"]
    rec["place"] = rounded(place)
    rec["yaw"] = choice["yaw"]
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
        # held: lift to the carry height and carry over the free table to the place
        rec["z_grip_measured"] = round(z_meas, 4)
        zc = z_meas + BOTTLE_CARRY_LIFT
        legs = [("bottle-lift2", (bx, by, zc))]
        index = 1
        for point in carry_path(bx, by, place):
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
        # set down: aim 4 mm below the grasp height (episode 0004 stopped 3-7 mm short of downward targets)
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


def return_to_start(start):
    # back to the start pose and then to the start joints, so that the proven drawer sequence
    # (episodes 0002-0008) starts from the same configuration
    move("home-via", (0.50, 0.10, 0.30), GRASP_Q["q"], tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
    move("home-high", (start["p"][0], start["p"][1], 0.28), tuple(start["q"]), tries=3, max_steps=250, pos_tol=0.012, ang_tol=5.0)
    move("home", tuple(start["p"]), tuple(start["q"]), tries=2, max_steps=150, pos_tol=0.008, ang_tol=4.0)
    if start["j"] is None or FLAGS["ended"]:
        return
    info = {"label": "home-joints"}
    try:
        result = move_to_joints(start["j"], tolerance=0.01, max_steps=150)
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
        note("move_to_joints failed: " + str(error))
    now = read_state()
    info["at"] = rounded(now["p"])
    info["ang_err_deg"] = round(quat_angle_deg(now["q"], start["q"]), 2)
    try:
        info["joint_err"] = round(max(abs(float(now["j"][i]) - float(start["j"][i])) for i in range(7)), 4)
    except Exception:
        pass
    report["moves"].append(info)
    print("home-joints " + str(info))


# ----------------------------------------------------------------------------------------------
# the drawer (as in episodes 0003-0008)
# ----------------------------------------------------------------------------------------------

def grasp_first(plan):
    gx = plan["x"]
    gy = plan["y"]
    gz = plan["z"]
    # turn the gripper in free space, as in episodes 0002-0008
    move("lift", (gx, TILT_Y, TILT_Z), DOWN, tries=3, max_steps=200)
    for angle in (30.0, 60.0, 90.0):
        move("tilt-" + str(int(angle)), (gx, TILT_Y, TILT_Z), tilted(angle), tries=4, max_steps=250, pos_tol=0.015, ang_tol=4.0)
    if FLAGS["ended"]:
        return False
    report["outcome"]["phase"] = "descend"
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
        report["outcome"]["phase"] = "approach-" + str(attempt_index)
        if attempt_index > 0:
            gripper_cmd("reopen-" + str(attempt_index), "open")
            now = read_state()
            safe_y = max(now["p"][1], ty + 0.10)
            move("backoff-" + str(attempt_index), (now["p"][0], safe_y, now["p"][2]), FORWARD, tries=2, max_steps=120)
            move("pregrasp-" + str(attempt_index), (tx, ty + 0.10, tz), FORWARD, tries=3, max_steps=200, pos_tol=0.008)
        for depth in (0.065, 0.03, 0.0):
            move(
                "approach-" + str(attempt_index) + "-" + str(int(round(depth * 1000))),
                (tx, ty + depth, tz),
                FORWARD,
                tries=2,
                max_steps=100,
                pos_tol=0.008,
            )
        now = read_state()
        record["at_contact"] = rounded(now["p"])
        record["contact_y_err"] = round(now["p"][1] - ty, 4)
        if HANDLE_SEEN["y50"] is not None:
            # EE at contact minus the handle as the start segmentation saw it: -0.0034 in episodes 0005/0006
            # (grasp held to the stop), +0.0121 / +0.0139 in 0008 / 0007 (shallow; 0007 lost the bar)
            record["contact_minus_seen_y"] = round(now["p"][1] - HANDLE_SEEN["y50"], 4)
        if FLAGS["ended"]:
            return False
        report["outcome"]["phase"] = "grip-" + str(attempt_index)
        now = gripper_cmd("grip-" + str(attempt_index), "close")
        held = now["g"] > HOLD_MIN and now["g"] < HOLD_MAX
        record["reading"] = round(now["g"], 3)
        record["held"] = held
        print("grasp " + str(attempt_index) + " reading=" + str(round(now["g"], 3)) + " held=" + str(held))
        if held:
            return True
    return False


def pitch_hand(o, log):
    # turn the held hand tips-down about the grasp point, in steps of 15 degrees;
    # the position target keeps the bar where it is (x and z of the grasp, current y)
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
    # pull along +y from the measured grasp pose; returns (best held displacement, orientation, end)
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
            status = bottle_path_status(view)
            guard["checks"].append({"tag": tag + "-guard", "disp": round(disp, 4), "status": status})
            if status == "clear":
                guard["clear"] = True
                guard["why"] = "bottle seen outside the drawer path at " + str(round(disp, 3)) + " m"
            else:
                log["end"] = "bottle_guard (" + status + ")"
                note("pull stopped at " + str(round(disp, 3)) + " m: bottle " + status + " for the drawer path")
                break
        if (not pitch_done) and disp >= PITCH_AT:
            pitch_done = True
            new_t, lost = pitch_hand(o, log)
            t = new_t
            now = read_state()
            if lost:
                log["end"] = "lost"
                break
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
        target = (o[0], ty, o[2])
        result = move_to_pose(Pose(target, tilted(t), FRAME["base"]), tolerance=0.01, max_steps=45)
        info = summarize(result)
        now = read_state()
        gain = now["p"][1] - last_y
        info["t"] = t
        info["target_y"] = round(ty, 4)
        info["y"] = round(now["p"][1], 4)
        info["z"] = round(now["p"][2], 4)
        info["gain"] = round(gain, 4)
        info["grip"] = round(now["g"], 3)
        info["ang_err_deg"] = round(quat_angle_deg(now["q"], tilted(t)), 2)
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
        if info["cancelled"]:
            # the monitor cancels a pull that has stopped moving (episodes 0005/0006/0008: step 1360), a bar
            # that slips out of the fingers, or a pull that would push the bottle; do not push again
            log["end"] = "cancelled by the monitor"
            break
        if not info["ok"]:
            # a segment that does not reach its target means the drawer stopped (episode 0003, call 56:
            # +1.6 mm in 121 steps after call 53 stalled); do not push again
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


def regrasp(plan, disp, t_now, index):
    tag = "regrasp-" + str(index)
    gripper_cmd(tag + "-open", "open")
    now = read_state()
    move(tag + "-backoff", offset(now["p"], back_dir(t_now), 0.08), tilted(t_now), tries=2, max_steps=80)
    t = LEVEL_T
    if disp >= 0.06:
        t = PITCH_PATH[-1]
    target = (plan["x"], plan["y"] + disp, plan["z"])
    b = back_dir(t)
    move(tag + "-pre", offset(target, b, 0.10), tilted(t), tries=3, max_steps=150, pos_tol=0.008)
    move(tag + "-near", offset(target, b, 0.04), tilted(t), tries=2, max_steps=80, pos_tol=0.008)
    move(tag + "-at", target, tilted(t), tries=2, max_steps=80, pos_tol=0.008)
    now = gripper_cmd(tag + "-close", "close")
    held = now["g"] > HOLD_MIN and now["g"] < HOLD_MAX
    report["grasps"].append({
        "tag": tag,
        "disp": round(disp, 4),
        "t": t,
        "target": rounded(target),
        "at_contact": rounded(now["p"]),
        "reading": round(now["g"], 3),
        "held": held,
    })
    print(tag + " held=" + str(held))
    return held, t


def release_and_retreat(t):
    rel = {"t": t}
    now = gripper_cmd("release", "open")
    if now["g"] < OPEN_MIN and not FLAGS["ended"]:
        # let control steps pass with the open command in force: 3 mm back along the gripper axis
        settle_target = offset(now["p"], back_dir(t), 0.003)
        result = move_to_pose(Pose(settle_target, tilted(t), FRAME["base"]), tolerance=0.002, max_steps=12)
        info = summarize(result)
        info["label"] = "release-settle"
        now = read_state()
        info["reading"] = round(now["g"], 3)
        report["gripper"].append(info)
        print("release-settle " + str(info))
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
        # blocked: lift 2 cm inside the open finger gap, then back off again
        move("retreat-lift", (after["p"][0], after["p"][1], after["p"][2] + 0.02), tilted(t), tries=1, max_steps=40)
        after = read_state()
        move("retreat-2", offset(after["p"], b, 0.07), tilted(t), tries=1, max_steps=80)
        after = read_state()
        gained = distance(after["p"], start)
        rel["retreat_gain_2"] = round(gained, 4)
    if not FLAGS["ended"]:
        # the monitor may declare the task done during this raise (hand 0.10 m from the handle): the raise
        # is then cancelled, the arm held, and the episode ends; a withdrawn declaration retries the raise
        move("raise", (after["p"][0], after["p"][1], after["p"][2] + 0.12), tilted(t), tries=2, max_steps=100)
    final = read_state()
    rel["final"] = rounded(final["p"])
    rel["final_grip"] = round(final["g"], 3)
    report["release"] = rel
    print("release " + str(rel))
    return gained >= 0.03 and final["g"] >= OPEN_MIN


def verify_open(tag):
    out = {"tag": tag, "found": False, "candidates": []}
    found = segment_list("agentview", "gray horizontal drawer handle")
    for candidate in found["items"]:
        box = candidate["box"]
        width = box[2] - box[0]
        height = box[3] - box[1]
        if width > 90.0 or height < 6.0:
            continue
        stats = cloud_stats(candidate["seg"], "agentview")
        if stats is None:
            continue
        out["candidates"].append({
            "index": candidate["index"],
            "box": rounded(box, 1),
            "x50": round(stats["x50"], 4),
            "y50": round(stats["y50"], 4),
            "z50": round(stats["z50"], 4),
        })
        if abs(stats["z50"] - EP1_HANDLE["z50"]) < 0.04 and abs(stats["x50"] - EP1_HANDLE["x50"]) < 0.08:
            if (not out["found"]) or stats["y50"] > out["y50"]:
                out["found"] = True
                out["y50"] = round(stats["y50"], 4)
                out["moved"] = round(stats["y50"] - EP1_HANDLE["y50"], 4)
                if HANDLE_SEEN["y50"] is not None:
                    # from the handle as this episode's start segmentation saw it (episode 0007: "moved"
                    # 0.1328 from the episode-0001 numbers, 0.150 from its own closed handle)
                    out["moved_from_seen"] = round(stats["y50"] - HANDLE_SEEN["y50"], 4)
                out["index"] = candidate["index"]
    report["verify"].append(out)
    moved = None
    if out["found"]:
        moved = out.get("moved_from_seen", out["moved"])
    print("verify " + tag + " found=" + str(out["found"]) + " moved=" + str(moved))
    return out


def bottle_end_check(view):
    # report only: is the bottle still standing where it was seen after the relocation?
    placed = report["bottle"].get("placed_seen")
    out = {"placed_seen": placed, "standing_near": False}
    if placed is None:
        out["why"] = "no standing bottle was seen at the place after the relocation"
        report["bottle"]["end_check"] = out
        return out
    if not view["ok"]:
        out["why"] = "no segmentation answer at the end"
        report["bottle"]["end_check"] = out
        return out
    again = best_standing_near(view, placed[0], placed[1], 0.10)
    if again is None:
        out["why"] = "no standing bottle within 0.10 m of where it was placed"
        note("bottle check at the end: no standing bottle near " + str(placed))
    else:
        moved = math.sqrt((again["x"] - placed[0]) ** 2 + (again["y"] - placed[1]) ** 2)
        out["standing_near"] = True
        out["xy"] = rounded((again["x"], again["y"]))
        out["moved"] = round(moved, 4)
        out["moved_flag"] = moved > BOTTLE_MOVED
        if moved > BOTTLE_MOVED:
            note("bottle check at the end: the bottle stands " + str(round(moved, 3)) + " m from where it was placed")
    report["bottle"]["end_check"] = out
    print("bottle end check " + str(out))
    return out


def watch_for_monitor(t):
    # the monitor is only called while control steps are sent: move the open hand up and down by 8 cm,
    # away from the drawer front and from the bottle, so that it can look at the scene at rest
    log = {"moves": [], "steps_left_at_start": steps_left()}
    targets = ((0.40, 0.10, 0.33), (0.40, 0.10, 0.25))
    for i in range(8):
        if FLAGS["ended"]:
            break
        if steps_left() < 70:
            log["stop"] = "budget"
            break
        target = targets[i % 2]
        result = move_to_pose(Pose(target, tilted(t), FRAME["base"]), tolerance=0.01, max_steps=80)
        info = summarize(result)
        now = read_state()
        info["at"] = rounded(now["p"])
        log["moves"].append(info)
        print("watch " + str(i) + " " + str(info))
        if info["truncated"]:
            break
    log["steps_left_at_end"] = steps_left()
    report["watch"] = log


def run():
    try:
        report["task"] = str(libero.get_task_metadata()["task_ref"])
    except Exception as error:
        note("task metadata unavailable: " + str(error))
    start = read_state()
    report["start"] = {"p": rounded(start["p"]), "q": rounded(start["q"]), "g": round(start["g"], 3)}
    try:
        report["start"]["j"] = rounded(start["j"])
    except Exception:
        report["start"]["j"] = None
    report["budget"]["at_start"] = steps_left()
    print("start " + str(report["start"]) + " steps_left=" + str(report["budget"]["at_start"]))

    seen = localize_handle()
    plan = make_plan(seen)

    # 1. the bottle: out of the drawer's way before the drawer moves
    guard = {"clear": False, "why": "not checked", "checks": []}
    report["bottle"]["guard"] = guard
    bplan = bottle_plan()
    if not bplan["in_sweep"]:
        guard["clear"] = True
        guard["why"] = "bottle seen outside the swept volume at the start"
    elif bplan["standing"] == "no":
        guard["why"] = "bottle in the swept volume but not standing; not grasped"
    elif steps_left() < 1300:
        guard["why"] = "relocation skipped: budget"
        note("not enough steps for the bottle relocation")
    else:
        report["outcome"]["phase"] = "relocate-bottle"
        rec = relocate_bottle(bplan)
        if FLAGS["ended"]:
            return
        report["outcome"]["phase"] = "return-to-start"
        return_to_start(start)
        if FLAGS["ended"]:
            return
        view = bottle_view("after-relocation")
        status = bottle_path_status(view)
        guard["checks"].append({"tag": "after-relocation", "status": status, "relocation": rec["result"]})
        try:
            placed = best_standing_near(view, rec["place"][0], rec["place"][1], PLACE_TOL)
            if placed is not None:
                report["bottle"]["placed_seen"] = rounded((placed["x"], placed["y"]))
        except Exception:
            pass
        if status == "clear":
            guard["clear"] = True
            guard["why"] = "bottle seen outside the drawer path after the relocation"
        elif status == "unknown" and rec["result"] == "placed" and rec["proprio_ok"]:
            guard["clear"] = True
            guard["why"] = "no segmentation answer; gripper readings say the bottle was carried and released at the place"
        else:
            guard["why"] = "bottle " + status + " after the relocation (" + rec["result"] + ")"
        if not rec["result"] == "placed":
            note("bottle relocation ended: " + rec["result"])
    print("bottle guard " + str(guard))

    # 2. the same approach and grasp as episodes 0002-0008, from the start configuration
    report["outcome"]["phase"] = "reorient"
    start_settle()
    held = grasp_first(plan)
    report["outcome"]["grasped"] = held
    if FLAGS["ended"]:
        return
    if not held:
        note("no grasp held; opening and leaving")
        release_and_retreat(LEVEL_T)
        report["outcome"]["phase"] = "end-no-grasp"
        return

    # 3. pull: 8 cm level, pitch 30 degrees tips-down while holding, then pull on until the drawer stops
    disp = 0.0
    t = LEVEL_T
    regrasps = 0
    end = "none"
    for round_index in range(3):
        report["outcome"]["phase"] = "pull-" + str(round_index)
        best, t, end = pull_drawer(disp, t, "pull-" + str(round_index), guard)
        if best > disp:
            disp = best
        if FLAGS["ended"]:
            break
        if end == "lost" and disp >= REGRASP_MAX_DISP:
            # the drawer is within a segment of its stop (episode 0007: lost at 0.1436 with the handle 0.158
            # from closed); a re-grasp there pushed it back 8.7 mm. Release instead.
            note("bar lost at " + str(round(disp, 4)) + " m held: no re-grasp near the stop")
            break
        if end == "lost" and regrasps < 2 and steps_left() > 320:
            regrasps = regrasps + 1
            report["outcome"]["phase"] = "regrasp-" + str(regrasps)
            again, t = regrasp(plan, disp, t, regrasps)
            if not again:
                note("re-grasp " + str(regrasps) + " did not hold")
                break
            continue
        break
    report["outcome"]["held_displacement"] = round(disp, 4)
    report["outcome"]["pull_end"] = end
    report["outcome"]["final_pitch_deg"] = round(90.0 - t, 1)
    report["outcome"]["regrasps"] = regrasps
    print("pulled while held: " + str(round(disp, 4)) + " m, end=" + end)
    if FLAGS["ended"]:
        return

    # 4. let go with open_gripper, back the fingers off the bar along the gripper axis, raise
    report["outcome"]["phase"] = "release"
    clear = release_and_retreat(t)

    # 5. look (report only), then keep control steps going for the monitor
    report["outcome"]["phase"] = "verify"
    if not FLAGS["ended"]:
        verify_open("after-release")
        end_view = bottle_view("end")
        bottle_end_check(end_view)
    if clear and not FLAGS["ended"]:
        report["outcome"]["phase"] = "watch"
        watch_for_monitor(t)
    report["outcome"]["phase"] = "end"


try:
    run()
except Exception as error:
    report["notes"].append("program error: " + str(error))
    print("program error: " + str(error))

report["budget"]["at_end"] = steps_left()
report["outcome"]["monitor_cancels_seen"] = FLAGS["cancels"]
report["outcome"]["episode_ended_during_program"] = FLAGS["ended"]
result = report
