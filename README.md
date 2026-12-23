# Friday 1.0.1rc1 for LIBERO-90

This branch packages the training runtime from afd2226e40c69c60d553eff8186beb69ee0894e1. It has no experiment history, login material, pretrained library or SafeLIBERO evaluation manifest. It does not start a run on checkout.

Use the Python environment of the pinned ASPIRE checkout. See `deploy/pins/pins.env` and the installation section of `deploy/README.md` for the environment. The latter is an older deployment guide. Use `deploy/one/freeze.py`, the `friday_one` CLI and `deploy/one/drive.py` for this release. The framework version in the runtime and the pin below identify this build. Legacy packaging metadata is older.

## Before freezing

1. Set up the pinned ASPIRE v1 checkout, adapter patch, LIBERO-PRO and service environments. Check paths in `friday_one/wiring.py` and `deploy/one/drive.py`. Check local GPU capacity, disk space, offline weights, service ports, sandbox support and Claude CLI. The shared-host defaults require at least 45,680 MiB free before service startup and 40,000 MiB for episodes. The template leaves 1,000 decimal GB free. Establish any host-specific resource settings before freezing and record the changes.
2. Copy `workstation/campaign.libero90.template.json` **outside this checkout**. Replace `/REPLACE_WITH_CAMPAIGN_DIR` in `tree` with a fresh absolute campaign directory. Keep credentials, account information, run records, snapshots and evaluation manifests outside Git. Review the template's resource limits and usage thresholds with the operator. It specifies one sequential campaign from L0, Opus 5.5 xhigh, V13 with V11 recorded, and a checkpoint every five tasks.
3. Check the 90 task IDs and instructions against the pinned BDDL files. The order uses Python random.Random(42).shuffle on the benchmark list. The SHA-256 of the shuffled benchmark names, one per line including the final newline, is `a897187c4f8357c1b35f58f32e3d1f43e21f662cbe4d35260cd5d6de5abc9123`. Use the BDDL language as the pinned adapter does. Filename-derived prose differs on IDs 14, 17, 84 and 85.
4. Run `sha256sum -c workstation/SHA256SUMS` from this directory. Verify the template using `friday_one.config.problems` and all 90 plans using `friday_one.wiring.plan_names`. Run the necessary host checks before launching. Never publish the local copy of the campaign file.

## Freeze and recovery

Pass the absolute path to `workstation/evaluator` via `--evaluator` to **both** `deploy/one/freeze.py` and `python -m friday_one init`. Supply the local login directory privately through the freeze command. Check FREEZE.json for all three reference digests and no missing files. Use the frozen framework's src directory on PYTHONPATH for init, status and authorization. The usage probe is `deploy/checks/one_probe.py`. Install a fresh usage reading in the campaign directory before the first model turn. Authorization and the live driver are separate operator actions.

Run the frozen `trees/deploy/one/drive.py` with the original campaign directory and the local Claude client directory. Resume with that same directory. Keep the complete run root, ledgers, frozen tree and checkpoint archives. Checkpoint exports are for evaluation. Check `python -m friday_one.checkpoints list CAMPAIGN_DIR` after each fifth task. If a run ends early, `python -m friday_one.checkpoints make CAMPAIGN_DIR --after K` can export a missing checkpoint at the last settled task K.

## Provenance

- Framework Python SHA-256 is `ca96e1a36b3d5607c985724e0462bc9bd3b099bc74e1f62ef13212974b07358c`.
- Workstation friday_one Python SHA-256 is `40a9f5ed3e6918b106ea1ea4d4f97779203aab1a090bb9609d7f16e5c63fc170`.
- Training, role instructions, kit, planning and scoring sources match the pilot. Two offline reporting modules omit unpublished reference results and calibration summaries. The private code similarity corpus is excluded. Static adaptation estimates are unavailable without it. Execution traces and direct reuse remain available. The GPU smoke helper uses the bundled evaluator directory.
- A later host-specific change must be recorded with its own digest. Keep the original template, commit and manifests alongside the resulting run.
