-- Purpose: Provide calendar attributes for registration, resolution and closure dates.
-- Grain: One row per calendar date used by eligible analytical complaint records.

CREATE OR REPLACE TABLE dim_date AS
WITH eligible_complaints AS (
    SELECT REG_DT, RESOLVED_DT, CLOSE_DT
    FROM raw_complaints
    WHERE COMP_NO IS NOT NULL
      AND TRIM(COMP_NO) <> ''
      AND COMP_TYPE IS NOT NULL
      AND UPPER(TRIM(COMP_TYPE)) <> 'TEST'
),
parsed_dates AS (
    SELECT TRY_STRPTIME(TRIM(date_value), [
        '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d',
        '%d-%m-%Y %H:%M:%S', '%d/%m/%Y %H:%M:%S',
        '%Y-%m-%d %H:%M:%S'
    ])::DATE AS event_date
    FROM eligible_complaints
    CROSS JOIN UNNEST([REG_DT, RESOLVED_DT, CLOSE_DT])
        AS dates(date_value)
),
bounds AS (
    SELECT MIN(event_date) AS min_date, MAX(event_date) AS max_date
    FROM parsed_dates
    WHERE event_date IS NOT NULL
),
calendar AS (
    SELECT CAST(day_value AS DATE) AS full_date
    FROM bounds,
    LATERAL generate_series(min_date, max_date, INTERVAL 1 DAY)
        AS days(day_value)
    WHERE min_date IS NOT NULL AND max_date IS NOT NULL
)
SELECT
    CAST(STRFTIME(full_date, '%Y%m%d') AS INTEGER) AS date_id,
    full_date,
    EXTRACT(YEAR FROM full_date)::INTEGER AS calendar_year,
    EXTRACT(QUARTER FROM full_date)::INTEGER AS calendar_quarter,
    EXTRACT(MONTH FROM full_date)::INTEGER AS calendar_month,
    STRFTIME(full_date, '%B') AS month_name,
    EXTRACT(DAY FROM full_date)::INTEGER AS day_of_month,
    EXTRACT(DOW FROM full_date)::INTEGER AS day_of_week,
    STRFTIME(full_date, '%A') AS day_name,
    EXTRACT(WEEK FROM full_date)::INTEGER AS calendar_week,
    (EXTRACT(DOW FROM full_date) IN (0, 6)) AS is_weekend
FROM calendar;
