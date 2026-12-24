#!/usr/bin/env bash
# يجهّز خادماً وهمياً كاملاً للاختبار (لا علاقة له بـ Supabase الحقيقي): Postgres محلي + قاعدة mk_s فيها prelude.sql ثم
# db/supabase_patch_v29.sql ثم v30 ثم v31 ثم v32، ودالة الخادم mk-admin على Deno (منفذ 54402)، ومحاكي Supabase (Auth + PostgREST) على 54400.
# الاستعمال: bash tests/sb_up.sh  (يطبع OK) — ثم python3 tests/sync.py — ثم bash tests/sb_up.sh stop
cd "$(dirname "$0")/.." || exit 1
pkill -f "sbmock.py 54400" 2>/dev/null; pkill -f "sbmock.py 54403" 2>/dev/null; pkill -f "mock/fn_serve.ts" 2>/dev/null
[ "$1" = "stop" ] && exit 0
export PGHOST=${PGHOST:-/tmp/pg} PGPORT=${PGPORT:-54329} PGUSER=${PGUSER:-postgres} DENO_NO_UPDATE_CHECK=1
SVC=sb_mocksvc_test_only_not_a_secret   # مفتاح خدمة وهمي يعرفه المحاكي فقط
bash tests/setup_pg.sh >/dev/null 2>&1 || { echo "تعذر تشغيل Postgres المحلي"; exit 1; }
PS="psql -X -q -v ON_ERROR_STOP=1"
$PS -d template1 -c "drop database if exists mk_s" -c "create database mk_s" >/dev/null 2>&1 || { echo "تعذر إنشاء mk_s"; exit 1; }
$PS -d mk_s -f tests/sql/prelude.sql -f db/supabase_patch_v29.sql -f db/supabase_patch_v30.sql -f db/supabase_patch_v31.sql -f db/supabase_patch_v32.sql >/dev/null 2>/tmp/mk_sbup.err || { echo "تعذر تطبيق SQL"; grep -m3 ERROR /tmp/mk_sbup.err; exit 1; }
# قاعدة ثانية بنفس الجاهز لاختبار safety.py (محاكي 54403)، حتى يعمل مع بقية الاختبارات في نفس الوقت
$PS -d template1 -c "drop database if exists mk_s2" -c "create database mk_s2 template mk_s" >/dev/null 2>&1 || { echo "تعذر إنشاء mk_s2"; exit 1; }
DENO=$(bash tests/setup_deno.sh) || { echo "تعذر تجهيز Deno"; exit 1; }
# المفتاح من SUPABASE_SECRET_KEYS (كما في مشاريع Supabase الجديدة)، والقديم خاطئ عمداً: لو اختارته الدالة تفشل الاختبارات
(FN_PORT=54402 SUPABASE_URL=http://127.0.0.1:54400 SUPABASE_SECRET_KEYS="{\"default\":\"$SVC\"}" SUPABASE_SERVICE_ROLE_KEY=wrong_legacy_key nohup "$DENO" run --allow-net --allow-env tests/mock/fn_serve.ts >/tmp/mk_fn.log 2>&1 &)
(MOCK_REUSE_S=2 MOCK_SERVICE_KEY=$SVC MOCK_FN_PORT=54402 nohup python3 tests/mock/sbmock.py 54400 mk_s >/tmp/mk_mock.log 2>&1 &)
(MOCK_REUSE_S=2 MOCK_SERVICE_KEY=$SVC MOCK_FN_PORT=54402 nohup python3 tests/mock/sbmock.py 54403 mk_s2 >/tmp/mk_mock2.log 2>&1 &)
for i in $(seq 1 40); do
  if grep -q "mock on" /tmp/mk_mock.log 2>/dev/null && grep -q "mock on" /tmp/mk_mock2.log 2>/dev/null && grep -q "fn on" /tmp/mk_fn.log 2>/dev/null; then echo OK; exit 0; fi; sleep 0.5
done
echo "المحاكي أو دالة الخادم لم يبدأ"; tail -3 /tmp/mk_mock.log /tmp/mk_fn.log; exit 1
