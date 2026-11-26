import math


def as_num(raw):
    # a scalar input given as a number, a one-element array or a mapping by arm
    value = None
    try:
        value = float(raw)
    except Exception:
        value = None
    if value is None:
        try:
            value = float(raw["primary"])
        except Exception:
            value = None
    if value is None:
        try:
            value = float(raw[0])
        except Exception:
            value = None
    return value


def hand_xyz(pose):
    for attempt in range(4):
        try:
            if attempt == 0:
                pos = pose["position"]
            elif attempt == 1:
                pos = pose.position
            elif attempt == 2:
                pos = pose["primary"]["position"]
            else:
                pos = pose["primary"].position
            return [float(pos[0]), float(pos[1]), float(pos[2])]
        except Exception:
            continue
    return None


def flat_dist(a, b):
    return math.sqrt((float(a[0]) - float(b[0])) ** 2 + (float(a[1]) - float(b[1])) ** 2)


def read_cands(feature, min_score, min_points):
    # (answered, [{score, n, lo, hi, med, mid, size}]): mid = middle of the 5th-95th percentiles in x and y, size = their spans
    out = []
    ok = False
    raw = []
    try:
        ok = bool(feature["ok"])
        raw = list(feature["candidates"])
    except Exception:
        ok = False
        raw = []
    if not ok:
        return False, out
    for c in raw:
        try:
            score = float(c["score"])
            n = int(c["point_count"])
            lo = c["p05_xyz_m"]
            hi = c["p95_xyz_m"]
            m = c["median_xyz_m"]
            item = {"score": score, "n": n,
                    "lo": [float(lo[0]), float(lo[1]), float(lo[2])],
                    "hi": [float(hi[0]), float(hi[1]), float(hi[2])],
                    "med": [float(m[0]), float(m[1]), float(m[2])]}
        except Exception:
            continue
        if score < min_score or n < min_points:
            continue
        item["mid"] = [0.5 * (item["lo"][0] + item["hi"][0]), 0.5 * (item["lo"][1] + item["hi"][1])]
        item["size"] = [item["hi"][0] - item["lo"][0], item["hi"][1] - item["lo"][1], item["hi"][2] - item["lo"][2]]
        out.append(item)
    return True, out


def r3(v):
    return [round(float(x), 3) for x in v]


def monitor(public_observation, action_intent, public_receipt, short_term_state):
    # Watches, without knowing which skill runs:
    # - the bowl (feature "bowl"): bowl-shaped candidates (p05-p95 height spread >= bowl_height_min); its anchor follows it while the
    #   gripper is commanded open. Gone from the anchor (none within bowl_jump_m) with a confident one elsewhere while the open hand
    #   goes for it (within hand_going_xy_m, at most hand_going_z_m above its top) -> event bowl_moved and one cancel per jump;
    #   elsewhere on confirm_checks checks -> event, the anchor moves there;
    # - the bowl leaving the hand: only after the gripper was commanded closed AT the bowl (the hand within closed_on_bowl_xy_m of it and
    #   at most closed_on_bowl_dz_m above its top on a check while closed; session 2: a bottle carried by the shared skill is not the
    #   bowl); then the hand at carry_hand_z_min or higher, the bowl resting low (p95 z at most dropped_top_max) and below the hand by
    #   drop_below_hand_m on confirm_checks checks -> event bowl_left_hand and one cancel;
    # - the plate (feature "plate"): flat candidates (spread <= plate_flat_max); one measured with the bowl plate_clean_gap or more
    #   away is clean and becomes the plate anchor (the bowl on the plate hides it);
    # - session 2, the bottle (feature "bottle", 'wine bottle'): a confident candidate shaped like a bottle lying on the table (p05-p95
    #   height at most lying_z_size_max, horizontal span at least lying_xy_size_min, p95 z at most lying_top_max) -> event bottle_lying
    #   (no cancel); while one is seen on this check or the previous one, the goal is not supported;
    # - goal_status: the bowl's centre within on_plate_xy_max of the plate anchor's, resting (its p95 between bowl_above_plate_min and
    #   rest_top_above_plate_max, its p05 at most rest_low_above_plate_max above the anchor's p95), still since the previous check
    #   (rest_move_max), the gripper open (reading >= open_min, commanded open), the hand clear of it, the bottle feature answered and
    #   no bottle lying;
    # - declare_done: goal supported on confirm_supported checks in a row (one more per declaration already asked), nothing cancelled
    #   in the same check. Never recover. deviation_events carry only what went wrong or changed.
    try:
        st = short_term_state.values
        par = public_observation["parameters"]["window_and_conditions"]
        window = 60
        try:
            window = int(public_observation["parameters"]["progress_window_steps"])
        except Exception:
            window = 60
        inputs = public_observation["inputs"]
        step = 0
        try:
            step = int(public_observation["step_index"])
        except Exception:
            step = 0
        g = as_num(inputs["robot.gripper_position"])
        gc = as_num(inputs["robot.commanded_gripper_position"])
        hand = hand_xyz(inputs["robot.end_effector_pose"])
        events = []
        refs = ["robot.gripper_position", "robot.commanded_gripper_position", "robot.end_effector_pose"]
        request = "continue"
        closed_cmd = gc is not None and gc < par["commanded_closed_below"]

        bowl_ok, bowls = read_cands(inputs["feature.bowl"], par["bowl_min_score"], par["min_points"])
        plate_ok, plates = read_cands(inputs["feature.plate"], par["plate_min_score"], par["min_points"])
        bottle_ok, bottles = read_cands(inputs["feature.bottle"], par["bottle_min_score"], par["bottle_min_points"])
        bowl_like = []
        for c in bowls:
            span = max(c["size"][0], c["size"][1])
            if c["size"][2] >= par["bowl_height_min"] and span >= par["bowl_size_min"] and span <= par["bowl_size_max"]:
                bowl_like.append(c)
        plate_like = []
        for c in plates:
            span = max(c["size"][0], c["size"][1])
            if c["size"][2] <= par["plate_flat_max"] and span >= par["plate_size_min"] and span <= par["plate_size_max"]:
                plate_like.append(c)
        lying = []
        for c in bottles:
            span = max(c["size"][0], c["size"][1])
            if c["size"][2] <= par["lying_z_size_max"] and span >= par["lying_xy_size_min"] and c["hi"][2] <= par["lying_top_max"]:
                lying.append(c)
        if bottle_ok:
            refs.append("feature.bottle")

        # 1. the bowl: nearest to its anchor when it has one within bowl_jump_m, else the best score
        anchor = st.get("b_anchor")
        bowl = None
        for c in bowl_like:
            if bowl is None or c["score"] > bowl["score"]:
                bowl = c
        if anchor is not None:
            near = None
            near_d = None
            for c in bowl_like:
                d = flat_dist(c["mid"], anchor)
                if d <= par["bowl_jump_m"] and (near_d is None or d < near_d):
                    near = c
                    near_d = d
            if near is not None:
                bowl = near
        if bowl is not None:
            refs.append("feature.bowl")

        # 2. the plate: the best flat candidate; clean when the bowl is plate_clean_gap or more away
        plate = None
        for c in plate_like:
            if plate is None or c["score"] > plate["score"]:
                plate = c
        if plate is not None:
            refs.append("feature.plate")
            clean = bowl is None or flat_dist(plate["mid"], bowl["mid"]) >= par["plate_clean_gap"]
            if clean:
                old = st.get("p_anchor")
                if old is not None and flat_dist(old["mid"], plate["mid"]) > par["plate_moved_m"]:
                    events.append({"what": "plate_moved", "step": step, "from": r3(old["mid"]), "to": r3(plate["mid"]), "cancel": False})
                st["p_anchor"] = {"mid": [plate["mid"][0], plate["mid"][1]], "top": plate["hi"][2], "step": step}

        # 3. the bowl left its spot while the open hand goes for it (anchor kept only while the gripper is commanded open)
        if closed_cmd:
            st["b_anchor"] = None
            st["b_jump"] = 0
            st["b_cancelled"] = False
        elif anchor is None:
            if bowl is not None:
                st["b_anchor"] = [bowl["mid"][0], bowl["mid"][1]]
                st["b_top"] = bowl["hi"][2]
                st["b_jump"] = 0
                st["b_cancelled"] = False
        else:
            near = None
            away = None
            for c in bowl_like:
                d = flat_dist(c["mid"], anchor)
                if d <= par["bowl_jump_m"]:
                    near = c
                elif c["score"] >= par["jump_min_score"]:
                    if away is None or c["score"] > away["score"]:
                        away = c
            if near is not None:
                st["b_anchor"] = [bowl["mid"][0], bowl["mid"][1]]
                st["b_top"] = bowl["hi"][2]
                st["b_jump"] = 0
                st["b_cancelled"] = False
            elif away is not None:
                st["b_jump"] = st.get("b_jump", 0) + 1
                hand_from = None
                going = False
                if hand is not None:
                    hand_from = round(flat_dist(hand, anchor), 3)
                    going = hand_from <= par["hand_going_xy_m"] and hand[2] <= st.get("b_top", 0.0) + par["hand_going_z_m"]
                confirmed = st["b_jump"] >= par["confirm_checks"]
                if going or confirmed:
                    cancel_now = going and not st.get("b_cancelled", False)
                    events.append({"what": "bowl_moved", "step": step, "from": r3(anchor), "to": r3(away["mid"]),
                                   "moved_m": round(flat_dist(away["mid"], anchor), 3), "hand_d_from": hand_from,
                                   "hand_going_for_it": going, "checks": st["b_jump"], "confirmed": confirmed, "cancel": cancel_now})
                    if cancel_now:
                        request = "cancel"
                        st["b_cancelled"] = True
                if confirmed:
                    st["b_anchor"] = [away["mid"][0], away["mid"][1]]
                    st["b_top"] = away["hi"][2]
                    st["b_jump"] = 0
                    st["b_cancelled"] = False
            else:
                st["b_jump"] = 0

        # 4. the bowl left the hand: commanded closed at the bowl (latched), the hand up, the bowl resting low below it
        if not closed_cmd:
            st["on_bowl"] = False
        elif not st.get("on_bowl", False) and hand is not None and bowl is not None:
            if flat_dist(hand, bowl["mid"]) <= par["closed_on_bowl_xy_m"] and hand[2] <= bowl["hi"][2] + par["closed_on_bowl_dz_m"]:
                st["on_bowl"] = True
        dropped_now = False
        if closed_cmd and st.get("on_bowl", False) and hand is not None and bowl is not None and hand[2] >= par["carry_hand_z_min"]:
            if bowl["hi"][2] <= par["dropped_top_max"] and bowl["hi"][2] <= hand[2] - par["drop_below_hand_m"]:
                dropped_now = True
        if dropped_now:
            st["drop_count"] = st.get("drop_count", 0) + 1
        else:
            st["drop_count"] = 0
        if not closed_cmd:
            st["drop_reported"] = False
        if st["drop_count"] >= par["confirm_checks"] and not st.get("drop_reported", False):
            st["drop_reported"] = True
            events.append({"what": "bowl_left_hand", "step": step, "bowl": r3(bowl["mid"]), "bowl_top": round(bowl["hi"][2], 3),
                           "hand": r3(hand), "gripper": g, "cancel": True})
            request = "cancel"

        # 5. a bottle lying on the table (session 2): no cancel; it keeps the goal from being supported
        lying_now = len(lying) > 0
        lying_prev = st.get("lying_prev", False)
        if lying_now and not st.get("lying_reported", False):
            st["lying_reported"] = True
            events.append({"what": "bottle_lying", "step": step, "at": r3(lying[0]["mid"]), "size": r3(lying[0]["size"]),
                           "score": round(lying[0]["score"], 3), "cancel": False})
        if not lying_now:
            st["lying_reported"] = False
        st["lying_prev"] = lying_now

        # 6. goal as seen
        goal = "unknown"
        pa = st.get("p_anchor")
        last = st.get("b_last")
        detail = None
        if bowl is not None and pa is not None:
            d = flat_dist(bowl["mid"], pa["mid"])
            resting = (bowl["hi"][2] <= pa["top"] + par["rest_top_above_plate_max"] and bowl["lo"][2] <= pa["top"] + par["rest_low_above_plate_max"]
                       and bowl["hi"][2] >= pa["top"] + par["bowl_above_plate_min"])
            released = (not closed_cmd) and gc is not None and g is not None and g >= par["open_min"]
            clear = False
            if hand is not None:
                clear = hand[2] >= bowl["hi"][2] + par["hand_clear_z_m"] or flat_dist(hand, bowl["mid"]) >= par["hand_clear_xy_m"]
            still = False
            if last is not None:
                still = flat_dist(bowl["mid"], last) <= par["rest_move_max"] and abs(bowl["hi"][2] - st.get("b_last_top", -1.0)) <= par["rest_move_max"]
            no_lying = bottle_ok and not lying_now and not lying_prev
            goal = "not_supported"
            if d <= par["on_plate_xy_max"] and resting and released and clear and still and no_lying:
                goal = "supported"
            detail = {"d": round(d, 3), "resting": resting, "released": released, "clear": clear, "still": still, "bottle_seen": bottle_ok,
                      "bottle_lying": lying_now or lying_prev}
        if bowl is not None:
            st["b_last"] = [bowl["mid"][0], bowl["mid"][1]]
            st["b_last_top"] = bowl["hi"][2]
        else:
            st["b_last"] = None
        if goal == "supported":
            st["sup_count"] = st.get("sup_count", 0) + 1
        else:
            st["sup_count"] = 0
        need = par["confirm_supported"] + st.get("declares", 0)
        if goal == "supported" and request == "continue" and st["sup_count"] >= need:
            request = "declare_done"
            st["declares"] = st.get("declares", 0) + 1
            st["last_declare"] = {"step": step, "supported_checks": st["sup_count"], "detail": detail}

        # progress: the gripper reading over the window
        hist = st.get("grip_hist", [])
        if g is not None:
            hist.append([step, g])
        hist = [h for h in hist if step - h[0] <= window]
        st["grip_hist"] = hist
        progress = "unknown"
        if len(hist) >= 2:
            dg = hist[-1][1] - hist[0][1]
            if dg > par["grip_motion_min"]:
                progress = "opening"
            elif dg < -par["grip_motion_min"]:
                progress = "closing"
            else:
                progress = "no_significant_motion"
        return {
            "goal_status": goal,
            "progress_status": progress,
            "deviation_events": tuple(events),
            "evidence_refs": tuple(refs),
            "request": request,
        }
    except Exception as error:
        return {
            "goal_status": "unknown",
            "progress_status": "unknown",
            "deviation_events": ({"what": "monitor_error", "evidence": str(error)[:120]},),
            "evidence_refs": (),
            "request": "continue",
        }
