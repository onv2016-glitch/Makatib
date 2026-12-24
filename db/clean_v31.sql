-- =====================================================================
-- ⚠️ يمسح بيانات. ملف يُشغَّل مرة واحدة: تنظيف بيانات التجربة من منشأة «عين للبرمجيات» فقط
-- بموافقة المالك (2026-12-24). يُشغَّل بعد supabase_patch_v31.sql، وبعد مراجعته.
--
-- يمسح في هذه المنشأة فقط: فواتير الاستلام، وسندات الدفع، والأرصدة الافتتاحية، والطلبات. ويرجّع الترقيم: م-1 وص-001.
-- يبقى: الحساب، والمنشأة، والاشتراك الدائم، والموظفون، وأسماء الموردين والأصناف، وبيانات المؤسسة، وسجل التدقيق.
-- لا يلمس أي منشأة أخرى.
--
-- النسخة الاحتياطية: كل صف يُنسخ كاملاً إلى wiped_rows، ويُتحقق من العدد **قبل** المسح، في نفس العملية.
--   أي خطأ = لا يُمسح شيء. الاسترجاع: db/clean_v31_restore.sql
-- الحماية: المنشأة بالاسم + مالكها مدير المنصة، ويجب أن تكون واحدة بالضبط وإلا يتوقف.
--   وتشغيله مرة ثانية لا يمسح شيئاً (حتى لا تضيع فواتير حقيقية بعد التنظيف).
-- =====================================================================
do $$
declare
  nm constant text := 'عين للبرمجيات';
  o uuid; c int; t text; a bigint; b bigint; tot bigint := 0; det text := '';
begin
  if to_regclass('public.wiped_rows') is null then raise exception 'شغّل supabase_patch_v31.sql أولاً. لم يُمسح شيء.'; end if;
  select count(*), (array_agg(g.id))[1] into c, o from orgs g
   where btrim(g.name) = nm
     and exists (select 1 from members m join platform_admins p on p.user_id = m.user_id where m.org_id = g.id and m.role = 'owner');
  if c <> 1 then raise exception 'وُجدت % منشأة باسم «%» مالكها مدير المنصة، والمطلوب واحدة. لم يُمسح شيء.', c, nm; end if;
  if exists (select 1 from org_wipe where org_id = o) then
    raise notice 'هذه المنشأة نُظّفت من قبل. لم يُمسح شيء.'; return;
  end if;

  -- لا كتابة من أي جهاز أثناء التنظيف
  lock table stock, vouchers, opening_bals, orders, counters in share row exclusive mode;

  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    execute format('insert into wiped_rows(org_id, tbl, app_id, rw) select r.org_id, %L, r.app_id, to_jsonb(r) from %I r where r.org_id = $1', t, t) using o;
    execute format('select count(*) from %I where org_id = $1', t) into a using o;
    select count(*) into b from wiped_rows where org_id = o and tbl = t;
    if a <> b then raise exception 'النسخة الاحتياطية ناقصة في % (% من %). لم يُمسح شيء.', t, b, a; end if;
    execute format('delete from %I where org_id = $1', t) using o;
    get diagnostics b = row_count;
    if a <> b then raise exception 'عدد الممسوح لا يطابق النسخة في %. لم يُمسح شيء.', t; end if;
    tot := tot + a; det := det || ' · ' || t || ' ' || a;
  end loop;

  insert into wiped_rows(org_id, tbl, app_id, rw) select org_id, 'counters', key, to_jsonb(q) from counters q where org_id = o;
  update counters set val = 0 where org_id = o;
  insert into org_wipe(org_id) values (o);
  insert into audit_log(org_id, tbl, ref, action, note) values (o, 'orgs', o::text, 'other', 'تنظيف بيانات التجربة: ' || tot || ' سجل' || det);
end $$;

-- النتيجة: الأعمدة الأربعة الأولى والأرقام = 0، و«محفوظ في النسخة» = عدد ما مُسح
select g.name as "المنشأة",
  (select count(*) from stock s where s.org_id = g.id) as "أسطر الفواتير",
  (select count(*) from vouchers s where s.org_id = g.id) as "السندات",
  (select count(*) from opening_bals s where s.org_id = g.id) as "الأرصدة",
  (select count(*) from orders s where s.org_id = g.id) as "الطلبات",
  (select coalesce(max(val), 0) from counters s where s.org_id = g.id) as "آخر رقم",
  (select count(*) from wiped_rows s where s.org_id = g.id and s.tbl <> 'counters') as "محفوظ في النسخة",
  (select count(*) from parties s where s.org_id = g.id) as "الموردون والأصناف الباقية"
from orgs g join org_wipe w on w.org_id = g.id;
