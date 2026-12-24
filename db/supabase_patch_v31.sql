-- =====================================================================
-- حسبة الموردين — تحديث v31: حماية «تنظيف بيانات منشأة» (لا يمسح أي بيانات)
-- يُشغَّل بعد supabase_patch_v30.sql، وقبل db/clean_v31.sql. آمن لإعادة التشغيل. لا يُشغَّل في Supabase قبل مراجعة المالك.
--
-- لماذا: كل جهاز يحتفظ بنسخة من البيانات. لو مُسحت السجلات من الخادم فقط:
--   1) أول جهاز يُفتح يرفع نسخته القديمة من جديد (syApply يعتبر ما ليس في الخادم سجلاً لم يُرفع بعد).
--   2) الجهاز يرسل آخر رقم عنده (fl) مع طلب الترقيم، فيكمل الترقيم من الرقم القديم بدل م-1.
--
-- ماذا يغيّر:
--   * جدول wiped_rows: نسخة احتياطية كاملة من كل سجل مُسح، وفي نفس الوقت قائمة منع. بلا أي صلاحية مباشرة، وRLS مفعّل.
--   * جدول org_wipe: متى نُظّفت المنشأة (مرة واحدة لكل منشأة).
--   * مشغّل a2_wiped على stock/vouchers/opening_bals/orders: يرفض إعادة رفع سجل مُسح (رمز MKWIP)،
--     والتطبيق (الإصدار الحالي) عند الرفض يحذف نسخته من الجهاز تلقائياً (syRevert). لا يحتاج إصداراً جديداً.
--   * reserve_nos (تعريف كامل من v29 + سطر واحد): في المنشأة المُنظَّفة يُهمل fl، فالترقيم من الخادم وحده.
--   المنشآت التي لم تُنظَّف لا يتغيّر عليها شيء.
--
-- التراجع (بلا حذف بيانات): drop trigger if exists a2_wiped on stock; (ومثله vouchers وopening_bals وorders)،
--   ولإرجاع reserve_nos القديمة أعد تشغيل تعريفها من supabase_patch_v29.sql. لا تحذف wiped_rows: هو النسخة الاحتياطية.
-- =====================================================================

do $$
begin
  if to_regclass('public.org_trial') is null then raise exception 'شغّل supabase_patch_v30.sql أولاً'; end if;
end $$;

create table if not exists org_wipe (
  org_id uuid primary key references orgs(id) on delete cascade,
  at timestamptz not null default now()
);
create table if not exists wiped_rows (
  org_id uuid not null references orgs(id) on delete cascade,
  tbl text not null,
  app_id text not null,
  rw jsonb not null,                    -- الصف كاملاً كما كان
  at timestamptz not null default now(),
  primary key (org_id, tbl, app_id)
);
alter table org_wipe enable row level security;
alter table wiped_rows enable row level security;
revoke all on org_wipe, wiped_rows from public, anon, authenticated, service_role;

-- الفحص لعضو المنشأة فقط: غير العضو يكمل إلى RLS التي ترفضه، فلا يعرف من الرسالة إن كان السجل موجوداً
create or replace function wiped_guard() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if my_role(new.org_id) is not null
     and exists (select 1 from wiped_rows w where w.org_id = new.org_id and w.tbl = tg_table_name and w.app_id = new.app_id) then
    raise exception 'هذا السجل من البيانات التجريبية التي مُسحت، وأُزيل من هذا الجهاز' using errcode = 'MKWIP';
  end if;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    execute format('drop trigger if exists a2_wiped on %I', t);
    execute format('create trigger a2_wiped before insert on %I for each row execute function wiped_guard()', t);
  end loop;
end $$;

-- (تعريف v29 كاملاً + إهمال fl للمنشأة المُنظَّفة)
create or replace function reserve_nos(o uuid, k text, n int default 10, fl bigint default 0) returns bigint
language plpgsql security definer set search_path = public as $$
declare cur bigint; base bigint; v bigint;
begin
  perform no_can(o, k);
  if n is null or n < 1 or n > 200 then raise exception 'عدد غير صالح'; end if;
  if fl is null or fl < 0 or fl > 999999999999 then fl := 0; end if;
  if exists (select 1 from org_wipe w where w.org_id = o) then fl := 0; end if;   -- v31: الجهاز يتذكر رقماً أقدم من التنظيف
  insert into counters(org_id, key, val) values (o, k, 0) on conflict (org_id, key) do nothing;
  select val into cur from counters where org_id = o and key = k for update;
  base := greatest(cur, max_used_no(o, k), fl);
  v := base + n;
  update counters set val = v where org_id = o and key = k;
  return v;
end $$;

revoke execute on function wiped_guard(), reserve_nos(uuid, text, int, bigint) from public, anon, authenticated, service_role;
grant execute on function reserve_nos(uuid, text, int, bigint) to authenticated;   -- كما في v29 (فيها فحص الدور no_can)

select 'v31 جاهز ✓ (لم تُمسح أي بيانات)' as "النتيجة";
