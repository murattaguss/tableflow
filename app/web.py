"""Ekranların ortak parçaları: oturum, bildirimler, rol kontrolü, hata mesajları."""
from __future__ import annotations

import secrets
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import DBAPIError

from . import db

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE / "templates")

# ------------------------------------------------------------------ biçimlendirme


def tl(deger: Any) -> str:
    """1240.5 → '1.240,50 ₺'"""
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

templates.env.filters["tl"] = tl
templates.env.filters["saat"] = saat
templates.env.filters["tarih"] = tarih
templates.env.filters["etiket"] = lambda d: DURUM_ETIKET.get(d, d)
templates.env.filters["yuzde"] = lambda d: "0" if d in (None, "") else format(Decimal(str(d)).normalize(), "f")
templates.env.filters["gun_adi"] = lambda d: GUNLER[d.weekday()] if d else ""

# ------------------------------------------------------------------ oturum
# Yerel çalışan bir ders projesi için bellek içi oturum yeterli
# (sunucu yeniden başlarsa herkes tekrar giriş yapar).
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


def flash(request: Request, tur: str, mesaj: str) -> None:
    """tur: success | danger | warning | info | trigger"""
    o = oturum(request)
    if o is not None and "flash" in o:
        o["flash"].append((tur, mesaj))


def render(request: Request, sablon: str, **ctx: Any):
    o = oturum(request)
    mesajlar = list(o.get("flash", []))
    if "flash" in o:
        o["flash"].clear()
    ctx.update(request=request, user=o.get("user"), mesajlar=mesajlar, simdi=datetime.now())
    return templates.TemplateResponse(request, sablon, ctx)


def yonlendir(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


# ------------------------------------------------------------------ rol kontrolü
class GirisGerekli(Exception):
    pass


class YetkiYok(Exception):
    pass


def rol(*izinli: str) -> Any:
    """Depends(rol('admin', 'garson')) → giriş yapan kullanıcı sözlüğü."""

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


# ------------------------------------------------------------------ hata mesajları
KISIT_ACIKLAMA = {
    "chk_masa_kapasite": "Sayı kısıtı: masa kapasitesi 2 ile 12 arasında olmalı.",
    "chk_urun_fiyat": "Sayı kısıtı (chk_urun_fiyat): fiyat 0'dan büyük ve en fazla 10.000 ₺ olmalı.",
    "chk_urun_hazirlama": "Sayı kısıtı (chk_urun_hazirlama): hazırlama süresi 0–120 dakika olmalı.",
    "chk_kalem_adet": "Sayı kısıtı (chk_kalem_adet): bir kalemde adet 1 ile 20 arasında olmalı.",
    "chk_siparis_kisi": "Sayı kısıtı (chk_siparis_kisi): kişi sayısı 1 ile 12 arasında olmalı.",
    "chk_siparis_indirim": "Sayı kısıtı (chk_siparis_indirim): indirim %0 ile %50 arasında olmalı.",
    "chk_siparis_odendi": "Boş bir sipariş ödenemez (chk_siparis_odendi); kalem ekleyin ya da siparişi iptal edin.",
    "chk_rez_kisi": "Sayı kısıtı (chk_rez_kisi): kişi sayısı 1 ile 12 arasında olmalı.",
    "chk_musteri_telefon": "Telefon 05XXXXXXXXX biçiminde 11 hane olmalı (chk_musteri_telefon).",
    "chk_personel_rol": "Rol admin, garson veya mutfak olmalı.",
    "uq_masa_acik_siparis": "Bu masada zaten açık bir sipariş var (uq_masa_acik_siparis).",
    "urun_ad_key": "Bu isimde bir ürün zaten var.",
    "kategori_ad_key": "Bu isimde bir kategori zaten var.",
    "musteri_telefon_key": "Bu telefon numarasıyla kayıtlı bir müşteri zaten var.",
    "personel_kullanici_adi_key": "Bu kullanıcı adı alınmış.",
    "fk_urun_kategori": "Silme kısıtı (fk_urun_kategori, ON DELETE RESTRICT): bu kategoride ürün var; "
                        "önce ürünleri taşıyın ya da silin.",
    "fk_kalem_urun": "Silme kısıtı (fk_kalem_urun, ON DELETE RESTRICT): bu ürün geçmiş siparişlerde yer alıyor, "
                     "silinemez. Menüden kaldırmak için pasif yapın.",
    "fk_siparis_personel": "Silme kısıtı (fk_siparis_personel, ON DELETE RESTRICT): bu personelin siparişleri var, "
                           "silinemez. Bunun yerine pasif yapın.",
}


def hata_mesaji(hata: DBAPIError, user: dict | None) -> str:
    orig = hata.orig
    diag = getattr(orig, "diag", None)
    kod = getattr(orig, "sqlstate", None)
    mesaj = (diag.message_primary if diag else None) or str(orig)
    kisit = diag.constraint_name if diag else None

    if kod == "P0001":                       # RAISE EXCEPTION (trigger / fonksiyon)
        return f"Veritabanı kuralı engelledi: {mesaj}"
    if kod == "42501":                       # insufficient_privilege
        db_rol = db.DB_ROLLERI.get(user["rol"], "?") if user else "tf_app"
        return f"Veritabanı yetkisi reddetti ({db_rol}): {mesaj}"
    if kisit and kisit in KISIT_ACIKLAMA:
        return KISIT_ACIKLAMA[kisit]
    if kod in ("22P02", "22007", "22008", "22003"):
        return f"Geçersiz değer: {mesaj}"
    return f"Veritabanı hatası: {mesaj}"


def db_islem(request: Request, user: dict | None, islem: Callable[[db.Tx], Any],
             basari: str | Callable[[Any], str] | None = None,
             notice_turu: str = "trigger") -> tuple[bool, Any]:
    """İşlemi kullanıcının rolüyle çalıştırır; trigger bildirimlerini ve hataları
    ekrana aktarır. (başarılı_mı, sonuç) döndürür."""
    notices: list[str] = []
    try:
        with db.tx(user, notices) as t:
            sonuc = islem(t)
    except DBAPIError as e:
        flash(request, "danger", hata_mesaji(e, user))
        return False, None
    for n in notices:
        flash(request, notice_turu, n)
    if basari:
        flash(request, "success", basari(sonuc) if callable(basari) else basari)
    return True, sonuc


def oku(request: Request, user: dict | None, islem: Callable[[db.Tx], Any], varsayilan: Any = None) -> Any:
    """Sayfa verisini okur; hata olursa mesaj gösterip varsayılanı döndürür."""
    ok, sonuc = db_islem(request, user, islem, notice_turu="info")
    return sonuc if ok else varsayilan
