# Lessons (session 0020)

1. **Compare the requests in the same step before blaming geometry.**
   - When: a checked request returns `unknown` repeatedly.
   - Rule: look at the other requests of the same step. If uncarried ones validate while carried+hold ones time out, the request's form is what fails, not the scene or the service as a whole.
   - Evidence: drawer 0163 step 978, approach validated 5/5 interleaved with carry timeouts 5/5.
   - Refuted if: a run shows uncarried requests timing out in the same step as well.
2. **A fix that changes what is asked has to be checked against both answers.**
   - When: I add a parameter to a request in order to get an answer (as `absent` in 0019).
   - Rule: predict both outcomes and count them in the next records.
   - Evidence: `absent` gave 0 validated answers in roughly 60 requests (0162-0188). Requests without it validated (0160 step 485, 0162 step 1487).
   - Refuted if: `absent` requests validate where the plain ones do not.
3. **Model state must follow the skill's actual ending, not its start.**
   - When: a fact is built from the skill's own bookkeeping (`STATE["relocations"]`).
   - Rule: store the ending (placed, put back, lost) and filter by it.
   - Evidence: 0162/0177/0188, bottle 0167: `placed` contradicted by the model's own put-back entry, costing a revision.
   - Refuted if: an entry filtered out this way turns out to have set its bottle down.
4. **Look at the yield of each branch of a recovery.**
   - When: a recovery branch exists only to be tried before another.
   - Rule: if the first branch almost never succeeds and the second always does, put the second first, keeping its checks.
   - Evidence: the checked way down over the origin succeeded 1/13 times, the retrace 13/13.
   - Refuted if: retraces start to stop short or leave bottles lying.
5. **Recovery inside the skill saves the planner's revisions.**
   - When: a failure leaves the scene as it was before the skill (put back).
   - Rule: one bounded retry inside the execution, behind the same gates, before returning failed.
   - Evidence: 0163/0179 hit the bound of 2 revisions with 1511 steps left. 0162/0177/0188 succeeded on the next try.
   - Refuted if: the retries inside the execution never succeed and only cost steps.
6. **Unknown is not free.**
   - When: a fallback motion replaces a check that gave no answer.
   - Rule: the fallback needs positive evidence of its own, such as cells seen and found free. An unseen footprint blocks it.
   - Evidence: the retrace's footprint check (A46). It is the basis of A54, which has never run.
   - Refuted if: a footprint judged free is found occupied after the move.
