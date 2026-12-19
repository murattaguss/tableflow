# TableFlow — Restoran Masa ve Sipariş Yönetim Sistemi

YTÜ BLM3041 Veritabanı Yönetimi Lab projesi (2026-27 Güz).
PostgreSQL + Python (FastAPI, Jinja2, SQLAlchemy Core `text()` + psycopg 3; ORM yok) + kendi CSS'i (ikon kütüphanesi yok).

Gereksinimlerin dosya/satır karşılıkları: [CHECKLIST.md](CHECKLIST.md). Tasarım: [PLAN.md](PLAN.md).

## Kurulum

Gerekenler: PostgreSQL 14+ (geliştirmede 17), Python 3.11+.

### 1. Python ortamı

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Windows: `py -m venv .venv` ve `.venv\Scripts\pip install -r requirements.txt`.

### 2. Veritabanı

`scripts/setup_db.sh` şunları yapar: `sql/*.sql` dosyalarını `tableflow_schema.sql` içinde birleştirir,
**yalnızca `tableflow` adlı** veritabanını silip yeniden oluşturur ve şemayı yükler
(tablolar, index, view, fonksiyon, trigger, rol, örnek veri). Başka veritabanına dokunmaz.

```bash
PGUSER=postgres PGPORT=5432 ./scripts/setup_db.sh
```

Şifre sorulursa `PGPASSWORD=...` ekleyin; `psql` PATH'te değilse `PG_BIN=/Library/PostgreSQL/17/bin`.
Windows: `scripts\setup_db.bat` (aynı ortam değişkenleri).

Elle kurmak isterseniz: `createdb tableflow` ve ardından `psql -d tableflow -f tableflow_schema.sql`.

Not: `tf_admin`, `tf_garson`, `tf_mutfak`, `tf_app` rolleri sunucu (cluster) düzeyindedir;
yoksa oluşturulur, varsa olduğu gibi kullanılır.

### 3. Bağlantı ayarı

Varsayılan bağlantı `postgresql+psycopg://tf_app:tableflow@localhost:5432/tableflow`.
Farklı port/host için `.env.example` dosyasını `.env` olarak kopyalayıp `DATABASE_URL` değerini değiştirin.

### 4. Çalıştırma

```bash
./run.sh
```

Tarayıcıda http://127.0.0.1:8000 açın. Windows: `.venv\Scripts\uvicorn app.main:app --port 8000`.

## Test hesapları

Giriş ekranında hesap listesi yok; hepsi `hesaplar.txt` dosyasında.

| Kullanıcı | Şifre | Rol | Ekranlar |
|---|---|---|---|
| admin | admin123 | admin | hepsi |
| ayse | garson123 | garson | Salon + adisyon çekmecesi, Rezervasyonlar, Menü (salt okunur), Mutfak (izleme) |
| mutfak | mutfak123 | mutfak | Mutfak kuyruğu |

Diğer garsonlar (mehmet, zeynep, emre, elif, burak) `garson123`; `deniz` pasif hesaptır (giriş reddedilir).

## Mimari notlar

- Uygulama veritabanına tek bir `tf_app` hesabıyla bağlanır (NOINHERIT). Her işlemde giriş yapan
  personelin rolüne `SET LOCAL ROLE tf_admin | tf_garson | tf_mutfak` ile geçer; yetkiyi PostgreSQL denetler.
- Trigger'lar `RAISE NOTICE` ile mesaj gönderir; `app/db.py` bunları yakalayıp sayfada "Trigger" uyarısı
  olarak gösterir. `RAISE EXCEPTION` ve kısıt ihlalleri (`app/web.py` → `hata_mesaji`) anlaşılır mesaja çevrilir.
- Salon'da masaya tıklayınca adisyon sağdan açılan çekmecede görünür; çekmecedeki formlar sayfayı yenilemeden
  `fetch()` ile gönderilir (`X-TF-Ajax` başlığı). `app/main.py`'deki ara katman aynı uç noktaların yönlendirmesini
  JSON'a çevirir: `{"ok", "mesajlar": [{"tur", "mesaj", "detay"}], "konum"}`. Trigger NOTICE'ları `tur: "trigger"`
  olarak gelir ve sol altta bildirim olarak görünür.
- Arayüzde veritabanı terimi yoktur; sunumda her ekranın çalıştırdığı SQL üst menüdeki SQL bağlantısıyla
  (ya da <code>`</code> tuşu) açılan geliştirici panelinde görünür. Rezervasyon aramasında EXPLAIN planı da oradadır.
- Oturumlar bellekte tutulur; sunucu yeniden başlarsa yeniden giriş gerekir.
- Örnek veri bugünün tarihine göre üretilir (son 14 gün sipariş, bugün/yarın rezervasyon). Sunumdan önce
  `setup_db.sh` yeniden çalıştırılırsa veriler güncel olur. Bugünün rezervasyonları "şimdi + 1/2/3 saat"
  olarak eklendiği için kurulumu gündüz (ör. sunumdan kısa önce) yapın; gece yapılırsa bu kayıtlar 22:00
  sonrasına düşebilir.

## Klasörler

```
sql/                 00_reset … 07_seed: şemanın parçaları (sırayla çalışır)
tableflow_schema.sql teslim edilecek tek parça şema dosyası (build_schema.py üretir)
app/                 FastAPI uygulaması (db.py, web.py, queries.py, routers/, templates/, static/)
scripts/             setup_db.sh/.bat, build_schema.py, er_diagram.py, tasarim_diyagramlari.py, rapor_olustur.py
docs/                ER diyagramı, ekran görüntüleri, rapor.html, TableFlow_Rapor.pdf
```

## Raporu yeniden üretme

1. `scripts/rapor_olustur.py` içindeki `GRUP` sözlüğüne grup üyelerini yazın.
2. Veritabanını sıfırlayın (`./scripts/setup_db.sh`) ve sunucuyu **`--reload` olmadan** başlatın (`./run.sh`).
3. `.venv/bin/python scripts/rapor_olustur.py` — Google Chrome ile ekran görüntüleri ve PDF üretir
   (`docs/ekran/`, `docs/rapor.html`, `docs/TableFlow_Rapor.pdf`).
4. Betik demo işlemleri yaptığı için (kalem ekleme vb.) sonra veritabanını yeniden sıfırlayın.

Diyagramlar: `.venv/bin/python scripts/tasarim_diyagramlari.py` → `docs/diyagram/` (ER kitap notasyonu, EER, ilişkisel şema); `.venv/bin/python scripts/er_diagram.py` → `docs/er_diagram.svg` (crow's foot).

## Teslim zip'i

```bash
zip -r TableFlow.zip app sql scripts docs/TableFlow_Rapor.pdf tableflow_schema.sql requirements.txt README.md run.sh .env.example -x '*/__pycache__/*' 'app/static/_rapor_oturum.html'
```
