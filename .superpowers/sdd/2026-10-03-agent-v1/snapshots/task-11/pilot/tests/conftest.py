import os, sys, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, "/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE")

def pytest_collection_modifyitems(config, items):
    if os.environ.get("PILOT_SLOW") == "1":
        return
    skip = pytest.mark.skip(reason="set PILOT_SLOW=1 to run simulator tests")
    for it in items:
        if "slow" in it.keywords:
            it.add_marker(skip)


@pytest.fixture(autouse=True)
def _reset_specs():
    """Tests that activate another scene's measured specs must not leak them into later tests."""
    yield
    from cap_pilot.layouts import load_specs
    from cap_pilot.scenecfg import SCENE1
    load_specs(SCENE1)
