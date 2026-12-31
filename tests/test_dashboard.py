from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
from streamlit.testing.v1 import AppTest

import dashboard.app as dashboard_app
from dashboard.data import (
    PII_COLUMNS,
    build_billing_report_by_month,
    build_ranked_area_table,
    build_tanker_report_by_zone,
    build_trend_series,
    build_month_end_snapshot,
    compute_kpis,
    filter_complaints,
    load_from_bytes,
    load_from_duckdb,
    load_from_uploaded_files,
    normalize_complaints,
)


def _synthetic_raw_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "COMP_NO": "KJ1001",
                "REG_DT": "01-11-2025 08:00",
                "CLOSE_DT": "04-11-2025 18:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "Leakage - Main Line",
                "ZONE": "Z-01",
                "STATUS": "closed",
                "SOURCE": "APP",
                "CONSUMER": "Synthetic A",
                "MOBILE": "0000000001",
                "LOCALITY": "Area A",
            },
            {
                "COMP_NO": "KJ1002",
                "REG_DT": "2025-11-02T09:00:00",
                "CLOSE_DT": "2025-11-08T12:00:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "LOW PR.",
                "ZONE": "ZONE-4",
                "STATUS": "CLOSED",
                "SOURCE": "CM HELPLINE",
                "CONSUMER": "Synthetic B",
                "MOBILE": "0000000002",
                "LOCALITY": "Area B",
            },
            {
                "COMP_NO": "KJ1003",
                "REG_DT": "03-11-2025 10:00",
                "CLOSE_DT": None,
                "RESOLVED_DT": None,
                "COMP_TYPE": "No supply",
                "ZONE": None,
                "STATUS": "open",
                "SOURCE": "PHONE",
                "CONSUMER": "Synthetic C",
                "MOBILE": "0000000003",
                "LOCALITY": "Area C",
            },
            {
                "COMP_NO": "KJ1004",
                "REG_DT": "03-11-2025 11:00",
                "CLOSE_DT": "06-11-2025 15:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "Chamber overflow",
                "ZONE": "ZONE 7A",
                "STATUS": "RESOLVED",
                "SOURCE": "APP",
                "CONSUMER": "Synthetic D",
                "MOBILE": "0000000004",
                "LOCALITY": "Area D",
            },
            {
                "COMP_NO": "KJ1005",
                "REG_DT": "03-11-2025 12:00",
                "CLOSE_DT": "06-11-2025 13:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "TEST",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
                "CONSUMER": "Synthetic E",
                "MOBILE": "0000000005",
                "LOCALITY": "Area E",
            },
            {
                "COMP_NO": "KJ1006",
                "REG_DT": "04-11-2025 09:00",
                "CLOSE_DT": "07-11-2025 10:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "BILLING",
                "ZONE": "ZONE 2",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
                "CONSUMER": "Synthetic F",
                "MOBILE": "0000000006",
                "LOCALITY": "Area F",
            },
            {
                "COMP_NO": "KJ1007",
                "REG_DT": "04-11-2025 10:00",
                "CLOSE_DT": "07-11-2025 11:00",
                "RESOLVED_DT": None,
                "COMP_TYPE": "TANKER REQUEST",
                "ZONE": "ZONE 2",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
                "CONSUMER": "Synthetic G",
                "MOBILE": "0000000007",
                "LOCALITY": "Area G",
            },
        ]
    )


def _write_temp_duckdb(db_path: Path, df: pd.DataFrame) -> Path:
    with duckdb.connect(str(db_path)) as conn:
        conn.register("seed_df", df)
        conn.execute("CREATE TABLE raw_complaints AS SELECT * FROM seed_df")
        conn.unregister("seed_df")
    return db_path


def test_normalize_complaints_maps_variants_and_excludes_pii():
    normalized = normalize_complaints(_synthetic_raw_df())

    for pii_col in PII_COLUMNS:
        assert pii_col not in normalized.columns

    assert list(normalized["category"]) == [
        "LEAKAGE",
        "LOW PRESSURE",
        "NO WATER",
        "SEWER OVERFLOW",
        "TEST",
        "BILLING",
        "TANKER REQUEST",
    ]
    assert list(normalized["zone"]) == [
        "ZONE 1",
        "ZONE 4",
        "Unallocated",
        "ZONE 7A",
        "ZONE 1",
        "ZONE 2",
        "ZONE 2",
    ]
    assert bool(normalized.loc[0, "within_sla"]) is True
    assert bool(normalized.loc[1, "within_sla"]) is False
    assert bool(normalized.loc[3, "within_sla"]) is True


def test_pre_april_close_minus_3d_and_leakage_sla_transition():
    df = pd.DataFrame(
        [
            {
                "COMP_NO": "KJ_MAR",
                "REG_DT": "15-03-2026 08:00",
                "CLOSE_DT": "19-03-2026 20:00",  # -3d = 16-03 20:00 -> 36h <= 48h SLA
                "RESOLVED_DT": None,
                "COMP_TYPE": "LEAKAGE",
                "ZONE": "ZONE 1",
                "STATUS": "CLOSED",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ_MAR_RESOLVED",
                "REG_DT": "15-03-2026 08:00",
                "CLOSE_DT": "19-03-2026 20:00",
                "RESOLVED_DT": "17-03-2026 08:00",
                "COMP_TYPE": "LEAKAGE",
                "ZONE": "ZONE 1",
                "STATUS": "RESOLVED",
                "SOURCE": "APP",
            },
            {
                "COMP_NO": "KJ_APR",
                "REG_DT": "15-04-2026 08:00",
                "CLOSE_DT": "19-04-2026 20:00",
                "RESOLVED_DT": "16-04-2026 20:00",  # 36h > 24h SLA from Apr 1
                "COMP_TYPE": "LEAKAGE",
                "ZONE": "ZONE 1",
                "STATUS": "RESOLVED",
                "SOURCE": "APP",
            },
        ]
    )
    norm = normalize_complaints(df)
    assert norm.loc[0, "resolution_hours"] == 36.0
    assert norm.loc[0, "sla_target_hours"] == 48.0
    assert bool(norm.loc[0, "within_sla"]) is True
    assert norm.loc[1, "resolution_hours"] == 48.0
    assert norm.loc[1, "sla_target_hours"] == 48.0
    assert bool(norm.loc[1, "within_sla"]) is True
    assert norm.loc[2, "resolution_hours"] == 36.0
    assert norm.loc[2, "sla_target_hours"] == 24.0
    assert bool(norm.loc[2, "within_sla"]) is False


def test_separate_tanker_and_billing_reports_and_month_snapshot():
    df = normalize_complaints(_synthetic_raw_df())
    tanker = build_tanker_report_by_zone(df)
    billing = build_billing_report_by_month(df)

    assert tanker.iloc[0].to_dict() == {
        "Zone": "ZONE 2",
        "Tanker Requests": 1,
    }
    assert billing.iloc[0].to_dict() == {
        "Month": "2025-11",
        "Billing Records": 1,
    }

    snapshot = build_month_end_snapshot(df, "2025-11-30")
    assert snapshot["snapshot_date"] == "2025-11-30"
    assert snapshot["registered_complaints"] == 4
    assert snapshot["open_backlog"] == 1


def test_filters_update_ranked_table_and_trends():
    normalized = normalize_complaints(_synthetic_raw_df())

    kpis_direct = compute_kpis(normalized)
    assert kpis_direct["registered_complaints"] == 4
    assert kpis_direct["open_backlog"] == 1

    all_active = filter_complaints(normalized)
    assert len(all_active) == 4  # TEST and BILLING excluded by default

    kpis_all = compute_kpis(all_active)
    assert kpis_all["registered_complaints"] == 4
    assert kpis_all["open_backlog"] == 1
    assert kpis_all["sla_breaches"] == 1

    ranked_all = build_ranked_area_table(all_active)
    assert ranked_all.iloc[0]["Service Area"] == "ZONE 4"
    assert ranked_all.iloc[0]["SLA Missed"] == 1

    filtered_sub = filter_complaints(
        normalized,
        start_date=date(2025, 11, 1),
        end_date=date(2025, 11, 3),
        categories=["LEAKAGE", "SEWER OVERFLOW"],
        zones=["ZONE 1", "ZONE 7A"],
    )
    kpis_sub = compute_kpis(filtered_sub)
    assert kpis_sub["registered_complaints"] == 2
    assert kpis_sub["sla_breaches"] == 0
    assert kpis_sub["sla_compliance_pct"] == 100.0

    ranked_sub = build_ranked_area_table(filtered_sub)
    assert set(ranked_sub["Service Area"]) == {"ZONE 1", "ZONE 7A"}

    daily_trend = build_trend_series(all_active, freq="D")
    assert daily_trend["registered"].sum() == 4
    # On Nov 3, KJ1002 remains open after its fallback resolution date
    # and KJ1003 is open; KJ1001 and KJ1004 have effective resolutions.
    assert list(daily_trend["open_backlog"]) == [0, 1, 2]

    monthly_trend = build_trend_series(all_active, freq="ME")
    assert len(monthly_trend) == 1
    assert monthly_trend.iloc[0]["registered"] == 4
    assert monthly_trend.iloc[0]["open_backlog"] == 1
    assert monthly_trend.iloc[0]["registered"] == 4


def test_load_from_duckdb_and_bytes_exclude_pii(tmp_path: Path):
    raw_df = _synthetic_raw_df()
    db_path = _write_temp_duckdb(tmp_path / "sample.duckdb", raw_df)

    duck_loaded = load_from_duckdb(db_path)
    csv_bytes = raw_df.to_csv(index=False).encode("utf-8")
    csv_loaded = load_from_bytes(csv_bytes, "sample.csv")

    for frame in (duck_loaded, csv_loaded):
        assert len(frame) == len(raw_df)
        for pii_col in PII_COLUMNS:
            assert pii_col not in frame.columns


def test_load_from_uploaded_files_combines_multiple_and_skips_duplicates():
    rows = _synthetic_raw_df()
    part1 = rows.iloc[:2].to_csv(index=False).encode("utf-8")
    part2 = rows.iloc[2:4].to_csv(index=False).encode("utf-8")
    targets_csv = (
        "COMP_TYPE,TIME_ALLOWED_HRS,CLOCK\nLEAKAGE,24,WORKING\n"
    ).encode("utf-8")

    combined = load_from_uploaded_files(
        [
            (part1, "KJSL_complaints_2025_11.csv"),
            (part1, "KJSL_complaints_2025_11_copy.csv"),  # Same payload should be skipped
            (part2, "KJSL_complaints_2025_12.csv"),
            (targets_csv, "KJSL_complaints_targets.csv"),  # Reference file skipped
        ]
    )

    assert len(combined) == 4
    assert list(combined["COMP_NO"]) == ["KJ1001", "KJ1002", "KJ1003", "KJ1004"]
    for pii_col in PII_COLUMNS:
        assert pii_col not in combined.columns


def test_streamlit_app_renders_and_updates_on_filter_change(
    tmp_path: Path, monkeypatch
):
    import streamlit as st

    st.cache_data.clear()
    db_path = _write_temp_duckdb(tmp_path / "app_test.duckdb", _synthetic_raw_df())
    monkeypatch.setattr(dashboard_app, "DEFAULT_DB_PATH", db_path)

    app_file = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_file), default_timeout=15)
    at.run()

    assert not at.exception
    assert len(at.sidebar.date_input) == 1
    assert len(at.sidebar.multiselect) == 2
    assert at.metric[0].value == "4"

    # Filter down to a single category and confirm KPIs + table update.
    at.sidebar.multiselect[0].set_value(["LEAKAGE"]).run()

    assert not at.exception
    assert at.metric[0].value == "1"
    assert len(at.dataframe) == 3
    assert list(at.dataframe[0].value["Service Area"]) == ["ZONE 1"]
