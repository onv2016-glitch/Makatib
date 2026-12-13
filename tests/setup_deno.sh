#!/usr/bin/env bash
# يطبع مسار Deno (لتشغيل دالة الخادم mk-admin في الاختبارات). إن لم يوجد يثبّته من npm في /tmp (بدون صلاحيات root).
export DENO_NO_UPDATE_CHECK=1
if command -v deno >/dev/null 2>&1; then command -v deno; exit 0; fi
D=/tmp/deno-mk/node_modules/@deno/linux-x64-glibc/deno
[ -x "$D" ] || npm install --silent --prefix /tmp/deno-mk deno@2 >/dev/null 2>&1
[ -x "$D" ] && { echo "$D"; exit 0; }
D2=$(ls /tmp/deno-mk/node_modules/@deno/*/deno 2>/dev/null | head -1); [ -n "$D2" ] && { echo "$D2"; exit 0; }
exit 1
