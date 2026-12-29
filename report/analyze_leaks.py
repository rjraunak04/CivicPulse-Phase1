"""Reproduce the provisional leakage repair-time analysis for CivicPulse.

Run from the repository root:
    python report/analyze_leaks.py

Inputs:
    data/raw/KJSL_complaints_YYYY_MM.csv
    data/raw/KJSL_complaints_targets.csv

Outputs:
    report/zone_screening.csv
    report/monthly_screening.csv
    report/charts/*.png

PII columns are never selected or written.
"""

from __future__ import annotations

from pathlib import Path
import re

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
REPORT_DIR = ROOT / "report"
CHART_DIR = REPORT_DIR / "charts"

LEAK_ALIASES = {
    "LEAKAGE",
    "LEAKAGE.",
    "LEAK",
    "LEAKAGE - MAIN LINE",
}
EXPECTED_MONTHS = {
    f"{year}_{month:02d}"
    for year, month in [
        (2025, 11), (2025, 12),
        (2026, 1), (2026, 2), (2026, 3), (2026, 4),
        (2026, 5), (2026, 6), (2026, 7), (2026, 8),
        (2026, 9), (2026, 10),
    ]
}


def parse_dates(values: pd.Series) -> pd.Series:
    """Parse mixed-format dates using the source's day-first convention."""
    return pd.to_datetime(
        values,
        format="mixed",
        errors="coerce",
        dayfirst=True,
    )


def normalize_zone(value: object) -> str:
    """Normalize zone prefixes and numeric padding without merging subzones.

    Examples:
        ZONE 4, Zone 4, Z-04, ZONE-4 -> Zone 4
        Z-01 -> Zone 1
        ZONE 7A -> Zone 7A
        ZONE 7B -> Zone 7B

    Unknown or malformed labels are returned as Unknown for review.
    """
    if pd.isna(value) or not str(value).strip():
        return "Unknown"

    text = str(value).strip().upper()

    # Remove either the full ZONE prefix or short Z prefix, including an
    # optional hyphen and whitespace. This correctly handles ZONE-4.
    text = re.sub(r"^(?:ZONE|Z)\s*-?\s*", "", text)
    text = text.strip()

    match = re.fullmatch(r"(\d+)([A-Z]?)", text)
    if not match:
        return "Unknown"

    number = str(int(match.group(1)))
    suffix = match.group(2)

    return f"Zone {number}{suffix}"

def load_sources() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the twelve monthly registers and the category target reference."""
    paths = sorted(RAW_DIR.glob("KJSL_complaints_????_??.csv"))
    paths = [p for p in paths if "targets" not in p.name.lower()]

    found_months = {
        p.stem.replace("KJSL_complaints_", "")
        for p in paths
    }
    missing_months = sorted(EXPECTED_MONTHS - found_months)
    if missing_months:
        raise FileNotFoundError(
            f"Missing monthly source files: {', '.join(missing_months)}"
        )

    frames = []
    safe_columns = [
        "COMP_NO", "REG_DT", "RESOLVED_DT", "COMP_TYPE", "ZONE"
    ]

    for path in paths:
        frame = pd.read_csv(path, dtype=str)
        missing_columns = sorted(set(safe_columns) - set(frame.columns))
        if missing_columns:
            raise ValueError(
                f"{path.name} is missing columns: {missing_columns}"
            )

        # Select only fields needed for this analysis; do not load PII.
        frame = frame[safe_columns].copy()
        frame["source_month"] = path.stem.replace(
            "KJSL_complaints_", ""
        )
        frames.append(frame)

    targets_path = RAW_DIR / "KJSL_complaints_targets.csv"
    if not targets_path.is_file():
        raise FileNotFoundError(
            f"Missing target reference: {targets_path}"
        )

    targets = pd.read_csv(targets_path)
    required_target_columns = {
        "COMP_TYPE", "TIME_ALLOWED_HRS", "CLOCK"
    }
    if not required_target_columns.issubset(targets.columns):
        raise ValueError(
            "Target file must contain COMP_TYPE, "
            "TIME_ALLOWED_HRS and CLOCK."
        )

    return pd.concat(frames, ignore_index=True), targets


def main() -> None:
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    raw, targets = load_sources()

    raw = raw[
        raw["COMP_NO"].fillna("").str.strip().str.upper().ne("COMP_NO")
    ].copy()

    raw["comp_type_norm"] = (
        raw["COMP_TYPE"].fillna("").str.strip().str.upper()
    )
    leaks = raw[raw["comp_type_norm"].isin(LEAK_ALIASES)].copy()

    leaks["reg_dt"] = parse_dates(leaks["REG_DT"])
    leaks["resolved_dt"] = parse_dates(leaks["RESOLVED_DT"])
    leaks["zone"] = leaks["ZONE"].map(normalize_zone)

    # One analytical row per complaint reference. Multiple channel rows
    # are retained in the source but grouped for complaint-level reporting.
    complaints = (
        leaks.groupby("COMP_NO", dropna=False)
        .agg(
            month=("source_month", "min"),
            zone=("zone", "first"),
            reg_dt=("reg_dt", "min"),
            resolved_dt=("resolved_dt", "max"),
            source_rows=("COMP_NO", "size"),
        )
        .reset_index()
    )

    complaints["resolution_hours"] = (
        complaints["resolved_dt"] - complaints["reg_dt"]
    ).dt.total_seconds() / 3600

    complaints["negative_duration"] = (
        complaints["resolution_hours"] < 0
    )
    complaints["valid_duration"] = (
        complaints["resolution_hours"].notna()
        & complaints["resolution_hours"].ge(0)
    )

    # The client target for LEAKAGE is 24 WORKING hours. This script
    # deliberately does not claim contractual lateness because the
    # working-hours calendar has not been supplied/approved.
    leakage_target = targets[
        targets["COMP_TYPE"].astype(str).str.strip().str.upper().eq("LEAKAGE")
    ]
    if leakage_target.empty:
        raise ValueError("LEAKAGE target is missing from target reference.")

    allowed_hours = float(leakage_target.iloc[0]["TIME_ALLOWED_HRS"])
    clock_type = str(leakage_target.iloc[0]["CLOCK"]).strip().upper()

    analysis = complaints[
        complaints["valid_duration"]
        & complaints["month"].between("2026_04", "2026_10")
    ].copy()

    analysis["over_24_calendar_hours"] = (
        analysis["resolution_hours"] > allowed_hours
    )

    zone = (
        analysis[analysis["zone"] != "Unknown"]
        .groupby("zone")
        .agg(
            eligible_complaints=("COMP_NO", "nunique"),
            over_24=("over_24_calendar_hours", "sum"),
            median_hours=("resolution_hours", "median"),
            p90_hours=(
                "resolution_hours",
                lambda values: values.quantile(0.90),
            ),
        )
    )
    zone["over_24_pct"] = (
        100 * zone["over_24"] / zone["eligible_complaints"]
    )
    zone = zone.sort_values(
        ["over_24_pct", "eligible_complaints"],
        ascending=[False, False],
    )

    monthly = (
        analysis.groupby("month")
        .agg(
            eligible_complaints=("COMP_NO", "nunique"),
            over_24=("over_24_calendar_hours", "sum"),
            median_hours=("resolution_hours", "median"),
        )
    )
    monthly["over_24_pct"] = (
        100 * monthly["over_24"] / monthly["eligible_complaints"]
    )
    month_order = [
        "2026_04", "2026_05", "2026_06",
        "2026_07", "2026_08", "2026_09", "2026_10",
    ]
    monthly = monthly.reindex(month_order)

    zone_output = zone.reset_index().rename(columns={
        "zone": "Zone",
        "eligible_complaints": "Valid complaints (n)",
        "over_24": ">24 calendar h (n)",
        "median_hours": "Median elapsed h",
        "p90_hours": "P90 elapsed h",
        "over_24_pct": ">24 calendar h (%)",
    })
    month_output = monthly.reset_index().rename(columns={
        "month": "Month",
        "eligible_complaints": "Valid complaints (n)",
        "over_24": ">24 calendar h (n)",
        "median_hours": "Median elapsed h",
        "over_24_pct": ">24 calendar h (%)",
    })

    zone_output.to_csv(
        REPORT_DIR / "zone_screening.csv", index=False
    )
    month_output.to_csv(
        REPORT_DIR / "monthly_screening.csv", index=False
    )

    # Chart 1: zone screening.
    plotted = zone.sort_values("over_24_pct")
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(plotted.index, plotted["over_24_pct"])
    ax.set_xlabel(">24 calendar hours (%) — provisional screen")
    ax.set_title("Leak complaints by zone (valid Apr–Oct 2026 records)")
    ax.set_xlim(0, 100)
    for y, (rate, count) in enumerate(zip(
        plotted["over_24_pct"], plotted["eligible_complaints"]
    )):
        ax.text(rate + 1, y, f"{rate:.1f}% (n={count})", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "zone_calendar_hour_screen.png", dpi=160)
    plt.close(fig)

    # Chart 2: monthly screening trend.
    fig, ax = plt.subplots(figsize=(9, 5))
    labels = [month.replace("_", "-") for month in monthly.index]
    ax.plot(labels, monthly["over_24_pct"], marker="o")
    ax.set_ylabel(">24 calendar hours (%) — provisional screen")
    ax.set_title("Monthly leak repair-time screen (Apr–Oct 2026)")
    ax.tick_params(axis="x", rotation=35)
    ax.set_ylim(0, 100)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "monthly_calendar_hour_trend.png", dpi=160)
    plt.close(fig)

    # Chart 3: timestamp data quality.
    valid_count = int(complaints["valid_duration"].sum())
    negative_count = int(complaints["negative_duration"].sum())
    missing_count = int(complaints["resolved_dt"].isna().sum())

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = [
        "Valid non-negative\nduration",
        "Negative duration",
        "Missing RESOLVED_DT",
    ]
    values = [valid_count, negative_count, missing_count]
    ax.bar(labels, values)
    ax.set_ylabel("Distinct leakage complaint references")
    ax.set_title("Leak complaint resolution timestamp quality")
    for index, value in enumerate(values):
        ax.text(index, value, f"{value:,}", ha="center", va="bottom")
    fig.tight_layout()
    fig.savefig(CHART_DIR / "resolution_timestamp_quality.png", dpi=160)
    plt.close(fig)

    print("Reproducibility analysis completed.")
    print(f"Monthly source rows: {len(raw):,}")
    print(f"Leak source rows: {len(leaks):,}")
    print(f"Distinct leak complaint references: {complaints['COMP_NO'].nunique():,}")
    print(f"Valid non-negative durations: {valid_count:,}")
    print(f"Negative durations: {negative_count:,}")
    print(f"Missing RESOLVED_DT: {missing_count:,}")
    print(f"April–October valid sample: {len(analysis):,}")
    print(f"Target reference: {allowed_hours:g} {clock_type}")
    print("IMPORTANT: >24 calendar-hour flag is a diagnostic proxy,")
    print("not the official 24-working-hour SLA result.")
    print(f"Outputs written under: {REPORT_DIR}")


if __name__ == "__main__":
    main()
