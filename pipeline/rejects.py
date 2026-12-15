"""DuckDB persistence utilities for rejected KJSL complaint records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence
from uuid import uuid4

import duckdb
import pandas as pd


SOURCE_COLUMNS = (
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "COMP_TYPE",
    "ZONE",
    "STATUS",
    "SOURCE",
    "LOCALITY",
    "RESOLVED_DT",
)

REASON_COLUMN = "_validation_reasons"


def create_rejects_tables(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Create rejects tables if they do not already exist."""

    connection.execute("""
        CREATE TABLE IF NOT EXISTS rejected_records (
            reject_id VARCHAR PRIMARY KEY,
            source_file VARCHAR NOT NULL,
            source_row_number BIGINT NOT NULL,
            validation_run_id VARCHAR,
            rejected_at TIMESTAMP NOT NULL,
            COMP_NO VARCHAR,
            REG_DT VARCHAR,
            CLOSE_DT VARCHAR,
            COMP_TYPE VARCHAR,
            ZONE VARCHAR,
            STATUS VARCHAR,
            SOURCE VARCHAR,
            LOCALITY VARCHAR,
            RESOLVED_DT VARCHAR,
            UNIQUE (source_file, source_row_number, validation_run_id)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS rejection_reasons (
            reject_id VARCHAR NOT NULL,
            reason_code VARCHAR NOT NULL,
            PRIMARY KEY (reject_id, reason_code)
        )
    """)


def persist_rejections(
    connection: duckdb.DuckDBPyConnection,
    rejected: pd.DataFrame,
    source_file: str,
    source_row_numbers: Sequence[int],
    validation_run_id: str | None = None,
) -> dict[str, int]:
    """Persist rejected records and their reason codes.

    CONSUMER and MOBILE are deliberately excluded to protect personal data.
    Source row numbers must be supplied by the caller; they are not inferred
    from a DataFrame index.
    """

    if not isinstance(rejected, pd.DataFrame):
        raise TypeError("rejected must be a pandas DataFrame")

    if not source_file or not source_file.strip():
        raise ValueError("source_file must be a non-empty string")

    if REASON_COLUMN not in rejected.columns:
        raise ValueError(f"Missing required column: {REASON_COLUMN}")

    missing = [col for col in SOURCE_COLUMNS if col not in rejected.columns]
    if missing:
        raise ValueError(f"Missing source columns: {missing}")

    if len(source_row_numbers) != len(rejected):
        raise ValueError(
            "source_row_numbers length must match rejected rows"
        )

    row_numbers = [int(number) for number in source_row_numbers]

    if any(number < 1 for number in row_numbers):
        raise ValueError("Source row numbers must be positive")

    if len(set(row_numbers)) != len(row_numbers):
        raise ValueError("Source row numbers must be unique")

    if rejected.empty:
        create_rejects_tables(connection)
        return {"rows_rejected": 0, "reason_occurrences": 0}

    prepared_rows = []
    prepared_reasons = []
    timestamp = datetime.now(timezone.utc).replace(tzinfo=None)

    for position, (_, row) in enumerate(rejected.iterrows()):
        reasons = row[REASON_COLUMN]

        if not isinstance(reasons, (list, tuple)) or not reasons:
            raise ValueError(
                f"Rejected row at position {position} has no reason codes"
            )

        if any(not isinstance(code, str) or not code.strip()
               for code in reasons):
            raise ValueError("Reason codes must be non-empty strings")

        reject_id = str(uuid4())

        values = []
        for column in SOURCE_COLUMNS:
            value = row[column]
            values.append(None if pd.isna(value) else str(value))

        prepared_rows.append((
            reject_id,
            source_file,
            row_numbers[position],
            validation_run_id,
            timestamp,
            *values,
        ))

        for reason_code in dict.fromkeys(reasons):
            prepared_reasons.append((reject_id, reason_code))

    create_rejects_tables(connection)

    try:
        connection.execute("BEGIN TRANSACTION")

        connection.executemany("""
            INSERT INTO rejected_records (
                reject_id, source_file, source_row_number,
                validation_run_id, rejected_at,
                COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE,
                STATUS, SOURCE, LOCALITY, RESOLVED_DT
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, prepared_rows)

        connection.executemany("""
            INSERT INTO rejection_reasons (reject_id, reason_code)
            VALUES (?, ?)
        """, prepared_reasons)

        connection.execute("COMMIT")

    except Exception:
        connection.execute("ROLLBACK")
        raise

    return {
        "rows_rejected": len(prepared_rows),
        "reason_occurrences": len(prepared_reasons),
    }


def get_rejected_records(
    connection: duckdb.DuckDBPyConnection,
    source_file: str,
) -> pd.DataFrame:
    """Retrieve rejected source records and their reason codes."""

    return connection.execute("""
        SELECT
            r.reject_id,
            r.source_file,
            r.source_row_number,
            r.validation_run_id,
            r.COMP_NO,
            r.REG_DT,
            r.CLOSE_DT,
            r.COMP_TYPE,
            r.ZONE,
            r.STATUS,
            r.SOURCE,
            r.LOCALITY,
            r.RESOLVED_DT,
            rr.reason_code
        FROM rejected_records AS r
        JOIN rejection_reasons AS rr
          ON r.reject_id = rr.reject_id
        WHERE r.source_file = ?
        ORDER BY r.source_row_number, rr.reason_code
    """, [source_file]).fetchdf()

def reconcile_row_counts(rows_read, rows_loaded, rows_rejected):
    """
    Verify that every source row is accounted for as loaded or rejected.
    """
    counts = {
        "rows_read": rows_read,
        "rows_loaded": rows_loaded,
        "rows_rejected": rows_rejected,
    }

    for name, value in counts.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if value < 0:
            raise ValueError(f"{name} cannot be negative")

    reconciled = rows_read == rows_loaded + rows_rejected

    return {
        **counts,
        "accounting_reconciled": reconciled,
        "unaccounted_rows": rows_read - rows_loaded - rows_rejected,
    }