"""The simulated task giver (spec Section 8). It answers questions about marked candidates from the layout's true identities, as a person who knows what
they meant would answer from the picture: it judges the drawn marks only (a mark is drawn when its candidate is visible in the image). Answers: a letter,
'none' when no drawn mark is on the named body (also when the right body's mark is not drawn: a person sees no right letter), 'yes', 'no', or 'cannot
tell' when the candidate a yes/no question asks about is hidden or outside the image. (Amended after the runs, 2026-10-06: the run version judged every
marked candidate, drawn or not, and answered 'cannot tell' to a 'which' question whose right mark was not drawn.) This is the one declared use of the
truth inside the agent's process; the agent receives the answer text only."""
from __future__ import annotations
from cap_pilot.grounding import landing

KINDS = ("which", "yesno", "on_table")


class OracleTaskGiver:
    def __init__(self, truth_xy_fn):
        self._truth = truth_xy_fn
        self.questions = 0
        self.log = []

    def _on_body(self, mark: dict, obj: str, truth: dict) -> bool:
        return landing(mark["center"][:2], truth, obj) == obj

    def answer(self, q: dict) -> dict:
        kind = q.get("kind")
        out = {"answer": "refused", "kind": kind}
        if kind in KINDS:
            self.questions += 1
            truth = self._truth()
            marks = q.get("marks", {})
            if kind == "on_table":
                out["answer"] = "yes" if q["object"] in truth else "no"
            elif kind == "yesno":
                m = marks.get(q.get("letter"))
                if m is not None:
                    out["answer"] = "cannot tell" if not m.get("visible", True) else ("yes" if self._on_body(m, q["object"], truth) else "no")
            else:
                right = [L for L, m in marks.items() if m.get("visible", True) and self._on_body(m, q["object"], truth)]   # the drawn marks only
                out["answer"] = right[0] if right else "none"
        self.log.append({"kind": kind, "object": q.get("object"), "prompt": q.get("prompt"), "letters": sorted(q.get("marks", {})), "answer": out["answer"]})
        return out
