# The monitor (`monitor.py`, `monitor_spec.json`)

A monitor runs beside your program, in a worker of its own, every `every_n_steps` control steps. It sees only the
public inputs its declaration names and its own short-term state; it has no tool. The monitor is yours and it is
required: write both files in `/work/out`. `check` refuses a hand-over without them, and one whose `monitor.py` or
`monitor_spec.json` is the kit's skeleton (shown at the end of this page) unchanged.

`monitor.py` defines, at the top level:

```python
def monitor(public_observation, action_intent, public_receipt, short_term_state):
    ...
    return {"goal_status": ..., "progress_status": ..., "deviation_events": (...), "evidence_refs": (...), "request": ...}
```

- `public_observation`: `inputs` (input name → value), `times`, `decision_time`, `step_index`, `parameters` (your
  `target_binding`, `window_and_conditions` and the other declared numbers).
- `short_term_state`: an object with two attributes, kept for one episode: `short_term_state.window` (a bounded deque
  of `progress_window_steps` entries) and `short_term_state.values` (a dict). It is not a dict itself.
- `goal_status`: `supported`, `not_supported`, `unknown`. `progress_status`: `opening`, `no_significant_motion`,
  `closing`, `unknown`. `request`: `continue`, `cancel`, `observe`, `recover` (with `recovery`, a key of
  `recovery_map`), `declare_done` (only with `goal_status` `supported` and a declared `confirm_hold_steps`),
  `stop_unknown`. Anything else is read as `unknown` and `continue`. An episode has no recovery allowance: a `recover`
  request is not granted and ends the episode (`recovery_budget`).

`monitor_spec.json` holds what a run reads; the Host fills the rest (versions, validation, and where each number
came from):

```json
{
  "name": "<your monitor's name>",
  "required_inputs": ["<input name>", "<input name>"],
  "feature_pipeline": [],
  "target_binding": {},
  "validity_and_freshness": {"max_age_s": "<your number>"},
  "window_and_conditions": {},
  "check_schedule": {"every_n_steps": "<your number>", "deadline_s": null, "confirm_hold_steps": null},
  "progress_window_steps": "<your number>",
  "recovery_map": {},
  "citations": {"<path of a number or choice>": "<a run you hold, or a frame of one: run:<name>@<step>>"}
}
```

Every `<...>` is yours to write. `citations` is optional: for each number or choice of the declaration (its path, as
`check_schedule.every_n_steps` or `window_and_conditions.<name>`), the run or frame that shows why you chose it. The
Host records each one as `shown` with your reference when it names a run you hold, and as `stated, not shown`
otherwise; `check` tells you which.

Public inputs: `robot.joint_positions`, `robot.joint_velocities`, `robot.gripper_position`,
`robot.end_effector_pose`, `robot.commanded_gripper_position`, `camera.<name>.rgb`, `.depth_m`, `.intrinsics`,
`.pose`. A feature asked of the Host is an entry `{"name", "module": "segment_text_geometry", "camera", "prompt",
"max_requests"?}` of `feature_pipeline`, read as the input `feature.<name>`. An input older than `max_age_s` makes
the judgement `unknown`. A cancel reaches your `execute` as a tool result with the code `cancelled`; name its reason
in the skill's `on_cancel`.
