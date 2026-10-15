"""The skill registry (spec §5.1 item 2): the declarations of the agent's nine skills (kind, memory kind, the capability entries each reads or updates with
the sentence naming the success event, the cost key) and late-bound dispatch to the routines module, so that `monkeypatch.setattr(R, name, ...)` in the
tests and any later executor swap reach every call. Nothing here changes a decision: the default registry wraps the v1.1 routines one to one."""
from __future__ import annotations
from dataclasses import dataclass, field
from cap_pilot.agent import routines as R


@dataclass(frozen=True)
class SkillSpec:
    name: str                       # registry name = attribute of the routines module
    kind: str                       # perception | check | ask | plan | act | learn
    memory_kind: str | None         # B (body), T (tool), E (environment) or None: the kind of memory its entries belong to
    entries: tuple = ()             # capability entries it reads or updates
    events: dict = field(default_factory=dict)   # entry -> the event that counts as its success, as the closed loop records it (spec §1.2)
    cost_key: str | None = None     # priors_v1.json costs_s key


SKILLS = (
    SkillSpec("ground_home", "perception", "T", ("GroundHome.right", "ExemplarMatch.right"),
              {"GroundHome.right": "the home leader lands on the target's own body (commit 2: learned from the question answers and the verdicts)",
               "ExemplarMatch.right": "the candidate an exemplar matched was the named object by the later verdict (commit 2 Task 6)"}, "GroundHome"),
    SkillSpec("verify_marked", "check", "T", ("VerifyMarked.resolves", "VerifyMarked.right"),
              {"VerifyMarked.resolves": "the status becomes confirmed after the marked check",
               "VerifyMarked.right": "the leader confirmed by the check was placed (updated with the verdict's identity weight)"}, "VerifyMarked"),
    SkillSpec("observe_view", "check", "T", ("ObserveView.available", "ObserveView.resolves", "ObserveView.right"),
              {"ObserveView.available": "the view's IK solution is free with the leaders and under every alternative",
               "ObserveView.resolves": "the status becomes confirmed after the view",
               "ObserveView.right": "the leader confirmed by the view was placed (updated with the verdict's identity weight)"}, "ObserveView"),
    SkillSpec("ask_user", "ask", "T", ("AskUser.right",), {"AskUser.right": "the task giver's pick names the target (p = 1 by declaration; read, never updated)"}, "AskUser"),
    SkillSpec("clarify_pair", "ask", "E", (), {}, None),
    SkillSpec("yes_no_check", "check", "T", ("YesNoCheck.detect", "YesNoCheck.no_given_right", "YesNoCheck.yes_given_wrong", "Reliability.weight"),
              {"YesNoCheck.detect": "the wrist yes/no says no when the leader is wrong (declared; kept for the record, not updated)",
               "YesNoCheck.no_given_right": "the yes/no said no although the final verdict found the leader right (commit 2: learned from (answer, verdict) pairs)",
               "YesNoCheck.yes_given_wrong": "the yes/no said yes although the leader was wrong (declared; commit 4: not learnable label-free in this family, there is no negative identity label)",
               "Reliability.weight": "the source's statement in that direction agreed with the final verdict (the verdict weight of that source; declared, commit 4: not updated from the acts, the only label-free identity label being positive)"}, "YesNoCheck"),
    SkillSpec("plan_state", "plan", None, (), {}, None),
    SkillSpec("act", "act", "B", ("Act.success", "Act.engage", "Act.actuate", "Act.release", "Act.post"),
              {"Act.success": "the verdict is success: placed by the executor's own stage checks and not ambiguous",
               "Act.engage": "the hold was acquired (the engage phase ok; 'closed on nothing' is its failure)",
               "Act.actuate": "the object was transported (lift and transport phases ok)",
               "Act.release": "the object was placed (the release phase ok by the executor's dest check)",
               "Act.post": "the verifier's verdict was success (the post phase; learned from non-ambiguous verdicts)"}, "Act"),
    SkillSpec("learn_from_contact", "learn", "B", (), {}, None),
    SkillSpec("reperceive_then_grasp", "act", "B", ("Handler.reperceive_then_grasp.success",),
              {"Handler.reperceive_then_grasp.success": "after a closed-on-nothing or a lost hold, the re-perceived target was grasped and placed at the next act (commit 2 Task 5)"}, "Handler"),
    SkillSpec("clear_nearest_blocker", "act", "B", ("Handler.clear_nearest_blocker.success",),
              {"Handler.clear_nearest_blocker.success": "after a blocked act, the nearest blocker was relocated to P and the next act placed the target (commit 2 Task 5)"}, "Handler"),
    SkillSpec("verify_then_retry", "act", "B", ("Handler.verify_then_retry.success",),
              {"Handler.verify_then_retry.success": "after a blocked act, the blocked neighbours were checked and the leaders-only retry placed the target (commit 5, A's review R-5: v1.1's remedy as a skill, chosen against the relocation by the two entries)"}, "Handler"),
)


class Registry:
    def __init__(self, specs: tuple = SKILLS, module=R):
        self.specs = {s.name: s for s in specs}
        self.module = module
        self._kind_by_routine = {e.split(".")[0]: s.memory_kind for s in specs for e in s.entries}
        self._event_by_entry = {e: s.events[e] for s in specs for e in s.entries}

    def spec(self, name: str) -> SkillSpec:
        return self.specs[name]

    def call(self, name: str, *args, **kw):
        if name not in self.specs:
            raise KeyError(f"{name} is not a registered skill")
        return getattr(self.module, name)(*args, **kw)          # resolved now, not at import: the tests' monkeypatch sites keep working

    def kind_of_entry(self, entry: str) -> str | None:
        head = entry.split("|")[0]
        if head.startswith("cost:"):                                   # a cost entry (commit 2) follows its routine's kind
            head = head[len("cost:"):]
        return self._kind_by_routine.get(head.split(".")[0])

    def routines_of_kind(self, kind: str) -> set:
        return {r for r, k in self._kind_by_routine.items() if k == kind}

    def event_of(self, entry: str) -> str | None:
        return self._event_by_entry.get(entry.split("|")[0])


DEFAULT = Registry()
