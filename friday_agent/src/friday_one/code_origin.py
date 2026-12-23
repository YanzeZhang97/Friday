"""Where the text of a function came from: copied, adapted, task-specific, or not to be told; with the evidence.

A function whose body equals a candidate's is a copy; that is certain. Everything else is a question of common text. Equality
misses an adaptation; a similarity of whole functions finds one in any two functions that move the same robot, since
both call the same few tools in the same few ways. So the evidence here is what two texts share *beyond what independently
written functions share*:

1. A function is read as the sequence of its tokens in source order (:func:`tokens`): the names a program gives its own
   variables, parameters, constants and helpers are blanked, numbers too, and every name and text the operator's own
   material does not hold (so the name of an object or of a skill is never evidence); what stays is structure, the names of the
   language and of the tools, attributes, keys and operators.
2. Two sequences are aligned (:func:`align`): the runs of :data:`SEED` or more equal tokens, in order, no token used twice.
3. Every aligned token weighs its rarity in a fixed background of independently written functions
   (:data:`BACKGROUND`: how many bits a token carries after the one before it). The sum is the evidence in bits; the
   share of the copy's own bits that the alignment covers is its ``coverage``.

A function is ``adapted`` from its best candidate when both pass the calibrated line (:data:`OPERATING_POINT`),
``uncertain`` when they pass the lower line only, ``task_specific`` below it. ``uncertain`` is an answer: it goes into no
count of copies and into no count of own code. The lines were fixed on pairs whose relation is known: adaptations that Actors
declared when they made them, against functions of isolated campaigns whose Actors could not see each other's code
(the calibration corpus is separate from this deployment package).

What it cannot see: an adaptation that keeps the idea and no text. A declaration by its author is the only record of that.
"""

from __future__ import annotations

import ast
import dataclasses
import difflib
import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import provenance
from .accounting import ComponentOrigin
from .curation import lift

SEED = 8  # tokens in a row that open an alignment
BACKGROUND = Path(__file__).with_name("code_background.json")


@dataclasses.dataclass(frozen=True)
class Token:
    text: str
    line: int


# ------------------------------------------------------------------------------------------------ reading a function
def _own_names(node: ast.AST) -> set[str]:
    """The names the function itself binds: parameters, assignments, loop and comprehension targets, handlers, inner functions."""
    told: set[str] = set()
    for item in ast.walk(node):
        if isinstance(item, ast.arg):
            told.add(item.arg)
        elif isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)):
            told.add(item.id)
        elif isinstance(item, ast.ExceptHandler) and item.name:
            told.add(item.name)
        elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and item is not node:
            told.add(item.name)
    return told


def _without_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    first = body[0] if body else None
    return body[1:] if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) else body


@lru_cache(maxsize=8192)
def tokens(source: str, words: frozenset[str] | None = None) -> tuple[Token, ...]:
    """The normalised tokens of the first function of ``source``. ``words``: the names and texts kept as they are (the
    background's); every other one is blanked, a helper's name as a variable's (an adaptation renames what it brings along)."""
    words = _words() if words is None else words
    tree = ast.parse(source)
    node = next((item for item in tree.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
    if node is None:
        return ()
    own = _own_names(node) | {node.name}
    out: list[Token] = []

    def put(text: str, item: ast.AST) -> None:
        out.append(Token(text, getattr(item, "lineno", out[-1].line if out else 1)))

    def walk(item: Any) -> None:
        if isinstance(item, list):
            for one in item:
                walk(one)
            return
        if not isinstance(item, ast.AST):
            return
        if isinstance(item, ast.Name):
            put("v" if item.id in own else "C" if item.id.isupper() else item.id if item.id in words else "f", item)
        elif isinstance(item, ast.Constant):
            value = item.value
            if isinstance(value, str):
                put(f"'{value}'" if value in words else "'…'", item)
            elif isinstance(value, bool) or value is None:
                put(str(value), item)
            else:
                put("n", item)
        elif isinstance(item, ast.Attribute):
            walk(item.value)
            put("." + (item.attr if item.attr in words else "a"), item)
        elif isinstance(item, ast.keyword):
            put(f"{item.arg if item.arg in words else 'k'}=", item)
            walk(item.value)
        elif isinstance(item, ast.arg):
            put("v", item)
        elif isinstance(item, (ast.operator, ast.unaryop, ast.boolop, ast.cmpop)):
            put(type(item).__name__, item)
        elif isinstance(item, ast.expr_context):
            return
        else:
            put(type(item).__name__, item)
            for _name, value in ast.iter_fields(item):
                if isinstance(value, (ast.AST, list)):
                    walk(value)

    for statement in _without_docstring(node.body):
        walk(statement)
    return tuple(out)


def digest(source: str) -> str:
    """The identity of a body: equal for two functions that differ only in name, comments, docstring and layout."""
    tree = ast.parse(source)
    node = next((item for item in tree.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))), None)
    if node is None:
        return ""
    copy = ast.parse(ast.unparse(node)).body[0]
    copy.name = "f"  # type: ignore[attr-defined]
    copy.body = _without_docstring(copy.body) or [ast.Pass()]  # type: ignore[attr-defined]
    return hashlib.sha256(ast.dump(copy).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------ the background
@lru_cache(maxsize=1)
def background() -> dict[str, Any]:
    return json.loads(BACKGROUND.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _words() -> frozenset[str]:
    return frozenset(background()["words"])


def background_of(groups: Iterable[Iterable[str]], words: Iterable[str]) -> dict[str, Any]:
    """How often a token follows another in functions written independently: what :data:`BACKGROUND` holds. ``groups``: the functions
    of each isolated source; a pair is kept only when two of them (or the only one) have it, so nothing one source made up is in it."""
    kept = frozenset(words)
    one: Counter = Counter()
    two: Counter = Counter()
    where: dict[str, set[int]] = {}
    functions = known = 0
    for n, group in enumerate(groups):
        known = n + 1
        for source in group:
            functions += 1
            before = "^"
            for item in tokens(source, kept):
                pair = f"{before}\t{item.text}"
                one[before] += 1
                two[pair] += 1
                where.setdefault(pair, set()).add(n)
                before = item.text
    pairs = {key: count for key, count in sorted(two.items()) if len(where[key]) >= min(2, known)}
    left = {key.split("\t")[0] for key in pairs}
    return {"functions": functions, "vocabulary": len({key.split("\t")[1] for key in two}), "words": sorted(kept), "after": {key: one[key] for key in sorted(left)}, "pairs": pairs}


def bits(sequence: Sequence[Token], told: Mapping[str, Any] | None = None) -> list[float]:
    """What each token tells after the one before it: ``-log2`` of its smoothed share in the background."""
    told = told or background()
    size = told["vocabulary"] + 1
    out, before = [], "^"
    for item in sequence:
        seen, pair = told["after"].get(before, 0), told["pairs"].get(f"{before}\t{item.text}", 0)
        out.append(-math.log2((pair + 0.5) / (seen + 0.5 * size)))
        before = item.text
    return out


# ------------------------------------------------------------------------------------------------ comparing two
@dataclasses.dataclass(frozen=True)
class Alignment:
    bits: float  # evidence of a common text
    coverage: float  # the share of the copy's own bits the common text covers
    of_origin: float  # the same share of the origin
    longest: int  # tokens of the longest common run
    lines: tuple[tuple[int, int], tuple[int, int]] | None  # the longest run's lines, in the function and in the origin


def align(copy: Sequence[Token], origin: Sequence[Token], *, told: Mapping[str, Any] | None = None, seed: int = SEED) -> Alignment:
    a, b = [item.text for item in copy], [item.text for item in origin]
    blocks = [block for block in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() if block.size >= seed]
    if not blocks:
        return Alignment(0.0, 0.0, 0.0, 0, None)
    weight_a, weight_b = bits(copy, told), bits(origin, told)
    shared = sum(sum(weight_a[block.a:block.a + block.size]) for block in blocks)
    longest = max(blocks, key=lambda block: block.size)
    spans = ((copy[longest.a].line, copy[longest.a + longest.size - 1].line), (origin[longest.b].line, origin[longest.b + longest.size - 1].line))
    return Alignment(shared, shared / (sum(weight_a) or 1.0), sum(sum(weight_b[block.b:block.b + block.size]) for block in blocks) / (sum(weight_b) or 1.0), longest.size, spans)


def shingles(sequence: Sequence[Token], size: int = SEED) -> set[tuple[str, ...]]:
    texts = [item.text for item in sequence]
    return {tuple(texts[n:n + size]) for n in range(len(texts) - size + 1)}


# ------------------------------------------------------------------------------------------------ the decision
OPERATING_POINT = {"adapted_bits": 350.0, "uncertain_bits": 220.0, "near_copy_coverage": 0.85, "near_copy_tokens": 20, "candidates_aligned": 8}
"""``adapted``: at least ``adapted_bits`` of common text. ``uncertain``: ``uncertain_bits``, or a short function almost wholly covered."""


@dataclasses.dataclass(frozen=True)
class Candidate:
    """A text a function may come from. ``origin``: ``operator_kit``, ``library`` or ``task_program``; ``key`` names it (an entry
    and its version, a kit file, a task's program); ``source`` holds the function."""

    origin: str
    key: str
    name: str
    source: str


@dataclasses.dataclass(frozen=True)
class Finding:
    kind: ComponentOrigin  # copied | adapted | uncertain | task_specific
    candidate: Candidate | None
    equal: bool
    alignment: Alignment | None

    def told(self, first: int = 1) -> dict[str, Any]:
        """``first``: the line the function starts at in its file."""
        out: dict[str, Any] = {"class": str(self.kind)}
        if self.candidate is not None:
            out |= {"origin": self.candidate.origin, "from": self.candidate.key, "function": self.candidate.name}
        if self.alignment is not None:
            out |= {"evidence_bits": round(self.alignment.bits, 1), "coverage": round(self.alignment.coverage, 3), "coverage_of_the_origin": round(self.alignment.of_origin, 3),
                    "longest_common_run_tokens": self.alignment.longest,
                    "run_lines": None if self.alignment.lines is None else {"here": [line + first - 1 for line in self.alignment.lines[0]], "in_the_origin": list(self.alignment.lines[1])}}
        return out


class Origins:
    """The candidates a program's functions are compared with, indexed once."""

    def __init__(self, candidates: Iterable[Candidate], *, told: Mapping[str, Any] | None = None) -> None:
        self.told = told
        self.candidates: list[Candidate] = []
        self.sequences: list[tuple[Token, ...]] = []
        self.by_digest: dict[str, int] = {}
        self.index: dict[tuple[str, ...], list[int]] = {}
        for item in candidates:
            try:
                sequence, same = tokens(item.source), digest(item.source)
            except (SyntaxError, ValueError, RecursionError):
                continue
            n = len(self.candidates)
            self.candidates.append(item)
            self.sequences.append(sequence)
            self.by_digest.setdefault(same, n)
            for shingle in shingles(sequence):
                self.index.setdefault(shingle, []).append(n)

    def find(self, source: str) -> Finding:
        """Where the function's text comes from. A body equal to a candidate's is ``copied`` and nothing is weighed."""
        try:
            same, sequence = digest(source), tokens(source)
        except (SyntaxError, ValueError, RecursionError):
            return Finding(ComponentOrigin.UNCERTAIN, None, False, None)
        if same in self.by_digest:
            return Finding(ComponentOrigin.COPIED, self.candidates[self.by_digest[same]], True, None)
        weight: Counter = Counter()
        for shingle in shingles(sequence):
            holders = self.index.get(shingle, ())
            for n in holders:
                weight[n] += 1.0 / len(holders)
        near = sorted(weight, key=lambda n: (-weight[n], n))[:OPERATING_POINT["candidates_aligned"]]
        if not near:
            return Finding(ComponentOrigin.TASK_SPECIFIC, None, False, None)
        aligned = {n: align(sequence, self.sequences[n], told=self.told) for n in near}
        best = max(near, key=lambda n: (aligned[n].bits, -n))
        kind = classify(aligned[best], len(sequence))
        return Finding(kind, None if kind is ComponentOrigin.TASK_SPECIFIC else self.candidates[best], False, aligned[best])


def classify(alignment: Alignment, size: int) -> ComponentOrigin:
    if alignment.bits >= OPERATING_POINT["adapted_bits"]:
        return ComponentOrigin.ADAPTED
    if alignment.bits >= OPERATING_POINT["uncertain_bits"] or (size >= OPERATING_POINT["near_copy_tokens"] and alignment.coverage >= OPERATING_POINT["near_copy_coverage"]):
        return ComponentOrigin.UNCERTAIN
    return ComponentOrigin.TASK_SPECIFIC


# ------------------------------------------------------------------------------------------------ a campaign's final programs
def functions(text: str) -> list[tuple[str, int, int, str]]:
    """Every top-level function of a file: name, first and last line, source."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return []
    lines = text.splitlines()
    return [(node.name, node.lineno, node.end_lineno or node.lineno, "\n".join(lines[node.lineno - 1:node.end_lineno])) for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _packages(root: Path, label: str | None) -> list[str]:
    """The library packages an Actor could have read, the one it worked with first, then the releases before it."""
    if not label:
        return []
    stem, mark, number = str(label).rpartition("-l")
    earlier = [f"{stem}-l{n}" for n in range(int(number) - 1, -1, -1)] if mark and number.isdigit() else []
    return [name for name in [str(label), *earlier] if (root / name / "library.py").is_file()]


def of_program(program_text: str, *, packages: Sequence[tuple[str, str]], earlier: Iterable[tuple[str, str]] = (), linked: Iterable[str] = ()) -> dict[str, Any]:
    """The Actor's own functions of a program by where their text comes from. The operator's kit is the part the
    program carries; ``packages``: (label, text) of the library's versions the Actor could read, newest first; ``linked``: library functions the program calls and does not hold.

    ``earlier`` ((task, text)) are programs of earlier tasks, which an Actor cannot read. They are no origin: what the detector would call adapted from
    them is told apart, as this campaign's own measure of how often independent work looks adapted."""
    from friday_one.submissions import PROGRAM, program_parts

    parts = program_parts(program_text)

    def part_of(line: int) -> str:
        return next((name for start, name in reversed(parts) if line >= start), PROGRAM)

    mine = [item for item in functions(program_text) if part_of(item[1]) == PROGRAM]
    carried = [item for item in functions(program_text) if part_of(item[1]) != PROGRAM]
    origins = Origins([*(Candidate("operator_kit", part_of(first), name, source) for name, first, _last, source in carried),
                       *(Candidate("library", label, name, source) for label, text in packages for name, _first, _last, source in functions(text))])
    control = Origins(Candidate("task_program", where, name, source) for where, text in earlier for name, _first, _last, source in functions(text))
    rows, chance = [], Counter()
    lines: Counter = Counter()
    for name, first, last, source in mine:
        found = origins.find(source)
        rows.append({"name": name, "lines": [first, last], **found.told(first)})
        lines[str(found.kind)] += last - first + 1
        if found.kind is ComponentOrigin.TASK_SPECIFIC and control.candidates:
            chance[str(control.find(source).kind)] += 1
    counts = Counter(row["class"] for row in rows)
    kinds = (ComponentOrigin.COPIED, ComponentOrigin.ADAPTED, ComponentOrigin.UNCERTAIN, ComponentOrigin.TASK_SPECIFIC)
    by_origin: dict[str, dict[str, int]] = {"operator_kit": {}, "library": {}}
    for row in rows:
        if "origin" in row:
            into = by_origin[row["origin"]]
            into[row["class"]] = into.get(row["class"], 0) + 1
    return {"own_functions": len(rows), "functions": {str(kind): counts[str(kind)] for kind in kinds}, "lines": {str(kind): lines[str(kind)] for kind in kinds}, "by_origin": by_origin,
            "operator_kit_carried": {"functions": len(carried), "lines": sum(last - first + 1 for _name, first, last, _source in carried)}, "library_functions_linked": sorted(linked),
            "evidence": [row for row in rows if row["class"] != str(ComponentOrigin.TASK_SPECIFIC)],
            "control_against_programs_the_actor_could_not_read": {"functions": sum(chance.values()), "called_adapted_or_copied": chance["adapted"] + chance["copied"], "uncertain": chance["uncertain"]} if control.candidates else None}


def of_campaign(directory: Path | str, finals: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """:func:`of_program` for each settled task: ``finals`` T -> ``{session: the name of the final bundle's session, package}``."""
    from friday_one.submissions import program_parts

    root = Path(directory) / "run-root" / "host_only" / "dev"
    told: dict[str, Any] = {}
    earlier: list[tuple[str, str]] = []
    for T, item in finals.items():
        place = root / str(item.get("session"))
        try:
            text = (place / "actor_out" / "program.py").read_text(encoding="utf-8")
        except OSError:
            continue
        packages = [(label, lift.library_source(root / "packages" / label) or "") for label in _packages(root / "packages", item.get("package"))]
        behind = provenance.taken_from(place, root / "packages" / str(item["package"]) if item.get("package") else None)
        told[T] = of_program(text, packages=packages, earlier=earlier, linked=behind - set(provenance.names_in(text)))
        earlier.append((T, "\n".join(text.split("\n")[program_parts(text)[-1][0] - 1:])))
    return told


def lines(told: Mapping[str, Any]) -> list[str]:
    out = ["### Where the text of each final program comes from", "",
           "Of the functions the Actor wrote itself. `copied`: the body equals the origin's. `adapted`, `uncertain`: by common text beyond what independent functions share "
           f"({OPERATING_POINT['adapted_bits']:.0f} and {OPERATING_POINT['uncertain_bits']:.0f} bits). `uncertain` counts neither as reuse nor as own code. An adaptation that keeps the idea and no text is not seen: "
           "These labels estimate code similarity and do not establish that a function ran.", "",
           "| task | own functions | copied | adapted | uncertain | task-specific | lines copied / adapted / uncertain / task-specific | from the library | from the operator's kit | kit carried whole | library functions called, not copied |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for T, one in told.items():
        count, lengths = one["functions"], one["lines"]
        words = ["; ".join(f"{number} {kind}" for kind, number in one["by_origin"][origin].items()) or "none" for origin in ("library", "operator_kit")]
        out.append(f"| {T} | {one['own_functions']} | {count['copied']} | {count['adapted']} | {count['uncertain']} | {count['task_specific']} | "
                   f"{lengths['copied']} / {lengths['adapted']} / {lengths['uncertain']} / {lengths['task_specific']} | {words[0]} | {words[1]} | "
                   f"{one['operator_kit_carried']['functions']} functions, {one['operator_kit_carried']['lines']} lines | {', '.join(one['library_functions_linked']) or 'none'} |")
    shown = [(T, row) for T, one in told.items() for row in one["evidence"]]
    if shown:
        out += ["", "| task | function | class | from | bits | share of it | share of the origin | longest common run (lines here; there) |", "|---|---|---|---|---|---|---|---|"]
        for T, row in shown:
            spans = row.get("run_lines")
            out.append(f"| {T} | {row['name']} | {row['class']} | {row['origin']} {row['from']}: {row['function']} | {row.get('evidence_bits', 'equal')} | {row.get('coverage', 1)} | {row.get('coverage_of_the_origin', 1)} | "
                       + (f"{row['longest_common_run_tokens']} tokens ({spans['here'][0]}–{spans['here'][1]}; {spans['in_the_origin'][0]}–{spans['in_the_origin'][1]})" if spans else "—") + " |")
    chance = [one["control_against_programs_the_actor_could_not_read"] for one in told.values() if one["control_against_programs_the_actor_could_not_read"]]
    if chance:
        out += ["", f"Control in this campaign: of {sum(item['functions'] for item in chance)} task-specific functions, {sum(item['called_adapted_or_copied'] for item in chance)} would be called adapted from an earlier task's program "
                f"and {sum(item['uncertain'] for item in chance)} uncertain, though no Actor can read one."]
    return out + [""]
