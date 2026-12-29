-- Purpose: Standardize service zones and retain unallocated source values explicitly.
-- Grain: One row per distinct normalized zone, including one UNALLOCATED member when needed.
CREATE OR REPLACE TABLE dim_zone AS
WITH zones AS (
    SELECT DISTINCT
        COALESCE(NULLIF(UPPER(TRIM(ZONE)), ''), 'UNALLOCATED') AS zone_key,
        COALESCE(NULLIF(TRIM(ZONE), ''), 'Unallocated') AS zone_name
    FROM raw_complaints
)
SELECT
    ROW_NUMBER() OVER (ORDER BY zone_key)::BIGINT AS zone_id,
    zone_key,
    zone_name
FROM zones;
