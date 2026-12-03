"""What an adapted copy took over from the part's own code, as its session says it and the Curator reads it (framework 0.40.0).

The user's instruction of 2026-12-03 04:20 CST (PROJECT.md D95, item 2): "Make the smallest change needed in the
existing Actor adaptation and Curator return. When an Actor connects a shared component in a task copy, have it
identify which local responsibility the component takes over. Before freezing the copy, the Actor should remove local
code it can establish is redundant, retain fallbacks that serve a distinct condition, and explain that condition. If
it cannot establish whether a function is still needed, it can keep it and record the uncertainty." And: "The Curator
should use the adaptation record and matched runs to explain what the shared implementation took over, what remains
local, and which paths actually ran." The programs of the study are checked on the host; here are the rules, on
made-up parts, packages and records.
"""

from __future__ import annotations

import json

import pytest

from friday_agent import adapter_record, learning_cycle, skill_package, transfer_round
from test_cycle_harness_2 import curator
from test_function_entries import origin, planner, steps, with_module

# The part of a made-up task: its skill pinches with code of its own, checks the pinch itself and has a second way to hold.
PART = '''def own_pinch(side):
    return turn(1, 0.05)


def own_check(moved):
    return "held" if moved["status"] == "done" else "unknown"


def own_second_way(side):
    return turn(2, 0.02)


def place_execute(facts, binding):
    moved = own_pinch(0)
    if own_check(moved) != "held":
        own_second_way(0)
    return {"status": "done"}
'''
# A copy that calls the package's function for the pinch and its check, removed the two functions that did that work,
# and keeps the second way for the state the package's function does not decide.
COPY = '''def own_second_way(side):
    return turn(2, 0.02)


def place_execute(facts, binding):
    state, told = grip_pinch(0)
    if state == "unknown":
        own_second_way(0)
    return {"status": "done"}
'''
MODEL = {"observe": "observe", "skills": [{"name": "place", "execute": "place_execute"}]}
SAID = {
    "takes_over": [{"component": "grip_pinch", "responsibility": "The pinch and the check that it holds, which `own_pinch` and `own_check` did.", "local_functions": ["own_pinch", "own_check", "own_second_way"]}],
    "local_code": [
        {"function": "own_pinch", "status": "removed", "why": "`place_execute` was its only caller and now calls `grip_pinch`."},
        {"function": "own_check", "status": "removed", "why": "`grip_pinch` returns the state it computed."},
        {"function": "own_second_way", "status": "kept_as_fallback", "why": "`grip_pinch` does not decide when it returns `unknown`.", "condition": "`grip_pinch` returns `unknown`."},
    ],
}


def part(tmp_path, name: str, program: str, model: dict | None = None):
    directory = tmp_path / name
    directory.mkdir()
    (directory / "program.py").write_text(program)
    (directory / "skill_model.json").write_text(json.dumps(model if model is not None else MODEL))
    return directory


def refusals(tmp_path, said, *, copy: str = COPY, name: str = "copy"):
    original = tmp_path / "part" if (tmp_path / "part").is_dir() else part(tmp_path, "part", PART)
    candidate = tmp_path / "c" if (tmp_path / "c").is_dir() else with_module(tmp_path, "c")
    return adapter_record.consolidation_refusals(said, original_dir=original, adapted_dir=part(tmp_path, name, copy), candidate_dir=candidate, entries=("grip_pinch",))


def changed(**of_functions):
    """`SAID` with the entries of `local_code` for the named functions replaced (None leaves one out)."""
    local = [({**item, **of_functions[item["function"]]} if of_functions.get(item["function"]) else item) for item in SAID["local_code"] if of_functions.get(item["function"], {}) is not None]
    return {**SAID, "local_code": local}


# ---------------------------------------------------------------------------------- what the copy's session says, against the files
def test_a_copy_that_removed_what_the_component_took_over_and_kept_a_fallback_with_its_condition_is_taken(tmp_path):
    assert refusals(tmp_path, SAID) == []
    # a function whose need the session could not establish may be kept, with what it could not establish
    kept = COPY.replace("def own_second_way", 'def own_check(moved):\n    return "held" if moved["status"] == "done" else "unknown"\n\n\ndef own_second_way')
    assert refusals(tmp_path, changed(own_check={"status": "kept_uncertain", "why": "No record shows a start at which the state comes back otherwise."}), copy=kept, name="kept") == []


def test_what_is_told_as_removed_is_gone_from_the_copy_and_unnamed(tmp_path):
    still = COPY.replace("def own_second_way", "def own_pinch(side):\n    return turn(1, 0.05)\n\n\ndef own_second_way")
    assert refusals(tmp_path, SAID, copy=still, name="still") == ["`local_code` says `own_pinch` was removed, and your `program.py` still defines it"]
    named = COPY.replace("    if state == \"unknown\":", "    if state == \"unknown\" and own_check({\"status\": \"done\"}):")
    assert refusals(tmp_path, SAID, copy=named, name="named") == ["`local_code` says `own_check` was removed, and your copy still names it"]
    assert refusals(tmp_path, changed(own_check={"function": "own_other"}), name="other") == [
        "`local_code` says `own_other` was removed, and the part in `previous/program.py` defines no function of that name",
        "`takes_over` names the function `own_check` of the part, and `local_code` does not say what became of it",
        "your copy no longer defines `own_check` of the part, and `local_code` does not say so",
    ]


def test_a_function_the_copy_dropped_is_told_whether_or_not_a_component_took_its_work_over(tmp_path):
    unsaid = {"takes_over": [{**SAID["takes_over"][0], "local_functions": ["own_pinch", "own_second_way"]}], "local_code": [item for item in SAID["local_code"] if item["function"] != "own_check"]}
    assert refusals(tmp_path, unsaid) == ["your copy no longer defines `own_check` of the part, and `local_code` does not say so"]


def test_a_fallback_names_its_condition_and_is_still_reachable(tmp_path):
    assert refusals(tmp_path, changed(own_second_way={"condition": " "})) == ["`local_code` says `own_second_way` is kept as a fallback: `condition` says which condition it serves that the component does not"]
    unreached = COPY.replace('    if state == "unknown":\n        own_second_way(0)\n', "")
    assert refusals(tmp_path, SAID, copy=unreached, name="unreached") == ["`local_code` says `own_second_way` is kept as a fallback, and nothing of your copy names it any more: nothing can reach it"]
    # the declaration names functions too: a function the declaration names is reachable
    declared = part(tmp_path, "declared", unreached, {**MODEL, "skills": [*MODEL["skills"], {"name": "second", "execute": "own_second_way"}]})
    assert adapter_record.consolidation_refusals(SAID, original_dir=tmp_path / "part", adapted_dir=declared, candidate_dir=tmp_path / "c") == []
    gone = COPY.replace("def own_second_way(side):\n    return turn(2, 0.02)\n\n\n", "").replace('    if state == "unknown":\n        own_second_way(0)\n', "")
    assert refusals(tmp_path, SAID, copy=gone, name="gone") == [
        "`local_code` says `own_second_way` is kept, and your `program.py` defines no function of that name",
    ]


def test_a_component_the_copy_connects_is_said_and_one_it_does_not_connect_is_not(tmp_path):
    assert refusals(tmp_path, {"takes_over": [], "local_code": SAID["local_code"]}) == ["your copy connects `grip_pinch` of the candidate, which the part did not, and `takes_over` does not say what it takes over"]
    # only what the candidate's hand-over adds or changes has to be told: a helper of the package the copy calls for the first time need not be
    assert adapter_record.consolidation_refusals({"takes_over": [], "local_code": SAID["local_code"]}, original_dir=tmp_path / "part", adapted_dir=tmp_path / "copy", candidate_dir=tmp_path / "c") == []
    other = {**SAID, "takes_over": [*SAID["takes_over"], {"component": "grip_look", "responsibility": "The look.", "local_functions": []}, {"component": "wrist_turn", "responsibility": "A turn.", "local_functions": ["own_fold"]}]}
    assert refusals(tmp_path, other, name="other") == [
        "`takes_over` names `grip_look`, and your copy neither calls it nor registers it",
        "`takes_over` names `wrist_turn`, which is neither an entry of the package's catalog nor a function of the package",
        "`takes_over` of `wrist_turn` names `own_fold`, which is no function of the part in `previous/program.py`",
    ]
    # a copy that connects nothing new and drops nothing says so with two empty lists
    assert adapter_record.consolidation_refusals({"takes_over": [], "local_code": []}, original_dir=tmp_path / "part", adapted_dir=part(tmp_path, "same", PART), candidate_dir=tmp_path / "c") == []


def test_a_file_that_is_no_such_object_is_refused_with_the_form(tmp_path):
    assert refusals(tmp_path, ["takes_over"]) == ["`adaptation.json` is one object with the two lists `takes_over` and `local_code`"]
    assert refusals(tmp_path, {"takes_over": [{"component": "grip_pinch"}], "local_code": [{"function": "own_pinch", "status": "obsolete", "why": "x"}]}, name="forms") == [
        '`takes_over` 1: each is `{"component": name, "responsibility": text, "local_functions": [names]}`',
        "your copy connects `grip_pinch` of the candidate, which the part did not, and `takes_over` does not say what it takes over",
        "`local_code` 1: each is `{\"function\": name, \"status\": one of ['removed', 'kept_as_fallback', 'kept_uncertain'], \"why\": text}`, with `condition` for a fallback",
        "your copy no longer defines `own_check` of the part, and `local_code` does not say so",
        "your copy no longer defines `own_pinch` of the part, and `local_code` does not say so",
    ]


# ---------------------------------------------------------------------------------- which of it a run shows
def test_what_ran_is_the_tool_calls_with_a_named_function_on_the_call_stack(tmp_path):
    source = skill_package.assemble(with_module(tmp_path, "c"), COPY)
    line = {name: next(number for number, text in enumerate(source.splitlines(), start=1) if text.startswith(f"def {name}(")) for name in ("joints", "turn", "grip_look", "grip_pinch", "place_execute", "own_second_way")}
    rows = [
        planner({"kind": "step_start", "skill": "place", "index": 0}),
        origin(1, "get_robot_state", 0, ("place_execute", line["place_execute"] + 1), ("grip_pinch", line["grip_pinch"] + 1), ("grip_look", line["grip_look"] + 1), ("joints", line["joints"] + 1)),
        origin(2, "move_to_joints", 0, ("place_execute", line["place_execute"] + 1), ("grip_pinch", line["grip_pinch"] + 2), ("turn", line["turn"] + 3)),
        *steps(2, 9),
        planner({"kind": "step", "skill": "place", "execution": {"status": "done"}, "judgement": "as_predicted"}),
    ]
    names = adapter_record.consolidation_names(SAID)
    assert names == ["grip_pinch", "own_second_way"]          # the component, and the local code that was kept; what was removed cannot run

    told = adapter_record.ran(rows, source, [*names, "raise_arm"])

    assert told["calls_with_an_origin"] == 2 and told["entries_only"] == ["raise_arm"]      # an entry of the catalog is no function: no call stack tells of it
    assert told["functions"] == {"grip_pinch": {"tool_calls": 2, "control_steps": 9}, "own_second_way": {"tool_calls": 0, "control_steps": 0}}
    assert adapter_record.ran([], source, names)["calls_with_an_origin"] == 0                  # a record without call stacks shows nothing


def test_the_curator_is_given_what_the_copys_session_said_and_which_of_it_ran(tmp_path):
    record = adapter_record.record(original_dir=part(tmp_path, "part", PART), adapted_dir=part(tmp_path, "copy", COPY), candidate_dir=with_module(tmp_path, "c"))
    ran = [{"run": "r1", "calls_with_an_origin": 40, "entries_only": [], "functions": {"grip_pinch": {"tool_calls": 2, "control_steps": 9}, "own_second_way": {"tool_calls": 0, "control_steps": 0}}}]

    text = adapter_record.text({"place": {"session": "0002", "original": "0001", "record": record, "consolidation": SAID, "ran": ran}})

    assert "- `grip_pinch` takes over: The pinch and the check that it holds" in text and "Functions of the part that did it: `own_pinch`, `own_check`, `own_second_way`." in text
    assert "- `own_pinch`: removed. `place_execute` was its only caller" in text
    assert "- `own_second_way`: kept as a fallback. `grip_pinch` does not decide when it returns `unknown`. Condition it serves: `grip_pinch` returns `unknown`." in text
    assert "- Run `r1`, on the call stack of a tool call: `grip_pinch` 2 tool call(s), 9 control step(s). No tool call was made under: `own_second_way`." in text
    assert adapter_record.RAN_LIMIT in text and "decided nothing of what is redundant" in text
    # the host's own record of the copy is what it was, and a copy adapted under an earlier harness is told as before
    before = adapter_record.text({"place": {"session": "0002", "original": "0001", "record": record}})
    assert "adaptation.json" not in before and before.splitlines()[:8] == text.splitlines()[:8]
    assert record["program"]["removed"] == ["own_check", "own_pinch"] and record["the_candidate"]["functions_of_the_candidate_the_part_calls"] == ["grip_pinch", "turn"]


# ---------------------------------------------------------------------------------- what the two roles are told
def test_an_adaptation_of_version_7_is_asked_what_its_copy_took_over_and_every_earlier_version_is_what_it_was():
    seventh, sixth = transfer_round.actor_harness(7), transfer_round.actor_harness(6)
    assert seventh["adaptation_record"] == {"file": "adaptation.json", "statuses": ["removed", "kept_as_fallback", "kept_uncertain"]} and "adaptation_record" not in sixth
    assert seventh["adaptation_text_sha256"] != sixth["adaptation_text_sha256"] and seventh["new_task_text_sha256"] != sixth["new_task_text_sha256"]
    values = {"language": "<instruction>", "limits": {"step_budget": 0, "settle_steps": 0, "wall_clock_s": 0.0}, "runs": 0, "allowance_tokens": 0, "repair_sessions": 0, "looks": {"<look>": ("<file>",)},
              "earlier_runs": ("<run>",), "development": True, "principles": 2, "fifth": True}
    asked = transfer_round.second_text(adaptation="<asked>", seventh=True, **values)
    before = transfer_round.second_text(adaptation="<asked>", **values)
    assert before in asked.replace(asked[asked.index("\n\nWhere your copy connects a component"):asked.index("maintains the library.") + len("maintains the library.")], "")
    for sentence in ("Keep what serves a condition the component does not cover, and say which condition", "keep it and say what you could not establish", "`/work/out/adaptation.json`",
                     "the host does not look for code\nyou could have removed"):
        assert sentence in asked and sentence not in before
    # a revision that is no adaptation is asked nothing of it
    assert "adaptation.json" not in transfer_round.second_text(seventh=True, **values)


def test_a_preparation_of_version_7_is_told_in_one_sentence_that_a_library_may_hold_functions_and_names_none():
    common = "<common>\n"
    seventh = transfer_round.friday_text(common=common, package_files=("<file>",), examples={}, notes=(), perception="<perception>", harness=7)
    sixth = transfer_round.friday_text(common=common, package_files=("<file>",), examples={}, notes=(), perception="<perception>", harness=6)
    added = "\n    " + transfer_round.FUNCTIONS_SENTENCE.format(common="common.py")
    assert seventh.replace(added, "") == sixth and seventh.count(added) == 1
    assert "may also define functions that are no entry of the catalog" in added and "Whether\n    your part calls one is yours to decide." in added
    assert transfer_round.PRINCIPLES_OF_HARNESS[7] == transfer_round.PRINCIPLES_OF_HARNESS[6]


def test_a_return_is_asked_what_the_candidate_took_over_only_when_a_copy_that_came_back_says_so():
    plain = curator(trigger="verification_results", returned=("k1",), second=True)
    asked = curator(trigger="verification_results", returned=("k1",), second=True, consolidation=("place",))
    assert "`consolidation`" not in plain and asked.count("`consolidation`") == 2
    assert "what became of the code that did it (removed, kept as a fallback with" in asked and "for each task whose copy says what it took over (`place`)" in asked
    with pytest.raises(ValueError, match="belong to a session that is returned results"):
        curator(trigger="local_revision_may_transfer", consolidation=("place",))


def test_the_returns_reading_names_each_task_and_runs_of_its_copy():
    said = {"task": "place", "took_over": "The pinch and its check.", "remains_local": "The second way, for `unknown`.", "ran": "The pinch ran in r1; the second way did not.", "records": ["r1"]}
    asked = {"place": ["r1", "r2"]}
    assert learning_cycle.consolidation_refusals({"consolidation": [said]}, asked) == []
    assert learning_cycle.consolidation_refusals({}, None) == [] and learning_cycle.consolidation_refusals({}, {}) == []       # nothing is asked of a return without such a copy
    assert learning_cycle.consolidation_refusals({}, asked) == ["`consolidation` is a list with one mapping for each task whose copy says what it took over: ['place']"]
    assert learning_cycle.consolidation_refusals({"consolidation": [{**said, "task": "fold"}]}, asked) == [
        "`consolidation` names the task `fold`: no copy of it says what it took over",
        "`consolidation` says nothing of the task `place`, whose copy says what it took over (`verification/adapters.md`)",
    ]
    assert learning_cycle.consolidation_refusals({"consolidation": [{**said, "ran": "", "records": ["r3"]}]}, asked) == [
        "`consolidation` of `place`: `ran` is a text that says something",
        "`consolidation` of `place`: `records` names `r3`, which is no run of the copy that came back",
    ]
    assert learning_cycle.consolidation_refusals({"consolidation": [{**said, "records": []}]}, asked) == ["`consolidation` of `place`: `records` names the runs of the copy your reading rests on: ['r1', 'r2']"]
