"""Cost-per-million-tokens calculator — the inference-economics deliverable.

    cost_per_million_tokens = pod_$/hr / (tokens/hr)

Usage:
    python cost.py --results results.json --pod-usd-per-hour 0.79
    python cost.py --peak-tok-s 2200 --pod-usd-per-hour 0.79
"""

from __future__ import annotations

import argparse
import json


def compute(peak_tok_s: float, pod_usd_per_hour: float) -> dict:
    tokens_per_hour = peak_tok_s * 3600.0
    cost_per_m = (pod_usd_per_hour / tokens_per_hour) * 1_000_000 if tokens_per_hour else float("inf")
    return {
        "peak_tok_s": peak_tok_s,
        "tokens_per_hour": round(tokens_per_hour),
        "pod_usd_per_hour": pod_usd_per_hour,
        "cost_per_million_tokens_usd": round(cost_per_m, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Cost per million tokens")
    ap.add_argument("--results", help="results.json from loadtest.py (uses peak throughput)")
    ap.add_argument("--peak-tok-s", type=float, help="override peak tokens/sec")
    ap.add_argument("--pod-usd-per-hour", type=float, required=True)
    args = ap.parse_args()

    peak = args.peak_tok_s
    if peak is None:
        if not args.results:
            ap.error("provide --peak-tok-s or --results")
        with open(args.results, encoding="utf-8") as f:
            data = json.load(f)
        peak = max((r["throughput_tok_s"] for r in data["results"]), default=0.0)

    out = compute(peak, args.pod_usd_per_hour)
    print(json.dumps(out, indent=2))
    print(
        f"\n~ ${out['cost_per_million_tokens_usd']} per 1M output tokens "
        f"at {out['peak_tok_s']} tok/s on a ${out['pod_usd_per_hour']}/hr pod."
    )


if __name__ == "__main__":
    main()
