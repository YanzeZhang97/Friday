"""Agent A (operator), 2026-11-20: the compatibility edits that let the round-13 hand-over ask the planner that checks
collisions. ENGINEERING, not something an actor learned (the user's instruction of 2026-11-19, about 23:50 CST,
PROJECT.md D60: "Record necessary compatibility edits as engineering changes, not actor learning. In particular,
distinguish planning refusal from executed motion encountering contact: refusing a downward movement must not be
interpreted as contact followed by permission to release.").

usage: make_e0.py SOURCE_ACTOR_OUT TARGET_ACTOR_OUT      (TARGET must not exist; SOURCE is read only)

What is changed, and nothing else (every changed place is marked ENGINEERING in the source):
  E1  `move` keeps how its last call ended: the control steps it sent, and whether it was refused before any.
  E2  `checked_plan`, `free_move`, `carry_checked`, `held_things`: a move on a path the checking planner validated,
      told as reached / refused / unknown / cancelled / short / ended. A refusal and a missing answer send no control
      step. After a cancellation the rest of a path is discarded; nothing is resent and no straight line is used
      in its place: what follows is a new request from where the arm is, after a look.
  E3  the approach to the pre-grasp above the bound bottle goes on a checked path (three call sites of
      `approach_move`). The descent to the bottle and the close are what they were.
  E4  the carry goes on checked paths with the bottle in the hand: at the carry height to above the place, then down
      to the height from which the set-down starts (3 cm above the grasp height on the same surface, PLACE_ABOVE over
      the expected contact on a raised one). The vertical lift after the close and the last centimetres of a
      set-down are what they were: they start or end in contact.
  E5  `relocate_validate`, named as `validate` of the shared skill: the three checked motions of a step, asked before
      it is executed (the approach from where the arm is; the carry and the descent from the configurations they
      would start in, with the bottle in the hand and its standing points taken to be absent).
  E6  a set-down releases only after a descent that was executed: on the same surface when the hand came down to
      within RELEASE_MAX_ABOVE of the height it grasped at; on a raised surface when a downward move that sent
      control steps ended short (contact). A downward move that was refused before any control step is not a contact.
      Without that evidence the bottle is put back where it was taken, and when that cannot be done it stays in the
      hand and the skill says so.
  E7  `relocate_execute` tells the three new endings (refused, no_answer, held) as failed, with what happened.
Nothing of the candidates, the conditions, the effects, the classes of places, the costs, the looks, the gate
before the close, the attribution of changes, the monitors or the tasks' own programs is touched.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

source, target = Path(sys.argv[1]), Path(sys.argv[2])
if target.exists():
    sys.exit("the target exists: made once")
PACKAGE = "package/bottle_relocation.py"
text = (source / PACKAGE).read_text(encoding="utf-8")
edits = []


def rep(old, new, count=1):
    global text
    found = text.count(old)
    if found != count:
        sys.exit(f"{found} matches (wanted {count}) of: {old[:100]!r}")
    text = text.replace(old, new)
    edits.append({"old_sha256": hashlib.sha256(old.encode()).hexdigest()[:16], "old_lines": old.count("\n") + 1, "new_lines": new.count("\n") + 1})


# ---------------------------------------------------------------- E1: how the last call of `move` ended
rep('''    if now is None:
        now = read_state()
    report["moves"].append(entry)
    last = {}
    if len(entry["tries"]) > 0:
        last = entry["tries"][-1]
    print("move " + label + " reached=" + str(entry["reached"]) + " tries=" + str(len(entry["tries"])) + " last=" + str(last))
    return entry["reached"], now
''', '''    if now is None:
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


def free_move(label, position, quat, held=None, hold=False, pos_tol=0.010, ang_tol=4.0):
    # a move on a checked path. Returns (state, now): reached / refused (the planner has no path) / unknown (no answer
    # about a path) / cancelled (a monitor; the rest of the path is discarded) / short (sent; the hand ended away from
    # the target) / ended. refused and unknown sent no control step. Nothing here plans a straight line.
    target = tuple(float(v) for v in position)
    orientation = tuple(float(v) for v in quat)
    entry = {"label": label, "target": rounded(target), "checked": True, "tries": [], "reached": False, "state": "unknown", "kind": None}
    now = read_state()
    sent_steps = 0
    for attempt in range(1 + CHECKED_RETRY):
        if FLAGS["ended"]:
            entry["state"] = "ended"
            break
        plan = checked_plan(label, target, orientation, held_things(now["p"], held), None, None, hold)
        info = plan_brief(plan)
        info["attempt"] = attempt
        entry["tries"].append(info)
        entry["kind"] = plan["kind"]
        if plan["status"] == "refused":
            entry["state"] = "refused"
            break
        if plan["status"] != "validated":
            entry["state"] = "unknown"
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
    report["moves"].append(entry)
    STATE["last_move"] = {"label": label, "sent": sent_steps, "refused": entry["state"] == "refused", "checked": True,
                          "reached": entry["reached"], "status": entry["state"], "kind": entry["kind"]}
    print("checked move " + label + " state=" + entry["state"] + " kind=" + str(entry["kind"]) + " tries=" + str(entry["tries"])[:300])
    return entry["state"], now


def carry_checked(label, position, quat, held, pos_tol=0.015, ang_tol=6.0):
    # a move with the bottle in the hand on a checked path, the orientation of the hand held. A monitor's cancel
    # discards the rest of the path; then one look at what stands on the table (no control step) and one new request
    # from where the hand is. Returns (state, now) as free_move
    state, now = free_move(label, position, quat, held, True, pos_tol, ang_tol)
    if state == "cancelled" and not FLAGS["ended"] and now["g"] > HOLD_MIN:
        look_bottles("cancel-" + label)
        note("monitor cancel (" + str(FLAGS.get("last_reason")) + ") during " + label + ": the rest of the path was discarded; a new path is asked from where the hand is")
        state, now = free_move(label + "-after-cancel", position, quat, held, True, pos_tol, ang_tol)
    return state, now
''')

# ---------------------------------------------------------------- E3: the approach to the pre-grasp on a checked path
rep('''def approach_move(label, position, quat, bx, by, info, tries, max_steps, pos_tol, tolerance):
''', '''def approach_move(label, position, quat, bx, by, info, tries, max_steps, pos_tol, tolerance, checked=False):
''')
rep('''    before = FLAGS["cancels"]
    ok, now = move(label, position, quat, tries=tries, max_steps=max_steps, pos_tol=pos_tol, tolerance=tolerance, stop_on_cancel=True)
    if FLAGS["cancels"] <= before or FLAGS["ended"]:
        return ok, now, False
''', '''    before = FLAGS["cancels"]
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
''')
rep('''    ok, now = move(label + "-resume", position, quat, tries=tries, max_steps=max_steps, pos_tol=pos_tol, tolerance=tolerance)
    return ok, now, False
''', '''    if checked:
        # ENGINEERING E3: the cancelled path is discarded; what is sent now is a new checked path from where the hand is
        state, now = free_move(label + "-resume", position, quat, None, False, pos_tol, 4.0)
        ok = state == "reached"
        if state == "refused" or state == "unknown":
            info["motion"] = {"move": label + "-resume", "state": state, "kind": item_of(STATE["last_move"], "kind")}
        return ok, now, False
    ok, now = move(label + "-resume", position, quat, tries=tries, max_steps=max_steps, pos_tol=pos_tol, tolerance=tolerance)
    return ok, now, False
''')
rep('''        ok, now, gone = approach_move("bottle-pre-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 3, 200, 0.010, 0.01)
        if gone:
            info["stop"] = "a monitor cancelled the approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
            rec["result"] = "moved"
            return rec
        if not ok:
            info["stop"] = "pre-grasp not reached"
            return rec
''', '''        ok, now, gone = approach_move("bottle-pre-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 3, 200, 0.010, 0.01, True)
        if gone:
            info["stop"] = "a monitor cancelled the approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
            rec["result"] = "moved"
            return rec
        if not ok:
            info["stop"] = "pre-grasp not reached"
            no_checked_path(info, rec, "the pre-grasp")
            return rec
''')
rep('''            ok, now, gone = approach_move("bottle-pre-again-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01)
            if gone:
                info["stop"] = "a monitor cancelled the re-aimed approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
                rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                rec["result"] = "moved"
                return rec
            if not ok:
                info["stop"] = "pre-grasp not reached after re-aiming"
                return rec
''', '''            ok, now, gone = approach_move("bottle-pre-again-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01, True)
            if gone:
                info["stop"] = "a monitor cancelled the re-aimed approach (" + str(item_of(info, "monitor_cancel")) + ") and the look saw the bound bottle elsewhere"
                rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                rec["result"] = "moved"
                return rec
            if not ok:
                info["stop"] = "pre-grasp not reached after re-aiming"
                no_checked_path(info, rec, "the re-aimed pre-grasp")
                return rec
''')
rep('''                    ok, now, gone = approach_move("bottle-pre-relook-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01)
                    if gone or not ok:
                        info["stop"] = "the re-aimed pre-grasp after the relook: " + ("a monitor cancel and the look saw the bound bottle elsewhere" if gone else "not reached")
                        if gone:
                            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                            rec["result"] = "moved"
                        return rec
''', '''                    ok, now, gone = approach_move("bottle-pre-relook-" + str(attempt), (bx, by, top + 0.08), gq, bx, by, info, 2, 150, 0.010, 0.01, True)
                    if gone or not ok:
                        info["stop"] = "the re-aimed pre-grasp after the relook: " + ("a monitor cancel and the look saw the bound bottle elsewhere" if gone else "not reached")
                        if gone:
                            rec["monitor_cancel"] = item_of(info, "monitor_cancel")
                            rec["result"] = "moved"
                        else:
                            no_checked_path(info, rec, "the re-aimed pre-grasp after the relook")
                        return rec
''')

# ---------------------------------------------------------------- E4: the carry on checked paths
rep('''        legs = [("bottle-lift2", (bx, by, zc))]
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
''', '''        # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): the vertical lift is what it was (it
        # starts in contact with the surface). The carry at the carry height is one move on a path the checking planner
        # validated with the bottle in the hand (it replaces the three straight legs and the carry-fix)
        held = {"below": z_meas - float(item_of(STATE, "carry_bottom", 0.0)), "above": float(grip_dz)}
        rec["held"] = rounded((held["below"], held["above"]))
        STATE["held_geometry"] = held
        px = place[0]
        py = place[1]
        lost_at = None
        carry_state = None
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
                look_bottles("carry-start")
''')
rep('''        px = place[0]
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
''', '''        now = read_state()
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
            if set_down_level(px, py, z_meas, gq, rec) != "released":
                put_back(bx, by, z_meas, zc, gq, rec)
        return rec
    return rec
''')

# ---------------------------------------------------------------- E6: the set-downs
rep('''def set_down_level(px, py, z_meas, gq, rec):
    # A1: the set-down of the drawer records on the surface the bottle stood on: 4 mm below the grasp height, once
    # more at -6 mm when 1 cm short; open; rise to max(grasp + 0.17, 0.28) (release_dz 0.0016-0.0025 in 15+ runs)
    move("bottle-place-high", (px, py, z_meas + 0.03), gq, tries=2, max_steps=150, pos_tol=0.010)
    rec["place_target_dz"] = BOTTLE_PLACE_DZ
    ok, now = move("bottle-place", (px, py, z_meas + BOTTLE_PLACE_DZ), gq, tries=1, max_steps=80, pos_tol=0.008, tolerance=0.003)
    if now["p"][2] - z_meas > BOTTLE_PLACE_RETRY_ABOVE and not FLAGS["ended"]:
        rec["place2_target_dz"] = BOTTLE_PLACE2_DZ
        ok, now = move("bottle-place-2", (px, py, z_meas + BOTTLE_PLACE2_DZ), gq, tries=1, max_steps=60, pos_tol=0.006, tolerance=0.002)
    release_and_clear(px, py, z_meas, now, gq, rec, max(z_meas + 0.17, 0.28), 4.0)
''', '''def set_down_level(px, py, z_meas, gq, rec):
    # A1: the set-down of the drawer records on the surface the bottle stood on: 4 mm below the grasp height, once
    # more at -6 mm when 1 cm short; open; rise to max(grasp + 0.17, 0.28) (release_dz 0.0016-0.0025 in 15+ runs)
    # ENGINEERING E4/E6 (operator, framework 0.19.0; not written by an actor): the way down to 3 cm above the grasp height
    # is a checked path with the bottle in the hand; the last centimetres are what they were. The hand opens only when a
    # descent was executed and came down to within RELEASE_MAX_ABOVE of the height the bottle was grasped at: a move that
    # was refused, or that stopped higher, is no evidence that the bottle stands on its surface. Returns "released",
    # or why not ("no_path", "not_down", "ended") with the bottle still in the hand
    state, now = carry_checked("bottle-place-high", (px, py, z_meas + 0.03), gq, item_of(STATE, "held_geometry"), 0.010, 6.0)
    rec["place_high_state"] = state
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return "ended"
    if state != "reached":
        rec["stop"] = "no checked path down to the set-down at " + str(rounded((px, py))) + " (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the hand did not open"
        rec["motion"] = {"move": "bottle-place-high", "state": state, "kind": item_of(STATE["last_move"], "kind")}
        return "no_path"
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
''')
rep('''    z_contact = z_meas + float(sdz)
    rec["z_contact_expected"] = round(z_contact, 4)
    ok, now = move("bottle-place-high", (px, py, z_contact + PLACE_ABOVE), gq, tries=2, max_steps=150, pos_tol=0.010, ang_tol=6.0)
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
''', '''    z_contact = z_meas + float(sdz)
    rec["z_contact_expected"] = round(z_contact, 4)
    # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): the way down to PLACE_ABOVE over the expected
    # contact is a checked path with the bottle in the hand
    state, now = carry_checked("bottle-place-high", (px, py, z_contact + PLACE_ABOVE), gq, item_of(STATE, "held_geometry"), 0.010, 6.0)
    rec["place_high_state"] = state
    if FLAGS["ended"]:
        rec["result"] = "episode ended"
        return
    if state != "reached":
        rec["stop"] = "no checked path down to the set-down at " + str(rounded((px, py))) + " (" + str(state) + ", " + str(item_of(STATE["last_move"], "kind")) + "): the hand did not open"
        rec["motion"] = {"move": "bottle-place-high", "state": state, "kind": item_of(STATE["last_move"], "kind")}
        put_back(bx, by, z_meas, zc, gq, rec)
        return
''')
rep('''        ok, now = move("bottle-place-down-" + str(k), (px, py, target), gq, tries=2, max_steps=steps, pos_tol=0.004, ang_tol=8.0, tolerance=0.003)
        if FLAGS["ended"]:
            rec["result"] = "episode ended"
            return
        if now["p"][2] - target > PLACE_BLOCKED:
            blocked = True
            break
    rec["blocked"] = blocked
''', '''        ok, now = move("bottle-place-down-" + str(k), (px, py, target), gq, tries=2, max_steps=steps, pos_tol=0.004, ang_tol=8.0, tolerance=0.003)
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
''')
rep('''    blocked = False
    target = z_contact
    for k in range(PLACE_STEPS):
''', '''    blocked = False
    refused_down = None
    target = z_contact
    for k in range(PLACE_STEPS):
''')
rep('''def put_back(bx, by, z_meas, zc, gq, rec):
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
''', '''def put_back(bx, by, z_meas, zc, gq, rec):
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
    if set_down_level(bx, by, z_meas, gq, rec) != "released":
        if rec["result"] != "episode ended":
            rec["result"] = "held"
            rec["stop"] = str(back_stop) + "; at the origin: " + str(item_of(rec, "stop")) + ": the bottle stays in the hand"
        return
    if back_stop is not None:
        rec["stop"] = back_stop
    if rec["result"] == "placed":
        rec["result"] = "put back"
''')

# ---------------------------------------------------------------- E3/E7: endings without a checked path, and their telling
rep('''def set_down_level(px, py, z_meas, gq, rec):
''', '''def no_checked_path(info, rec, what):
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
    return {"status": verdict, "evidence": "; ".join(parts) + "; carry height " + str(round(zc, 4)) + ", place " + str(rounded((px, py))), "motions": motions}


def set_down_level(px, py, z_meas, gq, rec):
''')
rep('''    STATE["relocations"].append({"origin": [x, y], "place": [place[0], place[1]], "obs": STATE["observations"]})
    rec = relocate_bottle(''', '''    STATE["relocations"].append({"origin": [x, y], "place": [place[0], place[1]], "obs": STATE["observations"]})
    # ENGINEERING E4 (operator, framework 0.19.0; not written by an actor): where the bound bottle's bottom stands, for
    # the geometry of the bottle in the hand
    STATE["carry_bottom"] = float(par(binding, "bottom", 0.0))
    STATE["held_geometry"] = None
    rec = relocate_bottle(''')
rep('''    if rec["result"] in ("moved", "unverified"):
        # the robot did not take it: this relocation explains no change of the scene (compute_changes)
        STATE["relocations"] = STATE["relocations"][:-1]
''', '''    if rec["result"] in ("moved", "unverified", "refused", "no_answer"):
        # the robot did not take it: this relocation explains no change of the scene (compute_changes)
        # (ENGINEERING E7: also when the checking planner had no path to the pre-grasp, or gave no answer)
        STATE["relocations"] = STATE["relocations"][:-1]
''')
rep('''    return {"status": "failed", "evidence": "relocation " + str(rec["result"]) + "; " + text}


def relocate_completion(before, after, binding):''', '''    # ENGINEERING E7 (operator, framework 0.19.0; not written by an actor): the endings of the checked moves, told as what
    # they are. None of them is a contact and none of them released anything
    if rec["result"] == "refused":
        return {"status": "failed", "evidence": "motion_refused: the checking planner has no path for a move of this step; nothing was taken; arm returned; " + text}
    if rec["result"] == "no_answer":
        return {"status": "failed", "evidence": "motion_unknown: the checking planner gave no answer for a move of this step (not a refusal); nothing was taken; arm returned; " + text}
    if rec["result"] == "held":
        return {"status": "failed", "evidence": "bottle_held: the bottle could neither be set down at the place nor put back with the evidence a release needs; it is still in the hand; " + text}
    return {"status": "failed", "evidence": "relocation " + str(rec["result"]) + "; " + text}


def relocate_completion(before, after, binding):''')
rep('''    keys = ("result", "monitor_cancel", "invalidated", "stop", "tries", "carry_z", "surface_dz", "z_contact_expected", "blocked",
            "short_of_target", "place_at", "release_dz", "release_reading", "lost_at")''', '''    keys = ("result", "monitor_cancel", "invalidated", "stop", "motion", "carry_state", "place_high_state", "tries", "carry_z", "surface_dz", "z_contact_expected", "blocked",
            "short_of_target", "place_at", "release_dz", "release_reading", "lost_at")''')
rep('''    report["outcome"]["phase"] = "return-to-start"
    return_to_start(things)
''', '''    report["outcome"]["phase"] = "return-to-start"
    if rec["result"] != "held":
        # ENGINEERING E7: with the bottle still in the hand the arm stays where it is
        return_to_start(things)
''')

shutil.copytree(source, target)
(target / PACKAGE).write_text(text, encoding="utf-8")
# the declaration of the shared skill names its validation
model_path = target / "package/skill_model.json"
model = json.loads(model_path.read_text(encoding="utf-8"))
named = 0
for skill in model.get("skills", []):
    if skill.get("name") == "relocate_bottle":
        ordered = {}
        for key, value in skill.items():
            ordered[key] = value
            if key == "candidates":
                ordered["validate"] = "relocate_validate"
        skill.clear()
        skill.update(ordered)
        named += 1
if named != 1:
    sys.exit(f"the shared skill was found {named} times in the package's declaration")
model_path.write_text(json.dumps(model, indent=1) + "\n", encoding="utf-8")
# the package's own manifest lists the functions of its source: the seven new ones are added where they are defined
import ast

manifest_path = target / "package/package.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
defined = [node.name for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)]
entry = next(item for item in manifest["files"] if set(item["functions"]) <= set(defined))
added = [name for name in defined if name not in entry["functions"]]
if added != ["held_things", "checked_plan", "plan_brief", "free_move", "carry_checked", "no_checked_path", "relocate_validate"]:
    sys.exit(f"the functions added are not the seven of the edits: {added}")
entry["functions"] = defined
manifest["notes"] = (manifest["notes"] + " ENGINEERING (operator, framework 0.19.0, 2026-11-20; not written by an actor): compatibility edits E1-E7 so that the "
                     "package asks the planner that checks collisions (approach to the pre-grasp and carry on checked paths, `relocate_validate` as the skill's "
                     "`validate`, a release only after an executed descent); see README.md, last section.")
manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
readme = target / "package/README.md"
readme.write_text(readme.read_text(encoding="utf-8").rstrip("\n") + """

## ENGINEERING: compatibility edits for the planner that checks collisions (operator, 2026-11-20, framework 0.19.0)

This section and every place of `bottle_relocation.py` marked `ENGINEERING` were written by the operator, not by an
actor session. They are compatibility edits: they let this package ask the planner of motions that checks collisions
(`api.md`: `plan_motion`, `execute_trajectory`; `skill_guide.md`, section 14). Nothing of the candidates, the
conditions, the effects, the classes of places, the costs, the looks, the gate before the close, the attribution of
changes, the monitors or the tasks' own programs was changed.

| edit | where | what |
| --- | --- | --- |
| E1 | `move` | keeps how its last call ended in `STATE["last_move"]`: the control steps it sent, and whether it was refused before any |
| E2 | `checked_plan`, `free_move`, `carry_checked`, `held_things`, `plan_brief` (new) | a move on a path the checking planner validated: reached / refused / unknown / cancelled / short / ended. A refusal and a missing answer send no control step. After a monitor's cancel the rest of a path is discarded; what follows is a look and one new request from where the hand is. No straight line is used in place of a checked path |
| E3 | `approach_move(..., checked)`, three call sites in `relocate_bottle`, `no_checked_path` (new) | the approach to the pre-grasp above the bound bottle goes on a checked path. No path: the skill ends with nothing taken (`refused`, or `no_answer` when the planner gave no answer) |
| E4 | `relocate_bottle`, `set_down_level`, `set_down_raised`, `put_back` | the carry goes on checked paths with the bottle in the hand and the hand's orientation held: at the carry height to above the place (in place of three straight legs and the carry-fix), then down to the height from which the set-down starts. The vertical lift after the close and the last centimetres of a set-down are what they were |
| E5 | `relocate_validate` (new), named as `validate` in the skill's entry | the three checked motions of a step, asked before it is executed: the approach from where the arm is; the carry and the descent from the configurations they would start in, with the bottle in the hand and its standing points taken to be absent |
| E6 | `set_down_level`, `set_down_raised`, `put_back` | the hand opens only after a descent that was executed: on the same surface when the hand came down to within `RELEASE_MAX_ABOVE` (0.02 m) of the height it grasped at; on a raised surface when a downward move that sent control steps ended short. A downward move that was refused before any control step is not a contact. Without that evidence the bottle is put back where it was taken; when that cannot be done either it stays in the hand (`held`) |
| E7 | `relocate_execute`, `reloc_text` | the three new endings (`refused`, `no_answer`, `held`) are told as failed, with what happened; with the bottle still in the hand the arm does not return to its start |

Not on checked paths, as before: the descent to a bottle and the lift after the close, the last centimetres of a
set-down, the rise after a release, the return to the start pose, and every move of a task's own skills.
""", encoding="utf-8")
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()  # noqa: E731
print(json.dumps({
    "edits": len(edits),
    "lines_before": (source / PACKAGE).read_text().count("\n"), "lines_after": text.count("\n"),
    "files": {str(p.relative_to(target)): {"source": digest(source / p.relative_to(target)), "derived": digest(p)} for p in sorted(target.rglob("*")) if p.is_file() and digest(source / p.relative_to(target)) != digest(p)},
    "unchanged_files": sum(1 for p in target.rglob("*") if p.is_file() and digest(source / p.relative_to(target)) == digest(p)),
}, indent=1))
