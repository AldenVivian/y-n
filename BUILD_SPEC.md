# Build Spec — "Living Stories" (working title)

A self-hosted, stateful, branching interactive-fiction app. Users text fictional characters in a story written for them; their messages change the plot and how characters feel about them; they can rewind. The standout capability is **proactive characters** — characters that message the user *first*, unprompted, between sessions, generated from the story's current state.

> **Rename freely.** "Living Stories" is a placeholder. This document is the source of truth for the build; the conversation that produced it is not available to you, so everything you need should be here. If something is genuinely ambiguous, see **§12 Decisions needing human input** before guessing.

> **Revision note (2026-06-27, research-driven).** This spec was updated after a review of Y/n's App Store / Google Play / category user sentiment — see [`research/yn-user-research.md`](research/yn-user-research.md). Changes touch §1 (positioning), §6 (new `stories` columns: `proactive_enabled`, `model`, `sampling`, `is_mature`), §7.1 (durable-state memory anchor + anti-slop persona contract), §7.2 (`regenerate` + `export` endpoints, SSE reliability), §7.6 (relationship indicator + user controls), §10 (Phases 2–4 acceptance criteria), and §12.5 (recommended content-stance default). Every edit stays inside the v1 scope fenced in §11.

---

## 1. Project goal & why the architecture is shaped this way

This is a portfolio/demo project aimed at an audience that **self-hosts its own LLM inference and runs its own compute**. The whole point is to demonstrate three things at once:

1. **You can stand up and operate real inference infrastructure** — not glue a hosted API together.
2. **You can build a genuine product** on top of it (the branching, stateful story loop).
3. **You understand inference economics** — you can produce real throughput and cost-per-token numbers.

The proactive-characters feature is the differentiator: it converts a session-based game into an always-on relationship and directly targets re-engagement / time-in-app, which is the business metric the target audience cares about.

Keep the inference layer first-class. Everything else (DB, queue, frontend, deploy target) can be boring and conventional.

**Positioning (research-backed).** Lead the demo and README with the four things this design wins on — each maps to a top, verified complaint about Y/n or the broader AI-roleplay category (see [`research/yn-user-research.md`](research/yn-user-research.md)):

1. **No message caps or ads.** The #1 verified Y/n complaint is the daily message limit with escalating multi-hour cooldowns (15–20h). A self-hosted, non-commercial demo has no reason to impose them — so don't.
2. **Rewind = undo / regenerate / branch.** The append-only tree (§7.3) gives users a top-requested feature essentially for free.
3. **Proactive characters, with guardrails the incumbents lack** (§7.4) — "characters that message first / feel alive" is what the category is racing toward; the guardrails are what make it responsible.
4. **Self-hosted inference = filter control.** Blunt, inconsistent censorship is the category's #1 one-star driver; we own sampling and guardrails instead of inheriting a vendor's filter.

---

## 2. Priorities & hard constraints

**Respect these. They are not negotiable without human sign-off.**

- **C1 — Self-host generation.** All *story/character generation* must run on a model **we serve ourselves** (vLLM on a rented GPU). Do **not** call a hosted LLM API (OpenAI/Anthropic/Gemini/etc.) for generation. This is the core flex; using a hosted API defeats the project.
- **C2 — Vercel is fine for the frontend only.** Deploying the Next.js frontend to Vercel is acceptable. The differentiator is the self-hosted GPU behind it. Do not let the *inference* path depend on a serverless host.
- **C3 — Lightweight v1.** No fine-tuning, no recommendation system, no SMS, no native mobile push in v1. See §11. Ship the loop + proactive + metrics first.
- **C4 — State is append-only.** The story is a message **tree**, never a mutated linear log. Rewind branches; it never deletes. See §6 and §7.3.
- **C5 — Reproducible dev.** Local dev runs via `docker compose`. Pin **Python 3.12** (avoid 3.13/3.14 — known PATH/build friction). Node 20 LTS for the frontend.

---

## 3. Architecture

```
                        ┌─────────────────────────────┐
                        │   Next.js PWA  (Vercel)      │
                        │   - texting UI (SSE stream)  │
                        │   - web-push subscription    │
                        │   - Supabase auth client     │
                        └───────────┬─────────────────┘
                                    │ HTTPS / SSE
                                    ▼
                ┌───────────────────────────────────────┐
                │   FastAPI backend  (Fly.io / Railway)  │
                │   - JWT verify (Supabase JWKS)         │
                │   - story loop, rewind, SSE proxy      │
                └───┬──────────────┬───────────────┬─────┘
                    │              │               │
        ┌───────────▼───┐   ┌──────▼──────┐   ┌────▼─────────────────┐
        │ Supabase      │   │ Redis        │   │ Inference (vLLM)     │
        │ Postgres+Auth │   │ (Upstash)    │   │ Qwen3-14B on RunPod  │
        │ message tree  │   │ Celery broker│   │ OpenAI-compat + SSE  │
        └───────────────┘   └──────┬──────┘   │ bearer auth, HTTPS   │
                                   │           └──────────▲───────────┘
                       ┌───────────▼───────────┐          │
                       │ Celery worker + Beat   │──────────┘
                       │ - scan_for_proactive   │   (worker calls
                       │ - generate_proactive   │    inference directly)
                       │ - deliver_notification │
                       └───────────┬────────────┘
                                   │
                     ┌─────────────┴─────────────┐
                     ▼                           ▼
              Web Push (VAPID)            Email (Resend)
```

**Request paths**

- *Interactive turn:* client → FastAPI `POST /stories/{id}/messages` → backend builds prompt from the active thread + character state → streams from vLLM → proxies tokens to client over SSE → on completion, persists the new message node + state snapshot.
- *Proactive turn:* Celery Beat fires `scan_for_proactive_opportunities` on a schedule → enqueues `generate_proactive_message(story_id)` per eligible story → worker builds context, calls vLLM, inserts a proactive message node, updates state, enqueues `deliver_notification` → web push + email.

Both the API and the worker share one inference client and one set of prompt builders (in `backend/app/inference`).

---

## 4. Tech stack (decided)

| Layer | Choice | Notes |
|---|---|---|
| Inference model | **Qwen3-14B** (instruct) | 8–14B class holds character voice well and fits a single 24 GB card with KV-cache headroom. A roleplay fine-tune (e.g. a Mistral/Llama RP merge) is a stretch swap, license permitting. |
| Inference server | **vLLM** (OpenAI-compatible API) | Enable `--enable-prefix-caching`. SGLang (RadixAttention) is the stretch upgrade for prefix reuse across turns. |
| GPU host | **RunPod** persistent pod, 24 GB (L4/A10) or 40 GB (A100-40) | Persistent, not serverless — proactive jobs need inference reachable on a schedule. Lock behind a bearer token. |
| Backend | **FastAPI** (Python 3.12), async, SSE | Streams vLLM → client. |
| Queue / scheduler | **Celery + Celery Beat**, **Redis** broker (Upstash) | The proactive engine. |
| Database + Auth | **Supabase** (Postgres + Auth) | Backend verifies Supabase JWT via JWKS. pgvector available if recs stretch is built. |
| Frontend | **Next.js (App Router) + TypeScript + Tailwind**, PWA | Phone-framed texting UI. Deployed to Vercel. |
| Notifications | **Web Push (VAPID)** primary, **Resend** email fallback | No SMS in v1. |
| Observability | **vLLM Prometheus `/metrics` → Grafana** + load-test script | Produces the throughput/cost deliverable. |
| CI/CD | **GitHub Actions** | Build/push containers, run migrations, deploy. |
| Local dev | **docker-compose** | api + worker + beat + redis; DB/auth via Supabase cloud (or local Supabase). |

---

## 5. Repository structure (monorepo)

```
living-stories/
├── web/                      # Next.js PWA frontend
│   ├── app/                  # App Router routes
│   ├── components/           # texting UI, message bubbles, rewind panel
│   ├── lib/                  # supabase client, api client, push subscription
│   └── public/sw.js          # service worker (web push)
├── backend/                  # single Python project: API + worker + shared
│   ├── app/
│   │   ├── api/              # FastAPI routers
│   │   ├── worker/           # celery app, beat schedule, tasks
│   │   ├── core/             # config, db session, auth (JWKS), logging
│   │   ├── inference/        # vLLM client, prompt builders, sampling config
│   │   ├── models/           # pydantic schemas + SQL/ORM models
│   │   └── services/         # story service, state engine, delivery
│   ├── tests/
│   └── pyproject.toml
├── inference/                # vLLM deployment for RunPod
│   ├── Dockerfile
│   └── start.sh              # launch flags, model, prefix caching
├── tools/loadtest/           # k6 or asyncio load test + cost calculator
├── infra/
│   ├── docker-compose.yml    # local dev: api, worker, beat, redis
│   └── grafana/              # dashboard JSON
├── db/migrations/            # SQL migrations (or supabase/migrations)
├── .github/workflows/
├── README.md                 # MUST end with the metrics chart + cost math + arch diagram
└── BUILD_SPEC.md             # this file
```

The FastAPI app and the Celery worker live in **one** Python package and share `core`, `inference`, `models`, `services`. Two entrypoints, one codebase — do not duplicate the inference client or prompt logic.

---

## 6. Data model (Postgres)

Auth users come from Supabase `auth.users`. Everything below is application schema.

```sql
-- A playthrough.
create table stories (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references auth.users(id),
  title           text not null,
  premise         text not null,                 -- seed: setting + scenario
  current_node_id uuid,                           -- active leaf (the "you are here")
  created_at      timestamptz not null default now(),
  -- proactive bookkeeping:
  last_user_message_at      timestamptz,
  next_proactive_eligible_at timestamptz,         -- cooldown gate
  proactive_streak          int not null default 0, -- consecutive proactives w/o user reply
  open_threads    jsonb not null default '[]',    -- e.g. ["unanswered question from Mara"]
  proactive_enabled boolean not null default true, -- per-story proactive toggle (§7.4 guardrail; global toggle lives on the user profile)
  model           text not null default 'Qwen/Qwen3-14B', -- pinned per story so its voice stays stable across server/model upgrades
  sampling        jsonb not null default '{}',    -- frozen sampling overrides for this story (temp/top_p/penalties)
  is_mature       boolean not null default false  -- opt-in mature-content gate (see §12.5)
);

-- Characters in a story; persona drives generation.
create table characters (
  id            uuid primary key default gen_random_uuid(),
  story_id      uuid not null references stories(id) on delete cascade,
  name          text not null,
  persona       text not null,        -- system-prompt fragment: who they are, voice, goals
  created_at    timestamptz not null default now()
);

-- The message TREE. Each node points at its parent. Rewind = branch off an old node.
create table messages (
  id            uuid primary key default gen_random_uuid(),
  story_id      uuid not null references stories(id) on delete cascade,
  parent_id     uuid references messages(id),       -- null = root
  sender        text not null check (sender in ('user','character','narrator')),
  character_id  uuid references characters(id),     -- set when sender='character'
  content       text not null,
  is_proactive  boolean not null default false,     -- character reached out first
  -- World/relationship state AFTER this message. Rewinding restores this.
  state_snapshot jsonb not null default '{}',
  created_at    timestamptz not null default now()
);

create index on messages (story_id, parent_id);
create index on stories (next_proactive_eligible_at)
  where next_proactive_eligible_at is not null;
```

> **Why `model`/`sampling` are pinned per story:** a recurring, severe category complaint is personality/continuity loss after an app silently changes its model (the Replika "lobotomy" precedent). Pinning the served model + sampling config to the story keeps a playthrough's voice stable even when we upgrade the pod. The **global** proactive toggle (and quiet-hours / timezone) belong on a per-user profile/settings row, not on `stories`.

**`state_snapshot` shape** (per node — the affinity/flags as of that point):

```json
{
  "affinity": { "<character_id>": 42 },          // -100..100
  "flags":    { "<character_id>": ["jealous", "knows_secret"] },
  "plot":     { "act": 1, "location": "library" }
}
```

`rewind` does **not** rewrite history: it sets `stories.current_node_id` to an earlier node and new sends branch from there. The previous branch's nodes remain in the table. Affinity/plot is restored by reading the chosen node's `state_snapshot`.

**Row-Level Security:** enable RLS so a user can only read/write their own stories and their stories' children. The backend uses a service role for the worker; user-facing reads should go through RLS-scoped access.

---

## 7. Component specs

### 7.1 Inference service (vLLM)

- Serve **Qwen3-14B** via vLLM's OpenAI-compatible server on the RunPod pod, exposed over HTTPS, gated by a bearer token (`INFERENCE_API_KEY`).
- Launch flags (in `inference/start.sh`): model id, `--enable-prefix-caching` (story history is a huge shared prefix every turn — this is cheap throughput), reasonable `--max-model-len` (start 16384), `--gpu-memory-utilization` tuned to the card.
- **Sampling for narrative quality** (defaults; expose as config): `temperature 0.9`, `top_p 0.95`, `frequency_penalty 0.1`, `presence_penalty 0.1`. Higher penalties reduce "AI slop" (repetitive purple-prose clichés). Use **negative/system prompting** to suppress cliché filler.
- **Persona contract (anti-slop).** Every generation runs under a tight system-prompt contract per character: stay in voice, never narrate as the AI or break character, avoid repetition and stock filler phrases (including meta words like "variables"), and keep replies text-message length unless the scene clearly calls for more. "Robotic, repetitive dialogue" is a verified Y/n complaint and the category's most common immersion-killer — so treat dialogue quality as a Phase-2 acceptance bar (§10), not a tuning afterthought.
- **Context strategy v1:** keep the active window within ~8k–16k tokens. If the thread exceeds it, **truncate oldest** (keep persona + last N exchanges). A rolling summary is a stretch (§11), not v1.
- **Durable state must survive truncation (memory anchor).** Regardless of how many raw turns are dropped, every prompt always includes (a) each character's `persona`, and (b) a compact **State Header** rendered from the *current node's* `state_snapshot` — affinity values, active flags, and plot (act/location) — plus a short bulleted "established facts" list. Truncation may only ever drop *middle* raw exchanges; it must never drop the persona or the State Header. Memory is simultaneously the top praise theme *and* a top failure theme for Y/n and the whole category, so anchoring durable structured state is the highest-leverage v1 hardening — and it captures most of the benefit of rolling summarization without the complexity.

### 7.2 Backend API (FastAPI)

All routes except health require a valid Supabase JWT (verify via JWKS in `core/auth`).

| Method & path | Purpose |
|---|---|
| `GET /health` | Liveness. |
| `POST /stories` | Create a story from a `{premise}` (or a picked template). Generates an opening scene + initial characters + their personas; persists root node(s). Returns the story + opening thread. |
| `GET /stories` | List the user's stories. |
| `GET /stories/{id}` | Return the **active thread**: nodes from root down to `current_node_id` (see CTE below). |
| `POST /stories/{id}/messages` | Body `{content}`. Appends a `user` node as a child of `current_node_id`, builds the prompt, **streams** the character/narrator reply via **SSE**, then persists the reply node + updated `state_snapshot`, advances `current_node_id`, updates `last_user_message_at`, resets `proactive_streak`, recomputes `open_threads`, and sets `next_proactive_eligible_at`. |
| `POST /stories/{id}/rewind` | Body `{node_id}`. Validates the node belongs to the story, sets `current_node_id = node_id`. Returns the thread up to that node. New sends now branch from here. |
| `POST /stories/{id}/messages/{node_id}/regenerate` | Reroll a `character`/`narrator` node: re-run generation against the *same parent and prompt*, insert the result as a **sibling** (new child of `node_id`'s parent), and point `current_node_id` at it. The previous sibling is retained (it's the tree — free). Streams over SSE like `/messages`. Satisfies the top "regenerate / swipe between responses" request. |
| `GET /stories/{id}/branches` | (Optional) List branch points (nodes with >1 child) for a rewind UI. |
| `GET /stories/{id}/export` | Return the whole story as JSON (characters + the entire message tree, not just the active thread) for user-owned backup. Answers the category-wide "don't wipe my data" fear. |

**Active-thread retrieval** (recursive CTE, walk up from the leaf then reverse):

```sql
with recursive thread as (
  select * from messages where id = :current_node_id
  union all
  select m.* from messages m join thread t on m.id = t.parent_id
)
select * from thread order by created_at asc;
```

**SSE proxy pattern:** the endpoint opens a streaming completion against vLLM, yields `text/event-stream` chunks to the client as tokens arrive, accumulates the full text, and on stream end runs persistence in the same handler (or hands off to a small `services/story` function). Do **not** use HTML `<form>` semantics on the client; use fetch + `EventSource`/streamed response handling.

**Reliability (required):** the stream must never silently hang — "the app freezes / the bot stops responding" is a verified Y/n complaint. On upstream error or timeout, emit an explicit SSE error event so the client can surface it and offer retry. The server accumulates the reply independently of the client connection, so a completed generation is persisted (or cleanly discarded if it never produced output) **even if the client disconnects mid-stream** — never leave a half-written node as the active leaf.

### 7.3 Branching / rewind mechanic

- The "current position" is `stories.current_node_id`.
- Sending a message always creates a child of the current node, then the reply creates a child of *that*. So linear play is a degenerate tree (each node one child).
- Rewind = point `current_node_id` at an ancestor (or any node in the story). The next message creates a **new child**, producing a sibling branch. Nothing is deleted.
- State after any node is read from its `state_snapshot`; this is what makes rewind restore relationships/plot, not just text.

### 7.4 Proactive characters — the differentiator (build carefully)

Three Celery pieces in `backend/app/worker`:

**(a) `scan_for_proactive_opportunities`** — Celery Beat schedule, every ~5–15 min.
Selects candidate stories where **all** hold:
- `next_proactive_eligible_at <= now()` (cooldown elapsed), and
- `last_user_message_at <= now() - idle_threshold` (e.g. user idle ≥ 6–24h — tune), and
- `proactive_streak < max_streak` (e.g. < 2 — don't pile on with no reply), and
- there is something to say: `open_threads` non-empty **or** affinity-based hook exists.

For each candidate, enqueue `generate_proactive_message.delay(story_id)`. Keep the scan cheap (indexed query, no generation in the scan).

**(b) `generate_proactive_message(story_id)`** — worker task.
- Load the active thread tail, the relevant character's persona, current `state_snapshot`, and `open_threads`.
- Build a prompt instructing the character to send a short, in-character opener that references real story state (an unresolved thread, a recent beat, current affinity tone). Keep it short — a text message, not a monologue.
- Call vLLM (same inference client as the API).
- Insert a `messages` row with `is_proactive = true`, `parent_id = current_node_id`, sender `character`, the new `state_snapshot`, advance `current_node_id`.
- Bump `proactive_streak += 1`, set `next_proactive_eligible_at = now() + cooldown` (use **escalating backoff** as streak grows so unanswered stories quiet down).
- Enqueue `deliver_notification.delay(story_id, message_id)`.

**(c) `deliver_notification(story_id, message_id)`** — worker task.
- Send a **web push** to the user's stored subscriptions (VAPID), payload = character name + a teaser of the message + a deep link to the story thread.
- Also send an **email** via Resend as fallback.
- On 410/expired push subscription, delete it.

**Guardrails (must implement):**
- Cooldown + escalating backoff (above) so a churned/non-replying user isn't spammed.
- `max_streak` cap on consecutive proactive messages without a user reply.
- A user-facing **toggle** to disable proactive messages per story (and globally). Respect it in the scan.
- Quiet hours (optional but nice): don't deliver overnight in the user's timezone.

### 7.5 Delivery

- **Web Push:** generate a VAPID keypair once; ship the public key to the frontend; store push subscriptions in a `push_subscriptions` table keyed by user. Use a maintained web-push library on the backend.
- **Email:** Resend; a simple templated email with the teaser + link. You've got email-deliverability experience — set SPF/DKIM on the sending domain so these don't spam-folder.

```sql
create table push_subscriptions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references auth.users(id),
  endpoint   text not null unique,
  p256dh     text not null,
  auth       text not null,
  created_at timestamptz not null default now()
);
```

### 7.6 Frontend (Next.js PWA)

- App Router + TypeScript + Tailwind. **PWA** with a service worker for web push (request permission, register SW, POST the subscription to the backend).
- **Texting UI:** phone-framed chat surface, message bubbles distinguishing user / character / narrator, character name + avatar, **live streaming** of the character reply consuming the SSE stream (typing indicator → tokens fill in).
- **Rewind UI:** let the user tap a past message to "rewind to here," calling `POST /rewind`; visually indicate they've branched. (A branch tree view is optional polish.)
- **Regenerate / branch affordance:** let the user reroll the latest character reply (`/regenerate`) and swipe between alternate generations — these are siblings on the tree, the same branching primitive as rewind.
- **Relationship indicator:** show a lightweight per-character mood/affinity meter derived from `state_snapshot.affinity` (−100..100) and animate it when it shifts after a turn. Surfacing the relationship state is a big part of what makes characters "feel alive" — a top praised quality — and it's nearly free over data we already store.
- **Controls:** expose the per-story **proactive toggle**, **quiet hours**, the global proactive switch, and an **Export story** action (`/export`) in settings. Surfacing the proactive controls heads off the "unwanted/embarrassing notification" backlash seen across the category.
- **New story flow:** pick/enter a premise → calls `POST /stories` → drops into the opening scene.
- Auth via the Supabase client; attach the JWT to API calls.
- Deploy to Vercel (allowed per C2). For visual direction, build something intentional rather than default-looking; treat it like a real consumer app.

### 7.7 Auth

- Supabase Auth (email magic link or OAuth — your call).
- Backend validates the Supabase-issued JWT on every protected route via JWKS (`core/auth`). The Celery worker uses the Supabase **service role** for DB writes.

---

## 8. Observability & the metrics deliverable

This is half the impression — treat it as a shipped feature, not an afterthought.

- **Live dashboard:** scrape vLLM's Prometheus `/metrics` (running/waiting requests, KV-cache utilization, throughput, **TTFT**, end-to-end latency) into **Grafana** (Grafana Cloud free tier is fine). Commit the dashboard JSON to `infra/grafana/`.
- **The money chart:** `tools/loadtest/` — a **k6** or asyncio script that drives the inference endpoint at **increasing concurrency** and records tokens/sec and latency. Plus a small calculator: `cost_per_million_tokens = (pod_$/hr) / (tokens/hr)`.
- **README must end with:** (1) the architecture diagram, (2) a **throughput-vs-concurrency** chart showing how batching changes unit economics, and (3) the **cost-per-million-tokens** figure. This is the artifact that proves "I understand inference economics." The README should also *open* with the research-backed positioning from §1, so a reader meets the product story before the infra story.

---

## 9. Environment & configuration

**Backend / worker**
```
DATABASE_URL=                 # Supabase Postgres (pooled) connection string
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=    # worker DB writes
SUPABASE_JWKS_URL=            # JWT verification
REDIS_URL=                    # Upstash (Celery broker + result backend)
INFERENCE_BASE_URL=           # https RunPod vLLM endpoint
INFERENCE_API_KEY=            # bearer for vLLM
INFERENCE_MODEL=              # e.g. Qwen/Qwen3-14B
RESEND_API_KEY=
FROM_EMAIL=
VAPID_PUBLIC_KEY=
VAPID_PRIVATE_KEY=
VAPID_SUBJECT=                # mailto:you@domain
PROACTIVE_IDLE_HOURS=12       # tune
PROACTIVE_COOLDOWN_HOURS=24   # base cooldown; escalates with streak
PROACTIVE_MAX_STREAK=2
```

**Frontend (`NEXT_PUBLIC_*`)**
```
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
NEXT_PUBLIC_API_URL=
NEXT_PUBLIC_VAPID_PUBLIC_KEY=
```

Never commit secrets. Provide a `.env.example` for each app.

---

## 10. Build phases & acceptance criteria

Build in order; each phase should leave the system in a working, demoable state.

- **Phase 0 — Skeleton & infra.** Monorepo, `pyproject.toml`, `infra/docker-compose.yml` (api + worker + beat + redis), Supabase project, migrations applied, GitHub Actions CI (lint + build).
  *Done when:* `docker compose up` brings up a passing `GET /health`, the worker connects to Redis, and migrations are applied to Supabase.

- **Phase 1 — Inference online.** `inference/` Dockerfile + `start.sh`; deploy vLLM + Qwen3-14B to RunPod with bearer auth and prefix caching; implement `app/inference` client.
  *Done when:* a test script streams a completion through the backend inference client against the live pod.

- **Phase 2 — Core story loop (no proactive).** `POST /stories` (opening + characters), `POST /stories/{id}/messages` with SSE streaming and tree persistence + `state_snapshot` updates, `GET /stories/{id}` via the CTE.
  *Done when:* a full playthrough works over the API; messages are stored as a tree; affinity/plot in `state_snapshot` visibly evolves across turns; the **State Header** (persona + current affinity/flags/plot + established facts) is injected on every prompt and survives context truncation (a fact established early is still honored after the window has rolled); dialogue stays in character without obvious repetition/slop; and the SSE stream surfaces errors explicitly and persists the reply node even on mid-stream client disconnect.

- **Phase 3 — Rewind & regenerate.** `current_node_id`, branching on send-from-past-node, `POST /rewind`, and `POST /.../{node_id}/regenerate` (reroll as a sibling).
  *Done when:* rewinding to an earlier node and sending a different message yields a divergent branch while the original branch remains intact and its state is preserved; and regenerating a reply produces an alternate sibling the user can switch between, with no node deleted.

- **Phase 4 — Frontend.** Next.js PWA texting UI, Supabase auth, streaming bubbles, new-story flow, rewind + regenerate interaction, relationship indicator, settings (proactive toggle / quiet hours / export).
  *Done when:* a story is fully playable in the browser end-to-end, including rewind, regenerate, and a visible relationship state that updates across turns.

- **Phase 5 — Proactive characters.** Beat scan + `generate_proactive_message` + cooldown/backoff/streak guards + per-story toggle.
  *Done when:* leaving a story idle past the threshold causes a proactive in-character message to be generated and stored as a node; cooldown and `max_streak` are respected; the toggle suppresses it.

- **Phase 6 — Delivery.** Web push (VAPID) subscription + push send; Resend email fallback; expired-subscription cleanup.
  *Done when:* a generated proactive message fires a real web-push notification whose deep link opens the correct story thread; email fallback arrives and is not spam-foldered.

- **Phase 7 — Metrics & writeup.** Grafana dashboard from vLLM metrics; load-test producing the throughput/concurrency data + cost calculator; README finalized.
  *Done when:* README ends with the architecture diagram, the throughput-vs-concurrency chart, and the cost-per-million-tokens figure.

---

## 11. Out of scope for v1 (do not build unless asked)

- Fine-tuning the model.
- Recommendation / discovery system.
- SMS delivery.
- Native mobile push (FCM/APNs).
- Rolling context summarization (use truncation in v1).
- Multi-user shared stories.

**Stretch modules (clearly fenced; only after v1 ships):**

- **QLoRA fine-tune** on roleplay/IF data (axolotl or Unsloth), then load the LoRA adapter in vLLM. Biggest quality-per-effort upgrade.
- **Recommendation layer:** pgvector story embeddings + a ranking pass (Supabase supports pgvector).
- **SGLang swap** for RadixAttention prefix reuse, as an inference-efficiency showcase.

---

## 12. Decisions needing human input

Surface these to the human rather than guessing:

1. **GPU provider account, budget, and card size** (RunPod credit; 24 GB vs 40 GB). Affects `max-model-len` and batching headroom.
2. **Final model choice.** Default Qwen3-14B. If swapping to a roleplay fine-tune, confirm the **license** permits this use.
3. **Accounts/keys:** Supabase project, Upstash Redis, Resend (+ sending domain with SPF/DKIM), Vercel, GPU host.
4. **Domain** for the web app and the VAPID `mailto:` subject.
5. **Content boundaries & moderation.** The product is romance/fanfic-adjacent fiction. Decide the content policy, whether any age-gating or moderation is required, and document it before launch. This is a product/safety decision, not an implementation detail. *Research-backed default to confirm:* user reviews show both strong demand for creative freedom and concern about 18+ content reaching a young audience. Proposed minimal v1 stance — a single `is_mature` flag per story (§6) plus an opt-in UI gate and a posted content policy; **defer** automated moderation and age-verification to post-v1 (it's its own project and a regulatory rabbit hole). Confirm before shipping.
6. **Proactive timing defaults** (idle threshold, cooldown, max streak, quiet hours) — sensible defaults are in §9; confirm before shipping.

---

*End of spec.*
