"""CPU-only kinematic check (no rendering, no scene, no services, no GPU).

Question: at the joint configuration where the open-middle-drawer example stalled,
and at the configuration the trajectory asked for, do the robot's own links touch?
Reads one run directory's trace; builds robosuite's Panda arm + gripper alone.
"""
import json, os, sys
import numpy as np
import mujoco
from robosuite.models import MujocoWorldBase
from robosuite.models.robots import Panda
from robosuite.models.grippers import gripper_factory

run = sys.argv[1]
call = sys.argv[2]
root = os.path.join(run, "trace", "calls", call)
i = json.load(open(os.path.join(root, "input.json")))
o = json.load(open(os.path.join(root, "output.json")))
def arr(ref):
    if "$array_inline" in ref:
        return np.array(ref["$array_inline"], dtype=float)
    return np.load(os.path.join(run, ref["$array"]), allow_pickle=False)
traj = arr(i["args"][0]["joint_positions"])
rs = o["final_observation"]["robot_state"]
cur = np.array(rs["joint_positions"]["primary"]["$array_inline"], dtype=float)
print("robot_state keys:", list(rs.keys()))
grip = None
for k in rs:
    if "gripper" in k:
        print("  ", k, "=", json.dumps(rs[k])[:200])

world = MujocoWorldBase()
robot = Panda()
gripper = gripper_factory("PandaGripper")
robot.add_gripper(gripper)
world.merge(robot)
model = world.get_model(mode="mujoco")
data = mujoco.MjData(model)
print("model: nq", model.nq, "ngeom", model.ngeom, "| joints:", [mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, j) for j in range(model.njnt)])

def contacts(q, finger=0.04, label=""):
    data.qpos[:] = 0.0
    data.qpos[:7] = q
    if model.nq >= 9:
        data.qpos[7] = finger
        data.qpos[8] = -finger
    mujoco.mj_forward(model, data)
    out = []
    for k in range(data.ncon):
        c = data.contact[k]
        g1 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1)
        g2 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2)
        b1 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, model.geom_bodyid[c.geom1])
        b2 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, model.geom_bodyid[c.geom2])
        out.append((float(c.dist), b1, b2, g1, g2))
    return out

for label, q in (("first waypoint (start of the rotation)", traj[0]), ("where the arm stopped", cur), ("last waypoint (the target)", traj[-1])):
    cs = contacts(q)
    print("--", label, "| contacts:", len(cs))
    for dist, b1, b2, g1, g2 in sorted(cs)[:6]:
        print("     dist %+.4f m | %s <-> %s | geoms %s / %s" % (dist, b1, b2, g1, g2))

# along the commanded trajectory: first waypoint with a self-contact
first = None
for w in range(traj.shape[0]):
    cs = contacts(traj[w])
    if cs and first is None:
        first = w
    if cs:
        d = min(c[0] for c in cs)
        print("   waypoint %2d: %d contact(s), deepest %+.4f m, %s <-> %s" % (w, len(cs), d, sorted(cs)[0][1], sorted(cs)[0][2]))
print("first waypoint with a self-contact:", first, "of", traj.shape[0])
