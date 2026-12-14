{{
    config(
        materialized="table",
        schema="quarantine",
        tags=["data_quality", "quarantine"]
    )
}}

-- ==================================================
-- QUARANTINE BOOKINGS
-- Purpose: Store rejected booking records
-- Grain: One record per rejected Bronze record
-- ==================================================
SELECT *
FROM {{ ref('validate_bookings') }}
WHERE DQ_STATUS = 'REJECTED'