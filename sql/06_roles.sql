-- roller (madde 13). uygulama tf_app ile bağlanıp SET LOCAL ROLE yapıyor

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

-- fonksiyonlar varsayılan olarak herkese açık, önce kapatıyoruz
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

-- admin
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tf_admin;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tf_admin;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO tf_admin;

-- garson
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
-- garson menüyü değiştiremez, raporları göremez

-- mutfak: sadece kalem durumu
GRANT SELECT ON v_mutfak_kuyrugu TO tf_mutfak;
GRANT SELECT (kalem_id, siparis_id, durum) ON siparis_kalemi TO tf_mutfak;
GRANT UPDATE (durum)                       ON siparis_kalemi TO tf_mutfak;

-- tf_app sadece giriş fonksiyonunu çağırabilir
GRANT EXECUTE ON FUNCTION fn_giris(VARCHAR, TEXT) TO tf_app;

-- SECURITY DEFINER fonksiyonların sahibi tf_admin
ALTER FUNCTION fn_giris(VARCHAR, TEXT)      OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_kontrol()       OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_toplam()        OWNER TO tf_admin;
ALTER FUNCTION trg_fn_kalem_durum()         OWNER TO tf_admin;
ALTER FUNCTION trg_fn_siparis_masa()        OWNER TO tf_admin;
ALTER FUNCTION trg_fn_rezervasyon_kontrol() OWNER TO tf_admin;
ALTER FUNCTION trg_fn_rezervasyon_masa()    OWNER TO tf_admin;
