"""Native SAC/PPO skill adapter; owns simulation and frame history."""

from copy import deepcopy
from dataclasses import asdict
import importlib.metadata
import json
from pathlib import Path
import random

from gymnasium import spaces
import numpy as np
import torch
import yaml

from .prepare import ASSETS, CHECKPOINTS, MODEL_REV, sha


class NativeSkill:
    """Load a validated policy with its native task, observations, and controls.

    Inputs are a supported skill name and runtime/output options, not RGB alone
    or a language goal. Target objects and goals come from native task plans.
    `step()` performs one policy inference and environment control step.
    `info['episode']` on termination/truncation contains native s_o/s_e metrics.
    Use a context manager to close physics and flush videos even on exceptions.
    """

    def __init__(self, skill, *, target=None, num_envs=None, seed=0, video_dir=None):
        if skill not in ("pick", "place", "open", "close", "navigate"):
            raise ValueError("Unknown native skill")
        self.task = "set_table" if skill in ("open", "close") else "tidy_house"
        self.target = target or ("fridge" if skill in ("open", "close") else "all")
        allowed = ("fridge", "kitchen_counter") if skill in ("open", "close") else ("all",)
        if self.target not in allowed:
            raise ValueError(f"Supported {skill} targets: {allowed}")
        num_envs = (1 if skill == "navigate" else 3) if num_envs is None else num_envs
        if skill == "navigate" and num_envs != 1:
            raise ValueError("Navigate currently requires num_envs=1: upstream frame history resets globally on partial reset")
        if num_envs < 1:
            raise ValueError("num_envs must be positive")
        if importlib.metadata.version("mani_skill") != "3.0.0b18":
            raise RuntimeError("Use the compose.mshab.yaml image; base ManiSkill 3.0.1 is not this policy's native runtime")
        self.skill, self.seed, self.num_envs = skill, seed, num_envs
        self.env = None
        manifest_path = ASSETS / "mshab/manifest.json"
        if not manifest_path.exists():
            raise RuntimeError("Run python -m mshab_skills.prepare first")
        manifest = json.loads(manifest_path.read_text())
        if manifest["model_revision"] != MODEL_REV:
            raise RuntimeError("Checkpoint manifest revision mismatch")
        self.checkpoint = CHECKPOINTS / f"rl/{self.task}/{skill}/{self.target}/policy.pt"
        config_path = self.checkpoint.with_name("config.yml")
        expected = {item["path"]: item["sha256"] for item in manifest["files"]}
        for path in (self.checkpoint, config_path):
            if sha(path) != expected[str(path)]:
                raise RuntimeError(f"Checkpoint/config checksum mismatch: {path}")
        self.checkpoint_sha256 = expected[str(self.checkpoint)]
        self.checkpoint_config = yaml.safe_load(config_path.read_text())
        self.device = torch.device("cuda:0")
        if not torch.cuda.is_available():
            raise RuntimeError("GPU physics and policy inference require CUDA; no CPU fallback")
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        torch.backends.cudnn.deterministic = True

        from mani_skill.agents.robots.fetch import Fetch
        from mshab.envs.make import EnvConfig, make_env
        robot_assets = ASSETS / "mshab/fetch-17121e3"
        Fetch.urdf_path = str(robot_assets / "fetch.urdf")
        Fetch.urdf_arm_ik_path = str(robot_assets / "fetch_torso_up.urdf")
        native = deepcopy(self.checkpoint_config["eval_env"])
        rearrange = ASSETS / "data/scene_datasets/replica_cad_dataset/rearrange"
        native.update(num_envs=num_envs, record_video=video_dir is not None,
                      save_video_freq=1, task_plan_fp=str(rearrange / f"task_plans/{self.task}/{skill}/train/{self.target}.json"),
                      spawn_data_fp=str(rearrange / f"spawn_data/{self.task}/{skill}/train/spawn_data.pt"))
        native["env_kwargs"].update(require_build_configs_repeated_equally_across_envs=False,
                                    add_event_tracker_info=True)
        config = EnvConfig(**native)
        self.resolved_config = deepcopy(asdict(config))
        try:
            self.env = make_env(config, video_path=video_dir)
            self.observation, self.info = self.env.reset(seed=seed, options=dict(reconfigure=True))
            if not self.env.unwrapped.gpu_sim_enabled:
                raise RuntimeError("Native environment did not enable GPU physics")
            self._load_policy()
        except BaseException:
            self.close()
            raise

    def _load_policy(self):
        # Match the native evaluator's deterministic SAC/PPO loading paths.
        self.algorithm = self.checkpoint_config["algo"]["name"]
        if self.algorithm == "ppo":
            from mshab.agents.ppo.agent import Agent
            self.action_space = self.env.unwrapped.single_action_space
            self.policy = Agent(self.observation, self.action_space.shape)
            checkpoint = torch.load(self.checkpoint, map_location=self.device, weights_only=False)
            self.policy.load_state_dict(checkpoint["agent"], strict=True)
            self.policy.to(self.device).eval()
            return
        from mshab.agents.sac import Agent
        observation_space = self.env.unwrapped.single_observation_space
        self.action_space = self.env.unwrapped.single_action_space
        pixels = {}
        for key, space in observation_space["pixels"].items():
            shape, low, high = space.shape, space.low, space.high
            if len(shape) == 4:
                shape = (shape[0] * shape[1], shape[-2], shape[-1])
                low = low.reshape((-1, *low.shape[-2:]))
                high = high.reshape((-1, *high.shape[-2:]))
            pixels[key] = spaces.Box(low, high, shape, space.dtype)
        algo = self.checkpoint_config["algo"]
        if algo["name"] != "sac":
            raise RuntimeError("Only SAC and PPO checkpoints are supported")
        arguments = {key: algo[key] for key in (
            "actor_hidden_dims", "critic_hidden_dims", "critic_layer_norm", "critic_dropout",
            "encoder_pixels_feature_dim", "encoder_state_feature_dim", "cnn_features", "cnn_filters",
            "cnn_strides", "cnn_padding")}
        self.policy = Agent(spaces.Dict(pixels), observation_space["state"].shape,
                            self.action_space.shape, **arguments,
                            log_std_min=algo["actor_log_std_min"], log_std_max=algo["actor_log_std_max"], device=self.device)
        # Only load the official revision whose hash was checked above.
        checkpoint = torch.load(self.checkpoint, map_location=self.device, weights_only=False)
        self.policy.load_state_dict(checkpoint["agent"], strict=True)
        self.policy.to(self.device).eval()

    def act(self, observation=None):
        """Return a deterministic native action for wrapped observations.

        Pass raw millimetre depth and state as float32. SAC uses these directly;
        PPO normalizes depth internally with 1-tanh(depth/1000). Do not pre-normalize.
        """
        from mshab.utils.array import to_tensor
        obs = to_tensor(self.observation if observation is None else observation,
                        device=self.device, dtype="float")
        # The native action wrapper mutates head commands in-place after inference.
        # Match upstream no_grad rather than returning an immutable inference tensor.
        with torch.no_grad():
            if self.algorithm == "ppo":
                action = self.policy.get_action(obs, deterministic=True)
            else:
                action = self.policy.actor(obs["pixels"], obs["state"], compute_pi=False, compute_log_pi=False)[0]
        if not torch.isfinite(action).all():
            raise RuntimeError("Policy produced a non-finite action")
        return action

    def step(self):
        """Return obs, reward, termination, truncation, info, commanded action.

        Manipulation evaluates full 200-step episodes. Navigate retains native
        early termination and a 1000-step maximum. Read `info['episode']` on done.
        The action wrapper zeros head commands and retains arm/torso/base control.
        """
        action = self.act()
        result = self.env.step(action)
        self.observation, self.info = result[0], result[-1]
        return (*result, action)

    def reset(self, seed=None):
        self.observation, self.info = self.env.reset(seed=seed)
        return self.observation, self.info

    def close(self):
        if self.env is not None:
            self.env.close()
            self.env = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
