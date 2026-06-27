-- Local-only seed: create a demo user so FKs resolve when running without Supabase auth.
-- Usage (after the stack is up):
--   psql "postgresql://postgres:postgres@localhost:5432/postgres" -f db/seed_local.sql
-- Then use DEMO_USER_ID below as the user for local API calls (bypass real JWT in dev).

insert into auth.users (id, email)
values ('00000000-0000-0000-0000-000000000001', 'demo@example.com')
on conflict (id) do nothing;

insert into profiles (user_id)
values ('00000000-0000-0000-0000-000000000001')
on conflict (user_id) do nothing;

-- DEMO_USER_ID = 00000000-0000-0000-0000-000000000001
