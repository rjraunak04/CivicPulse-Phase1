"""Centralized KPI calculations for CivicPulse Phase 1."""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd


OPEN_STATUSES = {"OPEN", "IN PROGRESS"}
COMPLETED_STATUSES = {"CLOSED", "RESOLVED"}


def _prepare(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Validate and prepare complaint records without modifying input."""

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame")

    required = {"COMP_NO", "COMP_TYPE", "STATUS"}
    missing = required.difference(dataframe.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    result = dataframe.copy(deep=True).reset_index(drop=True)

    result["COMP_NO"] = (
        result["COMP_NO"].astype("string").str.strip()
    )
    result["COMP_TYPE"] = (
        result["COMP_TYPE"].astype("string").str.strip()
    )
    result["STATUS"] = (
        result["STATUS"].astype("string").str.strip().str.upper()
    )

    # Exclude non-service-request categories, not entire complaint IDs.
    result = result[
        ~result["COMP_TYPE"].str.upper().isin(
            ["TEST", "TANKER REQUEST", "BILLING"]
        ).fillna(False)
    ]

    # Exclude missing or empty complaint references.
    result = result[
        result["COMP_NO"].notna() & result["COMP_NO"].ne("")
    ]

    return result


def complaint_volume(dataframe: pd.DataFrame) -> int:
    """Count distinct non-TEST complaint references."""

    data = _prepare(dataframe)

    return int(data["COMP_NO"].nunique())


def open_backlog(dataframe: pd.DataFrame) -> int:
    """Count distinct complaint references currently open or in progress."""

    data = _prepare(dataframe)

    open_records = data[
        data["STATUS"].isin(OPEN_STATUSES)
    ]

    return int(open_records["COMP_NO"].nunique())


def _durations_from_prepared(
    data: pd.DataFrame,
    end_date_col: str,
) -> pd.Series:
    """Calculate effective resolution durations from a prepared DataFrame."""

    required = {"REG_DT", end_date_col}

    missing = required.difference(data.columns)
    if missing:
        raise ValueError(
            f"Missing date columns: {sorted(missing)}"
        )

    data = data.drop_duplicates(subset=["COMP_NO"], keep="first")

    effective_end = _effective_resolution_dates(data, end_date_col)
    completed = data[data["STATUS"].isin(COMPLETED_STATUSES)].copy()
    if completed.empty:
        return pd.Series(dtype="float64")

    effective = effective_end.loc[completed.index]
    start = pd.to_datetime(
        completed["REG_DT"], format="mixed", errors="coerce", dayfirst=True
    )
    hours = (effective - start).dt.total_seconds() / 3600
    return hours[hours.notna() & hours.ge(0)]


def _effective_resolution_dates(
    data: pd.DataFrame,
    end_date_col: str,
) -> pd.Series:
    """Resolve the agreed endpoint for every prepared row."""
    if "REG_DT" not in data.columns:
        raise ValueError("Missing date columns: ['REG_DT']")

    start = pd.to_datetime(
        data["REG_DT"], format="mixed", errors="coerce", dayfirst=True
    )
    resolved = pd.Series(pd.NaT, index=data.index, dtype="datetime64[ns]")
    if "RESOLVED_DT" in data.columns:
        resolved = pd.to_datetime(
            data["RESOLVED_DT"],
            format="mixed",
            errors="coerce",
            dayfirst=True,
        )

    effective = resolved.copy()
    cutoff = pd.Timestamp("2026-04-01")
    pre_april = start.notna() & (start < cutoff)

    if end_date_col != "RESOLVED_DT" and "CLOSE_DT" in data.columns:
        close = pd.to_datetime(
            data["CLOSE_DT"],
            format="mixed",
            errors="coerce",
            dayfirst=True,
        )
        historical_fallback = close - pd.Timedelta(days=3)
        effective = effective.where(
            effective.notna(),
            historical_fallback.where(pre_april),
        )
    return effective


def _resolution_durations(
    dataframe: pd.DataFrame,
    end_date_col: str,
) -> pd.Series:
    """Calculate non-negative registration-to-resolution durations."""

    data = _prepare(dataframe)

    return _durations_from_prepared(data, end_date_col)


def median_resolution_hours(
    dataframe: pd.DataFrame,
    end_date_col: str,
) -> float:
    """Return median resolution duration in hours."""

    durations = _resolution_durations(
        dataframe,
        end_date_col,
    )

    if durations.empty:
        return float("nan")

    return float(durations.median())


def p90_resolution_hours(
    dataframe: pd.DataFrame,
    end_date_col: str,
) -> float:
    """Return 90th percentile resolution duration in hours."""

    durations = _resolution_durations(
        dataframe,
        end_date_col,
    )

    if durations.empty:
        return float("nan")

    return float(durations.quantile(0.90))


def sla_compliance_rate(
    dataframe: pd.DataFrame,
    allowed_hours_by_category: Mapping[str, float],
    end_date_col: str,
) -> float:
    """Return percentage of eligible completed complaints within SLA.

    Categories without a valid SLA target are excluded from the
    eligible denominator.

    Returns:
        Percentage from 0 to 100.
        NaN if no eligible complaints exist.
    """

    if not isinstance(allowed_hours_by_category, Mapping):
        raise TypeError(
            "allowed_hours_by_category must be a mapping"
        )

    if any(
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or value <= 0
        for value in allowed_hours_by_category.values()
    ):
        raise ValueError(
            "Every SLA threshold must be a positive number"
        )

    data = _prepare(dataframe)

    # Important: calculate durations from the SAME prepared DataFrame.
    # This keeps row indexes aligned, including after filtering TEST rows.
    durations = _durations_from_prepared(
        data,
        end_date_col,
    )

    eligible = data.loc[durations.index].copy()

    targets = {
        str(category).strip().casefold(): float(hours)
        for category, hours in allowed_hours_by_category.items()
    }

    eligible["_duration_hours"] = durations

    eligible["_allowed_hours"] = (
        eligible["COMP_TYPE"]
        .str.casefold()
        .map(targets)
    )

    effective_dates = _effective_resolution_dates(data, end_date_col).loc[
        eligible.index
    ]
    leakage_pre_april = (
        eligible["COMP_TYPE"].str.strip().str.casefold().eq("leakage")
        & effective_dates.notna()
        & (effective_dates < pd.Timestamp("2026-04-01"))
    )
    eligible.loc[leakage_pre_april, "_allowed_hours"] = 48.0

    eligible = eligible.dropna(
        subset=["_allowed_hours"]
    )

    if eligible.empty:
        return float("nan")

    within_sla = (
        eligible["_duration_hours"]
        <= eligible["_allowed_hours"]
    )

    return float(within_sla.mean() * 100)
