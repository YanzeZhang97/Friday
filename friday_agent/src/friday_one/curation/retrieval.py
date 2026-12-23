"""Finding an entry of a large library: by what it needs, what it brings about, what it is about, its code and its place
among the others (option ``library.retrieval``; the 1.0 reading is :class:`friday_one.curation.view.LibraryView`'s own).

**A pure function of the query and the release.** :class:`Index` reads the cards and the package of one release and
nothing else: no store, no task, no use count, no clock. The same words on the same release give the same lines in the
same order, for every session of every task.

**Ranking.** An entry ``e`` is a document of fields ``f``: its name, when it is needed, what it does, its conditions,
its effects (with what it returns), what it is about (roles, parameters, scope), the documentation in its code, and its
code (every identifier). With ``n(w,f,e)`` the count of word ``w`` in a field, ``L`` the length of a field and
``W_f`` its weight, the score is the usual one of fielded lexical search (BM25F)::

    t(w,e)     = sum_f  W_f * n(w,f,e) / (1 - b + b * L(f,e) / mean_e L(f,e))
    score(q,e) = sum_{w in q}  ln(1 + (N - N_w + 0.5) / (N_w + 0.5)) * t(w,e) / (K + t(w,e))

An identifier counts as itself and as its parts (``lib_open_to`` -> ``open``, ``to``). Equal scores keep the library's
order. The code is a field because an entry without documentation (a helper that passed inside another entry's gate) says
what it does nowhere else.

**Nothing is crowded out.** An entry is never hidden, capped or ranked down for being old or rarely used: how often an
entry was used is no part of the score, every entry that holds a word is counted (``matches``) and reachable by page, and
the index names every entry there is.

**Overlap** (:meth:`Index.overlaps`, for the Curator, on its own request). Two entries are compared by the syntax trees of
their own functions (:mod:`friday_one.curation.structure`, the one measure of likeness there is): ``same_code`` (nothing
differs but names), ``same_but_for_values`` (one function with those values as arguments: parameters that were written
into the code), ``similar`` (the share one piece of code standing for both would keep is at least :data:`SIMILAR`), with
the count of what differs. It says what is alike; whether two entries should be one is the Curator's to judge, and the
gate's to show.
"""

from __future__ import annotations

import ast
import builtins
import collections
import itertools
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from friday_one.curation import structure
from friday_one.curation.lift import lines_of

WEIGHTS = {"name": 4.0, "when_needed": 3.0, "does": 3.0, "effects": 3.0, "conditions": 2.0, "about": 2.0, "documentation": 1.5, "code": 1.0}
WHERE = {"needs": ("when_needed", "conditions"), "effects": ("does", "effects"), "about": ("about",), "code": ("name", "documentation", "code")}
K, B = 1.2, 0.75
SIMILAR = 0.7
_WORD = re.compile(r"[A-Za-z]+|\d+")
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_BUILTINS = frozenset(dir(builtins))


def words(text: Any) -> list[str]:
    """The words of a text, in order: lower case, an identifier as itself and as its parts, a plural as its singular."""
    found: list[str] = []
    for token in _IDENTIFIER.findall(str(text or "")):
        parts = [part.lower() for part in _WORD.findall(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", token)) if not part.isdigit()]
        if len(parts) > 1:
            found.append(token.lower())
        found += [part[:-1] if len(part) > 3 and part.endswith("s") and not part.endswith("ss") else part for part in parts]
    return found


def _texts(value: Any) -> str:
    """Every text of a card's part, keys of an object included."""
    if isinstance(value, Mapping):
        return " ".join(f"{key} {_texts(item)}" for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return " ".join(_texts(item) for item in value)
    return "" if value is None else str(value)


class _Function:
    def __init__(self, node: ast.FunctionDef, text: str) -> None:
        self.node, self.text, self.name = node, text, node.name
        self.documentation = ast.get_docstring(node) or ""
        self.names = [item.id for item in sorted((item for item in ast.walk(node) if isinstance(item, ast.Name)), key=lambda item: (item.lineno, item.col_offset))]
        self.attributes = [item.attr for item in ast.walk(node) if isinstance(item, ast.Attribute)]
        self.texts = [item.value for item in ast.walk(node) if isinstance(item, ast.Constant) and isinstance(item.value, str) and len(item.value) < 80]
        self.local = {arg.arg for arg in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs, *filter(None, (node.args.vararg, node.args.kwarg))]} \
            | {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}
        self.called = {item.func.id for item in ast.walk(node) if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)}

    def signature(self) -> str:
        return f"{self.name}({ast.unparse(self.node.args)})"

    def lines(self) -> int:
        return int(self.node.end_lineno or self.node.lineno) - self.node.lineno + 1


class Index:
    """The entries of one release as documents and as a graph. ``cards``: the release's; ``source``: the package's code."""

    def __init__(self, cards: Sequence[Mapping[str, Any]], source: str, catalog: Mapping[str, Mapping[str, Any]] | None = None) -> None:
        self.cards = [dict(card) for card in cards]
        self.names = [str(card["name"]) for card in self.cards]
        self.catalog = dict(catalog or {})
        self._source, self._program = source, None
        lines = [line.rstrip("\r\n") for line in lines_of(source)]
        self.functions: dict[str, _Function] = {}
        self.bound: set[str] = set()
        for node in ast.parse(source).body if source.strip() else ():
            if isinstance(node, ast.FunctionDef):
                self.functions[node.name] = _Function(node, "\n".join(lines[node.lineno - 1:node.end_lineno]))
                self.bound.add(node.name)
            else:
                self.bound |= {item.id for item in ast.walk(node) if isinstance(item, ast.Name) and isinstance(item.ctx, ast.Store)}
        offered = set(self.names)
        self.own: dict[str, list[str]] = {}
        self.calls: dict[str, list[str]] = {}
        self.tools: dict[str, list[str]] = {}
        for card in self.cards:
            name = str(card["name"])
            roots = self._roots(card)  # a function of a skill that is an entry of its own is called by the skill, not part of it
            own, waiting, others = [], [root for root in roots if root == name or root not in offered], [root for root in roots if root != name and root in offered]
            while waiting:
                function = self.functions.get(waiting.pop(0))
                if function is None or function.name in own:
                    continue
                own.append(function.name)
                for read in dict.fromkeys(function.names):
                    if read in self.functions and read != name and read not in function.local:
                        (others if read in offered else waiting).append(read)
            self.own[name] = own
            self.calls[name] = [one for one in dict.fromkeys(others) if one != name]
            self.tools[name] = sorted({called for function in own for called in self.functions[function].called - self.functions[function].local - self.bound - _BUILTINS})
        self.called_by: dict[str, list[str]] = {name: [] for name in self.names}
        for name in self.names:
            for other in self.calls[name]:
                self.called_by[other].append(name)
        self._documents: list[dict[str, collections.Counter[str]]] | None = None

    def _roots(self, card: Mapping[str, Any]) -> list[str]:
        if card.get("kind") != "skill":
            return [str(card["name"])]
        from friday_agent import library as library_code

        entry = self.catalog.get(str(card["name"]))
        return list(library_code._entry_functions(entry)) if entry else []

    # -------------------------------------------------------------------------------- by words
    def _fields(self, card: Mapping[str, Any]) -> dict[str, collections.Counter[str]]:
        contract, skill = card.get("contract") or {}, card.get("skill") or {}
        own = [self.functions[name] for name in self.own[str(card["name"])]]
        told = {
            "name": card["name"], "when_needed": contract.get("when_needed"), "does": [contract.get("responsibility"), skill.get("does")],
            "conditions": [[item.get("name"), item.get("claim")] for item in skill.get("conditions") or ()],
            "effects": [[[item.get("name"), item.get("claim")] for item in skill.get("effects") or ()], contract.get("returns")],
            "about": [skill.get("roles"), skill.get("parameters"), [[name, item["means"]] for part in ("ports", "settings") for name, item in (skill.get(part) or {}).items()], contract.get("caller_decides"), [item.get("text") for item in card.get("scope") or ()]],
            "documentation": [function.documentation for function in own],
        }
        counted = {field: collections.Counter(words(_texts(value))) for field, value in told.items()}
        counted["code"] = collections.Counter(word for function in own for token in (function.name, *function.names, *function.attributes, *function.texts, *function.node.args.args)
                                              for word in words(token.arg if isinstance(token, ast.arg) else token))
        return counted

    def find(self, query: str, *, where: str | None = None, calls: str | None = None, called_by: str | None = None) -> dict[str, Any]:
        """The entries that hold a word of ``query`` (in the fields of ``where``), best first: those whose description holds
        every word asked for (all that 1.0's search gave) before any other, and in each part by score. ``calls`` and
        ``called_by`` keep the entries that call, or are called by, a named one. ``{found: [{name, score, fields}], unknown: [words no entry holds]}``."""
        if self._documents is None:
            self._documents = [self._fields(card) for card in self.cards]
        kept = [index for index, name in enumerate(self.names)
                if (calls is None or calls in self.calls[name] or calls in self.tools[name]) and (called_by is None or name in self.calls.get(called_by, ()))]
        asked = list(dict.fromkeys(words(query)))
        if not asked:
            return {"found": [{"name": self.names[index], "score": 0.0, "fields": []} for index in kept], "unknown": []}
        fields = WHERE[where] if where else tuple(WEIGHTS)
        mean = {field: max(1.0, sum(sum(document[field].values()) for document in self._documents) / max(1, len(self._documents))) for field in fields}
        holds = {word: sum(1 for document in self._documents if any(word in document[field] for field in fields)) for word in asked}
        found = []
        for index in kept:
            document, score, hit = self._documents[index], 0.0, []
            for word in asked:
                weight = sum(WEIGHTS[field] * document[field][word] / (1 - B + B * sum(document[field].values()) / mean[field]) for field in fields if document[field][word])
                if weight:
                    score += math.log(1 + (len(self._documents) - holds[word] + 0.5) / (holds[word] + 0.5)) * weight / (K + weight)
                    hit += [field for field in fields if document[field][word] and field not in hit]
            if hit:
                whole = all(any(document[field][word] for field in fields if field != "code" or where == "code") for word in asked)
                found.append((not whole, -round(score, 9), index, [field for field in fields if field in hit]))
        return {"found": [{"name": self.names[index], "score": -score, "fields": hit} for _part, score, index, hit in sorted(found)], "unknown": [word for word in asked if not holds[word]]}

    # -------------------------------------------------------------------------------- by likeness
    def _piece(self, name: str) -> structure.Piece:
        if self._program is None:
            self._program = structure.Program(self._source)
        return structure.Piece(self._program, tuple(self.own[name]))

    def overlaps(self, name: str | None = None) -> list[dict[str, Any]]:
        """Pairs of entries whose code is alike, the most alike first (``name``: the pairs of one entry)."""
        held = [one for one in self.names if self.own[one]]
        order = {one: index for index, one in enumerate(self.names)}
        pairs = []
        for one, other in ([(name, other) for other in held if other != name] if name in held else itertools.combinations(held, 2) if name is None else ()):
            a, b = self._piece(one), self._piece(other)
            if structure.most_kept_of(a, b) < SIMILAR:  # no generalisation of the two can keep that much
                continue
            found = structure.functions_generalised(a, b)
            if found.kept is None or found.kept < SIMILAR:
                continue
            holes, calls = found.holes()
            values = not found.residual and not calls and not any(hole["kind"] in ("procedure", "variable") for hole in holes)
            row: dict[str, Any] = {"entries": [one, other], "how": "similar" if not values else "same_but_for_values" if holes else "same_code", "share": round(found.kept, 3)}
            if values and holes:
                row["values"] = [[hole["a"], hole["b"]] for hole in holes][:20]
            elif holes:
                row["differs"] = dict(sorted(collections.Counter(hole["kind"] for hole in holes).items()))
            pairs.append(row)
        rank = {"same_code": 0, "same_but_for_values": 1, "similar": 2}
        return sorted(pairs, key=lambda row: (rank[row["how"]], -row["share"], order[row["entries"][0]], order[row["entries"][1]]))


def shorten(text: Any, limit: int) -> str:
    """A text cut at a word's end, with ``...`` where it was cut."""
    told = " ".join(str(text or "").split())
    return told if len(told) <= limit else told[:limit].rsplit(" ", 1)[0] + " ..."


def documented(card: Mapping[str, Any]) -> bool:
    """Whether an entry says itself what it is for (a gated entry or a skill); a helper that passed inside another's gate does not."""
    contract = card.get("contract") or {}
    return card.get("kind") == "skill" or bool(contract.get("when_needed") or contract.get("responsibility"))


def catalog_of(package: Any) -> dict[str, dict[str, Any]]:
    from friday_agent import skill_package

    return json.loads(json.dumps(skill_package.shared_entries(package)))


__all__: Iterable[str] = ("Index", "WHERE", "catalog_of", "documented", "shorten", "words")
