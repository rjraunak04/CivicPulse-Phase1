
"""CivicPulse Phase 1 - KPI Dashboard.

All KPI calculations are imported from metrics.measures.
PII columns are deliberately excluded from dashboard queries.
"""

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

if __name__ == "__main__":
    main()
