"""Friday agent: execution layer in which generated control, monitoring and
recovery programs run without any LLM call between reset and termination.

Built on ASPIRE v1 (``cap_harness``), which stays read-only. This package adds
what Friday needs on top of it: a lifecycle gate with action cancellation, a
whitelist projection of step feedback, monitors declared by a MonitorSpec,
sandboxed worker processes for the code of a bundle, records on disk, a
host-only evaluator, a shared usage ledger and a launcher for offline roles.

0.2.0 (2026-11-13): the program and the monitors of a run execute in worker
processes; 0.1.0 executed them in the process of the host.

0.2.1 (2026-11-13): what the subscription rehearsal found. The names of the
executor's language are documented for programs and monitors; a monitor that
reads a name it is not given is refused before the episode; a monitor's error
is recorded with one line of its text and its line; the launcher keeps the
client's own transcript with the host and reads the effort that was sent.

0.2.2 (2026-11-13): a second rehearsal (the user's ruling of that day). The
ledger carries the operator's entry of an approval; a rehearsal starts only
while the ledger and the campaign configuration name the same number; a
rehearsal can use the ledger of the cycle from a run directory of its own.

0.3.0 (2026-11-13): the first episodes on the real LIBERO simulator. A host
entry runs one planned episode on upstream's ``OffScreenRenderEnv`` behind the
gate (``libero_episode``); the simulator's whole state is kept for the host at
the reset and at every step; every call of a perception or planning provider
is written to the public record; the development clock starts immediately
before the first development reset.

0.4.0 (2026-11-13): the first development cycle (the user's instruction of
that day). A public record is exported for inspection in the layout of ASPIRE
v1's recorded runs, with upstream's own keyframe and overlay code
(``trajectory``); a monitor can be given the camera calibration and features
the host computes with a fixed perception module on the frames of its checks
(``features``), within the campaign's limits; rows carry the index of the
tool call the host was serving; the workers make the first call of the array
reductions before a source runs; the host measures a development episode
against its motion reference (``motion_score``); the ledger carries the
amendment of the development clock and the window it opens; ``development``
drives one cycle: prepare a workspace, run an actor session, run what it
handed over.
"""

FRAMEWORK_VERSION = "0.4.0"

__all__ = ["FRAMEWORK_VERSION"]
