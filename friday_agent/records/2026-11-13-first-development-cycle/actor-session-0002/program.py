import math

# Program for episode 0003 of "Open the middle layer of the drawer".
#
# Episode 0002 grasped the middle handle and pulled it about 14 cm along +y. At step 397 the hand
# stopped abruptly with the bar still in the fingers. By my projection the hand's lower back edge
# (about 10 cm below the gripper axis) was then near the stove's left edge; the drawer's own end of
# travel would also explain the stop. Afterwards the program could not let go, because set_gripper
# is unsupported in this embodiment.
#
# This program:
#   1. repeats episode 0002's commands up to the grasp exactly (same targets, same order of motions);
#   2. pulls about 8 cm with the gripper level, as in episode 0002;
#   3. pitches the hand 30 degrees tips-down about the grasp point while holding the bar
#      (in two 15-degree moves); the lowest part of the hand rises from about z 0.01 to 0.046;
#   4. keeps pulling along +y in 3 cm segments until the drawer stops (gain under 1 cm);
#   5. re-grasps if the bar is lost before 15 cm;
#   6. opens the gripper with open_gripper, backs the fingers off the bar along the gripper axis
#      and raises the hand;
#   7. checks with agentview where the middle handle is, when segmentation is available.
# No set_gripper call is made.

report = {
    "task": "unknown",
    "budget": {},
    "start": {},
    "handle": {"candidates": []},
    "plan": {},
    "gripper": [],
    "moves": [],
    "grasps": [],
    "pulls": [],
    "release": {},
    "verify": [],
    "outcome": {"phase": "start"},
    "notes": [],
}
FLAGS = {"ended": False}
FRAME = {"base": "robot_base"}

# Middle-handle numbers of episode 0001 (they gave the grasp that held in episode 0002).
EP1_HANDLE = {"x10": 0.37492, "x30": 0.395, "x50": 0.425, "y50": -0.15154, "z50": 0.11004}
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
    # (the same function as in episode 0002, so that the same quaternions are commanded):
    # 90 gives the gripper axis along -y with the finger axis vertical (level);
    # smaller values point the fingertips down: the gripper axis is (0, -sin t, -cos t)
    half = angle_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), -math.sin(half), 0.0, 0.0), DOWN))


FORWARD = tilted(90.0)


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
    return {
        "p": [float(v) for v in pose.position],
        "q": [float(v) for v in pose.quaternion_wxyz],
        "g": grip,
    }


def summarize(result):
    info = {"ok": False, "status": "unknown", "steps": -1, "truncated": False}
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
    # the same 3 mm lift episode 0002 made before its first big motion (5 steps there)
    now = read_state()
    target = (now["p"][0], now["p"][1], now["p"][2] + 0.003)
    result = move_to_pose(Pose(target, tuple(now["q"]), FRAME["base"]), tolerance=0.002, max_steps=12)
    info = summarize(result)
    info["label"] = "start-settle"
    report["moves"].append(info)
    print("start-settle " + str(info))


def segment_candidates(camera, prompt):
    try:
        found = segment_text(camera, prompt)
    except Exception as error:
        note("segment_text failed on " + camera + " for '" + prompt + "': " + str(error))
        return []
    ok = False
    try:
        ok = bool(found.ok)
    except Exception:
        ok = False
    if not ok:
        note("segment_text returned not ok for '" + prompt + "'")
        return []
    out = []
    for index, seg in enumerate(found.segmentations):
        try:
            box = [float(v) for v in seg.box_xyxy]
        except Exception:
            continue
        score = 0.0
        try:
            score = float(seg.score)
        except Exception:
            score = 0.0
        out.append({"index": index, "box": box, "score": score, "seg": seg})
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
    # same filter as episodes 0001/0002; returns the middle handle's cloud numbers or None
    candidates = segment_candidates("agentview", "gray horizontal drawer handle")
    kept = []
    for candidate in candidates:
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
    report["handle"]["chosen"] = rounded_stats(seen)
    print("handle seen " + str(report["handle"]["chosen"]))
    return seen


def make_plan(seen):
    # The grasp of episode 0002 held: target (0.39992, -0.16154, 0.10604), computed from the
    # episode-0001 numbers exactly as here. A segmentation that disagrees by more than 2 cm
    # (and less than 10 cm) shifts the whole plan; otherwise the proven numbers are kept.
    shift = (0.0, 0.0, 0.0)
    if seen is not None:
        d = (seen["x10"] - EP1_HANDLE["x10"], seen["y50"] - EP1_HANDLE["y50"], seen["z50"] - EP1_HANDLE["z50"])
        report["handle"]["delta_to_ep1"] = rounded(d)
        big = max(abs(d[0]), abs(d[1]), abs(d[2]))
        if big > 0.02 and big < 0.10:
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
    }
    print("plan " + str(report["plan"]))
    return plan


def grasp_first(plan):
    gx = plan["x"]
    gy = plan["y"]
    gz = plan["z"]
    # turn the gripper in free space, as in episode 0002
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
    return reached_t, False


def pull_drawer(disp_base, t, tag):
    # pull along +y from the measured grasp pose; returns (best held displacement, orientation, end)
    origin = read_state()
    o = origin["p"]
    log = {
        "tag": tag,
        "origin": rounded(o),
        "disp_base": round(disp_base, 4),
        "t_start": t,
        "grip_start": round(origin["g"], 3),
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
        target = (o[0], seg_y + step_len * k, o[2])
        result = move_to_pose(Pose(target, tilted(t), FRAME["base"]), tolerance=0.01, max_steps=45)
        info = summarize(result)
        now = read_state()
        gain = now["p"][1] - last_y
        info["t"] = t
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
        return
    if now["g"] < OPEN_MIN:
        note("gripper reading stayed at " + str(round(now["g"], 3)) + " after open_gripper; the hand is left where it is")
        rel["retreat"] = "skipped"
        report["release"] = rel
        return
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
        rel["retreat_gain_2"] = round(distance(after["p"], start), 4)
    if not FLAGS["ended"]:
        move("raise", (after["p"][0], after["p"][1], after["p"][2] + 0.12), tilted(t), tries=2, max_steps=100)
    final = read_state()
    rel["final"] = rounded(final["p"])
    rel["final_grip"] = round(final["g"], 3)
    report["release"] = rel
    print("release " + str(rel))


def verify_open(tag):
    out = {"tag": tag, "found": False, "candidates": []}
    for candidate in segment_candidates("agentview", "gray horizontal drawer handle"):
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
                out["index"] = candidate["index"]
    report["verify"].append(out)
    moved = None
    if out["found"]:
        moved = out["moved"]
    print("verify " + tag + " found=" + str(out["found"]) + " moved=" + str(moved))
    return out


def run():
    try:
        report["task"] = str(libero.get_task_metadata()["task_ref"])
    except Exception as error:
        note("task metadata unavailable: " + str(error))
    start = read_state()
    report["start"] = {"p": rounded(start["p"]), "q": rounded(start["q"]), "g": round(start["g"], 3)}
    report["budget"]["at_start"] = steps_left()
    print("start " + str(report["start"]) + " steps_left=" + str(report["budget"]["at_start"]))

    seen = localize_handle()
    plan = make_plan(seen)

    # 1. the gripper is already open (reading about 0.97). No gripper command here: in episode 0002
    #    the commanded gripper stayed at its reset value 0.9682 until close_gripper, and in episode
    #    0001 open_gripper changed it to 1.0 without a step. Keeping 0.9682 repeats episode 0002.
    report["outcome"]["phase"] = "reorient"
    start_settle()

    # 2. the same approach and grasp as episode 0002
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
        best, t, end = pull_drawer(disp, t, "pull-" + str(round_index))
        if best > disp:
            disp = best
        if FLAGS["ended"]:
            break
        if end == "lost" and disp < 0.15 and regrasps < 2 and steps_left() > 320:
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
    release_and_retreat(t)

    # 5. look with agentview (report only)
    report["outcome"]["phase"] = "verify"
    if not FLAGS["ended"]:
        verify_open("after-release")
    report["outcome"]["phase"] = "end"


try:
    run()
except Exception as error:
    report["notes"].append("program error: " + str(error))
    print("program error: " + str(error))

report["budget"]["at_end"] = steps_left()
result = report
