# Load test & cost (the inference-economics deliverable)

Proves the throughput/cost story: drive the self-hosted vLLM endpoint at increasing concurrency,
chart tokens/sec, and divide pod $/hr by tokens/hr.

## Run

```bash
pip install httpx

# 1. Sweep concurrency against the live pod
python loadtest.py \
  --base-url https://<pod>/v1 --api-key "$INFERENCE_API_KEY" \
  --model Qwen/Qwen3-14B --concurrencies 1,2,4,8,16,32 \
  --requests-per-level 32 --out results.json

# 2. Render the chart + markdown table (no external deps)
python plot_svg.py --results results.json --svg throughput-vs-concurrency.svg --md table.md

# 3. Cost per million output tokens
python cost.py --results results.json --pod-usd-per-hour 0.79
```

## Cost formula

```
cost_per_million_tokens = pod_$/hr / (peak_tokens/sec * 3600) * 1_000_000
```

## Files

- `loadtest.py` — asyncio concurrency sweep (streaming; records throughput, TTFT, e2e latency).
- `plot_svg.py` — dependency-free SVG line chart + markdown table from `results.json`.
- `cost.py` — cost-per-million-tokens calculator.
- `sample-results.json` — **illustrative** data (NVIDIA L4 24 GB, vLLM + prefix caching) so the
  README chart renders before you have a live pod. Replace with your real run.

The committed `throughput-vs-concurrency.svg` / `sample-table.md` were generated from
`sample-results.json` — regenerate them from `results.json` once the pod is live.
