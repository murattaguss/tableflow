"""Rezervasyon ekranı: müşteri arama (index), uygun masa bulma (fonksiyon),
rezervasyon kaydı (trigger) ve günün rezervasyon listesi (view)."""
import re
from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Request

from .. import queries as Q
from ..web import db_islem, flash, oku, render, rol, tr_baslik, yonlendir

router = APIRouter()


def _like_desen(metin: str) -> str:
    """Kullanıcı girdisini LIKE önek desenine çevirir (% ve _ kaçışlanır)."""
    kacisli = metin.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return kacisli + "%"


def _tarih(deger: str | None, varsayilan: date) -> date:
    try:
        return date.fromisoformat(deger) if deger else varsayilan
    except ValueError:
        return varsayilan


def _saat(deger: str | None, varsayilan: time) -> time:
    try:
        return time.fromisoformat(deger) if deger else varsayilan
    except ValueError:
        return varsayilan


@router.get("/rezervasyon")
def rezervasyon(request: Request, q: str = "", musteri_id: int | None = None,
                kisi: int | None = None, gun: str | None = None, saat: str | None = None,
                bolge: str = "", liste_tarihi: str | None = None,
                user=rol("admin", "garson")):
    bugun = date.today()
    varsayilan_saat = time(20, 0) if datetime.now().hour < 19 else time(21, 0)
    secili_gun = _tarih(gun, bugun if datetime.now().hour < 21 else bugun + timedelta(days=1))
    secili_saat = _saat(saat, varsayilan_saat)
    listele = _tarih(liste_tarihi, bugun)

    q = q.strip()
    arama, plan, arama_sql = [], [], None
    musteri, musteri_rez, musait = None, [], None

    def veri(t):
        nonlocal arama, plan, arama_sql, musteri, musteri_rez, musait
        if q:
            rakamlar = "".join(ch for ch in q if ch.isdigit())
            if rakamlar and len(rakamlar) >= len(q.replace(" ", "")) - 1:
                if rakamlar.startswith("5"):
                    rakamlar = "0" + rakamlar
                arama_sql, desen = Q.MUSTERI_ARA_TELEFON, _like_desen(rakamlar)
            else:
                arama_sql, desen = Q.MUSTERI_ARA_AD, _like_desen(q)
            arama = t.all(arama_sql, desen=desen)
            if not arama and arama_sql == Q.MUSTERI_ARA_AD:
                desen = _like_desen(tr_baslik(q))
                arama = t.all(arama_sql, desen=desen)
            plan = t.explain(arama_sql, desen=desen)
        if musteri_id:
            musteri = t.one(Q.MUSTERI_BILGI, musteri_id=musteri_id)
            musteri_rez = t.all(Q.MUSTERI_REZERVASYONLARI, musteri_id=musteri_id)
        return t.all(Q.GUNUN_REZERVASYONLARI, tarih=listele)

    gunun = oku(request, user, veri, [])

    if kisi:
        zaman = datetime.combine(secili_gun, secili_saat)
        musait = oku(request, user, lambda t: t.all(Q.MUSAIT_MASALAR, kisi=kisi, zaman=zaman,
                                                    bolge=bolge or None), [])

    # "Index Scan using idx on tablo" ya da "Bitmap Index Scan on idx"
    bulunan = re.search(r"Index (?:Only )?Scan (?:Backward )?(?:using|on) (\w+)", "\n".join(plan))
    index_adi = bulunan.group(1) if bulunan else None

    durum = {"q": q, "musteri_id": musteri_id or "", "kisi": kisi or "", "gun": secili_gun.isoformat(),
             "saat": secili_saat.strftime("%H:%M"), "bolge": bolge, "liste_tarihi": listele.isoformat()}

    sorgular = [("Müşteri ara (index)", arama_sql or Q.MUSTERI_ARA_TELEFON),
                ("Müşterinin rezervasyonları (view)", Q.MUSTERI_REZERVASYONLARI),
                ("Uygun masalar (fonksiyon)", Q.MUSAIT_MASALAR),
                ("Rezervasyon ekle (INSERT → trigger)", Q.REZERVASYON_EKLE),
                ("Günün rezervasyonları (view)", Q.GUNUN_REZERVASYONLARI),
                ("Durum güncelle (UPDATE → trigger)", Q.REZERVASYON_DURUM)]

    return render(request, "rezervasyon.html", arama=arama, plan=plan, index_adi=index_adi,
                  musteri=musteri, musteri_rez=musteri_rez, musait=musait, gunun=gunun,
                  durum=durum, secili_gun=secili_gun, listele=listele, sorgular=sorgular,
                  bugun=bugun)


def _geri(**params) -> str:
    return "/rezervasyon?" + urlencode({k: v for k, v in params.items() if v not in (None, "")})


@router.post("/rezervasyon/musteri")
def musteri_ekle(request: Request, ad_soyad: str = Form(...), telefon: str = Form(...),
                 user=rol("admin", "garson")):
    tel = "".join(ch for ch in telefon if ch.isdigit())
    ok, mid = db_islem(request, user,
                       lambda t: t.scalar(Q.MUSTERI_EKLE, ad_soyad=ad_soyad.strip(), telefon=tel),
                       lambda mid: f"Müşteri #{mid} kaydedildi.")
    return yonlendir(_geri(musteri_id=mid) if ok else _geri(q=tel))


@router.post("/rezervasyon/ekle")
def rezervasyon_ekle(request: Request, masa_id: int = Form(...), musteri_id: int = Form(...),
                     kisi: int = Form(...), gun: str = Form(...), saat: str = Form(...),
                     aciklama: str = Form(""), user=rol("admin", "garson")):
    try:
        zaman = datetime.combine(date.fromisoformat(gun), time.fromisoformat(saat))
    except ValueError:
        flash(request, "warning", "Tarih / saat geçersiz.")
        return yonlendir(_geri(musteri_id=musteri_id))
    ok, rid = db_islem(request, user,
                       lambda t: t.scalar(Q.REZERVASYON_EKLE, masa_id=masa_id, musteri_id=musteri_id,
                                          zaman=zaman, kisi=kisi, aciklama=aciklama.strip()))
    if ok:
        return yonlendir(_geri(musteri_id=musteri_id, liste_tarihi=gun))
    return yonlendir(_geri(musteri_id=musteri_id, kisi=kisi, gun=gun, saat=saat))


@router.post("/rezervasyon/{rezervasyon_id}/durum")
def rezervasyon_durum(request: Request, rezervasyon_id: int, durum: str = Form(...),
                      geri: str = Form("/rezervasyon"), user=rol("admin", "garson")):
    db_islem(request, user, lambda t: t.run(Q.REZERVASYON_DURUM, rezervasyon_id=rezervasyon_id, durum=durum))
    guvenli = geri.startswith("/") and not geri.startswith("//")
    return yonlendir(geri if guvenli else "/rezervasyon")
