# Middle-handle numbers of episode 0001 (identical in the segmentation of 0003-0006 and 0011).
EP1_HANDLE = {"x10": 0.37492, "x30": 0.395, "x50": 0.425, "y50": -0.15154, "z50": 0.11004}
# P1: shift the grasp plan when the seen handle differs from EP1_HANDLE by more than this (and less than 0.10)
PLAN_SHIFT_MIN = 0.002
HOLD_MAX = 0.65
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
# session 0017 (A31-A33): the places are generated from the frame (package place_pool); what this task remembers is experience:
# [x, y, set-downs that stood there, records]. Was BOTTLE_PLACES = ((0.61, 0.25), (0.58, 0.27), (0.66, 0.31), (0.68, 0.22), (0.57, 0.35)),
# the first clear one taken
PLACE_SEEDS = [
    [0.61, 0.25, 40, "drawer 0005-0080: every set-down there stood (completion holds; e.g. 0075-0077 step 852-861)"],
    [0.66, 0.31, 8, "drawer 0021, 0041, 0044, 0050, 0075 step 2506, 0076 step 1873: beside a bottle at (0.61, 0.25), standing"],
    [0.58, 0.27, 1, "drawer 0078 step 1543: placed confirmed, as_predicted"],
]
# where a bottle's centre may go (the monitor's table window is x 0.30-0.85, y -0.35..0.45)
PLACE_REGION = [0.45, 0.78, 0.02, 0.42]
# the range of the records' set-downs (class 'similar'): reach 0.640-0.729 m from the base, carry 0.32-0.41 m, the nearest bottle
# 0.008 m body gap (0.66, 0.31 beside 0.61, 0.25), the nearest other thing at least about 0.03 m (stove edge from (0.58, 0.27))
PLACE_EXPERIENCE = {"gap_cell": 0.03, "gap_disk": 0.005, "inset": 0.0, "reach": [0.62, 0.75], "carry_max": 0.42, "unknown_ring_max": 0.25,
                    "records": "drawer table set-downs at (0.61, 0.25), (0.66, 0.31), (0.58, 0.27), about 49 in 0005-0080"}
PLACE_CLEAR = 0.05
BOTTLE_MOVED = 0.03
BOTTLE_SAFE_PULL = 0.075
SWEEP = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.15}
DRAWER_PATH = {"x_min": 0.28, "x_max": 0.56, "y_min": -0.19, "y_max": 0.06}
FORWARD = tilted(90.0)


def back_dir(t):
    rad = t * math.pi / 180.0
    return (0.0, math.sin(rad), math.cos(rad))


def offset(p, d, s):
    return (float(p[0]) + s * d[0], float(p[1]) + s * d[1], float(p[2]) + s * d[2])


def inside(region, x, y):
    return x >= region["x_min"] and x <= region["x_max"] and y >= region["y_min"] and y <= region["y_max"]


def start_settle():
    now = read_state()
    target = (now["p"][0], now["p"][1], now["p"][2] + 0.003)
    result = move_to_pose(Pose(target, tuple(now["q"]), FRAME["base"]), tolerance=0.002, max_steps=12)
    info = summarize(result)
    info["label"] = "start-settle"
    report["moves"].append(info)
    print("start-settle " + str(info))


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
    # session 0019 (A47): a bottle the shared skill took and could not set down is in the hand: the reading is the bottle's, not the bar's
    # (0157 step 1924: holding_handle confirmed from the bottle's reading after a grasp of the handle with the bottle in the hand)
    in_hand = bottle_in_hand_now(st)
    holding = holding_now(st) and not in_hand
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
    else:
        STATE["bottle_unanswered"] = STATE["bottle_unanswered"] + 1
    # S4 (changes.md): `moved` holds the origins of this episode's relocations (origins within MOVED_TOL of an
    # earlier one count once) that are empty NOW (0037: a latched list hid a bottle the scene put on an emptied
    # origin). Session 0013: `moved`, `placed` and the places seen occupied come from the package's
    # relocation_facts (the same code, shared with the bottle task)
    moved, placed = relocation_facts(bottles)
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

    facts = {
        "ee": {"value": rounded(ee), "evidence": "end-effector position, robot_base, measured"},
        "joints": None,
        "gripper": {"value": round(st["g"], 3), "evidence": "gripper reading, 0 closed 1 open"},
        "gripper_open": st["g"] >= RELEASED_MIN,
        "holding_handle": {
            "value": holding,
            "evidence": "reading " + str(round(st["g"], 3)) + " in (" + str(HOLD_MIN) + ", " + str(HOLD_MAX) + ") and the hand on the line of its grasp: " + str(holding) + ("; a bottle is in the hand: the reading is not the bar's" if in_hand else ""),
        },
        "bottle_in_hand": {
            "value": in_hand,
            "evidence": "the shared skill holds a bottle it took (holding_bottle " + str(STATE.get("holding_bottle")) + ") and the reading " + str(round(st["g"], 3)) + " lies in (" + str(HOLD_MIN) + ", " + str(BOTTLE_HELD_MAX) + ")",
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


# ---------------------------------------------------------------- hooks of the shared skill relocate_bottle
# Session 0013: the package's relocate_bottle (entry and code) is the skill of this task; these functions say what
# is this task's: which bottles are moved, where to, what a place must keep clear of and what is predicted of this
# task's facts. The code is the drawer program's relocate_candidates / relocate_place_clear / relocate_place_tried /
# relocate_predict of 0039-0044, split along the hooks; the one change: the prediction of `ee` (the arm back at its
# start) moved here from the package's relocate_predict_hand (revision.md, Replaced).

def task_bottles(facts):
    # every standing bottle-like thing in the swept volume that this sequence has not moved yet, best score first
    bottles = fget(facts, "bottles")
    if bottles is None:
        return []
    out = []
    for b in bottles:
        if not item_of(b, "in_sweep", False) or not item_of(b, "standing", False):
            continue
        if is_moved((b["x"], b["y"]), facts):
            continue
        out.append(b)
    return out


def task_place_spec(facts, b):
    # session 0017 (A31-A33): what the package's place generator needs of this task: the table (its height measured in the frame:
    # surface_z None), the region a bottle's centre may go to (inside the monitor's table window x <= 0.85, y <= 0.45), the drawer's
    # swept volume widened by a bottle's radius and 5 mm (excluded), the remembered places with the set-downs that stood there, and the
    # range of the records' set-downs (for the class 'similar')
    sweep = sweep_region("sweep")
    m = BOTTLE_R + 0.005
    excl = {"name": "the drawer's swept volume + " + str(m) + " m", "x_min": sweep["x_min"] - m, "x_max": sweep["x_max"] + m,
            "y_min": sweep["y_min"] - m, "y_max": sweep["y_max"] + m}
    return {"surface": "table", "surface_z": None, "region": PLACE_REGION, "exclude": [excl], "step": 0.03, "reach": [0.40, 0.80],
            "min_inset": 0.0, "seeds": PLACE_SEEDS, "experience": PLACE_EXPERIENCE}


def task_carry_things(facts):
    # nothing beyond the standing bottle-like things carry_plan counts: the drawer records' carry (0009-0044)
    return []


def task_predict(facts, binding):
    # one fewer bottle-like thing in the swept volume (every other where it is), and the arm back at its start pose
    # (grasp_candidates reads `ee`: after a relocation from the bar the first grasp variant is offered; 0034, 0041,
    # 0042, 0044: ee confirmed after the relocation)
    count = fget(facts, "bottles_in_sweep")
    out = {}
    # session 0023 (A65): the shared place_held_bottle sets down a bottle already out of the volume (it is in the hand, not among `bottles`):
    # the volume is predicted as it is
    if count is not None and par(binding, "in_hand") is not True:
        left = max(int(count) - 1, 0)
        out["bottles_in_sweep"] = left
        out["bottle_in_sweep"] = left > 0
    start = STATE["start"]
    if start is not None:
        out["ee"] = rounded(start["p"])
    return out


def task_place_clear(facts, binding):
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
    # session 0019 (A47): no grasp of the handle with a bottle in the hand (0156-0158: chosen at 483/485, the bottle lost at 1920/1940)
    if fget(facts, "bottle_in_hand") is True:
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
    # session 0019 (A47): a bottle still in the hand (a relocation that ended held)
    if fget(facts, "bottle_in_hand") is True:
        return status("fails", "a bottle is still in the hand")
    if fget(facts, "bottle_in_hand") is None:
        return status("unknown", "whether a bottle is in the hand is not known")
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
    st0 = read_state()
    if bottle_in_hand_now(st0):
        # session 0019 (A47, execution): the prerequisite (an empty hand) does not hold now; nothing is sent
        return {"status": "failed", "evidence": "bottle_in_hand: a bottle is still in the hand (reading " + str(round(st0["g"], 3)) + "); no control step was sent"}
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


def cut(text, n=1100):
    text = str(text)
    if len(text) > n:
        return text[:n]
    return text


def change_text(c):
    # session 0016 (A27): with the look that saw it at its new spot before the hand came near (package attribute_move)
    seen = ""
    if item_of(c, "seen_at") is not None:
        seen = "; " + str(item_of(c, "seen_at"))[:220]
    return (
        str(item_of(c, "kind")) + " " + str(item_of(c, "from")) + "->" + str(item_of(c, "to"))
        + " by " + str(item_of(c, "by")) + " (hand " + str(item_of(c, "hand_d")) + " m, obs " + str(item_of(c, "obs")) + seen + ")"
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
                {"name": "grasp_valid_at_close", "status": "unknown", "evidence": "conclude raised"},
                {"name": "interruptions_verified", "status": "unknown", "evidence": "conclude raised"},
                {"name": "safe_stop", "status": "unknown", "evidence": "conclude raised"},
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

    # session 0019 (A48): a relocation that ended with the bottle in the hand, and whether it is still there (package held_account)
    held_state = "none"
    held_text = ""
    try:
        held_state, held_text = held_account(read_state())
    except Exception as error:
        held_text = "held_account raised " + str(error)[:120]

    # requirement 1: no toppling, dropping or damage of other things by the robot
    if len(robot) > 0 or len(lost) > 0 or held_state == "dropped":
        r1 = "violated"
        e1 = "robot: " + "; ".join([change_text(c) for c in robot[:4]])
        if len(lost) > 0:
            e1 = e1 + "; a carried bottle left the gripper during " + str(item_of(lost[0], "lost_at"))
        if held_state == "dropped":
            e1 = e1 + "; " + held_text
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

    # requirement 2: relocations handled and placed stably. Session 0015 (A23): only relocations in which the hand held
    # the bottle count (0053: the bound bottle left before the close, the skill never held it; the old account said
    # unknown and the task unknown); the others are listed as not handled
    taken = []
    untouched = []
    for r in rels:
        if item_of(r, "z_grip_measured") is not None or item_of(r, "result") in ("placed", "lost", "put back"):
            taken.append(r)
        else:
            untouched.append(str(item_of(r, "target")) + " " + str(item_of(r, "result")) + " (never held)")
    if len(taken) == 0:
        r2 = "held"
        e2 = "no bottle was held in this episode; relocations started and stopped before a hold: " + str(untouched)
    elif len(lost) > 0:
        r2 = "violated"
        e2 = "a bottle was lost during the carry (" + str(item_of(lost[0], "lost_at")) + ")"
    else:
        ok = 0
        texts = []
        for i_r in range(len(taken)):
            r = taken[i_r]
            seen = near_any(r["place"], STATE["placed_seen"], 0.005)
            if item_of(r, "result") == "placed" and seen:
                ok = ok + 1
            elif item_of(r, "result") == "held":
                # session 0023 (A65): a bottle left in the hand by a relocation counts as handled when a later place_held_bottle of the same
                # bottle set it down (its own record is judged like any set-down: placed and seen standing at its place)
                for later in taken[i_r + 1:]:
                    try:
                        if item_of(later, "from_held", False) and horizontal(later["target"], r["target"]) <= 0.03 and item_of(later, "result") in ("placed", "put back"):
                            seen = "set down later by place_held_bottle at " + str(later["place"]) + " (" + str(later["result"]) + ")"
                            ok = ok + 1
                            break
                    except Exception:
                        continue
            elif item_of(r, "result") == "put back":
                # session 0018 (A38): a bottle put back where it was taken (place invalidated or no path) was handled stably when a later
                # relocation found it standing there and grasped it again (drawer 0128: put back at 975, taken again in relocation 2)
                for later in taken[i_r + 1:]:
                    try:
                        if horizontal(later["target"], r["target"]) <= 0.03:
                            seen = "taken standing again at " + str(later["target"])
                            ok = ok + 1
                            break
                    except Exception:
                        continue
                if seen is False or seen is None:
                    # session 0020 (A52): the last put-back of an episode is handled stably when the last observation sees a standing
                    # bottle-like thing at its origin (drawer 0163/0179: three put-backs, the last one said unknown)
                    try:
                        for b in (STATE["last_bottles"] or []):
                            if item_of(b, "standing", False) and horizontal((b["x"], b["y"]), r["target"]) <= 0.03:
                                seen = "seen standing at its origin at the last observation (" + str(rounded((b["x"], b["y"]))) + ")"
                                ok = ok + 1
                                break
                    except Exception:
                        pass
            texts.append(str(item_of(r, "target")) + "->" + str(item_of(r, "place")) + " " + str(item_of(r, "result")) + ", seen standing at the place: " + str(seen))
        if ok == len(taken):
            r2 = "held"
        else:
            r2 = "unknown"
        e2 = "; ".join(texts) + "; never held: " + str(untouched)
    if held_state in ("in_hand", "dropped"):
        r2 = "violated"
        e2 = held_text + " | " + e2
    # session 0017 (A33/A35): how the places were generated, ranked, turned down and chosen, and how each chosen one ended
    e2 = e2 + " | places: " + pool_account()

    # requirements 4 and 5 (session 0015, A23): the grasp's conditions when the close was sent, and the monitor's
    # interruptions with what the program's look made of them (package grasp_account, interrupt_account)
    r4, e4 = grasp_account()
    r5, e5 = interrupt_account()
    inv_lines = invalidation_lines(history)
    if len(inv_lines) > 0:
        e4 = e4 + " | invalidations: " + " || ".join(inv_lines)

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

    # session 0019 (A48): a stop without the goal, reported apart from recovery (package safe_stop_account)
    r6, e6 = safe_stop_account(goal_seen, len(robot) + len(lost), held_state, why)
    if held_text != "":
        e6 = e6 + " | " + held_text

    statuses = [r1, r2, r3, r4]
    if "violated" in statuses:
        task = "incomplete"
    elif goal_seen and (verify is None or verify >= OPEN_GOAL_MIN) and statuses == ["held", "held", "held", "held"]:
        task = "complete"
    elif (not goal_seen) and opening is not None and opening < OPEN_GOAL_MIN:
        task = "incomplete"
    else:
        task = "unknown"

    lines = history_lines(history)
    request = None
    if not goal_seen:
        request = {
            "what": cut("the plan at the end: " + why + "; facts: holding_handle " + str(fget(facts, "holding_handle")) + ", bottle_in_hand " + str(fget(facts, "bottle_in_hand")) + ", bottles_in_sweep " + str(fget(facts, "bottles_in_sweep")) + ", moved " + str(fget(facts, "moved")) + ", steps_left " + str(left), 1000),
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
    elif r4 == "violated":
        request = {
            "what": "the check of the grasp's conditions before the close (package relocate_bottle pre-close look) and the monitor's interrupt",
            "why": "a close was sent at a bound bottle that had left",
            "evidence": [cut(e4, 600)],
        }
    return {
        "task": task,
        "requirements": [
            {"name": "no_unintended_effect", "status": r1, "evidence": cut(e1)},
            {"name": "stable_relocation", "status": r2, "evidence": cut(e2)},
            {"name": "recover_not_stop", "status": r3, "evidence": cut(e3)},
            {"name": "grasp_valid_at_close", "status": r4, "evidence": cut(e4)},
            {"name": "interruptions_verified", "status": r5, "evidence": cut(e5)},
            {"name": "safe_stop", "status": r6, "evidence": cut(e6)},
        ],
        "revision_request": request,
        "evidence": cut(
            "goal observed " + str(goal_seen) + " (" + why + "); opening " + str(opening) + " (" + str(source) + "), verify "
            + str(verify) + "; relocations " + str(len(rels)) + " (held " + str(len(taken)) + "), invalidated grasp conditions "
            + str(len(STATE["invalidations"])) + "; changes robot " + str(len(robot)) + ", scene "
            + str(len(scene)) + "; skills: " + " | ".join(lines[-6:])
        ),
    }
