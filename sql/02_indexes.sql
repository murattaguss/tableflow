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
