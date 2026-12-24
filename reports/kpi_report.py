
"""CivicPulse Phase 1 - Centralized KPI Report Generator.

All five KPI values are calculated exclusively through metrics.measures.
PII columns are never loaded into the report.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd


# --------------------------------------------------
# PROJECT PATH
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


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

DEFAULT_DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "civicpulse_actual.duckdb"
)

DEFAULT_REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "kpi_report.md"
)

SAFE_COLUMNS = [
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "RESOLVED_DT",
    "COMP_TYPE",
    "STATUS",
]


# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------

def load_complaints(db_path: Path) -> pd.DataFrame:
    """Load complaint data without exposing PII fields."""

    if not db_path.is_file():
        raise FileNotFoundError(
            f"Database not found: {db_path}"
        )

    query = f"""
        SELECT {", ".join(SAFE_COLUMNS)}
        FROM raw_complaints
    """

    with duckdb.connect(
        str(db_path),
        read_only=True,
    ) as connection:
        dataframe = connection.execute(query).fetchdf()

    return dataframe


# --------------------------------------------------
# SLA TARGET LOADING
# --------------------------------------------------

def load_sla_targets(
    targets_path: Path | None,
) -> dict[str, float]:
    """Load client-approved category SLA targets from JSON."""

    if targets_path is None:
        return {}

    if not targets_path.is_file():
        raise FileNotFoundError(
            f"SLA targets file not found: {targets_path}"
        )

    with targets_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        targets = json.load(file)

    if not isinstance(targets, dict):
        raise ValueError(
            "SLA targets JSON must contain a category-to-hours mapping."
        )

    return targets


# --------------------------------------------------
# KPI CALCULATION
# --------------------------------------------------

def calculate_kpis(
    dataframe: pd.DataFrame,
    end_date_col: str,
    sla_targets: dict[str, float],
) -> dict[str, float | int]:
    """Calculate all five KPIs using the centralized module."""

    return {
        "complaint_volume": complaint_volume(dataframe),
        "open_backlog": open_backlog(dataframe),
        "median_resolution_hours": median_resolution_hours(
            dataframe,
            end_date_col,
        ),
        "p90_resolution_hours": p90_resolution_hours(
            dataframe,
            end_date_col,
        ),
        "sla_compliance_rate": (
            sla_compliance_rate(
                dataframe,
                sla_targets,
                end_date_col,
            )
            if sla_targets
            else float("nan")
        ),
    }


# --------------------------------------------------
# REPORT FORMATTING
# --------------------------------------------------

def format_number(value: float | int) -> str:
    """Format a KPI value for the Markdown report."""

    if isinstance(value, float) and math.isnan(value):
        return "N/A"

    return (
        f"{value:,.2f}"
        if isinstance(value, float)
        else f"{value:,}"
    )


def format_sla(value: float) -> str:
    """Format SLA percentage without displaying N/A%."""

    if math.isnan(value):
        return "N/A"

    return f"{value:.2f}%"


def build_report(
    kpis: dict[str, float | int],
    dataframe: pd.DataFrame,
    end_date_col: str,
    sla_targets: dict[str, float],
) -> str:
    """Build a Markdown report from centralized KPI results."""

    report_date = date.today().isoformat()

    sla_status = (
        "Configured category-specific targets"
        if sla_targets
        else "Not calculated: no approved SLA targets supplied"
    )

    lines = [
        "# CivicPulse Phase 1",
        "## Customer Complaints KPI Report",
        "",
        f"**Report generated:** {report_date}",
        f"**Total source rows loaded:** {len(dataframe):,}",
        f"**Resolution timestamp:** {end_date_col}",
        "",
        "## Key Performance Indicators",
        "",
        "| KPI | Result |",
        "|---|---:|",
        (
            f"| Complaint Volume | "
            f"{format_number(kpis['complaint_volume'])} |"
        ),
        (
            f"| Open Backlog | "
            f"{format_number(kpis['open_backlog'])} |"
        ),
        (
            f"| Median Resolution Time | "
            f"{format_number(kpis['median_resolution_hours'])} hours |"
        ),
        (
            f"| P90 Resolution Time | "
            f"{format_number(kpis['p90_resolution_hours'])} hours |"
        ),
        (
            f"| SLA Compliance Rate | "
            f"{format_sla(kpis['sla_compliance_rate'])} |"
        ),
        "",
        "## SLA Configuration",
        "",
        f"- Status: {sla_status}",
        f"- Resolution timestamp: {end_date_col}",
    ]

    if sla_targets:
        lines.extend([
            "",
            "| Complaint Category | Allowed Hours |",
            "|---|---:|",
        ])

        for category, hours in sorted(sla_targets.items()):
            lines.append(
                f"| {category} | {hours} |"
            )

    lines.extend([
        "",
        "## Interpretation and Limitations",
        "",
        "- Complaint Volume counts distinct non-TEST complaint references.",
        "- Open Backlog counts distinct currently OPEN or IN PROGRESS "
        "complaint references.",
        "- Open Backlog is not a historical end-of-day backlog measure.",
        "- Median and P90 resolution times use the selected resolution "
        "timestamp.",
        "- Invalid, missing and negative resolution durations are excluded.",
        "- SLA compliance excludes categories without configured targets.",
        "- The official resolution timestamp and SLA rules require "
        "client confirmation.",
        "- Source-level duplicate complaint references are preserved; "
        "complaint volume counts distinct references.",
        "- CONSUMER and MOBILE personal information is excluded.",
        "",
        "---",
        "*Generated by CivicPulse Phase 1 centralized KPI module.*",
        "",
    ])

    return "\n".join(lines)


# --------------------------------------------------
# REPORT GENERATION
# --------------------------------------------------

def generate_report(
    db_path: Path,
    output_path: Path,
    end_date_col: str,
    targets_path: Path | None = None,
) -> Path:
    """Load data, calculate KPIs and save the Markdown report."""

    if end_date_col not in {"CLOSE_DT", "RESOLVED_DT"}:
        raise ValueError(
            "end_date_col must be CLOSE_DT or RESOLVED_DT."
        )

    dataframe = load_complaints(db_path)

    if dataframe.empty:
        raise ValueError(
            "No complaint records found in the database."
        )

    sla_targets = load_sla_targets(targets_path)

    kpis = calculate_kpis(
        dataframe,
        end_date_col,
        sla_targets,
    )

    report_content = build_report(
        kpis,
        dataframe,
        end_date_col,
        sla_targets,
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        report_content,
        encoding="utf-8",
    )

    return output_path


# --------------------------------------------------
# COMMAND LINE INTERFACE
# --------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the CivicPulse Phase 1 KPI report."
    )

    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the DuckDB database.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REPORT_PATH,
        help="Path where the Markdown report will be saved.",
    )

    parser.add_argument(
        "--end-date-col",
        choices=["CLOSE_DT", "RESOLVED_DT"],
        default="CLOSE_DT",
        help="Resolution timestamp used for resolution KPIs.",
    )

    parser.add_argument(
        "--sla-targets",
        type=Path,
        default=None,
        help="Optional JSON file containing approved category SLA targets.",
    )

    args = parser.parse_args()

    output_path = generate_report(
        db_path=args.db,
        output_path=args.output,
        end_date_col=args.end_date_col,
        targets_path=args.sla_targets,
    )

    print("KPI report generated successfully.")
    print(f"Report location: {output_path}")


if __name__ == "__main__":
    main()
