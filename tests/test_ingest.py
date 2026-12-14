import importlib.util
import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from pipeline.ingest import format_run_summary, ingest_monthly_file


def _load_pipeline_cli():
    cli_path = Path(__file__).resolve().parents[1] / "pipeline.py"
    spec = importlib.util.spec_from_file_location("pipeline_cli", cli_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _write_sample_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    columns = [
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
    ]
    df = pd.DataFrame(rows, columns=columns)
    df.to_csv(path, index=False)
    return path


def _sample_rows() -> list[dict[str, str]]:
    return [
        {
            "COMP_NO": "KJ0001",
            "REG_DT": "10-11-2025 09:00",
            "CLOSE_DT": "10-11-2025 16:58",
            "COMP_TYPE": "LEAKAGE",
            "ZONE": "ZONE 1",
            "STATUS": "CLOSED",
            "SOURCE": "APP",
            "CONSUMER": "Test Consumer A",
            "MOBILE": "0000000001",
            "LOCALITY": "Sector A",
            "RESOLVED_DT": "",
        },
        {
            "COMP_NO": "KJ0002",
            "REG_DT": "2025-11-14T13:09:00",
            "CLOSE_DT": "",
            "COMP_TYPE": "NO WATER",
            "ZONE": "",
            "STATUS": "OPEN",
            "SOURCE": "CM HELPLINE",
            "CONSUMER": "Test Consumer B",
            "MOBILE": "0000000002",
            "LOCALITY": "Sector B",
            "RESOLVED_DT": "",
        },
        {
            "COMP_NO": "",
            "REG_DT": "12-11-2025 10:00",
            "CLOSE_DT": "12-11-2025 12:00",
            "COMP_TYPE": "LOW PRESSURE",
            "ZONE": "ZONE 2",
            "STATUS": "CLOSED",
            "SOURCE": "APP",
            "CONSUMER": "Test Consumer C",
            "MOBILE": "0000000003",
            "LOCALITY": "Sector C",
            "RESOLVED_DT": "",
        },
        {
            "COMP_NO": "KJ0004",
            "REG_DT": "15-11-2025 12:00",
            "CLOSE_DT": "14-11-2025 12:00",
            "COMP_TYPE": "LEAKAGE",
            "ZONE": "ZONE 3",
            "STATUS": "CLOSED",
            "SOURCE": "ZONE OFFICE",
            "CONSUMER": "Test Consumer D",
            "MOBILE": "0000000004",
            "LOCALITY": "Sector D",
            "RESOLVED_DT": "",
        },
    ]


def test_ingest_loads_valid_and_sets_aside_invalid_with_run_log(tmp_path: Path):
    csv_path = _write_sample_csv(tmp_path / "KJSL_test_2025_11.csv", _sample_rows())
    db_path = tmp_path / "test_civicpulse.duckdb"

    result = ingest_monthly_file(csv_path, db_path=db_path)

    assert result["status"] == "LOADED"
    assert result["rows_read"] == 4
    assert result["rows_loaded"] == 2
    assert result["rows_set_aside"] == 2
    assert result["accounting_reconciled"] is True
    assert result["rows_read"] == result["rows_loaded"] + result["rows_set_aside"]

    with duckdb.connect(str(db_path)) as conn:
        raw_count = conn.execute("SELECT COUNT(*) FROM raw_complaints").fetchone()[0]
        rej_rows = conn.execute(
            "SELECT COMP_NO, reason_codes FROM rejected_complaints ORDER BY source_row_num"
        ).fetchall()
        log_rows = conn.execute(
            "SELECT file_name, rows_read, rows_loaded, rows_set_aside, accounting_reconciled, status "
            "FROM ingestion_run_log"
        ).fetchall()

    assert raw_count == 2
    assert len(rej_rows) == 2
    assert "MISSING_COMP_NO" in json.loads(rej_rows[0][1])
    assert "CLOSE_BEFORE_REG" in json.loads(rej_rows[1][1])
    assert log_rows == [("KJSL_test_2025_11.csv", 4, 2, 2, True, "LOADED")]


def test_ingest_prevents_duplicate_load_and_supports_force(tmp_path: Path):
    csv_path = _write_sample_csv(tmp_path / "KJSL_dup_2025_11.csv", _sample_rows())
    db_path = tmp_path / "test_dup.duckdb"

    first = ingest_monthly_file(csv_path, db_path=db_path)
    second = ingest_monthly_file(csv_path, db_path=db_path)
    third = ingest_monthly_file(csv_path, db_path=db_path, force=True)

    assert first["status"] == "LOADED"
    assert second["status"] == "SKIPPED_DUPLICATE"
    assert second["rows_read"] == 0
    assert second["rows_loaded"] == 0
    assert second["rows_set_aside"] == 0
    assert second["accounting_reconciled"] is True
    assert third["status"] == "LOADED"

    with duckdb.connect(str(db_path)) as conn:
        raw_count = conn.execute("SELECT COUNT(*) FROM raw_complaints").fetchone()[0]
        rej_count = conn.execute("SELECT COUNT(*) FROM rejected_complaints").fetchone()[0]
        log_count = conn.execute("SELECT COUNT(*) FROM ingestion_run_log").fetchone()[0]

    assert raw_count == 2
    assert rej_count == 2
    assert log_count == 3


def test_ingest_preserves_raw_string_values(tmp_path: Path):
    csv_path = _write_sample_csv(tmp_path / "KJSL_strings.csv", [_sample_rows()[0]])
    db_path = tmp_path / "test_strings.duckdb"

    ingest_monthly_file(csv_path, db_path=db_path)

    with duckdb.connect(str(db_path)) as conn:
        row = conn.execute(
            "SELECT COMP_NO, REG_DT, MOBILE, RESOLVED_DT FROM raw_complaints"
        ).fetchone()

    assert row == ("KJ0001", "10-11-2025 09:00", "0000000001", None)


def test_ingest_missing_required_column_raises(tmp_path: Path):
    bad_csv = tmp_path / "bad.csv"
    pd.DataFrame({"COMP_NO": ["KJ1"]}).to_csv(bad_csv, index=False)
    db_path = tmp_path / "test_bad.duckdb"

    with pytest.raises(ValueError, match="Missing expected source columns"):
        ingest_monthly_file(bad_csv, db_path=db_path)


def test_pipeline_cli_single_command_and_no_args(tmp_path: Path, capsys):
    pipeline_cli = _load_pipeline_cli()
    csv_path = _write_sample_csv(tmp_path / "KJSL_cli.csv", _sample_rows())
    db_path = tmp_path / "test_cli.duckdb"

    assert pipeline_cli.main([]) == 0
    assert pipeline_cli.main(["--file", str(csv_path), "--db", str(db_path)]) == 0

    output = capsys.readouterr().out
    assert "Status: LOADED" in output
    assert "Test Consumer A" not in output
    assert "0000000001" not in output

    with duckdb.connect(str(db_path)) as conn:
        log_row = conn.execute(
            "SELECT rows_read, rows_loaded, rows_set_aside FROM ingestion_run_log"
        ).fetchone()
    assert log_row == (4, 2, 2)


def test_format_run_summary_excludes_pii():
    summary = format_run_summary(
        {
            "file_name": "sample.csv",
            "status": "LOADED",
            "rows_read": 10,
            "rows_loaded": 9,
            "rows_set_aside": 1,
            "accounting_reconciled": True,
            "execution_time_sec": 0.12,
            "db_path": "data/processed/civicpulse.duckdb",
            "reason_counts": {"MISSING_COMP_NO": 1},
        }
    )
    assert "Rows read: 10" in summary
    assert "Accounting reconciled: True" in summary
