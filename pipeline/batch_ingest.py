
"""Deterministic 12-month complaint ingestion orchestration."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import duckdb

from pipeline.ingest import DEFAULT_DB_PATH, ingest_monthly_file

EXPECTED_MONTHS = 12

ACCEPTED_STATUSES = {"LOADED", "SKIPPED_DUPLICATE"}


def discover_monthly_files(input_dir: str | Path) -> list[Path]:
    """Discover and validate exactly twelve monthly CSV files."""
    directory = Path(input_dir)

    if not directory.is_dir():
        raise FileNotFoundError(
            f"Input directory not found: {directory}"
        )

    files = sorted(
        directory.glob("*.csv"),
        key=lambda path: path.name,
    )

    if len(files) != EXPECTED_MONTHS:
        raise ValueError(
            f"Expected exactly {EXPECTED_MONTHS} monthly CSV files; "
            f"found {len(files)} in {directory}"
        )

    if len({path.name for path in files}) != EXPECTED_MONTHS:
        raise ValueError("Duplicate monthly filenames detected")

    return files


def audit_duplicate_complaint_ids(
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Report duplicate complaint IDs without deleting records."""
    with duckdb.connect(str(db_path), read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT
                COMP_NO,
                COUNT(*) AS record_count,
                COUNT(DISTINCT COALESCE(REG_DT, ''))
                    AS registration_versions,
                COUNT(DISTINCT COALESCE(STATUS, ''))
                    AS status_versions,
                COUNT(DISTINCT COALESCE(ZONE, ''))
                    AS zone_versions,
                COUNT(DISTINCT COALESCE(COMP_TYPE, ''))
                    AS category_versions
            FROM raw_complaints
            GROUP BY COMP_NO
            HAVING COUNT(*) > 1
            ORDER BY COMP_NO
            """
        ).fetchall()

    return [
        {
            "complaint_id": row[0],
            "record_count": row[1],
            "conflicting_registration_dates": row[2],
            "conflicting_statuses": row[3],
            "conflicting_zones": row[4],
            "conflicting_categories": row[5],
        }
        for row in rows
    ]


def run_batch_ingestion(
    input_dir: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
    reverse: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Load twelve monthly files in forward or reverse order."""
    files = discover_monthly_files(input_dir)

    if reverse:
        files.reverse()

    results = [
        ingest_monthly_file(
            file_path,
            db_path=db_path,
            force=force,
        )
        for file_path in files
    ]

    unexpected = [
        result
        for result in results
        if result["status"] not in ACCEPTED_STATUSES
    ]

    if unexpected:
        raise RuntimeError(
            f"Unexpected monthly ingestion statuses: "
            f"{[item['status'] for item in unexpected]}"
        )

    successful = [
        result
        for result in results
        if result["status"] == "LOADED"
    ]

    skipped = [
        result
        for result in results
        if result["status"] == "SKIPPED_DUPLICATE"
    ]

    if len(successful) + len(skipped) != EXPECTED_MONTHS:
        raise RuntimeError(
            "Every monthly file must be loaded or safely skipped"
        )

    with duckdb.connect(str(db_path), read_only=True) as conn:
        log_rows = conn.execute(
            """
            SELECT
                file_name,
                COUNT(*) AS successful_runs
            FROM ingestion_run_log
            WHERE status = 'LOADED'
            GROUP BY file_name
            ORDER BY file_name
            """
        ).fetchall()

        total_rows = conn.execute(
            "SELECT COUNT(*) FROM raw_complaints"
        ).fetchone()[0]

    if len(log_rows) != EXPECTED_MONTHS:
        raise RuntimeError(
            "Expected exactly twelve distinct successful monthly loads"
        )

    if any(count != 1 for _, count in log_rows):
        raise RuntimeError(
            "Each monthly file must have exactly one successful run-log entry"
        )

    return {
        "months_loaded": len(successful),
        "months_skipped": len(skipped),
        "rows_loaded": sum(
            result["rows_loaded"] for result in successful
        ),
        "final_raw_rows": total_rows,
        "load_order": [path.name for path in files],
        "run_log": [
            {
                "file_name": file_name,
                "successful_runs": count,
            }
            for file_name, count in log_rows
        ],
        "duplicate_complaint_ids": audit_duplicate_complaint_ids(
            db_path
        ),
    }


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(
        description="Ingest all twelve monthly KJSL complaint files."
    )

    parser.add_argument(
        "--input-dir",
        default="data/raw",
        help="Directory containing twelve monthly CSV files.",
    )

    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help="Local DuckDB database path.",
    )

    parser.add_argument(
        "--reverse",
        action="store_true",
        help="Load monthly files in reverse filename order.",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force replacement of previously loaded monthly files.",
    )

    args = parser.parse_args()

    result = run_batch_ingestion(
        input_dir=args.input_dir,
        db_path=args.db,
        reverse=args.reverse,
        force=args.force,
    )

    print(f"Months loaded: {result['months_loaded']}")
    print(f"Months skipped: {result['months_skipped']}")
    print(f"Rows loaded: {result['rows_loaded']}")
    print(f"Final raw rows: {result['final_raw_rows']}")
    print(
        "Duplicate complaint IDs: "
        f"{len(result['duplicate_complaint_ids'])}"
    )
    print(f"Load order: {result['load_order']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
