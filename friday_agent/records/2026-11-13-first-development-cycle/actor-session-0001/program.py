import math

# Program for episode 0002 of "Open the middle layer of the drawer".
# Plan: localize the middle handle in agentview (same filter as episode 0001, then order by 3D height),
# turn the gripper from pointing down to pointing at the cabinet's +y face in three 30-degree steps
# in free space, descend in front of the handle, approach along -y, close, pull along +y in short
# segments, release, retreat and check with agentview where the middle handle is now.
# Every motion is checked against the robot state; a timeout is retried instead of ending the program.

report = {
    "task": "unknown",
    "budget": {},
    "start": {},
    "handle": {"candidates": []},
    "bottle": {},
    "plan": {},
    "gripper": [],
    "moves": [],
    "attempts": [],
    "verify": [],
    "outcome": {"phase": "start"},
    "notes": [],
}
FLAGS = {"ended": False}
FRAME = {"base": "robot_base"}

# Middle-handle numbers of episode 0001 (call 6 IK target minus the program's offsets 0.10 and 0.18).
# x30 and x50 are not in that record; they are estimates from the mask box (bar spans about x 0.37-0.47).
EP1_HANDLE = {"x10": 0.37492, "x30": 0.395, "x50": 0.425, "y50": -0.15154, "z50": 0.11004}
DOWN = (0.0, 1.0, 0.0, 0.0)
APPROACH_OPENING = 0.7
HOLD_MIN = 0.04
HOLD_MAX = 0.65
TILT_Y = 0.06
TILT_Z = 0.30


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
    # rotation about the base x axis by -angle, applied to the pointing-down orientation:
    # 90 degrees gives the gripper axis along -y and the finger axis vertical
    half = angle_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), -math.sin(half), 0.0, 0.0), DOWN))


FORWARD = tilted(90.0)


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


def nudge(label):
    # a 3 mm lift, so that control steps pass while the gripper command takes effect
    now = read_state()
    target = (now["p"][0], now["p"][1], now["p"][2] + 0.003)
    result = move_to_pose(Pose(target, tuple(now["q"]), FRAME["base"]), tolerance=0.002, max_steps=12)
    info = summarize(result)
    info["label"] = label
    report["gripper"].append(info)
    return read_state()


def gripper_to(label, value):
    info = {"label": label, "command": value}
    try:
        result = set_gripper(value)
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
    now = read_state()
    info["reading"] = round(now["g"], 3)
    if (not FLAGS["ended"]) and abs(now["g"] - value) > 0.2:
        now = nudge(label + "-settle")
        info["reading_after_settle"] = round(now["g"], 3)
    report["gripper"].append(info)
    print("gripper " + label + " command=" + str(value) + " reading=" + str(round(now["g"], 3)))
    return now


def close_and_check(label):
    info = {"label": label}
    try:
        result = close_gripper()
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
    now = read_state()
    info["reading"] = round(now["g"], 3)
    if not FLAGS["ended"]:
        now = nudge(label + "-settle")
        info["reading_after_settle"] = round(now["g"], 3)
    held = now["g"] > HOLD_MIN and now["g"] < HOLD_MAX
    info["held"] = held
    report["gripper"].append(info)
    print("grip " + label + " reading=" + str(round(now["g"], 3)) + " held=" + str(held))
    return held, now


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
    chosen = None
    how = "none"
    neighbor_mid = None
    if len(distinct) == 3:
        chosen = distinct[1]
        how = "middle of three by height"
        neighbor_mid = 0.5 * (distinct[0]["stats"]["z50"] + distinct[2]["stats"]["z50"])
    else:
        best_gap = 0.03
        for item in distinct:
            gap = abs(item["stats"]["z50"] - EP1_HANDLE["z50"])
            if gap < best_gap:
                best_gap = gap
                chosen = item
                how = "closest to the episode-0001 middle-handle height among " + str(len(distinct))
    if chosen is None:
        handle = dict(EP1_HANDLE)
        handle["source"] = "episode-0001 numbers (no usable segmentation)"
    else:
        s = chosen["stats"]
        handle = {
            "x10": s["x10"], "x30": s["x30"], "x50": s["x50"], "x90": s["x90"],
            "y50": s["y50"], "z50": s["z50"], "n": s["n"],
            "source": how, "index": chosen["index"],
        }
    report["handle"]["distinct_heights"] = [round(item["stats"]["z50"], 4) for item in distinct]
    report["handle"]["chosen"] = {}
    for key in handle:
        value = handle[key]
        if key in ("source", "index", "n"):
            report["handle"]["chosen"][key] = value
        else:
            report["handle"]["chosen"][key] = round(float(value), 4)
    report["handle"]["delta_to_ep1"] = rounded((
        handle["x10"] - EP1_HANDLE["x10"],
        handle["y50"] - EP1_HANDLE["y50"],
        handle["z50"] - EP1_HANDLE["z50"],
    ))
    if neighbor_mid is not None:
        report["handle"]["neighbor_mid_z"] = round(neighbor_mid, 4)
    print("handle " + str(report["handle"]["chosen"]) + " heights=" + str(report["handle"]["distinct_heights"]))
    return handle, neighbor_mid


def locate_bottle():
    best = None
    for candidate in segment_candidates("agentview", "wine bottle"):
        stats = cloud_stats(candidate["seg"], "agentview")
        if stats is None:
            continue
        if stats["x50"] > 0.35 and stats["x50"] < 0.70 and stats["y50"] > -0.25 and stats["y50"] < 0.10 and stats["z90"] < 0.40:
            if best is None or candidate["score"] > best["score"]:
                best = {"score": candidate["score"], "stats": stats, "box": candidate["box"], "index": candidate["index"]}
    if best is None:
        report["bottle"] = {"found": False}
    else:
        report["bottle"] = {
            "found": True,
            "index": best["index"],
            "score": round(best["score"], 3),
            "box": rounded(best["box"], 1),
            "stats": rounded_stats(best["stats"]),
        }
    print("bottle " + str(report["bottle"]))
    return best


def make_plan(handle, neighbor_mid, bottle):
    # x: 2.5 cm in from the robot-side end of the bar, never past its middle
    gx = handle["x10"] + 0.025
    if gx > handle["x50"]:
        gx = handle["x50"]
    if bottle is not None:
        b = bottle["stats"]
        if b["y50"] > handle["y50"] and b["y50"] < handle["y50"] + 0.20:
            limit = b["x10"] - 0.062
            if limit < gx:
                gx = max(limit, handle["x10"] + 0.010)
                note("grasp x moved toward the robot to keep the hand off the bottle: " + str(round(gx, 4)))
    # z: bar centre (median of the visible surface minus a little), pulled halfway toward the
    # midpoint between the neighbouring bars, at most 5 mm
    gz = handle["z50"] - 0.004
    if neighbor_mid is not None:
        shift = 0.5 * (neighbor_mid - handle["z50"])
        if shift > 0.005:
            shift = 0.005
        if shift < -0.005:
            shift = -0.005
        gz = gz + shift
    # y: 1 cm behind the visible front of the bar, so that the bar sits between the finger pads
    gy = handle["y50"] - 0.010
    plan = {"x": gx, "y": gy, "z": gz}
    report["plan"] = {
        "grasp": rounded((gx, gy, gz)),
        "pregrasp": rounded((gx, gy + 0.11, gz)),
        "tilt_point": rounded((gx, TILT_Y, TILT_Z)),
        "forward_quat": rounded(FORWARD),
        "approach_opening": APPROACH_OPENING,
    }
    print("plan " + str(report["plan"]))
    return plan


def pull_drawer(tag, total=0.20, step_length=0.04):
    origin = read_state()
    o = origin["p"]
    log = {"tag": tag, "origin": rounded(o), "grip_start": round(origin["g"], 3), "segments": [], "lost": False, "stalled": False}
    last_y = o[1]
    held_y = o[1]
    count = int(round(total / step_length))
    for k in range(1, count + 1):
        if FLAGS["ended"]:
            break
        if steps_left() < 70:
            log["budget_stop"] = True
            break
        target = (o[0], o[1] + step_length * k, o[2])
        result = move_to_pose(Pose(target, FORWARD, FRAME["base"]), tolerance=0.01, max_steps=100)
        info = summarize(result)
        now = read_state()
        gain = now["p"][1] - last_y
        info["y"] = round(now["p"][1], 4)
        info["gain"] = round(gain, 4)
        info["grip"] = round(now["g"], 3)
        log["segments"].append(info)
        if info["truncated"]:
            break
        if now["g"] < HOLD_MIN:
            log["lost"] = True
            break
        last_y = now["p"][1]
        held_y = now["p"][1]
        if gain < 0.3 * step_length:
            log["stalled"] = True
            break
    log["opened_while_held"] = round(held_y - o[1], 4)
    print("pull " + tag + " opened_while_held=" + str(log["opened_while_held"]) + " lost=" + str(log["lost"]) + " stalled=" + str(log["stalled"]))
    return log


def release_and_retreat(tag):
    gripper_to("release-" + tag, APPROACH_OPENING)
    now = read_state()
    move("retreat-" + tag, (now["p"][0], now["p"][1] + 0.08, now["p"][2]), FORWARD, tries=2, max_steps=120)
    now = read_state()
    move("raise-" + tag, (now["p"][0], now["p"][1], now["p"][2] + 0.10), FORWARD, tries=2, max_steps=120)


def verify_open(handle, tag):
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
        if abs(stats["z50"] - handle["z50"]) < 0.04 and abs(stats["x50"] - handle["x50"]) < 0.08:
            if (not out["found"]) or stats["y50"] > out["y50"]:
                out["found"] = True
                out["y50"] = round(stats["y50"], 4)
                out["moved"] = round(stats["y50"] - handle["y50"], 4)
                out["index"] = candidate["index"]
    report["verify"].append(out)
    print("verify " + tag + " found=" + str(out["found"]) + " moved=" + str(out.get("moved")))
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

    handle, neighbor_mid = localize_handle()
    bottle = locate_bottle()
    plan = make_plan(handle, neighbor_mid, bottle)
    gx = plan["x"]
    gy = plan["y"]
    gz = plan["z"]

    # 1. partial opening, lift into free space, turn the gripper in three steps
    report["outcome"]["phase"] = "reorient"
    gripper_to("approach-opening", APPROACH_OPENING)
    move("lift", (gx, TILT_Y, TILT_Z), DOWN, tries=3, max_steps=200)
    for angle in (30.0, 60.0, 90.0):
        move("tilt-" + str(int(angle)), (gx, TILT_Y, TILT_Z), tilted(angle), tries=4, max_steps=250, pos_tol=0.015, ang_tol=4.0)
    if FLAGS["ended"]:
        return

    # 2. descend in front of the handle, gripper axis along -y, fingers above and below the bar
    report["outcome"]["phase"] = "descend"
    move("descend", (gx, 0.02, 0.21), FORWARD, tries=3, max_steps=200)
    move("pregrasp", (gx, gy + 0.11, gz), FORWARD, tries=3, max_steps=200, pos_tol=0.008)
    now = read_state()
    report["outcome"]["grip_reading_at_pregrasp"] = round(now["g"], 3)
    if now["g"] > 0.85:
        note("partial opening not held: gripper reading " + str(round(now["g"], 3)) + " at the pregrasp")

    # 3. grasp and pull, with retries
    offsets = ((0.0, 0.0, 0.0), (0.0, -0.010, -0.012), (0.0, -0.010, 0.012), (0.008, -0.015, 0.0))
    handle_shift = 0.0
    done = False
    for attempt_index in range(len(offsets)):
        if FLAGS["ended"] or done:
            break
        left = steps_left()
        if left < 260:
            note("not enough steps for grasp attempt " + str(attempt_index) + ": " + str(left))
            break
        dx, dy, dz = offsets[attempt_index]
        tx = gx + dx
        ty = gy + handle_shift + dy
        tz = gz + dz
        record = {"attempt": attempt_index, "grasp_target": rounded((tx, ty, tz)), "steps_left": left}
        report["attempts"].append(record)
        report["outcome"]["phase"] = "approach-" + str(attempt_index)
        if attempt_index > 0:
            gripper_to("reopen-" + str(attempt_index), APPROACH_OPENING)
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
            break
        report["outcome"]["phase"] = "grip-" + str(attempt_index)
        held, now = close_and_check("grip-" + str(attempt_index))
        record["held"] = held
        record["grip_reading"] = round(now["g"], 3)
        if not held:
            continue
        report["outcome"]["phase"] = "pull-" + str(attempt_index)
        pulled = pull_drawer("pull-" + str(attempt_index))
        record["pull"] = pulled
        tcp_open = handle_shift + pulled["opened_while_held"]
        record["tcp_open_estimate"] = round(tcp_open, 4)
        release_and_retreat(str(attempt_index))
        seen = verify_open(handle, "after-attempt-" + str(attempt_index))
        record["verify_moved"] = seen.get("moved")
        if tcp_open >= 0.10:
            done = True
            report["outcome"]["evidence"] = "held the handle while the hand moved " + str(round(tcp_open, 3)) + " m along +y"
        elif seen["found"] and seen["moved"] >= 0.10:
            done = True
            report["outcome"]["evidence"] = "agentview: middle handle " + str(seen["moved"]) + " m further along +y"
        else:
            if seen["found"]:
                handle_shift = max(0.0, seen["moved"])
            else:
                handle_shift = max(0.0, tcp_open)
            record["next_handle_shift"] = round(handle_shift, 4)
    report["outcome"]["done"] = done
    report["outcome"]["phase"] = "end"


try:
    run()
except Exception as error:
    report["notes"].append("program error: " + str(error))
    print("program error: " + str(error))

report["budget"]["at_end"] = steps_left()
result = report
