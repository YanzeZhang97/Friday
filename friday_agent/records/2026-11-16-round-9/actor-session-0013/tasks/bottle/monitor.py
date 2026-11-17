import math


def monitor(public_observation, action_intent, public_receipt, short_term_state):
    # Watches, without knowing which skill runs:
    # - the wine bottle (feature "bottle"): seen lying on `confirm_checks` checks in a row while the gripper holds
    #   nothing -> event and one cancel;
    # - the gripper: it held something at the last check and is now closed on nothing while commanded closed
    #   -> event and cancel;
    # - the bowl (feature "bowl"): displaced from where it was first seen on `confirm_checks` checks in a row
    #   -> event; cancel only when the hand is near it and low;
    # - goal_status: the bottle upright, its lowest points (p05 z) at the height of the cabinet top
    #   (elevated_bottom_min .. elevated_bottom_max), the gripper open (reading) and empty.
    # - declare_done (new, changes.md, Monitor N1): goal supported on `confirm_supported` checks in a row (plus one
    #   more for every declaration already asked), no cancel asked in the same check, and the hand clear of the
    #   bottle (horizontally or above its top). Never recover. deviation_events carry only what went wrong.
    try:
        st = short_term_state.values
        par = public_observation["parameters"]["window_and_conditions"]
        window = 40
        try:
            window = int(public_observation["parameters"]["progress_window_steps"])
        except Exception:
            window = 40
        inputs = public_observation["inputs"]
        step = 0
        try:
            step = int(public_observation["step_index"])
        except Exception:
            step = 0

        # robot inputs (scalars may come as a number, a one-element array or a mapping by arm)
        readings = []
        for key in ("robot.gripper_position", "robot.commanded_gripper_position"):
            raw = inputs[key]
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
            readings.append(value)
        g = readings[0]
        gc = readings[1]
        hand = None
        pose = inputs["robot.end_effector_pose"]
        for attempt in range(4):
            if hand is not None:
                break
            try:
                if attempt == 0:
                    pos = pose["position"]
                elif attempt == 1:
                    pos = pose.position
                elif attempt == 2:
                    pos = pose["primary"]["position"]
                else:
                    pos = pose["primary"].position
                hand = [float(pos[0]), float(pos[1]), float(pos[2])]
            except Exception:
                hand = None

        events = []
        refs = ["robot.gripper_position", "robot.commanded_gripper_position", "robot.end_effector_pose"]
        request = "continue"
        closed_cmd = gc is not None and gc < par["commanded_closed_below"]
        holding = closed_cmd and g is not None and g > par["hold_min"] and g < par["held_max"]

        # candidates of both features as {score, n, med, size, low, high}
        picked = {}
        for name in ("bottle", "bowl"):
            feature = inputs["feature." + name]
            cands = []
            ok = False
            try:
                ok = bool(feature["ok"])
                raw_cands = list(feature["candidates"])
            except Exception:
                ok = False
                raw_cands = []
            if not ok:
                raw_cands = []
            for c in raw_cands:
                try:
                    score = float(c["score"])
                    n = int(c["point_count"])
                    m = c["median_xyz_m"]
                    s = c["p05_p95_size_xyz_m"]
                    lo = c["p05_xyz_m"]
                    hi = c["p95_xyz_m"]
                    item = {
                        "score": score,
                        "n": n,
                        "med": [float(m[0]), float(m[1]), float(m[2])],
                        "size": [float(s[0]), float(s[1]), float(s[2])],
                        "low": [float(lo[0]), float(lo[1]), float(lo[2])],
                        "high": [float(hi[0]), float(hi[1]), float(hi[2])],
                    }
                except Exception:
                    continue
                cands.append(item)
            picked[name] = cands

        # 1. the bottle: best score
        bottle = None
        for c in picked["bottle"]:
            if c["score"] < par["bottle_min_score"] or c["n"] < par["min_points"]:
                continue
            if bottle is None or c["score"] > bottle["score"]:
                bottle = c
        upright = False
        lying = False
        at_top_height = False
        if bottle is not None:
            refs.append("feature.bottle")
            size = bottle["size"]
            upright = size[2] >= par["upright_z_size_min"]
            lying = size[2] < par["lying_z_size_max"] and max(size[0], size[1]) >= par["lying_xy_size_min"]
            at_top_height = bottle["low"][2] >= par["elevated_bottom_min"] and bottle["low"][2] <= par["elevated_bottom_max"]
        if lying and not holding:
            st["lying_count"] = st.get("lying_count", 0) + 1
        else:
            st["lying_count"] = 0
        if st["lying_count"] >= par["confirm_checks"] and not st.get("lying_reported", False):
            st["lying_reported"] = True
            events.append({"what": "bottle_lying", "step": step,
                           "median": [round(v, 3) for v in bottle["med"]],
                           "size": [round(v, 3) for v in bottle["size"]], "gripper": g})
            request = "cancel"

        # 2. a held thing lost
        if st.get("was_holding", False) and closed_cmd and g is not None and g <= par["hold_min"]:
            events.append({"what": "held_thing_lost", "step": step, "gripper": g, "hand": hand})
            request = "cancel"
        st["was_holding"] = holding

        # 3. the bowl: nearest to where it was last seen (best score the first time)
        last = st.get("bowl_last")
        bowl = None
        best_d = None
        for c in picked["bowl"]:
            if c["score"] < par["bowl_min_score"] or c["n"] < par["min_points"]:
                continue
            if last is None:
                if bowl is None or c["score"] > bowl["score"]:
                    bowl = c
                continue
            d = math.sqrt((c["med"][0] - last[0]) ** 2 + (c["med"][1] - last[1]) ** 2)
            if d > par["bowl_match_m"]:
                continue
            if best_d is None or d < best_d:
                best_d = d
                bowl = c
        if bowl is not None:
            refs.append("feature.bowl")
            if st.get("bowl_anchor") is None:
                st["bowl_anchor"] = bowl["med"]
            anchor = st["bowl_anchor"]
            shift = math.sqrt((bowl["med"][0] - anchor[0]) ** 2 + (bowl["med"][1] - anchor[1]) ** 2)
            if shift >= par["bowl_shift_m"]:
                st["bowl_count"] = st.get("bowl_count", 0) + 1
            else:
                st["bowl_count"] = 0
            if st["bowl_count"] >= par["confirm_checks"]:
                near = False
                hand_d = None
                if hand is not None:
                    hand_d = math.sqrt((hand[0] - bowl["med"][0]) ** 2 + (hand[1] - bowl["med"][1]) ** 2)
                    near = hand_d <= par["hand_near_m"] and hand[2] <= par["hand_low_z"]
                    hand_d = round(hand_d, 3)
                events.append({"what": "bowl_displaced", "step": step,
                               "from": [round(v, 3) for v in anchor],
                               "to": [round(v, 3) for v in bowl["med"]],
                               "shift_m": round(shift, 3), "hand_d": hand_d, "hand_near_and_low": near})
                if near:
                    request = "cancel"
                st["bowl_anchor"] = bowl["med"]
                st["bowl_count"] = 0
            st["bowl_last"] = bowl["med"]

        # goal as seen
        goal = "unknown"
        released = (not holding) and g is not None and g >= par["open_min"]
        if bottle is not None:
            goal = "not_supported"
            if upright and at_top_height and released:
                goal = "supported"
        if goal == "supported":
            st["sup_count"] = st.get("sup_count", 0) + 1
        else:
            st["sup_count"] = 0

        # declare_done: confirmed support, nothing cancelled now, the hand clear of the bottle
        clear = False
        hand_xy = None
        if goal == "supported":
            if hand is None:
                clear = st["sup_count"] >= par["confirm_supported"] + 2
            else:
                hand_xy = math.sqrt((hand[0] - bottle["med"][0]) ** 2 + (hand[1] - bottle["med"][1]) ** 2)
                clear = hand_xy >= par["hand_clear_xy_m"] or hand[2] >= bottle["high"][2] + par["hand_clear_z_m"]
        need = par["confirm_supported"] + st.get("declares", 0)
        if goal == "supported" and request == "continue" and clear and st["sup_count"] >= need:
            request = "declare_done"
            st["declares"] = st.get("declares", 0) + 1
            st["last_declare"] = {"step": step, "supported_checks": st["sup_count"],
                                  "bottom_p05_z": round(bottle["low"][2], 3), "hand_xy_m": hand_xy}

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
