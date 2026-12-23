"""The options of track E (`library.*`). Each defaults to the Friday 1.0 rule; see :mod:`friday_one.methods`."""

from __future__ import annotations

from friday_one.methods import Option

OPTIONS: list[Option] = [
    Option(
        name="library.initial.evidence", default="provenance", changes="conditions", allowed=("provenance", "code_only"), objectives=(3,),
        allowed_told="'provenance' or 'code_only' ('counted' is declared and not built)",
        summary="What of the source campaign's history comes with the library a campaign begins with (`library.initial`; without it the option changes nothing). Under both values it counts for "
                "no state, no gate, no release decision and no planner estimate: every entry is provisional until this campaign shows it. What a role can read of an entry: `provenance`: its code, "
                "signature and contract, and in words what was observed in that campaign, named: its state and label there, its scope sentences, and for the Curator its rows and counters. "
                "`code_only`: its code, signature and contract, and nothing of a state, a scope, a run, a task or a campaign it comes from. The difference between the two is what is known of "
                "where the code works, apart from the code. `counted` (not built, refused): the source's rows of the same version count as this campaign's own.",
        costs="none of its own; a carried entry has to be shown again here before it is verified",
    ),
    Option(
        name="library.retrieval", default="words", changes="method", allowed=("words", "structured"), objectives=(1, 3), recommended="structured",
        summary="How a session reads the library. `words`: the 1.0 tools (a paged index, a search for entries that hold every word, one card, the whole code an entry reaches). "
                "`structured`: a ranked search over descriptions and code that can ask for needs, effects, objects, callers and callees; an index that describes the documented entries "
                "and names the others; several cards in one answer, with callers, callees and the runs of the card's version; an entry's own code first. A pure function of the query and the release.",
        costs="fewer tokens and calls to read a library; no episodes",
    ),
    Option(
        name="library.overlaps", default="none", changes="method", allowed=("none", "on_request"), objectives=(1,), recommended="on_request",
        summary="With `on_request` the Curator has one more tool to read the library with: the pairs of entries whose code is the same, the same but for values written into it, or similar. "
                "It joins, ranks and hides nothing; what becomes of a pair is the Curator's to decide and a gate's to show.",
        costs="the tokens of a call and its answer when the Curator asks; no episodes",
    ),
    Option(
        name="library.final_control", default="none", changes="conditions", allowed=("none", "changed"), objectives=(3,), recommended="changed",
        summary="With `changed`, a final program whose library code is no longer the code it was adopted with (or that cannot be linked with the final library) "
                "is also run as it was adopted, from the same starts: what the library's evolution did to earlier programs, reported apart from the final evaluation.",
        costs="as many episodes as the final evaluation has starts, for each such program; no tokens",
    ),
    Option(
        name="library.handed", default="live", changes="method", also_changes=("conditions",), allowed=("live", "pinned"), objectives=(2, 3),
        summary="With which numbers of a shared skill's evidence (the runs for and against each of its conditions and effects, which the planner weighs a step by) the official program of a "
                "settled task is run at the final verification; the checkpoints link by the same rule. `live`: a program that takes anything from the library is linked with the final library "
                "and runs with the numbers of that one, also where nothing it takes changed but the numbers. `pinned`: where nothing it takes changed, by the static check of its fit, the "
                "adopted bundle itself is run, as it was verified; where something changed, or the program can reach names it does not write out, it is linked as under `live`, and the Host's "
                "record names each number that moved: entry, version, the pair before and after. Under `pinned` later evidence about a shared skill no longer reaches earlier programs at the "
                "final verification; under `live` it does, unverified and unnamed. Nothing changes inside a task under either value, and no role is told of it. `pinned` is refused together with "
                "`evidence.handed_at: run`, under which the Host composes the numbers at the start of every formal run, the final ones among them. No value is proposed: that is the PI's to say.",
        costs="none: no run and no token",
    ),
]
