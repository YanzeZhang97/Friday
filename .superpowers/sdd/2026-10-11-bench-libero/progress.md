# Ledger: LIBERO-Pro benchmark shell (Agent B)

Spec: `docs/superpowers/specs/2026-10-11-libero-pro-benchmark-design.md` (81047ba). Plan: `docs/superpowers/plans/2026-10-11-bench-libero.md`. Decisions: B-0046, B-0047.

| time (CDT) | task | what | result |
|---|---|---|---|
| 2026-10-11 17:22 | — | plan and ledger written | — |
| 2026-10-11 17:26 | 1 | `SceneConfig.suite` (default libero_90); `Scene` reads `config.suite`; test added | c14f52d; fast suite 428 passed / 53 skipped |
| 2026-10-11 17:26 | 2 | `cap_pilot/bench/libero_pro.py`: LEXICON, parse_instruction, parse_bddl, Catalogue (30 tasks, init files present, suite indices), scene_config_for (MissingSpecs) | committed after Task 2's 9 tests passed (1 skipped until Task 3); fast suite green |
| 2026-10-11 17:26 | — | next: Task 3 (specs measurement, GPU, needs the user's go), Task 4 (layout from initial state; truth keys), Task 5 (driver) | waiting on the user's GPU go for Task 3; Tasks 4–5 can start without GPU except their slow tests |
| 2026-10-11 17:49 | 3 | `scripts/measure_bench_specs.py` → `cap_pilot/specs_libero_object.json` (+ provenance); GPU 1 MuJoCo only, after the user's go ("1. go") | 40875a8. **Finding**: libero_object scenes rest their objects on z = 0 (not TABLE_TOP 0.4368); robot base at [-0.6, 0, 0] (scene 1: [-0.51, 0, 0.42]); agentview camera at [0.897, 0, 0.65] (scene 1: [0.607, 0, 0.96]); basket rim z 0.141 (scene 1: 0.578); cameras present: frontview, birdview, agentview, sideview, galleryview, robot0_robotview, robot0_eye_in_hand |
| 2026-10-11 17:49 | 4 | `BenchScene.build` (table_top measured from the resting objects, no pinned edit), `apply_init_state` (LIBERO's pre-settle states: objects rise 0.3–3.8 cm during the first steps, as in every LIBERO evaluation; stability checked after settling), `layout_from_state`, `guard_bench_record`; simulator test passes (base + swap of the alphabet-soup task, states 0–2) | b36842e; fast suite 441 passed / 54 skipped. **Finding** (alphabet-soup task, 50 states): target, salad dressing and tomato sauce never move; cream cheese, milk, butter jitter ≤ 1.4 cm; swap puts the soup where butter was (−0.199, −0.08 vs −0.2, −0.08) |
| 2026-10-11 17:49 | — | survey of what the 50 states vary in all 30 task variants (`out/init_state_variability.json`), running in the background | pending |
| 2026-10-11 17:49 | — | **Gap for A**: the tool stamp is `tool_tag|perception_version|lp` (code hashes); the camera set is not in it although spec §1.1 lists it among T's invalidators. On the bench the environment id changes, so by the read rule E entries are ignored and B / T entries become weak priors; the moved agentview camera is a tool-condition change the stamps do not see | to A in the next B message |
| 2026-10-11 18:09 | — | survey done (second run; the first lost its file to a relative path under `pilot/`): 30 task variants x 50 states, 0 failures; movers ['bbq_sauce_1', 'butter_1', 'cream_cheese_1', 'milk_1'], max spread 0.0258 m; target moves in 4 / 10 tasks | `out/init_state_variability.json`; spec Addendum A1 (A1.1–A1.6) written |

