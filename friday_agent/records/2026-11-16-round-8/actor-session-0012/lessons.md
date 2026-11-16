# Lessons (rules for later sessions)

1. **A monitor that never asks for `declare_done` leaves a finished task undeclared. A program that stops sending control steps when the goal is reached leaves the monitor blind.**
   - *When:* any task where the monitor is what declares completion.
   - *Evidence:* 0002 ended `program_end`, declaration `unknown`, after 29 `supported` checks (steps 720–1140) and the goal observed at 1145 (**verified**).
   - *Rule:* declare on a confirmed `supported` with a hold. Give the skill model a `finish` that keeps sending small control steps.
   - *Refuted if:* a run with N1/E2 still ends undeclared while the monitor reports `supported`.

2. **A feature beyond its `max_requests` blinds every check, not only that feature's part.**
   - *When:* a monitor asks for more than one feature.
   - *Evidence:* monitor_guide ("a request … beyond a limit makes that check unknown"). The 15-step schedule of 0002 would have run out at step 2100 (arithmetic).
   - *Rule:* choose `every_n_steps` so that checks × features ≤ 300 over the whole step budget.
   - *Refuted if:* a record shows checks still judged after a feature's limit.

3. **A move that ends `timeout` is judged by where the hand is, not by the status.**
   - *When:* contact or slow joints are expected (setting down, re-orienting the wrist).
   - *Evidence:* 0002 calls 51/53 (blocked on the top, 13 mm short) and 62 (q7 at about 0.15 rad/s) ended `timeout`, and each reached what the skill needed (**verified**, steps.csv).
   - *Refuted if:* a timeout leaves the hand short with nothing in contact.

4. **Text prompts that score under about 0.1 are not evidence of the thing.**
   - *When:* safety checks rest on segmentation of named things.
   - *Evidence:* 0002, 'cream cheese' 0.019 on the right box and 'wine rack' 0.063 on a box that includes the cabinet (overlays sam3-000005/000006) (**verified**).
   - *Rule:* for "is something there", use geometry (seen surface cells, height bands) rather than low-score masks.
   - *Refuted if:* a later record shows these prompts above 0.25 on the right things.

5. **Change what the planner reads, not what the arm does, when the record shows the motion did its job.**
   - *When:* a run was judged as_predicted.
   - *Evidence:* 0002 (**verified**). This session changed the account (E1) and the end (E2) only.
   - *Refuted if:* a run with unchanged motions fails where 0002 succeeded from the same start.
