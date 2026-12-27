"""Proje raporunu üretir: ekran görüntüleri + tablo görüntüleri + docs/TableFlow_Rapor.pdf

Gerekenler: uygulama http://127.0.0.1:8000 adresinde çalışıyor olmalı, Google Chrome kurulu olmalı.
Kullanım:   .venv/bin/python scripts/rapor_olustur.py
            .venv/bin/python scripts/rapor_olustur.py --metin   (görüntüleri çekmeden sadece metin ve PDF)

DİKKAT: Ekranlarda trigger mesajlarını göstermek için betik demo veritabanında birkaç
gerçek işlem yapar (açık bir siparişe 1 Çay ekler, çakışan rezervasyon dener, dolu
kategoriyi silmeyi dener). Teslimden önce temiz veri için setup_db'yi tekrar çalıştırın.
Grup bilgisini aşağıdaki GRUP sözlüğünden düzenleyin.
"""
from __future__ import annotations

import html
import os
import http.client
import re
import struct
import subprocess
import sys
import urllib.parse
import zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402

GRUP = {
    "universite": "Yıldız Teknik Üniversitesi",
    "bolum": "Bilgisayar Mühendisliği Bölümü",
    "ders_kodu": "BLM3041",
    "ders": "Veritabanı Yönetimi",
    "donem": "2026–2027 Güz Dönemi",
    "uyeler": ["21011916 — Murat AĞUŞ", "Ç21061058 — Eren CAVULDAK", "Ç22061061 — Yiğit Toros"],
}

HOST, PORT = "127.0.0.1", int(os.environ.get("TF_PORT", "8000"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DOCS = ROOT / "docs"
EKRAN = DOCS / "ekran"
SAYFA_MM = 179   # A4 - kenar boşlukları
STATIC_GECICI = ROOT / "app" / "static" / "_rapor_oturum.html"


# ------------------------------------------------------------------ HTTP yardımcıları
def _istek(yontem: str, yol: str, veri: dict | None = None, cerez: str | None = None):
    c = http.client.HTTPConnection(HOST, PORT, timeout=20)
    govde = urllib.parse.urlencode(veri) if veri is not None else None
    basliklar = {"Content-Type": "application/x-www-form-urlencoded"} if govde else {}
    if cerez:
        basliklar["Cookie"] = f"tf_oturum={cerez}"
    c.request(yontem, yol, body=govde, headers=basliklar)
    r = c.getresponse()
    r.read()
    return r


def giris(kullanici: str, sifre: str) -> str:
    r = _istek("POST", "/giris", {"kullanici_adi": kullanici, "sifre": sifre})
    m = re.search(r"tf_oturum=([^;]+)", r.getheader("set-cookie") or "")
    if not m:
        sys.exit(f"{kullanici} ile giriş yapılamadı — uygulama çalışıyor mu?")
    return m.group(1)


# ------------------------------------------------------------------ Chrome
def chrome(*args: str) -> None:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", *args],
                   check=True, capture_output=True)


def ekran(ad: str, yol: str, cerez: str | None, yukseklik: int = 1000, genislik: int = 1440) -> str:
    hedef = EKRAN / f"{ad}.png"
    if cerez:
        url = f"http://{HOST}:{PORT}/static/_rapor_oturum.html#{cerez}|{urllib.parse.quote(yol, safe='/?=&')}"
    else:
        url = f"http://{HOST}:{PORT}{yol}"
    chrome(f"--window-size={genislik},{yukseklik}", "--virtual-time-budget=6000",
           f"--screenshot={hedef}", url)
    print("  ekran:", hedef.name)
    return f"ekran/{hedef.name}"


# ------------------------------------------------------------------ tablo görüntüleri
def tablo_goruntuleri() -> list[tuple[str, int, str]]:
    admin = {"rol": "admin", "kullanici_adi": "rapor"}
    tablolar = ["personel", "masa", "musteri", "kategori", "urun", "siparis", "siparis_kalemi",
                "rezervasyon", "islem_log"]
    sonuc = []
    with db.tx(admin) as t:
        for ad in tablolar:
            toplam = t.scalar(f"SELECT COUNT(*) FROM {ad}")
            sira = t.all(f"SELECT * FROM {ad} ORDER BY 1 LIMIT 12")
            kolonlar = list(sira[0].keys()) if sira else []
            if ad == "personel":
                for s in sira:
                    s["sifre_hash"] = str(s["sifre_hash"])[:18] + "…"
            satirlar = "".join("<tr>" + "".join(f"<td>{html.escape('' if v is None else str(v))}</td>" for v in s.values())
                               + "</tr>" for s in sira)
            sayfa = f"""<!DOCTYPE html><meta charset="utf-8"><style>
              body{{font-family:Helvetica,Arial,sans-serif;margin:0;padding:14px;background:#fff;font-size:12px}}
              h1{{font-size:15px;margin:0 0 8px}} small{{color:#6b7486;font-weight:400}}
              table{{border-collapse:collapse}} th{{background:#e8ecf3;text-align:left}}
              th,td{{border:1px solid #cfd4dd;padding:3px 7px;white-space:nowrap;max-width:330px;overflow:hidden;text-overflow:ellipsis}}
              tr:nth-child(even) td{{background:#f7f8fa}}</style>
              <h1>SELECT * FROM {ad} <small>— ilk {len(sira)} satır / toplam {toplam} kayıt</small></h1>
              <table><tr>{''.join(f'<th>{k}</th>' for k in kolonlar)}</tr>{satirlar}</table>"""
            gecici = EKRAN / f"_tablo_{ad}.html"
            gecici.write_text(sayfa, encoding="utf-8")
            hedef = EKRAN / f"tablo_{ad}.png"
            chrome("--window-size=1440,400", f"--screenshot={hedef}", gecici.as_uri())
            gecici.unlink()
            sonuc.append((ad, toplam, f"ekran/{hedef.name}"))
            print("  tablo:", hedef.name)
    return sonuc


# ------------------------------------------------------------------ SQL parçaları
def oku(dosya: str) -> str:
    return (ROOT / dosya).read_text(encoding="utf-8")


def parca(dosya: str, baslangic: str, bitis: str = ";\n") -> str:
    metin = oku(dosya)
    i = metin.index(baslangic)
    j = metin.index(bitis, i) + len(bitis)
    return metin[i:j].rstrip()


def fonksiyon(dosya: str, ad: str) -> str:
    return parca(dosya, f"CREATE FUNCTION {ad}(", "$$;\n")


def tetik(ad: str) -> str:
    return parca("sql/05_triggers.sql", f"CREATE TRIGGER {ad}\n")


def q(ad: str) -> str:
    from app import queries
    return getattr(queries, ad)


def kod(*bloklar: str) -> str:
    # uzun kodlar sayfa sonunda bölünebilir, kısalar bölünmez
    return "".join(f"<pre{' class=uzun' if b.count(chr(10)) > 18 else ''}><code>{html.escape(b)}</code></pre>" for b in bloklar)


def dolu_alan(yol: Path) -> tuple[int, int, int, int]:
    """PNG'nin (genişlik, yükseklik, dolu genişlik, dolu yükseklik) değerleri; sağdaki ve alttaki boşluk sayılmaz."""
    veri, i, idat = yol.read_bytes(), 8, b""
    while i < len(veri):
        n, tur = struct.unpack(">I4s", veri[i:i + 8])
        if tur == b"IHDR":
            w, h, derinlik, renk = struct.unpack(">IIBB", veri[i + 8:i + 18])
        elif tur == b"IDAT":
            idat += veri[i + 8:i + 8 + n]
        i += n + 12
    if derinlik != 8 or renk not in (2, 6):
        return w, h, w, h
    b = 3 if renk == 2 else 4
    ham, uz, onceki, satirlar = zlib.decompress(idat), w * b, bytearray(w * b), []
    for y in range(h):
        f, s = ham[y * (uz + 1)], bytearray(ham[y * (uz + 1) + 1:(y + 1) * (uz + 1)])
        for x in range(uz) if f else ():
            a, u, c = (s[x - b] if x >= b else 0), onceki[x], (onceki[x - b] if x >= b else 0)
            if f == 1:
                t = a
            elif f == 2:
                t = u
            elif f == 3:
                t = (a + u) // 2
            else:
                pa, pu, pc = abs(u - c), abs(a - c), abs(a + u - 2 * c)
                t = a if pa <= pu and pa <= pc else u if pu <= pc else c
            s[x] = (s[x] + t) & 255
        satirlar.append(bytes(s))
        onceki = s
    zemin = satirlar[-1][-b:]
    dolu = [y for y, s in enumerate(satirlar) if s != zemin * w]
    if not dolu:
        return w, h, w, h
    sag = max(next((x for x in range(w - 1, -1, -1) if satirlar[y][x * b:x * b + b] != zemin), 0) for y in dolu)
    return w, h, min(w, sag + 15), min(h, dolu[-1] + 15)


def kirpik(yol: str, alt: str, gen_mm: float, w: int, dw: int, dh: int) -> str:
    """Görüntünün sadece dolu kısmını gen_mm genişliğinde gösterir (dosya değişmez)."""
    return (f'<figure style="width:{gen_mm:.1f}mm"><div class="kirp" style="height:{gen_mm * dh / dw:.1f}mm">'
            f'<img src="{yol}" alt="{html.escape(alt)}" style="width:{gen_mm * w / dw:.1f}mm"></div>'
            f'<figcaption>{html.escape(alt)}</figcaption></figure>')


def resim(yol: str, alt: str) -> str:
    """Ekran görüntüsü: alttaki boşluk kırpılır, yükseklik en fazla 76 mm."""
    w, _, _, dh = dolu_alan(DOCS / yol)
    return kirpik(yol, alt, min(SAYFA_MM, 76 * w / dh), w, w, dh)


def tablo_resmi(yol: str, alt: str) -> str:
    """Tablo görüntüsü: sağı ve altı kırpılır; dar tablolar yan yana sığar."""
    w, _, dw, dh = dolu_alan(DOCS / yol)
    return kirpik(yol, alt, min(SAYFA_MM, dw * 0.155), w, dw, dh)


def tablo(basliklar: list[str], satirlar: list[list[str]]) -> str:
    bas = "".join(f"<th>{b}</th>" for b in basliklar)
    govde = "".join("<tr>" + "".join(f"<td>{h}</td>" for h in r) + "</tr>" for r in satirlar)
    return f"<table class='tas'><tr>{bas}</tr>{govde}</table>"


def diyagram(yol: str, alt: str, genislik: int = 100) -> str:
    return f'<figure class="d"><img src="{yol}" alt="{html.escape(alt)}" style="width:{genislik}%"><figcaption>{html.escape(alt)}</figcaption></figure>'


def tasarim_bolumu() -> str:
    """Hafta 9-10 slaytlarındaki sırayla: gereksinim → varlık/bağıntı → ER → EER → tablolara dönüşüm → şema"""
    gereksinim = [
        "Her masanın numarası, kapasitesi (2-12 kişi) ve bölgesi (salon, bahçe, teras) var. Masa o anda "
        "<i>boş</i>, <i>dolu</i> ya da <i>rezerve</i> olabiliyor.",
        "Menü kategorilere ayrılıyor. Her ürün tek bir kategoride, fiyatı ve hazırlama süresi var. "
        "İçinde ürün olan kategori silinemiyor.",
        "Garson masaya adisyon (sipariş) açıyor. Bir masada aynı anda tek açık adisyon olabilir. "
        "İstenirse adisyon kayıtlı bir müşteriye bağlanabiliyor.",
        "Adisyona menüden kalem ekleniyor. Kalem eklendiği andaki fiyatı saklıyor, mutfakta da sırayla "
        "<i>bekliyor, hazırlanıyor, hazır, servis</i> durumlarından geçiyor. Aynı ürün farklı notla iki kez eklenebilir.",
        "Hesap kapatılırken ödeme türü (nakit / kart) ve istenirse %50'ye kadar indirim giriliyor. Toplam kalemlerden hesaplanıyor.",
        "Müşterileri telefon numarasından ayırt ediyoruz, aynı numara iki kez kaydedilemiyor. Rezervasyon belli bir "
        "masa, gün ve saat için yapılıyor. Aynı masaya 2 saatten yakın ikinci rezervasyon alınmıyor.",
        "Personel yönetici, garson ya da mutfak rolünde. Her rol farklı ekranları ve tabloları görüyor.",
        "Önemli işlemler işlem günlüğüne yazılıyor. Günlük ciro ve en çok satan ürünler raporlanıyor.",
    ]
    bagintilar = [
        ["AIT", "URUN – KATEGORI", "N : 1", "URUN tam", "Her ürün tek bir kategoride, kategorisiz ürün yok."],
        ["SECILEN", "SIPARIS_KALEMI – URUN", "N : 1", "KALEM tam", "Her kalem menüdeki bir ürün."],
        ["ICERIR", "SIPARIS – SIPARIS_KALEMI", "1 : N", "KALEM tam", "Adisyonsuz kalem olmaz, adisyon silinirse kalemleri de siliniyor."],
        ["MASADA", "SIPARIS – MASA", "N : 1", "SIPARIS tam", "Her adisyon bir masada açılıyor, bir masanın zamanla çok adisyonu oluyor."],
        ["ALIR", "SIPARIS – PERSONEL", "N : 1", "SIPARIS tam", "Adisyonu bir personel (garson) açıyor."],
        ["ADINA", "SIPARIS – MUSTERI", "N : 1", "kısmi", "Adisyonu müşteriye bağlamak zorunlu değil."],
        ["AYRILIR", "REZERVASYON – MASA", "N : 1", "REZERVASYON tam", "Her rezervasyon tek bir masa için."],
        ["YAPAR", "REZERVASYON – MUSTERI", "N : 1", "REZERVASYON tam", "Rezervasyon kayıtlı bir müşteri adına yapılıyor."],
    ]
    donusum = [
        ["Güçlü varlık", "Aynı niteliklerle bir tablo", "KATEGORI, URUN, MASA, PERSONEL, MUSTERI, SIPARIS, SIPARIS_KALEMI, REZERVASYON, ISLEM_LOG"],
        ["N:1 / 1:N ilişki", "“Çok” tarafına FK", "AIT → urun.kategori_id · SECILEN → siparis_kalemi.urun_id · ICERIR → siparis_kalemi.siparis_id · "
         "MASADA → siparis.masa_id · ALIR → siparis.personel_id · ADINA → siparis.musteri_id · AYRILIR → rezervasyon.masa_id · YAPAR → rezervasyon.musteri_id"],
        ["Tam katılım", "FK <code>NOT NULL</code>", "urun.kategori_id, siparis.masa_id, siparis.personel_id, siparis_kalemi.siparis_id, rezervasyon.masa_id …"],
        ["Kısmi katılım", "FK NULL olabilir", "siparis.musteri_id (<code>ON DELETE SET NULL</code>)"],
        ["Varoluş bağımlılığı", "<code>ON DELETE CASCADE</code>", "siparis_kalemi → siparis"],
        ["Silinmemesi gereken bağ", "<code>ON DELETE RESTRICT</code>", "urun → kategori, siparis → masa / personel, siparis_kalemi → urun"],
        ["Türetilmiş nitelik", "Normalde tabloya yazılmaz", "toplam_tutar'ı trigger güncelliyor (trg_kalem_toplam), odenen_tutar "
         "<code>GENERATED ALWAYS AS … STORED</code>. Ekranlarda çok okunduğu için ikisini de tabloda tuttuk."],
        ["SIPARIS – URUN (M:N)", "Ayrı tablo", "SIPARIS_KALEMI(adet, birim_fiyat, durum …). Aynı ürün bir adisyonda iki kez olabildiği için "
         "PK olarak (siparis_id, urun_id) yerine kalem_id kullandık."],
        ["MUSTERI – MASA (M:N)", "Ayrı tablo", "REZERVASYON(zaman, kisi_sayisi, durum …). Aynı müşteri aynı masayı farklı günlerde ayırabilir."],
        ["Uzmanlaşma (disjoint, total)", "Alt sınıfların kendi niteliği yoksa tek tablo + tip niteliği",
         "personel.rol <code>CHECK (rol IN ('admin','garson','mutfak'))</code>, roller arasındaki fark GRANT ile veriliyor"],
        ["Sayı / alan kısıtları", "<code>CHECK</code>", "kapasite 2–12, fiyat &gt; 0, adet 1–20, indirim 0–50, telefon <code>^05[0-9]{9}$</code>"],
    ]
    return f"""
<section><h2>Veritabanı tasarımı</h2>
<h3>Gereksinimler</h3>
<ul class="gerek">{''.join(f"<li>{g}</li>" for g in gereksinim)}</ul>
<h3>Varlıklar ve bağıntılar</h3>
<p><b>Varlıklar:</b> KATEGORI, URUN, MASA, MUSTERI, PERSONEL, SIPARIS, SIPARIS_KALEMI, REZERVASYON, ISLEM_LOG</p>
{tablo(["Bağıntı", "Varlıklar", "Kardinalite", "Katılım", "Açıklama"], bagintilar)}
</section>

<section><h2>ER diyagramı</h2>
<p class="ac">Diyagramı derste kullandığımız kitap (Silberschatz) notasyonuyla çizdik. Dikdörtgenler varlık, baklavalar ilişki.
Ok "en fazla bir", çift çizgi tam katılım demek. Altı çizili nitelik birincil anahtar, yanında <i>( )</i> olanlar türetilmiş.
Çizgilerin üstündeki <i>min..maks</i> değerleri bir varlığın o ilişkiye en az ve en çok kaç kez girdiğini gösteriyor.
Yabancı anahtarlar burada yok, tablolara çevirirken ekledik.</p>
{diyagram("diyagram/er_kitap.svg", "Şekil 1: ER diyagramı", 92)}
</section>

<section><h2>EER: personel uzmanlaşması</h2>
<p class="ac">Personeli üç alt sınıfa ayırdık: yönetici, garson, mutfak. Bir personelin tek rolü olduğu için <b>disjoint</b>,
rolü olmayan personel olmadığı için <b>total</b>. Hangi alt sınıfta olduğu <code>rol</code> sütunundan belli oluyor.
Alt sınıfların kendine ait niteliği olmadığı için ayrı tablo açmadık. Aralarındaki fark gördükleri ekranlar ve
veritabanındaki yetkileri (tf_admin, tf_garson, tf_mutfak).</p>
{diyagram("diyagram/eer_personel.svg", "Şekil 2: PERSONEL uzmanlaşması", 70)}
</section>

<section><h2>ER’den tablolara dönüşüm</h2>
{tablo(["ER öğesi", "Kural", "TableFlow karşılığı"], donusum)}
<h3>İlişkisel şema</h3>
<p class="sema">KATEGORI(<u>kategori_id</u>, ad, sira)<br>
URUN(<u>urun_id</u>, kategori_id, ad, fiyat, hazirlama_dk, aktif)<br>
MASA(<u>masa_id</u>, masa_no, kapasite, bolge, durum)<br>
PERSONEL(<u>personel_id</u>, ad_soyad, kullanici_adi, sifre_hash, rol, telefon, ise_giris, aktif)<br>
MUSTERI(<u>musteri_id</u>, ad_soyad, telefon, kayit_tarihi)<br>
SIPARIS(<u>siparis_id</u>, masa_id, personel_id, musteri_id, kisi_sayisi, acilis, kapanis, durum, odeme_turu, indirim_yuzde, toplam_tutar, odenen_tutar)<br>
SIPARIS_KALEMI(<u>kalem_id</u>, siparis_id, urun_id, adet, birim_fiyat, aciklama, durum, eklenme)<br>
REZERVASYON(<u>rezervasyon_id</u>, masa_id, musteri_id, zaman, kisi_sayisi, durum, aciklama, olusturma)<br>
ISLEM_LOG(<u>log_id</u>, zaman, tablo, olay, kullanici, mesaj)</p>
</section>

<section>{diyagram("diyagram/sema.svg", "Şekil 3: İlişkisel şema. Oklar yabancı anahtardan birincil anahtara gidiyor", 78)}</section>
<section>{diyagram("er_diagram.svg", "Şekil 4: Aynı şemanın crow's foot gösterimi, sütun tipleri ve anahtarlarla", 80)}
</section>
"""


# ------------------------------------------------------------------ ana akış
def main() -> None:
    EKRAN.mkdir(parents=True, exist_ok=True)
    STATIC_GECICI.write_text("""<!DOCTYPE html><meta charset="utf-8"><script>
      const [c, y] = decodeURIComponent(location.hash.slice(1)).split('|');
      document.cookie = 'tf_oturum=' + c + '; path=/';
      sessionStorage.setItem('tfKaliciBildirim', '1');   // bildirimler ekran görüntüsünde kalsın
      location.replace(y);
    </script>""", encoding="utf-8")
    try:
        admin, garson, mutfak = giris("admin", "admin123"), giris("ayse", "garson123"), giris("mutfak", "mutfak123")
        e = {}
        e["giris"] = ekran("01_giris", "/giris", None, 900)
        e["masalar"] = ekran("02_masalar", "/masalar", admin, 1100)

        with db.tx({"rol": "admin", "kullanici_adi": "rapor"}) as t:
            acik = t.one("SELECT s.siparis_id FROM siparis s JOIN masa m USING (masa_id) "
                         "WHERE s.durum = 'acik' ORDER BY m.masa_no LIMIT 1 OFFSET 1")
            cay = t.scalar("SELECT urun_id FROM urun WHERE ad = 'Çay'")
            rez = t.one("SELECT masa_id, musteri_id, zaman FROM rezervasyon WHERE durum = 'aktif' "
                        "AND zaman > now() + interval '1 day' ORDER BY zaman LIMIT 1")
            kategori = t.scalar("SELECT kategori_id FROM kategori WHERE ad = 'Tatlılar'")
            hareket = t.one("SELECT r.masa_id, r.zaman::date AS gun FROM rezervasyon r "    # UNION'da iki kaynak da görünsün
                            "JOIN siparis s ON s.masa_id = r.masa_id AND s.acilis::date = r.zaman::date "
                            "WHERE r.durum = 'geldi' GROUP BY r.masa_id, r.zaman HAVING COUNT(*) = 1 "
                            "ORDER BY r.zaman DESC LIMIT 1")
        sid = acik["siparis_id"]

        _istek("POST", f"/siparis/{sid}/kalem", {"urun_id": cay, "adet": 2, "aciklama": "demlik"}, garson)
        e["siparis"] = ekran("03_siparis_trigger", f"/siparis/{sid}", garson, 1000)
        e["mutfak"] = ekran("04_mutfak", "/mutfak", mutfak, 950)

        e["rez_index"] = ekran("05_rezervasyon_index", "/rezervasyon?q=0532&musteri_id=3&kisi=4#gelistirici", garson, 1000)
        z = rez["zaman"] + timedelta(minutes=30)
        _istek("POST", "/rezervasyon/ekle", {"masa_id": rez["masa_id"], "musteri_id": 3, "kisi": 2,
                                             "gun": z.date().isoformat(), "saat": z.strftime("%H:%M")}, garson)
        e["rez_trigger"] = ekran("06_rezervasyon_trigger",
                                 f"/rezervasyon?musteri_id=3&liste_tarihi={z.date().isoformat()}", garson, 1150)

        _istek("POST", f"/kategori/{kategori}/sil", {}, admin)
        e["menu"] = ekran("07_menu_restrict", "/menu", admin, 1100)
        _istek("POST", f"/menu/{cay}/yetki-testi", {}, garson)
        e["menu_garson"] = ekran("08_menu_garson_yetki", "/menu", garson, 700)

        dun = (date.today() - timedelta(days=1)).isoformat()
        e["r_ciro"] = ekran("09_rapor_ciro", f"/raporlar?sekme=ciro&tarih={dun}", admin, 1000)
        e["r_satan"] = ekran("10_rapor_en_cok_satanlar", "/raporlar?sekme=satanlar", admin, 900)
        e["r_garson"] = ekran("11_rapor_garson_having", "/raporlar?sekme=garson&min_siparis=15", admin, 650)
        e["r_except"] = ekran("12_rapor_except", "/raporlar?sekme=satilmayan", admin, 650)
        e["r_union"] = ekran("13_rapor_union", f"/raporlar?sekme=gecmis&masa_id={hareket['masa_id']}&gecmis_tarihi={hareket['gun']}", admin, 700)
        e["r_intersect"] = ekran("14_rapor_intersect", "/raporlar?sekme=sadik", admin, 750)
        e["yonetim"] = ekran("15_yonetim", "/yonetim?sekme=yetki", admin, 900)
    finally:
        STATIC_GECICI.unlink(missing_ok=True)

    tablolar = tablo_goruntuleri()
    rapor_html(e, tablolar)


def sadece_metin() -> None:
    """Var olan görüntülerle raporu yeniden yazar. Kayıt sayıları görüntülerle aynı kalsın diye eski rapordan alınır."""
    anahtarlar = {"giris": "01", "masalar": "02", "siparis": "03", "mutfak": "04", "rez_index": "05", "rez_trigger": "06",
                  "menu": "07", "menu_garson": "08", "r_ciro": "09", "r_satan": "10", "r_garson": "11", "r_except": "12",
                  "r_union": "13", "r_intersect": "14", "yonetim": "15"}
    e = {k: f"ekran/{next(EKRAN.glob(no + '_*.png')).name}" for k, no in anahtarlar.items()}
    eski = (DOCS / "rapor.html").read_text(encoding="utf-8")
    tablolar = [(ad, int(n), f"ekran/tablo_{ad}.png")
                for ad, n in re.findall(r"<figcaption>(\w+) tablosu \((\d+) kayıt\)", eski)]
    if len(tablolar) != 9:
        sys.exit("Eski raporda tablo sayıları bulunamadı, betiği --metin olmadan çalıştırın.")
    rapor_html(e, tablolar)


def rapor_html(e: dict, tablolar: list) -> None:
    T = "sql/01_tables.sql"
    F = "sql/04_functions.sql"
    bolumler = []

    def bolum(no, baslik, aciklama, icerik):
        bolumler.append(f'<section><h2><span class="no">{no}</span>{baslik}</h2><p class="req">{aciklama}</p>{icerik}</section>')

    tablo_ozet = ("<tr>" + "".join(f"<th>{a}</th>" for a, _, _ in tablolar) + "</tr>"
                  "<tr>" + "".join(f"<td>{n}</td>" for _, n, _ in tablolar) + "</tr>")
    bolum(1, "En az 4 tablo, her tabloda en az 10 kayıt",
          "9 tablo var. En az kaydı olan kategori, onda da 10 kayıt var. "
          "Örnek veriler sql/07_seed.sql dosyasında.",
          f"<table class='mini'>{tablo_ozet}</table>")
    bolum(2, "Primary key ve foreign key",
          "Her tablonun primary key'i var. Toplam 8 foreign key var, hepsi ER diyagramındaki bir ilişkiye denk geliyor. "
          "Örnek olarak siparis ve siparis_kalemi tabloları aşağıda.",
          kod(parca(T, "CREATE TABLE siparis (", ");\n"), parca(T, "CREATE TABLE siparis_kalemi (", ");\n")))
    bolum(3, "Silme kısıtı ve sayı kısıtı",
          "Silme kısıtı için <code>ON DELETE RESTRICT</code> kullandık. İçinde ürün olan kategori, siparişte geçen ürün ve "
          "siparişi olan personel ya da masa silinemiyor. Sayı kısıtları <code>CHECK</code> ile: kapasite 2-12, fiyat 0'dan büyük, "
          "adet 1-20, indirim 0-50. Menüden dolu bir kategoriyi silmeye çalışınca ya da adisyona 25 adet girince hata mesajı çıkıyor.",
          kod(parca(T, "CREATE TABLE urun (", ");\n"), parca(T, "CREATE TABLE masa (", ");\n"))
          + resim(e["menu"], "İçinde ürün olan Tatlılar kategorisi silinemiyor"))
    bolum(4, "Arayüzden insert, update, delete",
          "Adisyonda kalem ekleme INSERT, adet değiştirme UPDATE, kalem silme DELETE yapıyor. Menü ve Yönetim ekranlarında da "
          "ekleme, güncelleme ve silme var. Uygulamadaki bütün sorgular app/queries.py dosyasında.",
          kod(q("KALEM_EKLE"), q("KALEM_ADET"), q("KALEM_SIL"), q("URUN_GUNCELLE"), q("REZERVASYON_EKLE"))
          + resim(e["siparis"], "Adisyona çay ekleyince trigger mesajı sol altta çıkıyor"))
    bolum(5, "Girilen değere göre listeleme",
          "Rezervasyonlar ekranında telefon ya da isim yazınca eşleşen müşteriler listeleniyor. Müşteri seçilince "
          "rezervasyonları geliyor. Kişi sayısı, saat ve bölge girince de uygun masalar listeleniyor.",
          kod(q("MUSTERI_ARA_TELEFON"), q("MUSTERI_REZERVASYONLARI")))
    bolum(6, "View",
          "Üç view var: masa planı için <code>v_masa_durumu</code>, mutfak ekranı için <code>v_mutfak_kuyrugu</code>, "
          "rezervasyon listesi için <code>v_rezervasyon_detay</code>. Örnek olarak mutfak view'ını koyduk.",
          kod(parca("sql/03_views.sql", "CREATE VIEW v_mutfak_kuyrugu AS"), q("MUTFAK_KUYRUGU"))
          + resim(e["masalar"], "Salon ekranı (v_masa_durumu)") + resim(e["mutfak"], "Mutfak ekranı (v_mutfak_kuyrugu)"))
    bolum(7, "Index",
          "Müşteri aramasında iki index kullanıyoruz: telefon için <code>idx_musteri_telefon</code>, isim için "
          "<code>idx_musteri_ad</code>. Aramayı LIKE '0532%' gibi yaptığımız için <code>text_pattern_ops</code> gerekiyor. "
          "Tablo küçük olunca PostgreSQL index kullanmayabiliyor, o yüzden musteri tablosuna 1220 kayıt ekledik. "
          "Index'in kullanıldığı SQL panelindeki EXPLAIN çıktısından görülüyor.",
          kod(parca("sql/02_indexes.sql", "CREATE INDEX idx_musteri_telefon"),
              parca("sql/02_indexes.sql", "CREATE INDEX idx_musteri_ad"), q("MUSTERI_ARA_TELEFON"))
          + resim(e["rez_index"], "Telefonla arama, sağdaki EXPLAIN çıktısında idx_musteri_telefon kullanılıyor"))
    bolum(8, "Sequence",
          "<code>siparis_seq</code> 1001'den başlayıp adisyon numarasını, <code>urun_seq</code> 100'den başlayıp ürün kodunu veriyor. "
          "INSERT'te id göndermiyoruz, DEFAULT ile sequence'tan geliyor. Verilen numara ekranda çıkıyor.",
          kod(parca(T, "CREATE SEQUENCE urun_seq", "\n"), parca(T, "CREATE SEQUENCE siparis_seq", "\n"),
              "siparis_id  INTEGER  PRIMARY KEY DEFAULT nextval('siparis_seq')", q("SIPARIS_AC"), q("URUN_EKLE")))
    bolum(9, "UNION / INTERSECT / EXCEPT",
          "Üçünü de Raporlar ekranında kullandık. EXCEPT menüde olup seçilen tarihlerde hiç satılmayan ürünleri, UNION bir masanın "
          "o günkü rezervasyon ve adisyon hareketlerini, INTERSECT hem rezervasyonla gelmiş hem son günlerde sipariş vermiş müşterileri buluyor.",
          kod(q("SATILMAYANLAR"), q("MASA_GECMISI"), q("SADIK_MUSTERILER"))
          + resim(e["r_except"], "Satılmayan ürünler (EXCEPT)")
          + resim(e["r_union"], "Masa hareketleri (UNION)")
          + resim(e["r_intersect"], "Sadık müşteriler (INTERSECT)"))
    bolum(10, "Aggregate ve HAVING",
          "Garson performansı raporunda COUNT, SUM ve AVG var. Ekrandan girilen en az adisyon sayısı HAVING'e gidiyor, "
          "altında kalan garsonlar listede çıkmıyor.",
          kod(q("GARSON_PERFORMANSI")) + resim(e["r_garson"], "Garson performansı (HAVING)"))
    bolum(11, "3 SQL fonksiyonu, record ve cursor",
          "Ekrandan parametre alan dört fonksiyon var. <code>fn_adisyon</code> adisyonun dökümünü ve indirimli toplamı, "
          "<code>fn_en_cok_satanlar</code> iki tarih arasında en çok satanları, <code>fn_musait_masalar</code> uygun masaları, "
          "<code>fn_gunluk_ciro</code> o günün cirosunu veriyor. İlk ikisinde cursor ve record var. fn_adisyon'da cursor'ı OPEN, FETCH, CLOSE ile, "
          "fn_en_cok_satanlar'da FOR döngüsüyle kullandık.",
          kod(parca(F, "CREATE TYPE adisyon_satiri AS ("), fonksiyon(F, "fn_adisyon"),
              fonksiyon(F, "fn_en_cok_satanlar"), fonksiyon(F, "fn_musait_masalar"), fonksiyon(F, "fn_gunluk_ciro"))
          + resim(e["r_satan"], "En çok satanlar (fn_en_cok_satanlar)") + resim(e["r_ciro"], "Günlük ciro (fn_gunluk_ciro)"))
    bolum(12, "Trigger ve bilgilendirme mesajı",
          "Altı trigger var, ikisini buraya koyduk. İlki kalem eklenince, silinince ya da adedi değişince adisyon toplamını güncelliyor. "
          "İkincisi rezervasyonun saatini, kapasitesini ve çakışmasını kontrol ediyor. Mesajlar <code>RAISE NOTICE</code> ile geliyor, "
          "uygulama bunları alıp sol altta gösteriyor. Kurala uymayan işlemde <code>RAISE EXCEPTION</code> işlemi iptal ediyor, sebebi yine ekranda çıkıyor.",
          kod(fonksiyon("sql/05_triggers.sql", "trg_fn_kalem_toplam"), tetik("trg_kalem_toplam"),
              fonksiyon("sql/05_triggers.sql", "trg_fn_rezervasyon_kontrol"), tetik("trg_rezervasyon_kontrol"))
          + resim(e["rez_trigger"], "Aynı masaya yakın saatte ikinci rezervasyonu trigger engelliyor"))
    bolum(13, "En az 2 farklı rol ve yetki",
          "Üç rol var: admin, garson, mutfak. Her birinin veritabanında da rolü var (tf_admin, tf_garson, tf_mutfak). "
          "Uygulama her işlemde <code>SET LOCAL ROLE</code> ile giriş yapan kişinin rolüne geçiyor. Yani yetkiyi sadece ekranda değil, "
          "GRANT ile veritabanında da kontrol ediyoruz. Örneğin garson fiyat değiştirmeyi denerse PostgreSQL izin vermiyor.",
          kod(parca("sql/06_roles.sql", "-- garson\n", "-- garson menüyü değiştiremez, raporları göremez"),
              parca("sql/06_roles.sql", "GRANT SELECT ON v_mutfak_kuyrugu TO tf_mutfak;", "ON siparis_kalemi TO tf_mutfak;\nGRANT UPDATE (durum)                       ON siparis_kalemi TO tf_mutfak;"),
              parca("sql/06_roles.sql", "GRANT tf_admin, tf_garson, tf_mutfak TO tf_app;", "\n"),
              "SET LOCAL ROLE tf_garson;   -- app/db.py: her işlemin başında")
          + resim(e["menu_garson"], "Garson fiyatı düzenlemeye çalışınca PostgreSQL reddediyor")
          + resim(e["yonetim"], "Yönetim ekranında rollerin tablo yetkileri"))

    # urun ile siparis_kalemi yan yana sığıyor
    sirali = sorted(tablolar, key=lambda t: ["personel", "masa", "musteri", "kategori", "urun", "siparis_kalemi", "siparis",
                                             "rezervasyon", "islem_log"].index(t[0]))
    tablo_resimleri = "".join(tablo_resmi(yol, f"{ad} tablosu ({n} kayıt)") for ad, n, yol in sirali)
    uyeler = "".join("<tr><td>{}</td><td>{}</td></tr>".format(*map(html.escape, u.split(" — ")))
                     for u in GRUP["uyeler"])

    sayfa = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>TableFlow Proje Raporu</title>
<style>
 @page {{ size: A4; margin: 16mm 14mm; }}
 body {{ font-family: Helvetica, Arial, sans-serif; color:#1d2433; font-size: 11pt; line-height: 1.45; }}
 h1 {{ font-size: 26pt; margin: 0 0 6pt; }} h2 {{ font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 2px solid #1d2433; padding-bottom: 3pt; }}
 .no {{ display:inline-block; background:#d9562b; color:#fff; border-radius: 6px; padding: 0 7px; margin-right: 8px; font-size: 12pt; }}
 .kapak {{ height: 262mm; display:flex; flex-direction:column; align-items:center; text-align:center; page-break-after: always; }}
 .kapak .logo {{ width: 40mm; border: none; border-radius: 0; margin-top: 8mm; }}
 .kapak .bolum {{ font-size: 15pt; margin-top: 6mm; color:#1b2a59; }}
 .kapak .ders {{ font-size: 17pt; margin-top: 22mm; }}
 .kapak .tur {{ font-size: 12pt; color:#6b7486; margin-top: 2mm; letter-spacing: .04em; }}
 .kapak h1 {{ font-size: 34pt; margin: 18mm 0 2mm; color:#1b2a59; }}
 .kapak .konu {{ font-size: 15pt; }}
 .kapak .uyeler {{ margin-top: auto; }} .kapak .alt {{ color:#6b7486; font-size: 11pt; margin-bottom: 3mm; }}
 .kapak .uyeler table {{ border-collapse: collapse; font-size: 12.5pt; margin: 0 auto; }}
 .kapak .uyeler td {{ padding: 2pt 10pt; text-align: left; }}
 .kapak .tarih {{ color:#6b7486; font-size: 11pt; margin: 10mm 0 4mm; }}
 pre {{ background:#141a26; color:#e3e7f1; padding: 8pt 10pt; border-radius: 6px; font-size: 7.6pt; line-height:1.3; margin: 5pt 0; white-space: pre-wrap; break-inside: avoid; }}
 pre.uzun {{ break-inside: auto; orphans: 8; widows: 8; -webkit-box-decoration-break: clone; box-decoration-break: clone; }}
 code {{ font-family: Menlo, Consolas, monospace; }} p code, li code, td code {{ background:#eef0f4; padding: 0 3px; border-radius:3px; font-size: 9.5pt; }}
 figure {{ margin: 7pt 0; break-inside: avoid; }}
 .kirp {{ overflow: hidden; border: 1px solid #d5d9e0; border-radius: 6px; }} .kirp img {{ max-width: none; border: none; border-radius: 0; display: block; }}
 .yan {{ display: flex; flex-wrap: wrap; column-gap: 4mm; align-items: flex-end; }} .yan figure {{ margin: 4pt 0; }}
 img {{ max-width: 100%; border: 1px solid #d5d9e0; border-radius: 6px; }}
 figcaption {{ font-size: 9pt; color:#6b7486; margin-top: 3pt; }}
 .req {{ background:#fbf1d9; border-left: 4px solid #c58a12; padding: 6pt 9pt; }}
 table.mini {{ border-collapse: collapse; font-size: 9pt; }} table.mini td, table.mini th {{ border:1px solid #d5d9e0; padding: 3pt 6pt; text-align: center; }}
 h2, h3, .req, p.ac {{ break-after: avoid; }} p {{ break-inside: avoid; }} .req {{ break-inside: avoid; margin: 6pt 0; }}
 h3 {{ font-size: 12.5pt; margin: 14pt 0 5pt; color:#0f3b63; }}
 figure.d img {{ border: none; border-radius: 0; }}
 table.tas {{ border-collapse: collapse; width: 100%; font-size: 9pt; margin: 6pt 0; }}
 table.tas tr {{ break-inside: avoid; }}
 table.tas th {{ background:#c9cdd6; text-align:left; }} table.tas td, table.tas th {{ border:1px solid #555; padding: 3pt 6pt; vertical-align: top; }}
 table.tas tr:nth-child(odd) td {{ background:#eef0f4; }}
 ul.gerek li {{ margin-bottom: 4pt; }}
 p.sema {{ font-family: 'Times New Roman', serif; font-size: 11pt; line-height: 1.45; }}
</style></head><body>
<div class="kapak">
  <img class="logo" src="ytu_logo.jpg" alt="Yıldız Teknik Üniversitesi">
  <div class="bolum">{html.escape(GRUP['bolum'])}</div>
  <div class="ders"><b>{html.escape(GRUP['ders_kodu'])}</b>&emsp;{html.escape(GRUP['ders'])}</div>
  <div class="tur">Dönem Projesi Raporu</div>
  <h1>TableFlow</h1>
  <div class="konu">Restoran Masa ve Sipariş Yönetim Sistemi</div>
  <div class="uyeler"><div class="alt">Grup üyeleri</div><table>{uyeler}</table></div>
  <div class="tarih">{html.escape(GRUP['donem'])} · {date.today():%d.%m.%Y}</div>
</div>

<section><h2>Proje özeti</h2>
<p>TableFlow, restoran için yaptığımız masa, sipariş ve rezervasyon takip uygulaması. Salon ekranında masaların boş, dolu
ya da rezerve olduğu görülüyor. Garson masaya sipariş giriyor, sipariş mutfak ekranına düşüyor. Müşteri için rezervasyon
alınabiliyor. Yönetici günlük ciroyu ve en çok satan ürünleri görebiliyor.</p>
<p>İş kurallarının çoğunu veritabanına koyduk (kısıt, trigger, fonksiyon, rol). Trigger'ların gönderdiği mesajlar ekranın
sol altında çıkıyor. Üst menüdeki SQL bağlantısına ya da <code>`</code> tuşuna basınca o ekranın sorguları açılıyor.</p>
<ul>
<li><b>Salon</b>: masa planı. Masaya tıklayınca adisyon sağdan açılıyor. Ürün ekleme, adet değiştirme, silme, servis, indirim ve hesap kapatma burada</li>
<li><b>Rezervasyonlar</b>: müşteri arama, uygun masa bulma, rezervasyon yapma</li>
<li><b>Mutfak</b>: bekleyen, hazırlanan ve hazır kalemler</li>
<li><b>Menü</b>: ürünler ve kategoriler. Sadece yönetici değiştirebiliyor, garson bakabiliyor</li>
<li><b>Raporlar</b> ve <b>Yönetim</b>: sadece yönetici görüyor. Yönetim'de personel, masalar, rol yetkileri ve işlem günlüğü var</li>
</ul>
<p>PostgreSQL 17 ve Python (FastAPI) kullandık. Sorguları ORM kullanmadan SQL olarak yazdık.</p>
{resim(e['giris'], 'Giriş ekranı')}
</section>

{tasarim_bolumu()}

<section><h2>Tablolar</h2><div class="yan">{tablo_resimleri}</div></section>

{''.join(bolumler)}

<section><h2>Çalıştırma</h2>
<pre><code>python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PGUSER=postgres ./scripts/setup_db.sh
./run.sh</code></pre>
<p>Sonra http://127.0.0.1:8000 adresi açılıyor. <code>setup_db.sh</code> sadece tableflow veritabanını silip baştan kuruyor.
PostgreSQL farklı porttaysa <code>PGPORT=5433</code> gibi verilebilir. Windows'ta <code>scripts\\setup_db.bat</code> var.</p>
<p>Giriş için: admin / admin123, ayse / garson123, mutfak / mutfak123</p></section>
</body></html>"""
    (DOCS / "rapor.html").write_text(sayfa, encoding="utf-8")
    pdf = DOCS / "TableFlow_Rapor.pdf"
    chrome("--no-pdf-header-footer", f"--print-to-pdf={pdf}", (DOCS / "rapor.html").as_uri())
    print("rapor:", pdf)


if __name__ == "__main__":
    sadece_metin() if "--metin" in sys.argv else main()
