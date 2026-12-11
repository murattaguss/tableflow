-- =====================================================================
-- TableFlow — Restoran Masa ve Sipariş Yönetim Sistemi
-- Veritabanı Lab 2026-27 projesi · PostgreSQL 17
-- Tek parça şema dosyası: tablolar, kısıtlar, index'ler, view'lar, tipler,
-- fonksiyonlar, trigger'lar, roller ve örnek veri.
-- Bu dosya scripts/build_schema.py ile sql/*.sql dosyalarından üretilir;
-- düzenlemeyi sql/ altındaki dosyalarda yapın.
-- Yükleme:  psql -U postgres -d tableflow -v ON_ERROR_STOP=1 -f tableflow_schema.sql
-- =====================================================================


-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 00_reset.sql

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

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 01_tables.sql

-- =====================================================================
-- TableFlow · 01_tables.sql
-- Sequence'lar, tablolar, PRIMARY KEY / FOREIGN KEY / CHECK kısıtları
-- =====================================================================

-- Şifreler crypt() + gen_salt('bf') ile saklanır
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------
-- SEQUENCE'lar (madde 8): arayüzden yapılan INSERT'te id verilmez,
-- DEFAULT nextval(...) ile otomatik atanır.
-- ---------------------------------------------------------------------
CREATE SEQUENCE urun_seq    START WITH 100  INCREMENT BY 1 NO CYCLE;   -- menü ürün kodu
CREATE SEQUENCE siparis_seq START WITH 1001 INCREMENT BY 1 NO CYCLE;   -- adisyon / sipariş no


-- ---------------------------------------------------------------------
-- personel: uygulamaya giriş yapan çalışanlar ve rolleri (madde 13)
-- ---------------------------------------------------------------------
CREATE TABLE personel (
    personel_id    SERIAL       PRIMARY KEY,
    ad_soyad       VARCHAR(60)  NOT NULL,
    kullanici_adi  VARCHAR(30)  NOT NULL UNIQUE,
    sifre_hash     TEXT         NOT NULL,
    rol            VARCHAR(10)  NOT NULL,
    telefon        VARCHAR(11),
    ise_giris      DATE         NOT NULL DEFAULT CURRENT_DATE,
    aktif          BOOLEAN      NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_personel_rol CHECK (rol IN ('admin', 'garson', 'mutfak'))
);


-- ---------------------------------------------------------------------
-- masa: restoran masaları ve boş/dolu/rezerve durumu
-- ---------------------------------------------------------------------
CREATE TABLE masa (
    masa_id   SERIAL       PRIMARY KEY,
    masa_no   SMALLINT     NOT NULL UNIQUE,
    kapasite  SMALLINT     NOT NULL,
    bolge     VARCHAR(10)  NOT NULL DEFAULT 'salon',
    durum     VARCHAR(10)  NOT NULL DEFAULT 'bos',
    CONSTRAINT chk_masa_no       CHECK (masa_no > 0),
    CONSTRAINT chk_masa_kapasite CHECK (kapasite BETWEEN 2 AND 12),          -- sayı kısıtı
    CONSTRAINT chk_masa_bolge    CHECK (bolge IN ('salon', 'bahce', 'teras')),
    CONSTRAINT chk_masa_durum    CHECK (durum IN ('bos', 'dolu', 'rezerve'))
);


-- ---------------------------------------------------------------------
-- musteri: rezervasyon yapan / siparişe bağlanan müşteriler
-- ---------------------------------------------------------------------
CREATE TABLE musteri (
    musteri_id    SERIAL       PRIMARY KEY,
    ad_soyad      VARCHAR(60)  NOT NULL,
    telefon       VARCHAR(11)  NOT NULL UNIQUE,
    kayit_tarihi  DATE         NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT chk_musteri_telefon CHECK (telefon ~ '^05[0-9]{9}$')
);


-- ---------------------------------------------------------------------
-- kategori: menü kategorileri
-- ---------------------------------------------------------------------
CREATE TABLE kategori (
    kategori_id  SERIAL       PRIMARY KEY,
    ad           VARCHAR(40)  NOT NULL UNIQUE,
    sira         SMALLINT     NOT NULL DEFAULT 0
);


-- ---------------------------------------------------------------------
-- urun: menüdeki ürünler. urun_id sequence'tan gelir.
-- Kategori silinmeye çalışılırsa ürünü olan kategori silinemez (silme kısıtı).
-- ---------------------------------------------------------------------
CREATE TABLE urun (
    urun_id       INTEGER       PRIMARY KEY DEFAULT nextval('urun_seq'),
    kategori_id   INTEGER       NOT NULL,
    ad            VARCHAR(60)   NOT NULL UNIQUE,
    fiyat         NUMERIC(8,2)  NOT NULL,
    hazirlama_dk  SMALLINT      NOT NULL DEFAULT 10,
    aktif         BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT fk_urun_kategori FOREIGN KEY (kategori_id)
        REFERENCES kategori (kategori_id) ON DELETE RESTRICT ON UPDATE CASCADE,  -- silme kısıtı
    CONSTRAINT chk_urun_fiyat     CHECK (fiyat > 0 AND fiyat <= 10000),           -- sayı kısıtı
    CONSTRAINT chk_urun_hazirlama CHECK (hazirlama_dk BETWEEN 0 AND 120)
);
ALTER SEQUENCE urun_seq OWNED BY urun.urun_id;


-- ---------------------------------------------------------------------
-- siparis: bir masada açılan adisyon. siparis_id sequence'tan gelir.
-- toplam_tutar trigger ile tutulur; odenen_tutar indirimden sonra hesaplanır.
-- ---------------------------------------------------------------------
CREATE TABLE siparis (
    siparis_id     INTEGER        PRIMARY KEY DEFAULT nextval('siparis_seq'),
    masa_id        INTEGER        NOT NULL,
    personel_id    INTEGER        NOT NULL,
    musteri_id     INTEGER,
    kisi_sayisi    SMALLINT       NOT NULL DEFAULT 1,
    acilis         TIMESTAMP      NOT NULL DEFAULT now(),
    kapanis        TIMESTAMP,
    durum          VARCHAR(10)    NOT NULL DEFAULT 'acik',
    odeme_turu     VARCHAR(10),
    indirim_yuzde  NUMERIC(4,1)   NOT NULL DEFAULT 0,
    toplam_tutar   NUMERIC(10,2)  NOT NULL DEFAULT 0,
    odenen_tutar   NUMERIC(10,2)  GENERATED ALWAYS AS
                   (ROUND(toplam_tutar * (100 - indirim_yuzde) / 100, 2)) STORED,
    CONSTRAINT fk_siparis_masa     FOREIGN KEY (masa_id)     REFERENCES masa (masa_id)         ON DELETE RESTRICT,
    CONSTRAINT fk_siparis_personel FOREIGN KEY (personel_id) REFERENCES personel (personel_id) ON DELETE RESTRICT,
    CONSTRAINT fk_siparis_musteri  FOREIGN KEY (musteri_id)  REFERENCES musteri (musteri_id)   ON DELETE SET NULL,
    CONSTRAINT chk_siparis_kisi    CHECK (kisi_sayisi BETWEEN 1 AND 12),
    CONSTRAINT chk_siparis_durum   CHECK (durum IN ('acik', 'odendi', 'iptal')),
    CONSTRAINT chk_siparis_odeme   CHECK (odeme_turu IN ('nakit', 'kart')),
    CONSTRAINT chk_siparis_indirim CHECK (indirim_yuzde BETWEEN 0 AND 50),
    CONSTRAINT chk_siparis_toplam  CHECK (toplam_tutar >= 0),
    CONSTRAINT chk_siparis_kapanis CHECK (kapanis IS NULL OR kapanis >= acilis),
    -- ödenen siparişin ödeme türü olmalı ve boş olmamalı
    CONSTRAINT chk_siparis_odendi  CHECK (durum <> 'odendi' OR (odeme_turu IS NOT NULL AND toplam_tutar > 0))
);


-- ---------------------------------------------------------------------
-- siparis_kalemi: siparişteki ürünler (mutfağa giden satırlar)
-- Sipariş silinirse kalemleri de silinir (CASCADE); siparişte geçen ürün
-- menüden silinemez (RESTRICT) — pasifleştirilir.
-- ---------------------------------------------------------------------
CREATE TABLE siparis_kalemi (
    kalem_id     SERIAL        PRIMARY KEY,
    siparis_id   INTEGER       NOT NULL,
    urun_id      INTEGER       NOT NULL,
    adet         SMALLINT      NOT NULL,
    birim_fiyat  NUMERIC(8,2)  NOT NULL,          -- trigger menüden kopyalar
    aciklama     VARCHAR(100),
    durum        VARCHAR(15)   NOT NULL DEFAULT 'bekliyor',
    eklenme      TIMESTAMP     NOT NULL DEFAULT now(),
    CONSTRAINT fk_kalem_siparis FOREIGN KEY (siparis_id) REFERENCES siparis (siparis_id) ON DELETE CASCADE,
    CONSTRAINT fk_kalem_urun    FOREIGN KEY (urun_id)    REFERENCES urun (urun_id)       ON DELETE RESTRICT,
    CONSTRAINT chk_kalem_adet   CHECK (adet BETWEEN 1 AND 20),                            -- sayı kısıtı
    CONSTRAINT chk_kalem_fiyat  CHECK (birim_fiyat > 0),
    CONSTRAINT chk_kalem_durum  CHECK (durum IN ('bekliyor', 'hazirlaniyor', 'hazir', 'servis'))
);


-- ---------------------------------------------------------------------
-- rezervasyon: müşterinin belirli bir saat için masa ayırtması
-- ---------------------------------------------------------------------
CREATE TABLE rezervasyon (
    rezervasyon_id  SERIAL        PRIMARY KEY,
    masa_id         INTEGER       NOT NULL,
    musteri_id      INTEGER       NOT NULL,
    zaman           TIMESTAMP     NOT NULL,
    kisi_sayisi     SMALLINT      NOT NULL,
    durum           VARCHAR(10)   NOT NULL DEFAULT 'aktif',
    aciklama        VARCHAR(120),
    olusturma       TIMESTAMP     NOT NULL DEFAULT now(),
    CONSTRAINT fk_rez_masa    FOREIGN KEY (masa_id)    REFERENCES masa (masa_id)       ON DELETE CASCADE,
    CONSTRAINT fk_rez_musteri FOREIGN KEY (musteri_id) REFERENCES musteri (musteri_id) ON DELETE CASCADE,
    CONSTRAINT chk_rez_kisi   CHECK (kisi_sayisi BETWEEN 1 AND 12),
    CONSTRAINT chk_rez_durum  CHECK (durum IN ('aktif', 'geldi', 'iptal'))
);


-- ---------------------------------------------------------------------
-- islem_log: trigger'ların yazdığı olay geçmişi (Yönetim ekranında)
-- ---------------------------------------------------------------------
CREATE TABLE islem_log (
    log_id     SERIAL       PRIMARY KEY,
    zaman      TIMESTAMP    NOT NULL DEFAULT now(),
    tablo      VARCHAR(30)  NOT NULL,
    olay       VARCHAR(10)  NOT NULL,
    kullanici  VARCHAR(30),
    mesaj      TEXT         NOT NULL
);

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 02_indexes.sql

-- =====================================================================
-- TableFlow · 02_indexes.sql  (madde 7)
-- =====================================================================

-- Rezervasyon ekranındaki müşteri araması bu iki index üzerinden çalışır.
-- telefon UNIQUE kısıtının kendi index'i varsayılan collation ile kurulur ve
-- LIKE '0532%' gibi önek aramasında kullanılamaz; text_pattern_ops bunu sağlar.
CREATE INDEX idx_musteri_telefon ON musteri (telefon text_pattern_ops);

-- İsimle önek araması: WHERE lower(ad_soyad) LIKE 'ayşe%'  (ifade index'i)
CREATE INDEX idx_musteri_ad ON musteri (lower(ad_soyad) text_pattern_ops);

-- Raporlar tarih aralığına göre sipariş süzer
CREATE INDEX idx_siparis_acilis ON siparis (acilis);

-- Sipariş detayı / toplam hesabı kalemleri sipariş no ile okur
CREATE INDEX idx_kalem_siparis ON siparis_kalemi (siparis_id);

-- Rezervasyon çakışma kontrolü masa + zaman ile arar
CREATE INDEX idx_rezervasyon_masa_zaman ON rezervasyon (masa_id, zaman);

-- İş kuralı: bir masada aynı anda yalnız bir açık sipariş olabilir (partial unique index)
CREATE UNIQUE INDEX uq_masa_acik_siparis ON siparis (masa_id) WHERE durum = 'acik';

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 03_views.sql

-- =====================================================================
-- TableFlow · 03_views.sql  (madde 6)
-- =====================================================================

-- ---------------------------------------------------------------------
-- v_masa_durumu: Masalar ekranının (ana ekran) kaynağı.
-- Her masa için açık sipariş, garson, tutar, mutfaktaki kalem sayıları ve
-- bugünkü sıradaki rezervasyon. Görünen durum: açık sipariş → dolu,
-- 2 saat içinde aktif rezervasyon → rezerve, aksi halde boş.
-- ---------------------------------------------------------------------
CREATE VIEW v_masa_durumu AS
SELECT m.masa_id,
       m.masa_no,
       m.bolge,
       m.kapasite,
       CASE
           WHEN s.siparis_id IS NOT NULL                      THEN 'dolu'
           WHEN r.zaman IS NOT NULL
            AND r.zaman <= now() + INTERVAL '2 hours'         THEN 'rezerve'
           ELSE 'bos'
       END                                                    AS durum,
       s.siparis_id,
       s.acilis,
       s.kisi_sayisi,
       s.toplam_tutar,
       p.ad_soyad                                             AS garson,
       (SELECT COUNT(*) FROM siparis_kalemi k
         WHERE k.siparis_id = s.siparis_id
           AND k.durum IN ('bekliyor', 'hazirlaniyor'))       AS mutfakta_kalem,
       (SELECT COUNT(*) FROM siparis_kalemi k
         WHERE k.siparis_id = s.siparis_id
           AND k.durum = 'hazir')                             AS hazir_kalem,
       r.rezervasyon_id                                       AS rez_id,
       r.zaman                                                AS rez_zaman,
       r.kisi_sayisi                                          AS rez_kisi,
       r.musteri_id                                           AS rez_musteri_id,
       mu.ad_soyad                                            AS rez_musteri
FROM masa m
LEFT JOIN siparis  s ON s.masa_id = m.masa_id AND s.durum = 'acik'
LEFT JOIN personel p ON p.personel_id = s.personel_id
LEFT JOIN LATERAL (
        SELECT rz.rezervasyon_id, rz.zaman, rz.kisi_sayisi, rz.musteri_id
        FROM rezervasyon rz
        WHERE rz.masa_id = m.masa_id
          AND rz.durum = 'aktif'
          AND rz.zaman >= now() - INTERVAL '30 minutes'
          AND rz.zaman::date = CURRENT_DATE
        ORDER BY rz.zaman
        LIMIT 1
     ) r ON TRUE
LEFT JOIN musteri mu ON mu.musteri_id = r.musteri_id;


-- ---------------------------------------------------------------------
-- v_mutfak_kuyrugu: Mutfak ekranı. Açık siparişlerdeki henüz servis
-- edilmemiş kalemler, bekleme süresi ve gecikme bayrağı.
-- ---------------------------------------------------------------------
CREATE VIEW v_mutfak_kuyrugu AS
SELECT k.kalem_id,
       k.siparis_id,
       m.masa_no,
       u.ad                                                   AS urun,
       c.ad                                                   AS kategori,
       k.adet,
       k.aciklama,
       k.durum,
       k.eklenme,
       (EXTRACT(EPOCH FROM now() - k.eklenme) / 60)::int      AS bekleme_dk,
       u.hazirlama_dk,
       (now() - k.eklenme) > make_interval(mins => u.hazirlama_dk) AS gecikti,
       p.ad_soyad                                             AS garson
FROM siparis_kalemi k
JOIN siparis  s ON s.siparis_id  = k.siparis_id
JOIN masa     m ON m.masa_id     = s.masa_id
JOIN urun     u ON u.urun_id     = k.urun_id
JOIN kategori c ON c.kategori_id = u.kategori_id
JOIN personel p ON p.personel_id = s.personel_id
WHERE s.durum = 'acik'
  AND k.durum IN ('bekliyor', 'hazirlaniyor', 'hazir');


-- ---------------------------------------------------------------------
-- v_rezervasyon_detay: rezervasyon + müşteri + masa bilgisi
-- ---------------------------------------------------------------------
CREATE VIEW v_rezervasyon_detay AS
SELECT r.rezervasyon_id,
       r.zaman,
       r.kisi_sayisi,
       r.durum,
       r.aciklama,
       r.musteri_id,
       mu.ad_soyad,
       mu.telefon,
       r.masa_id,
       m.masa_no,
       m.bolge,
       m.kapasite
FROM rezervasyon r
JOIN musteri mu ON mu.musteri_id = r.musteri_id
JOIN masa    m  ON m.masa_id     = r.masa_id;

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 04_functions.sql

-- =====================================================================
-- TableFlow · 04_functions.sql  (madde 11)
-- Arayüzden parametre alan fonksiyonlar + yardımcı fonksiyonlar.
--   fn_musait_masalar   : kişi sayısı / saat / bölgeye göre uygun masalar
--   fn_adisyon          : CURSOR + RECORD + CREATE TYPE ile hesap fişi
--   fn_en_cok_satanlar  : parametreli CURSOR + RECORD ile satış sıralaması
--   fn_gunluk_ciro      : seçilen günün kategori bazında cirosu (ROLLUP)
-- =====================================================================


-- ---------------------------------------------------------------------
-- Adisyon satırı için kullanıcı tanımlı tip (CREATE TYPE)
-- ---------------------------------------------------------------------
CREATE TYPE adisyon_satiri AS (
    sira         INTEGER,
    aciklama     VARCHAR(80),
    adet         INTEGER,
    birim_fiyat  NUMERIC(10,2),
    tutar        NUMERIC(10,2),
    satir_turu   VARCHAR(12)      -- kalem | ara_toplam | indirim | kdv | toplam
);


-- ---------------------------------------------------------------------
-- fn_giris: kullanıcı adı + şifre doğrulama. Şifre özeti veritabanından
-- hiç çıkmaz; SECURITY DEFINER olduğu için uygulama rolü personel
-- tablosunu doğrudan okuyamasa da girişi yapabilir.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_giris(p_kullanici VARCHAR, p_sifre TEXT)
RETURNS TABLE (personel_id INTEGER, ad_soyad VARCHAR, rol VARCHAR)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT p.personel_id, p.ad_soyad, p.rol
    FROM personel p
    WHERE p.kullanici_adi = p_kullanici
      AND p.aktif
      AND p.sifre_hash = crypt(p_sifre, p.sifre_hash);
$$;


-- ---------------------------------------------------------------------
-- fn_log_yaz: trigger'lar için ortak bildirim. islem_log'a yazar ve
-- RAISE NOTICE ile mesajı istemciye (arayüze) gönderir.
-- Uygulama her işlemde SET LOCAL tableflow.kullanici = '<kullanıcı>' yapar.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_log_yaz(p_tablo VARCHAR, p_olay VARCHAR, p_mesaj TEXT)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO islem_log (tablo, olay, kullanici, mesaj)
    VALUES (p_tablo, p_olay,
            COALESCE(NULLIF(current_setting('tableflow.kullanici', TRUE), ''), session_user),
            p_mesaj);
    RAISE NOTICE '%', p_mesaj;
END;
$$;


-- ---------------------------------------------------------------------
-- fn_masa_durum_hesapla: masanın olması gereken durumu.
-- açık sipariş → dolu | 30 dk önce – 2 saat sonra arası aktif rezervasyon → rezerve | boş
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_masa_durum_hesapla(p_masa_id INTEGER)
RETURNS VARCHAR
LANGUAGE plpgsql STABLE
AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM siparis
               WHERE masa_id = p_masa_id AND durum = 'acik') THEN
        RETURN 'dolu';
    ELSIF EXISTS (SELECT 1 FROM rezervasyon
                  WHERE masa_id = p_masa_id
                    AND durum = 'aktif'
                    AND zaman BETWEEN now() - INTERVAL '30 minutes'
                                  AND now() + INTERVAL '2 hours') THEN
        RETURN 'rezerve';
    END IF;
    RETURN 'bos';
END;
$$;


-- ---------------------------------------------------------------------
-- FONKSİYON 1 · fn_musait_masalar(kişi, zaman, bölge)
-- Rezervasyon formu: kapasitesi yeten, o saatin ±2 saatinde aktif
-- rezervasyonu olmayan masaları en az boş koltuk bırakandan başlayarak verir.
-- Yakın bir saat (2 saat içi) sorulursa şu an dolu olan masalar da elenir.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_musait_masalar(p_kisi INTEGER,
                                  p_zaman TIMESTAMP,
                                  p_bolge VARCHAR DEFAULT NULL)
RETURNS TABLE (masa_id INTEGER, masa_no SMALLINT, bolge VARCHAR,
               kapasite SMALLINT, bos_koltuk INTEGER)
LANGUAGE plpgsql STABLE
AS $$
#variable_conflict use_column
BEGIN
    IF p_kisi IS NULL OR p_kisi < 1 OR p_kisi > 12 THEN
        RAISE EXCEPTION 'Kişi sayısı 1 ile 12 arasında olmalı (girilen: %)', p_kisi;
    END IF;
    IF p_zaman < now() - INTERVAL '15 minutes' THEN
        RAISE EXCEPTION 'Geçmiş bir saat için masa aranamaz (%)', to_char(p_zaman, 'DD.MM.YYYY HH24:MI');
    END IF;

    RETURN QUERY
    SELECT m.masa_id, m.masa_no, m.bolge, m.kapasite,
           (m.kapasite - p_kisi)::INTEGER
    FROM masa m
    WHERE m.kapasite >= p_kisi
      AND (p_bolge IS NULL OR p_bolge = '' OR m.bolge = p_bolge)
      AND NOT EXISTS (SELECT 1 FROM rezervasyon r
                      WHERE r.masa_id = m.masa_id
                        AND r.durum = 'aktif'
                        AND r.zaman > p_zaman - INTERVAL '2 hours'
                        AND r.zaman < p_zaman + INTERVAL '2 hours')
      AND NOT (p_zaman < now() + INTERVAL '2 hours'
               AND EXISTS (SELECT 1 FROM siparis s
                           WHERE s.masa_id = m.masa_id AND s.durum = 'acik'))
    ORDER BY m.kapasite - p_kisi, m.masa_no;
END;
$$;


-- ---------------------------------------------------------------------
-- FONKSİYON 2 · fn_adisyon(sipariş no, indirim %)   ← CURSOR + RECORD
-- Siparişin hesap fişini üretir. Kalemleri parametreli bir CURSOR ile
-- OPEN / FETCH / CLOSE yaparak tek tek okur (aynı ürün tek satırda toplanır),
-- her satırı RECORD'a alıp adisyon_satiri tipinde döndürür; sonra ara toplam,
-- indirim, KDV (fiyatlara dahil %10) ve genel toplam satırlarını ekler.
-- p_indirim NULL ise siparişte kayıtlı indirim kullanılır.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_adisyon(p_siparis_id INTEGER, p_indirim NUMERIC DEFAULT NULL)
RETURNS SETOF adisyon_satiri
LANGUAGE plpgsql STABLE
AS $$
DECLARE
    c_kalemler CURSOR (c_siparis INTEGER) FOR
        SELECT u.ad,
               k.birim_fiyat,
               SUM(k.adet)                 AS adet,
               SUM(k.adet * k.birim_fiyat) AS tutar
        FROM siparis_kalemi k
        JOIN urun u ON u.urun_id = k.urun_id
        WHERE k.siparis_id = c_siparis
        GROUP BY u.ad, k.birim_fiyat
        ORDER BY MIN(k.kalem_id);
    v_kalem       RECORD;
    v_siparis     RECORD;
    v_satir       adisyon_satiri;
    v_sira        INTEGER       := 0;
    v_ara_toplam  NUMERIC(10,2) := 0;
    v_genel       NUMERIC(10,2);
    v_indirim     NUMERIC(4,1);
BEGIN
    SELECT s.siparis_id, s.durum, s.indirim_yuzde, m.masa_no
      INTO v_siparis
      FROM siparis s JOIN masa m ON m.masa_id = s.masa_id
     WHERE s.siparis_id = p_siparis_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Sipariş #% bulunamadı', p_siparis_id;
    END IF;

    v_indirim := COALESCE(p_indirim, v_siparis.indirim_yuzde);
    IF v_indirim < 0 OR v_indirim > 50 THEN
        RAISE EXCEPTION 'İndirim %%0 ile %%50 arasında olmalı (girilen: %)', v_indirim;
    END IF;

    OPEN c_kalemler(p_siparis_id);
    LOOP
        FETCH c_kalemler INTO v_kalem;
        EXIT WHEN NOT FOUND;

        v_sira       := v_sira + 1;
        v_ara_toplam := v_ara_toplam + v_kalem.tutar;
        v_satir      := ROW(v_sira, v_kalem.ad, v_kalem.adet,
                            v_kalem.birim_fiyat, v_kalem.tutar, 'kalem');
        RETURN NEXT v_satir;
    END LOOP;
    CLOSE c_kalemler;

    v_satir := ROW(NULL, 'Ara toplam', NULL, NULL, v_ara_toplam, 'ara_toplam');
    RETURN NEXT v_satir;

    v_genel := ROUND(v_ara_toplam * (100 - v_indirim) / 100, 2);
    IF v_indirim > 0 THEN
        v_satir := ROW(NULL, 'İndirim (%' || trim_scale(v_indirim) || ')', NULL, NULL,
                       v_genel - v_ara_toplam, 'indirim');
        RETURN NEXT v_satir;
    END IF;

    v_satir := ROW(NULL, 'KDV (%10, fiyatlara dahil)', NULL, NULL,
                   ROUND(v_genel * 10 / 110, 2), 'kdv');
    RETURN NEXT v_satir;

    v_satir := ROW(NULL, 'GENEL TOPLAM', NULL, NULL, v_genel, 'toplam');
    RETURN NEXT v_satir;
    RETURN;
END;
$$;


-- ---------------------------------------------------------------------
-- FONKSİYON 3 · fn_en_cok_satanlar(başlangıç, bitiş, limit)  ← CURSOR + RECORD
-- Tarih aralığında ödenmiş siparişlerden ürün bazında satış sıralaması.
-- Parametreli CURSOR'u FOR ... IN cursor(...) LOOP ile dolaşır, her RECORD
-- için sıra no, ciro payı ve kümülatif payı (Pareto / ABC analizi) hesaplar.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_en_cok_satanlar(p_bas DATE, p_bit DATE, p_limit INTEGER DEFAULT 10)
RETURNS TABLE (sira INTEGER, urun_adi VARCHAR, kategori_adi VARCHAR,
               toplam_adet BIGINT, ciro NUMERIC, pay_yuzde NUMERIC,
               kumulatif_yuzde NUMERIC)
LANGUAGE plpgsql STABLE
AS $$
DECLARE
    c_satislar CURSOR (c_bas DATE, c_bit DATE) FOR
        SELECT u.ad                        AS u_ad,
               kt.ad                       AS kt_ad,
               SUM(k.adet)                 AS adet,
               SUM(k.adet * k.birim_fiyat) AS tutar
        FROM siparis_kalemi k
        JOIN siparis  s  ON s.siparis_id   = k.siparis_id
        JOIN urun     u  ON u.urun_id      = k.urun_id
        JOIN kategori kt ON kt.kategori_id = u.kategori_id
        WHERE s.durum = 'odendi'
          AND s.acilis >= c_bas
          AND s.acilis <  c_bit + 1
        GROUP BY u.ad, kt.ad
        ORDER BY adet DESC, tutar DESC;
    v_rec    RECORD;
    v_genel  NUMERIC := 0;
    v_kum    NUMERIC := 0;
    v_sira   INTEGER := 0;
BEGIN
    IF p_bas IS NULL OR p_bit IS NULL OR p_bit < p_bas THEN
        RAISE EXCEPTION 'Geçersiz tarih aralığı: % – %', p_bas, p_bit;
    END IF;
    IF p_limit IS NULL OR p_limit < 1 OR p_limit > 50 THEN
        RAISE EXCEPTION 'Listelenecek ürün sayısı 1 ile 50 arasında olmalı';
    END IF;

    SELECT COALESCE(SUM(k.adet * k.birim_fiyat), 0)
      INTO v_genel
      FROM siparis_kalemi k
      JOIN siparis s ON s.siparis_id = k.siparis_id
     WHERE s.durum = 'odendi' AND s.acilis >= p_bas AND s.acilis < p_bit + 1;

    IF v_genel = 0 THEN
        RAISE NOTICE '% – % arasında ödenmiş sipariş yok', p_bas, p_bit;
        RETURN;
    END IF;

    FOR v_rec IN c_satislar(p_bas, p_bit) LOOP
        v_sira := v_sira + 1;
        EXIT WHEN v_sira > p_limit;
        v_kum := v_kum + v_rec.tutar;

        sira            := v_sira;
        urun_adi        := v_rec.u_ad;
        kategori_adi    := v_rec.kt_ad;
        toplam_adet     := v_rec.adet;
        ciro            := v_rec.tutar;
        pay_yuzde       := ROUND(100 * v_rec.tutar / v_genel, 1);
        kumulatif_yuzde := ROUND(100 * v_kum / v_genel, 1);
        RETURN NEXT;
    END LOOP;
END;
$$;


-- ---------------------------------------------------------------------
-- FONKSİYON 4 · fn_gunluk_ciro(tarih)
-- Seçilen günün ödenmiş siparişlerini kategori bazında özetler;
-- GROUP BY ROLLUP son satıra genel TOPLAM ekler.
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_gunluk_ciro(p_tarih DATE)
RETURNS TABLE (kategori_adi VARCHAR, siparis_sayisi BIGINT,
               satilan_adet BIGINT, brut_ciro NUMERIC)
LANGUAGE sql STABLE
AS $$
    SELECT COALESCE(kt.ad, 'TOPLAM')::VARCHAR,
           COUNT(DISTINCT s.siparis_id),
           SUM(k.adet),
           SUM(k.adet * k.birim_fiyat)
    FROM siparis s
    JOIN siparis_kalemi k  ON k.siparis_id   = s.siparis_id
    JOIN urun           u  ON u.urun_id      = k.urun_id
    JOIN kategori       kt ON kt.kategori_id = u.kategori_id
    WHERE s.durum = 'odendi'
      AND s.acilis >= p_tarih
      AND s.acilis <  p_tarih + 1
    GROUP BY ROLLUP (kt.ad)
    ORDER BY GROUPING(kt.ad), SUM(k.adet * k.birim_fiyat) DESC;
$$;

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 05_triggers.sql

-- =====================================================================
-- TableFlow · 05_triggers.sql  (madde 12)
-- Her trigger fn_log_yaz ile RAISE NOTICE gönderir; uygulama bu NOTICE'ları
-- yakalayıp ekranda "⚡ Trigger" bildirimi olarak gösterir. Engelleyen
-- kurallar RAISE EXCEPTION ile işlemi geri alır, mesaj yine arayüze düşer.
-- Fonksiyonlar SECURITY DEFINER: garson/mutfak rolü masa veya log tablosuna
-- doğrudan yazamasa da trigger yazabilir (sahibi 06_roles.sql'de tf_admin).
--
--   trg_kalem_kontrol      BEFORE INSERT/UPDATE/DELETE  siparis_kalemi
--   trg_kalem_toplam       AFTER  INSERT/DELETE/UPDATE OF adet  siparis_kalemi
--   trg_kalem_durum        AFTER  UPDATE OF durum  siparis_kalemi
--   trg_siparis_masa       AFTER  INSERT/UPDATE OF durum  siparis
--   trg_rezervasyon_kontrol BEFORE INSERT/UPDATE  rezervasyon
--   trg_rezervasyon_masa   AFTER  INSERT/UPDATE OF durum, zaman, masa_id  rezervasyon
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1) Sipariş kalemi kuralları (BEFORE)
--    - kapalı siparişin kalemleri değiştirilemez
--    - pasif ürün sipariş edilemez, birim fiyat menüden kopyalanır
--    - mutfak başladıktan sonra adet değişmez; hazır/servis edilen silinmez
--    - kalem durumu geri gidemez (bekliyor → hazırlanıyor → hazır → servis)
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_kalem_kontrol()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_sid            INTEGER;
    v_siparis_durum  VARCHAR;
    v_urun           RECORD;
    v_sira           TEXT[] := ARRAY['bekliyor', 'hazirlaniyor', 'hazir', 'servis'];
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_sid := OLD.siparis_id;
    ELSE
        v_sid := NEW.siparis_id;
    END IF;

    SELECT durum INTO v_siparis_durum FROM siparis WHERE siparis_id = v_sid;
    -- (sipariş tamamen siliniyorsa CASCADE sırasında satır bulunmaz, kural atlanır)
    IF FOUND AND v_siparis_durum <> 'acik' THEN
        RAISE EXCEPTION 'Sipariş #% kapalı (%), kalemleri değiştirilemez', v_sid, v_siparis_durum;
    END IF;

    IF TG_OP = 'DELETE' THEN
        IF FOUND AND OLD.durum IN ('hazir', 'servis') THEN
            SELECT ad INTO v_urun FROM urun WHERE urun_id = OLD.urun_id;
            RAISE EXCEPTION '"%" mutfakta hazırlandı (%), siparişten silinemez', v_urun.ad, OLD.durum;
        END IF;
        RETURN OLD;
    END IF;

    IF TG_OP = 'INSERT' THEN
        SELECT ad, fiyat, aktif INTO v_urun FROM urun WHERE urun_id = NEW.urun_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Ürün % bulunamadı', NEW.urun_id;
        END IF;
        IF NOT v_urun.aktif THEN
            RAISE EXCEPTION '"%" şu an menüde yok (pasif ürün), sipariş edilemez', v_urun.ad;
        END IF;
        NEW.birim_fiyat := v_urun.fiyat;     -- fiyatı istemci değil menü belirler
        NEW.durum       := 'bekliyor';
        NEW.eklenme     := now();
        RETURN NEW;
    END IF;

    -- UPDATE
    NEW.urun_id     := OLD.urun_id;          -- ürün ve fiyat sonradan değişmez
    NEW.birim_fiyat := OLD.birim_fiyat;
    IF NEW.adet <> OLD.adet AND OLD.durum <> 'bekliyor' THEN
        SELECT ad INTO v_urun FROM urun WHERE urun_id = OLD.urun_id;
        RAISE EXCEPTION 'Mutfak "%" hazırlamaya başladı, adet artık değiştirilemez', v_urun.ad;
    END IF;
    IF array_position(v_sira, NEW.durum::TEXT) < array_position(v_sira, OLD.durum::TEXT) THEN
        RAISE EXCEPTION 'Kalem durumu geri alınamaz (% → %)', OLD.durum, NEW.durum;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_kalem_kontrol
BEFORE INSERT OR UPDATE OR DELETE ON siparis_kalemi
FOR EACH ROW EXECUTE PROCEDURE trg_fn_kalem_kontrol();


-- ---------------------------------------------------------------------
-- 2) Sipariş toplamını güncel tut (AFTER)
--    Kalem eklenince / adedi değişince / silinince siparis.toplam_tutar
--    yeniden hesaplanır ve yeni toplam arayüze bildirilir.
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_kalem_toplam()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_sid     INTEGER;
    v_toplam  NUMERIC(10,2);
    v_masa    SMALLINT;
    v_urun    VARCHAR;
    v_mesaj   TEXT;
BEGIN
    IF TG_OP = 'DELETE' THEN
        v_sid := OLD.siparis_id;
        SELECT ad INTO v_urun FROM urun WHERE urun_id = OLD.urun_id;
    ELSE
        v_sid := NEW.siparis_id;
        SELECT ad INTO v_urun FROM urun WHERE urun_id = NEW.urun_id;
    END IF;

    UPDATE siparis
       SET toplam_tutar = (SELECT COALESCE(SUM(adet * birim_fiyat), 0)
                             FROM siparis_kalemi WHERE siparis_id = v_sid)
     WHERE siparis_id = v_sid
    RETURNING toplam_tutar INTO v_toplam;

    IF NOT FOUND THEN           -- sipariş silinirken CASCADE ile gelen silme
        RETURN NULL;
    END IF;

    SELECT m.masa_no INTO v_masa
      FROM siparis s JOIN masa m ON m.masa_id = s.masa_id
     WHERE s.siparis_id = v_sid;

    IF TG_OP = 'INSERT' THEN
        v_mesaj := format('Masa %s: %s x %s mutfağa iletildi. Sipariş #%s toplamı %s ₺ oldu.',
                          v_masa, NEW.adet, v_urun, v_sid, v_toplam);
    ELSIF TG_OP = 'UPDATE' THEN
        v_mesaj := format('Masa %s: %s adedi %s → %s yapıldı. Sipariş #%s toplamı %s ₺.',
                          v_masa, v_urun, OLD.adet, NEW.adet, v_sid, v_toplam);
    ELSE
        v_mesaj := format('Masa %s: %s x %s siparişten çıkarıldı. Sipariş #%s toplamı %s ₺.',
                          v_masa, OLD.adet, v_urun, v_sid, v_toplam);
    END IF;

    PERFORM fn_log_yaz('siparis_kalemi', TG_OP, v_mesaj);
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_kalem_toplam
AFTER INSERT OR DELETE OR UPDATE OF adet ON siparis_kalemi
FOR EACH ROW EXECUTE PROCEDURE trg_fn_kalem_toplam();


-- ---------------------------------------------------------------------
-- 3) Mutfak durum bildirimi (AFTER UPDATE OF durum)
--    Siparişin son kalemi de hazır olunca "servise hazır" mesajı verir.
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_kalem_durum()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_masa   SMALLINT;
    v_urun   VARCHAR;
    v_kalan  INTEGER;
    v_mesaj  TEXT;
BEGIN
    SELECT m.masa_no INTO v_masa
      FROM siparis s JOIN masa m ON m.masa_id = s.masa_id
     WHERE s.siparis_id = NEW.siparis_id;
    SELECT ad INTO v_urun FROM urun WHERE urun_id = NEW.urun_id;

    IF NEW.durum = 'hazirlaniyor' THEN
        v_mesaj := format('Mutfak "%s" (Masa %s) hazırlamaya başladı.', v_urun, v_masa);
    ELSIF NEW.durum = 'hazir' THEN
        SELECT COUNT(*) INTO v_kalan
          FROM siparis_kalemi
         WHERE siparis_id = NEW.siparis_id
           AND durum IN ('bekliyor', 'hazirlaniyor');
        IF v_kalan = 0 THEN
            v_mesaj := format('Masa %s: sipariş #%s tamamen hazır, servis edilebilir.', v_masa, NEW.siparis_id);
        ELSE
            v_mesaj := format('Masa %s: %s x %s hazır (%s kalem daha hazırlanıyor).',
                              v_masa, NEW.adet, v_urun, v_kalan);
        END IF;
    ELSE
        v_mesaj := format('Masa %s: %s x %s servis edildi.', v_masa, NEW.adet, v_urun);
    END IF;

    PERFORM fn_log_yaz('siparis_kalemi', 'DURUM', v_mesaj);
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_kalem_durum
AFTER UPDATE OF durum ON siparis_kalemi
FOR EACH ROW
WHEN (OLD.durum IS DISTINCT FROM NEW.durum)
EXECUTE PROCEDURE trg_fn_kalem_durum();


-- ---------------------------------------------------------------------
-- 4) Sipariş ↔ masa durumu (AFTER INSERT / UPDATE OF durum)
--    - sipariş açılınca masa 'dolu'; müşterinin yakın rezervasyonu 'geldi' olur;
--      kişi sayısı kapasiteyi aşıyorsa veya başka birinin rezervasyonu yakınsa uyarır
--    - ödenince / iptal edilince masa 'bos' (ya da yakın rezervasyon varsa 'rezerve')
--    - kapanmış sipariş yeniden açılamaz
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_siparis_masa()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_masa       RECORD;
    v_yeni       VARCHAR;
    v_n          INTEGER := 0;
    v_rez        RECORD;
    v_mesaj      TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE masa SET durum = 'dolu'
         WHERE masa_id = NEW.masa_id
        RETURNING masa_no, kapasite INTO v_masa;

        IF NEW.musteri_id IS NOT NULL THEN
            UPDATE rezervasyon SET durum = 'geldi'
             WHERE masa_id = NEW.masa_id
               AND musteri_id = NEW.musteri_id
               AND durum = 'aktif'
               AND zaman BETWEEN now() - INTERVAL '2 hours' AND now() + INTERVAL '2 hours';
            GET DIAGNOSTICS v_n = ROW_COUNT;
        END IF;

        v_mesaj := format('Sipariş #%s açıldı, Masa %s dolu olarak işaretlendi.', NEW.siparis_id, v_masa.masa_no);
        IF v_n > 0 THEN
            v_mesaj := v_mesaj || ' Müşterinin rezervasyonu "geldi" yapıldı.';
        END IF;
        IF NEW.kisi_sayisi > v_masa.kapasite THEN
            v_mesaj := v_mesaj || format(' Dikkat: masa %s kişilik, %s kişi oturuyor.', v_masa.kapasite, NEW.kisi_sayisi);
        END IF;

        SELECT r.zaman, mu.ad_soyad INTO v_rez
          FROM rezervasyon r JOIN musteri mu ON mu.musteri_id = r.musteri_id
         WHERE r.masa_id = NEW.masa_id AND r.durum = 'aktif'
           AND r.zaman BETWEEN now() AND now() + INTERVAL '2 hours'
         ORDER BY r.zaman LIMIT 1;
        IF FOUND THEN
            v_mesaj := v_mesaj || format(' Dikkat: %s için %s adına rezervasyon var.',
                                         to_char(v_rez.zaman, 'HH24:MI'), v_rez.ad_soyad);
        END IF;

        PERFORM fn_log_yaz('siparis', TG_OP, v_mesaj);
        RETURN NULL;
    END IF;

    -- UPDATE OF durum
    IF NEW.durum = OLD.durum THEN
        RETURN NULL;
    END IF;
    IF OLD.durum <> 'acik' THEN
        RAISE EXCEPTION 'Sipariş #% zaten kapalı (%), durumu değiştirilemez', OLD.siparis_id, OLD.durum;
    END IF;

    v_yeni := fn_masa_durum_hesapla(NEW.masa_id);
    UPDATE masa SET durum = v_yeni
     WHERE masa_id = NEW.masa_id
    RETURNING masa_no, kapasite INTO v_masa;

    IF NEW.durum = 'odendi' THEN
        v_mesaj := format('Sipariş #%s %s ile ödendi: %s ₺. Masa %s %s.',
                          NEW.siparis_id, NEW.odeme_turu, NEW.odenen_tutar, v_masa.masa_no,
                          CASE v_yeni WHEN 'rezerve' THEN 'yaklaşan rezervasyon için rezerve edildi'
                                      ELSE 'boşaltıldı' END);
    ELSE
        v_mesaj := format('Sipariş #%s iptal edildi. Masa %s %s.',
                          NEW.siparis_id, v_masa.masa_no,
                          CASE v_yeni WHEN 'rezerve' THEN 'rezerve durumuna geçti' ELSE 'boşaltıldı' END);
    END IF;

    PERFORM fn_log_yaz('siparis', TG_OP, v_mesaj);
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_siparis_masa
AFTER INSERT OR UPDATE OF durum ON siparis
FOR EACH ROW EXECUTE PROCEDURE trg_fn_siparis_masa();


-- ---------------------------------------------------------------------
-- 5) Rezervasyon kuralları (BEFORE INSERT / UPDATE)
--    - geçmiş saate ve 11:00 – 22:00 dışına rezervasyon yok
--    - kişi sayısı masa kapasitesini aşamaz
--    - aynı masada ±2 saat içinde başka aktif rezervasyon olamaz
--    - iptal / gelmiş rezervasyon yeniden aktif yapılamaz
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_rezervasyon_kontrol()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_masa     RECORD;
    v_cakisan  RECORD;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF OLD.durum <> 'aktif' AND NEW.durum = 'aktif' THEN
            RAISE EXCEPTION 'Rezervasyon #% "%" durumunda, yeniden aktif yapılamaz', OLD.rezervasyon_id, OLD.durum;
        END IF;
        IF NEW.durum <> 'aktif'
           OR (NEW.masa_id = OLD.masa_id AND NEW.zaman = OLD.zaman AND NEW.kisi_sayisi = OLD.kisi_sayisi) THEN
            RETURN NEW;          -- iptal / geldi / yalnız açıklama değişikliği
        END IF;
    END IF;

    IF NEW.durum <> 'aktif' THEN
        RETURN NEW;
    END IF;

    SELECT masa_no, kapasite INTO v_masa FROM masa WHERE masa_id = NEW.masa_id;

    IF NEW.zaman < now() THEN
        RAISE EXCEPTION 'Geçmiş bir saate rezervasyon yapılamaz (%)', to_char(NEW.zaman, 'DD.MM.YYYY HH24:MI');
    END IF;
    IF NEW.zaman::TIME < TIME '11:00' OR NEW.zaman::TIME > TIME '22:00' THEN
        RAISE EXCEPTION 'Rezervasyon saati 11:00 – 22:00 arasında olmalı (girilen: %)', to_char(NEW.zaman, 'HH24:MI');
    END IF;
    IF NEW.kisi_sayisi > v_masa.kapasite THEN
        RAISE EXCEPTION 'Masa % en fazla % kişilik; % kişilik rezervasyon yapılamaz',
                        v_masa.masa_no, v_masa.kapasite, NEW.kisi_sayisi;
    END IF;

    SELECT r.rezervasyon_id, r.zaman, mu.ad_soyad INTO v_cakisan
      FROM rezervasyon r JOIN musteri mu ON mu.musteri_id = r.musteri_id
     WHERE r.masa_id = NEW.masa_id
       AND r.durum = 'aktif'
       AND r.rezervasyon_id <> NEW.rezervasyon_id
       AND r.zaman > NEW.zaman - INTERVAL '2 hours'
       AND r.zaman < NEW.zaman + INTERVAL '2 hours'
     ORDER BY r.zaman
     LIMIT 1;
    IF FOUND THEN
        RAISE EXCEPTION 'Masa % için % saatinde % adına rezervasyon var (aynı masaya 2 saat arayla rezervasyon alınır)',
                        v_masa.masa_no, to_char(v_cakisan.zaman, 'DD.MM HH24:MI'), v_cakisan.ad_soyad;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_rezervasyon_kontrol
BEFORE INSERT OR UPDATE ON rezervasyon
FOR EACH ROW EXECUTE PROCEDURE trg_fn_rezervasyon_kontrol();


-- ---------------------------------------------------------------------
-- 6) Rezervasyon → masa durumu (AFTER)
--    Yakın saatli rezervasyon masayı 'rezerve' yapar; iptalde masa açılır.
-- ---------------------------------------------------------------------
CREATE FUNCTION trg_fn_rezervasyon_masa()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_yeni   VARCHAR;
    v_masa   SMALLINT;
    v_mesaj  TEXT;
BEGIN
    v_yeni := fn_masa_durum_hesapla(NEW.masa_id);
    UPDATE masa SET durum = v_yeni WHERE masa_id = NEW.masa_id
    RETURNING masa_no INTO v_masa;

    IF TG_OP = 'UPDATE' AND OLD.masa_id <> NEW.masa_id THEN
        UPDATE masa SET durum = fn_masa_durum_hesapla(OLD.masa_id) WHERE masa_id = OLD.masa_id;
    END IF;

    IF TG_OP = 'INSERT' THEN
        v_mesaj := format('Rezervasyon #%s kaydedildi: Masa %s, %s kişi, %s. Masa şu an: %s.',
                          NEW.rezervasyon_id, v_masa, NEW.kisi_sayisi,
                          to_char(NEW.zaman, 'DD.MM.YYYY HH24:MI'), v_yeni);
    ELSIF NEW.durum = 'iptal' AND OLD.durum <> 'iptal' THEN
        v_mesaj := format('Rezervasyon #%s iptal edildi. Masa %s şu an: %s.', NEW.rezervasyon_id, v_masa, v_yeni);
    ELSIF NEW.durum = 'geldi' AND OLD.durum <> 'geldi' THEN
        v_mesaj := format('Rezervasyon #%s: müşteri geldi (Masa %s).', NEW.rezervasyon_id, v_masa);
    ELSE
        v_mesaj := format('Rezervasyon #%s güncellendi: Masa %s, %s.', NEW.rezervasyon_id, v_masa,
                          to_char(NEW.zaman, 'DD.MM.YYYY HH24:MI'));
    END IF;

    PERFORM fn_log_yaz('rezervasyon', TG_OP, v_mesaj);
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_rezervasyon_masa
AFTER INSERT OR UPDATE OF durum, zaman, masa_id ON rezervasyon
FOR EACH ROW EXECUTE PROCEDURE trg_fn_rezervasyon_masa();

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 06_roles.sql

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

-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> 07_seed.sql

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
