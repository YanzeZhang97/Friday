import math

# Task: "Put the wine bottle on the top of the drawer" (libero_goal_swap task 2, run.json of 0001).
# The package standing_bottle_relocation is loaded before this file. Names used from it unchanged:
# note, rounded, quantile, yawed_down, quat_angle_deg, distance, horizontal, par, item_of, status, past,
# steps_left, read_state, summarize, segment_list, joint_margin, ik_cached, path_dist, seg_dist, score_key,
# STATE, FLAGS, FRAME, GRASP_Q, HOLD_MIN, BOTTLE_HELD_MAX, OPEN_MIN, BOTTLE_VIEW_BIAS_X,
# BOTTLE_GRIP_BELOW_TOP, BOTTLE_CARRY_LIFT, MERGE_TOL, ATTRIB_R.
# Nothing here runs when the file is loaded; the planner is the only entry.

SKILL = "place_bottle_on_cabinet"
CAM = "agentview"
CANCEL_REASON = "monitor_cancel"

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
# M2 (changes.md): a tracked thing keeps the place free by its own measured half-size plus the bottle's
# radius and a gap (the bowl of 0002 measured about 0.15 m across; the bottle spread 0.016-0.029 m)
PLACE_BOTTLE_R = 0.04
PLACE_GAP = 0.02
# M3 (changes.md): the top's surface seen around the place. 2 cm cells of the top's band points; a place
# counts as seen free when at least COVER_MIN of the cells within COVER_R of it hold top points
COVER_CELL = 0.02
COVER_R = 0.04
COVER_MIN = 0.6
PLACE_GRID = 0.03

# motion
CARRY_ABOVE = 0.07
CARRY_PATH_R = 0.10
CARRY_MIN_Z = 0.30
PLACE_ABOVE = 0.04
PLACE_PRESS = 0.012
PLACE_STEP = 0.012
PLACE_STEPS = 5
PLACE_BLOCKED = 0.006
RISE_ABOVE = 0.10
SAFE_Z = 0.26
CLEAR_ABOVE = 0.06
CLEAR_BOX_M = 0.08
IK_MARGIN_MIN = 0.10
MIN_STEPS_FULL = 900
MIN_STEPS_IN_HAND = 500
# E2 (changes.md): finish keeps sending control steps (one joint a hair out and back, as the look-only
# program of 0001 did: 9 + 9 steps) so that the monitor can look at the scene at rest and declare
FINISH_CYCLES = 8
FINISH_SWAY = 0.01
FINISH_MIN_STEPS = 40

WB_STATE = {
    "obs": 0,
    "grasp": None,
    "cancel": None,
    "moves": [],
    "grips": [],
    "runs": [],
    "all_changes": [],
    "lying_seen": [],
    "logs": [],
    "end_reason": None,
    "finish": None,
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
    if held and WB_STATE["grasp"] is not None:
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


def wb_real_change(c):
    kind = str(item_of(c, "kind", ""))
    return ("moved" in kind) or ("height" in kind)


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
    STATE["path"] = []
    for c in changes:
        WB_STATE["all_changes"].append(c)
    if where == "lying":
        WB_STATE["lying_seen"].append({"obs": WB_STATE["obs"], "bottle": bottle})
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
    print("observe " + str(WB_STATE["obs"]) + " bottle=" + str(bottle) + " top=" + str(top_short) + " where=" + str(where))
    bottle_ev = "no upright or lying '" + WB_PROMPT + "' mask with score >= " + str(WB_MIN_SCORE) + " in agentview"
    if bottle is not None:
        bottle_ev = "agentview '" + WB_PROMPT + "' mask, points within " + str(WB_XY_R) + " m of their median; " + str(len(bottles)) + " bottle-like masks"
    top_ev = "no flat top found with prompts " + str(TOP_PROMPTS) + ": " + str(tlog)[:300]
    if top is not None:
        top_ev = "densest 2 cm height band of the agentview '" + str(top["prompt"]) + "' mask: " + str(top["n"]) + " points"
    return {
        "joints": {"value": now["j"], "evidence": "joint angles read now"},
        "ee": {"value": rounded(now["p"]), "evidence": "hand position read now"},
        "gripper": {"value": round(now["g"], 4), "evidence": "gripper reading now"},
        "held": {"value": held, "evidence": "gripper reading " + str(round(now["g"], 3)) + " against (" + str(HOLD_MIN) + ", " + str(BOTTLE_HELD_MAX) + ")"},
        "bottle": {"value": bottle, "evidence": bottle_ev},
        "bottle_where": {"value": where, "evidence": "from bottle, cabinet_top and held"},
        "cabinet_top": {"value": top, "evidence": top_ev},
        "bottle_on_top": {"value": on_top, "evidence": "bottle upright, bottom within -" + str(ON_TOP_BELOW) + "/+" + str(ON_TOP_ABOVE) + " m of the top's height and inside its extents +-" + str(ON_TOP_XY)},
        "others": {"value": others, "evidence": "best agentview mask per prompt " + str([s[0] for s in OTHER_PROMPTS])},
        "changes": {"value": changes, "evidence": "others against the previous observation; hand path of the program's reads in between"},
    }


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


# ---------------------------------------------------------------- binding helpers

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


def wb_carry_z(sz, gd, base_z, a, b, others):
    need = sz
    for o in others:
        try:
            if float(o["top"]) > need and seg_dist((o["x"], o["y"]), a, b) <= CARRY_PATH_R:
                need = float(o["top"])
        except Exception:
            continue
    return round(max(need + CARRY_ABOVE + gd, base_z, CARRY_MIN_Z), 4)


def wb_clear_z(facts, a, b):
    # the hand height that passes CLEAR_ABOVE over the cabinet top (when the straight path a-b comes within
    # CLEAR_BOX_M of its extents) and over every measured other object within CARRY_PATH_R of the path; 0 if none
    need = None
    top = None
    others = []
    try:
        top = facts.get("cabinet_top")
        others = facts.get("others", [])
    except Exception:
        top = None
        others = []
    if others is None:
        others = []
    if top is not None:
        m = CLEAR_BOX_M
        for k in range(11):
            f = k / 10.0
            sx = a[0] + f * (b[0] - a[0])
            sy = a[1] + f * (b[1] - a[1])
            if sx >= top["x_lo"] - m and sx <= top["x_hi"] + m and sy >= top["y_lo"] - m and sy <= top["y_hi"] + m:
                need = float(top["z"])
                break
    for o in others:
        try:
            if seg_dist((o["x"], o["y"]), a, b) <= CARRY_PATH_R:
                if need is None or float(o["top"]) > need:
                    need = float(o["top"])
        except Exception:
            continue
    if need is None:
        return 0.0
    return need + CLEAR_ABOVE


def wb_ik_margin(x, y, grip_z, carry, px, py, place_z, yaw, seed, in_hand):
    q = yawed_down(yaw)
    poses = []
    if not in_hand:
        poses.append(["neck grasp", (x, y, grip_z)])
    poses.append(["lift", (x, y, carry)])
    poses.append(["carry end", (px, py, carry)])
    poses.append(["place", (px, py, place_z)])
    margin = None
    s = seed
    names = []
    for item in poses:
        j = ik_cached(item[1], q, s)
        if j is None:
            return None, "no IK answer at the " + item[0] + " " + str(rounded(item[1])) + " yaw " + str(yaw)
        m = joint_margin(j)
        if margin is None or m < margin:
            margin = m
        s = j
        names.append(item[0])
    return round(margin, 3), "IK at " + ", ".join(names) + " (yaw " + str(yaw) + ")"


def wb_binding(roles, x, y, btop, bottom, px, py, sz, yaw, carry, dz, in_hand, evidence):
    return {
        "roles": roles,
        "parameters": {
            "x": round(float(x), 4),
            "y": round(float(y), 4),
            "top": round(float(btop), 4),
            "bottom": round(float(bottom), 4),
            "place_x": round(float(px), 4),
            "place_y": round(float(py), 4),
            "surface_z": round(float(sz), 4),
            "yaw": float(yaw),
            "carry_z": round(float(carry), 4),
            "grip_dz": round(float(dz), 4),
            "in_hand": int(in_hand),
        },
        "evidence": evidence,
    }


def place_candidates(facts, limit, history):
    top = facts.get("cabinet_top")
    if top is None:
        return []
    where = facts.get("bottle_where")
    bottle = facts.get("bottle")
    seed = facts.get("joints")
    ee = facts.get("ee")
    others = facts.get("others", [])
    if others is None:
        others = []
    sz = float(top["z"])
    try:
        px, py, pinfo = wb_choose_place(top, others)
    except Exception as error:
        px, py = wb_place_point(top)
        pinfo = {"rule": "median (choice raised " + str(error)[:80] + ")"}
    place_text = "; place " + str([px, py]) + " by " + str(pinfo)[:200]
    if where == "in_hand":
        grasp = WB_STATE["grasp"]
        if grasp is None or ee is None:
            return []
        gd = float(grasp["grip_above_bottom"])
        carry = wb_carry_z(sz, gd, 0.0, (ee[0], ee[1]), (px, py), others)
        roles = {"bottle": "held in the hand since this episode's grasp", "surface": "cabinet_top"}
        return [wb_binding(roles, ee[0], ee[1], grasp["top"], grasp["bottom"], px, py, sz, grasp["yaw"], carry, 0.0, 1,
                           "bottle held (gripper reading in the hold range)" + place_text)][:limit]
    if bottle is None or (where != "table" and where != "raised"):
        return []
    if not bottle["upright"]:
        return []
    x = float(bottle["x"])
    y = float(bottle["y"])
    btop = float(bottle["top"])
    bottom = float(bottle["bottom"])
    prior = past(history, SKILL)
    last_bad_yaw = None
    for item in prior:
        if item["bad"]:
            try:
                last_bad_yaw = float(item["params"]["yaw"])
            except Exception:
                last_bad_yaw = None
    dz = BOTTLE_GRIP_BELOW_TOP
    grip_z = btop - dz
    gd = grip_z - bottom
    carry = wb_carry_z(sz, gd, grip_z + BOTTLE_CARRY_LIFT, (x, y), (px, py), others)
    place_z = sz + gd
    opts = []
    for yaw in (90.0, -90.0):
        m, text = wb_ik_margin(x, y, grip_z, carry, px, py, place_z, yaw, seed, False)
        opts.append([yaw, m, text])
    order = [opts[0], opts[1]]
    if opts[0][1] is None and opts[1][1] is not None:
        order = [opts[1], opts[0]]
    elif opts[0][1] is not None and opts[1][1] is not None and opts[1][1] > opts[0][1] + 0.05:
        order = [opts[1], opts[0]]
    if last_bad_yaw is not None and order[0][0] == last_bad_yaw and order[1][1] is not None:
        order = [order[1], order[0]]
    roles = {"bottle": "bottle", "surface": "cabinet_top"}
    out = []
    first = order[0]
    out.append(wb_binding(roles, x, y, btop, bottom, px, py, sz, first[0], carry, dz, 0,
                          "neck grasp " + str(dz) + " m below the measured top; " + str(first[2]) + " margin " + str(first[1]) + place_text))
    if order[1][1] is not None:
        out.append(wb_binding(roles, x, y, btop, bottom, px, py, sz, order[1][0], carry, dz, 0,
                              "the other hand turn; " + str(order[1][2]) + " margin " + str(order[1][1]) + place_text))
    dz2 = dz + 0.008
    gd2 = btop - dz2 - bottom
    carry2 = wb_carry_z(sz, gd2, btop - dz2 + BOTTLE_CARRY_LIFT, (x, y), (px, py), others)
    out.append(wb_binding(roles, x, y, btop, bottom, px, py, sz, first[0], carry2, dz2, 0,
                          "neck grasp 8 mm lower (the package's second attempt), " + str(first[2]) + place_text))
    return out[:limit]


# ---------------------------------------------------------------- conditions and effects

def wb_params(binding):
    p = {}
    for key in ("x", "y", "top", "bottom", "place_x", "place_y", "surface_z", "yaw", "carry_z", "grip_dz", "in_hand"):
        p[key] = par(binding, key)
    return p


def place_reachable(facts, binding):
    p = wb_params(binding)
    if p["x"] is None or p["place_x"] is None or p["surface_z"] is None:
        return status("unknown", "binding incomplete")
    in_hand = int(p["in_hand"]) == 1
    if in_hand:
        grasp = WB_STATE["grasp"]
        if grasp is None:
            return status("unknown", "no grasp record for the held bottle")
        gd = float(grasp["grip_above_bottom"])
        grip_z = 0.0
    else:
        grip_z = float(p["top"]) - float(p["grip_dz"])
        gd = grip_z - float(p["bottom"])
    place_z = float(p["surface_z"]) + gd
    margin, text = wb_ik_margin(float(p["x"]), float(p["y"]), grip_z, float(p["carry_z"]), float(p["place_x"]),
                                float(p["place_y"]), place_z, float(p["yaw"]), facts.get("joints"), in_hand)
    if margin is None:
        return status("fails", text)
    if margin <= IK_MARGIN_MIN:
        return status("fails", text + "; joint-limit margin " + str(margin) + " rad <= " + str(IK_MARGIN_MIN))
    return status("holds", text + "; joint-limit margin " + str(margin) + " rad")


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


def bottle_upright(facts, binding):
    if par(binding, "in_hand", 0) == 1:
        return status("holds", "held in the hand since the grasp of this episode")
    bottle = facts.get("bottle")
    if bottle is None:
        return status("unknown", "no bottle seen")
    d = horizontal((bottle["x"], bottle["y"]), (par(binding, "x", 0.0), par(binding, "y", 0.0)))
    if d > 0.03:
        return status("unknown", "the bound bottle is " + str(round(d, 3)) + " m from the bottle seen")
    if bottle["upright"]:
        return status("holds", "upright, height " + str(bottle["height"]) + " m, bottom " + str(bottle["bottom"]))
    return status("fails", "not upright: height " + str(bottle["height"]) + ", spread " + str(bottle["spread"]))


def place_clear(facts, binding):
    others = facts.get("others")
    if others is None:
        return status("unknown", "other objects not measured")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    sz = par(binding, "surface_z")
    if px is None or sz is None:
        return status("unknown", "binding incomplete")
    near = wb_others_near(others, float(px), float(py), float(sz))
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


def place_predict(facts, binding):
    return {"bottle_on_top": True, "held": False, "bottle_where": "cabinet_top"}


def place_completion(before, after, binding):
    on = after.get("bottle_on_top")
    bottle = after.get("bottle")
    if on is None:
        return status("unknown", "bottle_on_top not observed after the skill")
    if on is True:
        return status("holds", "bottle seen upright on the cabinet top: " + str(bottle))
    return status("fails", "bottle is " + str(after.get("bottle_where")) + ": " + str(bottle))


def place_deviation(before, after, binding):
    out = []
    for c in after.get("changes", []):
        if wb_real_change(c):
            out.append({"what": str(c["name"]) + " " + str(c["kind"]) + " (attributed: " + str(c["by"]) + ")",
                        "evidence": "from " + str(c["from"]) + " to " + str(c["to"]) + ", shift " + str(item_of(c, "shift")) + " m, height change " + str(item_of(c, "dh")) + " m, hand path " + str(item_of(c, "hand_d")) + " m"})
    if after.get("bottle_where") == "lying":
        out.append({"what": "the wine bottle lies", "evidence": str(after.get("bottle"))})
    return out


# ---------------------------------------------------------------- motion

def wb_move(label, position, quat, tries=2, max_steps=150, pos_tol=0.01, ang_tol=5.0, tolerance=0.01, firm=False):
    # like the package's move, but a monitor cancel stops it (and every later non-firm motion of the skill);
    # a firm move (release, retreat, return) ignores cancels and tries again
    target = tuple([float(v) for v in position])
    orientation = tuple([float(v) for v in quat])
    entry = {"label": label, "target": rounded(target), "tries": [], "reached": False}
    best = None
    now = None
    for attempt in range(tries):
        if FLAGS["ended"]:
            entry["skipped"] = "episode ended"
            break
        if (not firm) and WB_STATE["cancel"] is not None:
            entry["skipped"] = "cancelled before"
            break
        try:
            result = move_to_pose(Pose(target, orientation, FRAME["base"]), tolerance=tolerance, max_steps=max_steps)
        except Exception as error:
            entry["error"] = str(error)[:160]
            break
        info = summarize(result)
        if info["truncated"]:
            wb_note_end(info)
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
        if info["cancelled"]:
            if not firm:
                WB_STATE["cancel"] = item_of(info, "monitor_request", "cancelled")
                break
            entry["cancels_ignored"] = entry.get("cancels_ignored", 0) + 1
            continue
        score = pos_err + 0.002 * ang_err
        if best is not None and best - score < 0.002:
            entry["stalled"] = True
            break
        best = score
    if now is None:
        now = read_state()
    WB_STATE["moves"].append(entry)
    if len(WB_STATE["moves"]) > 80:
        WB_STATE["moves"] = WB_STATE["moves"][-80:]
    print("move " + label + " reached=" + str(entry["reached"]) + " tries=" + str(len(entry["tries"])) + " at=" + str(rounded(now["p"])) + " grip=" + str(round(now["g"], 3)))
    return entry["reached"], now


def wb_grip(label, kind, firm=False):
    info = {"label": label, "kind": kind}
    if FLAGS["ended"]:
        info["skipped"] = "episode ended"
        WB_STATE["grips"].append(info)
        return read_state()
    if (not firm) and WB_STATE["cancel"] is not None:
        info["skipped"] = "cancelled before"
        WB_STATE["grips"].append(info)
        return read_state()
    for attempt in range(2):
        try:
            if kind == "open":
                result = open_gripper()
            else:
                result = close_gripper()
            s = summarize(result)
        except Exception as error:
            info["error"] = str(error)[:160]
            break
        info["result"] = s
        if s["truncated"]:
            wb_note_end(s)
        if s["cancelled"]:
            if firm and not FLAGS["ended"]:
                continue
            WB_STATE["cancel"] = item_of(s, "monitor_request", "cancelled")
        break
    now = read_state()
    info["reading"] = round(now["g"], 3)
    WB_STATE["grips"].append(info)
    print("gripper " + label + " " + kind + " reading=" + str(round(now["g"], 3)))
    return now


def wb_cancelled():
    return WB_STATE["cancel"] is not None


def wb_note_end(info):
    # E1 (changes.md): keep the public reason the episode ended with (for instance declared_done), bookkeeping
    if WB_STATE["end_reason"] is None:
        WB_STATE["end_reason"] = str(item_of(info, "reason", item_of(info, "status", "unknown")))[:120]


def wb_end_text():
    return "the episode ended (" + str(WB_STATE["end_reason"]) + ")"


def wb_grasp(x, y, btop, bottom, dz, gq, yaw, rec, facts):
    out = {"result": "aborted", "x": x, "y": y, "gd": 0.0, "bottom": bottom, "top": btop}
    rec["phase"] = "approach"
    now = read_state()
    if now["p"][2] < btop + 0.05:
        ok, now = wb_move("rise-first", (now["p"][0], now["p"][1], btop + 0.08), now["q"], 2, 120, 0.015, 8.0, 0.01, False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
    # pass high over the cabinet top or a measured object between the hand and the bottle
    clear_z = wb_clear_z(facts, (now["p"][0], now["p"][1]), (x, y))
    rec["approach_clear_z"] = round(clear_z, 4)
    if clear_z > btop + 0.085:
        z_over = max(clear_z, now["p"][2])
        if now["p"][2] < clear_z:
            wb_move("clear-up", (now["p"][0], now["p"][1], clear_z), now["q"], 2, 150, 0.015, 8.0, 0.01, False)
        wb_move("clear-over", (x, y, z_over), gq, 3, 200, 0.015, 6.0, 0.01, False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
    for attempt in range(2):
        if FLAGS["ended"]:
            out["result"] = "ended"
            return out
        z_grip = btop - dz - 0.008 * attempt
        info = {"attempt": attempt, "xy": rounded((x, y)), "z_grip": round(z_grip, 4)}
        rec["tries"].append(info)
        wb_grip("open-" + str(attempt), "open", False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
        ok, now = wb_move("pre-" + str(attempt), (x, y, btop + 0.08), gq, 3, 200, 0.010, 4.0, 0.01, False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
        if not ok:
            info["stop"] = "pre-grasp not reached"
            return out
        wb_move("near-" + str(attempt), (x, y, btop + 0.02), gq, 2, 120, 0.008, 4.0, 0.005, False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
        ok, now = wb_move("at-" + str(attempt), (x, y, z_grip), gq, 2, 120, 0.008, 4.0, 0.003, False)
        if wb_cancelled():
            out["result"] = "cancelled"
            return out
        xy_err = horizontal(now["p"], (x, y))
        info["xy_err"] = round(xy_err, 4)
        info["z_at"] = round(now["p"][2], 4)
        if xy_err > 0.015 or abs(now["p"][2] - z_grip) > 0.012:
            info["stop"] = "grasp pose not reached"
            wb_move("up-" + str(attempt), (x, y, btop + 0.08), gq, 2, 150, 0.015, 6.0, 0.01, True)
            return out
        now = wb_grip("grip-" + str(attempt), "close", False)
        info["reading"] = round(now["g"], 3)
        z_meas = now["p"][2]
        held = now["g"] > HOLD_MIN and now["g"] < BOTTLE_HELD_MAX
        if held:
            WB_STATE["grasp"] = {"grip_above_bottom": round(z_meas - bottom, 4), "bottom": bottom, "top": btop, "yaw": yaw}
        if wb_cancelled():
            out["result"] = "cancelled"
            out["gd"] = z_meas - bottom
            return out
        if held:
            ok, now = wb_move("lift1-" + str(attempt), (x, y, z_meas + 0.02), gq, 2, 80, 0.008, 6.0, 0.01, False)
            info["reading_lift1"] = round(now["g"], 3)
            if wb_cancelled():
                out["result"] = "cancelled"
                out["gd"] = z_meas - bottom
                return out
            held = now["g"] > HOLD_MIN
            if not held:
                info["stop"] = "slipped in the first 2 cm"
                WB_STATE["grasp"] = None
        else:
            info["stop"] = "missed (reading " + str(round(now["g"], 3)) + ")"
        if held:
            out["result"] = "held"
            out["x"] = x
            out["y"] = y
            out["gd"] = z_meas - bottom
            out["bottom"] = bottom
            out["top"] = btop
            return out
        wb_grip("reopen-" + str(attempt), "open", True)
        wb_move("up-" + str(attempt), (x, y, btop + 0.08), gq, 2, 150, 0.015, 6.0, 0.01, True)
        if attempt == 0 and not FLAGS["ended"]:
            seen, log = wb_bottle_scan("retry")
            again = None
            for b in seen:
                if again is None and b["upright"] and horizontal((b["x"], b["y"]), (x, y)) <= 0.04:
                    again = b
            if again is None:
                info["retry"] = "bottle not seen upright within 0.04 m"
                out["result"] = "missed"
                return out
            # as the package's relocate_bottle: only x, y are taken again (the hand above the bottle can hide its top)
            info["retry_xy"] = [again["x"], again["y"]]
            x = float(again["x"])
            y = float(again["y"])
            continue
        out["result"] = "missed"
        return out
    out["result"] = "missed"
    return out


def wb_pick_and_place(facts, p, rec):
    yaw = float(p["yaw"])
    gq = yawed_down(yaw)
    GRASP_Q["q"] = gq
    GRASP_Q["yaw"] = yaw
    x = float(p["x"])
    y = float(p["y"])
    px = float(p["place_x"])
    py = float(p["place_y"])
    sz = float(p["surface_z"])
    carry_plan = float(p["carry_z"])
    if int(p["in_hand"]) == 1:
        grasp = WB_STATE["grasp"]
        if grasp is None:
            rec["stop"] = "no grasp record"
            return "aborted"
        now = read_state()
        if now["g"] <= HOLD_MIN:
            rec["stop"] = "nothing held"
            return "lost"
        gd = float(grasp["grip_above_bottom"])
        x = now["p"][0]
        y = now["p"][1]
    else:
        got = wb_grasp(x, y, float(p["top"]), float(p["bottom"]), float(p["grip_dz"]), gq, yaw, rec, facts)
        if got["result"] != "held":
            return got["result"]
        x = got["x"]
        y = got["y"]
        gd = got["gd"]
    # carry: straight up, then in three legs at a height that passes the bottle's bottom CARRY_ABOVE over the top
    carry = max(carry_plan, sz + CARRY_ABOVE + gd)
    rec["carry_z"] = round(carry, 4)
    rec["grip_above_bottom"] = round(gd, 4)
    rec["phase"] = "carry"
    legs = [["lift2", [x, y, carry]]]
    for k in (1, 2, 3):
        f = k / 3.0
        legs.append(["carry-" + str(k), [x + f * (px - x), y + f * (py - y), carry]])
    for leg in legs:
        ok, now = wb_move(leg[0], leg[1], gq, 2, 200, 0.015, 6.0, 0.01, False)
        if FLAGS["ended"]:
            return "ended"
        if now["g"] <= HOLD_MIN:
            rec["lost_at"] = leg[0]
            rec["lost_reading"] = round(now["g"], 3)
            WB_STATE["grasp"] = None
            wb_grip("open-after-loss", "open", True)
            return "lost"
        if wb_cancelled():
            return "cancelled"
    now = read_state()
    if horizontal(now["p"], (px, py)) > 0.02:
        ok, now = wb_move("carry-fix", (px, py, carry), gq, 2, 150, 0.010, 6.0, 0.01, False)
        if wb_cancelled():
            return "cancelled"
    if horizontal(now["p"], (px, py)) > 0.03:
        rec["stop"] = "not above the place: " + str(rounded(now["p"]))
        return "aborted"
    # set down: from PLACE_ABOVE over the expected contact, step down until the hand stops short of its target
    rec["phase"] = "place"
    z_contact = sz + gd
    rec["z_contact_expected"] = round(z_contact, 4)
    ok, now = wb_move("place-high", (px, py, z_contact + PLACE_ABOVE), gq, 2, 150, 0.010, 6.0, 0.01, False)
    if FLAGS["ended"]:
        return "ended"
    if wb_cancelled():
        return "cancelled"
    if now["g"] <= HOLD_MIN:
        rec["lost_at"] = "place-high"
        WB_STATE["grasp"] = None
        wb_grip("open-after-loss", "open", True)
        return "lost"
    blocked = False
    target = z_contact
    for k in range(PLACE_STEPS):
        target = z_contact - PLACE_PRESS - PLACE_STEP * k
        steps = 50
        if k == 0:
            steps = 80
        ok, now = wb_move("place-down-" + str(k), (px, py, target), gq, 2, steps, 0.004, 8.0, 0.003, True)
        if FLAGS["ended"]:
            return "ended"
        if now["p"][2] - target > PLACE_BLOCKED:
            blocked = True
            break
    rec["blocked"] = blocked
    rec["place_at"] = rounded(now["p"])
    rec["short_of_target"] = round(now["p"][2] - target, 4)
    rec["bottom_at_release"] = round(now["p"][2] - gd, 4)
    if not blocked:
        rec["stop"] = "no contact down to bottom z " + str(round(target - gd, 4))
        wb_move("place-abort-up", (px, py, carry), gq, 2, 150, 0.015, 6.0, 0.01, True)
        return "aborted"
    rec["phase"] = "release"
    # stop pressing before the fingers open: target the height where the hand stopped
    ok, now = wb_move("place-ease", (px, py, now["p"][2] + 0.001), gq, 1, 15, 0.004, 8.0, 0.003, True)
    rec["reading_before_release"] = round(now["g"], 3)
    now = wb_grip("release", "open", True)
    if now["g"] < OPEN_MIN:
        now = wb_grip("release-2", "open", True)
    rec["release_reading"] = round(now["g"], 3)
    WB_STATE["grasp"] = None
    rise = max(carry, now["p"][2] + RISE_ABOVE)
    wb_move("clear", (px, py, rise), gq, 2, 150, 0.015, 6.0, 0.01, True)
    return "placed"


def wb_after_cancel(rec):
    now = read_state()
    holding = now["g"] > HOLD_MIN and now["g"] < BOTTLE_HELD_MAX
    rec["after_cancel"] = {"at": rounded(now["p"]), "grip": round(now["g"], 3), "holding": holding}
    if not holding and now["g"] < OPEN_MIN:
        now = wb_grip("cancel-open", "open", True)
    if now["p"][2] < SAFE_Z:
        wb_move("cancel-rise", (now["p"][0], now["p"][1], SAFE_Z + 0.02), now["q"], 2, 120, 0.015, 8.0, 0.01, True)


def wb_return_home(rec, facts):
    start = STATE["start"]
    if start is None or FLAGS["ended"]:
        return
    rec["phase"] = "return"
    now = read_state()
    holding = now["g"] > HOLD_MIN and now["g"] < BOTTLE_HELD_MAX
    sp = start["p"]
    if now["p"][2] < SAFE_Z - 0.01:
        ok, now = wb_move("home-up", (now["p"][0], now["p"][1], SAFE_Z), now["q"], 2, 120, 0.015, 8.0, 0.01, True)
    zup = max(now["p"][2], float(sp[2]))
    clear_z = wb_clear_z(facts, (now["p"][0], now["p"][1]), (sp[0], sp[1]))
    if clear_z > zup:
        ok, now = wb_move("home-clear-up", (now["p"][0], now["p"][1], clear_z), now["q"], 2, 150, 0.015, 8.0, 0.01, True)
        zup = max(clear_z, now["p"][2])
    if holding:
        # with the bottle still held: wait above the start, high, so that the next look sees the scene
        wb_move("home-above-held", (sp[0], sp[1], max(zup, 0.40)), now["q"], 3, 250, 0.015, 8.0, 0.01, True)
        return
    wb_move("home-above", (sp[0], sp[1], zup), start["q"], 3, 250, 0.015, 6.0, 0.01, True)
    wb_move("home", sp, start["q"], 2, 150, 0.008, 4.0, 0.01, True)
    if start["j_raw"] is None or FLAGS["ended"]:
        return
    info = {"label": "home-joints"}
    try:
        result = move_to_joints(start["j_raw"], tolerance=0.01, max_steps=150)
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)[:160]
    WB_STATE["moves"].append(info)


def wb_run_text(rec):
    keys = ("result", "phase", "stop", "tries", "carry_z", "grip_above_bottom", "z_contact_expected", "blocked",
            "short_of_target", "bottom_at_release", "release_reading", "lost_at", "after_cancel", "error")
    parts = []
    for key in keys:
        if key in rec:
            parts.append(key + "=" + str(rec[key]))
    return "; ".join(parts)[:1000]


def place_execute(facts, binding):
    WB_STATE["cancel"] = None
    p = wb_params(binding)
    rec = {"params": p, "phase": "start", "result": "aborted", "tries": [], "steps_left": steps_left()}
    WB_STATE["runs"].append(rec)
    need = MIN_STEPS_FULL
    if p["in_hand"] == 1:
        need = MIN_STEPS_IN_HAND
    if rec["steps_left"] < need:
        rec["result"] = "not started"
        return {"status": "failed", "evidence": "only " + str(rec["steps_left"]) + " control steps left, " + str(need) + " needed"}
    result = "aborted"
    try:
        result = wb_pick_and_place(facts, p, rec)
    except Exception as error:
        rec["error"] = str(error)[:200]
        result = "error"
    rec["result"] = result
    cancel = WB_STATE["cancel"]
    if FLAGS["ended"]:
        # E1: the bottle was set down and released before the end (for instance a declare_done after the release)
        if result == "placed":
            return {"status": "done", "evidence": "placed and released; " + wb_end_text() + " before the return; " + wb_run_text(rec)}
        return {"status": "failed", "evidence": wb_end_text() + " during " + str(rec["phase"]) + "; " + wb_run_text(rec)}
    if result == "cancelled":
        wb_after_cancel(rec)
    wb_return_home(rec, facts)
    print("place run " + wb_run_text(rec))
    if FLAGS["ended"]:
        if result == "placed":
            return {"status": "done", "evidence": "placed and released; " + wb_end_text() + " during the return; " + wb_run_text(rec)}
        return {"status": "failed", "evidence": wb_end_text() + " during the return; " + wb_run_text(rec)}
    if result == "placed":
        return {"status": "done", "evidence": wb_run_text(rec)}
    if result == "cancelled":
        return {"status": "cancelled", "reason": CANCEL_REASON, "evidence": "monitor: " + str(cancel)[:200] + "; " + wb_run_text(rec)}
    return {"status": "failed", "evidence": wb_run_text(rec)}


# ---------------------------------------------------------------- finish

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
        task = "unknown"
        if on is True and held is not True:
            task = "complete"
        elif on is False:
            task = "incomplete"
        real = [c for c in WB_STATE["all_changes"] if wb_real_change(c)]
        robot = [c for c in real if item_of(c, "by") == "robot"]
        unseen = [c for c in WB_STATE["all_changes"] if item_of(c, "kind") == "not_seen"]
        lying = WB_STATE["lying_seen"]
        if len(robot) > 0 or len(lying) > 0:
            req = "violated"
        elif len(real) > 0 or len(unseen) > 0 or WB_STATE["obs"] < 2:
            req = "unknown"
        else:
            req = "held"
        req_ev = ("observations " + str(WB_STATE["obs"]) + "; changes of tracked objects " + str(real)[:500]
                  + "; not seen " + str(len(unseen)) + "; bottle seen lying " + str(len(lying))
                  + " (observations are taken between skills only; the monitor's events are in the record)")
        revision = None
        goal_seen = item_of(end, "goal_observed", False)
        if goal_seen is not True:
            evidence = ["bottle_where=" + str(where), "cabinet_top=" + str(facts.get("cabinet_top"))[:200]]
            if len(WB_STATE["runs"]) > 0:
                evidence.append("last run: " + wb_run_text(WB_STATE["runs"][-1])[:400])
            revision = {"what": "the skill or perception that stopped short of the goal",
                        "why": str(item_of(end, "why", "goal not observed"))[:300], "evidence": evidence}
        return {
            "task": task,
            "requirements": [{"name": "no_unintended_toppling_or_moving", "status": req, "evidence": req_ev[:1100]}],
            "revision_request": revision,
            "evidence": ("bottle_on_top=" + str(on) + ", held=" + str(held) + ", bottle=" + str(facts.get("bottle"))[:300]
                         + "; end reason seen by the program: " + str(WB_STATE["end_reason"])
                         + "; finish: " + str(WB_STATE["finish"])[:200]),
        }
    except Exception as error:
        return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": "conclude raised " + str(error)[:200]}
