import numpy as np
from cap_pilot.calibration import BinnedTable

EDGES = {"m": [-1.0, 0.0, 1.0, 2.0], "s": [1.0, 2.0]}

def test_bins_and_prior():
    t = BinnedTable(EDGES)
    assert t.bin_of({"m": -5.0, "s": 0.0}) == (0, 0) and t.bin_of({"m": 0.5, "s": 5.0}) == (2, 2) and t.bin_of({"m": 9.0, "s": 1.5}) == (4, 1)
    p, n = t.predict({"m": 0.5, "s": 0.5})
    assert n == 0 and p == 0.5                      # Beta(1,1) prior, no evidence

def test_update_is_incremental_and_local():
    t = BinnedTable(EDGES)
    for _ in range(8): t.update({"m": 0.5, "s": 0.5}, True)
    for _ in range(2): t.update({"m": 0.5, "s": 0.5}, False)
    p, n = t.predict({"m": 0.7, "s": 0.2})
    assert n == 10 and abs(p - 9 / 12) < 1e-9        # (8+1)/(10+2)
    p2, n2 = t.predict({"m": 3.0, "s": 0.2})          # other bin untouched
    assert n2 == 0 and p2 == 0.5

def test_fit_and_fallback_to_global_rate():
    rows = [{"m": 1.5, "s": 3.0}] * 20; y = [True] * 18 + [False] * 2
    t = BinnedTable.fit(EDGES, rows, y)
    p, n = t.predict({"m": 1.5, "s": 3.0}); assert n == 20
    p_far, n_far = t.predict({"m": -3.0, "s": 0.1}, fallback="global")
    assert n_far == 0 and abs(p_far - (18 + 1) / (20 + 2)) < 1e-9
    d = t.to_dict(); t2 = BinnedTable.from_dict(d)
    assert t2.predict({"m": 1.5, "s": 3.0}) == (p, n)
