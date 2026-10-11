def test_scene1_config_reproduces_the_constants():
    from cap_pilot.scenecfg import SCENE1, SCENES
    assert SCENE1.task_id == 47 and SCENE1.movable == ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1", "basket_1")
    assert SCENE1.fixtures == ("basket_1",) and SCENE1.box_like == frozenset({"cream_cheese_1"}) and SCENE1.parking[0] == (-0.30, -0.42)
    assert SCENE1.prompts["cream_cheese_1"] == "cream cheese box" and SCENES["scene1"] is SCENE1
    assert SCENE1.graspable == ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1", "ketchup_1")


def test_scene2_config_lists_seven_grocery_objects():
    from cap_pilot.scenecfg import SCENE2
    assert SCENE2.task_id == 51 and len(SCENE2.movable) == 8 and set(SCENE2.box_like) == {"cream_cheese_1", "butter_1"}
    assert SCENE2.prompts["orange_juice_1"] == "orange juice" and len(SCENE2.parking) == 6 and SCENE2.specs_json.endswith("specs_scene2.json")
    assert len(SCENE2.graspable) == 7 and "basket_1" not in SCENE2.graspable


def test_working_set_keeps_the_scene_order():
    from cap_pilot.scenecfg import SCENE1, SCENE2
    # the estimation order fixes the RNG draws of the estimator: it must follow the scene's object order, not target-first
    assert SCENE1.ordered(("alphabet_soup_1", "cream_cheese_1", "tomato_sauce_1")) == ("cream_cheese_1", "alphabet_soup_1", "tomato_sauce_1")
    assert SCENE2.ordered(("milk_1", "alphabet_soup_1", "butter_1")) == ("alphabet_soup_1", "milk_1", "butter_1")


def test_scene_config_carries_the_libero_suite_with_libero_90_as_default():
    # bench plan Task 1 (user's decision 2026-10-11): the suite the task_id indexes is part of the config; the pilot's scenes stay in libero_90
    from cap_pilot.scenecfg import SCENE1, SCENE2, SceneConfig
    assert SCENE1.suite == "libero_90" and SCENE2.suite == "libero_90"
    other = SceneConfig("obj", 0, SCENE2.movable, SCENE2.fixtures, SCENE2.prompts, SCENE2.box_like, (), None, suite="libero_object")
    assert other.suite == "libero_object" and other.graspable == SCENE2.graspable
