#!/usr/bin/env bash
# Usage: compare_all.sh record|replay ; every pair must print IDENTICAL.
set -u; cd /data/home/yanzezhang/Documents/RoboticAgent/Friday; K=$1; fail=0
for S in scene2 scene1; do for A in B0 B1 B2; do
  pilot/run.sh python scripts/compare_equiv.py --a ../outputs/pilot/c1gate_${K}_${S}_${A} --b ../outputs/pilot/agent11_${S}_${A} --prefix --cross-version --out ../outputs/pilot/c1gate_${K}_${S}_${A}.compare.json || fail=1
done; done
echo "compare $K: $([ $fail = 0 ] && echo ALL IDENTICAL || echo SOME DIFFERENT)"; exit $fail
