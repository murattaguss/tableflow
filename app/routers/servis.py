"""Salon tarafı: masa planı, sipariş ekranı ve mutfak ekranı."""
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Form, Request

from .. import queries as Q
from ..web import db_islem, flash, oku, render, rol, yonlendir

router = APIRouter()


# ------------------------------------------------------------------ masalar
@router.get("/masalar")
def masalar(request: Request, user=rol("admin", "garson")):
    def veri(t):
        return t.all(Q.MASA_DURUMU), t.all(Q.AKTIF_GARSONLAR)

    masa_list, garsonlar = oku(request, user, veri, ([], []))
    ozet = {d: sum(1 for m in masa_list if m["durum"] == d) for d in ("bos", "dolu", "rezerve")}
    acik_tutar = sum((m["toplam_tutar"] or 0) for m in masa_list)
    return render(request, "masalar.html", masalar=masa_list, garsonlar=garsonlar, ozet=ozet,
                  acik_tutar=acik_tutar,
                  sorgular=[("Masa planı (view)", Q.MASA_DURUMU), ("Sipariş aç (INSERT + siparis_seq)", Q.SIPARIS_AC)])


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
                flash(request, "warning", f"{tel} numaralı müşteri bulunamadı; sipariş müşterisiz açıldı.")
        return t.scalar(Q.SIPARIS_AC, masa_id=masa_id, personel_id=garson_id,
                        musteri_id=mid, kisi_sayisi=kisi_sayisi)

    ok, sid = db_islem(request, user, islem,
                       lambda sid: f"Sipariş #{sid} açıldı (numara siparis_seq sequence'ından geldi).")
    return yonlendir(f"/siparis/{sid}" if ok else "/masalar")


# ------------------------------------------------------------------ sipariş ekranı
def _indirim(deger: str | None) -> Decimal | None:
    if deger in (None, ""):
        return None
    try:
        return Decimal(deger.replace(",", "."))
    except InvalidOperation:
        return None


@router.get("/siparis/{siparis_id}")
def siparis(request: Request, siparis_id: int, indirim: str | None = None, user=rol("admin", "garson")):
    ind = _indirim(indirim)

    def veri(t):
        bilgi = t.one(Q.SIPARIS_BILGI, siparis_id=siparis_id)
        if not bilgi:
            return None
        return bilgi, t.all(Q.SIPARIS_KALEMLERI, siparis_id=siparis_id), t.all(Q.MENU_AKTIF)

    sonuc = oku(request, user, veri)
    if not sonuc:
        flash(request, "warning", f"Sipariş #{siparis_id} bulunamadı.")
        return yonlendir("/masalar")
    bilgi, kalemler, menu = sonuc

    # adisyon ayrı okunur: geçersiz indirimde fonksiyonun hatası gösterilir, sayfa yine açılır
    adisyon = oku(request, user, lambda t: t.all(Q.ADISYON, siparis_id=siparis_id, indirim=ind), [])

    kategoriler: dict[str, list] = {}
    for u in menu:
        kategoriler.setdefault(u["kategori"], []).append(u)

    return render(request, "siparis.html", s=bilgi, kalemler=kalemler, kategoriler=kategoriler,
                  adisyon=adisyon, indirim=ind if ind is not None else bilgi["indirim_yuzde"],
                  sorgular=[("Sipariş kalemleri", Q.SIPARIS_KALEMLERI),
                            ("Kalem ekle (INSERT → trigger)", Q.KALEM_EKLE),
                            ("Adet değiştir (UPDATE → trigger)", Q.KALEM_ADET),
                            ("Kalem sil (DELETE → trigger)", Q.KALEM_SIL),
                            ("Adisyon (fonksiyon: CURSOR + RECORD)", Q.ADISYON),
                            ("Hesabı kapat (UPDATE → trigger)", Q.SIPARIS_ODE)])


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
