from pathlib import Path

import duckdb
import pandas as pd

from dashboard.data import (
    compute_kpis,
    filter_complaints,
    normalize_complaints,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQL_PATH = PROJECT_ROOT / "sql" / "review_figures.sql"
DOC_PATH = PROJECT_ROOT / "docs" / "review_figures.md"


def _load_stored_queries() -> list[str]:
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    return [stmt.strip() for stmt in sql_text.split(";") if stmt.strip()]


def test_review_figures_files_and_query_count():
    queries = _load_stored_queries()
    doc_text = DOC_PATH.read_text(encoding="utf-8")

    assert len(queries) == 3
    assert "26,479" in doc_text
    assert "2,652" in doc_text
    assert "40.0 hrs" in doc_text


def test_stored_queries_match_dashboard_kpis(tmp_path: Path):
    sample_df = pd.DataFrame(
        [
            {
                "COMP_NO": "KJ001",
                "REG_DT": "14/11/25 05:14 PM",
                "CLOSE_DT": "17/11/25 09:14 PM",  # -3d = 14/11 09:14 PM -> 4h
                "RESOLVED_DT": None,
                "COMP_TYPE": "LEAKAGE",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ002",
                "REG_DT": "2026-04-15T10:00:00",
                "CLOSE_DT": "2026-04-19T10:00:00",
                "RESOLVED_DT": "2026-04-16T10:00:00",  # Apr+: uses RESOLVED_DT -> 24h
                "COMP_TYPE": "NO WATER",
                "ZONE": "ZONE 2",
                "STATUS": "resolved",
                "SOURCE": "PHONE",
            },
            {
                "COMP_NO": "KJ003",
                "REG_DT": "16-11-2025 08:00",
                "CLOSE_DT": None,
                "RESOLVED_DT": None,
                "COMP_TYPE": "LOW PR.",
                "ZONE": "ZONE 3",
                "STATUS": "open",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ004",
                "REG_DT": "17-11-2025 09:00",
                "CLOSE_DT": None,
                "RESOLVED_DT": None,
                "COMP_TYPE": "SEWER OVERFLOW",
                "ZONE": "ZONE 4",
                "STATUS": "in progress",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ005",
                "REG_DT": "18-11-2025 09:00",
                "CLOSE_DT": "21-11-2025 11:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "TEST",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ006",
                "REG_DT": "19-11-2025 09:00",
                "CLOSE_DT": "22-11-2025 10:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "BILLING",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ007",
                "REG_DT": "20-11-2025 09:00",
                "CLOSE_DT": "23-11-2025 10:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "TANKER REQUEST",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
            },
        ]
    )

    db_path = tmp_path / "review_test.duckdb"
    with duckdb.connect(str(db_path)) as conn:
        conn.register("seed_df", sample_df)
        conn.execute("CREATE TABLE raw_complaints AS SELECT * FROM seed_df")
        conn.unregister("seed_df")

        queries = _load_stored_queries()
        sql_results = [conn.execute(q).fetchone()[0] for q in queries]

    kpis = compute_kpis(filter_complaints(normalize_complaints(sample_df)))
    assert sql_results[0] == kpis["registered_complaints"] == 4
    assert sql_results[1] == kpis["open_backlog"] == 2
    assert sql_results[2] == round(kpis["median_resolution_hours"], 1) == 14.0
