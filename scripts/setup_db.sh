#!/usr/bin/env bash
# tableflow veritabanını silip yeniden kurar. port için: PGPORT=5433
set -euo pipefail
cd "$(dirname "$0")/.."

PG_BIN="${PG_BIN:-/Library/PostgreSQL/17/bin}"
if command -v psql >/dev/null 2>&1; then PSQL=psql; else PSQL="$PG_BIN/psql"; fi
export PGHOST="${PGHOST:-localhost}" PGPORT="${PGPORT:-5432}" PGUSER="${PGUSER:-postgres}"
DB="${TABLEFLOW_DB:-tableflow}"

PY="python3"; [ -x .venv/bin/python ] && PY=.venv/bin/python
"$PY" scripts/build_schema.py

echo ">> $DB veritabanı yeniden oluşturuluyor ($PGUSER@$PGHOST:$PGPORT)"
"$PSQL" -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS $DB WITH (FORCE);" -c "CREATE DATABASE $DB TEMPLATE template0 ENCODING 'UTF8';"
"$PSQL" -d "$DB" -v ON_ERROR_STOP=1 -q -f tableflow_schema.sql
echo ">> Hazır. Uygulama bağlantısı: postgresql+psycopg://tf_app:tableflow@$PGHOST:$PGPORT/$DB"
