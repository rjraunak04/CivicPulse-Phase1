-- Reproducing DuckDB SQL queries for the three CivicPulse Phase 1 dashboard review figures.
-- Target database: data/processed/civicpulse.duckdb (table: raw_complaints, 12 months loaded).
-- Matches client-agreed definitions (docs/measures.md) and dashboard defaults:
--   * Only rows passing validation checks (raw_complaints)
--   * Excludes TEST, TANKER REQUEST, and BILLING rows
--   * Resolution endpoint is RESOLVED_DT from 2026-04-01 onward, and CLOSE_DT - 3 days for Nov 2025 - Mar 2026

-- [QUERY 1] Registered Complaints (Dashboard display: 26,479)
SELECT
    COUNT(DISTINCT NULLIF(TRIM(COMP_NO), ''))::BIGINT AS registered_complaints
FROM raw_complaints
WHERE UPPER(TRIM(COALESCE(COMP_TYPE, ''))) NOT IN ('TEST', 'TANKER REQUEST', 'BILLING')
  AND NULLIF(TRIM(COMP_NO), '') IS NOT NULL;

-- [QUERY 2] Open Backlog (Dashboard display: 2,652)
SELECT
    COUNT(DISTINCT NULLIF(TRIM(COMP_NO), ''))::BIGINT AS open_backlog
FROM raw_complaints
WHERE UPPER(TRIM(COALESCE(COMP_TYPE, ''))) NOT IN ('TEST', 'TANKER REQUEST', 'BILLING')
  AND NULLIF(TRIM(COMP_NO), '') IS NOT NULL
  AND UPPER(TRIM(COALESCE(STATUS, ''))) IN ('OPEN', 'IN PROGRESS');

-- [QUERY 3] Median Resolution Time in Hours (Dashboard display: 40.0 hrs)
WITH parsed AS (
    SELECT
        UPPER(TRIM(COALESCE(STATUS, ''))) AS status,
        CASE
            WHEN REGEXP_MATCHES(TRIM(REG_DT), '^\d{4}-\d{2}-\d{2}')
                THEN TRY_CAST(TRIM(REG_DT) AS TIMESTAMP)
            ELSE TRY_STRPTIME(TRIM(REG_DT), [
                '%d-%m-%Y %H:%M', '%d-%m-%Y %H:%M:%S',
                '%d/%m/%Y %H:%M', '%d/%m/%Y %H:%M:%S',
                '%d/%m/%y %I:%M %p', '%d-%m-%y %I:%M %p',
                '%d/%m/%Y %I:%M %p', '%d-%m-%Y %I:%M %p',
                '%d-%m-%Y', '%d/%m/%Y', '%d/%m/%y', '%d-%m-%y'
            ])
        END AS reg_ts,
        CASE
            WHEN REGEXP_MATCHES(TRIM(COALESCE(CLOSE_DT, '')), '^\d{4}-\d{2}-\d{2}')
                THEN TRY_CAST(TRIM(CLOSE_DT) AS TIMESTAMP)
            ELSE TRY_STRPTIME(TRIM(CLOSE_DT), [
                '%d-%m-%Y %H:%M', '%d-%m-%Y %H:%M:%S',
                '%d/%m/%Y %H:%M', '%d/%m/%Y %H:%M:%S',
                '%d/%m/%y %I:%M %p', '%d-%m-%y %I:%M %p',
                '%d/%m/%Y %I:%M %p', '%d-%m-%Y %I:%M %p',
                '%d-%m-%Y', '%d/%m/%Y', '%d/%m/%y', '%d-%m-%y'
            ])
        END AS close_ts,
        CASE
            WHEN REGEXP_MATCHES(TRIM(COALESCE(RESOLVED_DT, '')), '^\d{4}-\d{2}-\d{2}')
                THEN TRY_CAST(TRIM(RESOLVED_DT) AS TIMESTAMP)
            ELSE TRY_STRPTIME(TRIM(RESOLVED_DT), [
                '%d-%m-%Y %H:%M', '%d-%m-%Y %H:%M:%S',
                '%d/%m/%Y %H:%M', '%d/%m/%Y %H:%M:%S',
                '%d/%m/%y %I:%M %p', '%d-%m-%y %I:%M %p',
                '%d/%m/%Y %I:%M %p', '%d-%m-%Y %I:%M %p',
                '%d-%m-%Y', '%d/%m/%Y', '%d/%m/%y', '%d-%m-%y'
            ])
        END AS resolved_ts
    FROM raw_complaints
    WHERE UPPER(TRIM(COALESCE(COMP_TYPE, ''))) NOT IN ('TEST', 'TANKER REQUEST', 'BILLING')
      AND NULLIF(TRIM(COMP_NO), '') IS NOT NULL
),
effective AS (
    SELECT
        status,
        reg_ts,
        CASE
            WHEN resolved_ts IS NOT NULL THEN resolved_ts
            WHEN reg_ts IS NOT NULL
             AND reg_ts < TIMESTAMP '2026-04-01'
                THEN close_ts - INTERVAL '3 days'
            ELSE NULL
        END AS effective_resolved_ts
    FROM parsed
),
durations AS (
    SELECT EPOCH(effective_resolved_ts - reg_ts) / 3600.0 AS resolution_hours
    FROM effective
    WHERE status IN ('CLOSED', 'RESOLVED')
      AND reg_ts IS NOT NULL
      AND effective_resolved_ts IS NOT NULL
      AND effective_resolved_ts >= reg_ts
)
SELECT
    ROUND(MEDIAN(resolution_hours), 1) AS median_resolution_hours
FROM durations;
