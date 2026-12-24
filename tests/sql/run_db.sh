#!/usr/bin/env bash
# يجهّز قاعدة اختبار ويطبّق db/supabase_patch_v29.sql مرتين (آمن لإعادة التشغيل) ثم يشغّل tests_v29.sql،
# ثم قاعدة ثانية: v29 + منشأة قديمة ببيانات + v30 مرتين ثم tests_v30.sql، وثالثة: تثبيت v30 من الصفر.
# الاستعمال: bash tests/sql/run_db.sh [اسم_القاعدة]   — يطبع عدد الناجح والفاشل، ويرجع 1 عند أي فشل.
cd "$(dirname "$0")/../.." || exit 1
DB=${1:-mk_t}; PS="psql -h ${PGHOST:-/tmp/pg} -p ${PGPORT:-54329} -U ${PGUSER:-postgres} -X -q -v ON_ERROR_STOP=1"
$PS -d template1 -c "drop database if exists $DB" -c "create database $DB" >/dev/null 2>&1 || { echo "تعذر إنشاء $DB"; exit 1; }
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql db/supabase_patch_v29.sql; do
  $PS -d $DB -f $f >/dev/null 2>&1 || { echo "تعذر تطبيق $f"; $PS -d $DB -f $f 2>&1 | grep -m3 ERROR; exit 1; }
done
$PS -d $DB -At -f tests/sql/tests_v29.sql >/dev/null 2>/tmp/mk_sqltest.err || { echo "تعذر تشغيل tests_v29.sql"; grep -m3 ERROR /tmp/mk_sqltest.err; exit 1; }
$PS -d $DB -At -F ' | ' -c "select '✗ ' || name, info from t.res where not ok order by n"
read -r OK BAD < <($PS -d $DB -At -F ' ' -c "select count(*) filter (where ok), count(*) filter (where not ok) from t.res")
# v30: ترقية من v29 ببيانات (منشأة قديمة) ثم v30 مرتين، ثم tests_v30.sql
D3=${DB}_v30
$PS -d template1 -c "drop database if exists $D3" -c "create database $D3" >/dev/null 2>&1 || { echo "تعذر إنشاء $D3"; exit 1; }
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql tests/sql/tests_v30_pre.sql db/supabase_patch_v30.sql db/supabase_patch_v30.sql; do
  $PS -d $D3 -f $f >/dev/null 2>&1 || { echo "تعذر تطبيق $f على $D3"; $PS -d $D3 -f $f 2>&1 | grep -m3 ERROR; exit 1; }
done
$PS -d $D3 -At -f tests/sql/tests_v30.sql >/dev/null 2>/tmp/mk_sqltest30.err || { echo "تعذر تشغيل tests_v30.sql"; grep -m3 ERROR /tmp/mk_sqltest30.err; exit 1; }
$PS -d $D3 -At -F ' | ' -c "select '✗ v30: ' || name, info from t.res where not ok order by n"
read -r OK3 BAD3 < <($PS -d $D3 -At -F ' ' -c "select count(*) filter (where ok), count(*) filter (where not ok) from t.res")
# تثبيت v30 على قاعدة فارغة (v29 ثم v30) بلا أخطاء
D4=${DB}_v30f
$PS -d template1 -c "drop database if exists $D4" -c "create database $D4" >/dev/null 2>&1
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql db/supabase_patch_v30.sql; do
  $PS -d $D4 -f $f >/dev/null 2>&1 || { echo "تعذر تثبيت v30 من الصفر ($f)"; BAD3=$((BAD3+1)); break; }
done
# v31: حماية التنظيف + db/clean_v31.sql + الاسترجاع
D5=${DB}_v31; OK5=0; BAD5=1
$PS -d template1 -c "drop database if exists $D5" -c "create database $D5" >/dev/null 2>&1 || { echo "تعذر إنشاء $D5"; exit 1; }
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql db/supabase_patch_v30.sql db/supabase_patch_v31.sql db/supabase_patch_v31.sql; do
  $PS -d $D5 -f $f >/dev/null 2>/tmp/mk_sqltest31.err || { echo "تعذر تطبيق $f على $D5"; grep -m3 ERROR /tmp/mk_sqltest31.err; exit 1; }
done
$PS -d $D5 -At -f tests/sql/tests_v31.sql >/dev/null 2>/tmp/mk_sqltest31.err || { echo "تعذر تشغيل tests_v31.sql"; grep -m3 ERROR /tmp/mk_sqltest31.err; exit 1; }
$PS -d $D5 -At -F ' | ' -c "select '✗ v31: ' || name, info from t.res where not ok order by n"
read -r OK5 BAD5 < <($PS -d $D5 -At -F ' ' -c "select count(*) filter (where ok), count(*) filter (where not ok) from t.res")
# v32: ثغرات الاختبار الشامل (مرتين)
D6=${DB}_v32; OK6=0; BAD6=1
$PS -d template1 -c "drop database if exists $D6" -c "create database $D6" >/dev/null 2>&1 || { echo "تعذر إنشاء $D6"; exit 1; }
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql db/supabase_patch_v30.sql db/supabase_patch_v31.sql db/supabase_patch_v32.sql db/supabase_patch_v32.sql; do
  $PS -d $D6 -f $f >/dev/null 2>/tmp/mk_sqltest32.err || { echo "تعذر تطبيق $f على $D6"; grep -m3 ERROR /tmp/mk_sqltest32.err; exit 1; }
done
$PS -d $D6 -At -f tests/sql/tests_v32.sql >/dev/null 2>/tmp/mk_sqltest32.err || { echo "تعذر تشغيل tests_v32.sql"; grep -m3 ERROR /tmp/mk_sqltest32.err; exit 1; }
$PS -d $D6 -At -F ' | ' -c "select '✗ v32: ' || name, info from t.res where not ok order by n"
read -r OK6 BAD6 < <($PS -d $D6 -At -F ' ' -c "select count(*) filter (where ok), count(*) filter (where not ok) from t.res")
# اختبارات v29 نفسها على قاعدة فيها كل التحديثات: v32 لا يكسر أي صلاحية سابقة
D7=${DB}_v32r; OK7=0; BAD7=1
$PS -d template1 -c "drop database if exists $D7" -c "create database $D7" >/dev/null 2>&1 || { echo "تعذر إنشاء $D7"; exit 1; }
for f in tests/sql/prelude.sql db/supabase_patch_v29.sql db/supabase_patch_v30.sql db/supabase_patch_v31.sql db/supabase_patch_v32.sql; do
  $PS -d $D7 -f $f >/dev/null 2>/tmp/mk_sqltest32.err || { echo "تعذر تطبيق $f على $D7"; exit 1; }
done
# (الموظف لا يكتب إلا رقماً أصدره الخادم، فنصدر الرقم 2 قبل إضافته. واستثناءان متوقعان منذ v30: قائمة الدوال وترتيب المشغّلات)
sed "s/^select t.run('الموظف يضيف سطر فاتورة'/insert into counters(org_id, key, val) values (:'oa', 'p', 2);\n&/" tests/sql/tests_v29.sql > /tmp/mk_v29_on_v32.sql
$PS -d $D7 -At -f /tmp/mk_v29_on_v32.sql >/dev/null 2>/tmp/mk_sqltest32.err || { echo "تعذر تشغيل اختبارات v29 فوق v32"; grep -m3 ERROR /tmp/mk_sqltest32.err; exit 1; }
XP="name not in ('authenticated ينفّذ القائمة المسموحة فقط', 'مشغّلات stock بالترتيب')"
$PS -d $D7 -At -F ' | ' -c "select '✗ v29 فوق v32: ' || name, info from t.res where not ok and $XP order by n"
read -r OK7 BAD7 < <($PS -d $D7 -At -F ' ' -c "select count(*) filter (where ok), count(*) filter (where not ok) from t.res where $XP")
OK=$((OK+OK3+OK5+OK6+OK7)); BAD=$((BAD+BAD3+BAD5+BAD6+BAD7))
echo "قاعدة البيانات: $OK ناجح، $BAD فاشل (v29 + v30 + v31 + v32)"
echo "RESULT $OK / $((OK+BAD))"
[ "$BAD" = "0" ] && [ "$OK" -gt 0 ]
