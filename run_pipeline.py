"""Single entry-point runner for data cleaning, DuckDB warehouse build, and EDA export."""

from __future__ import annotations

import json

from src.config import CLEANED_FILES, RAW_FILES
from src.data_cleaning import run_data_cleaning
from src.duckdb_pipeline import build_duckdb_warehouse
from src.eda_visualizations import run_eda_and_export_charts


def main() -> None:
    if all(path.exists() for path in RAW_FILES.values()):
        print("Step 1/3: Running data cleaning...")
        cleaning_report = run_data_cleaning()
        print(
            "  Cleaned rows:",
            {k: v["clean_rows"] for k, v in cleaning_report.items()},
        )
    elif all(path.exists() for path in CLEANED_FILES.values()):
        print("Step 1/3: Raw CSVs not found; using existing files in data/cleaned/.")
    else:
        raise FileNotFoundError("Neither the raw CSVs nor the cleaned CSVs were found.")

    print("Step 2/3: Building DuckDB tables and KPI views...")
    table_counts = build_duckdb_warehouse()
    print("  DuckDB tables:", table_counts)

    print("Step 3/3: Running EDA and exporting Plotly charts...")
    eda_summary = run_eda_and_export_charts()
    print("  Executive KPIs:", json.dumps(eda_summary["executive_summary"], indent=2))
    print(f"  Exported {len(eda_summary['charts_generated'])} charts to outputs/charts/")


if __name__ == "__main__":
    main()
