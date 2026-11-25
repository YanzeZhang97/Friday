# The engineering edit EF (operator, 2026-11-24; not written by an actor)

What the operator added to the shared package of actor session 0025 (frozen round 18;
`records/2026-11-23-round-18/actor-session-0025/package/`) to make the policy **earlier-candidates-first** of the
comparison before round 19. No model was called.

- `make_ef.py`: the script that makes the derived hand-over (its head says what it changes and what it leaves).
- `appended_code_F.py`: the lines appended after the last line of `bottle_relocation.py` for policy F (the registered
  policy). No line above them is changed: 157 functions identical, none changed, five new.
- `appended_code_S.py`: the same for the supplementary arm S; it differs from F in one constant
  (`EF_HYPOTHETICAL_TIER = True`).
- `skill_model_F.diff`, `skill_model_S.diff`: what changes in the package's `skill_model.json` (two function names
  and one declared parameter, `earlier_rank`).

Everything else of session 0025's hand-over (the two tasks' programs, declarations, monitors and monitor
specifications) is used byte for byte.
