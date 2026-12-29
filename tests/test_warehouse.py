from __future__ import annotations

import duckdb
import pandas as pd

from pipeline.warehouse import build_warehouse


SOURCE_COLUMNS = [
    "COMP_NO", "REG_DT", "CLOSE_DT", "COMP_TYPE", "ZONE", "STATUS",
    "SOURCE", "CONSUMER", "MOBILE", "LOCALITY", "RESOLVED_DT",
    "source_file", "source_row_num", "loaded_at",
]


def test_build_warehouse_creates_dimensions_fact_and_daily_tables(tmp_path):
    db_path = tmp_path / "warehouse.duckdb"
    records = [
        ["C-001", "01-11-2025", "02-11-2025", "NO WATER", "ZONE 1", "CLOSED",
         "PHONE", None, None, "AREA A", "02-11-2025", "nov.csv", 2, "2025-11-03"],
        ["C-002", "01-11-2025", "", "LEAKAGE", "ZONE 2", "OPEN",
         "APP", None, None, "AREA B", "", "nov.csv", 3, "2025-11-03"],
        ["C-001", "01-11-2025", "02-11-2025", "NO WATER", "ZONE 1", "CLOSED",
         "APP", None, None, "AREA A", "02-11-2025", "nov.csv", 4, "2025-11-03"],
        ["C-003", "03-11-2025", "", "TEST", "ZONE 1", "CLOSED",
         "PHONE", None, None, "AREA C", "", "nov.csv", 5, "2025-11-03"],
    ]
    frame = pd.DataFrame(records, columns=SOURCE_COLUMNS)
    with duckdb.connect(str(db_path)) as connection:
        connection.register("fixture", frame)
        connection.execute("CREATE TABLE raw_complaints AS SELECT * FROM fixture")
        connection.unregister("fixture")

    counts = build_warehouse(db_path)

    assert counts["dim_category"] == 2
    assert counts["dim_zone"] == 2
    assert counts["dim_date"] == 2
    assert counts["fact_complaints"] == 3
    assert counts["daily_complaints"] == 2

    with duckdb.connect(str(db_path), read_only=True) as connection:
        duplicate_ref_count = connection.execute(
            "SELECT COUNT(*) FROM fact_complaints WHERE comp_no = 'C-001'"
        ).fetchone()[0]
        test_category_count = connection.execute(
            "SELECT COUNT(*) FROM fact_complaints WHERE comp_no = 'C-003'"
        ).fetchone()[0]
        daily_total = connection.execute(
            "SELECT SUM(registered_record_count) FROM daily_complaints"
        ).fetchone()[0]

    assert duplicate_ref_count == 2
    assert test_category_count == 0
    assert daily_total == 3
