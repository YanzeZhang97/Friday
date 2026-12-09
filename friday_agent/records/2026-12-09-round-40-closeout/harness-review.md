# Two harness issues of round 40: what is confirmed, what is recommended

Agent B, 2026-12-09. The user's instruction of 2026-12-09 (PROJECT.md D122, item 3): "Check why the host could not
recognize when regression runs supported the prediction that behavior would stay the same on other starts. Also
review session 0155 and propose a way to detect repeated responses that produce no submission while allowing enough
time for a substantial first program. Document what you confirm and what you recommend. Implementation can follow on
GCP after migration is verified."

Nothing was changed for this review: the framework is 0.46.1 as it ran round 40. Both recommendations change what
the host does in a learning cycle, so each is a new framework version and the user's decision. The facts below are
read from the code and from the cycle logs and session streams on the host; no result of a run is in this file.

## 1. A prediction that behaviour stays the same at other starts

### What happens

After a revision, the Actor writes what it expects of its change in `expectations.json`: for a skill, a `measure`
(one of `candidates`, `condition_evaluations`, `solver_calls_planning`, `execution_attempts`, `control_steps`), a
`direction` (`fewer`, `same`, `more`) against the code before the change, and whether it `applies` to `every_start`
or to `some_starts`, with a `condition` in words. The host runs the code before and after the change from the same
starts and reads each expectation by a fixed rule, `learning_cycle.expectation_results`
(`friday_agent/src/friday_agent/learning_cycle.py`, line 371).

For `some_starts` the rule looks only at the matched pairs in which the measure differs:

```python
moved = [(pair, value) for pair, value in seen if measure in pair["differs"]]
status = "condition_not_met_by_any_run" if not moved else "as_expected" if all(value for _pair, value in moved) else "not_as_expected"
```

With `direction: "same"`, `value` is `after == before`. A pair is in `moved` only when the measure differs, so
`value` is false for every pair the rule looks at. **For an expectation of `same` at `some_starts`, `as_expected`
cannot be reached.** The two readings left are:

- no matched pair differs in the measure: `condition_not_met_by_any_run`. The regression runs reproduced the old
  behaviour exactly, which is what was predicted, and the rule says they did not test it;
- one matched pair differs: `not_as_expected`, whatever the others show. In practice the pair that differs is the
  start the revision was written for, the one the prediction leaves out.

Both readings are triggers. `not_as_expected` becomes `contradicted_prediction` ("an expectation of the last
revision that the matched runs do not show"), `condition_not_met_by_any_run` becomes `untested_assumption`
(`learning_cycle.py`, lines 2428 and 2435), and both are among `SECOND_PASS_TRIGGERS`: each can call the Proposer
for a second pass.

The form invites the combination. The Actor's guide (`transfer_round.py`, lines 520 to 526) offers every direction with
either `applies`, and tells the Actor: "An expectation that applies to some starts is tested only by a pair of runs
in which that measure differs". For `fewer` and `more` that sentence is right: a change that is exercised only
under a condition shows in the pairs that differ. For `same` it describes a test that no pair can pass.

### What the logs show

The nine cycles of rounds 35, 39 and 40 logged 19 readings (`expectations_read`) with 115 expectations.

| `applies`, `direction` | as_expected | not_as_expected | condition_not_met_by_any_run |
|---|---|---|---|
| every_start, fewer | 6 | 0 | 0 |
| every_start, same | 14 | 0 | 0 |
| every_start, more | 5 | 1 | 0 |
| some_starts, fewer | 30 | 2 | 3 |
| some_starts, more | 32 | 1 | 1 |
| **some_starts, same** | **0** | **16** | **4** |

Twenty expectations were of `same` at `some_starts`; none was read as met. They are 16 of the 20 readings
`not_as_expected` of all three rounds. In each of those 16 the measure was unchanged at every matched start but one
(two to five unchanged starts, one changed); in the other four it was unchanged at every matched start.

In round 40 this reading was the only evidence of the trigger that called the Proposer for its second pass in the
first and in the second task: `pilot-40-p40a/cycle.jsonl` entries 81 and 82 (session 0163, and entry 89 for its
correction 0164), `pilot-40-p40b/cycle.jsonl` entries 54 and 55 (session 0179). Each trigger entry lists one item,
the expectation. In the third task the same reading occurred twice (entries 83 and 111) and was not what the next
step was called for.

### What is recommended

1. **Read `same` at `some_starts` by the pairs that are unchanged.** `as_expected` when at least one matched pair
   shows the measure unchanged; `not_as_expected` when the measure changed in every matched pair;
   `no_matched_run` without a pair. The starts that support it are listed in `starts`, as for the other readings.
   This is the literal sense of the form (at some starts the measure stays the same) and needs no reading of the
   condition's words. Replayed on the 20 logged expectations with their logged pairs, all 20 read `as_expected`.
   The rules for `fewer` and `more`, and for `every_start`, stay as they are.
2. **Say it in the Actor's guide.** Replace the sentence quoted above by one that tells both cases: an expectation
   of `fewer` or `more` at some starts is tested by the pairs in which the measure differs; one of `same` by the
   pairs in which it does not.
3. **Optional, for an exact reading: let the Actor name the starts.** A list `starts` of the names of development
   starts the Actor was given runs from (the names a role already reads in `pairs.md`), beside the condition in
   words. Where it is given, the rule reads exactly those pairs: all show the direction, one does not, or none of
   them has a matched run. Without it a prediction that fails at one named start can hide behind another start
   that is unchanged; rule 1 cannot see that, because the condition is words.
4. **Tests to write first** (they fail on 0.46.1): `same` at `some_starts` with one changed pair among unchanged
   ones is `as_expected`; with every pair changed, `not_as_expected`; the signals of such a cycle hold no
   `contradicted_prediction` from it; the logged pairs of the two round-40 readings above, as fixtures on the host
   side, give no trigger of a second pass.

What it changes for an experiment: fewer second passes of the Proposer that are called by a prediction the runs in
fact supported. The cycles on record are not re-read by a new rule; their logs stand as written.

## 2. Session 0155: four responses of thought and no submission

### What happened

Session 0155 was the first Actor session of round 40 (the first program of the first task, from an empty library;
Opus 5.5, effort `xhigh`). It ran from 01:41:19 to 03:05:21 CST on 2026-12-08. It read the whole workspace (22 tool
results) and wrote 20 characters of text. Then four responses in a row each reached the output limit of one response
(128,000 tokens) with nothing but thinking: no text, no tool call, no file. The client continued the session by
itself after the first three and ended it after the fourth with `terminal_reason: api_error`,
`api_error: max_output_tokens`. Nothing was handed over. It was charged 581,922 tokens (output 514,035). The
driver's static check then refused the empty hand-over, and the rule of the frozen driver gave one correction
session (0156), which handed over the program after reaching the limit three times itself (645,943 tokens).

The safeguard of framework 0.33.0 (`roles.py`, `limit_observations`; the user's instruction of 2026-11-29,
PROJECT.md D82) worked as registered: it stops nothing. At each retry boundary (the client's own message "Output
token limit hit." after a response that reached the limit) it logs what the launcher could see of the stretch
before it: `seen` when a tool result came back or a file was saved below the hand-over directory, `none_seen`
otherwise, and how many stretches in a row showed nothing. For 0155 it logged `seen`, `none_seen`, `none_seen`
and warned twice (`response_limit.jsonl` of the session); the fourth response ended the session before a fourth
boundary.

### What the sessions on record show

Every session that reached the limit since the safeguard exists (2026-12-03 to 2026-12-08), all of them Actor
sessions that write a program. S: a stretch with something seen; N: a stretch with nothing seen.

| Session | Boundaries | Minutes | Output tokens | How it ended |
|---|---|---|---|---|
| 0073 | S | 38 | 251,031 | program handed over |
| 0075 | S | 48 | 308,773 | program handed over |
| 0077 | S | 45 | 293,397 | program handed over |
| 0087 | S N N | 74 | 484,850 | program handed over |
| 0096 | S | 44 | 293,025 | program handed over |
| 0107 | S N | 68 | 428,795 | program handed over |
| 0123 | S S N | 74 | 490,902 | program handed over |
| 0141 | S N | 64 | 419,605 | program handed over |
| **0155** | S N N, then a fourth response at the limit | 84 | 514,035 | ended by the client, nothing handed over |
| 0156 | S N N | 77 | 478,401 | program handed over |
| 0175 | S | 38 | 251,393 | program handed over |
| 0187 | S | 42 | 287,492 | program handed over |

What follows from it:

- A substantial first program at this effort takes one to three full responses of thought before the first file
  is written. Three of the eleven sessions that delivered (0087, 0123, 0156) reached the limit three times.
- Two of them (0087, 0156) delivered after two stretches in a row with nothing seen. The rule the review of
  2026-11-29 left open, "stop when two stretches in a row show nothing" (docs/agents/agent-b.md B-0132), would
  have cut both. It is refuted by these two sessions.
- No session on record went on after a fourth response at the limit. 0155 ended there, and so did the two
  sessions of the earlier replay that ended without a hand-over. In the streams read for this review and for
  the one of 2026-11-29, the client continues at most three times in a row. The client's documentation, as a lookup on 2026-12-09 found it, describes neither
  this continuation nor a setting for its number; `CLAUDE_CODE_MAX_OUTPUT_TOKENS`, which the error message names,
  is capped at the model's own limit, and a fixed budget for thinking is ignored by a model with adaptive
  reasoning. These three statements are from the documentation and were not tested here.
- So before the fourth response, 0155 cannot be told from 0087 and 0156 by anything the launcher sees; at the
  fourth, the client has already ended it. The signal "responses at the limit that produce no submission" exists
  and is logged. What is missing is not detection during the session but a name for this ending and room beyond
  the client's three continuations.

### What is recommended

1. **Stop nothing before the client does.** Keep the session running through three boundaries whatever they show.
   Any earlier stop would have cut sessions that delivered.
2. **Detect the ending and give it a name of its own.** A session "ended at the response limit without a
   submission" when all of these hold: the client's result says `max_output_tokens` (or the stream ends after a
   boundary); the last two logged stretches are `none_seen`; the hand-over directory has not changed since the
   session started. All three are visible to the launcher. Record it under that name in the session's record and
   in the cycle's log, with the number of responses at the limit and what they cost. On 0.46.1 it is told as
   `status: error` and then as an ordinary refusal ("the actor handed over no program.py"). No session that
   delivered matches the three conditions; 0155 does.
3. **Give room beyond three continuations, in the same session.** When a session ends this way, continue the same
   client session once (`claude -p --resume <session>`, which the client documents) on the same ledger session,
   allowance and stop line, with one fixed sentence from the host that states the fact of the interface and gives
   no advice: the last response reached the limit of one response; what is not saved below the hand-over directory
   when the session ends is lost. If the continued session again ends without a submission, the existing rule
   follows (one correction session, then the task has no runnable submission). The count that then ends it is six
   responses at the limit in a row with nothing seen, across the two turns. To be checked before this is
   registered, with a model session the user authorizes: what a resumed turn keeps of responses that were cut at
   the limit (the documentation names messages, tool calls and results, and says nothing of the thinking).
4. **Or keep the rule as it is and only name the ending** (recommendations 1 and 2 without 3). Round 40 shows
   the cost of that: the correction starts from the same workspace with nothing of the first session and needed
   three responses at the limit again.
5. **Tell the Actor the limit as a fact of its interface**, in the task text of a first program: one response is
   limited to 128,000 tokens of output, thinking included, and nothing is kept of a response that ends at the
   limit unless it was written to a file. One sentence, no suggestion of how to work. This is text a role reads,
   so it is the user's decision; it is the only one of the five that changes what a session is told.
6. **Tests to write first:** the three conditions of recommendation 2 on the logged streams of 0155 (the ending
   is named) and of 0087, 0123 and 0156 (it is not), replayed as the safeguard's own tests replay streams; the
   launcher's continuation with a stand-in client that ends once with `max_output_tokens`.

What stays as registered until the user decides: the safeguard logs and warns and stops nothing; a refused first
program gets one correction.
