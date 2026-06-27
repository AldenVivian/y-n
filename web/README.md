# Living Stories — Web (Next.js PWA)

Phone-framed texting UI: streaming character replies (SSE over `fetch`), a live relationship
indicator, rewind + regenerate, a new-story flow, and a settings sheet (proactive toggle, push
notifications, export). Installable as a PWA; the service worker handles web-push deep-links.

## Run

```bash
cp .env.example .env.local        # set NEXT_PUBLIC_API_URL etc.
npm install
npm run dev                       # http://localhost:3000
```

Without Supabase env vars the app runs in **dev mode**: it sends no JWT and the backend treats
requests as the seeded demo user (`DEV_USER_ID`). Set `NEXT_PUBLIC_SUPABASE_URL` /
`NEXT_PUBLIC_SUPABASE_ANON_KEY` for real magic-link auth, and `NEXT_PUBLIC_VAPID_PUBLIC_KEY`
to enable push.

## Notes

- The interactive turn streams over **POST + fetch streaming** (native `EventSource` can't POST);
  see `lib/api.ts` (`consumeSSE`). Events: `user → speaker → token* → state → done` (or `error`).
- Speaker attribution arrives mid-stream, so a bubble shows a typing indicator, then fills in
  with the right character + avatar.
- Icons: a single `icon.svg` is shipped for simplicity. For best installability on Android,
  add PNG `192`/`512` icons and reference them in `app/manifest.ts`.
- Deploy target: **Vercel** (BUILD_SPEC.md C2). The inference path stays on the self-hosted GPU.
