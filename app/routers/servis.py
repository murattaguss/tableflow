"""Salon tarafı: masa planı, sipariş ekranı ve mutfak ekranı."""
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from .. import queries as Q
from ..web import db_islem, flash, flash_al, oku, render, rol, templates, yonlendir

router = APIRouter()


# ------------------------------------------------------------------ salon (masa planı)
SALON_SORGULARI = [
    ("Masa planı (v_masa_durumu view'ı)", Q.MASA_DURUMU),
    ("Masa aç (INSERT, numara siparis_seq'ten)", Q.SIPARIS_AC),
    ("Adisyon kalemleri", Q.SIPARIS_KALEMLERI),
    ("Ürün ekle (INSERT → trg_kalem_kontrol, trg_kalem_toplam)", Q.KALEM_EKLE),
    ("Adet değiştir (UPDATE → trigger)", Q.KALEM_ADET),
    ("Kalem sil (DELETE → trigger)", Q.KALEM_SIL),
    ("Servis edildi (UPDATE → trg_kalem_durum)", Q.KALEM_SERVIS),
    ("Adisyon (fn_adisyon: CURSOR + RECORD)", Q.ADISYON),
    ("Hesabı kapat (UPDATE → trg_siparis_masa)", Q.SIPARIS_ODE),
    ("Adisyonu iptal et (UPDATE → trg_siparis_masa)", Q.SIPARIS_IPTAL),
]


def _plan_verisi(request: Request, user: dict) -> dict:
    def veri(t):
        return t.all(Q.MASA_DURUMU), t.all(Q.AKTIF_GARSONLAR)

    masa_list, garsonlar = oku(request, user, veri, ([], []))
    return {
        "masalar": masa_list,
        "garsonlar": garsonlar,
        "ozet": {d: sum(1 for m in masa_list if m["durum"] == d) for d in ("bos", "dolu", "rezerve")},
        "acik_tutar": sum((m["toplam_tutar"] or 0) for m in masa_list),
        "simdi": datetime.now(),
    }


def _indirim(deger: str | None) -> Decimal | None:
    if deger in (None, ""):
        return None
    try:
        return Decimal(deger.replace(",", "."))
    except InvalidOperation:
        return None


def _siparis_cekmece(request: Request, user: dict, siparis_id: int, indirim: str | None) -> str | None:
    """Adisyon çekmecesinin HTML'i; sipariş yoksa None."""
    ind = _indirim(indirim)

    def veri(t):
        bilgi = t.one(Q.SIPARIS_BILGI, siparis_id=siparis_id)
        if not bilgi:
            return None
        return bilgi, t.all(Q.SIPARIS_KALEMLERI, siparis_id=siparis_id), t.all(Q.MENU_AKTIF)

    sonuc = oku(request, user, veri)
    if not sonuc:
        return None
    bilgi, kalemler, menu = sonuc
    # adisyon ayrı okunur: geçersiz indirimde fonksiyonun hatası bildirilir, çekmece yine açılır
    adisyon = oku(request, user, lambda t: t.all(Q.ADISYON, siparis_id=siparis_id, indirim=ind), [])
    if not adisyon and ind is not None:      # reddedilen indirim: kayıtlı indirimle göster
        ind = None
        adisyon = oku(request, user, lambda t: t.all(Q.ADISYON, siparis_id=siparis_id, indirim=None), [])
    kategoriler: dict[str, list] = {}
    for u in menu:
        kategoriler.setdefault(u["kategori"], []).append(u)
    return templates.get_template("_siparis.html").render(
        s=bilgi, kalemler=kalemler, kategoriler=kategoriler, adisyon=adisyon, user=user,
        indirim=ind if ind is not None else bilgi["indirim_yuzde"], simdi=datetime.now())


def _masa_cekmece(request: Request, user: dict, masa_id: int, indirim: str | None = None) -> str | None:
    plan = _plan_verisi(request, user)
    masa = next((m for m in plan["masalar"] if m["masa_id"] == masa_id), None)
    if not masa:
        return None
    if masa["siparis_id"]:
        return _siparis_cekmece(request, user, masa["siparis_id"], indirim)
    return templates.get_template("_masa_ac.html").render(m=masa, garsonlar=plan["garsonlar"], user=user)


@router.get("/masalar")
def masalar(request: Request, parca: str = "", siparis: int | None = None, masa: int | None = None,
            indirim: str | None = None, user=rol("admin", "garson")):
    plan = _plan_verisi(request, user)
    if parca == "plan":
        return _parca(request, templates.get_template("_plan.html").render(**plan))

    cekmece_html, cekmece_url = None, None
    if siparis:
        cekmece_html = _siparis_cekmece(request, user, siparis, indirim)
        cekmece_url = f"/siparis/{siparis}/cekmece"
    elif masa:
        cekmece_html = _masa_cekmece(request, user, masa, indirim)
        cekmece_url = f"/masalar/{masa}/cekmece"
    if (siparis or masa) and not cekmece_html:
        flash(request, "warning", "Aradığınız masa ya da adisyon bulunamadı.")
        cekmece_url = None
    return render(request, "masalar.html", **plan, cekmece_html=cekmece_html, cekmece_url=cekmece_url,
                  sorgular=SALON_SORGULARI)


def _parca(request: Request, html: str) -> HTMLResponse:
    """fetch() ile yüklenen parça; yüklenirken oluşan bildirimler (ör. adisyon
    fonksiyonunun reddettiği indirim) X-TF-Mesajlar başlığında taşınır."""
    yanit = HTMLResponse(html)
    yanit.headers["X-TF-Mesajlar"] = quote(json.dumps(flash_al(request), ensure_ascii=False, default=str))
    return yanit


@router.get("/masalar/{masa_id}/cekmece")
def masa_cekmece(request: Request, masa_id: int, indirim: str | None = None, user=rol("admin", "garson")):
    html = _masa_cekmece(request, user, masa_id, indirim)
    return _parca(request, html or _bos_cekmece("Masa bulunamadı."))


@router.get("/siparis/{siparis_id}/cekmece")
def siparis_cekmece(request: Request, siparis_id: int, indirim: str | None = None, user=rol("admin", "garson")):
    html = _siparis_cekmece(request, user, siparis_id, indirim)
    return _parca(request, html or _bos_cekmece(f"Adisyon #{siparis_id} bulunamadı."))


def _bos_cekmece(mesaj: str) -> str:
    return templates.get_template("_bos_cekmece.html").render(mesaj=mesaj)


@router.get("/siparis/{siparis_id}")
def siparis(siparis_id: int, indirim: str | None = None, user=rol("admin", "garson")):
    ek = f"&indirim={quote(indirim)}" if indirim else ""
    return yonlendir(f"/masalar?siparis={siparis_id}{ek}")


@router.post("/masalar/{masa_id}/ac")
def siparis_ac(request: Request, masa_id: int, kisi_sayisi: int = Form(...),
               telefon: str = Form(""), musteri_id: str = Form(""), personel_id: str = Form(""),
               user=rol("admin", "garson")):
    garson_id = user["personel_id"]
    if user["rol"] == "admin" and personel_id.isdigit():
        garson_id = int(personel_id)

    def islem(t):
        mid = int(musteri_id) if musteri_id.isdigit() else None
        tel = "".join(ch for ch in telefon if ch.isdigit())
        if mid is None and tel:
            m = t.one(Q.MUSTERI_TELEFONLA, telefon=tel)
            if m:
                mid = m["musteri_id"]
            else:
                flash(request, "warning", f"{tel} numarasıyla kayıtlı müşteri yok; adisyon müşterisiz açıldı.")
        return t.scalar(Q.SIPARIS_AC, masa_id=masa_id, personel_id=garson_id,
                        musteri_id=mid, kisi_sayisi=kisi_sayisi)

    ok, sid = db_islem(request, user, islem, lambda sid: f"Adisyon #{sid} açıldı.")
    return yonlendir(f"/siparis/{sid}" if ok else f"/masalar?masa={masa_id}")


@router.post("/siparis/{siparis_id}/kalem")
def kalem_ekle(request: Request, siparis_id: int, urun_id: int = Form(...), adet: int = Form(1),
               aciklama: str = Form(""), user=rol("admin", "garson")):
    db_islem(request, user, lambda t: t.run(Q.KALEM_EKLE, siparis_id=siparis_id, urun_id=urun_id,
                                            adet=adet, aciklama=aciklama.strip()))
    return yonlendir(f"/siparis/{siparis_id}#kalemler")


@router.post("/siparis/{siparis_id}/kalem/{kalem_id}/adet")
def kalem_adet(request: Request, siparis_id: int, kalem_id: int, adet: int = Form(...),
               user=rol("admin", "garson")):
    db_islem(request, user, lambda t: t.run(Q.KALEM_ADET, siparis_id=siparis_id, kalem_id=kalem_id, adet=adet))
    return yonlendir(f"/siparis/{siparis_id}#kalemler")


@router.post("/siparis/{siparis_id}/kalem/{kalem_id}/sil")
def kalem_sil(request: Request, siparis_id: int, kalem_id: int, user=rol("admin", "garson")):
    db_islem(request, user, lambda t: t.run(Q.KALEM_SIL, siparis_id=siparis_id, kalem_id=kalem_id))
    return yonlendir(f"/siparis/{siparis_id}#kalemler")


@router.post("/siparis/{siparis_id}/kalem/{kalem_id}/servis")
def kalem_servis(request: Request, siparis_id: int, kalem_id: int, user=rol("admin", "garson")):
    db_islem(request, user, lambda t: t.run(Q.KALEM_SERVIS, siparis_id=siparis_id, kalem_id=kalem_id))
    return yonlendir(f"/siparis/{siparis_id}#kalemler")


@router.post("/siparis/{siparis_id}/ode")
def siparis_ode(request: Request, siparis_id: int, odeme_turu: str = Form(...), indirim: str = Form("0"),
                user=rol("admin", "garson")):
    ind = _indirim(indirim)
    if ind is None:
        flash(request, "warning", "İndirim sayı olmalı.")
        return yonlendir(f"/siparis/{siparis_id}")
    ok, n = db_islem(request, user, lambda t: t.run(Q.SIPARIS_ODE, siparis_id=siparis_id,
                                                    odeme_turu=odeme_turu, indirim=ind))
    return yonlendir("/masalar" if ok and n else f"/siparis/{siparis_id}")


@router.post("/siparis/{siparis_id}/iptal")
def siparis_iptal(request: Request, siparis_id: int, user=rol("admin", "garson")):
    ok, n = db_islem(request, user, lambda t: t.run(Q.SIPARIS_IPTAL, siparis_id=siparis_id))
    return yonlendir("/masalar" if ok and n else f"/siparis/{siparis_id}")


# ------------------------------------------------------------------ mutfak
@router.get("/mutfak")
def mutfak(request: Request, user=rol("admin", "mutfak", "garson")):
    kuyruk = oku(request, user, lambda t: t.all(Q.MUTFAK_KUYRUGU), [])
    kolonlar = {d: [k for k in kuyruk if k["durum"] == d] for d in ("bekliyor", "hazirlaniyor", "hazir")}
    return render(request, "mutfak.html", kolonlar=kolonlar, kuyruk=kuyruk,
                  sorgular=[("Mutfak kuyruğu (view)", Q.MUTFAK_KUYRUGU),
                            ("Durum güncelle (kolon bazlı GRANT UPDATE(durum))", Q.MUTFAK_DURUM)])


@router.post("/mutfak/{kalem_id}/durum")
def mutfak_durum(request: Request, kalem_id: int, durum: str = Form(...), user=rol("admin", "mutfak")):
    db_islem(request, user, lambda t: t.run(Q.MUTFAK_DURUM, kalem_id=kalem_id, durum=durum))
    return yonlendir("/mutfak")
