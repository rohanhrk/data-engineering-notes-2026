{{
    config(
        materialized="table",
        schema="quarantine",
        tags=["data_quality", "quarantine"]
    )
}}

-- ==================================================
-- QUARANTINE LISTINGS
-- Purpose: Store rejected property listing records
-- Grain: One record per rejected Bronze record
-- ==================================================
SELECT *
FROM {{ ref('validate_listings') }}
WHERE DQ_STATUS = 'REJECTED'