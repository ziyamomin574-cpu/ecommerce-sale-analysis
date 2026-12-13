"""DuckDB SQL pipeline: loads cleaned datasets and creates analytical KPI views."""

from __future__ import annotations

import duckdb

from src.config import CLEANED_DATA_DIR, DUCKDB_PATH, SQL_DIR


def _read_sql_with_resolved_paths(filename: str) -> str:
    """Load SQL file and rewrite relative cleaned-data paths to absolute POSIX paths."""
    sql_text = (SQL_DIR / filename).read_text(encoding="utf-8")
    return sql_text.replace("data/cleaned/", f"{CLEANED_DATA_DIR.as_posix()}/")


def build_duckdb_warehouse() -> dict[str, int]:
    """Create or rebuild the DuckDB database with cleaned tables and KPI views."""
    DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    try:
        con.execute(_read_sql_with_resolved_paths("01_create_cleaned_tables.sql"))
        con.execute(_read_sql_with_resolved_paths("02_kpi_views.sql"))

        row_counts = {
            table: int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in ["dim_customers", "dim_products", "fct_orders", "fct_order_items"]
        }
    finally:
        con.close()

    return row_counts


if __name__ == "__main__":
    counts = build_duckdb_warehouse()
    print("DuckDB tables created:", counts)
