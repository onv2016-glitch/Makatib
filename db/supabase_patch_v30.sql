-- =====================================================================
-- حسبة الموردين — تحديث v30: التجربة المجانية (30 عملية من كل نوع، بلا مدة) + التجربة بلا كود
-- منقول من «التاجر الحر» v87 + v88 ومعدّل للموردين. يُشغَّل بعد supabase_patch_v29.sql. آمن لإعادة التشغيل.
-- لا يُشغَّل في Supabase قبل مراجعة المالك.
--
-- ماذا يغيّر:
--   * «وضع التجربة» (org_trial.on): المنشأة تستطيع إنشاء 30 مستنداً من كل نوع:
--       buy = فاتورة استلام (برقمها pi، كل أسطرها مستند واحد)، vs = سند دفع للمورد.
--     السند المولّد من فاتورة (pi لفاتورة استلام موجودة وغير ملغاة) جزء منها ولا يُحسب — حتى 4 سندات غير ملغاة لكل فاتورة،
--     والخامس فما بعده يُحسب سنداً مستقلاً. العدّاد تراكمي: الإلغاء لا يعيده. الطلبات والأرصدة الافتتاحية لا تُحسب.
--   * بعد الحد: يُرفض فقط إنشاء مستند جديد من النوع المستنفد (رمز MKTRL). العرض والتعديل والإلغاء والتصدير تبقى.
--   * التجربة بلا مدة: منشأة وضع التجربة التي اشتراكها «تجريبي» لا تنتهي بتاريخ (org_active/my_sub/plt_orgs معرّفة هنا كاملة).
--   * من يدخل الوضع: كل منشأة **جديدة** تلقائياً (مشغّل على orgs). المنشآت الموجودة وقت التشغيل بلا حد.
--     أي اشتراك مدفوع (m3/m6/y1/lifetime) يلغيه تلقائياً. مدير المنصة يفعّله أو يلغيه يدوياً (plt_trial_set).
--   * create_trial_org(nm, who): أي مستخدم بإيميل مؤكَّد ينشئ منشأة تجربة **بلا كود** — مرة واحدة لكل مستخدم،
--     وحد عام 100 في الساعة للمنصة كلها.
--   * sub_note: نص «تجريبي — تجربة مفتوحة (30 من كل نوع)» وإجراء trial_signup (تعريف كامل).
--
-- لماذا: قرار المالك (2026-12-20) نقل «جرّب بدون حساب» من التاجر الحر: التجربة 30 عملية من كل نوع بلا مدة بدل 7 أيام.
--
-- الجداول الجديدة (بلا أي صلاحية مباشرة لأحد، RLS مفعّل): org_trial، trial_cnt، trial_docs، trial_signups.
-- الدوال الجديدة للتطبيق: my_trial(o)، plt_trial_list()، plt_trial_set(o, enable)، create_trial_org(nm, who). الباقي داخلي.
--
-- التراجع: لا يحذف هذا الملف شيئاً. لإلغاء الحدود عن كل المنشآت بلا حذف:  update org_trial set "on" = false;
--   ولإرجاع التعريفات القديمة لـ org_active/my_sub/plt_orgs/sub_note أعد تشغيل supabase_patch_v29.sql (يرجع «7 أيام»)،
--   ثم احذف المشغّلات: drop trigger if exists b_trial on stock; drop trigger if exists b_trial on vouchers;
--   drop trigger if exists z_trial on orgs; drop trigger if exists z_trial on org_subs;
--   (الجداول الأربع تبقى، ولا تؤثر بلا المشغّلات.) خذ نسخة احتياطية قبل أي حذف.
-- =====================================================================

do $$
begin
  if to_regclass('public.org_subs') is null or to_regprocedure('public.my_role(uuid)') is null then
    raise exception 'شغّل supabase_patch_v29.sql أولاً';
  end if;
end $$;

create table if not exists org_trial (
  org_id uuid primary key references orgs(id) on delete cascade,
  "on" boolean not null default true,
  since timestamptz not null default now(),
  by_user uuid,
  updated_at timestamptz not null default now()
);
create table if not exists trial_cnt (
  org_id uuid not null references orgs(id) on delete cascade,
  k text not null check (k in ('buy', 'vs')),
  n int not null default 0 check (n >= 0),
  primary key (org_id, k)
);
create table if not exists trial_docs (
  org_id uuid not null references orgs(id) on delete cascade,
  k text not null check (k in ('buy', 'vs')),
  doc text not null,
  legacy boolean not null default false,        -- موجود قبل تفعيل الوضع: لا يُحسب
  at timestamptz not null default now(),
  by_user uuid,
  primary key (org_id, k, doc)
);
create table if not exists trial_signups (
  user_id uuid primary key,
  org_id uuid references orgs(id) on delete set null,
  at timestamptz not null default now()
);
create index if not exists trial_signups_at on trial_signups (at);
alter table org_trial enable row level security;
alter table trial_cnt enable row level security;
alter table trial_docs enable row level security;
alter table trial_signups enable row level security;
revoke all on org_trial, trial_cnt, trial_docs, trial_signups from public, anon, authenticated;

-- ---------- ثوابت ومفاتيح ----------
create or replace function trial_limit() returns int language sql immutable as $$ select 30 $$;
create or replace function trial_vcap() returns int language sql immutable as $$ select 4 $$;
create or replace function trial_signup_cap() returns int language sql immutable as $$ select 100 $$;

-- رقم مستند كعدد صحيح (يقبل السالب للأرقام المؤقتة)، وإلا null
create or replace function trial_no(t text) returns bigint language sql immutable as $$
  select case when t ~ '^-?[0-9]{1,15}$' then t::bigint end
$$;

-- نوع المستند: فاتورة استلام buy، سند دفع vs
create or replace function trial_k(t text, r jsonb) returns text language sql immutable as $$
  select case when t = 'stock' then 'buy' when t = 'vouchers' then 'vs' end
$$;

-- مفتاح المستند: فاتورة الاستلام برقمها pi (كل أسطرها مستند واحد)، والسند والسطر بلا رقم بمعرّفه app_id
create or replace function trial_doc(t text, r jsonb, a text) returns text language sql immutable set search_path = public as $$
  select case when t = 'stock' then coalesce('p:' || trial_no(r ->> 'pi'), 'a:' || a) else 'a:' || a end
$$;

-- سند مولّد من فاتورة استلام **موجودة وغير ملغاة** (pi): مفتاحها، وإلا null (الربط برقم لا وجود له أو ملغى لا يُعفي)
create or replace function trial_vkey(o uuid, r jsonb) returns text
language sql stable security definer set search_path = public as $$
  select 'p:' || jn(r ->> 'pi')
   where coalesce(r ->> 'pi', '') <> ''
     and exists (select 1 from stock s where s.org_id = o and not s.x and jn(s.rec ->> 'pi') = jn(r ->> 'pi'))
$$;

create or replace function trial_on(o uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce((select t."on" from org_trial t where t.org_id = o), false)
$$;

-- تسجيل مستندات المنشأة الموجودة كـ«سابقة» (عند التفعيل اليدوي): لا تُحسب ولا تُمنع من التعديل أو إضافة أسطر لها
create or replace function trial_snapshot(o uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  insert into trial_docs(org_id, k, doc, legacy)
    select distinct o, 'buy', trial_doc('stock', rec, app_id), true from stock where org_id = o
  on conflict do nothing;
  insert into trial_docs(org_id, k, doc, legacy)
    select distinct o, 'vs', trial_doc('vouchers', rec, app_id), true from vouchers where org_id = o
  on conflict do nothing;
end $$;

create or replace function trial_deny(kk text) returns void language plpgsql as $$
begin
  raise exception '%', case kk
    when 'buy' then 'انتهت فواتير الاستلام المجانية في التجربة (' || trial_limit() || '). اشترك للمتابعة — بياناتك محفوظة ويمكنك العرض والتعديل والتصدير'
    else            'انتهت سندات الدفع المجانية في التجربة (' || trial_limit() || '). اشترك للمتابعة — بياناتك محفوظة ويمكنك العرض والتعديل والتصدير'
  end using errcode = 'MKTRL', hint = 'MKTRIAL:' || kk;
end $$;

-- ---------- المشغّل (b_trial: بعد a0_sub و a1_pw و a_prep أبجدياً، فالصلاحيات والاشتراك أولاً) ----------
create or replace function trial_guard() returns trigger
language plpgsql security definer set search_path = public as $$
declare kk text; dc text; lk text; c int; tn text := tg_table_name;
begin
  if not trial_on(new.org_id) then return new; end if;
  kk := trial_k(tn, new.rec);
  if kk is null or new.x then return new; end if;                         -- لا يُحسب، أو ملغى (لا يُنشئ مستنداً)
  dc := trial_doc(tn, new.rec, new.app_id);
  -- سند مرتبط بفاتورة موجودة: جزء منها ما دام عدد السندات المعفاة غير الملغاة عليها أقل من السقف.
  -- قفل معاملة على (المنشأة، الفاتورة) حتى لا يتجاوز طلبان متزامنان السقف. السند المحسوب سابقاً لا يشغل مكاناً.
  if tn = 'vouchers' then
    lk := trial_vkey(new.org_id, new.rec);
    if lk is not null and not exists (select 1 from trial_docs d where d.org_id = new.org_id and d.doc = dc) then
      perform pg_advisory_xact_lock(hashtextextended('mktrial:v:' || new.org_id::text || ':' || lk, 30));
      if (select count(*) from vouchers v
           where v.org_id = new.org_id and v.app_id <> new.app_id and not v.x and v.rec ? 'pi'
             and trial_vkey(v.org_id, v.rec) = lk
             and not exists (select 1 from trial_docs d where d.org_id = v.org_id and d.doc = 'a:' || v.app_id)) < trial_vcap() then
        return new;
      end if;
    end if;
  end if;
  -- عدّاد المنشأة لهذا النوع مقفل حتى نهاية المعاملة: طلبان متزامنان لا يتجاوزان الحد ولا يحسبان نفس المستند مرتين
  if not exists (select 1 from trial_cnt where org_id = new.org_id and trial_cnt.k = kk) then
    insert into trial_cnt(org_id, k, n) values (new.org_id, kk, 0) on conflict do nothing;
  end if;
  select n into c from trial_cnt where org_id = new.org_id and trial_cnt.k = kk for update;
  if exists (select 1 from trial_docs where org_id = new.org_id and trial_docs.k = kk and doc = dc) then
    return new;                                                          -- سطر آخر في نفس الفاتورة، أو إعادة إرسال، أو تعديل
  end if;
  if c >= trial_limit() then perform trial_deny(kk); end if;
  insert into trial_docs(org_id, k, doc, by_user) values (new.org_id, kk, dc, auth.uid());
  update trial_cnt set n = n + 1 where org_id = new.org_id and trial_cnt.k = kk;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['stock', 'vouchers'] loop
    execute format('drop trigger if exists b_trial on %I', t);
    execute format('create trigger b_trial before insert or update on %I for each row execute function trial_guard()', t);
  end loop;
end $$;

-- المنشأة الجديدة تبدأ في وضع التجربة (الموجودة قبل التحديث بلا صف = بلا حد)
create or replace function trial_new_org() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into org_trial(org_id, "on", by_user) values (new.id, true, auth.uid()) on conflict (org_id) do nothing;
  return new;
end $$;
drop trigger if exists z_trial on orgs;
create trigger z_trial after insert on orgs for each row execute function trial_new_org();

-- اشتراك مدفوع (إنشاء بكود مدفوع، تجديد بكود، «دائم» من اللوحة) يلغي وضع التجربة. «تمديد/حتى تاريخ/إيقاف» (custom) لا يلغيه.
create or replace function trial_paid() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.kind in ('m3', 'm6', 'y1', 'lifetime') then
    update org_trial set "on" = false, by_user = auth.uid(), updated_at = now() where org_id = new.org_id and "on";
  end if;
  return new;
end $$;
drop trigger if exists z_trial on org_subs;
create trigger z_trial after insert or update on org_subs for each row execute function trial_paid();

-- ---------- التجربة بلا مدة ----------
create or replace function trial_open(o uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select trial_on(o) and exists (select 1 from org_subs s where s.org_id = o and s.kind = 'trial')
$$;

-- (تعريف v29 كاملاً + التجربة المفتوحة) هل اشتراك المنشأة ساري؟ يستخدمه enforce_sub
create or replace function org_active(o uuid) returns boolean
language sql stable security definer set search_path = public as
$$ select exists (select 1 from org_subs s where s.org_id = o and (s.ends is null or s.ends > now()))
       or trial_open(o) $$;

-- (تعريف v29 كاملاً) حالة اشتراك منشأتي؛ التجربة المفتوحة: active بلا تاريخ انتهاء، open=true و lim
create or replace function my_sub(o uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare s org_subs;
begin
  if my_role(o) is null then raise exception 'غير مسموح' using errcode = '42501'; end if;
  select * into s from org_subs where org_id = o;
  if not found then return jsonb_build_object('kind', null, 'active', false, 'now', now()); end if;
  if trial_open(o) then
    return jsonb_build_object('kind', s.kind, 'starts', s.starts, 'ends', null, 'now', now(), 'active', true,
      'open', true, 'lim', trial_limit(), 'days', null);
  end if;
  return jsonb_build_object('kind', s.kind, 'starts', s.starts, 'ends', s.ends, 'now', now(),
    'active', s.ends is null or s.ends > now(),
    'days', case when s.ends is null then null else ceil(extract(epoch from (s.ends - now())) / 86400) end);
end $$;

-- (تعريف v29 كاملاً) لوحة المنصة: active يحسب التجربة المفتوحة
create or replace function plt_orgs() returns table(org_id uuid, name text, created_at timestamptz, owners text,
  members int, kind text, ends timestamptz, active boolean)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  return query select o.id, o.name, o.created_at,
    (select string_agg(u.email::text, '، ' order by m.created_at) from members m join auth.users u on u.id = m.user_id where m.org_id = o.id and m.role = 'owner'),
    (select count(*)::int from members m where m.org_id = o.id),
    s.kind, s.ends, coalesce(s.ends is null or s.ends > now(), false) or trial_open(o.id)
    from orgs o left join org_subs s on s.org_id = o.id order by o.created_at desc;
end $$;

-- (تعريف v29 كاملاً + نص التجربة المفتوحة وإجراء trial_signup)
create or replace function sub_note(o uuid, act text, k text, oe timestamptz, ne timestamptz, cid bigint, nt text) returns void
language plpgsql security definer set search_path = public as $$
begin
  insert into sub_log(org_id, by_user, action, kind, old_ends, new_ends, code_id, note) values (o, auth.uid(), act, k, oe, ne, cid, nt);
  insert into audit_log(org_id, tbl, ref, action, note)
  values (o, 'subscription', k, 'sub',
          case act when 'create' then 'تفعيل اشتراك' when 'redeem' then 'تجديد بكود' when 'trial_signup' then 'بدء تجربة مجانية بلا كود'
                   else 'تعديل من إدارة المنصة' end
          || ' · ' || case k when 'trial' then 'تجريبي — تجربة مفتوحة (30 من كل نوع)' when 'm3' then '3 شهور' when 'm6' then '6 شهور'
                             when 'y1' then 'سنة' when 'lifetime' then 'دائم' else 'مخصص' end
          || case when ne is null or k = 'trial' then '' else ' · حتى ' || to_char(ne at time zone 'Asia/Riyadh', 'YYYY-MM-DD') end);
end $$;

-- ---------- دوال التطبيق ----------
-- أي عضو: حالة التجربة والعدّادات (on = محدودة الآن)
create or replace function my_trial(o uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  if my_role(o) is null then raise exception 'غير مسموح' using errcode = '42501'; end if;
  return jsonb_build_object('on', trial_on(o), 'lim', trial_limit(),
    'buy', coalesce((select n from trial_cnt where org_id = o and k = 'buy'), 0),
    'vs',  coalesce((select n from trial_cnt where org_id = o and k = 'vs'), 0));
end $$;

-- مدير المنصة: كل المنشآت مع وضع التجربة وعدّاداتها
create or replace function plt_trial_list() returns table(org_id uuid, trial boolean, buy int, vs int)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  return query select o.id, coalesce(t."on", false),
    coalesce((select n from trial_cnt c where c.org_id = o.id and c.k = 'buy'), 0),
    coalesce((select n from trial_cnt c where c.org_id = o.id and c.k = 'vs'), 0)
    from orgs o left join org_trial t on t.org_id = o.id order by o.created_at desc;
end $$;

-- مدير المنصة: تفعيل وضع التجربة لمنشأة أو إلغاؤه (العدّادات تبقى — تراكمية)
create or replace function plt_trial_set(o uuid, enable boolean) returns void
language plpgsql security definer set search_path = public as $$
declare v boolean := enable;
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  if v is null then raise exception 'قيمة غير صالحة'; end if;
  if not exists (select 1 from orgs where id = o) then raise exception 'منشأة غير موجودة'; end if;
  perform 1 from orgs where id = o for update;
  if v then perform trial_snapshot(o); end if;
  insert into org_trial(org_id, "on", by_user, updated_at) values (o, v, auth.uid(), now())
  on conflict (org_id) do update set "on" = excluded."on", by_user = excluded.by_user, updated_at = now();
  insert into sub_log(org_id, by_user, action, note) values (o, auth.uid(), case when v then 'trial_on' else 'trial_off' end, null);
end $$;

-- التجربة بلا كود: مستخدم مسجّل بإيميل مؤكَّد ينشئ منشأة تجربة — مرة واحدة لكل مستخدم، وحد عام في الساعة
create or replace function create_trial_org(nm text, who text default null) returns uuid
language plpgsql security definer set search_path = public as $$
declare
  u uuid := auth.uid();
  n text := regexp_replace(btrim(coalesce(nm, '')), '\s+', ' ', 'g');
  w text := nullif(regexp_replace(btrim(coalesce(who, '')), '\s+', ' ', 'g'), '');
  o uuid;
begin
  if u is null then raise exception 'سجّل الدخول أولاً' using errcode = '42501'; end if;
  perform pw_block();
  if not exists (select 1 from auth.users where id = u and email_confirmed_at is not null) then
    raise exception 'أكّد بريدك الإلكتروني من الرسالة المرسلة إليك ثم أعد المحاولة' using errcode = 'MKCNF';
  end if;
  if n = '' then raise exception 'اكتب اسم المنشأة'; end if;
  if w is null then raise exception 'اكتب اسمك'; end if;
  if length(n) > 120 then raise exception 'اسم المنشأة طويل (120 حرفاً على الأكثر)'; end if;
  if length(w) > 60 then raise exception 'الاسم طويل (60 حرفاً على الأكثر)'; end if;
  -- قفل واحد لكل الإنشاءات: الحد العام والواحدة لكل مستخدم لا يتجاوزهما طلبان متزامنان
  perform pg_advisory_xact_lock(hashtextextended('mktrial:signup', 30));
  if exists (select 1 from trial_signups where user_id = u) then
    raise exception 'لديك منشأة تجربة بالفعل' using errcode = 'MKTR1';
  end if;
  if exists (select 1 from members where user_id = u and role = 'owner') then
    raise exception 'لديك منشأة بالفعل';
  end if;
  if (select count(*) from trial_signups where at > now() - interval '1 hour') >= trial_signup_cap() then
    raise exception 'الخدمة مزدحمة الآن، حاول لاحقاً' using errcode = 'MKLIM';
  end if;
  -- مثل create_org (v29) بالضبط، والنوع trial بلا كود
  insert into orgs(name) values (n) returning id into o;
  insert into members(org_id, user_id, role, display_name) values (o, u, 'owner', w);
  insert into org_subs(org_id, kind, starts, ends, updated_by) values (o, 'trial', now(), now() + sub_iv('trial'), u);
  insert into org_settings(org_id) values (o);
  insert into org_trial(org_id, "on", by_user) values (o, true, u)
  on conflict (org_id) do update set "on" = true, by_user = excluded.by_user, updated_at = now();
  insert into trial_signups(user_id, org_id) values (u, o);
  perform sub_note(o, 'trial_signup', 'trial', null, null, null, null);
  return o;
end $$;

-- ---------- الصلاحيات ----------
revoke execute on function trial_limit(), trial_vcap(), trial_signup_cap(), trial_no(text), trial_k(text, jsonb), trial_doc(text, jsonb, text),
  trial_vkey(uuid, jsonb), trial_on(uuid), trial_snapshot(uuid), trial_deny(text), trial_guard(), trial_new_org(), trial_paid(),
  trial_open(uuid), org_active(uuid), my_sub(uuid), plt_orgs(), sub_note(uuid, text, text, timestamptz, timestamptz, bigint, text),
  my_trial(uuid), plt_trial_list(), plt_trial_set(uuid, boolean), create_trial_org(text, text)
  from public, anon, authenticated, service_role;
grant execute on function my_sub(uuid), plt_orgs(), my_trial(uuid), plt_trial_list(), plt_trial_set(uuid, boolean), create_trial_org(text, text)
  to authenticated;
