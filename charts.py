import pandas as pd
import plotly.graph_objects as go

PRIMARY   = "#667eea"
SECONDARY = "#764ba2"
GREEN     = "#28a745"
RED       = "#dc3545"


def price_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Line chart of median sale price — sorted by period."""
    data = (
        df.dropna(subset=["MEDIAN_SALE_PRICE", "PERIOD_BEGIN"])
        .sort_values("PERIOD_BEGIN")
        .tail(60)
    )
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=data["PERIOD_BEGIN"],
        y=data["MEDIAN_SALE_PRICE"],
        mode="lines+markers",
        name="Median Sale Price",
        line=dict(color=PRIMARY, width=3),
        marker=dict(size=6),
        text=data["CITY"].astype(str) + ", " + data["STATE_CODE"].astype(str),
        hovertemplate="<b>%{text}</b><br>Price: $%{y:,.0f}<br>Date: %{x}<extra></extra>",
    ))
    fig.update_layout(
        title="Median Sale Price Trend",
        xaxis_title="Date",
        yaxis_title="Price ($)",
        hovermode="x unified",
        template="plotly_white",
        height=450,
    )
    return fig


def state_bar_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar: top-10 states by average median sale price."""
    state_avg = (
        df.dropna(subset=["MEDIAN_SALE_PRICE"])
        .groupby("STATE_CODE", observed=True)["MEDIAN_SALE_PRICE"]  
        .mean()
        .sort_values(ascending=False)
        .head(10)
    )
    fig = go.Figure(go.Bar(
        x=state_avg.values,
        y=state_avg.index,
        orientation="h",
        marker=dict(color=SECONDARY),
    ))
    fig.update_layout(
        title="Top 10 States by Avg Median Sale Price",
        xaxis_title="Average Price ($)",
        yaxis_title="State",
        template="plotly_white",
        height=400,
    )
    return fig


def property_type_pie(df: pd.DataFrame) -> go.Figure:
    """Donut chart of property type distribution."""
    counts = df["PROPERTY_TYPE"].astype(str).value_counts()
    fig = go.Figure(go.Pie(
        labels=counts.index,
        values=counts.values,
        hole=0.4,
    ))
    fig.update_layout(title="Properties by Type", height=400)
    return fig


def yoy_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of year-over-year price change distribution."""
    data = df.dropna(subset=["MEDIAN_SALE_PRICE_YOY"])
    fig = go.Figure(go.Histogram(
        x=data["MEDIAN_SALE_PRICE_YOY"] * 100,
        nbinsx=40,
        marker=dict(color=PRIMARY),
    ))
    fig.update_layout(
        title="YoY Price Change Distribution",
        xaxis_title="YoY Change (%)",
        yaxis_title="Count",
        template="plotly_white",
        height=400,
    )
    return fig


def price_vs_inventory_scatter(df: pd.DataFrame) -> go.Figure:
    """Scatter: inventory on X, median sale price on Y, coloured by YoY."""
    data = df.dropna(subset=["INVENTORY", "MEDIAN_SALE_PRICE"])
    yoy_color = data["MEDIAN_SALE_PRICE_YOY"] if "MEDIAN_SALE_PRICE_YOY" in data.columns else None
    fig = go.Figure(go.Scatter(
        x=data["INVENTORY"],
        y=data["MEDIAN_SALE_PRICE"],
        mode="markers",
        marker=dict(
            size=7,
            color=yoy_color,
            colorscale="RdYlGn",
            showscale=True,
            colorbar=dict(title="YoY Δ"),
        ),
        text=data["CITY"].astype(str) + ", " + data["STATE_CODE"].astype(str),
        hovertemplate=(
            "<b>%{text}</b><br>"
            "Inventory: %{x:,}<br>"
            "Price: $%{y:,.0f}<extra></extra>"
        ),
    ))
    fig.update_layout(
        title="Price vs Inventory",
        xaxis_title="Inventory",
        yaxis_title="Median Sale Price ($)",
        template="plotly_white",
        height=420,
    )
    return fig


def top_performers_bar(df: pd.DataFrame, n: int = 10) -> go.Figure:
    """Horizontal bar of top-N markets by YoY price growth."""
    data = (
        df.dropna(subset=["MEDIAN_SALE_PRICE_YOY"])
        .nlargest(n, "MEDIAN_SALE_PRICE_YOY")
    )
    labels = data["CITY"].astype(str) + ", " + data["STATE_CODE"].astype(str)
    fig = go.Figure(go.Bar(
        x=data["MEDIAN_SALE_PRICE_YOY"] * 100,
        y=labels,
        orientation="h",
        marker=dict(color=GREEN),
    ))
    fig.update_layout(
        title=f"Top {n} Performing Markets (YoY Growth %)",
        xaxis_title="YoY Growth (%)",
        yaxis_title="Location",
        template="plotly_white",
        height=500,
    )
    return fig


def dom_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Line chart of average days-on-market grouped by period."""
    if "MEDIAN_DOM" not in df.columns or "PERIOD_BEGIN" not in df.columns:
        return go.Figure()

    data = (
        df.dropna(subset=["MEDIAN_DOM", "PERIOD_BEGIN"])
        .groupby("PERIOD_BEGIN", observed=True)["MEDIAN_DOM"]      
        .mean()
        .reset_index()
        .sort_values("PERIOD_BEGIN")
    )
    fig = go.Figure(go.Scatter(
        x=data["PERIOD_BEGIN"],
        y=data["MEDIAN_DOM"],
        mode="lines+markers",
        line=dict(color=RED, width=2),
        name="Avg Days on Market",
    ))
    fig.update_layout(
        title="Average Days on Market Over Time",
        xaxis_title="Date",
        yaxis_title="Days",
        template="plotly_white",
        height=380,
    )
    return fig