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
