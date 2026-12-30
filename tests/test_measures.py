import math

import pandas as pd
import pytest

from metrics.measures import (
    complaint_volume,
    median_resolution_hours,
    p90_resolution_hours,
    open_backlog,
    sla_compliance_rate,
)


@pytest.fixture
def complaints():
    return pd.DataFrame({
        "COMP_NO": ["C1", "C2", "C3", "C4", "C5", "C6"],
        "COMP_TYPE": [
            "No Supply",
            "Leakage",
            "Low Pressure",
            "No Supply",
            "TEST",
            "Leakage",
        ],
        "STATUS": [
            "CLOSED",
            "RESOLVED",
            "OPEN",
            "IN PROGRESS",
            "CLOSED",
            "CLOSED",
        ],
        "REG_DT": [
            "01-01-2026 09:00",
            "01-01-2026 09:00",
            "02-01-2026 09:00",
            "02-01-2026 09:00",
            "03-01-2026 09:00",
            "04-01-2026 09:00",
        ],
        "CLOSE_DT": [
            "01-01-2026 10:00",
            "01-01-2026 11:00",
            None,
            None,
            "03-01-2026 10:00",
            "04-01-2026 19:00",
        ],
    })


def test_complaint_volume_excludes_test(complaints):
    assert complaint_volume(complaints) == 5


def test_complaint_volume_excludes_tanker_and_billing():
    data = pd.DataFrame({
        "COMP_NO": ["C1", "C2", "C3", "C4"],
        "COMP_TYPE": ["Leakage", "TANKER REQUEST", "Billing", "TEST"],
        "STATUS": ["CLOSED"] * 4,
    })

    assert complaint_volume(data) == 1
    assert open_backlog(data) == 0


def test_complaint_volume_counts_distinct_ids(complaints):
    duplicate = pd.concat(
        [complaints, complaints.iloc[[0]]],
        ignore_index=True,
    )
    assert complaint_volume(duplicate) == 5


def test_open_backlog(complaints):
    assert open_backlog(complaints) == 2


def test_open_backlog_counts_distinct_ids(complaints):
    duplicate = pd.concat(
        [complaints, complaints.iloc[[2]]],
        ignore_index=True,
    )
    assert open_backlog(duplicate) == 2


def test_median_resolution_hours(complaints):
    # Completed non-TEST durations: 1, 2 and 10 hours.
    result = median_resolution_hours(complaints, "CLOSE_DT")
    assert result == pytest.approx(2.0)


def test_p90_resolution_hours(complaints):
    # 90th percentile of [1, 2, 10] using pandas linear interpolation.
    result = p90_resolution_hours(complaints, "CLOSE_DT")
    assert result == pytest.approx(8.4)


def test_sla_compliance_rate(complaints):
    targets = {
        "No Supply": 2,
        "Leakage": 5,
        "Low Pressure": 4,
    }

    # Eligible completed records: 1h, 2h, 10h.
    # Two of three are within their category SLA.
    result = sla_compliance_rate(
        complaints,
        targets,
        "CLOSE_DT",
    )

    assert result == pytest.approx(200 / 3)


def test_invalid_or_missing_dates_are_excluded(complaints):
    data = complaints.copy()
    data.loc[0, "CLOSE_DT"] = "invalid-date"

    result = median_resolution_hours(data, "CLOSE_DT")

    assert result == pytest.approx(6.0)


def test_no_eligible_resolution_returns_nan(complaints):
    data = complaints[complaints["STATUS"] == "OPEN"]

    assert math.isnan(
        median_resolution_hours(data, "CLOSE_DT")
    )


def test_missing_required_column_raises_error():
    data = pd.DataFrame({"COMP_NO": ["C1"]})

    with pytest.raises(ValueError):
        complaint_volume(data)


def test_invalid_sla_threshold_raises_error(complaints):
    with pytest.raises(ValueError):
        sla_compliance_rate(
            complaints,
            {"No Supply": -2},
            "CLOSE_DT",
        )


def test_input_dataframe_is_not_modified(complaints):
    original = complaints.copy(deep=True)

    complaint_volume(complaints)
    open_backlog(complaints)
    median_resolution_hours(complaints, "CLOSE_DT")

    pd.testing.assert_frame_equal(complaints, original)

def test_sla_compliance_with_duplicate_dataframe_index(complaints):
    data = complaints.copy()
    data.index = [0, 0, 1, 1, 2, 2]

    targets = {
        "No Supply": 2,
        "Leakage": 5,
        "Low Pressure": 4,
    }

    result = sla_compliance_rate(
        data,
        targets,
        "CLOSE_DT",
    )

    assert result == pytest.approx(200 / 3)