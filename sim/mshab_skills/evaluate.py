"""Evaluate selected native skills, retaining every sampled success and failure."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback


def plain(value):
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    if hasattr(value, "detach"):
        return value.detach().cpu().tolist()
    if hasattr(value, "tolist"):
        return value.tolist()
    return value


def write(report, output):
    temporary = output / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    temporary.replace(output / "report.json")
    (output / "report.txt").write_text(
        "ManiSkill-HAB native skill evaluation\n" +
        f"Execution: {report['execution']}\nSkill: {report['skill']}\n" +
        f"Steps: {report['steps']}\n" +
        "Small training-split sample; not a benchmark reproduction.\n\n" + json.dumps(report, indent=2) + "\n")


def worker(args):
    report = json.loads((args.output / "report.json").read_text())
    native = None
    try:
        from .adapter import NativeSkill
        import torch
        import imageio.v2 as imageio
        report["versions"] = {key: importlib.metadata.version(key) for key in
                              ("mani_skill", "sapien", "mshab", "torch", "numpy", "gymnasium")}
        report["versions"]["python"] = sys.version
        report["commits"] = Path("/opt/sim/mshab-commits.txt").read_text().splitlines()
        report["gpu"] = subprocess.run(["nvidia-smi", "--query-gpu=name,uuid,driver_version,memory.free", "--format=csv"], text=True, capture_output=True, check=True).stdout
        report["host_gpu_selection"] = os.environ.get("SIM_SELECTED_GPU")
        (args.output / "installed-packages.txt").write_text(Path("/opt/sim/mshab-installed-packages.txt").read_text())
        write(report, args.output)
        native = NativeSkill(args.skill, target=args.target, num_envs=args.num_envs, seed=args.seed, video_dir=args.output / "videos")
        base = native.env.unwrapped
        report.update(gpu_simulation=bool(base.gpu_sim_enabled), policy_device=str(native.device),
                      checkpoint=str(native.checkpoint), checkpoint_sha256=native.checkpoint_sha256,
                      resolved_config=native.resolved_config, checkpoint_eval_config=native.checkpoint_config["eval_env"],
                      criteria=asdict(base.task_cfgs[args.skill]), action_shape=list(native.action_space.shape),
                      action_low=native.action_space.low.tolist(), action_high=native.action_space.high.tolist(),
                      action_mapping={key: list(value) for key, value in base.agent.controller.action_mapping.items()},
                      scenes=[base.scene_builder.build_configs[index] for index in base.build_config_idxs],
                      observations={"state": list(native.observation["state"].shape),
                                    "pixels": {key: list(value.shape) for key, value in native.observation["pixels"].items()}},
                      algorithm=native.algorithm, task=native.task, target=native.target,
                      native_horizon=native.resolved_config["max_episode_steps"],
                      continuous_task=native.resolved_config["continuous_task"], episodes=[])
        horizon = report["native_horizon"]
        target_episodes = args.num_envs * args.batches
        write(report, args.output)
        def task_metadata():
            return dict(task_uids=list(base.task_plan[0].composite_subtask_uids),
                        spawn_selection_idxs=plain(base.spawn_selection_idxs))
        episode_metadata = task_metadata()
        with (args.output / "steps.jsonl").open("w") as log:
            for index in range(horizon * args.batches):
                obs, reward, terminated, truncated, info, action = native.step()
                report["steps"] += 1
                terminal = info.get("final_info", info)
                metrics = {key: plain(terminal[key]) for key in (
                    "success", "fail", "is_grasped", "obj_at_goal", "ee_rest", "robot_rest", "is_static",
                    "cumulative_force_within_limit", "robot_force", "robot_cumulative_force",
                    "articulation_open", "articulation_closed", "handle_active_joint_qpos", "handle_active_joint_qmin", "handle_active_joint_qmax", "distance_from_goal",
                    "navigated_close", "oriented_correctly", "closed_with_ee_near_handle") if key in terminal}
                log.write(json.dumps(dict(step=index + 1, action=plain(action), reward=plain(reward), metrics=metrics)) + "\n")
                if "episode" in info:
                    stats = plain(info["episode"])
                    for env_index in torch.where(info["_episode"])[0].tolist():
                        length = int(stats["l"][env_index])
                        if not 1 <= length <= horizon or (report["continuous_task"] and length != horizon):
                            raise RuntimeError(f"Unexpected native episode length: {length}, horizon {horizon}")
                        report["episodes"].append(dict(index=len(report["episodes"]), env_index=env_index,
                            scene=report["scenes"][env_index], task_uid=episode_metadata["task_uids"][env_index],
                            spawn_selection_idx=episode_metadata["spawn_selection_idxs"][env_index], steps=length,
                            terminated=bool(terminated[env_index]), truncated=bool(truncated[env_index]),
                            success_once=bool(stats["s_o"][env_index]), success_at_end=bool(stats["s_e"][env_index]),
                            reward_sum=stats["r"][env_index], final_metrics={key: value[env_index] for key, value in metrics.items()}))
                    episode_metadata = task_metadata()
                if (index + 1) % 20 == 0:
                    log.flush()
                    write(report, args.output)
                    print(f"{args.skill}: {index + 1}/{horizon * args.batches} maximum control steps", flush=True)
                if len(report["episodes"]) >= target_episodes:
                    break
        if len(report["episodes"]) != args.num_envs * args.batches:
            raise RuntimeError("Episode accounting mismatch")
        native.close()
        native = None
        report["clean_close"] = True
        report["videos"] = []
        for video in sorted((args.output / "videos").glob("*.mp4")):
            reader = imageio.get_reader(video)
            count = reader.count_frames()
            shape = list(reader.get_data(0).shape)
            reader.close()
            if count <= 1:
                raise RuntimeError(f"Empty video: {video}, {count} frames")
            report["videos"].append(dict(path=str(video), frames=count, shape=shape))
        expected_frames = ([horizon + 1] * args.batches if report["continuous_task"]
                           else [episode["steps"] + 1 for episode in report["episodes"]])
        if sorted(video["frames"] for video in report["videos"]) != sorted(expected_frames):
            raise RuntimeError(f"Video lengths do not match complete native episodes: expected {expected_frames}")
        report["success_once_count"] = sum(item["success_once"] for item in report["episodes"])
        report["success_at_end_count"] = sum(item["success_at_end"] for item in report["episodes"])
        report["episode_count"] = len(report["episodes"])
        report["execution"] = "completed"
    except BaseException as exc:
        report["execution"] = "error"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()
        traceback.print_exc()
    finally:
        if native is not None:
            try:
                native.close()
                report["clean_close"] = True
            except Exception as exc:
                report["close_error"] = str(exc)
        write(report, args.output)
    return 0 if report["execution"] == "completed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", choices=("pick", "place", "open", "close", "navigate"))
    parser.add_argument("--target", choices=("all", "fridge", "kitchen_counter"))
    parser.add_argument("--num-envs", type=int)
    parser.add_argument("--batches", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.num_envs is None:
        args.num_envs = 1 if args.skill == "navigate" else 3
    if args.skill == "navigate" and args.num_envs != 1:
        parser.error("Navigate requires num-envs=1 to preserve frame history on native early termination")
    if args.num_envs < 1 or args.batches < 1:
        parser.error("num-envs and batches must be positive")
    if args.output is None:
        args.output = Path("/outputs/mshab") / (args.skill + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    args.output = args.output.resolve()
    if args.worker:
        return worker(args)
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(execution="running", skill=args.skill, steps=0, clean_close="not verified",
                  timestamp=datetime.now(timezone.utc).isoformat(), seed=args.seed,
                  sample=dict(task="set_table" if args.skill in ("open", "close") else "tidy_house",
                              target=args.target, split="train", num_envs=args.num_envs, batches=args.batches),
                  not_tested=["full published benchmark", "validation split", "task chaining", "other checkpoint variants", "arbitrary scenes or language goals"])
    write(report, args.output)
    print(f"Evidence: {args.output}", flush=True)
    command = [sys.executable, "-m", "mshab_skills.evaluate", args.skill, "--worker", "--num-envs", str(args.num_envs),
               "--batches", str(args.batches), "--seed", str(args.seed), "--output", str(args.output)]
    if args.target:
        command += ["--target", args.target]
    with (args.output / "runtime.log").open("w") as log:
        try:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=3600)
            code = result.returncode
        except subprocess.TimeoutExpired:
            code = 124
    report = json.loads((args.output / "report.json").read_text())
    report["worker_exit_code"] = code
    if code != 0 or report["execution"] != "completed":
        report["execution"] = "error"
        report.setdefault("error", f"Native process exited with code {code}; see runtime.log")
    write(report, args.output)
    print((args.output / "report.txt").read_text())
    # Policy task failures are experimental outcomes; runtime/validation errors fail the command.
    return 0 if report["execution"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
