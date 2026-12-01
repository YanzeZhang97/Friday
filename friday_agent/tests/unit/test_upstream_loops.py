"""An episode sent as before framework 0.34.0: upstream's loops and the tools of framework 0.33.1 (framework 0.36.0).

The user's decision of 2026-11-30 (PROJECT.md D88): "Use the Round 30 executor and tool boundary you proposed,
including the upstream execution loops, `plan_motion` and `check_motion`. The later tracking and release-check
changes remain outside this trial."
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from support import Rig, trajectory
from test_motion_api import events

from friday_agent import development, trajectory as exports
from friday_agent.api import FridayApi, UpstreamLoopsApi, api_class, public_api_documentation, public_tool_specs
from friday_agent.campaign import load_campaign
from friday_agent.libero_episode import MOTION_EXECUTIONS, UPSTREAM_LOOPS, EpisodePlan

CAMPAIGN = load_campaign(development.Path(development.__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
RELEASE_TOOLS = {"check_release", "execute_release"}
SENDING = ("execute_trajectory", "move_to_pose", "move_to_joints", "go_home")


def _seed_plan() -> EpisodePlan:
    return EpisodePlan(
        name="bowl-in-top-drawer", purpose="development_collection", suite="libero_goal_swap", task_id=3, task_name="open_the_top_drawer_and_put_the_bowl_inside",
        init_mode="saved", seed=1, program=development.Path("program.py"), program_sha256="0" * 64, step_budget=4500, native_horizon=4500, wall_clock_s=1800.0,
    )


def rig(tmp_path, tracked: bool) -> Rig:
    (tmp_path / str(tracked)).mkdir(parents=True, exist_ok=True)
    made = Rig(tmp_path / str(tracked), budget=400, tracking=tracked)
    made.reset()
    return made


def test_the_api_of_an_episode_is_chosen_by_how_its_adapter_sends(tmp_path):
    assert api_class(rig(tmp_path, True).adapter) is FridayApi
    assert api_class(rig(tmp_path, False).adapter) is UpstreamLoopsApi
    assert type(rig(tmp_path / "again", False).api()) is UpstreamLoopsApi


def test_an_adapter_of_upstreams_loops_is_given_the_tools_of_before_and_no_tool_of_a_release(tmp_path):
    followed = {spec.name for spec in public_tool_specs(rig(tmp_path, True).adapter)}
    before = {spec.name for spec in public_tool_specs(rig(tmp_path, False).adapter)}

    assert followed - before == RELEASE_TOOLS and before - followed == set()
    assert {"plan_motion", "check_motion", *SENDING} <= before


def test_the_documentation_of_upstreams_loops_tells_nothing_of_a_followed_path_or_a_release(tmp_path):
    text = public_api_documentation(rig(tmp_path, False).adapter)
    present = public_api_documentation(rig(tmp_path, True).adapter)

    for word in ("tracking", "followed by what the joints are measured", "check_release", "execute_release", "0.34.0", "0.35.0"):
        assert word not in text, word
    assert "tracking_stalled" in present and "## check_release" in present
    for name in SENDING:
        assert "tracking" not in getattr(UpstreamLoopsApi, name).__doc__ and "tracking" in getattr(FridayApi, name).__doc__
    # Everything but the notes on following is the same text: the gate, the rule of a checked path, the planner's notes.
    assert UpstreamLoopsApi.execute_trajectory.__doc__ in FridayApi.execute_trajectory.__doc__
    assert UpstreamLoopsApi.plan_motion.__doc__ == FridayApi.plan_motion.__doc__ and UpstreamLoopsApi.check_motion.__doc__ == FridayApi.check_motion.__doc__


def test_the_tools_of_upstreams_loops_send_upstreams_loops_and_their_rows_tell_no_tracking(tmp_path):
    made = rig(tmp_path, False)
    api = made.api()
    before = len(made.envs[-1].actions)

    done = api.execute_trajectory(trajectory(made.adapter, steps=4, delta=0.05))
    api.move_to_joints(np.asarray(made.adapter.get_robot_state().joint_positions["primary"]) + 0.02, max_steps=5)

    sent = np.stack(made.envs[-1].actions[before:])
    assert done.ok and "tracking" not in done.diagnostics
    assert float(np.max(np.abs(sent[:4, :7]))) / 20.0 > 0.012  # a waypoint a control step: more than the pace of a followed path
    assert events(made, "motion_tracking") == [] and events(made, "release_check") == []
    assert all("tracking" not in row for row in events(made, "action_execution"))
    assert "motion_tracking" not in made.recorder.resets[-1]


def test_a_plan_names_how_its_motions_are_sent_or_leaves_it_out():
    plan = _seed_plan()

    assert plan.motion_execution is None and MOTION_EXECUTIONS == (UPSTREAM_LOOPS,) == ("upstream_loops",)
    named = dataclasses.replace(plan, motion_execution=UPSTREAM_LOOPS)
    assert named.describe()["motion_execution"] == "upstream_loops" and plan.describe()["motion_execution"] is None
    with pytest.raises(ValueError, match="motion_execution"):
        dataclasses.replace(plan, motion_execution="followed")
    # A summary written before the entry existed describes a plan of the default.
    told = {key: value for key, value in named.describe().items() if key != "motion_execution"}
    assert development._plan_of_summary(told).motion_execution is None
    assert development._plan_of_summary(named.describe()).motion_execution == "upstream_loops"


def test_the_campaigns_execution_fields_name_the_option_only_when_it_is_asked():
    assert "motion_execution" not in development.execution_fields(CAMPAIGN)
    assert development.execution_fields(CAMPAIGN, execution="upstream_loops")["motion_execution"] == "upstream_loops"
    with pytest.raises(ValueError, match="upstream_loops"):
        development.execution_fields(CAMPAIGN, execution="something else")


def test_the_adapter_of_a_plan_tracks_unless_the_plan_names_upstreams_loops(monkeypatch):
    import sys
    import types

    from friday_agent import libero_episode
    from friday_agent.adapters import libero_gated

    seen = []

    class Registry:
        def resolve(self, suite, task_id):
            return types.SimpleNamespace(task_name=_seed_plan().task_name)

    monkeypatch.setitem(sys.modules, "cap_harness.libero.registry", types.SimpleNamespace(LiberoSuiteRegistry=Registry))
    monkeypatch.setattr(libero_gated, "GatedLiberoAdapter", lambda **options: seen.append(options["tracking"]) or object())

    libero_episode.real_adapter(_seed_plan(), sink=None, recorder=None)
    libero_episode.real_adapter(dataclasses.replace(_seed_plan(), motion_execution="upstream_loops"), sink=None, recorder=None)

    assert seen == [True, False]


def test_the_text_of_an_export_tells_of_followed_paths_only_for_a_record_that_can_hold_them():
    run = {"camera_size": (512, 800), "capture": {"keyframe_stride_steps": 20}}
    before = exports._readme(run, "recorded", coded=False, actions=True)
    followed = exports._readme(run, "recorded", coded=False, actions=True, followed=True)

    for word in ("0.34.0", "0.35.0", "tracking", "release"):
        assert word not in before, word
    assert "`checked_path` false |" in before and "rows `motion_tracking`" in followed and "rows `release_check` and `release_execution`" in followed
