import duckdb
import pandas as pd
import pytest

from pipeline.rejects import (
    create_rejects_tables,
    get_rejected_records,
    persist_rejections,
)


@pytest.fixture
def connection():
    conn = duckdb.connect(":memory:")
    yield conn
    conn.close()


@pytest.fixture
def rejected_data():
    return pd.DataFrame({
        "COMP_NO": ["KJ100240", "KJ100251"],
        "REG_DT": ["14/03/2026", "15/03/2026"],
        "CLOSE_DT": ["13/03/2026", "invalid-date"],
        "COMP_TYPE": ["NO WATER", "LEAKAGE"],
        "ZONE": ["ZONE 4", "ZONE 1"],
        "STATUS": ["RESOLVED", "CLOSED"],
        "SOURCE": ["APP", "PHONE"],
        "LOCALITY": ["Area A", "Area B"],
        "RESOLVED_DT": ["", ""],
        "CONSUMER": ["Private Person A", "Private Person B"],
        "MOBILE": ["9999999999", "8888888888"],
        "_validation_reasons": [
            ["CLOSE_BEFORE_REG", "INVALID_CLOSE_DT"],
            ["INVALID_CLOSE_DT"],
        ],
    })


def test_rejects_tables_are_created(connection):
    create_rejects_tables(connection)

    tables = {
        row[0]
        for row in connection.execute(
            "SHOW TABLES"
        ).fetchall()
    }

    assert "rejected_records" in tables
    assert "rejection_reasons" in tables


def test_rejected_records_are_persisted(
    connection, rejected_data
):
    result = persist_rejections(
        connection,
        rejected_data,
        "KJSL_complaints_2026_03.csv",
        [5, 6],
        "run-001",
    )

    assert result["rows_rejected"] == 2
    assert result["reason_occurrences"] == 3

    count = connection.execute(
        "SELECT COUNT(*) FROM rejected_records"
    ).fetchone()[0]

    assert count == 2


def test_multiple_reason_codes_are_preserved(
    connection, rejected_data
):
    persist_rejections(
        connection,
        rejected_data,
        "march.csv",
        [5, 6],
    )

    reasons = connection.execute("""
        SELECT reason_code
        FROM rejection_reasons
        ORDER BY reason_code
    """).fetchall()

    assert len(reasons) == 3
    assert ("CLOSE_BEFORE_REG",) in reasons
    assert ("INVALID_CLOSE_DT",) in reasons


def test_sql_retrieves_known_rejected_record(
    connection, rejected_data
):
    persist_rejections(
        connection,
        rejected_data,
        "march.csv",
        [5, 6],
    )

    result = get_rejected_records(
        connection,
        "march.csv",
    )

    known_row = result[
        result["source_row_number"] == 5
    ]

    assert len(known_row) == 2
    assert set(known_row["reason_code"]) == {
        "CLOSE_BEFORE_REG",
        "INVALID_CLOSE_DT",
    }


def test_personal_data_is_not_stored(
    connection, rejected_data
):
    persist_rejections(
        connection,
        rejected_data,
        "march.csv",
        [5, 6],
    )

    columns = {
        row[0]
        for row in connection.execute(
            "DESCRIBE rejected_records"
        ).fetchall()
    }

    assert "CONSUMER" not in columns
    assert "MOBILE" not in columns


def test_empty_rejected_dataframe_is_handled(connection):
    empty = pd.DataFrame(columns=[
        "COMP_NO", "REG_DT", "CLOSE_DT", "COMP_TYPE",
        "ZONE", "STATUS", "SOURCE", "LOCALITY",
        "RESOLVED_DT", "_validation_reasons",
    ])

    result = persist_rejections(
        connection,
        empty,
        "empty.csv",
        [],
    )

    assert result == {
        "rows_rejected": 0,
        "reason_occurrences": 0,
    }


def test_mismatched_source_row_numbers_raise_error(
    connection, rejected_data
):
    with pytest.raises(
        ValueError,
        match="length must match",
    ):
        persist_rejections(
            connection,
            rejected_data,
            "march.csv",
            [5],
        )


def test_invalid_source_row_number_raises_error(
    connection, rejected_data
):
    with pytest.raises(
        ValueError,
        match="must be positive",
    ):
        persist_rejections(
            connection,
            rejected_data,
            "march.csv",
            [0, 6],
        )


def test_non_dataframe_input_raises_error(connection):
    with pytest.raises(
        TypeError,
        match="rejected must be a pandas DataFrame",
    ):
        persist_rejections(
            connection,
            [],
            "march.csv",
            [],
        )

from pipeline.rejects import reconcile_row_counts


def test_row_accounting_reconciles():
    result = reconcile_row_counts(2050, 2019, 31)

    assert result["accounting_reconciled"] is True
    assert result["unaccounted_rows"] == 0


def test_row_accounting_detects_unaccounted_rows():
    result = reconcile_row_counts(2050, 2018, 31)

    assert result["accounting_reconciled"] is False
    assert result["unaccounted_rows"] == 1


def test_row_accounting_rejects_negative_counts():
    import pytest

    with pytest.raises(ValueError):
        reconcile_row_counts(2050, 2019, -1)


def test_row_accounting_rejects_non_integer_counts():
    import pytest

    with pytest.raises(TypeError):
        reconcile_row_counts(2050, 2019.5, 30)