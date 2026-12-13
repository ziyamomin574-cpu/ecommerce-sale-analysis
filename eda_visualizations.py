"""Exploratory Data Analysis (EDA) and chart export script backed by DuckDB."""

from __future__ import annotations

import json
from typing import Any

import duckdb
import pandas as pd

from src.charts import (
    build_category_performance_chart,
    build_category_returns_chart,
    build_channel_performance_chart,
    build_cohort_retention_heatmap,
    build_discount_impact_chart,
    build_monthly_revenue_profit_chart,
    build_payment_method_chart,
    build_returns_cancellations_trend,
    build_state_choropleth,
    build_top_products_chart,
)
from src.config import CHARTS_DIR, DUCKDB_PATH, EDA_SUMMARY_PATH, OUTPUTS_DIR


def run_eda_and_export_charts() -> dict[str, Any]:
    """Query DuckDB KPI views, compute EDA insights, and export Plotly HTML charts."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        exec_summary = con.execute("SELECT * FROM kpi_executive_summary").df().iloc[0].to_dict()
        monthly_df = con.execute("SELECT * FROM kpi_monthly_performance ORDER BY order_month").df()
        category_df = con.execute("SELECT * FROM kpi_category_performance").df()
        product_df = con.execute("SELECT * FROM kpi_product_performance").df()
        channel_df = con.execute("SELECT * FROM kpi_channel_performance").df()
        cohort_df = con.execute("SELECT * FROM kpi_customer_retention_cohorts").df()
        state_df = con.execute("SELECT * FROM kpi_state_performance").df()
        discount_df = con.execute("SELECT * FROM kpi_discount_performance").df()
        payment_df = con.execute("SELECT * FROM kpi_payment_method_performance").df()

        yearly_df = con.execute(
            """
            SELECT
                order_year,
                COUNT(*) AS total_orders,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
                ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
                ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS completed_gross_profit,
                ROUND(
                    SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END) * 100.0
                    / NULLIF(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 0),
                    2
                ) AS gross_margin_pct,
                ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov
            FROM mart_order_enriched
            GROUP BY order_year
            ORDER BY order_year
            """
        ).df()

        order_freq_df = con.execute(
            """
            SELECT
                order_count_bucket,
                COUNT(*) AS customer_count
            FROM (
                SELECT
                    customer_id,
                    CASE
                        WHEN COUNT(*) = 1 THEN '1 order'
                        WHEN COUNT(*) = 2 THEN '2 orders'
                        WHEN COUNT(*) = 3 THEN '3 orders'
                        ELSE '4+ orders'
                    END AS order_count_bucket
                FROM fct_orders
                GROUP BY customer_id
            )
            GROUP BY order_count_bucket
            ORDER BY order_count_bucket
            """
        ).df()

        # Check returns/cancellations by discount vs no discount & imputed unit_price summary
        imputed_summary = con.execute(
            """
            SELECT
                COUNT(*) AS total_items,
                SUM(CASE WHEN unit_price_imputed THEN 1 ELSE 0 END) AS imputed_items
            FROM fct_order_items
            """
        ).df().iloc[0].to_dict()
    finally:
        con.close()

    # Export standalone interactive Plotly HTML charts
    charts = {
        "01_monthly_revenue_profit.html": build_monthly_revenue_profit_chart(monthly_df),
        "02_category_performance.html": build_category_performance_chart(category_df),
        "03_channel_performance.html": build_channel_performance_chart(channel_df),
        "04_cohort_retention_heatmap.html": build_cohort_retention_heatmap(cohort_df),
        "05_returns_cancellations_trend.html": build_returns_cancellations_trend(monthly_df),
        "06_category_returns_cancellations.html": build_category_returns_chart(category_df),
        "07_top_products.html": build_top_products_chart(product_df, top_n=12),
        "08_state_revenue_map.html": build_state_choropleth(state_df),
        "09_discount_impact.html": build_discount_impact_chart(discount_df),
        "10_payment_methods.html": build_payment_method_chart(payment_df),
    }

    for filename, fig in charts.items():
        fig.write_html(CHARTS_DIR / filename, include_plotlyjs="cdn")

    yoy_growth = {}
    if len(yearly_df) >= 2:
        r2024 = yearly_df.loc[yearly_df["order_year"] == 2024].iloc[0]
        r2025 = yearly_df.loc[yearly_df["order_year"] == 2025].iloc[0]
        yoy_growth = {
            "orders_yoy_pct": round((r2025["completed_orders"] - r2024["completed_orders"]) / r2024["completed_orders"] * 100, 2),
            "net_revenue_yoy_pct": round((r2025["completed_net_revenue"] - r2024["completed_net_revenue"]) / r2024["completed_net_revenue"] * 100, 2),
            "gross_profit_yoy_pct": round((r2025["completed_gross_profit"] - r2024["completed_gross_profit"]) / r2024["completed_gross_profit"] * 100, 2),
            "aov_yoy_pct": round((r2025["completed_aov"] - r2024["completed_aov"]) / r2024["completed_aov"] * 100, 2),
        }

    peak_month = monthly_df.sort_values("net_revenue", ascending=False).iloc[0].to_dict()
    lowest_month = monthly_df.sort_values("net_revenue", ascending=True).iloc[0].to_dict()

    eda_summary = {
        "executive_summary": {k: (int(v) if isinstance(v, (int,)) else float(v) if isinstance(v, (float,)) else v) for k, v in exec_summary.items()},
        "yearly_performance": yearly_df.to_dict(orient="records"),
        "yoy_growth_2024_to_2025": yoy_growth,
        "peak_month": peak_month,
        "lowest_month": lowest_month,
        "category_performance": category_df.to_dict(orient="records"),
        "top_10_products": product_df.head(10).to_dict(orient="records"),
        "bottom_5_products": product_df.tail(5).to_dict(orient="records"),
        "highest_return_products": product_df.sort_values("return_rate_pct", ascending=False).head(5).to_dict(orient="records"),
        "channel_performance": channel_df.to_dict(orient="records"),
        "order_frequency_distribution": order_freq_df.to_dict(orient="records"),
        "top_10_states": state_df.head(10).to_dict(orient="records"),
        "discount_performance": discount_df.to_dict(orient="records"),
        "payment_method_performance": payment_df.to_dict(orient="records"),
        "imputed_items_summary": {k: int(v) for k, v in imputed_summary.items()},
        "charts_generated": sorted(charts.keys()),
    }

    EDA_SUMMARY_PATH.write_text(json.dumps(eda_summary, indent=2, default=str), encoding="utf-8")
    return eda_summary


if __name__ == "__main__":
    result = run_eda_and_export_charts()
    print("Executive Summary:", json.dumps(result["executive_summary"], indent=2))
    print("YoY 2024->2025:", json.dumps(result["yoy_growth_2024_to_2025"], indent=2))
    print("Charts generated:", len(result["charts_generated"]))
