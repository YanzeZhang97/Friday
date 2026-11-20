"""The plain functions of Friday's motion service. Its planning is exercised by its own self-test on a GPU."""

from __future__ import annotations

import numpy as np
import pytest

from friday_agent import motion, motion_service


def test_the_spheres_of_a_request_are_checked_before_anything_is_planned():
    assert motion_service.spheres_of(None) is None
    assert motion_service.spheres_of([[0.5, 0.0, 0.2, 0.04]]).shape == (1, 4)
    for bad in ([], [[0.5, 0.0, 0.2]], [[0.5, 0.0, 0.2, 0.0]], [[0.5, 0.0, 0.2, 0.5]], [[9.0, 0.0, 0.2, 0.04]], [[0.5, 0.0, float("nan"), 0.04]], "spheres", [[0.5, 0.0, 0.2, 0.04]] * 5):
        with pytest.raises(ValueError):
            motion_service.spheres_of(bad)


def test_the_service_has_room_for_what_the_client_sends():
    # The two sides name the same number of slots: a carried bottle covered by the client is accepted by the service.
    bottle = motion.things_of([{"shape": "cylinder", "bottom": [0.6, 0.2, 0.1], "top": [0.6, 0.2, 0.3], "radius": 0.035}], "carried")
    assert motion.CARRIED_SLOTS == motion_service.MAX_SPHERES
    assert motion_service.spheres_of(motion.cover(bottle).tolist()).shape == (4, 4)


def test_the_rotation_from_where_the_hand_started_is_told_in_degrees():
    down = np.array([0.0, 1.0, 0.0, 0.0])
    tilted = np.array([np.cos(np.radians(95)), np.sin(np.radians(95)), 0.0, 0.0])  # 10 degrees further about the same axis
    told = motion_service.rotation_deg(np.stack([down, -down, tilted]), down)

    assert told[0] == pytest.approx(0.0, abs=1e-6) and told[1] == pytest.approx(0.0, abs=1e-6)  # q and -q are one orientation
    assert told[2] == pytest.approx(10.0, abs=1e-6)


def test_holding_an_orientation_is_judged_against_the_start_and_the_goal_not_against_the_start_alone():
    """A path whose start is a few degrees off the goal's orientation has to turn by that much: that is reaching the
    goal, not losing the orientation. What counts is how far the hand is, at any waypoint, from the nearer of the
    two (found on a recorded scene, 2026-11-20: every carry from a configuration of the other solver was refused)."""
    def about_x(degrees):
        return np.array([np.cos(np.radians(90 + degrees / 2)), np.sin(np.radians(90 + degrees / 2)), 0.0, 0.0])

    start, goal = about_x(0.0), about_x(7.0)
    straight = np.stack([about_x(angle) for angle in np.linspace(0.0, 7.0, 15)])
    wandering = np.stack([about_x(angle) for angle in (0.0, -6.0, -12.0, -6.0, 0.0, 3.5, 7.0)])

    assert motion_service.hold_deviation_deg(straight, start, goal) == pytest.approx(3.5, abs=1e-6)  # halfway between the two
    assert motion_service.hold_deviation_deg(wandering, start, goal) == pytest.approx(12.0, abs=1e-6)
    assert motion_service.hold_deviation_deg(np.stack([start, start]), start, start) == pytest.approx(0.0, abs=1e-6)


def test_a_refusal_is_answered_short_enough_for_the_client_to_read_its_kind():
    long = {"message": "cuRobo goal state infeasible (scene_collision)", "failure_kind": "goal_scene_collision", "start_state_feasible": True, "goal_state_feasible": False, "constraints_goal": {"x": list(range(400))}}
    status, body = motion_service.compact_refusal(long)

    assert status == 422 and body == {"failure_kind": "goal_scene_collision", "message": "cuRobo goal state infeasible (scene_collision)", "start_state_feasible": True, "goal_state_feasible": False}
    assert len(str({"detail": body})) < 512  # upstream's client keeps the first 512 characters of an answer
    assert motion_service.compact_refusal("cuRobo IK target is unreachable") == (422, {"failure_kind": "not_given", "message": "cuRobo IK target is unreachable"})
    # A scene without a usable point says nothing about a motion: a request that could not be served, not a refusal.
    assert motion_service.compact_refusal("scene contains only robot points")[0] == 400
