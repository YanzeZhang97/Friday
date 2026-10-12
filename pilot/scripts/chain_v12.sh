#!/usr/bin/env bash
# Agent v1.2 evaluation chain (docs/capability-agent-v12-predeclaration.md, arm table + B's amendment draft docs/capability-agent-v12-predeclaration-amendments-B.md).
# DRAFT until the page is frozen: the script refuses to run unless PREDECLARATION_SHA1 equals the frozen page's sha1 recorded below (set at the freeze).
# Conventions as the v1.1 chain (.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh): one run at a time (one Molmo client), scene2 then scene1, a failed run
# does not stop the chain, outputs under outputs/pilot/agent12_<scene>_<arm>/ with a .log beside, this script's log outputs/pilot/agent12_chain.log.
# Flags per arm follow the pre-declaration's configuration column; the two rows once marked [confirm] were decided by the user on 2026-10-11 (amendment doc, section C).
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday
FROZEN_SHA1="f2677c5ac2a85f8ba2c65466e7184c820efaedfa"   # sha1 of docs/capability-agent-v12-predeclaration-amendments-B.md at the freeze (2026-10-11 19:23 CDT); A's page sha1 7ca2faddfd036910a3081e15f428675087c78225
if [ "${PREDECLARATION_SHA1:-}" != "$FROZEN_SHA1" ] || [ "$FROZEN_SHA1" = "<set at the freeze>" ]; then
  echo "chain_v12.sh: the pre-declaration page is not frozen, or PREDECLARATION_SHA1 does not match ($FROZEN_SHA1); nothing runs" >&2; exit 2
fi
P=agent12
run() {  # run <scene> <layouts> <name> <perturbations> <driver flags...>
  local S=$1 L=$2 N=$3 K=$4; shift 4
  pilot/run.sh python scripts/run_agent.py --scene $S --layouts-from $L --out ../outputs/pilot/${P}_${S}_${N} --perturbations $K "$@" > outputs/pilot/${P}_${S}_${N}.log 2>&1
  local rc=$?   # captured before the echo: "$?" inside the echo's command substitution was the substitution's status, so the 2026-10-11 chain logged "exit 0" for every run (amendment 1)
  echo "$(date '+%F %T') $S $N exit $rc (rows $(wc -l < outputs/pilot/${P}_${S}_${N}/plans.eval.jsonl 2>/dev/null || echo 0))" | tee -a outputs/pilot/${P}_chain.log
}
echo "$(date '+%F %T') chain start (prefix=$P, page sha1 $FROZEN_SHA1)" | tee -a outputs/pilot/${P}_chain.log
for S in scene2 scene1; do
  L=../outputs/pilot/transfer_scene2; [ $S = scene1 ] && L=../outputs/pilot/transfer_v2
  V11_STORE=../outputs/pilot/agent11_${S}_B2/store                                # Commission-once (relative to pilot/, where run.sh runs the driver; the 2026-10-11 chain had the root-relative path and crashed the arm, amendment 1): the v1.1 B2 store of the same scene (page: "from the v1.1 B2 store, then frozen")
  # --- pre-declared arms (page, "Arms and runs") ---
  run $S $L Full       3 --arm B2                                                 # headline: all kinds learn, recovery on, plan choice by the agent, policy d15
  run $S $L Fullrep    1 --arm B2                                                 # noise floor delta (k = 0 only, as the page)
  run $S $L Fullforced 1 --arm B2 --plan-choice forced --recovery off             # continuity with v1.1 (per plan)
  run $S $L B1         1 --arm B1                                                 # open-loop precedent
  run $S $L Frozenall  1 --arm B2 --memory-off B,T,E                              # every entry at its declared prior, no updates, no binding reuse, recovery on (user's decision 2026-10-11)
  run $S $L Commission 1 --arm B2 --store-init $V11_STORE --memory-freeze         # parameters measured once (loads read-only: another module version) (user's decision 2026-10-11)
  run $S $L noT        1 --arm B2 --memory-off T                                  # tool entries frozen
  run $S $L noE        1 --arm B2 --memory-off E                                  # no binding or exemplar reuse
  run $S $L A0         1 --arm B2 --recovery off                                  # value of recovery
  # --- amendment arms (B-0048, lambda-free headline: the frontier's end points and the identity ceiling) ---
  run $S $L neverask   1 --arm B2-noask                                           # never asks (v1.1 semantics: abstains instead of guessing)
  run $S $L alwaysask  1 --arm B2 --policy always-ask                             # asks about every unconfirmed target
  run $S $L askcontest 1 --arm B2 --policy ask-if-contested                       # KnowNo's rule: asks when the set has more than one candidate
  run $S $L oracleid   1 --arm B2-frozen --policy always-ask --ask-cost 0         # identity ceiling: free instant answers, memory frozen; evaluation only
  mv outputs/pilot/${P}_${S}_oracleid/store outputs/pilot/${P}_${S}_oracleid/store_DISCARDED_oracle 2>/dev/null   # the exception: this store is never reused
done
echo "$(date '+%F %T') chain done" | tee -a outputs/pilot/${P}_chain.log
# M-perm is an offline replay (outcomes permuted within signature), not a run of this chain.
