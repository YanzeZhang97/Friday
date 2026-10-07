import numpy as np, pytest


def test_sidestep_direction_moves_away_from_the_touching_pad():
    from cap_pilot.release import sidestep
    u = np.array([1.0, 0.0])
    assert np.allclose(sidestep([True, False], u, 0.01), [0.01, 0.0])       # pad 1 (+u side) touches: move +u, pad 1 leaves the object
    assert np.allclose(sidestep([False, True], u, 0.01), [-0.01, 0.0])      # pad 2 (-u side) touches: move -u
    assert sidestep([False, False], u, 0.01) is None
    assert np.allclose(sidestep([True, True], u, 0.01), [0.01, 0.0])        # both: away from pad 1 (documented choice)


def test_region_rest_check_rejects_a_hanging_object():
    from cap_pilot.release import resting_on_table
    table, height = 0.4368, 0.131
    assert resting_on_table(table + height / 2 + 0.004, table, height)          # settled (a few mm of penetration/rest offset)
    assert not resting_on_table(table + height / 2 + 0.03, table, height)       # 3 cm high: still hanging on a pad
    assert resting_on_table(table + 0.009, table, 0.018)                        # the flat box
