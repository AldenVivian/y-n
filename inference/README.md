# Inference — vLLM serving Qwen3-14B

Self-hosted, OpenAI-compatible inference. This is the core flex of the project (BUILD_SPEC.md §2 C1):
**all story/character generation runs on a model we serve ourselves**, never a hosted API.

## What it is

`Dockerfile` builds on `vllm/vllm-openai` and runs `start.sh`, which launches vLLM with:

- `--enable-prefix-caching` — the story history is a huge shared prefix on every turn; caching it is cheap throughput.
- `--max-model-len 16384` — start here; raise if KV-cache headroom allows.
- `--gpu-memory-utilization 0.92` — tune to the card (24 GB L4/A10 or 40 GB A100-40).
- `--api-key $INFERENCE_API_KEY` — bearer token gating the endpoint.

## Deploy to RunPod (BUILD_SPEC.md §12.1)

1. Create a **persistent** pod (not serverless — proactive jobs need it reachable on a schedule) with a 24 GB or 40 GB GPU.
2. Build/push this image, or run `vllm/vllm-openai` directly with the `start.sh` flags as the container command.
3. Set env: `INFERENCE_MODEL=Qwen/Qwen3-14B`, `INFERENCE_API_KEY=<random secret>`, and `HF_TOKEN` if needed.
4. Expose port 8000 over HTTPS. Point the backend's `INFERENCE_BASE_URL` at `https://<pod>/v1` and `INFERENCE_API_KEY` at the same secret.

## Stretch (post-v1)

- Swap to **SGLang** (RadixAttention) for cross-turn prefix reuse.
- Load a **QLoRA roleplay adapter** in vLLM (`--enable-lora`), license permitting.

## Local iteration without a GPU

Point `INFERENCE_BASE_URL` at any OpenAI-compatible server (a small vLLM/llama.cpp/Ollama-OpenAI shim).
Then run the smoke test: `cd backend && python -m tools_smoke` — see `tools/smoke/inference_smoke.py`.
