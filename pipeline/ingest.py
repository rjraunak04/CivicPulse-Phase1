"""Monthly complaint ingestion module for CivicPulse Phase 1.

Loads a single KJSL monthly CSV file into DuckDB (`raw_complaints`,
`rejected_complaints`, and `ingestion_run_log`) while preserving original
source values, maintaining strict row accounting (`rows_read == rows_loaded
+ rows_set_aside`), and preventing duplicate file loads.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


DEFAULT_DB_PATH = Path("data/processed/civicpulse.duckdb")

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


def _fallback_validate_complaints(dataframe: pd.DataFrame) -> dict[str, Any]:
    """Validate KJSL complaint records matching the pipeline.validate contract."""
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame")

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in dataframe.columns
    ]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    working = dataframe.copy(deep=True)
    if working.empty:
        working["_validation_reasons"] = pd.Series(
            index=working.index, dtype="object"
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

    reasons: list[list[str]] = [[] for _ in range(len(working))]

    for field in REQUIRED_FIELDS:
        blank_mask = _is_blank(working[field])
        reason_code = f"MISSING_{field}"
        for position, is_missing in enumerate(blank_mask):
            if is_missing:
                reasons[position].append(reason_code)

    reg_blank = _is_blank(working["REG_DT"])
    reg_dates = _parse_dates(working["REG_DT"])
    for position, is_invalid in enumerate(~reg_blank & reg_dates.isna()):
        if is_invalid:
            reasons[position].append("INVALID_REG_DT")

    close_blank = _is_blank(working["CLOSE_DT"])
    close_dates = _parse_dates(working["CLOSE_DT"])
    for position, is_invalid in enumerate(~close_blank & close_dates.isna()):
        if is_invalid:
            reasons[position].append("INVALID_CLOSE_DT")

    resolved_blank = _is_blank(working["RESOLVED_DT"])
    resolved_dates = _parse_dates(working["RESOLVED_DT"])
    for position, is_invalid in enumerate(~resolved_blank & resolved_dates.isna()):
        if is_invalid:
            reasons[position].append("INVALID_RESOLVED_DT")

    close_before_reg = (
        ~close_blank
        & close_dates.notna()
        & reg_dates.notna()
        & (close_dates < reg_dates)
    )
    for position, is_invalid in enumerate(close_before_reg):
        if is_invalid:
            reasons[position].append("CLOSE_BEFORE_REG")

    rejected_mask = [bool(row_reasons) for row_reasons in reasons]
    working["_validation_reasons"] = reasons

    valid = working.iloc[[not rejected for rejected in rejected_mask]].copy()
    rejected = working.iloc[rejected_mask].copy()

    reason_counts: dict[str, int] = {}
    for row_reasons in reasons:
        for reason_code in row_reasons:
            reason_counts[reason_code] = reason_counts.get(reason_code, 0) + 1

    rows_read = len(working)
    rows_valid = len(valid)
    rows_rejected = len(rejected)

    return {
        "valid": valid,
        "rejected": rejected,
        "summary": {
            "rows_read": rows_read,
            "rows_valid": rows_valid,
            "rows_rejected": rows_rejected,
            "accounting_reconciled": rows_read == rows_valid + rows_rejected,
        },
        "reason_counts": reason_counts,
        "reason_details": {
            code: {"description": REASON_CODES[code], "count": count}
            for code, count in reason_counts.items()
        },
    }


def _get_validator():
    """Return pipeline.validate.validate_complaints when available, else fallback."""
    try:
        from pipeline import validate as validate_module

        validator = getattr(validate_module, "validate_complaints", None)
        if callable(validator):
            return validator
    except ImportError:
        pass
    return _fallback_validate_complaints


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file in chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """Create staging, rejection, and run-log tables if they do not exist."""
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
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rejected_complaints (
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
            reason_codes VARCHAR NOT NULL,
            source_file VARCHAR NOT NULL,
            source_row_num BIGINT NOT NULL,
            loaded_at TIMESTAMP NOT NULL
        )
        """
    )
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
    """Return True if this file name or content hash was already loaded."""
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


def _prepare_staging_frame(
    dataframe: pd.DataFrame,
    source_file: str,
    loaded_at: datetime,
    include_reasons: bool = False,
) -> pd.DataFrame:
    """Select canonical source columns as strings and attach lineage metadata."""
    prepared = pd.DataFrame(index=dataframe.index)
    for column in SOURCE_COLUMNS:
        series = dataframe[column]
        prepared[column] = series.where(series.notna(), None)

    if include_reasons:
        prepared["reason_codes"] = [
            json.dumps(reasons) for reasons in dataframe["_validation_reasons"]
        ]

    prepared["source_file"] = source_file
    prepared["source_row_num"] = dataframe["_source_row_num"].astype("int64")
    prepared["loaded_at"] = loaded_at
    return prepared


def ingest_monthly_file(
    file_path: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
    force: bool = False,
) -> dict[str, Any]:
    """Ingest one monthly KJSL CSV file into DuckDB with run-log accounting.

    Args:
        file_path: Path to the monthly complaint CSV file.
        db_path: Path to the target DuckDB database file.
        force: When True, replace any existing rows from the same source file.

    Returns:
        Run summary dictionary containing run_id, file_name, file_hash,
        rows_read, rows_loaded, rows_set_aside, accounting_reconciled,
        status, execution_time_sec, loaded_at, and reason_counts.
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

        # Read every column as string to preserve raw formatting (dates, phones).
        raw_df = pd.read_csv(
            source_path,
            dtype=str,
            keep_default_na=True,
        )
        missing_source_cols = [
            col for col in SOURCE_COLUMNS if col not in raw_df.columns
        ]
        if missing_source_cols:
            raise ValueError(
                f"Missing expected source columns: {missing_source_cols}"
            )

        raw_df["_source_row_num"] = range(1, len(raw_df) + 1)

        validator = _get_validator()
        validation_result = validator(raw_df[list(SOURCE_COLUMNS)])

        valid_idx = validation_result["valid"].index
        rejected_idx = validation_result["rejected"].index

        valid_with_meta = raw_df.loc[valid_idx].copy()
        rejected_with_meta = raw_df.loc[rejected_idx].copy()
        rejected_with_meta["_validation_reasons"] = validation_result[
            "rejected"
        ]["_validation_reasons"].values

        summary = validation_result["summary"]
        rows_read = int(summary["rows_read"])
        rows_loaded = int(summary["rows_valid"])
        rows_set_aside = int(summary["rows_rejected"])
        accounting_reconciled = rows_read == rows_loaded + rows_set_aside
        if not accounting_reconciled:
            raise RuntimeError(
                f"Row accounting mismatch for {file_name}: "
                f"{rows_read} != {rows_loaded} + {rows_set_aside}"
            )

        valid_frame = _prepare_staging_frame(
            valid_with_meta,
            source_file=file_name,
            loaded_at=loaded_at,
            include_reasons=False,
        )
        rejected_frame = _prepare_staging_frame(
            rejected_with_meta,
            source_file=file_name,
            loaded_at=loaded_at,
            include_reasons=True,
        )

        elapsed = round(time.perf_counter() - started, 4)

        conn.execute("BEGIN TRANSACTION")
        try:
            if force:
                conn.execute(
                    "DELETE FROM raw_complaints WHERE source_file = ?",
                    [file_name],
                )
                conn.execute(
                    "DELETE FROM rejected_complaints WHERE source_file = ?",
                    [file_name],
                )

            if not valid_frame.empty:
                conn.register("valid_staging_df", valid_frame)
                try:
                    conn.execute(
                        "INSERT INTO raw_complaints SELECT * FROM valid_staging_df"
                    )
                finally:
                    conn.unregister("valid_staging_df")

            if not rejected_frame.empty:
                conn.register("rejected_staging_df", rejected_frame)
                try:
                    conn.execute(
                        "INSERT INTO rejected_complaints "
                        "SELECT * FROM rejected_staging_df"
                    )
                finally:
                    conn.unregister("rejected_staging_df")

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
        "reason_counts": validation_result.get("reason_counts", {}),
        "db_path": str(target_db),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Load one monthly KJSL complaint CSV file into DuckDB."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="Path to the monthly complaint CSV file.",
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
    """Format a PII-free human-readable summary of an ingestion run."""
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
