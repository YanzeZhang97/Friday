"""The host's record of a run on disk, and the evaluation that is made from it.

:class:`DiskHostSink` receives what the gate withholds -- reward, end flag,
info, object states, what the native side printed, faults with their text,
the final success predicate -- and writes it to a directory of the host, with
permissions for the owner only. Nothing that builds a prompt, a hand-over or
a public record reads that directory.

:func:`evaluate_run` is the host-only evaluator. It reads the host's record
and the public record of the same run, says whether the task succeeded and
how the agent's own declaration compares with that, and writes the answer
into the host's directory. It returns the answer to its caller, who is the
operator: it must not be passed on to an offline role, and during a
confirmation it must not be used to try the episode again.

Separate directories are not an isolation by themselves. What keeps an
offline role from this record is the access the role's session is given,
which is the launcher's part and is tested there.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from friday_agent.recording import PUBLIC_RECORD
from friday_agent.rows import RowWriter, read_rows

HOST_RECORD = "host"
EVALUATION_FILE = "evaluation.json"
JUDGEMENTS = ("true_done", "false_done", "missed_done", "true_not_done")


class DiskHostSink:
    """Host-only rows of one run, written to a directory only its owner can read."""

    def __init__(self, directory: Path | str) -> None:
        self._writer = RowWriter(directory, HOST_RECORD, private=True)
        self.directory = self._writer.directory

    def on_reset(self, row: Mapping[str, Any]) -> None:
        self._writer.write("reset", row)

    def on_step(self, row: Mapping[str, Any]) -> None:
        self._writer.write("step", row)

    def on_fault(self, row: Mapping[str, Any]) -> None:
        self._writer.write("fault", row)

    def on_output(self, row: Mapping[str, Any]) -> None:
        self._writer.write("output", row)

    def on_final(self, row: Mapping[str, Any]) -> None:
        self._writer.write("final", row)

    def close(self) -> None:
        self._writer.close()


def _last(rows: list[dict[str, Any]], **where: Any) -> dict[str, Any] | None:
    for row in reversed(rows):
        if all(row.get(key) == value for key, value in where.items()):
            return row
    return None


def _succeeded(step: Mapping[str, Any]) -> bool:
    info = step.get("info")
    return bool(step.get("done")) or (isinstance(info, Mapping) and bool(info.get("success")))


def evaluate_run(host_directory: Path | str, public_directory: Path | str) -> dict[str, Any]:
    """Evaluate one run from its two records and write ``evaluation.json`` beside the host's record.

    ``judgement`` compares what the agent declared with the task's success
    predicate after the episode: ``true_done`` (declared done, and it is),
    ``false_done`` (declared done, and it is not), ``missed_done`` (not
    declared, and it is), ``true_not_done``. It is ``None`` when the run has
    no final evaluation or no end of episode, and ``complete`` is then False.
    """
    host_directory = Path(host_directory)
    host = read_rows(host_directory, HOST_RECORD)
    public = read_rows(public_directory, PUBLIC_RECORD)

    final = _last(host, record="final")
    steps = [row for row in host if row["record"] == "step"]
    first_success = next((row["step"] for row in steps if _succeeded(row)), None)
    episode_reset = _last(host, record="reset", source="episode")
    end = _last(public, record="event", event="episode_end")
    program = _last(public, record="event", event="program_end")
    manifest = _last(public, record="event", event="run_manifest")
    public_reset = _last(public, record="reset")

    success = None if final is None else bool(final["task_success"])
    declared_done = None if end is None else end.get("declaration") == "done"
    judgement = None
    if success is not None and declared_done is not None:
        judgement = {
            (True, True): "true_done",
            (True, False): "false_done",
            (False, True): "missed_done",
            (False, False): "true_not_done",
        }[(declared_done, success)]

    evaluation: dict[str, Any] = {
        "schema": 1,
        "complete": final is not None and end is not None,
        "bundle_hash": None if manifest is None else manifest["manifest"]["bundle_hash"],
        "task": None if public_reset is None else public_reset.get("task"),
        "episode": None
        if episode_reset is None
        else {key: episode_reset.get(key) for key in ("task_ref", "seed", "init_mode", "init_state_index")},
        "task_success": success,
        "success_first_native_step": first_success,
        "success_at_some_step": first_success is not None,
        "native_steps": None if final is None else final["native_steps"],
        "reward_total": sum(float(row["reward"]) for row in steps if isinstance(row.get("reward"), int | float)),
        "declared_done": declared_done,
        "termination_reason": None if end is None else end.get("termination_reason"),
        "judgement": judgement,
        "program": None if program is None else {"ending": program.get("ending"), "ok": program.get("ok")},
        "faults": [row.get("kind") for row in host if row["record"] == "fault"],
    }
    path = host_directory / EVALUATION_FILE
    partial = path.with_suffix(".partial")
    with open(partial, "x", encoding="utf-8") as stream:
        json.dump(evaluation, stream, indent=1, sort_keys=True, allow_nan=False)
        stream.write("\n")
    os.chmod(partial, 0o600)
    os.replace(partial, path)
    return evaluation
