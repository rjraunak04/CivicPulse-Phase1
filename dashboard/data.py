"""Data loading, normalization, filtering, and analytics for the CivicPulse dashboard.

All functions in this module strip PII columns (CONSUMER, MOBILE, LOCALITY)
at load time and operate strictly on non-PII analytical fields.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
import urllib.request
from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd


DEFAULT_DB_PATH = Path("data/processed/civicpulse.duckdb")

ANALYTICAL_COLUMNS = (
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "RESOLVED_DT",
    "COMP_TYPE",
    "ZONE",
    "STATUS",
    "SOURCE",
)

PII_COLUMNS = ("CONSUMER", "MOBILE", "LOCALITY")

OPEN_STATUSES = {"OPEN", "IN PROGRESS"}
COMPLETED_STATUSES = {"CLOSED", "RESOLVED"}
RESOLVED_CUTOFF_DATE = pd.Timestamp("2026-04-01")  # RESOLVED_DT starts Apr 2026; earlier uses CLOSE_DT - 3d
PRE_APRIL_LEAKAGE_SLA_HOURS = 48.0  # Leakage target before 1 Apr 2026 per client rule

DEFAULT_SLA_TARGETS: dict[str, float] = {
    "LEAKAGE": 24.0,
    "NO WATER": 12.0,
    "LOW PRESSURE": 48.0,
    "SEWER OVERFLOW": 8.0,
    "CONTAMINATED WATER": 24.0,
    "METER FAULT": 72.0,
}

CATEGORY_ALIASES: dict[str, str] = {
    "leakage": "LEAKAGE",
    "leakage.": "LEAKAGE",
    "leak": "LEAKAGE",
    "leakage - main line": "LEAKAGE",
    "no water": "NO WATER",
    "no water supply": "NO WATER",
    "no supply": "NO WATER",
    "low pressure": "LOW PRESSURE",
    "low pr.": "LOW PRESSURE",
    "sewer overflow": "SEWER OVERFLOW",
    "sewerage overflow": "SEWER OVERFLOW",
    "chamber overflow": "SEWER OVERFLOW",
    "contaminated water": "CONTAMINATED WATER",
    "meter fault": "METER FAULT",
    "tanker request": "TANKER REQUEST",
    "billing": "BILLING",
    "test": "TEST",
}

_ZONE_CODE_PATTERN = re.compile(r"^(?:ZONE|Z)[-\s]*0*(\d+[A-Z]?)$", re.IGNORECASE)
_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}")


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parse ISO-8601 (YYYY-MM-DD...) without day-month swap, and DD-MM-YYYY day-first."""
    text = series.astype("string").str.strip().fillna("")
    iso_mask = text.str.match(_ISO_DATE_PATTERN).to_numpy(dtype=bool)
    non_iso_mask = (~iso_mask) & text.ne("").to_numpy(dtype=bool)
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if iso_mask.any():
        parsed.loc[iso_mask] = pd.to_datetime(
            text.loc[iso_mask], format="mixed", dayfirst=False, errors="coerce"
        )
    if non_iso_mask.any():
        parsed.loc[non_iso_mask] = pd.to_datetime(
            text.loc[non_iso_mask], format="mixed", dayfirst=True, errors="coerce"
        )
    return parsed


def _strip_pii_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return a copy containing only non-PII analytical columns present."""
    keep_cols = [col for col in ANALYTICAL_COLUMNS if col in dataframe.columns]
    cleaned = dataframe.loc[:, keep_cols].copy()  # Drop CONSUMER, MOBILE, LOCALITY
    for col in ANALYTICAL_COLUMNS:
        if col not in cleaned.columns:  # Backfill missing optional columns as NA
            cleaned[col] = pd.Series(pd.NA, index=cleaned.index, dtype="string")
    return cleaned


def load_from_duckdb(db_path: str | Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Load non-PII complaint columns from DuckDB `raw_complaints` table."""
    path = Path(db_path)
    if not path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {path}")

    with duckdb.connect(str(path), read_only=True) as conn:
        tables = {row[0] for row in conn.execute("SHOW TABLES").fetchall()}
        if "raw_complaints" not in tables:
            raise ValueError("DuckDB database does not contain `raw_complaints` table.")

        table_cols = [
            row[1]
            for row in conn.execute("PRAGMA table_info('raw_complaints')").fetchall()
        ]
        select_cols = [col for col in ANALYTICAL_COLUMNS if col in table_cols]
        if not select_cols:
            raise ValueError("`raw_complaints` has none of the expected analytical columns.")

        quoted = ", ".join(f'"{col}"' for col in select_cols)
        df = conn.execute(f"SELECT {quoted} FROM raw_complaints").fetchdf()

    return _strip_pii_columns(df)


def load_from_bytes(raw_bytes: bytes, filename: str) -> pd.DataFrame:
    """Load non-PII complaint columns from uploaded or downloaded file bytes."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, keep_default_na=True)
        return _strip_pii_columns(df)
    if suffix in {".parquet", ".pq"}:
        df = pd.read_parquet(io.BytesIO(raw_bytes))
        return _strip_pii_columns(df)
    if suffix in {".duckdb", ".db"}:
        with tempfile.NamedTemporaryFile(suffix=".duckdb", delete=False) as tmp:
            tmp.write(raw_bytes)
            tmp_path = Path(tmp.name)
        try:
            return load_from_duckdb(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    raise ValueError(
        f"Unsupported file format '{suffix}'. Expected .duckdb, .parquet, or .csv."
    )


def load_from_uploaded_files(
    files: Iterable[tuple[bytes, str]],
) -> pd.DataFrame:
    """Load, deduplicate by file hash, and combine multiple uploaded datasets."""
    frames: list[pd.DataFrame] = []
    seen_hashes: set[str] = set()  # Prevent double-loading identical file payloads

    for raw_bytes, filename in files:
        digest = hashlib.sha256(raw_bytes).hexdigest()
        if digest in seen_hashes:
            continue  # Skip identical duplicate uploads in the same batch
        seen_hashes.add(digest)

        suffix = Path(filename).suffix.lower()
        if suffix == ".csv":  # Check raw CSV columns before stripping PII
            raw_df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, keep_default_na=True)
            if (
                {"TIME_ALLOWED_HRS", "CLOCK"}.issubset(raw_df.columns)
                and "COMP_NO" not in raw_df.columns
            ):
                continue  # Ignore SLA targets reference CSV if selected with monthly exports
            frame = _strip_pii_columns(raw_df)
        else:
            frame = load_from_bytes(raw_bytes, filename)

        if not frame.empty:
            frames.append(frame)

    if not frames:  # Return empty schema when no complaint rows were found
        return pd.DataFrame(columns=list(ANALYTICAL_COLUMNS))
    return pd.concat(frames, ignore_index=True)


def load_from_url(url: str, timeout_sec: int = 30) -> pd.DataFrame:
    """Fetch a remote .duckdb, .parquet, or .csv file and strip PII columns."""
    req = urllib.request.Request(url, headers={"User-Agent": "CivicPulse-Dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=timeout_sec) as response:
        payload = response.read()
    clean_path = url.split("?", 1)[0]
    if not Path(clean_path).suffix:
        clean_path = "remote_data.parquet"
    return load_from_bytes(payload, clean_path)


def normalize_category(value: Any) -> str:
    """Map raw COMP_TYPE variations to canonical complaint categories."""
    if value is None or pd.isna(value):
        return "UNSPECIFIED"
    text = str(value).strip()
    if not text:
        return "UNSPECIFIED"
    return CATEGORY_ALIASES.get(text.casefold(), text.upper())


def normalize_zone(value: Any) -> str:
    """Map raw ZONE variations to canonical zone names (nulls -> Unallocated)."""
    if value is None or pd.isna(value):
        return "Unallocated"
    text = str(value).strip()
    if not text or text.casefold() in {"nan", "none", "null"}:
        return "Unallocated"
    match = _ZONE_CODE_PATTERN.match(text)
    if match:
        return f"ZONE {match.group(1).upper()}"
    return text.upper()


def normalize_status(value: Any) -> str:
    """Normalize complaint status string to uppercase."""
    if value is None or pd.isna(value):
        return "UNKNOWN"
    text = str(value).strip()
    return text.upper() if text else "UNKNOWN"


def normalize_complaints(
    dataframe: pd.DataFrame,
    sla_targets: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Normalize categories, zones, statuses, timestamps, and SLA fields."""
    df = _strip_pii_columns(dataframe)
    targets = dict(DEFAULT_SLA_TARGETS if sla_targets is None else sla_targets)

    df["comp_no"] = df["COMP_NO"].astype("string").str.strip()
    df["category"] = df["COMP_TYPE"].map(normalize_category)
    df["zone"] = df["ZONE"].map(normalize_zone)
    df["status"] = df["STATUS"].map(normalize_status)
    df["source"] = df["SOURCE"].fillna("UNKNOWN").astype("string").str.strip()

    df["reg_dt"] = parse_mixed_dates(df["REG_DT"])  # Parse registration timestamps
    df["close_dt"] = parse_mixed_dates(df["CLOSE_DT"])  # Parse closure timestamps
    df["resolved_dt"] = parse_mixed_dates(df["RESOLVED_DT"])  # Parse repair resolution timestamps
    df["reg_date"] = df["reg_dt"].dt.date  # Extract date-only for date filter bounds
    df["close_date"] = df["close_dt"].dt.date

    df["is_completed"] = df["status"].isin(COMPLETED_STATUSES)  # CLOSED or RESOLVED
    df["is_open"] = df["status"].isin(OPEN_STATUSES)  # OPEN or IN PROGRESS

    pre_april = df["reg_dt"].notna() & (df["reg_dt"] < RESOLVED_CUTOFF_DATE)
    # Use RESOLVED_DT from Apr 2026 onward; use CLOSE_DT - 3 days for Nov 2025 - Mar 2026.
    df["effective_resolved_dt"] = df["resolved_dt"].where(
        ~pre_april, df["close_dt"] - pd.Timedelta(days=3)
    )

    raw_hours = (
        df["effective_resolved_dt"] - df["reg_dt"]
    ).dt.total_seconds() / 3600.0  # Duration in hours from REG_DT to effective RESOLVED
    valid_duration = df["is_completed"] & raw_hours.notna() & raw_hours.ge(0)
    df["resolution_hours"] = np.where(valid_duration, raw_hours, np.nan)

    df["sla_target_hours"] = df["category"].map(targets)  # Lookup target hours per category
    if sla_targets is None:  # Apply 48h leakage SLA before Apr 2026, 24h from Apr 2026
        leak_pre_april = pre_april & (df["category"] == "LEAKAGE")
        df.loc[leak_pre_april, "sla_target_hours"] = PRE_APRIL_LEAKAGE_SLA_HOURS

    eligible = df["resolution_hours"].notna() & df["sla_target_hours"].notna()
    df["within_sla"] = pd.Series(pd.NA, index=df.index, dtype="boolean")
    df.loc[eligible, "within_sla"] = (  # Flag True when resolved within allowed SLA hours
        df.loc[eligible, "resolution_hours"] <= df.loc[eligible, "sla_target_hours"]
    )
    return df


def filter_complaints(
    dataframe: pd.DataFrame,
    start_date: date | None = None,
    end_date: date | None = None,
    categories: Iterable[str] | None = None,
    zones: Iterable[str] | None = None,
    include_billing: bool = False,
    include_tanker: bool = False,
) -> pd.DataFrame:
    """Apply date, category, and zone filters while excluding TEST, TANKER REQUEST, and BILLING."""
    df = dataframe[dataframe["category"] != "TEST"].copy()
    if not include_tanker:
        df = df[df["category"] != "TANKER REQUEST"]
    if not include_billing:
        df = df[df["category"] != "BILLING"]

    if start_date is not None:
        df = df[df["reg_date"].notna() & (df["reg_date"] >= start_date)]
    if end_date is not None:
        df = df[df["reg_date"].notna() & (df["reg_date"] <= end_date)]

    if categories is not None:
        selected_cats = set(categories)
        if selected_cats:
            df = df[df["category"].isin(selected_cats)]
        else:
            df = df.iloc[0:0]

    if zones is not None:
        selected_zones = set(zones)
        if selected_zones:
            df = df[df["zone"].isin(selected_zones)]
        else:
            df = df.iloc[0:0]

    return df


def compute_kpis(dataframe: pd.DataFrame) -> dict[str, Any]:
    """Compute top-level KPI metrics on the filtered complaint DataFrame."""
    valid_ids = dataframe[
        dataframe["comp_no"].notna() & dataframe["comp_no"].ne("")
    ]
    registered = int(valid_ids["comp_no"].nunique())
    completed = int(valid_ids.loc[valid_ids["is_completed"], "comp_no"].nunique())
    open_backlog = int(valid_ids.loc[valid_ids["is_open"], "comp_no"].nunique())

    durations = dataframe["resolution_hours"].dropna()
    median_hrs = float(durations.median()) if not durations.empty else float("nan")
    p90_hrs = float(durations.quantile(0.90)) if not durations.empty else float("nan")

    sla_series = dataframe["within_sla"].dropna()
    if not sla_series.empty:
        sla_pct = float(sla_series.astype(bool).mean() * 100.0)
        sla_breaches = int((~sla_series.astype(bool)).sum())
    else:
        sla_pct = float("nan")
        sla_breaches = 0

    return {
        "registered_complaints": registered,
        "completed_complaints": completed,
        "open_backlog": open_backlog,
        "median_resolution_hours": median_hrs,
        "p90_resolution_hours": p90_hrs,
        "sla_compliance_pct": sla_pct,
        "sla_breaches": sla_breaches,
    }


def build_ranked_area_table(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Rank service areas (zones) by SLA misses and lowest SLA compliance."""
    columns = [
        "Rank",
        "Service Area",
        "Registered",
        "Completed",
        "Open Backlog",
        "SLA Eligible",
        "SLA Met",
        "SLA Missed",
        "SLA Compliance (%)",
        "Median Resolution (hrs)",
        "P90 Resolution (hrs)",
    ]
    if dataframe.empty:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, Any]] = []
    for zone_name, group in dataframe.groupby("zone", dropna=False):
        valid_ids = group[group["comp_no"].notna() & group["comp_no"].ne("")]
        registered = int(valid_ids["comp_no"].nunique())
        completed = int(valid_ids.loc[valid_ids["is_completed"], "comp_no"].nunique())
        open_count = int(valid_ids.loc[valid_ids["is_open"], "comp_no"].nunique())

        sla_vals = group["within_sla"].dropna().astype(bool)
        sla_eligible = int(len(sla_vals))
        sla_met = int(sla_vals.sum()) if sla_eligible else 0
        sla_missed = sla_eligible - sla_met
        sla_pct = round((sla_met / sla_eligible) * 100.0, 1) if sla_eligible else np.nan

        durations = group["resolution_hours"].dropna()
        median_hrs = round(float(durations.median()), 1) if not durations.empty else np.nan
        p90_hrs = round(float(durations.quantile(0.90)), 1) if not durations.empty else np.nan

        rows.append(
            {
                "Service Area": zone_name,
                "Registered": registered,
                "Completed": completed,
                "Open Backlog": open_count,
                "SLA Eligible": sla_eligible,
                "SLA Met": sla_met,
                "SLA Missed": sla_missed,
                "SLA Compliance (%)": sla_pct,
                "Median Resolution (hrs)": median_hrs,
                "P90 Resolution (hrs)": p90_hrs,
            }
        )

    ranked = pd.DataFrame(rows)
    ranked = ranked.sort_values(
        by=["SLA Missed", "SLA Compliance (%)", "Registered", "Service Area"],
        ascending=[False, True, False, True],
        na_position="last",
    ).reset_index(drop=True)
    ranked.insert(0, "Rank", range(1, len(ranked) + 1))
    return ranked


def build_trend_series(
    dataframe: pd.DataFrame,
    freq: str = "D",
) -> pd.DataFrame:
    """Aggregate registered volume, completed volume, SLA %, and backlog over time.

    Args:
        dataframe: Normalized and filtered complaint DataFrame.
        freq: Pandas period frequency: 'D' (daily), 'W' (weekly), or 'ME' (monthly).
    """
    columns = [
        "period",
        "registered",
        "completed",
        "sla_compliance_pct",
        "open_backlog",
    ]
    dated = dataframe[dataframe["reg_dt"].notna()].copy()
    if dated.empty:
        return pd.DataFrame(columns=columns)

    period_code = {"D": "D", "W": "W", "ME": "M"}.get(freq, "D")
    dated["reg_period"] = dated["reg_dt"].dt.to_period(period_code).dt.start_time

    min_period = dated["reg_period"].min()
    max_period = dated["reg_period"].max()
    all_periods = pd.period_range(
        min_period.to_period(period_code),
        max_period.to_period(period_code),
        freq=period_code,
    )
    grid = pd.DataFrame({"period": all_periods.start_time})

    reg_counts = (
        dated.groupby("reg_period")
        .size()
        .rename("registered")
        .reset_index()
        .rename(columns={"reg_period": "period"})
    )

    completed_df = dated[dated["is_completed"] & dated["close_dt"].notna()].copy()
    if not completed_df.empty:
        completed_df["close_period"] = (
            completed_df["close_dt"].dt.to_period(period_code).dt.start_time
        )
        comp_counts = (
            completed_df.groupby("close_period")
            .size()
            .rename("completed")
            .reset_index()
            .rename(columns={"close_period": "period"})
        )
    else:
        comp_counts = pd.DataFrame(columns=["period", "completed"])

    sla_df = dated[dated["within_sla"].notna()].copy()
    if not sla_df.empty:
        sla_df["within_sla_num"] = sla_df["within_sla"].astype(float) * 100.0
        sla_trend = (
            sla_df.groupby("reg_period")["within_sla_num"]
            .mean()
            .round(1)
            .rename("sla_compliance_pct")
            .reset_index()
            .rename(columns={"reg_period": "period"})
        )
    else:
        sla_trend = pd.DataFrame(columns=["period", "sla_compliance_pct"])

    merged = (
        grid.merge(reg_counts, on="period", how="left")
        .merge(comp_counts, on="period", how="left")
        .merge(sla_trend, on="period", how="left")
    )
    merged["registered"] = merged["registered"].fillna(0).astype(int)
    merged["completed"] = merged["completed"].fillna(0).astype(int)

    # Calculate open backlog at each period end among filtered complaints.
    period_ends = all_periods.end_time
    reg_ns = dated["reg_dt"].to_numpy()
    close_ns = dated["close_dt"].to_numpy()
    is_comp_arr = dated["is_completed"].to_numpy()

    backlog_counts: list[int] = []
    for p_end in period_ends:
        p_end_np = np.datetime64(p_end)
        active = (reg_ns <= p_end_np) & (
            (~is_comp_arr) | np.isnat(close_ns) | (close_ns > p_end_np)
        )
        backlog_counts.append(int(active.sum()))

    merged["open_backlog"] = backlog_counts
    return merged


def get_configured_data_url() -> str | None:
    """Return remote data URL from environment or Streamlit secrets if configured."""
    env_url = os.environ.get("CIVICPULSE_DATA_URL", "").strip()
    if env_url:
        return env_url
    try:
        import streamlit as st

        secret_val = st.secrets.get("DATA_URL", "")
        return str(secret_val).strip() or None
    except Exception:
        return None
