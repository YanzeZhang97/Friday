"""Scene configurations: which LIBERO task, which bodies move, what the estimator is asked, which objects are box-like,
where objects outside a layout's working set are parked. Scene 1 reproduces the pilot's constants."""
from __future__ import annotations
import os
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))


@dataclass(frozen=True)
class SceneConfig:
    name: str
    task_id: int
    movable: tuple          # bodies with a free joint the harness tracks, fixtures included
    fixtures: tuple         # never estimated, never grasped, placed at fixed poses (the basket)
    prompts: dict           # SAM3 text prompt per graspable object
    box_like: frozenset     # box grasp family (closing across the short side at the box's yaw)
    parking: tuple          # (x, y) spots for graspable objects outside a layout's working set, assigned in name order
    specs_json: str | None  # measured dimensions (None: layouts.SPECS defaults)
    suite: str = "libero_90"  # the LIBERO benchmark suite task_id indexes (bench plan Task 1, user's decision 2026-10-11); the pilot's scenes are libero_90

    @property
    def graspable(self) -> tuple:
        return tuple(n for n in self.movable if n not in self.fixtures)

    def ordered(self, names) -> tuple:
        """`names` in the scene's object order (the estimation order fixes the estimator's random draws)."""
        wanted = set(names)
        return tuple(n for n in self.movable if n in wanted)


SCENE1 = SceneConfig("scene1", 47, ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1"), ("basket_1",),
                     {"cream_cheese_1": "cream cheese box", "alphabet_soup_1": "alphabet soup", "tomato_sauce_1": "tomato sauce", "ketchup_1": "ketchup"},
                     frozenset({"cream_cheese_1"}), ((-0.30, -0.42),), None)
SCENE2 = SceneConfig("scene2", 51, ("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1", "ketchup_1", "orange_juice_1", "milk_1", "butter_1", "basket_1"), ("basket_1",),
                     {"alphabet_soup_1": "alphabet soup", "cream_cheese_1": "cream cheese box", "tomato_sauce_1": "tomato sauce", "ketchup_1": "ketchup",
                      "orange_juice_1": "orange juice", "milk_1": "milk", "butter_1": "butter"},
                     frozenset({"cream_cheese_1", "butter_1"}), ((-0.30, -0.45), (-0.45, -0.35), (-0.30, 0.50), (-0.45, 0.40), (0.10, -0.52), (0.10, 0.55)),
                     os.path.join(HERE, "specs_scene2.json"))
SCENES = {"scene1": SCENE1, "scene2": SCENE2}
