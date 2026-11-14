import math

# Monitor for "Open the middle layer of the drawer" (framework 0.6.0, geometry_schema 2).
#
# Every position this monitor reads from a feature is a median or a percentile of a candidate's points
# (median_xyz_m, p05_xyz_m, p95_xyz_m). In episode 0004 the oriented box of the same masks (the old
# center_xyz / extents_xyz) was pulled up to metres away by a few depth points at the mask edge, so the
# middle handle was never bound after the release and the cream-cheese box was taken for the bottle
# (monitor_diagnosis.md).
#
# goal        The middle handle (median z 0.09-0.13, one bar wide in y) has moved at least open_min_m
#             along +y from where it was first seen closed. The gripper is commanded open and reads open,
#             the hand is at least hand_clear_m from the handle, and the hand pulled at least held_min_m
#             while holding. When confirm_checks checks in a row agree within stable_m, the monitor
#             says "supported" and asks declare_done.
#             When the handle is seen at most closed_max_m from closed and the hand is away, it says
#             "not_supported". Anything else is "unknown".
# deviations  The wine bottle (score >= bottle_min_score) seen lying, seen displaced while nothing handled
#             it, standing in the drawer's path during the pull, or not seen. Also a pull that no longer
#             moves.
# requests    declare_done when the goal is supported. cancel for a stalled pull, for a bottle in the
#             drawer's path during the pull, and once each for a confirmed lying or displaced bottle.


def num(value, default):
    try:
        return float(value)
    except Exception:
        pass
    try:
        return float(value["primary"])
    except Exception:
        pass
    try:
        return float(value[0])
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


def vec_any(value, n):
    out = vec(value, n)
    if out is None:
        try:
            out = vec(value["primary"], n)
        except Exception:
            out = None
    return out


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
    # None: no usable answer (the check says so); a list (maybe empty): what the segmentation returned
    if feature is None:
        return None
    try:
        if not bool(feature["ok"]):
            return None
    except Exception:
        return None
    items = []
    try:
        items = list(feature["candidates"])
    except Exception:
        return None
    out = []
    for item in items:
        med = None
        lo = None
        hi = None
        try:
            med = vec(item["median_xyz_m"], 3)
            lo = vec(item["p05_xyz_m"], 3)
            hi = vec(item["p95_xyz_m"], 3)
        except Exception:
            med = None
        if med is None or lo is None or hi is None:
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
        pixels = points
        try:
            pixels = int(item["mask_pixels"])
        except Exception:
            pixels = points
        index = -1
        try:
            index = int(item["index"])
        except Exception:
            index = -1
        out.append({
            "m": med,
            "lo": lo,
            "hi": hi,
            "sz": [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]],
            "s": score,
            "n": points,
            "px": pixels,
            "i": index,
        })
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


# ------------------------------------------------------------------------------------------------
# the middle handle
# ------------------------------------------------------------------------------------------------

def handle_like(c, p):
    if c["s"] < p["handle_min_score"]:
        return False
    if c["n"] < p["handle_min_points"]:
        return False
    if c["px"] < p["handle_min_pixels"] or c["px"] > p["handle_max_pixels"]:
        return False
    x = c["m"][0]
    y = c["m"][1]
    z = c["m"][2]
    if x < p["handle_x_min"] or x > p["handle_x_max"]:
        return False
    if y < p["handle_y_min"] or y > p["handle_y_max"]:
        return False
    if z < p["handle_z_min"] or z > p["handle_z_max"]:
        return False
    if c["sz"][1] > p["handle_max_y_spread"]:
        return False
    return True


def pick_handle(cands, p):
    best = None
    for c in cands:
        if not handle_like(c, p):
            continue
        if best is None or c["s"] > best["s"]:
            best = c
    return best


# ------------------------------------------------------------------------------------------------
# the wine bottle
# ------------------------------------------------------------------------------------------------

def bottle_ok(c, p):
    if c["s"] < p["bottle_min_score"]:
        return False
    if c["n"] < p["bottle_min_points"]:
        return False
    m = c["m"]
    if m[0] < p["table_x_min"] or m[0] > p["table_x_max"]:
        return False
    if m[1] < p["table_y_min"] or m[1] > p["table_y_max"]:
        return False
    if m[2] < p["table_z_min"] or m[2] > p["table_z_max"]:
        return False
    return True


def pick_bottle(cands, p, last):
    near = None
    best = None
    for c in cands:
        if not bottle_ok(c, p):
            continue
        if last is not None and dist2(c["m"], last) <= p["track_radius_m"]:
            if near is None or c["s"] > near["s"]:
                near = c
        if best is None or c["s"] > best["s"]:
            best = c
    if near is not None:
        return near
    return best


def posture(c, p):
    m = c["m"]
    lo = c["lo"]
    sz = c["sz"]
    horiz = max(sz[0], sz[1])
    on_table = lo[2] <= p["on_table_max_p05z"]
    standing = (
        sz[2] >= p["upright_min_zspan"]
        and m[2] >= p["upright_min_mz"] and m[2] <= p["upright_max_mz"]
        and on_table and horiz <= p["upright_max_horiz"]
    )
    lying = (
        m[2] <= p["lying_max_mz"] and sz[2] <= p["lying_max_zspan"]
        and horiz >= p["lying_min_horiz"] and on_table
    )
    lifted = lo[2] >= p["lifted_min_p05z"]
    return standing, lying, lifted


def judge_bottle(st, p, bottles, ee, grip_cmd, pulling, step, dev_confirm, events, refs):
    cancel = False
    if bottles is None:
        refs.append("feature.bottle: no answer")
        return False
    b = pick_bottle(bottles, p, st.get("b_last"))
    if b is None:
        far = True
        last = st.get("b_last")
        if last is not None and ee is not None and dist2(ee, last) <= p["near_radius_m"]:
            far = False
        if far:
            st["unseen_n"] = st.get("unseen_n", 0) + 1
            if st["unseen_n"] >= int(p["unseen_checks"]):
                events.append({"event": "bottle_not_seen", "step": step, "checks": st["unseen_n"], "last": last})
        refs.append("feature.bottle: no candidate with score >= " + str(p["bottle_min_score"]) + " on the table")
        return False
    st["unseen_n"] = 0
    m = b["m"]
    st["b_last"] = m
    standing, lying, lifted = posture(b, p)
    near = False
    if ee is not None:
        near = dist2(ee, m) <= p["near_radius_m"] and ee[2] <= p["near_max_ee_z"]
    closed = grip_cmd >= 0.0 and grip_cmd < p["cmd_split"]
    held = (near and closed) or lifted
    if held:
        st["b_handled"] = True
    refs.append(
        "feature.bottle#" + str(b["i"]) + " s=" + str(round(b["s"], 3)) + " median=" + str(r4(m))
        + " p05p95=" + str(r4(b["sz"])) + " standing=" + str(standing) + " lying=" + str(lying)
        + " near=" + str(near) + " held=" + str(held)
    )

    # lying, while nothing holds it
    if lying and not held:
        st["lying_n"] = st.get("lying_n", 0) + 1
        if st["lying_n"] >= dev_confirm:
            events.append({"event": "bottle_lying", "step": step, "median": r4(m), "p05_p95_size": r4(b["sz"]), "checks": st["lying_n"]})
            if not st.get("lying_cancelled", False):
                st["lying_cancelled"] = True
                cancel = True
    else:
        st["lying_n"] = 0

    # displaced from where it last stood, while the hand was not near it and had not handled it
    if standing and not near:
        rest = st.get("b_rest")
        if rest is None or st.get("b_handled", False):
            st["b_rest"] = m
            st["b_handled"] = False
            st["moved_n"] = 0
        else:
            moved = dist2(m, rest)
            if moved >= p["displaced_m"]:
                st["moved_n"] = st.get("moved_n", 0) + 1
                if st["moved_n"] >= dev_confirm:
                    events.append({"event": "bottle_displaced", "step": step, "from": r4(rest), "to": r4(m), "moved_m": round(moved, 4)})
                    st["b_rest"] = m
                    st["moved_n"] = 0
                    if not st.get("moved_cancelled", False):
                        st["moved_cancelled"] = True
                        cancel = True
            else:
                st["moved_n"] = 0

    # standing in the drawer's path while the drawer is being pulled out toward it
    if standing and pulling and ee is not None and ee[1] >= p["path_guard_ee_y"]:
        if p["path_x_min"] <= m[0] <= p["path_x_max"] and p["path_y_min"] <= m[1] <= p["path_y_max"]:
            events.append({"event": "bottle_in_drawer_path", "step": step, "median": r4(m), "ee_y": round(ee[1], 4)})
            cancel = True
    return cancel


# ------------------------------------------------------------------------------------------------
# the monitor
# ------------------------------------------------------------------------------------------------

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
    window = None
    try:
        window = float(params["progress_window_steps"])
    except Exception:
        window = None
    confirm = int(p["confirm_checks"])
    dev_confirm = int(p["deviation_confirm_checks"])

    ee, quat = pose_of(inputs.get("robot.end_effector_pose"))
    grip = num(inputs.get("robot.gripper_position"), -1.0)
    grip_cmd = num(inputs.get("robot.commanded_gripper_position"), -1.0)
    qd = vec_any(inputs.get("robot.joint_velocities"), 7)
    handles = candidates_of(inputs.get("feature.handle"))
    bottles = candidates_of(inputs.get("feature.bottle"))

    events = []
    refs = []
    cancel = False

    # ---------------- the hand: holding the handle and pulling ----------------
    closed_cmd = grip_cmd >= 0.0 and grip_cmd < p["cmd_split"]
    holding = closed_cmd and grip >= p["hold_min_grip"] and grip <= p["hold_max_grip"]
    in_band = False
    if ee is not None:
        in_band = (
            p["pull_x_min"] <= ee[0] <= p["pull_x_max"]
            and p["pull_z_min"] <= ee[2] <= p["pull_z_max"]
        )
    pulling = holding and in_band
    if pulling:
        if "grasp_y" not in st:
            st["grasp_y"] = min(ee[1], p["grasp_ee_y_nominal"])
        pulled = ee[1] - st["grasp_y"]
        if pulled > st.get("held", 0.0):
            st["held"] = pulled
    held = st.get("held", 0.0)

    # ---------------- the drawer ----------------
    goal = "unknown"
    opening = None
    try:
        handle = None
        if handles is None:
            refs.append("feature.handle: no answer")
        else:
            handle = pick_handle(handles, p)
            if handle is None:
                refs.append("feature.handle: no middle-handle candidate among " + str(len(handles)))
        hand_clear = False
        if handle is not None:
            y = handle["m"][1]
            if "ref" not in st and abs(y - p["closed_y_nominal"]) <= p["ref_tolerance_m"]:
                st["ref"] = y
            ref = st.get("ref", p["closed_y_nominal"])
            opening = y - ref
            if ee is not None:
                hand_clear = dist3(ee, handle["m"]) >= p["hand_clear_m"]
            refs.append(
                "feature.handle#" + str(handle["i"]) + " s=" + str(round(handle["s"], 3))
                + " median=" + str(r4(handle["m"])) + " ref_y=" + str(round(ref, 4))
                + " opening=" + str(round(opening, 4)) + " hand_clear=" + str(hand_clear)
                + " held=" + str(round(held, 4))
            )
        released = grip_cmd >= p["cmd_split"] and grip >= p["released_min_grip"]
        ok_now = (
            opening is not None and opening >= p["open_min_m"] and released and hand_clear
            and held >= p["held_min_m"]
        )
        if ok_now:
            last = st.get("sup_open")
            if last is not None and abs(opening - last) > p["stable_m"]:
                st["sup"] = 1
            else:
                st["sup"] = st.get("sup", 0) + 1
            st["sup_open"] = opening
        else:
            st["sup"] = 0
            st["sup_open"] = None
        if st["sup"] >= confirm:
            goal = "supported"
        elif opening is not None and hand_clear and opening <= p["closed_max_m"]:
            goal = "not_supported"
    except Exception as error:
        st["sup"] = 0
        st["sup_open"] = None
        goal = "unknown"
        refs.append("drawer judgement failed: " + str(error)[:80])

    # ---------------- progress over progress_window_steps ----------------
    progress = "unknown"
    try:
        pull_y = None
        if pulling:
            pull_y = ee[1]
        hist = list(st.get("hist", []))
        if step >= 0:
            hist.append([step, opening, pull_y])
        hist = hist[-12:]
        st["hist"] = hist
        if window is not None and step >= 0:
            older = None
            for item in hist:
                if step - item[0] >= window:
                    older = item
            if older is not None:
                delta = None
                if opening is not None and older[1] is not None:
                    delta = opening - older[1]
                elif pull_y is not None and older[2] is not None:
                    delta = pull_y - older[2]
                if delta is not None:
                    if delta > p["progress_delta_m"]:
                        progress = "opening"
                    elif delta < -p["progress_delta_m"]:
                        progress = "closing"
                    else:
                        progress = "no_significant_motion"
    except Exception as error:
        progress = "unknown"
        refs.append("progress failed: " + str(error)[:80])

    # ---------------- a pull that no longer moves ----------------
    try:
        prev = st.get("prev")
        if ee is not None and pulling and ee[1] >= p["stall_guard_ee_y"]:
            why = None
            speed = None
            if qd is not None:
                speed = max(abs(v) for v in qd)
                if speed <= p["stall_joint_speed"]:
                    why = "joints still"
            motion = None
            if prev is not None and prev["pulling"] and quat is not None and prev["q"] is not None:
                motion = dist3(ee, prev["p"])
                turn = quat_angle_deg(quat, prev["q"])
                if motion <= p["stall_motion_m"] and turn <= p["stall_rot_deg"]:
                    why = "no motion since step " + str(prev["step"])
            if why is not None:
                ev = {"event": "pull_stalled", "step": step, "ee_y": round(ee[1], 4), "why": why, "held_m": round(held, 4)}
                if speed is not None:
                    ev["max_joint_speed"] = round(speed, 5)
                if motion is not None:
                    ev["motion_m"] = round(motion, 5)
                events.append(ev)
                cancel = True
        if ee is not None:
            st["prev"] = {"p": ee, "q": quat, "pulling": pulling, "step": step}
    except Exception as error:
        refs.append("stall check failed: " + str(error)[:80])

    # ---------------- the wine bottle ----------------
    try:
        if judge_bottle(st, p, bottles, ee, grip_cmd, pulling, step, dev_confirm, events, refs):
            cancel = True
    except Exception as error:
        refs.append("bottle judgement failed: " + str(error)[:80])

    request = "continue"
    if cancel:
        request = "cancel"
    if goal == "supported":
        request = "declare_done"
    return {
        "goal_status": goal,
        "progress_status": progress,
        "deviation_events": tuple(events),
        "evidence_refs": tuple(refs),
        "request": request,
    }
