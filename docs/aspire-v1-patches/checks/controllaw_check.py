"""CPU-only check of the adapter's control law (no rendering, no GPU, no services, no LIBERO scene).

Question: does the control law alone -- robosuite's default JOINT_POSITION controller
(delta goal, clip 0.05 rad per step, kp 50, critically damped) driven by the adapter's
action rule (action = (target - current) * 20 Hz, clipped to [-1, 1]) and the adapter's
step budget (one step per waypoint, then at most 119 more on the last waypoint, stop at
0.01 rad) -- reproduce what the recorded runs show?  Arm = robosuite's Panda + PandaGripper,
the same robot XML, damping and mount LIBERO's MountedPanda uses, in robosuite's Lift scene.
Reads recorded traces only; writes nothing.
"""
import glob, json, os, sys
import numpy as np
import robosuite as suite
from robosuite.controllers import load_controller_config

TOL, MAX_PER_WP, HZ = 0.01, 120, 20.0

def arr(run, ref):
    if "$array_inline" in ref:
        return np.array(ref["$array_inline"], dtype=float)
    return np.load(os.path.join(run, ref["$array"]), allow_pickle=False)

def load(run, call):
    root = os.path.join(run, "trace", "calls", call)
    i = json.load(open(os.path.join(root, "input.json")))
    o = json.load(open(os.path.join(root, "output.json")))
    traj = arr(run, i["args"][0]["joint_positions"])
    rs = o["final_observation"]["robot_state"]
    end = arr(run, rs["joint_positions"]["primary"])
    endv = arr(run, rs["joint_velocities"]["primary"])
    return traj, end, o.get("steps_executed"), (o.get("error") or {}).get("code"), endv

cfg = load_controller_config(default_controller="JOINT_POSITION")
print("controller config:", {k: cfg[k] for k in ("type", "kp", "damping_ratio", "output_max", "output_min", "input_max", "input_min", "interpolation")})
env = suite.make("Lift", robots="Panda", controller_configs=cfg, has_renderer=False,
                 has_offscreen_renderer=False, use_camera_obs=False, control_freq=HZ,
                 ignore_done=True, horizon=10**6, initialization_noise=None)
low, high = env.action_spec

def set_arm(q, qd=None):
    env.reset()
    robot, sim = env.robots[0], env.sim
    sim.data.qpos[robot._ref_joint_pos_indexes] = q
    sim.data.qvel[robot._ref_joint_vel_indexes] = 0.0 if qd is None else qd
    sim.forward()
    robot.controller.update(force=True)
    robot.controller.reset_goal()

def joints():
    return np.array(env.sim.data.qpos[env.robots[0]._ref_joint_pos_indexes], dtype=float)

def foreign_contacts():
    """Contacts between the robot (arm, mount, gripper) and anything that is not the robot."""
    sim = env.sim
    m = sim.model
    names = []
    for k in range(sim.data.ncon):
        c = sim.data.contact[k]
        n1, n2 = m.geom_id2name(c.geom1) or "", m.geom_id2name(c.geom2) or ""
        r1 = n1.startswith(("robot0", "gripper0", "mount0"))
        r2 = n2.startswith(("robot0", "gripper0", "mount0"))
        if r1 != r2:
            names.append((n1, n2))
    return names

def step_to(target):
    act = np.zeros(env.action_dim)
    act[:7] = (target - joints()) * HZ
    act[-1] = -1.0  # gripper open
    env.step(np.clip(act, low, high))

def run_like_adapter(traj, q0, extra_budget=0, qd0=None):
    """Replays the adapter's loop. extra_budget > 0 lets the final hold run longer (diagnosis only)."""
    set_arm(q0, qd0)
    hist, touched = [joints()], set()
    for w in range(traj.shape[0]):
        step_to(traj[w]); hist.append(joints()); touched.update(foreign_contacts())
    steps = traj.shape[0]
    err = float(np.max(np.abs(joints() - traj[-1])))
    for _ in range(MAX_PER_WP - 1 + extra_budget):
        if err <= TOL:
            break
        step_to(traj[-1]); hist.append(joints()); touched.update(foreign_contacts())
        steps += 1
        err = float(np.max(np.abs(joints() - traj[-1])))
    return steps, err, np.array(hist), touched

np.set_printoptions(precision=3, suppress=True, linewidth=200)
base = sys.argv[1]
for seed in ("0001", "0002", "0003"):
    run = glob.glob(os.path.join(base, seed, "run-*"))[0]
    t_ok, end_ok, n_ok, code_ok, endv_ok = load(run, "call-000010-execute-trajectory")
    t_bad, end_bad, n_bad, code_bad, endv_bad = load(run, "call-000014-execute-trajectory")
    st = json.load(open(os.path.join(run, "trace", "calls", "call-000005-get-robot-state", "output.json")))
    q_init, qd_init = arr(run, st["joint_positions"]["primary"]), arr(run, st["joint_velocities"]["primary"])
    print("\n===== seed", seed)
    # (1) the move that succeeded in the record
    s, e, h, touched = run_like_adapter(t_ok, q_init, qd0=qd_init)
    print("   first move, end state: largest difference replay vs record %.4f rad" % float(np.max(np.abs(h[-1] - end_ok))))
    print("first move  : recorded", n_ok, "steps,", code_ok or "ok", "| replay", s, "steps, final max error %.4f" % e,
          "| waypoints", t_ok.shape[0], "| largest joint travel %.3f rad" % float(np.max(np.abs(t_ok[-1] - t_ok[0]))),
          "| foreign contacts", len(touched))
    print("   plan starts at the arm's state? max |first waypoint of move 2 - recorded end of move 1| = %.4f rad" % float(np.max(np.abs(t_bad[0] - end_ok))))
    # (2) the move that timed out in the record
    travel = t_bad[-1] - end_ok
    s, e, h, touched = run_like_adapter(t_bad, end_ok, qd0=endv_ok)
    print("   velocity at the timeout, recorded run     :", endv_bad)
    print("   velocity at the timeout, control law alone:", np.array(env.sim.data.qvel[env.robots[0]._ref_joint_vel_indexes]))
    res_sim = h[-1] - t_bad[-1]
    res_rec = end_bad - t_bad[-1]
    print("second move : recorded", n_bad, "steps,", code_bad, "| replay", s, "steps, final max error %.4f" % e, "| waypoints", t_bad.shape[0], "| foreign contacts", len(touched), sorted(touched)[:3])
    print("   requested travel per joint :", travel)
    print("   residual, recorded run     :", res_rec)
    print("   residual, control law alone:", res_sim)
    print("   largest difference between the two residuals: %.4f rad" % float(np.max(np.abs(res_sim - res_rec))))
    # speed while the command is saturated (error above 0.05 rad): rad/s over the hold phase
    hold = h[t_bad.shape[0]:]
    sat = np.abs(hold[:-1] - t_bad[-1]) > 0.05
    v = np.abs(np.diff(hold, axis=0)) * HZ
    vs = [float(np.median(v[sat[:, j], j])) if sat[:, j].sum() > 5 else float("nan") for j in range(7)]
    print("   joint speed while still more than 0.05 rad away (rad/s, median):", np.array(vs))
    print("   average speed needed to finish inside the budget (rad/s)        :", np.abs(travel) / (s / HZ))
    # (3) same replay, but let the final hold run on: does it converge, and when?
    s2, e2, h2, touched2 = run_like_adapter(t_bad, end_ok, extra_budget=400, qd0=endv_ok)
    print("   with the hold allowed to run on: converges after", s2, "steps (budget was", t_bad.shape[0] + MAX_PER_WP - 1, "), final max error %.4f" % e2, "| foreign contacts", len(touched2))
