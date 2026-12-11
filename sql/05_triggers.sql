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
