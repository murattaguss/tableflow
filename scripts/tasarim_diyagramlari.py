"""Ders notasyonuyla tasarım diyagramları: docs/diyagram/*.svg
  er_kitap.svg   ER diyagramı, kitap (Silberschatz) notasyonu (Hafta 9)
  eer_personel.svg  personel uzmanlaşması (Hafta 10, EER)
  sema.svg       ilişkisel şema, yabancı anahtar okları (Hafta 1-2)
Kullanım: python scripts/tasarim_diyagramlari.py"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "diyagram"

MAVI = "#d4ebf7"
STIL = """<style>
 text { font-family: 'Times New Roman', Times, serif; fill: #111; }
 .ad { font-size: 18px; font-style: italic; }
 .at { font-size: 16px; font-style: italic; }
 .rel { font-size: 14.5px; font-style: italic; }
 .kar { font-size: 14.5px; font-style: italic; }
 .not { font-size: 15px; fill: #444; }
 .baslik { font-size: 22px; font-weight: bold; font-family: Helvetica, Arial, sans-serif; fill: #0f3b63; }
 .ince { stroke: #111; stroke-width: 1.2; fill: none; }
</style>
<defs><marker id="ok" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
<path d="M0,1 L10,5 L0,9 z" fill="#111"/></marker></defs>"""


def svg(dosya, w, h, govde):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / dosya).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{STIL}'
        f'<rect width="100%" height="100%" fill="#fff"/>{govde}</svg>', encoding="utf-8")
    print("yazıldı:", OUT / dosya)


# ---------------------------------------------------------------- ER (kitap notasyonu)
# nitelik: "_ad" birincil anahtar (altı çizili), "ad ( )" türetilmiş
VARLIK = {
    "KATEGORI": (40, 80, ["_kategori_id", "ad", "sira"]),
    "URUN": (430, 80, ["_urun_id", "ad", "fiyat", "hazirlama_dk", "aktif"]),
    "SIPARIS_KALEMI": (820, 80, ["_kalem_id", "adet", "birim_fiyat", "aciklama", "durum", "eklenme"]),
    "ISLEM_LOG": (40, 360, ["_log_id", "zaman", "tablo", "olay", "kullanici", "mesaj"]),
    "MASA": (430, 360, ["_masa_id", "masa_no", "kapasite", "bolge", "durum"]),
    "SIPARIS": (820, 360, ["_siparis_id", "kisi_sayisi", "acilis", "kapanis", "durum", "odeme_turu",
                           "indirim_yuzde", "toplam_tutar ( )", "odenen_tutar ( )"]),
    "PERSONEL": (1210, 360, ["_personel_id", "ad_soyad", "kullanici_adi", "sifre_hash", "rol", "telefon",
                             "ise_giris", "aktif"]),
    "REZERVASYON": (430, 690, ["_rezervasyon_id", "zaman", "kisi_sayisi", "durum", "aciklama", "olusturma"]),
    "MUSTERI": (820, 690, ["_musteri_id", "ad_soyad", "telefon", "kayit_tarihi"]),
}
GEN, BAS, SATIR = 200, 27, 20


def kutu(ad, x, y, nitelikler, gen=GEN):
    h = BAS + SATIR * len(nitelikler) + 10
    s = [f'<rect x="{x}" y="{y}" width="{gen}" height="{h}" fill="#fff" stroke="#111"/>',
         f'<rect x="{x}" y="{y}" width="{gen}" height="{BAS}" fill="{MAVI}" stroke="#111"/>',
         f'<text x="{x + gen / 2}" y="{y + 20}" class="ad" text-anchor="middle">{ad}</text>']
    for i, n in enumerate(nitelikler):
        alti = n.startswith("_")
        s.append(f'<text x="{x + 10}" y="{y + BAS + 17 + i * SATIR}" class="at"'
                 f'{" text-decoration=\"underline\"" if alti else ""}>{n.lstrip("_")}</text>')
    return "".join(s), h


def baklava(cx, cy, ad, w=112, h=44):
    return (f'<polygon points="{cx - w / 2},{cy} {cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2}" '
            f'fill="{MAVI}" stroke="#111"/><text x="{cx}" y="{cy + 4}" class="rel" text-anchor="middle">{ad}</text>')


def cizgi(x1, y1, x2, y2, ok=False, tam=False):
    """ok: x2,y2 ucunda 'en fazla bir' oku · tam: çift çizgi (tam katılım)"""
    if tam:
        return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#111" stroke-width="5"/>'
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#fff" stroke-width="1.8"/>')
    m = ' marker-end="url(#ok)"' if ok else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#111" stroke-width="1.2"{m}/>'


def er_kitap():
    parca, b = [], {}
    for ad, (x, y, nit) in VARLIK.items():
        s, h = kutu(ad, x, y, nit)
        parca.append(s)
        b[ad] = (x, y, GEN, h)
    sag = lambda a: b[a][0] + GEN
    sol = lambda a: b[a][0]
    ust = lambda a: b[a][1]
    alt = lambda a: b[a][1] + b[a][3]
    orta = lambda a: b[a][0] + GEN / 2
    iliski = []

    def yatay(a, rel, c, y, a_tam, c_tam, ok_a, ok_c, kar_a, kar_c):
        """a (solda) — rel — c (sağda)"""
        x1, x2 = sag(a), sol(c)
        cx = (x1 + x2) / 2
        iliski.append(cizgi(cx - 56, y, x1, y, ok=ok_a, tam=a_tam) + cizgi(cx + 56, y, x2, y, ok=ok_c, tam=c_tam))
        iliski.append(baklava(cx, y, rel))
        iliski.append(f'<text x="{x1 + 5}" y="{y - 7}" class="kar">{kar_a}</text>'
                      f'<text x="{x2 - 5}" y="{y - 7}" class="kar" text-anchor="end">{kar_c}</text>')

    def dikey(a, rel, c, x, a_tam, c_tam, ok_a, ok_c, kar_a, kar_c):
        """a (üstte) — rel — c (altta)"""
        y1, y2 = alt(a), ust(c)
        cy = (y1 + y2) / 2
        iliski.append(cizgi(x, cy - 22, x, y1, ok=ok_a, tam=a_tam) + cizgi(x, cy + 22, x, y2, ok=ok_c, tam=c_tam))
        iliski.append(baklava(x, cy, rel))
        iliski.append(f'<text x="{x + 7}" y="{y1 + 16}" class="kar">{kar_a}</text>'
                      f'<text x="{x + 7}" y="{y2 - 6}" class="kar">{kar_c}</text>')

    # her ürün tek kategoride (ok kategoriye), her ürünün kategorisi olmak zorunda (çift çizgi)
    yatay("KATEGORI", "AIT", "URUN", ust("URUN") + 40, False, True, True, False, "0..*", "1..1")
    yatay("URUN", "SECILEN", "SIPARIS_KALEMI", ust("URUN") + 40, False, True, True, False, "0..*", "1..1")
    dikey("SIPARIS_KALEMI", "ICERIR", "SIPARIS", orta("SIPARIS"), True, False, False, True, "1..1", "0..*")
    yatay("MASA", "MASADA", "SIPARIS", ust("MASA") + 40, False, True, True, False, "0..*", "1..1")
    yatay("SIPARIS", "ALIR", "PERSONEL", ust("MASA") + 40, True, False, False, True, "1..1", "0..*")
    dikey("SIPARIS", "ADINA", "MUSTERI", orta("SIPARIS"), False, False, False, True, "0..1", "0..*")
    dikey("MASA", "AYRILIR", "REZERVASYON", orta("MASA"), False, True, True, False, "0..*", "1..1")
    yatay("REZERVASYON", "YAPAR", "MUSTERI", ust("REZERVASYON") + 40, True, False, False, True, "1..1", "0..*")

    lx, ly = 1210, 690
    lejant = [f'<rect x="{lx}" y="{ly}" width="225" height="160" fill="#fafafa" stroke="#bbb"/>',
              f'<text x="{lx + 10}" y="{ly + 20}" class="not" font-weight="bold">Gösterim</text>',
              cizgi(lx + 10, ly + 40, lx + 60, ly + 40, ok=True), f'<text x="{lx + 70}" y="{ly + 44}" class="not">en fazla bir</text>',
              cizgi(lx + 10, ly + 62, lx + 60, ly + 62), f'<text x="{lx + 70}" y="{ly + 66}" class="not">birçok</text>',
              cizgi(lx + 10, ly + 84, lx + 60, ly + 84, tam=True), f'<text x="{lx + 70}" y="{ly + 88}" class="not">tam katılım</text>',
              f'<text x="{lx + 10}" y="{ly + 112}" class="not"><tspan text-decoration="underline">id</tspan>  birincil anahtar</text>',
              f'<text x="{lx + 10}" y="{ly + 134}" class="not">a ( )  türetilmiş nitelik</text>'
              f'<text x="{lx + 10}" y="{ly + 154}" class="not">0..*  min..maks katılım</text>']
    notlar = (f'<text x="40" y="{alt("ISLEM_LOG") + 22}" class="not">Trigger\'ların yazdığı bağımsız varlık;</text>'
              f'<text x="40" y="{alt("ISLEM_LOG") + 40}" class="not">başka varlıkla ilişkisi yoktur.</text>')
    baslik = '<text x="40" y="44" class="baslik">TableFlow – ER Diyagramı</text>'
    svg("er_kitap.svg", 1450, 880, baslik + "".join(iliski) + "".join(parca) + "".join(lejant) + notlar)


# ---------------------------------------------------------------- EER: personel uzmanlaşması
def eer_personel():
    s = ['<text x="30" y="40" class="baslik">PERSONEL Uzmanlaşması (EER)</text>']
    px, py = 330, 70
    k, h = kutu("PERSONEL", px, py, ["_personel_id", "ad_soyad", "kullanici_adi", "sifre_hash", "rol",
                                      "telefon", "ise_giris", "aktif"])
    s.append(k)
    pcx, palt = px + GEN / 2, py + h
    alt_y = palt + 120
    altlar = [("YONETICI", 110, "tf_admin"), ("GARSON", 380, "tf_garson"), ("MUTFAK", 650, "tf_mutfak")]
    bar_y = alt_y - 30
    # disjoint: tek ok, alt kümeler ortak çizgide birleşir
    s.append(f'<line x1="{pcx}" y1="{bar_y}" x2="{pcx}" y2="{palt}" stroke="#111" stroke-width="1.2" marker-end="url(#ok)"/>')
    s.append(f'<line x1="{altlar[0][1] + 75}" y1="{bar_y}" x2="{altlar[-1][1] + 75}" y2="{bar_y}" stroke="#111" stroke-width="1.2"/>')
    s.append(f'<text x="{pcx + 10}" y="{palt + 40}" class="kar">rol</text>')
    s.append(f'<text x="{pcx + 10}" y="{palt + 62}" class="kar">- - - total</text>')
    for ad, x, rol in altlar:
        s.append(f'<line x1="{x + 75}" y1="{bar_y}" x2="{x + 75}" y2="{alt_y}" stroke="#111" stroke-width="1.2"/>')
        kk, _ = kutu(ad, x, alt_y, ["…"], gen=150)
        s.append(kk)
        s.append(f'<text x="{x + 75}" y="{alt_y + 80}" class="not" text-anchor="middle">veritabanı rolü: {rol}</text>')
    # süper sınıfın ilişkisi
    s.append(baklava(672, py + 40, "ALIR"))
    s.append(cizgi(724, py + 40, 800, py + 40, tam=True))
    kk, _ = kutu("SIPARIS", 800, py + 20, ["…"], gen=130)
    s.append(kk)
    s.append(f'<text x="{px + GEN + 6}" y="{py + 32}" class="kar">0..*</text>')
    s.append(f'<text x="{795}" y="{py + 32}" class="kar" text-anchor="end">1..1</text>')
    notlar = ["{YONETICI, GARSON, MUTFAK} – disjoint, total; rol niteliğiyle belirlenir.",
              "Bir personel tek bir roldedir (disjoint), rolü olmayan personel yoktur (total).",
              "Alt sınıfların kendine özgü niteliği yok; farkları yetkileri (GRANT) ve ekranları."]
    for i, n in enumerate(notlar):
        s.append(f'<text x="30" y="{alt_y + 115 + i * 22}" class="not">• {n}</text>')
    # SIPARIS ucunda ok: her sipariş tek personelde
    s.append(f'<line x1="620" y1="{py + 40}" x2="{px + GEN}" y2="{py + 40}" stroke="#111" stroke-width="1.2" marker-end="url(#ok)"/>')
    svg("eer_personel.svg", 960, alt_y + 180, "".join(s))


# ---------------------------------------------------------------- İlişkisel şema (FK okları)
SEMA = [
    ("KATEGORI", ["_kategori_id", "ad", "sira"]),
    ("URUN", ["_urun_id", "kategori_id", "ad", "fiyat", "hazirlama_dk", "aktif"]),
    ("MASA", ["_masa_id", "masa_no", "kapasite", "bolge", "durum"]),
    ("PERSONEL", ["_personel_id", "ad_soyad", "kullanici_adi", "sifre_hash", "rol", "telefon", "ise_giris", "aktif"]),
    ("MUSTERI", ["_musteri_id", "ad_soyad", "telefon", "kayit_tarihi"]),
    ("SIPARIS", ["_siparis_id", "masa_id", "personel_id", "musteri_id", "kisi_sayisi", "acilis", "kapanis",
                 "durum", "odeme_turu", "indirim_yuzde", "toplam_tutar", "odenen_tutar"]),
    ("SIPARIS_KALEMI", ["_kalem_id", "siparis_id", "urun_id", "adet", "birim_fiyat", "aciklama", "durum", "eklenme"]),
    ("REZERVASYON", ["_rezervasyon_id", "masa_id", "musteri_id", "zaman", "kisi_sayisi", "durum", "aciklama",
                     "olusturma"]),
    ("ISLEM_LOG", ["_log_id", "zaman", "tablo", "olay", "kullanici", "mesaj"]),
]
# (kaynak tablo, sütun, hedef tablo), şeritler dıştan içe
FK = [("REZERVASYON", "musteri_id", "MUSTERI"), ("REZERVASYON", "masa_id", "MASA"),
      ("SIPARIS_KALEMI", "urun_id", "URUN"), ("SIPARIS_KALEMI", "siparis_id", "SIPARIS"),
      ("SIPARIS", "masa_id", "MASA"), ("SIPARIS", "personel_id", "PERSONEL"),
      ("SIPARIS", "musteri_id", "MUSTERI"), ("URUN", "kategori_id", "KATEGORI")]


def sema():
    X0, Y0, ARA, H = 140, 70, 84, 30
    s = ['<text x="30" y="40" class="baslik">TableFlow – İlişkisel Şema (yabancı anahtarlar)</text>']
    hucre, satir_y = {}, {}
    for i, (ad, sut) in enumerate(SEMA):
        y = Y0 + 18 + i * ARA
        satir_y[ad] = y
        s.append(f'<text x="{X0}" y="{y - 6}" font-size="15" '
                 f'font-weight="bold">{ad}</text>')
        x = X0
        for c in sut:
            ad_c = c.lstrip("_")
            w = 18 + len(ad_c) * 8.4
            s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{H}" fill="#eef0e6" stroke="#555"/>')
            alti = ' text-decoration="underline"' if c.startswith("_") else ""
            s.append(f'<text x="{x + w / 2}" y="{y + 20}" font-size="15" '
                     f'text-anchor="middle"{alti}>{ad_c}</text>')
            hucre[(ad, ad_c)] = (x, w)
            x += w
    kanal = {}
    giris = {}
    for k, (kay, sut, hed) in enumerate(FK):
        serit = 18 + k * 14
        x, w = hucre[(kay, sut)]
        sx = x + w / 2
        j = kanal.get(kay, 0)
        kanal[kay] = j + 1
        ky = satir_y[kay] + H + 7 + j * 7
        g = giris.get(hed, 0)
        giris[hed] = g + 1
        hy = satir_y[hed] + H / 2 + (g * 8 - 4 if hed in ("MASA", "MUSTERI") else 0)
        s.append(f'<polyline points="{sx},{satir_y[kay] + H} {sx},{ky} {serit},{ky} {serit},{hy} {X0},{hy}" '
                 f'fill="none" stroke="#1f4e8c" stroke-width="1.3" marker-end="url(#ok)"/>')
    yuk = Y0 + 18 + len(SEMA) * ARA
    s.append(f'<text x="30" y="{yuk}" class="not">Altı çizili sütun birincil anahtardır; ok, yabancı anahtardan '
             f'başvurduğu birincil anahtara gider.</text>')
    genis = max(x + w for x, w in hucre.values()) + 30
    svg("sema.svg", int(genis), yuk + 20, "".join(s))


if __name__ == "__main__":
    er_kitap()
    eer_personel()
    sema()
