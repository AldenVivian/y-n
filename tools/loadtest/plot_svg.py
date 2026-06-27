"""Render throughput-vs-concurrency as a self-contained SVG (no external deps) + a markdown table.

Usage:
    python plot_svg.py --results results.json --svg throughput-vs-concurrency.svg --md table.md
"""

from __future__ import annotations

import argparse
import json

W, H, PAD = 680, 380, 56


def _x(i: int, n: int) -> float:
    return PAD + (i / (n - 1 if n > 1 else 1)) * (W - 2 * PAD)


def render_svg(results: list[dict], model: str) -> str:
    n = len(results)
    max_tps = max((r["throughput_tok_s"] for r in results), default=1.0) or 1.0
    pts = []
    for i, r in enumerate(results):
        x = _x(i, n)
        y = H - PAD - (r["throughput_tok_s"] / max_tps) * (H - 2 * PAD)
        pts.append((x, y, r))

    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
    circles = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#6d5ae6"/>'
        f'<text x="{x:.1f}" y="{y - 10:.1f}" font-size="11" text-anchor="middle" fill="#1a1623">'
        f'{r["throughput_tok_s"]:.0f}</text>'
        for x, y, r in pts
    )
    xlabels = "".join(
        f'<text x="{x:.1f}" y="{H - PAD + 18:.1f}" font-size="11" text-anchor="middle" '
        f'fill="#6b6480">{r["concurrency"]}</text>'
        for x, _, r in pts
    )
    gridlines = ""
    for g in range(0, 5):
        gy = H - PAD - g / 4 * (H - 2 * PAD)
        val = max_tps * g / 4
        gridlines += (
            f'<line x1="{PAD}" y1="{gy:.1f}" x2="{W - PAD}" y2="{gy:.1f}" '
            f'stroke="#e7e2f3"/>'
            f'<text x="{PAD - 8}" y="{gy + 4:.1f}" font-size="10" text-anchor="end" '
            f'fill="#9a93b5">{val:.0f}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="ui-sans-serif,system-ui,sans-serif">
  <rect width="{W}" height="{H}" fill="#faf7f2" rx="12"/>
  <text x="{W / 2:.0f}" y="28" font-size="15" font-weight="600" text-anchor="middle" fill="#1a1623">
    Throughput vs. concurrency — {model}
  </text>
  {gridlines}
  <line x1="{PAD}" y1="{H - PAD}" x2="{W - PAD}" y2="{H - PAD}" stroke="#9a93b5"/>
  <line x1="{PAD}" y1="{PAD}" x2="{PAD}" y2="{H - PAD}" stroke="#9a93b5"/>
  <polyline points="{polyline}" fill="none" stroke="#6d5ae6" stroke-width="2.5"/>
  {circles}
  {xlabels}
  <text x="{W / 2:.0f}" y="{H - 12}" font-size="12" text-anchor="middle" fill="#6b6480">concurrent requests</text>
  <text x="16" y="{H / 2:.0f}" font-size="12" text-anchor="middle" fill="#6b6480" transform="rotate(-90 16 {H / 2:.0f})">output tokens / sec</text>
</svg>
"""


def render_md(results: list[dict]) -> str:
    head = "| Concurrency | Throughput (tok/s) | TTFT p50 (s) | TTFT p95 (s) | e2e p50 (s) | Errors |\n"
    head += "|---:|---:|---:|---:|---:|---:|\n"
    rows = "".join(
        f"| {r['concurrency']} | {r['throughput_tok_s']} | {r['ttft_p50_s']} | "
        f"{r['ttft_p95_s']} | {r['e2e_p50_s']} | {r['errors']} |\n"
        for r in results
    )
    return head + rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results.json")
    ap.add_argument("--svg", default="throughput-vs-concurrency.svg")
    ap.add_argument("--md", default="table.md")
    args = ap.parse_args()

    with open(args.results, encoding="utf-8") as f:
        data = json.load(f)
    results = data["results"]
    model = data.get("model", "model")

    with open(args.svg, "w", encoding="utf-8") as f:
        f.write(render_svg(results, model))
    with open(args.md, "w", encoding="utf-8") as f:
        f.write(render_md(results))
    print(f"Wrote {args.svg} and {args.md}")


if __name__ == "__main__":
    main()
