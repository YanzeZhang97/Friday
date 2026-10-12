#!/usr/bin/env bash
# LIBERO-Pro benchmark chain (docs/capability-bench-libero-predeclaration.md, frozen by Agent B). Refuses to run unless PREDECLARATION_SHA1 equals the frozen
# page's sha1 below (as pilot/scripts/chain_v12.sh). One run at a time (one Molmo client); a failed run does not stop the chain. Outputs
# outputs/pilot/bench_libero_<arm>/ with a .log beside; this script's log outputs/pilot/bench_libero_chain.log. Run from the repository root after the
# living-room chain has ended (the Full store of scene 1 is the hot start of the full arms; frozen-noask starts from the declared priors).
set -uo pipefail
FROZEN_SHA1="278869eac805238d694e81b8f02e84f2e9b647c9"
PAGE=docs/capability-bench-libero-predeclaration.md
HOT=outputs/pilot/agent12_scene1_Full/store
[ "${PREDECLARATION_SHA1:-}" = "$FROZEN_SHA1" ] || { echo "refusing: PREDECLARATION_SHA1 (${PREDECLARATION_SHA1:-unset}) != frozen $FROZEN_SHA1" >&2; exit 2; }
[ "$(sha1sum $PAGE | cut -d' ' -f1)" = "$FROZEN_SHA1" ] || { echo "refusing: $PAGE has changed since the freeze (sha1 $(sha1sum $PAGE | cut -d' ' -f1))" >&2; exit 2; }
[ -d "$HOT" ] || { echo "refusing: hot-start store $HOT not found (the living-room chain's scene 1 Full run)" >&2; exit 2; }
LOG=outputs/pilot/bench_libero_chain.log
HOT_SHA1=$(cd "$HOT" && find . -type f | LC_ALL=C sort | xargs sha1sum | sha1sum | cut -d' ' -f1)
echo "$(date '+%F %T') bench chain start (page sha1 $FROZEN_SHA1; hot-start store $HOT content sha1 $HOT_SHA1)" | tee -a $LOG
run() {  # run <name> <driver flags...>
  local N=$1; shift
  pilot/run.sh python scripts/run_bench_libero.py --suites libero_object,libero_object_swap,libero_object_task --out ../outputs/pilot/bench_libero_${N} "$@" > outputs/pilot/bench_libero_${N}.log 2>&1
  local rc=$?   # captured before the echo: a "$?" inside the echo's command substitution would be the substitution's status (the chain_v12.sh defect found 2026-10-11 23:05)
  echo "$(date '+%F %T') $N exit $rc (rows $(wc -l < outputs/pilot/bench_libero_${N}/plans.eval.jsonl 2>/dev/null || echo 0))" | tee -a $LOG
}
# --- arms in the pre-declared order (page §2): headline first ---
run full_noask   --protocol L --seeds 1-50 --arm full-noask   --store-init ../$HOT        # 1500 episodes
run full_ask     --protocol L --seeds 1-20 --arm full-ask     --store-init ../$HOT        # 600 episodes, questions charged 30 s
run full_noask_F --protocol F --seeds 1-10 --arm full-noask   --store-init ../$HOT        # 300 episodes, ASPIRE-matched reset
run frozen_noask --protocol L --seeds 1-20 --arm frozen-noask                             # 600 episodes, declared priors
echo "$(date '+%F %T') bench chain done" | tee -a $LOG
