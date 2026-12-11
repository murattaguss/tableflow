-- =====================================================================
-- TableFlow · 07_seed.sql  — örnek veri (madde 1: her tabloda ≥ 10 kayıt)
-- Siparişler bugünden geriye 14 güne yayılır; raporlar her gün anlamlı çıkar.
-- Toplu yükleme sırasında kullanıcı trigger'ları kapatılır (geçmiş tarihli
-- kapalı siparişlere kalem eklemeyi trigger engellerdi), sonra türetilmiş
-- alanlar (toplam_tutar, masa.durum) hesaplanıp trigger'lar açılır.
-- =====================================================================

SET client_min_messages = warning;

ALTER TABLE siparis        DISABLE TRIGGER USER;
ALTER TABLE siparis_kalemi DISABLE TRIGGER USER;
ALTER TABLE rezervasyon    DISABLE TRIGGER USER;


-- ---------------------------------------------------------------------
-- personel (12) — şifreler: admin123 / garson123 / mutfak123
-- ---------------------------------------------------------------------
INSERT INTO personel (ad_soyad, kullanici_adi, sifre_hash, rol, telefon, ise_giris, aktif) VALUES
('Selin Aydın',    'admin',   crypt('admin123',  gen_salt('bf')), 'admin',  '05321110001', '2022-03-01', TRUE),
('Kerem Yıldız',   'kerem',   crypt('admin123',  gen_salt('bf')), 'admin',  '05321110002', '2023-01-15', TRUE),
('Ayşe Demir',     'ayse',    crypt('garson123', gen_salt('bf')), 'garson', '05321110003', '2023-05-10', TRUE),
('Mehmet Kaya',    'mehmet',  crypt('garson123', gen_salt('bf')), 'garson', '05321110004', '2023-09-01', TRUE),
('Zeynep Çelik',   'zeynep',  crypt('garson123', gen_salt('bf')), 'garson', '05321110005', '2024-02-20', TRUE),
('Emre Şahin',     'emre',    crypt('garson123', gen_salt('bf')), 'garson', '05321110006', '2024-06-03', TRUE),
('Elif Arslan',    'elif',    crypt('garson123', gen_salt('bf')), 'garson', '05321110007', '2025-03-17', TRUE),
('Burak Koç',      'burak',   crypt('garson123', gen_salt('bf')), 'garson', '05321110008', '2025-10-01', TRUE),
('Deniz Öztürk',   'deniz',   crypt('garson123', gen_salt('bf')), 'garson', '05321110009', '2024-04-01', FALSE),
('Hasan Usta',     'mutfak',  crypt('mutfak123', gen_salt('bf')), 'mutfak', '05321110010', '2021-11-01', TRUE),
('Ali Polat',      'ali',     crypt('mutfak123', gen_salt('bf')), 'mutfak', '05321110011', '2023-07-12', TRUE),
('Fatma Erdem',    'fatma',   crypt('mutfak123', gen_salt('bf')), 'mutfak', '05321110012', '2024-08-05', TRUE);


-- ---------------------------------------------------------------------
-- masa (16)
-- ---------------------------------------------------------------------
INSERT INTO masa (masa_no, kapasite, bolge) VALUES
( 1,  2, 'salon'), ( 2,  2, 'salon'), ( 3,  4, 'salon'), ( 4,  4, 'salon'),
( 5,  4, 'salon'), ( 6,  6, 'salon'), ( 7,  6, 'salon'), ( 8,  8, 'salon'),
( 9,  4, 'bahce'), (10,  4, 'bahce'), (11,  6, 'bahce'), (12, 10, 'bahce'),
(13,  2, 'teras'), (14,  2, 'teras'), (15,  4, 'teras'), (16, 12, 'teras');


-- ---------------------------------------------------------------------
-- kategori (10) — "Mevsim Özel"in ürünü yok: silme kısıtı gösteriminde
-- bu kategori silinebilir, diğerleri RESTRICT hatası verir.
-- ---------------------------------------------------------------------
INSERT INTO kategori (ad, sira) VALUES
('Çorbalar', 1), ('Başlangıçlar', 2), ('Salatalar', 3), ('Ana Yemekler', 4),
('Izgaralar', 5), ('Pide & Lahmacun', 6), ('Tatlılar', 7), ('Sıcak İçecekler', 8),
('Soğuk İçecekler', 9), ('Mevsim Özel', 10);


-- ---------------------------------------------------------------------
-- urun (40) — urun_id urun_seq'ten gelir (100, 101, ...)
-- ---------------------------------------------------------------------
INSERT INTO urun (kategori_id, ad, fiyat, hazirlama_dk, aktif)
SELECT k.kategori_id, v.ad, v.fiyat, v.dk, v.aktif
FROM (VALUES
  ('Çorbalar',        'Mercimek Çorbası',      140.00,  5, TRUE),
  ('Çorbalar',        'Ezogelin Çorbası',      140.00,  5, TRUE),
  ('Çorbalar',        'İşkembe Çorbası',       190.00,  5, TRUE),
  ('Çorbalar',        'Domates Çorbası',       150.00,  5, TRUE),
  ('Başlangıçlar',    'Humus',                 170.00,  5, TRUE),
  ('Başlangıçlar',    'Sigara Böreği',         190.00, 10, TRUE),
  ('Başlangıçlar',    'Haydari',               150.00,  5, TRUE),
  ('Başlangıçlar',    'İçli Köfte',            220.00, 12, TRUE),
  ('Salatalar',       'Çoban Salata',          160.00,  6, TRUE),
  ('Salatalar',       'Sezar Salata',          290.00,  8, TRUE),
  ('Salatalar',       'Gavurdağı Salatası',    210.00,  8, TRUE),
  ('Ana Yemekler',    'Hünkar Beğendi',        520.00, 20, TRUE),
  ('Ana Yemekler',    'Kuzu Tandır',           690.00, 15, TRUE),
  ('Ana Yemekler',    'Mantı',                 330.00, 15, TRUE),
  ('Ana Yemekler',    'Tavuk Sote',            360.00, 15, TRUE),
  ('Ana Yemekler',    'Karnıyarık',            340.00, 15, TRUE),
  ('Izgaralar',       'Adana Kebap',           480.00, 18, TRUE),
  ('Izgaralar',       'Urfa Kebap',            480.00, 18, TRUE),
  ('Izgaralar',       'Izgara Köfte',          420.00, 15, TRUE),
  ('Izgaralar',       'Tavuk Şiş',             380.00, 15, TRUE),
  ('Izgaralar',       'Kuzu Pirzola',          780.00, 20, TRUE),
  ('Izgaralar',       'Karışık Izgara',        890.00, 25, TRUE),
  ('Pide & Lahmacun', 'Lahmacun',              150.00, 10, TRUE),
  ('Pide & Lahmacun', 'Kıymalı Pide',          290.00, 14, TRUE),
  ('Pide & Lahmacun', 'Kaşarlı Pide',          270.00, 14, TRUE),
  ('Pide & Lahmacun', 'Karışık Pide',          340.00, 15, TRUE),
  ('Tatlılar',        'Künefe',                260.00, 12, TRUE),
  ('Tatlılar',        'Sütlaç',                160.00,  3, TRUE),
  ('Tatlılar',        'Baklava (4 dilim)',     280.00,  3, TRUE),
  ('Tatlılar',        'Fıstıklı Katmer',       320.00, 12, TRUE),
  ('Tatlılar',        'Kazandibi',             170.00,  3, FALSE),
  ('Sıcak İçecekler', 'Çay',                    35.00,  2, TRUE),
  ('Sıcak İçecekler', 'Türk Kahvesi',           90.00,  5, TRUE),
  ('Sıcak İçecekler', 'Salep',                 110.00,  5, FALSE),
  ('Soğuk İçecekler', 'Ayran',                  50.00,  1, TRUE),
  ('Soğuk İçecekler', 'Şalgam',                 60.00,  1, TRUE),
  ('Soğuk İçecekler', 'Kola',                   70.00,  1, TRUE),
  ('Soğuk İçecekler', 'Maden Suyu',             40.00,  1, TRUE),
  ('Soğuk İçecekler', 'Taze Portakal Suyu',    120.00,  4, TRUE),
  ('Soğuk İçecekler', 'Su',                     25.00,  1, TRUE)
) AS v(kategori, ad, fiyat, dk, aktif)
JOIN kategori k ON k.ad = v.kategori;


-- ---------------------------------------------------------------------
-- musteri: 20 adlı müşteri + 1200 üretilmiş müşteri (toplam 1220).
-- Çok satır olması index'in arama planında gerçekten seçilmesini sağlar.
-- ---------------------------------------------------------------------
INSERT INTO musteri (ad_soyad, telefon, kayit_tarihi) VALUES
('Ahmet Yılmaz',    '05051234567', CURRENT_DATE - 300),
('Canan Er',        '05059876543', CURRENT_DATE - 280),
('Oğuz Tan',        '05321234567', CURRENT_DATE - 250),
('Gizem Aksoy',     '05329876543', CURRENT_DATE - 240),
('Barış Kurt',      '05331112233', CURRENT_DATE - 200),
('Ebru Şen',        '05339998877', CURRENT_DATE - 190),
('Tolga Uçar',      '05351234500', CURRENT_DATE - 160),
('Melis Duman',     '05369876500', CURRENT_DATE - 150),
('Serkan Bulut',    '05391112200', CURRENT_DATE - 120),
('İrem Kılıç',      '05419876511', CURRENT_DATE - 110),
('Hakan Ateş',      '05421234522', CURRENT_DATE - 100),
('Pelin Güneş',     '05439876533', CURRENT_DATE - 90),
('Murat Ekinci',    '05441234544', CURRENT_DATE - 75),
('Damla Yavuz',     '05459876555', CURRENT_DATE - 60),
('Onur Turan',      '05461234566', CURRENT_DATE - 45),
('Büşra Kaplan',    '05479876577', CURRENT_DATE - 30),
('Cem Özkan',       '05481234588', CURRENT_DATE - 20),
('Nazlı Tekin',     '05499876599', CURRENT_DATE - 14),
('Volkan Aslan',    '05551234511', CURRENT_DATE - 7),
('Seda Karaca',     '05559876522', CURRENT_DATE - 3);

INSERT INTO musteri (ad_soyad, telefon, kayit_tarihi)
SELECT (ARRAY['Ali','Ayşe','Mehmet','Fatma','Mustafa','Emine','Hüseyin','Hatice','İbrahim','Zeynep',
              'Yusuf','Elif','Ömer','Merve','Kemal','Esra','Can','Derya','Eren','Gamze'])[1 + i % 20]
       || ' ' ||
       (ARRAY['Yıldırım','Öztürk','Aydın','Özdemir','Arslan','Doğan','Kılıç','Aslan','Çetin','Kara',
              'Koç','Kurt','Özkan','Şimşek','Polat','Korkmaz','Erdoğan','Güler','Sarı','Bozkurt',
              'Acar','Avcı','Tunç','Uysal','Keskin','Ünal','Yalçın','Çakır','Taş','Sezer'])[1 + (i / 20) % 30],
       '05' || (30 + i % 26)::TEXT || lpad(((i * 104729) % 10000000)::TEXT, 7, '0'),
       CURRENT_DATE - (i % 700)
FROM generate_series(1, 1200) AS i;


-- ---------------------------------------------------------------------
-- siparis + siparis_kalemi: son 14 günün kapanmış siparişleri.
-- Ürün seçimi çarpık dağılımlı (bazı ürünler çok, bazıları hiç satılmaz),
-- böylece "en çok satanlar" ve "hiç satılmayanlar (EXCEPT)" anlamlı olur.
-- ---------------------------------------------------------------------
DO $$
DECLARE
    v_urunler    INTEGER[];
    v_garsonlar  INTEGER[];
    v_musteriler INTEGER[];
    v_masalar    INTEGER[];
    v_kapasite   INTEGER[];
    d            INTEGER;
    n            INTEGER;
    i            INTEGER;
    j            INTEGER;
    v_mi         INTEGER;
    v_sid        INTEGER;
    v_acilis     TIMESTAMP;
    v_kisi       INTEGER;
    v_durum      VARCHAR;
    v_urun       INTEGER;
BEGIN
    PERFORM setseed(0.2627);

    -- popülerlik sırası: dizinin başındaki ürünler daha sık seçilir
    SELECT array_agg(urun_id ORDER BY md5(ad)) INTO v_urunler
      FROM urun
     WHERE aktif AND ad NOT IN ('Kuzu Tandır', 'Fıstıklı Katmer', 'Domates Çorbası', 'Taze Portakal Suyu');
    SELECT array_agg(personel_id ORDER BY personel_id) INTO v_garsonlar
      FROM personel WHERE rol = 'garson' AND aktif;
    SELECT array_agg(musteri_id ORDER BY musteri_id) INTO v_musteriler
      FROM musteri WHERE musteri_id <= 20;
    SELECT array_agg(masa_id ORDER BY masa_no), array_agg(kapasite::INT ORDER BY masa_no)
      INTO v_masalar, v_kapasite FROM masa;

    FOR d IN REVERSE 14..1 LOOP
        n := 10 + floor(random() * 8)::INT;
        IF EXTRACT(ISODOW FROM CURRENT_DATE - d) IN (5, 6, 7) THEN
            n := n + 7;                                   -- hafta sonu daha yoğun
        END IF;

        FOR i IN 1..n LOOP
            v_mi     := 1 + floor(random() * array_length(v_masalar, 1))::INT;
            v_kisi   := 1 + floor(random() * v_kapasite[v_mi])::INT;
            v_acilis := (CURRENT_DATE - d) + TIME '11:30'
                        + (random() * 10.5) * INTERVAL '1 hour';
            v_durum  := CASE WHEN random() < 0.05 THEN 'iptal' ELSE 'odendi' END;

            -- önce 'iptal' olarak açılıp kalemler eklenir, sonra son durumuna getirilir
            INSERT INTO siparis (masa_id, personel_id, musteri_id, kisi_sayisi, acilis, durum)
            VALUES (v_masalar[v_mi],
                    v_garsonlar[1 + floor(random() * array_length(v_garsonlar, 1))::INT],
                    CASE WHEN random() < 0.35
                         THEN v_musteriler[1 + floor(random() * array_length(v_musteriler, 1))::INT] END,
                    v_kisi, v_acilis, 'iptal')
            RETURNING siparis_id INTO v_sid;

            FOR j IN 1..(1 + v_kisi + floor(random() * 3)::INT) LOOP
                v_urun := v_urunler[1 + floor(power(random(), 1.8) * array_length(v_urunler, 1))::INT];
                INSERT INTO siparis_kalemi (siparis_id, urun_id, adet, birim_fiyat, durum, eklenme)
                SELECT v_sid, u.urun_id,
                       CASE WHEN random() < 0.75 THEN 1 ELSE 2 + floor(random() * 2)::INT END,
                       u.fiyat, 'servis', v_acilis + j * INTERVAL '2 minutes'
                FROM urun u
                WHERE u.urun_id = v_urun;
            END LOOP;

            UPDATE siparis s
               SET toplam_tutar  = (SELECT SUM(adet * birim_fiyat) FROM siparis_kalemi k
                                     WHERE k.siparis_id = s.siparis_id),
                   durum         = v_durum,
                   odeme_turu    = CASE WHEN v_durum = 'odendi'
                                        THEN CASE WHEN random() < 0.7 THEN 'kart' ELSE 'nakit' END END,
                   indirim_yuzde = CASE WHEN v_durum = 'odendi' AND random() < 0.08 THEN 10 ELSE 0 END,
                   kapanis       = v_acilis + (35 + random() * 75) * INTERVAL '1 minute'
             WHERE s.siparis_id = v_sid;
        END LOOP;
    END LOOP;
END
$$;


-- ---------------------------------------------------------------------
-- Şu an açık olan siparişler (masa 1, 3, 6, 10, 14) — canlı demo için
-- ---------------------------------------------------------------------
INSERT INTO siparis (masa_id, personel_id, musteri_id, kisi_sayisi, acilis, durum)
SELECT m.masa_id, p.personel_id, v.musteri_id, v.kisi, now() - v.dk * INTERVAL '1 minute', 'acik'
FROM (VALUES ( 1, 'ayse',   NULL::INT, 2, 55),
             ( 3, 'mehmet', 3,         4, 35),
             ( 6, 'ayse',   NULL,      5, 20),
             (10, 'zeynep', 7,         3, 12),
             (14, 'emre',   NULL,      2,  5)) AS v(masa_no, garson, musteri_id, kisi, dk)
JOIN masa m     ON m.masa_no = v.masa_no
JOIN personel p ON p.kullanici_adi = v.garson;

INSERT INTO siparis_kalemi (siparis_id, urun_id, adet, birim_fiyat, aciklama, durum, eklenme)
SELECT s.siparis_id, u.urun_id, v.adet, u.fiyat, v.aciklama, v.durum, s.acilis + v.dk * INTERVAL '1 minute'
FROM (VALUES ( 1, 'Mercimek Çorbası',  2, NULL,              'servis',       2),
             ( 1, 'Adana Kebap',       1, 'acılı',           'hazir',        5),
             ( 1, 'Tavuk Şiş',         1, NULL,              'hazir',        5),
             ( 1, 'Ayran',             2, NULL,              'servis',       2),
             ( 3, 'Humus',             1, NULL,              'servis',       3),
             ( 3, 'Karışık Izgara',    2, NULL,              'hazirlaniyor', 6),
             ( 3, 'Çoban Salata',      1, 'soğansız',        'hazir',        6),
             ( 3, 'Şalgam',            4, NULL,              'servis',       3),
             ( 6, 'Lahmacun',          5, NULL,              'hazirlaniyor', 2),
             ( 6, 'Kıymalı Pide',      2, NULL,              'bekliyor',     4),
             ( 6, 'Ayran',             5, NULL,              'servis',       2),
             (10, 'Mantı',             2, 'yoğurt ayrı',     'bekliyor',     3),
             (10, 'Sezar Salata',      1, NULL,              'bekliyor',     3),
             (14, 'Türk Kahvesi',      2, 'biri şekerli',    'bekliyor',     1)
     ) AS v(masa_no, urun, adet, aciklama, durum, dk)
JOIN masa m    ON m.masa_no = v.masa_no
JOIN siparis s ON s.masa_id = m.masa_id AND s.durum = 'acik'
JOIN urun u    ON u.ad = v.urun;


-- ---------------------------------------------------------------------
-- rezervasyon (32): geçmiş (geldi / iptal), bugün ve önümüzdeki günler (aktif)
-- ---------------------------------------------------------------------
INSERT INTO rezervasyon (masa_id, musteri_id, zaman, kisi_sayisi, durum, aciklama, olusturma)
SELECT m.masa_id, v.musteri_id, v.zaman, v.kisi, v.durum, v.aciklama, v.zaman - INTERVAL '2 days'
FROM (VALUES
  -- geçmiş
  ( 6,  1, CURRENT_DATE - 13 + TIME '19:00', 5, 'geldi', 'doğum günü'),
  ( 8,  2, CURRENT_DATE - 12 + TIME '20:00', 7, 'geldi', NULL),
  (12,  3, CURRENT_DATE - 11 + TIME '13:00', 9, 'geldi', 'iş yemeği'),
  ( 3,  4, CURRENT_DATE - 10 + TIME '19:30', 4, 'iptal', NULL),
  (16,  5, CURRENT_DATE -  9 + TIME '20:30', 12, 'geldi', 'nişan yemeği'),
  ( 4,  6, CURRENT_DATE -  8 + TIME '12:30', 3, 'geldi', NULL),
  ( 9,  7, CURRENT_DATE -  7 + TIME '18:00', 4, 'geldi', 'bahçe olsun'),
  (15,  8, CURRENT_DATE -  6 + TIME '21:00', 2, 'iptal', NULL),
  ( 7,  9, CURRENT_DATE -  5 + TIME '19:00', 6, 'geldi', NULL),
  ( 2, 10, CURRENT_DATE -  4 + TIME '20:00', 2, 'geldi', 'yıl dönümü'),
  (11, 11, CURRENT_DATE -  3 + TIME '19:30', 5, 'geldi', NULL),
  ( 5, 12, CURRENT_DATE -  2 + TIME '13:00', 4, 'iptal', NULL),
  ( 8, 13, CURRENT_DATE -  1 + TIME '20:00', 8, 'geldi', NULL),
  -- bugün (yakın saatler)
  ( 2, 14, date_trunc('hour', now()) + INTERVAL '1 hour',  2, 'aktif', 'pencere kenarı'),
  ( 4, 15, date_trunc('hour', now()) + INTERVAL '2 hours', 4, 'aktif', NULL),
  ( 9, 16, date_trunc('hour', now()) + INTERVAL '3 hours', 3, 'aktif', 'bebek sandalyesi'),
  -- önümüzdeki günler
  ( 6, 17, CURRENT_DATE + 1 + TIME '19:00', 6, 'aktif', NULL),
  (12, 18, CURRENT_DATE + 1 + TIME '20:30', 10, 'aktif', 'şirket yemeği'),
  ( 3, 19, CURRENT_DATE + 2 + TIME '13:00', 3, 'aktif', NULL),
  (16, 20, CURRENT_DATE + 2 + TIME '20:00', 11, 'aktif', 'mezuniyet'),
  ( 7,  1, CURRENT_DATE + 3 + TIME '19:30', 5, 'aktif', NULL),
  (13,  2, CURRENT_DATE + 3 + TIME '21:00', 2, 'aktif', 'teras'),
  ( 8,  3, CURRENT_DATE + 4 + TIME '20:00', 8, 'aktif', NULL),
  (10,  4, CURRENT_DATE + 4 + TIME '12:30', 4, 'aktif', NULL),
  ( 5,  5, CURRENT_DATE + 5 + TIME '19:00', 4, 'aktif', NULL),
  (11,  6, CURRENT_DATE + 5 + TIME '20:00', 6, 'aktif', NULL),
  (15,  7, CURRENT_DATE + 6 + TIME '18:30', 3, 'aktif', NULL),
  ( 1,  8, CURRENT_DATE + 6 + TIME '20:30', 2, 'aktif', NULL),
  (14,  9, CURRENT_DATE + 7 + TIME '19:00', 2, 'aktif', NULL),
  ( 4, 10, CURRENT_DATE + 7 + TIME '20:00', 4, 'aktif', 'sürpriz pasta'),
  (12, 11, CURRENT_DATE + 8 + TIME '13:30', 8, 'aktif', NULL),
  ( 6, 12, CURRENT_DATE + 9 + TIME '20:00', 5, 'aktif', NULL)
) AS v(masa_no, musteri_id, zaman, kisi, durum, aciklama)
JOIN masa m ON m.masa_no = v.masa_no;


-- ---------------------------------------------------------------------
-- Türetilmiş alanlar ve trigger'ları geri açma
-- ---------------------------------------------------------------------
UPDATE siparis s
   SET toplam_tutar = COALESCE((SELECT SUM(adet * birim_fiyat) FROM siparis_kalemi k
                                 WHERE k.siparis_id = s.siparis_id), 0)
 WHERE s.durum = 'acik';

UPDATE masa SET durum = fn_masa_durum_hesapla(masa_id);

ALTER TABLE siparis        ENABLE TRIGGER USER;
ALTER TABLE siparis_kalemi ENABLE TRIGGER USER;
ALTER TABLE rezervasyon    ENABLE TRIGGER USER;


-- ---------------------------------------------------------------------
-- islem_log: geçmiş günlerin kapanış kayıtları (son 15 ödeme)
-- ---------------------------------------------------------------------
INSERT INTO islem_log (zaman, tablo, olay, kullanici, mesaj)
SELECT s.kapanis, 'siparis', 'UPDATE', p.kullanici_adi,
       format('Sipariş #%s %s ile ödendi: %s ₺. Masa %s boşaltıldı.',
              s.siparis_id, s.odeme_turu, s.odenen_tutar, m.masa_no)
FROM siparis s
JOIN personel p ON p.personel_id = s.personel_id
JOIN masa m     ON m.masa_id = s.masa_id
WHERE s.durum = 'odendi'
ORDER BY s.kapanis DESC
LIMIT 15;

ANALYZE;
