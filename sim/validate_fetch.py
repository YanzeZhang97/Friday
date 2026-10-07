"""Run real Fetch controls and RGB-D checks, with durable failure evidence."""

import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

CHECKS = ("assets", "fetch_load", "gpu_simulation", "base_forward", "base_turn",
          "arm_motion", "robot_rgb", "robot_depth", "visual_rendering", "artifacts", "clean_close")


def save_report(report, directory):
    temporary = directory / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    temporary.replace(directory / "report.json")
    lines = ["Fetch simulation validation", f"Status: {report['status']}",
             f"Environment: {report['environment']}", f"Control: {report['control_mode']}",
             f"Executed steps: {report['executed_steps']}", ""]
    lines.extend(f"{name}: {value['status']} — {value.get('detail', '')}" for name, value in report["checks"].items())
    lines += ["", "Full device, version, camera, action, and artifact evidence:", json.dumps(report, indent=2)]
    (directory / "report.txt").write_text("\n".join(lines) + "\n")


def command_output(command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    return dict(command=command, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)


def worker(args, report):
    directory = args.output_dir
    env = None
    active = None

    def start(name):
        nonlocal active
        active = name
        report["current_check"] = name
        save_report(report, directory)

    def check(name, success, detail):
        report["checks"][name] = dict(status="passed" if success else "failed", detail=detail)
        save_report(report, directory)
        if not success:
            raise RuntimeError(f"{name}: {detail}")

    try:
        start("assets")
        from prepare_assets import asset_root, verify_prepared
        manifest = verify_prepared()
        check("assets", True, f"Verified {len(manifest['files'])} asset checksums")
        import gymnasium as gym
        import imageio.v2 as imageio
        import numpy as np
        from PIL import Image
        import torch
        import mani_skill.envs  # noqa: F401: register official environments
        from mani_skill.agents.robots.fetch import Fetch
        from mani_skill.envs.tasks.tabletop.pick_cube import PickCubeEnv

        def array(value):
            return value.detach().cpu().numpy().copy()

        report["versions"] = {name: importlib.metadata.version(name) for name in
                              ("mani_skill", "sapien", "torch", "numpy", "gymnasium", "imageio", "imageio-ffmpeg", "mplib", "pytorch-kinematics")}
        report["versions"]["python"] = sys.version
        report["versions"]["torch_cuda"] = torch.version.cuda
        report["devices"] = dict(nvidia_smi=command_output(["nvidia-smi", "--query-gpu=name,uuid,driver_version,memory.total,memory.free", "--format=csv"]),
                                 selected_host_gpu=os.environ.get("SIM_SELECTED_GPU"),
                                 torch_cuda_available=torch.cuda.is_available())
        (directory / "pip-freeze.txt").write_text(command_output([sys.executable, "-m", "pip", "freeze", "--all"])["stdout"])
        for name in ("installed-packages.txt", "system-packages.txt", "physx-runtime.json"):
            source = Path("/opt/sim") / name
            if source.exists():
                (directory / name).write_bytes(source.read_bytes())
        start("fetch_load")
        if "fetch" not in PickCubeEnv.SUPPORTED_ROBOTS:
            raise RuntimeError("This PickCube version does not explicitly support Fetch")
        # Use a writable, persistent copy for SAPIEN's mesh cooking caches.
        Fetch.urdf_path = str(asset_root() / "fetch/fetch.urdf")
        Fetch.urdf_arm_ik_path = str(asset_root() / "fetch/fetch_torso_up.urdf")
        env = gym.make("PickCube-v1", robot_uids="fetch", num_envs=1,
                       obs_mode="rgb+depth", control_mode="pd_joint_pos", reward_mode="none",
                       sim_backend="physx_cuda:0" if args.sim_backend == "gpu" else "physx_cpu",
                       render_backend="sapien_cuda:0", render_mode="rgb_array",
                       sensor_configs=dict(width=256, height=256, far=20, shader_pack="minimal"),
                       robot_init_qpos_noise=0, max_episode_steps=300)
        obs, _ = env.reset(seed=42)
        base = env.unwrapped
        agent = base.agent
        joint_names = [joint.name for joint in agent.robot.get_active_joints()]
        report["joint_names"] = joint_names
        report["cameras"] = {config.uid: dict(mount_link=config.entity_uid, width=256, height=256, near=config.near, far=20)
                             for config in agent._sensor_configs}
        report["devices"].update(sim_device=str(base.device), render_device=str(base._render_device),
                                  gpu_sim_enabled=bool(base.gpu_sim_enabled))
        report["action_mapping"] = {key: list(value) for key, value in agent.controller.action_mapping.items()}
        check("fetch_load", agent.uid == "fetch", f"Loaded Fetch with {len(joint_names)} active joints and {list(report['cameras'])}")
        start("gpu_simulation")
        if args.sim_backend == "cpu":
            report["checks"]["gpu_simulation"] = dict(status="not verified", detail="Explicit CPU diagnostic run; does not satisfy GPU validation")
        else:
            check("gpu_simulation", base.gpu_sim_enabled and base.device.type == "cuda",
                  f"PhysX GPU simulation enabled={base.gpu_sim_enabled}, state device={base.device}")

        arm_indices = [joint_names.index(name) for name in agent.arm_joint_names]
        x_idx, y_idx, yaw_idx = [joint_names.index(name) for name in agent.base_joint_names]
        arm_target = array(agent.robot.get_qpos())[0, arm_indices]
        trajectory, frames = [], []

        def step(phase, velocity=(0.0, 0.0)):
            parts = {name: torch.zeros(controller.single_action_space.shape, device=base.device)
                     for name, controller in agent.controller.controllers.items()}
            parts["arm"] = torch.as_tensor(arm_target, device=base.device)
            parts["gripper"][:] = 0  # normalized midpoint; hold opening
            parts["base"] = torch.tensor(velocity, device=base.device)
            action = agent.controller.from_action_dict(parts)
            observation, _, _, truncated, _ = env.step(action)
            report["executed_steps"] += 1
            save_report(report, directory)
            if bool(truncated.any()):
                raise RuntimeError("Unexpected episode time limit during motion checks")
            state = array(agent.robot.get_qpos())[0]
            if not np.isfinite(state).all():
                raise RuntimeError("Simulation produced non-finite joint state")
            trajectory.append(dict(step=report["executed_steps"], phase=phase, qpos=state.tolist(), action=array(action).tolist()))
            views = [array(observation["sensor_data"][name]["rgb"])[0] for name in ("base_camera", "fetch_head", "fetch_hand")]
            frames.append(np.concatenate(views, axis=1))
            return observation, state

        # All measured motion follows env.step(action); no robot pose/qpos assignments.
        start("base_forward")
        for _ in range(10):
            obs, before = step("settle")
        initial_obs = obs
        start("base_forward")
        for _ in range(12):
            obs, after = step("forward", (0.04, 0.0))
        delta = after[[x_idx, y_idx]] - before[[x_idx, y_idx]]
        distance = float(delta @ np.array([np.cos(before[yaw_idx]), np.sin(before[yaw_idx])]))
        report["forward_motion"] = dict(before=before.tolist(), after=after.tolist(), forward_metres=distance)
        check("base_forward", distance > 0.003, f"Forward displacement={distance:.6f} m (threshold 0.003 m)")
        for _ in range(5):
            obs, before = step("stop")
        start("base_turn")
        for _ in range(15):
            obs, after = step("turn", (0.0, 0.08))
        angle = float(np.arctan2(np.sin(after[yaw_idx] - before[yaw_idx]), np.cos(after[yaw_idx] - before[yaw_idx])))
        report["turn_motion"] = dict(before=before.tolist(), after=after.tolist(), yaw_radians=angle)
        check("base_turn", angle > 0.03, f"Yaw change={angle:.6f} rad (threshold 0.03 rad)")
        for _ in range(5):
            obs, before = step("stop")
        start("arm_motion")
        arm_target = before[arm_indices].copy()
        arm_target[0] += 0.08
        for _ in range(20):
            obs, after = step("arm")
        motion = float(after[arm_indices[0]] - before[arm_indices[0]])
        error = float(abs(after[arm_indices[0]] - arm_target[0]))
        report["arm_motion"] = dict(joint=agent.arm_joint_names[0], before=before.tolist(), after=after.tolist(), target=arm_target.tolist(), delta_radians=motion, target_error=error)
        check("arm_motion", motion > 0.02 and error < 0.04, f"Shoulder motion={motion:.6f} rad, target error={error:.6f} rad")

        report["camera_measurements"] = {}
        report["output_files"] = []
        start("robot_rgb")
        rgb_ok, depth_ok = True, True
        for name in report["cameras"]:
            rgb = array(initial_obs["sensor_data"][name]["rgb"])[0]
            depth = array(initial_obs["sensor_data"][name]["depth"])[0]
            luminance = rgb.astype(float).mean(axis=-1)
            contrast = float(np.percentile(luminance, 95) - np.percentile(luminance, 5))
            valid = np.isfinite(depth) & (depth > 10) & (depth < 19900)
            fraction = float(valid.mean())
            spread = float(np.ptp(np.percentile(depth[valid], [10, 90]))) if valid.any() else 0
            rgb_ok &= rgb.dtype == np.uint8 and rgb.shape == (256, 256, 3) and contrast > 10
            depth_ok &= fraction > 0.05 and spread > 1
            report["camera_measurements"][name] = dict(rgb_shape=list(rgb.shape), rgb_dtype=str(rgb.dtype),
                luminance_p95_minus_p5=contrast, depth_shape=list(depth.shape), depth_dtype=str(depth.dtype),
                depth_unit="millimetres", valid_depth_fraction=fraction, depth_p90_minus_p10_mm=spread)
            Image.fromarray(rgb).save(directory / f"{name}_rgb.png")
            np.save(directory / f"{name}_depth_mm.npy", depth)
            report["output_files"] += [str(directory / f"{name}_rgb.png"), str(directory / f"{name}_depth_mm.npy")]
        check("robot_rgb", bool(rgb_ok), "Both mounted cameras must have spatial image contrast >10/255")
        start("robot_depth")
        check("robot_depth", bool(depth_ok), "Both mounted cameras must have >5% valid depth and >1 mm depth spread")
        start("visual_rendering")
        check("visual_rendering", bool(rgb_ok and depth_ok and base._render_device.is_cuda()),
              "Vulkan GPU rendering produced meaningful RGB-D from Fetch head and hand cameras")
        start("artifacts")
        video = directory / "fetch_validation.mp4"
        imageio.mimwrite(video, frames, fps=base.control_freq, codec="libx264", quality=7, macro_block_size=16)
        reader = imageio.get_reader(video)
        decoded_frames = reader.count_frames()
        first = reader.get_data(0)
        reader.close()
        (directory / "trajectory.json").write_text(json.dumps(trajectory, indent=2) + "\n")
        report["output_files"] += [str(video), str(directory / "trajectory.json")]
        report["video"] = dict(frames=decoded_frames, fps=base.control_freq, shape=list(first.shape),
                               panels=["base_camera", "fetch_head", "fetch_hand"])
        check("artifacts", decoded_frames == report["executed_steps"] and all(Path(p).stat().st_size > 0 for p in report["output_files"]),
              f"Saved RGB, raw depth, trajectory, and decoded {decoded_frames} video frames")
        report["status"] = "passed" if args.sim_backend == "gpu" else "partial (CPU diagnostic)"
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()
        if active and report["checks"][active]["status"] == "not verified":
            report["checks"][active] = dict(status="failed", detail=report["error"])
        traceback.print_exc()
    finally:
        if env is not None:
            try:
                env.close()
                report["checks"]["clean_close"] = dict(status="passed", detail="env.close() returned cleanly")
            except Exception as exc:
                report["checks"]["clean_close"] = dict(status="failed", detail=str(exc))
                report["status"] = "failed"
        report.pop("current_check", None)
        save_report(report, directory)
    return 0 if report["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("/outputs") / ("fetch-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")))
    parser.add_argument("--sim-backend", choices=("gpu", "cpu"), default="gpu")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    if args.worker:
        return worker(args, json.loads((args.output_dir / "report.json").read_text()))
    args.output_dir.mkdir(parents=True, exist_ok=False)
    report = dict(status="running", timestamp=datetime.now(timezone.utc).isoformat(), environment="PickCube-v1",
                  control_mode="pd_joint_pos", requested_sim_backend=args.sim_backend, executed_steps=0,
                  platform=platform.platform(), checks={name: dict(status="not verified") for name in CHECKS})
    save_report(report, args.output_dir)
    print(f"Validation evidence: {args.output_dir}", flush=True)
    try:
        with (args.output_dir / "runtime.log").open("w") as log:
            result = subprocess.run([sys.executable, __file__, "--worker", "--sim-backend", args.sim_backend,
                                     "--output-dir", str(args.output_dir)], stdout=log, stderr=subprocess.STDOUT, timeout=240)
            returncode = result.returncode
    except subprocess.TimeoutExpired:
        returncode = 124
    report = json.loads((args.output_dir / "report.json").read_text())
    if returncode != 0 or report["status"] == "running":
        report["status"] = "failed"
        report.setdefault("error", f"Worker exited with code {returncode}; see runtime.log (124 means timeout)")
        current = report.pop("current_check", None)
        if current and report["checks"][current]["status"] == "not verified":
            report["checks"][current] = dict(status="failed", detail=report["error"])
    report["worker_exit_code"] = returncode
    save_report(report, args.output_dir)
    print((args.output_dir / "report.txt").read_text())
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
