import math


def monitor(public_observation, action_intent, public_receipt, short_term_state):
    # Watches, without knowing which skill runs:
    # - the wine bottle (feature "bottle"): seen lying on `confirm_checks` checks in a row while the gripper holds
    #   nothing -> event and one cancel;
    # - the gripper: it held something at the last check and is now closed on nothing while commanded closed
    #   -> event and cancel;
    # - the bowl (feature "bowl"): displaced from where it was first seen on `confirm_checks` checks in a row
    #   -> event; cancel only when the hand is near it and low; seen only farther than bowl_match_m from where it was
    #   (session 0014) -> event bowl_moved, never a cancel;
    # - the wine bottle's own spot (session 0014): gone from its anchor with an upright bottle elsewhere, nothing held,
    #   the hand not at the new spot, on `confirm_checks` checks -> event bottle_moved; cancel when the gripper is
    #   commanded open (the program then looks and ends the approach: package approach_move). Session 0015: already at
    #   the first such check while the open hand is within hand_going_m of the anchor (the hand going for the bottle;
    #   0026/0028 closed on air before the second check), one cancel per jump; "held" for this rule is a reading above
    #   grip_held_min (a close on air, 0.05, is not a hold: 0028);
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

        # 2b. (session 0014, assumptions A15) the wine bottle left the spot where it stood while nothing held it:
        # no candidate within bottle_jump_m of its anchor on confirm_checks checks in a row and an upright one
        # elsewhere. Bottle 0012: (0.572, -0.0147) at step 20, (0.582, 0.245) at step 40, and the hand went on to the
        # old spot; bottle 0018: (0.5913, -0.0114) at 220, (0.6618, 0.2448) at 240, the hand descended and closed on
        # air at 262. An event; a cancel while the gripper is commanded open (the hand is going for the bottle, so the
        # motion in flight is aimed at where it no longer is). Not an event when the hand is at the new spot (the
        # robot set it down there). The anchor is dropped while the gripper holds something and taken again after.
        # Session 0015 (A19): the anchor is dropped only while the gripper holds the bottle (reading above
        # grip_held_min, 0.10): a close on air reads 0.05 (0028 step 274) and dropped the anchor, so no event came.
        # (A18): a first sighting elsewhere cancels at once while the open hand is going for the bottle (within
        # hand_going_m of the anchor): 0026 first saw it elsewhere at 240 and the close came at 259, before the second
        # check; 0028 at 260 and the close at 274. One cancel per jump; the confirmed event follows without a second one
        held_bottle = closed_cmd and g is not None and g > par["grip_held_min"] and g < par["held_max"]
        if held_bottle:
            st["b_anchor"] = None
            st["b_jump"] = 0
            st["b_cancelled"] = False
        else:
            anchor = st.get("b_anchor")
            if anchor is None:
                if bottle is not None and upright:
                    st["b_anchor"] = bottle["med"]
                    st["b_jump"] = 0
                    st["b_cancelled"] = False
            else:
                near_c = None
                near_d = None
                away = None
                for c in picked["bottle"]:
                    if c["score"] < par["bottle_min_score"] or c["n"] < par["min_points"]:
                        continue
                    d = math.sqrt((c["med"][0] - anchor[0]) ** 2 + (c["med"][1] - anchor[1]) ** 2)
                    if d <= par["bottle_jump_m"]:
                        if near_d is None or d < near_d:
                            near_c = c
                            near_d = d
                    elif c["size"][2] >= par["upright_z_size_min"]:
                        if away is None or c["score"] > away["score"]:
                            away = c
                if near_c is not None:
                    st["b_anchor"] = near_c["med"]
                    st["b_jump"] = 0
                    st["b_cancelled"] = False
                elif away is not None:
                    st["b_jump"] = st.get("b_jump", 0) + 1
                    new = away["med"]
                    hand_from = None
                    hand_to = None
                    if hand is not None:
                        hand_from = round(math.sqrt((hand[0] - anchor[0]) ** 2 + (hand[1] - anchor[1]) ** 2), 3)
                        hand_to = round(math.sqrt((hand[0] - new[0]) ** 2 + (hand[1] - new[1]) ** 2), 3)
                    at_new = hand_to is not None and hand_to <= par["hand_own_m"]
                    open_cmd = gc is not None and gc >= par["commanded_closed_below"]
                    going = open_cmd and hand_from is not None and hand_from <= par["hand_going_m"]
                    moved_m = round(math.sqrt((new[0] - anchor[0]) ** 2 + (new[1] - anchor[1]) ** 2), 3)
                    confirmed = st["b_jump"] >= par["confirm_checks"]
                    if not at_new and (confirmed or going):
                        cancel_now = open_cmd and not st.get("b_cancelled", False) and (going or confirmed)
                        events.append({"what": "bottle_moved", "step": step,
                                       "from": [round(v, 3) for v in anchor], "to": [round(v, 3) for v in new],
                                       "moved_m": moved_m, "hand_d_from": hand_from, "hand_d_to": hand_to,
                                       "gripper_commanded_open": open_cmd, "hand_going_for_it": going,
                                       "checks": st["b_jump"], "confirmed": confirmed, "cancel": cancel_now})
                        if cancel_now:
                            request = "cancel"
                            st["b_cancelled"] = True
                    if confirmed:
                        st["b_anchor"] = new
                        st["b_jump"] = 0
                        st["b_cancelled"] = False
                else:
                    st["b_jump"] = 0
                    st["b_cancelled"] = False

        # 3. the bowl: nearest to where it was last seen (best score the first time)
        last = st.get("bowl_last")
        bowl = None
        best_d = None
        far = None
        for c in picked["bowl"]:
            if c["score"] < par["bowl_min_score"] or c["n"] < par["min_points"]:
                continue
            if last is None:
                if bowl is None or c["score"] > bowl["score"]:
                    bowl = c
                continue
            d = math.sqrt((c["med"][0] - last[0]) ** 2 + (c["med"][1] - last[1]) ** 2)
            if d > par["bowl_match_m"]:
                if far is None or c["score"] > far["score"]:
                    far = c
                continue
            if best_d is None or d < best_d:
                best_d = d
                bowl = c
        if bowl is None and far is not None and last is not None:
            # session 0014 (A15): the bowl seen only far from where it was. Bottle 0019: (0.4305, -0.0552) at step 220,
            # (0.6302, 0.2559) at 240 (frames FXNB, 3QZZ); bowl_match_m left it unmatched and nothing was reported.
            # An event with the hand's distance to both spots; no cancel (a jump farther than bowl_match_m is not a
            # push of the hand: an irrelevant change for the motion in flight). The bowl is then followed there
            st["bowl_far"] = st.get("bowl_far", 0) + 1
            if st["bowl_far"] >= par["confirm_checks"]:
                old = st.get("bowl_anchor")
                if old is None:
                    old = last
                hd_from = None
                hd_to = None
                if hand is not None:
                    hd_from = round(math.sqrt((hand[0] - old[0]) ** 2 + (hand[1] - old[1]) ** 2), 3)
                    hd_to = round(math.sqrt((hand[0] - far["med"][0]) ** 2 + (hand[1] - far["med"][1]) ** 2), 3)
                events.append({"what": "bowl_moved", "step": step, "from": [round(v, 3) for v in old],
                               "to": [round(v, 3) for v in far["med"]],
                               "shift_m": round(math.sqrt((far["med"][0] - old[0]) ** 2 + (far["med"][1] - old[1]) ** 2), 3),
                               "hand_d_from": hd_from, "hand_d_to": hd_to, "cancel": False})
                st["bowl_anchor"] = far["med"]
                st["bowl_last"] = far["med"]
                st["bowl_count"] = 0
                st["bowl_far"] = 0
        elif bowl is not None:
            st["bowl_far"] = 0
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
