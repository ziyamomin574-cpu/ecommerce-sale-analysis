"""Data cleaning and validation pipeline for raw e-commerce CSV datasets."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from src.config import (
    CLEANED_DATA_DIR,
    CLEANED_FILES,
    CLEANING_REPORT_PATH,
    RAW_FILES,
)


def clean_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean and standardize the customers dataset."""
    raw_rows = len(df)
    out = df.copy()

    out["customer_id"] = pd.to_numeric(out["customer_id"], errors="raise").astype("int64")
    out["signup_date"] = pd.to_datetime(out["signup_date"], errors="raise").dt.strftime("%Y-%m-%d")
    out["state"] = out["state"].astype(str).str.strip().str.upper()
    out["acquisition_channel"] = out["acquisition_channel"].astype(str).str.strip().str.lower()

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().reset_index(drop=True)

    id_dups = int(out.duplicated(subset=["customer_id"]).sum())
    out = out.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)
    out = out.sort_values("customer_id").reset_index(drop=True)

    report = {
        "raw_rows": raw_rows,
        "clean_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "duplicate_customer_ids_removed": id_dups,
        "null_counts": {k: int(v) for k, v in out.isna().sum().to_dict().items()},
        "unique_states": int(out["state"].nunique()),
        "unique_channels": int(out["acquisition_channel"].nunique()),
        "signup_date_min": str(out["signup_date"].min()),
        "signup_date_max": str(out["signup_date"].max()),
    }
    return out, report


def clean_products(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean products dataset, trimming whitespace and normalizing category casing."""
    raw_rows = len(df)
    raw_categories = sorted(df["category"].astype(str).unique().tolist())
    whitespace_issues = int((df["category"].astype(str) != df["category"].astype(str).str.strip()).sum())

    out = df.copy()
    out["product_id"] = pd.to_numeric(out["product_id"], errors="raise").astype("int64")
    out["product_name"] = out["product_name"].astype(str).str.strip()
    out["category"] = out["category"].astype(str).str.strip().str.title()
    out["list_price"] = pd.to_numeric(out["list_price"], errors="raise").round(2)
    out["unit_cost"] = pd.to_numeric(out["unit_cost"], errors="raise").round(2)

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates(subset=["product_id"], keep="first").sort_values("product_id").reset_index(drop=True)

    if (out["list_price"] <= 0).any() or (out["unit_cost"] <= 0).any():
        raise ValueError("Invalid non-positive price or cost in products.")

    clean_categories = sorted(out["category"].unique().tolist())

    report = {
        "raw_rows": raw_rows,
        "clean_rows": len(out),
        "duplicates_removed": exact_dups,
        "category_whitespace_issues_fixed": whitespace_issues,
        "raw_category_variants_count": len(raw_categories),
        "raw_category_variants": raw_categories,
        "clean_categories_count": len(clean_categories),
        "clean_categories": clean_categories,
        "null_counts": {k: int(v) for k, v in out.isna().sum().to_dict().items()},
    }
    return out, report


def clean_orders(df: pd.DataFrame, valid_customer_ids: set[int]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean orders dataset: remove duplicates, normalize text, and handle missing discount codes."""
    raw_rows = len(df)
    out = df.copy()

    out["order_id"] = pd.to_numeric(out["order_id"], errors="raise").astype("int64")
    out["customer_id"] = pd.to_numeric(out["customer_id"], errors="raise").astype("int64")
    out["order_date"] = pd.to_datetime(out["order_date"], errors="raise")
    out["status"] = out["status"].astype(str).str.strip().str.lower()
    out["payment_method"] = out["payment_method"].astype(str).str.strip().str.lower()

    raw_missing_discount = int(out["discount_code"].isna().sum() + (out["discount_code"].fillna("").astype(str).str.strip() == "").sum())
    out["discount_code"] = (
        out["discount_code"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
        .replace("", "NONE")
    )
    out["has_discount"] = out["discount_code"] != "NONE"
    out["shipping_fee"] = pd.to_numeric(out["shipping_fee"], errors="raise").round(2)

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().reset_index(drop=True)

    id_dups = int(out.duplicated(subset=["order_id"]).sum())
    out = out.drop_duplicates(subset=["order_id"], keep="first").reset_index(drop=True)

    orphan_customers = int((~out["customer_id"].isin(valid_customer_ids)).sum())
    if orphan_customers > 0:
        raise ValueError(f"Found {orphan_customers} orders with unknown customer_id.")

    out = out.sort_values(["order_date", "order_id"]).reset_index(drop=True)
    out["order_date"] = out["order_date"].dt.strftime("%Y-%m-%d %H:%M:%S")

    report = {
        "raw_rows": raw_rows,
        "clean_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "duplicate_order_ids_removed": id_dups,
        "missing_discount_codes_standardized_to_NONE": raw_missing_discount,
        "orphan_customer_records": orphan_customers,
        "status_distribution": {str(k): int(v) for k, v in out["status"].value_counts().to_dict().items()},
        "payment_method_distribution": {str(k): int(v) for k, v in out["payment_method"].value_counts().to_dict().items()},
        "discount_code_distribution": {str(k): int(v) for k, v in out["discount_code"].value_counts().to_dict().items()},
        "order_date_min": str(out["order_date"].min()),
        "order_date_max": str(out["order_date"].max()),
        "null_counts": {k: int(v) for k, v in out.isna().sum().to_dict().items()},
    }
    return out, report


def clean_order_items(
    df: pd.DataFrame,
    orders_clean: pd.DataFrame,
    products_clean: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean order_items dataset and impute missing unit_price using (product_id, order_year) prices."""
    raw_rows = len(df)
    out = df.copy()

    out["order_id"] = pd.to_numeric(out["order_id"], errors="raise").astype("int64")
    out["product_id"] = pd.to_numeric(out["product_id"], errors="raise").astype("int64")
    out["quantity"] = pd.to_numeric(out["quantity"], errors="raise").astype("int64")
    out["unit_price"] = pd.to_numeric(out["unit_price"], errors="coerce")
    out["discount_amount"] = pd.to_numeric(out["discount_amount"], errors="raise").fillna(0.0).round(2)

    exact_dups = int(out.duplicated().sum())
    out = out.drop_duplicates().reset_index(drop=True)

    missing_unit_price_count = int(out["unit_price"].isna().sum())
    out["unit_price_imputed"] = out["unit_price"].isna()

    order_years = orders_clean[["order_id", "order_date"]].copy()
    order_years["order_year"] = pd.to_datetime(order_years["order_date"]).dt.year
    out = out.merge(order_years[["order_id", "order_year"]], on="order_id", how="left")
    out = out.merge(products_clean[["product_id", "list_price"]], on="product_id", how="left")

    # Compute historical median unit_price per (product_id, order_year) from observed rows
    observed_prices = (
        out.loc[~out["unit_price"].isna()]
        .groupby(["product_id", "order_year"], as_index=False)["unit_price"]
        .median()
        .rename(columns={"unit_price": "observed_year_price"})
    )
    out = out.merge(observed_prices, on=["product_id", "order_year"], how="left")

    fallback_price = out["list_price"].where(out["order_year"] <= 2024, (out["list_price"] * 1.05).round(2))
    out["unit_price"] = out["unit_price"].fillna(out["observed_year_price"]).fillna(fallback_price).round(2)

    out["gross_revenue"] = (out["quantity"] * out["unit_price"]).round(2)
    out["net_revenue"] = (out["gross_revenue"] - out["discount_amount"]).round(2)

    valid_orders = set(orders_clean["order_id"].tolist())
    valid_products = set(products_clean["product_id"].tolist())
    orphan_orders = int((~out["order_id"].isin(valid_orders)).sum())
    orphan_products = int((~out["product_id"].isin(valid_products)).sum())
    if orphan_orders > 0 or orphan_products > 0:
        raise ValueError(f"Referential integrity error: orphan_orders={orphan_orders}, orphan_products={orphan_products}")

    if (out["quantity"] <= 0).any() or (out["unit_price"] <= 0).any() or (out["net_revenue"] < 0).any():
        raise ValueError("Invalid negative or zero numeric values in order_items.")

    out = out[
        [
            "order_id",
            "product_id",
            "quantity",
            "unit_price",
            "discount_amount",
            "gross_revenue",
            "net_revenue",
            "unit_price_imputed",
        ]
    ].sort_values(["order_id", "product_id"]).reset_index(drop=True)

    report = {
        "raw_rows": raw_rows,
        "clean_rows": len(out),
        "exact_duplicates_removed": exact_dups,
        "missing_unit_price_imputed": missing_unit_price_count,
        "orphan_orders": orphan_orders,
        "orphan_products": orphan_products,
        "null_counts": {k: int(v) for k, v in out.isna().sum().to_dict().items()},
        "total_gross_revenue_all_statuses": round(float(out["gross_revenue"].sum()), 2),
        "total_discount_amount_all_statuses": round(float(out["discount_amount"].sum()), 2),
        "total_net_revenue_all_statuses": round(float(out["net_revenue"].sum()), 2),
    }
    return out, report


def run_data_cleaning() -> dict[str, Any]:
    """Execute full cleaning pipeline and save cleaned CSVs + audit report."""
    CLEANED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    raw_customers = pd.read_csv(RAW_FILES["customers"], dtype=str, keep_default_na=False)
    raw_products = pd.read_csv(RAW_FILES["products"], dtype=str, keep_default_na=False)
    raw_orders = pd.read_csv(RAW_FILES["orders"], dtype=str, keep_default_na=False)
    raw_items = pd.read_csv(RAW_FILES["order_items"], dtype=str, keep_default_na=False)

    customers_clean, customers_report = clean_customers(raw_customers)
    products_clean, products_report = clean_products(raw_products)
    orders_clean, orders_report = clean_orders(raw_orders, set(customers_clean["customer_id"].tolist()))
    items_clean, items_report = clean_order_items(raw_items, orders_clean, products_clean)

    customers_clean.to_csv(CLEANED_FILES["customers"], index=False)
    products_clean.to_csv(CLEANED_FILES["products"], index=False)
    orders_clean.to_csv(CLEANED_FILES["orders"], index=False)
    items_clean.to_csv(CLEANED_FILES["order_items"], index=False)

    full_report = {
        "customers": customers_report,
        "products": products_report,
        "orders": orders_report,
        "order_items": items_report,
    }
    CLEANING_REPORT_PATH.write_text(json.dumps(full_report, indent=2), encoding="utf-8")
    return full_report


if __name__ == "__main__":
    summary = run_data_cleaning()
    print(json.dumps(summary, indent=2))
