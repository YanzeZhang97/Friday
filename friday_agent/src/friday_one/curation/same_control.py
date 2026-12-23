"""When a run with an entry disabled says the same of another version of it: a proof of equal programs (Friday 1.0.1).

A gate runs one start with the entry disabled, to see that the copy could have failed. Under ``curator.disabled_run:
on_record`` an earlier version's run stands where the two disabled bundles are one program.
:func:`friday_one.curation.allocation.control_digest` reads that from equal text: everything that can run, the disabled
function's own line among it. A repair that changes that line alone, a parameter that was given a default, makes
another digest although no call of the copy can tell the two apart.

**What is proven here.** A disabled function (:func:`friday_one.curation.lift.disable`) is its parameter list and one
statement that reads none of its parameters. Two disabled bundles are one program on every execution where

1. everything else that can run is the same text (the copy's own files, the catalog, the code of the library the copy
   reaches, without the disabled function);
2. the two statements are the same;
3. every use of the function is a call written out in the copy or the library, and each fits both parameter lists
   (``ok`` by :func:`friday_one.curation.call_check.fits` twice). The function is bound once in the source, and no word of the declaration or the
   catalog and no other file names it;
4. what a parameter list evaluates when the function is defined does nothing: its defaults are literals. Annotations, evaluated then too, are the same.

At every call both then bind and give the same constant or raise the same error, and no other statement differs. Where
one of the four is not shown nothing is claimed (:func:`stands` is False), and the run is made. A skill is not read
here: what the Host puts in the place of its ``execute`` has the same parameters in every version, and the digest reads the rest.
"""

from __future__ import annotations

import ast
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_one.curation import call_check, lift


def _definition(parameters: str) -> ast.FunctionDef:
    """A definition with the parameter list a record holds."""
    (found,) = ast.parse(f"def it({parameters}):\n    pass\n").body
    assert isinstance(found, ast.FunctionDef)
    return found


def _annotations(definition: ast.FunctionDef) -> list[str]:
    return [ast.unparse(node.annotation) for node in ast.walk(definition.args) if isinstance(node, ast.arg) and node.annotation is not None]


def _literal(node: ast.expr | None) -> bool:
    """Whether a default is written out as a value, so that evaluating it can do nothing."""
    try:
        ast.literal_eval(node or "None")
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return False
    return True


def read(bundle: Path | str, draft: Any, *, kit: str = "") -> dict[str, Any] | None:
    """What a record keeps of the linked bundle of a disabled function, for a later version to be held against: ``rest``,
    ``parameters``, ``gives`` (the one statement) and ``calls`` (each use, as written). None where the third or the fourth
    condition fails for this bundle alone, or the entry is a skill."""
    from friday_one.curation import allocation

    if draft.kind == "skill":
        return None
    bundle, root = Path(bundle), draft.root
    package = bundle / lift.PACKAGE_DIR
    try:
        trees = [ast.parse((bundle / lift.PROGRAM_FILE).read_text(encoding="utf-8")), *(ast.parse(path.read_text(encoding="utf-8")) for path in sorted(package.glob("*.py")))]
        known = call_check._definitions([*trees, ast.parse(kit)])
        words = [json.loads(path.read_text(encoding="utf-8")) for path in (package / lift.MODEL_FILE, bundle / lift.DECLARATION_FILE) if path.is_file()]
        others = [path.read_text(encoding="utf-8", errors="replace") for path in sorted(bundle.rglob("*")) if path.is_file() and package not in path.parents
                  and path.name not in (lift.PROGRAM_FILE, lift.DECLARATION_FILE)]
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    definition = known.get(root)
    if definition is None or len(definition.body) != 1 or not isinstance(definition.body[0], ast.Return | ast.Raise):
        return None
    if not all(_literal(item) for item in (*definition.args.defaults, *definition.args.kw_defaults)):
        return None
    if any(call_check._names_it(word, root) for word in call_check._words(words)) or any(root in text for text in others):
        return None
    calls = []
    for tree in trees:
        called = {id(node.func): node for node in ast.walk(tree) if isinstance(node, ast.Call)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == root:
                call = called.get(id(node))
                if call is None or call_check.fits(call, definition) != "ok":
                    return None
                calls.append(ast.unparse(call))
    return {"rest": allocation.control_digest(bundle, without=root), "parameters": ast.unparse(definition.args), "gives": ast.unparse(definition.body[0]), "calls": sorted(calls)}


def stands(mine: Mapping[str, Any] | None, theirs: Mapping[str, Any] | None) -> bool:
    """Whether the disabled bundle ``theirs`` was read of is the same program as the one of ``mine`` (both of :func:`read`)."""
    if not mine or not theirs or any(mine[key] != theirs.get(key) for key in ("rest", "gives", "calls")):
        return False
    one, other = _definition(mine["parameters"]), _definition(theirs["parameters"])
    calls = [node for text in mine["calls"] if isinstance(node := ast.parse(text, mode="eval").body, ast.Call)]
    return len(calls) == len(mine["calls"]) and _annotations(one) == _annotations(other) and all(call_check.fits(call, definition) == "ok" for call in calls for definition in (one, other))
