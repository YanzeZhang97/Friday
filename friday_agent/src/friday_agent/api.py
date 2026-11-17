"""Public API of one episode.

``FridayApi`` is ASPIRE v1's ``CapApi`` on a
:class:`~friday_agent.adapters.libero_gated.GatedLiberoAdapter`. The
perception, geometry, grasp, kinematics and planning tools are upstream's,
unchanged. The ten tools that send control steps are wrapped: each call made
by a program is one *action* of the episode lifecycle. The name of the tool is
the name of the action in the public record, and whatever the tool calls
underneath (``go_home`` calls ``move_to_joints``, which calls ``step``) belongs
to the same action.

The result of an action says what the lifecycle did during it:

* the episode ended, during the action or before it: ``truncated``, with the
  public reason of the end. Never ``terminated``, which upstream uses for the
  simulator's own success flag;
* a monitor's request cancelled the action: ``cancelled``, with the reason and
  the request -- also when the request came on the last step of the action,
  because the program has to learn, for instance, which recovery was granted.
  The request comes with the judgement behind it: the step the monitor
  judged, its two statuses and the deviation events it raised, bounded;
* neither: upstream's result, unchanged.

A single ``step`` keeps upstream's result and adds ``truncated`` and the public
reason of the end under ``diagnostics["episode_end"]`` once the episode is over.

The task context tells the step budget of the episode from the lifecycle. An
API object serves the episode it was built in and refuses after the next reset.

The notes appended to the documentation of the wrapped tools are a change of
the API documentation made by the framework (framework register: "tool
notes"), not something an agent learned.
"""

from __future__ import annotations

import dataclasses
import functools
import inspect
from collections.abc import Callable
from typing import Any

from cap_harness.api import CapApi
from cap_harness.contracts import ExecutionResult, StepResult, TaskContext
from cap_harness.errors import ErrorCode
from cap_harness.registry import ToolRegistry, ToolSpec

from friday_agent.adapters.libero_gated import (
    REQUEST_EVENT_DEPTH,
    REQUEST_EVENT_TEXT,
    REQUEST_EVENTS,
    GatedLiberoAdapter,
)
from friday_agent.isolation.loading import executor_names
from friday_agent.lifecycle import ActionScope, Refusal
from friday_agent.public_feedback import refused_execution_result

# The tools of ``CapApi`` that send control steps. A contract test compares this list with
# the capabilities under which upstream registers its tools.
MOTION_TOOLS = (
    "step",
    "execute_trajectory",
    "set_gripper",
    "set_grippers",
    "move_to_joints",
    "move_to_pose",
    "move_synchronized",
    "open_gripper",
    "close_gripper",
    "go_home",
)

# What a request of a monitor carries, in the words of the two notes below.
_REQUEST_NOTE = (
    "The mapping names the ``request`` and the ``monitor`` that made it, and carries what that\n"
    "monitor said it saw when it asked: ``judged_at_step`` (the control step it judged), its\n"
    f"``goal_status``, its ``progress_status`` and its ``deviation_events``: the first {REQUEST_EVENTS} at most,\n"
    f"and an event whose JSON text is longer than {REQUEST_EVENT_TEXT} characters, or that is nested more than\n"
    f"{REQUEST_EVENT_DEPTH} levels deep, as that text cut to {REQUEST_EVENT_TEXT} characters.\n"
    "Upstream keeps some entries out of everything a program is given, and so out of an event that\n"
    "is a mapping: an entry whose key starts with ``_`` or reads like the name of something only a\n"
    "simulator knows. The record keeps the event whole; the program is given it without such an\n"
    "entry, and the mapping then lists the keys that were left out under\n"
    "``entries_not_passed_to_a_program``, so that neither a program nor a reader of the record takes\n"
    "an entry that was left out for one the monitor did not give."
)
_ACTION_NOTE = (
    "Friday: one call is one action of the episode. The result is upstream's unless the\n"
    "episode lifecycle intervened. If the episode ended before or during the call, the result\n"
    "has ``ok=False`` and ``truncated=True``, ``error.details[\"reason\"]`` names the public\n"
    "reason (for instance ``step_budget``, ``declared_done``, ``stop_unknown``) and no further\n"
    "control step is sent in this episode. If a monitor cancelled the action, the result has\n"
    "``ok=False`` with the error code ``cancelled``, ``error.details[\"monitor_request\"]`` tells\n"
    "what was asked and what became of it, and a new action may follow.\n"
    f"{_REQUEST_NOTE}\n"
    "``terminated`` is never set: the end flag of the simulator is not available to a program."
)
_STEP_NOTE = (
    "Friday: a single step is an action of its own. ``truncated=True`` says that the episode\n"
    "is over: this step was the last one sent (``ok=True``) or it was not sent (``ok=False``),\n"
    "and ``diagnostics[\"episode_end\"]`` names the public reason. What a monitor asked for on\n"
    "this step is under ``diagnostics[\"monitor_request\"]``.\n"
    f"{_REQUEST_NOTE}\n"
    "``terminated`` is never set: the end flag of the simulator is not available to a program."
)
_CONTEXT_NOTE = (
    "Friday: ``metadata`` carries the step budget of the episode, read from the episode\n"
    "lifecycle: ``episode_max_steps``, ``episode_steps_used`` (the settle steps of the reset are\n"
    "charged) and ``episode_steps_remaining``."
)


# Upstream refuses a partial opening on an embodiment whose gripper command is a velocity (v1.0,
# ``CapApi._gripper_target_is_holdable``) and its documentation of the two tools does not say so. The
# note is the framework's correction of the API documentation (framework register: "gripper openings"),
# found in the first development cycle; it is not something an agent learned.
_GRIPPER_TOOLS = ("set_gripper", "set_grippers")
_GRIPPER_NOTE = (
    "Friday: on this robot the gripper holds two openings only: fully open (`1.0`) or fully closed (`0.0`).\n"
    "Any other position is refused: the result has ``ok=False`` with the error code `unsupported`,\n"
    "and no control step is sent. `open_gripper()` and `close_gripper()` command the two openings; how\n"
    "much room the fingers have during an approach is set by where the hand is, not by a partial opening."
)


# Upstream registers ``estimate_geometry`` without a text, and its data class calls the result "an
# oriented bounding box represented by a pose and positive XYZ extents". The extents are sizes along
# the box's own axes, in the order of decreasing variance; read as sizes along the frame's x, y and z
# they are wrong whenever the box is turned or the thing is taller than it is wide. The note is the
# framework's correction of the API documentation (framework register: "geometry of a candidate"),
# made with the correction of the monitor features in framework 0.6.0; not something an agent learned.
_GEOMETRY_TOOLS = ("estimate_geometry",)
_GEOMETRY_NOTE = (
    "Friday: the result is an oriented bounding box of the points, in the frame of the point cloud;\n"
    "lengths are metres. `pose.position` is the centre of the box (the middle of the box, not the mean of\n"
    "the points). `pose.quaternion_wxyz` is the orientation of the box: the columns of its rotation matrix\n"
    "are the box's three axes in the frame. `extents` are the three side lengths along the box's own axes,\n"
    "not sizes along the x, y and z of the frame. The axes are the principal axes of the points, ordered by\n"
    "decreasing spread of the points along them: `extents[0]` is the length in the direction in which the\n"
    "points are spread most, wherever that points (for a tall thing standing up it is the height). The\n"
    "sizes along the frame's x, y and z are the largest minus the smallest coordinate of\n"
    "`point_cloud.points` on each axis. Every point counts: a few points that are not on the thing\n"
    "(depth at the edge of a mask) lengthen the box and can turn it. It needs four points that span a volume."
)


def _documented(upstream: Callable[..., Any], note: str) -> str:
    own = inspect.getdoc(upstream)
    return f"{own}\n\n{note}" if own else note


class FridayApi(CapApi):
    """``CapApi`` of one episode, with every motion tool behind the lifecycle gate."""

    def __init__(self, adapter: GatedLiberoAdapter, **options: Any) -> None:
        if not isinstance(adapter, GatedLiberoAdapter):
            raise TypeError(
                "FridayApi is built on a GatedLiberoAdapter, which keeps the native environment behind the gate"
            )
        if "recorder" in options:
            raise TypeError(
                "FridayApi takes no recorder: the public record is written by the gated adapter "
                "and the step budget is read from the episode lifecycle"
            )
        # Raises when no episode is open: the lifecycle and the home configuration that
        # upstream remembers here are those of one episode.
        self._lifecycle = adapter.lifecycle
        if options.get("home_joint_positions") is None and (
            self._lifecycle.charged_steps != self._lifecycle.limits.settle_steps
        ):
            raise RuntimeError(
                "FridayApi built after the first control step of the episode needs home_joint_positions: "
                "upstream would take the present configuration of the arm for its home"
            )
        self._gated = adapter
        self._depth = 0
        super().__init__(adapter, **options)

    def _own_episode(self) -> None:
        try:
            current = self._gated.lifecycle
        except RuntimeError:  # no episode is open
            current = None
        if current is not self._lifecycle:
            raise RuntimeError(
                "this API belongs to an earlier episode of the adapter; build a new one after the reset"
            )

    def _as_action(self, name: str, upstream: Callable[..., Any], args: tuple, kwargs: dict) -> Any:
        if self._depth:
            # Called by another tool of this API: part of the action that is already open.
            return upstream(self, *args, **kwargs)
        self._own_episode()
        lifecycle = self._lifecycle
        if name != "step":
            refusal = lifecycle.refusal()
            if refusal is not None and refusal.kind == "terminated":
                # Upstream is not consulted: some tools plan, or report a target that is
                # already reached as a success, before they send anything.
                return refused_execution_result(refusal, details={"action": name, "action_completed": False})
        sent_before = lifecycle.sent_steps
        asked_before = len(self._gated.monitor_requests)
        self._depth += 1
        try:
            with lifecycle.action(name) as scope:
                result = upstream(self, *args, **kwargs)
        finally:
            self._depth -= 1
        if name == "step":
            return self._settled_step(result)
        return self._settled(name, scope, result, sent_before=sent_before, asked_before=asked_before)

    def _settled_step(self, result: StepResult) -> StepResult:
        """Upstream's result of one step, with the end of the episode told by its public reason."""
        if result.terminated:
            raise RuntimeError(
                "step returned the end flag of the simulator, which stays behind the gate: not passed on"
            )
        # Read, not forced: the step that uses the last of the budget is an ordinary step.
        ended = self._lifecycle.termination_reason
        if ended is None:
            return result
        return dataclasses.replace(
            result, truncated=True, diagnostics={**result.diagnostics, "episode_end": ended.value}
        )

    def _settled(
        self, name: str, scope: ActionScope, result: ExecutionResult, *, sent_before: int, asked_before: int
    ) -> ExecutionResult:
        """Upstream's result of one action, corrected for what the lifecycle did during it."""
        if result.terminated:
            raise RuntimeError(
                f"{name} returned the end flag of the simulator, which stays behind the gate: not passed on"
            )
        lifecycle = self._lifecycle
        # The latch is read, not forced: an action that used the last step of the budget
        # without being refused a step ran to its end.
        ended = lifecycle.termination_reason
        if ended is not None:
            refusal = Refusal("terminated", ended.value)
            own_code = ErrorCode.TRUNCATED
        elif scope.cancelled:
            refusal = Refusal("cancelled", scope.cancel_reason or "cancelled")
            own_code = ErrorCode.CANCELLED
        else:
            return result
        details: dict[str, object] = {"action": name, "action_completed": result.ok}
        if result.error is not None and result.error.code is not own_code:
            # What the action itself ran into, for instance a timeout or a failed native step.
            details["action_error"] = {
                "code": result.error.code.value,
                "message": result.error.message,
                "details": dict(result.error.details),
            }
        asked = self._gated.monitor_requests[asked_before:]
        if asked:
            details["monitor_request"] = dict(asked[-1])
        observation = result.final_observation
        if lifecycle.sent_steps > sent_before:
            # Newer than what upstream's loop saw when the adapter held the arm after it.
            observation = self._gated.latest_observation
        return refused_execution_result(
            refusal,
            steps_executed=result.steps_executed,
            final_observation=observation,
            final_errors=result.final_errors,
            diagnostics=result.diagnostics,
            details=details,
        ).public_view()


def _motion_tool(name: str) -> Callable[..., Any]:
    upstream = getattr(CapApi, name)

    @functools.wraps(upstream)
    def tool(self: FridayApi, *args: Any, **kwargs: Any) -> Any:
        return self._as_action(name, upstream, args, kwargs)

    tool.__doc__ = _documented(upstream, _STEP_NOTE if name == "step" else _ACTION_NOTE)
    return tool


def _task_context_tool() -> Callable[..., Any]:
    upstream = CapApi.get_task_context

    @functools.wraps(upstream)
    def get_task_context(self: FridayApi) -> TaskContext:
        self._own_episode()
        context = upstream(self)
        lifecycle = self._lifecycle
        metadata = dict(context.metadata)
        metadata["episode_max_steps"] = lifecycle.limits.step_budget
        metadata["episode_steps_used"] = lifecycle.charged_steps
        metadata["episode_steps_remaining"] = lifecycle.steps_remaining
        return dataclasses.replace(context, metadata=metadata)

    get_task_context.__doc__ = _documented(upstream, _CONTEXT_NOTE)
    return get_task_context


for _name in MOTION_TOOLS:
    setattr(FridayApi, _name, _motion_tool(_name))
del _name
FridayApi.get_task_context = _task_context_tool()


def public_tool_specs(adapter: GatedLiberoAdapter) -> tuple[ToolSpec, ...]:
    """The public tools a program on this adapter is given, told without opening an episode.

    Upstream's own registration is run on an API object that was never
    initialised: it reads the methods of :class:`FridayApi` and the extensions
    of the adapter, and nothing is built or reset. The specs name, place and
    document the tools; their functions belong to no episode and are not for
    calling. The run entry compares this list with what is registered after
    the reset.
    """
    if not isinstance(adapter, GatedLiberoAdapter):
        raise TypeError("the public tool list is told for a GatedLiberoAdapter")
    shell = object.__new__(FridayApi)
    shell._adapter = adapter
    return tuple(shell.register_tools(ToolRegistry()).all_specs(public_only=True))


def public_api_documentation(adapter: GatedLiberoAdapter) -> str:
    """The public tools of a program on this adapter as a text an offline role is handed.

    The signatures and the texts are those the framework registers (upstream's,
    with the framework's notes; see the framework register). Nothing is built
    or reset.
    """
    parts = [language_documentation(monitor=False), "", "# Public tools of a program", ""]
    holds_any_opening = getattr(adapter, "gripper_holds_intermediate", True)
    for spec in public_tool_specs(adapter):
        text = spec.docstring or "(no description)"
        if spec.name in _GRIPPER_TOOLS and not holds_any_opening:
            text = f"{_GRIPPER_NOTE}\n\n{text}"
        if spec.name in _GEOMETRY_TOOLS:
            text = _GEOMETRY_NOTE if not spec.docstring else f"{_GEOMETRY_NOTE}\n\n{text}"
        parts += [f"## {spec.documented_signature}", "", text, ""]
    return "\n".join(parts)


# How the statements upstream's validation refuses are written; a kind that is not here fails the lookup.
_REFUSED_SYNTAX = {
    "AsyncFunctionDef": "`async def`",
    "Await": "`await`",
    "ClassDef": "`class`",
    "Delete": "`del`",
    "Global": "`global`",
    "ImportFrom": "`from ... import ...`",
    "Nonlocal": "`nonlocal`",
    "With": "`with`",
}
# Names a writer of Python reaches for that the executor does not give. Examples, not a complete list.
NOT_GIVEN_EXAMPLES = (
    "isinstance",
    "type",
    "hasattr",
    "getattr",
    "map",
    "filter",
    "next",
    "iter",
    "open",
    "KeyError",
    "IndexError",
    "AttributeError",
    "ZeroDivisionError",
)


def language_documentation(*, monitor: bool) -> str:
    """The Python a program or a monitor may use, as a text an offline role is handed.

    It is read from upstream's executor (v1.0: its built-in names, its data
    classes, its allowed import, the statements its validation refuses), so
    that it cannot say something else than what runs. Writing it down is a
    correction of the API documentation by the framework (framework register:
    "names of the language"), not something an agent learned.
    """
    names = executor_names()
    what = "monitor" if monitor else "program"
    quoted = lambda items: ", ".join(f"`{item}`" for item in items)  # noqa: E731
    lines = [
        f"# The Python a {what} may use",
        "",
        f"The source of a {what} is checked and then run by a restricted executor. It has these names and no others:",
        "",
        "- the names it defines itself (assignments, `def`, parameters, loop variables);",
        f"- these built-in names: {quoted(names['builtins'])};",
        f"- {' and '.join(f'`import {module}`' for module in names['imports'])}, written exactly so (no `as`, no other import);",
        f"- these data classes: {quoted(names['constructors'])};",
        "- nothing else: a monitor has no tool of the program."
        if monitor
        else "- the tools listed below.",
        "",
        f"Not given, among others: {quoted(NOT_GIVEN_EXAMPLES)}. Catch `Exception` where another exception class "
        "would be named, and compare or convert a value where its type would be tested.",
        "A source that reads a name it does not have fails with `NameError` at the line that reads it."
        + (" A monitor that does so is refused before the episode starts, with the names." if monitor else ""),
        "",
        f"Not allowed: {', '.join(_REFUSED_SYNTAX[kind] for kind in names['refused'])}, "
        "and any name or attribute that begins with an underscore.",
    ]
    return "\n".join(lines)
