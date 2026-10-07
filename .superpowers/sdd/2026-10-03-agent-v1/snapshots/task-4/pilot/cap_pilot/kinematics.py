"""pyroki-based FK/IK for the Panda in the LIBERO scene. Frames verified against MuJoCo (probe, 0.5 mm)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from cap_pilot import bootstrap
bootstrap.setup(None)
import jax.numpy as jnp  # noqa: E402
from aspire.sim.cap.integrations.motion.pyroki_context import get_pyroki_context  # noqa: E402
from aspire.sim.cap.integrations.motion import pyroki_snippets as pks  # noqa: E402


@dataclass
class IKResult:
    q: np.ndarray
    pos_err: float
    ang_err_deg: float
    ok: bool


def q_to_rot(q) -> Rot:
    return Rot.from_quat([q[1], q[2], q[3], q[0]])


def rot_to_q(r: Rot) -> np.ndarray:
    x, y, z, w = r.as_quat()
    return np.array([w, x, y, z])


class Kin:
    HAND_TO_TCP = 0.097   # metres from panda_hand origin to the pad centre along hand z (== MuJoCo gripper0_eef)
    SEEDS = [np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, 0.785]),
             np.array([0.0, 0.3, 0.0, -2.0, 0.0, 2.3, 0.785]),
             np.array([0.0, -0.161, 0.0, -2.445, 0.0, 2.227, -2.356])]

    def __init__(self, base_pos):
        ctx = get_pyroki_context("panda_description", target_link_name="panda_hand")
        self.robot = ctx.robot
        self.base_pos = np.asarray(base_pos, float)
        self.link_hand = self.robot.links.names.index("panda_hand")
        self.lower = np.array(self.robot.joints.lower_limits)[:7]
        self.upper = np.array(self.robot.joints.upper_limits)[:7]
        self._warm_up()

    def _warm_up(self) -> None:
        """Trigger the JAX JIT compilation of every IK variant once, so planning budgets are not spent compiling."""
        pos = self.base_pos + np.array([0.45, 0.0, 0.35])
        quat = self.hand_quat_topdown(0.0)
        self.ik_hand(pos, quat)
        self.ik_hand(pos, quat, prev=self.SEEDS[0])
        self.ik_hand(pos, quat, init=self.SEEDS[0])
        self.ik_hand(pos, quat, prev=self.SEEDS[0], init=self.SEEDS[1])

    def _fk(self, q7: np.ndarray) -> np.ndarray:
        fk = np.array(self.robot.forward_kinematics(jnp.array(np.concatenate([q7, [0.02]]))))
        return fk[self.link_hand]

    def fk_hand(self, q7):
        w = self._fk(np.asarray(q7, float))
        return w[4:] + self.base_pos, w[:4]

    def fk_tcp(self, q7) -> np.ndarray:
        p, q = self.fk_hand(q7)
        return p + q_to_rot(q).apply([0.0, 0.0, self.HAND_TO_TCP])

    def within_limits(self, q, margin: float = 0.02) -> bool:
        return bool(np.all(q > self.lower + margin) and np.all(q < self.upper - margin))

    def ik_hand(self, pos, quat, prev=None, init=None) -> IKResult:
        target = np.asarray(pos, float) - self.base_pos
        quat = np.asarray(quat, float)
        if prev is None and init is None:
            cfg = pks.solve_ik(robot=self.robot, target_link_name="panda_hand", target_wxyz=quat, target_position=target)
        else:
            base = prev if prev is not None else init
            pv = np.concatenate([np.asarray(base, float), [0.02]])
            # warm-start from the seed (or from prev): without it the solver starts at the URDF default configuration
            # and consecutive waypoints hop between IK branches (measured: 5.8 rad of joint motion for a 27 cm descent)
            ini = np.concatenate([np.asarray(init if init is not None else prev, float), [0.02]])
            cfg = pks.solve_ik_vel_cost(robot=self.robot, target_link_name="panda_hand", target_wxyz=quat,
                                        target_position=target, prev_cfg=pv, initial_cfg=ini)
        q = np.array(cfg[:7], float)
        p, qq = self.fk_hand(q)
        pos_err = float(np.linalg.norm(p - np.asarray(pos, float)))
        ang = float(np.degrees((q_to_rot(qq).inv() * q_to_rot(quat)).magnitude()))
        return IKResult(q, pos_err, ang, pos_err < 0.005 and ang < 3.0 and self.within_limits(q))

    def ik_tcp(self, tcp_pos, quat, prev=None, init=None) -> IKResult:
        hand = np.asarray(tcp_pos, float) - q_to_rot(quat).apply([0.0, 0.0, self.HAND_TO_TCP])
        return self.ik_hand(hand, quat, prev=prev, init=init)

    @staticmethod
    def hand_quat_topdown(closing_angle: float) -> np.ndarray:
        """Hand z pointing down; the fingers close along the world direction (cos a, sin a), a = closing_angle.

        At the native home posture the hand is Rx(pi) and the pads sit at +-y, i.e. closing angle pi/2; hence the
        pi/2 offset below. Verified in the collision tests (a can at +y is hit by closing_angle = pi/2).
        """
        return rot_to_q(Rot.from_euler("z", closing_angle - np.pi / 2) * Rot.from_euler("x", np.pi))
