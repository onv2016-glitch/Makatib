-- =====================================================================
-- حسبة الموردين — تحديث v32: سد ثغرات من الاختبار الشامل (لا يمسح ولا يغيّر أي بيانات موجودة)
-- يُشغَّل بعد supabase_patch_v31.sql. آمن لإعادة التشغيل. لا يُشغَّل في Supabase قبل مراجعة المالك.
-- التطبيق (الإصدار 37) يعمل قبل هذا الملف وبعده.
--
-- ماذا يغيّر ولماذا:
--   1) مشغّل جديد a_row (op_guard) على stock/vouchers/opening_bals/orders:
--      * الموظف كان يستطيع (بطلب مباشر للخادم) إضافة سطر بالسالب على فاتورة المالك، فينقص رصيد المورد:
--        الآن لا عدد ولا سعر سالب من الموظف، ولا يضيف سطراً إلى فاتورة فيها أسطر لغيره أو من يوم سابق.
--      * رقم فاتورة ضخم (999999999999999) كان يخرّب الترقيم للأبد: الموظف لا يكتب إلا رقماً أصدره الخادم،
--        وللجميع حد أعلى 99,999,999.
--      * السجل الملغى يبقى ملغى: جهاز كان بدون اتصال لا يرجّع فاتورة ألغاها غيره.
--   2) max_used_no و reserve_nos (تعريف كامل من v29/v31): تُهمل الأرقام فوق الحد، ولا يُقبل من الموظف رقم بداية (fl).
--   3) apply_temp_no (تعريف كامل من v29): عند ترقيم فاتورة لا تُحسب مرتين في عدّاد التجربة.
--   4) my_trial (تعريف كامل من v30): الموظف لا يرى عدد سندات الدفع.
--   5) staff_reset_ok (تعريف كامل من v29): لا إعادة كلمة مرور لمن عنده دعوة معلّقة من منشأة أخرى، ورسالة واحدة لا تكشف السبب.
--   6) مشغّل inv_clean على members: مالك أُزيل أو نزل دوره تُلغى دعواته المعلّقة.
--   7) audit_stamp (تعريف كامل من v29): يقصّ النص الطويل. وحد 400 كيلوبايت لبيانات المنشأة (الشعار أصغر منه بكثير).
--
-- التراجع (بلا حذف بيانات):
--   drop trigger if exists a_row on stock; (ومثله vouchers وopening_bals وorders)؛ drop trigger if exists inv_clean on members;
--   alter table org_settings drop constraint if exists org_settings_size;
--   ولإرجاع الدوال القديمة أعد تعريفها من v29 (max_used_no, apply_temp_no, staff_reset_ok, audit_stamp) وv30 (my_trial) وv31 (reserve_nos).
-- =====================================================================

do $$
begin
  if to_regclass('public.wiped_rows') is null then raise exception 'شغّل supabase_patch_v31.sql أولاً'; end if;
end $$;

-- أكبر رقم مقبول لفاتورة أو سند
create or replace function max_doc_no() returns bigint language sql immutable as $$ select 99999999::bigint $$;

-- (v29 كاملاً + إهمال الأرقام فوق الحد)
create or replace function max_used_no(o uuid, k text) returns bigint
language plpgsql stable security definer set search_path = public as $$
declare v bigint;
begin
  -- دالة داخلية (لا execute لأي مستخدم)، والفحص هنا طبقة حماية ثانية
  if coalesce(my_role(o)::text, '') not in ('owner', 'dallal') then raise exception 'غير مسموح' using errcode = '42501'; end if;
  if k = 'p' then select max(jn(rec ->> 'pi')) into v from stock where org_id = o and jn(rec ->> 'pi') <= max_doc_no();
  elsif k = 's' then select max(jn(rec ->> 'no')) into v from vouchers where org_id = o and jn(rec ->> 'no') <= max_doc_no();
  end if;
  return coalesce(v, 0);
end $$;

-- (v31 كاملاً + لا يُقبل fl من الموظف، وحد أعلى لـ fl)
create or replace function reserve_nos(o uuid, k text, n int default 10, fl bigint default 0) returns bigint
language plpgsql security definer set search_path = public as $$
declare cur bigint; base bigint; v bigint;
begin
  perform no_can(o, k);
  if n is null or n < 1 or n > 200 then raise exception 'عدد غير صالح'; end if;
  if fl is null or fl < 0 or fl > max_doc_no() then fl := 0; end if;
  if my_role(o) is distinct from 'owner' then fl := 0; end if;                     -- v32
  if exists (select 1 from org_wipe w where w.org_id = o) then fl := 0; end if;   -- v31: الجهاز يتذكر رقماً أقدم من التنظيف
  insert into counters(org_id, key, val) values (o, k, 0) on conflict (org_id, key) do nothing;
  select val into cur from counters where org_id = o and key = k for update;
  base := greatest(cur, max_used_no(o, k), fl);
  v := base + n;
  update counters set val = v where org_id = o and key = k;
  return v;
end $$;

-- (v29 كاملاً + نقل مفتاح التجربة من الرقم المؤقت إلى النهائي قبل التعديل)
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
    update trial_docs d set doc = 'p:' || vs where d.org_id = o and d.k = 'buy' and d.doc = 'p:' || ts
      and not exists (select 1 from trial_docs e where e.org_id = o and e.k = 'buy' and e.doc = 'p:' || vs);
    update stock set rec = jsonb_set(rec, '{pi}', to_jsonb(v)) where org_id = o and rec ->> 'pi' = ts;
    -- سند «دفع عند الفاتورة» المرتبط بها (يكتبه المالك فقط)
    update vouchers set rec = jsonb_set(rec, '{pi}', to_jsonb(v))
        || case when position(tt in coalesce(rec ->> 'note', '')) > 0 then jsonb_build_object('note', replace(rec ->> 'note', tt, vs)) else '{}'::jsonb end
      where org_id = o and rec ->> 'pi' = ts;
  elsif k = 's' then
    update vouchers set rec = jsonb_set(rec, '{no}', to_jsonb(v)) where org_id = o and rec ->> 'no' = ts;
  end if;
end $$;

-- ---------- حارس السجلات (a_row: بعد a_prep وقبل b_trial أبجدياً) ----------
create or replace function op_guard() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  me uuid := auth.uid(); r text; tn text := tg_table_name;
  fld text := case tg_table_name when 'stock' then 'pi' when 'vouchers' then 'no' end;
  nw text; n numeric; m bigint; f text; chg boolean := true;
begin
  r := my_role(new.org_id)::text;
  if r is null then return new; end if;              -- SQL Editor، أو غير عضو (ترفضه RLS)
  if tg_op = 'UPDATE' then
    -- الملغى يبقى ملغى (بصمت: الجهاز القديم يستلم الإلغاء في المزامنة التالية)
    if old.x and not new.x then
      new.rec := jsonb_set(new.rec, '{x}', coalesce(old.rec -> 'x', '1'::jsonb)); new.x := true;
    end if;
    chg := fld is not null and (new.rec ->> fld) is distinct from (old.rec ->> fld);
  end if;
  if r = 'dallal' and tn = 'stock' then
    foreach f in array array['q', 'b'] loop
      if new.rec ? f and jsonb_typeof(new.rec -> f) <> 'null' then
        if jsonb_typeof(new.rec -> f) <> 'number' or (new.rec ->> f)::numeric < 0 then
          raise exception 'العدد أو السعر غير مقبول' using errcode = '42501';
        end if;
      end if;
    end loop;
  end if;
  if fld is null or not chg then return new; end if;
  -- الرفع upsert: مشغّل الإضافة يعمل حتى لو كان السجل موجوداً، والفحص عندها في مشغّل التعديل
  if tg_op = 'INSERT' and (case tn when 'stock' then exists (select 1 from stock s where s.org_id = new.org_id and s.app_id = new.app_id)
                                   else exists (select 1 from vouchers s where s.org_id = new.org_id and s.app_id = new.app_id) end) then
    return new;
  end if;
  nw := new.rec ->> fld;
  if coalesce(nw, '') = '' then return new; end if;
  if nw !~ '^-?[0-9]{1,18}$' then raise exception 'رقم المستند غير صالح' using errcode = '22023'; end if;
  n := nw::numeric;
  if n > max_doc_no() then raise exception 'رقم المستند أكبر من المسموح' using errcode = '22023'; end if;
  -- ترقيم الخادم نفسه (fix_temp_nos): من الرقم المؤقت إلى الرقم الذي أصدره له
  if tg_op = 'UPDATE' and exists (select 1 from temp_nos z where z.org_id = new.org_id and z.k = (case tn when 'stock' then 'p' else 's' end)
       and z.tmp::text = old.rec ->> fld and z.val::text = nw) then
    return new;
  end if;
  if r = 'dallal' and tn = 'stock' then
    if n > 0 and n > greatest(coalesce((select val from counters c where c.org_id = new.org_id and c.key = 'p'), 0), max_used_no(new.org_id, 'p')) then
      raise exception 'رقم الفاتورة لم يصدره الخادم' using errcode = '42501';
    end if;
    -- رقم مؤقت سبق ترقيمه: الفحص على الفاتورة بعد الترقيم أيضاً
    select val into m from temp_nos z where z.org_id = new.org_id and z.k = 'p' and z.tmp = n;
    if exists (select 1 from stock s where s.org_id = new.org_id and s.app_id <> new.app_id
                 and (s.rec ->> 'pi' in (nw, m::text) or jn(s.rec ->> 'pi') in (n, m))
                 and (s.created_by <> me
                      or ((s.created_at at time zone 'Asia/Riyadh')::date <> riyadh_today() and s.created_at < now() - interval '10 minutes'))) then
      raise exception 'هذه الفاتورة لا تخصك أو من يوم سابق' using errcode = '42501';
    end if;
  end if;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    execute format('drop trigger if exists a_row on %I', t);
    execute format('create trigger a_row before insert or update on %I for each row execute function op_guard()', t);
  end loop;
end $$;

-- (v30 كاملاً + عدد السندات للمالك والمحاسب فقط)
create or replace function my_trial(o uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  if my_role(o) is null then raise exception 'غير مسموح' using errcode = '42501'; end if;
  return jsonb_build_object('on', trial_on(o), 'lim', trial_limit(),
    'buy', coalesce((select n from trial_cnt where org_id = o and k = 'buy'), 0),
    'vs',  case when my_role(o) = 'dallal' then 0 else coalesce((select n from trial_cnt where org_id = o and k = 'vs'), 0) end);
end $$;

-- (v29 كاملاً + دعوة معلّقة من منشأة أخرى، ورسالة واحدة)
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
  if exists (select 1 from members where user_id = u and org_id <> o)
     or exists (select 1 from invites where user_id = u and org_id <> o and status = 'pending') then
    raise exception 'هذا المستخدم يغيّر كلمة مروره بنفسه من «نسيت كلمة المرور؟»' using errcode = '42501';
  end if;
  return k;
end $$;

-- مالك أُزيل أو نزل دوره: دعواته المعلّقة تُلغى
create or replace function inv_clean() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if old.role = 'owner' and (tg_op = 'DELETE' or new.role <> 'owner') then
    update invites set status = 'cancelled', decided_at = now()
     where org_id = old.org_id and invited_by = old.user_id and status = 'pending';
  end if;
  return null;
end $$;
drop trigger if exists inv_clean on members;
create trigger inv_clean after update or delete on members for each row execute function inv_clean();

-- (v29 كاملاً + قصّ النص الطويل: لا يُرفض حتى لا يتعطل رفع الجهاز)
create or replace function audit_stamp() returns trigger language plpgsql as $$
begin
  new.user_id := auth.uid(); new.at := now();
  new.note := left(new.note, 2000); new.ref := left(new.ref, 200); new.tbl := left(new.tbl, 64);
  return new;
end $$;

-- not valid: لا يفحص الموجود، ويفحص كل تعديل بعد الآن
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'org_settings_size') then
    alter table org_settings add constraint org_settings_size
      check (jsonb_typeof(data) = 'object' and length(data::text) <= 400000) not valid;
  end if;
end $$;

-- الدوال الداخلية: لا يستدعيها أحد مباشرة. والبقية كما كانت (فيها فحص الدور)
revoke execute on function max_doc_no(), max_used_no(uuid, text), apply_temp_no(uuid, text, bigint, bigint), op_guard(), inv_clean(), audit_stamp(),
  staff_reset_ok(uuid, uuid), reserve_nos(uuid, text, int, bigint), my_trial(uuid) from public, anon, authenticated, service_role;
grant execute on function reserve_nos(uuid, text, int, bigint), my_trial(uuid) to authenticated;

select 'v32 جاهز ✓ (لم تتغيّر أي بيانات)' as "النتيجة";
