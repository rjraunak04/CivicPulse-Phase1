
import duckdb
import pandas as pd

from pipeline.ingest import ingest_monthly_file


def test_repeat_month_load(tmp_path):

    # Create a temporary CSV file
    csv_path = tmp_path / "KJSL_complaints_2026_01.csv"
    db_path = tmp_path / "test_civicpulse.duckdb"

    data = pd.DataFrame({
        "COMP_NO": ["TEST001", "TEST002","TEST003"],
        "REG_DT": ["05-12-2025", "06-12-2025","07-12-2025"],
        "CLOSE_DT": ["", "",""],
        "COMP_TYPE": ["NO WATER", "LEAKAGE","NO WATER"],
        "ZONE": ["ZONE 3", "ZONE 6","ZONE 7"],
        "STATUS": ["OPEN", "OPEN","CLOSED"],
        "SOURCE": ["PHONE", "ONLINE","PHONE"],
        "CONSUMER": ["Test User 1", "Test User 2","Test User 3"],
        "MOBILE": ["9000000001", "9000000002","9000000003"],
        "LOCALITY": ["Area 1", "Area 2","Area 3"],
        "RESOLVED_DT": ["", "",""],
    })

    data.to_csv(csv_path, index=False)
    csv_row_count = len(pd.read_csv(csv_path))
    print("\nActual CSV rows:", csv_row_count)

    # FIRST LOAD
    first_result = ingest_monthly_file(csv_path, db_path)

    with duckdb.connect(str(db_path)) as conn:
        first_count = conn.execute(
            "SELECT COUNT(*) FROM raw_complaints"
        ).fetchone()[0]

    # SECOND LOAD - Same file again
    second_result = ingest_monthly_file(csv_path, db_path)

    with duckdb.connect(str(db_path)) as conn:
        second_count = conn.execute(
            "SELECT COUNT(*) FROM raw_complaints"
        ).fetchone()[0]

    # Print both load results
    for number, result in [
        ("FIRST LOAD", first_result),
        ("SECOND LOAD", second_result)
    ]:
        print(f"\n========== {number} ==========")
        print("Status:", result["status"])
        print("Rows read:", result["rows_read"])
        print("Rows loaded:", result["rows_loaded"])
        print("Rows set aside:", result["rows_set_aside"])
        print("Accounting reconciled:", result["accounting_reconciled"])

    print("\n========== FINAL DATABASE ==========")
    print("First load row count:", first_count)
    print("Second load row count:", second_count)

    # ASSERTIONS
    assert first_result["status"] == "LOADED"

    assert second_result["status"] == "SKIPPED_DUPLICATE"
    assert second_result["rows_read"] == 0
    assert second_result["rows_loaded"] == 0
    assert second_result["rows_set_aside"] == 0
    assert second_result["accounting_reconciled"] is True

    assert first_count == second_count
    assert first_count == 3
