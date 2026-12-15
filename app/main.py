"""TableFlow — Restoran Masa ve Sipariş Yönetim Sistemi (FastAPI uygulaması).

Çalıştırma:  .venv/bin/uvicorn app.main:app --reload   →  http://127.0.0.1:8000
"""
from fastapi import FastAPI, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from . import queries as Q
from .routers import menu, rapor, rezervasyon, servis, yonetim
from .web import (BASE, COOKIE, GirisGerekli, YetkiYok, ana_sayfa, db_islem, flash, flash_al, oturum,
                  oturum_ac, oturum_kapat, render, yonlendir)

app = FastAPI(title="TableFlow", description="Restoran Masa ve Sipariş Yönetim Sistemi")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

app.include_router(servis.router)
app.include_router(rezervasyon.router)
app.include_router(menu.router)
app.include_router(rapor.router)
app.include_router(yonetim.router)


# ------------------------------------------------------------------ JSON katmanı
# Adisyon çekmecesindeki formlar sayfayı yenilemeden fetch() ile gönderilir
# (X-TF-Ajax başlığı). Aynı uç noktalar normalde 303 yönlendirmesi döndürür;
# bu ara katman yönlendirmeyi JSON'a çevirir: veritabanının döndürdüğü
# bildirimler (trigger NOTICE'ları, kısıt/yetki hataları) ve gidilecek adres.
@app.middleware("http")
async def ajax_yanit(request: Request, call_next):
    yanit = await call_next(request)
    if request.headers.get("x-tf-ajax") and yanit.status_code in (302, 303):
        mesajlar = flash_al(request)
        return JSONResponse({
            "ok": not any(m["tur"] == "danger" for m in mesajlar),
            "mesajlar": mesajlar,
            "konum": yanit.headers.get("location"),
        })
    return yanit


# ------------------------------------------------------------------ hata yönlendirmeleri
@app.exception_handler(GirisGerekli)
async def giris_gerekli(request: Request, exc: GirisGerekli):
    return yonlendir("/giris")


@app.exception_handler(YetkiYok)
async def yetki_yok(request: Request, exc: YetkiYok):
    user = oturum(request).get("user")
    flash(request, "warning", "Bu ekrana erişim yetkiniz yok.", f"rol: {user['rol']}")
    return yonlendir(ana_sayfa(user))


@app.exception_handler(RequestValidationError)
async def gecersiz_form(request: Request, exc: RequestValidationError):
    flash(request, "warning", "Formdaki değerlerden biri eksik ya da geçersiz.")
    return yonlendir(request.headers.get("referer") or "/")


@app.exception_handler(StarletteHTTPException)
async def http_hata(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        flash(request, "warning", "Aradığınız kayıt ya da sayfa bulunamadı.")
        return yonlendir(ana_sayfa(oturum(request).get("user")))
    raise exc


# ------------------------------------------------------------------ giriş / çıkış
@app.get("/")
def kok(request: Request):
    return yonlendir(ana_sayfa(oturum(request).get("user")))


@app.get("/giris")
def giris_sayfasi(request: Request):
    if oturum(request).get("user"):
        return yonlendir(ana_sayfa(oturum(request)["user"]))
    url = db.engine.url
    return render(request, "giris.html", hata=request.query_params.get("hata"),
                  db_adres=f"{url.username}@{url.host}:{url.port}/{url.database}")


@app.post("/giris")
def giris(request: Request, kullanici_adi: str = Form(...), sifre: str = Form(...)):
    ok, kayit = db_islem(request, None, lambda t: t.one(Q.GIRIS, kullanici=kullanici_adi.strip(), sifre=sifre))
    if not ok:                      # veritabanına ulaşılamadı (giriş öncesi oturum yok, adresle taşınır)
        return yonlendir("/giris?hata=db")
    if not kayit:
        return yonlendir("/giris?hata=1")
    user = {
        "personel_id": kayit["personel_id"],
        "ad_soyad": kayit["ad_soyad"],
        "rol": kayit["rol"],
        "kullanici_adi": kullanici_adi.strip(),
    }
    yanit = yonlendir(ana_sayfa(user))
    yanit.set_cookie(COOKIE, oturum_ac(user), httponly=True, samesite="lax")
    return yanit


@app.get("/cikis")
def cikis(request: Request):
    oturum_kapat(request)
    yanit = yonlendir("/giris")
    yanit.delete_cookie(COOKIE)
    return yanit


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
