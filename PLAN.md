# TableFlow — Restoran Masa ve Sipariş Yönetim Sistemi · Plan

Kaynak: `Veritabanı Lab 2627 - Proje Duyurusu.pdf` (son teslim **3 Ocak 2027 Pazar 21:00**, sunum 4–5 Ocak, Zoom, 15 dk).
Puan: ER 10 · Sorgu/Fonksiyon/Trigger 65 · Arayüz 25. "Sorguların mantıklı ve birbirinden farklı senaryolar olması" puanı etkiliyor.

## Teknoloji (eski ToolShare projesiyle aynı yol)

| Katman | Seçim |
|---|---|
| Backend | Python, **FastAPI** + Jinja2 şablonları (sunucu tarafı render, form POST → redirect) |
| DB sürücüsü | **SQLAlchemy `text()`** + **psycopg 3** (ORM yok, SQL elle yazılıyor) |
| UI | Kendi CSS'i ("warm minimalist", sol ikon menü, adisyon çekmecesi, toast bildirimleri) + Lucide ikonları (CDN). İlk sürüm Bootstrap 5 idi; 2026-12-15'te yeniden tasarlandı. |
| DB | PostgreSQL 17, ayrı veritabanı `tableflow` |

ToolShare'den farklı olarak:
- SQL nesneleri tek dev dosya yerine `sql/` altında sıralı dosyalar; `migrate_db.py` / `fix_overlap.py` gibi yamalar yok, her şey `setup_db` ile baştan kuruluyor.
- `main.py` tek dosya değil: `app/routers/` altında ekran başına bir modül.
- Giriş şifre kontrolü gerçekten yapılıyor (ToolShare'de şifre hiç kontrol edilmiyordu): `pgcrypto` `crypt()` ile.
- Trigger mesajları hata metnini string'de aramak yerine `RAISE NOTICE` → psycopg notice handler → arayüzde "⚡ Trigger" bildirimi.

## ER tasarımı (8 tablo)

```
kategori 1──N urun 1──N siparis_kalemi N──1 siparis N──1 masa
                                               │  N
personel (garson) 1──N siparis                 └──1 musteri (ops.)
musteri 1──N rezervasyon N──1 masa
islem_log  (trigger'ların yazdığı olay kaydı)
```

| Tablo | Önemli sütunlar ve kısıtlar |
|---|---|
| `personel` | PK, `kullanici_adi` UNIQUE, `sifre_hash`, `rol` CHECK IN ('admin','garson','mutfak'), `aktif` |
| `masa` | PK, `masa_no` UNIQUE, **`kapasite` CHECK BETWEEN 2 AND 12** (sayı kısıtı), `bolge` CHECK IN ('salon','bahce','teras'), `durum` CHECK IN ('bos','dolu','rezerve') |
| `musteri` | PK, `ad_soyad`, `telefon` UNIQUE + CHECK (desen), ~1000 satır (index'in gerçekten kullanılması için) |
| `kategori` | PK, `ad` UNIQUE |
| `urun` | PK = **`urun_seq`** (START 100), FK kategori **ON DELETE RESTRICT** (silme kısıtı), **`fiyat` CHECK > 0**, `aktif` |
| `siparis` | PK = **`siparis_seq`** (START 1001, sipariş no), FK masa, FK personel, FK musteri (NULL olabilir), `durum` CHECK ('acik','odendi','iptal'), `toplam_tutar` CHECK ≥ 0, `acilis`/`kapanis` zamanı |
| `siparis_kalemi` | PK, FK siparis **ON DELETE CASCADE**, FK urun **ON DELETE RESTRICT**, **`adet` CHECK BETWEEN 1 AND 20**, `birim_fiyat`, `durum` CHECK ('bekliyor','hazirlaniyor','hazir','servis_edildi'), `not` |
| `rezervasyon` | PK, FK masa, FK musteri **ON DELETE CASCADE**, `zaman`, `kisi_sayisi` CHECK > 0, `durum` CHECK ('aktif','geldi','iptal') |
| `islem_log` | PK, `zaman`, `tablo`, `olay`, `mesaj` (trigger'lar yazar, admin ekranında görünür) |

Her tabloda en az 10 kayıt; siparişler son ~14 güne yayılır ki raporlar anlamlı çıksın.

## SQL nesneleri

**Index (madde 7)**
- `idx_musteri_telefon` — `musteri(telefon text_pattern_ops)` → rezervasyon ekranında telefonla müşteri arama (`telefon LIKE '0532%'`).
- `idx_musteri_ad` — `lower(ad_soyad) text_pattern_ops` ifade index'i → isimle arama.
- `idx_siparis_acilis` — raporlardaki tarih aralığı filtresi için.
- Arama ekranında **EXPLAIN** çıktısı gösterilir: "Index Scan using idx_musteri_telefon" sunumda kanıt olur (musteri ~1000 satır, küçük tabloda planner seq scan seçmesin diye).

**Sequence (madde 8)** — `urun_seq` (menüye ürün ekleme), `siparis_seq` (masaya sipariş açma). Arayüz insert'inde id verilmez, `DEFAULT nextval(...)` atar; eklenen no ekranda gösterilir.

**View (madde 6)**
- `v_masa_durumu` — masa + açık sipariş + garson + toplam + o günkü sıradaki rezervasyon (ana ekran).
- `v_mutfak_kuyrugu` — hazırlanacak kalemler, bekleme süresi (mutfak ekranı).
- `v_rezervasyon_detay` — rezervasyon + müşteri + masa.

**Fonksiyonlar (madde 11: arayüzden parametreli, en az biri record + cursor)**
1. `fn_musait_masalar(p_kisi int, p_zaman timestamp, p_bolge text)` → kapasitesi yeten ve ±2 saat içinde rezervasyonu olmayan masalar (rezervasyon formu).
2. `fn_adisyon(p_siparis_id int)` → **CURSOR + RECORD + CREATE TYPE `adisyon_satiri`**: kalemleri cursor ile dolaşır, ara toplam, %10 servis, KDV satırlarını üretir (hesap/ödeme ekranı).
3. `fn_en_cok_satanlar(p_bas date, p_bit date, p_limit int)` → **parametreli cursor + RECORD**: sıra no, adet, ciro, kümülatif pay %.
4. `fn_gunluk_ciro(p_tarih date)` → seçilen günün kategori bazında ciro / sipariş sayısı / ortalama adisyon.

**Trigger'lar (madde 12: arayüzden tetiklenir, `RAISE NOTICE` mesajı arayüzde görünür)** — lab'daki `EXECUTE PROCEDURE` yazımıyla:
1. `trg_kalem_fiyat` BEFORE INSERT `siparis_kalemi`: birim fiyatı menüden kopyalar; pasif ürün veya kapalı siparişe eklemeyi engeller.
2. `trg_kalem_toplam` AFTER INSERT/UPDATE/DELETE `siparis_kalemi`: `siparis.toplam_tutar`'ı yeniden hesaplar → "Sipariş #1012 toplamı 465,00 ₺ oldu".
3. `trg_siparis_masa` AFTER INSERT/UPDATE `siparis`: sipariş açılınca masa 'dolu', ödenince/iptalde 'bos' → "Masa 7 boşaltıldı".
4. `trg_rezervasyon_kontrol` BEFORE INSERT/UPDATE `rezervasyon`: kişi sayısı > kapasite veya ±2 saat çakışma varsa EXCEPTION, yoksa masa durumunu 'rezerve' yapar.

**Arayüzden çağrılan diğer sorgular**
- **EXCEPT (madde 9)**: seçilen tarih aralığında hiç satılmamış menü ürünleri (menüden çıkarılma adayları).
- **UNION (madde 9)**: bir masanın gün içi hareket geçmişi (rezervasyonlar ∪ siparişler, zaman sırasıyla).
- **Aggregate + HAVING (madde 10)**: garson performansı (`COUNT`, `SUM`, `AVG` … `HAVING COUNT(*) >= :min_siparis`) ve en çok satanlarda en az adet eşiği.

**Roller (madde 13)** — iki katmanda:
- Uygulama: `personel.rol` → admin (her şey), garson (masa/sipariş/rezervasyon), mutfak (yalnız mutfak ekranı). Menü ve rapor sayfaları rol kontrollü.
- Veritabanı: `tf_admin`, `tf_garson`, `tf_mutfak` NOLOGIN rolleri + `GRANT`/`REVOKE` (ör. mutfak yalnız `UPDATE (durum) ON siparis_kalemi`). Uygulama `tf_app` ile bağlanır, her istekte `SET LOCAL ROLE tf_<rol>`; yetkisiz işlemi veritabanı da reddeder.

## Ekranlar (UI)

| Ekran | Rol | Gösterdiği gereksinimler |
|---|---|---|
| Giriş | herkes | rol bazlı profil |
| Masalar (renkli masa planı) | admin, garson | view `v_masa_durumu`, sipariş açma (INSERT + sequence + trigger 3) |
| Sipariş detayı | admin, garson | kalem ekle (INSERT, trigger 1-2), adet değiştir (UPDATE), kalem sil (DELETE), hesap (fn_adisyon), öde (UPDATE → trigger 3) |
| Mutfak ekranı | mutfak, admin | view `v_mutfak_kuyrugu`, durum güncelleme (kolon bazlı GRANT), otomatik yenileme |
| Rezervasyonlar | admin, garson | fn_musait_masalar, telefonla müşteri arama (index + EXPLAIN), view, rezervasyon ekle/iptal (trigger 4) |
| Menü | admin (garson salt-okunur) | ürün ekle (sequence), fiyat güncelle, sil (RESTRICT hatası anlamlı mesajla) |
| Raporlar | admin | günlük ciro (fn), en çok satanlar (cursor fn), garson performansı (HAVING), satılmayanlar (EXCEPT), masa geçmişi (UNION) |
| Yönetim | admin | personel ekle/pasifleştir, `islem_log` (trigger geçmişi) |

Her panelde **"SQL'i göster"** düğmesi çalışan sorguyu gösterir: Zoom sunumunda ve rapordaki kod bloklarında işe yarar.

## Dosya düzeni

```
vt-proje/
  sql/00_reset.sql 01_tables.sql 02_indexes.sql 03_views.sql
      04_functions.sql 05_triggers.sql 06_roles.sql 07_seed.sql
  tableflow_schema.sql      ← teslim edilecek tek parça şema (sql/* birleşimi, script üretir)
  app/main.py app/db.py app/auth.py app/routers/*.py app/templates/*.html app/static/
  scripts/setup_db.sh  scripts/setup_db.bat  scripts/build_schema.py
  requirements.txt  .env.example  README.md  CHECKLIST.md  docs/er_diagram.md
```

`setup_db` ayrı bir `tableflow` veritabanı kurar; mevcut veritabanlarına dokunmaz. Testler scratchpad'deki geçici cluster'da (port 55432) yapılır.

## Teslim kontrol listesi

`CHECKLIST.md`: duyurudaki 13 madde + rapor + zip içeriği → hangi dosya/satır, hangi ekran, nasıl gösterilir.
Rapor için: ER diyagramı (Mermaid kaynağı + görsel), tablo ekran görüntüleri ve madde madde kod blokları içeren rapor taslağı (Markdown → PDF) — istenirse.
