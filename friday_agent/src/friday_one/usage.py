"""The usage line of the experiment, read from our own sessions' streams (design §10).

The client writes a ``rate_limit_event`` into the stream of every session, after its first request and whenever a figure
moves: for each window of the subscription its status (``allowed``, ``allowed_warning``, ``rejected``), how much of it is
used and when it is reset, which window the event's own status is about, and whether paid extra usage is drawn on. One
row, as client 2.1.x writes it (the values here are made up)::

    {"type": "rate_limit_event",
     "rate_limit_info": {"status": "allowed_warning", "resetsAt": 1800000000, "rateLimitType": "seven_day", "utilization": 0.81,
                         "overageStatus": "rejected", "overageDisabledReason": "out_of_credits", "isUsingOverage": false,
                         "surpassedThreshold": 0.75, "overageEnabled": true,
                         "unifiedWindows": {"seven_day": {"utilization": 0.81, "resetsAt": 1800000000, "status": "allowed_warning",
                                                          "surpassedThreshold": 0.75}}},
     "uuid": "...", "session_id": "..."}

It is read here as the operator's ``deploy/operator/friday90/usage_shared.py`` reads it (this worktree's copy; nothing of
it is imported): the windows of ``unifiedWindows`` (or the one window the event names, when it lists none), the event's
own status carried by the window it names when that window's entry says less, a status no window carries kept as
``unattributed``, and paid extra usage drawn on when ``isUsingOverage`` is true or the event is about ``overage``.
Utilization is a fraction (0.81); the campaign's lines are in percent (``usage.hold_seven_day_pct``, 85).

Only this campaign's own sessions write here (:func:`friday_one.sessions.run_turn`, as the stream comes): no login's files
are read and no shared usage record is joined. ``<campaign dir>/usage/watch.json`` is the newest reading (each window as
last read, with when), written atomically; ``usage/readings.jsonl`` keeps every reading. Before the campaign's first
turn the reading comes from the probe: ``deploy/checks/one_probe.py`` writes its own ``usage/watch.json`` in the
directory it is given, and the operator copies that file into ``<campaign dir>/usage/`` (no command of
``python -m friday_one`` does it).

When a reading holds (:func:`hold_reason`): paid extra usage drawn on; a window ``rejected`` (used up); a window at or
over its line (the five-hour window against ``hold_five_hour_pct``, every longer one against ``hold_seven_day_pct``).
A window named after another model family than the campaign's model (the weekly allowance of one model, as the client
names it: ``seven_day_<family>``) limits none of this campaign's sessions and holds nothing (:func:`applies`); the windows
without a model's name (five-hour, seven-day) limit every session and always count.
A window whose reset time has passed (with a margin) describes nothing that runs and holds nothing. The age of a reading
holds nothing by itself: readings come only from our own turns, so one is old whenever episodes ran, and the next
turn's own first event is the fresh reading (a turn started over a line costs at most its first request).

What a reading that holds does to the session it came from is the campaign's ``usage.at_seven_day_line`` (Friday 1.0.1):
``end_client`` (the default, and the one rule of 1.0) ends it at once; ``finish_turn`` lets a session that runs go on to its
own end when nothing but the line of a longer window holds (:func:`ends_session`). The guard before the next turn is the same
under both, so that no session starts past the line.

After a hold at the line of a longer window the user may let the campaign go on. The operator puts that on record
(``python -m friday_one clear DIR --by NAME --note TEXT --seven-day-line N``, :func:`raise_line`): an event of the campaign's
log that names the windows it is for by their reset times. For a reading of those windows N stands in place of the registered
line, and for no other window (:func:`line_of`): the next one is held at the registered line again. ``campaign.json`` stays
as it is, and nothing else that holds is touched.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_one.events import EventLog

ORDER = {"allowed": 0, "allowed_warning": 1, "rejected": 2}
SHORT = "five_hour"  # the window held at ``hold_five_hour_pct``; every other window is a longer one
RESET_MARGIN_S = 120  # after the reset time the client named, before a window's reading is taken for one that ran out
EXTRA_USAGE = "paid extra usage is drawn on"  # the start of the reason that halts (never to be drawn on)
FIRST_READING = ("probe", "not_required")  # usage.first_reading: a reading must be on file before the first turn, or not (rehearsals)
AT_SEVEN_DAY_LINE = ("end_client", "finish_turn")  # usage.at_seven_day_line: what the line of a longer window does to a session that runs
RAISED = "usage_line_raised"  # the operator's event (``clear --seven-day-line``)
WATCH = "watch.json"
READINGS = "readings.jsonl"
MODEL_FAMILIES = ("opus", "sonnet", "haiku", "fable", "mythos")  # a window whose name holds one of these is that family's own allowance


def applies(kind: str, model: Any) -> bool:
    """Whether the window ``kind`` limits sessions of ``model``. A window named after model families limits those families'
    sessions only; any other window (and every window when the model is not known) limits them all."""
    named = [family for family in MODEL_FAMILIES if family in str(kind).lower()]
    return not named or not model or any(family in str(model).lower() for family in named)


def reading_of(event: Any, *, at: float, source: str = "") -> dict[str, Any] | None:
    """The reading of one stream row; None when the row is no rate-limit event. ``at``: when the Host read it."""
    info = event.get("rate_limit_info") if isinstance(event, Mapping) else None
    if not isinstance(info, Mapping):
        return None
    overall, named = str(info.get("status")), info.get("rateLimitType")
    windows = {str(kind): value for kind, value in (info.get("unifiedWindows") or {}).items() if isinstance(value, Mapping)}
    if not windows and named is not None:
        windows = {str(named): {"utilization": info.get("utilization"), "resetsAt": info.get("resetsAt"), "status": info.get("status")}}
    told: dict[str, dict[str, Any]] = {}
    for kind, value in windows.items():
        own = None if value.get("status") is None else str(value.get("status"))
        if kind == named and ORDER.get(overall, 0) > ORDER.get(own or "allowed", 0):
            own = overall  # the event's own status is about the window it names
        utilization = value.get("utilization")
        resets = value.get("resetsAt")
        told[kind] = {"utilization": float(utilization) if type(utilization) in (int, float) else None,
                      "resets_at": resets if type(resets) in (int, float) else None, "status": own, "read_at": at}
    worst = max((ORDER.get(str(value["status"]), 0) for value in told.values()), default=0)
    return {
        "time": at,
        "from": source,
        "status": overall,
        "limit_type": named,
        "unattributed": overall if ORDER.get(overall, 0) > worst else None,
        "extra_usage": info.get("isUsingOverage") is True or named == "overage" or info.get("rate_limit_type") == "overage",
        "overage_status": info.get("overageStatus"),
        "overage_disabled_reason": info.get("overageDisabledReason"),
        "overage_enabled": info.get("overageEnabled"),
        "windows": told,
        **_percents(told),
    }


def _percents(windows: Mapping[str, Mapping[str, Any]]) -> dict[str, float | None]:
    """The two figures the campaign's lines name, in percent, for a reader that wants no more."""
    def pct(kind: str) -> float | None:
        value = (windows.get(kind) or {}).get("utilization")
        return None if value is None else round(100.0 * value, 3)

    return {"seven_day_pct": pct("seven_day"), "five_hour_pct": pct(SHORT)}


def usage_dir(campaign: Any) -> Path:
    return Path(campaign.dir) / "usage"


def write_to(directory: Path | str, reading: Mapping[str, Any]) -> dict[str, Any]:
    """Append ``reading`` to ``readings.jsonl`` and make it the newest of ``watch.json`` (atomically); returns the watch.

    The watch keeps each window as it was last read: a reading that names fewer windows than an earlier one replaces
    those it names. A reading older than the watch is appended and changes nothing of it."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(directory / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        with open(directory / READINGS, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(reading, sort_keys=True) + "\n")
        earlier = newest_in(directory)
        if earlier is not None and float(earlier.get("time") or 0) > float(reading["time"]):
            return earlier
        windows = {kind: value for kind, value in ((earlier or {}).get("windows") or {}).items() if isinstance(value, Mapping)}
        windows.update(reading["windows"])
        watch = {**reading, "windows": windows, **_percents(windows)}
        temporary = directory / f".{WATCH}.{os.getpid()}.tmp"
        temporary.write_text(json.dumps(watch, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, directory / WATCH)
        return watch
    finally:
        os.close(descriptor)


def write(campaign: Any, reading: Mapping[str, Any]) -> dict[str, Any]:
    """:func:`write_to` the campaign's own ``usage/``."""
    return write_to(usage_dir(campaign), reading)


def newest_in(directory: Path | str) -> dict[str, Any] | None:
    try:
        watch = json.loads((Path(directory) / WATCH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return watch if isinstance(watch, dict) and isinstance(watch.get("windows"), dict) else None


def newest(campaign: Any) -> dict[str, Any] | None:
    """The newest reading of the campaign's own sessions (``usage/watch.json``); None when there is none."""
    return newest_in(usage_dir(campaign))


def reset_text(seconds: Any) -> str:
    return "an unnamed time" if type(seconds) not in (int, float) else time.strftime("%Y-%m-%d %H:%M", time.gmtime(seconds)) + "Z"


def hold_reason(campaign: Any, reading: Mapping[str, Any], *, now: float | None = None, long_line: bool = True) -> str | None:
    """Why ``reading`` holds the campaign's turns, or None. ``now``: windows whose reset time has passed by then (with
    :data:`RESET_MARGIN_S`) are another window by now and hold nothing (a reading on file, read before a turn); without
    it every window counts (a reading just taken from a turn's stream). ``long_line=False``: why it would hold if the line of
    the longer windows (``hold_seven_day_pct``) were not there."""
    lines = campaign.usage
    if reading.get("extra_usage"):
        return f"{EXTRA_USAGE} (the client's reading at {reset_text(reading.get('time'))}: overage status {reading.get('overage_status')})"
    model = getattr(campaign, "model", None)
    for kind, window in sorted((reading.get("windows") or {}).items()):
        if not applies(kind, model):
            continue  # another model family's own allowance: it limits none of this campaign's sessions
        resets = window.get("resets_at")
        if now is not None and type(resets) in (int, float) and now > resets + RESET_MARGIN_S:
            continue
        if window.get("status") == "rejected":
            return f"the {kind} window is used up (rejected) until {reset_text(resets)}"
        if kind != SHORT and not long_line:
            continue
        utilization = window.get("utilization")
        line = float(lines["hold_five_hour_pct"] if kind == SHORT else lines["hold_seven_day_pct"])
        if type(utilization) in (int, float) and round(100.0 * utilization, 6) >= line:
            if kind != SHORT and round(100.0 * utilization, 6) < (line := line_of(campaign, kind, resets)):
                continue
            return f"the {kind} window reads {100.0 * utilization:.0f} %, at or over the line of {line:g} % (reset {reset_text(resets)})"
    if reading.get("unattributed") == "rejected":
        return "the client says rejected without naming a window"
    return None


def raised(campaign: Any) -> list[dict[str, Any]]:
    """The operator's events that raised the line of the longer windows, in order; [] where there is none."""
    path = Path(campaign.events_path)
    return [event for event in EventLog(path).read() if event.get("kind") == RAISED] if path.is_file() else []


def line_of(campaign: Any, kind: str, resets_at: Any) -> float:
    """The line of the longer window ``kind`` that resets at ``resets_at``: the newest it was raised to, else the registered one."""
    newest_first = (event["line_pct"] for event in reversed(raised(campaign)) if resets_at is not None and event["windows"].get(kind) == resets_at)
    return float(next(newest_first, campaign.usage["hold_seven_day_pct"]))


def raise_line(campaign: Any, line: float, *, by: str, note: str, now: float) -> dict[str, Any]:
    """The event that raises the line of the longer windows the newest reading on file names, for these windows only. ValueError,
    and nothing written, where it would raise nothing or no window is named. The caller holds the campaign's lock."""
    windows = {kind: window["resets_at"] for kind, window in sorted(((newest(campaign) or {}).get("windows") or {}).items())
               if kind != SHORT and applies(kind, getattr(campaign, "model", None)) and window.get("resets_at") is not None and now <= window["resets_at"] + RESET_MARGIN_S}
    if not windows:
        raise ValueError("no reading on file names a longer window that still runs: there is nothing the line could be raised for")
    registered = float(campaign.usage["hold_seven_day_pct"])
    if not registered < line <= 100:
        raise ValueError(f"the line is raised to more than the registered {registered:g} % and to 100 % at most")
    if line < (stands := max(line_of(campaign, kind, resets) for kind, resets in windows.items())):
        raise ValueError(f"the line of this window was raised to {stands:g} % already, and is not lowered")
    return EventLog(campaign.events_path).append(RAISED, line_pct=line, registered_pct=registered, windows=windows, by=by, note=note)


def ends_session(campaign: Any, reading: Mapping[str, Any], *, first: bool) -> str | None:
    """Why a session ends at a reading of its own stream, or None where it goes on. ``usage.at_seven_day_line: end_client``: for
    everything that holds (:func:`hold_reason`). ``finish_turn``: the line of a longer window alone ends no session that runs. It
    ends one whose ``first`` reading this is, which has only just begun, and one whose reading could not be written: no guard
    would hold the next turn for it."""
    reason = hold_reason(campaign, reading)
    if reason is None or campaign.usage.get("at_seven_day_line") != "finish_turn":
        return reason
    return hold_reason(campaign, reading, long_line=False) or (reason if first or "not_written" in reading else None)


def first_reading_required(campaign: Any) -> bool:
    """Whether a turn waits for a reading on file when there is none (``usage.first_reading``, default ``probe``)."""
    return (campaign.usage.get("first_reading") or "probe") != "not_required"


def no_reading_reason() -> str:
    return ("no reading of the login's usage is on file: run deploy/checks/one_probe.py and copy its usage/watch.json into "
            "<campaign dir>/usage/ (or set usage.first_reading to \"not_required\" in a rehearsal)")

