# Hand-over from UIC to GCP, 2026-12-09

Agent B (the operator at UIC) to the session that continues on GCP. The user's instruction of 2026-12-09
(PROJECT.md D122): close out round 40, make Friday the single deployment entry point, test the hand-over
commit on the CPU from a clean clone at UIC, and stop there. The user pushes the commit; Claude on GCP
starts the three services, runs one known episode, compares it with the UIC reference, and only then goes on
developing the harness.

The hash of the commit that was tested, the results of its acceptance and the values the reference records
(the task outcome and both quality answers) are in the message that handed this commit to the user, not in
this file: a commit cannot name itself, and results of runs are host-side records.

## The three commits

| Commit | What it is |
|---|---|
| `886f7f9` | framework 0.46.1, the version that ran round 40 to its end (`friday_agent/{src,tests,configs,pyproject.toml}` file for file from the frozen snapshot) |
| `f186b00` | the records of round 40 (docs/agents/agent-b.md B-0204 to B-0212, PROJECT.md D118 to D120 and revisions 208 to 216) |
| the commit that adds this file | the deployment layer (`deploy/`), this note, the review of two harness issues, and the records of the instruction. `friday_agent/src` is unchanged: `git diff 886f7f9 HEAD -- friday_agent/src friday_agent/tests friday_agent/configs friday_agent/pyproject.toml` is empty |

Round 40 started on 0.46.0 (`26129ca`) and continued on 0.46.1 from the first task's revision after the
Proposer's trials (PROJECT.md D120).

## Where the harness is, and its acceptance

- Source: `friday_agent/src/friday_agent/` (framework 0.46.1; the hash of this folder is
  `156707ac87d0542ae83973edceb0fce84be90971a13944491ed6b33ea27a195a`, `deploy/pins/pins.env`).
  Tests: `friday_agent/tests/`. The package's own history, version by version: the docstring of
  `friday_agent/src/friday_agent/__init__.py`. The operator's guide: `friday_agent/README.md`.
- CPU acceptance, from the root of the checkout: `deploy/friday accept-cpu` (doctor, the test suite, the
  reference's bundle). The suite alone: `deploy/friday suite`. Expected on this commit: every line of the
  doctor PASS, 5292 tests passed and 1 skipped (the skipped one needs the model client on the path), the
  reference's 17 comparisons PASS.
- Rules that hold for every change to the harness (from the user's instructions; `friday_agent/README.md`,
  "Rules that hold"): a change is a new framework version with its paragraph in `__init__.py`; tests first;
  the evaluator, the verdicts and the scoring rules are not changed without the user's decision; a frozen
  bundle runs only on the framework version it was frozen with (`deploy/README.md`, "Framework versions and
  frozen bundles": keep a copy of the 0.46.1 tree before changing `friday_agent/src`).

## On GCP, in this order

Assumed: one GPU (index 0), SAM3 and the motion service share it, PyRoki on the CPU; nothing of Friday is on
the machine yet. Every command is run from the root of the clone, at the commit that was handed over.

```bash
# 0. what the machine needs (Debian/Ubuntu names; deploy/README.md, "What the machine needs")
sudo apt-get install -y git curl tar tmux bubblewrap build-essential libegl1 libgl1 libglvnd0
nvidia-smi                                   # a driver of the R535 series or later, with its EGL library

# 1. install (about 13 GB, and 3.4 GB of weights; needs GitHub, PyPI, download.pytorch.org)
git clone <the repository> Friday && cd Friday && git checkout <the commit that was handed over>
deploy/friday install                        # uv, python, aspire (to ../ASPIRE-v1), libero, sam3, pyroki, motion, assets
deploy/friday env                            # the settings in force; the defaults suit one GPU

# 2. what is not in Git
#    (a) the weights of SAM3: one of
HF_TOKEN=hf_... deploy/friday weights fetch  #        from Hugging Face (gated model facebook/sam3), or
rsync -a UIC:.cache/huggingface/hub/models--facebook--sam3 ~/.cache/huggingface/hub/
deploy/friday weights verify
#    (b) the reference episode: friday-reference-p40c-t34-0199-d52.tar.gz and its .sha256 (see below)

# 3. CPU acceptance on this machine
deploy/friday reference unpack /path/to/friday-reference-p40c-t34-0199-d52.tar.gz
deploy/friday accept-cpu --with-pyroki       # doctor, suite, reference bundle, PyRoki start/ask/stop
deploy/friday doctor --gpu                   # adds: the device, the driver, NVIDIA's EGL

# 4. the three services together, and one real request to each through the client an episode uses
deploy/friday start                          # sam3 (GPU 0), pyroki (CPU), motion (GPU 0)
deploy/friday status
deploy/friday check                          # sam3: words and a point; pyroki: IK; motion: plans and path checks

# 5. the known episode, from its recorded start
deploy/friday reference run                  # prints the new run ID, scores the run, compares it with UIC

# 6. shutdown
deploy/friday stop
```

Step 4 is where the services are shown to work together on the machine; step 5 is where the outcome and the
two quality answers are compared. If step 5 differs from the reference, investigate on this same commit
first (`deploy/README.md`, the end of "The reference episode").

## The reference episode

| | |
|---|---|
| File | `friday-reference-p40c-t34-0199-d52.tar.gz`, 203,619 bytes, SHA-256 `71e06a40b4295eb3fdeb589e9ae56fe43602113bf28af1ec394e8e39cb30e1c7` |
| Where it is | at UIC: `~/friday-runs/handoff/2026-12-09-gcp/` (with `.sha256` beside it, and the unpacked folder). Not in Git: it holds host-side records |
| Task | LIBERO-90 task 34 of the benchmark's pool (plan `l90-34`), the second task of round 40 |
| Frozen program | the hand-over of Actor session 0199: the second task's program, adapted to the last library of the round. Frozen record `p40c-t34-0199`, framework 0.46.1 |
| Library | the package `p40c-c1`; its `library.py` is byte for byte the one released as L3, the last library of round 40 |
| Start | the development case `d52` of the task's registered cases: a native development start of the benchmark, placed for its seed (`init_mode: seeded`), no scene set up by the host |
| Previous run | `p40c-rpo-t34-d52-table-far-t34-d52-c`, at UIC on 2026-12-08, rendered on GPU 0 |
| What it exercises | all three services: in the previous run 80 segmentation requests, 30 IK requests, 1 plan and 2 path checks, none failed |
| What UIC recorded | in the archive's `expected.json` (the task outcome and both quality answers) and `previous-run/` (the host's own files of that run); given to the user in the hand-over message |

Retrieval: copy the file and its `.sha256` from UIC (for example
`scp UIC:friday-runs/handoff/2026-12-09-gcp/friday-reference-p40c-t34-0199-d52.tar.gz* .`), or take it from
wherever the user placed it. `deploy/friday reference unpack` checks the SHA-256 beside the file, and every
file inside against the archive's own list.

The evaluator is the one of round 40 and is not changed for the migration (the user's decision 4 of
2026-12-09): evaluation version 8 of `friday_agent.handling` with the registered reference of version 4, the
completion score, and the two quality rules of `friday_agent.quality_feedback` / `quality_principles`
version 2. The RGB-D evaluator proposal is a separate review.

## What was checked at UIC, and what is GCP's

The acceptance of the hand-over commit at UIC is made from a fresh clone, with a fresh home directory, a
fresh uv, a fresh Python and a fresh checkout of ASPIRE, on the CPU only. It covers: the install by the steps
above; the doctor, including that nothing resolves to the checkout, the caches or the home directory round
40 ran on; the test suite; the reference's bundle hash; the PyRoki service started, asked and stopped; the
command lines of the SAM3 and motion services printed and compared with those of round 40; the registered
evaluator run again on a copy of the previous run's records; the Warp binary of the new motion environment
against the one the motion service of round 40 imported. Its results are in the hand-over message. The same
acceptance was made on the files of this commit before it was committed (docs/agents/agent-b.md B-0214).

Not run at UIC by the user's plan, and so first run on GCP: the SAM3 and motion services started from this
installation (GPU), `check sam3` and `check motion` against them, and `reference run`. `weights fetch` was
not exercised either (UIC copied its cache). These are steps 2 (a), 4 and 5 above.

## What stays at UIC

The run roots, the ledger, the libraries L0 to L3 of round 40, the sealed records and every raw trajectory
stay where they are (the user's decision 1: "Keep host-only evaluation data in its existing location"). The
reference runs in a run root and with a ledger of its own, so nothing of the campaign's state is needed to
verify the migration. Moving the campaign's ledger and run root to GCP, when work that counts in the
campaign continues there, is a separate step for the user to decide: two hosts must not both write a ledger.

## Open items the next version inherits

- The review of two harness issues, with what is confirmed and recommended:
  `friday_agent/records/2026-12-09-round-40-closeout/harness-review.md` (a prediction of unchanged behaviour
  at some starts can never be read as met; session 0155 and responses at the output limit that produce no
  submission). Implementation follows on GCP after the migration is verified, on the user's decision.
- The other faults of the host that round 40 recorded and did not change: docs/agents/agent-b.md B-0212 (6).
  Among them: the monitor loader takes the top-level name `result` (`friday_agent/README.md`, known limit 15).
- Two accounts of the ledger that exist only in host-side copies of the campaign configuration and are to be
  carried into `friday_agent/configs/campaign-w0.yaml`, `campaign.py` and the account-list test with the
  next regular version: `video-release-review-11` and `video-robograde-review-11` (ceiling 10,000,000 each;
  docs/agents/agent-a.md A-0133 and A-0135).
- Service addresses in framework 0.46.1: PyRoki's is a constant of the episode runner (handled by
  `deploy/lib/dev_entry.py` when another address is set), and the batch scripts a cycle's driver writes test
  ports 8114, 8116 and 8118 on 127.0.0.1. Reading all three from the environment is a small change for the
  next version.
- The host-side CPU acceptance walks of 0.45.0 and 0.46.0 (`accept450.py`, `accept460.py`) are not in the
  repository: they are operator scripts with host-side fixtures. What became of them at the close-out is in
  docs/agents/agent-b.md B-0213 and the message that follows it.
