# pilot/tests/_agent_fakes.py
"""Fakes shared by the agent's routine and loop tests (no scene, no server): a routines.Context over the pilot's synthetic frames, fake SAM3 and a fake
Molmo. The fake Molmo's point is a pixel of the 2x frame it is shown (128 x 96): (30, 30) lands in the fake text block at columns 10..20 of the 1x frame,
(90, 30) in the block at columns 40..50; a point outside both blocks gets a 9-pixel point mask that `fit_obb` rejects (fewer than 10 points)."""
import os
from types import SimpleNamespace
import numpy as np
from cap_pilot.agent import routines as R
from cap_pilot.agent.capability import CapabilityTable, load_priors
from cap_pilot.agent.knowledge import Knowledge
from cap_pilot.agent.oracle_user import OracleTaskGiver
from cap_pilot.scenecfg import SCENES
from tests.test_grounding import _frames
from tests.test_observe_measure import _fr, _setup

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS_PATH = os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")
PAIRS = {("ketchup", "tomato sauce")}
VOCAB = "alphabet soup, cream cheese box, ketchup, tomato sauce"


class FakeScene:
    """The scene attributes the routines read without the simulator. `world_state` fails the test unless `positions` is given (then: those objects at
    those positions, read at each call, identity quaternion; the loop's truth refresh reads them) or `plannable` (then: no poses)."""
    table_top = 0.4368
    base_pos = np.array([-0.51, 0.0, 0.42])

    def __init__(self, plannable: bool = False, positions: dict | None = None):
        self.plannable, self.positions = plannable, positions

    def world_state(self):
        if self.positions is not None:
            q = np.array([1.0, 0.0, 0.0, 0.0])
            return SimpleNamespace(poses={n: (np.asarray(p, float), q) for n, p in self.positions.items()}, robot_q=np.zeros(7))
        if not self.plannable:
            raise AssertionError("this fake test never plans")
        return SimpleNamespace(poses={}, robot_q=np.zeros(7))


def visible_everywhere(fh, center):
    """Stand-in for `marked.visible`: every candidate projects to pixel (10, 10) of the 2x frame and is visible."""
    return {"uv": (10, 10), "visible": True, "occluded": False, "z": 1.0}


def table() -> CapabilityTable:
    return CapabilityTable(load_priors(PRIORS_PATH), "t")


def fake_ctx(molmo, truth: dict | None = None, tag: str = "s0", pairs: set | None = None, scene=None) -> R.Context:
    """A Context for scene 1's names over the synthetic frames (1x: tests.test_observe_measure._fr, 2x: tests.test_grounding._frames). The oracle reads
    `truth` itself (the same dict object), so a test can change it in place; the default scene's world state reports the same dict's positions."""
    memo, est, hybrid = _setup(molmo)
    t = {} if truth is None else truth
    return R.Context(scene=(scene if scene is not None else FakeScene(positions=t)), est=est, hybrid=hybrid, molmo=molmo, kin=None, world=None, prim=None,
                     cfg=SCENES["scene1"], canonical={}, table=table(), knowledge=Knowledge("scene1"), oracle=OracleTaskGiver(lambda: t), geometry=None,
                     corrector=None, pairs=(PAIRS if pairs is None else pairs), vocab=VOCAB, frames=_fr(), frames_hi=_frames(128, 96), tag=tag, keep=[],
                     clouds={}, save_image=None)
