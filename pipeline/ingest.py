"""Monthly complaint ingestion module for CivicPulse Phase 1.

Loads one KJSL monthly CSV into DuckDB. Valid rows are stored in
``raw_complaints``; rejected rows and their reason codes are stored through
``pipeline.rejects``. Every successful run is recorded in
``ingestion_run_log`` and must satisfy rows_read = rows_loaded + rows_set_aside.

The source CSV is read as strings to preserve its original values. The raw
complaints table retains the source columns, including CONSUMER and MOBILE;
those PII fields are deliberately excluded from rejected_records.
"""

from __future__ import annotations

import argparse
import hashlib
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from pipeline.rejects import create_rejects_tables, persist_rejections
from pipeline.validate import validate_complaints

DEFAULT_DB_PATH = Path("data/processed/civicpulse.duckdb")

# Preserve the full source record in the restricted raw table. The rejects
# module independently selects only its non-PII SOURCE_COLUMNS.
SOURCE_COLUMNS = (
    "COMP_NO",
    "REG_DT",
    "CLOSE_DT",
    "COMP_TYPE",
    "ZONE",
    "STATUS",
    "SOURCE",
    "CONSUMER",
    "MOBILE",
    "LOCALITY",
    "RESOLVED_DT",
)


# Physical CSV line numbering includes the header: first data row is line 2.
FIRST_DATA_CSV_LINE = 2


def compute_file_sha256(file_path: Path) -> str:
    """Compute the SHA-256 digest of a file in chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """Create raw, rejects, and ingestion run-log tables if absent."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS raw_complaints (
            COMP_NO VARCHAR,
            REG_DT VARCHAR,
            CLOSE_DT VARCHAR,
            COMP_TYPE VARCHAR,
            ZONE VARCHAR,
            STATUS VARCHAR,
            SOURCE VARCHAR,
            CONSUMER VARCHAR,
            MOBILE VARCHAR,
            LOCALITY VARCHAR,
            RESOLVED_DT VARCHAR,
            source_file VARCHAR NOT NULL,
            source_row_num BIGINT NOT NULL,
            loaded_at TIMESTAMP NOT NULL
        )
        """
    )

    create_rejects_tables(conn)

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ingestion_run_log (
            run_id VARCHAR PRIMARY KEY,
            file_name VARCHAR NOT NULL,
            file_hash VARCHAR NOT NULL,
            rows_read BIGINT NOT NULL,
            rows_loaded BIGINT NOT NULL,
            rows_set_aside BIGINT NOT NULL,
            accounting_reconciled BOOLEAN NOT NULL,
            status VARCHAR NOT NULL,
            execution_time_sec DOUBLE NOT NULL,
            loaded_at TIMESTAMP NOT NULL
        )
        """
    )


def _is_already_loaded(
    conn: duckdb.DuckDBPyConnection,
    file_name: str,
    file_hash: str,
) -> bool:
    """Return True if this filename or content hash was already loaded."""
    row = conn.execute(
        """
        SELECT 1
        FROM ingestion_run_log
        WHERE status = 'LOADED'
          AND (file_hash = ? OR file_name = ?)
        LIMIT 1
        """,
        [file_hash, file_name],
    ).fetchone()
    return row is not None


def _prepare_valid_frame(
    dataframe: pd.DataFrame,
    source_file: str,
    loaded_at: datetime,
) -> pd.DataFrame:
    """Prepare valid source rows for insertion into raw_complaints."""
    prepared = dataframe.loc[:, list(SOURCE_COLUMNS)].copy()
    for column in SOURCE_COLUMNS:
        prepared[column] = prepared[column].where(
            prepared[column].notna(), None
        )
    prepared["source_file"] = source_file
    prepared["source_row_num"] = dataframe["_source_row_num"].astype("int64")
    prepared["loaded_at"] = loaded_at
    return prepared


def _delete_previous_file_rows(
    conn: duckdb.DuckDBPyConnection,
    file_name: str,
) -> None:
    """Delete a prior file load, including its normalized rejection reasons."""
    conn.execute(
        """
        DELETE FROM rejection_reasons
        WHERE reject_id IN (
            SELECT reject_id
            FROM rejected_records
            WHERE source_file = ?
        )
        """,
        [file_name],
    )
    conn.execute(
        "DELETE FROM rejected_records WHERE source_file = ?", [file_name]
    )
    conn.execute("DELETE FROM raw_complaints WHERE source_file = ?", [file_name])


def ingest_monthly_file(
    file_path: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
    force: bool = False,
) -> dict[str, Any]:
    """Ingest one monthly CSV and persist valid/rejected rows atomically.

    ``force=True`` replaces previously loaded rows for the same filename.
    The raw table retains source columns; the rejects module excludes PII.
    """
    started = time.perf_counter()
    source_path = Path(file_path)
    if not source_path.is_file():
        raise FileNotFoundError(f"Monthly file not found: {source_path}")

    target_db = Path(db_path)
    target_db.parent.mkdir(parents=True, exist_ok=True)

    file_name = source_path.name
    file_hash = compute_file_sha256(source_path)
    run_id = str(uuid.uuid4())
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)

    # Read as strings to preserve date formatting and leading zeroes in phones.
    raw_df = pd.read_csv(source_path, dtype=str, keep_default_na=True)
    missing_columns = [column for column in SOURCE_COLUMNS if column not in raw_df]
    if missing_columns:
        raise ValueError(f"Missing expected source columns: {missing_columns}")

    # Header is physical CSV line 1; first data row is physical line 2.
    raw_df["_source_row_num"] = range(
        FIRST_DATA_CSV_LINE, FIRST_DATA_CSV_LINE + len(raw_df)
    )

    # Use exactly one authoritative validator; no fallback implementation.
    validation_result = validate_complaints(raw_df.loc[:, list(SOURCE_COLUMNS)])
    valid_rows = validation_result["valid"].copy()
    rejected_rows = validation_result["rejected"].copy()

    valid_with_meta = raw_df.loc[valid_rows.index].copy()
    rejected_with_meta = raw_df.loc[rejected_rows.index].copy()
    rejected_with_meta["_validation_reasons"] = rejected_rows[
        "_validation_reasons"
    ].tolist()

    summary = validation_result["summary"]
    rows_read = int(summary["rows_read"])
    rows_loaded = int(summary["rows_valid"])
    rows_set_aside = int(summary["rows_rejected"])
    accounting_reconciled = (
        rows_read == rows_loaded + rows_set_aside
        and bool(summary.get("accounting_reconciled", False))
    )
    if not accounting_reconciled:
        raise RuntimeError(
            f"Row accounting mismatch for {file_name}: "
            f"{rows_read} != {rows_loaded} + {rows_set_aside}"
        )

    valid_frame = _prepare_valid_frame(valid_with_meta, file_name, loaded_at)
    reason_counts = validation_result.get("reason_counts", {})

    with duckdb.connect(str(target_db)) as conn:
        ensure_tables(conn)

        if not force and _is_already_loaded(conn, file_name, file_hash):
            elapsed = round(time.perf_counter() - started, 4)
            conn.execute(
                """
                INSERT INTO ingestion_run_log (
                    run_id, file_name, file_hash, rows_read, rows_loaded,
                    rows_set_aside, accounting_reconciled, status,
                    execution_time_sec, loaded_at
                )
                VALUES (?, ?, ?, 0, 0, 0, TRUE, 'SKIPPED_DUPLICATE', ?, ?)
                """,
                [run_id, file_name, file_hash, elapsed, loaded_at],
            )
            return {
                "run_id": run_id,
                "file_name": file_name,
                "file_hash": file_hash,
                "rows_read": 0,
                "rows_loaded": 0,
                "rows_set_aside": 0,
                "accounting_reconciled": True,
                "status": "SKIPPED_DUPLICATE",
                "execution_time_sec": elapsed,
                "loaded_at": loaded_at.isoformat(),
                "reason_counts": {},
                "db_path": str(target_db),
            }

        elapsed = round(time.perf_counter() - started, 4)
        conn.execute("BEGIN TRANSACTION")
        try:
            if force:
                _delete_previous_file_rows(conn, file_name)

            if not valid_frame.empty:
                conn.register("valid_staging_df", valid_frame)
                try:
                    conn.execute(
                        "INSERT INTO raw_complaints SELECT * FROM valid_staging_df"
                    )
                finally:
                    conn.unregister("valid_staging_df")

            # persist_rejections participates in this transaction; it must not
            # begin/commit/rollback a nested transaction.
            persist_rejections(
                connection=conn,
                rejected=rejected_with_meta,
                source_file=file_name,
                source_row_numbers=rejected_with_meta[
                    "_source_row_num"
                ].astype(int).tolist(),
                validation_run_id=run_id,
                manage_transaction=False,
            )

            conn.execute(
                """
                INSERT INTO ingestion_run_log (
                    run_id, file_name, file_hash, rows_read, rows_loaded,
                    rows_set_aside, accounting_reconciled, status,
                    execution_time_sec, loaded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'LOADED', ?, ?)
                """,
                [
                    run_id,
                    file_name,
                    file_hash,
                    rows_read,
                    rows_loaded,
                    rows_set_aside,
                    accounting_reconciled,
                    elapsed,
                    loaded_at,
                ],
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    return {
        "run_id": run_id,
        "file_name": file_name,
        "file_hash": file_hash,
        "rows_read": rows_read,
        "rows_loaded": rows_loaded,
        "rows_set_aside": rows_set_aside,
        "accounting_reconciled": accounting_reconciled,
        "status": "LOADED",
        "execution_time_sec": elapsed,
        "loaded_at": loaded_at.isoformat(),
        "reason_counts": reason_counts,
        "db_path": str(target_db),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Load one monthly KJSL complaint CSV file into DuckDB."
    )
    parser.add_argument(
        "--file", required=True, help="Path to a monthly complaint CSV file."
    )
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help=f"Path to DuckDB database (default: {DEFAULT_DB_PATH}).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace existing rows for this source file if already loaded.",
    )
    return parser


def format_run_summary(result: dict[str, Any]) -> str:
    """Format a PII-free human-readable ingestion summary."""
    lines = [
        f"File: {result['file_name']}",
        f"Status: {result['status']}",
        f"Rows read: {result['rows_read']}",
        f"Rows loaded: {result['rows_loaded']}",
        f"Rows set aside: {result['rows_set_aside']}",
        f"Accounting reconciled: {result['accounting_reconciled']}",
        f"Execution time (s): {result['execution_time_sec']}",
        f"DuckDB path: {result['db_path']}",
    ]
    if result.get("reason_counts"):
        lines.append(f"Rejection reason counts: {result['reason_counts']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    result = ingest_monthly_file(
        file_path=args.file,
        db_path=args.db,
        force=args.force,
    )
    print(format_run_summary(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
