-- Purpose: Aggregate complaint registrations for daily operational reporting.
-- Grain: One row per registration date, complaint category and service zone.
-- Note: This is a registration summary, not a historical end-of-day backlog snapshot.
CREATE OR REPLACE TABLE daily_complaints AS
SELECT
    registered_date_id AS date_id,
    category_id,
    zone_id,
    COUNT(*)::BIGINT AS registered_record_count,
    COUNT(DISTINCT comp_no)::BIGINT AS distinct_complaint_count
FROM fact_complaints
WHERE registered_date_id IS NOT NULL
GROUP BY registered_date_id, category_id, zone_id;
