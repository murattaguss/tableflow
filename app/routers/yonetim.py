"""Yönetim (yalnız yönetici): personel, masalar, rol yetkileri, işlem günlüğü
(trigger log'u) ve numaralandırma (sequence) durumu."""
from fastapi import APIRouter, Form, Request

from .. import queries as Q
from ..web import db_islem, oku, render, rol, yonlendir

router = APIRouter()

SORGULAR = {
    "personel": [("Personel listesi", Q.PERSONEL_LISTE), ("Personel ekle (INSERT, crypt)", Q.PERSONEL_EKLE),
                 ("Aktif / pasif (UPDATE)", Q.PERSONEL_AKTIF), ("Personel sil (DELETE, RESTRICT)", Q.PERSONEL_SIL)],
    "masalar": [("Masa listesi (aggregate)", Q.MASA_LISTE), ("Masa ekle (INSERT, SERIAL)", Q.MASA_EKLE),
                ("Masa güncelle (UPDATE, CHECK)", Q.MASA_GUNCELLE), ("Masa sil (DELETE, RESTRICT)", Q.MASA_SIL)],
    "yetki": [("Rol yetkileri (has_table_privilege)", Q.YETKI_MATRISI), ("Sequence durumu", Q.SEQUENCE_DURUM)],
    "gunluk": [("İşlem günlüğü (trigger'ların yazdığı islem_log)", Q.ISLEM_LOG)],
}


@router.get("/yonetim")
def yonetim(request: Request, sekme: str = "personel", tablo: str = "", user=rol("admin")):
    if sekme not in SORGULAR:
        sekme = "personel"

    def veri(t):
        return {
            "personel": t.all(Q.PERSONEL_LISTE),
            "masalar": t.all(Q.MASA_LISTE),
            "log": t.all(Q.ISLEM_LOG, tablo=tablo),
            "yetki": t.all(Q.YETKI_MATRISI),
            "seq": t.all(Q.SEQUENCE_DURUM),
        }

    v = oku(request, user, veri, {"personel": [], "masalar": [], "log": [], "yetki": [], "seq": []})

    matris: dict[str, dict[str, dict]] = {}
    for y in v["yetki"]:
        matris.setdefault(y["tablo"], {})[y["rol"]] = y

    return render(request, "yonetim.html", sekme=sekme, personel=v["personel"], masalar=v["masalar"],
                  log=v["log"], matris=matris, seq=v["seq"], tablo=tablo, sorgular=SORGULAR[sekme])


# ------------------------------------------------------------------ personel
@router.post("/yonetim/personel/ekle")
def personel_ekle(request: Request, ad_soyad: str = Form(...), kullanici_adi: str = Form(...),
                  sifre: str = Form(...), rol_adi: str = Form(...), telefon: str = Form(""),
                  user=rol("admin")):
    tel = "".join(ch for ch in telefon if ch.isdigit())
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_EKLE, ad_soyad=ad_soyad.strip(), kullanici_adi=kullanici_adi.strip(),
                             sifre=sifre, rol=rol_adi, telefon=tel),
             f"{ad_soyad.strip()} ekibe eklendi.")
    return yonlendir("/yonetim?sekme=personel")


@router.post("/yonetim/personel/{personel_id}/aktif")
def personel_aktif(request: Request, personel_id: int, user=rol("admin")):
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_AKTIF, personel_id=personel_id, kendi_id=user["personel_id"]),
             lambda n: "Personel durumu değiştirildi." if n else "Kendi hesabınızı pasife alamazsınız.")
    return yonlendir("/yonetim?sekme=personel")


@router.post("/yonetim/personel/{personel_id}/sil")
def personel_sil(request: Request, personel_id: int, user=rol("admin")):
    db_islem(request, user,
             lambda t: t.run(Q.PERSONEL_SIL, personel_id=personel_id, kendi_id=user["personel_id"]),
             lambda n: "Personel silindi." if n else "Kendi hesabınızı silemezsiniz.")
    return yonlendir("/yonetim?sekme=personel")


# ------------------------------------------------------------------ masalar
@router.post("/yonetim/masa/ekle")
def masa_ekle(request: Request, masa_no: int = Form(...), kapasite: int = Form(...), bolge: str = Form(...),
              user=rol("admin")):
    db_islem(request, user, lambda t: t.scalar(Q.MASA_EKLE, masa_no=masa_no, kapasite=kapasite, bolge=bolge),
             f"Masa {masa_no} eklendi.")
    return yonlendir("/yonetim?sekme=masalar")


@router.post("/yonetim/masa/{masa_id}/guncelle")
def masa_guncelle(request: Request, masa_id: int, kapasite: int = Form(...), bolge: str = Form(...),
                  user=rol("admin")):
    db_islem(request, user, lambda t: t.run(Q.MASA_GUNCELLE, masa_id=masa_id, kapasite=kapasite, bolge=bolge),
             "Masa güncellendi.")
    return yonlendir("/yonetim?sekme=masalar")


@router.post("/yonetim/masa/{masa_id}/sil")
def masa_sil(request: Request, masa_id: int, user=rol("admin")):
    db_islem(request, user, lambda t: t.run(Q.MASA_SIL, masa_id=masa_id), "Masa kaldırıldı.")
    return yonlendir("/yonetim?sekme=masalar")
