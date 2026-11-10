"""CPU-only follow-up to controllaw_check.py (no rendering, no GPU, no services, no LIBERO scene).

(a) Does the planner rule recorded in the trace (joint interpolation, at most 0.05 rad per
    waypoint) regenerate the recorded waypoints?
(b) How much joint travel fits into one call?  Scale the recorded move and replay.
(c) After the timeout, does the same target asked again finish the move?
"""
import glob, json, math, os, sys
import numpy as np
import robosuite as suite
from robosuite.controllers import load_controller_config

TOL, MAX_PER_WP, HZ, STEP = 0.01, 120, 20.0, 0.05

def arr(run, ref):
    if "$array_inline" in ref:
        return np.array(ref["$array_inline"], dtype=float)
    return np.load(os.path.join(run, ref["$array"]), allow_pickle=False)

cfg = load_controller_config(default_controller="JOINT_POSITION")
env = suite.make("Lift", robots="Panda", controller_configs=cfg, has_renderer=False,
                 has_offscreen_renderer=False, use_camera_obs=False, control_freq=HZ,
                 ignore_done=True, horizon=10**6, initialization_noise=None)
low, high = env.action_spec

def joints():
    return np.array(env.sim.data.qpos[env.robots[0]._ref_joint_pos_indexes], dtype=float)
def vels():
    return np.array(env.sim.data.qvel[env.robots[0]._ref_joint_vel_indexes], dtype=float)
def set_arm(q, qd=None):
    env.reset()
    robot, sim = env.robots[0], env.sim
    sim.data.qpos[robot._ref_joint_pos_indexes] = q
    sim.data.qvel[robot._ref_joint_vel_indexes] = 0.0 if qd is None else qd
    sim.forward()
    robot.controller.update(force=True)
    robot.controller.reset_goal()
def step_to(target):
    act = np.zeros(env.action_dim)
    act[:7] = (target - joints()) * HZ
    act[-1] = -1.0
    env.step(np.clip(act, low, high))
def plan(q_from, q_to):
    d = q_to - q_from
    n = max(1, int(math.ceil(float(np.max(np.abs(d))) / STEP)))
    return np.array([q_from + d * (k / n) for k in range(1, n + 1)])
def execute(traj):
    """The adapter's loop, from the simulator's current state."""
    for w in range(traj.shape[0]):
        step_to(traj[w])
    steps = traj.shape[0]
    err = float(np.max(np.abs(joints() - traj[-1])))
    for _ in range(MAX_PER_WP - 1):
        if err <= TOL:
            break
        step_to(traj[-1]); steps += 1
        err = float(np.max(np.abs(joints() - traj[-1])))
    return steps, err

np.set_printoptions(precision=3, suppress=True, linewidth=200)
base = sys.argv[1]
for seed in ("0001", "0002", "0003"):
    run = glob.glob(os.path.join(base, seed, "run-*"))[0]
    c10 = json.load(open(os.path.join(run, "trace/calls/call-000010-execute-trajectory/output.json")))
    i14 = json.load(open(os.path.join(run, "trace/calls/call-000014-execute-trajectory/input.json")))
    rs = c10["final_observation"]["robot_state"]
    q0, qd0 = arr(run, rs["joint_positions"]["primary"]), arr(run, rs["joint_velocities"]["primary"])
    traj = arr(run, i14["args"][0]["joint_positions"])
    regen = plan(q0, traj[-1])
    same = regen.shape == traj.shape
    print("\n===== seed", seed)
    print("(a) planner rule regenerates the recorded waypoints:", same, "| waypoints", regen.shape[0], "vs", traj.shape[0],
          "| largest difference %.5f rad" % (float(np.max(np.abs(regen - traj))) if same else float("nan")))
    print("(b) the same move shortened to a fraction of its length (start state as recorded):")
    full = traj[-1] - q0
    for a in (0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.00):
        set_arm(q0, qd0)
        t = plan(q0, q0 + a * full)
        steps, err = execute(t)
        print("     fraction %.2f | largest joint travel %.3f rad | waypoints %2d | steps %3d of %3d | %s (max error %.4f)" % (
            a, float(np.max(np.abs(a * full))), t.shape[0], steps, t.shape[0] + MAX_PER_WP - 1, "converged" if err <= TOL else "TIMEOUT", err))
    print("(c) the full move, then the same target asked a second time from where the arm is:")
    set_arm(q0, qd0)
    steps, err = execute(traj)
    print("     first call : steps %d, max error %.4f, largest |velocity| at the end %.3f rad/s -> %s" % (steps, err, float(np.max(np.abs(vels()))), "converged" if err <= TOL else "TIMEOUT"))
    t2 = plan(joints(), traj[-1])
    steps2, err2 = execute(t2)
    print("     second call: waypoints %d, steps %d, max error %.4f -> %s" % (t2.shape[0], steps2, err2, "converged" if err2 <= TOL else "TIMEOUT"))
