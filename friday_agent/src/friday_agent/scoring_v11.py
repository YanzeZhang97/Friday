"""The scoring of a run writes evaluation version 11 beside versions 8 and 9 (framework 0.60.0).

The user's instruction of 2026-12-20: "Support dual evaluation wherever the necessary evidence is available. Retain
the original registered evaluation and its historical verdicts. Retain the 0.59.5 measurement-corrected evaluation.
Record the new evaluation independently, with explicit evaluator versions and provenance. When eventually enabled
for training, use the new evaluator as the primary decision source and retain the previous evaluation as a Host-only
supplementary reading."

**What the scoring of a run does, from this version on.** The registered scoring command of a campaign is unchanged
(``python -m friday_agent.handling HOST PUBLIC --reference FILE --evaluation-version 8 --placed FILE``). It writes
``handling.v8.json`` as it always did, then ``handling.v9.json`` (framework 0.59.5), and then, by
:func:`version_11_beside`, two files more in the run's host-only folder:

- ``contact_evidence.v2.npz``: the contact evidence of the episode (:mod:`friday_agent.contact_evidence_v2`), read
  from the simulator states the host's record already holds, on the CPU, without a renderer;
- ``handling.v11.json``: version 11's evaluation of that evidence (:mod:`friday_agent.handling_contact_v11`, whose
  specification and sources are frozen), with two things beside what the evaluator returns: under ``placed`` the
  placed thing of the run's task as the scoring was given it (the registration versions 8 and 9 read, which version
  11 reads for its side reading alone), and under ``scored`` where the evaluation comes from (:func:`provenance`).

Whether a cycle reads the file is said by its registration (:mod:`friday_agent.evaluation_term`): a cycle registered
under the term ``evaluation_version_11`` reads it and no other; every other cycle reads the file it always read, and
nothing of version 11 reaches any of its steps.

**Version 11 cannot disturb versions 8 and 9.** It is made after both are written, by a process of its own with a
limit of time (:data:`TIME_LIMIT_S`), and :func:`version_11_beside` raises nothing: whatever happens to that
process, the two files before it stand as they were written and the scoring command exits as it would have. When
version 11 could not be written, the reason is kept in a file of its own beside the record
(:data:`VERSION_11_NOT_WRITTEN`, by the time), which nothing reads as an evaluation, and is said on the standard
error. A cycle that reads version 11 does not take such a run: no step reads another version in its place.

**A record that cannot be put back into a scene** is no failure of the scoring: the evaluation is written, it says
so (``reconstruction.reconstructable`` false, with why), and both principles are ``undetermined`` where the
benchmark's goal held and principle 1 ``violated`` where it did not. The same is written when the last state on
record and the host's own evaluation of the episode differ on whether the goal held: the host's record of the
episode stays the measure of completion, and nothing is measured on a replay that does not agree with it.

**The two files are written whole or not at all** (a file beside them and one rename each), the evidence first. The
bytes of ``handling.v11.json`` are a function of the record, the reference, the registration and the sources: a run
scored twice has the same file, and it holds no time. The evaluation names its evidence by a digest of what the
evidence holds (:func:`content_sha256`), so an archive that is not the one an evaluation was read from is seen.

**What the replay needs beside the record.** The record names the benchmark's definition of the task by its path on
the host that recorded it, and the scene is built from the benchmark as it is installed there. A run is scored on the
host that made it, right after its episode, so both are there. A record moved to a host that keeps the benchmark
elsewhere is not put back (``reconstructable`` false): it is no failure of the scoring, and nothing is guessed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

FILE = "handling.v11.json"                       # friday_agent.handling_contact_v11.HANDLING_FILE_V11
EVIDENCE = "contact_evidence.v2.npz"             # friday_agent.contact_evidence_v2.EVIDENCE_FILE
VERSION_11_NOT_WRITTEN = "handling.v11.not-written-{at}.json"
# The limit of time of one evaluation. On the 714 scored runs of both campaigns on record (2026-12-20) the whole scoring command, versions 8 and 9
# included, took 6 s at the median and under 19 s at the most (docs/research/quality-evaluation-0.60.0-integration.md); this is more than fifteen
# times that most, and bounds what a campaign's scoring step can wait.
TIME_LIMIT_S = 300.0
# The sources whose bytes decide an evaluation of version 11: the four the freeze of version 11 names (deploy/operator/quality-eval/FROZEN-v11.json).
EVALUATOR_SOURCES = ("contact_evidence.py", "contact_evidence_v2.py", "handling_contact.py", "handling_contact_v11.py")
GOAL_DIFFERS = "the last state on record and the host's own evaluation of the episode differ on whether the goal held at the end"


def _sha256_of_a_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def content_sha256(evidence: Mapping[str, Any]) -> str:
    """One digest of everything an evidence holds, by value: the same for two extractions that read the same numbers, whatever the archive's bytes are."""
    import numpy as np

    digest = hashlib.sha256()

    def taken(value: Any, name: str) -> Any:
        if isinstance(value, np.ndarray):
            array = np.ascontiguousarray(value)
            digest.update(f"{name}|{array.dtype.str}|{array.shape}|".encode())
            digest.update(array.tobytes())
            return {"$array": name}
        if isinstance(value, Mapping):
            return {str(key): taken(item, f"{name}/{key}") for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))}
        if isinstance(value, (list, tuple)):
            return [taken(item, f"{name}/{index}") for index, item in enumerate(value)]
        if isinstance(value, (np.bool_, np.integer, np.floating)):
            return value.item()
        return value

    rest = taken(dict(evidence), "e")
    digest.update(json.dumps(rest, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def provenance(evidence: Mapping[str, Any] | None, reference_sha256: str | None) -> dict[str, Any]:
    """Where an evaluation of version 11 comes from: the framework, the evaluator's own sources by their digests, the evidence by its content, the reference."""
    import friday_agent

    here = Path(__file__).resolve().parent
    return {
        "by": "friday_agent.scoring_v11", "framework_version": friday_agent.FRAMEWORK_VERSION,
        "evaluator_sources_sha256": {name: _sha256_of_a_file(here / name) for name in EVALUATOR_SOURCES},
        "evidence": None if evidence is None else {"file": EVIDENCE, "schema": int(evidence["schema"]), "content_sha256": content_sha256(evidence)},
        "reference_sha256": reference_sha256,
    }


def completed_on_record(host_directory: Path | str) -> bool:
    """Whether the task was completed, by the host's own evaluation of the episode (the benchmark's own predicate at its end)."""
    told = json.loads((Path(host_directory) / "evaluation.json").read_text(encoding="utf-8"))
    if told.get("complete") is not True or type(told.get("task_success")) is not bool:
        raise ValueError("the host's evaluation of the episode is not complete: whether the task was completed is not on record")
    return told["task_success"]


def tipped_after_release_deg(score: Mapping[str, Any], thing: str | None) -> float | None:
    """How far a thing tipped at its releases, as the evaluation measured it: the largest of them; None for a thing that was not released."""
    measured = [grasp["tipped_after_release_deg"] for grasp in ((score.get("things") or {}).get(thing) or {}).get("grasps") or () if grasp.get("tipped_after_release_deg") is not None]
    return max(measured) if measured else None


def evaluation_of_a_record(host_directory: Path | str, reference: Mapping[str, Any], placed: Mapping[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Version 11's evaluation of one run on record and the evidence it was read from (None for a record that cannot be put back). Nothing is written.

    ``placed`` is the placed thing of the run's task as versions 8 and 9 are given it, or None for a task that
    places nothing: version 11 reads it for the reading beside the primary one that keeps their orientation
    requirement, and for nothing else. No task of the two campaigns states an orientation publicly, and the
    registration has no field for one: none is given.
    """
    from friday_agent import contact_evidence, contact_evidence_v2, handling_contact_v11

    goal_at_end = completed_on_record(host_directory)
    try:
        evidence = contact_evidence_v2.extract(host_directory, reference)
    except contact_evidence.NotReconstructable as problem:
        return handling_contact_v11.not_reconstructable(goal_at_end, str(problem)), None
    score = handling_contact_v11.score_handling_v11(evidence, reference, registered=dict(placed or {}))
    if bool(score["goal"]["at_the_end"]) != goal_at_end:
        return handling_contact_v11.not_reconstructable(goal_at_end, GOAL_DIFFERS), evidence
    return score, evidence


def as_a_campaign_keeps_it(score: Mapping[str, Any], placed: Mapping[str, Any] | None, evidence: Mapping[str, Any] | None, reference_sha256: str | None) -> dict[str, Any]:
    """The evaluation as the scoring of a run writes it: what the evaluator returned, with ``placed`` and ``scored`` beside it."""
    told = dict(score)
    told["placed"] = None if placed is None else {**dict(placed), "tipped_after_release_deg": tipped_after_release_deg(score, placed.get("thing"))}
    told["scored"] = provenance(evidence, reference_sha256)
    return told


def written_beside(host_directory: Path | str, reference_file: Path | str, placed_file: Path | str) -> dict[str, Any]:
    """Make version 11 of one run and write the evidence and the evaluation beside the host's record, each whole. Raises what goes wrong."""
    from friday_agent import contact_evidence_v2, handling

    host_directory = Path(host_directory)
    reference_bytes = Path(reference_file).read_bytes()
    reference = json.loads(reference_bytes.decode("utf-8"))
    placed = json.loads(Path(placed_file).read_text(encoding="utf-8"))
    problems = handling.placed_problems_v9(placed)
    if problems:
        raise ValueError("the placed thing of the task: " + "; ".join(problems))
    began = time.time()
    score, evidence = evaluation_of_a_record(host_directory, reference, placed)
    told = as_a_campaign_keeps_it(score, placed, evidence, hashlib.sha256(reference_bytes).hexdigest())
    json.dumps(told, allow_nan=False)
    if evidence is not None:
        for stale in host_directory.glob(f".{EVIDENCE}.part-*"):
            stale.unlink(missing_ok=True)
        part = host_directory / f".{EVIDENCE}.part-{os.getpid()}"
        contact_evidence_v2.save(part, evidence)
        os.chmod(part, 0o600)
        os.replace(part, host_directory / EVIDENCE)
    handling._whole_json(host_directory / FILE, told)
    return {
        "written": FILE, "evidence": None if evidence is None else EVIDENCE, "principle_1": told["principle_1"], "principle_2": told["principle_2"],
        "reconstructable": bool(told["reconstruction"].get("reconstructable", True)), "seconds": round(time.time() - began, 3),
    }


def _not_written(host_directory: Path, error: str, what: str, said: Sequence[str]) -> dict[str, Any]:
    import friday_agent
    from friday_agent import disturbance

    at = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    told = {
        "entry": "version_11_not_written", "run": host_directory.name, "at": at, "framework_version": friday_agent.FRAMEWORK_VERSION, "error": error, "what": what, "said": list(said)[-16:],
        "says": "the scoring of this run wrote versions 8 and 9 and could not write version 11; this file is no evaluation and is read by no step; "
                "a cycle that reads version 11 does not take the run until it is scored again and version 11 is written",
    }
    try:
        disturbance._private_json(host_directory / VERSION_11_NOT_WRITTEN.format(at=at), told)
    except OSError:
        pass
    print(f"handling (version 11) was not written for {host_directory.name}: {error}: {what}", file=sys.stderr)
    return {"written": None, "error": error, "what": what}


def command(host_directory: Path, reference_file: Path, placed_file: Path) -> list[str]:
    """The process that makes version 11 of one run: this module, by the interpreter and the sources of the scoring that calls it."""
    return [sys.executable, "-B", "-m", "friday_agent.scoring_v11", str(host_directory), "--reference", str(reference_file), "--placed", str(placed_file)]


def version_11_beside(host_directory: Path | str, reference_file: Path | str, placed_file: Path | str, *, limit_s: float = TIME_LIMIT_S) -> dict[str, Any]:
    """Write version 11 of a run beside versions 8 and 9, which the same scoring has written already; it raises nothing.

    The evaluation is made by a process of its own, which is given ``limit_s`` seconds: a fault of the simulator, a
    record it cannot read or a replay that does not end leaves versions 8 and 9 as they were written and the scoring
    as it would have ended. What an earlier scoring wrote of version 11 is left as it is. Returned: what was
    written, or why nothing was.
    """
    host_directory = Path(host_directory)
    try:
        sources = str(Path(__file__).resolve().parents[1])
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join([sources, *[part for part in os.environ.get("PYTHONPATH", "").split(os.pathsep) if part and part != sources]]),
                       "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        done = subprocess.run(command(host_directory, Path(reference_file), Path(placed_file)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=limit_s, env=environment)
    except subprocess.TimeoutExpired:
        return _not_written(host_directory, "TimeLimit", f"the evaluation did not end within {limit_s:g} s", [])
    except Exception as error:  # noqa: BLE001 - whatever it is: versions 8 and 9 stand, version 11 is not there, and the reason is on record
        return _not_written(host_directory, type(error).__name__, str(error), traceback.format_exc().splitlines())
    try:
        told = json.loads(done.stdout.strip().splitlines()[-1]) if done.returncode == 0 and done.stdout.strip() else None
    except ValueError:
        told = None
    if done.returncode != 0 or not isinstance(told, dict) or told.get("written") != FILE or not (host_directory / FILE).is_file():
        said = done.stderr.strip().splitlines()
        return _not_written(host_directory, "Failed", (said[-1] if said else f"the process that makes it ended with {done.returncode} and wrote nothing")[:400], said)
    return told


def main(arguments: Sequence[str] | None = None) -> int:
    """``python -m friday_agent.scoring_v11 HOST --reference FILE --placed FILE``: version 11 of one run, written beside its host's record (host-only).

    The scoring of a run calls this by itself (:func:`version_11_beside`); an operator calls it to see why version 11
    of a run was not written. What it prints is one line: what was written.
    """
    parser = argparse.ArgumentParser(prog="python -m friday_agent.scoring_v11", description="Evaluation version 11 of one run on record, written beside the host's record of it")
    parser.add_argument("host_directory", type=Path)
    parser.add_argument("--reference", required=True, type=Path, help="the registered reference of version 4 (host-only)")
    parser.add_argument("--placed", required=True, type=Path, help="the registered placed thing of the run's task, as versions 8 and 9 are given it; null for a task that places nothing")
    options = parser.parse_args(arguments)
    with open(os.devnull, "w", encoding="utf-8") as nowhere:
        # What the benchmark prints while it builds its environment is no part of an answer: one line is, and it is the last.
        kept, sys.stdout = sys.stdout, nowhere
        try:
            told = written_beside(options.host_directory, options.reference, options.placed)
        finally:
            sys.stdout = kept
    print(json.dumps(told))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
