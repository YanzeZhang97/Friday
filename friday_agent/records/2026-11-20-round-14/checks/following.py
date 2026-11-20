"""Does the arm follow a path the checking planner validated, or only arrive at its end? (round 14; public records only)

usage: following.py RUN_ROOT RUN [RUN ...]     RUN_ROOT: the run root; RUN: a run whose public record is RUN_ROOT/public/RUN

For every trajectory the planner that checks collisions issued and the program sent, from the rows of the public
record alone (the answer of the planner with its waypoints; the request and the sending of the trajectory; the
measured joint angles and the commanded target of every control step):

  sent_in / planned    the control steps the trajectory was sent in, and the waypoints the planner returned (framework
                       0.19.0 sent the planner's waypoints one per control step; 0.19.1 sends the paced path)
  from the path        the largest distance, over the control steps of the move, of the measured configuration from the
                       path the planner returned (the straight pieces through its waypoints from the measured start,
                       densely sampled; the largest of the seven joints), and the same for the first six joints
  behind               the largest distance of a measured joint from the target it was sent at that step
  largest step asked   the largest change of a commanded joint between two control steps
  from the end         how far the arm was from the last waypoint when the call ended

This is the reading R0 of the round's readiness (line: 0.02 rad). No file of the host is opened.
"""
import json
import sys
from pathlib import Path

import numpy as np


def array(pub, node):
    a = node["$array"]
    if "data" in a:
        return np.asarray(a["data"], dtype=float).reshape(a["shape"])
    with np.load(pub / a["file"]) as z:
        return np.asarray(z[a["key"]], dtype=float)


def following(pub):
    plans, rows, steps, asked = [], [], {}, {}
    with open(pub / "record.jsonl") as f:
        for line in f:
            if not any(word in line for word in ('"plan_to_pose"', '"motion_plan"', '"motion_execution"', '"record": "step"', '"record": "reset"')):
                continue
            row = json.loads(line)
            if row.get("record") == "reset" and "observation" in row:
                steps[0] = (np.full(7, np.nan), np.asarray(row["observation"]["robot_state"]["joint_positions"]["primary"]["$array"]["data"], dtype=float))
            elif row.get("event") == "provider_call" and row.get("method") == "plan_to_pose" and (row.get("result") or {}).get("ok"):
                plans.append((row["step_index"], array(pub, row["result"]["trajectory"]["joint_positions"])))
            elif row.get("event") == "motion_plan" and row.get("trajectory_sha256"):
                asked[row["trajectory_sha256"]] = row
            elif row.get("event") == "motion_execution" and row.get("issued") and row.get("collision_aware"):
                rows.append(row)
            elif row.get("record") == "step":
                state = row["observation"]["robot_state"]
                steps[row["step_index"]] = (np.asarray(row["command"].get("joint_target") or [np.nan] * 7, dtype=float), np.asarray(state["joint_positions"]["primary"]["$array"]["data"], dtype=float))
    out = []
    for m in rows:
        end, n = m["step_index"], m["steps"]
        first = end - n + 1
        request = asked.get(m["trajectory_sha256"]) or {}
        count = request.get("planned_waypoints") or m["waypoints"]
        candidates = [q for at, q in plans if len(q) == count and at <= first]
        item = {"steps": [first, end], "sent_in": m["waypoints"], "planned": count, "outcome": m["outcome"], "error": m.get("error_code"), "carried": request.get("carried"), "not_sent": m.get("waypoints_not_sent")}
        index = [k for k in range(first, end + 1) if k in steps]
        if not candidates or not index or (first - 1) not in steps:
            out.append(dict(item, unread=True))
            continue
        q = np.vstack([steps[first - 1][1], candidates[-1]])
        dense = np.concatenate([np.linspace(q[i], q[i + 1], 24, endpoint=False) for i in range(len(q) - 1)] + [q[-1:]])
        measured = np.array([steps[k][1] for k in index])
        commanded = np.array([steps[k][0] for k in index])
        all_seven = np.array([np.abs(dense - x).max(axis=1).min() for x in measured])
        first_six = np.array([np.abs(dense[:, :6] - x[:6]).max(axis=1).min() for x in measured])
        out.append(dict(item, from_path=round(float(all_seven.max()), 4), at_step=index[int(all_seven.argmax())], from_path_first_six=round(float(first_six.max()), 4),
                        behind=round(float(np.nanmax(np.abs(measured - commanded))), 4),
                        largest_step_asked=round(float(np.abs(np.diff(np.vstack([steps[first - 1][1], commanded]), axis=0)).max()), 4),
                        from_the_end=round(float(np.abs(measured[-1] - q[-1]).max()), 4)))
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    worst = None
    for run in sys.argv[2:]:
        found = following(root / "public" / run)
        print(run, "checked trajectories sent:", len(found))
        for item in found:
            print("  ", item)
            if "from_path" in item:
                worst = item["from_path"] if worst is None else max(worst, item["from_path"])
    print("furthest from a planned path over these runs:", worst, "rad")
