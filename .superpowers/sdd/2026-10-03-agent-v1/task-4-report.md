# Task 4 report: marked questions and language priors

Status: DONE_WITH_CONCERNS (all brief steps done; the concerns are observations for the controller, none blocks Task 5).
Snapshot taken: `task-4` (`.superpowers/sdd/2026-10-03-agent-v1/snapshots/task-4`; base was `task-3-fix1`; it differs from the base in exactly the four files below).
Test summary: `tests/test_agent_marked.py` 7 passed (RED first: collection error); fast suite 257 passed, 51 skipped (250 + 7 new, as expected).

## 1. What I implemented

The three code blocks and the import line of the brief, transcribed by extracting them from the brief file (not retyped) and then compared again with `sed` line ranges: the three new files are byte-identical to the brief's code (test = brief lines 16-108, marked.py = 119-221, priors.py = 227-299; the spike's import line has the same md5 as brief line 307).

- `pilot/tests/test_agent_marked.py` (new, 93 lines, 7 tests, including the pre-flight E7 sample point `x = 32 + RADIUS - 5`).
- `pilot/cap_pilot/agent/marked.py` (new, 103 lines): `LETTERS`, `SCALE`, `RADIUS`, `OCCLUSION_M`, `WHICH`, `VOCAB`, `YESNO`, `stable_seed`, `shuffled_letters`, `to_pixel`, `visible`, `draw_markers(rgb, marks, font=None)`, `ask`, `parse_letter`, `parse_yesno`, `ask_vocab`, `ask_yesno`.
- `pilot/cap_pilot/agent/priors.py` (new, 73 lines): `PRIOR_QUESTION`, `SHAPE_QUESTION`, `SHAPE_CLASS_TO_BIN`, `ask_text`, `parse_pairs`, `parse_shapes`, `LanguagePriors` with `pairs`, `shape_classes`, `shape_bin` (plus the private `_match` and `_entry`).
- `pilot/scripts/measure_marked_verify.py` (modified, 192 -> 136 lines): the eleven local definitions (`SCALE`, `RADIUS`, `OCCLUSION_M`, `WHICH`, `VOCAB`, `YESNO`, `ask`, `parse_letter`, `parse_yesno`, `to_pixel`, `draw_markers`) deleted and one import line added after the other `cap_pilot` imports. `LETTERS`, `TRUTH_TOL_M`, `DOUBT_KINDS`, `verdict`, `select_rows` and `main` are untouched.

Files changed (compared with snapshot `task-3-fix1`; `find -newer` over the whole repository, caches and `.superpowers` excluded, lists the same four and nothing else):
```
new       pilot/cap_pilot/agent/marked.py
new       pilot/cap_pilot/agent/priors.py
new       pilot/tests/test_agent_marked.py
modified  pilot/scripts/measure_marked_verify.py
```
No pinned module, doc, other script or test was touched. I did not call the live servers; the tests use fake responses.

## 2. TDD evidence

RED (Step 2, before `marked.py` and `priors.py` existed):
```
$ pilot/run.sh pytest tests/test_agent_marked.py -q

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_agent_marked.py __________________
ImportError while importing test module '/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/tests/test_agent_marked.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
../../../../.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/lib/python3.12/importlib/__init__.py:90: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_agent_marked.py:4: in <module>
    from cap_pilot.agent import marked, priors
E   ImportError: cannot import name 'marked' from 'cap_pilot.agent' (/data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot/cap_pilot/agent/__init__.py)
=========================== short test summary info ============================
ERROR tests/test_agent_marked.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.30s
pytest exit code: 2
```
It is a collection error, as the brief expects. The message is `ImportError: cannot import name 'marked' from 'cap_pilot.agent'` rather than the brief's `ModuleNotFoundError` (this is the form Python raises for `from package import missing_submodule`; `ModuleNotFoundError` is its subclass but is not what is raised here).

GREEN (Step 6, after all four edits; the `-v` run is added to name the seven tests):
```
$ pilot/run.sh pytest tests/test_agent_marked.py -q
.......                                                                  [100%]
7 passed in 0.30s
pytest exit code: 0

$ pilot/run.sh pytest tests/test_agent_marked.py -v
============================= test session starts ==============================
platform linux -- Python 3.12.13, pytest-9.1.1, pluggy-1.6.0 -- /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/bin/python
cachedir: .pytest_cache
rootdir: /data/home/yanzezhang/Documents/RoboticAgent/Friday/pilot
configfile: pytest.ini
collecting ... collected 7 items

tests/test_agent_marked.py::test_stable_seed_matches_primitive_formula PASSED [ 14%]
tests/test_agent_marked.py::test_to_pixel_outside_and_behind PASSED      [ 28%]
tests/test_agent_marked.py::test_draw_markers_puts_a_white_disc PASSED   [ 42%]
tests/test_agent_marked.py::test_parsers PASSED                          [ 57%]
tests/test_agent_marked.py::test_ask_vocab_and_yesno_use_the_verbatim_forms PASSED [ 71%]
tests/test_agent_marked.py::test_parse_pairs_and_shapes PASSED           [ 85%]
tests/test_agent_marked.py::test_language_priors_cache PASSED            [100%]

============================== 7 passed in 0.27s ===============================
pytest exit code: 0
```

Fast suite (run once, after the brief's tests were green), command `pilot/run.sh pytest tests -q`:
```
........................................................................ [ 23%]
...ssss..........................s....................................ss [ 46%]
ssssssssssssssss...............................sss...................... [ 70%]
.............................................sss....ss......s.ssssssssss [ 93%]
ssss..sssss.........                                                     [100%]
=============================== warnings summary ===============================
[... warnings summary: 5 entries, described below ...]
257 passed, 51 skipped, 5 warnings in 42.01s

real	0m43.573s
user	0m58.485s
sys	0m3.031s
pytest exit code: 0
```
The five warnings are the pre-existing DeprecationWarnings, three from `robosuite/__init__.py` lines 7, 8, 9 (`warn` -> `warning`), one from `pyroki_snippets/_solve_ik_vel_cost.py:22` (`Cost.create_factory`) and one from `typing_extensions.py:3004`. None names a new file. The new test file run alone prints no warning.

## 3. The two spike-script checks (plus the brief's own Step 5 check)

Brief's Step 5 command, then the parse check from my instructions:
```
$ pilot/run.sh python -c "import ast,sys; ast.parse(open('scripts/measure_marked_verify.py').read()); print('ok')"
ok
exit: 0

$ pilot/run.sh python -c "import ast,sys; ast.parse(open('scripts/measure_marked_verify.py').read()); print('parses')"
parses
exit: 0
```
Import and `--help` check (all module-level imports of the script ran, including the new one; `main()` then exits at argparse's `--help`, before it reads any file, starts the simulator or contacts Molmo):
```
$ pilot/run.sh python -c "import runpy, sys; sys.argv=['x','--help']; runpy.run_path('scripts/measure_marked_verify.py', run_name='__main__')"
[robosuite WARNING] No private macro file found! (__init__.py:7)
[robosuite WARNING] It is recommended to use a private macro file (__init__.py:8)
[robosuite WARNING] To setup, run: python /data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/third_party/libero_dependencies/robosuite/robosuite/scripts/setup_macros.py (__init__.py:9)
Gym has been unmaintained since 2022 and does not support NumPy 2.0 amongst other critical functionality.
Please upgrade to Gymnasium, the maintained drop-in replacement of Gym, or contact the authors of your software and request that they upgrade.
See the migration guide at https://gymnasium.farama.org/introduction/migration_guide/ for additional information.
[info] Applying task order index 0 (permutation: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) for benchmark 'libero_10' (10 tasks).
[info] Using default task order for benchmark 'libero_90' (90 tasks).
[info] Applying task order index 0 (permutation: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) for benchmark 'libero_object' (10 tasks).
[info] Applying task order index 0 (permutation: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) for benchmark 'libero_spatial' (10 tasks).
[info] Applying task order index 0 (permutation: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) for benchmark 'libero_goal' (10 tasks).
/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/cap/integrations/motion/pyroki_snippets/_solve_ik_vel_cost.py:22: DeprecationWarning: Use Cost.factory instead of Cost.create_factory
  @Cost.create_factory
/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/aspire/sim/.venv-libero/lib/python3.12/site-packages/typing_extensions.py:3004: DeprecationWarning: Cost.create_factory is deprecated, use Cost.factory instead
  return arg(*args, **kwargs)
usage: measure_marked_verify.py [-h] [--scene {scene1,scene2}] --out OUT
                                [--own-sample OWN_SAMPLE] [--limit LIMIT]
                                [--save-frames SAVE_FRAMES]
                                [--molmo-url MOLMO_URL] [--seed SEED]

options:
  -h, --help            show this help message and exit
  --scene {scene1,scene2}
  --out OUT
  --own-sample OWN_SAMPLE
  --limit LIMIT
  --save-frames SAVE_FRAMES
  --molmo-url MOLMO_URL
  --seed SEED
exit: 0
```

## 4. Self-review

Every item was checked by running something; the helper scripts and the captured outputs are in the session scratchpad, not in the repository: `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/t4_*.py` and `task4_*.txt`.

1. Produces block. Every name in the brief's two Produces lists exists, with the specified signatures and values (printed with `inspect`): `LETTERS = "ABCD"`, `SCALE = 2`, `RADIUS = 15`, `OCCLUSION_M = 0.03`, `VOCAB`, `YESNO`, `WHICH`, and the ten functions of `marked.py`; `PRIOR_QUESTION`, `SHAPE_QUESTION`, `SHAPE_CLASS_TO_BIN` (equal to the brief's mapping), `ask_text`, `parse_pairs`, `parse_shapes`, `LanguagePriors(url, cache_path)` with `pairs`, `shape_classes`, `shape_bin`. The call sites planned for Task 8 (plan lines 2292-2603) and Task 10 (3633-3724) match these signatures.
2. Spike script change is only the import replacement. `diff` against a copy taken before the edit: 1 line added (the import, byte-identical to the brief), 57 lines removed (3 constants + 5 lines of question strings + 49 lines holding the five functions and their blank lines). The bytecode of the edited script references 59 distinct global names and all resolve (checked with `dis` over every nested code object, `main` included, without running `main`); the eleven imported names are the same objects as in `cap_pilot.agent.marked`.
3. The moved helpers behave as the originals (against the pre-edit copy of the script). The six constants are equal in value and type. `ask`, `parse_letter`, `parse_yesno` and `to_pixel` have identical ASTs (annotations, docstrings and the `text_out` -> `out` rename ignored). `draw_markers` differs by exactly `font=None` and the line `font = font or _font()`. Behaviour: `to_pixel` identical on 300 random frames and points (20 inside the image, 280 outside or behind the camera); `parse_letter` identical on 18 texts x 4 letter sets and `parse_yesno` on 18 texts; `draw_markers` identical on 40 random images and mark sets with an explicit font and with the module's default font; `ask` identical (result, URL, timeout, payload) on five response paths: 200 with text, 200 with empty choices, 200 with null content, 500, connection error (`PerceptionUnavailable` with the same message).
4. `priors.py` against `scripts/analyze_identity_cues.py`. `PRIOR_QUESTION` is equal; `ask_text` has an identical AST; `parse_pairs` differs only in that the inline `match` closure became the module-level `_match`, and its output was identical on 10 texts. Replaying the spike's cached Molmo outputs (`outputs/pilot/identity_cues_prior.json`, n = 2: scene 1 and scene 2) through `priors.parse_pairs` reproduced the recorded pairs (1 pair and 3 pairs).
5. Truth rule. The keys returned by `visible`, `ask_vocab`, `ask_yesno`, and the keys the priors cache file holds (top-level keys are the `|`-joined vocabulary; entry keys `vocab, pairs_raw, pairs, shapes_raw, shapes, asked, model`) all pass `cap_pilot.amodal._guard_names` (tokens `true`, `truth`, `err`). Neither module reads a true pose, identity or success flag.
6. Import-light. In a fresh interpreter, importing both modules loads these `cap_pilot` submodules only: `agent`, `agent.marked`, `agent.priors`, `geometry2d`, `grounding`, `layouts`, `perception`, `scenecfg`. None of mujoco, robosuite, libero, jax, torch, pyroki, `scene`, `primitive`, `kinematics`, `bootstrap`, `harness` is loaded, so `stable_seed` is duplicated for the stated reason.
7. Consistency with Task 1. The shape bins `SHAPE_CLASS_TO_BIN` emits (`flat`, `medium`, `tall`) are the bins `belief.shape_bin` returns.
8. No extra files: see Section 1. Tests write only under `tmp_path`.

## 5. Concerns (all low; none changes a result of this task)

1. Six imports of the spike script are now unused: `re`, `base64`, `io`, `requests`, `ImageDraw`, and `project` (inside the `from cap_pilot.perception import capture, project, PerceptionUnavailable` line). I left them because the brief and my instructions allow only the import line and the deletion of the local copies. They have no behaviour effect; a cleanup is the controller's call.
2. File handles. `priors.py` line 53 (`json.load(open(...))`) and line 63 (`json.dump(..., open(..., "w"))`), and the brief's own test line 93, rely on reference counting to close the file. Under `python -X dev` that gives 3 ResourceWarnings in this test file; the normal run gives none. It is the same pattern as the deferred Task 3 minor (persist.py). Kept verbatim.
3. Inherited matcher edge. `_match("")` returns the shortest vocabulary name, because `"" in v` is true for every name. A line with an empty name field, for example a markdown-table row with a leading pipe, gives a wrong pair: with the scene-2 vocabulary the line `| ketchup | tomato sauce | condiments |` parses to `[('ketchup', 'milk')]`. The same logic is in the spike's `parse_pairs`; neither of the two real Molmo outputs (n = 2) has such a line. `parse_shapes` shares `_match`. Not changed, since the brief is verbatim.
4. `shuffled_letters(n, ...)` returns `min(n, 4)` letters because `LETTERS = "ABCD"` (`shuffled_letters(5, "t")` returned 4 letters). Task 8's planned `_marks_for` does `dict(zip(letters, cands))`, so a fifth live candidate would be left without a letter (the `zip` truncates silently). The spike had at most four candidates by construction (two cameras x chosen and text-top). Whether the agent's `cands_for_marking()` can exceed four after ObserveView belongs to the Task 8 review.
5. `priors.ask_text` raises the `requests` exception when the server is unreachable, whereas `marked.ask` raises `PerceptionUnavailable`. This is how the spike's `ask_text` behaves; the planned driver checks `molmo.alive()` first (plan lines 3664, then 3681).
