#!/usr/bin/env bash
# يجهّز قاعدة اختبار ويطبّق db/supabase_patch_v29.sql مرتين (آمن لإعادة التشغيل) ثم يشغّل tests_v29.sql.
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
echo "قاعدة البيانات: $OK ناجح، $BAD فاشل"
echo "RESULT $OK / $((OK+BAD))"
[ "$BAD" = "0" ] && [ "$OK" -gt 0 ]
