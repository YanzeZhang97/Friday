"""What an Actor that prepares a task starts from (framework 0.54.0): a draft of its four files, and a starter of the operator's.

The user, 2026-12-11: "Help the Actor reach its first quality-passing program sooner. ... Find where it spent time and
what work recurred across tasks. The UIC note ... proposes an editable four-file scaffold and an optional generic
pick-and-place implementation. Decide what to supply based on what you find. Keep supplied code identifiable and
separate from the learned library, which starts at `L0`. Report time to first accepted submission and time to first
quality-passing program separately. A live run will be needed to establish whether either improves."

What the first GCP campaign showed. In each of its tasks the first hand-over of the Actor was taken by the static
check, and the first episode of that program completed the task with both principles met: no time went to a refused
hand-over or to a revision. The session that prepared a task read what it was given in well under a minute, and
then wrote nothing for most of its length; its first write was a file of a thousand lines and more, and the rest
followed within minutes. The first programs of the tasks define many functions under the same names (how a tool
ended, where the hand is, a checked path, a checked line, taking a thing, setting it down), each written anew, since
a fresh Actor is given nothing of an earlier task but the library.

Two things are supplied, each by a registered term of its own, so that a run can show what either does:

- **A draft to edit** (version 11 of the Actor's harness, ``actor_harness: 11``). The session that prepares a task
  finds the four files of a hand-over in ``/work/out``: the skeleton of the neutral examples it was always given
  for reading, as it is, with nothing of a task in it. Its task says that a file may be written in parts and changed
  again, and that a hand-over whose ``program.py`` is still the draft is not taken (:func:`refusals`): an untouched
  draft is no submission, and is never counted as one. Nothing else of the text changes, and a revision and an
  adaptation are told what version 10 tells them: they always began from the files that ran.
- **A starter of the operator's** (``actor_starter: 1``; with version 11 only). ``starter/`` in the workspace of the
  session that prepares a task: functions for taking one thing from above and setting it down with the checked
  motion and the checked release of ``api.md``, written by the operator for no task, with a README that says what
  they leave to the Actor and that none of them has moved the arm in an episode. It is **no part of the library**:
  it is not in ``package/``, nothing of it runs with a part, it is in no version ``L<n>`` and on no frontier, and
  ``library_scope.md`` says nothing of it. A function of it runs only where a session copied it into its
  ``program.py``. The host records where code came from (:func:`taken`): which functions of a hand-over are the
  starter's as they were given, which bear a name of the starter and differ, and the same for the code a Curator
  hands over for the library, so that what a library holds of the operator's is told apart from what was learned.

The files are in ``materials/starter-<version>`` of the repository and are copied as they are; a changed file is a
new version, and :func:`starter_record` gives the digest a cycle's harness holds.
"""

from __future__ import annotations

import ast
import copy
import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_agent import neutral_materials
from friday_agent.skill_package import _functions, _lines

HARNESS = 11
DRAFT_FILES = ("program.py", "skill_model.json", "monitor.py", "monitor_spec.json")
PROGRAM = "program.py"
TERM = "actor_starter"
STARTER_VERSIONS = (1,)
STARTER_DIR = "starter"
STARTER_FILES = ("README.md", "pick_place.py")
STARTER_CODE = "pick_place.py"

# The sentence of a new task's text that version 11 replaces, and what it says in its place.
WRITE_OLD = "## What you hand over\n\nWrite into `/work/out`:\n"
DRAFT_TOLD = """## What you hand over

`/work/out` holds a draft of the four files named below: `examples/skeleton/` as it is, with nothing of a task in
it. Edit the draft or replace it, in as many steps as you like: a file may be written in parts and changed again,
and what `/work/out` holds when the session ends is what is taken. A hand-over whose `program.py` is still the draft
is not taken. What `/work/out` is to hold:
"""
# For the session that corrects a refused hand-over: its `/work/out` holds that hand-over, not the draft.
DRAFT_TOLD_AFTER_A_REFUSAL = """## What you hand over

The session before this one was given a draft of the four files named below in `/work/out` (`examples/skeleton/` as
it is). A file may be written in parts and changed again, and what `/work/out` holds when the session ends is what
is taken. A hand-over whose `program.py` is still that draft is not taken. What `/work/out` is to hold:
"""
STARTER_BEFORE = "- `observation/`: the one look at the scene (above).\n"
STARTER_TOLD = f"""- `{STARTER_DIR}/`: `{STARTER_CODE}`, functions the operator wrote for taking one thing from above and setting it down,
  and `{STARTER_DIR}/README.md`, which says what they do, what they leave to you and what was checked of them. They
  are no part of the library and stand behind no task, and none of them has moved the arm in an episode. A function
  of them runs only where you copy it into your `program.py`; whether you copy any, change it or write your own is
  yours to decide. They are the same in every preparation.
"""
REFUSAL = ("`program.py` is the draft `/work/out` was given, byte for byte: nothing of this task was written into it, so nothing is taken. "
           "Write the part of this task into it (`examples/README.md` says what the draft leaves to you)")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _shape(node: ast.FunctionDef) -> str:
    """A function as its syntax tree without positions, without its docstring and without its own name."""
    node = copy.deepcopy(node)
    first = node.body[0] if node.body else None
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
        node.body = node.body[1:] or [ast.Pass()]
    node.name = "_"
    return ast.dump(node, include_attributes=False)


# ------------------------------------------------------------------------------------------------ the draft
def draft(neutral: int) -> dict[str, str]:
    """The four files of the draft, by name: the skeleton of the neutral materials of that version, as it is."""
    given = neutral_materials.files(neutral)
    return {name: given[f"skeleton/{name}"] for name in DRAFT_FILES}


def draft_record(neutral: int) -> dict[str, Any]:
    given = draft(neutral)
    return {"from": f"examples/skeleton of the neutral materials, version {neutral}", "files": {name: _sha(text) for name, text in given.items()}, "sha256": neutral_materials.digest(given),
            "not_taken_while": f"`{PROGRAM}` is the draft byte for byte"}


def write_draft(out_dir: Path | str, neutral: int) -> list[str]:
    """Put the draft into the ``out`` directory of a workspace; return the names written."""
    out_dir = Path(out_dir)
    for name, text in draft(neutral).items():
        (out_dir / name).write_text(text, encoding="utf-8")
    return sorted(DRAFT_FILES)


def unchanged(out_dir: Path | str, neutral: int) -> list[str]:
    """The files of a hand-over that are the draft byte for byte."""
    out_dir = Path(out_dir)
    return sorted(name for name, text in draft(neutral).items() if (out_dir / name).is_file() and (out_dir / name).read_bytes() == text.encode("utf-8"))


def refusals(out_dir: Path | str, neutral: int) -> list[str]:
    """Why a hand-over is no submission, as a text about its files; empty when it is one. Nothing is run or parsed."""
    return [REFUSAL] if PROGRAM in unchanged(out_dir, neutral) else []


def text(told: str, *, starter: int | None = None, corrects: bool = False) -> str:
    """What version 11 changes in the task of a session that prepares a task: the draft, and the starter where one is registered."""
    if told.count(WRITE_OLD) != 1:
        raise ValueError("version 11 of the Actor's harness changes the sentence that says where a hand-over is written, which the text does not hold once")
    told = told.replace(WRITE_OLD, DRAFT_TOLD_AFTER_A_REFUSAL if corrects else DRAFT_TOLD)
    if starter is None:
        return told
    if starter not in STARTER_VERSIONS:
        raise ValueError(f"the starter has the versions {STARTER_VERSIONS}")
    if told.count(STARTER_BEFORE) != 1:
        raise ValueError("the starter is told before the look at the scene among what a session is given, which the text does not name once")
    return told.replace(STARTER_BEFORE, STARTER_TOLD + STARTER_BEFORE)


# ------------------------------------------------------------------------------------------------ the starter
def starter_root(version: int) -> Path:
    if version not in STARTER_VERSIONS:
        raise ValueError(f"the starter has the versions {STARTER_VERSIONS}")
    return Path(__file__).resolve().parents[2] / "materials" / f"starter-{version}"


def starter_files(version: int) -> dict[str, str]:
    return {name: (starter_root(version) / name).read_text(encoding="utf-8") for name in STARTER_FILES}


def starter_record(version: int) -> dict[str, Any]:
    given = starter_files(version)
    return {"version": version, "files": {name: _sha(text) for name, text in given.items()}, "sha256": neutral_materials.digest(given),
            "functions": sorted(_functions(ast.parse(given[STARTER_CODE]))), "written_by": "the operator", "in_the_library": False,
            "given_to": "the session that prepares a task, and the session that corrects its refused hand-over", "told_sha256": _sha(STARTER_TOLD)}


def write_starter(target: Path | str, version: int) -> list[str]:
    """Copy the starter into ``target`` (the ``starter`` directory of a workspace); return the names written."""
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    for name, given in starter_files(version).items():
        (target / name).write_text(given, encoding="utf-8")
    return sorted(STARTER_FILES)


def taken(sources: Mapping[str, str], version: int) -> dict[str, Any]:
    """Which functions of some code are the starter's: as they were given, or under a name of the starter and changed.

    ``sources``: by file, the Python of a hand-over (``program.py`` of a part; the code files of a package). A
    function is ``identical`` when its syntax tree is the starter's without positions, comments and its docstring,
    under whatever name; ``changed`` when it bears the name of a function of the starter and differs. A function
    that was renamed and changed is not found: this is a record of where code came from as far as the source
    shows it, and no judgment of what was learned. A file that does not parse is named and not read.
    """
    given = _functions(ast.parse(starter_files(version)[STARTER_CODE]))
    by_tree = {_shape(node): name for name, node in given.items()}
    identical, changed, unread, lines, of_the_starter = [], [], [], 0, 0
    for file, source in sorted(sources.items()):
        try:
            tree = ast.parse(source)
        except SyntaxError:
            unread.append(file)
            continue
        lines += len(source.splitlines())
        for name, node in sorted(_functions(tree).items()):
            origin = by_tree.get(_shape(node))
            if origin is None and name in given:
                changed.append({"file": file, "function": name, "lines": _lines(node)})
            elif origin is not None:
                identical.append({"file": file, "function": name, **({"named_in_the_starter": origin} if origin != name else {}), "lines": _lines(node)})
                of_the_starter += _lines(node)
    found = {item["function"] if "named_in_the_starter" not in item else item["named_in_the_starter"] for item in identical} | {item["function"] for item in changed}
    return {"starter": {"version": version, "sha256": starter_record(version)["sha256"]}, "identical": identical, "changed": changed, "not_found": sorted(set(given) - found),
            "lines_read": lines, "lines_of_identical_functions": of_the_starter, "files_not_read": unread,
            "rule": "a function is identical when its syntax tree equals the starter's without positions, comments, docstring and its own name; changed when it bears a name of the starter and differs"}
