"""
CivicPulse Phase 1 - Pipeline Entry Point

Loads a monthly KJSL complaint CSV file into DuckDB and rebuilds the
analytical warehouse from the documented SQL files.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CivicPulse Phase 1 data pipeline CLI."
    )
    parser.add_argument(
        "--file",
        help="Path to a monthly KJSL complaint CSV file to load into DuckDB.",
    )
    parser.add_argument(
        "--db",
        default="data/processed/civicpulse.duckdb",
        help="Path to the target DuckDB database file.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace existing rows for this source file if already loaded.",
    )
    parser.add_argument(
        "--warehouse-only",
        action="store_true",
        help="Rebuild analytical tables from data already in DuckDB.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.file and not args.warehouse_only:
        print("CivicPulse Phase 1 pipeline started successfully.")
        print("Pass --file <monthly.csv> to ingest, or --warehouse-only to rebuild SQL tables.")
        return 0

    if args.file:
        from pipeline.ingest import format_run_summary, ingest_monthly_file

        result = ingest_monthly_file(
            file_path=Path(args.file),
            db_path=Path(args.db),
            force=args.force,
        )
        print(format_run_summary(result))

    from pipeline.warehouse import build_warehouse

    counts = build_warehouse(Path(args.db))
    print("Warehouse tables rebuilt successfully:")
    for table_name, row_count in counts.items():
        print(f"  {table_name}: {row_count:,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
