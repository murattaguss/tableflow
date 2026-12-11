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
