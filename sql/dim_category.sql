-- Purpose: Standardize complaint categories used by the analytical warehouse.
-- Grain: One row per distinct non-TEST complaint category in raw_complaints.
CREATE OR REPLACE TABLE dim_category AS
WITH categories AS (
    SELECT DISTINCT
        UPPER(TRIM(COMP_TYPE)) AS category_key,
        TRIM(COMP_TYPE) AS category_name
    FROM raw_complaints
    WHERE COMP_TYPE IS NOT NULL
      AND TRIM(COMP_TYPE) <> ''
      AND UPPER(TRIM(COMP_TYPE)) <> 'TEST'
)
SELECT
    ROW_NUMBER() OVER (ORDER BY category_key)::BIGINT AS category_id,
    category_key,
    category_name
FROM categories;
