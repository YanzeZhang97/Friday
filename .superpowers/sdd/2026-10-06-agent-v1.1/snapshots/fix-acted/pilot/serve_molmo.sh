#!/usr/bin/env bash
# ASPIRE's Molmo pointing server (vLLM, OpenAI-compatible) for the grounding comparison: start | stop | status.
# tmux session cap-molmo, GPU $MOLMO_GPU (0), port 8122, venv ASPIRE/aspire/sim/.venv-molmo (vllm==0.15.0, ASPIRE's `molmo` extra).
# Flags follow ASPIRE's scripts/common/start_perception_servers.sh except the sizes: ASPIRE allows 36864 batched tokens and two
# images per prompt, which made the profiling pass OOM on a shared 32 GB card; the pilot sends one image and a short prompt per
# request, so the context is capped (MOLMO_MAX_LEN 8192, one image is well under that), the prefill chunk is MOLMO_BATCH_TOKENS (8192, it must hold one whole image
# item) and the memory budget is MOLMO_GPU_UTIL (0.85 of the card). Video is disabled: vLLM profiles the largest
# modality, and a maximum-size video item is what blew the memory on the first attempts.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASPIRE_ROOT="${ASPIRE_ROOT:-$(cd "$HERE/../../ASPIRE" && pwd)}"
VENV="$ASPIRE_ROOT/aspire/sim/.venv-molmo"
GPU="${MOLMO_GPU:-0}"; PORT="${MOLMO_PORT:-8122}"; UTIL="${MOLMO_GPU_UTIL:-0.85}"; MAXLEN="${MOLMO_MAX_LEN:-8192}"; BATCH="${MOLMO_BATCH_TOKENS:-8192}"; LOG="$HOME/.cache/cap_molmo.log"
MODEL="${MOLMO_MODEL:-allenai/Molmo2-8B}"
health() { curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:$PORT/v1/models"; }
case "${1:-status}" in
  start)
    [ "$(health)" = "200" ] && { echo "already up on $PORT"; exit 0; }
    [ -x "$VENV/bin/vllm" ] || { echo "no vllm at $VENV/bin/vllm"; exit 1; }
    tmux kill-session -t cap-molmo 2>/dev/null
    CMD="cd '$ASPIRE_ROOT' && env -i HOME='$HOME' USER='${USER:-}' PATH='$VENV/bin:/usr/local/bin:/usr/bin:/bin' CUDA_VISIBLE_DEVICES=$GPU HF_HUB_OFFLINE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True"
    CMD="$CMD '$VENV/bin/vllm' serve '$MODEL' --trust-remote-code --host 127.0.0.1 --port $PORT --dtype bfloat16"
    CMD="$CMD --max-model-len $MAXLEN --max-num-batched-tokens $BATCH --max-num-seqs 2 --limit-mm-per-prompt '{\"image\": 1, \"video\": 0}' --gpu-memory-utilization $UTIL > '$LOG' 2>&1"
    tmux new-session -d -s cap-molmo "$CMD"
    for _ in $(seq 1 240); do sleep 5; [ "$(health)" = "200" ] && { echo "up on $PORT"; exit 0; }; tmux has-session -t cap-molmo 2>/dev/null || break; done
    echo "did not come up, see $LOG"; exit 1 ;;
  stop) tmux kill-session -t cap-molmo 2>/dev/null && echo stopped || echo "not running" ;;
  status) [ "$(health)" = "200" ] && echo "up on $PORT" || echo "down" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
