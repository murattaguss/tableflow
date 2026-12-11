#!/usr/bin/env bash
# Uygulamayı başlatır: http://127.0.0.1:8000
cd "$(dirname "$0")"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 "$@"
