#!/usr/bin/env bash
# pkg.sh BASE_LABEL HEAD_LABEL  -- snapshot HEAD_LABEL now and write review-BASE..HEAD.diff (file list, line counts, full unified diff with 10 context lines).
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; B="$W/snapshots/$1"; H="$("$W/snap.sh" "$2")"; OUT="$W/review-$1..$2.diff"
{ echo "# Review package: $1 -> $2 (snapshot diff; no git in this repository)"; echo; echo "## Changed files"; (cd "$W/snapshots" && diff -rqN "$1" "$2" | sed "s#$1/##; s#$2/##" || true); echo
  echo "## Full diff (unified, 10 context lines)"; (cd "$W/snapshots" && diff -ruN -U10 "$1" "$2" || true); } > "$OUT"
echo "$OUT"; wc -l "$OUT" | cut -d' ' -f1
