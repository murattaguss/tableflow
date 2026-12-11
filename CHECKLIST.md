# TableFlow — Proje Duyurusu Kontrol Listesi

BLM3041 Veritabanı Lab 2026-27 proje duyurusundaki her madde, karşıladığı dosya ve
sunumda nasıl gösterileceği. Satır numaraları `sql/*.sql` ve `app/queries.py` içindir;
teslim dosyası `tableflow_schema.sql` bu dosyaların birleşimidir.

| # | Gereksinim | Nerede | Arayüzde gösterim |
|---|---|---|---|
| 1 | En az 4 tablo, her birinde ≥10 kayıt | `sql/01_tables.sql` — 9 tablo: personel 12, masa 16, kategori 10, urun 40, musteri 1220, siparis ~250, siparis_kalemi ~1300, rezervasyon 32, islem_log 15+ (`sql/07_seed.sql`) | Rapor: `docs/ekran/tablo_*.png` |
| 2 | Primary key ve foreign key | Her tabloda PK; FK'ler `01_tables.sql:83, 108-110, 136-137` ve rezervasyon | ER diyagramı `docs/er_diagram.png` |
| 3a | Silme kısıtı | `fk_urun_kategori ON DELETE RESTRICT` (`01_tables.sql:83`), `fk_siparis_masa/personel RESTRICT`, `fk_kalem_siparis CASCADE`, musteri `SET NULL` | Menü → içinde ürün olan kategoriyi (Tatlılar) sil → "silinemez" mesajı |
| 3b | Sayı kısıtı (CHECK) | `chk_masa_kapasite` 2–12 (`:43`), `chk_urun_fiyat` (`:84`), `chk_kalem_adet` 1–20 (`:138`), indirim 0–50, kişi 1–12, telefon formatı | Siparişte adet 25 gir → CHECK mesajı; menüde fiyat 0 |
| 4 | Arayüzden ekleme / güncelleme / silme | `app/queries.py` URUN_EKLE/GUNCELLE/SIL, KALEM_EKLE/ADET/SIL, PERSONEL_EKLE/SIL, REZERVASYON_EKLE | Menü (admin), Sipariş, Yönetim, Rezervasyon ekranları |
| 5 | Girilen değere göre sorgulama | MUSTERI_ARA_TELEFON / MUSTERI_ARA_AD (`queries.py:85, 92`), fn_musait_masalar (kişi, saat, bölge), raporlarda tarih aralığı | Rezervasyon → telefon ya da ad ile ara |
| 6 | View (arayüzden çağrılan) | `sql/03_views.sql`: v_masa_durumu (`:11`), v_mutfak_kuyrugu (`:58`), v_rezervasyon_detay (`:85`) | Masalar, Mutfak, Rezervasyon ekranları; "SQL'i göster" düğmesi |
| 7 | Index (arayüzdeki arama kullanıyor) | `sql/02_indexes.sql`: idx_musteri_telefon `text_pattern_ops` (`:8`), idx_musteri_ad `lower()` (`:11`) + 4 index daha | Rezervasyon aramasının altında EXPLAIN planı: "Index: idx_musteri_telefon" |
| 8 | Sequence (arayüzden eklemede otomatik) | `urun_seq` START 100, `siparis_seq` START 1001 (`01_tables.sql:13-14`), `DEFAULT nextval(...)` | Menüye ürün ekle → "Ürün kodu 1xx urun_seq'ten atandı"; Masa aç → sipariş no; Yönetim → sequence durumu |
| 9 | UNION / INTERSECT / EXCEPT | `queries.py`: SATILMAYANLAR EXCEPT (`:196`), MASA_GECMISI UNION (`:211`), SADIK_MUSTERILER INTERSECT (`:235`) | Raporlar → Satılmayanlar / Masa geçmişi / Sadık müşteriler sekmeleri |
| 10 | Aggregate + HAVING | GARSON_PERFORMANSI `HAVING COUNT(...) >= :min_siparis` (`queries.py:181-192`); fn_gunluk_ciro SUM + ROLLUP | Raporlar → Garson performansı (minimum sipariş girişi) |
| 11 | 3 SQL fonksiyonu, parametreli, en az biri record + cursor | `sql/04_functions.sql`: fn_musait_masalar (`:91`), fn_adisyon CURSOR+RECORD+CREATE TYPE (`:134`), fn_en_cok_satanlar parametreli CURSOR+RECORD (`:210`), ek: fn_gunluk_ciro (`:277`), fn_giris, fn_masa_durum_hesapla | Rezervasyon (müsait masalar), Sipariş (adisyon + indirim), Raporlar (en çok satanlar, ciro) |
| 12 | 2 trigger, arayüzden tetiklenen, arayüze bilgi mesajı | `sql/05_triggers.sql`: 6 trigger — trg_kalem_kontrol (`:84`), trg_kalem_toplam (`:144`), trg_kalem_durum (`:191`), trg_siparis_masa (`:282`), trg_rezervasyon_kontrol (`:348`), trg_rezervasyon_masa (`:393`). Mesaj: `RAISE NOTICE` → psycopg notice handler (`app/db.py:89`) | Kalem ekle → "Trigger" uyarısında toplam güncellendi; Mutfakta "hazır" → mesaj; çakışan rezervasyon → trigger hatası |
| 13 | En az 2 rol (admin / kullanıcı) | `sql/06_roles.sql`: tf_admin, tf_garson, tf_mutfak + tf_app; tablo ve kolon düzeyinde GRANT; uygulama `SET LOCAL ROLE` (`app/db.py:94`) | Giriş: admin / ayse / mutfak; Menü'de garson "Fiyatı değiştirmeyi dene" → "permission denied"; Yönetim → yetki matrisi |

## Rapor ve teslim

| Madde | Durum |
|---|---|
| ER diyagramı | `docs/er_diagram.svg`, `docs/er_diagram.png` (`scripts/er_diagram.py` ile üretilir) |
| Tabloların ekran görüntüleri | `docs/ekran/tablo_*.png` (9 tablo) |
| Her madde için kod bloğu + ekran görüntüsü | `docs/rapor.html` → `docs/TableFlow_Rapor.pdf` (`scripts/rapor_olustur.py`) |
| Kapak: grup üyeleri | **Yapılacak:** `scripts/rapor_olustur.py` içindeki `GRUP` sözlüğüne ad/numara yazıp raporu yeniden üret |
| .sql şema dosyası | `tableflow_schema.sql` (`python scripts/build_schema.py`) |
| Kod | `app/`, `sql/`, `scripts/`, `requirements.txt`, `README.md` |
| Zip | `app/ sql/ scripts/ docs/TableFlow_Rapor.pdf tableflow_schema.sql requirements.txt README.md` (`.venv` ve `.env` hariç) |

Son teslim: **3.01.2027 Pazar 21:00**. Sunum: 4–5 Ocak, Zoom, 15 dk.
Puanlama: ER 10, sorgu/fonksiyon/trigger 65, arayüz 25.

## Sunum akışı önerisi (≈12 dk)

1. ER diyagramı ve tablolar (1 dk)
2. `admin` girişi → Masalar (view) → boş masa aç (sequence, trigger: masa dolu)
3. Siparişe kalem ekle (trigger mesajı) → adet 25 (CHECK) → adisyonda %10 indirim (fonksiyon + cursor)
4. `mutfak` girişi → kalemi "hazır" yap (trigger mesajı) → adet değiştiremez (kolon yetkisi)
5. Rezervasyon → telefon ile ara (index + EXPLAIN) → müsait masalar (fonksiyon) → çakışan saat (trigger hatası)
6. Menü → ürün ekle (sequence) → Tatlılar kategorisini sil (RESTRICT) → `ayse` ile fiyat değiştirmeyi dene (rol)
7. Raporlar → ciro (ROLLUP), en çok satanlar (cursor), HAVING, EXCEPT, UNION, INTERSECT
8. Yönetim → yetki matrisi, işlem logu, sequence durumu
