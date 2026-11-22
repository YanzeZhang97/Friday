# Lessons (session 0020)

1. **Every point of a skill where the bottle is in the hand needs an ending without the planner's answer.**
   - **Rule.** Every checked request made with the bottle in the hand needs a defined ending that does not depend on the answer. Where no such ending exists, the bottle stays in the hand and the episode ends there.
   - **Applies when** a skill holds a thing across several checked moves.
   - **Evidence.** Drawer 0203 step 668 and bottle 0207 step 650: the descent after the carry was unanswered. Session 0019 had covered only the carry over the origin (0204: retrace).
   - **Refuted by** a run in which all such endings are handled and a held thing still stays in the hand.
2. **Before relying on a re-request, check that some record shows it answered.**
   - **Rule.** Only rely on a re-request ("may be answered when asked again") if at least one record shows such a request being answered.
   - **Applies to** `unknown`/`timeout` answers.
   - **Evidence.** Not one measured-start carried request with `absent` was validated (A45). In 0163, carried requests stayed unanswered for 2500 steps, also from given starts.
   - **Refuted by** a record in which the second request validates.
3. **A fact that remembers places must say what happened there.**
   - **Rule.** A fact built from "places this episode used" has to filter by outcome.
   - **Applies when** a set of places feeds a fact that is predicted and compared.
   - **Evidence.** Drawer 0162/0177/0188 and bottle 0167/0206: put-back places counted as placed, so a bottle was listed twice and the step was judged failed (a revision spent). The confirmation in 0204 hung on 0.0504 vs 0.05 m.
   - **Refuted by** a contradiction of `placed` in a run with no put-back.
4. **Compare runs from the same start under different packages or frameworks.**
   - **Rule.** Runs of the same start are the cleanest comparison: the same start under two packages, or the same package under two frameworks.
   - **Evidence.** The same package ran 0197 (completed) and 0203 (held at 668). The difference was the planner's answers at that moment, not the program.
   - **Applies to** separating a framework condition from a fault of the program.
5. **An unchecked fallback needs its own evidence, and its own record.**
   - **Rule.** An unchecked fallback after no answer must be gated by fresh evidence the program can read. That means a fresh frame's cells, the search's validation of the same segment, and the hand's position. It must never follow a refusal or a cancel, and it must be recorded under its own name.
   - **Evidence.** The retrace (A46): **verified** in bottle 0204 and drawer 0163.
   - **Refuted by** a fallback descent that meets something the footprint check called free.
