import math

# Monitor for "Open the middle layer of the drawer" (framework 0.10.0, geometry_schema 2).
#
# Session 0015 (assumptions.md A20):
#   - bottle_left_open_hand (event and one cancel): a place empty while the open, not-carrying hand is at it and a
#     standing bottle-like thing at no place left_min_m or more from it. Drawer 0053 step 240: the bound bottle left
#     from under the open hand (frames WDFB step 220, 9KVW step 240), the place was taken for "taken by the hand", no
#     event, and the hand closed on air at about 273.
#   - bottle_displaced cancels only when the hand was near the place when it emptied or is near the new position;
#     a displacement far from the hand is reported without a cancel (no unjustified interruption).
#
# Changes against the monitor that ran in episodes 0022-0030 (changes.md of this session, M1-M4):
#   M1 every standing bottle-like thing has a place of its own (a list of places, matched by position at every
#      check) in place of ONE tracked bottle. 0022-0030: the tracker took the best-scoring candidate within
#      0.15 m of the last one; with two still bottles 0.078-0.124 m apart and scores within 0.01 it switched
#      between them and every switch confirmed twice was reported as bottle_displaced (23 events, 6 cancels;
#      0023 other-events.jsonl line 196, step 1960: both bottles in the same answer, 0.953125 each).
#   M2 displaced = a place empty for >= deviation_confirm_checks checks AND a standing bottle confirmed at a new
#      position within displaced_max_m of it, the hand not at the new position and not having taken the old
#      one. A bottle the robot sets down (the hand at it, or where the hand released) is a new place, not a
#      displacement. A standing bottle appearing, not where the hand set it down, while the hand that carried
#      a bottle is still commanded closed but reads empty (< hold_min_grip) is bottle_dropped; any other
#      standing bottle at no place is a first sighting (no event).
#   M3 bottle_lying: a lying bottle-like thing where none lay at the first look or was reported before,
#      confirmed over deviation_confirm_checks checks: one event and one cancel per thing (it then counts as
#      known). 0021 / 0031 steps 1380-1400: the placed bottle fell during the next carry; no event then.
#   M4 bottle_gone_from_place (event only, no cancel): a place empty for gone_checks checks that the hand was
#      not near when it emptied and is not near now. Replaces bottle_not_seen of the tracked bottle.
#   The drawer, the goal, the declaration, the stall and slip rules, the inputs, the prompts and the schedule
#   are unchanged.
#
# Changes against the monitor that ran in episodes 0018-0021 (previous session):
#   - max_requests 100 -> 150 for each feature (declaration only). 0021 ran 2827 steps under the new budget of
#     3000; its 100 requests per feature were spent by step 2000 and every check from 2020 on was invalid
#     (missing_input), so the pull was not watched and the episode was never declared.
#   - "pulling" also asks that the gripper axis is not pointing down (vertical component >= pull_axis_min_z).
#     0021 step 1120: the hand closing on a second bottle (EE z 0.1245, in the pull band) was taken for a
#     pull, held became 0.1999 and the close_gripper was cancelled as a stall.
#   - lying and standing-in-the-drawer-path are judged on every bottle-like candidate, not only on the tracked
#     one, and a lying bottle is not excused because the hand is near. 0021 steps 1320-1400: the placed first
#     bottle fell while the hand held the second above it (lying=True near=True held=True); no event.
#
# Changes against the monitor that ran in episodes 0009-0016:
#   - stall_guard_rel_m 0.115 -> 0.135 (declaration only). In 0014 the stall rule cancelled at step 1420 a
#     hand that stood still at its segment target (y -0.0404 for -0.0424) 0.115 past the closed handle,
#     because the 30 degree pitch had not converged; the drawer's stop lay at 0.157-0.158 in the other
#     seven runs of the bundle (0009-0013, 0015, 0016).
#   - "held" is not asked when the drawer was open at the start: the middle handle first seen >= open_min_m
#     ahead of the top handle and no pulling check. The sequence of actions is now chosen at run time and a
#     start with the drawer open needs no pull. Never seen in a record.
#
# Changes against the monitor that ran in episodes 0005-0008 (previous session):
#   - The opening is measured from where THIS episode showed the middle handle closed: the median of
#     the checks made before the hand first came within ref_freeze_radius_m of the handle (or first
#     pulled). There is no constant fallback. In episodes 0007 and 0008 the cabinet stood 1.7 / 1.5 cm
#     further toward -y than in 0005/0006. The old monitor fell back to the constant -0.1515 and
#     under-read every opening by that much (0007: read 0.1328, from its own closed handle 0.1501;
#     0008: read 0.1428, from its own closed handle 0.1582).
#   - The top handle (z 0.16-0.21) gives a second closed reference (the cabinet face). It is used when
#     the middle handle was never seen closed, or when it was first seen more than face_tol_m ahead of
#     the face (a drawer already open at the start).
#   - "held" is how far past the closed handle the hand got while holding the bar: the largest EE y at
#     a pulling check minus the closed y. The bar must be at least held_min_m (0.12). The old rule asked
#     0.15 of hand travel, measured from a constant grasp y.
#   - A bar sliding out of the fingers near the stop is a deviation (grip_slipping) and asks cancel:
#     the grip reading falls by at least slip_drop between two pulling checks past the stall guard
#     (episode 0007, steps 1320 -> 1340: 0.2459 -> 0.1272).
#   - The pull band in z is 0.09-0.125, so a hand holding the bottle (EE z 0.127 and above) is never
#     taken for a hand pulling the drawer.
#
# goal        The middle handle (median z 0.09-0.13, one bar wide in y, within same_handle_dx_m in x and
#             same_handle_dz_m in z of its closed position) is open_min_m..open_max_m along +y from its
#             closed position. The gripper is commanded open and reads open, the hand is at least
#             hand_clear_m from the handle, and held >= held_min_m. When confirm_checks checks in a row
#             agree within stable_m, the monitor says "supported" and asks declare_done.
#             The handle seen within closed_max_m of closed with the hand away gives "not_supported".
#             Anything else, among it no closed reference, is "unknown".
# deviations  A bottle newly lying, moved from its place while the robot was not taking it, dropped from the
#             hand, gone from its place, or standing in the drawer's path during the pull. A pull that no
#             longer moves. A bar slipping out.
# requests    declare_done when the goal is supported. cancel for a stalled pull, a slipping bar, a
#             bottle in the drawer's path during the pull, and once for each newly lying, displaced or
#             dropped bottle. bottle_gone_from_place is reported without a cancel.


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


def median_of(values):
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return None
    half = int(n / 2)
    if n - 2 * half == 1:
        return ordered[half]
    return 0.5 * (ordered[half - 1] + ordered[half])


# ------------------------------------------------------------------------------------------------
# the handles
# ------------------------------------------------------------------------------------------------

def handle_shape_ok(c, p):
    if c["s"] < p["handle_min_score"]:
        return False
    if c["n"] < p["handle_min_points"]:
        return False
    if c["px"] < p["handle_min_pixels"] or c["px"] > p["handle_max_pixels"]:
        return False
    x = c["m"][0]
    y = c["m"][1]
    if x < p["handle_x_min"] or x > p["handle_x_max"]:
        return False
    if y < p["handle_y_min"] or y > p["handle_y_max"]:
        return False
    if c["sz"][1] > p["handle_max_y_spread"]:
        return False
    return True


def pick_top(cands, p):
    best = None
    for c in cands:
        if not handle_shape_ok(c, p):
            continue
        z = c["m"][2]
        if z < p["top_z_min"] or z > p["top_z_max"]:
            continue
        if best is None or c["s"] > best["s"]:
            best = c
    return best


def pick_middle(cands, p, closed):
    # best-scoring handle-shaped candidate at the middle height; once a closed reference exists, it must
    # also lie where the middle handle can be (the drawer slides along y only)
    best = None
    for c in cands:
        if not handle_shape_ok(c, p):
            continue
        z = c["m"][2]
        if z < p["mid_z_min"] or z > p["mid_z_max"]:
            continue
        if closed is not None:
            if abs(c["m"][0] - closed[0]) > p["same_handle_dx_m"]:
                continue
            if closed[2] is not None and abs(z - closed[2]) > p["same_handle_dz_m"]:
                continue
        if best is None or c["s"] > best["s"]:
            best = c
    return best


def ref_from(obs, p):
    # per-axis median of the observations whose y agrees with the median y; None without enough of them
    if obs is None:
        return None
    need = int(p["ref_min_obs"])
    if len(obs) < need:
        return None
    my = median_of([o[1] for o in obs])
    agree = []
    for o in obs:
        if abs(o[1] - my) <= p["ref_agree_m"]:
            agree.append(o)
    if len(agree) < need:
        return None
    return [
        median_of([o[0] for o in agree]),
        median_of([o[1] for o in agree]),
        median_of([o[2] for o in agree]),
        len(agree),
    ]


def closed_reference(st, p):
    # returns (closed [x, y, z or None], source text, middle-minus-face y or None)
    mref = ref_from(st.get("mid_obs"), p)
    face = ref_from(st.get("top_obs"), p)
    ahead = None
    if mref is not None and face is not None:
        ahead = mref[1] - face[1]
    if mref is not None:
        if ahead is not None and ahead > p["face_tol_m"]:
            return [mref[0], face[1], mref[2]], "top handle (middle first seen " + str(round(ahead, 4)) + " ahead)", ahead
        return [mref[0], mref[1], mref[2]], "middle closed x" + str(mref[3]), ahead
    if face is not None:
        return [face[0], face[1], None], "top handle x" + str(face[3]), ahead
    return None, "none", ahead


# ------------------------------------------------------------------------------------------------
# the bottles: bottle_ok and posture as in the monitor of episodes 0005-0030; the places, the hand and the
# events are new in this session (changes.md M1-M4)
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


def score_of(c):
    return c["s"]


def bottle_items(cands, p):
    # every bottle-like candidate (bottle_ok), best score first, with its posture; a mask within merge_m of a
    # better one is the same thing (the service returns duplicate masks of one bottle)
    out = []
    for c in sorted(cands, key=score_of, reverse=True):
        if not bottle_ok(c, p):
            continue
        dup = False
        for o in out:
            if dist2(c["m"], o["m"]) < p["merge_m"]:
                dup = True
        if dup:
            continue
        standing, lying, lifted = posture(c, p)
        out.append({"m": c["m"], "sz": c["sz"], "s": c["s"], "i": c["i"], "st": standing, "ly": lying, "lf": lifted})
    return out


def hand_near(ee, xy, p):
    if ee is None or xy is None:
        return False
    return dist2(ee, xy) <= p["near_radius_m"] and ee[2] <= p["near_max_ee_z"]


def hand_at(ee, xy, p):
    # the hand right at a bottle: at a neck grasp or a set-down the end effector is 0.010-0.025 m from the
    # bottle's median in x, y (0023 steps.csv 277, 503, 1123, 1477; 0029 steps.csv 520-560)
    if ee is None or xy is None:
        return False
    return dist2(ee, xy) <= p["own_radius_m"] and ee[2] <= p["near_max_ee_z"]


def xy4(m):
    return [round(float(m[0]), 4), round(float(m[1]), 4)]


def new_place(m, step):
    return {
        "p": [float(m[0]), float(m[1]), float(m[2])],
        "n": 1,
        "miss": 0,
        "owned": False,
        "near_vac": False,
        "gone": False,
        "cancelled": False,
        "given_up": False,
        "since": step,
    }


def update_hand(st, p, ee, hand, step):
    # carrying: commanded closed with the gripper axis down (the neck grasp) and lifted to carry_min_ee_z, until
    # the gripper is commanded open. A release: commanded open after a check with the hand commanded closed; it
    # happened where the hand was at that last closed check
    if st.get("release_xy") is not None:
        st["release_age"] = st.get("release_age", 0) + 1
    if hand["closed"] and hand["down"] and ee is not None and ee[2] >= p["carry_min_ee_z"]:
        st["carrying"] = True
    if hand["open"]:
        if st.get("was_closed", False) and st.get("last_closed_ee") is not None:
            st["release_xy"] = st["last_closed_ee"]
            st["release_age"] = 0
            st["release_step"] = step
        st["carrying"] = False
    if hand["closed"] and ee is not None:
        st["last_closed_ee"] = [ee[0], ee[1], ee[2]]
    st["was_closed"] = hand["closed"]


def judge_bottles(st, p, bottles, ee, hand, pulling, step, dev_confirm, events, refs):
    # Every standing bottle-like thing has a place. At each check every place is matched to the nearest
    # bottle-like candidate within slot_match_m (not a lifted one); nothing is "the" bottle. 0022-0030: one
    # tracked bottle was re-bound between two still bottles and each re-binding was taken for a displacement.
    cancel = False
    if bottles is None:
        refs.append("feature.bottle: no answer")
        return False
    items = bottle_items(bottles, p)
    carrying = st.get("carrying", False)
    hand_empty = hand["empty"]
    release_xy = None
    if st.get("release_xy") is not None and st.get("release_age", 0) <= int(p["release_keep_checks"]):
        release_xy = st["release_xy"]

    places = st.get("places")
    if places is None:
        # the first look: every standing bottle-like thing is at its place; a lying one lay before anything
        # was done in this episode and is not an effect of it
        places = []
        known = []
        for it in items:
            if it["st"]:
                places.append(new_place(it["m"], step))
            elif it["ly"]:
                known.append([it["m"][0], it["m"][1]])
        st["places"] = places
        st["lying_known"] = known
        st["lying_pend"] = []
        st["stand_pend"] = []
        refs.append(
            "feature.bottle: first look, standing at " + str([xy4(q["p"]) for q in places])
            + "; lying before anything was done " + str([xy4(k) for k in known])
        )
        return False

    # ---- the places: seen, or empty ----
    used = set()
    for q in places:
        best = None
        best_d = None
        for k in range(len(items)):
            if k in used:
                continue
            it = items[k]
            if it["lf"]:
                continue
            d = dist2(it["m"], q["p"])
            if d <= p["slot_match_m"] and (best_d is None or d < best_d):
                best = k
                best_d = d
        if best is not None:
            used.add(best)
            q["miss"] = 0
            q["n"] = q["n"] + 1
            q["near_vac"] = False
            q["given_up"] = False
            if hand_at(ee, q["p"], p) and not carrying:
                q["owned"] = True
            elif not hand_near(ee, q["p"], p):
                q["owned"] = False
        else:
            if q["miss"] == 0:
                q["near_vac"] = hand_near(ee, q["p"], p) or hand_near(st.get("b_prev_ee"), q["p"], p)
            q["miss"] = q["miss"] + 1
            if hand_at(ee, q["p"], p) and not carrying:
                # the empty hand at it: the robot is taking it
                q["owned"] = True

    # ---- a standing bottle-like thing at no place: set down by the robot, moved there, dropped, or first seen ----
    pend = list(st.get("stand_pend", []))
    next_pend = []
    for k in range(len(items)):
        it = items[k]
        if k in used or not it["st"]:
            continue
        m = it["m"]
        hit = None
        for q in pend:
            if dist2(q["p"], m) <= p["pend_match_m"]:
                hit = q
        if hit is None:
            hit = {"p": [m[0], m[1], m[2]], "n": 0, "exc": False, "drop": False, "first": step}
        else:
            pend = [q for q in pend if q is not hit]
        exc = hand_at(ee, m, p) or (release_xy is not None and dist2(release_xy, m) <= p["release_radius_m"])
        hit["p"] = [m[0], m[1], m[2]]
        hit["n"] = hit["n"] + 1
        hit["exc"] = hit["exc"] or exc
        # a drop: the hand carried a bottle and is still commanded closed, but its fingers read empty
        hit["drop"] = hit["drop"] or (carrying and hand_empty)
        if hit["n"] < dev_confirm:
            next_pend.append(hit)
            refs.append("standing bottle-like thing at no place " + str(xy4(m)) + " (check " + str(hit["n"]) + ")")
            continue
        if hit["exc"]:
            # set down by the robot: the hand at it, or where the hand released. The place the robot took the
            # bottle from (empty and taken by the hand; else emptied with the hand near) is given up; it comes
            # back if a bottle is seen there again
            taken = None
            for q in places:
                if q["miss"] > 0 and q["owned"] and not q["given_up"]:
                    if taken is None or q["miss"] < taken["miss"]:
                        taken = q
            if taken is None:
                for q in places:
                    if q["miss"] > 0 and q["near_vac"] and not q["given_up"]:
                        if taken is None or q["miss"] < taken["miss"]:
                            taken = q
            text = "bottle set down by the robot at " + str(xy4(m))
            if taken is not None:
                taken["given_up"] = True
                text = text + " (taken from " + str(xy4(taken["p"])) + ")"
            places.append(new_place(m, step))
            refs.append(text)
            continue
        vac = None
        vac_d = None
        for q in places:
            if q["miss"] >= dev_confirm and q["n"] >= 2 and not q["owned"] and not q["given_up"]:
                d = dist2(q["p"], m)
                if d <= p["displaced_max_m"] and (vac_d is None or d < vac_d):
                    vac = q
                    vac_d = d
        if vac is not None:
            # session 0015 (requirement: an irrelevant change causes no unjustified interruption): a cancel only when the
            # hand was near the place when it emptied or is near the new position (the robot may have pushed it); a
            # displacement far from the hand is the scene's and is reported only
            hand_involved = vac["near_vac"] or hand_near(ee, m, p)
            events.append({
                "event": "bottle_displaced",
                "step": step,
                "from": r4(vac["p"]),
                "to": r4(m),
                "moved_m": round(vac_d, 4),
                "place_empty_checks": vac["miss"],
                "new_position_checks": hit["n"],
                "hand_near_when_it_left": vac["near_vac"],
                "cancel": hand_involved and not vac["cancelled"],
            })
            if not vac["cancelled"] and hand_involved:
                vac["cancelled"] = True
                cancel = True
            vac["p"] = [m[0], m[1], m[2]]
            vac["miss"] = 0
            vac["n"] = vac["n"] + 1
            vac["near_vac"] = False
            continue
        q2 = new_place(m, step)
        if hit["drop"]:
            # standing where the hand did not set it down, while the hand that carried a bottle reads empty
            for q in places:
                if q["miss"] > 0 and q["owned"]:
                    q["given_up"] = True
            events.append({"event": "bottle_dropped", "step": step, "at": r4(m), "since_step": hit["first"], "posture": "standing"})
            q2["cancelled"] = True
            cancel = True
        else:
            # a bottle not seen standing before (for instance hidden behind another one at the first look)
            refs.append("standing bottle first seen at " + str(xy4(m)))
        places.append(q2)
    st["stand_pend"] = next_pend

    # ---- session 0015 (A20): the bottle the open hand is at left from under it ----
    # A place empty while the hand is at it (own_radius_m) with the gripper commanded open and nothing carried, and a
    # standing bottle-like thing at no place, left_min_m or more from it and not at the hand: the bottle the hand is
    # going for is gone. Drawer 0053 step 240: "[0.4718, -0.0468] empty x1 taken by the hand" with the gripper open,
    # a standing bottle at no place (0.6618, 0.2449); no event, and the hand closed on air at about step 273. One event
    # and one cancel per place (the program then looks: package approach_move)
    if hand["open"] and not carrying and ee is not None:
        for q in places:
            if q["miss"] < 1 or q["given_up"] or q.get("left_reported", False):
                continue
            if not (hand_at(ee, q["p"], p) or hand_at(st.get("b_prev_ee"), q["p"], p)):
                continue
            far = None
            far_d = None
            for k in range(len(items)):
                it = items[k]
                if k in used or not it["st"]:
                    continue
                if hand_at(ee, it["m"], p):
                    continue
                d = dist2(it["m"], q["p"])
                if d >= p["left_min_m"] and (far_d is None or d < far_d):
                    far = it
                    far_d = d
            if far is not None:
                q["left_reported"] = True
                # given up: neither a later displacement nor a gone event repeats it; a bottle seen there again revives it
                q["given_up"] = True
                q["owned"] = False
                events.append({
                    "event": "bottle_left_open_hand",
                    "step": step,
                    "from": r4(q["p"]),
                    "to": r4(far["m"]),
                    "moved_m": round(far_d, 4),
                    "place_empty_checks": q["miss"],
                    "hand_d_from": round(dist2(ee, q["p"]), 4),
                    "gripper_commanded_open": True,
                })
                cancel = True

    # ---- lying: where nothing lay at the first look and nothing was reported before ----
    known = list(st.get("lying_known", []))
    lpend = list(st.get("lying_pend", []))
    next_l = []
    for it in items:
        if not it["ly"]:
            continue
        m = it["m"]
        kn_hit = None
        for kn in known:
            if dist2(kn, m) <= p["lying_known_m"]:
                kn_hit = kn
        if kn_hit is not None:
            kn_hit[0] = m[0]
            kn_hit[1] = m[1]
            refs.append("bottle-like thing lying at " + str(xy4(m)) + " (lying at the first look or reported before)")
            continue
        hit = None
        for q in lpend:
            if dist2(q["p"], m) <= p["pend_match_m"]:
                hit = q
        if hit is None:
            hit = {"p": [m[0], m[1], m[2]], "n": 0, "first": step}
        else:
            lpend = [q for q in lpend if q is not hit]
        hit["p"] = [m[0], m[1], m[2]]
        hit["n"] = hit["n"] + 1
        if hit["n"] < dev_confirm:
            next_l.append(hit)
            refs.append("bottle-like thing lying at " + str(xy4(m)) + " p05p95=" + str(r4(it["sz"])) + " (check " + str(hit["n"]) + ")")
            continue
        src = None
        src_d = None
        for q in places:
            if q["miss"] > 0 and not q["given_up"]:
                d = dist2(q["p"], m)
                if d <= p["displaced_max_m"] and (src_d is None or d < src_d):
                    src = q
                    src_d = d
        ev = {
            "event": "bottle_lying",
            "step": step,
            "median": r4(m),
            "p05_p95_size": r4(it["sz"]),
            "checks": hit["n"],
            "since_step": hit["first"],
            "hand_carrying": carrying,
        }
        if src is not None:
            ev["from_place"] = r4(src["p"])
            src["given_up"] = True
        events.append(ev)
        cancel = True
        known.append([m[0], m[1]])
    st["lying_pend"] = next_l
    st["lying_known"] = known

    # ---- a place empty for long, the hand not near when it emptied and not near now ----
    for q in places:
        if (
            q["miss"] >= int(p["gone_checks"]) and q["n"] >= 2 and not q["owned"] and not q["near_vac"]
            and not q["gone"] and not q["given_up"] and not hand_near(ee, q["p"], p)
        ):
            q["gone"] = True
            events.append({"event": "bottle_gone_from_place", "step": step, "place": r4(q["p"]), "empty_checks": q["miss"]})

    # ---- standing in the drawer's path while the drawer is pulled ----
    if pulling and ee is not None and ee[1] >= p["path_guard_ee_y"]:
        for it in items:
            if not it["st"]:
                continue
            mc = it["m"]
            if p["path_x_min"] <= mc[0] <= p["path_x_max"] and p["path_y_min"] <= mc[1] <= p["path_y_max"]:
                events.append({"event": "bottle_in_drawer_path", "step": step, "median": r4(mc), "ee_y": round(ee[1], 4)})
                cancel = True
                break

    st["places"] = places
    texts = []
    for it in items:
        kind = "other"
        if it["st"]:
            kind = "standing"
        elif it["ly"]:
            kind = "lying"
        elif it["lf"]:
            kind = "lifted"
        texts.append(str(xy4(it["m"])) + " " + kind + " s=" + str(round(it["s"], 3)))
    ptexts = []
    for q in places:
        t = str(xy4(q["p"]))
        if q["miss"] > 0:
            t = t + " empty x" + str(q["miss"])
            if q["given_up"]:
                t = t + " given up"
            elif q["owned"]:
                t = t + " taken by the hand"
            elif q["near_vac"]:
                t = t + " hand near when emptied"
        elif q["owned"]:
            t = t + " hand at it"
        ptexts.append(t)
    refs.append(
        "feature.bottle: " + str(len(items)) + " bottle-like " + joined(texts)
        + " | places " + joined(ptexts) + " | carrying=" + str(carrying)
    )
    return cancel


def joined(texts):
    out = ""
    for t in texts:
        if out != "":
            out = out + "; "
        out = out + t
    return out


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
    # the gripper axis (tool z) points along -y when level and 30 degrees below level when pitched (vertical
    # component 0 / -0.5); straight down (-1) when the hand holds a bottle by its neck. 0021 step 1120: the
    # hand closing on a second bottle at EE (0.374, 0.032, 0.1245), pointing down, was taken for a pull
    # (held 0.1999) and the close was cancelled as a stall
    axis_z = None
    if quat is not None:
        axis_z = 1.0 - 2.0 * (quat[1] * quat[1] + quat[2] * quat[2])
    axis_ok = axis_z is None or axis_z >= p["pull_axis_min_z"]
    pulling = False
    if ee is not None:
        pulling = (
            holding
            and axis_ok
            and p["pull_x_min"] <= ee[0] <= p["pull_x_max"]
            and p["pull_z_min"] <= ee[2] <= p["pull_z_max"]
        )
    if pulling:
        last_max = st.get("pull_max_y")
        if last_max is None or ee[1] > last_max:
            st["pull_max_y"] = ee[1]
    released = grip_cmd >= p["cmd_split"] and grip >= p["released_min_grip"]

    # ---------------- the drawer ----------------
    goal = "unknown"
    opening = None
    closed = None
    ref_src = "none"
    try:
        closed, ref_src, ahead = closed_reference(st, p)
        mid = None
        top = None
        if handles is None:
            refs.append("feature.handle: no answer")
        else:
            mid = pick_middle(handles, p, closed)
            top = pick_top(handles, p)

        # the closed reference is collected until the hand first comes near the middle handle or pulls
        if not st.get("ref_frozen", False):
            near_target = None
            if mid is not None:
                near_target = mid["m"]
            elif closed is not None and closed[2] is not None:
                near_target = closed
            near = False
            if ee is not None and near_target is not None:
                near = dist3(ee, near_target) <= p["ref_freeze_radius_m"]
            if pulling or near:
                st["ref_frozen"] = True
                st["ref_frozen_step"] = step
            elif ee is not None:
                keep = int(p["ref_keep"])
                if mid is not None and dist3(ee, mid["m"]) >= p["hand_clear_m"]:
                    obs = list(st.get("mid_obs", []))
                    obs.append(mid["m"])
                    st["mid_obs"] = obs[-keep:]
                if top is not None and dist3(ee, top["m"]) >= p["hand_clear_m"]:
                    tob = list(st.get("top_obs", []))
                    tob.append(top["m"])
                    st["top_obs"] = tob[-keep:]
                closed, ref_src, ahead = closed_reference(st, p)

        if ahead is not None and ahead > p["face_tol_m"] and not st.get("ahead_reported", False):
            st["ahead_reported"] = True
            events.append({"event": "middle_handle_ahead_of_face_at_start", "step": step, "ahead_m": round(ahead, 4)})

        held = None
        if closed is not None and st.get("pull_max_y") is not None:
            held = st["pull_max_y"] - closed[1]
        hand_clear = False
        if mid is not None and closed is not None:
            opening = mid["m"][1] - closed[1]
            if ee is not None:
                hand_clear = dist3(ee, mid["m"]) >= p["hand_clear_m"]

        c_open = opening is not None and opening >= p["open_min_m"] and opening <= p["open_max_m"]
        c_held = held is not None and held >= p["held_min_m"]
        # the planner may choose no pull when the drawer is seen open at the start: the middle handle was
        # first seen at least open_min_m ahead of the top handle and the hand never pulled
        if not c_held and held is None and ahead is not None and ahead >= p["open_min_m"]:
            c_held = True
            held_text_extra = "open-at-start " + str(round(ahead, 4))
        else:
            held_text_extra = None
        ok_now = c_open and released and hand_clear and c_held

        held_text = "none"
        if held is not None:
            held_text = str(round(held, 4))
        elif held_text_extra is not None:
            held_text = held_text_extra
        closed_text = "none"
        if closed is not None:
            closed_text = str(round(closed[1], 4))
        if mid is not None:
            open_text = "none"
            if opening is not None:
                open_text = str(round(opening, 4))
            refs.append(
                "feature.handle#" + str(mid["i"]) + " s=" + str(round(mid["s"], 3))
                + " median=" + str(r4(mid["m"])) + " closed_y=" + closed_text
                + " opening=" + open_text + " hand_clear=" + str(hand_clear)
                + " held=" + held_text + " released=" + str(released)
                + " ref=" + ref_src
            )
        else:
            count = 0
            if handles is not None:
                count = len(handles)
            refs.append(
                "feature.handle: no middle-handle candidate among " + str(count)
                + " closed_y=" + closed_text + " held=" + held_text + " ref=" + ref_src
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
        elif opening is not None and hand_clear and abs(opening) <= p["closed_max_m"]:
            goal = "not_supported"
        if goal != "supported" and opening is not None and opening >= p["open_min_m"] - p["stable_m"]:
            refs.append(
                "goal conditions: opening=" + str(c_open) + " released=" + str(released)
                + " hand_clear=" + str(hand_clear) + " held=" + str(c_held)
                + " agreeing_checks=" + str(st["sup"])
            )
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

    # ---------------- a pull that no longer moves, a bar that slips out ----------------
    try:
        prev = st.get("prev")
        guard_ok = False
        rel = None
        if ee is not None and pulling:
            if closed is not None:
                rel = ee[1] - closed[1]
                guard_ok = rel >= p["stall_guard_rel_m"]
            else:
                guard_ok = ee[1] >= p["stall_guard_ee_y"]
        if guard_ok:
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
                ev = {"event": "pull_stalled", "step": step, "ee_y": round(ee[1], 4), "why": why}
                if rel is not None:
                    ev["past_closed_m"] = round(rel, 4)
                if speed is not None:
                    ev["max_joint_speed"] = round(speed, 5)
                if motion is not None:
                    ev["motion_m"] = round(motion, 5)
                events.append(ev)
                cancel = True
            if prev is not None and prev["pulling"] and prev.get("g") is not None:
                drop = prev["g"] - grip
                if drop >= p["slip_drop"]:
                    events.append({
                        "event": "grip_slipping",
                        "step": step,
                        "ee_y": round(ee[1], 4),
                        "grip": round(grip, 4),
                        "grip_before": round(prev["g"], 4),
                        "since_step": prev["step"],
                    })
                    cancel = True
        if ee is not None:
            st["prev"] = {"p": ee, "q": quat, "pulling": pulling, "step": step, "g": grip}
    except Exception as error:
        refs.append("stall check failed: " + str(error)[:80])

    # ---------------- the bottles (changes.md M1-M4) ----------------
    hand = {
        "closed": closed_cmd,
        "open": grip_cmd >= p["cmd_split"],
        "down": axis_z is not None and axis_z < p["pull_axis_min_z"],
        # commanded closed and the fingers read closed on nothing (0007 step 1345: 0.0138 after the bar left)
        "empty": closed_cmd and grip >= 0.0 and grip < p["hold_min_grip"],
    }
    try:
        update_hand(st, p, ee, hand, step)
        # session 0018 (A42): a carried bottle that left the gripper, told by the gripper alone (wherever the bottle came down). Drawer
        # 0125: "a carried bottle left the gripper during bottle-carry-2", it came down near its own place, and no event was raised.
        # Reported once per carry, without a cancel (the program's own loss handling acts; the record keeps the effect)
        if st.get("carrying", False) and hand["empty"]:
            if not st.get("lost_reported", False):
                st["lost_reported"] = True
                events.append({"event": "carried_bottle_lost", "step": step, "grip": round(grip, 4),
                               "ee": None if ee is None else r4(ee), "cancel": False})
        elif not st.get("carrying", False):
            st["lost_reported"] = False
        if judge_bottles(st, p, bottles, ee, hand, pulling, step, dev_confirm, events, refs):
            cancel = True
    except Exception as error:
        refs.append("bottle judgement failed: " + str(error)[:80])
    if ee is not None:
        st["b_prev_ee"] = [ee[0], ee[1], ee[2]]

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
