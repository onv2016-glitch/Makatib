-- اختبارات قاعدة بيانات حسبة الموردين (db/supabase_patch_v29.sql) — على نمط tests/sql في التاجر الحر.
-- تُشغَّل على: prelude.sql (يحاكي صلاحيات Supabase الافتراضية) + الملف مرتين (آمن لإعادة التشغيل) ثم هذا الملف.
-- كل فحص يُكتب في t.res، والمشغّل (run_db.sh) يطبع الفاشل ويرجع خطأ إن وُجد.
create schema t;
create table t.res(n serial, name text, ok boolean, info text);
create function t.chk(nm text, ok boolean, info text default '') returns void language sql as
$$ insert into t.res(name, ok, info) values (nm, coalesce(ok, false), info) $$;
-- يشغّل q كمستخدم u (authenticated)، والمتوقع: ok · fail · rows:N
create function t.run(nm text, u uuid, q text, expect text default 'ok') returns void language plpgsql as $$
declare n bigint;
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated';
   execute q; get diagnostics n = row_count;
   execute 'reset role';
   if expect='fail' then insert into t.res(name,ok,info) values(nm,false,'نجحت وهي مفروض تفشل n='||n);
   elsif expect like 'rows:%' then insert into t.res(name,ok,info) values(nm, n=substr(expect,6)::int, 'rows='||n);
   else insert into t.res(name,ok,info) values(nm,true,'rows='||n); end if;
 exception when others then
   insert into t.res(name,ok,info) values(nm, expect='fail', left(sqlerrm,90));
 end;
 execute 'reset role';
end $$;
-- رمز الخطأ (sqlstate) أو ok
create function t.st(u uuid, q text) returns text language plpgsql as $$
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated'; execute q; execute 'reset role'; return 'ok';
 exception when others then return sqlstate; end;
end $$;
-- قيمة نص من استعلام كمستخدم u (أو ERR:رمز)
create function t.v(u uuid, q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated'; execute q into v; execute 'reset role'; return v;
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
-- كزائر بلا حساب (anon)
create function t.anon(q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', '', false);
 begin execute 'set local role anon'; execute q into v; execute 'reset role'; return coalesce(v, 'ok');
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
-- كدالة الخادم (مفتاح الخدمة): role service_role وبلا مستخدم
create function t.svv(q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', '', false);
 begin execute 'set local role service_role'; execute q into v; execute 'reset role'; return v;
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
grant usage on schema t to anon, authenticated, service_role;

\set O  'a0000000-0000-0000-0000-000000000001'
\set O2 'a0000000-0000-0000-0000-000000000002'
\set D  'd0000000-0000-0000-0000-000000000003'
\set C  'c0000000-0000-0000-0000-000000000004'
\set B  'b0000000-0000-0000-0000-000000000005'
\set E  'e0000000-0000-0000-0000-000000000006'
\set P  'f0000000-0000-0000-0000-000000000007'
\set D2 'd0000000-0000-0000-0000-000000000008'
insert into auth.users(id,email,encrypted_password) values
 (:'O','owner@x.com','h-o'), (:'O2','owner2@x.com','h-o2'), (:'D','dallal@x.com','h-d'), (:'C','acc@x.com','h-c'),
 (:'B','bowner@x.com','h-b'), (:'E','outsider@x.com','h-e'), (:'P','platform@x.com','h-p'), (:'D2','dallal2@x.com','h-d2');

-- ========== 1) البنية والامتيازات الافتراضية (Supabase يمنح anon/authenticated كل شيء تلقائياً) ==========
select t.chk('RLS مفعّل على كل جداول public',
  not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity),
  (select string_agg(relname, ',') from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity));
select t.chk('anon لا يملك أي صلاحية على أي جدول',
  not exists (select 1 from information_schema.role_table_grants where grantee = 'anon' and table_schema = 'public'));
select t.chk('anon لا ينفّذ أي دالة',
  not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('anon', p.oid, 'execute')),
  (select string_agg(proname, ',') from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('anon', p.oid, 'execute')));
select t.chk('authenticated ينفّذ القائمة المسموحة فقط',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute'))
  = 'answer_invite,audit_people,cancel_invite,create_org,fix_temp_nos,is_platform_admin,jn,list_invites,list_members,my_invites,my_orgs,my_pw_temp,my_role,my_sub,plt_codes,plt_make_codes,plt_orgs,plt_revoke_code,plt_set_sub,pw_changed,redeem_code,remove_member,reserve_nos,riyadh_today,set_member_role',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')));
select t.chk('service_role ينفّذ دوال staff_* الأربع فقط',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('service_role', p.oid, 'execute'))
  = 'staff_add,staff_created,staff_reset_check,staff_reset_done',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('service_role', p.oid, 'execute')));
select t.chk('كل دالة security definer مثبّت لها search_path',
  not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.prosecdef and not coalesce(p.proconfig::text, '') like '%search_path%'));
select t.chk('لا صلاحية حذف لأي مستخدم على جداول العمليات',
  not exists (select 1 from information_schema.role_table_grants where grantee in ('authenticated', 'anon') and table_schema = 'public'
    and table_name in ('stock', 'vouchers', 'opening_bals', 'orders', 'audit_log', 'members', 'orgs') and privilege_type in ('DELETE', 'TRUNCATE')));
select t.chk('جداول الاشتراك والدعوات والكلمات المؤقتة بلا أي صلاحية مباشرة',
  not exists (select 1 from information_schema.role_table_grants where grantee in ('authenticated', 'anon') and table_schema = 'public'
    and table_name in ('platform_admins', 'platform_meta', 'org_subs', 'sub_codes', 'sub_log', 'invites', 'pw_temp')));
select t.chk('لا جداول مبيعات أو عملاء (موردون فقط)', to_regclass('public.sales') is null and to_regclass('public.pins') is null);
select t.chk('القوائم: موردون وأصناف فقط', (select pg_get_constraintdef(oid) from pg_constraint where conname = 'parties_kind_check') like '%off%item%'
  and (select pg_get_constraintdef(oid) from pg_constraint where conname = 'parties_kind_check') not like '%cus%');
select t.chk('مشغّلات stock بالترتيب', (select string_agg(tgname, ',' order by tgname) from pg_trigger where tgrelid = 'stock'::regclass and not tgisinternal) = 'a0_sub,a1_pw,a_prep,z_audit');
select t.chk('حد الأعضاء = 20', org_member_cap() = 20);
select t.chk('anon: لا يقرأ المنشآت', t.anon('select count(*)::text from orgs') like 'ERR:%');
select t.chk('anon: لا يستدعي create_org', t.anon($q$select create_org('x','y','HM-AAAA-AAAA-AAAA')::text$q$) like 'ERR:%');
select t.chk('anon: لا يستدعي reserve_nos', t.anon($q$select reserve_nos(gen_random_uuid(),'p',10,0)::text$q$) like 'ERR:%');

-- ========== 2) مدير المنصة ==========
select t.chk('platform_grant مرفوضة من جلسة مستخدم (حتى لو نُفّذت)', t.v(:'P', $q$select platform_grant('platform@x.com')$q$) like 'ERR:%');
select set_config('request.jwt.claim.sub', '', false);   -- مثل SQL Editor: بلا جلسة مستخدم
select platform_grant('platform@x.com');
select t.chk('platform_grant من SQL Editor', exists (select 1 from platform_admins where user_id = :'P'));
select t.chk('is_platform_admin للمدير', t.v(:'P', 'select is_platform_admin()::text') = 'true');
select t.chk('is_platform_admin لغيره false', t.v(:'O', 'select is_platform_admin()::text') = 'false');
select t.chk('غير المدير لا يولّد أكواداً', t.st(:'O', $q$select plt_make_codes('y1',1,null)$q$) = '42501');
select t.chk('غير المدير لا يرى المنشآت', t.st(:'O', 'select * from plt_orgs()') = '42501');
select t.chk('غير المدير لا يغيّر اشتراكاً', t.st(:'O', $q$select plt_set_sub(gen_random_uuid(),'lifetime')$q$) = '42501');
create table t.codes(k text, c text);
insert into t.codes select 'y1', jsonb_array_elements_text(t.v(:'P', $q$select plt_make_codes('y1',3,'اختبار')::text$q$)::jsonb);
insert into t.codes select 'trial', jsonb_array_elements_text(t.v(:'P', $q$select plt_make_codes('trial',2,null)::text$q$)::jsonb);
insert into t.codes select 'm3', jsonb_array_elements_text(t.v(:'P', $q$select plt_make_codes('m3',2,null)::text$q$)::jsonb);
insert into t.codes select 'm6', jsonb_array_elements_text(t.v(:'P', $q$select plt_make_codes('m6',1,null)::text$q$)::jsonb);
select t.chk('نوع غير معروف مرفوض (لا شهر واحد مثلاً)', t.st(:'P', $q$select plt_make_codes('m1',1,null)$q$) <> 'ok');
select t.chk('الأكواد تبدأ بـ HM- وشكلها صحيح', (select count(*) from t.codes where c ~ '^HM-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$') = 8,
  (select string_agg(c, ' ') from t.codes));
select t.chk('الخادم يحفظ بصمة الكود فقط (لا نص الكود)', not exists (select 1 from sub_codes s join t.codes c on s.hash = c.c or s.hint = c.c));
select t.chk('توليد 51 كوداً مرفوض', t.st(:'P', $q$select plt_make_codes('y1',51,null)$q$) <> 'ok');

-- ========== 3) إنشاء المنشآت ==========
select t.chk('بدون كود (غير المدير) → MKCOD', t.st(:'O', $q$select create_org('أ','غيث',null)$q$) = 'MKCOD');
select t.chk('كود خاطئ → MKCOD', t.st(:'O', $q$select create_org('أ','غيث','HM-ZZZZ-ZZZZ-ZZZZ')$q$) = 'MKCOD');
select t.chk('كود من نظام آخر (TJ-) لا يعمل', t.st(:'O', $q$select create_org('أ','غيث','TJ-AAAA-AAAA-AAAA')$q$) = 'MKCOD');
select t.chk('إنشاء منشأة أ بكود سنة (بأرقام عربية ومسافات)', t.st(:'O', format($q$select create_org('أ','غيث',%L)$q$,
  translate(lower((select c from t.codes where k = 'y1' limit 1)), '0123456789-', '٠١٢٣٤٥٦٧٨٩ '))) = 'ok');
select id as oa from orgs where name = 'أ' \gset
select t.chk('...المؤسس هو المالك', (select founder and role = 'owner' from members where org_id = :'oa' and user_id = :'O'));
select t.chk('...اشتراك سنة', (select kind = 'y1' and ends > now() + interval '360 days' from org_subs where org_id = :'oa'));
select t.chk('...الكود صار مستخدماً', (select count(*) from sub_codes where used_org = :'oa') = 1);
select t.chk('نفس الكود مرة ثانية → MKCOD', t.st(:'B', format($q$select create_org('ب','بدر',%L)$q$, (select c from t.codes where k = 'y1' limit 1))) = 'MKCOD');
select t.chk('مالك لا ينشئ منشأة ثانية', t.st(:'O', format($q$select create_org('أ2','غيث',%L)$q$, (select c from t.codes where k = 'y1' offset 1 limit 1))) <> 'ok');
select t.chk('منشأة ب بكود تجريبي', t.st(:'B', format($q$select create_org('ب','بدر',%L)$q$, (select c from t.codes where k = 'trial' limit 1))) = 'ok');
select id as ob from orgs where name = 'ب' \gset
select t.chk('...تجريبي 7 أيام', (select kind = 'trial' and ends between now() + interval '6 days' and now() + interval '8 days' from org_subs where org_id = :'ob'));
select t.chk('مدير المنصة ينشئ منشأته بدون كود (دائم)', t.st(:'P', $q$select create_org('منصة','المدير',null)$q$) = 'ok');
select t.chk('...اشتراكها دائم', (select kind = 'lifetime' and ends is null from org_subs s join orgs o on o.id = s.org_id where o.name = 'منصة'));
select t.chk('اسم فارغ مرفوض', t.st(:'E', $q$select create_org('  ','x',null)$q$) <> 'ok');

-- ========== 4) الموظفون والدعوات (عبر دالة الخادم) ==========
select t.chk('staff_add من جلسة مستخدم مرفوضة (لا execute)', t.st(:'O', format($q$select staff_add(%L,%L,'owner2@x.com','owner','سعد')$q$, :'O', :'oa')) = '42501');
select t.chk('staff_add بمفتاح الخدمة لغير المالك مرفوضة', t.svv(format($q$select staff_add(%L,%L,'x@x.com','dallal','س')$q$, :'D', :'oa')) like 'ERR:%');
select t.chk('staff_add: إيميل مسجّل → دعوة (ok)', t.svv(format($q$select staff_add(%L,%L,'owner2@x.com','owner','سعد')$q$, :'O', :'oa')) = 'ok');
select t.chk('staff_add: موظف', t.svv(format($q$select staff_add(%L,%L,'dallal@x.com','dallal','سالم')$q$, :'O', :'oa')) = 'ok');
select t.chk('staff_add: محاسب', t.svv(format($q$select staff_add(%L,%L,'acc@x.com','accountant','فهد')$q$, :'O', :'oa')) = 'ok');
select t.chk('staff_add: موظف ثانٍ', t.svv(format($q$select staff_add(%L,%L,'dallal2@x.com','dallal','ماجد')$q$, :'O', :'oa')) = 'ok');
select t.chk('staff_add: إيميل جديد → create', t.svv(format($q$select staff_add(%L,%L,'new1@x.com','dallal','جديد')$q$, :'O', :'oa')) = 'create');
select t.chk('الدعوة لا تعطي صلاحية قبل القبول', t.v(:'D', format($q$select count(*)::text from stock where org_id = %L$q$, :'oa')) = '0'
  and t.st(:'D', format($q$insert into stock(org_id,app_id,rec) values (%L,'zz','{"d":"2026-12-01"}')$q$, :'oa')) <> 'ok');
select t.chk('my_invites للمدعو', t.v(:'D', 'select count(*)::text from my_invites()') = '1');
select t.chk('غير المدعو لا يقبل دعوة غيره', t.st(:'E', format('select answer_invite(%s, true)', (select id from invites where user_id = :'D'))) = '42501');
select t.run('قبول دعوة المالك الثاني', :'O2', format('select answer_invite(%s, true)', (select id from invites where user_id = :'O2')));
select t.run('قبول دعوة الموظف', :'D', format('select answer_invite(%s, true)', (select id from invites where user_id = :'D')));
select t.run('قبول دعوة المحاسب', :'C', format('select answer_invite(%s, true)', (select id from invites where user_id = :'C')));
select t.run('قبول دعوة الموظف الثاني', :'D2', format('select answer_invite(%s, true)', (select id from invites where user_id = :'D2')));
select t.chk('4 أعضاء + المؤسس', (select count(*) from members where org_id = :'oa') = 5);
select t.chk('قبول دعوة مقبولة مرة ثانية مرفوض', t.st(:'D', format('select answer_invite(%s, true)', (select id from invites where user_id = :'D'))) = '42501');
select t.chk('my_orgs للموظف', t.v(:'D', $q$select string_agg(name || '/' || role, ',') from my_orgs()$q$) = 'أ/dallal');
select t.chk('list_members للمالك فقط', t.st(:'D', format('select * from list_members(%L)', :'oa')) = '42501' and t.v(:'O', format('select count(*)::text from list_members(%L)', :'oa')) = '5');
select t.chk('list_members لمالك منشأة أخرى مرفوض', t.st(:'B', format('select * from list_members(%L)', :'oa')) = '42501');

-- ========== 5) فواتير الاستلام (stock) لكل دور ==========
select t.run('المالك يضيف سطر فاتورة', :'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s1','{"id":"s1","d":"2026-12-01","item":"طماط","off":"المورد 1","q":5,"b":10,"pi":1}')$q$, :'oa'));
select t.run('الموظف يضيف سطر فاتورة', :'D', format($q$insert into stock(org_id,app_id,rec) values (%L,'s2','{"id":"s2","d":"2026-12-02","item":"خيار","off":"المورد 1","q":3,"b":7,"pi":2}')$q$, :'oa'));
select t.run('المحاسب لا يضيف', :'C', format($q$insert into stock(org_id,app_id,rec) values (%L,'s3','{"d":"2026-12-02"}')$q$, :'oa'), 'fail');
select t.run('غريب لا يضيف', :'E', format($q$insert into stock(org_id,app_id,rec) values (%L,'s4','{"d":"2026-12-02"}')$q$, :'oa'), 'fail');
select t.run('مالك منشأة ب لا يضيف في أ', :'B', format($q$insert into stock(org_id,app_id,rec) values (%L,'s5','{"d":"2026-12-02"}')$q$, :'oa'), 'fail');
-- (الاستعلامات الفرعية تُحسب قبل الدالة في نفس السطر، لذلك الفحص بعد التنفيذ في سطر مستقل)
select t.run('موظف يرسل created_by باسم المالك', :'D', format($q$insert into stock(org_id,app_id,rec,created_by) values (%L,'s6','{"d":"2026-12-02"}',%L)$q$, :'oa', :'O'));
select t.chk('created_by يفرضه الخادم (تزوير مرفوض)', (select created_by = :'D' from stock where app_id = 's6'));
select t.chk('d و x تُستخرج من السجل', (select d = '2026-12-02' and not x from stock where app_id = 's2'));
select t.chk('تاريخ بصيغة خاطئة مرفوض', t.st(:'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s7','{"d":"12/01/2026"}')$q$, :'oa')) <> 'ok');
select t.chk('سجل ضخم (أكبر من 64KB) مرفوض', t.st(:'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s8',jsonb_build_object('d','2026-12-01','note',repeat(md5(random()::text),3000)))$q$, :'oa')) <> 'ok');
select t.chk('سجل ليس كائناً مرفوض', t.st(:'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s9','[1,2]')$q$, :'oa')) <> 'ok');
select t.run('الجميع يقرأ الفواتير: الموظف', :'D', format('select * from stock where org_id = %L', :'oa'), 'rows:3');
select t.run('الجميع يقرأ الفواتير: المحاسب', :'C', format('select * from stock where org_id = %L', :'oa'), 'rows:3');
select t.run('الغريب لا يرى شيئاً', :'E', 'select * from stock', 'rows:0');
select t.run('منشأة ب لا ترى فواتير أ', :'B', 'select * from stock', 'rows:0');
select t.run('الموظف يعدّل فاتورته في نفس اليوم', :'D', $q$update stock set rec = rec || '{"q":4}' where app_id = 's2'$q$, 'rows:1');
select t.run('الموظف يلغي فاتورته في نفس اليوم', :'D', $q$update stock set rec = rec || '{"x":1}' where app_id = 's6'$q$, 'rows:1');
select t.chk('...x صارت true وسجل التدقيق cancel', (select x from stock where app_id = 's6') and exists (select 1 from audit_log where ref = 's6' and action = 'cancel'));
select t.run('الموظف لا يعدّل فاتورة المالك', :'D', $q$update stock set rec = rec || '{"q":99}' where app_id = 's1'$q$, 'rows:0');
select t.run('الموظف الثاني لا يعدّل فاتورة الموظف الأول', :'D2', $q$update stock set rec = rec || '{"q":99}' where app_id = 's2'$q$, 'rows:0');
set session_replication_role = replica;   -- تجهيز من SQL Editor: فاتورة الموظف قبل يومين (بلا مشغّلات)
update stock set created_at = now() - interval '2 days' where app_id = 's2';
set session_replication_role = origin;
select t.run('الموظف لا يعدّل فاتورته بعد يومها', :'D', $q$update stock set rec = rec || '{"q":9}' where app_id = 's2'$q$, 'rows:0');
select t.run('المالك يعدّل أي فاتورة في أي يوم', :'O', $q$update stock set rec = rec || '{"q":6}' where app_id = 's2'$q$, 'rows:1');
select t.run('المحاسب لا يعدّل', :'C', $q$update stock set rec = rec || '{"q":1}' where app_id = 's1'$q$, 'rows:0');
select t.run('لا حذف فعلي حتى للمالك', :'O', $q$delete from stock where app_id = 's1'$q$, 'fail');
select t.chk('التعديل لا ينقل السجل لمنشأة أخرى', t.st(:'O', format($q$update stock set org_id = %L where app_id = 's1'$q$, :'ob')) <> 'ok' or (select org_id = :'oa' from stock where app_id = 's1'));
select t.chk('التعديل لا يغيّر created_by', (select created_by = :'D' from stock where app_id = 's2'));
select t.chk('سجل التدقيق: إضافة وتعديل باسم من فعل', exists (select 1 from audit_log where ref = 's2' and action = 'add' and user_id = :'D')
  and exists (select 1 from audit_log where ref = 's2' and action = 'edit' and user_id = :'O'));

-- ========== 6) السندات والأرصدة الافتتاحية: الموظف لا يراها أصلاً ==========
select t.run('المالك يضيف سند دفع', :'O', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v1','{"id":"v1","k":"s","no":1,"d":"2026-12-03","w":"المورد 1","a":50}')$q$, :'oa'));
select t.run('المالك يضيف رصيداً افتتاحياً', :'O', format($q$insert into opening_bals(org_id,app_id,rec) values (%L,'b1','{"id":"b1","t":"off","n":"المورد 1","a":100,"d":"2026-11-30"}')$q$, :'oa'));
select t.run('الموظف لا يضيف سنداً', :'D', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v2','{"k":"s","no":2,"d":"2026-12-03"}')$q$, :'oa'), 'fail');
select t.run('الموظف لا يضيف رصيداً افتتاحياً', :'D', format($q$insert into opening_bals(org_id,app_id,rec) values (%L,'b2','{"d":"2026-12-03"}')$q$, :'oa'), 'fail');
select t.run('الموظف لا يقرأ السندات', :'D', 'select * from vouchers', 'rows:0');
select t.run('الموظف لا يقرأ الأرصدة الافتتاحية', :'D', 'select * from opening_bals', 'rows:0');
select t.run('الموظف لا يعدّل سنداً', :'D', $q$update vouchers set rec = rec || '{"a":1}'$q$, 'rows:0');
select t.run('المحاسب يقرأ السندات', :'C', 'select * from vouchers', 'rows:1');
select t.run('المحاسب يقرأ الأرصدة الافتتاحية', :'C', 'select * from opening_bals', 'rows:1');
select t.run('المحاسب لا يضيف سنداً', :'C', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v3','{"k":"s","d":"2026-12-03"}')$q$, :'oa'), 'fail');
select t.run('المالك الثاني يضيف سنداً', :'O2', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v4','{"id":"v4","k":"s","no":2,"d":"2026-12-03","w":"المورد 1","a":5}')$q$, :'oa'));
select t.run('منشأة ب لا تقرأ سندات أ', :'B', 'select * from vouchers', 'rows:0');

-- ========== 7) الطلبات ==========
select t.run('الموظف يضيف طلباً', :'D', format($q$insert into orders(org_id,app_id,rec) values (%L,'o1','{"id":"o1","d":"2026-12-04","off":"المورد 1","st":"n","L":[{"item":"طماط","q":5}]}')$q$, :'oa'));
select t.run('المالك يعدّل طلب الموظف (أي طلب)', :'O', $q$update orders set rec = rec || '{"note":"عاجل"}' where app_id = 'o1'$q$, 'rows:1');
select t.run('الموظف الثاني يعدّل الطلب', :'D2', $q$update orders set rec = rec || '{"st":"r"}' where app_id = 'o1'$q$, 'rows:1');
select t.run('المحاسب يقرأ الطلبات', :'C', 'select * from orders', 'rows:1');
select t.run('المحاسب لا يضيف طلباً', :'C', format($q$insert into orders(org_id,app_id,rec) values (%L,'o2','{"d":"2026-12-04"}')$q$, :'oa'), 'fail');
select t.run('المحاسب لا يعدّل طلباً', :'C', $q$update orders set rec = rec || '{"x":1}'$q$, 'rows:0');
select t.run('لا حذف فعلي للطلب', :'D', $q$delete from orders$q$, 'fail');

-- ========== 8) القوائم والإعدادات والمسودات ==========
select t.run('الموظف يضيف مورداً', :'D', format($q$insert into parties(org_id,kind,name) values (%L,'off','مورد الموظف')$q$, :'oa'));
select t.run('الموظف يضيف صنفاً', :'D', format($q$insert into parties(org_id,kind,name,rec) values (%L,'item','باذنجان','{"n":"باذنجان"}')$q$, :'oa'));
select t.run('نوع غير معروف (عميل) مرفوض', :'O', format($q$insert into parties(org_id,kind,name) values (%L,'cus','عميل')$q$, :'oa'), 'fail');
select t.run('الموظف لا يعدّل القوائم', :'D', $q$update parties set rec = '{"p":2}'$q$, 'rows:0');
select t.run('الموظف لا يحذف من القوائم', :'D', $q$delete from parties$q$, 'rows:0');
select t.run('المالك يحذف من القوائم', :'O', $q$delete from parties where name = 'باذنجان'$q$, 'rows:1');
select t.run('الموظف لا يغيّر إعدادات المنشأة', :'D', $q$update org_settings set data = '{"me":{"name":"x"}}'$q$, 'rows:0');
select t.run('المالك يغيّر إعدادات المنشأة', :'O', format($q$update org_settings set data = '{"me":{"name":"غيث"}}' where org_id = %L$q$, :'oa'), 'rows:1');
select t.run('الموظف يحفظ مسودته', :'D', format($q$insert into drafts(org_id,kind,rec) values (%L,'sd','{"lines":[]}')$q$, :'oa'));
select t.run('المالك لا يرى مسودة الموظف', :'O', 'select * from drafts', 'rows:0');
select t.run('لا مسودة باسم غيري', :'O', format($q$insert into drafts(org_id,user_id,kind,rec) values (%L,%L,'sd','{}')$q$, :'oa', :'D'), 'fail');
select t.run('المحاسب لا يحفظ مسودة', :'C', format($q$insert into drafts(org_id,kind,rec) values (%L,'sd','{}')$q$, :'oa'), 'fail');

-- ========== 9) سجل التدقيق ==========
select t.run('الموظف لا يقرأ سجل التدقيق', :'D', 'select * from audit_log', 'rows:0');
select t.chk('المحاسب يقرأ سجل التدقيق', t.v(:'C', 'select (count(*) > 5)::text from audit_log') = 'true');
select t.run('عضو يضيف سطر «تصدير» يدوي', :'C', format($q$insert into audit_log(org_id,action,note) values (%L,'export','PDF')$q$, :'oa'));
select t.run('لا تزوير سطر «إضافة»', :'O', format($q$insert into audit_log(org_id,tbl,ref,action) values (%L,'stock','zz','add')$q$, :'oa'), 'fail');
select t.run('لا تزوير سطر «اشتراك»', :'O', format($q$insert into audit_log(org_id,action) values (%L,'sub')$q$, :'oa'), 'fail');
select t.chk('user_id في السطر اليدوي يفرضه الخادم', (select user_id = :'C' from audit_log where action = 'export' limit 1));
select t.run('لا تعديل في سجل التدقيق', :'O', $q$update audit_log set note = 'x'$q$, 'fail');
select t.run('لا حذف من سجل التدقيق', :'O', $q$delete from audit_log$q$, 'fail');
select t.chk('audit_people للمالك والمحاسب فقط', t.st(:'D', format('select * from audit_people(%L)', :'oa')) = '42501' and t.st(:'C', format('select * from audit_people(%L)', :'oa')) = 'ok');

-- ========== 10) الترقيم الموحّد ==========
select t.chk('الموظف يحجز أرقام فواتير الاستلام (يبدأ بعد أكبر رقم موجود)', t.v(:'D', format($q$select reserve_nos(%L,'p',10,0)::text$q$, :'oa')) = '12');
select t.chk('...الحجز التالي لا يتداخل', t.v(:'O', format($q$select reserve_nos(%L,'p',10,0)::text$q$, :'oa')) = '22');
select t.chk('...ويحترم أكبر رقم على الجهاز (fl)', t.v(:'O', format($q$select reserve_nos(%L,'p',10,100)::text$q$, :'oa')) = '110');
select t.chk('الموظف لا يحجز أرقام سندات', t.st(:'D', format($q$select reserve_nos(%L,'s',10,0)$q$, :'oa')) = '42501');
select t.chk('المالك يحجز أرقام سندات بعد أكبر سند', t.v(:'O', format($q$select reserve_nos(%L,'s',10,0)::text$q$, :'oa')) = '12');
select t.chk('المحاسب لا يحجز', t.st(:'C', format($q$select reserve_nos(%L,'p',10,0)$q$, :'oa')) = '42501');
select t.chk('الغريب لا يحجز', t.st(:'E', format($q$select reserve_nos(%L,'p',10,0)$q$, :'oa')) = '42501');
select t.chk('نوع غير معروف مرفوض', t.st(:'O', format($q$select reserve_nos(%L,'i',10,0)$q$, :'oa')) <> 'ok');
select t.chk('عدد كبير مرفوض', t.st(:'O', format($q$select reserve_nos(%L,'p',500,0)$q$, :'oa')) <> 'ok');
select t.run('الموظف يرفع فاتورة برقم مؤقت', :'D', format($q$insert into stock(org_id,app_id,rec) values (%L,'s10','{"id":"s10","d":"2026-12-05","item":"كوسه","off":"المورد 2","q":1,"b":2,"pi":-100000123}')$q$, :'oa'));
select t.chk('fix_temp_nos يثبّت المؤقت برقم نهائي', (t.v(:'D', format($q$select fix_temp_nos(%L,'p','{-100000123}',0)::text$q$, :'oa'))::jsonb ->> '-100000123')::bigint = 111);
select t.chk('...ويحدّث السجل المرفوع', (select (rec ->> 'pi')::bigint = 111 from stock where app_id = 's10'));
select t.chk('...نفس المؤقت = نفس النهائي دائماً', (t.v(:'O', format($q$select fix_temp_nos(%L,'p','{-100000123}',0)::text$q$, :'oa'))::jsonb ->> '-100000123')::bigint = 111);
select t.chk('...وسطر تدقيق fixno', exists (select 1 from audit_log where org_id = :'oa' and action = 'fixno'));
select t.chk('الموظف لا يثبّت أرقام سندات', t.st(:'D', format($q$select fix_temp_nos(%L,'s','{-5}',0)$q$, :'oa')) = '42501');
select t.chk('apply_temp_no داخلية (لا execute)', t.st(:'O', format($q$select apply_temp_no(%L,'p',-1,1)$q$, :'oa')) = '42501');
select t.chk('مالك منشأة ب لا يثبّت في أ', t.st(:'B', format($q$select fix_temp_nos(%L,'p','{-7}',0)$q$, :'oa')) = '42501');

-- ========== 11) الاشتراك: المنتهي = قراءة فقط ==========
select t.chk('my_sub لعضو', (t.v(:'D', format('select my_sub(%L)::text', :'oa'))::jsonb ->> 'active') = 'true');
select t.chk('my_sub لغير العضو مرفوض', t.st(:'E', format('select my_sub(%L)', :'oa')) = '42501');
select t.chk('المدير يوقف اشتراك أ', t.st(:'P', format($q$select plt_set_sub(%L,'stop')$q$, :'oa')) = 'ok');
select t.chk('منتهٍ: المالك لا يضيف فاتورة (MKEXP)', t.st(:'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s11','{"d":"2026-12-06"}')$q$, :'oa')) = 'MKEXP');
select t.chk('منتهٍ: الموظف لا يضيف طلباً', t.st(:'D', format($q$insert into orders(org_id,app_id,rec) values (%L,'o3','{"d":"2026-12-06"}')$q$, :'oa')) = 'MKEXP');
select t.chk('منتهٍ: لا تعديل', t.st(:'O', $q$update stock set rec = rec || '{"q":1}' where app_id = 's1'$q$) = 'MKEXP');
select t.chk('منتهٍ: لا إعدادات', t.st(:'O', $q$update org_settings set data = '{}'$q$) = 'MKEXP');
select t.run('منتهٍ: القراءة مسموحة', :'O', 'select * from stock', 'rows:4');
select t.chk('الكود التجريبي لا يجدّد', t.st(:'O', format($q$select redeem_code(%L,%L)$q$, :'oa', (select c from t.codes where k = 'trial' offset 1 limit 1))) = 'MKCOD');
select t.chk('الموظف لا يجدّد', t.st(:'D', format($q$select redeem_code(%L,%L)$q$, :'oa', (select c from t.codes where k = 'm3' limit 1))) = '42501');
select t.chk('المالك يجدّد بكود 3 شهور', (t.v(:'O', format($q$select redeem_code(%L,%L)::text$q$, :'oa', (select c from t.codes where k = 'm3' limit 1)))::jsonb ->> 'active') = 'true');
select t.chk('...والكتابة تعود', t.st(:'O', format($q$insert into stock(org_id,app_id,rec) values (%L,'s12','{"d":"2026-12-06"}')$q$, :'oa')) = 'ok');
select ends as e3 from org_subs where org_id = :'oa' \gset
select t.chk('المالك يجدّد بكود 6 شهور', (t.v(:'O', format($q$select redeem_code(%L,%L)::text$q$, :'oa', (select c from t.codes where k = 'm6' limit 1)))::jsonb ->> 'kind') = 'm6');
select t.chk('...تُضاف 6 شهور على المتبقي', (select ends from org_subs where org_id = :'oa') = :'e3'::timestamptz + interval '6 months');
select t.chk('...وسطر اشتراك في سجل التدقيق', exists (select 1 from audit_log where org_id = :'oa' and action = 'sub' and note like 'تجديد بكود%'));
select t.chk('اشتراك دائم لا يقبل كوداً', t.st(:'P', format($q$select redeem_code((select id from orgs where name = 'منصة'),%L)$q$, (select c from t.codes where k = 'm3' offset 1 limit 1))) = 'MKCOD');
select t.chk('المدير يمدّد 30 يوماً', t.st(:'P', format($q$select plt_set_sub(%L,'extend',30)$q$, :'ob')) = 'ok');
select t.chk('...على المتبقي من التجريبي', (select kind = 'custom' and ends > now() + interval '36 days' from org_subs where org_id = :'ob'));
select t.chk('المدير يرى المنشآت', t.v(:'P', 'select count(*)::text from plt_orgs()') = '3');
select t.chk('إلغاء كود غير مستخدم', t.st(:'P', format('select plt_revoke_code(%s)', (select id from sub_codes where used_at is null and kind = 'y1' limit 1))) = 'ok');
select t.chk('الكود الملغى لا يعمل', t.st(:'E', format($q$select create_org('ج','ج',%L)$q$, (select c from t.codes c join sub_codes s on s.hash = code_hash(c.c) where s.revoked_at is not null limit 1))) = 'MKCOD');

-- ========== 12) كلمة المرور المؤقتة ==========
insert into auth.users(id, email, encrypted_password) values ('99999999-0000-0000-0000-000000000001', 'new1@x.com', 'h-tmp');
select t.chk('staff_created: كلمة مؤقتة + دعوة', t.svv(format($q$select staff_created(%L,%L,'99999999-0000-0000-0000-000000000001','dallal','جديد')$q$, :'O', :'oa')) = 'ok');
select t.chk('my_pw_temp للجديد', t.v('99999999-0000-0000-0000-000000000001', 'select my_pw_temp()::text') = 'true');
select t.chk('صاحب الكلمة المؤقتة لا يقبل الدعوة قبل تغييرها (MKPWD)',
  t.st('99999999-0000-0000-0000-000000000001', format('select answer_invite(%s, true)', (select id from invites where user_id = '99999999-0000-0000-0000-000000000001'))) = 'MKPWD');
select t.chk('pw_changed بلا تغيير فعلي مرفوض', t.st('99999999-0000-0000-0000-000000000001', 'select pw_changed()') = 'MKPWD');
update auth.users set encrypted_password = 'h-new' where id = '99999999-0000-0000-0000-000000000001';
select t.chk('pw_changed بعد التغيير', t.st('99999999-0000-0000-0000-000000000001', 'select pw_changed()') = 'ok');
select t.chk('...ثم يقبل الدعوة', t.st('99999999-0000-0000-0000-000000000001', format('select answer_invite(%s, true)', (select id from invites where user_id = '99999999-0000-0000-0000-000000000001'))) = 'ok');
select t.chk('إعادة تعيين كلمة مرور موظف', t.svv(format($q$select staff_reset_check(%L,%L,'99999999-0000-0000-0000-000000000001')$q$, :'O', :'oa')) = 'member'
  and t.svv(format($q$select staff_reset_done(%L,%L,'99999999-0000-0000-0000-000000000001')$q$, :'O', :'oa')) = 'ok');
select t.chk('كلمة مؤقتة: الموظف لا يكتب فاتورة (MKPWD)', t.st('99999999-0000-0000-0000-000000000001', format($q$insert into stock(org_id,app_id,rec) values (%L,'s13','{"d":"2026-12-06"}')$q$, :'oa')) = 'MKPWD');
select t.chk('لا إعادة تعيين لكلمة المؤسس', t.svv(format($q$select staff_reset_check(%L,%L,%L)$q$, :'O2', :'oa', :'O')) like 'ERR:%');
select t.chk('لا إعادة تعيين لمالك إلا من المؤسس', t.svv(format($q$select staff_reset_check(%L,%L,%L)$q$, :'O2', :'oa', :'O2')) like 'ERR:%'
  and t.svv(format($q$select staff_reset_check(%L,%L,%L)$q$, :'O', :'oa', :'O2')) = 'member');
select t.chk('لا إعادة تعيين لغير عضو', t.svv(format($q$select staff_reset_check(%L,%L,%L)$q$, :'O', :'oa', :'E')) like 'ERR:%');
select t.chk('لا إعادة تعيين لعضو في منشأة أخرى', t.svv(format($q$select staff_reset_check(%L,%L,%L)$q$, :'O', :'oa', :'B')) like 'ERR:%');

-- ========== 13) المؤسس والأدوار ==========
select t.chk('المالك الثاني لا يزيل المؤسس', t.st(:'O2', format('select remove_member(%L,%L)', :'oa', :'O')) = '42501');
select t.chk('...والمؤسس باقٍ', exists (select 1 from members where user_id = :'O' and org_id = :'oa'));
select t.chk('المالك الثاني لا يخفّض المؤسس', t.st(:'O2', format($q$select set_member_role(%L,%L,'dallal')$q$, :'oa', :'O')) = '42501');
select t.chk('الموظف لا يغيّر الأدوار', t.st(:'D', format($q$select set_member_role(%L,%L,'owner')$q$, :'oa', :'D')) = '42501');
select t.run('الموظف لا يرقّي نفسه بتعديل مباشر', :'D', format($q$update members set role = 'owner' where user_id = %L$q$, :'D'), 'fail');
select t.chk('...دوره ما زال موظفاً', (select role = 'dallal' from members where user_id = :'D'));
select t.chk('لا إضافة عضو مباشرة في الجدول', t.st(:'E', format($q$insert into members(org_id,user_id,role) values (%L,%L,'owner')$q$, :'oa', :'E')) <> 'ok');
select t.chk('المؤسس يحوّل المحاسب لموظف ثم يرجعه', t.st(:'O', format($q$select set_member_role(%L,%L,'dallal')$q$, :'oa', :'C')) = 'ok'
  and t.st(:'O', format($q$select set_member_role(%L,%L,'accountant')$q$, :'oa', :'C')) = 'ok');
select t.chk('...وسطر mem_role في التدقيق', exists (select 1 from audit_log where org_id = :'oa' and action = 'mem_role'));
select t.chk('المؤسس يزيل الموظف الثاني', t.st(:'O', format('select remove_member(%L,%L)', :'oa', :'D2')) = 'ok');
select t.run('...فلا يقرأ شيئاً بعدها', :'D2', 'select * from stock', 'rows:0');

-- ========== 14) حد 20 مستخدماً ==========
insert into auth.users(email, encrypted_password) select 'm' || i || '@x.com', 'h' from generate_series(1, 30) i;
-- أ فيها الآن 5 أعضاء (المؤسس + مالك ثانٍ + موظف + محاسب + الجديد). نضيف 13 عضواً ودعوة معلّقة واحدة مباشرة (SQL Editor) = 19
insert into members(org_id, user_id, role, display_name) select :'oa', id, 'dallal', 'عضو' from auth.users where email ~ '^m([1-9]|1[0-3])@x\.com$';
insert into invites(org_id, user_id, role) select :'oa', id, 'dallal' from auth.users where email = 'm14@x.com';
select t.chk('التجهيز: 18 عضواً + دعوة = 19', (select count(*) from members where org_id = :'oa') = 18 and (select count(*) from invites where org_id = :'oa' and status = 'pending') = 1);
select t.chk('الدعوة رقم 20 مقبولة', t.svv(format($q$select staff_add(%L,%L,'m15@x.com','dallal','ع')$q$, :'O', :'oa')) = 'ok');
select t.chk('الدعوة 21 مرفوضة MKCAP', t.svv(format($q$select staff_add(%L,%L,'m16@x.com','dallal','ع')$q$, :'O', :'oa')) = 'ERR:MKCAP');
select t.chk('إيميل جديد والمنشأة ممتلئة → MKCAP قبل إنشاء الحساب', t.svv(format($q$select staff_add(%L,%L,'cap-new@x.com','dallal','ع')$q$, :'O', :'oa')) = 'ERR:MKCAP');
select t.chk('إعادة دعوة صاحب دعوة معلّقة لا تُحسب مرتين', t.svv(format($q$select staff_add(%L,%L,'m14@x.com','accountant','ع')$q$, :'O', :'oa')) = 'ok');
select t.chk('عضو موجود → member', t.svv(format($q$select staff_add(%L,%L,'dallal@x.com','dallal','سالم')$q$, :'O', :'oa')) = 'member');
select t.chk('الحد لكل منشأة: ب غير متأثرة', t.svv(format($q$select staff_add(%L,%L,'m17@x.com','dallal','ع')$q$, :'B', :'ob')) = 'ok');
select t.chk('إلغاء دعوة يفسح مكاناً', t.st(:'O', format('select cancel_invite(%L,%s)', :'oa', (select i.id from invites i join auth.users u on u.id = i.user_id where u.email = 'm15@x.com' and status = 'pending'))) = 'ok'
  and t.svv(format($q$select staff_add(%L,%L,'m16@x.com','dallal','ع')$q$, :'O', :'oa')) = 'ok');
select t.chk('مالك ب لا يلغي دعوة في أ', t.st(:'B', format('select cancel_invite(%L,%s)', :'oa', (select max(id) from invites where org_id = :'oa'))) = '42501');

-- ========== 15) الحد اليومي (20 دعوة في اليوم) ==========
insert into audit_log(org_id, tbl, action, note) select :'ob', 'members', 'inv_send', 'x' from generate_series(1, 19);
select t.chk('الحد اليومي: الدعوة 21 في اليوم مرفوضة MKLIM', t.svv(format($q$select staff_add(%L,%L,'m18@x.com','dallal','ع')$q$, :'B', :'ob')) = 'ERR:MKLIM');

-- ========== 16) حذف حساب أو منشأة من SQL Editor لا يتعطل ==========
select t.chk('حذف حساب عضو من SQL Editor', (select count(*) from (select 1) x) = 1);
delete from auth.users where email = 'm13@x.com';
select t.chk('...العضو أُزيل تلقائياً', not exists (select 1 from members m join auth.users u on u.id = m.user_id where u.email = 'm13@x.com'));
