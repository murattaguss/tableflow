-- =====================================================================
-- TableFlow · 06_roles.sql  (madde 13)
-- Üç yetki profili veritabanı rolü olarak tanımlanır:
--   tf_admin  : yönetici — her tabloda tam yetki, raporlar, personel, log
--   tf_garson : masa/sipariş/rezervasyon; menüyü yalnız okur
--   tf_mutfak : yalnız mutfak kuyruğunu görür ve kalem durumunu günceller
-- Uygulama tf_app ile bağlanır (NOINHERIT: kendi başına hiçbir tabloyu göremez)
-- ve her işlemde giriş yapan personelin rolüne SET LOCAL ROLE ile geçer.
-- Böylece arayüzdeki rol kontrolünü veritabanı da ayrıca uygular.
-- Roller cluster genelinde olduğundan IF NOT EXISTS ile oluşturulur.
-- =====================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tf_admin') THEN
        CREATE ROLE tf_admin NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tf_garson') THEN
        CREATE ROLE tf_garson NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tf_mutfak') THEN
        CREATE ROLE tf_mutfak NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tf_app') THEN
        CREATE ROLE tf_app LOGIN NOINHERIT PASSWORD 'tableflow';
    END IF;
END
$$;

GRANT tf_admin, tf_garson, tf_mutfak TO tf_app;
GRANT USAGE ON SCHEMA public TO tf_admin, tf_garson, tf_mutfak;

-- Fonksiyonlar varsayılan olarak PUBLIC'e açıktır; önce kapatıp rol rol açıyoruz
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;


-- ---------------------------------------------------------------------
-- tf_admin: tam yetki
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tf_admin;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tf_admin;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO tf_admin;


-- ---------------------------------------------------------------------
-- tf_garson
-- ---------------------------------------------------------------------
GRANT SELECT ON masa, kategori, urun TO tf_garson;
GRANT SELECT (personel_id, ad_soyad, rol, aktif) ON personel TO tf_garson;   -- sifre_hash hariç
GRANT SELECT, INSERT          ON musteri        TO tf_garson;
GRANT SELECT, INSERT, UPDATE  ON siparis        TO tf_garson;
GRANT SELECT, INSERT, UPDATE, DELETE ON siparis_kalemi TO tf_garson;
GRANT SELECT, INSERT, UPDATE  ON rezervasyon    TO tf_garson;
GRANT SELECT ON v_masa_durumu, v_mutfak_kuyrugu, v_rezervasyon_detay TO tf_garson;
GRANT USAGE ON SEQUENCE siparis_seq,
                        siparis_kalemi_kalem_id_seq,
                        rezervasyon_rezervasyon_id_seq,
                        musteri_musteri_id_seq TO tf_garson;
GRANT EXECUTE ON FUNCTION fn_musait_masalar(INTEGER, TIMESTAMP, VARCHAR),
                          fn_adisyon(INTEGER, NUMERIC),
                          fn_masa_durum_hesapla(INTEGER) TO tf_garson;
-- garson menüde değişiklik yapamaz, raporları (fn_gunluk_ciro, fn_en_cok_satanlar)
-- ve islem_log'u göremez: bunlar için GRANT verilmedi.


-- ---------------------------------------------------------------------
-- tf_mutfak: yalnız kuyruk görünümü + kalem durumunu değiştirme (sütun bazlı yetki)
-- ---------------------------------------------------------------------
GRANT SELECT ON v_mutfak_kuyrugu TO tf_mutfak;
GRANT SELECT (kalem_id, siparis_id, durum) ON siparis_kalemi TO tf_mutfak;
GRANT UPDATE (durum)                       ON siparis_kalemi TO tf_mutfak;


-- ---------------------------------------------------------------------
-- tf_app: yalnız giriş fonksiyonunu doğrudan çağırabilir
-- ---------------------------------------------------------------------
GRANT EXECUTE ON FUNCTION fn_giris(VARCHAR, TEXT) TO tf_app;


-- ---------------------------------------------------------------------
-- SECURITY DEFINER fonksiyonların sahibi süper kullanıcı değil tf_admin olsun
-- (en az yetki: trigger'lar yalnız tf_admin'in yapabildiğini yapabilir)
-- ---------------------------------------------------------------------
ALTER FUNCTION fn_giris(VARCHAR, TEXT)      OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_kontrol()       OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_toplam()        OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_durum()         OWNER TO tf_admin;
ALTER FUNCTION trg_fn_siparis_masa()        OWNER TO tf_admin;
ALTER FUNCTION trg_fn_rezervasyon_kontrol() OWNER TO tf_admin;
ALTER FUNCTION trg_fn_rezervasyon_masa()    OWNER TO tf_admin;
