-- اختبارات db/supabase_patch_v30.sql (التجربة المجانية 30 من كل نوع + التجربة بلا كود) — منقولة من tests_v87/v88 في التاجر الحر ومعدّلة.
-- تُشغَّل على: prelude + v29 + tests_v30_pre.sql (منشأة قديمة ببيانات) + v30 مرتين، ثم هذا الملف.
\i tests/sql/helpers.sql
\set OLD  'aa000000-0000-0000-0000-000000000001'
\set OORG 'ab000000-0000-0000-0000-000000000001'
\set P  'f0000000-0000-0000-0000-000000000007'
\set T1 'a1000000-0000-0000-0000-000000000001'
\set TD 'd1000000-0000-0000-0000-000000000001'
\set G  'a2000000-0000-0000-0000-000000000001'
\set U  'a3000000-0000-0000-0000-000000000001'
\set X  'a4000000-0000-0000-0000-000000000001'
insert into auth.users(id, email) values (:'P', 'p@x.com'), (:'T1', 't1@x.com'), (:'TD', 'td@x.com'), (:'G', 'g@x.com'), (:'X', 'x@x.com');
insert into auth.users(id, email, email_confirmed_at) values (:'U', 'u@x.com', null);
insert into platform_admins(user_id) values (:'P');
insert into sub_codes(hash, hint, kind) values (code_hash('HM-TTTT-TTTT-0001'), '0001', 'trial'), (code_hash('HM-PPPP-PPPP-0001'), '0001', 'y1'),
  (code_hash('HM-PPPP-PPPP-0002'), '0002', 'm3'), (code_hash('HM-TTTT-TTTT-0002'), '0002', 'trial');

-- ========== 1) البنية والصلاحيات ==========
select t.chk('RLS مفعّل على كل الجداول (ومنها الأربعة الجديدة)',
  not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity));
select t.chk('لا أحد يقرأ أو يكتب جداول التجربة مباشرة',
  not exists (select 1 from information_schema.role_table_grants where grantee in ('anon', 'authenticated') and table_name in ('org_trial', 'trial_cnt', 'trial_docs', 'trial_signups')));
select t.chk('authenticated: القائمة المسموحة = v29 + my_trial + plt_trial_list + plt_trial_set + create_trial_org',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute'))
  = 'answer_invite,audit_people,cancel_invite,create_org,create_trial_org,fix_temp_nos,is_platform_admin,jn,list_invites,list_members,my_invites,my_orgs,my_pw_temp,my_role,my_sub,my_trial,plt_codes,plt_make_codes,plt_orgs,plt_revoke_code,plt_set_sub,plt_trial_list,plt_trial_set,pw_changed,redeem_code,remove_member,reserve_nos,riyadh_today,set_member_role',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('authenticated', p.oid, 'execute')));
select t.chk('anon لا ينفّذ أي دالة', not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('anon', p.oid, 'execute')));
select t.chk('service_role ما زال staff_* فقط',
  (select string_agg(proname, ',' order by proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and has_function_privilege('service_role', p.oid, 'execute'))
  = 'staff_add,staff_created,staff_reset_check,staff_reset_done');
select t.chk('كل دالة security definer مثبّت لها search_path',
  not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.prosecdef and not coalesce(p.proconfig::text, '') like '%search_path%'));
select t.chk('ثغرة: لا كتابة في trial_cnt', t.st(:'T1', $q$insert into trial_cnt(org_id,k,n) values (gen_random_uuid(),'buy',0)$q$) = '42501');
select t.chk('ثغرة: لا استدعاء trial_guard/trial_snapshot', t.st(:'P', $q$select trial_snapshot(gen_random_uuid())$q$) = '42501');

-- ========== 2) الترقية: المنشأة الموجودة قبل v30 بلا حد ==========
select t.chk('المنشأة القديمة ليست في وضع التجربة', t.v(:'OLD', format('select (my_trial(%L)->>%L)', :'OORG', 'on')) = 'false');
select t.chk('بياناتها كما هي (35 فاتورة و35 سنداً)', (select count(*) from stock where org_id = :'OORG') = 35 and (select count(*) from vouchers where org_id = :'OORG') = 35);
select t.chk('القديمة تضيف بلا حد (فاتورة 36)', t.st(:'OLD', format($q$insert into stock(org_id,app_id,rec) values (%L,'old36','{"id":"old36","pi":36,"d":"2026-12-02","item":"x","off":"y","q":1,"b":1}')$q$, :'OORG')) = 'ok');

-- ========== 3) منشأة جديدة بكود تجريبي: تجربة مفتوحة بلا مدة ==========
select t.chk('إنشاء منشأة بكود تجريبي', t.st(:'T1', $q$select create_org('منشأة تجربة','تيم','HM-TTTT-TTTT-0001')$q$) = 'ok');
select id as torg from orgs where name = 'منشأة تجربة' \gset
insert into members(org_id, user_id, role, display_name) values (:'torg', :'TD', 'dallal', 'موظف');
select t.chk('المنشأة الجديدة في وضع التجربة', t.v(:'T1', format('select my_trial(%L)::text', :'torg'))::jsonb = '{"on":true,"lim":30,"buy":0,"vs":0}'::jsonb,
  t.v(:'T1', format('select my_trial(%L)::text', :'torg')));
select t.chk('my_sub: تجربة مفتوحة بلا تاريخ', (t.v(:'T1', format('select my_sub(%L)::text', :'torg'))::jsonb) @> '{"open":true,"active":true,"lim":30}'::jsonb
  and (t.v(:'T1', format('select my_sub(%L)::text', :'torg'))::jsonb) ->> 'ends' is null);
update org_subs set ends = now() - interval '3 days' where org_id = :'torg';
select t.chk('تاريخ الكود مرّ: ما زالت مفتوحة وتكتب', t.v(:'T1', format('select org_active(%L)::text', :'torg')) is distinct from 'false'
  and t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'tv0','{"id":"tv0","k":"s","no":900,"d":"2026-12-02","w":"m","a":1,"x":1}')$q$, :'torg')) = 'ok');
select t.chk('السند الملغى من البداية لا يُحسب', t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '0');

-- ========== 4) حد فواتير الاستلام 30 ==========
select t.chk('30 فاتورة (كل واحدة بسطرين) تُقبل', t.st(:'T1', format($q$do $d$ begin for i in 1..30 loop
  insert into stock(org_id,app_id,rec) values (%L,'s'||i||'a',jsonb_build_object('id','s'||i||'a','pi',i,'d','2026-12-02','item','أ','off','م','q',1,'b',1));
  insert into stock(org_id,app_id,rec) values (%L,'s'||i||'b',jsonb_build_object('id','s'||i||'b','pi',i,'d','2026-12-02','item','ب','off','م','q',1,'b',1));
 end loop; end $d$$q$, :'torg', :'torg')) = 'ok');
select t.chk('العدّاد 30 (الفاتورة مرة واحدة مهما كان عدد أسطرها)', t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'buy')) = '30');
select t.chk('الفاتورة 31 مرفوضة MKTRL', t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s31','{"id":"s31","pi":31,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1}')$q$, :'torg')) = 'MKTRL');
select t.chk('...والموظف أيضاً (عدّاد المنشأة مشترك)', t.st(:'TD', format($q$insert into stock(org_id,app_id,rec) values (%L,'s31d','{"id":"s31d","pi":32,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1}')$q$, :'torg')) = 'MKTRL');
select t.chk('سطر جديد في فاتورة مسجّلة يُقبل', t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s5c','{"id":"s5c","pi":5,"d":"2026-12-02","item":"ج","off":"م","q":1,"b":1}')$q$, :'torg')) = 'ok');
select t.chk('تعديل سطر مسجّل يُقبل', t.st(:'T1', format($q$update stock set rec = rec || '{"q":9}' where org_id = %L and app_id = 's1a'$q$, :'torg')) = 'ok');
select t.chk('إعادة إرسال نفس السطر (upsert) تُقبل', t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s2a','{"id":"s2a","pi":2,"d":"2026-12-02","item":"أ","off":"م","q":3,"b":1}') on conflict (org_id,app_id) do update set rec = excluded.rec$q$, :'torg')) = 'ok');
select t.chk('الإلغاء يُقبل ولا يعيد الرصيد (تراكمي)', t.st(:'T1', format($q$update stock set rec = rec || '{"x":1}' where org_id = %L and rec->>'pi' = '3'$q$, :'torg')) = 'ok'
  and t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s33','{"id":"s33","pi":33,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1}')$q$, :'torg')) = 'MKTRL');
select t.chk('نقل سطر لرقم فاتورة جديد بالتعديل = فاتورة جديدة مرفوضة', t.st(:'T1', format($q$update stock set rec = rec || '{"pi":44}' where org_id = %L and app_id = 's6b'$q$, :'torg')) = 'MKTRL');
select t.chk('سطر ملغى من البداية برقم جديد لا يُرفض', t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s45','{"id":"s45","pi":45,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1,"x":1}')$q$, :'torg')) = 'ok');
select t.chk('...لكن إرجاعه (x=0) يُرفض', t.st(:'T1', format($q$update stock set rec = rec - 'x' where org_id = %L and app_id = 's45'$q$, :'torg')) = 'MKTRL');

-- ========== 5) سندات الدفع: 30 مستقلة، والمرتبطة بفاتورة معفاة حتى 4 ==========
select t.chk('4 سندات مرتبطة بالفاتورة 7 معفاة', t.st(:'T1', format($q$do $d$ begin for i in 1..4 loop
  insert into vouchers(org_id,app_id,rec) values (%L,'l'||i,jsonb_build_object('id','l'||i,'k','s','no',100+i,'pi',7,'d','2026-12-02','w','م','a',1)); end loop; end $d$$q$, :'torg')) = 'ok'
  and t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '0');
select t.chk('الخامس على نفس الفاتورة يُحسب سنداً مستقلاً', t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'l5','{"id":"l5","k":"s","no":105,"pi":7,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'ok'
  and t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '1');
select t.chk('مرتبط بفاتورة ملغاة (3) يُحسب', t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'lx','{"id":"lx","k":"s","no":106,"pi":3,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'ok'
  and t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '2');
select t.chk('مرتبط برقم لا وجود له يُحسب', t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'ln','{"id":"ln","k":"s","no":107,"pi":999,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'ok'
  and t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '3');
select t.chk('إلغاء سند معفى يحرّر مكاناً على الفاتورة', t.st(:'T1', format($q$update vouchers set rec = rec || '{"x":1}' where org_id = %L and app_id = 'l1'$q$, :'torg')) = 'ok'
  and t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'l6','{"id":"l6","k":"s","no":108,"pi":7,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'ok'
  and t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'vs')) = '3');
select t.chk('سندات مستقلة حتى 30 ثم MKTRL', t.st(:'T1', format($q$do $d$ begin for i in 1..27 loop
  insert into vouchers(org_id,app_id,rec) values (%L,'v'||i,jsonb_build_object('id','v'||i,'k','s','no',200+i,'d','2026-12-02','w','م','a',1)); end loop; end $d$$q$, :'torg')) = 'ok'
  and t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v31','{"id":"v31","k":"s","no":300,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'MKTRL');
create function t.em(u uuid, q text) returns text language plpgsql as $$
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin execute 'set local role authenticated'; execute q; execute 'reset role'; return 'ok';
 exception when others then return sqlerrm; end;
end $$;
grant execute on function t.em(uuid, text) to authenticated;
select t.chk('رسالة الرفض عربية واضحة', t.em(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'v32','{"id":"v32","k":"s","no":302,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg'))
  like 'انتهت سندات الدفع المجانية في التجربة (30)%اشترك للمتابعة%');
select t.chk('بعد الحد: السند المرتبط بفاتورة فعّالة (ضمن 4) ما زال مقبولاً', t.st(:'T1', format($q$insert into vouchers(org_id,app_id,rec) values (%L,'l8','{"id":"l8","k":"s","no":301,"pi":8,"d":"2026-12-02","w":"م","a":1}')$q$, :'torg')) = 'ok');
select t.chk('الطلبات والأرصدة الافتتاحية لا تُحسب ولا تُمنع', t.st(:'T1', format($q$insert into orders(org_id,app_id,rec) values (%L,'o1','{"id":"o1","off":"م","L":[]}')$q$, :'torg')) = 'ok'
  and t.st(:'T1', format($q$insert into opening_bals(org_id,app_id,rec) values (%L,'b1','{"id":"b1","n":"م","a":5}')$q$, :'torg')) = 'ok');

-- ========== 6) الاشتراك المدفوع يلغي الحد ==========
select t.chk('تجديد بكود سنة', t.st(:'T1', format($q$select redeem_code(%L,'HM-PPPP-PPPP-0001')$q$, :'torg')) = 'ok');
select t.chk('...يلغي وضع التجربة والتاريخ يعود', t.v(:'T1', format('select my_trial(%L)->>%L', :'torg', 'on')) = 'false'
  and (t.v(:'T1', format('select my_sub(%L)::text', :'torg'))::jsonb) ->> 'open' is null);
select t.chk('...والفاتورة 31 صارت مقبولة', t.st(:'T1', format($q$insert into stock(org_id,app_id,rec) values (%L,'s31','{"id":"s31","pi":31,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1}')$q$, :'torg')) = 'ok');

\set Y 'a5000000-0000-0000-0000-000000000001'
insert into auth.users(id, email) values (:'Y', 'y@x.com');
insert into sub_codes(hash, hint, kind) values (code_hash('HM-PPPP-PPPP-0003'), '0003', 'm6');
select t.chk('إنشاء منشأة بكود مدفوع', t.st(:'Y', $q$select create_org('منشأة Y','ي','HM-PPPP-PPPP-0003')$q$) = 'ok');
select id as yorg from orgs where name = 'منشأة Y' \gset
select t.chk('...ليست في وضع التجربة', t.v(:'Y', format('select my_trial(%L)->>%L', :'yorg', 'on')) = 'false');
select t.chk('مدير المنصة ينشئ منشأة بلا كود (دائم)', t.st(:'P', $q$select create_org('منشأة المنصة','مدير',null)$q$) = 'ok');
select id as porg from orgs where name = 'منشأة المنصة' \gset
select t.chk('...ليست في وضع التجربة', t.v(:'P', format('select my_trial(%L)->>%L', :'porg', 'on')) = 'false');

-- ========== 7) لوحة المنصة ==========
select t.chk('غير المدير لا يرى قائمة التجارب', t.st(:'T1', 'select * from plt_trial_list()') = '42501');
select t.chk('غير المدير لا يفعّل التجربة', t.st(:'T1', format('select plt_trial_set(%L, true)', :'OORG')) = '42501');
select t.chk('المدير يفعّل وضع التجربة للمنشأة القديمة', t.st(:'P', format('select plt_trial_set(%L, true)', :'OORG')) = 'ok'
  and t.v(:'OLD', format('select my_trial(%L)->>%L', :'OORG', 'on')) = 'true');
select t.chk('...مستنداتها السابقة لا تُحسب وتُعدَّل وتُضاف لها أسطر', t.v(:'OLD', format('select my_trial(%L)->>%L', :'OORG', 'buy')) = '0'
  and t.st(:'OLD', format($q$update stock set rec = rec || '{"q":7}' where org_id = %L and app_id = 'old1'$q$, :'OORG')) = 'ok'
  and t.st(:'OLD', format($q$insert into stock(org_id,app_id,rec) values (%L,'old1b','{"id":"old1b","pi":1,"d":"2026-12-02","item":"ب","off":"م","q":1,"b":1}')$q$, :'OORG')) = 'ok'
  and t.v(:'OLD', format('select my_trial(%L)->>%L', :'OORG', 'buy')) = '0');
select t.chk('...والجديد يُحسب', t.st(:'OLD', format($q$insert into stock(org_id,app_id,rec) values (%L,'old99','{"id":"old99","pi":99,"d":"2026-12-02","item":"ب","off":"م","q":1,"b":1}')$q$, :'OORG')) = 'ok'
  and t.v(:'OLD', format('select my_trial(%L)->>%L', :'OORG', 'buy')) = '1');
select t.chk('المدير يرى القائمة بعدّاداتها', t.v(:'P', format($q$select buy::text from plt_trial_list() where org_id = %L$q$, :'OORG')) = '1');
select t.chk('المدير يلغي الوضع والعدّاد باقٍ', t.st(:'P', format('select plt_trial_set(%L, false)', :'OORG')) = 'ok'
  and t.v(:'OLD', format('select my_trial(%L)::text', :'OORG'))::jsonb @> '{"on":false,"buy":1}'::jsonb);
select t.chk('sub_log سجّل التفعيل والإلغاء', (select count(*) from sub_log where org_id = :'OORG' and action in ('trial_on', 'trial_off')) = 2);

-- ========== 8) التجربة بلا كود: create_trial_org ==========
select t.chk('بلا جلسة: 42501', t.st(null, $q$select create_trial_org('أ','ب')$q$) = '42501');
select t.chk('بريد غير مؤكد: MKCNF', t.st(:'U', $q$select create_trial_org('أ','ب')$q$) = 'MKCNF');
select t.chk('اسم المنشأة فارغ مرفوض', t.st(:'G', $q$select create_trial_org('   ','ب')$q$) <> 'ok');
select t.chk('اسمك فارغ مرفوض', t.st(:'G', $q$select create_trial_org('أ',' ')$q$) <> 'ok');
select t.chk('النجاح: منشأة تجربة بلا كود', t.st(:'G', $q$select create_trial_org('  تجربة   بلا كود ','غيث')$q$) = 'ok');
select id as gorg from orgs where name = 'تجربة بلا كود' \gset
select t.chk('...الاسم منظّف، والمالك مؤسس، والتجربة مفتوحة', :'gorg' is not null
  and exists (select 1 from members where org_id = :'gorg' and user_id = :'G' and role = 'owner' and founder)
  and (t.v(:'G', format('select my_sub(%L)::text', :'gorg'))::jsonb) @> '{"kind":"trial","open":true}'::jsonb
  and t.v(:'G', format('select my_trial(%L)->>%L', :'gorg', 'on')) = 'true');
select t.chk('...وسجل «بدء تجربة مجانية بلا كود»', exists (select 1 from audit_log where org_id = :'gorg' and action = 'sub' and note like 'بدء تجربة مجانية بلا كود%تجربة مفتوحة%'));
select t.chk('تجربة ثانية لنفس المستخدم: MKTR1', t.st(:'G', $q$select create_trial_org('ثانية','غيث')$q$) = 'MKTR1');
select t.chk('مالك منشأة أخرى لا يبدأ تجربة', t.st(:'T1', $q$select create_trial_org('ثالثة','تيم')$q$) <> 'ok');
insert into pw_temp(user_id) values (:'X');
select t.chk('مستخدم بكلمة مؤقتة لا يبدأ تجربة (MKPWD)', t.st(:'X', $q$select create_trial_org('ب','س')$q$) = 'MKPWD');
delete from pw_temp where user_id = :'X';
insert into trial_signups(user_id, at) select gen_random_uuid(), now() from generate_series(1, 100);
select t.chk('الحد العام 100 في الساعة: MKLIM', t.st(:'X', $q$select create_trial_org('رابعة','س')$q$) = 'MKLIM');
delete from trial_signups where org_id is null;
select t.chk('التجربة بلا كود تُرقّى بكود مدفوع', t.st(:'G', format($q$select redeem_code(%L,'HM-PPPP-PPPP-0002')$q$, :'gorg')) = 'ok'
  and t.v(:'G', format('select my_trial(%L)->>%L', :'gorg', 'on')) = 'false');
select t.chk('الكود التجريبي لا يُستعمل للتجديد (كما في v29)', t.st(:'G', format($q$select redeem_code(%L,'HM-TTTT-TTTT-0002')$q$, :'gorg')) = 'MKCOD');

-- ========== 9) اللوحة: custom بتاريخ يعيد فحص التاريخ ==========
select t.chk('منشأة تجربة جديدة (X بكود تجريبي)', t.st(:'X', $q$select create_org('منشأة X','س','HM-TTTT-TTTT-0002')$q$) = 'ok');
select id as xorg from orgs where name = 'منشأة X' \gset
select t.chk('«إيقاف» من اللوحة يغلقها رغم وضع التجربة', t.st(:'P', format($q$select plt_set_sub(%L,'stop')$q$, :'xorg')) = 'ok'
  and t.st(:'X', format($q$insert into stock(org_id,app_id,rec) values (%L,'x1','{"id":"x1","pi":1,"d":"2026-12-02","item":"أ","off":"م","q":1,"b":1}')$q$, :'xorg')) = 'MKEXP');
select t.chk('plt_orgs: active يحسب التجربة المفتوحة', t.v(:'P', format($q$select active::text from plt_orgs() where org_id = %L$q$, :'gorg')) = 'true');
