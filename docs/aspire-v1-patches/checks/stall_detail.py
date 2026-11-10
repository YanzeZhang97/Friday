"""For named trajectory calls of one recorded run: how far from the target the arm stopped,
how fast it was still moving, and how far the stopped pose and the target pose are from the
Panda's joint limits (limits read from robosuite's Panda model; reads the trace only).
No simulator stepping, no GPU, no services; writes nothing.

Usage: stall_detail.py <run directory> <call name> [<call name> ...]
"""
import json, os, sys
import numpy as np
import mujoco
from robosuite.models import MujocoWorldBase
from robosuite.models.robots import Panda
run = sys.argv[1]
def arr(ref):
    if "$array_inline" in ref:
        return np.array(ref["$array_inline"], dtype=float)
    return np.load(os.path.join(run, ref["$array"]), allow_pickle=False)
world = MujocoWorldBase(); world.merge(Panda()); model = world.get_model(mode="mujoco")
lim = np.array([model.jnt_range[j] for j in range(7)])
np.set_printoptions(precision=3, suppress=True, linewidth=200)
print("joint limits low :", lim[:, 0]); print("joint limits high:", lim[:, 1])
for call in sys.argv[2:]:
    root = os.path.join(run, "trace", "calls", call)
    i = json.load(open(os.path.join(root, "input.json"))); o = json.load(open(os.path.join(root, "output.json")))
    traj = arr(i["args"][0]["joint_positions"]); rs = o["final_observation"]["robot_state"]
    cur = arr(rs["joint_positions"]["primary"]); vel = arr(rs["joint_velocities"]["primary"])
    print("==", call, "| waypoints", traj.shape[0], "| steps", o.get("steps_executed"))
    print("   target - where it stopped :", traj[-1] - cur)
    print("   velocity                  :", vel)
    print("   margin to the nearer limit, stopped pose:", np.minimum(cur - lim[:, 0], lim[:, 1] - cur))
    print("   margin to the nearer limit, target pose :", np.minimum(traj[-1] - lim[:, 0], lim[:, 1] - traj[-1]))
    g = rs.get("gripper_positions")
    print("   gripper:", json.dumps(g)[:160])
