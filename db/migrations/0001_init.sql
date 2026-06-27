-- Living Stories — initial schema (BUILD_SPEC.md §6, including research-driven columns).
--
-- Runs both locally (docker-compose Postgres) and on Supabase:
--   * The `auth` schema / `auth.users` / `auth.uid()` shims below only fire when ABSENT,
--     so on Supabase (where they already exist) they are no-ops.
--   * RLS protects the direct Supabase-client path (frontend using the anon key + user JWT).
--     The FastAPI backend connects with a privileged role (bypasses RLS) and ALSO enforces
--     ownership in every query (WHERE user_id = :uid) — RLS is defense-in-depth.

begin;

create extension if not exists pgcrypto;  -- gen_random_uuid()

-- ---- Supabase compatibility shims (local-only; no-ops on Supabase) ----
create schema if not exists auth;

create table if not exists auth.users (
  id    uuid primary key default gen_random_uuid(),
  email text
);

do $$
begin
  if not exists (
    select 1 from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'auth' and p.proname = 'uid'
  ) then
    execute $f$
      create function auth.uid() returns uuid language sql stable as $body$
        select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
      $body$
    $f$;
  end if;
end $$;

-- ---- Per-user profile: global proactive switch + quiet hours ----
create table if not exists profiles (
  user_id           uuid primary key references auth.users(id) on delete cascade,
  proactive_enabled boolean not null default true,   -- GLOBAL proactive toggle
  quiet_hours_start int,                             -- 0..23 local hour; null = disabled
  quiet_hours_end   int,
  timezone          text not null default 'UTC',
  created_at        timestamptz not null default now()
);

-- ---- A playthrough ----
create table if not exists stories (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references auth.users(id) on delete cascade,
  title           text not null,
  premise         text not null,
  current_node_id uuid,                                -- active leaf ("you are here")
  created_at      timestamptz not null default now(),
  -- proactive bookkeeping:
  last_user_message_at       timestamptz,
  next_proactive_eligible_at timestamptz,
  proactive_streak           int not null default 0,
  open_threads               jsonb not null default '[]',
  -- research-driven:
  proactive_enabled boolean not null default true,             -- per-story toggle
  model             text not null default 'Qwen/Qwen3-14B',    -- pinned voice stability
  sampling          jsonb not null default '{}',               -- frozen sampling overrides
  is_mature         boolean not null default false             -- opt-in mature gate
);

-- ---- Characters in a story ----
create table if not exists characters (
  id         uuid primary key default gen_random_uuid(),
  story_id   uuid not null references stories(id) on delete cascade,
  name       text not null,
  persona    text not null,           -- system-prompt fragment: who they are, voice, goals
  avatar_seed text,                    -- deterministic avatar (frontend renders)
  created_at timestamptz not null default now()
);

-- ---- The message TREE (append-only; rewind branches, never deletes) ----
create table if not exists messages (
  id            uuid primary key default gen_random_uuid(),
  story_id      uuid not null references stories(id) on delete cascade,
  parent_id     uuid references messages(id),
  sender        text not null check (sender in ('user', 'character', 'narrator')),
  character_id  uuid references characters(id),
  content       text not null,
  is_proactive  boolean not null default false,
  state_snapshot jsonb not null default '{}',   -- world/relationship state AFTER this node
  created_at    timestamptz not null default now()
);

create index if not exists messages_story_parent_idx on messages (story_id, parent_id);
create index if not exists stories_user_idx on stories (user_id);
create index if not exists stories_proactive_due_idx on stories (next_proactive_eligible_at)
  where next_proactive_eligible_at is not null;

-- ---- Web push subscriptions ----
create table if not exists push_subscriptions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references auth.users(id) on delete cascade,
  endpoint   text not null unique,
  p256dh     text not null,
  auth       text not null,
  created_at timestamptz not null default now()
);

-- ---- Foreign-key needs current_node_id -> messages (added after messages exists) ----
do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'stories_current_node_fk'
  ) then
    alter table stories
      add constraint stories_current_node_fk
      foreign key (current_node_id) references messages(id) on delete set null;
  end if;
end $$;

-- ---- Row-Level Security (protects direct Supabase-client access) ----
alter table profiles            enable row level security;
alter table stories             enable row level security;
alter table characters          enable row level security;
alter table messages            enable row level security;
alter table push_subscriptions  enable row level security;

do $$
begin
  -- profiles
  if not exists (select 1 from pg_policies where tablename='profiles' and policyname='profiles_owner') then
    create policy profiles_owner on profiles
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;

  -- stories
  if not exists (select 1 from pg_policies where tablename='stories' and policyname='stories_owner') then
    create policy stories_owner on stories
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;

  -- push_subscriptions
  if not exists (select 1 from pg_policies where tablename='push_subscriptions' and policyname='push_owner') then
    create policy push_owner on push_subscriptions
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;

  -- characters (ownership via parent story)
  if not exists (select 1 from pg_policies where tablename='characters' and policyname='characters_owner') then
    create policy characters_owner on characters
      using (exists (select 1 from stories s where s.id = characters.story_id and s.user_id = auth.uid()))
      with check (exists (select 1 from stories s where s.id = characters.story_id and s.user_id = auth.uid()));
  end if;

  -- messages (ownership via parent story)
  if not exists (select 1 from pg_policies where tablename='messages' and policyname='messages_owner') then
    create policy messages_owner on messages
      using (exists (select 1 from stories s where s.id = messages.story_id and s.user_id = auth.uid()))
      with check (exists (select 1 from stories s where s.id = messages.story_id and s.user_id = auth.uid()));
  end if;
end $$;

commit;
