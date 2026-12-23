"""A session that corrects a refused hand-over of the Curator is given the host's account of the correction so far (framework 0.59.4).

The user's instruction of 2026-12-18: "Please independently develop Friday framework 0.59.4, focusing on improving the Curator's
ability to recover from refused hand-overs. The goal is to reduce unnecessary correction sessions, repeated validation failures,
token consumption and wall-clock time while preserving the existing experimental rules and scientific validity." And: "The
improvement should be limited to correction feedback and recovery support. [...] Do not relax validation to make problematic
submissions pass. Do not automatically repair, rewrite or complete the Curator's submission on its behalf. Do not provide semantic
hints, recommend particular skills, suggest specific abstractions or influence the Curator's scientific decisions. Do not hard-code
the observed tasks, skill names, submissions or failure patterns. [...] Keep correction history appropriately scoped to the relevant
correction sequence. The Curator must remain responsible for its own decisions and corrections."

What the records of the two LIBERO-90 campaigns showed (docs/research/curator-correction-account.md has the figures and where each
was read):

1. A session that corrects a refused hand-over (framework 0.51.0, :mod:`friday_agent.carried_forward`) is given that hand-over and
   the refusals of that hand-over alone. Of the hand-overs refused before it, it is told nothing. In the twentieth task of the first
   campaign six hand-overs in a row were refused, by two checks in turn, and the task a correcting session was given was, byte for
   byte, the task of the session two before it: each session undid what the one before had done.
2. The two checks read the same objects in two files and each tells its own rule alone. A hand-over that changes the package makes
   its claims of scope twice (``scopes`` of ``curation.json`` and the objects with ``scope_of`` among the ``notes`` of
   ``package/skill_model.json``), and the two lists are held to be the same; what a ``share_scope`` item of ``considered`` names is
   read against the first list. Neither refusal says what the other check will ask of the same objects.
3. A hand-over is read in stages, and a stage is made only when the one before it refused nothing. What a later stage refuses of
   a hand-over is then told one session late, also where nothing it is read from changed between the two hand-overs.

What the term ``correction_account`` does about each, and nothing else:

* **The hand-overs refused before** (:func:`sequence`, :func:`text`). The session is told, oldest first, what each earlier hand-over
  of the same correction was refused for, in the host's own words, and which files of the hand-over it is given are, byte for byte,
  files of an earlier one. The correction is the run of hand-overs of the Curator that the host refused one after another in one
  cycle, each made by the session that corrected the one before it; it ends when a hand-over is taken, and nothing of another
  correction, another role, another task or another campaign is in it. A session that corrects a first refusal has no such history.
* **What refusals read together** (:func:`together`). Where the two checks of the claims of scope refuse, the host tells what it read
  on both sides (how many claims, which objects stand on one side alone, which of them the published library holds word for word)
  and the rule of each check side by side, as they hold for the decision the hand-over states. The facts are put on record by the
  checks themselves at the place where they refuse (``facts`` of :func:`friday_agent.learning_cycle.curation_refusals`), so they are
  the facts the refusal was made on.
* **What the next checks find** (:func:`ahead`). When the form of a hand-over is refused, the host also makes, of the same files, the
  static checks of the stage that comes next (the candidates, the item verified and the package) and tells what they refuse. They
  decide nothing: the hand-over is refused by the refusals that refused it, and what is read ahead is kept apart from them.

What stays as it was. Every check, and so which hand-overs are taken and which are refused; the refusals of a hand-over, word for
word, in the file the host keeps them in and in the record; the limits on sessions and tokens and what a session is charged; the
tasks of every session that corrects nothing; everything an Actor or a Proposer is given. The account is text made by rule from the
role's own hand-overs, from the refusals the role's sessions were given, and from the published library the session can read: it
names no skill to share, no decision to take and no file to change, and it holds nothing of a record the Curator is not given.

What a session is given changes in two files and no others: its task ends with the account, and the file that tells the size of each
file at the top of the workspace (``decisions/sizes.md``) tells in its one row for the task the size the task now has. No file is added.

A registration that does not hold the term (every registration before 0.59.4) is read as before, and a session is prepared and a
hand-over taken as 0.59.3 did, byte for byte.

What the user's review of 2026-12-19 asked of it, and where each is kept:

* **What is told is what was read.** A check is made in stages, and a later stage only of a hand-over the earlier ones refuse
  nothing of: the account says so where it tells of earlier hand-overs, and says that a refusal which is not told again is not
  thereby made good (:data:`HISTORY_AFTER`). Where a comparison was not made (of the claims the published library makes with the
  ``notes`` of a package that was itself refused) the account says that it was not read, and does not say `none`
  (:func:`together`). An object of ``notes`` and a claim of ``scopes`` are set value against value only where one object and one
  claim are about the same thing and have no equal: with more of them which belongs to which cannot be told from the files, and
  only how many stand on each side is told (:func:`differences`), whatever order the hand-over lists them in.
* **A bound that does not grow with the library.** Lines of one kind (the same but for the names between backticks) are told once,
  with what the others name; each part has a number of characters it stays within, and what is not shown is counted
  (:func:`grouped`, :data:`SECTION_CHARS`). The whole of what the checks found stays in the host's record.
* **A record of its own, which nothing else reads.** What the host puts on record of a refused hand-over is kept in a directory of
  the cycle that holds nothing else (:data:`ACCOUNT_DIR`), is written under another name and renamed, and is read back by the
  session that corrects that hand-over alone. A record that cannot be read, a text the account cannot be made of and a check that
  cannot be read ahead are told in the cycle's record (:data:`FAILED`) and stop nothing: the hand-over is refused as it was, and
  the session that corrects it is given the refusals, as before. A name a hand-over gives that is no text a file can hold (half of
  a surrogate pair, escaped in its JSON) is shown by its escape (:func:`safe`).
* **What a later analysis can tell apart.** A cycle that is opened under the term has it in its frozen harness, and so another
  digest of it (:func:`record`). A session that was given an account has the line :data:`GIVEN`; one that the term held for and that
  was given none has :data:`NOT_GIVEN`, with why, and is no session that was given one. Whether the lines of the account came back
  from a `Read` of the session is read from its stream when its hand-over is taken (:data:`SHOWN`, :func:`shown_record`).
* **What a record shows of a function is not what it shows of a skill.** The rule the account tells says of a claim about a
  function of the package that is no shared skill what the host reads for it: whether that code ran, and nothing of what it
  returned (:data:`TOGETHER_RULE`; :func:`friday_agent.learning_cycle.function_evidence_of`). No rule of evidence and none of
  admission is changed.

What the user's second message of 2026-12-19 asked of it ("Recognize existing structured scope declarations that are absent from
its candidate package. Preserve applicable declarations when correcting unrelated submission errors. Deliberately revise or
withdraw declarations when new evidence justifies doing so. Distinguish intentional changes in applicability from accidental
omissions during correction." And: "Avoid blindly copying obsolete claims, forcing the Curator to retain every historical
declaration, introducing automatic executable preconditions from textual restrictions, or silently modifying a submitted package on
the Curator's behalf."):

* **The claims of scope the published library makes** (:func:`published_claims`, :func:`published_lines`). The records of the two
  campaigns show where a claim of the published library leaves the catalog: a package begins as the published one, with the
  published objects among its ``notes``; a hand-over that leaves them there and does not make them again in ``scopes`` is refused
  (the two lists are held to be the same); and the session that corrects it either makes them again or takes them out, by the
  precedent it finds, since neither the refusal nor its task says what becomes of a claim that is taken out. Under the term, of
  every hand-over that changes the package the host reads what it does with the claims the published library makes: how many it
  makes again (the same object in ``scopes`` and in ``notes``), how many stand in one list alone or in neither, and of those it
  does not make again, by the rules as they are, which are about an entry the package holds with the published version's code and
  cite only records the session was given, which are about an entry whose code is another or that is gone, and which cite a
  record the session was not given. That goes into the cycle's record (:data:`PUBLISHED`) for every such hand-over, taken or
  refused, and, where the hand-over is refused and does not make every one of them again, into the account of the session that
  corrects it, with what the hand-overs before it did with the same claims and with the rule (:data:`PUBLISHED_RULE`): a version is
  published with the ``notes`` its package was handed over with, the host adds none and carries none over, and whether a claim is
  made again, made in other words or left out is the Curator's to decide. Nothing is copied into a package, nothing is asked of a
  hand-over that was not asked before, no claim is read for what it says, and no text becomes a precondition of any code.

What the twenty-third task of the first campaign showed (the user, 2026-12-19: "improve the correction feedback so that the Curator
can identify the precise structural problem. [...] Where several fields are currently checked together, identify which individual
requirement failed whenever the existing validator can establish that deterministically." And: "Do not change accepted field types,
relax validation, automatically rewrite submissions, or provide semantic hints about which scientific decisions the Curator should
make."):

* **The fields a refusal reads together** (:func:`asked`, :func:`form`, :func:`fields_lines`). Four hand-overs in a row were refused
  by one text that names three fields of one item ("say what the records show going differently (`divergence`), name the runs that
  show it (`records`) and the explanations the records leave open (`open`)"). All three were there; one was a list where the check
  reads a text, and the text does not say which of the three it found wanting or what form it reads. Each session rewrote what it
  guessed at. Under the term, a check of the form that refuses puts on record, at the place where it refuses and by the same
  comparisons it refused on, what it asked of each field it read and the form of what the hand-over holds there (a string, a list,
  an object, a number, nothing; with a count, and never with what a field says, but for a short name where one of a fixed set of
  names is asked). The session that corrects the hand-over is told them field by field, each as met or not met. The refusal is what it was, word for word; no form is taken that was not taken
  before, and nothing of a hand-over is changed.
* **The stage the reading ahead left out** (:data:`AHEAD_COMPARED`). The checks of the comparison of two tasks, of what an entry
  returns and of what is kept local (:func:`friday_agent.cycle_three.comparison_refusals`) are made only of a hand-over the checks
  before them refuse nothing of, and the reading ahead of the first release went past them to the stage after. The first refusal of
  that task (the two lists of claims) therefore told nothing of the field that the next four hand-overs were refused for, although
  it stood in the same file all along. They are read ahead now like the stage after them, of a copy, and decide nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

TERM = "correction_account"      # the key of a registration under which a session that corrects a hand-over of the Curator is given the account
ROLE = "curator"                 # the one role the term speaks of: an Actor and a Proposer are given what they were given
FORMAT = 3                       # the form of the account and of the host's records of it; a change of either is another number (2: the claims the published library makes; 3: the fields a refusal reads)
# The lines of a cycle's record. Each says one thing, so that counting the lines of one name counts that thing and nothing else.
RECORDED = "correction_account_recorded"      # when a hand-over is refused: what the host put on record of it beside its refusals
GIVEN = "correction_account_given"            # when the session that corrects it is prepared: the account was added to its task (its size and digest)
NOT_GIVEN = "correction_account_not_given"    # the same moment, the term holding, and nothing was added to the task: why
SHOWN = "correction_account_shown"            # when the hand-over of a session that was given an account is read: whether its stream shows the lines of it
FAILED = "correction_account_failed"          # something of the account could not be made or read; what went on without it
PUBLISHED = "correction_account_published_claims"      # when a hand-over that changes the package is read: what it does with the claims of scope the published library makes
EVENTS = (RECORDED, GIVEN, NOT_GIVEN, SHOWN, FAILED, PUBLISHED)
ACCOUNT_DIR = "correction-account"            # a directory of the cycle that holds the host's records of this term and nothing else: `<session>.json`
AHEAD_CHECKS = "the checks of the candidates, of the item verified and of the package (Curation.pilot_refusals)"
AHEAD_COMPARED = "the checks of the comparison of two tasks, of what an entry returns and of what is kept local (cycle_three.comparison_refusals)"

# How much is shown; the rest is counted. None of these grows with the library or with the number of hand-overs.
SHOWN_NAMES = 12          # names of one list
NAME_CHARS = 80           # one name
SHOWN_PAIRS = 6           # things an object of `notes` and a claim of `scopes` are both about; items of `considered`
LINE_CHARS = 600          # one finding or one refusal, shown whole up to this
TOGETHER_CHARS = 2100     # the lines of what the refusals read together, before the rule
AHEAD_CHARS = 2100        # the findings of the checks that come next
HAND_OVER_CHARS = 1200    # the refusals of one earlier hand-over (or of several that were refused for the same)
HISTORY_CHARS = 2700      # the refusals of all earlier hand-overs
PUBLISHED_CHARS = 1800    # the lines of what a hand-over does with the claims the published library makes, before the rule
FIELDS_CHARS = 2400       # the fields the refusals read, after the sentences that say what they are
FIELD_LINES = 8           # fields of one refusal; the rest are counted, with how many of them were not met
REFUSAL_CHARS = 240       # the refusal a list of fields is told under, shown whole up to this
SECTION_CHARS = 16000     # the whole account: what the parts add up to stays below it, and it is cut there if they ever do not

HEADING = "## What the host adds to the refusals\n\n"
INTRO = (
    "What follows is made by a fixed rule from the files you handed over and from the host's record of this correction. It tells what\n"
    "the host read and found, and nothing of what to decide: every decision of the hand-over is yours, as before.\n"
)
TOGETHER_HEAD = "### What the refusals above read together\n\n"
TOGETHER_RULE = (
    "In a hand-over that changes the package (every `decision` but `retain`) these are read together: (1) the objects with `scope_of` "
    "among the `notes` of `package/skill_model.json` are the claims of `scopes` of `curation.json`, one object for each claim and no "
    "object besides, each with the claim's `restriction`, `shows` and `records`; (2) the `entry` of a `share_scope` item of `considered` "
    "names what one of those claims is about (its `skill`); (3) every claim of `scopes` cites records you were given, each of the same "
    "frozen implementation: of a claim about a shared skill the host reads in them whether they show of the skill what the claim says "
    "(`shows`), and of a claim about a function of the package that is no shared skill it reads whether that code ran in them, and "
    "nothing of what the function returned. A claim the published library makes is read like any other: `notes` and `scopes` both hold "
    "it, or neither does."
)
NOT_COMPARED = (
    "which of those `notes` of your package still holds word for word the host did not read: it compares them in a package whose own "
    "checks refuse nothing, and they refuse something of this one"
)
NOT_PAIRED = "Which of them stand for the same claim cannot be told from the files, so their values are not set against each other here."
AHEAD_HEAD = "### What the checks that come next find in the same files\n\n"
AHEAD_BEFORE = (
    "A hand-over the checks above refuse is read no further, and what follows refused nothing. Read on as it was handed over, the\n"
    "checks that come next would refuse it for {found}:\n\n"
)
AHEAD_AFTER = (
    "\nThey were made of the files `/work/out` holds, as they are: what you change may change what they find. The checks that come\n"
    "after them were not made.\n"
)
HISTORY_HEAD = "### The hand-overs refused before this one\n\n"
HISTORY_BEFORE = (
    "The hand-over in `/work/out` is hand-over {n} of one correction: each was made from the one before it, and the host refused\n"
    "every one. What the earlier ones were refused for:\n\n"
)
HISTORY_LAST = "Hand-over {n} is the one in `/work/out`: what it was refused for is told above"
HISTORY_AFTER = (
    "The host reads a hand-over in stages, and a later stage only when the stages before it refuse nothing. So a refusal of an earlier\n"
    "hand-over that is not among the refusals of this one is not thereby made good: the check that found it may not have been made of\n"
    "this hand-over.\n"
)
CUT = "\n(The account is cut here: {left} more characters of it are in the host's record and are not shown.)\n"
PUBLISHED_HEAD = "### The claims of scope the published library makes, in this hand-over\n\n"
PUBLISHED_UNREAD = (
    "what your package holds of them (its `notes`, and its code for what they are about) the host did not read: the package's own "
    "checks refuse something of it"
)
PUBLISHED_RULE = (
    "A version of the library is published with the `notes` its package was handed over with: the host adds no claim of scope to "
    "them and carries none over from the version before, and `notes` is where a later session reads them. A claim the published "
    "library makes is in a later version when the hand-over that version is made of makes it again, the same object in `scopes` and "
    "in `notes`. It is then read like every claim of `scopes`: it cites records you were given, each of the code your package holds "
    "for what it is about. No check asks for an item of `entries` for a claim of `scopes`; an entry such a claim is about may be "
    "listed there with `narrowed`, also when its code is the published version's. The host reads claims of scope in `scopes` and in "
    "`notes` and nowhere else: a text of `README.md` is none. Which of these claims still hold for your package, which to make in "
    "other words and which to leave out is yours to decide, as before: the host makes none of them for you, and no check asks for "
    "any of them."
)
FIELDS_HEAD = "### The fields a refusal reads, one by one\n\n"
FIELDS_INTRO = (
    "Where a check refused for the form of what it read, it put on record what it asked of each field and the form of what your\n"
    "hand-over holds there: a string, a list, an object, a number or nothing, and how long it is. Where one of a fixed set of names\n"
    "is asked, the name that stands there is shown. Nothing else of what a field says was read for this, and a field that is in form\n"
    "may be refused by a check that comes later. A path counts the items of a list from 0, as JSON does, where a refusal counts them\n"
    "from 1: `entries[0]` is the first item of `entries`.\n\n"
)
FIELDS_ABOVE = "Of the refusals above:\n\n"
FIELDS_AHEAD = "Of what the checks that come next find:\n\n"
# What a check asks of a field, as the account words it. A check says which of these it read, at the place where it refuses.
TEXT = "a non-empty string"                  # a string that holds more than white space
STRING = "a string"
SOME = "a value that is not empty"           # the check reads no more of it than that
OBJECT = "an object"
LIST = "a list"
FILLED_LIST = "a non-empty list"
WHOLE = "a whole number"
FIXED = (HEADING, INTRO, TOGETHER_HEAD, TOGETHER_RULE, NOT_COMPARED, NOT_PAIRED, AHEAD_HEAD, AHEAD_BEFORE, AHEAD_AFTER, HISTORY_HEAD, HISTORY_BEFORE, HISTORY_LAST, HISTORY_AFTER, CUT,
         PUBLISHED_HEAD, PUBLISHED_UNREAD, PUBLISHED_RULE, FIELDS_HEAD, FIELDS_INTRO, FIELDS_ABOVE, FIELDS_AHEAD, TEXT, STRING, SOME, OBJECT, LIST, FILLED_LIST, WHOLE)


def texts_sha256() -> str:
    """The digest of the fixed texts of the account (its headings, the sentences around its lists and the rule), for the record of what a session was told.

    The sentences that tell what a hand-over holds are made by :func:`together`, :func:`grouped` and :func:`file_lines`, whose code the digest
    of the framework's sources names; the account a session was given is on record whole, as the end of its task, and by its own digest.
    """
    return hashlib.sha256("\x00".join(FIXED).encode("utf-8")).hexdigest()


def record() -> dict[str, Any]:
    """What the term adds to the frozen harness of a cycle that is opened under it (:func:`friday_agent.learning_cycle.harness_record`).

    A cycle opened without the term has nothing of this in its harness, and the digest of its harness is what it was; one opened
    under it has another digest, so that the two are told apart by that digest alone.
    """
    return {"term": TERM, "role": ROLE, "format": FORMAT, "texts_sha256": texts_sha256(), "events": list(EVENTS), "kept_in": ACCOUNT_DIR,
            "bounds": {"names": SHOWN_NAMES, "name_chars": NAME_CHARS, "pairs": SHOWN_PAIRS, "line_chars": LINE_CHARS, "together_chars": TOGETHER_CHARS, "ahead_chars": AHEAD_CHARS,
                       "hand_over_chars": HAND_OVER_CHARS, "history_chars": HISTORY_CHARS, "published_chars": PUBLISHED_CHARS, "fields_chars": FIELDS_CHARS, "field_lines": FIELD_LINES,
                       "refusal_chars": REFUSAL_CHARS, "section_chars": SECTION_CHARS},
            "read_ahead": [AHEAD_COMPARED, AHEAD_CHECKS],
            "fields": "where a check of the form refuses, what it asked of each field it read and the form of what the hand-over holds there (asked), put on record by the check itself and told "
                      "to the session that corrects the hand-over; the refusal is what it was, and nothing of what a field says is read or told but a short name where one of a fixed set of names is asked",
            "published_claims": "of every hand-over that changes the package, what it does with the claims of scope the published library makes (published_claims): in the cycle's record, "
                                "and told to the session that corrects a hand-over that does not make every one of them again; nothing is copied into a package and nothing is asked of a hand-over",
            "changes": "what a session that corrects a refused hand-over of the Curator is told after the refusals; no check, no limit, no rule of evidence, of admission, of publication or of the choice of a task"}


# ------------------------------------------------------------------------------------- small things of the text
def safe(text: str) -> str:
    """``text`` as a file can hold it: what is no character of a text (half of a surrogate pair, which the JSON of a hand-over may escape) is shown by its escape."""
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _key(item: Any) -> str:
    """One object as the check of the claims of scope compares it (:func:`friday_agent.learning_cycle.scope_refusals`)."""
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def _name(value: Any) -> str:
    """What a hand-over gives where a name is expected, as the account shows it: on one line, shortened, between backticks."""
    shown = value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)
    shown = " ".join(safe(shown).replace("`", "'").split())
    return f"`{shown if len(shown) <= NAME_CHARS else shown[:NAME_CHARS - 3] + '...'}`"


def _some(shown: Sequence[str]) -> str:
    """Names that are made already, in the order given: the first of them, and how many more there are."""
    listed = list(shown[:SHOWN_NAMES])
    if len(shown) > SHOWN_NAMES:
        listed.append(f"and {len(shown) - SHOWN_NAMES} more")
    return ", ".join(listed) if listed else "none"


def _names(values: Sequence[Any]) -> str:
    """Names in the order they first come, each with how often it comes when that is more than once; `none` for none."""
    counted: Counter[str] = Counter()
    order: list[str] = []
    for value in values:
        shown = _name(value)
        if shown not in counted:
            order.append(shown)
        counted[shown] += 1
    return _some([shown if counted[shown] == 1 else f"{shown} ({counted[shown]})" for shown in order])


def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else (many or one + 's')}"


def _beyond(items: Sequence[Any], others: Sequence[Any]) -> list[Any]:
    """The items that are not among ``others``, counted: of two equal items one is beyond when ``others`` holds one of them."""
    left = Counter(map(_key, others))
    found: list[Any] = []
    for item in items:
        key = _key(item)
        if left[key] > 0:
            left[key] -= 1
        else:
            found.append(item)
    return found


def _line(line: Any) -> str:
    """One finding or one refusal on one line, as a file can hold it, whole up to :data:`LINE_CHARS`."""
    shown = " ".join(safe(str(line)).split())
    return shown if len(shown) <= LINE_CHARS else shown[:LINE_CHARS - 4].rstrip() + " ..."


_BETWEEN = re.compile(r"`[^`]*`")


def _others(group: Sequence[Sequence[str]]) -> str:
    """Of the lines of one kind after the first: how many they are and what stands in the places where they name something else."""
    first, more = group[0], len(group) - 1
    places = [index for index in range(len(first)) if any(names[index] != first[index] for names in group[1:])]
    times = f"{more} more time{'' if more == 1 else 's'}"
    if not places:
        return f"The same is found {times}, word for word."
    if len(places) == 1:
        others = list(dict.fromkeys(names[places[0]] for names in group[1:] if names[places[0]] != first[places[0]]))
        return f"The same is found {times}, with this in the place of {first[places[0]]}: {_some(others)}."
    told, combinations = [], 1
    for index in places:
        named = list(dict.fromkeys(names[index] for names in group))
        combinations *= len(named)
        told.append(f"in the place of {first[index]}, one of {_some(named)} ({len(named)} in all)")
    every = len({tuple(names) for names in group}) == len(group) == combinations
    return f"The same is found {times}: " + "; ".join(told) + ("; every combination of them is found." if every else ".")


def grouped(lines: Sequence[Any], chars: int, *, indent: str = "", what: str = "finding") -> list[str]:
    """Findings, or refusals, as a list of a bounded size: each kind once and whole, the others of its kind by what they name, the rest counted.

    Two lines are of one kind when they are the same but for what stands between backticks, which is how the host's checks name
    the things of a hand-over. Of a kind the first line is shown (:func:`_line`), and under it what the others name in the places
    where they differ from it (:func:`_others`). Kinds are shown in the order they first come for as long as the whole stays
    within ``chars``; the first is shown whatever its size, and from the first that does not fit on the rest are counted. Every
    line given is shown, named by its kind, or counted: nothing is left out without a number.
    """
    kinds: dict[str, list[list[str]]] = {}
    firsts: dict[str, str] = {}
    for line in lines:
        shown = _line(line)
        kind = _BETWEEN.sub("``", shown)
        kinds.setdefault(kind, []).append(_BETWEEN.findall(shown))
        firsts.setdefault(kind, shown)
    blocks: list[str] = []
    used = left_lines = left_kinds = 0
    for kind, group in kinds.items():
        block = f"{indent}- {firsts[kind]}\n" + (f"{indent}  {_others(group)}\n" if len(group) > 1 else "")
        if left_kinds or (blocks and used + len(block) > chars):
            left_lines, left_kinds = left_lines + len(group), left_kinds + 1
            continue
        blocks.append(block)
        used += len(block)
    if left_kinds:
        blocks.append(f"{indent}- and {_count(left_lines, 'more ' + what)} of {_count(left_kinds, 'other kind')}, not shown here\n")
    return blocks


def _fit(lines: Sequence[str], chars: int, what: str) -> list[str]:
    """The first lines that stay within ``chars`` together (the first whatever its size), and one line that counts the rest."""
    kept: list[str] = []
    used = 0
    for index, line in enumerate(lines):
        if kept and used + len(line) > chars:
            return [*kept, f"{_count(len(lines) - index, 'more ' + what)} of this part {'is' if len(lines) - index == 1 else 'are'} in the host's record and not shown here."]
        kept.append(line)
        used += len(line)
    return kept


# ------------------------------------------------------------------------------------- what refusals read together
def differences(only_notes: Sequence[Mapping[str, Any]], only_scopes: Sequence[Mapping[str, Any]]) -> list[str]:
    """Of the objects of ``notes`` and the claims of ``scopes`` that have no equal on the other side: what can be told of those that are about the same thing.

    Where one such object and one such claim are about a thing, they are the two sides of one claim, and the values in which
    they differ are named. Where more of them are about it, which object stands for which claim cannot be told from the files:
    then how many stand on each side is told and no value of one is set against a value of another. The things are told in the
    order of their names, so that nothing told depends on the order in which a hand-over lists its claims or its notes.
    """
    about: dict[str, tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]] = {}
    for side, items in enumerate((only_notes, only_scopes)):
        for item in items:
            about.setdefault(_key(item.get("scope_of")), ([], []))[side].append(item)
    both = sorted((key, sides) for key, sides in about.items() if sides[0] and sides[1])
    lines: list[str] = []
    for _, (objects, claims) in both[:SHOWN_PAIRS]:
        name = _name(claims[0].get("scope_of"))
        if len(objects) > 1 or len(claims) > 1:
            lines.append(f"About {name}, {_count(len(objects), 'object')} of `notes` and {_count(len(claims), 'claim')} of `scopes` have no equal on the other side. {NOT_PAIRED}")
            continue
        match, claim = objects[0], claims[0]
        differing = []
        for key in ("restriction", "shows", "records"):
            if key not in match:
                differing.append(f"`{key}` (the object has none)")
            elif match[key] != claim.get(key):
                same_names = key == "records" and all(isinstance(value, list) and all(isinstance(run, str) for run in value) for value in (match[key], claim.get(key))) and sorted(match[key]) == sorted(claim[key])
                differing.append(f"`{key}`" + (" (the same names in another order)" if same_names else ""))
        beside = sorted(str(key) for key in match if key not in claim)
        lines.append(f"One object of `notes` and one claim of `scopes` are about {name} and have no equal on the other side: "
                     + ("they differ in " + ", ".join(differing) if differing else "the values a claim has are equal")
                     + (f"; the object holds beside them {_names(beside)}" if beside else "") + ".")
    if len(both) > SHOWN_PAIRS:
        lines.append(f"{_count(len(both) - SHOWN_PAIRS, 'more name')} {'has' if len(both) - SHOWN_PAIRS == 1 else 'have'} both an object of `notes` and a claim of `scopes` with no equal on the other side.")
    return lines


def together(facts: Mapping[str, Any] | None) -> list[str]:
    """What the host read where the checks of the claims of scope refused, and the rules of those checks side by side; empty when neither refused.

    ``facts``: what :func:`friday_agent.learning_cycle.curation_refusals` put there while it read the hand-over. ``notes``
    (``written``, the objects with ``scope_of`` the package holds; ``wanted``, the object each claim of ``scopes`` stands for) is
    there when the two lists were found not to be the same, and ``notes_compared`` says whether they were compared at all;
    ``share_scope`` (``task``, ``skill``, ``entry`` of an item) when what a
    ``share_scope`` item names was refused; ``scope`` holds what both were read against: ``claims`` (the skills the claims of
    ``scopes`` are about; None when ``scopes`` could not be read as claims), ``published`` (the claims of the published library)
    and ``kept_scoped`` (which of those the package still makes word for word; None when that was not compared).

    Each line says what stands in the files or what a check asks. None says which side to change. What was not read is told as
    not read, and never as nothing found.
    """
    facts = facts or {}
    notes, shared, scope = facts.get("notes"), list(facts.get("share_scope") or ()), dict(facts.get("scope") or {})
    if notes is None and not shared:
        return []
    lines: list[str] = []
    published = [note for note in scope.get("published") or () if isinstance(note, Mapping)]
    if notes is not None:
        written, wanted = list(notes.get("written") or ()), list(notes.get("wanted") or ())
        only_notes, only_scopes = _beyond(written, wanted), _beyond(wanted, written)
        lines.append(f"`scopes` of `curation.json` holds {_count(len(wanted), 'claim')}, and `notes` of `package/skill_model.json` holds {_count(len(written), 'object')} with `scope_of`. "
                     f"{len(written) - len(only_notes)} of the objects of `notes` {'is a claim' if len(written) - len(only_notes) == 1 else 'are claims'} of `scopes`, value for value.")
        if only_notes:
            of_library = len(only_notes) - len(_beyond(only_notes, published))
            lines.append(f"In `notes` and not in `scopes`: {_count(len(only_notes), 'object')}, about {_names([note.get('scope_of') for note in only_notes])}. "
                         f"{of_library} of {'it' if len(only_notes) == 1 else 'them'} the published `library/skill_model.json` holds word for word.")
        if only_scopes:
            lines.append(f"In `scopes` and not in `notes`: {_count(len(only_scopes), 'claim')}, about {_names([claim.get('scope_of') for claim in only_scopes])}.")
        lines += differences(only_notes, only_scopes)
    if shared:
        for item in shared[:SHOWN_PAIRS]:
            lines.append(f"`considered`, task {_name(item.get('task'))}, skill {_name(item.get('skill'))}: `entry` is {_name(item.get('entry'))}.")
        if len(shared) > SHOWN_PAIRS:
            lines.append(f"{_count(len(shared) - SHOWN_PAIRS, 'more item')} of `considered` with `share_scope` {'was' if len(shared) - SHOWN_PAIRS == 1 else 'were'} refused the same way.")
        if notes is None and facts.get("notes_compared") is not None:
            lines.append("`notes` of your package and `scopes` hold the same claims, value for value." if facts["notes_compared"] else
                         "Whether `notes` of your package and `scopes` hold the same claims was not read of this hand-over.")
        claims, kept = scope.get("claims"), scope.get("kept_scoped")
        said = "`scopes` could not be read as a list of claims: what its claims are about was not read." if claims is None else f"The claims of `scopes` are about: {_names(list(claims))}."
        if scope.get("standing"):
            said += f" The claims of the published library are about: {_names([note.get('scope_of') for note in published])}; "
            said += f"{NOT_COMPARED}." if kept is None else f"of those, `notes` of your package still holds word for word the ones about: {_names(list(kept))}."
        lines.append(said)
    lines = _fit(lines, TOGETHER_CHARS, "line")
    lines.append(TOGETHER_RULE)
    return lines


# ------------------------------------------------------------------------------------- the claims the published library makes
def published_claims(published: Sequence[Any], written: Sequence[Any] | None, scopes: Any, *, code: Mapping[str, str] | None, records: Sequence[str]) -> dict[str, Any] | None:
    """What a hand-over that changes the package does with the claims of scope the published library makes; None when that library makes none.

    ``published``: the objects with ``scope_of`` among the ``notes`` of the published catalog. ``written``: those of the package
    handed over, or None when the package was not read (its own checks refuse something of it). ``scopes``: ``scopes`` of the
    hand-over, whatever it holds. ``code``: for what each published claim is about, what the package holds of it against the
    published version, by the identity the checks use: ``same``, ``other``, ``gone``, or ``unread`` where that identity could
    not be computed; None when the package was not read. ``records``: the runs the session was given.

    A claim is made again when the package's ``notes`` hold the same object and ``scopes`` makes the claim that object stands
    for (:func:`friday_agent.learning_cycle.scope_refusals` compares the two lists the same way); equal objects are counted one
    against one. Of the claims that are not made again, each is told once by the first of these that holds: its entry is gone,
    its entry's code is another, that code could not be read, it cites a record the session was not given, or none of these
    (``same``: as it stands it is about the published code and cites only records the session was given). ``own``: what those
    claims are about and ``scopes`` also makes a claim of its own about (one that is none of the published library's).

    Only objects, names of runs and identities of code are compared. What a claim says is not read, and nothing here decides
    whether a hand-over is taken.
    """
    published = [note for note in published or () if isinstance(note, Mapping)]
    if not published:
        return None
    wanted = [{"scope_of": item.get("skill"), "restriction": item.get("restriction"), "shows": item.get("shows"),
               "records": list(item["records"]) if isinstance(item.get("records"), list) else item.get("records")} for item in scopes if isinstance(item, Mapping)] if isinstance(scopes, list) else []
    of_library = Counter(map(_key, published))
    own = {_key(item.get("scope_of")) for item in wanted if of_library[_key(item)] == 0}
    in_scopes, given = Counter(map(_key, wanted)), {run for run in records if isinstance(run, str)}
    told: dict[str, Any] = {"published": len(published), "package_read": written is not None, "scopes_read": isinstance(scopes, list)}
    if written is None:
        outside = []
        for note in published:
            if in_scopes[_key(note)] > 0:
                in_scopes[_key(note)] -= 1
            else:
                outside.append(note.get("scope_of"))
        return {**told, "made_again": None, "in_scopes": len(published) - len(outside), "not_in_scopes": outside, "own": sorted({str(name) for name in outside if _key(name) in own})}
    in_notes = Counter(map(_key, [note for note in written if isinstance(note, Mapping)]))
    made, alone_notes, alone_scopes, neither = 0, [], [], []
    stand: dict[str, Any] = {"same": 0, "other": [], "gone": [], "unread": [], "not_given": []}
    for note in published:
        key, name = _key(note), note.get("scope_of")
        noted, scoped = in_notes[key] > 0, in_scopes[key] > 0
        in_notes[key] -= int(noted)
        in_scopes[key] -= int(scoped)
        if noted and scoped:
            made += 1
            continue
        (alone_notes if noted else alone_scopes if scoped else neither).append(name)
        if code is None:
            continue
        state = code.get(name, "gone") if isinstance(name, str) else "gone"
        cited = note.get("records")
        if state in ("gone", "other", "unread"):
            stand[state].append(name)
        elif not isinstance(cited, list) or not cited or not all(isinstance(run, str) and run in given for run in cited):
            stand["not_given"].append(name)
        else:
            stand["same"] += 1
    return {**told, "made_again": made, "notes_alone": alone_notes, "scopes_alone": alone_scopes, "neither": neither,
            "own": sorted({str(name) for name in [*alone_notes, *alone_scopes, *neither] if _key(name) in own}), "stand": stand if code is not None else None}


def published_told(read: Mapping[str, Any] | None) -> bool:
    """Whether the account has something to tell of the published claims: the published library makes some, and the hand-over does not make every one of them again."""
    if not isinstance(read, Mapping) or not read.get("published"):
        return False
    return (read.get("in_scopes") if read.get("made_again") is None else read["made_again"]) != read["published"]


def published_counts(read: Mapping[str, Any]) -> dict[str, Any]:
    """What the cycle's record keeps of :func:`published_claims` for one hand-over: numbers, and what the claims that are not made again are about."""
    stand = read.get("stand") or {}
    left = [*(read.get("notes_alone") or ()), *(read.get("scopes_alone") or ()), *(read.get("neither") or ()), *(read.get("not_in_scopes") or ())]
    return {"published": read["published"], "package_read": bool(read.get("package_read")), "made_again": read.get("made_again"),
            "in_notes_alone": len(read.get("notes_alone") or ()) if read.get("package_read") else None, "in_scopes_alone": len(read.get("scopes_alone") or ()) if read.get("package_read") else None,
            "in_neither": len(read.get("neither") or ()) if read.get("package_read") else None, "in_scopes": read.get("in_scopes"),
            "not_made_again": len(left), "not_made_again_about": sorted({safe(str(name)) for name in left})[:4 * SHOWN_NAMES], "scopes_makes_its_own_claims_about": [safe(str(name)) for name in read.get("own") or ()][:4 * SHOWN_NAMES],
            "as_they_stand": None if not stand else {"published_code_and_records_given": stand["same"], "code_is_another": len(stand["other"]), "entry_is_gone": len(stand["gone"]),
                                                     "code_not_read": len(stand["unread"]), "a_record_not_given": len(stand["not_given"])},
            "told_in_an_account_if_refused": published_told(read)}


def published_lines(read: Mapping[str, Any], earlier: Sequence[tuple[int, Mapping[str, Any] | None]] = ()) -> list[str]:
    """What the account tells of :func:`published_claims`, and the rule; empty when there is nothing to tell (:func:`published_told`).

    ``earlier``: for each hand-over of the correction before this one, its number and what the host read of it the same way (None
    where it has no such record). Each line tells a number or a name that stands in the files; none says which claim to make.
    What was not read is told as not read. The lines stay within :data:`PUBLISHED_CHARS`; the rule follows them whole.
    """
    if not published_told(read):
        return []
    total = int(read["published"])
    first = f"The published `library/skill_model.json` makes {_count(total, 'claim')} of scope (the objects with `scope_of` among its `notes`). "
    if read.get("made_again") is None:
        outside = list(read.get("not_in_scopes") or ())
        lines = [first + f"`scopes` of your hand-over makes {read.get('in_scopes')} of them; {PUBLISHED_UNREAD}."]
        if outside:
            lines.append(f"The {len(outside)} that `scopes` does not make are about: {_names(outside)}.")
    else:
        alone_notes, alone_scopes, neither = list(read.get("notes_alone") or ()), list(read.get("scopes_alone") or ()), list(read.get("neither") or ())
        left = [*alone_notes, *alone_scopes, *neither]
        lines = [first + f"Your hand-over makes {read['made_again']} of them again (the same object in `scopes` and in `notes` of your package); "
                         f"{len(alone_notes)} in `notes` alone, {len(alone_scopes)} in `scopes` alone, {len(neither)} in neither."]
        lines.append(f"The {len(left)} it does not make again are about: {_names(left)}.")
        stand = read.get("stand")
        if stand is None:
            lines.append("What your package holds for the things they are about was not read.")
        else:
            said = (f"Of those {len(left)}, as they stand: about an entry your package holds with the code the published version has, citing only records you were given: {stand['same']}; "
                    f"about an entry whose code in your package is not the published version's: {len(stand['other'])}" + (f" ({_names(stand['other'])})" if stand["other"] else "")
                    + f"; about an entry your package does not hold: {len(stand['gone'])}" + (f" ({_names(stand['gone'])})" if stand["gone"] else "")
                    + f"; citing a record you were not given: {len(stand['not_given'])}" + (f" ({_names(stand['not_given'])})" if stand["not_given"] else ""))
            if stand.get("unread"):
                said += f"; about an entry whose code the host could not read: {len(stand['unread'])} ({_names(stand['unread'])})"
            lines.append(said + ".")
    if read.get("own"):
        lines.append(f"About {_names(list(read['own']))}, `scopes` also makes {'a claim' if len(read['own']) == 1 else 'claims'} that the published library does not make.")
    before = []
    for number, was in earlier:
        if not isinstance(was, Mapping) or was.get("published") != total:
            continue
        before.append(f"hand-over {number} " + (f"made {was['made_again']} of them again and held {len(was.get('notes_alone') or ())} in `notes` alone" if was.get("made_again") is not None
                                                else f"made {was.get('in_scopes')} of them in `scopes` (its package was not read)"))
    if before:
        lines.append("Of the same claims, " + "; ".join(before) + ".")
    lines = _fit(lines, PUBLISHED_CHARS, "line")
    lines.append(PUBLISHED_RULE)
    return lines


# ------------------------------------------------------------------------------------- the fields a refusal reads
class _Absent:
    """What stands for a key a hand-over does not hold, where the form of what it holds there is asked (:func:`held`)."""

    def __repr__(self) -> str:
        return "ABSENT"


ABSENT = _Absent()


def held(item: Any, key: Any) -> Any:
    """What ``item`` holds under ``key``; :data:`ABSENT` when it is no object or has no such key (which is not the same as holding null)."""
    return item[key] if isinstance(item, Mapping) and key in item else ABSENT


def form(value: Any) -> str:
    """The form of what a hand-over holds in one place, as JSON has it, with how much of it there is; never what it says."""
    if value is ABSENT:
        return "nothing (no such key)"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return "a whole number"
    if isinstance(value, float):
        return "a number"
    if isinstance(value, str):
        return "an empty string" if not value else "a string of white space alone" if not value.strip() else f"a string of {_count(len(value), 'character')}"
    if isinstance(value, Mapping):
        return "an empty object" if not value else f"an object with {_count(len(value), 'key')}"
    if isinstance(value, (list, tuple)):
        if not value:
            return "an empty list"
        kinds = {"string" if isinstance(one, str) else "object" if isinstance(one, Mapping) else "list" if isinstance(one, (list, tuple)) else "null" if one is None
                 else "number" if isinstance(one, (int, float)) and not isinstance(one, bool) else "other" for one in value}
        kind = kinds.pop() if len(kinds) == 1 else None
        return f"a list of {_count(len(value), kind)}" if kind in ("string", "object", "list", "number") else f"a list of {_count(len(value), 'item')}"
    return "a value of another kind"


def named(value: Any) -> str:
    """What a hand-over holds where one of a fixed set of names is asked: the name itself when it is a short string or a number (it is a name of the form, and no text), and otherwise its form."""
    if isinstance(value, str) and value.strip() and len(value) <= NAME_CHARS:
        return f"the string {_name(value)}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"the number {_name(value)}"
    return form(value)


class Told:
    """A value whose telling was made already (:func:`one_of`), which :func:`asked` keeps as it is."""

    def __init__(self, told: str) -> None:
        self.told = told


def one_of(value: Any) -> Told:
    """What a hand-over holds where one of a fixed set of names is asked, told by :func:`named`."""
    return Told(named(value))


def asked(facts: dict[str, Any] | None, refusal: str, make: Callable[[], Sequence[tuple[str, str, Any, bool]]]) -> None:
    """Put on record, for one refusal of a check of the form, what the check asked of each field it read and the form of what the hand-over holds there.

    ``facts``: the mapping the caller of the check keeps (None when the term does not hold: nothing is done). ``make`` returns one
    item for each requirement the refusal reads, in the order the check reads them: the path of the field in the hand-over's file,
    what was asked of it (one of the phrases of this module, or `one of [...]`), what the hand-over holds there (:func:`held`;
    a string that :func:`named` made already is kept as it is) and whether that met what was asked, computed by the comparison the
    check itself made. Only the form of a value is kept (:func:`form`), never the value.

    It is called after the refusal was made and decides nothing. Whatever goes wrong in it is kept as a count (``fields_not_read``)
    and stops nothing: the refusal stands as it was made.
    """
    if facts is None:
        return
    try:
        read = [{"path": str(path), "asked": str(wanted), "received": value.told if isinstance(value, Told) else form(value), "met": bool(met)} for path, wanted, value, met in make()]
    except Exception as error:      # noqa: BLE001 - what the host adds to a refusal that stands
        facts.setdefault("fields_not_read", []).append(safe(f"{type(error).__name__}: {error}")[:200])
        return
    if read:
        facts.setdefault("fields", []).append({"refusal": str(refusal), "asked": read})


def _fields_block(item: Mapping[str, Any]) -> str:
    """One refusal and the fields it read: the refusal (whole up to :data:`REFUSAL_CHARS`), then one line for each field, at most :data:`FIELD_LINES`; the rest are counted."""
    refusal = " ".join(safe(str(item.get("refusal"))).split())
    block = f"- {refusal if len(refusal) <= REFUSAL_CHARS else refusal[:REFUSAL_CHARS - 4].rstrip() + ' ...'}\n"
    read = [one for one in item.get("asked") or () if isinstance(one, Mapping)]
    for one in read[:FIELD_LINES]:
        block += f"   - {'Met' if one.get('met') else 'Not met'}: {_name(one.get('path'))}. Expected: {' '.join(safe(str(one.get('asked'))).split())}. Received: {' '.join(safe(str(one.get('received'))).split())}.\n"
    if len(read) > FIELD_LINES:
        left = read[FIELD_LINES:]
        block += f"   - and {_count(len(left), 'more field')} of this refusal, {sum(1 for one in left if not one.get('met'))} of them not met, in the host's record and not shown here\n"
    return block


def fields_lines(above: Sequence[Mapping[str, Any]] | None, ahead_: Sequence[Mapping[str, Any]] | None = None) -> str:
    """What the account tells of the fields the refusals read (:func:`asked`); empty when no check put any on record.

    ``above``: of the refusals the hand-over was refused for. ``ahead_``: of what the checks that come next find in the same files.
    Each refusal is told with its fields in the order the check read them, each as met or not met, with what was asked and the
    form of what the hand-over holds. The blocks stay within :data:`FIELDS_CHARS` together (the first is told whatever its size);
    from the first that does not fit on, the refusals are counted. No line says what to write in a field.
    """
    groups = [(head, [item for item in items or () if isinstance(item, Mapping) and item.get("asked")]) for head, items in ((FIELDS_ABOVE, above), (FIELDS_AHEAD, ahead_))]
    if not any(items for _, items in groups):
        return ""
    said, used, left = "", 0, 0
    for head, items in groups:
        told = ""
        for item in items:
            block = _fields_block(item)
            if left or (used and used + len(block) > FIELDS_CHARS):
                left += 1
                continue
            told += block
            used += len(block)
        if told:
            said += ("\n" if said else "") + head + told
    if left:
        said += f"- and the fields of {_count(left, 'more refusal')}, in the host's record and not shown here\n"
    return FIELDS_HEAD + FIELDS_INTRO + said


# ------------------------------------------------------------------------------------- what the next checks find
def ahead(check: Callable[[], Sequence[str]], checks: str = AHEAD_CHECKS) -> dict[str, Any]:
    """What the checks of the next stage refuse of a hand-over that an earlier stage refused; nothing when they cannot be made of it.

    ``check`` makes them and returns their refusals; ``checks`` names them, for the host's record. They were written for a hand-over
    whose form was taken, and one whose form was refused may hold what they cannot read: then nothing is told of them (``not_read``
    says why, for the host's record), and the hand-over is refused as it would have been. What is returned decides nothing.
    """
    try:
        found = [str(line) for line in check()]
    except Exception as error:      # noqa: BLE001 - whatever the checks cannot read of a hand-over that was refused already
        return {"checks": checks, "refusals": [], "not_read": safe(f"{type(error).__name__}: {error}")[:400]}
    return {"checks": checks, "refusals": found, "not_read": None}


def ahead_together(read: Sequence[Mapping[str, Any] | None]) -> dict[str, Any] | None:
    """What several stages that were read ahead found, as one record, in the order they are made; None when none was read ahead.

    ``refusals`` are those of every stage, the earlier stage first; ``checks`` names each stage that was read; ``not_read`` says
    of each stage that could not be read why; ``fields`` holds what the checks of the form put on record of the fields they read
    (:func:`asked`), where a stage was given a mapping for it.
    """
    read = [dict(item) for item in read if item is not None]
    if not read:
        return None
    not_read = [f"{item['checks']}: {item['not_read']}" if len(read) > 1 else str(item["not_read"]) for item in read if item.get("not_read")]
    return {"checks": "; ".join(str(item["checks"]) for item in read), "refusals": [line for item in read for line in item.get("refusals") or ()],
            "not_read": "; ".join(not_read)[:800] if not_read else None, "fields": [one for item in read for one in item.get("fields") or ()]}


# ------------------------------------------------------------------------------------- the host's own record of a refused hand-over
def kept_at(cycle: Path | str, session: str) -> Path:
    """Where the host keeps what it put on record of the refused hand-over of ``session``: a file of :data:`ACCOUNT_DIR`, which holds nothing else."""
    return Path(cycle) / ACCOUNT_DIR / f"{session}.json"


def keep(cycle: Path | str, session: str, told: Mapping[str, Any]) -> Path:
    """Write the host's record of a refused hand-over so that a reader finds the whole of it or none of it.

    The record is written under another name in the same directory, put on the disk, and renamed. It is plain ASCII: what a
    hand-over gives that is no text is kept by its escape.
    """
    path = kept_at(cycle, session)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(temporary, "w", encoding="ascii") as stream:
            stream.write(json.dumps(told, indent=1, sort_keys=True, ensure_ascii=True))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return path


def kept(cycle: Path | str, session: str) -> tuple[dict[str, Any] | None, str | None]:
    """The host's record of the refused hand-over of ``session``, and why it could not be read; both None where there is none.

    A hand-over that was refused before the term held has none. One that is there and is not what :func:`keep` writes (it is cut
    short, it is no JSON object, it is of another session) is not read: the session that corrects the hand-over is then told of
    it with its refusals alone, and the reason goes to the cycle's record.
    """
    path = kept_at(cycle, session)
    if not path.is_file():
        return None, None
    try:
        told = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return None, safe(f"{path.name} cannot be read: {type(error).__name__}: {error}")[:400]
    if (not isinstance(told, dict) or told.get("session") != session or not isinstance(told.get("together") or [], list) or not isinstance(told.get("ahead") or {}, dict)
            or not isinstance(told.get("published") or {}, dict) or not isinstance(told.get("fields") or [], list)):
        return None, f"{path.name} is not the record of that hand-over the host writes"
    return told, None


# ------------------------------------------------------------------------------------- the hand-overs of one correction
def sequence(entries: Sequence[Mapping[str, Any]], corrects: str | None) -> list[str]:
    """The sessions of one correction up to ``corrects``, oldest first: the hand-overs of the Curator the host refused one after another.

    ``entries``: the record of one cycle (:class:`friday_agent.learning_cycle.CycleLog`). A session belongs to the correction when the
    host refused its hand-over (``curation_refused``) and the session that corrected it is the next of the chain (``corrects`` of the
    line that opened that session). The chain ends at the first session that corrected nothing, and at one whose hand-over was not
    refused that way: a hand-over that was taken, or one of which the cases of the checks alone were to be corrected
    (``starts_flagged``), ends the correction before it. Empty when ``corrects`` names no refused hand-over of the Curator.
    """
    refused = {entry.get("session") for entry in entries if entry.get("step") == "curation_refused"}
    corrected = {entry.get("session"): entry.get("corrects") for entry in entries if entry.get("step") == "trigger" and entry.get("role") == ROLE}
    chain: list[str] = []
    current = corrects
    while isinstance(current, str) and current in refused and current not in chain:
        chain.append(current)
        current = corrected.get(current)
    return chain[::-1]


def files(directory: Path | str) -> dict[str, str]:
    """The files of a hand-over as the host keeps it, each with the digest of its bytes; empty when the directory is not there."""
    base = Path(directory)
    if not base.is_dir():
        return {}
    return {path.relative_to(base).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(base.rglob("*")) if path.is_file() and not path.is_symlink()}


def _listed(names: Sequence[str]) -> str:
    shown = [_name(name) for name in names[:SHOWN_NAMES]]
    if len(names) > SHOWN_NAMES:
        shown.append(f"{len(names) - SHOWN_NAMES} more")
    return ", ".join(shown[:-1]) + (" and " if len(shown) > 1 else "") + shown[-1]


def _numbers(numbers: Sequence[int]) -> str:
    told = [str(number) for number in numbers]
    return ", ".join(told[:-1]) + (" and " if len(told) > 1 else "") + told[-1]


def file_lines(kept_files: Sequence[Mapping[str, str]]) -> list[str]:
    """What stands in the files of the last hand-over of a correction against the ones before it: what changed since the one before, and which files are an earlier hand-over's again.

    ``kept_files``: the files of each hand-over (:func:`files`), oldest first. Only bytes are compared. Nothing is told when the files of
    the last two are not both on record.
    """
    if len(kept_files) < 2 or not kept_files[-1] or not kept_files[-2]:
        return []
    last, before, n = kept_files[-1], kept_files[-2], len(kept_files)
    changed = sorted(name for name in last if name in before and before[name] != last[name])
    added, removed = sorted(set(last) - set(before)), sorted(set(before) - set(last))
    same = sum(1 for name in last if before.get(name) == last[name])
    said = []
    if changed:
        said.append(f"{_listed(changed)} changed")
    if added:
        said.append(f"{_listed(added)} {'is' if len(added) == 1 else 'are'} new")
    if removed:
        said.append(f"{_listed(removed)} {'is' if len(removed) == 1 else 'are'} gone")
    lines = [f"From hand-over {n - 1} to hand-over {n}: " + ("; ".join(said) if said else "no file changed") + f"; {_count(same, 'file')} {'is' if same == 1 else 'are'} byte for byte the same."]
    # A file that is not what the hand-over before held, and is what an earlier one held.
    again: dict[tuple[int, ...], list[str]] = {}
    for name in sorted(last):
        if before.get(name) == last[name]:
            continue
        earlier = tuple(index + 1 for index, held in enumerate(kept_files[:-2]) if held.get(name) == last[name])
        if earlier:
            again.setdefault(earlier, []).append(name)
    for earlier, names in sorted(again.items())[:SHOWN_PAIRS]:
        lines.append(f"In hand-over {n}, {_listed(names)} {'is' if len(names) == 1 else 'are'} again, byte for byte, what hand-over{'s' if len(earlier) > 1 else ''} {_numbers(earlier)} held.")
    return lines


def _history(hand_overs: Sequence[Mapping[str, Any]]) -> str:
    """What the hand-overs of a correction before the last were refused for, within :data:`HISTORY_CHARS`.

    Hand-overs that were refused for the same, word for word, are told together and once. Each such list is told by its kinds
    (:func:`grouped`) within :data:`HAND_OVER_CHARS`; where all of them do not stay within the bound of the part, the later
    hand-overs are told first and of the earlier ones the number of their refusals is told. They are listed oldest first.
    """
    n = len(hand_overs)
    lists: dict[tuple[str, ...], list[int]] = {}
    for index, item in enumerate(hand_overs):
        lists.setdefault(tuple(_line(line) for line in item.get("refusals") or ()), []).append(index + 1)
    earlier = {refusals: [number for number in numbers if number < n] for refusals, numbers in lists.items()}
    earlier = {refusals: numbers for refusals, numbers in earlier.items() if numbers}
    told: dict[tuple[str, ...], str] = {}
    left = HISTORY_CHARS
    for refusals, numbers in sorted(earlier.items(), key=lambda item: -item[1][-1]):       # the later hand-overs first, while there is room
        if not refusals:
            told[refusals] = "   - (no refusal of it is on record)\n"
        elif left >= LINE_CHARS // 3 or not told:
            told[refusals] = "".join(grouped(refusals, min(HAND_OVER_CHARS, left), indent="   ", what="refusal"))
        else:
            told[refusals] = f"   - {_count(len(refusals), 'refusal')}, in the host's record and not told here\n"
        left -= len(told[refusals])
    said = HISTORY_HEAD + HISTORY_BEFORE.format(n=n)
    for refusals, numbers in sorted(earlier.items(), key=lambda item: item[1][0]):
        said += f"- Hand-over{'s' if len(numbers) > 1 else ''} {_numbers(numbers)}:\n" + told[refusals]
    same = [number for number in lists.get(tuple(_line(line) for line in hand_overs[-1].get("refusals") or ()), ()) if number < n]
    said += "\n" + HISTORY_LAST.format(n=n) + (f"; word for word it is what hand-over{'s' if len(same) > 1 else ''} {_numbers(same)} {'were' if len(same) > 1 else 'was'} refused for" if same else "") + ".\n\n"
    compared = file_lines([dict(item.get("files") or {}) for item in hand_overs])
    return said + "".join(f"{line}\n" for line in compared) + ("\n" if compared else "") + HISTORY_AFTER


def account(hand_overs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The account a correcting session is given and what it is made of: ``text`` (None when the host has nothing to add to the refusals), ``parts`` and the numbers of what was read ahead.

    ``hand_overs``: the hand-overs of the correction, oldest first, the last being the one the session is given back. Of each:
    ``refusals`` (what it was refused for, as its session was told), ``files`` (:func:`files`) and, of the last, ``account``
    (what the host put on record when it refused it: ``together``, the lines of :func:`together`; ``ahead``, what :func:`ahead`
    returned). A hand-over that was refused before the term held has no account, and is told with its refusals alone.

    Five parts, each there only when it has something to tell: what the refusals of the last hand-over read together, what the
    next checks find in the same files, the fields the refusals and those findings read, one by one (``fields`` of its ``account``
    and of what was read ahead, :func:`asked`), what the hand-over does with the claims of scope the published library makes
    (``published`` of its ``account``, :func:`published_claims`; with what the hand-overs before it did with the same claims), and
    what the hand-overs before it were refused for. Each stays within a bound of its own, and the whole within :data:`SECTION_CHARS`.
    """
    if not hand_overs:
        return {"text": None, "parts": [], "ahead_found": 0}
    last = dict(hand_overs[-1].get("account") or {})
    parts: dict[str, str] = {}
    read_together = [safe(str(line)) for line in last.get("together") or ()]
    if read_together:
        parts["together"] = TOGETHER_HEAD + "".join(f"- {line}\n" for line in read_together)
    found = [str(line) for line in (last.get("ahead") or {}).get("refusals") or ()]
    if found:
        kinds = len({_BETWEEN.sub("``", _line(line)) for line in found})
        parts["ahead"] = (AHEAD_HEAD + AHEAD_BEFORE.format(found=_count(len(found), "thing") + (f" of {kinds} kinds" if 1 < kinds < len(found) else ""))
                          + "".join(grouped(found, AHEAD_CHARS)) + AHEAD_AFTER)
    read_fields = fields_lines(last.get("fields"), (last.get("ahead") or {}).get("fields"))
    if read_fields:
        parts["fields"] = read_fields
    read = last.get("published")
    if published_told(read):
        earlier = [(index + 1, (item.get("account") or {}).get("published")) for index, item in enumerate(hand_overs[:-1])]
        parts["published"] = PUBLISHED_HEAD + "".join(f"- {safe(line)}\n" for line in published_lines(read, earlier))
    if len(hand_overs) > 1:
        parts["history"] = _history(hand_overs)
    if not parts:
        return {"text": None, "parts": [], "ahead_found": len(found)}
    text_ = safe(HEADING + INTRO + "\n" + "\n".join(parts.values()))
    if len(text_) > SECTION_CHARS:
        text_ = text_[:SECTION_CHARS].rstrip() + CUT.format(left=len(text_) - SECTION_CHARS)
    return {"text": text_, "parts": list(parts), "ahead_found": len(found)}


def text(hand_overs: Sequence[Mapping[str, Any]]) -> str | None:
    """The account a correcting session is given, as one section of its task; None when the host has nothing to add to the refusals (:func:`account`)."""
    return account(hand_overs)["text"]


def curator_text(text_: str, account_: str) -> tuple[str, tuple[int, int]]:
    """The task of a session that corrects a refused hand-over, with the account after the refusals, and the lines of the task the account is; refused for a task that tells no refusal."""
    from friday_agent import cycle_five

    count = text_.count(cycle_five.REFUSED_OLD)
    if count != 1:
        raise ValueError(f"the task of a Curator that corrects a refused hand-over tells the refusals once: the text holds {count} times what a correcting session is told of them")
    before = text_.rstrip("\n") + "\n\n"
    whole = before + account_
    return whole, (before.count("\n") + 1, whole.rstrip("\n").count("\n") + 1)


def told_record(hand_overs: Sequence[Mapping[str, Any]], made: Mapping[str, Any] | None) -> dict[str, Any]:
    """What the record of a session keeps of the account that was made for it: the hand-overs it tells of, its parts, its size and its digest.

    ``given`` is true when there is a text to add to the task. Whether it was added is settled where the task is written
    (:func:`friday_agent.learning_cycle.prepare_curator`), which sets ``given`` again and, when it was, ``lines``.
    """
    account_ = (made or {}).get("text")
    return {"term": TERM, "format": FORMAT, "hand_overs": [str(item.get("session")) for item in hand_overs], "given": account_ is not None, "parts": list((made or {}).get("parts") or ()),
            "ahead_found": int((made or {}).get("ahead_found") or 0), "bytes": len((account_ or "").encode("utf-8")),
            "sha256": hashlib.sha256(account_.encode("utf-8")).hexdigest() if account_ is not None else None, "texts_sha256": texts_sha256()}


# ------------------------------------------------------------------------------------- what a later analysis reads
def shown_record(reads: Mapping[str, Any] | None, lines: Sequence[int]) -> dict[str, Any]:
    """Whether a session was shown the account at the end of its task, as far as its stream says.

    ``reads``: what the session was shown of its workspace (:func:`friday_agent.look_evidence.shown`), or None where it left no
    stream. ``lines``: the first and the last line of ``task.md`` that are the account. ``shown`` is true when a `Read` of the
    task returned at least one of those lines, false when the stream shows none of them, and None where no stream says; ``whole``
    when every one of them came back. A line a search printed counts as shown. What a session made of what it was shown is not
    read here.
    """
    first, last = int(lines[0]), int(lines[1])
    if reads is None:
        return {"shown": None, "whole": None, "lines": [first, last], "lines_shown": None, "why": "the session left no stream"}
    seen: set[int] = set()
    spans = list((reads.get("read") or {}).get("task.md") or ())
    for low, high in spans:
        seen.update(range(max(int(low), first), min(int(high), last) + 1))
    for search in reads.get("searched") or ():
        if not search.get("content"):
            continue
        for row in str(search.get("result") or "").splitlines():
            rest = row if search.get("path") == "task.md" else next((row[len(prefix) + 1:] for prefix in ("task.md", "/work/task.md") if row.startswith(prefix) and row[len(prefix):len(prefix) + 1] in (":", "-")), None)
            number = re.match(r"(\d+)[:\-]", rest) if rest is not None else None
            if number and first <= int(number.group(1)) <= last:
                seen.add(int(number.group(1)))
    return {"shown": bool(seen), "whole": len(seen) == last - first + 1, "lines": [first, last], "lines_shown": len(seen), "reads_of_the_task": len(spans)}


def sessions_given(entries: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """By session, what the record of a cycle says of the account that session was given: the rule by which a session counts as one that was given additional feedback.

    A session counts when the record holds the line :data:`GIVEN` for it, and only then: the line is written when an account was
    added to its task, with its size and digest. A line :data:`NOT_GIVEN` says the term held and nothing was added, and is no
    such session. ``shown`` is what the line :data:`SHOWN` says of it, or None where there is none.
    """
    shown = {entry.get("session"): entry.get("shown") for entry in entries if entry.get("step") == SHOWN}
    return {str(entry["session"]): {"bytes": entry.get("bytes"), "sha256": entry.get("sha256"), "parts": entry.get("parts"), "hand_overs": entry.get("hand_overs"), "shown": shown.get(entry["session"])}
            for entry in entries if entry.get("step") == GIVEN and entry.get("session") is not None}
