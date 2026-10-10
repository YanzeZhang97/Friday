"""The capability table (spec Section 5): Beta posteriors per (routine, condition key), priors with pseudo-count N0 from priors_v1.json, weighted updates,
costs, versioning. Pure logic. Keys are strings 'routine|k=v,k=v' with the condition items sorted.
Commit 2 (Task 1, spec v1.2 §2.2): a routine's cost is the running mean of the seconds the loop measured for it (`observe_cost`), the declared charge of
`costs_s` being the fallback; cost entries live under keys 'cost:<Routine>' beside the Beta entries and follow the same switches and read-only rule."""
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
        self.costs: dict = {}              # 'cost:<Routine>' -> {"mean", "n", "updated"}: measured seconds (commit 2); the declared charge is the fallback
        self.read_only = False
        self.off_routines: set = set()     # routine prefixes of a memory kind switched off (--memory-off): read as priors, never updated

    @staticmethod
    def key(routine: str, cond: dict) -> str:
        return routine + "|" + ",".join(f"{k}={v}" for k, v in sorted(cond.items(), key=lambda kv: kv[0]))

    def cost(self, routine: str) -> float:
        base = routine.split(".")[0]
        e = None if base in self.off_routines else self.costs.get(f"cost:{base}")
        return float(e["mean"]) if e is not None else float(self.priors["costs_s"][base])

    def observe_cost(self, routine: str, seconds: float) -> dict | None:
        """A measured duration of `routine` (seconds): the running mean under 'cost:<Routine>'. None when the routine's kind is switched off."""
        if self.read_only:
            raise CapabilityReadOnly(f"table version {self.version} is read-only")
        base = routine.split(".")[0]
        if base in self.off_routines:
            return None
        e = self.costs.setdefault(f"cost:{base}", {"mean": 0.0, "n": 0, "updated": None})
        e["n"] += 1; e["mean"] += (float(seconds) - e["mean"]) / e["n"]; e["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return {"key": f"cost:{base}", "mean": e["mean"], "n": e["n"]}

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
        if routine.split(".")[0] in self.off_routines:                       # the kind is switched off: the declared prior, never the entry
            p = self.prior_for(routine, cond)
            return {"p": p, "p10": _p10(p * N0, (1.0 - p) * N0), "n": float(N0), "cost_s": self.cost(routine), "known": False}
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
        if routine.split(".")[0] in self.off_routines:                       # the kind is switched off: nothing is written, the caller records no update
            return None
        e = self._entry(routine, cond, create=True)
        p_before = e["alpha"] / (e["alpha"] + e["beta"])
        w = float(weight)
        e["alpha"] += w * (1.0 if success else 0.0); e["beta"] += w * (0.0 if success else 1.0); e["n"] += w
        e["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return {"key": self.key(routine, cond), "p_before": p_before, "p_after": e["alpha"] / (e["alpha"] + e["beta"]), "n": e["n"], "weight": w}

    def to_dict(self) -> dict:
        """JSON form. `entries` is a list of records with the key as a value, never as a dict key: the truth guard's substring rule would reject a
        key such as 'VerifyMarked.right|all_visible=True,n_cands=2', and the store guards every file it writes."""
        return {"version": self.version, "n0": N0, "entries": [{"key": k, **v} for k, v in self.entries.items()], "costs": [{"key": k, **v} for k, v in self.costs.items()], "priors": self.priors}

    @classmethod
    def from_dict(cls, d: dict) -> "CapabilityTable":
        t = cls(d["priors"], d["version"]); t.entries = {e["key"]: {k: v for k, v in e.items() if k != "key"} for e in d["entries"]}
        t.costs = {e["key"]: {k: v for k, v in e.items() if k != "key"} for e in d.get("costs", [])}       # a commit-1 table has no costs: declared charges only
        return t
