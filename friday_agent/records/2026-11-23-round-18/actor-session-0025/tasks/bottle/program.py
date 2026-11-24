# Task: "Put the wine bottle on the top of the drawer" (libero_goal_swap task 2, run.json of 0001).
# `math` comes from the package (loaded first as one source with this file).
# The package standing_bottle_relocation is loaded before this file. Session 0013: the skill of this task is the
# package's shared skill `relocate_bottle` (entry and code); this file holds what is this task's alone: its
# perception (bottle at any height, the cabinet top, the other things), its facts and goal, the place on the top, the
# hooks the shared skill calls (session 0017: task_bottles, task_place_spec, task_place_clear, task_predict,
# task_carry_things), finish and the account. Names used from the package unchanged: note, rounded, quantile,
# horizontal, par, item_of, status, steps_left, read_state, summarize, segment_list, path_dist, attribute_move, score_key,
# relocation_facts, reloc_text, STATE, FLAGS, report, HOLD_MIN, BOTTLE_HELD_MAX, OPEN_MIN, BOTTLE_VIEW_BIAS_X,
# MERGE_TOL, ATTRIB_R; session 0015: grasp_account, interrupt_account, invalidation_lines (the account of the grasp's
# conditions). Nothing here runs when the file is loaded; the planner is the only entry.

CAM = "agentview"

# perception. 0002 (search.jsonl observations 0 and 1): "wine bottle" 0.914/0.945, "cabinet" 0.234/0.268 gave the
# top at z 0.2155, "bowl" and "plate" 0.90-0.91; "cream cheese" (0.019) and "wine rack" (0.063) stayed under
# OTHER_MIN_SCORE and are not in `others` (overlays sam3-000005/000006)
WB_PROMPT = "wine bottle"
TOP_PROMPTS = ["cabinet", "drawer", "wooden cabinet", "black cabinet"]
# [prompt, tracked for unwanted changes, radius (m) of the points kept around the median]
OTHER_PROMPTS = [["bowl", True, 0.10], ["plate", True, 0.12], ["cream cheese", True, 0.08], ["wine rack", False, 0.25]]
MAX_POINTS = 2000
WB_MIN_SCORE = 0.30
WB_MIN_POINTS = 20
WB_XY_R = 0.06
WB_UPRIGHT_H = 0.09
WB_UPRIGHT_SPREAD = 0.10
WB_LYING_H = 0.06
WB_LYING_SPREAD = 0.07
WB_TABLE_BOTTOM = 0.05
TOP_MIN_SCORE = 0.10
TOP_Z_MIN = 0.10
TOP_Z_MAX = 0.50
TOP_BIN = 0.01
TOP_BAND = 0.008
TOP_MIN_POINTS = 30
TOP_MIN_SIZE = 0.06
TOP_MIN_FRAC = 0.10
TOP_CLUSTER_R = 0.20
TOP_EDGE_MARGIN = 0.05
INSIDE_MARGIN = 0.02
ON_TOP_BELOW = 0.03
ON_TOP_ABOVE = 0.05
ON_TOP_XY = 0.03
OTHER_MIN_SCORE = 0.25
OTHER_MOVE = 0.04
PLACE_CLEAR_R = 0.08
# M2 (session 0012): a tracked thing keeps the place free by its own measured half-size plus the bottle's radius and
# a gap (the bowl of 0002 measured about 0.15 m across; the bottle spread 0.016-0.029 m)
PLACE_BOTTLE_R = 0.04
PLACE_GAP = 0.02
# M3 (session 0012): the top's surface seen around the place. 2 cm cells of the top's band points; a place counts as
# seen free when at least COVER_MIN of the cells within COVER_R of it hold top points
COVER_CELL = 0.02
COVER_R = 0.04
COVER_MIN = 0.6
PLACE_GRID = 0.03
# E2 (session 0012): finish keeps sending control steps (one joint a hair out and back, as the look-only program of
# 0001 did: 9 + 9 steps) so that the monitor can look at the scene at rest and declare
# session 0017 (A31-A33): places on the top are generated from the frame (package place_pool). A place keeps WB_INSET_MIN from the
# top's border or an unseen cell (a bottle's radius 0.035; frame 0086 step 0: the top 215-216 mm over x 0.27-0.48, y -0.36..-0.18).
# Experience: the rule point was used in about 60 set-downs (bottle 0003-0092, executed-relocate_bottle.csv: places (0.3728-0.3835,
# -0.2455..-0.2634), reach 0.44-0.46 m, carries about 0.2-0.53 m, nothing else on the top)
WB_INSET_MIN = 0.035
WB_SEED_N = 60
WB_EXPERIENCE = {"gap_cell": 0.05, "gap_disk": 0.05, "inset": 0.045, "reach": [0.42, 0.49], "carry_max": 0.55, "unknown_ring_max": 0.25,
                 "records": "bottle set-downs on the cabinet top at the rule point, about 60 in 0003-0092"}
FINISH_CYCLES = 8
FINISH_SWAY = 0.01
FINISH_MIN_STEPS = 40

WB_STATE = {
    "obs": 0,
    "all_changes": [],
    "lying_seen": [],
    "logs": [],
    "end_reason": None,
    "finish": None,
    "last_bottle": None,
}


# ---------------------------------------------------------------- perception helpers

def wb_points(seg, camera):
    try:
        cloud = mask_to_point_cloud(seg, camera)
        pts = cloud.points
        n = len(pts)
    except Exception as error:
        note("mask_to_point_cloud failed: " + str(error)[:120])
        return []
    stride = 1
    if n > MAX_POINTS:
        stride = int(n / MAX_POINTS) + 1
    out = []
    for i in range(0, n, stride):
        try:
            p = pts[i]
            x = float(p[0])
            y = float(p[1])
            z = float(p[2])
        except Exception:
            continue
        if x != x or y != y or z != z:
            continue
        out.append([x, y, z])
    return out


def wb_axis(points, k):
    return [p[k] for p in points]


def wb_near(points, radius):
    if len(points) == 0:
        return []
    mx = quantile(wb_axis(points, 0), 0.5)
    my = quantile(wb_axis(points, 1), 0.5)
    return [p for p in points if horizontal(p, (mx, my)) <= radius]


def wb_bottle_scan(tag):
    found = segment_list(CAM, WB_PROMPT)
    seen = []
    log = {"tag": tag, "ok": found["ok"], "items": []}
    items = sorted(found["items"], key=score_key, reverse=True)
    for item in items[:5]:
        entry = {"index": item["index"], "score": round(item["score"], 3), "box": rounded(item["box"], 1)}
        log["items"].append(entry)
        if item["score"] < WB_MIN_SCORE:
            entry["skip"] = "score"
            continue
        box = item["box"]
        if box[2] - box[0] > 220.0 or box[3] - box[1] > 280.0:
            entry["skip"] = "box too large"
            continue
        pts = wb_near(wb_points(item["seg"], CAM), WB_XY_R)
        if len(pts) < WB_MIN_POINTS:
            entry["skip"] = "few points"
            continue
        xs = wb_axis(pts, 0)
        ys = wb_axis(pts, 1)
        zs = wb_axis(pts, 2)
        bottom = quantile(zs, 0.03)
        top = quantile(zs, 0.98)
        height = top - bottom
        sx = quantile(xs, 0.9) - quantile(xs, 0.1)
        sy = quantile(ys, 0.9) - quantile(ys, 0.1)
        upright = height >= WB_UPRIGHT_H and sx <= WB_UPRIGHT_SPREAD and sy <= WB_UPRIGHT_SPREAD
        lying = height < WB_LYING_H and max(sx, sy) >= WB_LYING_SPREAD
        bias = 0.0
        if upright:
            bias = BOTTLE_VIEW_BIAS_X
        cand = {
            "x": round(quantile(xs, 0.5) - bias, 4),
            "y": round(quantile(ys, 0.5), 4),
            "bottom": round(bottom, 4),
            "top": round(top, 4),
            "height": round(height, 4),
            "spread": [round(sx, 4), round(sy, 4)],
            "upright": upright,
            "lying": lying,
            "score": round(item["score"], 3),
            "n": len(pts),
        }
        entry["cand"] = cand
        if not upright and not lying:
            entry["skip"] = "neither upright nor lying"
            continue
        dup = False
        for other in seen:
            if horizontal((cand["x"], cand["y"]), (other["x"], other["y"])) < MERGE_TOL:
                dup = True
        if not dup:
            seen.append(cand)
    return seen, log


def wb_flat_top(pts):
    # the densest 2 cm band of heights among the points between TOP_Z_MIN and TOP_Z_MAX is taken as a flat
    # top face (a vertical face spreads its points over every height); its points within TOP_BAND, clustered
    # around their median, give the face's height, centre and extents (5th..95th percentile)
    high = [p for p in pts if p[2] >= TOP_Z_MIN and p[2] <= TOP_Z_MAX]
    if len(high) < TOP_MIN_POINTS:
        return None
    bins = {}
    for p in high:
        b = int(math.floor(p[2] / TOP_BIN))
        bins[b] = bins.get(b, 0) + 1
    best = None
    for b in bins:
        c = bins[b] + bins.get(b + 1, 0)
        if best is None or c > best[1]:
            best = [b, c]
    lo = best[0] * TOP_BIN
    band = [p[2] for p in high if p[2] >= lo and p[2] < lo + 2.0 * TOP_BIN]
    if len(band) == 0:
        return None
    zt = quantile(band, 0.5)
    sel = [p for p in high if abs(p[2] - zt) <= TOP_BAND]
    if len(sel) < TOP_MIN_POINTS:
        return None
    mx = quantile(wb_axis(sel, 0), 0.5)
    my = quantile(wb_axis(sel, 1), 0.5)
    sel = [p for p in sel if horizontal(p, (mx, my)) <= TOP_CLUSTER_R]
    if len(sel) < TOP_MIN_POINTS:
        return None
    frac = float(len(sel)) / float(len(high))
    if frac < TOP_MIN_FRAC:
        return None
    xs = wb_axis(sel, 0)
    ys = wb_axis(sel, 1)
    x_lo = quantile(xs, 0.05)
    x_hi = quantile(xs, 0.95)
    y_lo = quantile(ys, 0.05)
    y_hi = quantile(ys, 0.95)
    if x_hi - x_lo < TOP_MIN_SIZE or y_hi - y_lo < TOP_MIN_SIZE:
        return None
    grid = None
    try:
        grid = wb_grid(sel, x_lo, y_lo)
    except Exception as error:
        note("top grid failed: " + str(error)[:120])
        grid = None
    return {
        "z": round(zt, 4),
        "x": round(quantile(xs, 0.5), 4),
        "y": round(quantile(ys, 0.5), 4),
        "x_lo": round(x_lo, 4),
        "x_hi": round(x_hi, 4),
        "y_lo": round(y_lo, 4),
        "y_hi": round(y_hi, 4),
        "n": len(sel),
        "frac": round(frac, 3),
        "grid": grid,
    }


def wb_grid(pts, x_lo, y_lo):
    # M3: the 2 cm cells (from 4 cm before the 5th percentiles) that hold at least 2 of the top's band points
    x0 = round(float(x_lo) - 2.0 * COVER_CELL, 4)
    y0 = round(float(y_lo) - 2.0 * COVER_CELL, 4)
    counts = {}
    for p in pts:
        ix = int(math.floor((p[0] - x0) / COVER_CELL))
        iy = int(math.floor((p[1] - y0) / COVER_CELL))
        if ix < 0 or iy < 0:
            continue
        key = (ix, iy)
        counts[key] = counts.get(key, 0) + 1
    occ = []
    for key in counts:
        if counts[key] >= 2:
            occ.append([key[0], key[1]])
    return {"x0": x0, "y0": y0, "cell": COVER_CELL, "occ": sorted(occ)}


def wb_cover(top, px, py):
    # M3: the share of the cells within COVER_R of (px, py) in which the top's surface was seen; None when the
    # top carries no grid
    grid = item_of(top, "grid")
    if grid is None:
        return None
    try:
        x0 = float(grid["x0"])
        y0 = float(grid["y0"])
        c = float(grid["cell"])
        occ = set()
        for cell in grid["occ"]:
            occ.add((int(cell[0]), int(cell[1])))
    except Exception:
        return None
    px = float(px)
    py = float(py)
    lo_x = int(math.floor((px - COVER_R - x0) / c))
    hi_x = int(math.floor((px + COVER_R - x0) / c))
    lo_y = int(math.floor((py - COVER_R - y0) / c))
    hi_y = int(math.floor((py + COVER_R - y0) / c))
    n = 0
    k = 0
    for ix in range(lo_x, hi_x + 1):
        for iy in range(lo_y, hi_y + 1):
            cx = x0 + (ix + 0.5) * c
            cy = y0 + (iy + 0.5) * c
            if math.sqrt((cx - px) ** 2 + (cy - py) ** 2) > COVER_R:
                continue
            n = n + 1
            if (ix, iy) in occ:
                k = k + 1
    if n == 0:
        return None
    return round(float(k) / float(n), 3)


def wb_top_scan():
    best = None
    log = []
    for prompt in TOP_PROMPTS:
        found = segment_list(CAM, prompt)
        items = sorted(found["items"], key=score_key, reverse=True)
        for item in items[:4]:
            entry = {"prompt": prompt, "index": item["index"], "score": round(item["score"], 3)}
            log.append(entry)
            if item["score"] < TOP_MIN_SCORE:
                entry["skip"] = "score"
                continue
            top = wb_flat_top(wb_points(item["seg"], CAM))
            if top is None:
                entry["skip"] = "no flat top"
                continue
            top["prompt"] = prompt
            top["score"] = round(item["score"], 3)
            entry["top"] = [top["x"], top["y"], top["z"], top["n"]]
            if best is None or top["n"] * top["score"] > best["n"] * best["score"]:
                best = top
        if best is not None:
            break
    return best, log


def wb_others_scan(bottle):
    out = []
    for spec in OTHER_PROMPTS:
        name = spec[0]
        found = segment_list(CAM, name)
        items = sorted(found["items"], key=score_key, reverse=True)
        best = None
        for item in items[:3]:
            if item["score"] < OTHER_MIN_SCORE:
                continue
            pts = wb_near(wb_points(item["seg"], CAM), spec[2])
            if len(pts) < 20:
                continue
            xs = wb_axis(pts, 0)
            ys = wb_axis(pts, 1)
            zs = wb_axis(pts, 2)
            x = quantile(xs, 0.5)
            y = quantile(ys, 0.5)
            if bottle is not None and horizontal((x, y), (bottle["x"], bottle["y"])) < 0.04:
                continue
            lo = quantile(zs, 0.05)
            hi = quantile(zs, 0.95)
            half = 0.5 * max(quantile(xs, 0.95) - quantile(xs, 0.05), quantile(ys, 0.95) - quantile(ys, 0.05))
            best = {
                "name": name,
                "tracked": spec[1],
                "x": round(x, 4),
                "y": round(y, 4),
                "z50": round(quantile(zs, 0.5), 4),
                "top": round(hi, 4),
                "h": round(hi - lo, 4),
                "r": round(half, 4),
                "score": round(item["score"], 3),
                "n": len(pts),
            }
            break
        if best is not None:
            out.append(best)
    return out


def wb_on_top(bottle, top):
    if not bottle["upright"]:
        return False
    z = float(top["z"])
    if bottle["bottom"] < z - ON_TOP_BELOW or bottle["bottom"] > z + ON_TOP_ABOVE:
        return False
    if bottle["x"] < top["x_lo"] - ON_TOP_XY or bottle["x"] > top["x_hi"] + ON_TOP_XY:
        return False
    if bottle["y"] < top["y_lo"] - ON_TOP_XY or bottle["y"] > top["y_hi"] + ON_TOP_XY:
        return False
    return True


def wb_where(bottle, top, held):
    # in_hand only while the shared skill holds the bottle (STATE holding_bottle); between skills it never does
    if held and STATE.get("holding_bottle") is not None:
        return "in_hand", False
    if bottle is None:
        return None, None
    if bottle["lying"]:
        return "lying", False
    if top is not None and wb_on_top(bottle, top):
        return "cabinet_top", True
    if bottle["bottom"] <= WB_TABLE_BOTTOM:
        return "table", False
    if top is None:
        return "raised", None
    return "raised", False


def wb_changes(prev_others, now_others, path):
    out = []
    if prev_others is None or now_others is None:
        return out
    for o in prev_others:
        if not item_of(o, "tracked", False):
            continue
        match = None
        for n in now_others:
            if n["name"] == o["name"]:
                match = n
        hand = None
        hand_r = None
        if path is not None and len(path) > 0:
            hand = path_dist((o["x"], o["y"]), path)
        by = "unknown"
        if hand is not None:
            hand_r = round(hand, 4)
            by = "scene"
            if hand < ATTRIB_R:
                by = "robot"
        if match is not None and hand is not None:
            # A10 (session 0014): where it went counts too (package attribute_move). 0019: the bowl went 0.37 m to
            # (0.6302, 0.2559), where the hand never was (frames FXNB step 220, 3QZZ step 240): the scene's
            by, hand_d = attribute_move((o["x"], o["y"]), (match["x"], match["y"]), path)
        if match is None:
            out.append({"name": o["name"], "kind": "not_seen", "from": [o["x"], o["y"]], "to": None, "by": by,
                        "hand_d": hand_r})
            continue
        d = horizontal((o["x"], o["y"]), (match["x"], match["y"]))
        dh = float(match["h"]) - float(o["h"])
        kinds = []
        if d > OTHER_MOVE:
            kinds.append("moved")
        if abs(dh) > max(0.03, 0.4 * float(o["h"])):
            kinds.append("height_changed")
        if len(kinds) == 0:
            continue
        out.append({"name": o["name"], "kind": "+".join(kinds), "from": [o["x"], o["y"]], "to": [match["x"], match["y"]],
                    "shift": round(d, 4), "dh": round(dh, 4), "by": by,
                    "hand_d": hand_r})
    return out


def wb_bottle_change(prev, now, path):
    # session 0013: the wine bottle itself seen lying where it stood upright at the previous observation, attributed
    # by the hand's path like the others (the shared skill's deviation reads the `changes` attributed to the robot)
    if prev is None or now is None:
        return []
    if not item_of(prev, "upright", False) or not item_of(now, "lying", False):
        return []
    hand = None
    by = "unknown"
    if path is not None and len(path) > 0:
        hand = round(path_dist((prev["x"], prev["y"]), path), 4)
        # A10 (session 0014): package attribute_move (a topple lies within ATTRIB_SHORT of where it stood)
        by, d = attribute_move((prev["x"], prev["y"]), (now["x"], now["y"]), path)
    return [{"name": "wine bottle", "kind": "toppled", "from": [prev["x"], prev["y"]], "to": [now["x"], now["y"]],
             "posture": "lying", "by": by, "hand_d": hand}]


def wb_real_change(c):
    kind = str(item_of(c, "kind", ""))
    return ("moved" in kind) or ("height" in kind) or ("toppled" in kind)


def wb_bottles_fact(seen):
    # the fact `bottles` the shared skill reads: every upright or lying 'wine bottle' mask, best score first, with
    # x, y, top, bottom (its own points: any height), standing (= upright), lying, score
    out = []
    for b in seen:
        out.append({"x": b["x"], "y": b["y"], "top": b["top"], "bottom": b["bottom"], "standing": b["upright"],
                    "lying": b["lying"], "height": b["height"], "score": b["score"]})
    return out


# ---------------------------------------------------------------- observe and goal

def observe(previous, focus):
    WB_STATE["obs"] = WB_STATE["obs"] + 1
    STATE["observations"] = STATE["observations"] + 1
    now = read_state()
    if STATE["start"] is None:
        STATE["start"] = {"p": now["p"], "q": now["q"], "j": now["j"], "j_raw": now["j_raw"], "g": now["g"]}
    held = now["g"] > HOLD_MIN and now["g"] < BOTTLE_HELD_MAX
    bottles, blog = wb_bottle_scan("obs" + str(WB_STATE["obs"]))
    bottle = None
    if len(bottles) > 0:
        bottle = bottles[0]
    top, tlog = wb_top_scan()
    others = wb_others_scan(bottle)
    where, on_top = wb_where(bottle, top, held)
    prev_others = None
    if previous is not None:
        try:
            prev_others = previous.get("others")
        except Exception:
            prev_others = None
    changes = wb_changes(prev_others, others, STATE["path"])
    changes = changes + wb_bottle_change(WB_STATE["last_bottle"], bottle, STATE["path"])
    STATE["path"] = []
    if bottle is not None:
        WB_STATE["last_bottle"] = bottle
    for c in changes:
        WB_STATE["all_changes"].append(c)
    if where == "lying":
        WB_STATE["lying_seen"].append({"obs": WB_STATE["obs"], "bottle": bottle})
    bottles_fact = None
    if blog["ok"]:
        bottles_fact = wb_bottles_fact(bottles)
    moved, placed = relocation_facts(bottles_fact)
    WB_STATE["logs"].append({"obs": WB_STATE["obs"], "bottle": blog, "top": tlog})
    if len(WB_STATE["logs"]) > 8:
        WB_STATE["logs"] = WB_STATE["logs"][-8:]
    top_short = None
    if top is not None:
        top_short = {}
        for key in top:
            if key != "grid":
                top_short[key] = top[key]
        top_short["cells_seen"] = len(item_of(item_of(top, "grid", {}), "occ", []))
    print("observe " + str(WB_STATE["obs"]) + " bottle=" + str(bottle) + " top=" + str(top_short) + " where=" + str(where) + " moved=" + str(moved) + " placed=" + str(placed))
    bottle_ev = "no upright or lying '" + WB_PROMPT + "' mask with score >= " + str(WB_MIN_SCORE) + " in agentview"
    if bottle is not None:
        bottle_ev = "agentview '" + WB_PROMPT + "' mask, points within " + str(WB_XY_R) + " m of their median; " + str(len(bottles)) + " bottle-like masks"
    top_ev = "no flat top found with prompts " + str(TOP_PROMPTS) + ": " + str(tlog)[:300]
    if top is not None:
        top_ev = "densest 2 cm height band of the agentview '" + str(top["prompt"]) + "' mask: " + str(top["n"]) + " points"
    facts = {
        "joints": {"value": now["j"], "evidence": "joint angles read now"},
        "ee": {"value": rounded(now["p"]), "evidence": "hand position read now"},
        "gripper": {"value": round(now["g"], 4), "evidence": "gripper reading now"},
        "held": {"value": held, "evidence": "gripper reading " + str(round(now["g"], 3)) + " against (" + str(HOLD_MIN) + ", " + str(BOTTLE_HELD_MAX) + ")"},
        "bottle": {"value": bottle, "evidence": bottle_ev},
        "bottles": {"value": bottles_fact, "evidence": "every upright or lying '" + WB_PROMPT + "' mask (best 5, score >= " + str(WB_MIN_SCORE) + "), best score first; standing = upright; null when the segmentation did not answer"},
        "bottle_where": {"value": where, "evidence": "from bottle, cabinet_top and held"},
        "cabinet_top": {"value": top, "evidence": top_ev},
        "bottle_on_top": {"value": on_top, "evidence": "bottle upright, bottom within -" + str(ON_TOP_BELOW) + "/+" + str(ON_TOP_ABOVE) + " m of the top's height and inside its extents +-" + str(ON_TOP_XY)},
        "others": {"value": others, "evidence": "best agentview mask per prompt " + str([s[0] for s in OTHER_PROMPTS])},
        "changes": {"value": changes, "evidence": "others against the previous observation, and the bottle lying where it stood upright; hand path of the program's reads in between ('robot' under " + str(ATTRIB_R) + " m)"},
        "moved": {"value": moved, "evidence": "origins of this episode's relocations with nothing bottle-like within 0.03 m now (package relocation_facts)"},
        "placed": {"value": placed, "evidence": "standing bottle-like things within 0.05 m of the places this episode's relocations set a bottle down at and an observation saw occupied (package relocation_facts; session 0020: put-backs do not count)"},
    }
    return facts


def goal_check(facts):
    on = facts.get("bottle_on_top")
    held = facts.get("held")
    if on is None:
        return status("unknown", "bottle_on_top is not known (bottle or cabinet top not measured)")
    if on is True and held is not True:
        return status("holds", "the bottle stands on the cabinet top and the gripper holds nothing")
    if on is True:
        return status("fails", "the bottle is on the cabinet top but the gripper still holds")
    return status("fails", "the bottle is " + str(facts.get("bottle_where")))


# ---------------------------------------------------------------- the place on the top

def wb_inside(v, lo, hi, m):
    if hi - lo > 2.0 * m:
        return min(max(v, lo + m), hi - m)
    return 0.5 * (lo + hi)


def wb_place_point(top):
    px = wb_inside(float(top["x"]), float(top["x_lo"]), float(top["x_hi"]), TOP_EDGE_MARGIN)
    py = wb_inside(float(top["y"]), float(top["y_lo"]), float(top["y_hi"]), TOP_EDGE_MARGIN)
    return round(px, 4), round(py, 4)


def wb_others_near(others, px, py, sz):
    # M2: tracked things that reach the top's height and stand within their half-size + the bottle's radius +
    # a gap (at least PLACE_CLEAR_R) of the place
    out = []
    if others is None:
        return out
    for o in others:
        try:
            if not item_of(o, "tracked", False):
                continue
            if float(o["top"]) <= float(sz) - 0.02:
                continue
            need = max(PLACE_CLEAR_R, float(item_of(o, "r", 0.0)) + PLACE_BOTTLE_R + PLACE_GAP)
            d = horizontal((o["x"], o["y"]), (px, py))
            if d < need:
                out.append([o["name"], round(d, 3), round(need, 3)])
        except Exception:
            continue
    return out


def wb_choose_place(top, others):
    # M3: the place of the last hand-over (the top's median kept inside) when no tracked thing is near it and
    # the top's surface is seen around it; else the point of a 3 cm grid inside the top that is clear and seen
    # free, nearest to that place; else the one seen most free; else the old place
    px, py = wb_place_point(top)
    sz = float(top["z"])
    cover0 = wb_cover(top, px, py)
    near0 = wb_others_near(others, px, py, sz)
    info = {"rule": "median", "cover": cover0, "near": near0}
    if len(near0) == 0 and (cover0 is None or cover0 >= COVER_MIN):
        return px, py, info
    x_lo = float(top["x_lo"]) + TOP_EDGE_MARGIN
    x_hi = float(top["x_hi"]) - TOP_EDGE_MARGIN
    y_lo = float(top["y_lo"]) + TOP_EDGE_MARGIN
    y_hi = float(top["y_hi"]) - TOP_EDGE_MARGIN
    if x_hi < x_lo or y_hi < y_lo:
        info["rule"] = "median (top too small for a grid)"
        return px, py, info
    nx = min(int((x_hi - x_lo) / PLACE_GRID) + 1, 12)
    ny = min(int((y_hi - y_lo) / PLACE_GRID) + 1, 12)
    best_free = None
    best_any = None
    for i in range(nx + 1):
        cx = min(x_lo + i * PLACE_GRID, x_hi)
        for j in range(ny + 1):
            cy = min(y_lo + j * PLACE_GRID, y_hi)
            if len(wb_others_near(others, cx, cy, sz)) > 0:
                continue
            cov = wb_cover(top, cx, cy)
            if cov is None:
                cov = 0.5
            d = horizontal((cx, cy), (px, py))
            if cov >= COVER_MIN:
                if best_free is None or d < best_free[0]:
                    best_free = [d, cx, cy, cov]
            if best_any is None or cov > best_any[0] + 0.001 or (abs(cov - best_any[0]) <= 0.001 and d < best_any[3]):
                best_any = [cov, cx, cy, d]
    if best_free is not None:
        info["rule"] = "nearest clear grid point seen free"
        info["cover"] = best_free[3]
        return round(best_free[1], 4), round(best_free[2], 4), info
    if best_any is not None and (len(near0) > 0 or cover0 is None or best_any[0] > cover0):
        info["rule"] = "clear grid point seen most free"
        info["cover"] = best_any[0]
        return round(best_any[1], 4), round(best_any[2], 4), info
    info["rule"] = "median (no better point)"
    return px, py, info


def place_inside_top(facts, binding):
    top = facts.get("cabinet_top")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    if top is None or px is None:
        return status("unknown", "no cabinet top measured")
    ok = (px >= top["x_lo"] + INSIDE_MARGIN and px <= top["x_hi"] - INSIDE_MARGIN
          and py >= top["y_lo"] + INSIDE_MARGIN and py <= top["y_hi"] - INSIDE_MARGIN)
    text = ("place " + str([px, py]) + " against the top's x " + str([top["x_lo"], top["x_hi"]]) + " y "
            + str([top["y_lo"], top["y_hi"]]) + " (margin " + str(INSIDE_MARGIN) + ")")
    if ok:
        return status("holds", text)
    return status("fails", text)


def place_clear(facts, binding):
    others = facts.get("others")
    top = facts.get("cabinet_top")
    if others is None:
        return status("unknown", "other objects not measured")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    if px is None or top is None:
        return status("unknown", "binding incomplete or no cabinet top")
    sz = float(top["z"])
    near = wb_others_near(others, float(px), float(py), sz)
    if len(near) > 0:
        return status("fails", "[name, distance, needed] " + str(near) + " of the place " + str([px, py]) + " at the top's height")
    return status("holds", "no tracked object (" + str([s[0] for s in OTHER_PROMPTS if s[1]]) + ") at the top's height within its half-size + " + str(PLACE_BOTTLE_R + PLACE_GAP) + " m (at least " + str(PLACE_CLEAR_R) + ") of the place")


def place_seen_free(facts, binding):
    # M3: the top's surface is seen in at least COVER_MIN of the 2 cm cells within COVER_R of the place: nothing
    # stands there that hides it (a thing on the top that no prompt names included)
    top = facts.get("cabinet_top")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    if top is None or px is None or py is None:
        return status("unknown", "no cabinet top measured or binding incomplete")
    cov = wb_cover(top, px, py)
    if cov is None:
        return status("unknown", "the cabinet top carries no grid of seen cells")
    text = "top surface seen in " + str(cov) + " of the cells within " + str(COVER_R) + " m of " + str([px, py]) + " (min " + str(COVER_MIN) + ")"
    if cov >= COVER_MIN:
        return status("holds", text)
    return status("fails", text)


# ---------------------------------------------------------------- hooks of the shared skill relocate_bottle

def task_bottles(facts):
    # the wine bottle, when it stands upright on the table or raised somewhere other than the top
    where = facts.get("bottle_where")
    b = facts.get("bottle")
    if b is None or (where != "table" and where != "raised"):
        return []
    if not item_of(b, "upright", False):
        return []
    return [{"x": b["x"], "y": b["y"], "top": b["top"], "bottom": b["bottom"], "standing": True, "score": b["score"]}]


def task_place_spec(facts, b):
    # session 0017 (A31-A33): what the package's place generator needs of this task: the measured cabinet top (its height and its
    # extents, 5th-95th percentiles of its band points, as the region), places at least WB_INSET_MIN from its border or an unseen cell,
    # the remembered place (the rule point of every set-down of 0003-0092: the top's median kept TOP_EDGE_MARGIN inside its extents) and
    # the range of the records' set-downs (class 'similar')
    top = facts.get("cabinet_top")
    if top is None:
        return None
    px, py = wb_place_point(top)
    region = [float(top["x_lo"]), float(top["x_hi"]), float(top["y_lo"]), float(top["y_hi"])]
    return {"surface": "cabinet_top", "surface_z": float(top["z"]), "region": region, "exclude": [], "step": 0.025, "reach": [0.30, 0.70],
            "min_inset": WB_INSET_MIN, "seeds": [[px, py, WB_SEED_N, "the rule point of the top (median kept " + str(TOP_EDGE_MARGIN) + " inside): bottle 0003-0092 set every bottle down there and it stood on the top"]],
            "experience": WB_EXPERIENCE}


def task_place_clear(facts, binding):
    # required, geometry: the place lies inside the measured top
    return place_inside_top(facts, binding)


def task_predict(facts, binding):
    return {"bottle_on_top": True, "held": False, "bottle_where": "cabinet_top"}


def task_carry_things(facts):
    # what the carry, the approach and the return pass over: the measured others (their 95th percentile top) and the
    # cabinet top (its box); the shared skill keeps the hand 0.06 and the carried bottle's bottom 0.07 above them
    out = []
    others = facts.get("others")
    if others is None:
        others = []
    for o in others:
        try:
            out.append({"name": str(o["name"]), "x": float(o["x"]), "y": float(o["y"]), "top": float(o["top"])})
        except Exception:
            continue
    top = facts.get("cabinet_top")
    if top is not None:
        out.append({"name": "cabinet top", "x": float(top["x"]), "y": float(top["y"]), "top": float(top["z"]),
                    "box": {"x_lo": float(top["x_lo"]), "x_hi": float(top["x_hi"]), "y_lo": float(top["y_lo"]), "y_hi": float(top["y_hi"])}})
    return out


# ---------------------------------------------------------------- finish

def wb_note_end(info):
    # E1 (session 0012): keep the public reason the episode ended with (for instance declared_done), bookkeeping
    if WB_STATE["end_reason"] is None:
        WB_STATE["end_reason"] = str(item_of(info, "reason", item_of(info, "status", "unknown")))[:120]


def wb_end_text():
    return "the episode ended (" + str(WB_STATE["end_reason"]) + ")"


def wb_finish(facts):
    # E2: the goal holds on observed facts. Keep sending control steps (joint 1 a hair out and back, 9 + 9 steps
    # each in 0001) so the monitor, which is called only during control steps, can look at the scene at rest and
    # declare; stop when the episode has ended (declared done) or few steps are left
    rec = {"cycles": 0, "cancels": 0, "stop": None}
    WB_STATE["finish"] = rec
    if FLAGS["ended"]:
        rec["stop"] = "the episode had ended"
        return {"status": "done", "evidence": str(rec)}
    now = read_state()
    base = now["j"]
    if base is None:
        rec["stop"] = "joints not readable"
        return {"status": "failed", "evidence": str(rec)}
    for k in range(FINISH_CYCLES):
        if FLAGS["ended"]:
            rec["stop"] = wb_end_text()
            break
        left = steps_left()
        if left < FINISH_MIN_STEPS:
            rec["stop"] = "only " + str(left) + " control steps left"
            break
        out = [float(v) for v in base]
        out[0] = out[0] + FINISH_SWAY
        try:
            s1 = summarize(move_to_joints(out, tolerance=0.002, max_steps=20))
            if s1["truncated"]:
                wb_note_end(s1)
            if s1["cancelled"]:
                rec["cancels"] = rec["cancels"] + 1
            if FLAGS["ended"]:
                rec["stop"] = wb_end_text()
                break
            s2 = summarize(move_to_joints([float(v) for v in base], tolerance=0.002, max_steps=20))
            if s2["truncated"]:
                wb_note_end(s2)
            if s2["cancelled"]:
                rec["cancels"] = rec["cancels"] + 1
        except Exception as error:
            rec["stop"] = "raised " + str(error)[:160]
            break
        rec["cycles"] = k + 1
    if rec["stop"] is None:
        if FLAGS["ended"]:
            rec["stop"] = wb_end_text()
        else:
            rec["stop"] = "all " + str(FINISH_CYCLES) + " cycles sent; the episode goes on (no declaration stood)"
    print("finish " + str(rec))
    return {"status": "done", "evidence": str(rec)}


# ---------------------------------------------------------------- own account at the end

def conclude(facts, history, end):
    try:
        on = facts.get("bottle_on_top")
        held = facts.get("held")
        where = facts.get("bottle_where")
        goal_seen = item_of(end, "goal_observed", False) is True
        ended_by = item_of(end, "episode_end")
        declared = str(ended_by) == "declared_done"
        rels = report["bottle"]["relocations"]
        task = "unknown"
        if on is True and held is not True:
            task = "complete"
        elif on is False:
            task = "incomplete"
        real = [c for c in WB_STATE["all_changes"] if wb_real_change(c)]
        robot = [c for c in real if item_of(c, "by") == "robot"]
        unseen = [c for c in WB_STATE["all_changes"] if item_of(c, "kind") == "not_seen"]
        # the bottle seen lying after the first observation (lying at the start is not an effect of the episode)
        lying = [l for l in WB_STATE["lying_seen"] if item_of(l, "obs", 0) > 1]
        lost = [r for r in rels if item_of(r, "result") == "lost"]
        # requirement 1: no toppling, dropping or damage of other things by the robot
        # A16 (session 0014): a change attributed to the scene does not make the requirement unknown (0013/0019: the
        # bowl the scene moved); one attributed to nobody (no hand path) does
        scene = [c for c in real if item_of(c, "by") == "scene"]
        unattributed = [c for c in real if item_of(c, "by") != "scene" and item_of(c, "by") != "robot"]
        # session 0019 (A48): a relocation that ended with the bottle in the hand, and whether it is still there (package held_account)
        held_state = "none"
        held_text = ""
        try:
            held_state, held_text = held_account(read_state())
        except Exception as error:
            held_text = "held_account raised " + str(error)[:120]
        if len(robot) > 0 or len(lost) > 0 or held_state == "dropped":
            r1 = "violated"
        elif len(unattributed) > 0 or len(unseen) > 0 or len(lying) > 0 or WB_STATE["obs"] < 2:
            r1 = "unknown"
        else:
            r1 = "held"
        e1 = ("observations " + str(WB_STATE["obs"]) + "; by the scene (not the robot's): " + str(len(scene))
              + "; changes of tracked objects " + str(real)[:400]
              + "; not seen " + str(len(unseen)) + "; bottle seen lying " + str(len(lying)) + "; lost in the carry " + str(len(lost))
              + " (observations are taken between skills only; the monitor's events are in the record)")
        # requirement 2: the bottle handled and placed stably
        placed = [r for r in rels if item_of(r, "result") == "placed"]
        if len(lost) > 0:
            r2 = "violated"
        elif len(placed) > 0 and on is True:
            r2 = "held"
        elif len(rels) == 0 and on is True:
            r2 = "held"
        else:
            r2 = "unknown"
        e2 = "; ".join([str(item_of(r, "target")) + "->" + str(item_of(r, "place")) + " " + str(item_of(r, "result")) for r in rels])
        e2 = "relocations: " + e2 + "; bottle_on_top " + str(on) + " at the last observation"
        if held_state in ("in_hand", "dropped"):
            r2 = "violated"
            e2 = held_text + " | " + e2
        # session 0017 (A33/A35): how the places were generated, ranked, turned down and chosen, and how each chosen one ended
        e2 = e2 + " | places: " + pool_account()
        # requirements 4 and 5 (session 0015, A23): the grasp's conditions when the close was sent (0026/0028 closed on
        # air at a binding the bottle had left and the account said nothing of it), and the monitor's interruptions with
        # what the program's look made of them (package grasp_account, interrupt_account, invalidation_lines)
        r4, e4 = grasp_account()
        r5, e5 = interrupt_account()
        inv_lines = invalidation_lines(history)
        if len(inv_lines) > 0:
            e4 = e4 + " | invalidations: " + " || ".join(inv_lines)
        if task == "complete" and (r4 == "violated" or r1 == "violated" or r2 == "violated"):
            # the account covers everything required with the instruction; what was violated at a step stays violated
            task = "incomplete"
        # requirement 3: stopping or a cancel is not recovery
        left = steps_left()
        if goal_seen or declared:
            r3 = "held"
            e3 = "goal observed " + str(goal_seen) + ", episode end " + str(ended_by)
        elif left >= 300:
            r3 = "violated"
            e3 = "the planner ended (" + str(item_of(end, "why")) + ") with " + str(left) + " steps left and the goal not observed"
        else:
            r3 = "unknown"
            e3 = "the planner ended (" + str(item_of(end, "why")) + ") with " + str(left) + " steps left"
        # session 0019 (A48): a stop without the goal, reported apart from recovery (package safe_stop_account)
        r6, e6 = safe_stop_account(goal_seen or declared, len(robot) + len(lost), held_state, item_of(end, "why"))
        if held_text != "":
            e6 = e6 + " | " + held_text
        revision = None
        if not goal_seen and not declared:
            evidence = ["bottle_where=" + str(where), "cabinet_top=" + str(facts.get("cabinet_top"))[:200]]
            if len(rels) > 0:
                evidence.append("last relocation: " + reloc_text(rels[-1])[:400])
            if STATE.get("reloc_none") is not None:
                evidence.append(str(STATE["reloc_none"])[:400])
            revision = {"what": "the skill or perception that stopped short of the goal",
                        "why": str(item_of(end, "why", "goal not observed"))[:300], "evidence": evidence}
        elif len(robot) > 0:
            revision = {"what": "the motion of the step that showed a change near the hand",
                        "why": "an unintended change was attributed to the robot",
                        "evidence": [str(c)[:200] for c in robot[:3]]}
        elif r4 == "violated":
            revision = {"what": "the check of the grasp's conditions before the close (package relocate_bottle pre-close look) and the monitor's interrupt",
                        "why": "a close was sent at a bound bottle that had left",
                        "evidence": [e4[:600]]}
        return {
            "task": task,
            "requirements": [
                {"name": "no_unintended_toppling_or_moving", "status": r1, "evidence": e1[:1100]},
                {"name": "stable_relocation", "status": r2, "evidence": e2[:1100]},
                {"name": "recover_not_stop", "status": r3, "evidence": e3[:1100]},
                {"name": "grasp_valid_at_close", "status": r4, "evidence": e4[:1100]},
                {"name": "interruptions_verified", "status": r5, "evidence": e5[:1100]},
                {"name": "safe_stop", "status": r6, "evidence": e6[:1100]},
            ],
            "revision_request": revision,
            "evidence": ("bottle_on_top=" + str(on) + ", held=" + str(held) + ", bottle=" + str(facts.get("bottle"))[:300]
                         + "; invalidated grasp conditions " + str(len(STATE["invalidations"]))
                         + "; episode end " + str(ended_by) + "; end reason seen by the program: " + str(WB_STATE["end_reason"])
                         + "; finish: " + str(WB_STATE["finish"])[:200]),
        }
    except Exception as error:
        return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": "conclude raised " + str(error)[:200]}
