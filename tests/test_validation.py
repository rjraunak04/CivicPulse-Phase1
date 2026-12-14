
import pandas as pd
import pytest

from pipeline.validate import validate_complaints


@pytest.fixture
def valid_data():
    return pd.DataFrame({
        "COMP_NO": ["KJ100001", "KJ100002"],
        "REG_DT": ["01/11/2025", "02/11/2025"],
        "CLOSE_DT": ["03/11/2025", ""],
        "COMP_TYPE": ["LEAKAGE", "NO WATER"],
        "ZONE": ["ZONE 1", None],
        "STATUS": ["CLOSED", "OPEN"],
        "SOURCE": ["APP", "PHONE"],
        "CONSUMER": ["Consumer A", "Consumer B"],
        "MOBILE": ["0000000000", "0000000001"],
        "LOCALITY": ["Area A", "Area B"],
        "RESOLVED_DT": ["03/11/2025", ""],
    })


def test_valid_records_are_accepted(valid_data):
    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 2
    assert len(result["rejected"]) == 0


def test_missing_complaint_number_is_rejected(valid_data):
    valid_data.loc[0, "COMP_NO"] = None

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1
    assert "MISSING_COMP_NO" in result["rejected"].iloc[0][
        "_validation_reasons"
    ]


def test_invalid_registration_date_is_rejected(valid_data):
    valid_data.loc[0, "REG_DT"] = "not-a-date"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1
    assert "INVALID_REG_DT" in result["rejected"].iloc[0][
        "_validation_reasons"
    ]


def test_closure_before_registration_is_rejected(valid_data):
    valid_data.loc[0, "CLOSE_DT"] = "31/10/2025"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1
    assert "CLOSE_BEFORE_REG" in result["rejected"].iloc[0][
        "_validation_reasons"
    ]


def test_blank_closure_date_is_allowed(valid_data):
    valid_data.loc[0, "CLOSE_DT"] = ""

    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 2


def test_duplicate_complaint_numbers_are_not_automatically_rejected(
    valid_data,
):
    valid_data.loc[1, "COMP_NO"] = valid_data.loc[0, "COMP_NO"]

    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 2
    assert len(result["rejected"]) == 0


def test_input_dataframe_is_not_modified(valid_data):
    original = valid_data.copy(deep=True)

    validate_complaints(valid_data)

    pd.testing.assert_frame_equal(valid_data, original)


def test_row_accounting_reconciles(valid_data):
    result = validate_complaints(valid_data)

    summary = result["summary"]

    assert summary["rows_read"] == (
        summary["rows_valid"] + summary["rows_rejected"]
    )
    assert summary["accounting_reconciled"] is True


def test_missing_required_column_raises_error(valid_data):
    valid_data = valid_data.drop(columns=["COMP_NO"])

    with pytest.raises(ValueError, match="Missing required columns"):
        validate_complaints(valid_data)


def test_duplicate_dataframe_index_is_handled_correctly(valid_data):
    valid_data.index = [5, 5]

    valid_data.iloc[
        1, valid_data.columns.get_loc("COMP_NO")
    ] = None

    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 1
    assert len(result["rejected"]) == 1

    assert result["valid"].iloc[0]["COMP_NO"] == "KJ100001"

    assert "MISSING_COMP_NO" in result["rejected"].iloc[0][
        "_validation_reasons"
    ]

    assert result["summary"]["accounting_reconciled"] is True


def test_non_dataframe_input_raises_type_error():
    with pytest.raises(
        TypeError,
        match="dataframe must be a pandas DataFrame",
    ):
        validate_complaints(None)


def test_empty_dataframe_returns_empty_result(valid_data):
    empty_data = valid_data.iloc[0:0].copy()

    result = validate_complaints(empty_data)

    assert result["valid"].empty
    assert result["rejected"].empty

    assert "_validation_reasons" in result["valid"].columns
    assert "_validation_reasons" in result["rejected"].columns

    assert result["summary"]["rows_read"] == 0
    assert result["summary"]["rows_valid"] == 0
    assert result["summary"]["rows_rejected"] == 0
    assert result["summary"]["accounting_reconciled"] is True

    assert result["reason_counts"] == {}
    assert result["reason_details"] == {}


def test_invalid_closure_date_is_rejected(valid_data):
    valid_data.loc[0, "CLOSE_DT"] = "not-a-date"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1
    assert "INVALID_CLOSE_DT" in result["rejected"].iloc[0][
        "_validation_reasons"
    ]


def test_multiple_validation_reasons_are_captured(valid_data):
    valid_data.loc[0, "COMP_NO"] = None
    valid_data.loc[0, "REG_DT"] = "not-a-date"
    valid_data.loc[0, "CLOSE_DT"] = "invalid-date"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0]["_validation_reasons"]

    assert "MISSING_COMP_NO" in reasons
    assert "INVALID_REG_DT" in reasons
    assert "INVALID_CLOSE_DT" in reasons

    assert len(reasons) == 3
    assert result["summary"]["accounting_reconciled"] is True


def test_whitespace_only_required_fields_are_rejected(valid_data):
    valid_data.loc[0, "COMP_NO"] = "   "
    valid_data.loc[0, "COMP_TYPE"] = " "
    valid_data.loc[0, "STATUS"] = "\t"
    valid_data.loc[0, "SOURCE"] = "   "

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0]["_validation_reasons"]

    assert "MISSING_COMP_NO" in reasons
    assert "MISSING_COMP_TYPE" in reasons
    assert "MISSING_STATUS" in reasons
    assert "MISSING_SOURCE" in reasons

    assert len(reasons) == 4


def test_invalid_closure_date_is_captured_when_registration_date_is_missing(
    valid_data,
):
    valid_data.loc[0, "REG_DT"] = ""
    valid_data.loc[0, "CLOSE_DT"] = "not-a-date"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0]["_validation_reasons"]

    assert "MISSING_REG_DT" in reasons
    assert "INVALID_CLOSE_DT" in reasons
    assert len(reasons) == 2


def test_invalid_resolved_date_is_rejected(valid_data):
    valid_data.loc[0, "RESOLVED_DT"] = "not-a-date"

    result = validate_complaints(valid_data)

    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0]["_validation_reasons"]

    assert "INVALID_RESOLVED_DT" in reasons


def test_missing_resolved_date_is_allowed(valid_data):
    valid_data.loc[0, "RESOLVED_DT"] = ""

    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 2
    assert len(result["rejected"]) == 0


def test_reason_details_include_description_and_count(valid_data):
    valid_data.loc[0, "CLOSE_DT"] = "31/10/2025"

    result = validate_complaints(valid_data)

    assert "CLOSE_BEFORE_REG" in result["reason_counts"]

    details = result["reason_details"]["CLOSE_BEFORE_REG"]

    assert details["description"] == (
        "Closure date precedes registration date."
    )
    assert details["count"] == 1
