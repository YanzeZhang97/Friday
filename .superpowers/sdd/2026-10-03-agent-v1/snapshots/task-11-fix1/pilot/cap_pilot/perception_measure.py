"""Stage A: one pilot state -> perception rows for every working object and view (home views, oracle masks, close-up look)."""
from __future__ import annotations
import numpy as np
import mujoco
from cap_pilot.features import yaw_of
from cap_pilot.harness import perturb_layout
from cap_pilot.perception import (WORKING, BOX_OBJECTS, CAMS, ObjectEstimate, capture, truth_mask, body_geoms, mask_iou, self_signals, max_footprint, GROSS_ERR_M)

VIEWS_HOME = ("multiview", "agentview", "wrist")
LOOK_HEIGHT = 0.20          # hand height above the table top for the close-up look (fingertips 9 cm above the table)
JOINT_SPEED = 0.8           # rad/s: the executor streams 0.04 rad per 20 Hz step


def occluded_fraction(visible_px: int, unoccluded_px: int) -> float:
    if unoccluded_px <= 0:
        return 0.0
    return float(min(1.0, max(0.0, 1.0 - visible_px / unoccluded_px)))


def look_time(q_home, q_look) -> float:
    return float(2.0 * np.max(np.abs(np.asarray(q_look) - np.asarray(q_home))) / JOINT_SPEED)


def set_q_kinematic(scene, q) -> None:
    scene.data.qpos[scene.jadr] = np.asarray(q, float)
    mujoco.mj_forward(scene.model, scene.data)


def unoccluded_masks(scene, name: str, cams, W: int, H: int) -> dict:
    """Truth masks of `name` with the other working objects sunk 1 m below the table (kinematic edit, restored, no physics step)."""
    d = scene.data; saved = d.qpos.copy()
    for other in WORKING:
        if other != name:
            d.qpos[scene.objects[other].joint_adr + 2] -= 1.0
    mujoco.mj_forward(scene.model, d)
    geoms = body_geoms(scene, name)
    out = {c: truth_mask(capture(scene, c, W, H, seg=True).seg, geoms) for c in cams}
    d.qpos[:] = saved
    mujoco.mj_forward(scene.model, d)
    return out


def look_config(kin, home_q, xy, table_top: float, height: float = LOOK_HEIGHT):
    """Hand top-down above (x, y) at `height` over the table, wrist yaw as at home (closing angle pi/2): the camera looks straight down.
    IK attempts in the executor's own order (plain, warm start from home, then the seeds); the cheapest reachable solution wins."""
    pos = np.array([xy[0], xy[1], table_top + height]); quat = kin.hand_quat_topdown(np.pi / 2)
    home_q = np.asarray(home_q, float); best = None
    for kw in [dict(), dict(prev=home_q)] + [dict(init=sd) for sd in kin.SEEDS]:
        res = kin.ik_hand(pos, quat, **kw)
        if res.ok and (best is None or look_time(home_q, res.q) < look_time(home_q, best)):
            best = np.asarray(res.q, float)
    if best is None:
        return None, None
    return best, look_time(home_q, best)


def _wrap_half_pi(a: float) -> float:
    return float((a + np.pi / 2) % np.pi - np.pi / 2)


def _row(layout, k, name, est, p_true, yaw_true, tmask: dict, umask: dict, masks: dict, cam_pos_agent, robot_q, T_look=None, ik_ok=None) -> dict:
    r = {"layout_id": layout.layout_id, "parent_id": layout.parent_id, "band": layout.band, "target": layout.target, "k": k, "obj": name, "invalid": False,
         **est.to_dict(), "true_xy": [float(p_true[0]), float(p_true[1])], "true_yaw": float(yaw_true), "T_look": T_look, "ik_ok": ik_ok,
         "robot_q": [float(v) for v in robot_q], **self_signals(est, max_footprint(name))}
    for cam, key in (("agentview", "agent"), ("robot0_eye_in_hand", "wrist")):
        m = masks.get(cam, (None,))[0]
        r[f"iou_{key}"] = mask_iou(m, tmask[cam]) if (m is not None and cam in tmask) else None
        r[f"visible_px_{key}"] = int(tmask[cam].sum()) if cam in tmask else None
        r[f"unoccluded_px_{key}"] = int(umask[cam].sum()) if cam in umask else None
        r[f"occluded_frac_{key}"] = occluded_fraction(r[f"visible_px_{key}"], r[f"unoccluded_px_{key}"]) if (cam in tmask and cam in umask) else None
    if est.failed or est.center is None:
        r.update({"err_xy": None, "err_norm": None, "err_along_cam": None, "err_perp": None, "yaw_err": None, "z_err": None, "gross": None})
        return r
    e = np.asarray(est.center[:2], float) - np.asarray(p_true[:2], float)
    to_cam = np.asarray(cam_pos_agent[:2], float) - np.asarray(p_true[:2], float); to_cam = to_cam / max(np.linalg.norm(to_cam), 1e-9)
    along = float(e @ to_cam); perp = float(e @ np.array([-to_cam[1], to_cam[0]]))
    r.update({"err_xy": [float(e[0]), float(e[1])], "err_norm": float(np.linalg.norm(e)), "err_along_cam": along, "err_perp": perp,
              "yaw_err": (_wrap_half_pi(est.yaw - yaw_true) if (name in BOX_OBJECTS and est.yaw is not None) else None),
              "z_err": float(est.center[2] - p_true[2]), "gross": bool(np.linalg.norm(e) > GROSS_ERR_M)})
    return r


def measure_state(scene, kin, est, layout, k: int, canonical: dict, with_closeup: bool = True, with_oracle: bool = True) -> list:
    poses, robot_q, _ = perturb_layout(layout, k, scene.home_q)
    chk = scene.set_layout(poses, robot_q=robot_q)
    if not chk.ok:
        return [{"layout_id": layout.layout_id, "parent_id": layout.parent_id, "k": k, "invalid": True, "message": chk.message}]
    robot_q = scene.robot_q()
    frames = est.capture_views(CAMS, seg=True)
    cam_agent = frames["agentview"].t
    rows = []
    for name in WORKING:
        p_true, q_true = scene.object_pose(name)
        yaw_true = yaw_of(q_true, canonical[name])
        geoms = body_geoms(scene, name)
        tmask = {c: truth_mask(frames[c].seg, geoms) for c in frames}
        umask = unoccluded_masks(scene, name, list(frames), est.W, est.H)
        masks = est.masks(frames, name)
        for view in VIEWS_HOME:
            rows.append(_row(layout, k, name, est.estimate_from_masks(frames, name, masks, view), p_true, yaw_true, tmask, umask, masks, cam_agent, robot_q))
        if with_oracle:
            omasks = {c: (tmask[c], 1.0, 1.0, 0.0) for c in frames}
            e = est.estimate_from_masks(frames, name, omasks, "multiview"); e.view = "oracle_multiview"
            rows.append(_row(layout, k, name, e, p_true, yaw_true, tmask, umask, omasks, cam_agent, robot_q))
        if with_closeup:
            q_look, T_look = look_config(kin, robot_q, p_true[:2], scene.table_top)
            if q_look is None:
                e = ObjectEstimate(name, "closeup", failed=True, reason="ik_failed")
                rows.append(_row(layout, k, name, e, p_true, yaw_true, {}, {}, {}, cam_agent, robot_q, T_look=None, ik_ok=False))
            else:
                set_q_kinematic(scene, q_look)
                fr = {"robot0_eye_in_hand": capture(scene, "robot0_eye_in_hand", est.W, est.H, seg=True)}
                m = est.masks(fr, name)
                e = est.estimate_from_masks(fr, name, m, "wrist"); e.view = "closeup"
                tm = {"robot0_eye_in_hand": truth_mask(fr["robot0_eye_in_hand"].seg, geoms)}
                um = unoccluded_masks(scene, name, ["robot0_eye_in_hand"], est.W, est.H)
                rows.append(_row(layout, k, name, e, p_true, yaw_true, tm, um, m, cam_agent, robot_q, T_look=T_look, ik_ok=True))
                set_q_kinematic(scene, robot_q)
    return rows
