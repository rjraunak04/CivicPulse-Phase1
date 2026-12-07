
import pandas as pd
import pandera.pandas as pa
import pytest

from pandera.errors import SchemaErrors


# Basic complaint data schema
complaint_schema = pa.DataFrameSchema(
    {
        "complaint_id": pa.Column(
            int,
            checks=pa.Check.greater_than(0),
            nullable=False
        ),
        "category": pa.Column(
            str,
            checks=pa.Check.isin(
                ["Leakage", "No Water", "Low Pressure"]
            ),
            nullable=False
        ),
        "zone": pa.Column(
            str,
            nullable=False
        ),
    }
)


def test_valid_complaint_records():
    valid_data = pd.DataFrame({
        "complaint_id": [1, 2],
        "category": ["Leakage", "No Water"],
        "zone": ["Zone A", "Zone B"]
    })

    validated_data = complaint_schema.validate(valid_data)

    assert len(validated_data) == 2


def test_invalid_complaint_records():
    invalid_data = pd.DataFrame({
        "complaint_id": [0, 3],
        "category": ["Unknown", "Leakage"],
        "zone": ["Zone A", None]
    })

    with pytest.raises(SchemaErrors):
        complaint_schema.validate(invalid_data, lazy=True)
