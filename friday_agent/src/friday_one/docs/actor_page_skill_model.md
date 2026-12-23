# The skill model you write (`skill_model.json`)

Your program is not run from the top. The planner runs it: it calls `observe`, searches for a short sequence of your
skills whose predicted effects reach your goal check, executes the first step, observes again and judges the step
against what it predicted, then searches again. You write only what the planner reads; the Host writes the rest
(`task`, texts such as `does`, `claim` and `meaning`, the `checks` structure, and `support` and `counterexamples`,
which it takes from the planner's rows of your formal runs). `check` tells you what the Host wrote.

```json
{
  "observe": "<observe function>",
  "goal": "<goal check function>",
  "finish": null,
  "conclude": null,
  "facts": ["<fact>", "<fact>"],
  "skills": [
    {
      "name": "<skill>",
      "candidates": "<candidates function>",
      "execute": "<execute function>",
      "cost_steps": "<your number>",
      "roles": ["<role>"],
      "conditions": [
        {"name": "<condition>", "kind": "<required or advisory>", "basis": "<basis>", "check": "<check function>", "observe": ["<fact>"]}
      ],
      "effects": [
        {"name": "<effect>", "predict": "<predict function>", "tolerance": {"<fact>": "<your number>"}, "scope": "<where it was seen to hold>"}
      ],
      "completion": "<completion function>",
      "deviation": null,
      "on_cancel": {"<reason your execute reports>": "<checks or failed>"}
    },
    {"shared": "<name of a library skill>"}
  ]
}
```

Every `<...>` is yours to write: a name of your program, a fact of your `observe`, or a number you chose.

Each value that names a function names one defined at the top level of `program.py`, with these arguments:

| entry | called as | returns |
|---|---|---|
| `observe` | `observe(previous, focus)` | a dict: fact name → value (or `{"value", "evidence"}`); `None` = not known |
| `goal` | `check(facts)` | `holds`, `fails` or `unknown` (or `{"status", "evidence"}`; `True`/`False` count) |
| `finish` (optional) | `finish(facts)` | called once when the goal is observed; it may move the robot |
| `conclude` (optional) | `conclude(facts, history, end)` | your account at the end (default: the kit's `kit_conclude`) |
| `candidates` | `candidates(facts, limit, history)` | a list of `{"roles": {...}, "parameters": {...}, "evidence": text}` |
| `validate` (optional) | `validate(facts, binding)` | `{"status": "validated"/"refused"/"unknown", "evidence"}` for the step's motions |
| condition `check` | `check(facts, binding)` | `holds`, `fails` or `unknown` |
| effect `predict` | `predict(facts, binding)` | a dict: fact name → the value expected after the step |
| `execute` | `execute(facts, binding)` | `{"status": "done"/"failed"/"cancelled", "reason", "evidence"}` |
| `completion`, `deviation` | `f(before, after, binding)` | a status; for `deviation` a list of `{"what", "evidence"}` |

`facts` is read with `facts.get(name, default)`, `facts.known(name)`, `facts.source(name)` (`observed` or
`predicted`) and `facts.evidence(name)`. A binding is `{"roles", "parameters", "evidence"}`.

Of what `validate` returns only a dict with such a `status` is read. Anything else, a bare word too, and an exception
count as `unknown`; a step whose validation is `unknown` is not refused: it runs when no other sequence is chosen.

Rules that refuse a model (all told at once by `check`):

- `kind` is `required` or `advisory`; `basis` is `geometry`, `solver`, `definition` (hard) or `learned`, `hypothesis`
  (soft). Only a failing `required` condition on a hard basis excludes a candidate; a soft one lowers the estimate.
- `scope` (where a claim was seen to hold, where it was not tried) is yours for every effect and for a condition on a
  soft basis; the Host writes it for a hard basis.
- `tolerance` is a number or a dict fact → number (how far an observed number may lie from the predicted one).
- `observe` of a condition lists facts to observe again when it is `unknown`; they must be facts `observe` returns.
- `on_cancel` maps a reason your `execute` reports when the monitor cancelled the step to `check` (judge by the
  checks) or `failed`.
- The program may not call a tool while it is loaded (at the top level), may not define `run_skill_model`, and may
  not define or bind a name that begins with `kit_` or `KIT_`.
- `{"shared": name}` takes a skill of the library as it is registered; its functions come with it.
