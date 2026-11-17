"""Features a monitor declares and the host computes with fixed perception modules.

A monitor has no tool. What it knows of the scene beyond the robot's own
readings and the raw camera frames is what its declaration asks the host to
compute on the frames of its own checks: here, a text segmentation with the
geometry of each candidate. The stand-ins below take the place of the three
public tools of the program API that the module calls.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from cap_harness.contracts import ObjectGeometry, PointCloud, Pose, Segmentation, SegmentationSet
from cap_harness.errors import ApiError, ErrorCode

from friday_agent import features
from friday_agent.features import FeatureHost, FeatureLimits, feature_refusals
from friday_agent.monitoring import FEATURE_MODULES, MonitorRunner
from support import ACTOR, Scripted, says, valid_spec

HANDLE = {"name": "handle", "module": "segment_text_geometry", "camera": "agentview", "prompt": "a handle"}
LIMITS = FeatureLimits(perception_requests_per_episode=4, perception_timeout_s=5.0, min_steps_between_perception_requests=5)


def _spec(*entries, every=5, sources=None, **overrides):
    entries = entries or (HANDLE,)
    base = valid_spec()
    given = dict(base.parameter_sources)
    for entry in entries:
        if isinstance(entry, dict) and "name" in entry:
            given[f"feature_pipeline.{entry['name']}"] = ACTOR
            if "max_requests" in entry:
                given[f"feature_pipeline.{entry['name']}.max_requests"] = ACTOR
    given.update(sources or {})
    fields = dict(
        required_inputs=("robot.joint_positions", *(f"feature.{entry['name']}" for entry in entries if isinstance(entry, dict) and "name" in entry)),
        feature_pipeline=entries,
        check_schedule={"every_n_steps": every, "deadline_s": None, "confirm_hold_steps": 2},
        parameter_sources=given,
    )
    fields.update(overrides)
    return valid_spec(**fields)


class Tools:
    """Stand-ins for ``segment_text``, ``mask_to_point_cloud`` and ``estimate_geometry``; they count their calls."""

    def __init__(self, *, candidates=2, ok=True, raises=None, seconds=0.0, clock=None) -> None:
        self.segmented: list[tuple[str, str]] = []
        self.clouds = 0
        self.candidates, self.ok, self.raises = candidates, ok, raises
        self.seconds, self.clock = seconds, clock

    def segment_text(self, camera_name, text):
        self.segmented.append((camera_name, text))
        if self.clock is not None:
            self.clock.now += self.seconds
        if self.raises is not None:
            raise self.raises
        if not self.ok:
            return SegmentationSet(ok=False, error=ApiError(code=ErrorCode.PROVIDER_ERROR, message="no answer"))
        if not self.candidates:
            # How upstream's SAM3 client says that the service answered and found nothing for the text.
            return SegmentationSet(ok=False, error=ApiError(code=ErrorCode.NO_SEGMENTATION, message="found nothing"))
        found = []
        for number in range(self.candidates):
            mask = np.zeros((4, 6), dtype=bool)
            mask[number : number + 2, 0:3] = True
            found.append(
                Segmentation(
                    mask=mask,
                    label=text,
                    score=0.9 - 0.2 * number,
                    camera_name=camera_name,
                    frame=f"camera/{camera_name}",
                    box_xyxy=np.array([0.0, float(number), 3.0, number + 2.0]),
                )
            )
        return SegmentationSet(ok=True, segmentations=tuple(found))

    def mask_to_point_cloud(self, mask, camera_name):
        self.clouds += 1
        points = np.array([[0.5, 0.1 * self.clouds, 0.2], [0.6, 0.1 * self.clouds, 0.2], [0.5, 0.1 * self.clouds, 0.3]])
        return PointCloud(points=points, frame="robot_base")

    def estimate_geometry(self, cloud):
        centre = cloud.points.mean(axis=0)
        pose = Pose(position=centre, quaternion_wxyz=np.array([1.0, 0.0, 0.0, 0.0]), frame=cloud.frame)
        return ObjectGeometry(pose=pose, extents=np.array([0.1, 0.02, 0.1]), point_count=len(cloud.points))


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _frame(time_s: float):
    return SimpleNamespace(cameras={"agentview": SimpleNamespace(timestamp_s=time_s)}, timestamp_s=time_s)


def _host(tools=None, limits=LIMITS, **options):
    tools = tools if tools is not None else Tools()
    rows: list[dict] = []
    host = FeatureHost(
        segment_text=tools.segment_text,
        mask_to_point_cloud=tools.mask_to_point_cloud,
        estimate_geometry=tools.estimate_geometry,
        limits=limits,
        record=rows.append,
        **options,
    )
    return host, tools, rows


# ------------------------------------------------------------------------- the declaration
def test_a_declaration_may_ask_the_host_for_a_feature_and_tells_it():
    spec = _spec()

    assert spec.feature_requests() == (HANDLE,)
    assert "feature.handle" in spec.required_inputs


def test_a_feature_named_by_a_word_is_the_monitors_own_and_asks_nothing_of_the_host():
    assert valid_spec(feature_pipeline=("first_joint_angle",)).feature_requests() == ()


def test_the_fixed_modules_are_the_ones_the_host_has():
    assert tuple(features.MODULES) == FEATURE_MODULES == ("segment_text_geometry",)


@pytest.mark.parametrize(
    "entry",
    [
        {**HANDLE, "module": "ask_a_model"},
        {**HANDLE, "prompt": ""},
        {**HANDLE, "prompt": 7},
        {**HANDLE, "camera": ""},
        {**HANDLE, "name": "Handle One"},
        {**HANDLE, "name": ""},
        {**HANDLE, "max_requests": 0},
        {**HANDLE, "max_requests": 2.5},
        {**HANDLE, "every_n_checks": 2},
        {key: value for key, value in HANDLE.items() if key != "prompt"},
        7,
    ],
)
def test_a_feature_request_that_is_not_well_formed_is_refused(entry):
    with pytest.raises(ValueError, match="feature_pipeline"):
        _spec(entry) if isinstance(entry, dict) and entry.get("name") else valid_spec(feature_pipeline=(entry,))


def test_two_features_need_two_names():
    with pytest.raises(ValueError, match="more than once"):
        _spec(HANDLE, {**HANDLE, "prompt": "another"})


def test_a_feature_that_no_input_names_and_an_input_that_no_feature_gives_are_refused():
    with pytest.raises(ValueError, match="feature.handle"):
        _spec(required_inputs=("robot.joint_positions",))
    with pytest.raises(ValueError, match="feature.door"):
        _spec(required_inputs=("robot.joint_positions", "feature.handle", "feature.door"))


def test_the_choice_of_a_feature_and_its_numbers_need_a_source():
    with pytest.raises(ValueError, match="feature_pipeline.handle"):
        valid_spec(required_inputs=("robot.joint_positions", "feature.handle"), feature_pipeline=(HANDLE,))
    capped = {**HANDLE, "max_requests": 3}
    sources = {**valid_spec().parameter_sources, "feature_pipeline.handle": ACTOR}
    with pytest.raises(ValueError, match="feature_pipeline.handle.max_requests"):
        valid_spec(
            required_inputs=("robot.joint_positions", "feature.handle"), feature_pipeline=(capped,), parameter_sources=sources
        )
    assert _spec(capped).feature_requests() == (capped,)


def test_a_feature_changes_the_identity_of_a_declaration():
    assert _spec().content_hash() != _spec({**HANDLE, "prompt": "a grey handle"}).content_hash()


# --------------------------------------------------------------- what may be asked of the host
def test_a_declaration_is_held_to_the_resource_limits_before_an_episode():
    assert feature_refusals(_spec(), LIMITS, cameras=("agentview", "robot0_eye_in_hand")) == ()
    assert feature_refusals(valid_spec(), LIMITS, cameras=("agentview",)) == ()
    assert feature_refusals(_spec(every=4), LIMITS, cameras=("agentview",)) == (
        "perception_more_often_than_every_5_steps:joint_progress",
    )
    assert feature_refusals(_spec(), LIMITS, cameras=("frontview",)) == ("feature_camera_not_there:joint_progress:handle",)
    assert feature_refusals(_spec(), None, cameras=("agentview",)) == ("feature_limits_not_given:joint_progress",)


@pytest.mark.parametrize("change", [{"perception_requests_per_episode": 0}, {"perception_timeout_s": 0.0}, {"min_steps_between_perception_requests": 0}])
def test_limits_are_positive(change):
    with pytest.raises(ValueError):
        FeatureLimits(**{**LIMITS.__dict__, **change})


def test_the_limits_of_a_campaign_are_its_monitoring_resource_limits():
    from pathlib import Path

    from friday_agent.campaign import load_campaign

    campaign = load_campaign(Path(__file__).resolve().parents[2] / "configs" / "campaign-w0.yaml")
    assert FeatureLimits.of_campaign(campaign) == FeatureLimits(
        perception_requests_per_episode=450, perception_timeout_s=5.0, min_steps_between_perception_requests=5
    )  # 200 until round 4; 300 from round 5 (the user's instruction of 2026-11-15, item 3); 450 from round 9, with 4,500
    # control steps (the instruction of 2026-11-16, item 5): each time raised with the step budget of an episode


# ------------------------------------------------------------------------------ computing
def test_a_feature_is_one_segmentation_with_the_geometry_of_each_candidate():
    host, tools, rows = _host()

    inputs = host.compute(_spec(), _frame(1.25))

    assert set(inputs) == {"feature.handle"} and tools.segmented == [("agentview", "a handle")] and tools.clouds == 2
    given = inputs["feature.handle"]
    assert given.valid is True and given.source == "perception" and given.time_s == 1.25
    value = given.value
    assert value["ok"] is True and value["module"] == "segment_text_geometry" and value["request_index"] == 1
    assert [candidate["index"] for candidate in value["candidates"]] == [0, 1]
    first = value["candidates"][0]
    assert first["score"] == pytest.approx(0.9) and first["box_xyxy"] == (0.0, 0.0, 3.0, 2.0) and first["mask_pixels"] == 6
    assert first["point_count"] == 3 and first["frame"] == "robot_base"
    # Along the frame's own axes, from the points: the mean, the smallest and the largest, their difference.
    assert first["centroid_xyz_m"] == pytest.approx((0.5333333, 0.1, 0.2333333))
    assert first["aabb_min_xyz_m"] == pytest.approx((0.5, 0.1, 0.2)) and first["aabb_max_xyz_m"] == pytest.approx((0.6, 0.1, 0.3))
    assert first["aabb_size_xyz_m"] == pytest.approx((0.1, 0.0, 0.1))
    # The oriented box is the program's `estimate_geometry`: its sizes along its own axes, with those axes.
    assert first["obb_size_m"] == (0.1, 0.02, 0.1) and first["obb_error"] is None
    assert first["obb_axes_xyz"] == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    assert first["obb_quaternion_wxyz"] == (1.0, 0.0, 0.0, 0.0)
    assert first["obb_center_xyz_m"] == pytest.approx((0.5333333, 0.1, 0.2333333))
    assert value["candidates"][1]["centroid_xyz_m"][1] == pytest.approx(0.2)


def test_a_feature_says_which_geometry_it_tells_and_no_longer_tells_the_ambiguous_one():
    from friday_agent.geometry_stats import GEOMETRY_FIELDS, GEOMETRY_SCHEMA

    host, _, rows = _host()

    value = host.compute(_spec(), _frame(1.25))["feature.handle"].value

    assert value["geometry_schema"] == GEOMETRY_SCHEMA == 2 and rows[0]["value"]["geometry_schema"] == 2
    for candidate in value["candidates"]:
        assert set(GEOMETRY_FIELDS) <= set(candidate)
        # Sizes of an oriented box under a name that read as sizes along x, y and z, without the orientation.
        assert "extents_xyz" not in candidate and "center_xyz" not in candidate


def test_what_a_feature_gives_is_plain_data_that_a_monitor_in_its_worker_can_be_sent():
    from friday_agent.isolation import wire

    host, _, _ = _host()
    value = host.compute(_spec(), _frame(0.5))["feature.handle"].value

    assert wire.unpack(wire.pack(value)) == value


def test_every_request_is_a_public_row_with_what_was_asked_and_what_it_cost():
    clock = Clock()
    host, _, rows = _host(Tools(seconds=0.75, clock=clock), clock=clock)

    host.compute(_spec(), _frame(1.0))

    (row,) = rows
    assert row["monitor"] == "joint_progress" and row["feature"] == "handle" and row["frame_time_s"] == 1.0
    assert "step_index" not in row  # the record stamps a row with the step it was written at
    assert row["module"] == "segment_text_geometry" and row["camera"] == "agentview" and row["prompt"] == "a handle"
    assert row["request_index"] == 1 and row["wall_ms"] == pytest.approx(750.0)
    assert row["valid"] is True and row["source"] == "perception" and len(row["value"]["candidates"]) == 2


def test_no_candidate_is_an_answer_and_a_failed_request_is_not_evidence():
    nothing, _, _ = _host(Tools(candidates=0))
    failed, _, failed_rows = _host(Tools(ok=False))
    raising, _, raising_rows = _host(Tools(raises=ConnectionError("http://127.0.0.1:8114 refused")))

    empty = nothing.compute(_spec(), _frame(1.0))["feature.handle"]
    assert empty.valid is True and empty.value["candidates"] == ()
    refused = failed.compute(_spec(), _frame(1.0))["feature.handle"]
    assert refused.valid is False and refused.source == "provider_failed" and refused.value["ok"] is False
    raised = raising.compute(_spec(), _frame(1.0))["feature.handle"]
    assert raised.valid is False and raised.source == "provider_raised:ConnectionError"
    # The text of a provider's error can name an endpoint of the host: only its type is told.
    assert "8114" not in repr(raised.value) and "8114" not in repr(raising_rows)
    assert failed_rows[0]["valid"] is False


def test_a_request_that_took_longer_than_the_limit_is_not_evidence():
    clock = Clock()
    host, _, rows = _host(Tools(seconds=5.5, clock=clock), clock=clock)

    late = host.compute(_spec(), _frame(1.0))["feature.handle"]

    assert late.valid is False and late.source == "timeout" and rows[0]["source"] == "timeout"


def test_beyond_the_requests_of_an_episode_nothing_is_asked_and_the_input_is_not_evidence():
    host, tools, rows = _host()
    for step in (5, 10, 15, 20):
        assert host.compute(_spec(), _frame(step * 0.05))["feature.handle"].valid

    over = host.compute(_spec(), _frame(1.25))["feature.handle"]

    assert over.valid is False and over.source == "request_limit:episode" and len(tools.segmented) == 4
    assert rows[-1]["source"] == "request_limit:episode" and rows[-1]["wall_ms"] == 0.0
    host.start_episode()
    assert host.compute(_spec(), _frame(0.25))["feature.handle"].valid


def test_a_feature_keeps_to_the_number_of_requests_its_declaration_gives():
    host, tools, _ = _host()
    spec = _spec({**HANDLE, "max_requests": 1})

    assert host.compute(spec, _frame(0.25))["feature.handle"].valid
    again = host.compute(spec, _frame(0.5))["feature.handle"]

    assert again.valid is False and again.source == "request_limit:feature" and len(tools.segmented) == 1


def test_a_candidate_whose_geometry_cannot_be_computed_is_told_without_it():
    tools = Tools()

    def no_cloud(mask, camera_name):
        raise ValueError("no valid depth under the mask")

    host, _, _ = _host(tools)
    host._mask_to_point_cloud = no_cloud

    value = host.compute(_spec(), _frame(0.25))["feature.handle"].value

    first = value["candidates"][0]
    assert value["ok"] is True and first["point_count"] == 0 and first["frame"] is None
    assert all(first[name] is None for name in ("centroid_xyz_m", "aabb_size_xyz_m", "p05_xyz_m", "obb_size_m", "obb_axes_xyz"))
    assert first["geometry_error"] == "ValueError" and first["score"] == pytest.approx(0.9)


def test_a_candidate_without_a_volume_keeps_its_statistics_along_the_frame():
    tools = Tools()

    def no_box(cloud):
        raise ValueError("point cloud is degenerate and has no finite 3D bounding box")

    host, _, _ = _host(tools)
    host._estimate_geometry = no_box

    first = host.compute(_spec(), _frame(0.25))["feature.handle"].value["candidates"][0]

    assert first["point_count"] == 3 and first["aabb_size_xyz_m"] == pytest.approx((0.1, 0.0, 0.1))
    assert first["obb_size_m"] is None and first["obb_error"] == "ValueError" and "geometry_error" not in first


# ------------------------------------------------------------------- with the monitor runner
def test_a_monitor_judges_on_the_feature_of_its_check_and_is_unknown_without_it():
    host, _, _ = _host()
    spec = _spec()
    monitor = Scripted(says())
    runner = MonitorRunner(spec, monitor)
    joints = {"robot.joint_positions": features.PublicInput(np.zeros(7), 0.25)}

    assert runner.due(5) and not runner.due(4) and runner.due(4, force=True)
    with_feature = runner.update(
        inputs={**joints, **host.compute(spec, _frame(0.25))},
        action_intent={},
        receipt={},
        decision_time=0.25,
        step_index=5,
    )
    without = runner.update(
        inputs={"robot.joint_positions": features.PublicInput(np.zeros(7), 0.5)},
        action_intent={},
        receipt={},
        decision_time=0.5,
        step_index=10,
    )

    assert with_feature.validity["valid"] is True
    assert monitor.calls[0]["observation"]["inputs"]["feature.handle"]["candidates"][0]["point_count"] == 3
    assert without.goal_status == "unknown" and without.validity["reasons"] == ("missing_input:feature.handle",)
