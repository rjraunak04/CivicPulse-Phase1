-- Purpose: Store validated complaint source records with warehouse dimension keys.
-- Grain: One row per accepted raw source record; repeated COMP_NO channel registrations are preserved.
CREATE OR REPLACE TABLE fact_complaints AS
WITH parsed AS (
    SELECT
        r.*,
        TRY_STRPTIME(TRIM(REG_DT), [
            '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d',
            '%d-%m-%Y %H:%M:%S', '%d/%m/%Y %H:%M:%S',
            '%Y-%m-%d %H:%M:%S'
        ])::DATE AS registered_date,
        TRY_STRPTIME(TRIM(RESOLVED_DT), [
            '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d',
            '%d-%m-%Y %H:%M:%S', '%d/%m/%Y %H:%M:%S',
            '%Y-%m-%d %H:%M:%S'
        ])::DATE AS resolved_date,
        TRY_STRPTIME(TRIM(CLOSE_DT), [
            '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d', '%Y/%m/%d',
            '%d-%m-%Y %H:%M:%S', '%d/%m/%Y %H:%M:%S',
            '%Y-%m-%d %H:%M:%S'
        ])::DATE AS closed_date
    FROM raw_complaints AS r
    WHERE COMP_NO IS NOT NULL
      AND TRIM(COMP_NO) <> ''
      AND COMP_TYPE IS NOT NULL
      AND UPPER(TRIM(COMP_TYPE)) <> 'TEST'
)
SELECT
    ROW_NUMBER() OVER (ORDER BY source_file, source_row_num, COMP_NO)::BIGINT AS complaint_id,
    p.COMP_NO AS comp_no,
    c.category_id,
    z.zone_id,
    CAST(STRFTIME(p.registered_date, '%Y%m%d') AS INTEGER) AS registered_date_id,
    CAST(STRFTIME(p.resolved_date, '%Y%m%d') AS INTEGER) AS resolved_date_id,
    CAST(STRFTIME(p.closed_date, '%Y%m%d') AS INTEGER) AS closed_date_id,
    UPPER(TRIM(p.STATUS)) AS status,
    p.SOURCE AS source_channel,
    p.source_file,
    p.source_row_num,
    p.registered_date,
    p.resolved_date,
    p.closed_date,
    CAST(NULL AS DOUBLE) AS resolution_hours,
    CAST(NULL AS BOOLEAN) AS within_sla
FROM parsed AS p
LEFT JOIN dim_category AS c
    ON UPPER(TRIM(p.COMP_TYPE)) = c.category_key
LEFT JOIN dim_zone AS z
    ON COALESCE(NULLIF(UPPER(TRIM(p.ZONE)), ''), 'UNALLOCATED') = z.zone_key;
