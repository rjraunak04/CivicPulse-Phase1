
import pandas as pd
import pandera.pandas as pa
import pytest

from pandera.errors import SchemaErrors

from pipeline.validate import validate_complaints


# =========================================================
# 1. Basic Pandera schema tests
# =========================================================

complaint_schema = pa.DataFrameSchema(
    {
        "complaint_id": pa.Column(
            int,
            checks=pa.Check.greater_than(0),
            nullable=False,
        ),
        "category": pa.Column(
            str,
            checks=pa.Check.isin(
                ["Leakage", "No Water", "Low Pressure"]
            ),
            nullable=False,
        ),
        "zone": pa.Column(
            str,
            nullable=False,
        ),
    }
)


def test_valid_complaint_records():
    valid_data = pd.DataFrame(
        {
            "complaint_id": [1, 2],
            "category": ["Leakage", "No Water"],
            "zone": ["Zone A", "Zone B"],
        }
    )


@pytest.fixture
def valid_data():
    return pd.DataFrame(
        {
            "COMP_NO": ["C001", "C002"],
            "REG_DT": ["01/01/2026", "02/01/2026"],
            "CLOSE_DT": ["05/01/2026", "06/01/2026"],
            "COMP_TYPE": ["Leakage", "No Water"],
            "ZONE": ["Zone A", "Zone B"],
            "STATUS": ["Closed", "Closed"],
            "SOURCE": ["Phone", "Web"],
            "RESOLVED_DT": ["05/01/2026", "06/01/2026"],
        }
    )


def test_valid_records_are_accepted(valid_data):
    result = validate_complaints(valid_data)

    assert len(result["valid"]) == 2
    assert len(result["rejected"]) == 0

def test_invalid_complaint_records():
    invalid_data = pd.DataFrame(
        {
            "complaint_id": [0, 3],
            "category": ["Unknown", "Leakage"],
            "zone": ["Zone A", None],
        }
    )

    with pytest.raises(SchemaErrors):
        complaint_schema.validate(
            invalid_data,
            lazy=True,
        )


# =========================================================
# 2. CivicPulse KJSL test data
# =========================================================

def make_complaint_data():
    """Create a valid KJSL complaint DataFrame."""

    return pd.DataFrame(
        {
            "COMP_NO": ["C001", "C002", "C003"],
            "REG_DT": [
                "01/01/2026",
                "02/01/2026",
                "03/01/2026",
            ],
            "CLOSE_DT": [
                "05/01/2026",
                "06/01/2026",
                "07/01/2026",
            ],
            "COMP_TYPE": [
                "Leakage",
                "No Water",
                "Low Pressure",
            ],
            "ZONE": [
                "Zone A",
                "Zone B",
                "Zone C",
            ],
            "STATUS": [
                "Closed",
                "Closed",
                "Open",
            ],
            "SOURCE": [
                "Phone",
                "Web",
                "Mobile",
            ],
            "RESOLVED_DT": [
                "05/01/2026",
                "06/01/2026",
                "",
            ],
        }
    )


# =========================================================
# 3. KJSL validation tests
# =========================================================

def test_kjsl_valid_complaint_records():
    dataframe = make_complaint_data()

    result = validate_complaints(dataframe)

    assert len(result["valid"]) == 3
    assert len(result["rejected"]) == 0

    assert result["summary"]["rows_read"] == 3
    assert result["summary"]["rows_valid"] == 3
    assert result["summary"]["rows_rejected"] == 0
    assert result["summary"]["accounting_reconciled"] is True


def test_kjsl_missing_required_fields():
    dataframe = make_complaint_data()

    dataframe.loc[0, "COMP_NO"] = ""
    dataframe.loc[1, "STATUS"] = None

    result = validate_complaints(dataframe)

    assert len(result["rejected"]) == 2

    rejected_reasons = (
        result["rejected"]["_validation_reasons"].tolist()
    )

    assert "MISSING_COMP_NO" in rejected_reasons[0]
    assert "MISSING_STATUS" in rejected_reasons[1]


def test_kjsl_invalid_dates():
    dataframe = make_complaint_data()

    dataframe.loc[0, "REG_DT"] = "invalid-date"
    dataframe.loc[1, "CLOSE_DT"] = "invalid-date"
    dataframe.loc[2, "RESOLVED_DT"] = "invalid-date"

    result = validate_complaints(dataframe)

    assert len(result["rejected"]) == 3

    all_reasons = [
        reason
        for row_reasons in result["rejected"][
            "_validation_reasons"
        ]
        for reason in row_reasons
    ]

    assert "INVALID_REG_DT" in all_reasons
    assert "INVALID_CLOSE_DT" in all_reasons
    assert "INVALID_RESOLVED_DT" in all_reasons


def test_kjsl_close_date_before_registration():
    dataframe = make_complaint_data()

    dataframe.loc[0, "REG_DT"] = "10/01/2026"
    dataframe.loc[0, "CLOSE_DT"] = "05/01/2026"

    result = validate_complaints(dataframe)

    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0][
        "_validation_reasons"
    ]

    assert "CLOSE_BEFORE_REG" in reasons


def test_kjsl_empty_dataframe():
    dataframe = make_complaint_data().iloc[0:0]

    result = validate_complaints(dataframe)

    assert result["valid"].empty
    assert result["rejected"].empty

    assert result["summary"]["rows_read"] == 0
    assert result["summary"]["rows_valid"] == 0
    assert result["summary"]["rows_rejected"] == 0

    assert result["summary"]["accounting_reconciled"] is True


def test_kjsl_duplicate_dataframe_indexes():
    dataframe = make_complaint_data()

    dataframe.index = [0, 0, 1]

    # Modify only the first physical row.
    dataframe.iloc[
        0,
        dataframe.columns.get_loc("COMP_NO"),
    ] = ""

    result = validate_complaints(dataframe)

    assert len(result["valid"]) == 2
    assert len(result["rejected"]) == 1

    reasons = result["rejected"].iloc[0][
        "_validation_reasons"
    ]

    assert "MISSING_COMP_NO" in reasons


def test_kjsl_validation_does_not_modify_input():
    dataframe = make_complaint_data()

    original = dataframe.copy(deep=True)

    validate_complaints(dataframe)

    pd.testing.assert_frame_equal(
        dataframe,
        original,
    )


def test_kjsl_missing_required_column():
    dataframe = make_complaint_data().drop(
        columns=["COMP_NO"]
    )

    with pytest.raises(
        ValueError,
        match="Missing required columns",
    ):
        validate_complaints(dataframe)


def test_kjsl_non_dataframe_input():
    with pytest.raises(
        TypeError,
        match="pandas DataFrame",
    ):
        validate_complaints(
            [{"COMP_NO": "C001"}]
        )
