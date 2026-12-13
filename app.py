"""Interactive Streamlit E-Commerce Sales & Profitability Analytics Dashboard."""

from __future__ import annotations

import json
from typing import Any

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

from src.charts import (
    PALETTE,
    build_category_margin_scatter,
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
from src.config import CLEANING_REPORT_PATH, DUCKDB_PATH

st.set_page_config(
    page_title="E-Commerce Sales Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _get_connection() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DUCKDB_PATH), read_only=True)


@st.cache_data(ttl=300)
def load_filter_options() -> dict[str, Any]:
    con = _get_connection()
    try:
        min_date, max_date = con.execute(
            "SELECT MIN(order_date), MAX(order_date) FROM fct_orders"
        ).fetchone()
        categories = [r[0] for r in con.execute("SELECT DISTINCT category FROM dim_products ORDER BY 1").fetchall()]
        channels = [r[0] for r in con.execute("SELECT DISTINCT acquisition_channel FROM dim_customers ORDER BY 1").fetchall()]
        statuses = [r[0] for r in con.execute("SELECT DISTINCT status FROM fct_orders ORDER BY 1").fetchall()]
        payments = [r[0] for r in con.execute("SELECT DISTINCT payment_method FROM fct_orders ORDER BY 1").fetchall()]
        discounts = [r[0] for r in con.execute("SELECT DISTINCT discount_code FROM fct_orders ORDER BY 1").fetchall()]
        states = [r[0] for r in con.execute("SELECT DISTINCT state FROM dim_customers ORDER BY 1").fetchall()]
    finally:
        con.close()
    return {
        "min_date": pd.to_datetime(min_date).date(),
        "max_date": pd.to_datetime(max_date).date(),
        "categories": categories,
        "channels": channels,
        "statuses": statuses,
        "payments": payments,
        "discounts": discounts,
        "states": states,
    }


@st.cache_data(ttl=300)
def load_filtered_line_items(
    start_date: str,
    end_date: str,
    statuses: tuple[str, ...],
    categories: tuple[str, ...],
    channels: tuple[str, ...],
    payments: tuple[str, ...],
    discounts: tuple[str, ...],
    states: tuple[str, ...],
) -> pd.DataFrame:
    con = _get_connection()
    try:
        query = """
            SELECT
                o.order_id,
                o.customer_id,
                o.order_date,
                o.order_year,
                o.order_month,
                o.order_quarter,
                o.status,
                o.payment_method,
                o.discount_code,
                o.has_discount,
                o.shipping_fee,
                c.signup_date,
                c.signup_quarter,
                c.state,
                c.acquisition_channel,
                p.product_id,
                p.product_name,
                p.category,
                oi.quantity,
                oi.unit_price,
                oi.discount_amount,
                oi.gross_revenue,
                oi.net_revenue,
                oi.cogs,
                oi.gross_profit
            FROM fct_order_items AS oi
            INNER JOIN fct_orders AS o ON oi.order_id = o.order_id
            INNER JOIN dim_products AS p ON oi.product_id = p.product_id
            INNER JOIN dim_customers AS c ON o.customer_id = c.customer_id
            WHERE o.order_date BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)
        """
        df = con.execute(query, [start_date, end_date]).df()
    finally:
        con.close()

    mask = (
        df["status"].isin(statuses)
        & df["category"].isin(categories)
        & df["acquisition_channel"].isin(channels)
        & df["payment_method"].isin(payments)
        & df["discount_code"].isin(discounts)
        & df["state"].isin(states)
    )
    return df.loc[mask].copy()


@st.cache_data(ttl=300)
def load_view(view_name: str) -> pd.DataFrame:
    con = _get_connection()
    try:
        return con.execute(f"SELECT * FROM {view_name}").df()
    finally:
        con.close()


@st.cache_data(ttl=300)
def load_cleaning_report() -> dict[str, Any]:
    if CLEANING_REPORT_PATH.exists():
        return json.loads(CLEANING_REPORT_PATH.read_text(encoding="utf-8"))
    return {}


def main() -> None:
    if not DUCKDB_PATH.exists():
        st.error("DuckDB database not found at `data/ecommerce.duckdb`. Run `python run_pipeline.py` first.")
        st.stop()

    st.title("E-Commerce Sales, Margin & Retention Analytics")
    st.caption("Powered by Cleaned CSVs, DuckDB SQL Marts, Plotly & Streamlit")

    opts = load_filter_options()

    with st.sidebar:
        st.header("Dashboard Filters")
        date_range = st.date_input(
            "Order Date Range",
            value=(opts["min_date"], opts["max_date"]),
            min_value=opts["min_date"],
            max_value=opts["max_date"],
        )
        if isinstance(date_range, tuple) and len(date_range) == 2:
            start_date, end_date = date_range
        else:
            start_date, end_date = opts["min_date"], opts["max_date"]

        selected_statuses = st.multiselect("Order Status", opts["statuses"], default=opts["statuses"])
        selected_categories = st.multiselect("Product Category", opts["categories"], default=opts["categories"])
        selected_channels = st.multiselect("Acquisition Channel", opts["channels"], default=opts["channels"])
        selected_payments = st.multiselect("Payment Method", opts["payments"], default=opts["payments"])
        selected_discounts = st.multiselect("Discount Code", opts["discounts"], default=opts["discounts"])
        selected_states = st.multiselect(
            "Customer State (leave empty = All)",
            opts["states"],
            default=[],
        )

    effective_states = tuple(selected_states) if selected_states else tuple(opts["states"])
    if not (selected_statuses and selected_categories and selected_channels and selected_payments and selected_discounts):
        st.warning("Select at least one option in each filter to display metrics.")
        st.stop()

    df = load_filtered_line_items(
        start_date=str(start_date),
        end_date=str(end_date),
        statuses=tuple(selected_statuses),
        categories=tuple(selected_categories),
        channels=tuple(selected_channels),
        payments=tuple(selected_payments),
        discounts=tuple(selected_discounts),
        states=effective_states,
    )

    if df.empty:
        st.warning("No matching records for the current filter selection.")
        st.stop()

    # Order-level aggregation from filtered items
    order_df = (
        df.groupby(
            ["order_id", "customer_id", "order_date", "order_year", "order_month", "status", "payment_method", "discount_code", "acquisition_channel", "state"],
            as_index=False,
        )
        .agg(
            gross_revenue=("gross_revenue", "sum"),
            discount_amount=("discount_amount", "sum"),
            net_revenue=("net_revenue", "sum"),
            cogs=("cogs", "sum"),
            gross_profit=("gross_profit", "sum"),
            units=("quantity", "sum"),
        )
    )

    completed_orders = order_df[order_df["status"] == "completed"]
    total_orders = len(order_df)
    n_completed = len(completed_orders)
    n_returned = int((order_df["status"] == "returned").sum())
    n_canceled = int((order_df["status"] == "canceled").sum())

    comp_net_rev = float(completed_orders["net_revenue"].sum())
    comp_profit = float(completed_orders["gross_profit"].sum())
    comp_margin_pct = (comp_profit / comp_net_rev * 100.0) if comp_net_rev > 0 else 0.0
    comp_aov = (comp_net_rev / n_completed) if n_completed > 0 else 0.0
    return_rate = (n_returned / total_orders * 100.0) if total_orders > 0 else 0.0
    cancel_rate = (n_canceled / total_orders * 100.0) if total_orders > 0 else 0.0

    cust_orders = order_df.groupby("customer_id")["order_id"].nunique()
    active_buyers = len(cust_orders)
    repeat_buyers = int((cust_orders >= 2).sum())
    repeat_rate = (repeat_buyers / active_buyers * 100.0) if active_buyers > 0 else 0.0

    # Top KPI cards
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Completed Net Revenue", f"${comp_net_rev:,.2f}", f"{n_completed:,} completed orders")
    c2.metric("Completed Gross Profit", f"${comp_profit:,.2f}", f"{comp_margin_pct:.2f}% gross margin")
    c3.metric("Average Order Value (AOV)", f"${comp_aov:,.2f}", f"{active_buyers:,} active customers")
    c4.metric("Repeat Buyer Rate", f"{repeat_rate:.1f}%", f"Return {return_rate:.2f}% | Cancel {cancel_rate:.2f}%")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "Overview & Trends",
            "Products & Categories",
            "Retention & Geography",
            "Channels, Discounts & Returns",
            "Data Quality & SQL Explorer",
        ]
    )

    with tab1:
        monthly = (
            order_df.groupby(["order_month", "order_year"], as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "total_orders": len(g),
                        "completed_orders": int((g["status"] == "completed").sum()),
                        "return_rate_pct": round((g["status"] == "returned").mean() * 100.0, 2),
                        "cancel_rate_pct": round((g["status"] == "canceled").mean() * 100.0, 2),
                        "net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                        "gross_profit": round(g.loc[g["status"] == "completed", "gross_profit"].sum(), 2),
                    }
                ),
                include_groups=False,
            )
            .sort_values("order_month")
        )
        monthly["gross_margin_pct"] = (
            (monthly["gross_profit"] / monthly["net_revenue"].replace(0, pd.NA)) * 100.0
        ).fillna(0.0).round(2)

        st.plotly_chart(build_monthly_revenue_profit_chart(monthly), width="stretch")

        col_a, col_b = st.columns(2)
        with col_a:
            yearly = (
                order_df[order_df["status"] == "completed"]
                .groupby("order_year", as_index=False)
                .agg(
                    completed_orders=("order_id", "nunique"),
                    net_revenue=("net_revenue", "sum"),
                    gross_profit=("gross_profit", "sum"),
                    units=("units", "sum"),
                )
            )
            if not yearly.empty:
                yearly["gross_margin_pct"] = (yearly["gross_profit"] / yearly["net_revenue"] * 100.0).round(2)
                yearly["aov"] = (yearly["net_revenue"] / yearly["completed_orders"]).round(2)
            st.subheader("Annual Completed Performance")
            st.dataframe(yearly, width="stretch", hide_index=True)

        with col_b:
            st.subheader("Key Business Takeaways")
            if not monthly.empty:
                best_m = monthly.sort_values("net_revenue", ascending=False).iloc[0]
                st.info(
                    f"- **Peak Revenue Month:** `{best_m['order_month']}` generated **${best_m['net_revenue']:,.2f}** in completed net revenue.\n"
                    f"- **Profitability:** Completed gross margin is **{comp_margin_pct:.2f}%** across **{n_completed:,}** completed orders.\n"
                    f"- **Retention:** **{repeat_buyers:,}** of **{active_buyers:,}** buyers (**{repeat_rate:.1f}%**) placed 2+ orders in the selected slice.\n"
                    f"- **Order Leakage:** Returns (**{n_returned:,}**, {return_rate:.2f}%) and cancellations (**{n_canceled:,}**, {cancel_rate:.2f}%) account for **{return_rate + cancel_rate:.2f}%** of orders."
                )

    with tab2:
        cat_agg = (
            df.groupby("category", as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "total_orders": g["order_id"].nunique(),
                        "completed_orders": g.loc[g["status"] == "completed", "order_id"].nunique(),
                        "completed_units": int(g.loc[g["status"] == "completed", "quantity"].sum()),
                        "net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                        "gross_profit": round(g.loc[g["status"] == "completed", "gross_profit"].sum(), 2),
                        "order_return_rate_pct": round(
                            g.loc[g["status"] == "returned", "order_id"].nunique() * 100.0 / max(g["order_id"].nunique(), 1),
                            2,
                        ),
                        "order_cancel_rate_pct": round(
                            g.loc[g["status"] == "canceled", "order_id"].nunique() * 100.0 / max(g["order_id"].nunique(), 1),
                            2,
                        ),
                    }
                ),
                include_groups=False,
            )
            .sort_values("net_revenue", ascending=False)
        )
        cat_agg["gross_margin_pct"] = (
            (cat_agg["gross_profit"] / cat_agg["net_revenue"].replace(0, pd.NA)) * 100.0
        ).fillna(0.0).round(2)

        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(build_category_performance_chart(cat_agg), width="stretch")
        with col2:
            st.plotly_chart(build_category_margin_scatter(cat_agg), width="stretch")

        prod_agg = (
            df.groupby(["product_id", "product_name", "category"], as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "total_orders": g["order_id"].nunique(),
                        "completed_units": int(g.loc[g["status"] == "completed", "quantity"].sum()),
                        "net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                        "gross_profit": round(g.loc[g["status"] == "completed", "gross_profit"].sum(), 2),
                        "return_rate_pct": round(
                            g.loc[g["status"] == "returned", "order_id"].nunique() * 100.0 / max(g["order_id"].nunique(), 1),
                            2,
                        ),
                    }
                ),
                include_groups=False,
            )
            .sort_values("net_revenue", ascending=False)
        )
        prod_agg["gross_margin_pct"] = (
            (prod_agg["gross_profit"] / prod_agg["net_revenue"].replace(0, pd.NA)) * 100.0
        ).fillna(0.0).round(2)

        top_n = st.slider("Top N Products to Plot", min_value=5, max_value=25, value=12)
        st.plotly_chart(build_top_products_chart(prod_agg, top_n=top_n), width="stretch")
        st.subheader("Product Performance Table")
        st.dataframe(prod_agg, width="stretch", hide_index=True)

    with tab3:
        cohort_df = load_view("kpi_customer_retention_cohorts")
        st.plotly_chart(build_cohort_retention_heatmap(cohort_df), width="stretch")

        col_l, col_r = st.columns([1, 1.4])
        with col_l:
            freq_df = cust_orders.value_counts().sort_index().reset_index()
            freq_df.columns = ["orders_placed", "customers"]
            freq_df["bucket"] = freq_df["orders_placed"].apply(lambda n: f"{n} order{'s' if n > 1 else ''}" if n < 5 else "5+ orders")
            freq_grouped = freq_df.groupby("bucket", as_index=False)["customers"].sum()
            fig_freq = px.bar(
                freq_grouped,
                x="bucket",
                y="customers",
                title="Customer Order Frequency Distribution (Filtered Slice)",
                color_discrete_sequence=[PALETTE["secondary"]],
            )
            fig_freq.update_layout(template="plotly_white", height=430)
            st.plotly_chart(fig_freq, width="stretch")

        with col_r:
            state_agg = (
                order_df.groupby("state", as_index=False)
                .apply(
                    lambda g: pd.Series(
                        {
                            "active_customers": g["customer_id"].nunique(),
                            "completed_orders": int((g["status"] == "completed").sum()),
                            "completed_net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                            "completed_gross_profit": round(g.loc[g["status"] == "completed", "gross_profit"].sum(), 2),
                        }
                    ),
                    include_groups=False,
                )
                .sort_values("completed_net_revenue", ascending=False)
            )
            state_agg["completed_aov"] = (
                state_agg["completed_net_revenue"] / state_agg["completed_orders"].replace(0, pd.NA)
            ).fillna(0.0).round(2)
            st.plotly_chart(build_state_choropleth(state_agg), width="stretch")

    with tab4:
        chan_df = load_view("kpi_channel_performance")
        st.plotly_chart(build_channel_performance_chart(chan_df), width="stretch")
        st.dataframe(chan_df, width="stretch", hide_index=True)

        col_d, col_p = st.columns(2)
        with col_d:
            disc_agg = (
                order_df.groupby("discount_code", as_index=False)
                .apply(
                    lambda g: pd.Series(
                        {
                            "total_orders": len(g),
                            "completed_orders": int((g["status"] == "completed").sum()),
                            "completed_net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                            "completed_gross_profit": round(g.loc[g["status"] == "completed", "gross_profit"].sum(), 2),
                        }
                    ),
                    include_groups=False,
                )
                .sort_values("completed_net_revenue", ascending=False)
            )
            disc_agg["gross_margin_pct"] = (
                (disc_agg["completed_gross_profit"] / disc_agg["completed_net_revenue"].replace(0, pd.NA)) * 100.0
            ).fillna(0.0).round(2)
            st.plotly_chart(build_discount_impact_chart(disc_agg), width="stretch")

        with col_p:
            pay_agg = (
                order_df.groupby("payment_method", as_index=False)
                .apply(
                    lambda g: pd.Series(
                        {
                            "completed_net_revenue": round(g.loc[g["status"] == "completed", "net_revenue"].sum(), 2),
                        }
                    ),
                    include_groups=False,
                )
            )
            st.plotly_chart(build_payment_method_chart(pay_agg), width="stretch")

        col_rt1, col_rt2 = st.columns(2)
        with col_rt1:
            st.plotly_chart(build_returns_cancellations_trend(monthly), width="stretch")
        with col_rt2:
            st.plotly_chart(build_category_returns_chart(cat_agg), width="stretch")

    with tab5:
        st.subheader("Data Cleaning Audit Summary")
        report = load_cleaning_report()
        if report:
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Duplicate Orders Removed", report["orders"]["exact_duplicates_removed"], f"{report['orders']['raw_rows']} -> {report['orders']['clean_rows']}")
            r2.metric("Imputed Item Prices", report["order_items"]["missing_unit_price_imputed"], "Matched by (product_id, year)")
            r3.metric("Category Variants Fixed", f"{report['products']['raw_category_variants_count']} -> {report['products']['clean_categories_count']}", f"{report['products']['category_whitespace_issues_fixed']} whitespace fixes")
            r4.metric("Discount Codes Standardized", report["orders"]["missing_discount_codes_standardized_to_NONE"], "Empty strings -> NONE")
            with st.expander("View Full Cleaning Audit JSON"):
                st.json(report)

        st.subheader("Live DuckDB SQL Explorer (Read-Only)")
        preset_queries = {
            "Executive Summary KPI": "SELECT * FROM kpi_executive_summary;",
            "Monthly Performance": "SELECT * FROM kpi_monthly_performance ORDER BY order_month;",
            "Category Performance": "SELECT * FROM kpi_category_performance;",
            "Channel Performance": "SELECT * FROM kpi_channel_performance;",
            "Top 15 Products": "SELECT * FROM kpi_product_performance LIMIT 15;",
            "Discount Code Impact": "SELECT * FROM kpi_discount_performance;",
        }
        chosen_preset = st.selectbox("Choose a Preset SQL Query", list(preset_queries.keys()))
        sql_input = st.text_area("DuckDB SQL Query (SELECT / WITH only)", value=preset_queries[chosen_preset], height=110)

        if st.button("Run SQL Query"):
            cleaned_sql = sql_input.strip()
            first_kw = cleaned_sql.split()[0].upper() if cleaned_sql else ""
            if first_kw not in {"SELECT", "WITH", "SHOW", "DESCRIBE", "PRAGMA"}:
                st.error("Only read-only SELECT / WITH / SHOW / DESCRIBE queries are permitted.")
            else:
                con = _get_connection()
                try:
                    res_df = con.execute(cleaned_sql).df()
                    st.success(f"Returned {len(res_df):,} rows.")
                    st.dataframe(res_df, width="stretch", hide_index=True)
                except Exception as exc:
                    st.error(f"Query failed: {exc}")
                finally:
                    con.close()


if __name__ == "__main__":
    main()
