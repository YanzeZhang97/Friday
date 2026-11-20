# Lessons (session 0018)

1. **A condition judged at the search is judged again right before the action that relies on it, on what is seen then.**
   - Applies when the scene can change during an episode and the action is costly to undo (a set-down, a close).
   - Evidence: drawer 0129. The place, free at step 0, had a bottle 0.057 m from it by step 280, and the set-down went there. In 0128 only the checking planner's refusal stopped the same thing.
   - Refuted if rechecks raise invalid verdicts in quiet runs (false alarms), or a run sets a bottle down beside a thing the recheck saw.
2. **A refusal of a planning request is evidence about the request, not about the world. Only kinds that name a collision are final.**
   - Applies to checked-planner answers `no_result`/`plan_failed`.
   - Evidence: drawer 0128, step 483: refused; the same carry validated at step 0.
   - Refuted if a second request never answers differently across runs.
3. **Free-space moves that ended `failed` in every run are a cost to remove, not noise.**
   - Applies when the digest's `motion.executions` shows the same unchecked move failing after about its step limit in every episode.
   - Evidence: the return's 142-152-step failures in all K runs, and 0128's 0.12 m end, which turned a good placement into a "failed" judgement.
   - Refuted if the checked return is slower or ends farther from the start.
4. **Margins chosen at the edge of experience need the case that failed, not only the ones that stood.**
   - Applies to clearance thresholds.
   - Evidence: 0.008 m stood 8 times, 0.006 m toppled once (drawer 0106), and every 0017 run kept ≥ 0.0245.
   - Refuted if a place at a body gap ≥ 0.02 topples a neighbour.
5. **A monitor rule that ties an effect to where a thing ends up misses effects that end where the thing started.**
   - Applies to drop/loss events.
   - Evidence: drawer 0125, a bottle dropped near its own place, with no event. Tell such effects by the signal that caused them (the gripper), not only by where the thing is.
6. **Timing predictions must come from runs of the same motion interface.**
   - Evidence: the K/Z checked paths added 240-700 steps per episode against H/W, and every timing prediction of session 0017 missed under them.
