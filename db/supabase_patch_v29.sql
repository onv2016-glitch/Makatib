-- =====================================================================
-- حسبة الموردين — قاعدة البيانات على Supabase (النسخة 29: التثبيت الأول)
--
-- ماذا يفعل:
--   ينشئ كل ما يحتاجه التطبيق على مشروع Supabase جديد خاص بحسبة الموردين (مستقل عن «التاجر الحر»):
--   · المنشآت والأعضاء والأدوار: مالك (owner) · موظف (dallal) · محاسب (accountant).
--   · جداول العمليات (موردون فقط، لا عملاء ولا مبيعات):
--       stock        أسطر فواتير الاستلام (S.stock)
--       vouchers     سندات الدفع للمورد (S.vch)
--       opening_bals الأرصدة الافتتاحية للموردين (S.ob)
--       orders       طلبات الموردين (S.ord) — قائمة تجهيز لا تدخل الرصيد
--   · القوائم (الموردون والأصناف)، وإعدادات المنشأة، ومسودة كل مستخدم، وسجل التدقيق.
--   · ترقيم موحّد من الخادم لأرقام فواتير الاستلام (م-) وسندات الدفع (ص-) فلا تتكرر بين الأجهزة.
--   · الاشتراكات بأكواد تبدأ بـ HM- (تجريبي 7 أيام · 3 شهور · 6 شهور · سنة · دائم) ولوحة مدير المنصة.
--   · حسابات الموظفين بكلمة مرور مؤقتة (عبر دالة الخادم mk-admin) والدعوات، والمالك المؤسس.
--   · حد 20 مستخدماً للمنشأة (الأعضاء + الدعوات المعلّقة)، وحد 20 دعوة في اليوم.
--
-- الصلاحيات (يفرضها الخادم مهما أرسل التطبيق):
--   · المالك: كل شيء.
--   · الموظف: يقرأ ويضيف فواتير الاستلام والطلبات، ويعدّل ويلغي فاتورته هو فقط في نفس يوم الرياض،
--     ويعدّل الطلبات. لا يقرأ السندات ولا الأرصدة الافتتاحية ولا سجل التدقيق أصلاً (RLS).
--   · المحاسب: قراءة فقط (ومنها السندات والأرصدة وسجل التدقيق).
--   · الاشتراك المنتهي = قراءة فقط. كلمة مرور مؤقتة لم تُغيَّر = لا كتابة.
--
-- لماذا: مرحلة الخادم (حساب إجباري + مزامنة بين الأجهزة + أدوار + اشتراكات)، منقولة من «التاجر الحر»
--   (db/ v67–v74) ومعدّلة لحسبة الموردين. لا يتصل بمشروع التاجر الحر ولا يشاركه أي شيء.
--
-- طريقة التشغيل: Supabase (مشروع حسبة الموردين) → SQL Editor → New query → الصق الملف كاملاً → Run
-- آمن لإعادة التشغيل: نعم (يمكن تشغيله أكثر من مرة، ولا يحذف ولا يغيّر أي بيانات موجودة).
--
-- بعد التشغيل لأول مرة:
--   1) سجّل حسابك من التطبيق (حساب جديد).
--   2) في SQL Editor (بإيميل حسابك):     select platform_grant('إيميلك@example.com');
--      تصبح مدير المنصة، وتنشئ منشأتك من التطبيق بدون كود (اشتراكها دائم)، وتولّد أكواد العملاء من «لوحة المنصة».
--
-- التراجع: هذا أول تثبيت على مشروع فارغ. قبل وجود بيانات حقيقية: احذف المشروع من لوحة Supabase وأنشئ غيره.
--   بعد وجود بيانات: لا تحذف شيئاً؛ أي تصحيح يكون بملف patch أحدث (خذ نسخة احتياطية من Database → Backups أولاً).
-- =====================================================================

-- ---------- الأنواع ----------
do $$ begin
  create type app_role as enum ('owner', 'dallal', 'accountant');
exception when duplicate_object then null; end $$;

-- ---------- المنشآت والأعضاء ----------
create table if not exists orgs (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  created_at timestamptz not null default now()
);

create table if not exists members (
  org_id uuid not null references orgs(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role app_role not null,
  display_name text,
  founder boolean not null default false,          -- المالك المؤسس (أول عضو): لا يُحذف ولا يُخفَّض
  created_at timestamptz not null default now(),
  primary key (org_id, user_id)
);
create unique index if not exists members_one_founder on members (org_id) where founder;
create index if not exists members_user on members (user_id);

-- دور المستخدم الحالي في منشأة (security definer حتى لا تتكرر قراءة members داخل سياساتها)
create or replace function my_role(o uuid) returns app_role
language sql stable security definer set search_path = public as
$$ select role from members where org_id = o and user_id = auth.uid() $$;

create or replace function riyadh_today() returns date
language sql stable as
$$ select (now() at time zone 'Asia/Riyadh')::date $$;

-- ---------- الإعدادات والقوائم ----------
create table if not exists org_settings (           -- بيانات المنشأة (الاسم والجوال والعنوان): المالك فقط يكتب
  org_id uuid primary key references orgs(id) on delete cascade,
  data jsonb not null default '{}'::jsonb,
  updated_by uuid, updated_at timestamptz
);

create table if not exists parties (                -- الموردون والأصناف
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references orgs(id) on delete cascade,
  kind text not null check (kind in ('off', 'item')),
  name text not null check (length(btrim(name)) > 0 and length(name) <= 200),
  rec jsonb not null default '{}'::jsonb check (jsonb_typeof(rec) = 'object' and pg_column_size(rec) <= 8192),
  created_by uuid default auth.uid(),
  created_at timestamptz not null default now(),
  unique (org_id, kind, name)
);

create table if not exists counters (               -- آخر رقم محجوز لكل نوع: p فاتورة استلام · s سند دفع
  org_id uuid not null references orgs(id) on delete cascade,
  key text not null,
  val bigint not null default 0,
  primary key (org_id, key)
);

create table if not exists drafts (                 -- مسودة فاتورة الاستلام الخاصة بكل مستخدم
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references orgs(id) on delete cascade,
  user_id uuid not null default auth.uid(),
  kind text not null check (kind in ('sd')),
  rec jsonb not null default '{}'::jsonb check (pg_column_size(rec) <= 262144),
  updated_at timestamptz not null default now(),
  unique (org_id, user_id, kind)
);

create table if not exists audit_log (              -- سجل لا يُعدَّل ولا يُحذف
  id bigint generated always as identity primary key,
  org_id uuid not null references orgs(id) on delete cascade,
  user_id uuid,
  at timestamptz not null default now(),
  tbl text, ref text,
  action text not null,
  note text
);
create index if not exists audit_log_org on audit_log (org_id, id desc);
create index if not exists audit_log_inv_send on audit_log (org_id, at) where action = 'inv_send';

-- ---------- جداول العمليات (كل سجل = عملية بسجلها الكامل كما في التطبيق) ----------
do $$
declare t text;
begin
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    execute format($f$
      create table if not exists %I (
        id uuid primary key default gen_random_uuid(),
        org_id uuid not null references orgs(id) on delete cascade,
        app_id text not null check (length(app_id) between 1 and 64),  -- معرّف العملية من التطبيق (يسمح بالإدخال دون إنترنت)
        rec jsonb not null,                         -- سجل العملية
        d date,                                     -- تاريخ العملية (يُستخرج تلقائياً من rec.d)
        x boolean not null default false,           -- ملغاة (تُستخرج من rec.x)
        created_by uuid not null default auth.uid() references auth.users(id),
        created_at timestamptz not null default now(),
        updated_by uuid, updated_at timestamptz,
        unique (org_id, app_id)
      )$f$, t);
    execute format('create index if not exists %I on %I (org_id, d)', t || '_org_d', t);
    if not exists (select 1 from pg_constraint where conname = t || '_rec_ok') then
      execute format('alter table %I add constraint %I check (jsonb_typeof(rec) = ''object'' and pg_column_size(rec) <= 65536)', t, t || '_rec_ok');
    end if;
  end loop;
end $$;

-- 0) قراءة رقم من داخل السجل بأمان (يرجع null لو ليس رقماً صحيحاً موجباً)
create or replace function jn(t text) returns bigint
language sql immutable as
$$ select case when t ~ '^\d{1,15}$' then t::bigint end $$;
create index if not exists stock_pi_no    on stock    (org_id, jn(rec ->> 'pi'));
create index if not exists vouchers_no_no on vouchers (org_id, jn(rec ->> 'no'));

-- ---------- المشغّلات العامة ----------
create or replace function row_prep() returns trigger language plpgsql as $$
begin
  if tg_op = 'INSERT' then
    new.created_by := auth.uid(); new.created_at := now();
    new.updated_by := null;       new.updated_at := null;
  else
    new.org_id := old.org_id; new.app_id := old.app_id;
    new.created_by := old.created_by; new.created_at := old.created_at;
    new.updated_by := auth.uid(); new.updated_at := now();
  end if;
  if nullif(new.rec ->> 'd', '') is not null and new.rec ->> 'd' !~ '^\d{4}-\d{2}-\d{2}$' then
    raise exception 'صيغة التاريخ غير صحيحة: %', new.rec ->> 'd';
  end if;
  new.d := nullif(new.rec ->> 'd', '')::date;
  new.x := coalesce(new.rec ->> 'x', '0') in ('1', 'true');
  return new;
end $$;

-- سجل تلقائي لكل إضافة وتعديل وإلغاء
create or replace function audit_op() returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into audit_log(org_id, user_id, tbl, ref, action)
  values (new.org_id, auth.uid(), tg_table_name, new.app_id,
          case when tg_op = 'INSERT' then 'add'
               when new.x and not old.x then 'cancel'
               else 'edit' end);
  return new;
end $$;

create or replace function audit_stamp() returns trigger language plpgsql as $$
begin new.user_id := auth.uid(); new.at := now(); return new; end $$;
drop trigger if exists audit_stamp on audit_log;
create trigger audit_stamp before insert on audit_log for each row execute function audit_stamp();

-- لا يُحذف آخر مالك ولا يُنزَّل دوره
create or replace function keep_one_owner() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if old.role = 'owner' and (tg_op = 'DELETE' or new.role <> 'owner')
     and exists (select 1 from orgs where id = old.org_id)
     and not exists (select 1 from members where org_id = old.org_id and role = 'owner' and user_id <> old.user_id) then
    raise exception 'لا يمكن حذف آخر مالك أو تغيير دوره';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;
drop trigger if exists keep_one_owner on members;
create trigger keep_one_owner before update or delete on members for each row execute function keep_one_owner();

-- ---------- الترقيم الموحّد ----------
-- p فاتورة استلام (rec.pi في stock) · s سند دفع (rec.no في vouchers)
-- (رقم السطر الداخلي d لا يظهر في أي مستند، فيبقى محلياً على الجهاز)
create or replace function max_used_no(o uuid, k text) returns bigint
language plpgsql stable security definer set search_path = public as $$
declare v bigint;
begin
  -- دالة داخلية (لا execute لأي مستخدم)، والفحص هنا طبقة حماية ثانية
  if coalesce(my_role(o)::text, '') not in ('owner', 'dallal') then raise exception 'غير مسموح' using errcode = '42501'; end if;
  if k = 'p' then select max(jn(rec ->> 'pi')) into v from stock where org_id = o;
  elsif k = 's' then select max(jn(rec ->> 'no')) into v from vouchers where org_id = o;
  end if;
  return coalesce(v, 0);
end $$;

-- من يحجز أرقام نوع معيّن: فواتير الاستلام للمالك والموظف، والسندات للمالك فقط
create or replace function no_can(o uuid, k text) returns void
language plpgsql stable security definer set search_path = public as $$
declare r text := coalesce(my_role(o)::text, '');
begin
  if k not in ('p', 's') then raise exception 'نوع ترقيم غير معروف: %', k; end if;
  if not (r = 'owner' or (r = 'dallal' and k = 'p')) then raise exception 'غير مسموح' using errcode = '42501'; end if;
end $$;

-- حجز مجموعة أرقام متتالية لجهاز (يرجع آخر رقم في المجموعة؛ أولها = الناتج - n + 1)
-- العدّاد لا ينزل أبداً، ويبدأ دائماً بعد أكبر رقم موجود (في الخادم أو على الجهاز: fl)
create or replace function reserve_nos(o uuid, k text, n int default 10, fl bigint default 0) returns bigint
language plpgsql security definer set search_path = public as $$
declare cur bigint; base bigint; v bigint;
begin
  perform no_can(o, k);
  if n is null or n < 1 or n > 200 then raise exception 'عدد غير صالح'; end if;
  if fl is null or fl < 0 or fl > 999999999999 then fl := 0; end if;
  insert into counters(org_id, key, val) values (o, k, 0) on conflict (org_id, key) do nothing;
  select val into cur from counters where org_id = o and key = k for update;
  base := greatest(cur, max_used_no(o, k), fl);
  v := base + n;
  update counters set val = v where org_id = o and key = k;
  return v;
end $$;

-- الأرقام المؤقتة (أُعطيت بدون اتصال بعد نفاد المحجوز) تُثبَّت بأرقام نهائية:
-- نفس الرقم المؤقت يأخذ دائماً نفس الرقم النهائي (لو أُعيد الطلب لا يتكرر ولا يتغير)
create table if not exists temp_nos (
  org_id uuid not null references orgs(id) on delete cascade,
  k text not null,
  tmp bigint not null check (tmp < 0),
  val bigint not null,
  created_by uuid default auth.uid(),
  created_at timestamptz not null default now(),
  primary key (org_id, k, tmp)
);

-- نص الرقم المؤقت كما يظهر في التطبيق (يجب أن يطابق tmpTxt في index.html)
create or replace function tmp_txt(t bigint) returns text
language sql immutable as
$$ select 'مؤقت ' || ((-t) % 100000)::text || ' – غير نهائي' $$;

create or replace function apply_temp_no(o uuid, k text, t bigint, v bigint) returns void
language plpgsql security definer set search_path = public as $$
declare tt text := tmp_txt(t); vs text := v::text; ts text := t::text;
begin
  -- دالة داخلية تُستدعى فقط من fix_temp_nos (لا execute لأي مستخدم)، والفحص هنا طبقة حماية ثانية
  perform no_can(o, k);
  if t is null or t >= 0 or v is null or v <= 0
     or not exists (select 1 from temp_nos m where m.org_id = o and m.k = apply_temp_no.k and m.tmp = t and m.val = v) then
    raise exception 'تثبيت غير صالح';
  end if;
  if k = 'p' then
    update stock set rec = jsonb_set(rec, '{pi}', to_jsonb(v)) where org_id = o and rec ->> 'pi' = ts;
    -- سند «دفع عند الفاتورة» المرتبط بها (يكتبه المالك فقط)
    update vouchers set rec = jsonb_set(rec, '{pi}', to_jsonb(v))
        || case when position(tt in coalesce(rec ->> 'note', '')) > 0 then jsonb_build_object('note', replace(rec ->> 'note', tt, vs)) else '{}'::jsonb end
      where org_id = o and rec ->> 'pi' = ts;
  elsif k = 's' then
    update vouchers set rec = jsonb_set(rec, '{no}', to_jsonb(v)) where org_id = o and rec ->> 'no' = ts;
  end if;
end $$;

-- tmps: الأرقام المؤقتة بترتيب إنشائها. يرجع {"<المؤقت>": النهائي, ...}
create or replace function fix_temp_nos(o uuid, k text, tmps bigint[], fl bigint default 0) returns jsonb
language plpgsql security definer set search_path = public as $$
declare t bigint; v bigint; nw bigint[] := '{}'; res jsonb := '{}'::jsonb; last bigint; i int;
begin
  perform no_can(o, k);
  if tmps is null or cardinality(tmps) > 500 then raise exception 'قائمة غير صالحة'; end if;
  perform pg_advisory_xact_lock(hashtext('mk_fixno:' || o::text || ':' || k));
  foreach t in array tmps loop
    if t is null or t >= 0 then continue; end if;
    if not exists (select 1 from temp_nos where org_id = o and temp_nos.k = fix_temp_nos.k and tmp = t) and not (t = any(nw)) then
      nw := nw || t;
    end if;
  end loop;
  if cardinality(nw) > 0 then
    last := reserve_nos(o, k, cardinality(nw), fl);
    for i in 1 .. cardinality(nw) loop
      insert into temp_nos(org_id, k, tmp, val) values (o, k, nw[i], last - cardinality(nw) + i);
    end loop;
  end if;
  foreach t in array tmps loop
    if t is null or t >= 0 then continue; end if;
    select val into v from temp_nos where org_id = o and temp_nos.k = fix_temp_nos.k and tmp = t;
    perform apply_temp_no(o, k, t, v);
    if t = any(nw) then
      insert into audit_log(org_id, tbl, ref, action, note)
      values (o, 'numbers', k, 'fixno', tmp_txt(t) || ' ← ' || v);
    end if;
    res := res || jsonb_build_object(t::text, v);
  end loop;
  return res;
end $$;

-- ---------- الاشتراكات ----------
create table if not exists platform_admins (       -- مدير(و) المنصة (يُعيَّن من SQL Editor فقط)
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

create table if not exists platform_meta (k text primary key, v text not null);

create table if not exists org_subs (               -- اشتراك كل منشأة
  org_id uuid primary key references orgs(id) on delete cascade,
  kind text not null check (kind in ('lifetime', 'trial', 'm3', 'm6', 'y1', 'custom')),
  starts timestamptz not null default now(),
  ends timestamptz,                                  -- null = دائم
  updated_by uuid,
  updated_at timestamptz not null default now(),
  check ((kind = 'lifetime') = (ends is null))
);

-- أنواع الاشتراك: القيد يُعاد ضبطه كل تشغيل (حذف قيد check وإعادته لا يمس أي بيانات)
alter table org_subs drop constraint if exists org_subs_kind_check;
alter table org_subs add constraint org_subs_kind_check check (kind in ('lifetime', 'trial', 'm3', 'm6', 'y1', 'custom'));

create table if not exists sub_codes (              -- أكواد الاشتراك (يُحفظ هاش الكود فقط وآخر 4 أحرف)
  id bigint generated always as identity primary key,
  hash text not null unique,
  hint text not null,
  kind text not null check (kind in ('trial', 'm3', 'm6', 'y1')),
  note text,
  created_by uuid,
  created_at timestamptz not null default now(),
  used_by uuid,
  used_org uuid references orgs(id) on delete set null,
  used_at timestamptz,
  revoked_at timestamptz
);
alter table sub_codes drop constraint if exists sub_codes_kind_check;
alter table sub_codes add constraint sub_codes_kind_check check (kind in ('trial', 'm3', 'm6', 'y1'));

create table if not exists sub_log (                -- تاريخ كل تفعيل وتجديد وتعديل
  id bigint generated always as identity primary key,
  org_id uuid references orgs(id) on delete cascade,
  at timestamptz not null default now(),
  by_user uuid,
  action text not null,
  kind text,
  old_ends timestamptz,
  new_ends timestamptz,
  code_id bigint,
  note text
);

-- المنشآت الموجودة وقت أول تشغيل: اشتراك دائم (على مشروع جديد لا يوجد شيء)
insert into platform_meta(k, v) values ('v29_installed_at', now()::text) on conflict (k) do nothing;
insert into org_subs(org_id, kind, starts, ends)
  select o.id, 'lifetime', o.created_at, null from orgs o
  where o.created_at <= (select v::timestamptz from platform_meta where k = 'v29_installed_at')
on conflict (org_id) do nothing;

create or replace function sub_iv(k text) returns interval
language sql immutable as
$$ select case k when 'trial' then interval '7 days' when 'm3' then interval '3 months' when 'm6' then interval '6 months' when 'y1' then interval '1 year' end $$;

-- توحيد الكود المُدخل: أرقام عربية → لاتينية، حذف الشرطات والمسافات، أحرف كبيرة
create or replace function code_norm(c text) returns text
language sql immutable as
$$ select upper(regexp_replace(translate(coalesce(c, ''), '٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789'), '[^A-Za-z0-9]', '', 'g')) $$;

create or replace function code_hash(c text) returns text
language sql immutable as
$$ select encode(sha256(convert_to(code_norm(c), 'UTF8')), 'hex') $$;

-- هل اشتراك المنشأة ساري؟ (لا صف = غير ساري)
create or replace function org_active(o uuid) returns boolean
language sql stable security definer set search_path = public as
$$ select exists (select 1 from org_subs s where s.org_id = o and (s.ends is null or s.ends > now())) $$;

-- كود عشوائي: HM-XXXX-XXXX-XXXX (بدون أحرف ملتبسة مثل O/0 و I/1)
create or replace function new_code_text() returns text
language plpgsql volatile as $$
declare a text := 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'; b bytea := uuid_send(gen_random_uuid()) || uuid_send(gen_random_uuid());
        s text := ''; i int; idx int[] := array[0,1,2,3,4,5,9,10,11,12,13,14,16,17,18,19,20,21];
begin
  -- البايتات 6 و 7 و 8 و 15 من كل uuid فيها بتات ثابتة (الإصدار/النوع) فنتجنبها
  for i in 1 .. 12 loop
    s := s || substr(a, (get_byte(b, idx[i]) % length(a)) + 1, 1);
  end loop;
  return 'HM-' || substr(s, 1, 4) || '-' || substr(s, 5, 4) || '-' || substr(s, 9, 4);
end $$;

-- تسجيل حدث اشتراك (في سجل المنصة وفي سجل تدقيق المنشأة)
create or replace function sub_note(o uuid, act text, k text, oe timestamptz, ne timestamptz, cid bigint, nt text) returns void
language plpgsql security definer set search_path = public as $$
begin
  insert into sub_log(org_id, by_user, action, kind, old_ends, new_ends, code_id, note) values (o, auth.uid(), act, k, oe, ne, cid, nt);
  insert into audit_log(org_id, tbl, ref, action, note)
  values (o, 'subscription', k, 'sub',
          case act when 'create' then 'تفعيل اشتراك' when 'redeem' then 'تجديد بكود' else 'تعديل من إدارة المنصة' end
          || ' · ' || case k when 'trial' then 'تجريبي 7 أيام' when 'm3' then '3 شهور' when 'm6' then '6 شهور' when 'y1' then 'سنة' when 'lifetime' then 'دائم' else 'مخصص' end
          || case when ne is null then '' else ' · حتى ' || to_char(ne at time zone 'Asia/Riyadh', 'YYYY-MM-DD') end);
end $$;

-- منشأة منتهية الاشتراك = قراءة فقط (الخادم يرفض أي كتابة)
create or replace function enforce_sub() returns trigger
language plpgsql security definer set search_path = public as $$
declare o uuid;
begin
  o := case when tg_op = 'DELETE' then old.org_id else new.org_id end;
  if not org_active(o) then
    raise exception 'انتهى اشتراك المنشأة: البرنامج للعرض والتصدير فقط حتى التجديد' using errcode = 'MKEXP';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;

-- هل أنا مدير المنصة؟ (ترجع حالة المستخدم نفسه فقط)
create or replace function is_platform_admin() returns boolean
language sql stable security definer set search_path = public as
$$ select auth.uid() is not null and exists (select 1 from platform_admins where user_id = auth.uid()) $$;

-- حالة اشتراك منشأتي (لأي عضو فيها)
create or replace function my_sub(o uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare s org_subs;
begin
  if my_role(o) is null then raise exception 'غير مسموح' using errcode = '42501'; end if;
  select * into s from org_subs where org_id = o;
  if not found then return jsonb_build_object('kind', null, 'active', false, 'now', now()); end if;
  return jsonb_build_object('kind', s.kind, 'starts', s.starts, 'ends', s.ends, 'now', now(),
    'active', s.ends is null or s.ends > now(),
    'days', case when s.ends is null then null else ceil(extract(epoch from (s.ends - now())) / 86400) end);
end $$;

-- ---------- الموظفون والدعوات وكلمة المرور المؤقتة ----------
create table if not exists invites (                -- دعوات الانضمام لمنشأة
  id bigint generated always as identity primary key,
  org_id uuid not null references orgs(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role app_role not null,
  display_name text,
  invited_by uuid,
  created_at timestamptz not null default now(),
  status text not null default 'pending' check (status in ('pending', 'accepted', 'rejected', 'cancelled')),
  decided_at timestamptz
);
create unique index if not exists invites_one_pending on invites (org_id, user_id) where status = 'pending';
create index if not exists invites_user on invites (user_id) where status = 'pending';

create table if not exists pw_temp (                -- كلمات مرور مؤقتة لم تُغيَّر بعد
  user_id uuid primary key references auth.users(id) on delete cascade,
  org_id uuid references orgs(id) on delete set null,   -- المنشأة التي عيّنتها
  set_by uuid,
  set_at timestamptz not null default now(),
  pw_hash text                                          -- بصمة كلمة المرور وقت التعيين (للتحقق أنها تغيّرت)
);

create or replace function rn_ar(r text) returns text language sql immutable as
$$ select case r when 'owner' then 'مالك' when 'dallal' then 'موظف' when 'accountant' then 'محاسب' else coalesce(r, '') end $$;

create or replace function pw_is_temp() returns boolean
language sql stable security definer set search_path = public as
$$ select auth.uid() is not null and exists (select 1 from pw_temp where user_id = auth.uid()) $$;

create or replace function pw_block() returns void language plpgsql security definer set search_path = public as $$
begin
  if pw_is_temp() then raise exception 'غيّر كلمة المرور المؤقتة أولاً' using errcode = 'MKPWD'; end if;
end $$;

-- كلمة مرور مؤقتة لم تُغيَّر = لا كتابة في بيانات المنشأة
create or replace function enforce_pw() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is not null and exists (select 1 from pw_temp where user_id = auth.uid()) then
    raise exception 'غيّر كلمة المرور المؤقتة أولاً' using errcode = 'MKPWD';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;

-- للدوال التي تستدعيها دالة الخادم mk-admin بمفتاح الخدمة نيابةً عن المستخدم:
-- ترفض أي جلسة مستخدم، ثم تجعل auth.uid() = المستخدم المتصل حتى تعمل كل الفحوص والسجل باسمه
create or replace function staff_as(caller uuid) returns void language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is not null then raise exception 'للخادم فقط' using errcode = '42501'; end if;
  if caller is null or not exists (select 1 from auth.users where id = caller) then
    raise exception 'مستخدم غير معروف' using errcode = '42501';
  end if;
  perform set_config('request.jwt.claim.sub', caller::text, true);
end $$;

create or replace function staff_owner(o uuid) returns void language plpgsql security definer set search_path = public as $$
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  perform pw_block();
end $$;

-- حد يومي: 20 دعوة/إضافة مستخدم لكل منشأة في اليوم (بتوقيت الرياض)
create or replace function staff_quota(o uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform pg_advisory_xact_lock(hashtext('mk_staff_quota:' || o::text));
  if (select count(*) from audit_log
       where org_id = o and action = 'inv_send'
         and at >= (date_trunc('day', now() at time zone 'Asia/Riyadh') at time zone 'Asia/Riyadh')) >= 20 then
    raise exception 'وصلت للحد اليومي: 20 إضافة أو دعوة مستخدم للمنشأة في اليوم. حاول غداً.' using errcode = 'MKLIM';
  end if;
end $$;

-- حد الأعضاء: الأعضاء الفعليون + الدعوات المعلّقة ≤ 20
create or replace function org_member_cap() returns int
language sql immutable as $$ select 20 $$;

create or replace function member_cap_check(o uuid, u uuid) returns void
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  perform pg_advisory_xact_lock(hashtext('mk_member_cap:' || o::text));
  if u is not null and (exists (select 1 from members where org_id = o and user_id = u)
                        or exists (select 1 from invites where org_id = o and user_id = u and status = 'pending')) then
    return;                                                                -- موجود أصلاً: لا يزيد العدد
  end if;
  select (select count(*) from members where org_id = o)
       + (select count(*) from invites i where i.org_id = o and i.status = 'pending'
            and not exists (select 1 from members m where m.org_id = o and m.user_id = i.user_id)) into n;
  if n >= org_member_cap() then
    raise exception 'وصلت للحد الأقصى: % مستخدماً للمنشأة (الأعضاء + الدعوات المعلّقة). احذف عضواً أو ألغِ دعوة معلّقة أولاً.', org_member_cap()
      using errcode = 'MKCAP';
  end if;
end $$;

-- دعوة (أو تحديث دعوة معلّقة) + سطر في سجل التدقيق
create or replace function invite_upsert(o uuid, u uuid, r app_role, who text) returns void
language plpgsql security definer set search_path = public as $$
declare e text;
begin
  perform staff_quota(o);
  perform member_cap_check(o, u);
  update invites set role = r, display_name = nullif(btrim(coalesce(who, '')), ''), invited_by = auth.uid(), created_at = now()
   where org_id = o and user_id = u and status = 'pending';
  if not found then
    insert into invites(org_id, user_id, role, display_name, invited_by) values (o, u, r, nullif(btrim(coalesce(who, '')), ''), auth.uid());
  end if;
  select email into e from auth.users where id = u;
  insert into audit_log(org_id, tbl, ref, action, note)
  values (o, 'members', u::text, 'inv_send', coalesce(nullif(btrim(coalesce(who, '')), ''), '—') || ' · ' || coalesce(e, '') || ' · ' || rn_ar(r::text));
end $$;

-- هل يجوز للمتصل (مالك المنشأة o) إعادة تعيين كلمة مرور u؟
-- 'member' عضو · 'inv' حساب أنشأته المنشأة ودعوته معلّقة ولم يُستخدم · 'skip' دعوة لحساب مسجّل من قبل (لا يُمس)
create or replace function staff_reset_ok(o uuid, u uuid) returns text language plpgsql security definer set search_path = public as $$
declare m members; fnd boolean; k text := 'member';
begin
  if u is null or u = auth.uid() then raise exception 'لتغيير كلمة مرورك استخدم «تغيير كلمة المرور»'; end if;
  if exists (select 1 from platform_admins where user_id = u) then raise exception 'غير مسموح' using errcode = '42501'; end if;
  select * into m from members where org_id = o and user_id = u;
  if found then
    select coalesce(bool_or(founder), false) into fnd from members where org_id = o and user_id = auth.uid();
    if m.founder then raise exception 'لا يمكن إعادة تعيين كلمة مرور المالك المؤسس' using errcode = '42501'; end if;
    if m.role = 'owner' and not fnd then raise exception 'المؤسس وحده يعيد تعيين كلمة مرور مالك' using errcode = '42501'; end if;
  elsif not exists (select 1 from invites where org_id = o and user_id = u and status = 'pending') then
    raise exception 'المستخدم ليس عضواً في منشأتك' using errcode = '42501';
  elsif exists (select 1 from pw_temp where user_id = u and org_id = o)
        and not exists (select 1 from members where user_id = u) then
    k := 'inv';
  else
    return 'skip';
  end if;
  if exists (select 1 from members where user_id = u and org_id <> o) then
    raise exception 'هذا المستخدم عضو في منشأة أخرى، يغيّر كلمة مروره بنفسه' using errcode = '42501';
  end if;
  return k;
end $$;

-- حماية الأعضاء والمؤسس (الفرض من الخادم)
create or replace function guard_members() returns trigger language plpgsql security definer set search_path = public as $$
declare me uuid := auth.uid(); fnd boolean;
begin
  if tg_op = 'INSERT' then
    if not exists (select 1 from members where org_id = new.org_id) then
      new.founder := (new.role = 'owner');
    elsif new.founder then
      raise exception 'لا يمكن تعيين مؤسس ثانٍ' using errcode = '42501';
    end if;
    if me is not null and exists (select 1 from pw_temp where user_id = me) then
      raise exception 'غيّر كلمة المرور المؤقتة أولاً' using errcode = 'MKPWD';
    end if;
    return new;
  end if;
  if me is null then return case when tg_op = 'DELETE' then old else new end; end if;   -- SQL Editor / حذف منشأة أو حساب
  if exists (select 1 from pw_temp where user_id = me) then
    raise exception 'غيّر كلمة المرور المؤقتة أولاً' using errcode = 'MKPWD';
  end if;
  select coalesce(bool_or(founder), false) into fnd from members where org_id = old.org_id and user_id = me;
  if tg_op = 'DELETE' then
    if old.founder then raise exception 'لا يمكن إزالة المالك المؤسس' using errcode = '42501'; end if;
    if old.role = 'owner' and not fnd then raise exception 'المؤسس وحده يزيل مالكاً' using errcode = '42501'; end if;
    return old;
  end if;
  if new.founder is distinct from old.founder or new.user_id <> old.user_id or new.org_id <> old.org_id then
    raise exception 'غير مسموح' using errcode = '42501';
  end if;
  if old.role = 'owner' and new.role <> 'owner' then
    if old.founder then raise exception 'لا يمكن تغيير دور المالك المؤسس' using errcode = '42501'; end if;
    if not fnd then raise exception 'المؤسس وحده يغيّر دور مالك' using errcode = '42501'; end if;
  end if;
  return new;
end $$;
drop trigger if exists guard_members on members;
create trigger guard_members before insert or update or delete on members for each row execute function guard_members();

-- سجل تدقيق الأعضاء (يكتبه الخادم وحده، باسم من فعل)
create or replace function audit_members() returns trigger language plpgsql security definer set search_path = public as $$
declare e text;
begin
  if tg_op = 'INSERT' then
    select email into e from auth.users where id = new.user_id;
    insert into audit_log(org_id, tbl, ref, action, note)
    values (new.org_id, 'members', new.user_id::text, 'mem_add', coalesce(new.display_name, '—') || ' · ' || coalesce(e, '') || ' · ' || rn_ar(new.role::text));
  elsif tg_op = 'DELETE' then
    if not exists (select 1 from orgs where id = old.org_id) then return null; end if;   -- حذف المنشأة كاملة
    select email into e from auth.users where id = old.user_id;
    insert into audit_log(org_id, tbl, ref, action, note)
    values (old.org_id, 'members', old.user_id::text, 'mem_del', coalesce(old.display_name, '—') || ' · ' || coalesce(e, '') || ' · ' || rn_ar(old.role::text));
  elsif new.role is distinct from old.role or new.display_name is distinct from old.display_name then
    insert into audit_log(org_id, tbl, ref, action, note)
    values (new.org_id, 'members', new.user_id::text, 'mem_role', coalesce(new.display_name, '—') || ' · '
            || case when new.role is distinct from old.role then rn_ar(old.role::text) || ' ← ' || rn_ar(new.role::text)
                    else 'تغيير الاسم من ' || coalesce(old.display_name, '—') end);
  end if;
  return null;
end $$;
drop trigger if exists audit_members on members;
create trigger audit_members after insert or update or delete on members for each row execute function audit_members();

-- ---------- مشغّلات جداول المنشأة ----------
-- الترتيب بالاسم: a0_sub (الاشتراك) ← a1_pw (الكلمة المؤقتة) ← a_prep (تجهيز السجل) ← z_audit (السجل)
do $$
declare t text;
begin
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    execute format('drop trigger if exists a_prep on %I', t);
    execute format('drop trigger if exists z_audit on %I', t);
    execute format('create trigger a_prep before insert or update on %I for each row execute function row_prep()', t);
    execute format('create trigger z_audit after insert or update on %I for each row execute function audit_op()', t);
  end loop;
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders', 'parties', 'org_settings', 'drafts'] loop
    execute format('drop trigger if exists a0_sub on %I', t);
    execute format('drop trigger if exists a1_pw on %I', t);
    execute format('create trigger a0_sub before insert or update or delete on %I for each row execute function enforce_sub()', t);
    execute format('create trigger a1_pw before insert or update or delete on %I for each row execute function enforce_pw()', t);
  end loop;
end $$;

-- ---------- دوال يستدعيها التطبيق ----------
-- إنشاء منشأة: بكود اشتراك صالح غير مستخدم، أو بدون كود لمدير المنصة (اشتراك دائم)
create or replace function create_org(nm text, who text default null, code text default null) returns uuid
language plpgsql security definer set search_path = public as $$
declare o uuid; c sub_codes; e timestamptz; k text;
begin
  if auth.uid() is null then raise exception 'سجّل الدخول أولاً'; end if;
  perform pw_block();
  if exists (select 1 from members where user_id = auth.uid() and role = 'owner') then
    raise exception 'لديك منشأة بالفعل';
  end if;
  if nm is null or btrim(nm) = '' or length(nm) > 120 then raise exception 'اكتب اسم المنشأة'; end if;
  if code_norm(code) = '' then
    if not is_platform_admin() then raise exception 'أدخل كود الاشتراك' using errcode = 'MKCOD'; end if;
    k := 'lifetime'; e := null;
  else
    select * into c from sub_codes where hash = code_hash(code) for update;
    if not found or c.used_at is not null or c.revoked_at is not null then
      raise exception 'كود الاشتراك غير صالح أو مستخدم من قبل' using errcode = 'MKCOD';
    end if;
    k := c.kind; e := now() + sub_iv(c.kind);
  end if;
  insert into orgs(name) values (btrim(nm)) returning id into o;
  insert into members(org_id, user_id, role, display_name) values (o, auth.uid(), 'owner', nullif(btrim(coalesce(who, '')), ''));
  insert into org_subs(org_id, kind, starts, ends, updated_by) values (o, k, now(), e, auth.uid());
  insert into org_settings(org_id) values (o);
  if c.id is not null then
    update sub_codes set used_by = auth.uid(), used_org = o, used_at = now() where id = c.id;
  end if;
  perform sub_note(o, 'create', k, null, e, c.id, null);
  return o;
end $$;

-- تجديد اشتراك منشأتي بكود (المالك فقط). الكود التجريبي للتسجيل الجديد فقط.
create or replace function redeem_code(o uuid, code text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare c sub_codes; s org_subs; e timestamptz;
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  perform pw_block();
  if code_norm(code) = '' then raise exception 'أدخل كود الاشتراك' using errcode = 'MKCOD'; end if;
  select * into s from org_subs where org_id = o for update;
  if found and s.kind = 'lifetime' then raise exception 'اشتراك منشأتك دائم ولا يحتاج كوداً' using errcode = 'MKCOD'; end if;
  select * into c from sub_codes where hash = code_hash(code) for update;
  if not found or c.used_at is not null or c.revoked_at is not null then
    raise exception 'كود الاشتراك غير صالح أو مستخدم من قبل' using errcode = 'MKCOD';
  end if;
  if c.kind = 'trial' then raise exception 'الكود التجريبي لتسجيل منشأة جديدة فقط' using errcode = 'MKCOD'; end if;
  e := greatest(coalesce(s.ends, now()), now()) + sub_iv(c.kind);
  insert into org_subs(org_id, kind, starts, ends, updated_by, updated_at) values (o, c.kind, now(), e, auth.uid(), now())
  on conflict (org_id) do update set kind = excluded.kind, ends = excluded.ends, updated_by = excluded.updated_by, updated_at = now();
  update sub_codes set used_by = auth.uid(), used_org = o, used_at = now() where id = c.id;
  perform sub_note(o, 'redeem', c.kind, s.ends, e, c.id, null);
  return my_sub(o);
end $$;

-- منشآتي (لشاشة «أي منشأة تفتح؟»)
create or replace function my_orgs() returns table(org_id uuid, name text, role app_role, display_name text, founder boolean)
language sql stable security definer set search_path = public as
$$ select m.org_id, o.name, m.role, m.display_name, m.founder
     from members m join orgs o on o.id = m.org_id
    where m.user_id = auth.uid() order by m.created_at, o.name $$;

-- دعواتي المعلّقة
create or replace function my_invites() returns table(id bigint, org_name text, role app_role, display_name text, inviter text, created_at timestamptz)
language sql stable security definer set search_path = public as
$$ select i.id, o.name, i.role, i.display_name, coalesce(im.display_name, ''), i.created_at
     from invites i join orgs o on o.id = i.org_id
     left join members im on im.org_id = i.org_id and im.user_id = i.invited_by
    where i.user_id = auth.uid() and i.status = 'pending' order by i.id $$;

-- قبول أو رفض دعوة (من المدعو نفسه فقط)
create or replace function answer_invite(i bigint, ok boolean) returns void
language plpgsql security definer set search_path = public as $$
declare v invites; e text;
begin
  if auth.uid() is null then raise exception 'سجّل الدخول أولاً' using errcode = '42501'; end if;
  select * into v from invites where id = i for update;
  if not found or v.user_id <> auth.uid() or v.status <> 'pending' then
    raise exception 'الدعوة غير موجودة أو انتهت' using errcode = '42501';   -- نفس الرسالة دائماً
  end if;
  perform pw_block();
  select email into e from auth.users where id = auth.uid();
  if ok then
    insert into members(org_id, user_id, role, display_name) values (v.org_id, v.user_id, v.role, v.display_name)
    on conflict (org_id, user_id) do nothing;
    update invites set status = 'accepted', decided_at = now() where id = i;
    insert into audit_log(org_id, tbl, ref, action, note)
    values (v.org_id, 'members', v.user_id::text, 'inv_accept', coalesce(v.display_name, '—') || ' · ' || coalesce(e, '') || ' · ' || rn_ar(v.role::text));
  else
    update invites set status = 'rejected', decided_at = now() where id = i;
    insert into audit_log(org_id, tbl, ref, action, note)
    values (v.org_id, 'members', v.user_id::text, 'inv_reject', coalesce(v.display_name, '—') || ' · ' || coalesce(e, ''));
  end if;
end $$;

-- الدعوات المعلّقة في منشأتي (للمالك)
create or replace function list_invites(o uuid) returns table(id bigint, user_id uuid, email text, role app_role, display_name text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  return query select i.id, i.user_id, u.email::text, i.role, i.display_name, i.created_at
    from invites i join auth.users u on u.id = i.user_id
   where i.org_id = o and i.status = 'pending' order by i.id;
end $$;

create or replace function cancel_invite(o uuid, i bigint) returns void
language plpgsql security definer set search_path = public as $$
declare v invites; e text;
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  perform pw_block();
  update invites set status = 'cancelled', decided_at = now() where id = i and org_id = o and status = 'pending' returning * into v;
  if not found then raise exception 'الدعوة غير موجودة أو انتهت'; end if;
  select email into e from auth.users where id = v.user_id;
  insert into audit_log(org_id, tbl, ref, action, note)
  values (o, 'members', v.user_id::text, 'inv_cancel', coalesce(v.display_name, '—') || ' · ' || coalesce(e, ''));
end $$;

-- تغيير دور عضو (حماية المؤسس في المشغّل)
create or replace function set_member_role(o uuid, u uuid, r app_role) returns void
language plpgsql security definer set search_path = public as $$
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  perform pw_block();
  update members set role = r where org_id = o and user_id = u;
  if not found then raise exception 'ليس عضواً في المنشأة'; end if;
end $$;

create or replace function remove_member(o uuid, u uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  perform pw_block();
  delete from members where org_id = o and user_id = u;   -- حماية المؤسس في المشغّل
end $$;

create or replace function list_members(o uuid)
returns table(user_id uuid, email text, role app_role, display_name text, founder boolean)
language plpgsql stable security definer set search_path = public as $$
begin
  if my_role(o) is distinct from 'owner' then raise exception 'للمالك فقط' using errcode = '42501'; end if;
  return query
    select m.user_id, u.email::text, m.role, m.display_name, m.founder
    from members m join auth.users u on u.id = m.user_id
    where m.org_id = o order by m.created_at;
end $$;

-- أسماء أعضاء المنشأة لعرض «من فعل ماذا» (للمالك والمحاسب، بدون الإيميلات)
create or replace function audit_people(o uuid)
returns table(user_id uuid, display_name text, role app_role)
language plpgsql stable security definer set search_path = public as $$
begin
  if coalesce(my_role(o)::text, '') not in ('owner', 'accountant') then raise exception 'غير مسموح' using errcode = '42501'; end if;
  return query select m.user_id, m.display_name, m.role from members m where m.org_id = o order by m.created_at;
end $$;

create or replace function my_pw_temp() returns boolean
language sql stable security definer set search_path = public as
$$ select auth.uid() is not null and exists (select 1 from pw_temp where user_id = auth.uid()) $$;

-- بعد أن يغيّر المستخدم كلمة مروره (من Supabase Auth): يُزال القيد إذا تغيّرت فعلاً
create or replace function pw_changed() returns void
language plpgsql security definer set search_path = public as $$
declare p pw_temp; h text;
begin
  if auth.uid() is null then raise exception 'سجّل الدخول أولاً' using errcode = '42501'; end if;
  select * into p from pw_temp where user_id = auth.uid() for update;
  if not found then return; end if;
  select encrypted_password into h from auth.users where id = auth.uid();
  if h is not distinct from p.pw_hash then raise exception 'لم تتغير كلمة المرور بعد' using errcode = 'MKPWD'; end if;
  delete from pw_temp where user_id = auth.uid();
  insert into audit_log(org_id, tbl, ref, action, note)
  select m.org_id, 'members', auth.uid()::text, 'pwchange', 'غيّر كلمة المرور المؤقتة' from members m where m.user_id = auth.uid();
end $$;

-- ---------- لوحة المنصة (لمدير المنصة فقط) ----------
create or replace function plt_make_codes(kind text, n int default 1, note text default null) returns jsonb
language plpgsql security definer set search_path = public as $$
declare out jsonb := '[]'::jsonb; c text; i int := 0; tries int := 0;
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  if kind not in ('trial', 'm3', 'm6', 'y1') then raise exception 'نوع غير معروف'; end if;
  if n is null or n < 1 or n > 50 then raise exception 'العدد من 1 إلى 50'; end if;
  while i < n loop
    tries := tries + 1; if tries > n * 10 then raise exception 'تعذر توليد الأكواد'; end if;
    c := new_code_text();
    begin
      insert into sub_codes(hash, hint, kind, note, created_by) values (code_hash(c), right(code_norm(c), 4), kind, left(nullif(btrim(note), ''), 120), auth.uid());
      out := out || to_jsonb(c); i := i + 1;
    exception when unique_violation then null;
    end;
  end loop;
  return out;
end $$;

create or replace function plt_codes() returns table(id bigint, hint text, kind text, note text, created_at timestamptz,
  used_at timestamptz, org_name text, revoked_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  return query select c.id, c.hint, c.kind, c.note, c.created_at, c.used_at, o.name, c.revoked_at
    from sub_codes c left join orgs o on o.id = c.used_org order by c.id desc limit 300;
end $$;

create or replace function plt_revoke_code(cid bigint) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  update sub_codes set revoked_at = now() where id = cid and used_at is null and revoked_at is null;
  if not found then raise exception 'الكود مستخدم أو ملغى من قبل'; end if;
end $$;

create or replace function plt_orgs() returns table(org_id uuid, name text, created_at timestamptz, owners text,
  members int, kind text, ends timestamptz, active boolean)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  return query select o.id, o.name, o.created_at,
    (select string_agg(u.email::text, '، ' order by m.created_at) from members m join auth.users u on u.id = m.user_id where m.org_id = o.id and m.role = 'owner'),
    (select count(*)::int from members m where m.org_id = o.id),
    s.kind, s.ends, coalesce(s.ends is null or s.ends > now(), false)
    from orgs o left join org_subs s on s.org_id = o.id order by o.created_at desc;
end $$;

-- act: lifetime (دائم) · extend (تمديد بعدد أيام) · until (حتى تاريخ) · stop (إيقاف الآن)
create or replace function plt_set_sub(o uuid, act text, days int default null, until date default null) returns void
language plpgsql security definer set search_path = public as $$
declare s org_subs; e timestamptz; k text;
begin
  if not is_platform_admin() then raise exception 'لمدير المنصة فقط' using errcode = '42501'; end if;
  if not exists (select 1 from orgs where id = o) then raise exception 'منشأة غير موجودة'; end if;
  select * into s from org_subs where org_id = o for update;
  if act = 'lifetime' then k := 'lifetime'; e := null;
  elsif act = 'extend' then
    if days is null or days < 1 or days > 3660 then raise exception 'عدد أيام غير صالح'; end if;
    k := 'custom'; e := greatest(coalesce(s.ends, now()), now()) + make_interval(days => days);
  elsif act = 'until' then
    if until is null then raise exception 'اختر التاريخ'; end if;
    k := 'custom'; e := (until::timestamp + interval '1 day') at time zone 'Asia/Riyadh';
  elsif act = 'stop' then k := 'custom'; e := now();
  else raise exception 'إجراء غير معروف';
  end if;
  insert into org_subs(org_id, kind, starts, ends, updated_by, updated_at) values (o, k, now(), e, auth.uid(), now())
  on conflict (org_id) do update set kind = excluded.kind, ends = excluded.ends, updated_by = excluded.updated_by, updated_at = now();
  perform sub_note(o, 'platform:' || act, k, s.ends, e, null, null);
end $$;

-- تعيين مدير منصة: من SQL Editor فقط (لا execute لأي مستخدم، ويرفض أي جلسة مستخدم)
create or replace function platform_grant(em text) returns text
language plpgsql security definer set search_path = public as $$
declare u uuid;
begin
  if auth.uid() is not null then raise exception 'من SQL Editor فقط' using errcode = '42501'; end if;
  select id into u from auth.users where lower(email) = lower(btrim(em));
  if u is null then raise exception 'لا يوجد حساب بهذا الإيميل، سجّل في التطبيق أولاً'; end if;
  insert into platform_admins(user_id) values (u) on conflict do nothing;
  return 'تم: ' || em || ' مدير المنصة';
end $$;

create or replace function platform_revoke(em text) returns text
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is not null then raise exception 'من SQL Editor فقط' using errcode = '42501'; end if;
  delete from platform_admins where user_id in (select id from auth.users where lower(email) = lower(btrim(em)));
  return 'تم';
end $$;

-- ---------- دوال الخادم (دالة mk-admin بمفتاح الخدمة فقط — لا execute لأي مستخدم) ----------
-- إضافة: 'create' (حساب جديد ينشئه الخادم) · 'ok' (أُرسلت دعوة) · 'member' (عضو بالفعل)
create or replace function staff_add(caller uuid, o uuid, em text, r app_role, who text) returns text
language plpgsql security definer set search_path = public as $$
declare u uuid; e text := lower(btrim(coalesce(em, '')));
begin
  perform staff_as(caller);
  perform staff_owner(o);
  if e !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$' then raise exception 'الإيميل غير صحيح'; end if;
  if nullif(btrim(coalesce(who, '')), '') is null then raise exception 'اكتب الاسم'; end if;
  select id into u from auth.users where lower(email) = e;
  if u is not null and exists (select 1 from members where org_id = o and user_id = u) then return 'member'; end if;
  perform member_cap_check(o, u);
  perform staff_quota(o);
  if u is null then return 'create'; end if;
  perform invite_upsert(o, u, r, who);
  return 'ok';
end $$;

-- بعد إنشاء الحساب الجديد في Supabase Auth: كلمة مرور مؤقتة + دعوة
create or replace function staff_created(caller uuid, o uuid, u uuid, r app_role, who text) returns text
language plpgsql security definer set search_path = public as $$
begin
  perform staff_as(caller);
  perform staff_owner(o);
  if not exists (select 1 from auth.users where id = u) then raise exception 'الحساب غير موجود'; end if;
  if exists (select 1 from members where user_id = u) or exists (select 1 from invites where user_id = u) then
    raise exception 'الحساب ليس جديداً' using errcode = '42501';
  end if;
  insert into pw_temp(user_id, org_id, set_by, pw_hash)
    select u, o, caller, encrypted_password from auth.users where id = u
  on conflict (user_id) do update set org_id = excluded.org_id, set_by = excluded.set_by, set_at = now(), pw_hash = excluded.pw_hash;
  perform invite_upsert(o, u, r, who);
  return 'ok';
end $$;

create or replace function staff_reset_check(caller uuid, o uuid, u uuid) returns text
language plpgsql security definer set search_path = public as $$
begin
  perform staff_as(caller);
  perform staff_owner(o);
  return staff_reset_ok(o, u);
end $$;

-- بعد تعيين كلمة المرور المؤقتة في Supabase Auth
create or replace function staff_reset_done(caller uuid, o uuid, u uuid) returns text
language plpgsql security definer set search_path = public as $$
declare nm text; e text;
begin
  perform staff_as(caller);
  perform staff_owner(o);
  if staff_reset_ok(o, u) = 'skip' then raise exception 'لا يمكن تعيين كلمة مرور لهذا الحساب' using errcode = '42501'; end if;
  insert into pw_temp(user_id, org_id, set_by, pw_hash)
    select u, o, caller, encrypted_password from auth.users where id = u
  on conflict (user_id) do update set org_id = excluded.org_id, set_by = excluded.set_by, set_at = now(), pw_hash = excluded.pw_hash;
  select coalesce(m.display_name, i.display_name), au.email into nm, e
    from auth.users au left join members m on m.org_id = o and m.user_id = au.id
    left join invites i on i.org_id = o and i.user_id = au.id and i.status = 'pending'
   where au.id = u;
  insert into audit_log(org_id, tbl, ref, action, note)
  values (o, 'members', u::text, 'pwreset', coalesce(nm, '—') || ' · ' || coalesce(e, ''));
  return 'ok';
end $$;

-- ---------- الصلاحيات على مستوى الصفوف (RLS) ----------
alter table orgs            enable row level security;
alter table members         enable row level security;
alter table org_settings    enable row level security;
alter table parties         enable row level security;
alter table counters        enable row level security;
alter table drafts          enable row level security;
alter table audit_log       enable row level security;
alter table temp_nos        enable row level security;
alter table stock           enable row level security;
alter table vouchers        enable row level security;
alter table opening_bals    enable row level security;
alter table orders          enable row level security;
alter table platform_admins enable row level security;
alter table platform_meta   enable row level security;
alter table org_subs        enable row level security;
alter table sub_codes       enable row level security;
alter table sub_log         enable row level security;
alter table invites         enable row level security;
alter table pw_temp         enable row level security;

-- إعادة إنشاء كل السياسات من الصفر (آمن لإعادة التشغيل)
do $$
declare p record;
begin
  for p in select policyname, tablename from pg_policies where schemaname = 'public'
    and tablename in ('orgs','members','org_settings','parties','counters','drafts','audit_log','temp_nos',
                      'stock','vouchers','opening_bals','orders','platform_admins','platform_meta','org_subs','sub_codes','sub_log','invites','pw_temp')
  loop execute format('drop policy if exists %I on %I', p.policyname, p.tablename); end loop;
end $$;

create policy orgs_sel     on orgs         for select to authenticated using (my_role(id) is not null);
create policy members_sel  on members      for select to authenticated using (my_role(org_id) is not null);
create policy counters_sel on counters     for select to authenticated using (my_role(org_id) is not null);
create policy temp_nos_sel on temp_nos     for select to authenticated using (my_role(org_id) is not null);

-- سجل التدقيق: يقرؤه المالك والمحاسب فقط. العضو يضيف سطراً يدوياً من نوع «other» أو «export» فقط
create policy audit_sel on audit_log for select to authenticated using (my_role(org_id) in ('owner', 'accountant'));
create policy audit_ins on audit_log for insert to authenticated
  with check (my_role(org_id) is not null and action in ('other', 'export'));

create policy settings_sel on org_settings for select to authenticated using (my_role(org_id) is not null);
create policy settings_upd on org_settings for update to authenticated
  using (my_role(org_id) = 'owner') with check (my_role(org_id) = 'owner');

create policy parties_sel on parties for select to authenticated using (my_role(org_id) is not null);
create policy parties_ins on parties for insert to authenticated with check (my_role(org_id) in ('owner', 'dallal'));
create policy parties_upd on parties for update to authenticated
  using (my_role(org_id) = 'owner') with check (my_role(org_id) = 'owner');
create policy parties_del on parties for delete to authenticated using (my_role(org_id) = 'owner');

create policy drafts_all on drafts for all to authenticated
  using (user_id = auth.uid() and my_role(org_id) in ('owner', 'dallal'))
  with check (user_id = auth.uid() and my_role(org_id) in ('owner', 'dallal'));

-- فواتير الاستلام: الجميع يقرأ، المالك والموظف يضيفان،
-- المالك يعدّل أي شيء، والموظف فاتورته هو وفي نفس اليوم فقط (بتوقيت الرياض)
create policy stock_sel on stock for select to authenticated using (my_role(org_id) is not null);
create policy stock_ins on stock for insert to authenticated with check (my_role(org_id) in ('owner', 'dallal'));
create policy stock_upd on stock for update to authenticated
  using (my_role(org_id) = 'owner'
         or (my_role(org_id) = 'dallal' and created_by = auth.uid()
             and (created_at at time zone 'Asia/Riyadh')::date = riyadh_today()))
  with check (my_role(org_id) = 'owner'
         or (my_role(org_id) = 'dallal' and created_by = auth.uid()
             and (created_at at time zone 'Asia/Riyadh')::date = riyadh_today()));

-- سندات الدفع للمورد والأرصدة الافتتاحية: المالك يكتب، والمالك والمحاسب يقرآن. الموظف لا يقرأ أصلاً.
create policy vouchers_sel on vouchers for select to authenticated using (my_role(org_id) in ('owner', 'accountant'));
create policy vouchers_ins on vouchers for insert to authenticated with check (my_role(org_id) = 'owner');
create policy vouchers_upd on vouchers for update to authenticated
  using (my_role(org_id) = 'owner') with check (my_role(org_id) = 'owner');
create policy opening_bals_sel on opening_bals for select to authenticated using (my_role(org_id) in ('owner', 'accountant'));
create policy opening_bals_ins on opening_bals for insert to authenticated with check (my_role(org_id) = 'owner');
create policy opening_bals_upd on opening_bals for update to authenticated
  using (my_role(org_id) = 'owner') with check (my_role(org_id) = 'owner');

-- الطلبات: قائمة تجهيز لا سجل محاسبي. الجميع يقرأ، والمالك والموظف يضيفان ويعدّلان أي طلب (كما في التاجر الحر)
create policy orders_sel on orders for select to authenticated using (my_role(org_id) is not null);
create policy orders_ins on orders for insert to authenticated with check (my_role(org_id) in ('owner', 'dallal'));
create policy orders_upd on orders for update to authenticated
  using (my_role(org_id) in ('owner', 'dallal')) with check (my_role(org_id) in ('owner', 'dallal'));
-- لا سياسة حذف لأي جدول عمليات: الإلغاء بوسم x فقط
-- platform_*, org_subs, sub_codes, sub_log, invites, pw_temp: لا سياسات = لا قراءة ولا كتابة مباشرة (عبر الدوال فقط)

-- ---------- الامتيازات ----------
-- Supabase يعطي anon و authenticated كل الصلاحيات تلقائياً على كل جدول ودالة جديدة في public:
-- نسحبها كلها صراحةً ثم نعطي authenticated فقط ما يلزم.
revoke all on all tables in schema public from public, anon, authenticated;
revoke all on all sequences in schema public from public, anon, authenticated;
grant select on orgs, members, counters, temp_nos, audit_log, org_settings, parties, drafts,
  stock, vouchers, opening_bals, orders to authenticated;
grant insert on audit_log to authenticated;
grant insert, update, delete on drafts to authenticated;
grant insert, update, delete on parties to authenticated;
grant update on org_settings to authenticated;
grant insert, update on stock, vouchers, opening_bals, orders to authenticated;

revoke execute on all functions in schema public from public, anon, authenticated;
revoke execute on all functions in schema public from service_role;
-- ما يستدعيه التطبيق مباشرة (كلها تفحص الدور أو المستخدم بنفسها)،
-- و my_role و riyadh_today لأنهما داخل سياسات RLS، و jn لأنها داخل فهارس جداول العمليات
grant execute on function my_role(uuid), riyadh_today(), jn(text),
  reserve_nos(uuid, text, int, bigint), fix_temp_nos(uuid, text, bigint[], bigint),
  is_platform_admin(), my_sub(uuid), create_org(text, text, text), redeem_code(uuid, text),
  my_orgs(), my_invites(), answer_invite(bigint, boolean), list_invites(uuid), cancel_invite(uuid, bigint),
  set_member_role(uuid, uuid, app_role), remove_member(uuid, uuid), list_members(uuid), audit_people(uuid),
  my_pw_temp(), pw_changed(),
  plt_make_codes(text, int, text), plt_codes(), plt_revoke_code(bigint), plt_orgs(), plt_set_sub(uuid, text, int, date)
  to authenticated;
-- ما تستدعيه دالة الخادم mk-admin بمفتاح الخدمة فقط
grant execute on function staff_add(uuid, uuid, text, app_role, text), staff_created(uuid, uuid, uuid, app_role, text),
  staff_reset_check(uuid, uuid, uuid), staff_reset_done(uuid, uuid, uuid)
  to service_role;

-- ---------- التحديث الفوري (Realtime) إن كان مفعّلاً في المشروع ----------
do $$
declare t text;
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders', 'parties', 'org_settings'] loop
      if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = t) then
        execute format('alter publication supabase_realtime add table %I', t);
      end if;
    end loop;
  end if;
end $$;
