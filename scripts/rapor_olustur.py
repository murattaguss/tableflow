"""Proje raporunu üretir: ekran görüntüleri + tablo görüntüleri + docs/TableFlow_Rapor.pdf

Gerekenler: uygulama http://127.0.0.1:8000 adresinde çalışıyor olmalı, Google Chrome kurulu olmalı.
Kullanım:   .venv/bin/python scripts/rapor_olustur.py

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
import subprocess
import sys
import urllib.parse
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
    return "".join(f"<pre><code>{html.escape(b)}</code></pre>" for b in bloklar)


def resim(yol: str, alt: str) -> str:
    return f'<figure><img src="{yol}" alt="{html.escape(alt)}"><figcaption>{html.escape(alt)}</figcaption></figure>'


def tablo(basliklar: list[str], satirlar: list[list[str]]) -> str:
    bas = "".join(f"<th>{b}</th>" for b in basliklar)
    govde = "".join("<tr>" + "".join(f"<td>{h}</td>" for h in r) + "</tr>" for r in satirlar)
    return f"<table class='tas'><tr>{bas}</tr>{govde}</table>"


def diyagram(yol: str, alt: str) -> str:
    return f'<figure class="d"><img src="{yol}" alt="{html.escape(alt)}"><figcaption>{html.escape(alt)}</figcaption></figure>'


def tasarim_bolumu() -> str:
    """Hafta 9-10 slaytlarındaki sırayla: gereksinim → varlık/bağıntı → ER → EER → tablolara dönüşüm → şema"""
    gereksinim = [
        "Restoranın masaları numara, kapasite (2–12 kişi) ve bölge (salon, bahçe, teras) ile tutulur; her masanın "
        "anlık durumu <i>boş</i>, <i>dolu</i> ya da <i>rezerve</i> olarak izlenir.",
        "Menü kategorilere ayrılır. Her ürün tek bir kategoridedir; fiyatı ve hazırlama süresi vardır. "
        "İçinde ürün olan kategori silinemez.",
        "Garson bir masaya adisyon (sipariş) açar. Bir masada aynı anda yalnızca bir açık adisyon olabilir. "
        "Adisyon isteğe bağlı olarak kayıtlı bir müşteriye bağlanabilir.",
        "Adisyona menüden kalemler eklenir. Kalem, eklendiği andaki fiyatı saklar ve mutfakta "
        "<i>bekliyor → hazırlanıyor → hazır → servis</i> durumlarından geçer. Aynı ürün farklı notla iki kez eklenebilir.",
        "Hesap kapatılırken ödeme türü (nakit / kart) ve %0–50 arası indirim girilir; adisyon toplamı kalemlerden hesaplanır.",
        "Müşteri telefon numarasıyla tanınır (tekil). Rezervasyon belirli bir masa, gün ve saat için yapılır; "
        "aynı masaya 2 saat içinde ikinci rezervasyon alınmaz.",
        "Personel yönetici, garson ya da mutfak rolündedir; her rol farklı ekranlara ve tablolara erişir.",
        "Önemli işlemler bir işlem günlüğüne yazılır. Günlük ciro ve en çok satan ürünler raporlanır.",
    ]
    bagintilar = [
        ["AIT", "URUN – KATEGORI", "N : 1", "URUN tam", "Her ürün tek bir kategoridedir, kategorisiz ürün olmaz."],
        ["SECILEN", "SIPARIS_KALEMI – URUN", "N : 1", "KALEM tam", "Her kalem menüden bir ürünü gösterir."],
        ["ICERIR", "SIPARIS – SIPARIS_KALEMI", "1 : N", "KALEM tam", "Kalem adisyonsuz var olamaz; adisyon silinince kalemleri de silinir."],
        ["MASADA", "SIPARIS – MASA", "N : 1", "SIPARIS tam", "Her adisyon bir masada açılır; bir masada zaman içinde çok adisyon olur."],
        ["ALIR", "SIPARIS – PERSONEL", "N : 1", "SIPARIS tam", "Adisyonu bir personel (garson) açar."],
        ["ADINA", "SIPARIS – MUSTERI", "N : 1", "kısmi", "Adisyon müşteriye bağlanmak zorunda değildir."],
        ["AYRILIR", "REZERVASYON – MASA", "N : 1", "REZERVASYON tam", "Her rezervasyon tek bir masa içindir."],
        ["YAPAR", "REZERVASYON – MUSTERI", "N : 1", "REZERVASYON tam", "Rezervasyonu kayıtlı bir müşteri yapar."],
    ]
    donusum = [
        ["Güçlü varlık", "Aynı niteliklerle bir tablo", "KATEGORI, URUN, MASA, PERSONEL, MUSTERI, SIPARIS, SIPARIS_KALEMI, REZERVASYON, ISLEM_LOG"],
        ["N:1 / 1:N ilişki", "“Çok” tarafına FK", "AIT → urun.kategori_id · SECILEN → siparis_kalemi.urun_id · ICERIR → siparis_kalemi.siparis_id · "
         "MASADA → siparis.masa_id · ALIR → siparis.personel_id · ADINA → siparis.musteri_id · AYRILIR → rezervasyon.masa_id · YAPAR → rezervasyon.musteri_id"],
        ["Tam katılım", "FK <code>NOT NULL</code>", "urun.kategori_id, siparis.masa_id, siparis.personel_id, siparis_kalemi.siparis_id, rezervasyon.masa_id …"],
        ["Kısmi katılım", "FK NULL olabilir", "siparis.musteri_id (<code>ON DELETE SET NULL</code>)"],
        ["Varoluş bağımlılığı", "<code>ON DELETE CASCADE</code>", "siparis_kalemi → siparis"],
        ["Silinmemesi gereken bağ", "<code>ON DELETE RESTRICT</code>", "urun → kategori, siparis → masa / personel, siparis_kalemi → urun"],
        ["Türetilmiş nitelik", "Normalde yazılmaz, sorguda hesaplanır", "toplam_tutar ( ) trigger ile güncel tutulur (trg_kalem_toplam); "
         "odenen_tutar ( ) <code>GENERATED ALWAYS AS … STORED</code>. Ekranlarda sık okunduğu için saklandı."],
        ["SIPARIS – URUN (M:N)", "Ayrı tablo", "SIPARIS_KALEMI(adet, birim_fiyat, durum …). Aynı ürün aynı adisyonda iki kez olabildiği için "
         "PK (siparis_id, urun_id) yerine kalem_id seçildi."],
        ["MUSTERI – MASA (M:N)", "Ayrı tablo", "REZERVASYON(zaman, kisi_sayisi, durum …); aynı müşteri aynı masayı farklı günlerde ayırabilir."],
        ["Uzmanlaşma (disjoint, total)", "Alt sınıfların kendi niteliği yoksa tek tablo + tip niteliği",
         "personel.rol <code>CHECK (rol IN ('admin','garson','mutfak'))</code>; alt sınıf farkı veritabanı rolleriyle (GRANT)"],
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
<p>Ders kitabı (Silberschatz) notasyonu: varlık kümesi dikdörtgen, ilişki kümesi baklava; ok “en fazla bir”,
çift çizgi tam katılım, altı çizili nitelik birincil anahtar, <i>( )</i> türetilmiş nitelik. Çizgilerin üzerindeki
<i>min..maks</i> değerleri her varlığın ilişkiye kaç kez katıldığını gösterir. ER diyagramında yabancı anahtar
yazılmaz; ilişkiler tablolara dönüştürülürken eklenir.</p>
{diyagram("diyagram/er_kitap.svg", "Şekil 1 – TableFlow ER diyagramı")}
</section>

<section><h2>EER: personel uzmanlaşması</h2>
<p>Personel üç alt sınıfa ayrılır. Uzmanlaşma <b>disjoint</b> (bir personel tek bir roldedir) ve <b>total</b>
(rolü olmayan personel yoktur); hangi alt sınıfa ait olduğunu <code>rol</code> niteliği belirler. Alt sınıfların
kendine özgü niteliği olmadığı için ayrı tablo açılmadı; fark, uygulamadaki ekranlar ve veritabanındaki rol
yetkileriyle (tf_admin, tf_garson, tf_mutfak) sağlanır.</p>
{diyagram("diyagram/eer_personel.svg", "Şekil 2 – PERSONEL uzmanlaşması")}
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

<section>{diyagram("diyagram/sema.svg", "Şekil 3 – İlişkisel şema; oklar yabancı anahtarlardan başvurdukları birincil anahtara gider")}</section>
<section>{diyagram("er_diagram.svg", "Şekil 4 – İlişkisel şema diyagramı, crow’s foot (karga ayağı) gösterimi: sütun tipleri, PK / FK / UNIQUE")}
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
        e["r_garson"] = ekran("11_rapor_garson_having", "/raporlar?sekme=garson", admin, 650)
        e["r_except"] = ekran("12_rapor_except", "/raporlar?sekme=satilmayan", admin, 650)
        e["r_union"] = ekran("13_rapor_union", f"/raporlar?sekme=gecmis&masa_id=3&gecmis_tarihi={date.today()}", admin, 700)
        e["r_intersect"] = ekran("14_rapor_intersect", "/raporlar?sekme=sadik", admin, 750)
        e["yonetim"] = ekran("15_yonetim", "/yonetim?sekme=yetki", admin, 900)
    finally:
        STATIC_GECICI.unlink(missing_ok=True)

    tablolar = tablo_goruntuleri()
    rapor_html(e, tablolar)


def rapor_html(e: dict, tablolar: list) -> None:
    T = "sql/01_tables.sql"
    F = "sql/04_functions.sql"
    bolumler = []

    def bolum(no, baslik, aciklama, icerik):
        bolumler.append(f'<section><h2><span class="no">{no}</span>{baslik}</h2><p class="req">{aciklama}</p>{icerik}</section>')

    tablo_ozet = "".join(f"<tr><td><code>{a}</code></td><td class='n'>{n}</td></tr>" for a, n, _ in tablolar)
    bolum(1, "En az 4 tablo, her tabloda en az 10 kayıt",
          "Veritabanında 9 tablo vardır; tümünde 10'dan fazla kayıt bulunur (sql/07_seed.sql).",
          f"<table class='mini'><tr><th>Tablo</th><th>Kayıt</th></tr>{tablo_ozet}</table>")
    bolum(2, "Primary key ve foreign key kısıtları",
          "Her tablonun PRIMARY KEY'i vardır; 8 FOREIGN KEY ilişkisi ER diyagramındaki ilişkilere karşılık gelir.",
          kod(parca(T, "CREATE TABLE siparis (", ");\n"), parca(T, "CREATE TABLE siparis_kalemi (", ");\n")))
    bolum(3, "Silme kısıtı ve sayı kısıtı",
          "Silme kısıtı: <code>ON DELETE RESTRICT</code> (ürünü olan kategori, siparişte geçen ürün, siparişi olan "
          "personel silinemez). Sayı kısıtları: <code>CHECK</code> ile kapasite 2–12, fiyat &gt; 0, adet 1–20, indirim 0–50. "
          "Arayüzde Menü › Kategoriler › sil ve Sipariş › Adet ile tetiklenir.",
          kod(parca(T, "CREATE TABLE urun (", ");\n"), parca(T, "CREATE TABLE masa (", ");\n"))
          + resim(e["menu"], "Menü: ürünü olan 'Tatlılar' kategorisini silme denemesi → ON DELETE RESTRICT mesajı"))
    bolum(4, "Arayüzden insert, update, delete",
          "Sipariş ekranında kalem ekleme (INSERT), adet değiştirme (UPDATE), kalem silme (DELETE); ayrıca menü, "
          "rezervasyon ve personel ekranlarında ekleme/güncelleme/silme vardır (app/queries.py).",
          kod(q("KALEM_EKLE"), q("KALEM_ADET"), q("KALEM_SIL"), q("URUN_GUNCELLE"), q("REZERVASYON_EKLE"))
          + resim(e["siparis"], "Adisyon çekmecesi: ürün eklenince trigger mesajı sol altta bildirim olarak görünür"))
    bolum(5, "Girilen değere göre sonuç listeleyen sorgu",
          "Rezervasyon ekranında telefon ya da isim girilir, eşleşen müşteriler listelenir; seçilen müşterinin "
          "rezervasyonları view'dan gelir. Kişi sayısı / saat / bölge girilerek uygun masalar listelenir.",
          kod(q("MUSTERI_ARA_TELEFON"), q("MUSTERI_REZERVASYONLARI")))
    bolum(6, "Arayüzden çağrılan view",
          "Üç view vardır: masa planı (<code>v_masa_durumu</code>), mutfak ekranı (<code>v_mutfak_kuyrugu</code>), "
          "rezervasyon listesi (<code>v_rezervasyon_detay</code>).",
          kod(parca("sql/03_views.sql", "CREATE VIEW v_mutfak_kuyrugu AS"), q("MUTFAK_KUYRUGU"))
          + resim(e["masalar"], "Salon ekranı: masa planı (v_masa_durumu)") + resim(e["mutfak"], "Mutfak ekranı (v_mutfak_kuyrugu)"))
    bolum(7, "Index ve index üzerinden arama",
          "Müşteri araması <code>idx_musteri_telefon</code> (telefon text_pattern_ops) ve <code>idx_musteri_ad</code> "
          "(lower(ad_soyad) ifade index'i) üzerinden çalışır. musteri tablosunda 1.220 kayıt vardır; arayüz aramanın "
          "EXPLAIN planını gösterir ve kullanılan index'in adını yazar.",
          kod(parca("sql/02_indexes.sql", "CREATE INDEX idx_musteri_telefon"),
              parca("sql/02_indexes.sql", "CREATE INDEX idx_musteri_ad"), q("MUSTERI_ARA_TELEFON"))
          + resim(e["rez_index"], "Telefonla müşteri arama; geliştirici panelindeki EXPLAIN planı idx_musteri_telefon index'ini gösteriyor"))
    bolum(8, "Sequence ile otomatik değer",
          "<code>siparis_seq</code> (1001'den) sipariş numarasını, <code>urun_seq</code> (100'den) ürün kodunu üretir. "
          "Arayüzden INSERT'te id verilmez; sequence DEFAULT ile atar ve yeni numara ekranda gösterilir.",
          kod(parca(T, "CREATE SEQUENCE urun_seq", "\n"), parca(T, "CREATE SEQUENCE siparis_seq", "\n"),
              "siparis_id  INTEGER  PRIMARY KEY DEFAULT nextval('siparis_seq')", q("SIPARIS_AC"), q("URUN_EKLE")))
    bolum(9, "UNION / INTERSECT / EXCEPT",
          "Üçü de kullanılır: masa hareket geçmişi (UNION), satılmayan ürünler (EXCEPT), sadık müşteriler (INTERSECT).",
          kod(q("SATILMAYANLAR"), q("MASA_GECMISI"), q("SADIK_MUSTERILER"))
          + resim(e["r_except"], "Raporlar › Satılmayan Ürünler (EXCEPT)")
          + resim(e["r_union"], "Raporlar › Masa Hareketleri (UNION)")
          + resim(e["r_intersect"], "Raporlar › Sadık Müşteriler (INTERSECT)"))
    bolum(10, "Aggregate fonksiyonlar ve HAVING",
          "Garson performansı COUNT, SUM, AVG kullanır; alt sınırı arayüzden girilen HAVING koşuluyla süzülür.",
          kod(q("GARSON_PERFORMANSI")) + resim(e["r_garson"], "Raporlar › Personel Performansı (HAVING)"))
    bolum(11, "Parametreli 3+ fonksiyon, record ve cursor",
          "Dört fonksiyon arayüzden parametre alır. <code>fn_adisyon</code> parametreli cursor'u OPEN/FETCH/CLOSE ile, "
          "<code>fn_en_cok_satanlar</code> FOR ... IN cursor ile dolaşır; ikisi de RECORD kullanır, fn_adisyon "
          "CREATE TYPE ile tanımlı <code>adisyon_satiri</code> döndürür.",
          kod(parca(F, "CREATE TYPE adisyon_satiri AS ("), fonksiyon(F, "fn_adisyon"),
              fonksiyon(F, "fn_en_cok_satanlar"), fonksiyon(F, "fn_musait_masalar"), fonksiyon(F, "fn_gunluk_ciro"))
          + resim(e["r_satan"], "Popüler Ürün Analizi: fn_en_cok_satanlar (cursor + record)") + resim(e["r_ciro"], "Gün Sonu Z-Raporu: fn_gunluk_ciro (ROLLUP)"))
    bolum(12, "2 trigger, arayüzden tetikleme ve bilgilendirme mesajı",
          "Altı trigger vardır. Mesajlar <code>RAISE NOTICE</code> ile gönderilir; uygulama psycopg notice handler ile "
          "yakalayıp \"Trigger\" bildirimi olarak gösterir. Kural ihlalinde <code>RAISE EXCEPTION</code> işlemi geri alır.",
          kod(fonksiyon("sql/05_triggers.sql", "trg_fn_kalem_toplam"), tetik("trg_kalem_toplam"),
              fonksiyon("sql/05_triggers.sql", "trg_fn_rezervasyon_kontrol"), tetik("trg_rezervasyon_kontrol"))
          + resim(e["rez_trigger"], "Çakışan rezervasyonu trigger engelledi"))
    bolum(13, "En az 2 farklı rol ve yetki",
          "Uygulamada admin, garson ve mutfak profilleri vardır. Her profil bir veritabanı rolüne karşılık gelir "
          "(tf_admin, tf_garson, tf_mutfak); uygulama her işlemde <code>SET LOCAL ROLE</code> ile o role geçer, böylece "
          "yetkiyi PostgreSQL de GRANT'lerle ayrıca denetler.",
          kod(parca("sql/06_roles.sql", "-- garson\n", "-- garson menüyü değiştiremez, raporları göremez"),
              parca("sql/06_roles.sql", "GRANT SELECT ON v_mutfak_kuyrugu TO tf_mutfak;", "ON siparis_kalemi TO tf_mutfak;\nGRANT UPDATE (durum)                       ON siparis_kalemi TO tf_mutfak;"),
              parca("sql/06_roles.sql", "GRANT tf_admin, tf_garson, tf_mutfak TO tf_app;", "\n"),
              "SET LOCAL ROLE tf_garson;   -- app/db.py: her işlemin başında")
          + resim(e["menu_garson"], "Garson menüde 'Fiyatı düzenle'ye bastı → PostgreSQL (tf_garson) yetkiyi reddetti")
          + resim(e["yonetim"], "Yönetim › Rol yetkileri: tablo/kolon bazlı GRANT'lar ve sequence durumu"))

    tablo_resimleri = "".join(resim(yol, f"{ad} tablosu ({n} kayıt)") for ad, n, yol in tablolar)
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
 pre {{ background:#141a26; color:#e3e7f1; padding: 8pt 10pt; border-radius: 6px; font-size: 8.2pt; line-height:1.35; white-space: pre-wrap; page-break-inside: avoid; }}
 code {{ font-family: Menlo, Consolas, monospace; }} p code, li code, td code {{ background:#eef0f4; padding: 0 3px; border-radius:3px; font-size: 9.5pt; }}
 figure {{ margin: 10pt 0; page-break-inside: avoid; }} img {{ max-width: 100%; border: 1px solid #d5d9e0; border-radius: 6px; }}
 figcaption {{ font-size: 9pt; color:#6b7486; margin-top: 3pt; }}
 .req {{ background:#fbf1d9; border-left: 4px solid #c58a12; padding: 6pt 9pt; }}
 table.mini {{ border-collapse: collapse; }} table.mini td, table.mini th {{ border:1px solid #d5d9e0; padding: 3pt 9pt; }} .n {{ text-align:right; }}
 section {{ page-break-before: always; }}
 h3 {{ font-size: 12.5pt; margin: 14pt 0 5pt; color:#0f3b63; }}
 figure.d img {{ border: none; border-radius: 0; }}
 table.tas {{ border-collapse: collapse; width: 100%; font-size: 9.6pt; margin: 6pt 0; page-break-inside: avoid; }}
 table.tas th {{ background:#c9cdd6; text-align:left; }} table.tas td, table.tas th {{ border:1px solid #555; padding: 3pt 6pt; vertical-align: top; }}
 table.tas tr:nth-child(odd) td {{ background:#eef0f4; }}
 ul.gerek li {{ margin-bottom: 4pt; }}
 p.sema {{ font-family: 'Times New Roman', serif; font-size: 11.5pt; line-height: 1.7; }}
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

<section style="page-break-before:auto"><h2>Proje özeti</h2>
<p>TableFlow; masaların boş/dolu/rezerve durumunu izleyen, müşteriler için rezervasyon alan, garsonların masalara sipariş
girdiği, siparişlerin mutfak ekranına düştüğü ve günlük ciro ile en çok satan ürünlerin raporlandığı bir restoran
uygulamasıdır. İş kurallarının büyük bölümü veritabanında (kısıtlar, trigger'lar, fonksiyonlar, roller) uygulanır;
arayüz bu nesneleri iş akışlarının içinde çağırır (ör. "Hesabı kapat", "Gün Sonu Z-Raporu"). Trigger'ların
gönderdiği bilgi mesajları sol altta bildirim olarak görünür. Sunumda her ekranın çalıştırdığı SQL, üst menüdeki SQL bağlantısıyla açılan
geliştirici panelinde (ya da <code>`</code> tuşu) gösterilebilir.</p>
<ul>
<li><b>Salon</b> (garson, yönetici): masa planı; masaya tıklayınca sağdan açılan adisyon çekmecesi</li>
<li><b>Adisyon çekmecesi</b>: masa açma, menüden ürün ekleme, adet değiştirme, silme, servis, indirim, hesap kapatma</li>
<li><b>Mutfak</b> (mutfak): bekleyen / hazırlanan / hazır kalemler</li>
<li><b>Rezervasyonlar</b>: müşteri arama (index), uygun masa bulma (fonksiyon), rezervasyon (trigger)</li>
<li><b>Menü</b> (yönetici yazar, garson okur), <b>Raporlar</b> ve <b>Yönetim</b> (yalnız yönetici: personel, masalar, rol yetkileri, işlem günlüğü)</li>
</ul>
<p>Kullanılan teknolojiler: PostgreSQL 17 · Python (FastAPI, SQLAlchemy Core, psycopg 3) · Jinja2 şablonları ve özel CSS.</p>
{resim(e['giris'], 'Giriş ekranı')}
</section>

{tasarim_bolumu()}

<section><h2>Tablolar</h2>{tablo_resimleri}</section>

{''.join(bolumler)}

<section><h2>Kurulum ve çalıştırma</h2>
<pre><code>python3 -m venv .venv &amp;&amp; .venv/bin/pip install -r requirements.txt
PGUSER=postgres ./scripts/setup_db.sh          # tableflow veritabanını kurar (Windows: scripts\\setup_db.bat)
.venv/bin/uvicorn app.main:app                 # http://127.0.0.1:8000</code></pre>
<p>Örnek hesaplar: admin / admin123 · ayse / garson123 · mutfak / mutfak123</p></section>
</body></html>"""
    (DOCS / "rapor.html").write_text(sayfa, encoding="utf-8")
    pdf = DOCS / "TableFlow_Rapor.pdf"
    chrome("--no-pdf-header-footer", f"--print-to-pdf={pdf}", (DOCS / "rapor.html").as_uri())
    print("rapor:", pdf)


if __name__ == "__main__":
    main()
