"""sql/ altındaki dosyaları sırayla birleştirip teslim edilecek tek parça
tableflow_schema.sql dosyasını üretir.  Kullanım: python scripts/build_schema.py"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
OUT = ROOT / "tableflow_schema.sql"

HEADER = """-- =====================================================================
-- TableFlow — Restoran Masa ve Sipariş Yönetim Sistemi
-- Veritabanı Lab 2026-27 projesi · PostgreSQL 17
-- Tek parça şema dosyası: tablolar, kısıtlar, index'ler, view'lar, tipler,
-- fonksiyonlar, trigger'lar, roller ve örnek veri.
-- Bu dosya scripts/build_schema.py ile sql/*.sql dosyalarından üretilir;
-- düzenlemeyi sql/ altındaki dosyalarda yapın.
-- Yükleme:  psql -U postgres -d tableflow -v ON_ERROR_STOP=1 -f tableflow_schema.sql
-- =====================================================================

"""


def main() -> None:
    parts = [HEADER]
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        parts.append(f"\n-- >>>>>>>>>>>>>>>>>>>>>>>>>>>> {path.name}\n\n")
        parts.append(path.read_text(encoding="utf-8").rstrip() + "\n")
    OUT.write_text("".join(parts), encoding="utf-8")
    print(f"{OUT.name} yazıldı ({sum(1 for _ in OUT.open(encoding='utf-8'))} satır)")


if __name__ == "__main__":
    main()
