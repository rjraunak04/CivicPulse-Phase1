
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
            UNIQUE (
                source_file,
                source_row_number,
                validation_run_id
            )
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


def _validate_row_numbers(
    source_row_numbers: Sequence[int],
    expected_length: int,
) -> list[int]:
    """Validate and normalize physical CSV row numbers."""

    if len(source_row_numbers) != expected_length:
        raise ValueError(
            "source_row_numbers length must match rejected rows"
        )

    row_numbers: list[int] = []

    for number in source_row_numbers:

        if isinstance(number, bool):
            raise TypeError(
                "Source row numbers must be integers"
            )

        try:
            converted = int(number)
        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError(
                "Source row numbers must be integers"
            ) from exc

        if converted != number:
            raise TypeError(
                "Source row numbers must be integers"
            )

        if converted < 1:
            raise ValueError(
                "Source row numbers must be positive"
            )

        row_numbers.append(converted)

    if len(set(row_numbers)) != len(row_numbers):
        raise ValueError(
            "Source row numbers must be unique"
        )

    return row_numbers


def persist_rejections(
    connection: duckdb.DuckDBPyConnection,
    rejected: pd.DataFrame,
    source_file: str,
    source_row_numbers: Sequence[int],
    validation_run_id: str | None = None,
    manage_transaction: bool = True,
) -> dict[str, int]:
    """Persist rejected rows and their reason codes.

    manage_transaction=True:
        This function owns its transaction.

    manage_transaction=False:
        The caller owns the transaction. This mode is intended
        for use inside the monthly ingestion pipeline.

    CONSUMER and MOBILE are deliberately excluded.
    """

    if not isinstance(rejected, pd.DataFrame):
        raise TypeError(
            "rejected must be a pandas DataFrame"
        )

    if not isinstance(source_file, str) or not source_file.strip():
        raise ValueError(
            "source_file must be a non-empty string"
        )

    if REASON_COLUMN not in rejected.columns:
        raise ValueError(
            f"Missing required column: {REASON_COLUMN}"
        )

    missing = [
        column
        for column in SOURCE_COLUMNS
        if column not in rejected.columns
    ]

    if missing:
        raise ValueError(
            f"Missing source columns: {missing}"
        )

    create_rejects_tables(connection)

    row_numbers = _validate_row_numbers(
        source_row_numbers,
        len(rejected),
    )

    if rejected.empty:
        return {
            "rows_rejected": 0,
            "reason_occurrences": 0,
        }

    prepared_records = []
    prepared_reasons = []

    timestamp = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    for position, (_, row) in enumerate(
        rejected.iterrows()
    ):

        reasons = row[REASON_COLUMN]

        if not isinstance(reasons, (list, tuple)) or not reasons:
            raise ValueError(
                f"Rejected row at position {position} "
                "has no reason codes"
            )

        if any(
            not isinstance(code, str) or not code.strip()
            for code in reasons
        ):
            raise ValueError(
                "Reason codes must be non-empty strings"
            )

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

        # Preserve order while removing duplicate reason codes.
        unique_reasons = dict.fromkeys(reasons)

        for reason_code in unique_reasons:
            prepared_reasons.append(
                (reject_id, reason_code)
            )

    transaction_started = False

    try:
        if manage_transaction:
            connection.execute("BEGIN TRANSACTION")
            transaction_started = True

        connection.executemany(
            """
            INSERT INTO rejected_records (
                reject_id,
                source_file,
                source_row_number,
                validation_run_id,
                rejected_at,
                COMP_NO,
                REG_DT,
                CLOSE_DT,
                COMP_TYPE,
                ZONE,
                STATUS,
                SOURCE,
                LOCALITY,
                RESOLVED_DT
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            prepared_records,
        )

        connection.executemany(
            """
            INSERT INTO rejection_reasons (
                reject_id,
                reason_code
            )
            VALUES (?, ?)
            """,
            prepared_reasons,
        )

        if manage_transaction:
            connection.execute("COMMIT")
            transaction_started = False

    except Exception:
        if transaction_started:
            try:
                connection.execute("ROLLBACK")
            except duckdb.Error:
                pass

        raise

    return {
        "rows_rejected": len(prepared_records),
        "reason_occurrences": len(prepared_reasons),
    }


def get_rejected_records(
    connection: duckdb.DuckDBPyConnection,
    source_file: str,
) -> pd.DataFrame:
    """Retrieve rejected records with their reason codes.

    LEFT JOIN ensures that rejected records remain visible
    even if a reason mapping is unexpectedly missing.
    """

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

        LEFT JOIN rejection_reasons AS rr
            ON r.reject_id = rr.reject_id

        WHERE r.source_file = ?

        ORDER BY
            r.source_row_number,
            rr.reason_code
        """,
        [source_file],
    ).fetchdf()


def reconcile_row_counts(
    rows_read: int,
    rows_loaded: int,
    rows_rejected: int,
) -> dict[str, int | bool]:
    """Check that every source row is loaded or rejected."""

    counts = {
        "rows_read": rows_read,
        "rows_loaded": rows_loaded,
        "rows_rejected": rows_rejected,
    }

    for name, value in counts.items():

        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(
                f"{name} must be an integer"
            )

        if value < 0:
            raise ValueError(
                f"{name} cannot be negative"
            )

    unaccounted_rows = (
        rows_read - rows_loaded - rows_rejected
    )

    reconciled = unaccounted_rows == 0

    return {
        **counts,
        "accounting_reconciled": reconciled,
        "unaccounted_rows": unaccounted_rows,
    }
