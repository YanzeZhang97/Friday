# Lessons (session 0019)

1. **Every way out of a skill must leave the hand in a state the model has a fact for.**
   - Applies when a skill can end with the hand still holding something, as the `held` ending did.
   - Evidence: drawer 0156-0158. A relocation ended with the bottle in the hand. No fact said so, `grasp_handle` was chosen, and its reading was taken for the bar (`holding_handle` confirmed). The bottle was dropped at 1920/1940; in 0157/0158 one was seen lying at 1960.
   - Refuted if a run with `bottle_in_hand` true still selects a skill that closes or opens the gripper.
2. **A fallback that needs the same service as the step that failed is not a fallback.**
   - Applies to recovery paths (put-back, return) that ask the same planner, with the same arguments, that just gave no answer or refused.
   - Evidence: 0157/0158/0159. Carry and put-back both timed out, four of four. In 0150/0151/0156 the refused carry was followed by a refused put-back.
   - Prefer a recovery that retraces a motion already executed, after a fresh check of what it needs (here the footprint).
   - Refuted if a retrace stops short or meets something in a run where the checked descent had been refused.
3. **Ask the execution-time request in the form the validation used, or know why not.**
   - Applies to checked requests at execution.
   - Evidence: the step-0 validations with `absent` answered in 1.5-10 s. The execution requests without it timed out (N) or were refused (0150/0151/0156). In 0137/0153 they were answered without it. The records do not decide the cause.
   - A difference between the two requests is the first thing to remove.
   - Refuted if the `absent` request is answered no better than the plain one.
4. **An account must read the monitor's evidence, not only the skill's own results.**
   - Evidence: 0156 said `no_unintended_effect` held while the monitor raised `carried_bottle_lost` at 1920.
   - A loss outside a skill's result list is still a loss.
   - Refuted if the new `held_account` misses a loss that the monitor records.
5. **With 2 revisions a skill that fails cleanly (scene restored) is worth more than one that fails fast.**
   - Evidence: 0150/0151/0156 reached the bound at 2042 with 2448 steps left. Two failures (relocate, then a grasp that should not have run) used both revisions.
   - Refuted if restored failures still exhaust the bound in record-like starts.
