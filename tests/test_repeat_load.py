
import duckdb
import pandas as pd

from pipeline.ingest import ingest_monthly_file


def test_repeat_month_load(tmp_path):
    """
    Verify that loading the same monthly CSV twice does not
    insert duplicate records or change rejection counts.
    """

    # Create temporary CSV and DuckDB paths
    csv_path = tmp_path / "KJSL_complaints_2026_01.csv"
    db_path = tmp_path / "test_civicpulse.duckdb"

    # Prepare sample complaint records
    data = pd.DataFrame({
        "COMP_NO": ["TEST001", "TEST002", "TEST003"],
        "REG_DT": [
            "05-12-2025",
            "06-12-2025",
            "07-12-2025",
        ],
        "CLOSE_DT": ["", "", ""],
        "COMP_TYPE": ["NO WATER", "LEAKAGE", "NO WATER"],
        "ZONE": ["ZONE 3", "ZONE 6", "ZONE 7"],
        "STATUS": ["OPEN", "OPEN", "CLOSED"],
        "SOURCE": ["PHONE", "ONLINE", "PHONE"],
        "CONSUMER": [
            "Test User 1",
            "Test User 2",
            "Test User 3",
        ],
        "MOBILE": [
            "9000000001",
            "9000000002",
            "9000000003",
        ],
        "LOCALITY": ["Area 1", "Area 2", "Area 3"],
        "RESOLVED_DT": ["", "", ""],
    })

    # Write sample data to CSV
    data.to_csv(csv_path, index=False)
    csv_row_count = len(data)

    # --------------------------------------------------
    # FIRST LOAD
    # --------------------------------------------------
    first_result = ingest_monthly_file(csv_path, db_path)

    # --------------------------------------------------
    # SECOND LOAD - Same file again
    # --------------------------------------------------
    second_result = ingest_monthly_file(csv_path, db_path)

    # --------------------------------------------------
    # VERIFY FINAL DATABASE COUNTS
    # --------------------------------------------------
    with duckdb.connect(str(db_path)) as conn:

        raw_count = conn.execute(
            "SELECT COUNT(*) FROM raw_complaints"
        ).fetchone()[0]

        rejected_count = conn.execute(
            "SELECT COUNT(*) FROM rejected_records"
        ).fetchone()[0]

        reason_count = conn.execute(
            "SELECT COUNT(*) FROM rejection_reasons"
        ).fetchone()[0]

        run_count = conn.execute(
            "SELECT COUNT(*) FROM ingestion_run_log"
        ).fetchone()[0]

    # --------------------------------------------------
    # FIRST LOAD ASSERTIONS
    # --------------------------------------------------
    assert csv_row_count == 3

    assert first_result["status"] == "LOADED"
    assert first_result["rows_read"] == 3
    assert first_result["rows_loaded"] == 3
    assert first_result["rows_set_aside"] == 0
    assert first_result["accounting_reconciled"] is True

    # --------------------------------------------------
    # SECOND LOAD ASSERTIONS
    # --------------------------------------------------
    assert second_result["status"] == "SKIPPED_DUPLICATE"
    assert second_result["rows_read"] == 0
    assert second_result["rows_loaded"] == 0
    assert second_result["rows_set_aside"] == 0
    assert second_result["accounting_reconciled"] is True

    # --------------------------------------------------
    # DATABASE INTEGRITY ASSERTIONS
    # --------------------------------------------------
    assert raw_count == 3
    assert rejected_count == 0
    assert reason_count == 0

    # Both attempts should be recorded in the run log
    assert run_count == 2
