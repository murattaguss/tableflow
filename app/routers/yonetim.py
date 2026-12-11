"""Yönetim (yalnız yönetici): personel, trigger log'u, rol/yetki matrisi, sequence'lar."""
from fastapi import APIRouter, Form, Request

from .. import queries as Q
from ..web import db_islem, oku, render, rol, yonlendir

router = APIRouter()


@router.get("/yonetim")
def yonetim(request: Request, tablo: str = "", user=rol("admin")):
    def veri(t):
        return {
            "personel": t.all(Q.PERSONEL_LISTE),
            "log": t.all(Q.ISLEM_LOG, tablo=tablo),
            "yetki": t.all(Q.YETKI_MATRISI),
            "seq": t.all(Q.SEQUENCE_DURUM),
        }

    v = oku(request, user, veri, {"personel": [], "log": [], "yetki": [], "seq": []})

    matris: dict[str, dict[str, dict]] = {}
    for y in v["yetki"]:
        matris.setdefault(y["tablo"], {})[y["rol"]] = y

    return render(request, "yonetim.html", personel=v["personel"], log=v["log"], matris=matris,
                  seq=v["seq"], tablo=tablo,
                  sorgular=[("Personel ekle (INSERT, crypt)", Q.PERSONEL_EKLE),
                            ("Personel sil (DELETE, RESTRICT)", Q.PERSONEL_SIL),
                            ("Trigger log'u", Q.ISLEM_LOG), ("Yetki matrisi", Q.YETKI_MATRISI),
                            ("Sequence durumu", Q.SEQUENCE_DURUM)])


@router.post("/yonetim/personel/ekle")
def personel_ekle(request: Request, ad_soyad: str = Form(...), kullanici_adi: str = Form(...),
                  sifre: str = Form(...), rol_adi: str = Form(...), telefon: str = Form(""),
                  user=rol("admin")):
    tel = "".join(ch for ch in telefon if ch.isdigit())
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_EKLE, ad_soyad=ad_soyad.strip(), kullanici_adi=kullanici_adi.strip(),
                             sifre=sifre, rol=rol_adi, telefon=tel),
             f"{ad_soyad.strip()} ({rol_adi}) eklendi.")
    return yonlendir("/yonetim")


@router.post("/yonetim/personel/{personel_id}/aktif")
def personel_aktif(request: Request, personel_id: int, user=rol("admin")):
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_AKTIF, personel_id=personel_id, kendi_id=user["personel_id"]),
             lambda n: "Personel durumu değiştirildi." if n else "Kendi hesabınızı pasif yapamazsınız.")
    return yonlendir("/yonetim")


@router.post("/yonetim/personel/{personel_id}/sil")
def personel_sil(request: Request, personel_id: int, user=rol("admin")):
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_SIL, personel_id=personel_id, kendi_id=user["personel_id"]),
             lambda n: "Personel silindi." if n else "Kendi hesabınızı silemezsiniz.")
    return yonlendir("/yonetim")
