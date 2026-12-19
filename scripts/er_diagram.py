"""TableFlow ER diyagramını docs/er_diagram.svg olarak çizer (ek paket gerektirmez).
Kullanım: python scripts/er_diagram.py"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "er_diagram.svg"

W, HEAD, ROW = 250, 34, 19

# (ad, x, y, [(sütun, tip, anahtar)])  anahtar: PK | FK | PK,FK | U | ""
ENTITIES = {
    "kategori": (30, 70, [("kategori_id", "serial", "PK"), ("ad", "varchar(40)", "U"), ("sira", "smallint", "")]),
    "urun": (360, 70, [("urun_id", "int ← urun_seq", "PK"), ("kategori_id", "int", "FK"), ("ad", "varchar(60)", "U"),
                       ("fiyat", "numeric  CHECK > 0", ""), ("hazirlama_dk", "smallint", ""), ("aktif", "boolean", "")]),
    "siparis_kalemi": (690, 70, [("kalem_id", "serial", "PK"), ("siparis_id", "int", "FK"), ("urun_id", "int", "FK"),
                                 ("adet", "smallint  CHECK 1–20", ""), ("birim_fiyat", "numeric", ""),
                                 ("aciklama", "varchar(100)", ""), ("durum", "varchar(15)", ""), ("eklenme", "timestamp", "")]),
    "islem_log": (30, 330, [("log_id", "serial", "PK"), ("zaman", "timestamp", ""), ("tablo", "varchar(30)", ""),
                             ("olay", "varchar(10)", ""), ("kullanici", "varchar(30)", ""), ("mesaj", "text", "")]),
    "rezervasyon": (30, 680, [("rezervasyon_id", "serial", "PK"), ("masa_id", "int", "FK"), ("musteri_id", "int", "FK"),
                              ("zaman", "timestamp", ""), ("kisi_sayisi", "smallint  CHECK 1–12", ""),
                              ("durum", "varchar(10)", ""), ("aciklama", "varchar(120)", ""), ("olusturma", "timestamp", "")]),
    "masa": (360, 330, [("masa_id", "serial", "PK"), ("masa_no", "smallint", "U"), ("kapasite", "smallint  CHECK 2–12", ""),
                        ("bolge", "varchar(10)", ""), ("durum", "varchar(10)", "")]),
    "siparis": (690, 330, [("siparis_id", "int ← siparis_seq", "PK"), ("masa_id", "int", "FK"), ("personel_id", "int", "FK"),
                           ("musteri_id", "int (null)", "FK"), ("kisi_sayisi", "smallint", ""), ("acilis", "timestamp", ""),
                           ("kapanis", "timestamp", ""), ("durum", "varchar(10)", ""), ("odeme_turu", "varchar(10)", ""),
                           ("indirim_yuzde", "numeric  CHECK 0–50", ""), ("toplam_tutar", "numeric", ""),
                           ("odenen_tutar", "numeric (generated)", "")]),
    "personel": (690, 680, [("personel_id", "serial", "PK"), ("ad_soyad", "varchar(60)", ""),
                             ("kullanici_adi", "varchar(30)", "U"), ("sifre_hash", "text (bcrypt)", ""),
                             ("rol", "admin|garson|mutfak", ""), ("telefon", "varchar(11)", ""),
                             ("ise_giris", "date", ""), ("aktif", "boolean", "")]),
    "musteri": (360, 680, [("musteri_id", "serial", "PK"), ("ad_soyad", "varchar(60)", ""),
                           ("telefon", "varchar(11)", "U"), ("kayit_tarihi", "date", "")]),
}


def box(name):
    x, y, cols = ENTITIES[name]
    return x, y, W, HEAD + ROW * len(cols) + 8


def entity_svg(name):
    x, y, w, h = box(name)
    cols = ENTITIES[name][2]
    out = [f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#fff" stroke="#1d2433" stroke-width="1.5"/>',
           f'<path d="M{x} {y + 10} a10 10 0 0 1 10 -10 h{w - 20} a10 10 0 0 1 10 10 v{HEAD - 10} h-{w} z" fill="#1d2433"/>',
           f'<text x="{x + 12}" y="{y + 22}" class="t">{name}</text>']
    for i, (col, typ, key) in enumerate(cols):
        cy = y + HEAD + 15 + i * ROW
        if key:
            renk = {"PK": "#d9562b", "FK": "#5b4fcf", "U": "#2f9e6e"}[key.split(",")[0]]
            out.append(f'<text x="{x + 10}" y="{cy}" class="k" fill="{renk}">{key}</text>')
        weight = ' font-weight="700"' if "PK" in key else ""
        out.append(f'<text x="{x + 40}" y="{cy}" class="c"{weight}>{col}</text>')
        out.append(f'<text x="{x + w - 10}" y="{cy}" class="ty" text-anchor="end">{typ}</text>')
    out.append("</g>")
    return "\n".join(out)


def bir_isareti(x, y, yon, opsiyonel=False):
    """'1' tarafı: iki dik çizgi (opsiyonelse bir çizgi + çember)."""
    dx, dy = yon
    px, py = -dy, dx
    s = []
    for d in ((10, 16) if not opsiyonel else (10,)):
        cx, cy = x + dx * d, y + dy * d
        s.append(f'<line x1="{cx + px * 7}" y1="{cy + py * 7}" x2="{cx - px * 7}" y2="{cy - py * 7}" class="r"/>')
    if opsiyonel:
        cx, cy = x + dx * 20, y + dy * 20
        s.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="#fff" class="r"/>')
    return "".join(s)


def kaz_ayagi(x, y, yon):
    """'N' tarafı: kaz ayağı (crow's foot)."""
    dx, dy = yon
    px, py = -dy, dx
    bx, by = x + dx * 16, y + dy * 16
    s = [f'<line x1="{bx}" y1="{by}" x2="{x + px * 9}" y2="{y + py * 9}" class="r"/>',
         f'<line x1="{bx}" y1="{by}" x2="{x}" y2="{y}" class="r"/>',
         f'<line x1="{bx}" y1="{by}" x2="{x - px * 9}" y2="{y - py * 9}" class="r"/>',
         f'<line x1="{bx + dx * 6 + px * 7}" y1="{by + dy * 6 + py * 7}" x2="{bx + dx * 6 - px * 7}" y2="{by + dy * 6 - py * 7}" class="r"/>']
    return "".join(s)


def iliski(nokta_listesi, bir_yon, n_yon, etiket, etiket_xy, opsiyonel=False):
    pts = " ".join(f"{x},{y}" for x, y in nokta_listesi)
    (x1, y1), (x2, y2) = nokta_listesi[0], nokta_listesi[-1]
    return (f'<polyline points="{pts}" fill="none" class="r"/>' + bir_isareti(x1, y1, bir_yon, opsiyonel)
            + kaz_ayagi(x2, y2, n_yon)
            + f'<text x="{etiket_xy[0]}" y="{etiket_xy[1]}" class="lbl" text-anchor="middle">{etiket}</text>')


def main():
    b = {n: box(n) for n in ENTITIES}
    sag = lambda n: b[n][0] + b[n][2]
    sol = lambda n: b[n][0]
    ust = lambda n: b[n][1]
    alt = lambda n: b[n][1] + b[n][3]
    y_satir = lambda n: b[n][1] + 17          # başlık hizası

    cx = b["siparis"][0] + 125
    rels = [
        iliski([(sag("kategori"), y_satir("kategori")), (sol("urun"), y_satir("urun"))], (1, 0), (-1, 0),
               "içerir", ((sag("kategori") + sol("urun")) / 2, y_satir("kategori") - 15)),
        iliski([(sag("urun"), y_satir("urun")), (sol("siparis_kalemi"), y_satir("siparis_kalemi"))], (1, 0), (-1, 0),
               "seçilir", ((sag("urun") + sol("siparis_kalemi")) / 2, y_satir("urun") - 15)),
        iliski([(cx, ust("siparis")), (cx, alt("siparis_kalemi"))], (0, -1), (0, 1),
               "kalemleri", (cx + 40, (ust("siparis") + alt("siparis_kalemi")) / 2 + 4)),
        iliski([(sag("masa"), y_satir("masa")), (sol("siparis"), y_satir("siparis"))], (1, 0), (-1, 0),
               "açılır", ((sag("masa") + sol("siparis")) / 2, y_satir("masa") - 15)),
        iliski([(cx, ust("personel")), (cx, alt("siparis"))], (0, -1), (0, 1),
               "alır (garson)", (cx + 55, (ust("personel") + alt("siparis")) / 2 + 4)),
        iliski([(sol("masa"), ust("masa") + 100), (320, ust("masa") + 100), (320, ust("rezervasyon") + 30),
                (sag("rezervasyon"), ust("rezervasyon") + 30)], (-1, 0), (1, 0),
               "ayrılır", (352, (ust("masa") + ust("rezervasyon")) / 2 + 60)),
        iliski([(sol("musteri"), ust("musteri") + 80), (sag("rezervasyon"), ust("musteri") + 80)], (-1, 0), (1, 0),
               "yaptırır", (320, ust("musteri") + 62)),
        iliski([(b["musteri"][0] + 125, ust("musteri")), (b["musteri"][0] + 125, 540), (sol("siparis"), 540)],
               (0, -1), (-1, 0), "adına (ops.)", (590, 532), opsiyonel=True),
    ]

    genislik = 970
    lejant_y = max(alt("rezervasyon"), alt("personel")) + 32
    yukseklik = lejant_y + 24
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {genislik} {yukseklik}" width="{genislik}" height="{yukseklik}" font-family="Helvetica, Arial, sans-serif">
<style>
  .t {{ fill: #fff; font-size: 15px; font-weight: 700; }}
  .c {{ fill: #1d2433; font-size: 13px; }}
  .ty {{ fill: #6b7486; font-size: 11.5px; }}
  .k {{ font-size: 10.5px; font-weight: 700; }}
  .r {{ stroke: #3b4459; stroke-width: 1.6; }}
  .lbl {{ fill: #3b4459; font-size: 12px; font-style: italic; }}
</style>
<rect width="100%" height="100%" fill="#f7f5f1"/>
<text x="30" y="40" font-size="20" font-weight="800" fill="#1d2433">TableFlow — İlişkisel şema diyagramı (crow’s foot)</text>
{''.join(rels)}
{''.join(entity_svg(n) for n in ENTITIES)}
<text x="30" y="{alt("islem_log") + 22}" class="ty">trigger'ların yazdığı olay kaydı (ilişkisiz)</text>
<text x="30" y="{lejant_y}" font-size="12" fill="#6b7486">PK birincil anahtar · FK yabancı anahtar · U unique · ─┤├ tam olarak bir · ─○┤ sıfır veya bir · ─&lt; çok</text>
</svg>
'''
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT} yazıldı")


if __name__ == "__main__":
    main()
