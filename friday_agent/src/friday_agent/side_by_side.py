"""What a step of the host did one thing after another, done side by side (framework 0.59.3).

A step of the host that prepares a session closes the session's workspace: every file of it is read, looked into for
the texts the role may not see, and listed with its digest in the record of the hand-over. A workspace of a Curator
holds what every earlier task left (213,635 files and 16 GB after seventeen tasks of the campaign of 2026-12-14), and
0.59.2 read each of those files twice, one after another, in one thread: once for the texts and once for the digest.
The files are not in memory when the step begins, so the first reading waits for the disk, which gives one thread
less than half of what it can give: two and a half minutes of the four and a half the step takes when it is run again
from the files as they were. Before that the step parsed the public record of every run on record twice, one run
after another: once for the digest it writes of the run and once for the timeline of the run, about a minute together.

Nothing here decides what is read, what is looked for, or what is written. It only says how work that is the same
for every item, and that depends on no other item, is spread over a few threads or processes and gathered again **in
the order of the items**, so that what is made of the results is what was made of them one after another:

- :func:`in_order` runs a function over items in a few threads (reading files and taking digests leave the
  interpreter free for the other threads) and gives the results in the order of the items. What a call raises is
  raised for the first item, in that order, whose call raises: the error the loop of 0.59.2 raised.
- :class:`Ahead` starts a function for every item in a few processes (parsing a record does not leave the
  interpreter free) and hands each result out when it is asked for; what a call raised is raised when its result is
  asked for, by the same call made again in the process that asks.

There are processes only while a step is inside :func:`processes` (the preparation of a Proposer's or a Curator's
workspace, :func:`during`): they are made when the step first needs them there, serve every later need inside the
block, and are ended when the block is left, however it is left; one that is still computing then is waited for a
few seconds and ended (:func:`_end`), so that nothing a process is given can keep a step from ending. Outside such a
block :class:`Ahead` begins nothing and every result is computed where it is asked for, as in 0.59.2. A step that is
killed takes its processes with it (:func:`_in_a_process`).

Neither the threads nor the processes keep anything between two calls and neither writes a file: what is computed is
computed from the files as they are, every time. Where a thread or a process cannot be started, the work is done one
item after another by the caller, as before there were any. How many threads or processes: :data:`WORKERS` (never
more than :data:`MAX_WORKERS`, never more than the processors the process may run on). ``FRIDAY_HOST_WORKERS=0`` in
the environment of a step makes every caller do its work one item after another, in the code of 0.59.2; another
number sets how many. It is for testing and changes nothing a step writes.

A step can be interrupted from the terminal at any moment, and under 0.59.2, which had neither threads nor
processes, the interrupt ended it there and then. Here it ends it as soon as what is being done side by side has
been put down: the files that threads are reading at that moment are read to their end (:func:`in_order`), and a
call into the pool of processes returns first. The pools and the waits of the standard library take locks of their
own in functions of Python, and an interrupt between two lines of those can leave a lock taken for good, or be told
as an error of the lock: the step would then wait for a thread that waits for the step, or go on as if a thread
could not be started. So the thread that asks deals with the threads of :func:`in_order` by single calls of C and
nothing else (:class:`_Threads`: two queues of the C library and a lock for the end of each thread), between which
an interrupt leaves nothing half done; and it calls into the pool of processes, which is the standard library's,
only while the interrupt is held back (:func:`_uninterrupted`): it is raised when the call has returned, which is
at once for most of them, a tenth of a second later at the most where the call waits for a result, and when the
processes have been made or have ended where the call makes or ends them (:func:`_end`, whose time is bounded).

What is held back is the interrupt of the terminal, once: a second one that comes while the threads or the processes
are being ended is raised in its turn, and the ending is tried a second time; a third can leave a thread to end the
file it is at (it ends by itself after that: the word to end is put before either ending begins), or processes to end
with the step. One thread is not waited for: one whose starting an interrupt came into, before it was known to the
asking thread. It was given nothing, takes the word and ends.

A thread of :func:`in_order` waits for its next batch without a limit of time, and ends when it is given the word to
end, which it passes on to the next: :meth:`_Threads.end` puts the word, and so does the interpreter itself when the
threads are let go of without having been ended. No thread looks at a clock to find out that it is not needed any
more: a wait with a limit, of several threads on one queue of CPython 3.12, can lose its limit (a thread woken for a
batch that another takes, a moment after its limit has passed, waits on without one), so nothing rests on such a
wait. The asking thread alone waits with a limit, for the answers of its threads, to look now and then whether they
are still there: a second line for a fault that was never seen (a thread that ended without answering), which a
handler of a signal that runs past that limit can undo; the asking thread then still takes every answer that comes
and can still be interrupted.

A step that makes a process while a thread of the pool is still there (the pool makes its processes by ``fork``, and
makes a thread of its own first) has CPython 3.12 say that the process has more than one thread, as a warning
nobody is shown by default. A process of this module starts nothing of its own and takes no lock of the step, so
nothing of the warning's reason applies to it.
"""

from __future__ import annotations

import _thread
import concurrent.futures
import contextlib
import functools
import os
import pickle
import queue
import signal
import sys
import threading
import time
import weakref
from collections.abc import Callable, Iterator, Sequence
from typing import Any, TypeVar

WORKERS = 8
"""How many threads read the files of a workspace, and how many processes make digests, unless the environment says otherwise."""
MAX_WORKERS = 16
"""More than this are never used, whatever is asked for."""
WORKERS_VARIABLE = "FRIDAY_HOST_WORKERS"
BATCH = 64
"""How many items one thread takes at a time: few enough that no thread waits long for another's, many enough that handing them out costs nothing."""
LARGE_BYTES = 32 << 20
"""A file of this size or larger is held in memory by one thread at a time (:func:`room`), so that what a step holds of files is bounded."""
FEW = 4
"""Fewer items than this are not worth a pool of processes: they are done where they are asked for."""
_END_S = 5.0
"""How long the processes of a pool that is ended are waited for before those that are still there are ended, and how long those before they are killed."""
_LOOK_S = 5.0
"""How long an answer of the threads is waited for before it is looked whether they are all still there, and a thread's end before the threads are told again."""
_HELD_BACK_S = 0.1
"""How long at a time a result of a process is waited for with the interrupt of the terminal held back."""
_start_new_thread = _thread.start_new_thread
_THREADS: set[int] = set()
"""The threads of :func:`in_order` there are in this process, by their numbers: read by whoever looks for a thread that was left."""

T = TypeVar("T")
R = TypeVar("R")


def workers(asked: int | None = None) -> int:
    """How many threads or processes a step may use for work of this kind; 0: none, everything is done one item after another.

    ``asked`` is the caller's number; without it the environment's (:data:`WORKERS_VARIABLE`), and without that
    :data:`WORKERS`. Never more than :data:`MAX_WORKERS` or than the processors this process may run on; fewer
    than two is none.
    """
    if asked is None:
        text = os.environ.get(WORKERS_VARIABLE, "").strip()
        if not text:
            asked = WORKERS
        elif text.isdigit():
            asked = int(text)
        else:
            raise ValueError(f"{WORKERS_VARIABLE} is a whole number that is not negative (0: one item after another)")
    if type(asked) is not int or asked < 0:
        raise ValueError("the number of workers is a whole number that is not negative")
    try:
        processors = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        processors = os.cpu_count() or 1
    asked = min(asked, MAX_WORKERS, processors)
    return asked if asked >= 2 else 0


def _uninterrupted(call: Callable[..., R], *arguments: Any) -> R:
    """``call(*arguments)``, with an interrupt of the terminal that comes meanwhile raised when the call has returned.

    For what this module asks of the pool of processes of the standard library, which must not be left between two
    of its lines (see the note of the module). While the call runs, the interrupt is taken note of in the place of
    being raised; when the call has returned or raised, what the process does on an interrupt is put back and done
    once, however many interrupts came meanwhile, so the interrupt is raised here, as it would have been, a moment
    later. Every such call is short or waits for a bounded time. In another thread than the main one, and in a
    process that does not raise on an interrupt (it ignores it, or leaves it to the system), nothing can be raised
    between two lines and the call is simply made. Only the interrupt of the terminal is held back: nothing in the
    framework has another signal raise.
    """
    if threading.current_thread() is not threading.main_thread():
        return call(*arguments)
    raises = signal.getsignal(signal.SIGINT)
    if not callable(raises):
        return call(*arguments)
    held: list[tuple[int, Any]] = []
    signal.signal(signal.SIGINT, lambda number, frame: held.append((number, frame)))
    try:
        return call(*arguments)
    finally:
        signal.signal(signal.SIGINT, raises)
        if held:
            raises(*held[0])


def _caught(call: Callable[..., R], *arguments: Any) -> tuple[R | None, Exception | None]:
    try:
        return call(*arguments), None
    except Exception as error:  # noqa: BLE001 - told to whoever asked, who goes on without the processes
        return None, error


def _tried(call: Callable[..., R], *arguments: Any) -> tuple[R | None, Exception | None]:
    """``call(*arguments)`` with the interrupt held back (:func:`_uninterrupted`): what it returned, and the error it raised in the place of returning.

    An error of the call is told and not raised, because whoever asks goes on without the processes. What the
    process does on an interrupt is done after that and outside it: whatever that raises (the interrupt, or what a
    handler of the step's own raises) is raised to whoever asked and is never taken for an error of the call.
    """
    return _uninterrupted(_caught, call, *arguments)


def _in_a_thread(tasks: queue.SimpleQueue[Any], made: queue.SimpleQueue[Any], runs: list[bool], ended: Any, work: Callable[[Any], Any], going: list[bool], _word: Any) -> None:
    """A thread of :func:`in_order`: of each batch it takes it gives the results of its items, up to the first that raises, until it is given the word to end.

    It answers for every batch it takes, also for one it does not begin or does not end because nobody asks any
    more (``going``, looked at before every item). What it takes that is no batch is the word to end: it puts the
    word back for the next thread and ends. The word is put by :meth:`_Threads.end`, and by the interpreter when
    the threads are let go of without having been ended: ``_word`` is what makes it do so, and the thread does
    nothing with it but keep it. No thread waits with a limit of time (see the note of the module). When the thread
    has ended, ``runs`` says so and ``ended`` is free: whoever waits for the thread waits for the lock, and whoever
    comes again after that looks at ``runs`` and does not wait for a lock that was taken once already.
    """
    number_of_thread = _thread.get_ident()
    try:
        _THREADS.add(number_of_thread)
        while True:
            task = tasks.get()
            if type(task) is not tuple:
                tasks.put(task)
                return
            number, chunk = task
            del task
            done: list[Any] = []
            error: BaseException | None = None
            try:
                for item in chunk:
                    if not going[0]:
                        break
                    done.append(work(item))
            except BaseException as failed:  # noqa: BLE001 - raised by in_order, when the turn of its item has come
                error = failed
            told = [(number, done, error)]
            del number, chunk, done, error
            made.put(told.pop())
    finally:
        _THREADS.discard(number_of_thread)
        runs[0] = False
        ended.release()


class _Threads:
    """The threads of one call of :func:`in_order`.

    One queue takes the batches to the threads and another brings back what they made of them; both are queues of
    the C library, and the end of each thread is a lock of it. Whatever the asking thread does here is a single
    call of C on one of them, or plain statements between two such calls: an interrupt is raised between two calls
    or out of one that waits, and then no lock is left taken and no wait half begun (see the note of the module).
    """

    def __init__(self, count: int, work: Callable[[Any], Any]) -> None:
        self._count = count
        self._work = work
        self._tasks: queue.SimpleQueue[Any] = queue.SimpleQueue()
        self._made: queue.SimpleQueue[Any] = queue.SimpleQueue()
        self._ended: list[tuple[list[bool], Any]] = []      # for each thread that was started: whether it runs, and the lock that is free when it has ended
        self.going = [True]      # down once nobody asks any more: an item that was not begun is then not begun

    def start(self) -> None:
        """Make the threads. ``RuntimeError`` where one cannot be started: those that were started are there to be ended."""
        # What the threads keep of this object: it does not keep it there, and when it is let go of, the interpreter puts it in the queue
        # of the threads (a single call of C), where it is the word to end. So threads nobody ended end too, and no thread looks at a clock.
        word = weakref.ref(self, self._tasks.put)
        while len(self._ended) < self._count:
            runs, ended = [True], _thread.allocate_lock()
            ended.acquire()
            _start_new_thread(_in_a_thread, (self._tasks, self._made, runs, ended, self._work, self.going, word))
            self._ended.append((runs, ended))

    def give(self, number: int, chunk: Sequence[Any]) -> None:
        self._tasks.put((number, chunk))

    def next(self) -> tuple[int, list[Any], BaseException | None]:
        """The next answer of a thread, waited for. A thread that has ended will give none, and is not waited for without end."""
        while True:
            try:
                return self._made.get(timeout=_LOOK_S)
            except queue.Empty:
                if not self._ended or not all(runs[0] for runs, _ended in self._ended) or sys.is_finalizing():
                    raise RuntimeError("a thread that reads for the step has ended, and what it was given is not answered for") from None

    def end(self) -> None:
        """End the threads: an item that was not begun is not begun, and the items that are being worked on are waited for.

        One word is put for all of them: each thread that takes it passes it on, also one whose start was
        interrupted before it was known here (that one is not waited for: it was given nothing). It can be done
        again where it was stopped (an interrupt where it begins, after its call, or out of the wait for a
        thread): a thread that has ended says so itself, so the lock of one that was waited for already is not
        waited for a second time, and a word too many is read by nobody. A thread that has not ended after
        :data:`_LOOK_S` (it is at a large file, or the word was lost on its way: a thread that had no memory left
        to pass it on) is told again, and so on until it has, so a lost word strands nobody. The wait is that of
        a lock, which keeps its limit. When the interpreter is ending no thread is waited for: it runs none of
        them any more, and none would ever be seen to end.
        """
        self.going[0] = False
        self._tasks.put(None)
        if not sys.is_finalizing():
            for runs, ended in self._ended:
                while runs[0] and not ended.acquire(timeout=_LOOK_S):
                    self._tasks.put(None)


def in_order(items: Sequence[T], work: Callable[[T], R], *, count: int | None = None, batch: int = BATCH) -> list[R]:
    """``work(item)`` for every item, in the order of the items, computed by a few threads.

    What is returned is what a loop over the items makes, and what is raised is what that loop raises: the error of
    the first item, in the order of the items, whose call raises. Calls for later items may have been made by then,
    so ``work`` must change nothing (it reads). Everything is computed before this returns, and nothing of it is
    with a thread when it has returned or raised: once an error's turn has come, or an interrupt has stopped the
    asking, no other item is begun, and the items that are being worked on at that moment are waited for (a file
    that is being read is read to its end). The ending of the threads is tried a second time where the first was
    itself stopped by an interrupt. Where a thread cannot be started (the process has as many as it may have, or
    the interpreter is ending), those that did start are ended and the work is done here, one item after another,
    as 0.59.2 did it; and so it is with fewer than two threads, with no more items than one batch, and with a batch
    of no items.
    """
    count = workers(count)
    if count < 2 or batch < 1 or len(items) <= batch:
        return [work(item) for item in items]
    chunks = [items[start:start + batch] for start in range(0, len(items), batch)]
    threads = _Threads(min(count, len(chunks)), work)
    try:
        try:
            threads.start()
        except RuntimeError:
            threads.end()
            return [work(item) for item in items]
        for number, chunk in enumerate(chunks):
            threads.give(number, chunk)
        results: list[R] = []
        ready: dict[int, tuple[list[R], BaseException | None]] = {}
        for number in range(len(chunks)):
            while number not in ready:
                index, done, error = threads.next()
                ready[index] = (done, error)
            done, error = ready.pop(number)
            results += done
            if error is not None:
                raise error
        return results
    finally:
        threads.going[0] = False      # said first, in a plain statement: no other item is begun, whatever becomes of the ending
        try:
            # The word to end, by a single call of C before anything else can come: it is in the queue whatever stops the ending
            # itself, so the threads end when they have done the item they are at, also where nobody waits for it.
            threads._tasks.put(None)
            threads.end()
        finally:
            threads.end()      # once more: little to do where the first ended them, the whole of it where an interrupt stopped the first


_LARGE = threading.Lock()
_ROOM_ENOUGH = contextlib.nullcontext()


def room(size: int) -> Any:
    """What to hold (``with``) while a file of ``size`` bytes is kept in memory: nothing for a small file; for a large one, the one place there is for large files."""
    return _LARGE if size >= LARGE_BYTES else _ROOM_ENOUGH


_POOL: tuple[int, int, concurrent.futures.ProcessPoolExecutor] | None = None
"""The processes of this step: the process that made them, how many, and the pool."""
_OPEN: tuple[int, int] | None = None
"""Who may have processes now: the process that is inside :func:`processes`, and in how many such blocks, one in another."""


def _outer() -> tuple[bool, tuple[int, int] | None]:
    """Whether this thread begins blocks in which the step may have processes (the main thread does), and the block it is inside of now. Changes nothing."""
    if threading.current_thread() is not threading.main_thread():
        return False, None
    return True, (_OPEN if _OPEN is not None and _OPEN[0] == os.getpid() else None)


def _open(inside: tuple[bool, tuple[int, int] | None]) -> None:
    """Begin a block inside the one :func:`_outer` told of."""
    global _OPEN
    begins, outer = inside
    if begins:
        _OPEN = (os.getpid(), 1 if outer is None else outer[1] + 1)


def _close(inside: tuple[bool, tuple[int, int] | None]) -> None:
    """Leave the block, back into the one :func:`_outer` told of, and end the processes of the step if there is none. Can be done again where it was stopped."""
    global _OPEN
    begins, outer = inside
    if begins:
        _OPEN = outer
        if outer is None:
            shutdown()


@contextlib.contextmanager
def processes() -> Iterator[None]:
    """For the length of the block, what :class:`Ahead` begins is begun in processes of this step.

    The processes are made when the block first needs them and serve every later need inside it, also that of a
    block inside this one. They are ended when the outermost block is left, by its end or by an error: what they
    are still computing is dropped (:func:`_end` waits a few seconds for it and then ends the process), and after
    the block the step has no process of this module. Only the main thread of a process opens such a block
    (:func:`_processes`); in another thread the block changes nothing.

    The ending is tried a second time where an interrupt stopped the first before it had begun. Where an interrupt
    stops that one too, or comes at the very moment the block is left (before a line of this function runs again),
    the processes are left to end with the step: the interpreter ends them when it ends, after what they were
    given, and the system does at once when the step is killed. The steps of the host are inside such a block by
    :func:`during`, which has no such moment.
    """
    inside = _outer()
    try:
        _open(inside)
        yield
    finally:
        try:
            _close(inside)
        finally:
            _close(inside)      # once more: nothing to do where the first ended them, the whole of it where an interrupt stopped the first


def during(function: Callable[..., R]) -> Callable[..., R]:
    """``function``, every call of which is made inside a block of :func:`processes`.

    Written out with its own ``try``, so that between the return of the function and the ending of the processes
    there is no function of Python to enter, at whose beginning an interrupt could be raised with the ending not
    yet begun: one interrupt, wherever it comes, leaves the step with no process of this module.
    """

    @functools.wraps(function)
    def called(*args: Any, **kwargs: Any) -> R:
        inside = _outer()
        try:
            _open(inside)
            return function(*args, **kwargs)
        finally:
            try:
                _close(inside)
            finally:
                _close(inside)      # once more: nothing to do where the first ended them, the whole of it where an interrupt stopped the first

    return called


def _in_a_process(step: int) -> None:
    """What a process of the pool does first: it asks the system to end it when the step that made it ends, however that ends.

    A step that leaves :func:`processes` ends its processes itself, and so does one that ends in the ordinary way
    inside it (:mod:`concurrent.futures` does, when the interpreter ends). One that is killed cannot; without this
    its processes would wait for work for ever, and would hold open whatever the step had open. Where the system has
    no such request the processes are as those of any pool.

    Before that it sets what two signals do to it, whatever they do to the step it was made from. An interrupt of the
    terminal is the step's to act on: the step ends its processes, and none of them tells of the interrupt in the
    step's output. And the request to end (:func:`_end`) ends it, as it ends a process by default.
    """
    with contextlib.suppress(Exception):
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
    try:
        import ctypes

        ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)      # PR_SET_PDEATHSIG
    except Exception:  # noqa: BLE001 - no such request on this system
        return
    if os.getppid() != step:      # the step ended before the request was made
        os._exit(1)


def _processes(count: int) -> concurrent.futures.ProcessPoolExecutor | None:
    """The processes of this step, made when they are first needed inside :func:`processes`; None where there can be none.

    They are made by the main thread only (they are told to end with the thread that made them, and the main thread
    is the step), by the process that uses them (a process of a pool, or any other child of the step, has none of
    its own), and only inside a block of :func:`processes` of that process, which ends them.
    """
    global _POOL
    if threading.current_thread() is not threading.main_thread() or _OPEN is None or _OPEN[0] != os.getpid():
        return None
    if _POOL is not None and _POOL[:2] == (os.getpid(), count):
        return _POOL[2]
    shutdown()
    pool = concurrent.futures.ProcessPoolExecutor(max_workers=count, initializer=_in_a_process, initargs=(os.getpid(),))
    _POOL = (os.getpid(), count, pool)
    return pool


def _of_bytes(work: Callable[[Any], R], data: bytes) -> R:
    """What a process of the pool runs for one item: the call, for the item these bytes are."""
    return work(pickle.loads(data))  # noqa: S301 - bytes this step made of its own item a moment ago


def shutdown() -> None:
    """End the processes of this step now; the next need inside :func:`processes` makes new ones.

    The processes are the step's until they have been ended: where an interrupt stops this before that, it can be
    done again. What ending them raises is not raised: whatever could be done to end them has been done, and they
    are then left to end with the step.
    """
    global _POOL
    held = _POOL
    if held is not None:
        if held[0] == os.getpid():
            _tried(_end_held, held)      # bounded in time, and not left half done by an interrupt
        else:
            _POOL = None      # a process made from the one that made them has none of them


def _end_held(held: tuple[int, int, concurrent.futures.ProcessPoolExecutor]) -> None:
    """End the pool the step holds, and hold it no longer whatever came of that."""
    global _POOL
    try:
        _end(held[2])
    finally:
        if _POOL is held:
            _POOL = None


def _end(pool: concurrent.futures.ProcessPoolExecutor) -> None:
    """End a pool and its processes, in a time that is bounded.

    The pool is told to end and to drop what it has not begun; processes that have nothing to do end at once. Two
    kinds of process do not, and each would keep the step from ending, because an interpreter waits for its
    processes when it ends. One is still computing: it is waited for :data:`_END_S` seconds. The other was never
    told to end: a pool that could be made only in part (not every process could be started, or the thread that
    gives them their work could not) tells the processes that did start nothing. Whichever process is still there
    after the wait is ended here, and killed if it is still there :data:`_END_S` seconds after that; so the whole
    takes a moment where no process is computing, about :data:`_END_S` seconds where one is, and three times that
    at the very most (a process that neither ends nor is seen to be killed). A process of this module reads and
    computes and writes nothing, so what is lost with it is an answer nobody waits for.
    """
    made = getattr(pool, "_processes", None)
    left = list(made.values()) if isinstance(made, dict) else []
    feeder = getattr(pool, "_executor_manager_thread", None)
    try:
        pool.shutdown(wait=False, cancel_futures=True)
        _gone([], feeder)      # the pool's own thread ends when its processes have ended
    finally:
        for end in ("terminate", "kill"):
            still = [process for process in left if _alive(process)]
            if not still:
                break
            for process in still:
                with contextlib.suppress(Exception):
                    getattr(process, end)()
            _gone(still, feeder)


def _alive(process: Any) -> bool:
    try:
        return bool(process.is_alive())
    except Exception:  # noqa: BLE001 - a process that cannot be asked is not waited for
        return False


def _gone(processes: Sequence[Any], thread: threading.Thread | None) -> None:
    """Wait for processes to end and for the thread of their pool to have seen it: :data:`_END_S` seconds at most, for all of them together."""
    until = time.monotonic() + _END_S
    for process in processes:
        with contextlib.suppress(Exception):
            process.join(max(0.0, until - time.monotonic()))
    if thread is not None:
        with contextlib.suppress(RuntimeError):      # a thread that could not be started is not waited for
            thread.join(max(0.0, until - time.monotonic()))


class Ahead:
    """The results of ``work(item)`` for some items, begun before they are asked for.

    ``work`` is a function of a module (the processes find it by its name) that depends on nothing but its item and
    changes nothing. :meth:`of` gives the result for an item, and raises what the call raised. One call is begun for
    every item given, also for an item given twice, and every asking takes one of them: an asking for an item more
    often than it was given, or for one that was not given, makes the call itself, as every asking did before there
    were processes. An item is given to a process as bytes (:mod:`pickle`), and an asking takes the result of a
    call that was begun only where the item asked for makes the very same bytes: so the answer is that of a call
    which was given what the asking would give it, and two items that are equal and are not the same (``0.0`` and
    ``-0.0``, ``1`` and ``True``) are never taken for one another. Outside :func:`processes`, with no workers, with
    fewer than :data:`FEW` items, or with an item that cannot be made bytes of, nothing is begun and :meth:`of`
    calls ``work`` itself. Used as a context: on leaving it, what was begun and not asked for is dropped (a call
    that is running ends, and its result is not kept); the processes stay for the next need inside the block of
    :func:`processes`.
    """

    def __init__(self, work: Callable[[Any], R], items: Sequence[Any], *, count: int | None = None) -> None:
        self._work = work
        self._begun: dict[bytes, list[concurrent.futures.Future[R]]] = {}
        self._count = 0
        count = workers(count)
        if count < 2 or len(items) < FEW:
            return
        try:
            keys = [pickle.dumps(item, pickle.HIGHEST_PROTOCOL) for item in items]
        except Exception:  # noqa: BLE001 - an item that cannot be given to a process: nothing is begun, and every call is made where its result is asked for
            return
        for _attempt in (1, 2):
            _nothing, error = _tried(self._begin, work, count, keys)
            if error is None:
                break
            # The processes could not be made or given their work: there is no room for another process, or one of them was
            # killed and the pool is of no use any more. The pool is dropped and new processes are tried once. Nothing
            # depends on them: without them every call is made where its result is asked for, as it was before there were any.
            self.close()
            self._begun, self._count = {}, 0
            shutdown()

    def _begin(self, work: Callable[[Any], R], count: int, keys: Sequence[bytes]) -> None:
        pool = _processes(count)
        if pool is not None:
            for key in keys:
                self._begun.setdefault(key, []).append(pool.submit(_of_bytes, work, key))
            self._count = len(keys)

    @property
    def begun(self) -> int:
        """How many calls were begun ahead (0: every one is made where its result is asked for)."""
        return self._count

    def of(self, item: Any) -> R:
        future = None
        if self._begun:
            try:
                waiting = self._begun.get(pickle.dumps(item, pickle.HIGHEST_PROTOCOL))
            except Exception:  # noqa: BLE001 - an item that cannot be made bytes of was not begun
                waiting = None
            if waiting:
                future = waiting.pop(0)
        while future is not None:
            # Waited for a moment at a time, each with the interrupt held back, so that an interrupt is raised between two of them.
            answer, error = _tried(_result_within, future, _HELD_BACK_S)
            if error is not None or answer is None:
                # The call raised in its process, or the process ended without an answer (it was killed, it could not start, the answer could
                # not be sent), or the result was dropped. The call is made again below, as it was made before there were processes: what it
                # raises is raised as it always was, by the same code in this process and with nothing of the other process attached to it,
                # and what it returns is its result.
                break
            if answer[0]:
                return answer[1]
        return self._work(item)

    def close(self) -> None:
        _uninterrupted(self._drop)

    def _drop(self) -> None:
        for waiting in self._begun.values():
            for future in waiting:
                future.cancel()

    def __enter__(self) -> Ahead:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def _result_within(future: concurrent.futures.Future[Any], seconds: float) -> tuple[bool, Any]:
    """The result of a call that was begun, waited for ``seconds`` at the most: whether it is there, and what it is. What the call raised is raised.

    A call that was dropped (its pool was ended) raises that it was, as it does to whoever waits for it without end.
    """
    try:
        return True, future.result(timeout=seconds)
    except TimeoutError:
        if not future.done():
            return False, None
        return True, future.result(timeout=0)      # the result came in between, or the error is the call's own and is raised again here
