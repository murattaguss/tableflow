#!/usr/bin/env bash
# TableFlow veritabanını sıfırdan kurar (yalnız "tableflow" veritabanına dokunur).
# Ortam değişkenleri: PGHOST (localhost) PGPORT (5432) PGUSER (postgres) PGPASSWORD
# PSQL_BIN klasörü PATH'te değilse:  PG_BIN=/Library/PostgreSQL/17/bin ./scripts/setup_db.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PG_BIN="${PG_BIN:-/Library/PostgreSQL/17/bin}"
if command -v psql >/dev/null 2>&1; then PSQL=psql; else PSQL="$PG_BIN/psql"; fi
export PGHOST="${PGHOST:-localhost}" PGPORT="${PGPORT:-5432}" PGUSER="${PGUSER:-postgres}"
DB="${TABLEFLOW_DB:-tableflow}"

PY="python3"; [ -x .venv/bin/python ] && PY=.venv/bin/python
"$PY" scripts/build_schema.py

echo ">> $DB veritabanı yeniden oluşturuluyor ($PGUSER@$PGHOST:$PGPORT)"
"$PSQL" -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS $DB WITH (FORCE);" -c "CREATE DATABASE $DB;"
"$PSQL" -d "$DB" -v ON_ERROR_STOP=1 -q -f tableflow_schema.sql
echo ">> Hazır. Uygulama bağlantısı: postgresql+psycopg://tf_app:tableflow@$PGHOST:$PGPORT/$DB"
