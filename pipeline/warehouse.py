"""Build the CivicPulse analytical warehouse from versioned SQL files."""

from __future__ import annotations

from pathlib import Path

import duckdb

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SQL_DIRECTORY = REPOSITORY_ROOT / "sql"

# Dimensions must be created before facts; daily aggregates follow the fact.
SQL_BUILD_ORDER = (
    "dim_category.sql",
    "dim_zone.sql",
    "dim_date.sql",
    "fact_complaints.sql",
    "daily_complaints.sql",
)


def build_warehouse(db_path: str | Path) -> dict[str, int]:
    """Execute documented SQL files and return row counts for built tables."""
    database_path = Path(db_path)
    if not database_path.is_file():
        raise FileNotFoundError(f"DuckDB database not found: {database_path}")

    missing_files = [
        filename for filename in SQL_BUILD_ORDER
        if not (SQL_DIRECTORY / filename).is_file()
    ]
    if missing_files:
        raise FileNotFoundError(f"Missing warehouse SQL files: {missing_files}")

    counts: dict[str, int] = {}
    with duckdb.connect(str(database_path)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            for filename in SQL_BUILD_ORDER:
                sql_text = (SQL_DIRECTORY / filename).read_text(encoding="utf-8")
                connection.execute(sql_text)

            for table_name in (
                "dim_category", "dim_zone", "dim_date",
                "fact_complaints", "daily_complaints",
            ):
                counts[table_name] = int(
                    connection.execute(
                        f"SELECT COUNT(*) FROM {table_name}"
                    ).fetchone()[0]
                )
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise

    return counts
