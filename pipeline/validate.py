
"""Validation utilities for KJSL complaint records.

This module validates complaint DataFrames without modifying source data.
Business-rule-dependent mappings and corrections are intentionally excluded.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from pipeline.rejects import reconcile_row_counts


REQUIRED_COLUMNS = (
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "COMP_TYPE",
    "ZONE",
    "STATUS",
    "SOURCE",
    "RESOLVED_DT",
)

REQUIRED_FIELDS = (
    "COMP_NO",
    "REG_DT",
    "COMP_TYPE",
    "STATUS",
    "SOURCE",
)

REASON_CODES = {
    "MISSING_COMP_NO": "Complaint number is missing.",
    "MISSING_REG_DT": "Registration date is missing.",
    "INVALID_REG_DT": "Registration date is invalid.",
    "MISSING_COMP_TYPE": "Complaint category is missing.",
    "MISSING_STATUS": "Complaint status is missing.",
    "MISSING_SOURCE": "Complaint source is missing.",
    "INVALID_CLOSE_DT": "Closure date is invalid.",
    "INVALID_RESOLVED_DT": "Resolution date is invalid.",
    "CLOSE_BEFORE_REG": "Closure date precedes registration date.",
}


def _is_blank(series: pd.Series) -> pd.Series:
    """Identify null and whitespace-only values."""

    return (
        series.isna()
        | series.astype("string").str.strip().eq("").fillna(False)
    )


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse mixed date formats using day-first interpretation."""

    return pd.to_datetime(
        series,
        format="mixed",
        errors="coerce",
        dayfirst=True,
    )


def validate_complaints(
    dataframe: pd.DataFrame,
) -> dict[str, Any]:
    """Validate KJSL complaint records.

    Args:
        dataframe: Complaint records with the expected KJSL columns.

    Returns:
        Dictionary containing:
            valid: Records passing validation.
            rejected: Records failing validation with reason codes.
            summary: Row accounting statistics.
            reason_counts: Counts grouped by reason code.
            reason_details: Descriptions and counts for each reason code.

    Raises:
        TypeError: If input is not a pandas DataFrame.
        ValueError: If required columns are missing.
    """

    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError(
            "dataframe must be a pandas DataFrame"
        )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Preserve original input, including its index and values.
    working = dataframe.copy(deep=True)

    # Empty input handling.
    if working.empty:

        working["_validation_reasons"] = pd.Series(
            index=working.index,
            dtype="object",
        )

        return {
            "valid": working.copy(),
            "rejected": working.copy(),
            "summary": {
                "rows_read": 0,
                "rows_valid": 0,
                "rows_rejected": 0,
                "accounting_reconciled": True,
            },
            "reason_counts": {},
            "reason_details": {},
        }

    # Reasons are stored positionally to support duplicate indexes.
    reasons: list[list[str]] = [
        [] for _ in range(len(working))
    ]

    # 1. Required-field validation.
    for field in REQUIRED_FIELDS:

        blank_mask = _is_blank(working[field])
        reason_code = f"MISSING_{field}"

        for position, is_missing in enumerate(blank_mask):

            if is_missing:
                reasons[position].append(reason_code)

    # 2. Registration date validation.
    reg_blank = _is_blank(working["REG_DT"])
    reg_dates = _parse_dates(working["REG_DT"])

    invalid_reg = ~reg_blank & reg_dates.isna()

    for position, is_invalid in enumerate(invalid_reg):

        if is_invalid:
            reasons[position].append("INVALID_REG_DT")

    # 3. Closure date validation.
    close_blank = _is_blank(working["CLOSE_DT"])
    close_dates = _parse_dates(working["CLOSE_DT"])

    invalid_close = ~close_blank & close_dates.isna()

    for position, is_invalid in enumerate(invalid_close):

        if is_invalid:
            reasons[position].append("INVALID_CLOSE_DT")

    # 4. Resolution date validation.
    # Missing RESOLVED_DT is allowed.
    resolved_blank = _is_blank(working["RESOLVED_DT"])
    resolved_dates = _parse_dates(working["RESOLVED_DT"])

    invalid_resolved = (
        ~resolved_blank
        & resolved_dates.isna()
    )

    for position, is_invalid in enumerate(invalid_resolved):

        if is_invalid:
            reasons[position].append(
                "INVALID_RESOLVED_DT"
            )

    # 5. Logical date consistency.
    # CLOSE_DT before REG_DT is treated as a provisional rejection.
    close_before_reg = (
        ~close_blank
        & close_dates.notna()
        & reg_dates.notna()
        & (close_dates < reg_dates)
    )

    for position, is_invalid in enumerate(close_before_reg):

        if is_invalid:
            reasons[position].append(
                "CLOSE_BEFORE_REG"
            )

    # RESOLVED_DT ordering is intentionally not enforced until
    # business semantics are clarified.

    # 6. Partition records positionally.
    rejected_mask = [
        bool(row_reasons)
        for row_reasons in reasons
    ]

    working["_validation_reasons"] = reasons

    valid = working.iloc[
        [
            position
            for position, rejected in enumerate(rejected_mask)
            if not rejected
        ]
    ].copy()

    rejected = working.iloc[
        [
            position
            for position, is_rejected in enumerate(rejected_mask)
            if is_rejected
        ]
    ].copy()

    # 7. Count reason-code occurrences.
    reason_counts: dict[str, int] = {}

    for row_reasons in reasons:

        for reason_code in row_reasons:

            reason_counts[reason_code] = (
                reason_counts.get(reason_code, 0) + 1
            )

    # 8. Centralized row accounting.
    accounting = reconcile_row_counts(
        rows_read=len(working),
        rows_loaded=len(valid),
        rows_rejected=len(rejected),
    )

    summary = {
        "rows_read": accounting["rows_read"],
        "rows_valid": accounting["rows_loaded"],
        "rows_rejected": accounting["rows_rejected"],
        "accounting_reconciled": accounting[
            "accounting_reconciled"
        ],
    }

    return {
        "valid": valid,
        "rejected": rejected,
        "summary": summary,
        "reason_counts": reason_counts,
        "reason_details": {
            code: {
                "description": REASON_CODES[code],
                "count": count,
            }
            for code, count in reason_counts.items()
        },
    }
