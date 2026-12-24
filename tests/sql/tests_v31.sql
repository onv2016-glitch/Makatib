-- اختبارات v31 وملف التنظيف وملف الاسترجاع. تُشغَّل على: prelude + v29 + v30 + v31 مرتين.
\i tests/sql/helpers.sql
\set A  'a1000000-0000-0000-0000-000000000001'
\set D  'd1000000-0000-0000-0000-000000000001'
\set B  'b1000000-0000-0000-0000-000000000001'
insert into auth.users(id, email) values (:'A', 'a@x.com'), (:'D', 'd@x.com'), (:'B', 'b@x.com');

select t.chk('RLS مفعّل على كل الجداول', not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity));
select t.chk('لا صلاحية مباشرة على wiped_rows و org_wipe', not exists (select 1 from information_schema.role_table_grants where grantee in ('anon', 'authenticated', 'service_role') and table_name in ('wiped_rows', 'org_wipe')));
select t.chk('wiped_guard داخلية، وreserve_nos للمستخدمين فقط كما في v29',
  not has_function_privilege('authenticated', 'wiped_guard()', 'execute') and not has_function_privilege('anon', 'wiped_guard()', 'execute') and not has_function_privilege('service_role', 'wiped_guard()', 'execute')
  and has_function_privilege('authenticated', 'reserve_nos(uuid,text,int,bigint)', 'execute') and not has_function_privilege('anon', 'reserve_nos(uuid,text,int,bigint)', 'execute') and not has_function_privilege('service_role', 'reserve_nos(uuid,text,int,bigint)', 'execute'));
select t.chk('عدد دوال authenticated كما في v30 (29)', (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')) = 29,
  (select count(*)::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')));

-- قبل وجود المنشأة: يتوقف ولا يمسح
\set ON_ERROR_STOP 0
\i db/clean_v31.sql
\set ON_ERROR_STOP 1
select t.chk('بلا منشأة مطابقة: لا شيء', (select count(*) from org_wipe) = 0);

-- منشأة المالك (مدير المنصة) + موظف، ومنشأة أخرى **بنفس الاسم** لشخص آخر
insert into platform_admins(user_id) values (:'A');
insert into orgs(name) values ('عين للبرمجيات') returning id as o1 \gset
insert into members(org_id, user_id, role) values (:'o1', :'A', 'owner'), (:'o1', :'D', 'dallal');
insert into org_subs(org_id, kind) values (:'o1', 'lifetime');
insert into org_settings(org_id, data) values (:'o1', '{"me":{"name":"غيث"}}');
insert into orgs(name) values ('عين للبرمجيات') returning id as o2 \gset
insert into members(org_id, user_id, role) values (:'o2', :'B', 'owner');
insert into org_subs(org_id, kind) values (:'o2', 'lifetime');
create function t.fill(o uuid, p text) returns void language plpgsql as $$
begin
  for i in 1 .. 5 loop
    execute format('insert into stock(org_id,app_id,rec) values (%L,%L,%L)', o, p || 's' || i, json_build_object('id', p || 's' || i, 'pi', 60 + i, 'd', '2026-12-01', 'item', 'طماط', 'off', 'مورد', 'q', 2, 'b', 5));
  end loop;
  for i in 1 .. 3 loop
    execute format('insert into vouchers(org_id,app_id,rec) values (%L,%L,%L)', o, p || 'v' || i, json_build_object('id', p || 'v' || i, 'k', 's', 'no', 20 + i, 'd', '2026-12-01', 'w', 'مورد', 'a', 5));
  end loop;
  execute format('insert into opening_bals(org_id,app_id,rec) values (%L,%L,%L)', o, p || 'o1', '{"id":"o1","t":"off","n":"مورد","a":9,"d":"2026-01-01"}');
  execute format('insert into orders(org_id,app_id,rec) values (%L,%L,%L)', o, p || 'r1', '{"id":"r1","off":"مورد","d":"2026-12-01","L":[]}');
  execute format('insert into parties(org_id,kind,name) values (%L,%L,%L)', o, 'off', 'مورد');
  insert into counters(org_id, key, val) values (o, 'p', 70), (o, 's', 30) on conflict (org_id, key) do update set val = excluded.val;
end $$;
select set_config('request.jwt.claim.sub', :'A', false); select t.fill(:'o1', 'a');
select set_config('request.jwt.claim.sub', :'B', false); select t.fill(:'o2', 'b');
select set_config('request.jwt.claim.sub', '', false);
create table t.snap as select 'stock' tbl, to_jsonb(s) - 'updated_at' j from stock s where org_id = :'o1' union all select 'vouchers', to_jsonb(s) - 'updated_at' from vouchers s where org_id = :'o1'
  union all select 'opening_bals', to_jsonb(s) - 'updated_at' from opening_bals s where org_id = :'o1' union all select 'orders', to_jsonb(s) - 'updated_at' from orders s where org_id = :'o1';
create table t.snap2 as select to_jsonb(s) j from stock s where org_id = :'o2' union all select to_jsonb(s) from vouchers s where org_id = :'o2';

-- قبل التنظيف: v31 وحده لا يغيّر شيئاً (fl ما زال محترماً)
select t.chk('قبل التنظيف: الرقم يحترم رقم الجهاز (fl=80 ← 81)', t.v(:'B', format('select fix_temp_nos(%L, %L, array[-900001]::bigint[], 80)->>%L', :'o2', 'p', '-900001')) = '81');

\i db/clean_v31.sql
select t.chk('مُسحت العمليات الأربع في منشأة المالك', (select count(*) from stock where org_id = :'o1') + (select count(*) from vouchers where org_id = :'o1') + (select count(*) from opening_bals where org_id = :'o1') + (select count(*) from orders where org_id = :'o1') = 0);
select t.chk('المنشأة الأخرى بنفس الاسم لم تُمس', (select count(*) from stock where org_id = :'o2') = 5 and (select count(*) from opening_bals where org_id = :'o2') = 1 and (select count(*) from orders where org_id = :'o2') = 1
  and not exists ((select to_jsonb(s) from stock s where org_id = :'o2' union all select to_jsonb(s) from vouchers s where org_id = :'o2') except select j from t.snap2) and not exists (select 1 from org_wipe where org_id = :'o2') and (select val from counters where org_id = :'o2' and key = 's') = 30);
select t.chk('الباقي: الموردون والأعضاء والاشتراك والإعدادات ومدير المنصة', (select count(*) from parties where org_id = :'o1') = 1 and (select count(*) from members where org_id = :'o1') = 2
  and (select kind from org_subs where org_id = :'o1') = 'lifetime' and (select data #>> '{me,name}' from org_settings where org_id = :'o1') = 'غيث' and (select count(*) from platform_admins) = 1);
select t.chk('النسخة الاحتياطية: 10 سجلات + عدّادان', (select count(*) from wiped_rows where org_id = :'o1' and tbl <> 'counters') = 10 and (select count(*) from wiped_rows where tbl = 'counters') = 2);
select t.chk('سجل التدقيق باقٍ وفيه سطر التنظيف', (select count(*) from audit_log where org_id = :'o1' and note like 'تنظيف بيانات التجربة: 10 سجل%') = 1 and (select count(*) from audit_log where org_id = :'o1' and action = 'add') = 10);

-- الأجهزة القديمة
\set insw 'insert into stock(org_id,app_id,rec) values (%L,%L,%L) on conflict (org_id,app_id) do update set rec = excluded.rec'
select t.chk('جهاز المالك يعيد رفع فاتورة ممسوحة ← مرفوض MKWIP', t.st(:'A', format(:'insw', :'o1', 'as1', '{"id":"as1","pi":61,"d":"2026-12-01"}')) = 'MKWIP');
select t.chk('جهاز الموظف كذلك ← MKWIP', t.st(:'D', format(:'insw', :'o1', 'as2', '{"id":"as2","pi":62,"d":"2026-12-01"}')) = 'MKWIP');
select t.chk('سند ورصيد وطلب ممسوح ← MKWIP', t.st(:'A', format('insert into vouchers(org_id,app_id,rec) values (%L,%L,%L)', :'o1', 'av1', '{"id":"av1"}')) = 'MKWIP'
  and t.st(:'A', format('insert into opening_bals(org_id,app_id,rec) values (%L,%L,%L)', :'o1', 'ao1', '{"id":"ao1"}')) = 'MKWIP' and t.st(:'A', format('insert into orders(org_id,app_id,rec) values (%L,%L,%L)', :'o1', 'ar1', '{"id":"ar1"}')) = 'MKWIP');
select t.chk('ثغرة: غير العضو لا يعرف أن السجل كان موجوداً (نفس رفض RLS)', t.st(:'B', format(:'insw', :'o1', 'as1', '{"id":"as1"}')) = '42501' and t.st(:'B', format(:'insw', :'o1', 'zz9', '{"id":"zz9"}')) = '42501');
select t.chk('ثغرة: المالك لا يقرأ ولا يمسح wiped_rows ولا org_wipe', t.st(:'A', 'select * from wiped_rows') = '42501' and t.st(:'A', 'delete from wiped_rows') = '42501' and t.st(:'A', 'delete from org_wipe') = '42501');

-- الترقيم من 1 حتى لو أرسل الجهاز رقمه القديم
select t.chk('أول فاتورة بعد التنظيف م-1 (الجهاز أرسل fl=70)', t.v(:'A', format('select fix_temp_nos(%L, %L, array[-500001]::bigint[], 70)->>%L', :'o1', 'p', '-500001')) = '1');
select t.chk('أول سند ص-001 (fl=30)', t.v(:'A', format('select fix_temp_nos(%L, %L, array[-500002]::bigint[], 30)->>%L', :'o1', 's', '-500002')) = '1');
select t.chk('فاتورة الموظف التالية م-2 (fl=70)', t.v(:'D', format('select fix_temp_nos(%L, %L, array[-600001]::bigint[], 70)->>%L', :'o1', 'p', '-600001')) = '2');

-- مرة ثانية بعد فواتير حقيقية: لا يمسح شيئاً
select t.chk('سجل جديد يُحفظ عادي', t.st(:'A', format(:'insw', :'o1', 'new1', '{"id":"new1","pi":1,"d":"2026-12-24"}')) = 'ok');
\i db/clean_v31.sql
select t.chk('تشغيل ملف التنظيف مرة ثانية لا يمسح الفاتورة الجديدة', (select count(*) from stock where org_id = :'o1' and app_id = 'new1') = 1 and (select count(*) from wiped_rows where org_id = :'o1' and tbl <> 'counters') = 10);

-- الاسترجاع: يرفض مع وجود فواتير جديدة، ثم ينجح بدونها ويطابق الأصل
\set ON_ERROR_STOP 0
\i db/clean_v31_restore.sql
\set ON_ERROR_STOP 1
select t.chk('الاسترجاع يتوقف إذا سُجّلت فواتير بعد التنظيف', (select count(*) from stock where org_id = :'o1') = 1 and (select count(*) from wiped_rows where org_id = :'o1') = 12);
delete from stock where org_id = :'o1' and app_id = 'new1';
\i db/clean_v31_restore.sql
select t.chk('الاسترجاع يطابق الأصل تماماً (المنشئ والتاريخ والأرقام)', (select count(*) from t.snap) = 10 and not exists (select tbl, j from t.snap except
  (select 'stock', to_jsonb(s) - 'updated_at' from stock s where org_id = :'o1' union all select 'vouchers', to_jsonb(s) - 'updated_at' from vouchers s where org_id = :'o1'
   union all select 'opening_bals', to_jsonb(s) - 'updated_at' from opening_bals s where org_id = :'o1' union all select 'orders', to_jsonb(s) - 'updated_at' from orders s where org_id = :'o1')));
select t.chk('العدّادات رجعت 70 و30', (select val from counters where org_id = :'o1' and key = 'p') = 70 and (select val from counters where org_id = :'o1' and key = 's') = 30);
select t.chk('المشغّلات رجعت تعمل بعد الاسترجاع', not exists (select 1 from pg_trigger where not tgisinternal and tgenabled = 'D') and t.st(:'A', format(:'insw', :'o1', 'as1', '{"id":"as1","pi":61,"d":"2026-12-01"}')) = 'ok');
