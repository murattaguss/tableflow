# TableFlow

BLM3041 Veritabanı Yönetimi dersi dönem projesi. Restoran için masa, sipariş ve rezervasyon takip uygulaması.

PostgreSQL + Python (FastAPI) ile yazıldı. İş kurallarının çoğu veritabanında (trigger, fonksiyon, view, rol).

Rapor: `docs/TableFlow_Rapor.pdf`

## Çalıştırma

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PGUSER=postgres ./scripts/setup_db.sh
./run.sh
```

Sonra http://127.0.0.1:8000

`setup_db.sh` sadece `tableflow` veritabanını silip baştan kuruyor. PostgreSQL farklı porttaysa `PGPORT=5433` gibi verilebilir, uygulama için de `.env.example`'ı `.env` yapıp adresi değiştirmek yeterli. Windows'ta `scripts\setup_db.bat` var.

## Giriş

- admin / admin123
- ayse / garson123
- mutfak / mutfak123

Diğer hesaplar `hesaplar.txt` içinde.

## Grup

- 21011916 Murat Ağuş
- Ç21061058 Eren Cavuldak
- Ç22061061 Yiğit Toros
