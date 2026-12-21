do $$ begin create role anon nologin; exception when duplicate_object then null; end $$; do $$ begin create role authenticated nologin; exception when duplicate_object then null; end $$;
do $$ begin create role service_role nologin bypassrls; exception when duplicate_object then null; end $$;
create schema auth;
create table auth.users(id uuid primary key default gen_random_uuid(), email text, encrypted_password text, email_confirmed_at timestamptz default now());
-- مثل Supabase: request.jwt.claim.sub أولاً ثم sub داخل request.jwt.claims
create function auth.uid() returns uuid language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claim.sub',true),''),(nullif(current_setting('request.jwt.claims',true),'')::jsonb->>'sub'))::uuid $$;
grant usage on schema public to anon, authenticated, service_role;
grant usage on schema auth to authenticated, service_role;
-- محاكاة سلوك Supabase: كل جدول/تسلسل/دالة جديدة في public تأخذ صلاحيات anon و authenticated تلقائياً
-- (لذلك يجب على كل patch أن يسحب صراحةً ما لا يلزم)
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant execute on functions to anon, authenticated, service_role;
