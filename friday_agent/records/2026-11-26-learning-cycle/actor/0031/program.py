# Task: "Put the bowl on the plate". Session 2 of this task. Session 1's program ran as bundle A in r19-1..r19-5: every run
# picked the bowl by its rim, released it on the plate (steps 402-587) and was declared done (450-630); feedback.md: completed.
# The package standing_bottle_relocation is loaded before this file as one source. Used from it unchanged: math, note, rounded,
# quantile, horizontal, par, fget, item_of, status, steps_left, steps_used, read_state, summarize, move, gripper_cmd,
# segment_list, score_key, scene_cells, cell_centre, seg_dist, path_dist, ik_cached, joint_margin, yawed_down, past, CELL,
# bottle_view, bottle_list, relocation_facts, compute_changes, robot_changes, is_moved, look_bottles, bottle_in_hand_now,
# held_account, pool_account, grasp_account, BOTTLE_R, PLACE_TOL, STATE, FLAGS, FRAME, report.
# Session 2: the package's shared skills relocate_bottle and place_held_bottle are taken (skill_model.json). They are offered
# only for a standing wine bottle at the plate (observation/look-1: the bottle stands on the plate; at the start pose the arm's
# cells cover it in the frame's heightmap, so only the 'wine bottle' segmentation shows it), or near the bowl or the plate when
# no grasp of the bowl is clear. The five hooks the package calls are defined at the end.
# Session 3: session 2's program ran 17 times (evidence/b20F-e1..e5-x/y/z, d1-0028, d01): all declared done, feedback.md
# "completed" for all, six relocated the bottle from the plate first. Unchanged but for: bp_candidates offers one binding (the first
# clear and reachable side; the guided ordering took that one in every run, the neutral ordering could take an untried one), and
# side 135 (b20F-e2-z) comes before the untried sides. observation/d1..d3: the bottle stands in front of the cream cheese near
# (0.71, -0.02), 0.15 m from the bowl and 0.26 m from the plate; nothing is relocated there (task_bottles: a grasp is clear).
# Nothing here runs when the file is loaded; the planner is the only entry.
#
# Geometry of the looks (observation/look-1..3, robot_base, metres): table z -0.011; bowl: a ring 38-40 mm high around
# (0.605, 0.12), about 0.11 m across; plate: inner surface -3..+1 mm, rim 5-8 mm, around (0.45, -0.055), about 0.13 m across;
# cream cheese 7-8 mm at x 0.53-0.63, y -0.01..0.03; stove 14-20 mm at x 0.33-0.49, y 0.10-0.30; cabinet top 0.215 at
# x 0.56-0.83, y -0.35..-0.15 (handles 0.18 at y -0.13..-0.12); wine rack up to 0.33 at x 0.25-0.53, y -0.33..-0.14; the arm at
# the start pose reads 0.39-0.46 over x 0.43-0.51, y -0.09..0.06. The wine bottle (top 0.147): look-1 on the plate near
# (0.445, -0.065); look-2 in front of the cream cheese; look-3 at (0.54, 0.062), 0.087 m from the bowl and 0.148 m from the plate.
# With the start orientation (DOWN) the fingers close along base y; yawed_down(90) closes them along x.

BP_CAM = "agentview"
BP_BOWL_PROMPT = "bowl"
BP_PLATE_PROMPT = "plate"
# other things watched for unwanted changes: [prompt, radius (m) of the points kept around the mask's median]. Session 2: the wine
# bottle is watched through the package's bottle_view / compute_changes (fact `bottles`, `changes`), which also knows relocations
BP_OTHER_PROMPTS = [["cream cheese", 0.06]]
BP_MIN_SCORE = 0.30
BP_MIN_POINTS = 30
BP_MAX_POINTS = 3000
BP_BOX_MAX_PX = 320.0
# points kept from a mask: x_lo, x_hi, y_lo, y_hi, z_lo, z_hi
BP_REGION = [0.10, 1.10, -0.65, 0.65, -0.06, 0.60]
# the bowl from its mask: the rim band (points within BP_RIM_BAND of the 97th percentile height) gives the centre (middle of its
# 2nd-98th percentile extents) and the outer radius; p97 - p03 height at least BP_BOWL_H_MIN (the plate reads about 0.025)
BP_RIM_BAND = 0.015
BP_BOWL_R_MIN = 0.035
BP_BOWL_R_MAX = 0.08
BP_BOWL_R_DEFAULT = 0.055
BP_BOWL_H_MIN = 0.032
BP_BOWL_H_MAX = 0.14
BP_NEAR_PICK = 0.08
# the plate: flat (p95 - p05 height at most BP_PLATE_FLAT), radius from the larger 3rd-97th percentile span / 1.72 (a disk)
BP_PLATE_FLAT = 0.028
BP_PLATE_SPAN_TO_R = 1.72
BP_PLATE_R_MIN = 0.04
BP_PLATE_R_MAX = 0.16
# session 2: points of a plate mask more than BP_PLATE_HIGH_CUT above the mask's median are not the plate (the edge of a bottle
# standing on it, look-1); they are left out when at least BP_PLATE_KEEP_MIN of the points remain (a bowl's mask loses nothing to
# this cut: its points spread about 0.045 m around a median near its middle height, so it stays not flat)
BP_PLATE_HIGH_CUT = 0.035
BP_PLATE_KEEP_MIN = 0.4
# a plate measured with the bowl at least this far from it is clean (nothing of the bowl in its mask); it becomes the reference
BP_PLATE_CLEAN_GAP = 0.10
BP_PLATE_MOVED = 0.05
# the goal: the bowl's centre within BP_ON_XY of the plate's, resting (its p97 at most BP_REST_TOP_ABOVE and its p03 at most
# BP_REST_LOW_ABOVE above the plate's p95), not in the hand
BP_ON_XY = 0.045
BP_REST_TOP_ABOVE = 0.09
BP_REST_LOW_ABOVE = 0.035
# something on the plate: 2 or more cells within half its radius higher than its inner surface + BP_PLATE_ITEM_DZ (session 2: the
# cells of standing bottle-like things of `bottles` and of emptied origins are left out; bottles are judged by set_down_clear)
BP_PLATE_ITEM_DZ = 0.015
BP_PLATE_ITEM_CELLS = 2
# session 2: a standing bottle-like thing whose centre is within (bowl radius + BOTTLE_R + BP_SET_CLEAR_PAD) of the plate's centre
# stands where the bowl goes (look-1: about 0.01 m; look-3: 0.148 m, run without a relocation in r19-3/r19-5-like starts); a lying
# one within the plate's radius + BP_LYING_PAD. BP_BOTTLE_SKIP_R: the radius of a known bottle's cells left out of the zones
BP_SET_CLEAR_PAD = 0.025
BP_LYING_PAD = 0.04
BP_BOTTLE_SKIP_R = 0.055
# session 2: when no grasp of the bowl is clear and reachable, a standing bottle within BP_BLOCK_R of the bowl or the plate is
# offered to relocate_bottle (look-3: 0.087 m from the bowl)
BP_BLOCK_R = 0.20
# the grasp: top-down at the rim, the fingers across the wall (one inside, one outside). Side = direction from the bowl's centre to
# the grasp point, degrees in the base frame; 180 is the robot's side (the bowl stays in front of the hand for agentview)
# session 3: 135 (b20F-e2-z placed with it) before the sides no record took
BP_SIDES = [180.0, 90.0, 135.0, 270.0, 0.0, 225.0, 45.0, 315.0]
# solver calls one generation of candidates may make (the planner serves 360 while observing, searching and checking)
BP_GEN_IK_MAX = 40
BP_WALL_IN = 0.008
BP_GRIP_BELOW_RIM = 0.018
BP_TIP_ABOVE_TABLE = 0.022
# open fingers stand 0.04 m each side of the grasp point; the hand body reaches about 0.10 m along the finger axis
BP_FINGER_OUT = 0.04
BP_FINGER_R = 0.03
BP_FINGER_MAX_ABOVE = 0.015
BP_HAND_REACH = 0.11
BP_HAND_R = 0.04
BP_HAND_MAX_ABOVE = 0.06
BP_SET_FINGER_MAX_ABOVE = 0.03
BP_SET_HAND_MAX_ABOVE = 0.09
BP_IK_MARGIN = 0.05
BP_IK_GOOD = 0.15
# approach: over the grasp point at a pass height (at least BP_PASS_MIN_ABOVE above the table, BP_PASS_CLEAR above what stands
# within BP_CORRIDOR_R of the way), then straight down to BP_PRE_ABOVE over the rim, then to the grasp height
BP_PRE_ABOVE = 0.06
BP_PASS_MIN_ABOVE = 0.20
BP_PASS_CLEAR = 0.07
BP_PASS_MAX = 0.40
BP_CORRIDOR_R = 0.08
# cells of the arm itself in the frame (bp_arm_cell): higher than BP_ARM_Z_ABS; within BP_ARM_HAND_R of the hand and no more than
# BP_ARM_BELOW_HAND below it; within BP_ARM_R of the line from the base to the hand and at least max(hand - 0.01, BP_ARM_LINK_MIN_Z)
# high (observation: arm cells 0.27-0.46 over the line base-hand at the start pose; the cabinet top 0.216 stays an obstacle)
BP_ARM_R = 0.12
BP_ARM_HAND_R = 0.10
BP_ARM_BELOW_HAND = 0.05
BP_ARM_LINK_MIN_Z = 0.22
BP_ARM_Z_ABS = 0.40
# looks during the pick
BP_LOOK_SAME = 0.04
BP_LOOK_REAIM = 0.015
BP_GATE_XY = 0.03
BP_GATE_Z = 0.025
BP_LIFT_CHECK = 0.05
BP_HELD_RISE = 0.025
BP_PICK_TRIES = 3
BP_OPEN_READING = 0.8
# the carry: the bowl's bottom at least BP_CARRY_MIN above the table (a standing wine bottle's top is 0.157 above it) and
# BP_CARRY_MARGIN above what stands within the bowl's radius + BP_CARRY_R_PAD of the way; the hand never above BP_CARRY_Z_MAX
BP_CARRY_MIN = 0.21
BP_CARRY_MARGIN = 0.05
BP_CARRY_Z_MAX = 0.45
BP_CARRY_R_PAD = 0.05
# the set-down: the bowl's bottom BP_RELEASE_ABOVE over the plate's inner surface; the hand opens when it stands at most
# BP_RELEASE_MAX_SHORT above that target (a stop short of it is the bowl resting on the plate)
BP_RELEASE_ABOVE = 0.008
BP_RELEASE_MAX_SHORT = 0.035
BP_RISE = 0.12
BP_WATCH_BACK = 0.12
BP_WATCH_Z = 0.30
BP_RETARGETS = 2
BP_MIN_STEPS = 700
BP_PLACE_MIN_STEPS = 350
BP_FINISH_CYCLES = 12
BP_FINISH_SWAY = 0.01
BP_FINISH_MIN_STEPS = 40
# unwanted changes of the other things: moved more than BP_OTHER_MOVE; the robot's when the hand's path came within BP_ATTRIB_R
BP_OTHER_MOVE = 0.04
BP_ATTRIB_R = 0.15
# the frame's cells read while searching: one box for every caller, the same box the package's place_frame reads for the place region
# below (BP_PLACE_REGION +- the package's CELL_MARGIN 0.16), so that scene_cells answers from its cache within an observation
BP_CELL_LO = (0.15, -0.45, -0.06)
BP_CELL_HI = (1.0, 0.6, 0.6)
# ---- session 2: where relocate_bottle may set a bottle down (task_place_spec / task_place_clear). The region's grid (5 cm) is judged
# by the package on the frame's cells (support, gaps, inset); here: away from the plate (BP_PLACE_FROM_PLATE) and the bowl
# (BP_PLACE_FROM_BOWL) and the bowl's way to the plate (BP_PLACE_FROM_WAY), not where agentview's ray to the plate or the bowl passes
# the bottle (camera at BP_CAM_XY, 0.698 m high; a 0.16 m bottle hides the table up to BP_SHADOW_PER_M * its distance from the
# camera behind it), not under the arm's start pose (BP_ARM_SHADOW_*), not nearer the cabinet than BP_PLACE_Y_MIN
BP_PLACE_REGION = [0.31, 0.84, -0.29, 0.44]
BP_PLACE_STEP = 0.05
BP_PLACE_REACH = [0.40, 0.80]
BP_PLACE_FROM_PLATE = 0.20
BP_PLACE_FROM_BOWL = 0.20
BP_PLACE_FROM_WAY = 0.13
BP_PLACE_Y_MIN = -0.06
BP_CAM_XY = (1.319, 0.0)
BP_SHADOW_PER_M = 0.30
BP_HIDE_PAD = 0.02
BP_ARM_SHADOW_DX = 0.07
BP_ARM_SHADOW_DY = 0.16
# the range of the drawer task's table set-downs in the same family of scenes (package README: about 49 stood at reach 0.640-0.729,
# carry 0.32-0.41): the class 'similar' of the package's generator (a heuristic, never an outcome of this task)
BP_PLACE_EXPERIENCE = {"gap_cell": 0.03, "gap_disk": 0.005, "inset": 0.0, "reach": [0.62, 0.75], "carry_max": 0.42, "unknown_ring_max": 0.25,
                       "records": "drawer task table set-downs at (0.61, 0.25), (0.66, 0.31), (0.58, 0.27), about 49 (package README); none of this task"}

BP_STATE = {
    "obs": 0,
    # the last plate measured clean (the bowl at least BP_PLATE_CLEAN_GAP away), with the step it was measured at
    "plate_ref": None,
    # the bowl in the hand (set by the pick, cleared at a release or a loss): side, yaw, q, rg, u, z_grip, table_z, h, rim_top, r,
    # origin, grip_xy, reading, step
    "held": None,
    "last_bowl": None,
    "last_others": None,
    "all_changes": [],
    "runs": [],
    "looks": [],
    "drops": [],
    "released": [],
    "rejected": [],
    "finish": None,
    "end_reason": None,
    "noplan": None,
    "bottle_checks": [],
}


# ---------------------------------------------------------------- perception

def bp_points(seg, camera):
    try:
        cloud = mask_to_point_cloud(seg, camera)
        pts = cloud.points
        n = len(pts)
    except Exception as error:
        note("bp mask_to_point_cloud failed: " + str(error)[:120])
        return []
    stride = 1
    if n > BP_MAX_POINTS:
        stride = int(n / BP_MAX_POINTS) + 1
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
        if x < BP_REGION[0] or x > BP_REGION[1] or y < BP_REGION[2] or y > BP_REGION[3] or z < BP_REGION[4] or z > BP_REGION[5]:
            continue
        out.append([x, y, z])
    return out


def bp_axis(points, k):
    return [p[k] for p in points]


def bp_xy(item):
    return (float(item["x"]), float(item["y"]))


def bp_masks(prompt):
    # every agentview mask of the prompt with score >= BP_MIN_SCORE, a box of at most BP_BOX_MAX_PX and enough points, best first
    found = segment_list(BP_CAM, prompt)
    out = []
    for item in sorted(found["items"], key=score_key, reverse=True)[:5]:
        if item["score"] < BP_MIN_SCORE:
            continue
        box = item["box"]
        if box[2] - box[0] > BP_BOX_MAX_PX or box[3] - box[1] > BP_BOX_MAX_PX:
            continue
        pts = bp_points(item["seg"], BP_CAM)
        if len(pts) < BP_MIN_POINTS:
            continue
        out.append({"score": round(item["score"], 3), "pts": pts})
    return found["ok"], out


def bp_bowl_geom(pts, score):
    zs = bp_axis(pts, 2)
    top = quantile(zs, 0.97)
    low = quantile(zs, 0.03)
    band = [p for p in pts if p[2] >= top - BP_RIM_BAND]
    if len(band) < 8:
        return None
    xs = bp_axis(band, 0)
    ys = bp_axis(band, 1)
    x0 = quantile(xs, 0.02)
    x1 = quantile(xs, 0.98)
    y0 = quantile(ys, 0.02)
    y1 = quantile(ys, 0.98)
    rx = 0.5 * (x1 - x0)
    ry = 0.5 * (y1 - y0)
    r = 0.5 * (rx + ry)
    h = top - low
    # robust to a few pixels of the fingers in the mask (gate and hold checks): the 85th percentile height and the middle of the
    # 5th-95th percentile extents of all the mask's points
    axs = bp_axis(pts, 0)
    ays = bp_axis(pts, 1)
    ax = 0.5 * (quantile(axs, 0.05) + quantile(axs, 0.95))
    ay = 0.5 * (quantile(ays, 0.05) + quantile(ays, 0.95))
    g = {"x": round(0.5 * (x0 + x1), 4), "y": round(0.5 * (y0 + y1), 4), "top": round(top, 4), "low": round(low, 4),
         "z85": round(quantile(zs, 0.85), 4), "ax": round(ax, 4), "ay": round(ay, 4),
         "r": round(min(max(r, BP_BOWL_R_MIN), BP_BOWL_R_MAX), 4), "r_seen": [round(rx, 4), round(ry, 4)], "h": round(h, 4),
         "score": score, "n": len(pts)}
    g["ok"] = h >= BP_BOWL_H_MIN and h <= BP_BOWL_H_MAX and r >= 0.025 and r <= 0.11
    return g


def bp_plate_geom(pts, score):
    # session 2: the points far above the mask's median (a bottle standing on the plate, look-1) are left out first
    n_all = len(pts)
    med = quantile(bp_axis(pts, 2), 0.5)
    kept = [p for p in pts if p[2] <= med + BP_PLATE_HIGH_CUT]
    cut = n_all - len(kept)
    if len(kept) < BP_MIN_POINTS or float(len(kept)) < BP_PLATE_KEEP_MIN * float(n_all):
        kept = pts
        cut = 0
    pts = kept
    zs = bp_axis(pts, 2)
    top = quantile(zs, 0.95)
    low = quantile(zs, 0.05)
    xs = bp_axis(pts, 0)
    ys = bp_axis(pts, 1)
    x0 = quantile(xs, 0.03)
    x1 = quantile(xs, 0.97)
    y0 = quantile(ys, 0.03)
    y1 = quantile(ys, 0.97)
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    r = max(x1 - x0, y1 - y0) / BP_PLATE_SPAN_TO_R
    inner = [p[2] for p in pts if horizontal(p, (cx, cy)) <= 0.5 * r]
    if len(inner) >= 10:
        inner_z = quantile(inner, 0.5)
    else:
        inner_z = quantile(zs, 0.3)
    g = {"x": round(cx, 4), "y": round(cy, 4), "r": round(min(max(r, BP_PLATE_R_MIN), BP_PLATE_R_MAX), 4), "r_seen": round(r, 4),
         "top": round(top, 4), "low": round(low, 4), "inner_z": round(inner_z, 4), "flat": round(top - low, 4), "score": score, "n": len(pts),
         "cut_high": cut}
    g["ok"] = (top - low) <= BP_PLATE_FLAT and r >= 0.75 * BP_PLATE_R_MIN and r <= 1.25 * BP_PLATE_R_MAX
    return g


def bp_log_look(look):
    brief = {"tag": look["tag"], "ok": look["ok"], "step": look.get("step")}
    for key in ("bowl", "plate"):
        v = look.get(key)
        if v is not None:
            brief[key] = [v["x"], v["y"], v["top"], v["r"], v["score"]]
    brief["n_found"] = len(look.get("all", []))
    BP_STATE["looks"] = (BP_STATE["looks"] + [brief])[-30:]
    print("look " + str(brief))


def bp_nearest(found, near, radius):
    best = None
    for f in found:
        d = horizontal(bp_xy(f), near)
        if d <= radius and (best is None or d < best[0]):
            best = [d, f]
    if best is None:
        return None
    return best[1]


def bp_look_bowl(tag, near):
    ok, masks = bp_masks(BP_BOWL_PROMPT)
    found = []
    for m in masks:
        g = bp_bowl_geom(m["pts"], m["score"])
        if g is None or not g["ok"]:
            continue
        dup = False
        for f in found:
            if horizontal(bp_xy(f), bp_xy(g)) < 0.03:
                dup = True
        if not dup:
            found.append(g)
    best = None
    if len(found) > 0:
        best = found[0]
        if near is not None:
            n = bp_nearest(found, near, BP_NEAR_PICK)
            if n is not None:
                best = n
    look = {"tag": tag, "ok": ok, "bowl": best, "all": found[:4], "step": steps_used()}
    bp_log_look(look)
    return look


def bp_look_plate(tag, near, bowl):
    # the plate: flat masks of the prompt; the one nearest to `near` within BP_NEAR_PICK, else the best. Clean (no part of the
    # bowl in it) when the bowl is at least BP_PLATE_CLEAN_GAP away; a clean plate becomes the reference
    ok, masks = bp_masks(BP_PLATE_PROMPT)
    found = []
    for m in masks:
        g = bp_plate_geom(m["pts"], m["score"])
        if not g["ok"]:
            continue
        found.append(g)
    best = None
    if len(found) > 0:
        best = found[0]
        if near is not None:
            n = bp_nearest(found, near, BP_NEAR_PICK)
            if n is not None:
                best = n
    clean = best is not None and (bowl is None or horizontal(bp_xy(best), bp_xy(bowl)) >= BP_PLATE_CLEAN_GAP)
    if clean:
        ref = dict(best)
        ref["step"] = steps_used()
        BP_STATE["plate_ref"] = ref
    look = {"tag": tag, "ok": ok, "plate": best, "clean": clean, "all": found[:3], "step": steps_used()}
    bp_log_look(look)
    return look


def bp_look_others():
    out = []
    for spec in BP_OTHER_PROMPTS:
        ok, masks = bp_masks(spec[0])
        if not ok:
            out.append({"name": spec[0], "seen": None})
            continue
        if len(masks) == 0:
            out.append({"name": spec[0], "seen": False})
            continue
        pts = masks[0]["pts"]
        mx = quantile(bp_axis(pts, 0), 0.5)
        my = quantile(bp_axis(pts, 1), 0.5)
        near = [p for p in pts if horizontal(p, (mx, my)) <= spec[1]]
        if len(near) < 10:
            near = pts
        xs = bp_axis(near, 0)
        ys = bp_axis(near, 1)
        zs = bp_axis(near, 2)
        top = quantile(zs, 0.95)
        low = quantile(zs, 0.05)
        spread = max(quantile(xs, 0.9) - quantile(xs, 0.1), quantile(ys, 0.9) - quantile(ys, 0.1))
        out.append({"name": spec[0], "seen": True, "x": round(quantile(xs, 0.5), 4), "y": round(quantile(ys, 0.5), 4), "top": round(top, 4),
                    "h": round(top - low, 4), "spread": round(spread, 4), "score": masks[0]["score"]})
    return out


# ---------------------------------------------------------------- the frame's cells (package scene_cells: no perception call)

def bp_cells(xs, ys, fresh):
    # fresh (execution): a fresh frame in a box around the given points, as in r19; otherwise the common box (cached per observation)
    if fresh:
        if len(xs) == 0:
            return {}, {"error": "no box"}
        lo = (round(min(xs) - 0.20, 2), round(min(ys) - 0.20, 2), -0.06)
        hi = (round(max(xs) + 0.20, 2), round(max(ys) + 0.20, 2), 0.60)
    else:
        lo = BP_CELL_LO
        hi = BP_CELL_HI
    try:
        cells, info = scene_cells(lo, hi, fresh)
    except Exception as error:
        return {}, {"error": str(error)[:120]}
    return cells, info


def bp_box_of(bowl, plate):
    xs = []
    ys = []
    for t in (bowl, plate):
        if t is not None:
            xs.append(float(t["x"]))
            ys.append(float(t["y"]))
    return xs, ys


def bp_arm_cell(c, z, hand):
    # the arm's own cells: anything at BP_ARM_Z_ABS or higher; within BP_ARM_HAND_R of the hand and no more than BP_ARM_BELOW_HAND below
    # it (the hand, the fingers, a held bowl); within BP_ARM_R of the line from the base to the hand and at least as high as the hand
    # less 1 cm and BP_ARM_LINK_MIN_Z (the links run above the hand; a thing on the table under them is lower than that)
    if z >= BP_ARM_Z_ABS:
        return True
    if hand is None:
        return False
    hz = float(hand[2])
    hxy = (float(hand[0]), float(hand[1]))
    if horizontal(c, hxy) <= BP_ARM_HAND_R and z >= hz - BP_ARM_BELOW_HAND:
        return True
    if z >= max(hz - 0.01, BP_ARM_LINK_MIN_Z) and seg_dist(c, (0.0, 0.0), hxy) <= BP_ARM_R:
        return True
    return False


def bp_zone(cells, a, b, radius, skips, hand, above=None):
    # the cells whose centre lies within radius of the segment a-b (a point when a == b), less those inside the skip disks
    # [x, y, r] and the arm's own cells: (highest z or None, cells seen, cells in the zone, cells higher than `above`)
    x0 = min(float(a[0]), float(b[0])) - radius
    x1 = max(float(a[0]), float(b[0])) + radius
    y0 = min(float(a[1]), float(b[1])) - radius
    y1 = max(float(a[1]), float(b[1])) + radius
    top = None
    seen = 0
    total = 0
    over = 0
    for i in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
        for j in range(int(math.floor(y0 / CELL)), int(math.floor(y1 / CELL)) + 1):
            c = cell_centre((i, j))
            if seg_dist(c, a, b) > radius:
                continue
            skipped = False
            for s in skips:
                if horizontal(c, (s[0], s[1])) <= s[2]:
                    skipped = True
                    break
            if skipped:
                continue
            total = total + 1
            z = cells.get((i, j))
            if z is None:
                continue
            if bp_arm_cell(c, z, hand):
                continue
            seen = seen + 1
            if above is not None and z > above:
                over = over + 1
            if top is None or z > top:
                top = z
    return top, seen, total, over


def bp_table_z(cells, centre, r_in, r_out, hand):
    # the table's height around a thing: the 0.3 quantile of the cells 0.09-0.16 m from it (None with fewer than 8)
    vals = []
    x0 = float(centre[0]) - r_out
    y0 = float(centre[1]) - r_out
    for i in range(int(math.floor(x0 / CELL)), int(math.floor((float(centre[0]) + r_out) / CELL)) + 1):
        for j in range(int(math.floor(y0 / CELL)), int(math.floor((float(centre[1]) + r_out) / CELL)) + 1):
            c = cell_centre((i, j))
            d = horizontal(c, centre)
            if d < r_in or d > r_out:
                continue
            z = cells.get((i, j))
            if z is None or bp_arm_cell(c, z, hand):
                continue
            vals.append(z)
    if len(vals) < 8:
        return None
    return round(quantile(vals, 0.3), 4)


def bp_table_of(cells, bowl, hand):
    t = None
    if bowl is not None:
        t = bp_table_z(cells, bp_xy(bowl), 0.09, 0.16, hand)
        if t is None:
            t = round(float(bowl["low"]) - 0.003, 4)
        elif t > float(bowl["low"]) + 0.01:
            # the annulus caught something standing: the bowl's own lowest points are nearer the table
            t = round(float(bowl["low"]) - 0.003, 4)
    return t


# ---------------------------------------------------------------- facts

def bp_plate_fact(plate_now, clean, bowl):
    ref = BP_STATE["plate_ref"]
    if plate_now is not None and clean:
        return plate_now, "agentview 'plate' mask seen now, the bowl " + str(BP_PLATE_CLEAN_GAP) + " m or more away (clean)"
    if ref is not None and (plate_now is None or horizontal(bp_xy(plate_now), bp_xy(ref)) <= BP_PLATE_MOVED):
        out = dict(ref)
        return out, ("the last clean measurement of this episode (step " + str(item_of(ref, "step")) + "): now the bowl is near it ("
                     + ("no flat plate mask now" if plate_now is None else "a plate mask " + str(round(horizontal(bp_xy(plate_now), bp_xy(ref)), 4)) + " m from it") + ")")
    if plate_now is not None:
        return plate_now, "agentview 'plate' mask seen now with the bowl near it (no clean measurement in this episode)"
    return None, "no flat 'plate' mask (score >= " + str(BP_MIN_SCORE) + ") in agentview and none measured clean before"


def bp_holding(now, bowl, table_z):
    held = BP_STATE["held"]
    if held is None:
        return False, "no bowl taken by this skill is in the hand"
    if now["g"] >= BP_OPEN_READING:
        BP_STATE["held"] = None
        return False, "the gripper is open (" + str(round(now["g"], 3)) + "): the bowl taken at step " + str(held["step"]) + " is not held"
    if bowl is not None:
        u = held["u"]
        exp = (now["p"][0] - held["rg"] * u[0], now["p"][1] - held["rg"] * u[1])
        if horizontal(bp_xy(bowl), exp) <= 0.06 and float(bowl["top"]) >= now["p"][2] - 0.04:
            return True, "the bowl is seen at the hand (" + str(round(horizontal(bp_xy(bowl), exp), 4)) + " m from where the grasp holds it)"
        t = table_z if table_z is not None else float(held["table_z"])
        if float(bowl["top"]) <= t + 0.08 and now["p"][2] >= t + 0.10:
            BP_STATE["held"] = None
            return False, "the bowl is seen resting at " + str(rounded(bp_xy(bowl))) + " while the hand is at z " + str(round(now["p"][2], 3)) + ": not in the hand"
    return True, "the gripper is closed (" + str(round(now["g"], 3)) + ") on the bowl taken at step " + str(held["step"]) + " (not contradicted by the look)"


def bp_on_plate(bowl, plate, holding):
    if bowl is None or plate is None:
        return None, "the bowl or the plate is not measured"
    d = horizontal(bp_xy(bowl), bp_xy(plate))
    resting = float(bowl["top"]) <= float(plate["top"]) + BP_REST_TOP_ABOVE and float(bowl["low"]) <= float(plate["top"]) + BP_REST_LOW_ABOVE
    text = ("bowl centre " + str(rounded(bp_xy(bowl))) + " " + str(round(d, 4)) + " m from the plate's " + str(rounded(bp_xy(plate)))
            + " (at most " + str(BP_ON_XY) + "); bowl p97 " + str(bowl["top"]) + ", p03 " + str(bowl["low"]) + " against plate p95 " + str(plate["top"])
            + " (resting: " + str(resting) + "); in the hand: " + str(holding))
    return d <= BP_ON_XY and resting and holding is not True, text


def bp_plate_free(cells, plate, bowl, hand, extra):
    if plate is None:
        return None, "no plate"
    skips = []
    if bowl is not None and horizontal(bp_xy(bowl), bp_xy(plate)) > BP_ON_XY:
        skips.append([bowl["x"], bowl["y"], float(bowl["r"]) + 0.01])
    for s in extra:
        skips.append(s)
    thr = float(plate["inner_z"]) + BP_PLATE_ITEM_DZ
    top, seen, total, over = bp_zone(cells, bp_xy(plate), bp_xy(plate), 0.5 * float(plate["r"]), skips, hand, thr)
    text = ("cells within " + str(round(0.5 * float(plate["r"]), 3)) + " m of the plate's centre: " + str(seen) + "/" + str(total) + " seen, " + str(over)
            + " higher than " + str(round(thr, 4)) + " (highest " + str(top) + "; the cells of " + str(len(extra)) + " known bottle(s) or emptied origin(s) left out)")
    if over >= BP_PLATE_ITEM_CELLS:
        return False, text
    if seen < 3:
        return None, text
    return True, text


def bp_changes(prev, now, path):
    out = []
    if prev is None or now is None:
        return out
    for o in prev:
        if item_of(o, "seen") is not True:
            continue
        n = None
        for c in now:
            if c["name"] == o["name"]:
                n = c
        if n is None or item_of(n, "seen") is None:
            continue
        hand = None
        if path is not None and len(path) > 0:
            hand = path_dist((o["x"], o["y"]), path)
        by = "unknown"
        if hand is not None:
            by = "scene"
            if hand < BP_ATTRIB_R:
                by = "robot"
        hand_r = None if hand is None else round(hand, 4)
        if n["seen"] is not True:
            out.append({"name": o["name"], "kind": "not_seen", "from": [o["x"], o["y"]], "to": None, "by": by, "hand_d": hand_r})
            continue
        d = horizontal((o["x"], o["y"]), (n["x"], n["y"]))
        dh = float(n["h"]) - float(o["h"])
        kinds = []
        if d > BP_OTHER_MOVE:
            kinds.append("moved")
        if abs(dh) > max(0.03, 0.4 * float(o["h"])):
            kinds.append("height_changed")
        if len(kinds) == 0:
            continue
        if by == "robot" and d > 0.15:
            # a long jump is the robot's only when where it went is near the hand's path too
            d_to = path_dist((n["x"], n["y"]), path)
            if d_to is not None and d_to >= BP_ATTRIB_R:
                by = "scene"
        out.append({"name": o["name"], "kind": "+".join(kinds), "from": [o["x"], o["y"]], "to": [n["x"], n["y"]], "shift": round(d, 4),
                    "dh": round(dh, 4), "by": by, "hand_d": hand_r})
    return out


# ---------------------------------------------------------------- session 2: bottles and the plate

def bp_standing_bottles(facts):
    # the standing bottle-like things of `bottles` that no relocation of this sequence moved away (`moved`)
    out = []
    for b in fget(facts, "bottles", []):
        if not item_of(b, "standing", False):
            continue
        try:
            xy = (float(b["x"]), float(b["y"]))
        except Exception:
            continue
        if is_moved(xy, facts):
            continue
        out.append(b)
    return out


def bp_lying_bottles(facts):
    out = []
    for b in fget(facts, "bottles", []):
        if item_of(b, "lying", False) and not item_of(b, "standing", False):
            out.append(b)
    return out


def bp_bowl_r(facts):
    bowl = fget(facts, "bowl")
    if bowl is not None:
        try:
            return float(bowl["r"])
        except Exception:
            pass
    held = BP_STATE["held"]
    if held is not None:
        try:
            return float(held["r"])
        except Exception:
            pass
    return BP_BOWL_R_DEFAULT


def bp_set_clear_r(facts):
    return bp_bowl_r(facts) + BOTTLE_R + BP_SET_CLEAR_PAD


def bp_bottles_at_plate(facts):
    # (standing ones the shared skill can move, lying ones it cannot) where the bowl goes on the plate
    plate = fget(facts, "plate")
    if plate is None:
        return [], []
    r = bp_set_clear_r(facts)
    standing = []
    for b in bp_standing_bottles(facts):
        if horizontal(bp_xy(b), bp_xy(plate)) < r:
            standing.append(b)
    lying = []
    for b in bp_lying_bottles(facts):
        if horizontal(bp_xy(b), bp_xy(plate)) < float(plate["r"]) + BP_LYING_PAD:
            lying.append(b)
    return standing, lying


def bp_skip_moved(facts):
    # the origins a relocation emptied (observed, or predicted by an earlier step of the sequence): their cells are left out
    out = []
    for m in fget(facts, "moved", []):
        try:
            out.append([float(m[0]), float(m[1]), BP_BOTTLE_SKIP_R])
        except Exception:
            continue
    return out


def bp_bottle_skips(facts):
    out = bp_skip_moved(facts)
    for b in fget(facts, "bottles", []):
        if item_of(b, "standing", False):
            try:
                out.append([float(b["x"]), float(b["y"]), BP_BOTTLE_SKIP_R])
            except Exception:
                continue
    return out


def bp_no_plan_now(facts):
    # True when no side of the bowl is clear and reachable on these facts (the frame of this observation, emptied origins left out)
    if fget(facts, "holding_bowl") is True or fget(facts, "bottle_in_hand") is True:
        return False
    bowl = fget(facts, "bowl")
    plate = fget(facts, "plate")
    if bowl is None or plate is None:
        return False
    key = str(BP_STATE["obs"]) + "|" + str(fget(facts, "moved", []))
    cache = BP_STATE["noplan"]
    if cache is not None and item_of(cache, "key") == key:
        return cache["none"]
    table_z = fget(facts, "table_z")
    if table_z is None:
        table_z = float(bowl["low"]) - 0.003
    xs, ys = bp_box_of(bowl, plate)
    cells, info = bp_cells(xs, ys, False)
    plans = bp_plan(bowl, plate, table_z, cells, fget(facts, "ee"), fget(facts, "joints"), list(BP_SIDES), None, 1, BP_GEN_IK_MAX, bp_skip_moved(facts))
    none = len(plans) == 0
    BP_STATE["noplan"] = {"key": key, "none": none}
    return none


def bp_hides(p, obj_xy, obj_r):
    # a bottle standing at p hides part of a thing at obj_xy (radius obj_r) from agentview: it stands between the camera and the
    # thing, within the thing's radius + BOTTLE_R + BP_HIDE_PAD of the ray, and its shadow on the table reaches the thing
    if float(p[0]) <= float(obj_xy[0]):
        return False
    lateral = seg_dist(p, BP_CAM_XY, obj_xy)
    if lateral >= float(obj_r) + BOTTLE_R + BP_HIDE_PAD:
        return False
    reach_x = float(p[0]) - BP_SHADOW_PER_M * (BP_CAM_XY[0] - float(p[0]))
    if reach_x > float(obj_xy[0]) + float(obj_r) + BP_HIDE_PAD:
        return False
    return True


def bp_place_rules(facts, px, py):
    # (True / False / None, text): whether a bottle may be set down at (px, py) for this task; None when the plate is not measured
    plate = fget(facts, "plate")
    if plate is None:
        return None, "the plate is not measured"
    p = (float(px), float(py))
    why = []
    d_plate = horizontal(p, bp_xy(plate))
    if d_plate < BP_PLACE_FROM_PLATE:
        why.append("the place is " + str(round(d_plate, 3)) + " m from the plate's centre (< " + str(BP_PLACE_FROM_PLATE) + ")")
    if bp_hides(p, bp_xy(plate), float(plate["r"])):
        why.append("a bottle there hides the plate from agentview")
    bowl = fget(facts, "bowl")
    d_bowl = None
    d_way = None
    if bowl is not None and fget(facts, "holding_bowl") is not True:
        d_bowl = horizontal(p, bp_xy(bowl))
        if d_bowl < BP_PLACE_FROM_BOWL:
            why.append("the place is " + str(round(d_bowl, 3)) + " m from the bowl's centre (< " + str(BP_PLACE_FROM_BOWL) + ")")
        d_way = seg_dist(p, bp_xy(bowl), bp_xy(plate))
        if d_way < BP_PLACE_FROM_WAY:
            why.append("the place is " + str(round(d_way, 3)) + " m from the bowl's way to the plate (< " + str(BP_PLACE_FROM_WAY) + ")")
        if bp_hides(p, bp_xy(bowl), bp_bowl_r(facts)):
            why.append("a bottle there hides the bowl from agentview")
    start = STATE["start"]
    if start is not None:
        try:
            sx = float(start["p"][0])
            sy = float(start["p"][1])
            if p[0] < sx + BP_ARM_SHADOW_DX and abs(p[1] - sy) < BP_ARM_SHADOW_DY:
                why.append("the place lies under the arm's start pose (hidden from agentview there)")
        except Exception:
            pass
    if p[1] < BP_PLACE_Y_MIN:
        why.append("y " + str(round(p[1], 3)) + " < " + str(BP_PLACE_Y_MIN) + " (the cabinet's side)")
    text = ("plate " + str(round(d_plate, 3)) + " m, bowl " + str(None if d_bowl is None else round(d_bowl, 3)) + " m, the bowl's way "
            + str(None if d_way is None else round(d_way, 3)) + " m")
    if len(why) > 0:
        return False, "; ".join(why) + " (" + text + ")"
    return True, text + ": clear of the plate, the bowl and its way, not hiding either from agentview"


def bp_plate_bottle_check(plate, held, tag):
    # execution: one look with the bottle prompt; a standing bottle shape within the set-down clearance of the plate's centre blocks
    out = {"tag": tag, "verdict": "unknown", "near": [], "step": steps_used()}
    try:
        lk = look_bottles(tag)
    except Exception as error:
        out["error"] = str(error)[:120]
        BP_STATE["bottle_checks"] = (BP_STATE["bottle_checks"] + [out])[-8:]
        return out
    if not lk["ok"]:
        BP_STATE["bottle_checks"] = (BP_STATE["bottle_checks"] + [out])[-8:]
        return out
    r = BP_BOWL_R_DEFAULT
    try:
        r = float(held["r"])
    except Exception:
        r = BP_BOWL_R_DEFAULT
    r = r + BOTTLE_R + BP_SET_CLEAR_PAD
    for s in lk["standing"]:
        try:
            sxy = (float(s["x"]), float(s["y"]))
        except Exception:
            continue
        if horizontal(sxy, bp_xy(plate)) < r:
            out["near"].append([round(sxy[0], 4), round(sxy[1], 4)])
    out["verdict"] = "clear"
    if len(out["near"]) > 0:
        out["verdict"] = "blocked"
    BP_STATE["bottle_checks"] = (BP_STATE["bottle_checks"] + [out])[-8:]
    print("plate bottle check " + str(out))
    return out


def observe(previous, focus):
    BP_STATE["obs"] = BP_STATE["obs"] + 1
    STATE["observations"] = STATE["observations"] + 1
    now = read_state()
    if STATE["start"] is None:
        STATE["start"] = {"p": now["p"], "q": now["q"], "j": now["j"], "j_raw": now["j_raw"], "g": now["g"]}
    tag = "obs" + str(BP_STATE["obs"])
    near_bowl = None
    if BP_STATE["last_bowl"] is not None:
        near_bowl = bp_xy(BP_STATE["last_bowl"])
    bl = bp_look_bowl(tag, near_bowl)
    bowl = bl["bowl"]
    if bowl is not None:
        BP_STATE["last_bowl"] = bowl
    near_plate = None
    if BP_STATE["plate_ref"] is not None:
        near_plate = bp_xy(BP_STATE["plate_ref"])
    pl = bp_look_plate(tag, near_plate, bowl)
    plate, plate_ev = bp_plate_fact(pl["plate"], pl["clean"], bowl)
    # session 2: the bottle-like things (the package's look: 'wine bottle', standing / lying / lifted), the relocations' facts and
    # what changed among the bottles since the last observation that saw them (a relocation explains its origin and its place)
    view = bottle_view("observe-" + str(STATE["observations"]))
    bottles = None
    if view["ok"]:
        bottles = bottle_list(view)
    else:
        STATE["bottle_unanswered"] = STATE["bottle_unanswered"] + 1
    moved, placed = relocation_facts(bottles)
    bottle_changes = []
    bottle_ev = "no bottle segmentation now, or none before"
    if bottles is not None and STATE["last_bottles"] is not None:
        rels = []
        for rel in STATE["relocations"]:
            if item_of(rel, "obs", -1) >= STATE["last_bottles_obs"]:
                rels.append(rel)
        bottle_changes = compute_changes(STATE["last_bottles"], bottles, [p for p in STATE["path"]], rels)
        for c in bottle_changes:
            c["obs"] = STATE["observations"]
            STATE["all_changes"].append(c)
        bottle_ev = "against observation " + str(STATE["last_bottles_obs"]) + " with " + str(len(STATE["path"])) + " hand positions read in between"
    others = bp_look_others()
    xs, ys = bp_box_of(bowl, plate)
    cells = {}
    if len(xs) > 0:
        cells, info = bp_cells(xs, ys, False)
    table_z = bp_table_of(cells, bowl, now["p"])
    holding, hold_ev = bp_holding(now, bowl, table_z)
    on, on_ev = bp_on_plate(bowl, plate, holding)
    known = {"bottles": bottles, "moved": moved}
    free, free_ev = bp_plate_free(cells, plate, bowl, now["p"], bp_bottle_skips(known))
    changes = bp_changes(BP_STATE["last_others"], others, STATE["path"])
    for c in changes:
        c["obs"] = BP_STATE["obs"]
        BP_STATE["all_changes"].append(c)
    BP_STATE["last_others"] = others
    if bottles is not None:
        STATE["last_bottles"] = [dict(b) for b in bottles]
        STATE["last_bottles_obs"] = STATE["observations"]
        STATE["path"] = [rounded(now["p"])]
    in_hand = bottle_in_hand_now(now)
    bowl_fact = None
    if bowl is not None:
        bowl_fact = dict(bowl)
    all_changes = []
    for c in bottle_changes:
        all_changes.append(c)
    for c in changes:
        all_changes.append(c)
    print("observe " + tag + " bowl=" + str(bowl) + " plate=" + str(plate) + " table=" + str(table_z) + " holding=" + str(holding) + " on=" + str(on)
          + " free=" + str(free) + " bottles=" + str(bottles) + " moved=" + str(moved) + " placed=" + str(placed) + " in_hand=" + str(in_hand)
          + " changes=" + str(all_changes))
    facts = {
        "joints": {"value": now["j"], "evidence": "joint angles read now"},
        "ee": {"value": rounded(now["p"]), "evidence": "hand position read now (robot_base)"},
        "gripper": {"value": round(now["g"], 4), "evidence": "gripper reading now, 0 closed .. 1 open"},
        "bowl": {"value": bowl_fact, "evidence": ("agentview '" + BP_BOWL_PROMPT + "' mask (score " + str(item_of(bowl, "score")) + "): rim band within " + str(BP_RIM_BAND) + " m of its p97 height") if bowl is not None else "no bowl-shaped '" + BP_BOWL_PROMPT + "' mask (score >= " + str(BP_MIN_SCORE) + ", p97-p03 height >= " + str(BP_BOWL_H_MIN) + ") in agentview"},
        "plate": {"value": plate, "evidence": plate_ev},
        "table_z": {"value": table_z, "evidence": "0.3 quantile of the agentview cells 0.09-0.16 m around the bowl (else its p03 less 3 mm)"},
        "holding_bowl": {"value": holding, "evidence": hold_ev},
        "bowl_on_plate": {"value": on, "evidence": on_ev},
        "plate_free": {"value": free, "evidence": free_ev},
        "others": {"value": others, "evidence": "best agentview mask per prompt " + str([s[0] for s in BP_OTHER_PROMPTS]) + ": median, p95 top, height"},
        "bottles": {"value": bottles, "evidence": "every bottle-like 'wine bottle' mask of agentview now (package bottle_view / bottle_list: score >= 0.30, standing or lying posture), best first" if bottles is not None else "the 'wine bottle' segmentation did not answer"},
        "moved": {"value": moved, "evidence": "origins of this episode's relocations with nothing bottle-like within 0.03 m now (package relocation_facts)"},
        "placed": {"value": placed, "evidence": "standing bottle-like things within " + str(PLACE_TOL) + " m of the places this episode's relocations set bottles down at"},
        "bottle_in_hand": {"value": in_hand, "evidence": "the shared skill holds a bottle it took (holding_bottle " + str(STATE.get("holding_bottle")) + ") and the reading " + str(round(now["g"], 3)) + " lies in (0.04, 0.75)"},
        "changes": {"value": all_changes, "evidence": "bottles: " + bottle_ev + " (package compute_changes; 'robot' within 0.20 m of the hand's path, a relocation's own origin and place 'robot (intended)'); others moved more than " + str(BP_OTHER_MOVE) + " m, 'robot' when the hand's path came within " + str(BP_ATTRIB_R) + " m"},
        "steps_left": {"value": steps_left(), "evidence": "get_task_context"},
    }
    return facts


def goal_check(facts):
    on = facts.get("bowl_on_plate")
    holding = facts.get("holding_bowl")
    if on is None:
        return status("unknown", "bowl_on_plate is not known (the bowl or the plate is not measured)")
    if on is True and holding is not True:
        return status("holds", "the bowl rests within " + str(BP_ON_XY) + " m of the plate's centre and the hand does not hold it")
    if on is True:
        return status("fails", "the bowl is over the plate but still in the hand")
    return status("fails", "the bowl is not on the plate")


# ---------------------------------------------------------------- the grasp plan

def bp_unit(side):
    a = float(side) * math.pi / 180.0
    return [math.cos(a), math.sin(a)]


def bp_side_geom(bowl, side, table_z):
    u = bp_unit(side)
    rg = max(float(bowl["r"]) - BP_WALL_IN, 0.025)
    zg = max(float(bowl["top"]) - BP_GRIP_BELOW_RIM, float(table_z) + BP_TIP_ABOVE_TABLE)
    return {"side": float(side), "u": u, "rg": round(rg, 4), "gx": round(float(bowl["x"]) + rg * u[0], 4), "gy": round(float(bowl["y"]) + rg * u[1], 4),
            "z_grip": round(zg, 4)}


def bp_set_pose(plate, geom, h):
    u = geom["u"]
    sx = float(plate["x"]) + geom["rg"] * u[0]
    sy = float(plate["y"]) + geom["rg"] * u[1]
    zs = float(plate["inner_z"]) + float(h) + BP_RELEASE_ABOVE
    return [round(sx, 4), round(sy, 4), round(zs, 4)]


def bp_side_clear(cells, bowl, plate, geom, table_z, hand, extra=None):
    # the outer finger's spot and the hand beside the bowl; beside the plate at the set-down (with the same side). Unseen cells do
    # not block (the arm can hide them); the arm's own cells are left out; session 2: so are the disks in `extra` (emptied origins)
    u = geom["u"]
    rg = geom["rg"]
    t = float(table_z)
    blocked = []
    out = {}
    more = []
    if extra is not None:
        for s in extra:
            more.append(s)
    if bowl is not None:
        skip = [[bowl["x"], bowl["y"], float(bowl["r"]) + 0.01]] + more
        f = (float(bowl["x"]) + (rg + BP_FINGER_OUT) * u[0], float(bowl["y"]) + (rg + BP_FINGER_OUT) * u[1])
        ftop, fs, ft, fo = bp_zone(cells, f, f, BP_FINGER_R, skip, hand)
        ha = (geom["gx"], geom["gy"])
        hb = (float(bowl["x"]) + (rg + BP_HAND_REACH) * u[0], float(bowl["y"]) + (rg + BP_HAND_REACH) * u[1])
        htop, hs, ht, ho = bp_zone(cells, ha, hb, BP_HAND_R, skip, hand)
        out["finger"] = [None if ftop is None else round(ftop - t, 4), fs, ft]
        out["hand"] = [None if htop is None else round(htop - t, 4), hs, ht]
        if ftop is not None and ftop > t + BP_FINGER_MAX_ABOVE:
            blocked.append("outer finger at the bowl: a thing " + str(round(ftop - t, 3)) + " m high within " + str(BP_FINGER_R) + " m")
        if htop is not None and htop > t + BP_HAND_MAX_ABOVE:
            blocked.append("hand at the bowl: a thing " + str(round(htop - t, 3)) + " m high within " + str(BP_HAND_R) + " m of its reach")
    if plate is not None:
        skip = [[plate["x"], plate["y"], float(plate["r"]) + 0.005]] + more
        if bowl is not None:
            skip.append([bowl["x"], bowl["y"], float(bowl["r"]) + 0.01])
        f = (float(plate["x"]) + (rg + BP_FINGER_OUT) * u[0], float(plate["y"]) + (rg + BP_FINGER_OUT) * u[1])
        ftop, fs, ft, fo = bp_zone(cells, f, f, BP_FINGER_R, skip, hand)
        ha = (float(plate["x"]) + rg * u[0], float(plate["y"]) + rg * u[1])
        hb = (float(plate["x"]) + (rg + BP_HAND_REACH) * u[0], float(plate["y"]) + (rg + BP_HAND_REACH) * u[1])
        htop, hs, ht, ho = bp_zone(cells, ha, hb, BP_HAND_R, skip, hand)
        out["set_finger"] = [None if ftop is None else round(ftop - t, 4), fs, ft]
        out["set_hand"] = [None if htop is None else round(htop - t, 4), hs, ht]
        if ftop is not None and ftop > t + BP_SET_FINGER_MAX_ABOVE:
            blocked.append("outer finger at the set-down: a thing " + str(round(ftop - t, 3)) + " m high")
        if htop is not None and htop > t + BP_SET_HAND_MAX_ABOVE:
            blocked.append("hand at the set-down: a thing " + str(round(htop - t, 3)) + " m high")
    out["blocked"] = blocked
    return out


def bp_yaws(side):
    # the two turns that close the fingers along the radial direction of the side: yawed_down(yaw) has its finger axis along
    # (sin yaw, -cos yaw), so yaw = side +- 90; the smaller turn from the start orientation first
    out = []
    for d in (90.0, -90.0):
        y = ((float(side) + d + 180.0) % 360.0) - 180.0
        out.append(round(y, 1))
    if abs(out[1]) < abs(out[0]):
        out = [out[1], out[0]]
    return out


def bp_ik_margin(position, q, seed):
    j = ik_cached((float(position[0]), float(position[1]), float(position[2])), q, seed)
    if j is None:
        return None
    return joint_margin(j)


def bp_pick_yaw(geom, set_pose, seed, first=None):
    # the turn about the vertical: the first of the side's two with joints at least BP_IK_GOOD from every limit at the grasp and the
    # set-down, else the one with the larger margin above BP_IK_MARGIN; (yaw, margin, why) or (None, None, why)
    yaws = bp_yaws(geom["side"])
    if first is not None and float(first) in yaws:
        yaws = [float(first)] + [y for y in yaws if y != float(first)]
    best = None
    why = []
    for yaw in yaws:
        q = yawed_down(yaw)
        mg = bp_ik_margin((geom["gx"], geom["gy"], geom["z_grip"]), q, seed)
        if mg is None:
            why.append("yaw " + str(yaw) + ": no joints at the grasp")
            continue
        m = mg
        if set_pose is not None:
            ms = bp_ik_margin(set_pose, q, seed)
            if ms is None:
                why.append("yaw " + str(yaw) + ": no joints at the set-down")
                continue
            m = min(mg, ms)
        why.append("yaw " + str(yaw) + ": margin " + str(round(m, 3)))
        if m >= BP_IK_GOOD:
            return yaw, m, "; ".join(why)
        if m >= BP_IK_MARGIN and (best is None or m > best[1]):
            best = [yaw, m]
    if best is None:
        return None, None, "; ".join(why)
    return best[0], best[1], "; ".join(why)


def bp_side_order(history, first=None):
    bad = {}
    try:
        for item in past(history, "put_bowl_on_plate"):
            p = item_of(item, "params")
            if item_of(item, "bad", False) and p is not None and item_of(p, "side") is not None:
                key = int(round(float(p["side"])))
                bad[key] = bad.get(key, 0) + 1
    except Exception:
        bad = {}
    order = []
    if first is not None:
        order.append(float(first))
    for s in BP_SIDES:
        if s not in order:
            order.append(s)
    good = [s for s in order if bad.get(int(round(s)), 0) == 0]
    later = [s for s in order if bad.get(int(round(s)), 0) > 0]
    if first is not None:
        return order
    return good + later


def bp_plan(bowl, plate, table_z, cells, hand, seed, sides, yaw_first=None, want=1, ik_budget=None, skips=None):
    # up to `want` plans, the sides in the given order: clear beside the bowl and at the set-down, and reachable
    plans = []
    ik0 = STATE["ik_calls"]
    for side in sides:
        if ik_budget is not None and STATE["ik_calls"] - ik0 >= ik_budget:
            BP_STATE["rejected"] = (BP_STATE["rejected"] + [{"side": side, "why": "solver calls of this generation used up", "step": steps_used()}])[-12:]
            break
        geom = bp_side_geom(bowl, side, table_z)
        clear = bp_side_clear(cells, bowl, plate, geom, table_z, hand, skips)
        if len(clear["blocked"]) > 0:
            BP_STATE["rejected"] = (BP_STATE["rejected"] + [{"side": side, "why": clear["blocked"], "step": steps_used()}])[-12:]
            continue
        h = geom["z_grip"] - float(table_z)
        set_pose = None
        if plate is not None:
            set_pose = bp_set_pose(plate, geom, h)
        yaw, margin, why = bp_pick_yaw(geom, set_pose, seed, yaw_first)
        if yaw is None:
            BP_STATE["rejected"] = (BP_STATE["rejected"] + [{"side": side, "why": why, "step": steps_used()}])[-12:]
            continue
        plan = dict(geom)
        plan["yaw"] = yaw
        plan["margin"] = round(margin, 4)
        plan["ik"] = why
        plan["clear"] = clear
        plan["h"] = round(h, 4)
        plan["set"] = set_pose
        plans.append(plan)
        if len(plans) >= want:
            break
    return plans


# ---------------------------------------------------------------- the skill: candidates, conditions, effect

def bp_candidates(facts, limit, history):
    plate = fget(facts, "plate")
    if fget(facts, "bottle_in_hand") is True:
        # session 2: a bottle the shared skill took is in the hand; the bowl's skill would open the gripper (place_held_bottle first)
        return []
    if fget(facts, "holding_bowl") is True:
        held = BP_STATE["held"]
        if held is None or plate is None:
            return []
        return [{"roles": {"bowl": {"fact": "bowl", "in_hand": True}, "plate": {"fact": "plate", "x": plate["x"], "y": plate["y"]}},
                 "parameters": {"in_hand": True, "side": held["side"], "yaw": held["yaw"], "plate_x": plate["x"], "plate_y": plate["y"]},
                 "evidence": "the bowl taken at step " + str(held["step"]) + " is in the hand (side " + str(held["side"]) + ", yaw " + str(held["yaw"]) + ")"}]
    bowl = fget(facts, "bowl")
    if bowl is None or plate is None:
        return []
    table_z = fget(facts, "table_z")
    if table_z is None:
        table_z = float(bowl["low"]) - 0.003
    xs, ys = bp_box_of(bowl, plate)
    cells, info = bp_cells(xs, ys, False)
    # session 3: one candidate only, the first clear and reachable side of bp_side_order (the one the guided ordering took in all 17
    # runs b20F-*, d1-0028, d01); under the ordering `neutral` an untried side further down the list is then never taken
    plans = bp_plan(bowl, plate, table_z, cells, fget(facts, "ee"), fget(facts, "joints"), bp_side_order(history), None, 1, BP_GEN_IK_MAX,
                    bp_skip_moved(facts))
    out = []
    for p in plans:
        out.append({
            "roles": {"bowl": {"fact": "bowl", "x": bowl["x"], "y": bowl["y"]}, "plate": {"fact": "plate", "x": plate["x"], "y": plate["y"]}},
            "parameters": {"in_hand": False, "side": p["side"], "yaw": p["yaw"], "bowl_x": bowl["x"], "bowl_y": bowl["y"], "bowl_r": bowl["r"],
                           "bowl_top": bowl["top"], "table_z": round(float(table_z), 4), "grip_x": p["gx"], "grip_y": p["gy"], "z_grip": p["z_grip"],
                           "plate_x": plate["x"], "plate_y": plate["y"], "plate_inner": plate["inner_z"], "set_x": p["set"][0], "set_y": p["set"][1],
                           "z_set": p["set"][2]},
            "evidence": ("rim grasp on side " + str(p["side"]) + " (yaw " + str(p["yaw"]) + ", " + p["ik"] + "); clearance " + str(p["clear"])[:200]
                         + "; set-down hand at " + str(p["set"])),
        })
    return out[:1]


def bp_cond_hand(facts, binding):
    holding = fget(facts, "holding_bowl")
    if fget(facts, "bottle_in_hand") is True:
        return status("fails", "a bottle the shared skill took is in the hand: the bowl's skill would open the gripper and drop it")
    if par(binding, "in_hand") is True:
        if holding is True:
            return status("holds", "the bowl taken earlier is in the hand")
        return status("fails", "the binding sets down a bowl in the hand; the facts say none is held")
    if holding is True:
        return status("fails", "the bowl is in the hand: only the in-hand binding applies")
    if holding is None:
        return status("unknown", "whether the hand holds the bowl is not known")
    return status("holds", "the hand holds nothing (reading " + str(fget(facts, "gripper")) + ")")


def bp_cond_plate_free(facts, binding):
    free = fget(facts, "plate_free")
    if free is True:
        return status("holds", "nothing but known bottles stands on the plate's inner half (plate_free)")
    if free is False:
        return status("fails", "something that is not a known bottle stands on the plate (plate_free false)")
    return status("unknown", "the plate's inner half is not seen well enough (the arm's cells or a bottle's disk cover it)")


def bp_cond_set_clear(facts, binding):
    # session 2: no bottle-like thing stands (or lies) where the bowl goes. Look-1: the bottle on the plate is hidden from the frame's
    # cells by the arm at the start pose; the segmentation shows it
    plate = fget(facts, "plate")
    if plate is None:
        return status("unknown", "the plate is not measured")
    if fget(facts, "bottles") is None:
        return status("unknown", "the 'wine bottle' segmentation did not answer at this observation")
    standing, lying = bp_bottles_at_plate(facts)
    r = bp_set_clear_r(facts)
    if len(standing) > 0:
        return status("fails", "a standing bottle-like thing within " + str(round(r, 3)) + " m of the plate's centre " + str(rounded(bp_xy(plate)))
                      + ": " + str([[b["x"], b["y"], round(horizontal(bp_xy(b), bp_xy(plate)), 3)] for b in standing])[:200])
    if len(lying) > 0:
        return status("fails", "a lying bottle-like thing on the plate: " + str([[b["x"], b["y"]] for b in lying])[:200])
    near = None
    for b in fget(facts, "bottles", []):
        d = horizontal(bp_xy(b), bp_xy(plate))
        if near is None or d < near:
            near = d
    return status("holds", "no standing bottle-like thing within " + str(round(r, 3)) + " m of the plate's centre that stays there (nearest bottle "
                  + str(None if near is None else round(near, 3)) + " m; moved away " + str(fget(facts, "moved", [])) + ")")


def bp_cond_side_clear(facts, binding):
    bowl = fget(facts, "bowl")
    plate = fget(facts, "plate")
    side = par(binding, "side")
    table_z = fget(facts, "table_z")
    if side is None or plate is None:
        return status("unknown", "binding or plate incomplete")
    if par(binding, "in_hand") is True:
        bowl = None
        held = BP_STATE["held"]
        if held is None:
            return status("unknown", "no record of the bowl in the hand")
        table_z = held["table_z"]
        geom = {"side": float(side), "u": held["u"], "rg": held["rg"], "gx": 0.0, "gy": 0.0, "z_grip": held["z_grip"]}
    else:
        if bowl is None:
            return status("unknown", "the bowl is not measured")
        if table_z is None:
            table_z = float(bowl["low"]) - 0.003
        geom = bp_side_geom(bowl, side, table_z)
    xs, ys = bp_box_of(bowl, plate)
    cells, info = bp_cells(xs, ys, False)
    clear = bp_side_clear(cells, bowl, plate, geom, table_z, fget(facts, "ee"), bp_skip_moved(facts))
    if len(clear["blocked"]) > 0:
        return status("fails", "; ".join(clear["blocked"]))
    return status("holds", "finger and hand zones free in the frame's cells (heights above the table, seen, total): " + str(clear)[:300])


def bp_cond_reach(facts, binding):
    yaw = par(binding, "yaw")
    if yaw is None:
        return status("unknown", "binding incomplete")
    q = yawed_down(float(yaw))
    seed = fget(facts, "joints")
    if par(binding, "in_hand") is True:
        held = BP_STATE["held"]
        plate = fget(facts, "plate")
        if held is None or plate is None:
            return status("unknown", "no record of the bowl in the hand, or no plate")
        geom = {"side": held["side"], "u": held["u"], "rg": held["rg"]}
        set_pose = bp_set_pose(plate, geom, held["h"])
        m = bp_ik_margin(set_pose, q, seed)
        if m is None or m < BP_IK_MARGIN:
            return status("fails", "no joints " + str(BP_IK_MARGIN) + " rad from the limits for the set-down " + str(set_pose) + " (margin " + str(m) + ")")
        return status("holds", "set-down " + str(set_pose) + " margin " + str(round(m, 3)))
    g = (par(binding, "grip_x"), par(binding, "grip_y"), par(binding, "z_grip"))
    s = (par(binding, "set_x"), par(binding, "set_y"), par(binding, "z_set"))
    if g[0] is None or s[0] is None:
        return status("unknown", "binding incomplete")
    mg = bp_ik_margin(g, q, seed)
    ms = bp_ik_margin(s, q, seed)
    if mg is None or ms is None or min(mg, ms) < BP_IK_MARGIN:
        return status("fails", "joints at the grasp " + str(rounded(g)) + " margin " + str(mg) + ", at the set-down " + str(rounded(s)) + " margin " + str(ms) + " (needs " + str(BP_IK_MARGIN) + ")")
    return status("holds", "grasp " + str(rounded(g)) + " margin " + str(round(mg, 3)) + ", set-down " + str(rounded(s)) + " margin " + str(round(ms, 3)))


def bp_predict(facts, binding):
    return {"bowl_on_plate": True, "holding_bowl": False}


def bp_completion(before, after, binding):
    on = fget(after, "bowl_on_plate")
    if on is True and fget(after, "holding_bowl") is not True:
        return status("holds", "the bowl rests on the plate and the hand is free")
    if on is None:
        return status("unknown", "bowl_on_plate not known after the step")
    return status("fails", "the bowl is not on the plate after the step (bowl " + str(fget(after, "bowl"))[:160] + ")")


def bp_deviation(before, after, binding):
    # the changes the observation after the step attributes to the robot (package robot_changes: bottles and the watched others;
    # a relocation's own origin and place are 'robot (intended)'), and a bowl that left the hand before its set-down
    out = []
    try:
        for d in robot_changes(after):
            out.append(d)
    except Exception as error:
        out.append({"what": "the changes could not be read", "evidence": str(error)[:160]})
    for d in BP_STATE["drops"]:
        if item_of(d, "obs") == BP_STATE["obs"] - 1:
            out.append({"what": "the bowl left the hand before the set-down", "evidence": str(d)[:300]})
    return out


# ---------------------------------------------------------------- the skill: execution

def bp_move(label, pos, q, tries, max_steps, pos_tol, ang_tol, tolerance=0.01):
    # returns (reached, now, cancelled): a monitor's cancel stops the move (no further try); the caller looks and decides
    before = FLAGS["cancels"]
    ok, now = move(label, pos, q, tries=tries, max_steps=max_steps, pos_tol=pos_tol, ang_tol=ang_tol, tolerance=tolerance, stop_on_cancel=True)
    return ok, now, FLAGS["cancels"] > before


def bp_dist(b, ref):
    # the smaller of the distances between the rim-band centres and between the all-points centres (when both have them)
    d = horizontal(bp_xy(b), bp_xy(ref))
    try:
        d = min(d, horizontal((float(b["ax"]), float(b["ay"])), (float(ref["ax"]), float(ref["ay"]))))
    except Exception:
        pass
    return d


def bp_moved_from(look, ref):
    # a look shows the bowl elsewhere: none within BP_LOOK_SAME of the reference bowl and one at BP_LOOK_SAME or more
    if look["bowl"] is None:
        return False
    for b in look["all"]:
        if bp_dist(b, ref) <= BP_LOOK_SAME:
            return False
    return True


def bp_rise_to(label, z, q):
    now = read_state()
    if now["p"][2] >= z - 0.01 or FLAGS["ended"]:
        return now
    ok, now, cancelled = bp_move(label, (now["p"][0], now["p"][1], z), q, 2, 150, 0.015, 8.0)
    return now


def bp_pass_z(cells, hand_p, target_xy, skip, table_z):
    top, seen, total, over = bp_zone(cells, (hand_p[0], hand_p[1]), target_xy, BP_CORRIDOR_R, skip, hand_p)
    z = float(table_z) + BP_PASS_MIN_ABOVE
    if top is not None:
        z = max(z, top + BP_PASS_CLEAR)
    z = max(z, min(float(hand_p[2]), BP_PASS_MAX))
    return round(min(z, BP_PASS_MAX), 4), top


def bp_approach(plan, bowl, table_z, cells, info):
    # over the grasp point at the pass height, then down to BP_PRE_ABOVE over the rim. "ok" / "moved" (a cancel, and the look
    # saw the bowl elsewhere) / "failed" / "ended"
    q = yawed_down(plan["yaw"])
    now = read_state()
    z_pass, top = bp_pass_z(cells, now["p"], (plan["gx"], plan["gy"]), [[bowl["x"], bowl["y"], float(bowl["r"]) + 0.02]], table_z)
    info["z_pass"] = z_pass
    info["pass_top"] = top
    z_pre = round(float(bowl["top"]) + BP_PRE_ABOVE, 4)
    if now["p"][2] < z_pass - 0.01:
        now = bp_rise_to("bp-up", z_pass, tuple(now["q"]))
    for leg in (("bp-over", (plan["gx"], plan["gy"], z_pass), 3, 250, 0.012), ("bp-pre", (plan["gx"], plan["gy"], z_pre), 2, 150, 0.010)):
        if FLAGS["ended"]:
            return "ended"
        ok, now, cancelled = bp_move(leg[0], leg[1], q, leg[2], leg[3], leg[4], 5.0)
        if cancelled and not FLAGS["ended"]:
            look = bp_look_bowl("cancel-" + leg[0], bp_xy(bowl))
            info["cancel_" + leg[0]] = {"reason": str(FLAGS.get("last_reason")), "bowl": None if look["bowl"] is None else rounded(bp_xy(look["bowl"]))}
            if bp_moved_from(look, bowl):
                return "moved"
            ok, now, cancelled = bp_move(leg[0] + "-resume", leg[1], q, 2, leg[3], leg[4], 5.0)
        if FLAGS["ended"]:
            return "ended"
        if horizontal(now["p"], (plan["gx"], plan["gy"])) > 0.03 or abs(now["p"][2] - leg[1][2]) > 0.03:
            info["stop"] = leg[0] + " not reached: hand at " + str(rounded(now["p"]))
            return "failed"
    return "ok"


def bp_gate(bowl, tag):
    # the bowl as planned, seen now with the fingers around the rim (no control step between this look and the close)
    look = bp_look_bowl(tag, bp_xy(bowl))
    b = look["bowl"]
    gate = {"tag": tag, "verdict": "unseen", "d": None, "dz": None, "step": steps_used()}
    if b is not None:
        d = bp_dist(b, bowl)
        dz = float(item_of(b, "z85", b["top"])) - float(item_of(bowl, "z85", bowl["top"]))
        gate["d"] = round(d, 4)
        gate["dz"] = round(dz, 4)
        if d <= BP_GATE_XY and abs(dz) <= BP_GATE_Z:
            gate["verdict"] = "present"
        elif bp_moved_from(look, bowl):
            gate["verdict"] = "moved"
    return gate


def bp_held_after_lift(bowl, held_geom, now, tag):
    # after the close and a short lift: "held" (the bowl at the hand, risen), "not_held" (still where it stood), "unknown"
    u = held_geom["u"]
    exp = (now["p"][0] - held_geom["rg"] * u[0], now["p"][1] - held_geom["rg"] * u[1])
    look = bp_look_bowl(tag, exp)
    out = {"tag": tag, "verdict": "unknown", "step": steps_used()}
    at_hand = bp_nearest(look["all"], exp, 0.06)
    at_origin = bp_nearest(look["all"], bp_xy(bowl), 0.06)
    # heights compared at the 85th percentile (a few finger pixels in the mask move it little)
    z0 = float(item_of(bowl, "z85", bowl["top"]))
    if at_hand is not None and float(item_of(at_hand, "z85", at_hand["top"])) >= z0 + BP_HELD_RISE:
        out["verdict"] = "held"
        out["rise"] = round(float(item_of(at_hand, "z85", at_hand["top"])) - z0, 4)
    elif at_origin is not None and float(item_of(at_origin, "z85", at_origin["top"])) <= z0 + 0.012:
        out["verdict"] = "not_held"
        out["rise"] = round(float(item_of(at_origin, "z85", at_origin["top"])) - z0, 4)
    return out


def bp_pick(facts, binding, rec):
    side = float(par(binding, "side", 180.0))
    yaw = par(binding, "yaw")
    expect = (float(par(binding, "bowl_x", 0.0)), float(par(binding, "bowl_y", 0.0)))
    if par(binding, "bowl_x") is None:
        b0 = fget(facts, "bowl")
        if b0 is not None:
            expect = bp_xy(b0)
    # sides whose approach or descent did not reach in this execution: the next attempt takes another one
    skip_sides = []
    for attempt in range(BP_PICK_TRIES):
        if FLAGS["ended"]:
            return "ended"
        left = steps_left()
        if left < BP_MIN_STEPS - 150:
            rec["stop"] = "only " + str(left) + " control steps left for a pick"
            return "budget"
        info = {"attempt": attempt, "step": steps_used()}
        rec["tries"].append(info)
        now = read_state()
        if now["g"] < BP_OPEN_READING and BP_STATE["held"] is None:
            if bottle_in_hand_now(now):
                info["stop"] = "a bottle of the shared skill is in the hand: the gripper is not opened"
                return "bottle_in_hand"
            now = gripper_cmd("bp-open-" + str(attempt), "open")
        look = bp_look_bowl("pick-" + str(attempt), expect)
        bowl = look["bowl"]
        if bowl is None:
            info["stop"] = "no bowl seen"
            if now["p"][2] < 0.12:
                bp_rise_to("bp-up-unseen", now["p"][2] + 0.06, tuple(now["q"]))
            return "not_seen"
        expect = bp_xy(bowl)
        info["bowl"] = [bowl["x"], bowl["y"], bowl["top"], bowl["r"]]
        ref = BP_STATE["plate_ref"]
        pl = bp_look_plate("pick-plate-" + str(attempt), None if ref is None else bp_xy(ref), bowl)
        plate, plate_ev = bp_plate_fact(pl["plate"], pl["clean"], bowl)
        if plate is None:
            plate = fget(facts, "plate")
        xs, ys = bp_box_of(bowl, plate)
        xs.append(now["p"][0])
        ys.append(now["p"][1])
        cells, cinfo = bp_cells(xs, ys, True)
        table_z = bp_table_of(cells, bowl, now["p"])
        info["table_z"] = table_z
        order = [s for s in bp_side_order([], side) if s not in skip_sides]
        plans = bp_plan(bowl, plate, table_z, cells, now["p"], now["j"], order, yaw, 1)
        if len(plans) == 0:
            info["stop"] = "no side of the bowl is clear and reachable now: " + str(BP_STATE["rejected"][-4:])[:400]
            return "no_side"
        plan = plans[0]
        side = plan["side"]
        yaw = plan["yaw"]
        q = yawed_down(yaw)
        info["plan"] = {"side": side, "yaw": yaw, "grip": [plan["gx"], plan["gy"], plan["z_grip"]], "margin": plan["margin"], "set": plan["set"]}
        st = bp_approach(plan, bowl, table_z, cells, info)
        if st == "ended":
            return "ended"
        if st == "moved":
            info["stop"] = "the bowl was seen elsewhere after a monitor cancel"
            continue
        if st != "ok":
            skip_sides.append(side)
            side = None
            continue
        # from the pre-grasp: still there? re-aim a little, start over when it left
        look2 = bp_look_bowl("pre-" + str(attempt), bp_xy(bowl))
        b2 = look2["bowl"]
        if b2 is not None:
            d = bp_dist(b2, bowl)
            d_band = horizontal(bp_xy(b2), bp_xy(bowl))
            info["pre_d"] = [round(d, 4), round(d_band, 4)]
            if d > BP_LOOK_SAME:
                info["stop"] = "the bowl left its spot before the descent (" + str(round(d, 4)) + " m)"
                expect = bp_xy(b2)
                continue
            if d > BP_LOOK_REAIM and d_band > BP_LOOK_REAIM:
                bowl = b2
                plan2 = bp_side_geom(bowl, side, table_z)
                plan["gx"] = plan2["gx"]
                plan["gy"] = plan2["gy"]
                plan["z_grip"] = plan2["z_grip"]
                plan["rg"] = plan2["rg"]
                info["reaimed"] = [plan["gx"], plan["gy"], plan["z_grip"]]
                ok, now, cancelled = bp_move("bp-pre-again", (plan["gx"], plan["gy"], float(bowl["top"]) + BP_PRE_ABOVE), q, 2, 100, 0.008, 5.0)
        if FLAGS["ended"]:
            return "ended"
        z_pre = float(bowl["top"]) + BP_PRE_ABOVE
        gone = False
        for leg in (("bp-near-", plan["z_grip"] + 0.02, 0.005), ("bp-at-", plan["z_grip"], 0.003)):
            ok, now, cancelled = bp_move(leg[0] + str(attempt), (plan["gx"], plan["gy"], leg[1]), q, 2, 100, 0.008, 5.0, leg[2])
            if cancelled and not FLAGS["ended"]:
                look3 = bp_look_bowl("cancel-" + leg[0] + str(attempt), bp_xy(bowl))
                if bp_moved_from(look3, bowl):
                    gone = True
                    expect = bp_xy(look3["bowl"])
                    break
                ok, now, cancelled = bp_move(leg[0] + "resume-" + str(attempt), (plan["gx"], plan["gy"], leg[1]), q, 1, 100, 0.008, 5.0, leg[2])
            if FLAGS["ended"]:
                return "ended"
        if gone:
            info["stop"] = "a monitor cancel during the descent and the look saw the bowl elsewhere"
            bp_rise_to("bp-up-" + str(attempt), z_pre, q)
            continue
        xy_err = horizontal(now["p"], (plan["gx"], plan["gy"]))
        z_err = now["p"][2] - plan["z_grip"]
        info["at"] = rounded(now["p"])
        info["xy_err"] = round(xy_err, 4)
        info["z_err"] = round(z_err, 4)
        if xy_err > 0.015 or z_err > 0.015 or z_err < -0.02:
            info["stop"] = "grasp pose not reached (xy " + str(round(xy_err, 4)) + ", z " + str(round(z_err, 4)) + "): another side next"
            bp_rise_to("bp-up-" + str(attempt), z_pre, q)
            skip_sides.append(side)
            side = None
            continue
        gate = bp_gate(bowl, "gate-" + str(attempt))
        info["gate"] = gate
        if gate["verdict"] != "present":
            info["stop"] = "no close: the gate saw the bowl " + gate["verdict"] + " (d " + str(gate["d"]) + ", dz " + str(gate["dz"]) + ")"
            bp_rise_to("bp-up-" + str(attempt), z_pre, q)
            if gate["verdict"] == "moved":
                lk = bp_look_bowl("after-gate-" + str(attempt), None)
                if lk["bowl"] is not None:
                    expect = bp_xy(lk["bowl"])
            continue
        now = gripper_cmd("bp-close-" + str(attempt), "close")
        if FLAGS["ended"]:
            return "ended"
        info["reading"] = round(now["g"], 3)
        z_meas = now["p"][2]
        held_geom = {"u": bp_unit(side), "rg": plan["rg"]}
        if now["g"] >= BP_OPEN_READING:
            info["stop"] = "the gripper did not close (reading " + str(round(now["g"], 3)) + ")"
            bp_rise_to("bp-up-" + str(attempt), z_pre, q)
            continue
        ok, now, cancelled = bp_move("bp-lift-check-" + str(attempt), (now["p"][0], now["p"][1], z_meas + BP_LIFT_CHECK), q, 2, 80, 0.01, 6.0)
        if FLAGS["ended"]:
            return "ended"
        check = bp_held_after_lift(bowl, held_geom, now, "held-" + str(attempt))
        info["held_check"] = check
        if check["verdict"] == "not_held":
            info["stop"] = "the bowl stayed where it stood after the close (reading " + str(info["reading"]) + ")"
            gripper_cmd("bp-reopen-" + str(attempt), "open")
            bp_rise_to("bp-up-" + str(attempt), z_pre, q)
            continue
        BP_STATE["held"] = {"side": side, "yaw": yaw, "q": [float(v) for v in q], "rg": plan["rg"], "u": bp_unit(side), "z_grip": round(z_meas, 4),
                            "table_z": table_z, "h": round(z_meas - float(table_z), 4), "rim_top": bowl["top"], "r": bowl["r"],
                            "origin": [bowl["x"], bowl["y"]], "grip_xy": [plan["gx"], plan["gy"]], "reading": info["reading"],
                            "verdict": check["verdict"], "step": steps_used(), "obs": BP_STATE["obs"]}
        STATE["held_obs"].append(STATE["observations"])
        rec["held"] = dict(BP_STATE["held"])
        return "held"
    return "tries_exhausted"


def bp_held_look(tag):
    # the bowl in the hand, seen now: "held" (at the hand), "dropped" (resting on a surface away below the hand), "unknown"
    held = BP_STATE["held"]
    now = read_state()
    u = held["u"]
    exp = (now["p"][0] - held["rg"] * u[0], now["p"][1] - held["rg"] * u[1])
    look = bp_look_bowl(tag, exp)
    at_hand = bp_nearest(look["all"], exp, 0.06)
    t = float(held["table_z"])
    if at_hand is not None and float(at_hand["top"]) >= now["p"][2] - 0.04:
        return "held", look
    low = None
    for b in look["all"]:
        if float(b["top"]) <= t + 0.08:
            low = b
    if low is not None and now["p"][2] >= t + 0.10 and at_hand is None:
        return "dropped", look
    if at_hand is not None and float(at_hand["top"]) <= t + 0.08 and now["p"][2] >= t + 0.12:
        return "dropped", look
    return "unknown", look


def bp_after_drop(rec, tag, look):
    BP_STATE["drops"].append({"tag": tag, "step": steps_used(), "obs": BP_STATE["obs"], "bowl": None if look["bowl"] is None else rounded(bp_xy(look["bowl"])),
                              "held_since": item_of(BP_STATE["held"], "step")})
    BP_STATE["held"] = None
    rec["dropped"] = tag
    gripper_cmd("bp-open-after-drop", "open")
    note("the bowl left the hand (" + tag + "): " + str(BP_STATE["drops"][-1]))


def bp_put_down(label, xy, z_target, q, rec):
    # straight down at xy to z_target and open when the hand stands at most BP_RELEASE_MAX_SHORT above it; "released" / "not_down" / "ended"
    ok, now, cancelled = bp_move(label + "-high", (xy[0], xy[1], z_target + 0.05), q, 2, 200, 0.012, 6.0)
    if FLAGS["ended"]:
        return "ended", now
    if horizontal(now["p"], xy) > 0.03:
        ok, now, cancelled = bp_move(label + "-high-again", (xy[0], xy[1], z_target + 0.05), q, 1, 150, 0.012, 6.0)
        if horizontal(now["p"], xy) > 0.03 or FLAGS["ended"]:
            return ("ended" if FLAGS["ended"] else "not_down"), now
    ok, now, cancelled = bp_move(label, (xy[0], xy[1], z_target), q, 1, 120, 0.006, 6.0, 0.003)
    if FLAGS["ended"]:
        return "ended", now
    short = now["p"][2] - z_target
    rec[label + "_short"] = round(short, 4)
    rec[label + "_xy_err"] = round(horizontal(now["p"], xy), 4)
    if short > BP_RELEASE_MAX_SHORT or horizontal(now["p"], xy) > 0.025:
        return "not_down", now
    rec[label + "_reading_before"] = round(now["g"], 3)
    now = gripper_cmd(label + "-release", "open")
    if now["g"] < 0.5 and not FLAGS["ended"]:
        now = gripper_cmd(label + "-release-2", "open")
    rec[label + "_release_reading"] = round(now["g"], 3)
    return "released", now


def bp_place(facts, binding, rec):
    held = BP_STATE["held"]
    q = tuple(held["q"])
    u = held["u"]
    rg = float(held["rg"])
    t = float(held["table_z"])
    now = read_state()
    # the plate now: the reference, refreshed by a look from where the hand holds the bowl (it moved when a clean mask stands elsewhere)
    plate = BP_STATE["plate_ref"]
    if plate is None:
        plate = fget(facts, "plate")
    bowl_c = (now["p"][0] - rg * u[0], now["p"][1] - rg * u[1])
    pl = bp_look_plate("place-plate", None if plate is None else bp_xy(plate), {"x": bowl_c[0], "y": bowl_c[1]})
    if pl["plate"] is not None and (pl["clean"] or plate is None):
        if plate is not None and horizontal(bp_xy(pl["plate"]), bp_xy(plate)) > BP_PLATE_MOVED:
            rec["plate_moved"] = [rounded(bp_xy(plate)), rounded(bp_xy(pl["plate"]))]
        plate = pl["plate"]
    if plate is None:
        rec["stop"] = "no plate measured"
        return bp_put_back(rec, "no_plate")
    # the carry height from the frame's cells along the way (fresh; the arm's own cells left out)
    sp = bp_set_pose(plate, {"u": u, "rg": rg}, held["h"])
    cells, cinfo = bp_cells([now["p"][0], sp[0]], [now["p"][1], sp[1]], True)
    skips = [[bowl_c[0], bowl_c[1], float(held["r"]) + 0.03], [plate["x"], plate["y"], float(plate["r"]) + 0.005]]
    top, seen, total, over = bp_zone(cells, bowl_c, bp_xy(plate), float(held["r"]) + BP_CARRY_R_PAD, skips, now["p"])
    bottom = t + BP_CARRY_MIN
    if top is not None:
        bottom = max(bottom, top + BP_CARRY_MARGIN)
    z_carry = round(min(bottom + float(held["h"]), BP_CARRY_Z_MAX), 4)
    rec["carry"] = {"z": z_carry, "way_top": None if top is None else round(top, 4), "seen": seen, "cells": total, "plate": rounded(bp_xy(plate))}
    ok, now, cancelled = bp_move("bp-lift", (now["p"][0], now["p"][1], z_carry), q, 2, 200, 0.015, 6.0)
    if FLAGS["ended"]:
        return "ended"
    state, look = bp_held_look("carry-start")
    rec["carry_start"] = state
    if state == "dropped":
        bp_after_drop(rec, "carry-start", look)
        return "dropped"
    # session 2: what stands at the plate now; the bowl is not set down where a bottle stands (look-1)
    chk = bp_plate_bottle_check(plate, held, "carry-start-bottles")
    rec["bottle_check"] = {"verdict": chk["verdict"], "near": chk["near"], "step": chk["step"]}
    if chk["verdict"] == "blocked":
        rec["stop"] = "a standing bottle-like thing at the plate now " + str(chk["near"]) + ": the bowl is not set down there"
        return bp_put_back(rec, "bottle_at_plate")
    for k in range(BP_RETARGETS + 1):
        sp = bp_set_pose(plate, {"u": u, "rg": rg}, held["h"])
        ok, now, cancelled = bp_move("bp-carry-" + str(k), (sp[0], sp[1], z_carry), q, 3, 250, 0.012, 6.0)
        if cancelled and not FLAGS["ended"]:
            state, look = bp_held_look("cancel-carry-" + str(k))
            if state == "dropped":
                bp_after_drop(rec, "cancel-carry-" + str(k), look)
                return "dropped"
            ok, now, cancelled = bp_move("bp-carry-resume-" + str(k), (sp[0], sp[1], z_carry), q, 2, 250, 0.012, 6.0)
        if FLAGS["ended"]:
            return "ended"
        if horizontal(now["p"], (sp[0], sp[1])) > 0.03:
            rec["stop"] = "the carry did not reach above the set-down: hand at " + str(rounded(now["p"]))
            return bp_put_back(rec, "carry_short")
        lp = bp_look_plate("over-plate-" + str(k), bp_xy(plate), {"x": now["p"][0] - rg * u[0], "y": now["p"][1] - rg * u[1]})
        p2 = lp["plate"]
        if p2 is not None and horizontal(bp_xy(p2), bp_xy(plate)) > BP_PLATE_MOVED and float(p2["score"]) >= 0.5:
            # a flat plate mask away from the reference and none near it: the plate was moved; carry on to it
            if bp_nearest(lp["all"], bp_xy(plate), BP_PLATE_MOVED) is None and k < BP_RETARGETS:
                rec["retarget_" + str(k)] = [rounded(bp_xy(plate)), rounded(bp_xy(p2))]
                plate = p2
                continue
        break
    state, look = bp_held_look("over-plate")
    rec["over_plate"] = state
    if state == "dropped":
        bp_after_drop(rec, "over-plate", look)
        return "dropped"
    sp = bp_set_pose(plate, {"u": u, "rg": rg}, held["h"])
    rec["set_pose"] = sp
    rec["plate_used"] = {"x": plate["x"], "y": plate["y"], "inner_z": plate["inner_z"], "r": plate["r"]}
    down, now = bp_put_down("bp-down", (sp[0], sp[1]), sp[2], q, rec)
    if down == "ended":
        return "ended"
    if down != "released":
        rec["stop"] = "the hand stopped " + str(item_of(rec, "bp-down_short")) + " m above the set-down: something under the bowl; it is not released there"
        bp_rise_to("bp-up-not-down", z_carry, q)
        return bp_put_back(rec, "not_down")
    BP_STATE["released"].append({"step": steps_used(), "at": rounded(now["p"]), "plate": [plate["x"], plate["y"]], "reading": round(now["g"], 3)})
    BP_STATE["held"] = None
    bp_clear_after_release(now, q, plate)
    return "placed"


def bp_clear_after_release(now, q, plate):
    # straight up out of the bowl, then to a pose behind and above the plate that leaves the bowl in agentview's sight
    if FLAGS["ended"]:
        return
    ok, now, cancelled = bp_move("bp-rise", (now["p"][0], now["p"][1], now["p"][2] + BP_RISE), q, 2, 150, 0.015, 8.0)
    if FLAGS["ended"]:
        return
    target = (float(plate["x"]) - BP_WATCH_BACK, float(plate["y"]), BP_WATCH_Z)
    if now["p"][2] < 0.24:
        ok, now, cancelled = bp_move("bp-rise-2", (now["p"][0], now["p"][1], 0.26), q, 1, 120, 0.02, 8.0)
    if not FLAGS["ended"]:
        bp_move("bp-watch", target, q, 2, 200, 0.02, 8.0)


def bp_put_back(rec, why):
    # the bowl cannot be set down on the plate: back over where it was taken and down with the same rule; stays in the hand when
    # that cannot be done either
    held = BP_STATE["held"]
    rec["put_back_why"] = why
    if held is None or FLAGS["ended"]:
        return why
    q = tuple(held["q"])
    now = read_state()
    gxy = (float(held["grip_xy"][0]), float(held["grip_xy"][1]))
    z_back = max(now["p"][2], float(held["table_z"]) + BP_CARRY_MIN + float(held["h"]))
    if horizontal(now["p"], gxy) > 0.02:
        now = bp_rise_to("bp-back-up", z_back, q)
        ok, now, cancelled = bp_move("bp-back", (gxy[0], gxy[1], z_back), q, 3, 250, 0.012, 6.0)
        if FLAGS["ended"]:
            return "ended"
        state, look = bp_held_look("back")
        if state == "dropped":
            bp_after_drop(rec, "back", look)
            return "dropped"
    down, now = bp_put_down("bp-back-down", gxy, float(held["z_grip"]) + 0.004, q, rec)
    if down == "released":
        BP_STATE["held"] = None
        rec["put_back"] = "released at the origin"
        bp_rise_to("bp-back-rise", now["p"][2] + BP_RISE, q)
        return why + "_put_back"
    rec["put_back"] = "not released (" + down + "): the bowl stays in the hand"
    if down != "ended":
        bp_rise_to("bp-back-up-2", z_back, q)
    return why + "_held"


def bp_result(rec, outcome):
    rec["result"] = outcome
    rec["end_step"] = steps_used()
    text = ("result " + str(outcome) + "; tries " + str(rec["tries"])[:900] + "; carry " + str(item_of(rec, "carry")) + "; bottle check "
            + str(item_of(rec, "bottle_check")) + "; stop " + str(item_of(rec, "stop")) + "; set " + str(item_of(rec, "set_pose")) + " short "
            + str(item_of(rec, "bp-down_short")) + "; put back " + str(item_of(rec, "put_back")))
    print("put_bowl_on_plate " + text[:1500])
    if outcome == "placed":
        return {"status": "done", "evidence": "the bowl was set down over the plate and released; " + text[:1500]}
    if outcome == "ended" and len(BP_STATE["released"]) > 0 and BP_STATE["held"] is None:
        return {"status": "done", "evidence": "the episode ended after the release; " + text[:1500]}
    return {"status": "failed", "evidence": text[:1800]}


def bp_execute(facts, binding):
    rec = {"start_step": steps_used(), "binding": dict(binding["parameters"]), "result": "aborted", "tries": []}
    BP_STATE["runs"].append(rec)
    report["outcome"]["phase"] = "put_bowl_on_plate"
    if FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode had ended"}
    left = steps_left()
    now = read_state()
    if bottle_in_hand_now(now) and BP_STATE["held"] is None:
        # session 2: a bottle the shared skill took is in the hand; nothing is sent (the first action would open the gripper)
        rec["stop"] = "a bottle of the shared skill is in the hand (reading " + str(round(now["g"], 3)) + "); no control step was sent"
        return bp_result(rec, "bottle_in_hand")
    in_hand = BP_STATE["held"] is not None and now["g"] < BP_OPEN_READING
    if in_hand:
        if left < BP_PLACE_MIN_STEPS:
            return bp_result(rec, "budget")
        return bp_result(rec, bp_place(facts, binding, rec))
    BP_STATE["held"] = None
    if left < BP_MIN_STEPS:
        rec["stop"] = "not started: " + str(left) + " control steps left, " + str(BP_MIN_STEPS) + " needed"
        return bp_result(rec, "budget")
    picked = bp_pick(facts, binding, rec)
    if picked != "held":
        return bp_result(rec, picked)
    return bp_result(rec, bp_place(facts, binding, rec))


# ---------------------------------------------------------------- finish: control steps while the monitor looks

def bp_note_end(info):
    if BP_STATE["end_reason"] is None:
        BP_STATE["end_reason"] = str(item_of(info, "reason", item_of(info, "status", "unknown")))[:120]


def bp_finish(facts):
    rec = {"cycles": 0, "cancels": 0, "stop": None, "moves": []}
    BP_STATE["finish"] = rec
    report["outcome"]["phase"] = "finish"
    if FLAGS["ended"]:
        rec["stop"] = "the episode had ended"
        return {"status": "done", "evidence": str(rec)}
    now = read_state()
    if now["g"] < BP_OPEN_READING and BP_STATE["held"] is None and not FLAGS["ended"] and not bottle_in_hand_now(now):
        now = gripper_cmd("finish-open", "open")
    bowl = fget(facts, "bowl")
    if bowl is not None and not FLAGS["ended"]:
        if now["p"][2] < float(bowl["top"]) + 0.10 and horizontal(now["p"], bp_xy(bowl)) < 0.12:
            ok, now, cancelled = bp_move("finish-clear", (now["p"][0], now["p"][1], float(bowl["top"]) + 0.15), tuple(now["q"]), 2, 120, 0.02, 8.0)
            rec["moves"].append("clear " + str(ok))
    now = read_state()
    base = now["j"]
    if base is None:
        rec["stop"] = "joints not readable"
        return {"status": "failed", "evidence": str(rec)}
    for k in range(BP_FINISH_CYCLES):
        if FLAGS["ended"]:
            break
        left = steps_left()
        if left < BP_FINISH_MIN_STEPS:
            rec["stop"] = "only " + str(left) + " control steps left"
            break
        out = [float(v) for v in base]
        out[0] = out[0] + BP_FINISH_SWAY
        try:
            s1 = summarize(move_to_joints(out, tolerance=0.002, max_steps=20))
            if s1["truncated"]:
                bp_note_end(s1)
            if s1["cancelled"]:
                rec["cancels"] = rec["cancels"] + 1
            if FLAGS["ended"]:
                break
            s2 = summarize(move_to_joints([float(v) for v in base], tolerance=0.002, max_steps=20))
            if s2["truncated"]:
                bp_note_end(s2)
            if s2["cancelled"]:
                rec["cancels"] = rec["cancels"] + 1
        except Exception as error:
            rec["stop"] = "raised " + str(error)[:160]
            break
        rec["cycles"] = k + 1
    if rec["stop"] is None:
        if FLAGS["ended"]:
            rec["stop"] = "the episode ended (" + str(BP_STATE["end_reason"]) + ")"
        else:
            rec["stop"] = "all " + str(BP_FINISH_CYCLES) + " cycles sent; no declaration stood"
    print("finish " + str(rec))
    return {"status": "done", "evidence": str(rec)}


# ---------------------------------------------------------------- the account at the end

def bp_relocation_status(facts):
    # ("held" | "violated" | "unknown", text): every bottle the shared skills took, whether it was released upright and stands
    rels = report["bottle"]["relocations"]
    st = read_state()
    held_state, held_text = held_account(st)
    if len(rels) == 0:
        return "held", "no bottle was taken in this episode (no relocation was needed or started)"
    bottles = fget(facts, "bottles")
    lines = []
    bad = []
    unclear = []
    for r in rels:
        res = item_of(r, "result")
        place = item_of(r, "place")
        line = str(item_of(r, "target")) + "->" + str(place) + ": " + str(res) + ", release reading " + str(item_of(r, "release_reading"))
        if res in ("placed", "put back"):
            spot = place
            if res == "put back":
                spot = item_of(r, "target")
            standing = False
            if bottles is not None and spot is not None:
                for b in bottles:
                    if item_of(b, "standing", False) and horizontal(bp_xy(b), (float(spot[0]), float(spot[1]))) <= PLACE_TOL:
                        standing = True
            line = line + ", seen standing there at the last observation: " + str(standing if bottles is not None else None)
            if bottles is not None and not standing:
                unclear.append(line)
        elif res in ("lost",):
            bad.append(line)
        lines.append(line)
    for c in STATE["all_changes"]:
        if item_of(c, "by") == "robot" and item_of(c, "kind") in ("toppled", "moved", "gone", "appeared"):
            bad.append("bottle change " + str(item_of(c, "kind")) + " " + str(item_of(c, "from")) + "->" + str(item_of(c, "to")) + " (hand " + str(item_of(c, "hand_d")) + " m)")
    if held_state in ("in_hand", "dropped"):
        bad.append("a bottle " + ("is still in the hand" if held_state == "in_hand" else "left the hand without a release"))
    text = "relocations: " + "; ".join(lines)[:500] + "; " + held_text[:300]
    if len(bad) > 0:
        return "violated", "; ".join(bad)[:400] + "; " + text
    if len(unclear) > 0:
        return "unknown", "not seen standing at its place at the end: " + "; ".join(unclear)[:300] + "; " + text
    return "held", text


def conclude(facts, history, end):
    try:
        on = facts.get("bowl_on_plate")
        holding = facts.get("holding_bowl")
        goal_seen = item_of(end, "goal_observed", False) is True
        ended_by = item_of(end, "episode_end")
        declared = str(ended_by) == "declared_done"
        real = [c for c in BP_STATE["all_changes"] if item_of(c, "kind") != "not_seen"]
        robot = [c for c in real if item_of(c, "by") == "robot"]
        unattributed = [c for c in real if item_of(c, "by") == "unknown"]
        unseen = [c for c in BP_STATE["all_changes"] if item_of(c, "kind") == "not_seen"]
        bottle_robot = [c for c in STATE["all_changes"] if item_of(c, "by") == "robot" and item_of(c, "kind") != "relocated"]
        drops = BP_STATE["drops"]
        if len(robot) > 0 or len(bottle_robot) > 0:
            r1 = "violated"
        elif len(unattributed) > 0 or len(unseen) > 0 or BP_STATE["obs"] < 2:
            r1 = "unknown"
        else:
            r1 = "held"
        e1 = ("observations " + str(BP_STATE["obs"]) + "; changes of the cream cheese " + str(real)[:300] + "; changes of bottle-like things "
              + str(STATE["all_changes"])[:400] + "; not seen " + str(len(unseen))
              + " (the bottle and the box are watched at observations, between skills; the monitor's events are in the record)")
        released = BP_STATE["released"]
        if len(drops) > 0:
            r2 = "violated"
            e2 = "the bowl left the hand before a set-down: " + str(drops)[:500]
        elif holding is True:
            r2 = "violated"
            e2 = "the bowl is still in the hand at the end"
        elif len(released) > 0 and on is True:
            r2 = "held"
            e2 = "released over the plate " + str(released)[:300] + "; seen resting on it at the last observation"
        elif len(released) == 0 and len(BP_STATE["runs"]) == 0 and on is True:
            r2 = "held"
            e2 = "nothing was handled: the bowl was on the plate from the start"
        else:
            r2 = "unknown"
            e2 = "releases " + str(released)[:300] + "; bowl_on_plate " + str(on)
        r3 = "unknown"
        e3 = ""
        try:
            r3, e3 = bp_relocation_status(facts)
        except Exception as error:
            e3 = "the relocation account raised " + str(error)[:200]
        try:
            g_state, g_text = grasp_account()
            e3 = e3 + "; closes on bottles: " + g_text[:250]
            if g_state == "violated":
                r3 = "violated"
        except Exception:
            pass
        task = "unknown"
        if on is True and holding is not True and r1 != "violated" and r2 != "violated" and r3 != "violated":
            task = "complete"
        elif on is False or r1 == "violated" or r2 == "violated" or r3 == "violated":
            task = "incomplete"
        runs = []
        for r in BP_STATE["runs"]:
            runs.append({"result": item_of(r, "result"), "tries": len(item_of(r, "tries", [])), "stop": str(item_of(r, "stop"))[:160],
                         "carry": item_of(r, "carry"), "set": item_of(r, "set_pose"), "short": item_of(r, "bp-down_short")})
        revision = None
        if not goal_seen and not declared:
            revision = {"what": "the pick or the place of put_bowl_on_plate, the relocation of a bottle, or the perception of bowl, plate and bottle",
                        "why": str(item_of(end, "why", "goal not observed"))[:300],
                        "evidence": [str(runs)[:500], "bowl " + str(facts.get("bowl"))[:200], "plate " + str(facts.get("plate"))[:200],
                                     "bottles " + str(facts.get("bottles"))[:200], "rejected sides " + str(BP_STATE["rejected"][-4:])[:300],
                                     "relocation " + str(STATE.get("reloc_none"))[:200] + "; " + pool_account()[:300]]}
        elif len(robot) > 0 or len(bottle_robot) > 0:
            revision = {"what": "the motion of the step that showed a change near the hand", "why": "a change of another thing was attributed to the robot",
                        "evidence": [str(c)[:200] for c in (robot + bottle_robot)[:3]]}
        return {
            "task": task,
            "requirements": [
                {"name": "no_unintended_toppling_dropping_damage", "status": r1, "evidence": e1[:1100]},
                {"name": "bowl_handled_and_placed_stably", "status": r2, "evidence": e2[:1100]},
                {"name": "relocated_bottle_released_upright_and_stable", "status": r3, "evidence": e3[:1100]},
            ],
            "revision_request": revision,
            "evidence": ("bowl_on_plate " + str(on) + ", holding " + str(holding) + ", goal observed " + str(goal_seen) + ", episode end " + str(ended_by)
                         + "; runs " + str(runs)[:400] + "; finish " + str(BP_STATE["finish"])[:160] + "; bottle checks " + str(BP_STATE["bottle_checks"])[:200]),
        }
    except Exception as error:
        return {"task": "unknown", "requirements": [], "revision_request": None, "evidence": "conclude raised " + str(error)[:300]}


# ---------------------------------------------------------------- the hooks the package's shared skills call (session 2: taken)

def task_bottles(facts):
    # the bottles relocate_bottle is offered for: a standing bottle-like thing where the bowl goes on the plate; else, when no side of
    # the bowl is clear and reachable now, a standing one within BP_BLOCK_R of the bowl or the plate
    standing, lying = bp_bottles_at_plate(facts)
    if len(standing) > 0:
        return standing
    plate = fget(facts, "plate")
    if plate is None:
        return []
    bowl = fget(facts, "bowl")
    near = []
    for b in bp_standing_bottles(facts):
        d_plate = horizontal(bp_xy(b), bp_xy(plate))
        d_bowl = None
        if bowl is not None:
            d_bowl = horizontal(bp_xy(b), bp_xy(bowl))
        if d_plate < BP_BLOCK_R or (d_bowl is not None and d_bowl < BP_BLOCK_R):
            near.append(b)
    if len(near) == 0:
        return []
    if bp_no_plan_now(facts):
        return near
    return []


def task_place_spec(facts, b):
    # the table: its height measured in the frame (surface_z None), the region whose grid the package judges (its box +- 0.16 is the
    # common box of bp_cells), no remembered place of this task, the drawer task's range of set-downs for the class 'similar'
    return {"surface": "table", "surface_z": None, "region": BP_PLACE_REGION, "exclude": [], "step": BP_PLACE_STEP, "reach": BP_PLACE_REACH,
            "min_inset": 0.0, "seeds": [], "experience": BP_PLACE_EXPERIENCE}


def task_place_clear(facts, binding):
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    if px is None or py is None:
        return status("unknown", "no place")
    ok, why = bp_place_rules(facts, px, py)
    if ok is None:
        return status("unknown", why)
    if ok:
        return status("holds", why)
    return status("fails", why)


def task_predict(facts, binding):
    # after a relocation or a set-down of a held bottle: the hand holds no bottle. The plate is predicted nothing of: `moved` (the package's
    # prediction) is what set_down_clear and side_clear read
    out = {}
    if fget(facts, "bottle_in_hand") is not None:
        out["bottle_in_hand"] = False
    return out


def task_carry_things(facts):
    # the bowl, named for the package's clearance rules (its top + 0.07 is below the records' 0.14 carry: it never raises the carry)
    out = []
    bowl = fget(facts, "bowl")
    if bowl is not None and fget(facts, "holding_bowl") is not True:
        try:
            out.append({"name": "bowl", "x": float(bowl["x"]), "y": float(bowl["y"]), "top": float(bowl["top"])})
        except Exception:
            pass
    return out
