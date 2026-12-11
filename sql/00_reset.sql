-- =====================================================================
-- TableFlow · 00_reset.sql
-- Şema dosyası mevcut bir veritabanına tekrar yüklenirse eski nesneleri temizler.
-- (setup_db betiği zaten boş bir "tableflow" veritabanı açar; bu kısım pgAdmin
--  Query Tool ile elle çalıştırmak için.)
-- =====================================================================

SET client_min_messages = warning;   -- "does not exist, skipping" uyarılarını gizle

DROP VIEW IF EXISTS v_masa_durumu, v_mutfak_kuyrugu, v_rezervasyon_detay CASCADE;

DROP TABLE IF EXISTS islem_log, rezervasyon, siparis_kalemi, siparis,
                     urun, kategori, musteri, masa, personel CASCADE;

DROP SEQUENCE IF EXISTS urun_seq, siparis_seq CASCADE;

DROP FUNCTION IF EXISTS fn_giris(VARCHAR, TEXT) CASCADE;
DROP FUNCTION IF EXISTS fn_masa_durum_hesapla(INTEGER) CASCADE;
DROP FUNCTION IF EXISTS fn_musait_masalar(INTEGER, TIMESTAMP, VARCHAR) CASCADE;
DROP FUNCTION IF EXISTS fn_adisyon(INTEGER, NUMERIC) CASCADE;
DROP FUNCTION IF EXISTS fn_en_cok_satanlar(DATE, DATE, INTEGER) CASCADE;
DROP FUNCTION IF EXISTS fn_gunluk_ciro(DATE) CASCADE;
DROP FUNCTION IF EXISTS fn_log_yaz(VARCHAR, VARCHAR, TEXT) CASCADE;
DROP FUNCTION IF EXISTS trg_fn_kalem_kontrol() CASCADE;
DROP FUNCTION IF EXISTS trg_fn_kalem_toplam() CASCADE;
DROP FUNCTION IF EXISTS trg_fn_kalem_durum() CASCADE;
DROP FUNCTION IF EXISTS trg_fn_siparis_masa() CASCADE;
DROP FUNCTION IF EXISTS trg_fn_rezervasyon_kontrol() CASCADE;
DROP FUNCTION IF EXISTS trg_fn_rezervasyon_masa() CASCADE;

DROP TYPE IF EXISTS adisyon_satiri CASCADE;
