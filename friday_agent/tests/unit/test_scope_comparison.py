"""The Proposer's comparison of the library's documented scope with what a task registered and what the planner
selected (framework 0.32.0; the user's decision of 2026-11-26, PROJECT.md D73)."""

from __future__ import annotations

from pathlib import Path

from test_learning_cycle import LANGUAGE, OPERATIONS, REQUIREMENTS, digests, proposer  # noqa: F401  (digests is a fixture)

from friday_agent import learning_cycle

WORDS = "If public evidence suggests an overlooked capability could affect quality or cost, it may propose a bounded trial. Skipping a skill can be the right decision, so non-use alone is insufficient."
TRACES = {
    "b1": {"task": LANGUAGE, "skills": {"raise_arm": {"available": True, "registered": True, "selected": 0, "executed": 0, "verified": 0, "control_steps": 0},
                                         "lower_arm": {"available": True, "registered": False, "selected": 0, "executed": 0, "verified": 0, "control_steps": 0},
                                         "own_skill": {"available": False, "registered": False, "selected": 2, "executed": 2, "verified": 1, "control_steps": 310}},
           "library_functions": {"hidden_helper": 12}},
}
FIELDS = dict(language=LANGUAGE, requirements=REQUIREMENTS, operations=OPERATIONS, records=("b1",), covered={"b1": "a start"}, trigger="untested_assumption", trials_left=2, allowance_tokens=400_000)


def test_the_proposer_is_told_the_comparison_it_may_make_in_the_users_words():
    assert learning_cycle.SCOPE_WORDS == WORDS
    plain, told = learning_cycle.proposer_text(**FIELDS), learning_cycle.proposer_text(**FIELDS, scope=True)
    assert WORDS not in plain and "use.md" not in plain
    quoted = "\n".join(f"> {line}" for line in learning_cycle.SCOPE_QUOTED)
    assert " ".join(learning_cycle.SCOPE_QUOTED) == WORDS and told.count(quoted) == 1
    assert "## The library and what this task takes from it" in told and "- `use.md`: " in told
    # nothing else of the text differs
    section = told[told.index("## The library and what this task takes from it") : told.index("## The budget")]
    given = next(line for line in told.splitlines(keepends=True) if line.startswith("- `use.md`: "))
    rest = told[told.index(given) + len(given) :]
    continuation = rest[: rest.index("\n") + 1] if rest.startswith("  ") else ""
    assert told.replace(section, "").replace(given + continuation, "") == plain


def test_the_table_of_use_is_made_of_the_traces_and_names_no_function_of_the_library():
    text = learning_cycle.use_text(TRACES)
    assert "| `raise_arm` | yes | yes | 0 | 0 | 0 | 0 |" in text
    assert "| `lower_arm` | yes | no | 0 | 0 | 0 | 0 |" in text
    assert "| `own_skill` | no | no | 2 | 2 | 1 | 310 |" in text
    assert "hidden_helper" not in text and "Made from the public records only" in text


def test_the_workspace_holds_the_table_when_the_traces_are_given(tmp_path, digests):  # noqa: F811
    told = proposer(tmp_path / "a", traces=TRACES)
    workspace = Path(told["workspace"])
    assert (workspace / "use.md").read_text() == learning_cycle.use_text(TRACES)
    assert WORDS.split(". ")[0] in (workspace / "task.md").read_text().replace("\n> ", " ")
    assert told["scope_comparison"] is True
    plain = proposer(tmp_path / "b")
    assert not (Path(plain["workspace"]) / "use.md").exists() and plain["scope_comparison"] is False
