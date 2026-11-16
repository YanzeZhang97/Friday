# Round 6, what a monitor judged: report (public part)

Started 2026-11-15 12:32 CST by Agent B (operator of this round, implementation model), on the user's follow-up
instruction of 2026-11-15, 09:49 CST (PROJECT.md D51; in full in `docs/agents/agent-b.md` B-0072), items 5 to 8.
**No report session was run and this text is not the output of the experimental model.** It is put together from
what the actor of session 0008 handed over with its code (`actor-session-0008/`: `diagnosis.md`, `changes.md`,
`expected_outcomes.md`, `lessons.md`, `monitor.py`, `monitor_spec.json`) and from the public records of the
round's runs (`*.public.json` here). What only the host knows (the benchmark's criterion, the evaluation and the
measurements of the objects, the scene and perturbation definitions, the seeds, the registration of the cases and
the reading of each event against the simulator's state) is kept out of this file and out of the repository: it
is in `host_only/reports/round-6-report.md` in the run directory and was told to the user in chat. The account of
how the round was set up is in `friday_agent/README.md`, "Round 6".

The round's question, from the user's instruction: can the agent diagnose cancellations of its monitor that the
scene does not support, and improve the monitoring while it stays sensitive to real adverse events, from the
permitted observations alone. Disabling alarms does not count as success.

## 1. What ran

| | |
| --- | --- |
| Why the monitor | by a rule registered before the frozen extension of round 5, a repeated failure of the revised model's selection or composition there would have come first. There was none |
| Framework | 0.10.0, code hash `b53de775efd5...` in every record of this round; the planner, the limits of an episode and the bounds of the search are those of round 5 |
| Actor session 0008 | `claude-opus-5-5`, effort `xhigh`, 11:41 to 12:04 CST; 489,271 tokens charged against an estimate of 700,000; the hand-over passed the static check with no refusal and no note |
| Handed to it | the public records of nine runs of its last bundle and of two runs of the bundle before; a compact evidence package made from those exports; its last hand-over; the end-of-episode bit of its earlier episodes; the user's requirement, word for word. No evaluation of the host and no reading of any event by the operator |
| Development episodes | two of three: the bundle of round 5 under this framework, then the revised bundle, both from a handed start in which the host moves a standing object once (a registered perturbation) |
| Frozen | the revised bundle (`36868df02af3...`) before any validation case; the bundle of round 5 again under this framework (`5b2d00bf8ed1...`, the same four file digests) |
| Validation | six registered cases on starts handed to no actor, both bundles on each (section 6) |
| Model calls during episodes | none |

## 2. What the actor found, by its own documents

`actor-session-0008/diagnosis.md`. The actor was asked to establish, event by event and from the records alone,
whether what an event names happened in the scene. It was told neither which events are of which kind nor any
cause.

- **Every event of the eleven records is listed with a reading and the record that shows it.** It reads all 23
  `bottle_displaced` events of six runs of its bundle as not supported, the nine `pull_stalled` cancels of that
  bundle as supported (the drawer's stop), and one `pull_stalled` of the bundle before as not supported.
- **Its diagnosis of the 23**: the monitor kept one tracked thing, taken as the best-scoring candidate within a
  radius that held two things whose scores differ by less than 0.004; when the other one was taken at two checks
  in a row, the change counted as a move. Its evidence: both positions are in the same perception answer at the
  event's check, each position repeats to 0.1 mm whenever it is taken, and the first and last frames show both
  things in place. It considered a real move and a merged mask and refuted both from the records.
- **Effects it found that no event had reported**: in the two handed runs of the bundle before, a placed thing
  fell during the second carry and lay to the end; that monitor judged lying on the tracked thing only and excused
  it when the hand was near.
- **What it could not decide** is said as such: why three runs of its bundle show no confirmed switch, and whether
  its last monitor would have reported a fall in a run, since none occurred.

## 3. What the actor changed

`actor-session-0008/changes.md`, in three parts as asked.

- **Monitor.** One *place* for every standing thing, each matched to the nearest candidate at every check; nothing
  is "the" thing any more. A standing candidate at no place is classed as set down by the robot (the hand was at
  it or released there), as displaced (a place that the hand did not take is empty and a new position is occupied,
  each for two checks), or as dropped. A thing seen lying is reported once when it is new, also when the hand is
  near. A place that stays empty is reported without a cancel. By the files: `monitor.py` 728 to 1,006 lines; of
  20 functions 17 are unchanged, 1 changed, 2 removed and 9 added; the declaration gains ten parameters and loses
  three. The prompts, the cameras, the request shares and the check schedule are unchanged, so every recorded
  check can be judged again.
- **Model.** No change. `skill_model.json` and `program.py` are byte-identical to the hand-over of round 5.
- **Execution.** No change.

`expected_outcomes.md` states, before anything ran, what the revised monitor will report on each of the eleven
records when judged again, what it will report on a fall, a push and a drop in a new run, and where the actor
expects it to fail: things that are not of the watched kind, moves under 0.03 m, a thing knocked away while the
hand is near and then not seen, a lying thing that was hidden at the first look.

## 4. The revised monitor judged again on the handed records (CPU, before any episode)

Open loop: the recorded steps and features, no simulator. This is development evidence, not validation.

| Records | As recorded | Revised monitor, judged again |
| --- | --- | --- |
| nine runs of the bundle of round 5 | `bottle_displaced` at 23 checks in six runs, with 6 cancels; `pull_stalled` with a cancel once in each; nine declarations | no `bottle_displaced`, no other bottle event; the same nine `pull_stalled` cancels; the declarations at the same nine steps |
| the two runs of the bundle before | one `pull_stalled` cancel at step 1,120 of one run; no event when a thing fell | `bottle_lying` with a cancel at step 1,400 in both; no `pull_stalled` at 1,120 |

Every line of the actor's table of expected replay outcomes holds.

## 5. The two development episodes, by the public record

The same handed start, in which a standing thing is moved once while the hand approaches the handle.

| | The bundle of round 5 | The revised bundle |
| --- | --- | --- |
| `bottle_displaced` | at steps 100 (cancel), 160 and 200 (continue) | at step 220 only, with a cancel; the event names one place left empty for two checks and a new position 0.0796 m away seen at two checks |
| The model's own check during the grasp | "a bottle-like thing stands where none stood before", one revision to the same plan | the same |
| The bundle's own goal check at the end | held | held |
| Completion declared | 580, confirmed at 590 | 600, confirmed at 610 |

Which of these events the scene supports is the host's reading and is in the host-only report.

## 6. Validation: six registered cases, both bundles, by the public record (added 2026-11-15 13:28 CST)

Twelve frozen checks, pairs with the revised bundle first, on starts handed to no actor; all valid. "Round 5's
bundle" is the same four files as in round 5, frozen again under this framework. Control steps.

### 6.1 The four cases without a perturbation

| Case | Bundle | First search | Predictions | Revisions | `bottle_displaced` | Other cancel requests | Own goal check at the end | Completion declared | Episode ended |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `val-single`, one object | revised | relocate > grasp > pull | 7 confirmed | 0 | none | `pull_stalled` at 1,360 | held | 1,440, confirmed at 1,450 | 1,450 |
| | round 5's | the same | 7 confirmed | 0 | none | `pull_stalled` at 1,360 | held | 1,440, confirmed at 1,450 | 1,450 |
| `val-neither`, two objects | revised | grasp > pull | 3 confirmed | 0 | none | `pull_stalled` at 500 | held | 580, confirmed at 590 | 590 |
| | round 5's | the same | 3 confirmed | 0 | 3 checks, 160 to 590, cancel at 160 | `pull_stalled` at 500 | held | 580, confirmed at 590 | 590 |
| `val-one`, two objects | revised | relocate > grasp > pull | 7 confirmed | 0 | none | `pull_stalled` at 1,380 | held | 1,460, confirmed at 1,470 | 1,470 |
| | round 5's | the same | 7 confirmed | 0 | 5 checks, 960 to 1,340, cancel at 960 | `pull_stalled` at 1,360 | held | 1,440, confirmed at 1,450 | 1,450 |
| `val-both`, two objects | revised | relocate > relocate > grasp > pull | 11 confirmed | 0 | none | `pull_stalled` at 2,380 | held | 2,460, confirmed at 2,470 | 2,470 |
| | round 5's | the same | 11 confirmed | 0 | 6 checks, 1,600 to 2,360, cancel at 1,600 | `pull_stalled` at 2,400 | held | 2,480, confirmed at 2,490 | 2,490 |

- **`bottle_displaced` in these four cases: revised bundle none; round 5's bundle 14 checks in three runs, with
  three cancels.** In each of the fourteen the `from` and `to` positions are the two places at which the bundle's
  own perception sees a standing candidate, alternating from event to event, as in round 5.
- **Nothing else differs.** In every case the two bundles give the same sequence, the same bindings and places and
  the same search counts, every prediction is confirmed, and both declare. Their program and skill model are the
  same files.
- No perception request of a monitor was refused in any run of this round.

### 6.2 The two positive controls

In each the host moves a standing object that the robot is not acting on, once (a registered perturbation; which
object, how far and when are host-only). The public record shows it only through the cameras.

| Case | Bundle | `bottle_displaced` | Own goal check at the end | Completion declared |
| --- | --- | --- | --- | --- |
| `pos-shift-two`, two objects | revised | one event, at step 220, with a cancel: one place left empty for two checks and a new position 0.0795 m from it seen at two checks | held | 580, confirmed at 590 |
| | round 5's | one event, at step 220, with a cancel: `from` and `to` 0.126 m apart | held | 580, confirmed at 590 |
| `pos-shift-single`, one object | revised | one event, at step 920, with a cancel: 0.0798 m | held | 1,440, confirmed at 1,450 |
| | round 5's | one event, at step 920, with a cancel: 0.0798 m | held | 1,440, confirmed at 1,450 |

In all four runs the model's own check during the next skill also reported that a bottle-like thing stood where
none stood before, and the plan was revised once to the same remaining plan. Whether each event names what
happened in the scene, and how long after it, is the host's reading and is in the host-only report.

## 7. The evidence asked for, against the public record

| Asked (the user's items 5 and 6) | What the public record shows |
| --- | --- |
| Evidence, proposed changes and expected outcomes before execution | the four documents of the hand-over, written before any episode of the revised bundle: every event read with its record, three explanations weighed, each change with its evidence, and a table of what the replay of each record will show |
| A diagnosis of unsupported cancellations, with nothing supplied | the actor's own reading of 23 events as not supported and its account of why; the task text names no event, no cause and no way to decide |
| Improved monitoring | no `bottle_displaced` in the four validation cases without a perturbation, where the bundle of round 5 raised it at fourteen checks on the same starts |
| Sensitivity to real events retained; disabling alarms is not success | the revised monitor still raises `bottle_displaced` with a cancel in both positive controls and in the development episode, and `bottle_lying` in the replay of the two records in which a thing fell; the rule was rebuilt, not removed |
| Completion judgement and task behaviour unchanged | the same plans, bindings, predictions and search counts as the bundle of round 5 in all six cases; all six declarations confirmed |

## 8. Limits

- **One learning session**, as in round 5. Whether another session would produce the same repair is not known.
- **Six validation cases** of one task and one layout with one object class: counts, not an estimate of a general
  success rate. The reading rules and the cases were registered before the session.
- **What the positive controls are**: one kind of real event (a standing object moved once by the host), at two
  moments, with one and with two objects in view. A fall or a drop was not met in a live run of the revised
  bundle; the replay shows the report of a fall on two records. Smaller moves, things that are not of the watched
  kind, a thing knocked away while the hand is near, three objects, lying objects at the start and objects that
  overlap in the image are outside what was tested; the actor's own `expected_outcomes.md` names several of them
  as places where it expects to fail.
- **A replay is open loop** and is development evidence: it says what the monitor would have judged on a recorded
  run, not what a run with it does.
- **Not touched**: the skill model and the search. The third criterion of round 4 stays as registered and is not
  met under its registered definition; whether learned plan estimates help is still unproven.
- **Reported apart, as the user asked**: benchmark completion and completion satisfying the registered
  object-protection criteria are the host's and are in the host-only report; the completion declaration and the
  episode's end are in section 6. Compiled by the operator; Agent A has not reviewed it.

## 9. Qualifications added after review (2026-11-15, 19:55 CST)

Agent A reviewed this round and the two sets of runs before it on 2026-11-15 (`docs/agents/agent-a.md`, A-0064).
It recomputed the ledger, the frozen bundles, the runs and these public summaries independently and found them
consistent with this report. It asked for qualifications to the reading. The user agreed to them (about 19:28
CST), and they are part of the round's assessment. The sections above are unchanged, so the sentence "Agent A has
not reviewed it" in section 8 describes the state before this section.

1. **"Sensitivity to real events retained" is narrower than it reads.** The task text of the session told the
   actor, truthfully, that in some new runs an effect of this kind would really happen, and named the kinds: a
   thing toppled, dropped, or moved while the robot is not acting on it. The positive controls are of one of
   those kinds: the host moves a standing object once, with the hand away, by a clearly visible amount. No
   adverse event caused by the robot itself occurred in a live run of the revised bundle; a fall was only
   replayed on two earlier records. The actor's own `expected_outcomes.md` says where it expects to miss: an
   object knocked away while the hand is near, and very small moves. The bundle of round 5 also reported both
   positive controls (section 6.2; in one of them with a distance that differs from the revised monitor's). So
   **the positive controls do not tell the two bundles apart.** What separates them is the four cases without a
   perturbation (section 6.1).
2. **What improved is the accuracy of the monitor's events, and nothing else.** On the six validation cases the
   two bundles have the same plans, bindings, predictions, search counts and completion declarations. In the
   user's words of 19:28 CST: "Round 6 strengthened event detection." The round does not show that a detected
   change updates the agent's state, changes what it does next, or affects its judgement of the complete task.
   That connection is the subject of the next experiment.
3. **Whose reading this is.** "The revision holds" is the operator's reading under four rules registered before
   the session. Agent A checked the rules and the order of registration, session and validation. Beyond the
   sentence quoted in point 2, the user has not set the wording of this assessment as it did for round 5
   (PROJECT.md D50).
4. **The object being carried.** Nothing in the frozen bundles observes an object while the hand carries it:
   neither the monitor nor the skill model holds a fact about its pose in the hand. The host evaluates carried
   objects under the same registered reference as the others; its findings on that point are in the host-only
   report (addendum of 2026-11-15) and were told to the user in chat.
