# ortak fonksiyonlar: oturum, mesajlar, rol kontrolü
from __future__ import annotations

import secrets
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import DBAPIError, OperationalError

from . import db

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE / "templates")

# biçimlendirme


def tl(deger: Any) -> str:
    if deger is None:
        return "—"
    s = f"{Decimal(deger):,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " ₺"


def saat(deger: Any) -> str:
    return deger.strftime("%H:%M") if isinstance(deger, (datetime,)) else "—"


def tarih(deger: Any) -> str:
    if isinstance(deger, datetime):
        return deger.strftime("%d.%m.%Y %H:%M")
    if isinstance(deger, date):
        return deger.strftime("%d.%m.%Y")
    return "—" if deger is None else str(deger)


GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]

DURUM_ETIKET = {
    "bos": "Boş", "dolu": "Dolu", "rezerve": "Rezerve",
    "acik": "Açık", "odendi": "Ödendi", "iptal": "İptal",
    "bekliyor": "Bekliyor", "hazirlaniyor": "Hazırlanıyor", "hazir": "Hazır", "servis": "Servis edildi",
    "aktif": "Aktif", "geldi": "Geldi",
    "salon": "Salon", "bahce": "Bahçe", "teras": "Teras",
    "admin": "Yönetici", "garson": "Garson", "mutfak": "Mutfak",
    "nakit": "Nakit", "kart": "Kart",
}

# dosya değişince adres de değişsin, tarayıcı eski css'i kullanmasın
def statik(dosya: str) -> str:
    surum = int((BASE / "static" / dosya).stat().st_mtime)
    return f"/static/{dosya}?v={surum}"


templates.env.globals["statik"] = statik
templates.env.filters["tl"] = tl
templates.env.filters["saat"] = saat
templates.env.filters["tarih"] = tarih
templates.env.filters["etiket"] = lambda d: DURUM_ETIKET.get(d, d)
templates.env.filters["yuzde"] = lambda d: "0" if d in (None, "") else format(Decimal(str(d)).normalize(), "f")
templates.env.filters["gun_adi"] = lambda d: GUNLER[d.weekday()] if d else ""

# oturum
_OTURUMLAR: dict[str, dict] = {}
COOKIE = "tf_oturum"


def oturum(request: Request) -> dict:
    anahtar = request.cookies.get(COOKIE)
    return _OTURUMLAR.get(anahtar, {}) if anahtar else {}


def oturum_ac(user: dict) -> str:
    anahtar = secrets.token_urlsafe(24)
    _OTURUMLAR[anahtar] = {"user": user, "flash": []}
    return anahtar


def oturum_kapat(request: Request) -> None:
    _OTURUMLAR.pop(request.cookies.get(COOKIE, ""), None)


def flash(request: Request, tur: str, mesaj: str, detay: str | None = None) -> None:
    o = oturum(request)
    if o is not None and "flash" in o:
        o["flash"].append({"tur": tur, "mesaj": mesaj, "detay": detay})


def flash_al(request: Request) -> list[dict]:
    o = oturum(request)
    mesajlar = list(o.get("flash", []))
    if "flash" in o:
        o["flash"].clear()
    return mesajlar


def render(request: Request, sablon: str, **ctx: Any):
    ctx.update(request=request, user=oturum(request).get("user"), mesajlar=flash_al(request),
               simdi=datetime.now())
    return templates.TemplateResponse(request, sablon, ctx)


def yonlendir(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


# rol kontrolü
class GirisGerekli(Exception):
    pass


class YetkiYok(Exception):
    pass


def rol(*izinli: str) -> Any:

    def kontrol(request: Request) -> dict:
        user = oturum(request).get("user")
        if not user:
            raise GirisGerekli()
        if izinli and user["rol"] not in izinli:
            raise YetkiYok()
        return user

    return Depends(kontrol)


def ana_sayfa(user: dict | None) -> str:
    if not user:
        return "/giris"
    return "/mutfak" if user["rol"] == "mutfak" else "/masalar"


# hata mesajları
KISIT_ACIKLAMA = {
    "chk_masa_kapasite": "Masa kapasitesi 2 ile 12 kişi arasında olmalı.",
    "chk_urun_fiyat": "Fiyat 0 ₺'den büyük ve en fazla 10.000 ₺ olmalı.",
    "chk_urun_hazirlama": "Hazırlama süresi 0–120 dakika arasında olmalı.",
    "chk_kalem_adet": "Bir satırda en az 1, en fazla 20 adet girilebilir.",
    "chk_siparis_kisi": "Kişi sayısı 1 ile 12 arasında olmalı.",
    "chk_siparis_indirim": "İndirim %0 ile %50 arasında olmalı.",
    "chk_siparis_odendi": "Boş adisyon kapatılamaz. Ürün ekleyin ya da adisyonu iptal edin.",
    "chk_rez_kisi": "Kişi sayısı 1 ile 12 arasında olmalı.",
    "chk_musteri_telefon": "Telefon 05XXXXXXXXX biçiminde 11 hane olmalı.",
    "chk_personel_rol": "Rol yönetici, garson veya mutfak olmalı.",
    "uq_masa_acik_siparis": "Bu masada zaten açık bir adisyon var.",
    "urun_ad_key": "Bu isimde bir ürün zaten var.",
    "kategori_ad_key": "Bu isimde bir kategori zaten var.",
    "musteri_telefon_key": "Bu telefon numarasıyla kayıtlı bir müşteri zaten var.",
    "personel_kullanici_adi_key": "Bu kullanıcı adı alınmış.",
    "masa_masa_no_key": "Bu numarada bir masa zaten var.",
    "fk_urun_kategori": "Bu kategoride ürün var, silinemez. Önce ürünleri başka kategoriye taşıyın.",
    "fk_kalem_urun": "Bu ürün geçmiş adisyonlarda geçiyor, silinemez. Menüden kaldırmak için pasife alın.",
    "fk_siparis_personel": "Bu personelin adisyonları var, silinemez. Bunun yerine pasife alın.",
    "fk_siparis_masa": "Bu masada geçmiş adisyonlar var, silinemez.",
}


def hata_mesaji(hata: DBAPIError, user: dict | None) -> tuple[str, str | None]:
    if isinstance(hata, OperationalError) and getattr(hata.orig, "sqlstate", None) is None:
        url = db.engine.url
        return ("Veritabanına bağlanılamadı. PostgreSQL çalışıyor mu, .env'deki adres doğru mu?",
                f"{url.username}@{url.host}:{url.port}/{url.database}")
    orig = hata.orig
    diag = getattr(orig, "diag", None)
    kod = getattr(orig, "sqlstate", None)
    mesaj = (diag.message_primary if diag else None) or str(orig)
    kisit = diag.constraint_name if diag else None

    if kod == "P0001":  # RAISE EXCEPTION
        return mesaj, "iş kuralı"
    if kod == "42501":  # yetki yok
        db_rol = db.DB_ROLLERI.get(user["rol"], "?") if user else "tf_app"
        return "Bu işlem için yetkiniz yok.", f"{db_rol}: {mesaj}"
    if kisit and kisit in KISIT_ACIKLAMA:
        return KISIT_ACIKLAMA[kisit], kisit
    if kod in ("22P02", "22007", "22008", "22003"):
        return "Girilen değer geçersiz.", mesaj
    return "İşlem tamamlanamadı.", mesaj


def tr_baslik(metin: str) -> str:
    """ "irem kılıç" → "İrem Kılıç". lower() i/İ ve ı/I harflerini eşlemediği için aramada ikinci deneme."""
    return " ".join(k[:1].replace("i", "İ").upper() + k[1:].replace("I", "ı").replace("İ", "i").lower()
                    for k in metin.split(" "))


def db_islem(request: Request, user: dict | None, islem: Callable[[db.Tx], Any],
             basari: str | Callable[[Any], str] | None = None,
             notice_turu: str = "trigger") -> tuple[bool, Any]:
    notices: list[str] = []
    try:
        with db.tx(user, notices) as t:
            sonuc = islem(t)
    except DBAPIError as e:
        mesaj, detay = hata_mesaji(e, user)
        flash(request, "danger", mesaj, detay)
        return False, None
    for n in notices:
        flash(request, notice_turu, n)
    if basari:
        flash(request, "success", basari(sonuc) if callable(basari) else basari)
    return True, sonuc


def oku(request: Request, user: dict | None, islem: Callable[[db.Tx], Any], varsayilan: Any = None) -> Any:
    ok, sonuc = db_islem(request, user, islem, notice_turu="info")
    return sonuc if ok else varsayilan
