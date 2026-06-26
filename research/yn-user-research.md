# User Research & Feature Recommendations — Living Stories

> **Generated:** 2026-06-27 · **Method:** parallel multi-agent web sweep (Apple App Store, Google Play, social, press, AI-roleplay category) with an independent adversarial fact-check pass on every Y/n-attributed claim. **24 claims checked → 22 confirmed, 2 corrected, 0 unverifiable.**
>
> **Disambiguation note:** "y/n" is a ubiquitous fanfiction term ("your name"). Generic fanfic chatter was deliberately excluded; only evidence tied to **App Store ID `6744907251`** / **Android package `com.emittance.draco_is_typing`** / **developer Emittance Inc.** is treated as Y/n-specific.
>
> **Known limitation:** the dedicated *competitor-reviews* research agent failed (returned a placeholder), so competitor sentiment here is sourced from the category-pain-points sweep — solid but single-angle. Google Play review text and Reddit could not be fetched directly (JS SPA / blocked crawler); Android + Reddit sentiment is secondhand via aggregators. Treat exact counts as approximate; themes are strongly corroborated.

---

## 1. Executive summary

- **Lead with what our architecture already wins.** Three of the category's hardest problems are things our spec solves by design: (a) **rewind / regenerate** is native to our append-only message tree; (b) **"characters that feel alive"** is literally our proactive-characters differentiator; (c) **filter friction** is mitigated because we self-host inference (Qwen3-14B on vLLM) and control sampling/guardrails rather than inheriting a vendor's blunt filter. These should be the headline demo angles.
- **The #1 verified Y/n complaint — by a wide margin — is the daily message limit with escalating multi-hour cooldowns** (reviewers cite 15, 17, 18, 20+ hours), worsened by an update that removed previously-unlimited messaging. For a *self-hosted, non-commercial portfolio demo* this is a gift: we have **no reason to impose punitive caps**, so a generous/uncapped free experience is both trivially in-scope and our strongest differentiator versus the real app.
- **Memory quality is the top praise theme AND a recurring failure theme** across Y/n and the whole category. Our v1 state model (affinity + flags + plot `state_snapshot`, truncate-oldest at ~8–16k tokens) is a **known weak point** under long sessions. Highest-leverage v1 hardening: make the structured `state_snapshot` (affinity/flags/plot) *always* survive context truncation, so the durable facts persist even when raw turns are dropped.
- **"AI slop" / robotic, repetitive dialogue** (Y/n reviewers cite overuse of the word "variables," over-explaining, breaking character) is a category-wide immersion killer. Our spec already targets this with tuned sampling (temp 0.9, top_p 0.95, freq/presence penalties). Treat anti-slop sampling + a tight system-prompt persona contract as a Phase-2 quality bar, not an afterthought.
- **The "watch an ad to refill" request is the most common *constructive* monetization suggestion** on Y/n — but it is moot for us (no ads, no paywall). We satisfy the underlying desire (keep playing) for free. Worth noting in the writeup as "the pain users begged for a workaround to, we removed entirely."
- **Proactive-but-controllable is the right read of the category.** Demand for "characters that message first" is real and growing (Character.AI shipped story-advancing messages in 2025), but the category's other lesson is that *unwanted/embarrassing notifications* and *engagement-maxing* breed backlash. Our guardrails (cooldown, escalating backoff, streak cap, per-story + global toggle, quiet hours) are exactly the maturity the category lacks — build and demo them as guardrails, not just as a feature.
- **Edit / regenerate / swipe-between-responses** is a top category feature request that Y/n already ships (hold-to-edit + reroll). Our message tree makes per-node regeneration and branching cheap — implement it in Phase 3/4 to reach parity and showcase the tree.
- **Be honest about thin direct data.** The verbatim review corpus is overwhelmingly **Apple App Store (US)**; Google Play and Reddit review text could not be fetched directly (JS SPA / blocked crawler), so Android and Reddit sentiment is largely secondhand via aggregators. Star *values* are consistent (~4.5 iOS, ~4.1 Android); *counts* vary by snapshot.

---

## 2. What Y/n is & its traction

**Verified facts (fact-check: confirmed / strong evidence):**

- Y/n is a **YC Summer 2023** company, San Francisco, ~5 employees, developed by **Emittance Inc.** Co-founders **Gabriel Birnbaum** (ex-first product designer at Substack) and **Eric Meier** (ex-Slite/Liveblocks), who previously built the AI photo app **Can of Soup**. (Emittance's App Store developer page lists exactly two apps — Y/n and Can of Soup — which is the key disambiguation from generic fanfiction.)
- **The product:** reader-insert interactive fiction in a texting/chat format. Official App Store description (verbatim, confirmed): *"On Y/n, you play a character in a story. Your choices change the story and how characters feel about you – so no two playthroughs are the same (but you can rewind)."* Genres span romance, drama, fanfiction, mystery, fantasy, fluff, angst.
- **Store identity:** iOS App Store ID **6744907251**, subtitle **"Interactive Stories,"** category **Books**, rated **13+** (note: one social-sentiment source cites 17+ — see gaps), **Free with In-App Purchases**: **Y/n+ Weekly $4.99**, **Y/n+ Monthly $14.99**. Latest iOS version noted **1.0.37** ("You can now archive stories and view your liked stories"). Android package **`com.emittance.draco_is_typing`** (originally launched as **"Draco is typing…"**, later rebranded to Y/n — same app).
- **Ratings:** US App Store **4.5 / 5 from ~3,000 (3K) ratings** (confirmed against the live listing). GB storefront **4.1 / 5 from 438 ratings** (confirmed; regional variance is real). Google Play **~4.13 / 5 from ~670 ratings** (confirmed but **moderate** — single aggregator, AppBrain).

**Self-reported / unconfirmed — flag explicitly:**

- **"Users average almost 4 hours/day," "reached #4 in Books," "raised $14M from top VCs"** — these come **only from Y/n's own YC job listing** (company recruiting copy). No independent funding announcement, Crunchbase deal, or tech-press piece was found. Treat the $14M and 4-hours figures as **self-reported, unverified.**
- **Download counts:** Apple does not publish them. AppBrain reports **~70K Android installs (~12K in trailing 30 days)** and the MWM tracker cites **250k+** total — both aggregator estimates, **moderate confidence.** First iOS release **April 22, 2025** (MWM); Android on Google Play since **~Nov 2025**.
- **Founder philosophy:** Substack CEO Chris Best published an interview titled *"Gabriel Birnbaum: Engagement Maxing"* — headline confirmed, but the transcript is JS-rendered and could not be extracted, and it predates Y/n (Can of Soup era). Directionally consistent with the "addictive" review sentiment; do not quote specifics.
- **No mainstream tech-press coverage** (TechCrunch/Verge/Wired/Forbes) of Y/n or Emittance was found. Growth was BookTok/TikTok-driven under the `#dracoistyping` hashtag, plus an official Discord. (TikTok captions/hashtags were readable; comment threads were not — fetches returned 403.)

---

## 3. Store sentiment (Apple + Google)

| Store | Avg rating | Ratings count | Confidence |
|---|---|---|---|
| Apple App Store (US) | **4.5** | ~3,000 (3K) | **Strong** — confirmed on live listing |
| Apple App Store (GB) | 4.1 | 438 | Strong — confirmed on live listing |
| Apple (MWM aggregator) | 4.4 | 3.8K | Moderate — snapshot drift |
| Apple (other aggregator snapshots) | 4.13–4.43 | 670–1.7K | Weak/moderate — varying capture dates & storefronts |
| Google Play | **~4.13** | ~670 | **Moderate** — single aggregator (AppBrain), listing not directly fetchable |

**Top praise themes (verified, Y/n-specific):**
1. **AI memory & persona/story awareness** — bots recall earlier turns *and* pull details from the user's persona and story overview. *"The bots actually remember things, and not just things you tell them either… You can make hyperspecific stories, and the bots won't get confused."*
2. **No ads** — repeatedly framed as superior to Character.AI (especially post-c.ai-ads) and Polybuzz. *"I ended up deleting Character AI after they started adding ads… this app is way better, it feels more personal."*
3. **Immersion / addictiveness / deep customization** — build a whole story, background, characters, profile pics. Several users self-describe as "addicted."
4. **Multi-character "separate bots"** — each character is its own AI, so the user doesn't roleplay side characters. *(Play Store, medium confidence.)*
5. **Already ships edit + reroll** (hold any message) — a feature Character.AI users are still begging for.

**Top complaints (verified, Y/n-specific):**
1. **Daily message limit + escalating multi-hour cooldowns** — the single dominant complaint (15/17/18/20+ hour waits). *"It used to be like 2 or 5 hours then it went to 8… now 15 hours."*
2. **Monetization resentment** — a recent update removed previously-unlimited messaging. *"Seeing it become used for profit only is truly unfair."* One review titled *"Great app, terrible priorities. Fix the cooldown or stop pretending you listen to users."*
3. **App freezes / bots stop responding** — raised even by paying subscribers; sometimes requires restart/refresh.
4. **Robotic / repetitive dialogue** — *"talk more like a computer… over use of the word 'variables'… It gets very repetitive."* (medium)
5. **Memory drift** — counterpoint to the praise. *"the memory is so bad!!! It drives me crazy"* (review titled "Please fix the memory!!").
6. **Discovery skew + tagging** — feed dominated by Harry Potter; users want to mute/create/fix tags. (high)
7. **Technical reliability** — login/phone-verification failures, "not available in your region" errors, lag.
8. **Content-safety tension** — feed surfaces 18+ content to a young base; users want a gated, opt-in 18+ mode and posted rules. (medium)

**Data confidence & gaps (honest read):** The verbatim corpus is **overwhelmingly Apple (US), via the iTunes review RSS feed** — robust there. **Google Play review text and Reddit were not directly fetchable** (Play is a JS SPA returning only chrome; Reddit blocked for the crawler; JustUseApp/AppBrain returned 403/ECONNREFUSED), so Android and Reddit sentiment is paraphrased via aggregators (mwm.ai, AppBrain, JustUseApp) and rated lower confidence. Apple does not expose the **per-star distribution**, so we cannot quantify the 1–2★ share. **Generic "y/n" fanfiction pollution** was actively filtered; lower-traffic genuine discussion may be buried under it. This is **not** thin data on the praise/complaint *themes* (they're strongly corroborated), but it *is* thin on exact counts, Android verbatims, and Reddit.

---

## 4. What hooks users / what they love (retention drivers)

1. **Memory that makes the world feel continuous** — when bots remember and weave in persona/story facts, users describe genuine surprise and delight. This is the core stickiness engine.
2. **Ad-free, low-friction immersion** — uninterrupted reading/roleplay flow is a repeated loyalty driver and the central "better than Character.AI" pitch.
3. **Creative agency + deep customization** — building entire stories/characters/personas; the app even inspires users' own writing.
4. **Strong in-character voice & "no filter" creative freedom** — when it works, the writing feels "refreshing" vs. competitors' sameness.
5. **Emergent surprise / personality** — the community in-joke around the "John"/"Merlin" narrator who keeps reappearing shows that *unscripted, character-driven moments* generate attachment and memes (one 5★ asks the devs to give John a backstory).
6. **Multi-character chats** — characters acting as independent agents raises immersion.

*Inference for our build:* the retention loop is **continuity + agency + surprise**. Our proactive characters and stateful tree directly feed (5) and (1); our customization story is a frontend concern (Phase 4).

---

## 5. What frustrates users — ranked (Y/n-specific vs. category-wide)

**Y/n-specific (verified):**
1. **Message caps + escalating cooldowns** (top, high confidence). *Not applicable to our non-commercial demo — we simply don't impose this.*
2. **Monetization/trust erosion from removing free messaging** (high). *N/A for us.*
3. **Freezes / unresponsive bots** (high) — a reliability problem. *Relevant: our SSE streaming + Celery delivery must be robust.*
4. **Memory drift over long sessions** (high) — *directly relevant to our truncate-oldest state model.*
5. **Robotic/repetitive "AI slop"** (medium) — *relevant to our sampling tuning.*
6. **Discovery/tag skew toward one fandom** (high) — discovery is **out of scope for v1**; noted for the writeup only.
7. **Login/region/verification bugs** (high) — *relevant: Supabase Auth flows must be clean.*

**Category-wide (competitor evidence — Character.AI, Replika, Chai, Talkie, Janitor AI):**
1. **Memory loss / forgetting context in long sessions** — the load-bearing category failure. *"your character suddenly forgets an important detail you established twenty messages ago."*
2. **Aggressive AND inconsistent censorship** — blocks benign words while sometimes missing real problems; "lobotomized" personalities. Most common 1★ complaint category-wide.
3. **Paywalls / message caps / cooldowns** — universal monetization friction.
4. **Repetitive "AI slop" + out-of-character drift** — looping phrases, ignored instructions.
5. **Personality/continuity loss after updates** — the Replika "lobotomy" precedent; emotionally severe, reputationally toxic. *Relevant to us: silently swapping/upgrading the model can break a user's story — version pinning matters.*

---

## 6. Most-requested features (category)

- **Persistent long-term memory / lorebook** — the #1 category feature request; "begging for" persistent memory; Character.AI now rolling out editable memories.
- **Less restrictive / more consistent filters** + an **opt-in, gated 18+ mode** (also a Y/n-specific request).
- **Watch-an-ad-to-refill / cheaper-or-unlimited messaging** (Y/n-specific top constructive ask).
- **Characters that message first / feel alive (proactive outreach)** — growing demand; *"the difference between a service and a relationship."*
- **Message editing + regenerate/swipe between multiple generations** (Y/n already ships; Character.AI users still asking).
- **Group chats, voice, image generation, character video intros** — now category table-stakes (Character.AI shipped in 2025; Talkie leads on visuals/voice).
- **Export / backup of chat & story data** — trust feature, driven by the "lobotomy"/wipe fear.
- **Better discovery: mute/create/fix tags.**
- **Pause button** for very-fast responses; **private bot creation.**

---

## 7. Prioritized recommendations

Ordered by impact-per-effort. "Fits our spec?" maps to build phases 0–7.

| # | Feature | User pain/desire it addresses | Evidence | Fits our spec? | Impact | Effort |
|---|---|---|---|---|---|---|
| 1 | **No punitive message caps — generous/uncapped free play** | #1 Y/n complaint (15–20h cooldowns) + #1 constructive ask + category paywall pain | **Strong** (Y/n) | **Already true by design** (no monetization in v1) — make it explicit in writeup | Very high | ~Zero |
| 2 | **Persist structured `state_snapshot` (affinity/flags/plot) through context truncation** | Memory drift (Y/n high; category #1 failure). Our truncate-oldest at 8–16k is the known weak point | **Strong** (Y/n + category) | **In-scope, Phase 2** — harden the v1 state model so durable facts always survive even when raw turns drop | Very high | Low–Med |
| 3 | **Anti-slop sampling + persona contract** (temp 0.9 / top_p 0.95 / freq+presence penalties; tight system prompt; ban "variables"-style tics) | Robotic/repetitive dialogue (Y/n medium; category #4) | **Strong** (category), **Medium** (Y/n) | **In-scope, Phase 1–2** — already in spec; treat as a quality gate | High | Low |
| 4 | **Rewind / regenerate / branch on the message tree** (undo a turn; reroll a node; swipe alternatives) | Edit/regenerate is a top category request; "don't lose my chat" | **Strong** (category); Y/n ships parity | **In-scope, Phase 3** (tree) + **4** (UI) — append-only tree makes per-node reroll cheap | High | Med |
| 5 | **Proactive characters WITH guardrails** (cooldown, backoff, streak cap, per-story+global toggle, quiet hours) | "Characters that message first / feel alive"; while avoiding engagement-maxing/notification backlash | **Medium** (category demand); inference on guardrails | **In-scope, Phase 5–6** — our core differentiator | High | High |
| 6 | **Reliable streaming + delivery** (robust SSE; never silently hang; clean push/email via VAPID + Resend) | "App freezes / bots stop responding" (Y/n high) | **Strong** (Y/n) | **In-scope, Phase 1/4/6** | High | Med |
| 7 | **Less/controllable censorship as a positioning angle** | Aggressive+inconsistent filters (category #1 1★ driver); Y/n "no filter" praise | **Strong** (category) | **Already enabled** by self-hosting — control sampling/guardrails ourselves; lead with it as a demo angle | Med–High | Low (positioning) |
| 8 | **Optional quiet hours / proactive toggle visibility in UI** | Avoid "embarrassing notification" backlash seen category-wide | **Weak/inference** | **In-scope, Phase 4–6** (already a guardrail; surface it) | Med | Low |
| 9 | **Model/version pinning per story** | "Lobotomy"/personality-change-after-update trauma (category, severe) | **Strong** (category) | **New-but-cheap** — pin the served model + sampling config so a story's voice is stable | Med | Low |
| 10 | **Affinity/relationship made *visible*** (surface the -100..100 state so changes feel real) | "Characters that feel alive"; memory delight | **Strong** (Y/n praise) | **New-but-cheap** — UI over existing `state_snapshot` | Med | Low–Med |
| 11 | **Export / backup a story** | Trust/wipe fear (category) | **Medium** (category) | **New-but-cheap** — JSON export of the message tree | Low–Med | Low |
| 12 | **Opt-in, gated 18+/mature mode + clear content posture** | Y/n + category request; child-safety reputational risk | **Medium** (Y/n) | **New** — keep minimal for v1 (a content flag + gate); full moderation is a research project; consider deferring | Med | Med |

**Lead-with-these (our design already solves a top category pain):**
- **Rewind = built-in undo/regenerate** (append-only tree) → market as "never lose a chat; explore any branch."
- **Proactive characters = "characters feel alive"** → the thing the category is racing toward, with guardrails the incumbents lack.
- **Self-hosted Qwen3-14B = filter control** → answers the #1 category 1★ complaint (blunt, inconsistent censorship) without inheriting a vendor filter.
- **No caps/ads** → directly removes the #1 verified Y/n frustration.

---

## 8. Things to explicitly NOT do for v1 (with reasons)

- **Fine-tuning / QLoRA roleplay tune** — *out of scope (spec).* Anti-slop sampling (Rec #3) captures most of the dialogue-quality win at a fraction of the effort; fine-tuning is a **stretch** post-v1.
- **Recommendation / discovery system (pgvector recs)** — *out of scope (spec).* The Y/n "too much Harry Potter / fix tags" complaint is real but discovery is explicitly a **stretch**; a curated/seeded story set is enough for a portfolio demo.
- **SMS, native mobile push (FCM/APNs)** — *out of scope (spec).* Web push (VAPID) + email (Resend) already satisfy the proactive-delivery loop for a PWA. Don't chase native channels.
- **Rolling summarization** — *out of scope for v1 (spec).* We deliberately use truncate-oldest; Rec #2 (persist structured state) addresses the memory pain without the complexity. Summarization is a natural **post-v1** upgrade.
- **Multi-user shared stories / group chats** — *out of scope (spec).* Group chats are category table-stakes elsewhere, but they're a different product surface; single-player branching is the v1 focus.
- **Voice / image generation / video intros** — not in spec; high effort, off the critical path for demonstrating the stateful-story + proactive-character thesis. Note as category context only.
- **Ad-watch-to-refill / any monetization** — moot. We have no caps and no ads; satisfying the underlying desire (keep playing) for free is the point.
- **Heavy content-moderation pipeline** — keep Rec #12 minimal (a flag + gate). Full moderation/age-verification is its own project and a regulatory rabbit hole; over-investing risks the v1 timeline.

---

## 9. Data gaps & confidence

- **Apple US review themes: strong.** Pulled from the iTunes review RSS feed (verbatim) and the confirmed live listing. Star *value* (4.5) and *count* (~3K) confirmed; **per-star distribution unavailable** (Apple doesn't expose it), so we can't quantify the negative tail.
- **Google Play: moderate.** Listing is a JS SPA; review text and install buckets came from aggregators (chiefly AppBrain) not a directly fetched page. Rating ~4.13/670 is single-sourced; some snapshots disagree (4.29/550). No verbatim Android negative review with a star+date was captured.
- **Reddit: unverified gap.** Reddit was blocked for the crawler; we assert nothing about Reddit sentiment.
- **TikTok/Discord: partial.** Captions/hashtags readable (confirming the BookTok-driven, "better than c.ai," #dracoistyping discovery loop); comment threads and the invite-gated Discord were not.
- **Competitor reviews: single-angle.** The dedicated competitor agent failed; competitor sentiment is drawn from the category-pain sweep. Category ratings (Character.AI/Replika/Chai/Talkie) are approximate, from a secondary comparison blog, not live listings.
- **Traction figures: unverified.** $14M raised and ~4 hrs/day are **company self-reported** (YC job listing) with no independent corroboration. Download counts are aggregator estimates.
- **Proactive messaging in Y/n: unconfirmed.** The texting/"is typing" UI (package `draco_is_typing`) and vague TikTok "notification moments" *suggest* re-engagement pushes, but **no authoritative source confirms proactive/unprompted character messages** in Y/n. Our differentiator is therefore validated by *category* demand, not by a proven Y/n feature.
- **Age rating discrepancy:** sources show both **13+** (App Store metadata, fact-checked confirmed) and **17+** (social-sentiment angle). Re-verify against the live storefront before citing.

**Further research that would sharpen this:** (1) a direct Google Play scrape (headless renderer) for verbatim Android reviews + install bucket + content rating; (2) the Apple per-star histogram via a paid review-intelligence API to size the 1–2★ tail and the post-update monetization backlash; (3) the Chris Best "Engagement Maxing" transcript for first-party founder design intent; (4) confirmation of whether Y/n actually sends proactive/unprompted messages (in-app testing), since that bears directly on positioning our differentiator; (5) a re-run of the failed competitor-reviews angle for second-source competitor verbatims.
