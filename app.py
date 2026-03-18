"""
app.py — Norwegian Oil & Gas Plotly Dash Dashboard.
Tabs: Drilling Timeline | Company Analysis
"""
import dash
import dash_bootstrap_components as dbc
from dash import dcc, html, Input, Output, callback
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import data

# ---------------------------------------------------------------------------
# Pre-warm all datasets
# ---------------------------------------------------------------------------
print("Loading data from SODIR…")
data.load_all()

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
HC_COLORS = {
    "OIL": "#1f77b4",         # blue
    "GAS": "#ff7f0e",         # amber
    "OIL/GAS": "#9467bd",     # purple
    "GAS/CONDENSATE": "#e377c2",  # pink
    "SHOWS": "#2ca02c",       # green
    "UNKNOWN": "#7f7f7f",     # grey
}

AREAS = ["All", "North Sea", "Norwegian Sea", "Barents Sea"]
HC_OPTS = ["All", "OIL", "GAS", "OIL/GAS", "GAS/CONDENSATE", "SHOWS"]

# ---------------------------------------------------------------------------
# Shared filter helper
# ---------------------------------------------------------------------------

def apply_filters(df: pd.DataFrame, area: str, hc: str, year_range: list) -> pd.DataFrame:
    if area and area != "All":
        df = df[df["wlbMainArea"].str.title() == area]
    if hc and hc != "All":
        df = df[df["hcCategory"] == hc]
    if year_range:
        df = df[df["wlbEntryYear"].between(year_range[0], year_range[1])]
    return df


# ---------------------------------------------------------------------------
# App layout
# ---------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.FLATLY],
    title="Norwegian Offshore Drilling",
)

# Global filter bar
filter_bar = dbc.Card(
    dbc.CardBody(
        dbc.Row(
            [
                dbc.Col(
                    [
                        html.Label("Area", className="fw-semibold"),
                        dcc.Dropdown(
                            id="filter-area",
                            options=[{"label": a, "value": a} for a in AREAS],
                            value="All",
                            clearable=False,
                        ),
                    ],
                    md=3,
                ),
                dbc.Col(
                    [
                        html.Label("HC Type", className="fw-semibold"),
                        dcc.Dropdown(
                            id="filter-hc",
                            options=[{"label": h, "value": h} for h in HC_OPTS],
                            value="All",
                            clearable=False,
                        ),
                    ],
                    md=3,
                ),
                dbc.Col(
                    [
                        html.Label("Year range", className="fw-semibold"),
                        dcc.RangeSlider(
                            id="filter-years",
                            min=1965,
                            max=2025,
                            step=1,
                            value=[1965, 2025],
                            marks={y: str(y) for y in range(1965, 2026, 10)},
                            tooltip={"placement": "bottom", "always_visible": True},
                        ),
                    ],
                    md=6,
                ),
            ],
            align="center",
        )
    ),
    className="mb-3 shadow-sm",
)

# Tab 1 — Drilling Timeline
tab_timeline = dbc.Tab(
    label="Drilling Timeline",
    tab_id="tab-timeline",
    children=[
        dbc.Row(
            [
                dbc.Col(dcc.Graph(id="chart-wells-per-year"), md=12),
            ],
            className="mb-3",
        ),
        dbc.Row(
            [
                dbc.Col(dcc.Graph(id="chart-cumulative"), md=6),
                dbc.Col(dcc.Graph(id="chart-discoveries"), md=6),
            ],
        ),
    ],
)

# Tab 2 — Company Analysis
tab_company = dbc.Tab(
    label="Company Analysis",
    tab_id="tab-company",
    children=[
        dbc.Row(
            dbc.Col(
                [
                    html.Label("Top N operators", className="fw-semibold me-2"),
                    dcc.Slider(
                        id="slider-top-n",
                        min=5,
                        max=30,
                        step=5,
                        value=15,
                        marks={n: str(n) for n in range(5, 31, 5)},
                        tooltip={"placement": "bottom", "always_visible": True},
                    ),
                ],
                md=6,
            ),
            className="mb-3",
        ),
        dbc.Row(
            [
                dbc.Col(dcc.Graph(id="chart-top-operators"), md=5),
                dbc.Col(dcc.Graph(id="chart-field-portfolio"), md=7),
            ],
            className="mb-3",
        ),
        dbc.Row(
            dbc.Col(dcc.Graph(id="chart-heatmap"), md=12),
        ),
    ],
)

app.layout = dbc.Container(
    [
        html.H2("Norwegian Offshore Drilling Dashboard", className="my-3 fw-bold"),
        html.P(
            "Data source: SODIR (sodir.no) — live CSV downloads",
            className="text-muted mb-3",
        ),
        filter_bar,
        dbc.Tabs(
            [tab_timeline, tab_company],
            id="main-tabs",
            active_tab="tab-timeline",
        ),
    ],
    fluid=True,
)


# ---------------------------------------------------------------------------
# Callbacks — Tab 1: Drilling Timeline
# ---------------------------------------------------------------------------

@callback(
    Output("chart-wells-per-year", "figure"),
    Input("filter-area", "value"),
    Input("filter-hc", "value"),
    Input("filter-years", "value"),
)
def update_wells_per_year(area, hc, year_range):
    df = apply_filters(data.get_wellbores(), area, hc, year_range)
    df = df.dropna(subset=["wlbEntryYear"])

    grouped = (
        df.groupby(["wlbEntryYear", "wlbWellType_src", "hcCategory"])
        .size()
        .reset_index(name="count")
    )

    fig = go.Figure()
    for wt, wt_df in grouped.groupby("wlbWellType_src"):
        for hc_cat, hc_df in wt_df.groupby("hcCategory"):
            name = f"{wt} — {hc_cat}"
            color = HC_COLORS.get(hc_cat, "#7f7f7f")
            opacity = 1.0 if wt == "Exploration" else 0.55
            fig.add_trace(
                go.Bar(
                    x=hc_df["wlbEntryYear"].astype(int),
                    y=hc_df["count"],
                    name=name,
                    marker_color=color,
                    opacity=opacity,
                    legendgroup=hc_cat,
                )
            )

    fig.update_layout(
        barmode="stack",
        title="Wells Drilled per Year",
        xaxis_title="Year",
        yaxis_title="Wells",
        legend_title="Type — HC Category",
        template="plotly_white",
        height=420,
    )
    return fig


@callback(
    Output("chart-cumulative", "figure"),
    Input("filter-area", "value"),
    Input("filter-hc", "value"),
    Input("filter-years", "value"),
)
def update_cumulative(area, hc, year_range):
    df = apply_filters(data.get_wellbores(), area, hc, year_range)
    df = df.dropna(subset=["wlbEntryYear"])

    grouped = (
        df.groupby(["wlbEntryYear", "wlbWellType_src"])
        .size()
        .reset_index(name="count")
        .sort_values("wlbEntryYear")
    )

    fig = go.Figure()
    colors = {"Exploration": "#1f77b4", "Development": "#ff7f0e"}
    for wt, wt_df in grouped.groupby("wlbWellType_src"):
        wt_df = wt_df.sort_values("wlbEntryYear")
        fig.add_trace(
            go.Scatter(
                x=wt_df["wlbEntryYear"].astype(int),
                y=wt_df["count"].cumsum(),
                mode="lines",
                name=wt,
                line=dict(color=colors.get(wt, "#888"), width=2),
            )
        )

    fig.update_layout(
        title="Cumulative Wells Drilled",
        xaxis_title="Year",
        yaxis_title="Cumulative Wells",
        template="plotly_white",
        height=380,
    )
    return fig


@callback(
    Output("chart-discoveries", "figure"),
    Input("filter-area", "value"),
    Input("filter-hc", "value"),
    Input("filter-years", "value"),
)
def update_discoveries(area, hc, year_range):
    df = data.get_discoveries()
    df = df.dropna(subset=["dscDiscoveryYear"])

    # Apply year filter
    if year_range:
        df = df[df["dscDiscoveryYear"].between(year_range[0], year_range[1])]

    # Area filter via nmaName if applicable (best effort)
    if area and area != "All" and "wlbMainArea" in df.columns:
        df = df[df["wlbMainArea"].str.title() == area]

    hc_col = "dscHcType" if "dscHcType" in df.columns else None

    if hc_col:
        grouped = (
            df.groupby(["dscDiscoveryYear", hc_col])
            .size()
            .reset_index(name="count")
        )
        fig = go.Figure()
        for hc_val, sub in grouped.groupby(hc_col):
            color = HC_COLORS.get(str(hc_val).upper(), "#7f7f7f")
            fig.add_trace(
                go.Bar(
                    x=sub["dscDiscoveryYear"].astype(int),
                    y=sub["count"],
                    name=str(hc_val),
                    marker_color=color,
                )
            )
        fig.update_layout(barmode="stack")
    else:
        grouped = df.groupby("dscDiscoveryYear").size().reset_index(name="count")
        fig = px.bar(grouped, x="dscDiscoveryYear", y="count")

    fig.update_layout(
        title="Discoveries per Year",
        xaxis_title="Year",
        yaxis_title="Discoveries",
        template="plotly_white",
        height=380,
    )
    return fig


# ---------------------------------------------------------------------------
# Callbacks — Tab 2: Company Analysis
# ---------------------------------------------------------------------------

@callback(
    Output("chart-top-operators", "figure"),
    Input("filter-area", "value"),
    Input("filter-hc", "value"),
    Input("filter-years", "value"),
    Input("slider-top-n", "value"),
)
def update_top_operators(area, hc, year_range, top_n):
    df = apply_filters(data.get_wellbores(), area, hc, year_range)

    counts = (
        df.groupby("wlbDrillingOperator")
        .size()
        .reset_index(name="count")
        .nlargest(top_n, "count")
        .sort_values("count")
    )

    fig = go.Figure(
        go.Bar(
            x=counts["count"],
            y=counts["wlbDrillingOperator"],
            orientation="h",
            marker_color="#1f77b4",
        )
    )
    fig.update_layout(
        title=f"Top {top_n} Drilling Operators",
        xaxis_title="Wells",
        yaxis_title="",
        template="plotly_white",
        height=max(350, top_n * 22),
    )
    return fig


@callback(
    Output("chart-heatmap", "figure"),
    Input("filter-area", "value"),
    Input("filter-hc", "value"),
    Input("filter-years", "value"),
    Input("slider-top-n", "value"),
)
def update_heatmap(area, hc, year_range, top_n):
    df = apply_filters(data.get_wellbores(), area, hc, year_range)
    df = df.dropna(subset=["wlbEntryYear"])

    top_ops = (
        df.groupby("wlbDrillingOperator")
        .size()
        .nlargest(top_n)
        .index.tolist()
    )
    df = df[df["wlbDrillingOperator"].isin(top_ops)]

    pivot = (
        df.groupby(["wlbDrillingOperator", "wlbEntryYear"])
        .size()
        .unstack(fill_value=0)
    )

    fig = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=pivot.columns.astype(int).tolist(),
            y=pivot.index.tolist(),
            colorscale="Blues",
            colorbar=dict(title="Wells"),
        )
    )
    fig.update_layout(
        title=f"Operator × Year Heatmap (Top {top_n})",
        xaxis_title="Year",
        yaxis_title="Operator",
        template="plotly_white",
        height=max(400, top_n * 28),
    )
    return fig


@callback(
    Output("chart-field-portfolio", "figure"),
    Input("slider-top-n", "value"),
)
def update_field_portfolio(top_n):
    df = data.get_fields()

    status_col = "fldCurrentActivityStatus"
    operator_col = "cmpLongName" if "cmpLongName" in df.columns else None

    # Find operator column
    if operator_col is None:
        for col in ("fldOperatorName", "fldMainOperator", "cmpLongName"):
            if col in df.columns:
                operator_col = col
                break

    if operator_col is None or status_col not in df.columns:
        fig = go.Figure()
        fig.update_layout(title="Field portfolio data unavailable")
        return fig

    producing = df[df[status_col].str.contains("Producing", case=False, na=False)]
    counts = (
        producing.groupby(operator_col)
        .size()
        .reset_index(name="count")
        .nlargest(top_n, "count")
    )

    fig = go.Figure(
        go.Pie(
            labels=counts[operator_col],
            values=counts["count"],
            hole=0.4,
        )
    )
    fig.update_layout(
        title=f"Active Field Portfolio (Producing, Top {top_n})",
        template="plotly_white",
        height=420,
    )
    return fig


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)
