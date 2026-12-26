
"""CivicPulse Phase 1 - KPI Dashboard.

All KPI calculations are imported from metrics.measures.
PII columns are deliberately excluded from dashboard queries.
"""
"""Interactive Streamlit + Plotly dashboard for CivicPulse Phase 1."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st


# --------------------------------------------------
# PROJECT PATH CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "civicpulse_actual.duckdb"
)


# --------------------------------------------------
# CENTRALIZED KPI IMPORTS
# --------------------------------------------------

from metrics.measures import (
    complaint_volume,
    median_resolution_hours,
    open_backlog,
    p90_resolution_hours,
    sla_compliance_rate,
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

SAFE_COLUMNS = [
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "RESOLVED_DT",
    "COMP_TYPE",
    "ZONE",
    "STATUS",
]


st.set_page_config(
    page_title="CivicPulse | KPI Dashboard",
    page_icon="📊",
    layout="wide",
)


# --------------------------------------------------
# DATABASE LOADING
# --------------------------------------------------

@st.cache_data(show_spinner="Loading complaint data...")
def load_complaints(db_path: str) -> pd.DataFrame:
    """Load only non-PII complaint columns from DuckDB."""

    path = Path(db_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Database not found: {path}"
        )

    query = f"""
        SELECT {", ".join(SAFE_COLUMNS)}
        FROM raw_complaints
    """

    with duckdb.connect(
        str(path),
        read_only=True,
    ) as connection:
        dataframe = connection.execute(query).fetchdf()

    return dataframe


# --------------------------------------------------
# FORMATTING
# --------------------------------------------------

def format_hours(value: float) -> str:
    """Format resolution hours safely."""

    if math.isnan(value):
        return "N/A"

    return f"{value:,.2f} hrs"


# --------------------------------------------------
# MAIN DASHBOARD
# --------------------------------------------------

def main() -> None:

    st.title("CivicPulse Phase 1")
    st.subheader("Customer Complaints — KPI Dashboard")

    st.caption(
        "Operational complaint measures based on the selected "
        "registration-date period. SLA results require configured targets."
    )

    # ----------------------------------------------
    # SIDEBAR DATABASE SETTINGS
    # ----------------------------------------------

    with st.sidebar:
        st.header("Dashboard Settings")

        db_path = st.text_input(
            "DuckDB Database Path",
            value=str(DEFAULT_DB_PATH),
        )

    # ----------------------------------------------
    # LOAD DATABASE
    # ----------------------------------------------

    try:
        dataframe = load_complaints(db_path)

    except Exception as exc:
        st.error(f"Unable to load complaint data: {exc}")
        st.stop()

    if dataframe.empty:
        st.warning("No complaint records found.")
        st.stop()

    # ----------------------------------------------
    # DATE PREPARATION
    # ----------------------------------------------

    dataframe["_REG_DATE"] = pd.to_datetime(
        dataframe["REG_DT"],
        format="mixed",
        errors="coerce",
        dayfirst=True,
    )

    valid_dates = dataframe["_REG_DATE"].dropna()

    if valid_dates.empty:
        st.error("No valid registration dates found.")
        st.stop()

    min_date = valid_dates.min().date()
    max_date = valid_dates.max().date()

    # ----------------------------------------------
    # FILTERS
    # ----------------------------------------------

    with st.sidebar:

        st.header("Filters")

        selected_period = st.date_input(
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.data import (
    DEFAULT_DB_PATH,
    build_ranked_area_table,
    build_trend_series,
    compute_kpis,
    filter_complaints,
    get_configured_data_url,
    load_from_duckdb,
    load_from_uploaded_files,
    load_from_url,
    normalize_complaints,
)


_GRANULARITY_MAP = {
    "Daily": "D",
    "Weekly": "W",
    "Monthly": "ME",
}


@st.cache_data(show_spinner="Loading DuckDB complaint records...")
def _cached_duckdb_load(db_path_str: str, mtime: float) -> pd.DataFrame:
    """Load and normalize DuckDB data, invalidating cache when file mtime changes."""
    del mtime  # Unused directly; passed so Streamlit busts cache when DB updates
    return normalize_complaints(load_from_duckdb(db_path_str))


@st.cache_data(show_spinner="Loading uploaded complaint records...")
def _cached_multi_bytes_load(
    file_items: tuple[tuple[bytes, str], ...],
) -> pd.DataFrame:
    """Load, combine, and normalize one or more uploaded dataset files."""
    return normalize_complaints(load_from_uploaded_files(file_items))


@st.cache_data(show_spinner="Fetching remote complaint dataset...")
def _cached_url_load(url: str) -> pd.DataFrame:
    """Fetch and normalize a remote dataset configured via DATA_URL."""
    return normalize_complaints(load_from_url(url))


def _format_hours(value: float) -> str:
    """Format resolution duration in hours, showing N/A for missing values."""
    return f"{value:.1f} hrs" if not math.isnan(value) else "N/A"


def _format_pct(value: float) -> str:
    """Format SLA compliance percentage, showing N/A when no eligible rows exist."""
    return f"{value:.1f}%" if not math.isnan(value) else "N/A"


def _resolve_dataset() -> tuple[pd.DataFrame | None, str]:
    """Resolve complaint data from upload, local DuckDB, or remote DATA_URL."""
    st.sidebar.header("Data Source")  # Sidebar section for selecting input data
    uploaded_files = st.sidebar.file_uploader(  # Accept one or multiple dataset files
        "Upload dataset(s) (.duckdb, .parquet, .csv)",
        type=["duckdb", "parquet", "csv"],
        accept_multiple_files=True,
    )

    if uploaded_files:  # Priority 1: one or more user-uploaded files in browser
        payloads = tuple((f.getvalue(), f.name) for f in uploaded_files)
        df = _cached_multi_bytes_load(payloads)
        if len(uploaded_files) == 1:
            label = f"Uploaded file: `{uploaded_files[0].name}`"
        else:
            preview = ", ".join(f.name for f in uploaded_files[:3])
            suffix = ", ..." if len(uploaded_files) > 3 else ""
            label = f"Uploaded {len(uploaded_files)} files ({preview}{suffix})"
        return df, label

    if DEFAULT_DB_PATH.is_file():  # Priority 2: local DuckDB database on disk
        mtime = DEFAULT_DB_PATH.stat().st_mtime  # Track modification time for cache
        df = _cached_duckdb_load(str(DEFAULT_DB_PATH), mtime)
        return df, f"Local DuckDB: `{DEFAULT_DB_PATH.as_posix()}`"

    remote_url = get_configured_data_url()  # Priority 3: Streamlit Secrets / env URL
    if remote_url:
        df = _cached_url_load(remote_url)
        return df, "Configured `DATA_URL`"

    return None, "No dataset configured"


def _render_filters(df: pd.DataFrame) -> tuple[date | None, date | None, list[str], list[str], str, bool]:
    """Render sidebar filters and return selected filter values."""
    st.sidebar.header("Filters")

    valid_dates = df["reg_date"].dropna()
    if not valid_dates.empty:
        min_date = valid_dates.min()
        max_date = valid_dates.max()
        selected_dates = st.sidebar.date_input(
            "Registration Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )

        categories = sorted(
            dataframe["COMP_TYPE"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        selected_categories = st.multiselect(
            "Complaint Categories",
            options=categories,
            default=categories,
        )

        zones = sorted(
            dataframe["ZONE"]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        )

        selected_zones = st.multiselect(
            "Zones",
            options=zones,
            default=zones,
        )

        st.header("Resolution Settings")

        end_date_col = st.selectbox(
            "Resolution Timestamp",
            options=["CLOSE_DT", "RESOLVED_DT"],
            index=0,
            help=(
                "The official client-approved resolution timestamp "
                "has not yet been confirmed."
            ),
        )

    # ----------------------------------------------
    # APPLY FILTERS
    # ----------------------------------------------

    if (
        isinstance(selected_period, tuple)
        and len(selected_period) == 2
    ):
        start_date, end_date = selected_period
    else:
        start_date, end_date = min_date, max_date

    filtered = dataframe[
        dataframe["_REG_DATE"].dt.date.between(
            start_date,
            end_date,
        )
    ].copy()

    filtered = filtered[
        filtered["COMP_TYPE"]
        .astype(str)
        .isin(selected_categories)
    ]

    filtered = filtered[
        filtered["ZONE"]
        .astype(str)
        .isin(selected_zones)
    ]

    st.caption(
        f"Registration period: {start_date} to {end_date} | "
        f"Filtered rows: {len(filtered):,}"
    )

    if filtered.empty:
        st.warning("No records match the selected filters.")
        st.stop()

    # ----------------------------------------------
    # SLA CONFIGURATION
    # ----------------------------------------------

    st.sidebar.header("SLA Configuration")

    st.sidebar.caption(
        "Enter only client-approved category targets. "
        "Unconfigured categories are excluded from SLA calculation."
    )

    sla_categories = sorted(
        filtered["COMP_TYPE"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    selected_sla_categories = st.sidebar.multiselect(
        "Categories with approved SLA targets",
        options=sla_categories,
        default=[],
    )

    sla_targets: dict[str, float] = {}

    for category in selected_sla_categories:

        target = st.sidebar.number_input(
            f"{category} — Allowed Hours",
            min_value=0.1,
            value=24.0,
            step=1.0,
            key=f"sla_target_{category}",
        )

        sla_targets[category] = float(target)

    # ----------------------------------------------
    # CENTRALIZED KPI CALCULATIONS
    # ----------------------------------------------

    volume = complaint_volume(filtered)

    backlog = open_backlog(filtered)

    median_hours = median_resolution_hours(
        filtered,
        end_date_col,
    )

    p90_hours = p90_resolution_hours(
        filtered,
        end_date_col,
    )

    if sla_targets:

        sla_rate = sla_compliance_rate(
            filtered,
            sla_targets,
            end_date_col,
        )

    else:
        sla_rate = float("nan")

    # ----------------------------------------------
    # KPI CARDS
    # ----------------------------------------------

    st.divider()

    st.subheader("Key Performance Indicators")

    col1, col2, col3, col4, col5 = st.columns(5)

    col1.metric(
        "Complaint Volume",
        f"{volume:,}",
    )

    col2.metric(
        "Open Backlog",
        f"{backlog:,}",
    )

    col3.metric(
        "Median Resolution",
        format_hours(median_hours),
    )

    col4.metric(
        "P90 Resolution",
        format_hours(p90_hours),
    )

    col5.metric(
        "SLA Compliance",
        (
            "N/A"
            if math.isnan(sla_rate)
            else f"{sla_rate:.2f}%"
        ),
    )

    # ----------------------------------------------
    # CATEGORY OVERVIEW
    # ----------------------------------------------

    st.divider()

    st.subheader("Complaint Category Overview")

    category_summary = (
        filtered.groupby(
            "COMP_TYPE",
            dropna=False,
        )
        .agg(
            Complaint_Rows=("COMP_NO", "size"),
            Unique_Complaints=("COMP_NO", "nunique"),
        )
        .reset_index()
        .sort_values(
            "Unique_Complaints",
            ascending=False,
        )
    )

    st.bar_chart(
        category_summary.set_index(
            "COMP_TYPE"
        )["Unique_Complaints"]
    )

    st.dataframe(
        category_summary,
        use_container_width=True,
        hide_index=True,
    )

    # ----------------------------------------------
    # STATUS OVERVIEW
    # ----------------------------------------------

    st.subheader("Complaint Status Overview")

    status_summary = (
        filtered["STATUS"]
        .fillna("UNKNOWN")
        .astype(str)
        .str.strip()
        .str.upper()
        .value_counts()
        .rename_axis("Status")
        .reset_index(name="Rows")
    )

    st.dataframe(
        status_summary,
        use_container_width=True,
        hide_index=True,
    )

    # ----------------------------------------------
    # BUSINESS DEFINITIONS
    # ----------------------------------------------

    st.info(
        "Interpretation: Open Backlog counts distinct currently "
        "open or in-progress complaint references within the selected "
        "registration-date, category and zone filters. It is not a "
        "historical end-of-day backlog measure. Resolution metrics use "
        f"{end_date_col}. Confirm the official endpoint and SLA rules "
        "with the client before treating these results as official."
    )

    # ----------------------------------------------
    # SAFE DATA PREVIEW
    # ----------------------------------------------

    with st.expander("View Filtered Complaint Data"):

        st.dataframe(
            filtered[SAFE_COLUMNS],
            use_container_width=True,
            hide_index=True,
        )


# --------------------------------------------------
# APPLICATION ENTRY POINT
# --------------------------------------------------
        if isinstance(selected_dates, (tuple, list)) and len(selected_dates) == 2:
            start_date, end_date = selected_dates[0], selected_dates[1]
        elif isinstance(selected_dates, (tuple, list)) and len(selected_dates) == 1:
            start_date = end_date = selected_dates[0]
        else:
            start_date = end_date = selected_dates
    else:
        start_date = end_date = None

    include_billing = st.sidebar.checkbox(  # Toggle optional billing records
        "Include Billing records",
        value=False,
    )

    available_df = df[df["category"] != "TEST"]  # Always exclude TEST rows
    if not include_billing:
        available_df = available_df[available_df["category"] != "BILLING"]

    all_categories = sorted(available_df["category"].dropna().unique().tolist())
    selected_categories = st.sidebar.multiselect(  # Category filter widget
        "Complaint Category",
        options=all_categories,
        default=all_categories,
    )

    all_zones = sorted(available_df["zone"].dropna().unique().tolist())
    selected_zones = st.sidebar.multiselect(  # Service area (zone) filter widget
        "Service Area (Zone)",
        options=all_zones,
        default=all_zones,
    )

    granularity_label = st.sidebar.radio(  # Time aggregation selector for trends
        "Trend Granularity",
        options=list(_GRANULARITY_MAP.keys()),
        index=0,
        horizontal=True,
    )
    return (
        start_date,
        end_date,
        selected_categories,
        selected_zones,
        _GRANULARITY_MAP[granularity_label],
        include_billing,
    )


def _render_kpis(kpis: dict[str, float | int]) -> None:
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Registered Complaints", f"{kpis['registered_complaints']:,}")
    col2.metric("Open Backlog", f"{kpis['open_backlog']:,}")
    col3.metric("Median Resolution", _format_hours(kpis["median_resolution_hours"]))
    col4.metric("90th Percentile Resolution", _format_hours(kpis["p90_resolution_hours"]))
    col5.metric(
        "SLA Compliance",
        _format_pct(kpis["sla_compliance_pct"]),
        delta=f"{kpis['sla_breaches']:,} missed",
        delta_color="inverse",
    )


def _render_ranked_section(ranked_df: pd.DataFrame) -> None:
    st.subheader("Ranked Service-Area Performance")
    if ranked_df.empty:
        st.info("No service-area records match the selected filters.")
        return

    table_col, chart_col = st.columns([3, 2])
    with table_col:
        st.dataframe(
            ranked_df,
            width="stretch",
            hide_index=True,
            column_config={
                "SLA Compliance (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Median Resolution (hrs)": st.column_config.NumberColumn(format="%.1f"),
                "P90 Resolution (hrs)": st.column_config.NumberColumn(format="%.1f"),
            },
        )

    with chart_col:
        plot_df = ranked_df.sort_values("SLA Missed", ascending=True)
        fig = px.bar(
            plot_df,
            x="SLA Missed",
            y="Service Area",
            orientation="h",
            color="SLA Compliance (%)",
            color_continuous_scale="RdYlGn",
            range_color=[0, 100],
            title="SLA Misses & Compliance by Service Area",
            hover_data=["Registered", "Open Backlog", "Median Resolution (hrs)"],
        )
        fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=420)
        st.plotly_chart(fig, width="stretch")


def _render_trends_section(trend_df: pd.DataFrame, freq: str) -> None:
    label = {"D": "Daily", "W": "Weekly", "ME": "Monthly"}.get(freq, "Daily")
    st.subheader(f"{label} Complaint & SLA Trends")
    if trend_df.empty:
        st.info("No dated complaint records match the selected filters.")
        return

    vol_fig = go.Figure()
    vol_fig.add_trace(
        go.Scatter(
            x=trend_df["period"],
            y=trend_df["registered"],
            mode="lines+markers",
            name="Registered",
        )
    )
    vol_fig.add_trace(
        go.Scatter(
            x=trend_df["period"],
            y=trend_df["completed"],
            mode="lines+markers",
            name="Completed",
        )
    )
    vol_fig.update_layout(
        title=f"{label} Registered vs. Completed Complaints",
        xaxis_title="Period",
        yaxis_title="Complaints",
        hovermode="x unified",
        margin=dict(l=10, r=10, t=40, b=10),
        height=360,
    )

    col_left, col_right = st.columns(2)
    with col_left:
        st.plotly_chart(vol_fig, width="stretch")

    with col_right:
        backlog_fig = go.Figure()
        backlog_fig.add_trace(
            go.Scatter(
                x=trend_df["period"],
                y=trend_df["open_backlog"],
                mode="lines",
                fill="tozeroy",
                name="Open Backlog",
                yaxis="y1",
            )
        )
        backlog_fig.add_trace(
            go.Scatter(
                x=trend_df["period"],
                y=trend_df["sla_compliance_pct"],
                mode="lines+markers",
                name="SLA Compliance (%)",
                yaxis="y2",
            )
        )
        backlog_fig.update_layout(
            title=f"{label} Open Backlog & SLA Compliance (%)",
            xaxis_title="Period",
            yaxis=dict(title="Open Backlog"),
            yaxis2=dict(
                title="SLA Compliance (%)",
                overlaying="y",
                side="right",
                range=[0, 105],
            ),
            hovermode="x unified",
            margin=dict(l=10, r=10, t=40, b=10),
            height=360,
        )
        st.plotly_chart(backlog_fig, width="stretch")


def main() -> None:
    st.set_page_config(
        page_title="CivicPulse Phase 1 — Service Analytics",
        page_icon="💧",
        layout="wide",
    )

    st.title("CivicPulse Phase 1 — Service Analytics Dashboard")
    st.caption(
        "Kshipra Jal Seva Limited (KJSL) | Service-area SLA compliance, "
        "resolution times, and complaint trends"
    )

    try:
        raw_df, source_label = _resolve_dataset()
    except Exception as exc:
        st.error(f"Could not load dataset: {exc}")
        return

    if raw_df is None or raw_df.empty:
        st.warning(
            "No local DuckDB or configured `DATA_URL` found. Upload a `.duckdb`, "
            "`.parquet`, or `.csv` complaint file in the sidebar (or set `DATA_URL` "
            "in Streamlit Secrets) to explore the dashboard."
        )
        return

    st.sidebar.caption(f"Source: {source_label}")

    (
        start_date,
        end_date,
        selected_categories,
        selected_zones,
        freq,
        include_billing,
    ) = _render_filters(raw_df)

    filtered_df = filter_complaints(
        raw_df,
        start_date=start_date,
        end_date=end_date,
        categories=selected_categories,
        zones=selected_zones,
        include_billing=include_billing,
    )

    kpis = compute_kpis(filtered_df)  # Compute KPI summary metrics for filtered view
    _render_kpis(kpis)  # Display KPI metric cards
    st.divider()

    ranked_df = build_ranked_area_table(filtered_df)  # Aggregate & rank service areas
    _render_ranked_section(ranked_df)  # Display ranked table and SLA bar chart
    st.divider()

    trend_df = build_trend_series(filtered_df, freq=freq)  # Compute time-series trends
    _render_trends_section(trend_df, freq=freq)  # Display volume & SLA/backlog charts


if __name__ == "__main__":
    main()
