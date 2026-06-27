"""Load test the self-hosted inference endpoint at increasing concurrency.

Drives vLLM's OpenAI-compatible /chat/completions with streaming, recording throughput
(tokens/sec), TTFT, and end-to-end latency per concurrency level. This produces the data for
the README's throughput-vs-concurrency chart and the cost-per-million-tokens figure.

Usage:
    pip install httpx
    python loadtest.py --base-url https://<pod>/v1 --api-key $INFERENCE_API_KEY \
        --model Qwen/Qwen3-14B --concurrencies 1,2,4,8,16,32 --requests-per-level 32 \
        --out results.json

Notes:
    * Token counts are approximated by counting streamed content chunks (≈1 token/chunk for vLLM).
    * Throughput at level C = total output tokens / wall-clock of that batch.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time

import httpx

DEFAULT_PROMPT = (
    "You are a witty character in an interactive story. The reader just walked into a "
    "candlelit library at midnight. Reply in character, about three sentences."
)


async def one_request(client: httpx.AsyncClient, url: str, headers: dict, payload: dict) -> dict:
    t0 = time.perf_counter()
    ttft: float | None = None
    tokens = 0
    async with client.stream("POST", url, headers=headers, json=payload) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
                delta = chunk["choices"][0]["delta"].get("content")
            except (json.JSONDecodeError, KeyError, IndexError):
                continue
            if delta:
                if ttft is None:
                    ttft = time.perf_counter() - t0
                tokens += 1
    e2e = time.perf_counter() - t0
    return {"ttft": ttft if ttft is not None else e2e, "e2e": e2e, "tokens": tokens}


def _pct(sorted_xs: list[float], p: float) -> float:
    if not sorted_xs:
        return 0.0
    return sorted_xs[min(len(sorted_xs) - 1, int(len(sorted_xs) * p))]


async def run_level(args, concurrency: int) -> dict:
    url = args.base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if args.api_key:
        headers["Authorization"] = f"Bearer {args.api_key}"
    payload = {
        "model": args.model,
        "messages": [{"role": "user", "content": args.prompt}],
        "stream": True,
        "max_tokens": args.max_tokens,
        "temperature": 0.9,
        "top_p": 0.95,
    }

    sem = asyncio.Semaphore(concurrency)

    async with httpx.AsyncClient(timeout=300) as client:

        async def worker() -> dict:
            async with sem:
                try:
                    return await one_request(client, url, headers, dict(payload))
                except Exception as exc:  # noqa: BLE001
                    return {"error": str(exc)}

        t0 = time.perf_counter()
        results = await asyncio.gather(*[worker() for _ in range(args.requests_per_level)])
        wall = time.perf_counter() - t0

    ok = [r for r in results if "error" not in r]
    errors = len(results) - len(ok)
    total_tokens = sum(r["tokens"] for r in ok)
    ttfts = sorted(r["ttft"] for r in ok)
    e2es = sorted(r["e2e"] for r in ok)
    return {
        "concurrency": concurrency,
        "requests": args.requests_per_level,
        "errors": errors,
        "wall_s": round(wall, 2),
        "total_tokens": total_tokens,
        "throughput_tok_s": round(total_tokens / wall, 1) if wall > 0 else 0.0,
        "ttft_p50_s": round(_pct(ttfts, 0.5), 3),
        "ttft_p95_s": round(_pct(ttfts, 0.95), 3),
        "e2e_p50_s": round(_pct(e2es, 0.5), 2),
        "e2e_p95_s": round(_pct(e2es, 0.95), 2),
    }


async def main_async(args) -> None:
    levels = [int(c) for c in args.concurrencies.split(",") if c.strip()]
    rows: list[dict] = []
    for c in levels:
        print(f"--- concurrency {c} ---", flush=True)
        row = await run_level(args, c)
        rows.append(row)
        print(
            f"  throughput={row['throughput_tok_s']} tok/s  "
            f"TTFT p50={row['ttft_p50_s']}s p95={row['ttft_p95_s']}s  "
            f"e2e p50={row['e2e_p50_s']}s  errors={row['errors']}",
            flush=True,
        )

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"model": args.model, "results": rows}, f, indent=2)
    print(f"\nWrote {args.out}")
    peak = max((r["throughput_tok_s"] for r in rows), default=0.0)
    print(f"Peak throughput: {peak} tok/s")


def main() -> None:
    ap = argparse.ArgumentParser(description="Inference load test (throughput vs concurrency)")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--model", default="Qwen/Qwen3-14B")
    ap.add_argument("--concurrencies", default="1,2,4,8,16,32")
    ap.add_argument("--requests-per-level", type=int, default=32)
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--out", default="results.json")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
