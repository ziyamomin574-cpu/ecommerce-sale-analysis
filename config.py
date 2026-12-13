"""Centralized project paths, resolved relative to the repository root."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DATA_DIR = PROJECT_ROOT / "ecommerce-sales-analysis"
DATA_DIR = PROJECT_ROOT / "data"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
SQL_DIR = PROJECT_ROOT / "sql"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"

DUCKDB_PATH = DATA_DIR / "ecommerce.duckdb"
CLEANING_REPORT_PATH = CLEANED_DATA_DIR / "cleaning_report.json"
EDA_SUMMARY_PATH = OUTPUTS_DIR / "eda_summary.json"

_DATASETS = ("customers", "products", "orders", "order_items")
RAW_FILES = {name: RAW_DATA_DIR / f"{name}.csv" for name in _DATASETS}
CLEANED_FILES = {name: CLEANED_DATA_DIR / f"{name}_clean.csv" for name in _DATASETS}
