@echo off
REM TableFlow veritabanini sifirdan kurar (yalniz "tableflow" veritabanina dokunur).
REM psql PATH'te degilse: set PG_BIN=C:\Program Files\PostgreSQL\17\bin
cd /d "%~dp0\.."
if "%PGHOST%"=="" set PGHOST=localhost
if "%PGPORT%"=="" set PGPORT=5432
if "%PGUSER%"=="" set PGUSER=postgres
REM Turkce konsol (WIN1254) WIN1252 kurulu sunucuya baglanamiyor
set PGCLIENTENCODING=UTF8
set PSQL=psql
if not "%PG_BIN%"=="" set PSQL="%PG_BIN%\psql"
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe

%PY% scripts\build_schema.py || exit /b 1
echo ^>^> tableflow veritabani yeniden olusturuluyor (%PGUSER%@%PGHOST%:%PGPORT%)
%PSQL% -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS tableflow WITH (FORCE);" -c "CREATE DATABASE tableflow TEMPLATE template0 ENCODING 'UTF8';" || exit /b 1
%PSQL% -d tableflow -v ON_ERROR_STOP=1 -q -f tableflow_schema.sql || exit /b 1
echo ^>^> Hazir. Uygulama: .venv\Scripts\uvicorn app.main:app
