-- =====================================================================
-- استرجاع ما مسحه db/clean_v31.sql في «عين للبرمجيات» (عند الحاجة فقط).
-- يُرجع كل السجلات بنفس الأرقام والتواريخ ومنشئها، والعدّادات. لا يعمل إذا سُجّلت فواتير أو سندات بعد التنظيف
-- (حتى لا تتكرر الأرقام). كله في عملية واحدة: أي خطأ = لا يتغيّر شيء. النسخة في wiped_rows لا تُحذف قبل نجاح الإرجاع.
-- =====================================================================
do $$
declare
  nm constant text := 'عين للبرمجيات';
  o uuid; c int; t text; a bigint; b bigint;
begin
  select count(*), (array_agg(g.id))[1] into c, o from orgs g join org_wipe w on w.org_id = g.id where btrim(g.name) = nm;
  if c <> 1 then raise exception 'لا توجد منشأة واحدة منظّفة باسم «%». لم يتغيّر شيء.', nm; end if;
  lock table stock, vouchers, opening_bals, orders, counters in access exclusive mode;
  if exists (select 1 from stock where org_id = o) or exists (select 1 from vouchers where org_id = o) then
    raise exception 'سُجّلت فواتير أو سندات بعد التنظيف، والاسترجاع قد يكرر الأرقام. لم يتغيّر شيء.';
  end if;
  foreach t in array array['stock', 'vouchers', 'opening_bals', 'orders'] loop
    -- المشغّلات تُوقف داخل هذه العملية فقط، حتى يرجع المنشئ والتاريخ كما كانا
    execute format('alter table %I disable trigger user', t);
    execute format('insert into %I select (jsonb_populate_record(null::%I, w.rw)).* from wiped_rows w where w.org_id = $1 and w.tbl = %L', t, t, t) using o;
    get diagnostics a = row_count;
    -- updated_at = الآن: حتى تصل السجلات للأجهزة المفتوحة في التحديث الدوري
    execute format('update %I set updated_at = now() where org_id = $1 and app_id in (select app_id from wiped_rows where org_id = $1 and tbl = %L)', t, t) using o;
    execute format('alter table %I enable trigger user', t);
    select count(*) into b from wiped_rows where org_id = o and tbl = t;
    if a <> b then raise exception 'عدد المسترجع لا يطابق النسخة في %. لم يتغيّر شيء.', t; end if;
  end loop;
  update counters q set val = greatest(q.val, (w.rw ->> 'val')::bigint) from wiped_rows w
   where w.org_id = o and w.tbl = 'counters' and q.org_id = o and q.key = w.app_id;
  delete from wiped_rows where org_id = o;
  delete from org_wipe where org_id = o;
  insert into audit_log(org_id, tbl, ref, action, note) values (o, 'orgs', o::text, 'other', 'استرجاع البيانات التي مُسحت في التنظيف');
end $$;
select 'تم الاسترجاع ✓' as "النتيجة";
