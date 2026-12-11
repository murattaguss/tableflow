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
