#!/usr/bin/env bash
# يجهّز Postgres محلياً مؤقتاً للاختبارات (لا علاقة له بقاعدة بياناتك الحقيقية على Supabase) — منقول من التاجر الحر
set -e
export PGHOST=${PGHOST:-/tmp/pg} PGPORT=${PGPORT:-54329} PGUSER=${PGUSER:-postgres}
BIN=$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)
[ -z "$BIN" ] && { echo "Postgres غير مثبّت: sudo apt-get install -y postgresql"; exit 1; }
DATA=/tmp/pg/data; mkdir -p /tmp/pg
RUN=""; if [ "$(id -u)" = "0" ]; then id pgtest >/dev/null 2>&1 || useradd -m pgtest; chown -R pgtest /tmp/pg; RUN="su pgtest -c"; fi
x(){ if [ -n "$RUN" ]; then $RUN "$*"; else bash -c "$*"; fi; }
[ -f $DATA/PG_VERSION ] || x "$BIN/initdb -D $DATA -U postgres -A trust >/dev/null"
if ! $BIN/pg_isready -h $PGHOST -p $PGPORT >/dev/null 2>&1; then x "$BIN/pg_ctl -D $DATA -o '-p $PGPORT -k $PGHOST' -l /tmp/pg/log start >/dev/null"; sleep 2; fi
$BIN/pg_isready -h $PGHOST -p $PGPORT
