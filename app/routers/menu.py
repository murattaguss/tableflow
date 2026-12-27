"""Menü yönetimi: ürün ekleme (sequence), fiyat güncelleme, silme (RESTRICT),
kategori ekleme / silme. Garson menüyü yalnız görüntüler."""
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Form, Request

from .. import queries as Q
from ..web import db_islem, flash, oku, render, rol, tr_baslik, yonlendir

router = APIRouter()


def _para(deger: str) -> Decimal | None:
    try:
        return Decimal(deger.replace(",", ".").strip())
    except (InvalidOperation, AttributeError):
        return None


@router.get("/menu")
def menu(request: Request, q: str = "", kategori_id: int = 0, user=rol("admin", "garson")):
    desen = q.strip().replace("%", "").replace("_", "") + "%"

    def veri(t):
        seq = t.one(Q.URUN_SEQ_DURUM) if user["rol"] == "admin" else None
        urunler = (t.all(Q.MENU_LISTE, kategori_id=kategori_id, desen="%" + desen)
                   or t.all(Q.MENU_LISTE, kategori_id=kategori_id, desen="%" + tr_baslik(desen)))
        return urunler, t.all(Q.KATEGORI_LISTE), seq

    urunler, kategoriler, seq = oku(request, user, veri, ([], [], None))
    sorgular = [("Menü listesi", Q.MENU_LISTE), ("Ürün ekle (INSERT + urun_seq)", Q.URUN_EKLE),
                ("Ürün güncelle (UPDATE)", Q.URUN_GUNCELLE), ("Ürün sil (DELETE, RESTRICT)", Q.URUN_SIL),
                ("Kategori sil (DELETE, RESTRICT)", Q.KATEGORI_SIL)]
    return render(request, "menu.html", urunler=urunler, kategoriler=kategoriler, seq=seq,
                  q=q, kategori_id=kategori_id, sorgular=sorgular)


@router.post("/menu/ekle")
def urun_ekle(request: Request, kategori_id: int = Form(...), ad: str = Form(...), fiyat: str = Form(...),
              hazirlama_dk: int = Form(10), user=rol("admin")):
    f = _para(fiyat)
    if f is None:
        flash(request, "warning", "Fiyat sayı olmalı.")
        return yonlendir("/menu")
    db_islem(request, user,
             lambda t: t.scalar(Q.URUN_EKLE, kategori_id=kategori_id, ad=ad.strip(), fiyat=f,
                                hazirlama_dk=hazirlama_dk),
             lambda uid: f"{ad.strip()} menüye eklendi. Ürün kodu: {uid}.")
    return yonlendir("/menu")


@router.post("/menu/{urun_id}/guncelle")
def urun_guncelle(request: Request, urun_id: int, fiyat: str = Form(...), hazirlama_dk: int = Form(...),
                  aktif: str = Form("false"), user=rol("admin")):
    f = _para(fiyat)
    if f is None:
        flash(request, "warning", "Fiyat sayı olmalı.")
        return yonlendir("/menu")
    db_islem(request, user,
             lambda t: t.run(Q.URUN_GUNCELLE, urun_id=urun_id, fiyat=f, hazirlama_dk=hazirlama_dk,
                             aktif=aktif == "true"),
             f"Ürün {urun_id} kaydedildi.")
    return yonlendir(f"/menu#urun-{urun_id}")


@router.post("/menu/{urun_id}/yetki-testi")
def yetki_testi(request: Request, urun_id: int, user=rol("admin", "garson")):
    """Garson ekranından fiyat güncellemeyi dener: uygulama engellemez, isteği
    tf_garson rolüyle veritabanına gönderir; GRANT olmadığı için PostgreSQL reddeder."""
    db_islem(request, user,
             lambda t: t.run("UPDATE urun SET fiyat = fiyat WHERE urun_id = :urun_id", urun_id=urun_id),
             "Fiyat güncellendi.")
    return yonlendir(f"/menu#urun-{urun_id}")


@router.post("/menu/{urun_id}/sil")
def urun_sil(request: Request, urun_id: int, user=rol("admin")):
    db_islem(request, user, lambda t: t.run(Q.URUN_SIL, urun_id=urun_id), f"Ürün {urun_id} menüden silindi.")
    return yonlendir("/menu")


@router.post("/kategori/ekle")
def kategori_ekle(request: Request, ad: str = Form(...), user=rol("admin")):
    db_islem(request, user, lambda t: t.run(Q.KATEGORI_EKLE, ad=ad.strip()), f"{ad.strip()} kategorisi eklendi.")
    return yonlendir("/menu")


@router.post("/kategori/{kategori_id}/sil")
def kategori_sil(request: Request, kategori_id: int, user=rol("admin")):
    db_islem(request, user, lambda t: t.run(Q.KATEGORI_SIL, kategori_id=kategori_id), "Kategori silindi.")
    return yonlendir("/menu")
