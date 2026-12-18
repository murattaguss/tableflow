-- müşteri araması (madde 7). LIKE '0532%' için text_pattern_ops gerekli
CREATE INDEX idx_musteri_telefon ON musteri (telefon text_pattern_ops);

-- isimle arama
CREATE INDEX idx_musteri_ad ON musteri (lower(ad_soyad) text_pattern_ops);

CREATE INDEX idx_siparis_acilis ON siparis (acilis);

CREATE INDEX idx_kalem_siparis ON siparis_kalemi (siparis_id);

CREATE INDEX idx_rezervasyon_masa_zaman ON rezervasyon (masa_id, zaman);

-- bir masada aynı anda tek açık sipariş
CREATE UNIQUE INDEX uq_masa_acik_siparis ON siparis (masa_id) WHERE durum = 'acik';
