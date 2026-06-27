# Build Progress — Living Stories

> Durable checkpoint for the autonomous build loop. Each iteration: read this, do the next unchecked work, update this file. Mirrors the phases in [BUILD_SPEC.md](BUILD_SPEC.md) §10.

**Convention:** `[ ]` todo · `[x]` done · `[!]` blocked on a human/external account (§12).

**✅ ALL 8 PHASES COMPLETE (code).** Validated locally: backend imports with all 12 routes
registered + 3 Celery tasks; `ruff check` clean + `ruff format --check` clean; web `next build`
passes. Only live, account-gated steps remain (`[!]` items) — deploying to RunPod/Supabase/
Vercel and supplying VAPID/Resend keys. Nothing committed (left as local changes per request).

## Phase 0 — Skeleton & infra ✅
- [x] Monorepo layout (`backend/`, `web/`(env only), `inference/`, `infra/`, `db/`, `tools/`, `.github/`)
- [x] `backend/pyproject.toml` (Python 3.12 deps) + `backend/Dockerfile`
- [x] `backend/app/core` — config, db (async SQLAlchemy), auth (JWKS + dev bypass), logging
- [x] `backend/app/api/main.py` — FastAPI app + `GET /health` (resilient router imports)
- [x] `db/migrations/0001_init.sql` — schema incl. research-driven columns + RLS + Supabase shims
- [x] `db/seed_local.sql` — demo user for tokenless local dev
- [x] `infra/docker-compose.yml` — api + worker + beat + redis + local db
- [x] `.github/workflows/ci.yml` — ruff + migration apply + image build + web build
- [x] `.env.example` for backend + web, `.gitignore`, `README.md` skeleton
- [!] Live Supabase project / migrations applied to cloud (needs account, §12.3)

## Phase 1 — Inference online ✅ (code; deploy blocked)
- [x] `inference/Dockerfile` + `start.sh` (vLLM, Qwen3-14B, prefix caching, bearer auth) + README
- [x] `backend/app/inference/client.py` — async streaming OpenAI-compatible client (+ ctx mgr)
- [x] `backend/app/inference/prompts.py` — persona contract, State Header, setup/proactive/state-update builders, speaker parse
- [x] `backend/app/inference/sampling.py` — sampling config + per-story overrides
- [x] `tools/smoke/inference_smoke.py` — stream a completion through the client
- [!] Deploy pod to RunPod + reachable endpoint (needs GPU account, §12.1)

## Phase 2 — Core story loop ✅
- [x] `backend/app/models/db.py` (ORM) + `schemas.py` (pydantic)
- [x] `backend/app/services/state_engine.py` — State Header + affinity/flags/plot delta application
- [x] `backend/app/services/story_service.py` — create story, CTE thread, streaming turn w/ live speaker detection + state evolution
- [x] `backend/app/api/routers/stories.py` — `POST /stories`, `GET /stories`, `GET /stories/{id}`, `POST /stories/{id}/messages` (SSE)
- [x] Router wired into `main.py`

## Phase 3 — Rewind & regenerate ✅
- [x] `POST /stories/{id}/rewind` (restores snapshot + open_threads)
- [x] `POST /stories/{id}/messages/{node_id}/regenerate` (sibling reroll, SSE, shared `_run_generation`)
- [x] `GET /stories/{id}/branches`, `GET /stories/{id}/export`

## Phase 4 — Frontend (Next.js PWA) ✅ (code; `next build` verification pending)
- [x] App Router scaffold + Tailwind + PWA manifest + service worker
- [x] Supabase auth client + API client (JWT) + SSE consumption helper (POST+fetch streaming)
- [x] Texting UI with streaming bubbles + typing indicator + mid-stream speaker attribution
- [x] Rewind + regenerate interactions
- [x] Relationship/affinity indicator (`RelationshipBar`)
- [x] New-story flow + settings (proactive toggle, push, export)
- [x] Backend: `PATCH /stories/{id}/proactive` per-story toggle (needed by settings)
- [x] `npm run build` verified (Next 14.2; fixed a TS `BufferSource` cast in `lib/push.ts`)
- [!] Deploy to Vercel (needs account, §12.3)

## Phase 5 — Proactive characters ✅
- [x] `backend/app/worker/celery_app.py` + beat schedule (scan every N min)
- [x] `scan_for_proactive_opportunities` (cheap indexed candidate query)
- [x] `generate_proactive_message` (+ cooldown/escalating backoff/streak cap/per-story+global toggle/quiet hours)
- [x] Loop-safe `worker_session` (NullPool) for asyncio.run tasks
- [x] Per-story toggle endpoint (Phase 4). Global toggle lives on `profiles` — profile endpoint TODO in Phase 6.

## Phase 6 — Delivery ✅
- [x] `backend/app/services/delivery.py` — web push (VAPID, via pywebpush) + Resend email
- [x] `deliver_notification` task + expired-subscription (404/410) cleanup
- [x] `POST /push/subscribe`, `DELETE /push/subscribe`, `GET /push/vapid-public-key`
- [x] `GET/PUT /profile` — global proactive toggle + quiet hours + timezone (closes the Phase-5 gap)
- [x] `auth.users` shim gains an `email` column locally (no-op on Supabase) for email delivery
- [!] VAPID keys, Resend domain w/ SPF/DKIM (needs accounts, §12.3)

## Phase 7 — Metrics & writeup ✅
- [x] `infra/grafana/dashboard.json` — running/waiting, KV-cache, throughput, TTFT, e2e latency (valid JSON)
- [x] `tools/loadtest/` — asyncio concurrency sweep + dependency-free SVG chart + cost calculator (cost.py/plot_svg.py run clean)
- [x] `tools/loadtest/sample-results.json` + generated `throughput-vs-concurrency.svg` (illustrative)
- [x] Finalized `README.md` (positioning → arch diagram → throughput chart → ~$0.28/Mtok example)
- [!] Real numbers require a live RunPod pod (needs GPU account, §12.1)

---
_Last updated: ALL PHASES (0–7) complete and locally validated. Remaining work is account-gated live deployment only. Loop finished._
