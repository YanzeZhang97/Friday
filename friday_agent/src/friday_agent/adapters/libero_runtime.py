"""Runtime gate between LIBERO's native environment and whatever runs an episode.

Upstream, the LIBERO adapter holds the native environment directly. Its step
returns the simulator's reward, the ``done`` flag that LIBERO derives from the
task's success predicate, and an info mapping; the adapter publishes ``done``
as ``terminated`` and its action loops stop on it. A program that is meant to
judge completion by itself must not receive that signal, and removing a field
from a log after the run does not undo an action loop that already stopped.

So the separation is made before the adapter: the adapter is given a
:class:`GatedNativeEnv` instead of the native environment. The gate

* asks the episode lifecycle before every native step (settle steps included)
  and sends nothing once the episode ended;
* returns the public part of the observation and constant values in place of
  the reward, ``done`` and info;
* hands everything it withheld to a host-only sink;
* answers geometry questions only for the robot's own bodies and the declared
  cameras;
* keeps what the native calls print for the host sink. Upstream's executor
  returns whatever was printed while a program ran as the ``stdout`` of the
  program, and a simulator prints warnings that name objects and states of the
  scene. Only Python-level writes to ``sys.stdout`` and ``sys.stderr`` are
  diverted: text that native code writes to the file descriptors, and logging
  handlers that were bound to the original streams, are not, so the worker of
  a real run still has to keep its raw output with the host.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import traceback
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, NoReturn, Protocol

import numpy as np

from friday_agent.lifecycle import EpisodeLifecycle
from friday_agent.public_feedback import project_raw_observation

GEOMETRY_BODIES = ("robot0_base", "gripper0_eef")


class HostSink(Protocol):
    """Receiver of host-only rows. Never readable by a program, a monitor or an offline role."""

    def on_reset(self, row: Mapping[str, Any]) -> None: ...

    def on_step(self, row: Mapping[str, Any]) -> None: ...

    def on_fault(self, row: Mapping[str, Any]) -> None: ...

    def on_output(self, row: Mapping[str, Any]) -> None: ...

    def on_final(self, row: Mapping[str, Any]) -> None: ...


class NativeFault(Exception):
    """The native environment failed inside a charged step.

    Only the fault kind and the exception type are carried. The native message
    and traceback can name objects and states of the scene and stay with the
    host sink.
    """

    def __init__(self, kind: str, exception_type: str) -> None:
        super().__init__(f"{kind}: {exception_type}")
        self.kind = kind
        self.exception_type = exception_type


class HostFault(Exception):
    """A record of the episode could not be written.

    Only the kind of the record and the type of the exception are carried. The
    text of the exception can name host paths and what the host stores; it is
    kept in the list of failed records, which stays with the host.
    """

    def __init__(self, kind: str, exception_type: str) -> None:
        super().__init__(f"{kind}: {exception_type}")
        self.kind = kind
        self.exception_type = exception_type


@dataclass(frozen=True)
class _NativeOutcome:
    """What one call into the native environment returned or raised, and what it printed."""

    result: Any
    error: Exception | None
    native_traceback: str
    stdout: str
    stderr: str


def _run_native(function: Callable[[], Any]) -> _NativeOutcome:
    """Call into the native environment with the standard streams diverted.

    ``KeyboardInterrupt`` and ``SystemExit`` pass through; what was printed
    before them is dropped.
    """
    out, err = io.StringIO(), io.StringIO()
    result: Any = None
    error: Exception | None = None
    native_traceback = ""
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            result = function()
        except Exception as exc:  # noqa: BLE001 - handed to the caller with what was printed
            error = exc
            native_traceback = traceback.format_exc()
    return _NativeOutcome(result, error, native_traceback, out.getvalue(), err.getvalue())


def tell(
    receiver: Any,
    method: str,
    row: Mapping[str, Any],
    *,
    kind: str,
    failures: list[dict[str, Any]],
    lifecycle: EpisodeLifecycle | None,
) -> None:
    """Hand one row to a host sink or to a public recorder.

    A record that cannot be written ends the episode: what happened in it can
    no longer be accounted for. The exception of the receiver is kept with the
    row in ``failures``, which is host-only. The lifecycle and the
    :class:`HostFault` raised here carry the kind of the record and the type
    of the exception, nothing else.
    """
    failure: dict[str, Any] | None = None
    try:
        getattr(receiver, method)(row)
    except Exception as exc:  # noqa: BLE001 - whatever a receiver raises is a failed record
        failure = {
            "kind": kind,
            "call": method,
            "exception_type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
            "row": row,
        }
    if failure is None:
        return
    # Outside the handler, so that the fault does not carry the receiver's exception as context.
    failures.append(failure)
    if lifecycle is not None:
        lifecycle.host_fault(kind, failure["exception_type"])
    raise HostFault(kind, failure["exception_type"])


def _tell_output(
    sink: HostSink,
    call: str,
    outcome: _NativeOutcome,
    *,
    failures: list[dict[str, Any]],
    lifecycle: EpisodeLifecycle | None,
    step: int | None = None,
) -> None:
    """Hand what a native call printed to the host sink; a quiet call writes nothing."""
    if not (outcome.stdout or outcome.stderr):
        return
    row = {
        "call": call,
        "step": step,
        "stdout": outcome.stdout,
        "stderr": outcome.stderr,
        "raised": None if outcome.error is None else type(outcome.error).__name__,
    }
    tell(sink, "on_output", row, kind="host_record_failed", failures=failures, lifecycle=lifecycle)


def native_call(
    call: str,
    function: Callable[[], Any],
    *,
    sink: HostSink,
    failures: list[dict[str, Any]],
    lifecycle: EpisodeLifecycle | None = None,
) -> Any:
    """One native call outside the control loop.

    What it printed goes to the host sink. Its exception, if any, is raised
    again unchanged: these calls are made by the host (creation, reset, final
    evaluation, close), which decides what a public record says about them.
    When the printed text cannot be recorded, the :class:`HostFault` is raised
    instead and the row that was not written tells the type of that exception.
    """
    outcome = _run_native(function)
    _tell_output(sink, call, outcome, failures=failures, lifecycle=lifecycle)
    if outcome.error is not None:
        raise outcome.error
    return outcome.result


def _host_copy(value: Any) -> Any:
    try:
        return np.array(value, copy=True)
    except Exception:  # noqa: BLE001 - a host record must not fail on an odd native value
        return repr(value)


def _native_state(inner: Any) -> Any:
    """The simulator's whole state as one array (time, positions, velocities), for the host only.

    ``None`` when the native environment tells none. A state that cannot be
    read is told by the type of the exception: a host record does not fail on
    it and the step is not undone.
    """
    getter = getattr(inner, "get_sim_state", None)
    if not callable(getter):
        return None
    try:
        return np.array(getter(), dtype=np.float64, copy=True).reshape(-1)
    except Exception as exc:  # noqa: BLE001 - a host record must not fail on an odd native value
        return {"unreadable": type(exc).__name__}


def _joint_table(inner: Any) -> Any:
    """Where each joint of the scene lies in the positions of the state, for the host only.

    ``{name: [first, end)}`` over the position vector, or ``None`` when the
    model does not tell it. Nothing here chooses a joint: which one a task is
    about is the host evaluator's knowledge, not the gate's.
    """
    try:
        model = inner.sim.model
        table: dict[str, list[int]] = {}
        for name in model.joint_names:
            address = model.get_joint_qpos_addr(name)
            first, end = address if isinstance(address, tuple) else (address, address + 1)
            table[str(name)] = [int(first), int(end)]
        return table
    except Exception:  # noqa: BLE001 - a model that does not tell it leaves the table out
        return None


def _native_id(model: Any, kind: str, name: str) -> int:
    legacy_lookup = getattr(model, f"{kind}_name2id", None)
    if callable(legacy_lookup):
        return int(legacy_lookup(name))
    modern_lookup = getattr(model, kind, None)
    if callable(modern_lookup):
        return int(modern_lookup(name).id)
    raise ValueError(f"simulator model cannot resolve {kind} {name!r}")


class _GeometryModel:
    __slots__ = ("_cameras", "_sim")

    def __init__(self, sim: Callable[[], Any], cameras: frozenset[str]) -> None:
        self._sim = sim
        self._cameras = cameras

    def camera_name2id(self, name: str) -> int:
        if name not in self._cameras:
            raise PermissionError(f"camera {name!r} is not a declared camera")
        return _native_id(self._sim().model, "camera", name)

    @property
    def cam_fovy(self) -> np.ndarray:
        return np.array(self._sim().model.cam_fovy, dtype=np.float64, copy=True)

    @property
    def stat(self) -> SimpleNamespace:
        return SimpleNamespace(extent=float(self._sim().model.stat.extent))

    @property
    def vis(self) -> SimpleNamespace:
        native = self._sim().model.vis.map
        return SimpleNamespace(map=SimpleNamespace(znear=float(native.znear), zfar=float(native.zfar)))


class _GeometryData:
    __slots__ = ("_cameras", "_sim")

    def __init__(self, sim: Callable[[], Any], cameras: frozenset[str]) -> None:
        self._sim = sim
        self._cameras = cameras

    def _read(self, kind: str, name: str, getter: str, table: str) -> np.ndarray:
        allowed = GEOMETRY_BODIES if kind == "body" else self._cameras
        if name not in allowed:
            raise PermissionError(f"{kind} {name!r} is not part of the public geometry")
        sim = self._sim()
        by_name = getattr(sim.data, getter, None)
        if callable(by_name):
            return np.array(by_name(name), dtype=np.float64, copy=True)
        return np.array(getattr(sim.data, table)[_native_id(sim.model, kind, name)], dtype=np.float64, copy=True)

    def get_body_xpos(self, name: str) -> np.ndarray:
        return self._read("body", name, "get_body_xpos", "xpos")

    def get_body_xmat(self, name: str) -> np.ndarray:
        return self._read("body", name, "get_body_xmat", "xmat")

    def get_camera_xpos(self, name: str) -> np.ndarray:
        return self._read("camera", name, "get_camera_xpos", "cam_xpos")

    def get_camera_xmat(self, name: str) -> np.ndarray:
        return self._read("camera", name, "get_camera_xmat", "cam_xmat")


class GeometryView:
    """What the adapter needs from the simulator to place the robot and the cameras.

    Poses of the robot base, the end effector and the declared cameras, their
    field of view and the depth clipping planes. Every other body, camera or
    array of the simulator is absent.
    """

    __slots__ = ("data", "model")

    def __init__(self, sim: Callable[[], Any], camera_names: Iterable[str]) -> None:
        cameras = frozenset(camera_names)
        self.model = _GeometryModel(sim, cameras)
        self.data = _GeometryData(sim, cameras)


class GatedNativeEnv:
    """The only handle on the native environment that the adapter receives."""

    __slots__ = ("_cameras", "_failures", "_inner", "_lifecycle", "_native_steps", "_perturbation", "_sink", "sim")

    def __init__(
        self,
        inner: Any,
        *,
        camera_names: Iterable[str],
        sink: HostSink,
        lifecycle: Callable[[], EpisodeLifecycle | None],
        failures: list[dict[str, Any]] | None = None,
        perturbation: Any = None,
    ) -> None:
        self._inner = inner
        # A registered perturbation of the episode (:mod:`friday_agent.perturbation`), or None. Host-only:
        # it looks at the simulator after every native step and may change its state once.
        self._perturbation = perturbation
        self._cameras = tuple(camera_names)
        self._sink = sink
        self._lifecycle = lifecycle
        # Records that could not be written. The adapter passes its own list, so that the
        # host finds the failures of the gate and of the adapter in one place.
        self._failures = failures if failures is not None else []
        self._native_steps = 0
        # The native simulator object is replaced on a hard reset: look it up on every use.
        self.sim = GeometryView(lambda: inner.sim, self._cameras)

    # ---------------------------------------------------------------- records
    @property
    def host_failures(self) -> tuple[dict[str, Any], ...]:
        """Records that could not be written, each with the exception of its receiver. Host-only."""
        return tuple(self._failures)

    def _tell(self, method: str, row: Mapping[str, Any]) -> None:
        tell(
            self._sink,
            method,
            row,
            kind="host_record_failed",
            failures=self._failures,
            lifecycle=self._lifecycle(),
        )

    def _native(self, call: str, function: Callable[[], Any]) -> Any:
        return native_call(
            call, function, sink=self._sink, failures=self._failures, lifecycle=self._lifecycle()
        )

    # ------------------------------------------------------------ pass-through
    @property
    def action_spec(self) -> tuple[np.ndarray, np.ndarray]:
        spec: Any = getattr(self._inner, "action_spec", None)
        if spec is None and getattr(self._inner, "env", None) is not None:
            spec = getattr(self._inner.env, "action_spec", None)
        if callable(spec):
            spec = spec()
        if hasattr(spec, "low") and hasattr(spec, "high"):
            spec = (spec.low, spec.high)
        low, high = spec
        return np.array(low, dtype=np.float64, copy=True), np.array(high, dtype=np.float64, copy=True)

    def seed(self, seed: int) -> None:
        seed_method = getattr(self._inner, "seed", None)
        if callable(seed_method):
            self._native("seed", lambda: seed_method(seed))

    def close(self) -> None:
        close = getattr(self._inner, "close", None)
        if callable(close):
            self._native("close", close)

    # ------------------------------------------------------------------ resets
    def _publish_reset(self, source: str, raw: Any) -> dict[str, np.ndarray]:
        if isinstance(raw, tuple) and len(raw) == 2:
            raw = raw[0]
        public, withheld = project_raw_observation(raw, camera_names=self._cameras)
        self._tell(
            "on_reset",
            {"source": source, "withheld_observation": {key: _host_copy(raw[key]) for key in withheld}},
        )
        return public

    def reset(self) -> dict[str, np.ndarray]:
        raw = self._native("reset", self._inner.reset)
        self._native_steps = 0
        if self._perturbation is not None:
            self._perturbation.start_episode()
        return self._publish_reset("reset", raw)

    def set_init_state(self, state: Any) -> dict[str, np.ndarray] | None:
        raw = self._native("set_init_state", lambda: self._inner.set_init_state(state))
        if self._perturbation is not None:
            self._perturbation.start_episode()
        if raw is None:
            return None
        return self._publish_reset("set_init_state", raw)

    # -------------------------------------------------------------------- step
    def step(self, action: Any) -> tuple[dict[str, np.ndarray], float, bool, dict[str, Any]]:
        """Send one native step if the lifecycle allows it.

        Raises :class:`~friday_agent.lifecycle.StepRefused` without touching
        the native environment, :class:`NativeFault` when it failed, or
        :class:`HostFault` when a host record of the step could not be written.
        """
        lifecycle = self._lifecycle()
        if lifecycle is None:
            raise RuntimeError("no episode is open: reset through the gated adapter first")
        lifecycle.authorise_step()
        index = self._native_steps + 1
        outcome = _run_native(lambda: self._inner.step(np.array(action, dtype=np.float64, copy=True)))
        if outcome.error is None:
            # Counted before anything is told: the step was sent, whatever becomes of its records.
            self._native_steps = index
            lifecycle.step_sent()
        _tell_output(
            self._sink, "step", outcome, failures=self._failures, lifecycle=lifecycle, step=index
        )
        if outcome.error is not None:
            # Whatever the simulator raises ends the episode. The fault is raised here and
            # not in a handler, so that it does not carry the native exception (its text
            # and its frames) as context.
            self._fault(
                lifecycle,
                "native_step_failed",
                type(outcome.error).__name__,
                step=index,
                message=str(outcome.error),
                native_traceback=outcome.native_traceback,
            )
        result = outcome.result
        if (
            not isinstance(result, tuple | list)
            or len(result) not in (4, 5)
            or not isinstance(result[0], Mapping)
        ):
            self._fault(
                lifecycle,
                "malformed_native_result",
                "MalformedNativeResult",
                step=index,
                message=f"native step returned {type(result).__name__}",
                native_result=repr(result)[:2000],
            )
        raw = result[0]
        public, withheld = project_raw_observation(raw, camera_names=self._cameras)
        row: dict[str, Any] = {
            "step": index,
            "reward": result[1],
            "done": bool(result[2]),
            "native_truncated": bool(result[3]) if len(result) == 5 else None,
            "info": dict(result[-1]) if isinstance(result[-1], Mapping) else repr(result[-1]),
            "withheld_observation": {key: _host_copy(raw[key]) for key in withheld},
            "sim_state": _native_state(self._inner),
        }
        if self._perturbation is not None:
            # After the state of the step was kept: the row of this step is what the step did, and what the
            # host then changed is told beside it. The next step starts from the changed state.
            changed = self._perturbation.after_step(self._inner, index)
            if changed is not None:
                row["perturbation"] = changed
        self._tell("on_step", row)
        return public, 0.0, False, {}

    def _fault(self, lifecycle: EpisodeLifecycle, kind: str, exception_type: str, **host_fields: Any) -> NoReturn:
        # The host row first: when it cannot be written, the host fault is the one that is told.
        self._tell("on_fault", {"kind": kind, "exception_type": exception_type, **host_fields})
        lifecycle.native_fault(exception_type)
        raise NativeFault(kind, exception_type)

    # ------------------------------------------------------------- host's part
    def host_initial_state(self) -> dict[str, Any]:
        """The state the episode starts from, for the host's reset row. Never public.

        The simulator's whole state after the settle steps, its SHA-256 (the
        bytes of the array as 64-bit floats, little-endian) and the joint
        table of the scene. An initial-state audit compares the arrays within
        its tolerances; the digest only tells equal states apart from others.
        """
        state = _native_state(self._inner)
        digest = None
        if isinstance(state, np.ndarray):
            digest = hashlib.sha256(np.ascontiguousarray(state, dtype="<f8").tobytes()).hexdigest()
        return {"sim_state": state, "sim_state_sha256": digest, "joints": _joint_table(self._inner)}

    def record_final_evaluation(self) -> None:
        """Evaluate the task with the native success predicate, for the host sink only."""
        check = getattr(self._inner, "check_success", None)
        if not callable(check):
            check = self._inner.env._check_success
        success = bool(self._native("check_success", check))
        self._tell("on_final", {"task_success": success, "native_steps": self._native_steps})
