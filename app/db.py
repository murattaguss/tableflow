"""Veritabanı bağlantısı (SQLAlchemy Core + psycopg 3, ORM yok).

Her işlem tek transaction'dır:
  1. Giriş yapan personelin rolüne geçilir: SET LOCAL ROLE tf_admin / tf_garson / tf_mutfak
     (uygulama tf_app ile bağlanır; tf_app NOINHERIT olduğundan rol seçmeden hiçbir
     tabloyu göremez — yetkiyi veritabanı da ayrıca denetler).
  2. Trigger'ların log'a yazabilmesi için kullanıcı adı oturum ayarına konur.
  3. Trigger'ların RAISE NOTICE mesajları psycopg notice handler ile toplanır
     ve arayüzde "⚡ Trigger" bildirimi olarak gösterilir.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

ROOT = Path(__file__).resolve().parent.parent


def _env_yukle() -> None:
    """Proje kökündeki .env dosyasını (varsa) ortam değişkenlerine okur."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for satir in env.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if satir and not satir.startswith("#") and "=" in satir:
            anahtar, deger = satir.split("=", 1)
            os.environ.setdefault(anahtar.strip(), deger.strip())


_env_yukle()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://tf_app:tableflow@localhost:5432/tableflow",
)

# prepare_threshold=None: psycopg sorguları sunucu tarafında "prepared statement"
# yapmasın; her sorgu gerçek parametre değeriyle planlansın. Böylece
# LIKE '0532%' gibi önek aramalarında planner index'i seçebilir.
engine = create_engine(
    DATABASE_URL,
    connect_args={"prepare_threshold": None},
    pool_pre_ping=True,
)

DB_ROLLERI = {"admin": "tf_admin", "garson": "tf_garson", "mutfak": "tf_mutfak"}


class Tx:
    """Açık bir transaction üzerinde kısa yardımcılar."""

    def __init__(self, conn: Connection):
        self.conn = conn

    def all(self, sql: str, **params: Any) -> list[dict]:
        return [dict(r) for r in self.conn.execute(text(sql), params).mappings()]

    def one(self, sql: str, **params: Any) -> dict | None:
        row = self.conn.execute(text(sql), params).mappings().first()
        return dict(row) if row else None

    def scalar(self, sql: str, **params: Any) -> Any:
        return self.conn.execute(text(sql), params).scalar()

    def run(self, sql: str, **params: Any) -> int:
        return self.conn.execute(text(sql), params).rowcount

    def explain(self, sql: str, **params: Any) -> list[str]:
        return [r[0] for r in self.conn.execute(text("EXPLAIN " + sql), params)]


@contextmanager
def tx(user: dict | None, notices: list[str] | None = None) -> Iterator[Tx]:
    """user verilirse onun veritabanı rolüyle bir transaction açar."""
    with engine.connect() as conn:
        raw = conn.connection.driver_connection
        toplanan: list[str] = notices if notices is not None else []

        def handler(diag) -> None:
            if diag.severity_nonlocalized in ("NOTICE", "INFO", "WARNING"):
                toplanan.append(diag.message_primary)

        raw.add_notice_handler(handler)
        try:
            with conn.begin():
                if user:
                    # rol adı sabit sözlükten gelir (kullanıcı girdisi değil)
                    conn.execute(text(f"SET LOCAL ROLE {DB_ROLLERI[user['rol']]}"))
                    conn.execute(
                        text("SELECT set_config('tableflow.kullanici', :k, true)"),
                        {"k": user["kullanici_adi"]},
                    )
                yield Tx(conn)
        finally:
            raw.remove_notice_handler(handler)
