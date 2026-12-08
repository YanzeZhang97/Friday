"""The host's passive record of a program's calls into the functions of its skill library (framework 0.44.0, PROJECT.md D114).

The watch in the worker (:mod:`friday_agent.isolation.watch`), what crosses to the host (:mod:`friday_agent.broker`), the
run entry that keeps the rows, and what the host reads from them (:mod:`friday_agent.shared_calls`); and the reading of
what a program may take from a package that does not rest on finding a call (:func:`friday_agent.library.may_take`).
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pytest

from friday_agent import broker, library, shared_calls, skill_model, skill_package
from friday_agent.broker import ProcessLimits
from friday_agent.isolation import loading, watch
from friday_agent.isolation.planner import Bounds
from friday_agent.recording import DiskPublicRecorder
from friday_agent.run import PLANNER_EVENT, run_episode
from support import Rig

LIBRARY = (
    "LIMIT = 3\n\n\n"
    "def count_down(steps):\n    return max(0, int(steps))\n\n\n"
    "def boom(value):\n    raise ValueError('no')\n\n\n"
    "def never(value):\n    return value\n\n\n"
    "def twice(steps):\n    return count_down(steps) * 2\n"
)


def _package(tmp_path, text: str = LIBRARY):
    package = tmp_path / "package"
    package.mkdir()
    (package / "steady.py").write_text(text)
    (package / "package.json").write_text(json.dumps({"schema": 1, "name": "shared", "files": ["steady.py"]}))
    (package / "README.md").write_text("A stand-in package.\n")
    return package


def _watched(source: str, call: str) -> tuple[list[dict], object, object]:
    """Load ``source`` under the watch as the worker does, call one of its functions, and return the rows, what it returned and what it raised."""
    rows: list[dict] = []
    targets = shared_calls.targets(source)
    seeing = watch.Watch(rows.append, [(item["function"], item["line"]) for item in targets], source_file=loading.SOURCE_FILE)
    assert seeing.start() is True
    returned = raised = None
    try:
        space: dict = {}
        exec(compile(source, loading.SOURCE_FILE, "exec"), space)  # noqa: S102 - a stand-in program of the test
        returned = space[call]()
    except Exception as error:  # noqa: BLE001
        raised = error
    finally:
        seeing.stop()
    return [{"kind": "asked", "functions": targets}, *rows], returned, raised


# ----------------------------------------------------------------------------------- what is watched
def test_the_functions_of_the_package_are_watched_by_their_code_and_a_function_the_program_defines_again_is_not(tmp_path):
    program = "def never(value):\n    return 'the program's own'\n\n\ndef act():\n    return never(1)\n".replace("program's", "program s")
    source = skill_package.assemble(_package(tmp_path), program)
    targets = shared_calls.targets(source)
    assert [(item["function"], item["part"]) for item in targets] == [("count_down", "package/steady.py"), ("boom", "package/steady.py"), ("never", "package/steady.py"), ("twice", "package/steady.py")]
    lines = source.splitlines()
    assert all(lines[item["line"] - 1].startswith(f"def {item['function']}(") for item in targets)
    assert shared_calls.targets(program) == []      # a source that was not assembled from a package holds no function of one
    # The program defines `never` again: its definition is the one that runs, and it is other code than the package's.
    rows, returned, raised = _watched(source, "act")
    assert returned == "the program s own" and raised is None
    told = shared_calls.of_function(rows, "never", file="steady.py", source=source)
    assert told["state"] == "not_executed" and told["why"] == "the host watched its code in the package from before the program was loaded until it ended, and recorded no entry into it"


def test_an_entry_is_recorded_whatever_name_the_call_goes_through_whether_it_returns_or_raises_and_without_a_tool(tmp_path):
    program = ("def act():\n    check = count_down\n    left = check(-7)\n    table = {'again': twice}\n    more = table['again'](2)\n    try:\n        boom(1)\n    except ValueError:\n        pass\n    return left, more\n")
    source = skill_package.assemble(_package(tmp_path), program)
    rows, returned, raised = _watched(source, "act")
    assert returned == (0, 4) and raised is None      # the program runs as it would without the watch
    calls = shared_calls.calls(rows, source)
    assert [(call["function"], call["ended"], call.get("value"), call.get("exception")) for call in calls] == [("count_down", "returned", 0, None), ("twice", "returned", 4, None), ("count_down", "returned", 2, None), ("boom", "raised", None, "ValueError")]
    # Who called: the function of the program, or another function of the package, each with its line and the part of the source it is in.
    assert (calls[0]["caller"]["function"], calls[0]["caller"]["part"]) == ("act", "program.py") and source.splitlines()[calls[0]["caller"]["line"] - 1].strip() == "left = check(-7)"
    assert (calls[2]["caller"]["function"], calls[2]["caller"]["part"]) == ("twice", "package/steady.py") and [frame["function"] for frame in calls[2]["by"]] == ["act", "twice"]
    assert shared_calls.of_function(rows, "count_down", file="steady.py", source=source)["entries"] == 2
    assert shared_calls.of_function(rows, "boom", source=source)["state"] == "observed"      # an entry confirms invocation even if the call raises
    assert shared_calls.of_function(rows, "never", source=source)["state"] == "not_executed"
    assert shared_calls.summary(rows) == {"file": "shared_calls.jsonl", "on": True, "complete": True, "why_not": None, "functions_watched": 4, "entries_by_function": {"boom": 1, "count_down": 2, "twice": 1}, "rows_of_one_function_at_most": 64}
    line = shared_calls.call_line({**calls[0], "calls_served_before": 3, "under": {"skill": "act", "index": 1}})
    # Framework 0.45.0: the line told is the line of the file that holds the caller, which a role can open (0.44.0 told the line of the assembled source).
    assert calls[0]["caller"]["line_in_part"] == 3 and program.splitlines()[2].strip() == "left = check(-7)" and calls[0]["caller"]["line"] > 3
    assert LIBRARY.splitlines()[calls[2]["caller"]["line_in_part"] - 1].strip() == "return count_down(steps) * 2"
    assert line == "`count_down` (package/steady.py) was entered from `act` (program.py, line 3), while the planner executed `act` (step 1), after 3 tool call(s) of the run: returned `0`"


def test_a_record_shows_what_it_holds_and_nothing_more(tmp_path):
    source = skill_package.assemble(_package(tmp_path), "def act():\n    return count_down(2)\n")
    rows, _returned, _raised = _watched(source, "act")
    # No record: a run made before the host kept one. Nothing is shown either way.
    assert shared_calls.of_function(None, "count_down")["state"] == "no_record" and shared_calls.state(None)["record"] is False
    # A record that stops before the program ended holds the entries it holds, and does not show that another function never ran.
    cut = [row for row in rows if row.get("kind") != "end"]
    assert shared_calls.of_function(cut, "count_down")["state"] == "observed" and shared_calls.of_function(cut, "never")["state"] == "no_record"
    assert "stops before the program ended" in shared_calls.of_function(cut, "never")["why"]
    # The watch could not be set: the worker says why, and nothing is shown.
    off = [rows[0], {"kind": "unavailable", "why": "this interpreter has no monitoring interface"}]
    assert shared_calls.of_function(off, "count_down")["state"] == "no_record" and "this interpreter has no monitoring interface" in shared_calls.of_function(off, "count_down")["why"]
    # A function the host did not watch in that run (it is of another file, or no function of the package).
    assert shared_calls.of_function(rows, "count_down", file="other.py")["state"] == "no_record" and shared_calls.of_function(rows, "elsewhere")["state"] == "no_record"
    text = shared_calls.text([{"run": "r-c", "program": "a copy (session 0084)", "library": "p-c1", "rows": rows, "source": source}, {"run": "r-old", "program": "a copy (session 0083)", "library": "p-c1", "rows": None, "source": None}])
    assert "## Run `r-c`" in text and "- The host watched 4 function(s) of the library until the program ended." in text and "- `count_down` (package/steady.py) was entered from `act` (program.py, line" in text
    assert "- No entry was recorded into: `boom`, `never`, `twice`." in text and "returned `2`" in text
    assert "## Run `r-old`" in text and "- This run has no record of this kind: it was made before the host kept one." in text
    assert "What the caller then did with that value is not in\nit" in text and "No run you are given has such a record." in shared_calls.text([])


def test_of_one_function_a_bounded_number_of_entries_is_told_row_by_row_and_the_rest_is_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "MAX_ROWS", 3)
    source = skill_package.assemble(_package(tmp_path), "def act():\n    return sum(count_down(index) for index in range(10))\n")
    rows, returned, _raised = _watched(source, "act")
    assert returned == 45 and sum(1 for row in rows if row.get("kind") == "entered") == 3 and sum(1 for row in rows if row.get("kind") == "returned") == 3
    assert rows[-1] == {"kind": "end", "entries": {f"count_down:{shared_calls.targets(source)[0]['line']}": 10}, "rows_at_most": 3}
    told = shared_calls.of_function(rows, "count_down", source=source)
    assert (told["state"], told["entries"], len(told["calls"])) == ("observed", 10, 3)
    assert "- `count_down` was entered 10 times in all; the first 3 are listed above, and of the others only the count is known." in shared_calls.text([{"run": "r", "program": "p", "library": "l", "rows": rows, "source": source}])


def test_a_returned_value_is_told_only_when_reading_it_runs_no_code_of_the_program():
    class Verdict:
        def __repr__(self) -> str:      # never called by the watch
            raise AssertionError("the watch read an object of the program")

    class Text(str):
        pass

    assert [watch.plain(value) for value in (None, True, 3, 0.5, "a text", [1, "a"], (True, None), {"ok": True, "why": ["a"]})] == [None, True, 3, 0.5, "a text", [1, "a"], [True, None], {"ok": True, "why": ["a"]}]
    assert watch.plain(np.float64(0.25)) == 0.25 and watch.plain(np.bool_(True)) is True and watch.plain(float("nan")) == {"float": "nan"}
    assert watch.plain(np.arange(3)) == {"array": {"shape": [3], "dtype": "int64", "values": [0, 1, 2]}} and watch.plain(np.zeros((40, 3))) == {"array": {"shape": [40, 3], "dtype": "float64"}}
    for value in (Verdict(), Text("a subclass of a text"), "x" * 500, list(range(40)), {1: "a"}, [[[["deep"]]]], np.array(["a"], dtype=object), b"bytes", 10**30):
        with pytest.raises(watch.NotPlain):
            watch.plain(value)
    rows: list[dict] = []
    seeing = watch.Watch(rows.append, [("judge", 1)], source_file=loading.SOURCE_FILE)
    seeing.start()
    space: dict = {"Verdict": Verdict}
    exec(compile("def judge():\n    return Verdict()\n", loading.SOURCE_FILE, "exec"), space)  # noqa: S102
    space["judge"]()
    seeing.stop()
    # The entry is on record, and the value is told as not recorded, with the name of its type.
    assert [row["kind"] for row in rows] == ["watching", "entered", "returned", "end"] and rows[2] == {"kind": "returned", "n": 1, "type": "Verdict", "not_recorded": "a value of a type that is not recorded"}


def test_a_failure_of_the_watch_never_reaches_the_program_and_the_watch_leaves_nothing_behind():
    def broken(row: dict) -> None:
        raise RuntimeError("the channel is gone")

    seeing = watch.Watch(broken, [("f", 1)], source_file=loading.SOURCE_FILE)
    assert seeing.start() is True
    space: dict = {}
    exec(compile("def f(value):\n    return value + 1\n\n\ndef g():\n    return f(1) + f(2)\n", loading.SOURCE_FILE, "exec"), space)  # noqa: S102
    assert space["g"]() == 5      # what cannot be told is not told, and the program is not the one to hear of it
    seeing.stop()
    assert all(sys.monitoring.get_tool(number) != watch.NAME for number in range(6))
    seeing.stop()      # safe to call again
    # The program runs the objects it would run without the watch: nothing is wrapped, replaced or renamed.
    assert space["f"].__code__.co_filename == loading.SOURCE_FILE and space["f"].__name__ == "f" and not hasattr(space["f"], "__wrapped__")


# ----------------------------------------------------------------------------------- what crosses to the host
def test_the_host_takes_a_row_of_the_watch_only_in_the_form_the_watch_gives_it():
    assert broker._shared_row({"kind": "watching", "functions": 2}) == {"kind": "watching", "functions": 2}
    assert broker._shared_row({"kind": "entered", "n": 1, "function": "f", "line": 3, "by": [["act", 9]], "more": "x"}) == {"kind": "entered", "n": 1, "function": "f", "line": 3, "by": [["act", 9]]}
    assert broker._shared_row({"kind": "entered", "n": 1, "function": "f", "line": 3, "by": "not frames"})["by"] == []      # an origin that is not of the worker's form is nothing told
    assert broker._shared_row({"kind": "returned", "n": 1, "type": "bool", "value": True}) == {"kind": "returned", "n": 1, "type": "bool", "value": True}
    assert broker._shared_row({"kind": "returned", "n": 1, "type": "set", "value": {1, 2}}) == {"kind": "returned", "n": 1, "type": "set", "not_recorded": "the value was not of the form the watch tells one in"}
    assert broker._shared_row({"kind": "returned", "n": 1, "type": "str", "value": "x" * 9000})["not_recorded"].startswith("the value was not of the form")
    assert broker._shared_row({"kind": "raised", "n": 2, "exception": "ValueError"}) == {"kind": "raised", "n": 2, "exception": "ValueError"}
    assert broker._shared_row({"kind": "end", "entries": {"f:3": 2}, "rows_at_most": 64}) == {"kind": "end", "entries": {"f:3": 2}, "rows_at_most": 64}
    for row in ({"kind": "other"}, {"kind": "entered", "n": 0, "function": "f", "line": 3}, {"kind": "entered", "n": 1, "function": "f" * 200, "line": 3}, {"kind": "end", "entries": {"f:3": "many"}, "rows_at_most": 64}, {"kind": "raised", "n": 1}):
        assert broker._shared_row(row) is None


# ----------------------------------------------------------------------------------- through the run entry, in the sandboxed worker
CALLING = skill_model.EXAMPLE_PROGRAM.replace(
    'def raise_execute(facts, binding):\n    return turn(0, binding["parameters"]["by"])',
    'def raise_execute(facts, binding):\n    check = count_down\n    left = check(-7)\n    try:\n        boom(left)\n    except ValueError:\n        pass\n    return turn(0, binding["parameters"]["by"])')


def _episode(tmp_path, name: str, source: str, **options):
    (tmp_path / name).mkdir()
    recorder = DiskPublicRecorder(tmp_path / "public" / name)
    rig = Rig(tmp_path / name, recorder=recorder)
    report = run_episode(adapter=rig.adapter, task_ref=rig.task_ref, seed=1, program_source=source, process_limits=ProcessLimits(program_s=60.0, monitor_callback_s=30.0), planner=True, **options)
    recorder.close()
    rows = [json.loads(line) for line in (recorder.directory / "record.jsonl").read_text(encoding="utf-8").splitlines()]
    for row in rows:      # the wall clock of each call of the program's own trace is the one thing two runs of one source differ in
        for call in row.get("calls") or ():
            call.pop("duration_s", None)
    return report, rows, rig


def test_the_record_is_kept_through_the_run_entry_and_the_run_is_the_same_with_and_without_it(tmp_path):
    assert CALLING != skill_model.EXAMPLE_PROGRAM
    composed = skill_model.compose(skill_package.assemble(_package(tmp_path), CALLING), json.dumps(skill_model.example_model()), ordering="guided", bounds=Bounds())
    watched = shared_calls.targets(composed)
    heard: list[dict] = []
    plain_report, plain_rows, plain_rig = _episode(tmp_path, "off", composed)
    report, rows, rig = _episode(tmp_path, "on", composed, shared_functions=[(item["function"], item["line"]) for item in watched], on_shared_call=heard.append)
    assert report.valid and plain_report.valid and plain_report.shared_calls is None
    # The public record is the same row for row: the planner's choices, every tool command and every step the adapter sent.
    assert rows == plain_rows and [row["planner"] for row in rows if row.get("event") == PLANNER_EVENT]
    assert not [row for row in rows if row.get("event") in ("shared", "shared_call", *broker.SHARED_KINDS)]      # nothing of the watch is a row of the public record
    # And so is what the host's own record holds of the episode: the steps it took and its final evaluation.
    assert plain_rig.sink.final == rig.sink.final and len(plain_rig.sink.steps) == len(rig.sink.steps) and plain_rig.sink.faults == rig.sink.faults == []
    assert report.program.ok == plain_report.program.ok and report.sealed == plain_report.sealed
    # The rows the host kept, as they came and as the listener heard them.
    kept = [dict(row) for row in report.shared_calls]
    assert kept == heard and [row["kind"] for row in kept] == ["watching", "entered", "returned", "entered", "raised", "end"]
    entered = kept[1]
    assert (entered["function"], entered["by"][-1][0], entered["under"]) == ("count_down", "raise_execute", {"skill": "raise_arm", "index": 0}) and type(entered["calls_served_before"]) is int
    assert kept[2]["value"] == 0 and kept[4]["exception"] == "ValueError" and kept[5]["entries"] == {f"boom:{watched[1]['line']}": 1, f"count_down:{watched[0]['line']}": 1}
    record = [{"kind": "asked", "functions": watched}, *kept]
    assert [shared_calls.of_function(record, name, file="steady.py", source=composed)["state"] for name in ("count_down", "boom", "never")] == ["observed", "observed", "not_executed"]


def test_a_listener_of_the_record_that_raises_does_not_end_the_episode(tmp_path):
    composed = skill_model.compose(skill_package.assemble(_package(tmp_path), CALLING), json.dumps(skill_model.example_model()), ordering="guided", bounds=Bounds())

    def broken(row: dict) -> None:
        raise RuntimeError("the host's own file could not be written")

    report, _rows, rig = _episode(tmp_path, "broken", composed, shared_functions=[(item["function"], item["line"]) for item in shared_calls.targets(composed)], on_shared_call=broken)
    assert report.valid and len(report.shared_calls) == 6
    assert {row["kind"] for row in rig.sink.faults} == {"shared_call_listener_failed"}


def test_the_writer_keeps_each_row_as_it_comes_and_the_reader_gives_them_back(tmp_path):
    writer = shared_calls.Writer(tmp_path / shared_calls.FILE, [{"function": "f", "line": 2, "part": "package/a.py"}])
    writer({"kind": "watching", "functions": 1})
    assert len((tmp_path / shared_calls.FILE).read_text().splitlines()) == 2      # written through at once: an entry is on file before the function returns
    writer.close()
    rows = shared_calls.read(tmp_path / shared_calls.FILE)
    assert rows[0] == {"kind": "asked", "functions": [{"function": "f", "line": 2, "part": "package/a.py"}], "rows_of_one_function_at_most": watch.MAX_ROWS} and rows[1]["kind"] == "watching"
    assert shared_calls.read(tmp_path / "none.jsonl") is None and oct((tmp_path / shared_calls.FILE).stat().st_mode & 0o777) == "0o600"


# ----------------------------------------------------------------------------------- what a program may take, read without finding a call
def test_what_a_program_may_take_from_a_package_is_read_from_the_names_it_holds_and_not_from_its_calls(tmp_path):
    package = _package(tmp_path)
    functions = {name: library.function_sha256(package, name) for name in ("count_down", "boom", "never", "twice")}
    # A call through another name is no call by the function's name: the reading of calls finds none, and this reading finds the name.
    alias = "def act():\n    check = count_down\n    return check(-7)\n"
    assert library.may_take(package, alias) == {"count_down": functions["count_down"]}
    # A function kept in a table, named by a text, or named by the declaration alone.
    assert set(library.may_take(package, "TABLE = {'a': twice}\n\n\ndef act():\n    return TABLE['a'](1)\n")) == {"twice"}
    assert set(library.may_take(package, "def act(space):\n    return space['boom'](1)\n")) == {"boom"}
    assert set(library.may_take(package, "def act():\n    return 1\n", {"skills": [{"name": "s", "execute": "act", "validate": "never"}]})) == {"never"}
    # A name the package binds to something else than a function is taken the same way.
    assert set(library.may_take(package, "def act():\n    return LIMIT\n")) == {"LIMIT (a name the package binds)"}
    # A source that may reach a name it does not write out takes everything.
    assert set(library.may_take(package, "def act(name):\n    return globals()[name](1)\n")) == {"count_down", "boom", "never", "twice", "LIMIT (a name the package binds)"}
    assert library.may_take(package, "def act():\n    return 1\n") == {}
    # An addition the program does not name leaves what it takes as it was; a change of what it names, or of what that reaches, does not.
    before = library.may_take(package, alias)
    (package / "steady.py").write_text(LIBRARY + "\n\ndef added(value):\n    return value\n")
    assert library.may_take(package, alias) == before
    (package / "steady.py").write_text(LIBRARY.replace("max(0, int(steps))", "max(1, int(steps))"))
    assert library.may_take(package, alias) != before and library.may_take(package, "def act():\n    return twice(1)\n")["twice"] != functions["twice"]
    (package / "steady.py").write_text(LIBRARY.replace("def count_down(steps):\n    return max(0, int(steps))\n\n\n", "").replace("count_down(steps) * 2", "2"))
    assert library.may_take(package, alias) == {}      # the function is withdrawn: what the program took is no longer there
    # A statement that runs when the package is loaded counts whoever names what.
    (package / "steady.py").write_text(LIBRARY + "\nREGISTERED = [count_down]\nREGISTERED.append(never)\n")
    assert "(statements that run when the package is loaded)" in library.may_take(package, "def act():\n    return 1\n")
    assert library.named_in("import math as m\n\n\ndef act(a, flag=True):\n    return m.floor(a.size)\n") >= {"math", "m", "act", "a", "flag", "floor", "size"}


# ----------------------------------------------------------------------------------- framework 0.45.0 (PROJECT.md D115)
def test_an_entry_the_count_at_the_end_establishes_is_observed_when_its_own_row_is_missing(tmp_path):
    source = skill_package.assemble(_package(tmp_path), "def act():\n    check = count_down\n    return check(-7)\n")
    rows, returned, _raised = _watched(source, "act")
    assert returned == 0 and shared_calls.of_function(rows, "count_down", source=source)["state"] == "observed"
    # The row of the entry, and the row of how it ended, did not reach the record; the count the worker told at the end of the run did.
    lost = [row for row in rows if row.get("kind") not in ("entered", "returned")]
    assert lost[-1]["kind"] == "end" and list(lost[-1]["entries"].values()) == [1]
    told = shared_calls.of_function(lost, "count_down", file="steady.py", source=source)
    assert (told["state"], told["entries"], told["calls"], told["rows_missing"]) == ("observed", 1, [], 1)      # 0.44.0 said `not_executed`
    assert "the count the worker told at the end of the run holds 1 entry into its code" in told["why"] and "from where it was called and what it returned are not on record" in told["why"]
    assert shared_calls.summary(lost)["entries_by_function"] == {"count_down": 1}
    text = shared_calls.text([{"run": "r", "program": "p", "library": "l", "rows": lost, "source": source}])
    assert ("- `count_down` was entered 1 time, by the count the worker told when the program had ended. Only that is known of it: no row of an entry reached the record, "
            "so from where it was called and what it returned are not on record.") in text
    assert "- No entry was recorded into: `boom`, `never`, `twice`." in text and "the first 0 are listed" not in text      # the function that ran is not among those that were never entered
    # A function the complete record holds no entry and no count of did not run; without the row that ends the record nothing shows that.
    assert shared_calls.of_function(lost, "never", source=source)["state"] == "not_executed"
    assert shared_calls.of_function([row for row in lost if row.get("kind") != "end"], "count_down", source=source)["state"] == "no_record"


def test_where_only_an_entry_is_known_the_text_says_so_with_the_reason(tmp_path):
    source = skill_package.assemble(_package(tmp_path), "def act():\n    return count_down(4)\n")
    rows, _returned, _raised = _watched(source, "act")
    entered = next(index for index, row in enumerate(rows) if row.get("kind") == "entered")
    # The record stops inside the function: the program was stopped while it ran.
    cut = shared_calls.text([{"run": "r", "program": "p", "library": "l", "rows": rows[: entered + 1], "source": source}])
    assert "the record stops before the program ended, so a function with no entry below may still have run." in cut
    assert "only the entry is on record: the record stops before the program ended, so whether it returned, and what, is not known." in cut
    # The record runs to the end of the program, and the row of how the entry ended is missing.
    no_end_of_it = shared_calls.text([{"run": "r", "program": "p", "library": "l", "rows": [row for row in rows if row.get("kind") != "returned"], "source": source}])
    assert "only the entry is on record: no row of how it ended reached the record, so what it returned is not known." in no_end_of_it
    # A value that is not recorded: the return is on record, its value is not.
    call = {"function": "count_down", "part": "package/steady.py", "caller": None, "calls_served_before": 0, "ended": "returned", "not_recorded": "a value of a type that is not recorded", "type": "set"}
    assert shared_calls.call_line(call).endswith("returned; the value is not on record (a value of a type that is not recorded; its type: `set`)")
    assert shared_calls.call_line({**call, "ended": None}).endswith("only the entry is on record: no return of it is")


def test_an_actor_is_told_the_calls_of_its_runs_under_its_own_names_and_nothing_of_another_run(tmp_path):
    source = skill_package.assemble(_package(tmp_path), "def act():\n    return count_down(4)\n")
    rows, _returned, _raised = _watched(source, "act")
    entered = next(index for index, row in enumerate(rows) if row.get("kind") == "entered")
    runs = [{"run": "d51-0090", "program": "the program in `previous/`, as it was frozen (session 0090), with version L1 of the library, which is what `package/` holds", "rows": rows, "source": source, "valid": True, "library_defines_functions": True},
            {"run": "d54-0090", "program": "the program in `previous/`, as it was frozen (session 0090), with version L1 of the library, which is what `package/` holds", "rows": rows[: entered + 1], "source": source, "valid": True,
             "library_defines_functions": True},
            {"run": "d51-0081", "program": "the program in `previous/`, as it was frozen (session 0081), with version L0 of the library", "rows": [{"kind": "asked", "functions": []}, {"kind": "watching", "functions": 0}, {"kind": "end", "entries": {}, "rows_at_most": 64}],
             "source": "", "valid": True, "library_defines_functions": False},
            {"run": "d52-0081", "program": "the program in `previous/`, as it was frozen (session 0081), with version L0 of the library", "rows": None, "source": None, "valid": False, "library_defines_functions": False}]
    text = shared_calls.actor_text(runs)
    assert text.startswith("# Calls into the functions of the library in the runs you are given, as the host recorded them\n") and "The program that ran took no part in this and was told nothing of" in text
    assert "## Run `d51-0090`\n\n- What ran: the program in `previous/`, as it was frozen (session 0090), with version L1 of the library, which is what `package/` holds.\n- The host watched 4 function(s) of the library until the program ended." in text
    assert "- `count_down` (package/steady.py) was entered from `act` (program.py, line" in text and "returned `4`." in text
    section = text.split("## Run `d54-0090`")[1].split("## Run")[0]
    assert "only the entry is on record: the record stops before the program ended, so whether it returned, and what, is not known." in section
    assert "## Run `d51-0081`" in text and "- The library that ran with it defined no function, so there was nothing to record." in text
    assert "## Run `d52-0081`" in text and "- This run was not valid: nothing of it is read." in text
    assert "candidate in `package/` had not run" not in text and "candidate in `package/` had not run when they were made" in shared_calls.actor_text(runs, adaptation=True)
    assert "You are given no run." in shared_calls.actor_text([])


def test_the_row_of_an_entry_into_a_function_the_host_asked_for_is_taken_whatever_the_length_of_its_name():
    long = "count_down_" + "x" * 90
    row = {"kind": "entered", "n": 1, "function": long, "line": 5, "by": []}
    assert broker._shared_row(row) is None      # a name the host did not ask for, longer than a name it takes
    assert broker._shared_row(row, {(long, 5)}) == {"kind": "entered", "n": 1, "function": long, "line": 5, "by": []}
    assert broker._shared_row({**row, "line": 6}, {(long, 5)}) is None      # the same name at another line is other code
