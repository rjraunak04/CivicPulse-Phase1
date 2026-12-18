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


def create_rejects_tables(connection: duckdb.DuckDBPyConnection) -> None:
    """Create normalized rejected-record and reason-code tables."""
    connection.execute(
        """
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
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS rejection_reasons (
            reject_id VARCHAR NOT NULL,
            reason_code VARCHAR NOT NULL,
            PRIMARY KEY (reject_id, reason_code)
        )
        """
    )


def persist_rejections(
    connection: duckdb.DuckDBPyConnection,
    rejected: pd.DataFrame,
    source_file: str,
    source_row_numbers: Sequence[int],
    validation_run_id: str | None = None,
    manage_transaction: bool = True,
) -> dict[str, int]:
    """Persist rejected rows and reason codes.

    ``manage_transaction=True`` (default) makes this function own its
    transaction. Set it to False when called inside a caller-managed
    transaction, such as the monthly ingestion pipeline.

    CONSUMER and MOBILE are deliberately excluded. Source row numbers are
    supplied by the caller and are not inferred from DataFrame indexes.
    """
    if not isinstance(rejected, pd.DataFrame):
        raise TypeError("rejected must be a pandas DataFrame")
    if not isinstance(source_file, str) or not source_file.strip():
        raise ValueError("source_file must be a non-empty string")
    if REASON_COLUMN not in rejected.columns:
        raise ValueError(f"Missing required column: {REASON_COLUMN}")

    missing = [column for column in SOURCE_COLUMNS if column not in rejected]
    if missing:
        raise ValueError(f"Missing source columns: {missing}")
    if len(source_row_numbers) != len(rejected):
        raise ValueError("source_row_numbers length must match rejected rows")

    row_numbers: list[int] = []
    for number in source_row_numbers:
        if isinstance(number, bool) or not isinstance(number, int):
            # Accept integral scalar types (e.g. numpy.int64) without accepting
            # floats or booleans as source line numbers.
            try:
                converted = int(number)
            except (TypeError, ValueError, OverflowError) as exc:
                raise TypeError("Source row numbers must be integers") from exc
            if converted != number or isinstance(number, bool):
                raise TypeError("Source row numbers must be integers")
            number = converted
        if number < 1:
            raise ValueError("Source row numbers must be positive")
        row_numbers.append(int(number))
    if len(set(row_numbers)) != len(row_numbers):
        raise ValueError("Source row numbers must be unique")

    create_rejects_tables(connection)
    if rejected.empty:
        return {"rows_rejected": 0, "reason_occurrences": 0}

    prepared_records = []
    prepared_reasons = []
    timestamp = datetime.now(timezone.utc).replace(tzinfo=None)

    for position, (_, row) in enumerate(rejected.iterrows()):
        reasons = row[REASON_COLUMN]
        if not isinstance(reasons, (list, tuple)) or not reasons:
            raise ValueError(
                f"Rejected row at position {position} has no reason codes"
            )
        if any(not isinstance(code, str) or not code.strip() for code in reasons):
            raise ValueError("Reason codes must be non-empty strings")

        reject_id = str(uuid4())
        values = [
            None if pd.isna(row[column]) else str(row[column])
            for column in SOURCE_COLUMNS
        ]
        prepared_records.append(
            (
                reject_id,
                source_file,
                row_numbers[position],
                validation_run_id,
                timestamp,
                *values,
            )
        )
        for reason_code in dict.fromkeys(reasons):
            prepared_reasons.append((reject_id, reason_code))

    if manage_transaction:
        connection.execute("BEGIN TRANSACTION")
    try:
        connection.executemany(
            """
            INSERT INTO rejected_records (
                reject_id, source_file, source_row_number,
                validation_run_id, rejected_at,
                COMP_NO, REG_DT, CLOSE_DT, COMP_TYPE, ZONE,
                STATUS, SOURCE, LOCALITY, RESOLVED_DT
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prepared_records,
        )
        connection.executemany(
            """
            INSERT INTO rejection_reasons (reject_id, reason_code)
            VALUES (?, ?)
            """,
            prepared_reasons,
        )
        if manage_transaction:
            connection.execute("COMMIT")
    except Exception:
        if manage_transaction:
            connection.execute("ROLLBACK")
        raise

    return {
        "rows_rejected": len(prepared_records),
        "reason_occurrences": len(prepared_reasons),
    }


def get_rejected_records(
    connection: duckdb.DuckDBPyConnection,
    source_file: str,
) -> pd.DataFrame:
    """Retrieve rejected records with one row per reason code."""
    return connection.execute(
        """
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
        """,
        [source_file],
    ).fetchdf()


def reconcile_row_counts(
    rows_read: int,
    rows_loaded: int,
    rows_rejected: int,
) -> dict[str, int | bool]:
    """Check that each source row is either loaded or rejected."""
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
