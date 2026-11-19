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
RELOCATE_MIN_STEPS = 900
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
    print("move " + label + " reached=" + str(entry["reached"]) + " tries=" + str(len(entry["tries"])) + " last=" + str(last))
    return entry["reached"], now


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


def attribute_move(xy_from, xy_to, path):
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
    if carried and d_to < ATTRIB_R:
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
            by, d = attribute_move(g["xy"], n["xy"], path)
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


def approach_move(label, position, quat, bx, by, info, tries, max_steps, pos_tol, tolerance):
    # A14 (session 0014): one move of the approach to the bound bottle (pre-grasp, re-aimed pre-grasp, near, at). A
    # monitor cancel stops it (move stop_on_cancel); a look from where the hand is (look_bound) then decides: the bound
    # bottle seen elsewhere and nothing near its binding -> (False, now, True), the caller ends the skill; otherwise
    # the move is sent again once (another try after a further cancel, as the records' moves). Bottle 0018: the scene
    # moved the bottle between the look at step 223 and step 240 (frame F2WD) and the old descent closed on air at 262;
    # bottle 0012: moved before step 100 (frame FX6R), the hand went on to the old pre-grasp until 223.
    # Appends to info["cancel_looks"]; sets info["monitor_cancel"] (the monitor's event name) when it stops the skill
    before = FLAGS["cancels"]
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


def relocate_candidates(facts, limit, history):
    # A9 (session 0013, from the drawer task's generator): one candidate per bottle the task wants moved
    # (`task_bottles(facts)`, in the task's order), with the first place the task offers (`task_places(facts,
    # bottle, history)`, in its order) that the task calls clear and for which a hand turn has IK answers with a
    # margin above RELOC_MARGIN_MIN (best_yaw); the carry lift from carry_plan. For a bottle whose relocation failed
    # in this episode at the same position (within MOVED_TOL), the other turn (first when the failed turn was the
    # best) and the grasp 8 mm lower follow it (the bottle task's alternatives of 0002-0008)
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
    out = []
    for b in wanted:
        xy = (float(b["x"]), float(b["y"]))
        bottom = float(item_of(b, "bottom", 0.0))
        failed_yaws = []
        for item in prior:
            if not item["bad"] or item["params"] is None:
                continue
            try:
                if horizontal(xy, (float(item["params"]["x"]), float(item["params"]["y"]))) < MOVED_TOL:
                    failed_yaws.append(float(item_of(item["params"], "yaw", 90.0)))
            except Exception:
                continue
        places = []
        try:
            places = task_places(facts, b, history)
        except Exception as error:
            note("task_places raised " + str(error)[:160])
            places = []
        if places is None:
            places = []
        passed = []
        offered = False
        for place in places:
            pxy = (float(place["x"]), float(place["y"]))
            why = str(item_of(place, "why", ""))
            if not item_of(place, "clear", True):
                passed.append(str(list(pxy)) + ": " + why)
                continue
            sdz = surface_dz_of(b, place)
            lift, blockers = carry_plan(facts, xy, pxy, bottom, sdz)
            best, log = best_yaw(b, pxy, seed, lift, sdz, BOTTLE_GRIP_BELOW_TOP)
            if best is None:
                passed.append(str(list(pxy)) + ": lift " + str(lift) + ", yaw margins " + str(log) + " (none > " + str(RELOC_MARGIN_MIN) + ")")
                continue
            carry_text = "carry 0.14 above the grasp (nothing standing within " + str(CARRY_CLEAR) + " m of the path)"
            if lift > BOTTLE_CARRY_LIFT + 0.001:
                carry_text = "carry raised to " + str(lift) + " above the grasp: things near the path " + str(blockers)[:300]
            neck = (b["x"], b["y"], float(b["top"]) - BOTTLE_GRIP_BELOW_TOP)
            carry_text = carry_text + "; neck IK seeds: " + ik_seed_text(neck, yawed_down(best[0]))
            level = "on the bottle's own surface"
            if sdz > SAME_LEVEL_TOL:
                level = "on a surface " + str(sdz) + " m above the bottle's (contact-stepping set-down)"
            text = ("standing bottle at " + str([b["x"], b["y"]]) + " (score " + str(item_of(b, "score")) + "); place "
                    + str(list(pxy)) + " " + level + " (" + why + "); " + carry_text + "; yaw margins " + str(log))
            yaws = [best[0]]
            other = None
            for entry in log:
                if entry[0] != best[0] and entry[1] is not None and entry[1] > RELOC_MARGIN_MIN:
                    other = entry[0]
            if len(failed_yaws) > 0:
                if other is not None and best[0] in failed_yaws and other not in failed_yaws:
                    yaws = [other, best[0]]
                elif other is not None:
                    yaws = [best[0], other]
            for yaw in yaws:
                lead = "after a failed relocation here, turn " + str(yaw) + "; "
                if len(failed_yaws) == 0:
                    lead = ""
                out.append(reloc_binding(b, place, yaw, lift, sdz, BOTTLE_GRIP_BELOW_TOP, lead + text))
            if len(failed_yaws) > 0:
                out.append(reloc_binding(b, place, yaws[0], lift, sdz, BOTTLE_GRIP_BELOW_TOP + 0.008,
                                         "after a failed relocation here, the grasp 8 mm lower; " + text))
            offered = True
            break
        if not offered:
            text = "relocate_candidates: no candidate for the standing bottle at " + str([b["x"], b["y"]]) + " (seed " + ("observed joints" if seed is not None else "none") + "): " + " | ".join(passed)
            STATE["reloc_none"] = text
            note(text[:1500])
    return out[:limit]


def relocate_place_clear(facts, binding):
    # required, geometry: the task says whether the place is valid (`task_place_clear`): drawer, outside the swept
    # volume and clear of what the bottle prompt returns; bottle, inside the measured cabinet top
    try:
        return task_place_clear(facts, binding)
    except Exception as error:
        return status("unknown", "task_place_clear raised " + str(error)[:160])


def relocate_place_tried(facts, binding):
    # advisory, learned: the task says whether a bottle stood after a set-down at such a place (`task_place_tried`)
    try:
        return task_place_tried(facts, binding)
    except Exception as error:
        return status("unknown", "task_place_tried raised " + str(error)[:160])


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
        ok, now, gone = approach_move("bottle-pre-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 3, 200, 0.010, 0.01)
        if gone:
            info["stop"] = "a monitor cancelled the approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
            rec["result"] = "moved"
            return rec
        if not ok:
            info["stop"] = "pre-grasp not reached"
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
            ok, now, gone = approach_move("bottle-pre-again-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01)
            if gone:
                info["stop"] = "a monitor cancelled the re-aimed approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
                rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                rec["result"] = "moved"
                return rec
            if not ok:
                info["stop"] = "pre-grasp not reached after re-aiming"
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
                    ok, now, gone = approach_move("bottle-pre-relook-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01)
                    if gone or not ok:
                        info["stop"] = "the re-aimed pre-grasp after the relook: " + ("a monitor cancel and the look saw the bound bottle elsewhere" if gone else "not reached")
                        if gone:
                            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                            rec["result"] = "moved"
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
                    record_invalidation(info, "the gripper reading after the close (" + str(info["reading"]) + ") and the program's look retry", (bx, by), seen,
                                        "a close WAS sent at the binding the bottle had left (not prevented)")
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
        legs = [("bottle-lift2", (bx, by, zc))]
        index = 1
        for fraction in (1.0 / 3.0, 2.0 / 3.0, 1.0):
            point = (bx + fraction * (place[0] - bx), by + fraction * (place[1] - by))
            legs.append(("bottle-carry-" + str(index), (point[0], point[1], zc)))
            index = index + 1
        lost_at = None
        for leg in legs:
            ok, now = move(leg[0], leg[1], gq, tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
            if now["g"] <= HOLD_MIN:
                lost_at = leg[0]
                rec["lost_reading"] = round(now["g"], 3)
                break
            if FLAGS["ended"]:
                rec["result"] = "episode ended"
                return rec
            if leg[0] == "bottle-lift2":
                # A27 (session 0016): what stands on the table before the carry passes anything (a sighting for the
                # attribution of changes; no control step; the held bottle is at the hand and not kept)
                look_bottles("carry-start")
        if lost_at is not None:
            rec["result"] = "lost"
            rec["lost_at"] = lost_at
            STATE["holding_bottle"] = None
            note("the bottle left the gripper during " + lost_at)
            gripper_cmd("bottle-open-after-loss", "open")
            now = read_state()
            move("bottle-up-after-loss", (now["p"][0], now["p"][1], max(now["p"][2], 0.28)), gq, tries=1, max_steps=120)
            return rec
        px = place[0]
        py = place[1]
        # the bottle task's carry-fix (never needed in a record: the legs ended within 0.015 m)
        now = read_state()
        if horizontal(now["p"], (px, py)) > 0.02 and not FLAGS["ended"]:
            ok, now = move("bottle-carry-fix", (px, py, zc), gq, tries=2, max_steps=150, pos_tol=0.010, ang_tol=6.0)
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return rec
        if horizontal(now["p"], (px, py)) > 0.03:
            rec["stop"] = "not above the place: " + str(rounded(now["p"]))
            put_back(bx, by, z_meas, zc, gq, rec)
            return rec
        if raised:
            set_down_raised(px, py, z_meas, sdz, zc, gq, rec, bx, by)
        else:
            set_down_level(px, py, z_meas, gq, rec)
        return rec
    return rec


def set_down_level(px, py, z_meas, gq, rec):
    # A1: the set-down of the drawer records on the surface the bottle stood on: 4 mm below the grasp height, once
    # more at -6 mm when 1 cm short; open; rise to max(grasp + 0.17, 0.28) (release_dz 0.0016-0.0025 in 15+ runs)
    move("bottle-place-high", (px, py, z_meas + 0.03), gq, tries=2, max_steps=150, pos_tol=0.010)
    rec["place_target_dz"] = BOTTLE_PLACE_DZ
    ok, now = move("bottle-place", (px, py, z_meas + BOTTLE_PLACE_DZ), gq, tries=1, max_steps=80, pos_tol=0.008, tolerance=0.003)
    if now["p"][2] - z_meas > BOTTLE_PLACE_RETRY_ABOVE and not FLAGS["ended"]:
        rec["place2_target_dz"] = BOTTLE_PLACE2_DZ
        ok, now = move("bottle-place-2", (px, py, z_meas + BOTTLE_PLACE2_DZ), gq, tries=1, max_steps=60, pos_tol=0.006, tolerance=0.002)
    release_and_clear(px, py, z_meas, now, gq, rec, max(z_meas + 0.17, 0.28), 4.0)


def set_down_raised(px, py, z_meas, sdz, zc, gq, rec, bx, by):
    # A1: the set-down of the bottle task's records on a raised surface (0003-0008: blocked 0.0129-0.0136 m short at
    # place-down-0, the bottle stood): from PLACE_ABOVE over the expected contact (grasp height + sdz) step down from
    # PLACE_PRESS below it by PLACE_STEP until the hand stops more than PLACE_BLOCKED short; ease off 1 mm above
    # where it stopped; open; rise RISE_ABOVE (at least to the carry height). No contact down to 6 cm below the
    # expected one: the bottle is put back at its origin
    z_contact = z_meas + float(sdz)
    rec["z_contact_expected"] = round(z_contact, 4)
    ok, now = move("bottle-place-high", (px, py, z_contact + PLACE_ABOVE), gq, tries=2, max_steps=150, pos_tol=0.010, ang_tol=6.0)
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
    if now["g"] <= HOLD_MIN:
        rec["result"] = "lost"
        rec["lost_at"] = "bottle-place-high"
        STATE["holding_bottle"] = None
        gripper_cmd("bottle-open-after-loss", "open")
        return
    blocked = False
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
        if now["p"][2] - target > PLACE_BLOCKED:
            blocked = True
            break
    rec["blocked"] = blocked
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
    now = read_state()
    if now["p"][2] < zc - 0.01 and not FLAGS["ended"]:
        move("bottle-back-up", (now["p"][0], now["p"][1], zc), gq, tries=2, max_steps=150, pos_tol=0.015, ang_tol=6.0)
    move("bottle-back", (bx, by, zc), gq, tries=2, max_steps=200, pos_tol=0.015, ang_tol=6.0)
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
    set_down_level(bx, by, z_meas, gq, rec)
    if rec["result"] == "placed":
        rec["result"] = "put back"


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
    keys = ("result", "monitor_cancel", "invalidated", "stop", "tries", "carry_z", "surface_dz", "z_contact_expected", "blocked",
            "short_of_target", "place_at", "release_dz", "release_reading", "lost_at")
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
    rec = relocate_bottle(float(x), float(y), float(top), (float(place[0]), float(place[1])), float(yaw), float(lift), float(sdz), float(grip_dz), things)
    if rec["result"] in ("moved", "unverified"):
        # the robot did not take it: this relocation explains no change of the scene (compute_changes)
        STATE["relocations"] = STATE["relocations"][:-1]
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
    return_to_start(things)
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
