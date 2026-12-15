"""Arayüzün çalıştırdığı tüm SQL cümleleri.

Hepsi tek yerde durur: ekranlardaki "SQL'i göster" panelleri ve rapordaki kod
blokları buradan alınır. Parametreler SQLAlchemy text() biçiminde (:ad).
"""

# ---------------------------------------------------------------- giriş
GIRIS = "SELECT * FROM fn_giris(:kullanici, :sifre)"

# ---------------------------------------------------------------- masalar
MASA_DURUMU = """SELECT *
FROM v_masa_durumu
ORDER BY masa_no"""

AKTIF_GARSONLAR = """SELECT personel_id, ad_soyad
FROM personel
WHERE rol = 'garson' AND aktif
ORDER BY ad_soyad"""

MUSTERI_TELEFONLA = "SELECT musteri_id, ad_soyad FROM musteri WHERE telefon = :telefon"

# INSERT + sequence: siparis_id verilmez, DEFAULT nextval('siparis_seq') atar
SIPARIS_AC = """INSERT INTO siparis (masa_id, personel_id, musteri_id, kisi_sayisi)
VALUES (:masa_id, :personel_id, :musteri_id, :kisi_sayisi)
RETURNING siparis_id"""

# ---------------------------------------------------------------- sipariş
SIPARIS_BILGI = """SELECT s.*, m.masa_no, m.bolge, m.kapasite,
       p.ad_soyad AS garson, mu.ad_soyad AS musteri, mu.telefon
FROM siparis s
JOIN masa m          ON m.masa_id = s.masa_id
JOIN personel p      ON p.personel_id = s.personel_id
LEFT JOIN musteri mu ON mu.musteri_id = s.musteri_id
WHERE s.siparis_id = :siparis_id"""

SIPARIS_KALEMLERI = """SELECT k.kalem_id, u.ad AS urun, k.adet, k.birim_fiyat,
       k.adet * k.birim_fiyat AS tutar, k.aciklama, k.durum, k.eklenme
FROM siparis_kalemi k
JOIN urun u ON u.urun_id = k.urun_id
WHERE k.siparis_id = :siparis_id
ORDER BY k.kalem_id"""

MENU_AKTIF = """SELECT u.urun_id, u.ad, u.fiyat, k.ad AS kategori
FROM urun u
JOIN kategori k ON k.kategori_id = u.kategori_id
WHERE u.aktif
ORDER BY k.sira, u.ad"""

ADISYON = "SELECT * FROM fn_adisyon(:siparis_id, :indirim)"

KALEM_EKLE = """INSERT INTO siparis_kalemi (siparis_id, urun_id, adet, aciklama)
VALUES (:siparis_id, :urun_id, :adet, NULLIF(:aciklama, ''))"""

KALEM_ADET = """UPDATE siparis_kalemi
SET adet = :adet
WHERE kalem_id = :kalem_id AND siparis_id = :siparis_id"""

KALEM_SIL = """DELETE FROM siparis_kalemi
WHERE kalem_id = :kalem_id AND siparis_id = :siparis_id"""

KALEM_SERVIS = """UPDATE siparis_kalemi
SET durum = 'servis'
WHERE kalem_id = :kalem_id AND siparis_id = :siparis_id AND durum = 'hazir'"""

SIPARIS_ODE = """UPDATE siparis
SET durum = 'odendi', odeme_turu = :odeme_turu,
    indirim_yuzde = :indirim, kapanis = now()
WHERE siparis_id = :siparis_id AND durum = 'acik'"""

SIPARIS_IPTAL = """UPDATE siparis
SET durum = 'iptal', kapanis = now()
WHERE siparis_id = :siparis_id AND durum = 'acik'"""

# ---------------------------------------------------------------- mutfak
MUTFAK_KUYRUGU = """SELECT *
FROM v_mutfak_kuyrugu
ORDER BY eklenme"""

MUTFAK_DURUM = """UPDATE siparis_kalemi
SET durum = :durum
WHERE kalem_id = :kalem_id"""

# ---------------------------------------------------------------- rezervasyon
# idx_musteri_telefon (telefon text_pattern_ops) üzerinden önek araması
MUSTERI_ARA_TELEFON = """SELECT musteri_id, ad_soyad, telefon, kayit_tarihi
FROM musteri
WHERE telefon LIKE :desen
ORDER BY telefon
LIMIT 25"""

# idx_musteri_ad (lower(ad_soyad) text_pattern_ops) üzerinden önek araması
MUSTERI_ARA_AD = """SELECT musteri_id, ad_soyad, telefon, kayit_tarihi
FROM musteri
WHERE lower(ad_soyad) LIKE lower(:desen)
ORDER BY lower(ad_soyad)
LIMIT 25"""

MUSTERI_BILGI = "SELECT * FROM musteri WHERE musteri_id = :musteri_id"

MUSTERI_EKLE = """INSERT INTO musteri (ad_soyad, telefon)
VALUES (:ad_soyad, :telefon)
RETURNING musteri_id"""

# girilen müşteriye göre listeleme (view)
MUSTERI_REZERVASYONLARI = """SELECT *
FROM v_rezervasyon_detay
WHERE musteri_id = :musteri_id
ORDER BY zaman DESC"""

MUSAIT_MASALAR = "SELECT * FROM fn_musait_masalar(:kisi, :zaman, :bolge)"

GUNUN_REZERVASYONLARI = """SELECT *
FROM v_rezervasyon_detay
WHERE zaman >= :tarih AND zaman < CAST(:tarih AS date) + 1
ORDER BY zaman"""

REZERVASYON_EKLE = """INSERT INTO rezervasyon (masa_id, musteri_id, zaman, kisi_sayisi, aciklama)
VALUES (:masa_id, :musteri_id, :zaman, :kisi, NULLIF(:aciklama, ''))
RETURNING rezervasyon_id"""

REZERVASYON_DURUM = """UPDATE rezervasyon
SET durum = :durum
WHERE rezervasyon_id = :rezervasyon_id"""

# ---------------------------------------------------------------- menü
MENU_LISTE = """SELECT u.urun_id, u.ad, u.fiyat, u.hazirlama_dk, u.aktif,
       k.kategori_id, k.ad AS kategori,
       (SELECT COUNT(*) FROM siparis_kalemi sk WHERE sk.urun_id = u.urun_id) AS satis_satiri
FROM urun u
JOIN kategori k ON k.kategori_id = u.kategori_id
WHERE (CAST(:kategori_id AS int) = 0 OR u.kategori_id = :kategori_id)
  AND lower(u.ad) LIKE lower(:desen)
ORDER BY k.sira, u.ad"""

KATEGORI_LISTE = """SELECT k.kategori_id, k.ad, k.sira, COUNT(u.urun_id) AS urun_sayisi
FROM kategori k
LEFT JOIN urun u ON u.kategori_id = k.kategori_id
GROUP BY k.kategori_id, k.ad, k.sira
ORDER BY k.sira"""

# INSERT + sequence: urun_id verilmez, DEFAULT nextval('urun_seq') atar
URUN_EKLE = """INSERT INTO urun (kategori_id, ad, fiyat, hazirlama_dk)
VALUES (:kategori_id, :ad, :fiyat, :hazirlama_dk)
RETURNING urun_id"""

URUN_GUNCELLE = """UPDATE urun
SET fiyat = :fiyat, hazirlama_dk = :hazirlama_dk, aktif = :aktif
WHERE urun_id = :urun_id"""

URUN_SIL = "DELETE FROM urun WHERE urun_id = :urun_id"

KATEGORI_EKLE = """INSERT INTO kategori (ad, sira)
VALUES (:ad, (SELECT COALESCE(MAX(sira), 0) + 1 FROM kategori))"""

KATEGORI_SIL = "DELETE FROM kategori WHERE kategori_id = :kategori_id"

URUN_SEQ_DURUM = "SELECT last_value, is_called FROM urun_seq"

# ---------------------------------------------------------------- raporlar
GUN_OZETI = """SELECT COUNT(*)                         AS siparis_sayisi,
       COALESCE(SUM(odenen_tutar), 0)   AS net_ciro,
       ROUND(AVG(odenen_tutar), 2)      AS ort_adisyon,
       COALESCE(SUM(kisi_sayisi), 0)    AS misafir,
       COUNT(*) FILTER (WHERE odeme_turu = 'kart') AS kartli
FROM siparis
WHERE durum = 'odendi'
  AND acilis >= :tarih AND acilis < CAST(:tarih AS date) + 1"""

GUNLUK_CIRO = "SELECT * FROM fn_gunluk_ciro(:tarih)"

CIRO_TRENDI = """SELECT acilis::date AS gun, COUNT(*) AS siparis_sayisi,
       SUM(odenen_tutar) AS ciro
FROM siparis
WHERE durum = 'odendi' AND acilis >= CURRENT_DATE - 13
GROUP BY acilis::date
ORDER BY gun"""

EN_COK_SATANLAR = "SELECT * FROM fn_en_cok_satanlar(:bas, :bit, :limit)"

# aggregate + HAVING
GARSON_PERFORMANSI = """SELECT p.ad_soyad,
       COUNT(s.siparis_id)               AS siparis_sayisi,
       SUM(s.kisi_sayisi)                AS misafir,
       SUM(s.odenen_tutar)               AS ciro,
       ROUND(AVG(s.odenen_tutar), 2)     AS ort_adisyon,
       ROUND(AVG(EXTRACT(EPOCH FROM s.kapanis - s.acilis) / 60)) AS ort_masa_suresi_dk
FROM personel p
JOIN siparis s ON s.personel_id = p.personel_id
WHERE s.durum = 'odendi'
  AND s.acilis >= :bas AND s.acilis < CAST(:bit AS date) + 1
GROUP BY p.personel_id, p.ad_soyad
HAVING COUNT(s.siparis_id) >= :min_siparis
ORDER BY ciro DESC"""

# EXCEPT: menüde olup aralıkta hiç satılmamış ürünler
SATILMAYANLAR = """SELECT u.urun_id, u.ad, k.ad AS kategori, u.fiyat
FROM urun u
JOIN kategori k ON k.kategori_id = u.kategori_id
WHERE u.aktif
EXCEPT
SELECT u.urun_id, u.ad, k.ad, u.fiyat
FROM siparis_kalemi sk
JOIN siparis s  ON s.siparis_id = sk.siparis_id
JOIN urun u     ON u.urun_id = sk.urun_id
JOIN kategori k ON k.kategori_id = u.kategori_id
WHERE s.durum = 'odendi'
  AND s.acilis >= :bas AND s.acilis < CAST(:bit AS date) + 1
ORDER BY kategori, ad"""

# UNION: bir masanın gün içindeki tüm hareketleri tek zaman çizelgesinde
MASA_GECMISI = """SELECT r.zaman AS zaman, 'Rezervasyon' AS olay,
       mu.ad_soyad || ' · ' || r.kisi_sayisi || ' kişi' AS detay, r.durum AS durum
FROM rezervasyon r
JOIN musteri mu ON mu.musteri_id = r.musteri_id
WHERE r.masa_id = :masa_id
  AND r.zaman >= :tarih AND r.zaman < CAST(:tarih AS date) + 1
UNION
SELECT s.acilis, 'Sipariş açıldı',
       '#' || s.siparis_id || ' · ' || p.ad_soyad || ' · ' || s.kisi_sayisi || ' kişi', s.durum
FROM siparis s
JOIN personel p ON p.personel_id = s.personel_id
WHERE s.masa_id = :masa_id
  AND s.acilis >= :tarih AND s.acilis < CAST(:tarih AS date) + 1
UNION
SELECT s.kapanis, 'Hesap kapandı',
       '#' || s.siparis_id || ' · ' || s.odenen_tutar || ' ₺', COALESCE(s.odeme_turu, s.durum)
FROM siparis s
WHERE s.masa_id = :masa_id
  AND s.kapanis >= :tarih AND s.kapanis < CAST(:tarih AS date) + 1
ORDER BY zaman"""

MASALAR_KISA = "SELECT masa_id, masa_no, bolge FROM masa ORDER BY masa_no"

# ---------------------------------------------------------------- masa yönetimi (yönetici)
MASA_LISTE = """SELECT m.masa_id, m.masa_no, m.kapasite, m.bolge, m.durum,
       COUNT(s.siparis_id) AS siparis_sayisi
FROM masa m
LEFT JOIN siparis s ON s.masa_id = m.masa_id
GROUP BY m.masa_id
ORDER BY m.masa_no"""

# masa_id SERIAL (masa_masa_id_seq) ile otomatik atanır
MASA_EKLE = """INSERT INTO masa (masa_no, kapasite, bolge)
VALUES (:masa_no, :kapasite, :bolge)
RETURNING masa_id"""

# chk_masa_kapasite: 2–12
MASA_GUNCELLE = """UPDATE masa
SET kapasite = :kapasite, bolge = :bolge
WHERE masa_id = :masa_id"""

# fk_siparis_masa ON DELETE RESTRICT: adisyonu olan masa silinemez
MASA_SIL = "DELETE FROM masa WHERE masa_id = :masa_id"

# INTERSECT: rezervasyonla gelmiş VE son N günde sipariş vermiş müşteriler
SADIK_MUSTERILER = """SELECT mu.musteri_id, mu.ad_soyad, mu.telefon
FROM musteri mu
JOIN rezervasyon r ON r.musteri_id = mu.musteri_id
WHERE r.durum = 'geldi'
INTERSECT
SELECT mu.musteri_id, mu.ad_soyad, mu.telefon
FROM musteri mu
JOIN siparis s ON s.musteri_id = mu.musteri_id
WHERE s.durum = 'odendi'
  AND s.acilis >= CURRENT_DATE - CAST(:gun AS int)
ORDER BY ad_soyad"""

# ---------------------------------------------------------------- yönetim
PERSONEL_LISTE = """SELECT p.personel_id, p.ad_soyad, p.kullanici_adi, p.rol, p.telefon,
       p.ise_giris, p.aktif,
       (SELECT COUNT(*) FROM siparis s WHERE s.personel_id = p.personel_id) AS siparis_sayisi
FROM personel p
ORDER BY p.rol, p.ad_soyad"""

PERSONEL_EKLE = """INSERT INTO personel (ad_soyad, kullanici_adi, sifre_hash, rol, telefon)
VALUES (:ad_soyad, :kullanici_adi, crypt(:sifre, gen_salt('bf')), :rol, NULLIF(:telefon, ''))"""

PERSONEL_AKTIF = """UPDATE personel
SET aktif = NOT aktif
WHERE personel_id = :personel_id AND personel_id <> :kendi_id"""

PERSONEL_SIL = """DELETE FROM personel
WHERE personel_id = :personel_id AND personel_id <> :kendi_id"""

ISLEM_LOG = """SELECT log_id, zaman, tablo, olay, kullanici, mesaj
FROM islem_log
WHERE (:tablo = '' OR tablo = :tablo)
ORDER BY log_id DESC
LIMIT 60"""

YETKI_MATRISI = """SELECT r.rol, t.tablo,
       has_any_column_privilege(r.rol, t.tablo, 'SELECT') AS secme,
       has_table_privilege(r.rol, t.tablo, 'SELECT')      AS secme_tum,
       has_table_privilege(r.rol, t.tablo, 'INSERT')      AS ekleme,
       has_any_column_privilege(r.rol, t.tablo, 'UPDATE') AS guncelleme,
       has_table_privilege(r.rol, t.tablo, 'UPDATE')      AS guncelleme_tum,
       has_table_privilege(r.rol, t.tablo, 'DELETE')      AS silme
FROM (VALUES ('tf_admin'), ('tf_garson'), ('tf_mutfak')) AS r(rol)
CROSS JOIN (VALUES ('masa'), ('musteri'), ('kategori'), ('urun'), ('siparis'),
                   ('siparis_kalemi'), ('rezervasyon'), ('personel'), ('islem_log'),
                   ('v_masa_durumu'), ('v_mutfak_kuyrugu'), ('v_rezervasyon_detay')) AS t(tablo)
ORDER BY t.tablo, r.rol"""

SEQUENCE_DURUM = """SELECT 'urun_seq' AS sequence_adi, last_value, is_called FROM urun_seq
UNION ALL
SELECT 'siparis_seq', last_value, is_called FROM siparis_seq"""
