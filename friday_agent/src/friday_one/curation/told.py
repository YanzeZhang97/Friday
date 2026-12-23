"""What a Curator session reads that depends on the campaign's options: every such sentence, in one place (Friday 1.0.1).

The texts of Friday 1.0 are the base: ``docs/curator_system.md`` and the descriptions of the tools
(:data:`friday_one.curation.tools.TOOLS`). A campaign that sets no option reads exactly those, byte for byte. An
option set away from its default adds sentences to a rule, replaces a rule's text, or replaces what a tool says of
itself; nothing else of a text changes.

Every text here is **a function of the options and of nothing else**: the functions below take the values of the
options and no store, no task, no record. A text therefore cannot hold a name of a campaign's candidate, skill, task
or pair, and a test shows it of every combination of values (``tests/unit/test_one_curator_told.py``). The sentences
are procedural and constant: they say how the Host answers, never what should be found.

- :data:`ADDED`: ``{(option, value): {rule: sentence}}``, appended to the numbered rule;
- :func:`rule_15`: the rule on what the Host's tools name by themselves, which two options change together;
- :data:`LIBRARY_ADDED`: ``{(option, value): sentence}``, appended to rule 15 where a tool of the library answers otherwise;
- :data:`TOOL_ADDED`: ``{(option, value): {tool: sentence}}``, appended to a tool's description;
- :data:`TOOL_TOLD`: ``{(option, value): {tool: description}}``, in the place of a tool's description;
- :data:`ANSWERS`: what the Host says of a call that outlasts its client's wait, under no option (:func:`answer`);
- :func:`system_text`, :func:`tool_description`: the composition; :func:`texts`: all of it, for a test.

Another track that builds an option of the Curator adds its sentences to these tables, each under its option.
"""

from __future__ import annotations

import re
import textwrap
from collections.abc import Mapping
from typing import Any

WIDTH = 118  # the longest line of docs/curator_system.md
_RULE = re.compile(r"^(\d+)\. ", re.MULTILINE)

# A campaign that begins with another campaign's library (track G's mode; ``library.initial`` of a campaign.json), where
# what was observed there is shown as provenance. Under ``code_only`` no word of the source campaign is shown, and this
# sentence is not either.
CARRIED_OPTION, CARRIED_VALUE, CARRIED_RULE = "library.initial.evidence", "provenance", 8
CARRIED = ("An entry the campaign began with shows in `ledger` what was observed in the campaign it comes from. None of that counts here and none of it can be cited: "
           "the entry is provisional until runs of this campaign show it.")
# And of the marks of rule 12: the card of such an entry gives a sentence that was shown there a mark of its own.
CARRIED_MARK_RULE, CARRIED_MARK = 12, "A sentence that came with an entry and was shown in the campaign the entry comes from is marked as shown in that campaign."

# Track Q's question of the Curator (``inquiry.question``; the tool `inquire` exists only under it), in its wording. The sentences continue rule 15:
# a question is asked of the host's tools and answered from the records. The two numbers are those of ``friday_one.inquiry`` (this file imports
# nothing; a test of that track holds them equal).
INQUIRE_OPTION, INQUIRE_TOOL, INQUIRE_RULE = "inquiry.question", "inquire", 15
INQUIRE = ("`inquire` asks the host one question about an entry: whether a condition it relies on holds, whether an effect it predicts comes, whether a run "
           "counts against it, or how far its scope reaches. Name the decision the answer bears on (the abstraction, its publication, its verification, its "
           "scope), what you will do if it holds, what you will do if it fails, and which of the two you will do if it stays open. A question whose two "
           "answers lead to the same act is not taken. {how} An answer is not evidence for a label: what counts for a label is the gate's.")
INQUIRE_HOW = {
    "records": "The host answers from the runs on record and names them; it makes no run for it, and tells you when the records do not answer.",
    "investigate": ("The host answers from the runs on record and names them. Where they do not answer, and the task's frozen program has a valid run without a "
                    "sign from a start with a change of the scene that is on record, in which that change came as it was asked for, the host runs the copy that "
                    "uses the entry from that same start under that same change and tells you the two runs side by side. These runs are episodes of the "
                    "round: at most 4 a round, in at most 2 questions. A run in which the change did not come is told as such: it shows that the task was "
                    "completed without the change, not that the entry holds under it."),
}
INQUIRE_SAYS = {
    "records": ("One question about an entry whose answer would change what you do with it, answered by the Host from the runs on record, with the runs named. "
                "No run is made. Never evidence for a label."),
    "investigate": ("One question about an entry whose answer would change what you do with it, answered by the Host from the runs on record, with the runs "
                    "named; where they do not answer, by a run of the copy from a start with a change of the scene that is on record, beside the frozen "
                    "program's run from it. Never evidence for a label."),
}

# What the conditions and effects of the tasks' programs did in the planner's searches (``curator.planning_view``; the tool `history` exists only
# under it). The sentences of an independent reading of the design stand as it gave them; ``NOT_EXECUTED`` and ``TWO_VERSIONS`` stand in the
# answers too (:mod:`friday_one.curation.planning_view`).
PLANNING_OPTION, PLANNING_VALUE, HISTORY_TOOL = "curator.planning_view", "claims", "history"
NOT_EXECUTED = "A step that an excluding condition refuses is not executed, so no run shows what would have happened there."
TWO_VERSIONS = "Two versions may differ in more than the claim, also in how the facts it reads are observed."
HISTORY_OF = "`history` takes a claim unit: a condition or an effect a skill of `units` lists."
NO_CLAIM = "`{tool}` takes no claim unit: it answers about code. `show` gives a claim with the function it names."
NO_CLAIM_LIFTED = "`lift` takes a function or a skill. `show` gives a claim with the function it names."

ADDED: dict[tuple[str, Any], dict[int, str]] = {
    # The Actor track's sentences (mechanism M3, the planner-side replay), in its wording.
    ("curator.replay", "told"): {
        6: ("Before a gate, when you lift, edit or adapt, the host evaluates the conditions, predictions and candidates of the copy on the facts the task's "
            "own runs recorded and tells you where they read as the original's did and where not. Nothing is executed for it, it does not say whether a "
            "motion succeeds, and it is no evidence for a label. A required condition that fails wherever the original's held stops the gate before an "
            "episode is spent."),
    },
    # Mechanism M1 of track C's design: a shared skill is a schema over ports and parameters, and a task takes an instance of it.
    ("curator.skill_form", "ports"): {
        5: ("A skill is lifted as a schema where its code tells what it reads: its ports are the facts its functions read and predict by name, each with "
            "the form its code is known to read, and the copy of its program takes it with every port wired to the fact of that name. Another task takes "
            "it by saying which of its own facts each port is. You may make a constant of the entry a parameter: its code reads it by a name as it reads "
            "a fact, and the entry's catalog declares the name with its default and what it means. A parameter is a value, never code. Where the code "
            "does not tell what the skill reads, `lift` says so and the skill is lifted as it is."),
        8: ("A schema that two tasks take with other facts for its ports, or with other values of a parameter, is one version: what each ran with is "
            "on its rows."),
    },
    # Mechanism M5 of track C's design: an earlier decision comes back when a record changed, and what was listed is answered.
    ("curator.reopen", "events"): {
        10: ("Under `reopened` the worklist also brings back what an earlier round decided when a record was added since: a unit left in its task, when a "
             "function of the task just finished has the same code once names and constants are set aside; an entry, when two of its runs say otherwise "
             "of one statement under one binding and one of them is of this round. Each comes back in the round the record appears in, and a record "
             "added says nothing about what should be decided."),
    },
    ("curator.credit", "exercised"): {
        8: ("A copy in which a component only answers a call and issues no tool call, while it issues one in another copy of the same version, passes its "
            "gate and publishes the version as any other; its task is not one of the two until a copy there in which the component issues a tool call has "
            "passed. The same is read of a later task's own program."),
    },
    ("curator.source_copy", "adapted_when_shut"): {
        5: "An entry is tested in its source program through the calls that program makes: lift the unit whose calls the entry is to answer.",
    },
    ("curator.exploration", "floor"): {
        4: ("Of what the worklist lists by itself, the first function of each kind (a condition, prediction or check; another function) gets one "
            "disposition in the same four ways: that of its unit in the task just finished."),
    },
    **{(INQUIRE_OPTION, value): {INQUIRE_RULE: INQUIRE.format(how=how)} for value, how in INQUIRE_HOW.items()},
    (PLANNING_OPTION, PLANNING_VALUE): {
        3: "A hypothesis may have one claim unit or several as its subject.",
        14: "Nothing shown here says that anything should be found. Stating no hypothesis is a valid close of a round.",
        15: ("A skill lists its conditions and effects as claim units. Each has a line with two things whose counts are never added. The first is at how many searches the "
             "planner evaluated it, of those a step was taken from or the run ended with. The second is, for a condition, in how many of these searches, made again without it, "
             "the plan was another or none. For an effect it is what the planner read of its prediction where its skill is in the chosen sequence: in how many searches a "
             "condition of a later step that read it held on what was predicted and not on what was observed, in how many one held on what was observed already, in how many one "
             "was not asked on it, in how many the goal check read it, and in how many neither did; one search may stand under several of these. "
             f"{NOT_EXECUTED} `{HISTORY_TOOL}` gives, for one claim, the versions of the task's program in which it stood, each with the same two things. {TWO_VERSIONS}"),
    },
}
# Two tools of the library's own that an option adds or replaces do not answer as rule 15 says of the tools: each sentence says how it does.
# They stand apart from ADDED because they change one rule and go with every other option.
LIBRARY_ADDED: dict[tuple[str, Any], str] = {
    ("library.overlaps", "on_request"): "But `lib_overlaps`, asked without a name, names pairs of entries, and lists the most alike first.",
    ("library.retrieval", "structured"): "`lib_find`, however, lists the best matches first.",
}
TOOL_ADDED: dict[tuple[str, Any], dict[str, str]] = {
    ("curator.shown_ground", "resolved"): {
        "dispose": "A record of a shown ground is a run that executed the unit, a row of the ledger, or a run or a source (a unit, an entry, a copy) you opened in this round.",
    },
    ("curator.skill_form", "ports"): {
        "lift": "For a skill, `form` holds its schema (the ports with their forms), or why the code does not tell what it reads.",
        "edit_entry": "For a skill, `catalog` may declare under `schema` its parameters (a name, its default, what it means) and what a port means; the ports are read from the code again.",
        "adapt": "In `declaration`, the operation `register` of a schema says under `ports` which fact of the task each port is, and may set `parameters`.",
    },
    (PLANNING_OPTION, PLANNING_VALUE): {
        "units": ("A skill has under `claims` its conditions and effects in the order of its declaration, each a unit (`<task>:<skill>/condition/<name>`, "
                  "`<task>:<skill>/effect/<name>`) with its line over the valid runs of these files that no gate and no other experiment made and "
                  "whose start `runs` shows. Nothing is owed for one."),
        "show": "Of a claim unit: its element of the declaration and the function it names.",
        "state_hypothesis": "Where an anchor is a claim unit the host sets the kind.",
    },
    ("curator.failure_cause", "told"): {
        "run_gate": "Of the working starts a copy did not keep, `causes` holds how its runs ended and the step that was not done, as `run` shows them.",
    },
    ("curator.gate_end", "source_failed"): {
        "run_gate": "The source copy goes first; where it fails, the other copies are not started and are gated with the version whose source copy passes.",
        "final": "The source copy goes first; where it fails, the held-back starts of the other copies are not run.",
    },
    ("curator.gate_end", "raised"): {
        "run_gate": ("The source copy goes first; where it fails, the other copies are not started and are gated with the version whose source copy passes. A copy's working starts "
                     "end at a failed start whose runs raised the same exception, where the exception ended the program, its observation or its conclusion; the starts after "
                     "it are not run."),
        "final": "The source copy goes first; where it fails, the held-back starts of the other copies are not run.",
    },
    ("curator.gate_end", "failed"): {
        "run_gate": ("The source copy goes first; where it fails, the other copies are not started and are gated with the version whose source copy passes. A copy's working starts "
                     "end at its first failed start; the starts after it are not run."),
        "final": "The source copy goes first; where it fails, the held-back starts of the other copies are not run. The counts say how many starts of a copy were not run.",
    },
    ("curator.source_copy", "adapted_when_shut"): {
        "run_gate": ("Where the host has shown that no call of the source program's own copy fits the entry, `source` may name the adapted copy of the source task that stands in its "
                     "place. Its patch changes only the code the entry takes over, every call of the entry in it fits, and what it adds reaches a tool that moves the robot only "
                     "through the entry; where one of these is not shown, nothing runs and the answer names it."),
    },
    ("curator.candidates", "listed"): {"worklist": "Under `listed`: what the host lists by itself for the task just finished."},
    ("curator.candidates", "ranked"): {"worklist": "Under `listed`: what the host lists by itself for the task just finished."},
    ("curator.reopen", "events"): {"worklist": "Under `reopened`: what an earlier round decided and a record was added on since."},
    ("curator.exploration", "floor"): {"worklist": "What is owed then holds the first listed function of each kind.",
                                       "close_round": "It also asks for the disposition of the first listed function of each kind."},
}
TOOL_TOLD: dict[tuple[str, Any], dict[str, str]] = {
    ("curator.similarity", "structure"): {
        "similar_code": "Units and entries whose code is the one you name once names and constants are set aside, and those that share most of it, each with the share kept and the count of what "
                        "differs, in task order, paged. For a skill, also those of its functions that are elsewhere in the same form.",
        "compare": "Two units or entries you name: what one piece of code standing for both would keep, and what a caller would have to supply for it to be either: facts read (port), numbers, words, "
                   "other values, procedures called, and the statements only one side has.",
    },
    # A tool that exists only under its option has no description of 1.0: what it says of itself is its option's, for each value.
    **{(INQUIRE_OPTION, value): {INQUIRE_TOOL: says} for value, says in INQUIRE_SAYS.items()},
    (PLANNING_OPTION, PLANNING_VALUE): {
        HISTORY_TOOL: ("One claim unit (`ref`) over the versions of its task's program in which it stood, in the order of their first run. Of each version: its valid runs that no "
                       "gate and no other experiment made and whose start `runs` shows; at how many searches, of those a step was taken from or the run ended with, the planner evaluated the claim and how it answered, a candidate "
                       "counted at each place of a sequence where it was asked (`not predicted`: the function raised or gave no mapping of facts). Of a condition, those searches made again without it: at how "
                       "many the sequence chosen changed (or none was found), at how many it did not, and how many are undecided, because the search made again with the condition "
                       "does not give the recorded choice or the answer rests on what the record does not hold. Of an effect, the searches whose chosen sequence has its prediction, as "
                       "the planner recorded them and none made again: at how many a condition of a later step that read it held on what was predicted and not on what was observed, for "
                       "the same candidate, at how many one held on what was observed already, at how many one was not asked on it, at how many the goal check read the prediction, and "
                       "at how many neither did (what a candidate list or another effect read is not on record); one search may stand under several of these. Versions are joined by the "
                       "claim's name, and each row says whether its code, as a run of that version could execute it, and what it declares are the unit's or may not be; a claim that "
                       "was renamed begins anew."),
    },
}


# In every campaign: what the Host answers while a call that writes runs on (:mod:`friday_one.curation.long_calls`). ``{tool}``
# is the name of the tool that was called.
ANSWERS: dict[str, str] = {
    "running": ("The host is still running this call. Call `{tool}` again with the same arguments: that goes on with this call, starts nothing new, and gives the whole result "
                "once the call has ended."),
    "settled": "`by_task` holds what was settled since the last answer.",
    "busy": ("Not run: the host is still running your call of `{tool}` and takes no other until it has ended. Call `{tool}` again with the same arguments for its result."),
    "owed": ("Not run: your call of `{tool}` has ended and you have not been given its result. Call `{tool}` again with the same arguments: that gives the result and starts "
             "nothing."),
    "ended": "Your call of `{tool}` was still running when your turn ended. The host completed it; its result follows.",
}


def answer(which: str, tool: str) -> str:
    return ANSWERS[which].format(tool=tool)


# The options rule 15 is written from, each with its values other than the default.
RULE_15_OPTIONS: dict[str, tuple[Any, ...]] = {"curator.candidates": ("listed", "ranked"), "curator.reopen": ("events",), "curator.library_use": ("shown",)}
LISTED_ORDER = {"listed": "in the order of the records", "ranked": "in the order of the number of tasks against the least cost of a test, the most first"}
RULE_15_HEAD = "**The host's tools answer what you ask** about the units, programs, runs and entries of this campaign, and list what they find in the order of the tasks."
SKILLS_ORDER = {"listed": "in the order of the tasks", "ranked": "the one with the most such functions first"}
RULE_15_LISTED = ("By itself the host lists two things, in the worklist, for the task just finished. The functions whose code a function of another task shares "
                  "once names and constants are set aside and that no entry holds, each with its units, the number of tasks, what differs and the least a "
                  "test would cost, {order}; where the list is long it says how many more there are. And under `skills` the skills of which two such "
                  "functions at least are functions of one skill of another task, each with that skill and, by the parts of a skill, the functions the two "
                  "have in common, {skills_order}. Both are computed from the code and the records and say nothing about what should be tested.")
# Beside a list alone (``curator.library_use: shown`` where nothing is listed changes no sentence): the column of a listed function.
RULE_15_USED = ("A listed function whose code in the task just finished is like an entry of the library its program was written under also has `library_use`, read by the host "
                "from the code and the runs: that entry, the share of code the two have in common, the parts that differ (the entry's value first, then the program's) and "
                "the runs in which such a part ran.")
RULE_15_EVENTS = "What rule 10 brings back the host names by itself too, and it says no more than that a record was added."
RULE_15_END = "Otherwise the tools name no candidate and no pair by themselves."


def rule_15(options: Mapping[str, Any]) -> str | None:
    """The text of rule 15 under these options; None for the text of Friday 1.0. Rule 15 of 1.0 says that the tools name
    no candidate and no pair by themselves: under an option by which the Host lists or brings back something, the
    rule says exactly what, and that nothing else is named."""
    how, reopen = options.get("curator.candidates"), options.get("curator.reopen")
    listed = isinstance(how, str) and how in LISTED_ORDER
    events = isinstance(reopen, str) and reopen == "events"
    if not listed and not events:
        return None
    used = listed and options.get("curator.library_use") == "shown"
    return " ".join([RULE_15_HEAD, *([RULE_15_LISTED.format(order=LISTED_ORDER[how], skills_order=SKILLS_ORDER[how])] if listed else []), *([RULE_15_USED] if used else []),
                     *([RULE_15_EVENTS] if events else []), RULE_15_END])


# A value that acts only beside a value of another option: its sentences are read only then (a floor under what is
# listed, where nothing is listed, asks for nothing and says nothing).
BESIDE: dict[tuple[str, Any], tuple[str, tuple[Any, ...]]] = {("curator.exploration", "floor"): ("curator.candidates", ("listed", "ranked"))}


def _set(options: Mapping[str, Any], table: Mapping[tuple[str, Any], Any]) -> list[Any]:
    """The entries of a table whose option has its value (and, for a value that acts only beside another option's, where
    that one has one of its values), in the order of the table."""
    found = []
    for (option, value), told in table.items():
        if option in options and options[option] == value and type(options[option]) is type(value):
            beside = BESIDE.get((option, value))
            if beside is None or (isinstance(options.get(beside[0]), str) and options.get(beside[0]) in beside[1]):
                found.append(told)
    return found


def _spans(base: str) -> dict[int, tuple[int, int]]:
    """Where each numbered rule of the base text begins and ends (its lines, the last newline included)."""
    heads = list(_RULE.finditer(base))
    spans = {}
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else base.index("\n\n", head.start()) + 1
        spans[int(head.group(1))] = (head.start(), end)
    return spans


def _written(number: int, text: str) -> str:
    head = f"{number}. "
    return textwrap.fill(" ".join(text.split()), width=WIDTH, initial_indent=head, subsequent_indent=" " * len(head), break_long_words=False, break_on_hyphens=False) + "\n"


def changes(options: Mapping[str, Any], *, carried: bool = False) -> dict[int, dict[str, Any]]:
    """What these options change in the numbered rules: ``{rule: {"added": [sentences], "text": the rule's new text or
    None}}``. ``carried``: the campaign began with another campaign's library."""
    found: dict[int, dict[str, Any]] = {}
    for sentence in _set(options, LIBRARY_ADDED):
        found.setdefault(15, {"added": [], "text": None})["added"].append(sentence)
    for told in _set(options, ADDED):
        for number, sentence in told.items():
            found.setdefault(number, {"added": [], "text": None})["added"].append(sentence)
    if carried and options.get(CARRIED_OPTION) == CARRIED_VALUE:
        for number, sentence in ((CARRIED_RULE, CARRIED), (CARRIED_MARK_RULE, CARRIED_MARK)):
            found.setdefault(number, {"added": [], "text": None})["added"].append(sentence)
    last = rule_15(options)
    if last is not None:
        found.setdefault(15, {"added": [], "text": None})["text"] = last
    return found


def system_text(base: str, options: Mapping[str, Any] | None = None, *, carried: bool = False) -> str:
    """The Curator's system text for a campaign with these options: ``base`` itself when they change nothing; else
    ``base`` with each changed rule written anew (its text, then the sentences added to it) and every other line as it
    was."""
    found = changes(options or {}, carried=carried)
    if not found:
        return base
    spans = _spans(base)
    text = base
    for number in sorted(found, reverse=True):  # from the end, so that the places before it stay
        start, end = spans[number]
        body = found[number]["text"] or " ".join(text[start:end].split()).split(" ", 1)[1]
        text = text[:start] + _written(number, " ".join([body, *found[number]["added"]])) + text[end:]
    return text


def tool_description(name: str, base: str, options: Mapping[str, Any] | None = None) -> str:
    """What a tool says of itself under these options: its 1.0 description, or the one an option puts in its place, and
    the sentences options add to it."""
    options = options or {}
    replaced = [told[name] for told in _set(options, TOOL_TOLD) if name in told]
    text = replaced[-1] if replaced else base
    return " ".join([text, *[told[name] for told in _set(options, TOOL_ADDED) if name in told]])


def texts(base: str, tools: Mapping[str, str], options: Mapping[str, Any] | None = None, *, carried: bool = False) -> dict[str, str]:
    """Every constant text a session of a campaign with these options reads: ``system`` and one for each tool."""
    return {"system": system_text(base, options, carried=carried), **{f"tool:{name}": tool_description(name, text, options) for name, text in tools.items()}}
