# Lessons (session 0023)

1. **Before blaming a service moment, look at how its failures group within runs.**
   - **Rule.** Tabulate per run whether any request of a kind was answered. When failures are all-or-nothing per run, asking again within the same run's state will not help. Change the request, or the state the request is about.
   - **Applies when** a retry policy is proposed for `unknown` answers.
   - **Evidence.** In 22 runs (hand-overs 0021/0022) with carried checks, either every check of the run was answered or none was (0256-0286: 10/10 unknown; 0247-0284: 0 unknown). The 0022 rounds got 0/30.
   - **Refuted by** a run with both answered and unanswered carried checks at the same place.
2. **A skill that can end mid-way needs a skill that starts from where it ends.**
   - **Rule.** For every non-terminal ending of a skill that leaves the robot in a new state (here: a bottle in the hand), the model has to offer an action whose precondition is that state. Otherwise the planner stops with budget left.
   - **Evidence.** In 0285 the planner ended with 3810 steps left; "no relocation is offered".
   - **Refuted by** runs where the new skill is offered and never helps (it then only adds cost).
3. **Read a gate's numbers before changing its threshold.**
   - **Rule.** When a gate blocks, first ask whether what it saw is real. The numbers of A61 showed a real thing (0.04 m high at 0.05 m), so the gate was right and the recovery around it was missing.
   - **Evidence.** 0256-0286 "occupied 17-20, tops 0.04 at 0.047-0.054". Frame 0123 has a ring 38-40 mm high.
   - **Refuted by** a frame showing nothing at the place at the step of the verdict.
4. **Undoing progress to recover is a choice to justify.**
   - **Rule.** When a step fails at its end, prefer a recovery from the current state over a return to the start state, unless the records show the return works better.
   - **Evidence.** 0256-0286: the way back to the origin was unanswered in all six runs, and in the drawer the origin lies inside the swept volume.
   - **Refuted by** runs where `place_held_bottle` fails where a put-back would have worked (0254/0272 kept the put-back, which is before the carry).
5. **An attribution radius must match the body that could have pushed.**
   - **Rule.** "Near the path" for a carried thing means within the sum of the radii plus a margin, not the hand's generic radius.
   - **Evidence.** 0285: 0.1266 m was told "robot" for a 0.27 m move.
   - **Refuted by** a topple at 0.10-0.20 m from a carried bottle's path.
