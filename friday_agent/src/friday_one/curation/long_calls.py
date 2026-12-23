"""A Curator call that writes and lasts longer than its client waits: its answer still arrives (Friday 1.0.1).

A gate runs episodes, so a call of it can last longer than the client of the session waits for any call
(``MCP_TOOL_TIMEOUT``, :func:`friday_one.sessions.run_turn`: the campaign's ``inline_wait_s`` and two minutes). In 1.0 the
client then gave the call up and its answer was dropped, while the Host went on; every other call waited behind it, to be
given up in its turn; the same call made again started the work a second time; and a turn that ended meanwhile was
followed by the next turn, the phase after the session and the release while the gate still wrote the store.

:class:`LongCalls` holds the one writing call of the round that has no answer yet. Its work runs on a thread of its own:

- it ends within ``wait_s``: its answer, as in 1.0, and the calls that waited behind it are taken as in 1.0;
- it does not: the call is answered with what has been settled since the last answer and the words that it still runs
  (:data:`friday_one.curation.told.ANSWERS`). **The same call again** (the same tool, the same arguments in canonical form)
  goes on with it and starts nothing, and gives the whole answer once the work has ended. Any other call is refused at
  once while it runs, reading ones too: the store is being written, and what a phase has not settled is not to be read;
- when it has ended and its answer was not given, another call that writes is refused until it is: otherwise the same call
  made after an edit would be given the answer of the version before the edit;
- once given, the same call is a new call, as in 1.0.

The wait is counted from when the client asked, so that a call that waited behind others is answered in time too. An
answer whose client is gone counts as not given. What a part holds is the reports of the working starts of copies, as the
whole answer holds them (:meth:`friday_one.curation.gate.Gate.open` tells each when it is settled); no other work tells parts.
"""

from __future__ import annotations

import dataclasses
import json
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from friday_one.curation import told as texts
from friday_one.curation.copies_told import joined

SLACK_S = 60.0  # a call that waited behind others is answered at the latest this long after ``wait_s`` from its asking; the client waits twice as long
SLICE_S = 0.25  # how often a wait reads whether its client is gone
RUNNING = "running"  # ``outcome`` of an answer given while the work still runs


@dataclasses.dataclass(eq=False)
class Work:
    """One call that writes: from its start until its answer was given."""

    tool: str
    key: str
    number: int  # of its Host step (``curate:call:<n>``)
    done: threading.Event = dataclasses.field(default_factory=threading.Event)
    text: str | None = None
    raised: BaseException | None = None
    parts: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    told: int = 0  # how many parts an answer that was given held
    waited_s: float = 0.0  # of its wait at the GPU gate, what is noted already

    @property
    def running(self) -> bool:
        return not self.done.is_set()

    def ended(self) -> str:
        """Its whole answer as a text, a refusal and a failure too; what ends a process is raised."""
        if self.raised is None:
            return str(self.text)
        if not isinstance(self.raised, Exception):
            raise self.raised
        sentence = getattr(self.raised, "sentence", None)
        return f"(refused) {sentence}" if sentence is not None else f"The tool {self.tool!r} failed: {type(self.raised).__name__}: {self.raised}"


def canonical(tool: str, arguments: Mapping[str, Any]) -> str:
    return json.dumps([tool, arguments], sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=repr)


class LongCalls:
    """The writing call of a round that has no answer yet, if any. ``wait_s``: how long a call waits for its work.
    ``gpu_wait()``: what the runs of the call now in work have waited at the GPU gate (noted on the lines of the calls)."""

    def __init__(self, wait_s: float, *, gpu_wait: Callable[[], float] = lambda: 0.0, clock: Callable[[], float] = time.time) -> None:
        self.wait_s, self._gpu_wait, self._clock = float(wait_s), gpu_wait, clock
        self._work: Work | None = None

    # ------------------------------------------------------------------ the calls of a session
    def answer(self, tool: str, arguments: Mapping[str, Any], call: Any, begin: Callable[[], tuple[int, Callable[[], str]]]) -> str:
        """The answer of a call that writes. ``begin()``: the number of its Host step and its work, asked only when it starts."""
        from friday_one.channel import Refusal

        key, work = canonical(tool, arguments), self._work
        if work is not None and work.key != key:
            self._note(call, unanswered=work.number)
            raise Refusal(texts.answer("busy" if work.running else "owed", work.tool), spent=False)
        if work is None:
            number, run = begin()
            work = self._work = Work(tool, key, number)
            threading.Thread(target=self._run, args=(work, run), name=f"curator-call-{number}", daemon=True).start()
        since_asked = max(0.0, self._clock() - float(getattr(call, "started", self._clock())))
        until = time.monotonic() + max(0.0, min(self.wait_s, self.wait_s + SLACK_S - since_asked))
        cancelled = getattr(call, "cancelled", None)
        gone = lambda: cancelled is not None and cancelled.is_set()  # noqa: E731
        while not work.done.wait(max(0.0, min(SLICE_S, until - time.monotonic()))) and time.monotonic() < until and not gone():
            pass
        ended = not work.running
        waited = self._gpu_wait() - work.waited_s
        if waited > 0:
            work.waited_s += waited
            self._note(call, gpu_wait_s=round(waited, 3))
        if gone() or not ended:
            self._note(call, unanswered=work.number)
        if not ended:
            return self._so_far(work, given=not gone())
        if not gone():
            self._work = None
        if work.raised is not None:
            raise work.raised
        return str(work.text)

    def reading(self, handler: Callable[..., Any]) -> Callable[..., Any]:
        """A tool that writes nothing: refused while a writing call that outlasted its wait still runs."""
        def read(arguments: dict[str, Any], call: Any) -> Any:
            from friday_one.channel import Refusal

            work = self._work
            if work is not None and work.running:
                raise Refusal(texts.answer("busy", work.tool), spent=False)
            return handler(arguments, call)

        return read

    # ------------------------------------------------------------------ the work
    def _run(self, work: Work, run: Callable[[], str]) -> None:
        try:
            work.text = run()
        except BaseException as error:  # noqa: BLE001 - raised again in the call that is given it
            work.raised = error
        finally:
            work.done.set()

    def part(self, by_task: Mapping[str, Any]) -> None:
        """Told by the work itself: the report of a copy it has settled."""
        if self._work is not None:
            self._work.parts.append(dict(by_task))

    def _so_far(self, work: Work, *, given: bool) -> str:
        count = len(work.parts)
        parts = work.parts[work.told:count]
        if given:
            work.told = count
        said = " ".join([texts.answer("running", work.tool), *([texts.answer("settled", work.tool)] if parts else [])])
        return json.dumps({"outcome": RUNNING, "what": said, **({"by_task": joined(parts)} if parts else {})}, indent=1, ensure_ascii=False, default=str)

    # ------------------------------------------------------------------ after a turn
    def open(self) -> Work | None:
        """The work whose answer was not given."""
        return self._work

    def close(self, work: Work) -> None:
        """Its answer is told another way (the next message)."""
        if self._work is work:
            self._work = None

    @staticmethod
    def _note(call: Any, **fields: Any) -> None:
        if hasattr(call, "note"):
            call.note(**fields)


def unanswered(row: Mapping[str, Any]) -> bool:
    """Whether a line of the tool server's record is of a call that was given no whole answer: its work, or the work it was
    refused for, is told by a later one."""
    return row.get("unanswered") is not None
