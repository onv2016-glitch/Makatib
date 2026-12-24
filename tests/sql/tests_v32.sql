-- اختبارات v32: ثغرات الاختبار الشامل. تُشغَّل على: prelude + v29 + v30 + v31 + v32 مرتين.
\i tests/sql/helpers.sql
\set A  'a1000000-0000-0000-0000-000000000001'
\set D  'd1000000-0000-0000-0000-000000000001'
\set E  'e1000000-0000-0000-0000-000000000001'
\set C  'c1000000-0000-0000-0000-000000000001'
\set B  'b1000000-0000-0000-0000-000000000001'
\set F  'f1000000-0000-0000-0000-000000000001'
insert into auth.users(id, email) values (:'A','a@x.com'),(:'D','d@x.com'),(:'E','e@x.com'),(:'C','c@x.com'),(:'B','b@x.com'),(:'F','f@x.com');
insert into orgs(name) values ('م1') returning id as o1 \gset
insert into members(org_id, user_id, role) values (:'o1', :'A', 'owner');
insert into members(org_id, user_id, role) values (:'o1', :'D', 'dallal'), (:'o1', :'E', 'dallal'), (:'o1', :'C', 'accountant'), (:'o1', :'F', 'owner');
insert into org_subs(org_id, kind) values (:'o1', 'lifetime');
insert into org_settings(org_id, data) values (:'o1', '{}');
insert into orgs(name) values ('م2') returning id as o2 \gset
insert into members(org_id, user_id, role) values (:'o2', :'B', 'owner');
insert into org_subs(org_id, kind) values (:'o2', 'lifetime');
select set_config('t.o', :'o1', false);
-- إضافة سطر استلام: ins(id, pi, q, b, زيادة)
create function t.ins(id text, pi text, q text, b text, extra text default '{}') returns text language sql as $$
  select format('insert into stock(org_id,app_id,rec) values (%L,%L,%L)', current_setting('t.o'), id,
    jsonb_build_object('id', id, 'd', to_char(riyadh_today(),'YYYY-MM-DD'), 'off', 'مورد', 'item', 'طماط', 'pi', pi::jsonb, 'q', q::jsonb, 'b', b::jsonb) || extra::jsonb) $$;
create function t.ups(id text, pi text, q text, b text, extra text default '{}') returns text language sql as $$
  select t.ins(id, pi, q, b, extra) || ' on conflict (org_id, app_id) do update set rec = excluded.rec' $$;

select t.chk('RLS مفعّل على كل الجداول', not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity));
select t.chk('الدوال الداخلية بلا صلاحية لأحد', not exists (
  select 1 from unnest(array['max_doc_no()','max_used_no(uuid,text)','apply_temp_no(uuid,text,bigint,bigint)','op_guard()','inv_clean()','audit_stamp()','staff_reset_ok(uuid,uuid)']) f,
    unnest(array['anon','authenticated','service_role']) r where has_function_privilege(r, f, 'execute')));
select t.chk('عدد دوال authenticated كما هو (29)', (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')) = 29);
select t.chk('anon بلا دوال جديدة', not has_function_privilege('anon', 'my_trial(uuid)', 'execute') and not has_function_privilege('anon', 'reserve_nos(uuid,text,int,bigint)', 'execute'));

-- ===== الموظف: السالب =====
select t.run('المالك يضيف فاتورته 1', :'A', t.ins('a1', '1', '10', '100'), 'rows:1');
select t.run('موظف: عدد سالب مرفوض', :'D', t.ins('n1', '-501', '-9', '100'), 'fail');
select t.run('موظف: سعر سالب مرفوض', :'D', t.ins('n2', '-502', '9', '-100'), 'fail');
select t.run('موظف: عدد كنص مرفوض', :'D', t.ins('n3', '-503', '"-9"', '100'), 'fail');
select t.run('موظف: صفر و«لم يصل» مقبول', :'D', t.ins('d0', '-504', '0', '0', '{"pp":1,"pq":1}'), 'rows:1');
select t.run('موظف: تعديل سطره إلى سالب مرفوض', :'D', t.ups('d0', '-504', '-5', '10'), 'fail');
select t.run('المالك: السالب مسموح', :'A', t.ins('a1n', '1', '-1', '100'), 'rows:1');
-- ===== الموظف: الإضافة على فاتورة غيره =====
select t.run('موظف: سطر على فاتورة المالك مرفوض', :'D', t.ins('h1', '1', '5', '5'), 'fail');
select t.run('موظف: سطر على فاتورة المالك برقم نصي مرفوض', :'D', t.ins('h2', '"1"', '5', '5'), 'fail');
select t.run('موظف: بأصفار قبل الرقم مرفوض', :'D', t.ins('h3', '"0001"', '5', '5'), 'fail');
select t.run('موظف: ولو كان السطر ملغى', :'D', t.ins('h4', '1', '5', '5', '{"x":1}'), 'fail');
select t.run('موظف: رقم غير صالح مرفوض', :'D', t.ins('h5', '"1 "', '5', '5'), 'fail');
select t.run('موظف: فاتورته بلا رقم', :'D', t.ins('d1', '-600', '2', '50'), 'rows:1');
select t.run('موظف: سطر ثانٍ في فاتورته', :'D', t.ins('d2', '-600', '3', '50'), 'rows:1');
select t.run('موظف آخر: على فاتورة زميله مرفوض', :'E', t.ins('e1', '-600', '3', '50'), 'fail');
select t.run('موظف: نقل سطره إلى فاتورة المالك مرفوض', :'D', t.ups('d2', '1', '3', '50'), 'fail');
select t.chk('ترقيم فاتورة الموظف = 2', t.v(:'D', format('select fix_temp_nos(%L, ''p'', array[-600]::bigint[], 0)', :'o1')) = '{"-600": 2}', t.v(:'D', format('select fix_temp_nos(%L, ''p'', array[-600]::bigint[], 0)', :'o1')));
select t.chk('السطران أخذا 2', (select count(*) from stock where rec ->> 'pi' = '2') = 2);
select t.run('موظف: سطر بالرقم النهائي لفاتورته', :'D', t.ins('d3', '2', '1', '50'), 'rows:1');
select t.run('موظف: إعادة الرفع (upsert) لسطره', :'D', t.ups('d3', '2', '4', '50'), 'rows:1');
-- الالتفاف عبر رقم مؤقت سبق ترقيمه لفاتورة غيره
select t.run('المالك: فاتورة بلا رقم', :'A', t.ins('a7', '-700', '1', '10'), 'rows:1');
select t.v(:'A', format('select fix_temp_nos(%L, ''p'', array[-700]::bigint[], 0)', :'o1'));
select t.run('موظف: الرقم المؤقت لفاتورة المالك مرفوض', :'D', t.ins('h7', '-700', '1', '10'), 'fail');
-- من يوم سابق
select t.run('موظف: فاتورة ستصير قديمة', :'E', t.ins('e4', '-800', '1', '10'), 'rows:1');
select t.v(:'E', format('select fix_temp_nos(%L, ''p'', array[-800]::bigint[], 0)', :'o1'));
alter table stock disable trigger user;
update stock set created_at = now() - interval '2 days' where app_id = 'e4';
alter table stock enable trigger user;
select t.run('موظف: سطر على فاتورته القديمة مرفوض', :'E', t.ins('e5', (select rec ->> 'pi' from stock where app_id = 'e4'), '1', '10'), 'fail');
select t.run('المالك: يضيف على أي فاتورة', :'A', t.ins('a9', (select rec ->> 'pi' from stock where app_id = 'e4'), '1', '10'), 'rows:1');
-- فاتورة بلا رقم رُفعت قبل يومين ثم رُقّمت: الترقيم لا يُمنع
select t.run('موظف: فاتورة معلّقة', :'E', t.ins('e6', '-801', '1', '10'), 'rows:1');
select t.run('موظف: فاتورة معلّقة 2', :'E', t.ins('e7', '-801', '1', '10'), 'rows:1');
alter table stock disable trigger user;
update stock set created_at = now() - interval '2 days' where app_id in ('e6', 'e7');
alter table stock enable trigger user;
select t.chk('الترقيم المتأخر يعمل', t.v(:'E', format('select fix_temp_nos(%L, ''p'', array[-801]::bigint[], 0)', :'o1')) not like 'ERR%');
select t.chk('السطران أخذا الرقم', not exists (select 1 from stock where rec ->> 'pi' = '-801'));
-- ===== تخريب الترقيم =====
select t.run('موظف: رقم ضخم مرفوض', :'D', t.ins('b1', '999999999999999', '1', '1'), 'fail');
select t.run('موظف: رقم ضخم ملغى مرفوض', :'D', t.ins('b2', '999999999999999', '1', '1', '{"x":1}'), 'fail');
select t.run('موظف: رقم لم يصدره الخادم مرفوض', :'D', t.ins('b3', '5000', '1', '1'), 'fail');
select t.run('المالك: رقم ضخم مرفوض', :'A', t.ins('b4', '999999999999999', '1', '1'), 'fail');
select t.run('المالك: رفع فاتورة ضيف برقمها', :'A', t.ins('g30', '30', '1', '1'), 'rows:1');
select t.run('المالك: سند برقم ضخم مرفوض', :'A', format('insert into vouchers(org_id,app_id,rec) values (%L,%L,%L)', :'o1', 'v9', '{"id":"v9","no":999999999999999,"d":"2026-12-01","a":5}'), 'fail');
select t.chk('الموظف: fl لا يرفع العدّاد', t.v(:'D', format('select reserve_nos(%L, ''p'', 1, 900000)', :'o1')) = '31', (select val::text from counters where org_id = :'o1' and key = 'p'));
select t.chk('المالك: fl يعمل', t.v(:'A', format('select reserve_nos(%L, ''p'', 1, 100)', :'o1')) = '101');
select t.chk('المالك: fl ضخم يُهمل', t.v(:'A', format('select reserve_nos(%L, ''p'', 1, 99999999999)', :'o1')) = '102');
-- منشأة مخرّبة من قبل التحديث: الترقيم يكمل من الرقم الصحيح
alter table stock disable trigger user;
insert into stock(org_id, app_id, rec, created_by) values (:'o2', 'z1', '{"id":"z1","pi":7,"d":"2026-12-01"}', :'B'), (:'o2', 'z2', '{"id":"z2","pi":999999999999999,"d":"2026-12-01"}', :'B');
alter table stock enable trigger user;
select t.chk('الرقم الضخم القديم مُهمل', t.v(:'B', format('select reserve_nos(%L, ''p'', 1, 0)', :'o2')) = '8');
select t.run('سجل قديم برقم ضخم يبقى قابلاً للإلغاء', :'B', format('update stock set rec = rec || ''{"x":1}'' where org_id = %L and app_id = ''z2''', :'o2'), 'rows:1');
-- ===== الملغى يبقى ملغى =====
select t.run('المالك يلغي', :'A', t.ups('a1', '1', '10', '100', '{"x":1}'), 'rows:1');
select t.run('جهاز قديم يرفع نسخته غير الملغاة', :'A', t.ups('a1', '1', '99', '100'), 'rows:1');
select t.chk('ما زالت ملغاة', (select x and rec ->> 'x' = '1' from stock where app_id = 'a1'));
insert into vouchers(org_id, app_id, rec, created_by) values (:'o1', 'v1', '{"id":"v1","no":1,"d":"2026-12-01","a":5,"x":1}', :'A');
select t.run('سند ملغى', :'A', format('update vouchers set rec = rec - ''x'' where org_id = %L and app_id = ''v1''', :'o1'), 'rows:1');
select t.chk('السند ما زال ملغى', (select x and rec ->> 'x' = '1' from vouchers where app_id = 'v1'));
-- ===== التجربة =====
insert into org_trial(org_id, "on") values (:'o1', true) on conflict (org_id) do update set "on" = true;
select t.run('تجربة: فاتورة بلا رقم', :'A', t.ins('t1', '-900', '1', '10'), 'rows:1');
select t.v(:'A', format('select fix_temp_nos(%L, ''p'', array[-900]::bigint[], 0)', :'o1'));
select t.chk('تُحسب مرة واحدة بعد الترقيم', (select n from trial_cnt where org_id = :'o1' and k = 'buy') = 1, (select n::text from trial_cnt where org_id = :'o1' and k = 'buy'));
update trial_cnt set n = 5 where org_id = :'o1'; insert into trial_cnt(org_id, k, n) values (:'o1', 'vs', 5) on conflict (org_id, k) do update set n = 5;
select t.chk('المالك يرى عدد السندات', (t.v(:'A', format('select my_trial(%L)', :'o1')))::jsonb ->> 'vs' = '5');
select t.chk('المحاسب يراه', (t.v(:'C', format('select my_trial(%L)', :'o1')))::jsonb ->> 'vs' = '5');
select t.chk('الموظف لا يراه', (t.v(:'D', format('select my_trial(%L)', :'o1')))::jsonb ->> 'vs' = '0');
select t.chk('غير العضو مرفوض', t.v(:'B', format('select my_trial(%L)', :'o1')) = 'ERR:42501');
-- ===== كلمة المرور والدعوات =====
select t.chk('إعادة كلمة مرور موظف', t.svv(format('select staff_reset_check(%L,%L,%L)', :'A', :'o1', :'D')) = 'member', t.svv(format('select staff_reset_check(%L,%L,%L)', :'A', :'o1', :'D')));
insert into invites(org_id, user_id, role, invited_by) values (:'o2', :'D', 'owner', :'B');
select t.chk('موظف عنده دعوة من منشأة أخرى: مرفوض', t.svv(format('select staff_reset_check(%L,%L,%L)', :'A', :'o1', :'D')) = 'ERR:42501');
insert into auth.users(id, email) values ('99000000-0000-0000-0000-000000000001', 'n@x.com');
insert into invites(org_id, user_id, role, invited_by) values (:'o1', '99000000-0000-0000-0000-000000000001', 'owner', :'F');
select t.run('المؤسس يزيل المالك الثاني', :'A', format('select remove_member(%L, %L)', :'o1', :'F'), 'ok');
select t.chk('دعواته أُلغيت، ودعوة المنشأة الأخرى باقية', (select status from invites where org_id = :'o1' and invited_by = :'F') = 'cancelled' and (select status from invites where org_id = :'o2') = 'pending');
-- ===== الأحجام =====
select t.run('محاسب: ملاحظة 5 ميجا', :'C', format('insert into audit_log(org_id,action,note) values (%L,''export'',repeat(''x'',5000000))', :'o1'), 'rows:1');
select t.chk('قُصّت إلى 2000', (select max(length(note)) from audit_log) = 2000);
select t.run('بيانات منشأة بشعار 137 كيلو', :'A', format('update org_settings set data = jsonb_build_object(''me'', jsonb_build_object(''logo'', repeat(''A'',140000))) where org_id = %L', :'o1'), 'rows:1');
select t.run('بيانات منشأة 1 ميجا مرفوضة', :'A', format('update org_settings set data = jsonb_build_object(''z'', repeat(''A'',1000000)) where org_id = %L', :'o1'), 'fail');
