"""Raporlar (yalnız yönetici): günlük ciro, en çok satanlar, garson performansı,
satılmayan ürünler (EXCEPT), masa geçmişi (UNION), sadık müşteriler (INTERSECT)."""
from datetime import date, timedelta

from fastapi import APIRouter, Request

from .. import queries as Q
from ..web import oku, render, rol

router = APIRouter()


def _tarih(deger: str | None, varsayilan: date) -> date:
    try:
        return date.fromisoformat(deger) if deger else varsayilan
    except ValueError:
        return varsayilan


@router.get("/raporlar")
def raporlar(request: Request, sekme: str = "ciro", tarih: str | None = None,
             bas: str | None = None, bit: str | None = None, limit: int = 10,
             min_siparis: int = 5, masa_id: int = 1, gecmis_tarihi: str | None = None,
             gun: int = 30, user=rol("admin")):
    bugun = date.today()
    p = {
        "sekme": sekme,
        "tarih": _tarih(tarih, bugun - timedelta(days=1)),
        "bas": _tarih(bas, bugun - timedelta(days=6)),
        "bit": _tarih(bit, bugun),
        "limit": limit, "min_siparis": min_siparis, "masa_id": masa_id,
        "gecmis_tarihi": _tarih(gecmis_tarihi, bugun), "gun": gun,
    }

    def genel(t):
        return {
            "ozet": t.one(Q.GUN_OZETI, tarih=p["tarih"]),
            "trend": t.all(Q.CIRO_TRENDI),
            "masalar": t.all(Q.MASALAR_KISA),
        }

    sonuc = oku(request, user, genel, {"ozet": None, "trend": [], "masalar": []})

    # Her rapor ayrı çalışır: birinin parametre hatası diğerlerini bozmaz
    sonuc["kategori_ciro"] = oku(request, user, lambda t: t.all(Q.GUNLUK_CIRO, tarih=p["tarih"]), [])
    sonuc["en_cok"] = oku(request, user, lambda t: t.all(Q.EN_COK_SATANLAR, bas=p["bas"], bit=p["bit"],
                                                         limit=limit), [])
    sonuc["garson"] = oku(request, user, lambda t: t.all(Q.GARSON_PERFORMANSI, bas=p["bas"], bit=p["bit"],
                                                         min_siparis=min_siparis), [])
    sonuc["satilmayan"] = oku(request, user, lambda t: t.all(Q.SATILMAYANLAR, bas=p["bas"], bit=p["bit"]), [])
    sonuc["gecmis"] = oku(request, user, lambda t: t.all(Q.MASA_GECMISI, masa_id=masa_id,
                                                         tarih=p["gecmis_tarihi"]), [])
    sonuc["sadik"] = oku(request, user, lambda t: t.all(Q.SADIK_MUSTERILER, gun=gun), [])

    en_yuksek = max((g["ciro"] for g in sonuc["trend"]), default=0) or 1
    sorgular = {
        "ciro": [("Gün özeti (aggregate)", Q.GUN_OZETI), ("Kategori cirosu (fonksiyon, ROLLUP)", Q.GUNLUK_CIRO),
                 ("Son 14 gün (GROUP BY)", Q.CIRO_TRENDI)],
        "satanlar": [("En çok satanlar (fonksiyon: CURSOR + RECORD)", Q.EN_COK_SATANLAR)],
        "garson": [("Garson performansı (aggregate + HAVING)", Q.GARSON_PERFORMANSI)],
        "satilmayan": [("Satılmayan ürünler (EXCEPT)", Q.SATILMAYANLAR)],
        "gecmis": [("Masa hareketleri (UNION)", Q.MASA_GECMISI)],
        "sadik": [("Sadık müşteriler (INTERSECT)", Q.SADIK_MUSTERILER)],
    }
    return render(request, "raporlar.html", p=p, r=sonuc, en_yuksek=en_yuksek, sorgu_gruplari=sorgular,
                  sorgular=[s for grup in sorgular.values() for s in grup])
