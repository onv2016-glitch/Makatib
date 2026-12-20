-- تجهيز «ترقية من v29 ببيانات»: منشأة موجودة قبل تشغيل supabase_patch_v30.sql (يجب أن تبقى بلا حد)، بفواتير وسندات.
-- يُشغَّل كـ postgres بعد prelude + v29، وقبل v30.
\set OLD 'aa000000-0000-0000-0000-000000000001'
\set OORG 'ab000000-0000-0000-0000-000000000001'
insert into auth.users(id, email) values (:'OLD', 'old@x.com');
insert into orgs(id, name) values (:'OORG', 'منشأة قديمة');
insert into members(org_id, user_id, role, display_name, founder) values (:'OORG', :'OLD', 'owner', 'قديم', true);
insert into org_subs(org_id, kind, starts, ends) values (:'OORG', 'lifetime', now(), null);
insert into org_settings(org_id) values (:'OORG');
select set_config('request.jwt.claim.sub', :'OLD', false);
insert into stock(org_id, app_id, rec) select :'OORG', 'old' || g, jsonb_build_object('id', 'old' || g, 'pi', g, 'd', '2026-12-01', 'item', 'طماط', 'off', 'مورد', 'q', 1, 'b', 1)
  from generate_series(1, 35) g;
insert into vouchers(org_id, app_id, rec) select :'OORG', 'ov' || g, jsonb_build_object('id', 'ov' || g, 'k', 's', 'no', g, 'd', '2026-12-01', 'w', 'مورد', 'a', 1)
  from generate_series(1, 35) g;
select set_config('request.jwt.claim.sub', '', false);
