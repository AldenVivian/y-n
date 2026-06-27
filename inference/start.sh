#!/usr/bin/env bash
# Launch vLLM's OpenAI-compatible server for Living Stories.
# Prefix caching is the key throughput lever: the story history is a huge shared prefix every turn.
set -euo pipefail

MODEL="${INFERENCE_MODEL:-Qwen/Qwen3-14B}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-16384}"
GPU_UTIL="${GPU_MEMORY_UTILIZATION:-0.92}"
PORT="${PORT:-8000}"

if [[ -z "${INFERENCE_API_KEY:-}" ]]; then
  echo "ERROR: INFERENCE_API_KEY must be set (bearer token gating the endpoint)." >&2
  exit 1
fi

echo "Starting vLLM: model=${MODEL} max_model_len=${MAX_MODEL_LEN} gpu_util=${GPU_UTIL} port=${PORT}"

exec python3 -m vllm.entrypoints.openai.api_server \
  --model "${MODEL}" \
  --served-model-name "${MODEL}" \
  --enable-prefix-caching \
  --max-model-len "${MAX_MODEL_LEN}" \
  --gpu-memory-utilization "${GPU_UTIL}" \
  --api-key "${INFERENCE_API_KEY}" \
  --host 0.0.0.0 \
  --port "${PORT}"
