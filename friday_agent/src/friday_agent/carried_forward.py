"""What the first hand-over of a round froze is carried forward by the host, and a refused hand-over is corrected by the role's next session (framework 0.51.0).

The user's instruction of 2026-12-10 (PROJECT.md D128): "Fix both the normal return and the correction path. The
ranking was frozen before verification. Prefer having the host carry it forward so the Curator can focus on what the
evidence supports and what to do with the candidate. If the form still requires the ranking, a library ID and a name
that uniquely identify the same candidate in the same position should agree. A changed order or ambiguous identity
should still be refused. When a submission genuinely needs correction, the next eligible session must receive the
refused submission, the specific reason, and the relevant values from its own frozen hand-over. Keep the existing
correction limits. Check the Proposer path too if it uses the same routing."

What stood before (frameworks 0.41.0 to 0.50.0). The first hand-over of a round freezes its candidates and its ranking
before anything is run, and every later hand-over of the round had to repeat both as they were: the candidates by
their names, the ranking with a new candidate by its name and an earlier entry by its ID. A session that is returned
the results of its checks reads the frontier, on which its own candidates have IDs by then, and the sentence of its
task that says how a ranking is written ("each by its ID when it is an earlier one and by its name when it is new").
It names its candidates by their IDs. The check then refused the ranking with a list of the names it would take that
held none of the round's (the list is of what the same hand-over names as new), and stopped before the sentence that
says what was frozen. The fixed rule called the role again and named no session to correct, so the next session was
given neither the refused hand-over nor the reason. In the first task of a campaign of five (Round 41, 2026-12-10)
ten sessions in a row handed over the same ranking, the Curator had no session left, and the host released the
candidate by its rule for results that were not returned. A refused proposal of the Proposer was followed the same
way, by a session that was not told why.

What a cycle does where its registration says so (:data:`TERM`, in a cycle of the fifth version of the cycle's
harness):

- **The host carries the round forward** (:func:`read`). A hand-over after the first of a round may leave
  ``candidates``, ``ranking``, ``why_first`` and ``would_change`` out: the host takes each as the first hand-over
  froze it. A ranking that is given is the frozen one when each place names the same item: by the word the first
  hand-over used, or by the other word that names it (the ID the frontier gave a candidate of the round; the name of
  an earlier entry that was ranked by its ID). Another order, another length, a word that names no item of the
  ranking and a word that names two are refused, with the frozen ranking and what differs. Candidates that are given
  are the frozen ones repeated in their order, with what is added after them, or what is added alone; what may be
  added is what could be before (an idea without code, where the registration says ``late_ideas``).
- **A refused hand-over is corrected by the next session of its role** (:func:`corrects`). Where the fixed rule calls
  a session of the Curator or of the Proposer on the trigger of the session that was refused last, the step names
  that session (``corrects``). The driver passes the name on, and the session is prepared as every correction is:
  with what it handed over, with the refusals as texts about its files, and (a Curator that is returned results)
  with the hand-over that asked for the checks, which is the one that froze the round. A Proposer is given its
  refused proposal for reading. The limits are what they were: a correcting session is a session of its role, counted
  among the sessions the registration gives the role, and charged on the estimate registered for a correction.

What is unchanged. The first hand-over of a round is checked as it was, and so is every cycle that does not name the
term. What a round froze still cannot be changed by a later hand-over; the evaluator, the quality principles, the rule
by which a candidate enters the library and the limits of a task are what they were.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

TERM = "carry_forward"       # the key of a registration under which the host carries a round's frozen candidates and ranking forward and names the session a refused hand-over is corrected by
FIELDS = ("candidates", "ranking", "why_first", "would_change")
ROLES = ("curator", "proposer")
READ_AS = ("left_out", "as_frozen", "same_items_by_other_words", "refused")
RULE = ("friday_agent.carried_forward.read: after the first hand-over of a round the host takes its candidates and its ranking as that hand-over froze them; a ranking that is given "
        "names the same item in every place, by its name or by its ID, and is refused otherwise")

# The heading of what a Curator is told of a hand-over that follows the runs (friday_agent.cycle_four.CURATOR_SECTION): the paragraph is told right after it.
RETURN_MARK = "### When the runs come back\n\n"
CARRIED = (
    "Your first hand-over of a round freezes its candidates and its ranking before anything is run, and the host carries\n"
    "them forward. In a hand-over that follows the runs, leave `candidates`, `ranking`, `why_first` and `would_change` out,\n"
    "and say what the runs support and what becomes of the candidate. `candidates` then lists nothing but what you add\n"
    "where adding is open to you. If you repeat the ranking, repeat it in its order: an item may be named as your first\n"
    "hand-over named it, or by the ID `frontier.md` shows for it now. The order and the items cannot be changed.\n\n"
)
# What a Proposer that corrects a refused proposal is told of the file it is given beside the refusals.
REFUSED_PROPOSAL = "\n`previous/{file}` holds that proposal as you handed it over, for reading.\n"


def curator_text(text: str) -> str:
    """A Curator's task with what the host carries forward told where the task speaks of the hand-over that follows the runs."""
    if text.count(RETURN_MARK) != 1:
        raise ValueError(f"a cycle in which the host carries a round forward says so where the task speaks of the runs that come back, which the text holds {text.count(RETURN_MARK)} times")
    return text.replace(RETURN_MARK, RETURN_MARK + CARRIED)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _listed(names: Sequence[str]) -> str:
    return "[" + ", ".join(f"`{name}`" for name in names) + "]"


def frozen_round(*, session: str, names: Sequence[str], ids: Mapping[str, str], ranking: Sequence[str], candidates: Sequence[Mapping[str, Any]], earlier_names: Mapping[str, str] | None = None,
                 why_first: Any = None, would_change: Any = None) -> dict[str, Any]:
    """What the first hand-over of a round froze, as :func:`read` takes it.

    ``names``: its candidates by name, in their order; ``ids``: the ID the frontier gave each; ``ranking``: the
    ranking in that hand-over's words (a candidate of the round by its name, an earlier entry by its ID);
    ``candidates``: the candidates as that hand-over gave them; ``earlier_names``: by ID, the name of each earlier
    entry the ranking holds.
    """
    return {"session": session, "names": list(names), "ids": dict(ids), "ranking": list(ranking), "candidates": [dict(item) for item in candidates], "earlier_names": dict(earlier_names or {}),
            "why_first": why_first, "would_change": would_change}


def words_of(frozen: Mapping[str, Any]) -> dict[str, tuple[str, ...]]:
    """By item of the round, every word that names it: a candidate of the round by its name and by its ID, an earlier entry of the ranking by its ID and by its name."""
    found: dict[str, tuple[str, ...]] = {}
    for name in frozen["names"]:
        found[name] = tuple(dict.fromkeys(word for word in (name, (frozen.get("ids") or {}).get(name)) if isinstance(word, str)))
    for item in frozen["ranking"]:
        if item not in found:
            found[item] = tuple(dict.fromkeys(word for word in (item, (frozen.get("earlier_names") or {}).get(item)) if isinstance(word, str)))
    return found


def named_by(word: Any, words: Mapping[str, Sequence[str]]) -> list[str]:
    """The items of the round a word names: one when the word identifies an item, none when it names nothing of the round, several when it is ambiguous."""
    return [item for item, known in words.items() if isinstance(word, str) and word in known]


def _shown(frozen: Mapping[str, Any], words: Mapping[str, Sequence[str]]) -> str:
    """The frozen ranking as a refusal tells it: each item in the first hand-over's word, with the other word that names it."""
    told = []
    for item in frozen["ranking"]:
        others = [word for word in words.get(item, ()) if word != item]
        told.append(f"`{item}`" + (f" (also `{others[0]}`)" if others else ""))
    return "[" + ", ".join(told) + "]"


def ranking_read(ranking: Any, frozen: Mapping[str, Any], *, added: Sequence[str] = ()) -> tuple[str, list[str]]:
    """How a ranking that follows the first hand-over of a round is read (one of :data:`READ_AS`), and why it is refused when it is.

    ``added``: the names of what the same hand-over adds to the candidates, which a refusal names as such.
    """
    was = list(frozen["ranking"])
    if ranking is None or ranking == []:
        return READ_AS[0], []
    if ranking == was:
        return READ_AS[1], []
    words = words_of(frozen)
    head = (f"`ranking` was frozen by your first hand-over of this round (session {frozen['session']}) before anything was run, and the host carries it forward as it is: "
            f"{_shown(frozen, words)}. ")
    tail = " Leave `ranking` out, or repeat it in that order; an item may be named by either of its words."
    if not isinstance(ranking, list) or not all(isinstance(word, str) for word in ranking):
        return READ_AS[3], [head + "What you handed over is no list of names." + tail]
    named = [named_by(word, words) for word in ranking]
    differs: list[str] = []
    for word, items in zip(ranking, named):
        if len(items) > 1:
            differs.append(f"`{word}` names more than one item of this round ({_listed(items)}): the host cannot tell which you mean")
        elif not items:
            differs.append(f"`{word}` is no item of that ranking" + (": what is added after the first hand-over of a round is in no ranking of that round" if word in added else ""))
    if not differs:
        read = [items[0] for items in named]
        if read == was:
            return READ_AS[2], []
        twice = sorted({item for item in read if read.count(item) > 1})
        missing = [item for item in was if item not in read]
        beyond = [word for word, item in zip(ranking, read) if item not in was]
        if twice:
            differs.append(f"{_listed(twice)} is named more than once")
        if beyond:
            differs.append(f"{_listed(beyond)} is a candidate of this round that the frozen ranking does not hold")
        if missing:
            differs.append(f"it leaves out {_listed(missing)}")
        if not twice and not missing and not beyond:
            place = next(index for index, (now, before) in enumerate(zip(read, was), start=1) if now != before)
            differs.append(f"the order is changed: place {place} has `{ranking[place - 1]}`" + (f" (`{read[place - 1]}`)" if read[place - 1] != ranking[place - 1] else "") + f" where the frozen ranking has `{was[place - 1]}`")
    return READ_AS[3], [head + f"You handed over {_listed(ranking)}: " + "; ".join(differs) + "." + tail]


def read(handed: Any, *, frozen: Mapping[str, Any], late: bool = False) -> tuple[Any, dict[str, Any]]:
    """A hand-over after the first of a round, as the host takes it: with what the round froze carried forward. Static; nothing is run.

    Returns the hand-over as it is taken, and what was read: ``refusals`` (why what the hand-over says of the frozen
    candidates or ranking cannot be taken, as texts about its file; empty when it can), ``ranking`` and
    ``candidates`` (what was handed over, how it was read, what is taken), ``texts`` (which of ``why_first`` and
    ``would_change`` were carried forward). The hand-over that is returned always holds the frozen ranking and the
    frozen candidates first, so that every other check of a hand-over reads the round as it stands, also when
    something of it is refused. A hand-over that is no mapping is returned as it is.

    ``late``: the registration lets a hand-over after the first add ideas without code (``late_ideas``).
    """
    if not isinstance(handed, Mapping):
        return handed, {"refusals": [], "ranking": None, "candidates": None, "texts": [], "first_hand_over": frozen["session"], "rule": RULE}
    taken = dict(handed)
    refusals: list[str] = []
    words = words_of(frozen)
    own = {name: words[name] for name in frozen["names"]}
    was_names = list(frozen["names"])
    listed = handed.get("candidates")
    added: list[Mapping[str, Any]] = []
    if listed is None or listed == []:
        how = READ_AS[0]
        taken["candidates"] = [dict(item) for item in frozen["candidates"]]
    elif not isinstance(listed, list) or not all(isinstance(item, Mapping) for item in listed):
        how = READ_AS[3]        # the form is refused by the check of the candidates, as it always was
    else:
        named = [named_by(item.get("name"), own) for item in listed]
        head = [items[0] if len(items) == 1 else None for items in named[:len(was_names)]]
        rest = named[len(was_names):]
        if head == was_names and not any(rest):
            how = READ_AS[1] if [item.get("name") for item in listed[:len(was_names)]] == was_names else READ_AS[2]
            added = list(listed[len(was_names):])
            taken["candidates"] = [{**item, "name": name} for item, name in zip(listed, was_names)]
        elif not any(named):
            how, added = READ_AS[0], list(listed)
            taken["candidates"] = [dict(item) for item in frozen["candidates"]]
        else:
            how = READ_AS[3]
            added = [item for item, items in zip(listed, named) if not items]
            taken["candidates"] = [dict(item) for item in frozen["candidates"]]
            refusals.append(f"`candidates`: the candidates of your first hand-over of this round (session {frozen['session']}) stay as they are, in their order, and the host carries them forward: {_listed(was_names)}. "
                            f"You handed over {_listed([str(item.get('name')) for item in listed])}. Leave them out and list only what you add, or repeat all of them first, in that order.")
        kept = []
        for item in added:
            if not late:
                refusals.append(f"`candidates`: `{item.get('name')}` is added after the first hand-over of this round, and nothing is added to the candidates of a round after it")
            elif item.get("callable") is not None:
                refusals.append(f"`candidates`: `{item.get('name')}` is added after the first hand-over of this round and names code (`{item.get('callable')}`): what is added then is an idea without code "
                                '(`"callable": null`), recorded as unverified and in no ranking of this round; a later round may put it forward with its code')
            else:
                kept.append(item)
        taken["candidates"] = [*taken["candidates"], *[dict(item) for item in kept]]
    how_ranked, why = ranking_read(handed.get("ranking"), frozen, added=[str(item.get("name")) for item in added])
    refusals += why
    taken["ranking"] = list(frozen["ranking"])
    carried = []
    for key in ("why_first", "would_change"):
        if not _text(handed.get(key)) and _text(frozen.get(key)):
            taken[key] = frozen[key]
            carried.append(key)
    return taken, {
        "refusals": refusals, "first_hand_over": frozen["session"], "rule": RULE,
        "ranking": {"handed": handed.get("ranking"), "read_as": how_ranked, "taken": list(frozen["ranking"])},
        "candidates": {"handed": None if not isinstance(listed, list) else [item.get("name") if isinstance(item, Mapping) else None for item in listed], "read_as": how, "frozen": was_names,
                       "added": [item.get("name") for item in added]},
        "texts": carried,
    }


def corrects(step: Mapping[str, Any], *, refused: Mapping[str, Any] | None, refused_trigger: str | None, open_session: Any) -> str | None:
    """The session the step's session corrects, or None.

    ``step``: what the fixed rule says is next; ``refused``: the hand-over the host refused last (its role and its
    session), when none has been taken since; ``refused_trigger``: the trigger that session was opened on. A session
    of the Curator or of the Proposer that the rule calls on the same trigger, while no session is open, corrects
    the hand-over that was refused: it is given that hand-over and the reasons. A step that names a session to
    correct already, a session of another role and a session called on another trigger are left as they are.
    """
    if not refused or step.get("step") != "session" or step.get("role") not in ROLES or step.get("corrects") or open_session:
        return None
    if refused.get("role") != step["role"] or not refused.get("session") or refused_trigger is None or refused_trigger != step.get("trigger"):
        return None
    return str(refused["session"])
