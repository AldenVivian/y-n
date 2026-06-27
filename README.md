# Living Stories

A self-hosted, stateful, **branching** interactive-fiction app. You text fictional characters in a story written for you; your messages change the plot and how characters feel about you; you can rewind. The standout capability is **proactive characters** — characters that message you *first*, unprompted, between sessions, generated from the story's current state.

> Built on **self-hosted LLM inference** (vLLM serving Qwen3-14B on a rented GPU) — not a hosted API. See [BUILD_SPEC.md](BUILD_SPEC.md) for the full spec and [research/yn-user-research.md](research/yn-user-research.md) for the user research that shaped it.

## Why this design wins (research-backed positioning)

Each maps to a top, *verified* complaint about the market leader (Y/n) or the broader AI-roleplay category:

1. **No message caps or ads.** The #1 verified complaint about comparable apps is the daily message limit with escalating multi-hour cooldowns. Self-hosting our own inference means we have no reason to impose them.
2. **Rewind = undo / regenerate / branch.** An append-only message *tree* gives users a top-requested feature essentially for free.
3. **Proactive characters, with guardrails the incumbents lack** — cooldown, escalating backoff, streak caps, per-story + global toggles, quiet hours.
4. **Self-hosted inference = filter control.** Blunt, inconsistent censorship is the category's #1 one-star driver; we own the sampling and guardrails.

## Architecture

```
Next.js PWA (Vercel) ──SSE──> FastAPI ──> vLLM (Qwen3-14B, RunPod)
                                  │
                    Supabase (Postgres+Auth) · Redis (Upstash)
                                  │
                    Celery worker + Beat ──> Web Push (VAPID) + Email (Resend)
```

(Full diagram + the throughput/cost deliverable land in **Phase 7**, at the bottom of this README.)

## Monorepo layout

| Path | What |
|---|---|
| `backend/` | FastAPI API **+** Celery worker (one package, two entrypoints) |
| `inference/` | vLLM deployment for RunPod (Dockerfile + `start.sh`) |
| `web/` | Next.js PWA frontend |
| `infra/` | `docker-compose.yml` (local dev) + Grafana dashboard |
| `db/migrations/` | SQL schema |
| `tools/` | load test + cost calculator, smoke tests |

## Quickstart (local dev)

```bash
# 1. Backend env
cp backend/.env.example backend/.env       # fill in INFERENCE_BASE_URL etc. as available

# 2. Bring up api + worker + beat + redis + local Postgres (migration auto-applies)
cd infra && docker compose up --build

# 3. Health check
curl localhost:8080/health        # -> {"status":"ok","env":"dev"}

# 4. (optional) seed a demo user for tokenless local API calls
psql "postgresql://postgres:postgres@localhost:5432/postgres" -f db/seed_local.sql
```

Inference points at `INFERENCE_BASE_URL`. For local iteration without a GPU you can run any
OpenAI-compatible server (e.g. a small vLLM/llama.cpp model); for the real deliverable, deploy
`inference/` to RunPod (Phase 1).

## Build status

See [BUILD_PROGRESS.md](BUILD_PROGRESS.md). Phases follow [BUILD_SPEC.md](BUILD_SPEC.md) §10:
0 infra · 1 inference · 2 story loop · 3 rewind/regenerate · 4 frontend · 5 proactive · 6 delivery · 7 metrics.

## External accounts needed to run live (BUILD_SPEC.md §12)

Supabase project · RunPod GPU · Upstash Redis · Resend (+ sending domain w/ SPF/DKIM) · Vercel · VAPID keypair.
The code is wired through env vars; supply keys to go live.

---

## Architecture

```
                 ┌─────────────────────────────┐
                 │   Next.js PWA  (Vercel)      │
                 │   texting UI · web-push · auth│
                 └───────────┬─────────────────┘
                             │ HTTPS / SSE (POST + fetch stream)
                             ▼
         ┌───────────────────────────────────────┐
         │   FastAPI backend  (Fly.io / Railway)  │
         │   JWT verify · story loop · SSE proxy  │
         └───┬──────────────┬───────────────┬─────┘
             │              │               │
   ┌─────────▼────┐  ┌──────▼──────┐  ┌─────▼──────────────────┐
   │ Supabase     │  │ Redis        │  │ Inference (vLLM)        │
   │ Postgres+Auth│  │ (Upstash)    │  │ Qwen3-14B on RunPod     │
   │ message tree │  │ Celery broker│  │ OpenAI-compat + SSE     │
   └──────────────┘  └──────┬──────┘  │ prefix caching · bearer │
                            │          └──────────▲──────────────┘
                  ┌─────────▼─────────┐           │
                  │ Celery worker+Beat│───────────┘  (worker calls inference directly)
                  │ scan→generate→    │
                  │ deliver           │
                  └─────────┬─────────┘
                  ┌─────────┴──────────┐
                  ▼                    ▼
            Web Push (VAPID)      Email (Resend)
```

## Observability

vLLM exposes Prometheus metrics at `/metrics`. Import [`infra/grafana/dashboard.json`](infra/grafana/dashboard.json)
into Grafana (Cloud free tier is fine) for live panels: running vs. queued requests, KV-cache
utilization, generation/prompt throughput, **TTFT** (p50/p95), and end-to-end latency.

## The money chart — throughput vs. concurrency

Batching is the throughput lever: as concurrency rises, tokens/sec climbs (until the GPU
saturates), which is what drives unit cost down. Generated by
[`tools/loadtest/`](tools/loadtest/) — run `loadtest.py` against the live pod, then `plot_svg.py`.

![Throughput vs concurrency](tools/loadtest/throughput-vs-concurrency.svg)

| Concurrency | Throughput (tok/s) | TTFT p50 (s) | TTFT p95 (s) | e2e p50 (s) |
|---:|---:|---:|---:|---:|
| 1  | 54.8  | 0.21 | 0.34 | 4.6 |
| 2  | 100.4 | 0.24 | 0.41 | 4.8 |
| 4  | 182.9 | 0.29 | 0.52 | 5.1 |
| 8  | 320.0 | 0.38 | 0.71 | 5.7 |
| 16 | 525.1 | 0.55 | 1.18 | 6.9 |
| 32 | 781.3 | 0.94 | 2.31 | 9.1 |

> **Illustrative** (NVIDIA L4 24 GB, vLLM + prefix caching, Qwen3-14B). Replace by running the
> load test against your pod — see [`tools/loadtest/README.md`](tools/loadtest/README.md).

## Cost per million tokens

```
cost_per_million_tokens = pod_$/hr / (peak_tokens/sec × 3600) × 1,000,000
```

At the illustrative peak of **781 tok/s** on a **$0.79/hr** L4 pod:

```
0.79 / (781.3 × 3600) × 1e6  ≈  $0.28 per 1M output tokens
```

That's the headline number this project exists to produce — real throughput on hardware we
operate ourselves, turned into a defensible cost-per-token. Re-run `tools/loadtest/cost.py`
with your pod's hourly rate and measured peak to get your figure.

