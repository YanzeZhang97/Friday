"""A fake native environment, a fake task registry and an in-memory host sink.

``FakeNativeEnv`` stands in for LIBERO's ``OffScreenRenderEnv`` on the CPU. It
has a public side (an arm that follows the commanded joint velocities, a
gripper, two cameras) and a hidden side (a drawer joint, object states, a
reward, a success predicate and the ``done`` flag derived from it). The hidden
side never changes the public side, so a test can switch the hidden success
value and compare everything a program is able to see.

It only checks infrastructure: nothing here says that a real drawer is opened
or that a real monitor judges it correctly.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
from cap_harness.libero.registry import LiberoTaskMetadata

FAKE_TASK_LANGUAGE = "open the middle drawer of the cabinet"
HIDDEN_OBSERVATION_KEYS = ("cabinet_drawer_joint_pos", "wooden_cabinet_1_pos", "object-state")

_BODY_IDS = {"robot0_base": 0, "gripper0_eef": 1, "cabinet_drawer": 2}
_CAMERA_IDS = {"agentview": 0, "robot0_eye_in_hand": 1, "frontview": 2}
_CAMERA_POSITIONS = {
    "agentview": np.array([2.0, 0.0, 1.0]),
    "robot0_eye_in_hand": np.array([1.5, 0.0, 0.5]),
    "frontview": np.array([2.5, 0.0, 1.5]),
}
_BASE_POSITION = np.array([1.0, 0.0, 0.0])


class _FakeModel:
    def __init__(self) -> None:
        self.cam_fovy = np.array([60.0, 45.0, 50.0])
        self.stat = SimpleNamespace(extent=1.0)
        self.vis = SimpleNamespace(map=SimpleNamespace(znear=0.1, zfar=10.0))

    joint_names = ("robot0_joint1", "robot0_gripper", "cabinet_drawer_joint")

    def get_joint_qpos_addr(self, name: str) -> Any:
        return {"robot0_joint1": (0, 7), "robot0_gripper": (7, 9), "cabinet_drawer_joint": 9}[name]

    def body_name2id(self, name: str) -> int:
        return _BODY_IDS[name]

    def camera_name2id(self, name: str) -> int:
        return _CAMERA_IDS[name]


class _FakeData:
    """Bodies are addressed by id, cameras by name: both styles exist in MuJoCo bindings."""

    def __init__(self) -> None:
        self.xmat = np.stack([np.eye(3)] * 3)
        self.xpos = np.array([_BASE_POSITION, [1.2, 0.0, 0.5], [1.6, 0.0, 0.4]])
        self.qpos = np.zeros(10)

    def get_camera_xmat(self, name: str) -> np.ndarray:
        _CAMERA_IDS[name]
        return np.eye(3)

    def get_camera_xpos(self, name: str) -> np.ndarray:
        return _CAMERA_POSITIONS[name].copy()


class _FakeSim:
    def __init__(self) -> None:
        self.model = _FakeModel()
        self.data = _FakeData()

    def get_state(self) -> np.ndarray:
        return self.data.qpos.copy()


class FakeNativeEnv:
    """Fake of the native LIBERO environment.

    ``success_from_step``: from this native step on (counted from the last
    ``reset``), the hidden success predicate is true; ``done``, the reward and
    ``info["success"]`` follow it, as in LIBERO. ``None`` means never.

    ``chatter``: when set, every native call (construction included) prints one
    line to stdout and one to stderr, as a simulator and its libraries do. The
    lines name the call, so a test can tell where each of them ended up.

    ``close_error``: when set, ``close`` raises a ``RuntimeError`` with this
    text after it marked the environment as closed.

    ``arm_share`` and ``arm_step_rad`` (framework 0.34.0): how the arm answers a
    command, as the arm of the benchmark does. In a step a joint closes this
    share of what it was asked (1: all of it), and turns by at most this much
    (None: no limit). ``arm_held``: native steps ``(first, last)`` during which
    the joints do not move whatever is asked, as when something holds the arm
    (``last`` None: from ``first`` on). ``arm_bound``: the bound of a joint's
    entry of the native action (0.25 as before; the benchmark's is 1, which at
    20 control steps a second is 0.05 rad a step).
    """

    def __init__(
        self,
        *,
        success_from_step: int | None = None,
        horizon: int | None = None,
        drop_velocity: bool = False,
        fail_at_step: int | None = None,
        fail_message: str = "native failure",
        malformed_at_step: int | None = None,
        gripper_rate: float = 0.01,
        on_step: Callable[[int], None] | None = None,
        chatter: str | None = None,
        close_error: str | None = None,
        arm_share: float = 1.0,
        arm_step_rad: float | None = None,
        arm_held: tuple[int, int | None] | None = None,
        arm_bound: float = 0.25,
    ) -> None:
        self.arm_share = arm_share
        self.arm_step_rad = arm_step_rad
        self.arm_held = arm_held
        self.chatter = chatter
        self.close_error = close_error
        self._chat("create")
        self.success_from_step = success_from_step
        self.horizon = horizon
        self.drop_velocity = drop_velocity
        self.fail_at_step = fail_at_step
        self.fail_message = fail_message
        self.malformed_at_step = malformed_at_step
        self.gripper_rate = gripper_rate
        self.on_step = on_step
        self.sim = _FakeSim()
        self.env = self  # the real wrapper keeps the robosuite environment under ``env``
        self.action_spec = (
            np.array([-arm_bound] * 7 + [-0.75]),
            np.array([arm_bound] * 7 + [0.75]),
        )
        self.actions: list[np.ndarray] = []
        self.seed_value: int | None = None
        self.selected_init_state: Any = None
        self.reset_calls = 0
        self.success_calls = 0
        self.closed = False
        self._steps = 0
        self._joints = np.zeros(7)
        self._velocity = np.zeros(7)
        self._gripper_m = 0.03
        self._drawer = 0.0

    def _chat(self, call: str) -> None:
        if self.chatter is not None:
            print(f"{self.chatter} [{call}]")
            print(f"{self.chatter} [{call}] on stderr", file=sys.stderr)

    # ------------------------------------------------------------ hidden side
    def _success(self) -> bool:
        return self.success_from_step is not None and self._steps >= self.success_from_step

    def check_success(self) -> bool:
        self._chat("check_success")
        self.success_calls += 1
        return self._success()

    def _check_success(self) -> bool:
        return self.check_success()

    # ------------------------------------------------------------ observation
    def _observation(self) -> dict[str, np.ndarray]:
        shade = self._steps % 200
        agent_rgb = np.array(
            [[[10, shade, 0], [11, shade, 0]], [[20, shade, 0], [21, shade, 0]]], dtype=np.uint8
        )
        wrist_rgb = agent_rgb + np.array([0, 0, 10], dtype=np.uint8)
        depth = np.array([[0.1, 0.2], [0.3, 0.4]], dtype=np.float64)
        observation: dict[str, np.ndarray] = {
            "agentview_image": agent_rgb,
            "agentview_depth": depth[:, :, None].copy(),
            "robot0_eye_in_hand_image": wrist_rgb,
            "robot0_eye_in_hand_depth": depth[:, :, None].copy(),
            "robot0_joint_pos": self._joints.copy(),
            "robot0_joint_vel": self._velocity.copy(),
            "robot0_gripper_qpos": np.array([self._gripper_m, -self._gripper_m]),
            "robot0_eef_pos": np.array([1.2, 0.0, 0.5]) + 0.05 * self._joints[:3],
            "robot0_eef_quat": np.array([0.0, 0.0, 0.0, 1.0]),
            # Hidden side: object states of the scene.
            "cabinet_drawer_joint_pos": np.array([self._drawer]),
            "wooden_cabinet_1_pos": np.array([1.6, 0.0, 0.4]),
            "object-state": np.array([1.6, 0.0, 0.4, self._drawer]),
        }
        if self.drop_velocity:
            del observation["robot0_joint_vel"]
        return observation

    def _write_hidden_state(self) -> None:
        self.sim.data.qpos[:7] = self._joints
        self.sim.data.qpos[7:9] = (self._gripper_m, -self._gripper_m)
        self.sim.data.qpos[9] = self._drawer

    def get_sim_state(self) -> np.ndarray:
        """The whole state, as the real wrapper tells it: time, positions, velocities."""
        return np.concatenate([[self._steps / 20.0], self.sim.data.qpos, self._velocity, np.zeros(3)])

    # ----------------------------------------------------------------- native
    def seed(self, seed: int) -> None:
        self._chat("seed")
        self.seed_value = seed

    def reset(self) -> dict[str, np.ndarray]:
        self._chat("reset")
        self.reset_calls += 1
        self._steps = 0
        self._joints = np.zeros(7)
        self._velocity = np.zeros(7)
        self._gripper_m = 0.03
        self._drawer = 0.0
        self._write_hidden_state()
        return self._observation()

    def set_init_state(self, state: Any) -> dict[str, np.ndarray]:
        self._chat("set_init_state")
        self.selected_init_state = state
        self._joints = np.full(7, float(np.asarray(state, dtype=np.float64).reshape(-1)[0]))
        self._write_hidden_state()
        return self._observation()

    def step(self, action: Any) -> Any:
        self._chat("step")
        native = np.asarray(action, dtype=np.float64).copy()
        self.actions.append(native)
        if self.horizon is not None and self._steps >= self.horizon:
            raise ValueError("executing action in terminated episode")
        index = self._steps + 1
        if self.on_step is not None:
            self.on_step(index)
        if self.fail_at_step is not None and index == self.fail_at_step:
            raise RuntimeError(self.fail_message)
        self._steps = index
        self._velocity = native[:7].copy()
        turn = self.arm_share * native[:7] / 20.0
        if self.arm_step_rad is not None:
            turn = np.clip(turn, -self.arm_step_rad, self.arm_step_rad)
        if self.arm_held is not None and index >= self.arm_held[0] and (self.arm_held[1] is None or index <= self.arm_held[1]):
            turn = np.zeros(7)
        self._joints = self._joints + turn
        self._gripper_m = float(np.clip(self._gripper_m - native[-1] * self.gripper_rate, 0.0, 0.04))
        self._drawer = -0.002 * self._steps
        self._write_hidden_state()
        success = self._success()
        if self.malformed_at_step is not None and index == self.malformed_at_step:
            return self._observation(), float(success), success
        return (
            self._observation(),
            1.0 if success else 0.0,
            success,
            {"success": success, "reward": 1.0 if success else 0.0, "raw_state": self.sim.get_state()},
        )

    def close(self) -> None:
        self._chat("close")
        self.closed = True
        if self.close_error is not None:
            raise RuntimeError(self.close_error)


class FakeTaskRegistry:
    """One fake task with a few saved initial states."""

    def __init__(self, bddl_path: Path, *, init_state_count: int = 3) -> None:
        self.metadata = LiberoTaskMetadata(
            suite_name="fake_suite",
            task_id=0,
            task_name="open_the_middle_drawer_of_the_cabinet",
            family="fake",
            bddl_path=Path(bddl_path),
            language=FAKE_TASK_LANGUAGE,
            init_state_count=init_state_count,
        )
        self.init_states = np.linspace(0.0, 0.2, init_state_count).reshape(init_state_count, 1)

    def resolve(self, task_ref: Any) -> LiberoTaskMetadata:
        known = (self.metadata, self.metadata.task_ref, (self.metadata.suite_name, self.metadata.task_id))
        if not any(task_ref is item or task_ref == item for item in known):
            raise KeyError(f"unknown fake task: {task_ref!r}")
        return self.metadata

    def get_init_states(self, task_ref: Any) -> np.ndarray:
        self.resolve(task_ref)
        return self.init_states


class MemoryHostSink:
    """Host-only record of one run, kept in memory.

    It receives what the gate withholds. Nothing that builds a prompt, a
    hand-over or a public trace may read it.
    """

    def __init__(self) -> None:
        self.resets: list[dict[str, Any]] = []
        self.steps: list[dict[str, Any]] = []
        self.faults: list[dict[str, Any]] = []
        self.outputs: list[dict[str, Any]] = []
        self.final: dict[str, Any] | None = None

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self.resets.append(dict(row))

    def on_step(self, row: Mapping[str, Any]) -> None:
        self.steps.append(dict(row))

    def on_fault(self, row: Mapping[str, Any]) -> None:
        self.faults.append(dict(row))

    def on_output(self, row: Mapping[str, Any]) -> None:
        self.outputs.append(dict(row))

    def on_final(self, row: Mapping[str, Any]) -> None:
        self.final = dict(row)


def build_fake_adapter(directory: Path, *, sink: Any, recorder: Any, limits: Any, monitors: Any = ()) -> Any:
    """A gated adapter on the fake native environment: the stand-in that the rehearsal runs on.

    It checks infrastructure only. ``directory`` is a directory of the host;
    the fake's task definition is named there and is never read.
    """
    from friday_agent.adapters.libero_gated import GatedLiberoAdapter

    registry = FakeTaskRegistry(Path(directory) / "hidden_task_definition.bddl")

    def factory(**options: Any) -> FakeNativeEnv:
        return FakeNativeEnv(horizon=options["horizon"])

    monitors = tuple(monitors)
    return GatedLiberoAdapter(
        registry=registry,
        env_factory=factory,
        sink=sink,
        limits=limits,
        recorder=recorder,
        monitors=monitors,
        mode="monitored" if monitors else "collection_only",
    )
