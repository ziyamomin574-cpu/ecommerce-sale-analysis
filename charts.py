"""Shared Plotly figure builders reused by EDA export and Streamlit dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

PALETTE = {
    "primary": "#1F4E79",
    "secondary": "#2E86AB",
    "accent": "#F18F01",
    "profit": "#2A9D8F",
    "danger": "#D64550",
    "warning": "#E9C46A",
    "neutral": "#6C757D",
}


def _apply_clean_layout(fig: go.Figure, title: str, height: int = 430) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0.01, font=dict(size=17)),
        template="plotly_white",
        height=height,
        margin=dict(l=40, r=30, t=60, b=45),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        hovermode="x unified",
    )
    return fig


def build_monthly_revenue_profit_chart(monthly_df: pd.DataFrame) -> go.Figure:
    """Create monthly net revenue, gross profit, and margin % chart."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=monthly_df["order_month"],
            y=monthly_df["net_revenue"],
            name="Net Revenue ($)",
            marker_color=PALETTE["primary"],
            opacity=0.88,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=monthly_df["order_month"],
            y=monthly_df["gross_profit"],
            name="Gross Profit ($)",
            marker_color=PALETTE["profit"],
            opacity=0.92,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=monthly_df["order_month"],
            y=monthly_df["gross_margin_pct"],
            name="Gross Margin (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["accent"], width=2.5),
            marker=dict(size=6),
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Amount (USD)", tickprefix="$", secondary_y=False)
    fig.update_yaxes(title_text="Gross Margin (%)", ticksuffix="%", range=[0, 70], secondary_y=True)
    fig.update_xaxes(title_text="Order Month", tickangle=-45)
    fig.update_layout(barmode="group")
    return _apply_clean_layout(fig, "Monthly Completed Revenue, Gross Profit & Margin %", height=460)


def build_category_performance_chart(cat_df: pd.DataFrame) -> go.Figure:
    """Create category net revenue & gross profit bars with margin % line."""
    df = cat_df.sort_values("net_revenue", ascending=True)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            y=df["category"],
            x=df["net_revenue"],
            name="Net Revenue ($)",
            orientation="h",
            marker_color=PALETTE["primary"],
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            y=df["category"],
            x=df["gross_profit"],
            name="Gross Profit ($)",
            orientation="h",
            marker_color=PALETTE["profit"],
        ),
        secondary_y=False,
    )
    fig.update_xaxes(title_text="USD", tickprefix="$")
    fig.update_yaxes(title_text="")
    fig.update_layout(barmode="group", hovermode="y unified")
    return _apply_clean_layout(fig, "Category Net Revenue & Gross Profit (Completed Orders)", height=430)


def build_category_margin_scatter(cat_df: pd.DataFrame) -> go.Figure:
    """Scatter plot of category net revenue vs gross margin % sized by units."""
    fig = px.scatter(
        cat_df,
        x="net_revenue",
        y="gross_margin_pct",
        size="completed_units",
        color="category",
        text="category",
        hover_data=["completed_orders", "gross_profit", "order_return_rate_pct"],
        labels={
            "net_revenue": "Net Revenue ($)",
            "gross_margin_pct": "Gross Margin (%)",
            "completed_units": "Units Sold",
        },
    )
    fig.update_traces(textposition="top center")
    fig.update_xaxes(tickprefix="$")
    fig.update_yaxes(ticksuffix="%")
    return _apply_clean_layout(fig, "Category Revenue vs. Gross Margin % (Bubble = Units Sold)", height=430)


def build_channel_performance_chart(chan_df: pd.DataFrame) -> go.Figure:
    """Create marketing channel revenue & conversion/repeat rate chart."""
    df = chan_df.sort_values("completed_net_revenue", ascending=False)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=df["acquisition_channel"],
            y=df["completed_net_revenue"],
            name="Completed Net Revenue ($)",
            marker_color=PALETTE["secondary"],
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["acquisition_channel"],
            y=df["buyer_conversion_pct"],
            name="Buyer Conversion (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["accent"], width=2.5),
            marker=dict(size=8),
        ),
        secondary_y=True,
    )
    fig.add_trace(
        go.Scatter(
            x=df["acquisition_channel"],
            y=df["repeat_rate_pct"],
            name="Repeat Buyer Rate (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["profit"], width=2.5, dash="dot"),
            marker=dict(size=8),
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Net Revenue (USD)", tickprefix="$", secondary_y=False)
    fig.update_yaxes(title_text="Rate (%)", ticksuffix="%", range=[0, 100], secondary_y=True)
    fig.update_xaxes(title_text="Acquisition Channel")
    return _apply_clean_layout(fig, "Acquisition Channel Revenue, Buyer Conversion & Repeat Rate", height=440)


def build_cohort_retention_heatmap(cohort_df: pd.DataFrame) -> go.Figure:
    """Create quarterly signup cohort retention heatmap (%)."""
    pivot = cohort_df.pivot(index="cohort_quarter", columns="quarter_offset", values="retention_pct").fillna(0.0)
    pivot = pivot.sort_index()
    z_vals = pivot.values
    text_vals = [[f"{v:.1f}%" if v > 0 else "" for v in row] for row in z_vals]

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=[f"Q+{int(c)}" for c in pivot.columns],
            y=list(pivot.index),
            text=text_vals,
            texttemplate="%{text}",
            colorscale="YlGnBu",
            colorbar=dict(title="Retention %"),
            hovertemplate="Cohort: %{y}<br>Period: %{x}<br>Active Customer Rate: %{z:.2f}%<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Quarters Since Signup")
    fig.update_yaxes(title_text="Signup Cohort Quarter", autorange="reversed")
    fig.update_layout(
        title=dict(text="Customer Cohort Activity & Retention Rate (%) by Quarter Offset", x=0.01, font=dict(size=17)),
        template="plotly_white",
        height=480,
        margin=dict(l=70, r=30, t=60, b=50),
    )
    return fig


def build_returns_cancellations_trend(monthly_df: pd.DataFrame) -> go.Figure:
    """Plot monthly return rate % and cancellation rate %."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["order_month"],
            y=monthly_df["return_rate_pct"],
            name="Return Rate (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["warning"], width=2.5),
            marker=dict(size=6),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=monthly_df["order_month"],
            y=monthly_df["cancel_rate_pct"],
            name="Cancellation Rate (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["danger"], width=2.5),
            marker=dict(size=6),
        )
    )
    fig.update_xaxes(title_text="Order Month", tickangle=-45)
    fig.update_yaxes(title_text="Rate (%)", ticksuffix="%")
    return _apply_clean_layout(fig, "Monthly Order Return & Cancellation Rates (%)", height=410)


def build_category_returns_chart(cat_df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart of order return & cancel rates by category."""
    df = cat_df.sort_values("order_return_rate_pct", ascending=False)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df["category"],
            y=df["order_return_rate_pct"],
            name="Return Rate (%)",
            marker_color=PALETTE["warning"],
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["category"],
            y=df["order_cancel_rate_pct"],
            name="Cancellation Rate (%)",
            marker_color=PALETTE["danger"],
        )
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Category")
    fig.update_yaxes(title_text="Rate (%)", ticksuffix="%")
    return _apply_clean_layout(fig, "Return & Cancellation Rates by Product Category", height=410)


def build_top_products_chart(prod_df: pd.DataFrame, top_n: int = 12) -> go.Figure:
    """Horizontal bar chart of top N products by completed net revenue colored by gross margin %."""
    df = prod_df.sort_values("net_revenue", ascending=False).head(top_n).sort_values("net_revenue", ascending=True)
    fig = px.bar(
        df,
        x="net_revenue",
        y="product_name",
        color="gross_margin_pct",
        orientation="h",
        color_continuous_scale="Tealgrn",
        hover_data=["category", "completed_units", "gross_profit", "return_rate_pct"],
        labels={
            "net_revenue": "Net Revenue ($)",
            "product_name": "",
            "gross_margin_pct": "Margin %",
        },
    )
    fig.update_xaxes(tickprefix="$")
    fig.update_layout(hovermode="y unified")
    return _apply_clean_layout(fig, f"Top {top_n} Products by Net Revenue (Colored by Gross Margin %)", height=470)


def build_state_choropleth(state_df: pd.DataFrame) -> go.Figure:
    """US State choropleth map of completed net revenue."""
    fig = px.choropleth(
        state_df,
        locations="state",
        locationmode="USA-states",
        color="completed_net_revenue",
        scope="usa",
        color_continuous_scale="Blues",
        hover_name="state",
        hover_data={
            "completed_net_revenue": ":$,.2f",
            "completed_gross_profit": ":$,.2f",
            "completed_orders": ":,",
            "active_customers": ":,",
            "completed_aov": ":$,.2f",
        },
        labels={"completed_net_revenue": "Net Revenue ($)"},
    )
    fig.update_layout(
        title=dict(text="Completed Net Revenue by State (USA)", x=0.01, font=dict(size=17)),
        margin=dict(l=10, r=10, t=55, b=10),
        height=450,
    )
    return fig


def build_discount_impact_chart(disc_df: pd.DataFrame) -> go.Figure:
    """Bar chart of net revenue and gross margin % across discount codes."""
    df = disc_df.sort_values("completed_net_revenue", ascending=False)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=df["discount_code"],
            y=df["completed_net_revenue"],
            name="Completed Net Revenue ($)",
            marker_color=PALETTE["primary"],
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["discount_code"],
            y=df["gross_margin_pct"],
            name="Gross Margin (%)",
            mode="lines+markers",
            line=dict(color=PALETTE["accent"], width=3),
            marker=dict(size=9),
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Net Revenue (USD)", tickprefix="$", secondary_y=False)
    fig.update_yaxes(title_text="Gross Margin (%)", ticksuffix="%", range=[0, 65], secondary_y=True)
    fig.update_xaxes(title_text="Discount Code")
    return _apply_clean_layout(fig, "Discount Code Revenue & Gross Margin % Impact", height=420)


def build_payment_method_chart(pay_df: pd.DataFrame) -> go.Figure:
    """Donut chart of completed net revenue by payment method."""
    fig = px.pie(
        pay_df,
        names="payment_method",
        values="completed_net_revenue",
        hole=0.48,
        color_discrete_sequence=[PALETTE["primary"], PALETTE["secondary"], PALETTE["profit"], PALETTE["accent"]],
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(
        title=dict(text="Completed Net Revenue Share by Payment Method", x=0.01, font=dict(size=17)),
        template="plotly_white",
        height=420,
        margin=dict(l=20, r=20, t=60, b=20),
    )
    return fig
