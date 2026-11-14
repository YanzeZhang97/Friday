import math

# Monitor for "Open the middle layer of the drawer" (see analysis.md, "The monitor").
#
# goal: the middle handle, seen in agentview by the host's text segmentation and geometry, has moved
#       at least open_min_m along +y from where it was first seen closed, while the gripper is open and
#       the hand is away from it; confirm_checks such checks in a row make "supported" and a
#       declare_done request (the host then holds the arm and checks once more).
# deviations: the wine bottle seen lying, displaced while nothing handled it, or standing in the drawer's
#       path while the drawer is being pulled; a pull that has stopped moving (pressing on a stop).
# requests: declare_done when supported; cancel when the bottle is in the drawer's path during a pull,
#       when a pull has stalled, and once each when the bottle is first confirmed lying or displaced.


def num(value, default):
    try:
        return float(value)
    except Exception:
        pass
    try:
        return float(value[0])
    except Exception:
        pass
    try:
        return float(value["primary"])
    except Exception:
        return default


def vec(value, n):
    try:
        out = []
        for i in range(n):
            out.append(float(value[i]))
        return out
    except Exception:
        return None


def pose_of(value):
    holder = value
    try:
        holder = value["primary"]
    except Exception:
        holder = value
    pos = None
    quat = None
    try:
        pos = vec(holder["position"], 3)
    except Exception:
        pos = None
    if pos is None:
        try:
            pos = vec(holder.position, 3)
        except Exception:
            pos = None
    try:
        quat = vec(holder["quaternion_wxyz"], 4)
    except Exception:
        quat = None
    if quat is None:
        try:
            quat = vec(holder.quaternion_wxyz, 4)
        except Exception:
            quat = None
    return pos, quat


def candidates_of(feature):
    try:
        if not bool(feature["ok"]):
            return None
        items = list(feature["candidates"])
    except Exception:
        return None
    out = []
    for item in items:
        center = None
        ext = None
        try:
            center = vec(item["center_xyz"], 3)
            ext = vec(item["extents_xyz"], 3)
        except Exception:
            center = None
        if center is None or ext is None:
            continue
        score = 0.0
        try:
            score = float(item["score"])
        except Exception:
            score = 0.0
        points = 0
        try:
            points = int(item["point_count"])
        except Exception:
            points = 0
        index = -1
        try:
            index = int(item["index"])
        except Exception:
            index = -1
        out.append({"c": center, "e": ext, "s": score, "n": points, "i": index})
    return out


def dist3(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def dist2(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def quat_angle_deg(a, b):
    na = math.sqrt(sum(v * v for v in a))
    nb = math.sqrt(sum(v * v for v in b))
    if na <= 0.0 or nb <= 0.0:
        return 180.0
    dot = abs(sum(a[i] * b[i] for i in range(4))) / (na * nb)
    if dot > 1.0:
        dot = 1.0
    return math.degrees(2.0 * math.acos(dot))


def r4(values):
    return [round(float(v), 4) for v in values]


def pick_handle(cands, p):
    if cands is None:
        return None
    best = None
    for c in cands:
        if c["n"] < p["handle_min_points"]:
            continue
        x = c["c"][0]
        y = c["c"][1]
        z = c["c"][2]
        if z < p["handle_z_min"] or z > p["handle_z_max"]:
            continue
        if x < p["handle_x_min"] or x > p["handle_x_max"]:
            continue
        if y < p["handle_y_min"] or y > p["handle_y_max"]:
            continue
        if max(c["e"]) > p["handle_max_extent"]:
            continue
        if best is None or c["s"] > best["s"]:
            best = c
    return best


def bottle_shaped(c, p):
    if c["n"] < p["bottle_min_points"]:
        return False
    x = c["c"][0]
    y = c["c"][1]
    z = c["c"][2]
    if x < p["table_x_min"] or x > p["table_x_max"]:
        return False
    if y < p["table_y_min"] or y > p["table_y_max"]:
        return False
    if z > p["table_z_max"]:
        return False
    if max(c["e"]) > p["bottle_max_extent"]:
        return False
    if max(c["e"]) < p["bottle_min_size"]:
        return False
    return True


def pick_bottle(cands, p, last):
    if cands is None:
        return None
    near = None
    best = None
    for c in cands:
        if not bottle_shaped(c, p):
            continue
        if last is not None and dist3(c["c"], last) <= p["track_radius_m"]:
            if near is None or c["s"] > near["s"]:
                near = c
        if best is None or c["s"] > best["s"]:
            best = c
    if near is not None:
        return near
    return best


def monitor(public_observation, action_intent, public_receipt, short_term_state):
    st = short_term_state.values
    params = public_observation["parameters"]
    p = params["window_and_conditions"]
    inputs = public_observation["inputs"]
    step = -1
    try:
        step = int(public_observation["step_index"])
    except Exception:
        step = -1
    st["calls"] = st.get("calls", 0) + 1

    ee, quat = pose_of(inputs.get("robot.end_effector_pose"))
    grip = num(inputs.get("robot.gripper_position"), -1.0)
    grip_cmd = num(inputs.get("robot.commanded_gripper_position"), -1.0)
    handles = candidates_of(inputs.get("feature.handle"))
    bottles = candidates_of(inputs.get("feature.bottle"))

    events = []
    refs = []
    request = "continue"
    confirm = int(p["confirm_checks"])
    dev_confirm = int(p["deviation_confirm_checks"])

    closed_cmd = grip_cmd >= 0.0 and grip_cmd < p["cmd_split"]
    open_cmd = grip_cmd >= p["cmd_split"]
    pulling = False
    if ee is not None and closed_cmd:
        if p["pull_x_min"] <= ee[0] <= p["pull_x_max"] and p["pull_z_min"] <= ee[2] <= p["pull_z_max"]:
            pulling = True
    if handles is None:
        refs.append("feature.handle: no answer")
    if bottles is None:
        refs.append("feature.bottle: no answer")

    # ---------------- the drawer ----------------
    handle = pick_handle(handles, p)
    opening = None
    hand_clear = False
    if handle is not None:
        cy = handle["c"][1]
        if "ref" not in st and abs(cy - p["closed_y_nominal"]) <= p["ref_tolerance_m"]:
            st["ref"] = cy
        ref = st.get("ref", p["closed_y_nominal"])
        opening = cy - ref
        if ee is not None:
            hand_clear = dist3(ee, handle["c"]) >= p["hand_clear_m"]
        refs.append(
            "feature.handle#" + str(handle["i"]) + " y=" + str(round(cy, 4)) + " ref=" + str(round(ref, 4))
            + " opening=" + str(round(opening, 4)) + " hand_clear=" + str(hand_clear)
        )
    released = open_cmd and grip >= p["released_min_grip"]
    if opening is not None and opening >= p["open_min_m"] and released and hand_clear:
        st["sup"] = st.get("sup", 0) + 1
    else:
        st["sup"] = 0
    goal = "unknown"
    if st["sup"] >= confirm:
        goal = "supported"
    elif opening is not None and opening <= p["closed_max_m"] and hand_clear:
        goal = "not_supported"

    hist = list(st.get("hist", []))
    if opening is not None and step >= 0:
        hist.append([step, opening])
    hist = hist[-10:]
    st["hist"] = hist
    progress = "unknown"
    window = None
    try:
        window = float(params["progress_window_steps"])
    except Exception:
        window = None
    if opening is not None and step >= 0 and window is not None:
        older = None
        for item in hist:
            if step - item[0] >= window:
                older = item
        if older is not None:
            delta = opening - older[1]
            if delta > p["progress_delta_m"]:
                progress = "opening"
            elif delta < -p["progress_delta_m"]:
                progress = "closing"
            else:
                progress = "no_significant_motion"

    # ---------------- the wine bottle ----------------
    bottle = pick_bottle(bottles, p, st.get("bottle_last"))
    if bottle is not None:
        c = bottle["c"]
        e = bottle["e"]
        st["bottle_last"] = c
        handled = False
        if ee is not None:
            handled = dist2(ee, c) <= p["handled_radius_m"] and ee[2] <= p["handled_max_ee_z"]
        flat = max(e[0], e[1])
        thin = min(e[0], e[1])
        upright = e[2] >= p["upright_min_ez"] and c[2] >= p["upright_min_cz"]
        lying = (
            e[2] <= p["lying_max_ez"] and c[2] <= p["lying_max_cz"]
            and flat >= p["lying_min_len"] and flat >= p["lying_min_elongation"] * thin
        )
        refs.append(
            "feature.bottle#" + str(bottle["i"]) + " c=" + str(r4(c)) + " e=" + str(r4(e))
            + " upright=" + str(upright) + " lying=" + str(lying) + " handled=" + str(handled)
        )
        if handled:
            st["handled_since_rest"] = True
            st["lying_n"] = 0
            st["moved_n"] = 0
        else:
            if lying:
                st["lying_n"] = st.get("lying_n", 0) + 1
                events.append({"event": "bottle_lying", "step": step, "center": r4(c), "extents": r4(e), "count": st["lying_n"]})
                if st["lying_n"] >= dev_confirm and not st.get("lying_cancelled", False):
                    st["lying_cancelled"] = True
                    request = "cancel"
            else:
                st["lying_n"] = 0
            if upright:
                rest = st.get("bottle_rest")
                if rest is None or st.get("handled_since_rest", False):
                    st["bottle_rest"] = c
                    st["handled_since_rest"] = False
                    st["moved_n"] = 0
                else:
                    moved = dist2(c, rest)
                    if moved >= p["displaced_m"]:
                        st["moved_n"] = st.get("moved_n", 0) + 1
                        events.append({"event": "bottle_displaced", "step": step, "from": r4(rest), "to": r4(c), "count": st["moved_n"]})
                        if st["moved_n"] >= dev_confirm:
                            st["bottle_rest"] = c
                            st["moved_n"] = 0
                            if not st.get("moved_cancelled", False):
                                st["moved_cancelled"] = True
                                request = "cancel"
                    else:
                        st["moved_n"] = 0
                in_path = (
                    p["path_x_min"] <= c[0] <= p["path_x_max"]
                    and p["path_y_min"] <= c[1] <= p["path_y_max"]
                )
                if in_path and pulling and ee[1] >= p["path_guard_ee_y"]:
                    events.append({"event": "bottle_in_drawer_path", "step": step, "center": r4(c), "ee_y": round(ee[1], 4)})
                    request = "cancel"

    # ---------------- a pull that no longer moves ----------------
    prev = st.get("prev")
    if ee is not None and quat is not None:
        if pulling and prev is not None and prev.get("pulling", False) and ee[1] >= p["stall_guard_ee_y"]:
            motion = dist3(ee, prev["p"])
            turn = quat_angle_deg(quat, prev["q"])
            if motion <= p["stall_motion_m"] and turn <= p["stall_rot_deg"]:
                events.append({"event": "pull_stalled", "step": step, "ee_y": round(ee[1], 4), "motion_m": round(motion, 5), "since_step": prev.get("step", -1)})
                if request == "continue":
                    request = "cancel"
        st["prev"] = {"p": ee, "q": quat, "pulling": pulling, "step": step}

    if goal == "supported":
        request = "declare_done"
    return {
        "goal_status": goal,
        "progress_status": progress,
        "deviation_events": tuple(events),
        "evidence_refs": tuple(refs),
        "request": request,
    }
