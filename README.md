# TableFlow

BLM3041 Veritabanı Yönetimi dersi dönem projesi. Restoran için masa, sipariş ve rezervasyon takip uygulaması.

PostgreSQL + Python (FastAPI) ile yazıldı. İş kurallarının çoğu veritabanında (trigger, fonksiyon, view, rol).

Rapor: `docs/TableFlow_Rapor.pdf`

## Çalıştırma

Python 3.11 veya üstü ve PostgreSQL gerekiyor.

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PGUSER=postgres ./scripts/setup_db.sh
./run.sh
```

Windows (cmd):

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
set PG_BIN=C:\Program Files\PostgreSQL\17\bin
scripts\setup_db.bat
.venv\Scripts\uvicorn app.main:app
```

Sonra http://127.0.0.1:8000

`setup_db` sadece `tableflow` veritabanını silip baştan kuruyor. PostgreSQL farklı porttaysa `PGPORT=5433` gibi verilebilir, uygulama için de `.env.example`'ı `.env` yapıp adresi değiştirmek yeterli.

## Giriş

- admin / admin123
- ayse / garson123
- mutfak / mutfak123

Diğer hesaplar `hesaplar.txt` içinde.

## Grup

- 21011916 Murat Ağuş
- Ç21061058 Eren Cavuldak
- Ç22061061 Yiğit Toros
