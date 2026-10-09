"""Kitchen scene configuration for the drawer probe package (design notes Section 2). Our own BDDL: the wooden cabinet of the LIBERO
KITCHEN_SCENE tasks plus scene 2's HOPE objects, so that the pilot's grasp families and measured specs apply (privilege P4)."""
from __future__ import annotations
import os
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
LEVELS = ("top", "middle", "bottom")


@dataclass(frozen=True)
class KitchenConfig:
    name: str
    bddl: str
    movable: tuple          # free-joint objects the scene tracks (all graspable; the cabinet is an articulated fixture, not listed here)
    fixtures: tuple         # none among the free-joint bodies
    cabinet: str            # the articulated fixture's name prefix
    levels: tuple           # drawer levels in the model
    box_like: frozenset     # box grasp family
    low_objects: tuple      # objects that fit the drawer cavity (about 6 cm tall)
    prompts: dict           # SAM3 text prompts (probe part (b))
    parking: tuple          # (x, y) spots for graspable objects outside a layout's working set, far from the cabinet and the zones
    specs_json: str | None
    cameras: tuple          # cameras the visual witness W2 uses

    @property
    def graspable(self) -> tuple:
        return tuple(n for n in self.movable if n not in self.fixtures)

    def ordered(self, names) -> tuple:
        wanted = set(names)
        return tuple(n for n in self.movable if n in wanted)


KITCHEN_B = KitchenConfig(
    "kitchen_b", os.path.join(ASSETS, "kitchen_drawer_b.bddl"),
    ("cream_cheese_1", "butter_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "milk_1", "orange_juice_1"), (),
    "wooden_cabinet_1", LEVELS, frozenset({"cream_cheese_1", "butter_1"}), ("cream_cheese_1", "butter_1"),
    {"cream_cheese_1": "cream cheese box", "butter_1": "butter", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce",
     "ketchup_1": "ketchup", "milk_1": "milk", "orange_juice_1": "orange juice"},
    ((-0.40, 0.45), (-0.20, 0.52), (0.00, 0.52), (0.20, 0.52), (0.40, 0.45), (0.42, 0.22), (-0.44, 0.25)),
    os.path.join(os.path.dirname(HERE), "specs_scene2.json"),
    ("robot0_eye_in_hand", "sideview", "agentview"))
KITCHENS = {"kitchen_b": KITCHEN_B}
