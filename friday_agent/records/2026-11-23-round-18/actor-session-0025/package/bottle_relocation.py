import math
report = {
    "observations": [],
    "handle": {},
    "bottle": {"seen": [], "relocation": {}, "relocations": [], "guard": {}, "looks": []},
    "plan": {},
    "gripper": [],
    "moves": [],
    "grasps": [],
    "pulls": [],
    "release": {},
    "verify": [],
    "watch": {},
    "outcome": {"phase": "start"},
    "notes": [],
}
# session 0014 (A14): last_cancel = the text of the last monitor request that cancelled an action, last_reason = the
# first event name in it (the monitor's reason as the program is given it)
FLAGS = {"ended": False, "cancels": 0, "last_cancel": None, "last_reason": None}
FRAME = {"base": "robot_base"}
STATE = {
    "start": None,
    "closed": None,
    "grasp": None,
    "held_last": None,
    "pull_disp": 0.0,
    "t": 90.0,
    "q_pull": None,
    "ik": {},
    "bottle_last": None,
    "placed": None,
    "observations": 0,
    # every relocation started in this episode: {"origin": [x, y], "place": [x, y]}
    "relocations": [],
    # places seen occupied, in the order the observations confirmed them
    "placed_seen": [],
    # S1 (changes.md): the hand positions read since the last observation that saw the bottles (read_state
    # appends every position it reads; no motion is changed by it), the bottles of that observation, and every
    # change of a bottle-like thing found between two observations, with whom it is attributed to
    "path": [],
    "last_bottles": None,
    "last_bottles_obs": 0,
    "all_changes": [],
    "bottle_unanswered": 0,
    # M1: which seeds each solver answer took, by pose key (bookkeeping for the evidence of a binding)
    "ik_seed": {},
    "ik_last": {},
    "ik_fallbacks": 0,
    # M2: why a bottle in the swept volume got no relocation candidate (the last search that had one)
    "reloc_none": None,
    # session 0013: the bottle the relocation holds now ({"origin", "z_meas", "yaw"}), None when nothing is held;
    # the last `moved` list (kept when the segmentation does not answer)
    "holding_bottle": None,
    "moved_last": None,
    # session 0015 (A17, A23): every invalidated grasp condition of this episode: {step, by, condition, binding, seen,
    # skill, binding_effect, state, next_search}; filled by record_invalidation, relocation_facts (state) and
    # relocate_candidates (next_search)
    "invalidations": [],
    # A22: the observation counters at which a bottle was held by the hand (a long move can be the robot's only then)
    "held_obs": [],
    # A21: how the last execution of relocate_bottle ended {result, target, place, obs}
    "last_reloc": None,
    # session 0016 (A28): the other bottles of `bottles` when relocate_execute started ([x, y]); a look calls the bound
    # bottle moved only for a standing thing at a spot none of them stands at
    "look_known": [],
    # session 0016 (A27): every look of the program between two observations: {obs, tag, hand, path, standing}; read by
    # attribute_move (a thing already at its new spot before the hand came near it was moved by the scene)
    "sightings": [],
    # session 0016 (A25): every grasp gate of this episode (verdict present / moved / unverified, by what)
    "gates": [],
    # session 0017 (A31-A35): the frame's cells of the last observation (cache), every solver call of ik_joints, the solver calls
    # the place generator made in this episode, and one record per generation call (bounded)
    "cells_cache": None,
    "ik_calls": 0,
    "gen_ik": 0,
    "generations": [],
}
GRASP_Q = {"q": None, "yaw": 90.0}
# M1: fallback solver calls (start seed, unseeded) allowed in an episode
IK_FALLBACK_MAX = 24
DOWN = (0.0, 1.0, 0.0, 0.0)
HOLD_MIN = 0.04
OPEN_MIN = 0.5
# The wine bottle (as in the program of 0009-0016)
BOTTLE_FALLBACK = {"x": 0.476, "y": -0.060, "top": 0.152}
BOTTLE_AGREE = 0.03
BOTTLE_VIEW_BIAS_X = 0.012
BOTTLE_MIN_SCORE = 0.30
BOTTLE_GRIP_BELOW_TOP = 0.030
BOTTLE_CARRY_LIFT = 0.14
BOTTLE_HELD_MAX = 0.75
PLACE_TOL = 0.05
BOTTLE_PLACE_DZ = -0.004
BOTTLE_PLACE_RETRY_ABOVE = 0.010
BOTTLE_PLACE2_DZ = -0.006
# several bottles (0021: two standing in the swept volume): masks within this distance are one thing; a
# bottle's origin counts as emptied when nothing bottle-like is seen within MOVED_TOL of it
MERGE_TOL = 0.03
MOVED_TOL = 0.03
# S2 (changes.md): where a bottle-like thing counts as on the table. Was x 0.30..0.85, y -0.35..0.45: 0033 and
# 0036 had a bottle moved by the scene to (0.8597, 0.0961) / (0.8598, 0.0516) (obstacles of observation 1/2,
# score 0.957/0.953; frames TJ2W step 349 and 6C6F step 1440 show it standing on the table) that `bottles`
# dropped, so no check saw it move
# (x_min 0.20: the stove parts the prompt returns lie at x50 0.26-0.27 with score <= 0.133, 0033 program-result)
BOTTLE_REGION = {"x_min": 0.20, "x_max": 1.10, "y_min": -0.60, "y_max": 0.60}
# S1: a change of a bottle-like thing is the robot's when the hand passed within ATTRIB_R (horizontal) of where
# the thing stood before (of where it stands now when nothing was seen before). 0034 and 0037: a bottle went
# 0.30-0.41 m into the drawer's path while the hand was at least 0.26 m from where it stood (frames 9XR3/DKLZ
# steps 80/100, VJQS/QKSK steps 940/980); the drawer reaches 0.14 m to each side of the hand
ATTRIB_R = 0.20
# A10 (session 0014): a thing that moved is the robot's only when, besides the hand passing within ATTRIB_R of where it
# was, where it is now is within ATTRIB_R of the hand's path or the move is at most ATTRIB_SHORT (a topple or a push).
# Bottle 0019: the bowl went 0.37 m from (0.4305, -0.0552) to (0.6302, 0.2559) between steps 220 and 240 (frames FXNB,
# 3QZZ) while the hand was above the bottle 0.155 m from it; called "robot" by the horizontal rule alone (judged
# deviated). Bottle 0013: the same jump, "hand path 0.0507 m" (the start pose 0.22 m above the bowl). 0021: a placed
# bottle toppled by the carry lay 0.074 m from where it stood (short: still the robot's)
ATTRIB_SHORT = 0.15
PAIR_MAX = 0.60
# the carry (E1): a standing bottle-like thing within CARRY_CLEAR of the straight carry path lifts the carry so
# that the carried bottle's bottom passes CARRY_MARGIN above its top. 0021 call 100 (bottle-carry-3): the
# carried bottle's bottom 0.14 above the table passed 0.015 m from a placed bottle whose top is 0.152 and
# toppled it (frames LS36 step 1320, N3XW step 1360); the first carry of 0021 passed the other bottle at
# 0.097 m and left it standing (observe-2: (0.3745, 0.0322) against (0.3742, 0.0323) before)
# M4 (changes.md): was 0.07. An unraised carry passed a standing bottle at 0.097 m and left it standing (0021
# relocation 1) and toppled one at 0.015 m (0021 relocation 2); no record has an unraised pass in between. In a
# 0038-like scene the carry to (0.68, 0.22) would pass the placed bottle at 0.0708 m, 1.3 cm below its top,
# unraised. The raised carry is the tried one for such passes (0022, 0023)
CARRY_CLEAR = 0.095
CARRY_MARGIN = 0.05
PLACED_TOP = 0.155
# ---- session 0013 (assumptions.md A1-A9): the constants of the shared skill for both tasks ----
# A5: the neck grasp holds from this reading on (held 0.168-0.181 in drawer 0009-0044 and bottle 0003-0008; a close
# on air read 0.05 in bottle 0008 call 36)
BOTTLE_GRIP_MIN = 0.10
# A8: joint-limit margin a turn needs (bottle 0008 step 1450: yaw -90 at margin 0.15 placed the bottle)
RELOC_MARGIN_MIN = 0.10
# A1: a place whose surface is within this height of the surface the bottle stands on is set down with the table
# rule of the records (drawer); higher, with the contact-stepping rule of the bottle task's records
SAME_LEVEL_TOL = 0.01
# A1/A2/A3: the bottle task's rules (bottle 0003-0008): the carried bottle's bottom passes CARRY_ABOVE over a raised
# surface and over a thing a task names within CARRY_PATH_R of the path (a box: within CLEAR_BOX_M of it); the empty
# hand passes CLEAR_ABOVE over them; the set-down starts PLACE_ABOVE over the expected contact and steps down by
# PLACE_STEP from PLACE_PRESS below it until the hand stops PLACE_BLOCKED short; the hand rises RISE_ABOVE after
CARRY_ABOVE = 0.07
CARRY_PATH_R = 0.10
CLEAR_ABOVE = 0.06
CLEAR_BOX_M = 0.08
PLACE_ABOVE = 0.04
PLACE_PRESS = 0.012
PLACE_STEP = 0.012
PLACE_STEPS = 5
PLACE_BLOCKED = 0.006
RISE_ABOVE = 0.10
# completion on a raised surface: the bottle's bottom within -0.03/+0.05 of the surface (bottle task's on-top rule)
PLACE_CHECK_BELOW = 0.03
PLACE_CHECK_ABOVE = 0.05
# A4: the look at the bound bottle: a standing shape within LOOK_NEAR is it; one at LOOK_AWAY or more is another;
# re-aim when it is more than LOOK_REAIM off the binding
LOOK_NEAR = 0.04
LOOK_AWAY = 0.06
LOOK_REAIM = 0.015
LOOK_MIN_SPAN = 0.06
# A3: the via point of the records' return (drawer 0009-0044), raised over named things when needed
HOME_VIA = (0.50, 0.10, 0.30)
# the bottle task's rule (bottle 0003-0008, never applied): no relocation is started with fewer steps left
# session 0018 (A43): was 900. Under checked paths a relocation took 1148-1428 control steps (drawer 0122 1176, 0123 1369/1148,
# 0124 1332, 0128 1428)
RELOCATE_MIN_STEPS = 1450
# A14 (session 0014): the reason under which relocate_execute returns `cancelled` when a monitor cancel during the
# approach was followed by a look that saw the bound bottle elsewhere (declared in the entry: then failed)
MOVED_REASON = "bottle_moved"
# A17 (session 0015): the evidence prefix of an execution the program's own look stopped because the bound bottle left
# its binding (no monitor cancel); declared nowhere as a cancel reason: such an execution returns failed
GRASP_INVALID = "grasp_invalid"
# A24 (session 0015): a mask of the bottle prompt with score >= LOOK_LOW_MIN, at least LOOK_LOW_POINTS points and its
# lowest tenth at the table (z10 <= LOOK_LOW_Z10) within LOOK_NEAR of the binding means "something is there": the look
# never calls the bound bottle moved then. Bottle 0025 feature step 260 (hand at the neck): the bottle's best mask
# scored 0.361 (0.92 before), p05-p95 z 0.080, close to BOTTLE_MIN_SCORE and LOOK_MIN_SPAN
LOOK_LOW_MIN = 0.05
LOOK_LOW_POINTS = 150
LOOK_LOW_Z10 = 0.05
# A22 (session 0015): a thing moved farther than ATTRIB_SHORT is the robot's only when the hand held a bottle since the
# previous observation (and the new spot is within ATTRIB_R of the path), or when the new spot is within ATTRIB_PUSH of
# the path (a push). Drawer 0053: the scene's 0.348 m move ended 0.209 m from the return path while nothing was held
ATTRIB_PUSH = 0.12
# A25 (session 0016): the evidence prefix of an execution that withheld the close because neither camera showed the bound
# bottle at the binding nor elsewhere (insufficient evidence); declared nowhere as a cancel reason: such an execution
# returns failed. Bottle 0072: the look at step 271 saw nothing (best mask 0.0166, overlay 84B6), the close was sent and
# read 0.05; the bottle stood at (0.3547, -0.0397), hidden behind the arm
GRASP_UNVERIFIED = "grasp_unverified"
# A26 (session 0016): the hand camera. A mask of the bottle prompt with score >= HAND_LOOK_MIN and >= HAND_LOOK_POINTS
# points whose median is within HAND_NEAR of the binding and whose z90 reaches HAND_REACH_DZ below the grasp height is
# the bound bottle (the cork and neck between the fingers: frames 49QM step 249, G2ZS step 260 of bottle 0072); one of
# score >= BOTTLE_MIN_SCORE LOOK_AWAY or more away with z90 >= HAND_AWAY_Z90 is a bottle elsewhere. Never segmented in
# a record: hypothesis
HAND_CAM = "robot0_eye_in_hand"
HAND_LOOK_MIN = 0.15
HAND_LOOK_POINTS = 60
HAND_NEAR = 0.04
HAND_REACH_DZ = 0.04
HAND_AWAY_Z90 = 0.09
# A27 (session 0016): a sighting keeps the standing things with their lowest tenth at the table (z10 <= SIGHT_Z10) that
# are not at the hand (SIGHT_HAND_R): the things the hand does not hold
SIGHT_Z10 = 0.06
SIGHT_HAND_R = 0.05
# ---- session 0017 (A30): a move the program's own look saw before any close, with no sideways hand travel near it, is the scene's.
# Drawer 0078: the scene moved the bound bottle (0.4497, -0.0548) -> (0.3501, -0.0607) during the descent; gate pre-close-0 (step 286)
# saw it at the new spot and sent no close; the 0.15 m short-move rule called it "robot (hand 0.0001 m)"
LOW_Z = 0.20
PUSH_NEAR = 0.10
PUSH_TRAVEL_MIN = 0.02
SEEN_TO_TOL = 0.08
# ---- session 0017 (A31-A35): placement candidates from the current frame. Cells of CELL m keep their highest point (frames 0076/0086
# step 0: table -11 mm in every table cell, cabinet top 215-216 mm, cream cheese +7, plate rim +5..+8, stove +13/+20; no point behind
# the wine rack and the bottles). A cell is support within LEVEL_TOL of the surface, occupied above, below under it, unknown without a
# point (never free). A bottle's footprint (FOOT_R) needs SUPPORT_MIN support and no occupied cell; known bottles are disks (BOTTLE_R,
# lying LYING_R) whose cells (DISK_EXCL) the disk stands for; the body gap to a disk >= GAP_DISK_MIN (drawer 0021/0041/0044/0050/0075:
# 0.008 stood), to an occupied cell centre (less half a cell) >= GAP_CELL_MIN (hypothesis)
CELL = 0.015
CELL_POINTS_MAX = 100000
CELL_MARGIN = 0.16
LEVEL_TOL = 0.006
FOOT_R = 0.035
SUPPORT_MIN = 0.85
RING_R = 0.07
INSET_MAX = 0.09
BOTTLE_R = 0.035
LYING_R = 0.08
DISK_EXCL = 0.05
# session 0018 (A41): was 0.005. Drawer 0106: places 0.0762 apart (gap 0.006), bottle_lying at 1540; every two-bottle place of
# 0093/0099/0123 kept >= 0.0245 and stood; the checked descent's spheres reach beyond the carried cylinder (api.md)
GAP_DISK_MIN = 0.02
GAP_CELL_MIN = 0.02
GAP_CAP = 0.15
# distinct candidates of one bottle, the radius of a remembered place, and the bounds of one generation call / of the episode
DISTINCT = 0.05
SEED_R = 0.03
GRID_MAX = 200
GEN_IK_CALL = 30
GEN_IK_EPISODE = 240
REJECT_LOG = 6
POOL_MAX = 6
CLASS_ORDER = {"observed": 0, "similar": 1, "untested": 2, "failed_here": 3}
JOINT_LO =(-2.8973, -1.7628, -2.8973, -3.0718, -2.8973, -0.0175, -2.8973)
JOINT_HI = (2.8973, 1.7628, 2.8973, -0.0698, 2.8973, 3.7525, 2.8973)


def note(text):
    report["notes"].append(text)
    print(text)


def rounded(values, digits=4):
    return [round(float(v), digits) for v in values]


def rounded_stats(stats):
    out = {}
    for key in stats:
        if key == "n":
            out[key] = stats[key]
        else:
            out[key] = round(float(stats[key]), 4)
    return out


def quantile(values, fraction):
    ordered = sorted(values)
    if len(ordered) == 0:
        return None
    return ordered[int(round((len(ordered) - 1) * fraction))]


def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def qnormalize(q):
    n = math.sqrt(sum(float(v) * float(v) for v in q))
    return tuple(float(v) / n for v in q)


def tilted(angle_deg):
    # rotation about the base x axis by -angle applied to DOWN (the same quaternions as in 0002-0016):
    # 90 is level (gripper axis along -y), 60 is 30 degrees tips-down
    half = angle_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), -math.sin(half), 0.0, 0.0), DOWN))


def yawed_down(yaw_deg):
    half = yaw_deg * math.pi / 360.0
    return qnormalize(qmul((math.cos(half), 0.0, 0.0, math.sin(half)), DOWN))


GRASP_Q["q"] = yawed_down(90.0)


def quat_angle_deg(a, b):
    na = math.sqrt(sum(float(v) * float(v) for v in a))
    nb = math.sqrt(sum(float(v) * float(v) for v in b))
    dot = abs(sum(float(a[i]) * float(b[i]) for i in range(4))) / (na * nb)
    if dot > 1.0:
        dot = 1.0
    return math.degrees(2.0 * math.acos(dot))


def distance(a, b):
    return math.sqrt(sum((float(a[i]) - float(b[i])) ** 2 for i in range(3)))


def horizontal(a, b):
    return math.sqrt((float(a[0]) - float(b[0])) ** 2 + (float(a[1]) - float(b[1])) ** 2)


def par(binding, key, default=None):
    try:
        return binding["parameters"][key]
    except Exception:
        return default


def fget(facts, name, default=None):
    try:
        value = facts.get(name)
    except Exception:
        return default
    if value is None:
        return default
    return value


def item_of(d, key, default=None):
    try:
        value = d[key]
    except Exception:
        return default
    if value is None:
        return default
    return value


def status(state, evidence):
    return {"status": state, "evidence": evidence}


def entry_of(item, keys):
    # item[k1][k2]... or None
    value = item
    for key in keys:
        try:
            value = value[key]
        except Exception:
            return None
    return value


RUN_STATES = ("done", "failed", "cancelled")


def exec_status(item):
    # how a history entry's execution ended. 0038 conclusion: 'execution None' for both steps, so neither
    # ['execution']['status'] nor ['status'] is where the planner keeps it; several names are asked (bookkeeping)
    for keys in (["execution", "status"], ["execution_status"], ["executed", "status"], ["execute", "status"],
                 ["result", "status"], ["status"], ["execution"], ["ended"], ["outcome"]):
        value = entry_of(item, keys)
        if value is None:
            continue
        text = str(value)
        if text in RUN_STATES:
            return text
        inner = entry_of(value, ["status"])
        if inner is not None and str(inner) in RUN_STATES:
            return str(inner)
    return None


def past(history, skill):
    # the executed skills of this episode with this name: their parameters and whether they went wrong.
    # S3 (changes.md): "bad" is an execution that failed or was cancelled, or a judgement 'failed' (a prediction
    # contradicted, completion failed). A step judged only 'deviated' is not bad: 0034 step 349 held the bar
    # (holding_handle and grasp_depth confirmed) and was judged deviated for a bottle the scene moved; the old
    # text test ('deviated' in the record) put the 'first' grasp behind three re-grasps and the search had to be
    # widened (search 2, step 1503)
    out = []
    try:
        items = list(history)
    except Exception:
        return out
    for item in items:
        text = str(item)
        name = entry_of(item, ["skill"])
        if name is not None:
            if str(name) != skill:
                continue
        elif skill not in text:
            continue
        params = entry_of(item, ["binding", "parameters"])
        judgement = None
        for key in ("judgement", "judged", "verdict"):
            value = entry_of(item, [key])
            if value is not None:
                judgement = str(value)
                break
        run = exec_status(item)
        if judgement is None and run is None:
            bad = ("'failed'" in text) or ('"failed"' in text)
        else:
            bad = judgement == "failed" or str(run) in ("failed", "cancelled")
        out.append({"bad": bad, "params": params, "judgement": judgement, "run": None if run is None else str(run)})
    return out


def steps_left():
    context = None
    try:
        context = get_task_context()
    except Exception:
        return 2000
    meta = None
    try:
        meta = context.metadata
    except Exception:
        meta = None
    if meta is None:
        try:
            meta = context["metadata"]
        except Exception:
            meta = None
    try:
        return int(meta["episode_steps_remaining"])
    except Exception:
        return 2000


def steps_used():
    # (session 0015, A23) the control steps of the episode used so far (the reset's settle steps included), None when
    # unreadable: the step an invalidation is recorded at
    try:
        context = get_task_context()
    except Exception:
        return None
    meta = None
    try:
        meta = context.metadata
    except Exception:
        meta = None
    if meta is None:
        try:
            meta = context["metadata"]
        except Exception:
            meta = None
    try:
        return int(meta["episode_steps_used"])
    except Exception:
        return None


def read_state():
    state = get_robot_state()
    pose = state.end_effector_poses["primary"]
    grip = -1.0
    try:
        grip = float(state.gripper_positions["primary"])
    except Exception:
        grip = -1.0
    try:
        FRAME["base"] = state.base_frame
    except Exception:
        pass
    raw = None
    joints = None
    try:
        raw = state.joint_positions["primary"]
        joints = [float(v) for v in raw]
    except Exception:
        joints = None
    # S1: every hand position read is kept for the attribution of changes (bookkeeping only)
    try:
        STATE["path"].append([round(float(pose.position[0]), 4), round(float(pose.position[1]), 4), round(float(pose.position[2]), 4)])
        if len(STATE["path"]) > 600:
            STATE["path"] = STATE["path"][-600:]
    except Exception:
        pass
    return {
        "p": [float(v) for v in pose.position],
        "q": [float(v) for v in pose.quaternion_wxyz],
        "g": grip,
        "j": joints,
        "j_raw": raw,
    }


def cancel_reason(text):
    # A14 (session 0014): the first event name in the text of a monitor request: the value after 'event': or 'what':
    # (the drawer monitor names its events under "event", the bottle monitor under "what"); the request itself when
    # no event is named (for instance declare_done)
    t = str(text)
    best = None
    for key in ("'event': '", "'what': '", '"event": "', '"what": "'):
        i = t.find(key)
        if i < 0:
            continue
        if best is None or i < best[0]:
            best = [i, key]
    if best is not None:
        start = best[0] + len(best[1])
        end = start
        while end < len(t) and end - start < 60 and t[end] not in ("'", '"'):
            end = end + 1
        return t[start:end]
    i = t.find("'request': '")
    if i >= 0:
        start = i + len("'request': '")
        end = start
        while end < len(t) and end - start < 30 and t[end] != "'":
            end = end + 1
        return t[start:end]
    return "monitor_cancel"


def summarize(result):
    info = {"ok": False, "status": "unknown", "steps": -1, "truncated": False, "cancelled": False}
    try:
        info["ok"] = bool(result.ok)
    except Exception:
        pass
    try:
        info["status"] = str(result.status)
    except Exception:
        pass
    try:
        info["steps"] = int(result.steps_executed)
    except Exception:
        pass
    try:
        info["truncated"] = bool(result.truncated)
    except Exception:
        pass
    if not info["ok"]:
        text = info["status"]
        try:
            text = text + " " + str(result.error.code)
        except Exception:
            pass
        request = None
        try:
            request = result.error.details["monitor_request"]
        except Exception:
            request = None
        if request is not None:
            info["monitor_request"] = str(request)[:200]
            text = text + " " + str(request)
        if "cancel" in text.lower():
            info["cancelled"] = True
            FLAGS["cancels"] = FLAGS["cancels"] + 1
            # A14: keep what the monitor said (its first event name is the reason the program acts on)
            if request is not None:
                FLAGS["last_cancel"] = str(request)[:2000]
                FLAGS["last_reason"] = cancel_reason(FLAGS["last_cancel"])
                info["reason_event"] = FLAGS["last_reason"]
    if info["truncated"]:
        FLAGS["ended"] = True
        try:
            info["reason"] = str(result.error.details["reason"])
        except Exception:
            pass
    return info


def move(label, position, quat, tries=3, max_steps=200, pos_tol=0.010, ang_tol=4.0, tolerance=0.01, stop_on_cancel=False):
    # stop_on_cancel (A14, session 0014): a monitor cancel ends the move (no further try); the caller decides what
    # follows. Default False: another try after a cancel, as in every record
    target = tuple(float(v) for v in position)
    orientation = tuple(float(v) for v in quat)
    entry = {"label": label, "target": rounded(target), "tries": [], "reached": False}
    best = None
    now = None
    for attempt in range(tries):
        if FLAGS["ended"]:
            entry["skipped"] = "episode ended"
            break
        result = move_to_pose(Pose(target, orientation, FRAME["base"]), tolerance=tolerance, max_steps=max_steps)
        info = summarize(result)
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
            entry["cancelled"] = entry.get("cancelled", 0) + 1
            if stop_on_cancel:
                entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
                break
            continue
        score = pos_err + 0.002 * ang_err
        if best is not None and best - score < 0.002:
            entry["stalled"] = True
            break
        best = score
    if now is None:
        now = read_state()
    report["moves"].append(entry)
    last = {}
    if len(entry["tries"]) > 0:
        last = entry["tries"][-1]
    # ENGINEERING E1 (operator, framework 0.19.0; not written by an actor): how this call ended, for a caller that has
    # to tell a move that was refused before any control step from one that was sent and ended short
    sent_steps = 0
    refused = False
    for t in entry["tries"]:
        if t["steps"] > 0:
            sent_steps = sent_steps + t["steps"]
        elif not t["ok"] and not t["cancelled"] and not t["truncated"]:
            refused = True
    STATE["last_move"] = {"label": label, "sent": sent_steps, "refused": refused and sent_steps == 0, "checked": False,
                          "reached": entry["reached"], "status": str(item_of(last, "status"))[:120]}
    print("move " + label + " reached=" + str(entry["reached"]) + " tries=" + str(len(entry["tries"])) + " last=" + str(last))
    return entry["reached"], now


# ---------------------------------------------------------------------------------------------------------------------
# ENGINEERING E2 (operator, framework 0.19.0; not written by an actor). Moves on paths the planner that checks
# collisions validated (api.md: plan_motion, execute_trajectory; skill_guide.md, section 14). The user's instruction of
# 2026-11-19: "Cancellation must discard the remaining motion; do not silently resend it or fall back to unchecked
# interpolation." A refusal and a missing answer send no control step and are told as what they are.
CHECKED_RETRY = 1
# session 0018 (A39, execution): a refusal of these kinds says the planner's search found no path, not that the goal collides; one more
# request of the same move (within the same 1 + CHECKED_RETRY requests). Drawer 0128 step 483: the carry refused `no_result`, the
# same carry validated at step 0; the only refusal in the records
CHECKED_RETRY_KINDS = ("no_result", "plan_failed")
CHECKED_REFUSED_RETRY = 1
CHECKED_SETTLE_STEPS = 30
RELEASE_MAX_ABOVE = 0.02


def held_things(hand_xyz, held):
    # the bottle in the hand as a standing cylinder in the base frame, where it is with the hand at hand_xyz: `held` is
    # {"below": hand height above the bottle's bottom at the grasp, "above": the bottle's top above the hand}
    if held is None:
        return None
    x = float(hand_xyz[0])
    y = float(hand_xyz[1])
    z = float(hand_xyz[2])
    return [{"shape": "cylinder", "bottom": [x, y, z - float(held["below"])], "top": [x, y, z + float(held["above"])], "radius": BOTTLE_R}]


def held_absent(hand_xyz, held):
    # session 0019 (A45, execution): the held bottle's own cylinder where it is now, widened by HELD_ABSENT_PAD: its points are the
    # carried thing, not an obstacle of the path (relocate_validate leaves the bottle's points out the same way, `standing`)
    if held is None:
        return None
    x = float(hand_xyz[0])
    y = float(hand_xyz[1])
    z = float(hand_xyz[2])
    return [{"shape": "cylinder", "bottom": [x, y, z - float(held["below"]) - HELD_ABSENT_PAD], "top": [x, y, z + float(held["above"]) + 2.0 * HELD_ABSENT_PAD],
             "radius": BOTTLE_R + HELD_ABSENT_PAD}]


# session 0019 (A45): widening of the held bottle's cylinder left out of a carried request after its first answer was not `validated`
HELD_ABSENT_PAD = 0.01


def bottle_in_hand_now(st):
    # session 0019 (A47): a bottle the shared skill took is still in the hand: holding_bottle set (cleared at a release or a loss) and the
    # reading of fingers stopped on something (HOLD_MIN, BOTTLE_HELD_MAX). Read by both tasks' observe and by the guards of the skills
    try:
        g = float(st["g"])
    except Exception:
        return False
    return STATE.get("holding_bottle") is not None and g > HOLD_MIN and g < BOTTLE_HELD_MAX


def checked_plan(label, position, quat, carried, absent, start, hold):
    # one request to the planner that checks collisions. Nothing moves. status: validated / refused / unknown
    told = {"label": label, "target": rounded(position), "status": "unknown", "kind": "raised", "plan": None, "waypoints": None}
    try:
        goal = Pose(tuple(float(v) for v in position), tuple(float(v) for v in quat), FRAME["base"])
        strategy = MotionStrategy(pose_planner="curobo-integrated")
        if start is None:
            result = plan_motion(goal, strategy=strategy, carried=carried, absent=absent, hold_orientation=hold)
        else:
            result = plan_motion(goal, start, strategy=strategy, carried=carried, absent=absent, hold_orientation=hold)
        motion = result.diagnostics["motion"]
        told["status"] = str(motion["status"])
        told["kind"] = motion.get("kind")
        told["waypoints"] = motion.get("waypoints")
        told["duration_s"] = motion.get("duration_s")
        told["turned_deg"] = motion.get("max_orientation_deviation_deg")
        if told["status"] == "validated" and bool(result.ok):
            told["plan"] = result
        elif told["status"] == "validated":
            told["status"] = "unknown"
            told["kind"] = "no_plan"
    except Exception as error:
        told["error"] = str(error)[:160]
    STATE["checked_plans"] = item_of(STATE, "checked_plans", 0) + 1
    return told


def plan_brief(plan):
    return {"status": plan["status"], "kind": plan["kind"], "waypoints": plan["waypoints"]}


def free_move(label, position, quat, held=None, hold=False, pos_tol=0.010, ang_tol=4.0, line=False):
    # a move on a checked path. Returns (state, now): reached / refused (the planner has no path) / unknown (no answer
    # about a path) / cancelled (a monitor; the rest of the path is discarded) / short (sent; the hand ended away from
    # the target) / ended. refused and unknown sent no control step. Session 0021 (A54): line=True (carry_checked only): after a search
    # without an answer, or without a path (no_result / plan_failed), the straight way is checked by check_motion (line_move) and sent only
    # when that check validated it; nothing unchecked is sent here.
    target = tuple(float(v) for v in position)
    orientation = tuple(float(v) for v in quat)
    entry = {"label": label, "target": rounded(target), "checked": True, "tries": [], "reached": False, "state": "unknown", "kind": None}
    now = read_state()
    sent_steps = 0
    refused_retries = 0
    for attempt in range(1 + CHECKED_RETRY):
        if FLAGS["ended"]:
            entry["state"] = "ended"
            break
        # session 0019 (A45): the first request as in session 0018; a request after an answer that was not `validated` leaves the held
        # bottle's own points out (absent), as the validation does. The record keeps which request answered
        absent = None
        if held is not None and attempt > 0:
            absent = held_absent(now["p"], held)
        plan = checked_plan(label, target, orientation, held_things(now["p"], held), absent, None, hold)
        info = plan_brief(plan)
        info["attempt"] = attempt
        if absent is not None:
            info["absent"] = "held bottle"
        entry["tries"].append(info)
        entry["kind"] = plan["kind"]
        if plan["status"] == "refused":
            entry["state"] = "refused"
            # session 0018 (A39): a search failure is asked once more; a refusal that names a collision or the goal is final
            if str(plan["kind"]) in CHECKED_RETRY_KINDS and refused_retries < CHECKED_REFUSED_RETRY:
                refused_retries = refused_retries + 1
                info["asked_again"] = "refused " + str(plan["kind"]) + ": one more request"
                continue
            break
        if plan["status"] != "validated":
            entry["state"] = "unknown"
            if line and held is not None:
                # session 0021 (A45 contradicted, A54): a second search with the held bottle's points left out was never answered in any
                # record (drawer 0214/0223/0231/0238/0239, bottle 0217/0235/0240: all timeout); the straight way is checked in its place
                info["then"] = "check of the straight way in place of a second search"
                break
            continue
        path = plan["plan"].trajectory
        sent = summarize(execute_trajectory(path))
        info["sent"] = sent
        if sent["steps"] > 0:
            sent_steps = sent_steps + sent["steps"]
        now = read_state()
        if sent["truncated"]:
            entry["state"] = "ended"
            break
        if sent["cancelled"]:
            entry["state"] = "cancelled"
            entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
            break
        pos_err = distance(now["p"], target)
        ang_err = quat_angle_deg(now["q"], orientation)
        if (pos_err > pos_tol or ang_err > ang_tol) and sent["ok"]:
            # the arm lags the path: a servo to the last configuration of the same checked path (no other path is made)
            settle = None
            try:
                settle = summarize(move_to_joints(path.joint_positions[len(path.joint_positions) - 1], tolerance=0.005, max_steps=CHECKED_SETTLE_STEPS))
            except Exception as error:
                info["settle_error"] = str(error)[:120]
            if settle is not None:
                info["settle"] = settle
                if settle["steps"] > 0:
                    sent_steps = sent_steps + settle["steps"]
                now = read_state()
                if settle["truncated"]:
                    entry["state"] = "ended"
                    break
                if settle["cancelled"]:
                    entry["state"] = "cancelled"
                    entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
                    break
                pos_err = distance(now["p"], target)
                ang_err = quat_angle_deg(now["q"], orientation)
        info["pos_err"] = round(pos_err, 4)
        info["ang_err_deg"] = round(ang_err, 2)
        info["at"] = rounded(now["p"])
        info["grip"] = round(now["g"], 3)
        if pos_err <= pos_tol and ang_err <= ang_tol:
            entry["reached"] = True
            entry["state"] = "reached"
            break
        entry["state"] = "short"
    # session 0021 (A54): the search gave no answer, or found no path (a search failure, not a collision), and nothing was sent: the straight
    # way is checked by check_motion and sent only when validated. Its answer decides; an unanswered check leaves the search's verdict
    cancelled_any = entry["state"] == "cancelled"
    line_state = None
    line_refused = False
    line_fraction = None
    line_kind = None
    if (line and sent_steps == 0 and not FLAGS["ended"]
            and (entry["state"] == "unknown" or (entry["state"] == "refused" and str(entry["kind"]) in CHECKED_RETRY_KINDS))):
        l_state, now, l_entry = line_move(label, target, orientation, held, pos_tol, ang_tol)
        entry["line"] = l_entry
        line_state = l_state
        line_kind = item_of(l_entry, "kind")
        line_fraction = line_at_fraction(l_entry)
        sent_steps = sent_steps + item_of(l_entry, "sent", 0)
        if l_state == "refused":
            line_refused = True
        if l_state == "cancelled":
            cancelled_any = True
            entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
        if l_state != "unknown":
            entry["state"] = l_state
            entry["kind"] = l_entry["kind"]
            entry["reached"] = l_state == "reached"
    report["moves"].append(entry)
    # session 0020 (A50): whether any request of this move was refused (a refusal is never followed by place_descend)
    any_refused = line_refused
    for t in entry["tries"]:
        if str(item_of(t, "status")) == "refused":
            any_refused = True
    STATE["last_move"] = {"label": label, "sent": sent_steps, "refused": entry["state"] == "refused", "checked": True,
                          "reached": entry["reached"], "status": entry["state"], "kind": entry["kind"], "any_refused": any_refused,
                          "line": line_state, "line_refused": line_refused, "cancelled_any": cancelled_any,
                          "line_kind": line_kind, "line_at_fraction": line_fraction,
                          "checked_by": "check_motion" if line_state not in (None, "unknown") else "plan_motion"}
    print("checked move " + label + " state=" + entry["state"] + " kind=" + str(entry["kind"]) + " line=" + str(line_state) + " tries=" + str(entry["tries"])[:300])
    return entry["state"], now


def line_at_fraction(l_entry):
    # session 0022 (A60): how far along the checked straight way its first point that is not free lies (the last check of the entry), or None
    tries = item_of(l_entry, "tries", [])
    if len(tries) == 0:
        return None
    return as_float(item_of(tries[len(tries) - 1], "at_fraction"))


def carry_checked(label, position, quat, held, pos_tol=0.015, ang_tol=6.0, surface=None):
    # a move with the bottle in the hand on a checked path, the orientation of the hand held. A monitor's cancel
    # discards the rest of the path; then one look at what stands on the table (no control step) and one new request
    # from where the hand is. Returns (state, now) as free_move
    # session 0021 (A54): line=True: when the search gives no answer (or finds no path), the straight way is checked (check_motion)
    # session 0023 (A64): `surface` is the height of the surface below the target (the set-down's surface for a way down; None: the surface
    # the bottle was taken from), read by the frame's judgement of the held bottle's way in held_fallback
    state, now = free_move(label, position, quat, held, True, pos_tol, ang_tol, True)
    if state == "cancelled" and not FLAGS["ended"] and now["g"] > HOLD_MIN:
        look_bottles("cancel-" + label)
        note("monitor cancel (" + str(FLAGS.get("last_reason")) + ") during " + label + ": the rest of the path was discarded; a new path is asked from where the hand is")
        state, now = free_move(label + "-after-cancel", position, quat, held, True, pos_tol, ang_tol, True)
    # session 0023 (A64/A68; replaces the rounds of A59, 0 of 30 answered in drawer 0256-0286): neither the carried search nor the carried
    # check gave an answer and nothing was sent: the arm alone is checked (check_motion without `carried`, the held bottle `absent`) and the
    # held bottle's way is judged on a fresh frame; sent once only when both are free
    if state == "unknown" and not FLAGS["ended"] and now["g"] > HOLD_MIN and item_of(STATE["last_move"], "sent", 0) <= 0 and held is not None:
        if surface is None:
            surface = float(item_of(STATE, "carry_bottom", 0.0))
        state, now = held_fallback_move(label, position, quat, held, pos_tol, ang_tol, surface)
    return state, now


# ---- session 0023 (A64, execution): a held move whose carried search and carried check gave no answer (drawer 0256/0257/0276/0278/0285/0286:
# 10 of 10 carried checks `timeout` in each, the rounds of A59 included; uncarried plans were validated in every run). Two parts, both needed:
# the held bottle's way on a fresh agentview frame (a way down: the footprint at the target, as place_descend; a way across: a corridor of
# BOTTLE_R + CORRIDOR_PAD around the segment cropped HELD_CLEAR below the bottle's bottom), and the arm by check_motion of the same straight way
# without `carried`, the held bottle `absent` (its own points are not an obstacle of the fingers). Sent once by execute_trajectory; a cancel
# discards the rest. Occupied or refused: a refusal (no unchecked motion follows); unseen or unanswered: unknown
HELD_CLEAR = 0.02
CORRIDOR_PAD = 0.02
CORRIDOR_SEEN_MIN = 0.5
VERTICAL_XY = 0.02


def held_corridor(start_p, target, held, surface):
    # returns {"verdict": free / occupied / unknown, cells, seen, occupied, crop_top, tops}; no control step, not a perception call
    below = float(item_of(held, "below", 0.15))
    top_z = min(float(start_p[2]), float(target[2])) - below - HELD_CLEAR
    surface = float(surface)
    out = {"verdict": "unknown", "rule": "corridor", "crop_top": round(top_z, 4), "surface": round(surface, 4), "cells": 0, "seen": 0, "occupied": 0, "tops": []}
    if top_z < surface + RECHECK_Z_LO + 0.01:
        out["why"] = "the held bottle's way is too low for the corridor rule"
        return out
    r = BOTTLE_R + CORRIDOR_PAD
    x0 = min(float(start_p[0]), float(target[0])) - r - 0.02
    x1 = max(float(start_p[0]), float(target[0])) + r + 0.02
    y0 = min(float(start_p[1]), float(target[1])) - r - 0.02
    y1 = max(float(start_p[1]), float(target[1])) + r + 0.02
    try:
        cells, info = scene_cells((x0, y0, surface - 0.06), (x1, y1, top_z), True)
    except Exception as error:
        out["why"] = "cells: " + str(error)[:120]
        return out
    total = 0
    seen = 0
    occ = 0
    tops = []
    for i in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
        for j in range(int(math.floor(y0 / CELL)), int(math.floor(y1 / CELL)) + 1):
            k = (i, j)
            c = cell_centre(k)
            if seg_dist(c, start_p, target) > r:
                continue
            total = total + 1
            z = cells.get(k)
            if z is None:
                continue
            seen = seen + 1
            if z >= top_z - 0.01:
                occ = occ + 1
                tops.append([round(z - surface, 3), round(horizontal(c, start_p), 3)])
    out["cells"] = total
    out["seen"] = seen
    out["occupied"] = occ
    out["tops"] = tops[:FOOT_TOPS_MAX]
    if occ >= RECHECK_OCC_MIN:
        out["verdict"] = "occupied"
    elif total > 0 and float(seen) / float(total) >= CORRIDOR_SEEN_MIN:
        out["verdict"] = "free"
    else:
        out["why"] = str(seen) + " of " + str(total) + " corridor cells seen (" + str(item_of(info, "error")) + ")"
    return out


def send_validated(path, target, orientation, pos_tol, ang_tol, info):
    # sends a path that a check validated, once; the same 30-step settle as free_move. Returns (state, now, steps): reached / short /
    # cancelled (the rest is discarded) / ended
    steps = 0
    sent = summarize(execute_trajectory(path))
    info["sent"] = sent
    if sent["steps"] > 0:
        steps = steps + sent["steps"]
    now = read_state()
    if sent["truncated"]:
        return "ended", now, steps
    if sent["cancelled"]:
        info["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
        return "cancelled", now, steps
    pos_err = distance(now["p"], target)
    ang_err = quat_angle_deg(now["q"], orientation)
    if (pos_err > pos_tol or ang_err > ang_tol) and sent["ok"]:
        settle = None
        try:
            settle = summarize(move_to_joints(path.joint_positions[len(path.joint_positions) - 1], tolerance=0.005, max_steps=CHECKED_SETTLE_STEPS))
        except Exception as error:
            info["settle_error"] = str(error)[:120]
        if settle is not None:
            info["settle"] = settle
            if settle["steps"] > 0:
                steps = steps + settle["steps"]
            now = read_state()
            if settle["truncated"]:
                return "ended", now, steps
            if settle["cancelled"]:
                info["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
                return "cancelled", now, steps
            pos_err = distance(now["p"], target)
            ang_err = quat_angle_deg(now["q"], orientation)
    info["pos_err"] = round(pos_err, 4)
    info["ang_err_deg"] = round(ang_err, 2)
    info["at"] = rounded(now["p"])
    info["grip"] = round(now["g"], 3)
    if pos_err <= pos_tol and ang_err <= ang_tol:
        return "reached", now, steps
    return "short", now, steps


def held_fallback(label, target, quat, held, pos_tol, ang_tol, surface):
    # returns (state, now, entry); entry goes to report["moves"]
    now = read_state()
    target = tuple(float(v) for v in target)
    orientation = tuple(float(v) for v in quat)
    entry = {"label": label + "-arm", "checked_by": "check_motion (arm; held bottle absent) + frame (held bottle's way)", "target": rounded(target),
             "tries": [], "state": "unknown", "kind": None, "sent": 0, "step": steps_used()}
    d_xy = horizontal(now["p"], target)
    if d_xy <= VERTICAL_XY and target[2] < now["p"][2] - 0.005:
        gate = footprint_check(target[0], target[1], surface, now["p"][2], PLACE_SEEN_MIN, PLACE_CHECK_R)
        gate["rule"] = "footprint"
        entry["frame"] = footprint_brief(gate)[:220]
    elif d_xy <= VERTICAL_XY:
        gate = {"verdict": "free", "rule": "up"}
        entry["frame"] = "the way goes up: nothing below the bottle is in its way"
    else:
        gate = held_corridor(now["p"], target, held, surface)
        entry["frame"] = ("corridor " + str(gate["verdict"]) + " " + str(gate["occupied"]) + " occupied, " + str(gate["seen"]) + "/" + str(gate["cells"])
                          + " seen, crop top " + str(gate["crop_top"]) + ", tops " + str(gate["tops"]) + ("" if item_of(gate, "why") is None else ", " + str(gate["why"])[:80]))
    entry["frame_verdict"] = gate["verdict"]
    if gate["verdict"] == "occupied":
        entry["state"] = "refused"
        entry["kind"] = "frame_occupied"
    elif gate["verdict"] != "free":
        entry["state"] = "unknown"
        entry["kind"] = "frame_unknown"
    elif not FLAGS["ended"]:
        targets = line_targets(now["p"], target, orientation)
        chk = motion_check(label + "-arm", targets, None, held_absent(now["p"], held))
        info = {"status": chk["status"], "kind": chk["kind"], "waypoints": chk["waypoints"], "targets": len(targets), "carried": 0, "absent": "held bottle",
                "line_dev": item_of(chk, "line_dev"), "turned_deg": item_of(chk, "turned_deg"), "at_fraction": item_of(chk, "at_fraction")}
        if item_of(chk, "error") is not None:
            info["error"] = chk["error"]
        entry["tries"].append(info)
        entry["kind"] = chk["kind"]
        if chk["status"] == "refused":
            entry["state"] = "refused"
        elif chk["status"] != "validated":
            entry["state"] = "unknown"
        else:
            dev = as_float(item_of(chk, "line_dev"))
            turn = as_float(item_of(chk, "turned_deg"))
            if (dev is not None and dev > LINE_DEV_MAX) or (turn is not None and turn > LINE_TURN_MAX):
                entry["state"] = "refused"
                entry["kind"] = "line_deviation"
                info["not_sent"] = "the checked way leaves the line by " + str(dev) + " m or turns the hand " + str(turn) + " deg"
            else:
                st, now, steps = send_validated(chk["result"].trajectory, target, orientation, pos_tol, ang_tol, info)
                entry["sent"] = steps
                entry["state"] = st
                if st == "cancelled":
                    entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
    else:
        entry["state"] = "ended"
    report["moves"].append(entry)
    print("held fallback " + label + " state=" + entry["state"] + " kind=" + str(entry["kind"]) + " frame=" + str(entry["frame"])[:200])
    return entry["state"], now, entry


def held_fallback_move(label, position, quat, held, pos_tol, ang_tol, surface):
    # returns (state, now) as free_move; STATE["last_move"] keeps the first move's label, refusals and cancels (unchecked_allowed reads them)
    first = STATE["last_move"]
    st, now, entry = held_fallback(label, position, quat, held, pos_tol, ang_tol, surface)
    if st == "cancelled" and not FLAGS["ended"] and now["g"] > HOLD_MIN:
        look_bottles("cancel-" + label + "-arm")
    refused = st == "refused"
    cancelled_any = bool(item_of(first, "cancelled_any", False)) or st == "cancelled"
    STATE["last_move"] = {"label": str(item_of(first, "label", label)), "sent": item_of(entry, "sent", 0), "refused": refused, "checked": True,
                          "reached": st == "reached", "status": st, "kind": entry["kind"], "any_refused": refused or bool(item_of(first, "any_refused", False)),
                          "line": st, "line_refused": refused, "cancelled_any": cancelled_any, "line_kind": entry["kind"] if refused else None,
                          "line_at_fraction": None, "fallback": st, "frame": entry.get("frame"),
                          "checked_by": "check_motion arm + frame" if st not in ("unknown", "ended") else "plan_motion"}
    STATE["held_fallbacks"] = (item_of(STATE, "held_fallbacks", []) + [{"label": label, "state": st, "kind": entry["kind"], "frame": str(entry.get("frame"))[:160],
                                                                          "sent": item_of(entry, "sent", 0), "step": entry["step"]}])[-12:]
    return st, now


# ---- session 0022 (A59, A62, execution): a held move whose search and check both gave no answer (drawer 0245 step 668, 0246 step 774: place-high
# plan, 2 checks, back plan, 2 checks, all `timeout`; the bottle stayed in the hand and the program ended with 3822 / 3716 steps left). Carried
# requests timed out 184 times in 41 runs, uncarried ones once (0178 step 2928); in 0247/0248/0250/0251 a check was answered right after the plan of
# the same move timed out. The straight way is checked again up to HELD_ROUNDS times, each after a hold (a servo to the joints just measured: no
# displacement, control steps pass, the monitors look). A validated check is sent once as before; a refusal or a cancel ends the rounds
# session 0023 (A68): retired: carry_checked no longer calls ask_again (drawer 0256/0257/0276/0278/0285/0286: 0 of 30 rounds answered; the holds
# sent 12 then 1-step servos, so every round came within 17 control steps of the first timeout). Kept defined, never called
HELD_ROUNDS = 3
HOLD_STEPS = 15
HOLD_TOL = 0.001


def hold_still(label, steps):
    # returns what the hold did: steps sent, cancelled, ended, how far the hand moved. No inverse kinematics: the target is the measured joints
    before = read_state()
    info = {"label": label, "hold": True, "steps": 0, "cancelled": False, "truncated": False}
    if before["j_raw"] is None or FLAGS["ended"]:
        info["skipped"] = "no joints" if before["j_raw"] is None else "episode ended"
        report["moves"].append(info)
        return info
    try:
        s = summarize(move_to_joints(before["j_raw"], tolerance=HOLD_TOL, max_steps=int(steps)))
        info["steps"] = s["steps"]
        info["cancelled"] = s["cancelled"]
        info["truncated"] = s["truncated"]
        info["status"] = str(s["status"])[:80]
    except Exception as error:
        info["error"] = str(error)[:120]
    after = read_state()
    info["moved"] = round(distance(after["p"], before["p"]), 4)
    info["grip"] = round(after["g"], 3)
    report["moves"].append(info)
    return info


def ask_again(label, position, quat, held, pos_tol, ang_tol):
    # returns (state, now) as free_move; STATE["last_move"] keeps the first move's label, refusals and cancels, so that the gates of the unchecked
    # last resorts (unchecked_allowed) read the whole history of this move
    first = STATE["last_move"]
    target = tuple(float(v) for v in position)
    orientation = tuple(float(v) for v in quat)
    rounds = []
    state = "unknown"
    kind = item_of(first, "kind")
    sent = 0
    cancelled_any = bool(item_of(first, "cancelled_any", False))
    line_refused = False
    fraction = None
    l_entry = None
    now = read_state()
    for k in range(HELD_ROUNDS):
        if FLAGS["ended"]:
            state = "ended"
            break
        hold = hold_still(label + "-hold-" + str(k), HOLD_STEPS)
        now = read_state()
        info = {"round": k, "hold_steps": item_of(hold, "steps"), "moved": item_of(hold, "moved")}
        rounds.append(info)
        if FLAGS["ended"] or item_of(hold, "truncated", False):
            state = "ended"
            break
        if now["g"] <= HOLD_MIN:
            info["stop"] = "the bottle left the hand"
            break
        if item_of(hold, "cancelled", False):
            # a monitor cancelled the hold: what it saw is looked at; nothing unchecked follows (cancelled_any)
            cancelled_any = True
            info["cancel"] = str(FLAGS.get("last_reason"))
            look_bottles("cancel-hold-" + label)
        l_state, now, l_entry = line_move(label + "-again-" + str(k), target, orientation, held, pos_tol, ang_tol, 1)
        sent = sent + item_of(l_entry, "sent", 0)
        info["state"] = l_state
        info["kind"] = item_of(l_entry, "kind")
        if l_state == "unknown":
            continue
        state = l_state
        kind = item_of(l_entry, "kind")
        fraction = line_at_fraction(l_entry)
        if l_state == "refused":
            line_refused = True
        if l_state == "cancelled":
            cancelled_any = True
        break
    entry = {"label": label + "-again", "checked": True, "state": state, "kind": kind, "rounds": rounds, "reached": state == "reached"}
    if l_entry is not None:
        entry["line"] = l_entry
    report["moves"].append(entry)
    any_refused = line_refused or bool(item_of(first, "any_refused", False))
    STATE["last_move"] = {"label": str(item_of(first, "label", label)), "sent": sent, "refused": state == "refused", "checked": True,
                          "reached": state == "reached", "status": state, "kind": kind, "any_refused": any_refused,
                          "line": state if state != "unknown" else "unknown", "line_refused": line_refused, "cancelled_any": cancelled_any,
                          "line_kind": kind if line_refused else None, "line_at_fraction": fraction, "rounds": len(rounds),
                          "checked_by": "check_motion" if state not in ("unknown", "ended") else "plan_motion"}
    STATE["ask_again"] = item_of(STATE, "ask_again", []) + [{"label": label, "state": state, "rounds": len(rounds), "sent": sent}]
    print("asked again " + label + " state=" + state + " rounds=" + str(rounds)[:300])
    return state, now


# ---- session 0021 (A54-A56, execution): the straight way of a move with the bottle in the hand, checked by check_motion (framework 0.23.0)
# when the search of plan_motion gave no answer or found no path. Drawer 0231 step 676, 0238 step 668, 0239 step 774: the carry was executed,
# then place-high x2 and back x2 were all `unknown`/`timeout` and the bottle stayed in the hand (program end, 3700-3800 steps left). The way
# is given as pose targets at most LINE_PIECE apart (straight pieces in joint space between them); it is sent only when the check validated
# it and the hand stays within LINE_DEV_MAX of the line and turns at most LINE_TURN_MAX; once, by execute_trajectory; a cancel discards it
LINE_PIECE = 0.04
LINE_TARGETS_MAX = 8
LINE_DEV_MAX = 0.015
LINE_TURN_MAX = 6.0
LINE_ASK_AGAIN = 1


def as_float(value):
    try:
        return float(value)
    except Exception:
        return None


def line_targets(start_p, target, quat):
    # the straight way from start_p to target as 1..LINE_TARGETS_MAX poses with the orientation quat, evenly spaced
    d = distance(start_p, target)
    n = int(math.ceil(d / LINE_PIECE))
    if n < 1:
        n = 1
    if n > LINE_TARGETS_MAX:
        n = LINE_TARGETS_MAX
    q = tuple(float(v) for v in quat)
    out = []
    for i in range(1, n + 1):
        f = float(i) / float(n)
        p = (float(start_p[0]) + (float(target[0]) - float(start_p[0])) * f,
             float(start_p[1]) + (float(target[1]) - float(start_p[1])) * f,
             float(start_p[2]) + (float(target[2]) - float(start_p[2])) * f)
        out.append(Pose(p, q, FRAME["base"]))
    return out


def motion_check(label, targets, carried, absent):
    # one call of check_motion. Nothing moves. status: validated / refused / unknown, with what the answer says of the path
    told = {"label": label, "status": "unknown", "kind": "raised", "result": None, "waypoints": None}
    try:
        result = check_motion(targets, carried=carried, absent=absent)
        m = result.diagnostics["motion"]
        told["status"] = str(m["status"])
        told["kind"] = m.get("kind")
        told["waypoints"] = m.get("waypoints")
        told["line_dev"] = m.get("max_line_deviation_m")
        told["turned_deg"] = m.get("max_orientation_deviation_deg")
        told["travel"] = m.get("hand_travel_m")
        told["first_infeasible"] = m.get("first_infeasible_point")
        told["at_fraction"] = m.get("at_fraction")
        if told["status"] == "validated" and bool(result.ok):
            told["result"] = result
        elif told["status"] == "validated":
            told["status"] = "unknown"
            told["kind"] = "no_plan"
    except Exception as error:
        told["error"] = str(error)[:160]
    STATE["motion_checks"] = item_of(STATE, "motion_checks", 0) + 1
    return told


def line_move(label, target, orientation, held, pos_tol, ang_tol, unknown_asks=None):
    # returns (state, now, entry): reached / short (sent, ended away from the target) / cancelled (a monitor; the rest is discarded) / ended /
    # refused (a point of the way is not free, or the way leaves the line or turns the hand: nothing sent) / unknown (no answer: nothing sent)
    # session 0022 (A59): unknown_asks = how many unanswered checks end it (1 + LINE_ASK_AGAIN as before; 1 in a round of ask_again)
    if unknown_asks is None:
        unknown_asks = 1 + LINE_ASK_AGAIN
    now = read_state()
    entry = {"label": label + "-line", "checked_by": "check_motion", "target": rounded(target), "tries": [], "state": "unknown", "kind": None, "sent": 0}
    use_absent = False
    unknowns = 0
    for attempt in range(1 + int(unknown_asks)):
        if FLAGS["ended"]:
            entry["state"] = "ended"
            break
        targets = line_targets(now["p"], target, orientation)
        absent = None
        if use_absent:
            absent = held_absent(now["p"], held)
        chk = motion_check(label, targets, held_things(now["p"], held), absent)
        info = {"attempt": attempt, "status": chk["status"], "kind": chk["kind"], "waypoints": chk["waypoints"], "targets": len(targets),
                "line_dev": item_of(chk, "line_dev"), "turned_deg": item_of(chk, "turned_deg"), "at_fraction": item_of(chk, "at_fraction")}
        if absent is not None:
            info["absent"] = "held bottle"
        if item_of(chk, "error") is not None:
            info["error"] = chk["error"]
        entry["tries"].append(info)
        entry["kind"] = chk["kind"]
        if chk["status"] == "refused":
            entry["state"] = "refused"
            # A55: the start itself not free with the held bottle in the frame: once more with its own points left out
            if held is not None and not use_absent and str(chk["kind"]).startswith("start"):
                use_absent = True
                info["asked_again"] = "start not free: once more with the held bottle's own points left out"
                continue
            break
        if chk["status"] != "validated":
            entry["state"] = "unknown"
            unknowns = unknowns + 1
            if unknowns >= int(unknown_asks):
                break
            continue
        dev = as_float(item_of(chk, "line_dev"))
        turn = as_float(item_of(chk, "turned_deg"))
        if (dev is not None and dev > LINE_DEV_MAX) or (turn is not None and turn > LINE_TURN_MAX):
            entry["state"] = "refused"
            entry["kind"] = "line_deviation"
            info["not_sent"] = "the checked way leaves the line by " + str(dev) + " m or turns the hand " + str(turn) + " deg"
            break
        path = chk["result"].trajectory
        sent = summarize(execute_trajectory(path))
        info["sent"] = sent
        if sent["steps"] > 0:
            entry["sent"] = entry["sent"] + sent["steps"]
        now = read_state()
        if sent["truncated"]:
            entry["state"] = "ended"
            break
        if sent["cancelled"]:
            entry["state"] = "cancelled"
            entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
            break
        pos_err = distance(now["p"], target)
        ang_err = quat_angle_deg(now["q"], orientation)
        if (pos_err > pos_tol or ang_err > ang_tol) and sent["ok"]:
            # the arm lags the path: a servo to the last configuration of the same checked path (no other path is made)
            settle = None
            try:
                settle = summarize(move_to_joints(path.joint_positions[len(path.joint_positions) - 1], tolerance=0.005, max_steps=CHECKED_SETTLE_STEPS))
            except Exception as error:
                info["settle_error"] = str(error)[:120]
            if settle is not None:
                info["settle"] = settle
                if settle["steps"] > 0:
                    entry["sent"] = entry["sent"] + settle["steps"]
                now = read_state()
                if settle["truncated"]:
                    entry["state"] = "ended"
                    break
                if settle["cancelled"]:
                    entry["state"] = "cancelled"
                    entry["stopped_by_cancel"] = str(FLAGS.get("last_reason"))
                    break
                pos_err = distance(now["p"], target)
                ang_err = quat_angle_deg(now["q"], orientation)
        info["pos_err"] = round(pos_err, 4)
        info["ang_err_deg"] = round(ang_err, 2)
        info["at"] = rounded(now["p"])
        info["grip"] = round(now["g"], 3)
        if pos_err <= pos_tol and ang_err <= ang_tol:
            entry["state"] = "reached"
        else:
            entry["state"] = "short"
        break
    print("line check " + label + " state=" + entry["state"] + " kind=" + str(entry["kind"]) + " tries=" + str(entry["tries"])[:300])
    return entry["state"], now, entry


# session 0022 (A60): the smallest fraction of the way down over the origin at which a refused check's first point that is not free may lie for the
# retrace to follow (0243: 0.836)
RETRACE_REFUSAL_FRACTION = 0.5


def unchecked_allowed(last, strict):
    # session 0021 (A56): whether an unchecked way down (retrace over the origin; strict: the descent at a place) may follow the checked way
    # down that ended as `last` (STATE["last_move"]). Never after a monitor cancel, a short end, a refused or line-deviating check, or a
    # refusal that names a collision or the goal. strict: only after `unknown` with nothing refused. Returns (allowed, why)
    label = str(item_of(last, "label", ""))
    st = str(item_of(last, "status"))
    kind = str(item_of(last, "kind"))
    if label.endswith("-after-cancel") or item_of(last, "cancelled_any", False) or st == "cancelled":
        return False, "a monitor cancelled the checked way down (" + str(FLAGS.get("last_reason")) + "): no unchecked motion follows a cancel"
    if item_of(last, "line_refused", False):
        # session 0022 (A60): over the origin only (not strict), a check refused for a scene collision whose first point that is not free lies in
        # the lower part of the lift's own segment (drawer 0243 step 482: path_scene_collision at 0.836; every carried way down over the drawer origin
        # refused in 11 runs; the retrace went down and released in 0210/0212/0225/0227, bottle 0216/0237). The footprint gate of retrace_down decides
        frac = as_float(item_of(last, "line_at_fraction"))
        lk = str(item_of(last, "line_kind"))
        if strict or frac is None or frac < RETRACE_REFUSAL_FRACTION or not lk.startswith("path_scene"):
            return False, "check_motion refused the straight way down (" + lk + ", at fraction " + str(frac) + ")"
        if item_of(last, "sent", 0) > 0:
            return False, "the checked way down was sent and did not reach its target: not followed by an unchecked one"
        return True, ("check_motion refused the way down (" + lk + ") only from fraction " + str(round(frac, 3)) + " on, near the surface the bottle stood on; "
                      + "the lift's own segment is retraced when the origin's footprint is not occupied")
    if item_of(last, "sent", 0) > 0:
        return False, "the checked way down was sent and did not reach its target (" + str(last["sent"]) + " steps): not followed by an unchecked one"
    if st == "unknown":
        if strict and item_of(last, "any_refused", False):
            return False, "a request of the checked way down was refused: only an unanswered way down is followed"
        return True, "the search and the check of the way down gave no answer (" + kind + ")"
    if not strict and st == "refused" and kind in CHECKED_RETRY_KINDS:
        return True, "the search found no path (" + kind + "), not a collision; the check gave no answer"
    return False, "the checked way down ended " + st + " (" + kind + ")"


def gripper_cmd(label, kind):
    info = {"label": label, "kind": kind}
    if FLAGS["ended"]:
        info["skipped"] = "episode ended"
        report["gripper"].append(info)
        return read_state()
    try:
        if kind == "open":
            result = open_gripper()
        else:
            result = close_gripper()
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
    now = read_state()
    info["reading"] = round(now["g"], 3)
    info["at"] = rounded(now["p"])
    report["gripper"].append(info)
    print("gripper " + label + " " + kind + " reading=" + str(round(now["g"], 3)))
    return now


def segment_list(camera, prompt):
    out = {"ok": False, "items": []}
    try:
        found = segment_text(camera, prompt)
    except Exception as error:
        note("segment_text failed on " + camera + " for '" + prompt + "': " + str(error))
        return out
    try:
        out["ok"] = bool(found.ok)
    except Exception:
        out["ok"] = False
    if not out["ok"]:
        note("segment_text returned not ok for '" + prompt + "'")
        return out
    segs = []
    try:
        segs = list(found.segmentations)
    except Exception:
        segs = []
    for index, seg in enumerate(segs):
        try:
            box = [float(v) for v in seg.box_xyxy]
        except Exception:
            continue
        score = 0.0
        try:
            score = float(seg.score)
        except Exception:
            score = 0.0
        out["items"].append({"index": index, "box": box, "score": score, "seg": seg})
    return out


def cloud_stats(seg, camera):
    xs = []
    ys = []
    zs = []
    try:
        cloud = mask_to_point_cloud(seg, camera)
        for point in cloud.points:
            xs.append(float(point[0]))
            ys.append(float(point[1]))
            zs.append(float(point[2]))
    except Exception as error:
        note("mask_to_point_cloud failed: " + str(error))
        return None
    if len(xs) < 20:
        return None
    stats = {"n": len(xs)}
    for name, values in (("x", xs), ("y", ys), ("z", zs)):
        for fraction, tag in ((0.1, "10"), (0.3, "30"), (0.5, "50"), (0.9, "90")):
            stats[name + tag] = quantile(values, fraction)
    stats["z98"] = quantile(zs, 0.98)
    return stats


def joint_margin(joints):
    margin = 10.0
    for i in range(7):
        v = float(joints[i])
        margin = min(margin, v - JOINT_LO[i], JOINT_HI[i] - v)
    return margin


def same_joints(a, b):
    try:
        for i in range(7):
            if abs(float(a[i]) - float(b[i])) > 0.001:
                return False
        return True
    except Exception:
        return False


def ik_seeds(seed):
    # M1 (changes.md): the seeds asked in turn. 0038 search 2 (step 1198): the neck pose (0.4603, -0.05, 0.122)
    # with the hand turned +90, seeded with the joints of the hand holding the bar, came back ik_failed (call
    # 113) and the old code asked no other seed, so relocate_bottle offered nothing and no sequence was found;
    # the same pose had an answer from the start configuration (0038 search 0, margin 0.539) and from another
    # bar-holding seed (0034 search 1, margin 0.557)
    # at most IK_FALLBACK_MAX calls of the fallback in an episode (the planner serves 120 solver calls while
    # observing, searching and checking; 0038 used 10)
    out = []
    if seed is not None:
        out.append(["observed", seed])
        if STATE["ik_fallbacks"] >= IK_FALLBACK_MAX:
            return out
    start = STATE["start"]
    if start is not None and start.get("j") is not None:
        if seed is None or not same_joints(seed, start["j"]):
            out.append(["start", start["j"]])
    out.append(["none", None])
    return out


def ik_joints(position, quat, seed):
    tried = []
    for item in ik_seeds(seed):
        name = item[0]
        s = item[1]
        if len(tried) > 0:
            STATE["ik_fallbacks"] = STATE["ik_fallbacks"] + 1
        result = None
        # session 0017 (A35): every solver call is counted (the generator bounds its own share with this count)
        STATE["ik_calls"] = STATE["ik_calls"] + 1
        try:
            if s is None:
                result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]))
            else:
                result = solve_ik(Pose(tuple(position), tuple(quat), FRAME["base"]), s)
        except Exception as error:
            tried.append(name + ": raised " + str(error)[:80])
            continue
        ok = False
        joints = None
        try:
            ok = bool(result.ok)
            if ok:
                joints = [float(v) for v in result.joint_positions]
        except Exception:
            ok = False
        if ok and joints is not None:
            tried.append(name + ": answered")
            STATE["ik_last"] = {"seed": name, "tried": tried}
            return joints
        tried.append(name + ": no answer")
    STATE["ik_last"] = {"seed": None, "tried": tried}
    return None


def ik_cached(position, quat, seed):
    key = str(rounded(position, 3)) + "|" + str(rounded(quat, 3))
    if key in STATE["ik"]:
        return STATE["ik"][key]
    joints = ik_joints(position, quat, seed)
    STATE["ik"][key] = joints
    STATE["ik_seed"][key] = item_of(STATE.get("ik_last", {}), "tried", [])
    return joints


def bottle_view(tag):
    view = {"tag": tag, "ok": False, "candidates": [], "others": []}
    found = segment_list("agentview", "wine bottle")
    view["ok"] = found["ok"]
    summary = {"tag": tag, "ok": found["ok"], "candidates": []}
    for item in found["items"]:
        box = item["box"]
        entry = {"index": item["index"], "box": rounded(box, 1), "score": round(item["score"], 3)}
        width = box[2] - box[0]
        height = box[3] - box[1]
        if width > 160.0 or height > 200.0:
            entry["skip"] = "box too large"
            summary["candidates"].append(entry)
            continue
        stats = cloud_stats(item["seg"], "agentview")
        if stats is None:
            entry["skip"] = "no cloud"
            summary["candidates"].append(entry)
            continue
        entry["stats"] = rounded_stats(stats)
        half = 0.5 * math.sqrt((stats["x90"] - stats["x10"]) ** 2 + (stats["y90"] - stats["y10"]) ** 2)
        if stats["z50"] < 0.25 and stats["n"] >= 200 and item["score"] >= 0.03:
            view["others"].append({
                "x": round(stats["x50"] - BOTTLE_VIEW_BIAS_X, 4),
                "y": round(stats["y50"], 4),
                "half": round(half, 4),
                "z98": round(stats["z98"], 4),
                "score": round(item["score"], 3),
            })
        region = BOTTLE_REGION
        plausible = (
            stats["x50"] > region["x_min"] and stats["x50"] < region["x_max"]
            and stats["y50"] > region["y_min"] and stats["y50"] < region["y_max"]
            and stats["z50"] > -0.03 and stats["z50"] < 0.30
        )
        if not plausible:
            entry["skip"] = "outside the table region"
            summary["candidates"].append(entry)
            continue
        span = stats["z90"] - stats["z10"]
        spread_x = stats["x90"] - stats["x10"]
        spread_y = stats["y90"] - stats["y10"]
        standing = (
            stats["z90"] >= 0.09 and stats["z90"] <= 0.20 and stats["z10"] <= 0.06 and span >= 0.05
            and spread_x <= 0.10 and spread_y <= 0.10
        )
        lying = stats["z90"] < 0.075 and stats["z50"] < 0.05 and spread_x <= 0.20 and spread_y <= 0.20
        lifted = stats["z10"] > 0.06
        cand = {
            "index": item["index"],
            "score": item["score"],
            "x": stats["x50"] - BOTTLE_VIEW_BIAS_X,
            "y": stats["y50"],
            "z10": stats["z10"],
            "z50": stats["z50"],
            "z90": stats["z90"],
            "standing": standing,
            "lying": lying,
            "lifted": lifted,
        }
        entry["xy"] = rounded((cand["x"], cand["y"]))
        entry["standing"] = standing
        entry["lying"] = lying
        entry["lifted"] = lifted
        summary["candidates"].append(entry)
        view["candidates"].append(cand)
    report["bottle"]["seen"].append(summary)
    print("bottle view " + tag + " ok=" + str(found["ok"]) + " candidates=" + str(summary["candidates"]))
    return view


def bottle_like(cand):
    return cand["score"] >= BOTTLE_MIN_SCORE and (cand["standing"] or cand["lying"])


def best_standing_near(view, x, y, radius):
    best = None
    for cand in view["candidates"]:
        if not cand["standing"] or cand["score"] < BOTTLE_MIN_SCORE:
            continue
        if abs(cand["x"] - x) > radius or abs(cand["y"] - y) > radius:
            continue
        if best is None or cand["score"] > best["score"]:
            best = cand
    return best


def bottle_top(cand):
    # A6 (session 0013): measured for every bottle. The constant 0.152 for anything within 0.03 m of the records'
    # bottle position (0.476, -0.060) is gone: drawer 0044 search.jsonl z90 0.1209-0.1236 gives 0.1509-0.1536
    return min(max(cand["z90"] + 0.03, 0.12), 0.18)


def bottle_list(view):
    # every bottle-like candidate (score >= 0.3, standing or lying posture), best score first; two masks
    # within MERGE_TOL are one thing (0021: duplicate masks at 0.085 / 0.078 beside 0.922 / 0.93)
    ordered = sorted(view["candidates"], key=score_key, reverse=True)
    out = []
    for cand in ordered:
        if not bottle_like(cand):
            continue
        dup = False
        for other in out:
            if horizontal((cand["x"], cand["y"]), (other["x"], other["y"])) < MERGE_TOL:
                dup = True
        if dup:
            continue
        out.append({
            "x": round(cand["x"], 4),
            "y": round(cand["y"], 4),
            "z90": round(cand["z90"], 4),
            "top": round(bottle_top(cand), 4),
            "standing": cand["standing"],
            "lying": cand["lying"],
            "lifted": cand["lifted"],
            "score": round(cand["score"], 3),
        })
    return out


def score_key(cand):
    return cand["score"]


def xy_of(item):
    try:
        return (float(item["x"]), float(item["y"]))
    except Exception:
        pass
    try:
        return (float(item[0]), float(item[1]))
    except Exception:
        return None


def near_any(xy, items, tol):
    for item in items:
        other = xy_of(item)
        if other is not None and horizontal(xy, other) < tol:
            return True
    return False


def seg_dist(p, a, b):
    # horizontal distance of point p from the segment a-b
    dx = float(b[0]) - float(a[0])
    dy = float(b[1]) - float(a[1])
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return horizontal(p, a)
    t = ((float(p[0]) - float(a[0])) * dx + (float(p[1]) - float(a[1])) * dy) / l2
    t = min(1.0, max(0.0, t))
    return math.sqrt((float(p[0]) - (float(a[0]) + t * dx)) ** 2 + (float(p[1]) - (float(a[1]) + t * dy)) ** 2)


def posture(b):
    if item_of(b, "standing", False):
        return "standing"
    if item_of(b, "lying", False):
        return "lying"
    return "other"


def path_dist(xy, path):
    # the smallest horizontal distance from xy to the hand's path (the positions read, joined in order)
    best = None
    for i in range(len(path)):
        if i == 0:
            d = horizontal(xy, path[0])
        else:
            d = seg_dist(xy, path[i - 1], path[i])
        if best is None or d < best:
            best = d
    return best


def attribute(xy, path):
    d = None
    if path is not None and len(path) > 0:
        d = path_dist(xy, path)
    if d is None:
        return "robot", None
    if d < ATTRIB_R:
        return "robot", round(d, 4)
    return "scene", round(d, 4)


def low_travel(xy, path):
    # A30: the horizontal length of the hand path's segments that reach below LOW_Z and come within PUSH_NEAR of xy (a push needs it)
    total = 0.0
    for i in range(1, len(path)):
        a = path[i - 1]
        b = path[i]
        try:
            if min(float(a[2]), float(b[2])) >= LOW_Z:
                continue
        except Exception:
            continue
        if seg_dist(xy, a, b) > PUSH_NEAR:
            continue
        total = total + horizontal(a, b)
    return total


def invalidation_explains(xy_from, xy_to, path):
    # A30: (invalidation, travel) when an invalidation recorded since the previous observation, with no close sent, has its binding at
    # xy_from, its look saw a standing bottle within SEEN_TO_TOL of xy_to, and the hand travelled less than PUSH_TRAVEL_MIN sideways near
    # xy_from below LOW_Z; else (None, None)
    for inv in STATE.get("invalidations", []):
        if item_of(inv, "obs", -1) != STATE["observations"] - 1:
            continue
        if item_of(inv, "kind") != "moved" or item_of(inv, "closed", False):
            continue
        try:
            if horizontal(inv["binding"], xy_from) > LOOK_NEAR:
                continue
        except Exception:
            continue
        if not near_any(xy_to, item_of(inv, "seen", []), SEEN_TO_TOL):
            continue
        travel = low_travel(xy_from, path or [])
        if travel < PUSH_TRAVEL_MIN:
            return inv, travel
    return None, None


def attribute_move(xy_from, xy_to, path, standing=False):
    # A10 (session 0014): a thing seen at xy_from before and at xy_to now. "robot" when the hand's path came within
    # ATTRIB_R of xy_from AND (xy_to is within ATTRIB_R of the path OR the move is at most ATTRIB_SHORT); else "scene".
    # Returns (by, distance of the path from xy_from). Without a path: "robot" (as attribute)
    # A22 (session 0015): a longer move is the robot's only when the hand held a bottle since the previous observation
    # (STATE["held_obs"]) and xy_to is within ATTRIB_R of the path, or xy_to is within ATTRIB_PUSH of the path (a push)
    # A27 (session 0016): first, a look of the program since the previous observation that already saw the thing at xy_to
    # (and nothing at xy_from) while the hand path up to that look had come within ATTRIB_R of neither spot: "scene"
    # (STATE["attrib_note"] says which look). Drawer 0060: the other bottle went (0.5608, 0.3545) -> (0.7596, 0.3534) by
    # step 260 (monitor bottle_displaced at 280) with the hand at the bound bottle (0.4712, -0.0499); the carry that passed
    # 0.115 m from the old spot came later, and the whole-path rule said "robot"
    STATE["attrib_note"] = None
    by, d = attribute(xy_from, path)
    if by != "robot" or d is None:
        return by, d
    if xy_to is None:
        return by, d
    # A30 (session 0017): a standing thing the program's own look saw standing at its new spot before any close (an invalidation of
    # this interval at its old spot) while the hand never travelled sideways near it below LOW_Z: the scene's (drawer 0078)
    if standing:
        inv, travel = invalidation_explains(xy_from, xy_to, path)
        if inv is not None:
            STATE["attrib_note"] = ("the program saw it standing at " + str(item_of(inv, "seen")) + " before any close (invalidation at step "
                                    + str(item_of(inv, "step")) + ", " + str(item_of(inv, "by"))[:80] + "); sideways hand travel near it below z "
                                    + str(LOW_Z) + ": " + str(round(travel, 4)) + " m")
            return "scene", d
    s = sighting_before(xy_from, xy_to)
    if s is not None:
        sp = item_of(s, "path", [])
        d_from = path_dist(xy_from, sp)
        d_to0 = path_dist(xy_to, sp)
        if (d_from is None or d_from >= ATTRIB_R) and (d_to0 is None or d_to0 >= ATTRIB_R):
            STATE["attrib_note"] = ("seen at " + str(rounded(xy_to)) + " by the look " + str(item_of(s, "tag")) + " (observation "
                                    + str(item_of(s, "obs")) + ") while the hand path up to it stayed " + str(None if d_from is None else round(d_from, 4))
                                    + " m from where it stood and " + str(None if d_to0 is None else round(d_to0, 4)) + " m from where it went")
            return "scene", d
    if horizontal(xy_from, xy_to) <= ATTRIB_SHORT:
        return "robot", d
    d_to = path_dist(xy_to, path)
    if d_to is None:
        return "robot", d
    if d_to < ATTRIB_PUSH:
        return "robot", d
    carried = False
    for n in STATE.get("held_obs", []):
        if n >= STATE["observations"] - 1:
            carried = True
    # session 0023 (A67): a carried bottle moves only what it passes near: drawer 0285, "moved [0.5675, 0.3389]->[0.7794, 0.1658] by robot
    # (hand 0.1266 m)" for a 0.27 m move while the hand carried a bottle of radius 0.035 at 0.127 m from it (no_unintended_effect violated)
    if carried and d_to < ATTRIB_R and d is not None and d <= CARRY_CONTACT_R:
        return "robot", d
    return "scene", d


def sighting_before(xy_from, xy_to):
    # A27 (session 0016): the first look since the previous observation that saw a standing thing at xy_to and none at
    # xy_from (within MOVED_TOL), or None
    for s in STATE.get("sightings", []):
        if item_of(s, "obs", -1) != STATE["observations"] - 1:
            continue
        spots = item_of(s, "standing", [])
        if near_any(xy_to, spots, MOVED_TOL) and not near_any(xy_from, spots, MOVED_TOL):
            return s
    return None


def record_sighting(tag, standing):
    # A27 (session 0016): what a look of the program saw standing at the table, away from the hand, with the hand path read
    # so far (bookkeeping: no tool is called)
    hand = None
    if len(STATE["path"]) > 0:
        hand = STATE["path"][-1]
    spots = []
    for s in standing:
        try:
            if float(s["z10"]) > SIGHT_Z10:
                continue
            if hand is not None and horizontal((s["x"], s["y"]), hand) < SIGHT_HAND_R:
                continue
            spots.append([float(s["x"]), float(s["y"])])
        except Exception:
            continue
    keep = []
    for x in STATE.get("sightings", []):
        if item_of(x, "obs", -1) >= STATE["observations"] - 1:
            keep.append(x)
    keep.append({"obs": STATE["observations"], "tag": tag, "hand": hand, "path": [list(p) for p in STATE["path"]], "standing": spots})
    STATE["sightings"] = keep[-12:]


def compute_changes(prev, now, path, rels):
    # prev, now: `bottles` lists of two observations; rels: the relocations started between them. A thing is
    # unchanged when one of the same posture is within MOVED_TOL; a relocation explains its origin emptied and a
    # standing thing at its place; a thing gone and a thing new are paired nearest first (within PAIR_MAX)
    olds = []
    for b in prev:
        k = posture(b)
        if k != "other":
            olds.append({"xy": (float(b["x"]), float(b["y"])), "k": k, "used": False})
    news = []
    for b in now:
        k = posture(b)
        if k != "other":
            news.append({"xy": (float(b["x"]), float(b["y"])), "k": k, "used": False})
    gone = []
    for o in olds:
        kept = False
        for n in news:
            if n["k"] == o["k"] and horizontal(n["xy"], o["xy"]) < MOVED_TOL:
                kept = True
        if not kept:
            gone.append(o)
    new = []
    for n in news:
        was = False
        for o in olds:
            if n["k"] == o["k"] and horizontal(n["xy"], o["xy"]) < MOVED_TOL:
                was = True
        if not was:
            new.append(n)
    out = []
    for rel in rels:
        origin = rel["origin"]
        place = rel["place"]
        entry = {"kind": "relocated", "from": rounded(origin), "to": None, "by": "robot (intended)", "hand_d": 0.0}
        for g in gone:
            if not g["used"] and g["k"] == "standing" and horizontal(g["xy"], origin) < MOVED_TOL:
                g["used"] = True
                break
        for n in new:
            if not n["used"] and n["k"] == "standing" and horizontal(n["xy"], place) <= PLACE_TOL:
                n["used"] = True
                entry["to"] = rounded(n["xy"])
                break
        out.append(entry)
    for n in new:
        if n["used"]:
            continue
        best = None
        for g in gone:
            if g["used"]:
                continue
            d = horizontal(n["xy"], g["xy"])
            if d <= PAIR_MAX and (best is None or d < best[0]):
                best = [d, g]
        n["used"] = True
        if best is not None:
            g = best[1]
            g["used"] = True
            kind = "moved"
            if n["k"] == "lying" and g["k"] == "standing":
                kind = "toppled"
            # A10 (session 0014): where it went counts too (attribute_move)
            by, d = attribute_move(g["xy"], n["xy"], path, n["k"] == "standing" and g["k"] == "standing")
            entry = {"kind": kind, "from": rounded(g["xy"]), "to": rounded(n["xy"]), "posture": n["k"], "by": by, "hand_d": d}
            # A27 (session 0016): which look saw it at its new spot before the hand came near
            if STATE.get("attrib_note") is not None:
                entry["seen_at"] = STATE["attrib_note"]
            out.append(entry)
        else:
            by, d = attribute(n["xy"], path)
            out.append({"kind": "appeared", "from": None, "to": rounded(n["xy"]), "posture": n["k"], "by": by, "hand_d": d})
    for g in gone:
        if g["used"]:
            continue
        by, d = attribute(g["xy"], path)
        out.append({"kind": "gone", "from": rounded(g["xy"]), "to": None, "posture": g["k"], "by": by, "hand_d": d})
    return out


def robot_changes(facts):
    # the changes of the last observation that are the robot's and were not intended (deviations)
    out = []
    changes = fget(facts, "changes")
    if changes is None:
        return out
    for c in changes:
        if item_of(c, "by") != "robot":
            continue
        # A10: a thing the prompt did not return this time is not a change (bottle task's `changes` kind not_seen)
        if item_of(c, "kind") == "not_seen":
            continue
        what = "a bottle-like thing " + str(item_of(c, "kind")) + " while the hand passed near it"
        if item_of(c, "kind") == "toppled":
            what = "a standing bottle-like thing now lies: toppled near the hand's path"
        elif item_of(c, "kind") == "appeared" and item_of(c, "posture") == "lying":
            what = "a bottle-like thing is seen lying that did not lie there before"
        elif item_of(c, "kind") == "appeared":
            what = "a bottle-like thing stands where none stood before: something was moved that was not to be moved"
        if item_of(c, "name") is not None:
            # a named thing of the task (bottle task: bowl, plate, cream cheese, the wine bottle itself)
            what = str(item_of(c, "name")) + " " + str(item_of(c, "kind")) + " while the hand passed near it"
        out.append({"what": what, "evidence": "from " + str(item_of(c, "from")) + " to " + str(item_of(c, "to")) + ", hand path " + str(item_of(c, "hand_d")) + " m from it (robot within " + str(ATTRIB_R) + ")"})
    return out


def best_yaw(b, place, seed, lift, sdz=0.0, grip_dz=BOTTLE_GRIP_BELOW_TOP):
    # the rule of the program of 0005-0016: of the hand turns +90 and -90 take the one whose joint solutions
    # stay furthest from the joint limits (+90 unless -90 is better by 0.05). A8 (session 0013): a turn needs a
    # margin above RELOC_MARGIN_MIN 0.10 (was 0.15; bottle 0008 step 1450 placed with -90 at 0.15). The poses are
    # those of yaw_margin, with the surface of the place (sdz) and the grasp depth (grip_dz) of the binding
    best = None
    log = []
    z_grip = float(b["top"]) - float(grip_dz)
    for yaw in (90.0, -90.0):
        q = yawed_down(yaw)
        margin, text = yaw_margin((b["x"], b["y"]), z_grip, place, q, seed, lift, sdz)
        log.append([yaw, margin])
        if margin is not None and margin > RELOC_MARGIN_MIN:
            if best is None or margin > best[1] + 0.05:
                best = [yaw, margin]
    return best, log


def yaw_margin(xy, z_grip, place, q, seed, lift, sdz=0.0):
    # the poses of the skill asked of the solver in this order, each seeded with the answer before: the neck grasp,
    # the set-down at the place (grasp height + the place's surface height above the bottle's, + 4 mm), and with a
    # raised carry the carry end above the place and the lift above the neck. Returns (margin or None, text). The
    # first three are the poses of the drawer records (0009-0044); the lift pose is new in session 0013 (the bottle
    # task asked it, 0002-0008)
    j1 = ik_cached((xy[0], xy[1], z_grip), q, seed)
    if j1 is None:
        return None, "no IK answer for the neck grasp at " + str(rounded((xy[0], xy[1], z_grip)))
    zp = z_grip + float(sdz) + 0.004
    j2 = ik_cached((place[0], place[1], zp), q, j1)
    if j2 is None:
        return None, "no IK answer at the place " + str(rounded((place[0], place[1], zp)))
    margin = min(joint_margin(j1), joint_margin(j2))
    text = "IK at grasp and place"
    if lift > BOTTLE_CARRY_LIFT + 0.001:
        j3 = ik_cached((place[0], place[1], z_grip + lift), q, j2)
        if j3 is None:
            return None, "no IK answer for the raised carry above the place at z " + str(round(z_grip + lift, 4))
        j4 = ik_cached((xy[0], xy[1], z_grip + lift), q, j1)
        if j4 is None:
            return None, "no IK answer for the raised lift above the bottle at z " + str(round(z_grip + lift, 4))
        margin = min(margin, joint_margin(j3), joint_margin(j4))
        text = "IK at grasp, place and the raised carry above both"
    return round(margin, 3), text


def is_moved(xy, facts):
    return near_any(xy, fget(facts, "moved", []), MOVED_TOL)


def place_things(facts, xy):
    # what a place must keep clear of: every thing the bottle prompt returns, except the bottle to be moved
    # and bottles already moved away (in this sequence), plus the places bottles were (or are predicted) put
    out = []
    for other in fget(facts, "obstacles", []):
        oxy = xy_of(other)
        if oxy is None:
            continue
        if horizontal(oxy, xy) < 0.05:
            continue
        if is_moved(oxy, facts):
            continue
        out.append(other)
    for p in fget(facts, "placed", []):
        out.append({"x": p[0], "y": p[1], "half": 0.023})
    return out


def carry_plan(facts, xy, place, bottom=0.0, sdz=0.0):
    # E1: the standing bottle-like things (not the carried one, not moved away; placed bottles at their places)
    # within CARRY_CLEAR of the straight carry path; the carry lift that passes the carried bottle's bottom
    # CARRY_MARGIN above the tallest of them, never lower than the records' 0.14
    blockers = []
    for b in fget(facts, "bottles", []):
        bxy = xy_of(b)
        if bxy is None or horizontal(bxy, xy) < MOVED_TOL or is_moved(bxy, facts):
            continue
        if not item_of(b, "standing", False):
            continue
        d = seg_dist(bxy, xy, place)
        if d < CARRY_CLEAR:
            blockers.append({"xy": rounded(bxy), "d": round(d, 4), "top": float(item_of(b, "top", PLACED_TOP))})
    for p in fget(facts, "placed", []):
        if near_any((p[0], p[1]), fget(facts, "bottles", []), MOVED_TOL) and not is_moved((p[0], p[1]), facts):
            # an observed placed bottle is in `bottles` already
            continue
        d = seg_dist(p, xy, place)
        if d < CARRY_CLEAR:
            blockers.append({"xy": rounded(p), "d": round(d, 4), "top": PLACED_TOP})
    lift = BOTTLE_CARRY_LIFT
    for item in blockers:
        lift = max(lift, item["top"] + CARRY_MARGIN)
    # A2 (session 0013): things the task names (`task_carry_things`) near the path, and a raised place's surface:
    # the carried bottle's bottom passes CARRY_ABOVE over their tops (the bottle task's rule, 0003-0008: hand z
    # 0.3927-0.4161). `bottom` is the carried bottle's bottom (0 when the task's `bottles` give none: the table)
    for t in carry_things(facts):
        try:
            if thing_near_path(t, xy, place):
                need = float(t["top"]) + CARRY_ABOVE - float(bottom)
                blockers.append({"thing": str(item_of(t, "name", "thing")), "top": round(float(t["top"]), 4), "lift": round(need, 4)})
                lift = max(lift, need)
        except Exception:
            continue
    if float(sdz) > SAME_LEVEL_TOL:
        lift = max(lift, float(sdz) + CARRY_ABOVE)
    return round(lift, 4), blockers


def surface_dz_of(b, place):
    # A1: the height of the place's surface above the surface the bottle stands on: 0 when the task gives no
    # surface height (the place is on the bottle's own surface, the table of the drawer task)
    sz = item_of(place, "surface_z")
    if sz is None:
        return 0.0
    return round(float(sz) - float(item_of(b, "bottom", 0.0)), 4)


def carry_things(facts):
    # the things the task names for clearance (`task_carry_things`, defined by every task): [{x, y, top, name,
    # box (optional): {x_lo, x_hi, y_lo, y_hi}}]; [] when the task names none or the hook raises
    try:
        out = task_carry_things(facts)
    except Exception as error:
        note("task_carry_things raised " + str(error)[:160])
        return []
    if out is None:
        return []
    return list(out)


def thing_near_path(t, a, b):
    # a thing with a box is near when the straight path a-b (11 points) comes within CLEAR_BOX_M of the box; a thing
    # without one when its centre is within CARRY_PATH_R of the path (the bottle task's rules, wb_clear_z/wb_carry_z)
    box = item_of(t, "box")
    if box is not None:
        try:
            m = CLEAR_BOX_M
            for k in range(11):
                f = k / 10.0
                sx = float(a[0]) + f * (float(b[0]) - float(a[0]))
                sy = float(a[1]) + f * (float(b[1]) - float(a[1]))
                if sx >= float(box["x_lo"]) - m and sx <= float(box["x_hi"]) + m and sy >= float(box["y_lo"]) - m and sy <= float(box["y_hi"]) + m:
                    return True
            return False
        except Exception:
            pass
    txy = xy_of(t)
    if txy is None:
        return False
    return seg_dist(txy, a, b) <= CARRY_PATH_R


def clear_height(things, a, b):
    # A3: the hand height that passes CLEAR_ABOVE over every named thing near the straight path a-b; 0.0 when none
    need = 0.0
    for t in things or []:
        try:
            if thing_near_path(t, a, b):
                need = max(need, float(t["top"]) + CLEAR_ABOVE)
        except Exception:
            continue
    return round(need, 4)


def look_bottles(tag):
    # A4: one look with the bottle prompt in agentview. Every mask of score >= BOTTLE_MIN_SCORE whose points are
    # shaped like a standing bottle (z90 - z10 >= LOOK_MIN_SPAN, x and y spreads <= 0.10), at any height; x is the
    # median less BOTTLE_VIEW_BIAS_X as in bottle_view; masks within MERGE_TOL are one thing
    # A24 (session 0015): also `low`: every mask of score >= LOOK_LOW_MIN (at least LOOK_LOW_POINTS points) whose lowest
    # tenth is at the table (z10 <= LOOK_LOW_Z10), whatever its score or shape: what stands on the table there
    out = {"tag": tag, "ok": False, "standing": [], "other": [], "low": []}
    found = segment_list("agentview", "wine bottle")
    out["ok"] = found["ok"]
    if not found["ok"]:
        return out
    for item in sorted(found["items"], key=score_key, reverse=True):
        if item["score"] < LOOK_LOW_MIN:
            continue
        box = item["box"]
        if box[2] - box[0] > 220.0 or box[3] - box[1] > 280.0:
            continue
        stats = cloud_stats(item["seg"], "agentview")
        if stats is None:
            continue
        x = stats["x50"] - BOTTLE_VIEW_BIAS_X
        y = stats["y50"]
        if stats["n"] >= LOOK_LOW_POINTS and stats["z10"] <= LOOK_LOW_Z10:
            out["low"].append([round(x, 4), round(y, 4), round(item["score"], 3)])
        if item["score"] < BOTTLE_MIN_SCORE:
            continue
        shaped = stats["z90"] - stats["z10"] >= LOOK_MIN_SPAN and stats["x90"] - stats["x10"] <= 0.10 and stats["y90"] - stats["y10"] <= 0.10
        if not shaped:
            # a bottle mask of another shape (cut by the hand, lying): kept so that a look never calls the bound bottle
            # gone while something the prompt names is still there
            out["other"].append([round(x, 4), round(y, 4)])
            continue
        dup = False
        for s in out["standing"]:
            if horizontal((x, y), (s["x"], s["y"])) < MERGE_TOL:
                dup = True
        if not dup:
            out["standing"].append({"x": round(x, 4), "y": round(y, 4), "z10": round(stats["z10"], 4), "z90": round(stats["z90"], 4), "score": round(item["score"], 3)})
    # A27 (session 0016): what this look saw standing at the table, for the attribution of changes
    record_sighting(tag, out["standing"])
    return out


def look_bound(bx, by, tag):
    # A4: is the bound bottle still where it was bound? `near`: the standing shape within LOOK_NEAR (closest);
    # `elsewhere`: standing shapes LOOK_AWAY or more away; `moved`: none near and one elsewhere. Nothing seen at all
    # is not `moved` (the look may have failed). Bottle 0008: the scene had moved the bottle 0.27 m (frames 3SZW
    # step 20, 3FLL step 60); bottle 0003 frame KMVM (step 223): the bottle is in full view below the hand at the
    # pre-grasp
    # A28 (session 0016): `elsewhere` holds only spots where no other bottle known when the skill started stands (within
    # LOOK_NEAR of STATE["look_known"]); those are `known_elsewhere`. Drawer 0056/0059/0061: the unmoved other bottle
    # (0.558-0.5608, 0.35) was in every elsewhere list
    view = look_bottles(tag)
    res = {"tag": tag, "ok": view["ok"], "near": None, "d": None, "elsewhere": [], "known_elsewhere": [], "moved": False}
    known = STATE.get("look_known", [])
    for s in view["standing"]:
        d = horizontal((s["x"], s["y"]), (bx, by))
        if d <= LOOK_NEAR:
            if res["d"] is None or d < res["d"]:
                res["near"] = s
                res["d"] = round(d, 4)
        elif d >= LOOK_AWAY:
            if near_any((s["x"], s["y"]), known, LOOK_NEAR):
                res["known_elsewhere"].append([s["x"], s["y"]])
            else:
                res["elsewhere"].append([s["x"], s["y"]])
    something = False
    for o in view["other"]:
        if horizontal(o, (bx, by)) <= LOOK_NEAR:
            something = True
    res["other_near"] = something
    # A24 (session 0015): a mask at the table near the binding at any score (the bottle under the hand at the neck)
    low_near = False
    for o in item_of(view, "low", []):
        if horizontal(o, (bx, by)) <= LOOK_NEAR:
            low_near = True
    res["low_near"] = low_near
    res["moved"] = bool(view["ok"]) and res["near"] is None and not something and not low_near and len(res["elsewhere"]) > 0
    report["bottle"]["looks"].append(res)
    print("look " + tag + " " + str(res))
    return res


def look_hand(bx, by, z_grip, tag):
    # A26 (session 0016): one look with the bottle prompt in the hand camera (points in robot_base). `near`: a mask of
    # score >= HAND_LOOK_MIN with >= HAND_LOOK_POINTS points, median within HAND_NEAR of the binding and z90 at least
    # z_grip - HAND_REACH_DZ (it reaches the neck's height, not the table); `elsewhere`: a mask of score >= BOTTLE_MIN_SCORE,
    # LOOK_AWAY or more away, z90 >= HAND_AWAY_Z90, at a spot no known other bottle stands at. Never run in a record
    res = {"tag": "hand-" + tag, "camera": HAND_CAM, "ok": False, "near": None, "d": None, "elsewhere": [], "masks": []}
    found = segment_list(HAND_CAM, "wine bottle")
    res["ok"] = found["ok"]
    known = STATE.get("look_known", [])
    if found["ok"]:
        for item in sorted(found["items"], key=score_key, reverse=True)[:5]:
            entry = {"score": round(item["score"], 3)}
            res["masks"].append(entry)
            if item["score"] < HAND_LOOK_MIN:
                entry["skip"] = "score"
                continue
            stats = cloud_stats(item["seg"], HAND_CAM)
            if stats is None or stats["n"] < HAND_LOOK_POINTS:
                entry["skip"] = "points"
                continue
            x = stats["x50"]
            y = stats["y50"]
            d = horizontal((x, y), (bx, by))
            entry["xy"] = rounded((x, y))
            entry["z10_z90"] = rounded((stats["z10"], stats["z90"]))
            entry["d"] = round(d, 4)
            if d <= HAND_NEAR and stats["z90"] >= float(z_grip) - HAND_REACH_DZ:
                if res["d"] is None or d < res["d"]:
                    res["near"] = [round(x, 4), round(y, 4)]
                    res["d"] = round(d, 4)
            elif d >= LOOK_AWAY and item["score"] >= BOTTLE_MIN_SCORE and stats["z90"] >= HAND_AWAY_Z90:
                if not near_any((x, y), known, LOOK_NEAR):
                    res["elsewhere"].append([round(x, 4), round(y, 4)])
    report["bottle"]["looks"].append(res)
    print("look " + res["tag"] + " " + str(res))
    return res


def grasp_gate(bx, by, z_grip, tag):
    # A25 (session 0016) [execution]: the conditions of the intended grasp, judged on what is seen now (no control step
    # is sent here). Verdict `present`: positive evidence that the bound bottle stands at the binding (agentview: a standing
    # shape, a bottle mask of another shape or a low mask at the table within LOOK_NEAR; else the hand camera: a mask at
    # the binding reaching the neck's height). `moved`: no such evidence and a standing bottle seen at a new spot (either
    # camera). `unverified`: neither: insufficient evidence, never taken for present. Bottle 0072 step 271: the agentview
    # look saw nothing (best mask 0.0166, overlay 84B6), the old rule closed (reading 0.05) at a bottle that stood at
    # (0.3547, -0.0397), hidden behind the arm
    seen = look_bound(bx, by, tag)
    gate = {"tag": tag, "verdict": "unverified", "by": "", "d": seen["d"], "near": seen["near"], "elsewhere": seen["elsewhere"][:3],
            "other_near": seen["other_near"], "low_near": item_of(seen, "low_near", False), "ok": seen["ok"], "hand": None}
    if seen["near"] is not None:
        gate["verdict"] = "present"
        gate["by"] = "agentview: a standing bottle shape " + str(seen["d"]) + " m from the binding"
    elif seen["other_near"] or item_of(seen, "low_near", False):
        gate["verdict"] = "present"
        gate["by"] = "agentview: a bottle mask at the binding (other shape " + str(seen["other_near"]) + ", low mask at the table " + str(item_of(seen, "low_near", False)) + ")"
    elif seen["moved"]:
        # agentview's positive evidence elsewhere and none at the binding: as the session-0015 look (0065-0071, drawer 0061);
        # the hand camera is not asked to overrule it
        gate["verdict"] = "moved"
        gate["by"] = "agentview: nothing at the binding; a standing bottle at a new spot " + str(seen["elsewhere"][:3])
    else:
        hand = look_hand(bx, by, z_grip, tag)
        gate["hand"] = {"ok": hand["ok"], "near": hand["near"], "d": hand["d"], "elsewhere": hand["elsewhere"][:3], "masks": hand["masks"][:5]}
        if hand["near"] is not None:
            gate["verdict"] = "present"
            gate["by"] = "hand camera: a bottle mask " + str(hand["d"]) + " m from the binding reaching the neck's height (agentview saw none there)"
            gate["d"] = hand["d"]
        elif len(hand["elsewhere"]) > 0:
            gate["verdict"] = "moved"
            gate["elsewhere"] = hand["elsewhere"][:3]
            gate["by"] = "nothing at the binding in either camera; the hand camera sees a bottle at a new spot " + str(hand["elsewhere"][:3])
        else:
            gate["by"] = ("insufficient evidence: agentview (ok " + str(seen["ok"]) + ") saw no bottle at the binding and none at a new spot; the hand camera (ok "
                          + str(hand["ok"]) + ", masks " + str(hand["masks"][:3]) + ") neither")
    gate["step"] = steps_used()
    STATE["gates"].append({"tag": tag, "verdict": gate["verdict"], "by": gate["by"][:240], "binding": rounded((bx, by)), "step": gate["step"]})
    print("gate " + tag + " " + str({"verdict": gate["verdict"], "by": gate["by"], "d": gate["d"], "elsewhere": gate["elsewhere"]}))
    return gate


def gate_summary(gate):
    return {"verdict": gate["verdict"], "by": str(gate["by"])[:300], "d": gate["d"], "elsewhere": gate["elsewhere"][:3],
            "other_near": gate["other_near"], "low_near": gate["low_near"], "ok": gate["ok"], "hand": gate["hand"]}


def approach_move(label, position, quat, bx, by, info, tries, max_steps, pos_tol, tolerance, checked=False):
    # A14 (session 0014): one move of the approach to the bound bottle (pre-grasp, re-aimed pre-grasp, near, at). A
    # monitor cancel stops it (move stop_on_cancel); a look from where the hand is (look_bound) then decides: the bound
    # bottle seen elsewhere and nothing near its binding -> (False, now, True), the caller ends the skill; otherwise
    # the move is sent again once (another try after a further cancel, as the records' moves). Bottle 0018: the scene
    # moved the bottle between the look at step 223 and step 240 (frame F2WD) and the old descent closed on air at 262;
    # bottle 0012: moved before step 100 (frame FX6R), the hand went on to the old pre-grasp until 223.
    # Appends to info["cancel_looks"]; sets info["monitor_cancel"] (the monitor's event name) when it stops the skill
    before = FLAGS["cancels"]
    if checked:
        # ENGINEERING E3 (operator, framework 0.19.0; not written by an actor): this move goes through free space, on a
        # path the checking planner validated. No path: no control step, and the caller is told why (info["motion"])
        state, now = free_move(label, position, quat, None, False, pos_tol, 4.0)
        ok = state == "reached"
        if state == "refused" or state == "unknown":
            info["motion"] = {"move": label, "state": state, "kind": item_of(STATE["last_move"], "kind")}
            return False, now, False
    else:
        ok, now = move(label, position, quat, tries=tries, max_steps=max_steps, pos_tol=pos_tol, tolerance=tolerance, stop_on_cancel=True)
    if FLAGS["cancels"] <= before or FLAGS["ended"]:
        return ok, now, False
    reason = str(FLAGS.get("last_reason"))
    seen = look_bound(bx, by, "cancel-" + label)
    looks = item_of(info, "cancel_looks", [])
    looks.append({"move": label, "reason": reason, "d": seen["d"], "elsewhere": seen["elsewhere"][:3], "moved": seen["moved"]})
    info["cancel_looks"] = looks
    if seen["moved"]:
        info["monitor_cancel"] = reason
        record_invalidation(info, "monitor " + reason + ", confirmed by the program's look cancel-" + label, (bx, by), seen,
                            "the move " + label + " was stopped where it was; no close was sent")
        return False, now, True
    # session 0015 (A18, requirement: a justified continuation): the look did not confirm the monitor's reason; the bound
    # bottle is near (or something is at the binding): the move is sent again
    info["resumed"] = item_of(info, "resumed", 0) + 1
    note("monitor cancel (" + reason + ") during " + label + " not confirmed by the look (d " + str(seen["d"]) + ", other_near " + str(seen["other_near"]) + ", low_near " + str(item_of(seen, "low_near")) + "): move sent again")
    if checked:
        # ENGINEERING E3: the cancelled path is discarded; what is sent now is a new checked path from where the hand is
        state, now = free_move(label + "-resume", position, quat, None, False, pos_tol, 4.0)
        ok = state == "reached"
        if state == "refused" or state == "unknown":
            info["motion"] = {"move": label + "-resume", "state": state, "kind": item_of(STATE["last_move"], "kind")}
        return ok, now, False
    ok, now = move(label + "-resume", position, quat, tries=tries, max_steps=max_steps, pos_tol=pos_tol, tolerance=tolerance)
    return ok, now, False


def record_invalidation(info, by, binding, seen, skill_effect, kind="moved"):
    # (session 0015, A23) one invalidated grasp condition: the bound bottle is no longer at its binding. Kept in
    # STATE["invalidations"] and in the try's record; `state` is filled by relocation_facts at the next observation,
    # `next_search` by relocate_candidates in the next search, the steps that followed by the task's conclude
    # Session 0016 (A25): kind "unverified": the condition could not be confirmed (no evidence either way); the close is
    # withheld and the earlier successful look is not taken for the present
    ends = "failed (" + GRASP_INVALID + ")"
    if by.startswith("monitor"):
        ends = "cancelled (bottle_moved)"
    elif kind == "unverified":
        ends = "failed (" + GRASP_UNVERIFIED + ")"
    condition = "the bound bottle stands within " + str(LOOK_NEAR) + " m of the binding (what the grasp is aimed at)"
    if kind == "unverified":
        condition = condition + ": NOT CONFIRMED by what either camera showed (insufficient evidence; not established as moved)"
    entry = {
        "step": steps_used(),
        "obs": STATE["observations"],
        "by": by,
        "kind": kind,
        "condition": condition,
        "binding": rounded(binding),
        "seen": [rounded(e) for e in item_of(seen, "elsewhere", [])[:3]],
        "effect": skill_effect,
        "skill": skill_effect + "; relocate_bottle ends (rise, return to the start) and returns " + ends,
        "binding_effect": "the binding " + str(rounded(binding)) + " is dropped; this relocation is not counted (STATE relocations), the next search binds from the next observation",
        "state": None,
        "next_search": None,
    }
    STATE["invalidations"].append(entry)
    info["invalidation"] = entry
    note("invalidation " + str(entry))
    return entry


def ik_seed_text(position, quat):
    # which seeds answered a pose (STATE["ik_seed"]), for the evidence of a binding (moved here from the drawer
    # task's program in session 0013)
    key = str(rounded(position, 3)) + "|" + str(rounded(quat, 3))
    tried = STATE["ik_seed"].get(key)
    if tried is None:
        return "cached"
    return ", ".join(tried)


def relocation_facts(bottles):
    # the facts `moved` and `placed` from this episode's relocations and the `bottles` seen now (moved here from the
    # drawer task's observe in session 0013, unchanged; both tasks' observe call it). Returns (moved, placed).
    # STATE["placed_seen"]: places of this episode's relocations seen occupied by a standing bottle-like thing, in
    # the order seen. `moved`: origins of the relocations (one per 0.03 m) with nothing bottle-like within 0.03 m
    # now; the last list when the segmentation did not answer (bottles None). `placed`: for each place seen
    # occupied, the standing thing nearest to it within PLACE_TOL now
    if bottles is not None:
        for rel in STATE["relocations"]:
            place = rel["place"]
            # session 0020 (A51): only a place this skill set a bottle down at (result placed). Drawer 0162/0177/0188, bottle 0167/0206:
            # the place of a put-back relocation lay within PLACE_TOL of the next bottle set down, `placed` held it twice, the step was
            # judged failed. A relocation without a result yet (none between skills) counts as before
            if item_of(rel, "result", "placed") != "placed":
                continue
            if not near_any(place, STATE["placed_seen"], 0.005):
                for b in bottles:
                    if item_of(b, "standing", False) and horizontal((b["x"], b["y"]), place) <= PLACE_TOL:
                        STATE["placed_seen"].append([place[0], place[1]])
                        break
    moved = None
    if bottles is not None:
        moved = []
        origins = []
        for rel in STATE["relocations"]:
            origin = rel["origin"]
            if near_any(origin, origins, MOVED_TOL):
                continue
            origins.append([origin[0], origin[1]])
            if not near_any(origin, bottles, MOVED_TOL):
                moved.append([origin[0], origin[1]])
        STATE["moved_last"] = moved
    elif STATE.get("moved_last") is not None:
        moved = [[m[0], m[1]] for m in STATE["moved_last"]]
    placed = None
    if bottles is not None:
        placed = []
        for place in STATE["placed_seen"]:
            best = None
            for b in bottles:
                d = horizontal((b["x"], b["y"]), place)
                if item_of(b, "standing", False) and d <= PLACE_TOL and (best is None or d < best[0]):
                    best = [d, b]
            if best is not None:
                placed.append([best[1]["x"], best[1]["y"]])
    invalidation_followup(bottles)
    return moved, placed


def invalidation_followup(bottles):
    # (session 0015, A23) the state estimate after an invalidation: at the first observation after it whose segmentation
    # answered, whether a bottle-like thing still stands at the binding and whether one stands where the look saw it
    if bottles is None:
        return
    for inv in STATE["invalidations"]:
        if item_of(inv, "state") is not None:
            continue
        at_binding = near_any(inv["binding"], bottles, MOVED_TOL)
        at_seen = None
        for s in item_of(inv, "seen", []):
            for b in bottles:
                if item_of(b, "standing", False) and horizontal((b["x"], b["y"]), s) <= LOOK_NEAR:
                    at_seen = rounded((b["x"], b["y"]))
        text = "observation " + str(STATE["observations"]) + ": "
        if at_binding and item_of(inv, "kind") == "unverified":
            # A25 (session 0016): the close was withheld for lack of evidence; the bottle was there after all (a cost in
            # steps, not a move)
            text = text + "a bottle-like thing stands at the binding: the withheld close was not needed (the evidence was insufficient, nothing had moved)"
        elif at_binding:
            text = text + "a bottle-like thing IS at the binding again: the look's verdict is not confirmed by the observation"
        elif item_of(inv, "kind") == "unverified":
            text = text + "nothing at the binding: withholding the close was right (where the bottle went: `bottles` and `changes`)"
        elif at_seen is not None:
            text = text + "nothing at the binding; the bottle stands at " + str(at_seen) + " in `bottles` (the change goes to `changes`, attributed by attribute_move)"
        else:
            text = text + "nothing at the binding; no standing bottle where the look saw it"
        inv["state"] = text
        inv["confirmed"] = not at_binding


def reloc_binding(b, place, yaw, lift, sdz, grip_dz, evidence):
    return {
        "roles": {
            "bottle": {"fact": "bottles", "x": b["x"], "y": b["y"]},
            "place": {"surface": str(item_of(place, "surface", "table")), "x": place["x"], "y": place["y"]},
        },
        "parameters": {
            "x": round(float(b["x"]), 4),
            "y": round(float(b["y"]), 4),
            "top": round(float(b["top"]), 4),
            "bottom": round(float(item_of(b, "bottom", 0.0)), 4),
            "place_x": round(float(place["x"]), 4),
            "place_y": round(float(place["y"]), 4),
            "surface_dz": round(float(sdz), 4),
            "yaw": float(yaw),
            "lift": round(float(lift), 4),
            "grip_dz": round(float(grip_dz), 4),
        },
        "evidence": evidence,
    }


def scene_cells(lo, hi, fresh=False):
    # session 0018 (A38): fresh=True reads the frame of the last control step whatever the cache holds, and leaves the cache as it is
    # (the place recheck before a carry)
    # A31 (session 0017). Adapted from the reference, excerpt 1 ("Full-Frame Depth Heightmap of a Fixture"): the whole agentview frame
    # as a point cloud (mask_to_point_cloud of `depth > 0`), cropped, binned in 1.5 cm cells that keep their highest point. Changed: the
    # crop is the task's place region plus CELL_MARGIN (not a fixture's median), at most CELL_POINTS_MAX points are read (stride), the
    # result is cached for the observation (the frame does not change while the planner searches). Neither call is a perception call.
    # Returns (cells {(ix, iy): highest z}, info). An empty crop (crop_point_cloud raises) leaves every cell unknown
    key = str(STATE["observations"]) + "|" + str(rounded(lo, 3)) + "|" + str(rounded(hi, 3))
    cache = STATE.get("cells_cache")
    if not fresh and cache is not None and item_of(cache, "key") == key:
        return cache["cells"], cache["info"]
    cells = {}
    info = {"obs": STATE["observations"], "box": [rounded(lo, 3), rounded(hi, 3)], "points": 0, "read": 0, "stride": 1, "cells": 0, "error": None}
    try:
        obs = None
        try:
            obs = get_observation("agentview")
        except Exception:
            obs = get_observation()
        cam = obs.cameras["agentview"]
        depth = None
        try:
            depth = cam.depth_m
        except Exception:
            depth = cam.depth
        cloud = mask_to_point_cloud(depth > 0, "agentview")
        cut = None
        try:
            cut = crop_point_cloud(cloud, (float(lo[0]), float(lo[1]), float(lo[2])), (float(hi[0]), float(hi[1]), float(hi[2])))
        except Exception as error:
            info["error"] = "crop: " + str(error)[:120]
        if cut is not None:
            pts = cut.points
            n = len(pts)
            stride = 1 + int(n / CELL_POINTS_MAX)
            info["points"] = n
            info["stride"] = stride
            read = 0
            for i in range(0, n, stride):
                p = pts[i]
                x = float(p[0])
                y = float(p[1])
                z = float(p[2])
                if z != z or x != x or y != y:
                    continue
                k = (int(math.floor(x / CELL)), int(math.floor(y / CELL)))
                v = cells.get(k)
                if v is None or z > v:
                    cells[k] = z
                read = read + 1
            info["read"] = read
    except Exception as error:
        info["error"] = str(error)[:160]
    info["cells"] = len(cells)
    if fresh:
        info["fresh"] = True
    else:
        STATE["cells_cache"] = {"key": key, "cells": cells, "info": info}
    note("scene_cells " + str(info))
    return cells, info


def cell_centre(k):
    return ((k[0] + 0.5) * CELL, (k[1] + 0.5) * CELL)


def cell_state(cells, k, sz, skip):
    # A31: 'skip' (a cell a known disk stands for), 'unknown' (no point: never free), 'occupied', 'below' (off the surface), 'support'
    if k in skip:
        return "skip"
    z = cells.get(k)
    if z is None:
        return "unknown"
    if z > sz + LEVEL_TOL:
        return "occupied"
    if z < sz - LEVEL_TOL:
        return "below"
    return "support"


def surface_estimate(cells, region):
    # A31: the table's height when the task gives none: the 0.25 quantile of the highest points of the cells inside the region (frame
    # 0076 step 0: -0.0110); None with fewer than 20 cells
    vals = []
    for k in cells:
        c = cell_centre(k)
        if c[0] >= region[0] and c[0] <= region[1] and c[1] >= region[2] and c[1] <= region[3]:
            vals.append(cells[k])
    if len(vals) < 20:
        return None
    return quantile(vals, 0.25)


def place_disks(facts, b):
    # A32/A34: the known bottles a place keeps its gap to: every bottle of `bottles` but the bound one and those this sequence moved away
    # (`moved`), and every place of `placed` (observed, or predicted by an earlier step of the sequence). Also the centres whose cells the
    # disks stand for ('leave': the bound bottle and moved ones; their cells are neither support nor occupied)
    disks = []
    leave = [[float(b["x"]), float(b["y"])]]
    for o in fget(facts, "bottles", []):
        oxy = xy_of(o)
        if oxy is None:
            continue
        if horizontal(oxy, (b["x"], b["y"])) < MOVED_TOL or is_moved(oxy, facts):
            leave.append([oxy[0], oxy[1]])
            continue
        r = BOTTLE_R
        if item_of(o, "lying", False):
            r = LYING_R
        disks.append({"xy": [oxy[0], oxy[1]], "r": r, "what": posture(o) + " bottle"})
    for p in fget(facts, "placed", []):
        pxy = xy_of(p)
        if pxy is None or near_any(pxy, [d["xy"] for d in disks], MOVED_TOL):
            continue
        disks.append({"xy": [pxy[0], pxy[1]], "r": BOTTLE_R, "what": "planned or seen placed bottle"})
    return disks, leave


def place_frame(facts, b, spec):
    # A31: what every place of one generation is judged on: the cells, the surface height, the cells known disks stand for, the occupied
    # cell centres, the disks. Returns None when the frame gave no cells or no surface
    region = spec["region"]
    sz = item_of(spec, "surface_z")
    # the crop reaches down to the table also for a raised surface: beyond its border a cell is then 'below', not unknown
    zlo = -0.06
    if sz is not None:
        zlo = min(float(sz) - 0.06, -0.06)
    lo = (float(region[0]) - CELL_MARGIN, float(region[2]) - CELL_MARGIN, zlo)
    hi = (float(region[1]) + CELL_MARGIN, float(region[3]) + CELL_MARGIN, 0.60)
    cells, info = scene_cells(lo, hi)
    if len(cells) == 0:
        return None, info
    if sz is None:
        sz = surface_estimate(cells, region)
        if sz is None:
            return None, info
    disks, leave = place_disks(facts, b)
    skip = set()
    centres = [d["xy"] for d in disks] + leave
    n = int(DISK_EXCL / CELL) + 1
    for c in centres:
        k0 = (int(math.floor(c[0] / CELL)), int(math.floor(c[1] / CELL)))
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                k = (k0[0] + i, k0[1] + j)
                if horizontal(cell_centre(k), c) <= DISK_EXCL:
                    skip.add(k)
    # session 0023 (A65): a bottle held in the hand hangs where the hand is (b["held_at"]); its cells and the hand's are neither support nor
    # occupied (HELD_EXCL), so that a place for it is judged on what stands on the surface
    hat = item_of(b, "held_at")
    if hat is not None:
        k0 = (int(math.floor(float(hat[0]) / CELL)), int(math.floor(float(hat[1]) / CELL)))
        n2 = int(HELD_EXCL / CELL) + 1
        for i in range(-n2, n2 + 1):
            for j in range(-n2, n2 + 1):
                k = (k0[0] + i, k0[1] + j)
                if horizontal(cell_centre(k), hat) <= HELD_EXCL:
                    skip.add(k)
    occ = []
    for k in cells:
        if cell_state(cells, k, sz, skip) == "occupied":
            occ.append(cell_centre(k))
    return {"cells": cells, "sz": float(sz), "skip": skip, "occ": occ, "disks": disks, "info": info}, info


def place_eval(frame, px, py):
    # A31/A32: one place. Footprint (cells within FOOT_R): counts per state; ring (FOOT_R..RING_R): unknown share; inset: the nearest cell
    # not at the surface level within INSET_MAX; gap_cell: body gap to the nearest occupied cell centre (less half a cell); gap_disk: body
    # gap to the nearest known disk
    cells = frame["cells"]
    sz = frame["sz"]
    skip = frame["skip"]
    ix0 = int(math.floor(px / CELL))
    iy0 = int(math.floor(py / CELL))
    n = int(INSET_MAX / CELL) + 2
    foot = {"support": 0, "occupied": 0, "below": 0, "unknown": 0, "skip": 0}
    ring_n = 0
    ring_unknown = 0
    inset = INSET_MAX
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            k = (ix0 + i, iy0 + j)
            c = cell_centre(k)
            d = math.sqrt((c[0] - px) ** 2 + (c[1] - py) ** 2)
            if d > INSET_MAX:
                continue
            s = cell_state(cells, k, sz, skip)
            if d <= FOOT_R:
                foot[s] = foot[s] + 1
            elif d <= RING_R:
                ring_n = ring_n + 1
                if s == "unknown":
                    ring_unknown = ring_unknown + 1
            if s != "support" and d < inset:
                inset = d
    total = foot["support"] + foot["occupied"] + foot["below"] + foot["unknown"] + foot["skip"]
    gap_cell = GAP_CAP
    for c in frame["occ"]:
        if abs(c[0] - px) > GAP_CAP + 0.06 or abs(c[1] - py) > GAP_CAP + 0.06:
            continue
        g = math.sqrt((c[0] - px) ** 2 + (c[1] - py) ** 2) - BOTTLE_R - 0.5 * CELL
        if g < gap_cell:
            gap_cell = g
    gap_disk = GAP_CAP
    disk_what = None
    for dk in frame["disks"]:
        g = horizontal(dk["xy"], (px, py)) - BOTTLE_R - float(dk["r"])
        if g < gap_disk:
            gap_disk = g
            disk_what = dk["what"] + " at " + str(rounded(dk["xy"]))
    support = 0.0
    if total > 0:
        support = float(foot["support"]) / float(total)
    ring = 0.0
    if ring_n > 0:
        ring = float(ring_unknown) / float(ring_n)
    return {"foot": foot, "support": round(support, 3), "unknown_ring": round(ring, 3), "inset": round(inset, 4),
            "gap_cell": round(gap_cell, 4), "gap_disk": round(gap_disk, 4), "disk": disk_what}


def place_verdict(ev, spec):
    # A31/A32: why the place is not observed free and supported now, or None (the required condition place_observed and the generator)
    if ev["foot"]["occupied"] > 0:
        return "footprint: " + str(ev["foot"]["occupied"]) + " occupied cell(s) within " + str(FOOT_R) + " m"
    if ev["support"] < SUPPORT_MIN:
        return ("footprint: the surface seen in " + str(ev["support"]) + " of its cells (< " + str(SUPPORT_MIN) + "; unknown "
                + str(ev["foot"]["unknown"]) + ", off the surface " + str(ev["foot"]["below"]) + ", a bottle's cells " + str(ev["foot"]["skip"]) + ")")
    if ev["gap_disk"] < GAP_DISK_MIN:
        return "gap " + str(ev["gap_disk"]) + " m to the " + str(ev["disk"]) + " (< " + str(GAP_DISK_MIN) + ")"
    if ev["gap_cell"] < GAP_CELL_MIN:
        return "gap " + str(ev["gap_cell"]) + " m to an occupied cell (< " + str(GAP_CELL_MIN) + ")"
    need = float(item_of(spec, "min_inset", 0.0))
    if ev["inset"] < need:
        return "inset " + str(ev["inset"]) + " m from the surface's border or an unseen cell (< " + str(need) + ")"
    return None


def place_class(ev, px, py, b, spec, failed_here):
    # A33: 'observed' (within SEED_R of a remembered place of this task where set-downs stood), 'similar' (gap, inset, reach, carry and
    # unknown ring within the range of those records: a heuristic, not an outcome), 'untested'; 'failed_here' when a set-down at this
    # place failed in this episode (A36). Returns (class, set-downs at the remembered place, text)
    if near_any((px, py), failed_here, SEED_R):
        return "failed_here", 0, "a relocation to this place failed in this episode"
    best = None
    for s in item_of(spec, "seeds", []):
        try:
            if horizontal((px, py), (s[0], s[1])) <= SEED_R and int(s[2]) > 0 and (best is None or int(s[2]) > int(best[2])):
                best = s
        except Exception:
            continue
    if best is not None:
        return "observed", int(best[2]), "remembered place " + str([best[0], best[1]]) + ": " + str(best[3])[:160]
    ex = item_of(spec, "experience", {})
    r = math.sqrt(px * px + py * py)
    carry = horizontal((b["x"], b["y"]), (px, py))
    reach = item_of(ex, "reach", [0.0, 0.0])
    ok = (ev["gap_cell"] >= float(item_of(ex, "gap_cell", 1.0)) and ev["gap_disk"] >= float(item_of(ex, "gap_disk", 1.0))
          and ev["inset"] >= float(item_of(ex, "inset", 1.0)) and r >= float(reach[0]) and r <= float(reach[1])
          and carry <= float(item_of(ex, "carry_max", 0.0)) and ev["unknown_ring"] <= float(item_of(ex, "unknown_ring_max", 0.0)))
    text = ("gap cell " + str(ev["gap_cell"]) + ", gap bottle " + str(ev["gap_disk"]) + ", inset " + str(ev["inset"]) + ", reach " + str(round(r, 3))
            + ", carry " + str(round(carry, 3)) + ", unknown ring " + str(ev["unknown_ring"]) + " against the range of " + str(item_of(ex, "records", "no record"))[:160])
    if ok:
        return "similar", 0, "within the range: " + text
    return "untested", 0, "outside the range: " + text


def place_score(ev, px, py, b):
    # A33: the geometric heuristic that orders places of one class (larger gap and inset, fewer unseen cells around, shorter carry)
    carry = horizontal((b["x"], b["y"]), (px, py))
    return round(min(ev["gap_cell"], ev["gap_disk"], 0.12) + 0.5 * min(ev["inset"], 0.08) - 0.25 * ev["unknown_ring"] - 0.2 * max(0.0, carry - 0.35), 4)


def place_key(c):
    return (CLASS_ORDER.get(c["class"], 9), -c["n_seed"], -c["score"])


def place_cost(carry, lift, sdz):
    # A33 (pool cost_steps): drawer relocations from the start took 851-861 steps with a carry of 0.34 m (0075-0080), 960-1022 with a
    # raised carry (0076, 0078); the bottle task 750-806 to the top (0081-0092). A heuristic: 850 + 400 per m of carry over 0.34, +130 for a
    # raised carry on the same surface
    extra = 0.0
    if float(lift) > BOTTLE_CARRY_LIFT + 0.001 and float(sdz) <= SAME_LEVEL_TOL:
        extra = 130.0
    return int(round(850.0 + 400.0 * max(0.0, float(carry) - 0.34) + extra))


def place_yaw(b, place, seed, lift, sdz, both):
    # A35: the hand turn with the solver: +90 first (every record's turn); -90 only when +90 has no answer with a margin above
    # RELOC_MARGIN_MIN or when `both` (after a failed relocation of this bottle); then best_yaw's rule (+90 unless -90 is better by 0.05)
    z_grip = float(b["top"]) - BOTTLE_GRIP_BELOW_TOP
    log = []
    m90, t90 = yaw_margin((b["x"], b["y"]), z_grip, place, yawed_down(90.0), seed, lift, sdz)
    log.append([90.0, m90])
    if m90 is not None and m90 > RELOC_MARGIN_MIN and not both:
        return [90.0, m90], log
    m270, t270 = yaw_margin((b["x"], b["y"]), z_grip, place, yawed_down(-90.0), seed, lift, sdz)
    log.append([-90.0, m270])
    best = None
    if m90 is not None and m90 > RELOC_MARGIN_MIN:
        best = [90.0, m90]
    if m270 is not None and m270 > RELOC_MARGIN_MIN and (best is None or m270 > best[1] + 0.05):
        best = [-90.0, m270]
    return best, log


def place_failures(history):
    # A36 (session 0017; was the drawer's failed_places): the places of relocations that went wrong in this episode, except those whose
    # bottle binding an invalidation of this episode explains (the bottle left before the close: the place was never tried)
    out = []
    for item in past(history, "relocate_bottle"):
        if not item["bad"] or item["params"] is None:
            continue
        try:
            bxy = (float(item["params"]["x"]), float(item["params"]["y"]))
            pxy = [float(item["params"]["place_x"]), float(item["params"]["place_y"])]
        except Exception:
            continue
        explained = False
        for inv in STATE.get("invalidations", []):
            try:
                if horizontal(inv["binding"], bxy) <= LOOK_NEAR + 0.01:
                    explained = True
            except Exception:
                continue
        if not explained:
            out.append(pxy)
    return out


def place_pool(facts, b, spec, per_bottle, failed_here, both, seed):
    # A31-A35: the ranked, distinct places for one bottle, each with its turn, lift, margin, class and measures; the places turned down
    # with their reasons (seeds always, others up to REJECT_LOG); and the record of the call. Steps: the frame (cached), seeds and a grid
    # over the task's region (GRID_MAX points), the task's exclusions and reach band, the footprint/gap/inset verdict, the class and score,
    # the order (class, set-downs at the seed, score), distinctness (DISTINCT), then the solver in that order until per_bottle places or
    # the bounds (GEN_IK_CALL in this call, GEN_IK_EPISODE in the episode)
    gen = {"obs": STATE["observations"], "bottle": rounded((b["x"], b["y"])), "surface": item_of(spec, "surface"), "grid": 0, "rejected": {},
           "duplicates": 0, "solver_calls": 0, "pool": [], "frame": None}
    rejected = []
    frame, info = place_frame(facts, b, spec)
    gen["frame"] = {"points": item_of(info, "points"), "cells": item_of(info, "cells"), "stride": item_of(info, "stride"), "error": item_of(info, "error")}
    if frame is None:
        gen["none"] = "no cells or no surface in the frame: nothing is observed free (every place unknown)"
        STATE["generations"] = (STATE["generations"] + [gen])[-12:]
        return [], rejected, gen
    gen["surface_z"] = round(frame["sz"], 4)
    region = spec["region"]
    pts = []
    for s in item_of(spec, "seeds", []):
        try:
            pts.append([float(s[0]), float(s[1]), True])
        except Exception:
            continue
    step = float(item_of(spec, "step", 0.03))
    nx = int((float(region[1]) - float(region[0])) / step) + 1
    ny = int((float(region[3]) - float(region[2])) / step) + 1
    for i in range(nx):
        for j in range(ny):
            if len(pts) >= GRID_MAX:
                break
            gx = round(float(region[0]) + i * step, 4)
            gy = round(float(region[2]) + j * step, 4)
            if near_any((gx, gy), [p for p in pts if p[2]], 0.02):
                continue
            pts.append([gx, gy, False])
    gen["grid"] = len(pts)
    reach = item_of(spec, "reach", [0.30, 0.85])
    cands = []
    for pt in pts:
        px = pt[0]
        py = pt[1]
        why = None
        for box in item_of(spec, "exclude", []):
            if px >= box["x_min"] and px <= box["x_max"] and py >= box["y_min"] and py <= box["y_max"]:
                why = "inside " + str(item_of(box, "name", "an excluded region"))
                break
        r = math.sqrt(px * px + py * py)
        if why is None and (r < float(reach[0]) or r > float(reach[1])):
            why = "reach " + str(round(r, 3)) + " m outside " + str(reach)
        ev = None
        if why is None:
            ev = place_eval(frame, px, py)
            why = place_verdict(ev, spec)
        if why is not None:
            head = why.split(":")[0].split(" ")[0]
            gen["rejected"][head] = gen["rejected"].get(head, 0) + 1
            if pt[2] or len(rejected) < REJECT_LOG:
                rejected.append({"x": px, "y": py, "why": ("remembered place: " if pt[2] else "") + why})
            continue
        cls, n_seed, ctext = place_class(ev, px, py, b, spec, failed_here)
        cands.append({"x": px, "y": py, "ev": ev, "class": cls, "n_seed": n_seed, "ctext": ctext, "score": place_score(ev, px, py, b)})
    ordered = sorted(cands, key=place_key)
    kept = []
    for c in ordered:
        if near_any((c["x"], c["y"]), kept, DISTINCT):
            gen["duplicates"] = gen["duplicates"] + 1
            continue
        kept.append(c)
    pool = []
    calls0 = STATE["ik_calls"]
    bottom = float(item_of(b, "bottom", 0.0))
    for c in kept:
        if len(pool) >= per_bottle:
            break
        used = STATE["ik_calls"] - calls0
        if used >= GEN_IK_CALL or STATE["gen_ik"] + used >= GEN_IK_EPISODE:
            gen["rejected"]["bound"] = gen["rejected"].get("bound", 0) + 1
            if len(rejected) < REJECT_LOG + 4:
                rejected.append({"x": c["x"], "y": c["y"], "why": "beyond the solver bound (" + str(used) + " calls in this generation, " + str(STATE["gen_ik"] + used) + " in the episode)"})
            continue
        # the task's own required check (task_place_clear) before the solver: the pool holds no place the condition would exclude
        pc = None
        try:
            pc = task_place_clear(facts, {"roles": {}, "parameters": {"x": b["x"], "y": b["y"], "place_x": c["x"], "place_y": c["y"]}})
        except Exception:
            pc = None
        if pc is not None and item_of(pc, "status") == "fails":
            gen["rejected"]["task"] = gen["rejected"].get("task", 0) + 1
            if len(rejected) < REJECT_LOG + 4:
                rejected.append({"x": c["x"], "y": c["y"], "why": "task_place_clear: " + str(item_of(pc, "evidence"))[:200]})
            continue
        place = {"x": c["x"], "y": c["y"], "surface_z": item_of(spec, "surface_z")}
        sdz = surface_dz_of(b, place)
        lift, blockers = carry_plan(facts, (float(b["x"]), float(b["y"])), (c["x"], c["y"]), bottom, sdz)
        best, log = place_yaw(b, (c["x"], c["y"]), seed, lift, sdz, both)
        if best is None:
            gen["rejected"]["solver"] = gen["rejected"].get("solver", 0) + 1
            rejected.append({"x": c["x"], "y": c["y"], "why": "solver: lift " + str(lift) + ", turn margins " + str(log) + " (none > " + str(RELOC_MARGIN_MIN) + ")"})
            continue
        c["yaw"] = best[0]
        c["margin"] = best[1]
        c["log"] = log
        c["lift"] = lift
        c["blockers"] = blockers
        c["sdz"] = sdz
        c["carry"] = round(horizontal((b["x"], b["y"]), (c["x"], c["y"])), 4)
        c["cost"] = place_cost(c["carry"], lift, sdz)
        pool.append(c)
    used = STATE["ik_calls"] - calls0
    STATE["gen_ik"] = STATE["gen_ik"] + used
    gen["solver_calls"] = used
    gen["solver_calls_episode"] = STATE["gen_ik"]
    gen["pool"] = [[c["class"], rounded((c["x"], c["y"])), c["ev"]["gap_cell"], c["ev"]["gap_disk"], c["ev"]["inset"], c["yaw"], c["lift"]] for c in pool]
    STATE["generations"] = (STATE["generations"] + [gen])[-12:]
    note("place_pool " + str(gen)[:1500])
    return pool, rejected, gen


def relocate_candidates(facts, limit, history):
    # Session 0017 (A31-A36): the POOL of the shared skill (declared "pool": true): for every bottle the task wants moved
    # (`task_bottles(facts)`, in the task's order), the ranked distinct places of place_pool (the task's region, surface, exclusions and
    # remembered places from `task_place_spec(facts, bottle)`), each a binding with its turn, lift and measures and its own cost_steps;
    # the bottles' lists interleaved (the best place of each bottle first), at most POOL_MAX, then the places turned down as `rejected`
    # entries. For a bottle whose relocation failed in this episode at the same position (within MOVED_TOL), its first place is offered
    # with the other turn first (when the failed turn was the best) and the grasp 8 mm lower (the bottle task's alternatives of 0002-0008).
    # Was (A9, session 0013): one candidate per bottle with the first clear place of a fixed list (drawer) or one rule point (bottle)
    # session 0019 (A47): the skill opens the gripper first: with a bottle still in the hand it is offered for nothing (it would drop it)
    # session 0023 (A65): unless the facts of this point of the search say the hand holds no bottle (predicted by place_held_bottle): a
    # relocation of a second bottle may then follow the set-down of the held one (drawer 0257/0278: a second bottle in the swept volume)
    try:
        if bottle_in_hand_now(read_state()) and not facts_say_released(facts):
            STATE["reloc_none"] = "relocate_candidates: a bottle is still in the hand (the last relocation ended held): no relocation is offered before place_held_bottle"
            return []
    except Exception:
        pass
    try:
        wanted = task_bottles(facts)
    except Exception as error:
        note("task_bottles raised " + str(error)[:160])
        return []
    if wanted is None:
        return []
    # (session 0015, A23) the first search after an invalidation: which bottles this skill is offered for now
    for inv in STATE["invalidations"]:
        if item_of(inv, "next_search") is None:
            inv["next_search"] = ("search after observation " + str(STATE["observations"]) + ": relocate_bottle asked for "
                                  + str([rounded((float(b["x"]), float(b["y"]))) for b in wanted][:3]))
    seed = fget(facts, "joints")
    prior = past(history, "relocate_bottle")
    failed_here = place_failures(history)
    per_bottle = POOL_MAX
    if len(wanted) > 1:
        per_bottle = max(2, int(POOL_MAX / len(wanted)))
    lists = []
    turned_down = []
    for b in wanted:
        xy = (float(b["x"]), float(b["y"]))
        failed_yaws = []
        for item in prior:
            if not item["bad"] or item["params"] is None:
                continue
            try:
                if horizontal(xy, (float(item["params"]["x"]), float(item["params"]["y"]))) < MOVED_TOL:
                    failed_yaws.append(float(item_of(item["params"], "yaw", 90.0)))
            except Exception:
                continue
        spec = None
        try:
            spec = task_place_spec(facts, b)
        except Exception as error:
            note("task_place_spec raised " + str(error)[:160])
            spec = None
        if spec is None:
            STATE["reloc_none"] = "relocate_candidates: the task offers no place region for the bottle at " + str([b["x"], b["y"]])
            continue
        pool, rejected, gen = place_pool(facts, b, spec, per_bottle, failed_here, len(failed_yaws) > 0, seed)
        surface = str(item_of(spec, "surface", "table"))
        for r in rejected:
            turned_down.append({"roles": {"bottle": {"fact": "bottles", "x": b["x"], "y": b["y"]}, "place": {"surface": surface, "x": r["x"], "y": r["y"]}},
                                "parameters": {"x": round(float(b["x"]), 4), "y": round(float(b["y"]), 4), "place_x": round(float(r["x"]), 4), "place_y": round(float(r["y"]), 4)},
                                "rejected": str(r["why"])[:300]})
        bindings = []
        for k in range(len(pool)):
            c = pool[k]
            place = {"x": c["x"], "y": c["y"], "surface": surface, "surface_z": item_of(spec, "surface_z")}
            carry_text = "carry 0.14 above the grasp (nothing standing within " + str(CARRY_CLEAR) + " m of the path)"
            if c["lift"] > BOTTLE_CARRY_LIFT + 0.001:
                carry_text = "carry raised to " + str(c["lift"]) + " above the grasp: things near the path " + str(c["blockers"])[:240]
            level = "on the bottle's own surface"
            if c["sdz"] > SAME_LEVEL_TOL:
                level = "on a surface " + str(c["sdz"]) + " m above the bottle's (contact-stepping set-down)"
            text = ("pool rank " + str(k) + " of " + str(len(pool)) + " for the bottle at " + str([b["x"], b["y"]]) + "; place " + str([c["x"], c["y"]]) + " " + level
                    + "; class " + c["class"] + " (" + c["ctext"][:220] + "); footprint support " + str(c["ev"]["support"]) + ", gap cell "
                    + str(c["ev"]["gap_cell"]) + ", gap bottle " + str(c["ev"]["gap_disk"]) + ", inset " + str(c["ev"]["inset"]) + ", unknown ring "
                    + str(c["ev"]["unknown_ring"]) + "; " + carry_text + "; turn margins " + str(c["log"]))
            yaws = [c["yaw"]]
            if len(failed_yaws) > 0 and k == 0:
                other = None
                for entry in c["log"]:
                    if entry[0] != c["yaw"] and entry[1] is not None and entry[1] > RELOC_MARGIN_MIN:
                        other = entry[0]
                if other is not None and c["yaw"] in failed_yaws and other not in failed_yaws:
                    yaws = [other, c["yaw"]]
                elif other is not None:
                    yaws = [c["yaw"], other]
            for yaw in yaws:
                lead = ""
                if len(failed_yaws) > 0 and k == 0:
                    lead = "after a failed relocation here, turn " + str(yaw) + "; "
                bindings.append(pool_binding(b, place, c, yaw, BOTTLE_GRIP_BELOW_TOP, lead + text))
            if len(failed_yaws) > 0 and k == 0:
                bindings.append(pool_binding(b, place, c, yaws[0], BOTTLE_GRIP_BELOW_TOP + 0.008, "after a failed relocation here, the grasp 8 mm lower; " + text))
        if len(pool) == 0:
            text = ("relocate_candidates: no place for the standing bottle at " + str([b["x"], b["y"]]) + ": generation " + str(gen)[:600]
                    + "; turned down " + str([r["why"] for r in rejected[:4]])[:500])
            STATE["reloc_none"] = text
            note(text[:1500])
        lists.append(bindings)
    out = []
    i = 0
    while len(out) < POOL_MAX:
        added = False
        for bl in lists:
            if i < len(bl) and len(out) < POOL_MAX:
                out.append(bl[i])
                added = True
        if not added:
            break
        i = i + 1
    return out + turned_down[:2 * REJECT_LOG + 4]


def pool_binding(b, place, c, yaw, grip_dz, evidence):
    # A33: a binding of the pool: reloc_binding with the place's class and measures (read by place_tried / place_similar and the
    # account) and its own cost_steps
    out = reloc_binding(b, place, yaw, c["lift"], c["sdz"], grip_dz, evidence)
    out["roles"]["place"]["class"] = c["class"]
    out["parameters"]["place_class"] = c["class"]
    out["parameters"]["gap_cell"] = c["ev"]["gap_cell"]
    out["parameters"]["gap_bottle"] = c["ev"]["gap_disk"]
    out["parameters"]["inset"] = c["ev"]["inset"]
    out["parameters"]["support"] = c["ev"]["support"]
    out["parameters"]["unknown_ring"] = c["ev"]["unknown_ring"]
    out["parameters"]["carry"] = c["carry"]
    out["cost_steps"] = c["cost"]
    return out


def relocate_place_clear(facts, binding):
    # required, geometry: the task says whether the place is valid (`task_place_clear`): drawer, outside the swept
    # volume and clear of what the bottle prompt returns; bottle, inside the measured cabinet top
    try:
        return task_place_clear(facts, binding)
    except Exception as error:
        return status("unknown", "task_place_clear raised " + str(error)[:160])


def relocate_place_tried(facts, binding):
    # advisory, learned (session 0017, A33; was the task's task_place_tried): holds for a place within SEED_R of a remembered place of this
    # task where the records' set-downs stood (class 'observed'); fails for a place whose relocation failed in this episode; otherwise
    # unknown: a place no record set a bottle down at is never given an established success
    cls = par(binding, "place_class")
    if cls == "observed":
        return status("holds", "within " + str(SEED_R) + " m of a place where this task's records set bottles down and they stood")
    if cls == "failed_here":
        return status("fails", "a relocation to this place failed in this episode")
    return status("unknown", "no record set a bottle down here (class " + str(cls) + ")")


def relocate_place_similar(facts, binding):
    # advisory, hypothesis (session 0017, A33): the place's measures (gap, inset, reach, carry, unseen cells around) lie within the range of
    # the records' set-downs; a heuristic that generalizes by properties, not an observed outcome at this place
    cls = par(binding, "place_class")
    text = ("gap cell " + str(par(binding, "gap_cell")) + ", gap bottle " + str(par(binding, "gap_bottle")) + ", inset " + str(par(binding, "inset"))
            + ", carry " + str(par(binding, "carry")) + ", unknown ring " + str(par(binding, "unknown_ring")) + " (class " + str(cls) + ")")
    if cls in ("observed", "similar"):
        return status("holds", text)
    return status("unknown", text + ": outside the range of the records")


def relocate_place_observed(facts, binding):
    # required, geometry (session 0017, A31/A32/A34): judged NOW on the frame's cells (cached for the observation) and on the facts (known
    # bottles, places planned by earlier steps of the sequence): the footprint is seen supported and free, the gaps hold. Unknown when the
    # frame gave no cells (nothing is then taken as free, and nothing excluded either)
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    x = par(binding, "x")
    y = par(binding, "y")
    if px is None or x is None:
        return status("unknown", "binding incomplete")
    b = {"x": x, "y": y, "top": par(binding, "top", 0.15), "bottom": par(binding, "bottom", 0.0)}
    spec = None
    try:
        spec = task_place_spec(facts, b)
    except Exception as error:
        return status("unknown", "task_place_spec raised " + str(error)[:120])
    if spec is None:
        return status("unknown", "the task offers no place region")
    frame, info = place_frame(facts, b, spec)
    if frame is None:
        return status("unknown", "no cells or no surface in the frame (" + str(item_of(info, "error")) + ")")
    ev = place_eval(frame, float(px), float(py))
    why = place_verdict(ev, spec)
    text = ("surface z " + str(round(frame["sz"], 4)) + "; footprint " + str(ev["foot"]) + ", support " + str(ev["support"]) + ", gap cell "
            + str(ev["gap_cell"]) + ", gap bottle " + str(ev["gap_disk"]) + " (" + str(ev["disk"]) + "), inset " + str(ev["inset"]))
    if why is not None:
        return status("fails", why + "; " + text)
    return status("holds", text)


def relocate_carry_clear(facts, binding):
    # (moved here from the drawer task's program in session 0013) what the carry passes: the records' 0.14 above the
    # grasp, or raised by carry_plan
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    x = par(binding, "x")
    px = par(binding, "place_x")
    if x is None or px is None:
        return status("unknown", "binding incomplete")
    if lift <= BOTTLE_CARRY_LIFT + 0.001:
        return status("holds", "no standing bottle-like thing within " + str(CARRY_CLEAR) + " m of the carry path and no named thing near it: the records' carry")
    # drawer 0022, 0023, 0041, 0044: the raised carry passed a placed bottle 0.013 m away and it stayed standing;
    # bottle 0003-0008: the carry 0.07 over the cabinet top
    return status("holds", "the carry is raised to " + str(lift) + " above the grasp to pass what stands near the path")


def relocate_predict(facts, binding):
    # effect `relocated`: the bound bottle's origin is empty (`moved` + its origin), and what the task predicts of
    # its own facts (`task_predict`: drawer, one fewer bottle in the swept volume; bottle, the bottle on the top)
    x = par(binding, "x")
    y = par(binding, "y")
    out = {}
    moved = [[m[0], m[1]] for m in fget(facts, "moved", [])]
    moved.append([x, y])
    out["moved"] = moved
    extra = None
    try:
        extra = task_predict(facts, binding)
    except Exception as error:
        note("task_predict raised " + str(error)[:160])
        extra = None
    if extra is not None:
        for key in extra:
            out[key] = extra[key]
    return out


def relocate_reachable(facts, binding):
    x = par(binding, "x")
    y = par(binding, "y")
    top = par(binding, "top")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    yaw = par(binding, "yaw", 90.0)
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    sdz = par(binding, "surface_dz", 0.0)
    grip_dz = par(binding, "grip_dz", BOTTLE_GRIP_BELOW_TOP)
    if x is None or px is None or top is None:
        return status("unknown", "binding incomplete")
    q = yawed_down(yaw)
    z_grip = float(top) - float(grip_dz)
    margin, text = yaw_margin((x, y), z_grip, (px, py), q, fget(facts, "joints"), float(lift), float(sdz))
    if margin is None:
        return status("fails", text + " yaw " + str(yaw))
    if margin <= RELOC_MARGIN_MIN:
        return status("fails", text + "; joint-limit margin " + str(margin) + " rad <= " + str(RELOC_MARGIN_MIN) + " (yaw " + str(yaw) + ")")
    return status("holds", text + ", joint-limit margin " + str(margin) + " rad (yaw " + str(yaw) + ")")


def bound_bottle(facts, binding):
    x = par(binding, "x")
    y = par(binding, "y")
    if x is None:
        return None
    best = None
    for b in fget(facts, "bottles", []):
        d = horizontal((b["x"], b["y"]), (x, y))
        if d < MOVED_TOL and (best is None or d < best[0]):
            best = [d, b]
    if best is None:
        return None
    return best[1]


def relocate_upright(facts, binding):
    b = bound_bottle(facts, binding)
    if b is None:
        return status("unknown", "the bound bottle is not among the bottles seen")
    if item_of(b, "standing", False):
        return status("holds", "standing, top taken at " + str(item_of(b, "top")))
    return status("fails", "not standing")


def relocate_predict_hand(facts, binding):
    # effect hand_released (S5, changes.md): the skill opens the gripper before it goes to the bottle and ends
    # with the arm at its start pose. 0034 search 1 (step 349): without this prediction the planner composed
    # relocate_bottle -> pull_drawer from a hand holding the bar; the relocation let go of it (observation 2,
    # holding_handle false, gripper 0.999) and the plan was revised at step 1503
    # Session 0013: `ee` (the arm back at its start) is no longer predicted here. In the bottle task the episode is
    # declared during the rise after the release (0003-0008), so the hand is not at the start when observed; the
    # drawer task predicts it through task_predict (its grasp generator reads `ee`)
    out = {}
    if fget(facts, "holding_handle") is True:
        out["holding_handle"] = False
    return out


def relocate_predict_placed(facts, binding):
    # effect placed_upright: the bound bottle stands at the place and every bottle placed before still stands
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    placed = [[p[0], p[1]] for p in fget(facts, "placed", [])]
    placed.append([px, py])
    return {"placed": placed}


# ---- session 0018 (A38, execution): the bound place judged again right before the carry, on what is seen now. Drawer 0129: the scene
# moved the other bottle (0.5604, 0.3503) -> (0.5746, 0.2481) by step 280 (monitor bottle_displaced), 0.057 m from the place (0.63, 0.26)
# judged free at step 0; the bottle was set down there (deviated, account violated). Drawer 0128: the same kind of move at 420, the carry
# refused at 483. Invalid only on positive evidence: a standing bottle-like thing of the carry-start look within 2 * BOTTLE_R + RECHECK_GAP
# of the place (not at the hand), or RECHECK_OCC_MIN cells of a fresh frame within FOOT_R of the place standing RECHECK_Z_LO..RECHECK_Z_HI
# above its surface (the footprint had no occupied cell when the place was chosen). No look and no cells: unknown, the place is kept
RECHECK_GAP = 0.01
RECHECK_HAND_R = 0.06
RECHECK_OCC_MIN = 3
RECHECK_Z_LO = 0.03
RECHECK_Z_HI = 0.35


def place_recheck(bx, by, px, py, surface_z, seen):
    # returns {"verdict": valid / invalid / unknown, "why": [...], ...}; sends no control step (one look was made by the caller; the
    # frame read here is not a perception call)
    out = {"place": rounded((px, py)), "verdict": "unknown", "why": [], "bottles": None, "cells": None, "step": steps_used()}
    hand = None
    if len(STATE["path"]) > 0:
        hand = STATE["path"][-1]
    if seen is not None and item_of(seen, "ok", False):
        near = []
        for s in item_of(seen, "standing", []):
            try:
                sxy = (float(s["x"]), float(s["y"]))
            except Exception:
                continue
            if hand is not None and horizontal(sxy, hand) < RECHECK_HAND_R:
                continue
            if horizontal(sxy, (bx, by)) < RECHECK_HAND_R:
                continue
            gap = horizontal(sxy, (px, py)) - 2.0 * BOTTLE_R
            if gap < RECHECK_GAP:
                near.append([round(sxy[0], 4), round(sxy[1], 4), round(gap, 4)])
        out["bottles"] = near
        if len(near) > 0:
            out["why"].append("a standing bottle-like thing at " + str(near[:3]) + " (body gap < " + str(RECHECK_GAP) + ")")
    count = None
    try:
        lo = (float(px) - 0.06, float(py) - 0.06, float(surface_z) - 0.06)
        hi = (float(px) + 0.06, float(py) + 0.06, float(surface_z) + RECHECK_Z_HI + 0.05)
        cells, info = scene_cells(lo, hi, True)
        if len(cells) > 0:
            count = 0
            for k in cells:
                c = cell_centre(k)
                if horizontal(c, (px, py)) > FOOT_R:
                    continue
                dz = cells[k] - float(surface_z)
                if dz >= RECHECK_Z_LO and dz <= RECHECK_Z_HI:
                    count = count + 1
        else:
            out["cells_error"] = item_of(info, "error")
    except Exception as error:
        out["cells_error"] = str(error)[:120]
    out["cells"] = count
    if count is not None and count >= RECHECK_OCC_MIN:
        out["why"].append(str(count) + " cell(s) of the footprint stand " + str(RECHECK_Z_LO) + "-" + str(RECHECK_Z_HI) + " m above the surface " + str(round(float(surface_z), 4)))
    if len(out["why"]) > 0:
        out["verdict"] = "invalid"
    elif out["bottles"] is not None or count is not None:
        out["verdict"] = "valid"
    rechecks = item_of(STATE, "place_rechecks", [])
    rechecks.append(out)
    STATE["place_rechecks"] = rechecks[-8:]
    note("place_recheck " + str(out))
    return out


def relocate_bottle(bx, by, top, place, yaw, lift, sdz=0.0, grip_dz=BOTTLE_GRIP_BELOW_TOP, things=None):
    # the motion of the shared skill (session 0013). As the records of the drawer task up to the carry; then the
    # set-down of the drawer records on the bottle's own surface (sdz within SAME_LEVEL_TOL) or the contact-stepping
    # set-down of the bottle task's records on a raised surface (A1). New: a pass over named things on the way to
    # the bottle (A3), a look at the bound bottle from the pre-grasp and after a monitor cancel (A4), the neck grasp
    # held from BOTTLE_GRIP_MIN (A5), the carry-fix of the bottle task, and a put-back at the origin when the bottle
    # cannot be set down at the place. Results: placed, moved, missed, lost, aborted, put back, episode ended.
    # Session 0015 (A17): a look right before the close (pre-close); every invalidation is recorded (record_invalidation)
    rec = {
        "target": rounded((bx, by)),
        "top": round(top, 4),
        "steps_left": steps_left(),
        "result": "aborted",
        "proprio_ok": False,
        "tries": [],
        "place": rounded(place),
        "yaw": yaw,
        "carry_lift": round(lift, 4),
        "surface_dz": round(float(sdz), 4),
        "grip_dz": round(float(grip_dz), 4),
    }
    report["bottle"]["relocation"] = rec
    report["bottle"]["relocations"].append(rec)
    gq = yawed_down(yaw)
    GRASP_Q["q"] = gq
    GRASP_Q["yaw"] = yaw
    if things is None:
        things = []
    raised = float(sdz) > SAME_LEVEL_TOL
    rec["raised"] = raised
    # A3: pass over a named thing between the hand and the bottle (the bottle task's clear-over; never needed in a
    # record; the drawer task names none)
    now = read_state()
    cz = clear_height(things, (now["p"][0], now["p"][1]), (bx, by))
    rec["approach_clear_z"] = cz
    if cz > top + 0.085 and not FLAGS["ended"]:
        if now["p"][2] < cz:
            move("bottle-clear-up", (now["p"][0], now["p"][1], cz), tuple(now["q"]), tries=2, max_steps=150, pos_tol=0.015, ang_tol=8.0)
        move("bottle-clear-over", (bx, by, max(cz, now["p"][2])), gq, tries=3, max_steps=200, pos_tol=0.015, ang_tol=6.0)
    for attempt in range(2):
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        z_grip = top - grip_dz - 0.008 * attempt
        info = {"attempt": attempt, "xy": rounded((bx, by)), "z_grip": round(z_grip, 4)}
        rec["tries"].append(info)
        gripper_cmd("bottle-open-" + str(attempt), "open")
        # A14 (session 0014): the approach moves stop at a monitor cancel and look (approach_move)
        ok, now, gone = approach_move("bottle-pre-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 3, 200, 0.010, 0.01, True)
        if gone:
            info["stop"] = "a monitor cancelled the approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
            rec["result"] = "moved"
            return rec
        if not ok:
            info["stop"] = "pre-grasp not reached"
            no_checked_path(info, rec, "the pre-grasp")
            return rec
        # A4: is the bound bottle still there? (bottle 0008: the scene had moved it 0.27 m before the hand came)
        seen = look_bound(bx, by, "pre-" + str(attempt))
        info["look"] = [seen["d"], seen["elsewhere"][:3]]
        if seen["moved"]:
            info["stop"] = "the bound bottle is not at " + str(rounded((bx, by))) + ": standing bottle-like things seen at " + str(seen["elsewhere"][:3])
            record_invalidation(info, "the program's look pre-" + str(attempt) + " at the pre-grasp", (bx, by), seen,
                                "the descent was not started; no close was sent")
            rec["result"] = "moved"
            return rec
        if seen["near"] is not None and seen["d"] > LOOK_REAIM and not FLAGS["ended"]:
            bx = float(seen["near"]["x"])
            by = float(seen["near"]["y"])
            info["reaimed"] = rounded((bx, by))
            ok, now, gone = approach_move("bottle-pre-again-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01, True)
            if gone:
                info["stop"] = "a monitor cancelled the re-aimed approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
                rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                rec["result"] = "moved"
                return rec
            if not ok:
                info["stop"] = "pre-grasp not reached after re-aiming"
                no_checked_path(info, rec, "the re-aimed pre-grasp")
                return rec
        # A4/A14: a monitor cancel during the descent stops the move; the look decides: the bound bottle seen elsewhere
        # ends the skill (rise to the pre-grasp height first), else the move is sent again (session 0013 retried the
        # move first and looked after the descent)
        gone = False
        for leg in (("bottle-near-", top + 0.02, 0.005), ("bottle-at-", z_grip, 0.003)):
            ok, now, gone = approach_move(leg[0] + str(attempt), (bx, by, leg[1]), gq, bx, by, info, 2, 120, 0.008, leg[2])
            if gone or FLAGS["ended"]:
                break
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        if gone:
            info["stop"] = "a monitor cancelled the descent (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
            move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            rec["result"] = "moved"
            return rec
        xy_err = horizontal(now["p"], (bx, by))
        info["xy_err"] = round(xy_err, 4)
        info["z_at"] = round(now["p"][2], 4)
        if xy_err > 0.015 or abs(now["p"][2] - z_grip) > 0.012:
            info["stop"] = "grasp pose not reached"
            move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            return rec
        # A17 (session 0015) [execution]: the conditions of the grasp are checked again when the close is about to be
        # sent: a look at the bound bottle from the grasp pose, with no control step between it and the close. The
        # pre-grasp look of about 30-50 steps before is not authoritative any more: drawer 0053 (moved between steps 227
        # and 240, closed on air at 273), bottle 0026 (moved by 240, closed at 259), 0028 (moved between 240 and 260,
        # closed at 274). Moved -> no close: rise, end the skill
        # A25 (session 0016) [execution]: the close needs POSITIVE evidence now (grasp_gate verdict `present`); a look that
        # saw nothing is `unverified`, never present. Bottle 0072 step 271: nothing seen (overlay 84B6), closed on air at
        # 272. Unverified at the grasp pose: rise to the pre-grasp height and judge again with both cameras (relook);
        # descend once more only on positive evidence, and judge again before the close (pre-close-again)
        gate = grasp_gate(bx, by, z_grip, "pre-close-" + str(attempt))
        info["pre_close"] = gate_summary(gate)
        up_done = False
        if gate["verdict"] == "unverified" and not FLAGS["ended"]:
            move("bottle-relook-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            up_done = True
            if not FLAGS["ended"]:
                gate = grasp_gate(bx, by, z_grip, "relook-" + str(attempt))
                info["relook"] = gate_summary(gate)
            if gate["verdict"] == "present" and not FLAGS["ended"]:
                if gate["near"] is not None and gate["d"] is not None and gate["d"] > LOOK_REAIM:
                    # re-aim only on agentview's standing shape (the hand camera's position is a hypothesis, A26)
                    bx = float(gate["near"]["x"])
                    by = float(gate["near"]["y"])
                    info["reaimed_relook"] = rounded((bx, by))
                    ok, now, gone = approach_move("bottle-pre-relook-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01, True)
                    if gone or not ok:
                        info["stop"] = "the re-aimed pre-grasp after the relook: " + ("a monitor cancel and the look saw the bound bottle elsewhere" if gone else "not reached")
                        if gone:
                            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                            rec["result"] = "moved"
                        else:
                            no_checked_path(info, rec, "the re-aimed pre-grasp after the relook")
                        return rec
                gone = False
                for leg in (("bottle-near-again-", top + 0.02, 0.005), ("bottle-at-again-", z_grip, 0.003)):
                    ok, now, gone = approach_move(leg[0] + str(attempt), (bx, by, leg[1]), gq, bx, by, info, 2, 120, 0.008, leg[2])
                    if gone or FLAGS["ended"]:
                        break
                if FLAGS["ended"]:
                    rec["result"] = "episode ended"
                    return rec
                if gone:
                    info["stop"] = "a monitor cancelled the second descent (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
                    rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                    move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
                    rec["result"] = "moved"
                    return rec
                if horizontal(now["p"], (bx, by)) > 0.015 or abs(now["p"][2] - z_grip) > 0.012:
                    info["stop"] = "grasp pose not reached on the second descent"
                    move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
                    return rec
                up_done = False
                gate = grasp_gate(bx, by, z_grip, "pre-close-again-" + str(attempt))
                info["pre_close_again"] = gate_summary(gate)
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        if gate["verdict"] != "present":
            if gate["verdict"] == "moved":
                info["stop"] = ("the gate " + gate["tag"] + " saw no bottle at " + str(rounded((bx, by))) + " and a standing bottle at a new spot "
                                + str(gate["elsewhere"][:3]) + ": no close")
                record_invalidation(info, "the program's gate " + gate["tag"] + " (" + str(gate["by"])[:160] + ")", (bx, by), gate,
                                    "the close was not sent", "moved")
                rec["result"] = "moved"
            else:
                info["stop"] = "the close was withheld: " + str(gate["by"])[:300]
                record_invalidation(info, "the program's gate " + gate["tag"] + " (" + str(gate["by"])[:160] + ")", (bx, by), gate,
                                    "the close was withheld (no evidence that the bound bottle was at the binding)", "unverified")
                rec["result"] = "unverified"
            if not up_done:
                move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            return rec
        info["gate_before_close"] = gate["tag"] + ": " + str(gate["by"])[:200]
        info["closed"] = True
        now = gripper_cmd("bottle-grip-" + str(attempt), "close")
        info["reading"] = round(now["g"], 3)
        z_meas = now["p"][2]
        # A5: held from BOTTLE_GRIP_MIN (was HOLD_MIN 0.04: bottle 0008 closed on air at 0.05)
        held = now["g"] > BOTTLE_GRIP_MIN and now["g"] < BOTTLE_HELD_MAX
        if held:
            ok, now = move("bottle-lift1-" + str(attempt), (bx, by, z_meas + 0.02), gq, tries=2, max_steps=80, pos_tol=0.008)
            info["reading_lift1"] = round(now["g"], 3)
            held = now["g"] > HOLD_MIN
            if not held:
                info["stop"] = "slipped during the first 2 cm"
        else:
            info["stop"] = "missed (reading " + str(round(now["g"], 3)) + ")"
        if not held:
            gripper_cmd("bottle-reopen-" + str(attempt), "open")
            move("bottle-up-" + str(attempt), (bx, by, top + 0.08), gq, tries=2, max_steps=150)
            if attempt == 0 and not FLAGS["ended"]:
                # A4: a second attempt only at a bottle seen standing within LOOK_NEAR (the package's retry went to
                # the old position when the look found nothing; never ran)
                seen = look_bound(bx, by, "retry")
                if seen["near"] is not None:
                    bx = float(seen["near"]["x"])
                    by = float(seen["near"]["y"])
                    info["retry_xy"] = rounded((bx, by))
                    continue
                info["retry"] = "the bound bottle was not seen standing within " + str(LOOK_NEAR) + " m"
                if seen["moved"]:
                    # A23: the close had been sent at a target the bottle had left (what 0026/0028/drawer 0053 did)
                    info["closed_at_invalid"] = True
                    inv_closed = record_invalidation(info, "the gripper reading after the close (" + str(info["reading"]) + ") and the program's look retry", (bx, by), seen,
                                                     "a close WAS sent at the binding the bottle had left (not prevented)")
                    # A30: a close was sent here; such an invalidation never makes a move the scene's
                    inv_closed["closed"] = True
                    rec["result"] = "moved"
                    return rec
            rec["result"] = "missed"
            return rec
        rec["z_grip_measured"] = round(z_meas, 4)
        STATE["holding_bottle"] = {"origin": rounded((bx, by)), "z_meas": round(z_meas, 4), "yaw": yaw}
        # A22: a bottle is held during this skill (a long move seen at the next observation can be the robot's)
        STATE["held_obs"].append(STATE["observations"])
        # E1: 0.14 as in the records unless a standing thing near the path, a named thing or a raised place needs
        # more (carry_plan)
        zc = z_meas + max(BOTTLE_CARRY_LIFT, float(lift))
        rec["carry_z"] = round(zc, 4)
        # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): the vertical lift is what it was (it
        # starts in contact with the surface). The carry at the carry height is one move on a path the checking planner
        # validated with the bottle in the hand (it replaces the three straight legs and the carry-fix)
        held = {"below": z_meas - float(item_of(STATE, "carry_bottom", 0.0)), "above": float(grip_dz)}
        rec["held"] = rounded((held["below"], held["above"]))
        STATE["held_geometry"] = held
        px = place[0]
        py = place[1]
        lost_at = None
        carry_state = None
        recheck = None
        for leg in ("bottle-lift2", "bottle-carry"):
            if leg == "bottle-lift2":
                ok, now = move(leg, (bx, by, zc), gq, tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
            else:
                carry_state, now = carry_checked(leg, (px, py, zc), gq, held)
                rec["carry_state"] = carry_state
            if now["g"] <= HOLD_MIN:
                lost_at = leg
                rec["lost_reading"] = round(now["g"], 3)
                break
            if FLAGS["ended"]:
                rec["result"] = "episode ended"
                return rec
            if leg == "bottle-lift2":
                # A27 (session 0016): what stands on the table before the carry passes anything (a sighting for the
                # attribution of changes; no control step; the held bottle is at the hand and not kept)
                seen_start = look_bottles("carry-start")
                # session 0018 (A38): the place chosen at the search is judged again on this look and a fresh frame; newer
                # evidence against it ends the carry before it starts (no control step between the look and this verdict)
                recheck = place_recheck(bx, by, px, py, float(item_of(STATE, "carry_bottom", 0.0)) + float(sdz), seen_start)
                rec["place_recheck"] = {"verdict": recheck["verdict"], "why": recheck["why"], "cells": recheck["cells"], "step": recheck["step"]}
                if recheck["verdict"] == "invalid":
                    break
        if lost_at is None and recheck is not None and recheck["verdict"] == "invalid" and not FLAGS["ended"]:
            rec["place_invalidated"] = ("the place " + str(rounded((px, py))) + " judged free at the search is contradicted now (step "
                                        + str(recheck["step"]) + "): " + "; ".join(recheck["why"])[:300])
            rec["stop"] = "place_invalidated: " + rec["place_invalidated"]
            note("place_invalidated: " + rec["place_invalidated"] + "; the bottle is put back where it was taken")
            put_back(bx, by, z_meas, zc, gq, rec)
            return rec
        if lost_at is not None:
            rec["result"] = "lost"
            rec["lost_at"] = lost_at
            STATE["holding_bottle"] = None
            note("the bottle left the gripper during " + lost_at)
            gripper_cmd("bottle-open-after-loss", "open")
            now = read_state()
            move("bottle-up-after-loss", (now["p"][0], now["p"][1], max(now["p"][2], 0.28)), gq, tries=1, max_steps=120)
            return rec
        now = read_state()
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        if carry_state != "reached" or horizontal(now["p"], (px, py)) > 0.03:
            # ENGINEERING E4: no checked path to above the place (or the hand is not there): the bottle goes back
            rec["stop"] = "not above the place (the carry was " + str(carry_state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): " + str(rounded(now["p"]))
            rec["motion"] = {"move": "bottle-carry", "state": carry_state, "kind": item_of(STATE["last_move"], "kind")}
            put_back(bx, by, z_meas, zc, gq, rec)
            return rec
        if raised:
            set_down_raised(px, py, z_meas, sdz, zc, gq, rec, bx, by)
        else:
            # session 0020 (A50): at_place lets an unanswered checked way down be followed by place_descend; a loss or the end of the
            # episode is not followed by a put-back
            down = set_down_level(px, py, z_meas, gq, rec, None, True)
            if down not in ("released", "lost", "ended"):
                # session 0023 (A66): over the place, the way down was refused or its frame showed the place occupied (drawer 0256/0276/0285/0286:
                # "occupied 20/16 seen, tops 0.04 m at 0.047-0.054 m"), or it got no answer: evidence against this place, not against the carry
                # made. The bottle stays in the hand over the place (no way back to the origin, which was unanswered in all six runs and undoes
                # the carry); the planner's place_held_bottle (A65) sets it down at another place of the pool
                rec["result"] = "held"
                rec["held_over_place"] = True
                rec["stop"] = (str(item_of(rec, "stop", "")) + "; the bottle stays in the hand over the place (set-down " + str(down)
                               + "): place_held_bottle may set it down at another place")
                STATE["held_failed_places"] = (item_of(STATE, "held_failed_places", []) + [[round(px, 4), round(py, 4)]])[-8:]
        return rec
    return rec


def no_checked_path(info, rec, what):
    # ENGINEERING E3 (operator, framework 0.19.0; not written by an actor): an approach that ended because the checking
    # planner had no path, or gave no answer: the skill ends with nothing taken. True when that is what happened
    motion = item_of(info, "motion")
    if motion is None:
        return False
    info["stop"] = ("no checked path to " + what + " (" + str(item_of(motion, "state")) + ", " + str(item_of(motion, "kind"))
                    + "): no control step of that move was sent")
    rec["motion"] = motion
    if item_of(motion, "state") == "refused":
        rec["result"] = "refused"
    else:
        rec["result"] = "no_answer"
    rec["stop"] = info["stop"]
    return True


def relocate_validate(facts, binding):
    # ENGINEERING E5 (operator, framework 0.19.0; not written by an actor). The validation of the shared skill
    # (skill_guide.md, section 14.2): the motions of this step that go through free space, asked of the planner that
    # checks collisions before anything is executed. Three requests: the approach to the pre-grasp from where the arm
    # is; the carry at the carry height from the configuration the lift would end in, with the bottle in the hand and
    # its standing points taken to be absent; the descent to the height from which the set-down starts, from where
    # that carry ends. Nothing moves. refused: one of them has no path; unknown: none refused and one without an answer
    x = par(binding, "x")
    y = par(binding, "y")
    top = par(binding, "top")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    yaw = par(binding, "yaw", 90.0)
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    sdz = float(par(binding, "surface_dz", 0.0))
    grip_dz = float(par(binding, "grip_dz", BOTTLE_GRIP_BELOW_TOP))
    bottom = float(par(binding, "bottom", 0.0))
    if x is None or px is None or top is None:
        return {"status": "unknown", "evidence": "binding incomplete", "motions": []}
    x = float(x)
    y = float(y)
    top = float(top)
    px = float(px)
    py = float(py)
    q = yawed_down(float(yaw))
    z_grip = top - grip_dz
    zc = z_grip + max(BOTTLE_CARRY_LIFT, float(lift))
    held = {"below": z_grip - bottom, "above": grip_dz}
    standing = [{"shape": "cylinder", "bottom": [x, y, bottom + 0.002], "top": [x, y, top + 0.005], "radius": BOTTLE_R + 0.005}]
    motions = []
    plan = checked_plan("validate-approach", (x, y, top + 0.08), q, None, None, None, False)
    leg = plan_brief(plan)
    leg["leg"] = "approach"
    motions.append(leg)
    start = ik_joints((x, y, zc), q, fget(facts, "joints"))
    if start is None:
        motions.append({"leg": "carry", "status": "unknown", "kind": "no_configuration_for_the_lift", "waypoints": None})
    else:
        plan = checked_plan("validate-carry", (px, py, zc), q, held_things((x, y, zc), held), standing, start, True)
        leg = plan_brief(plan)
        leg["leg"] = "carry"
        motions.append(leg)
        if plan["status"] == "validated":
            path = plan["plan"].trajectory.joint_positions
            end = [float(v) for v in path[len(path) - 1]]
            z_high = z_grip + 0.03
            if sdz > SAME_LEVEL_TOL:
                z_high = z_grip + sdz + PLACE_ABOVE
            plan = checked_plan("validate-descent", (px, py, z_high), q, held_things((px, py, zc), held), standing, end, True)
            leg = plan_brief(plan)
            leg["leg"] = "descent"
            motions.append(leg)
    verdict = "validated"
    parts = []
    for leg in motions:
        parts.append(leg["leg"] + " " + str(leg["status"]) + ("" if leg["status"] == "validated" else " (" + str(leg["kind"]) + ")"))
        if leg["status"] == "refused":
            verdict = "refused"
        elif leg["status"] != "validated" and verdict != "refused":
            verdict = "unknown"
    if len(motions) < 3 and verdict == "validated":
        verdict = "unknown"
    # session 0020 (A50): what this validation said of the descent at the place (read by place_descend; sends nothing)
    descent = "not asked"
    for leg in motions:
        if leg["leg"] == "descent":
            descent = str(leg["status"])
    kept = item_of(STATE, "validated_places", [])
    kept.append({"origin": rounded((x, y)), "place": rounded((px, py)), "descent": descent, "step": steps_used()})
    STATE["validated_places"] = kept[-8:]
    return {"status": verdict, "evidence": "; ".join(parts) + "; carry height " + str(round(zc, 4)) + ", place " + str(rounded((px, py))), "motions": motions}


def set_down_level(px, py, z_meas, gq, rec, retrace=None, at_place=False):
    # A1: the set-down of the drawer records on the surface the bottle stood on: 4 mm below the grasp height, once
    # more at -6 mm when 1 cm short; open; rise to max(grasp + 0.17, 0.28) (release_dz 0.0016-0.0025 in 15+ runs)
    # ENGINEERING E4/E6 (operator, framework 0.19.0; not written by an actor): the way down to 3 cm above the grasp height
    # is a checked path with the bottle in the hand; the last centimetres are what they were. The hand opens only when a
    # descent was executed and came down to within RELEASE_MAX_ABOVE of the height the bottle was grasped at: a move that
    # was refused, or that stopped higher, is no evidence that the bottle stands on its surface. Returns "released",
    # or why not ("no_path", "not_down", "ended") with the bottle still in the hand
    # Session 0019 (A46, execution): retrace = the reason text when the way down is the lift's own vertical segment over the origin, sent
    # as the lift was (one straight move, no further try after a cancel); only retrace_down passes it
    if retrace is None:
        state, now = carry_checked("bottle-place-high", (px, py, z_meas + 0.03), gq, item_of(STATE, "held_geometry"), 0.010, 6.0)
        rec["place_high_state"] = state
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return "ended"
        if state != "reached":
            rec["stop"] = "no checked path down to the set-down at " + str(rounded((px, py))) + " (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the hand did not open"
            rec["motion"] = {"move": "bottle-place-high", "state": state, "kind": item_of(STATE["last_move"], "kind")}
            if not at_place or state != "unknown":
                return "no_path"
            # session 0020 (A50): unanswered (not refused, not cancelled) at the place: the straight way down when the evidence allows it
            down = place_descend(px, py, z_meas + 0.03, float(item_of(STATE, "carry_bottom", 0.0)), gq, rec)
            if down != "reached":
                return down
            now = read_state()
    else:
        ok, now = move("bottle-retrace-down", (px, py, z_meas + 0.03), gq, tries=2, max_steps=200, pos_tol=0.010, ang_tol=6.0, stop_on_cancel=True)
        rec["retrace"] = {"why": str(retrace)[:200], "reached": ok, "at": rounded(now["p"]), "sent": item_of(STATE["last_move"], "sent"),
                          "cancelled": item_of(report["moves"][-1], "stopped_by_cancel") if len(report["moves"]) > 0 else None}
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return "ended"
        if now["g"] <= HOLD_MIN:
            rec["result"] = "lost"
            rec["lost_at"] = "bottle-retrace-down"
            STATE["holding_bottle"] = None
            gripper_cmd("bottle-open-after-loss", "open")
            return "lost"
        if not ok:
            rec["stop"] = ("the retrace of the lift ended " + str(round(now["p"][2] - (z_meas + 0.03), 4)) + " m from its target (sent "
                           + str(item_of(STATE["last_move"], "sent")) + " steps, cancel " + str(rec["retrace"]["cancelled"]) + "): not a contact taken for a set-down; the hand did not open")
            return "not_down"
    rec["place_target_dz"] = BOTTLE_PLACE_DZ
    ok, now = move("bottle-place", (px, py, z_meas + BOTTLE_PLACE_DZ), gq, tries=1, max_steps=80, pos_tol=0.008, tolerance=0.003)
    if now["p"][2] - z_meas > BOTTLE_PLACE_RETRY_ABOVE and not FLAGS["ended"]:
        rec["place2_target_dz"] = BOTTLE_PLACE2_DZ
        ok, now = move("bottle-place-2", (px, py, z_meas + BOTTLE_PLACE2_DZ), gq, tries=1, max_steps=60, pos_tol=0.006, tolerance=0.002)
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return "ended"
    if now["p"][2] - z_meas > RELEASE_MAX_ABOVE:
        rec["stop"] = ("the hand is " + str(round(now["p"][2] - z_meas, 4)) + " m above the height the bottle was grasped at (last move: sent "
                       + str(item_of(STATE["last_move"], "sent")) + " steps, refused " + str(item_of(STATE["last_move"], "refused")) + "): the hand did not open")
        return "not_down"
    release_and_clear(px, py, z_meas, now, gq, rec, max(z_meas + 0.17, 0.28), 4.0)
    return "released"


def set_down_raised(px, py, z_meas, sdz, zc, gq, rec, bx, by):
    # A1: the set-down of the bottle task's records on a raised surface (0003-0008: blocked 0.0129-0.0136 m short at
    # place-down-0, the bottle stood): from PLACE_ABOVE over the expected contact (grasp height + sdz) step down from
    # PLACE_PRESS below it by PLACE_STEP until the hand stops more than PLACE_BLOCKED short; ease off 1 mm above
    # where it stopped; open; rise RISE_ABOVE (at least to the carry height). No contact down to 6 cm below the
    # expected one: the bottle is put back at its origin
    z_contact = z_meas + float(sdz)
    rec["z_contact_expected"] = round(z_contact, 4)
    # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): the way down to PLACE_ABOVE over the expected
    # contact is a checked path with the bottle in the hand
    state, now = carry_checked("bottle-place-high", (px, py, z_contact + PLACE_ABOVE), gq, item_of(STATE, "held_geometry"), 0.010, 6.0,
                               float(item_of(STATE, "carry_bottom", 0.0)) + float(sdz))
    rec["place_high_state"] = state
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
    if state != "reached":
        rec["stop"] = "no checked path down to the set-down at " + str(rounded((px, py))) + " (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the hand did not open"
        rec["motion"] = {"move": "bottle-place-high", "state": state, "kind": item_of(STATE["last_move"], "kind")}
        down = "no_path"
        if state == "unknown":
            # session 0020 (A50): unanswered at the place (bottle 0207 step 650): the straight way down when the evidence allows it
            down = place_descend(px, py, z_contact + PLACE_ABOVE, float(item_of(STATE, "carry_bottom", 0.0)) + float(sdz), gq, rec)
        if down in ("ended", "lost"):
            return
        if down != "reached":
            put_back(bx, by, z_meas, zc, gq, rec)
            return
        now = read_state()
    if now["g"] <= HOLD_MIN:
        rec["result"] = "lost"
        rec["lost_at"] = "bottle-place-high"
        STATE["holding_bottle"] = None
        gripper_cmd("bottle-open-after-loss", "open")
        return
    blocked = False
    refused_down = None
    target = z_contact
    for k in range(PLACE_STEPS):
        target = z_contact - PLACE_PRESS - PLACE_STEP * k
        steps = 50
        if k == 0:
            steps = 80
        ok, now = move("bottle-place-down-" + str(k), (px, py, target), gq, tries=2, max_steps=steps, pos_tol=0.004, ang_tol=8.0, tolerance=0.003)
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return
        # ENGINEERING E6 (operator, framework 0.19.0; not written by an actor): a downward move that was refused before
        # any control step is not a contact. The hand stopping short counts as contact only for a move that was sent
        if item_of(STATE["last_move"], "sent", 0) <= 0:
            refused_down = "bottle-place-down-" + str(k) + " sent no control step (refused " + str(item_of(STATE["last_move"], "refused")) + ": " + str(item_of(STATE["last_move"], "status")) + ")"
            break
        if now["p"][2] - target > PLACE_BLOCKED:
            blocked = True
            break
    rec["blocked"] = blocked
    if refused_down is not None:
        rec["stop"] = "a downward move was not executed (" + refused_down + "): not a contact, the hand did not open"
        put_back(bx, by, z_meas, zc, gq, rec)
        return
    rec["short_of_target"] = round(now["p"][2] - target, 4)
    rec["above_expected_contact"] = round(now["p"][2] - z_contact, 4)
    if not blocked:
        rec["stop"] = "no contact down to hand z " + str(round(target, 4))
        put_back(bx, by, z_meas, zc, gq, rec)
        return
    ok, now = move("bottle-place-ease", (px, py, now["p"][2] + 0.001), gq, tries=1, max_steps=15, pos_tol=0.004, ang_tol=8.0, tolerance=0.003)
    release_and_clear(px, py, z_meas, now, gq, rec, max(zc, now["p"][2] + RISE_ABOVE), 6.0)


def release_and_clear(px, py, z_meas, now, gq, rec, rise_z, ang_tol):
    # open (once more when the reading stays below OPEN_MIN, as the bottle task did), then rise clear
    rec["place_at"] = rounded(now["p"])
    rec["place_dz"] = round(now["p"][2] - z_meas, 4)
    rec["reading_before_release"] = round(now["g"], 3)
    held_to_place = now["g"] > HOLD_MIN
    now = gripper_cmd("bottle-release", "open")
    if now["g"] < OPEN_MIN and not FLAGS["ended"]:
        now = gripper_cmd("bottle-release-2", "open")
    rec["release_reading"] = round(now["g"], 3)
    rec["release_dz"] = round(now["p"][2] - z_meas, 4)
    STATE["holding_bottle"] = None
    move("bottle-clear", (px, py, rise_z), gq, tries=2, max_steps=150, pos_tol=0.015, ang_tol=ang_tol)
    rec["result"] = "placed"
    rec["proprio_ok"] = held_to_place and now["g"] >= OPEN_MIN
    print("bottle relocation " + str(rec))


def put_back(bx, by, z_meas, zc, gq, rec):
    # (session 0013, never run) the bottle could not be set down at the place: back at the carry height over its
    # origin and down with the table rule, on the surface it stood on
    # ENGINEERING E4/E6 (operator, framework 0.19.0; not written by an actor): the way back is a checked path with the
    # bottle in the hand. When there is none, or the set-down at the origin has no evidence either, the bottle stays in
    # the hand: result "held", and nothing is opened
    now = read_state()
    if now["p"][2] < zc - 0.01 and not FLAGS["ended"]:
        move("bottle-back-up", (now["p"][0], now["p"][1], zc), gq, tries=2, max_steps=150, pos_tol=0.015, ang_tol=6.0)
        now = read_state()
    if horizontal(now["p"], (bx, by)) > 0.02 and not FLAGS["ended"]:
        state, now = carry_checked("bottle-back", (bx, by, zc), gq, item_of(STATE, "held_geometry"))
        if state != "reached" and not FLAGS["ended"]:
            rec["result"] = "held"
            rec["stop"] = str(item_of(rec, "stop", "")) + "; no checked path back to the origin (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the bottle stays in the hand"
            return
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
    back_stop = item_of(rec, "stop")
    down = set_down_level(bx, by, z_meas, gq, rec)
    if down == "no_path" and not FLAGS["ended"]:
        # session 0019 (A46): no validated way down over the origin: the lift's own segment, when the hand is over the origin and a fresh
        # frame shows nothing standing in the footprint below the held bottle
        down = retrace_down(bx, by, z_meas, gq, rec)
    if down != "released":
        if rec["result"] not in ("episode ended", "lost"):
            rec["result"] = "held"
            rec["stop"] = str(back_stop) + "; at the origin: " + str(item_of(rec, "stop")) + ": the bottle stays in the hand"
        return
    if back_stop is not None:
        rec["stop"] = back_stop
    if rec["result"] == "placed":
        rec["result"] = "put back"


# ---- session 0019 (A46, execution): the put-back when the checking planner gave no validated way down over the origin. Drawer 0150/0151/
# 0156 step 485 (refused plan_failed) and 0157/0158 step 483, bottle 0159 step 466 (no answer, timeout): the bottle stayed in the hand
# (result held); 0159 ended there, the drawer runs went on to grasp the handle with it. The segment down over the origin is the one the
# lift went up (`bottle-lift2`, itself an unchecked move); it is sent only when the hand is over the origin and a fresh frame shows no
# standing thing in the footprint below the held bottle. The release rule of set_down_level is unchanged
RETRACE_XY = 0.02
RETRACE_BELOW_HELD = 0.02


FOOT_TOPS_MAX = 4


def footprint_brief(check):
    # session 0022 (A61): a footprint verdict in a few words, numbers first: "occupied 5/16 seen, tops [[h, d], ...], crop top z"
    return (str(item_of(check, "verdict")) + " " + str(item_of(check, "occupied")) + "/" + str(item_of(check, "seen")) + " seen, tops "
            + str(item_of(check, "tops")) + ", crop top " + str(item_of(check, "crop_top")) + ("" if item_of(check, "why") is None else ", " + str(check["why"])[:60]))


def footprint_check(x, y, surface, hand_z, inner_min=1, outer_r=FOOT_R):
    # session 0020 (A53; was origin_free, session 0019): the footprint of a spot below the held bottle on a fresh agentview frame, cropped
    # RETRACE_BELOW_HELD below the held bottle's bottom (the cells keep their highest point). occupied: RECHECK_OCC_MIN or more cells
    # within outer_r stand RECHECK_Z_LO or more above `surface`; free: fewer occupied and at least inner_min cells within FOOT_R seen;
    # unknown otherwise (unseen is never free). Sends no control step; not a perception call
    held = item_of(STATE, "held_geometry")
    surface = float(surface)
    below = 0.15
    if held is not None:
        below = float(item_of(held, "below", 0.15))
    hi_z = float(hand_z) - below - RETRACE_BELOW_HELD
    out = {"verdict": "unknown", "occupied": None, "seen": None, "surface": round(surface, 4), "crop_top": round(hi_z, 4), "step": steps_used(),
           "inner_min": inner_min, "outer_r": outer_r}
    if hi_z < surface + RECHECK_Z_LO + 0.01:
        out["why"] = "the held bottle is too low for a look below it"
        return out
    r = max(float(outer_r), FOOT_R) + 0.02
    try:
        cells, info = scene_cells((float(x) - r, float(y) - r, surface - 0.06), (float(x) + r, float(y) + r, hi_z), True)
    except Exception as error:
        out["why"] = "cells: " + str(error)[:120]
        return out
    seen = 0
    occ = 0
    tops = []
    for k in cells:
        d = horizontal(cell_centre(k), (x, y))
        if d <= FOOT_R:
            seen = seen + 1
        if d <= outer_r and cells[k] - surface >= RECHECK_Z_LO:
            occ = occ + 1
            tops.append([round(cells[k] - surface, 3), round(d, 3)])
    out["seen"] = seen
    out["occupied"] = occ
    # session 0022 (A61): the occupied cells' heights above the surface and distances from the centre, highest first (0245/0246: "occupied", no numbers)
    out["tops"] = sorted(tops, reverse=True)[:FOOT_TOPS_MAX]
    out["cells_total"] = len(cells)
    if occ >= RECHECK_OCC_MIN:
        out["verdict"] = "occupied"
    elif seen >= inner_min:
        out["verdict"] = "free"
    else:
        out["why"] = str(seen) + " cell(s) of the footprint seen, " + str(inner_min) + " needed (" + str(item_of(info, "error")) + ")"
    return out


def origin_free(bx, by, hand_z):
    # session 0019 (A46): the origin's footprint, the surface the bottle stood on, as before (one cell seen is enough there)
    return footprint_check(bx, by, float(item_of(STATE, "carry_bottom", 0.0)), hand_z, 1, FOOT_R)


# ---- session 0020 (A50, execution): the way down at the place when the checking planner gave no answer. Drawer 0203 step 668 and bottle
# 0207 step 650: the carry was validated and executed; the four requests that followed (place-high x2, back x2) were all `timeout`; the
# bottle stayed in the hand and the episode ended there. The validations at step 0 had validated this very descent from the carry's end
# (2.75 s / 1.45 s). The descent is one straight move down over the place, sent only after an unanswered (never a refused or cancelled)
# checked request, with the hand over the place, the search's validation of this place having validated its descent, and a fresh frame
# showing the place's footprint seen and free below the held bottle. The release rules of the set-downs are unchanged
PLACE_DESCENT_XY = 0.02
PLACE_SEEN_MIN = 3
PLACE_CHECK_R = 0.055


def validated_descent(px, py):
    # the last validation of this place (relocate_validate), or None
    found = None
    for v in item_of(STATE, "validated_places", []):
        try:
            if horizontal(v["place"], (px, py)) <= 0.01:
                found = v
        except Exception:
            continue
    return found


def place_descend(px, py, z_target, surface, gq, rec):
    # returns "reached" (the hand came down to z_target with the bottle), "no_path" (not sent, and why in rec["place_descent"]), "not_down"
    # (sent and ended short, or cancelled: never a contact taken for a set-down), "lost", "ended"
    out = {"sent": 0, "target": rounded((px, py, z_target))}
    rec["place_descent"] = out
    last = item_of(STATE, "last_move", {})
    # session 0021 (A56): the last resort only: the search AND the check of the straight way gave no answer; nothing refused, no cancel,
    # nothing sent (unchecked_allowed, strict)
    out["line"] = item_of(last, "line")
    allowed, why = unchecked_allowed(last, True)
    if not allowed:
        out["why_not"] = why
        return "no_path"
    now = read_state()
    d = horizontal(now["p"], (px, py))
    if d > PLACE_DESCENT_XY:
        out["why_not"] = "the hand is " + str(round(d, 4)) + " m from the vertical over the place"
        return "no_path"
    if now["p"][2] < z_target + 0.005:
        out["why_not"] = "the hand is not above the descent's target"
        return "no_path"
    v = validated_descent(px, py)
    out["validation"] = v
    if v is None or item_of(v, "descent") != "validated":
        out["why_not"] = "no validation of this place validated its descent (" + str(item_of(v, "descent")) + ")"
        return "no_path"
    check = footprint_check(px, py, surface, now["p"][2], PLACE_SEEN_MIN, PLACE_CHECK_R)
    out["check"] = check
    if check["verdict"] != "free":
        out["why_not"] = "footprint " + footprint_brief(check)
        note("place descent not sent: " + str(out)[:300])
        return "no_path"
    note("descent at the place on the validated segment: checked request unanswered (" + str(item_of(last, "kind")) + "), footprint free " + str(check["seen"]) + " seen")
    ok, now = move("bottle-place-descent", (px, py, z_target), gq, tries=2, max_steps=200, pos_tol=0.010, ang_tol=6.0, stop_on_cancel=True)
    out["sent"] = item_of(STATE["last_move"], "sent")
    out["reached"] = ok
    out["at"] = rounded(now["p"])
    out["cancelled"] = item_of(report["moves"][-1], "stopped_by_cancel") if len(report["moves"]) > 0 else None
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return "ended"
    if now["g"] <= HOLD_MIN:
        rec["result"] = "lost"
        rec["lost_at"] = "bottle-place-descent"
        STATE["holding_bottle"] = None
        gripper_cmd("bottle-open-after-loss", "open")
        return "lost"
    if out["cancelled"] is not None:
        # what follows a cancel is decided on a new look; the rest of the move is not sent again
        look_bottles("cancel-place-descent")
    if not ok:
        rec["stop"] = (str(item_of(rec, "stop", "")) + "; the descent at the place ended " + str(round(now["p"][2] - z_target, 4)) + " m from its target (cancel "
                       + str(out["cancelled"]) + "): not a contact taken for a set-down; the hand did not open")
        return "not_down"
    return "reached"


def retrace_down(bx, by, z_meas, gq, rec):
    # returns what set_down_level returns, or "no_path" when the retrace is not sent (the hand is not over the origin, or something
    # stands in the footprint now). An unknown footprint (no cell seen) does not stop it: the bottle stood there until the lift, and the
    # move itself stops short at a contact, which never opens the hand
    # session 0021 (A56): no retrace after a monitor cancel of the checked way down, a short end, a refused or line-deviating check of the
    # straight way, or a refusal naming a collision or the goal (unchecked_allowed); after an unanswered search and check, or a search that
    # found no path (drawer 0210, 0227: refused no_result / plan_failed, retrace footprint free, put back), as before
    allowed, why = unchecked_allowed(item_of(STATE, "last_move", {}), False)
    if not allowed:
        rec["retrace"] = {"sent": 0, "why_not": why}
        rec["stop"] = str(item_of(rec, "stop")) + "; no retrace: " + why
        return "no_path"
    rec["retrace_allowed"] = why[:200]
    now = read_state()
    d = horizontal(now["p"], (bx, by))
    if d > RETRACE_XY:
        rec["retrace"] = {"sent": 0, "why_not": "the hand is " + str(round(d, 4)) + " m from the vertical over the origin"}
        return "no_path"
    check = origin_free(bx, by, now["p"][2])
    rec["retrace_check"] = check
    if check["verdict"] == "occupied":
        rec["retrace"] = {"sent": 0, "why_not": "the origin's footprint " + footprint_brief(check)}
        rec["stop"] = str(item_of(rec, "stop")) + "; no retrace: the origin's footprint is occupied now"
        note("retrace not sent: " + str(check))
        return "no_path"
    why = "no validated way down over the origin (" + str(item_of(item_of(rec, "motion", {}), "state")) + ", " + str(item_of(item_of(rec, "motion", {}), "kind")) + "); footprint " + str(check["verdict"])
    note("put back by retracing the lift: " + why)
    return set_down_level(bx, by, z_meas, gq, rec, why)


def rec_invalidation(rec):
    # (session 0015) the invalidation recorded in one of the record's tries, or None
    for t in item_of(rec, "tries", []):
        inv = item_of(t, "invalidation")
        if inv is not None:
            return inv
    return None


def invalidation_short(inv):
    if inv is None:
        return None
    where = " not there, seen at " + str(item_of(inv, "seen"))
    if item_of(inv, "kind") == "unverified":
        where = " not confirmed there by either camera (insufficient evidence)"
    return ("step " + str(item_of(inv, "step")) + ", by " + str(item_of(inv, "by")) + ": bound bottle " + str(item_of(inv, "binding"))
            + where + "; " + str(item_of(inv, "skill")))


def reloc_text(rec):
    # session 0015: `invalidated` (the invalidation of the grasp's condition, A23) comes first
    keys = ("result", "monitor_cancel", "invalidated", "stop", "place_recheck", "motion", "carry_state", "place_high_state", "tries", "carry_z", "surface_dz",
            "z_contact_expected", "blocked", "short_of_target", "place_at", "release_dz", "release_reading", "lost_at", "home")
    parts = []
    for key in keys:
        if key in rec:
            parts.append(key + "=" + str(rec[key]))
    return "; ".join(parts)[:900]


def return_to_start(things=None):
    # the records' return (drawer 0009-0044): via HOME_VIA with the grasp orientation, above the start at 0.28, the
    # start pose, the start joints. A3 (session 0013): raised over a named thing near the way (none in the drawer)
    start = STATE["start"]
    if start is None:
        return
    if things is None:
        things = []
    # session 0018 (A40, execution): free-space motion on a checked path to the start pose first. K runs: every return had an unchecked
    # move that ended failed after 142-152 steps (drawer 0122 step 1053, 0124 1203, 0127 435, 0128 850) and 0128's second return ended
    # 0.1215 m from the start (ee contradicted, the placing step judged failed). A cancel discards the rest (nothing is resent); only a
    # refusal or no answer (nothing was sent) falls back to the records' return, and the record says so
    STATE["last_home"] = None
    if not FLAGS["ended"]:
        state, now = free_move("home-checked", tuple(start["p"]), tuple(start["q"]), None, False, 0.012, 5.0)
        STATE["last_home"] = {"checked": state, "at": rounded(now["p"]), "err": round(distance(now["p"], start["p"]), 4)}
        if state == "reached":
            home_joints(start, now)
            return
        if state in ("cancelled", "ended", "short"):
            note("home-checked " + state + ": the rest of the return is not sent")
            return
        note("home: unchecked fallback (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the records' return")
        STATE["last_home"]["fallback"] = True
    now = read_state()
    via = HOME_VIA
    cz = clear_height(things, (now["p"][0], now["p"][1]), (via[0], via[1]))
    if cz > now["p"][2] + 0.005 and not FLAGS["ended"]:
        move("home-clear-up", (now["p"][0], now["p"][1], cz), tuple(now["q"]), tries=2, max_steps=150, pos_tol=0.015, ang_tol=8.0)
    move("home-via", (via[0], via[1], max(via[2], cz)), GRASP_Q["q"], tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
    cz2 = clear_height(things, (via[0], via[1]), (start["p"][0], start["p"][1]))
    move("home-high", (start["p"][0], start["p"][1], max(0.28, cz2)), tuple(start["q"]), tries=3, max_steps=250, pos_tol=0.012, ang_tol=5.0)
    move("home", tuple(start["p"]), tuple(start["q"]), tries=2, max_steps=150, pos_tol=0.008, ang_tol=4.0)
    if start["j_raw"] is None or FLAGS["ended"]:
        return
    info = {"label": "home-joints"}
    try:
        result = move_to_joints(start["j_raw"], tolerance=0.01, max_steps=150)
        info["result"] = summarize(result)
    except Exception as error:
        info["error"] = str(error)
        note("move_to_joints failed: " + str(error))
    now = read_state()
    info["at"] = rounded(now["p"])
    report["moves"].append(info)
    print("home-joints " + str(info))


# session 0018 (A40): after a checked return the start joints are servoed to only when no joint is more than HOME_JOINT_MAX away (the
# hand is then already at the start pose; a larger turn of the arm would be unchecked motion)
HOME_JOINT_MAX = 0.25


def home_joints(start, now):
    if start.get("j_raw") is None or start.get("j") is None or now.get("j") is None or FLAGS["ended"]:
        return
    worst = 0.0
    for i in range(7):
        worst = max(worst, abs(float(now["j"][i]) - float(start["j"][i])))
    info = {"label": "home-joints", "after": "checked return", "max_joint_diff": round(worst, 4)}
    if worst > HOME_JOINT_MAX:
        info["skipped"] = "a joint is " + str(round(worst, 3)) + " rad from the start (> " + str(HOME_JOINT_MAX) + ")"
        report["moves"].append(info)
        print("home-joints " + str(info))
        return
    if worst <= 0.01:
        return
    try:
        info["result"] = summarize(move_to_joints(start["j_raw"], tolerance=0.01, max_steps=60))
    except Exception as error:
        info["error"] = str(error)[:120]
    info["at"] = rounded(read_state()["p"])
    report["moves"].append(info)
    print("home-joints " + str(info))


def relocate_execute(facts, binding):
    # the shared skill's execution (session 0013): relocate_bottle, then return_to_start. Returns done when the
    # bottle was set down at the place and released, also when the episode ended after the release (a declaration
    # of the bottle task's monitor during the rise: 0003-0008); failed otherwise, with the record's text. A14 (session
    # 0014): `cancelled` with reason MOVED_REASON when a monitor cancel during the approach was followed by a look that
    # saw the bound bottle elsewhere (after the return); any other monitor cancel is judged inside (A4)
    report["outcome"]["phase"] = "relocate_bottle"
    x = par(binding, "x")
    y = par(binding, "y")
    top = par(binding, "top")
    place = (par(binding, "place_x"), par(binding, "place_y"))
    yaw = par(binding, "yaw", 90.0)
    lift = par(binding, "lift", BOTTLE_CARRY_LIFT)
    sdz = par(binding, "surface_dz", 0.0)
    grip_dz = par(binding, "grip_dz", BOTTLE_GRIP_BELOW_TOP)
    STATE["last_reloc"] = {"result": "not started", "target": None, "place": None, "obs": STATE["observations"]}
    if x is None or place[0] is None or top is None:
        return {"status": "failed", "evidence": "binding incomplete"}
    left = steps_left()
    if left < RELOCATE_MIN_STEPS:
        return {"status": "failed", "evidence": "not started: only " + str(left) + " control steps left, " + str(RELOCATE_MIN_STEPS) + " needed"}
    if bottle_in_hand_now(read_state()):
        # session 0019 (A47): the first action of the skill opens the gripper; a held bottle would be dropped. Nothing is sent
        return {"status": "failed", "evidence": "bottle_in_hand: a bottle taken earlier is still in the hand (reading " + str(round(read_state()["g"], 3)) + "); no control step was sent"}
    things = carry_things(facts)
    # A28 (session 0016): the other bottles known when the skill starts (the task's `bottles` but the bound one); a look
    # calls the bound bottle moved only for a standing thing at a spot none of them stands at
    known = []
    for b in fget(facts, "bottles", []):
        bxy = xy_of(b)
        if bxy is not None and horizontal(bxy, (x, y)) >= MOVED_TOL:
            known.append([round(bxy[0], 4), round(bxy[1], 4)])
    STATE["look_known"] = known
    STATE["relocations"].append({"origin": [x, y], "place": [place[0], place[1]], "obs": STATE["observations"]})
    # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): where the bound bottle's bottom stands, for
    # the geometry of the bottle in the hand
    STATE["carry_bottom"] = float(par(binding, "bottom", 0.0))
    STATE["held_geometry"] = None
    rec = relocate_bottle(float(x), float(y), float(top), (float(place[0]), float(place[1])), float(yaw), float(lift), float(sdz), float(grip_dz), things)
    # session 0017 (A33): the selected candidate's class and measures go with its execution record (the account reads them)
    rec["place_class"] = par(binding, "place_class")
    rec["place_measures"] = {"gap_cell": par(binding, "gap_cell"), "gap_bottle": par(binding, "gap_bottle"), "inset": par(binding, "inset"),
                             "support": par(binding, "support"), "carry": par(binding, "carry")}
    if rec["result"] in ("moved", "unverified", "refused", "no_answer"):
        # the robot did not take it: this relocation explains no change of the scene (compute_changes)
        # (ENGINEERING E7: also when the checking planner had no path to the pre-grasp, or gave no answer)
        STATE["relocations"] = STATE["relocations"][:-1]
    elif len(STATE["relocations"]) > 0:
        # session 0020 (A51): how it ended, for relocation_facts (`placed` counts only places a bottle was set down at)
        STATE["relocations"][-1]["result"] = rec["result"]
    # A21 (session 0015): how this execution ended, for relocate_completion (a bottle the scene put at the place is not
    # this skill's effect: drawer 0053 step 601)
    STATE["last_reloc"] = {"result": rec["result"], "target": rounded((x, y)), "place": rounded(place), "obs": STATE["observations"]}
    inv = rec_invalidation(rec)
    if inv is not None:
        rec["invalidated"] = invalidation_short(inv)
    text = reloc_text(rec)
    if FLAGS["ended"]:
        if rec["result"] == "placed":
            STATE["placed"] = rounded(place)
            return {"status": "done", "evidence": "placed and released; the episode ended before the return; " + text}
        return {"status": "failed", "evidence": "the episode ended during the relocation; " + text}
    report["outcome"]["phase"] = "return-to-start"
    if rec["result"] != "held":
        # ENGINEERING E7: with the bottle still in the hand the arm stays where it is
        return_to_start(things)
        # session 0018 (A40): how the return went (checked, or the records' return after a refusal / no answer)
        rec["home"] = item_of(STATE, "last_home")
        text = text + "; home=" + str(rec["home"])
    if rec["result"] == "placed":
        STATE["placed"] = rounded(place)
        if FLAGS["ended"]:
            return {"status": "done", "evidence": "placed and released; the episode ended during the return; " + text}
        return {"status": "done", "evidence": text}
    if FLAGS["ended"]:
        return {"status": "failed", "evidence": "the episode ended during the return to the start; " + text}
    if rec["result"] == "moved" and item_of(rec, "monitor_cancel") is not None:
        return {"status": "cancelled", "reason": MOVED_REASON,
                "evidence": "the monitor cancelled the approach (" + str(rec["monitor_cancel"]) + "); the look saw the bound bottle elsewhere; arm returned; " + text}
    if rec["result"] == "moved":
        # A17 (session 0015): the program's own look found the grasp's condition invalid (no monitor cancel)
        return {"status": "failed", "evidence": GRASP_INVALID + ": the bound bottle left its binding; arm returned; " + text}
    if rec["result"] == "unverified":
        # A25 (session 0016): neither camera confirmed the grasp's condition; the close was withheld (not a move, not a grasp)
        return {"status": "failed", "evidence": GRASP_UNVERIFIED + ": no evidence that the bound bottle stood at the binding when the close was due; close withheld; arm returned; " + text}
    # ENGINEERING E7 (operator, framework 0.19.0; not written by an actor): the endings of the checked moves, told as what
    # they are. None of them is a contact and none of them released anything
    if rec["result"] == "refused":
        return {"status": "failed", "evidence": "motion_refused: the checking planner has no path for a move of this step; nothing was taken; arm returned; " + text}
    if rec["result"] == "no_answer":
        return {"status": "failed", "evidence": "motion_unknown: the checking planner gave no answer for a move of this step (not a refusal); nothing was taken; arm returned; " + text}
    if rec["result"] == "held":
        if item_of(rec, "held_over_place", False):
            # session 0023 (A66): left in the hand over the place for place_held_bottle (no way back to the origin was asked)
            return {"status": "failed", "evidence": "bottle_held: the bottle could not be set down at the place (refused, occupied or unanswered); it is still in the hand over the place, for place_held_bottle; " + text}
        return {"status": "failed", "evidence": "bottle_held: the bottle could neither be set down at the place nor put back with the evidence a release needs; it is still in the hand; " + text}
    if item_of(rec, "place_invalidated") is not None:
        # session 0018 (A38): the place's condition was contradicted by newer evidence before the carry; the bottle went back
        return {"status": "failed", "evidence": "place_invalidated: " + str(rec["place_invalidated"]) + "; relocation " + str(rec["result"]) + "; arm returned; " + text}
    return {"status": "failed", "evidence": "relocation " + str(rec["result"]) + "; " + text}


def relocate_completion(before, after, binding):
    # the bound bottle: a standing bottle-like thing at the place (on a raised surface also with its bottom at the
    # surface's height, when the task's `bottles` give a bottom), nothing bottle-like left at its origin
    bottles = fget(after, "bottles")
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    x = par(binding, "x")
    y = par(binding, "y")
    sdz = float(par(binding, "surface_dz", 0.0))
    want = float(par(binding, "bottom", 0.0)) + sdz
    if bottles is None or px is None or x is None:
        return status("unknown", "no bottle segmentation after the relocation")
    # A21 (session 0015): only a set-down of this execution is the skill's completion. Drawer 0053 step 601: the scene put
    # the bottle 0.04 m from the place while the skill never held it (result moved) and the old check said holds
    last = STATE.get("last_reloc")
    if last is not None and item_of(last, "result") != "placed":
        return status("fails", "the skill did not set the bottle down in this execution (result " + str(item_of(last, "result"))
                      + "); what stands at the place or is gone from the origin is not its effect")
    at_place = None
    for b in bottles:
        if not item_of(b, "standing", False):
            continue
        d = horizontal((b["x"], b["y"]), (px, py))
        if d > PLACE_TOL:
            continue
        if sdz > SAME_LEVEL_TOL and item_of(b, "bottom") is not None:
            if float(b["bottom"]) < want - PLACE_CHECK_BELOW or float(b["bottom"]) > want + PLACE_CHECK_ABOVE:
                continue
        if at_place is None or d < at_place:
            at_place = d
    left = near_any((x, y), bottles, MOVED_TOL)
    level = ""
    if sdz > SAME_LEVEL_TOL:
        level = " with its bottom within -" + str(PLACE_CHECK_BELOW) + "/+" + str(PLACE_CHECK_ABOVE) + " of " + str(round(want, 4))
    if at_place is not None and not left:
        return status("holds", "standing " + str(round(at_place, 4)) + " m from the place" + level + "; nothing bottle-like left at " + str([x, y]))
    return status("fails", "standing at the place" + level + ": " + str(at_place is not None) + "; still something bottle-like at the origin " + str([x, y]) + ": " + str(left))


def relocate_deviation(before, after, binding):
    # S1: the changes the observation after the skill attributes to the robot, its own relocation excepted
    # (compute_changes explains the bound bottle's origin and place by the relocation started in between)
    return robot_changes(after)


# ---- session 0023 (A65, model): the shared skill place_held_bottle. Drawer 0256/0257/0276/0278/0285/0286: relocate_bottle ended `held` (the
# bottle in the hand over the place, 680-792 steps) and the model offered nothing ("a bottle is still in the hand: no relocation is offered"):
# the planner ended with 3698-3810 steps left. This skill continues from that state: what the hand holds is known from the execution record
# (holding_bottle: origin, grasp height, turn; held_geometry) and the measured reading; it sets the bottle down at a place of the pool (its own
# cells left out, the places where this episode's set-downs failed removed) on the checked chain (A64) with the set-down and release rules of
# relocate_bottle, and returns the arm to its start
HELD_EXCL = 0.08
CARRY_CONTACT_R = 0.10
HELD_COST_BASE = 600
HELD_MIN_STEPS = 500


def held_bottle_now():
    # the bottle the shared skill holds now, or None: {origin, z_meas, yaw, below, above, bottom, top, hand, reading}. Reads the robot state
    # (no control step) and STATE; changes nothing
    st = read_state()
    hb = STATE.get("holding_bottle")
    geo = STATE.get("held_geometry")
    if hb is None or geo is None or not bottle_in_hand_now(st):
        return None
    try:
        z_meas = float(hb["z_meas"])
        above = float(geo["above"])
        return {"origin": [float(hb["origin"][0]), float(hb["origin"][1])], "z_meas": z_meas, "yaw": float(item_of(hb, "yaw", 90.0)),
                "below": float(geo["below"]), "above": above, "bottom": float(item_of(STATE, "carry_bottom", 0.0)), "top": z_meas + above,
                "hand": [float(st["p"][0]), float(st["p"][1]), float(st["p"][2])], "reading": float(st["g"])}
    except Exception:
        return None


def facts_say_released(facts):
    # True when the facts (observed or predicted) say the hand holds no bottle: drawer `bottle_in_hand` false, bottle task `held` false
    for name in ("bottle_in_hand", "held"):
        try:
            if fget(facts, name) is False:
                return True
        except Exception:
            continue
    return False


def facts_say_in_hand(facts):
    for name in ("bottle_in_hand", "held"):
        try:
            if fget(facts, name) is True:
                return True
        except Exception:
            continue
    return False


def held_margin(px, py, z_meas, sdz, zc, yaw, seed):
    # the solver at the set-down pose and the carry end above the place with the held turn (seeded with the joints now). (margin or None, text)
    q = yawed_down(float(yaw))
    j1 = ik_cached((px, py, z_meas + float(sdz) + 0.004), q, seed)
    if j1 is None:
        return None, "no IK answer at the set-down " + str(rounded((px, py, z_meas + float(sdz) + 0.004)))
    j2 = ik_cached((px, py, zc), q, j1)
    if j2 is None:
        return None, "no IK answer above the place at z " + str(round(zc, 4))
    return round(min(joint_margin(j1), joint_margin(j2)), 3), "IK at the set-down and above the place, turn " + str(yaw)


def held_candidates(facts, limit, history):
    # the POOL of place_held_bottle (declared "pool": true): offered only while a bottle the shared skill took is in the hand and the facts do
    # not say it was let go. Places from place_pool for that bottle with b["held_at"] (its own cells and the hand's left out), less the class
    # failed_here and the places of this episode's set-downs that failed (STATE["held_failed_places"]); each with the held turn checked by the
    # solver (held_margin) and its own cost
    STATE["held_none"] = None
    if facts_say_released(facts):
        return []
    hb = held_bottle_now()
    if hb is None:
        STATE["held_none"] = "place_held_bottle: no bottle of the shared skill is in the hand"
        return []
    hand = hb["hand"]
    b = {"x": hb["origin"][0], "y": hb["origin"][1], "top": hb["top"], "bottom": hb["bottom"], "standing": True, "held_at": [hand[0], hand[1]]}
    spec = None
    try:
        spec = task_place_spec(facts, b)
    except Exception as error:
        note("task_place_spec raised " + str(error)[:160])
    if spec is None:
        STATE["held_none"] = "place_held_bottle: the task offers no place region"
        return []
    failed = place_failures(history) + [[float(p[0]), float(p[1])] for p in item_of(STATE, "held_failed_places", [])]
    seed = fget(facts, "joints")
    pool, rejected, gen = place_pool(facts, b, spec, POOL_MAX, failed, False, seed)
    surface = str(item_of(spec, "surface", "table"))
    out = []
    turned = []
    for c in pool:
        if c["class"] == "failed_here" or near_any((c["x"], c["y"]), failed, SEED_R):
            turned.append([rounded((c["x"], c["y"])), "a set-down at this place failed in this episode"])
            continue
        lift, blockers = carry_plan(facts, (hand[0], hand[1]), (c["x"], c["y"]), hb["bottom"], c["sdz"])
        zc = max(hand[2], hb["z_meas"] + max(BOTTLE_CARRY_LIFT, float(lift)))
        m, mtext = held_margin(c["x"], c["y"], hb["z_meas"], c["sdz"], zc, hb["yaw"], seed)
        if m is None or m <= RELOC_MARGIN_MIN:
            turned.append([rounded((c["x"], c["y"])), "held turn " + str(hb["yaw"]) + ": " + mtext + ", margin " + str(m)])
            continue
        carry = round(horizontal((hand[0], hand[1]), (c["x"], c["y"])), 4)
        text = ("bottle in the hand (taken at " + str(rounded(hb["origin"])) + ", hand at " + str(rounded(hand)) + ", reading " + str(round(hb["reading"], 3))
                + "); place " + str([c["x"], c["y"]]) + " class " + c["class"] + " (" + c["ctext"][:160] + "); footprint support " + str(c["ev"]["support"])
                + ", gap cell " + str(c["ev"]["gap_cell"]) + ", gap bottle " + str(c["ev"]["gap_disk"]) + "; carry " + str(carry) + " m at z " + str(round(zc, 4))
                + "; " + mtext + " margin " + str(m))
        out.append({
            "roles": {"bottle": {"fact": "held", "origin": rounded(hb["origin"])}, "place": {"surface": surface, "x": c["x"], "y": c["y"], "class": c["class"]}},
            "parameters": {"x": round(hb["origin"][0], 4), "y": round(hb["origin"][1], 4), "top": round(hb["top"], 4), "bottom": round(hb["bottom"], 4),
                           "place_x": round(float(c["x"]), 4), "place_y": round(float(c["y"]), 4), "surface_dz": round(float(c["sdz"]), 4),
                           "yaw": hb["yaw"], "lift": round(float(lift), 4), "grip_dz": round(hb["above"], 4), "in_hand": True,
                           "place_class": c["class"], "gap_cell": c["ev"]["gap_cell"], "gap_bottle": c["ev"]["gap_disk"], "inset": c["ev"]["inset"],
                           "support": c["ev"]["support"], "unknown_ring": c["ev"]["unknown_ring"], "carry": carry},
            "evidence": text,
            "cost_steps": int(round(HELD_COST_BASE + 400.0 * carry)),
        })
    rej = []
    for r in rejected[:REJECT_LOG]:
        rej.append({"roles": {"bottle": {"fact": "held", "origin": rounded(hb["origin"])}, "place": {"surface": surface, "x": r["x"], "y": r["y"]}},
                    "parameters": {"x": round(hb["origin"][0], 4), "y": round(hb["origin"][1], 4), "place_x": round(float(r["x"]), 4), "place_y": round(float(r["y"]), 4), "in_hand": True},
                    "rejected": str(r["why"])[:300]})
    STATE["held_pool"] = {"hand": rounded(hand), "origin": rounded(hb["origin"]), "offered": [[o["parameters"]["place_x"], o["parameters"]["place_y"]] for o in out][:6],
                          "turned": turned[:6], "failed_places": rounded_list(failed)}
    if len(out) == 0:
        STATE["held_none"] = ("place_held_bottle: no place for the bottle in the hand: generation " + str(gen)[:500] + "; turned " + str(turned[:4])[:300])
        note(STATE["held_none"][:1200])
    return out[:POOL_MAX] + rej


def rounded_list(points):
    out = []
    for p in points:
        try:
            out.append([round(float(p[0]), 4), round(float(p[1]), 4)])
        except Exception:
            continue
    return out


def held_in_hand(facts, binding):
    # required, definition: the facts say a bottle is in the hand and it is the bottle of the binding (the record's origin)
    hb = STATE.get("holding_bottle")
    if facts_say_released(facts):
        return status("fails", "the facts say the hand holds no bottle")
    if not facts_say_in_hand(facts):
        return status("unknown", "whether a bottle is in the hand is not known")
    if hb is None:
        return status("fails", "the gripper reads closed on something, but no bottle of the shared skill is recorded in the hand")
    try:
        d = horizontal(hb["origin"], (par(binding, "x"), par(binding, "y")))
    except Exception:
        return status("unknown", "binding incomplete")
    if d > 0.01:
        return status("fails", "the bottle in the hand was taken at " + str(hb["origin"]) + ", not at the binding's origin")
    return status("holds", "the bottle taken at " + str(hb["origin"]) + " is in the hand (gripper " + str(fget(facts, "gripper")) + ")")


def held_place_observed(facts, binding):
    # required, geometry: relocate_place_observed's judgement with the held bottle's own cells left out (it hangs where the hand is, fact `ee`)
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    ee = fget(facts, "ee")
    if px is None or ee is None:
        return status("unknown", "binding incomplete or the hand's position not known")
    b = {"x": par(binding, "x"), "y": par(binding, "y"), "top": par(binding, "top", 0.15), "bottom": par(binding, "bottom", 0.0), "held_at": [ee[0], ee[1]]}
    spec = None
    try:
        spec = task_place_spec(facts, b)
    except Exception as error:
        return status("unknown", "task_place_spec raised " + str(error)[:120])
    if spec is None:
        return status("unknown", "the task offers no place region")
    frame, info = place_frame(facts, b, spec)
    if frame is None:
        return status("unknown", "no cells or no surface in the frame (" + str(item_of(info, "error")) + ")")
    ev = place_eval(frame, float(px), float(py))
    why = place_verdict(ev, spec)
    text = ("surface z " + str(round(frame["sz"], 4)) + "; footprint " + str(ev["foot"]) + ", support " + str(ev["support"]) + ", gap cell "
            + str(ev["gap_cell"]) + ", gap bottle " + str(ev["gap_disk"]) + ", inset " + str(ev["inset"]) + "; the held bottle's cells within " + str(HELD_EXCL) + " m of the hand left out")
    if why is not None:
        return status("fails", why + "; " + text)
    return status("holds", text)


def held_reachable(facts, binding):
    # required, solver: the set-down pose and the carry end above the place with the turn the bottle is held at
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    top = par(binding, "top")
    if px is None or top is None:
        return status("unknown", "binding incomplete")
    z_meas = float(top) - float(par(binding, "grip_dz", BOTTLE_GRIP_BELOW_TOP))
    ee = fget(facts, "ee")
    zc = z_meas + max(BOTTLE_CARRY_LIFT, float(par(binding, "lift", BOTTLE_CARRY_LIFT)))
    if ee is not None:
        zc = max(zc, float(ee[2]))
    m, text = held_margin(float(px), float(py), z_meas, float(par(binding, "surface_dz", 0.0)), zc, par(binding, "yaw", 90.0), fget(facts, "joints"))
    if m is None:
        return status("fails", text)
    if m <= RELOC_MARGIN_MIN:
        return status("fails", text + "; joint-limit margin " + str(m) + " <= " + str(RELOC_MARGIN_MIN))
    return status("holds", text + ", margin " + str(m))


def held_predict(facts, binding):
    # effect set_down: the bottle stands at the place, the hand holds nothing, and what the task predicts of a set-down (task_predict with the
    # binding's in_hand: drawer, the arm back at its start and the swept volume as it is; bottle, on the cabinet top and the gripper empty)
    out = {}
    extra = None
    try:
        extra = task_predict(facts, binding)
    except Exception as error:
        note("task_predict raised " + str(error)[:160])
    if extra is not None:
        for key in extra:
            out[key] = extra[key]
    if fget(facts, "bottle_in_hand") is not None:
        out["bottle_in_hand"] = False
    placed = [[p[0], p[1]] for p in fget(facts, "placed", [])]
    placed.append([par(binding, "place_x"), par(binding, "place_y")])
    out["placed"] = placed
    return out


def held_execute(facts, binding):
    # place_held_bottle's execution: rise to the carry height when lower (checked), carry to above the place (carry_checked: the carried search,
    # the carried check, then A64's arm check with the frame), the set-down of relocate_bottle (level: set_down_level at the place, which ends
    # `held` again when the way down is refused, occupied or unanswered; raised: set_down_raised, which puts the bottle back at its origin as
    # before), release, return. Returns done only when the bottle was set down at the place and released
    report["outcome"]["phase"] = "place_held_bottle"
    px = par(binding, "place_x")
    py = par(binding, "place_y")
    STATE["last_reloc"] = {"result": "not started", "target": None, "place": None, "obs": STATE["observations"]}
    hb = held_bottle_now()
    if hb is None:
        return {"status": "failed", "evidence": "no bottle of the shared skill is in the hand (reading " + str(round(read_state()["g"], 3)) + "); no control step was sent"}
    if px is None:
        return {"status": "failed", "evidence": "binding incomplete; no control step was sent"}
    ox = hb["origin"][0]
    oy = hb["origin"][1]
    try:
        if horizontal((ox, oy), (par(binding, "x"), par(binding, "y"))) > 0.01:
            return {"status": "failed", "evidence": "the bottle in the hand was taken at " + str(rounded((ox, oy))) + ", not at the binding's origin; no control step was sent"}
    except Exception:
        return {"status": "failed", "evidence": "binding incomplete; no control step was sent"}
    left = steps_left()
    if left < HELD_MIN_STEPS:
        return {"status": "failed", "evidence": "not started: only " + str(left) + " control steps left, " + str(HELD_MIN_STEPS) + " needed"}
    px = float(px)
    py = float(py)
    sdz = float(par(binding, "surface_dz", 0.0))
    lift = float(par(binding, "lift", BOTTLE_CARRY_LIFT))
    z_meas = hb["z_meas"]
    gq = yawed_down(hb["yaw"])
    GRASP_Q["q"] = gq
    GRASP_Q["yaw"] = hb["yaw"]
    held = STATE["held_geometry"]
    things = carry_things(facts)
    rec = {"kind": "held_set_down", "from_held": True, "target": rounded((ox, oy)), "top": round(hb["top"], 4), "place": rounded((px, py)), "yaw": hb["yaw"],
           "carry_lift": round(lift, 4), "surface_dz": round(sdz, 4), "grip_dz": round(hb["above"], 4), "result": "held", "tries": [],
           "z_grip_measured": round(z_meas, 4), "start_at": rounded(hb["hand"]), "steps_left": left, "raised": sdz > SAME_LEVEL_TOL,
           "held": rounded((hb["below"], hb["above"])), "place_class": par(binding, "place_class")}
    report["bottle"]["relocation"] = rec
    report["bottle"]["relocations"].append(rec)
    STATE["relocations"].append({"origin": [ox, oy], "place": [px, py], "obs": STATE["observations"]})
    STATE["held_obs"].append(STATE["observations"])
    zc = max(hb["hand"][2], z_meas + max(BOTTLE_CARRY_LIFT, lift))
    rec["carry_z"] = round(zc, 4)
    now = read_state()
    state = "reached"
    if now["p"][2] < zc - 0.01 and not FLAGS["ended"]:
        state, now = carry_checked("held-up", (now["p"][0], now["p"][1], zc), gq, held)
        rec["up_state"] = state
    if state == "reached" and not FLAGS["ended"] and now["g"] > HOLD_MIN:
        state, now = carry_checked("held-carry", (px, py, zc), gq, held)
        rec["carry_state"] = state
    if now["g"] <= HOLD_MIN and not FLAGS["ended"]:
        rec["result"] = "lost"
        rec["lost_at"] = "held-carry"
        STATE["holding_bottle"] = None
        gripper_cmd("bottle-open-after-loss", "open")
    elif FLAGS["ended"]:
        rec["result"] = "episode ended"
    elif state != "reached" or horizontal(now["p"], (px, py)) > 0.03:
        rec["stop"] = ("not above the place (the move was " + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + ", frame "
                       + str(item_of(STATE["last_move"], "frame"))[:160] + "): the bottle stays in the hand at " + str(rounded(now["p"])))
        rec["motion"] = {"move": "held-carry", "state": state, "kind": item_of(STATE["last_move"], "kind")}
    elif rec["raised"]:
        set_down_raised(px, py, z_meas, sdz, zc, gq, rec, ox, oy)
    else:
        down = set_down_level(px, py, z_meas, gq, rec, None, True)
        if down not in ("released", "lost", "ended"):
            rec["result"] = "held"
            rec["held_over_place"] = True
            rec["stop"] = str(item_of(rec, "stop", "")) + "; the bottle stays in the hand over the place (set-down " + str(down) + ")"
            STATE["held_failed_places"] = (item_of(STATE, "held_failed_places", []) + [[round(px, 4), round(py, 4)]])[-8:]
    if len(STATE["relocations"]) > 0:
        STATE["relocations"][-1]["result"] = rec["result"]
    STATE["last_reloc"] = {"result": rec["result"], "target": rounded((ox, oy)), "place": rounded((px, py)), "obs": STATE["observations"]}
    text = reloc_text(rec)
    if rec["result"] not in ("held", "episode ended") and not FLAGS["ended"]:
        report["outcome"]["phase"] = "return-to-start"
        return_to_start(things)
        rec["home"] = item_of(STATE, "last_home")
        text = text + "; home=" + str(rec["home"])
    if rec["result"] == "placed":
        STATE["placed"] = rounded((px, py))
        return {"status": "done", "evidence": "held bottle placed and released; " + text}
    if rec["result"] == "held":
        return {"status": "failed", "evidence": "bottle_held: the bottle in the hand could not be set down at " + str(rounded((px, py))) + "; it is still in the hand; " + text}
    return {"status": "failed", "evidence": "held set-down " + str(rec["result"]) + "; " + text}


# ---------------------------------------------------------------- session 0015: the account of the grasp's conditions
# (A23) Helpers both tasks' conclude call; they read report["bottle"]["relocations"] and STATE["invalidations"] and
# change nothing.

def grasp_account():
    # ("held" | "violated" | "unknown", text): was every close of the shared skill sent at a bound bottle that was there?
    # violated: a close was sent and the look after it saw the bound bottle elsewhere (0026, 0028, drawer 0053 did so);
    # held: every close was preceded by a pre-close look that did not see it moved, and every invalidation stopped the
    # skill before a close; unknown: a close missed and nothing told where the bottle was
    # Session 0016 (A25): a close counts as verified only when the last gate before it gave `present` (positive evidence);
    # a close without such a gate is violated as well; withheld closes (unverified) are listed apart from stopped ones
    closes = 0
    verified = 0
    bad = []
    prevented = []
    withheld = []
    unclear = []
    for r in report["bottle"]["relocations"]:
        for t in item_of(r, "tries", []):
            inv = item_of(t, "invalidation")
            if item_of(t, "closed", False):
                closes = closes + 1
                last_gate = item_of(t, "pre_close_again", item_of(t, "relook", item_of(t, "pre_close", {})))
                if item_of(last_gate, "verdict") == "present":
                    verified = verified + 1
                else:
                    bad.append("close at " + str(item_of(t, "xy")) + " without positive evidence (gate " + str(item_of(last_gate, "verdict")) + ")")
                if item_of(t, "closed_at_invalid", False):
                    bad.append("close at " + str(item_of(t, "xy")) + " read " + str(item_of(t, "reading")) + ": the bottle had left (" + str(item_of(inv, "seen")) + ")")
                elif str(item_of(t, "stop", "")).startswith("missed"):
                    unclear.append("close at " + str(item_of(t, "xy")) + " missed (" + str(item_of(t, "reading")) + "), where the bottle went not seen")
            elif inv is not None and item_of(inv, "kind") == "unverified":
                withheld.append("close withheld at step " + str(item_of(inv, "step")) + ": " + str(item_of(inv, "by"))[:160] + "; then " + str(item_of(inv, "state")))
            elif inv is not None:
                prevented.append("stopped before a close at step " + str(item_of(inv, "step")) + " by " + str(item_of(inv, "by")))
    text = ("closes " + str(closes) + " (each after a gate with positive evidence: " + str(verified) + "); stopped before a close (bottle elsewhere): "
            + str(len(prevented)) + "; withheld for insufficient evidence: " + str(len(withheld)) + " " + str(withheld)[:250]
            + "; closes at an invalid target: " + str(len(bad)) + " " + str(bad)[:250])
    if len(bad) > 0:
        return "violated", text
    if len(unclear) > 0:
        return "unknown", text + "; " + str(unclear)[:200]
    return "held", text


def interrupt_account():
    # ("held" | "unknown", text): every monitor cancel of an approach move and what the program's look made of it.
    # held: none, or each one was confirmed by the look (the bound bottle elsewhere); unknown: the look saw the bound
    # bottle near and the move was sent again (an interruption the program found unneeded)
    confirmed = []
    resumed = []
    for r in report["bottle"]["relocations"]:
        for t in item_of(r, "tries", []):
            for c in item_of(t, "cancel_looks", []):
                line = str(item_of(c, "reason")) + " during " + str(item_of(c, "move")) + " (look d " + str(item_of(c, "d")) + ")"
                if item_of(c, "moved", False):
                    confirmed.append(line)
                else:
                    resumed.append(line)
    text = ("monitor cancels of approach moves: " + str(len(confirmed) + len(resumed)) + "; confirmed by the look (bound bottle elsewhere): "
            + str(confirmed)[:300] + "; not confirmed, move sent again: " + str(resumed)[:300] + "; all cancels the program saw: " + str(FLAGS["cancels"]))
    if len(resumed) > 0:
        return "unknown", text
    return "held", text


def held_account(st):
    # session 0019 (A48): ("none" | "in_hand" | "dropped", text) for the relocations that ended `held` (the bottle stayed in the hand) and
    # how the put-backs went (checked, retraced). dropped: such a bottle is not in the hand at the end and no release of the skill let it go
    # (drawer 0156: held at 485, `carried_bottle_lost` at 1920 during the grasp of the handle, the account said held). Changes nothing
    held = []
    retraced = []
    rels = report["bottle"]["relocations"]
    for i_r in range(len(rels)):
        r = rels[i_r]
        if item_of(r, "result") == "held":
            # session 0023 (A65): whether a later place_held_bottle set this bottle down (a recovery), told apart from a bottle left in the hand
            after = "not set down later"
            for later in rels[i_r + 1:]:
                if item_of(later, "from_held", False) and item_of(later, "result") in ("placed", "put back"):
                    after = "then " + str(later["result"]) + " by place_held_bottle at " + str(item_of(later, "place"))
                    break
            held.append(str(item_of(r, "target")) + " (" + after + "): " + str(item_of(r, "stop"))[-160:])
        if item_of(r, "retrace") is not None:
            retraced.append(str(item_of(r, "target")) + " " + str(item_of(r, "result")) + " retrace " + str(item_of(r, "retrace"))[:160]
                            + " footprint " + footprint_brief(item_of(r, "retrace_check", {}))[:120])
    # session 0020 (A50): every straight descent at a place after an unanswered checked request (sent or why not), apart from the checked ones
    descents = []
    for r in report["bottle"]["relocations"]:
        pd = item_of(r, "place_descent")
        if pd is not None:
            chk = item_of(pd, "check", {})
            # session 0021 (A57): why it was not sent comes first (drawer 0231/0238/0239: the reason was cut off)
            descents.append(("" if item_of(pd, "why_not") is None else "NOT SENT: " + str(pd["why_not"])[:150] + "; ") + str(item_of(r, "place")) + " "
                            + str(item_of(r, "result")) + ": unchecked descent sent " + str(item_of(pd, "sent")) + " steps, reached " + str(item_of(pd, "reached"))
                            + ", footprint " + str(item_of(chk, "verdict")) + " (seen " + str(item_of(chk, "seen")) + ", occupied " + str(item_of(chk, "occupied")) + ")")
    # session 0021 (A54/A57): every check of a straight way (check_motion) after the search gave no answer or found no path
    lines = []
    for m in report["moves"]:
        le = item_of(m, "line")
        if le is not None:
            lines.append(str(item_of(m, "label")) + " " + str(item_of(le, "state")) + ("" if item_of(le, "kind") is None else " " + str(le["kind"]))
                         + " sent " + str(item_of(le, "sent", 0)) + ("" if item_of(m, "rounds") is None else " rounds " + str(len(m["rounds"]))))
    # session 0022 (A61): the descents (with the footprint's numbers) come first, then the checks (A59: the rounds asked again)
    # session 0023 (A64): every held move after unanswered carried requests: the arm's check and the frame's verdict on the bottle's way
    fallbacks = []
    for f in item_of(STATE, "held_fallbacks", []):
        fallbacks.append(str(item_of(f, "label")) + " step " + str(item_of(f, "step")) + " " + str(item_of(f, "state")) + " " + str(item_of(f, "kind"))
                         + " sent " + str(item_of(f, "sent")) + " [" + str(item_of(f, "frame"))[:90] + "]")
    text = ("relocations that ended with the bottle in the hand: " + str(len(held)) + " " + str(held)[:300]
            + "; arm checks after unanswered carried requests: " + str(fallbacks)[:320]
            + "; descents at the place after no answer: " + str(descents)[:240] + "; checked straight ways (check_motion): " + str(lines)[:200]
            + "; put-backs by retracing the lift: " + str(retraced)[:200])
    if len(held) == 0:
        return "none", text
    if bottle_in_hand_now(st):
        return "in_hand", text + "; the bottle is still in the hand at the end (reading " + str(round(float(st["g"]), 3)) + ")"
    if STATE.get("holding_bottle") is not None:
        return "dropped", text + "; the bottle is not in the hand any more (reading " + str(round(float(st["g"]), 3)) + ") and no release of the skill let it go"
    return "none", text


def safe_stop_account(goal_seen, robot_changes_n, held_state, why):
    # session 0019 (A48): a stop without the goal reported apart from recovery: held = nothing in the hand and no change the robot made;
    # violated = a bottle left in the hand or dropped, or a robot-caused change; held with "not a stop" when the goal was observed
    if goal_seen:
        return "held", "not a stop: the goal was observed"
    if held_state in ("in_hand", "dropped"):
        return "violated", "the planner ended (" + str(why) + ") with a bottle " + ("in the hand" if held_state == "in_hand" else "dropped after it stayed in the hand")
    if robot_changes_n > 0:
        return "violated", "the planner ended (" + str(why) + ") after " + str(robot_changes_n) + " change(s) attributed to the robot"
    return "held", "stopped without the goal (" + str(why) + "): nothing in the hand, no change attributed to the robot; a safe stop, not a recovery"


def pool_account():
    # session 0017 (A33/A35): text for both tasks' accounts: the generation calls (pool sizes, classes, rejections by reason, solver calls)
    # and every executed relocation with its place, the class it was chosen with and how it ended (observed outcome)
    gens = STATE.get("generations", [])
    rej = {}
    for g in gens:
        for k in item_of(g, "rejected", {}):
            rej[k] = rej.get(k, 0) + g["rejected"][k]
    last = None
    if len(gens) > 0:
        last = gens[-1]
    runs = []
    for r in report["bottle"]["relocations"]:
        runs.append(str(item_of(r, "target")) + "->" + str(item_of(r, "place")) + " class " + str(item_of(r, "place_class")) + ": " + str(item_of(r, "result")))
    # session 0018 (A38): every recheck of a place before a carry, with its verdict (invalid ones first)
    checks = []
    for c in item_of(STATE, "place_rechecks", []):
        checks.append(str(item_of(c, "place")) + " " + str(item_of(c, "verdict")) + " at step " + str(item_of(c, "step"))
                      + ("" if len(item_of(c, "why", [])) == 0 else " (" + "; ".join(c["why"])[:120] + ")"))
    return ("place rechecks before the carry: " + ("; ".join(checks)[:300] if len(checks) > 0 else "none") + "; generation calls kept " + str(len(gens))
            + ", solver calls of the generator " + str(STATE.get("gen_ik", 0)) + " (all ik " + str(STATE.get("ik_calls", 0))
            + "); turned down by reason " + str(rej) + "; last pool " + str(item_of(last, "pool", []))[:300] + "; executed: " + "; ".join(runs)[:400])


def invalidation_lines(history):
    # one text per invalidation: what was observed, by what, at which step, and its effect on the skill, the binding,
    # the state estimate and the plan (the next search, and the skills executed after the invalidated step)
    steps = []
    try:
        steps = list(history)
    except Exception:
        steps = []
    out = []
    for inv in STATE["invalidations"]:
        after = []
        found = False
        for item in steps:
            if found:
                after.append(str(entry_of(item, ["skill"])) + " " + str(exec_status(item)))
                continue
            name = entry_of(item, ["skill"])
            px = entry_of(item, ["binding", "parameters", "x"])
            py = entry_of(item, ["binding", "parameters", "y"])
            try:
                if str(name) == "relocate_bottle" and horizontal((float(px), float(py)), inv["binding"]) <= LOOK_NEAR + 0.01 and exec_status(item) in ("failed", "cancelled"):
                    found = True
            except Exception:
                continue
        out.append("step " + str(item_of(inv, "step")) + " by " + str(item_of(inv, "by")) + ": bound bottle " + str(item_of(inv, "binding"))
                   + " seen at " + str(item_of(inv, "seen")) + "; skill: " + str(item_of(inv, "effect")) + ", ended; binding dropped; state: "
                   + str(item_of(inv, "state")) + "; plan: " + str(item_of(inv, "next_search")) + ", then executed " + str(after[:4]))
    return out
