"""Binned Beta-count calibration tables: incremental, local updates; evidence density = counts per bin."""
from __future__ import annotations
import bisect
from dataclasses import dataclass, field


@dataclass
class BinnedTable:
    edges: dict                                  # feature -> sorted interior edges; bins are (-inf, e0), [e0, e1), ..., [e_last, inf)
    counts: dict = field(default_factory=dict)   # bin tuple -> [successes, total]
    prior: tuple = (1.0, 1.0)

    def bin_of(self, x: dict) -> tuple:
        return tuple(bisect.bisect_right(self.edges[k], float(x[k])) for k in self.edges)

    def update(self, x: dict, y: bool) -> None:
        b = self.bin_of(x)
        c = self.counts.setdefault(b, [0, 0])
        c[0] += int(bool(y)); c[1] += 1

    def global_rate(self) -> float:
        s = sum(c[0] for c in self.counts.values()); n = sum(c[1] for c in self.counts.values())
        return (s + self.prior[0]) / (n + self.prior[0] + self.prior[1])

    def predict(self, x: dict, fallback: str = "prior") -> tuple:
        """Posterior-mean success probability and the number of observations in the bin."""
        c = self.counts.get(self.bin_of(x), [0, 0])
        if c[1] == 0 and fallback == "global":
            return self.global_rate(), 0
        return (c[0] + self.prior[0]) / (c[1] + self.prior[0] + self.prior[1]), c[1]

    @classmethod
    def fit(cls, edges: dict, rows, ys, prior=(1.0, 1.0)):
        t = cls(edges, prior=prior)
        for x, y in zip(rows, ys):
            t.update(x, y)
        return t

    def to_dict(self) -> dict:
        return {"edges": self.edges, "prior": list(self.prior), "counts": {",".join(map(str, b)): c for b, c in self.counts.items()}}

    @classmethod
    def from_dict(cls, d: dict):
        t = cls(d["edges"], prior=tuple(d["prior"]))
        t.counts = {tuple(int(i) for i in k.split(",")): list(v) for k, v in d["counts"].items()}
        return t
