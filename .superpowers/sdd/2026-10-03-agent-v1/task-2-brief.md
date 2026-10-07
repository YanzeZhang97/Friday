### Task 2: Capability table (`agent/capability.py`, `agent/priors_v1.json`)

**Files:**
- Create: `pilot/cap_pilot/agent/capability.py`, `pilot/cap_pilot/agent/priors_v1.json`
- Test: `pilot/tests/test_agent_capability.py`

**Interfaces:**
- Produces:
  - `N0 = 10.0`.
  - `CapabilityTable(priors: dict, version: str)`: `key(routine, cond: dict) -> str`; `prior_for(routine, cond) -> float` (the most specific row whose condition is a subset of `cond`; equal-length rows resolved by file order); `predict(routine, cond) -> dict(p, p10, n, cost_s, known: bool)`; `update(routine, cond, success: bool, weight: float) -> dict(key, p_before, p_after, n, weight)`; `cost(routine) -> float`; `to_dict()`, `from_dict(d)` (extra top-level keys such as the store's `environment_id` are ignored); attribute `read_only: bool` (an update on a read-only table raises `CapabilityReadOnly`). `load_priors(path) -> dict`.
  - `priors_v1.json`: `{"costs_s": {routine: cost}, "entries": [{"routine", "condition": {...}, "p", "source"}]}`; a condition `{}` is the routine's default. Spec 5 as amended at pre-flight: GroundHome.right confirmed 0.94, contested 0.30, unverified 0.30, confirmed with a confusable name without binding 0.60 (no single-key name-class rows; a bound name uses the status rows); Act.success 0.88. No two rows of one routine with the same number of keys can both match one condition (a test checks the shipped file).
  - Routine names used as table keys everywhere: `"GroundHome.right"`, `"VerifyMarked.resolves"`, `"VerifyMarked.right"`, `"ObserveView.resolves"`, `"ObserveView.right"`, `"ObserveView.available"`, `"AskUser.right"`, `"Act.success"`, `"YesNoCheck.detect"`.

- [ ] **Step 1: Write the failing tests**

```python
# pilot/tests/test_agent_capability.py
import json, os, pytest
from itertools import combinations
from cap_pilot.agent.capability import CapabilityTable, CapabilityReadOnly, N0, load_priors

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIORS = os.path.join(HERE, "cap_pilot", "agent", "priors_v1.json")


def _table():
    return CapabilityTable(load_priors(PRIORS), version="test")


def test_priors_file_has_every_routine_and_spec_values():
    pri = load_priors(PRIORS)
    routines = {e["routine"] for e in pri["entries"]}
    assert {"GroundHome.right", "VerifyMarked.resolves", "VerifyMarked.right", "ObserveView.resolves", "ObserveView.right", "ObserveView.available",
            "AskUser.right", "Act.success", "YesNoCheck.detect"} <= routines
    t = _table()
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "plain"})["p"] == pytest.approx(0.94)
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "confusable_unbound"})["p"] == pytest.approx(0.60)
    assert t.predict("GroundHome.right", {"status": "confirmed", "name_class": "bound"})["p"] == pytest.approx(0.94)
    assert t.predict("GroundHome.right", {"status": "unverified", "name_class": "plain"})["p"] == pytest.approx(0.30)
    assert t.predict("VerifyMarked.right", {"n_cands": "2", "all_visible": True})["p"] == pytest.approx(0.90)
    assert t.predict("VerifyMarked.right", {"n_cands": "1", "all_visible": False})["p"] == pytest.approx(0.60)
    assert t.cost("AskUser") == 30.0 and t.cost("VerifyMarked") == 1.2 and t.cost("ObserveView") == 3.5


def test_priors_file_has_no_equal_length_rows_that_can_both_match():
    """prior_for resolves equal-length matches by file order; the shipped file must never depend on that order: two rows of one routine with the
    same number of keys must disagree on a shared key."""
    entries = load_priors(PRIORS)["entries"]
    for a, b in combinations(entries, 2):
        if a["routine"] != b["routine"] or len(a["condition"]) != len(b["condition"]):
            continue
        assert any(k in b["condition"] and str(b["condition"][k]) != str(v) for k, v in a["condition"].items()), (a, b)


def test_predict_unknown_key_uses_default_prior():
    t = _table()
    r = t.predict("VerifyMarked.right", {"n_cands": "7", "all_visible": "maybe"})
    assert r["known"] is False and r["n"] == N0 and 0.0 < r["p"] < 1.0 and r["p10"] < r["p"]


def test_most_specific_prior_wins():
    t = CapabilityTable({"costs_s": {"R": 1.0}, "entries": [{"routine": "R.x", "condition": {}, "p": 0.5}, {"routine": "R.x", "condition": {"a": 1}, "p": 0.8},
                                                            {"routine": "R.x", "condition": {"a": 1, "b": 2}, "p": 0.2}]}, version="t")
    assert t.predict("R.x", {"a": 1, "b": 3})["p"] == pytest.approx(0.8)
    assert t.predict("R.x", {"a": 1, "b": 2})["p"] == pytest.approx(0.2)
    assert t.predict("R.x", {"a": 9})["p"] == pytest.approx(0.5)


def test_update_is_weighted_and_moves_the_mean():
    t = _table()
    cond = {"n_cands": "2", "all_visible": True}
    before = t.predict("VerifyMarked.right", cond)
    out = t.update("VerifyMarked.right", cond, success=False, weight=0.8)
    after = t.predict("VerifyMarked.right", cond)
    assert out["p_before"] == pytest.approx(before["p"]) and after["p"] < before["p"] and after["n"] == pytest.approx(N0 + 0.8) and after["known"] is True
    t.update("VerifyMarked.right", cond, success=True, weight=0.0)
    assert t.predict("VerifyMarked.right", cond)["n"] == pytest.approx(N0 + 0.8)


def test_round_trip_and_read_only():
    t = _table(); cond = {"tier": "S"}
    t.update("ObserveView.available", cond, True, 1.0)
    d = json.loads(json.dumps(t.to_dict()))
    t2 = CapabilityTable.from_dict(d)
    assert t2.predict("ObserveView.available", cond) == t.predict("ObserveView.available", cond) and t2.version == "test"
    t2.read_only = True
    with pytest.raises(CapabilityReadOnly):
        t2.update("ObserveView.available", cond, True, 1.0)


def test_key_is_order_independent():
    assert CapabilityTable.key("R.x", {"b": 2, "a": 1}) == CapabilityTable.key("R.x", {"a": 1, "b": 2}) == "R.x|a=1,b=2"


def test_boundary_prior_has_a_finite_p10():
    r = _table().predict("AskUser.right", {})                      # prior 1.0 -> Beta(N0, 0): a point mass, not a NaN quantile
    assert r["p"] == 1.0 and r["p10"] == 1.0 and r["known"] is False


def test_to_dict_entries_are_records_that_pass_the_truth_guard():
    from cap_pilot.amodal import _guard_names
    t = _table(); t.update("VerifyMarked.right", {"n_cands": "2", "all_visible": True}, True, 0.8)
    d = t.to_dict()
    assert isinstance(d["entries"], list) and d["entries"][0]["key"] == "VerifyMarked.right|all_visible=True,n_cands=2"
    def keys(x):
        if isinstance(x, dict):
            for k, v in x.items():
                yield k; yield from keys(v)
        elif isinstance(x, list):
            for v in x:
                yield from keys(v)
    _guard_names(list(keys(d)), "table keys")                      # the key string lives in a value, so the guard passes
    assert CapabilityTable.from_dict(json.loads(json.dumps(d))).entries == t.entries
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pilot/run.sh pytest tests/test_agent_capability.py -q`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Write the priors file**

```json
{
 "note": "Spec Section 5 (amended at pre-flight 2026-10-03). Pseudo-count N0 = 10 per entry: alpha = p * N0, beta = (1 - p) * N0. Costs are the measured medians in seconds. 'source' is the measurement the number comes from. No two rows of one routine with the same number of keys can both match one condition.",
 "costs_s": {"GroundHome": 2.0, "VerifyMarked": 1.2, "ObserveView": 3.5, "AskUser": 30.0, "Act": 0.0, "YesNoCheck": 0.3},
 "entries": [
  {"routine": "GroundHome.right", "condition": {}, "p": 0.75, "source": "hybrid own-body share 0.723 / 0.847, stage 1"},
  {"routine": "GroundHome.right", "condition": {"status": "confirmed"}, "p": 0.94, "source": "two views agree -> wrong 5-6 %"},
  {"routine": "GroundHome.right", "condition": {"status": "contested"}, "p": 0.30, "source": "disagree -> wrong 61-78 %"},
  {"routine": "GroundHome.right", "condition": {"status": "unverified"}, "p": 0.30, "source": "spec 5: contested or unverified 0.30"},
  {"routine": "GroundHome.right", "condition": {"status": "confirmed", "name_class": "confusable_unbound"}, "p": 0.60, "source": "scene 1 tomato sauce 135 of 336 wrong although the cameras agree"},
  {"routine": "VerifyMarked.resolves", "condition": {}, "p": 0.60, "source": "agree-rule coverage 0.505-0.73 on different-object candidates (check 3)"},
  {"routine": "VerifyMarked.right", "condition": {}, "p": 0.80, "source": "check 3, pooled"},
  {"routine": "VerifyMarked.right", "condition": {"n_cands": "2", "all_visible": true}, "p": 0.90, "source": "agreement precision 0.84-1.00 on different-object candidates"},
  {"routine": "VerifyMarked.right", "condition": {"n_cands": "3+", "all_visible": true}, "p": 0.80, "source": "nowhere rows with 3-4 candidates"},
  {"routine": "VerifyMarked.right", "condition": {"n_cands": "1", "all_visible": true}, "p": 0.70, "source": "yes/no on one candidate: yes given right 0.88-0.92, assumption for the combined rule"},
  {"routine": "VerifyMarked.right", "condition": {"all_visible": false}, "p": 0.60, "source": "the 'visible' rule's precision 0.68-0.93"},
  {"routine": "ObserveView.resolves", "condition": {}, "p": 0.86, "source": "first-view share 0.855 / 0.864 (stage 1)"},
  {"routine": "ObserveView.right", "condition": {}, "p": 0.76, "source": "adoption precision 0.768 / 0.745 (stage 1, look-alike or nowhere)"},
  {"routine": "ObserveView.right", "condition": {"tier": "S"}, "p": 0.76, "source": "stage 1 (tier not separated)"},
  {"routine": "ObserveView.right", "condition": {"tier": "C"}, "p": 0.76, "source": "stage 1 (tier not separated)"},
  {"routine": "ObserveView.available", "condition": {}, "p": 0.90, "source": "stage 1"},
  {"routine": "ObserveView.available", "condition": {"tier": "S"}, "p": 0.88, "source": "S tier available and free 0.895 / 0.863"},
  {"routine": "ObserveView.available", "condition": {"tier": "C"}, "p": 0.99, "source": "C tier 0.98-1.00"},
  {"routine": "AskUser.right", "condition": {}, "p": 1.0, "source": "oracle by construction (visible candidates)"},
  {"routine": "Act.success", "condition": {}, "p": 0.88, "source": "mean of the deterministic ceilings 0.84 (scene 1) / 0.92 (scene 2); the environment is not a condition key"},
  {"routine": "YesNoCheck.detect", "condition": {}, "p": 0.30, "source": "check 3 pooled: no given wrong 0.28 / 0.55"},
  {"routine": "YesNoCheck.detect", "condition": {"camera": "wrist"}, "p": 0.55, "source": "no given wrong 0.435 / 0.768 (wrist)"},
  {"routine": "YesNoCheck.detect", "condition": {"camera": "agent"}, "p": 0.08, "source": "no given wrong 0.074 / 0.079 (agent camera)"}
 ]
}
```

- [ ] **Step 4: Implement `capability.py`**

```python
"""The capability table (spec Section 5): Beta posteriors per (routine, condition key), priors with pseudo-count N0 from priors_v1.json, weighted updates,
costs, versioning. Pure logic. Keys are strings 'routine|k=v,k=v' with the condition items sorted."""
from __future__ import annotations
import json, time
from scipy.stats import beta as _beta

N0 = 10.0


class CapabilityReadOnly(RuntimeError):
    """The table was loaded from another module version: it may be read, not updated."""


def load_priors(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def _p10(a: float, b: float) -> float:
    """10th percentile of Beta(a, b). The boundary priors are point masses (p = 1 gives b = 0, p = 0 gives a = 0), where scipy returns NaN."""
    if b <= 0.0:
        return 1.0
    if a <= 0.0:
        return 0.0
    return float(_beta.ppf(0.10, a, b))


class CapabilityTable:
    def __init__(self, priors: dict, version: str):
        self.priors = priors
        self.version = version
        self.entries: dict = {}            # key -> {"alpha", "beta", "n", "updated"}
        self.read_only = False

    @staticmethod
    def key(routine: str, cond: dict) -> str:
        return routine + "|" + ",".join(f"{k}={v}" for k, v in sorted(cond.items(), key=lambda kv: kv[0]))

    def cost(self, routine: str) -> float:
        return float(self.priors["costs_s"][routine.split(".")[0]])

    def prior_for(self, routine: str, cond: dict) -> float:
        """The most specific prior whose condition is a subset of `cond`; the routine's default ({}) if nothing more specific matches. Rows of equal
        length are resolved by file order; the shipped priors file holds no two equal-length rows that can both match one condition."""
        best, best_n = None, -1
        for e in self.priors["entries"]:
            if e["routine"] != routine:
                continue
            c = e.get("condition", {})
            if all(k in cond and str(cond[k]) == str(v) for k, v in c.items()) and len(c) > best_n:
                best, best_n = e, len(c)
        if best is None:
            raise KeyError(f"no prior for routine {routine}")
        return float(best["p"])

    def _entry(self, routine: str, cond: dict, create: bool) -> dict | None:
        k = self.key(routine, cond)
        e = self.entries.get(k)
        if e is None and create:
            p = self.prior_for(routine, cond)
            e = self.entries[k] = {"alpha": p * N0, "beta": (1.0 - p) * N0, "n": N0, "updated": None}
        return e

    def predict(self, routine: str, cond: dict) -> dict:
        e = self._entry(routine, cond, create=False)
        if e is None:
            p = self.prior_for(routine, cond)
            a, b, n, known = p * N0, (1.0 - p) * N0, N0, False
        else:
            a, b, n, known = e["alpha"], e["beta"], e["n"], True
        return {"p": a / (a + b), "p10": _p10(a, b), "n": float(n), "cost_s": self.cost(routine), "known": known}

    def update(self, routine: str, cond: dict, success: bool, weight: float) -> dict:
        if self.read_only:
            raise CapabilityReadOnly(f"table version {self.version} is read-only")
        e = self._entry(routine, cond, create=True)
        p_before = e["alpha"] / (e["alpha"] + e["beta"])
        w = float(weight)
        e["alpha"] += w * (1.0 if success else 0.0); e["beta"] += w * (0.0 if success else 1.0); e["n"] += w
        e["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return {"key": self.key(routine, cond), "p_before": p_before, "p_after": e["alpha"] / (e["alpha"] + e["beta"]), "n": e["n"], "weight": w}

    def to_dict(self) -> dict:
        """JSON form. `entries` is a list of records with the key as a value, never as a dict key: the truth guard's substring rule would reject a
        key such as 'VerifyMarked.right|all_visible=True,n_cands=2', and the store guards every file it writes."""
        return {"version": self.version, "n0": N0, "entries": [{"key": k, **v} for k, v in self.entries.items()], "priors": self.priors}

    @classmethod
    def from_dict(cls, d: dict) -> "CapabilityTable":
        t = cls(d["priors"], d["version"]); t.entries = {e["key"]: {k: v for k, v in e.items() if k != "key"} for e in d["entries"]}
        return t
```

- [ ] **Step 5: Run the tests**

Run: `pilot/run.sh pytest tests/test_agent_capability.py -q`
Expected: 9 passed.

- [ ] **Step 6: Snapshot**

Run: `bash .superpowers/sdd/2026-10-03-agent-v1/snap.sh task-2`

