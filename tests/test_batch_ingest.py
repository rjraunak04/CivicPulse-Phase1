import duckdb
import pandas as pd
import pytest

from pipeline.batch_ingest import (
    audit_duplicate_complaint_ids,
    discover_monthly_files,
    run_batch_ingestion,
)

COLUMNS = [
    "COMP_NO", "REG_DT", "CLOSE_DT", "COMP_TYPE", "ZONE",
    "STATUS", "SOURCE", "CONSUMER", "MOBILE", "LOCALITY",
    "RESOLVED_DT",
]


def make_monthly_files(directory, duplicate_id=False):
    directory.mkdir(parents=True, exist_ok=True)

    for month in range(1, 13):
        complaint_id = (
            "KJ-DUPLICATE" if duplicate_id and month == 12
            else f"KJ-{month:04d}"
        )

        row = {
            "COMP_NO": complaint_id,
            "REG_DT": f"{month:02d}-11-2025 09:00",
            "CLOSE_DT": "",
            "COMP_TYPE": "LEAKAGE",
            "ZONE": "ZONE 1",
            "STATUS": "OPEN",
            "SOURCE": "APP",
            "CONSUMER": "Synthetic Consumer",
            "MOBILE": "0000000000",
            "LOCALITY": "Synthetic Locality",
            "RESOLVED_DT": "",
        }

        if duplicate_id and month == 1:
            row["COMP_NO"] = "KJ-DUPLICATE"

        pd.DataFrame([row], columns=COLUMNS).to_csv(
            directory / f"KJSL_2025_{month:02d}.csv",
            index=False,
        )


def test_discovers_exactly_twelve_months(tmp_path):
    raw = tmp_path / "raw"
    make_monthly_files(raw)

    files = discover_monthly_files(raw)

    assert len(files) == 12
    assert files[0].name == "KJSL_2025_01.csv"
    assert files[-1].name == "KJSL_2025_12.csv"


def test_rejects_incomplete_monthly_dataset(tmp_path):
    raw = tmp_path / "raw"
    make_monthly_files(raw)
    (raw / "KJSL_2025_12.csv").unlink()

    with pytest.raises(ValueError, match="Expected exactly 12"):
        discover_monthly_files(raw)


def test_forward_and_reverse_loads_have_same_records(tmp_path):
    forward_raw = tmp_path / "forward"
    reverse_raw = tmp_path / "reverse"

    make_monthly_files(forward_raw)
    make_monthly_files(reverse_raw)

    forward_db = tmp_path / "forward.duckdb"
    reverse_db = tmp_path / "reverse.duckdb"

    forward = run_batch_ingestion(forward_raw, forward_db)
    reverse = run_batch_ingestion(
        reverse_raw, reverse_db, reverse=True
    )

    assert forward["months_loaded"] == 12
    assert reverse["months_loaded"] == 12
    assert forward["final_raw_rows"] == reverse["final_raw_rows"] == 12

    with duckdb.connect(str(forward_db), read_only=True) as conn:
        forward_rows = conn.execute(
            """
            SELECT COMP_NO, REG_DT, COMP_TYPE, ZONE, STATUS, source_file
            FROM raw_complaints ORDER BY COMP_NO
            """
        ).fetchall()

    with duckdb.connect(str(reverse_db), read_only=True) as conn:
        reverse_rows = conn.execute(
            """
            SELECT COMP_NO, REG_DT, COMP_TYPE, ZONE, STATUS, source_file
            FROM raw_complaints ORDER BY COMP_NO
            """
        ).fetchall()

    assert forward_rows == reverse_rows


def test_each_month_has_one_successful_run_log(tmp_path):
    raw = tmp_path / "raw"
    make_monthly_files(raw)
    db = tmp_path / "batch.duckdb"

    run_batch_ingestion(raw, db)

    with duckdb.connect(str(db), read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT file_name)
            FROM ingestion_run_log
            WHERE status = 'LOADED'
            """
        ).fetchone()

    assert rows == (12, 12)


def test_duplicate_complaint_ids_are_reported(tmp_path):
    raw = tmp_path / "raw"
    make_monthly_files(raw, duplicate_id=True)
    db = tmp_path / "duplicates.duckdb"

    run_batch_ingestion(raw, db)

    duplicates = audit_duplicate_complaint_ids(db)

    assert len(duplicates) == 1
    assert duplicates[0]["complaint_id"] == "KJ-DUPLICATE"
    assert duplicates[0]["record_count"] == 2


def test_batch_rerun_skips_all_previously_loaded_months(tmp_path):
    raw = tmp_path / "raw"
    make_monthly_files(raw)

    db = tmp_path / "rerun.duckdb"

    first = run_batch_ingestion(raw, db)
    second = run_batch_ingestion(raw, db)

    assert first["months_loaded"] == 12
    assert first["months_skipped"] == 0

    assert second["months_loaded"] == 0
    assert second["months_skipped"] == 12

    assert first["final_raw_rows"] == second["final_raw_rows"] == 12
