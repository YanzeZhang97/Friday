"""Which evaluation versions a campaign can be judged by, and what judges each: one table (Friday 1.0.1).

Until this module the Host judged every campaign by evaluation version 11 whatever its ``campaign.json`` said: the
scoring wrote ``handling.v11.json``, the reading of a verdict looked for that file by name. A candidate evaluation
was therefore selectable only for an offline reading. :data:`TABLE` makes the registered version of a campaign that
is opened in the future a real choice, and changes nothing for a campaign that says 11.

**What each row says.** The module that evaluates; the file the scoring writes in a run's Host folder; the module
whose process writes it; the files of the run root's ``host_only`` folder the evaluator needs (they belong to the
evaluator's digest of a campaign: :mod:`friday_one.identity`); for a frozen candidate, the digests its sources and
its reference files must have. Version 13 means the candidate frozen on 2026-12-22 and nothing else: a tree whose
sources or a run root whose shapes file have other digests cannot be registered or scored under 13
(:func:`problems_of_campaign`; the digests are those of ``deploy/operator/quality-eval/FROZEN-v13.json``, and a test
holds the two together). Version 12 is pinned in the same way by the digests of its sources as they stood when
version 13 was frozen on them (version 13 calls version 12, so the two share them; 12 has no freeze file of its
own). **A version that can be registered is a pinned one**: a later version is a new row with its own digests.
Version 14 is such a row: the candidate of controlled relocation without a grasp (:mod:`friday_agent.handling_contact_v14`,
version 13 with a finger contact that carries a thing with the hand and ends at rest read as handling), by the
digests of ``deploy/operator/quality-eval-14/FROZEN-v14.json``: its own module and the seven sources of 13, which
it calls, and 13's shapes file. A tree in which one of them differs is refused under 14 as under 13.
Version 15 is the next such row: the same question answered from motion (:mod:`friday_agent.handling_contact_v15`:
a set flag of a finger's touch is evidence of a contact, a missing one of nothing; the end of a push is read from
the hand's course), by the digests of ``deploy/operator/quality-eval-15/FROZEN-v15.json``: its own module and the
eight sources of 14, which it calls. The row is the candidate of that freeze (``v15``); the three evaluations frozen
beside it are read offline by its tool and are no row.

**Version 11 stays the base of every run.** The registered scoring command is unchanged and writes versions 8, 9
and 11 as before (:mod:`friday_agent.scoring_v11`). A campaign registered under 12 or 13 has one command more,
:func:`main` of this module in a process of its own: it reads the contact evidence the scoring of version 11 wrote
(nothing is put back into a scene a second time), evaluates it as the registered version does, and writes
``handling.v<N>.json`` beside ``handling.v11.json``. So every run of every campaign keeps an evaluation of version
11, and a later campaign stays comparable with an earlier one. A record that version 11 could not put back into a
scene is one the registered version cannot read either: it says so, as version 11 does.

**What the written file says of itself.** The candidates' modules carry a fixed ``status`` ("candidate: it decides
nothing in any campaign"), written before a campaign could register one, and their files repeat it; the frozen
modules are not changed for it. The writer therefore states in its own provenance (``scored``) whether the file is
the registered evaluation of the run's campaign: it is given the campaign's file, reads the version that file
registers, and writes ``registered`` (true only when that version is N), the campaign file's digest and a sentence
(``standing``). The process of the scoring is always given the campaign's file and writes nothing where that file
registers another version; a file written without one says that it is the registered evaluation of no campaign,
and the Host reads no verdict from it (:func:`problems_of`).

**How the candidates are called.** Exactly as the offline tools that were validated call them: version 12 with the
evidence and the reference; version 13 with the evidence, the reference and the shapes file. Nothing else is given.

**What is not shown.** The tests of this module use hand-written evidence and stand-ins. No run of a real episode
has been scored through this path. A campaign under 12 or 13 therefore needs a live smoke first, which is the
user's to authorize; nothing here activates a version anywhere, and a campaign that says 11 runs what it ran.

**Before a campaign is opened under 12 or 13** the steps of :func:`checklist` are an operator's and the user's:
the live smoke the user authorizes, the pinned sources in the campaign's tree, and for 13 the frozen shapes file in
the evaluator's folder that ``init`` is given. None of them is taken by this module or by any test.

Host-only: this module, the evaluators it names and their reference files are read by no role and no program.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

BASE = 11  # the evaluation every scored run keeps, whatever its campaign registers
WRITER = "friday_agent.evaluation_versions"
ANSWERS = ("met", "violated", "undetermined")
REFERENCE_FILE, MOTION_REFERENCE_FILE, SHAPES_FILE = "handling_reference.v4.json", "motion_reference.json", "shapes.v1.json"
EVIDENCE = "contact_evidence.v2.npz"
# What a written file says of its standing in `scored.standing` (host-only; the frozen modules' own `status` is not changed).
REGISTERED = ("This is the registered evaluation of the run's campaign: the campaign's file registers evaluation version {version}, and the Host reads "
              "the verdict of this run from this file. The `status` of the evaluating module is its frozen text, written before a campaign could register it.")
NOT_REGISTERED = ("No campaign file was named when this file was written: it is the registered evaluation of no campaign, and the Host reads no verdict from it.")
# The freeze of candidate 13 (deploy/operator/quality-eval/FROZEN-v13.json; tests/unit/test_evaluation_versions.py compares).
FROZEN_13_SOURCES = {
    "handling_contact_v13.py": "93919f3590882c74002fc489d02185527aff48d8dc91510684c6d42b12740700",
    "handling_contact_v12.py": "7443a1e967c00b9e6e427ff6791667a29ab08b9bc9ca4063b3efbdeb968882f3",
    "handling_contact_v11.py": "0256b97f7c410c3e0774a1b3ef56ce46d7f50bb51cb209964470ac4648da9935",
    "handling_contact.py": "a471a4a21f29873522d8c1cce5a79b642991e2a83f89c2c636554fe6b9f77ae1",
    "handling.py": "1e360a6fb4b46e2c98b14d400ab0a3502632d1308e7db6e541423632122d342a",
    "contact_evidence_v2.py": "9b969a2b4a25b34811a690aeb4fbcfd7c17a6f5b9f58178d1357baa9cf095c86",
    "contact_evidence.py": "f0ebf67f0476eb8e797fba3d8c62b55ded16313cea99ea43ece427cdf0ea6971",
}
FROZEN_13_SHAPES = "6bd743b1ad9536d1affcf6ced0014cfedd6b0135092cc13da62086558c51144d"
# The freeze of candidate 14 (deploy/operator/quality-eval-14/FROZEN-v14.json): its own module and what it calls, which is version 13 whole.
FROZEN_14_SOURCES = {"handling_contact_v14.py": "4c2d5c8ea465ac8a85300e2ec76135e91ed37c5e519075cb6734789c7cc7b0d5", **FROZEN_13_SOURCES}
# The freeze of candidate 15 (deploy/operator/quality-eval-15/FROZEN-v15.json): its own module and what it calls, which is version 14 whole.
FROZEN_15_SOURCES = {"handling_contact_v15.py": "a419a69ebb2879359c3e5db9b114faf9d04e72cdcf56af8805cec9efdf21d5cd", **FROZEN_14_SOURCES}
# Version 12 as it stood on 2026-12-22, when version 13 was frozen on it: every source of 13 but 13's own module.
FROZEN_12_SOURCES = {name: digest for name, digest in FROZEN_13_SOURCES.items() if name != "handling_contact_v13.py"}


@dataclasses.dataclass(frozen=True)
class Judge:
    """What judges a campaign registered under one evaluation version."""

    version: int
    module: str                      # the evaluator
    file: str                        # what the scoring writes in a run's Host folder
    written_by: str                  # the module whose process writes it
    references: tuple[str, ...]      # files of the run root's host_only folder it needs, in the order of the evaluator's digest
    sources: Mapping[str, str] = dataclasses.field(default_factory=dict)            # source of this package -> the sha256 it must have
    frozen_references: Mapping[str, str] = dataclasses.field(default_factory=dict)  # reference file -> the sha256 it must have
    status: str = ""


TABLE: dict[int, Judge] = {
    11: Judge(11, "friday_agent.handling_contact_v11", "handling.v11.json", "friday_agent.scoring_v11", (REFERENCE_FILE, MOTION_REFERENCE_FILE),
              status="the registered evaluation of Friday 1.0 and of framework 0.60"),
    12: Judge(12, "friday_agent.handling_contact_v12", "handling.v12.json", WRITER, (REFERENCE_FILE, MOTION_REFERENCE_FILE),
              sources=FROZEN_12_SOURCES,
              status="candidate, its sources pinned 2026-12-22 as version 13 was frozen on them; no real episode has been scored through the campaign path: a live smoke first"),
    13: Judge(13, "friday_agent.handling_contact_v13", "handling.v13.json", WRITER, (REFERENCE_FILE, MOTION_REFERENCE_FILE, SHAPES_FILE),
              sources=FROZEN_13_SOURCES, frozen_references={SHAPES_FILE: FROZEN_13_SHAPES},
              status="candidate, frozen 2026-12-22; no real episode has been scored through the campaign path: a live smoke first"),
    14: Judge(14, "friday_agent.handling_contact_v14", "handling.v14.json", WRITER, (REFERENCE_FILE, MOTION_REFERENCE_FILE, SHAPES_FILE),
              sources=FROZEN_14_SOURCES, frozen_references={SHAPES_FILE: FROZEN_13_SHAPES},
              status="candidate, frozen 2026-12-22 (version 13 with controlled relocation without a grasp); no real episode has been scored through the campaign path: a live smoke first"),
    15: Judge(15, "friday_agent.handling_contact_v15", "handling.v15.json", WRITER, (REFERENCE_FILE, MOTION_REFERENCE_FILE, SHAPES_FILE),
              sources=FROZEN_15_SOURCES, frozen_references={SHAPES_FILE: FROZEN_13_SHAPES},
              status="candidate, frozen 2026-12-22 (version 13 with handling without a grasp read from motion; its end condition is tested by no archived run); no real episode has been scored through the campaign path: a live smoke first"),
}


def versions() -> tuple[int, ...]:
    return tuple(sorted(TABLE))


def checklist(version: Any) -> tuple[str, ...]:
    """What a campaign needs before it is opened under ``version``, beyond what every campaign needs; nothing for version 11.

    Steps of an operator and of the user, in order. The Host refuses a campaign that lacks the second and the third
    (:func:`problems_of_campaign`, ``init``, the start); the first is no check of the Host's and is the user's decision.
    """
    row = judge(version)
    if version == BASE:
        return ()
    steps = [
        f"The user authorizes a live smoke of a campaign registered under evaluation version {version}, and it is run and read before any formal campaign: "
        "no run of a real episode has been scored through this path (hand-written evidence and stand-ins only).",
        f"The campaign's frozen tree holds the pinned sources of version {version} ({', '.join(sorted(row.sources))}): a campaign file under {version} is refused on any other.",
    ]
    for name, digest in row.frozen_references.items():
        steps.append(f"The evaluator's folder that `init` is given holds {name} with the frozen digest {digest} (the file lies in deploy/operator/quality-eval/ of the repository, "
                     f"not yet in the evaluator's folder of this host): `init` copies it beside the reference into run-root/host_only and refuses another file, and the campaign does not start without it.")
    steps.append(f"After the smoke, every scored run holds {TABLE[BASE].file} and {row.file}, and `scored.registered` of the latter is true: the report then names evaluation version {version} in its footnote.")
    return tuple(steps)


def told() -> str:
    """The versions the Host can judge a campaign by, as a sentence names them."""
    return ", ".join(str(version) for version in versions())


def judge(version: Any) -> Judge:
    """The row of ``version``; ``KeyError`` with the versions the Host can judge by for any other."""
    if type(version) is not int or version not in TABLE:
        raise KeyError(f"the Host can judge a campaign by evaluation version {told()}, not by {version!r}")
    return TABLE[version]


def file_of(version: Any) -> str:
    return judge(version).file


def references_of(version: Any) -> tuple[str, ...]:
    """The files of a run root's ``host_only`` folder that belong to the evaluator of ``version``."""
    return judge(version).references


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources_that_differ(version: Any, package: Path | None = None) -> list[str]:
    """The sources of ``package`` (this one by default) that are not those the row of ``version`` is frozen with."""
    package = Path(__file__).resolve().parent if package is None else Path(package)
    return sorted(name for name, digest in judge(version).sources.items() if not (package / name).is_file() or _sha256(package / name) != digest)


def references_that_differ(version: Any, held: Path | str) -> list[str]:
    """The reference files in ``held`` (a run root's ``host_only``) that are missing or not those the row is frozen with."""
    row, held = judge(version), Path(held)
    missing = [f"{name} is not there" for name in row.references if name != MOTION_REFERENCE_FILE and not (held / name).is_file()]
    other = [f"{name} is not the frozen file" for name, digest in row.frozen_references.items() if (held / name).is_file() and _sha256(held / name) != digest]
    return missing + other


def problems_of_campaign(version: Any, *, package: Path | None = None, held: Path | str | None = None) -> list[str]:
    """Why a campaign cannot be registered under ``version``; empty when it can.

    A version outside the table is refused in a sentence that names those inside it. A frozen version is refused
    when the sources that would judge it are not the frozen ones, and, where ``held`` (the run root's ``host_only``)
    is given and holds its reference files, when one of them is not the frozen file. A reference file that is not
    there yet is no reason at registration (``init`` places it); the start of a campaign and the scoring of a run
    refuse without it (:func:`references_that_differ`).
    """
    if type(version) is not int or version not in TABLE:
        return [f"`evaluation_version` is one the Host can judge a campaign by: {told()} (it says {version!r})"]
    found = []
    changed = sources_that_differ(version, package)
    if changed:
        found.append(f"`evaluation_version` {version} is a frozen evaluation and this tree's sources are not the frozen ones: {', '.join(changed)}")
    if held is not None and TABLE[version].frozen_references:  # nothing of the run root is looked at for a version that holds no digest
        other = [said for said in references_that_differ(version, held) if said.endswith("is not the frozen file")]
        if other:
            found.append(f"`evaluation_version` {version} is a frozen evaluation and its reference in the run root is not the frozen one: {'; '.join(other)}")
    return found


# ------------------------------------------------------------------------------- a stored evaluation
def problems_of(version: Any, scored: Any) -> list[str]:
    """Why a file that is to be the evaluation of ``version`` of a scored run is not one the Host reads; empty for one that is."""
    row = judge(version)
    if version == BASE:
        from friday_agent import evaluation_term

        return evaluation_term.problems_of_version_11(scored)
    if not isinstance(scored, Mapping):
        return ["it is not an evaluation"]
    found = []
    if scored.get("evaluation_version") != version:
        found.append(f"it is of evaluation version {scored.get('evaluation_version')!r}")
    if scored.get("principle_1") not in ANSWERS or scored.get("principle_2") not in ANSWERS:
        found.append("it does not answer both principles")
    if not isinstance(scored.get("goal"), Mapping) or type(scored["goal"].get("at_the_end")) is not bool:
        found.append("it does not say whether the goal held at the end")
    if not isinstance(scored.get("reconstruction"), Mapping) or type(scored["reconstruction"].get("reconstructable")) is not bool:
        found.append("it does not say whether the record could be put back into a scene")
    origin = scored.get("scored")
    if "placed" not in scored or not isinstance(origin, Mapping) or origin.get("by") != WRITER:
        found.append("it was not written by the scoring of a run (it holds no `placed` or no `scored`)")
    else:
        if dict(origin.get("evaluator_sources_sha256") or {}) != {**dict(origin.get("evaluator_sources_sha256") or {}), **dict(row.sources)}:
            found.append("it was not made by the frozen sources of its version")
        if any(dict(origin.get("references_sha256") or {}).get(name) != digest for name, digest in row.frozen_references.items()):
            found.append("it was not made with the frozen reference files of its version")
        if origin.get("registered") is not True or not isinstance(origin.get("campaign"), Mapping) or origin["campaign"].get("evaluation_version") != version:
            found.append("it was not written as the registered evaluation of its campaign")
        if not isinstance(origin.get("beside"), Mapping) or origin["beside"].get("evaluation_version") != BASE:
            found.append(f"it does not name the evaluation of version {BASE} it was written beside")
    return found


def words(version: Any, scored: Mapping[str, Any], *, goal_at_end: bool) -> dict[int, str]:
    """The answer to each principle a verdict takes from a stored evaluation of ``version``; ``ValueError`` for one that is not read."""
    judge(version)
    if version == BASE:
        from friday_agent.handling_contact_v11 import primary_outcome, readings

        primary_outcome(scored, goal_at_end=goal_at_end)
        return dict(readings(scored)["primary"])
    if scored.get("evaluation_version") != version:
        raise ValueError(f"not an evaluation of version {version}")
    if bool(goal_at_end) != bool(scored["goal"]["at_the_end"]):
        raise ValueError(f"the evaluation of version {version} and the host's record differ on whether the goal held at the end")
    return {1: scored["principle_1"], 2: scored["principle_2"]}


# ------------------------------------------------------------------------------- the scoring of a registered version beside version 11
def evaluation_of_evidence(version: Any, evidence: Mapping[str, Any], reference: Mapping[str, Any], shapes: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The evaluation of ``version`` of one episode's contact evidence, called as the validated offline tools call it. Nothing is written."""
    judge(version)
    if version == 11:
        from friday_agent import handling_contact_v11

        return handling_contact_v11.score_handling_v11(evidence, reference)
    if version == 12:
        from friday_agent import handling_contact_v12

        return handling_contact_v12.score_handling_v12(evidence, reference)
    if shapes is None:
        raise ValueError(f"version {version} is evaluated with its shapes file")
    if version == 14:
        from friday_agent import handling_contact_v14

        return handling_contact_v14.score_handling_v14(evidence, reference, shapes=shapes)  # the candidate's own evaluation: every thing by one definition
    if version == 15:
        from friday_agent import handling_contact_v15

        return handling_contact_v15.score_handling_v15(evidence, reference, shapes=shapes)  # the candidate of its freeze (v15): none of the three frozen beside it
    from friday_agent import handling_contact_v13

    return handling_contact_v13.score_handling_v13(evidence, reference, shapes=shapes)


def _unreadable(version: int, goal_at_end: bool, why: str) -> dict[str, Any]:
    import importlib

    return importlib.import_module(judge(version).module).not_reconstructable(goal_at_end, why)


def registered_by(campaign_file: Path | str | None, version: int) -> dict[str, Any]:
    """What a written file says of its standing: whether ``version`` is the one the campaign's file registers.

    ``ValueError`` where the file registers another version: the scoring gives a campaign's runs the evaluation of
    the version it registers and of no other (an offline reading is stored apart from the run). Without a file the
    answer is that the evaluation is the registered one of no campaign.
    """
    if campaign_file is None:
        return {"registered": False, "campaign": None, "standing": NOT_REGISTERED}
    data = Path(campaign_file).read_bytes()
    raw = json.loads(data.decode("utf-8"))
    said = raw.get("evaluation_version") if isinstance(raw, Mapping) else None
    if said != version or type(said) is not int:
        raise ValueError(f"{Path(campaign_file).name} registers evaluation version {said!r}: the scoring gives its runs no evaluation of version {version} (an offline reading is stored apart from the run)")
    return {"registered": True, "campaign": {"file": Path(campaign_file).name, "sha256": hashlib.sha256(data).hexdigest(), "evaluation_version": said},
            "standing": REGISTERED.format(version=version)}


def written_beside(host_directory: Path | str, version: Any, reference_file: Path | str, shapes_file: Path | str | None = None, *,
                   campaign_file: Path | str | None = None) -> dict[str, Any]:
    """Write the evaluation of ``version`` of one scored run beside its evaluation of version 11, whole. Raises what goes wrong.

    The run's evaluation of version 11 must be there as the scoring writes it: its evidence is the one read, its
    ``placed`` is carried over (so a reader can see the run was scored with what its task places), and where it says
    the record could not be put back into a scene the registered version says the same and measures nothing.
    ``campaign_file`` is the ``campaign.json`` of the run's campaign: the file says of itself whether it is that
    campaign's registered evaluation (:func:`registered_by`), and nothing is written where it registers another version.
    """
    import friday_agent
    from friday_agent import contact_evidence_v2, evaluation_term, handling, scoring_v11

    row, host_directory = judge(version), Path(host_directory)
    if version == BASE:
        raise ValueError(f"version {BASE} is written by the scoring of a run itself ({row.written_by})")
    changed = sources_that_differ(version)
    if changed:
        raise ValueError(f"version {version} is a frozen evaluation and these sources are not the frozen ones: {', '.join(changed)}")
    began = time.time()
    standing = registered_by(campaign_file, version)
    base_bytes = (host_directory / TABLE[BASE].file).read_bytes()
    base = json.loads(base_bytes.decode("utf-8"))
    found = evaluation_term.problems_of_version_11(base)
    if found:
        raise ValueError(f"the run's evaluation of version {BASE} is not one the scoring wrote: {'; '.join(found)}")
    reference_bytes = Path(reference_file).read_bytes()
    reference = json.loads(reference_bytes.decode("utf-8"))
    references = {REFERENCE_FILE: hashlib.sha256(reference_bytes).hexdigest()}
    shapes = None
    if SHAPES_FILE in row.references:
        if shapes_file is None:
            raise ValueError(f"version {version} is evaluated with its shapes file")
        shapes_bytes = Path(shapes_file).read_bytes()
        references[SHAPES_FILE] = hashlib.sha256(shapes_bytes).hexdigest()
        if references[SHAPES_FILE] != row.frozen_references.get(SHAPES_FILE, references[SHAPES_FILE]):
            raise ValueError(f"version {version} is a frozen evaluation and {Path(shapes_file).name} is not the frozen shapes file")
        shapes = json.loads(shapes_bytes.decode("utf-8"))
    goal_at_end = scoring_v11.completed_on_record(host_directory)
    evidence = None
    if base["reconstruction"]["reconstructable"] is not True:
        score = _unreadable(version, goal_at_end, "; ".join(str(one) for one in base["reconstruction"].get("why") or ["version 11 could not read the record"]))
    else:
        evidence = contact_evidence_v2.load(host_directory / EVIDENCE)
        kept = (base["scored"].get("evidence") or {}).get("content_sha256")
        if kept != scoring_v11.content_sha256(evidence):
            raise ValueError(f"{EVIDENCE} is not the evidence the run's evaluation of version {BASE} was read from")
        score = evaluation_of_evidence(version, evidence, reference, shapes)
        if bool(score["goal"]["at_the_end"]) != goal_at_end:
            score = _unreadable(version, goal_at_end, scoring_v11.GOAL_DIFFERS)
    here = Path(__file__).resolve().parent
    names = sorted({*row.sources, Path(__file__).name, f"{row.module.rsplit('.', 1)[1]}.py"})
    out = dict(score)
    out["placed"] = base.get("placed")
    out["scored"] = {
        "by": WRITER, "framework_version": friday_agent.FRAMEWORK_VERSION, **standing,
        "evaluator_sources_sha256": {name: _sha256(here / name) for name in names},
        "evidence": None if evidence is None else {"file": EVIDENCE, "schema": int(evidence["schema"]), "content_sha256": scoring_v11.content_sha256(evidence)},
        "references_sha256": references,
        "beside": {"evaluation_version": BASE, "file": TABLE[BASE].file, "sha256": hashlib.sha256(base_bytes).hexdigest()},
    }
    json.dumps(out, allow_nan=False)
    handling._whole_json(host_directory / row.file, out)
    return {"written": row.file, "evaluation_version": version, "registered": standing["registered"], "principle_1": out["principle_1"], "principle_2": out["principle_2"],
            "reconstructable": bool(out["reconstruction"].get("reconstructable", True)), "seconds": round(time.time() - began, 3)}


def main(arguments: Sequence[str] | None = None) -> int:
    """``python -B -m friday_agent.evaluation_versions HOST --version N --reference FILE --campaign FILE [--shapes FILE]`` (host-only).

    The scoring of a run of a campaign registered under version N (12 or 13) runs this after the registered scoring
    command, in a process of its own. It prints one line: what was written. A failure leaves the evaluation of
    version 11 as it stands and no file of version N: such a run has no verdict until it is scored again. The
    campaign's file is always named, and where it registers another version than N nothing is written.
    """
    parser = argparse.ArgumentParser(prog="python -m friday_agent.evaluation_versions", description="The registered evaluation version of one scored run, written beside its evaluation of version 11")
    parser.add_argument("host_directory", type=Path)
    parser.add_argument("--version", required=True, type=int, choices=[version for version in versions() if version != BASE])
    parser.add_argument("--reference", required=True, type=Path, help="the registered reference of version 4 (host-only)")
    parser.add_argument("--campaign", required=True, type=Path, help="the campaign.json of the run's campaign: nothing is written unless it registers this version")
    parser.add_argument("--shapes", type=Path, help="the frozen shapes file of version 13 (host-only)")
    options = parser.parse_args(arguments)
    try:
        said = written_beside(options.host_directory, options.version, options.reference, options.shapes, campaign_file=options.campaign)
    except (OSError, ValueError, KeyError) as error:
        print(f"evaluation version {options.version} was not written for {options.host_directory.name}: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(json.dumps(said))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
