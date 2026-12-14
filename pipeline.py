"""
CivicPulse Phase 1 - Pipeline Entry Point

Loads a monthly KJSL complaint CSV file into DuckDB when ``--file`` is
provided, or exits cleanly with usage info when run without arguments.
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
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.file:
        print("CivicPulse Phase 1 pipeline started successfully.")
        print("No --file specified; pass --file <path-to-monthly.csv> to ingest.")
        return 0

    from pipeline.ingest import format_run_summary, ingest_monthly_file

    result = ingest_monthly_file(
        file_path=Path(args.file),
        db_path=Path(args.db),
        force=args.force,
    )
    print(format_run_summary(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
