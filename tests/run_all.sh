#!/usr/bin/env bash
# تشغيل كل الاختبارات: bash tests/run_all.sh   (من جذر المستودع)
# المتطلبات: Python 3 + playwright (pip install playwright). المتصفح: chromium من playwright أو /opt/pw-browsers.
cd "$(dirname "$0")/.." || exit 1
export MK_PORT=${MK_PORT:-8199}
pkill -f "http.server $MK_PORT" 2>/dev/null; sleep 0.3
(nohup python3 -m http.server "$MK_PORT" >/tmp/mk_http.log 2>&1 &); sleep 1
FAIL=0; say(){ printf '%s\n' "$*"; }
run(){ n=$1; shift; out=$(timeout 900 "$@" 2>&1); rc=$?; say "[$n] $(echo "$out" | grep -E '^(RESULT|HITS)' | tail -1 | cut -c1-220)"; echo "$out" > /tmp/mk_test_$n.log; [ $rc = 0 ] || { FAIL=1; echo "$out" | grep '✗' | head -5; }; }
cd tests
run static  python3 static.py
run base    python3 base.py
run ui      python3 ui.py
run orders  python3 orders.py
run pdf     python3 pdf.py
run speed   python3 speed.py
run print   python3 print.py
run xss     python3 xss.py
run fuzz    python3 fuzz.py 150 7
run fuzz2   python3 fuzz.py 120 2026
# الخادم: قاعدة البيانات (Postgres محلي) ثم الحساب والمزامنة عبر محاكي Supabase ودالة الخادم mk-admin
run sql     bash sql/run_db.sh
if bash sb_up.sh >/tmp/mk_sbup.log 2>&1; then run sync python3 sync.py; run account python3 account.py; run trial python3 trial.py; else say "[sync] تعذر تشغيل الخادم الوهمي: $(tail -2 /tmp/mk_sbup.log)"; FAIL=1; fi
bash sb_up.sh stop
pkill -f "http.server $MK_PORT" 2>/dev/null
[ $FAIL = 0 ] && say "✅ كل الاختبارات نجحت" || say "❌ فيه اختبار فشل — راجع /tmp/mk_test_*.log"
exit $FAIL
