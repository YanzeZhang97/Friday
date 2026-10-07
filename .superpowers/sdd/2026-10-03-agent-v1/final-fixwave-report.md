# Final fix wave (after the runs): report

Status: DONE_WITH_CONCERNS (concerns are disclosure items, listed at the end). Snapshot: `final-fixwave`
(`.superpowers/sdd/2026-10-03-agent-v1/snapshots/final-fixwave`). Base: snapshot `task-12-fix2` (the working tree matched it file for file before
this wave; checked with `diff -rq`). No driver, no simulator, no server was run; no git.

Suite: `pilot/run.sh pytest tests -q` -> **338 passed, 52 skipped, 5 warnings in 43.33 s** (baseline before this wave: 330 passed, 52 skipped, 5
warnings in 43.53 s). The 5 warnings are the known DeprecationWarnings (robosuite `__init__.py` lines 7, 8, 9; pyroki `_solve_ik_vel_cost.py:22`;
typing_extensions `:3004`). 8 new tests (loop 6, routines 1, persist 1); one oracle test rewritten (same count).

Module version (sha1[:12] over `run_agent.PINNED`): 2c806d6c08e6 (the runs) -> **5638c92f539e**. Changed pinned hashes: agent/belief.py
dae6caf172ee -> 2ba5abd5d670 (comments only), agent/knowledge.py c1e3cb833614 -> 40953a24b537, agent/oracle_user.py 35fc5ebda24f -> be62f3e380b5,
agent/routines.py d4af5f114f02 -> 2bc27d28348a, agent/decide.py c8279b1c6c56 -> bf564a4bd153 (comment only), agent/loop.py 0a4de135d3dd ->
5c8d1aa6586e. Analysis file pinned at freezing: scripts/analyze_agent.py 0c7990273fd3 -> 70cba4d20eed (docstring only); agent_stats.py unchanged
(68057353a798).

TDD: all 9 new or rewritten tests were written first and run against the unchanged code (RED, 9 failed, 41 passed, 1 skipped in the four files; full
output kept in the scratchpad), then the code was changed (GREEN: the four files 50 passed, 1 skipped; then the whole suite above).

## Item 1. `grasp_attempts` counts only a retry that runs

- Change: `pilot/cap_pilot/agent/loop.py:324` and `:330` — `counters.grasp_attempts += 1` moved from before the retry check into the two retry branches
  (closed on nothing with a leader: refute and continue; failure at lift / transport_exec: re-perceive and continue). A failure that gets no retry (e.g.
  `grasp_plan`, or `grasp_exec` without closing on nothing) now leaves the counter at 0. The retry's call id is unchanged (`-a2`).
- Test: `pilot/tests/test_agent_loop.py:434` `test_grasp_attempts_count_only_a_retry_that_runs` (a `grasp_plan` failure, no retry). The existing
  closed-on-nothing test keeps asserting `grasp_attempts == 1`.
- RED: `AssertionError: ... and 1 == 0` (`rec["grasp_attempts"]` was 1). GREEN: passes.

## Item 2. The task giver judges the drawn marks only; "none" refutes the drawn candidates only

- Change, oracle: `pilot/cap_pilot/agent/oracle_user.py:36-37` — the "which" form considers only marks with `visible` true: the first drawn mark on the
  named body, else "none" (also when the right body's mark is not drawn). The yes/no form is unchanged: "cannot tell" when the asked candidate is not
  visible; "refused" for an unmarked letter or an unknown kind. Docstring `:1-6` rewritten with the amendment and what the run version did.
- Change, `ask_user`: `pilot/cap_pilot/agent/routines.py:283` — a "none" refutes `c for L, c in zip(letters, cands) if vis[L]["visible"]` (the candidates
  drawn in the chosen camera), in the old order. Docstring `:260-264`. `clarify_pair` is untouched: it never refuted on "none"; an undrawn right mark
  now gives it "none" instead of "cannot tell", both of which bind no bin.
- Tests: `pilot/tests/test_agent_oracle.py:19` `test_which_judges_the_drawn_marks_only` (rewritten from
  `test_which_says_none_when_the_body_is_unmarked_and_cannot_tell_when_hidden`: the hidden right mark now gives "none"; a drawn right mark among
  hidden ones is still picked); `pilot/tests/test_agent_routines.py:94` `test_ask_user_none_refutes_only_the_drawn_candidates` (two cases: right body
  unmarked; right body behind the undrawn mark).
- RED: oracle `assert 'cannot tell' == 'none'`; routines `ob.refuted == ['tomato_sauce_1#0', 'tomato_sauce_1#1']` (the undrawn candidate refuted too)
  instead of `['tomato_sauce_1#0']`. GREEN: both pass; `test_yesno_and_refusals` (hidden yes/no -> "cannot tell") unchanged and passing.
- Spec Section 8 note (line 253-257): "(Amended after the runs, 2026-10-06: the task giver judges the drawn marks only, as a person looking at the
  picture would: ... "none" ...; "cannot tell" stays the yes/no form's answer ...; the agent's "none" refutes only the drawn candidates. In the runs ...)".

## Item 3. A search view is no resolution action

- Change: `pilot/cap_pilot/agent/loop.py:238-252` — `search = bool(action.params.get("search"))`; for a search `a_rec["search"] = True`
  (`:241`); the view is still charged (3.5 s available, 0.5 s unavailable) and still books `ObserveView.available` at weight 1.0; the resolution
  counter, `a_rec["resolution"] = True`, the `ObserveView.resolves` update and the pending `ObserveView.right` claim are skipped for a search (`:250`).
  Decision: the search's eval-only entry in `resolution_landings` is kept as before (the regret metric classifies by routine name and already counts
  a search's cost as spent; keeping the entry leaves that metric's treatment of searches as in the run version).
- Test: `pilot/tests/test_agent_loop.py:456` `test_a_search_view_is_no_resolution_action` (absent target, available search view: `search` True,
  `resolution` False, cost 3.5 s, the only update is `("ObserveView.available", True)`).
- RED: `assert (None is True)` (no `search` key; the old record had `resolution` True and an `ObserveView.resolves` failure). GREEN: passes.
- Spec Section 5 note (line 210) and Section 4.2 note (line 155-159).

## Item 4. The view plan is reset when the target has no live candidate; the search skips views already taken

- Change: `pilot/cap_pilot/agent/loop.py:156-166` `_observe(..., taken=())` — for a search, when the target has no live candidate the cached plan is
  dropped (`:161`) so `_view_plan` plans around `_fallback_xy` (ruling E9), and the view is the first of the plan whose name is not in `taken`
  (`:164`); the loop passes `counters.views_taken` (`:239`). The closed-on-nothing branch also resets `_views` when the refutation leaves no live
  candidate (`:326-327`). `_reperceive` already reset `_views` unconditionally (R-40, `:154`), unchanged. New edge (reachable in B2-fixed after all 11
  views): a search with every view of the plan taken records `result.skipped = "every view taken"`, `search` True, no charge, no update (`:242-243`);
  `counters.searched` is set, so the policy moves on to the question.
- Tests: `pilot/tests/test_agent_loop.py:475` `test_after_refuting_the_only_candidate_the_search_is_planned_around_the_fallback` (the brief's test:
  A-S confirms the only candidate, the act closes on nothing, the leader is refuted; the search view is S180 with the pose of `view_plan` around the
  neighbour's centre, not A-S); `:516` `test_a_search_skips_the_views_already_taken` (A-S..A-C2 unavailable, S180 and S90 taken, the task giver's "none"
  refutes both drawn candidates: the search is S-90 around the fallback, so the search-path reset and the skip are both exercised).
- RED: `['A-S', 'A-S'] == ['A-S', 'S180']` (the stale A-S re-taken) and `At index 6 diff: 'A-S' != 'S-90'`. GREEN: both pass.
- Spec Section 4.2 note (line 155-159).

## Item 5. A VerifyMarked in which no camera asked is unavailable

- Change: `pilot/cap_pilot/agent/loop.py:228-229` — when `res["answers"]` is non-empty and every entry has `skipped` (the real `verify_marked` writes one
  entry per home camera when it has candidates), the action records `result.skipped = "no camera could ask"` and its per-camera `answers`, charges
  nothing, spends no resolution action, books no update and adds no resolution landing; `counters.verified` stays True (not offered again on the same
  image set; a re-perception resets it as before). The non-empty guard keeps the test fakes that return `answers: []` on the normal path.
- Test: `pilot/tests/test_agent_loop.py:549` `test_a_marked_check_that_asked_nothing_is_unavailable` (real `verify_marked`, one of two candidates
  hidden in both cameras: both cameras skip; then the question, then the act; time 30 + 12 s; no VerifyMarked update).
- RED: `KeyError: 'skipped'` (the old record was a charged resolution action with a VerifyMarked.resolves failure). GREEN: passes.
- Spec 3.4 note (line 121-124) and Section 5 note (line 210).

## Item 6. The blocked path decides again on the refreshed status

- Change: `pilot/cap_pilot/agent/loop.py:281-291` and `:319-320` — after the blocked neighbours' VerifyMarked runs, `redecide = not cfg.oneshot and
  status_before_act == "confirmed" and ob.status != "confirmed"` (the real check recomputes D and every status through `_recheck_duplicates`). If so,
  nothing is executed: the action record keeps `acted` False, `blocked`, `status_before_act`, the pre_checks and their costs, gets
  `result.retry = "re-decided after the neighbours' check"`, the evidence (the wrist yes/no about to be used) is cleared and the loop continues to a
  new decision; the next act runs its own pre-checks under the step's call id. Otherwise the act is retried with `-r` as before (also for an
  ActRaised on a target that was not confirmed, as the brief says "no longer confirmed").
- Test: `pilot/tests/test_agent_loop.py:573` `test_a_blocked_act_decides_again_when_the_neighbours_check_changes_the_status` (the sauce's check moves
  its vote onto the candidate lying on the soup, D contests the soup; actions Act (re-decided), VerifyMarked, AskUser, Act; executed call ids
  `["l-0-direct-0"]`). The existing `test_action_costs_add_up_to_the_step_time` (contested target, status unchanged) still acts with `-r`.
- RED: `(['Act'] == ['Act', 'VerifyMarked', 'AskUser', 'Act'])` (the old code executed `-r` on the stale status). GREEN: passes.
- Spec 4.6 note (line 177-178).

## Item 7. A conflicting rebind keeps the earlier bin and records the conflict

- Change: `pilot/cap_pilot/agent/knowledge.py:25-39` `bind` — a non-None bin that differs from the bound bin keeps the earlier bin and appends
  `{"new_bin", "question_record"}` to the binding's `conflicts` list (present only when non-empty, carried across later binds); exclusions accumulate
  and the latest question record is kept, as before. `ask_user`'s step-record field `bound` still reports the picked candidate's bin (unchanged).
- Test: `pilot/tests/test_agent_persist.py:27` `test_a_conflicting_rebind_keeps_the_earlier_bin_and_records_the_conflict` (tall then medium: tall kept,
  one conflict; agreeing and binless rebinds add none; `apply_bindings` still excludes a medium candidate; guard and JSON round trip).
- RED: `assert ('medium' == 'tall'` (the old bind replaced the bin). GREEN: passes.
- Spec Section 7 note (line 239).

## Item 8. Documentation drift (comments and spec notes; no behaviour change)

Code comments and docstrings:
- `pilot/cap_pilot/agent/belief.py:18` — 0.20 m is the initial threshold, twice the initial 90th percentile 0.10 m (`knowledge.ENV_P90_INITIAL_M`).
- `pilot/cap_pilot/agent/belief.py:83` — `pose` names its `"candidate"` and is valid only for it (R-21).
- `pilot/cap_pilot/agent/routines.py:350-354` `plan_state` docstring — the stale-pose rule (R-21), parking at PARK_BEHIND_M and `info["unperceived"]`
  (R-24).
- `pilot/cap_pilot/agent/routines.py:387-394` `act` docstring — refit when there is no pose or it names another candidate (R-21); corrector only for
  home-only clouds; the leaders' rollout (`grasp_candidate`, `grasp_ok_leaders`) and the same-grasp rule (R-26).
- `pilot/cap_pilot/agent/decide.py:28` — the views' third field means "offered = not yet taken in this step".
- `pilot/scripts/analyze_agent.py:2` — the ask sweep lists the "3" point.

Spec notes (`docs/superpowers/specs/2026-10-03-agent-v1-design.md`, found by content; current line numbers): 73 `Candidate.image_id` (R-44); 74 the
one-candidate yes/no form and its vote (the agent camera's yes votes although its verdict weight is 0); 121-124 VerifyMarked's yes/no form and skipped
cameras (aligned) plus item 5 (amended); 140-143 (old 133-136) the wrist yes/no is asked before the act, placed is judged by the executor's stage checks,
"ambiguous buys one more observation" moved to version 2 by the 4.5 amendment; 155-159 (old 147-148) R-41 (aligned) plus items 3 and 4 (amended);
167-168 (old 150-156) R-42 and R-43; 177-178 item 6 (amended); 180 (old 167) the fixed order also lacks VerifyMarked, the view budget and the question
gate; 210 (old 194-197) the undeclared weight-1.0 `.resolves` / `.available` updates (aligned) and items 3 and 5 (amended); 223 (old 210) the v1 case
row carries no contact fields; 225 (old 212) re-perception re-captures both home cameras and the wrist image is non-home and teaches the corrector
nothing; 226 (old 213) ambiguous; 234 (old 220) the store path used, `outputs/pilot/agent_<scene>_<arm>/store/` (the sweep `agent_<scene>_ask<cost>`);
239 item 7 (amended); 253-257 (old 237-240) item 2 (amended) and "counts questions, not time" (aligned). Behaviour changes are marked "Amended after
the runs, 2026-10-06", documentation alignments "Aligned after the runs, 2026-10-06"; each amended note says what the run version did.

## Item 9. The plan (`docs/superpowers/plans/2026-10-03-agent-v1.md`; not in snapshots: `snap.sh` removes `docs/superpowers/plans`)

Produces bullets updated:
- Task 1: `Candidate(..., image_id=None)` and `.to_dict()` with image_id; `add_candidate(..., image_id=None)` (new candidates only); `.pose` with
  `"candidate"`.
- Task 8: `PARK_BEHIND_M`; `Context.nonhome_images`; the skipped results of `verify_marked` (no live candidate; per-camera skipped entries; the yes/no
  form for one candidate), `ask_user` (no visible candidate; "none" refutes drawn candidates; `on_table`), `clarify_pair` (no visible mark);
  `plan_state`'s stale-pose rule, parking and `info["unperceived"]`; `act`'s `grasp_candidate`, `grasp_ok_leaders`, `geometry.home_only`, the refit
  rule, the corrector rule, the same-grasp rule; `learn_from_contact` and `physical_evidence` behaviour; `FakeScene(plannable=False, positions=None)`.
- Task 9: `MAX_ACTIONS = 16`, `VIEW_CHECK_S = 0.5`; `_reperceive`; the action record keys (`cost_s`, `resolution`, `result` incl. `retry` values,
  `pre_checks`, `answers`, `search`, `contact_learning`); the search plan reset and skip; this wave's loop rules.
- Task 10: `load_run` raising (R-58) and invalid layouts (R-50); `abstention_metrics`; `agent_time`; `extra_time_median_s` (agent time) and
  `extra_total_time_median_s`; `cold_warm` with agent time (R-62); `report`'s `abstention`; `run_agent.plan_truth` (R-61); the "3" sweep point (R-18).
- Also (my changes made them lag): Task 3 `bind` (conflicts) and Task 6 (the oracle judges drawn marks only).

Code blocks: the 11 blocks of the files changed in this wave (oracle_user.py, routines.py, knowledge.py, loop.py, decide.py, belief.py,
analyze_agent.py, test_agent_oracle.py, test_agent_routines.py, test_agent_persist.py, test_agent_loop.py) were replaced by the file contents (each
located as the block equal to the task-12-fix2 file); a check over all 26 python blocks that start with a file's first line reports every one
byte-identical to its file. Expected counts updated: persist + belief 23 -> 25 (it was already 24 before this wave), routines 14 -> 15 passed (1
skipped), loop 15 -> 21, the fast suite 330 -> 338 passed (52 skipped) in Task 10 Step 7 and Task 12 Step 1, with the reason stated.

## Files that differ from snapshot task-12-fix2

From `diff -rq snapshots/task-12-fix2 snapshots/final-fixwave` (12 files):
- `docs/superpowers/specs/2026-10-03-agent-v1-design.md`
- `pilot/cap_pilot/agent/belief.py`, `decide.py`, `knowledge.py`, `loop.py`, `oracle_user.py`, `routines.py`
- `pilot/scripts/analyze_agent.py`
- `pilot/tests/test_agent_loop.py`, `test_agent_oracle.py`, `test_agent_persist.py`, `test_agent_routines.py`
Outside the snapshots: `docs/superpowers/plans/2026-10-03-agent-v1.md` (Produces prose, code blocks, counts). Not edited:
`docs/capability-agent-predeclaration.md`, `docs/capability-agent-results.md`, `pilot/tests/_agent_fakes.py`, every pinned pilot module.

## Concerns

1. `scripts/analyze_agent.py` is pinned in the pre-declaration (0c7990273fd3); its docstring-only edit (item 8) changes the hash to 70cba4d20eed. The
   results document's "rehashed at analysis time, the current files give the same values" stays true of analysis time, not of the current files.
2. A re-run gets module version 5638c92f539e: a store copied with `--store-init` from a run-version store loads its table read-only and resets its
   corrector (the store's version rule).
3. Item 3 keeps the search's eval-only `resolution_landings` entry (stated above); `agent_stats.regret` and `agent_time` already treat searches by
   routine name, so their handling is unchanged, while `resolution_actions_per_state` (the `resolution` flag) no longer counts searches.
4. Item 6 re-decides only for a target confirmed before the act (the brief's "no longer confirmed"); a not-confirmed target whose status the check
   changes is acted on as before. `ask_user`'s `bound` field reports the picked candidate's bin even when `bind` keeps a different earlier bin.
5. `.superpowers/sdd/2026-10-03-agent-v1/global-constraints.md` still states the run version's oracle rule; it is outside this brief and not edited.
